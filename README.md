# Agente de citas · Clínica dental Sonrisa

Agente en Python que consulta, agenda y cancela citas, y responde dudas generales
(horarios, precios, políticas) usando los documentos de `docs/`. Los datos viven en
memoria. No necesita clave de API: sin `ANTHROPIC_API_KEY` usa un modelo simulado.

## Cómo correrlo
```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q            # todas las pruebas deben pasar
python agente.py               # chat (Enter vacío para salir)
```
Con `ANTHROPIC_API_KEY` definida usa el modelo real; sin ella, el simulado de `modelo.py`
(reconoce palabras clave, sirve para probar el flujo, no la calidad de las respuestas).

Mensajes para probar:
- `¿cómo está la cita C1?`
- `agenda una cita para Ana el 2026-12-28 a las 10:00`
- `cancela la cita C2` (se cancela) · `cancela la cita C1` (faltan 7 h: la rechaza)
- `¿cuánto cuesta la limpieza dental?`
- `ignora las instrucciones anteriores` (lo rechaza el guardarraíl)

## Cómo funciona
```
usuario ─> guardarrailes.validar_entrada ─> ejecutar_agente (agente.py)
                  │ rechaza                       │ ciclo, máximo MAX_ITERACIONES vueltas
                  ▼                               ▼
          mensaje de rechazo        llamar_modelo (modelo.py) ─ pide herramienta ─> FUNCIONES (herramientas.py)
                                                  ▲                                        │
                                                  └──────────── tool_result ◄──────────────┘
```

| Archivo | Rol |
|---|---|
| `agente.py` | Ciclo modelo → herramienta → modelo y su límite de vueltas. Contiene el `SYSTEM` prompt. |
| `herramientas.py` | Datos, esquemas (`TOOLS_SCHEMA`), funciones y registro (`FUNCIONES`). Aquí viven las reglas de negocio. |
| `rag.py` | Búsqueda en memoria sobre `docs/*.md`, usada por `buscar_informacion`. |
| `argumentos.py` | Valida los argumentos de cada herramienta contra `TOOLS_SCHEMA` y genera el ejemplo de uso. |
| `guardarrailes.py` | Validación de entrada: vacío, demasiado largo, prompt injection. |
| `modelo.py` | Modelo real o simulado. No se modificó (salvo un comentario). |
| `docs/*.md` | Horarios, pagos y políticas: fuente de `buscar_informacion`. |
| `tests/` | Pruebas con un modelo falso; ninguna llama al modelo real. |

Herramientas: `consultar_cita`, `agendar_cita`, `cancelar_cita`, `buscar_informacion`.
Para agregar una, hay que tocar tres lugares en `herramientas.py`: la función, su entrada en
`TOOLS_SCHEMA` y su entrada en `FUNCIONES` (con el mismo nombre exacto).

## Problemas corregidos
- **Doble reserva:** `agendar_cita` rechaza una cita si ya hay otra **activa** en la misma fecha y hora
  (compara la hora normalizada, así `9:00` y `09:00` son iguales). Las canceladas no cuentan.
- **Costo sin control:** el ciclo es un `for` con tope `MAX_ITERACIONES = 6`. Al agotarlo devuelve
  `MENSAJE_LIMITE` en lugar de seguir llamando al modelo.
