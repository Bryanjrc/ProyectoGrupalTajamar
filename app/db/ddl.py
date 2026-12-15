"""Instalación del mismo esquema SQL Server en desarrollo, pruebas y despliegue."""
import re
from contextlib import closing
from pathlib import Path

from sqlalchemy.engine import Connection

SQL = Path(__file__).resolve().parents[2] / "sql"


def ejecutar_sql(conn: Connection, archivo: str) -> None:
    script = (SQL / archivo).read_text(encoding="utf-8-sig")
    for lote in re.split(r"(?im)^\s*GO\s*$", script):
        if lote.strip():
            # sp_rename genera varios mensajes; consumirlos para detectar errores posteriores.
            # El context manager de pyodbc hace commit al salir; solo cerrar el cursor.
            with closing(conn.connection.cursor()) as cursor:
                cursor.execute(lote)
                while cursor.nextset():
                    pass
