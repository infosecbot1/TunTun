from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import TracebackType
from typing import Final, Literal, Protocol, Self
from uuid import UUID, uuid4

from tuntun_contracts.base import (
    canonical_bytes,
    canonical_mapping_bytes,
    parse_bounded_json_value,
    validate_canonical_base64,
)
from tuntun_core.services.providers.review import (
    ProviderReviewStore,
    RuntimeProviderIdentity,
    RuntimeProviderIdentityReader,
)
from tuntun_core.services.providers.tts_activation import (
    CloudRequestBoundSttEvidence,
    CloudRequestBoundTtsEvidence,
    bind_cloud_stt_activation_evidence,
    bind_cloud_tts_activation_evidence,
    encode_cloud_stt_activation_evidence,
    encode_cloud_tts_activation_evidence,
)
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol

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
_MAX_STT_RESPONSE_BYTES = 1_048_576
_MAX_STT_USAGE_MILLIS = 90_000
_MAX_TTS_PCM_BYTES = 8_388_608
_MAX_TTS_PCM_MILLIS = 90_000
_TTS_SAMPLE_RATE_HZ = 24_000
_FIXED_PROBE_TRANSCRIPT = "tuntun activation probe"
_COMMISSIONING_AUTHORITY_TTL_SECONDS = 300
_SETTLEMENT_TIMEOUT_SECONDS = 5.0
_SETTLEMENT_FAILURE_NOTE = "openai speech activation governance settlement failed"


class Clock(Protocol):
    def now(self) -> datetime: ...


