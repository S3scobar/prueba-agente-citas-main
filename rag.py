"""Búsqueda simple en memoria sobre los archivos de docs/ (RAG sin embeddings).

Decisión: coincidencia de palabras en vez de embeddings reales. Los documentos
son tres archivos cortos, no hay que depender de una clave ni de un servicio
externo, y las pruebas son deterministas. Limitación: no entiende sinónimos
("precio" no encuentra "cuesta"). Si los documentos crecen, se reemplaza
`buscar` por una búsqueda con embeddings sin cambiar a quien la llama.

Cómo funciona:
  1. Cada línea de un .md es un fragmento; su título (# ...) cuenta como contexto.
  2. Se comparan las palabras de la consulta con las de cada fragmento
     (minúsculas, sin tildes, sin palabras vacías, plural simplificado).
  3. Se devuelven los fragmentos con más coincidencias. Sin coincidencias
     devuelve una lista vacía y el agente no debe inventar.
"""
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DOCS_DIR = Path(__file__).parent / "docs"
MAX_RESULTADOS = 3

# Palabras que no aportan para decidir relevancia.
PALABRAS_VACIAS = frozenset({
    "a", "al", "con", "como", "cual", "cuales", "cuando", "cuanto", "cuanta", "de", "del",
    "donde", "el", "en", "es", "esta", "estan", "hay", "hola", "la", "las", "lo", "los",
    "me", "mi", "o", "para", "por", "puedo", "que", "quiero", "saber", "se", "si", "su",
    "tiene", "tienen", "tu", "un", "una", "y", "clinica", "sonrisa", "dental",
})


@dataclass(frozen=True)
class Fragmento:
    fuente: str
    texto: str
    palabras: frozenset


def _palabras(texto: str) -> frozenset:
    """Palabras significativas: minúsculas, sin tildes, sin vacías, plural simplificado."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    brutas = re.findall(r"[a-z0-9]+", sin_tildes.lower())
    return frozenset(
        (p[:-1] if len(p) > 3 and p.endswith("s") else p)
        for p in brutas
        if p not in PALABRAS_VACIAS and len(p) > 1
    )


@lru_cache(maxsize=None)
def cargar_fragmentos(directorio: Path = DOCS_DIR) -> tuple:
    """Lee los .md una sola vez por directorio y los divide en fragmentos."""
    fragmentos = []
    for archivo in sorted(directorio.glob("*.md")):
        titulo = ""
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea:
                continue
            if linea.startswith("#"):
                titulo = linea.lstrip("# ").strip()
                continue
            fragmentos.append(Fragmento(archivo.name, linea, _palabras(f"{titulo} {linea}")))
    return tuple(fragmentos)


def buscar(consulta: str, fragmentos: tuple, maximo: int = MAX_RESULTADOS) -> list:
    """Fragmentos relevantes para la consulta, del más al menos relevante."""
    de_la_consulta = _palabras(consulta)
    puntuados = [
        (len(de_la_consulta & f.palabras), orden, f) for orden, f in enumerate(fragmentos)
    ]
    relevantes = [p for p in puntuados if p[0] > 0]
    relevantes.sort(key=lambda p: (-p[0], p[1]))  # más coincidencias; empate: orden del archivo
    return [f for _, _, f in relevantes[:maximo]]
