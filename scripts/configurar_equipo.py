"""Primera instalación de un cliente de CampusFlow con la base compartida."""
import os
import secrets
import sys
from getpass import getpass
from pathlib import Path

import pyodbc
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import DBAPIError

ROOT = Path(__file__).resolve().parents[1]
DRIVER = "ODBC Driver 18 for SQL Server"
SERVIDOR = "sqlbryan3597.database.windows.net"
BASE = "AZURETAJAMAR"


def main() -> None:
    if DRIVER not in pyodbc.drivers():
        raise SystemExit("Instala Microsoft ODBC Driver 18 para SQL Server y vuelve a intentarlo.")
    archivo = ROOT / ".env"
    if not archivo.exists():
        if not sys.stdin.isatty():
            raise SystemExit("Abre instalar.bat en una ventana interactiva para introducir tus datos.")
        print("Usa tu usuario SQL de CampusFlow, no tu correo de Tajamar.")
        usuario = input("Usuario SQL: ").strip()
        if not usuario:
            raise SystemExit("Falta el usuario SQL.")
        clave = getpass("Contraseña SQL (no se muestra al escribir): ")
        if not clave:
            raise SystemExit("Falta la contraseña SQL.")
        url = URL.create(
            "mssql+pyodbc", username=usuario, password=clave, host=SERVIDOR, port=1433,
            database=BASE, query={"driver": DRIVER, "Encrypt": "yes", "TrustServerCertificate": "no"},
        )
        os.environ["DB_URL"] = url.render_as_string(hide_password=False)
        os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
    else:
        print("Se conservará tu archivo .env actual.")

    from app.db.session import engine

    destino = make_url(engine.url)
    if destino.host != SERVIDOR or destino.database != BASE:
        raise SystemExit("Tu configuración apunta a otra base. Revisa DB_URL antes de continuar.")
    print("Conectando... Azure puede tardar un minuto en reactivarse.")
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT TOP (1) IdEvento FROM dbo.EVENTOS").first()
            conn.exec_driver_sql("SELECT TOP (1) IDCURSOSUSUARIOS FROM dbo.CURSOSUSUARIOSTAJAMAR").first()
            roles = conn.exec_driver_sql(
                "SELECT IS_ROLEMEMBER('campusflow_runtime'), IS_ROLEMEMBER('db_owner')"
            ).one()
            if roles[0] != 1 and roles[1] != 1:
                raise SystemExit(
                    "Tu cuenta necesita el rol campusflow_runtime o permisos db_owner."
                )
    except DBAPIError as exc:
        causa = str(getattr(exc, "orig", exc))
        # La causa no contiene la contraseña; ayuda a distinguir red, login y permisos.
        raise SystemExit(
            "No se pudo acceder a Azure SQL.\n"
            f"Detalle del servidor: {causa}\n"
            "Comprueba que el usuario sea adminsql o campusflow_app y que la contraseña sea la compartida."
        ) from None

    if not archivo.exists():
        with archivo.open("x", encoding="utf-8") as salida:
            salida.write(
                f"DB_URL={os.environ['DB_URL']}\nJWT_SECRET={os.environ['JWT_SECRET']}\n"
                "AUTO_CREATE_TABLES=false\nSEED_CATALOGOS=false\nEXTERNAL_SYNC_ENABLED=false\n"
            )
    print("Conexión a AZURETAJAMAR verificada.")


if __name__ == "__main__":
    main()
