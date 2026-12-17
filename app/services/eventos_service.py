"""Reglas de negocio de calendario, conferencias y hackathons."""

import calendar
from datetime import date, datetime, time
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.db.models import (
    AsistenteConferencia,
    EstadoEvento,
    EstadoMiembro,
    EstadoTrayecto,
    EtiquetaGrupo,
    Evento,
    GrupoHackathon,
    MiembroGrupoHackathon,
    TipoEvento,
    Trayecto,
    ahora_bd,
)
from app.db.seed import ETIQUETAS_INICIALES
from app.schemas.auth import TokenPayload
from app.schemas.eventos import EventoCreate, EventoOut, GrupoCreate, GrupoHackathonOut
from app.services.comunes import bloqueo_actualizacion, normalizar_datetime, usuario_basico


def _opciones_evento():
    return (
        joinedload(Evento.etiqueta),
        selectinload(Evento.asistentes).joinedload(AsistenteConferencia.curso_usuario),
        selectinload(Evento.grupos)
        .selectinload(GrupoHackathon.miembros)
        .joinedload(MiembroGrupoHackathon.curso_usuario),
    )


def _grupo_out(grupo: GrupoHackathon, id_curso_tajamar: int) -> GrupoHackathonOut:
    activos = [m for m in grupo.miembros if m.estado_miembro == EstadoMiembro.ACTIVO]
    plazas_ocupadas = len(activos)
    completo = plazas_ocupadas >= grupo.max_miembros
    es_miembro = any(m.id_curso_tajamar == id_curso_tajamar for m in activos)

    # Privacidad: un grupo lleno oculta a sus integrantes a quien no pertenece.
    if completo and not es_miembro:
        miembros = []
    else:
        miembros = [usuario_basico(m.curso_usuario) for m in activos]

    return GrupoHackathonOut(
        id_grupo=grupo.id_grupo,
        id_evento=grupo.id_evento,
        nombre_grupo=grupo.nombre_grupo,
        creador_id_cursos_tajamar=grupo.creador_id_curso_tajamar,
        max_miembros=grupo.max_miembros,
        plazas_ocupadas=plazas_ocupadas,
        grupo_completo=completo,
        es_miembro=es_miembro,
        miembros=miembros,
    )


def _puede_gestionar(evento: Evento, id_curso_tajamar: int) -> bool:
    return (
        evento.creado_por_id_curso_tajamar == id_curso_tajamar
        and evento.estado in EstadoEvento.ABIERTOS
    )


def _evento_out(evento: Evento, id_curso_tajamar: int) -> EventoOut:
    if evento.tipo_evento == TipoEvento.CONFERENCIA:
        asistentes = [usuario_basico(a.curso_usuario) for a in evento.asistentes]
        return EventoOut(
            id_evento=evento.id_evento,
            puede_gestionar=_puede_gestionar(evento, id_curso_tajamar),
            titulo=evento.titulo,
            descripcion=evento.descripcion,
            tipo_evento=TipoEvento.CONFERENCIA,
            id_etiqueta=evento.id_etiqueta,
            nombre_etiqueta=evento.etiqueta.nombre_etiqueta,
            fecha_inicio=evento.fecha_inicio,
            fecha_fin=evento.fecha_fin,
            ubicacion=evento.ubicacion,
            estado=evento.estado,
            total_asistentes=len(asistentes),
            usuario_inscrito=any(
                a.id_curso_tajamar == id_curso_tajamar for a in evento.asistentes
            ),
            asistentes=asistentes,
            grupos=[],
        )

    grupos = [
        _grupo_out(grupo, id_curso_tajamar)
        for grupo in evento.grupos
    ]
    return EventoOut(
        id_evento=evento.id_evento,
        puede_gestionar=_puede_gestionar(evento, id_curso_tajamar),
        titulo=evento.titulo,
        descripcion=evento.descripcion,
        tipo_evento=TipoEvento.HACKATHON,
        id_etiqueta=evento.id_etiqueta,
        nombre_etiqueta=evento.etiqueta.nombre_etiqueta,
        fecha_inicio=evento.fecha_inicio,
        fecha_fin=evento.fecha_fin,
        ubicacion=evento.ubicacion,
        estado=evento.estado,
        total_asistentes=None,
        usuario_inscrito=False,
        asistentes=[],
        grupos=grupos,
    )


def _cargar_evento(db: Session, id_evento: int) -> Evento:
    evento = db.scalar(
        select(Evento)
        .options(*_opciones_evento())
        .where(Evento.id_evento == id_evento)
        .execution_options(populate_existing=True)
    )
    if evento is None or evento.estado == EstadoEvento.CANCELADO:
        raise NotFoundError("El evento indicado no existe.")
    return evento


