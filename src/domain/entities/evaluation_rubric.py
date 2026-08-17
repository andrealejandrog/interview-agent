"""
EvaluationRubric: el "criterio" que cada empresa/vacante define para evaluar
candidatos. Esto es lo que hace que el agente sea genérico — no evalúa según
reglas hardcodeadas, sino según lo que llega en participant.attributes o se
carga desde la base de datos al inicio de la sesión.

Ejemplo de forma real (lo que persistís en Postgres, columna criteria_json):

{
  "criteria": [
    {"key": "nivel_ingles", "label": "Nivel de inglés", "weight": 0.4},
    {"key": "claridad_comunicacion", "label": "Claridad al comunicar", "weight": 0.3},
    {"key": "experiencia_relevante", "label": "Experiencia relevante", "weight": 0.3}
  ],
  "scale": {"min": 1, "max": 10}
}
"""

from dataclasses import dataclass


@dataclass
class RubricCriterion:
    key: str  # identificador estable, ej "nivel_ingles" — se usa como key en el JSON de scores
    label: str  # texto humano, ej "Nivel de inglés"
    weight: float  # 0..1, la suma de todos los weights de una rúbrica debe dar 1.0
    description: str | None = None  # contexto extra para el LLM al momento de puntuar


@dataclass
class EvaluationRubric:
    position_id: str
    criteria: list[RubricCriterion]
    scale_min: int = 1
    scale_max: int = 10

    def validate(self) -> None:
        """
        Se llama al cargar la rúbrica, antes de arrancar la entrevista.
        Fallar rápido acá es mejor que descubrir a mitad de la llamada que
        la rúbrica está mal configurada.
        """
        if not self.criteria:
            raise ValueError(f"Rúbrica vacía para position_id={self.position_id}")

        total_weight = sum(c.weight for c in self.criteria)
        if not (0.99 <= total_weight <= 1.01):  # tolerancia por floats
            raise ValueError(
                f"Los weights de la rúbrica deben sumar 1.0, suman {total_weight}"
            )

    def to_prompt_block(self) -> str:
        """
        Genera el bloque de texto que se inyecta en el prompt del agente,
        para que el LLM sepa exactamente qué debe evaluar y cómo puntuarlo.
        Esto es lo que reemplaza el placeholder {criteria} en los .md de prompts.
        """
        lines = [f"Evalúa al candidato en una escala de {self.scale_min} a {self.scale_max} en:"]
        for c in self.criteria:
            extra = f" — {c.description}" if c.description else ""
            lines.append(f"- {c.label} (peso {c.weight}){extra}")
        return "\n".join(lines)
