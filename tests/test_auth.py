"""Pruebas de autenticación delegada, JWT y perfil de sesión."""

import asyncio
import json
import time

import httpx
import jwt
from sqlalchemy import select

from app.core.config import settings
from app.db.models import Curso, CursoCampus, EtiquetaGrupo
from app.services.auth_service import sincronizar_todos_usuarios_externos
from tests.conftest import crear_alumno_sin_curso


def _login(client, email: str, password: str = "12345"):
    return client.post(
        "/api/v1/auth/login",
        json={"userName": email, "password": password},
    )


def test_catalogo_completo_y_roles(client, db_session, mock_external_auth):
    usuario = {"idUsuario": 12, "email": "docente@tajamar365.com", "role": "PROFESOR"}
    cursos = [
        {"idCurso": 37, "nombre": "Sistemas", "activo": True},
        {"idCurso": 38, "nombre": "Histórico", "activo": False},
        {"idCurso": 39, "nombre": "Sin matrículas", "activo": True},
    ]
    respuestas = {
        "/api/Auth/Login": {"response": "mock", "role": "PROFESOR", "idrole": 1},
        "/api/Admin/UsuariosActivos": [usuario, usuario],
        "/api/CursosUsuarios": [{"idUsuario": 12, "idCurso": x} for x in (37, 38)],
        "/api/Cursos": cursos,
    }
    mock_external_auth(lambda req: httpx.Response(200, json=respuestas[req.url.path]))
    altas = asyncio.run(sincronizar_todos_usuarios_externos(db_session, "mock"))
    assert altas == {"usuarios": 1, "cursos": 3, "asignaciones": 2}
    assert db_session.scalar(select(Curso).where(Curso.enlace.has(CursoCampus.codigo == "EXT-39"))).activo
    login = _login(client, usuario["email"]).json()
    curso, = login["cursos_disponibles"]
    assert (curso["nombre_curso"], curso["rol"]) == ("Sistemas", "PROFESOR")
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    etiquetas = client.get("/api/v1/eventos/etiquetas", headers=headers).json()
    assert len(etiquetas) == 5 and all(e["id_curso"] is None for e in etiquetas)
    cursos[0]["activo"] = False
    cursos[1].update(activo=True, nombre="Big Data")
    altas = asyncio.run(sincronizar_todos_usuarios_externos(db_session, "mock"))
    assert not any(altas.values())
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 403
    assert db_session.scalar(select(EtiquetaGrupo).where(EtiquetaGrupo.nombre_etiqueta == "Big Data")) is None

    # Una baja individual no borra el historial ni cambia la clave al reactivarse.
    cursos[0]["activo"] = True
    respuestas["/api/CursosUsuarios"].pop(0)
    asyncio.run(sincronizar_todos_usuarios_externos(db_session, "mock"))
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 403
    respuestas["/api/CursosUsuarios"].append({"idUsuario": 12, "idCurso": 37})
    cursos[0].update(fechaInicio="2026-09-10", fechaFin="2027-06-11")
    usuario["role"] = "ALUMNO"
    altas = asyncio.run(sincronizar_todos_usuarios_externos(db_session, "mock"))
    assert not any(altas.values())
    perfil = client.get("/api/v1/auth/me", headers=headers).json()
    assert perfil["curso_actual"]["anio_academico"] == "2026-2027"
    assert {m["rol"] for m in perfil["cursos_disponibles"]} == {"ALUMNO"}
    assert not db_session.scalar(select(CursoCampus).where(CursoCampus.codigo == "EXT-37")).estimadas


def test_primer_login_sin_alta_manual(client, monkeypatch, mock_external_auth):
    email = "nuevo@tajamar365.com"
    monkeypatch.setattr(settings, "external_sync_enabled", True)
    monkeypatch.setattr(settings, "external_sync_username", "admin@test.invalid")
    monkeypatch.setattr(settings, "external_sync_password", "mock")
    respuestas = {
        "/api/Auth/Login": {"response": "mock", "role": "ALUMNO", "idrole": 2},
        "/api/Admin/UsuariosActivos": [{"idUsuario": 12, "email": email, "usuario": "Ana Ruiz"}],
        "/api/CursosUsuarios": [{"idUsuario": 12, "idCurso": 37}],
        "/api/Cursos": [{"idCurso": 37, "nombre": "Desarrollo 2026-2027",
                         "fechaInicio": "2026-09-01", "fechaFin": "2026-12-01"}],
    }
    mock_external_auth(lambda req: httpx.Response(200, json=respuestas[req.url.path]))
    primero = _login(client, email)
    assert primero.status_code == 200
    curso, = primero.json()["cursos_disponibles"]
    assert curso["anio_academico"] == "2026-2027"
    assert curso["codigo_curso"] == "EXT-37"
    assert _login(client, email).json()["cursos_disponibles"] == [curso]


