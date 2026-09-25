from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    DiagnosticActionDraft,
    IdentityActionDraft,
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
from tuntun_core.services.actions import executor as executor_module
from tuntun_core.services.actions.claims import ActionExecutionClaim
from tuntun_core.services.actions.executor import (
    ActionExecutionLocks,
    ActionExecutor,
    PreparedExternalExecution,
)
from tuntun_core.services.actions.local_execution import LocalActionExecution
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


def _external_proposal() -> ValidatedActionProposal:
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
    return ValidatedActionProposal(
        draft=draft,
        binding=ActionBinding(
            household_id=household_id,
            proposal_id=proposal_id,
            turn_id=uuid4(),
            idempotency_key=idempotency_key,
            action_name="reachy.gesture_test",
            resource_type="reachy",
            resource_id=resource_id,
            parameter_commitment=commitment,
            policy_version="phase1-v1",
            session_id=uuid4(),
            subject_id=subject_id,
        ),
        resource_scope=f"reachy:{resource_id}",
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
class _ExternalProvider:
    provider_name: str = "reachy_external"
    action_names: frozenset[str] = frozenset({"reachy.gesture_test"})

    def __post_init__(self) -> None:
        self.calls: list[tuple[ValidatedActionProposal, AuthContext]] = []

    async def execute(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt:
        self.calls.append((proposal, auth))
        return _receipt(proposal)


class _RecoveringExternalProvider(_ExternalProvider):
    def __post_init__(self) -> None:
        super().__post_init__()
        self.recoveries: list[tuple[object, ValidatedActionProposal, AuthContext]] = []

    async def recover_receipt_after_authority_loss_in_uow(
        self,
        uow: object,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
        claim: ActionExecutionClaim,
    ) -> ActionReceipt:
        self.recoveries.append((uow, proposal, auth))
        assert claim.proposal_id == proposal.draft.proposal_id
        return _receipt(proposal)


class _Claims:
    def __init__(self, claim: ActionExecutionClaim | None = None) -> None:
        self.current = claim
        self.lookup_calls: list[UUID] = []
        self.claim_calls: list[dict[str, object]] = []

    async def get_by_proposal(self, proposal_id: UUID) -> ActionExecutionClaim | None:
        self.lookup_calls.append(proposal_id)
        return self.current

    async def claim(self, **values: object) -> tuple[ActionExecutionClaim, bool]:
        self.claim_calls.append(values)
        if self.current is None:
            self.current = ActionExecutionClaim(
                claim_id=uuid4(),
                proposal_id=values["proposal_id"],
                grant_id=values["grant_id"],
                provider_name=values["provider_name"],
                state="pending",
                receipt_id=None,
                created_at=values["now"],
                sent_at=None,
                finished_at=None,
            )
        return self.current, True


class _BadCreatedClaims(_Claims):
    async def claim(self, **values: object) -> tuple[ActionExecutionClaim, bool]:
        claim, _created = await super().claim(**values)
        return claim, cast(Any, "yes")


@dataclass
class _ExternalUow:
    action_execution_claims: _Claims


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
async def test_action_execution_locks_validate_exact_keys_and_cleanup_after_errors() -> None:
    locks = ActionExecutionLocks()

    with pytest.raises(TypeError, match="action execution lock key must be an exact UUID"):
        async with locks.for_key(cast(Any, "not-a-uuid")):
            pass

    key = uuid4()
    with pytest.raises(RuntimeError, match="synthetic lock body failure"):
        async with locks.for_key(key):
            raise RuntimeError("synthetic lock body failure")

    assert locks._entries == {}
    async with locks.for_key(key):
        assert key in locks._entries
    assert locks._entries == {}


def test_prepared_external_execution_validates_exact_contract_shape() -> None:
    with pytest.raises(
        TypeError,
        match="prepared external execution identifiers must be exact UUID values",
    ):
        PreparedExternalExecution(cast(Any, "bad-claim"), uuid4(), "reachy_external", False)
    with pytest.raises(ValueError, match="prepared external execution provider name is invalid"):
        PreparedExternalExecution(uuid4(), uuid4(), "", False)
    with pytest.raises(
        TypeError,
        match="prepared external execution creation flag must be an exact bool",
    ):
        PreparedExternalExecution(uuid4(), uuid4(), "reachy_external", cast(Any, 1))


def test_require_exact_auth_context_rejects_tampered_or_non_exact_values() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    assert auth.grant_id is not None

    assert (
        executor_module._require_exact_auth_context(
            auth,
            grant_id=auth.grant_id,
            binding=proposal.binding,
        )
        == auth
    )
    with pytest.raises(PermissionError, match="auth_context_mismatch"):
        executor_module._require_exact_auth_context(
            object(),
            grant_id=auth.grant_id,
            binding=proposal.binding,
        )
    with pytest.raises(PermissionError, match="auth_context_mismatch"):
        executor_module._require_exact_auth_context(
            auth.model_copy(update={"grant_id": uuid4()}),
            grant_id=auth.grant_id,
            binding=proposal.binding,
        )
    with pytest.raises(PermissionError, match="auth_context_mismatch"):
        executor_module._require_exact_auth_context(
            auth,
            grant_id=auth.grant_id,
            binding=proposal.binding.model_copy(update={"policy_version": "phase1-v2"}),
        )


@pytest.mark.asyncio
async def test_action_executor_rejects_invalid_prepare_inputs_and_provider_shapes() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    policy = _Policy(_decision(PolicyEffect.ALLOW))

    executor = ActionExecutor(
        policy=policy,
        policy_requests=_PolicyRequests(),
        providers=_Providers(
            ActionProviderRegistration(
                action_name="timer.create",
                effect_kind="database_local",
                replay_policy="not_applicable",
                provider_name="timer_local",
                provider=object(),
            )
        ),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )
    with pytest.raises(PermissionError, match="validated_action_and_auth_required"):
        await executor.prepare_in_uow(object(), cast(Any, object()), auth)
    with pytest.raises(PermissionError, match="action_provider_not_registered"):
        await executor.prepare_in_uow(object(), proposal, auth)

    executor = ActionExecutor(
        policy=policy,
        policy_requests=_PolicyRequests(),
        providers=_Providers(
            ActionProviderRegistration(
                action_name="timer.create",
                effect_kind=cast(Any, "network_local"),
                replay_policy="not_applicable",
                provider_name="timer_local",
                provider=object(),
            )
        ),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )
    with pytest.raises(PermissionError, match="action_provider_registration_changed"):
        await executor.prepare_in_uow(object(), proposal, auth)


@pytest.mark.asyncio
async def test_action_executor_receipt_and_completion_guards_validate_exact_inputs() -> None:
    proposal = _external_proposal()
    auth = _auth(proposal)
    provider = _ExternalProvider()
    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=_Providers(
            ActionProviderRegistration(
                action_name="reachy.gesture_test",
                effect_kind="external_post_commit",
                replay_policy=cast(Any, "not_applicable"),
                provider_name=provider.provider_name,
                provider=provider,
            )
        ),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    with pytest.raises(PermissionError, match="validated_action_and_auth_required"):
        executor.require_exact_receipt(cast(Any, object()), _receipt(proposal))
    with pytest.raises(PermissionError, match="validated_action_and_auth_required"):
        await executor.require_external_completion_in_uow(
            object(),
            proposal,
            auth,
            cast(Any, object()),
        )
    with pytest.raises(PermissionError, match="action_provider_registration_changed"):
        await executor.require_external_completion_in_uow(
            object(),
            proposal,
            auth,
            provider.provider_name,
        )


@pytest.mark.asyncio
async def test_action_executor_recovers_authority_lost_receipt_only_for_exact_claims() -> None:
    proposal = _external_proposal()
    auth = _auth(proposal)
    assert auth.grant_id is not None
    claim = ActionExecutionClaim(
        claim_id=uuid4(),
        proposal_id=proposal.draft.proposal_id,
        grant_id=auth.grant_id,
        provider_name="reachy_external",
        state="sent",
        receipt_id=None,
        created_at=_NOW - timedelta(seconds=2),
        sent_at=_NOW - timedelta(seconds=1),
        finished_at=None,
    )
    provider = _RecoveringExternalProvider()
    uow = object()
    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=_Providers(
            ActionProviderRegistration(
                action_name="reachy.gesture_test",
                effect_kind="external_post_commit",
                replay_policy="idempotent_resume",
                provider_name=provider.provider_name,
                provider=provider,
            )
        ),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    receipt = await executor.recover_external_receipt_after_authority_loss_in_uow(
        uow,
        proposal,
        auth,
        claim,
    )

    assert receipt.proposal_id == proposal.draft.proposal_id
    assert provider.recoveries == [(uow, proposal, auth)]
    with pytest.raises(PermissionError, match="current_subject_authority_required"):
        await executor.recover_external_receipt_after_authority_loss_in_uow(
            uow,
            cast(Any, object()),
            auth,
            claim,
        )

    bad_provider = _RecoveringExternalProvider(provider_name="reachy_recovery_alt")
    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=_Providers(
            ActionProviderRegistration(
                action_name="reachy.gesture_test",
                effect_kind="external_post_commit",
                replay_policy="idempotent_resume",
                provider_name=bad_provider.provider_name,
                provider=bad_provider,
            )
        ),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )
    with pytest.raises(PermissionError, match="current_subject_authority_required"):
        await executor.recover_external_receipt_after_authority_loss_in_uow(
            uow,
            proposal,
            auth,
            claim,
        )


@pytest.mark.asyncio
async def test_action_executor_policy_and_external_claim_guards_fail_closed() -> None:
    proposal = _external_proposal()
    auth = _auth(proposal)
    assert auth.grant_id is not None
    provider = _ExternalProvider()
    registration = ActionProviderRegistration(
        action_name="reachy.gesture_test",
        effect_kind="external_post_commit",
        replay_policy="deny",
        provider_name=provider.provider_name,
        provider=provider,
    )

    for decision, expected in (
        (cast(Any, object()), "invalid_policy_decision"),
        (
            _decision(PolicyEffect.ALLOW).model_copy(update={"policy_version": "phase1-v2"}),
            "policy_version_changed",
        ),
        (
            _decision(PolicyEffect.ALLOW).model_copy(update={"expires_at": _NOW}),
            "policy_decision_expired",
        ),
        (_decision(PolicyEffect.DENY), "policy_allow"),
    ):
        executor = ActionExecutor(
            policy=_Policy(decision),
            policy_requests=_PolicyRequests(),
            providers=_Providers(registration),
            receipt_validator=ActionReceiptValidator(),
            clock=_Clock(),
        )
        with pytest.raises(PermissionError, match=expected):
            await executor.prepare_in_uow(_ExternalUow(_Claims()), proposal, auth)

    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=_Providers(registration),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )
    with pytest.raises(PermissionError, match="external_action_grant_required"):
        await executor.prepare_in_uow(
            _ExternalUow(_Claims()),
            proposal,
            auth.model_copy(update={"grant_id": None}),
        )
    with pytest.raises(PermissionError, match="action_execution_claim_repository_required"):
        await executor.prepare_in_uow(object(), proposal, auth)

    for claim, expected in (
        (
            ActionExecutionClaim(
                claim_id=uuid4(),
                proposal_id=uuid4(),
                grant_id=auth.grant_id,
                provider_name=provider.provider_name,
                state="pending",
                receipt_id=None,
                created_at=_NOW,
                sent_at=None,
                finished_at=None,
            ),
            "action_execution_claim_conflict",
        ),
        (
            ActionExecutionClaim(
                claim_id=uuid4(),
                proposal_id=proposal.draft.proposal_id,
                grant_id=auth.grant_id,
                provider_name=provider.provider_name,
                state="succeeded",
                receipt_id=uuid4(),
                created_at=_NOW,
                sent_at=_NOW,
                finished_at=_NOW,
            ),
            "action_execution_claim_state_invalid",
        ),
        (
            ActionExecutionClaim(
                claim_id=uuid4(),
                proposal_id=proposal.draft.proposal_id,
                grant_id=uuid4(),
                provider_name=provider.provider_name,
                state="pending",
                receipt_id=None,
                created_at=_NOW,
                sent_at=None,
                finished_at=None,
            ),
            "action_execution_claim_conflict",
        ),
    ):
        with pytest.raises(PermissionError, match=expected):
            await executor.prepare_in_uow(_ExternalUow(_Claims(claim)), proposal, auth)

    assert provider.calls == []


