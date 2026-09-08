from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
from tuntun_contracts.provider import RouteAuthorization
from tuntun_contracts.speech import AudioFormat, AuthorizedTranscriptionRequest
from tuntun_core.services.providers.tts_activation import (
    CloudRequestBoundSttEvidence,
    CloudRequestBoundTtsEvidence,
    LocalCloudSttActivationEvidenceProbe,
    LocalCloudTtsActivationEvidenceProbe,
    ProductionCloudSttActivationEvidenceVerifier,
    ProductionCloudTtsActivationEvidenceVerifier,
    bind_cloud_stt_activation_evidence,
    bind_cloud_tts_activation_evidence,
    encode_cloud_stt_activation_evidence,
    encode_cloud_tts_activation_evidence,
)

NOW = datetime(2026, 8, 27, 12, tzinfo=UTC)
ROOT = b"K" * 32
KEY_ID = "cloud-activation-hmac-v1"


class FixedClock:
    def __init__(self, now: datetime = NOW) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class LocalSource:
    def __init__(self, value: bytes | str | None) -> None:
        self.value = value
        self.keys: list[str] = []

    async def read_current(self, key: str) -> bytes | str | None:
        self.keys.append(key)
        return self.value


def _sha(byte: int) -> str:
    return __import__("base64").b64encode(bytes([byte]) * 32).decode("ascii")


def _cloud_tts_evidence(**overrides: object) -> CloudRequestBoundTtsEvidence:
    values: dict[str, object] = {
        "review_receipt_id": uuid4(),
        "provenance_receipt_id": uuid4(),
        "measured_at": NOW,
        "provider": "openai",
        "model": "tts-1",
        "provider_request_id": "req_tts_activation_probe",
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
        "request_capture_sha256_b64": _sha(1),
        "pcm_capture_sha256_b64": _sha(2),
    }
    values.update(overrides)
    return CloudRequestBoundTtsEvidence(**cast(Any, values))


def _cloud_stt_evidence(**overrides: object) -> CloudRequestBoundSttEvidence:
    values: dict[str, object] = {
        "review_receipt_id": uuid4(),
        "provenance_receipt_id": uuid4(),
        "measured_at": NOW,
        "provider": "openai",
        "model": "gpt-transcribe",
        "purpose": "cloud_stt",
        "endpoint_path": "/audio/transcriptions",
        "method": "POST",
        "provider_request_id": "req_stt_activation_probe",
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
        "request_capture_sha256_b64": _sha(3),
        "response_capture_sha256_b64": _sha(4),
    }
    values.update(overrides)
    return CloudRequestBoundSttEvidence(**cast(Any, values))


def _request() -> AuthorizedTranscriptionRequest:
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="route-hmac-v1",
        value_b64=_sha(5),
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
        expires_at=NOW + timedelta(seconds=30),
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


def _bind_tts(evidence: CloudRequestBoundTtsEvidence) -> CloudRequestBoundTtsEvidence:
    return bind_cloud_tts_activation_evidence(
        evidence,
        receipt_id=uuid4(),
        issued_at=NOW,
        expires_at=NOW + timedelta(minutes=5),
        commitment_root=ROOT,
        key_id=KEY_ID,
    )


def _bind_stt(evidence: CloudRequestBoundSttEvidence) -> CloudRequestBoundSttEvidence:
    return bind_cloud_stt_activation_evidence(
        evidence,
        receipt_id=uuid4(),
        issued_at=NOW,
        expires_at=NOW + timedelta(minutes=5),
        commitment_root=ROOT,
        key_id=KEY_ID,
    )


@pytest.mark.asyncio
async def test_tts_probe_reads_bounded_canonical_local_signed_receipt() -> None:
    verifier = ProductionCloudTtsActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    signed = _bind_tts(_cloud_tts_evidence())
    raw = encode_cloud_tts_activation_evidence(signed)
    source = LocalSource(raw)

    observed = await LocalCloudTtsActivationEvidenceProbe(
        source,
        verifier,
        FixedClock(),
    ).current_request_bound_receipt()
    receipt = verifier.require_bound_receipt(observed, now=NOW, max_age_seconds=86_400)

    assert observed == signed
    assert source.keys == ["provider.openai.cloud_tts.activation.current"]
    assert receipt.receipt_id == signed.receipt_id
    assert receipt.response_capture_sha256_b64 == signed.pcm_capture_sha256_b64
    assert b"private child phrase" not in raw


