from __future__ import annotations

from datetime import UTC, datetime
from typing import cast
from uuid import uuid4

import pytest
import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    TimerCreateActionDraft,
    TimerTargetActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.domain.timer import TimerCancel, TimerCreate, TimerView
from tuntun_core.services.actions.parameter_binding import (
    timer_create_parameters,
    timer_target_parameters,
)
from tuntun_core.services.actions.providers.timer import (
    TimerActionCommandMapper,
    TimerLocalActionProvider,
)
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol

NOW = datetime(2026, 9, 4, tzinfo=UTC)
KEY = b"k" * 32
KEY_ID = "timer-provider-test-v1"


class _TimerServiceSpy:
    def __init__(self) -> None:
        self.calls: list[
            tuple[str, AsyncUnitOfWorkProtocol, TimerCreate | TimerCancel, AuthContext]
        ] = []

    async def create_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: TimerCreate,
        auth: AuthContext,
    ) -> TimerView:
        self.calls.append(("create", uow, request, auth))
        return cast(TimerView, object())

    async def cancel_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        request: TimerCancel,
        auth: AuthContext,
    ) -> TimerView:
        self.calls.append(("cancel", uow, request, auth))
        return cast(TimerView, object())


class _ReceiptFactory:
    def __init__(self) -> None:
        self.calls: list[tuple[ValidatedActionProposal, str]] = []

    def executed(
        self,
        proposal: ValidatedActionProposal,
        *,
        provider_name: str,
    ) -> ActionReceipt:
        self.calls.append((proposal, provider_name))
        return ActionReceipt(
            receipt_id=uuid4(),
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code=f"{provider_name}_executed",
            occurred_at=NOW,
        )


def _binding(
    draft: TimerCreateActionDraft | TimerTargetActionDraft,
) -> ActionBinding:
    return ActionBinding(
        household_id=uuid4(),
        proposal_id=draft.proposal_id,
        turn_id=uuid4(),
        idempotency_key=draft.idempotency_key,
        action_name=draft.action_name,
        resource_type=draft.resource_type,
        resource_id=draft.resource_id,
        parameter_commitment=draft.parameters_commitment,
        policy_version="phase1-test-v1",
        session_id=uuid4(),
        subject_id=uuid4(),
    )


def _proposal(action_name: str) -> ValidatedActionProposal:
    timer_id = uuid4()
    idempotency_key = uuid4()
    if action_name == "timer.create":
        parameters = {"duration_seconds": 90, "label": "tea"}
        commitment = commit_private(
            KEY,
            KEY_ID,
            "action.parameters",
            rfc8785.dumps(cast(Rfc8785Value, parameters)),
        )
        draft: TimerCreateActionDraft | TimerTargetActionDraft = TimerCreateActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            resource_type="timer",
            resource_id=timer_id,
            parameters_commitment=commitment,
            uncertainty_micros=1_000,
            expires_at=NOW.replace(year=2027),
            idempotency_key=idempotency_key,
            action_name="timer.create",
            duration_seconds=90,
            label="tea",
        )
    elif action_name == "timer.cancel":
        parameters = timer_target_parameters(timer_id, idempotency_key)
        commitment = commit_private(
            KEY,
            KEY_ID,
            "action.parameters",
            rfc8785.dumps(cast(Rfc8785Value, parameters)),
        )
        draft = TimerTargetActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            resource_type="timer",
            resource_id=timer_id,
            parameters_commitment=commitment,
            uncertainty_micros=1_000,
            expires_at=NOW.replace(year=2027),
            idempotency_key=idempotency_key,
            action_name="timer.cancel",
            timer_id=timer_id,
        )
    else:
        raise AssertionError("unsupported test action")
    binding = _binding(draft)
    return ValidatedActionProposal(
        draft=draft,
        binding=binding,
        resource_scope=f"timer:{timer_id}",
        required_assurance="confirmed",
    )


def _auth(proposal: ValidatedActionProposal) -> AuthContext:
    return AuthContext(
        grant_id=uuid4(),
        subject_id=proposal.binding.subject_id,
        binding=proposal.binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=NOW,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("action_name", ("timer.create", "timer.cancel"))
async def test_timer_provider_maps_complete_command_in_caller_uow(
    action_name: str,
) -> None:
    proposal = _proposal(action_name)
    auth = _auth(proposal)
    timers = _TimerServiceSpy()
    receipts = _ReceiptFactory()
    provider = TimerLocalActionProvider(timers, TimerActionCommandMapper(), receipts)
    uow = cast(AsyncUnitOfWorkProtocol, object())

    receipt = await provider.execute_in_uow(uow, proposal, auth)

    assert provider.provider_name == "timer"
    assert provider.action_names == frozenset({"timer.create", "timer.cancel"})
    assert receipt.proposal_id == proposal.draft.proposal_id
    assert receipts.calls == [(proposal, "timer")]
    operation, called_uow, command, called_auth = timers.calls[0]
    assert operation == action_name.removeprefix("timer.")
    assert called_uow is uow
    assert called_auth is auth
    assert command.household_id == proposal.binding.household_id
    assert command.session_id == proposal.binding.session_id
    assert command.subject_id == proposal.binding.subject_id
    assert command.timer_id == proposal.draft.resource_id
    assert command.idempotency_key == proposal.binding.idempotency_key
    if type(command) is TimerCreate:
        assert timer_create_parameters(command) == {"duration_seconds": 90, "label": "tea"}
    else:
        assert type(command) is TimerCancel


@pytest.mark.asyncio
async def test_timer_provider_rejects_operation_substitution_before_any_domain_call() -> None:
    proposal = _proposal("timer.create")
    invalid_draft = proposal.draft.model_copy(update={"action_name": "timer.cancel"})
    invalid = proposal.model_copy(update={"draft": invalid_draft})
    timers = _TimerServiceSpy()
    receipts = _ReceiptFactory()
    provider = TimerLocalActionProvider(timers, TimerActionCommandMapper(), receipts)

    with pytest.raises(PermissionError, match="action_provider_operation_mismatch"):
        await provider.execute_in_uow(
            cast(AsyncUnitOfWorkProtocol, object()), invalid, _auth(proposal)
        )

    assert timers.calls == []
    assert receipts.calls == []


@pytest.mark.asyncio
async def test_timer_provider_rejects_invalid_closed_draft_before_any_domain_call() -> None:
    proposal = _proposal("timer.create")
    invalid_draft = proposal.draft.model_copy(update={"duration_seconds": 0})
    invalid = proposal.model_copy(update={"draft": invalid_draft})
    timers = _TimerServiceSpy()
    receipts = _ReceiptFactory()
    provider = TimerLocalActionProvider(timers, TimerActionCommandMapper(), receipts)

    with pytest.raises(PermissionError, match="action_provider_operation_mismatch"):
        await provider.execute_in_uow(
            cast(AsyncUnitOfWorkProtocol, object()), invalid, _auth(proposal)
        )

    assert timers.calls == []
    assert receipts.calls == []
