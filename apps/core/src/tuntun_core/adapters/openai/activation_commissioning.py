from __future__ import annotations

import base64
import hashlib
import inspect
from io import BytesIO
from typing import Any

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    OpenAIProviderProbeCapture,
    OpenAISpeechActivationCommissioningGateway,
    OpenAISpeechActivationPolicySnapshot,
    OpenAISpeechActivationProviderResponse,
    require_openai_activation_stt_response,
    require_openai_activation_tts_pcm,
)
from tuntun_core.services.providers.tts_wire import build_openai_tts_wire_request

from .transcribe import _build_pcm16_mono_wav

_STT_TIMEOUT_SECONDS = 30.0
_TTS_TIMEOUT_SECONDS = 30.0
_MAX_STT_RESPONSE_BYTES = 1_048_576
_MAX_TTS_RESPONSE_BYTES = 8_388_608
_MAX_TTS_PCM_FOR_STT_BYTES = 1_000_000
_CHUNK_SIZE = 65_536
_TTS_PROBE_TEXT = "Tuntun activation probe."


class OpenAIProductionSpeechActivationClient:
    def __init__(
        self,
        client: Any,
        *,
        gateway: OpenAISpeechActivationCommissioningGateway,
    ) -> None:
        if not callable(getattr(gateway, "run_probe", None)):
            raise TypeError("openai activation commissioning gateway required")
        self._client = client
        self._gateway = gateway
        self._last_tts_pcm: bytes | None = None

    async def collect_stt_activation_evidence(
        self,
        policy: OpenAISpeechActivationPolicySnapshot,
    ) -> OpenAIProviderProbeCapture:
        tts_pcm = _required_tts_pcm(self._last_tts_pcm)
        pcm16 = _downsample_pcm24k_to_pcm16k(tts_pcm)
        wav_bytes = _build_pcm16_mono_wav(pcm16)
        source_tts_pcm_duration_millis = _pcm_duration_millis(tts_pcm, sample_rate_hz=24_000)
        audio_duration_millis = _pcm_duration_millis(pcm16, sample_rate_hz=16_000)
        request_capture = canonical_mapping_bytes(
            {
                "file_content_type": "audio/wav",
                "file_name": "turn.wav",
                "file_sha256_b64": _sha256_b64(wav_bytes),
                "languages": ["en", "hi"],
                "model": "gpt-transcribe",
                "response_format": "json",
                "source": "commissioned-openai-tts-pcm-v1",
                "source_tts_pcm_duration_millis": source_tts_pcm_duration_millis,
                "source_tts_pcm_sha256_b64": _sha256_b64(tts_pcm),
            }
        )

        async def invoke() -> OpenAISpeechActivationProviderResponse:
            async with self._client.audio.transcriptions.with_streaming_response.create(
                model="gpt-transcribe",
                file=("turn.wav", BytesIO(wav_bytes), "audio/wav"),
                languages=["en", "hi"],
                response_format="json",
                timeout=_STT_TIMEOUT_SECONDS,
            ) as response:
                body = await _read_bounded_response(response, _MAX_STT_RESPONSE_BYTES)
                usage_millis = require_openai_activation_stt_response(
                    body,
                    expected_usage_millis=audio_duration_millis,
                )
                return OpenAISpeechActivationProviderResponse(
                    provider_request_id=_provider_request_id(response),
                    response_body=body,
                    reported_usage_units=usage_millis,
                )

        return await self._gateway.run_probe(
            policy=policy,
            purpose="cloud_stt",
            model="gpt-transcribe",
            request_capture=request_capture,
            input_bytes=len(wav_bytes),
            input_units=audio_duration_millis,
            usage_ceiling_units=audio_duration_millis + 1000,
            invoke=invoke,
        )

    async def collect_tts_activation_evidence(
        self,
        policy: OpenAISpeechActivationPolicySnapshot,
    ) -> OpenAIProviderProbeCapture:
        wire_request, request_capture = build_openai_tts_wire_request(
            text=_TTS_PROBE_TEXT,
            model="tts-1",
        )

        async def invoke() -> OpenAISpeechActivationProviderResponse:
            async with self._client.audio.speech.with_streaming_response.create(
                model=wire_request["model"],
                voice=wire_request["voice"],
                input=wire_request["input"],
                response_format=wire_request["response_format"],
                timeout=_TTS_TIMEOUT_SECONDS,
            ) as response:
                body = require_openai_activation_tts_pcm(
                    await _read_bounded_response(
                        response,
                        _MAX_TTS_RESPONSE_BYTES,
                        chunk_size=_CHUNK_SIZE,
                    )
                )
                return OpenAISpeechActivationProviderResponse(
                    provider_request_id=_provider_request_id(response),
                    response_body=body,
                    reported_usage_units=None,
                )

        capture = await self._gateway.run_probe(
            policy=policy,
            purpose="cloud_tts",
            model="tts-1",
            request_capture=request_capture,
            input_bytes=len(request_capture),
            input_units=len(_TTS_PROBE_TEXT),
            usage_ceiling_units=len(_TTS_PROBE_TEXT),
            invoke=invoke,
        )
        self._last_tts_pcm = capture.response_body
        return capture

    async def aclose(self) -> None:
        close = getattr(self._client, "close", None)
        if callable(close):
            result = close()
            if inspect.isawaitable(result):
                await result


