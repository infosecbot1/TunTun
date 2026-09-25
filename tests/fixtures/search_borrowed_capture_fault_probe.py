"""Borrowed capture failures retain real roots until exact normal child exit."""

from __future__ import annotations

import asyncio
import inspect
import json
import os
import sys
from pathlib import Path

import pytest
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, SafetyBlockedError
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.integration.search.test_search_borrowed_subject_capture_fixture import (
    _assert_tasks,
    _caller_cancel,
    _capture_for,
    _entry_audit,
    _inputs,
    _native_roots,
    _native_task_audit,
    _require_api,
)
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
    _snapshot,
)

SCENARIOS = (
    "source_read_release_error",
    "prepare_caller_cancel",
    "operation_original_pending",
    "native_cancel_failure",
    "native_cancel_pending",
    "duplicate_setup_original",
)
CONSTRUCTOR_SCENARIOS = ("returned_task", "inline_after_two_failures")
CONTEXT_SCENARIOS = ("context_session_not_ended",)
_PROBE_ROOTS: list[object] = []


def _retained(capture):
    assert any(item is capture for item in support._BORROWED_CAPTURE_CUSTODY)
    assert not capture.closed
    assert capture.sessions._coordinator is capture.coordinator
    assert capture.coordinator.operations is capture.tracker
    assert (
        capture.coordinator.privacy_authority is capture.tracker.authority is capture.source_privacy
    )
    assert capture.bridge._process_binding._factory is capture.database.factory
    assert capture.bridge._process_binding._lease is capture.database.process_lease
    assert capture.record is None and capture.bridge._slot is None


def _first_error(capture, error):
    assert capture.database.additional_cleanup_errors[0] is error
    assert any(item is error for item in capture.cleanup_errors) or capture.setup_error is error
    _retained(capture)


async def _prepare(roots, patch):
    with _entry_audit(roots, patch) as (allocated, entries):
        capture = await support.prepare_borrowed_search_subject_capture(**_inputs(roots, patch))
    assert capture is _capture_for(roots)
    assert allocated == entries == capture.setup_originals and len(entries) == 3
    assert all(item.terminal_release_complete for item in entries)
    _PROBE_ROOTS.append((capture, allocated, entries))
    return capture


async def _source_read_failure(roots, patch):
    sentinel = RuntimeError("synthetic_borrowed_source_read_release_failure")
    source_prepare = _ProductionSearchTurnAuthorityProvider.prepare_subject
    enter, release = (
        AsyncUnitOfWork.__aenter__,
        AsyncUnitOfWork._release_result_sources_after_unlock,
    )
    state = {"armed": False, "original": None, "capture": None}

    async def observe_source(source, *args, **kwargs):
        assert source is roots.bridge._subject_source and source._sessions is roots.sessions
        state["armed"] = True
        try:
            return await source_prepare(source, *args, **kwargs)
        finally:
            state["armed"] = False

    async def observe_enter(original):
        if state["armed"] and state["original"] is None:
            capture = _capture_for(roots)
            assert sum(item is original for item in capture.setup_originals) == 1
            assert len(capture.setup_originals) == 2
            assert capture.setup_originals[0].transaction_outcome.state == "committed"
            assert not original._entered and original._engine is roots.database.engine
            state["capture"], state["original"] = capture, original
        return await enter(original)

    def fail_release(original):
        if original is state["original"]:
            assert original._sync is None and not original._owns_lock
            assert not roots.database.factory._transaction_lock.locked()
            assert roots.database.factory._active_owner is None
            assert original.transaction_outcome.state == "rolled_back"
            raise sentinel
        return release(original)

    with patch.context() as fault:
        fault.setattr(_ProductionSearchTurnAuthorityProvider, "prepare_subject", observe_source)
        fault.setattr(AsyncUnitOfWork, "__aenter__", observe_enter)
        fault.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", fail_release)
        with pytest.raises(RuntimeError) as caught:
            await support.prepare_borrowed_search_subject_capture(**_inputs(roots, patch))
    assert caught.value is sentinel and sentinel.args == (
        "synthetic_borrowed_source_read_release_failure",
    )
    capture, original = state["capture"], state["original"]
    assert capture is _capture_for(roots) and original is not None
    assert capture.setup_error is sentinel and not capture.setup_complete
    assert capture.setup_originals[-1] is original and len(capture.setup_originals) == 2
    assert not original.terminal_release_complete and not original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert original._task_owner is asyncio.current_task()
    assert capture.context is capture.subject is None
    assert roots.sessions.active is roots.admission
    assert roots.database.additional_cleanup_errors == [sentinel]
    assert roots.database.additional_cleanup_tasks == []
    _PROBE_ROOTS.append((sentinel, state, original, capture))
    return capture, sentinel


