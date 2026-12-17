"""Endpoints de calendario, conferencias y hackathons."""

from datetime import date
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.security import get_current_session
from app.db.session import get_db
from app.schemas.auth import TokenPayload
from app.schemas.common import EtiquetaOut
from app.schemas.eventos import EventoCreate, EventoOut, GrupoCreate, GrupoHackathonOut
from app.services import eventos_service

router = APIRouter()


@router.get("", response_model=List[EventoOut], summary="Listado de eventos activos")
def listar_eventos(
    q: Optional[str] = Query(None, max_length=200, description="Búsqueda por título/descripción"),
    tipo_evento: Optional[Literal["CONFERENCIA", "HACKATHON"]] = Query(None),
    tipoEvento: Optional[Literal["CONFERENCIA", "HACKATHON"]] = Query(
        None, include_in_schema=False
    ),
    id_etiqueta: Optional[int] = Query(None, gt=0),
    idEtiqueta: Optional[int] = Query(None, gt=0, include_in_schema=False),
    fecha_desde: Optional[date] = Query(None),
    fechaDesde: Optional[date] = Query(None, include_in_schema=False),
    fecha_hasta: Optional[date] = Query(None),
    fechaHasta: Optional[date] = Query(None, include_in_schema=False),
    mes: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}$", description="Formato YYYY-MM"),
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> List[EventoOut]:
    return eventos_service.listar_eventos(
        db,
        sesion,
        q=q,
        tipo_evento=tipo_evento or tipoEvento,
        id_etiqueta=id_etiqueta if id_etiqueta is not None else idEtiqueta,
        fecha_desde=fecha_desde or fechaDesde,
        fecha_hasta=fecha_hasta or fechaHasta,
        mes=mes,
    )


@router.get(
    "/etiquetas",
    response_model=List[EtiquetaOut],
    summary="Etiquetas de las matrículas activas del alumno y etiquetas comunes",
)
def listar_etiquetas(
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> List[EtiquetaOut]:
    return eventos_service.listar_etiquetas(db, sesion)


@router.post(
    "",
    response_model=EventoOut,
    status_code=status.HTTP_201_CREATED,
    summary="Crea un evento (conferencia o hackathon)",
)
def crear_evento(
    datos: EventoCreate,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> EventoOut:
    return eventos_service.crear_evento(db, sesion, datos)


@router.put("/{id_evento}", summary="Editar un evento propio")
def editar_evento(
    id_evento: int,
    datos: EventoCreate,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> EventoOut:
    return eventos_service.editar_evento(db, sesion, id_evento, datos)


@router.delete("/{id_evento}", status_code=status.HTTP_204_NO_CONTENT, summary="Eliminar un evento propio")
def eliminar_evento(
    id_evento: int,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> Response:
    eventos_service.eliminar_evento(db, sesion, id_evento)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{id_evento}", response_model=EventoOut, summary="Detalle de un evento")
def obtener_evento(
    id_evento: int,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> EventoOut:
    return eventos_service.obtener_evento(db, sesion, id_evento)


@router.post(
    "/{id_evento}/inscribirse",
    response_model=EventoOut,
    status_code=status.HTTP_201_CREATED,
    summary="Inscripción directa a una conferencia",
)
def inscribirse_conferencia(
    id_evento: int,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> EventoOut:
    return eventos_service.inscribirse_conferencia(db, sesion, id_evento)


@router.delete(
    "/{id_evento}/inscribirse",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Cancela la asistencia a una conferencia",
)
def cancelar_inscripcion(
    id_evento: int,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> Response:
    eventos_service.cancelar_inscripcion(db, sesion, id_evento)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{id_evento}/grupos",
    response_model=GrupoHackathonOut,
    status_code=status.HTTP_201_CREATED,
    summary="Crea un grupo de hackathon (máx. 4 miembros)",
)
def crear_grupo(
    id_evento: int,
    datos: GrupoCreate,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> GrupoHackathonOut:
    return eventos_service.crear_grupo(db, sesion, id_evento, datos)


@router.post(
    "/grupos/{id_grupo}/unirse",
    response_model=GrupoHackathonOut,
    status_code=status.HTTP_201_CREATED,
    summary="Unirse a un grupo abierto de hackathon",
)
def unirse_grupo(
    id_grupo: int,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> GrupoHackathonOut:
    return eventos_service.unirse_grupo(db, sesion, id_grupo)


@router.post(
    "/grupos/{id_grupo}/salir",
    response_model=GrupoHackathonOut,
    summary="Abandonar un grupo de hackathon",
)
def salir_grupo(
    id_grupo: int,
    db: Session = Depends(get_db),
    sesion: TokenPayload = Depends(get_current_session),
) -> GrupoHackathonOut:
    return eventos_service.salir_grupo(db, sesion, id_grupo)