class AsyncUnitOfWorkContext(AsyncUnitOfWorkProtocol, Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool: ...


class AsyncUnitOfWorkFactory(Protocol):
    def __call__(self) -> AsyncUnitOfWorkContext: ...


class OpenAISpeechActivationPolicyGuard(Protocol):
    async def require_current(self) -> OpenAISpeechActivationPolicySnapshot: ...


class OpenAISpeechActivationClient(Protocol):
    async def collect_stt_activation_evidence(
        self,
        policy: OpenAISpeechActivationPolicySnapshot,
    ) -> OpenAIProviderProbeCapture: ...

    async def collect_tts_activation_evidence(
        self,
        policy: OpenAISpeechActivationPolicySnapshot,
    ) -> OpenAIProviderProbeCapture: ...


class OpenAISpeechActivationCommissioningGateway(Protocol):
    async def run_probe(
        self,
        *,
        policy: OpenAISpeechActivationPolicySnapshot,
        purpose: Literal["cloud_stt", "cloud_tts"],
        model: Literal["gpt-transcribe", "tts-1"],
        request_capture: bytes,
        input_bytes: int,
        input_units: int,
        usage_ceiling_units: int,
        invoke: Callable[[], Awaitable[OpenAISpeechActivationProviderResponse]],
    ) -> OpenAIProviderProbeCapture: ...


class OpenAISpeechActivationEvidenceStore(Protocol):
    async def upsert_openai_speech_pair(
        self,
        stt_evidence: bytes,
        tts_evidence: bytes,
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class OpenAISpeechActivationProviderResponse:
    provider_request_id: str
    response_body: bytes
    reported_usage_units: int | None

    def __post_init__(self) -> None:
        _require_provider_request_id(self.provider_request_id)
        _bounded_bytes(self.response_body, label="response")
        if self.reported_usage_units is not None:
            _bounded_units(self.reported_usage_units, label="reported usage")


@dataclass(frozen=True, slots=True)
class OpenAISpeechActivationGovernanceReceipt:
    purpose: Literal["cloud_stt", "cloud_tts"]
    provider: Literal["openai"]
    model: Literal["gpt-transcribe", "tts-1"]
    route_authorization_id: UUID
    budget_reservation_id: UUID
    attempt_id: UUID
    provider_call_id: UUID
    provider_usage_receipt_id: UUID
    policy_commitment_sha256: str
    request_capture_sha256_b64: str
    response_capture_sha256_b64: str
    provider_request_id: str
    accounting_basis: Literal["request_bound_exact", "provider_reported_exact"]
    input_bytes: int
    input_units: int
    billable_units: int
    issued_at: datetime
    finished_at: datetime
    expires_at: datetime

    def __post_init__(self) -> None:
        _require_purpose_model(self.purpose, self.model)
        if self.provider != _PROVIDER:
            raise ValueError("openai speech activation governance receipt invalid")
        for value in (
            self.route_authorization_id,
            self.budget_reservation_id,
            self.attempt_id,
            self.provider_call_id,
            self.provider_usage_receipt_id,
        ):
            _required_uuid(value)
        if not _hex_sha256(self.policy_commitment_sha256):
            raise ValueError("openai speech activation governance receipt invalid")
        _require_sha256_b64(self.request_capture_sha256_b64, label="request capture")
        _require_sha256_b64(self.response_capture_sha256_b64, label="response capture")
        _require_provider_request_id(self.provider_request_id)
        if self.accounting_basis not in ("request_bound_exact", "provider_reported_exact"):
            raise ValueError("openai speech activation governance receipt invalid")
        if (self.purpose == _TTS_PURPOSE and self.accounting_basis != "request_bound_exact") or (
            self.purpose == _STT_PURPOSE and self.accounting_basis != "provider_reported_exact"
        ):
            raise ValueError("openai speech activation governance receipt invalid")
        _bounded_units(self.input_bytes, label="input bytes")
        _bounded_units(self.input_units, label="input units")
        _bounded_units(self.billable_units, label="billable units")
        if self.purpose == _TTS_PURPOSE and self.billable_units != self.input_units:
            raise ValueError("openai speech activation governance receipt invalid")
        issued_at = _trusted_now(self.issued_at)
        finished_at = _trusted_now(self.finished_at)
        expires_at = _trusted_now(self.expires_at)
        if issued_at > finished_at or finished_at >= expires_at:
            raise ValueError("openai speech activation governance receipt invalid")


@dataclass(frozen=True, slots=True)
class OpenAIProviderProbeCapture:
    provider_request_id: str
    request_body: bytes
    response_body: bytes
    governance_receipt: OpenAISpeechActivationGovernanceReceipt

    def __post_init__(self) -> None:
        _require_provider_request_id(self.provider_request_id)
        _bounded_bytes(self.request_body, label="request")
        _bounded_bytes(self.response_body, label="response")
        receipt = _require_governance_receipt(self.governance_receipt)
        if (
            not hmac.compare_digest(receipt.provider_request_id, self.provider_request_id)
            or not hmac.compare_digest(
                receipt.request_capture_sha256_b64,
                _sha256_b64(self.request_body),
            )
            or not hmac.compare_digest(
                receipt.response_capture_sha256_b64,
                _sha256_b64(self.response_body),
            )
        ):
            raise ValueError("openai speech activation governed capture invalid")

    def __repr__(self) -> str:
        return (
            "OpenAIProviderProbeCapture("
            f"provider_request_id={self.provider_request_id!r},"
            f"request_bytes={len(self.request_body)},"
            f"response_bytes={len(self.response_body)},"
            f"governance_receipt_id={self.governance_receipt.provider_usage_receipt_id})"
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
    provider_review_canonical_sha256: str
    provider_review_source_sha256: str
    provider_review_expires_at: datetime
    hard_limit_settings_commitment_sha256: str
    hard_limit_dashboard_evidence_sha256: str
    hard_limit_threshold_micros_usd: int
    hard_limit_currency: Literal["USD"]
    hard_limit_interval: Literal["provider_month"]
    hard_limit_enforcement_status: Literal["enforcing"]
    runtime_credential_kind: Literal["project_service_account"]
    runtime_admin_key_present: Literal[False]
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
            or not _hex_sha256(self.provider_review_canonical_sha256)
            or not _hex_sha256(self.provider_review_source_sha256)
            or not _hex_sha256(self.hard_limit_settings_commitment_sha256)
            or not _hex_sha256(self.hard_limit_dashboard_evidence_sha256)
            or type(self.hard_limit_threshold_micros_usd) is not int
            or not 1 <= self.hard_limit_threshold_micros_usd <= 100_000_000
            or self.hard_limit_currency != "USD"
            or self.hard_limit_interval != "provider_month"
            or self.hard_limit_enforcement_status != "enforcing"
            or self.runtime_credential_kind != "project_service_account"
            or self.runtime_admin_key_present is not False
        ):
            raise PermissionError(_ERROR)
        _trusted_now(self.provider_review_expires_at)

    def commitment_sha256(self) -> str:
        return hashlib.sha256(
            canonical_mapping_bytes(
                {
                    "endpoint": self.endpoint,
                    "hard_limit_currency": self.hard_limit_currency,
                    "hard_limit_dashboard_evidence_sha256": (
                        self.hard_limit_dashboard_evidence_sha256
                    ),
                    "hard_limit_enforcement_status": self.hard_limit_enforcement_status,
                    "hard_limit_interval": self.hard_limit_interval,
                    "hard_limit_settings_commitment_sha256": (
                        self.hard_limit_settings_commitment_sha256
                    ),
                    "hard_limit_threshold_micros_usd": self.hard_limit_threshold_micros_usd,
                    "project_id_commitment_sha256": self.project_id_commitment_sha256,
                    "provider": self.provider,
                    "provider_review_canonical_sha256": (self.provider_review_canonical_sha256),
                    "provider_review_expires_at": self.provider_review_expires_at,
                    "provider_review_source_sha256": self.provider_review_source_sha256,
                    "region": self.region,
                    "review_version": self.review_version,
                    "runtime_admin_key_present": self.runtime_admin_key_present,
                    "runtime_credential_kind": self.runtime_credential_kind,
                    "stt_model": self.stt_model,
                    "tts_model": self.tts_model,
                }
            )
        ).hexdigest()


@dataclass(frozen=True, repr=False, slots=True)
class CurrentOpenAISpeechActivation:
    policy: OpenAISpeechActivationPolicySnapshot
    stt: CloudRequestBoundSttEvidence
    tts: CloudRequestBoundTtsEvidence
    authority_id: str
    generation: int
    observed_at: datetime

    def __repr__(self) -> str:
        return "CurrentOpenAISpeechActivation()"


@dataclass(frozen=True, repr=False, slots=True)
class _ObservedRuntimeIdentityReader:
    identity: RuntimeProviderIdentity

    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        if provider != _PROVIDER:
            raise PermissionError(_ERROR)
        return self.identity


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
            "provider_review_canonical_sha256": self.policy.provider_review_canonical_sha256,
            "provider_review_source_sha256": self.policy.provider_review_source_sha256,
            "provider_review_expires_at": _utc_storage(self.policy.provider_review_expires_at),
            "hard_limit_settings_commitment_sha256": (
                self.policy.hard_limit_settings_commitment_sha256
            ),
            "hard_limit_dashboard_evidence_sha256": (
                self.policy.hard_limit_dashboard_evidence_sha256
            ),
            "hard_limit_threshold_micros_usd": self.policy.hard_limit_threshold_micros_usd,
            "hard_limit_currency": self.policy.hard_limit_currency,
            "hard_limit_interval": self.policy.hard_limit_interval,
            "hard_limit_enforcement_status": self.policy.hard_limit_enforcement_status,
            "runtime_credential_kind": self.policy.runtime_credential_kind,
            "runtime_admin_key_present": self.policy.runtime_admin_key_present,
            "policy_commitment_sha256": self.policy.commitment_sha256(),
            "stt_model": self.policy.stt_model,
            "tts_model": self.policy.tts_model,
            "stt_receipt_id": str(self.stt_receipt_id),
            "tts_receipt_id": str(self.tts_receipt_id),
            "stt_provider_request_id": self.stt_provider_request_id,
            "tts_provider_request_id": self.tts_provider_request_id,
            "measured_at": _utc_storage(measured_at),
            "expires_at": _utc_storage(expires_at),
        }


type _PolicySnapshotFields = tuple[
    Literal["openai"],
    Literal["https://api.openai.com/v1"],
    Literal["global"],
    int,
    str,
    str,
    str,
    datetime,
    str,
    str,
    int,
    Literal["USD"],
    Literal["provider_month"],
    Literal["enforcing"],
    Literal["project_service_account"],
    Literal[False],
    Literal["gpt-transcribe"],
    Literal["tts-1"],
]


class SqlOpenAISpeechActivationPolicyGuard:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        runtime_identities: RuntimeProviderIdentityReader,
        clock: Clock,
    ) -> None:
        if not callable(uow_factory):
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

        def require(transaction: UnitOfWorkProtocol) -> _PolicySnapshotFields:
            policy = _require_current_openai_speech_policy(
                transaction,
                runtime_identities=self._runtime_identities,
                observed_at=now,
            )
            # Validate on the worker, but only transfer immutable data: the public
            # snapshot has methods and cannot cross the strict result boundary.
            return (
                policy.provider,
                policy.endpoint,
                policy.region,
                policy.review_version,
                policy.project_id_commitment_sha256,
                policy.provider_review_canonical_sha256,
                policy.provider_review_source_sha256,
                policy.provider_review_expires_at,
                policy.hard_limit_settings_commitment_sha256,
                policy.hard_limit_dashboard_evidence_sha256,
                policy.hard_limit_threshold_micros_usd,
                policy.hard_limit_currency,
                policy.hard_limit_interval,
                policy.hard_limit_enforcement_status,
                policy.runtime_credential_kind,
                policy.runtime_admin_key_present,
                policy.stt_model,
                policy.tts_model,
            )

        try:
            async with self._uow_factory() as uow:
                result = await uow.run_sync(require)
                await uow.rollback()
            return OpenAISpeechActivationPolicySnapshot(*result)
        except asyncio.CancelledError:
            raise
        except Exception:
            raise PermissionError(_ERROR) from None


