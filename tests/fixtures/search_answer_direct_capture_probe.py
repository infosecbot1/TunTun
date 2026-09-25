"""Fixed direct-answer contracts in an exact, normally exiting child.

The parent-facing launcher imports only the standard library. Native dependencies
and test bodies are loaded inside the child, never while pytest imports a parent.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

SCENARIOS = (
    "dispatch",
    "answer",
    "no_sources",
    "bad_citation",
    "validation",
    "validation_close",
    "rejected_close",
    "factory_plan",
    "unregistered",
)
_SUCCESS_SCENARIOS = ("answer", "no_sources", "bad_citation")
_ROOT = Path(__file__).resolve().parents[2]
_PROBE_ROOTS: list[object] = []


def run_capture_child(tmp_path, scenario):
    assert scenario in SCENARIOS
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
                f"direct capture timed out: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
            ) from None
        assert child.poll() == child.returncode == 0, (
            f"direct capture failed: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    database_path = tmp_path / "owned-budget" / "status-budget.db"
    if scenario in _SUCCESS_SCENARIOS:
        assert not database_path.exists()
    else:
        assert database_path.is_file()
    if stderr:
        print(stderr, file=sys.stderr, end="")


def _terminal(task):
    assert isinstance(task, asyncio.Task)
    assert task.done() and not task.cancelled()


def _same_items(actual, expected):
    assert len(actual) == len(expected)
    assert all(left is right for left, right in zip(actual, expected, strict=True))


def _completion_sql(uow, key):
    from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow

    current = dict(
        uow.exec_driver_sql(
            "SELECT * FROM search_status_current WHERE household_id=?",
            (key.household_id.bytes,),
        )
        .mappings()
        .one()
    )
    index = dict(
        uow.exec_driver_sql(
            "SELECT * FROM search_status_route_index WHERE household_id=? "
            "AND operation_id=? AND admission_sequence=?",
            (key.household_id.bytes, key.operation_id.bytes, key.admission_sequence),
        )
        .mappings()
        .one()
    )
    for row in (current, index):
        assert row["household_id"] == key.household_id.bytes
        assert row["operation_id"] == key.operation_id.bytes
        assert row["admission_sequence"] == key.admission_sequence
    return current, index, _snapshot_in_uow(uow)


def _observe_completion(patch, evidence):
    from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
    from tuntun_core.services.privacy.operation_lifetime import OperationLease
    from tuntun_core.services.search.operation_handoff import _OperationHandoff

    finish_body = OperationLease.finish_body
    finish = _OperationHandoff.finish
    bind = _OperationHandoff.status_bind_transaction
    acknowledge = _OperationHandoff.status_acknowledge
    complete = SqlSearchStatusRepository.mark_cleanup_complete_in_uow
    completion = {
        "finish_calls": 0,
        "body_calls": 0,
        "writer_calls": 0,
        "bind_calls": 0,
        "ack_calls": 0,
    }
    evidence["completion"] = completion

    def selected(handoff):
        fixture = evidence.get("fixture")
        return fixture is not None and handoff is fixture.workflow._handoff

    def observe_body(lease):
        if lease is not completion.get("lease"):
            return finish_body(lease)
        completion["body_calls"] += 1
        assert completion["body_calls"] == 1 and not lease._finished
        assert asyncio.current_task() is completion["task"]
        result = finish_body(lease)
        assert lease._finished
        return result

    def observe_finish(handoff, record, disposition):
        if not selected(handoff):
            return finish(handoff, record, disposition)
        completion["finish_calls"] += 1
        assert completion["finish_calls"] == 1 and disposition == "SUCCEEDED"
        assert handoff.current is record and record.lease is not None
        completion["lease"] = record.lease
        completion["task"] = asyncio.current_task()
        assert completion["task"] is not None
        permit = finish(handoff, record, disposition)
        assert completion["body_calls"] == 1 and completion["lease"]._finished
        assert permit is not None and record.status.finish_permit is permit
        assert permit._owner_kind == "finish" and permit._event == "mark_cleanup_complete"
        assert record.status.finish_owner_ref() is completion["task"]
        assert record.status.attempt.permit is permit
        completion["permit"] = permit
        completion["attempt"] = record.status.attempt
        completion["settlement"] = record.status.attempt.settlement
        completion["key"] = permit._key
        completion["revision"] = permit._expected_revision
        assert completion["revision"] == 6
        assert not completion["settlement"].done()
        return permit

    def observe_bind(handoff, record, permit, original):
        if selected(handoff) and permit is completion.get("permit"):
            completion["bind_calls"] += 1
            assert completion["bind_calls"] == 1 and permit is completion["permit"]
            assert asyncio.current_task() is completion["task"]
            fixture = evidence["fixture"]
            assert sum(item is original for item in fixture.capture_originals) == 1
            assert sum(item is original for item in fixture.capture_entries) == 1
            completion["original"] = original
        result = bind(handoff, record, permit, original)
        if selected(handoff) and permit is completion.get("permit"):
            assert record.status.attempt.original is original
            assert (
                record.status.attempt.transaction_id == original.transaction_outcome.transaction_id
            )
        return result

    def observe_complete(repository, uow, *, key, expected_revision, ownership):
        fixture = evidence.get("fixture")
        if fixture is None or repository is not fixture.repository:
            return complete(
                repository, uow, key=key, expected_revision=expected_revision, ownership=ownership
            )
        completion["writer_calls"] += 1
        assert completion["writer_calls"] == 1
        assert ownership is completion["permit"]
        assert key == completion["key"] and expected_revision == completion["revision"]
        before = _completion_sql(uow, key)
        revision = complete(
            repository, uow, key=key, expected_revision=expected_revision, ownership=ownership
        )
        after = _completion_sql(uow, key)
        assert revision == expected_revision + 1 == 7
        completion["before"] = before
        completion["after"] = after
        completion["written_revision"] = revision
        return revision

    def observe_ack(handoff, record, permit):
        if not selected(handoff) or permit is not completion.get("permit"):
            return acknowledge(handoff, record, permit)
        completion["ack_calls"] += 1
        assert completion["ack_calls"] == 1 and permit is completion["permit"]
        assert asyncio.current_task() is completion["task"]
        original, attempt = completion["original"], completion["attempt"]
        assert record.status.attempt is attempt and attempt.original is original
        assert attempt.claimed and attempt.candidate is not None
        assert attempt.transaction_id == original.transaction_outcome.transaction_id
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        assert not completion["settlement"].done()
        result = acknowledge(handoff, record, permit)
        assert result == "committed"
        completion["acknowledgment"] = result
        _check_completed_finish(evidence)
        return result

    patch.setattr(OperationLease, "finish_body", observe_body)
    patch.setattr(_OperationHandoff, "finish", observe_finish)
    patch.setattr(_OperationHandoff, "status_bind_transaction", observe_bind)
    patch.setattr(_OperationHandoff, "status_acknowledge", observe_ack)
    patch.setattr(SqlSearchStatusRepository, "mark_cleanup_complete_in_uow", observe_complete)


async def _read_completed_answer(fixture, receipt, branch):
    slot = fixture.workflow._handoff.current.status
    assert slot.retired and slot.finish_attempted
    assert slot.cursor is slot.start is slot.finish_permit is slot.finish_owner_ref is None
    assert slot.attempt is slot.body_task is slot.acknowledged is None
    assert slot.route_removal is slot.route_removal_ack is None
    assert slot.acknowledgment == "committed"

    def read(uow):
        selected = fixture.repository.select_in_uow(uow, household_id=fixture.adult.household_id)
        assert selected is not None
        assert selected.turn_id == fixture.admission.turn_id
        assert selected.search_receipt_id == receipt.receipt_id
        assert selected.phase == ("answered" if branch == "answer" else "rejected")
        assert selected.revision == 7 and selected.validation_entered
        assert selected.operation_key is not None
        return _completion_sql(uow, selected.operation_key)

    async with fixture.database.factory() as original:
        result = await original.run_sync(read)
        await original.rollback()
    assert original.terminal_release_complete and original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == "rolled_back"
    return result


def _check_completed_finish(evidence):
    fixture = evidence["fixture"]
    slot = fixture.workflow._handoff.current.status
    completion = evidence["completion"]
    assert {
        name: completion[name]
        for name in ("finish_calls", "body_calls", "writer_calls", "bind_calls", "ack_calls")
    } == {
        "finish_calls": 1,
        "body_calls": 1,
        "writer_calls": 1,
        "bind_calls": 1,
        "ack_calls": 1,
    }
    assert completion["acknowledgment"] == "committed"
    assert slot.retired and slot.finish_attempted
    assert slot.cursor is slot.start is slot.finish_permit is slot.finish_owner_ref is None
    assert slot.attempt is slot.body_task is slot.acknowledged is None
    assert slot.route_removal is slot.route_removal_ack is None
    assert slot.acknowledgment == "committed"
    attempt = completion["attempt"]
    assert attempt.original is attempt.candidate is None
    assert attempt.claimed and not attempt.revoked
    assert attempt.permit is completion["permit"]
    signal = completion["settlement"]
    assert signal is attempt.settlement and signal.done() and not signal.cancelled()
    assert signal.result() is None
    original = completion["original"]
    assert original.terminal_release_complete and original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == "committed"
    assert sum(item is original for item in fixture.capture_originals) == 1
    assert sum(item is original for item in fixture.capture_entries) == 1


def _observe_native_tasks(patch, evidence):
    from tuntun_core.services.sessions.manager import SessionManager
    from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator

    assert asyncio.get_running_loop().get_task_factory() is None
    observed = {"manager": [], "barrier": [], "background": [], "reconciliation": [], "spawned": {}}
    spawn = SessionManager._spawn_operation
    owned = TurnCoordinator._spawn_owned
    barrier = TurnCoordinator._create_barrier
    background = TurnCoordinator._retain_background
    reconciliation = TurnCoordinator._retain_reconciliation

    def selected(coordinator):
        fixture = evidence.get("fixture")
        return fixture is not None and coordinator is fixture.sessions._coordinator

    def retain_binding(coordinator):
        fixture = evidence["fixture"]
        binding = coordinator._operation_binding
        assert binding is not None and binding._tracker is fixture.tracker
        assert binding._turn == fixture.admission.turn_id
        assert fixture.tracker._turns[binding._turn].binding is binding
        if "binding" in observed:
            assert observed["binding"] is binding
        else:
            observed["binding"] = binding
        assert not coordinator.tracked_attempts(binding._turn)

    def observe_owned(coordinator, factory, *, name):
        task = owned(coordinator, factory, name=name)
        if selected(coordinator):
            turn_id = evidence["fixture"].admission.turn_id
            role, separator, suffix = name.partition(":")
            assert separator == ":" and suffix == str(turn_id)
            assert role in {
                "outer_barrier",
                "reachy_safety",
                "reachy_attempt",
                "tracked_task_join",
                "budget_reconciliation",
            }
            assert role not in observed["spawned"] and not task.done()
            observed["spawned"][role] = task
        return task

    def observe_spawn(manager, turn_id, kind, factory, *, name):
        task = spawn(manager, turn_id, kind, factory, name=name)
        fixture = evidence.get("fixture")
        if fixture is not None and manager is fixture.sessions:
            assert turn_id == fixture.admission.turn_id and kind == "finish"
            assert manager._operations[(turn_id, kind)] is task and not task.done()
            retain_binding(manager._coordinator)
            observed["manager"].append(task)
        return task

    def observe_barrier(coordinator, turn_id, reason):
        task = barrier(coordinator, turn_id, reason)
        if selected(coordinator):
            assert turn_id == evidence["fixture"].admission.turn_id
            assert coordinator._cancelling[turn_id] is task and not task.done()
            assert task is observed["spawned"]["outer_barrier"]
            retain_binding(coordinator)
            observed["drain"] = coordinator._operation_drain
            assert observed["drain"] is not None
            observed["barrier"].append(task)
        return task

    def observe_background(coordinator, task):
        result = background(coordinator, task)
        if selected(coordinator):
            assert result is task and task in coordinator._background and not task.done()
            assert sum(item is task for item in observed["spawned"].values()) == 1
            observed["background"].append(task)
        return result

    def observe_reconciliation(coordinator, turn_id, task):
        result = reconciliation(coordinator, turn_id, task)
        if selected(coordinator):
            assert turn_id == evidence["fixture"].admission.turn_id
            assert result is task and task in coordinator._reconciliation_tasks[turn_id]
            assert not task.done() and any(item is task for item in observed["background"])
            assert task is observed["spawned"]["budget_reconciliation"]
            observed["reconciliation"].append(task)
        return result

    patch.setattr(SessionManager, "_spawn_operation", observe_spawn)
    patch.setattr(TurnCoordinator, "_spawn_owned", observe_owned)
    patch.setattr(TurnCoordinator, "_create_barrier", observe_barrier)
    patch.setattr(TurnCoordinator, "_retain_background", observe_background)
    patch.setattr(TurnCoordinator, "_retain_reconciliation", observe_reconciliation)
    return observed


def _check_background(evidence, observed, *, reconciled):
    from tuntun_contracts.reachy import SafetyReceipt

    # Roles are captured from the native factory call before it returns; every
    # retained reference must be that same native task, not a name lookup later.
    spawned = observed["spawned"]
    expected = {"outer_barrier", "reachy_safety", "reachy_attempt", "tracked_task_join"}
    if reconciled:
        expected.add("budget_reconciliation")
    assert set(spawned) == expected
    assert observed["barrier"][0] is spawned["outer_barrier"]
    backgrounds = [task for role, task in spawned.items() if role != "outer_barrier"]
    assert len(observed["background"]) == len(backgrounds)
    for task in backgrounds:
        _terminal(task)
        assert sum(item is task for item in observed["background"]) == 1
    assert spawned["reachy_safety"].result() == (True, ())
    assert spawned["tracked_task_join"].result() == ()
    receipt = spawned["reachy_attempt"].result()
    assert type(receipt) is SafetyReceipt
    assert receipt.turn_id == evidence["fixture"].admission.turn_id
    assert receipt.playback_stopped is receipt.motion_stopped is receipt.buffers_cleared is True
    if reconciled:
        _same_items(observed["reconciliation"], [spawned["budget_reconciliation"]])
        assert spawned["budget_reconciliation"].result() == ()
    else:
        assert observed["reconciliation"] == []


def _check_common(database, evidence, observed):
    fixture = evidence["fixture"]
    capture = fixture.capture
    record, slot = evidence["record"], evidence["slot"]
    coordinator = fixture.sessions._coordinator
    assert capture.setup_complete and capture.setup_error is None
    assert capture.database is database and capture.sessions is fixture.sessions
    assert capture.admission is fixture.admission and capture.tracker is fixture.tracker
    assert capture.context is fixture.provider_context and capture.subject is fixture.subject
    assert capture.source is fixture.bridge._subject_source
    assert capture.source._uow_factory is database.factory
    assert capture.record is record is fixture.workflow._handoff.current
    assert record.status is slot and record.binding is observed["binding"]
    assert record.lease is record.plan is record.producer_quiescent is record.cleanup is None
    assert slot.cursor is evidence["body_cursor"] and slot.route_removal is None
    assert slot.finish_attempted
    assert capture.body_released
    assert fixture.capture_observation_complete and fixture.capture_observation_error is None
    assert capture.originals is fixture.originals is fixture.capture_originals
    assert capture.setup_originals is not capture.originals
    assert capture.setup_originals and capture.originals
    for inventory in (capture.setup_originals, capture.originals):
        for original in inventory:
            assert sum(item is original for item in inventory) == 1
            assert original.terminal_release_complete
            assert original.transaction_outcome.exit_complete
            assert original.transaction_outcome.state in {"committed", "rolled_back"}
    for original in capture.originals:
        assert not any(item is original for item in capture.setup_originals)
        assert sum(item is original for item in fixture.capture_entries) == 1
    _same_items(fixture.capture_entries, capture.originals)
    local = evidence["local_originals"]
    if local is not None:
        assert local is not capture.originals and local is not capture.setup_originals
        assert local
        for original in local:
            assert sum(item is original for item in local) == 1
            assert sum(item is original for item in capture.originals) == 1
            assert original.terminal_release_complete
        assert local[-1].transaction_outcome.state == "committed"
        assert (slot.cursor.key, slot.cursor.revision) == evidence["fence"]
        assert evidence["accounting_snapshot"] is not None
    assert not database.factory.terminal_cleanup_quarantined
    assert database.factory._active_owner is None
    assert not database.factory._transaction_lock.locked()
    assert coordinator.health.task_factory_failure_points == ()
    assert len(observed["manager"]) == len(observed["barrier"]) == 1
    for group in ("manager", "barrier", "background", "reconciliation"):
        for task in observed[group]:
            _terminal(task)
    _terminal(capture.finish_task)
    assert not coordinator.tracked_attempts(fixture.admission.turn_id)


def _check_failed_cleanup(scenario, database, evidence, observed, escaped):
    from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
    from tuntun_core.services.providers.search_capability_probe import SearchRegistrationDenied
    from tuntun_core.services.search.operation_handoff import _Result, _SearchOperationClosed
    from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, SafetyBlockedError

    from tests.fixtures.search_subject_capture import _CAPTURE_FIXTURE_CUSTODY
    from tests.integration.search.test_search_status_answer_path import (
        _ObservedDispatch,
        _ObservedValidation,
    )

    fixture = evidence["fixture"]
    capture, record, slot = fixture.capture, evidence["record"], evidence["slot"]
    assert slot.finish_attempted and not slot.retired
    assert slot.cursor is evidence["body_cursor"] and slot.cursor is not None
    assert slot.start is not None and slot.finish_owner_ref is None
    assert not slot.cursor.cleanup_complete
    assert "completion" not in evidence and "completed_sql" not in evidence
    (cleanup,) = fixture.capture_cleanups
    assert cleanup.started and cleanup.setup_error is None
    assert not cleanup.fallback_started and cleanup.fallback_driver is None
    _terminal(cleanup.owner)
    assert cleanup.owner.exception() is None
    result = cleanup.owner.result()
    assert type(result) is _Result
    error = result.error
    assert type(error) is AssertionError
    assert error.args == ("these fixtures never claim resource cleanup",)
    assert cleanup.settlement.done() and not cleanup.settlement.cancelled()
    assert cleanup.settlement.result() is result
    assert record.phase == "CLEANUP_FAILED"
    expected_body_phase = (
        "PENDING_PLAN" if scenario in {"factory_plan", "unregistered"} else record.phase
    )
    assert evidence["body_phase"] == expected_body_phase
    assert slot.attempt is slot.finish_permit is None
    assert evidence["finish_attempt"] is evidence["finish_permit"] is None
    assert evidence["finish_settlement"] is None
    primary = evidence["primary"]
    if scenario == "dispatch":
        assert type(primary) is _ObservedDispatch
        assert primary.args == ("bounded transport observation complete",)
    elif scenario == "validation":
        assert type(primary) is _ObservedValidation
        assert primary.args == ("bounded genuine validation observation",)
    elif scenario in {"validation_close", "rejected_close"}:
        assert type(primary) is _SearchOperationClosed
        assert primary.args == ("search_operation_closed",)
        assert "stop" in cleanup.causes
    elif scenario == "unregistered":
        assert type(primary) is SearchRegistrationDenied
        assert primary.args == ("search_adapter_not_registered",)
    else:
        assert scenario == "factory_plan"
        assert primary is None
    manager_error = capture.finish_task.exception()
    assert type(manager_error) is SafetyBlockedError and escaped is manager_error
    assert manager_error.args == ("turn_safety_blocked:provider_operations_unproven",)
    assert type(manager_error.__cause__) is RuntimeError
    assert manager_error.__cause__.args == ("operation_coverage_unproven",)
    assert primary is not manager_error and error is not manager_error and error is not primary
    assert "Answer original custody retained: AssertionError" in manager_error.__notes__
    assert not capture.session_finished and any(
        item is capture for item in _CAPTURE_FIXTURE_CUSTODY
    )
    _same_items(capture.cleanup_errors, [manager_error])
    _same_items(database.additional_cleanup_errors, [manager_error, error])
    _same_items(database.additional_cleanup_tasks, [cleanup.owner, capture.finish_task])
    for task in (*observed["manager"], *observed["barrier"]):
        assert task.exception() is manager_error
    _check_background(evidence, observed, reconciled=False)
    coordinator, tracker = fixture.sessions._coordinator, fixture.tracker
    assert coordinator._state is CoordinatorState.SAFETY_BLOCKED
    assert coordinator._active == fixture.admission.turn_id
    assert fixture.sessions._active is fixture.admission
    assert coordinator._operation_binding is observed["binding"]
    assert coordinator._operation_drain is observed["drain"]
    state = tracker._turns[fixture.admission.turn_id]
    assert state.binding is observed["binding"] and state.drain is observed["drain"]
    assert tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
    return manager_error


def _check_success(scenario, database, evidence, observed, escaped):
    from tuntun_core.services.sessions.turn_coordinator import CoordinatorState

    from tests.fixtures.search_subject_capture import _CAPTURE_FIXTURE_CUSTODY

    fixture = evidence["fixture"]
    capture, record, slot = fixture.capture, evidence["record"], evidence["slot"]
    assert escaped is None and evidence["primary"] is None
    assert slot.retired
    assert (
        fixture.capture_cleanups
        == capture.cleanup_errors
        == database.additional_cleanup_errors
        == []
    )
    assert evidence["body_phase"] == record.phase == "SUCCEEDED"
    assert capture.session_finished and not any(
        item is capture for item in _CAPTURE_FIXTURE_CUSTODY
    )
    assert capture.finish_task.result() is None
    assert observed["manager"][0].result() is True
    assert observed["barrier"][0].result() is None
    _check_background(evidence, observed, reconciled=True)
    coordinator, tracker = fixture.sessions._coordinator, fixture.tracker
    assert fixture.sessions._active is None and coordinator._active is None
    assert coordinator._state is CoordinatorState.IDLE
    assert coordinator._operation_binding is coordinator._operation_drain is None
    assert fixture.admission.turn_id not in tracker._turns and tracker._fault is None
    assert not any(
        entry.lease._binding is observed["binding"] for entry in tracker._entries.values()
    )
    _same_items(database.additional_cleanup_tasks, [capture.finish_task])
    receipt = evidence["receipt"]
    expected_decision, expected_phase = {
        "answer": ("answered_with_citations", "answered"),
        "no_sources": ("no_accepted_public_sources", "rejected"),
        "bad_citation": ("no_accepted_public_sources", "rejected"),
    }[scenario]
    assert evidence["outcome"] is not None and receipt.decision_code == expected_decision
    assert evidence["body_cursor"] is None
    assert evidence["finish_attempt"] is evidence["finish_permit"] is None
    assert evidence["finish_settlement"] is None
    _check_completed_finish(evidence)
    completion = evidence["completion"]
    before_current, before_index, before_all = completion["before"]
    current, index, after_all = completion["after"]
    assert evidence["completed_sql"] == completion["after"]
    key, permit = completion["key"], completion["permit"]
    assert key.household_id == fixture.adult.household_id
    assert before_current["cleanup_complete"] == 0 and current["cleanup_complete"] == 1
    assert before_current["revision"] == before_index["revision"] == 6
    assert current["revision"] == index["revision"] == completion["written_revision"] == 7
    for row in (before_current, before_index, current, index):
        assert row["phase"] == expected_phase and row["validation_entered"] == 1
        assert row["turn_id"] == fixture.admission.turn_id.bytes
        assert row["receipt_id"] == receipt.receipt_id.bytes
        assert row["reservation_id"] == permit._sources.reservation_id.bytes
        assert row["route_authorization_id"] == permit._sources.route_authorization_id.bytes
    assert (
        before_current["decision_audit_receipt_id"] is current["decision_audit_receipt_id"] is None
    )
    assert before_current["context_session_id"] is current["context_session_id"] is None
    assert permit._sources.receipt_id == receipt.receipt_id
    assert permit._context_session_id == fixture.admission.context_session_id
    assert {
        k: v
        for k, v in before_current.items()
        if k not in {"revision", "cleanup_complete", "transitioned_at"}
    } == {
        k: v
        for k, v in current.items()
        if k not in {"revision", "cleanup_complete", "transitioned_at"}
    }
    assert current["transitioned_at"] >= before_current["transitioned_at"]
    assert {k: v for k, v in before_index.items() if k != "revision"} == {
        k: v for k, v in index.items() if k != "revision"
    }
    assert [
        (name, rows)
        for name, rows in before_all
        if name not in {"search_status_current", "search_status_route_index"}
    ] == [
        (name, rows)
        for name, rows in after_all
        if name not in {"search_status_current", "search_status_route_index"}
    ]
    all_tables = dict(after_all)
    assert len(all_tables["provider_calls"]) == len(all_tables["cost_ledger"]) == 1
    assert len(all_tables["search_operation_subject_bindings"]) == 1


async def _probe(scenario, root):
    import pytest
    from tuntun_testing.fake_clock import FakeClock

    from tests.fixtures.budget import budget_evidence, catalog
    from tests.fixtures.search_capture_fault_probe import _database_roots
    from tests.integration.search import test_search_status_answer_components as components
    from tests.integration.search import test_search_status_answer_path as answer_path
    from tests.integration.search.test_search_status_budget_writes import (
        _DATABASE_CUSTODY,
        _NOW,
        _database_at,
    )

    assert scenario in SCENARIOS
    context = _database_at(root)
    database = await context.__aenter__()
    (custody,) = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool, factory, lease = (
        database.engine,
        database.engine.pool,
        database.factory,
        database.process_lease,
    )
    evidence = {}
    _PROBE_ROOTS.append((context, database, custody, engine, pool, factory, lease, evidence))
    _database_roots(database, custody, engine, pool, factory, lease)
    assert database.additional_cleanup_errors == database.additional_cleanup_tasks == []
    clock = FakeClock(_NOW)
    arguments = (database, clock, catalog.__wrapped__(), budget_evidence.__wrapped__(clock))
    escaped = None
    with pytest.MonkeyPatch.context() as patch:
        observed = _observe_native_tasks(patch, evidence)
        if scenario in _SUCCESS_SCENARIOS:
            _observe_completion(patch, evidence)
        _PROBE_ROOTS.append(observed)
        calls = {
            "dispatch": (
                answer_path._run_actual_dispatch_requires_acknowledged_first_pass,
                (),
            ),
            "answer": (
                answer_path._run_all_actual_two_pass_branches_forward_owned_receipt,
                (patch, "answer"),
            ),
            "no_sources": (
                answer_path._run_all_actual_two_pass_branches_forward_owned_receipt,
                (patch, "no_sources"),
            ),
            "bad_citation": (
                answer_path._run_all_actual_two_pass_branches_forward_owned_receipt,
                (patch, "bad_citation"),
            ),
            "validation": (
                answer_path._run_actual_source_validation_requires_settled_committed_ack,
                (patch,),
            ),
            "validation_close": (
                answer_path._run_close_after_validation_commit_prevents_first_resolution,
                (patch,),
            ),
            "rejected_close": (
                answer_path._run_close_during_rejected_source_prevents_next_resolution,
                (),
            ),
            "factory_plan": (
                components._run_actual_factory_preserves_shared_status_receipt_and_attempt_graph,
                (),
            ),
            "unregistered": (
                components._run_unregistered_real_registry_stops_actual_factory_before_reasoning,
                (),
            ),
        }
        body, extra = calls[scenario]
        try:
            await body(*arguments, *extra, subject_mode="captured", capture_evidence=evidence)
        except BaseException as error:
            escaped = error
        if evidence.get("body_complete") is not True:
            raise AssertionError("original direct-answer body did not complete") from escaped
        _PROBE_ROOTS.append(escaped)
        _check_common(database, evidence, observed)
        _database_roots(database, custody, engine, pool, factory, lease)
        if scenario in _SUCCESS_SCENARIOS:
            _check_success(scenario, database, evidence, observed, escaped)
        else:
            manager_error = _check_failed_cleanup(scenario, database, evidence, observed, escaped)

    # Exercise the real finalizer outside any earlier exception handler. Never
    # clear a sticky hold or substitute shutdown for a refused native barrier.
    if scenario in _SUCCESS_SCENARIOS:
        assert await context.__aexit__(None, None, None) is False
        assert not any(item is custody for item in _DATABASE_CUSTODY)
        assert factory._closed and not factory.terminal_cleanup_quarantined
        assert len(custody["shutdowns"]) == 1
        _terminal(custody["shutdowns"][0])
        assert custody["shutdowns"][0].result() is None
        assert engine.pool is not pool and not lease._held
        assert lease._registered_original().stage == "released"
        assert not database.path.exists()
        assert not Path(f"{database.path}-wal").exists()
        assert not Path(f"{database.path}-shm").exists()
        _check_completed_finish(evidence)
    else:
        finalizer_error = None
        try:
            await context.__aexit__(None, None, None)
        except BaseException as error:
            finalizer_error = error
        assert finalizer_error is manager_error
        _database_roots(database, custody, engine, pool, factory, lease)
        _check_common(database, evidence, observed)
        assert (
            _check_failed_cleanup(scenario, database, evidence, observed, escaped) is manager_error
        )


if __name__ == "__main__":
    selected_scenario, selected_root = sys.argv[1:]
    assert selected_scenario in SCENARIOS
    asyncio.run(_probe(selected_scenario, Path(selected_root)))
    print(json.dumps({"scenario": selected_scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
