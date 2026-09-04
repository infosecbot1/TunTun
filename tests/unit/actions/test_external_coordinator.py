from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    DiagnosticActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.claims import ActionExecutionClaim
from tuntun_core.services.actions.executor import (
    ActionExecutionLocks,
    ActionMutationCoordinator,
    PreparedExternalExecution,
)
from tuntun_core.services.actions.proposals import StagedActionProposal
from tuntun_core.services.actions.provider_registry import ActionProviderRegistration
from tuntun_core.services.actions.receipts import ActionReceiptValidator

_NOW = datetime(2026, 9, 4, 21, 0, tzinfo=UTC)


def _proposal() -> StagedActionProposal:
    household_id = uuid4()
    subject_id = uuid4()
    proposal_id = uuid4()
    resource_id = uuid4()
    idempotency_key = uuid4()
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="parameters-test-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )
    draft = DiagnosticActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="reachy.gesture_test",
        resource_type="reachy",
        resource_id=resource_id,
        parameters_commitment=commitment,
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=idempotency_key,
        registered_asset_id="gesture-wave-v1",
    )
    validated = ValidatedActionProposal(
        draft=draft,
        binding=ActionBinding(
            household_id=household_id,
            proposal_id=proposal_id,
            turn_id=uuid4(),
            idempotency_key=idempotency_key,
            action_name=draft.action_name,
            resource_type=draft.resource_type,
            resource_id=resource_id,
            parameter_commitment=commitment,
            policy_version="phase1-v1",
            session_id=uuid4(),
            subject_id=subject_id,
        ),
        resource_scope=f"reachy:{resource_id}",
        required_assurance="confirmed",
    )
    return StagedActionProposal(
        validated=validated,
        origin="local",
        provenance_receipt_id=uuid4(),
        subject_authority_generation=1,
        status="pending",
        execution_receipt_id=None,
        created_at=_NOW,
        expires_at=draft.expires_at,
    )


def _auth(proposal: StagedActionProposal) -> AuthContext:
    return AuthContext(
        grant_id=uuid4(),
        subject_id=proposal.validated.binding.subject_id,
        binding=proposal.validated.binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=_NOW,
    )


def _receipt(proposal: StagedActionProposal) -> ActionReceipt:
    return ActionReceipt(
        receipt_id=uuid4(),
        proposal_id=proposal.proposal_id,
        household_id=proposal.validated.binding.household_id,
        action_name=proposal.validated.draft.action_name,
        resource_scope=proposal.validated.resource_scope,
        resource_id=proposal.validated.draft.resource_id,
        idempotency_key=proposal.validated.draft.idempotency_key,
        outcome="executed",
        reason_code="provider_ok",
        occurred_at=_NOW,
    )


@dataclass
class _State:
    proposal: StagedActionProposal
    auth: AuthContext
    claim: ActionExecutionClaim
    provider_receipt: ActionReceipt
    stored_receipt: ActionReceipt | None = None
    commits: int = 0
    provider_error: BaseException | None = None
    commit_error_at: int | None = None
    auth_error: BaseException | None = None
    proposal_error: BaseException | None = None
    sent_committed: bool = False


class _Claims:
    def __init__(self, state: _State) -> None:
        self._state = state
        self.mark_sent_calls = 0
        self.mark_ambiguous_calls = 0
        self.mark_succeeded_calls = 0

    async def lock(self, claim_id: UUID) -> ActionExecutionClaim:
        if claim_id != self._state.claim.claim_id:
            raise KeyError(claim_id)
        return self._state.claim

    async def get_by_proposal(self, proposal_id: UUID) -> ActionExecutionClaim | None:
        if proposal_id != self._state.claim.proposal_id:
            return None
        return self._state.claim

    async def mark_sent(self, claim_id: UUID, now: datetime) -> ActionExecutionClaim:
        current = await self.lock(claim_id)
        self.mark_sent_calls += 1
        self._state.claim = replace(current, state="sent", sent_at=now)
        return self._state.claim

    async def mark_ambiguous_once(
        self,
        claim_id: UUID,
        now: datetime,
    ) -> tuple[ActionExecutionClaim, bool]:
        current = await self.lock(claim_id)
        self.mark_ambiguous_calls += 1
        if current.state == "ambiguous":
            return current, False
        self._state.claim = replace(current, state="ambiguous", finished_at=now)
        return self._state.claim, True

    async def mark_succeeded(
        self,
        claim_id: UUID,
        receipt_id: UUID,
        now: datetime,
    ) -> ActionExecutionClaim:
        current = await self.lock(claim_id)
        self.mark_succeeded_calls += 1
        self._state.claim = replace(
            current,
            state="succeeded",
            receipt_id=receipt_id,
            finished_at=now,
        )
        return self._state.claim

    async def dispose_subject_revoked(
        self,
        claim_id: UUID,
        now: datetime,
    ) -> ActionExecutionClaim:
        current = await self.lock(claim_id)
        state = (
            "cancelled_subject_revoked" if current.state == "pending" else "settled_subject_revoked"
        )
        self._state.claim = replace(current, state=state, finished_at=now)
        return self._state.claim


