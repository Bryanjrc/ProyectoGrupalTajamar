"""Instancia FastAPI de Tajamar CampusFlow."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import DBAPIError, IntegrityError, SQLAlchemyError

from app.api.v1.router import router as api_v1_router
from app.core.config import PROJECT_ROOT, settings
from app.db.seed import crear_tablas, seed_catalogos
from app.db.session import SessionLocal, engine

logger = logging.getLogger("tajamar_campusflow")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if engine.dialect.name == "mssql":
        with engine.connect() as conn:
            servidor, base = conn.exec_driver_sql("SELECT @@SERVERNAME, DB_NAME()").one()
            logging.getLogger("uvicorn.error").info("SQL Server: %s | Base: %s", servidor, base)
    if settings.auto_create_tables:
        crear_tablas()
    if settings.seed_catalogos:
        with SessionLocal() as db:
            seed_catalogos(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "API backend de Tajamar CampusFlow: movilidad compartida (carpooling) "
        "y calendario académico (conferencias y hackathons)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_request: Request, exc: IntegrityError) -> JSONResponse:
    logger.warning("Conflicto de integridad en base de datos: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "detail": "La operación entra en conflicto con el estado actual de los datos."
        },
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_error_handler(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.exception("Error de base de datos no controlado")
    if isinstance(exc, DBAPIError) and "08001" in str(exc.orig):
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Azure SQL se está reactivando. Espera unos segundos y vuelve a intentarlo."},
        )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Error interno al acceder a la base de datos."},
    )


app.include_router(api_v1_router, prefix=settings.api_v1_prefix)


# Sirve el build de Angular si existe. Esto permite un despliegue local o
# contenerizado de un solo servicio (FastAPI + SPA) sin cambiar las rutas API.
frontend_dir = (PROJECT_ROOT / settings.frontend_dist_dir).resolve()
frontend_index = frontend_dir / "index.html"


@app.get("/", include_in_schema=False, response_model=None)
def root() -> dict | FileResponse:
    if frontend_index.is_file():
        return FileResponse(frontend_index)
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "api": settings.api_v1_prefix,
    }


@app.get("/{full_path:path}", include_in_schema=False)
def angular_spa_fallback(full_path: str):
    """Fallback del router Angular para enlaces directos (ej. /eventos/42)."""
    if not frontend_index.is_file():
        return JSONResponse(status_code=404, content={"detail": "No encontrado"})

    prefijo = settings.api_v1_prefix.strip("/")
    if full_path.partition("/")[0] in {"api", "docs", "openapi.json", "redoc"} or (
        full_path == prefijo or full_path.startswith(f"{prefijo}/")
    ):
        return JSONResponse(status_code=404, content={"detail": "No encontrado"})

    requested = (frontend_dir / full_path).resolve()
    if not requested.is_relative_to(frontend_dir):
        return JSONResponse(status_code=404, content={"detail": "No encontrado"})
    if requested.is_file():
        return FileResponse(requested)
    if requested.suffix or full_path.startswith(("assets/", "media/")):
        return JSONResponse(status_code=404, content={"detail": "No encontrado"})

    return FileResponse(frontend_index)
