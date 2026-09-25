"""Record-free qualification of capture borrowing a caller's native session."""

from __future__ import annotations

import asyncio
import threading
from contextlib import contextmanager
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.identity_repositories import SqlProfileRepository
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.personalized_turn_context import PersonalizedTurnContextProvider
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator

from tests.fixtures import search_subject_capture as support
from tests.identity_support import task1_test_identity_keys
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

__all__ = ["database", "route_clock"]
pytestmark = pytest.mark.asyncio


def _require_api():
    for name in (
        "prepare_borrowed_search_subject_capture",
        "release_borrowed_search_subject_context",
        "observe_borrowed_cleanup_tasks",
        "close_borrowed_search_subject_capture",
    ):
        assert callable(getattr(support, name, None)), f"missing borrowed capture API: {name}"
    assert isinstance(support._BORROWED_CAPTURE_CUSTODY, list)


async def _native_roots(database, clock, *, one_turn=True, reachy=None):
    privacy = PrivacyAuthorityStore(database.process_epoch)
    privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
    tracker = PrivacyOperationTracker(privacy)
    budget = support._Budget()
    coordinator = TurnCoordinator(
        budget,
        support._Reachy() if reachy is None else reachy,
        clock,
        privacy_authority=privacy,
        operations=tracker,
    )
    sessions = SessionManager(coordinator)
    admission = await sessions.open(
        uuid4(), uuid4(), context_session_id=None if one_turn else uuid4()
    )
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    process_binding = _SearchProcessBinding(
        lease=database.process_lease,
        factory=database.factory,
        database=database.path,
        epoch=database.process_epoch,
    )
    bridge._configure_process_binding(process_binding)
    return SimpleNamespace(
        database=database,
        clock=clock,
        bridge=bridge,
        process_binding=process_binding,
        sessions=sessions,
        coordinator=coordinator,
        tracker=tracker,
        privacy=privacy,
        admission=admission,
        turn_binding=coordinator._operation_binding,
        budget=budget,
        originals=[],
    )


def _inputs(roots, monkeypatch):
    return {
        name: getattr(roots, name)
        for name in (
            "database",
            "clock",
            "bridge",
            "sessions",
            "coordinator",
            "tracker",
            "privacy",
            "admission",
            "originals",
        )
    } | {"monkeypatch": monkeypatch}


def _capture_for(roots):
    (capture,) = [
        item
        for item in support._BORROWED_CAPTURE_CUSTODY
        if item.database is roots.database and item.sessions is roots.sessions
    ]
    return capture


def _root_snapshot(roots):
    sessions, coordinator, tracker, bridge = (
        roots.sessions,
        roots.coordinator,
        roots.tracker,
        roots.bridge,
    )
    return (
        sessions._coordinator,
        sessions._active,
        sessions._deferred,
        tuple(sessions._operations.items()),
        tuple(sessions._context_leases.items()),
        tuple(sessions._turn_context_sessions.items()),
        frozenset(sessions._ending_turns),
        frozenset(sessions._ending_context_sessions),
        sessions._session_end_handlers,
        coordinator._active,
        coordinator._operation_binding,
        coordinator._operation_drain,
        coordinator.state,
        coordinator.operations,
        coordinator.privacy_authority,
        tuple(coordinator._cancelling.items()),
        frozenset(coordinator._background),
        tracker._loop,
        tracker._thread,
        tuple((key, state, state.binding, state.drain) for key, state in tracker._turns.items()),
        tuple(
            (
                key,
                entry,
                entry.body_open,
                entry.task,
                entry.token,
                entry.callback,
                tuple(entry.retained.items()),
            )
            for key, entry in tracker._entries.items()
        ),
        tracker._fault,
        tracker._fault_count,
        roots.privacy.state_snapshot(),
        bridge._process_binding,
        bridge._subject_source,
        bridge._subject_preparation,
        bridge._slot,
    )


@contextmanager
def _entry_audit(roots, monkeypatch):
    """Observe complete allocation/entry without repairing helper custody."""
    factory = roots.database.factory
    make, enter = AsyncUnitOfWorkFactory.__call__, AsyncUnitOfWork.__aenter__
    owner = asyncio.current_task()
    allocations, entries = [], []

    def observe_make(selected, *args, **kwargs):
        original = make(selected, *args, **kwargs)
        if selected is factory and asyncio.current_task() is owner:
            allocations.append(original)
        return original

    async def observe_enter(original):
        if original._engine is factory._engine and asyncio.current_task() is owner:
            capture = _capture_for(roots)
            assert sum(item is original for item in allocations) == 1
            assert sum(item is original for item in capture.setup_originals) == 1
            assert not any(item is original for item in roots.originals)
            assert not original._entered
            entries.append(original)
        return await enter(original)

    with monkeypatch.context() as patch:
        patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
        patch.setattr(AsyncUnitOfWork, "__aenter__", observe_enter)
        yield allocations, entries


