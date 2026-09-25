"""Genuine shell fault custody ends only at exact normal child termination."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from sqlalchemy.engine import Connection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
from tuntun_core.services.search.operation_handoff import _SearchOperationClosed
from tuntun_core.services.search.status_writes import _WorkerFacet
from tuntun_core.services.sessions.turn_coordinator import SafetyBlockedError
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.fixtures.budget import catalog
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.integration.search import test_search_status_budget_shell as budget_shell
from tests.integration.search import test_search_status_budget_writes as budget
from tests.integration.search import test_search_status_route_shell as route_shell
from tests.integration.search import test_search_status_validation_transitions as transitions
from tests.integration.search.test_search_status_bridge_transactions import WAIT_SECONDS
from tests.integration.search.test_search_status_route_writes import (
    _close_originals_and_drain_cleanup,
)

SCENARIOS = (
    "budget_unknown_complete",
    "budget_unknown_incomplete",
    "budget_close_before_claim",
    "budget_close_after_claim",
    "route_unknown_complete",
    "route_unknown_incomplete",
    "route_close_before_claim",
    "route_close_after_claim",
    "route_postcondition",
    "validation_close_first_pass_entered",
    "validation_close_validation_entered",
)
_PROBE_ROOTS: list[object] = []


def _capture_for(database, owner):
    captures = [
        item
        for item in support._CAPTURE_FIXTURE_CUSTODY
        if item.database is database
        and item.record is owner.record
        and item.originals is owner.originals
    ]
    assert len(captures) == 1
    capture = captures[0]
    assert owner.subject is capture.subject
    assert owner.handoff.operations is capture.tracker is capture.sessions._coordinator.operations
    assert owner.handoff.status is capture.bridge
    assert capture.cleanup_errors == database.additional_cleanup_errors == []
    assert database.additional_cleanup_tasks == []
    _PROBE_ROOTS.append((owner, capture, capture.setup_originals))
    return capture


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
    assert not cleanup.settlement.done()
    _PROBE_ROOTS.append((result, error))
    return error


async def _snapshot(database, observations):
    original = database.factory()
    observations.append(original)
    async with original:
        return await original.run_sync(budget._snapshot_in_uow)


async def _budget_unknown(database, owner, monkeypatch, pending_exit):
    await budget_shell._ready(database, owner)
    request = budget_shell._request(owner)
    prepared, permit, _ = budget_shell._prepare(owner, request)
    prior = budget_shell._cursor(owner)
    commit = Connection.commit
    primary = budget_shell._PrimaryFailure("driver commit delivery")
    close_calls = []
    _PROBE_ROOTS.append((primary, close_calls, prepared, permit))

    def ambiguous(connection):
        commit(connection)
        raise primary

    def fail_close(connection):
        close_calls.append(connection)
        secondary = budget_shell._SecondaryFailure("private-secondary-detail")
        _PROBE_ROOTS.append(secondary)
        raise secondary

    try:
        with monkeypatch.context() as patch, budget_shell._source_inserts(database) as inserts:
            patch.setattr(Connection, "commit", ambiguous)
            if pending_exit:
                patch.setattr(Connection, "close", fail_close)
            with pytest.raises(budget_shell._PrimaryFailure) as caught:
                await budget_shell._reserve(owner, prepared, permit)
            assert caught.value is primary and type(caught.value) is budget_shell._PrimaryFailure
            assert caught.value.args == ("driver commit delivery",)
            if pending_exit:
                notes = getattr(caught.value, "__notes__", ())
                assert "private-secondary-detail" not in " ".join(notes)
                assert "additional unit-of-work cleanup failure (close)" in notes
            assert len(inserts) == 1
            original = owner.originals[0]
            observed = original.transaction_outcome
            assert observed.state == "unknown" and observed.exit_complete is not pending_exit
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
            assert budget_shell._cursor(owner) == prior
            with pytest.raises(PermissionError):
                owner.handoff.status_retry(owner.record, permit)
            with pytest.raises(PermissionError):
                await owner.service._resume_reservation(handoff=owner.handoff, record=owner.record)
            assert len(owner.originals) == 1
            if pending_exit:
                assert close_calls
                outsider = asyncio.create_task(original.aclose())
                _PROBE_ROOTS.append(outsider)
                try:
                    async with asyncio.timeout(WAIT_SECONDS):
                        with pytest.raises(RuntimeError) as foreign_caught:
                            await outsider
                        assert type(foreign_caught.value) is RuntimeError
                        assert foreign_caught.value.args == (
                            "async unit of work belongs to another owning task",
                        )
                        assert outsider.exception() is foreign_caught.value
                        _PROBE_ROOTS.append(foreign_caught.value)
                finally:
                    if not outsider.done():
                        outsider.cancel()
                    async with asyncio.timeout(WAIT_SECONDS):
                        await asyncio.gather(outsider, return_exceptions=True)
        # Same owner and same original, only after restoring the driver seams.
        await original.aclose()
        assert original.transaction_outcome.state == "unknown"
        assert original.transaction_outcome.exit_complete
        assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
        assert budget_shell._cursor(owner) == prior
        with pytest.raises(PermissionError):
            owner.handoff.status_retry(owner.record, permit)
        with pytest.raises(PermissionError):
            await owner.service._resume_reservation(handoff=owner.handoff, record=owner.record)
        assert len(owner.originals) == 1
    finally:
        await budget_shell._close_originals(owner)


async def _budget_claim_close(database, owner, monkeypatch, ordering):
    await budget_shell._ready(database, owner)
    request = budget_shell._request(owner)
    prepared, permit, reservation_id = budget_shell._prepare(owner, request)
    before, prior = await budget_shell._snapshot(database), budget_shell._cursor(owner)
    claim = _WorkerFacet.claim
    cleanup = None

    def request_close():
        nonlocal cleanup
        cleanup = owner.handoff._request(owner.record, "error")
        _retain_cleanup(database, cleanup)

    try:
        with budget_shell._worker_loop_action(request_close) as pause:

            def close_at_claim(facet, token, tx):
                if ordering == "before_claim":
                    pause()
                claim(facet, token, tx)
                if ordering == "after_claim":
                    pause()

            with monkeypatch.context() as patch, budget_shell._source_inserts(database) as inserts:
                patch.setattr(_WorkerFacet, "claim", close_at_claim)
                if ordering == "before_claim":
                    with pytest.raises(PermissionError):
                        await budget_shell._reserve(owner, prepared, permit)
                else:
                    result = await budget_shell._reserve(owner, prepared, permit)
                    assert result.reservation_id == reservation_id
            assert len(inserts) == int(ordering == "after_claim")
        assert cleanup is not None
        original = owner.originals[0]
        assert original.transaction_outcome.exit_complete
        state = "committed" if ordering == "after_claim" else "rolled_back"
        assert original.transaction_outcome.state == state
        assert owner.handoff.status_acknowledge(owner.record, permit) == state
        if ordering == "before_claim":
            assert (
                await budget_shell._snapshot(database) == before
                and budget_shell._cursor(owner) == prior
            )
        else:
            await budget_shell._assert_bound(database, owner, request, result)
        with budget_shell._source_inserts(database) as later:
            with pytest.raises(_SearchOperationClosed):
                await budget_shell._reserve(owner, prepared, permit)
            with pytest.raises(_SearchOperationClosed):
                owner.handoff.status_retry(owner.record, permit)
            with pytest.raises(_SearchOperationClosed):
                await owner.service._resume_reservation(handoff=owner.handoff, record=owner.record)
        assert later == [] and len(owner.originals) == 1
    finally:
        try:
            await budget_shell._close_originals(owner)
        finally:
            if cleanup is not None:
                try:
                    # Resolve only from the same restored, genuinely closed
                    # original, including when an earlier assertion failed.
                    if owner.originals:
                        owner.handoff.status_acknowledge(owner.record, permit)
                finally:
                    try:
                        # Actual suspension, as in handoff.failed(). Signal
                        # quiescence even if an assertion/ack above failed.
                        assert owner.record.lease is not None and owner.record.status is not None
                        owner.record.lease.suspend_body()
                        owner.handoff.status._suspend(owner.record.status)
                    finally:
                        signal = owner.record.producer_quiescent
                        assert signal is not None
                        if not signal.done():
                            signal.set_result(None)
                        assert cleanup.owner is not None
                        # _join_terminal absorbs timeout cancellation. This
                        # bounded wait does not; all genuine dependencies
                        # were released above, and timeout is a failure.
                        done, pending = await asyncio.wait((cleanup.owner,), timeout=WAIT_SECONDS)
                        assert done == {cleanup.owner} and not pending, (
                            "genuine cleanup did not drain"
                        )
                        # _NoResources fails. No cleanup success is fabricated.
                        assert cleanup.owner.result().error is not None
    return cleanup


async def _route_unknown(database, case, monkeypatch, pending_exit):
    owner, route, permit, adapter, originals = case
    prior = route_shell._cursor(owner)
    commit = Connection.commit
    primary = route_shell._PrimaryFailure("driver commit delivery")
    close_calls = []
    _PROBE_ROOTS.append((case, primary, close_calls))

    def ambiguous(connection):
        commit(connection)
        raise primary

    def fail_close(connection):
        close_calls.append(connection)
        secondary = route_shell._SecondaryFailure("private-incomplete-exit")
        _PROBE_ROOTS.append(secondary)
        raise secondary

    with monkeypatch.context() as patch:
        patch.setattr(Connection, "commit", ambiguous)
        if pending_exit:
            patch.setattr(Connection, "close", fail_close)
        with pytest.raises(route_shell._PrimaryFailure) as caught:
            await route_shell._persist(adapter, owner, route, permit)
        assert caught.value is primary and type(caught.value) is route_shell._PrimaryFailure
        assert caught.value.args == ("driver commit delivery",)
        original = originals[0]
        assert original.transaction_outcome.state == "unknown"
        assert original.transaction_outcome.exit_complete is not pending_exit
        assert database.factory._transaction_lock.locked() is pending_exit
        assert route_shell._cursor(owner) == prior
        assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
        with pytest.raises(PermissionError):
            owner.handoff.status_retry(owner.record, permit)
        with pytest.raises(PermissionError):
            await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
        assert len(originals) == 1
        if pending_exit:
            assert len(close_calls) >= 2  # Native exit AND real wrapper recovery.
    await original.aclose()
    assert original.transaction_outcome.state == "unknown"
    assert original.transaction_outcome.exit_complete
    assert not database.factory._transaction_lock.locked()
    assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
    assert route_shell._cursor(owner) == prior
    with pytest.raises(PermissionError):
        owner.handoff.status_retry(owner.record, permit)
    with pytest.raises(PermissionError):
        await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
    assert len(originals) == 1


async def _route_claim_close(database, case, monkeypatch, ordering):
    owner, route, permit, adapter, originals = case
    before, prior = await route_shell._snapshot(database), route_shell._cursor(owner)
    claim, cleanup, claims = _WorkerFacet.claim, None, []

    def request_close():
        nonlocal cleanup
        cleanup = owner.handoff._request(owner.record, "error")
        _retain_cleanup(database, cleanup)

    try:
        with route_shell._worker_loop_action(request_close) as pause:

            def at_claim(facet, token, tx):
                assert token is permit
                if ordering == "before_claim":
                    pause()
                claim(facet, token, tx)
                claims.append(token)
                if ordering == "after_claim":
                    pause()

            with monkeypatch.context() as patch, route_shell._sql(database) as statements:
                patch.setattr(_WorkerFacet, "claim", at_claim)
                if ordering == "before_claim":
                    with pytest.raises(PermissionError):
                        await route_shell._persist(adapter, owner, route, permit)
                else:
                    await route_shell._persist(adapter, owner, route, permit)
        assert cleanup is not None and len(originals) == 1
        original = originals[0]
        state = "rolled_back" if ordering == "before_claim" else "committed"
        assert original.transaction_outcome.state == state
        assert original.transaction_outcome.exit_complete
        assert not database.factory._transaction_lock.locked()
        # Closed owner lookup rejects; inspect real already-delivered ack
        # before the cleanup finalizer can idempotently acknowledge again.
        assert owner.record.status is not None
        assert owner.record.status.acknowledged is permit
        assert owner.record.status.acknowledgment == state
        if ordering == "before_claim":
            assert claims == [] and route_shell._writes(statements) == []
            assert (
                await route_shell._snapshot(database) == before
                and route_shell._cursor(owner) == prior
            )
        else:
            assert claims == [permit]
            assert route_shell._cursor(owner)[1] == prior[1] + 1
            await route_shell._assert_bound(database, owner, route, permit)
        # A genuine close fence blocks all later body use, including committed reads.
        with route_shell._sql(database) as later:
            with pytest.raises(_SearchOperationClosed):
                await route_shell._persist(adapter, owner, route, permit)
            with pytest.raises(_SearchOperationClosed):
                owner.handoff.status_retry(owner.record, permit)
            with pytest.raises(_SearchOperationClosed):
                await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
        assert route_shell._writes(later) == [] and len(originals) == 1
    finally:
        # Same actual test owner, restored hooks, exact originals. The shared
        # helper always signals producer quiescence and bounded-waits the
        # EXISTING cleanup.owner, whose genuine _NoResources error is required.
        # It never calls handoff.failed/_join_terminal or manufactures success.
        await _close_originals_and_drain_cleanup(owner, permit, originals, cleanup)
    return cleanup


async def _validation_claim_close(database, owner, event_name):
    cleanup = None

    def request_close():
        nonlocal cleanup
        cleanup = owner.handoff._request(owner.record, "error")
        _retain_cleanup(database, cleanup)

    _, sources, phase, validation = await transitions._target(database, owner, event_name)
    permit = owner.handoff.status_mutation(owner.record, event=event_name, sources=sources)
    before, prior = await transitions._snapshot(database), transitions._cursor(owner)
    with transitions._sql(database) as statements, pytest.raises(PermissionError):
        await transitions._attempt(
            database,
            owner,
            permit,
            phase=phase,
            validation=validation,
            before_claim=request_close,
        )
    assert transitions._writes(statements) == []
    assert await transitions._snapshot(database) == before and transitions._cursor(owner) == prior
    assert cleanup is not None
    return cleanup


async def _route_postcondition(database, clock, evidence, monkeypatch):
    failure, captured, finalizer_calls = AssertionError("intentional route assertion"), [], []
    close = AsyncUnitOfWork.aclose
    test_task = asyncio.current_task()
    case_context = route_shell._case(database, clock, catalog.__wrapped__(), evidence)
    _PROBE_ROOTS.append((case_context, failure, captured, finalizer_calls))

    async def observe_close(original):
        assert asyncio.current_task() is test_task
        result = await close(original)
        if any(original is value for value in captured):
            finalizer_calls.append(original)
        return result

    with monkeypatch.context() as observer:
        observer.setattr(AsyncUnitOfWork, "aclose", observe_close)
        with pytest.raises(AssertionError) as caught:
            async with case_context as case:
                owner, route, permit, adapter, originals = case
                capture = _capture_for(database, owner)
                _PROBE_ROOTS.append(case)

                def fail_close(connection):
                    secondary = route_shell._SecondaryFailure(
                        "assertion fixture keeps exit incomplete"
                    )
                    _PROBE_ROOTS.append(secondary)
                    raise secondary

                try:
                    with monkeypatch.context() as patch:
                        patch.setattr(Connection, "close", fail_close)
                        with pytest.raises(route_shell._SecondaryFailure) as secondary_caught:
                            await route_shell._persist(adapter, owner, route, permit)
                        assert type(secondary_caught.value) is route_shell._SecondaryFailure
                        assert secondary_caught.value.args == (
                            "assertion fixture keeps exit incomplete",
                        )
                        assert any(secondary_caught.value is item for item in _PROBE_ROOTS)
                        assert not originals[0].transaction_outcome.exit_complete
                        raise failure
                finally:
                    captured.extend(originals)
        assert caught.value is failure and type(caught.value) is AssertionError
        assert caught.value.args == ("intentional route assertion",)
    assert len(captured) == 1 and finalizer_calls == captured
    assert captured[0].transaction_outcome.exit_complete
    assert captured[0]._sync is None and not database.factory._transaction_lock.locked()
    assert "Search capture fixture custody retained: RuntimeError" in failure.__notes__
    assert len(capture.cleanup_errors) == 1
    error = capture.cleanup_errors[0]
    assert type(error) is RuntimeError
    assert error.args == ("search_capture_fixture_status_original_pending",)
    assert database.additional_cleanup_errors == [error]
    assert all(item is not failure for item in database.additional_cleanup_errors)
    _PROBE_ROOTS.append((error, failure.__notes__))
    return owner, originals, capture, error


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
    pending_fault = "unknown" in scenario or scenario == "route_postcondition"
    is_validation = scenario.startswith("validation_close_")
    cleanup = None
    if scenario == "route_postcondition":
        owner, originals, capture, pending_error = await _route_postcondition(
            database, clock, evidence, monkeypatch
        )
    else:
        if scenario.startswith("route_"):
            owner_context = route_shell._case(database, clock, catalog.__wrapped__(), evidence)
            case = await owner_context.__aenter__()
            owner, _, _, _, originals = case
            _PROBE_ROOTS.append(case)
        elif is_validation:
            owner_context = transitions._lifetime(database, clock, catalog.__wrapped__(), evidence)
            owner = await owner_context.__aenter__()
            originals = owner.originals
        else:
            owner_context = budget._owner(database, clock, catalog.__wrapped__(), evidence)
            owner = await owner_context.__aenter__()
            originals = owner.originals
        _PROBE_ROOTS.append(owner_context)
        capture = _capture_for(database, owner)
        if scenario.startswith("budget_unknown_"):
            await _budget_unknown(database, owner, monkeypatch, scenario.endswith("_incomplete"))
        elif scenario.startswith("route_unknown_"):
            await _route_unknown(database, case, monkeypatch, scenario.endswith("_incomplete"))
        elif scenario.startswith("budget_close_"):
            cleanup = await _budget_claim_close(
                database, owner, monkeypatch, scenario.removeprefix("budget_close_")
            )
        elif scenario.startswith("route_close_"):
            cleanup = await _route_claim_close(
                database, case, monkeypatch, scenario.removeprefix("route_close_")
            )
        else:
            cleanup = await _validation_claim_close(
                database, owner, scenario.removeprefix("validation_close_")
            )

    record, tracker, sessions = owner.record, capture.tracker, capture.sessions
    context, subject, source = capture.context, capture.subject, capture.source
    admission, provider, bridge = capture.admission, capture.provider, capture.bridge
    observations = []
    collections = (
        (originals, owner.originals, capture.setup_originals)
        if scenario.startswith("route_")
        else (owner.originals, capture.setup_originals)
    )
    assert all(
        first is not second
        for index, first in enumerate(collections)
        for second in collections[index + 1 :]
    )
    assert not any(
        first is second
        for index, items in enumerate(collections)
        for other in collections[index + 1 :]
        for first in items
        for second in other
    )
    witnesses = tuple(
        (items, tuple(items), tuple(item.transaction_outcome for item in items))
        for items in collections
    )
    rows, prior = await _snapshot(database, observations), budget._cursor(owner)
    _PROBE_ROOTS.append(
        (
            record,
            tracker,
            sessions,
            context,
            subject,
            source,
            admission,
            provider,
            bridge,
            collections,
            witnesses,
            observations,
            rows,
            prior,
        )
    )
    if pending_fault:
        attempt = record.status.attempt
        assert attempt is not None and attempt.original is originals[-1]
        original, permit, settlement = attempt.original, attempt.permit, attempt.settlement
        outcome = original.transaction_outcome
        assert outcome.state == ("committed" if scenario == "route_postcondition" else "unknown")
        assert outcome.exit_complete and original.terminal_release_complete
        settled = settlement.done()
        assert not settlement.cancelled()
        settlement_result = settlement.result() if settled else None
        if scenario != "route_postcondition":
            assert settled and settlement_result is None
        acknowledged = (record.status.acknowledged, record.status.acknowledgment)
        phase, closing, fault = record.phase, record.closing, tracker._fault
        body_lease, producer = record.lease, record.producer_quiescent
        assert not closing and record.cleanup is None and body_lease is not None
        assert fault is None
        _PROBE_ROOTS.append(
            (attempt, original, permit, settlement, outcome, acknowledged, body_lease, producer)
        )
        if scenario != "route_postcondition":
            with pytest.raises(RuntimeError) as pending_caught:
                await owner_context.__aexit__(None, None, None)
            pending_error = pending_caught.value
        assert type(pending_error) is RuntimeError
        assert pending_error.args == ("search_capture_fixture_status_original_pending",)
        errors, tasks = [pending_error], []
        capture_error = pending_error
    else:
        assert cleanup is not None and cleanup.owner is not None
        cleanup_owner, settlement = cleanup.owner, cleanup.settlement
        assert database.additional_cleanup_tasks == [cleanup_owner]
        assert database.additional_cleanup_errors == []
        if not is_validation:
            cleanup_error = _cleanup_failure(cleanup)
            database.additional_cleanup_errors.append(cleanup_error)
        # Validation's original _lifetime does the drain inside this exit.
        with pytest.raises(SafetyBlockedError) as finish_caught:
            await owner_context.__aexit__(None, None, None)
        finish = capture.finish_task
        assert finish is not None and finish is not cleanup_owner
        assert finish.done() and not finish.cancelled()
        finish_error = finish.exception()
        assert finish_error is finish_caught.value and type(finish_error) is SafetyBlockedError
        assert finish_error.args == ("turn_safety_blocked:provider_operations_unproven",)
        with pytest.raises(SafetyBlockedError) as task_caught:
            finish.result()
        assert task_caught.value is finish_error
        if is_validation:
            assert database.additional_cleanup_errors == [finish_error]
            cleanup_error = _cleanup_failure(cleanup)
            database.additional_cleanup_errors.append(cleanup_error)
            errors = [finish_error, cleanup_error]
        else:
            errors = [cleanup_error, finish_error]
        tasks = [cleanup_owner, finish]
        capture_error = finish_error
        _PROBE_ROOTS.append(
            (cleanup, cleanup_owner, settlement, cleanup_error, finish, finish_error)
        )
    _PROBE_ROOTS.append((errors, tasks, capture_error))

    async def require_retained():
        _database_roots(database, custody, engine, pool, factory, lease)
        assert any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
        assert capture.record is record and capture.context is context
        assert capture.subject is subject and capture.source is source
        assert capture.provider is provider and capture.bridge is bridge
        assert capture.sessions is sessions and sessions.active is admission
        assert capture.admission is admission and record.admission == admission
        assert capture.tracker is tracker and owner.handoff.operations is tracker
        assert owner.handoff.status is bridge and bridge._subject_source is source
        assert source._sessions is sessions and source._context_producer is provider
        assert source._uow_factory is factory and source._status is bridge
        assert provider._sessions is sessions and provider._search_subjects is source
        assert capture.originals is owner.originals and not capture.session_finished
        assert capture.cleanup_errors == [capture_error]
        assert capture.cleanup_errors[0] is capture_error
        assert len(database.additional_cleanup_errors) == len(errors)
        assert all(
            actual is expected
            for actual, expected in zip(database.additional_cleanup_errors, errors, strict=True)
        )
        assert len(database.additional_cleanup_tasks) == len(tasks)
        assert all(
            actual is expected
            for actual, expected in zip(database.additional_cleanup_tasks, tasks, strict=True)
        )
        assert not record.status.retired
        if pending_fault:
            assert capture.finish_task is None and not capture.body_released
            assert sessions.inflight_operation_count == 0
            assert record.cleanup is None and record.phase == phase and record.closing is closing
            assert record.lease is body_lease and record.producer_quiescent is producer
            assert tracker._fault is fault
            assert record.status.attempt is attempt
            assert attempt.original is original and attempt.permit is permit
            assert attempt.settlement is settlement
            assert settlement.done() is settled and not settlement.cancelled()
            if settled:
                assert settlement.result() is settlement_result
            assert original.transaction_outcome == outcome
            assert (record.status.acknowledged, record.status.acknowledgment) == acknowledged
        else:
            assert capture.body_released and capture.finish_task is finish
            assert finish.done() and not finish.cancelled()
            assert finish.exception() is finish_error
            assert tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
            assert record.closing and record.phase == "CLEANUP_FAILED"
            assert cleanup.owner is cleanup_owner and cleanup.settlement is settlement
            assert not settlement.done()
            assert cleanup_owner.done() and not cleanup_owner.cancelled()
            assert cleanup_owner.result().error is cleanup_error
        for items, exact, outcomes in witnesses:
            assert len(items) == len(exact)
            for actual, saved, native in zip(items, exact, outcomes, strict=True):
                assert actual is saved and actual.transaction_outcome == native
                assert native.exit_complete and actual.terminal_release_complete
        assert await _snapshot(database, observations) == rows and budget._cursor(owner) == prior
        assert all(item.transaction_outcome.exit_complete for item in observations)
        assert all(item.terminal_release_complete for item in observations)

    await require_retained()
    registration_closed = factory._registration_closed
    first_error = errors[0]
    expected_type = (
        RuntimeError if pending_fault else (SafetyBlockedError if is_validation else AssertionError)
    )
    with pytest.raises(expected_type) as database_caught:
        await database_context.__aexit__(None, None, None)
    assert database_caught.value is first_error
    assert type(database_caught.value) is expected_type
    assert database_caught.value.args == first_error.args
    assert factory._registration_closed is registration_closed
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
