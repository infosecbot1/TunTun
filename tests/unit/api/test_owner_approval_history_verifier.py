from __future__ import annotations

import base64
import hmac
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.memory import MemoryAudience, MemoryProposalDraft, PreferenceContent
from tuntun_contracts.policy import AssuranceLevel
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryVerificationKeys,
    VerifiedApprovalHistory,
    approval_history_snapshot_from_data,
    approval_history_support_selection,
    verify_approval_history,
)
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
)
from tuntun_core.services.identity.runtime import PrivateCommitmentService, Task1IdentityKeyMaterial

HOUSEHOLD = UUID(int=1)
ACTOR = UUID(int=2)
TARGET = UUID(int=3)
REQUEST = UUID(int=10)
GRANT = UUID(int=20)
RECEIPT = UUID(int=21)
CLAIM = UUID(int=22)
ENROLLMENT = UUID(int=23)
SESSION = UUID(int=30)
TURN = UUID(int=31)
IDEMPOTENCY = UUID(int=32)
CREATED = datetime(2026, 9, 21, 1, 0, tzinfo=UTC)
REVIEWED = CREATED + timedelta(minutes=1)
EXPIRES = CREATED + timedelta(minutes=5)
OBSERVED = EXPIRES + timedelta(minutes=5)
MATERIAL = Task1IdentityKeyMaterial(bytes(range(32)), "approval-history-test-v1")
KEYS = ApprovalHistoryVerificationKeys(MATERIAL)
INVALID = (TypeError, ValueError, PermissionError)


def _signer(material: Task1IdentityKeyMaterial = MATERIAL) -> ApprovalEvidenceCommitments:
    return ApprovalEvidenceCommitments(PrivateCommitmentService(material))


def _parameter() -> CommitmentValue:
    return CommitmentValue(
        "HMAC-SHA-256", "parameter-history-test-v1", base64.b64encode(b"p" * 32).decode()
    )


def _memory_draft(request_id: UUID = REQUEST) -> MemoryProposalDraft:
    return MemoryProposalDraft(
        proposal_id=request_id,
        schema_version="1.0",
        operation="create",
        household_id=HOUSEHOLD,
        subject_id=ACTOR,
        session_id=SESSION,
        turn_id=TURN,
        idempotency_key=IDEMPOTENCY,
        content=PreferenceContent(
            category="food", key="fruit", value="PRIVATE-MANGO", strength_micros=1
        ),
        audience=MemoryAudience.SUBJECT_PRIVATE,
        target_memory_id=None,
        expected_version=None,
        sensitivity=Sensitivity.PERSONAL,
        confidence_micros=1,
        reason="PRIVATE-REASON",
        claim_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="parameter-history-test-v1",
            value_b64=base64.b64encode(b"p" * 32).decode(),
        ),
        source_receipt_ids=(UUID(int=33),),
        expires_at=EXPIRES,
    )


def _action_request(
    *,
    request_id: UUID = REQUEST,
    action: str = "timer.create",
    resource_type: str = "timer",
    resource_id: UUID | None = TARGET,
    target_subject_id: UUID | None = None,
    memory_request: ApprovalRequestKey | None = None,
    memory_link_kind: str | None = None,
    memory_draft_commitment: CommitmentValue | None = None,
    origin: str = "admin",
) -> ApprovalRequestEvidence:
    return ApprovalRequestEvidence(
        key=ApprovalRequestKey("action", request_id, 1),
        household_id=HOUSEHOLD,
        actor_subject_id=ACTOR,
        actor_authority_generation=7,
        target_subject_id=target_subject_id,
        resource_type=resource_type,
        resource_id=resource_id,
        resource_scope=f"{resource_type}:scope",
        session_id=SESSION,
        turn_id=TURN,
        idempotency_key=IDEMPOTENCY,
        origin=origin,
        created_at=CREATED,
        expires_at=EXPIRES,
        action=action,
        kind=(
            "identity_enrollment"
            if action.startswith("identity.")
            else "memory"
            if action.startswith("memory.")
            else "sensitive_change"
        ),
        required_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        parameter_commitment=_parameter(),
        policy_version="phase1-v1",
        policy_digest="a" * 64,
        risk="high",
        sensitivity="restricted",
        storage_impact="moderate",
        direct_target_count=1,
        memory_request=memory_request,
        memory_link_kind=memory_link_kind,
        memory_draft_commitment=memory_draft_commitment,
        memory_target_version=None,
        memory_source_sensitivity=None,
    )


def _memory_request(*, request_id: UUID = REQUEST) -> ApprovalRequestEvidence:
    return ApprovalRequestEvidence(
        key=ApprovalRequestKey("memory", request_id, 1),
        household_id=HOUSEHOLD,
        actor_subject_id=ACTOR,
        actor_authority_generation=None,
        target_subject_id=ACTOR,
        resource_type="memory",
        resource_id=None,
        resource_scope=None,
        session_id=SESSION,
        turn_id=TURN,
        idempotency_key=IDEMPOTENCY,
        origin=None,
        created_at=CREATED,
        expires_at=EXPIRES,
        action="memory.create",
        kind="memory",
        required_assurance=None,
        parameter_commitment=None,
        policy_version=None,
        policy_digest=None,
        risk="unavailable",
        sensitivity="moderate",
        storage_impact="unavailable",
        direct_target_count=1,
        memory_request=None,
        memory_link_kind=None,
        memory_draft_commitment=_signer().commit_memory_draft(_memory_draft(request_id)),
        memory_target_version=None,
        memory_source_sensitivity="personal",
    )


