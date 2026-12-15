"""Configuración común de pytest y utilidades de pruebas."""

import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Callable

import httpx
import pytest

# La configuración se lee al importar app.main: fijamos el entorno antes.
# TEST_DB_URL permite apuntar la suite a un SQL Server real (base de pruebas
# desechable: cada test hace drop_all/create_all). Sin ella se usa SQLite.
TEST_DB_URL = os.environ.get("TEST_DB_URL")
if not TEST_DB_URL:
    TEST_DB = Path(tempfile.gettempdir()) / f"tajamar_campusflow_test_{os.getpid()}.db"
    if TEST_DB.exists():
        TEST_DB.unlink()
    TEST_DB_URL = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["DB_URL"] = TEST_DB_URL
os.environ["ENVIRONMENT"] = "test"
os.environ["EXTERNAL_SYNC_ENABLED"] = "false"
os.environ["JWT_SECRET"] = "test-secret-cambia-en-produccion"
os.environ["AUTO_CREATE_TABLES"] = "true"
os.environ["SEED_CATALOGOS"] = "true"
os.environ["EXTERNAL_AUTH_URL"] = "http://auth.external.test/api/Auth/Login"
os.environ["EXTERNAL_AUTH_TIMEOUT"] = "2"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.core.security import crear_access_token  # noqa: E402
from app.db.models import (  # noqa: E402
    Alumno,
    Base,
    Curso,
    CursoCampus,
    CursoUsuarioTajamar,
    Rol,
)
from app.db.seed import crear_tablas, seed_catalogos, sincronizar_etiquetas_cursos  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import auth_service  # noqa: E402

if engine.dialect.name == "mssql":
    with engine.connect() as conn:
        if conn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "TajamarCampusFlowTest":
            raise RuntimeError("La suite SQL Server solo puede borrar tablas de TajamarCampusFlowTest.")


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def reset_database() -> None:
    Base.metadata.drop_all(bind=engine)
    crear_tablas()
    with SessionLocal() as db:
        seed_catalogos(db)
    yield


@pytest.fixture
def db_session():
    with SessionLocal() as db:
        yield db


def _get_or_create_rol(db, nombre: str) -> Rol:
    rol = db.scalar(select(Rol).where(Rol.nombre_rol == nombre))
    if rol is None:
        rol = Rol(nombre_rol=nombre)
        db.add(rol)
        db.flush()
    return rol


def _get_or_create_curso(db, codigo: str, nombre: str) -> Curso:
    curso = db.scalar(
        select(Curso).where(
            Curso.enlace.has(CursoCampus.codigo == codigo)
        )
    )
    if curso is None:
        curso = Curso(
            enlace=CursoCampus(codigo=codigo),
            nombre_curso=nombre,
            fecha_inicio=datetime(2025, 9, 1),
            fecha_fin=datetime(2026, 6, 30),
        )
        db.add(curso)
        db.flush()
    return curso


def registrar_usuario(
    email: str,
    *,
    cursos=("2DAM",),
    rol: str = "ALUMNO",
    id_rol_externo: int = 2,
    nombre: str = "Ana",
    apellidos: str = "Demo",
) -> dict:
    """Crea alumno, curso(s) y asignaciones; devuelve tokens y metadatos."""
    with SessionLocal() as db:
        rol_obj = _get_or_create_rol(db, rol)
        alumno = db.scalar(select(Alumno).where(Alumno.email_institucional == email))
        if alumno is None:
            alumno = Alumno(
                rol=rol_obj,
                nombre=nombre,
                apellidos=apellidos,
                email_institucional=email,
                activo=True,
            )
            db.add(alumno)
            db.flush()

        asignaciones = []
        for codigo in cursos:
            curso = _get_or_create_curso(db, codigo, f"Curso {codigo}")
            asignacion = db.scalar(
                select(CursoUsuarioTajamar).where(
                    CursoUsuarioTajamar.id_alumno == alumno.id_alumno,
                    CursoUsuarioTajamar.id_curso == curso.id_curso,
                )
            )
            if asignacion is None:
                asignacion = CursoUsuarioTajamar(
                    id_alumno=alumno.id_alumno,
                    id_curso=curso.id_curso,
                )
                db.add(asignacion)
                db.flush()
            asignaciones.append((asignacion, curso))
        sincronizar_etiquetas_cursos(db)
        db.commit()

        datos = {
            "email": email,
            "id_alumno": alumno.id_alumno,
            "nombre": nombre,
            "apellidos": apellidos,
            "asignaciones": [
                {
                    "id_cursos_tajamar": asignacion.id_cursos_tajamar,
                    "id_curso": curso.id_curso,
                    "codigo_curso": curso.codigo_curso,
                    "headers": {
                        "Authorization": "Bearer "
                        + crear_access_token(
                            email=email,
                            id_alumno=alumno.id_alumno,
                            id_cursos_tajamar=asignacion.id_cursos_tajamar,
                            id_curso=curso.id_curso,
                            codigo_curso=curso.codigo_curso,
                            rol=rol_obj.nombre_rol,
                            id_rol_externo=id_rol_externo,
                        )
                    },
                }
                for asignacion, curso in asignaciones
            ],
        }
        datos["id_cursos_tajamar"] = datos["asignaciones"][0]["id_cursos_tajamar"]
        datos["headers"] = datos["asignaciones"][0]["headers"]
        return datos


def crear_alumno_sin_curso(email: str) -> int:
    with SessionLocal() as db:
        alumno = Alumno(
            rol=_get_or_create_rol(db, "ALUMNO"),
            nombre="Sin",
            apellidos="Curso",
            email_institucional=email,
            activo=True,
        )
        db.add(alumno)
        db.commit()
        return alumno.id_alumno


@pytest.fixture
def usuario() -> Callable[..., dict]:
    return registrar_usuario


@pytest.fixture
def mock_external_auth(monkeypatch) -> Callable[[Callable], None]:
    """Permite inyectar un handler de httpx.MockTransport en el login externo."""

    def configurar(handler: Callable[[httpx.Request], httpx.Response]) -> None:
        transport = httpx.MockTransport(handler)

        def crear_cliente() -> httpx.AsyncClient:
            return httpx.AsyncClient(transport=transport, timeout=2)

        monkeypatch.setattr(auth_service, "crear_cliente_externo", crear_cliente)

    return configurar


@pytest.fixture
def auth_ok(mock_external_auth) -> Callable[..., None]:
    def configurar(
        *,
        token: str = "token-externo-tajamar",
        role: str = "ALUMNO",
        idrole: int = 2,
    ) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"response": token, "role": role, "idrole": idrole},
            )

        mock_external_auth(handler)

    configurar()
    return configurar