@pytest.mark.asyncio
async def test_stt_probe_and_verifier_bind_local_receipt_to_authorized_request() -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    signed = _bind_stt(_cloud_stt_evidence())
    source = LocalSource(encode_cloud_stt_activation_evidence(signed))

    observed = await LocalCloudSttActivationEvidenceProbe(
        source,
        verifier,
        FixedClock(),
    ).current_request_bound_receipt()
    receipt = verifier.require_bound_receipt(
        observed,
        _request(),
        now=NOW,
        max_age_seconds=86_400,
    )

    assert observed == signed
    assert source.keys == ["provider.openai.cloud_stt.activation.current"]
    assert receipt.receipt_id == signed.receipt_id
    assert receipt.response_capture_sha256_b64 == signed.response_capture_sha256_b64


def test_stt_verifier_rejects_authorized_request_drift_before_activation() -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    signed = _bind_stt(_cloud_stt_evidence())
    request = _request()
    wrong_route = RouteAuthorization.model_validate(
        request.route.model_dump(mode="python") | {"model": "gpt-4o-transcribe"}
    )
    wrong_request = AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"route": wrong_route}
    )

    with pytest.raises(PermissionError, match="cloud_stt_activation_evidence_unavailable"):
        verifier.require_bound_receipt(signed, wrong_request, now=NOW, max_age_seconds=86_400)


@pytest.mark.parametrize(
    "tampered",
    (
        lambda value: replace(value, request_capture_sha256_b64=_sha(9)),
        lambda value: replace(value, receipt_hmac_b64=_sha(9)),
        lambda value: replace(value, measured_at=NOW - timedelta(days=2)),
        lambda value: replace(value, expires_at=NOW),
    ),
)
def test_tts_verifier_fails_closed_for_tampered_stale_or_expired_receipts(
    tampered: Any,
) -> None:
    verifier = ProductionCloudTtsActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    evidence = tampered(_bind_tts(_cloud_tts_evidence()))

    with pytest.raises(PermissionError) as caught:
        verifier.require_bound_receipt(evidence, now=NOW, max_age_seconds=86_400)

    assert "private child phrase" not in str(caught.value)
    assert caught.value.__cause__ is None


@pytest.mark.asyncio
async def test_stt_probe_fails_closed_for_missing_oversized_contentful_or_forged_records() -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    signed = _bind_stt(_cloud_stt_evidence())
    raw = encode_cloud_stt_activation_evidence(signed)
    contentful = json.loads(raw)
    contentful["transcript"] = "private child phrase"
    cases = (
        None,
        b"",
        b"{" + (b'"padding":' + b'"x"' * 8_200) + b"}",
        canonical_mapping_bytes(contentful),
        raw.replace(signed.receipt_hmac_b64.encode("ascii"), _sha(7).encode("ascii")),
        raw.replace(b'":"', b'": "'),
    )

    for payload in cases:
        with pytest.raises(PermissionError) as caught:
            await LocalCloudSttActivationEvidenceProbe(
                LocalSource(cast(bytes | None, payload)),
                verifier,
                FixedClock(),
            ).current_request_bound_receipt()
        assert "private child phrase" not in str(caught.value)
        assert caught.value.__cause__ is None


def test_production_verifiers_reject_unbound_diagnostic_dataclasses() -> None:
    tts_verifier = ProductionCloudTtsActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    stt_verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )

    with pytest.raises(PermissionError, match="cloud_tts_activation_evidence_unavailable"):
        tts_verifier.require_bound_receipt(
            _cloud_tts_evidence(),
            now=NOW,
            max_age_seconds=86_400,
        )
    with pytest.raises(PermissionError, match="cloud_stt_activation_evidence_unavailable"):
        stt_verifier.require_bound_receipt(
            _cloud_stt_evidence(),
            _request(),
            now=NOW,
            max_age_seconds=86_400,
        )
