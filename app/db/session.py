"""Engine de SQLAlchemy y fábrica de sesiones.

Soporta SQL Server (mssql+pyodbc) y SQLite solo durante las pruebas.
En SQLite las operaciones que necesitan comprobar un
cupo antes de insertar abren la transacción con BEGIN IMMEDIATE (ver
services/comunes.py) para serializar escrituras concurrentes.
"""

from time import sleep
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool, StaticPool

from app.core.config import settings


def motor_azure(url: str, *, echo: bool = False) -> Engine:
    import pyodbc

    # Ambos pools pueden mantener activa una base serverless sin tráfico.
    pyodbc.pooling = False
    motor = create_engine(
        url, echo=echo, hide_parameters=True, poolclass=NullPool,
        connect_args={"timeout": 60},
    )

    @event.listens_for(motor, "do_connect")
    def conectar(dialect, _record, args, kwargs):
        # 40613: reanudación. Reintentar solo la conexión, nunca transacciones.
        for espera in (5, 10, 20, 30, 0):
            try:
                return dialect.connect(*args, **kwargs)
            except pyodbc.Error as exc:
                if not espera or "40613" not in str(exc):
                    raise
                sleep(espera)

    return motor


def _crear_engine() -> Engine:
    url = settings.db_url
    opciones: dict = {"echo": settings.db_echo, "future": True, "hide_parameters": True}

    if settings.environment == "test" and url.startswith("sqlite"):
        opciones["connect_args"] = {"check_same_thread": False, "timeout": 30}
        if url in ("sqlite://", "sqlite:///:memory:"):
            opciones["poolclass"] = StaticPool
        engine = create_engine(url, **opciones)

        @event.listens_for(engine, "connect")
        def _configurar_sqlite(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=30000")
            try:
                cursor.execute("PRAGMA journal_mode=WAL")
            except Exception:  # pragma: no cover - bases en memoria
                pass
            cursor.close()

        return engine.execution_options(schema_translate_map={"campusflow": None})

    if not url.startswith("mssql+pyodbc://"):
        raise RuntimeError("Configura DB_URL para SQL Server con mssql+pyodbc. SQLite solo se admite en pruebas.")
    if (make_url(url).host or "").lower().endswith(".database.windows.net"):
        return motor_azure(url, echo=settings.db_echo)
    opciones["pool_pre_ping"] = True
    return create_engine(url, **opciones)


engine: Engine = _crear_engine()

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """Dependencia FastAPI: abre una sesión y garantiza su cierre."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
