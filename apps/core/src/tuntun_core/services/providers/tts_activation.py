from __future__ import annotations

import base64
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Annotated, Any, Literal, Protocol, Self, TypeGuard
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator, model_validator
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
    validate_canonical_base64,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.speech import PCM16_MONO_WAV_HEADER_BYTES, AuthorizedTranscriptionRequest

_CLOUD_ACTIVATION_EVIDENCE_MAX_BYTES = 8_192
_TTS_EVIDENCE_KEY = "provider.openai.cloud_tts.activation.current"
_STT_EVIDENCE_KEY = "provider.openai.cloud_stt.activation.current"
_TTS_EVIDENCE_SCHEMA = "tuntun.cloud-tts-activation-evidence.v1"
_STT_EVIDENCE_SCHEMA = "tuntun.cloud-stt-activation-evidence.v1"
_STT_REQUEST_BINDING_SCHEMA = "tuntun.cloud-stt-authorized-request-binding.v1"
_TTS_RECEIPT_PURPOSE = "cloud-tts-activation-evidence.v1"
_STT_RECEIPT_PURPOSE = "cloud-stt-activation-evidence.v1"
_TTS_ERROR = "cloud_tts_activation_evidence_unavailable"
_STT_ERROR = "cloud_stt_activation_evidence_unavailable"


@dataclass(frozen=True, slots=True)
class CloudRequestBoundTtsEvidence:
    review_receipt_id: UUID
    provenance_receipt_id: UUID
    measured_at: datetime
    provider: Literal["openai"]
    model: Literal["tts-1"]
    provider_request_id: str
    accounting_basis: Literal["request_bound_exact"]
    binary_response_has_usage: bool
    character_limit: int
    response_format: Literal["pcm"]
    pcm_evidence_kind: Literal["owner_retained_binary_capture"]
    pcm_sample_format: Literal["s16le"]
    pcm_sample_rate_hz: int
    pcm_channels: int
    pcm_interleaved: bool
    pcm_container: Literal["raw"]
    request_capture_sha256_b64: str
    pcm_capture_sha256_b64: str
    schema_version: Literal["tuntun.cloud-tts-activation-evidence.v1"] | None = None
    receipt_id: UUID | None = None
    issued_at: datetime | None = None
    expires_at: datetime | None = None
    receipt_hmac_key_id: str | None = None
    receipt_hmac_b64: str | None = None


@dataclass(frozen=True, slots=True)
class CloudRequestBoundSttEvidence:
    review_receipt_id: UUID
    provenance_receipt_id: UUID
    measured_at: datetime
    provider: Literal["openai"]
    model: Literal["gpt-transcribe"]
    purpose: Literal["cloud_stt"]
    endpoint_path: Literal["/audio/transcriptions"]
    method: Literal["POST"]
    provider_request_id: str
    request_transport: Literal["multipart/form-data"]
    request_file_container: Literal["wav"]
    request_file_content_type: Literal["audio/wav"]
    request_file_name: Literal["turn.wav"]
    source_sample_format: Literal["s16le"]
    source_sample_rate_hz: int
    source_channels: int
    source_interleaved: bool
    source_channel_layout: Literal["mono"]
    max_audio_bytes: int
    max_audio_millis: int
    language_hints_parameter: Literal["languages"]
    language_hints_max_count: int
    chunking_strategy_parameter_sent: bool
    keywords_parameter_sent: bool
    known_speaker_names_parameter_sent: bool
    known_speaker_references_parameter_sent: bool
    language_parameter_sent: bool
    response_format: Literal["json"]
    stream_parameter_sent: bool
    include_parameter_sent: bool
    prompt_parameter_sent: bool
    timestamp_granularities_parameter_sent: bool
    response_usage_basis: Literal["duration"]
    response_max_bytes: int
    request_capture_sha256_b64: str
    response_capture_sha256_b64: str
    schema_version: Literal["tuntun.cloud-stt-activation-evidence.v1"] | None = None
    receipt_id: UUID | None = None
    issued_at: datetime | None = None
    expires_at: datetime | None = None
    receipt_hmac_key_id: str | None = None
    receipt_hmac_b64: str | None = None


@dataclass(frozen=True, slots=True)
class CloudActivationReceipt:
    receipt_id: UUID
    review_receipt_id: UUID
    provenance_receipt_id: UUID
    measured_at: datetime
    purpose: Literal["cloud_stt", "cloud_tts"]
    provider: Literal["openai"]
    model: Literal["gpt-transcribe", "tts-1"]
    provider_request_id: str
    request_capture_sha256_b64: str
    response_capture_sha256_b64: str


@dataclass(frozen=True, slots=True)
class OfflineMacOSSayEvidence:
    review_receipt_id: UUID
    provenance_receipt_id: UUID
    measured_at: datetime
    schema_version: Literal["tuntun.offline-macos-say-tts-readiness.v1"]
    say_path: str
    afconvert_path: str
    owner_license_accepted: bool
    say_binary_sha256_b64: str
    afconvert_binary_sha256_b64: str
    fixed_binary_hashes_match: bool
    english_voice_id: str
    hindi_voice_id: str
    pcm_sample_format: Literal["s16le"]
    pcm_sample_rate_hz: int
    pcm_channels: int
    pcm_interleaved: bool
    pcm_container: Literal["raw"]
    bilingual_quality_passed: bool
    hinglish_quality_passed: bool
    no_network_observed: bool
    cold_restart_voice_presence_passed: bool
    p95_first_audio_ms: int
    p95_total_ms: int
    is_current: bool
    evidence_age_seconds: int
    max_age_seconds: int


class CloudActivationEvidenceSource(Protocol):
    async def read_current(self, key: str) -> bytes | str | None: ...


