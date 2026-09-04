from __future__ import annotations

import hashlib
import inspect
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, Protocol, cast
from uuid import UUID, uuid5

from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    TimerCreateActionDraft,
    TimerTargetActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import (
    Commitment,
    ContractModel,
    canonical_bytes,
    canonical_mapping_bytes,
)
from tuntun_contracts.identity import IdentityDecision, IdentityStatus
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthContext,
    AuthGrant,
    PolicyDecision,
    PolicyEffect,
)
from tuntun_contracts.ports import TurnInput
from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch
from tuntun_core.services.actions.parameter_binding import (
    timer_create_parameters,
    timer_target_parameters,
)
from tuntun_core.services.personalized_turn_context import (
    ActiveSessionContext,
    IdentityContextPort,
    SessionContextLeasePort,
)
from tuntun_core.workflows.conversation import TurnRequestContext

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
_STABLE_ID_NAMESPACE = UUID("3da3e3b6-20cf-4d48-9830-431bc92d6f71")
_LOCAL_SOURCE_ORIGIN: Literal["local"] = "local"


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


class _LocalProvenancePort(Protocol):
    async def attach(self, draft: object, context: ProposalContext) -> None: ...


class _SourceReceiptPort(Protocol):
    async def ensure_in_uow(
        self,
        uow: object,
        context: ProposalContext,
        *,
        origin: Literal["local"],
        receipt_id: UUID,
    ) -> UUID: ...


class _ActionProposalProvenancePort(Protocol):
    def attach_local(
        self,
        draft: object,
        context: ProposalContext,
        *,
        source_receipt_id: UUID,
        origin: Literal["local"],
    ) -> object: ...


class _ConsentChallengeProviderPort(Protocol):
    async def active_for_turn(self, turn: TurnInput) -> ConsentChallenge | None: ...


@dataclass(frozen=True, slots=True)
class _TimerCreateParameterSource:
    duration_seconds: int
    label: str | None


@dataclass(frozen=True, slots=True)
class OfflineTurnActionContext:
    proposal_context: ProposalContext
    clock: _ClockPort

    def auth_for_binding(self, binding: ActionBinding) -> AuthContext:
        if type(binding) is not ActionBinding:
            raise PermissionError("action_binding_scope_mismatch")
        context = self.proposal_context
        if (
            binding.household_id != context.household_id
            or binding.turn_id != context.turn_id
            or binding.session_id != context.session_id
            or binding.subject_id != context.actor_subject_id
            or context.subject_id != context.actor_subject_id
            or context.actor_subject_id is None
        ):
            raise PermissionError("action_binding_scope_mismatch")
        return AuthContext(
            grant_id=None,
            subject_id=context.actor_subject_id,
            binding=binding,
            assurance=AssuranceLevel.IDENTIFIED,
            assurance_source="identity",
            consumed_at=self.clock.now(),
        )


class OfflineTurnRequestContextFactory:
    def __init__(
        self,
        *,
        sessions: SessionContextLeasePort,
        identity: IdentityContextPort,
        clock: _ClockPort,
        consent_challenges: _ConsentChallengeProviderPort | None = None,
    ) -> None:
        self._sessions = sessions
        self._identity = identity
        self._clock = clock
        self._consent_challenges = consent_challenges

    async def build_for_turn(self, turn: TurnInput) -> TurnRequestContext:
        if type(turn) is not TurnInput:
            raise TypeError("turn must be an exact TurnInput")
        async with self._sessions.active_context_lease(turn.turn_id) as session:
            if (
                type(session) is not ActiveSessionContext
                or session.household_id != turn.household_id
            ):
                raise PermissionError("offline_action_context_scope_mismatch")
            now = self._clock.now()
            decision = await self._identity.require_current_for_turn(turn.turn_id)
            subject_id = _safe_current_subject_id(decision, now)
            challenge = await self._active_consent_challenge(turn)
            return TurnRequestContext(
                action_context=OfflineTurnActionContext(
                    ProposalContext(
                        household_id=session.household_id,
                        subject_id=subject_id,
                        actor_subject_id=subject_id,
                        session_id=session.id,
                        turn_id=turn.turn_id,
                    ),
                    self._clock,
                ),
                consent_challenge=challenge,
            )

    async def _active_consent_challenge(self, turn: TurnInput) -> ConsentChallenge | None:
        if self._consent_challenges is None:
            return None
        challenge = await self._consent_challenges.active_for_turn(turn)
        if challenge is not None and type(challenge) is not ConsentChallenge:
            raise TypeError("offline_consent_challenge_invalid")
        return challenge


