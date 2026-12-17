"""Pruebas de trayectos compartidos, privacidad, plazas y cancelación en cascada."""

from sqlalchemy import select

from app.db.models import EstadoParticipacion, PasajeroTrayecto, Ubicacion

TAJAMAR = {
    "direccion_texto": "Calle Pío Felipe, 12, 28038 Madrid",
    "latitud": "40.398330",
    "longitud": "-3.648560",
    "place_id_externo": "tajamar-sede",
}
SOL = {
    "direccion_texto": "Puerta del Sol, 28013 Madrid",
    "latitud": "40.416800",
    "longitud": "-3.703800",
    "place_id_externo": "sol",
}
ATOCHA = {
    "direccion_texto": "Glorieta de Carlos V (Atocha), 28012 Madrid",
    "latitud": "40.406700",
    "longitud": "-3.689200",
    "place_id_externo": "atocha",
}
NUEVA_UBICACION = {
    "direccion_texto": "Calle de Alcalá, 100, 28009 Madrid",
    "latitud": "40.423500",
    "longitud": "-3.688000",
    "place_id_externo": None,
}


def _payload(**overrides):
    payload = {
        "tipo_trayecto": "RECURRENTE",
        "modalidad": "SOLO_IDA",
        "origen": TAJAMAR,
        "destino": SOL,
        "fecha_hora_salida": "08:00",
        "dias_recurrencia": [1, 3, 5],
        "plazas_totales": 2,
        "divide_gastos": True,
        "descripcion_reglas": "Puntualidad y sin maletas grandes",
    }
    payload.update(overrides)
    return payload


def _crear(client, headers, **overrides):
    return client.post("/api/v1/trayectos", json=_payload(**overrides), headers=headers)


def test_reutilizar_ubicacion_no_modifica_trayectos_anteriores(client, usuario):
    primero = usuario("primero@tajamar365.com")
    segundo = usuario("segundo@tajamar365.com")
    original = _crear(client, primero["headers"], origen=NUEVA_UBICACION).json()
    cambio = {**NUEVA_UBICACION, "direccion_texto": "Otro nombre"}
    assert _crear(client, segundo["headers"], origen=cambio).status_code == 201
    actual = client.get(f"/api/v1/trayectos/{original['id_trayecto']}", headers=primero["headers"])
    assert actual.json()["origen"] == original["origen"]


def test_validaciones_creacion_y_trayecto_recurrente(client, usuario):
    conductor = usuario("conductor@tajamar365.com")

    assert client.get("/api/v1/trayectos").status_code == 401

    invalidos = [
        _payload(tipo_trayecto="EVENTO", id_evento=None),  # falta id_evento
        _payload(tipo_trayecto="OTROS", id_evento=1, dias_recurrencia=[]),
        _payload(dias_recurrencia=[0, 1]),
        _payload(dias_recurrencia=[1, 8]),
        _payload(dias_recurrencia=[1, 1]),
        _payload(modalidad="IDA_Y_VUELTA", fecha_hora_regreso=None),
        _payload(modalidad="SOLO_IDA", fecha_hora_regreso="18:00"),
        _payload(
            modalidad="IDA_Y_VUELTA",
            fecha_hora_salida="2099-12-20T08:00:00+01:00",
            fecha_hora_regreso="2099-12-20T18:00:00",
        ),
        _payload(
            modalidad="IDA_Y_VUELTA",
            fecha_hora_salida="2099-12-20T08:00:00",
            fecha_hora_regreso="2099-12-20T07:00:00",
        ),
        _payload(tipo_trayecto="EVENTO", id_evento=99999, dias_recurrencia=[]),
    ]
    for payload in invalidos:
        respuesta = client.post("/api/v1/trayectos", json=payload, headers=conductor["headers"])
        assert respuesta.status_code == 400, (payload, respuesta.text)

    # Plazas fuera de rango -> validación de esquema
    assert _crear(client, conductor["headers"], plazas_totales=0).status_code == 422
    assert _crear(client, conductor["headers"], plazas_totales=9).status_code == 422

    frecuentes = client.get(
        "/api/v1/ubicaciones/frecuentes", headers=conductor["headers"]
    ).json()
    id_tajamar = next(u["id_ubicacion"] for u in frecuentes if u["place_id_externo"] == "tajamar-sede")

    respuesta = _crear(client, conductor["headers"])
    assert respuesta.status_code == 201, respuesta.text
    datos = respuesta.json()
    assert datos["es_conductor"] is True
    assert datos["usuario_unido"] is False
    assert datos["pasajeros_unidos"] == []
    assert datos["plazas_totales"] == 2
    assert datos["plazas_disponibles"] == 2
    assert datos["dias_recurrencia"] == [1, 3, 5]
    assert datos["origen"]["id_ubicacion"] == id_tajamar
    assert datos["divide_gastos"] is True
    assert datos["estado_administrativo"] == "ACTIVO"
    assert datos["titulo_evento"] is None


