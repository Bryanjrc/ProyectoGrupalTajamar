"""Esquemas comunes: ubicaciones, usuarios básicos y etiquetas."""

from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class UbicacionCreate(BaseModel):
    direccion_texto: str = Field(..., min_length=1, max_length=200)
    latitud: Decimal = Field(..., max_digits=9, decimal_places=6, ge=Decimal("-90"), le=Decimal("90"))
    longitud: Decimal = Field(
        ..., max_digits=9, decimal_places=6, ge=Decimal("-180"), le=Decimal("180")
    )
    # Mapea a la columna PlaceIdGoogle / PlaceIdOSM según el DDL definitivo
    place_id_externo: Optional[str] = Field(None, max_length=100)

    @field_serializer("latitud", "longitud", when_used="json")
    def _serializar_coordenadas(self, valor: Decimal) -> float:
        """Angular/Leaflet consumen números; se conservan 6 decimales."""
        return float(valor)


class UbicacionOut(UbicacionCreate):
    model_config = ConfigDict(from_attributes=True)

    id_ubicacion: int


class UsuarioBasicoOut(BaseModel):
    id_cursos_tajamar: int
    nombre: str
    apellidos: str
    codigo_curso: str
    rol: str


class EtiquetaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_etiqueta: int
    id_curso: Optional[int] = None
    nombre_etiqueta: str
    color: Optional[str] = None


class MensajeOut(BaseModel):
    mensaje: str
