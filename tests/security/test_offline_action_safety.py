from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    TimerCreateActionDraft,
    TimerTargetActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthContext,
    AuthenticationChallenge,
    AuthenticationRequest,
    AuthenticationResponse,
    AuthGrant,
    PolicyDecision,
    PolicyEffect,
)
from tuntun_contracts.ports import TurnInput
from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch, TimerArguments
from tuntun_core.offline.actions import (
    OFFLINE_MUTATING_INTENTS,
    OFFLINE_PREEMPTIVE_INTENTS,
    OFFLINE_READ_ONLY_INTENTS,
    OfflineActionRouter,
    OfflineLocalActionProvenance,
    OfflineTimerDraftMapper,
    SqlLiveConsentChallengeSource,
)
from tuntun_core.offline.confirmation import OfflineConfirmationAdapter
from tuntun_core.offline.grammar import parse_offline
from tuntun_core.services.actions.proposals import StagedActionProposal
from tuntun_core.services.personalized_turn_context import ActiveSessionContext
from tuntun_core.services.storage_time import utc_storage

pytestmark = pytest.mark.asyncio

NOW = datetime(2026, 9, 4, 12, 0, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return NOW


class _Commitments:
    def __init__(self) -> None:
        self.calls: list[tuple[str, bytes]] = []

    def commit_private(self, purpose: str, payload: bytes) -> Commitment:
        self.calls.append((purpose, payload))
        return Commitment(
            algorithm="HMAC-SHA-256",
            key_id="offline-action-test-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        )


class _TimerTargets:
    def __init__(self, timer_id: UUID) -> None:
        self.timer_id = timer_id
        self.contexts: list[object] = []

    async def require_active_timer_id(self, context: object) -> UUID:
        self.contexts.append(context)
        return self.timer_id


@dataclass(slots=True)
class _ActionContext:
    proposal_context: ProposalContext
    auth_calls: list[ActionBinding]
    action_proposal_expires_at: datetime = NOW + timedelta(minutes=5)
    consent_challenge: object | None = None

    def auth_for_binding(self, binding: ActionBinding) -> AuthContext:
        self.auth_calls.append(binding)
        return AuthContext(
            grant_id=None,
            subject_id=binding.subject_id,
            binding=binding,
            assurance=AssuranceLevel.IDENTIFIED,
            assurance_source="identity",
            consumed_at=NOW,
        )


class _Proposals:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ProposalContext]] = []

    async def stage(self, draft: object, context: ProposalContext) -> StagedActionProposal:
        self.calls.append((draft, context))
        assert isinstance(draft, TimerCreateActionDraft | TimerTargetActionDraft)
        binding = ActionBinding(
            household_id=context.household_id,
            proposal_id=draft.proposal_id,
            turn_id=context.turn_id,
            idempotency_key=draft.idempotency_key,
            action_name=draft.action_name,
            resource_type=draft.resource_type,
            resource_id=draft.resource_id,
            parameter_commitment=draft.parameters_commitment,
            policy_version="phase1-v1",
            session_id=context.session_id,
            subject_id=context.actor_subject_id,
        )
        validated = ValidatedActionProposal(
            draft=draft,
            binding=binding,
            resource_scope=f"timer:{draft.resource_id}",
            required_assurance="confirmed",
        )
        return StagedActionProposal(
            validated=validated,
            origin="local",
            provenance_receipt_id=uuid4(),
            subject_authority_generation=1,
            status="pending",
            execution_receipt_id=None,
            created_at=NOW,
            expires_at=draft.expires_at,
        )


class _LocalProvenance:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ProposalContext]] = []

    async def attach(self, draft: object, context: ProposalContext) -> None:
        self.calls.append((draft, context))


class _Uow:
    def __init__(self) -> None:
        self.committed = 0

    async def commit(self) -> None:
        self.committed += 1


class _UowContext:
    def __init__(self, uow: _Uow) -> None:
        self.uow = uow

    async def __aenter__(self) -> _Uow:
        return self.uow

    async def __aexit__(
        self,
        exc_type: object,
        exc: object,
        traceback: object,
    ) -> bool:
        del exc_type, exc, traceback
        return False


