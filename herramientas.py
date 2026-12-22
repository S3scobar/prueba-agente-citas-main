"""Herramientas del agente. Los datos están en memoria.

Este archivo tiene tres partes que deben mantenerse sincronizadas al agregar
una herramienta nueva:
  1. La función Python (la lógica y las reglas de negocio).
  2. Su entrada en TOOLS_SCHEMA (lo que el modelo "ve" y cómo decide usarla).
  3. Su entrada en FUNCIONES (lo que agente.py ejecuta por nombre).
Si falta la 2, el modelo nunca la pedirá. Si falta la 3, agente.py fallará con
KeyError cuando el modelo la pida.
"""

# Hora actual fija, para que las pruebas sean repetibles.
# Formato "AAAA-MM-DD HH:MM". Es la ÚNICA referencia de "ahora": no usar
# datetime.now() en la lógica de cancelación (tarea 2).
AHORA = "2026-12-22 08:00"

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
    # AÑADIR AQUÍ (tarea 2): esquema de `cancelar_cita` con el parámetro
    # `cita_id` (string, requerido). Mismo formato que consultar_cita.
    # AÑADIR AQUÍ (tarea 3): esquema de `buscar_informacion` con el parámetro
    # `consulta` (string, requerido). El modelo simulado (modelo.py) busca estos
    # nombres exactos en este listado para decidir si los puede usar.
]


def consultar_cita(cita_id: str) -> dict:
    # Devuelve la cita aunque esté cancelada; el campo "estado" lo indica.
    cita = CITAS.get(cita_id)
    if cita is None:
        return {"error": "cita no encontrada"}
    return {"cita_id": cita_id, **cita}


def agendar_cita(paciente: str, fecha: str, hora: str) -> dict:
    # ERROR REPORTADO 1 (doble reserva): aquí no se verifica si ya existe una
    # cita con la misma `fecha` y `hora`. Solución: antes de crear la cita,
    # recorrer CITAS y, si alguna tiene la misma fecha y hora Y estado
    # "activa", devolver {"error": "..."}. Las citas "cancelada" no cuentan:
    # así una cancelación libera el horario (tarea 2).
    # Prueba que hoy falla: tests/test_herramientas.py::test_no_permite_doble_reserva.
    #
    # Otros casos límite sin cubrir (opcional): fecha/hora con formato inválido,
    # fechas anteriores a AHORA, paciente vacío.
    #
    # Fragilidad: el ID se calcula con len(CITAS) + 1. Funciona mientras nunca
    # se borren citas (cancelar solo cambia el estado, no borra). Si algún día
    # se borran, los IDs podrían repetirse y sobrescribir una cita.
    cita_id = f"C{len(CITAS) + 1}"
    CITAS[cita_id] = {"paciente": paciente, "fecha": fecha, "hora": hora, "estado": "activa"}
    return {"cita_id": cita_id, **CITAS[cita_id]}


# AÑADIR AQUÍ (tarea 2): `def cancelar_cita(cita_id: str) -> dict`.
# Reglas, todas en esta función (no en el prompt):
#   - cita inexistente -> {"error": ...}
#   - cita ya cancelada -> {"error": ...}
#   - faltan < 24 h respecto a AHORA -> NO cancelar; devolver un resultado que
#     indique que debe atenderlo una persona (recepción).
#   - en otro caso, estado = "cancelada". Eso libera el horario porque
#     agendar_cita solo considera las citas "activa".
# Para el cálculo: datetime.strptime(f"{fecha} {hora}", "%Y-%m-%d %H:%M") y lo
# mismo con AHORA; comparar la diferencia con timedelta(hours=24).
# La regla de 24 h también aparece en docs/politicas.md, pero allí es solo
# información para el paciente (RAG): el cumplimiento real vive aquí.
#
# AÑADIR AQUÍ (tarea 3): `def buscar_informacion(consulta: str) -> dict`.
# Lee los archivos de docs/ (horarios, pagos, políticas). Opciones:
#   - búsqueda simple en memoria por coincidencia de palabras (sin dependencias), o
#   - embeddings reales (más precisos, pero requieren clave/servicio externo).
# Requisito clave: si ningún fragmento es relevante, devolver un resultado
# explícito de "sin información" (por ejemplo {"resultado": []}) para que el
# agente no invente. Conviene cargar los docs una vez, no en cada consulta.


# Registro nombre -> función. Cada herramienta nueva se agrega aquí también.
FUNCIONES = {
    "consultar_cita": consultar_cita,
    "agendar_cita": agendar_cita,
    # AÑADIR AQUÍ: "cancelar_cita": cancelar_cita, "buscar_informacion": buscar_informacion
}
