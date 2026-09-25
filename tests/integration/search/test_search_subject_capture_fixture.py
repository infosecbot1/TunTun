"""Qualify real subject-capture fixture roots, not cloud or durable cleanup."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.sessions.manager import SessionAdmission

from tests.fixtures.search_status_owned import _NoResources
from tests.fixtures.search_subject_capture import (
    _CAPTURE_FIXTURE_CUSTODY,
    search_subject_capture,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

__all__ = ["database", "route_clock"]
pytestmark = pytest.mark.asyncio


def _roots(database, clock, *, one_turn=True, private_authority=False, closed=False):
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    privacy = PrivacyAuthorityStore(database.process_epoch) if private_authority else None
    if privacy is not None and not closed:
        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
    tracker = PrivacyOperationTracker(privacy, max_turns=2)
    turn = uuid4()
    admission = SessionAdmission(
        uuid4(),
        turn,
        context_session_id=turn if one_turn else uuid4(),
        one_turn_context=one_turn,
    )
    return bridge, tracker, admission, privacy


def _assert_terminal_capture(database, capture):
    assert capture.session_finished and capture.body_released
    assert capture.sessions.active is None
    assert capture.sessions.inflight_operation_count == 0
    assert capture.finish_task is not None and capture.finish_task.done()
    assert not capture.finish_task.cancelled() and capture.finish_task.result() is None
    assert any(task is capture.finish_task for task in database.additional_cleanup_tasks)
    assert not any(retained is capture for retained in _CAPTURE_FIXTURE_CUSTODY)
    assert capture.cleanup_errors == database.additional_cleanup_errors == []
    assert capture.bridge._subject_preparation is None
    assert not database.factory._transaction_lock.locked()
    assert database.factory._active_owner is None
    assert not database.factory.terminal_cleanup_quarantined
    database.process_lease.require_held()


@pytest.mark.parametrize("one_turn", [True, False])
@pytest.mark.parametrize("private_authority", [False, True])
async def test_capture_keeps_real_sql_identity_and_caller_privacy_roots(
    database, route_clock, one_turn, private_authority
):
    bridge, tracker, admission, privacy = _roots(
        database, route_clock, one_turn=one_turn, private_authority=private_authority
    )
    originals = []
    async with search_subject_capture(
        database, route_clock, bridge, tracker, admission, originals=originals
    ) as capture:
        assert capture.sessions.active == admission
        assert capture.sessions._coordinator.operations is tracker
        assert capture.sessions._coordinator.privacy_authority is privacy
        assert tracker.authority is privacy
        if privacy is not None:
            assert capture.source_privacy is privacy
        else:
            assert capture.source_privacy is not None and tracker.authority is None
        assert not capture.source_privacy.is_closed
        assert capture.source_privacy.state_snapshot().process_epoch == database.process_epoch
        assert capture.adult is not None and capture.adult.profile_class is ProfileClass.ADULT
        assert capture.subject.subject_id == capture.adult.id
        assert capture.subject.household_id == admission.household_id
        assert capture.subject.subject_authority_generation == capture.adult.authority_generation
        assert capture.subject.profile_class is ProfileClass.ADULT
        assert bridge._subject_for_context(admission.turn_id, capture.context) is capture.subject
        assert bridge._subject_source is capture.source
        assert capture.setup_complete and not capture.session_finished
        assert any(retained is capture for retained in _CAPTURE_FIXTURE_CUSTODY)
        assert capture.setup_originals and originals == []
        assert all(original.terminal_release_complete for original in capture.setup_originals)
        snapshot = dict(await _snapshot(database))
        assert len(snapshot["subjects"]) == 1
        assert snapshot["subjects"][0][0:2] == (
            str(capture.adult.id),
            str(admission.household_id),
        )
        assert snapshot["search_status_current"] == snapshot["search_status_route_index"] == ()
        assert capture.finish_task is None and capture.record is None
        database.process_lease.require_held()
    _assert_terminal_capture(database, capture)


async def test_capture_transfers_exact_context_to_actual_handoff_without_cleanup_proof(
    database, route_clock
):
    bridge, tracker, admission, _privacy = _roots(database, route_clock)
    async with search_subject_capture(
        database, route_clock, bridge, tracker, admission, originals=[]
    ) as capture:
        with pytest.raises(PermissionError):
            bridge._subject_for_context(admission.turn_id, replace(capture.context))
        handoff = _OperationHandoff(
            tracker,
            lambda turn: capture.sessions.active if turn == admission.turn_id else None,
            _NoResources(),
            _NoResources(),
            status=bridge,
            uow_factory=database.factory,
            status_repository=SqlSearchStatusRepository(
                budget_evidence=BudgetEvidenceService(b"c" * 32, "capture-fixture-v1", route_clock),
                clock=route_clock,
                status=bridge._worker_facet(),
            ),
        )
        record = handoff.begin(admission.turn_id, provider_context=capture.context)
        capture.record = record
        permit = handoff.status_start(record)
        assert permit._subject is capture.subject
        assert record.admission == capture.sessions.active
        assert record.status.cursor is None and record.cleanup is None
        lease = record.lease
        assert lease is not None
    _assert_terminal_capture(database, capture)
    assert record.lease is lease and record.cleanup is None
    assert record.status.cursor is None and not record.status.retired


async def test_capture_preserves_primary_body_exception_after_actual_session_barrier(
    database, route_clock
):
    bridge, tracker, admission, _privacy = _roots(database, route_clock, one_turn=False)
    primary = RuntimeError("deliberate body failure")
    with pytest.raises(RuntimeError) as caught:
        async with search_subject_capture(
            database, route_clock, bridge, tracker, admission, originals=[]
        ) as capture:
            raise primary
    assert caught.value is primary
    _assert_terminal_capture(database, capture)


async def test_capture_never_reopens_a_passed_closed_privacy_authority(database, route_clock):
    bridge, tracker, admission, privacy = _roots(
        database, route_clock, private_authority=True, closed=True
    )
    before, observation = await _snapshot(database), privacy.state_snapshot()
    custody_before = tuple(_CAPTURE_FIXTURE_CUSTODY)
    with pytest.raises(PermissionError, match="^privacy_authority_closed$"):
        async with search_subject_capture(
            database, route_clock, bridge, tracker, admission, originals=[]
        ):
            pytest.fail("closed authority admitted capture")
    assert privacy.state_snapshot() == observation and privacy.is_closed
    assert tuple(_CAPTURE_FIXTURE_CUSTODY) == custody_before
    assert bridge._subject_source is None and bridge._slot is None
    assert await _snapshot(database) == before
    assert database.additional_cleanup_tasks == database.additional_cleanup_errors == []
