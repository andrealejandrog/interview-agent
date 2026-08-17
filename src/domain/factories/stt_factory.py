"""
STTFactory: mismo patrón que LLMFactory, para Speech-to-Text.

Para entrevistas en inglés, Deepgram Nova 3 con language="en" da mejor
precisión que dejarlo en auto-detect — el candidato ya sabe que va a
hablar en inglés, así que no perdemos tiempo detectando idioma.
"""

from livekit.plugins import deepgram, elevenlabs

_BUILDERS = {
    "deepgram_nova_3": lambda lang: deepgram.STT(model="nova-3", language=lang),
    "elevenlabs_scribe_v2_realtime": lambda lang: elevenlabs.STT(language=lang),
}

DEFAULT_STT = "deepgram_nova_3"


class STTFactory:
    @staticmethod
    def create(stt_override: str | None, language: str = "en"):
        key = stt_override or DEFAULT_STT
        builder = _BUILDERS.get(key)
        if builder is None:
            raise ValueError(
                f"STT '{key}' no reconocido. Opciones válidas: {list(_BUILDERS)}"
            )
        return builder(language)
