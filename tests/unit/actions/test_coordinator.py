from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.claims import ActionExecutionClaim
from tuntun_core.services.actions.executor import (
    ActionMutationCoordinator,
    PreparedExternalExecution,
)
from tuntun_core.services.actions.local_execution import LocalActionExecution
from tuntun_core.services.actions.proposals import StagedActionProposal

_NOW = datetime(2026, 9, 4, 20, 0, tzinfo=UTC)


def _proposal(
    *,
    status: Literal["pending", "executed", "expired"] = "pending",
    receipt_id: UUID | None = None,
) -> StagedActionProposal:
    household_id = uuid4()
    subject_id = uuid4()
    proposal_id = uuid4()
    timer_id = uuid4()
    idempotency_key = uuid4()
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="parameters-test-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )
    draft = TimerCreateActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        parameters_commitment=commitment,
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=idempotency_key,
        duration_seconds=60,
        label="tea",
    )
    validated = ValidatedActionProposal(
        draft=draft,
        binding=ActionBinding(
            household_id=household_id,
            proposal_id=proposal_id,
            turn_id=uuid4(),
            idempotency_key=idempotency_key,
            action_name="timer.create",
            resource_type="timer",
            resource_id=timer_id,
            parameter_commitment=commitment,
            policy_version="phase1-v1",
            session_id=uuid4(),
            subject_id=subject_id,
        ),
        resource_scope=f"timer:{timer_id}",
        required_assurance="confirmed",
    )
    return StagedActionProposal(
        validated=validated,
        origin="local",
        provenance_receipt_id=uuid4(),
        subject_authority_generation=7,
        status=status,
        execution_receipt_id=receipt_id,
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


def _receipt(proposal: StagedActionProposal, receipt_id: UUID | None = None) -> ActionReceipt:
    validated = proposal.validated
    return ActionReceipt(
        receipt_id=receipt_id or uuid4(),
        proposal_id=validated.draft.proposal_id,
        household_id=validated.binding.household_id,
        action_name=validated.draft.action_name,
        resource_scope=validated.resource_scope,
        resource_id=validated.draft.resource_id,
        idempotency_key=validated.draft.idempotency_key,
        outcome="executed",
        reason_code="ok",
        occurred_at=_NOW,
    )


class _ProposalService:
    def __init__(self, proposal: StagedActionProposal) -> None:
        self.proposal = proposal
        self.reload_calls: list[tuple[object, UUID]] = []
        self.pending_calls: list[tuple[object, UUID, ActionBinding]] = []

    async def reload_validated_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
    ) -> StagedActionProposal:
        self.reload_calls.append((uow, proposal_id))
        return self.proposal

    async def require_pending_current_in_uow(
        self,
        uow: object,
        proposal_id: UUID,
        binding: ActionBinding,
    ) -> StagedActionProposal:
        self.pending_calls.append((uow, proposal_id, binding))
        return self.proposal


class _Authentication:
    def __init__(self, auth: AuthContext) -> None:
        self.auth = auth
        self.calls: list[tuple[object, UUID, ActionBinding]] = []
        self.consumed_context_calls: list[tuple[object, UUID, ActionBinding]] = []

    async def require_consumed_context_in_uow(
        self,
        uow: object,
        grant_id: UUID,
        binding: ActionBinding,
    ) -> AuthContext:
        assert grant_id == self.auth.grant_id
        assert binding is self.auth.binding
        self.consumed_context_calls.append((uow, grant_id, binding))
        return self.auth

    async def consume_in_uow(
        self,
        uow: object,
        grant_id: UUID,
        binding: ActionBinding,
    ) -> AuthContext:
        self.calls.append((uow, grant_id, binding))
        return self.auth


class _Executor:
    def __init__(self, result: ActionReceipt | PreparedExternalExecution) -> None:
        self.result = (
            LocalActionExecution(result, None) if type(result) is ActionReceipt else result
        )
        self.prepare_calls: list[tuple[object, ValidatedActionProposal, AuthContext]] = []
        self.validate_calls: list[tuple[ValidatedActionProposal, ActionReceipt]] = []

    async def prepare_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> LocalActionExecution | PreparedExternalExecution:
        self.prepare_calls.append((uow, proposal, auth))
        return self.result

    def require_exact_receipt(
        self,
        proposal: ValidatedActionProposal,
        receipt: object,
    ) -> ActionReceipt:
        if type(receipt) is not ActionReceipt:
            raise PermissionError("action_receipt_mismatch")
        self.validate_calls.append((proposal, receipt))
        return receipt


