"""
AgentFactory: el switch central. Recibe el InterviewContext + la rúbrica ya
cargada + el prompt ya renderizado, y arma la instancia concreta de Agent
correcta según interview_type.

Cuando agreguen un tipo de entrevista nuevo (ej. TECHNICAL_SCREENING), este
es el ÚNICO lugar de domain/ que se toca para registrarlo -- junto con crear
la clase nueva en domain/agents/.
"""

from src.domain.entities.evaluation_rubric import EvaluationRubric
from src.domain.entities.interview_context import InterviewType
from src.domain.agents.english_screening_agent import EnglishScreeningAgent

_AGENT_CLASSES = {
    InterviewType.ENGLISH_SCREENING: EnglishScreeningAgent,
    # InterviewType.TECHNICAL_SCREENING: TechnicalScreeningAgent,  # se agrega cuando exista
}


class AgentFactory:
    @staticmethod
    def create(
        interview_type: InterviewType,
        instructions: str,
        rubric: EvaluationRubric,
        on_score_recorded,
    ):
        agent_class = _AGENT_CLASSES.get(interview_type)
        if agent_class is None:
            raise ValueError(f"No hay Agent registrado para interview_type={interview_type}")

        return agent_class(
            instructions=instructions,
            rubric=rubric,
            on_score_recorded=on_score_recorded,
        )
