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

# AÑADIR AQUÍ (tarea 1, costo sin control): prueba con un modelo que SIEMPRE pide
# una herramienta, por ejemplo:
#     monkeypatch.setattr(agente, "llamar_modelo", lambda *args: usa("consultar_cita", {"cita_id": "C1"}))
# y verificar que ejecutar_agente termina (hoy se cuelga en el `while True`).
# Para no depender de una constante, se puede contar las llamadas al modelo.
#
# AÑADIR AQUÍ (opcional): pruebas del manejo de errores del ciclo (herramienta
# inexistente o argumentos inválidos) y del guardarraíl de entrada.
# Regla: estas pruebas reemplazan `agente.llamar_modelo`; nunca llaman al modelo real.
