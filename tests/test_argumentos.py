"""Validación de argumentos contra TOOLS_SCHEMA y su uso en el ciclo del agente."""
import json
from types import SimpleNamespace

import pytest

import agente
from argumentos import describir_uso, errores_de_argumentos, esquema_por_nombre
from herramientas import TOOLS_SCHEMA

HERRAMIENTAS = esquema_por_nombre(TOOLS_SCHEMA)
AGENDAR = HERRAMIENTAS["agendar_cita"]
CONSULTAR = HERRAMIENTAS["consultar_cita"]


def texto(contenido):
    bloque = SimpleNamespace(type="text", text=contenido)
    return SimpleNamespace(stop_reason="end_turn", content=[bloque])


def usa(nombre, datos, id="t1"):
    bloque = SimpleNamespace(type="tool_use", id=id, name=nombre, input=datos)
    return SimpleNamespace(stop_reason="tool_use", content=[bloque])


# --- argumentos.py ---

def test_argumentos_validos():
    assert errores_de_argumentos(AGENDAR, {"paciente": "Ana", "fecha": "2026-12-28", "hora": "10:00"}) == []


@pytest.mark.parametrize("entrada, fragmento", [
    ({"paciente": "Ana", "fecha": "2026-12-28"}, "falta el argumento 'hora'"),
    ({"cita_id": "C1", "extra": "x"}, "'extra' no existe"),
    ({"cita_id": 123}, "debe ser de tipo string"),
    ({"cita_id": True}, "debe ser de tipo string"),
    ({"cita_id": "   "}, "está vacío"),
    ("C1", "objeto"),
    (None, "objeto"),
])
def test_detecta_argumentos_invalidos(entrada, fragmento):
    errores = errores_de_argumentos(CONSULTAR, entrada)
    if "hora" in fragmento:
        errores = errores_de_argumentos(AGENDAR, entrada)
    assert any(fragmento in e for e in errores)


def test_describe_el_uso_con_ejemplo():
    uso = describir_uso(AGENDAR)
    assert "hora (string, requerido, Formato HH:MM, 24 horas)" in uso
    assert 'agendar_cita({"paciente": "<paciente>"' in uso


# --- ciclo del agente ---

def test_primer_fallo_devuelve_el_error_con_ejemplo_y_se_corrige(monkeypatch):
    guion = [
        usa("consultar_cita", {}),                       # inválido: falta cita_id
        usa("consultar_cita", {"cita_id": "C1"}),        # corregido
        texto("Tu cita es a las 15:00."),
    ]
    vistos = []

    def modelo(system, tools, mensajes):
        vistos.append(mensajes[-1]["content"])
        return guion.pop(0)

    monkeypatch.setattr(agente, "llamar_modelo", modelo)
    assert agente.ejecutar_agente("¿cómo está mi cita?") == "Tu cita es a las 15:00."

    error = json.loads(vistos[1][0]["content"])  # lo que recibió el modelo tras el fallo
    assert "falta el argumento 'cita_id'" in error["error"]
    assert "Uso correcto de consultar_cita" in error["uso"]
    assert "No inventes datos" in error["instruccion"]
    assert vistos[1][0]["is_error"] is True


def test_segundo_fallo_no_ejecuta_y_escala(monkeypatch):
    ejecutadas = []
    monkeypatch.setitem(agente.FUNCIONES, "consultar_cita", lambda **kw: ejecutadas.append(kw))
    llamadas = []

    def modelo(*args):
        llamadas.append(1)
        return usa("consultar_cita", {})

    monkeypatch.setattr(agente, "llamar_modelo", modelo)
    resultado = agente.ejecutar_agente("¿cómo está mi cita?")
    assert resultado == agente.MENSAJE_ARGUMENTOS_INVALIDOS
    assert "asesor" in resultado
    assert ejecutadas == []
    assert len(llamadas) == 1 + agente.MAX_REINTENTOS_ARGUMENTOS


def test_pedido_valido_junto_a_uno_invalido_no_se_ejecuta(monkeypatch):
    ejecutadas = []
    monkeypatch.setitem(agente.FUNCIONES, "consultar_cita", lambda **kw: ejecutadas.append(kw))
    mixto = SimpleNamespace(stop_reason="tool_use", content=[
        SimpleNamespace(type="tool_use", id="t1", name="consultar_cita", input={"cita_id": "C1"}),
        SimpleNamespace(type="tool_use", id="t2", name="consultar_cita", input={}),
    ])
    guion = [mixto, texto("Necesito el ID de la cita.")]
    vistos = []

    def modelo(system, tools, mensajes):
        vistos.append(mensajes[-1]["content"])
        return guion.pop(0)

    monkeypatch.setattr(agente, "llamar_modelo", modelo)
    assert agente.ejecutar_agente("consulta dos citas") == "Necesito el ID de la cita."
    assert ejecutadas == []
    assert [r["tool_use_id"] for r in vistos[1]] == ["t1", "t2"]  # un resultado por pedido
