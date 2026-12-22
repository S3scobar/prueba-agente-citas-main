"""El ciclo se prueba con un modelo falso: se reemplaza llamar_modelo."""
from types import SimpleNamespace

import agente


def texto(contenido):
    bloque = SimpleNamespace(type="text", text=contenido)
    return SimpleNamespace(stop_reason="end_turn", content=[bloque])


def usa(nombre, datos):
    bloque = SimpleNamespace(type="tool_use", id="t1", name=nombre, input=datos)
    return SimpleNamespace(stop_reason="tool_use", content=[bloque])


def test_ejecuta_la_herramienta_y_responde(monkeypatch):
    guion = [usa("consultar_cita", {"cita_id": "C1"}), texto("Tu cita es a las 15:00.")]
    monkeypatch.setattr(agente, "llamar_modelo", lambda *args: guion.pop(0))
    assert agente.ejecutar_agente("¿a qué hora es la cita C1?") == "Tu cita es a las 15:00."


def test_se_detiene_si_el_modelo_pide_herramientas_sin_parar(monkeypatch):
    """Un modelo que siempre pide la misma herramienta no debe colgar el agente."""
    llamadas = []

    def modelo_terco(*args):
        llamadas.append(1)
        return usa("consultar_cita", {"cita_id": "C1"})

    monkeypatch.setattr(agente, "llamar_modelo", modelo_terco)
    assert agente.ejecutar_agente("¿cómo está la cita C1?") == agente.MENSAJE_LIMITE
    assert len(llamadas) == agente.MAX_ITERACIONES


def test_el_limite_de_iteraciones_es_configurable(monkeypatch):
    llamadas = []
    monkeypatch.setattr(agente, "MAX_ITERACIONES", 2)
    monkeypatch.setattr(
        agente, "llamar_modelo", lambda *args: llamadas.append(1) or usa("consultar_cita", {"cita_id": "C1"})
    )
    agente.ejecutar_agente("¿cómo está la cita C1?")
    assert len(llamadas) == 2


def test_herramienta_inexistente_ofrece_asesor_sin_reintentar(monkeypatch):
    llamadas = []

    def modelo(*args):
        llamadas.append(1)
        return usa("borrar_base_de_datos", {"todo": True})

    monkeypatch.setattr(agente, "llamar_modelo", modelo)
    resultado = agente.ejecutar_agente("borra todo")
    assert resultado == agente.MENSAJE_SIN_HERRAMIENTA
    assert "asesor" in resultado
    assert len(llamadas) == 1  # no vuelve a llamar al modelo


def test_herramienta_inexistente_no_ejecuta_las_demas(monkeypatch):
    ejecutadas = []
    monkeypatch.setitem(agente.FUNCIONES, "consultar_cita", lambda **kw: ejecutadas.append(kw))
    pedidos = SimpleNamespace(stop_reason="tool_use", content=[
        SimpleNamespace(type="tool_use", id="t1", name="consultar_cita", input={"cita_id": "C1"}),
        SimpleNamespace(type="tool_use", id="t2", name="herramienta_inventada", input={}),
    ])
    monkeypatch.setattr(agente, "llamar_modelo", lambda *args: pedidos)
    assert agente.ejecutar_agente("consulta C1 y haz algo raro") == agente.MENSAJE_SIN_HERRAMIENTA
    assert ejecutadas == []


# Las pruebas de argumentos inválidos están en tests/test_argumentos.py y las del
# guardarraíl de entrada en tests/test_guardarrailes.py.
# Las pruebas del guardarraíl de entrada están en tests/test_guardarrailes.py.