def _assert_tasks(capture, witnesses):
    expected = (
        witnesses["outer"]
        + witnesses["manager"]
        + witnesses["barrier"]
        + witnesses["reconciliation"]
    )
    assert all(witnesses[role] for role in ("outer", "manager", "barrier", "reconciliation"))
    assert len({id(task) for task in expected}) == len(expected)
    for role in ("outer", "manager", "barrier", "reconciliation"):
        assert capture.cleanup_tasks[role] == witnesses[role]
        for task in witnesses[role]:
            assert sum(item is task for item in capture.database.additional_cleanup_tasks) == 1
            assert task.done() and not task.cancelled()
            assert task.result() == (() if role == "reconciliation" else None)
    assert capture.auxiliary_tasks == witnesses["auxiliary"]
    assert all(task.done() and not task.cancelled() for task in capture.auxiliary_tasks)
    for task in capture.auxiliary_tasks:
        task.result()


@contextmanager
def _native_task_audit(capture, monkeypatch):
    """Witness custody at native return seams before callbacks can remove tasks."""
    sessions, coordinator = capture.sessions, capture.coordinator
    witnesses = {
        role: [] for role in ("outer", "manager", "barrier", "reconciliation", "auxiliary")
    }
    with support.observe_borrowed_cleanup_tasks(capture, monkeypatch):
        spawn = sessions._spawn_operation
        barrier = coordinator._create_barrier
        reconciliation = coordinator._retain_reconciliation
        background = coordinator._retain_background

        def observe_spawn(turn_id, kind, factory, *, name):
            task = spawn(turn_id, kind, factory, name=name)
            assert turn_id == capture.admission.turn_id
            assert task is sessions._operations[(turn_id, kind)]
            assert sum(item is task for item in capture.cleanup_tasks["manager"]) == 1
            assert sum(item is task for item in capture.database.additional_cleanup_tasks) == 1
            witnesses["manager"].append(task)
            return task

        def observe_barrier(turn_id, reason):
            task = barrier(turn_id, reason)
            assert task is coordinator._cancelling[turn_id]
            assert sum(item is task for item in capture.cleanup_tasks["barrier"]) == 1
            assert sum(item is task for item in capture.database.additional_cleanup_tasks) == 1
            witnesses["barrier"].append(task)
            return task

        def observe_reconciliation(turn_id, task):
            result = reconciliation(turn_id, task)
            assert result is task and task in coordinator._reconciliation_tasks[turn_id]
            assert sum(item is task for item in capture.cleanup_tasks["reconciliation"]) == 1
            assert sum(item is task for item in capture.database.additional_cleanup_tasks) == 1
            witnesses["reconciliation"].append(task)
            return result

        def observe_background(task):
            result = background(task)
            assert result is task
            assert sum(item is task for item in capture.auxiliary_tasks) == 1
            witnesses["auxiliary"].append(task)
            return result

        with monkeypatch.context() as patch:
            patch.setattr(sessions, "_spawn_operation", observe_spawn)
            patch.setattr(coordinator, "_create_barrier", observe_barrier)
            patch.setattr(coordinator, "_retain_reconciliation", observe_reconciliation)
            patch.setattr(coordinator, "_retain_background", observe_background)
            yield witnesses


async def _caller_cancel(capture, monkeypatch):
    with _native_task_audit(capture, monkeypatch) as witnesses:
        task = asyncio.create_task(capture.sessions.cancel(capture.admission.turn_id, "cleanup"))
        capture.retain_cleanup_task(task, role="outer")
        witnesses["outer"].append(task)
        assert await asyncio.wait_for(asyncio.shield(task), timeout=5) is None
        if not capture.admission.one_turn_context:
            assert await capture.sessions.end_context_session(capture.admission.context_session_id)
    _assert_tasks(capture, witnesses)
    return witnesses


async def _cleanup_uncaptured(roots):
    task = asyncio.create_task(roots.sessions.cancel(roots.admission.turn_id, "cleanup"))
    roots.database.additional_cleanup_tasks.append(task)
    try:
        assert await asyncio.wait_for(asyncio.shield(task), timeout=5) is None
        if not roots.admission.one_turn_context:
            assert await roots.sessions.end_context_session(roots.admission.context_session_id)
    except BaseException as error:
        roots.database.additional_cleanup_errors.append(error)
        raise


