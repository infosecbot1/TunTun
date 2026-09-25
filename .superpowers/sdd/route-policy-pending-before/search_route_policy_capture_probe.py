"""Preserve the real closed-owner policy body and its refused native cleanup."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_PROBE_ROOTS: list[object] = []


def run_capture_child(tmp_path, scenario):
    assert scenario == "closed_owner"
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [sys.executable, "-B", "-m", __name__, scenario, str(tmp_path)],
        cwd=_ROOT,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=False,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=40)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate(timeout=5)
            raise AssertionError(
                f"route policy child timed out\nstdout:\n{stdout}\nstderr:\n{stderr}"
            ) from None
        assert child.poll() == child.returncode == 0, (
            f"route policy child failed\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    if stderr:
        print(stderr, file=sys.stderr, end="")


async def _probe(root):
    import pytest
    from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
    from tuntun_core.services.search.operation_handoff import _Result
    from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, SafetyBlockedError
    from tuntun_testing.fake_clock import FakeClock

    from tests.fixtures.budget import budget_evidence, catalog
    from tests.fixtures.search_answer_direct_capture_probe import (
        _check_background,
        _observe_native_tasks,
        _same_items,
        _terminal,
    )
    from tests.fixtures.search_capture_fault_probe import _database_roots
    from tests.fixtures.search_subject_capture import _CAPTURE_FIXTURE_CUSTODY
    from tests.integration.search import test_search_status_route_policy as policy
    from tests.integration.search.test_search_status_budget_writes import (
        _DATABASE_CUSTODY,
        _NOW,
        _database_at,
    )

    context = _database_at(root)
    database = await context.__aenter__()
    (custody,) = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool, factory, lease = (
        database.engine,
        database.engine.pool,
        database.factory,
        database.process_lease,
    )
    evidence, native_evidence = {}, {}
    owner_task = asyncio.current_task()
    assert owner_task is not None
    _PROBE_ROOTS.append(
        (
            context,
            database,
            custody,
            engine,
            pool,
            factory,
            lease,
            evidence,
            native_evidence,
            owner_task,
        )
    )
    _database_roots(database, custody, engine, pool, factory, lease)
    assert database.additional_cleanup_tasks == database.additional_cleanup_errors == []
    saved_drain = policy._close_originals_and_drain_cleanup
    drain_calls = []

    def require_roots(capture, owner):
        assert capture.database is database and capture.record is owner.record
        assert capture.originals is owner.originals and capture.subject is owner.subject
        assert capture.setup_complete and capture.setup_error is None
        assert (
            capture.tracker is owner.handoff.operations is capture.sessions._coordinator.operations
        )
        assert owner.handoff.status is capture.bridge
        assert capture.bridge._subject_source is capture.source
        assert capture.source._uow_factory is factory
        assert capture.sessions._active is capture.admission
        assert owner.record.admission is capture.admission
        process = capture.bridge._process_binding
        assert process._lease is lease and process._factory is factory
        assert process._database == database.path and process._epoch == database.process_epoch
        assert capture.bridge.process_epoch == database.process_epoch

    def require_inventories():
        for inventory, originals, outcomes in evidence["inventories"]:
            _same_items(inventory, originals)
            for original, outcome in zip(originals, outcomes, strict=True):
                assert sum(item is original for item in inventory) == 1
                assert original.transaction_outcome == outcome
                assert outcome.state in {"committed", "rolled_back"} and outcome.exit_complete
                assert original.terminal_release_complete
        assert factory._active_owner is None and not factory._transaction_lock.locked()
        assert not factory.terminal_cleanup_quarantined

    def require_cleanup():
        cleanup = evidence["cleanup"]
        assert cleanup.owner is evidence["cleanup_owner"]
        assert cleanup.settlement is evidence["cleanup_settlement"]
        assert cleanup.started and cleanup.setup_error is None
        assert not cleanup.fallback_started and cleanup.fallback_driver is None
        assert cleanup.causes == {"error"}
        _terminal(cleanup.owner)
        assert cleanup.owner.exception() is None
        assert cleanup.owner.result() is evidence["cleanup_result"]
        assert type(evidence["cleanup_result"]) is _Result
        assert evidence["cleanup_result"].error is evidence["cleanup_error"]
        assert type(evidence["cleanup_error"]) is AssertionError
        assert evidence["cleanup_error"].args == ("these fixtures never claim resource cleanup",)
        assert not cleanup.settlement.done() and not cleanup.settlement.cancelled()

    async def observe_drain(owner, permit, originals, cleanup):
        assert asyncio.current_task() is owner_task and drain_calls == []
        assert evidence.get("body_complete") is True
        case = evidence["case"]
        assert owner is evidence["owner"] is case.owner
        assert owner.record is evidence["record"]
        assert permit is evidence["permit"] is case.routes[0][1]
        assert case.routes[0][0] is evidence["route"]
        assert originals is evidence["adapter_originals"] is case.originals
        assert owner.originals is evidence["owner_originals"]
        assert cleanup is evidence["cleanup"] is case.cleanup is owner.record.cleanup
        assert originals[0] is evidence["original"]
        assert evidence["body_phase"] == owner.record.phase == "DECIDING"
        assert owner.record.status is evidence["slot"]
        assert evidence["slot"].cursor is evidence["body_cursor"]
        assert evidence["acknowledged"] is permit
        assert evidence["acknowledgment"] == "rolled_back"
        assert type(evidence["primary"]) is policy._PrimaryFailure
        assert evidence["primary"].args == ("closed route callback",)
        assert originals[0].transaction_outcome.state == "rolled_back"
        assert originals[0].transaction_outcome.exit_complete and case.releases == []
        (capture,) = [
            item
            for item in _CAPTURE_FIXTURE_CUSTODY
            if item.database is database
            and item.record is owner.record
            and item.originals is owner.originals
        ]
        require_roots(capture, owner)
        evidence["capture"] = capture
        native_evidence["fixture"] = capture
        inventories = (originals, owner.originals, capture.setup_originals)
        assert len({id(items) for items in inventories}) == 3
        assert all(inventories)
        assert not any(
            first is second
            for index, items in enumerate(inventories)
            for other in inventories[index + 1 :]
            for first in items
            for second in other
        )
        evidence["inventories"] = tuple(
            (items, tuple(items), tuple(original.transaction_outcome for original in items))
            for items in inventories
        )
        evidence["capture_roots"] = (
            capture.provider,
            capture.context,
            capture.subject,
            capture.source,
            capture.bridge,
            capture.sessions,
            capture.tracker,
            capture.admission,
            owner.record.binding,
            capture.bridge._process_binding,
        )
        evidence["prior_lease"] = owner.record.lease
        evidence["producer_signal"] = owner.record.producer_quiescent
        assert evidence["prior_lease"] is not None
        assert evidence["producer_signal"] is not None and not evidence["producer_signal"].done()
        require_inventories()
        assert cleanup.owner is not None and not cleanup.owner.done()
        evidence["cleanup_owner"], evidence["cleanup_settlement"] = (
            cleanup.owner,
            cleanup.settlement,
        )
        assert database.additional_cleanup_tasks == database.additional_cleanup_errors == []
        database.additional_cleanup_tasks.append(cleanup.owner)
        evidence["primary_notes"] = tuple(getattr(evidence["primary"], "__notes__", ()))
        drain_calls.append((owner, permit, originals, cleanup, asyncio.current_task()))
        result = await saved_drain(owner, permit, originals, cleanup)
        assert result is None and asyncio.current_task() is owner_task
        _terminal(cleanup.owner)
        assert cleanup.owner.exception() is None
        evidence["cleanup_result"] = cleanup.owner.result()
        assert type(evidence["cleanup_result"]) is _Result
        evidence["cleanup_error"] = evidence["cleanup_result"].error
        require_cleanup()
        require_inventories()
        assert database.additional_cleanup_errors == []
        database.additional_cleanup_errors.append(evidence["cleanup_error"])
        evidence["drain_complete"] = True

    clock = FakeClock(_NOW)
    escaped = None
    with pytest.MonkeyPatch.context() as patch:
        observed = _observe_native_tasks(patch, native_evidence)
        _PROBE_ROOTS.append((observed, drain_calls))
        patch.setattr(policy, "_close_originals_and_drain_cleanup", observe_drain)
        try:
            await policy._run_policy_closed_owner_blocks_release_despite_real_complete_rollback(
                database,
                clock,
                catalog.__wrapped__(),
                budget_evidence.__wrapped__(clock),
                patch,
                capture_evidence=evidence,
            )
        except BaseException as error:
            escaped = error
        if evidence.get("body_complete") is not True or evidence.get("drain_complete") is not True:
            raise AssertionError(
                "original policy body or genuine drain did not complete"
            ) from escaped
        _PROBE_ROOTS.append(escaped)

        def require_retained():
            _database_roots(database, custody, engine, pool, factory, lease)
            capture, owner = evidence["capture"], evidence["owner"]
            record, slot = evidence["record"], evidence["slot"]
            require_roots(capture, owner)
            _same_items(
                evidence["capture_roots"],
                (
                    capture.provider,
                    capture.context,
                    capture.subject,
                    capture.source,
                    capture.bridge,
                    capture.sessions,
                    capture.tracker,
                    capture.admission,
                    record.binding,
                    capture.bridge._process_binding,
                ),
            )
            assert any(item is capture for item in _CAPTURE_FIXTURE_CUSTODY)
            assert capture.body_released and not capture.session_finished
            assert record.closing and record.phase == "CLEANUP_FAILED"
            assert (
                record.lease is record.cleanup is record.plan is record.producer_quiescent is None
            )
            assert slot.cursor is evidence["body_cursor"] and record.status is slot
            assert slot.acknowledged is evidence["acknowledged"]
            assert slot.acknowledgment == evidence["acknowledgment"] == "rolled_back"
            assert slot.attempt is slot.route_removal is slot.finish_permit is None
            assert slot.finish_attempted and not slot.retired
            assert evidence["producer_signal"].done()
            assert evidence["producer_signal"].result() is None
            assert tuple(getattr(evidence["primary"], "__notes__", ())) == evidence["primary_notes"]
            assert evidence["case"].releases == [] and len(drain_calls) == 1
            require_inventories()
            require_cleanup()
            finish = capture.finish_task
            _terminal(finish)
            manager_error = finish.exception()
            assert type(manager_error) is SafetyBlockedError and manager_error is escaped
            assert manager_error.args == ("turn_safety_blocked:provider_operations_unproven",)
            assert type(manager_error.__cause__) is RuntimeError
            assert manager_error.__cause__.args == ("operation_coverage_unproven",)
            assert manager_error is not evidence["cleanup_error"]
            assert manager_error is not evidence["primary"]
            assert evidence["cleanup_error"] is not evidence["primary"]
            _same_items(capture.cleanup_errors, [manager_error])
            _same_items(
                database.additional_cleanup_errors, [evidence["cleanup_error"], manager_error]
            )
            _same_items(database.additional_cleanup_tasks, [evidence["cleanup_owner"], finish])
            assert len(observed["manager"]) == len(observed["barrier"]) == 1
            for task in (*observed["manager"], *observed["barrier"]):
                _terminal(task)
                assert task.exception() is manager_error
            _check_background(native_evidence, observed, reconciled=False)
            tracker, coordinator = capture.tracker, capture.sessions._coordinator
            assert coordinator.health.task_factory_failure_points == ()
            assert coordinator._state is CoordinatorState.SAFETY_BLOCKED
            assert coordinator._active == capture.admission.turn_id
            assert coordinator._operation_binding is observed["binding"] is record.binding
            assert coordinator._operation_drain is observed["drain"]
            turn = tracker._turns[capture.admission.turn_id]
            assert turn.binding is record.binding and turn.drain is observed["drain"]
            assert tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
            assert not coordinator.tracked_attempts(capture.admission.turn_id)

        require_retained()
    # Outside the native manager exception handler, invoke the genuine database
    # finalizer and prove it refuses the first retained C before any shutdown.
    finalizer_error = None
    try:
        await context.__aexit__(None, None, None)
    except BaseException as error:
        finalizer_error = error
    assert finalizer_error is evidence["cleanup_error"]
    require_retained()


if __name__ == "__main__":
    scenario, raw_root = sys.argv[1:]
    assert scenario == "closed_owner"
    selected_root = Path(raw_root)
    assert selected_root.is_absolute() and selected_root.is_dir()
    asyncio.run(_probe(selected_root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
