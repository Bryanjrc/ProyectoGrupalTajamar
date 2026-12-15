"""Modelos ORM y mapeo centralizado de nombres de tablas/columnas.

IMPORTANTE (validación con Paco): todos los nombres físicos del esquema 3FN
están declarados en las clases ``Tablas`` y ``Col*`` de este módulo. Cuando se
cierre el DDL definitivo solo hay que ajustar dichos nombres aquí; el resto de
la aplicación usa atributos ORM y constantes de estado, nunca SQL concatenado.
"""

from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# ---------------------------------------------------------------------------
# Nombres físicos (único punto de ajuste ante cambios del DDL)
# ---------------------------------------------------------------------------
class Tablas:
    ALUMNOS = "ALUMNOS"
    CURSOS = "CURSOS"
    ROLES = "ROLES"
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
    ID = "IdAlumno"
    NOMBRE = "Nombre"
    APELLIDOS = "Apellidos"
    EMAIL = "EmailInstitucional"
    ACTIVO = "Activo"
    FECHA_ALTA = "FechaAlta"


class ColCursos:
    ID = "IdCurso"
    CODIGO = "CodigoCurso"
    NOMBRE = "NombreCurso"
    ANIO = "AnioAcademico"
    ACTIVO = "Activo"


class ColRoles:
    ID = "IdRol"
    NOMBRE = "NombreRol"


class ColCursosUsuariosTajamar:
    ID = "IdCursosTajamar"
    ID_ALUMNO = "IdAlumno"
    ID_CURSO = "IdCurso"
    ID_ROL = "IdRol"
    ACTIVO = "Activo"


class ColEtiquetas:
    ID = "IdEtiqueta"
    ID_CURSO = "IdCurso"
    NOMBRE = "NombreEtiqueta"
    COLOR = "Color"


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
    CREADO_POR = "CreadoPorIdCursoTajamar"
    FECHA_CREACION = "FechaCreacion"


class ColAsistentesConferencia:
    ID = "IdAsistenteConferencia"
    ID_EVENTO = "IdEvento"
    ID_CURSO_TAJAMAR = "IdCursoTajamar"
    FECHA_INSCRIPCION = "FechaInscripcion"


class ColGruposHackathon:
    ID = "IdGrupo"
    ID_EVENTO = "IdEvento"
    NOMBRE = "NombreGrupo"
    CREADOR = "CreadorIdCursoTajamar"
    MAX_MIEMBROS = "MaxMiembros"
    ESTADO = "Estado"
    FECHA_CREACION = "FechaCreacion"


class ColMiembrosGrupo:
    ID = "IdMiembroGrupo"
    ID_GRUPO = "IdGrupo"
    ID_CURSO_TAJAMAR = "IdCursoTajamar"
    ESTADO = "EstadoMiembro"
    FECHA_UNION = "FechaUnion"
    FECHA_SALIDA = "FechaSalida"


class ColUbicaciones:
    ID = "IdUbicacion"
    DIRECCION = "DireccionTexto"
    LATITUD = "Latitud"
    LONGITUD = "Longitud"
    PLACE_ID = "PlaceIdExterno"
    ES_FRECUENTE = "EsFrecuente"
    FECHA_CREACION = "FechaCreacion"


class ColTrayectos:
    ID = "IdTrayecto"
    CONDUCTOR = "ConductorIdCursoTajamar"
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


class ColPasajerosTrayecto:
    ID = "IdPasajeroTrayecto"
    ID_TRAYECTO = "IdTrayecto"
    ID_CURSO_TAJAMAR = "IdCursoTajamarPasajero"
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
    ACTIVO = "ACTIVO"
    CANCELADO = "CANCELADO"


class EstadoGrupo:
    ACTIVO = "ACTIVO"
    CANCELADO = "CANCELADO"


class EstadoMiembro:
    ACTIVO = "ACTIVO"
    SALIO = "SALIO"


class TipoTrayecto:
    RECURRENTE = "RECURRENTE"
    EVENTO = "EVENTO"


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
    CANCELADO_CONDUCTOR = "CANCELADO_CONDUCTOR"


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
    fecha_alta: Mapped[datetime] = mapped_column(
        ColAlumnos.FECHA_ALTA, DateTime, nullable=False, default=ahora_bd
    )