def require_current_openai_speech_policy_in_transaction(
    transaction: UnitOfWorkProtocol,
    *,
    runtime_identity: RuntimeProviderIdentity,
    observed_at: datetime,
) -> OpenAISpeechActivationPolicySnapshot:
    """Validate speech policy in a caller-owned UoW using an observed identity."""

    try:
        if type(runtime_identity) is not RuntimeProviderIdentity:
            raise PermissionError(_ERROR)
        return _require_current_openai_speech_policy(
            transaction,
            runtime_identities=_ObservedRuntimeIdentityReader(runtime_identity),
            observed_at=_trusted_utc_observation(observed_at),
        )
    except Exception:
        raise PermissionError(_ERROR) from None


def _require_current_openai_speech_policy(
    transaction: UnitOfWorkProtocol,
    *,
    runtime_identities: RuntimeProviderIdentityReader,
    observed_at: datetime,
) -> OpenAISpeechActivationPolicySnapshot:
    store = ProviderReviewStore(transaction, runtime_identities)
    stt = store.require_current(_PROVIDER, _STT_MODEL, _STT_PURPOSE, observed_at)
    tts = store.require_current(_PROVIDER, _TTS_MODEL, _TTS_PURPOSE, observed_at)
    stt_review_canonical_sha256 = hashlib.sha256(canonical_bytes(stt)).hexdigest()
    tts_review_canonical_sha256 = hashlib.sha256(canonical_bytes(tts)).hexdigest()
    if not hmac.compare_digest(
        stt.provider_hard_limit.project_id_commitment_sha256,
        tts.provider_hard_limit.project_id_commitment_sha256,
    ):
        raise PermissionError(_ERROR)
    if (
        stt.review_version != tts.review_version
        or stt.endpoint != tts.endpoint
        or stt.region != tts.region
        or stt.source_sha256 != tts.source_sha256
        or stt.expires_at.astimezone(UTC) != tts.expires_at.astimezone(UTC)
        or not hmac.compare_digest(
            stt_review_canonical_sha256,
            tts_review_canonical_sha256,
        )
        or stt.provider_hard_limit != tts.provider_hard_limit
    ):
        raise PermissionError(_ERROR)
    hard_limit = stt.provider_hard_limit
    return OpenAISpeechActivationPolicySnapshot(
        provider=_PROVIDER,
        endpoint=_ENDPOINT,
        region=_REGION,
        review_version=stt.review_version,
        project_id_commitment_sha256=hard_limit.project_id_commitment_sha256,
        provider_review_canonical_sha256=stt_review_canonical_sha256,
        provider_review_source_sha256=stt.source_sha256,
        provider_review_expires_at=stt.expires_at.astimezone(UTC),
        hard_limit_settings_commitment_sha256=hard_limit.settings_commitment_sha256,
        hard_limit_dashboard_evidence_sha256=hard_limit.dashboard_evidence_sha256,
        hard_limit_threshold_micros_usd=hard_limit.threshold_micros_usd,
        hard_limit_currency=hard_limit.currency,
        hard_limit_interval=hard_limit.interval,
        hard_limit_enforcement_status=hard_limit.enforcement_status,
        runtime_credential_kind=hard_limit.runtime_credential_kind,
        runtime_admin_key_present=hard_limit.runtime_admin_key_present,
        stt_model=_STT_MODEL,
        tts_model=_TTS_MODEL,
    )