class _History:
    def __init__(self, expected: StagedActionProposal) -> None:
        self.expected = expected
        self.calls = []

    def _check(self, uow, proposal):
        assert type(proposal) is StagedActionProposal
        assert proposal == self.expected
        assert isinstance(uow, _Uow)

    async def require_action_request_in_uow(self, uow, *, proposal):
        self._check(uow, proposal)
        self.calls.append(("initial", proposal.proposal_id))

    async def record_accepted_action_in_uow(
        self, uow, *, proposal, auth, claim_id, receipt_id, enrollment_id
    ):
        self._check(uow, proposal)
        assert type(auth) is AuthContext and auth.binding == proposal.validated.binding
        assert type(auth.grant_id) is UUID
        assert (claim_id is None) != (receipt_id is None)
        assert enrollment_id is None
        if receipt_id is not None:
            assert (proposal.proposal_id, receipt_id) in uow.action_proposals.executed
        self.calls.append(("record", claim_id, receipt_id, auth.grant_id, auth.consumed_at))

    async def require_accepted_action_in_uow(
        self, uow, *, proposal, claim_id, receipt_id, grant_id=None
    ):
        del grant_id
        self._check(uow, proposal)
        assert (claim_id is None) != (receipt_id is None)
        if receipt_id is not None:
            assert receipt_id == proposal.execution_receipt_id
        else:
            assert claim_id == uow.action_execution_claims.claim.claim_id
        self.calls.append(("require", claim_id, receipt_id))


class _Receipts:
    def __init__(self, existing: ActionReceipt | None = None) -> None:
        self.existing = existing
        self.add_calls: list[ActionReceipt] = []

    async def get_optional_by_proposal(self, proposal_id: UUID) -> ActionReceipt | None:
        del proposal_id
        return self.existing

    async def add_or_get_exact(self, receipt: ActionReceipt) -> tuple[ActionReceipt, bool]:
        self.add_calls.append(receipt)
        return receipt, True


class _Proposals:
    def __init__(self) -> None:
        self.executed: list[tuple[UUID, UUID]] = []

    async def mark_executed(self, proposal_id: UUID, receipt_id: UUID) -> object:
        self.executed.append((proposal_id, receipt_id))
        return object()


class _Uow:
    def __init__(self, receipts: _Receipts) -> None:
        self.action_receipts = receipts
        self.action_proposals = _Proposals()
        self.commit_count = 0

    async def commit(self) -> None:
        self.commit_count += 1


class _ExistingClaims:
    def __init__(self, claim: ActionExecutionClaim) -> None:
        self.claim = claim
        self.calls: list[UUID] = []

    async def get_by_proposal(self, proposal_id: UUID) -> ActionExecutionClaim | None:
        self.calls.append(proposal_id)
        return self.claim


class _CreatedClaims:
    def __init__(self, claim: ActionExecutionClaim) -> None:
        self.claim = claim
        self.calls: list[UUID] = []

    async def get_by_proposal(self, proposal_id: UUID) -> ActionExecutionClaim | None:
        self.calls.append(proposal_id)
        if len(self.calls) == 1:
            return None
        return self.claim


class _OpenedUow:
    def __init__(self, uow: _Uow) -> None:
        self._uow = uow

    async def __aenter__(self) -> _Uow:
        return self._uow

    async def __aexit__(self, *args: object) -> bool:
        return False


class _MutationScope:
    def __init__(self, uow: _Uow) -> None:
        self.uow = uow
        self.open_count = 0

    def open(self) -> _OpenedUow:
        self.open_count += 1
        return _OpenedUow(self.uow)


class _Audit:
    def __init__(self) -> None:
        self.calls: list[tuple[object, object]] = []

    async def append(self, uow: object, draft: object) -> None:
        self.calls.append((uow, draft))


class _ReceiptAudits:
    def __init__(self) -> None:
        self.calls: list[tuple[ActionReceipt, AuthContext]] = []

    def to_audit_draft(self, receipt: ActionReceipt, auth: AuthContext) -> object:
        self.calls.append((receipt, auth))
        return object()


class _ClaimAudits:
    def __init__(self) -> None:
        self.prepared_calls: list[
            tuple[ActionExecutionClaim, StagedActionProposal, AuthContext]
        ] = []

    def prepared(
        self,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ) -> object:
        self.prepared_calls.append((claim, proposal, auth))
        return ("claim", "prepared", claim.claim_id)

    def sent(
        self,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ) -> object:
        del claim, proposal, auth
        raise AssertionError("unexpected sent audit")

    def ambiguous(
        self,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ) -> object:
        del claim, proposal, auth
        raise AssertionError("unexpected ambiguous audit")


