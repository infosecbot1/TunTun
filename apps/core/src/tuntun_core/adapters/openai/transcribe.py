from __future__ import annotations

import asyncio
import hmac
from collections.abc import AsyncIterator
from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal
from io import BytesIO
from typing import Any, Literal

import httpx
from tuntun_contracts.base import ContractParseError, JSONValue, parse_bounded_json_value
from tuntun_contracts.budget import MAX_AUDIO_MILLIS, SttUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import RouteConsumption
from tuntun_contracts.speech import (
    PCM16_MONO_WAV_HEADER_BYTES,
    AudioFormat,
    AuthorizedTranscriptionRequest,
    TranscriptResult,
)
from tuntun_core.adapters.openai.errors import translate_openai_error
from tuntun_core.services.providers.attempts import TransientProviderError
from tuntun_core.services.providers.gateway import (
    ProviderNotSentCancellation,
    ProviderNotSentError,
    ProviderUsageObservation,
)
from tuntun_core.services.resilience import CircuitBreaker

from openai import OpenAIError

_MAX_TRANSCRIPTION_RESPONSE_BYTES = 1_048_576
_MAX_AUDIO_BYTES = 8_388_608
_PCM16_BYTES_PER_SAMPLE = 2
_STT_TIMEOUT_SECONDS = 30.0
_TranscriptLanguage = Literal["en", "hi", "hinglish", "unknown"]

OPENAI_STT_SOURCE_FORMAT = AudioFormat(
    sample_format="s16le",
    sample_rate_hz=16_000,
    channels=1,
    interleaved=False,
    channel_layout="mono",
)


@dataclass(frozen=True, slots=True)
class _TranscriptionEnvelope:
    body: bytes
    headers: dict[str, str]
    request_id: str | None
    body_error: str | None = None


@dataclass(frozen=True, slots=True)
class _BoundedProviderBody:
    body: bytes
    error: str | None = None


def require_openai_stt_source_format(value: AudioFormat) -> AudioFormat:
    if type(value) is not AudioFormat or value != OPENAI_STT_SOURCE_FORMAT:
        raise ValueError("stt audio format invalid")
    return value


def _build_pcm16_mono_wav(pcm: bytes) -> bytes:
    if type(pcm) is not bytes or not pcm or len(pcm) % _PCM16_BYTES_PER_SAMPLE:
        raise ValueError("stt audio payload invalid")
    wav_size = PCM16_MONO_WAV_HEADER_BYTES + len(pcm)
    if wav_size > _MAX_AUDIO_BYTES:
        raise ValueError("stt wav payload too large")
    riff_chunk_size = wav_size - 8
    byte_rate = (
        OPENAI_STT_SOURCE_FORMAT.sample_rate_hz
        * OPENAI_STT_SOURCE_FORMAT.channels
        * _PCM16_BYTES_PER_SAMPLE
    )
    header = b"".join(
        (
            b"RIFF",
            riff_chunk_size.to_bytes(4, "little"),
            b"WAVE",
            b"fmt ",
            (16).to_bytes(4, "little"),
            (1).to_bytes(2, "little"),
            OPENAI_STT_SOURCE_FORMAT.channels.to_bytes(2, "little"),
            OPENAI_STT_SOURCE_FORMAT.sample_rate_hz.to_bytes(4, "little"),
            byte_rate.to_bytes(4, "little"),
            _PCM16_BYTES_PER_SAMPLE.to_bytes(2, "little"),
            (16).to_bytes(2, "little"),
            b"data",
            len(pcm).to_bytes(4, "little"),
        )
    )
    return header + pcm


def _normalize_transcription_languages(value: object) -> _TranscriptLanguage:
    if value is None:
        return "unknown"
    if not isinstance(value, list) or len(value) == 0 or len(value) > 8:
        return "unknown"
    codes: list[str] = []
    for item in value:
        if type(item) is dict:
            if set(item) != {"code"}:
                return "unknown"
            code = item["code"]
        else:
            try:
                item_vars = vars(item)
            except TypeError:
                return "unknown"
            if set(item_vars) != {"code"}:
                return "unknown"
            code = getattr(item, "code", None)
        if type(code) is not str or code not in {"en", "hi"}:
            return "unknown"
        codes.append(code)
    if len(set(codes)) != len(codes):
        return "unknown"
    if codes == ["en"] or set(codes) == {"en"}:
        return "en"
    if codes == ["hi"] or set(codes) == {"hi"}:
        return "hi"
    if set(codes) == {"en", "hi"}:
        return "hinglish"
    return "unknown"


