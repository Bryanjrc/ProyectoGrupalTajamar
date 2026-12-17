"""Pruebas de calendario, conferencias y hackathons."""

from datetime import datetime, timedelta
from unittest.mock import patch


def _payload_evento(**overrides):
    payload = {
        "titulo": "Charla de Inteligencia Artificial",
        "descripcion": "Introducción práctica a la IA generativa",
        "tipo_evento": "CONFERENCIA",
        "id_etiqueta": 1,
        "fecha_inicio": "2099-03-10T10:00:00",
        "fecha_fin": "2099-03-10T12:00:00",
        "ubicacion": "Salón de actos",
    }
    payload.update(overrides)
    return payload


def _crear_evento(client, headers, **overrides):
    return client.post("/api/v1/eventos", json=_payload_evento(**overrides), headers=headers)


def test_cierre_inscripciones_al_llegar_la_hora_fin(client, usuario):
    autor = usuario("autor@tajamar365.com")["headers"]
    otro = usuario("otro@tajamar365.com")["headers"]
    charla = _crear_evento(client, autor).json()
    hack = _crear_evento(client, autor, tipo_evento="HACKATHON").json()
    inscripcion = f"/api/v1/eventos/{charla['id_evento']}/inscribirse"
    grupos = f"/api/v1/eventos/{hack['id_evento']}/grupos"
    fin = datetime.fromisoformat(charla["fecha_fin"])
    with patch("app.services.eventos_service.datetime", wraps=datetime) as reloj:
        reloj.now.return_value = fin - timedelta(seconds=1)
        assert client.post(inscripcion, headers=autor).is_success
        grupo = client.post(grupos, headers=autor, json={"nombre_grupo": "Equipo"}).json()
        unirse = f"/api/v1/eventos/grupos/{grupo['id_grupo']}/unirse"
        for instante in (fin, fin + timedelta(seconds=1)):
            reloj.now.return_value = instante
            for url, datos in [(inscripcion, None), (grupos, {"nombre_grupo": "Otro"}), (unirse, None)]:
                respuesta = client.post(url, headers=otro, json=datos)
                assert respuesta.status_code == 400
                assert "finalizado" in respuesta.json()["detail"]


def test_gestion_evento_propio(client, usuario):
    autor = usuario("autor@tajamar365.com")["headers"]
    otro = usuario("otro@tajamar365.com")["headers"]
    evento = _crear_evento(client, autor).json()
    url = f"/api/v1/eventos/{evento['id_evento']}"
    assert evento["puede_gestionar"]
    assert not client.get(url, headers=otro).json()["puede_gestionar"]
    cambios = _payload_evento(titulo="  Nueva charla  ", id_etiqueta=2, ubicacion="Aula 3")
    assert client.put(url, headers=otro, json=cambios).status_code == 403
    assert client.delete(url, headers=otro).status_code == 403
    for invalido in ({"tipo_evento": "HACKATHON"}, {"titulo": " "}, {"fecha_fin": cambios["fecha_inicio"]}):
        assert client.put(url, headers=autor, json=cambios | invalido).status_code == 400
    assert client.post(url + "/inscribirse", headers=otro).is_success
    editado = client.put(url, headers=autor, json=cambios).json()
    assert editado["titulo"] == "Nueva charla"
    assert editado["ubicacion"] == "Aula 3"
    assert editado["id_etiqueta"] == 2
    assert editado["total_asistentes"] == 1
    assert client.delete(url, headers=autor).status_code == 204
    assert client.get("/api/v1/eventos", headers=otro).json() == []
    assert client.get(url, headers=otro).status_code == 404
    assert client.post(url + "/inscribirse", headers=autor).status_code == 404
    assert client.put(url, headers=autor, json=cambios).status_code == 404


