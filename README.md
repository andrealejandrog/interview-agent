# interview-agent

Agente de voz que conduce entrevistas en tiempo real y evalúa a cada candidato contra un criterio configurable por posición — sin que ese criterio esté hardcodeado en ningún lugar del código.

Construido con [LiveKit Agents](https://docs.livekit.io/agents/) para el pipeline de voz (STT → LLM → TTS) y Claude como el modelo que conduce la conversación y aplica el scoring.

---

## Por qué existe esto

Las entrevistas de screening (de inglés, técnicas, lo que sea) son repetitivas para quien las hace y su calidad varía según quién entrevistó ese día. La idea acá es separar dos cosas que normalmente están mezcladas:

1. **El criterio de evaluación** — qué se evalúa y cómo se pondera, que define cada empresa/vacante.
2. **El mecanismo de entrevista** — cómo se conduce la conversación, cómo se puntúa en tiempo real, y cómo se persiste el resultado.

El código nunca sabe de antemano *qué* va a evaluar — lo carga en tiempo de ejecución desde la base de datos. Eso es lo que permite que el mismo agente sirva para cualquier empresa o posición, con solo cambiar la configuración.

---

## Arquitectura

Clean architecture: las capas internas (`domain/`) no conocen a las externas (`infrastructure/`). `domain/` no importa `asyncpg` ni sabe que existe Postgres; `infrastructure/` no toma decisiones de negocio. El único lugar donde ambas se juntan es `agent.py`.

```mermaid
flowchart TB
    subgraph domain["domain/ — reglas de negocio puras"]
        entities["entities/<br/>InterviewContext · EvaluationRubric"]
        agents["agents/<br/>EnglishScreeningAgent"]
        factories["factories/<br/>AgentFactory · LLM/STT/TTSFactory"]
        services["services/<br/>scoring_service"]
    end

    subgraph infra["infrastructure/ — conecta con el mundo exterior"]
        validator["request_validator.py"]
        loader["file_loader.py"]
        db["db_client.py (Postgres)"]
        prompts["prompts/*.md"]
    end

    entry["agent.py — entry point<br/>único lugar donde domain e infrastructure se conocen"]

    entry --> domain
    entry --> infra
```

**Regla que se sigue en todo el repo:** si un archivo dentro de `domain/` necesita hacer algo externo (guardar un score, leer un archivo), no lo hace directo — recibe un **callback inyectado** desde `agent.py`. Ver `EnglishScreeningAgent.record_criterion_score`: la tool nunca sabe si el destino final es Postgres, un webhook, o un archivo de texto.

---

## Ciclo de vida de una llamada

```mermaid
sequenceDiagram
    participant W as Worker (LiveKit)
    participant C as Candidato
    participant A as Agent (Claude)
    participant DB as Postgres

    Note over W: prewarm() — corre una sola vez al arrancar el worker
    W->>W: Carga VAD + conexión a DB

    C->>W: Se conecta a la room
    W->>DB: get_rubric(position_id)
    DB-->>W: EvaluationRubric
    W->>DB: create_session(...)
    DB-->>W: session_id

    loop Conversación
        C->>A: Responde una pregunta
        A->>A: Evalúa si tiene señal suficiente
        A->>DB: record_criterion_score(key, score, reasoning)
        A->>DB: append_transcript(turno)
    end

    C--)W: Cuelga
    W->>DB: get_scores(session_id)
    W->>W: aggregate_overall_score() — ponderado por weight
    W->>DB: close_session(overall_score, summary)
```

---

## Estructura del repo

```
interview-agent/
├── src/
│   ├── agent.py                              # entry point — arma todo
│   ├── domain/
│   │   ├── entities/
│   │   │   ├── interview_context.py          # datos de una entrevista puntual
│   │   │   └── evaluation_rubric.py          # el criterio, con pesos por item
│   │   ├── agents/
│   │   │   └── english_screening_agent.py    # comportamiento conversacional + tool de scoring
│   │   ├── factories/
│   │   │   ├── agent_factory.py              # elige la clase de Agent según interview_type
│   │   │   ├── llm_factory.py                # Claude por default, overridable
│   │   │   ├── stt_factory.py                # Deepgram por default
│   │   │   └── tts_factory.py                # ElevenLabs por default
│   │   └── services/
│   │       └── scoring_service.py            # agregación ponderada del score final
│   └── infrastructure/
│       ├── request_validator.py              # valida participant.attributes
│       ├── file_loader.py                    # carga y renderiza los prompts .md
│       ├── db_client.py                      # toda la conversación con Postgres
│       └── prompts/english_screening/
│           └── default.md
└── tests/
```

---

## Decisiones de diseño (y por qué)

| Decisión | Razón |
|---|---|
| El criterio vive en la DB, no en código | Multi-tenant real: cada empresa/vacante define su propia rúbrica sin tocar el repo |
| Scoring progresivo *durante* la llamada, no solo al final | Si la llamada se corta a medias, no se pierde toda la evaluación |
| Callbacks inyectados en vez de imports directos | `domain/` sigue siendo testeable y agnóstico de infraestructura |
| `aggregate_overall_score` tira error si falta un score sin fallback | Preferimos que una entrevista incompleta falle visible, no que se esconda con un número inventado |
| `FALLBACK_SCORES` explícito para `experiencia_relevante` | Screening de voz no da buena señal de experiencia real (eso sale de un CV) — se deja un valor neutral (5/10) marcado como placeholder temporal, no como solución definitiva |

---

## Stack

| Capa | Tecnología |
|---|---|
| Orquestación de voz | LiveKit Agents (Python) |
| LLM | Claude (Anthropic) |
| STT | Deepgram Nova 3 |
| TTS | ElevenLabs |
| Base de datos | PostgreSQL (`asyncpg`) |

---

## Estado actual

- [x] Entidades de dominio (`InterviewContext`, `EvaluationRubric`)
- [x] `EnglishScreeningAgent` con tool de scoring
- [x] Factories (LLM/STT/TTS/Agent)
- [x] `db_client.py` — rúbrica, scores progresivos, transcript, sesión
- [x] `scoring_service.py` — agregación ponderada
- [x] `agent.py` — entry point completo
- [ ] `pyproject.toml` + `.env.example`
- [ ] Schema SQL de Postgres (`positions`, `interview_sessions`, `evaluation_scores`, `transcripts`)
- [ ] Segunda pasada de Claude sobre el transcript completo (resumen ejecutivo al cerrar sesión)
- [ ] Límite duro de duración/preguntas por entrevista
- [ ] Tests

---

## Correr local

```bash
uv sync
cp .env.example .env.local   # completar credenciales
uv run src/agent.py console  # modo consola, sin SIP — para probar la conversación directo
```

_(pendiente: `pyproject.toml` — ver Estado actual)_