def _decision(
    request: ApprovalRequestEvidence,
    *,
    cause: str = "accepted_action",
    decision: str = "approved",
    claim_id: UUID | None = None,
    receipt_id: UUID | None = RECEIPT,
    enrollment_id: UUID | None = None,
    decision_action_id: UUID | None = None,
    grant_consumed_at: datetime = REVIEWED,
    grant_id: UUID = GRANT,
) -> ApprovalDecisionEvidence:
    sealed = _signer().seal_request(request)
    return ApprovalDecisionEvidence(
        key=request.key,
        household_id=HOUSEHOLD,
        request_commitment=sealed.commitment,
        decision=decision,
        cause=cause,
        actor_subject_id=ACTOR,
        reviewed_at=REVIEWED,
        grant_consumed_at=grant_consumed_at,
        grant_id=grant_id,
        decision_action_id=(
            None
            if cause == "direct_memory_decision"
            else request.key.request_id
            if decision_action_id is None
            else decision_action_id
        ),
        claim_id=claim_id,
        receipt_id=receipt_id,
        enrollment_id=enrollment_id,
    )


def _row(table: str, **values: object) -> tuple[str, tuple[tuple[str, object], ...]]:
    return table, tuple(values.items())


def _evidence_row(record: object, kind: str) -> tuple[str, tuple[tuple[str, object], ...]]:
    sealed = getattr(_signer(), f"seal_{kind}")(record)
    key = record.key
    values: dict[str, object] = dict(
        namespace=key.namespace,
        request_id=key.request_id,
        request_version=key.version,
    )
    if kind != "request":
        values["record_kind"] = kind
    values.update(
        payload=sealed.payload, key_id=sealed.commitment.key_id, mac=sealed.commitment.value_b64
    )
    return _row("request_evidence" if kind == "request" else "event_evidence", **values)


def _action_row(request: ApprovalRequestEvidence, *, status: str, receipt_id: UUID | None):
    assert request.parameter_commitment is not None
    return _row(
        "action",
        request_id=request.key.request_id,
        version=1,
        household_id=HOUSEHOLD,
        actor_subject_id=request.actor_subject_id,
        actor_authority_generation=request.actor_authority_generation,
        resource_type=request.resource_type,
        resource_id=request.resource_id,
        resource_scope=request.resource_scope,
        session_id=request.session_id,
        turn_id=request.turn_id,
        idempotency_key=request.idempotency_key,
        origin=request.origin,
        action=request.action,
        required_assurance=request.required_assurance.value,
        policy_version=request.policy_version,
        parameter_commitment_key_id=request.parameter_commitment.key_id,
        parameter_commitment_hmac=base64.b64decode(request.parameter_commitment.value_b64),
        created_at=request.created_at,
        expires_at=request.expires_at,
        status=status,
        execution_receipt_id=receipt_id,
        approval_evidence_format=1,
    )


def _memory_row(
    request: ApprovalRequestEvidence,
    *,
    status: str,
    decided: bool,
    decided_at: datetime | None = None,
):
    transition = (REVIEWED if decided else None) if decided_at is None else decided_at
    return _row(
        "memory",
        request_id=request.key.request_id,
        version=1,
        household_id=HOUSEHOLD,
        actor_subject_id=ACTOR,
        target_subject_id=ACTOR,
        session_id=SESSION,
        turn_id=TURN,
        idempotency_key=IDEMPOTENCY,
        operation="create",
        target_memory_id=None,
        expected_memory_version=None,
        sensitivity="personal",
        created_at=CREATED,
        expires_at=EXPIRES,
        status=status,
        decided_at=transition,
        decided_by_subject_id=ACTOR if decided else None,
        decision_grant_id=GRANT if decided else None,
        approval_evidence_format=1,
    )


def _grant(*, grant_id: UUID = GRANT, consumed_at: datetime | None = REVIEWED):
    return _row(
        "grant", id=grant_id, household_id=HOUSEHOLD, subject_id=ACTOR, consumed_at=consumed_at
    )


def _receipt(request: ApprovalRequestEvidence, *, receipt_id: UUID = RECEIPT, outcome="executed"):
    return _row(
        "receipt",
        id=receipt_id,
        proposal_id=request.key.request_id,
        household_id=HOUSEHOLD,
        action_name=request.action,
        resource_scope=request.resource_scope,
        resource_id=request.resource_id,
        idempotency_key=request.idempotency_key,
        outcome=outcome,
        occurred_at=REVIEWED + timedelta(seconds=1),
    )


def _claim(request: ApprovalRequestEvidence, state: str, *, receipt_id: UUID | None = None):
    sent = (
        REVIEWED + timedelta(seconds=1)
        if state in {"sent", "succeeded", "ambiguous", "settled_subject_revoked"}
        else None
    )
    finished = (
        REVIEWED + timedelta(seconds=2)
        if state
        in {"succeeded", "ambiguous", "cancelled_subject_revoked", "settled_subject_revoked"}
        else None
    )
    return _row(
        "claim",
        claim_id=CLAIM,
        proposal_id=request.key.request_id,
        grant_id=GRANT,
        provider_name="reachy",
        state=state,
        receipt_id=receipt_id if state == "succeeded" else None,
        created_at=REVIEWED,
        sent_at=sent,
        finished_at=finished,
    )


def _snapshot(*rows: object):
    return approval_history_snapshot_from_data((HOUSEHOLD, OBSERVED, rows))


def _verify(*rows: object) -> VerifiedApprovalHistory:
    return verify_approval_history(_snapshot(*rows), keys=KEYS)


def test_empty_verified_history_is_exact_and_has_no_facts():
    result = _verify()
    assert type(result) is VerifiedApprovalHistory
    assert result.requests == () and result.decisions == ()


def test_local_action_uses_signed_request_decision_and_exact_support():
    request = _action_request()
    decision = _decision(request)
    result = _verify(
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
        _grant(),
        _receipt(request),
    )
    assert result.requests == (request,)
    assert result.decisions[0].key == request.key
    assert result.decisions[0].decision == "approved"
    assert result.decisions[0].reviewed_at == REVIEWED
    assert result.decisions[0].closed_at is None
    assert result.decisions[0].cause == "human"


