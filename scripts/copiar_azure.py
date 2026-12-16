"""Copia inicial de una base local de CampusFlow a Azure SQL sin sobrescribir datos."""
import argparse
import os

from sqlalchemy import DateTime, Table
from sqlalchemy.engine import Connection, make_url

from app.db.ddl import ejecutar_sql
from app.db.models import Base
from app.db.session import engine, motor_azure


def copiar_tabla(origen: Connection, destino: Connection, tabla: Table) -> int:
    nombre = f"[{tabla.schema or 'dbo'}].[{tabla.name}]"
    columnas = ", ".join(f"[{col.name}]" for col in tabla.columns)
    # ISO 126 conserva el séptimo decimal de DATETIME2 que datetime de Python pierde.
    campos = ", ".join(
        f"CONVERT(varchar(33),[{col.name}],126)" if isinstance(col.type, DateTime)
        else f"[{col.name}]" for col in tabla.columns
    )
    orden = ", ".join(f"[{col.name}]" for col in tabla.primary_key)
    consulta = f"SELECT {campos} FROM {nombre} ORDER BY {orden}"
    filas = origen.exec_driver_sql(consulta).all()
    identidad = tabla.autoincrement_column
    if identidad is not None:
        destino.exec_driver_sql(f"SET IDENTITY_INSERT {nombre} ON")
    valores = "(" + ", ".join("?" for _ in tabla.columns) + ")"
    lote = min(500, 2000 // len(tabla.columns))
    for i in range(0, len(filas), lote):
        bloque = filas[i:i+lote]
        destino.exec_driver_sql(
            f"INSERT INTO {nombre} ({columnas}) VALUES " + ", ".join([valores] * len(bloque)),
            tuple(valor for fila in bloque for valor in fila),
        )
    if identidad is not None:
        destino.exec_driver_sql(f"SET IDENTITY_INSERT {nombre} OFF")
        ultimo = origen.exec_driver_sql(f"SELECT IDENT_CURRENT('{nombre}')").scalar_one()
        if filas and ultimo > max(fila._mapping[identidad.name] for fila in filas):
            destino.exec_driver_sql(f"DBCC CHECKIDENT ('{nombre}', RESEED, {int(ultimo)})")
    if filas != destino.exec_driver_sql(consulta).all():
        raise RuntimeError(f"No coinciden los datos de {nombre}")
    return len(filas)


def copiar(base: str, aplicar: bool) -> None:
    url = os.environ["AZURE_DB_URL"]
    config = make_url(url)
    if not (config.host or "").lower().endswith(".database.windows.net") or config.database != base:
        raise ValueError("Revisa el servidor y la base de destino de Azure SQL")
    if config.query.get("Encrypt") != "yes" or config.query.get("TrustServerCertificate") != "no":
        raise ValueError("Azure SQL requiere Encrypt=yes y TrustServerCertificate=no")
    azure = motor_azure(url)
    with engine.connect().execution_options(isolation_level="SERIALIZABLE") as origen, azure.connect() as destino:
        tx = destino.begin()
        if destino.exec_driver_sql("SELECT DB_NAME()").scalar_one() != base:
            raise RuntimeError("Base de destino incorrecta")
        tablas = Base.metadata.sorted_tables
        objetos = {(s.lower(), n.lower()) for s, n in destino.exec_driver_sql(
            "SELECT SCHEMA_NAME(schema_id), name FROM sys.objects WHERE is_ms_shipped=0"
        )}
        reservados = {(t.schema or "dbo", t.name.lower()) for t in tablas}
        reservados.update(("dbo", n) for n in (
            "vw_trayectos_estado", "vw_grupos_hackathon", "tr_miembros_cupo", "tr_pasajeros_cupo"
        ))
        if objetos & reservados:
            raise RuntimeError("Ya existen objetos de CampusFlow en el destino. No se sobrescriben.")
        ejecutar_sql(destino, "01_schema_sqlserver.sql")
        for tabla in tablas:
            print(tabla.fullname, copiar_tabla(origen, destino, tabla))
        if aplicar:
            tx.commit()
            print("Copia verificada y confirmada.")
        else:
            tx.rollback()
            print("Ensayo verificado y revertido.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--aplicar", action="store_true")
    args = parser.parse_args()
    copiar(args.base, args.aplicar)
