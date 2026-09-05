from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta, tzinfo
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.provider import RouteAuthorization
from tuntun_contracts.speech import AudioFormat, AuthorizedTranscriptionRequest
from tuntun_core.services.providers.tts_activation import (
    CloudActivationReceipt,
    CloudRequestBoundSttEvidence,
    CloudSttActivationEvidenceVerifier,
    FailClosedCloudSttActivationEvidenceVerifier,
    SttActivationGate,
)

ROOT = b"o" * 32
KEY_ID = "route-hmac-v1"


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


class FixedClock:
    def __init__(self, now: datetime | None = None) -> None:
        self._now = now or datetime(2026, 8, 27, 12, tzinfo=UTC)

    def now(self) -> datetime:
        return self._now


class AllowingSttEvidenceVerifier:
    def __init__(self) -> None:
        self.requests: list[AuthorizedTranscriptionRequest] = []

    def require_bound_receipt(
        self,
        evidence: CloudRequestBoundSttEvidence,
        request: AuthorizedTranscriptionRequest,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> CloudActivationReceipt:
        assert now == datetime(2026, 8, 27, 12, tzinfo=UTC)
        assert max_age_seconds == 86_400
        assert evidence.request_capture_sha256_b64
        assert evidence.response_capture_sha256_b64
        assert request.route.provider == evidence.provider
        assert request.route.model == evidence.model
        assert request.route.purpose == evidence.purpose
        self.requests.append(request)
        return CloudActivationReceipt(
            receipt_id=uuid4(),
            review_receipt_id=evidence.review_receipt_id,
            provenance_receipt_id=evidence.provenance_receipt_id,
            measured_at=evidence.measured_at,
            purpose=evidence.purpose,
            provider=evidence.provider,
            model=evidence.model,
            provider_request_id=evidence.provider_request_id,
            request_capture_sha256_b64=evidence.request_capture_sha256_b64,
            response_capture_sha256_b64=evidence.response_capture_sha256_b64,
        )


class TamperingSttEvidenceVerifier:
    def __init__(self, receipt: CloudActivationReceipt) -> None:
        self._receipt = receipt

    def require_bound_receipt(
        self,
        evidence: CloudRequestBoundSttEvidence,
        request: AuthorizedTranscriptionRequest,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> CloudActivationReceipt:
        del evidence, request, now, max_age_seconds
        return self._receipt


def _case(
    *,
    cloud: object | None = None,
    clock: FixedClock | None = None,
    verifier: CloudSttActivationEvidenceVerifier | None = None,
) -> tuple[SttActivationGate, Readiness]:
    readiness = Readiness()
    gate = SttActivationGate(
        Probe(cloud),
        verifier or AllowingSttEvidenceVerifier(),
        clock or FixedClock(),
        readiness,
    )
    return gate, readiness


def _request() -> AuthorizedTranscriptionRequest:
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id=KEY_ID,
        value_b64="A" * 43 + "=",
    )
    route = RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_stt",
        household_id=uuid4(),
        subject_id=uuid4(),
        session_id=uuid4(),
        turn_id=uuid4(),
        provider="openai",
        model="gpt-transcribe",
        request_commitment=commitment,
        max_input_bytes=8,
        max_input_units=1_000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(uuid4(),),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=datetime(2026, 8, 27, 12, 0, 30, tzinfo=UTC),
    )
    return AuthorizedTranscriptionRequest(
        request_id=route.request_id,
        turn_id=route.turn_id,
        audio_format=AudioFormat(
            sample_format="s16le",
            sample_rate_hz=16_000,
            channels=1,
            interleaved=False,
            channel_layout="mono",
        ),
        audio_commitment=commitment,
        audio_bytes=8,
        duration_ms=1_000,
        language_hints=("en", "hi"),
        route=route,
    )