@pytest.mark.parametrize("one_turn", [True, False], ids=["one_turn", "context_session"])
async def test_borrowed_capture_keeps_exact_native_roots(
    database, route_clock, monkeypatch, one_turn
):
    _require_api()
    roots = await _native_roots(database, route_clock, one_turn=one_turn)
    before = _root_snapshot(roots)

    def forbidden(*args, **kwargs):
        raise AssertionError("borrowed helper invoked caller lifecycle")

    with monkeypatch.context() as lifecycle:
        for method in ("open", "finish", "cancel", "end_context_session"):
            lifecycle.setattr(roots.sessions, method, forbidden)
        lifecycle.setattr(roots.tracker, "admit_turn", forbidden)
        lifecycle.setattr(roots.tracker, "retire_turn", forbidden)
        lifecycle.setattr(roots.privacy, "reopen_after_verified_owner", forbidden)
        with _entry_audit(roots, monkeypatch) as (allocations, entries):
            capture = await support.prepare_borrowed_search_subject_capture(
                **_inputs(roots, monkeypatch)
            )
    assert capture is _capture_for(roots)
    assert capture.setup_complete and capture.setup_error is None and not capture.closed
    assert capture.originals is roots.originals and roots.originals == []
    assert capture.setup_originals == allocations == entries and len(entries) == 3
    assert len({id(item) for item in entries}) == 3
    assert [item.transaction_outcome.state for item in entries] == [
        "committed",
        "rolled_back",
        "rolled_back",
    ]
    assert all(
        item.terminal_release_complete and item.transaction_outcome.exit_complete
        for item in entries
    )
    assert capture.sessions is roots.sessions and capture.coordinator is roots.coordinator
    assert capture.tracker is roots.tracker and capture.source_privacy is roots.privacy
    assert capture.admission is roots.admission is roots.sessions.active
    assert capture.turn_binding is roots.turn_binding is roots.coordinator._operation_binding
    assert capture.bridge is roots.bridge and capture.clock is route_clock
    assert roots.bridge._process_binding is roots.process_binding
    assert roots.tracker._loop is asyncio.get_running_loop()
    assert roots.tracker._thread == threading.get_ident()
    assert type(capture.source) is _ProductionSearchTurnAuthorityProvider
    assert type(capture.provider) is PersonalizedTurnContextProvider
    assert roots.bridge._subject_source is capture.source
    assert capture.source._uow_factory is database.factory
    assert capture.source._sessions is roots.sessions
    assert capture.source._privacy_authority is roots.privacy
    assert capture.source._context_producer is capture.provider
    assert capture.provider._sessions is roots.sessions
    assert capture.provider._search_subjects is capture.source
    assert roots.sessions._session_end_handlers == before[8]
    assert roots.privacy.state_snapshot() == before[23]
    assert (
        roots.bridge._subject_for_context(roots.admission.turn_id, capture.context)
        is capture.subject
    )
    preparation = roots.bridge._subject_preparation
    with pytest.raises(PermissionError) as stale:
        roots.bridge._subject_for_context(roots.admission.turn_id, replace(capture.context))
    assert type(stale.value) is PermissionError
    assert stale.value.args == ("search_status_write_rejected",)
    assert roots.bridge._subject_preparation is preparation
    assert capture.subject.subject_id == capture.adult.id
    assert capture.subject.subject_authority_generation == capture.adult.authority_generation
    keys = task1_test_identity_keys()
    async with database.factory() as original:
        stored = await SqlProfileRepository(
            original, PrivateCommitmentService(keys.audit_payload)
        ).get_scoped(roots.admission.household_id, capture.adult.id)
        assert stored == capture.adult and stored.active and stored.revoked_at is None
        assert (
            ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id).open_display_label(
                stored.household_id, stored.id, stored.version, stored.encrypted_display_label
            )
            == "Synthetic search adult"
        )
        await original.rollback()
    assert original.terminal_release_complete
    rows = await _snapshot(database)
    assert capture.record is None and roots.bridge._slot is None
    assert roots.budget.reconciliations == [] and roots.coordinator._reachy.stopped_turns == []
    body_started, body_errors = asyncio.Event(), []

    async def body():
        body_started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError as error:
            body_errors.append(error)
            raise

    body_task = asyncio.create_task(body())
    capture.retain_body_task(body_task)
    await asyncio.wait_for(body_started.wait(), timeout=5)
    body_task.cancel("borrowed-body-only")
    with pytest.raises(asyncio.CancelledError) as cancelled:
        await body_task
    assert body_errors == [cancelled.value] and cancelled.value.args == ("borrowed-body-only",)
    assert capture.body_tasks == [body_task]
    assert all(task is not body_task for task in database.additional_cleanup_tasks)
    assert database.additional_cleanup_errors == []
    witnesses = await _caller_cancel(capture, monkeypatch)
    assert not roots.sessions._operations and not roots.coordinator._cancelling
    assert len(roots.budget.reconciliations) == 1
    assert roots.coordinator._reachy.stopped_turns == [roots.admission.turn_id]

    with monkeypatch.context() as patch:
        for method in ("open", "finish", "cancel", "end_context_session"):
            patch.setattr(roots.sessions, method, forbidden)
        patch.setattr(roots.tracker, "retire_turn", forbidden)
        patch.setattr(roots.privacy, "reopen_after_verified_owner", forbidden)
        support.release_borrowed_search_subject_context(capture)
        await support.close_borrowed_search_subject_capture(capture, record=None)
    assert capture.closed and capture.body_released
    assert capture not in support._BORROWED_CAPTURE_CUSTODY
    assert capture.cleanup_errors == database.additional_cleanup_errors == []
    assert capture.setup_originals == entries and capture.originals == []
    assert roots.sessions.active is None and roots.sessions.inflight_operation_count == 0
    assert roots.coordinator.state is CoordinatorState.IDLE
    assert roots.coordinator._operation_binding is roots.coordinator._operation_drain is None
    assert roots.tracker._turns == roots.tracker._entries == {} and roots.tracker._fault is None
    assert roots.bridge._subject_preparation is roots.bridge._slot is None
    assert roots.bridge._subject_source is capture.source
    assert await _snapshot(database) == rows
    _assert_tasks(capture, witnesses)
    database.process_lease.require_held()


