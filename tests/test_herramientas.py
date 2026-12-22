import copy

import pytest

import herramientas


@pytest.fixture(autouse=True)
def citas_limpias(monkeypatch):
    """Cada prueba usa su propia copia de las citas."""
    monkeypatch.setattr(herramientas, "CITAS", copy.deepcopy(herramientas.CITAS))


def test_consultar_cita_existente():
    assert herramientas.consultar_cita("C1")["paciente"] == "Marta"


def test_consultar_cita_inexistente():
    assert "error" in herramientas.consultar_cita("C99")


def test_agendar_cita():
    cita = herramientas.agendar_cita("Ana", "2026-12-28", "10:00")
    assert herramientas.CITAS[cita["cita_id"]]["paciente"] == "Ana"


def test_no_permite_doble_reserva():
    assert "error" in herramientas.agendar_cita("Ana", "2026-12-26", "09:00")


# ESTADO ACTUAL: test_no_permite_doble_reserva es la prueba que falla al empezar
# (ERROR REPORTADO 1, ver agendar_cita en herramientas.py).
#
# AÑADIR AQUÍ (tarea 2, cancelar_cita), usando AHORA = "2026-12-22 08:00":
#   - cancelar C2 (faltan > 24 h): estado pasa a "cancelada".
#   - cancelar C1 (faltan 7 h): no se cancela y se indica atención humana.
#   - cancelar una cita inexistente y una ya cancelada: devuelven "error".
#   - tras cancelar C2, agendar la misma fecha y hora SÍ funciona (libera horario).
# AÑADIR AQUÍ (tarea 3, buscar_informacion):
#   - una pregunta cubierta por docs/ (ej. precio de la limpieza) devuelve el fragmento correcto.
#   - una pregunta sin relación con docs/ devuelve "sin información" y no inventa.
# La fixture `citas_limpias` aísla CITAS entre pruebas; si se agrega estado
# global nuevo (ej. un índice de docs con caché), aislarlo de forma parecida.