class _UowFactory:
    def __init__(self) -> None:
        self.uows: list[_Uow] = []

    def __call__(self) -> _UowContext:
        uow = _Uow()
        self.uows.append(uow)
        return _UowContext(uow)


class _LocalSources:
    def __init__(self) -> None:
        self.calls: list[tuple[_Uow, ProposalContext, str, UUID]] = []

    async def ensure_in_uow(
        self,
        uow: _Uow,
        context: ProposalContext,
        *,
        origin: str,
        receipt_id: UUID,
    ) -> UUID:
        self.calls.append((uow, context, origin, receipt_id))
        return receipt_id


class _ProposalProvenance:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ProposalContext, UUID, str]] = []

    def attach_local(
        self,
        draft: object,
        context: ProposalContext,
        *,
        source_receipt_id: UUID,
        origin: str,
    ) -> object:
        self.calls.append((draft, context, source_receipt_id, origin))
        return object()


class _SqlRows:
    def __init__(self, rows: tuple[object, ...]) -> None:
        self._rows = rows

    def fetchall(self) -> tuple[object, ...]:
        return self._rows


class _SqlTransaction:
    def __init__(self, rows: tuple[object, ...]) -> None:
        self._rows = rows
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def exec_driver_sql(self, statement: str, parameters: tuple[object, ...]) -> _SqlRows:
        self.calls.append((statement, parameters))
        return _SqlRows(self._rows)


class _ReadOnlySqlUow:
    def __init__(self, rows: tuple[object, ...]) -> None:
        self.transaction = _SqlTransaction(rows)
        self.rollbacks = 0

    async def run_sync(self, callback):
        return callback(self.transaction)

    async def rollback(self) -> None:
        self.rollbacks += 1


class _ReadOnlySqlUowContext:
    def __init__(self, uow: _ReadOnlySqlUow) -> None:
        self.uow = uow

    async def __aenter__(self) -> _ReadOnlySqlUow:
        return self.uow

    async def __aexit__(
        self,
        exc_type: object,
        exc: object,
        traceback: object,
    ) -> bool:
        del exc_type, exc, traceback
        return False


class _ReadOnlySqlUowFactory:
    def __init__(self, rows: tuple[object, ...]) -> None:
        self.uow = _ReadOnlySqlUow(rows)

    def __call__(self) -> _ReadOnlySqlUowContext:
        return _ReadOnlySqlUowContext(self.uow)


class _ProvenanceRequiredProposals(_Proposals):
    def __init__(self, local_provenance: _LocalProvenance) -> None:
        super().__init__()
        self.local_provenance = local_provenance

    async def stage(self, draft: object, context: ProposalContext) -> StagedActionProposal:
        if self.local_provenance.calls != [(draft, context)]:
            raise PermissionError("action_proposal_provenance_mismatch")
        return await super().stage(draft, context)


class _PolicyRequests:
    def __init__(self) -> None:
        self.calls: list[tuple[ValidatedActionProposal, AuthContext]] = []

    def build(self, proposal: ValidatedActionProposal, auth: AuthContext) -> object:
        self.calls.append((proposal, auth))
        return SimpleNamespace(action=proposal.draft)


class _Policy:
    def __init__(self, decision: PolicyDecision | None = None) -> None:
        self.decision = decision or PolicyDecision(
            effect=PolicyEffect.STEP_UP,
            reason_code="insufficient_assurance",
            policy_version="phase1-v1",
            required_assurance=AssuranceLevel.CONFIRMED,
            expires_at=NOW + timedelta(seconds=60),
        )
        self.calls: list[object] = []

    async def decide(self, request: object) -> PolicyDecision:
        self.calls.append(request)
        return self.decision


class _Confirmation:
    def __init__(self) -> None:
        self.calls: list[tuple[ActionBinding, str]] = []
        self.grant_id = uuid4()

    async def confirm_exact(self, binding: ActionBinding, display_text: str) -> AuthGrant:
        self.calls.append((binding, display_text))
        assert binding.subject_id is not None
        return AuthGrant(
            grant_id=self.grant_id,
            subject_id=binding.subject_id,
            binding=binding,
            assurance=AssuranceLevel.CONFIRMED,
            assurance_source="explicit_confirmation",
            issued_at=NOW,
            expires_at=NOW + timedelta(seconds=60),
        )


