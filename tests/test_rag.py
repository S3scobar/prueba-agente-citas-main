"""Búsqueda en docs/: sin modelo, con los documentos reales y con uno temporal."""
import herramientas
import rag


def test_encuentra_el_precio_de_la_limpieza():
    resultado = herramientas.buscar_informacion("¿Cuánto cuesta la limpieza dental?")
    textos = [r["texto"] for r in resultado["resultados"]]
    assert any("120.000" in t for t in textos)
    assert resultado["resultados"][0]["fuente"] == "pagos.md"


def test_encuentra_el_horario():
    resultado = herramientas.buscar_informacion("¿Atienden los sábados?")
    assert any("sábados" in r["texto"] for r in resultado["resultados"])


def test_encuentra_la_politica_de_cancelacion():
    resultado = herramientas.buscar_informacion("¿Puedo cancelar mi cita?")
    assert resultado["resultados"][0]["fuente"] == "politicas.md"


def test_sin_informacion_no_inventa():
    resultado = herramientas.buscar_informacion("¿Quién ganó el mundial de fútbol?")
    assert resultado["resultados"] == []
    assert "no inventes" in resultado["mensaje"].lower()


def test_consulta_vacia_devuelve_error():
    assert "error" in herramientas.buscar_informacion("   ")


def test_limita_la_cantidad_de_resultados(tmp_path):
    (tmp_path / "a.md").write_text("# Tema\n" + "\n".join(f"perro {i}" for i in range(10)), encoding="utf-8")
    fragmentos = rag.cargar_fragmentos(tmp_path)
    assert len(rag.buscar("perro", fragmentos)) == rag.MAX_RESULTADOS


def test_ignora_tildes_mayusculas_y_plurales(tmp_path):
    (tmp_path / "a.md").write_text("# Pagos\nAceptamos tarjetas.", encoding="utf-8")
    fragmentos = rag.cargar_fragmentos(tmp_path)
    assert rag.buscar("TARJETA", fragmentos)


def test_la_herramienta_esta_registrada_y_en_el_schema():
    nombres = {t["name"] for t in herramientas.TOOLS_SCHEMA}
    assert "buscar_informacion" in nombres
    assert "buscar_informacion" in herramientas.FUNCIONES
