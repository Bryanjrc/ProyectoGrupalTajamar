"""Engine de SQLAlchemy y fábrica de sesiones.

Soporta SQL Server (mssql+pyodbc) como motor principal y SQLite como modo de
desarrollo/pruebas local. En SQLite las operaciones que necesitan comprobar un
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
    opciones: dict = {"echo": settings.db_echo, "future": True}

    if url.startswith("sqlite"):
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

        return engine

    # SQL Server u otro motor compatible con pyodbc
    opciones["pool_pre_ping"] = True
    opciones["pool_recycle"] = 300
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