@pytest.mark.parametrize(
    "state,receipt_id,source_status,source_receipt",
    [
        ("pending", None, "pending", None),
        ("sent", None, "pending", None),
        ("ambiguous", None, "pending", None),
        ("cancelled_subject_revoked", None, "expired", None),
        ("settled_subject_revoked", None, "expired", None),
        ("succeeded", RECEIPT, "executed", RECEIPT),
    ],
)
def test_external_acceptance_survives_all_claim_states_and_later_source_changes(
    state, receipt_id, source_status, source_receipt
):
    request = _action_request(origin="provider")
    decision = _decision(request, claim_id=CLAIM, receipt_id=None)
    rows = [
        _action_row(request, status=source_status, receipt_id=source_receipt),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
        _grant(),
        _claim(request, state, receipt_id=receipt_id),
    ]
    if receipt_id is not None:
        rows.append(_receipt(request))
    result = _verify(*rows)
    assert result.decisions[0].decision == "approved"


def test_profile_deletion_expired_external_source_and_closure_preserve_approval():
    request = _action_request(origin="provider")
    decision = _decision(request, claim_id=CLAIM, receipt_id=None)
    closure = ApprovalClosureEvidence(
        request.key,
        HOUSEHOLD,
        _signer().seal_request(request).commitment,
        "profile_deleted",
        None,
        REVIEWED + timedelta(minutes=2),
    )
    result = _verify(
        _action_row(request, status="expired", receipt_id=None),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
        _evidence_row(closure, "closure"),
        _grant(),
        _claim(request, "sent"),
    )
    assert result.decisions[0].decision == "approved"


def test_missing_later_external_receipt_does_not_erase_signed_acceptance():
    request = _action_request(origin="provider")
    decision = _decision(request, claim_id=CLAIM, receipt_id=None)
    result = _verify(
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
        _grant(),
        _claim(request, "succeeded", receipt_id=RECEIPT),
    )
    assert result.decisions[0].decision == "approved"


def test_later_external_failure_receipt_does_not_rewrite_original_acceptance():
    request = _action_request(origin="provider")
    decision = _decision(request, claim_id=CLAIM, receipt_id=None)
    result = _verify(
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
        _claim(request, "succeeded", receipt_id=RECEIPT),
        _receipt(request, outcome="failed"),
    )
    assert result.decisions[0].decision == "approved"


@pytest.mark.parametrize("cause", ["direct_memory_decision", "memory_decision"])
def test_memory_direct_and_action_backed_signed_decisions(cause):
    memory = _memory_request()
    deciding = UUID(int=90)
    decision = _decision(
        memory,
        cause=cause,
        receipt_id=None,
        decision_action_id=None if cause == "direct_memory_decision" else deciding,
        grant_consumed_at=CREATED - timedelta(days=1)
        if cause == "direct_memory_decision"
        else REVIEWED,
    )
    rows = [
        _memory_row(memory, status="approved", decided=True),
        _evidence_row(memory, "request"),
        _evidence_row(decision, "decision"),
        _grant(consumed_at=decision.grant_consumed_at),
    ]
    if cause == "memory_decision":
        action = _action_request(
            request_id=deciding,
            action="memory.approve",
            resource_type="memory",
            resource_id=memory.key.request_id,
            target_subject_id=ACTOR,
            memory_request=memory.key,
            memory_link_kind="reference",
        )
        action_decision = _decision(action, decision_action_id=deciding)
        rows.extend(
            [
                _action_row(action, status="executed", receipt_id=RECEIPT),
                _evidence_row(action, "request"),
                _evidence_row(action_decision, "decision"),
                _receipt(action),
            ]
        )
    result = _verify(*rows)
    facts = {fact.key: fact for fact in result.decisions}
    assert facts[memory.key].decision == "approved"


@pytest.mark.parametrize("offset,expected", [(-1, "closed"), (0, "closed"), (1, "closed")])
def test_signed_closure_preserves_exact_time_around_deadline(offset, expected):
    request = _action_request()
    closed_at = EXPIRES + timedelta(microseconds=offset)
    closure = ApprovalClosureEvidence(
        request.key,
        HOUSEHOLD,
        _signer().seal_request(request).commitment,
        "subject_revoked",
        None,
        closed_at,
    )
    result = _verify(
        _action_row(request, status="expired", receipt_id=None),
        _evidence_row(request, "request"),
        _evidence_row(closure, "closure"),
    )
    assert result.decisions[0].decision == expected
    assert result.decisions[0].reviewed_at is None
    assert result.decisions[0].closed_at == closed_at


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_earlier_human_decision_wins_over_each_later_closure_boundary(offset):
    request = _action_request()
    decision = _decision(request)
    closure = ApprovalClosureEvidence(
        request.key,
        HOUSEHOLD,
        _signer().seal_request(request).commitment,
        "consent_revoked",
        UUID(int=99),
        EXPIRES + timedelta(microseconds=offset),
    )
    result = _verify(
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
        _evidence_row(closure, "closure"),
    )
    assert result.decisions[0].decision == "approved"
    assert result.decisions[0].closed_at is None


def test_enrollment_create_and_cancel_associations_are_exact():
    create = _action_request(
        action="identity.enroll",
        resource_type="profile",
        resource_id=TARGET,
        target_subject_id=TARGET,
    )
    accepted = _decision(create, enrollment_id=ENROLLMENT)
    cancel = _action_request(
        request_id=UUID(int=11),
        action="identity.enrollment.cancel",
        resource_type="enrollment",
        resource_id=ENROLLMENT,
        target_subject_id=TARGET,
    )
    cancelled = _decision(cancel, receipt_id=UUID(int=24), grant_id=UUID(int=25))
    result = _verify(
        _action_row(create, status="executed", receipt_id=RECEIPT),
        _evidence_row(create, "request"),
        _evidence_row(accepted, "decision"),
        _receipt(create),
        _grant(),
        _row(
            "enrollment",
            id=ENROLLMENT,
            household_id=HOUSEHOLD,
            subject_id=TARGET,
            auth_receipt_id=GRANT,
        ),
        _action_row(cancel, status="executed", receipt_id=UUID(int=24)),
        _evidence_row(cancel, "request"),
        _evidence_row(cancelled, "decision"),
        _receipt(cancel, receipt_id=UUID(int=24)),
    )
    assert tuple(item.key for item in result.requests) == (create.key, cancel.key)


