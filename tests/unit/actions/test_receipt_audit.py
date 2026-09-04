from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import ActionBinding, ActionReceipt
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.receipt_audit import ActionReceiptAuditMapper

_NOW = datetime(2026, 9, 4, 20, 0, tzinfo=UTC)


def _binding() -> ActionBinding:
    proposal_id = uuid4()
    resource_id = uuid4()
    return ActionBinding(
        household_id=uuid4(),
        proposal_id=proposal_id,
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name="timer.create",
        resource_type="timer",
        resource_id=resource_id,
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="parameters-test-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=uuid4(),
    )


def _auth(binding: ActionBinding) -> AuthContext:
    return AuthContext(
        grant_id=uuid4(),
        subject_id=binding.subject_id,
        binding=binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=_NOW,
    )


def _receipt(binding: ActionBinding) -> ActionReceipt:
    return ActionReceipt(
        receipt_id=uuid4(),
        proposal_id=binding.proposal_id,
        household_id=binding.household_id,
        action_name=binding.action_name,
        resource_scope=f"timer:{binding.resource_id}",
        resource_id=binding.resource_id,
        idempotency_key=binding.idempotency_key,
        outcome="executed",
        reason_code="ok",
        occurred_at=_NOW,
    )


class _Ids:
    def __init__(self, event_id: UUID) -> None:
        self.event_id = event_id
        self.calls = 0

    def uuid4(self) -> UUID:
        self.calls += 1
        return self.event_id


class _Pseudonyms:
    def __init__(self) -> None:
        self.calls: list[tuple[UUID, UUID | None]] = []

    def for_subject(self, household_id: UUID, subject_id: UUID | None) -> str:
        self.calls.append((household_id, subject_id))
        return "actor:pseudonym:v1:opaque"


class _Commitments:
    def __init__(self) -> None:
        self.calls: list[ActionReceipt] = []
        self.result = Commitment(
            algorithm="HMAC-SHA-256",
            key_id="audit-test-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        )

    def action_receipt(self, receipt: ActionReceipt) -> Commitment:
        self.calls.append(receipt)
        return self.result


def test_receipt_audit_mapper_binds_exact_receipt_and_actor() -> None:
    binding = _binding()
    auth = _auth(binding)
    receipt = _receipt(binding)
    event_id = uuid4()
    ids = _Ids(event_id)
    pseudonyms = _Pseudonyms()
    commitments = _Commitments()
    mapper = ActionReceiptAuditMapper(ids, pseudonyms, commitments)

    draft = mapper.to_audit_draft(receipt, auth)

    assert draft.event_id == event_id
    assert draft.occurred_at == receipt.occurred_at
    assert draft.actor_pseudonym == "actor:pseudonym:v1:opaque"
    assert draft.action_code == receipt.action_name
    assert draft.outcome == receipt.outcome
    assert draft.reason_code == receipt.reason_code
    assert draft.correlation_id == receipt.proposal_id
    assert draft.payload_commitment == commitments.result
    assert ids.calls == 1
    assert pseudonyms.calls == [(receipt.household_id, auth.subject_id)]
    assert commitments.calls == [receipt]


def test_receipt_audit_mapper_rejects_substituted_auth_before_side_effect() -> None:
    binding = _binding()
    receipt = _receipt(binding)
    other_auth = _auth(_binding())
    ids = _Ids(uuid4())
    pseudonyms = _Pseudonyms()
    commitments = _Commitments()
    mapper = ActionReceiptAuditMapper(ids, pseudonyms, commitments)

    with pytest.raises(PermissionError, match="action_receipt_audit_binding_mismatch"):
        mapper.to_audit_draft(receipt, other_auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []
