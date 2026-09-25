from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Literal
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError
from tuntun_contracts.actions import (
    ChildMemoryDecisionEvidence,
    MemoryActionDraft,
    TimerCreateActionDraft,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import PreferenceContent, ProposalContext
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


def _memory_decision_draft(
    action_name: Literal["memory.approve", "memory.edit_approve", "memory.reject"],
    *,
    child_evidence: bool,
) -> MemoryActionDraft:
    memory_proposal_id = uuid4()
    result_memory_id = None if action_name == "memory.reject" else uuid4()
    return MemoryActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name=action_name,
        resource_type="memory",
        resource_id=memory_proposal_id,
        parameters_commitment=_commitment(),
        uncertainty_micros=100_000,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=uuid4(),
        subject_id=uuid4(),
        proposal_id_ref=memory_proposal_id,
        expected_version=1,
        decision="reject" if action_name == "memory.reject" else "approve",
        edited_content=(
            PreferenceContent(
                category="food",
                key="breakfast",
                value="idli",
                strength_micros=875_000,
            )
            if action_name == "memory.edit_approve"
            else None
        ),
        child_decision_evidence=(
            ChildMemoryDecisionEvidence(
                original_kind="preference",
                subject_authority_generation=2,
                guardian_id=uuid4(),
                guardian_generation=3,
                child_consent_receipt_id=uuid4(),
                proposal_authority_commitment=_commitment(),
                result_memory_id=result_memory_id,
                target_valid_until=None,
            )
            if child_evidence
            else None
        ),
    )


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
    "action_name",
    ("memory.approve", "memory.edit_approve", "memory.reject"),
)
def test_child_memory_decision_evidence_raises_only_that_proposal_to_passkey(
    action_name: Literal["memory.approve", "memory.edit_approve", "memory.reject"],
) -> None:
    validator = ActionValidator(
        ActionRegistry.default(),
        ActionResourceScopeBuilder(),
        _Clock(),
    )

    child = validator.validate(
        _memory_decision_draft(action_name, child_evidence=True),
        _context(),
    )
    adult = validator.validate(
        _memory_decision_draft(action_name, child_evidence=False),
        _context(),
    )

    assert child.required_assurance == AssuranceLevel.PASSKEY_VERIFIED.value
    assert adult.required_assurance == AssuranceLevel.PIN_VERIFIED.value


def test_validator_rejects_constructed_child_memory_evidence() -> None:
    draft = _memory_decision_draft("memory.approve", child_evidence=True)
    assert draft.child_decision_evidence is not None
    malformed = draft.model_copy(
        update={
            "child_decision_evidence": draft.child_decision_evidence.model_copy(
                update={"guardian_generation": 0}
            )
        }
    )
    validator = ActionValidator(
        ActionRegistry.default(),
        ActionResourceScopeBuilder(),
        _Clock(),
    )

    with pytest.raises(PermissionError, match="invalid_action_draft"):
        validator.validate(malformed, _context())


def test_child_evidence_requires_original_kind_without_fallback() -> None:
    evidence = _memory_decision_draft("memory.approve", child_evidence=True).child_decision_evidence
    values = evidence.model_dump(mode="python", exclude={"original_kind"})
    with pytest.raises(ValidationError, match="original_kind"):
        ChildMemoryDecisionEvidence.model_validate(values, strict=True)


@pytest.mark.parametrize("original_kind", (None, "working", "POLICY", "", 1, True))
def test_child_evidence_rejects_invalid_original_kind(original_kind) -> None:
    evidence = _memory_decision_draft("memory.approve", child_evidence=True).child_decision_evidence
    values = {**evidence.model_dump(mode="python"), "original_kind": original_kind}
    with pytest.raises(ValidationError, match="original_kind"):
        ChildMemoryDecisionEvidence.model_validate(values, strict=True)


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