def require_current_openai_speech_activation(
    policy: OpenAISpeechActivationPolicySnapshot,
    stt: CloudRequestBoundSttEvidence,
    tts: CloudRequestBoundTtsEvidence,
    *,
    observed_at: datetime,
) -> CurrentOpenAISpeechActivation:
    """Bind an atomically read STT/TTS pair to one exact provider policy."""

    try:
        if (
            type(policy) is not OpenAISpeechActivationPolicySnapshot
            or type(stt) is not CloudRequestBoundSttEvidence
            or type(tts) is not CloudRequestBoundTtsEvidence
        ):
            raise PermissionError(_ERROR)
        observed = _trusted_utc_observation(observed_at)
        measured_at = _required_matching_time(stt.measured_at, tts.measured_at)
        issued_at = _required_matching_time(stt.issued_at, tts.issued_at)
        expires_at = _required_matching_time(stt.expires_at, tts.expires_at)
        review_id = openai_speech_activation_snapshot_uuid("review", policy)
        expected_stt_provenance = openai_speech_activation_snapshot_uuid("stt-provenance", policy)
        expected_tts_provenance = openai_speech_activation_snapshot_uuid("tts-provenance", policy)
        stt_receipt_id = _required_uuid(stt.receipt_id)
        tts_receipt_id = _required_uuid(tts.receipt_id)
        if (
            observed >= _trusted_now(policy.provider_review_expires_at)
            or stt.review_receipt_id != review_id
            or tts.review_receipt_id != review_id
            or stt.provenance_receipt_id != expected_stt_provenance
            or tts.provenance_receipt_id != expected_tts_provenance
            or stt_receipt_id == tts_receipt_id
            or stt.provider != policy.provider
            or tts.provider != policy.provider
            or stt.model != policy.stt_model
            or tts.model != policy.tts_model
            or stt.receipt_hmac_key_id != tts.receipt_hmac_key_id
            or type(stt.receipt_hmac_key_id) is not str
            or not stt.receipt_hmac_key_id
            or not measured_at <= issued_at <= observed < expires_at
        ):
            raise PermissionError(_ERROR)
        authority_body = canonical_mapping_bytes(
            {
                "expires_at": expires_at,
                "policy_commitment_sha256": policy.commitment_sha256(),
                "provider": policy.provider,
                "review_receipt_id": str(review_id),
                "review_version": policy.review_version,
                "stt_receipt_id": str(stt_receipt_id),
                "tts_receipt_id": str(tts_receipt_id),
            }
        )
        return CurrentOpenAISpeechActivation(
            policy=policy,
            stt=stt,
            tts=tts,
            authority_id=f"openai-speech:{hashlib.sha256(authority_body).hexdigest()}",
            generation=policy.review_version,
            observed_at=observed,
        )
    except PermissionError:
        raise PermissionError(_ERROR) from None
    except (AttributeError, TypeError, ValueError):
        raise PermissionError(_ERROR) from None


def _required_matching_time(left: object, right: object) -> datetime:
    left_time = _trusted_now(left)  # type: ignore[arg-type]
    right_time = _trusted_now(right)  # type: ignore[arg-type]
    if left_time != right_time:
        raise PermissionError(_ERROR)
    return left_time


def _trusted_utc_observation(value: datetime) -> datetime:
    if type(value) is not datetime or value.utcoffset() != timedelta(0):
        raise PermissionError(_ERROR)
    return value.astimezone(UTC)