def test_action_backed_edit_approve_retains_its_exact_underlying_memory():
    memory = _memory_request()
    deciding_id = UUID(int=90)
    action = _action_request(
        request_id=deciding_id,
        action="memory.edit_approve",
        resource_type="memory",
        resource_id=memory.key.request_id,
        target_subject_id=ACTOR,
        memory_request=memory.key,
        memory_link_kind="reference",
    )
    memory_decision = _decision(
        memory,
        cause="memory_decision",
        receipt_id=None,
        decision_action_id=deciding_id,
    )
    action_decision = _decision(action)
    result = _verify(
        _memory_row(memory, status="approved", decided=True),
        _evidence_row(memory, "request"),
        _evidence_row(memory_decision, "decision"),
        _action_row(action, status="executed", receipt_id=RECEIPT),
        _evidence_row(action, "request"),
        _evidence_row(action_decision, "decision"),
        _receipt(action),
    )
    assert {fact.key for fact in result.decisions} == {memory.key, action.key}


def test_authenticated_stage_one_selection_is_exact_sorted_and_keeps_signed_ids():
    enrollment_request = _action_request(
        action="identity.enroll",
        resource_type="profile",
        resource_id=TARGET,
        target_subject_id=TARGET,
    )
    enrollment_decision = _decision(enrollment_request, enrollment_id=ENROLLMENT)
    external_request = _action_request(request_id=UUID(int=11), origin="provider")
    external_decision = _decision(external_request, claim_id=CLAIM, receipt_id=None)
    selection = approval_history_support_selection(
        _snapshot(
            _action_row(enrollment_request, status="executed", receipt_id=RECEIPT),
            _evidence_row(enrollment_request, "request"),
            _evidence_row(enrollment_decision, "decision"),
            _action_row(external_request, status="pending", receipt_id=None),
            _evidence_row(external_request, "request"),
            _evidence_row(external_decision, "decision"),
        ),
        keys=KEYS,
    )
    assert selection == (
        HOUSEHOLD,
        OBSERVED,
        4,
        (REQUEST, UUID(int=11)),
        (GRANT,),
        (CLAIM,),
        (RECEIPT,),
        (ENROLLMENT,),
        (GRANT,),
    )


@pytest.mark.parametrize("consumed_at", [None, CREATED - timedelta(days=2)])
def test_elapsed_memory_expiry_retains_source_grant_without_inventing_decision_time(
    consumed_at,
):
    request = _memory_request()
    source = _memory_row(request, status="expired", decided=True, decided_at=EXPIRES)
    selection = approval_history_support_selection(
        _snapshot(source, _evidence_row(request, "request")), keys=KEYS
    )
    assert selection == (
        HOUSEHOLD,
        OBSERVED,
        1,
        (),
        (GRANT,),
        (),
        (),
        (),
        (),
    )
    result = _verify(
        source,
        _evidence_row(request, "request"),
        _grant(consumed_at=consumed_at),
    )
    assert result.requests == (request,)
    assert result.decisions == ()


@pytest.mark.parametrize("field,value", [("household_id", UUID(int=99)), ("subject_id", TARGET)])
def test_reached_expiry_scalar_grant_still_has_exact_scope_and_actor(field, value):
    request = _memory_request()
    source = _memory_row(request, status="expired", decided=True, decided_at=EXPIRES)
    evidence = _evidence_row(request, "request")
    assert _verify(source, evidence, _grant(consumed_at=None)).requests == (request,)
    grant = dict(_grant(consumed_at=None)[1])
    grant[field] = value
    with pytest.raises(INVALID):
        _verify(source, evidence, _row("grant", **grant))


@pytest.mark.parametrize(
    "mutator",
    [
        lambda row: (
            row[0],
            tuple(
                (name, UUID(int=999) if name == "household_id" else value) for name, value in row[1]
            ),
        ),
        lambda row: (
            row[0],
            tuple(
                (name, UUID(int=999) if name == "session_id" else value) for name, value in row[1]
            ),
        ),
        lambda row: (
            row[0],
            tuple((name, "wrong.action" if name == "action" else value) for name, value in row[1]),
        ),
        lambda row: (
            row[0],
            tuple(
                (name, 0 if name == "approval_evidence_format" else value) for name, value in row[1]
            ),
        ),
    ],
)
def test_each_source_corruption_is_paired_with_a_valid_signed_fixture(mutator):
    request = _action_request()
    valid = (
        _action_row(request, status="pending", receipt_id=None),
        _evidence_row(request, "request"),
    )
    assert _verify(*valid).requests == (request,)
    with pytest.raises(INVALID):
        _verify(mutator(valid[0]), valid[1])


@pytest.mark.parametrize(
    "field,value",
    [
        ("actor_subject_id", UUID(int=901)),
        ("actor_authority_generation", 8),
        ("resource_type", "other"),
        ("resource_id", UUID(int=902)),
        ("resource_scope", "other:scope"),
        ("turn_id", UUID(int=903)),
        ("idempotency_key", UUID(int=904)),
        ("origin", "local"),
        ("required_assurance", "confirmed"),
        ("policy_version", "other-v1"),
        ("parameter_commitment_key_id", "other-parameter-v1"),
        ("parameter_commitment_hmac", b"z" * 32),
        ("created_at", CREATED - timedelta(microseconds=1)),
        ("expires_at", EXPIRES + timedelta(microseconds=1)),
    ],
)
def test_every_action_source_immutable_is_compared_to_signed_metadata(field, value):
    request = _action_request()
    row = _action_row(request, status="pending", receipt_id=None)
    assert _verify(row, _evidence_row(request, "request")).requests == (request,)
    changed = dict(row[1])
    changed[field] = value
    with pytest.raises(INVALID):
        _verify(_row("action", **changed), _evidence_row(request, "request"))