def test_etiquetas_comunes_al_cambiar_de_curso(client, usuario):
    alumno = usuario("multi@tajamar365.com", cursos=["IA", "CLOUD"])
    otro = usuario("otro@tajamar365.com", cursos=["ASIR"])
    primera, segunda = alumno["asignaciones"]
    url = "/api/v1/eventos/etiquetas"
    etiquetas = client.get(url, headers=segunda["headers"]).json()
    assert {e["nombre_etiqueta"] for e in etiquetas} == {
        "FullStack", "IA & Big Data", "Multi Cloud", "Ciberseguridad", "General"
    }
    assert client.get(url, headers=primera["headers"]).json() == etiquetas
    etiqueta = etiquetas[0]["id_etiqueta"]
    assert _crear_evento(client, primera["headers"], id_etiqueta=etiqueta).status_code == 201
    assert _crear_evento(client, otro["headers"], id_etiqueta=etiqueta).status_code == 201


def test_evento_general_admite_alumnos_de_otro_curso(client, usuario):
    autor = usuario("autor@tajamar365.com", cursos=["IA"])["headers"]
    otro = usuario("otro@tajamar365.com", cursos=["CLOUD"])["headers"]
    etiquetas = client.get("/api/v1/eventos/etiquetas", headers=autor).json()
    general = next(e["id_etiqueta"] for e in etiquetas if e["nombre_etiqueta"] == "General")
    evento = _crear_evento(client, autor, id_etiqueta=general).json()
    listado = client.get("/api/v1/eventos", headers=otro, params={"id_etiqueta": general}).json()
    assert listado[0]["id_evento"] == evento["id_evento"]
    alta = client.post(f"/api/v1/eventos/{evento['id_evento']}/inscribirse", headers=otro)
    assert alta.is_success and alta.json()["usuario_inscrito"]


def test_calendario_filtros_y_validaciones(client, usuario):
    organizador = usuario("organizador@tajamar365.com")
    asistente = usuario("asistente@tajamar365.com")

    assert client.get("/api/v1/eventos").status_code == 401

    etiquetas = client.get("/api/v1/eventos/etiquetas", headers=asistente["headers"])
    assert etiquetas.status_code == 200
    nombres = [e["nombre_etiqueta"] for e in etiquetas.json()]
    assert "FullStack" in nombres and "General" in nombres

    conferencia = _crear_evento(client, organizador["headers"], id_etiqueta=etiquetas.json()[0]["id_etiqueta"])
    assert conferencia.status_code == 201, conferencia.text
    hackathon = _crear_evento(
        client,
        organizador["headers"],
        titulo="Hackathon de Movilidad",
        descripcion="Construye una app de carpooling",
        tipo_evento="HACKATHON",
        id_etiqueta=2,
        fecha_inicio="2099-04-15T09:00:00",
        fecha_fin="2099-04-17T18:00:00",
    )
    assert hackathon.status_code == 201, hackathon.text

    datos = conferencia.json()
    assert datos["tipo_evento"] == "CONFERENCIA"
    assert datos["nombre_etiqueta"] == "FullStack"
    assert datos["estado"] == "PROGRAMADO"
    assert datos["total_asistentes"] == 0
    assert datos["usuario_inscrito"] is False
    assert datos["asistentes"] == []
    assert datos["grupos"] == []

    listado = client.get("/api/v1/eventos", headers=asistente["headers"])
    assert listado.status_code == 200
    assert [e["id_evento"] for e in listado.json()] == [
        datos["id_evento"],
        hackathon.json()["id_evento"],
    ]

    por_texto = client.get(
        "/api/v1/eventos", params={"q": "movilidad"}, headers=asistente["headers"]
    ).json()
    assert [e["titulo"] for e in por_texto] == ["Hackathon de Movilidad"]

    por_tipo = client.get(
        "/api/v1/eventos", params={"tipo_evento": "HACKATHON"}, headers=asistente["headers"]
    ).json()
    assert [e["titulo"] for e in por_tipo] == ["Hackathon de Movilidad"]
    por_tipo_camel = client.get(
        "/api/v1/eventos", params={"tipoEvento": "CONFERENCIA"}, headers=asistente["headers"]
    ).json()
    assert [e["titulo"] for e in por_tipo_camel] == ["Charla de Inteligencia Artificial"]

    por_etiqueta = client.get(
        "/api/v1/eventos", params={"id_etiqueta": 2}, headers=asistente["headers"]
    ).json()
    assert [e["id_etiqueta"] for e in por_etiqueta] == [2]

    por_mes = client.get(
        "/api/v1/eventos", params={"mes": "2099-03"}, headers=asistente["headers"]
    ).json()
    assert [e["titulo"] for e in por_mes] == ["Charla de Inteligencia Artificial"]

    por_rango = client.get(
        "/api/v1/eventos",
        params={"fecha_desde": "2099-04-01", "fecha_hasta": "2099-04-30"},
        headers=asistente["headers"],
    ).json()
    assert [e["titulo"] for e in por_rango] == ["Hackathon de Movilidad"]

    # Validaciones de creación
    assert (
        _crear_evento(
            client,
            organizador["headers"],
            fecha_inicio="2099-05-10T12:00:00",
            fecha_fin="2099-05-10T10:00:00",
        ).status_code
        == 400
    )
    assert _crear_evento(client, organizador["headers"], id_etiqueta=999).status_code == 400
    assert (
        client.get(
            "/api/v1/eventos", params={"mes": "2026-13"}, headers=asistente["headers"]
        ).status_code
        == 400
    )
    assert (
        client.get("/api/v1/eventos/99999", headers=asistente["headers"]).status_code == 404
    )