class _CloudActivationEvidenceRecordBase(ContractModel):
    receipt_id: UUID
    review_receipt_id: UUID
    provenance_receipt_id: UUID
    measured_at: AwareDatetime
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    provider: Literal["openai"]
    model: str
    provider_request_id: Annotated[str, Field(pattern=r"^[!-~]{1,128}$")]
    request_capture_sha256_b64: str = Field(pattern=r"^[A-Za-z0-9+/]{43}=$")
    receipt_hmac_key_id: str = Field(
        min_length=8,
        max_length=128,
        pattern=r"^[A-Za-z0-9_.:-]+$",
    )
    receipt_hmac_b64: str = Field(pattern=r"^[A-Za-z0-9+/]{43}=$")

    @field_validator(
        "request_capture_sha256_b64",
        "pcm_capture_sha256_b64",
        "response_capture_sha256_b64",
        "receipt_hmac_b64",
        check_fields=False,
    )
    @classmethod
    def canonical_nonzero_digest(cls, value: str) -> str:
        validate_canonical_base64(value, expected_bytes=32, label="cloud activation digest")
        if base64.b64decode(value, validate=True) == b"\x00" * 32:
            raise ValueError("cloud activation digest must be nonzero")
        return value

    @model_validator(mode="after")
    def receipt_window_is_ordered(self) -> Self:
        measured_at = self.measured_at.astimezone(UTC)
        issued_at = self.issued_at.astimezone(UTC)
        expires_at = self.expires_at.astimezone(UTC)
        if (
            self.receipt_id.int == 0
            or self.review_receipt_id.int == 0
            or self.provenance_receipt_id.int == 0
            or not measured_at <= issued_at < expires_at
        ):
            raise ValueError("cloud activation receipt window invalid")
        return self


class CloudTtsActivationEvidenceRecordV1(_CloudActivationEvidenceRecordBase):
    schema_version: Literal["tuntun.cloud-tts-activation-evidence.v1"]
    model: Literal["tts-1"]
    accounting_basis: Literal["request_bound_exact"]
    binary_response_has_usage: Literal[False]
    character_limit: Literal[4096]
    response_format: Literal["pcm"]
    pcm_evidence_kind: Literal["owner_retained_binary_capture"]
    pcm_sample_format: Literal["s16le"]
    pcm_sample_rate_hz: Literal[24000]
    pcm_channels: Literal[1]
    pcm_interleaved: Literal[False]
    pcm_container: Literal["raw"]
    pcm_capture_sha256_b64: str = Field(pattern=r"^[A-Za-z0-9+/]{43}=$")

    def to_runtime_evidence(self) -> CloudRequestBoundTtsEvidence:
        return CloudRequestBoundTtsEvidence(
            review_receipt_id=self.review_receipt_id,
            provenance_receipt_id=self.provenance_receipt_id,
            measured_at=self.measured_at.astimezone(UTC),
            provider=self.provider,
            model=self.model,
            provider_request_id=self.provider_request_id,
            accounting_basis=self.accounting_basis,
            binary_response_has_usage=self.binary_response_has_usage,
            character_limit=self.character_limit,
            response_format=self.response_format,
            pcm_evidence_kind=self.pcm_evidence_kind,
            pcm_sample_format=self.pcm_sample_format,
            pcm_sample_rate_hz=self.pcm_sample_rate_hz,
            pcm_channels=self.pcm_channels,
            pcm_interleaved=self.pcm_interleaved,
            pcm_container=self.pcm_container,
            request_capture_sha256_b64=self.request_capture_sha256_b64,
            pcm_capture_sha256_b64=self.pcm_capture_sha256_b64,
            schema_version=self.schema_version,
            receipt_id=self.receipt_id,
            issued_at=self.issued_at.astimezone(UTC),
            expires_at=self.expires_at.astimezone(UTC),
            receipt_hmac_key_id=self.receipt_hmac_key_id,
            receipt_hmac_b64=self.receipt_hmac_b64,
        )


class CloudSttActivationEvidenceRecordV1(_CloudActivationEvidenceRecordBase):
    schema_version: Literal["tuntun.cloud-stt-activation-evidence.v1"]
    model: Literal["gpt-transcribe"]
    purpose: Literal["cloud_stt"]
    endpoint_path: Literal["/audio/transcriptions"]
    method: Literal["POST"]
    request_transport: Literal["multipart/form-data"]
    request_file_container: Literal["wav"]
    request_file_content_type: Literal["audio/wav"]
    request_file_name: Literal["turn.wav"]
    source_sample_format: Literal["s16le"]
    source_sample_rate_hz: Literal[16000]
    source_channels: Literal[1]
    source_interleaved: Literal[False]
    source_channel_layout: Literal["mono"]
    max_audio_bytes: Literal[8388608]
    max_audio_millis: Literal[90000]
    language_hints_parameter: Literal["languages"]
    language_hints_max_count: Literal[2]
    chunking_strategy_parameter_sent: Literal[False]
    keywords_parameter_sent: Literal[False]
    known_speaker_names_parameter_sent: Literal[False]
    known_speaker_references_parameter_sent: Literal[False]
    language_parameter_sent: Literal[False]
    response_format: Literal["json"]
    stream_parameter_sent: Literal[False]
    include_parameter_sent: Literal[False]
    prompt_parameter_sent: Literal[False]
    timestamp_granularities_parameter_sent: Literal[False]
    response_usage_basis: Literal["duration"]
    response_max_bytes: Literal[1048576]
    response_capture_sha256_b64: str = Field(pattern=r"^[A-Za-z0-9+/]{43}=$")

    def to_runtime_evidence(self) -> CloudRequestBoundSttEvidence:
        return CloudRequestBoundSttEvidence(
            review_receipt_id=self.review_receipt_id,
            provenance_receipt_id=self.provenance_receipt_id,
            measured_at=self.measured_at.astimezone(UTC),
            provider=self.provider,
            model=self.model,
            purpose=self.purpose,
            endpoint_path=self.endpoint_path,
            method=self.method,
            provider_request_id=self.provider_request_id,
            request_transport=self.request_transport,
            request_file_container=self.request_file_container,
            request_file_content_type=self.request_file_content_type,
            request_file_name=self.request_file_name,
            source_sample_format=self.source_sample_format,
            source_sample_rate_hz=self.source_sample_rate_hz,
            source_channels=self.source_channels,
            source_interleaved=self.source_interleaved,
            source_channel_layout=self.source_channel_layout,
            max_audio_bytes=self.max_audio_bytes,
            max_audio_millis=self.max_audio_millis,
            language_hints_parameter=self.language_hints_parameter,
            language_hints_max_count=self.language_hints_max_count,
            chunking_strategy_parameter_sent=self.chunking_strategy_parameter_sent,
            keywords_parameter_sent=self.keywords_parameter_sent,
            known_speaker_names_parameter_sent=self.known_speaker_names_parameter_sent,
            known_speaker_references_parameter_sent=self.known_speaker_references_parameter_sent,
            language_parameter_sent=self.language_parameter_sent,
            response_format=self.response_format,
            stream_parameter_sent=self.stream_parameter_sent,
            include_parameter_sent=self.include_parameter_sent,
            prompt_parameter_sent=self.prompt_parameter_sent,
            timestamp_granularities_parameter_sent=self.timestamp_granularities_parameter_sent,
            response_usage_basis=self.response_usage_basis,
            response_max_bytes=self.response_max_bytes,
            request_capture_sha256_b64=self.request_capture_sha256_b64,
            response_capture_sha256_b64=self.response_capture_sha256_b64,
            schema_version=self.schema_version,
            receipt_id=self.receipt_id,
            issued_at=self.issued_at.astimezone(UTC),
            expires_at=self.expires_at.astimezone(UTC),
            receipt_hmac_key_id=self.receipt_hmac_key_id,
            receipt_hmac_b64=self.receipt_hmac_b64,
        )