class _Receipts:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def get_optional_by_proposal(self, proposal_id: UUID) -> ActionReceipt | None:
        assert proposal_id == self._state.proposal.proposal_id
        return self._state.stored_receipt

    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt:
        receipt = await self.get_optional_by_proposal(proposal_id)
        if receipt is None:
            raise KeyError(proposal_id)
        return receipt

    async def add_or_get_exact(self, receipt: ActionReceipt) -> tuple[ActionReceipt, bool]:
        if self._state.stored_receipt is not None:
            return self._state.stored_receipt, False
        self._state.stored_receipt = receipt
        return receipt, True


class _ProposalRows:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def mark_executed(self, proposal_id: UUID, receipt_id: UUID) -> object:
        assert proposal_id == self._state.proposal.proposal_id
        self._state.proposal = replace(
            self._state.proposal,
            status="executed",
            execution_receipt_id=receipt_id,
        )
        return object()


class _Uow:
    def __init__(self, state: _State) -> None:
        self._state = state
        self.action_execution_claims = _Claims(state)
        self.action_receipts = _Receipts(state)
        self.action_proposals = _ProposalRows(state)
        self.committed = False

    async def commit(self) -> None:
        self._state.commits += 1
        if self._state.commit_error_at == self._state.commits:
            raise RuntimeError("injected_commit_failure")
        self.committed = True
        if self._state.claim.state == "sent":
            self._state.sent_committed = True


class _OpenedUow:
    def __init__(self, scope: _Scope) -> None:
        self._scope = scope
        self.uow: _Uow | None = None

    async def __aenter__(self) -> _Uow:
        self.uow = _Uow(self._scope.state)
        self._scope.opened.append(self.uow)
        return self.uow

    async def __aexit__(self, *args: object) -> bool:
        return False


class _Scope:
    def __init__(self, state: _State) -> None:
        self.state = state
        self.opened: list[_Uow] = []

    def open(self) -> _OpenedUow:
        return _OpenedUow(self)


class _Proposals:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def reload_validated_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
    ) -> StagedActionProposal:
        del uow
        if proposal_id != self._state.proposal.proposal_id:
            raise KeyError(proposal_id)
        return self._state.proposal

    async def require_pending_current_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
        binding: ActionBinding,
    ) -> StagedActionProposal:
        del uow
        if self._state.proposal_error is not None:
            raise self._state.proposal_error
        proposal = self._state.proposal
        if (
            proposal_id != proposal.proposal_id
            or binding != proposal.validated.binding
            or proposal.status != "pending"
        ):
            raise PermissionError("action_proposal_not_pending")
        return proposal


class _Authentication:
    def __init__(self, state: _State) -> None:
        self._state = state

    async def consume_in_uow(
        self,
        uow: object,
        grant_id: UUID,
        binding: ActionBinding,
    ) -> AuthContext:
        del uow
        assert grant_id == self._state.auth.grant_id
        assert binding == self._state.auth.binding
        return self._state.auth

    async def require_consumed_context_in_uow(
        self,
        uow: object,
        grant_id: UUID,
        binding: ActionBinding,
    ) -> AuthContext:
        if self._state.auth_error is not None:
            raise self._state.auth_error
        return await self.consume_in_uow(uow, grant_id, binding)


