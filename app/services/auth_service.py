"""Servicio de autenticación delegada en la API externa de Tajamar."""

import re
from datetime import datetime
from typing import Any, List

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import BadGatewayError, ForbiddenError, UnauthorizedError
from app.core.security import crear_access_token
from app.db.seed import sincronizar_etiquetas_cursos
from app.db.models import (
    Alumno,
    Curso,
    CursoCampus,
    CursoUsuarioTajamar,
    EstadoEvento,
    EstadoMiembro,
    EstadoParticipacion,
    EstadoTrayecto,
    Evento,
    GrupoHackathon,
    MiembroGrupoHackathon,
    PasajeroTrayecto,
    Rol,
    Trayecto,
)
from app.schemas.auth import (
    AlumnoPerfilOut,
    CursoUsuarioOut,
    ExternalAuthOut,
    GrupoActivoResumenOut,
    LoginRequest,
    LoginResponse,
    MeResponse,
    SeleccionarCursoResponse,
    TokenPayload,
    TrayectoActivoResumenOut,
)


def _buscar_clave(datos: dict[str, Any], *nombres: str) -> Any:
    """Busca una clave sin distinguir mayúsculas/minúsculas."""
    normalizadas = {str(k).lower(): v for k, v in datos.items()}
    for nombre in nombres:
        if nombre.lower() in normalizadas:
            return normalizadas[nombre.lower()]
    return None


def crear_cliente_externo() -> httpx.AsyncClient:
    """Cliente HTTP hacia la API de Tajamar (inyectable en pruebas)."""
    return httpx.AsyncClient(timeout=settings.external_auth_timeout)


async def autenticar_externo(user_name: str, password: str) -> ExternalAuthOut:
    """Valida las credenciales contra la API externa del centro.

    - 400/401 externos -> 401 CampusFlow.
    - timeout, error de red, 5xx o respuesta malformada -> 502 CampusFlow.
    """
    try:
        async with crear_cliente_externo() as client:
            respuesta = await client.post(
                settings.external_auth_url,
                json={"userName": user_name, "password": password},
            )
    except httpx.TimeoutException as exc:
        raise BadGatewayError(
            "El servicio de autenticación de Tajamar no está disponible temporalmente."
        ) from exc
    except httpx.RequestError as exc:
        raise BadGatewayError(
            "No se ha podido contactar con el servicio de autenticación de Tajamar."
        ) from exc

    if respuesta.status_code in (400, 401):
        raise UnauthorizedError("Credenciales institucionales incorrectas.")
    if respuesta.status_code == 403:
        raise UnauthorizedError("La API de Tajamar ha rechazado las credenciales.")
    if respuesta.status_code >= 500:
        raise BadGatewayError(
            "El servicio de autenticación de Tajamar no está disponible temporalmente."
        )
    if respuesta.status_code >= 400:
        raise BadGatewayError(
            "Respuesta no esperada del servicio de autenticación de Tajamar."
        )

    try:
        datos = respuesta.json()
    except ValueError as exc:
        raise BadGatewayError(
            "El servicio de autenticación de Tajamar ha devuelto una respuesta no válida."
        ) from exc

    if not isinstance(datos, dict):
        raise BadGatewayError(
            "El servicio de autenticación de Tajamar ha devuelto una respuesta no válida."
        )

    token_externo = _buscar_clave(datos, "response", "token", "access_token")
    rol = _buscar_clave(datos, "role", "rol")
    id_rol = _buscar_clave(datos, "idrole", "idRole", "id_rol", "idRol")

    if not token_externo or rol is None or id_rol is None:
        raise BadGatewayError(
            "La respuesta de autenticación de Tajamar no contiene los datos esperados."
        )

    try:
        id_rol_int = int(id_rol)
    except (TypeError, ValueError) as exc:
        raise BadGatewayError(
            "La respuesta de autenticación de Tajamar contiene un rol no válido."
        ) from exc

    return ExternalAuthOut(response=str(token_externo), role=str(rol), idrole=id_rol_int)


