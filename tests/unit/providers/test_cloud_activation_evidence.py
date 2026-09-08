from __future__ import annotations

import base64
import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any, cast
from uuid import UUID, uuid4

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


def _commitment_values(commitment: Commitment) -> dict[str, str]:
    return {
        "algorithm": commitment.algorithm,
        "key_id": commitment.key_id,
        "value_b64": commitment.value_b64,
    }


def _optional_commitment_values(commitment: Commitment | None) -> dict[str, str] | None:
    if commitment is None:
        return None
    return _commitment_values(commitment)


def _stt_request_binding_values(request: AuthorizedTranscriptionRequest) -> dict[str, object]:
    return {
        "schema_version": "tuntun.cloud-stt-authorized-request-binding.v1",
        "request_id": request.request_id,
        "turn_id": request.turn_id,
        "audio_format": {
            "sample_format": request.audio_format.sample_format,
            "sample_rate_hz": request.audio_format.sample_rate_hz,
            "channels": request.audio_format.channels,
            "interleaved": request.audio_format.interleaved,
            "channel_layout": request.audio_format.channel_layout,
        },
        "audio_commitment": _commitment_values(request.audio_commitment),
        "audio_bytes": request.audio_bytes,
        "duration_ms": request.duration_ms,
        "language_hints": request.language_hints,
        "route": {
            "authorization_id": request.route.authorization_id,
            "request_id": request.route.request_id,
            "attempt_id": request.route.attempt_id,
            "purpose": request.route.purpose,
            "household_id": request.route.household_id,
            "subject_id": request.route.subject_id,
            "session_id": request.route.session_id,
            "turn_id": request.route.turn_id,
            "provider": request.route.provider,
            "model": request.route.model,
            "request_commitment": _commitment_values(request.route.request_commitment),
            "max_input_bytes": request.route.max_input_bytes,
            "max_input_units": request.route.max_input_units,
            "privacy_receipt_id": request.route.privacy_receipt_id,
            "consent_receipt_ids": request.route.consent_receipt_ids,
            "budget_reservation_id": request.route.budget_reservation_id,
            "maximum_sensitivity": request.route.maximum_sensitivity,
            "sanitized_input_commitment": _optional_commitment_values(
                request.route.sanitized_input_commitment
            ),
            "qwen_fallback_claim_id": request.route.qwen_fallback_claim_id,
            "expires_at": request.route.expires_at,
        },
    }


def _stt_request_capture_sha256_b64(request: AuthorizedTranscriptionRequest) -> str:
    digest = sha256(canonical_mapping_bytes(_stt_request_binding_values(request))).digest()
    return base64.b64encode(digest).decode("ascii")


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
    request: AuthorizedTranscriptionRequest,
) -> CloudRequestBoundSttEvidence:
    return bind_cloud_stt_activation_evidence(
        replace(
            evidence,
            request_capture_sha256_b64=_stt_request_capture_sha256_b64(request),
        ),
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
    request = _request()
    signed = _bind_stt(_cloud_stt_evidence(), request)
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
    assert receipt.response_capture_sha256_b64 == signed.response_capture_sha256_b64


def test_stt_verifier_rejects_authorized_request_drift_before_activation() -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    request = _request()
    signed = _bind_stt(_cloud_stt_evidence(), request)
    wrong_route = RouteAuthorization.model_validate(
        request.route.model_dump(mode="python") | {"model": "gpt-4o-transcribe"}
    )
    wrong_request = AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"route": wrong_route}
    )

    with pytest.raises(PermissionError, match="cloud_stt_activation_evidence_unavailable"):
        verifier.require_bound_receipt(signed, wrong_request, now=NOW, max_age_seconds=86_400)


def _with_request_id_substitution(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    replacement = uuid4()
    route = RouteAuthorization.model_validate(
        request.route.model_dump(mode="python") | {"request_id": replacement}
    )
    return AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"request_id": replacement, "route": route}
    )


def _with_turn_id_substitution(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    replacement = uuid4()
    route = RouteAuthorization.model_validate(
        request.route.model_dump(mode="python") | {"turn_id": replacement}
    )
    return AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"turn_id": replacement, "route": route}
    )


def _with_attempt_id_substitution(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    route = RouteAuthorization.model_validate(
        request.route.model_dump(mode="python") | {"attempt_id": uuid4()}
    )
    return AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"route": route}
    )


def _with_authorization_id_substitution(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    route = RouteAuthorization.model_validate(
        request.route.model_dump(mode="python") | {"authorization_id": uuid4()}
    )
    return AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"route": route}
    )


def _with_audio_commitment_substitution(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    commitment = _commitment(6)
    route = RouteAuthorization.model_validate(
        request.route.model_dump(mode="python") | {"request_commitment": commitment}
    )
    return AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python")
        | {"audio_commitment": commitment, "route": route}
    )


def _with_sanitized_input_commitment(
    request: AuthorizedTranscriptionRequest,
    commitment: Commitment,
) -> AuthorizedTranscriptionRequest:
    route = RouteAuthorization.model_validate(
        request.route.model_dump(mode="python") | {"sanitized_input_commitment": commitment}
    )
    return AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"route": route}
    )