@pytest.mark.asyncio
async def test_action_executor_denies_step_up_before_provider_lookup() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    policy = _Policy(_decision(PolicyEffect.STEP_UP, required=AssuranceLevel.PIN_VERIFIED))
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
@pytest.mark.parametrize(
    ("assurance", "assurance_source"),
    (
        (AssuranceLevel.CONFIRMED, "explicit_confirmation"),
        (AssuranceLevel.RECOVERY_VERIFIED, "recovery"),
    ),
)
async def test_action_executor_proposal_floor_cannot_be_bypassed_by_allow_policy(
    assurance: AssuranceLevel,
    assurance_source: str,
) -> None:
    original = _proposal()
    proposal = original.model_copy(update={"required_assurance": "passkey_verified"})
    auth = _auth(proposal).model_copy(
        update={"assurance": assurance, "assurance_source": assurance_source}
    )
    providers = _Providers()
    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=providers,
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    with pytest.raises(PermissionError, match="passkey_verified_assurance_required"):
        await executor.prepare_in_uow(object(), proposal, auth)

    assert providers.lookups == []


@pytest.mark.asyncio
async def test_action_executor_rejects_constructed_invalid_proposal_floor() -> None:
    original = _proposal()
    proposal = original.model_copy(update={"required_assurance": "biometric"})
    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=_Providers(),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    with pytest.raises(PermissionError, match="invalid_proposal_required_assurance"):
        await executor.prepare_in_uow(object(), proposal, _auth(proposal))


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

    assert await executor.prepare_in_uow(uow, proposal, auth) == LocalActionExecution(receipt, None)
    assert provider.calls == [(uow, proposal, auth)]


