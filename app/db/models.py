"""Modelos ORM y mapeo centralizado de nombres de tablas/columnas.

IMPORTANTE (validación con Paco): todos los nombres físicos del esquema 3FN
están declarados en las clases ``Tablas`` y ``Col*`` de este módulo. Cuando se
cierre el DDL definitivo solo hay que ajustar dichos nombres aquí; el resto de
la aplicación usa atributos ORM y constantes de estado, nunca SQL concatenado.
"""

import re
import hashlib
import secrets
from datetime import datetime, time, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime as SQLDateTime,
    Time,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    column,
    table,
    Unicode as String,
    select,
    UnicodeText as Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mssql import TINYINT, DATETIME2
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import column_property, DeclarativeBase, Mapped, mapped_column, relationship


DateTime = SQLDateTime().with_variant(DATETIME2(), "mssql")

# Nombres físicos (único punto de ajuste ante cambios del DDL)
# ---------------------------------------------------------------------------
class Tablas:
    ALUMNOS = "USUARIOSTAJAMAR"
    CURSOS = "CURSOSTAJAMAR"
    ROLES = "ROLESCHARLASTAJAMAR"
    CURSOS_USUARIOS_TAJAMAR = "CURSOSUSUARIOSTAJAMAR"
    ETIQUETAS_GRUPO = "ETIQUETAS_GRUPO"
    EVENTOS = "EVENTOS"
    ASISTENTES_CONFERENCIA = "ASISTENTES_CONFERENCIA"
    GRUPOS_HACKATHON = "GRUPOS_HACKATHON"
    MIEMBROS_GRUPO_HACKATHON = "MIEMBROS_GRUPO_HACKATHON"
    UBICACIONES = "UBICACIONES"
    TRAYECTOS = "TRAYECTOS"
    TRAYECTOS_DIAS_RECURRENCIA = "TRAYECTOS_DIAS_RECURRENCIA"
    PASAJEROS_TRAYECTO = "PASAJEROS_TRAYECTO"


class ColAlumnos:
    ID = "IDUSUARIO"
    NOMBRE = "NOMBRE"
    APELLIDOS = "APELLIDOS"
    EMAIL = "EMAIL"
    ACTIVO = "ESTADO"
    IMAGEN = "IMAGEN"
    PASSWORD = "PASSWORD"
    ID_ROL = "IDROLE"


class ColCursos:
    ID = "IDCURSO"
    NOMBRE = "NOMBRE"
    INICIO = "FECHAINICIO"
    FIN = "FECHAFIN"
    ACTIVO = "ACTIVO"


class ColRoles:
    ID = "IDROLE"
    NOMBRE = "ROLE"


class ColCursosUsuariosTajamar:
    ID = "IDCURSOSUSUARIOS"
    ID_ALUMNO = "IDUSUARIO"
    ID_CURSO = "IDCURSO"


class ColEtiquetas:
    ID = "IdEtiqueta"
    NOMBRE = "NombreEtiqueta"


class ColEventos:
    ID = "IdEvento"
    TITULO = "Titulo"
    DESCRIPCION = "Descripcion"
    TIPO = "TipoEvento"
    ID_ETIQUETA = "IdEtiqueta"
    FECHA_INICIO = "FechaInicio"
    FECHA_FIN = "FechaFin"
    UBICACION = "Ubicacion"
    ESTADO = "Estado"
    CREADO_POR = "CreadoPorIdCursosUsuarios"


class ColAsistentesConferencia:
    ID = "IdAsistencia"
    ID_EVENTO = "IdEvento"
    ID_CURSO_TAJAMAR = "IDCURSOSUSUARIOS"
    FECHA_INSCRIPCION = "FechaInscripcion"


class ColGruposHackathon:
    ID = "IdGrupo"
    ID_EVENTO = "IdEvento"
    NOMBRE = "NombreGrupo"
    CREADOR = "CreadorIdCursosUsuarios"
    MAX_MIEMBROS = "MaxMiembros"


class ColMiembrosGrupo:
    ID = "IdMiembroGrupo"
    ID_GRUPO = "IdGrupo"
    ID_CURSO_TAJAMAR = "IDCURSOSUSUARIOS"
    ESTADO = "EstadoMiembro"
    FECHA_UNION = "FechaUnion"
    FECHA_SALIDA = "FechaSalida"


