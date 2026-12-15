"""Reglas de negocio de trayectos compartidos y pasajeros."""

from datetime import date, datetime, time, timedelta
from typing import List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.db.models import (
    EstadoEvento,
    EstadoParticipacion,
    EstadoTrayecto,
    Evento,
    Modalidad,
    PasajeroTrayecto,
    TipoTrayecto,
    Trayecto,
    TrayectoDiaRecurrencia,
    Ubicacion,
    ahora_bd,
    trayectos_estado,
)
from app.schemas.auth import TokenPayload
from app.schemas.trayectos import (
    TrayectoCreate,
    TrayectoDetalleMiembroOut,
    TrayectoPublicoOut,
)
from app.services.comunes import (
    bloqueo_actualizacion,
    normalizar_datetime,
    usuario_basico,
)
from app.services.ubicaciones_service import obtener_o_crear_ubicacion


def _opciones_trayecto():
    return (
        joinedload(Trayecto.conductor),
        joinedload(Trayecto.evento),
        joinedload(Trayecto.origen),
        joinedload(Trayecto.destino),
        selectinload(Trayecto.dias_recurrencia),
        selectinload(Trayecto.pasajeros).joinedload(PasajeroTrayecto.curso_usuario),
    )


def _pasajeros_unidos(trayecto: Trayecto) -> List[PasajeroTrayecto]:
    return [
        p
        for p in trayecto.pasajeros
        if p.estado_participacion == EstadoParticipacion.UNIDO
    ]


def _plazas_disponibles(trayecto: Trayecto) -> int:
    return max(0, trayecto.plazas_totales - len(_pasajeros_unidos(trayecto)))


def _trayecto_publico_out(trayecto: Trayecto, plazas: int | None = None) -> TrayectoPublicoOut:
    return TrayectoPublicoOut(
        id_trayecto=trayecto.id_trayecto,
        conductor=usuario_basico(trayecto.conductor),
        tipo_trayecto=trayecto.tipo_trayecto,  # type: ignore[arg-type]
        id_evento=trayecto.id_evento,
        titulo_evento=trayecto.evento.titulo if trayecto.evento else None,
        modalidad=trayecto.modalidad,  # type: ignore[arg-type]
        origen=trayecto.origen,
        destino=trayecto.destino,
        fecha_hora_salida=trayecto.fecha_hora_salida,
        fecha_hora_regreso=trayecto.fecha_hora_regreso,
        dias_recurrencia=[d.dia_semana for d in trayecto.dias_recurrencia],
        plazas_totales=trayecto.plazas_totales,
        plazas_disponibles=plazas if plazas is not None else _plazas_disponibles(trayecto),
        divide_gastos=trayecto.divide_gastos,
        descripcion_reglas=trayecto.descripcion_reglas,
        estado_administrativo=trayecto.estado_administrativo,
    )


def _trayecto_detalle_out(
    trayecto: Trayecto, id_curso_tajamar: int
) -> TrayectoDetalleMiembroOut:
    publico = _trayecto_publico_out(trayecto)
    pasajeros = _pasajeros_unidos(trayecto)
    es_conductor = trayecto.conductor_id_curso_tajamar == id_curso_tajamar
    usuario_unido = any(
        p.id_curso_tajamar_pasajero == id_curso_tajamar for p in pasajeros
    )
    return TrayectoDetalleMiembroOut(
        **publico.model_dump(),
        es_conductor=es_conductor,
        usuario_unido=usuario_unido,
        pasajeros_unidos=[usuario_basico(p.curso_usuario) for p in pasajeros],
    )


def _cargar_trayecto(db: Session, id_trayecto: int) -> Trayecto:
    trayecto = db.scalar(
        select(Trayecto)
        .options(*_opciones_trayecto())
        .where(Trayecto.id_trayecto == id_trayecto)
        .execution_options(populate_existing=True)
    )
    if trayecto is None:
        raise NotFoundError("El trayecto indicado no existe.")
    return trayecto


def _bloquear_trayecto(db: Session, id_trayecto: int) -> Trayecto:
    stmt = bloqueo_actualizacion(
        select(Trayecto).where(Trayecto.id_trayecto == id_trayecto), Trayecto, db
    )
    trayecto = db.scalar(stmt)
    if trayecto is None:
        raise NotFoundError("El trayecto indicado no existe.")
    return trayecto