@pytest.mark.parametrize(
    "field,value",
    [
        ("target_subject_id", UUID(int=901)),
        ("turn_id", UUID(int=902)),
        ("idempotency_key", UUID(int=903)),
        ("operation", "delete"),
        ("target_memory_id", UUID(int=904)),
        ("expected_memory_version", 1),
        ("sensitivity", "restricted"),
        ("created_at", CREATED - timedelta(microseconds=1)),
        ("expires_at", EXPIRES + timedelta(microseconds=1)),
    ],
)
def test_every_memory_source_immutable_is_compared_to_signed_metadata(field, value):
    request = _memory_request()
    row = _memory_row(request, status="pending", decided=False)
    assert _verify(row, _evidence_row(request, "request")).requests == (request,)
    changed = dict(row[1])
    changed[field] = value
    with pytest.raises(INVALID):
        _verify(_row("memory", **changed), _evidence_row(request, "request"))


@pytest.mark.parametrize("corruption", ["mac", "payload", "key", "purpose"])
def test_evidence_is_authenticated_before_payload_or_references_are_used(corruption):
    request = _action_request()
    row = _evidence_row(request, "request")
    values = dict(row[1])
    if corruption == "mac":
        values["mac"] = base64.b64encode(b"x" * 32).decode()
    elif corruption == "payload":
        values["payload"] = values["payload"][:-1] + b"!"
    elif corruption == "key":
        values["key_id"] = "unknown-history-key-v1"
    else:
        sealed = _signer().seal_decision(_decision(request))
        values.update(
            payload=sealed.payload, key_id=sealed.commitment.key_id, mac=sealed.commitment.value_b64
        )
    with pytest.raises(INVALID):
        _verify(
            _action_row(request, status="pending", receipt_id=None),
            _row("request_evidence", **values),
        )


def test_missing_or_orphan_evidence_never_returns_a_successful_subset():
    request = _action_request()
    source = _action_row(request, status="pending", receipt_id=None)
    with pytest.raises(INVALID):
        _verify(source)
    with pytest.raises(INVALID):
        _verify(_evidence_row(request, "request"))


def test_event_commitment_must_bind_the_exact_request_envelope():
    request = _action_request()
    other = _action_request(request_id=UUID(int=99))
    decision = replace(
        _decision(request),
        request_commitment=_signer().seal_request(other).commitment,
    )
    with pytest.raises(INVALID):
        _verify(
            _action_row(request, status="executed", receipt_id=RECEIPT),
            _evidence_row(request, "request"),
            _evidence_row(decision, "decision"),
        )


def test_selection_rejects_support_rows_and_stage_one_contradictions():
    request = _action_request()
    intermediate = (
        _action_row(request, status="pending", receipt_id=None),
        _evidence_row(request, "request"),
    )
    with pytest.raises(INVALID):
        approval_history_support_selection(_snapshot(*intermediate, _grant()), keys=KEYS)
    changed = (
        intermediate[0][0],
        tuple(
            (name, UUID(int=99) if name == "session_id" else value)
            for name, value in intermediate[0][1]
        ),
    )
    with pytest.raises(INVALID):
        approval_history_support_selection(_snapshot(changed, intermediate[1]), keys=KEYS)


@pytest.mark.parametrize(
    "field,value",
    [
        ("household_id", UUID(int=99)),
        ("subject_id", UUID(int=99)),
        ("consumed_at", REVIEWED + timedelta(microseconds=1)),
    ],
)
def test_retained_original_grant_is_exact_or_may_be_absent(field, value):
    request = _action_request()
    decision = _decision(request)
    base = (
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
    )
    assert _verify(*base).decisions[0].decision == "approved"
    grant = dict(_grant()[1])
    grant[field] = value
    with pytest.raises(INVALID):
        _verify(*base, _row("grant", **grant))


@pytest.mark.parametrize(
    "row_id,row_grant",
    [(ENROLLMENT, UUID(int=99)), (UUID(int=99), GRANT)],
)
def test_enrollment_signed_id_or_create_grant_detachment_is_not_treated_as_missing(
    row_id, row_grant
):
    request = _action_request(
        action="identity.enroll",
        resource_type="profile",
        resource_id=TARGET,
        target_subject_id=TARGET,
    )
    decision = _decision(request, enrollment_id=ENROLLMENT)
    with pytest.raises(INVALID):
        _verify(
            _action_row(request, status="executed", receipt_id=RECEIPT),
            _evidence_row(request, "request"),
            _evidence_row(decision, "decision"),
            _row(
                "enrollment",
                id=row_id,
                household_id=HOUSEHOLD,
                subject_id=TARGET,
                auth_receipt_id=row_grant,
            ),
        )


@pytest.mark.parametrize(
    "support",
    [
        _row("grant", id=UUID(int=99), household_id=HOUSEHOLD, subject_id=ACTOR, consumed_at=None),
        _row(
            "receipt",
            id=UUID(int=99),
            proposal_id=UUID(int=99),
            household_id=HOUSEHOLD,
            action_name="timer.create",
            resource_scope="timer:scope",
            resource_id=TARGET,
            idempotency_key=IDEMPOTENCY,
            outcome="failed",
            occurred_at=REVIEWED,
        ),
        _row(
            "enrollment",
            id=UUID(int=99),
            household_id=HOUSEHOLD,
            subject_id=TARGET,
            auth_receipt_id=UUID(int=99),
        ),
    ],
)
def test_unrelated_support_is_rejected_instead_of_silently_filtered(support):
    request = _action_request()
    with pytest.raises(INVALID):
        _verify(
            _action_row(request, status="pending", receipt_id=None),
            _evidence_row(request, "request"),
            support,
        )


def test_missing_optional_support_is_allowed_but_present_conflict_fails():
    request = _action_request()
    decision = _decision(request)
    base = (
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
    )
    assert _verify(*base).decisions[0].decision == "approved"
    with pytest.raises(INVALID):
        _verify(*base, _receipt(request, receipt_id=UUID(int=99)))


