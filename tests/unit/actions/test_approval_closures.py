from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import pytest
from tuntun_core.services.actions.approval_closures import ApprovalClosureHistory
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestKey,
)
from tuntun_core.services.storage_time import utc_storage

from tests.unit.actions import test_approval_evidence as evidence_support

CLOSED_AT = datetime(2026, 9, 22, 4, 5, 6, 789012, tzinfo=UTC)


class _StringSubclass(str):
    pass


class _UUIDSubclass(UUID):
    pass


class _DatetimeSubclass(datetime):
    pass


class _SignerSubclass(ApprovalEvidenceCommitments):
    pass


class _ScriptedEvidence:
    """Narrow interaction script, not an authority or persistence substitute."""

    def __init__(
        self,
        *,
        tx: object,
        expected_key: ApprovalRequestKey,
        expected_household_id: UUID,
        returned_request: object,
        read_error: Exception | None = None,
        write_error: Exception | None = None,
    ) -> None:
        self.tx = tx
        self.expected_key = expected_key
        self.expected_household_id = expected_household_id
        self.returned_request = returned_request
        self.read_error = read_error
        self.write_error = write_error
        self.calls: list[str] = []
        self.writes: list[ApprovalClosureEvidence] = []

    def require_existing_request_in_tx(
        self, tx: object, *, key: ApprovalRequestKey, household_id: UUID
    ) -> object:
        assert tx is self.tx
        assert key == self.expected_key
        assert household_id == self.expected_household_id
        self.calls.append("read")
        if self.read_error is not None:
            raise self.read_error
        return self.returned_request

    def put_closure_in_tx(self, tx: object, value: ApprovalClosureEvidence) -> None:
        assert tx is self.tx
        assert self.calls == ["read"]
        assert type(value) is ApprovalClosureEvidence
        value.__post_init__()
        self.calls.append("write")
        self.writes.append(value)
        if self.write_error is not None:
            raise self.write_error

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"unexpected evidence operation: {name}")


def _harness(
    returned_request: object,
    *,
    key: ApprovalRequestKey | None = None,
    household_id: UUID | None = None,
    read_error: Exception | None = None,
    write_error: Exception | None = None,
) -> tuple[ApprovalClosureHistory, _ScriptedEvidence, object]:
    request = evidence_support.request()
    expected_key = key or request.key
    expected_household_id = household_id or request.household_id
    tx = object()
    evidence = _ScriptedEvidence(
        tx=tx,
        expected_key=expected_key,
        expected_household_id=expected_household_id,
        returned_request=returned_request,
        read_error=read_error,
        write_error=write_error,
    )
    service = ApprovalClosureHistory(evidence=evidence, commitments=evidence_support.signer())
    return service, evidence, tx


def _preserve(
    service: ApprovalClosureHistory,
    tx: object,
    request: object,
    *,
    cause: object = "subject_revoked",
    actor_subject_id: object = None,
    closed_at: object = CLOSED_AT,
) -> None:
    service.preserve_first_closure_in_tx(
        tx,
        namespace=request.key.namespace,
        request_id=request.key.request_id,
        request_version=request.key.version,
        household_id=request.household_id,
        cause=cause,
        actor_subject_id=actor_subject_id,
        closed_at=closed_at,
    )


@pytest.mark.parametrize(
    "request_factory,cause,actor_subject_id",
    [
        (evidence_support.request, "subject_revoked", None),
        (evidence_support.memory, "subject_revoked", None),
        (evidence_support.request, "consent_revoked", UUID(int=40)),
        (evidence_support.memory, "consent_revoked", UUID(int=41)),
        (evidence_support.request, "profile_deleted", UUID(int=42)),
        (evidence_support.memory, "profile_deleted", UUID(int=43)),
    ],
)
def test_authenticates_and_writes_fixed_closure_semantics(request_factory, cause, actor_subject_id):
    request = request_factory()
    service, evidence, tx = _harness(request, key=request.key, household_id=request.household_id)

    _preserve(
        service,
        tx,
        request,
        cause=cause,
        actor_subject_id=actor_subject_id,
    )

    assert evidence.calls == ["read", "write"]
    assert len(evidence.writes) == 1
    actual = evidence.writes[0]
    assert actual.key == request.key
    assert actual.household_id == request.household_id
    assert actual.request_commitment == evidence_support.signer().seal_request(request).commitment
    assert actual.cause == cause
    assert actual.actor_subject_id == actor_subject_id
    assert actual.closed_at is CLOSED_AT
    if actor_subject_id is not None:
        assert actor_subject_id != request.actor_subject_id


def test_only_authenticated_canonical_legacy_none_skips_write():
    request = evidence_support.request()
    service, evidence, tx = _harness(None, key=request.key, household_id=request.household_id)

    _preserve(service, tx, request)

    assert evidence.calls == ["read"]
    assert evidence.writes == []


