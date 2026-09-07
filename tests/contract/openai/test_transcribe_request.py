from __future__ import annotations

from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace

import pytest
from tuntun_contracts.provider import RouteAuthorization
from tuntun_contracts.speech import AudioFormat, AuthorizedTranscriptionRequest
from tuntun_core.adapters.openai.transcribe import (
    _duration_millis,
    _normalize_transcription_languages,
    _parse_transcription_json,
)
from tuntun_core.services.providers.attempts import TransientProviderError
from tuntun_core.services.providers.gateway import ProviderUsageUnknownError
from tuntun_core.services.resilience import CircuitBreaker, CircuitOpenError


class DenyingSttActivationGate:
    def __init__(self) -> None:
        self.requests: list[AuthorizedTranscriptionRequest] = []

    async def require_cloud_transcription(
        self,
        request: AuthorizedTranscriptionRequest,
    ) -> str:
        self.requests.append(request)
        raise RuntimeError("cloud_stt_unavailable")


class MonotonicClock:
    def __init__(self) -> None:
        self.value = 1.0

    def monotonic(self) -> float:
        return self.value


def _exact_phase1_stt_format() -> AudioFormat:
    return AudioFormat(
        sample_format="s16le",
        sample_rate_hz=16_000,
        channels=1,
        interleaved=False,
        channel_layout="mono",
    )


async def _single_chunk_audio(body: bytes):
    yield body


async def _raise_transient_provider_error() -> None:
    raise TransientProviderError(503, "sent", "provider_temporarily_unavailable")


def _transcription_request_with_format(
    request: AuthorizedTranscriptionRequest,
    audio_format: AudioFormat,
) -> AuthorizedTranscriptionRequest:
    return AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"audio_format": audio_format}
    )


def _submitted_wav_bytes(sent_parameters: dict[str, object]) -> bytes:
    file_value = sent_parameters["file"]
    assert type(file_value) is tuple
    assert len(file_value) == 3
    stream = file_value[1]
    assert type(stream) is BytesIO
    return stream.getvalue()


def _assert_pcm16_mono_wav(wav: bytes, pcm: bytes) -> None:
    assert wav[:4] == b"RIFF"
    assert wav[8:12] == b"WAVE"
    assert wav[12:16] == b"fmt "
    assert int.from_bytes(wav[16:20], "little") == 16
    assert int.from_bytes(wav[20:22], "little") == 1
    assert int.from_bytes(wav[22:24], "little") == 1
    assert int.from_bytes(wav[24:28], "little") == 16_000
    assert int.from_bytes(wav[28:32], "little") == 32_000
    assert int.from_bytes(wav[32:34], "little") == 2
    assert int.from_bytes(wav[34:36], "little") == 16
    assert wav[36:40] == b"data"
    assert int.from_bytes(wav[40:44], "little") == len(pcm)
    assert int.from_bytes(wav[4:8], "little") == len(wav) - 8
    assert wav[44:] == pcm


@pytest.mark.parametrize(
    ("provider_value", "expected"),
    [
        ([{"code": "en"}], "en"),
        ([{"code": "hi"}], "hi"),
        ([{"code": "en"}, {"code": "hi"}], "hinglish"),
        ([SimpleNamespace(code="hi"), SimpleNamespace(code="en")], "hinglish"),
        (None, "unknown"),
        ([], "unknown"),
        ("en", "unknown"),
        (["en"], "unknown"),
        ([{"code": "und"}], "unknown"),
        ([{"code": "en"}] * 9, "unknown"),
        ([{"code": "en"}, {"code": "en"}], "unknown"),
        ([{"code": "en", "confidence": 1}], "unknown"),
    ],
)
def test_transcription_language_is_normalized_without_fabrication(
    provider_value,
    expected: str,
) -> None:
    assert _normalize_transcription_languages(provider_value) == expected