def _bloquear_evento(db: Session, id_evento: int) -> Evento:
    stmt = bloqueo_actualizacion(
        select(Evento).where(Evento.id_evento == id_evento), Evento, db
    )
    evento = db.scalar(stmt)
    if evento is None or evento.estado == EstadoEvento.CANCELADO:
        raise NotFoundError("El evento indicado no existe.")
    return evento


def _cargar_grupo(db: Session, id_grupo: int) -> GrupoHackathon:
    grupo = db.scalar(
        select(GrupoHackathon)
        .options(
            joinedload(GrupoHackathon.evento),
            selectinload(GrupoHackathon.miembros).joinedload(
                MiembroGrupoHackathon.curso_usuario
            ),
        )
        .where(GrupoHackathon.id_grupo == id_grupo)
        .execution_options(populate_existing=True)
    )
    if grupo is None:
        raise NotFoundError("El grupo indicado no existe.")
    return grupo


def _pertenece_a_grupo_activo(
    db: Session, id_curso_tajamar: int, id_evento: int, excluir_grupo: Optional[int] = None
) -> Optional[int]:
    stmt = (
        select(GrupoHackathon.id_grupo)
        .join(
            MiembroGrupoHackathon,
            MiembroGrupoHackathon.id_grupo == GrupoHackathon.id_grupo,
        )
        .where(
            MiembroGrupoHackathon.id_curso_tajamar == id_curso_tajamar,
            MiembroGrupoHackathon.estado_miembro == EstadoMiembro.ACTIVO,
            GrupoHackathon.id_evento == id_evento,
        )
    )
    if excluir_grupo is not None:
        stmt = stmt.where(GrupoHackathon.id_grupo != excluir_grupo)
    return db.scalar(stmt)


def listar_eventos(
    db: Session,
    sesion: TokenPayload,
    *,
    q: Optional[str] = None,
    tipo_evento: Optional[str] = None,
    id_etiqueta: Optional[int] = None,
    fecha_desde: Optional[date] = None,
    fecha_hasta: Optional[date] = None,
    mes: Optional[str] = None,
) -> List[EventoOut]:
    stmt = (
        select(Evento)
        .options(*_opciones_evento())
        .where(Evento.estado.in_(EstadoEvento.ABIERTOS))
    )

    if q:
        patron = f"%{q.strip()}%"
        stmt = stmt.where(
            Evento.titulo.ilike(patron) | Evento.descripcion.ilike(patron)
        )
    if tipo_evento:
        if tipo_evento not in (TipoEvento.CONFERENCIA, TipoEvento.HACKATHON):
            raise BadRequestError("El tipo de evento debe ser CONFERENCIA o HACKATHON.")
        stmt = stmt.where(Evento.tipo_evento == tipo_evento)
    if id_etiqueta is not None:
        stmt = stmt.where(Evento.id_etiqueta == id_etiqueta)

    if mes:
        try:
            anio, numero_mes = (int(parte) for parte in mes.split("-"))
            primer_dia = date(anio, numero_mes, 1)
        except (ValueError, TypeError) as exc:
            raise BadRequestError("El parámetro 'mes' debe tener el formato YYYY-MM.") from exc
        ultimo_dia = date(
            anio, numero_mes, calendar.monthrange(anio, numero_mes)[1]
        )
        fecha_desde = primer_dia
        fecha_hasta = ultimo_dia

    if fecha_desde is not None:
        inicio = datetime.combine(fecha_desde, time.min)
        stmt = stmt.where(Evento.fecha_fin >= inicio)
    if fecha_hasta is not None:
        fin = datetime.combine(fecha_hasta, time.max)
        stmt = stmt.where(Evento.fecha_inicio <= fin)

    eventos = db.scalars(stmt.order_by(Evento.fecha_inicio.asc(), Evento.id_evento.asc())).unique().all()
    return [_evento_out(evento, sesion.id_cursos_tajamar) for evento in eventos]


def _etiquetas_permitidas():
    comunes = [e["nombre_etiqueta"] for e in ETIQUETAS_INICIALES]
    return select(EtiquetaGrupo).where(EtiquetaGrupo.nombre_etiqueta.in_(comunes))


def listar_etiquetas(db: Session, sesion: TokenPayload) -> List[EtiquetaGrupo]:
    return list(db.scalars(_etiquetas_permitidas().order_by(EtiquetaGrupo.id_etiqueta)))


