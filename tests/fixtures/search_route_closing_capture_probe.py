"""Native route/start cleanup failures remain held until normal child exit."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
from tuntun_core.services.search.operation_handoff import _OperationHandoff, _SearchOperationClosed
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.sessions.turn_coordinator import SafetyBlockedError
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.fixtures.budget import catalog
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.integration.search import test_search_status_budget_writes as budget
from tests.integration.search import test_search_status_route_writes as routes
from tests.integration.search import test_search_status_start_replay as replay
from tests.integration.search.test_search_status_budget_shell import _worker_loop_action

SCENARIOS = (
    "route_committed_read_exit_closing",
    "route_rolled_back_superseded",
    "route_rolled_back_closing",
    "route_committed_closing",
    "start_close_between_lookups",
)
_PROBE_ROOTS: list[object] = []


def _retain_cleanup(database, cleanup):
    assert cleanup.owner is not None
    assert database.additional_cleanup_tasks == []
    database.additional_cleanup_tasks.append(cleanup.owner)
    _PROBE_ROOTS.append((cleanup, cleanup.owner, cleanup.settlement))


def _cleanup_failure(cleanup):
    task = cleanup.owner
    assert task is not None and task.done() and not task.cancelled()
    result = task.result()
    error = result.error
    assert type(error) is AssertionError
    assert error.args == ("these fixtures never claim resource cleanup",)
    # These callers await the owner directly; only handoff._wait settles this.
    assert not cleanup.settlement.done()
    _PROBE_ROOTS.append((result, error))
    return error


async def _route_read_exit(database, owner, monkeypatch):
    route = await routes._reserved_route(database, owner)
    permit = routes._seal(owner, route)
    adapter, originals = routes._adapter(database, owner)
    _PROBE_ROOTS.append((route, permit, adapter, originals))
    await routes._persist(adapter, owner, route, permit)
    assert originals[-1].transaction_outcome.state == "committed"
    count, exit_uow = len(originals), routes.AsyncUnitOfWork.__aexit__
    before, prior = await budget._snapshot(database), budget._cursor(owner)
    cleanup, read_exits = None, []

    async def fence_at_exit(original, *args):
        nonlocal cleanup
        result = await exit_uow(original, *args)
        if any(original is value for value in originals[count:]):
            assert original.transaction_outcome.exit_complete
            read_exits.append(original)
            cleanup = owner.handoff._request(owner.record, "error")
            _retain_cleanup(database, cleanup)
        return result

    try:
        with monkeypatch.context() as patch:
            patch.setattr(routes.AsyncUnitOfWork, "__aexit__", fence_at_exit)
            with (
                routes._sql(database) as statements,
                pytest.raises((PermissionError, _SearchOperationClosed)) as caught,
            ):
                await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
        assert type(caught.value) is _SearchOperationClosed
        assert caught.value.args == ("search_operation_closed",)
        assert len(read_exits) == 1
        assert budget._cursor(owner)[1] == 3

        def source(tx):
            assert (
                tx.exec_driver_sql(
                    "SELECT value_json FROM runtime_settings WHERE key=?",
                    (SqlSearchRouteAuthorizations._key(route.route_authorization_id),),
                ).scalar_one()
                == canonical_bytes(route).decode()
            )

        async with database.factory() as original:
            await original.run_sync(source)
        assert routes._writes(statements) == []
        assert len(originals) == count + 1 and read_exits[0] is originals[-1]
        assert read_exits[0].terminal_release_complete
        assert await budget._snapshot(database) == before and budget._cursor(owner) == prior
    finally:
        await routes._close_originals_and_drain_cleanup(owner, permit, originals, cleanup)
    assert cleanup is not None
    assert len(originals) == count + 1 and read_exits[0] is originals[-1]
    assert originals[0].transaction_outcome.state == "committed"
    assert permit._route_input == canonical_bytes(route)
    _PROBE_ROOTS.append(read_exits)
    return cleanup, originals, before, prior


async def _route_lookup(database, owner, scenario):
    outcome = "rolled_back" if scenario.startswith("route_rolled_back") else "committed"
    route = await routes._reserved_route(database, owner)
    permit = routes._seal(owner, route)
    adapter, originals = routes._adapter(database, owner)
    _PROBE_ROOTS.append((route, permit, adapter, originals))
    if outcome == "rolled_back":
        await routes._rolled_back(database, owner, adapter, originals, route, permit)
    else:
        await routes._persist(adapter, owner, route, permit)
    assert owner.handoff._status_route_attempt(owner.record) == (permit, outcome)
    assert originals[-1].transaction_outcome.state == outcome
    assert originals[-1].transaction_outcome.exit_complete
    if scenario == "route_rolled_back_superseded":
        before, prior = await budget._snapshot(database), budget._cursor(owner)
        with routes._sql(database) as statements, pytest.raises(PermissionError):
            owner.handoff.status_mutation(
                owner.record,
                event="active_phase_refresh",
                sources=prior[5],
            )
        assert routes._writes(statements) == []
        assert await budget._snapshot(database) == before and budget._cursor(owner) == prior
        assert owner.handoff._status_route_attempt(owner.record) == (permit, "rolled_back")
    cleanup = owner.handoff._request(owner.record, "error")
    _retain_cleanup(database, cleanup)
    try:
        before, prior, count = (
            await budget._snapshot(database),
            budget._cursor(owner),
            len(originals),
        )
        with (
            routes._sql(database) as statements,
            pytest.raises((PermissionError, _SearchOperationClosed)) as caught,
        ):
            await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
        assert type(caught.value) is _SearchOperationClosed
        assert caught.value.args == ("search_operation_closed",)
        assert routes._writes(statements) == [] and len(originals) == count
        assert await budget._snapshot(database) == before and budget._cursor(owner) == prior
    finally:
        await routes._close_originals_and_drain_cleanup(owner, permit, originals, cleanup)
    assert len(originals) == count
    assert originals[-1].transaction_outcome.state == outcome
    assert originals[-1].transaction_outcome.exit_complete
    assert permit._route_input == canonical_bytes(route)
    return cleanup, originals, before, prior


async def _start_read(database, owner, originals, monkeypatch):
    start = await replay._start(database, owner, originals)
    start_original = originals[-1]
    start_outcome = start_original.transaction_outcome
    await replay._decision(database, owner, originals)
    before, prior = await budget._snapshot(database), budget._cursor(owner)
    verify, lookup = (
        replay.SqlSearchStatusRepository.verify_started_in_uow,
        _OperationHandoff._status_committed_start,
    )
    lookups, verified, delivered = [], [], []
    cleanup = None
    count = len(originals)
    retained = replay._lookup(owner, start)
    _PROBE_ROOTS.append((start, start_original, start_outcome, retained, originals))

    def request_close():
        nonlocal cleanup
        cleanup = owner.handoff._request(owner.record, "stop")
        _retain_cleanup(database, cleanup)
        assert owner.record.closing

    def observe(handoff, record, permit):
        if lookups:
            assert verified == [True] and originals[-1].transaction_outcome.exit_complete
        lookups.append(True)
        return lookup(handoff, record, permit)

    with _worker_loop_action(request_close) as pause:

        def read(repository, tx, **kwargs):
            verify(repository, tx, **kwargs)
            verified.append(True)
            pause()

        with replay._read_only(monkeypatch) as patch, replay._sql(database) as statements:
            patch.setattr(replay.SqlSearchStatusRepository, "verify_started_in_uow", read)
            patch.setattr(_OperationHandoff, "_status_committed_start", observe)
            with pytest.raises(_SearchOperationClosed) as caught:
                delivered.append(await replay._read(database, owner, start, originals))
    assert type(caught.value) is _SearchOperationClosed
    assert caught.value.args == ("search_operation_closed",)
    assert len(lookups) == 2 and delivered == []
    replay._assert_read_sql(statements)
    assert await budget._snapshot(database) == before and budget._cursor(owner) == prior
    assert cleanup is not None
    assert len(originals) == count + 1
    assert (
        originals[-1].transaction_outcome.exit_complete and originals[-1].terminal_release_complete
    )
    assert start_original.transaction_outcome == start_outcome
    assert start_outcome.state == "committed" and start_outcome.exit_complete
    _PROBE_ROOTS.append((lookups, verified, delivered))
    return cleanup, before, prior


async def _probe(scenario, root):
    assert scenario in SCENARIOS
    database_context = budget._database_at(root)
    database = await database_context.__aenter__()
    matches = [item for item in budget._DATABASE_CUSTODY if item["factory"] is database.factory]
    assert len(matches) == 1
    custody = matches[0]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _PROBE_ROOTS.append((database_context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    clock = FakeClock(budget._NOW)
    evidence = BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock)
    monkeypatch = pytest.MonkeyPatch()
    is_start = scenario == "start_close_between_lookups"
    if is_start:
        owner_context = replay._case(database, clock, catalog.__wrapped__(), evidence)
        owner, originals = await owner_context.__aenter__()
    else:
        owner_context = routes._owner(database, clock, catalog.__wrapped__(), evidence)
        owner = await owner_context.__aenter__()
    captures = [
        item
        for item in support._CAPTURE_FIXTURE_CUSTODY
        if item.database is database
        and item.record is owner.record
        and item.originals is owner.originals
    ]
    assert len(captures) == 1
    capture = captures[0]
    record, tracker, sessions = owner.record, capture.tracker, capture.sessions
    context, subject, source = capture.context, capture.subject, capture.source
    admission, provider, bridge = capture.admission, capture.provider, capture.bridge
    _PROBE_ROOTS.append(
        (
            owner_context,
            owner,
            capture,
            record,
            tracker,
            sessions,
            context,
            subject,
            source,
            admission,
            provider,
            bridge,
        )
    )
    assert subject is owner.subject and capture.originals is owner.originals
    assert owner.handoff.operations is tracker is sessions._coordinator.operations
    assert owner.handoff.status is bridge and bridge._subject_source is source
    assert admission == record.admission and sessions.active is admission
    assert all(item.terminal_release_complete for item in capture.setup_originals)
    if is_start:
        cleanup, rows, prior = await _start_read(database, owner, originals, monkeypatch)
    elif scenario == "route_committed_read_exit_closing":
        cleanup, originals, rows, prior = await _route_read_exit(database, owner, monkeypatch)
    else:
        cleanup, originals, rows, prior = await _route_lookup(database, owner, scenario)
    assert originals is not owner.originals and originals is not capture.setup_originals
    assert owner.originals is not capture.setup_originals
    collections = (originals, owner.originals, capture.setup_originals)
    witnesses = tuple(
        (items, tuple(items), tuple(item.transaction_outcome for item in items))
        for items in collections
    )
    assert not any(
        first is second
        for index, items in enumerate(collections)
        for other in collections[index + 1 :]
        for first in items
        for second in other
    )
    _PROBE_ROOTS.append((collections, witnesses, rows, prior))
    cleanup_owner, settlement = cleanup.owner, cleanup.settlement
    assert cleanup_owner is not None
    assert database.additional_cleanup_tasks == [cleanup_owner]
    assert database.additional_cleanup_errors == []
    if not is_start:
        cleanup_error = _cleanup_failure(cleanup)
        database.additional_cleanup_errors.append(cleanup_error)

    async def require_retained():
        _database_roots(database, custody, engine, pool, factory, lease)
        assert any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
        assert not capture.session_finished
        assert capture.record is record and capture.context is context
        assert capture.subject is subject and capture.source is source
        assert capture.provider is provider and capture.bridge is bridge
        assert bridge._subject_source is source
        assert capture.sessions is sessions and sessions.active is admission
        assert capture.admission is admission and capture.tracker is tracker
        assert capture.originals is owner.originals
        assert tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
        assert record.closing and record.phase == "CLEANUP_FAILED"
        assert not record.status.retired
        assert cleanup.owner is cleanup_owner and cleanup.settlement is settlement
        assert not settlement.done()
        assert cleanup_owner.done() and not cleanup_owner.cancelled()
        assert cleanup_owner.result().error is cleanup_error
        for items, exact, outcomes in witnesses:
            assert len(items) == len(exact)
            for actual, original, outcome in zip(items, exact, outcomes, strict=True):
                assert actual is original and actual.transaction_outcome == outcome
                assert outcome.exit_complete and actual.terminal_release_complete
        assert await budget._snapshot(database) == rows and budget._cursor(owner) == prior

    if not is_start:
        await require_retained()
    # Start's unchanged _case performs its own local-original close and drain.
    with pytest.raises(SafetyBlockedError) as caught:
        await owner_context.__aexit__(None, None, None)
    finish = capture.finish_task
    assert finish is not None and finish is not cleanup_owner
    assert finish.done() and not finish.cancelled()
    finish_error = finish.exception()
    assert finish_error is caught.value and type(finish_error) is SafetyBlockedError
    assert finish_error.args == ("turn_safety_blocked:provider_operations_unproven",)
    with pytest.raises(SafetyBlockedError) as finish_caught:
        finish.result()
    assert finish_caught.value is finish_error
    if is_start:
        assert database.additional_cleanup_errors == [finish_error]
        cleanup_error = _cleanup_failure(cleanup)
        database.additional_cleanup_errors.append(cleanup_error)
        errors = [finish_error, cleanup_error]
    else:
        errors = [cleanup_error, finish_error]
    assert capture.cleanup_errors == [finish_error]
    assert database.additional_cleanup_errors == errors
    assert database.additional_cleanup_tasks == [cleanup_owner, finish]
    assert capture.body_released
    _PROBE_ROOTS.append((finish, finish_error, cleanup_error, errors))
    await require_retained()
    registration_closed = factory._registration_closed
    first_error = errors[0]
    with pytest.raises(SafetyBlockedError if is_start else AssertionError) as finalizer_caught:
        await database_context.__aexit__(None, None, None)
    assert finalizer_caught.value is first_error
    assert finalizer_caught.value.args == first_error.args
    assert factory._registration_closed is registration_closed
    assert capture.cleanup_errors == [finish_error]
    assert database.additional_cleanup_errors == errors
    assert database.additional_cleanup_tasks == [cleanup_owner, finish]
    await require_retained()
    monkeypatch.undo()


def main():
    scenario, raw_root = sys.argv[1:]
    root = Path(raw_root)
    assert scenario in SCENARIOS and root.is_absolute() and root.is_dir()
    asyncio.run(_probe(scenario, root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)


if __name__ == "__main__":
    main()