def test_listado_publico_privacidad_y_filtros(client, usuario, db_session):
    conductor = usuario("conductor@tajamar365.com")
    luis = usuario("luis@tajamar365.com")
    externo = usuario("externo@tajamar365.com")

    primero = _crear(client, conductor["headers"]).json()
    # Mismas coordenadas sin PlaceId: debe reutilizar la ubicación existente
    segundo = _crear(
        client,
        luis["headers"],
        origen={**TAJAMAR, "direccion_texto": "Tajamar (puerta principal)", "place_id_externo": None},
        destino={**SOL, "direccion_texto": "Sol (km 0)", "place_id_externo": None},
        fecha_hora_salida="09:00",
        dias_recurrencia=[2, 4],
        plazas_totales=3,
        divide_gastos=False,
        descripcion_reglas="Ruta tranquila",
    ).json()
    assert segundo["origen"]["id_ubicacion"] == primero["origen"]["id_ubicacion"]
    assert segundo["destino"]["id_ubicacion"] == primero["destino"]["id_ubicacion"]

    # Una ubicación nueva sí se inserta
    tercero = _crear(
        client,
        luis["headers"],
        origen=NUEVA_UBICACION,
        destino=ATOCHA,
        fecha_hora_salida="09:00",
    ).json()
    assert tercero["origen"]["id_ubicacion"] not in (
        primero["origen"]["id_ubicacion"],
        primero["destino"]["id_ubicacion"],
    )

    listado = client.get("/api/v1/trayectos", headers=externo["headers"])
    assert listado.status_code == 200
    elementos = listado.json()
    assert len(elementos) == 3
    for elemento in elementos:
        assert "pasajeros_unidos" not in elemento
        assert "es_conductor" not in elemento
        assert "usuario_unido" not in elemento

    primero_publico = next(e for e in elementos if e["id_trayecto"] == primero["id_trayecto"])
    assert primero_publico["plazas_disponibles"] == 2
    assert primero_publico["conductor"]["id_cursos_tajamar"] == conductor["id_cursos_tajamar"]
    assert primero_publico["conductor"]["nombre"] == "Ana"

    # Detalle: externo -> público; conductor -> detalle de miembro
    detalle_externo = client.get(
        f"/api/v1/trayectos/{primero['id_trayecto']}", headers=externo["headers"]
    )
    assert detalle_externo.status_code == 200
    assert "pasajeros_unidos" not in detalle_externo.json()

    detalle_conductor = client.get(
        f"/api/v1/trayectos/{primero['id_trayecto']}", headers=conductor["headers"]
    ).json()
    assert detalle_conductor["es_conductor"] is True
    assert detalle_conductor["usuario_unido"] is False
    assert detalle_conductor["pasajeros_unidos"] == []

    def listar(**params):
        r = client.get("/api/v1/trayectos", params=params, headers=externo["headers"])
        assert r.status_code == 200, r.text
        return {e["id_trayecto"] for e in r.json()}

    assert listar(origen="Pío Felipe") == {primero["id_trayecto"], segundo["id_trayecto"]}
    assert listar(destino="Sol") == {primero["id_trayecto"], segundo["id_trayecto"]}
    assert listar(q="Ruta tranquila") == {segundo["id_trayecto"]}
    assert listar(tipo_trayecto="RECURRENTE") == {
        primero["id_trayecto"],
        segundo["id_trayecto"],
        tercero["id_trayecto"],
    }
    assert listar(tipoTrayecto="RECURRENTE") == listar(tipo_trayecto="RECURRENTE")
    assert listar(divide_gastos="true") == {
        primero["id_trayecto"],
        tercero["id_trayecto"],
    }
    # Lunes: solo se filtra por los días habituales de cada rutina.
    assert listar(fecha="2026-12-21") == {primero["id_trayecto"], tercero["id_trayecto"]}
    assert listar(fecha_desde="2026-12-21", fecha_hasta="2026-12-22") == {
        primero["id_trayecto"],
        segundo["id_trayecto"],
        tercero["id_trayecto"],
    }

    assert client.get("/api/v1/trayectos/99999", headers=externo["headers"]).status_code == 404

    # No se han duplicado ubicaciones: 5 frecuentes + 1 nueva
    total_ubicaciones = len(db_session.scalars(select(Ubicacion)).all())
    assert total_ubicaciones == 6


