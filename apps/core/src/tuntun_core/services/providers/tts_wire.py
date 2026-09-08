"""Single source of truth for the bounded OpenAI TTS wire request."""

from __future__ import annotations

from unicodedata import normalize

from tuntun_contracts.base import canonical_mapping_bytes

_MODEL = "tts-1"
_VOICE = "alloy"
_RESPONSE_FORMAT = "pcm"


def build_openai_tts_wire_request(
    *,
    text: str,
    model: str,
) -> tuple[dict[str, str], bytes]:
    if (
        type(text) is not str
        or text != normalize("NFC", text)
        or not 1 <= len(text) <= 4_096
        or type(model) is not str
        or model != _MODEL
    ):
        raise ValueError("openai_tts_wire_request_invalid")
    request = {
        "input": text,
        "model": model,
        "response_format": _RESPONSE_FORMAT,
        "voice": _VOICE,
    }
    return request, canonical_mapping_bytes(request)
