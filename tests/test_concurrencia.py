"""Pruebas de concurrencia: última plaza de trayecto y último hueco de grupo."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select

from app.core.exceptions import ConflictError
from app.core.security import decodificar_token
from app.db.models import EstadoMiembro, EstadoParticipacion, MiembroGrupoHackathon, PasajeroTrayecto
from app.db.session import SessionLocal
from app.services import eventos_service, trayectos_service
from tests.conftest import registrar_usuario


def _sesion_de(user: dict):
    token = user["headers"]["Authorization"].split(" ", 1)[1]
    return decodificar_token(token)


def _payload_trayecto(plazas: int):
    return {
        "tipo_trayecto": "RECURRENTE",
        "modalidad": "SOLO_IDA",
        "origen": {
            "direccion_texto": "Calle Pío Felipe, 12, 28038 Madrid",
            "latitud": "40.398330",
            "longitud": "-3.648560",
            "place_id_externo": "tajamar-sede",
        },
        "destino": {
            "direccion_texto": "Puerta del Sol, 28013 Madrid",
            "latitud": "40.416800",
            "longitud": "-3.703800",
            "place_id_externo": "sol",
        },
        "fecha_hora_salida": "2026-12-20T08:00:00",
        "dias_recurrencia": [1, 2, 3, 4, 5],
        "plazas_totales": plazas,
        "divide_gastos": True,
    }


def test_solo_un_pasajero_ocupa_la_ultima_plaza(client, usuario):
    conductor = usuario("conductor@tajamar365.com")
    aspirantes = [usuario(f"aspirante{i}@tajamar365.com") for i in range(5)]

    trayecto = client.post(
        "/api/v1/trayectos", json=_payload_trayecto(1), headers=conductor["headers"]
    )
    assert trayecto.status_code == 201, trayecto.text
    id_trayecto = trayecto.json()["id_trayecto"]

    barrera = Barrier(len(aspirantes))

    def intentar(aspirante: dict):
        sesion = _sesion_de(aspirante)
        barrera.wait(timeout=10)
        try:
            with SessionLocal() as db:
                resultado = trayectos_service.unirse_trayecto(db, sesion, id_trayecto)
                return ("ok", resultado.id_trayecto)
        except ConflictError as exc:
            return ("conflicto", exc.detail)
        except Exception as exc:  # pragma: no cover - diagnóstico
            return ("error", repr(exc))

    with ThreadPoolExecutor(max_workers=len(aspirantes)) as pool:
        resultados = list(pool.map(intentar, aspirantes))

    assert [r[0] for r in resultados].count("ok") == 1, resultados
    assert [r[0] for r in resultados].count("conflicto") == len(aspirantes) - 1, resultados

    with SessionLocal() as db:
        unidos = db.scalar(
            select(func.count(PasajeroTrayecto.id_pasajero)).where(
                PasajeroTrayecto.id_trayecto == id_trayecto,
                PasajeroTrayecto.estado_participacion == EstadoParticipacion.UNIDO,
            )
        )
        assert unidos == 1

    detalle = client.get(
        f"/api/v1/trayectos/{id_trayecto}", headers=conductor["headers"]
    ).json()
    assert detalle["plazas_disponibles"] == 0
    assert len(detalle["pasajeros_unidos"]) == 1


def test_solo_tres_alumnos_ocupan_las_plazas_libres_de_un_grupo(client, usuario):
    organizador = usuario("organizador@tajamar365.com")
    creadora = usuario("creadora@tajamar365.com")
    aspirantes = [usuario(f"grupo{i}@tajamar365.com") for i in range(5)]

    evento = client.post(
        "/api/v1/eventos",
        json={
            "titulo": "Hackathon concurrencia",
            "descripcion": "Prueba de plazas",
            "tipo_evento": "HACKATHON",
            "id_etiqueta": 1,
            "fecha_inicio": "2026-12-20T09:00:00",
            "fecha_fin": "2026-12-21T18:00:00",
            "ubicacion": "Tajamar",
        },
        headers=organizador["headers"],
    )
    assert evento.status_code == 201
    id_evento = evento.json()["id_evento"]

    grupo = client.post(
        f"/api/v1/eventos/{id_evento}/grupos",
        json={"nombre_grupo": "Última plaza"},
        headers=creadora["headers"],
    )
    assert grupo.status_code == 201
    id_grupo = grupo.json()["id_grupo"]

    barrera = Barrier(len(aspirantes))

    def intentar(aspirante: dict):
        sesion = _sesion_de(aspirante)
        barrera.wait(timeout=10)
        try:
            with SessionLocal() as db:
                resultado = eventos_service.unirse_grupo(db, sesion, id_grupo)
                return ("ok", resultado.id_grupo)
        except ConflictError as exc:
            return ("conflicto", exc.detail)
        except Exception as exc:  # pragma: no cover - diagnóstico
            return ("error", repr(exc))

    with ThreadPoolExecutor(max_workers=len(aspirantes)) as pool:
        resultados = list(pool.map(intentar, aspirantes))

    assert [r[0] for r in resultados].count("ok") == 3, resultados
    assert [r[0] for r in resultados].count("conflicto") == 2, resultados

    with SessionLocal() as db:
        activos = db.scalar(
            select(func.count(MiembroGrupoHackathon.id_miembro)).where(
                MiembroGrupoHackathon.id_grupo == id_grupo,
                MiembroGrupoHackathon.estado_miembro == EstadoMiembro.ACTIVO,
            )
        )
        assert activos == 4

    vista = client.get(
        f"/api/v1/eventos/{id_evento}", headers=creadora["headers"]
    ).json()
    datos_grupo = vista["grupos"][0]
    assert datos_grupo["plazas_ocupadas"] == 4
    assert datos_grupo["grupo_completo"] is True
    assert len(datos_grupo["miembros"]) == 4


def test_un_alumno_no_entra_en_dos_grupos_del_mismo_evento_en_paralelo(client, usuario):
    organizador = usuario("organizador@tajamar365.com")
    creador_a = usuario("creadora@tajamar365.com")
    creador_b = usuario("creadorb@tajamar365.com")
    rapido = usuario("rapido@tajamar365.com")

    evento = client.post(
        "/api/v1/eventos",
        json={
            "titulo": "Hackathon dos grupos",
            "tipo_evento": "HACKATHON",
            "id_etiqueta": 1,
            "fecha_inicio": "2026-12-20T09:00:00",
            "fecha_fin": "2026-12-21T18:00:00",
        },
        headers=organizador["headers"],
    ).json()
    id_evento = evento["id_evento"]
    grupo_a = client.post(
        f"/api/v1/eventos/{id_evento}/grupos",
        json={"nombre_grupo": "A"},
        headers=creador_a["headers"],
    ).json()["id_grupo"]
    grupo_b = client.post(
        f"/api/v1/eventos/{id_evento}/grupos",
        json={"nombre_grupo": "B"},
        headers=creador_b["headers"],
    ).json()["id_grupo"]

    sesion = _sesion_de(rapido)
    barrera = Barrier(2)

    def intentar(id_grupo: int):
        mi_sesion = sesion.model_copy()
        barrera.wait(timeout=10)
        try:
            with SessionLocal() as db:
                eventos_service.unirse_grupo(db, mi_sesion, id_grupo)
                return ("ok", id_grupo)
        except ConflictError as exc:
            return ("conflicto", exc.detail)
        except Exception as exc:  # pragma: no cover - diagnóstico
            return ("error", repr(exc))

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = list(pool.map(intentar, [grupo_a, grupo_b]))

    assert [r[0] for r in resultados].count("ok") == 1, resultados
    assert [r[0] for r in resultados].count("conflicto") == 1, resultados