def _es_miembro(trayecto: Trayecto, id_curso_tajamar: int) -> bool:
    return trayecto.conductor_id_curso_tajamar == id_curso_tajamar or any(
        p.id_curso_tajamar_pasajero == id_curso_tajamar
        and p.estado_participacion == EstadoParticipacion.UNIDO
        for p in trayecto.pasajeros
    )


def listar_trayectos(
    db: Session,
    sesion: TokenPayload,
    *,
    origen: Optional[str] = None,
    destino: Optional[str] = None,
    q: Optional[str] = None,
    fecha: Optional[date] = None,
    fecha_desde: Optional[date] = None,
    fecha_hasta: Optional[date] = None,
    tipo_trayecto: Optional[str] = None,
    id_evento: Optional[int] = None,
    divide_gastos: Optional[bool] = None,
) -> List[TrayectoPublicoOut]:
    # La consulta pública solo necesita el recuento, nunca las identidades de pasajeros.
    if db.get_bind().dialect.name == "mssql":
        plazas = trayectos_estado.c.PlazasDisponibles
        stmt = select(Trayecto, plazas).join(
            trayectos_estado, trayectos_estado.c.IdTrayecto == Trayecto.id_trayecto
        )
    else:  # SQLite de pruebas, sin vistas T-SQL
        plazas = Trayecto.plazas_totales - (
            select(func.count(PasajeroTrayecto.id_pasajero))
            .where(
                PasajeroTrayecto.id_trayecto == Trayecto.id_trayecto,
                PasajeroTrayecto.estado_participacion == EstadoParticipacion.UNIDO,
            )
            .correlate(Trayecto)
            .scalar_subquery()
        )
        stmt = select(Trayecto, plazas)
    stmt = stmt.options(
        joinedload(Trayecto.evento), selectinload(Trayecto.dias_recurrencia)
    ).where(
        Trayecto.estado_administrativo == EstadoTrayecto.ACTIVO, plazas > 0
    )

    if tipo_trayecto:
        if tipo_trayecto not in (TipoTrayecto.RECURRENTE, TipoTrayecto.EVENTO):
            raise BadRequestError("El tipo de trayecto debe ser RECURRENTE o EVENTO.")
        stmt = stmt.where(Trayecto.tipo_trayecto == tipo_trayecto)
    if id_evento is not None:
        stmt = stmt.where(Trayecto.id_evento == id_evento)
    if divide_gastos is not None:
        stmt = stmt.where(Trayecto.divide_gastos == bool(divide_gastos))

    if origen:
        patron = f"%{origen.strip()}%"
        stmt = stmt.where(Trayecto.origen.has(Ubicacion.direccion_texto.ilike(patron)))
    if destino:
        patron = f"%{destino.strip()}%"
        stmt = stmt.where(Trayecto.destino.has(Ubicacion.direccion_texto.ilike(patron)))
    if q:
        patron = f"%{q.strip()}%"
        stmt = stmt.where(
            Trayecto.origen.has(Ubicacion.direccion_texto.ilike(patron))
            | Trayecto.destino.has(Ubicacion.direccion_texto.ilike(patron))
            | Trayecto.descripcion_reglas.ilike(patron)
        )

    if fecha is not None:
        fecha_desde = fecha
        fecha_hasta = fecha
    if fecha_desde is not None:
        stmt = stmt.where(
            Trayecto.fecha_hora_salida >= datetime.combine(fecha_desde, time.min)
        )
    if fecha_hasta is not None:
        stmt = stmt.where(
            Trayecto.fecha_hora_salida < datetime.combine(fecha_hasta + timedelta(days=1), time.min)
        )

    filas = db.execute(stmt.order_by(Trayecto.fecha_hora_salida, Trayecto.id_trayecto))
    return [_trayecto_publico_out(trayecto, libres) for trayecto, libres in filas]


