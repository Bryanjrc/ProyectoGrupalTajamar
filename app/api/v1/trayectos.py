"""Endpoints de trayectos compartidos y gestión de pasajeros."""

from datetime import date
from typing import List, Literal, Optional, Union

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_session
from app.db.session import get_db
from app.schemas.auth import TokenPayload
from app.schemas.trayectos import (
    TrayectoCreate,
    TrayectoDetalleMiembroOut,
    TrayectoPublicoOut,
)
from app.services import trayectos_service

router = APIRouter()

TrayectoRespuesta = Union[TrayectoDetalleMiembroOut, TrayectoPublicoOut]


@router.get(
    "",
    response_model=List[TrayectoPublicoOut],
    summary="Tablón público de trayectos con plazas libres",
)
def listar_trayectos(
    origen: Optional[str] = Query(None, max_length=200),
    destino: Optional[str] = Query(None, max_length=200),
    q: Optional[str] = Query(None, max_length=200),
    fecha: Optional[date] = Query(None),
    fecha_desde: Optional[date] = Query(None),
    fechaDesde: Optional[date] = Query(None, include_in_schema=False),
    fecha_hasta: Optional[date] = Query(None),
    fechaHasta: Optional[date] = Query(None, include_in_schema=False),
    tipo_trayecto: Optional[Literal["RECURRENTE", "EVENTO", "OTROS"]] = Query(None),
    tipoTrayecto: Optional[Literal["RECURRENTE", "EVENTO", "OTROS"]] = Query(
        None, include_in_schema=False
    ),
    id_evento: Optional[int] = Query(None, gt=0),
    idEvento: Optional[int] = Query(None, gt=0, include_in_schema=False),
    divide_gastos: Optional[bool] = Query(None),
    divideGastos: Optional[bool] = Query(None, include_in_schema=False),
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> List[TrayectoPublicoOut]:
    return trayectos_service.listar_trayectos(
        db,
        sesion,
        origen=origen,
        destino=destino,
        q=q,
        fecha=fecha,
        fecha_desde=fecha_desde or fechaDesde,
        fecha_hasta=fecha_hasta or fechaHasta,
        tipo_trayecto=tipo_trayecto or tipoTrayecto,
        id_evento=id_evento if id_evento is not None else idEvento,
        divide_gastos=divide_gastos if divide_gastos is not None else divideGastos,
    )


@router.get(
    "/mis-trayectos",
    response_model=List[TrayectoDetalleMiembroOut],
    summary="Trayectos en los que soy conductor o pasajero UNIDO",
)
def mis_trayectos(
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> List[TrayectoDetalleMiembroOut]:
    return trayectos_service.mis_trayectos(db, sesion)


@router.get(
    "/{id_trayecto}",
    response_model=TrayectoRespuesta,
    summary="Detalle público o de miembro según pertenencia",
)
def obtener_trayecto(
    id_trayecto: int,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> TrayectoRespuesta:
    return trayectos_service.obtener_trayecto(db, sesion, id_trayecto)


@router.post(
    "",
    response_model=TrayectoDetalleMiembroOut,
    status_code=status.HTTP_201_CREATED,
    summary="Publica un trayecto recurrente o asociado a un evento",
)
def crear_trayecto(
    datos: TrayectoCreate,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> TrayectoDetalleMiembroOut:
    return trayectos_service.crear_trayecto(db, sesion, datos)


@router.post(
    "/{id_trayecto}/unirse",
    response_model=TrayectoDetalleMiembroOut,
    status_code=status.HTTP_201_CREATED,
    summary="Unirse como pasajero (sin aprobación)",
)
def unirse_trayecto(
    id_trayecto: int,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> TrayectoDetalleMiembroOut:
    return trayectos_service.unirse_trayecto(db, sesion, id_trayecto)


@router.post(
    "/{id_trayecto}/salir",
    response_model=TrayectoPublicoOut,
    status_code=status.HTTP_200_OK,
    summary="Abandonar un trayecto como pasajero",
)
def salir_trayecto(
    id_trayecto: int,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> TrayectoPublicoOut:
    return trayectos_service.salir_trayecto(db, sesion, id_trayecto)


@router.patch(
    "/{id_trayecto}/cancelar",
    response_model=TrayectoDetalleMiembroOut,
    summary="Cancelar un trayecto (solo conductor) con cascada a pasajeros",
)
def cancelar_trayecto(
    id_trayecto: int,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> TrayectoDetalleMiembroOut:
    return trayectos_service.cancelar_trayecto(db, sesion, id_trayecto)
