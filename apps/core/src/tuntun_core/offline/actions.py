from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol, cast
from uuid import UUID, uuid4

from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    TimerCreateActionDraft,
    TimerTargetActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthContext,
    AuthGrant,
    PolicyDecision,
    PolicyEffect,
)
from tuntun_core.domain.offline import OfflineMatch
from tuntun_core.services.actions.parameter_binding import (
    timer_create_parameters,
    timer_target_parameters,
)

OFFLINE_READ_ONLY_INTENTS = frozenset(
    {"timer_status", "time_now", "system_status", "reachy_status", "repeat_status"}
)
OFFLINE_PREEMPTIVE_INTENTS = frozenset({"stop", "privacy_on", "mute_on"})
OFFLINE_MUTATING_INTENTS = frozenset({"timer_create", "timer_cancel"})
OFFLINE_CONSENT_INTENTS = frozenset(
    {
        "cloud_stt_consent_yes",
        "cloud_stt_consent_no",
        "cloud_reasoning_consent_yes",
        "cloud_reasoning_consent_no",
        "cloud_tts_consent_yes",
        "cloud_tts_consent_no",
    }
)
_REGISTERED_INTENTS = (
    OFFLINE_READ_ONLY_INTENTS
    | OFFLINE_PREEMPTIVE_INTENTS
    | OFFLINE_MUTATING_INTENTS
    | OFFLINE_CONSENT_INTENTS
    | {"no_match"}
)


class OfflineActionContext(Protocol):
    proposal_context: ProposalContext

    def auth_for_binding(self, binding: ActionBinding) -> AuthContext: ...


class _ProposalServicePort(Protocol):
    async def stage(self, draft: object, context: ProposalContext) -> object: ...


class _PolicyRequestFactoryPort(Protocol):
    def build(self, proposal: ValidatedActionProposal, auth: AuthContext) -> object: ...


class _PolicyEnginePort(Protocol):
    async def decide(self, request: object) -> PolicyDecision: ...


class _ConfirmationPort(Protocol):
    async def confirm_exact(self, binding: ActionBinding, display_text: str) -> AuthGrant: ...


class _ExecutorPort(Protocol):
    async def execute(self, proposal_id: UUID, grant_id: UUID) -> ActionReceipt: ...


class _OfflineQueryServicePort(Protocol):
    async def answer(self, match: OfflineMatch, context: object) -> object: ...


class _PreemptivePrivacyServicePort(Protocol):
    async def execute(self, match: OfflineMatch, context: object) -> object: ...


class _ConsentChallengeServicePort(Protocol):
    async def resolve_exact_live_challenge(
        self,
        match: OfflineMatch,
        context: object,
    ) -> object: ...


class _DraftMapperPort(Protocol):
    def map(self, match: OfflineMatch, context: object) -> object | Awaitable[object]: ...

    def display(self, proposal: ValidatedActionProposal | object) -> str: ...


class _PrivateCommitmentPort(Protocol):
    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...


class _ClockPort(Protocol):
    def now(self) -> datetime: ...


class _TimerTargetPort(Protocol):
    async def require_active_timer_id(self, context: object) -> UUID: ...


@dataclass(frozen=True, slots=True)
class _TimerCreateParameterSource:
    duration_seconds: int
    label: str | None


class OfflineTimerDraftMapper:
    def __init__(
        self,
        *,
        commitments: _PrivateCommitmentPort,
        clock: _ClockPort,
        timer_targets: _TimerTargetPort | None = None,
        proposal_ttl: timedelta = timedelta(minutes=5),
    ) -> None:
        if proposal_ttl <= timedelta(0) or proposal_ttl > timedelta(minutes=10):
            raise ValueError("offline_action_proposal_ttl_invalid")
        self._commitments = commitments
        self._clock = clock
        self._timer_targets = timer_targets
        self._proposal_ttl = proposal_ttl

    async def map(
        self,
        match: OfflineMatch,
        context: object,
    ) -> TimerCreateActionDraft | TimerTargetActionDraft:
        _require_match(match)
        if match.intent == "timer_create":
            if match.timer is None:
                raise PermissionError("offline_timer_payload_required")
            label = match.timer.label or "timer"
            timer_id = uuid4()
            idempotency_key = uuid4()
            request = _TimerCreateParameterSource(match.timer.duration_seconds, label)
            return TimerCreateActionDraft(
                proposal_id=uuid4(),
                schema_version="1.0",
                action_name="timer.create",
                resource_type="timer",
                resource_id=timer_id,
                parameters_commitment=self._commitments.commit_private(
                    "action.parameters",
                    canonical_mapping_bytes(timer_create_parameters(request)),
                ),
                uncertainty_micros=0,
                expires_at=self._clock.now() + self._proposal_ttl,
                idempotency_key=idempotency_key,
                duration_seconds=match.timer.duration_seconds,
                label=label,
            )
        if match.intent == "timer_cancel":
            if self._timer_targets is None:
                raise RuntimeError("offline_timer_target_required")
            timer_id = await self._timer_targets.require_active_timer_id(context)
            if type(timer_id) is not UUID:
                raise TypeError("offline_timer_target_invalid")
            idempotency_key = uuid4()
            return TimerTargetActionDraft(
                proposal_id=uuid4(),
                schema_version="1.0",
                action_name="timer.cancel",
                resource_type="timer",
                resource_id=timer_id,
                parameters_commitment=self._commitments.commit_private(
                    "action.parameters",
                    canonical_mapping_bytes(timer_target_parameters(timer_id, idempotency_key)),
                ),
                uncertainty_micros=0,
                expires_at=self._clock.now() + self._proposal_ttl,
                idempotency_key=idempotency_key,
                timer_id=timer_id,
            )
        raise PermissionError("unregistered_offline_intent")

    def display(self, proposal: ValidatedActionProposal | object) -> str:
        draft = proposal.draft if type(proposal) is ValidatedActionProposal else proposal
        if type(draft) is TimerCreateActionDraft:
            return (
                f"Create a timer for {_duration_display(draft.duration_seconds)} "
                f"labeled {draft.label}."
            )
        if type(draft) is TimerTargetActionDraft and draft.action_name == "timer.cancel":
            return "Cancel the active timer."
        raise PermissionError("unregistered_offline_intent")


