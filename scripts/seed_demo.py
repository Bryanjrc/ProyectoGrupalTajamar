"""Carga datos de demostración para probar la API sin depender del centro.

Uso:
    .\\.venv\\Scripts\\python.exe scripts\\seed_demo.py

Emails demo (password aceptada por scripts/mock_auth_server.py: 12345):
    alumno.demo@tajamar365.com
    conductor.demo@tajamar365.com
    pasajero.demo@tajamar365.com
    otro.demo@tajamar365.com
    multi.demo@tajamar365.com   (dos cursos -> requiere selección)
"""

import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db.models import (  # noqa: E402
    Alumno,
    AsistenteConferencia,
    Curso,
    CursoUsuarioTajamar,
    EstadoEvento,
    EstadoGrupo,
    EstadoMiembro,
    EstadoTrayecto,
    EtiquetaGrupo,
    Evento,
    GrupoHackathon,
    MiembroGrupoHackathon,
    Rol,
    Trayecto,
    TrayectoDiaRecurrencia,
    TipoEvento,
    Ubicacion,
    ahora_bd,
)
from app.db.seed import crear_tablas, seed_catalogos, sincronizar_etiquetas_cursos  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402

ROLES = ["ALUMNO", "PROFESOR", "ADMINISTRACION"]
CURSOS = [
    ("1DAM", "1º DAM", "2025-2026"),
    ("2DAM", "2º DAM", "2025-2026"),
    ("1ASIR", "1º ASIR", "2025-2026"),
    ("2ASIR", "2º ASIR", "2025-2026"),
]
ALUMNOS = [
    ("Ana", "Demo", "alumno.demo@tajamar365.com", ["1DAM"]),
    ("Carlos", "Conductor", "conductor.demo@tajamar365.com", ["2DAM"]),
    ("Paula", "Pasajera", "pasajero.demo@tajamar365.com", ["2DAM"]),
    ("Óscar", "Otro", "otro.demo@tajamar365.com", ["1ASIR"]),
    ("Marta", "Multi", "multi.demo@tajamar365.com", ["1DAM", "2DAM"]),
]


def _get_or_create_rol(db, nombre: str) -> Rol:
    rol = db.scalar(select(Rol).where(Rol.nombre_rol == nombre))
    if rol is None:
        rol = Rol(nombre_rol=nombre)
        db.add(rol)
        db.flush()
    return rol


def _get_or_create_curso(db, codigo: str, nombre: str, anio: str) -> Curso:
    curso = db.scalar(
        select(Curso).where(Curso.codigo_curso == codigo, Curso.anio_academico == anio)
    )
    if curso is None:
        curso = Curso(codigo_curso=codigo, nombre_curso=nombre, anio_academico=anio)
        db.add(curso)
        db.flush()
    return curso


def _get_or_create_alumno(db, nombre: str, apellidos: str, email: str) -> Alumno:
    alumno = db.scalar(select(Alumno).where(Alumno.email_institucional == email))
    if alumno is None:
        alumno = Alumno(
            nombre=nombre,
            apellidos=apellidos,
            email_institucional=email,
            activo=True,
            fecha_alta=ahora_bd(),
        )
        db.add(alumno)
        db.flush()
    return alumno


def _get_or_create_asignacion(
    db, alumno: Alumno, curso: Curso, rol: Rol
) -> CursoUsuarioTajamar:
    asignacion = db.scalar(
        select(CursoUsuarioTajamar).where(
            CursoUsuarioTajamar.id_alumno == alumno.id_alumno,
            CursoUsuarioTajamar.id_curso == curso.id_curso,
        )
    )
    if asignacion is None:
        asignacion = CursoUsuarioTajamar(
            id_alumno=alumno.id_alumno,
            id_curso=curso.id_curso,
            id_rol=rol.id_rol,
            activo=True,
        )
        db.add(asignacion)
        db.flush()
    return asignacion


