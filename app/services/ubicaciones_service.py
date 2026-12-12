"""Ubicaciones: reutilización de coordenadas/PlaceId y precarga de frecuentes."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Ubicacion, ahora_bd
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
        # Las ubicaciones frecuentes conservan su texto canónico (p. ej. sede
        # Tajamar). En ubicaciones de usuario se refresca el texto más reciente.
        if not existente.es_frecuente:
            existente.direccion_texto = datos.direccion_texto
            existente.latitud = latitud
            existente.longitud = longitud
        if datos.place_id_externo and not existente.place_id_externo:
            existente.place_id_externo = datos.place_id_externo
        return existente

    ubicacion = Ubicacion(
        direccion_texto=datos.direccion_texto,
        latitud=latitud,
        longitud=longitud,
        place_id_externo=datos.place_id_externo,
        es_frecuente=False,
        fecha_creacion=ahora_bd(),
    )
    db.add(ubicacion)
    db.flush()
    return ubicacion


def listar_frecuentes(db: Session) -> list[Ubicacion]:
    return list(
        db.scalars(
            select(Ubicacion)
            .where(Ubicacion.es_frecuente == True)  # noqa: E712
            .order_by(Ubicacion.id_ubicacion.asc())
        ).all()
    )