class SqlOpenAISpeechActivationCommissioningGateway:
    """Durable owner-commissioning governance before a billable OpenAI probe."""

    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        policy_guard: OpenAISpeechActivationPolicyGuard,
        clock: Clock,
        receipt_id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        if not callable(uow_factory):
            raise TypeError("openai speech activation uow factory required")
        if not callable(getattr(policy_guard, "require_current", None)):
            raise TypeError("openai speech activation policy guard required")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("openai speech activation clock required")
        if not callable(receipt_id_factory):
            raise TypeError("openai speech activation receipt id factory required")
        self._uow_factory = uow_factory
        self._policy_guard = policy_guard
        self._clock = clock
        self._receipt_id_factory = receipt_id_factory

    async def run_probe(
        self,
        *,
        policy: OpenAISpeechActivationPolicySnapshot,
        purpose: Literal["cloud_stt", "cloud_tts"],
        model: Literal["gpt-transcribe", "tts-1"],
        request_capture: bytes,
        input_bytes: int,
        input_units: int,
        usage_ceiling_units: int,
        invoke: Callable[[], Awaitable[OpenAISpeechActivationProviderResponse]],
    ) -> OpenAIProviderProbeCapture:
        policy = _require_policy_snapshot(policy)
        _require_purpose_model(purpose, model)
        request_capture = _bounded_bytes(request_capture, label="request")
        input_bytes = _bounded_units(input_bytes, label="input bytes")
        input_units = _bounded_units(input_units, label="input units")
        usage_ceiling_units = _bounded_units(usage_ceiling_units, label="usage ceiling")
        if len(request_capture) != input_bytes or usage_ceiling_units < input_units:
            raise PermissionError(_ERROR)
        await self._require_matching_current(policy)
        issued_at = _trusted_now(self._clock.now())
        expires_at = issued_at + timedelta(seconds=_COMMISSIONING_AUTHORITY_TTL_SECONDS)
        route_authorization_id = _required_uuid(self._receipt_id_factory())
        budget_reservation_id = _required_uuid(self._receipt_id_factory())
        attempt_id = _required_uuid(self._receipt_id_factory())
        provider_call_id = _required_uuid(self._receipt_id_factory())
        authority_key = _authority_key(provider_call_id)
        authority_record = _governance_authority_record(
            policy=policy,
            purpose=purpose,
            model=model,
            route_authorization_id=route_authorization_id,
            budget_reservation_id=budget_reservation_id,
            attempt_id=attempt_id,
            provider_call_id=provider_call_id,
            request_capture=request_capture,
            input_bytes=input_bytes,
            input_units=input_units,
            usage_ceiling_units=usage_ceiling_units,
            issued_at=issued_at,
            expires_at=expires_at,
            state="authorized",
        )
        authorized_value_json = _canonical_json_text(authority_record)
        await self._insert_runtime_setting(authority_key, authority_record, issued_at)
        try:
            provider_response = _require_provider_response(await invoke())
            finished_at = _trusted_now(self._clock.now())
            billable_units, accounting_basis = _accounted_billable_units(
                purpose=purpose,
                input_units=input_units,
                usage_ceiling_units=usage_ceiling_units,
                provider_response=provider_response,
            )
            receipt = OpenAISpeechActivationGovernanceReceipt(
                purpose=purpose,
                provider=_PROVIDER,
                model=model,
                route_authorization_id=route_authorization_id,
                budget_reservation_id=budget_reservation_id,
                attempt_id=attempt_id,
                provider_call_id=provider_call_id,
                provider_usage_receipt_id=_required_uuid(self._receipt_id_factory()),
                policy_commitment_sha256=policy.commitment_sha256(),
                request_capture_sha256_b64=_sha256_b64(request_capture),
                response_capture_sha256_b64=_sha256_b64(provider_response.response_body),
                provider_request_id=provider_response.provider_request_id,
                accounting_basis=accounting_basis,
                input_bytes=input_bytes,
                input_units=input_units,
                billable_units=billable_units,
                issued_at=issued_at,
                finished_at=finished_at,
                expires_at=expires_at,
            )
            await self._persist_success(
                authority_key=authority_key,
                authority_record=authority_record,
                authorized_value_json=authorized_value_json,
                receipt=receipt,
                finished_at=finished_at,
            )
            return OpenAIProviderProbeCapture(
                provider_request_id=provider_response.provider_request_id,
                request_body=request_capture,
                response_body=provider_response.response_body,
                governance_receipt=receipt,
            )
        except asyncio.CancelledError as error:
            await self._settle_cancelled_authority(
                authority_key=authority_key,
                authority_record=authority_record,
                authorized_value_json=authorized_value_json,
                cancellation=error,
            )
            raise
        except Exception as error:
            await self._settle_failed_authority(
                authority_key=authority_key,
                authority_record=authority_record,
                authorized_value_json=authorized_value_json,
                primary_error=error,
            )
            raise

    async def _require_matching_current(
        self,
        policy: OpenAISpeechActivationPolicySnapshot,
    ) -> None:
        fresh = await self._policy_guard.require_current()
        _require_policy_match(policy, fresh)

    async def _insert_runtime_setting(
        self,
        key: str,
        value: dict[str, object],
        now: datetime,
    ) -> None:
        def insert(transaction: UnitOfWorkProtocol) -> None:
            changed = transaction.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (
                    key,
                    canonical_mapping_bytes(value).decode("utf-8"),
                    _utc_storage(now),
                ),
            )
            if changed.rowcount != 1:
                raise PermissionError(_ERROR)

        async with self._uow_factory() as uow:
            await uow.run_sync(insert)
            await uow.commit()

    async def _persist_success(
        self,
        *,
        authority_key: str,
        authority_record: dict[str, object],
        authorized_value_json: str,
        receipt: OpenAISpeechActivationGovernanceReceipt,
        finished_at: datetime,
    ) -> None:
        used_authority = dict(authority_record)
        used_authority.update(
            {
                "provider_request_id": receipt.provider_request_id,
                "provider_usage_receipt_id": str(receipt.provider_usage_receipt_id),
                "state": "used",
                "used_at": finished_at,
            }
        )
        usage_key = _usage_key(receipt.provider_usage_receipt_id)
        usage_record = _governance_receipt_record(receipt)

        def persist(transaction: UnitOfWorkProtocol) -> None:
            updated = transaction.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=?,version=version+1,updated_at=? "
                "WHERE key=? AND version=1 AND value_json=?",
                (
                    _canonical_json_text(used_authority),
                    _utc_storage(finished_at),
                    authority_key,
                    authorized_value_json,
                ),
            )
            if updated.rowcount != 1:
                raise PermissionError(_ERROR)
            inserted = transaction.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (
                    usage_key,
                    _canonical_json_text(usage_record),
                    _utc_storage(finished_at),
                ),
            )
            if inserted.rowcount != 1:
                raise PermissionError(_ERROR)

        async with self._uow_factory() as uow:
            await uow.run_sync(persist)
            await uow.commit()

    async def _settle_cancelled_authority(
        self,
        *,
        authority_key: str,
        authority_record: dict[str, object],
        authorized_value_json: str,
        cancellation: asyncio.CancelledError,
    ) -> None:
        cleanup = asyncio.create_task(
            self._settle_authority_terminal(
                authority_key=authority_key,
                authority_record=authority_record,
                authorized_value_json=authorized_value_json,
                state="cancelled_uncertain",
            )
        )
        try:
            await asyncio.wait_for(
                asyncio.shield(cleanup),
                timeout=_SETTLEMENT_TIMEOUT_SECONDS,
            )
        except Exception as error:
            cancellation.add_note(f"{_SETTLEMENT_FAILURE_NOTE}: {type(error).__name__}")

    async def _settle_failed_authority(
        self,
        *,
        authority_key: str,
        authority_record: dict[str, object],
        authorized_value_json: str,
        primary_error: Exception,
    ) -> None:
        try:
            await self._settle_authority_terminal(
                authority_key=authority_key,
                authority_record=authority_record,
                authorized_value_json=authorized_value_json,
                state="failed_uncertain",
            )
        except Exception as error:
            primary_error.add_note(f"{_SETTLEMENT_FAILURE_NOTE}: {type(error).__name__}")

    async def _settle_authority_terminal(
        self,
        *,
        authority_key: str,
        authority_record: dict[str, object],
        authorized_value_json: str,
        state: Literal["cancelled_uncertain", "failed_uncertain"],
    ) -> None:
        settled_at = _trusted_now(self._clock.now())
        terminal_authority = dict(authority_record)
        terminal_authority.update({"settled_at": settled_at, "state": state})

        def update(transaction: UnitOfWorkProtocol) -> None:
            changed = transaction.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=?,version=version+1,updated_at=? "
                "WHERE key=? AND version=1 AND value_json=?",
                (
                    _canonical_json_text(terminal_authority),
                    _utc_storage(settled_at),
                    authority_key,
                    authorized_value_json,
                ),
            )
            if changed.rowcount != 1:
                raise PermissionError(_ERROR)

        async with self._uow_factory() as uow:
            await uow.run_sync(update)
            await uow.commit()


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
            primary_error: BaseException | None = None
            try:
                tts_capture = await client.collect_tts_activation_evidence(policy)
                _require_governed_capture(
                    tts_capture,
                    purpose=_TTS_PURPOSE,
                    model=_TTS_MODEL,
                    policy=policy,
                )
                require_openai_activation_tts_pcm(tts_capture.response_body)
                stt_policy = await self._policy_guard.require_current()
                _require_policy_match(policy, stt_policy)
                stt_capture = await client.collect_stt_activation_evidence(stt_policy)
                _require_governed_capture(
                    stt_capture,
                    purpose=_STT_PURPOSE,
                    model=_STT_MODEL,
                    policy=stt_policy,
                )
                require_openai_activation_stt_response(
                    stt_capture.response_body,
                    expected_usage_millis=stt_capture.governance_receipt.billable_units,
                )
            except BaseException as error:
                primary_error = error
                raise
            finally:
                try:
                    await _close_client(client)
                except BaseException as close_error:
                    if primary_error is None:
                        if isinstance(close_error, asyncio.CancelledError):
                            raise PermissionError(_ERROR) from None
                        raise
                    _add_client_cleanup_note(primary_error, close_error)
            after_policy = await self._policy_guard.require_current()
            _require_policy_match(policy, after_policy)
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
        _require_governed_capture(capture, purpose=_STT_PURPOSE, model=_STT_MODEL, policy=policy)
        require_openai_activation_stt_response(
            capture.response_body,
            expected_usage_millis=capture.governance_receipt.billable_units,
        )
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
        _require_governed_capture(capture, purpose=_TTS_PURPOSE, model=_TTS_MODEL, policy=policy)
        require_openai_activation_tts_pcm(capture.response_body)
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