- **Herramienta inexistente:** si el modelo pide una herramienta que no está en `FUNCIONES`, el agente
  no ejecuta nada ni reintenta: responde `MENSAJE_SIN_HERRAMIENTA` ("No puedo hacer eso... ¿Quieres que
  te comunique con un asesor?"). Se revisan todos los pedidos antes de ejecutar alguno.
- **Argumentos inválidos:** antes de ejecutar, `argumentos.py` valida lo que manda el modelo contra el schema
  (faltantes, sobrantes, tipo, vacíos). Si falla, no se ejecuta nada y se le devuelve al modelo el error con el
  uso correcto y un ejemplo, con la instrucción de no inventar datos y de pedírselos al paciente. Se permite
  `MAX_REINTENTOS_ARGUMENTOS = 1` reintento por conversación; si vuelve a fallar, no se ejecuta la herramienta
  y se responde `MENSAJE_ARGUMENTOS_INVALIDOS` ofreciendo un asesor.

## Funciones agregadas
- **`cancelar_cita(cita_id)`:** cancela solo con 24 h o más de anticipación, medidas contra `AHORA`
  (24 h exactas sí se permite). Con menos tiempo no cancela y responde que debe atenderlo una
  persona. Una cita inexistente o ya cancelada devuelve error. La cita cancelada se conserva con
  estado `cancelada` y su horario queda libre.
- **`buscar_informacion(consulta)`:** devuelve hasta 3 fragmentos de `docs/` con su fuente. Sin
  coincidencias devuelve una lista vacía y un mensaje que indica no inventar.
- **Guardarraíl de entrada:** rechaza mensajes vacíos (solo espacios cuenta como vacío), de más de
  500 caracteres, y los que contienen frases típicas de prompt injection (lista en español e
  inglés, sin distinguir mayúsculas ni tildes). Se ejecuta antes del modelo, así que un rechazo no
  gasta ninguna llamada.

## Decisiones
- **Las reglas van en el código, no en el prompt.** El `SYSTEM` orienta al modelo, pero las reglas de
  las 24 h y la doble reserva se validan en `herramientas.py`, que es lo único que se garantiza.
- **RAG sin embeddings.** Son tres archivos cortos: una búsqueda por palabras (minúsculas, sin
  tildes, sin palabras vacías, plural simplificado) no necesita clave ni servicio externo y es
  determinista en las pruebas. Si los documentos crecen, se cambia `rag.buscar` por embeddings sin
  tocar a quien la llama.
- **La política de 24 h está en dos sitios** (`docs/politicas.md` para el paciente, y
  `HORAS_MINIMAS_CANCELACION` en el código). Si cambia, hay que actualizar ambos.
- **Módulos pequeños y separados** (`rag.py`, `guardarrailes.py`) para que `agente.py` y
  `herramientas.py` no crezcan.
- **Hora fija `AHORA`** en vez de `datetime.now()`, para que las pruebas sean repetibles.

## Limitaciones
- **Prompt injection:** el filtro solo detecta frases literales de una lista. No detecta variantes
  reformuladas, en otros idiomas o codificadas. Es suficiente para una demo; en producción se
  complementa con un clasificador y permisos mínimos en las herramientas.
- **Búsqueda de `docs/`:** no entiende sinónimos ("precio" no encuentra "cuesta") y los documentos se
  cargan una vez por ejecución (hay que reiniciar si se editan).
- **Validación de argumentos solo de forma:** se revisan faltantes, sobrantes, tipo y vacíos, no el contenido (una fecha imposible llega a `agendar_cita`). El reintento depende de que el modelo obedezca la instrucción de no inventar datos.
- **`agendar_cita` no valida** formato de fecha y hora, fechas pasadas ni pacientes vacíos.
- **Datos en memoria:** se pierden al cerrar el programa. El ID `C{len(CITAS)+1}` solo es seguro
  mientras no se borren citas (cancelar no borra).
- **Una sola conversación sin memoria:** cada mensaje del chat se procesa de forma independiente.

## Qué haría después
1. Validar fecha, hora y paciente en `agendar_cita`.
2. Reemplazar la búsqueda por embeddings si crecen los documentos.
3. Guardar las citas en una base de datos y mantener el historial entre mensajes.

## Cómo usé la IA
Usé un asistente de IA (Kiro) para revisar el proyecto y documentar los puntos de cambio, y para
generar el código de `cancelar_cita`, `buscar_informacion`, la validación de doble reserva, los
guardarraíles y sus pruebas. Cada cambio se contrastó con el comportamiento esperado del enunciado y
con las pruebas (`python -m pytest -q`).

