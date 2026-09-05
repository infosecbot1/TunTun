from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from tuntun_core.services.providers.tts_activation import (
    CloudActivationReceipt,
    CloudRequestBoundTtsEvidence,
    CloudTtsActivationEvidenceVerifier,
    FailClosedCloudTtsActivationEvidenceVerifier,
    OfflineMacOSSayEvidence,
    TtsActivationGate,
)


class Probe:
    def __init__(self, value: object) -> None:
        self.value = value

    async def current_request_bound_receipt(self) -> object:
        return self.value

    async def current_receipt(self) -> object:
        return self.value


class Readiness:
    def __init__(self) -> None:
        self.tts_mode: str | None = None
        self.family_private_beta_ready = False
        self.withdrawn_reason: str | None = None

    def set_tts_mode(self, mode: str) -> None:
        self.tts_mode = mode
        self.family_private_beta_ready = True

    def withdraw(self, reason: str) -> None:
        self.withdrawn_reason = reason
        self.family_private_beta_ready = False


class FixedClock:
    def __init__(self, now: datetime | None = None) -> None:
        self._now = now or datetime(2026, 8, 27, 12, tzinfo=UTC)

    def now(self) -> datetime:
        return self._now


class AllowingTtsEvidenceVerifier:
    def __init__(self) -> None:
        self.evidence: list[CloudRequestBoundTtsEvidence] = []

    def require_bound_receipt(
        self,
        evidence: CloudRequestBoundTtsEvidence,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> CloudActivationReceipt:
        assert now == datetime(2026, 8, 27, 12, tzinfo=UTC)
        assert max_age_seconds == 86_400
        self.evidence.append(evidence)
        return CloudActivationReceipt(
            receipt_id=uuid4(),
            review_receipt_id=evidence.review_receipt_id,
            provenance_receipt_id=evidence.provenance_receipt_id,
            measured_at=evidence.measured_at,
            purpose="cloud_tts",
            provider=evidence.provider,
            model=evidence.model,
            provider_request_id=evidence.provider_request_id,
            request_capture_sha256_b64=evidence.request_capture_sha256_b64,
            response_capture_sha256_b64=evidence.pcm_capture_sha256_b64,
        )


class TamperingTtsEvidenceVerifier:
    def __init__(self, receipt: CloudActivationReceipt) -> None:
        self._receipt = receipt

    def require_bound_receipt(
        self,
        evidence: CloudRequestBoundTtsEvidence,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> CloudActivationReceipt:
        del evidence, now, max_age_seconds
        return self._receipt


def _case(
    *,
    cloud: object | None = None,
    offline: object | None = None,
    clock: FixedClock | None = None,
    verifier: CloudTtsActivationEvidenceVerifier | None = None,
) -> tuple[TtsActivationGate, Readiness]:
    readiness = Readiness()
    gate = TtsActivationGate(
        Probe(cloud),
        Probe(offline),
        verifier or AllowingTtsEvidenceVerifier(),
        clock or FixedClock(),
        readiness,
    )
    return gate, readiness


def _cloud_evidence(**overrides: object) -> CloudRequestBoundTtsEvidence:
    values: dict[str, object] = {
        "review_receipt_id": uuid4(),
        "provenance_receipt_id": uuid4(),
        "measured_at": datetime(2026, 8, 27, 12, tzinfo=UTC),
        "provider": "openai",
        "model": "tts-1",
        "provider_request_id": "req_tts_capture_v1",
        "accounting_basis": "request_bound_exact",
        "binary_response_has_usage": False,
        "character_limit": 4_096,
        "response_format": "pcm",
        "pcm_evidence_kind": "owner_retained_binary_capture",
        "pcm_sample_format": "s16le",
        "pcm_sample_rate_hz": 24_000,
        "pcm_channels": 1,
        "pcm_interleaved": False,
        "pcm_container": "raw",
        "request_capture_sha256_b64": "AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=",
        "pcm_capture_sha256_b64": "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=",
    }
    values.update(overrides)
    return CloudRequestBoundTtsEvidence(**cast(Any, values))


def _offline_evidence(**overrides: object) -> OfflineMacOSSayEvidence:
    values: dict[str, object] = {
        "review_receipt_id": uuid4(),
        "provenance_receipt_id": uuid4(),
        "measured_at": datetime(2026, 8, 27, tzinfo=UTC),
        "schema_version": "tuntun.offline-macos-say-tts-readiness.v1",
        "say_path": "/usr/bin/say",
        "afconvert_path": "/usr/bin/afconvert",
        "owner_license_accepted": True,
        "say_binary_sha256_b64": "A" * 43 + "=",
        "afconvert_binary_sha256_b64": "B" * 43 + "=",
        "fixed_binary_hashes_match": True,
        "english_voice_id": "Aman",
        "hindi_voice_id": "Lekha",
        "pcm_sample_format": "s16le",
        "pcm_sample_rate_hz": 24_000,
        "pcm_channels": 1,
        "pcm_interleaved": True,
        "pcm_container": "raw",
        "bilingual_quality_passed": True,
        "hinglish_quality_passed": True,
        "no_network_observed": True,
        "cold_restart_voice_presence_passed": True,
        "p95_first_audio_ms": 1_000,
        "p95_total_ms": 3_000,
        "is_current": True,
        "evidence_age_seconds": 0,
        "max_age_seconds": 86_400,
    }
    values.update(overrides)
    return OfflineMacOSSayEvidence(**cast(Any, values))


def test_tts_readiness_evidence_requires_explicit_reviewed_provenance() -> None:
    with pytest.raises(TypeError):
        CloudRequestBoundTtsEvidence()  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        OfflineMacOSSayEvidence()  # type: ignore[call-arg]


def test_cloud_tts_evidence_and_verifier_receipt_bind_capture_and_provider_request() -> None:
    assert {
        "provider_request_id",
        "request_capture_sha256_b64",
        "pcm_capture_sha256_b64",
    } <= set(CloudRequestBoundTtsEvidence.__annotations__)
    assert {
        "provider_request_id",
        "request_capture_sha256_b64",
        "response_capture_sha256_b64",
    } <= set(CloudActivationReceipt.__annotations__)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cloud", "offline", "expected"),
    (
        (_cloud_evidence(), None, "cloud_request_bound_exact"),
        (None, _offline_evidence(), "offline_macos_say"),
    ),
)
async def test_family_voice_requires_one_verified_branch(
    cloud: object | None,
    offline: object | None,
    expected: str,
) -> None:
    gate, readiness = _case(cloud=cloud, offline=offline)

    assert await gate.require_family_voice() == expected
    assert readiness.tts_mode == expected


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
async def test_cloud_tts_verifier_receipt_must_bind_review_provenance_and_measurement(
    tamper: str,
) -> None:
    evidence = _cloud_evidence()
    tampered = CloudActivationReceipt(
        receipt_id=UUID(int=0) if tamper == "receipt_id" else uuid4(),
        review_receipt_id=uuid4() if tamper == "review_receipt_id" else evidence.review_receipt_id,
        provenance_receipt_id=uuid4()
        if tamper == "provenance_receipt_id"
        else evidence.provenance_receipt_id,
        measured_at=evidence.measured_at + timedelta(seconds=1)
        if tamper == "measured_at"
        else evidence.measured_at,
        purpose="cloud_stt" if tamper == "purpose" else "cloud_tts",
        provider="other" if tamper == "provider" else evidence.provider,  # type: ignore[arg-type]
        model="gpt-transcribe" if tamper == "model" else evidence.model,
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
            else evidence.pcm_capture_sha256_b64
        ),
    )
    gate, readiness = _case(
        cloud=evidence,
        verifier=TamperingTtsEvidenceVerifier(tampered),
    )

    with pytest.raises(RuntimeError, match="family_voice_unavailable"):
        await gate.require_family_voice()

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "family_voice_unavailable"