class Curso(Base):
    __tablename__ = Tablas.CURSOS

    id_curso: Mapped[int] = mapped_column(ColCursos.ID, Integer, primary_key=True, autoincrement=True)
    codigo_curso: Mapped[str] = mapped_column(ColCursos.CODIGO, String(20), nullable=False)
    nombre_curso: Mapped[str] = mapped_column(ColCursos.NOMBRE, String(150), nullable=False)
    anio_academico: Mapped[str] = mapped_column(ColCursos.ANIO, String(20), nullable=False)
    activo: Mapped[bool] = mapped_column(
        ColCursos.ACTIVO, Boolean, nullable=False, default=True, server_default=text("1")
    )


class Rol(Base):
    __tablename__ = Tablas.ROLES

    id_rol: Mapped[int] = mapped_column(ColRoles.ID, Integer, primary_key=True, autoincrement=True)
    nombre_rol: Mapped[str] = mapped_column(ColRoles.NOMBRE, String(50), nullable=False)


class CursoUsuarioTajamar(Base):
    __tablename__ = Tablas.CURSOS_USUARIOS_TAJAMAR
    __table_args__ = (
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
    id_rol: Mapped[int] = mapped_column(
        ColCursosUsuariosTajamar.ID_ROL,
        ForeignKey(f"{Tablas.ROLES}.{ColRoles.ID}"),
        nullable=False,
    )
    activo: Mapped[bool] = mapped_column(
        ColCursosUsuariosTajamar.ACTIVO,
        Boolean,
        nullable=False,
        default=True,
        server_default=text("1"),
    )

    alumno: Mapped[Alumno] = relationship(backref="cursos_usuario", lazy="joined")
    curso: Mapped[Curso] = relationship(backref="usuarios", lazy="joined")
    rol: Mapped[Rol] = relationship(backref="usuarios", lazy="joined")


class EtiquetaGrupo(Base):
    __tablename__ = Tablas.ETIQUETAS_GRUPO
    __table_args__ = (
        Index("UX_Etiquetas_Curso", ColEtiquetas.ID_CURSO, unique=True,
              mssql_where=text("IdCurso IS NOT NULL")),
    )

    id_etiqueta: Mapped[int] = mapped_column(ColEtiquetas.ID, Integer, primary_key=True, autoincrement=True)
    id_curso: Mapped[Optional[int]] = mapped_column(
        ColEtiquetas.ID_CURSO, ForeignKey(f"{Tablas.CURSOS}.{ColCursos.ID}"), nullable=True
    )
    nombre_etiqueta: Mapped[str] = mapped_column(ColEtiquetas.NOMBRE, String(150), nullable=False)
    color: Mapped[Optional[str]] = mapped_column(ColEtiquetas.COLOR, String(20), nullable=True)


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
    ubicacion: Mapped[Optional[str]] = mapped_column(ColEventos.UBICACION, String(200), nullable=True)
    estado: Mapped[str] = mapped_column(
        ColEventos.ESTADO,
        String(20),
        nullable=False,
        default=EstadoEvento.ACTIVO,
        server_default=text(f"'{EstadoEvento.ACTIVO}'"),
    )
    creado_por_id_curso_tajamar: Mapped[int] = mapped_column(
        ColEventos.CREADO_POR,
        ForeignKey(f"{Tablas.CURSOS_USUARIOS_TAJAMAR}.{ColCursosUsuariosTajamar.ID}"),
        nullable=False,
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        ColEventos.FECHA_CREACION, DateTime, nullable=False, default=ahora_bd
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
    estado: Mapped[str] = mapped_column(
        ColGruposHackathon.ESTADO,
        String(20),
        nullable=False,
        default=EstadoGrupo.ACTIVO,
        server_default=text(f"'{EstadoGrupo.ACTIVO}'"),
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        ColGruposHackathon.FECHA_CREACION, DateTime, nullable=False, default=ahora_bd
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
    es_frecuente: Mapped[bool] = mapped_column(
        ColUbicaciones.ES_FRECUENTE, Boolean, nullable=False, default=False, server_default=text("0")
    )
    fecha_creacion: Mapped[datetime] = mapped_column(
        ColUbicaciones.FECHA_CREACION, DateTime, nullable=False, default=ahora_bd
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
    fecha_hora_salida: Mapped[datetime] = mapped_column(ColTrayectos.FECHA_SALIDA, DateTime, nullable=False)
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
    dia_semana: Mapped[int] = mapped_column(ColDiasRecurrencia.DIA, Integer, primary_key=True)

    trayecto: Mapped[Trayecto] = relationship(back_populates="dias_recurrencia")


class PasajeroTrayecto(Base):
    __tablename__ = Tablas.PASAJEROS_TRAYECTO
    __table_args__ = (
        Index(
            "UX_Pasajero_Un_Trayecto_Activo",
            ColPasajerosTrayecto.ID_CURSO_TAJAMAR,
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
        String(30),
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
