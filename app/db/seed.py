"""Catálogos iniciales (etiquetas y ubicaciones frecuentes de Tajamar)."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.ddl import ejecutar_sql
from app.db.models import Base, Curso, CursoCampus, EtiquetaGrupo, Ubicacion
from app.db.session import SessionLocal, engine

ETIQUETAS_INICIALES = [
    {"nombre_etiqueta": "General"},
    {"nombre_etiqueta": "Extraescolares"},
]

# Coordenadas aproximadas (OpenStreetMap) de puntos habituales en Madrid.
UBICACIONES_FRECUENTES = [
    {
        "direccion_texto": "Calle Pío Felipe, 12, 28038 Madrid",
        "latitud": Decimal("40.398330"),
        "longitud": Decimal("-3.648560"),
        "place_id_externo": "tajamar-sede",
    },
    {
        "direccion_texto": "Glorieta de Carlos V (Atocha), 28012 Madrid",
        "latitud": Decimal("40.406700"),
        "longitud": Decimal("-3.689200"),
        "place_id_externo": "atocha",
    },
    {
        "direccion_texto": "Calle Sur (Méndez Álvaro), 28045 Madrid",
        "latitud": Decimal("40.395300"),
        "longitud": Decimal("-3.685400"),
        "place_id_externo": "mendez-alvaro",
    },
    {
        "direccion_texto": "Puerta del Sol, 28013 Madrid",
        "latitud": Decimal("40.416800"),
        "longitud": Decimal("-3.703800"),
        "place_id_externo": "sol",
    },
    {
        "direccion_texto": "Intercambiador de Moncloa, 28008 Madrid",
        "latitud": Decimal("40.435300"),
        "longitud": Decimal("-3.719500"),
        "place_id_externo": "moncloa",
    },
]


def crear_tablas() -> None:
    """Crea las tablas si no existen (útil en desarrollo; en producción usar DDL)."""
    if engine.dialect.name == "mssql":
        with engine.begin() as conn:
            ejecutar_sql(conn, "01_schema_sqlserver.sql")
    else:
        Base.metadata.create_all(bind=engine)


def sincronizar_etiquetas_cursos(db: Session) -> None:
    """Una etiqueta estable por curso, incluso cuando se repite el nombre."""
    db.flush()
    nombres = {e.nombre_etiqueta.casefold(): e for e in db.scalars(select(EtiquetaGrupo))}
    for curso in db.scalars(select(Curso).order_by(Curso.id_curso)):
        if curso.enlace is None:
            curso.enlace = CursoCampus(codigo=curso.codigo_curso)
        etiqueta = curso.enlace.etiqueta
        nombre = curso.nombre_curso[:100]
        sufijo = f" ({curso.id_curso})"
        while nombre.casefold() in nombres and nombres[nombre.casefold()] is not etiqueta:
            nombre = curso.nombre_curso[:100-len(sufijo)] + sufijo
            sufijo = "-" + sufijo
        if etiqueta is None:
            curso.enlace.etiqueta = etiqueta = EtiquetaGrupo(nombre_etiqueta=nombre)
        else:
            etiqueta.nombre_etiqueta = nombre
        nombres[nombre.casefold()] = etiqueta
    db.flush()


def seed_catalogos(db: Session) -> None:
    """Inserta etiquetas y ubicaciones frecuentes de forma idempotente."""
    existentes = set(db.scalars(select(EtiquetaGrupo.nombre_etiqueta).where(EtiquetaGrupo.id_curso.is_(None))))
    for etiqueta in ETIQUETAS_INICIALES:
        if etiqueta["nombre_etiqueta"] not in existentes:
            db.add(EtiquetaGrupo(**etiqueta))

    sincronizar_etiquetas_cursos(db)
    existentes_ubi = set(db.scalars(select(Ubicacion.place_id_externo)).all())
    for ubicacion in UBICACIONES_FRECUENTES:
        if ubicacion["place_id_externo"] not in existentes_ubi:
            db.add(Ubicacion(**ubicacion))

    db.commit()


def inicializar_bd() -> None:
    crear_tablas()
    with SessionLocal() as db:
        seed_catalogos(db)
