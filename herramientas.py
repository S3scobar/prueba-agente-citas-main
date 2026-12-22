"""Herramientas del agente. Los datos están en memoria.

Este archivo tiene tres partes que deben mantenerse sincronizadas al agregar
una herramienta nueva:
  1. La función Python (la lógica y las reglas de negocio).
  2. Su entrada en TOOLS_SCHEMA (lo que el modelo "ve" y cómo decide usarla).
  3. Su entrada en FUNCIONES (lo que agente.py ejecuta por nombre).
Si falta la 2, el modelo nunca la pedirá. Si falta la 3, agente.py fallará con
KeyError cuando el modelo la pida.
"""
from datetime import datetime, timedelta

from rag import DOCS_DIR, buscar, cargar_fragmentos

# Hora actual fija, para que las pruebas sean repetibles.
# Formato "AAAA-MM-DD HH:MM". Es la ÚNICA referencia de "ahora": no usar
# datetime.now() en la lógica de cancelación.
AHORA = "2026-12-22 08:00"

# Política de cancelación, tomada de docs/politicas.md:
# "Las citas se pueden cancelar con 24 horas o más de anticipación. Con menos
# tiempo, el paciente debe hablar con recepción."
# Si esa política cambia en el documento, actualizar también estos valores.
HORAS_MINIMAS_CANCELACION = 24
MENSAJE_ATENCION_HUMANA = (
    "Faltan menos de 24 horas para la cita, por lo que no se puede cancelar "
    "desde aquí. Debe atenderlo una persona de recepción."
)

# Base de datos en memoria. Estructura: {cita_id: {paciente, fecha, hora, estado}}.
# `estado` es "activa" o (tras cancelar_cita) "cancelada".
# Una cita "cancelada" se conserva en el diccionario, pero NO debe ocupar su
# horario (ver agendar_cita). Las pruebas la reemplazan por una copia propia.
CITAS = {
    # Con AHORA = 2026-12-22 08:00, C1 es dentro de 7 horas: NO se puede cancelar (< 24 h).
    "C1": {"paciente": "Marta", "fecha": "2026-12-22", "hora": "15:00", "estado": "activa"},
    # C2 es dentro de ~4 días: SÍ se puede cancelar. Útil para probar ambos casos.
    "C2": {"paciente": "Julián", "fecha": "2026-12-26", "hora": "09:00", "estado": "activa"},
}

# Esquemas que se envían al modelo. La "description" es lo que el modelo lee
# para decidir si usa la herramienta: debe ser concreta.
TOOLS_SCHEMA = [
    {
        "name": "consultar_cita",
        "description": "Consulta los datos de una cita por su ID, por ejemplo C1.",
        "input_schema": {
            "type": "object",
            "properties": {"cita_id": {"type": "string"}},
            "required": ["cita_id"],
        },
    },
    {
        "name": "agendar_cita",
        "description": "Agenda una cita nueva para un paciente.",
        "input_schema": {
            "type": "object",
            "properties": {
                "paciente": {"type": "string"},
                "fecha": {"type": "string", "description": "Formato AAAA-MM-DD"},
                "hora": {"type": "string", "description": "Formato HH:MM, 24 horas"},
            },
            "required": ["paciente", "fecha", "hora"],
        },
    },
    {
        "name": "cancelar_cita",
        "description": (
            "Cancela una cita existente por su ID, por ejemplo C1. Solo se puede "
            "cancelar con 24 horas o más de anticipación; si faltan menos, la "
            "herramienta lo indica y el caso lo atiende una persona."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"cita_id": {"type": "string", "description": "ID de la cita, por ejemplo C1"}},
            "required": ["cita_id"],
        },
    },
    {
        "name": "buscar_informacion",
        "description": (
            "Busca en los documentos de la clínica información general: horarios, "
            "ubicación, precios, medios de pago y políticas de citas. Úsala para "
            "dudas que no sean sobre una cita concreta. Si no devuelve resultados, "
            "no hay información disponible."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"consulta": {"type": "string", "description": "La duda del paciente"}},
            "required": ["consulta"],
        },
    },
]