def _fechas_curso(curso: Curso, datos: dict) -> None:
    if datos.get("fechaInicio") and datos.get("fechaFin"):
        curso.fecha_inicio = datetime.fromisoformat(datos["fechaInicio"]).replace(tzinfo=None)
        curso.fecha_fin = datetime.fromisoformat(datos["fechaFin"]).replace(tzinfo=None)
        curso.enlace.estimadas = False
    elif curso.fecha_inicio is None:
        periodo = re.search(r"\b(\d{4})\s*[-/]\s*(\d{4})\b", curso.nombre_curso)
        inicio, fin = map(int, periodo.groups()) if periodo else (datetime.now().year,) * 2
        curso.fecha_inicio = datetime(inicio, 1, 1)
        curso.fecha_fin = datetime(fin, 12, 31)
        curso.enlace.estimadas = True


def _sincronizar_catalogo(db: Session, cursos_externos: list[dict]) -> tuple[dict[int, Curso], int]:
    """El catálogo incluye cursos sin alumnos y cursos históricos."""
    existentes = {c.codigo_curso: c for c in db.scalars(select(Curso))}
    cursos = {}
    nuevos = 0
    for datos in cursos_externos:
        externo = int(datos["idCurso"])
        codigo = f"EXT-{externo}"
        curso = existentes.get(codigo)
        if curso is None:
            curso = Curso(enlace=CursoCampus(codigo=codigo))
            existentes[codigo] = curso
            db.add(curso)
            nuevos += 1
        curso.nombre_curso = datos["nombre"].strip()[:150]
        if curso.enlace is None:
            curso.enlace = CursoCampus(codigo=codigo)
        _fechas_curso(curso, datos)
        curso.activo = datos.get("activo", True)
        cursos[externo] = curso
    db.flush()
    sincronizar_etiquetas_cursos(db)
    return cursos, nuevos


def _sincronizar_matriculas(
    db: Session, alumno: Alumno, usuario: dict, cursos: dict[int, Curso], relaciones: list[dict]
) -> int:
    nombre_rol = (usuario.get("role") or "ALUMNO").strip().upper()
    rol = db.scalar(select(Rol).where(Rol.nombre_rol == nombre_rol))
    if rol is None:
        rol = Rol(nombre_rol=nombre_rol)
        db.add(rol)
    alumno.rol = rol
    if "imagen" in usuario:
        alumno.imagen = usuario["imagen"]
    db.flush()
    existentes = {m.id_curso: m for m in db.scalars(
        select(CursoUsuarioTajamar).where(CursoUsuarioTajamar.id_alumno == alumno.id_alumno)
    )}
    ids = {int(r["idCurso"]) for r in relaciones if int(r["idUsuario"]) == int(usuario["idUsuario"])}
    nuevas = 0
    for externo in sorted(ids):
        curso = cursos.get(externo)
        if curso is None:
            continue
        asignacion = existentes.get(curso.id_curso)
        if asignacion is None:
            db.add(CursoUsuarioTajamar(
                id_alumno=alumno.id_alumno, id_curso=curso.id_curso
            ))
            nuevas += 1
        elif not asignacion.activo:
            asignacion.activo = True
    for externo, curso in cursos.items():
        matricula = existentes.get(curso.id_curso)
        if externo not in ids and matricula and matricula.activo:
            matricula.activo = False
    return nuevas