def test_trayecto_asociado_a_evento(client, usuario):
    organizador = usuario("organizador@tajamar365.com")
    conductor = usuario("conductor@tajamar365.com")
    externo = usuario("externo@tajamar365.com")

    evento = client.post(
        "/api/v1/eventos",
        json={
            "titulo": "Hackathon Atajar",
            "descripcion": "Evento de prueba",
            "tipo_evento": "HACKATHON",
            "id_etiqueta": 2,
            "fecha_inicio": "2099-12-21T09:00:00",
            "fecha_fin": "2099-12-22T18:00:00",
            "ubicacion": "Tajamar",
        },
        headers=organizador["headers"],
    ).json()

    sin_regreso = _crear(
        client,
        conductor["headers"],
        tipo_trayecto="EVENTO",
        id_evento=evento["id_evento"],
        modalidad="IDA_Y_VUELTA",
        dias_recurrencia=[],
    )
    assert sin_regreso.status_code == 400

    respuesta = _crear(
        client,
        conductor["headers"],
        tipo_trayecto="EVENTO",
        id_evento=evento["id_evento"],
        modalidad="IDA_Y_VUELTA",
        fecha_hora_salida="2099-12-21T18:30:00",
        fecha_hora_regreso="2099-12-21T23:00:00",
        dias_recurrencia=[],
        plazas_totales=4,
    )
    assert respuesta.status_code == 201, respuesta.text
    datos = respuesta.json()
    assert datos["tipo_trayecto"] == "EVENTO"
    assert datos["id_evento"] == evento["id_evento"]
    assert datos["titulo_evento"] == "Hackathon Atajar"
    assert datos["fecha_hora_regreso"] == "2099-12-21T23:00:00"
    assert datos["dias_recurrencia"] == []

    filtrados = client.get(
        "/api/v1/trayectos",
        params={"tipo_trayecto": "EVENTO", "id_evento": evento["id_evento"]},
        headers=externo["headers"],
    ).json()
    assert [t["id_trayecto"] for t in filtrados] == [datos["id_trayecto"]]
    assert filtrados[0]["titulo_evento"] == "Hackathon Atajar"

    otro_evento = client.get(
        "/api/v1/trayectos", params={"id_evento": 99999}, headers=externo["headers"]
    ).json()
    assert otro_evento == []

    rutina = _crear(client, conductor["headers"], fecha_hora_salida="08:30", dias_recurrencia=[]).json()
    assert rutina["fecha_hora_salida"] == "08:30:00"
    otro = _crear(client, conductor["headers"], tipo_trayecto="OTROS",
                  fecha_hora_salida="2099-12-25T10:00", dias_recurrencia=[]).json()
    assert otro["id_evento"] is None
    for viaje in (rutina, datos, otro):
        url = f"/api/v1/trayectos/{viaje['id_trayecto']}/unirse"
        assert client.post(url, headers=externo["headers"]).status_code == 201
        assert client.post(url, headers=externo["headers"]).status_code == 409

    url_evento = f"/api/v1/eventos/{evento['id_evento']}"
    assert client.delete(url_evento, headers=organizador["headers"]).status_code == 409
    cancelar = f"/api/v1/trayectos/{datos['id_trayecto']}/cancelar"
    assert client.patch(cancelar, headers=conductor["headers"]).is_success
    assert client.delete(url_evento, headers=organizador["headers"]).status_code == 204