@dataclass
class _Provider:
    state: _State
    provider_name: str = "reachy_external"
    action_names: frozenset[str] = frozenset({"reachy.gesture_test"})

    def __post_init__(self) -> None:
        self.calls: list[tuple[ValidatedActionProposal, AuthContext]] = []

    async def execute(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt:
        assert self.state.sent_committed
        assert self.state.claim.state in {"sent", "ambiguous"}
        self.calls.append((proposal, auth))
        if self.state.provider_error is not None:
            raise self.state.provider_error
        return self.state.provider_receipt


class _Executor:
    def __init__(
        self,
        state: _State,
        registration: ActionProviderRegistration,
    ) -> None:
        self._state = state
        self._registration = registration
        self.validator = ActionReceiptValidator()
        self.preflight_calls = 0

    async def prepare_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> PreparedExternalExecution:
        del uow
        assert proposal == self._state.proposal.validated
        assert auth == self._state.auth
        claim = self._state.claim
        return PreparedExternalExecution(
            claim_id=claim.claim_id,
            proposal_id=claim.proposal_id,
            provider_name=claim.provider_name,
            claim_created=False,
        )

    async def require_external_completion_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        provider_name: str,
    ) -> ActionProviderRegistration:
        del uow
        self.preflight_calls += 1
        assert proposal == self._state.proposal.validated
        assert auth == self._state.auth
        assert provider_name == self._registration.provider_name
        return self._registration

    def require_exact_receipt(
        self,
        proposal: ValidatedActionProposal,
        receipt: object,
    ) -> ActionReceipt:
        return self.validator.require_exact(
            receipt,
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
        )

    def now(self) -> datetime:
        return _NOW


class _ReceiptAudits:
    def to_audit_draft(self, receipt: ActionReceipt, auth: AuthContext) -> object:
        return (receipt.receipt_id, auth.grant_id)


class _ClaimAudits:
    def __init__(self) -> None:
        self.calls: list[tuple[str, ActionExecutionClaim, StagedActionProposal, AuthContext]] = []

    def prepared(
        self,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ) -> object:
        self.calls.append(("prepared", claim, proposal, auth))
        return ("claim", "prepared", claim.claim_id)

    def sent(
        self,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ) -> object:
        self.calls.append(("sent", claim, proposal, auth))
        return ("claim", "sent", claim.claim_id)

    def ambiguous(
        self,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ) -> object:
        self.calls.append(("ambiguous", claim, proposal, auth))
        return ("claim", "ambiguous", claim.claim_id)


class _Audit:
    def __init__(self) -> None:
        self.calls: list[tuple[object, object]] = []
        self.error: BaseException | None = None

    async def append(self, uow: object, draft: object) -> None:
        if self.error is not None:
            raise self.error
        self.calls.append((uow, draft))


class _Locks:
    def __init__(self) -> None:
        self.keys: list[UUID] = []

    @asynccontextmanager
    async def for_key(self, key: UUID) -> AsyncIterator[None]:
        self.keys.append(key)
        yield


def _environment(
    *, replay_policy: str = "deny"
) -> tuple[
    _State,
    _Scope,
    _Provider,
    _Executor,
    _ClaimAudits,
    _Audit,
    _Locks,
    ActionMutationCoordinator,
]:
    proposal = _proposal()
    auth = _auth(proposal)
    grant_id = auth.grant_id
    assert grant_id is not None
    state = _State(
        proposal=proposal,
        auth=auth,
        claim=ActionExecutionClaim(
            claim_id=uuid4(),
            proposal_id=proposal.proposal_id,
            grant_id=grant_id,
            provider_name="reachy_external",
            state="pending",
            receipt_id=None,
            created_at=_NOW,
            sent_at=None,
            finished_at=None,
        ),
        provider_receipt=_receipt(proposal),
    )
    scope = _Scope(state)
    provider = _Provider(state)
    registration = ActionProviderRegistration(
        action_name="reachy.gesture_test",
        effect_kind="external_post_commit",
        replay_policy=replay_policy,  # type: ignore[arg-type]
        provider_name=provider.provider_name,
        provider=provider,
    )
    executor = _Executor(state, registration)
    claim_audits = _ClaimAudits()
    audit = _Audit()
    locks = _Locks()
    coordinator = ActionMutationCoordinator(
        proposals=_Proposals(state),
        authentication=_Authentication(state),
        executor=executor,
        receipt_audits=_ReceiptAudits(),
        claim_audits=claim_audits,
        audit=audit,
        mutation_scope=scope,
        execution_locks=locks,
    )
    return state, scope, provider, executor, claim_audits, audit, locks, coordinator


