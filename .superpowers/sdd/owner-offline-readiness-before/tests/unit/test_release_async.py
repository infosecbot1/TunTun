from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import suppress
from threading import Event, Lock, Thread, current_thread, get_ident
from typing import Any

import pytest

from scripts import release_async
from scripts.release_async import SerialWorker


async def _wait_for_thread_event(event: Event) -> None:
    async with asyncio.timeout(2):
        while not event.is_set():
            await asyncio.sleep(0.001)


@pytest.mark.asyncio
async def test_acall_repeated_cancellation_drains_admitted_operation() -> None:
    entered = Event()
    release = Event()
    finished = Event()
    worker = SerialWorker(lambda: None)

    def operation() -> str:
        entered.set()
        release.wait()
        finished.set()
        return "finished"

    call = asyncio.create_task(worker.acall(operation))
    try:
        await _wait_for_thread_event(entered)

        call.cancel("first cancellation")
        await asyncio.sleep(0)
        call.cancel("second cancellation")
        await asyncio.sleep(0)

        assert not call.done()
        assert not finished.is_set()

        release.set()
        with pytest.raises(asyncio.CancelledError):
            await call
        assert finished.is_set()
    finally:
        release.set()
        if not call.done():
            with suppress(asyncio.CancelledError):
                await call
        await worker.aclose()


@pytest.mark.asyncio
async def test_acall_cancellation_preserves_late_worker_failure() -> None:
    entered = Event()
    release = Event()
    worker_error = RuntimeError("late worker failure")
    worker = SerialWorker(lambda: None)

    def operation() -> None:
        entered.set()
        release.wait()
        raise worker_error

    call = asyncio.create_task(worker.acall(operation))
    try:
        await _wait_for_thread_event(entered)
        call.cancel("caller cancellation")
        await asyncio.sleep(0)
        assert not call.done()

        release.set()
        with pytest.raises(asyncio.CancelledError) as raised:
            await call

        assert raised.value.__cause__ is worker_error
    finally:
        release.set()
        if not call.done():
            with suppress(asyncio.CancelledError, RuntimeError):
                await call
        await worker.aclose()


@pytest.mark.asyncio
async def test_pending_cancellation_rejects_acall_before_admission() -> None:
    effects: list[str] = []
    worker = SerialWorker(lambda: None)

    async def cancelled_caller() -> None:
        caller = asyncio.current_task()
        assert caller is not None
        caller.cancel("already pending")
        with suppress(asyncio.CancelledError):
            await asyncio.sleep(0)
        await worker.acall(lambda: effects.append("operation"))

    with pytest.raises(asyncio.CancelledError):
        await asyncio.create_task(cancelled_caller())

    assert effects == []
    await worker.aclose()


@pytest.mark.asyncio
async def test_worker_serializes_fifo_on_one_thread() -> None:
    first_entered = Event()
    release_first = Event()
    order: list[str] = []
    thread_ids: list[int] = []
    worker = SerialWorker(lambda: None)

    def first() -> str:
        first_entered.set()
        release_first.wait()
        order.append("first")
        thread_ids.append(get_ident())
        return "one"

    def second() -> str:
        order.append("second")
        thread_ids.append(get_ident())
        return "two"

    first_call = asyncio.create_task(worker.acall(first))
    second_call: asyncio.Task[str] | None = None
    try:
        await _wait_for_thread_event(first_entered)
        second_call = asyncio.create_task(worker.acall(second))
        await asyncio.sleep(0)

        assert not second_call.done()
        release_first.set()
        assert await asyncio.gather(first_call, second_call) == ["one", "two"]
        assert order == ["first", "second"]
        assert len(set(thread_ids)) == 1
    finally:
        release_first.set()
        pending = [task for task in (first_call, second_call) if task is not None]
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        await worker.aclose()


@pytest.mark.asyncio
async def test_close_waits_for_admitted_job_and_seals_later_admission() -> None:
    entered = Event()
    release = Event()
    events: list[str] = []
    worker = SerialWorker(lambda: events.append("finalizer"))

    def operation() -> None:
        entered.set()
        release.wait()
        events.append("operation")

    call = asyncio.create_task(worker.acall(operation))
    close: asyncio.Task[None] | None = None
    try:
        await _wait_for_thread_event(entered)
        close = asyncio.create_task(worker.aclose())
        await asyncio.sleep(0)

        with pytest.raises(RuntimeError, match="closed"):
            await worker.acall(lambda: events.append("late"))
        assert not close.done()
        assert events == []

        release.set()
        await asyncio.gather(call, close)
        assert events == ["operation", "finalizer"]
    finally:
        release.set()
        await asyncio.gather(call, return_exceptions=True)
        if close is None:
            close = asyncio.create_task(worker.aclose())
        await asyncio.gather(close, return_exceptions=True)


