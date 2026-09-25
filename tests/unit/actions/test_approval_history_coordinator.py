from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import TracebackType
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
from tuntun_core.services.actions.approval_history import (
    AcceptedActionApprovalHistory,
    AcceptedActionApprovalHistoryPort,
)
from tuntun_core.services.actions.claims import ActionExecutionClaim
from tuntun_core.services.actions.executor import (
    ActionMutationCoordinator,
    PreparedExternalExecution,
)
from tuntun_core.services.actions.local_execution import LocalActionExecution
from tuntun_core.services.actions.proposals import StagedActionProposal

from tests.unit.actions import test_approval_history as history_support

_NOW = datetime(2026, 9, 4, 20, 0, tzinfo=UTC)


class _Events:
    def __init__(self) -> None:
        self.values: list[str] = []

    def add(self, value: str) -> None:
        self.values.append(value)


def _proposal(
    *,
    status: Literal["pending", "executed", "expired"] = "pending",
    receipt_id: UUID | None = None,
) -> StagedActionProposal:
    proposal_id, household_id, subject_id, timer_id = (uuid4() for _ in range(4))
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
        idempotency_key=uuid4(),
        duration_seconds=60,
        label="tea",
    )
    return StagedActionProposal(
        validated=ValidatedActionProposal(
            draft=draft,
            binding=ActionBinding(
                household_id=household_id,
                proposal_id=proposal_id,
                turn_id=uuid4(),
                idempotency_key=draft.idempotency_key,
                action_name=draft.action_name,
                resource_type=draft.resource_type,
                resource_id=draft.resource_id,
                parameter_commitment=commitment,
                policy_version="phase1-v1",
                session_id=uuid4(),
                subject_id=subject_id,
            ),
            resource_scope=f"timer:{timer_id}",
            required_assurance="confirmed",
        ),
        origin="local",
        provenance_receipt_id=uuid4(),
        subject_authority_generation=7,
        status=status,
        execution_receipt_id=receipt_id,
        created_at=_NOW,
        expires_at=draft.expires_at,
    )


def _auth(proposal: StagedActionProposal, *, grant_id: UUID | None = None) -> AuthContext:
    return AuthContext(
        grant_id=grant_id or uuid4(),
        subject_id=proposal.validated.binding.subject_id,
        binding=proposal.validated.binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=_NOW,
    )


def _receipt(proposal: StagedActionProposal, *, receipt_id: UUID | None = None) -> ActionReceipt:
    validated = proposal.validated
    return ActionReceipt(
        receipt_id=receipt_id or uuid4(),
        proposal_id=proposal.proposal_id,
        household_id=validated.binding.household_id,
        action_name=validated.draft.action_name,
        resource_scope=validated.resource_scope,
        resource_id=validated.draft.resource_id,
        idempotency_key=validated.draft.idempotency_key,
        outcome="executed",
        reason_code="ok",
        occurred_at=_NOW,
    )


def _claim(
    proposal: StagedActionProposal,
    grant_id: UUID,
    *,
    state: Literal["pending", "sent", "ambiguous", "succeeded"] = "pending",
    receipt_id: UUID | None = None,
) -> ActionExecutionClaim:
    return ActionExecutionClaim(
        claim_id=uuid4(),
        proposal_id=proposal.proposal_id,
        grant_id=grant_id,
        provider_name="reachy_external",
        state=state,
        receipt_id=receipt_id,
        created_at=_NOW,
        sent_at=_NOW if state != "pending" else None,
        finished_at=_NOW if state in {"ambiguous", "succeeded"} else None,
    )


class _ProposalService:
    def __init__(self, events: _Events, proposal: StagedActionProposal, uow: object) -> None:
        self.events, self.proposal, self.uow = events, proposal, uow

    async def reload_validated_in_uow(self, uow: object, proposal_id: UUID):
        assert uow is self.uow
        assert proposal_id == self.proposal.proposal_id
        self.events.add("proposal.reload")
        return self.proposal

    async def require_pending_current_in_uow(
        self, uow: object, proposal_id: UUID, binding: ActionBinding
    ):
        assert uow is self.uow
        assert proposal_id == self.proposal.proposal_id
        assert binding is self.proposal.validated.binding
        self.events.add("proposal.current")
        return self.proposal


