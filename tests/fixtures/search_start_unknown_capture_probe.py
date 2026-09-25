"""A genuine UNKNOWN start keeps capture custody without starting finish."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from sqlalchemy.engine import Connection
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.fixtures.budget import catalog
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.integration.search import test_search_status_budget_writes as budget
from tests.integration.search import test_search_status_start_replay as replay

_PROBE_ROOTS: list[object] = []


async def _snapshot(database, observations):
    original = database.factory()
    observations.append(original)
    async with original:
        return await original.run_sync(budget._snapshot_in_uow)


def _reject_lookup(owner, start):
    with pytest.raises(PermissionError) as caught:
        replay._lookup(owner, start)
    assert type(caught.value) is PermissionError
    assert caught.value.args == ("search_status_write_rejected",)


async def _probe(scenario, root):
    assert scenario == "start_unknown"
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
    case_context = replay._case(database, clock, catalog.__wrapped__(), evidence)
    owner, originals = await case_context.__aenter__()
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
    observations = []
    _PROBE_ROOTS.append(
        (
            case_context,
            owner,
            originals,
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
            observations,
        )
    )
    assert owner.subject is subject and capture.originals is owner.originals
    assert owner.handoff.operations is tracker is sessions._coordinator.operations
    assert owner.handoff.status is bridge and bridge._subject_source is source
    assert record.admission == admission and sessions.active is admission
    await replay._install(database, owner, originals)
    start = owner.handoff.status_start(record)
    original = replay._new_original(database, originals)
    real_commit = Connection.commit
    lost = replay._DeliveryLost("native ambiguous commit")
    _PROBE_ROOTS.append((start, original, lost))

    def unknown(connection):
        real_commit(connection)
        raise lost

    with pytest.MonkeyPatch.context() as patch, pytest.raises(replay._DeliveryLost) as caught:
        async with original:
            owner.handoff.status_bind_transaction(record, start, original)
            await original.run_sync(replay._start_callback(owner.repository, start))
            patch.setattr(Connection, "commit", unknown)
            await original.commit()
    assert caught.value is lost and type(caught.value) is replay._DeliveryLost
    assert caught.value.args == ("native ambiguous commit",)
    outcome = original.transaction_outcome
    assert outcome.state == "unknown" and outcome.exit_complete is True
    assert original.terminal_release_complete
    assert owner.handoff.status_acknowledge(record, start) == "unresolved"
    _reject_lookup(owner, start)
    await original.aclose()
    assert owner.handoff.status_acknowledge(record, start) == "unresolved"
    _reject_lookup(owner, start)
    assert original.transaction_outcome == outcome and original.terminal_release_complete
    assert len(originals) == 2 and originals[-1] is original
    attempt = record.status.attempt
    assert attempt is not None and attempt.original is original and attempt.permit is start
    settlement = attempt.settlement
    # Actual acknowledgment settles a non-active native outcome even though
    # UNKNOWN cannot resolve logical ownership or release attempt.original.
    assert settlement.done() and not settlement.cancelled() and settlement.result() is None
    acknowledged = (record.status.acknowledged, record.status.acknowledgment)
    phase, closing, fault = record.phase, record.closing, tracker._fault
    body_lease, producer = record.lease, record.producer_quiescent
    assert not closing and record.cleanup is None and body_lease is not None
    assert fault is None
    rows, prior = await _snapshot(database, observations), budget._cursor(owner)
    collections = (originals, owner.originals, capture.setup_originals)
    assert all(
        first is not second
        for index, first in enumerate(collections)
        for second in collections[index + 1 :]
    )
    witnesses = tuple(
        (items, tuple(items), tuple(item.transaction_outcome for item in items))
        for items in collections
    )
    _PROBE_ROOTS.append(
        (attempt, settlement, outcome, acknowledged, body_lease, producer, rows, prior)
    )
    _PROBE_ROOTS.append(witnesses)
    assert capture.cleanup_errors == database.additional_cleanup_errors == []
    assert database.additional_cleanup_tasks == []

    async def require_retained():
        _database_roots(database, custody, engine, pool, factory, lease)
        assert any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
        assert capture.record is record and capture.context is context
        assert capture.subject is subject and capture.source is source
        assert capture.provider is provider and capture.bridge is bridge
        assert capture.sessions is sessions and sessions.active is admission
        assert sessions.inflight_operation_count == 0
        assert capture.admission is admission and capture.tracker is tracker
        assert bridge._subject_source is source
        assert source._sessions is sessions and source._context_producer is provider
        assert source._uow_factory is factory and source._status is bridge
        assert provider._sessions is sessions and provider._search_subjects is source
        assert capture.originals is owner.originals
        assert capture.finish_task is None and not capture.body_released
        assert not capture.session_finished and database.additional_cleanup_tasks == []
        assert record.cleanup is None and record.phase == phase and record.closing is closing
        assert record.lease is body_lease and record.producer_quiescent is producer
        assert tracker._fault is fault and not record.status.retired
        assert record.status.attempt is attempt
        assert attempt.original is original and attempt.permit is start
        assert attempt.settlement is settlement
        assert settlement.done() and not settlement.cancelled() and settlement.result() is None
        assert original.transaction_outcome == outcome
        assert outcome.state == "unknown" and outcome.exit_complete
        assert original.terminal_release_complete
        assert owner.handoff.status_acknowledge(record, start) == "unresolved"
        _reject_lookup(owner, start)
        assert (record.status.acknowledged, record.status.acknowledgment) == acknowledged
        for items, exact, outcomes in witnesses:
            assert len(items) == len(exact)
            for actual, saved, native in zip(items, exact, outcomes, strict=True):
                assert actual is saved and actual.transaction_outcome == native
                assert native.exit_complete and actual.terminal_release_complete
        assert budget._cursor(owner) == prior
        assert await _snapshot(database, observations) == rows
        assert all(item.transaction_outcome.exit_complete for item in observations)
        assert all(item.terminal_release_complete for item in observations)

    await require_retained()
    with pytest.raises(RuntimeError) as caught:
        await case_context.__aexit__(None, None, None)
    pending_error = caught.value
    assert type(pending_error) is RuntimeError
    assert pending_error.args == ("search_capture_fixture_status_original_pending",)
    assert capture.cleanup_errors == [pending_error]
    assert database.additional_cleanup_errors == [pending_error]
    assert capture.cleanup_errors[0] is database.additional_cleanup_errors[0] is pending_error
    _PROBE_ROOTS.append(pending_error)
    await require_retained()
    registration_closed = factory._registration_closed
    with pytest.raises(RuntimeError) as finalizer_caught:
        await database_context.__aexit__(None, None, None)
    assert finalizer_caught.value is pending_error
    assert finalizer_caught.value.args == ("search_capture_fixture_status_original_pending",)
    assert capture.cleanup_errors == database.additional_cleanup_errors == [pending_error]
    assert factory._registration_closed is registration_closed
    await require_retained()


def main():
    scenario, raw_root = sys.argv[1:]
    root = Path(raw_root)
    assert scenario == "start_unknown" and root.is_absolute() and root.is_dir()
    asyncio.run(_probe(scenario, root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)


if __name__ == "__main__":
    main()
