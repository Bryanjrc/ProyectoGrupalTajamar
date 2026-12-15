"""Ubicaciones: reutilización de coordenadas/PlaceId y precarga de frecuentes."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Ubicacion
from app.db.seed import UBICACIONES_FRECUENTES
from app.schemas.common import UbicacionCreate

TOLERANCIA = Decimal("0.000001")


def _normalizar_coordenada(valor: Decimal) -> Decimal:
    return Decimal(valor).quantize(TOLERANCIA)


def obtener_o_crear_ubicacion(db: Session, datos: UbicacionCreate) -> Ubicacion:
    latitud = _normalizar_coordenada(datos.latitud)
    longitud = _normalizar_coordenada(datos.longitud)

    existente = None
    if datos.place_id_externo:
        existente = db.scalar(
            select(Ubicacion).where(
                Ubicacion.place_id_externo == datos.place_id_externo
            )
        )

    if existente is None:
        existente = db.scalar(
            select(Ubicacion).where(
                Ubicacion.latitud.between(latitud - TOLERANCIA, latitud + TOLERANCIA),
                Ubicacion.longitud.between(longitud - TOLERANCIA, longitud + TOLERANCIA),
            )
        )

    if existente is not None:
        # La ubicación puede estar vinculada a trayectos de otros conductores.
        # Reutilizarla no debe modificar sus direcciones ni sus coordenadas.
        return existente

    ubicacion = Ubicacion(
        direccion_texto=datos.direccion_texto,
        latitud=latitud,
        longitud=longitud,
        place_id_externo=datos.place_id_externo,
    )
    db.add(ubicacion)
    db.flush()
    return ubicacion


def listar_frecuentes(db: Session) -> list[Ubicacion]:
    return list(
        db.scalars(
            select(Ubicacion)
            .where(Ubicacion.place_id_externo.in_([u["place_id_externo"] for u in UBICACIONES_FRECUENTES]))
            .order_by(Ubicacion.id_ubicacion.asc())
        ).all()
    )
