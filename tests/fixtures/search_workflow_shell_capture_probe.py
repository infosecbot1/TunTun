"""Exact shell roots survive failed cleanup until normal child termination."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
from tuntun_core.services.sessions.turn_coordinator import SafetyBlockedError
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.fixtures.budget import catalog
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.integration.search import test_search_status_workflow_shell as shell
from tests.integration.search.test_search_existing_subject_capture_fixture import (
    _existing_adult_case,
)
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
)

SCENARIOS = (
    "unknown_start",
    "unknown_decision",
    "close_in_read",
    "close_after_exit",
)
_PROBE_ROOTS: list[object] = []


async def _probe(scenario, root):
    assert scenario in SCENARIOS
    database_context = _database_at(root)
    database = await database_context.__aenter__()
    matching = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    assert len(matching) == 1
    custody = matching[0]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _PROBE_ROOTS.append((database_context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    clock = FakeClock(_NOW)
    evidence = BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock)
    monkeypatch = pytest.MonkeyPatch()
    case_context = shell._case(database, clock, evidence, monkeypatch)
    case = await case_context.__aenter__()
    capture = case.capture
    context, record, subject = capture.context, case.record, capture.subject
    sessions, tracker, source = capture.sessions, capture.tracker, capture.source
    _PROBE_ROOTS.append((case_context, case, capture, context, record, subject, sessions, tracker))
    assert capture.record is record
    assert case.admission == capture.admission is sessions.active
    assert capture.originals is case.originals
    assert case.handoff.operations is tracker is sessions._coordinator.operations
    assert case.bridge._subject_source is source
    assert case.start._subject is subject
    assert all(item.terminal_release_complete for item in capture.setup_originals)
    assert not any(item is setup for item in case.originals for setup in capture.setup_originals)
    if scenario.startswith("unknown_"):
        original, token, prior = await shell._commit_fence_oracle(
            database,
            case,
            monkeypatch,
            path=scenario.removeprefix("unknown_"),
            fault="unknown",
        )
        attempt = record.status.attempt
        count = len(case.originals)
        # Physical COMMIT has happened. Freeze this post-fault logical state.
        rows = await shell._snapshot(database)
        assert attempt is not None and attempt.original is original
        assert attempt.permit is token
        acknowledged_before = (record.status.acknowledged, record.status.acknowledgment)
        assert case.handoff.status_acknowledge(record, token) == "unresolved"
        with pytest.raises(
            RuntimeError, match="^search_capture_fixture_status_original_pending$"
        ) as caught:
            await case_context.__aexit__(None, None, None)
        cleanup_error = caught.value
        assert capture.cleanup_errors == [cleanup_error]
        assert database.additional_cleanup_errors == [cleanup_error]
        assert case.lifetime_errors == [cleanup_error]
        assert capture.finish_task is None and not capture.body_released
        assert database.additional_cleanup_tasks == []
        assert record.status.attempt is attempt and attempt.original is original
        assert original.transaction_outcome.state == "unknown"
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
        assert case.handoff.status_acknowledge(record, token) == "unresolved"
        assert (record.status.acknowledged, record.status.acknowledgment) == acknowledged_before
        assert shell._cursor(case) == prior
        with pytest.raises(PermissionError):
            case.handoff.status_retry(record, token)
        with pytest.raises(PermissionError):
            case.handoff.status_mutation(
                record, event="decision_entered", sources=shell._SourceIds()
            )
        with monkeypatch.context() as patch:
            patch.setattr(shell.AsyncUnitOfWorkFactory, "__call__", shell._forbidden)
            with pytest.raises(PermissionError):
                await shell._call(case, "read")
        assert len(case.originals) == count
        assert record.status.attempt is attempt and attempt.permit is token
        assert shell._cursor(case) == prior
        assert await shell._snapshot(database) == rows
        assert not record.status.retired
        _PROBE_ROOTS.append((original, attempt, token, rows, cleanup_error))
    else:
        rows, prior, closes = await shell._read_fault_oracle(
            database, case, monkeypatch, fault=scenario
        )
        assert len(closes) == 1 and case.cleanups == closes
        cleanup = closes[0]
        owner = cleanup.owner
        assert owner is not None
        assert any(task is owner for task in database.additional_cleanup_tasks)
        _PROBE_ROOTS.append((cleanup, owner))
        with pytest.raises(
            PermissionError, match="^full_lifecycle_prerequisite_missing$"
        ) as caught:
            await case_context.__aexit__(None, None, None)
        cleanup_error = caught.value
        assert owner.done() and not owner.cancelled()
        assert owner.result().error is cleanup_error
        assert case.cleanups[0] is cleanup and cleanup.owner is owner
        assert tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
        assert record.closing and record.phase == "CLEANUP_FAILED"
        assert not record.status.retired
        assert shell._cursor(case) == prior
        assert await shell._snapshot(database) == rows
        finish = capture.finish_task
        assert finish is not None and finish is not owner
        assert finish.done() and not finish.cancelled()
        # This is the actual finish coroutine's exception, not a helper-raised
        # error with matching text. Capture close recorded this exact object.
        finish_error = finish.exception()
        assert type(finish_error) is SafetyBlockedError
        assert str(finish_error) == "turn_safety_blocked:provider_operations_unproven"
        with pytest.raises(SafetyBlockedError) as finish_caught:
            finish.result()
        assert finish_caught.value is finish_error
        assert capture.cleanup_errors == [finish_error]
        assert database.additional_cleanup_errors == [cleanup_error, finish_error]
        assert case.lifetime_errors == [cleanup_error, finish_error]
        assert database.additional_cleanup_tasks == [owner, finish]
        assert capture.body_released
        _PROBE_ROOTS.append((finish, finish_error, cleanup_error, rows))
    assert capture in support._CAPTURE_FIXTURE_CUSTODY
    assert not capture.session_finished
    assert capture.record is record and capture.context is context
    assert capture.subject is subject and capture.source is source
    assert capture.sessions is sessions and capture.tracker is tracker
    assert sessions.active is capture.admission
    assert case.primary is not None
    assert getattr(case.primary, "__notes__", ())
    _database_roots(database, custody, engine, pool, factory, lease)
    registration_closed = factory._registration_closed
    # Expected-exception scope contains ONLY the actual finalizer call.
    with pytest.raises(type(cleanup_error)) as finalizer_caught:
        await database_context.__aexit__(None, None, None)
    assert finalizer_caught.value is cleanup_error
    assert database.additional_cleanup_errors[0] is cleanup_error
    assert factory._registration_closed is registration_closed
    _database_roots(database, custody, engine, pool, factory, lease)
    assert await shell._snapshot(database) == rows
    # The refusing database finalizer ran no shutdown/dispose/unlink/release.
    assert capture in support._CAPTURE_FIXTURE_CUSTODY
    assert not capture.session_finished
    monkeypatch.undo()


PUBLIC_SCENARIOS = ("public_start", "public_decision")


async def _public_probe(scenario, root):
    assert scenario in PUBLIC_SCENARIOS
    database_context = _database_at(root)
    database = await database_context.__aenter__()
    matching = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    assert len(matching) == 1
    custody = matching[0]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _PROBE_ROOTS.append((database_context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    clock = FakeClock(_NOW)
    evidence = BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock)
    seed_context = _existing_adult_case(database, clock, catalog.__wrapped__(), evidence)
    seed, admission = await seed_context.__aenter__()
    _PROBE_ROOTS.append((seed_context, seed, admission))
    assert seed.workflow._handoff.current is None
    assert seed.bridge._slot is seed.bridge._subject_source is None
    assert seed.bridge._subject_preparation is None
    cloud = await seed.identity_services.consents.require_current_hmac_valid(
        seed.adult.household_id, seed.adult.id, ConsentPurpose.CLOUD_REASONING, clock.now()
    )
    assert cloud.granted and cloud.purpose is ConsentPurpose.CLOUD_REASONING
    monkeypatch = pytest.MonkeyPatch()
    case_context = shell._case(
        database,
        clock,
        evidence,
        monkeypatch,
        begin=False,
        existing_adult=(seed, admission),
    )
    case = await case_context.__aenter__()
    capture = case.capture
    context, subject, source = capture.context, capture.subject, capture.source
    sessions, tracker = capture.sessions, capture.tracker
    _PROBE_ROOTS.append((case_context, case, capture, context, subject, source, sessions, tracker))
    assert capture.record is case.handoff.current is None
    assert case.workflow is not seed.workflow
    assert case.workflow._authority_provider is source is seed.bridge._subject_source
    assert case.handoff.operations is tracker is seed.tracker
    assert capture.source_privacy is seed.privacy is tracker.authority
    assert capture.sessions._coordinator.privacy_authority is seed.privacy
    assert capture.sessions._coordinator.operations is tracker
    assert capture.originals is case.originals
    authority, cleanup, cleanup_error = await shell._public_write_failure_oracle(
        database,
        case,
        monkeypatch,
        seed=seed,
        cloud=cloud,
        failure_at=scenario.removeprefix("public_"),
    )
    record, owner = case.record, cleanup.owner
    assert owner is not None and owner.done() and not owner.cancelled()
    assert owner.result().error is cleanup_error
    assert database.additional_cleanup_tasks == [owner]
    # The oracle already observed the real resource failure; case lifetime now
    # persists that exact error and tries the genuine manager finish.
    _PROBE_ROOTS.append(
        (
            authority,
            cloud,
            record,
            cleanup,
            owner,
            cleanup_error,
            tuple(case.originals),
            tuple(case.authority_originals),
        )
    )
    rows, prior = await shell._snapshot(database), shell._cursor(case)
    with pytest.raises(PermissionError) as caught:
        await case_context.__aexit__(None, None, None)
    assert caught.value is cleanup_error
    assert caught.value.args == ("full_lifecycle_prerequisite_missing",)
    assert cleanup.owner is owner and owner.result().error is cleanup_error
    assert tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
    assert record.closing and record.phase == "CLEANUP_FAILED"
    assert not record.status.retired
    assert record.status.attempt is None
    assert record.status.acknowledgment == "rolled_back"
    assert shell._cursor(case) == prior
    assert await shell._snapshot(database) == rows
    finish = capture.finish_task
    assert finish is not None and finish is not owner
    assert finish.done() and not finish.cancelled()
    finish_error = finish.exception()
    assert type(finish_error) is SafetyBlockedError
    assert str(finish_error) == "turn_safety_blocked:provider_operations_unproven"
    with pytest.raises(SafetyBlockedError) as finish_caught:
        finish.result()
    assert finish_caught.value is finish_error
    assert capture.cleanup_errors == [finish_error]
    assert database.additional_cleanup_errors == [cleanup_error, finish_error]
    assert case.lifetime_errors == [cleanup_error, finish_error]
    assert database.additional_cleanup_tasks == [owner, finish]
    assert capture.body_released and not capture.session_finished
    assert capture in support._CAPTURE_FIXTURE_CUSTODY
    assert capture.context is context and capture.subject is subject
    assert capture.source is source and capture.sessions is sessions
    assert capture.tracker is tracker and capture.record is record
    assert capture.sessions.active is capture.admission
    assert case.primary is not None and getattr(case.primary, "__notes__", ())
    assert case.authority_originals
    assert all(item.terminal_release_complete for item in case.authority_originals)
    assert all(item.terminal_release_complete for item in case.originals)
    _PROBE_ROOTS.append((finish, finish_error, rows, prior))
    _database_roots(database, custody, engine, pool, factory, lease)
    # This is the real seed context's finalizer. Its untouched answer workflow
    # never owned the new capture session or the public shell record.
    assert await seed_context.__aexit__(None, None, None) is False
    assert seed.workflow._handoff.current is None
    assert capture in support._CAPTURE_FIXTURE_CUSTODY
    assert not capture.session_finished
    assert database.additional_cleanup_errors == [cleanup_error, finish_error]
    assert database.additional_cleanup_tasks == [owner, finish]
    assert await shell._snapshot(database) == rows
    registration_closed = factory._registration_closed
    with pytest.raises(PermissionError) as finalizer_caught:
        await database_context.__aexit__(None, None, None)
    assert finalizer_caught.value is cleanup_error
    assert database.additional_cleanup_errors[0] is cleanup_error
    assert factory._registration_closed is registration_closed
    _database_roots(database, custody, engine, pool, factory, lease)
    assert await shell._snapshot(database) == rows
    assert capture in support._CAPTURE_FIXTURE_CUSTODY
    assert not capture.session_finished
    assert record.status.acknowledgment == "rolled_back" and not record.status.retired
    assert shell._cursor(case) == prior
    monkeypatch.undo()


def main():
    scenario, raw_root = sys.argv[1:]
    root = Path(raw_root)
    assert root.is_absolute() and root.is_dir()
    if scenario in PUBLIC_SCENARIOS:
        asyncio.run(_public_probe(scenario, root))
    else:
        assert scenario in SCENARIOS
        asyncio.run(_probe(scenario, root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)


if __name__ == "__main__":
    main()
