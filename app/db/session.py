"""Engine de SQLAlchemy y fábrica de sesiones.

Soporta SQL Server (mssql+pyodbc) y SQLite solo durante las pruebas.
En SQLite las operaciones que necesitan comprobar un
cupo antes de insertar abren la transacción con BEGIN IMMEDIATE (ver
services/comunes.py) para serializar escrituras concurrentes.
"""

from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings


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