def test_conferencia_inscripcion_y_cancelacion(client, usuario):
    organizador = usuario("organizador@tajamar365.com")
    ana = usuario("ana@tajamar365.com", nombre="Ana", apellidos="Uno")
    luis = usuario("luis@tajamar365.com", nombre="Luis", apellidos="Dos")
    evento = _crear_evento(client, organizador["headers"]).json()
    hackathon = _crear_evento(
        client,
        organizador["headers"],
        tipo_evento="HACKATHON",
        fecha_inicio="2099-04-01T09:00:00",
        fecha_fin="2099-04-01T18:00:00",
    ).json()

    inscripcion = client.post(
        f"/api/v1/eventos/{evento['id_evento']}/inscribirse", headers=ana["headers"]
    )
    assert inscripcion.status_code == 201, inscripcion.text
    cuerpo = inscripcion.json()
    assert cuerpo["total_asistentes"] == 1
    assert cuerpo["usuario_inscrito"] is True
    assert [a["id_cursos_tajamar"] for a in cuerpo["asistentes"]] == [
        ana["id_cursos_tajamar"]
    ]

    duplicada = client.post(
        f"/api/v1/eventos/{evento['id_evento']}/inscribirse", headers=ana["headers"]
    )
    assert duplicada.status_code == 409

    # Los asistentes de una conferencia son siempre públicos
    detalle_luis = client.get(
        f"/api/v1/eventos/{evento['id_evento']}", headers=luis["headers"]
    ).json()
    assert detalle_luis["total_asistentes"] == 1
    assert detalle_luis["usuario_inscrito"] is False
    assert detalle_luis["asistentes"][0]["nombre"] == "Ana"

    assert (
        client.post(
            f"/api/v1/eventos/{evento['id_evento']}/inscribirse", headers=luis["headers"]
        ).status_code
        == 201
    )
    baja = client.delete(
        f"/api/v1/eventos/{evento['id_evento']}/inscribirse", headers=ana["headers"]
    )
    assert baja.status_code == 204
    detalle = client.get(
        f"/api/v1/eventos/{evento['id_evento']}", headers=luis["headers"]
    ).json()
    assert detalle["total_asistentes"] == 1
    assert detalle["usuario_inscrito"] is True
    assert [a["id_cursos_tajamar"] for a in detalle["asistentes"]] == [
        luis["id_cursos_tajamar"]
    ]
    assert (
        client.delete(
            f"/api/v1/eventos/{evento['id_evento']}/inscribirse", headers=ana["headers"]
        ).status_code
        == 404
    )

    # Un hackathon no permite inscripción directa
    assert (
        client.post(
            f"/api/v1/eventos/{hackathon['id_evento']}/inscribirse", headers=ana["headers"]
        ).status_code
        == 400
    )
    assert (
        client.delete(
            f"/api/v1/eventos/{hackathon['id_evento']}/inscribirse", headers=ana["headers"]
        ).status_code
        == 400
    )
    assert (
        client.post("/api/v1/eventos/99999/inscribirse", headers=ana["headers"]).status_code
        == 404
    )


