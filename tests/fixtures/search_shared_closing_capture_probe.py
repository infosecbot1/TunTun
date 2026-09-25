"""Shared budget closing failures retain native roots until normal child exit."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
from tuntun_core.services.search.operation_handoff import _SearchOperationClosed
from tuntun_core.services.sessions.turn_coordinator import SafetyBlockedError
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.fixtures.budget import catalog
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.integration.search import test_search_status_budget_writes as budget

SCENARIOS = ("rolled_back_closing", "committed_closing", "committed_read_exit_closing")
_PROBE_ROOTS: list[object] = []


def _retain_cleanup(database, cleanup):
    task = cleanup.owner
    assert task is not None
    assert database.additional_cleanup_tasks == []
    database.additional_cleanup_tasks.append(task)
    _PROBE_ROOTS.append((cleanup, task))


async def _pre_resume_closing_oracle(database, owner, outcome):
    await budget._ready(database, owner)
    request = budget._request(owner)
    if outcome == "rolled_back":
        _, permit, reservation_id, _ = await budget._rolled_back(database, owner, request)
    else:
        assert outcome == "committed"
        prepared, permit, reservation_id = budget._prepare(owner, request)
        await budget._reserve(owner, prepared, permit)
    retained, actual_outcome = owner.handoff._status_reservation_attempt(owner.record)
    assert retained is permit and actual_outcome == outcome
    original = owner.originals[-1]
    assert original.transaction_outcome.state == outcome
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    _PROBE_ROOTS.append((request, permit, reservation_id, original, outcome))
    cleanup = owner.handoff._request(owner.record, "error")
    _retain_cleanup(database, cleanup)
    primary = RuntimeError("test close fence")
    _PROBE_ROOTS.append(primary)
    try:
        before, prior = await budget._snapshot(database), budget._cursor(owner)
        original_count = len(owner.originals)
        with (
            budget._source_inserts(database) as inserts,
            pytest.raises(_SearchOperationClosed) as caught,
        ):
            await owner.service._resume_reservation(handoff=owner.handoff, record=owner.record)
        assert type(caught.value) is _SearchOperationClosed
        assert caught.value.args == ("search_operation_closed",)
        assert inserts == []
        assert len(owner.originals) == original_count
        assert await budget._snapshot(database) == before and budget._cursor(owner) == prior
    finally:
        await owner.handoff.failed(owner.record, primary)
        assert cleanup.owner is not None and cleanup.owner.done()
    assert len(owner.originals) == original_count
    assert original.transaction_outcome.state == outcome
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    return cleanup, primary, before, prior


async def _read_exit_closing_oracle(database, owner, monkeypatch):
    await budget._ready(database, owner)
    request = budget._request(owner)
    prepared, permit, reservation_id = budget._prepare(owner, request)
    result = await budget._reserve(owner, prepared, permit)
    source = await budget._assert_bound(database, owner, request, result)
    original = owner.originals[-1]
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    before, prior = await budget._snapshot(database), budget._cursor(owner)
    original_count, exited = len(owner.originals), budget.AsyncUnitOfWork.__aexit__
    cleanup = None
    observed_exits = []
    primary = RuntimeError("test read-exit close fence")
    _PROBE_ROOTS.append((request, permit, reservation_id, result, source, original, primary))

    async def fence_after_actual_exit(original, exc_type, exc_value, traceback):
        nonlocal cleanup
        value = await exited(original, exc_type, exc_value, traceback)
        if any(original is actual for actual in owner.originals[original_count:]):
            assert original.transaction_outcome.exit_complete
            observed_exits.append(original)
            cleanup = owner.handoff._request(owner.record, "error")
            _retain_cleanup(database, cleanup)
        return value

    try:
        with monkeypatch.context() as patch:
            patch.setattr(budget.AsyncUnitOfWork, "__aexit__", fence_after_actual_exit)
            with (
                budget._source_inserts(database) as inserts,
                pytest.raises(_SearchOperationClosed) as caught,
            ):
                await owner.service._resume_reservation(handoff=owner.handoff, record=owner.record)
        assert type(caught.value) is _SearchOperationClosed
        assert caught.value.args == ("search_operation_closed",)
        assert len(observed_exits) == 1 and inserts == []
        assert await budget._assert_bound(database, owner, request, result, revision=2) == source
        assert len(owner.originals) == original_count + 1
        assert observed_exits[0] is owner.originals[-1]
        assert observed_exits[0].transaction_outcome.exit_complete
        assert observed_exits[0].terminal_release_complete
        assert await budget._snapshot(database) == before and budget._cursor(owner) == prior
    finally:
        if cleanup is not None:
            await owner.handoff.failed(owner.record, primary)
            assert cleanup.owner is not None and cleanup.owner.done()
    assert cleanup is not None
    assert len(owner.originals) == original_count + 1
    assert observed_exits[0] is owner.originals[-1]
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    _PROBE_ROOTS.append(observed_exits)
    return cleanup, primary, before, prior


async def _probe(scenario, root):
    assert scenario in SCENARIOS
    database_context = budget._database_at(root)
    database = await database_context.__aenter__()
    matching = [item for item in budget._DATABASE_CUSTODY if item["factory"] is database.factory]
    assert len(matching) == 1
    custody = matching[0]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _PROBE_ROOTS.append((database_context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    clock = FakeClock(budget._NOW)
    evidence = BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock)
    monkeypatch = pytest.MonkeyPatch()
    owner_context = budget._owner(database, clock, catalog.__wrapped__(), evidence)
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
    assert capture.subject is owner.subject
    assert capture.originals is owner.originals
    assert owner.handoff.operations is tracker is sessions._coordinator.operations
    assert owner.handoff.status is bridge and bridge._subject_source is source
    assert admission == record.admission and sessions.active is admission
    assert all(item.terminal_release_complete for item in capture.setup_originals)
    assert not any(item is setup for item in owner.originals for setup in capture.setup_originals)
    if scenario == "committed_read_exit_closing":
        cleanup, primary, rows, prior = await _read_exit_closing_oracle(
            database, owner, monkeypatch
        )
    else:
        cleanup, primary, rows, prior = await _pre_resume_closing_oracle(
            database, owner, scenario.removesuffix("_closing")
        )
    cleanup_owner = cleanup.owner
    assert cleanup_owner is not None and cleanup_owner.done() and not cleanup_owner.cancelled()
    assert database.additional_cleanup_tasks == [cleanup_owner]
    cleanup_result = cleanup_owner.result()
    cleanup_error = cleanup_result.error
    assert type(cleanup_error) is AssertionError
    assert cleanup_error.args == ("these fixtures never claim resource cleanup",)
    assert cleanup.settlement.done() and cleanup.settlement.result().error is cleanup_error
    assert "additional search cleanup failure: AssertionError" in primary.__notes__
    assert database.additional_cleanup_errors == []
    database.additional_cleanup_errors.append(cleanup_error)
    originals = tuple(owner.originals)
    outcomes = tuple(item.transaction_outcome.state for item in originals)
    _PROBE_ROOTS.append((cleanup_result, cleanup_error, rows, prior, originals, outcomes))

    async def require_retained():
        _database_roots(database, custody, engine, pool, factory, lease)
        assert capture in support._CAPTURE_FIXTURE_CUSTODY and not capture.session_finished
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
        assert cleanup.owner is cleanup_owner and cleanup_owner.result() is cleanup_result
        assert cleanup_result.error is cleanup_error
        assert len(owner.originals) == len(originals)
        for actual, original, outcome in zip(owner.originals, originals, outcomes, strict=True):
            assert actual is original
            assert actual.transaction_outcome.state == outcome
            assert actual.transaction_outcome.exit_complete and actual.terminal_release_complete
        assert await budget._snapshot(database) == rows and budget._cursor(owner) == prior

    await require_retained()
    # Scope only the real owner finalizer; its actual manager finish must fail.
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
    assert capture.cleanup_errors == [finish_error]
    assert database.additional_cleanup_errors == [cleanup_error, finish_error]
    assert database.additional_cleanup_tasks == [cleanup_owner, finish]
    assert capture.body_released
    _PROBE_ROOTS.append((finish, finish_error))
    await require_retained()
    registration_closed = factory._registration_closed
    # The first genuine retained cleanup error makes database teardown refuse.
    with pytest.raises(AssertionError) as finalizer_caught:
        await database_context.__aexit__(None, None, None)
    assert finalizer_caught.value is cleanup_error
    assert finalizer_caught.value.args == ("these fixtures never claim resource cleanup",)
    assert factory._registration_closed is registration_closed
    assert capture.cleanup_errors == [finish_error]
    assert database.additional_cleanup_errors == [cleanup_error, finish_error]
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
