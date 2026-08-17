"""
LLMFactory: decide qué LLM instanciar.

Por default usa Claude (nuestro caso de uso principal), pero respeta el
override que venga en participant.attributes["llm"] — mismo patrón que
collections-agent, para poder hacer A/B testing entre modelos sin
redeployar el agente.
"""

from livekit.plugins import anthropic, google, openai

DEFAULT_MODEL = "claude-sonnet-4-6"

# Mapeo de nombre corto (el que viene en attributes) -> función que construye el plugin.
# Agregar un modelo nuevo es agregar una línea acá, nada más.
_BUILDERS = {
    "claude": lambda: anthropic.LLM(model=DEFAULT_MODEL),
    "claude_haiku": lambda: anthropic.LLM(model="claude-haiku-4-5"),
    "gemini_2.5_flash": lambda: google.LLM(model="gemini-2.5-flash"),
    "gpt_4.1": lambda: openai.LLM(model="gpt-4.1"),
}


class LLMFactory:
    @staticmethod
    def create(llm_override: str | None):
        """
        llm_override viene de InterviewContext.llm_override (leído de attributes).
        Si no viene nada, usamos Claude por default.
        """
        key = llm_override or "claude"
        builder = _BUILDERS.get(key)
        if builder is None:
            raise ValueError(
                f"LLM '{key}' no reconocido. Opciones válidas: {list(_BUILDERS)}"
            )
        return builder()