@pytest.mark.asyncio
async def test_cloud_tts_remains_unavailable_without_authoritative_capture_verifier() -> None:
    gate, readiness = _case(
        cloud=_cloud_evidence(),
        verifier=FailClosedCloudTtsActivationEvidenceVerifier(),
    )

    with pytest.raises(RuntimeError, match="family_voice_unavailable"):
        await gate.require_family_voice()

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "family_voice_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize("character_limit", (4_000, 4_097, True))
async def test_cloud_tts_evidence_requires_exact_contract_limit(
    character_limit: object,
) -> None:
    gate, readiness = _case(
        cloud=replace(
            _cloud_evidence(),
            character_limit=cast(Any, character_limit),
        )
    )

    with pytest.raises(RuntimeError, match="family_voice_unavailable"):
        await gate.require_family_voice()

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "family_voice_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cloud_failure", "bad_value"),
    (
        ("provider_request_id", ""),
        ("provider_request_id", "req with space"),
        ("provider_request_id", "réq"),
        ("provider_request_id", "r" * 129),
        ("response_format", "wav"),
        ("pcm_evidence_kind", "official_docs_only"),
        ("pcm_sample_format", "float32_le"),
        ("binary_response_has_usage", True),
        ("pcm_sample_rate_hz", 16_000),
        ("pcm_sample_rate_hz", True),
        ("pcm_channels", 2),
        ("pcm_channels", True),
        ("pcm_interleaved", True),
        ("pcm_container", "wav"),
        ("request_capture_sha256_b64", ""),
        ("request_capture_sha256_b64", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
        (
            "request_capture_sha256_b64",
            "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQF=",
        ),
        ("pcm_capture_sha256_b64", ""),
        ("pcm_capture_sha256_b64", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
        ("pcm_capture_sha256_b64", "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQF="),
    ),
)
async def test_cloud_tts_evidence_requires_exact_raw_pcm_capture_binding(
    cloud_failure: str,
    bad_value: object,
) -> None:
    gate, readiness = _case(
        cloud=replace(_cloud_evidence(), **cast(Any, {cloud_failure: bad_value}))
    )

    with pytest.raises(RuntimeError, match="family_voice_unavailable"):
        await gate.require_family_voice()

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "family_voice_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cloud_failure", "bad_value"),
    (
        ("review_receipt_id", UUID(int=0)),
        ("provenance_receipt_id", UUID(int=0)),
        ("measured_at", datetime(2026, 8, 27)),
    ),
)
async def test_cloud_tts_evidence_requires_reviewed_current_provenance(
    cloud_failure: str,
    bad_value: object,
) -> None:
    gate, readiness = _case(
        cloud=replace(_cloud_evidence(), **cast(Any, {cloud_failure: bad_value}))
    )

    with pytest.raises(RuntimeError, match="family_voice_unavailable"):
        await gate.require_family_voice()

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "family_voice_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "measured_at",
    (
        datetime(2026, 8, 26, 11, 59, 59, tzinfo=UTC),
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
    ),
)
async def test_cloud_tts_freshness_is_derived_from_trusted_clock(
    measured_at: datetime,
) -> None:
    gate, readiness = _case(cloud=_cloud_evidence(measured_at=measured_at))

    with pytest.raises(RuntimeError, match="family_voice_unavailable"):
        await gate.require_family_voice()

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "family_voice_unavailable"


