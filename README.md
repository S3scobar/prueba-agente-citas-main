# Prueba técnica · Agente de citas

**Duración:** 60 minutos · **Lenguaje:** Python · **IA:** permitida. Debes poder explicar cada decisión.

La clínica dental **Sonrisa** (ficticia) tiene un agente que consulta y agenda citas. Funciona, pero está incompleto. Tu trabajo es corregirlo y ampliarlo.

## Preparación

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q            # al empezar: 1 prueba falla, es esperado
python agente.py               # chat
```

No necesitas clave de API. Sin `ANTHROPIC_API_KEY`, el chat usa un **modelo simulado** que reconoce palabras clave (`modelo.py`). Con la clave usa el modelo real. No tienes que modificar `modelo.py`.

Mensajes para probar: `¿cómo está la cita C1?` · `agenda una cita para Ana el 2026-12-28 a las 10:00`

## Tareas

### 1. Corrige dos problemas reportados

- **Doble reserva:** se pueden agendar dos pacientes en la misma fecha y hora.
- **Costo sin control:** en una conversación, el modelo pidió la misma herramienta una y otra vez, y el agente nunca se detuvo.

### 2. Agrega la herramienta `cancelar_cita(cita_id)`

- Solo se cancela con **24 horas o más** de anticipación. Usa `AHORA`, en `herramientas.py`, como hora actual.
- Si faltan menos de 24 horas, no se cancela y se indica que debe atenderlo una persona.
- Una cita inexistente o ya cancelada devuelve un error.
- Una cita cancelada **libera su horario**.

### 3. Agrega RAG con la herramienta `buscar_informacion(consulta)`

- Debe responder dudas usando los archivos de `docs/`.
- Si no hay información relevante, no debe inventar.
- Puedes usar embeddings reales o una búsqueda simple en memoria. Explica qué elegiste y por qué.

### 4. Pruebas y README

- Agrega pruebas para lo que construyas. No deben llamar al modelo real.
- Reemplaza este README por el de tu solución: cómo correrla, cómo funciona, decisiones, limitaciones y cómo usaste la IA.

### Opcional, si te sobra tiempo

- Un guardarraíl de entrada (mensajes vacíos, muy largos o con prompt injection).

## Entrega

Sube tu solución a un repositorio de GitHub y comparte el enlace. Después la sustentas durante unos 15 minutos.

## Qué valoramos

1. Que funcione y que puedas explicarlo.
2. Que las reglas importantes estén en el lugar correcto.
3. Manejo de errores y casos límite.
4. Código simple. Preferimos algo pequeño y claro a algo grande.
5. Commits y README claros.

Si no alcanzas a terminar, entrega lo que tengas y escribe qué harías después.
