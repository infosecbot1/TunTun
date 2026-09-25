from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.actions import ActionBinding, TimerCreateActionDraft, ValidatedActionProposal
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext, RiskTier
from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier
from tuntun_core.services.actions.policy_requests import ActionPolicyRequestFactory
from tuntun_core.services.policy.action_registry import ActionRegistry

_NOW = datetime(2026, 9, 4, 15, 0, tzinfo=UTC)


def _proposal() -> ValidatedActionProposal:
    household_id = uuid4()
    subject_id = uuid4()
    proposal_id = uuid4()
    turn_id = uuid4()
    session_id = uuid4()
    idempotency_key = uuid4()
    timer_id = uuid4()
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="test-key",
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
        duration_seconds=30,
        label="tea",
    )
    binding = ActionBinding(
        household_id=household_id,
        proposal_id=proposal_id,
        turn_id=turn_id,
        idempotency_key=idempotency_key,
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        parameter_commitment=commitment,
        policy_version="phase1-v1",
        session_id=session_id,
        subject_id=subject_id,
    )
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
        consumed_at=_NOW,
    )


def test_policy_request_uses_registered_risk_and_consumed_auth() -> None:
    proposal = _proposal()
    factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())

    request = factory.build(proposal, _auth(proposal))

    assert request.household_id == proposal.binding.household_id
    assert request.subject_id == proposal.binding.subject_id
    assert request.action == proposal.draft
    assert request.requested_risk is RiskTier.LOW
    assert request.assurance is AssuranceLevel.CONFIRMED
    assert request.proposal_required_assurance is AssuranceLevel.CONFIRMED


def test_policy_request_preserves_stronger_proposal_assurance_floor() -> None:
    original = _proposal()
    proposal = original.model_copy(update={"required_assurance": "passkey_verified"})
    factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())

    request = factory.build(proposal, _auth(proposal))

    assert request.proposal_required_assurance is AssuranceLevel.PASSKEY_VERIFIED


def test_policy_request_rejects_floor_below_current_registry_rule() -> None:
    original = _proposal()
    proposal = original.model_copy(update={"required_assurance": "guest"})
    factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())

    with pytest.raises(PermissionError, match="proposal_required_assurance_below_registry_floor"):
        factory.build(proposal, _auth(proposal))


def test_policy_request_rejects_constructed_invalid_assurance_floor() -> None:
    original = _proposal()
    proposal = original.model_copy(update={"required_assurance": "biometric"})
    factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())

    with pytest.raises(PermissionError, match="invalid_validated_action_proposal"):
        factory.build(proposal, _auth(proposal))


def test_policy_request_rejects_any_auth_binding_substitution() -> None:
    proposal = _proposal()
    auth = _auth(proposal).model_copy(
        update={
            "binding": proposal.binding.model_copy(update={"turn_id": uuid4()}),
        }
    )
    factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())

    with pytest.raises(PermissionError, match="action_binding_mismatch"):
        factory.build(proposal, auth)


@pytest.mark.parametrize(
    "updates",
    (
        {"subject_id": uuid4()},
        {
            "assurance": AssuranceLevel.PASSKEY_VERIFIED,
            "assurance_source": "explicit_confirmation",
        },
        {
            "assurance": AssuranceLevel.CONFIRMED,
            "assurance_source": "passkey",
        },
    ),
)
def test_policy_request_rejects_auth_context_model_copy_inconsistencies(
    updates: dict[str, object],
) -> None:
    proposal = _proposal()
    auth = _auth(proposal).model_copy(update=updates)
    factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())

    with pytest.raises(PermissionError, match="invalid_auth_context"):
        factory.build(proposal, auth)


def test_policy_request_rejects_policy_version_drift() -> None:
    original = _proposal()
    proposal = original.model_copy(
        update={
            "binding": original.binding.model_copy(update={"policy_version": "phase1-v2"}),
        }
    )
    factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())

    with pytest.raises(PermissionError, match="policy_version_changed"):
        factory.build(proposal, _auth(proposal))
