from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Final, Literal, Protocol
from uuid import UUID, uuid4

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.providers.review import ProviderReviewStore, RuntimeProviderIdentityReader
from tuntun_core.services.providers.tts_activation import (
    CloudRequestBoundSttEvidence,
    CloudRequestBoundTtsEvidence,
    bind_cloud_stt_activation_evidence,
    bind_cloud_tts_activation_evidence,
    encode_cloud_stt_activation_evidence,
    encode_cloud_tts_activation_evidence,
)
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_ERROR = "openai_speech_activation_commissioning_unavailable"
_APPROVAL_ERROR = "openai_speech_activation_owner_approval_required"
_PROVIDER: Final[Literal["openai"]] = "openai"
_ENDPOINT: Final[Literal["https://api.openai.com/v1"]] = "https://api.openai.com/v1"
_REGION: Final[Literal["global"]] = "global"
_STT_MODEL: Final[Literal["gpt-transcribe"]] = "gpt-transcribe"
_TTS_MODEL: Final[Literal["tts-1"]] = "tts-1"
_STT_PURPOSE: Final[Literal["cloud_stt"]] = "cloud_stt"
_TTS_PURPOSE: Final[Literal["cloud_tts"]] = "cloud_tts"
_RECEIPT_TTL_SECONDS = 86_400
_MAX_CAPTURE_BYTES = 8_388_608


class Clock(Protocol):
    def now(self) -> datetime: ...


class OpenAISpeechActivationPolicyGuard(Protocol):
    async def require_current(self) -> OpenAISpeechActivationPolicySnapshot: ...


class OpenAISpeechActivationClient(Protocol):
    async def collect_stt_activation_evidence(self) -> OpenAIProviderProbeCapture: ...

    async def collect_tts_activation_evidence(self) -> OpenAIProviderProbeCapture: ...


