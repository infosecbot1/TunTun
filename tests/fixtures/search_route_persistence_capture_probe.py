"""Exact native lifecycle cleanup and manager refusal in a normally exiting child."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import UUID

_ROOT = Path(__file__).resolve().parents[2]
_PROBE_ROOTS: list[object] = []
_SCENARIOS = (
    "unsent_unconsumed",
    "unsent_consumed",
    "in_flight",
    "already_released_unconsumed",
    "already_released_consumed",
)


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
                f"route persistence child timed out\nstdout:\n{stdout}\nstderr:\n{stderr}"
            ) from None
        assert child.poll() == child.returncode == 0, (
            f"route persistence child failed\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    if stderr:
        print(stderr, file=sys.stderr, end="")


async def _probe(scenario, root):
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
    from tests.integration.search import test_search_route_persistence as persistence
    from tests.integration.search.test_search_route_persistence import (
        _run_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release as run_in_flight,
    )
    from tests.integration.search.test_search_route_persistence import (
        _run_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity as run_unsent,
    )
    from tests.integration.search.test_search_status_budget_writes import (
        _DATABASE_CUSTODY,
        _NOW,
        _database_at,
    )

    assert scenario in _SCENARIOS
    consumed = scenario in {"unsent_consumed", "already_released_consumed"}
    already_released = scenario in {"already_released_unconsumed", "already_released_consumed"}
    if already_released:
        from tests.integration.search import test_search_owned_route_empty_released as caller_module
        from tests.integration.search.test_search_owned_route_empty_released import (
            _run_owned_already_released_unsent_route_removes_only_owned_sources as run_released,
        )

        assert (
            caller_module._close_through_actual_cleanup is persistence._close_through_actual_cleanup
        )
    else:
        caller_module = persistence
    context = _database_at(root)
    database = await context.__aenter__()
    (custody,) = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool, factory, lease = (
        database.engine,
        database.engine.pool,
        database.factory,
        database.process_lease,
    )
    evidence, native_evidence, helper_calls = {}, {}, []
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
            helper_calls,
            owner_task,
        )
    )
    _database_roots(database, custody, engine, pool, factory, lease)
    assert database.additional_cleanup_tasks == database.additional_cleanup_errors == []
    saved_helper = caller_module._close_through_actual_cleanup

    def require_graph():
        capture = evidence["capture"]
        fixture = evidence["route_fixture"]
        owner, record = fixture["owner"], fixture["owner"].record
        _database_roots(database, custody, engine, pool, factory, lease)
        assert factory._registration_closed is evidence["registration_closed"] is True
        assert capture.database is database and capture.record is record
        assert capture.originals is owner.originals is fixture["owner_originals"]
        assert capture.subject is owner.subject and capture.setup_complete
        assert capture.setup_error is None
        assert owner.handoff.status is capture.bridge
        assert (
            owner.handoff.operations is capture.tracker is capture.sessions._coordinator.operations
        )
        assert capture.bridge._subject_source is capture.source
        assert capture.source._uow_factory is factory
        assert capture.source._sessions is capture.sessions
        assert capture.source._context_producer is capture.provider
        assert capture.provider._sessions is capture.sessions
        assert capture.provider._search_subjects is capture.source
        assert capture.sessions.active is capture.admission is record.admission
        process = capture.bridge._process_binding
        assert process._lease is lease and process._factory is factory
        assert process._database == database.path and process._epoch == database.process_epoch
        assert capture.bridge.process_epoch == database.process_epoch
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
                process,
            ),
        )
        assert any(item is capture for item in _CAPTURE_FIXTURE_CUSTODY)

    def require_inventories():
        assert evidence["capture"].setup_originals is evidence["inventories"][2][0]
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
        details = evidence["cleanup_evidence"]
        cleanup = details["cleanup"]
        owner, settlement = details["cleanup_owner"], details["cleanup_settlement"]
        assert cleanup.owner is owner and cleanup.settlement is settlement
        assert cleanup.started and cleanup.setup_error is None
        assert not cleanup.fallback_started and cleanup.fallback_driver is None
        assert cleanup.causes == {"cancel"}
        _terminal(owner)
        assert owner.exception() is None
        assert settlement.done() and not settlement.cancelled()
        assert owner.result() is settlement.result() is details["result"]
        assert type(details["result"]) is _Result
        assert details["result"].error is details["error"]
        assert type(details["error"]) is PermissionError
        assert details["error"].args == ("search_status_pending_recovery",)
        assert type(details["primary"]) is asyncio.CancelledError
        assert details["primary"].args == ("original search body cancellation",)
        assert details["primary"] is not details["error"]
        assert tuple(getattr(details["primary"], "__notes__", ())) == details["primary_notes"]
        assert details["primary_notes"] == ("additional search cleanup failure: PermissionError",)
        originals = details["lifecycle_originals"]
        _same_items(originals, evidence["lifecycle_originals"])
        assert len(originals) == 1
        original = originals[0]
        assert sum(item is original for item in evidence["route_fixture"]["owner_originals"]) == 1
        _same_items(details["allocation_tasks"], [owner])
        assert original.transaction_outcome == details["outcome"]
        assert details["outcome"].state == "committed" and details["outcome"].exit_complete
        assert original.terminal_release_complete
        assert original._task_owner is None and original._sync is None
        assert not original._owns_lock and not original._owner_claimed
        _same_items(details["returns"], evidence["returns"])
        assert len(details["returns"]) == 1
        assert details["network_calls"] == []
        assert details["helper_complete"] is True
        assert details["native_factory"] is evidence["native_factory"]
        assert evidence["route_fixture"]["owner"].handoff.routes is details["lifecycle"]
        assert evidence["route_fixture"]["owner"].handoff.citations is details["citations"]

    def require_record():
        record = evidence["route_fixture"]["owner"].record
        slot, details = record.status, evidence["cleanup_evidence"]
        cleanup = details["cleanup"]
        assert record.closing and record.phase == "CLOSED"
        assert record.lease is record.cleanup is record.plan is record.producer_quiescent is None
        assert slot is evidence["slot"] and slot.cursor is evidence["helper_cursor"]
        assert slot.cursor.cleanup_complete is False
        assert slot.cause_generation == cleanup.cause_generation == 1
        assert slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
        assert slot.finish_attempted and not slot.retired
        assert slot.finish_permit is slot.route_removal is slot.attempt is None
        assert slot.acknowledged is evidence["acknowledged"]
        assert slot.acknowledgment == evidence["acknowledgment"]
        assert evidence["producer"].done() and not evidence["producer"].cancelled()
        assert evidence["producer"].result() is None

    async def observe_helper(
        actual_database,
        owner,
        route,
        route_clock,
        monkeypatch,
        *,
        removed_sources=None,
        wrong_owner=False,
        capture_evidence=None,
    ):
        assert asyncio.current_task() is owner_task and helper_calls == []
        assert actual_database is database and capture_evidence is evidence
        fixture = evidence["route_fixture"]
        assert owner is fixture["owner"] and route is fixture["route"]
        (capture,) = [
            item
            for item in _CAPTURE_FIXTURE_CUSTODY
            if item.database is database
            and item.record is owner.record
            and item.originals is owner.originals
        ]
        evidence["capture"] = capture
        native_evidence["fixture"] = capture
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
        evidence["prior_lease"], evidence["producer"] = (
            owner.record.lease,
            owner.record.producer_quiescent,
        )
        assert evidence["prior_lease"] is not None and evidence["producer"] is not None
        assert not evidence["producer"].done()
        evidence["registration_closed"] = factory._registration_closed
        evidence["native_factory"] = owner.handoff._uow_factory
        require_graph()
        assert capture.cleanup_errors == database.additional_cleanup_errors == []
        assert database.additional_cleanup_tasks == []
        helper_calls.append(
            (
                actual_database,
                owner,
                route,
                route_clock,
                monkeypatch,
                removed_sources,
                wrong_owner,
                capture_evidence,
                asyncio.current_task(),
            )
        )
        result = await saved_helper(
            actual_database,
            owner,
            route,
            route_clock,
            monkeypatch,
            removed_sources=removed_sources,
            wrong_owner=wrong_owner,
            capture_evidence=capture_evidence,
        )
        assert result is None and asyncio.current_task() is owner_task
        details = evidence["cleanup_evidence"]
        assert details["helper_complete"] is True
        assert (
            details["removed_sources"] is removed_sources and details["wrong_owner"] is wrong_owner
        )
        evidence["lifecycle_originals"] = tuple(details["lifecycle_originals"])
        evidence["returns"] = tuple(details["returns"])
        # The helper's lifecycle inventory witnesses a subset of owner originals;
        # only these three factory inventories are separate custody lists.
        inventories = (
            fixture["adapter_originals"],
            fixture["owner_originals"],
            capture.setup_originals,
        )
        assert len({id(items) for items in inventories}) == 3 and all(inventories)
        assert not any(
            first is second
            for index, items in enumerate(inventories)
            for other in inventories[index + 1 :]
            for first in items
            for second in other
        )
        evidence["inventories"] = tuple(
            (items, tuple(items), tuple(item.transaction_outcome for item in items))
            for items in inventories
        )
        evidence["slot"], evidence["helper_cursor"] = (
            owner.record.status,
            owner.record.status.cursor,
        )
        evidence["acknowledged"], evidence["acknowledgment"] = (
            owner.record.status.acknowledged,
            owner.record.status.acknowledgment,
        )
        require_cleanup()
        require_record()
        require_inventories()
        assert capture.cleanup_errors == database.additional_cleanup_errors == []
        assert database.additional_cleanup_tasks == []
        database.additional_cleanup_tasks.append(details["cleanup_owner"])
        database.additional_cleanup_errors.append(details["error"])
        evidence["helper_observed"] = True

    clock = FakeClock(_NOW)
    escaped = None
    with pytest.MonkeyPatch.context() as patch:
        observed = _observe_native_tasks(patch, native_evidence)
        _PROBE_ROOTS.append(observed)
        patch.setattr(caller_module, "_close_through_actual_cleanup", observe_helper)
        try:
            if already_released:
                await run_released(
                    database,
                    clock,
                    catalog.__wrapped__(),
                    budget_evidence.__wrapped__(clock),
                    patch,
                    consumed,
                    capture_evidence=evidence,
                )
            elif scenario == "in_flight":
                await run_in_flight(
                    database,
                    clock,
                    catalog.__wrapped__(),
                    budget_evidence.__wrapped__(clock),
                    patch,
                    capture_evidence=evidence,
                )
            else:
                await run_unsent(
                    database,
                    clock,
                    catalog.__wrapped__(),
                    budget_evidence.__wrapped__(clock),
                    consumed,
                    patch,
                    capture_evidence=evidence,
                )
        except BaseException as error:
            escaped = error
        if evidence.get("body_complete") is not True or evidence.get("helper_observed") is not True:
            raise AssertionError(
                "original lifecycle body or native cleanup helper did not complete"
            ) from escaped
        _PROBE_ROOTS.append(escaped)

        def require_retained():
            require_graph()
            require_cleanup()
            require_inventories()
            require_record()
            capture, details, body = (
                evidence["capture"],
                evidence["cleanup_evidence"],
                evidence["body"],
            )
            owner, slot = body["owner"], body["slot"]
            assert owner is evidence["route_fixture"]["owner"]
            assert body["record"] is owner.record and slot is evidence["slot"]
            assert body["route"] is evidence["route_fixture"]["route"]
            assert body["signals"] is evidence["route_fixture"]["signals"]
            assert body["signals"] == ["search_route_revocation"]
            assert body["body_cursor"] is slot.cursor and body["body_phase"] == "CLOSED"
            if already_released:
                assert body["consumed"] is consumed and details["wrong_owner"] is False
                assert body["removed_sources"] is details["removed_sources"]
                assert body["call_id"] is body["removed_sources"].provider_call_id
                if consumed:
                    assert type(body["call_id"]) is UUID and body["call_id"].int != 0
                else:
                    assert body["call_id"] is None
                assert body["removed_sources"].reservation_id == body["route"].budget_reservation_id
                for table in ("budget_reservations", "provider_calls", "cost_ledger"):
                    assert body["before"][table] == body["after"][table]
                assert len(body["events"]) == 1
                assert body["events"][0].revoked_route_authorization_ids == (
                    body["route"].route_authorization_id,
                )
                assert body["selected"] == ("closing", 4, 0, None)
                assert slot.cursor.revision == 4 and slot.cursor.phase == "closing"
            elif scenario == "in_flight":
                assert details["wrong_owner"] is False and details["removed_sources"] is None
                assert body["before"] == body["after"]
                assert slot.cursor.revision == 3 and slot.cursor.phase == "reserved"
            else:
                assert body["consumed"] is consumed and details["wrong_owner"] is (not consumed)
                assert body["removed_sources"] is details["removed_sources"]
                assert slot.cursor.revision == 4 and slot.cursor.phase == "closing"
            assert capture.body_released and not capture.session_finished
            finish = capture.finish_task
            _terminal(finish)
            manager_error = finish.exception()
            assert type(manager_error) is SafetyBlockedError and manager_error is escaped
            assert manager_error.args == ("turn_safety_blocked:provider_operations_unproven",)
            assert type(manager_error.__cause__) is RuntimeError
            assert manager_error.__cause__.args == ("operation_coverage_unproven",)
            assert manager_error is not details["error"] and manager_error is not details["primary"]
            _same_items(capture.cleanup_errors, [manager_error])
            _same_items(database.additional_cleanup_errors, [details["error"], manager_error])
            _same_items(database.additional_cleanup_tasks, [details["cleanup_owner"], finish])
            assert len(observed["manager"]) == len(observed["barrier"]) == 1
            for task in (*observed["manager"], *observed["barrier"]):
                _terminal(task)
                assert task.exception() is manager_error
            _check_background(native_evidence, observed, reconciled=False)
            coordinator, tracker = capture.sessions._coordinator, capture.tracker
            assert coordinator.health.task_factory_failure_points == ()
            assert coordinator._state is CoordinatorState.SAFETY_BLOCKED
            assert coordinator._active == capture.admission.turn_id
            assert coordinator._operation_binding is observed["binding"] is owner.record.binding
            assert coordinator._operation_drain is observed["drain"]
            turn = tracker._turns[capture.admission.turn_id]
            assert turn.binding is owner.record.binding and turn.drain is observed["drain"]
            assert tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
            assert not coordinator.tracked_attempts(capture.admission.turn_id)
            assert len(helper_calls) == 1

        require_retained()
    # The actual database finalizer refuses the first retained native C. It does
    # not run inside the handler that observed manager M, and is not retried.
    finalizer_error = None
    try:
        await context.__aexit__(None, None, None)
    except BaseException as error:
        finalizer_error = error
    assert finalizer_error is evidence["cleanup_evidence"]["error"]
    require_retained()


if __name__ == "__main__":
    scenario, raw_root = sys.argv[1:]
    assert scenario in _SCENARIOS
    selected_root = Path(raw_root)
    assert selected_root.is_absolute() and selected_root.is_dir()
    asyncio.run(_probe(scenario, selected_root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
