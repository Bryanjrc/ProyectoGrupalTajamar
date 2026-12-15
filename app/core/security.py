"""Gestión del JWT propio de CampusFlow y dependencia de sesión."""

from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.db.models import Alumno, Curso, CursoUsuarioTajamar
from app.db.session import get_db
from app.schemas.auth import TokenPayload

bearer_scheme = HTTPBearer(auto_error=False)


def crear_access_token(
    *,
    email: str,
    id_alumno: int,
    id_cursos_tajamar: int,
    id_curso: int,
    codigo_curso: str,
    rol: str,
    id_rol_externo: int,
) -> str:
    """Emite un JWT firmado con el curso activo del usuario."""
    ahora = datetime.now(timezone.utc)
    expira = ahora + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": email,
        "id_alumno": id_alumno,
        "id_cursos_tajamar": id_cursos_tajamar,
        "id_curso": id_curso,
        "codigo_curso": codigo_curso,
        "rol": rol,
        "id_rol_externo": id_rol_externo,
        "iat": int(ahora.timestamp()),
        "exp": int(expira.timestamp()),
        "tipo": "access",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decodificar_token(token: str) -> TokenPayload:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("El token de sesión ha caducado. Vuelve a iniciar sesión.") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Token de sesión inválido.") from exc

    try:
        sesion = TokenPayload.model_validate(payload)
    except ValidationError as exc:
        raise UnauthorizedError("El contenido del token de sesión no es válido.") from exc

    if sesion.tipo != "access":
        raise UnauthorizedError("Tipo de token no válido.")
    return sesion


def get_current_session(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> TokenPayload:
    """Valida el Bearer token y comprueba que el curso activo siga vigente.

    El JWT puede haber sido emitido antes de que el centro desactive la
    matrícula del alumno. En ese caso devolvemos 403, nunca permitimos crear
    datos con un IDCURSOSTAJAMAR que ya no exista.
    """
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Token de acceso requerido.")

    sesion = decodificar_token(credentials.credentials)

    curso_activo = db.execute(
        select(CursoUsuarioTajamar.id_alumno, CursoUsuarioTajamar.id_curso, Alumno.email_institucional)
        .join(Alumno, Alumno.id_alumno == CursoUsuarioTajamar.id_alumno)
        .where(
            CursoUsuarioTajamar.id_cursos_tajamar == sesion.id_cursos_tajamar,
            # MSSQL no admite "IS 1": con == True SQLAlchemy compila "= 1".
            CursoUsuarioTajamar.activo == True,  # noqa: E712
            CursoUsuarioTajamar.curso.has(Curso.activo == True),  # noqa: E712
            Alumno.activo == True,  # noqa: E712
        )
    ).one_or_none()
    if curso_activo is None:
        raise ForbiddenError(
            "El usuario autenticado no tiene un curso activo asignado en "
            "CURSOSUSUARIOSTAJAMAR."
        )
    alumno, curso, email = curso_activo
    if (alumno, curso, email.casefold()) != (sesion.id_alumno, sesion.id_curso, sesion.sub.casefold()):
        raise UnauthorizedError("La matrícula de la sesión ha cambiado. Vuelve a iniciar sesión.")
    return sesion
