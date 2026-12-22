"""Ciclo del agente.

Flujo completo (cómo encajan los archivos):

    usuario ──> ejecutar_agente()                       (este archivo)
                    │  llama a
                    ▼
                llamar_modelo(SYSTEM, TOOLS_SCHEMA, mensajes)   (modelo.py)
                    │  el modelo responde con texto, o con un pedido "tool_use"
                    ▼
                FUNCIONES[nombre](**args)               (herramientas.py)
                    │  el resultado vuelve al modelo como "tool_result"
                    ▼
                se repite hasta que el modelo responde solo con texto

Reparto de responsabilidades:
- agente.py: orquesta el ciclo y decide cuándo parar (límites del ciclo).
- herramientas.py: contiene las REGLAS DE NEGOCIO (doble reserva, 24 h para
  cancelar). Las reglas van ahí y no en el SYSTEM prompt, porque el prompt es
  una sugerencia al modelo y el código es lo único que se garantiza.
- modelo.py: proveedor del modelo (real o simulado). No se modifica.
- docs/*.md: conocimiento para la herramienta `buscar_informacion` (RAG).
- tests/: usan un modelo falso, nunca llaman al modelo real.
"""
import json

from herramientas import FUNCIONES, TOOLS_SCHEMA
from modelo import llamar_modelo

# AÑADIR AQUÍ (tarea 3 y 2): cuando existan `cancelar_cita` y `buscar_informacion`,
# mencionarlas en SYSTEM para que el modelo real sepa cuándo usarlas. Ejemplo de
# instrucción útil para RAG: "Si buscar_informacion no devuelve resultados,
# di que no tienes esa información; no la inventes."
# Nota: SYSTEM solo orienta al modelo. Las reglas obligatorias (24 h, doble
# reserva) deben validarse en herramientas.py.
SYSTEM = (
    "Eres el asistente de la clínica dental Sonrisa. Responde en español, "
    "corto y amable. Usa las herramientas para consultar y agendar citas."
)

# AÑADIR AQUÍ (tarea 1, costo sin control): constante con el máximo de vueltas
# del ciclo, por ejemplo MAX_ITERACIONES = 5.
# Se declara a nivel de módulo (y no dentro de la función) para poder
# cambiarla en las pruebas.

MAX_ITERACIONES = 6
MENSAJE_LIMITE = "No pude completar la solicitud. Te comunico con un asesor."
def ejecutar_agente(mensaje: str) -> str:
    # AÑADIR AQUÍ (opcional): guardarraíl de entrada. Rechazar mensajes vacíos,
    # demasiado largos o con intentos de prompt injection ANTES de llamar al modelo.
    mensajes = [{"role": "user", "content": mensaje}]

    # ERROR REPORTADO 2 (costo sin control): este `while True` no tiene salida
    # si el modelo pide herramientas en cada vuelta. Cada vuelta es una llamada
    # al modelo (costo). Solución: reemplazar por un `for _ in range(MAX_ITERACIONES)`
    # y, al agotarse, devolver un mensaje claro (por ejemplo "no pude completar
    # la solicitud, te comunico con una persona") en lugar de seguir.
    # Prueba pendiente: un modelo falso que siempre responde `usa(...)` y
    # verificar que ejecutar_agente termina y devuelve ese mensaje.

    for _ in range(MAX_ITERACIONES):
        respuesta = llamar_modelo(SYSTEM, TOOLS_SCHEMA, mensajes)

        # Condición de salida normal: el modelo ya no pide herramientas.
        if respuesta.stop_reason != "tool_use":
            return "".join(b.text for b in respuesta.content if b.type == "text")

        # El pedido del modelo debe quedar en el historial antes de enviar los resultados.
        mensajes.append({"role": "assistant", "content": respuesta.content})
        resultados = []
        for bloque in respuesta.content:
            if bloque.type == "tool_use":
                # RIESGO (manejo de errores): esta línea lanza excepción si el
                # modelo inventa un nombre de herramienta (KeyError) o manda
                # argumentos incorrectos (TypeError), y tumba todo el agente.
                # Mejora sugerida: capturar el error y devolverlo como resultado
                # {"error": "..."} para que el modelo pueda corregirse.
                salida = FUNCIONES[bloque.name](**bloque.input)
                resultados.append({
                    "type": "tool_result",
                    "tool_use_id": bloque.id,
                    "content": json.dumps(salida, ensure_ascii=False),
                })
        # Los resultados se envían con rol "user"; así lo exige el formato de la API.
        mensajes.append({"role": "user", "content": resultados})
    return MENSAJE_LIMITE



if __name__ == "__main__":
    print("Clínica Sonrisa. Escribe tu mensaje (Enter vacío para salir).")
    while texto := input("\nTú: ").strip():
        print("Agente:", ejecutar_agente(texto))