@pytest.mark.parametrize(
    "mismatch",
    [
        "sessions",
        "coordinator",
        "tracker",
        "privacy",
        "admission",
        "process_binding",
        "none_authority",
        "unbound_tracker",
    ],
)
async def test_borrowed_capture_rejects_uncorrelated_roots_before_mutation(
    database, route_clock, monkeypatch, mismatch
):
    _require_api()
    roots = await _native_roots(database, route_clock)
    foreign = await _native_roots(database, route_clock)
    options = _inputs(roots, monkeypatch)
    extra = PrivacyOperationTracker(roots.privacy)
    wrong_bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=route_clock)
    wrong_bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=uuid4(),
        )
    )
    if mismatch in {"sessions", "coordinator", "tracker", "privacy"}:
        options[mismatch] = getattr(foreign, mismatch)
    elif mismatch == "admission":
        options["admission"] = replace(roots.admission)
    elif mismatch == "process_binding":
        options["bridge"] = wrong_bridge
    elif mismatch == "none_authority":
        options["privacy"] = None
    else:
        options["tracker"] = extra
    before = (_root_snapshot(roots), _root_snapshot(foreign), extra._loop, extra._thread)
    rows = await _snapshot(database)
    retained = tuple(support._BORROWED_CAPTURE_CUSTODY)
    try:
        with pytest.raises(AssertionError) as caught:
            await support.prepare_borrowed_search_subject_capture(**options)
        assert type(caught.value) is AssertionError
        assert caught.value.args == ("search_borrowed_capture_roots_mismatch",)
        assert (
            _root_snapshot(roots),
            _root_snapshot(foreign),
            extra._loop,
            extra._thread,
        ) == before
        assert (
            wrong_bridge._subject_source
            is wrong_bridge._subject_preparation
            is wrong_bridge._slot
            is None
        )
        assert tuple(support._BORROWED_CAPTURE_CUSTODY) == retained
        assert database.additional_cleanup_errors == database.additional_cleanup_tasks == []
        assert await _snapshot(database) == rows
    finally:
        await _cleanup_uncaptured(foreign)
        await _cleanup_uncaptured(roots)


async def test_borrowed_capture_rejects_closed_authority_without_reopening(
    database, route_clock, monkeypatch
):
    _require_api()
    roots = await _native_roots(database, route_clock)
    roots.privacy.close_and_capture()
    before, rows = _root_snapshot(roots), await _snapshot(database)
    retained = tuple(support._BORROWED_CAPTURE_CUSTODY)
    try:
        with pytest.raises(PermissionError) as caught:
            await support.prepare_borrowed_search_subject_capture(**_inputs(roots, monkeypatch))
        assert type(caught.value) is PermissionError
        assert caught.value.args == ("privacy_authority_closed",)
        assert _root_snapshot(roots) == before
        assert tuple(support._BORROWED_CAPTURE_CUSTODY) == retained
        assert database.additional_cleanup_errors == database.additional_cleanup_tasks == []
        assert await _snapshot(database) == rows
    finally:
        await _cleanup_uncaptured(roots)
