"""
FileLoader: carga el prompt .md correspondiente al interview_type y
sustituye los placeholders {campo} -- igual que en collections-agent, donde
FileLoader.replace(prompt, attributes) rellena {client_name}, {amount}, etc.

La diferencia acá es que el placeholder más importante, {criteria}, no sale
de attributes sino que se genera dinámicamente desde la EvaluationRubric
(ver evaluation_rubric.py -> to_prompt_block()).
"""

from pathlib import Path

PROMPTS_DIR = Path(__file__).parent / "prompts"


class FileLoader:
    @staticmethod
    def load_prompt(interview_type: str, variant: str = "default") -> str:
        path = PROMPTS_DIR / interview_type / f"{variant}.md"
        if not path.exists():
            raise FileNotFoundError(f"No existe el prompt: {path}")
        return path.read_text(encoding="utf-8")

    @staticmethod
    def render(prompt: str, values: dict) -> str:
        """
        Sustitución simple de {placeholder}. Si falta algún valor, tira
        KeyError con el nombre exacto del placeholder faltante -- mejor
        fallar acá, antes de la llamada, que mandarle a Claude un prompt
        con literalmente el texto "{candidate_name}" sin reemplazar.
        """
        try:
            return prompt.format(**values)
        except KeyError as e:
            raise KeyError(f"Falta el placeholder {e} al renderizar el prompt") from e