class _Executor:
    def __init__(self) -> None:
        self.calls: list[tuple[UUID, UUID]] = []

    async def execute(self, proposal_id: UUID, grant_id: UUID) -> ActionReceipt:
        self.calls.append((proposal_id, grant_id))
        return ActionReceipt(
            receipt_id=uuid4(),
            proposal_id=proposal_id,
            household_id=uuid4(),
            action_name="timer.create",
            resource_scope="timer:test",
            resource_id=uuid4(),
            idempotency_key=uuid4(),
            outcome="executed",
            reason_code="ok",
            occurred_at=NOW,
        )


class _Queries:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def answer(self, match: OfflineMatch, context: object) -> object:
        del context
        self.calls.append(match.intent)
        return SimpleNamespace(kind="query", intent=match.intent)


class _Preemptive:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def execute(self, match: OfflineMatch, context: object) -> object:
        del context
        self.calls.append(match.intent)
        return SimpleNamespace(kind="preemptive", intent=match.intent)


class _Consents:
    def __init__(self) -> None:
        self.calls: list[tuple[str, UUID | None]] = []

    async def resolve_exact_live_challenge(self, match: OfflineMatch, context: object) -> object:
        del context
        self.calls.append((match.intent, match.challenge_id))
        return SimpleNamespace(kind="consent", intent=match.intent)


@dataclass(slots=True)
class _RouterCase:
    router: OfflineActionRouter
    context: _ActionContext
    proposals: _Proposals
    policy_requests: _PolicyRequests
    policy: _Policy
    confirmation: _Confirmation
    executor: _Executor
    queries: _Queries
    preemptive: _Preemptive
    consents: _Consents
    local_provenance: _LocalProvenance


def _proposal_context() -> ProposalContext:
    subject_id = uuid4()
    return ProposalContext(
        household_id=uuid4(),
        subject_id=subject_id,
        actor_subject_id=subject_id,
        session_id=uuid4(),
        turn_id=uuid4(),
    )


def _router_case(policy: _Policy | None = None) -> _RouterCase:
    proposals = _Proposals()
    policy_requests = _PolicyRequests()
    policy = policy or _Policy()
    confirmation = _Confirmation()
    executor = _Executor()
    queries = _Queries()
    preemptive = _Preemptive()
    consents = _Consents()
    local_provenance = _LocalProvenance()
    mapper = OfflineTimerDraftMapper(
        commitments=_Commitments(),
        clock=_Clock(),
        timer_targets=_TimerTargets(uuid4()),
    )
    context = _ActionContext(_proposal_context(), [])
    return _RouterCase(
        router=OfflineActionRouter(
            proposals=proposals,
            draft_mapper=mapper,
            executor=executor,
            policy=policy,
            policy_requests=policy_requests,
            confirmation=confirmation,
            queries=queries,
            preemptive=preemptive,
            consents=consents,
            local_provenance=local_provenance,
        ),
        context=context,
        proposals=proposals,
        policy_requests=policy_requests,
        policy=policy,
        confirmation=confirmation,
        executor=executor,
        queries=queries,
        preemptive=preemptive,
        consents=consents,
        local_provenance=local_provenance,
    )


async def test_timer_create_is_validated_confirmed_and_executed_once() -> None:
    case = _router_case()
    match = OfflineMatch(
        intent="timer_create",
        confidence_micros=1_000_000,
        timer=TimerArguments(duration_seconds=120, label="tea"),
    )

    receipt = await case.router.execute(match, case.context)

    assert isinstance(receipt, ActionReceipt)
    assert [type(call[0]).__name__ for call in case.proposals.calls] == ["TimerCreateActionDraft"]
    proposal = case.proposals.calls[0][0]
    assert isinstance(proposal, TimerCreateActionDraft)
    assert proposal.duration_seconds == 120
    assert proposal.label == "tea"
    assert case.context.auth_calls == [case.confirmation.calls[0][0]]
    assert case.policy_requests.calls[0][1].assurance is AssuranceLevel.IDENTIFIED
    assert case.confirmation.calls[0][1] == "Create a timer for 2 minutes labeled tea."
    assert case.executor.calls == [
        (proposal.proposal_id, case.confirmation.grant_id),
    ]
    assert case.queries.calls == []
    assert case.preemptive.calls == []