class OpenAISpeechActivationEvidenceStore(Protocol):
    async def upsert_openai_speech_pair(
        self,
        stt_evidence: bytes,
        tts_evidence: bytes,
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class OpenAIProviderProbeCapture:
    provider_request_id: str
    request_body: bytes
    response_body: bytes

    def __post_init__(self) -> None:
        _require_provider_request_id(self.provider_request_id)
        _bounded_bytes(self.request_body, label="request")
        _bounded_bytes(self.response_body, label="response")

    def __repr__(self) -> str:
        return (
            "OpenAIProviderProbeCapture("
            f"provider_request_id={self.provider_request_id!r},"
            f"request_bytes={len(self.request_body)},"
            f"response_bytes={len(self.response_body)})"
        )


@dataclass(frozen=True, slots=True)
class OpenAISpeechActivationApproval:
    owner_explicit_activation_commissioning: Literal[True]
    allow_paid_openai_stt_probe: Literal[True]
    allow_paid_openai_tts_probe: Literal[True]
    commit_current_sql_evidence: Literal[True]


@dataclass(frozen=True, slots=True)
class OpenAISpeechActivationPolicySnapshot:
    provider: Literal["openai"]
    endpoint: Literal["https://api.openai.com/v1"]
    region: Literal["global"]
    review_version: int
    project_id_commitment_sha256: str
    stt_model: Literal["gpt-transcribe"]
    tts_model: Literal["tts-1"]

    def __post_init__(self) -> None:
        if (
            self.provider != _PROVIDER
            or self.endpoint != _ENDPOINT
            or self.region != _REGION
            or self.stt_model != _STT_MODEL
            or self.tts_model != _TTS_MODEL
            or type(self.review_version) is not int
            or self.review_version < 1
            or not _hex_sha256(self.project_id_commitment_sha256)
        ):
            raise PermissionError(_ERROR)


@dataclass(frozen=True, slots=True)
class OpenAISpeechActivationCommissioningResult:
    status: Literal["commissioned"]
    policy: OpenAISpeechActivationPolicySnapshot
    stt_receipt_id: UUID
    tts_receipt_id: UUID
    stt_provider_request_id: str
    tts_provider_request_id: str
    measured_at: datetime
    expires_at: datetime

    def to_public_dict(self) -> dict[str, object]:
        measured_at = _trusted_now(self.measured_at)
        expires_at = _trusted_now(self.expires_at)
        return {
            "status": self.status,
            "provider": self.policy.provider,
            "endpoint": self.policy.endpoint,
            "region": self.policy.region,
            "provider_review_version": self.policy.review_version,
            "project_id_commitment_sha256": self.policy.project_id_commitment_sha256,
            "stt_model": self.policy.stt_model,
            "tts_model": self.policy.tts_model,
            "stt_receipt_id": str(self.stt_receipt_id),
            "tts_receipt_id": str(self.tts_receipt_id),
            "stt_provider_request_id": self.stt_provider_request_id,
            "tts_provider_request_id": self.tts_provider_request_id,
            "measured_at": _utc_storage(measured_at),
            "expires_at": _utc_storage(expires_at),
        }


class SqlOpenAISpeechActivationPolicyGuard:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        runtime_identities: RuntimeProviderIdentityReader,
        clock: Clock,
    ) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("openai speech activation uow factory required")
        if not callable(getattr(runtime_identities, "require_current", None)):
            raise TypeError("openai speech activation runtime identities required")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("openai speech activation clock required")
        self._uow_factory = uow_factory
        self._runtime_identities = runtime_identities
        self._clock = clock

    async def require_current(self) -> OpenAISpeechActivationPolicySnapshot:
        now = _trusted_now(self._clock.now())

        def require(transaction: UnitOfWorkProtocol) -> OpenAISpeechActivationPolicySnapshot:
            store = ProviderReviewStore(transaction, self._runtime_identities)
            stt = store.require_current(_PROVIDER, _STT_MODEL, _STT_PURPOSE, now)
            tts = store.require_current(_PROVIDER, _TTS_MODEL, _TTS_PURPOSE, now)
            if not hmac.compare_digest(
                stt.provider_hard_limit.project_id_commitment_sha256,
                tts.provider_hard_limit.project_id_commitment_sha256,
            ):
                raise PermissionError(_ERROR)
            if (
                stt.review_version != tts.review_version
                or stt.endpoint != tts.endpoint
                or stt.region != tts.region
            ):
                raise PermissionError(_ERROR)
            return OpenAISpeechActivationPolicySnapshot(
                provider=_PROVIDER,
                endpoint=_ENDPOINT,
                region=_REGION,
                review_version=stt.review_version,
                project_id_commitment_sha256=stt.provider_hard_limit.project_id_commitment_sha256,
                stt_model=_STT_MODEL,
                tts_model=_TTS_MODEL,
            )

        try:
            async with self._uow_factory() as uow:
                result = await uow.run_sync(require)
                await uow.rollback()
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_ERROR) from None
        return result