def _cloud_stt_evidence(**overrides: object) -> CloudRequestBoundSttEvidence:
    values: dict[str, object] = {
        "review_receipt_id": uuid4(),
        "provenance_receipt_id": uuid4(),
        "measured_at": datetime(2026, 8, 27, 12, tzinfo=UTC),
        "provider": "openai",
        "model": "gpt-transcribe",
        "purpose": "cloud_stt",
        "endpoint_path": "/audio/transcriptions",
        "method": "POST",
        "provider_request_id": "req_stt_capture_v1",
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


def test_stt_evidence_and_verifier_receipt_bind_captures_and_provider_request() -> None:
    assert {
        "provider_request_id",
        "request_capture_sha256_b64",
        "response_capture_sha256_b64",
    } <= set(CloudRequestBoundSttEvidence.__annotations__)
    assert {
        "provider_request_id",
        "request_capture_sha256_b64",
        "response_capture_sha256_b64",
    } <= set(CloudActivationReceipt.__annotations__)


@pytest.mark.asyncio
async def test_cloud_stt_requires_verified_request_response_evidence() -> None:
    request = _request()
    verifier = AllowingSttEvidenceVerifier()
    gate, readiness = _case(cloud=_cloud_stt_evidence(), verifier=verifier)

    assert await gate.require_cloud_transcription(request) == "cloud_request_response_bound_exact"
    assert readiness.stt_mode == "cloud_request_response_bound_exact"
    assert verifier.requests == [request]


@pytest.mark.asyncio
async def test_cloud_stt_file_limit_includes_the_wav_header() -> None:
    request = _request().model_copy(update={"audio_bytes": 8_388_565})
    gate, readiness = _case(cloud=_cloud_stt_evidence())

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription(request)

    assert readiness.withdrawn_reason == "cloud_stt_unavailable"


@pytest.mark.asyncio
async def test_cloud_stt_accepts_exact_maximum_pcm_payload_below_file_limit() -> None:
    request = _request().model_copy(update={"audio_bytes": 8_388_564})
    gate, readiness = _case(cloud=_cloud_stt_evidence())

    assert await gate.require_cloud_transcription(request) == "cloud_request_response_bound_exact"
    assert readiness.stt_mode == "cloud_request_response_bound_exact"


@pytest.mark.asyncio
async def test_cloud_stt_withdraws_readiness_when_evidence_timezone_is_malformed() -> None:
    class BrokenTimezone(tzinfo):
        def utcoffset(self, value: datetime | None) -> timedelta | None:
            del value
            raise RuntimeError("broken timezone")

        def dst(self, value: datetime | None) -> timedelta | None:
            del value
            return None

        def tzname(self, value: datetime | None) -> str | None:
            del value
            return "broken"

    request = _request()
    measured_at = datetime(2026, 8, 27, 12, tzinfo=BrokenTimezone())
    gate, readiness = _case(cloud=_cloud_stt_evidence(measured_at=measured_at))

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription(request)

    assert readiness.withdrawn_reason == "cloud_stt_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tamper",
    (
        "receipt_id",
        "review_receipt_id",
        "provenance_receipt_id",
        "measured_at",
        "purpose",
        "provider",
        "model",
        "provider_request_id",
        "request_capture_sha256_b64",
        "response_capture_sha256_b64",
    ),
)
async def test_cloud_stt_verifier_receipt_must_bind_review_provenance_and_measurement(
    tamper: str,
) -> None:
    request = _request()
    evidence = _cloud_stt_evidence()
    tampered = CloudActivationReceipt(
        receipt_id=UUID(int=0) if tamper == "receipt_id" else uuid4(),
        review_receipt_id=uuid4() if tamper == "review_receipt_id" else evidence.review_receipt_id,
        provenance_receipt_id=uuid4()
        if tamper == "provenance_receipt_id"
        else evidence.provenance_receipt_id,
        measured_at=evidence.measured_at + timedelta(seconds=1)
        if tamper == "measured_at"
        else evidence.measured_at,
        purpose="cloud_tts" if tamper == "purpose" else evidence.purpose,
        provider="other" if tamper == "provider" else evidence.provider,  # type: ignore[arg-type]
        model="tts-1" if tamper == "model" else evidence.model,
        provider_request_id="req_other"
        if tamper == "provider_request_id"
        else evidence.provider_request_id,
        request_capture_sha256_b64=(
            "AwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwM="
            if tamper == "request_capture_sha256_b64"
            else evidence.request_capture_sha256_b64
        ),
        response_capture_sha256_b64=(
            "AwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwM="
            if tamper == "response_capture_sha256_b64"
            else evidence.response_capture_sha256_b64
        ),
    )
    gate, readiness = _case(
        cloud=evidence,
        verifier=TamperingSttEvidenceVerifier(tampered),
    )

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription(request)

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "cloud_stt_unavailable"