def test_prepared_before_source_and_late_external_receipt_are_valid_distinct_states():
    request = _action_request(origin="provider")
    decision = _decision(request, claim_id=CLAIM, receipt_id=None)
    prepared = _row(
        "prepared",
        id=UUID(int=40),
        proposal_id=REQUEST,
        grant_id=GRANT,
        claim_id=CLAIM,
        provider_name="reachy",
        receipt_id=None,
        state="external_pending",
        admin_session_id=UUID(int=41),
        idempotency_key=IDEMPOTENCY,
        created_at=CREATED - timedelta(minutes=1),
        expires_at=EXPIRES,
        executed_at=None,
    )
    result = _verify(
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
        _grant(),
        prepared,
        _claim(request, "succeeded", receipt_id=RECEIPT),
        _receipt(request),
    )
    assert result.decisions[0].decision == "approved"


@pytest.mark.parametrize("state", ["open", "expired"])
def test_null_workflow_prepared_state_does_not_erase_signed_approval(state):
    request = _action_request()
    decision = _decision(request)
    prepared = _row(
        "prepared",
        id=UUID(int=40),
        proposal_id=REQUEST,
        grant_id=None,
        claim_id=None,
        provider_name=None,
        receipt_id=None,
        state=state,
        admin_session_id=UUID(int=41),
        idempotency_key=IDEMPOTENCY,
        created_at=CREATED - timedelta(minutes=1),
        expires_at=EXPIRES,
        executed_at=None,
    )
    result = _verify(
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
        prepared,
    )
    assert result.decisions[0].decision == "approved"


def test_local_executed_prepared_rejects_fabricated_external_claim_identity():
    request = _action_request()
    decision = _decision(request)
    prepared = _row(
        "prepared",
        id=UUID(int=40),
        proposal_id=REQUEST,
        grant_id=GRANT,
        claim_id=CLAIM,
        provider_name="reachy",
        receipt_id=RECEIPT,
        state="executed",
        admin_session_id=UUID(int=41),
        idempotency_key=IDEMPOTENCY,
        created_at=CREATED - timedelta(minutes=1),
        expires_at=EXPIRES,
        executed_at=REVIEWED + timedelta(seconds=1),
    )
    with pytest.raises(INVALID):
        _verify(
            _action_row(request, status="executed", receipt_id=RECEIPT),
            _evidence_row(request, "request"),
            _evidence_row(decision, "decision"),
            prepared,
        )


def test_external_executed_prepared_receipt_matches_later_source_receipt():
    request = _action_request(origin="provider")
    decision = _decision(request, claim_id=CLAIM, receipt_id=None)
    prepared = _row(
        "prepared",
        id=UUID(int=40),
        proposal_id=REQUEST,
        grant_id=GRANT,
        claim_id=CLAIM,
        provider_name="reachy",
        receipt_id=UUID(int=99),
        state="executed",
        admin_session_id=UUID(int=41),
        idempotency_key=IDEMPOTENCY,
        created_at=CREATED - timedelta(minutes=1),
        expires_at=EXPIRES,
        executed_at=REVIEWED + timedelta(seconds=1),
    )
    with pytest.raises(INVALID):
        _verify(
            _action_row(request, status="executed", receipt_id=RECEIPT),
            _evidence_row(request, "request"),
            _evidence_row(decision, "decision"),
            prepared,
        )


def test_bypassed_frozen_snapshot_and_key_dataclasses_are_revalidated():
    snapshot = _snapshot()
    object.__setattr__(snapshot, "household_id", "not-a-uuid")
    with pytest.raises(INVALID):
        verify_approval_history(snapshot, keys=KEYS)
    bad_keys = ApprovalHistoryVerificationKeys(MATERIAL)
    object.__setattr__(
        bad_keys, "request_decision_material", Task1IdentityKeyMaterial(b"x" * 32, "bad")
    )
    with pytest.raises(INVALID):
        verify_approval_history(_snapshot(), keys=bad_keys)


def test_bypassed_snapshot_requires_exact_tuple_and_exact_source_rows():
    snapshot = _snapshot()
    object.__setattr__(snapshot, "rows", [])
    with pytest.raises(INVALID):
        verify_approval_history(snapshot, keys=KEYS)
    snapshot = _snapshot(_grant())
    object.__setattr__(snapshot, "rows", (object(),))
    with pytest.raises(INVALID):
        verify_approval_history(snapshot, keys=KEYS)


def test_output_is_deterministic_and_contains_no_private_source_payloads():
    later = replace(
        _action_request(request_id=UUID(int=12)),
        created_at=CREATED + timedelta(seconds=1),
        expires_at=EXPIRES + timedelta(seconds=1),
    )
    first = _action_request(request_id=UUID(int=11))
    result = _verify(
        _action_row(later, status="pending", receipt_id=None),
        _evidence_row(later, "request"),
        _action_row(first, status="pending", receipt_id=None),
        _evidence_row(first, "request"),
    )
    assert result.requests == (first, later)
    assert b"PRIVATE" not in repr(result).encode()


@pytest.mark.parametrize(
    "kind", ["memory", "identity_enrollment", "sensitive_change", "budget", "provider"]
)
def test_all_signed_display_kinds_survive_without_registry_reconstruction(kind):
    request = replace(_action_request(), kind=kind)
    result = _verify(
        _action_row(request, status="pending", receipt_id=None),
        _evidence_row(request, "request"),
    )
    assert result.requests == (request,)


@pytest.mark.parametrize("with_grant", [False, True])
def test_accepted_action_rejects_signed_actor_disagreement_before_support_selection(
    with_grant,
):
    request = _action_request()
    decision = replace(_decision(request), actor_subject_id=TARGET)
    stage_one_rows = (
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
    )
    with pytest.raises(INVALID):
        approval_history_support_selection(_snapshot(*stage_one_rows), keys=KEYS)
    rows = list(stage_one_rows)
    if with_grant:
        rows.append(
            _row(
                "grant",
                id=GRANT,
                household_id=HOUSEHOLD,
                subject_id=TARGET,
                consumed_at=REVIEWED,
            )
        )
    with pytest.raises(INVALID):
        _verify(*rows)