def test_hackathon_privacidad_grupos_y_salida(client, usuario):
    organizador = usuario("organizador@tajamar365.com")
    ana = usuario("ana@tajamar365.com", nombre="Ana", apellidos="Uno")
    luis = usuario("luis@tajamar365.com", nombre="Luis", apellidos="Dos")
    marta = usuario("marta@tajamar365.com", nombre="Marta", apellidos="Tres")
    pedro = usuario("pedro@tajamar365.com", nombre="Pedro", apellidos="Cuatro")
    externo = usuario("externo@tajamar365.com", nombre="Elena", apellidos="Externa")

    hackathon = _crear_evento(
        client,
        organizador["headers"],
        tipo_evento="HACKATHON",
        fecha_inicio="2099-04-15T09:00:00",
        fecha_fin="2099-04-16T18:00:00",
    ).json()
    id_evento = hackathon["id_evento"]

    grupo = client.post(
        f"/api/v1/eventos/{id_evento}/grupos",
        json={"nombre_grupo": "Alpha"},
        headers=ana["headers"],
    )
    assert grupo.status_code == 201, grupo.text
    datos_grupo = grupo.json()
    id_grupo = datos_grupo["id_grupo"]
    assert datos_grupo["id_evento"] == id_evento
    assert datos_grupo["nombre_grupo"] == "Alpha"
    assert datos_grupo["creador_id_cursos_tajamar"] == ana["id_cursos_tajamar"]
    assert datos_grupo["max_miembros"] == 4
    assert datos_grupo["plazas_ocupadas"] == 1
    assert datos_grupo["grupo_completo"] is False
    assert datos_grupo["es_miembro"] is True
    assert [m["id_cursos_tajamar"] for m in datos_grupo["miembros"]] == [
        ana["id_cursos_tajamar"]
    ]

    # Un usuario no puede crear ni pertenecer a dos grupos del mismo hackathon
    assert (
        client.post(
            f"/api/v1/eventos/{id_evento}/grupos",
            json={"nombre_grupo": "Beta"},
            headers=ana["headers"],
        ).status_code
        == 409
    )

    for miembro in (luis, marta, pedro):
        union = client.post(
            f"/api/v1/eventos/grupos/{id_grupo}/unirse", headers=miembro["headers"]
        )
        assert union.status_code == 201, union.text

    completo = union.json()
    assert completo["plazas_ocupadas"] == 4
    assert completo["grupo_completo"] is True
    assert completo["es_miembro"] is True
    assert len(completo["miembros"]) == 4

    # Grupo lleno + solicitante externo -> integrantes ocultos
    vista_externa = client.get(
        f"/api/v1/eventos/{id_evento}", headers=externo["headers"]
    ).json()
    grupo_externo = vista_externa["grupos"][0]
    assert grupo_externo["grupo_completo"] is True
    assert grupo_externo["es_miembro"] is False
    assert grupo_externo["plazas_ocupadas"] == 4
    assert grupo_externo["miembros"] == []

    # Grupo lleno + miembro -> integrantes visibles
    vista_miembro = client.get(
        f"/api/v1/eventos/{id_evento}", headers=ana["headers"]
    ).json()
    assert vista_miembro["grupos"][0]["es_miembro"] is True
    assert len(vista_miembro["grupos"][0]["miembros"]) == 4

    # No cabe un quinto miembro
    assert (
        client.post(
            f"/api/v1/eventos/grupos/{id_grupo}/unirse", headers=externo["headers"]
        ).status_code
        == 409
    )

    # Pedro abandona: el grupo vuelve a mostrar integrantes públicamente
    salida = client.post(
        f"/api/v1/eventos/grupos/{id_grupo}/salir", headers=pedro["headers"]
    )
    assert salida.status_code == 200, salida.text
    tras_salida = salida.json()
    assert tras_salida["plazas_ocupadas"] == 3
    assert tras_salida["grupo_completo"] is False
    assert tras_salida["es_miembro"] is False
    assert len(tras_salida["miembros"]) == 3

    vista_externa = client.get(
        f"/api/v1/eventos/{id_evento}", headers=externo["headers"]
    ).json()
    assert len(vista_externa["grupos"][0]["miembros"]) == 3
    assert vista_externa["grupos"][0]["grupo_completo"] is False

    # Elena ocupa la plaza liberada
    union_externa = client.post(
        f"/api/v1/eventos/grupos/{id_grupo}/unirse", headers=externo["headers"]
    )
    assert union_externa.status_code == 201
    assert union_externa.json()["plazas_ocupadas"] == 4
    assert union_externa.json()["grupo_completo"] is True

    # Salir sin pertenecer y sobre grupos/eventos inválidos
    assert (
        client.post(
            f"/api/v1/eventos/grupos/{id_grupo}/salir", headers=pedro["headers"]
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/eventos/grupos/99999/unirse", headers=pedro["headers"]
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/eventos/99999/grupos",
            json={"nombre_grupo": "Fantasma"},
            headers=pedro["headers"],
        ).status_code
        == 404
    )


