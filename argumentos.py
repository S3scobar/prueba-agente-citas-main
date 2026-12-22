"""Validación de los argumentos que el modelo manda a una herramienta.

Se valida contra TOOLS_SCHEMA (el mismo schema que ve el modelo), así que no hay
reglas duplicadas. Valida la FORMA de los argumentos (faltantes, sobrantes, tipo,
vacíos), no su contenido: que una fecha sea real lo decide la herramienta.

No ejecuta nada ni depende del ciclo del agente; agente.py decide qué hacer con
los errores (un reintento con el ejemplo de uso y, si persiste, escalar).
"""

TIPOS = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "object": dict,
    "array": list,
}


def esquema_por_nombre(tools: list) -> dict:
    """{nombre_de_herramienta: definición} a partir de TOOLS_SCHEMA."""
    return {t["name"]: t for t in tools}


def errores_de_argumentos(herramienta: dict, entrada) -> list:
    """Lista de problemas del `entrada` frente al schema; vacía si es válido."""
    if not isinstance(entrada, dict):
        return ["los argumentos deben enviarse como un objeto con nombre y valor"]

    esquema = herramienta["input_schema"]
    propiedades = esquema.get("properties", {})
    errores = [
        f"falta el argumento '{nombre}'"
        for nombre in esquema.get("required", [])
        if nombre not in entrada
    ]
    for nombre, valor in entrada.items():
        if nombre not in propiedades:
            errores.append(f"el argumento '{nombre}' no existe en esta herramienta")
            continue
        esperado = TIPOS.get(propiedades[nombre].get("type"))
        # bool es subclase de int: se excluye para que True no pase como número.
        es_bool_falso = isinstance(valor, bool) and esperado is not bool
        if esperado and (es_bool_falso or not isinstance(valor, esperado)):
            errores.append(f"el argumento '{nombre}' debe ser de tipo {propiedades[nombre]['type']}")
        elif isinstance(valor, str) and not valor.strip():
            errores.append(f"el argumento '{nombre}' está vacío")
    return errores


def describir_uso(herramienta: dict) -> str:
    """Uso correcto de la herramienta, con un ejemplo, generado desde el schema."""
    esquema = herramienta["input_schema"]
    requeridos = set(esquema.get("required", []))
    lineas = []
    for nombre, prop in esquema.get("properties", {}).items():
        detalle = [prop.get("type", "valor"), "requerido" if nombre in requeridos else "opcional"]
        if prop.get("description"):
            detalle.append(prop["description"])
        lineas.append(f"{nombre} ({', '.join(detalle)})")
    ejemplo = ", ".join(f'"{n}": "<{n}>"' for n in esquema.get("properties", {}))
    return (
        f"Uso correcto de {herramienta['name']}: " + "; ".join(lineas)
        + f". Ejemplo: {herramienta['name']}({{{ejemplo}}})"
    )