async def test_timer_cancel_is_the_only_other_confirmed_mutation() -> None:
    case = _router_case()

    await case.router.execute(
        OfflineMatch(intent="timer_cancel", confidence_micros=1_000_000),
        case.context,
    )

    draft = case.proposals.calls[0][0]
    assert isinstance(draft, TimerTargetActionDraft)
    assert draft.action_name == "timer.cancel"
    assert case.confirmation.calls == [
        (case.context.auth_calls[0], "Cancel the active timer."),
    ]
    assert case.executor.calls == [(draft.proposal_id, case.confirmation.grant_id)]


async def test_timer_draft_ids_converge_for_same_turn_and_diverge_for_distinct_turns() -> None:
    timer_id = uuid4()
    mapper = OfflineTimerDraftMapper(
        commitments=_Commitments(),
        clock=_Clock(),
        timer_targets=_TimerTargets(timer_id),
    )
    context = _ActionContext(_proposal_context(), [])
    other_context = _ActionContext(
        context.proposal_context.model_copy(update={"turn_id": uuid4()}),
        [],
    )
    create_match = OfflineMatch(
        intent="timer_create",
        confidence_micros=1_000_000,
        timer=TimerArguments(duration_seconds=120, label="tea"),
    )
    cancel_match = OfflineMatch(intent="timer_cancel", confidence_micros=1_000_000)

    first_create = await mapper.map(create_match, context)
    second_create = await mapper.map(create_match, context)
    other_create = await mapper.map(create_match, other_context)
    first_cancel = await mapper.map(cancel_match, context)
    second_cancel = await mapper.map(cancel_match, context)
    other_cancel = await mapper.map(cancel_match, other_context)

    assert isinstance(first_create, TimerCreateActionDraft)
    assert isinstance(second_create, TimerCreateActionDraft)
    assert isinstance(other_create, TimerCreateActionDraft)
    assert (
        first_create.proposal_id,
        first_create.resource_id,
        first_create.idempotency_key,
    ) == (
        second_create.proposal_id,
        second_create.resource_id,
        second_create.idempotency_key,
    )
    assert (
        first_create.proposal_id,
        first_create.resource_id,
        first_create.idempotency_key,
    ) != (
        other_create.proposal_id,
        other_create.resource_id,
        other_create.idempotency_key,
    )
    assert isinstance(first_cancel, TimerTargetActionDraft)
    assert isinstance(second_cancel, TimerTargetActionDraft)
    assert isinstance(other_cancel, TimerTargetActionDraft)
    assert (
        first_cancel.proposal_id,
        first_cancel.resource_id,
        first_cancel.idempotency_key,
    ) == (
        second_cancel.proposal_id,
        second_cancel.resource_id,
        second_cancel.idempotency_key,
    )
    assert first_cancel.resource_id == second_cancel.resource_id == other_cancel.resource_id
    assert first_cancel.resource_id == timer_id
    assert first_cancel.proposal_id != other_cancel.proposal_id
    assert first_cancel.idempotency_key != other_cancel.idempotency_key


async def test_timer_mutation_attaches_local_provenance_before_staging() -> None:
    local_provenance = _LocalProvenance()
    proposals = _ProvenanceRequiredProposals(local_provenance)
    policy_requests = _PolicyRequests()
    policy = _Policy()
    confirmation = _Confirmation()
    executor = _Executor()
    context = _ActionContext(_proposal_context(), [])
    mapper = OfflineTimerDraftMapper(
        commitments=_Commitments(),
        clock=_Clock(),
        timer_targets=_TimerTargets(uuid4()),
    )
    router = OfflineActionRouter(
        proposals=proposals,
        draft_mapper=mapper,
        executor=executor,
        policy=policy,
        policy_requests=policy_requests,
        confirmation=confirmation,
        queries=_Queries(),
        preemptive=_Preemptive(),
        consents=_Consents(),
        local_provenance=local_provenance,
    )

    await router.execute(
        OfflineMatch(
            intent="timer_create",
            confidence_micros=1_000_000,
            timer=TimerArguments(duration_seconds=60),
        ),
        context,
    )

    assert len(local_provenance.calls) == 1
    assert local_provenance.calls == proposals.calls
    assert confirmation.calls
    assert executor.calls