async def _read_bounded_response(
    response: Any,
    max_bytes: int,
    *,
    chunk_size: int | None = None,
) -> bytes:
    if type(max_bytes) is not int or not 1 <= max_bytes <= _MAX_TTS_RESPONSE_BYTES:
        raise ValueError("openai activation response bound invalid")
    headers = getattr(response, "headers", {}) or {}
    content_length = getattr(headers, "get", lambda _key, _default=None: None)("content-length")
    if content_length is not None:
        try:
            declared = int(content_length)
        except (TypeError, ValueError):
            raise ValueError("openai activation response invalid") from None
        if not 1 <= declared <= max_bytes:
            raise ValueError("openai activation response invalid")
    chunks = (
        response.iter_bytes(chunk_size=chunk_size)
        if chunk_size is not None
        else response.iter_bytes()
    )
    body = bytearray()
    try:
        async for chunk in chunks:
            if type(chunk) is not bytes:
                raise ValueError("openai activation response invalid")
            if not chunk:
                continue
            remaining = max_bytes - len(body)
            if len(chunk) > remaining:
                raise ValueError("openai activation response invalid")
            body.extend(chunk)
        if not body:
            raise ValueError("openai activation response invalid")
        return bytes(body)
    finally:
        body[:] = b"\x00" * len(body)
        body.clear()


def _provider_request_id(response: Any) -> str:
    headers = getattr(response, "headers", {}) or {}
    value = getattr(response, "request_id", None) or getattr(
        headers,
        "get",
        lambda _key, _default=None: None,
    )("x-request-id")
    if (
        type(value) is not str
        or not 1 <= len(value) <= 128
        or any(ord(character) < 0x21 or ord(character) > 0x7E for character in value)
    ):
        raise ValueError("openai activation response id invalid")
    return value


def _required_tts_pcm(value: bytes | None) -> bytes:
    if type(value) is not bytes:
        raise ValueError("openai activation tts pcm source invalid")
    source = require_openai_activation_tts_pcm(value)
    if len(source) > _MAX_TTS_PCM_FOR_STT_BYTES:
        raise ValueError("openai activation tts pcm source invalid")
    return source


def _pcm_duration_millis(value: bytes, *, sample_rate_hz: int) -> int:
    if type(sample_rate_hz) is not int or sample_rate_hz <= 0:
        raise ValueError("openai activation pcm duration invalid")
    samples = len(value) // 2
    duration = max(1, samples * 1000 // sample_rate_hz)
    if duration > 90_000:
        raise ValueError("openai activation pcm duration invalid")
    return duration


def _downsample_pcm24k_to_pcm16k(value: bytes) -> bytes:
    source = _required_tts_pcm(value)
    sample_count = len(source) // 2
    output = bytearray()
    for index in range(0, sample_count - 2, 3):
        first = _pcm16_sample_at(source, index)
        second = _pcm16_sample_at(source, index + 1)
        third = _pcm16_sample_at(source, index + 2)
        output.extend(first.to_bytes(2, "little", signed=True))
        output.extend(((second + third) // 2).to_bytes(2, "little", signed=True))
    if not output:
        raise ValueError("openai activation tts pcm source invalid")
    return bytes(output)


def _pcm16_sample_at(source: bytes, sample_index: int) -> int:
    offset = sample_index * 2
    return int.from_bytes(source[offset : offset + 2], "little", signed=True)


def _sha256_b64(value: bytes) -> str:
    return base64.b64encode(hashlib.sha256(value).digest()).decode("ascii")


__all__ = ["OpenAIProductionSpeechActivationClient"]
