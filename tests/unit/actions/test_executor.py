from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import uuid4

import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthContext,
    PolicyDecision,
    PolicyEffect,
)
from tuntun_core.services.actions.executor import ActionExecutor
from tuntun_core.services.actions.provider_registry import ActionProviderRegistration
from tuntun_core.services.actions.receipts import ActionReceiptValidator

_NOW = datetime(2026, 9, 4, 20, 0, tzinfo=UTC)


def _proposal() -> ValidatedActionProposal:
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
    return ValidatedActionProposal(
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


def _auth(proposal: ValidatedActionProposal) -> AuthContext:
    return AuthContext(
        grant_id=uuid4(),
        subject_id=proposal.binding.subject_id,
        binding=proposal.binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=_NOW,
    )


def _decision(
    effect: PolicyEffect,
    *,
    required: AssuranceLevel | None = None,
) -> PolicyDecision:
    return PolicyDecision(
        effect=effect,
        reason_code="insufficient_assurance" if effect is PolicyEffect.STEP_UP else "policy_allow",
        policy_version="phase1-v1",
        required_assurance=required,
        expires_at=_NOW + timedelta(seconds=60),
    )


class _Clock:
    def now(self) -> datetime:
        return _NOW


class _PolicyRequests:
    def __init__(self) -> None:
        self.calls: list[tuple[ValidatedActionProposal, AuthContext]] = []

    def build(self, proposal: ValidatedActionProposal, auth: AuthContext) -> object:
        self.calls.append((proposal, auth))
        return object()


class _Policy:
    def __init__(self, decision: PolicyDecision) -> None:
        self.decision = decision
        self.calls: list[tuple[object, object]] = []

    async def decide_in_uow(self, uow: object, request: object) -> PolicyDecision:
        self.calls.append((uow, request))
        return self.decision


class _Providers:
    def __init__(self, registration: ActionProviderRegistration | None = None) -> None:
        self.registration = registration
        self.lookups: list[str] = []

    def get(self, action_name: str) -> ActionProviderRegistration:
        self.lookups.append(action_name)
        if self.registration is None:
            raise AssertionError("provider lookup was not expected")
        return self.registration


@dataclass
class _LocalProvider:
    receipt: ActionReceipt
    provider_name: str = "timer_local"
    action_names: frozenset[str] = frozenset({"timer.create"})

    def __post_init__(self) -> None:
        self.calls: list[tuple[object, ValidatedActionProposal, AuthContext]] = []

    async def execute_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt:
        self.calls.append((uow, proposal, auth))
        return self.receipt


def _receipt(
    proposal: ValidatedActionProposal,
    *,
    outcome: Literal["executed", "denied", "duplicate", "failed"] = "executed",
) -> ActionReceipt:
    return ActionReceipt(
        receipt_id=uuid4(),
        proposal_id=proposal.draft.proposal_id,
        household_id=proposal.binding.household_id,
        action_name=proposal.draft.action_name,
        resource_scope=proposal.resource_scope,
        resource_id=proposal.draft.resource_id,
        idempotency_key=proposal.draft.idempotency_key,
        outcome=outcome,
        reason_code="ok",
        occurred_at=_NOW,
    )


@pytest.mark.asyncio
async def test_action_executor_denies_step_up_before_provider_lookup() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    policy = _Policy(
        _decision(PolicyEffect.STEP_UP, required=AssuranceLevel.PIN_VERIFIED)
    )
    providers = _Providers()
    executor = ActionExecutor(
        policy=policy,
        policy_requests=_PolicyRequests(),
        providers=providers,
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    with pytest.raises(PermissionError, match="pin_verified_assurance_required"):
        await executor.prepare_in_uow(object(), proposal, auth)

    assert providers.lookups == []


@pytest.mark.asyncio
async def test_action_executor_runs_local_provider_in_exact_caller_uow() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    receipt = _receipt(proposal)
    provider = _LocalProvider(receipt)
    registration = ActionProviderRegistration(
        action_name="timer.create",
        effect_kind="database_local",
        replay_policy="not_applicable",
        provider_name=provider.provider_name,
        provider=provider,
    )
    uow = object()
    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=_Providers(registration),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    assert await executor.prepare_in_uow(uow, proposal, auth) == receipt
    assert provider.calls == [(uow, proposal, auth)]


@pytest.mark.asyncio
async def test_action_executor_rejects_non_success_local_receipt() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    provider = _LocalProvider(_receipt(proposal, outcome="failed"))
    registration = ActionProviderRegistration(
        action_name="timer.create",
        effect_kind="database_local",
        replay_policy="not_applicable",
        provider_name=provider.provider_name,
        provider=provider,
    )
    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=_Providers(registration),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    with pytest.raises(PermissionError, match="action_receipt_mismatch"):
        await executor.prepare_in_uow(object(), proposal, auth)