@pytest.mark.asyncio
async def test_local_coordinator_finalizes_inside_exact_caller_uow_without_commit() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    receipt = _receipt(proposal)
    proposals = _ProposalService(proposal)
    authentication = _Authentication(auth)
    executor = _Executor(receipt)
    receipt_audits = _ReceiptAudits()
    audit = _Audit()
    uow = _Uow(_Receipts())
    coordinator = ActionMutationCoordinator(
        history=_History(proposal),
        proposals=proposals,
        authentication=authentication,
        executor=executor,
        receipt_audits=receipt_audits,
        claim_audits=_ClaimAudits(),
        audit=audit,
    )
    grant_id = auth.grant_id
    assert grant_id is not None

    result = await coordinator.execute_in_uow(uow, proposal.proposal_id, grant_id)

    assert result == receipt
    assert authentication.calls == [(uow, grant_id, proposal.validated.binding)]
    assert proposals.pending_calls == [(uow, proposal.proposal_id, proposal.validated.binding)]
    assert executor.prepare_calls == [(uow, proposal.validated, auth)]
    assert uow.action_receipts.add_calls == [receipt]
    assert uow.action_proposals.executed == [(proposal.proposal_id, receipt.receipt_id)]
    assert receipt_audits.calls == [(receipt, auth)]
    assert len(audit.calls) == 1
    assert uow.commit_count == 0


@pytest.mark.asyncio
async def test_duplicate_receipt_requires_fresh_grant_then_skips_second_effect() -> None:
    receipt_id = uuid4()
    proposal = _proposal(status="executed", receipt_id=receipt_id)
    auth = _auth(proposal)
    receipt = _receipt(proposal, receipt_id)
    proposals = _ProposalService(proposal)
    authentication = _Authentication(auth)
    executor = _Executor(_receipt(proposal))
    uow = _Uow(_Receipts(receipt))
    coordinator = ActionMutationCoordinator(
        history=_History(proposal),
        proposals=proposals,
        authentication=authentication,
        executor=executor,
        receipt_audits=_ReceiptAudits(),
        claim_audits=_ClaimAudits(),
        audit=_Audit(),
    )
    grant_id = auth.grant_id
    assert grant_id is not None

    result = await coordinator.execute_in_uow(uow, proposal.proposal_id, grant_id)

    assert result == receipt
    assert authentication.calls == [(uow, grant_id, proposal.validated.binding)]
    assert executor.validate_calls == [(proposal.validated, receipt)]
    assert executor.prepare_calls == []
    assert proposals.pending_calls == []
    assert uow.action_receipts.add_calls == []
    assert uow.action_proposals.executed == []
    assert uow.commit_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("substitution", ("grant_id", "binding"))
async def test_coordinator_rejects_substituted_consumed_auth_context(
    substitution: str,
) -> None:
    proposal = _proposal()
    expected_auth = _auth(proposal)
    supplied_grant_id = expected_auth.grant_id
    assert supplied_grant_id is not None
    if substitution == "grant_id":
        returned_auth = expected_auth.model_copy(update={"grant_id": uuid4()})
    else:
        other = _proposal()
        returned_auth = expected_auth.model_copy(
            update={
                "subject_id": other.validated.binding.subject_id,
                "binding": other.validated.binding,
            }
        )
    authentication = _Authentication(returned_auth)
    executor = _Executor(_receipt(proposal))
    proposals = _ProposalService(proposal)
    uow = _Uow(_Receipts())
    coordinator = ActionMutationCoordinator(
        history=_History(proposal),
        proposals=proposals,
        authentication=authentication,
        executor=executor,
        receipt_audits=_ReceiptAudits(),
        claim_audits=_ClaimAudits(),
        audit=_Audit(),
    )

    with pytest.raises(PermissionError, match="auth_context_mismatch"):
        await coordinator.execute_in_uow(uow, proposal.proposal_id, supplied_grant_id)

    assert executor.prepare_calls == []
    assert proposals.pending_calls == []
    assert uow.action_receipts.add_calls == []


@pytest.mark.asyncio
async def test_public_execute_opens_scope_and_commits_local_result_once() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    receipt = _receipt(proposal)
    uow = _Uow(_Receipts())
    scope = _MutationScope(uow)
    coordinator = ActionMutationCoordinator(
        history=_History(proposal),
        proposals=_ProposalService(proposal),
        authentication=_Authentication(auth),
        executor=_Executor(receipt),
        receipt_audits=_ReceiptAudits(),
        claim_audits=_ClaimAudits(),
        audit=_Audit(),
        mutation_scope=scope,
    )
    grant_id = auth.grant_id
    assert grant_id is not None

    result = await coordinator.execute(proposal.proposal_id, grant_id)

    assert result == receipt
    assert scope.open_count == 1
    assert uow.commit_count == 1