class _Authentication:
    def __init__(self, events: _Events, auth: AuthContext, uow: object) -> None:
        self.events, self.auth, self.uow = events, auth, uow
        self.calls = 0
        self.consumed_context_calls = 0

    async def require_consumed_context_in_uow(
        self, uow: object, grant_id: UUID, binding: ActionBinding
    ):
        assert uow is self.uow
        assert grant_id == self.auth.grant_id
        assert binding is self.auth.binding
        self.consumed_context_calls += 1
        self.events.add("auth.require_consumed")
        return self.auth

    async def consume_in_uow(self, uow: object, grant_id: UUID, binding: ActionBinding):
        assert uow is self.uow
        assert grant_id == self.auth.grant_id
        assert binding is self.auth.binding
        self.calls += 1
        self.events.add("auth.consume")
        return self.auth


class _History:
    def __init__(
        self,
        events: _Events,
        proposal: StagedActionProposal,
        uow: object,
        expected: list[str],
        *,
        auth: AuthContext | None = None,
        claim_id: UUID | None = None,
        receipt_id: UUID | None = None,
        enrollment_id: UUID | None = None,
        deny: str | None = None,
    ) -> None:
        self.events, self.proposal, self.uow = events, proposal, uow
        self.expected = list(expected)
        self.auth = auth
        self.claim_id, self.receipt_id = claim_id, receipt_id
        self.enrollment_id, self.deny = enrollment_id, deny

    def _called(self, operation: str, uow: object, proposal: StagedActionProposal) -> None:
        assert self.expected.pop(0) == operation
        assert uow is self.uow
        assert proposal is self.proposal
        self.events.add(f"history.{operation}")
        if self.deny == operation:
            raise PermissionError(f"history_{operation}_denied")

    async def require_action_request_in_uow(
        self, uow: object, *, proposal: StagedActionProposal
    ) -> None:
        self._called("preflight", uow, proposal)

    async def record_accepted_action_in_uow(
        self,
        uow: object,
        *,
        proposal: StagedActionProposal,
        auth: AuthContext,
        claim_id: UUID | None,
        receipt_id: UUID | None,
        enrollment_id: UUID | None,
    ) -> None:
        self._called("record", uow, proposal)
        assert type(auth) is AuthContext and auth == self.auth
        assert (claim_id, receipt_id, enrollment_id) == (
            self.claim_id,
            self.receipt_id,
            self.enrollment_id,
        )

    async def require_accepted_action_in_uow(
        self,
        uow: object,
        *,
        proposal: StagedActionProposal,
        claim_id: UUID | None,
        receipt_id: UUID | None,
        grant_id: UUID | None = None,
    ) -> None:
        del grant_id
        self._called("require", uow, proposal)
        assert (claim_id, receipt_id) == (self.claim_id, self.receipt_id)

    def assert_done(self) -> None:
        assert self.expected == []


class _Executor:
    def __init__(
        self,
        events: _Events,
        result: LocalActionExecution | PreparedExternalExecution,
        *,
        uow: object,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ) -> None:
        self.events, self.result = events, result
        self.uow, self.proposal, self.auth = uow, proposal, auth
        self.prepare_calls = 0

    async def prepare_in_uow(
        self, uow: object, proposal: ValidatedActionProposal, auth: AuthContext
    ):
        assert uow is self.uow
        assert proposal is self.proposal.validated
        assert type(auth) is AuthContext and auth == self.auth
        self.prepare_calls += 1
        self.events.add("executor.prepare")
        return self.result

    def require_exact_receipt(
        self, proposal: ValidatedActionProposal, receipt: object
    ) -> ActionReceipt:
        assert proposal is self.proposal.validated
        assert type(receipt) is ActionReceipt
        self.events.add("receipt.validate")
        return receipt


class _Receipts:
    def __init__(self, events: _Events, *, existing: ActionReceipt | None = None) -> None:
        self.events, self.existing = events, existing
        self.add_calls = 0

    async def get_optional_by_proposal(self, proposal_id: UUID):
        self.events.add("receipt.get")
        return self.existing

    async def get_by_proposal(self, proposal_id: UUID) -> ActionReceipt:
        self.events.add("receipt.get_required")
        assert type(self.existing) is ActionReceipt
        assert self.existing.proposal_id == proposal_id
        return self.existing

    async def add_or_get_exact(self, receipt: ActionReceipt):
        self.add_calls += 1
        self.events.add("receipt.add")
        return receipt, True


class _ProposalRows:
    def __init__(self, events: _Events) -> None:
        self.events = events
        self.mark_calls = 0

    async def mark_executed(self, proposal_id: UUID, receipt_id: UUID):
        self.mark_calls += 1
        self.events.add("proposal.mark_executed")
        return object()


class _Claims:
    def __init__(self, events: _Events, values: list[ActionExecutionClaim | None]) -> None:
        self.events, self.values = events, list(values)
        self.calls = 0

    async def get_by_proposal(self, proposal_id: UUID):
        self.calls += 1
        self.events.add("claim.get")
        assert self.values
        return self.values.pop(0)