class OfflineActionRouter:
    def __init__(
        self,
        *,
        proposals: _ProposalServicePort,
        draft_mapper: _DraftMapperPort,
        executor: _ExecutorPort,
        policy: _PolicyEnginePort,
        policy_requests: _PolicyRequestFactoryPort,
        confirmation: _ConfirmationPort,
        queries: _OfflineQueryServicePort,
        preemptive: _PreemptivePrivacyServicePort,
        consents: _ConsentChallengeServicePort,
    ) -> None:
        self._proposals = proposals
        self._draft_mapper = draft_mapper
        self._executor = executor
        self._policy = policy
        self._policy_requests = policy_requests
        self._confirmation = confirmation
        self._queries = queries
        self._preemptive = preemptive
        self._consents = consents

    async def execute(self, match: object, context: object) -> object:
        intent = _require_registered_intent(match)
        if intent == "no_match":
            raise PermissionError("offline_no_match_not_executable")
        checked = _require_match(match)
        if intent in OFFLINE_READ_ONLY_INTENTS:
            return await self._queries.answer(checked, context)
        if intent in OFFLINE_PREEMPTIVE_INTENTS:
            return await self._preemptive.execute(checked, context)
        if intent in OFFLINE_CONSENT_INTENTS:
            return await self._consents.resolve_exact_live_challenge(checked, context)
        if intent not in OFFLINE_MUTATING_INTENTS:
            raise PermissionError("unregistered_offline_intent")
        proposal_context, auth_for_binding = _require_action_context(context)
        mapped = self._draft_mapper.map(checked, context)
        draft = await mapped if inspect.isawaitable(mapped) else mapped
        staged = await self._proposals.stage(draft, proposal_context)
        validated = _require_validated(staged)
        auth = auth_for_binding(validated.binding)
        request = self._policy_requests.build(validated, auth)
        decision = await self._policy.decide(request)
        _require_confirmation_decision(decision)
        grant = await self._confirmation.confirm_exact(
            validated.binding,
            self._draft_mapper.display(validated),
        )
        if type(grant) is not AuthGrant:
            raise TypeError("offline_confirmation_grant_invalid")
        return await self._executor.execute(validated.draft.proposal_id, grant.grant_id)


def _require_registered_intent(match: object) -> str:
    intent = getattr(match, "intent", None)
    if type(intent) is not str or intent not in _REGISTERED_INTENTS:
        raise PermissionError("unregistered_offline_intent")
    return intent


def _require_match(match: object) -> OfflineMatch:
    if type(match) is not OfflineMatch:
        raise TypeError("offline_match_required")
    return match


def _require_action_context(
    context: object,
) -> tuple[ProposalContext, Callable[[ActionBinding], AuthContext]]:
    proposal_context = getattr(context, "proposal_context", None)
    auth_for_binding = getattr(context, "auth_for_binding", None)
    if type(proposal_context) is not ProposalContext or not callable(auth_for_binding):
        raise TypeError("offline_action_context_required")
    return proposal_context, cast(Callable[[ActionBinding], AuthContext], auth_for_binding)


def _require_validated(staged: object) -> ValidatedActionProposal:
    validated = getattr(staged, "validated", None)
    if type(validated) is not ValidatedActionProposal:
        raise TypeError("offline_action_proposal_invalid")
    return validated


def _require_confirmation_decision(decision: object) -> None:
    if type(decision) is not PolicyDecision:
        raise TypeError("offline_action_policy_decision_invalid")
    if (
        decision.effect is not PolicyEffect.STEP_UP
        or decision.required_assurance is not AssuranceLevel.CONFIRMED
    ):
        raise PermissionError("offline_confirmation_policy_mismatch")


def _duration_display(seconds: int) -> str:
    if seconds % 3600 == 0:
        count = seconds // 3600
        unit = "hour" if count == 1 else "hours"
    elif seconds % 60 == 0:
        count = seconds // 60
        unit = "minute" if count == 1 else "minutes"
    else:
        count = seconds
        unit = "second" if count == 1 else "seconds"
    return f"{count} {unit}"


__all__ = (
    "OFFLINE_CONSENT_INTENTS",
    "OFFLINE_MUTATING_INTENTS",
    "OFFLINE_PREEMPTIVE_INTENTS",
    "OFFLINE_READ_ONLY_INTENTS",
    "OfflineActionContext",
    "OfflineActionRouter",
    "OfflineTimerDraftMapper",
)