def test_limite_dia_de_inicio(client, usuario):
    from datetime import date, timedelta
    from tests.test_eventos import _crear_evento

    headers = usuario("hoy@tajamar365.com")["headers"]
    for dia, estado in [(date.today() - timedelta(days=1), 400), (date.today(), 201)]:
        inicio = f"{dia}T00:00"
        assert _crear_evento(client, headers, fecha_inicio=inicio, fecha_fin=f"{dia}T12:00").status_code == estado
        assert _crear(client, headers, tipo_trayecto="OTROS", fecha_hora_salida=inicio,
                      dias_recurrencia=[]).status_code == estado


def test_unirse_salir_plazas_y_cancelacion_cascada(client, usuario, db_session):
    conductor = usuario("conductor@tajamar365.com", nombre="Carlos", apellidos="Conductor")
    p1 = usuario("p1@tajamar365.com", nombre="Paula", apellidos="Uno")
    p2 = usuario("p2@tajamar365.com", nombre="Pablo", apellidos="Dos")
    p3 = usuario("p3@tajamar365.com", nombre="Pilar", apellidos="Tres")
    externo = usuario("externo@tajamar365.com")

    t1 = _crear(client, conductor["headers"], plazas_totales=2).json()
    t2 = _crear(
        client,
        conductor["headers"],
        fecha_hora_salida="08:00",
        plazas_totales=2,
    ).json()
    id1, id2 = t1["id_trayecto"], t2["id_trayecto"]

    # El conductor no puede unirse a su propio trayecto
    assert (
        client.post(f"/api/v1/trayectos/{id1}/unirse", headers=conductor["headers"]).status_code
        == 400
    )

    union_p1 = client.post(f"/api/v1/trayectos/{id1}/unirse", headers=p1["headers"])
    assert union_p1.status_code == 201, union_p1.text
    cuerpo_p1 = union_p1.json()
    assert cuerpo_p1["es_conductor"] is False
    assert cuerpo_p1["usuario_unido"] is True
    assert cuerpo_p1["plazas_disponibles"] == 1
    assert [p["id_cursos_tajamar"] for p in cuerpo_p1["pasajeros_unidos"]] == [
        p1["id_cursos_tajamar"]
    ]

    # El pasajero UNIDO ve el detalle de miembro; el externo no
    detalle_p1 = client.get(f"/api/v1/trayectos/{id1}", headers=p1["headers"]).json()
    assert detalle_p1["usuario_unido"] is True
    assert len(detalle_p1["pasajeros_unidos"]) == 1
    detalle_externo = client.get(f"/api/v1/trayectos/{id1}", headers=externo["headers"]).json()
    assert "pasajeros_unidos" not in detalle_externo
    assert detalle_externo["plazas_disponibles"] == 1

    listado = client.get("/api/v1/trayectos", headers=externo["headers"]).json()
    publico = next(t for t in listado if t["id_trayecto"] == id1)
    assert publico["plazas_disponibles"] == 1
    assert "pasajeros_unidos" not in publico

    # No puede unirse dos veces al mismo ni estar en dos trayectos activos
    assert (
        client.post(f"/api/v1/trayectos/{id1}/unirse", headers=p1["headers"]).status_code == 409
    )
    assert (
        client.post(f"/api/v1/trayectos/{id2}/unirse", headers=p1["headers"]).status_code == 409
    )

    # Segunda plaza
    union_p2 = client.post(f"/api/v1/trayectos/{id1}/unirse", headers=p2["headers"])
    assert union_p2.status_code == 201
    assert union_p2.json()["plazas_disponibles"] == 0
    assert len(union_p2.json()["pasajeros_unidos"]) == 2

    # Sin plazas: desaparece del tablón público y el tercero recibe 409
    visibles = {t["id_trayecto"] for t in client.get("/api/v1/trayectos", headers=externo["headers"]).json()}
    assert id1 not in visibles
    assert id2 in visibles
    assert (
        client.post(f"/api/v1/trayectos/{id1}/unirse", headers=p3["headers"]).status_code == 409
    )

    # P1 sale: se libera la plaza y el trayecto vuelve al tablón
    salida = client.post(f"/api/v1/trayectos/{id1}/salir", headers=p1["headers"])
    assert salida.status_code == 200, salida.text
    assert salida.json()["plazas_disponibles"] == 1
    assert "pasajeros_unidos" not in salida.json()
    visibles = {t["id_trayecto"] for t in client.get("/api/v1/trayectos", headers=externo["headers"]).json()}
    assert id1 in visibles

    # P1 queda libre para unirse a otro trayecto
    assert (
        client.post(f"/api/v1/trayectos/{id2}/unirse", headers=p1["headers"]).status_code == 201
    )
    assert (
        client.post(f"/api/v1/trayectos/{id1}/salir", headers=p1["headers"]).status_code == 400
    )

    # "Mis trayectos" incluye detalle privado
    mis_p1 = client.get("/api/v1/trayectos/mis-trayectos", headers=p1["headers"])
    assert mis_p1.status_code == 200
    assert [t["id_trayecto"] for t in mis_p1.json()] == [id2]
    assert mis_p1.json()[0]["usuario_unido"] is True
    assert len(mis_p1.json()[0]["pasajeros_unidos"]) == 1

    # Solo el conductor puede cancelar
    assert (
        client.patch(f"/api/v1/trayectos/{id1}/cancelar", headers=p2["headers"]).status_code == 403
    )
    cancelado = client.patch(f"/api/v1/trayectos/{id1}/cancelar", headers=conductor["headers"])
    assert cancelado.status_code == 200, cancelado.text
    cuerpo_cancelado = cancelado.json()
    assert cuerpo_cancelado["estado_administrativo"] == "CANCELADO"
    assert cuerpo_cancelado["es_conductor"] is True
    assert cuerpo_cancelado["pasajeros_unidos"] == []

    # La cancelación libera al pasajero y queda registrada en el trayecto.
    participaciones_p2 = db_session.scalars(
        select(PasajeroTrayecto).where(
            PasajeroTrayecto.id_curso_tajamar_pasajero == p2["id_cursos_tajamar"],
            PasajeroTrayecto.id_trayecto == id1,
        )
    ).all()
    assert len(participaciones_p2) == 1
    assert participaciones_p2[0].estado_participacion == EstadoParticipacion.SALIO
    assert participaciones_p2[0].fecha_salida is not None

    # El trayecto cancelado no aparece en el tablón y P2 ya no es miembro
    visibles = {t["id_trayecto"] for t in client.get("/api/v1/trayectos", headers=externo["headers"]).json()}
    assert id1 not in visibles
    detalle_p2 = client.get(f"/api/v1/trayectos/{id1}", headers=p2["headers"]).json()
    assert "pasajeros_unidos" not in detalle_p2
    assert detalle_p2["estado_administrativo"] == "CANCELADO"
    assert client.get("/api/v1/trayectos/mis-trayectos", headers=p2["headers"]).json() == []

    # P2 queda liberado y puede unirse a otro trayecto
    union_p2_t2 = client.post(f"/api/v1/trayectos/{id2}/unirse", headers=p2["headers"])
    assert union_p2_t2.status_code == 201, union_p2_t2.text
    assert union_p2_t2.json()["plazas_disponibles"] == 0

    mis_conductor = client.get(
        "/api/v1/trayectos/mis-trayectos", headers=conductor["headers"]
    ).json()
    assert {t["id_trayecto"] for t in mis_conductor} == {id1, id2}
    assert all("pasajeros_unidos" in t for t in mis_conductor)

    # Repetir cancelación, salir sin estar unido y recursos inexistentes
    assert (
        client.patch(f"/api/v1/trayectos/{id1}/cancelar", headers=conductor["headers"]).status_code
        == 409
    )
    assert (
        client.patch("/api/v1/trayectos/99999/cancelar", headers=conductor["headers"]).status_code
        == 404
    )
    assert (
        client.post("/api/v1/trayectos/99999/unirse", headers=p3["headers"]).status_code == 404
    )
    assert (
        client.post("/api/v1/trayectos/99999/salir", headers=p3["headers"]).status_code == 404
    )


def test_ubicaciones_frecuentes(client, usuario):
    user = usuario("ubicaciones@tajamar365.com")
    assert client.get("/api/v1/ubicaciones/frecuentes").status_code == 401

    respuesta = client.get("/api/v1/ubicaciones/frecuentes", headers=user["headers"])
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert len(datos) >= 5
    tajamar = datos[0]
    assert "Pío Felipe, 12" in tajamar["direccion_texto"]
    assert "28038" in tajamar["direccion_texto"]
    assert tajamar["place_id_externo"] == "tajamar-sede"
    assert float(tajamar["latitud"]) == 40.39833
    assert float(tajamar["longitud"]) == -3.64856
