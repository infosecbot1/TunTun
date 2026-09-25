"""Unnoted route-factory failure with genuine failed-close custody.

Only the standard library is loaded by the parent-facing launcher. A normal child
exit contains sticky native failure; it never stands for successful cleanup.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCENARIO = "factory_failure"
_PROBE_ROOTS: list[object] = []


def run_capture_child(tmp_path, scenario):
    assert scenario == _SCENARIO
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
                f"entry factory child timed out\nstdout:\n{stdout}\nstderr:\n{stderr}"
            ) from None
        assert child.poll() == child.returncode == 0, (
            f"entry factory child failed\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    if stderr:
        print(stderr, file=sys.stderr, end="")


async def _probe(root):
    import pytest
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
    from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
    from tuntun_core.services.search.operation_handoff import _Result
    from tuntun_core.services.search.status_writes import _SourceIds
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
    from tests.fixtures.search_status_owned import _cursor
    from tests.integration.search.test_search_owned_route_entry_faults import (
        _EntryFault,
    )
    from tests.integration.search.test_search_owned_route_entry_faults import (
        _run_owned_route_factory_failure_abandons_only_unnoted_attempt as run_body,
    )
    from tests.integration.search.test_search_status_budget_writes import (
        _DATABASE_CUSTODY,
        _NOW,
        _database_at,
    )

    context = _database_at(root)
    database = await context.__aenter__()
    (custody,) = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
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

    def require_factory_failure():
        entry, details, body, harness, fixture = (
            evidence["entry"],
            evidence["cleanup"],
            evidence["body"],
            evidence["harness"],
            evidence["route_fixture"],
        )
        case, owner, record, slot = entry["case"], entry["owner"], entry["record"], entry["slot"]
        assert case is details["case"] is body["case"] is harness["case"]
        assert case.owner is fixture["owner"] is owner
        assert owner.record is record and record.status is case.slot is slot
        assert entry["body_task"] is harness["task"] is body_task
        assert fixture["route"] is entry["route"] is case.route
        assert fixture["adapter"] is entry["adapter"]
        assert fixture["signals"] is entry["signals"] is case.signals
        assert case.signals == case.network_calls == []
        assert fixture["owner_originals"] is owner.originals
        _same_items(owner.originals, entry["owner_items"])
        _same_items(fixture["adapter_originals"], entry["adapter_items"])
        assert owner.handoff._uow_factory is case.original_factory
        assert owner.handoff.routes is case.lifecycle
        assert case.producer_handoff_started and case.route_finished.is_set()
        assert not case.probe_unknown and case.pending_probes == []

        cleanup, task, settlement, primary = (
            details["cleanup"],
            details["cleanup_owner"],
            details["cleanup_settlement"],
            details["primary"],
        )
        assert case.cleanup is harness["cleanup"] is cleanup
        assert cleanup.owner is task and cleanup.settlement is settlement
        _terminal(task)
        assert task is not body_task and task.exception() is None
        assert settlement.done() and not settlement.cancelled()
        result = task.result()
        assert type(result) is _Result
        assert result is settlement.result() is body["owner_result"] is body["settlement_result"]
        assert result.error is primary is body["primary"] is case.factory_fault
        assert type(primary) is _EntryFault and primary.args == ("private factory failure",)
        _same_items(case.route_errors, [primary])
        _same_items(case.route_tasks, [task])
        _same_items(case.factory_tasks, [task])
        cancellation = case.body_primary
        assert details["body_primary"] is cancellation and cancellation is not primary
        assert type(cancellation) is asyncio.CancelledError
        assert cancellation.args == ("original body cancellation",)
        assert tuple(getattr(cancellation, "__notes__", ())) == body["primary_notes"]
        assert body["primary_notes"] == ("additional search cleanup failure: _EntryFault",)

        assert case.originals is harness["originals"] and case.originals == []
        (attempt,) = case.preparations
        assert body["attempt"] is attempt and attempt.owner is task
        assert attempt.cursor is entry["cursor"] is body["cursor"] is slot.cursor
        assert attempt.start is slot.start
        assert attempt.original is attempt.candidate is attempt.capture is attempt.ownership is None
        assert attempt.source_fence is attempt.expected_sources is attempt.transaction_id is None
        assert not attempt.entry_settled and not attempt.bound and not attempt.capture_started
        assert not attempt.capture_stored and not attempt.sealed and not attempt.claimed
        assert attempt.settlement is not settlement
        assert attempt.settlement.done() and not attempt.settlement.cancelled()
        assert attempt.settlement.result() is None
        token, acknowledgment = slot.route_removal_ack
        assert token is attempt.token and acknowledgment == "no_transaction"
        assert slot.acknowledged is entry["acknowledged"]
        assert slot.acknowledgment == entry["acknowledgment"]
        assert _cursor(owner) == case.cursor
        assert case.cursor[1:] == (
            3,
            "reserved",
            False,
            False,
            _SourceIds(
                reservation_id=case.route.budget_reservation_id,
                route_authorization_id=case.route.route_authorization_id,
            ),
        )
        assert body["before"] is not None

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
        assert entry["lease"] is not None
        producer = entry["producer"]
        assert producer.done() and not producer.cancelled() and producer.result() is None
        assert evidence["body_complete"] is evidence["harness_complete"] is True

    def require_held_roots():
        capture, fixture = evidence["capture"], evidence["route_fixture"]
        owner = fixture["owner"]
        _database_roots(database, custody, engine, pool, factory, lease)
        assert factory._registration_closed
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
        assert process is not owner.record.binding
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
        inventories = evidence["inventories"]
        assert inventories[0][0] is capture.originals is fixture["owner_originals"]
        assert inventories[1][0] is fixture["adapter_originals"]
        assert inventories[2][0] is capture.setup_originals
        for inventory, originals, outcomes in inventories:
            _same_items(inventory, originals)
            for original, outcome in zip(originals, outcomes, strict=True):
                assert type(original) is AsyncUnitOfWork
                assert sum(item is original for items, _, _ in inventories for item in items) == 1
                assert original.transaction_outcome == outcome
                assert outcome.state in {"committed", "rolled_back"} and outcome.exit_complete
                assert original.terminal_release_complete
                assert original._task_owner is original._sync is None
                assert not original._owns_lock and not original._owner_claimed
        assert factory._active_owner is None and not factory._transaction_lock.locked()
        assert not factory.terminal_cleanup_quarantined

    async def observe_close(capture, *, record, primary=None):
        entry = evidence.get("entry")
        if entry is None or capture.database is not database or record is not entry["record"]:
            return await saved_close(capture, record=record, primary=primary)
        closes.append((capture, record, primary, asyncio.current_task()))
        if (
            primary is not None
            or evidence.get("body_complete") is not True
            or evidence.get("harness_complete") is not True
        ):
            return await saved_close(capture, record=record, primary=primary)
        assert len(closes) == 1 and asyncio.current_task() is body_task
        fixture = evidence["route_fixture"]
        (selected,) = [
            item
            for item in capture_support._CAPTURE_FIXTURE_CUSTODY
            if item.database is database
            and item.record is record
            and item.originals is fixture["owner_originals"]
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
        # These pre-existing native inventories are not the failed factory's [].
        inventories = (capture.originals, fixture["adapter_originals"], capture.setup_originals)
        assert all(inventories)
        assert len({id(items) for items in inventories}) == 3
        evidence["inventories"] = tuple(
            (items, tuple(items), tuple(item.transaction_outcome for item in items))
            for items in inventories
        )
        require_factory_failure()
        require_held_roots()
        assert not capture.body_released and not capture.session_finished
        assert capture.finish_task is None and capture.cleanup_errors == []
        assert database.additional_cleanup_tasks == database.additional_cleanup_errors == []
        # Ordered custody only after body + local harness + real-route unwind.
        database.additional_cleanup_tasks.append(evidence["cleanup"]["cleanup_owner"])
        database.additional_cleanup_errors.append(evidence["cleanup"]["primary"])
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
                capture_evidence=evidence,
            )
        except BaseException as error:
            escaped = error
        if (
            evidence.get("body_complete") is not True
            or evidence.get("harness_complete") is not True
            or evidence.get("close_observed") is not True
        ):
            raise AssertionError(
                "factory body, harness or selected native close incomplete"
            ) from escaped
        _PROBE_ROOTS.append(escaped)

        def require_failed_close():
            require_factory_failure()
            require_held_roots()
            capture = evidence["capture"]
            task, primary = evidence["cleanup"]["cleanup_owner"], evidence["cleanup"]["primary"]
            assert len(closes) == 1
            _same_items(closes[0], (capture, capture.record, None, body_task))
            assert capture.body_released and not capture.session_finished
            _terminal(capture.finish_task)
            manager_error = capture.finish_task.exception()
            assert type(manager_error) is SafetyBlockedError and manager_error is escaped
            assert manager_error.args == ("turn_safety_blocked:provider_operations_unproven",)
            assert type(manager_error.__cause__) is RuntimeError
            assert manager_error.__cause__.args == ("operation_coverage_unproven",)
            assert manager_error is not primary
            assert manager_error is not evidence["cleanup"]["body_primary"]
            _same_items(capture.cleanup_errors, [manager_error])
            _same_items(database.additional_cleanup_errors, [primary, manager_error])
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
    # The actual finalizer runs after the manager-error catch, not inside it.
    refused = None
    try:
        await context.__aexit__(None, None, None)
    except BaseException as error:
        refused = error
    assert refused is evidence["cleanup"]["primary"]
    require_failed_close()


if __name__ == "__main__":
    scenario, raw_root = sys.argv[1:]
    assert scenario == _SCENARIO
    selected_root = Path(raw_root)
    assert selected_root.is_absolute() and selected_root.is_dir()
    asyncio.run(_probe(selected_root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
