"""Isolated capture fault probes; retained database roots end only with the process."""

from __future__ import annotations

import asyncio
import inspect
import json
import os
import sys
from pathlib import Path

import pytest
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
)
from tests.integration.search.test_search_subject_capture_fixture import _roots

# No reset or in-process cleanup protocol exists for these deliberately sticky
# holds. Keep the actual roots reachable through normal interpreter termination.
_PROBE_ROOTS: list[object] = []


def _retained(capture):
    assert any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
    assert not capture.session_finished


def _shared_error(database, capture, error):
    assert len(capture.cleanup_errors) == len(database.additional_cleanup_errors) == 1
    assert capture.cleanup_errors[0] is error
    assert database.additional_cleanup_errors[0] is error


def _database_roots(database, custody, engine, pool, factory, lease):
    assert any(item is custody for item in _DATABASE_CUSTODY)
    assert custody["engine"] is database.engine is engine
    assert engine.pool is pool
    assert custody["factory"] is database.factory is factory
    assert custody["lease"] is database.process_lease is lease
    assert custody["additional_cleanup_errors"] is database.additional_cleanup_errors
    assert custody["additional_cleanup_tasks"] is database.additional_cleanup_tasks
    assert custody["shutdowns"] == []
    assert not factory._closing and not factory._closed
    assert factory._shutdown_task is None
    assert database.path.is_file()
    lease.require_held()


async def _retry_close(database, capture, error, task=None):
    await support.close_search_subject_capture(capture, record=None)
    assert capture.session_finished and capture.body_released
    assert capture.sessions.active is None
    assert capture.sessions.inflight_operation_count == 0
    assert not any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
    assert capture.finish_task is not None
    if task is not None:
        assert capture.finish_task is task
    assert capture.finish_task.done() and not capture.finish_task.cancelled()
    assert capture.finish_task.result() is None
    assert len(database.additional_cleanup_tasks) == 1
    assert database.additional_cleanup_tasks[0] is capture.finish_task
    _shared_error(database, capture, error)


async def _setup_error(database, clock, bridge, tracker, admission, originals):
    sentinel = RuntimeError("synthetic_projection_failure")
    projection = support._NeutralProfiles.get_persona_projection
    retained = []

    async def fail_projection(self, *args, **kwargs):
        capture = support._CAPTURE_FIXTURE_CUSTODY[-1]
        retained.append(capture)
        assert capture.database is database and capture.originals is originals
        assert capture.sessions.active is capture.admission
        assert capture.admission == admission
        assert capture.adult is self.adult
        assert capture.setup_originals[0].terminal_release_complete
        assert capture.setup_originals[0].transaction_outcome.state == "committed"
        await projection(self, *args, **kwargs)
        raise sentinel

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(support._NeutralProfiles, "get_persona_projection", fail_projection)
        with pytest.raises(RuntimeError) as caught:
            await support.prepare_search_subject_capture(
                database=database,
                clock=clock,
                bridge=bridge,
                tracker=tracker,
                admission=admission,
                originals=originals,
            )
    assert caught.value is sentinel
    assert len(retained) == 1
    capture = retained[0]
    _retained(capture)
    assert capture.setup_error is sentinel and not capture.setup_complete
    assert capture.bridge is bridge and capture.tracker is tracker
    assert capture.clock is clock and capture.originals is originals
    assert capture.source is bridge._subject_source and capture.provider is not None
    assert capture.sessions.active is capture.admission
    assert capture.finish_task is None and not capture.body_released
    assert capture.cleanup_errors == database.additional_cleanup_tasks == []
    assert len(database.additional_cleanup_errors) == 1
    assert database.additional_cleanup_errors[0] is sentinel
    assert all(item.terminal_release_complete for item in capture.setup_originals)
    return capture, sentinel


async def _pending_original(database, capture):
    original = database.factory()
    capture.originals.append(original)
    admission = capture.sessions.active
    async with original:

        def write(tx):
            return tx.exec_driver_sql(
                "UPDATE households SET timezone=timezone WHERE id=?",
                (str(capture.admission.household_id),),
            ).rowcount

        assert await original.run_sync(write) == 1
        with pytest.raises(
            RuntimeError, match="^search_capture_fixture_original_pending$"
        ) as caught:
            await support.close_search_subject_capture(capture, record=None)
        error = caught.value
        _retained(capture)
        _shared_error(database, capture, error)
        assert capture.originals[-1] is original and not original.terminal_release_complete
        assert capture.finish_task is None and database.additional_cleanup_tasks == []
        assert not capture.body_released
        assert capture.sessions.active is admission is capture.admission
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    await _retry_close(database, capture, error)
    return error


