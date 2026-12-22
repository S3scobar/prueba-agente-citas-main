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