class Clock(Protocol):
    def now(self) -> datetime: ...


class CloudTtsActivationEvidenceVerifier(Protocol):
    def require_bound_receipt(
        self,
        evidence: CloudRequestBoundTtsEvidence,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> CloudActivationReceipt: ...


class CloudSttActivationEvidenceVerifier(Protocol):
    def require_bound_receipt(
        self,
        evidence: CloudRequestBoundSttEvidence,
        request: AuthorizedTranscriptionRequest,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> CloudActivationReceipt: ...


class FailClosedCloudTtsActivationEvidenceVerifier:
    def require_bound_receipt(
        self,
        evidence: CloudRequestBoundTtsEvidence,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> CloudActivationReceipt:
        del evidence, now, max_age_seconds
        raise PermissionError("cloud_tts_activation_evidence_unavailable")


class FailClosedCloudSttActivationEvidenceVerifier:
    def require_bound_receipt(
        self,
        evidence: CloudRequestBoundSttEvidence,
        request: AuthorizedTranscriptionRequest,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> CloudActivationReceipt:
        del evidence, request, now, max_age_seconds
        raise PermissionError("cloud_stt_activation_evidence_unavailable")


class ProductionCloudTtsActivationEvidenceVerifier:
    def __init__(self, *, commitment_root: bytes, key_id: str) -> None:
        _require_commitment_root(commitment_root, error_code=_TTS_ERROR)
        _require_activation_key_id(key_id, purpose=_TTS_RECEIPT_PURPOSE, error_code=_TTS_ERROR)
        self._root = commitment_root
        self._key_id = key_id

    def require_bound_receipt(
        self,
        evidence: CloudRequestBoundTtsEvidence,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> CloudActivationReceipt:
        try:
            current = _activation_now(now, error_code=_TTS_ERROR)
            _require_valid_max_age(max_age_seconds)
            if not _valid_cloud_tts_evidence_shape(evidence, current, max_age_seconds):
                raise PermissionError(_TTS_ERROR)
            record = _tts_record_from_evidence(evidence)
            _require_record_current(record, current, max_age_seconds, error_code=_TTS_ERROR)
            _verify_record_hmac(
                record,
                commitment_root=self._root,
                key_id=self._key_id,
                purpose=_TTS_RECEIPT_PURPOSE,
                error_code=_TTS_ERROR,
            )
            return _activation_receipt_from_tts(record)
        except Exception:
            raise PermissionError(_TTS_ERROR) from None


class ProductionCloudSttActivationEvidenceVerifier:
    def __init__(self, *, commitment_root: bytes, key_id: str) -> None:
        _require_commitment_root(commitment_root, error_code=_STT_ERROR)
        _require_activation_key_id(key_id, purpose=_STT_RECEIPT_PURPOSE, error_code=_STT_ERROR)
        self._root = commitment_root
        self._key_id = key_id

    def require_current_evidence(
        self,
        evidence: CloudRequestBoundSttEvidence,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> None:
        try:
            current = _activation_now(now, error_code=_STT_ERROR)
            _require_valid_max_age(max_age_seconds)
            record = _stt_record_from_evidence(evidence)
            _require_record_current(record, current, max_age_seconds, error_code=_STT_ERROR)
            _verify_record_hmac(
                record,
                commitment_root=self._root,
                key_id=self._key_id,
                purpose=_STT_RECEIPT_PURPOSE,
                error_code=_STT_ERROR,
            )
        except Exception:
            raise PermissionError(_STT_ERROR) from None

    def require_bound_receipt(
        self,
        evidence: CloudRequestBoundSttEvidence,
        request: AuthorizedTranscriptionRequest,
        *,
        now: datetime,
        max_age_seconds: int,
    ) -> CloudActivationReceipt:
        try:
            current = _activation_now(now, error_code=_STT_ERROR)
            _require_valid_max_age(max_age_seconds)
            if not _valid_cloud_stt_evidence_shape(evidence, request, current, max_age_seconds):
                raise PermissionError(_STT_ERROR)
            if not _stt_request_capture_matches(evidence, request):
                raise PermissionError(_STT_ERROR)
            record = _stt_record_from_evidence(evidence)
            _require_record_current(record, current, max_age_seconds, error_code=_STT_ERROR)
            _verify_record_hmac(
                record,
                commitment_root=self._root,
                key_id=self._key_id,
                purpose=_STT_RECEIPT_PURPOSE,
                error_code=_STT_ERROR,
            )
            return _activation_receipt_from_stt(record)
        except Exception:
            raise PermissionError(_STT_ERROR) from None


class LocalCloudTtsActivationEvidenceProbe:
    def __init__(
        self,
        source: CloudActivationEvidenceSource,
        verifier: ProductionCloudTtsActivationEvidenceVerifier,
        clock: Clock,
        *,
        max_age_seconds: int = 86_400,
    ) -> None:
        _require_valid_max_age(max_age_seconds)
        if type(verifier) is not ProductionCloudTtsActivationEvidenceVerifier:
            raise TypeError("production cloud tts activation verifier required")
        self._source = source
        self._verifier = verifier
        self._clock = clock
        self._max_age_seconds = max_age_seconds

    async def current_request_bound_receipt(self) -> CloudRequestBoundTtsEvidence:
        try:
            evidence = parse_cloud_tts_activation_evidence(
                await self._source.read_current(_TTS_EVIDENCE_KEY)
            )
            self._verifier.require_bound_receipt(
                evidence,
                now=_trusted_now(self._clock),
                max_age_seconds=self._max_age_seconds,
            )
            return evidence
        except Exception:
            raise PermissionError(_TTS_ERROR) from None


class LocalCloudSttActivationEvidenceProbe:
    def __init__(
        self,
        source: CloudActivationEvidenceSource,
        verifier: ProductionCloudSttActivationEvidenceVerifier,
        clock: Clock,
        *,
        max_age_seconds: int = 86_400,
    ) -> None:
        _require_valid_max_age(max_age_seconds)
        if type(verifier) is not ProductionCloudSttActivationEvidenceVerifier:
            raise TypeError("production cloud stt activation verifier required")
        self._source = source
        self._verifier = verifier
        self._clock = clock
        self._max_age_seconds = max_age_seconds

    async def current_request_bound_receipt(self) -> CloudRequestBoundSttEvidence:
        try:
            evidence = parse_cloud_stt_activation_evidence(
                await self._source.read_current(_STT_EVIDENCE_KEY)
            )
            self._verifier.require_current_evidence(
                evidence,
                now=_trusted_now(self._clock),
                max_age_seconds=self._max_age_seconds,
            )
            return evidence
        except Exception:
            raise PermissionError(_STT_ERROR) from None


class TtsActivationGate:
    def __init__(
        self,
        cloud_probe: Any,
        offline_probe: Any,
        cloud_verifier: CloudTtsActivationEvidenceVerifier,
        clock: Clock,
        readiness: Any,
        *,
        max_age_seconds: int = 86_400,
    ) -> None:
        _require_valid_max_age(max_age_seconds)
        self._cloud_probe = cloud_probe
        self._offline_probe = offline_probe
        self._cloud_verifier = cloud_verifier
        self._clock = clock
        self._readiness = readiness
        self._max_age_seconds = max_age_seconds

    async def require_family_voice(self) -> str:
        try:
            now = _trusted_now(self._clock)
            cloud = await self._cloud_probe.current_request_bound_receipt()
            if _cloud_ready(cloud, self._cloud_verifier, now, self._max_age_seconds):
                self._readiness.set_tts_mode("cloud_request_bound_exact")
                return "cloud_request_bound_exact"
        except Exception:
            pass
        offline = await self._offline_probe.current_receipt()
        if _offline_ready(offline):
            self._readiness.set_tts_mode("offline_macos_say")
            return "offline_macos_say"
        self._readiness.withdraw("family_voice_unavailable")
        raise RuntimeError("family_voice_unavailable")


class SttActivationGate:
    def __init__(
        self,
        cloud_probe: Any,
        cloud_verifier: CloudSttActivationEvidenceVerifier,
        clock: Clock,
        readiness: Any,
        *,
        max_age_seconds: int = 86_400,
    ) -> None:
        _require_valid_max_age(max_age_seconds)
        self._cloud_probe = cloud_probe
        self._cloud_verifier = cloud_verifier
        self._clock = clock
        self._readiness = readiness
        self._max_age_seconds = max_age_seconds

    async def require_cloud_transcription(self, request: AuthorizedTranscriptionRequest) -> str:
        try:
            now = _trusted_now(self._clock)
            cloud = await self._cloud_probe.current_request_bound_receipt()
            if _stt_cloud_ready(
                cloud,
                request,
                self._cloud_verifier,
                now,
                self._max_age_seconds,
            ):
                self._readiness.set_stt_mode("cloud_request_response_bound_exact")
                return "cloud_request_response_bound_exact"
        except Exception:
            pass
        self._readiness.withdraw("cloud_stt_unavailable")
        raise RuntimeError("cloud_stt_unavailable") from None


def bind_cloud_tts_activation_evidence(
    evidence: CloudRequestBoundTtsEvidence,
    *,
    receipt_id: UUID,
    issued_at: datetime,
    expires_at: datetime,
    commitment_root: bytes,
    key_id: str,
) -> CloudRequestBoundTtsEvidence:
    _require_commitment_root(commitment_root, error_code=_TTS_ERROR)
    _require_activation_key_id(key_id, purpose=_TTS_RECEIPT_PURPOSE, error_code=_TTS_ERROR)
    body = _tts_record_body_values(
        evidence,
        receipt_id=receipt_id,
        issued_at=issued_at,
        expires_at=expires_at,
        key_id=key_id,
    )
    signature = commit_private(
        commitment_root,
        key_id,
        _TTS_RECEIPT_PURPOSE,
        canonical_mapping_bytes(body),
    )
    record = CloudTtsActivationEvidenceRecordV1.model_validate(
        body | {"receipt_hmac_b64": signature.value_b64}
    )
    return record.to_runtime_evidence()


def bind_cloud_stt_activation_evidence(
    evidence: CloudRequestBoundSttEvidence,
    *,
    receipt_id: UUID,
    issued_at: datetime,
    expires_at: datetime,
    commitment_root: bytes,
    key_id: str,
) -> CloudRequestBoundSttEvidence:
    _require_commitment_root(commitment_root, error_code=_STT_ERROR)
    _require_activation_key_id(key_id, purpose=_STT_RECEIPT_PURPOSE, error_code=_STT_ERROR)
    body = _stt_record_body_values(
        evidence,
        receipt_id=receipt_id,
        issued_at=issued_at,
        expires_at=expires_at,
        key_id=key_id,
    )
    signature = commit_private(
        commitment_root,
        key_id,
        _STT_RECEIPT_PURPOSE,
        canonical_mapping_bytes(body),
    )
    record = CloudSttActivationEvidenceRecordV1.model_validate(
        body | {"receipt_hmac_b64": signature.value_b64}
    )
    return record.to_runtime_evidence()


def encode_cloud_tts_activation_evidence(evidence: CloudRequestBoundTtsEvidence) -> bytes:
    return canonical_bytes(_tts_record_from_evidence(evidence))


def encode_cloud_stt_activation_evidence(evidence: CloudRequestBoundSttEvidence) -> bytes:
    return canonical_bytes(_stt_record_from_evidence(evidence))


def parse_cloud_tts_activation_evidence(
    raw: bytes | str | None,
) -> CloudRequestBoundTtsEvidence:
    try:
        data = _bounded_local_evidence_bytes(raw, error_code=_TTS_ERROR)
        return parse_contract_json(
            CloudTtsActivationEvidenceRecordV1,
            data,
            max_bytes=_CLOUD_ACTIVATION_EVIDENCE_MAX_BYTES,
            max_depth=8,
            max_containers=16,
            max_structure_tokens=128,
            require_canonical=True,
        ).to_runtime_evidence()
    except (ContractParseError, PermissionError, TypeError, ValueError):
        raise PermissionError(_TTS_ERROR) from None


def parse_cloud_stt_activation_evidence(
    raw: bytes | str | None,
) -> CloudRequestBoundSttEvidence:
    try:
        data = _bounded_local_evidence_bytes(raw, error_code=_STT_ERROR)
        return parse_contract_json(
            CloudSttActivationEvidenceRecordV1,
            data,
            max_bytes=_CLOUD_ACTIVATION_EVIDENCE_MAX_BYTES,
            max_depth=8,
            max_containers=16,
            max_structure_tokens=192,
            require_canonical=True,
        ).to_runtime_evidence()
    except (ContractParseError, PermissionError, TypeError, ValueError):
        raise PermissionError(_STT_ERROR) from None


def cloud_stt_authorized_request_capture_sha256_b64(
    request: AuthorizedTranscriptionRequest,
) -> str:
    return _stt_authorized_request_capture_sha256_b64(request)


def _tts_record_body_values(
    evidence: CloudRequestBoundTtsEvidence,
    *,
    receipt_id: UUID,
    issued_at: datetime,
    expires_at: datetime,
    key_id: str,
) -> dict[str, object]:
    if type(evidence) is not CloudRequestBoundTtsEvidence:
        raise PermissionError(_TTS_ERROR)
    return {
        "schema_version": _TTS_EVIDENCE_SCHEMA,
        "receipt_id": receipt_id,
        "review_receipt_id": evidence.review_receipt_id,
        "provenance_receipt_id": evidence.provenance_receipt_id,
        "measured_at": evidence.measured_at,
        "issued_at": _activation_now(issued_at, error_code=_TTS_ERROR),
        "expires_at": _activation_now(expires_at, error_code=_TTS_ERROR),
        "provider": evidence.provider,
        "model": evidence.model,
        "provider_request_id": evidence.provider_request_id,
        "accounting_basis": evidence.accounting_basis,
        "binary_response_has_usage": evidence.binary_response_has_usage,
        "character_limit": evidence.character_limit,
        "response_format": evidence.response_format,
        "pcm_evidence_kind": evidence.pcm_evidence_kind,
        "pcm_sample_format": evidence.pcm_sample_format,
        "pcm_sample_rate_hz": evidence.pcm_sample_rate_hz,
        "pcm_channels": evidence.pcm_channels,
        "pcm_interleaved": evidence.pcm_interleaved,
        "pcm_container": evidence.pcm_container,
        "request_capture_sha256_b64": evidence.request_capture_sha256_b64,
        "pcm_capture_sha256_b64": evidence.pcm_capture_sha256_b64,
        "receipt_hmac_key_id": key_id,
    }


def _stt_record_body_values(
    evidence: CloudRequestBoundSttEvidence,
    *,
    receipt_id: UUID,
    issued_at: datetime,
    expires_at: datetime,
    key_id: str,
) -> dict[str, object]:
    if type(evidence) is not CloudRequestBoundSttEvidence:
        raise PermissionError(_STT_ERROR)
    return {
        "schema_version": _STT_EVIDENCE_SCHEMA,
        "receipt_id": receipt_id,
        "review_receipt_id": evidence.review_receipt_id,
        "provenance_receipt_id": evidence.provenance_receipt_id,
        "measured_at": evidence.measured_at,
        "issued_at": _activation_now(issued_at, error_code=_STT_ERROR),
        "expires_at": _activation_now(expires_at, error_code=_STT_ERROR),
        "provider": evidence.provider,
        "model": evidence.model,
        "purpose": evidence.purpose,
        "endpoint_path": evidence.endpoint_path,
        "method": evidence.method,
        "provider_request_id": evidence.provider_request_id,
        "request_transport": evidence.request_transport,
        "request_file_container": evidence.request_file_container,
        "request_file_content_type": evidence.request_file_content_type,
        "request_file_name": evidence.request_file_name,
        "source_sample_format": evidence.source_sample_format,
        "source_sample_rate_hz": evidence.source_sample_rate_hz,
        "source_channels": evidence.source_channels,
        "source_interleaved": evidence.source_interleaved,
        "source_channel_layout": evidence.source_channel_layout,
        "max_audio_bytes": evidence.max_audio_bytes,
        "max_audio_millis": evidence.max_audio_millis,
        "language_hints_parameter": evidence.language_hints_parameter,
        "language_hints_max_count": evidence.language_hints_max_count,
        "chunking_strategy_parameter_sent": evidence.chunking_strategy_parameter_sent,
        "keywords_parameter_sent": evidence.keywords_parameter_sent,
        "known_speaker_names_parameter_sent": evidence.known_speaker_names_parameter_sent,
        "known_speaker_references_parameter_sent": evidence.known_speaker_references_parameter_sent,
        "language_parameter_sent": evidence.language_parameter_sent,
        "response_format": evidence.response_format,
        "stream_parameter_sent": evidence.stream_parameter_sent,
        "include_parameter_sent": evidence.include_parameter_sent,
        "prompt_parameter_sent": evidence.prompt_parameter_sent,
        "timestamp_granularities_parameter_sent": evidence.timestamp_granularities_parameter_sent,
        "response_usage_basis": evidence.response_usage_basis,
        "response_max_bytes": evidence.response_max_bytes,
        "request_capture_sha256_b64": evidence.request_capture_sha256_b64,
        "response_capture_sha256_b64": evidence.response_capture_sha256_b64,
        "receipt_hmac_key_id": key_id,
    }


def _tts_record_from_evidence(
    evidence: CloudRequestBoundTtsEvidence,
) -> CloudTtsActivationEvidenceRecordV1:
    if evidence.schema_version != _TTS_EVIDENCE_SCHEMA:
        raise PermissionError(_TTS_ERROR)
    return CloudTtsActivationEvidenceRecordV1.model_validate(
        _tts_record_body_values(
            evidence,
            receipt_id=_required_uuid(evidence.receipt_id, error_code=_TTS_ERROR),
            issued_at=_required_datetime(evidence.issued_at, error_code=_TTS_ERROR),
            expires_at=_required_datetime(evidence.expires_at, error_code=_TTS_ERROR),
            key_id=_required_string(evidence.receipt_hmac_key_id, error_code=_TTS_ERROR),
        )
        | {"receipt_hmac_b64": _required_string(evidence.receipt_hmac_b64, error_code=_TTS_ERROR)}
    )


def _stt_record_from_evidence(
    evidence: CloudRequestBoundSttEvidence,
) -> CloudSttActivationEvidenceRecordV1:
    if evidence.schema_version != _STT_EVIDENCE_SCHEMA:
        raise PermissionError(_STT_ERROR)
    return CloudSttActivationEvidenceRecordV1.model_validate(
        _stt_record_body_values(
            evidence,
            receipt_id=_required_uuid(evidence.receipt_id, error_code=_STT_ERROR),
            issued_at=_required_datetime(evidence.issued_at, error_code=_STT_ERROR),
            expires_at=_required_datetime(evidence.expires_at, error_code=_STT_ERROR),
            key_id=_required_string(evidence.receipt_hmac_key_id, error_code=_STT_ERROR),
        )
        | {"receipt_hmac_b64": _required_string(evidence.receipt_hmac_b64, error_code=_STT_ERROR)}
    )


def _stt_request_capture_matches(
    evidence: CloudRequestBoundSttEvidence,
    request: AuthorizedTranscriptionRequest,
) -> bool:
    try:
        expected = _stt_authorized_request_capture_sha256_b64(request)
    except Exception:
        return False
    return hmac.compare_digest(evidence.request_capture_sha256_b64, expected)


def _stt_authorized_request_capture_sha256_b64(
    request: AuthorizedTranscriptionRequest,
) -> str:
    if type(request) is not AuthorizedTranscriptionRequest:
        raise PermissionError(_STT_ERROR)
    digest = sha256(canonical_mapping_bytes(_stt_request_binding_body_values(request))).digest()
    return base64.b64encode(digest).decode("ascii")


def _stt_request_binding_body_values(
    request: AuthorizedTranscriptionRequest,
) -> dict[str, object]:
    return {
        "schema_version": _STT_REQUEST_BINDING_SCHEMA,
        "request_id": request.request_id,
        "turn_id": request.turn_id,
        "audio_format": {
            "sample_format": request.audio_format.sample_format,
            "sample_rate_hz": request.audio_format.sample_rate_hz,
            "channels": request.audio_format.channels,
            "interleaved": request.audio_format.interleaved,
            "channel_layout": request.audio_format.channel_layout,
        },
        "audio_commitment": _commitment_body_values(request.audio_commitment),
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
            "request_commitment": _commitment_body_values(request.route.request_commitment),
            "max_input_bytes": request.route.max_input_bytes,
            "max_input_units": request.route.max_input_units,
            "privacy_receipt_id": request.route.privacy_receipt_id,
            "consent_receipt_ids": request.route.consent_receipt_ids,
            "budget_reservation_id": request.route.budget_reservation_id,
            "maximum_sensitivity": request.route.maximum_sensitivity,
            "sanitized_input_commitment": _optional_commitment_body_values(
                request.route.sanitized_input_commitment
            ),
            "qwen_fallback_claim_id": request.route.qwen_fallback_claim_id,
            "expires_at": request.route.expires_at,
        },
    }


def _commitment_body_values(value: Commitment) -> dict[str, str]:
    return {
        "algorithm": value.algorithm,
        "key_id": value.key_id,
        "value_b64": value.value_b64,
    }


def _optional_commitment_body_values(value: Commitment | None) -> dict[str, str] | None:
    if value is None:
        return None
    return _commitment_body_values(value)


def _valid_cloud_tts_evidence_shape(
    value: object,
    now: datetime,
    max_age_seconds: int,
) -> TypeGuard[CloudRequestBoundTtsEvidence]:
    return (
        type(value) is CloudRequestBoundTtsEvidence
        and _exact_text(value.provider, "openai")
        and _exact_text(value.model, "tts-1")
        and _provider_request_id(value.provider_request_id)
        and _exact_text(value.accounting_basis, "request_bound_exact")
        and value.binary_response_has_usage is False
        and type(value.character_limit) is int
        and value.character_limit == 4_096
        and _exact_text(value.response_format, "pcm")
        and _exact_text(value.pcm_evidence_kind, "owner_retained_binary_capture")
        and _exact_text(value.pcm_sample_format, "s16le")
        and type(value.pcm_sample_rate_hz) is int
        and value.pcm_sample_rate_hz == 24_000
        and type(value.pcm_channels) is int
        and value.pcm_channels == 1
        and value.pcm_interleaved is False
        and _exact_text(value.pcm_container, "raw")
        and _nonzero_sha256_b64(value.request_capture_sha256_b64)
        and _nonzero_sha256_b64(value.pcm_capture_sha256_b64)
        and _fresh_from_measured_at(value, now, max_age_seconds)
    )


def _valid_cloud_stt_evidence_shape(
    value: object,
    request: AuthorizedTranscriptionRequest,
    now: datetime,
    max_age_seconds: int,
) -> TypeGuard[CloudRequestBoundSttEvidence]:
    return (
        type(value) is CloudRequestBoundSttEvidence
        and type(request) is AuthorizedTranscriptionRequest
        and _exact_text(value.provider, "openai")
        and _exact_text(value.model, "gpt-transcribe")
        and _exact_text(value.purpose, "cloud_stt")
        and _exact_text(value.endpoint_path, "/audio/transcriptions")
        and _exact_text(value.method, "POST")
        and _provider_request_id(value.provider_request_id)
        and _exact_text(value.request_transport, "multipart/form-data")
        and _exact_text(value.request_file_container, "wav")
        and _exact_text(value.request_file_content_type, "audio/wav")
        and _exact_text(value.request_file_name, "turn.wav")
        and _exact_text(value.source_sample_format, "s16le")
        and type(value.source_sample_rate_hz) is int
        and value.source_sample_rate_hz == 16_000
        and type(value.source_channels) is int
        and value.source_channels == 1
        and value.source_interleaved is False
        and _exact_text(value.source_channel_layout, "mono")
        and type(value.max_audio_bytes) is int
        and value.max_audio_bytes == 8_388_608
        and type(value.max_audio_millis) is int
        and value.max_audio_millis == 90_000
        and _exact_text(value.language_hints_parameter, "languages")
        and type(value.language_hints_max_count) is int
        and value.language_hints_max_count == 2
        and value.chunking_strategy_parameter_sent is False
        and value.keywords_parameter_sent is False
        and value.known_speaker_names_parameter_sent is False
        and value.known_speaker_references_parameter_sent is False
        and value.language_parameter_sent is False
        and _exact_text(value.response_format, "json")
        and value.stream_parameter_sent is False
        and value.include_parameter_sent is False
        and value.prompt_parameter_sent is False
        and value.timestamp_granularities_parameter_sent is False
        and _exact_text(value.response_usage_basis, "duration")
        and type(value.response_max_bytes) is int
        and value.response_max_bytes == 1_048_576
        and _nonzero_sha256_b64(value.request_capture_sha256_b64)
        and _nonzero_sha256_b64(value.response_capture_sha256_b64)
        and request.route.provider == value.provider
        and request.route.model == value.model
        and request.route.purpose == value.purpose
        and request.audio_format.sample_format == value.source_sample_format
        and request.audio_format.sample_rate_hz == value.source_sample_rate_hz
        and request.audio_format.channels == value.source_channels
        and request.audio_format.interleaved is value.source_interleaved
        and request.audio_format.channel_layout == value.source_channel_layout
        and request.audio_bytes + PCM16_MONO_WAV_HEADER_BYTES <= value.max_audio_bytes
        and request.duration_ms <= value.max_audio_millis
        and len(request.language_hints) <= value.language_hints_max_count
        and _fresh_from_measured_at(value, now, max_age_seconds)
    )


def _activation_receipt_from_tts(
    record: CloudTtsActivationEvidenceRecordV1,
) -> CloudActivationReceipt:
    return CloudActivationReceipt(
        receipt_id=record.receipt_id,
        review_receipt_id=record.review_receipt_id,
        provenance_receipt_id=record.provenance_receipt_id,
        measured_at=record.measured_at.astimezone(UTC),
        purpose="cloud_tts",
        provider=record.provider,
        model=record.model,
        provider_request_id=record.provider_request_id,
        request_capture_sha256_b64=record.request_capture_sha256_b64,
        response_capture_sha256_b64=record.pcm_capture_sha256_b64,
    )


def _activation_receipt_from_stt(
    record: CloudSttActivationEvidenceRecordV1,
) -> CloudActivationReceipt:
    return CloudActivationReceipt(
        receipt_id=record.receipt_id,
        review_receipt_id=record.review_receipt_id,
        provenance_receipt_id=record.provenance_receipt_id,
        measured_at=record.measured_at.astimezone(UTC),
        purpose="cloud_stt",
        provider=record.provider,
        model=record.model,
        provider_request_id=record.provider_request_id,
        request_capture_sha256_b64=record.request_capture_sha256_b64,
        response_capture_sha256_b64=record.response_capture_sha256_b64,
    )


def _verify_record_hmac(
    record: _CloudActivationEvidenceRecordBase,
    *,
    commitment_root: bytes,
    key_id: str,
    purpose: str,
    error_code: str,
) -> None:
    if record.receipt_hmac_key_id != key_id:
        raise PermissionError(error_code)
    expected = commit_private(
        commitment_root,
        key_id,
        purpose,
        canonical_mapping_bytes(record.model_dump(mode="python", exclude={"receipt_hmac_b64"})),
    )
    if not hmac.compare_digest(record.receipt_hmac_b64, expected.value_b64):
        raise PermissionError(error_code)


def _require_record_current(
    record: _CloudActivationEvidenceRecordBase,
    now: datetime,
    max_age_seconds: int,
    *,
    error_code: str,
) -> None:
    current = _activation_now(now, error_code=error_code)
    _require_valid_max_age(max_age_seconds)
    measured_at = record.measured_at.astimezone(UTC)
    issued_at = record.issued_at.astimezone(UTC)
    expires_at = record.expires_at.astimezone(UTC)
    max_age = timedelta(seconds=max_age_seconds)
    if (
        current < issued_at
        or current >= expires_at
        or current - measured_at > max_age
        or expires_at - issued_at > max_age
    ):
        raise PermissionError(error_code)


def _bounded_local_evidence_bytes(raw: bytes | str | None, *, error_code: str) -> bytes:
    if type(raw) is bytes:
        data = raw
    elif type(raw) is str:
        data = raw.encode("utf-8", errors="strict")
    else:
        raise PermissionError(error_code)
    if not 1 <= len(data) <= _CLOUD_ACTIVATION_EVIDENCE_MAX_BYTES:
        raise PermissionError(error_code)
    return data


def _required_uuid(value: UUID | None, *, error_code: str) -> UUID:
    if type(value) is not UUID:
        raise PermissionError(error_code)
    return value


def _required_datetime(value: datetime | None, *, error_code: str) -> datetime:
    if type(value) is not datetime:
        raise PermissionError(error_code)
    return _activation_now(value, error_code=error_code)


def _required_string(value: str | None, *, error_code: str) -> str:
    if type(value) is not str:
        raise PermissionError(error_code)
    return value


def _require_commitment_root(value: bytes, *, error_code: str) -> None:
    if type(value) is not bytes or len(value) != 32:
        raise ValueError(error_code)


def _require_activation_key_id(key_id: str, *, purpose: str, error_code: str) -> None:
    try:
        commit_private(b"\x01" * 32, key_id, purpose, b"{}")
    except Exception:
        raise ValueError(error_code) from None


def _activation_now(value: datetime, *, error_code: str) -> datetime:
    try:
        if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
            raise PermissionError(error_code)
        return value.astimezone(UTC)
    except Exception:
        raise PermissionError(error_code) from None


def _cloud_ready(
    value: object,
    verifier: CloudTtsActivationEvidenceVerifier,
    now: datetime,
    max_age_seconds: int,
) -> bool:
    if not _valid_cloud_tts_evidence_shape(value, now, max_age_seconds):
        return False
    try:
        receipt = verifier.require_bound_receipt(
            value,
            now=now,
            max_age_seconds=max_age_seconds,
        )
    except Exception:
        return False
    return _valid_cloud_activation_receipt(
        receipt,
        value,
        purpose="cloud_tts",
        response_capture_sha256_b64=value.pcm_capture_sha256_b64,
    )


def _stt_cloud_ready(
    value: object,
    request: AuthorizedTranscriptionRequest,
    verifier: CloudSttActivationEvidenceVerifier,
    now: datetime,
    max_age_seconds: int,
) -> bool:
    if not _valid_cloud_stt_evidence_shape(value, request, now, max_age_seconds):
        return False
    try:
        receipt = verifier.require_bound_receipt(
            value,
            request,
            now=now,
            max_age_seconds=max_age_seconds,
        )
    except Exception:
        return False
    return _valid_cloud_activation_receipt(
        receipt,
        value,
        purpose="cloud_stt",
        response_capture_sha256_b64=value.response_capture_sha256_b64,
    )


def _offline_ready(value: object) -> bool:
    if type(value) is not OfflineMacOSSayEvidence:
        return False
    return (
        value.schema_version == "tuntun.offline-macos-say-tts-readiness.v1"
        and _reviewed_provenance(value)
        and value.say_path == "/usr/bin/say"
        and value.afconvert_path == "/usr/bin/afconvert"
        and value.owner_license_accepted is True
        and _sha256_b64(value.say_binary_sha256_b64)
        and _sha256_b64(value.afconvert_binary_sha256_b64)
        and value.fixed_binary_hashes_match is True
        and _voice_id(value.english_voice_id)
        and _voice_id(value.hindi_voice_id)
        and value.english_voice_id != value.hindi_voice_id
        and value.pcm_sample_format == "s16le"
        and value.pcm_sample_rate_hz == 24_000
        and value.pcm_channels == 1
        and value.pcm_interleaved is True
        and value.pcm_container == "raw"
        and value.bilingual_quality_passed is True
        and value.hinglish_quality_passed is True
        and value.no_network_observed is True
        and value.cold_restart_voice_presence_passed is True
        and type(value.p95_first_audio_ms) is int
        and value.p95_first_audio_ms <= 1_000
        and type(value.p95_total_ms) is int
        and value.p95_total_ms <= 3_000
        and _current_fresh(value)
    )


def _exact_text(value: object, expected: str) -> bool:
    return type(value) is str and value == expected


def _require_valid_max_age(max_age_seconds: int) -> None:
    if type(max_age_seconds) is not int or not 1 <= max_age_seconds <= 86_400:
        raise ValueError("cloud_activation_max_age_invalid")


def _trusted_now(clock: Clock) -> datetime:
    value = clock.now()
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise RuntimeError("cloud_activation_clock_untrusted")
    return value.astimezone(UTC)


def _fresh_from_measured_at(value: Any, now: datetime, max_age_seconds: int) -> bool:
    if not _reviewed_provenance(value):
        return False
    if type(max_age_seconds) is not int:
        return False
    measured_raw = value.measured_at
    if type(measured_raw) is not datetime:
        return False
    measured_at = measured_raw.astimezone(UTC)
    return measured_at <= now and now - measured_at <= timedelta(seconds=max_age_seconds)


def _valid_cloud_activation_receipt(
    receipt: object,
    evidence: Any,
    *,
    purpose: Literal["cloud_stt", "cloud_tts"],
    response_capture_sha256_b64: str,
) -> bool:
    return (
        type(receipt) is CloudActivationReceipt
        and type(receipt.receipt_id) is UUID
        and receipt.receipt_id.int != 0
        and receipt.review_receipt_id == evidence.review_receipt_id
        and receipt.provenance_receipt_id == evidence.provenance_receipt_id
        and type(receipt.measured_at) is datetime
        and receipt.measured_at == evidence.measured_at
        and _exact_text(receipt.purpose, purpose)
        and _exact_text(receipt.provider, evidence.provider)
        and _exact_text(receipt.model, evidence.model)
        and _provider_request_id(receipt.provider_request_id)
        and receipt.provider_request_id == evidence.provider_request_id
        and receipt.request_capture_sha256_b64 == evidence.request_capture_sha256_b64
        and receipt.response_capture_sha256_b64 == response_capture_sha256_b64
    )


def _reviewed_provenance(value: Any) -> bool:
    return (
        type(value.review_receipt_id) is UUID
        and value.review_receipt_id.int != 0
        and type(value.provenance_receipt_id) is UUID
        and value.provenance_receipt_id.int != 0
        and type(value.measured_at) is datetime
        and value.measured_at.tzinfo is not None
        and value.measured_at.utcoffset() is not None
    )


def _current_fresh(value: Any) -> bool:
    return (
        value.is_current is True
        and type(value.evidence_age_seconds) is int
        and type(value.max_age_seconds) is int
        and 0 <= value.evidence_age_seconds <= value.max_age_seconds <= 86_400
    )


def _sha256_b64(value: str) -> bool:
    if type(value) is not str:
        return False
    try:
        decoded = base64.b64decode(value, validate=True)
    except ValueError:
        return False
    return len(decoded) == 32


def _nonzero_sha256_b64(value: str) -> bool:
    if type(value) is not str:
        return False
    try:
        decoded = base64.b64decode(value, validate=True)
    except ValueError:
        return False
    return (
        len(decoded) == 32
        and decoded != b"\x00" * 32
        and base64.b64encode(decoded).decode("ascii") == value
    )


def _provider_request_id(value: object) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= 128
        and value.isascii()
        and all(0x21 <= ord(character) <= 0x7E for character in value)
    )


def _voice_id(value: str) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= 64
        and "\x00" not in value
        and "/" not in value
        and "\n" not in value
        and "\r" not in value
    )
