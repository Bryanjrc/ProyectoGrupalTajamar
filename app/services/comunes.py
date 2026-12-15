"""Utilidades compartidas por los servicios."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Select, text
from sqlalchemy.orm import Session

from app.db.models import CursoUsuarioTajamar
from app.schemas.common import UsuarioBasicoOut


def normalizar_datetime(valor: Optional[datetime]) -> Optional[datetime]:
    """Convierte una fecha con zona horaria a UTC naive (tipo DATETIME2)."""
    if valor is None:
        return None
    if valor.tzinfo is not None:
        return valor.astimezone(timezone.utc).replace(tzinfo=None)
    return valor


def usuario_basico(curso_usuario: CursoUsuarioTajamar) -> UsuarioBasicoOut:
    return UsuarioBasicoOut(
        id_cursos_tajamar=curso_usuario.id_cursos_tajamar,
        nombre=curso_usuario.alumno.nombre,
        apellidos=curso_usuario.alumno.apellidos,
        codigo_curso=curso_usuario.curso.codigo_curso,
        rol=curso_usuario.alumno.rol.nombre_rol,
    )


def bloqueo_actualizacion(stmt: Select, entidad, db: Session) -> Select:
    """Aplica WITH (UPDLOCK, HOLDLOCK) en SQL Server y FOR UPDATE en otros motores.

    En SQLite se abre la transacción con BEGIN IMMEDIATE para serializar las
    comprobaciones de cupo/plazas y el INSERT posterior. Debe invocarse antes
    de cualquier sentencia DML de la transacción (los SELECT previos de
    pysqlite no abren transacción).
    """
    dialecto = db.get_bind().dialect.name
    if dialecto == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
    if dialecto == "mssql":
        return stmt.with_hint(entidad, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    return stmt.with_for_update()