def main() -> None:
    crear_tablas()
    with SessionLocal() as db:
        seed_catalogos(db)

        roles = {nombre: _get_or_create_rol(db, nombre) for nombre in ROLES}
        cursos = {
            codigo: _get_or_create_curso(db, codigo, nombre, anio)
            for codigo, nombre, anio in CURSOS
        }

        asignaciones: dict[str, CursoUsuarioTajamar] = {}
        for nombre, apellidos, email, codigos in ALUMNOS:
            alumno = _get_or_create_alumno(db, nombre, apellidos, email)
            for indice, codigo in enumerate(codigos):
                asignacion = _get_or_create_asignacion(
                    db, alumno, cursos[codigo], roles["ALUMNO"]
                )
                if indice == 0:
                    asignaciones[email] = asignacion
        db.commit()

        demo = asignaciones["alumno.demo@tajamar365.com"]
        conductor = asignaciones["conductor.demo@tajamar365.com"]
        pasajero = asignaciones["pasajero.demo@tajamar365.com"]
        otro = asignaciones["otro.demo@tajamar365.com"]

        sincronizar_etiquetas_cursos(db)
        db.flush()
        etiqueta_general = db.scalar(
            select(EtiquetaGrupo).where(EtiquetaGrupo.nombre_etiqueta == "General")
        )
        etiqueta_2dam = db.scalar(
            select(EtiquetaGrupo).where(EtiquetaGrupo.id_curso == cursos["2DAM"].id_curso)
        )

        # Conferencia de ejemplo
        conferencia = db.scalar(
            select(Evento).where(Evento.titulo == "Charla de ciberseguridad")
        )
        if conferencia is None:
            inicio = datetime.combine(date.today() + timedelta(days=2), time(10, 0))
            conferencia = Evento(
                titulo="Charla de ciberseguridad",
                descripcion="Sesión práctica sobre seguridad ofensiva y defensiva.",
                tipo_evento=TipoEvento.CONFERENCIA,
                id_etiqueta=etiqueta_general.id_etiqueta,
                fecha_inicio=inicio,
                fecha_fin=inicio + timedelta(hours=2),
                ubicacion="Salón de actos Tajamar",
                estado=EstadoEvento.ACTIVO,
                creado_por_id_curso_tajamar=demo.id_cursos_tajamar,
                fecha_creacion=ahora_bd(),
            )
            db.add(conferencia)
            db.flush()
            db.add(
                AsistenteConferencia(
                    id_evento=conferencia.id_evento,
                    id_curso_tajamar=pasajero.id_cursos_tajamar,
                    fecha_inscripcion=ahora_bd(),
                )
            )

        # Hackathon de ejemplo
        hackathon = db.scalar(
            select(Evento).where(Evento.titulo == "Hackathon CampusFlow")
        )
        if hackathon is None:
            inicio = datetime.combine(date.today() + timedelta(days=7), time(9, 0))
            hackathon = Evento(
                titulo="Hackathon CampusFlow",
                descripcion="48 horas para construir la mejor solución de movilidad.",
                tipo_evento=TipoEvento.HACKATHON,
                id_etiqueta=etiqueta_2dam.id_etiqueta,
                fecha_inicio=inicio,
                fecha_fin=inicio + timedelta(days=2),
                ubicacion="Aula 2.4 Tajamar",
                estado=EstadoEvento.ACTIVO,
                creado_por_id_curso_tajamar=demo.id_cursos_tajamar,
                fecha_creacion=ahora_bd(),
            )
            db.add(hackathon)
            db.flush()

            grupo = GrupoHackathon(
                id_evento=hackathon.id_evento,
                nombre_grupo="Los Innovadores",
                creador_id_curso_tajamar=conductor.id_cursos_tajamar,
                max_miembros=4,
                estado=EstadoGrupo.ACTIVO,
                fecha_creacion=ahora_bd(),
            )
            db.add(grupo)
            db.flush()
            for miembro in (conductor, pasajero):
                db.add(
                    MiembroGrupoHackathon(
                        id_grupo=grupo.id_grupo,
                        id_curso_tajamar=miembro.id_cursos_tajamar,
                        estado_miembro=EstadoMiembro.ACTIVO,
                        fecha_union=ahora_bd(),
                    )
                )

        # Trayecto recurrente de ejemplo
        trayecto = db.scalar(
            select(Trayecto).where(Trayecto.conductor_id_curso_tajamar == conductor.id_cursos_tajamar)
        )
        if trayecto is None:
            origen = db.scalar(
                select(Ubicacion).where(Ubicacion.place_id_externo == "tajamar-sede")
            )
            destino = db.scalar(select(Ubicacion).where(Ubicacion.place_id_externo == "sol"))
            if origen is None:
                origen = Ubicacion(
                    direccion_texto="Calle Pío Felipe, 12, 28038 Madrid",
                    latitud=Decimal("40.398330"),
                    longitud=Decimal("-3.648560"),
                    place_id_externo="tajamar-sede",
                    es_frecuente=True,
                )
                db.add(origen)
                db.flush()
            if destino is None:
                destino = Ubicacion(
                    direccion_texto="Puerta del Sol, 28013 Madrid",
                    latitud=Decimal("40.416800"),
                    longitud=Decimal("-3.703800"),
                    place_id_externo="sol",
                    es_frecuente=True,
                )
                db.add(destino)
                db.flush()

            salida = datetime.combine(date.today() + timedelta(days=1), time(8, 0))
            trayecto = Trayecto(
                conductor_id_curso_tajamar=conductor.id_cursos_tajamar,
                tipo_trayecto="RECURRENTE",
                modalidad="SOLO_IDA",
                id_ubicacion_origen=origen.id_ubicacion,
                id_ubicacion_destino=destino.id_ubicacion,
                fecha_hora_salida=salida,
                plazas_totales=3,
                divide_gastos=True,
                descripcion_reglas="Salida puntual desde la puerta principal. Sin maletas grandes.",
                estado_administrativo=EstadoTrayecto.ACTIVO,
                fecha_creacion=ahora_bd(),
            )
            db.add(trayecto)
            db.flush()
            for dia in range(1, 6):
                db.add(
                    TrayectoDiaRecurrencia(
                        id_trayecto=trayecto.id_trayecto, dia_semana=dia
                    )
                )

        db.commit()

    print("Datos demo cargados correctamente.")
    print("Usuarios demo (password 12345 con scripts/mock_auth_server.py):")
    for _, _, email, _ in ALUMNOS:
        print(f"  - {email}")


if __name__ == "__main__":
    main()