@pytest.mark.parametrize(
    ("seconds", "millis"),
    [("0", 0), ("0.0001", 1), ("1.0001", 1_001), (1, 1_000)],
)
def test_duration_uses_decimal_ceiling(seconds, millis: int) -> None:
    assert _duration_millis(seconds) == millis


@pytest.mark.parametrize("seconds", ("NaN", "Infinity", "-0.1", 0.1, float("nan"), float("inf")))
def test_invalid_duration_is_rejected(seconds) -> None:
    with pytest.raises(ValueError, match="transcription duration invalid"):
        _duration_millis(seconds)


def test_raw_transcription_json_preserves_fractional_decimal() -> None:
    payload = _parse_transcription_json(
        b'{"text":"ok","usage":{"type":"duration","seconds":0.0001},"languages":[{"code":"en"}]}'
    )
    assert isinstance(payload["usage"]["seconds"], Decimal)
    assert _duration_millis(payload["usage"]["seconds"]) == 1


def test_empty_documented_languages_array_is_accepted_as_unknown() -> None:
    payload = _parse_transcription_json(
        b'{"text":"ok","usage":{"type":"duration","seconds":1},"languages":[]}'
    )
    assert _normalize_transcription_languages(payload["languages"]) == "unknown"


def test_absent_optional_languages_field_is_accepted_as_unknown() -> None:
    payload = _parse_transcription_json(b'{"text":"ok","usage":{"type":"duration","seconds":1}}')
    assert _normalize_transcription_languages(payload.get("languages")) == "unknown"


@pytest.mark.parametrize("constant", ("NaN", "Infinity", "-Infinity"))
def test_raw_transcription_json_rejects_nonstandard_numbers(constant: str) -> None:
    with pytest.raises(ValueError, match="transcription response invalid"):
        _parse_transcription_json(
            ('{"text":"ok","usage":{"type":"duration","seconds":' + constant + "}}").encode()
        )


@pytest.mark.asyncio
async def test_transcriber_uses_raw_request_id_duration_usage_and_bilingual_control(
    stt_accounting_case,
) -> None:
    case = await stt_accounting_case(
        request_id="req_stt_1",
        usage={"type": "duration", "seconds": "1.0001"},
        languages=[{"code": "en"}, {"code": "hi"}],
    )

    result = await case.invoke()

    assert case.sent_parameters["languages"] == ["en", "hi"]
    assert "language" not in case.sent_parameters and "prompt" not in case.sent_parameters
    assert case.receipt.billable_usage.audio_millis == 1_001
    assert result.language == "hinglish"
    assert case.used_with_streaming_response


@pytest.mark.asyncio
async def test_transcriber_serializes_committed_pcm_as_real_wav_before_network(
    stt_accounting_case,
) -> None:
    case = await stt_accounting_case(audio=b"\x01\x00\x02\x00\x03\x00\x04\x00")

    await case.invoke()

    _assert_pcm16_mono_wav(_submitted_wav_bytes(case.sent_parameters), case.audio)
    assert case.request.audio_format == _exact_phase1_stt_format()


@pytest.mark.asyncio
async def test_transcriber_requires_activation_before_gateway_claim_or_network(
    stt_accounting_case,
) -> None:
    activation_gate = DenyingSttActivationGate()
    case = await stt_accounting_case(activation_gate=activation_gate)

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await case.invoke()

    assert activation_gate.requests == [case.request]
    assert case.gateway.calls == 0
    assert case.sent_parameters == {}


