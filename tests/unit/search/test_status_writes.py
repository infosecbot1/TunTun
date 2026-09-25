"""Private identity values and actual admission ownership, without SQL authority."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from dataclasses import FrozenInstanceError, fields, replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.search.operation_handoff import _Cleanup, _OperationHandoff, _Record
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    SearchStatusStartPermit,
    _Candidate,
    _RouteRemovalToken,
    _SearchStatusBridge,
    _SourceIds,
)
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_core.workflows.conversation import SearchCloseReason
from tuntun_testing.fake_clock import FakeClock

NOW = datetime(2026, 9, 23, 1, 2, 3, tzinfo=UTC)


class _ResourceLifecycle:
    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        del turn_id, reason

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
        raise AssertionError("isolated ownership probe cannot perform owned route cleanup")


def _forbidden_receipt_factory():
    raise AssertionError("isolated ownership probe cannot open receipt storage")


class _ForbiddenReceiptWriter:
    def transition_in_uow(
        self, uow, *, key, expected_revision, phase, validation_entered, event, ownership
    ):
        raise AssertionError("isolated ownership probe cannot write receipt close")

    def capture_route_removal_in_uow(
        self, db: UnitOfWorkProtocol, *, preparation: _RouteRemovalToken
    ) -> None:
        raise AssertionError("isolated ownership probe cannot capture route removal")

    def remove_route_source_in_uow(
        self, db: UnitOfWorkProtocol, *, ownership: SearchStatusMutationPermit
    ) -> None:
        raise AssertionError("isolated ownership probe cannot remove route source")


@pytest.fixture
def owner() -> Iterator[tuple[_OperationHandoff, SessionAdmission, FakeClock]]:
    tracker = PrivacyOperationTracker(None, max_turns=2)
    admission = SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4())
    clock = FakeClock(NOW)
    bridge = _SearchStatusBridge(process_epoch=uuid4(), clock=clock)

    def resolve(turn_id: UUID) -> SessionAdmission:
        if turn_id != admission.turn_id:
            raise PermissionError("search_admission_unavailable")
        return admission

    handoff = _OperationHandoff(
        tracker,
        resolve,
        _ResourceLifecycle(),
        _ResourceLifecycle(),
        status=bridge,
        uow_factory=_forbidden_receipt_factory,
        status_repository=_ForbiddenReceiptWriter(),
    )
    # Admission is loop-affine, so each async test admits before begin.
    yield handoff, admission, clock


def _begin(owner: tuple[_OperationHandoff, SessionAdmission, FakeClock]) -> Any:
    handoff, admission, _ = owner
    handoff.operations.admit_turn(
        household_id=admission.household_id, turn_id=admission.turn_id, permit=None
    )
    return handoff.begin(admission.turn_id)


def _release_test_body(record: Any) -> None:
    # Teardown releases the actual privacy lifetime; this is NOT bridge completion.
    if record.lease is not None:
        record.lease.finish_body()


@pytest.mark.parametrize("permit_type", [SearchStatusStartPermit, SearchStatusMutationPermit])
def test_permits_are_opaque_frozen_slotted_identity_values(permit_type: Any) -> None:
    with pytest.raises(TypeError):
        permit_type()
    params = permit_type.__dataclass_params__
    assert params.frozen and not params.init and not params.eq and not params.repr
    assert "__dict__" not in permit_type.__slots__


def test_private_records_have_only_the_accepted_fields() -> None:
    assert tuple(field.name for field in fields(SearchStatusStartPermit)) == (
        "_issuer_id",
        "_process_epoch",
        "_owner_nonce",
        "_household_id",
        "_operation_id",
        "_turn_id",
        "_context_session_id",
        "_admitted_at",
        "_subject",
        "_predecessor",
    )
    assert tuple(field.name for field in fields(SearchStatusMutationPermit)) == (
        "_issuer_id",
        "_process_epoch",
        "_owner_nonce",
        "_owner_kind",
        "_key",
        "_expected_revision",
        "_event",
        "_sources",
        "_source_fence",
        "_turn_id",
        "_context_session_id",
        "_cause_generation",
        "_causes",
        "_reservation_input",
        "_route_input",
        "_receipt_input",
    )
    assert tuple(field.name for field in fields(_SourceIds)) == (
        "reservation_id",
        "route_authorization_id",
        "receipt_id",
        "provider_call_id",
        "cost_ledger_id",
        "decision_audit_receipt_id",
    )
    assert tuple(field.name for field in fields(_Candidate)) == (
        "effect",
        "key",
        "revision",
        "phase",
        "validation_entered",
        "cleanup_complete",
        "sources",
        "terminal_source_kind",
        "terminal_source_id",
        "removed_source_fence",
        "removed_operation_key",
        "removed_operation_revision",
    )
    for record_type in (_SourceIds, _Candidate):
        assert "__post_init__" not in vars(record_type)
        assert record_type.__dataclass_params__.frozen
        assert "__dict__" not in record_type.__slots__


@pytest.mark.asyncio
async def test_real_begin_captures_one_start_identity_and_trusted_time(owner: Any) -> None:
    handoff, admission, clock = owner
    record = _begin(owner)
    try:
        permit = handoff.status_start(record)
        assert handoff.status_start(record) is permit
        assert type(permit) is SearchStatusStartPermit
        assert permit._household_id == admission.household_id
        assert permit._turn_id == admission.turn_id
        assert permit._context_session_id == admission.context_session_id
        assert type(permit._operation_id) is UUID and permit._operation_id.int != 0
        assert permit._admitted_at == NOW
        assert clock.calls == ("now",)
        assert not hasattr(permit, "__dict__")
        with pytest.raises(FrozenInstanceError):
            permit._turn_id = uuid4()
        with pytest.raises(PermissionError):
            handoff.begin(admission.turn_id)
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
async def test_record_possession_in_another_task_is_not_body_ownership(owner: Any) -> None:
    handoff, _, _ = owner
    record = _begin(owner)
    try:
        permit = handoff.status_start(record)

        async def outsider() -> None:
            with pytest.raises(PermissionError):
                handoff.status_start(record)
            with pytest.raises(PermissionError):
                handoff.check(record)
            with pytest.raises(PermissionError):
                handoff.status_acknowledge(record, permit)

        await asyncio.create_task(outsider())
        assert handoff.status_start(record) is permit
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
async def test_equal_copied_record_is_not_the_current_owner(owner: Any) -> None:
    handoff, _, _ = owner
    record = _begin(owner)
    try:
        copied = replace(record)
        with pytest.raises(PermissionError):
            handoff.status_start(copied)
        with pytest.raises(PermissionError):
            handoff.check(copied)
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
async def test_unbound_ack_is_unclaimed_and_cannot_supply_an_outcome(owner: Any) -> None:
    handoff, _, _ = owner
    record = _begin(owner)
    try:
        permit = handoff.status_start(record)
        assert handoff.status_acknowledge(record, permit) == "unclaimed"
        with pytest.raises(TypeError):
            handoff.status_acknowledge(record, permit, outcome="committed")
        with pytest.raises(PermissionError):
            handoff.status_retry(record, permit)
    finally:
        _release_test_body(record)


@pytest.mark.asyncio
async def test_private_disposition_cannot_supply_terminal_source_proof(owner: Any) -> None:
    handoff, _, _ = owner
    record = _begin(owner)
    assert handoff.finish(record, "SUCCEEDED") is None
    assert record.lease is None
    assert handoff.operations._entries == {}
    replacement = SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4())
    handoff.operations.admit_turn(
        household_id=replacement.household_id, turn_id=replacement.turn_id, permit=None
    )
    handoff.resolve_admission = lambda _: replacement
    with pytest.raises(PermissionError):
        handoff.begin(replacement.turn_id)


@pytest.mark.asyncio
async def test_failed_slot_initialization_unwinds_new_privacy_lease() -> None:
    class BrokenClock:
        def now(self) -> datetime:
            raise ValueError("trusted clock unavailable")

    tracker = PrivacyOperationTracker(None)
    admission = SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4())
    tracker.admit_turn(household_id=admission.household_id, turn_id=admission.turn_id, permit=None)
    handoff = _OperationHandoff(
        tracker,
        lambda _: admission,
        _ResourceLifecycle(),
        _ResourceLifecycle(),
        status=_SearchStatusBridge(process_epoch=uuid4(), clock=BrokenClock()),
        uow_factory=_forbidden_receipt_factory,
        status_repository=_ForbiddenReceiptWriter(),
    )
    with pytest.raises(ValueError, match="trusted clock unavailable"):
        handoff.begin(admission.turn_id)
    assert tracker._entries == {}
    assert handoff.current is None


def test_worker_facet_exposes_only_ordinary_and_route_repository_operations() -> None:
    facet = _SearchStatusBridge(process_epoch=uuid4(), clock=FakeClock(NOW))._worker_facet()
    methods = {
        name
        for name, value in vars(type(facet)).items()
        if callable(value) and not name.startswith("__")
    }
    assert methods == {
        "require_start_process",
        "subject_for_start",
        "claim",
        "require_claim",
        "_record_candidate",
        "_record_inserted_receipt",
        "receipt_witness",
        "start_predecessor",
        "require_route_original",
        "_record_route_capture",
        "route_removal_write_capture",
        "claim_route_removal",
        "require_route_removal_claim",
        "_record_route_removal_candidate",
    }
    assert not hasattr(facet, "make_lifecycle_permit")
    assert not hasattr(facet, "make_restart_permit")
    assert not hasattr(facet, "pre_cancel")


@pytest.mark.asyncio
async def test_actual_request_keeps_six_causes_and_only_two_resource_buckets(owner: Any) -> None:
    handoff, _, _ = owner
    record = _begin(owner)
    cleanup = handoff._request(record, "error")
    try:
        assert record.closing
        assert cleanup.causes == {"error"}
        assert cleanup.cause_generation == 1
        for generation, reason in enumerate(
            ("cancel", "privacy_shield", "restart", "session_end", "stop"), start=2
        ):
            assert handoff._request(record, reason) is cleanup
            assert cleanup.cause_generation == generation
        assert cleanup.causes == {
            "error",
            "cancel",
            "privacy_shield",
            "restart",
            "session_end",
            "stop",
        }
        assert set(cleanup.scopes) == {False, True}
        for reason in cleanup.causes.copy():
            assert handoff._request(record, reason) is cleanup
        assert cleanup.cause_generation == 6
        assert cleanup.acknowledged_cause_generation == 0
    finally:
        # Stop the existing cleanup wrapper before it starts. No simulated success.
        cleanup.owner.cancel()
        await asyncio.gather(cleanup.owner, return_exceptions=True)
        _release_test_body(record)


@pytest.mark.asyncio
async def test_unknown_close_cause_rejects_before_fencing_or_cleanup_creation(owner: Any) -> None:
    handoff, _, _ = owner
    record = _begin(owner)
    try:
        with pytest.raises((TypeError, ValueError)):
            handoff._request(record, "invented")
        assert record.cleanup is None
        assert not record.closing
        handoff.check(record)
    finally:
        # RED must also settle an unexpectedly created existing cleanup task.
        if record.cleanup is not None and record.cleanup.owner is not None:
            record.cleanup.owner.cancel()
            await asyncio.gather(record.cleanup.owner, return_exceptions=True)
        _release_test_body(record)
