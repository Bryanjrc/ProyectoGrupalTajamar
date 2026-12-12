"""Endpoints de autenticación y sesión."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_session
from app.db.session import get_db
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    MeResponse,
    SeleccionarCursoRequest,
    SeleccionarCursoResponse,
    TokenPayload,
)
from app.services import auth_service

router = APIRouter()


@router.post("/login", response_model=LoginResponse, summary="Login delegado en Tajamar")
async def login(datos: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    return await auth_service.login(db, datos)


@router.post(
    "/seleccionar-curso",
    response_model=SeleccionarCursoResponse,
    summary="Cambia el curso activo y reemite el JWT",
)
def seleccionar_curso(
    datos: SeleccionarCursoRequest,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> SeleccionarCursoResponse:
    return auth_service.seleccionar_curso(db, sesion, datos.id_cursos_tajamar)


@router.get("/me", response_model=MeResponse, summary="Perfil y resumen del usuario activo")
def me(
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> MeResponse:
    return auth_service.obtener_me(db, sesion)