@pytest.mark.asyncio
async def test_cloud_tts_rejects_untrusted_clock_before_verifier() -> None:
    gate, readiness = _case(
        cloud=_cloud_evidence(),
        clock=FixedClock(datetime(2026, 8, 27, 12) + timedelta(seconds=1)),
    )

    with pytest.raises(RuntimeError, match="family_voice_unavailable"):
        await gate.require_family_voice()

    assert not readiness.family_private_beta_ready


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("offline_failure", "bad_value"),
    (
        ("review_receipt_id", UUID(int=0)),
        ("provenance_receipt_id", UUID(int=0)),
        ("measured_at", datetime(2026, 8, 27)),
        ("say_path", "/tmp/fake-say"),
        ("afconvert_path", "/tmp/fake-afconvert"),
        ("owner_license_accepted", False),
        ("say_binary_sha256_b64", ""),
        ("say_binary_sha256_b64", "!"),
        ("afconvert_binary_sha256_b64", ""),
        ("afconvert_binary_sha256_b64", "!"),
        ("fixed_binary_hashes_match", False),
        ("english_voice_id", ""),
        ("hindi_voice_id", ""),
        ("pcm_sample_format", "float32_le"),
        ("pcm_sample_rate_hz", 16_000),
        ("pcm_channels", 2),
        ("pcm_interleaved", False),
        ("pcm_container", "wav"),
        ("bilingual_quality_passed", False),
        ("hinglish_quality_passed", False),
        ("no_network_observed", False),
        ("cold_restart_voice_presence_passed", False),
        ("p95_first_audio_ms", 1_001),
        ("p95_total_ms", 3_001),
        ("is_current", False),
        ("evidence_age_seconds", 86_401),
        ("max_age_seconds", 604_800),
    ),
)
async def test_unproved_cloud_and_bad_offline_voice_block_stage_one(
    offline_failure: str,
    bad_value: object,
) -> None:
    gate, readiness = _case(
        offline=replace(_offline_evidence(), **cast(Any, {offline_failure: bad_value}))
    )

    with pytest.raises(RuntimeError, match="family_voice_unavailable"):
        await gate.require_family_voice()

    assert not readiness.family_private_beta_ready
    assert readiness.withdrawn_reason == "family_voice_unavailable"