def mis_trayectos(db: Session, sesion: TokenPayload) -> List[TrayectoDetalleMiembroOut]:
    subq_pasajero = (
        select(PasajeroTrayecto.id_trayecto)
        .where(
            PasajeroTrayecto.id_curso_tajamar_pasajero == sesion.id_cursos_tajamar,
            PasajeroTrayecto.estado_participacion == EstadoParticipacion.UNIDO,
        )
        .scalar_subquery()
    )
    stmt = (
        select(Trayecto)
        .options(*_opciones_trayecto())
        .where(
            or_(
                Trayecto.conductor_id_curso_tajamar == sesion.id_cursos_tajamar,
                Trayecto.id_trayecto.in_(subq_pasajero),
            )
        )
        .order_by(Trayecto.fecha_hora_salida.desc())
    )
    trayectos = db.scalars(stmt).unique().all()
    return [_trayecto_detalle_out(trayecto, sesion.id_cursos_tajamar) for trayecto in trayectos]


def obtener_trayecto(
    db: Session, sesion: TokenPayload, id_trayecto: int
) -> TrayectoPublicoOut | TrayectoDetalleMiembroOut:
    trayecto = _cargar_trayecto(db, id_trayecto)
    if _es_miembro(trayecto, sesion.id_cursos_tajamar):
        return _trayecto_detalle_out(trayecto, sesion.id_cursos_tajamar)
    return _trayecto_publico_out(trayecto)


def _validar_creacion(datos: TrayectoCreate) -> None:
    if datos.tipo_trayecto == TipoTrayecto.EVENTO and datos.id_evento is None:
        raise BadRequestError("Un trayecto de tipo EVENTO requiere id_evento.")

    if datos.tipo_trayecto == TipoTrayecto.RECURRENTE:
        if datos.id_evento is not None:
            raise BadRequestError("Un trayecto recurrente no puede vincularse a un evento.")
        if not datos.dias_recurrencia:
            raise BadRequestError(
                "Un trayecto RECURRENTE requiere al menos un día de recurrencia."
            )
        if any(dia < 1 or dia > 7 for dia in datos.dias_recurrencia):
            raise BadRequestError("Los días de recurrencia deben estar entre 1 (lunes) y 7 (domingo).")

    if len(set(datos.dias_recurrencia)) != len(datos.dias_recurrencia):
        raise BadRequestError("Los días de recurrencia no pueden estar repetidos.")

    salida = normalizar_datetime(datos.fecha_hora_salida)
    regreso = normalizar_datetime(datos.fecha_hora_regreso)
    if datos.modalidad == Modalidad.IDA_Y_VUELTA and regreso is None:
        raise BadRequestError("La modalidad IDA_Y_VUELTA requiere fecha_hora_regreso.")
    if regreso is not None and salida is not None and regreso <= salida:
        raise BadRequestError("La fecha de regreso debe ser posterior a la de salida.")

    if not 1 <= datos.plazas_totales <= 8:
        raise BadRequestError("El número de plazas debe estar entre 1 y 8.")


def crear_trayecto(
    db: Session, sesion: TokenPayload, datos: TrayectoCreate
) -> TrayectoDetalleMiembroOut:
    _validar_creacion(datos)

    id_evento = None
    if datos.tipo_trayecto == TipoTrayecto.EVENTO:
        evento = db.get(Evento, datos.id_evento)
        if evento is None or evento.estado not in EstadoEvento.ABIERTOS:
            raise BadRequestError("El evento indicado no existe o no está activo.")
        id_evento = evento.id_evento

    origen = obtener_o_crear_ubicacion(db, datos.origen)
    destino = obtener_o_crear_ubicacion(db, datos.destino)

    trayecto = Trayecto(
        conductor_id_curso_tajamar=sesion.id_cursos_tajamar,
        tipo_trayecto=datos.tipo_trayecto,
        id_evento=id_evento,
        modalidad=datos.modalidad,
        id_ubicacion_origen=origen.id_ubicacion,
        id_ubicacion_destino=destino.id_ubicacion,
        fecha_hora_salida=normalizar_datetime(datos.fecha_hora_salida),
        fecha_hora_regreso=normalizar_datetime(datos.fecha_hora_regreso),
        plazas_totales=datos.plazas_totales,
        divide_gastos=datos.divide_gastos,
        descripcion_reglas=datos.descripcion_reglas,
        estado_administrativo=EstadoTrayecto.ACTIVO,
        fecha_creacion=ahora_bd(),
    )
    db.add(trayecto)
    db.flush()

    if datos.tipo_trayecto == TipoTrayecto.RECURRENTE:
        for dia in sorted(set(datos.dias_recurrencia)):
            db.add(TrayectoDiaRecurrencia(id_trayecto=trayecto.id_trayecto, dia_semana=dia))

    db.commit()
    return _trayecto_detalle_out(
        _cargar_trayecto(db, trayecto.id_trayecto), sesion.id_cursos_tajamar
    )


