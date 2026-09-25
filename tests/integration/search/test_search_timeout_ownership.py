from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from typing import Any
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.sessions.manager import SessionRejected
from tuntun_core.services.sessions.turn_coordinator import (
    CoordinatorState,
    SafetyBlockedError,
)

from tests.integration.search import test_search_operation_engine_handoff as accepted

harness = accepted.harness
pytest_plugins = accepted.pytest_plugins


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fail_second_close",
    [False, True],
    ids=["success", "second-close-failure-sensitivity"],
)
async def test_receipt_langgraph_sql_timeout_retains_ownership_until_terminal(
    harness, monkeypatch, route_uow_factory, fail_second_close
):
    h = harness
    receipt = accepted._Gate()
    sql_entered = asyncio.Event()
    sql_release = threading.Event()
    sql_armed = False
    sql_claimed = False
    sql_call_pending = False
    conversation_tasks: list[asyncio.Task[Any]] = []
    cleanup_owners: list[asyncio.Task[Any]] = []
    sql_call_tasks: list[asyncio.Task[Any]] = []
    cancellation_owners: list[asyncio.Task[Any]] = []
    coordinator_owners: list[tuple[str, asyncio.Task[Any]]] = []
    route_closes: list[tuple[str, asyncio.Task[Any]]] = []
    route_close_successes: list[asyncio.Task[Any]] = []
    route_close_errors: list[tuple[asyncio.Task[Any], BaseException]] = []
    route_close_terminal: list[asyncio.Task[Any]] = []
    reconciliation_requests: list[Any] = []

    record = h.receipts.record
    track_task = h.coordinator.track_task
    spawn_operation = h.sessions._spawn_operation
    spawn_owned = h.coordinator._spawn_owned
    request_cleanup = h.facade._handoff._request
    close_routes = h.lifecycle.close_turn
    reconcile_turn = h.coordinator._budget.reconcile_turn
    run_sync = AsyncUnitOfWork.run_sync
    call = AsyncUnitOfWork._call

    async def gated_record(*args: Any, **kwargs: Any) -> Any:
        await receipt.wait()
        return await record(*args, **kwargs)

    def observed_track(turn_id, task):
        conversation_tasks.append(task)
        return track_task(turn_id, task)

    def observed_spawn_operation(turn_id, kind, factory, *, name):
        task = spawn_operation(turn_id, kind, factory, name=name)
        if kind == "cancel":
            cancellation_owners.append(task)
        return task

    def observed_spawn_owned(factory, *, name):
        task = spawn_owned(factory, name=name)
        coordinator_owners.append((name, task))
        return task

    def observed_request_cleanup(operation_record, reason):
        cleanup = request_cleanup(operation_record, reason)
        if cleanup.owner is not None and cleanup.owner not in cleanup_owners:
            cleanup_owners.append(cleanup.owner)
        return cleanup

    async def observed_close_routes(*, turn_id, reason):
        owner = asyncio.current_task()
        assert owner is not None
        route_closes.append((reason, owner))
        try:
            if fail_second_close and len(route_closes) == 2:
                raise RuntimeError("injected_second_route_close_failure")
            result = await close_routes(turn_id=turn_id, reason=reason)
        except BaseException as error:
            route_close_errors.append((owner, error))
            raise
        else:
            route_close_successes.append(owner)
            return result
        finally:
            route_close_terminal.append(owner)

    async def observed_reconcile_turn(request):
        reconciliation_requests.append(request)
        return await reconcile_turn(request)

    async def observed_run_sync(
        unit: AsyncUnitOfWork,
        operation: Callable[[Any], Any],
    ) -> Any:
        nonlocal sql_claimed, sql_call_pending
        if not sql_armed or sql_claimed:
            return await run_sync(unit, operation)
        sql_claimed = True
        sql_call_pending = True
        loop = asyncio.get_running_loop()

        def gated_operation(transaction: Any) -> Any:
            loop.call_soon_threadsafe(sql_entered.set)
            sql_release.wait()
            return operation(transaction)

        try:
            return await run_sync(unit, gated_operation)
        finally:
            sql_call_pending = False

    async def observed_call(
        unit: AsyncUnitOfWork,
        operation: Callable[[], Any],
    ) -> Any:
        if sql_call_pending:
            owner = asyncio.current_task()
            assert owner is not None
            sql_call_tasks.append(owner)
        return await call(unit, operation)

    monkeypatch.setattr(h.receipts, "record", gated_record)
    monkeypatch.setattr(h.coordinator, "track_task", observed_track)
    monkeypatch.setattr(h.sessions, "_spawn_operation", observed_spawn_operation)
    monkeypatch.setattr(h.coordinator, "_spawn_owned", observed_spawn_owned)
    monkeypatch.setattr(h.facade._handoff, "_request", observed_request_cleanup)
    monkeypatch.setattr(h.lifecycle, "close_turn", observed_close_routes)
    monkeypatch.setattr(h.coordinator._budget, "reconcile_turn", observed_reconcile_turn)
    monkeypatch.setattr(AsyncUnitOfWork, "run_sync", observed_run_sync)
    monkeypatch.setattr(AsyncUnitOfWork, "_call", observed_call)

    public, run = await accepted._start(h, "langgraph")
    cancel: asyncio.Task[None] | None = None
    output = None
    try:
        initial_admission = h.sessions.active
        assert initial_admission is not None
        await accepted._wait(receipt.entered)
        assert len(h.reasoner.requests) == 1
        citation_id = h.reasoner.requests[0].excerpts[0].citation_id
        await h.citations.inspect(citation_id, h.turn.turn_id, accepted.composition.SESSION_ID)
        assert h.coordinator._tracked_join_timeout == 1.0
        assert len(conversation_tasks) == 1
        conversation = conversation_tasks[0]
        assert conversation in h.coordinator._tasks[h.turn.turn_id]

        sql_armed = True
        cancel = asyncio.create_task(h.sessions.cancel(h.turn.turn_id, "privacy"))
        await accepted._wait(sql_entered)
        assert len(cleanup_owners) == 1
        cleanup_owner = cleanup_owners[0]
        assert len(sql_call_tasks) == 1
        sql_call = sql_call_tasks[0]
        assert route_uow_factory._active_owner is cleanup_owner
        assert route_uow_factory._transaction_lock.locked()
        assert cleanup_owner is not conversation
        assert not cleanup_owner.done()
        assert not sql_call.done()
        assert any(entry.task is cleanup_owner for entry in h.tracker._entries.values())

        with pytest.raises(
            SafetyBlockedError,
            match="turn_safety_blocked:tracked_task_restart_required",
        ):
            async with asyncio.timeout(5):
                await asyncio.shield(cancel)

        blocked = h.coordinator.safety_blocked_record
        assert blocked is not None
        assert "tracked_tasks:timeout" in blocked.failure_codes
        assert h.coordinator.state is CoordinatorState.SAFETY_BLOCKED
        assert h.coordinator.requires_process_restart is False
        assert h.coordinator.active_turn_id() == h.turn.turn_id
        assert h.sessions.active is initial_admission
        assert h.sessions.accepts_results(h.turn.turn_id) is False
        with pytest.raises(RuntimeError, match="session_context_unavailable"):
            async with h.sessions.active_context_lease(h.turn.turn_id):
                pytest.fail("cancelled turn exposed a result-admission context")
        with pytest.raises(SessionRejected) as rejected:
            await h.sessions.open(h.turn.household_id, uuid4())
        assert rejected.value.reason == "safety_blocked"
        assert reconciliation_requests == []

        assert cleanup_owner is h.facade._handoff.current.cleanup.owner
        assert not cleanup_owner.done()
        assert not sql_call.done()
        assert route_uow_factory._active_owner is cleanup_owner
        assert route_uow_factory._transaction_lock.locked()
        assert any(entry.task is cleanup_owner for entry in h.tracker._entries.values())
        assert conversation in h.coordinator._tasks[h.turn.turn_id]
        assert conversation in h.coordinator._background
        assert h.turn.turn_id in public._engine._active
        assert not run.done()
        assert len(route_closes) == 1
        assert route_close_successes == []
        assert route_close_errors == []
        assert route_close_terminal == []
        assert not sql_release.is_set()
    finally:
        receipt.release.set()
        sql_release.set()
        exact_handles = [
            run,
            *conversation_tasks,
            *cleanup_owners,
            *sql_call_tasks,
            *cancellation_owners,
            *(task for _name, task in coordinator_owners),
        ]
        if cancel is not None:
            exact_handles.append(cancel)
        async with asyncio.timeout(10):
            await asyncio.gather(*dict.fromkeys(exact_handles), return_exceptions=True)

    output = run.result()
    assert output.outcome != "completed"
    assert output.citation_ids == ()
    assert output.citation_marker_paths == ()
    assert len(route_closes) == 2
    assert route_close_terminal == [owner for _reason, owner in route_closes]
    if fail_second_close:
        assert route_close_successes == [route_closes[0][1]]
        assert len(route_close_errors) == 1
        failed_owner, close_error = route_close_errors[0]
        assert failed_owner is route_closes[1][1]
        assert type(close_error) is RuntimeError
        assert str(close_error) == "injected_second_route_close_failure"
        assert public._engine.cleanup_reason_codes == ["controlled_search_close_failed"]
    else:
        assert route_close_successes == [owner for _reason, owner in route_closes]
        assert route_close_errors == []
        assert public._engine.cleanup_reason_codes == []
    assert public._cleanup_reason_codes == ["coordinator_cancel_barrier_failed"]
    assert receipt.terminal.is_set()
    assert h.facade._handoff.current.phase == "CLOSED"
    with pytest.raises(PermissionError):
        await h.citations.inspect(citation_id, h.turn.turn_id, accepted.composition.SESSION_ID)
    assert reconciliation_requests == []
    assert h.coordinator.state is CoordinatorState.SAFETY_BLOCKED
    assert h.sessions.active is initial_admission
    assert all(task.done() for task in dict.fromkeys(conversation_tasks))
    assert all(task.done() for task in dict.fromkeys(cleanup_owners))
    assert all(task.done() for task in dict.fromkeys(sql_call_tasks))
    assert all(task.done() for task in dict.fromkeys(cancellation_owners))
    assert all(task.done() for _name, task in coordinator_owners)
    assert h.tracker._entries == {}
    assert not route_uow_factory._transaction_lock.locked()
    assert route_uow_factory._active_owner is None

    await route_uow_factory.aclose()
    assert route_uow_factory._shutdown_task is not None
    assert route_uow_factory._shutdown_task.done()
    assert route_uow_factory._closed is True