class ColUbicaciones:
    ID = "IdUbicacion"
    DIRECCION = "DireccionTexto"
    LATITUD = "Latitud"
    LONGITUD = "Longitud"
    PLACE_ID = "PlaceIdGoogle"


class ColTrayectos:
    ID = "IdTrayecto"
    CONDUCTOR = "ConductorIdCursosUsuarios"
    TIPO = "TipoTrayecto"
    ID_EVENTO = "IdEvento"
    MODALIDAD = "Modalidad"
    ORIGEN = "IdUbicacionOrigen"
    DESTINO = "IdUbicacionDestino"
    FECHA_SALIDA = "FechaHoraSalida"
    FECHA_REGRESO = "FechaHoraRegreso"
    PLAZAS_TOTALES = "PlazasTotales"
    DIVIDE_GASTOS = "DivideGastos"
    DESCRIPCION_REGLAS = "DescripcionReglas"
    ESTADO = "EstadoAdministrativo"
    FECHA_CREACION = "FechaCreacion"


class ColDiasRecurrencia:
    ID_TRAYECTO = "IdTrayecto"
    DIA = "DiaSemana"


trayectos_estado = table(
    "VW_TRAYECTOS_ESTADO",
    column(ColTrayectos.ID, Integer),
    column("PlazasDisponibles", Integer),
    schema="dbo",
)


class ColPasajerosTrayecto:
    ID = "IdPasajeroTrayecto"
    ID_TRAYECTO = "IdTrayecto"
    ID_CURSO_TAJAMAR = "PasajeroIdCursosUsuarios"
    ESTADO = "EstadoParticipacion"
    FECHA_UNION = "FechaUnion"
    FECHA_SALIDA = "FechaSalida"


# ---------------------------------------------------------------------------
# Constantes de estado (alineadas con los CHECK del DDL)
# ---------------------------------------------------------------------------
class TipoEvento:
    CONFERENCIA = "CONFERENCIA"
    HACKATHON = "HACKATHON"


class EstadoEvento:
    PROGRAMADO = "PROGRAMADO"
    EN_CURSO = "EN_CURSO"
    FINALIZADO = "FINALIZADO"
    CANCELADO = "CANCELADO"
    ABIERTOS = (PROGRAMADO, EN_CURSO)


class EstadoMiembro:
    ACTIVO = "ACTIVO"
    SALIO = "SALIO"


class TipoTrayecto:
    RECURRENTE = "RECURRENTE"
    EVENTO = "EVENTO"
    OTROS = "OTROS"


class Modalidad:
    SOLO_IDA = "SOLO_IDA"
    SOLO_VUELTA = "SOLO_VUELTA"
    IDA_Y_VUELTA = "IDA_Y_VUELTA"


class EstadoTrayecto:
    ACTIVO = "ACTIVO"
    CANCELADO = "CANCELADO"
    FINALIZADO = "FINALIZADO"


class EstadoParticipacion:
    UNIDO = "UNIDO"
    SALIO = "SALIO"