class _Audit:
    def __init__(self, events: _Events) -> None:
        self.events = events
        self.calls = 0

    async def append(self, uow: object, draft: object) -> None:
        self.calls += 1
        self.events.add("audit.append")


class _ReceiptAudits:
    def __init__(self, events: _Events) -> None:
        self.events = events
        self.calls = 0

    def to_audit_draft(self, receipt: ActionReceipt, auth: AuthContext):
        self.calls += 1
        self.events.add("receipt.audit")
        return ("receipt", receipt.receipt_id)


class _ClaimAudits:
    def __init__(self, events: _Events) -> None:
        self.events = events
        self.calls = 0

    def prepared(
        self,
        claim: ActionExecutionClaim,
        proposal: StagedActionProposal,
        auth: AuthContext,
    ):
        self.calls += 1
        self.events.add("claim.audit")
        return ("claim", claim.claim_id)

    def sent(self, *args: object):
        raise AssertionError("unexpected sent audit")

    def ambiguous(self, *args: object):
        raise AssertionError("unexpected ambiguous audit")


class _Uow:
    def __init__(
        self,
        events: _Events,
        *,
        receipt: ActionReceipt | None = None,
        claims: list[ActionExecutionClaim | None] | None = None,
    ) -> None:
        self.events = events
        self.action_receipts = _Receipts(events, existing=receipt)
        self.action_proposals = _ProposalRows(events)
        self.action_execution_claims = _Claims(events, claims or [None])
        self.commit_count = 0

    async def commit(self) -> None:
        self.commit_count += 1
        self.events.add("commit")


class _OpenedUow(AbstractAsyncContextManager[_Uow]):
    def __init__(self, uow: _Uow) -> None:
        self.uow = uow

    async def __aenter__(self) -> _Uow:
        return self.uow

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        return False


class _Scope:
    def __init__(self, uow: _Uow) -> None:
        self.uow = uow

    def open(self) -> _OpenedUow:
        return _OpenedUow(self.uow)


def _coordinator(
    *,
    events: _Events,
    proposal: StagedActionProposal,
    auth: AuthContext,
    executor: _Executor,
    history: AcceptedActionApprovalHistoryPort,
    uow: _Uow,
):
    receipt_audits, claim_audits, audit = (
        _ReceiptAudits(events),
        _ClaimAudits(events),
        _Audit(events),
    )
    authentication = _Authentication(events, auth, uow)
    coordinator = ActionMutationCoordinator(
        proposals=_ProposalService(events, proposal, uow),
        authentication=authentication,
        executor=executor,
        history=history,
        receipt_audits=receipt_audits,
        claim_audits=claim_audits,
        audit=audit,
        mutation_scope=_Scope(uow),
    )
    return coordinator, authentication, receipt_audits, claim_audits, audit


@pytest.mark.asyncio
async def test_initial_history_denial_precedes_consumption_effects_audit_and_commit() -> None:
    events = _Events()
    proposal = _proposal()
    auth = _auth(proposal)
    receipt = _receipt(proposal)
    uow = _Uow(events)
    history = _History(events, proposal, uow, ["preflight"], deny="preflight")
    executor = _Executor(
        events, LocalActionExecution(receipt, None), uow=uow, proposal=proposal, auth=auth
    )
    coordinator, authentication, receipt_audits, claim_audits, audit = _coordinator(
        events=events,
        proposal=proposal,
        auth=auth,
        executor=executor,
        history=history,
        uow=uow,
    )

    with pytest.raises(PermissionError, match="history_preflight_denied"):
        await coordinator.execute(proposal.proposal_id, auth.grant_id)

    assert events.values == ["proposal.reload", "receipt.get", "claim.get", "history.preflight"]
    assert authentication.calls == executor.prepare_calls == 0
    assert uow.action_receipts.add_calls == uow.action_proposals.mark_calls == 0
    assert receipt_audits.calls == claim_audits.calls == audit.calls == uow.commit_count == 0
    history.assert_done()