def _duration_millis(seconds: object) -> int:
    if type(seconds) is bool or type(seconds) is float:
        raise ValueError("transcription duration invalid")
    try:
        value = Decimal(seconds) if type(seconds) is str else seconds
    except Exception as error:
        raise ValueError("transcription duration invalid") from error
    if type(value) is int:
        decimal = Decimal(value)
    elif type(value) is Decimal:
        decimal = value
    else:
        raise ValueError("transcription duration invalid")
    if not decimal.is_finite() or decimal < 0:
        raise ValueError("transcription duration invalid")
    millis = int((decimal * Decimal(1_000)).to_integral_value(rounding=ROUND_CEILING))
    if not 0 <= millis <= MAX_AUDIO_MILLIS:
        raise ValueError("transcription duration invalid")
    return millis


def _parse_transcription_json(raw: bytes) -> dict[str, JSONValue]:
    try:
        value = parse_bounded_json_value(
            raw,
            max_bytes=_MAX_TRANSCRIPTION_RESPONSE_BYTES,
            max_depth=8,
            max_containers=64,
            max_structure_tokens=512,
        )
    except (ContractParseError, TypeError, ValueError) as error:
        raise ValueError("transcription response invalid") from error
    if type(value) is not dict:
        raise ValueError("transcription response invalid")
    if not set(value) <= {"text", "usage", "languages"}:
        raise ValueError("transcription response invalid")
    text = value.get("text")
    usage = value.get("usage")
    if type(text) is not str or not 1 <= len(text.encode("utf-8")) <= 131_072:
        raise ValueError("transcription response invalid")
    if type(usage) is not dict or set(usage) != {"type", "seconds"}:
        raise ValueError("transcription response invalid")
    if usage.get("type") != "duration":
        raise ValueError("transcription response invalid")
    languages = value.get("languages")
    if type(languages) is list and len(languages) > 8:
        raise ValueError("transcription response invalid")
    return value


async def _read_bounded_provider_body(response: Any) -> _BoundedProviderBody:
    headers = getattr(response, "headers", {})
    declared = None
    if isinstance(headers, dict):
        declared = headers.get("content-length")
    else:
        declared = getattr(headers, "get", lambda _key, _default=None: None)("content-length")
    if declared is not None:
        try:
            declared_size = int(declared)
        except (TypeError, ValueError):
            return _BoundedProviderBody(b"", "transcription response invalid")
        if not 0 <= declared_size <= _MAX_TRANSCRIPTION_RESPONSE_BYTES:
            return _BoundedProviderBody(b"", "transcription response invalid")
    body = bytearray()
    async for chunk in response.iter_bytes():
        if type(chunk) is not bytes:
            body[:] = b"\x00" * len(body)
            body.clear()
            return _BoundedProviderBody(b"", "transcription response chunk invalid")
        remaining = _MAX_TRANSCRIPTION_RESPONSE_BYTES - len(body)
        if len(chunk) > remaining:
            body[:] = b"\x00" * len(body)
            body.clear()
            return _BoundedProviderBody(b"", "transcription response invalid")
        body.extend(chunk)
    return _BoundedProviderBody(bytes(body))


