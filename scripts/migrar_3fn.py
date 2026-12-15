"""Migración transaccional del esquema de CampusFlow. Requiere copia de seguridad previa."""
import argparse

from app.db.ddl import ejecutar_sql
from app.db.session import engine


def migrar(base: str, aplicar: bool) -> None:
    with engine.connect() as conn:
        tx = conn.begin()
        if conn.dialect.name != "mssql" or conn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != base:
            raise RuntimeError("La conexión no corresponde a la base SQL Server indicada")
        conn.exec_driver_sql("SET XACT_ABORT ON; SET NOCOUNT ON; SET ANSI_WARNINGS ON")
        if conn.exec_driver_sql("SELECT OBJECT_ID('dbo.ALUMNOS','U')").scalar_one() is None:
            raise RuntimeError("No se encontró el esquema anterior")
        conn.exec_driver_sql("""
            SELECT IdCursosTajamar,IdAlumno,IdCurso,IdRol INTO #activas
            FROM dbo.CURSOSUSUARIOSTAJAMAR WITH (TABLOCKX) WHERE Activo=1;
        """)
        ejecutar_sql(conn, "00_migrar_3fn.sql")
        ejecutar_sql(conn, "01_schema_sqlserver.sql")
        conn.exec_driver_sql("""
            INSERT campusflow.VinculosCurso(IDCURSO,CodigoCurso,IdEtiqueta,FechasEstimadas)
            SELECT IdCurso,CodigoCurso,IdEtiqueta,1 FROM #codigos;
            INSERT campusflow.Bajas(IDCURSOSUSUARIOS) SELECT IdCursosTajamar FROM #bajas;
            IF EXISTS (SELECT * FROM #activas EXCEPT
                       SELECT m.IDCURSOSUSUARIOS,m.IDUSUARIO,m.IDCURSO,u.IDROLE
                       FROM dbo.CURSOSUSUARIOSTAJAMAR m JOIN dbo.USUARIOSTAJAMAR u ON u.IDUSUARIO=m.IDUSUARIO)
                THROW 51006, 'Diferencias en las matrículas activas', 1;
            IF EXISTS (SELECT 1 FROM dbo.VW_TRAYECTOS_ESTADO WHERE PlazasDisponibles<0)
                OR EXISTS (SELECT 1 FROM dbo.VW_GRUPOS_HACKATHON WHERE MiembrosActivos>MaxMiembros)
                THROW 51007, 'Revisar los cupos antes de migrar', 1;
        """)
        if aplicar:
            tx.commit()
            print(f"{base}: migración confirmada")
        else:
            tx.rollback()
            if conn.exec_driver_sql("SELECT OBJECT_ID('dbo.ALUMNOS','U')").scalar_one() is None:
                raise RuntimeError("No se pudo verificar la reversión")
            print(f"{base}: ensayo correcto, cambios revertidos")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--aplicar", action="store_true")
    args = parser.parse_args()
    migrar(args.base, args.aplicar)