class OpenAISpeechActivationCommissioner:
    def __init__(
        self,
        *,
        policy_guard: OpenAISpeechActivationPolicyGuard,
        client_factory: Callable[[], OpenAISpeechActivationClient],
        evidence_store: OpenAISpeechActivationEvidenceStore,
        clock: Clock,
        commitment_root: bytes,
        key_id: str,
        receipt_id_factory: Callable[[], UUID] = uuid4,
        receipt_ttl_seconds: int = _RECEIPT_TTL_SECONDS,
    ) -> None:
        if not callable(getattr(policy_guard, "require_current", None)):
            raise TypeError("openai speech activation policy guard required")
        if not callable(client_factory):
            raise TypeError("openai speech activation client factory required")
        if not callable(getattr(evidence_store, "upsert_openai_speech_pair", None)):
            raise TypeError("openai speech activation evidence store required")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("openai speech activation clock required")
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError(_ERROR)
        if type(key_id) is not str or not 8 <= len(key_id) <= 128:
            raise ValueError(_ERROR)
        if not callable(receipt_id_factory):
            raise TypeError("openai speech activation receipt id factory required")
        if type(receipt_ttl_seconds) is not int or not 1 <= receipt_ttl_seconds <= 86_400:
            raise ValueError(_ERROR)
        self._policy_guard = policy_guard
        self._client_factory = client_factory
        self._evidence_store = evidence_store
        self._clock = clock
        self._commitment_root = commitment_root
        self._key_id = key_id
        self._receipt_id_factory = receipt_id_factory
        self._receipt_ttl_seconds = receipt_ttl_seconds

    async def commission(
        self,
        approval: OpenAISpeechActivationApproval,
    ) -> OpenAISpeechActivationCommissioningResult:
        _require_approval(approval)
        try:
            policy = await self._policy_guard.require_current()
            measured_at = _trusted_now(self._clock.now())
            expires_at = measured_at + timedelta(seconds=self._receipt_ttl_seconds)
            client = self._client_factory()
            try:
                tts_capture = await client.collect_tts_activation_evidence()
                stt_capture = await client.collect_stt_activation_evidence()
            finally:
                await _close_client(client)
            after_policy = await self._policy_guard.require_current()
            if after_policy != policy:
                raise PermissionError(_ERROR)
            stt = self._bind_stt(policy, stt_capture, measured_at, expires_at)
            tts = self._bind_tts(policy, tts_capture, measured_at, expires_at)
            await self._evidence_store.upsert_openai_speech_pair(
                encode_cloud_stt_activation_evidence(stt),
                encode_cloud_tts_activation_evidence(tts),
            )
            return OpenAISpeechActivationCommissioningResult(
                status="commissioned",
                policy=policy,
                stt_receipt_id=_required_uuid(stt.receipt_id),
                tts_receipt_id=_required_uuid(tts.receipt_id),
                stt_provider_request_id=stt.provider_request_id,
                tts_provider_request_id=tts.provider_request_id,
                measured_at=measured_at,
                expires_at=expires_at,
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_ERROR) from None

    def _bind_stt(
        self,
        policy: OpenAISpeechActivationPolicySnapshot,
        capture: OpenAIProviderProbeCapture,
        measured_at: datetime,
        expires_at: datetime,
    ) -> CloudRequestBoundSttEvidence:
        return bind_cloud_stt_activation_evidence(
            CloudRequestBoundSttEvidence(
                review_receipt_id=_snapshot_uuid("review", policy),
                provenance_receipt_id=_snapshot_uuid("stt-provenance", policy),
                measured_at=measured_at,
                provider="openai",
                model="gpt-transcribe",
                purpose="cloud_stt",
                endpoint_path="/audio/transcriptions",
                method="POST",
                provider_request_id=capture.provider_request_id,
                request_transport="multipart/form-data",
                request_file_container="wav",
                request_file_content_type="audio/wav",
                request_file_name="turn.wav",
                source_sample_format="s16le",
                source_sample_rate_hz=16_000,
                source_channels=1,
                source_interleaved=False,
                source_channel_layout="mono",
                max_audio_bytes=8_388_608,
                max_audio_millis=90_000,
                language_hints_parameter="languages",
                language_hints_max_count=2,
                chunking_strategy_parameter_sent=False,
                keywords_parameter_sent=False,
                known_speaker_names_parameter_sent=False,
                known_speaker_references_parameter_sent=False,
                language_parameter_sent=False,
                response_format="json",
                stream_parameter_sent=False,
                include_parameter_sent=False,
                prompt_parameter_sent=False,
                timestamp_granularities_parameter_sent=False,
                response_usage_basis="duration",
                response_max_bytes=1_048_576,
                request_capture_sha256_b64=_sha256_b64(capture.request_body),
                response_capture_sha256_b64=_sha256_b64(capture.response_body),
            ),
            receipt_id=self._receipt_id_factory(),
            issued_at=measured_at,
            expires_at=expires_at,
            commitment_root=self._commitment_root,
            key_id=self._key_id,
        )

    def _bind_tts(
        self,
        policy: OpenAISpeechActivationPolicySnapshot,
        capture: OpenAIProviderProbeCapture,
        measured_at: datetime,
        expires_at: datetime,
    ) -> CloudRequestBoundTtsEvidence:
        return bind_cloud_tts_activation_evidence(
            CloudRequestBoundTtsEvidence(
                review_receipt_id=_snapshot_uuid("review", policy),
                provenance_receipt_id=_snapshot_uuid("tts-provenance", policy),
                measured_at=measured_at,
                provider="openai",
                model="tts-1",
                provider_request_id=capture.provider_request_id,
                accounting_basis="request_bound_exact",
                binary_response_has_usage=False,
                character_limit=4_096,
                response_format="pcm",
                pcm_evidence_kind="owner_retained_binary_capture",
                pcm_sample_format="s16le",
                pcm_sample_rate_hz=24_000,
                pcm_channels=1,
                pcm_interleaved=False,
                pcm_container="raw",
                request_capture_sha256_b64=_sha256_b64(capture.request_body),
                pcm_capture_sha256_b64=_sha256_b64(capture.response_body),
            ),
            receipt_id=self._receipt_id_factory(),
            issued_at=measured_at,
            expires_at=expires_at,
            commitment_root=self._commitment_root,
            key_id=self._key_id,
        )