def _aplicar_datos(db: Session, evento: Evento, datos: EventoCreate) -> None:
    inicio = normalizar_datetime(datos.fecha_inicio)
    fin = normalizar_datetime(datos.fecha_fin)
    if inicio != evento.fecha_inicio and datos.fecha_inicio.date() < date.today():
        raise BadRequestError("La fecha de inicio no puede ser anterior a hoy.")
    if inicio is None or fin is None or fin <= inicio:
        raise BadRequestError("La fecha de fin debe ser posterior a la fecha de inicio.")

    etiqueta = db.scalar(_etiquetas_permitidas().where(EtiquetaGrupo.id_etiqueta == datos.id_etiqueta))
    if etiqueta is None:
        raise BadRequestError("Elige una etiqueta de evento válida.")

    titulo = datos.titulo.strip()
    if not titulo:
        raise BadRequestError("El título del evento no puede estar vacío.")

    evento.titulo = titulo
    evento.descripcion = datos.descripcion
    evento.id_etiqueta = datos.id_etiqueta
    evento.fecha_inicio = inicio
    evento.fecha_fin = fin
    evento.ubicacion = datos.ubicacion


def crear_evento(db: Session, sesion: TokenPayload, datos: EventoCreate) -> EventoOut:
    evento = Evento(
        tipo_evento=datos.tipo_evento,
        estado=EstadoEvento.PROGRAMADO,
        creado_por_id_curso_tajamar=sesion.id_cursos_tajamar,
    )
    _aplicar_datos(db, evento, datos)
    db.add(evento)
    db.commit()
    return _evento_out(_cargar_evento(db, evento.id_evento), sesion.id_cursos_tajamar)


def _evento_gestionable(db: Session, sesion: TokenPayload, id_evento: int) -> Evento:
    evento = _bloquear_evento(db, id_evento)
    if not _puede_gestionar(evento, sesion.id_cursos_tajamar):
        raise ForbiddenError("Solo el creador puede gestionar el evento mientras esté activo.")
    return evento


def editar_evento(db: Session, sesion: TokenPayload, id_evento: int, datos: EventoCreate) -> EventoOut:
    evento = _evento_gestionable(db, sesion, id_evento)
    if datos.tipo_evento != evento.tipo_evento:
        raise BadRequestError("No se puede cambiar el tipo de un evento publicado.")
    _aplicar_datos(db, evento, datos)
    db.commit()
    return obtener_evento(db, sesion, id_evento)


def eliminar_evento(db: Session, sesion: TokenPayload, id_evento: int) -> None:
    evento = _evento_gestionable(db, sesion, id_evento)
    activo = db.scalar(select(Trayecto.id_trayecto).where(
        Trayecto.id_evento == id_evento,
        Trayecto.estado_administrativo == EstadoTrayecto.ACTIVO,
    ).limit(1))
    if activo is not None:
        raise ConflictError("Los conductores deben cancelar los trayectos activos antes de eliminar el evento.")
    evento.estado = EstadoEvento.CANCELADO
    db.commit()


def obtener_evento(db: Session, sesion: TokenPayload, id_evento: int) -> EventoOut:
    return _evento_out(_cargar_evento(db, id_evento), sesion.id_cursos_tajamar)


def _validar_plazo_inscripcion(evento: Evento) -> None:
    # El calendario guarda la hora local del evento sin zona horaria.
    if datetime.now() >= evento.fecha_fin:
        raise BadRequestError("El evento ha finalizado. Las inscripciones están cerradas.")


