"""Esquemas de trayectos compartidos (carpooling)."""

from datetime import datetime, time
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common import UbicacionCreate, UbicacionOut, UsuarioBasicoOut


class TrayectoCreate(BaseModel):
    tipo_trayecto: Literal["RECURRENTE", "EVENTO", "OTROS"]
    id_evento: Optional[int] = None
    modalidad: Literal["SOLO_IDA", "SOLO_VUELTA", "IDA_Y_VUELTA"]
    origen: UbicacionCreate
    destino: UbicacionCreate
    fecha_hora_salida: datetime | time
    fecha_hora_regreso: datetime | time | None = None
    # Días habituales opcionales: 1=lunes .. 7=domingo.
    dias_recurrencia: List[int] = []
    plazas_totales: int = Field(..., gt=0, le=8)
    divide_gastos: bool = False
    descripcion_reglas: Optional[str] = Field(None, max_length=2000)


class TrayectoPublicoOut(BaseModel):
    id_trayecto: int
    conductor: UsuarioBasicoOut
    tipo_trayecto: Literal["RECURRENTE", "EVENTO", "OTROS"]
    id_evento: Optional[int] = None
    titulo_evento: Optional[str] = None
    modalidad: Literal["SOLO_IDA", "SOLO_VUELTA", "IDA_Y_VUELTA"]
    origen: UbicacionOut
    destino: UbicacionOut
    fecha_hora_salida: datetime | time
    fecha_hora_regreso: datetime | time | None = None
    dias_recurrencia: List[int] = []
    plazas_totales: int
    # Calculado en 3FN: PlazasTotales - COUNT(UNIDO)
    plazas_disponibles: int
    divide_gastos: bool
    descripcion_reglas: Optional[str] = None
    estado_administrativo: str


class TrayectoDetalleMiembroOut(TrayectoPublicoOut):
    es_conductor: bool
    usuario_unido: bool
    # Solo visible para conductor o pasajeros UNIDOS
    pasajeros_unidos: List[UsuarioBasicoOut]