async def _close_client(client: OpenAISpeechActivationClient) -> None:
    close = getattr(client, "aclose", None)
    if callable(close):
        await close()


def _require_approval(approval: OpenAISpeechActivationApproval) -> None:
    if (
        type(approval) is not OpenAISpeechActivationApproval
        or approval.owner_explicit_activation_commissioning is not True
        or approval.allow_paid_openai_stt_probe is not True
        or approval.allow_paid_openai_tts_probe is not True
        or approval.commit_current_sql_evidence is not True
    ):
        raise PermissionError(_APPROVAL_ERROR)


def _bounded_bytes(value: object, *, label: str) -> bytes:
    if type(value) is not bytes or not 1 <= len(value) <= _MAX_CAPTURE_BYTES:
        raise ValueError(f"openai speech activation {label} capture invalid")
    return value


def _required_uuid(value: UUID | None) -> UUID:
    if type(value) is not UUID or value.int == 0:
        raise PermissionError(_ERROR)
    return value


def _require_provider_request_id(value: object) -> str:
    if (
        type(value) is not str
        or not 1 <= len(value) <= 128
        or any(ord(character) < 0x21 or ord(character) > 0x7E for character in value)
    ):
        raise ValueError("openai speech activation provider request id invalid")
    return value


def _trusted_now(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise PermissionError(_ERROR)
    return value.astimezone(UTC)


def _hex_sha256(value: object) -> bool:
    return (
        type(value) is str
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _sha256_b64(value: bytes) -> str:
    return base64.b64encode(hashlib.sha256(value).digest()).decode("ascii")


def _snapshot_uuid(label: str, policy: OpenAISpeechActivationPolicySnapshot) -> UUID:
    if type(label) is not str or not label:
        raise PermissionError(_ERROR)
    body = canonical_mapping_bytes(
        {
            "endpoint": policy.endpoint,
            "label": label,
            "project_id_commitment_sha256": policy.project_id_commitment_sha256,
            "provider": policy.provider,
            "region": policy.region,
            "review_version": policy.review_version,
            "stt_model": policy.stt_model,
            "tts_model": policy.tts_model,
        }
    )
    digest = bytearray(hashlib.sha256(body).digest()[:16])
    digest[6] = (digest[6] & 0x0F) | 0x50
    digest[8] = (digest[8] & 0x3F) | 0x80
    return UUID(bytes=bytes(digest))


def _utc_storage(value: datetime) -> str:
    normalized = _trusted_now(value)
    return normalized.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


__all__ = [
    "OpenAIProviderProbeCapture",
    "OpenAISpeechActivationApproval",
    "OpenAISpeechActivationCommissioner",
    "OpenAISpeechActivationCommissioningResult",
    "OpenAISpeechActivationPolicySnapshot",
    "SqlOpenAISpeechActivationPolicyGuard",
]