def unirse_trayecto(
    db: Session, sesion: TokenPayload, id_trayecto: int
) -> TrayectoDetalleMiembroOut:
    trayecto = _bloquear_trayecto(db, id_trayecto)

    if trayecto.estado_administrativo != EstadoTrayecto.ACTIVO:
        raise ConflictError("El trayecto ya no está activo.")
    if trayecto.conductor_id_curso_tajamar == sesion.id_cursos_tajamar:
        raise BadRequestError("No puedes unirte a tu propio trayecto.")

    existente = db.scalar(
        select(PasajeroTrayecto).where(
            PasajeroTrayecto.id_curso_tajamar_pasajero == sesion.id_cursos_tajamar,
            PasajeroTrayecto.estado_participacion == EstadoParticipacion.UNIDO,
        )
    )
    if existente is not None:
        if existente.id_trayecto == id_trayecto:
            raise ConflictError("Ya estás unido a este trayecto.")
        raise ConflictError(
            "Ya estás unido a otro trayecto activo. Sal de ese trayecto antes de unirte a otro."
        )

    ocupadas = db.scalar(
        select(func.count(PasajeroTrayecto.id_pasajero)).where(
            PasajeroTrayecto.id_trayecto == id_trayecto,
            PasajeroTrayecto.estado_participacion == EstadoParticipacion.UNIDO,
        )
    )
    if int(ocupadas or 0) >= trayecto.plazas_totales:
        raise ConflictError("El trayecto ya no tiene plazas disponibles.")

    db.add(
        PasajeroTrayecto(
            id_trayecto=id_trayecto,
            id_curso_tajamar_pasajero=sesion.id_cursos_tajamar,
            estado_participacion=EstadoParticipacion.UNIDO,
            fecha_union=ahora_bd(),
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "Ya estás unido a otro trayecto activo. Sal de ese trayecto antes de unirte a otro."
        ) from exc

    return _trayecto_detalle_out(
        _cargar_trayecto(db, id_trayecto), sesion.id_cursos_tajamar
    )


def salir_trayecto(
    db: Session, sesion: TokenPayload, id_trayecto: int
) -> TrayectoPublicoOut:
    _bloquear_trayecto(db, id_trayecto)

    participacion = db.scalar(
        select(PasajeroTrayecto).where(
            PasajeroTrayecto.id_trayecto == id_trayecto,
            PasajeroTrayecto.id_curso_tajamar_pasajero == sesion.id_cursos_tajamar,
            PasajeroTrayecto.estado_participacion == EstadoParticipacion.UNIDO,
        )
    )
    if participacion is None:
        raise BadRequestError("No estás unido a este trayecto.")

    participacion.estado_participacion = EstadoParticipacion.SALIO
    participacion.fecha_salida = ahora_bd()
    db.commit()

    return _trayecto_publico_out(_cargar_trayecto(db, id_trayecto))


def cancelar_trayecto(
    db: Session, sesion: TokenPayload, id_trayecto: int
) -> TrayectoDetalleMiembroOut:
    trayecto = _bloquear_trayecto(db, id_trayecto)

    if trayecto.conductor_id_curso_tajamar != sesion.id_cursos_tajamar:
        raise ForbiddenError("Solo el conductor puede cancelar este trayecto.")
    if trayecto.estado_administrativo != EstadoTrayecto.ACTIVO:
        raise ConflictError("El trayecto ya no está activo.")

    trayecto.estado_administrativo = EstadoTrayecto.CANCELADO

    pasajeros = db.scalars(
        select(PasajeroTrayecto).where(
            PasajeroTrayecto.id_trayecto == id_trayecto,
            PasajeroTrayecto.estado_participacion == EstadoParticipacion.UNIDO,
        )
    ).all()
    momento = ahora_bd()
    for pasajero in pasajeros:
        pasajero.estado_participacion = EstadoParticipacion.SALIO
        pasajero.fecha_salida = momento

    db.commit()
    return _trayecto_detalle_out(
        _cargar_trayecto(db, id_trayecto), sesion.id_cursos_tajamar
    )
