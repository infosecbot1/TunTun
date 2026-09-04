from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import TimerCreateActionDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import AssuranceLevel
from tuntun_core.services.actions.parameter_binding import ActionResourceScopeBuilder
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.policy.action_registry import ActionRegistry

_NOW = datetime(2026, 9, 4, 14, 0, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return _NOW


def _commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="test-key",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )


def _context(*, actor_subject_id: UUID | None = None) -> ProposalContext:
    subject_id = uuid4()
    return ProposalContext(
        household_id=uuid4(),
        subject_id=subject_id,
        actor_subject_id=subject_id if actor_subject_id is None else actor_subject_id,
        session_id=uuid4(),
        turn_id=uuid4(),
    )


def _draft(**updates) -> TimerCreateActionDraft:
    values = {
        "proposal_id": uuid4(),
        "schema_version": "1.0",
        "action_name": "timer.create",
        "resource_type": "timer",
        "resource_id": uuid4(),
        "parameters_commitment": _commitment(),
        "uncertainty_micros": 100_000,
        "expires_at": _NOW + timedelta(minutes=5),
        "idempotency_key": uuid4(),
        "duration_seconds": 60,
        "label": "tea",
    }
    values.update(updates)
    return TimerCreateActionDraft(**values)


def test_validator_builds_exact_binding_and_scope() -> None:
    context = _context()
    draft = _draft()
    validator = ActionValidator(
        ActionRegistry.default(),
        ActionResourceScopeBuilder(),
        _Clock(),
    )

    proposal = validator.validate(draft, context)

    assert proposal.draft == draft
    assert proposal.resource_scope == f"timer:{draft.resource_id}"
    assert proposal.required_assurance == AssuranceLevel.CONFIRMED.value
    assert proposal.binding.household_id == context.household_id
    assert proposal.binding.subject_id == context.actor_subject_id
    assert proposal.binding.session_id == context.session_id
    assert proposal.binding.turn_id == context.turn_id
    assert proposal.binding.parameter_commitment == draft.parameters_commitment


def test_validator_rejects_unknown_before_scope_lookup() -> None:
    class _Scopes:
        def build(self, draft):
            raise AssertionError("scope must not be built")

    validator = ActionValidator(ActionRegistry.default(), _Scopes(), _Clock())

    with pytest.raises(PermissionError, match="unknown_action"):
        validator.validate(
            SimpleNamespace(action_name="unknown.action", schema_version="1.0"),
            _context(),
        )


@pytest.mark.parametrize(
    ("update", "reason"),
    (
        ({"expires_at": _NOW}, "expired_action_proposal"),
        ({"uncertainty_micros": 200_001}, "action_uncertainty_too_high"),
    ),
)
def test_validator_rejects_expiry_and_excess_uncertainty(update, reason: str) -> None:
    validator = ActionValidator(
        ActionRegistry.default(),
        ActionResourceScopeBuilder(),
        _Clock(),
    )

    with pytest.raises(PermissionError, match=reason):
        validator.validate(_draft(**update), _context())


def test_validator_rejects_constructed_model_with_missing_required_field() -> None:
    draft = _draft().model_copy()
    object.__setattr__(draft, "label", "")
    validator = ActionValidator(
        ActionRegistry.default(),
        ActionResourceScopeBuilder(),
        _Clock(),
    )

    with pytest.raises(PermissionError, match="invalid_action_draft"):
        validator.validate(draft, _context())


@pytest.mark.parametrize(
    "resource_type",
    ("TIMER", "timer/../../secret", "timer:other"),
)
def test_scope_builder_rejects_noncanonical_resource_type(resource_type: str) -> None:
    malformed = _draft().model_construct(
        **{
            **_draft().model_dump(mode="python"),
            "resource_type": resource_type,
        }
    )

    with pytest.raises(PermissionError, match="action_resource_scope_invalid"):
        ActionResourceScopeBuilder().build(malformed)