def require_openai_activation_tts_pcm(value: bytes) -> bytes:
    pcm = _bounded_bytes(value, label="tts pcm")
    if len(pcm) < 24 or len(pcm) > _MAX_TTS_PCM_BYTES or len(pcm) % 2 != 0 or not any(pcm):
        raise ValueError("openai activation tts pcm source invalid")
    duration_millis = (len(pcm) // 2) * 1000 // _TTS_SAMPLE_RATE_HZ
    if not 1 <= duration_millis <= _MAX_TTS_PCM_MILLIS:
        raise ValueError("openai activation tts pcm source invalid")
    return pcm


def require_openai_activation_stt_response(
    value: bytes,
    *,
    expected_usage_millis: int | None = None,
) -> int:
    _bounded_bytes(value, label="stt response")
    try:
        payload = parse_bounded_json_value(
            value,
            max_bytes=_MAX_STT_RESPONSE_BYTES,
            max_depth=4,
            max_containers=16,
            max_structure_tokens=64,
        )
    except Exception as error:
        raise ValueError("openai activation stt response invalid") from error
    if not isinstance(payload, dict):
        raise ValueError("openai activation stt response invalid")
    text = payload.get("text")
    usage = payload.get("usage")
    if type(text) is not str or _normalized_transcript(text) != _FIXED_PROBE_TRANSCRIPT:
        raise ValueError("openai activation stt response invalid")
    if not isinstance(usage, dict) or set(usage) != {"seconds", "type"}:
        raise ValueError("openai activation stt response invalid")
    if usage.get("type") != "duration":
        raise ValueError("openai activation stt response invalid")
    seconds = usage.get("seconds")
    if type(seconds) is bool or not isinstance(seconds, (int, Decimal)):
        raise ValueError("openai activation stt response invalid")
    try:
        millis_decimal = Decimal(seconds) * Decimal(1000)
    except Exception as error:
        raise ValueError("openai activation stt response invalid") from error
    if millis_decimal != millis_decimal.to_integral_value():
        raise ValueError("openai activation stt response invalid")
    millis = int(millis_decimal)
    if not 1 <= millis <= _MAX_STT_USAGE_MILLIS:
        raise ValueError("openai activation stt response invalid")
    if expected_usage_millis is not None:
        expected = _bounded_units(expected_usage_millis, label="expected usage")
        if abs(millis - expected) > 1000:
            raise ValueError("openai activation stt response invalid")
    return millis


async def _close_client(client: OpenAISpeechActivationClient) -> None:
    close = getattr(client, "aclose", None)
    if callable(close):
        await close()


def _add_client_cleanup_note(primary_error: BaseException, close_error: BaseException) -> None:
    primary_error.add_note(
        f"openai speech activation client cleanup failed: {type(close_error).__name__}"
    )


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


def _bounded_units(value: object, *, label: str) -> int:
    if type(value) is not int or not 1 <= value <= _MAX_CAPTURE_BYTES:
        raise ValueError(f"openai speech activation {label} invalid")
    return value


def _require_policy_snapshot(
    value: OpenAISpeechActivationPolicySnapshot,
) -> OpenAISpeechActivationPolicySnapshot:
    if type(value) is not OpenAISpeechActivationPolicySnapshot:
        raise PermissionError(_ERROR)
    return value


def _require_policy_match(
    expected: OpenAISpeechActivationPolicySnapshot,
    actual: OpenAISpeechActivationPolicySnapshot,
) -> None:
    if _require_policy_snapshot(actual) != _require_policy_snapshot(expected):
        raise PermissionError(_ERROR)


def _require_provider_response(value: object) -> OpenAISpeechActivationProviderResponse:
    if type(value) is not OpenAISpeechActivationProviderResponse:
        raise ValueError("openai speech activation provider response invalid")
    return value


def _require_governance_receipt(value: object) -> OpenAISpeechActivationGovernanceReceipt:
    if type(value) is not OpenAISpeechActivationGovernanceReceipt:
        raise ValueError("openai speech activation governance receipt invalid")
    return value


def _require_governed_capture(
    capture: object,
    *,
    purpose: Literal["cloud_stt", "cloud_tts"],
    model: Literal["gpt-transcribe", "tts-1"],
    policy: OpenAISpeechActivationPolicySnapshot,
) -> OpenAIProviderProbeCapture:
    if type(capture) is not OpenAIProviderProbeCapture:
        raise PermissionError(_ERROR)
    receipt = _require_governance_receipt(capture.governance_receipt)
    _require_purpose_model(receipt.purpose, receipt.model)
    if (
        receipt.purpose != purpose
        or receipt.model != model
        or not hmac.compare_digest(receipt.policy_commitment_sha256, policy.commitment_sha256())
    ):
        raise PermissionError(_ERROR)
    return capture


def _require_purpose_model(
    purpose: Literal["cloud_stt", "cloud_tts"],
    model: Literal["gpt-transcribe", "tts-1"],
) -> None:
    if (purpose == _STT_PURPOSE and model == _STT_MODEL) or (
        purpose == _TTS_PURPOSE and model == _TTS_MODEL
    ):
        return
    raise ValueError("openai speech activation route invalid")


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


def _canonical_json_text(value: dict[str, object]) -> str:
    return canonical_mapping_bytes(value).decode("utf-8")


def _require_sha256_b64(value: object, *, label: str) -> str:
    if type(value) is not str:
        raise ValueError(f"openai speech activation {label} hash invalid")
    try:
        return validate_canonical_base64(value, expected_bytes=32, label=label)
    except ValueError as error:
        raise ValueError(f"openai speech activation {label} hash invalid") from error


def _normalized_transcript(value: str) -> str:
    return " ".join(
        "".join(character.lower() if character.isalnum() else " " for character in value).split()
    )


def _accounted_billable_units(
    *,
    purpose: Literal["cloud_stt", "cloud_tts"],
    input_units: int,
    usage_ceiling_units: int,
    provider_response: OpenAISpeechActivationProviderResponse,
) -> tuple[int, Literal["request_bound_exact", "provider_reported_exact"]]:
    if purpose == _TTS_PURPOSE:
        if provider_response.reported_usage_units is not None or usage_ceiling_units != input_units:
            raise PermissionError(_ERROR)
        return input_units, "request_bound_exact"
    reported = provider_response.reported_usage_units
    if reported is None or reported > usage_ceiling_units:
        raise PermissionError(_ERROR)
    return reported, "provider_reported_exact"


def _governance_authority_record(
    *,
    policy: OpenAISpeechActivationPolicySnapshot,
    purpose: Literal["cloud_stt", "cloud_tts"],
    model: Literal["gpt-transcribe", "tts-1"],
    route_authorization_id: UUID,
    budget_reservation_id: UUID,
    attempt_id: UUID,
    provider_call_id: UUID,
    request_capture: bytes,
    input_bytes: int,
    input_units: int,
    usage_ceiling_units: int,
    issued_at: datetime,
    expires_at: datetime,
    state: Literal["authorized", "used"],
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.openai-speech-activation-authority.v1",
        "attempt_id": str(attempt_id),
        "budget_reservation_id": str(budget_reservation_id),
        "endpoint": policy.endpoint,
        "expires_at": expires_at,
        "hard_limit_settings_commitment_sha256": policy.hard_limit_settings_commitment_sha256,
        "hard_limit_threshold_micros_usd": policy.hard_limit_threshold_micros_usd,
        "input_bytes": input_bytes,
        "input_units": input_units,
        "issued_at": issued_at,
        "model": model,
        "policy_commitment_sha256": policy.commitment_sha256(),
        "project_id_commitment_sha256": policy.project_id_commitment_sha256,
        "provider": policy.provider,
        "provider_call_id": str(provider_call_id),
        "provider_review_canonical_sha256": policy.provider_review_canonical_sha256,
        "purpose": purpose,
        "request_capture_sha256_b64": _sha256_b64(request_capture),
        "route_authorization_id": str(route_authorization_id),
        "state": state,
        "usage_ceiling_units": usage_ceiling_units,
    }


def _governance_receipt_record(
    receipt: OpenAISpeechActivationGovernanceReceipt,
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.openai-speech-activation-usage-receipt.v1",
        "accounting_basis": receipt.accounting_basis,
        "attempt_id": str(receipt.attempt_id),
        "billable_units": receipt.billable_units,
        "budget_reservation_id": str(receipt.budget_reservation_id),
        "expires_at": receipt.expires_at,
        "finished_at": receipt.finished_at,
        "input_bytes": receipt.input_bytes,
        "input_units": receipt.input_units,
        "issued_at": receipt.issued_at,
        "model": receipt.model,
        "policy_commitment_sha256": receipt.policy_commitment_sha256,
        "provider": receipt.provider,
        "provider_call_id": str(receipt.provider_call_id),
        "provider_request_id": receipt.provider_request_id,
        "provider_usage_receipt_id": str(receipt.provider_usage_receipt_id),
        "purpose": receipt.purpose,
        "request_capture_sha256_b64": receipt.request_capture_sha256_b64,
        "response_capture_sha256_b64": receipt.response_capture_sha256_b64,
        "route_authorization_id": str(receipt.route_authorization_id),
    }


def _authority_key(provider_call_id: UUID) -> str:
    return f"provider.openai.speech_activation.authority.{provider_call_id}"


def _usage_key(provider_usage_receipt_id: UUID) -> str:
    return f"provider.openai.speech_activation.usage.{provider_usage_receipt_id}"


def openai_speech_activation_snapshot_uuid(
    label: Literal["review", "stt-provenance", "tts-provenance"],
    policy: OpenAISpeechActivationPolicySnapshot,
) -> UUID:
    """Derive the commissioning identifier bound to one exact policy snapshot."""

    if label not in {"review", "stt-provenance", "tts-provenance"}:
        raise PermissionError(_ERROR)
    policy = _require_policy_snapshot(policy)
    body = canonical_mapping_bytes(
        {
            "endpoint": policy.endpoint,
            "label": label,
            "policy_commitment_sha256": policy.commitment_sha256(),
            "provider": policy.provider,
            "stt_model": policy.stt_model,
            "tts_model": policy.tts_model,
        }
    )
    digest = bytearray(hashlib.sha256(body).digest()[:16])
    digest[6] = (digest[6] & 0x0F) | 0x50
    digest[8] = (digest[8] & 0x3F) | 0x80
    return UUID(bytes=bytes(digest))


def _snapshot_uuid(
    label: Literal["review", "stt-provenance", "tts-provenance"],
    policy: OpenAISpeechActivationPolicySnapshot,
) -> UUID:
    return openai_speech_activation_snapshot_uuid(label, policy)


def _utc_storage(value: datetime) -> str:
    normalized = _trusted_now(value)
    return normalized.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


__all__ = [
    "CurrentOpenAISpeechActivation",
    "OpenAISpeechActivationCommissioningGateway",
    "OpenAISpeechActivationGovernanceReceipt",
    "OpenAISpeechActivationProviderResponse",
    "OpenAIProviderProbeCapture",
    "OpenAISpeechActivationApproval",
    "OpenAISpeechActivationCommissioner",
    "OpenAISpeechActivationCommissioningResult",
    "OpenAISpeechActivationPolicySnapshot",
    "SqlOpenAISpeechActivationPolicyGuard",
    "SqlOpenAISpeechActivationCommissioningGateway",
    "openai_speech_activation_snapshot_uuid",
    "require_current_openai_speech_activation",
    "require_current_openai_speech_policy_in_transaction",
    "require_openai_activation_stt_response",
    "require_openai_activation_tts_pcm",
]
