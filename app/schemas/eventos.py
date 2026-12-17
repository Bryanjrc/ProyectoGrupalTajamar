"""Esquemas de eventos, conferencias y hackathons."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common import UsuarioBasicoOut


class GrupoHackathonOut(BaseModel):
    id_grupo: int
    id_evento: int
    nombre_grupo: str
    creador_id_cursos_tajamar: int
    max_miembros: int = 4
    plazas_ocupadas: int
    grupo_completo: bool
    es_miembro: bool
    # Vacío si grupo_completo=True y es_miembro=False
    miembros: List[UsuarioBasicoOut] = []


class EventoOut(BaseModel):
    id_evento: int
    puede_gestionar: bool
    titulo: str
    descripcion: Optional[str] = None
    tipo_evento: Literal["CONFERENCIA", "HACKATHON"]
    id_etiqueta: int
    nombre_etiqueta: str
    fecha_inicio: datetime
    fecha_fin: datetime
    ubicacion: Optional[str] = None
    estado: str
    # Campos específicos según TipoEvento:
    total_asistentes: Optional[int] = None
    usuario_inscrito: bool = False
    asistentes: List[UsuarioBasicoOut] = []
    grupos: List[GrupoHackathonOut] = []


class EventoCreate(BaseModel):
    titulo: str = Field(..., min_length=1, max_length=150)
    descripcion: Optional[str] = Field(None, max_length=4000)
    tipo_evento: Literal["CONFERENCIA", "HACKATHON"]
    id_etiqueta: int = Field(..., gt=0)
    fecha_inicio: datetime
    fecha_fin: datetime
    ubicacion: Optional[str] = Field(None, max_length=150)


class GrupoCreate(BaseModel):
    nombre_grupo: str = Field(..., min_length=1, max_length=100)
