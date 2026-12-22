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


# test_no_permite_doble_reserva era la prueba que fallaba al empezar; ahora pasa
# gracias a la validación de _horario_ocupado en agendar_cita (herramientas.py).
#
# Las pruebas de buscar_informacion están en tests/test_rag.py.
# La fixture `citas_limpias` aísla CITAS entre pruebas.


# --- cancelar_cita (AHORA = 2026-12-22 08:00) ---

def test_cancela_con_mas_de_24_horas():
    resultado = herramientas.cancelar_cita("C2")
    assert resultado["estado"] == "cancelada"
    assert herramientas.CITAS["C2"]["estado"] == "cancelada"


def test_cancelar_no_borra_la_cita():
    herramientas.cancelar_cita("C2")
    assert herramientas.consultar_cita("C2")["paciente"] == "Julián"


def test_no_cancela_con_menos_de_24_horas():
    resultado = herramientas.cancelar_cita("C1")  # faltan 7 horas
    assert resultado == {"error": herramientas.MENSAJE_ATENCION_HUMANA}
    assert herramientas.CITAS["C1"]["estado"] == "activa"


def test_cancela_justo_a_las_24_horas(monkeypatch):
    monkeypatch.setattr(herramientas, "AHORA", "2026-12-25 09:00")  # C2 es 2026-12-26 09:00
    assert herramientas.cancelar_cita("C2")["estado"] == "cancelada"


def test_no_cancela_un_minuto_antes_del_limite(monkeypatch):
    monkeypatch.setattr(herramientas, "AHORA", "2026-12-25 09:01")
    assert "error" in herramientas.cancelar_cita("C2")
    assert herramientas.CITAS["C2"]["estado"] == "activa"


def test_cancelar_cita_inexistente():
    assert herramientas.cancelar_cita("C99") == {"error": "cita no encontrada"}


def test_cancelar_cita_ya_cancelada():
    herramientas.cancelar_cita("C2")
    assert herramientas.cancelar_cita("C2") == {"error": "la cita ya estaba cancelada"}


def test_cancelar_esta_registrada_en_el_schema():
    assert "cancelar_cita" in {t["name"] for t in herramientas.TOOLS_SCHEMA}
    assert "cancelar_cita" in herramientas.FUNCIONES


# --- doble reserva ---

def test_doble_reserva_no_crea_la_cita():
    total = len(herramientas.CITAS)
    herramientas.agendar_cita("Ana", "2026-12-26", "09:00")
    assert len(herramientas.CITAS) == total


def test_doble_reserva_detecta_hora_con_distinto_formato():
    assert "error" in herramientas.agendar_cita("Ana", "2026-12-26", "9:00")


def test_misma_fecha_otra_hora_se_permite():
    assert "error" not in herramientas.agendar_cita("Ana", "2026-12-26", "10:00")


def test_misma_hora_otra_fecha_se_permite():
    assert "error" not in herramientas.agendar_cita("Ana", "2026-12-27", "09:00")


def test_cancelar_libera_el_horario():
    herramientas.cancelar_cita("C2")
    nueva = herramientas.agendar_cita("Ana", "2026-12-26", "09:00")
    assert nueva["estado"] == "activa"


def test_no_se_puede_reservar_dos_veces_el_horario_liberado():
    herramientas.cancelar_cita("C2")
    herramientas.agendar_cita("Ana", "2026-12-26", "09:00")
    assert "error" in herramientas.agendar_cita("Luis", "2026-12-26", "09:00")
