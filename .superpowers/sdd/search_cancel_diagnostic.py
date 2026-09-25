"""Offline diagnostic plugin; forwards actual cancellation and SQL operations."""

import asyncio
import json
import sys
import threading
import time

import pytest


def pytest_addoption(parser):
    parser.addoption("--cancel-hold-sql", action="store_true", default=False)


def _chain(task):
    current = task.get_coro()
    result = []
    seen = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        frame = getattr(current, "cr_frame", getattr(current, "gi_frame", None))
        if frame is not None:
            result.append([frame.f_code.co_filename, frame.f_code.co_name, frame.f_lineno])
        current = getattr(current, "cr_await", getattr(current, "gi_yieldfrom", None))
    return {"name": task.get_name(), "done": task.done(), "cancelling": task.cancelling(), "chain": result}


@pytest.fixture(autouse=True)
def trace_cancel(request, monkeypatch):
    if "test_search_operation_engine_handoff" not in request.node.nodeid:
        yield
        return
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
    from tuntun_core.services.privacy import operation_lifetime
    from tuntun_core.services.search.route_authorization import SearchRouteTurnLifecycle
    from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator

    started = time.monotonic()
    entries = []
    join_original = TurnCoordinator._join_tracked
    route_original = SearchRouteTurnLifecycle.close_turn
    call_original = AsyncUnitOfWork._call
    wait_original = operation_lifetime._wait_for_tracker_event
    hold_sql = request.config.getoption("--cancel-hold-sql")
    join_started = False
    sql_held = False
    sql_release = threading.Event()

    def record(kind, **fields):
        entries.append({"t": round(time.monotonic() - started, 6), "kind": kind, **fields})

    def snapshot(label):
        frames = []
        names = {t.ident: t.name for t in threading.enumerate()}
        for thread_id, frame in sys._current_frames().items():
            if not names.get(thread_id, "").startswith("tuntun-sqlcipher"):
                continue
            stack = []
            while frame is not None:
                stack.append([frame.f_code.co_filename, frame.f_code.co_name, frame.f_lineno])
                frame = frame.f_back
            frames.append({"thread": names[thread_id], "stack": stack})
        record(label, tasks=[_chain(t) for t in asyncio.all_tasks()], workers=frames)

    async def joined(owner, turn_id, tasks):
        nonlocal join_started
        join_started = True
        loop = asyncio.get_running_loop()
        record("join_start", tracked=[_chain(t) for t in tasks], deadline=owner._tracked_join_timeout)
        probes = [loop.call_later(delay, snapshot, f"join_at_{delay}") for delay in (0.2, 0.6, 0.95)]
        try:
            result = await join_original(owner, turn_id, tasks)
            record("join_end", stubborn=[_chain(t) for t in result])
            return result
        finally:
            sql_release.set()
            for probe in probes:
                probe.cancel()

    async def close(owner, **kwargs):
        record("route_close_start", task=asyncio.current_task().get_name())
        try:
            return await route_original(owner, **kwargs)
        finally:
            record("route_close_end", task=asyncio.current_task().get_name())

    async def called(owner, operation):
        nonlocal sql_held
        operation_name = getattr(operation, "__qualname__", type(operation).__name__)
        gate_this = hold_sql and join_started and not sql_held and operation_name == "UnitOfWork.__enter__"
        if gate_this:
            sql_held = True
        record("sql_submit", operation=operation_name)
        def worker():
            record("sql_worker_start", operation=operation_name)
            try:
                if gate_this:
                    record("sql_gate_entered")
                    if not sql_release.wait(10):
                        raise TimeoutError("diagnostic SQL gate not released")
                    record("sql_gate_released")
                return operation()
            finally:
                record("sql_worker_end", operation=operation_name)
        try:
            return await call_original(owner, worker)
        finally:
            record("sql_observed", operation=operation_name)

    async def wait_event(*args, **kwargs):
        record("tracker_event_wait")
        return await wait_original(*args, **kwargs)

    monkeypatch.setattr(TurnCoordinator, "_join_tracked", joined)
    monkeypatch.setattr(SearchRouteTurnLifecycle, "close_turn", close)
    monkeypatch.setattr(AsyncUnitOfWork, "_call", called)
    monkeypatch.setattr(operation_lifetime, "_wait_for_tracker_event", wait_event)
    yield
    sql_release.set()
    print("CANCEL_DIAGNOSTIC " + json.dumps({"case": request.node.nodeid, "events": entries}, separators=(",", ":")))