class OpenAITranscriber:
    def __init__(
        self,
        client: Any,
        gateway: Any,
        commitment_root: bytes,
        clock: Any,
        activation_gate: Any,
        *,
        provider_circuit_breaker: CircuitBreaker,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("OpenAI route commitment root must be 32 bytes")
        if not callable(getattr(activation_gate, "require_cloud_transcription", None)):
            raise TypeError("openai_stt_activation_gate_required")
        if type(provider_circuit_breaker) is not CircuitBreaker:
            raise TypeError("openai_stt_provider_circuit_breaker_required")
        self._client = client
        self._gateway = gateway
        self._root = commitment_root
        self._clock = clock
        self._activation_gate = activation_gate
        self._provider_circuit_breaker = provider_circuit_breaker
        self.peak_audio_buffer_bytes = 0

    async def transcribe(
        self,
        request: AuthorizedTranscriptionRequest,
        audio: AsyncIterator[bytes],
    ) -> TranscriptResult:
        if type(request) is not AuthorizedTranscriptionRequest:
            raise TypeError("request must be an exact AuthorizedTranscriptionRequest")
        if (
            request.route.provider != "openai"
            or request.route.purpose != "cloud_stt"
            or request.route.model != "gpt-transcribe"
        ):
            raise PermissionError("openai_transcription_route_required")
        require_openai_stt_source_format(request.audio_format)
        await self._activation_gate.require_cloud_transcription(request)
        audio_bytes = await self._buffer_audio(request, audio)
        expected = commit_private(
            self._root,
            request.audio_commitment.key_id,
            "provider.request.cloud_stt",
            audio_bytes,
        )
        if (
            expected.algorithm != request.audio_commitment.algorithm
            or expected.key_id != request.audio_commitment.key_id
            or not hmac.compare_digest(expected.value_b64, request.audio_commitment.value_b64)
        ):
            raise TransientProviderError(0, "never_sent", "stt_commitment_mismatch")
        wav_bytes = _build_pcm16_mono_wav(audio_bytes)

        consumption = RouteConsumption(
            request_id=request.route.request_id,
            attempt_id=request.route.attempt_id,
            purpose=request.route.purpose,
            household_id=request.route.household_id,
            subject_id=request.route.subject_id,
            session_id=request.route.session_id,
            turn_id=request.route.turn_id,
            provider=request.route.provider,
            model=request.route.model,
            request_commitment=request.route.request_commitment,
            input_bytes=len(audio_bytes),
            input_units=request.duration_ms,
            consumed_at=self._clock.now(),
        )

        async def invoke() -> _TranscriptionEnvelope:
            file_body = BytesIO(wav_bytes)
            async with self._client.audio.transcriptions.with_streaming_response.create(
                model=request.route.model,
                file=("turn.wav", file_body, "audio/wav"),
                languages=list(request.language_hints),
                response_format="json",
                timeout=_STT_TIMEOUT_SECONDS,
            ) as response:
                provider_body = await _read_bounded_provider_body(response)
                headers = dict(getattr(response, "headers", {}) or {})
                request_id = getattr(response, "request_id", None) or headers.get("x-request-id")
                return _TranscriptionEnvelope(
                    body=provider_body.body,
                    headers=headers,
                    request_id=request_id,
                    body_error=provider_body.error,
                )

        async def observe(envelope: _TranscriptionEnvelope) -> ProviderUsageObservation:
            if envelope.body_error is not None:
                raise ValueError(envelope.body_error)
            payload = _parse_transcription_json(envelope.body)
            usage = payload["usage"]
            if type(usage) is not dict:
                raise ValueError("transcription response invalid")
            millis = _duration_millis(usage["seconds"])
            provider_id = envelope.request_id or envelope.headers.get("x-request-id")
            if type(provider_id) is not str or not provider_id:
                raise ValueError("transcription response invalid")
            return ProviderUsageObservation(
                SttUsageUnits(category="stt", audio_millis=millis),
                provider_id,
            )

        permit = await self._provider_circuit_breaker.admit()
        try:
            result = await self._gateway.send(
                request.route,
                consumption,
                None,
                invoke,
                observe,
            )
        except ProviderNotSentCancellation:
            await permit.record_aborted()
            raise
        except ProviderNotSentError:
            await permit.record_aborted()
            raise
        except asyncio.CancelledError:
            await permit.record_aborted()
            raise
        except TransientProviderError:
            await permit.record_transient_failure()
            raise
        except (httpx.TransportError, OpenAIError) as error:
            await permit.record_transient_failure()
            raise translate_openai_error(error, after_claim=True) from None
        except Exception:
            await permit.record_non_transient()
            raise
        except BaseException:
            await permit.record_aborted()
            raise
        await permit.record_success()

        payload = _parse_transcription_json(result.value.body)
        return TranscriptResult(
            request_id=request.request_id,
            text=str(payload["text"]),
            language=_normalize_transcription_languages(payload.get("languages")),
            duration_ms=request.duration_ms,
        )

    async def _buffer_audio(
        self,
        request: AuthorizedTranscriptionRequest,
        audio: AsyncIterator[bytes],
    ) -> bytes:
        capacity = min(request.audio_bytes, request.route.max_input_bytes, _MAX_AUDIO_BYTES)
        body = bytearray()
        try:
            async for chunk in audio:
                if type(chunk) is not bytes:
                    raise TypeError("audio chunk type invalid")
                remaining = capacity - len(body)
                if len(chunk) > remaining:
                    raise ValueError("audio byte cap exceeded")
                body.extend(chunk)
                self.peak_audio_buffer_bytes = max(self.peak_audio_buffer_bytes, len(body))
            if len(body) != request.audio_bytes:
                raise ValueError("audio byte count mismatch")
            return bytes(body)
        finally:
            body[:] = b"\x00" * len(body)
            body.clear()