async def sincronizar_usuario_externo(db: Session, email: str) -> bool:
    """Sincroniza un usuario y sus cursos reales desde la API administrativa."""
    if not settings.external_sync_enabled:
        return False
    if not settings.external_sync_username or not settings.external_sync_password:
        return False

    base = settings.external_api_base_url.rstrip("/")
    async with crear_cliente_externo() as client:
        login_respuesta = await client.post(
            f"{base}/api/Auth/Login",
            json={
                "userName": settings.external_sync_username,
                "password": settings.external_sync_password,
            },
        )
        login_respuesta.raise_for_status()
        login_datos = login_respuesta.json()
        token_admin = login_datos.get("response")
        if not token_admin:
            raise BadGatewayError("Tajamar no devolvió el token de sincronización.")

        headers = {"Authorization": f"Bearer {token_admin}"}
        usuarios_respuesta = await client.get(
            f"{base}/api/Admin/UsuariosActivos", headers=headers
        )
        cursos_respuesta = await client.get(f"{base}/api/Cursos", headers=headers)
        relaciones_respuesta = await client.get(
            f"{base}/api/CursosUsuarios", headers=headers
        )

        for respuesta in (usuarios_respuesta, cursos_respuesta, relaciones_respuesta):
            respuesta.raise_for_status()

        usuarios = usuarios_respuesta.json()
        cursos_externos = cursos_respuesta.json()
        relaciones = relaciones_respuesta.json()

        # Normaliza respuestas que la API pueda devolver envueltas en un objeto.
        if isinstance(usuarios, dict):
            usuarios = usuarios.get("items") or usuarios.get("data") or []
        if isinstance(cursos_externos, dict):
            cursos_externos = cursos_externos.get("items") or cursos_externos.get("data") or []
        if isinstance(relaciones, dict):
            relaciones = relaciones.get("items") or relaciones.get("data") or []

        usuario_externo = next(
            (
                u
                for u in usuarios
                if str(u.get("email", "")).strip().lower() == email.strip().lower()
            ),
            None,
        )
        if usuario_externo is None:
            return False

        nombre = str(usuario_externo.get("usuario", "Usuario")).strip()
        partes = nombre.split(maxsplit=1)
        nombre_alumno = partes[0] if partes else "Usuario"
        apellidos = partes[1] if len(partes) > 1 else ""

        cursos, _ = _sincronizar_catalogo(db, cursos_externos)
        alumno = db.scalar(
            select(Alumno).where(
                func.lower(Alumno.email_institucional) == email.strip().lower()
            )
        )
        if alumno is None:
            alumno = Alumno(
                nombre=nombre_alumno,
                apellidos=apellidos,
                email_institucional=email.strip().lower(),
                activo=bool(usuario_externo.get("estadoUsuario", True)),
            )
            db.add(alumno)
        else:
            if not alumno.nombre:
                alumno.nombre = nombre_alumno
            if not alumno.apellidos:
                alumno.apellidos = apellidos
            alumno.activo = bool(usuario_externo.get("estadoUsuario", True))

        _sincronizar_matriculas(db, alumno, usuario_externo, cursos, relaciones)
        db.commit()
        return True


async def sincronizar_todos_usuarios_externos(
    db: Session,
    token_admin: str,
) -> dict[str, int]:
    """Carga masiva idempotente de usuarios activos y sus asignaciones externas."""
    base = settings.external_api_base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {token_admin}"}

    async with crear_cliente_externo() as client:
        usuarios_respuesta = await client.get(
            f"{base}/api/Admin/UsuariosActivos", headers=headers
        )
        cursos_respuesta = await client.get(f"{base}/api/Cursos", headers=headers)
        relaciones_respuesta = await client.get(
            f"{base}/api/CursosUsuarios", headers=headers
        )

        usuarios_respuesta.raise_for_status()
        cursos_respuesta.raise_for_status()
        relaciones_respuesta.raise_for_status()

        usuarios = usuarios_respuesta.json()
        cursos_externos = cursos_respuesta.json()
        relaciones = relaciones_respuesta.json()

    cursos, nuevos = _sincronizar_catalogo(db, cursos_externos)
    contadores = {"usuarios": 0, "cursos": nuevos, "asignaciones": 0}

    # UsuariosActivos puede devolver varias filas para el mismo idUsuario.
    for usuario in {int(u["idUsuario"]): u for u in usuarios}.values():
        email = str(usuario.get("email", "")).strip().lower()
        if not email:
            continue

        nombre_completo = str(usuario.get("usuario", "Usuario")).strip()
        partes = nombre_completo.split(maxsplit=1)
        nombre = partes[0] if partes else "Usuario"
        apellidos = partes[1] if len(partes) > 1 else ""

        alumno = db.scalar(
            select(Alumno).where(func.lower(Alumno.email_institucional) == email)
        )
        if alumno is None:
            alumno = Alumno(
                nombre=nombre,
                apellidos=apellidos,
                email_institucional=email,
                activo=bool(usuario.get("estadoUsuario", True)),
            )
            db.add(alumno)
            contadores["usuarios"] += 1
        else:
            alumno.nombre = nombre or alumno.nombre
            alumno.apellidos = apellidos or alumno.apellidos
            alumno.activo = bool(usuario.get("estadoUsuario", True))

        contadores["asignaciones"] += _sincronizar_matriculas(
            db, alumno, usuario, cursos, relaciones
        )

    db.commit()
    return contadores


