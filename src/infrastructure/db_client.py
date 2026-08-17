"""
DBClient: la infraestructura que conecta el dominio con Postgres.

Esta es la contraparte de webhook_client.py / transcript_client.py en
collections-agent, pero en vez de mandar a un webhook + S3, escribe
directo a Postgres -- porque acá SÍ vamos a querer consultar resultados
por empresa/vacante desde un dashboard, no solo archivar.

Nadie en domain/ importa este archivo directamente. domain/ solo conoce
callbacks (funciones), y quien arma esos callbacks con una conexión real
a la base de datos es AgentFactory / agent.py -- ver el "inyectado" que
mencionamos en EnglishScreeningAgent.
"""

import asyncpg

from src.domain.entities.evaluation_rubric import EvaluationRubric, RubricCriterion


class DBClient:
    def __init__(self, dsn: str):
        self._dsn = dsn
        self._pool: asyncpg.Pool | None = None

    async def connect(self) -> None:
        self._pool = await asyncpg.create_pool(self._dsn, min_size=1, max_size=5)

    async def close(self) -> None:
        if self._pool:
            await self._pool.close()

    # -- lectura: cargar la rubrica de la posicion antes de arrancar la entrevista --

    async def get_rubric(self, position_id: str) -> EvaluationRubric:
        row = await self._pool.fetchrow(
            "SELECT criteria_json, scale_min, scale_max FROM positions WHERE id = $1",
            position_id,
        )
        if row is None:
            raise ValueError(f"No existe la posicion {position_id}")

        criteria = [
            RubricCriterion(
                key=c["key"],
                label=c["label"],
                weight=c["weight"],
                description=c.get("description"),
            )
            for c in row["criteria_json"]
        ]
        rubric = EvaluationRubric(
            position_id=position_id,
            criteria=criteria,
            scale_min=row["scale_min"],
            scale_max=row["scale_max"],
        )
        rubric.validate()
        return rubric

    # -- escritura progresiva: un score a la vez, durante la llamada --

    async def record_score(
        self, session_id: str, criterion_key: str, score: int, reasoning: str
    ) -> None:
        await self._pool.execute(
            """
            INSERT INTO evaluation_scores (session_id, criterion_key, score, reasoning, recorded_at)
            VALUES ($1, $2, $3, $4, now())
            ON CONFLICT (session_id, criterion_key)
            DO UPDATE SET score = $3, reasoning = $4, recorded_at = now()
            """,
            session_id,
            criterion_key,
            score,
            reasoning,
        )

    # -- escritura progresiva: cada turno de transcript, conforme avanza la llamada --

    async def append_transcript(self, session_id: str, speaker: str, text: str) -> None:
        await self._pool.execute(
            """
            INSERT INTO transcripts (session_id, speaker, text, spoken_at)
            VALUES ($1, $2, $3, now())
            """,
            session_id,
            speaker,
            text,
        )

    # -- lectura: traer los scores parciales para poder agregarlos al cerrar --

    async def get_scores(self, session_id: str) -> dict[str, int]:
        rows = await self._pool.fetch(
            "SELECT criterion_key, score FROM evaluation_scores WHERE session_id = $1",
            session_id,
        )
        return {row["criterion_key"]: row["score"] for row in rows}

    # -- cierre: crear la sesion al inicio y cerrarla al final --

    async def create_session(
        self, position_id: str, candidate_id: str, organization_id: str, room_name: str
    ) -> str:
        row = await self._pool.fetchrow(
            """
            INSERT INTO interview_sessions
                (position_id, candidate_id, organization_id, room_name, status, started_at)
            VALUES ($1, $2, $3, $4, 'in_progress', now())
            RETURNING id
            """,
            position_id,
            candidate_id,
            organization_id,
            room_name,
        )
        return str(row["id"])

    async def close_session(self, session_id: str, overall_score: float, summary: str) -> None:
        await self._pool.execute(
            """
            UPDATE interview_sessions
            SET status = 'completed', ended_at = now(),
                overall_score = $2, summary = $3
            WHERE id = $1
            """,
            session_id,
            overall_score,
            summary,
        )
