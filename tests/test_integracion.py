"""Pruebas de integración y de compilación SQL para SQL Server."""

from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.dialects import mssql

from app.db.models import Evento, GrupoHackathon, PasajeroTrayecto, Trayecto
from app.services.comunes import bloqueo_actualizacion


def test_frontend_distingue_rutas_de_recursos_y_api(client, tmp_path, monkeypatch):
    from app import main

    index = tmp_path / "index.html"
    index.write_text("<app-root></app-root>", encoding="utf-8")
    (tmp_path / "main.js").write_text("app()", encoding="utf-8")
    monkeypatch.setattr(main, "frontend_dir", tmp_path)
    monkeypatch.setattr(main, "frontend_index", index)
    assert client.get("/eventos/42").text == "<app-root></app-root>"
    assert client.get("/main.js").text == "app()"
    for ruta in ("/antiguo.js", "/assets/ausente", "/api", "/api/v1/ausente"):
        assert client.get(ruta).status_code == 404


def _evento_hackathon():
    return {
        "titulo": "Hackathon CampusFlow",
        "descripcion": "Evento de integración",
        "tipo_evento": "HACKATHON",
        "id_etiqueta": 2,
        "fecha_inicio": "2099-12-21T09:00:00",
        "fecha_fin": "2099-12-22T18:00:00",
        "ubicacion": "Tajamar",
    }


def _trayecto(plazas=2):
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
        "fecha_hora_salida": "08:00",
        "dias_recurrencia": [1, 3, 5],
        "plazas_totales": plazas,
        "divide_gastos": True,
    }


def test_me_incluye_trayecto_activo_y_grupos_de_hackathon(client, usuario):
    organizador = usuario("organizador@tajamar365.com")
    conductor = usuario("conductor@tajamar365.com", nombre="Carlos", apellidos="Conductor")
    ana = usuario("ana@tajamar365.com", nombre="Ana", apellidos="Alumna")

    evento = client.post(
        "/api/v1/eventos", json=_evento_hackathon(), headers=organizador["headers"]
    ).json()
    id_evento = evento["id_evento"]
    grupo = client.post(
        f"/api/v1/eventos/{id_evento}/grupos",
        json={"nombre_grupo": "Equipo Azul"},
        headers=conductor["headers"],
    ).json()
    assert (
        client.post(
            f"/api/v1/eventos/grupos/{grupo['id_grupo']}/unirse", headers=ana["headers"]
        ).status_code
        == 201
    )

    trayecto = client.post(
        "/api/v1/trayectos", json=_trayecto(), headers=conductor["headers"]
    ).json()
    id_trayecto = trayecto["id_trayecto"]
    assert (
        client.post(f"/api/v1/trayectos/{id_trayecto}/unirse", headers=ana["headers"]).status_code
        == 201
    )

    perfil_ana = client.get("/api/v1/auth/me", headers=ana["headers"]).json()
    assert perfil_ana["trayecto_activo"]["id_trayecto"] == id_trayecto
    assert perfil_ana["trayecto_activo"]["rol"] == "PASAJERO"
    assert "Pío Felipe" in perfil_ana["trayecto_activo"]["origen"]
    assert len(perfil_ana["grupos_hackathon_activos"]) == 1
    resumen_grupo = perfil_ana["grupos_hackathon_activos"][0]
    assert resumen_grupo["id_grupo"] == grupo["id_grupo"]
    assert resumen_grupo["nombre_grupo"] == "Equipo Azul"
    assert resumen_grupo["nombre_evento"] == "Hackathon CampusFlow"
    assert resumen_grupo["plazas_ocupadas"] == 2
    assert resumen_grupo["grupo_completo"] is False

    perfil_conductor = client.get("/api/v1/auth/me", headers=conductor["headers"]).json()
    assert perfil_conductor["trayecto_activo"]["rol"] == "CONDUCTOR"
    assert perfil_conductor["grupos_hackathon_activos"][0]["id_grupo"] == grupo["id_grupo"]

    # Al salir del trayecto deja de aparecer como trayecto activo
    assert (
        client.post(f"/api/v1/trayectos/{id_trayecto}/salir", headers=ana["headers"]).status_code
        == 200
    )
    perfil_ana = client.get("/api/v1/auth/me", headers=ana["headers"]).json()
    assert perfil_ana["trayecto_activo"] is None
    assert len(perfil_ana["grupos_hackathon_activos"]) == 1


class _FakeDbMssql:
    def get_bind(self):
        return SimpleNamespace(dialect=SimpleNamespace(name="mssql"))


def test_bloqueo_actualizacion_compila_con_hint_sqlserver():
    entidades = [
        (Evento, select(Evento).where(Evento.id_evento == 1)),
        (GrupoHackathon, select(GrupoHackathon).where(GrupoHackathon.id_grupo == 1)),
        (Trayecto, select(Trayecto).where(Trayecto.id_trayecto == 1)),
        (
            PasajeroTrayecto,
            select(PasajeroTrayecto).where(PasajeroTrayecto.id_trayecto == 1),
        ),
    ]
    dialecto = mssql.dialect()
    for entidad, stmt in entidades:
        bloqueado = bloqueo_actualizacion(stmt, entidad, _FakeDbMssql())
        sql = str(bloqueado.compile(dialect=dialecto))
        assert "WITH (UPDLOCK, HOLDLOCK)" in sql.upper(), sql
