"""
Entry point. Corré esto con `python src/agent.py console` para probar local
(modo consola, sin SIP), o `python src/agent.py start` para que se registre
como worker en LiveKit Cloud.

Este archivo es el ÚNICO lugar donde domain/ e infrastructure/ se juntan.
Fijate que arma los callbacks (on_score_recorded, on_transcript_chunk) acá
mismo y se los inyecta al agente -- domain/ nunca importa asyncpg ni sabe
que existe Postgres.
"""

import os
from functools import partial

from dotenv import load_dotenv
from livekit.agents import AgentServer, AgentSession, JobContext, JobProcess, cli
from livekit.plugins import silero

from src.domain.entities.interview_context import InterviewContext, InterviewType
from src.domain.factories.agent_factory import AgentFactory
from src.domain.factories.llm_factory import LLMFactory
from src.domain.factories.stt_factory import STTFactory
from src.domain.factories.tts_factory import TTSFactory
from src.domain.services.scoring_service import aggregate_overall_score
from src.infrastructure.db_client import DBClient
from src.infrastructure.file_loader import FileLoader
from src.infrastructure.request_validator import RequestValidator

load_dotenv(".env.local")

server = AgentServer()


def prewarm(proc: JobProcess):
    """Corre una sola vez por worker -- ver el diagrama de la fase 1."""
    proc.userdata["vad"] = silero.VAD.load()
    proc.userdata["db_client"] = DBClient(dsn=os.environ["DATABASE_URL"])


server.setup_fnc = prewarm


@server.rtc_session(agent_name="interview-agent")
async def entrypoint(ctx: JobContext):
    """Corre una vez por cada llamada -- ver la fase 2 del diagrama."""

    await ctx.connect()
    participant = await ctx.wait_for_participant()
    attributes = participant.attributes

    # 1. Validar que traiga todo lo requerido antes de gastar tiempo en nada mas
    RequestValidator.validate(attributes)

    # 2. Construir el InterviewContext de dominio a partir de los attributes crudos
    context = InterviewContext(
        candidate_id=attributes["candidate_id"],
        position_id=attributes["position_id"],
        organization_id=attributes["organization_id"],
        interview_type=InterviewType(attributes["interview_type"]),
        candidate_name=attributes.get("candidate_name"),
        llm_override=attributes.get("llm"),
        stt_override=attributes.get("stt"),
        tts_override=attributes.get("tts"),
        voice_id_override=attributes.get("voice_id"),
        job_id=attributes.get("job_id"),
    )

    # 3. db_client viene de proc.userdata -- ya conectado (o lo conectamos si es la primera vez)
    db_client: DBClient = ctx.proc.userdata["db_client"]
    if db_client._pool is None:
        await db_client.connect()

    # 4. Cargar la rubrica real desde Postgres, ya validada
    rubric = await db_client.get_rubric(context.position_id)

    # 5. Crear la sesion en la DB -- esto nos da el session_id que usan los callbacks
    session_id = await db_client.create_session(
        position_id=context.position_id,
        candidate_id=context.candidate_id,
        organization_id=context.organization_id,
        room_name=ctx.room.name,
    )

    # 6. Renderizar el prompt: cargar el .md + inyectar el bloque de criterio + datos del candidato
    raw_prompt = FileLoader.load_prompt(context.interview_type.value)
    instructions = FileLoader.render(
        raw_prompt,
        {
            "candidate_name": context.candidate_name or "the candidate",
            "organization_name": attributes.get("organization_name", "the company"),
            "criteria": rubric.to_prompt_block(),
        },
    )

    # 7. Armar el callback de scoring -- esto es lo que se inyecta a la tool del agente
    on_score_recorded = partial(db_client.record_score, session_id)

    # 8. Instanciar el agente correcto via factory, ya con todo lo que necesita
    assistant = AgentFactory.create(
        interview_type=context.interview_type,
        instructions=instructions,
        rubric=rubric,
        on_score_recorded=on_score_recorded,
    )

    # 9. Armar STT/LLM/TTS via factories, respetando overrides de attributes
    session = AgentSession(
        vad=ctx.proc.userdata["vad"],
        stt=STTFactory.create(context.stt_override, language=context.language),
        llm=LLMFactory.create(context.llm_override),
        tts=TTSFactory.create(context.tts_override, context.voice_id_override),
    )

    # 10. Guardar cada turno de transcript conforme va ocurriendo (no solo al final)
    @session.on("conversation_item_added")
    def _on_item(event):
        ctx.create_task(
            db_client.append_transcript(session_id, event.item.role, event.item.text_content)
        )

    await session.start(agent=assistant, room=ctx.room, participant=participant)

    # 11. Cuando la sesion termina (candidato cuelga), la ejecucion vuelve aca.
    #     Agregamos los scores parciales (con fallback para criterios como
    #     experiencia_relevante, ver scoring_service.py) y cerramos la sesion.
    #     El "summary" con una segunda pasada de Claude sobre el transcript
    #     completo todavia queda pendiente -- por ahora va vacio.
    recorded_scores = await db_client.get_scores(session_id)
    overall_score = aggregate_overall_score(rubric, recorded_scores)
    await db_client.close_session(session_id, overall_score=overall_score, summary="")


if __name__ == "__main__":
    cli.run_app(server)
