"""Servicio de autenticación delegada en la API externa de Tajamar."""

import re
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
    CursoUsuarioTajamar,
    EstadoEvento,
    EstadoGrupo,
    EstadoMiembro,
    EstadoParticipacion,
    EstadoTrayecto,
    Evento,
    GrupoHackathon,
    MiembroGrupoHackathon,
    PasajeroTrayecto,
    Rol,
    Trayecto,
    ahora_bd,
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


def _anio_academico(curso: dict[str, Any]) -> str:
    # Algunos cursos de Tajamar tienen ambas fechas en el año de inicio.
    periodo = re.search(r"\b(\d{4})\s*[-/]\s*(\d{4})\b", str(curso.get("nombre", "")))
    if periodo:
        return f"{periodo[1]}-{periodo[2]}"
    inicio = str(curso.get("fechaInicio") or "")[:4]
    fin = str(curso.get("fechaFin") or "")[:4]
    if len(inicio) == len(fin) == 4 and inicio.isdigit() and fin.isdigit():
        return f"{inicio}-{fin}"
    return "Sin definir"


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
                fecha_alta=ahora_bd(),
            )
            db.add(alumno)
            db.flush()
        else:
            if not alumno.nombre:
                alumno.nombre = nombre_alumno
            if not alumno.apellidos:
                alumno.apellidos = apellidos
            alumno.activo = bool(usuario_externo.get("estadoUsuario", True))

        rol_externo = str(usuario_externo.get("role", "ALUMNO")).strip() or "ALUMNO"
        rol = db.scalar(select(Rol).where(Rol.nombre_rol == rol_externo))
        if rol is None:
            rol = Rol(nombre_rol=rol_externo)
            db.add(rol)
            db.flush()

        id_usuario_externo = int(usuario_externo["idUsuario"])
        relaciones_usuario = [
            r for r in relaciones
            if int(r.get("idUsuario", 0)) == id_usuario_externo
        ]

        for relacion in relaciones_usuario:
            id_curso_externo = int(relacion.get("idCurso", 0))
            curso_externo = next(
                (c for c in cursos_externos if int(c.get("idCurso", 0)) == id_curso_externo),
                None,
            )
            if curso_externo is None:
                continue

            codigo = f"EXT-{id_curso_externo}"[:20]
            curso = db.scalar(select(Curso).where(Curso.codigo_curso == codigo))
            if curso is None:
                curso = Curso(
                    codigo_curso=codigo,
                    nombre_curso=str(curso_externo.get("nombre", "Curso externo"))[:150],
                    anio_academico=_anio_academico(curso_externo),
                )
                db.add(curso)
                db.flush()

            asignacion = db.scalar(
                select(CursoUsuarioTajamar).where(
                    CursoUsuarioTajamar.id_alumno == alumno.id_alumno,
                    CursoUsuarioTajamar.id_curso == curso.id_curso,
                )
            )
            if asignacion is None:
                db.add(
                    CursoUsuarioTajamar(
                        id_alumno=alumno.id_alumno,
                        id_curso=curso.id_curso,
                        id_rol=rol.id_rol,
                        activo=True,
                    )
                )

        sincronizar_etiquetas_cursos(db)
        db.commit()
        return True


async def sincronizar_todos_usuarios_externos(
    db: Session,
    token_admin: str,
) -> dict[str, int]:
    """Carga masiva idempotente de usuarios activos y sus asignaciones externas."""
    base = settings.external_api_base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {token_admin}"}

    async with httpx.AsyncClient(timeout=settings.external_auth_timeout) as client:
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

    contadores = {"usuarios": 0, "cursos": 0, "asignaciones": 0}

    rol = db.scalar(select(Rol).where(Rol.nombre_rol == "ALUMNO"))
    if rol is None:
        rol = Rol(nombre_rol="ALUMNO")
        db.add(rol)
        db.flush()

    for usuario in usuarios:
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
                fecha_alta=ahora_bd(),
            )
            db.add(alumno)
            db.flush()
            contadores["usuarios"] += 1
        else:
            alumno.nombre = nombre or alumno.nombre
            alumno.apellidos = apellidos or alumno.apellidos
            alumno.activo = bool(usuario.get("estadoUsuario", True))

        id_usuario_externo = int(usuario.get("idUsuario", 0))
        relaciones_usuario = [
            r for r in relaciones if int(r.get("idUsuario", 0)) == id_usuario_externo
        ]

        for relacion in relaciones_usuario:
            id_curso_externo = int(relacion.get("idCurso", 0))
            curso_externo = next(
                (
                    c
                    for c in cursos_externos
                    if int(c.get("idCurso", 0)) == id_curso_externo
                ),
                None,
            )
            if curso_externo is None:
                continue

            codigo = f"EXT-{id_curso_externo}"[:20]
            curso = db.scalar(select(Curso).where(Curso.codigo_curso == codigo))
            if curso is None:
                curso = Curso(
                    codigo_curso=codigo,
                    nombre_curso=str(curso_externo.get("nombre", "Curso externo"))[:150],
                    anio_academico=_anio_academico(curso_externo),
                )
                db.add(curso)
                db.flush()
                contadores["cursos"] += 1

            asignacion = db.scalar(
                select(CursoUsuarioTajamar).where(
                    CursoUsuarioTajamar.id_alumno == alumno.id_alumno,
                    CursoUsuarioTajamar.id_curso == curso.id_curso,
                )
            )
            if asignacion is None:
                db.add(
                    CursoUsuarioTajamar(
                        id_alumno=alumno.id_alumno,
                        id_curso=curso.id_curso,
                        id_rol=rol.id_rol,
                        activo=True,
                    )
                )
                contadores["asignaciones"] += 1

    sincronizar_etiquetas_cursos(db)
    db.commit()
    return contadores


def _obtener_cursos(db: Session, id_alumno: int) -> List[CursoUsuarioTajamar]:
    stmt = (
        select(CursoUsuarioTajamar)
        .where(
            CursoUsuarioTajamar.id_alumno == id_alumno,
            CursoUsuarioTajamar.activo == True,  # noqa: E712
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
        rol=curso_usuario.rol.nombre_rol,
    )


def _token_para(alumno: Alumno, curso_usuario: CursoUsuarioTajamar, id_rol_externo: int) -> str:
    return crear_access_token(
        email=alumno.email_institucional,
        id_alumno=alumno.id_alumno,
        id_cursos_tajamar=curso_usuario.id_cursos_tajamar,
        id_curso=curso_usuario.id_curso,
        codigo_curso=curso_usuario.curso.codigo_curso,
        rol=curso_usuario.rol.nombre_rol,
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
            "El usuario no está dado de alta en CampusFlow (ALUMNOS). "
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
            GrupoHackathon.estado == EstadoGrupo.ACTIVO,
            Evento.estado == EstadoEvento.ACTIVO,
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
