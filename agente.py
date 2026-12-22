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
- argumentos.py: valida los argumentos de cada herramienta contra TOOLS_SCHEMA
  y genera el ejemplo de uso correcto que se le devuelve al modelo.
- guardarrailes.py: valida el mensaje del usuario antes de llamar al modelo
  (vacío, muy largo, prompt injection).
- modelo.py: proveedor del modelo (real o simulado). No se modifica.
- docs/*.md: conocimiento para la herramienta `buscar_informacion` (RAG).
- tests/: usan un modelo falso, nunca llaman al modelo real.
"""
import json

from argumentos import describir_uso, errores_de_argumentos, esquema_por_nombre
from guardarrailes import validar_entrada
from herramientas import FUNCIONES, TOOLS_SCHEMA
from modelo import llamar_modelo

# SYSTEM solo orienta al modelo. Las reglas obligatorias (24 h, doble reserva)
# se validan en herramientas.py, no aquí.
SYSTEM = (
    "Eres el asistente de la clínica dental Sonrisa. Responde en español, "
    "corto y amable. Usa las herramientas para consultar, agendar y cancelar citas. "
    "Para dudas generales (horarios, ubicación, precios, medios de pago, políticas) "
    "usa buscar_informacion y responde solo con lo que devuelva; si no devuelve "
    "resultados, di que no tienes esa información y no la inventes. "
    "Para cancelar, usa cancelar_cita y comunica su resultado tal cual: solo se "
    "cancela con 24 horas o más de anticipación (docs/politicas.md); si la "
    "herramienta indica que lo debe atender una persona, derívalo a recepción y "
    "no insistas ni intentes cancelar por otra vía. "
    "Si una herramienta te devuelve un error de argumentos, corrígelo con el uso "
    "correcto que te indica. Nunca inventes datos: si falta información, pídesela al paciente."
)

# Tope de vueltas del ciclo. Cada vuelta es una llamada al modelo (costo): si el
# modelo sigue pidiendo herramientas sin llegar a una respuesta, el ciclo se
# corta y se devuelve MENSAJE_LIMITE. Están a nivel de módulo para poder
# cambiarlas en las pruebas.
MAX_ITERACIONES = 6
MENSAJE_LIMITE = "No pude completar la solicitud. Te comunico con un asesor."
# Se devuelve cuando el modelo pide una herramienta que no existe en FUNCIONES.
# No se le devuelve el error al modelo para que reintente: así no inventa
# argumentos ni herramientas, y la persona puede pasar con un asesor.
MENSAJE_SIN_HERRAMIENTA = (
    "No puedo hacer eso con las herramientas que tengo. "
    "¿Quieres que te comunique con un asesor?"
)

# Argumentos inválidos en una herramienta que sí existe: se le devuelve el error
# al modelo con el uso correcto, MAX_REINTENTOS_ARGUMENTOS veces por conversación.
# Si vuelve a fallar, la herramienta no se ejecuta y se escala a un asesor.
MAX_REINTENTOS_ARGUMENTOS = 1
MENSAJE_ARGUMENTOS_INVALIDOS = (
    "No pude completar tu solicitud porque no tengo los datos correctos. "
    "¿Quieres que te comunique con un asesor?"
)
INSTRUCCION_REINTENTO = (
    "Corrige los argumentos según el uso correcto. No inventes datos: si falta "
    "información, pídesela al paciente en lugar de llamar de nuevo a la herramienta."
)


def _errores_de_pedidos(pedidos: list, herramientas: dict) -> dict:
    """{id_del_pedido: problemas} solo para los pedidos con argumentos inválidos."""
    errores = {}
    for pedido in pedidos:
        esquema = herramientas.get(pedido.name)
        problemas = errores_de_argumentos(esquema, pedido.input) if esquema else []
        if problemas:
            errores[pedido.id] = "; ".join(problemas)
    return errores


def _resultados_de_error(pedidos: list, errores: dict, herramientas: dict) -> list:
    """Un tool_result por pedido (la API lo exige), sin ejecutar ninguna herramienta."""
    resultados = []
    for pedido in pedidos:
        if pedido.id in errores:
            contenido = {
                "error": f"Argumentos inválidos: {errores[pedido.id]}",
                "uso": describir_uso(herramientas[pedido.name]),
                "instruccion": INSTRUCCION_REINTENTO,
            }
        else:
            contenido = {"error": "No se ejecutó porque otro pedido del mismo turno tenía "
                                  "argumentos inválidos. Repite el pedido ya corregido."}
        resultados.append({
            "type": "tool_result",
            "tool_use_id": pedido.id,
            "content": json.dumps(contenido, ensure_ascii=False),
            "is_error": True,
        })
    return resultados


def ejecutar_agente(mensaje: str) -> str:
    # Guardarraíl de entrada (ver guardarrailes.py): rechaza mensajes vacíos,
    # demasiado largos o con prompt injection ANTES de llamar al modelo.
    rechazo = validar_entrada(mensaje)
    if rechazo is not None:
        return rechazo

    mensajes = [{"role": "user", "content": mensaje}]
    herramientas = esquema_por_nombre(TOOLS_SCHEMA)
    reintentos = 0

    for _ in range(MAX_ITERACIONES):
        respuesta = llamar_modelo(SYSTEM, TOOLS_SCHEMA, mensajes)

        # Condición de salida normal: el modelo ya no pide herramientas.
        if respuesta.stop_reason != "tool_use":
            return "".join(b.text for b in respuesta.content if b.type == "text")

        # Se revisan TODOS los pedidos antes de ejecutar alguno, para no dejar
        # efectos a medias (por ejemplo, una cita agendada y otra herramienta fallida).
        pedidos = [b for b in respuesta.content if b.type == "tool_use"]

        # 1. Herramienta inexistente: se corta y se ofrece un asesor, sin reintentar.
        if any(p.name not in FUNCIONES for p in pedidos):
            return MENSAJE_SIN_HERRAMIENTA

        # 2. Argumentos inválidos: no se ejecuta nada. Se da un reintento con el
        #    uso correcto; si vuelve a fallar, se escala a un asesor.
        errores = _errores_de_pedidos(pedidos, herramientas)
        if errores and reintentos >= MAX_REINTENTOS_ARGUMENTOS:
            return MENSAJE_ARGUMENTOS_INVALIDOS

        # El pedido del modelo debe quedar en el historial antes de enviar los resultados.
        mensajes.append({"role": "assistant", "content": respuesta.content})
        if errores:
            reintentos += 1
            mensajes.append({
                "role": "user",
                "content": _resultados_de_error(pedidos, errores, herramientas),
            })
            continue

        resultados = []
        for pedido in pedidos:
            salida = FUNCIONES[pedido.name](**pedido.input)
            resultados.append({
                "type": "tool_result",
                "tool_use_id": pedido.id,
                "content": json.dumps(salida, ensure_ascii=False),
            })
        # Los resultados se envían con rol "user"; así lo exige el formato de la API.
        mensajes.append({"role": "user", "content": resultados})

    # Se agotaron las vueltas sin que el modelo diera una respuesta final.
    return MENSAJE_LIMITE


if __name__ == "__main__":
    print("Clínica Sonrisa. Escribe tu mensaje (Enter vacío para salir).")
    while texto := input("\nTú: ").strip():
        print("Agente:", ejecutar_agente(texto))
