"""Conexión con el modelo. NO necesitas modificar este archivo.

Con ANTHROPIC_API_KEY usa el modelo real. Sin clave usa uno simulado, que elige
la herramienta por palabras clave. El simulado sirve para probar el flujo, no
para medir la calidad de las respuestas.
"""
import json
import os
import re
from types import SimpleNamespace

MODELO = "claude-sonnet-5-6"


def llamar_modelo(system: str, tools: list, mensajes: list):
    if os.environ.get("ANTHROPIC_API_KEY"):
        from anthropic import Anthropic

        return Anthropic().messages.create(
            model=MODELO, max_tokens=500, system=system, tools=tools, messages=mensajes
        )
    return _modelo_simulado(tools, mensajes)


def _texto(contenido: str):
    bloque = SimpleNamespace(type="text", text=contenido)
    return SimpleNamespace(stop_reason="end_turn", content=[bloque])


def _pedir(nombre: str, datos: dict):
    bloque = SimpleNamespace(type="tool_use", id="sim_1", name=nombre, input=datos)
    return SimpleNamespace(stop_reason="tool_use", content=[bloque])


def _modelo_simulado(tools: list, mensajes: list):
    contenido = mensajes[-1]["content"]
    if not isinstance(contenido, str):  # ya llegó el resultado de una herramienta
        salida = json.loads(contenido[0]["content"])
        return _texto("[simulado] Resultado: " + json.dumps(salida, ensure_ascii=False))

    # El simulado solo "ve" herramientas que estén en TOOLS_SCHEMA: si cancelar_cita o
    # buscar_informacion no se registran allí (herramientas.py), responde que no las tiene.
    disponibles = {t["name"] for t in tools}
    minusculas = contenido.lower()
    cita = re.search(r"\bc\d+\b", minusculas)
    cita_id = cita.group().upper() if cita else ""

    if "cancel" in minusculas and cita_id:
        if "cancelar_cita" in disponibles:
            return _pedir("cancelar_cita", {"cita_id": cita_id})
        return _texto("[simulado] Todavía no tengo una herramienta para cancelar citas.")
    if cita_id:
        return _pedir("consultar_cita", {"cita_id": cita_id})

    fecha = re.search(r"\d{4}-\d{2}-\d{2}", contenido)
    hora = re.search(r"\b\d{1,2}:\d{2}\b", contenido)
    if "agend" in minusculas and fecha and hora:
        nombre = re.search(r"para (\w+)", contenido)
        return _pedir("agendar_cita", {
            "paciente": nombre.group(1) if nombre else "Paciente",
            "fecha": fecha.group(),
            "hora": hora.group(),
        })
    if "buscar_informacion" in disponibles:
        return _pedir("buscar_informacion", {"consulta": contenido})
    return _texto("[simulado] No tengo una herramienta para responder eso.")
