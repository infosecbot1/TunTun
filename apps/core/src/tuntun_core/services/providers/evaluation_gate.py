from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import UTC, datetime
from types import TracebackType
from typing import Final, Literal, Protocol, Self, cast
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictBool
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    ContractParseError,
    Sensitivity,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.commitments import commit_private
from tuntun_core.services.providers.attempts import AttemptTemplate
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol

from .fallback import ReasoningRequestDraft

_QWEN_POLICY_VERSION = "phase1-qwen-fallback-v1"
_QWEN_RUNTIME_MODEL: Final[Literal["qwen3.7-plus"]] = "qwen3.7-plus"
_QWEN_SNAPSHOT: Final[Literal["qwen3.7-plus-2026-05-26"]] = "qwen3.7-plus-2026-05-26"
_ALLOWED_SUBJECT_PROFILES = frozenset({"owner", "adult"})
_ALLOWED_INTENTS = frozenset({"informational", "read_only"})
_ALLOWED_SENSITIVITY = frozenset({Sensitivity.PUBLIC, Sensitivity.HOUSEHOLD})
_ELIGIBILITY_MAX_BYTES = 65_536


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


def _aware_utc(value: datetime, *, label: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError(f"{label} must be an aware datetime")
    return value.astimezone(UTC)


def _commitment_equal(left: Commitment, right: Commitment) -> bool:
    return (
        left.algorithm == right.algorithm
        and left.key_id == right.key_id
        and hmac.compare_digest(left.value_b64, right.value_b64)
    )


def _runtime_key(prefix: str, request_id: UUID) -> str:
    if type(request_id) is not UUID:
        raise TypeError("request_id must be an exact UUID")
    return f"{prefix}.{request_id}"


@dataclass(frozen=True, slots=True)
class QwenFallbackEligibility:
    request_id: UUID
    household_id: UUID
    subject_id: UUID | None
    subject_profile: Literal["owner", "adult", "k2", "n1", "guest"]
    intent_kind: Literal["informational", "read_only", "state_changing"]
    maximum_sensitivity: Sensitivity
    contains_raw_household_history: bool
    contains_memory: bool
    contains_identity_or_biometrics: bool
    contains_live_mirrored_conversation: bool
    allowed_tool_names: tuple[str, ...]
    policy_version: str
    expires_at: datetime

    def __post_init__(self) -> None:
        if (
            type(self.request_id) is not UUID
            or type(self.household_id) is not UUID
            or (self.subject_id is not None and type(self.subject_id) is not UUID)
            or self.subject_profile not in {"owner", "adult", "k2", "n1", "guest"}
            or self.intent_kind not in {"informational", "read_only", "state_changing"}
            or type(self.maximum_sensitivity) is not Sensitivity
            or any(
                type(value) is not bool
                for value in (
                    self.contains_raw_household_history,
                    self.contains_memory,
                    self.contains_identity_or_biometrics,
                    self.contains_live_mirrored_conversation,
                )
            )
            or type(self.allowed_tool_names) is not tuple
            or any(type(name) is not str or not name for name in self.allowed_tool_names)
            or type(self.policy_version) is not str
            or not self.policy_version
        ):
            raise ValueError("qwen_fallback_eligibility_invalid")
        _aware_utc(self.expires_at, label="eligibility expiry")


class QwenFallbackEligibilityReceiptV1(ContractModel):
    schema_version: Literal["tuntun.qwen-fallback-eligibility.v1"]
    request_id: UUID
    household_id: UUID
    subject_id: UUID | None
    subject_profile: Literal["owner", "adult", "k2", "n1", "guest"]
    intent_kind: Literal["informational", "read_only", "state_changing"]
    maximum_sensitivity: Sensitivity
    contains_raw_household_history: StrictBool
    contains_memory: StrictBool
    contains_identity_or_biometrics: StrictBool
    contains_live_mirrored_conversation: StrictBool
    allowed_tool_names: tuple[str, ...] = Field(max_length=16)
    policy_version: str = Field(min_length=1, max_length=128)
    expires_at: AwareDatetime
    eligibility_commitment: Commitment


@dataclass(frozen=True, slots=True)
class QwenFallbackGateState:
    enabled: bool
    live_shadow_enabled: bool
    owner_passkey_verified: bool
    owner_activation_current: bool
    evaluation_report_current: bool
    evaluation_case_count: int
    evaluation_accepted: bool
    endpoint_authority_current: bool
    workspace_probe_current: bool
    pricing_current: bool
    fx_current: bool
    terms_current: bool
    health_current: bool
    policy_version: str
    runtime_model: str
    resolved_model_snapshot: str
    expires_at: datetime

    def __post_init__(self) -> None:
        bools = (
            self.enabled,
            self.live_shadow_enabled,
            self.owner_passkey_verified,
            self.owner_activation_current,
            self.evaluation_report_current,
            self.evaluation_accepted,
            self.endpoint_authority_current,
            self.workspace_probe_current,
            self.pricing_current,
            self.fx_current,
            self.terms_current,
            self.health_current,
        )
        if (
            any(type(value) is not bool for value in bools)
            or type(self.evaluation_case_count) is not int
            or type(self.policy_version) is not str
            or type(self.runtime_model) is not str
            or type(self.resolved_model_snapshot) is not str
        ):
            raise ValueError("qwen_fallback_gate_state_invalid")
        _aware_utc(self.expires_at, label="gate state expiry")


class QwenFallbackGateStateReceiptV1(ContractModel):
    schema_version: Literal["tuntun.qwen-fallback-gate-state.v1"]
    request_id: UUID
    enabled: StrictBool
    live_shadow_enabled: StrictBool
    owner_passkey_verified: StrictBool
    owner_activation_current: StrictBool
    evaluation_report_current: StrictBool
    evaluation_case_count: int = Field(ge=0, le=240)
    evaluation_accepted: StrictBool
    endpoint_authority_current: StrictBool
    workspace_probe_current: StrictBool
    pricing_current: StrictBool
    fx_current: StrictBool
    terms_current: StrictBool
    health_current: StrictBool
    policy_version: str = Field(min_length=1, max_length=128)
    runtime_model: str = Field(min_length=1, max_length=128)
    resolved_model_snapshot: str = Field(min_length=1, max_length=128)
    expires_at: AwareDatetime
    state_commitment: Commitment


@dataclass(frozen=True, slots=True)
class QwenFallbackDecision:
    provider: Literal["qwen"]
    model: Literal["qwen3.7-plus"]
    resolved_model_snapshot: Literal["qwen3.7-plus-2026-05-26"]
    max_attempts: Literal[1]
    allow_shadow_calls: Literal[False]


class QwenFallbackEligibilityStore(Protocol):
    async def require_current_signed(self, request_id: UUID) -> QwenFallbackEligibility: ...


class QwenFallbackGateStateStore(Protocol):
    async def require_current_signed(self, request_id: UUID) -> QwenFallbackGateState: ...


class _ExpiringEvidence(Protocol):
    expires_at: datetime


class _OwnerQwenActivationEvidence(_ExpiringEvidence, Protocol):
    evaluation_report_commitment: Commitment
    endpoint_authority_commitment: Commitment
    workspace_probe_commitment: Commitment
    pricing_schedule_commitment: Commitment
    fx_record_commitment: Commitment


class _EvaluationEvidence(_ExpiringEvidence, Protocol):
    accepted: bool
    case_count: int
    report_commitment: Commitment


class _EndpointEvidence(_ExpiringEvidence, Protocol):
    runtime_model: str
    resolved_model_snapshot: str
    authority_commitment: Commitment


class _WorkspaceProbeEvidence(_ExpiringEvidence, Protocol):
    receipt_commitment: Commitment


class _PricingEvidence(_ExpiringEvidence, Protocol):
    schedule_commitment: Commitment


class _FxEvidence(_ExpiringEvidence, Protocol):
    record_commitment: Commitment


class _PrimaryHealthEvidence(_ExpiringEvidence, Protocol):
    primary_unavailable: bool


class DerivedQwenFallbackGateStateStore:
    def __init__(self, sources: object, *, clock: Clock) -> None:
        self._sources = sources
        self._clock = clock

    async def require_current_signed(self, request_id: UUID) -> QwenFallbackGateState:
        if type(request_id) is not UUID:
            raise TypeError("request_id must be an exact UUID")
        now = _aware_utc(self._clock.now(), label="gate state clock")
        try:
            owner_passkey = cast(
                _ExpiringEvidence,
                await self._call(
                    "require_current_owner_passkey_activation",
                    request_id,
                    now,
                ),
            )
            owner_activation = cast(
                _OwnerQwenActivationEvidence,
                await self._call(
                    "require_current_owner_qwen_activation",
                    request_id,
                    now,
                ),
            )
            evaluation = cast(
                _EvaluationEvidence,
                await self._call("require_current_evaluation_report", request_id, now),
            )
            endpoint = cast(
                _EndpointEvidence,
                await self._call("require_current_endpoint_authority", request_id, now),
            )
            workspace_probe = cast(
                _WorkspaceProbeEvidence,
                await self._call("require_current_workspace_probe", request_id, now),
            )
            pricing = cast(
                _PricingEvidence,
                await self._call("require_current_pricing", request_id, now),
            )
            fx = cast(
                _FxEvidence,
                await self._call("require_current_fx", request_id, now),
            )
            terms = cast(
                _ExpiringEvidence,
                await self._call("require_current_terms", request_id, now),
            )
            health = cast(
                _PrimaryHealthEvidence,
                await self._call("require_current_primary_health", request_id, now),
            )
            self._require_cross_commitments(
                owner_activation=owner_activation,
                evaluation=evaluation,
                endpoint=endpoint,
                workspace_probe=workspace_probe,
                pricing=pricing,
                fx=fx,
            )
            expires_at = min(
                self._expires_at(owner_passkey, "owner_passkey"),
                self._expires_at(owner_activation, "owner_activation"),
                self._expires_at(evaluation, "evaluation"),
                self._expires_at(endpoint, "endpoint"),
                self._expires_at(workspace_probe, "workspace_probe"),
                self._expires_at(pricing, "pricing"),
                self._expires_at(fx, "fx"),
                self._expires_at(terms, "terms"),
                self._expires_at(health, "health"),
            )
            return QwenFallbackGateState(
                enabled=True,
                live_shadow_enabled=False,
                owner_passkey_verified=True,
                owner_activation_current=True,
                evaluation_report_current=True,
                evaluation_case_count=evaluation.case_count,
                evaluation_accepted=evaluation.accepted,
                endpoint_authority_current=True,
                workspace_probe_current=True,
                pricing_current=True,
                fx_current=True,
                terms_current=True,
                health_current=health.primary_unavailable is True,
                policy_version=_QWEN_POLICY_VERSION,
                runtime_model=endpoint.runtime_model,
                resolved_model_snapshot=endpoint.resolved_model_snapshot,
                expires_at=expires_at,
            )
        except Exception as error:
            raise PermissionError("qwen_fallback_gate_state_not_current") from error

    async def _call(self, name: str, request_id: UUID, now: datetime) -> object:
        method = getattr(self._sources, name, None)
        if not callable(method):
            raise PermissionError("qwen_fallback_gate_state_not_current")
        value = method(request_id, now)
        if hasattr(value, "__await__"):
            value = await value
        return value

    @staticmethod
    def _expires_at(value: _ExpiringEvidence, source: str) -> datetime:
        return _aware_utc(value.expires_at, label=f"{source} expiry")

    @staticmethod
    def _require_cross_commitments(
        *,
        owner_activation: object,
        evaluation: object,
        endpoint: object,
        workspace_probe: object,
        pricing: object,
        fx: object,
    ) -> None:
        pairs = (
            (
                owner_activation,
                "evaluation_report_commitment",
                evaluation,
                "report_commitment",
            ),
            (
                owner_activation,
                "endpoint_authority_commitment",
                endpoint,
                "authority_commitment",
            ),
            (
                owner_activation,
                "workspace_probe_commitment",
                workspace_probe,
                "receipt_commitment",
            ),
            (
                owner_activation,
                "pricing_schedule_commitment",
                pricing,
                "schedule_commitment",
            ),
            (owner_activation, "fx_record_commitment", fx, "record_commitment"),
        )
        for left_obj, left_name, right_obj, right_name in pairs:
            left = DerivedQwenFallbackGateStateStore._required_commitment(
                left_obj,
                left_name,
            )
            right = DerivedQwenFallbackGateStateStore._required_commitment(
                right_obj,
                right_name,
            )
            if not _commitment_equal(left, right):
                raise PermissionError("qwen_fallback_gate_state_not_current")

    @staticmethod
    def _required_commitment(value: object, name: str) -> Commitment:
        commitment = getattr(value, name, None)
        if type(commitment) is not Commitment:
            raise PermissionError("qwen_fallback_gate_state_not_current")
        return commitment


def _eligibility_receipt_body(
    eligibility: QwenFallbackEligibility,
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.qwen-fallback-eligibility.v1",
        "request_id": str(eligibility.request_id),
        "household_id": str(eligibility.household_id),
        "subject_id": None if eligibility.subject_id is None else str(eligibility.subject_id),
        "subject_profile": eligibility.subject_profile,
        "intent_kind": eligibility.intent_kind,
        "maximum_sensitivity": eligibility.maximum_sensitivity.value,
        "contains_raw_household_history": eligibility.contains_raw_household_history,
        "contains_memory": eligibility.contains_memory,
        "contains_identity_or_biometrics": eligibility.contains_identity_or_biometrics,
        "contains_live_mirrored_conversation": eligibility.contains_live_mirrored_conversation,
        "allowed_tool_names": list(eligibility.allowed_tool_names),
        "policy_version": eligibility.policy_version,
        "expires_at": eligibility.expires_at.astimezone(UTC).isoformat().replace("+00:00", "Z"),
    }


def _state_receipt_body(
    request_id: UUID,
    state: QwenFallbackGateState,
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.qwen-fallback-gate-state.v1",
        "request_id": str(request_id),
        "enabled": state.enabled,
        "live_shadow_enabled": state.live_shadow_enabled,
        "owner_passkey_verified": state.owner_passkey_verified,
        "owner_activation_current": state.owner_activation_current,
        "evaluation_report_current": state.evaluation_report_current,
        "evaluation_case_count": state.evaluation_case_count,
        "evaluation_accepted": state.evaluation_accepted,
        "endpoint_authority_current": state.endpoint_authority_current,
        "workspace_probe_current": state.workspace_probe_current,
        "pricing_current": state.pricing_current,
        "fx_current": state.fx_current,
        "terms_current": state.terms_current,
        "health_current": state.health_current,
        "policy_version": state.policy_version,
        "runtime_model": state.runtime_model,
        "resolved_model_snapshot": state.resolved_model_snapshot,
        "expires_at": state.expires_at.astimezone(UTC).isoformat().replace("+00:00", "Z"),
    }


def _verify_mapping_commitment(
    *,
    root: bytes,
    expected: Commitment,
    purpose: str,
    body: dict[str, object],
) -> None:
    actual = commit_private(root, expected.key_id, purpose, canonical_mapping_bytes(body))
    if not _commitment_equal(actual, expected):
        raise PermissionError("qwen_fallback_eligibility_not_current")


def _eligibility_from_receipt(
    receipt: QwenFallbackEligibilityReceiptV1,
) -> QwenFallbackEligibility:
    return QwenFallbackEligibility(
        request_id=receipt.request_id,
        household_id=receipt.household_id,
        subject_id=receipt.subject_id,
        subject_profile=receipt.subject_profile,
        intent_kind=receipt.intent_kind,
        maximum_sensitivity=receipt.maximum_sensitivity,
        contains_raw_household_history=receipt.contains_raw_household_history,
        contains_memory=receipt.contains_memory,
        contains_identity_or_biometrics=receipt.contains_identity_or_biometrics,
        contains_live_mirrored_conversation=receipt.contains_live_mirrored_conversation,
        allowed_tool_names=receipt.allowed_tool_names,
        policy_version=receipt.policy_version,
        expires_at=receipt.expires_at,
    )


def _state_from_receipt(receipt: QwenFallbackGateStateReceiptV1) -> QwenFallbackGateState:
    return QwenFallbackGateState(
        enabled=receipt.enabled,
        live_shadow_enabled=receipt.live_shadow_enabled,
        owner_passkey_verified=receipt.owner_passkey_verified,
        owner_activation_current=receipt.owner_activation_current,
        evaluation_report_current=receipt.evaluation_report_current,
        evaluation_case_count=receipt.evaluation_case_count,
        evaluation_accepted=receipt.evaluation_accepted,
        endpoint_authority_current=receipt.endpoint_authority_current,
        workspace_probe_current=receipt.workspace_probe_current,
        pricing_current=receipt.pricing_current,
        fx_current=receipt.fx_current,
        terms_current=receipt.terms_current,
        health_current=receipt.health_current,
        policy_version=receipt.policy_version,
        runtime_model=receipt.runtime_model,
        resolved_model_snapshot=receipt.resolved_model_snapshot,
        expires_at=receipt.expires_at,
    )


class SqlQwenFallbackEligibilityStore:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        commitment_root: bytes,
        key_id: str,
        clock: Clock,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("qwen fallback eligibility commitment root must be 32 bytes")
        if type(key_id) is not str or not key_id:
            raise ValueError("qwen fallback eligibility key id required")
        self._uow_factory = uow_factory
        self._root = commitment_root
        self._key_id = key_id
        self._clock = clock

    async def put_current_signed(self, eligibility: QwenFallbackEligibility) -> None:
        if type(eligibility) is not QwenFallbackEligibility:
            raise TypeError("eligibility must be an exact QwenFallbackEligibility")
        body = _eligibility_receipt_body(eligibility)
        commitment = commit_private(
            self._root,
            self._key_id,
            "qwen.fallback-eligibility.v1",
            canonical_mapping_bytes(body),
        )
        try:
            receipt = parse_contract_json(
                QwenFallbackEligibilityReceiptV1,
                canonical_mapping_bytes(
                    body
                    | {
                        "eligibility_commitment": commitment.model_dump(mode="json"),
                    }
                ),
                max_bytes=_ELIGIBILITY_MAX_BYTES,
                require_canonical=False,
            )
        except (ContractParseError, UnicodeError, ValueError):
            raise PermissionError("qwen_fallback_eligibility_not_current") from None
        now = _aware_utc(self._clock.now(), label="eligibility clock")
        async with self._uow_factory() as uow:
            await uow.run_sync(
                lambda tx: self._put_receipt(
                    tx,
                    key=_runtime_key("provider.qwen.fallback-eligibility", eligibility.request_id),
                    value=canonical_bytes(receipt).decode("utf-8"),
                    now=now,
                )
            )
            await uow.commit()

    async def require_current_signed(self, request_id: UUID) -> QwenFallbackEligibility:
        key = _runtime_key("provider.qwen.fallback-eligibility", request_id)
        now = _aware_utc(self._clock.now(), label="eligibility clock")
        async with self._uow_factory() as uow:
            raw = await uow.run_sync(lambda tx: self._select_text(tx, key))
            await uow.rollback()
        if raw is None:
            raise PermissionError("qwen_fallback_eligibility_not_current")
        try:
            receipt = parse_contract_json(
                QwenFallbackEligibilityReceiptV1,
                raw.encode("utf-8", errors="strict"),
                max_bytes=_ELIGIBILITY_MAX_BYTES,
                require_canonical=True,
            )
        except (ContractParseError, UnicodeError, ValueError):
            raise PermissionError("qwen_fallback_eligibility_not_current") from None
        body = receipt.model_dump(mode="json", exclude={"eligibility_commitment"})
        try:
            _verify_mapping_commitment(
                root=self._root,
                expected=receipt.eligibility_commitment,
                purpose="qwen.fallback-eligibility.v1",
                body=body,
            )
        except PermissionError:
            raise PermissionError("qwen_fallback_eligibility_not_current") from None
        if receipt.request_id != request_id or now >= receipt.expires_at.astimezone(UTC):
            raise PermissionError("qwen_fallback_eligibility_not_current")
        return _eligibility_from_receipt(receipt)

    @staticmethod
    def _put_receipt(
        transaction: UnitOfWorkProtocol,
        *,
        key: str,
        value: str,
        now: datetime,
    ) -> None:
        result = transaction.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,"
            "version=runtime_settings.version+1,updated_at=excluded.updated_at",
            (key, value, utc_storage(now)),
        )
        if result.rowcount != 1:
            raise PermissionError("qwen_fallback_eligibility_not_current")

    @staticmethod
    def _select_text(transaction: UnitOfWorkProtocol, key: str) -> str | None:
        row = transaction.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (key,),
        ).fetchone()
        if row is None:
            return None
        if type(row[0]) is not str:
            raise PermissionError("qwen_fallback_eligibility_not_current")
        return row[0]


