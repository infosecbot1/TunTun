from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from tuntun_core.services.providers.tts_activation import (
    CloudRequestBoundSttEvidence,
    SttActivationGate,
)


class Probe:
    def __init__(self, value: object) -> None:
        self.value = value

    async def current_request_bound_receipt(self) -> object:
        return self.value


class Readiness:
    def __init__(self) -> None:
        self.stt_mode: str | None = None
        self.family_private_beta_ready = False
        self.withdrawn_reason: str | None = None

    def set_stt_mode(self, mode: str) -> None:
        self.stt_mode = mode
        self.family_private_beta_ready = True

    def withdraw(self, reason: str) -> None:
        self.withdrawn_reason = reason
        self.family_private_beta_ready = False


def _case(*, cloud: object | None = None) -> tuple[SttActivationGate, Readiness]:
    readiness = Readiness()
    gate = SttActivationGate(Probe(cloud), readiness)
    return gate, readiness


def _cloud_stt_evidence(**overrides: object) -> CloudRequestBoundSttEvidence:
    values: dict[str, object] = {
        "review_receipt_id": uuid4(),
        "provenance_receipt_id": uuid4(),
        "measured_at": datetime(2026, 8, 27, tzinfo=UTC),
        "is_current": True,
        "evidence_age_seconds": 0,
        "max_age_seconds": 86_400,
        "provider": "openai",
        "model": "gpt-transcribe",
        "purpose": "cloud_stt",
        "endpoint_path": "/audio/transcriptions",
        "method": "POST",
        "request_transport": "multipart/form-data",
        "request_file_container": "wav",
        "request_file_content_type": "audio/wav",
        "request_file_name": "turn.wav",
        "source_sample_format": "s16le",
        "source_sample_rate_hz": 16_000,
        "source_channels": 1,
        "source_interleaved": False,
        "source_channel_layout": "mono",
        "max_audio_bytes": 8_388_608,
        "max_audio_millis": 90_000,
        "language_hints_parameter": "languages",
        "language_hints_max_count": 2,
        "chunking_strategy_parameter_sent": False,
        "keywords_parameter_sent": False,
        "known_speaker_names_parameter_sent": False,
        "known_speaker_references_parameter_sent": False,
        "language_parameter_sent": False,
        "response_format": "json",
        "stream_parameter_sent": False,
        "include_parameter_sent": False,
        "prompt_parameter_sent": False,
        "timestamp_granularities_parameter_sent": False,
        "response_usage_basis": "duration",
        "response_max_bytes": 1_048_576,
        "request_capture_sha256_b64": "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=",
        "response_capture_sha256_b64": "AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=",
    }
    values.update(overrides)
    return CloudRequestBoundSttEvidence(**cast(Any, values))


def _mutated_evidence(field: str, bad_value: object) -> CloudRequestBoundSttEvidence:
    return replace(_cloud_stt_evidence(), **cast(Any, {field: bad_value}))


def test_stt_readiness_evidence_requires_explicit_reviewed_provenance() -> None:
    with pytest.raises(TypeError):
        CloudRequestBoundSttEvidence()  # type: ignore[call-arg]


@pytest.mark.asyncio
async def test_cloud_stt_requires_verified_request_response_evidence() -> None:
    gate, readiness = _case(cloud=_cloud_stt_evidence())

    assert await gate.require_cloud_transcription() == "cloud_request_response_bound_exact"
    assert readiness.stt_mode == "cloud_request_response_bound_exact"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cloud_failure", "bad_value"),
    (
        ("provider", "qwen"),
        ("model", "gpt-4o-transcribe"),
        ("purpose", "cloud_tts"),
        ("endpoint_path", "/audio/speech"),
        ("method", "GET"),
        ("request_transport", "application/json"),
        ("request_file_container", "raw"),
        ("request_file_content_type", "application/octet-stream"),
        ("request_file_name", "turn.webm"),
        ("source_sample_format", "float32_le"),
        ("source_sample_rate_hz", 24_000),
        ("source_sample_rate_hz", True),
        ("source_channels", 2),
        ("source_channels", True),
        ("source_interleaved", True),
        ("source_channel_layout", "stereo"),
        ("max_audio_bytes", 8_388_609),
        ("max_audio_bytes", True),
        ("max_audio_millis", 90_001),
        ("max_audio_millis", True),
        ("language_hints_parameter", "language"),
        ("language_hints_max_count", 3),
        ("language_hints_max_count", True),
        ("chunking_strategy_parameter_sent", True),
        ("keywords_parameter_sent", True),
        ("known_speaker_names_parameter_sent", True),
        ("known_speaker_references_parameter_sent", True),
        ("language_parameter_sent", True),
        ("response_format", "verbose_json"),
        ("stream_parameter_sent", True),
        ("include_parameter_sent", True),
        ("prompt_parameter_sent", True),
        ("timestamp_granularities_parameter_sent", True),
        ("response_usage_basis", "tokens"),
        ("response_max_bytes", 1_048_577),
        ("response_max_bytes", True),
        ("request_capture_sha256_b64", ""),
        ("request_capture_sha256_b64", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
        ("response_capture_sha256_b64", ""),
        ("response_capture_sha256_b64", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
    ),
)
async def test_cloud_stt_evidence_requires_exact_openai_transcription_contract(
    cloud_failure: str,
    bad_value: object,
) -> None:
    gate, readiness = _case(cloud=_mutated_evidence(cloud_failure, bad_value))

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription()

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "cloud_stt_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cloud_failure", "bad_value"),
    (
        ("review_receipt_id", UUID(int=0)),
        ("provenance_receipt_id", UUID(int=0)),
        ("measured_at", datetime(2026, 8, 27)),
        ("is_current", False),
        ("evidence_age_seconds", 86_401),
        ("evidence_age_seconds", True),
        ("max_age_seconds", 604_800),
        ("max_age_seconds", True),
    ),
)
async def test_cloud_stt_evidence_requires_reviewed_current_provenance(
    cloud_failure: str,
    bad_value: object,
) -> None:
    gate, readiness = _case(cloud=_mutated_evidence(cloud_failure, bad_value))

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription()

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "cloud_stt_unavailable"


@pytest.mark.asyncio
async def test_legacy_or_wrong_family_evidence_cannot_activate_cloud_stt() -> None:
    gate, readiness = _case(cloud=object())

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription()

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "cloud_stt_unavailable"