async def _prepare_cancel(roots, patch):
    entered = asyncio.Event()
    forever = asyncio.Event()
    run = AsyncUnitOfWork.run_sync
    source_prepare = _ProductionSearchTurnAuthorityProvider.prepare_subject
    state = {"armed": False, "original": None}
    errors = []

    async def observe_source(source, *args, **kwargs):
        assert source is roots.bridge._subject_source
        state["armed"] = True
        try:
            return await source_prepare(source, *args, **kwargs)
        finally:
            state["armed"] = False

    async def hold_after_read(original, callback):
        result = await run(original, callback)
        if state["armed"] and state["original"] is None:
            capture = _capture_for(roots)
            assert sum(item is original for item in capture.setup_originals) == 1
            state["original"] = original
            entered.set()
            await forever.wait()
        return result

    async def actual_caller():
        try:
            return await support.prepare_borrowed_search_subject_capture(**_inputs(roots, patch))
        except asyncio.CancelledError as error:
            errors.append(error)
            raise

    with patch.context() as fault:
        fault.setattr(_ProductionSearchTurnAuthorityProvider, "prepare_subject", observe_source)
        fault.setattr(AsyncUnitOfWork, "run_sync", hold_after_read)
        caller = asyncio.create_task(actual_caller())
        await asyncio.wait_for(entered.wait(), timeout=5)
        capture = _capture_for(roots)
        assert roots.sessions._context_leases[roots.admission.turn_id] == 1
        caller.cancel("borrowed-prepare-cancel")
        with pytest.raises(asyncio.CancelledError) as caught:
            await caller
    assert len(errors) == 1 and caught.value is errors[0]
    error = errors[0]
    assert error.args == ("borrowed-prepare-cancel",)
    assert capture.setup_error is error and not capture.setup_complete
    assert caller.done() and caller.cancelled()
    assert roots.database.additional_cleanup_errors == [error]
    assert roots.database.additional_cleanup_tasks == []
    assert roots.sessions.active is roots.admission
    assert not roots.sessions._context_leases
    assert roots.bridge._subject_preparation is None
    assert capture.context is capture.subject is None
    original = state["original"]
    assert original is not None and original.terminal_release_complete
    assert (
        original.transaction_outcome.state == "rolled_back"
        and original.transaction_outcome.exit_complete
    )
    assert len(capture.setup_originals) == 2 and capture.setup_originals[-1] is original
    _PROBE_ROOTS.append((capture, caller, error, state, entered, forever))
    return capture, error


