"""
InterviewContext: los datos de una entrevista puntual, extraídos de
participant.attributes al momento en que el candidato entra a la room.

Es el equivalente directo a CallContext en collections-agent, pero en vez de
datos de cobranza (loan_id, amount, due_date) carga los datos de una entrevista.

No importa nada de LiveKit acá — es una clase de dominio pura.
"""

from dataclasses import dataclass, field
from enum import Enum


class InterviewType(str, Enum):
    """Equivalente a agent_type en collections-agent (presta_b0, vana_pay_b0...)."""

    ENGLISH_SCREENING = "english_screening"
    TECHNICAL_SCREENING = "technical_screening"
    # se agregan nuevos tipos acá conforme el negocio lo pida


@dataclass
class InterviewContext:
    """
    Se construye una sola vez por llamada, a partir de participant.attributes.
    Es inmutable en la práctica: se llena al inicio y se lee durante toda la sesión.
    """

    # -- requeridos, vienen siempre en attributes --
    candidate_id: str
    position_id: str
    organization_id: str
    interview_type: InterviewType

    # -- opcionales / con default --
    candidate_name: str | None = None
    language: str = "en"

    # overrides opcionales (mismo patrón que collections-agent: llm, stt, tts, voice_id)
    llm_override: str | None = None
    stt_override: str | None = None
    tts_override: str | None = None
    voice_id_override: str | None = None

    # metadata de job/retry, igual que en collections-agent
    job_id: str | None = None
    retry_count: int = 0

    def to_dict(self) -> dict:
        """Lo que se manda al webhook/DB al cerrar la sesión."""
        return {
            "candidate_id": self.candidate_id,
            "position_id": self.position_id,
            "organization_id": self.organization_id,
            "interview_type": self.interview_type.value,
            "candidate_name": self.candidate_name,
            "language": self.language,
            "job_id": self.job_id,
            "retry_count": self.retry_count,
        }
