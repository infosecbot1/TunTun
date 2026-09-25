"""Qualify sticky series faults using real originals and native finish tasks."""

from __future__ import annotations

import asyncio
import inspect
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
    _snapshot,
)

SCENARIOS = (
    "operation_original_pending",
    "setup_original_pending",
    "open_setup_error",
    "prepare_setup_error",
    "task_construction",
    "wait_timeout",
    "wait_cancel",
)
_PROBE_ROOTS: list[object] = []


def _admission():
    return SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False)


def _retained(series):
    assert not series.closed
    assert any(item is series for item in support._CAPTURE_SERIES_CUSTODY)


def _shared_error(series, turn, error):
    assert len(turn.cleanup_errors) == len(series.database.additional_cleanup_errors) == 1
    assert turn.cleanup_errors[0] is error
    assert series.database.additional_cleanup_errors[0] is error
    _retained(series)


async def _open_prepared(series):
    turn = await series.open_turn(_admission())
    _PROBE_ROOTS.append(turn)
    context = await series.prepare_context(turn)
    assert turn.context is context and turn.subject is not None
    assert turn.record is None and series.bridge._slot is None
    assert series.sessions.active is turn.admission
    assert all(item.terminal_release_complete for item in turn.setup_originals)
    return turn


async def _pending_original(series, scenario):
    turn = await _open_prepared(series)
    database = series.database
    rows = await _snapshot(database)
    operations_before, setup_before = tuple(series.originals), tuple(turn.setup_originals)
    original = database.factory()
    selected = (
        series.originals if scenario == "operation_original_pending" else turn.setup_originals
    )
    selected.append(original)
    _PROBE_ROOTS.append((original, selected, operations_before, setup_before))
    async with original:

        def write(tx):
            return tx.exec_driver_sql(
                "UPDATE households SET timezone=timezone WHERE id=?",
                (str(turn.admission.household_id),),
            ).rowcount

        assert await original.run_sync(write) == 1
        with pytest.raises(RuntimeError) as caught:
            await series.finish_turn(turn, record=None)
        error = caught.value
        assert type(error) is RuntimeError
        assert error.args == ("search_capture_fixture_original_pending",)
        _PROBE_ROOTS.append(error)
        _shared_error(series, turn, error)
        assert selected[-1] is original and not original.terminal_release_complete
        assert database.factory._transaction_lock.locked()
        assert not turn.body_released and not turn.session_finished
        assert turn.finish_task is None and database.additional_cleanup_tasks == []
        assert series.sessions.active is turn.admission
        # The pending factory lock forbids a second SQL reader until this exit.
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    if scenario == "operation_original_pending":
        assert tuple(series.originals) == (*operations_before, original)
        assert tuple(turn.setup_originals) == setup_before
    else:
        assert tuple(series.originals) == operations_before
        assert tuple(turn.setup_originals) == (*setup_before, original)
    assert await _snapshot(database) == rows
    return turn, error, rows, None


async def _open_setup_error(series):
    rows = await _snapshot(series.database)
    sentinel = RuntimeError("synthetic_series_open_setup_failure")
    insert = support.SqlProfileRepository.insert
    observed = []
    admission = _admission()
    _PROBE_ROOTS.append((sentinel, observed))

    async def fail_after_insert(repository, profile):
        turn = series.current
        if turn is not None and profile is turn.adult:
            observed.append((turn, profile, turn.setup_originals[0]))
            await insert(repository, profile)
            raise sentinel
        return await insert(repository, profile)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(support.SqlProfileRepository, "insert", fail_after_insert)
        with pytest.raises(RuntimeError) as caught:
            await series.open_turn(admission)
    assert caught.value is sentinel and sentinel.args == ("synthetic_series_open_setup_failure",)
    assert len(observed) == 1
    turn, adult, original = observed[0]
    _PROBE_ROOTS.append(turn)
    assert series.current is turn and turn.adult is adult
    assert turn.setup_error is sentinel and not turn.opened
    assert turn.setup_originals == [original] and series.originals == []
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert series.sessions.active is None and series.sessions.inflight_operation_count == 0
    assert turn.context is turn.subject is None
    assert series.bridge._subject_preparation is None
    assert series.database.additional_cleanup_errors == [sentinel]
    assert turn.cleanup_errors == series.database.additional_cleanup_tasks == []
    assert not turn.body_released and turn.finish_task is None
    assert await _snapshot(series.database) == rows
    return turn, sentinel, rows, None