@pytest.mark.asyncio
@pytest.mark.parametrize("identity", [False, True])
@pytest.mark.parametrize("shape", ["valid", "missing", "unexpected", "bad_receipt"])
async def test_local_carrier_preserves_only_exact_allowed_enrollment_shape(identity, shape):
    proposal = _proposal()
    if identity:
        target = uuid4()
        base = proposal.draft
        draft = IdentityActionDraft(
            proposal_id=base.proposal_id,
            schema_version="1.0",
            action_name="identity.enroll",
            resource_type="identity",
            resource_id=target,
            parameters_commitment=base.parameters_commitment,
            uncertainty_micros=0,
            expires_at=base.expires_at,
            idempotency_key=base.idempotency_key,
            subject_id=target,
            modality="face",
            expected_profile_version=1,
            expected_consent_receipt_id=uuid4(),
            reenrollment_days=30,
        )
        proposal = ValidatedActionProposal(
            draft=draft,
            binding=proposal.binding.model_copy(
                update={
                    "action_name": draft.action_name,
                    "resource_type": "identity",
                    "resource_id": target,
                }
            ),
            resource_scope=f"identity:{target}",
            required_assurance="confirmed",
        )
    receipt = _receipt(proposal)
    enrollment = uuid4() if identity else None
    if shape == "missing":
        result = receipt
    else:
        if shape == "unexpected":
            enrollment = "not-a-uuid" if identity else uuid4()
        result = LocalActionExecution(receipt, None)
        object.__setattr__(result, "enrollment_id", enrollment)
        if shape == "bad_receipt":
            object.__setattr__(
                result, "receipt", receipt.model_copy(update={"proposal_id": uuid4()})
            )
    provider = _LocalProvider(result, action_names=frozenset({proposal.draft.action_name}))
    registration = ActionProviderRegistration(
        action_name=proposal.draft.action_name,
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
    if shape in {"unexpected", "bad_receipt"} or (identity and shape == "missing"):
        with pytest.raises((PermissionError, ValueError, TypeError)):
            await executor.prepare_in_uow(object(), proposal, _auth(proposal))
    else:
        actual = await executor.prepare_in_uow(object(), proposal, _auth(proposal))
        assert type(actual) is LocalActionExecution
        assert actual.receipt == receipt and actual.enrollment_id == enrollment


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


@pytest.mark.asyncio
async def test_action_executor_prepares_external_claim_without_provider_io() -> None:
    proposal = _external_proposal()
    auth = _auth(proposal)
    provider = _ExternalProvider()
    claims = _Claims()
    registration = ActionProviderRegistration(
        action_name="reachy.gesture_test",
        effect_kind="external_post_commit",
        replay_policy="deny",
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

    result = await executor.prepare_in_uow(_ExternalUow(claims), proposal, auth)

    assert type(result) is PreparedExternalExecution
    assert result.proposal_id == proposal.draft.proposal_id
    assert result.provider_name == provider.provider_name
    assert result.claim_created is True
    assert claims.lookup_calls == [proposal.draft.proposal_id]
    assert claims.claim_calls == [
        {
            "proposal_id": proposal.draft.proposal_id,
            "grant_id": auth.grant_id,
            "provider_name": provider.provider_name,
            "now": _NOW,
        }
    ]
    assert provider.calls == []


@pytest.mark.asyncio
async def test_action_executor_rejects_malformed_external_claim_state_before_io() -> None:
    proposal = _external_proposal()
    auth = _auth(proposal)
    provider = _ExternalProvider()
    registration = ActionProviderRegistration(
        action_name="reachy.gesture_test",
        effect_kind="external_post_commit",
        replay_policy="deny",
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

    with pytest.raises(PermissionError, match="action_execution_claim_state_invalid"):
        await executor.prepare_in_uow(_ExternalUow(_Claims(cast(Any, object()))), proposal, auth)

    assert provider.calls == []


@pytest.mark.asyncio
async def test_action_executor_rejects_claim_creation_contract_drift_before_io() -> None:
    proposal = _external_proposal()
    auth = _auth(proposal)
    provider = _ExternalProvider()
    claims = _BadCreatedClaims()
    registration = ActionProviderRegistration(
        action_name="reachy.gesture_test",
        effect_kind="external_post_commit",
        replay_policy="deny",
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

    with pytest.raises(PermissionError, match="action_execution_claim_state_invalid"):
        await executor.prepare_in_uow(_ExternalUow(claims), proposal, auth)

    assert provider.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ("sent", "ambiguous"))
async def test_action_executor_never_reuses_uncertain_external_claim_in_prepare(
    state: Literal["sent", "ambiguous"],
) -> None:
    proposal = _external_proposal()
    auth = _auth(proposal)
    provider = _ExternalProvider()
    claim = ActionExecutionClaim(
        claim_id=uuid4(),
        proposal_id=proposal.draft.proposal_id,
        grant_id=uuid4(),
        provider_name=provider.provider_name,
        state=state,
        receipt_id=None,
        created_at=_NOW - timedelta(seconds=2),
        sent_at=_NOW - timedelta(seconds=1),
        finished_at=_NOW if state == "ambiguous" else None,
    )
    claims = _Claims(claim)
    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=_Providers(
            ActionProviderRegistration(
                action_name="reachy.gesture_test",
                effect_kind="external_post_commit",
                replay_policy="idempotent_resume",
                provider_name=provider.provider_name,
                provider=provider,
            )
        ),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    with pytest.raises(
        PermissionError,
        match="execution_ambiguous_requires_reconciliation",
    ):
        await executor.prepare_in_uow(_ExternalUow(claims), proposal, auth)

    assert claims.claim_calls == []
    assert provider.calls == []


@pytest.mark.asyncio
async def test_external_completion_rechecks_current_policy_and_exact_provider() -> None:
    proposal = _external_proposal()
    auth = _auth(proposal)
    provider = _ExternalProvider()
    registration = ActionProviderRegistration(
        action_name="reachy.gesture_test",
        effect_kind="external_post_commit",
        replay_policy="deny",
        provider_name=provider.provider_name,
        provider=provider,
    )
    policy = _Policy(_decision(PolicyEffect.ALLOW))
    requests = _PolicyRequests()
    uow = object()
    executor = ActionExecutor(
        policy=policy,
        policy_requests=requests,
        providers=_Providers(registration),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    result = await executor.require_external_completion_in_uow(
        uow,
        proposal,
        auth,
        provider.provider_name,
    )

    assert result is registration
    assert requests.calls == [(proposal, auth)]
    assert len(policy.calls) == 1
    assert policy.calls[0][0] is uow
    assert provider.calls == []


@pytest.mark.asyncio
async def test_external_completion_rechecks_proposal_assurance_floor() -> None:
    original = _external_proposal()
    proposal = original.model_copy(update={"required_assurance": "passkey_verified"})
    auth = _auth(proposal)
    provider = _ExternalProvider()
    providers = _Providers(
        ActionProviderRegistration(
            action_name="reachy.gesture_test",
            effect_kind="external_post_commit",
            replay_policy="deny",
            provider_name=provider.provider_name,
            provider=provider,
        )
    )
    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=providers,
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    with pytest.raises(PermissionError, match="passkey_verified_assurance_required"):
        await executor.require_external_completion_in_uow(
            object(),
            proposal,
            auth,
            provider.provider_name,
        )

    assert providers.lookups == []


@pytest.mark.asyncio
async def test_external_completion_rejects_provider_substitution_before_io() -> None:
    proposal = _external_proposal()
    auth = _auth(proposal)
    provider = _ExternalProvider()
    executor = ActionExecutor(
        policy=_Policy(_decision(PolicyEffect.ALLOW)),
        policy_requests=_PolicyRequests(),
        providers=_Providers(
            ActionProviderRegistration(
                action_name="reachy.gesture_test",
                effect_kind="external_post_commit",
                replay_policy="deny",
                provider_name=provider.provider_name,
                provider=provider,
            )
        ),
        receipt_validator=ActionReceiptValidator(),
        clock=_Clock(),
    )

    with pytest.raises(PermissionError, match="action_provider_registration_changed"):
        await executor.require_external_completion_in_uow(
            object(),
            proposal,
            auth,
            "substituted_provider",
        )

    assert provider.calls == []