def _obtener_cursos(db: Session, id_alumno: int) -> List[CursoUsuarioTajamar]:
    stmt = (
        select(CursoUsuarioTajamar)
        .where(
            CursoUsuarioTajamar.id_alumno == id_alumno,
            CursoUsuarioTajamar.activo,
            CursoUsuarioTajamar.curso.has(Curso.activo == True),  # noqa: E712
        )
        .order_by(CursoUsuarioTajamar.id_cursos_tajamar.asc())
    )
    return list(db.scalars(stmt).unique().all())


def curso_out(curso_usuario: CursoUsuarioTajamar) -> CursoUsuarioOut:
    return CursoUsuarioOut(
        id_cursos_tajamar=curso_usuario.id_cursos_tajamar,
        id_curso=curso_usuario.id_curso,
        codigo_curso=curso_usuario.curso.codigo_curso,
        nombre_curso=curso_usuario.curso.nombre_curso,
        anio_academico=curso_usuario.curso.anio_academico,
        rol=curso_usuario.alumno.rol.nombre_rol,
    )


def _token_para(alumno: Alumno, curso_usuario: CursoUsuarioTajamar, id_rol_externo: int) -> str:
    return crear_access_token(
        email=alumno.email_institucional,
        id_alumno=alumno.id_alumno,
        id_cursos_tajamar=curso_usuario.id_cursos_tajamar,
        id_curso=curso_usuario.id_curso,
        codigo_curso=curso_usuario.curso.codigo_curso,
        rol=curso_usuario.alumno.rol.nombre_rol,
        id_rol_externo=id_rol_externo,
    )


async def login(db: Session, datos: LoginRequest) -> LoginResponse:
    credenciales = await autenticar_externo(str(datos.userName), datos.password)
    email = str(datos.userName).strip().lower()

    if settings.external_sync_enabled:
        try:
            sincronizado = await sincronizar_usuario_externo(db, email)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
            db.rollback()
            raise BadGatewayError("No se pudo consultar la matrícula en Tajamar.") from exc
        if not sincronizado:
            raise ForbiddenError("No se pudo verificar una matrícula activa en Tajamar.")

    alumno = db.scalar(
        select(Alumno).where(
            func.lower(Alumno.email_institucional) == email,
            Alumno.activo == True,  # noqa: E712
        )
    )
    if alumno is None:
        raise ForbiddenError(
            "El usuario no está dado de alta en CampusFlow (USUARIOSTAJAMAR). "
            "Contacta con la administración del centro."
        )

    cursos = _obtener_cursos(db, alumno.id_alumno)
    if not cursos:
        raise ForbiddenError(
            "El usuario autenticado no tiene ningún curso asignado en CURSOSUSUARIOSTAJAMAR."
        )

    activo = cursos[0]
    token = _token_para(alumno, activo, credenciales.idrole)

    return LoginResponse(
        access_token=token,
        external_token=credenciales.response,
        role=credenciales.role,
        idrole=credenciales.idrole,
        id_cursos_tajamar_activo=activo.id_cursos_tajamar,
        cursos_disponibles=[curso_out(curso) for curso in cursos],
        requiere_seleccion_curso=len(cursos) > 1,
    )


def seleccionar_curso(
    db: Session, sesion: TokenPayload, id_cursos_tajamar: int
) -> SeleccionarCursoResponse:
    cursos = _obtener_cursos(db, sesion.id_alumno)
    elegido = next((c for c in cursos if c.id_cursos_tajamar == id_cursos_tajamar), None)
    if elegido is None:
        raise ForbiddenError(
            "El curso seleccionado no pertenece al usuario autenticado o no está activo."
        )

    alumno = db.get(Alumno, sesion.id_alumno)
    if alumno is None:
        raise ForbiddenError("El alumno de la sesión ya no existe.")

    token = _token_para(alumno, elegido, sesion.id_rol_externo)
    return SeleccionarCursoResponse(
        access_token=token,
        id_cursos_tajamar_activo=elegido.id_cursos_tajamar,
        curso_activo=curso_out(elegido),
        cursos_disponibles=[curso_out(curso) for curso in cursos],
        requiere_seleccion_curso=False,
    )