@pytest.mark.asyncio
async def test_cloud_stt_remains_unavailable_without_authoritative_capture_verifier() -> None:
    request = _request()
    gate, readiness = _case(
        cloud=_cloud_stt_evidence(),
        verifier=FailClosedCloudSttActivationEvidenceVerifier(),
    )

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription(request)

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "cloud_stt_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cloud_failure", "bad_value"),
    (
        ("provider", "qwen"),
        ("model", "gpt-4o-transcribe"),
        ("purpose", "cloud_tts"),
        ("endpoint_path", "/audio/speech"),
        ("method", "GET"),
        ("provider_request_id", ""),
        ("provider_request_id", "req with space"),
        ("provider_request_id", "réq"),
        ("provider_request_id", "r" * 129),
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
        (
            "request_capture_sha256_b64",
            "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQF=",
        ),
        ("response_capture_sha256_b64", ""),
        ("response_capture_sha256_b64", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
        (
            "response_capture_sha256_b64",
            "AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgJ=",
        ),
    ),
)
async def test_cloud_stt_evidence_requires_exact_openai_transcription_contract(
    cloud_failure: str,
    bad_value: object,
) -> None:
    request = _request()
    gate, readiness = _case(cloud=_mutated_evidence(cloud_failure, bad_value))

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription(request)

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "cloud_stt_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cloud_failure", "bad_value"),
    (
        ("review_receipt_id", UUID(int=0)),
        ("provenance_receipt_id", UUID(int=0)),
        ("measured_at", datetime(2026, 8, 27)),
    ),
)
async def test_cloud_stt_evidence_requires_reviewed_current_provenance(
    cloud_failure: str,
    bad_value: object,
) -> None:
    request = _request()
    gate, readiness = _case(cloud=_mutated_evidence(cloud_failure, bad_value))

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription(request)

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "cloud_stt_unavailable"


@pytest.mark.asyncio
async def test_legacy_or_wrong_family_evidence_cannot_activate_cloud_stt() -> None:
    request = _request()
    gate, readiness = _case(cloud=object())

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription(request)

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "cloud_stt_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "measured_at",
    (
        datetime(2026, 8, 26, 11, 59, 59, tzinfo=UTC),
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
    ),
)
async def test_cloud_stt_freshness_is_derived_from_trusted_clock(
    measured_at: datetime,
) -> None:
    request = _request()
    gate, readiness = _case(cloud=_cloud_stt_evidence(measured_at=measured_at))

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription(request)

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "cloud_stt_unavailable"


@pytest.mark.asyncio
async def test_cloud_stt_rejects_untrusted_clock_before_verifier() -> None:
    request = _request()
    gate, readiness = _case(
        cloud=_cloud_stt_evidence(),
        clock=FixedClock(datetime(2026, 8, 27, 12) + timedelta(seconds=1)),
    )

    with pytest.raises(RuntimeError, match="cloud_stt_unavailable"):
        await gate.require_cloud_transcription(request)

    assert not readiness.family_private_beta_ready