async def test_local_action_provenance_issues_stable_exact_local_source() -> None:
    mapper = OfflineTimerDraftMapper(
        commitments=_Commitments(),
        clock=_Clock(),
        timer_targets=_TimerTargets(uuid4()),
    )
    context = _ActionContext(_proposal_context(), [])
    draft = await mapper.map(
        OfflineMatch(
            intent="timer_create",
            confidence_micros=1_000_000,
            timer=TimerArguments(duration_seconds=60, label="tea"),
        ),
        context,
    )
    uow_factory = _UowFactory()
    sources = _LocalSources()
    provenance = _ProposalProvenance()
    local_provenance = OfflineLocalActionProvenance(
        uow_factory=uow_factory,
        source_receipts=sources,
        provenance=provenance,
    )

    await local_provenance.attach(draft, context.proposal_context)
    await local_provenance.attach(draft, context.proposal_context)

    assert len(sources.calls) == 2
    first_receipt_id = sources.calls[0][3]
    assert first_receipt_id == sources.calls[1][3]
    assert sources.calls[0][2] == sources.calls[1][2] == "local"
    assert provenance.calls == [
        (draft, context.proposal_context, first_receipt_id, "local"),
        (draft, context.proposal_context, first_receipt_id, "local"),
    ]
    assert [uow.committed for uow in uow_factory.uows] == [1, 1]


def _challenge_row(
    challenge_id: UUID,
    *,
    purpose: str = "cloud_stt",
) -> object:
    return SimpleNamespace(
        _mapping={
            "id": str(challenge_id),
            "purpose": purpose,
            "disclosure_version": "phase1-disclosure-v1",
            "issued_at": utc_storage(NOW - timedelta(seconds=1)),
            "expires_at": utc_storage(NOW + timedelta(minutes=1)),
        }
    )


async def test_live_consent_challenge_source_reads_one_bounded_active_challenge() -> None:
    household_id = uuid4()
    session_id = uuid4()
    challenge_id = uuid4()
    factory = _ReadOnlySqlUowFactory((_challenge_row(challenge_id),))
    source = SqlLiveConsentChallengeSource(factory, _Clock())

    challenge = await source.active_for_turn(
        TurnInput(turn_id=uuid4(), household_id=household_id, device_id=uuid4()),
        ActiveSessionContext(id=session_id, household_id=household_id),
    )

    assert challenge == ConsentChallenge(
        purpose="cloud_stt",
        challenge_id=challenge_id,
        disclosure_version="phase1-disclosure-v1",
    )
    statement, parameters = factory.uow.transaction.calls[0]
    assert "LIMIT 2" in statement
    assert parameters == (
        str(household_id),
        str(session_id),
        utc_storage(NOW),
        utc_storage(NOW),
    )
    assert factory.uow.rollbacks == 1


async def test_live_consent_challenge_source_fails_closed_on_ambiguous_open_challenges() -> None:
    household_id = uuid4()
    factory = _ReadOnlySqlUowFactory(
        (
            _challenge_row(uuid4(), purpose="cloud_stt"),
            _challenge_row(uuid4(), purpose="cloud_reasoning"),
        )
    )
    source = SqlLiveConsentChallengeSource(factory, _Clock())

    with pytest.raises(PermissionError, match="offline_consent_challenge_ambiguous"):
        await source.active_for_turn(
            TurnInput(turn_id=uuid4(), household_id=household_id, device_id=uuid4()),
            ActiveSessionContext(id=uuid4(), household_id=household_id),
        )


async def test_status_intents_are_read_only_and_never_staged_or_confirmed() -> None:
    case = _router_case()

    result = await case.router.execute(
        OfflineMatch(intent="system_status", confidence_micros=1_000_000),
        case.context,
    )

    assert cast(Any, result).kind == "query"
    assert case.queries.calls == ["system_status"]
    assert case.proposals.calls == []
    assert case.policy_requests.calls == []
    assert case.confirmation.calls == []
    assert case.executor.calls == []