@pytest.mark.asyncio
async def test_external_execute_commits_sent_marker_before_provider_io() -> None:
    state, scope, provider, executor, claim_audits, audit, locks, coordinator = _environment()
    grant_id = state.auth.grant_id
    assert grant_id is not None

    receipt = await coordinator.execute(state.proposal.proposal_id, grant_id)

    assert receipt == state.provider_receipt
    assert state.stored_receipt == receipt
    assert state.claim.state == "succeeded"
    assert state.claim.receipt_id == receipt.receipt_id
    assert state.proposal.status == "executed"
    assert state.commits == 3
    assert len(scope.opened) == 3
    assert provider.calls == [(state.proposal.validated, state.auth)]
    assert executor.preflight_calls == 1
    assert locks.keys == [state.proposal.proposal_id, state.claim.claim_id]
    assert [transition for transition, *_rest in claim_audits.calls] == ["sent"]
    assert len(audit.calls) == 2


@pytest.mark.asyncio
async def test_non_idempotent_sent_claim_is_never_replayed() -> None:
    state, _scope, provider, executor, _claim_audits, _audit, locks, coordinator = _environment()
    state.claim = replace(state.claim, state="sent", sent_at=_NOW)

    with pytest.raises(
        PermissionError,
        match="execution_ambiguous_requires_reconciliation",
    ):
        await coordinator.complete_post_commit(state.claim.claim_id)

    assert provider.calls == []
    assert executor.preflight_calls == 1
    assert locks.keys == [state.claim.claim_id]


@pytest.mark.asyncio
async def test_provider_failure_is_persisted_as_ambiguous_before_returning() -> None:
    state, _scope, provider, _executor, claim_audits, audit, _locks, coordinator = _environment()
    state.provider_error = TimeoutError("provider_timeout")

    with pytest.raises(
        PermissionError,
        match="execution_ambiguous_requires_reconciliation",
    ):
        await coordinator.complete_post_commit(state.claim.claim_id)

    assert len(provider.calls) == 1
    assert state.claim.state == "ambiguous"
    assert state.commits == 2
    assert [transition for transition, *_rest in claim_audits.calls] == [
        "sent",
        "ambiguous",
    ]
    assert len(audit.calls) == 2


@pytest.mark.asyncio
async def test_sent_commit_failure_prevents_provider_io() -> None:
    state, _scope, provider, _executor, _claim_audits, _audit, _locks, coordinator = _environment()
    state.commit_error_at = 1

    with pytest.raises(RuntimeError, match="injected_commit_failure"):
        await coordinator.complete_post_commit(state.claim.claim_id)

    assert provider.calls == []
    assert state.commits == 1


@pytest.mark.asyncio
async def test_sent_audit_failure_prevents_commit_and_provider_io() -> None:
    state, _scope, provider, _executor, _claim_audits, audit, _locks, coordinator = _environment()
    audit.error = RuntimeError("injected_audit_failure")

    with pytest.raises(RuntimeError, match="injected_audit_failure"):
        await coordinator.complete_post_commit(state.claim.claim_id)

    assert provider.calls == []
    assert state.commits == 0


@pytest.mark.asyncio
async def test_idempotent_ambiguous_claim_can_resume_with_same_scope() -> None:
    (
        state,
        _scope,
        provider,
        _executor,
        _claim_audits,
        _audit,
        _locks,
        coordinator,
    ) = _environment(replay_policy="idempotent_resume")
    state.claim = replace(
        state.claim,
        state="ambiguous",
        sent_at=_NOW,
        finished_at=_NOW,
    )
    state.sent_committed = True

    receipt = await coordinator.complete_post_commit(state.claim.claim_id)

    assert receipt == state.provider_receipt
    assert len(provider.calls) == 1
    assert state.claim.state == "succeeded"
    assert state.commits == 1