class OfflineLocalActionProvenance:
    def __init__(
        self,
        *,
        uow_factory: Callable[[], AbstractAsyncContextManager[object]],
        source_receipts: _SourceReceiptPort,
        provenance: _ActionProposalProvenancePort,
    ) -> None:
        self._uow_factory = uow_factory
        self._source_receipts = source_receipts
        self._provenance = provenance

    async def attach(self, draft: object, context: ProposalContext) -> None:
        if type(context) is not ProposalContext:
            raise TypeError("offline_local_provenance_context_required")
        receipt_id = _stable_source_receipt_id(draft, context)
        async with self._uow_factory() as uow:
            resolved_receipt_id = await self._source_receipts.ensure_in_uow(
                uow,
                context,
                origin=_LOCAL_SOURCE_ORIGIN,
                receipt_id=receipt_id,
            )
            if resolved_receipt_id != receipt_id:
                raise PermissionError("local_action_source_receipt_invalid")
            commit = getattr(uow, "commit", None)
            if not callable(commit):
                raise TypeError("offline_local_provenance_uow_invalid")
            await commit()
        self._provenance.attach_local(
            draft,
            context,
            source_receipt_id=receipt_id,
            origin=_LOCAL_SOURCE_ORIGIN,
        )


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
        proposal_context = _require_proposal_context(context)
        if match.intent == "timer_create":
            if match.timer is None:
                raise PermissionError("offline_timer_payload_required")
            label = match.timer.label or "timer"
            request = _TimerCreateParameterSource(match.timer.duration_seconds, label)
            timer_id = _stable_uuid(
                "offline.timer.create.resource",
                proposal_context,
                {
                    "duration_seconds": match.timer.duration_seconds,
                    "label": label,
                },
            )
            idempotency_key = _stable_uuid(
                "offline.timer.create.idempotency",
                proposal_context,
                {
                    "duration_seconds": match.timer.duration_seconds,
                    "label": label,
                    "resource_id": str(timer_id),
                },
            )
            return TimerCreateActionDraft(
                proposal_id=_stable_uuid(
                    "offline.timer.create.proposal",
                    proposal_context,
                    {
                        "duration_seconds": match.timer.duration_seconds,
                        "idempotency_key": str(idempotency_key),
                        "label": label,
                        "resource_id": str(timer_id),
                    },
                ),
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
            idempotency_key = _stable_uuid(
                "offline.timer.cancel.idempotency",
                proposal_context,
                {"resource_id": str(timer_id)},
            )
            return TimerTargetActionDraft(
                proposal_id=_stable_uuid(
                    "offline.timer.cancel.proposal",
                    proposal_context,
                    {
                        "idempotency_key": str(idempotency_key),
                        "resource_id": str(timer_id),
                    },
                ),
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
        local_provenance: _LocalProvenancePort,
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
        self._local_provenance = local_provenance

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
        await self._local_provenance.attach(draft, proposal_context)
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
    proposal_context = _require_proposal_context(context)
    auth_for_binding = getattr(context, "auth_for_binding", None)
    if not callable(auth_for_binding):
        raise TypeError("offline_action_context_required")
    return proposal_context, cast(Callable[[ActionBinding], AuthContext], auth_for_binding)


def _require_proposal_context(context: object) -> ProposalContext:
    proposal_context = getattr(context, "proposal_context", None)
    if type(proposal_context) is not ProposalContext:
        raise TypeError("offline_action_context_required")
    return proposal_context


def _safe_current_subject_id(decision: object, observed_at: datetime) -> UUID | None:
    if type(decision) is not IdentityDecision:
        return None
    if decision.status is not IdentityStatus.VERIFIED:
        return None
    if decision.expires_at <= observed_at:
        return None
    if type(decision.subject_id) is not UUID:
        return None
    return decision.subject_id


def _proposal_scope(context: ProposalContext) -> dict[str, object]:
    return {
        "actor_subject_id": None
        if context.actor_subject_id is None
        else str(context.actor_subject_id),
        "household_id": str(context.household_id),
        "session_id": str(context.session_id),
        "subject_id": None if context.subject_id is None else str(context.subject_id),
        "turn_id": str(context.turn_id),
    }


def _stable_uuid(
    kind: str,
    context: ProposalContext,
    payload: dict[str, object],
) -> UUID:
    body = canonical_mapping_bytes(
        {
            "kind": kind,
            "payload": payload,
            "scope": _proposal_scope(context),
        }
    )
    return uuid5(_STABLE_ID_NAMESPACE, hashlib.sha256(body).hexdigest())


def _stable_source_receipt_id(draft: object, context: ProposalContext) -> UUID:
    if not isinstance(draft, ContractModel):
        raise TypeError("typed action proposal draft required")
    return _stable_uuid(
        "offline.local.source.receipt",
        context,
        {
            "draft_sha256": hashlib.sha256(canonical_bytes(draft)).hexdigest(),
            "origin": _LOCAL_SOURCE_ORIGIN,
        },
    )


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
    "OfflineLocalActionProvenance",
    "OfflineTimerDraftMapper",
    "OfflineTurnActionContext",
    "OfflineTurnRequestContextFactory",
)