@pytest.mark.asyncio
async def test_new_local_execution_records_after_storage_and_before_receipt_audit() -> None:
    events = _Events()
    proposal = _proposal()
    auth = _auth(proposal)
    receipt = _receipt(proposal)
    uow = _Uow(events)
    history = _History(
        events,
        proposal,
        uow,
        ["preflight", "record"],
        auth=auth,
        receipt_id=receipt.receipt_id,
    )
    executor = _Executor(
        events, LocalActionExecution(receipt, None), uow=uow, proposal=proposal, auth=auth
    )
    coordinator, authentication, receipt_audits, claim_audits, audit = _coordinator(
        events=events,
        proposal=proposal,
        auth=auth,
        executor=executor,
        history=history,
        uow=uow,
    )

    result = await coordinator.execute_in_uow(uow, proposal.proposal_id, auth.grant_id)

    assert result is receipt
    assert type(result) is ActionReceipt
    assert events.values == [
        "proposal.reload",
        "receipt.get",
        "claim.get",
        "history.preflight",
        "auth.consume",
        "proposal.current",
        "executor.prepare",
        "receipt.add",
        "receipt.validate",
        "proposal.mark_executed",
        "history.record",
        "receipt.audit",
        "audit.append",
    ]
    assert authentication.calls == executor.prepare_calls == 1
    assert uow.action_receipts.add_calls == uow.action_proposals.mark_calls == 1
    assert receipt_audits.calls == audit.calls == 1
    assert claim_audits.calls == uow.commit_count == 0
    history.assert_done()


@pytest.mark.asyncio
async def test_local_record_failure_prevents_audit_return_and_commit() -> None:
    events = _Events()
    proposal = _proposal()
    auth = _auth(proposal)
    receipt = _receipt(proposal)
    uow = _Uow(events)
    history = _History(
        events,
        proposal,
        uow,
        ["preflight", "record"],
        auth=auth,
        receipt_id=receipt.receipt_id,
        deny="record",
    )
    coordinator, _, receipt_audits, claim_audits, audit = _coordinator(
        events=events,
        proposal=proposal,
        auth=auth,
        executor=_Executor(
            events,
            LocalActionExecution(receipt, None),
            uow=uow,
            proposal=proposal,
            auth=auth,
        ),
        history=history,
        uow=uow,
    )

    with pytest.raises(PermissionError, match="history_record_denied"):
        await coordinator.execute(proposal.proposal_id, auth.grant_id)

    assert events.values[-3:] == ["receipt.validate", "proposal.mark_executed", "history.record"]
    assert receipt_audits.calls == claim_audits.calls == audit.calls == uow.commit_count == 0
    history.assert_done()


@pytest.mark.asyncio
@pytest.mark.parametrize("history_case", ("original", "different", "legacy", "corrupt"))
async def test_local_receipt_replay_requires_original_before_fresh_grant_consumption(
    history_case,
) -> None:
    events = _Events()
    pending = history_support._proposal()
    receipt_id = uuid4()
    proposal = replace(pending, status="executed", execution_receipt_id=receipt_id)
    original_auth = history_support._auth(pending)
    receipt = ActionReceipt.model_validate(
        {
            **_receipt(proposal, receipt_id=receipt_id).model_dump(mode="python"),
            "occurred_at": original_auth.consumed_at,
        },
        strict=True,
    )
    auth = original_auth if history_case == "original" else history_support._auth(proposal)
    if history_case != "original":
        assert auth.grant_id != original_auth.grant_id
    uow = _Uow(
        events, receipt=receipt, claims=[None, None] if history_case == "original" else [None]
    )
    request = None if history_case == "legacy" else history_support.evidence_support.request()
    storage = history_support._Storage(uow, request)
    history = AcceptedActionApprovalHistory(
        evidence=storage, commitments=history_support.evidence_support.signer()
    )
    if history_case != "legacy":
        # Genuine production semantic producer creates the exact decision;
        # storage is this existing unit-only scripted port, not a SQL claim.
        await history.record_accepted_action_in_uow(
            uow,
            proposal=pending,
            auth=original_auth,
            claim_id=None,
            receipt_id=receipt_id,
            enrollment_id=None,
        )
        assert len(storage.writes) == 1
        original = storage.writes[0]
        assert original.grant_id == original_auth.grant_id
        storage.original = original
        if history_case == "corrupt":
            # Still a shape-valid decision, but the authenticated workflow
            # locator no longer matches this exact receipt.
            storage.original = replace(original, receipt_id=uuid4())
    retained_original, retained_writes = storage.original, tuple(storage.writes)
    executor = _Executor(
        events,
        LocalActionExecution(_receipt(proposal), None),
        uow=uow,
        proposal=proposal,
        auth=auth,
    )
    coordinator, authentication, receipt_audits, claim_audits, audit = _coordinator(
        events=events,
        proposal=proposal,
        auth=auth,
        executor=executor,
        history=history,
        uow=uow,
    )

    if history_case == "corrupt":
        with pytest.raises(PermissionError, match="^approval_original_decision_mismatch$"):
            await coordinator.execute_in_uow(uow, proposal.proposal_id, auth.grant_id)
    else:
        result = await coordinator.execute_in_uow(uow, proposal.proposal_id, auth.grant_id)
        assert result is receipt

    prefix = ["proposal.reload", "receipt.get", "receipt.validate", "claim.get"]
    if history_case == "original":
        assert events.values == prefix + [
            "proposal.reload",
            "receipt.get_required",
            "receipt.validate",
            "claim.get",
        ]
        assert storage.calls == ["initial", "pair", "pair"]
        assert authentication.calls == 0
    elif history_case in {"different", "legacy"}:
        assert events.values == prefix + ["auth.consume"]
        assert storage.calls == (["pair"] if history_case == "legacy" else ["initial", "pair"])
        assert authentication.calls == 1
    else:
        assert events.values == prefix
        assert storage.calls == ["initial", "pair"]
        assert authentication.calls == 0
    assert uow.action_execution_claims.values == []
    assert storage.original is retained_original and tuple(storage.writes) == retained_writes
    assert executor.prepare_calls == 0
    assert receipt_audits.calls == claim_audits.calls == audit.calls == 0
    assert uow.action_receipts.add_calls == uow.action_proposals.mark_calls == uow.commit_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["pending", "sent", "ambiguous"])