def _with_sanitized_input_commitment_substitution(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    return _with_sanitized_input_commitment(request, _commitment(7))


def _without_sanitized_input_commitment(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    route = RouteAuthorization.model_validate(
        request.route.model_dump(mode="python") | {"sanitized_input_commitment": None}
    )
    return AuthorizedTranscriptionRequest.model_validate(
        request.model_dump(mode="python") | {"route": route}
    )


def _with_constructed_qwen_fallback_claim_id(
    request: AuthorizedTranscriptionRequest,
    fallback_claim_id: UUID,
) -> AuthorizedTranscriptionRequest:
    route = request.route.model_copy(update={"qwen_fallback_claim_id": fallback_claim_id})
    return request.model_copy(update={"route": route})


def _with_qwen_fallback_claim_id_substitution(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    return _with_constructed_qwen_fallback_claim_id(request, uuid4())


def _without_constructed_qwen_fallback_claim_id(
    request: AuthorizedTranscriptionRequest,
) -> AuthorizedTranscriptionRequest:
    route = request.route.model_copy(update={"qwen_fallback_claim_id": None})
    return request.model_copy(update={"route": route})


@pytest.mark.parametrize(
    "substitute",
    (
        _with_request_id_substitution,
        _with_turn_id_substitution,
        _with_attempt_id_substitution,
        _with_authorization_id_substitution,
        _with_audio_commitment_substitution,
        _with_sanitized_input_commitment_substitution,
        _with_qwen_fallback_claim_id_substitution,
    ),
)
def test_stt_verifier_rejects_same_shape_authorized_request_replay(
    substitute: Callable[[AuthorizedTranscriptionRequest], AuthorizedTranscriptionRequest],
) -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    request = _request()
    signed = _bind_stt(_cloud_stt_evidence(), request)

    with pytest.raises(PermissionError, match="cloud_stt_activation_evidence_unavailable"):
        verifier.require_bound_receipt(
            signed,
            substitute(request),
            now=NOW,
            max_age_seconds=86_400,
        )


def test_stt_verifier_rejects_distinct_sanitized_input_commitment_replay() -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    request = _with_sanitized_input_commitment(_request(), _commitment(8))
    signed = _bind_stt(_cloud_stt_evidence(), request)
    replay = _with_sanitized_input_commitment(request, _commitment(9))

    receipt = verifier.require_bound_receipt(signed, request, now=NOW, max_age_seconds=86_400)
    assert receipt.request_capture_sha256_b64 == signed.request_capture_sha256_b64
    with pytest.raises(PermissionError, match="cloud_stt_activation_evidence_unavailable"):
        verifier.require_bound_receipt(
            signed,
            replay,
            now=NOW,
            max_age_seconds=86_400,
        )


@pytest.mark.parametrize(
    ("authorized_request", "replay"),
    (
        (
            _with_sanitized_input_commitment(_request(), _commitment(10)),
            _without_sanitized_input_commitment,
        ),
        (
            _with_constructed_qwen_fallback_claim_id(_request(), uuid4()),
            _without_constructed_qwen_fallback_claim_id,
        ),
    ),
)
def test_stt_verifier_rejects_optional_route_field_removal_replay(
    authorized_request: AuthorizedTranscriptionRequest,
    replay: Callable[[AuthorizedTranscriptionRequest], AuthorizedTranscriptionRequest],
) -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    signed = _bind_stt(_cloud_stt_evidence(), authorized_request)

    with pytest.raises(PermissionError, match="cloud_stt_activation_evidence_unavailable"):
        verifier.require_bound_receipt(
            signed,
            replay(authorized_request),
            now=NOW,
            max_age_seconds=86_400,
        )


def test_stt_request_binding_tracks_every_authorized_request_field() -> None:
    request_binding = _stt_request_binding_values(_request())
    route_binding = request_binding["route"]
    audio_format_binding = request_binding["audio_format"]
    audio_commitment_binding = request_binding["audio_commitment"]

    assert set(request_binding) == set(AuthorizedTranscriptionRequest.model_fields) | {
        "schema_version",
    }
    assert isinstance(route_binding, dict)
    assert set(route_binding) == set(RouteAuthorization.model_fields)
    assert isinstance(audio_format_binding, dict)
    assert set(audio_format_binding) == set(AudioFormat.model_fields)
    assert isinstance(audio_commitment_binding, dict)
    assert set(audio_commitment_binding) == set(Commitment.model_fields)
    route_commitment_binding = route_binding["request_commitment"]
    assert isinstance(route_commitment_binding, dict)
    assert set(route_commitment_binding) == set(Commitment.model_fields)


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
            replace(_bind_stt(_cloud_stt_evidence(), request), schema_version=None),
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


@pytest.mark.asyncio
async def test_stt_probe_fails_closed_for_missing_oversized_contentful_or_forged_records() -> None:
    verifier = ProductionCloudSttActivationEvidenceVerifier(
        commitment_root=ROOT,
        key_id=KEY_ID,
    )
    signed = _bind_stt(_cloud_stt_evidence(), _request())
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