async def test_privacy_and_mute_enhancements_are_preemptive_not_confirmed_mutations() -> None:
    case = _router_case()

    await case.router.execute(
        OfflineMatch(intent="privacy_on", confidence_micros=1_000_000),
        case.context,
    )
    await case.router.execute(
        OfflineMatch(intent="mute_on", confidence_micros=1_000_000),
        case.context,
    )

    assert case.preemptive.calls == ["privacy_on", "mute_on"]
    assert case.proposals.calls == []
    assert case.confirmation.calls == []
    assert case.executor.calls == []


async def test_voice_cannot_disable_privacy_or_mute() -> None:
    assert parse_offline("privacy off", None).intent == "no_match"
    assert parse_offline("unmute", None).intent == "no_match"
    case = _router_case()

    with pytest.raises(PermissionError, match="unregistered_offline_intent"):
        await case.router.execute(cast(Any, SimpleNamespace(intent="privacy_off")), case.context)
    with pytest.raises(PermissionError, match="unregistered_offline_intent"):
        await case.router.execute(cast(Any, SimpleNamespace(intent="mute_off")), case.context)

    assert case.proposals.calls == []
    assert case.confirmation.calls == []
    assert case.executor.calls == []


async def test_mutating_offline_action_requires_confirmed_step_up_policy() -> None:
    policy = _Policy(
        PolicyDecision(
            effect=PolicyEffect.ALLOW,
            reason_code="policy_allow",
            policy_version="phase1-v1",
            required_assurance=None,
            expires_at=NOW + timedelta(seconds=60),
        )
    )
    case = _router_case(policy)

    with pytest.raises(PermissionError, match="offline_confirmation_policy_mismatch"):
        await case.router.execute(
            OfflineMatch(
                intent="timer_create",
                confidence_micros=1_000_000,
                timer=TimerArguments(duration_seconds=60),
            ),
            case.context,
        )

    assert case.confirmation.calls == []
    assert case.executor.calls == []


async def test_offline_confirmation_uses_current_authentication_contract() -> None:
    binding = _action_binding(subject_id=uuid4())
    auth = _AuthenticationServiceSpy(binding)
    prompts = _PromptPlayerSpy()
    responses = _ResponseListenerSpy()

    grant = await OfflineConfirmationAdapter(auth, prompts, responses, _Clock()).confirm_exact(
        binding,
        "Create a timer for 1 minute.",
    )

    assert grant == auth.grant
    assert auth.started == [
        AuthenticationRequest(
            subject_id=cast(UUID, binding.subject_id),
            binding=binding,
            requested_assurance=AssuranceLevel.CONFIRMED,
        )
    ]
    assert prompts.prompts == ["Create a timer for 1 minute."]
    assert responses.calls == [(auth.challenge.challenge_id, auth.challenge.expires_at)]
    assert auth.verified == [
        AuthenticationResponse(
            challenge_id=auth.challenge.challenge_id,
            response="CONFIRM",
            occurred_at=NOW,
        )
    ]


async def test_offline_confirmation_rejects_anonymous_or_malformed_requests() -> None:
    authenticated_binding = _action_binding(subject_id=uuid4())
    auth = _AuthenticationServiceSpy(authenticated_binding)
    anonymous_binding = authenticated_binding.model_copy(update={"subject_id": None})

    with pytest.raises(PermissionError, match="offline_confirmation_subject_required"):
        await OfflineConfirmationAdapter(
            auth,
            _PromptPlayerSpy(),
            _ResponseListenerSpy(),
            _Clock(),
        ).confirm_exact(anonymous_binding, "Create a timer for 1 minute.")

    with pytest.raises(ValueError, match="offline_confirmation_display_invalid"):
        await OfflineConfirmationAdapter(
            auth,
            _PromptPlayerSpy(),
            _ResponseListenerSpy(),
            _Clock(),
        ).confirm_exact(authenticated_binding, "")

    with pytest.raises(TypeError, match="offline_confirmation_binding_invalid"):
        await OfflineConfirmationAdapter(
            auth,
            _PromptPlayerSpy(),
            _ResponseListenerSpy(),
            _Clock(),
        ).confirm_exact(cast(Any, object()), "Create a timer for 1 minute.")


