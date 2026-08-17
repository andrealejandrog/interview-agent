"""
EnglishScreeningAgent: agente conversacional para entrevistas de screening
de inglés. Hereda de Agent (LiveKit), que es lo que le da la capacidad de
recibir turnos de conversación y responder.

La pieza clave acá es record_criterion_score: una function tool que el LLM
puede llamar DURANTE la conversación, no solo al final. Esto es lo que
permite guardado progresivo (ver la decisión híbrida que hablamos antes:
transcript progresivo + evaluación final).
"""

from livekit.agents import Agent, function_tool

from src.domain.entities.evaluation_rubric import EvaluationRubric


class EnglishScreeningAgent(Agent):
    def __init__(self, instructions: str, rubric: EvaluationRubric, on_score_recorded):
        """
        instructions: el prompt ya renderizado (con el criterio inyectado vía
                       EvaluationRubric.to_prompt_block(), ver file_loader.py)
        rubric:        la rúbrica activa, para validar que el LLM solo puntúe
                       criterios que realmente existen
        on_score_recorded: callback que persiste el score — se lo inyecta
                       quien construye el agente (ver AgentFactory), así esta
                       clase no sabe si el destino final es Postgres, un
                       webhook, o un archivo. Eso es infraestructura.
        """
        super().__init__(instructions=instructions)
        self._rubric = rubric
        self._on_score_recorded = on_score_recorded
        self._valid_keys = {c.key for c in rubric.criteria}

    @function_tool
    async def record_criterion_score(self, criterion_key: str, score: int, reasoning: str):
        """
        Llamá esta tool cada vez que tengas suficiente información de la
        respuesta del candidato para puntuar UNO de los criterios de la
        rúbrica. No esperes a que termine toda la entrevista — registrá el
        score apenas lo tengas claro, y podés actualizarlo después si el
        candidato da más contexto relevante más adelante.

        criterion_key: debe ser exactamente una de las keys de la rúbrica
        score: número entero dentro de la escala definida en la rúbrica
        reasoning: una frase corta explicando por qué ese puntaje
        """
        if criterion_key not in self._valid_keys:
            return f"Error: '{criterion_key}' no es un criterio válido de esta rúbrica."

        if not (self._rubric.scale_min <= score <= self._rubric.scale_max):
            return (
                f"Error: score fuera de escala "
                f"({self._rubric.scale_min}-{self._rubric.scale_max})."
            )

        await self._on_score_recorded(criterion_key, score, reasoning)
        return "Score registrado."
