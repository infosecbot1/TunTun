from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Final, Literal, Protocol
from uuid import UUID

from tuntun_contracts.base import Sensitivity
from tuntun_core.services.providers.attempts import AttemptTemplate

from .fallback import ReasoningRequestDraft

_QWEN_POLICY_VERSION = "phase1-qwen-fallback-v1"
_QWEN_RUNTIME_MODEL: Final[Literal["qwen3.7-plus"]] = "qwen3.7-plus"
_QWEN_SNAPSHOT: Final[Literal["qwen3.7-plus-2026-05-26"]] = "qwen3.7-plus-2026-05-26"
_ALLOWED_SUBJECT_PROFILES = frozenset({"owner", "adult"})
_ALLOWED_INTENTS = frozenset({"informational", "read_only"})
_ALLOWED_SENSITIVITY = frozenset({Sensitivity.PUBLIC, Sensitivity.HOUSEHOLD})


class Clock(Protocol):
    def now(self) -> datetime: ...


def _aware_utc(value: datetime, *, label: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError(f"{label} must be an aware datetime")
    return value.astimezone(UTC)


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


@dataclass(frozen=True, slots=True)
class QwenFallbackDecision:
    provider: Literal["qwen"]
    model: Literal["qwen3.7-plus"]
    resolved_model_snapshot: Literal["qwen3.7-plus-2026-05-26"]
    max_attempts: Literal[1]
    allow_shadow_calls: Literal[False]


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
            "request_commitment",
            "max_input_bytes",
            "max_input_units",
            "input_bytes",
            "input_units",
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