@pytest.mark.asyncio
async def test_transcriber_open_circuit_blocks_gateway_claim_and_provider_network(
    stt_accounting_case,
) -> None:
    breaker = CircuitBreaker(
        clock=MonotonicClock(),
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=30.0,
    )
    with pytest.raises(TransientProviderError):
        await breaker.call(_raise_transient_provider_error)
    case = await stt_accounting_case(provider_circuit_breaker=breaker)

    with pytest.raises(CircuitOpenError, match="circuit_open"):
        await case.invoke()

    assert case.gateway.calls == 0
    assert case.sent_parameters == {}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "audio_format",
    (
        AudioFormat(
            sample_format="float32_le",
            sample_rate_hz=16_000,
            channels=1,
            interleaved=False,
            channel_layout="mono",
        ),
        AudioFormat(
            sample_format="s16le",
            sample_rate_hz=8_000,
            channels=1,
            interleaved=False,
            channel_layout="mono",
        ),
        AudioFormat(
            sample_format="s16le",
            sample_rate_hz=16_000,
            channels=2,
            interleaved=False,
            channel_layout="stereo",
        ),
        AudioFormat(
            sample_format="s16le",
            sample_rate_hz=16_000,
            channels=1,
            interleaved=True,
            channel_layout="mono",
        ),
    ),
)
async def test_transcriber_rejects_non_phase1_stt_format_before_gateway(
    stt_accounting_case,
    audio_format: AudioFormat,
) -> None:
    case = await stt_accounting_case()
    request = _transcription_request_with_format(case.request, audio_format)

    with pytest.raises(ValueError, match="stt audio format invalid"):
        await case.adapter.transcribe(request, _single_chunk_audio(case.audio))

    assert case.gateway.calls == 0
    assert case.sent_parameters == {}


@pytest.mark.asyncio
async def test_transcriber_rejects_unaligned_pcm_before_gateway(
    stt_accounting_case,
) -> None:
    case = await stt_accounting_case(audio=b"\x01\x00\x02")

    with pytest.raises(ValueError, match="stt audio payload invalid"):
        await case.invoke()

    assert case.gateway.calls == 0
    assert case.sent_parameters == {}


@pytest.mark.asyncio
async def test_transcriber_rejects_wav_payload_over_cap_before_gateway(
    stt_accounting_case,
) -> None:
    case = await stt_accounting_case(audio=b"\x00" * 8_388_608)

    with pytest.raises(ValueError, match="stt wav payload too large"):
        await case.invoke()

    assert case.gateway.calls == 0
    assert case.sent_parameters == {}


@pytest.mark.asyncio
async def test_transcriber_rejects_non_gpt_transcribe_model_before_gateway(
    stt_accounting_case,
) -> None:
    case = await stt_accounting_case()
    wrong_route = RouteAuthorization.model_validate(
        case.route.model_dump(mode="python") | {"model": "whisper-1"}
    )
    request = AuthorizedTranscriptionRequest.model_validate(
        case.request.model_dump(mode="python") | {"route": wrong_route}
    )

    async def audio_source():
        yield case.audio

    with pytest.raises(PermissionError, match="openai_transcription_route_required"):
        await case.adapter.transcribe(request, audio_source())

    assert case.gateway.calls == 0
    assert case.sent_parameters == {}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutation",
    (
        "missing_x_request_id",
        "usage_type_tokens",
        "usage_nan",
        "usage_negative",
        "extra_response_key",
    ),
)
async def test_invalid_transcription_accounting_never_mints_exact_receipt(
    stt_accounting_case,
    mutation: str,
) -> None:
    case = await stt_accounting_case(mutation=mutation)

    with pytest.raises(ProviderUsageUnknownError, match="unknown_overage"):
        await case.invoke()

    assert case.gateway.observation is None


@pytest.mark.asyncio
@pytest.mark.parametrize("transport", ("declared_oversize", "chunked_without_length"))
async def test_transcription_transport_is_bounded_before_json_projection(
    stt_accounting_case,
    transport: str,
) -> None:
    case = await stt_accounting_case(
        response_transport=transport,
        response_bytes=1_048_577,
        chunk_bytes=65_536,
    )

    with pytest.raises(ProviderUsageUnknownError, match="unknown_overage"):
        await case.invoke()

    assert case.gateway.observe_attempted is True
    assert case.gateway.observed_value is not None
    assert case.gateway.observed_value.body == b""
    assert case.gateway.observed_value.body_error is not None
    assert case.stream_iter_bytes_calls <= 1