def test_token_de_otra_matricula_con_ids_coincidentes(client, usuario):
    user = usuario("alumno@tajamar365.com")
    token = user["headers"]["Authorization"].split()[1]
    claims = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    claims["sub"] = "otro@tajamar365.com"
    antiguo = jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    respuesta = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {antiguo}"})
    assert respuesta.status_code == 401


def test_login_un_curso_y_me(client, auth_ok, usuario):
    user = usuario(
        "naim.zambrano@tajamar365.com",
        cursos=["2DAM"],
        nombre="Naim",
        apellidos="Zambrano",
    )
    auth_ok(token="token-externo-123", role="ALUMNO", idrole=2)

    respuesta = _login(client, user["email"])
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()

    assert datos["token_type"] == "bearer"
    assert datos["external_token"] == "token-externo-123"
    assert datos["role"] == "ALUMNO"
    assert datos["idrole"] == 2
    assert datos["id_cursos_tajamar_activo"] == user["id_cursos_tajamar"]
    assert datos["requiere_seleccion_curso"] is False
    assert len(datos["cursos_disponibles"]) == 1
    assert datos["cursos_disponibles"][0]["codigo_curso"] == "2DAM"
    assert datos["cursos_disponibles"][0]["rol"] == "ALUMNO"

    claims = jwt.decode(
        datos["access_token"],
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
    )
    assert claims["sub"] == user["email"]
    assert claims["id_alumno"] == user["id_alumno"]
    assert claims["id_cursos_tajamar"] == user["id_cursos_tajamar"]
    assert claims["codigo_curso"] == "2DAM"
    assert claims["rol"] == "ALUMNO"
    assert claims["id_rol_externo"] == 2

    perfil = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {datos['access_token']}"},
    )
    assert perfil.status_code == 200, perfil.text
    cuerpo = perfil.json()
    assert cuerpo["alumno"]["email_institucional"] == user["email"]
    assert cuerpo["alumno"]["nombre"] == "Naim"
    assert cuerpo["curso_actual"]["codigo_curso"] == "2DAM"
    assert cuerpo["trayecto_activo"] is None
    assert cuerpo["grupos_hackathon_activos"] == []


def test_login_reenvia_credenciales_a_la_api_externa(client, mock_external_auth, usuario):
    user = usuario("reenvio@tajamar365.com", cursos=["1DAM"])
    capturado = {}

    def handler(request: httpx.Request) -> httpx.Response:
        capturado.update(json.loads(request.content))
        return httpx.Response(
            200, json={"response": "externo", "role": "ALUMNO", "idrole": 2}
        )

    mock_external_auth(handler)
    respuesta = _login(client, user["email"], "clave-secreta")
    assert respuesta.status_code == 200
    assert capturado == {"userName": user["email"], "password": "clave-secreta"}


def test_login_multicurso_y_seleccion(client, auth_ok, usuario):
    user = usuario("multi@tajamar365.com", cursos=["1DAM", "2DAM"])
    otro = usuario("otro@tajamar365.com", cursos=["1ASIR"])
    auth_ok()

    respuesta = _login(client, user["email"])
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["requiere_seleccion_curso"] is True
    assert len(datos["cursos_disponibles"]) == 2
    primer_curso = datos["id_cursos_tajamar_activo"]
    segundo_id = next(
        asignacion["id_cursos_tajamar"]
        for asignacion in user["asignaciones"]
        if asignacion["id_cursos_tajamar"] != primer_curso
    )

    cambio = client.post(
        "/api/v1/auth/seleccionar-curso",
        json={"id_cursos_tajamar": segundo_id},
        headers={"Authorization": f"Bearer {datos['access_token']}"},
    )
    assert cambio.status_code == 200, cambio.text
    nuevo = cambio.json()
    assert nuevo["id_cursos_tajamar_activo"] == segundo_id
    assert nuevo["requiere_seleccion_curso"] is False
    assert nuevo["curso_activo"]["id_cursos_tajamar"] == segundo_id

    perfil = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {nuevo['access_token']}"},
    )
    assert perfil.status_code == 200
    assert perfil.json()["curso_actual"]["id_cursos_tajamar"] == segundo_id

    ajeno = otro["id_cursos_tajamar"]
    prohibido = client.post(
        "/api/v1/auth/seleccionar-curso",
        json={"id_cursos_tajamar": ajeno},
        headers={"Authorization": f"Bearer {datos['access_token']}"},
    )
    assert prohibido.status_code == 403


