"""
RequestValidator: falla rápido si participant.attributes viene incompleto.

Mismo rol que en collections-agent: si esto no valida, preferimos cortar la
llamada con un error claro en logs, antes que dejar que el agente arranque
una entrevista con datos a medias (ej. sin saber qué rúbrica usar).
"""

REQUIRED_FIELDS = {
    "english_screening": ["candidate_id", "position_id", "organization_id"],
    "technical_screening": ["candidate_id", "position_id", "organization_id"],
}


class RequestValidator:
    @staticmethod
    def validate(attributes: dict) -> None:
        interview_type = attributes.get("interview_type")
        if interview_type not in REQUIRED_FIELDS:
            raise ValueError(
                f"interview_type '{interview_type}' no reconocido o ausente. "
                f"Tipos válidos: {list(REQUIRED_FIELDS)}"
            )

        required = REQUIRED_FIELDS[interview_type]
        missing = [field for field in required if not attributes.get(field)]
        if missing:
            raise ValueError(
                f"Faltan campos requeridos en participant.attributes: {missing}"
            )
