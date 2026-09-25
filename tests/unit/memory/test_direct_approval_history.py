"""Pure direct-memory approval-history semantics."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

import pytest
from tuntun_core.services.actions.approval_evidence import (
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
)
from tuntun_core.services.memory.direct_approval_history import DirectMemoryApprovalHistory

from tests.unit.actions import test_approval_evidence as evidence_support

ERRORS = (TypeError, ValueError, PermissionError)
ACTOR_ID = UUID(int=3)
GRANT_ID = UUID(int=92)


class _Storage:
    """Scripted interaction witness; it authenticates no request or authority."""

    def __init__(
        self,
        tx: object,
        request: object,
        *,
        read_error: BaseException | None = None,
        write_error: BaseException | None = None,
        slot: ApprovalDecisionEvidence | None = None,
    ) -> None:
        self.tx = tx
        self.request = request
        self.read_error = read_error
        self.write_error = write_error
        self.slot = slot
        self.reads: list[tuple[object, ApprovalRequestKey, UUID]] = []
        self.writes: list[tuple[object, ApprovalDecisionEvidence]] = []

    def require_existing_request_in_tx(
        self, tx: object, *, key: ApprovalRequestKey, household_id: UUID
    ) -> object:
        self.reads.append((tx, key, household_id))
        if self.read_error is not None:
            raise self.read_error
        return self.request

    def put_decision_in_tx(self, tx: object, value: ApprovalDecisionEvidence) -> None:
        value.__post_init__()
        if self.write_error is not None:
            raise self.write_error
        if self.slot is not None and value != self.slot:
            raise PermissionError("scripted immutable decision conflict")
        self.slot = value
        self.writes.append((tx, value))

    def __getattr__(self, name: str) -> object:
        raise AssertionError(f"unexpected storage operation: {name}")


def _service(
    *,
    request: object = ...,  # type: ignore[assignment]
    read_error: BaseException | None = None,
    write_error: BaseException | None = None,
    slot: ApprovalDecisionEvidence | None = None,
) -> tuple[DirectMemoryApprovalHistory, _Storage, object, ApprovalRequestEvidence]:
    canonical = evidence_support.memory()
    returned = canonical if request is ... else request
    tx = object()
    storage = _Storage(
        tx,
        returned,
        read_error=read_error,
        write_error=write_error,
        slot=slot,
    )
    service = DirectMemoryApprovalHistory(
        evidence=storage,  # type: ignore[arg-type]
        commitments=evidence_support.signer(),
    )
    return service, storage, tx, canonical


def _record(
    service: DirectMemoryApprovalHistory,
    tx: object,
    request: ApprovalRequestEvidence,
    *,
    decision: Literal["approved", "rejected"] = "approved",
    actor_subject_id: UUID = ACTOR_ID,
    reviewed_at: datetime | None = None,
    grant_consumed_at: datetime | None = None,
    grant_id: UUID = GRANT_ID,
    key: object = ...,
    household_id: object = ...,
) -> None:
    reviewed = reviewed_at or request.created_at + timedelta(seconds=3)
    consumed = grant_consumed_at or request.created_at - timedelta(seconds=1)
    service.record_direct_memory_decision_in_tx(  # type: ignore[arg-type]
        tx,
        key=request.key if key is ... else key,
        household_id=request.household_id if household_id is ... else household_id,
        decision=decision,
        actor_subject_id=actor_subject_id,
        reviewed_at=reviewed,
        grant_consumed_at=consumed,
        grant_id=grant_id,
    )


@pytest.mark.parametrize("decision", ["approved", "rejected"])
def test_direct_actor_equals_target_and_original_grant_time_is_retained(decision):
    service, storage, tx, request = _service()
    signer = evidence_support.signer()
    consumed = request.created_at - timedelta(seconds=1)
    reviewed = request.created_at + timedelta(seconds=2)

    _record(
        service,
        tx,
        request,
        decision=decision,
        actor_subject_id=request.target_subject_id,
        reviewed_at=reviewed,
        grant_consumed_at=consumed,
    )

    [(actual_tx, value)] = storage.writes
    assert actual_tx is tx
    assert value == ApprovalDecisionEvidence(
        request.key,
        request.household_id,
        signer.seal_request(request).commitment,
        decision,
        "direct_memory_decision",
        request.target_subject_id,
        reviewed,
        consumed,
        GRANT_ID,
        None,
        None,
        None,
        None,
    )
    assert value.key.version == request.key.version == 1
    assert (
        value.decision_action_id,
        value.claim_id,
        value.receipt_id,
        value.enrollment_id,
    ) == (None, None, None, None)
    assert signer.open_decision(signer.seal_decision(value)) == value


def test_exact_legacy_none_validates_then_skips_without_write():
    service, storage, tx, request = _service(request=None)

    _record(service, tx, request)

    assert storage.reads == [(tx, request.key, request.household_id)]
    assert storage.writes == []


@pytest.mark.parametrize("operation", ["read", "write"])
def test_storage_failure_propagates_same_object(operation):
    error = RuntimeError(f"{operation} failed")
    service, storage, tx, request = _service(
        read_error=error if operation == "read" else None,
        write_error=error if operation == "write" else None,
    )

    with pytest.raises(RuntimeError) as caught:
        _record(service, tx, request)

    assert caught.value is error
    assert storage.writes == []


class _Text(str):
    pass


class _DateTime(datetime):
    pass


def _bypassed_key(**changes: object) -> ApprovalRequestKey:
    canonical = evidence_support.memory().key
    value = object.__new__(ApprovalRequestKey)
    for field, field_value in {
        "namespace": canonical.namespace,
        "request_id": canonical.request_id,
        "version": canonical.version,
        **changes,
    }.items():
        object.__setattr__(value, field, field_value)
    return value


@pytest.mark.parametrize(
    "changes",
    [
        {"key": object()},
        {"key": ApprovalRequestKey("action", UUID(int=20), 1)},
        {"key": _bypassed_key(version=2)},
        {"household_id": "household"},
        {"actor_subject_id": "actor"},
        {"grant_id": "grant"},
        {"decision": "approve"},
        {"decision": _Text("approved")},
        {"reviewed_at": evidence_support.NOW.replace(tzinfo=None)},
        {"reviewed_at": evidence_support.NOW.astimezone(timezone(timedelta(hours=1)))},
        {"reviewed_at": _DateTime.fromtimestamp(evidence_support.NOW.timestamp(), UTC)},
        {"grant_consumed_at": evidence_support.NOW.replace(tzinfo=None)},
        {"grant_consumed_at": evidence_support.NOW.astimezone(timezone(timedelta(hours=1)))},
        {"grant_consumed_at": _DateTime.fromtimestamp(evidence_support.NOW.timestamp(), UTC)},
    ],
)
def test_invalid_scalar_and_frozen_model_bypass_fail_before_read(changes):
    service, storage, tx, request = _service()

    with pytest.raises(ERRORS):
        _record(service, tx, request, **changes)

    assert storage.reads == []
    assert storage.writes == []


def test_grant_at_review_is_allowed():
    service, storage, tx, request = _service()
    reviewed = request.created_at + timedelta(seconds=1)

    _record(service, tx, request, reviewed_at=reviewed, grant_consumed_at=reviewed)

    assert storage.writes[0][1].grant_consumed_at == reviewed


def test_grant_after_review_fails_before_read():
    service, storage, tx, request = _service()
    reviewed = request.created_at + timedelta(seconds=1)

    with pytest.raises(ValueError, match="decision precedes grant consumption"):
        _record(
            service,
            tx,
            request,
            reviewed_at=reviewed,
            grant_consumed_at=reviewed + timedelta(microseconds=1),
        )

    assert storage.reads == []
    assert storage.writes == []


@pytest.mark.parametrize(
    "returned",
    [
        object(),
        replace(evidence_support.memory(), key=ApprovalRequestKey("memory", UUID(int=999), 1)),
        replace(evidence_support.memory(), household_id=UUID(int=999)),
        replace(
            evidence_support.memory(),
            actor_subject_id=UUID(int=999),
            target_subject_id=UUID(int=999),
        ),
    ],
    ids=["wrong-type", "wrong-key", "wrong-household", "wrong-target"],
)
def test_wrong_returned_type_or_identity_fails_in_service_before_write(returned):
    service, storage, tx, request = _service(request=returned)

    with pytest.raises(ERRORS):
        _record(service, tx, request)

    assert storage.reads == [(tx, request.key, request.household_id)]
    assert storage.writes == []


def test_returned_frozen_model_bypass_is_revalidated_before_write():
    returned = evidence_support.memory()
    object.__setattr__(returned, "created_at", returned.created_at.replace(tzinfo=None))
    service, storage, tx, request = _service(request=returned)

    with pytest.raises(ValueError):
        _record(service, tx, request)

    assert storage.reads == [(tx, request.key, request.household_id)]
    assert storage.writes == []


def test_actor_other_than_authenticated_request_target_is_denied():
    service, storage, tx, request = _service()

    with pytest.raises(PermissionError, match="direct memory decision actor mismatch"):
        _record(service, tx, request, actor_subject_id=UUID(int=999))

    assert storage.reads == [(tx, request.key, request.household_id)]
    assert storage.writes == []


@pytest.mark.parametrize(
    "position",
    ["just_before_creation", "at_expiry", "after_expiry"],
)
def test_review_outside_request_interval_is_denied(position):
    service, storage, tx, request = _service()
    reviewed = {
        "just_before_creation": request.created_at - timedelta(microseconds=1),
        "at_expiry": request.expires_at,
        "after_expiry": request.expires_at + timedelta(microseconds=1),
    }[position]

    with pytest.raises(PermissionError, match="memory approval review interval invalid"):
        _record(
            service,
            tx,
            request,
            reviewed_at=reviewed,
            grant_consumed_at=reviewed,
        )

    assert storage.reads == [(tx, request.key, request.household_id)]
    assert storage.writes == []


@pytest.mark.parametrize("position", ["at_creation", "just_before_expiry"])
def test_request_interval_includes_creation_and_excludes_only_expiry(position):
    service, storage, tx, request = _service()
    reviewed = {
        "at_creation": request.created_at,
        "just_before_expiry": request.expires_at - timedelta(microseconds=1),
    }[position]

    _record(service, tx, request, reviewed_at=reviewed, grant_consumed_at=reviewed)

    assert storage.writes[0][1].reviewed_at == reviewed


def test_same_fact_retry_sends_exact_same_immutable_value():
    service, storage, tx, request = _service()

    _record(service, tx, request)
    _record(service, tx, request)

    assert len(storage.writes) == 2
    assert storage.writes[0][1] == storage.writes[1][1]
    assert storage.writes[0][1] is not storage.writes[1][1]


@pytest.mark.parametrize("change", ["grant", "time", "decision"])
def test_changed_replay_is_rejected_by_strict_scripted_slot(change):
    service, storage, tx, request = _service()
    _record(service, tx, request)
    first = storage.slot
    kwargs = {
        "grant": {"grant_id": UUID(int=94)},
        "time": {
            "reviewed_at": request.created_at + timedelta(seconds=4),
            "grant_consumed_at": request.created_at - timedelta(seconds=1),
        },
        "decision": {"decision": "rejected"},
    }[change]

    with pytest.raises(PermissionError, match="scripted immutable decision conflict"):
        _record(service, tx, request, **kwargs)

    assert storage.slot is first
    assert len(storage.writes) == 1


class _CommitmentProxy:
    def __init__(self, wrapped: ApprovalEvidenceCommitments) -> None:
        self.wrapped = wrapped

    def seal_request(self, value: ApprovalRequestEvidence):
        return self.wrapped.seal_request(value)


def test_constructor_requires_exact_commitments():
    _, storage, _, _ = _service()

    with pytest.raises(TypeError, match="exact approval commitments required"):
        DirectMemoryApprovalHistory(
            evidence=storage,  # type: ignore[arg-type]
            commitments=_CommitmentProxy(evidence_support.signer()),  # type: ignore[arg-type]
        )
