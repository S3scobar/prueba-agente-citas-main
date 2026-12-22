"""Ciclo del agente."""
import json

from herramientas import FUNCIONES, TOOLS_SCHEMA
from modelo import llamar_modelo

SYSTEM = (
    "Eres el asistente de la clínica dental Sonrisa. Responde en español, "
    "corto y amable. Usa las herramientas para consultar y agendar citas."
)


def ejecutar_agente(mensaje: str) -> str:
    mensajes = [{"role": "user", "content": mensaje}]
    while True:
        respuesta = llamar_modelo(SYSTEM, TOOLS_SCHEMA, mensajes)
        if respuesta.stop_reason != "tool_use":
            return "".join(b.text for b in respuesta.content if b.type == "text")

        mensajes.append({"role": "assistant", "content": respuesta.content})
        resultados = []
        for bloque in respuesta.content:
            if bloque.type == "tool_use":
                salida = FUNCIONES[bloque.name](**bloque.input)
                resultados.append({
                    "type": "tool_result",
                    "tool_use_id": bloque.id,
                    "content": json.dumps(salida, ensure_ascii=False),
                })
        mensajes.append({"role": "user", "content": resultados})


if __name__ == "__main__":
    print("Clínica Sonrisa. Escribe tu mensaje (Enter vacío para salir).")
    while texto := input("\nTú: ").strip():
        print("Agente:", ejecutar_agente(texto))