@pytest.mark.asyncio
async def test_existing_pending_external_claim_resumes_without_consuming_new_grant() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    executor = _Executor(_receipt(proposal))
    authentication = _Authentication(auth)
    proposals = _ProposalService(proposal)
    uow = _Uow(_Receipts())
    existing = ActionExecutionClaim(
        claim_id=uuid4(),
        proposal_id=proposal.proposal_id,
        grant_id=auth.grant_id,
        provider_name="reachy_external",
        state="pending",
        receipt_id=None,
        created_at=_NOW,
        sent_at=None,
        finished_at=None,
    )
    claims = _ExistingClaims(existing)
    uow.action_execution_claims = claims
    coordinator = ActionMutationCoordinator(
        history=_History(proposal),
        proposals=proposals,
        authentication=authentication,
        executor=executor,
        receipt_audits=_ReceiptAudits(),
        claim_audits=_ClaimAudits(),
        audit=_Audit(),
    )

    result = await coordinator.execute_in_uow(
        uow,
        proposal.proposal_id,
        existing.grant_id,
    )

    assert result == PreparedExternalExecution(
        claim_id=existing.claim_id,
        proposal_id=existing.proposal_id,
        provider_name=existing.provider_name,
        claim_created=False,
    )
    assert claims.calls == [proposal.proposal_id]
    assert authentication.calls == []
    assert authentication.consumed_context_calls == [
        (uow, existing.grant_id, proposal.validated.binding)
    ]
    assert proposals.pending_calls == [(uow, proposal.proposal_id, proposal.validated.binding)]
    assert executor.prepare_calls == []


@pytest.mark.asyncio
async def test_existing_pending_external_claim_rejects_unrelated_grant() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    executor = _Executor(_receipt(proposal))
    authentication = _Authentication(auth)
    proposals = _ProposalService(proposal)
    uow = _Uow(_Receipts())
    existing = ActionExecutionClaim(
        claim_id=uuid4(),
        proposal_id=proposal.proposal_id,
        grant_id=uuid4(),
        provider_name="reachy_external",
        state="pending",
        receipt_id=None,
        created_at=_NOW,
        sent_at=None,
        finished_at=None,
    )
    claims = _ExistingClaims(existing)
    uow.action_execution_claims = claims
    coordinator = ActionMutationCoordinator(
        history=_History(proposal),
        proposals=proposals,
        authentication=authentication,
        executor=executor,
        receipt_audits=_ReceiptAudits(),
        claim_audits=_ClaimAudits(),
        audit=_Audit(),
    )

    with pytest.raises(PermissionError, match="action_execution_claim_conflict"):
        await coordinator.execute_in_uow(uow, proposal.proposal_id, uuid4())

    assert authentication.calls == []
    assert proposals.pending_calls == []
    assert executor.prepare_calls == []


@pytest.mark.asyncio
async def test_new_external_claim_appends_prepared_audit_in_caller_uow() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    grant_id = auth.grant_id
    assert grant_id is not None
    claim = ActionExecutionClaim(
        claim_id=uuid4(),
        proposal_id=proposal.proposal_id,
        grant_id=grant_id,
        provider_name="reachy_external",
        state="pending",
        receipt_id=None,
        created_at=_NOW,
        sent_at=None,
        finished_at=None,
    )
    prepared = PreparedExternalExecution(
        claim_id=claim.claim_id,
        proposal_id=claim.proposal_id,
        provider_name=claim.provider_name,
        claim_created=True,
    )
    claims = _CreatedClaims(claim)
    uow = _Uow(_Receipts())
    uow.action_execution_claims = claims
    audits = _Audit()
    claim_audits = _ClaimAudits()
    coordinator = ActionMutationCoordinator(
        history=_History(proposal),
        proposals=_ProposalService(proposal),
        authentication=_Authentication(auth),
        executor=_Executor(prepared),
        receipt_audits=_ReceiptAudits(),
        claim_audits=claim_audits,
        audit=audits,
    )

    result = await coordinator.execute_in_uow(uow, proposal.proposal_id, grant_id)

    assert result == prepared
    assert claims.calls == [proposal.proposal_id, proposal.proposal_id]
    assert claim_audits.prepared_calls == [(claim, proposal, auth)]
    assert audits.calls == [(uow, ("claim", "prepared", claim.claim_id))]
    assert uow.commit_count == 0
