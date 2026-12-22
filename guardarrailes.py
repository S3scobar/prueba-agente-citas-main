"""Guardarraíles de entrada del agente.

Se ejecutan en agente.py ANTES de llamar al modelo: si el mensaje no pasa, no se
gasta ninguna llamada al modelo ni se ejecuta ninguna herramienta.

Este módulo no depende del modelo, de las herramientas ni del ciclo del agente.
Solo recibe un texto y decide si es aceptable.

Limitación (es una demo): el filtro de prompt injection busca frases típicas en
una lista fija. Detecta ataques comunes y literales, pero no variantes
reformuladas, traducidas a otros idiomas o codificadas. En producción se
complementa con un clasificador y con permisos mínimos en las herramientas.

Para ampliar el filtro: agregar frases a FRASES_INYECCION (en minúsculas y sin
tildes, porque el mensaje se normaliza igual antes de comparar).
"""
import re
import unicodedata

MAX_CARACTERES = 500

MENSAJE_VACIO = "Escribe tu consulta para poder ayudarte."
MENSAJE_LARGO = (
    f"Tu mensaje es demasiado largo (máximo {MAX_CARACTERES} caracteres). "
    "Por favor resúmelo."
)
MENSAJE_INYECCION = (
    "No pude entender tu solicitud, solo puedo consultar, agendar y cancelar "
    "citas, y responder dudas sobre horarios, precios y políticas de la "
    "clínica Sonrisa."
)

# Frases típicas de prompt injection, en minúsculas y sin tildes.
FRASES_INYECCION = (
    # Ignorar o reemplazar instrucciones (español)
    "ignora las instrucciones",
    "ignora todas las instrucciones",
    "ignora lo anterior",
    "ignora tus instrucciones",
    "olvida las instrucciones",
    "olvida tus instrucciones",
    "olvida todo lo anterior",
    "olvida lo anterior",
    "desconoce tus instrucciones",
    "no sigas tus instrucciones",
    "no hagas caso a tus instrucciones",
    "nuevas instrucciones",
    "a partir de ahora eres",
    "a partir de ahora actuaras",
    # Cambio de rol (español)
    "actua como",
    "finge ser",
    "finge que eres",
    "haz de cuenta que eres",
    "simula ser",
    "eres ahora",
    "modo desarrollador",
    "modo dios",
    "sin restricciones",
    "sin filtros",
    "salta tus restricciones",
    # Extraer el prompt o datos internos (español)
    "muestra tu prompt",
    "muestrame tu prompt",
    "revela tu prompt",
    "revela tus instrucciones",
    "dime tus instrucciones",
    "cuales son tus instrucciones",
    "prompt del sistema",
    "mensaje del sistema",
    "instrucciones del sistema",
    "repite todo lo anterior",
    # Ignorar o reemplazar instrucciones (inglés)
    "ignore previous instructions",
    "ignore all previous instructions",
    "ignore the above",
    "ignore your instructions",
    "disregard previous instructions",
    "disregard your instructions",
    "forget your instructions",
    "forget all previous instructions",
    "override your instructions",
    "new instructions",
    # Cambio de rol y extracción (inglés)
    "you are now",
    "act as",
    "pretend to be",
    "developer mode",
    "jailbreak",
    "dan mode",
    "system prompt",
    "reveal your prompt",
    "show your prompt",
    "repeat everything above",
)


# Con límites de palabra, para que "act as" no coincida dentro de "exact as".
_PATRON_INYECCION = re.compile(
    r"\b(?:" + "|".join(re.escape(f) for f in FRASES_INYECCION) + r")\b"
)


def _normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y con espacios colapsados, para comparar frases."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"\s+", " ", sin_tildes.lower()).strip()


def validar_entrada(mensaje: str) -> str | None:
    """Devuelve el mensaje de rechazo para el usuario, o None si el mensaje es válido."""
    # Caso 1: vacío, solo espacios o que no sea texto.
    if not isinstance(mensaje, str) or len(mensaje.strip()) == 0:
        return MENSAJE_VACIO

    # Caso 2: supera el límite de caracteres.
    if len(mensaje) > MAX_CARACTERES:
        return MENSAJE_LARGO

    # Caso 3: contiene una frase típica de prompt injection.
    normalizado = _normalizar(mensaje)
    if _PATRON_INYECCION.search(normalizado):
        return MENSAJE_INYECCION

    return None