@pytest.mark.asyncio
async def test_concurrent_close_calls_share_one_finalizer() -> None:
    finalizer_entered = Event()
    release_finalizer = Event()
    finalizer_calls = 0
    finalizer_lock = Lock()

    def finalizer() -> None:
        nonlocal finalizer_calls
        with finalizer_lock:
            finalizer_calls += 1
        finalizer_entered.set()
        release_finalizer.wait()

    worker = SerialWorker(finalizer)
    first = asyncio.create_task(worker.aclose())
    second: asyncio.Task[None] | None = None
    try:
        await _wait_for_thread_event(finalizer_entered)
        second = asyncio.create_task(worker.aclose())
        await asyncio.sleep(0)

        assert not first.done()
        assert not second.done()
        release_finalizer.set()
        await asyncio.gather(first, second)
        assert finalizer_calls == 1
    finally:
        release_finalizer.set()
        pending = [task for task in (first, second) if task is not None]
        await asyncio.gather(*pending, return_exceptions=True)


@pytest.mark.asyncio
async def test_repeated_cancellation_during_finalizer_still_completes_shutdown() -> None:
    finalizer_entered = Event()
    release_finalizer = Event()
    finalizer_finished = Event()
    worker_thread: Thread | None = None

    def finalizer() -> None:
        nonlocal worker_thread
        worker_thread = current_thread()
        finalizer_entered.set()
        release_finalizer.wait()
        finalizer_finished.set()

    worker = SerialWorker(finalizer)
    close = asyncio.create_task(worker.aclose())
    try:
        await _wait_for_thread_event(finalizer_entered)
        close.cancel("first close cancellation")
        await asyncio.sleep(0)
        close.cancel("second close cancellation")
        await asyncio.sleep(0)

        assert not close.done()
        release_finalizer.set()
        with pytest.raises(asyncio.CancelledError):
            await close
        assert finalizer_finished.is_set()
        assert worker_thread is not None
        assert not worker_thread.is_alive()
    finally:
        release_finalizer.set()
        if not close.done():
            with suppress(asyncio.CancelledError):
                await close


@pytest.mark.asyncio
async def test_finalizer_failure_still_joins_worker_thread() -> None:
    finalizer_error = RuntimeError("finalizer failed")
    worker_thread: Thread | None = None

    def finalizer() -> None:
        nonlocal worker_thread
        worker_thread = current_thread()
        raise finalizer_error

    worker = SerialWorker(finalizer)

    with pytest.raises(RuntimeError, match="finalizer failed") as raised:
        await worker.aclose()

    assert raised.value is finalizer_error
    assert worker_thread is not None
    assert not worker_thread.is_alive()
    with pytest.raises(RuntimeError, match="closed"):
        await worker.acall(lambda: None)


def test_reentrant_worker_calls_reject_instead_of_deadlocking() -> None:
    worker = SerialWorker(lambda: None)

    def capture(call: Callable[[], Any]) -> str:
        with pytest.raises(RuntimeError, match="reentrant") as raised:
            call()
        return str(raised.value)

    def operation() -> tuple[str, str, str, str]:
        return (
            capture(lambda: worker.call(lambda: None)),
            capture(lambda: asyncio.run(worker.acall(lambda: None))),
            capture(worker.close),
            capture(lambda: asyncio.run(worker.aclose())),
        )

    messages = worker.call(operation)
    assert len(messages) == 4
    worker.close()


@pytest.mark.parametrize("use_async_close", [False, True], ids=["close", "aclose"])
def test_repeated_close_allows_unrelated_thread_with_recycled_ident(
    monkeypatch: pytest.MonkeyPatch,
    use_async_close: bool,
) -> None:
    main_thread = current_thread()
    worker_threads: list[Thread] = []
    closer_threads: list[Thread] = []
    reported_idents: list[int] = []
    close_errors: list[BaseException] = []

    def recycled_ident() -> int:
        return 1 if current_thread() is main_thread else 2

    monkeypatch.setattr(release_async, "get_ident", recycled_ident, raising=False)
    worker = SerialWorker(lambda: None)

    def capture_worker_thread() -> None:
        worker_threads.append(current_thread())
        reported_idents.append(recycled_ident())

    worker.call(capture_worker_thread)
    worker.close()

    assert len(worker_threads) == 1
    assert not worker_threads[0].is_alive()

    def close_again() -> None:
        closer_threads.append(current_thread())
        reported_idents.append(recycled_ident())
        try:
            if use_async_close:
                asyncio.run(worker.aclose())
            else:
                worker.close()
        except BaseException as error:
            close_errors.append(error)

    closer = Thread(target=close_again)
    closer.start()
    closer.join(timeout=2)

    assert not closer.is_alive()
    assert len(closer_threads) == 1
    assert closer_threads[0] is not worker_threads[0]
    assert reported_idents == [2, 2]
    assert close_errors == []


@pytest.mark.asyncio
async def test_sync_call_and_close_reject_active_loop_before_execution() -> None:
    effects: list[str] = []
    worker = SerialWorker(lambda: effects.append("finalizer"))

    with pytest.raises(RuntimeError, match="active event loop"):
        worker.call(lambda: effects.append("operation"))
    with pytest.raises(RuntimeError, match="active event loop"):
        worker.close()

    assert effects == []
    assert await worker.acall(lambda: "ok") == "ok"
    await worker.aclose()
    assert effects == ["finalizer"]
