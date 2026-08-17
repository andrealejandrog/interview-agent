"""
scoring_service: la pieza de domain/services/ que faltaba (paso 11 de agent.py).

Dos responsabilidades:
1. aggregate_overall_score -- matemática simple, sin LLM: junta los scores
   parciales que la tool fue guardando durante la llamada y los pondera
   según el weight de cada criterio en la rúbrica.
2. FALLBACK_SCORES -- criterios que TODAVÍA no tienen una forma confiable
   de evaluarse solo con la conversación de voz. Por ahora el único caso
   es "experiencia_relevante": una entrevista de screening de inglés no da
   suficiente señal sobre experiencia real (eso normalmente sale del CV,
   no de la llamada) -- así que en vez de dejar que Claude improvise un
   número sin buena base, lo fijamos en 5/10 (punto medio, neutral) hasta
   que se decida de dónde sale ese dato de verdad (¿del ATS? ¿de otro
   agente que lea el CV?).

   TODO: sacar "experiencia_relevante" de acá en cuanto se resuelva esa
   fuente de datos -- esto es un placeholder explícito, no la solución final.
"""

from src.domain.entities.evaluation_rubric import EvaluationRubric

FALLBACK_SCORES: dict[str, int] = {
    "experiencia_relevante": 5,
}


def aggregate_overall_score(
    rubric: EvaluationRubric, recorded_scores: dict[str, int]
) -> float:
    """
    recorded_scores: {criterion_key: score} -- lo que ya está guardado en
    evaluation_scores para esta sesión, tal como lo fue llenando la tool
    record_criterion_score durante la llamada.

    Si un criterio de la rúbrica no tiene score registrado, usamos su
    fallback si existe (ver FALLBACK_SCORES); si no tiene fallback, es un
    error real -- significa que la entrevista terminó sin cubrir ese
    criterio y hay que decidir qué hacer (¿nota mínima? ¿marcar la sesión
    como incompleta?). Por ahora lo dejamos explícito con una excepción
    en vez de esconder el problema con un default silencioso.
    """
    weighted_sum = 0.0

    for criterion in rubric.criteria:
        score = recorded_scores.get(criterion.key)

        if score is None:
            score = FALLBACK_SCORES.get(criterion.key)
            if score is None:
                raise ValueError(
                    f"Falta el score de '{criterion.key}' y no tiene fallback definido. "
                    f"La entrevista terminó sin cubrir este criterio."
                )

        weighted_sum += score * criterion.weight

    return round(weighted_sum, 2)
