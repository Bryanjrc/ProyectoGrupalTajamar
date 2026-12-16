"""Esquemas Pydantic de autenticación y sesión."""

from datetime import datetime, time
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    userName: EmailStr
    password: str = Field(..., min_length=1, max_length=200)


# Alias solicitado en el diseño modular
LoginIn = LoginRequest


class ExternalAuthOut(BaseModel):
    """Respuesta validada de la API externa de login de Tajamar."""

    response: str
    role: str
    idrole: int


class CursoUsuarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_cursos_tajamar: int
    id_curso: int
    codigo_curso: str
    nombre_curso: str
    anio_academico: str
    rol: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    external_token: str
    role: str
    idrole: int
    id_cursos_tajamar_activo: int
    cursos_disponibles: List[CursoUsuarioOut]
    requiere_seleccion_curso: bool


class SeleccionarCursoRequest(BaseModel):
    id_cursos_tajamar: int = Field(..., gt=0)


class SeleccionarCursoResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    id_cursos_tajamar_activo: int
    curso_activo: CursoUsuarioOut
    cursos_disponibles: List[CursoUsuarioOut]
    requiere_seleccion_curso: bool = False


class TokenPayload(BaseModel):
    """Claims del JWT propio de CampusFlow."""

    sub: str
    id_alumno: int
    id_cursos_tajamar: int
    id_curso: int
    codigo_curso: str
    rol: str
    id_rol_externo: int
    exp: int
    iat: Optional[int] = None
    tipo: Literal["access"] = "access"


class AlumnoPerfilOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    imagen: str | None = None
    id_alumno: int
    nombre: str
    apellidos: str
    email_institucional: EmailStr


class TrayectoActivoResumenOut(BaseModel):
    id_trayecto: int
    rol: Literal["CONDUCTOR", "PASAJERO"]
    tipo_trayecto: str
    modalidad: str
    origen: str
    destino: str
    fecha_hora_salida: datetime | time
    fecha_hora_regreso: datetime | time | None = None
    estado_administrativo: str


class GrupoActivoResumenOut(BaseModel):
    id_grupo: int
    id_evento: int
    nombre_grupo: str
    nombre_evento: str
    plazas_ocupadas: int
    max_miembros: int
    grupo_completo: bool


class MeResponse(BaseModel):
    alumno: AlumnoPerfilOut
    curso_actual: CursoUsuarioOut
    cursos_disponibles: List[CursoUsuarioOut]
    trayecto_activo: Optional[TrayectoActivoResumenOut] = None
    grupos_hackathon_activos: List[GrupoActivoResumenOut] = []
