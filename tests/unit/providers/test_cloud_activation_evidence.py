from __future__ import annotations

import base64
import json
from collections.abc import Callable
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
    return base64.b64encode(bytes([byte]) * 32).decode("ascii")


def _commitment(byte: int) -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="route-hmac-v1",
        value_b64=_sha(byte),
    )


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
    commitment = _commitment(5)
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


def _bind_stt(
    evidence: CloudRequestBoundSttEvidence,
) -> CloudRequestBoundSttEvidence:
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
async def test_stt_probe_and_verifier_bind_local_receipt_to_static_capability_contract() -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    request = _request()
    signed = _bind_stt(_cloud_stt_evidence())
    source = LocalSource(encode_cloud_stt_activation_evidence(signed))

    observed = await LocalCloudSttActivationEvidenceProbe(
        source,
        verifier,
        FixedClock(),
    ).current_request_bound_receipt()
    receipt = verifier.require_bound_receipt(
        observed,
        request,
        now=NOW,
        max_age_seconds=86_400,
    )

    assert observed == signed
    assert source.keys == ["provider.openai.cloud_stt.activation.current"]
    assert receipt.receipt_id == signed.receipt_id
    assert receipt.request_capture_sha256_b64 == signed.request_capture_sha256_b64
    assert receipt.response_capture_sha256_b64 == signed.response_capture_sha256_b64


def test_stt_static_activation_evidence_authorizes_multiple_distinct_valid_requests() -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    first_request = _request()
    second_request = _request()
    signed = _bind_stt(_cloud_stt_evidence())

    assert first_request.request_id != second_request.request_id
    assert first_request.turn_id != second_request.turn_id
    assert first_request.route.authorization_id != second_request.route.authorization_id
    assert signed.request_capture_sha256_b64 == _sha(3)
    assert signed.response_capture_sha256_b64 == _sha(4)

    first_receipt = verifier.require_bound_receipt(
        signed,
        first_request,
        now=NOW,
        max_age_seconds=86_400,
    )
    second_receipt = verifier.require_bound_receipt(
        signed,
        second_request,
        now=NOW,
        max_age_seconds=86_400,
    )

    assert first_receipt.receipt_id == signed.receipt_id
    assert second_receipt.receipt_id == signed.receipt_id
    assert first_receipt.request_capture_sha256_b64 == signed.request_capture_sha256_b64
    assert second_receipt.request_capture_sha256_b64 == signed.request_capture_sha256_b64


def _with_route_model_substitution(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    wrong_route = RouteAuthorization.model_validate(
        request.route.model_dump(mode="python") | {"model": "gpt-4o-transcribe"}
    )
    return AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"route": wrong_route}
    )


def _with_audio_format_substitution(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    wrong_format = AudioFormat(
        sample_format="s16le",
        sample_rate_hz=24_000,
        channels=1,
        interleaved=False,
        channel_layout="mono",
    )
    return AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"audio_format": wrong_format}
    )


def _with_file_payload_over_contract(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    return request.model_copy(update={"audio_bytes": 8_388_565})


def _with_duration_over_contract(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    return request.model_copy(update={"duration_ms": 90_001})


def _with_language_hint_over_contract(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    return request.model_copy(update={"language_hints": ("en", "hi", "en")})


@pytest.mark.parametrize(
    "mutate",
    (
        _with_route_model_substitution,
        _with_audio_format_substitution,
        _with_file_payload_over_contract,
        _with_duration_over_contract,
        _with_language_hint_over_contract,
    ),
)
def test_stt_verifier_rejects_request_contract_drift_outside_static_capability(
    mutate: Callable[[AuthorizedTranscriptionRequest], AuthorizedTranscriptionRequest],
) -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    signed = _bind_stt(_cloud_stt_evidence())

    with pytest.raises(PermissionError, match="cloud_stt_activation_evidence_unavailable"):
        verifier.require_bound_receipt(
            signed,
            mutate(_request()),
            now=NOW,
            max_age_seconds=86_400,
        )


def test_production_verifiers_require_exact_runtime_schema_version() -> None:
    tts_verifier = ProductionCloudTtsActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    stt_verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    request = _request()

    with pytest.raises(PermissionError, match="cloud_tts_activation_evidence_unavailable"):
        tts_verifier.require_bound_receipt(
            replace(_bind_tts(_cloud_tts_evidence()), schema_version=None),
            now=NOW,
            max_age_seconds=86_400,
        )
    with pytest.raises(PermissionError, match="cloud_stt_activation_evidence_unavailable"):
        stt_verifier.require_bound_receipt(
            replace(_bind_stt(_cloud_stt_evidence()), schema_version=None),
            request,
            now=NOW,
            max_age_seconds=86_400,
        )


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


@pytest.mark.parametrize(
    "tampered",
    (
        lambda value: replace(value, request_capture_sha256_b64=_sha(9)),
        lambda value: replace(value, response_capture_sha256_b64=_sha(9)),
        lambda value: replace(value, receipt_hmac_b64=_sha(9)),
        lambda value: replace(value, measured_at=NOW - timedelta(days=2)),
        lambda value: replace(value, expires_at=NOW),
    ),
)
def test_stt_verifier_fails_closed_for_tampered_stale_or_expired_receipts(
    tampered: Any,
) -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    evidence = tampered(_bind_stt(_cloud_stt_evidence()))

    with pytest.raises(PermissionError) as caught:
        verifier.require_bound_receipt(evidence, _request(), now=NOW, max_age_seconds=86_400)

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
    assert signed.receipt_hmac_b64 is not None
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
                LocalSource(payload),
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