def _resumen_trayecto(db: Session, sesion: TokenPayload) -> TrayectoActivoResumenOut | None:
    trayecto = db.scalar(
        select(Trayecto)
        .where(
            Trayecto.conductor_id_curso_tajamar == sesion.id_cursos_tajamar,
            Trayecto.estado_administrativo == EstadoTrayecto.ACTIVO,
        )
        .order_by(Trayecto.fecha_hora_salida.asc())
        .limit(1)
    )
    rol = "CONDUCTOR"
    if trayecto is None:
        trayecto = db.scalar(
            select(Trayecto)
            .join(PasajeroTrayecto, PasajeroTrayecto.id_trayecto == Trayecto.id_trayecto)
            .where(
                PasajeroTrayecto.id_curso_tajamar_pasajero == sesion.id_cursos_tajamar,
                PasajeroTrayecto.estado_participacion == EstadoParticipacion.UNIDO,
                Trayecto.estado_administrativo == EstadoTrayecto.ACTIVO,
            )
            .order_by(Trayecto.fecha_hora_salida.asc())
            .limit(1)
        )
        rol = "PASAJERO"

    if trayecto is None:
        return None

    return TrayectoActivoResumenOut(
        id_trayecto=trayecto.id_trayecto,
        rol=rol,  # type: ignore[arg-type]
        tipo_trayecto=trayecto.tipo_trayecto,
        modalidad=trayecto.modalidad,
        origen=trayecto.origen.direccion_texto,
        destino=trayecto.destino.direccion_texto,
        fecha_hora_salida=trayecto.fecha_hora_salida,
        fecha_hora_regreso=trayecto.fecha_hora_regreso,
        estado_administrativo=trayecto.estado_administrativo,
    )


def _resumen_grupos(db: Session, sesion: TokenPayload) -> List[GrupoActivoResumenOut]:
    stmt = (
        select(GrupoHackathon)
        .join(MiembroGrupoHackathon, MiembroGrupoHackathon.id_grupo == GrupoHackathon.id_grupo)
        .join(Evento, Evento.id_evento == GrupoHackathon.id_evento)
        .where(
            MiembroGrupoHackathon.id_curso_tajamar == sesion.id_cursos_tajamar,
            MiembroGrupoHackathon.estado_miembro == EstadoMiembro.ACTIVO,
            Evento.estado.in_(EstadoEvento.ABIERTOS),
        )
    )
    grupos = db.scalars(stmt).unique().all()
    resultado: List[GrupoActivoResumenOut] = []
    for grupo in grupos:
        activos = [m for m in grupo.miembros if m.estado_miembro == EstadoMiembro.ACTIVO]
        resultado.append(
            GrupoActivoResumenOut(
                id_grupo=grupo.id_grupo,
                id_evento=grupo.id_evento,
                nombre_grupo=grupo.nombre_grupo,
                nombre_evento=grupo.evento.titulo,
                plazas_ocupadas=len(activos),
                max_miembros=grupo.max_miembros,
                grupo_completo=len(activos) >= grupo.max_miembros,
            )
        )
    return resultado


def obtener_me(db: Session, sesion: TokenPayload) -> MeResponse:
    alumno = db.get(Alumno, sesion.id_alumno)
    if alumno is None or not alumno.activo:
        raise ForbiddenError("El alumno de la sesión no está activo en CampusFlow.")

    cursos = _obtener_cursos(db, alumno.id_alumno)
    actual = next(
        (c for c in cursos if c.id_cursos_tajamar == sesion.id_cursos_tajamar), None
    )
    if actual is None:
        raise ForbiddenError(
            "El curso activo del token ya no está asignado al usuario en CURSOSUSUARIOSTAJAMAR."
        )

    return MeResponse(
        alumno=AlumnoPerfilOut.model_validate(alumno),
        curso_actual=curso_out(actual),
        cursos_disponibles=[curso_out(curso) for curso in cursos],
        trayecto_activo=_resumen_trayecto(db, sesion),
        grupos_hackathon_activos=_resumen_grupos(db, sesion),
    )