class SqlQwenFallbackGateStateStore:
    def __init__(
        self,
        uow_factory: AsyncUnitOfWorkFactory,
        *,
        commitment_root: bytes,
        key_id: str,
        clock: Clock,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("qwen fallback gate state commitment root must be 32 bytes")
        if type(key_id) is not str or not key_id:
            raise ValueError("qwen fallback gate state key id required")
        self._root = commitment_root
        self._key_id = key_id
        self._clock = clock
        self._uow_factory = uow_factory

    async def put_current_signed(self, request_id: UUID, state: QwenFallbackGateState) -> None:
        del request_id, state
        raise PermissionError("qwen_fallback_gate_state_not_derived")

    async def require_current_signed(self, request_id: UUID) -> QwenFallbackGateState:
        del request_id
        raise PermissionError("qwen_fallback_gate_state_not_current")


class QwenFallbackEvaluationGate:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def require(
        self,
        *,
        draft: ReasoningRequestDraft,
        primary_template: AttemptTemplate,
        fallback_template: AttemptTemplate,
        eligibility: QwenFallbackEligibility,
        state: QwenFallbackGateState,
    ) -> QwenFallbackDecision:
        if type(draft) is not ReasoningRequestDraft:
            raise TypeError("draft must be an exact ReasoningRequestDraft")
        if (
            type(primary_template) is not AttemptTemplate
            or type(fallback_template) is not AttemptTemplate
        ):
            raise TypeError("fallback templates must be exact AttemptTemplate")
        if type(eligibility) is not QwenFallbackEligibility:
            raise TypeError("eligibility must be an exact QwenFallbackEligibility")
        if type(state) is not QwenFallbackGateState:
            raise TypeError("gate_state must be an exact QwenFallbackGateState")
        now = _aware_utc(self._clock.now(), label="gate clock")
        if not self._eligible(draft, primary_template, fallback_template, eligibility, state, now):
            raise PermissionError("qwen_fallback_ineligible")
        return QwenFallbackDecision(
            provider="qwen",
            model=_QWEN_RUNTIME_MODEL,
            resolved_model_snapshot=_QWEN_SNAPSHOT,
            max_attempts=1,
            allow_shadow_calls=False,
        )

    def _eligible(
        self,
        draft: ReasoningRequestDraft,
        primary_template: AttemptTemplate,
        fallback_template: AttemptTemplate,
        eligibility: QwenFallbackEligibility,
        state: QwenFallbackGateState,
        now: datetime,
    ) -> bool:
        if (
            draft.request_id != primary_template.request_id
            or draft.request_id != fallback_template.request_id
            or draft.allowed_tools
            or draft.store is not False
            or primary_template.provider != "openai"
            or primary_template.purpose != "cloud_reasoning"
            or primary_template.category != "llm"
            or fallback_template.provider != "qwen"
            or fallback_template.model != _QWEN_RUNTIME_MODEL
            or fallback_template.purpose != "cloud_reasoning"
            or fallback_template.category != "llm"
            or fallback_template.maximum_sensitivity not in _ALLOWED_SENSITIVITY
        ):
            return False
        shared_fields = (
            "request_id",
            "household_id",
            "subject_id",
            "session_id",
            "turn_id",
            "max_input_bytes",
            "max_input_units",
            "privacy_receipt_id",
            "consent_receipt_ids",
            "maximum_sensitivity",
            "month_key",
            "category",
            "usage_ceiling",
        )
        if any(
            getattr(primary_template, field) != getattr(fallback_template, field)
            for field in shared_fields
        ):
            return False
        if (
            primary_template.sanitized_input_commitment is None
            or fallback_template.sanitized_input_commitment is None
            or not _commitment_equal(
                primary_template.sanitized_input_commitment,
                fallback_template.sanitized_input_commitment,
            )
            or _commitment_equal(
                primary_template.request_commitment,
                fallback_template.request_commitment,
            )
        ):
            return False
        if (
            eligibility.request_id != primary_template.request_id
            or eligibility.household_id != primary_template.household_id
            or eligibility.subject_id != primary_template.subject_id
            or eligibility.subject_profile not in _ALLOWED_SUBJECT_PROFILES
            or eligibility.intent_kind not in _ALLOWED_INTENTS
            or eligibility.maximum_sensitivity not in _ALLOWED_SENSITIVITY
            or eligibility.contains_raw_household_history
            or eligibility.contains_memory
            or eligibility.contains_identity_or_biometrics
            or eligibility.contains_live_mirrored_conversation
            or eligibility.allowed_tool_names
            or eligibility.policy_version != _QWEN_POLICY_VERSION
            or state.policy_version != _QWEN_POLICY_VERSION
        ):
            return False
        current_gates = (
            state.enabled,
            not state.live_shadow_enabled,
            state.owner_passkey_verified,
            state.owner_activation_current,
            state.evaluation_report_current,
            state.evaluation_accepted,
            state.endpoint_authority_current,
            state.workspace_probe_current,
            state.pricing_current,
            state.fx_current,
            state.terms_current,
            state.health_current,
        )
        return (
            all(current_gates)
            and state.evaluation_case_count == 240
            and state.runtime_model == _QWEN_RUNTIME_MODEL
            and state.resolved_model_snapshot == _QWEN_SNAPSHOT
            and now < eligibility.expires_at.astimezone(UTC)
            and now < state.expires_at.astimezone(UTC)
        )


class QwenActivationGate:
    def __init__(
        self,
        *,
        eligibility_store: QwenFallbackEligibilityStore,
        state_store: QwenFallbackGateStateStore,
        clock: Clock,
    ) -> None:
        self._eligibility_store = eligibility_store
        self._state_store = state_store
        self._gate = QwenFallbackEvaluationGate(clock)

    async def require(
        self,
        *,
        draft: ReasoningRequestDraft,
        primary_template: AttemptTemplate,
        fallback_template: AttemptTemplate,
    ) -> QwenFallbackDecision:
        if type(draft) is not ReasoningRequestDraft:
            raise TypeError("draft must be an exact ReasoningRequestDraft")
        if type(self._state_store) is not DerivedQwenFallbackGateStateStore:
            raise PermissionError("qwen_fallback_gate_state_not_current")
        eligibility = await self._eligibility_store.require_current_signed(draft.request_id)
        state = await self._state_store.require_current_signed(draft.request_id)
        return self._gate.require(
            draft=draft,
            primary_template=primary_template,
            fallback_template=fallback_template,
            eligibility=eligibility,
            state=state,
        )