@pytest.mark.parametrize(
    "field,value",
    [
        ("namespace", "other"),
        ("namespace", _StringSubclass("action")),
        ("request_id", "00000000-0000-0000-0000-000000000000"),
        ("request_id", _UUIDSubclass(int=0)),
        ("request_version", True),
        ("request_version", 0),
        ("request_version", 2),
        ("household_id", "00000000-0000-0000-0000-000000000002"),
        ("household_id", _UUIDSubclass(int=2)),
        ("cause", "other"),
        ("cause", _StringSubclass("subject_revoked")),
        ("closed_at", CLOSED_AT.replace(tzinfo=None)),
        ("closed_at", CLOSED_AT.astimezone(timezone(timedelta(hours=1)))),
        ("closed_at", _DatetimeSubclass.fromtimestamp(CLOSED_AT.timestamp(), UTC)),
        ("closed_at", "2026-09-22T04:05:06.789012Z"),
    ],
)
def test_invalid_scalars_are_rejected_before_evidence_read(field, value):
    request = evidence_support.request()
    service, evidence, tx = _harness(request, key=request.key, household_id=request.household_id)
    arguments = {
        "namespace": request.key.namespace,
        "request_id": request.key.request_id,
        "request_version": request.key.version,
        "household_id": request.household_id,
        "cause": "subject_revoked",
        "actor_subject_id": None,
        "closed_at": CLOSED_AT,
    }
    arguments[field] = value

    with pytest.raises(ValueError):
        service.preserve_first_closure_in_tx(tx, **arguments)

    assert evidence.calls == []
    assert evidence.writes == []


@pytest.mark.parametrize(
    "cause,actor_subject_id",
    [
        ("subject_revoked", UUID(int=50)),
        ("consent_revoked", None),
        ("consent_revoked", "guardian"),
        ("profile_deleted", None),
        ("profile_deleted", _UUIDSubclass(int=51)),
    ],
)
def test_cause_actor_grammar_is_rejected_before_evidence_read(cause, actor_subject_id):
    request = evidence_support.request()
    service, evidence, tx = _harness(request, key=request.key, household_id=request.household_id)

    with pytest.raises(ValueError):
        _preserve(
            service,
            tx,
            request,
            cause=cause,
            actor_subject_id=actor_subject_id,
        )

    assert evidence.calls == []
    assert evidence.writes == []


def test_year_1_follows_canonical_storage_time_domain_before_evidence_read():
    early = datetime(1, 1, 1, tzinfo=UTC)
    request = evidence_support.request()
    service, evidence, tx = _harness(request, key=request.key, household_id=request.household_id)

    if len(utc_storage(early)) == 27:
        _preserve(service, tx, request, closed_at=early)
        assert evidence.calls == ["read", "write"]
        assert evidence.writes[0].closed_at is early
    else:
        with pytest.raises(ValueError):
            _preserve(service, tx, request, closed_at=early)

        assert evidence.calls == []
        assert evidence.writes == []


def test_year_9999_utc_boundary_is_forwarded_unchanged():
    boundary = datetime(9999, 12, 31, 23, 59, 59, 999999, tzinfo=UTC)
    request = evidence_support.request()
    service, evidence, tx = _harness(request, key=request.key, household_id=request.household_id)

    _preserve(service, tx, request, closed_at=boundary)

    assert evidence.writes[0].closed_at is boundary


@pytest.mark.parametrize(
    "returned_request",
    [object(), evidence_support.signer().seal_request(evidence_support.request())],
)
def test_returned_request_must_be_exact(returned_request):
    request = evidence_support.request()
    service, evidence, tx = _harness(
        returned_request, key=request.key, household_id=request.household_id
    )

    with pytest.raises(TypeError, match="exact approval request required"):
        _preserve(service, tx, request)

    assert evidence.calls == ["read"]
    assert evidence.writes == []


@pytest.mark.parametrize("field", ["key", "household_id"])
def test_returned_request_identity_must_match_requested_identity(field):
    requested = evidence_support.request()
    replacement = ApprovalRequestKey("action", UUID(int=70), 1) if field == "key" else UUID(int=71)
    returned = replace(requested, **{field: replacement})
    service, evidence, tx = _harness(
        returned, key=requested.key, household_id=requested.household_id
    )

    with pytest.raises(PermissionError, match="approval closure request mismatch"):
        _preserve(service, tx, requested)

    assert evidence.calls == ["read"]
    assert evidence.writes == []


def test_malformed_selected_request_is_not_suppressed():
    request = evidence_support.request()
    object.__setattr__(request, "household_id", "malformed")
    expected = evidence_support.request()
    service, evidence, tx = _harness(request, key=expected.key, household_id=expected.household_id)

    with pytest.raises(ValueError):
        _preserve(service, tx, expected)

    assert evidence.calls == ["read"]
    assert evidence.writes == []


@pytest.mark.parametrize("phase", ["read", "write"])
def test_evidence_errors_propagate_with_identity(phase):
    request = evidence_support.request()
    error = RuntimeError(f"{phase} failed")
    service, evidence, tx = _harness(
        request,
        key=request.key,
        household_id=request.household_id,
        read_error=error if phase == "read" else None,
        write_error=error if phase == "write" else None,
    )

    with pytest.raises(RuntimeError) as caught:
        _preserve(service, tx, request)

    assert caught.value is error
    assert evidence.calls == (["read"] if phase == "read" else ["read", "write"])


@pytest.mark.parametrize(
    "commitments",
    [
        object(),
        _SignerSubclass(evidence_support.primitive()),
    ],
)
def test_constructor_rejects_non_exact_signer_before_evidence_access(commitments):
    evidence = _ScriptedEvidence(
        tx=object(),
        expected_key=evidence_support.request().key,
        expected_household_id=evidence_support.request().household_id,
        returned_request=evidence_support.request(),
    )

    with pytest.raises(TypeError, match="exact approval evidence commitments required"):
        ApprovalClosureHistory(evidence=evidence, commitments=commitments)

    assert evidence.calls == []
    assert evidence.writes == []