async def _duplicate_setup(roots, patch):
    real_setattr = pytest.MonkeyPatch.setattr
    seen = []

    def wrap_installed_allocation(selected_patch, *args, **kwargs):
        if len(args) >= 3 and args[0] is AsyncUnitOfWorkFactory and args[1] == "__call__":
            observe_make = args[2]

            def inject_after_allocation(selected, *make_args, **make_kwargs):
                original = observe_make(selected, *make_args, **make_kwargs)
                if selected is roots.database.factory:
                    capture = _capture_for(roots)
                    assert not seen and not original._entered
                    assert sum(item is original for item in capture.setup_originals) == 1
                    capture.setup_originals.append(original)
                    seen.append((capture, original))
                # The unchanged helper entry witness must detect the duplicate.
                # The injection neither raises nor supplies the expected error.
                return original

            return real_setattr(selected_patch, args[0], args[1], inject_after_allocation, **kwargs)
        return real_setattr(selected_patch, *args, **kwargs)

    with patch.context() as fault:
        fault.setattr(pytest.MonkeyPatch, "setattr", wrap_installed_allocation)
        with pytest.raises(AssertionError) as caught:
            await support.prepare_borrowed_search_subject_capture(**_inputs(roots, patch))
    sentinel = caught.value
    assert type(sentinel) is AssertionError
    assert sentinel.args == ("search_borrowed_capture_setup_original_multiplicity",)
    assert len(seen) == 1
    capture, original = seen[0]
    assert capture.setup_originals == [original, original]
    assert sum(item is original for item in capture.setup_originals) == 2
    assert capture.setup_error is sentinel and not capture.setup_complete
    assert not original._entered and original.transaction_outcome is None
    assert not original.terminal_release_complete
    assert capture.originals == [] and roots.database.additional_cleanup_tasks == []
    assert roots.database.additional_cleanup_errors == [sentinel]
    assert roots.sessions.active is roots.admission
    _PROBE_ROOTS.append((capture, original, sentinel, seen))
    return capture, sentinel


async def _assert_sticky_close(capture, first_error):
    errors_before = tuple(capture.database.additional_cleanup_errors)
    tasks_before = tuple(capture.database.additional_cleanup_tasks)
    with pytest.raises(RuntimeError) as refused:
        await support.close_borrowed_search_subject_capture(capture, record=None)
    assert type(refused.value) is RuntimeError
    assert refused.value.args == ("search_borrowed_capture_cleanup_held",)
    assert tuple(capture.database.additional_cleanup_errors[: len(errors_before)]) == errors_before
    assert capture.database.additional_cleanup_errors[-1] is refused.value
    assert tuple(capture.database.additional_cleanup_tasks) == tasks_before
    _first_error(capture, first_error)
    _PROBE_ROOTS.append(refused.value)


async def _context_not_ended(roots, capture, patch):
    context_id = roots.admission.context_session_id
    assert not roots.admission.one_turn_context
    with _native_task_audit(capture, patch) as witnesses:
        outer = asyncio.create_task(roots.sessions.cancel(roots.admission.turn_id, "cleanup"))
        capture.retain_cleanup_task(outer, role="outer")
        witnesses["outer"].append(outer)
        assert await asyncio.wait_for(asyncio.shield(outer), timeout=5) is None
        _assert_tasks(capture, witnesses)
        assert roots.sessions.active is None
        assert context_id not in roots.sessions._ended_context_sessions
        assert context_id not in roots.sessions._notified_context_sessions
        support.release_borrowed_search_subject_context(capture)
        assert roots.database.additional_cleanup_errors == capture.cleanup_errors == []
        rows = await _snapshot(roots.database)
        with pytest.raises(RuntimeError) as caught:
            await support.close_borrowed_search_subject_capture(capture, record=None)
        error = caught.value
        assert type(error) is RuntimeError
        assert error.args == ("search_borrowed_capture_context_session_pending",)
        assert roots.database.additional_cleanup_errors == capture.cleanup_errors == [error]
        _first_error(capture, error)
        assert context_id not in roots.sessions._ended_context_sessions
        assert context_id not in roots.sessions._notified_context_sessions
        # Only the caller ends this real context session; late completion does
        # not erase the already-retained failed close or release its custody.
        assert await roots.sessions.end_context_session(context_id) is True
        assert context_id in roots.sessions._ended_context_sessions
        assert context_id in roots.sessions._notified_context_sessions
    await _assert_sticky_close(capture, error)
    assert await _snapshot(roots.database) == rows
    _PROBE_ROOTS.append((outer, witnesses, rows, error))
    return capture, error