def ahora_bd() -> datetime:
    """Marca temporal naive en UTC (equivalente portable a SYSDATETIME)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Alumno(Base):
    __tablename__ = Tablas.ALUMNOS
    __table_args__ = (Index("UX_Alumnos_Email", ColAlumnos.EMAIL, unique=True),)

    id_alumno: Mapped[int] = mapped_column(ColAlumnos.ID, Integer, primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(ColAlumnos.NOMBRE, String(100), nullable=False)
    apellidos: Mapped[str] = mapped_column(ColAlumnos.APELLIDOS, String(150), nullable=False)
    email_institucional: Mapped[str] = mapped_column(ColAlumnos.EMAIL, String(150), nullable=False)
    activo: Mapped[bool] = mapped_column(
        ColAlumnos.ACTIVO, Boolean, nullable=False, default=True, server_default=text("1")
    )
    imagen: Mapped[Optional[str]] = mapped_column(ColAlumnos.IMAGEN, String(500))
    # La autenticación es exclusivamente externa; nunca copiar la clave institucional.
    password_hash: Mapped[str] = mapped_column(
        ColAlumnos.PASSWORD, String(255),
        default=lambda: hashlib.sha256(secrets.token_bytes(32)).hexdigest(), deferred=True
    )
    id_rol: Mapped[int] = mapped_column(ColAlumnos.ID_ROL, ForeignKey(f"{Tablas.ROLES}.{ColRoles.ID}"))
    rol: Mapped["Rol"] = relationship(lazy="joined")


class Curso(Base):
    __tablename__ = Tablas.CURSOS

    id_curso: Mapped[int] = mapped_column(ColCursos.ID, primary_key=True)
    nombre_curso: Mapped[str] = mapped_column(ColCursos.NOMBRE, String(150))
    fecha_inicio: Mapped[datetime] = mapped_column(ColCursos.INICIO, DateTime)
    fecha_fin: Mapped[datetime] = mapped_column(ColCursos.FIN, DateTime)
    activo: Mapped[bool] = mapped_column(ColCursos.ACTIVO, default=True, server_default=text("1"))
    enlace: Mapped[Optional["CursoCampus"]] = relationship(lazy="joined", cascade="all, delete-orphan")

    @property
    def codigo_curso(self) -> str:
        return self.enlace.codigo if self.enlace else f"EXT-{self.id_curso}"

    @property
    def anio_academico(self) -> str:
        periodo = re.search(r"\b(\d{4})\s*[-/]\s*(\d{4})\b", self.nombre_curso)
        if periodo:
            return f"{periodo[1]}-{periodo[2]}"
        inicio, fin = self.fecha_inicio.year, self.fecha_fin.year
        return str(inicio) if inicio == fin else f"{inicio}-{fin}"


class CursoCampus(Base):
    """Correspondencia con el catálogo externo sin modificar las tablas del centro."""
    __tablename__ = "VinculosCurso"
    __table_args__ = (
        Index("UX_Curso_Etiqueta", "IdEtiqueta", unique=True, mssql_where=text("IdEtiqueta IS NOT NULL")),
        {"schema": "campusflow"},
    )
    id_curso: Mapped[int] = mapped_column("IDCURSO", ForeignKey(f"{Tablas.CURSOS}.{ColCursos.ID}"), primary_key=True)
    codigo: Mapped[str] = mapped_column("CodigoCurso", String(20), unique=True)
    estimadas: Mapped[bool] = mapped_column("FechasEstimadas", default=False)
    id_etiqueta: Mapped[Optional[int]] = mapped_column("IdEtiqueta", ForeignKey(f"{Tablas.ETIQUETAS_GRUPO}.{ColEtiquetas.ID}"))
    etiqueta: Mapped[Optional["EtiquetaGrupo"]] = relationship()


class Rol(Base):
    __tablename__ = Tablas.ROLES

    id_rol: Mapped[int] = mapped_column(ColRoles.ID, Integer, primary_key=True, autoincrement=True)
    nombre_rol: Mapped[str] = mapped_column(ColRoles.NOMBRE, String(50), nullable=False, unique=True)


class CursoUsuarioTajamar(Base):
    __tablename__ = Tablas.CURSOS_USUARIOS_TAJAMAR
    __table_args__ = (
        UniqueConstraint(ColCursosUsuariosTajamar.ID_CURSO, ColCursosUsuariosTajamar.ID_ALUMNO),
        Index("IX_CursosUsuariosTajamar_Alumno", ColCursosUsuariosTajamar.ID_ALUMNO),
    )

    id_cursos_tajamar: Mapped[int] = mapped_column(
        ColCursosUsuariosTajamar.ID, Integer, primary_key=True, autoincrement=True
    )
    id_alumno: Mapped[int] = mapped_column(
        ColCursosUsuariosTajamar.ID_ALUMNO,
        ForeignKey(f"{Tablas.ALUMNOS}.{ColAlumnos.ID}"),
        nullable=False,
    )
    id_curso: Mapped[int] = mapped_column(
        ColCursosUsuariosTajamar.ID_CURSO,
        ForeignKey(f"{Tablas.CURSOS}.{ColCursos.ID}"),
        nullable=False,
    )
    alumno: Mapped[Alumno] = relationship(backref="cursos_usuario", lazy="joined")
    curso: Mapped[Curso] = relationship(backref="usuarios", lazy="joined")
    baja: Mapped[Optional["BajaMatricula"]] = relationship(cascade="all, delete-orphan")

    @hybrid_property
    def activo(self):
        return self.baja is None

    @activo.expression
    def activo(cls):
        return ~cls.baja.has()

    @activo.setter
    def activo(self, valor: bool):
        self.baja = None if valor else BajaMatricula()


class BajaMatricula(Base):
    __tablename__ = "Bajas"
    __table_args__ = {"schema": "campusflow"}
    id: Mapped[int] = mapped_column(
        "IDCURSOSUSUARIOS", ForeignKey(f"{Tablas.CURSOS_USUARIOS_TAJAMAR}.{ColCursosUsuariosTajamar.ID}"),
        primary_key=True,
    )


class EtiquetaGrupo(Base):
    __tablename__ = Tablas.ETIQUETAS_GRUPO
    id_etiqueta: Mapped[int] = mapped_column(ColEtiquetas.ID, primary_key=True)
    nombre_etiqueta: Mapped[str] = mapped_column(ColEtiquetas.NOMBRE, String(100), unique=True)
    id_curso = column_property(
        select(CursoCampus.id_curso).where(CursoCampus.id_etiqueta == id_etiqueta)
        .correlate_except(CursoCampus).scalar_subquery()
    )


class Evento(Base):
    __tablename__ = Tablas.EVENTOS
    __table_args__ = (
        Index("IX_Eventos_FechaInicio", ColEventos.FECHA_INICIO),
        Index("IX_Eventos_Tipo", ColEventos.TIPO),
        Index("IX_Eventos_Etiqueta", ColEventos.ID_ETIQUETA),
    )

    id_evento: Mapped[int] = mapped_column(ColEventos.ID, Integer, primary_key=True, autoincrement=True)
    titulo: Mapped[str] = mapped_column(ColEventos.TITULO, String(150), nullable=False)
    descripcion: Mapped[Optional[str]] = mapped_column(ColEventos.DESCRIPCION, Text, nullable=True)
    tipo_evento: Mapped[str] = mapped_column(ColEventos.TIPO, String(20), nullable=False)
    id_etiqueta: Mapped[int] = mapped_column(
        ColEventos.ID_ETIQUETA,
        ForeignKey(f"{Tablas.ETIQUETAS_GRUPO}.{ColEtiquetas.ID}"),
        nullable=False,
    )
    fecha_inicio: Mapped[datetime] = mapped_column(ColEventos.FECHA_INICIO, DateTime, nullable=False)
    fecha_fin: Mapped[datetime] = mapped_column(ColEventos.FECHA_FIN, DateTime, nullable=False)
    ubicacion: Mapped[Optional[str]] = mapped_column(ColEventos.UBICACION, String(150), nullable=True)
    estado: Mapped[str] = mapped_column(
        ColEventos.ESTADO,
        String(20),
        nullable=False,
        default=EstadoEvento.PROGRAMADO,
        server_default=text(f"'{EstadoEvento.PROGRAMADO}'"),
    )
    creado_por_id_curso_tajamar: Mapped[int] = mapped_column(
        ColEventos.CREADO_POR,
        ForeignKey(f"{Tablas.CURSOS_USUARIOS_TAJAMAR}.{ColCursosUsuariosTajamar.ID}"),
        nullable=False,
    )
    etiqueta: Mapped[EtiquetaGrupo] = relationship(lazy="joined")
    creador: Mapped[CursoUsuarioTajamar] = relationship(
        foreign_keys=[creado_por_id_curso_tajamar], backref="eventos_creados"
    )
    asistentes: Mapped[List["AsistenteConferencia"]] = relationship(
        back_populates="evento", cascade="all, delete-orphan", order_by="AsistenteConferencia.id_asistente"
    )
    grupos: Mapped[List["GrupoHackathon"]] = relationship(
        back_populates="evento", cascade="all, delete-orphan", order_by="GrupoHackathon.id_grupo"
    )


class AsistenteConferencia(Base):
    __tablename__ = Tablas.ASISTENTES_CONFERENCIA
    __table_args__ = (
        UniqueConstraint(
            ColAsistentesConferencia.ID_EVENTO,
            ColAsistentesConferencia.ID_CURSO_TAJAMAR,
            name="UX_Asistente_Conferencia",
        ),
    )

    id_asistente: Mapped[int] = mapped_column(
        ColAsistentesConferencia.ID, Integer, primary_key=True, autoincrement=True
    )
    id_evento: Mapped[int] = mapped_column(
        ColAsistentesConferencia.ID_EVENTO,
        ForeignKey(f"{Tablas.EVENTOS}.{ColEventos.ID}"),
        nullable=False,
    )
    id_curso_tajamar: Mapped[int] = mapped_column(
        ColAsistentesConferencia.ID_CURSO_TAJAMAR,
        ForeignKey(f"{Tablas.CURSOS_USUARIOS_TAJAMAR}.{ColCursosUsuariosTajamar.ID}"),
        nullable=False,
    )
    fecha_inscripcion: Mapped[datetime] = mapped_column(
        ColAsistentesConferencia.FECHA_INSCRIPCION, DateTime, nullable=False, default=ahora_bd
    )

    evento: Mapped[Evento] = relationship(back_populates="asistentes")
    curso_usuario: Mapped[CursoUsuarioTajamar] = relationship(backref="asistencias_conferencia")


class GrupoHackathon(Base):
    __tablename__ = Tablas.GRUPOS_HACKATHON
    __table_args__ = (Index("IX_GruposHackathon_Evento", ColGruposHackathon.ID_EVENTO),)

    id_grupo: Mapped[int] = mapped_column(ColGruposHackathon.ID, Integer, primary_key=True, autoincrement=True)
    id_evento: Mapped[int] = mapped_column(
        ColGruposHackathon.ID_EVENTO,
        ForeignKey(f"{Tablas.EVENTOS}.{ColEventos.ID}"),
        nullable=False,
    )
    nombre_grupo: Mapped[str] = mapped_column(ColGruposHackathon.NOMBRE, String(100), nullable=False)
    creador_id_curso_tajamar: Mapped[int] = mapped_column(
        ColGruposHackathon.CREADOR,
        ForeignKey(f"{Tablas.CURSOS_USUARIOS_TAJAMAR}.{ColCursosUsuariosTajamar.ID}"),
        nullable=False,
    )
    max_miembros: Mapped[int] = mapped_column(
        ColGruposHackathon.MAX_MIEMBROS, Integer, nullable=False, default=4, server_default=text("4")
    )
    evento: Mapped[Evento] = relationship(back_populates="grupos")
    creador: Mapped[CursoUsuarioTajamar] = relationship(
        foreign_keys=[creador_id_curso_tajamar], backref="grupos_creados"
    )
    miembros: Mapped[List["MiembroGrupoHackathon"]] = relationship(
        back_populates="grupo",
        cascade="all, delete-orphan",
        order_by="MiembroGrupoHackathon.id_miembro",
    )


class MiembroGrupoHackathon(Base):
    __tablename__ = Tablas.MIEMBROS_GRUPO_HACKATHON
    __table_args__ = (
        Index(
            "UX_Miembro_Grupo_Activo",
            ColMiembrosGrupo.ID_GRUPO,
            ColMiembrosGrupo.ID_CURSO_TAJAMAR,
            unique=True,
            mssql_where=text(f"{ColMiembrosGrupo.ESTADO} = '{EstadoMiembro.ACTIVO}'"),
            sqlite_where=text(f"{ColMiembrosGrupo.ESTADO} = '{EstadoMiembro.ACTIVO}'"),
        ),
        Index("IX_MiembrosGrupo_Curso", ColMiembrosGrupo.ID_CURSO_TAJAMAR),
        {"implicit_returning": False},
    )

    id_miembro: Mapped[int] = mapped_column(
        ColMiembrosGrupo.ID, Integer, primary_key=True, autoincrement=True
    )
    id_grupo: Mapped[int] = mapped_column(
        ColMiembrosGrupo.ID_GRUPO,
        ForeignKey(f"{Tablas.GRUPOS_HACKATHON}.{ColGruposHackathon.ID}"),
        nullable=False,
    )
    id_curso_tajamar: Mapped[int] = mapped_column(
        ColMiembrosGrupo.ID_CURSO_TAJAMAR,
        ForeignKey(f"{Tablas.CURSOS_USUARIOS_TAJAMAR}.{ColCursosUsuariosTajamar.ID}"),
        nullable=False,
    )
    estado_miembro: Mapped[str] = mapped_column(
        ColMiembrosGrupo.ESTADO,
        String(20),
        nullable=False,
        default=EstadoMiembro.ACTIVO,
        server_default=text(f"'{EstadoMiembro.ACTIVO}'"),
    )
    fecha_union: Mapped[datetime] = mapped_column(
        ColMiembrosGrupo.FECHA_UNION, DateTime, nullable=False, default=ahora_bd
    )
    fecha_salida: Mapped[Optional[datetime]] = mapped_column(
        ColMiembrosGrupo.FECHA_SALIDA, DateTime, nullable=True
    )

    grupo: Mapped[GrupoHackathon] = relationship(back_populates="miembros")
    curso_usuario: Mapped[CursoUsuarioTajamar] = relationship(backref="membresias_hackathon", lazy="joined")


class Ubicacion(Base):
    __tablename__ = Tablas.UBICACIONES
    __table_args__ = (
        Index("IX_Ubicaciones_Coordenadas", ColUbicaciones.LATITUD, ColUbicaciones.LONGITUD),
        Index("IX_Ubicaciones_PlaceId", ColUbicaciones.PLACE_ID),
    )

    id_ubicacion: Mapped[int] = mapped_column(
        ColUbicaciones.ID, Integer, primary_key=True, autoincrement=True
    )
    direccion_texto: Mapped[str] = mapped_column(ColUbicaciones.DIRECCION, String(200), nullable=False)
    latitud: Mapped[Decimal] = mapped_column(ColUbicaciones.LATITUD, Numeric(9, 6), nullable=False)
    longitud: Mapped[Decimal] = mapped_column(ColUbicaciones.LONGITUD, Numeric(9, 6), nullable=False)
    place_id_externo: Mapped[Optional[str]] = mapped_column(
        ColUbicaciones.PLACE_ID, String(100), nullable=True
    )


class Trayecto(Base):
    __tablename__ = Tablas.TRAYECTOS
    __table_args__ = (
        Index("IX_Trayectos_Estado", ColTrayectos.ESTADO),
        Index("IX_Trayectos_FechaSalida", ColTrayectos.FECHA_SALIDA),
        Index("IX_Trayectos_Conductor", ColTrayectos.CONDUCTOR),
        Index("IX_Trayectos_Evento", ColTrayectos.ID_EVENTO),
    )

    id_trayecto: Mapped[int] = mapped_column(
        ColTrayectos.ID, Integer, primary_key=True, autoincrement=True
    )
    conductor_id_curso_tajamar: Mapped[int] = mapped_column(
        ColTrayectos.CONDUCTOR,
        ForeignKey(f"{Tablas.CURSOS_USUARIOS_TAJAMAR}.{ColCursosUsuariosTajamar.ID}"),
        nullable=False,
    )
    tipo_trayecto: Mapped[str] = mapped_column(ColTrayectos.TIPO, String(20), nullable=False)
    id_evento: Mapped[Optional[int]] = mapped_column(
        ColTrayectos.ID_EVENTO,
        ForeignKey(f"{Tablas.EVENTOS}.{ColEventos.ID}"),
        nullable=True,
    )
    modalidad: Mapped[str] = mapped_column(ColTrayectos.MODALIDAD, String(20), nullable=False)
    id_ubicacion_origen: Mapped[int] = mapped_column(
        ColTrayectos.ORIGEN,
        ForeignKey(f"{Tablas.UBICACIONES}.{ColUbicaciones.ID}"),
        nullable=False,
    )
    id_ubicacion_destino: Mapped[int] = mapped_column(
        ColTrayectos.DESTINO,
        ForeignKey(f"{Tablas.UBICACIONES}.{ColUbicaciones.ID}"),
        nullable=False,
    )
    hora_salida: Mapped[Optional[time]] = mapped_column("HoraSalida", Time)
    hora_regreso: Mapped[Optional[time]] = mapped_column("HoraRegreso", Time)
    fecha_hora_salida: Mapped[Optional[datetime]] = mapped_column(ColTrayectos.FECHA_SALIDA, DateTime)
    fecha_hora_regreso: Mapped[Optional[datetime]] = mapped_column(
        ColTrayectos.FECHA_REGRESO, DateTime, nullable=True
    )
    plazas_totales: Mapped[int] = mapped_column(ColTrayectos.PLAZAS_TOTALES, Integer, nullable=False)
    divide_gastos: Mapped[bool] = mapped_column(
        ColTrayectos.DIVIDE_GASTOS, Boolean, nullable=False, default=False, server_default=text("0")
    )
    descripcion_reglas: Mapped[Optional[str]] = mapped_column(
        ColTrayectos.DESCRIPCION_REGLAS, Text, nullable=True
    )
    estado_administrativo: Mapped[str] = mapped_column(
        ColTrayectos.ESTADO,
        String(20),
        nullable=False,
        default=EstadoTrayecto.ACTIVO,
        server_default=text(f"'{EstadoTrayecto.ACTIVO}'"),
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        ColTrayectos.FECHA_CREACION, DateTime, nullable=False, default=ahora_bd
    )

    conductor: Mapped[CursoUsuarioTajamar] = relationship(
        foreign_keys=[conductor_id_curso_tajamar], backref="trayectos_conducidos", lazy="joined"
    )
    evento: Mapped[Optional[Evento]] = relationship(backref="trayectos")
    origen: Mapped[Ubicacion] = relationship(
        foreign_keys=[id_ubicacion_origen], backref="trayectos_origen", lazy="joined"
    )
    destino: Mapped[Ubicacion] = relationship(
        foreign_keys=[id_ubicacion_destino], backref="trayectos_destino", lazy="joined"
    )
    dias_recurrencia: Mapped[List["TrayectoDiaRecurrencia"]] = relationship(
        back_populates="trayecto",
        cascade="all, delete-orphan",
        order_by="TrayectoDiaRecurrencia.dia_semana",
    )
    pasajeros: Mapped[List["PasajeroTrayecto"]] = relationship(
        back_populates="trayecto",
        cascade="all, delete-orphan",
        order_by="PasajeroTrayecto.id_pasajero",
    )


class TrayectoDiaRecurrencia(Base):
    __tablename__ = Tablas.TRAYECTOS_DIAS_RECURRENCIA

    id_trayecto: Mapped[int] = mapped_column(
        ColDiasRecurrencia.ID_TRAYECTO,
        ForeignKey(f"{Tablas.TRAYECTOS}.{ColTrayectos.ID}"),
        primary_key=True,
    )
    dia_semana: Mapped[int] = mapped_column(ColDiasRecurrencia.DIA, Integer().with_variant(TINYINT(), "mssql"), primary_key=True)

    trayecto: Mapped[Trayecto] = relationship(back_populates="dias_recurrencia")


class PasajeroTrayecto(Base):
    __tablename__ = Tablas.PASAJEROS_TRAYECTO
    __table_args__ = (
        Index(
            "UX_Pasajero_Trayecto_Unido",
            ColPasajerosTrayecto.ID_CURSO_TAJAMAR,
            ColPasajerosTrayecto.ID_TRAYECTO,
            unique=True,
            mssql_where=text(
                f"{ColPasajerosTrayecto.ESTADO} = '{EstadoParticipacion.UNIDO}'"
            ),
            sqlite_where=text(
                f"{ColPasajerosTrayecto.ESTADO} = '{EstadoParticipacion.UNIDO}'"
            ),
        ),
        Index("IX_PasajerosTrayecto_Trayecto", ColPasajerosTrayecto.ID_TRAYECTO),
        Index(
            "IX_PasajerosTrayecto_Trayecto_Estado",
            ColPasajerosTrayecto.ID_TRAYECTO,
            ColPasajerosTrayecto.ESTADO,
        ),
        {"implicit_returning": False},
    )

    id_pasajero: Mapped[int] = mapped_column(
        ColPasajerosTrayecto.ID, Integer, primary_key=True, autoincrement=True
    )
    id_trayecto: Mapped[int] = mapped_column(
        ColPasajerosTrayecto.ID_TRAYECTO,
        ForeignKey(f"{Tablas.TRAYECTOS}.{ColTrayectos.ID}"),
        nullable=False,
    )
    id_curso_tajamar_pasajero: Mapped[int] = mapped_column(
        ColPasajerosTrayecto.ID_CURSO_TAJAMAR,
        ForeignKey(f"{Tablas.CURSOS_USUARIOS_TAJAMAR}.{ColCursosUsuariosTajamar.ID}"),
        nullable=False,
    )
    estado_participacion: Mapped[str] = mapped_column(
        ColPasajerosTrayecto.ESTADO,
        String(20),
        nullable=False,
        default=EstadoParticipacion.UNIDO,
        server_default=text(f"'{EstadoParticipacion.UNIDO}'"),
    )
    fecha_union: Mapped[datetime] = mapped_column(
        ColPasajerosTrayecto.FECHA_UNION, DateTime, nullable=False, default=ahora_bd
    )
    fecha_salida: Mapped[Optional[datetime]] = mapped_column(
        ColPasajerosTrayecto.FECHA_SALIDA, DateTime, nullable=True
    )

    trayecto: Mapped[Trayecto] = relationship(back_populates="pasajeros")
    curso_usuario: Mapped[CursoUsuarioTajamar] = relationship(backref="pasajerias_trayecto", lazy="joined")