@pytest.mark.parametrize("denied", [False, True])
async def test_retained_external_claim_requires_original_before_return_without_new_effects(
    state: Literal["pending", "sent", "ambiguous"], denied: bool
) -> None:
    events = _Events()
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(proposal, auth.grant_id, state=state)
    uow = _Uow(events, claims=[claim])
    history = _History(
        events,
        proposal,
        uow,
        ["require"],
        claim_id=claim.claim_id,
        deny="require" if denied else None,
    )
    executor = _Executor(
        events,
        LocalActionExecution(_receipt(proposal), None),
        uow=uow,
        proposal=proposal,
        auth=auth,
    )
    coordinator, authentication, receipt_audits, claim_audits, audit = _coordinator(
        events=events,
        proposal=proposal,
        auth=auth,
        executor=executor,
        history=history,
        uow=uow,
    )

    if denied:
        with pytest.raises(PermissionError, match="history_require_denied"):
            await coordinator.execute_in_uow(uow, proposal.proposal_id, auth.grant_id)
    else:
        result = await coordinator.execute_in_uow(uow, proposal.proposal_id, auth.grant_id)
        assert result == PreparedExternalExecution(
            claim_id=claim.claim_id,
            proposal_id=claim.proposal_id,
            provider_name=claim.provider_name,
            claim_created=False,
        )

    expected_events = ["proposal.reload", "receipt.get", "claim.get", "history.require"]
    if not denied:
        expected_events += ["auth.require_consumed", "proposal.current"]
    assert events.values == expected_events
    assert authentication.consumed_context_calls == (0 if denied else 1)
    assert authentication.calls == executor.prepare_calls == 0
    assert uow.action_receipts.add_calls == uow.action_proposals.mark_calls == 0
    assert receipt_audits.calls == claim_audits.calls == audit.calls == uow.commit_count == 0
    history.assert_done()


@pytest.mark.asyncio
async def test_new_external_claim_records_original_auth_before_prepared_audit() -> None:
    events = _Events()
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(proposal, auth.grant_id)
    prepared = PreparedExternalExecution(
        claim_id=claim.claim_id,
        proposal_id=claim.proposal_id,
        provider_name=claim.provider_name,
        claim_created=True,
    )
    uow = _Uow(events, claims=[None, claim])
    history = _History(
        events,
        proposal,
        uow,
        ["preflight", "record"],
        auth=auth,
        claim_id=claim.claim_id,
        receipt_id=None,
        enrollment_id=None,
    )
    executor = _Executor(events, prepared, uow=uow, proposal=proposal, auth=auth)
    coordinator, authentication, receipt_audits, claim_audits, audit = _coordinator(
        events=events,
        proposal=proposal,
        auth=auth,
        executor=executor,
        history=history,
        uow=uow,
    )

    result = await coordinator.execute_in_uow(uow, proposal.proposal_id, auth.grant_id)

    assert result is prepared
    assert events.values == [
        "proposal.reload",
        "receipt.get",
        "claim.get",
        "history.preflight",
        "auth.consume",
        "proposal.current",
        "executor.prepare",
        "claim.get",
        "history.record",
        "claim.audit",
        "audit.append",
    ]
    assert authentication.calls == executor.prepare_calls == claim_audits.calls == audit.calls == 1
    assert receipt_audits.calls == 0
    assert uow.action_receipts.add_calls == uow.action_proposals.mark_calls == uow.commit_count == 0
    history.assert_done()
