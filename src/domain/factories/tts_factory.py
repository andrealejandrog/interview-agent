"""
TTSFactory: mismo patrón, para Text-to-Speech.

voice_id_override permite pisar la voz específica sin cambiar de proveedor
(ej. usar una voz distinta de ElevenLabs para entrevistas técnicas vs
screening de inglés), igual que voice_id en collections-agent.
"""

from livekit.plugins import cartesia, elevenlabs

DEFAULT_VOICE_ID = "cgSgspJ2msm6clMCkdW9"  # voz neutral en inglés, ElevenLabs

_BUILDERS = {
    "elevenlabs_eleven_flash_v2_5": lambda voice_id: elevenlabs.TTS(
        voice_id=voice_id, model="eleven_flash_v2_5"
    ),
    "cartesia_sonic_3": lambda voice_id: cartesia.TTS(voice=voice_id),
}

DEFAULT_TTS = "elevenlabs_eleven_flash_v2_5"


class TTSFactory:
    @staticmethod
    def create(tts_override: str | None, voice_id_override: str | None = None):
        key = tts_override or DEFAULT_TTS
        builder = _BUILDERS.get(key)
        if builder is None:
            raise ValueError(
                f"TTS '{key}' no reconocido. Opciones válidas: {list(_BUILDERS)}"
            )
        voice_id = voice_id_override or DEFAULT_VOICE_ID
        return builder(voice_id)