def consultar_cita(cita_id: str) -> dict:
    # Devuelve la cita aunque esté cancelada; el campo "estado" lo indica.
    cita = CITAS.get(cita_id)
    if cita is None:
        return {"error": "cita no encontrada"}
    return {"cita_id": cita_id, **cita}


def _hora_normalizada(hora: str) -> str:
    """'9:00' y '09:00' son la misma hora; si no tiene formato HH:MM se deja tal cual."""
    try:
        return datetime.strptime(hora.strip(), "%H:%M").strftime("%H:%M")
    except ValueError:
        return hora.strip()


def _horario_ocupado(fecha: str, hora: str) -> bool:
    """True si hay una cita activa en esa fecha y hora."""
    hora = _hora_normalizada(hora)
    return any(
        c["estado"] == "activa"
        and c["fecha"] == fecha.strip()
        and _hora_normalizada(c["hora"]) == hora
        for c in CITAS.values()
    )


def agendar_cita(paciente: str, fecha: str, hora: str) -> dict:
    # Doble reserva: no se permite otra cita ACTIVA en la misma fecha y hora.
    # Las citas "cancelada" no cuentan, así una cancelación libera el horario.
    if _horario_ocupado(fecha, hora):
        return {"error": f"el horario {fecha} {hora} ya está reservado"}

    # Casos límite sin cubrir (opcional): fecha/hora con formato inválido,
    # fechas anteriores a AHORA, paciente vacío.
    #
    # Fragilidad: el ID se calcula con len(CITAS) + 1. Funciona mientras nunca
    # se borren citas (cancelar solo cambia el estado, no borra). Si algún día
    # se borran, los IDs podrían repetirse y sobrescribir una cita.
    cita_id = f"C{len(CITAS) + 1}"
    CITAS[cita_id] = {"paciente": paciente, "fecha": fecha, "hora": hora, "estado": "activa"}
    return {"cita_id": cita_id, **CITAS[cita_id]}


def cancelar_cita(cita_id: str) -> dict:
    """Cancela una cita según docs/politicas.md.

    Las reglas viven aquí y no en el prompt. docs/politicas.md es solo la
    fuente de la política (y lo que lee el RAG); el cumplimiento real es este código.

    Devuelve siempre un dict:
      - éxito:          {"cita_id": ..., **cita}  con estado "cancelada"
      - error:          {"error": "..."}
      - menos de 24 h:  {"error": MENSAJE_ATENCION_HUMANA}
    """
    cita = CITAS.get(cita_id)
    if cita is None:
        return {"error": "cita no encontrada"}
    if cita["estado"] == "cancelada":
        return {"error": "la cita ya estaba cancelada"}

    formato = "%Y-%m-%d %H:%M"
    inicio = datetime.strptime(f"{cita['fecha']} {cita['hora']}", formato)
    ahora = datetime.strptime(AHORA, formato)
    # Una cita que ya pasó también cae aquí (la diferencia es negativa).
    if inicio - ahora < timedelta(hours=HORAS_MINIMAS_CANCELACION):
        return {"error": MENSAJE_ATENCION_HUMANA}

    # Copia nueva en lugar de mutar el dict original.
    CITAS[cita_id] = {**cita, "estado": "cancelada"}
    return {"cita_id": cita_id, **CITAS[cita_id]}


def buscar_informacion(consulta: str) -> dict:
    """Responde dudas generales con fragmentos de docs/ (lógica en rag.py).

    Sin fragmentos relevantes devuelve `resultados` vacío y un mensaje explícito,
    para que el agente diga que no tiene la información en lugar de inventarla.
    """
    if not isinstance(consulta, str) or not consulta.strip():
        return {"error": "la consulta está vacía"}
    fragmentos = buscar(consulta, cargar_fragmentos(DOCS_DIR))
    if not fragmentos:
        return {
            "resultados": [],
            "mensaje": "No hay información relevante en los documentos. No inventes una respuesta.",
        }
    return {"resultados": [{"fuente": f.fuente, "texto": f.texto} for f in fragmentos]}


# Registro nombre -> función. Cada herramienta nueva se agrega aquí también.
FUNCIONES = {
    "consultar_cita": consultar_cita,
    "agendar_cita": agendar_cita,
    "cancelar_cita": cancelar_cita,
    "buscar_informacion": buscar_informacion,
}