async def test_offline_confirmation_rejects_mismatched_challenge_before_prompt() -> None:
    binding = _action_binding(subject_id=uuid4())
    auth = _AuthenticationServiceSpy(binding)
    auth.challenge = auth.challenge.model_copy(update={"factor": "passkey"})
    prompts = _PromptPlayerSpy()

    with pytest.raises(PermissionError, match="offline_confirmation_challenge_mismatch"):
        await OfflineConfirmationAdapter(
            auth, prompts, _ResponseListenerSpy(), _Clock()
        ).confirm_exact(
            binding,
            "Create a timer for 1 minute.",
        )

    assert prompts.prompts == []


async def test_offline_confirmation_rejects_non_string_response() -> None:
    binding = _action_binding(subject_id=uuid4())
    auth = _AuthenticationServiceSpy(binding)
    responses = _ResponseListenerSpy(response=object())

    with pytest.raises(TypeError, match="offline_confirmation_response_invalid"):
        await OfflineConfirmationAdapter(
            auth,
            _PromptPlayerSpy(),
            responses,
            _Clock(),
        ).confirm_exact(binding, "Create a timer for 1 minute.")

    assert auth.verified == []


async def test_offline_confirmation_rejects_mismatched_grant() -> None:
    binding = _action_binding(subject_id=uuid4())
    auth = _AuthenticationServiceSpy(binding)
    other_binding = binding.model_copy(update={"proposal_id": uuid4()})
    assert other_binding != binding
    auth.grant = auth.grant.model_copy(update={"binding": other_binding})

    with pytest.raises(TypeError, match="offline_confirmation_grant_invalid"):
        await OfflineConfirmationAdapter(
            auth,
            _PromptPlayerSpy(),
            _ResponseListenerSpy(),
            _Clock(),
        ).confirm_exact(binding, "Create a timer for 1 minute.")


async def test_offline_action_partition_has_no_privacy_reductions_or_unknown_candidates() -> None:
    all_intents = OFFLINE_READ_ONLY_INTENTS | OFFLINE_PREEMPTIVE_INTENTS | OFFLINE_MUTATING_INTENTS
    assert all_intents == {
        "stop",
        "privacy_on",
        "mute_on",
        "timer_create",
        "timer_cancel",
        "timer_status",
        "time_now",
        "system_status",
        "reachy_status",
        "repeat_status",
    }
    assert "privacy_off" not in all_intents
    assert "mute_off" not in all_intents
    assert "passive_discovery" not in all_intents
    assert "candidate" not in all_intents


def _action_binding(*, subject_id: UUID | None) -> ActionBinding:
    return ActionBinding(
        household_id=uuid4(),
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name="timer.create",
        resource_type="timer",
        resource_id=uuid4(),
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="offline-action-test-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=subject_id,
    )


class _AuthenticationServiceSpy:
    def __init__(self, binding: ActionBinding) -> None:
        assert binding.subject_id is not None
        self.challenge = AuthenticationChallenge(
            challenge_id=uuid4(),
            subject_id=binding.subject_id,
            binding=binding,
            factor="confirmation",
            expires_at=NOW + timedelta(seconds=30),
        )
        self.grant = AuthGrant(
            grant_id=uuid4(),
            subject_id=binding.subject_id,
            binding=binding,
            assurance=AssuranceLevel.CONFIRMED,
            assurance_source="explicit_confirmation",
            issued_at=NOW,
            expires_at=NOW + timedelta(seconds=60),
        )
        self.started: list[AuthenticationRequest] = []
        self.verified: list[AuthenticationResponse] = []

    async def start(self, request: AuthenticationRequest) -> AuthenticationChallenge:
        self.started.append(request)
        return self.challenge

    async def verify(self, response: AuthenticationResponse) -> AuthGrant:
        self.verified.append(response)
        return self.grant


class _PromptPlayerSpy:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def play_exact(self, display_text: str) -> None:
        self.prompts.append(display_text)


class _ResponseListenerSpy:
    def __init__(self, response: object = "CONFIRM") -> None:
        self.calls: list[tuple[UUID, datetime]] = []
        self.response = response

    async def explicit_confirmation_for(self, challenge_id: UUID, expires_at: datetime) -> object:
        self.calls.append((challenge_id, expires_at))
        return self.response