async def _prepare_setup_error(series):
    turn = await series.open_turn(_admission())
    _PROBE_ROOTS.append(turn)
    rows = await _snapshot(series.database)
    sentinel = RuntimeError("synthetic_series_prepare_setup_failure")
    projection = support._SeriesProfiles.get_persona_projection
    observed = []
    _PROBE_ROOTS.append((sentinel, observed))

    async def fail_after_projection(profiles, *args, **kwargs):
        if profiles is series.profiles:
            preparation = series.bridge._subject_preparation
            assert preparation is not None
            observed.append(preparation)
            await projection(profiles, *args, **kwargs)
            raise sentinel
        return await projection(profiles, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(support._SeriesProfiles, "get_persona_projection", fail_after_projection)
        with pytest.raises(RuntimeError) as caught:
            await series.prepare_context(turn)
    assert caught.value is sentinel and sentinel.args == ("synthetic_series_prepare_setup_failure",)
    assert len(observed) == 1
    assert turn.setup_error is sentinel and turn.opened
    assert turn.context is turn.subject is None
    assert series.sessions.active is turn.admission
    assert turn.identity_calls == turn.projection_calls == 1
    assert series.bridge._subject_preparation is None
    assert series.sessions._context_leases.get(turn.admission.turn_id, 0) == 0
    assert all(item.terminal_release_complete for item in turn.setup_originals)
    assert turn.setup_originals[0].transaction_outcome.state == "committed"
    assert turn.setup_originals[-1].transaction_outcome.state == "rolled_back"
    assert series.originals == []
    assert series.database.additional_cleanup_errors == [sentinel]
    assert turn.cleanup_errors == series.database.additional_cleanup_tasks == []
    assert not turn.body_released and turn.finish_task is None
    assert await _snapshot(series.database) == rows
    return turn, sentinel, rows, None


async def _task_construction(series):
    turn = await _open_prepared(series)
    rows = await _snapshot(series.database)
    sentinel = RuntimeError("synthetic_series_finish_task_construction_failure")
    create_task, rejected = asyncio.create_task, []
    _PROBE_ROOTS.append((sentinel, rejected))

    def fail_exact_finish(coroutine, *args, **kwargs):
        if (
            inspect.iscoroutine(coroutine)
            and coroutine.cr_code is support._finish_series_turn.__code__
            and coroutine.cr_frame is not None
            and coroutine.cr_frame.f_locals.get("series") is series
            and coroutine.cr_frame.f_locals.get("turn") is turn
        ):
            rejected.append(coroutine)
            raise sentinel
        return create_task(coroutine, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(asyncio, "create_task", fail_exact_finish)
        with pytest.raises(RuntimeError) as caught:
            await series.finish_turn(turn, record=None)
    assert caught.value is sentinel
    assert sentinel.args == ("synthetic_series_finish_task_construction_failure",)
    assert len(rejected) == 1 and inspect.getcoroutinestate(rejected[0]) == inspect.CORO_CLOSED
    assert turn.body_released and not turn.session_finished
    assert turn.finish_task is None and series.database.additional_cleanup_tasks == []
    assert series.sessions.active is turn.admission
    assert series.sessions.inflight_operation_count == 0
    _shared_error(series, turn, sentinel)
    assert await _snapshot(series.database) == rows
    return turn, sentinel, rows, None


async def _wait_fault(series, scenario, entered, manager_tasks):
    turns, leases, snapshots, cancellations, started = [], [], [], [], []
    _PROBE_ROOTS.append((turns, leases, snapshots, cancellations, started))

    async def actual_caller():
        turn = await _open_prepared(series)
        turns.append(turn)
        snapshots.append(await _snapshot(series.database))
        lease = series.sessions.active_context_lease(turn.admission.turn_id)
        leases.append(lease)
        active = await lease.__aenter__()
        assert active.id == turn.admission.context_session_id
        started.append(asyncio.get_running_loop().time())
        try:
            await series.finish_turn(turn, record=None)
        except asyncio.CancelledError as error:
            cancellations.append(error)
            _PROBE_ROOTS.append(error)
            raise

    caller = asyncio.create_task(actual_caller())
    _PROBE_ROOTS.append(caller)
    await asyncio.wait_for(entered.wait(), timeout=5)
    assert len(turns) == len(leases) == len(manager_tasks) == 1
    turn, manager_task = turns[0], manager_tasks[0]
    finish = turn.finish_task
    assert finish is not None and finish is not caller and finish is not manager_task
    assert manager_task is not caller
    assert finish.get_coro().cr_code is support._finish_series_turn.__code__
    assert series.database.additional_cleanup_tasks == [finish]
    assert manager_task is series.sessions._operations[(turn.admission.turn_id, "finish")]
    assert not finish.done() and not finish.cancelled()
    assert not manager_task.done() and not manager_task.cancelled()
    assert series.sessions._context_leases[turn.admission.turn_id] == 1
    if scenario == "wait_cancel":
        assert caller.cancel("series_finish_caller_cancel")
        with pytest.raises(asyncio.CancelledError) as caught:
            await caller
        error = caught.value
        assert type(error) is asyncio.CancelledError
        assert error.args == ("series_finish_caller_cancel",)
        assert cancellations == [error] and cancellations[0] is error
        assert caller.done() and caller.cancelled()
    else:
        assert scenario == "wait_timeout"
        with pytest.raises(RuntimeError) as caught:
            await caller
        error = caught.value
        assert type(error) is RuntimeError
        assert error.args == ("search_capture_fixture_finish_pending",)
        assert asyncio.get_running_loop().time() - started[0] >= 9.5
        assert caller.done() and not caller.cancelled() and cancellations == []
    _PROBE_ROOTS.append((finish, manager_task, error))
    _shared_error(series, turn, error)
    assert turn.body_released and not turn.session_finished
    assert turn.finish_task is finish
    assert not finish.done() and not finish.cancelled()
    assert not manager_task.done() and not manager_task.cancelled()
    assert manager_task is series.sessions._operations[(turn.admission.turn_id, "finish")]
    assert series.sessions._context_leases[turn.admission.turn_id] == 1
    assert await _snapshot(series.database) == snapshots[0]
    await leases[0].__aexit__(None, None, None)
    assert series.sessions._context_leases.get(turn.admission.turn_id, 0) == 0
    return turn, error, snapshots[0], finish


async def _refuse_reopen(series, allocations):
    admission = _admission()
    turns, count, active = tuple(series.turns), len(allocations), series.sessions.active
    opened, real_open = [], SessionManager.open

    async def observe_open(manager, *args, **kwargs):
        if manager is series.sessions:
            opened.append(manager)
        return await real_open(manager, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(SessionManager, "open", observe_open)
        with pytest.raises(RuntimeError) as caught:
            await series.open_turn(admission)
    assert type(caught.value) is RuntimeError
    assert caught.value.args == ("search_capture_series_cleanup_held",)
    assert len(allocations) == count and opened == []
    assert tuple(series.turns) == turns and series.sessions.active is active


async def _probe(scenario, root):
    assert scenario in SCENARIOS
    database_context = _database_at(root)
    database = await database_context.__aenter__()
    matches = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    assert len(matches) == 1
    custody = matches[0]
    engine, pool = database.engine, database.engine.pool
    factory, lease, epoch = database.factory, database.process_lease, database.process_epoch
    _PROBE_ROOTS.append((database_context, database, custody, engine, pool, factory, lease, epoch))
    _database_roots(database, custody, engine, pool, factory, lease)
    clock = FakeClock(_NOW)
    bridge = _SearchStatusBridge(process_epoch=epoch, clock=clock)
    binding = _SearchProcessBinding(
        lease=lease, factory=factory, database=database.path, epoch=epoch
    )
    bridge._configure_process_binding(binding)
    tracker, originals = PrivacyOperationTracker(None), []
    series = support.SearchCaptureSeries(
        database=database, clock=clock, bridge=bridge, tracker=tracker, originals=originals
    )
    sessions, provider, source = series.sessions, series.provider, series.source
    _PROBE_ROOTS.append((series, bridge, binding, tracker, originals, sessions, provider, source))
    allocations, manager_tasks, entered = [], [], asyncio.Event()
    make_original, wait_for_leases = (
        AsyncUnitOfWorkFactory.__call__,
        sessions._wait_for_context_leases,
    )

    def observe_allocation(selected_factory, *args, **kwargs):
        original = make_original(selected_factory, *args, **kwargs)
        if selected_factory is factory:
            allocations.append(original)
            _PROBE_ROOTS.append(original)
        return original

    async def observe_manager_wait(turn_id):
        turn = series.current
        assert turn is not None and turn_id == turn.admission.turn_id
        task = asyncio.current_task()
        assert task is sessions._operations[(turn_id, "finish")]
        manager_tasks.append(task)
        _PROBE_ROOTS.append(task)
        entered.set()
        await wait_for_leases(turn_id)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_allocation)
        patch.setattr(sessions, "_wait_for_context_leases", observe_manager_wait)
        if scenario.endswith("original_pending"):
            turn, error, rows, finish = await _pending_original(series, scenario)
        elif scenario == "open_setup_error":
            turn, error, rows, finish = await _open_setup_error(series)
        elif scenario == "prepare_setup_error":
            turn, error, rows, finish = await _prepare_setup_error(series)
        elif scenario == "task_construction":
            turn, error, rows, finish = await _task_construction(series)
        else:
            turn, error, rows, finish = await _wait_fault(series, scenario, entered, manager_tasks)
        context, subject, adult = turn.context, turn.subject, turn.adult
        setup = turn.setup_originals
        inventories = tuple(
            (items, tuple(items), tuple(item.transaction_outcome for item in items))
            for items in (originals, setup)
        )
        _PROBE_ROOTS.append((turn, error, context, subject, adult, inventories, rows))
        assert not any(operation is item for operation in originals for item in setup)
        assert all(item.terminal_release_complete for item in allocations)

        def require_roots():
            _database_roots(database, custody, engine, pool, factory, lease)
            _retained(series)
            assert series.database is database and series.clock is clock
            assert series.bridge is bridge and series.tracker is tracker
            assert series.sessions is sessions and series.provider is provider
            assert series.source is source and bridge._subject_source is source
            assert source._sessions is sessions and source._context_producer is provider
            assert source._uow_factory is factory and source._status is bridge
            assert provider._sessions is sessions and provider._search_subjects is source
            assert sessions._coordinator.operations is tracker
            assert bridge._process_binding is binding
            assert binding._factory is factory and binding._lease is lease
            assert binding._database == database.path and binding._epoch == epoch
            assert database.factory is factory and factory._engine is engine
            assert series.originals is originals and turn.setup_originals is setup
            assert len(series.turns) == 1 and series.turns[0] is turn and series.current is turn
            assert turn.context is context and turn.subject is subject and turn.adult is adult
            assert turn.record is None and bridge._slot is None
            if turn.setup_error is not None:
                assert sessions.active is (turn.admission if turn.opened else None)
                assert not turn.body_released and not turn.session_finished
                assert turn.finish_task is None
            for items, exact, outcomes in inventories:
                assert len(items) == len(exact)
                for actual, saved, outcome in zip(items, exact, outcomes, strict=True):
                    assert actual is saved and actual.transaction_outcome == outcome
                    assert outcome.exit_complete and actual.terminal_release_complete

        require_roots()
        setup_failed = scenario in {"open_setup_error", "prepare_setup_error"}
        if setup_failed:
            with pytest.raises(RuntimeError) as caught:
                await series.close()
            refusal = caught.value
            assert type(refusal) is RuntimeError
            assert refusal.args == ("search_capture_fixture_setup_unproven",)
            assert turn.setup_error is error
            assert turn.cleanup_errors == [refusal]
            assert turn.cleanup_errors[0] is refusal
            assert database.additional_cleanup_errors == [error, refusal]
            assert database.additional_cleanup_errors[0] is error
            assert database.additional_cleanup_errors[1] is refusal
            assert turn.finish_task is None and not turn.body_released and not turn.session_finished
            assert database.additional_cleanup_tasks == manager_tasks == []
            _PROBE_ROOTS.append(refusal)
        else:
            await series.finish_turn(turn, record=None)
            if finish is not None:
                assert turn.finish_task is finish
            finish = turn.finish_task
            assert finish is not None and finish.done() and not finish.cancelled()
            assert finish.result() is None
            assert turn.session_finished and turn.body_released
            assert database.additional_cleanup_tasks == [finish]
            assert len(manager_tasks) == 1
            native = manager_tasks[0]
            assert native is not finish and native.done() and not native.cancelled()
            assert native.result() is True
            assert sessions.active is None and sessions.inflight_operation_count == 0
            assert sessions._coordinator._reachy.stopped_turns == [turn.admission.turn_id]
            assert bridge._subject_preparation is None
            _shared_error(series, turn, error)
            with pytest.raises(RuntimeError) as caught:
                await series.close()
            assert type(caught.value) is RuntimeError
            assert caught.value.args == ("search_capture_series_cleanup_held",)
            _shared_error(series, turn, error)
            _PROBE_ROOTS.append((finish, native))
        errors = tuple(database.additional_cleanup_errors)
        tasks = tuple(database.additional_cleanup_tasks)
        await _refuse_reopen(series, allocations)
        assert tuple(database.additional_cleanup_errors) == errors
        assert tuple(database.additional_cleanup_tasks) == tasks
        require_roots()
        assert await _snapshot(database) == rows
        registration_closed = factory._registration_closed
        with pytest.raises(type(error)) as caught:
            await database_context.__aexit__(None, None, None)
        assert caught.value is error
        assert database.additional_cleanup_errors[0] is error
        assert tuple(database.additional_cleanup_errors) == errors
        assert tuple(database.additional_cleanup_tasks) == tasks
        assert factory._registration_closed is registration_closed
        require_roots()
        assert await _snapshot(database) == rows
        assert all(item.transaction_outcome.exit_complete for item in allocations)
        assert all(item.terminal_release_complete for item in allocations)


def main():
    scenario, raw_root = sys.argv[1:]
    root = Path(raw_root)
    assert scenario in SCENARIOS and root.is_absolute() and root.is_dir()
    asyncio.run(_probe(scenario, root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)


if __name__ == "__main__":
    main()