def inscribirse_conferencia(db: Session, sesion: TokenPayload, id_evento: int) -> EventoOut:
    evento = _bloquear_evento(db, id_evento)
    if evento.tipo_evento != TipoEvento.CONFERENCIA:
        raise BadRequestError("Solo es posible inscribirse directamente a una CONFERENCIA.")
    _validar_plazo_inscripcion(evento)
    if evento.estado not in EstadoEvento.ABIERTOS:
        raise BadRequestError("El evento no está activo.")

    ya_inscrito = db.scalar(
        select(AsistenteConferencia).where(
            AsistenteConferencia.id_evento == id_evento,
            AsistenteConferencia.id_curso_tajamar == sesion.id_cursos_tajamar,
        )
    )
    if ya_inscrito is not None:
        raise ConflictError("Ya estás inscrito en esta conferencia.")

    db.add(
        AsistenteConferencia(
            id_evento=id_evento,
            id_curso_tajamar=sesion.id_cursos_tajamar,
            fecha_inscripcion=ahora_bd(),
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Ya estás inscrito en esta conferencia.") from exc

    return _evento_out(_cargar_evento(db, id_evento), sesion.id_cursos_tajamar)


def cancelar_inscripcion(db: Session, sesion: TokenPayload, id_evento: int) -> None:
    evento = _bloquear_evento(db, id_evento)
    if evento.tipo_evento != TipoEvento.CONFERENCIA:
        raise BadRequestError("Solo es posible cancelar la asistencia a una CONFERENCIA.")

    inscripcion = db.scalar(
        select(AsistenteConferencia).where(
            AsistenteConferencia.id_evento == id_evento,
            AsistenteConferencia.id_curso_tajamar == sesion.id_cursos_tajamar,
        )
    )
    if inscripcion is None:
        raise NotFoundError("No estás inscrito en esta conferencia.")

    db.delete(inscripcion)
    db.commit()


def crear_grupo(
    db: Session, sesion: TokenPayload, id_evento: int, datos: GrupoCreate
) -> GrupoHackathonOut:
    evento = _bloquear_evento(db, id_evento)
    if evento.tipo_evento != TipoEvento.HACKATHON:
        raise BadRequestError("Solo se pueden crear grupos en un HACKATHON.")
    _validar_plazo_inscripcion(evento)
    if evento.estado not in EstadoEvento.ABIERTOS:
        raise BadRequestError("El hackathon no está activo.")

    if _pertenece_a_grupo_activo(db, sesion.id_cursos_tajamar, id_evento) is not None:
        raise ConflictError("Ya perteneces a un grupo activo en este hackathon.")

    nombre = datos.nombre_grupo.strip()
    if not nombre:
        raise BadRequestError("El nombre del grupo no puede estar vacío.")

    grupo = GrupoHackathon(
        id_evento=id_evento,
        nombre_grupo=nombre,
        creador_id_curso_tajamar=sesion.id_cursos_tajamar,
        max_miembros=4,
    )
    db.add(grupo)
    db.flush()
    db.add(
        MiembroGrupoHackathon(
            id_grupo=grupo.id_grupo,
            id_curso_tajamar=sesion.id_cursos_tajamar,
            estado_miembro=EstadoMiembro.ACTIVO,
            fecha_union=ahora_bd(),
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Ya perteneces a un grupo activo en este hackathon.") from exc

    return _grupo_out(_cargar_grupo(db, grupo.id_grupo), sesion.id_cursos_tajamar)


def unirse_grupo(db: Session, sesion: TokenPayload, id_grupo: int) -> GrupoHackathonOut:
    id_evento = db.scalar(
        select(GrupoHackathon.id_evento).where(GrupoHackathon.id_grupo == id_grupo)
    )
    if id_evento is None:
        raise NotFoundError("El grupo indicado no existe.")

    _bloquear_evento(db, id_evento)
    grupo = _cargar_grupo(db, id_grupo)

    if grupo.evento.tipo_evento != TipoEvento.HACKATHON:
        raise BadRequestError("El grupo no pertenece a un HACKATHON.")
    _validar_plazo_inscripcion(grupo.evento)
    if grupo.evento.estado not in EstadoEvento.ABIERTOS:
        raise ConflictError("El hackathon ya no está activo.")

    if any(
        m.id_curso_tajamar == sesion.id_cursos_tajamar
        and m.estado_miembro == EstadoMiembro.ACTIVO
        for m in grupo.miembros
    ):
        raise ConflictError("Ya perteneces a este grupo.")

    if _pertenece_a_grupo_activo(
        db, sesion.id_cursos_tajamar, id_evento, excluir_grupo=id_grupo
    ) is not None:
        raise ConflictError("Ya perteneces a otro grupo activo en este hackathon.")

    activos = sum(1 for m in grupo.miembros if m.estado_miembro == EstadoMiembro.ACTIVO)
    if activos >= grupo.max_miembros:
        raise ConflictError("El grupo ya está completo (máximo 4 miembros).")

    db.add(
        MiembroGrupoHackathon(
            id_grupo=id_grupo,
            id_curso_tajamar=sesion.id_cursos_tajamar,
            estado_miembro=EstadoMiembro.ACTIVO,
            fecha_union=ahora_bd(),
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Ya perteneces a un grupo activo en este hackathon.") from exc

    return _grupo_out(_cargar_grupo(db, id_grupo), sesion.id_cursos_tajamar)


def salir_grupo(db: Session, sesion: TokenPayload, id_grupo: int) -> GrupoHackathonOut:
    id_evento = db.scalar(
        select(GrupoHackathon.id_evento).where(GrupoHackathon.id_grupo == id_grupo)
    )
    if id_evento is None:
        raise NotFoundError("El grupo indicado no existe.")

    _bloquear_evento(db, id_evento)
    grupo = _cargar_grupo(db, id_grupo)

    membresia = next(
        (
            m
            for m in grupo.miembros
            if m.id_curso_tajamar == sesion.id_cursos_tajamar
            and m.estado_miembro == EstadoMiembro.ACTIVO
        ),
        None,
    )
    if membresia is None:
        raise BadRequestError("No perteneces a este grupo.")

    membresia.estado_miembro = EstadoMiembro.SALIO
    membresia.fecha_salida = ahora_bd()
    db.commit()

    return _grupo_out(_cargar_grupo(db, id_grupo), sesion.id_cursos_tajamar)
