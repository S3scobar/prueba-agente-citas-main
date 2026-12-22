"""Herramientas del agente. Los datos están en memoria."""

AHORA = "2026-12-22 08:00"  # hora actual fija, para que las pruebas sean repetibles

CITAS = {
    "C1": {"paciente": "Marta", "fecha": "2026-12-22", "hora": "15:00", "estado": "activa"},
    "C2": {"paciente": "Julián", "fecha": "2026-12-26", "hora": "09:00", "estado": "activa"},
}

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
]


def consultar_cita(cita_id: str) -> dict:
    cita = CITAS.get(cita_id)
    if cita is None:
        return {"error": "cita no encontrada"}
    return {"cita_id": cita_id, **cita}


def agendar_cita(paciente: str, fecha: str, hora: str) -> dict:
    cita_id = f"C{len(CITAS) + 1}"
    CITAS[cita_id] = {"paciente": paciente, "fecha": fecha, "hora": hora, "estado": "activa"}
    return {"cita_id": cita_id, **CITAS[cita_id]}


FUNCIONES = {
    "consultar_cita": consultar_cita,
    "agendar_cita": agendar_cita,
}
