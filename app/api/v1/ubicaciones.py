"""Endpoints de ubicaciones frecuentes (autocompletado Angular)."""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_session
from app.db.session import get_db
from app.schemas.auth import TokenPayload
from app.schemas.common import UbicacionOut
from app.services import ubicaciones_service

router = APIRouter()


@router.get(
    "/frecuentes",
    response_model=List[UbicacionOut],
    summary="Ubicaciones precargadas (sede Tajamar y puntos habituales)",
)
def listar_frecuentes(
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> List[UbicacionOut]:
    return ubicaciones_service.listar_frecuentes(db)