def test_no_pertenecer_a_dos_grupos_y_tipo_evento(client, usuario):
    organizador = usuario("organizador@tajamar365.com")
    ana = usuario("ana@tajamar365.com")
    luis = usuario("luis@tajamar365.com")
    marta = usuario("marta@tajamar365.com")

    hackathon = _crear_evento(
        client,
        organizador["headers"],
        tipo_evento="HACKATHON",
        fecha_inicio="2099-04-15T09:00:00",
        fecha_fin="2099-04-16T18:00:00",
    ).json()
    conferencia = _crear_evento(client, organizador["headers"]).json()
    id_evento = hackathon["id_evento"]

    assert (
        client.post(
            f"/api/v1/eventos/{conferencia['id_evento']}/grupos",
            json={"nombre_grupo": "No permitido"},
            headers=ana["headers"],
        ).status_code
        == 400
    )

    grupo_a = client.post(
        f"/api/v1/eventos/{id_evento}/grupos",
        json={"nombre_grupo": "A"},
        headers=ana["headers"],
    ).json()
    grupo_b = client.post(
        f"/api/v1/eventos/{id_evento}/grupos",
        json={"nombre_grupo": "B"},
        headers=luis["headers"],
    ).json()

    # Luis ya está en B: no puede unirse a A aunque A tenga plazas
    assert (
        client.post(
            f"/api/v1/eventos/grupos/{grupo_a['id_grupo']}/unirse",
            headers=luis["headers"],
        ).status_code
        == 409
    )

    # Marta entra en A, no puede unirse a B ni crear otro grupo
    assert (
        client.post(
            f"/api/v1/eventos/grupos/{grupo_a['id_grupo']}/unirse",
            headers=marta["headers"],
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/eventos/grupos/{grupo_b['id_grupo']}/unirse",
            headers=marta["headers"],
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/eventos/{id_evento}/grupos",
            json={"nombre_grupo": "C"},
            headers=marta["headers"],
        ).status_code
        == 409
    )
    # Un miembro del mismo grupo tampoco puede volver a unirse
    assert (
        client.post(
            f"/api/v1/eventos/grupos/{grupo_a['id_grupo']}/unirse",
            headers=marta["headers"],
        ).status_code
        == 409
    )

    # Al salir de A queda libre para unirse a B
    assert (
        client.post(
            f"/api/v1/eventos/grupos/{grupo_a['id_grupo']}/salir",
            headers=marta["headers"],
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/eventos/grupos/{grupo_b['id_grupo']}/unirse",
            headers=marta["headers"],
        ).status_code
        == 201
    )