async def _pending_original(roots, capture, patch):
    rows = await _snapshot(roots.database)
    original = roots.database.factory()
    capture.originals.append(original)
    async with original:
        assert (
            await original.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "UPDATE households SET timezone=timezone WHERE id=?",
                        (str(roots.admission.household_id),),
                    ).rowcount
                )
            )
            == 1
        )
        with pytest.raises(RuntimeError) as caught:
            await support.close_borrowed_search_subject_capture(capture, record=None)
        error = caught.value
        assert type(error) is RuntimeError
        assert error.args == ("search_capture_fixture_original_pending",)
        assert roots.database.additional_cleanup_errors == capture.cleanup_errors == [error]
        assert roots.database.factory._transaction_lock.locked()
        assert roots.sessions.active is roots.admission and not capture.closed
        assert roots.database.additional_cleanup_tasks == []
        await original.rollback()
    assert original.terminal_release_complete and original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == "rolled_back"
    await _caller_cancel(capture, patch)
    support.release_borrowed_search_subject_context(capture)
    await _assert_sticky_close(capture, error)
    assert await _snapshot(roots.database) == rows
    assert capture.originals == [original]
    _PROBE_ROOTS.append((original, rows, error))
    return capture, error


class _UnsafeReachy:
    def __init__(self):
        self.calls = []

    async def stop_all(self, turn_id):
        self.calls.append(turn_id)
        return SafetyReceipt(
            turn_id=turn_id, playback_stopped=False, motion_stopped=True, buffers_cleared=True
        )


async def _native_failure(roots, capture, patch):
    with _native_task_audit(capture, patch) as witnesses:
        outer = asyncio.create_task(roots.sessions.cancel(roots.admission.turn_id, "cleanup"))
        capture.retain_cleanup_task(outer, role="outer")
        witnesses["outer"].append(outer)
        with pytest.raises(SafetyBlockedError) as failed:
            await asyncio.wait_for(asyncio.shield(outer), timeout=5)
    error = failed.value
    assert type(error) is SafetyBlockedError
    assert error.args == ("turn_safety_blocked:owner_recovery_required",)
    assert roots.coordinator.state is CoordinatorState.SAFETY_BLOCKED
    assert roots.sessions.active is roots.admission
    assert roots.coordinator._reachy.calls == [roots.admission.turn_id] * 3
    assert roots.coordinator.health.safety_blocks
    for role in ("outer", "manager", "barrier"):
        assert len(witnesses[role]) == 1
        task = witnesses[role][0]
        assert task.done() and not task.cancelled() and task.exception() is error
        assert sum(item is task for item in roots.database.additional_cleanup_tasks) == 1
    with pytest.raises(SafetyBlockedError) as close:
        await support.close_borrowed_search_subject_capture(capture, record=None)
    assert close.value is error
    assert roots.database.additional_cleanup_errors[0] is error
    assert capture.cleanup_errors[0] is error
    _PROBE_ROOTS.append((outer, witnesses, error, roots.coordinator.safety_blocked_record))
    return capture, error


async def _native_pending(roots, capture, patch):
    lease = roots.sessions.active_context_lease(roots.admission.turn_id)
    active = await lease.__aenter__()
    assert active.id == roots.admission.context_session_id
    entered, managers = asyncio.Event(), []
    wait = roots.sessions._wait_for_context_leases

    async def observe_wait(turn_id):
        manager = asyncio.current_task()
        assert manager is roots.sessions._operations[(turn_id, "cancel")]
        managers.append(manager)
        entered.set()
        await wait(turn_id)

    with patch.context() as observation:
        observation.setattr(roots.sessions, "_wait_for_context_leases", observe_wait)
        with _native_task_audit(capture, patch) as witnesses:
            outer = asyncio.create_task(roots.sessions.cancel(roots.admission.turn_id, "cleanup"))
            capture.retain_cleanup_task(outer, role="outer")
            witnesses["outer"].append(outer)
            await asyncio.wait_for(entered.wait(), timeout=5)
            assert len(managers) == 1 and managers[0] is witnesses["manager"][0]
            assert not managers[0].done() and not outer.done()
            assert witnesses["barrier"][0].done() and witnesses["barrier"][0].result() is None
            with pytest.raises(RuntimeError) as caught:
                await support.close_borrowed_search_subject_capture(capture, record=None)
            error = caught.value
            assert type(error) is RuntimeError
            assert error.args == ("search_borrowed_capture_cleanup_pending",)
            assert roots.database.additional_cleanup_errors == capture.cleanup_errors == [error]
            assert not managers[0].done() and not managers[0].cancelled()
            assert not outer.done() and not outer.cancelled()
            assert roots.sessions._context_leases[roots.admission.turn_id] == 1
            await lease.__aexit__(None, None, None)
            assert await asyncio.wait_for(asyncio.shield(outer), timeout=5) is None
    _assert_tasks(capture, witnesses)
    assert roots.sessions.active is None and roots.coordinator.state is CoordinatorState.IDLE
    support.release_borrowed_search_subject_context(capture)
    await _assert_sticky_close(capture, error)
    _PROBE_ROOTS.append((lease, outer, managers, witnesses, entered, error))
    return capture, error


