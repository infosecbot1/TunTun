"""Orphan-receipt rejection retained through its actual failed session close."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import UUID

_ROOT = Path(__file__).resolve().parents[2]
_SCENARIOS = {
    "orphan_never_started": "never_started",
    "orphan_rolled_back_start": "rolled_back_start",
}
_PROBE_ROOTS: list[object] = []


def run_capture_child(tmp_path, scenario):
    assert scenario in _SCENARIOS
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
                f"orphan route child timed out\nstdout:\n{stdout}\nstderr:\n{stderr}"
            ) from None
        assert child.poll() == child.returncode == 0, (
            f"orphan route child failed\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    if stderr:
        print(stderr, file=sys.stderr, end="")


async def _probe(scenario, root):
    import pytest
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
    from tuntun_core.adapters.sqlcipher.search_status_repository import (
        SearchStatusSourceUnavailable,
    )
    from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
    from tuntun_core.services.search.operation_handoff import _Result
    from tuntun_core.services.search.status_writes import SearchStatusStartPermit
    from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, SafetyBlockedError
    from tuntun_testing.fake_clock import FakeClock

    from tests.fixtures import search_subject_capture as capture_support
    from tests.fixtures.budget import budget_evidence, catalog
    from tests.fixtures.search_answer_direct_capture_probe import (
        _check_background,
        _observe_native_tasks,
        _same_items,
        _terminal,
    )
    from tests.fixtures.search_capture_fault_probe import _database_roots
    from tests.integration.search.test_search_owned_route_empty_released import (
        _run_owned_no_cursor_orphan_receipt_rejects_empty_capture as run_body,
    )
    from tests.integration.search.test_search_status_budget_writes import (
        _DATABASE_CUSTODY,
        _NOW,
        _database_at,
    )

    assert scenario in _SCENARIOS
    stage = _SCENARIOS[scenario]
    context = _database_at(root)
    database = await context.__aenter__()
    (custody,) = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool, factory, lease = (
        database.engine,
        database.engine.pool,
        database.factory,
        database.process_lease,
    )
    evidence, native_evidence, closes = {}, {}, []
    body_task = asyncio.current_task()
    assert body_task is not None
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
            closes,
            body_task,
        )
    )
    saved_close = capture_support.close_search_subject_capture

    def require_rejection():
        admitted, setup, details, body = (
            evidence["admitted"],
            evidence["setup"],
            evidence["cleanup"],
            evidence["body"],
        )
        owner, record, slot = admitted["owner"], admitted["record"], admitted["slot"]
        assert owner.record is record and record.status is slot
        assert admitted["body_task"] is body_task
        for checkpoint in (setup, body):
            assert checkpoint["owner"] is owner and checkpoint["record"] is record
            assert checkpoint["slot"] is slot and checkpoint["stage"] == stage
        assert body["before"] is setup["before"]
        assert (
            body["receipt_key"]
            == setup["receipt_key"]
            == f"search.receipt.{record.admission.turn_id}"
        )
        assert body["cursor"] is setup["cursor"] is slot.cursor is None
        assert body["acknowledged"] is setup["acknowledged"] is slot.acknowledged
        assert body["acknowledgment"] == setup["acknowledgment"] == slot.acknowledgment
        assert owner.handoff.routes is setup["lifecycle"]
        assert owner.handoff.citations is setup["citations"]
        assert setup["lease"] is not None
        for name in ("native_factory", "owned_close", "real_capture", "real_ack"):
            assert callable(setup[name])

        cleanup, task, settlement, primary = (
            details["cleanup"],
            details["cleanup_owner"],
            details["cleanup_settlement"],
            details["primary"],
        )
        assert cleanup.owner is task and cleanup.settlement is settlement
        _terminal(task)
        assert task is not body_task and task.exception() is None
        assert settlement.done() and not settlement.cancelled()
        result, rejection = task.result(), body["rejection"]
        assert result is settlement.result() is body["result"] is body["owner_result"]
        assert result is body["settlement_result"] and type(result) is _Result
        assert result.error is rejection and type(rejection) is SearchStatusSourceUnavailable
        assert rejection.reason == "coverage_mismatch" and rejection.args == ("coverage_mismatch",)
        _same_items(setup["capture_errors"], [rejection])
        _same_items(setup["route_errors"], [rejection])
        assert setup["capture_returns"] == setup["route_returns"] == setup["network_calls"] == []
        assert type(primary) is asyncio.CancelledError and primary is not rejection
        assert primary.args == ("orphan receipt producer cancellation",)
        assert tuple(getattr(primary, "__notes__", ())) == body["primary_notes"]
        assert body["primary_notes"] == (
            "additional search cleanup failure: SearchStatusSourceUnavailable",
        )
        assert cleanup.started and cleanup.setup_error is None
        assert not cleanup.fallback_started and cleanup.fallback_driver is None
        assert cleanup.scopes == {False: "cancel"} and cleanup.applied_scopes == set()
        assert cleanup.causes == slot.causes == {"cancel"}
        assert cleanup.cause_generation == slot.cause_generation == 1
        assert cleanup.acknowledged_cause_generation == slot.acknowledged_cause_generation == 0
        assert record.phase == body["phase"] == "CLEANUP_FAILED" and record.closing
        assert record.lease is record.cleanup is record.plan is record.producer_quiescent is None
        assert slot.body_task is slot.attempt is slot.route_removal is slot.finish_permit is None
        assert slot.finish_attempted and not slot.retired
        producer = setup["producer"]
        assert producer.done() and not producer.cancelled() and producer.result() is None

        initial, start, initial_settlement = (
            admitted["initial_attempt"],
            admitted["initial_start"],
            admitted["initial_settlement"],
        )
        assert type(start) is SearchStatusStartPermit and slot.start is start
        assert start._subject is owner.subject and initial.permit is start
        assert initial.settlement is initial_settlement
        assert initial.original is initial.candidate is None
        if stage == "never_started":
            assert initial.revoked and not initial.claimed and initial.transaction_id is None
            assert not initial_settlement.done() and not initial_settlement.cancelled()
            assert slot.acknowledged is None and slot.acknowledgment == "unclaimed"
        else:
            assert stage == "rolled_back_start"
            assert initial_settlement.done() and not initial_settlement.cancelled()
            assert initial_settlement.result() is None
            assert type(initial.transaction_id) is UUID and initial.transaction_id.int != 0
            assert initial.claimed
            assert slot.acknowledged is start and slot.acknowledgment == "rolled_back"

        original, outcome, attempt = body["original"], body["outcome"], body["attempt"]
        _same_items(setup["originals"], [original])
        _same_items(setup["attempts"], [attempt])
        _same_items(owner.originals, [original])
        assert owner.originals is admitted["owner_originals"]
        _same_items(setup["factory_tasks"], [task])
        _same_items(setup["route_tasks"], [task])
        assert type(original) is AsyncUnitOfWork and original.transaction_outcome == outcome
        assert type(outcome.transaction_id) is UUID and outcome.transaction_id.int != 0
        assert outcome.transaction_id == attempt.transaction_id
        assert outcome.state == "rolled_back" and outcome.exit_complete
        assert original.terminal_release_complete
        assert original._task_owner is original._sync is None
        assert not original._owns_lock and not original._owner_claimed
        assert attempt.owner is task and attempt.cursor is None
        assert attempt.entry_settled and attempt.bound and attempt.capture_started
        assert not attempt.capture_stored and not attempt.sealed and not attempt.claimed
        assert setup["capture_states"] == [(True, False, False, False, None)]
        assert setup["acknowledgments"] == ["rolled_back"]
        assert attempt.original is attempt.capture is attempt.candidate is attempt.ownership is None
        assert attempt.source_fence is attempt.expected_sources is None
        route_settlement = attempt.settlement
        assert route_settlement.done() and not route_settlement.cancelled()
        assert route_settlement.result() is None
        assert route_settlement is not settlement and route_settlement is not initial_settlement
        assert settlement is not initial_settlement
        token, acknowledgment = slot.route_removal_ack
        assert token is attempt.token and acknowledgment == "rolled_back"
        assert evidence["body_complete"] is True

    def require_roots():
        capture, owner = evidence["capture"], evidence["admitted"]["owner"]
        _database_roots(database, custody, engine, pool, factory, lease)
        assert factory._registration_closed is True
        assert capture.database is database and capture.record is owner.record
        assert capture.setup_complete and capture.setup_error is None
        assert capture.subject is owner.subject and capture.originals is owner.originals
        assert owner.handoff.status is capture.bridge
        assert (
            owner.handoff.operations is capture.tracker is capture.sessions._coordinator.operations
        )
        assert capture.sessions.active is capture.admission is owner.record.admission
        assert capture.bridge._subject_source is capture.source
        assert (
            capture.source._uow_factory is factory and capture.source._sessions is capture.sessions
        )
        assert capture.source._context_producer is capture.provider
        assert capture.provider._sessions is capture.sessions
        assert capture.provider._search_subjects is capture.source
        process = capture.bridge._process_binding
        assert process._lease is lease and process._factory is factory
        assert process._database == database.path and process._epoch == database.process_epoch
        assert capture.bridge.process_epoch == database.process_epoch
        _same_items(
            evidence["graph"],
            (
                capture.provider,
                capture.context,
                capture.subject,
                capture.source,
                capture.bridge,
                capture.sessions,
                capture.tracker,
                capture.admission,
                owner.record.binding,
                process,
            ),
        )
        assert any(item is capture for item in capture_support._CAPTURE_FIXTURE_CUSTODY)
        assert capture.setup_originals is evidence["inventories"][1][0]
        for inventory, originals, outcomes in evidence["inventories"]:
            _same_items(inventory, originals)
            for original, outcome in zip(originals, outcomes, strict=True):
                assert sum(item is original for item in inventory) == 1
                assert original.transaction_outcome == outcome
                assert outcome.state in {"committed", "rolled_back"} and outcome.exit_complete
                assert original.terminal_release_complete
        assert factory._active_owner is None and not factory._transaction_lock.locked()
        assert not factory.terminal_cleanup_quarantined

    async def observe_close(capture, *, record, primary=None):
        admitted = evidence.get("admitted")
        if admitted is None or capture.database is not database or record is not admitted["record"]:
            return await saved_close(capture, record=record, primary=primary)
        closes.append((capture, record, primary, asyncio.current_task()))
        if primary is not None or evidence.get("body_complete") is not True:
            return await saved_close(capture, record=record, primary=primary)
        assert len(closes) == 1 and asyncio.current_task() is body_task
        (selected,) = [
            item
            for item in capture_support._CAPTURE_FIXTURE_CUSTODY
            if item.database is database
            and item.record is record
            and item.originals is admitted["owner_originals"]
        ]
        assert selected is capture
        evidence["capture"] = native_evidence["fixture"] = capture
        evidence["graph"] = (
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
        )
        inventories = (capture.originals, capture.setup_originals)
        assert inventories[0] is not inventories[1] and all(inventories)
        assert not any(left is right for left in inventories[0] for right in inventories[1])
        evidence["inventories"] = tuple(
            (items, tuple(items), tuple(item.transaction_outcome for item in items))
            for items in inventories
        )
        require_rejection()
        require_roots()
        assert not capture.body_released and not capture.session_finished
        assert capture.finish_task is None and capture.cleanup_errors == []
        assert database.additional_cleanup_tasks == database.additional_cleanup_errors == []
        database.additional_cleanup_tasks.append(evidence["cleanup"]["cleanup_owner"])
        database.additional_cleanup_errors.append(evidence["body"]["rejection"])
        evidence["close_observed"] = True
        return await saved_close(capture, record=record, primary=primary)

    clock, escaped = FakeClock(_NOW), None
    _database_roots(database, custody, engine, pool, factory, lease)
    with pytest.MonkeyPatch.context() as patch:
        observed = _observe_native_tasks(patch, native_evidence)
        _PROBE_ROOTS.append(observed)
        patch.setattr(capture_support, "close_search_subject_capture", observe_close)
        try:
            await run_body(
                database,
                clock,
                catalog.__wrapped__(),
                budget_evidence.__wrapped__(clock),
                patch,
                stage,
                capture_evidence=evidence,
            )
        except BaseException as error:
            escaped = error
        if evidence.get("body_complete") is not True or evidence.get("close_observed") is not True:
            raise AssertionError(
                "original orphan body or selected native close did not complete"
            ) from escaped
        _PROBE_ROOTS.append(escaped)

        def require_failed_close():
            require_rejection()
            require_roots()
            capture = evidence["capture"]
            task, primary, rejection = (
                evidence["cleanup"]["cleanup_owner"],
                evidence["cleanup"]["primary"],
                evidence["body"]["rejection"],
            )
            assert len(closes) == 1
            _same_items(closes[0], (capture, capture.record, None, body_task))
            assert capture.body_released and not capture.session_finished
            _terminal(capture.finish_task)
            manager_error = capture.finish_task.exception()
            assert type(manager_error) is SafetyBlockedError and manager_error is escaped
            assert manager_error.args == ("turn_safety_blocked:provider_operations_unproven",)
            assert type(manager_error.__cause__) is RuntimeError
            assert manager_error.__cause__.args == ("operation_coverage_unproven",)
            assert manager_error is not primary and manager_error is not rejection
            _same_items(capture.cleanup_errors, [manager_error])
            _same_items(database.additional_cleanup_errors, [rejection, manager_error])
            _same_items(database.additional_cleanup_tasks, [task, capture.finish_task])
            assert len(observed["manager"]) == len(observed["barrier"]) == 1
            for native_task in (*observed["manager"], *observed["barrier"]):
                _terminal(native_task)
                assert native_task.exception() is manager_error
            _check_background(native_evidence, observed, reconciled=False)
            coordinator, tracker = capture.sessions._coordinator, capture.tracker
            assert coordinator.health.task_factory_failure_points == ()
            assert coordinator._state is CoordinatorState.SAFETY_BLOCKED
            assert coordinator._active == capture.admission.turn_id
            assert coordinator._operation_binding is observed["binding"] is capture.record.binding
            assert coordinator._operation_drain is observed["drain"]
            turn = tracker._turns[capture.admission.turn_id]
            assert turn.binding is capture.record.binding and turn.drain is observed["drain"]
            assert tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
            assert not coordinator.tracked_attempts(capture.admission.turn_id)

        require_failed_close()
    refused = None
    try:
        await context.__aexit__(None, None, None)
    except BaseException as error:
        refused = error
    assert refused is evidence["body"]["rejection"]
    require_failed_close()


if __name__ == "__main__":
    scenario, raw_root = sys.argv[1:]
    assert scenario in _SCENARIOS
    selected_root = Path(raw_root)
    assert selected_root.is_absolute() and selected_root.is_dir()
    asyncio.run(_probe(scenario, selected_root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