async def _task_construction(database, clock, bridge, tracker, admission, originals):
    sentinel = RuntimeError("synthetic_finish_task_construction_failure")
    primary = RuntimeError("synthetic_primary_body_failure")
    rejected = []
    create_task = asyncio.create_task

    def fail_finish_task(coroutine, *args, **kwargs):
        if (
            inspect.iscoroutine(coroutine)
            and coroutine.cr_code.co_qualname
            == "close_search_subject_capture.<locals>.finish_session"
            and coroutine.cr_code.co_filename
            == support.close_search_subject_capture.__code__.co_filename
        ):
            rejected.append(coroutine)
            raise sentinel
        return create_task(coroutine, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        with pytest.raises(RuntimeError) as caught:
            async with support.search_subject_capture(
                database, clock, bridge, tracker, admission, originals=originals
            ) as capture:
                patch.setattr(asyncio, "create_task", fail_finish_task)
                raise primary
        assert caught.value is primary
        assert len(rejected) == 1
        assert inspect.getcoroutinestate(rejected[0]) == inspect.CORO_CLOSED
        assert capture.finish_task is None and database.additional_cleanup_tasks == []
        assert capture.sessions.active is capture.admission
        assert capture.body_released
        _retained(capture)
        _shared_error(database, capture, sentinel)
        assert "Search capture fixture custody retained: RuntimeError" in primary.__notes__
    await _retry_close(database, capture, sentinel)
    return capture, sentinel


async def _wait_fault(database, clock, bridge, tracker, admission, originals, scenario):
    entered = asyncio.Event()
    primary = RuntimeError("synthetic_primary_body_failure")
    captures, context_leases, manager_tasks = [], [], []

    async def body_and_close():
        async with support.search_subject_capture(
            database, clock, bridge, tracker, admission, originals=originals
        ) as capture:
            captures.append(capture)
            context_lease = capture.sessions.active_context_lease(admission.turn_id)
            active_context = await context_lease.__aenter__()
            assert active_context.id == admission.context_session_id
            context_leases.append(context_lease)
            wait_for_context_leases = capture.sessions._wait_for_context_leases

            async def observe_context_lease_wait(turn_id):
                assert turn_id == admission.turn_id
                manager_tasks.append(asyncio.current_task())
                entered.set()
                await wait_for_context_leases(turn_id)

            # Passive observation only; the actual held context lease blocks
            # the genuine manager operation after coordinator safety completes.
            patch.setattr(capture.sessions, "_wait_for_context_leases", observe_context_lease_wait)
            raise primary

    with pytest.MonkeyPatch.context() as patch:
        waiter = asyncio.create_task(body_and_close())
        await asyncio.wait_for(entered.wait(), timeout=5)
        assert len(captures) == len(context_leases) == len(manager_tasks) == 1
        capture = captures[0]
        task = capture.finish_task
        manager_task = manager_tasks[0]
        assert task is not None and not task.done() and not task.cancelled()
        assert task.get_coro().cr_code.co_qualname.endswith(".<locals>.finish_session")
        assert len(database.additional_cleanup_tasks) == 1
        assert database.additional_cleanup_tasks[0] is task
        assert manager_task is capture.sessions._operations[(admission.turn_id, "finish")]
        assert manager_task is not waiter and manager_task is not task
        assert not manager_task.done() and not manager_task.cancelled()
        assert capture.sessions._context_leases[admission.turn_id] == 1
        if scenario == "wait_cancel":
            assert waiter.cancel()
        with pytest.raises(RuntimeError) as caught:
            await waiter
        assert caught.value is primary
        assert not waiter.cancelled()
        assert len(capture.cleanup_errors) == 1
        error = capture.cleanup_errors[0]
        if scenario == "wait_cancel":
            assert isinstance(error, asyncio.CancelledError)
        else:
            assert type(error) is RuntimeError
            assert str(error) == "search_capture_fixture_finish_pending"
        _shared_error(database, capture, error)
        _retained(capture)
        assert capture.finish_task is task
        assert not task.done() and not task.cancelled()
        assert not manager_task.done() and not manager_task.cancelled()
        assert manager_task is capture.sessions._operations[(admission.turn_id, "finish")]
        assert capture.body_released
        assert capture.sessions._context_leases[admission.turn_id] == 1
        note = f"Search capture fixture custody retained: {type(error).__name__}"
        assert note in primary.__notes__
        await context_leases[0].__aexit__(None, None, None)
        await _retry_close(database, capture, error, task)
        assert len(manager_tasks) == 1 and manager_task.done()
        assert not manager_task.cancelled()
        assert capture.sessions._coordinator._reachy.stopped_turns == [admission.turn_id]
    return capture, error


async def _probe(scenario, root):
    context = _database_at(root)
    database = await context.__aenter__()
    assert database.path == root.resolve() / "owned-budget" / "status-budget.db"
    matching = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    assert len(matching) == 1
    custody = matching[0]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _PROBE_ROOTS.append((context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    assert database.additional_cleanup_errors == database.additional_cleanup_tasks == []
    clock = FakeClock(_NOW)
    bridge, tracker, admission, _privacy = _roots(database, clock)
    originals = []
    if scenario == "setup_error":
        capture, error = await _setup_error(database, clock, bridge, tracker, admission, originals)
    elif scenario == "task_construction":
        capture, error = await _task_construction(
            database, clock, bridge, tracker, admission, originals
        )
    elif scenario in {"wait_cancel", "wait_timeout"}:
        capture, error = await _wait_fault(
            database, clock, bridge, tracker, admission, originals, scenario
        )
    else:
        assert scenario == "pending_original"
        capture = await support.prepare_search_subject_capture(
            database=database,
            clock=clock,
            bridge=bridge,
            tracker=tracker,
            admission=admission,
            originals=originals,
        )
        error = await _pending_original(database, capture)
    _PROBE_ROOTS.append(capture)
    assert database.additional_cleanup_errors[0] is error
    registration_closed = factory._registration_closed
    # Explicitly drive the REAL fixture finalizer outside an exception handler.
    # A matching list alone does not prove that teardown refuses the shared hold.
    with pytest.raises(type(error)) as caught:
        await context.__aexit__(None, None, None)
    assert caught.value is error
    _database_roots(database, custody, engine, pool, factory, lease)
    assert factory._registration_closed is registration_closed
    assert database.additional_cleanup_errors[0] is error


def main():
    scenario, raw_root = sys.argv[1:]
    root = Path(raw_root)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_probe(scenario, root))
    # Diagnostic only: the parent must independently reap this exact PID and
    # observe normal exit before it can claim process-lifetime containment.
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)


if __name__ == "__main__":
    main()