def test_login_usuario_no_dado_de_alta(client, auth_ok):
    auth_ok()
    respuesta = _login(client, "desconocido@tajamar365.com")
    assert respuesta.status_code == 403
    assert "no está dado de alta en Atajar" in respuesta.json()["detail"]


def test_login_usuario_sin_cursos(client, auth_ok):
    email = "sinexpediente@tajamar365.com"
    crear_alumno_sin_curso(email)
    auth_ok()
    respuesta = _login(client, email)
    assert respuesta.status_code == 403
    assert "CURSOSUSUARIOSTAJAMAR" in respuesta.json()["detail"]


def test_login_credenciales_invalidas(client, mock_external_auth, usuario):
    user = usuario("credenciales@tajamar365.com")
    mock_external_auth(lambda _request: httpx.Response(401))
    respuesta = _login(client, user["email"], "mal")
    assert respuesta.status_code == 401
    assert "Credenciales institucionales incorrectas" in respuesta.json()["detail"]


def test_login_api_externa_caida(client, mock_external_auth, usuario):
    user = usuario("caida@tajamar365.com")
    mock_external_auth(lambda _request: httpx.Response(503))
    respuesta = _login(client, user["email"])
    assert respuesta.status_code == 502
    assert "no está disponible" in respuesta.json()["detail"]


def test_login_timeout_api_externa(client, mock_external_auth, usuario):
    user = usuario("timeout@tajamar365.com")

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    mock_external_auth(handler)
    respuesta = _login(client, user["email"])
    assert respuesta.status_code == 502


def test_jwt_ausente_invalido_y_caducado(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": "Bearer no-es-un-jwt"}
        ).status_code
        == 401
    )

    caducado = jwt.encode(
        {
            "sub": "caducado@tajamar365.com",
            "id_alumno": 1,
            "id_cursos_tajamar": 1,
            "id_curso": 1,
            "codigo_curso": "2DAM",
            "rol": "ALUMNO",
            "id_rol_externo": 2,
            "exp": int(time.time()) - 60,
            "tipo": "access",
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    respuesta = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {caducado}"}
    )
    assert respuesta.status_code == 401
    assert "caducado" in respuesta.json()["detail"]


def test_curso_activo_ya_no_asignado_devuelve_403(client, usuario):
    from app.core.security import crear_access_token

    user = usuario("cursoobsoleto@tajamar365.com")
    token = crear_access_token(
        email=user["email"],
        id_alumno=user["id_alumno"],
        id_cursos_tajamar=999999,
        id_curso=user["asignaciones"][0]["id_curso"],
        codigo_curso="2DAM",
        rol="ALUMNO",
        id_rol_externo=2,
    )
    respuesta = client.get(
        "/api/v1/eventos", headers={"Authorization": f"Bearer {token}"}
    )
    assert respuesta.status_code == 403
    assert "CURSOSUSUARIOSTAJAMAR" in respuesta.json()["detail"]


def test_token_de_otro_tipo_rechazado(client, usuario):
    from app.core.security import crear_access_token

    user = usuario("tipotoken@tajamar365.com")
    token = crear_access_token(
        email=user["email"],
        id_alumno=user["id_alumno"],
        id_cursos_tajamar=user["id_cursos_tajamar"],
        id_curso=user["asignaciones"][0]["id_curso"],
        codigo_curso="2DAM",
        rol="ALUMNO",
        id_rol_externo=2,
    )
    payload = jwt.decode(
        token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
    )
    payload["tipo"] = "refresh"
    manipulador = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    respuesta = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {manipulador}"}
    )
    assert respuesta.status_code == 401