async def _constructor_fallback(roots, capture, patch, scenario):
    first = RuntimeError("synthetic_borrowed_manager_create_task_failure")
    second = RuntimeError("synthetic_borrowed_manager_direct_task_failure")
    create, native_task = asyncio.create_task, asyncio.Task
    rejected, health_calls = [], []
    code = roots.sessions._cancel_and_finalize.__func__.__code__

    def is_native_manager(coroutine):
        return (
            inspect.iscoroutine(coroutine)
            and coroutine.cr_code is code
            and coroutine.cr_frame is not None
            and coroutine.cr_frame.f_locals.get("self") is roots.sessions
            and coroutine.cr_frame.f_locals.get("turn_id") == roots.admission.turn_id
        )

    with _native_task_audit(capture, patch) as witnesses:
        health = roots.coordinator.health
        record_health = health.record_task_factory_failure
        before_health = health.task_factory_failure_points

        def observe_health(name, error):
            record_health(name, error)
            health_calls.append((name, error))
            assert error is first
            assert roots.database.additional_cleanup_errors[0] is first

        with patch.context() as fault:

            def fail_create(coroutine, *args, **kwargs):
                if is_native_manager(coroutine):
                    fault.setattr(asyncio, "create_task", create)
                    rejected.append(coroutine)
                    raise first
                return create(coroutine, *args, **kwargs)

            def fail_direct(coroutine, *args, **kwargs):
                if is_native_manager(coroutine):
                    fault.setattr(asyncio, "Task", native_task)
                    rejected.append(coroutine)
                    raise second
                return native_task(coroutine, *args, **kwargs)

            # Construct/register the exact outer task before faulting constructors;
            # it cannot enter native cancel until this owner next yields.
            outer = create(roots.sessions.cancel(roots.admission.turn_id, "cleanup"))
            capture.retain_cleanup_task(outer, role="outer")
            witnesses["outer"].append(outer)
            fault.setattr(health, "record_task_factory_failure", observe_health)
            fault.setattr(asyncio, "create_task", fail_create)
            if scenario == "inline_after_two_failures":
                fault.setattr(asyncio, "Task", fail_direct)
            assert await asyncio.wait_for(asyncio.shield(outer), timeout=5) is None
    assert health_calls == [("session_cancel", first)]
    assert health.task_factory_failure_points == (*before_health, "session_cancel")
    assert all(inspect.getcoroutinestate(item) == inspect.CORO_CLOSED for item in rejected)
    assert roots.sessions.active is None and roots.coordinator.state is CoordinatorState.IDLE
    assert not roots.sessions._operations and not roots.coordinator._cancelling
    assert len(witnesses["barrier"]) == 1 and witnesses["barrier"][0].result() is None
    assert len(witnesses["reconciliation"]) == 1 and witnesses["reconciliation"][0].result() == ()
    support.release_borrowed_search_subject_context(capture)
    if scenario == "returned_task":
        assert len(rejected) == 1
        assert len(witnesses["manager"]) == 1
        manager = witnesses["manager"][0]
        assert type(manager) is native_task and manager.result() is None
        assert manager is not outer and manager is not witnesses["barrier"][0]
        assert roots.database.additional_cleanup_errors == [first]
        _assert_tasks(capture, witnesses)
        await _assert_sticky_close(capture, first)
    else:
        assert len(rejected) == 2
        assert witnesses["manager"] == capture.cleanup_tasks["manager"] == []
        assert roots.database.additional_cleanup_errors == [first, second]
        with pytest.raises(RuntimeError) as refused:
            await support.close_borrowed_search_subject_capture(capture, record=None)
        assert type(refused.value) is RuntimeError
        assert refused.value.args == ("search_borrowed_capture_manager_task_unproven",)
        assert roots.database.additional_cleanup_errors == [first, second, refused.value]
        assert all(task is not outer for task in capture.cleanup_tasks["manager"])
        _PROBE_ROOTS.append(refused.value)
    _PROBE_ROOTS.append((first, second, rejected, health_calls, outer, witnesses))
    return capture, first


