"""Agrupador de routers de la versión 1 de la API."""

from fastapi import APIRouter

from app.api.v1 import auth, eventos, trayectos, ubicaciones

router = APIRouter()
router.include_router(auth.router, prefix="/auth", tags=["Autenticación"])
router.include_router(eventos.router, prefix="/eventos", tags=["Eventos y hackathons"])
router.include_router(trayectos.router, prefix="/trayectos", tags=["Trayectos compartidos"])
router.include_router(ubicaciones.router, prefix="/ubicaciones", tags=["Ubicaciones"])


@router.get("/health", tags=["Sistema"], summary="Comprobación de salud de la API")
def health() -> dict:
    return {"status": "ok"}