def test_action_backed_memory_rejects_deciding_action_actor_disagreement():
    memory = _memory_request()
    action = replace(
        _action_request(
            request_id=UUID(int=90),
            action="memory.approve",
            resource_type="memory",
            resource_id=memory.key.request_id,
            target_subject_id=ACTOR,
            memory_request=memory.key,
            memory_link_kind="reference",
        ),
        actor_subject_id=TARGET,
    )
    memory_decision = _decision(
        memory,
        cause="memory_decision",
        receipt_id=None,
        decision_action_id=action.key.request_id,
    )
    action_decision = _decision(action, decision_action_id=action.key.request_id)
    rows = (
        _memory_row(memory, status="approved", decided=True),
        _evidence_row(memory, "request"),
        _evidence_row(memory_decision, "decision"),
        _action_row(action, status="executed", receipt_id=RECEIPT),
        _evidence_row(action, "request"),
        _evidence_row(action_decision, "decision"),
    )
    with pytest.raises(INVALID):
        approval_history_support_selection(_snapshot(*rows), keys=KEYS)
    with pytest.raises(INVALID):
        _verify(*rows)


@pytest.mark.parametrize(
    "status,decided,decided_at",
    [
        ("expired", True, EXPIRES - timedelta(microseconds=1)),
        ("expired", True, OBSERVED + timedelta(microseconds=1)),
        ("expired", False, None),
        ("pending", True, REVIEWED),
    ],
)
def test_undecided_memory_rejects_invalid_transition_shape_before_selection(
    status, decided, decided_at
):
    request = _memory_request()
    source = _memory_row(request, status=status, decided=decided, decided_at=decided_at)
    rows = (source, _evidence_row(request, "request"))
    with pytest.raises(INVALID):
        approval_history_support_selection(_snapshot(*rows), keys=KEYS)
    with pytest.raises(INVALID):
        _verify(*rows)


def test_expired_memory_requires_transition_time_even_when_actor_is_retained():
    request = _memory_request()
    values = dict(_memory_row(request, status="expired", decided=True)[1])
    values["decided_at"] = None
    rows = (_row("memory", **values), _evidence_row(request, "request"))
    with pytest.raises(INVALID):
        approval_history_support_selection(_snapshot(*rows), keys=KEYS)
    with pytest.raises(INVALID):
        _verify(*rows)


def test_signed_closure_allows_memory_invalidation_before_request_deadline():
    request = _memory_request()
    closed_at = REVIEWED
    closure = ApprovalClosureEvidence(
        request.key,
        HOUSEHOLD,
        _signer().seal_request(request).commitment,
        "profile_deleted",
        None,
        closed_at,
    )
    source = _memory_row(request, status="expired", decided=True, decided_at=closed_at)
    result = _verify(
        source,
        _evidence_row(request, "request"),
        _evidence_row(closure, "closure"),
        _grant(),
    )
    assert result.decisions[0].decision == "closed"
    assert result.decisions[0].closed_at == closed_at


def _two_cancel_rows(*, second_target: UUID = TARGET, reverse: bool = False):
    create = _action_request(
        action="identity.enroll",
        resource_type="profile",
        resource_id=TARGET,
        target_subject_id=TARGET,
    )
    accepted = _decision(create, enrollment_id=ENROLLMENT)
    cancels = [
        _action_request(
            request_id=UUID(int=request_id),
            action="identity.enrollment.cancel",
            resource_type="enrollment",
            resource_id=ENROLLMENT,
            target_subject_id=target,
        )
        for request_id, target in ((11, TARGET), (12, second_target))
    ]
    if reverse:
        cancels.reverse()
    rows = [
        _action_row(create, status="executed", receipt_id=RECEIPT),
        _evidence_row(create, "request"),
        _evidence_row(accepted, "decision"),
        _row(
            "enrollment",
            id=ENROLLMENT,
            household_id=HOUSEHOLD,
            subject_id=TARGET,
            auth_receipt_id=GRANT,
        ),
    ]
    for cancel in cancels:
        rows.extend(
            (
                _action_row(cancel, status="pending", receipt_id=None),
                _evidence_row(cancel, "request"),
            )
        )
    return rows


def test_all_signed_cancellations_for_one_enrollment_may_agree():
    assert _verify(*_two_cancel_rows()).requests


@pytest.mark.parametrize("reverse", [False, True])
def test_every_signed_cancellation_must_match_retained_enrollment_subject(reverse):
    rows = _two_cancel_rows(second_target=UUID(int=99), reverse=reverse)
    with pytest.raises(INVALID):
        _verify(*rows)


@pytest.mark.parametrize(
    "state",
    [
        "pending",
        "sent",
        "ambiguous",
        "cancelled_subject_revoked",
        "settled_subject_revoked",
    ],
)
def test_executed_external_source_rejects_retained_unfinished_claim(state):
    request = _action_request(origin="provider")
    decision = _decision(request, claim_id=CLAIM, receipt_id=None)
    rows = (
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
        _claim(request, state),
    )
    with pytest.raises(INVALID):
        _verify(*rows)


def test_executed_external_source_accepts_matching_succeeded_or_absent_claim_support():
    request = _action_request(origin="provider")
    decision = _decision(request, claim_id=CLAIM, receipt_id=None)
    base = (
        _action_row(request, status="executed", receipt_id=RECEIPT),
        _evidence_row(request, "request"),
        _evidence_row(decision, "decision"),
    )
    assert _verify(*base).decisions[0].decision == "approved"
    assert (
        _verify(*base, _claim(request, "succeeded", receipt_id=RECEIPT)).decisions[0].decision
        == "approved"
    )