@pytest.mark.asyncio
async def test_succeeded_claim_returns_exact_receipt_without_provider_io() -> None:
    state, _scope, provider, executor, _claim_audits, _audit, _locks, coordinator = _environment()
    state.stored_receipt = state.provider_receipt
    state.proposal = replace(
        state.proposal,
        status="executed",
        execution_receipt_id=state.provider_receipt.receipt_id,
    )
    state.claim = replace(
        state.claim,
        state="succeeded",
        sent_at=_NOW,
        finished_at=_NOW,
        receipt_id=state.provider_receipt.receipt_id,
    )

    receipt = await coordinator.complete_post_commit(state.claim.claim_id)

    assert receipt == state.provider_receipt
    assert provider.calls == []
    assert executor.preflight_calls == 0
    assert state.commits == 0


@pytest.mark.asyncio
async def test_durable_receipt_is_finalized_without_replaying_provider() -> None:
    state, _scope, provider, executor, _claim_audits, _audit, _locks, coordinator = _environment()
    state.claim = replace(state.claim, state="sent", sent_at=_NOW)
    state.sent_committed = True
    state.stored_receipt = state.provider_receipt

    receipt = await coordinator.complete_post_commit(state.claim.claim_id)

    assert receipt == state.provider_receipt
    assert provider.calls == []
    assert executor.preflight_calls == 1
    assert state.claim.state == "succeeded"
    assert state.proposal.status == "executed"
    assert state.commits == 1


@pytest.mark.asyncio
async def test_authority_loss_before_send_denies_without_provider_io() -> None:
    state, _scope, provider, executor, _claim_audits, _audit, _locks, coordinator = _environment()
    state.auth_error = PermissionError("current_subject_authority_required")

    with pytest.raises(PermissionError, match="current_subject_authority_required"):
        await coordinator.complete_post_commit(state.claim.claim_id)

    assert provider.calls == []
    assert executor.preflight_calls == 0
    assert state.claim.state == "cancelled_subject_revoked"
    assert state.commits == 1


@pytest.mark.asyncio
async def test_proposal_authority_loss_before_send_disposes_claim_without_provider_io() -> None:
    state, _scope, provider, executor, _claim_audits, _audit, _locks, coordinator = _environment()
    state.proposal_error = PermissionError("current_subject_authority_required")

    with pytest.raises(PermissionError, match="current_subject_authority_required"):
        await coordinator.complete_post_commit(state.claim.claim_id)

    assert provider.calls == []
    assert executor.preflight_calls == 0
    assert state.claim.state == "cancelled_subject_revoked"
    assert state.commits == 1


@pytest.mark.asyncio
async def test_substituted_provider_receipt_is_not_persisted_and_marks_ambiguous() -> None:
    state, _scope, provider, _executor, _claim_audits, _audit, _locks, coordinator = _environment()
    state.provider_receipt = state.provider_receipt.model_copy(update={"proposal_id": uuid4()})

    with pytest.raises(
        PermissionError,
        match="execution_ambiguous_requires_reconciliation",
    ):
        await coordinator.complete_post_commit(state.claim.claim_id)

    assert len(provider.calls) == 1
    assert state.stored_receipt is None
    assert state.claim.state == "ambiguous"


@pytest.mark.asyncio
async def test_cancellation_after_provider_call_begins_marks_ambiguous_then_propagates() -> None:
    state, _scope, provider, _executor, _claim_audits, _audit, _locks, coordinator = _environment()
    state.provider_error = asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await coordinator.complete_post_commit(state.claim.claim_id)

    assert len(provider.calls) == 1
    assert state.claim.state == "ambiguous"
    assert state.commits == 2


@pytest.mark.asyncio
async def test_execution_lock_serializes_same_key_and_recovers_cancelled_waiter() -> None:
    locks = ActionExecutionLocks()
    key = uuid4()
    first_entered = asyncio.Event()
    release_first = asyncio.Event()
    second_entered = asyncio.Event()

    async def first() -> None:
        async with locks.for_key(key):
            first_entered.set()
            await release_first.wait()

    async def second() -> None:
        async with locks.for_key(key):
            second_entered.set()

    first_task = asyncio.create_task(first())
    await first_entered.wait()
    cancelled_waiter = asyncio.create_task(second())
    await asyncio.sleep(0)
    assert not second_entered.is_set()
    cancelled_waiter.cancel()
    with pytest.raises(asyncio.CancelledError):
        await cancelled_waiter
    release_first.set()
    await first_task

    async with locks.for_key(key):
        pass