async def _probe(scenario, root):
    _require_api()
    database_context = _database_at(root)
    database = await database_context.__aenter__()
    (custody,) = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool, factory, lease = (
        database.engine,
        database.engine.pool,
        database.factory,
        database.process_lease,
    )
    roots = await _native_roots(
        database,
        FakeClock(_NOW),
        one_turn=scenario != "context_session_not_ended",
        reachy=_UnsafeReachy() if scenario == "native_cancel_failure" else None,
    )
    _PROBE_ROOTS.append((database_context, database, custody, engine, pool, factory, lease, roots))
    with pytest.MonkeyPatch.context() as patch:
        if scenario == "source_read_release_error":
            capture, first = await _source_read_failure(roots, patch)
        elif scenario == "prepare_caller_cancel":
            capture, first = await _prepare_cancel(roots, patch)
        elif scenario == "duplicate_setup_original":
            capture, first = await _duplicate_setup(roots, patch)
        else:
            capture = await _prepare(roots, patch)
            if scenario == "operation_original_pending":
                capture, first = await _pending_original(roots, capture, patch)
            elif scenario == "native_cancel_failure":
                capture, first = await _native_failure(roots, capture, patch)
            elif scenario == "native_cancel_pending":
                capture, first = await _native_pending(roots, capture, patch)
            elif scenario == "context_session_not_ended":
                capture, first = await _context_not_ended(roots, capture, patch)
            else:
                capture, first = await _constructor_fallback(roots, capture, patch, scenario)
    _first_error(capture, first)
    errors, tasks = (
        tuple(database.additional_cleanup_errors),
        tuple(database.additional_cleanup_tasks),
    )
    originals = tuple(capture.originals), tuple(capture.setup_originals)
    outcomes = tuple(item.transaction_outcome for items in originals for item in items)
    registration_closed = factory._registration_closed
    _database_roots(database, custody, engine, pool, factory, lease)
    # Real finalizer, outside the scoped API-error handlers: no fabricated refusal.
    with pytest.raises(type(first)) as finalizer:
        await database_context.__aexit__(None, None, None)
    assert finalizer.value is first and finalizer.value.args == first.args
    assert tuple(database.additional_cleanup_errors) == errors
    assert tuple(database.additional_cleanup_tasks) == tasks
    assert (tuple(capture.originals), tuple(capture.setup_originals)) == originals
    assert tuple(item.transaction_outcome for items in originals for item in items) == outcomes
    assert factory._registration_closed is registration_closed
    _database_roots(database, custody, engine, pool, factory, lease)
    _first_error(capture, first)
    _PROBE_ROOTS.append((capture, first, errors, tasks, originals, outcomes))
    # No retirement, retry of failed native release, fault reset or disposal.


def main():
    scenario, raw_root = sys.argv[1:]
    root = Path(raw_root)
    assert scenario in (*SCENARIOS, *CONSTRUCTOR_SCENARIOS, *CONTEXT_SCENARIOS)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_probe(scenario, root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)


if __name__ == "__main__":
    main()