def test_prepared_creation_after_observation_is_rejected():
    request = replace(_action_request(), expires_at=OBSERVED + timedelta(minutes=10))
    prepared = _row(
        "prepared",
        id=UUID(int=40),
        proposal_id=REQUEST,
        grant_id=None,
        claim_id=None,
        provider_name=None,
        receipt_id=None,
        state="open",
        admin_session_id=UUID(int=41),
        idempotency_key=IDEMPOTENCY,
        created_at=OBSERVED + timedelta(minutes=1),
        expires_at=OBSERVED + timedelta(minutes=5),
        executed_at=None,
    )
    with pytest.raises(INVALID):
        _verify(
            _action_row(request, status="pending", receipt_id=None),
            _evidence_row(request, "request"),
            prepared,
        )


def test_intended_memory_proposal_requires_exact_full_draft_commitment():
    memory = _memory_request()
    intended = _action_request(
        request_id=UUID(int=90),
        action="memory.propose",
        resource_type="memory",
        resource_id=memory.key.request_id,
        target_subject_id=ACTOR,
        memory_request=memory.key,
        memory_link_kind="intended_stage",
        memory_draft_commitment=memory.memory_draft_commitment,
    )
    rows = (
        _memory_row(memory, status="pending", decided=False),
        _evidence_row(memory, "request"),
        _action_row(intended, status="pending", receipt_id=None),
        _evidence_row(intended, "request"),
    )
    assert {request.key for request in _verify(*rows).requests} == {memory.key, intended.key}
    selection = approval_history_support_selection(_snapshot(*rows), keys=KEYS)
    assert selection[3] == (intended.key.request_id,)

    mismatched = _action_request(
        request_id=UUID(int=90),
        action="memory.propose",
        resource_type="memory",
        resource_id=memory.key.request_id,
        target_subject_id=ACTOR,
        memory_request=memory.key,
        memory_link_kind="intended_stage",
        memory_draft_commitment=_signer().commit_memory_draft(_memory_draft(UUID(int=99))),
    )
    with pytest.raises(INVALID):
        _verify(
            _memory_row(memory, status="pending", decided=False),
            _evidence_row(memory, "request"),
            _action_row(mismatched, status="pending", receipt_id=None),
            _evidence_row(mismatched, "request"),
        )


@pytest.mark.parametrize("cohort", ["underlying", "intention", "paired"])
@pytest.mark.parametrize("reader", ["verify", "selection"])
def test_unknown_nested_memory_draft_key_is_rejected_after_real_outer_authentication(
    cohort, reader
):
    known = _memory_request()
    known_intended = _action_request(
        request_id=UUID(int=90),
        action="memory.propose",
        resource_type="memory",
        resource_id=known.key.request_id,
        target_subject_id=ACTOR,
        memory_request=known.key,
        memory_link_kind="intended_stage",
        memory_draft_commitment=known.memory_draft_commitment,
    )

    def cohort_rows(memory, intention):
        result = []
        if cohort in {"underlying", "paired"}:
            result.extend(
                (
                    _memory_row(memory, status="pending", decided=False),
                    _evidence_row(memory, "request"),
                )
            )
        if cohort in {"intention", "paired"}:
            result.extend(
                (
                    _action_row(intention, status="pending", receipt_id=None),
                    _evidence_row(intention, "request"),
                )
            )
        return result

    known_rows = cohort_rows(known, known_intended)
    if reader == "verify":
        assert _verify(*known_rows).requests
    else:
        assert approval_history_support_selection(_snapshot(*known_rows), keys=KEYS)

    unknown = replace(
        known.memory_draft_commitment,
        key_id="unknown-memory-draft-key-v1",
    )
    memory = replace(known, memory_draft_commitment=unknown)
    intended = _action_request(
        request_id=UUID(int=90),
        action="memory.propose",
        resource_type="memory",
        resource_id=memory.key.request_id,
        target_subject_id=ACTOR,
        memory_request=memory.key,
        memory_link_kind="intended_stage",
        memory_draft_commitment=unknown,
    )
    rows = cohort_rows(memory, intended)

    with pytest.raises(INVALID):
        if reader == "verify":
            _verify(*rows)
        else:
            approval_history_support_selection(_snapshot(*rows), keys=KEYS)


def test_relationship_and_event_bindings_use_constant_time_digest_comparison(monkeypatch):
    calls = []
    original = hmac.compare_digest

    def observe(left, right):
        calls.append((left, right))
        return original(left, right)

    monkeypatch.setattr(hmac, "compare_digest", observe)
    memory = _memory_request()
    intended = _action_request(
        request_id=UUID(int=90),
        action="memory.propose",
        resource_type="memory",
        resource_id=memory.key.request_id,
        target_subject_id=ACTOR,
        memory_request=memory.key,
        memory_link_kind="intended_stage",
        memory_draft_commitment=memory.memory_draft_commitment,
    )
    action = _action_request(request_id=UUID(int=91))
    decision = _decision(action)
    closure = ApprovalClosureEvidence(
        intended.key,
        HOUSEHOLD,
        _signer().seal_request(intended).commitment,
        "subject_revoked",
        None,
        REVIEWED,
    )
    rows = (
        _memory_row(memory, status="pending", decided=False),
        _evidence_row(memory, "request"),
        _action_row(intended, status="pending", receipt_id=None),
        _evidence_row(intended, "request"),
        _evidence_row(closure, "closure"),
        _action_row(action, status="executed", receipt_id=RECEIPT),
        _evidence_row(action, "request"),
        _evidence_row(decision, "decision"),
    )

    assert len(_verify(*rows).requests) == 3
    assert memory.memory_draft_commitment is not None
    nested = memory.memory_draft_commitment.value_b64
    owning = _signer().seal_request(action).commitment.value_b64
    closed_owning = _signer().seal_request(intended).commitment.value_b64
    assert (nested, nested) in calls
    assert calls.count((owning, owning)) >= 2
    assert calls.count((closed_owning, closed_owning)) >= 2
