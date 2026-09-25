from __future__ import annotations

import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from typing import Any, cast

import pytest
from tuntun_core.deploy.service_application import OwnedServiceApplication


def test_lifespan_and_calls_share_one_persistent_loop() -> None:
    events: list[str] = []
    loops: list[asyncio.AbstractEventLoop] = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        assert scope["type"] == "lifespan"
        assert await receive() == {"type": "lifespan.startup"}
        events.append("startup")
        loops.append(asyncio.get_running_loop())
        await send({"type": "lifespan.startup.complete"})
        assert await receive() == {"type": "lifespan.shutdown"}
        events.append("shutdown")
        loops.append(asyncio.get_running_loop())
        await send({"type": "lifespan.shutdown.complete"})

    async def read_loop() -> asyncio.AbstractEventLoop:
        events.append("request")
        loops.append(asyncio.get_running_loop())
        return asyncio.get_running_loop()

    owner = OwnedServiceApplication(app)
    try:
        owner.start()
        assert owner.healthy
        assert owner.call(read_loop) is owner.call(read_loop)
    finally:
        owner.stop()
    assert owner.closed and not owner.healthy
    assert events == ["startup", "request", "request", "shutdown"]
    assert all(loop is loops[0] for loop in loops)
    assert loops[0].is_closed()


async def normal_app(scope: Any, receive: Any, send: Any) -> None:
    await receive()
    scope["state"]["shared"] = []
    await send({"type": "lifespan.startup.complete"})
    await receive()
    await send({"type": "lifespan.shutdown.complete"})


@pytest.mark.parametrize(
    "mode",
    [
        "failed",
        "wrong",
        "duplicate",
        "return",
        "later_return",
        "exception",
        "base_exception",
        "cancelled",
    ],
)
def test_startup_failure_is_terminal(mode: str) -> None:
    async def app(scope: Any, receive: Any, send: Any) -> None:
        await receive()
        if mode == "failed":
            await send({"type": "lifespan.startup.failed", "message": "private"})
        elif mode == "wrong":
            await send({"type": "lifespan.shutdown.complete"})
        elif mode == "exception":
            raise ValueError("startup error")
        elif mode == "base_exception":
            raise SystemExit("startup exit")
        elif mode == "cancelled":
            raise asyncio.CancelledError()
        elif mode != "return":
            await send({"type": "lifespan.startup.complete"})
            if mode == "duplicate":
                await send({"type": "lifespan.startup.complete"})
            elif mode == "later_return":
                await asyncio.sleep(0)

    owner = OwnedServiceApplication(app)
    try:
        expected = {
            "exception": ValueError,
            "base_exception": SystemExit,
            "cancelled": asyncio.CancelledError,
        }.get(mode, RuntimeError)
        with pytest.raises(expected):
            owner.start()
        assert owner.closed and not owner.healthy
    finally:
        with suppress(BaseException):
            owner.stop()


@pytest.mark.parametrize(
    "mode", ["failed", "return", "wrong", "duplicate", "exception", "base_exception", "cancelled"]
)
def test_shutdown_failure_still_closes_loop(mode: str) -> None:
    async def app(scope: Any, receive: Any, send: Any) -> None:
        await receive()
        await send({"type": "lifespan.startup.complete"})
        await receive()
        if mode == "failed":
            await send({"type": "lifespan.shutdown.failed"})
        elif mode == "wrong":
            await send({"type": "lifespan.startup.complete"})
        elif mode == "exception":
            raise ValueError("shutdown error")
        elif mode == "base_exception":
            raise KeyboardInterrupt("shutdown interrupt")
        elif mode == "cancelled":
            raise asyncio.CancelledError()
        elif mode == "duplicate":
            await send({"type": "lifespan.shutdown.complete"})
            await send({"type": "lifespan.shutdown.complete"})

    owner = OwnedServiceApplication(app)
    owner.start()
    try:
        expected = {
            "exception": ValueError,
            "base_exception": KeyboardInterrupt,
            "cancelled": asyncio.CancelledError,
        }.get(mode, RuntimeError)
        with pytest.raises(expected):
            owner.stop()
        assert owner.closed and not owner.healthy
    finally:
        with suppress(BaseException):
            owner.stop()


@pytest.mark.parametrize(
    "error_type", [ValueError, SystemExit, KeyboardInterrupt, asyncio.CancelledError]
)
@pytest.mark.parametrize("in_factory", [True, False])
def test_request_failures_settle_caller_without_killing_loop(
    error_type: type[BaseException], in_factory: bool
) -> None:
    owner = OwnedServiceApplication(normal_app)
    error = error_type("request failed")

    async def request() -> None:
        raise error

    def factory() -> Any:
        assert threading.current_thread() is not threading.main_thread()
        if in_factory:
            raise error
        return request()

    try:
        owner.start()
        with pytest.raises(error_type) as caught:
            owner.call(factory)
        assert caught.value is error
        assert owner.healthy
    finally:
        owner.stop()


def test_state_is_loop_only_and_each_scope_gets_shallow_copy() -> None:
    owner = OwnedServiceApplication(normal_app)

    async def request() -> None:
        first = owner.scope_state()
        second = owner.scope_state()
        assert first is not second
        assert first["shared"] is second["shared"]
        first["local"] = True
        assert "local" not in owner.scope_state()

    try:
        owner.start()
        with pytest.raises(RuntimeError):
            owner.scope_state()
        owner.call(request)
    finally:
        owner.stop()


def test_blocking_reentry_and_duplicate_start_are_rejected() -> None:
    owner = OwnedServiceApplication(normal_app)

    async def request() -> None:
        for method in (owner.start, owner.stop, lambda: owner.call(request)):
            with pytest.raises(RuntimeError):
                method()

    try:
        owner.start()
        with pytest.raises(RuntimeError):
            owner.start()
        owner.call(request)
        assert owner.healthy
    finally:
        owner.stop()
    owner.stop()
    with pytest.raises(RuntimeError):
        owner.start()


def test_stop_before_start_is_terminal() -> None:
    owner = OwnedServiceApplication(normal_app)
    owner.stop()
    owner.stop()
    assert owner.closed
    with pytest.raises(RuntimeError):
        owner.start()


def test_closed_admission_never_invokes_factory() -> None:
    owner = OwnedServiceApplication(normal_app)

    def factory() -> Any:
        pytest.fail("rejected factory was invoked")

    try:
        with pytest.raises(RuntimeError):
            owner.call(factory)
        owner.start()
        owner.close_admission()
        assert not owner.healthy
        with pytest.raises(RuntimeError):
            owner.call(factory)
    finally:
        owner.stop()


def test_unexpected_lifespan_exit_closes_admission() -> None:
    exit_lifespan: asyncio.Event
    exited = threading.Event()

    async def app(scope: Any, receive: Any, send: Any) -> None:
        nonlocal exit_lifespan
        exit_lifespan = asyncio.Event()
        await receive()
        await send({"type": "lifespan.startup.complete"})
        await exit_lifespan.wait()
        exited.set()

    async def trigger_exit() -> None:
        exit_lifespan.set()
        await asyncio.sleep(0)

    owner = OwnedServiceApplication(app)
    try:
        owner.start()
        with pytest.raises(RuntimeError, match="application is not accepting requests"):
            owner.call(trigger_exit)
        assert exited.wait(2)
        assert not owner.healthy
        with pytest.raises(RuntimeError):
            owner.call(trigger_exit)
        with pytest.raises(RuntimeError):
            owner.stop()
        assert owner.closed
    finally:
        with suppress(BaseException):
            owner.stop()


def test_queued_request_rechecks_admission_before_invoking_factory() -> None:
    owner = OwnedServiceApplication(normal_app)
    blocked = threading.Event()
    unblock = threading.Event()
    submitted = threading.Event()
    factory_called = threading.Event()
    pool = ThreadPoolExecutor(max_workers=3)

    async def block_loop() -> None:
        blocked.set()
        unblock.wait()

    async def rejected_request() -> None:
        factory_called.set()

    def enqueue() -> None:
        # Observe actual queue submission without relying on a scheduling sleep.
        assert owner._loop is not None
        original = owner._loop.call_soon_threadsafe

        def tracked(callback: Any, *args: Any, **kwargs: Any) -> Any:
            result = original(callback, *args, **kwargs)
            submitted.set()
            return result

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(owner._loop, "call_soon_threadsafe", tracked)
            owner.call(rejected_request)

    try:
        owner.start()
        blocking_result = pool.submit(owner.call, block_loop)
        assert blocked.wait(2)
        queued = pool.submit(enqueue)
        assert submitted.wait(2)
        owner.close_admission()
        stopped = pool.submit(owner.stop)
        unblock.set()
        blocking_result.result(timeout=2)
        with pytest.raises((RuntimeError, asyncio.CancelledError)):
            queued.result(timeout=2)
        stopped.result(timeout=2)
        assert not factory_called.is_set()
        assert owner.closed
    finally:
        unblock.set()
        owner.stop()
        pool.shutdown(wait=True)


def test_lifespan_owned_worker_survives_calls_and_finalizes() -> None:
    worker_started = threading.Event()
    worker_closed = threading.Event()
    worker: asyncio.Task[None]

    async def background() -> None:
        worker_started.set()
        try:
            await asyncio.Event().wait()
        finally:
            worker_closed.set()

    async def app(scope: Any, receive: Any, send: Any) -> None:
        nonlocal worker
        await receive()
        worker = asyncio.create_task(background())
        await send({"type": "lifespan.startup.complete"})
        await receive()
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)
        await send({"type": "lifespan.shutdown.complete"})

    async def check_worker() -> None:
        assert worker_started.is_set()
        assert not worker.done()

    owner = OwnedServiceApplication(app)
    try:
        owner.start()
        owner.call(check_worker)
        owner.call(check_worker)
    finally:
        owner.stop()
    assert worker_closed.is_set()


def test_loop_acquisition_failure_remains_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    owner = OwnedServiceApplication(normal_app)

    def fail() -> Any:
        raise OSError("loop acquisition")

    monkeypatch.setattr(asyncio, "new_event_loop", fail)
    with pytest.raises(OSError, match="loop acquisition"):
        owner.start()
    assert owner.closed
    owner.stop()


def test_thread_start_failure_closes_acquired_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    owner = OwnedServiceApplication(normal_app)

    def fail(thread: threading.Thread) -> None:
        raise OSError("thread start")

    monkeypatch.setattr(threading.Thread, "start", fail)
    with pytest.raises(OSError, match="thread start"):
        owner.start()
    assert owner.closed
    assert owner._loop is not None and owner._loop.is_closed()
    owner.stop()


def test_interrupted_thread_start_before_identity_retains_native_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    primary = KeyboardInterrupt("interrupted bootstrap wait")
    bootstrap_entered = threading.Event()
    release_bootstrap = threading.Event()
    cleanup_entered = threading.Event()
    returned = threading.Event()
    native_returned = threading.Event()
    thread_errors: list[threading.ExceptHookArgs] = []
    errors: list[BaseException] = []
    owner = OwnedServiceApplication(normal_app)
    original_start = threading.Thread.start
    original_set_ident = cast(Any, threading.Thread)._set_ident
    original_stop = owner.stop
    original_run = owner._run

    def run() -> None:
        try:
            original_run()
        finally:
            native_returned.set()

    def set_ident(thread: threading.Thread) -> None:
        if thread.name == "tuntun-service-application":
            bootstrap_entered.set()
            release_bootstrap.wait()
        original_set_ident(thread)

    def start(thread: threading.Thread) -> None:
        if thread.name == "tuntun-service-application":

            def interrupt_wait(timeout: float | None = None) -> bool:
                assert bootstrap_entered.wait(2)
                raise primary

            monkeypatch.setattr(cast(Any, thread)._started, "wait", interrupt_wait)
        original_start(thread)

    def stop() -> None:
        cleanup_entered.set()
        original_stop()

    def run_start() -> None:
        try:
            owner.start()
        except BaseException as error:
            errors.append(error)
        finally:
            returned.set()
            cleanup_entered.set()

    monkeypatch.setattr(threading.Thread, "_set_ident", set_ident)
    monkeypatch.setattr(threading.Thread, "start", start)
    monkeypatch.setattr(threading, "excepthook", thread_errors.append)
    monkeypatch.setattr(owner, "stop", stop)
    monkeypatch.setattr(owner, "_run", run)
    caller = threading.Thread(target=run_start)
    caller.start()
    try:
        assert cleanup_entered.wait(2)
        assert owner._thread is not None and owner._thread.ident is None
        assert not owner.closed
        assert owner._loop is not None and not owner._loop.is_closed()
        assert not returned.is_set()
    finally:
        release_bootstrap.set()
        caller.join(2)
        with suppress(BaseException):
            original_stop()
        if owner._thread is not None:
            assert native_returned.wait(2)
            owner._thread.join(2)
    assert not caller.is_alive()
    assert errors == [primary]
    assert thread_errors == []
    assert owner.closed and not owner.healthy
    assert owner._thread is not None and not owner._thread.is_alive()


def test_native_thread_acquisition_failure_closes_unowned_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = OwnedServiceApplication(normal_app)
    primary = RuntimeError("native thread acquisition failed")

    def fail(*args: Any, **kwargs: Any) -> Any:
        raise primary

    monkeypatch.setattr(threading, "_start_new_thread", fail)
    try:
        with pytest.raises(RuntimeError) as caught:
            owner.start()
        assert caught.value is primary
        assert owner.closed
        assert owner._thread not in threading.enumerate()
        assert owner._loop is not None and owner._loop.is_closed()
    finally:
        owner.stop()


def test_admitted_request_cannot_complete_successfully_after_lifespan_failure() -> None:
    crash = asyncio.Event()
    failed = asyncio.Event()
    primary = ValueError("lifespan failure")

    async def app(scope: Any, receive: Any, send: Any) -> None:
        await receive()
        await send({"type": "lifespan.startup.complete"})
        await crash.wait()
        raise primary

    owner = OwnedServiceApplication(app)

    async def request() -> str:
        assert owner._lifespan is not None
        owner._lifespan.add_done_callback(lambda task: failed.set())
        crash.set()
        await failed.wait()
        assert not owner.healthy
        return "stale success"

    try:
        owner.start()
        with pytest.raises(RuntimeError, match="application is not accepting requests"):
            owner.call(request)
    finally:
        with pytest.raises(ValueError) as caught:
            owner.stop()
        assert caught.value is primary


@pytest.mark.parametrize("cleanup_fails", [False, True])
def test_thread_start_failure_after_lifespan_entry_drains_owned_thread(
    monkeypatch: pytest.MonkeyPatch, cleanup_fails: bool
) -> None:
    primary = RuntimeError("injected failure after actual thread start")
    startup_entered = threading.Event()
    cleanup_complete = threading.Event()
    thread_errors: list[threading.ExceptHookArgs] = []
    original_start = threading.Thread.start

    async def app(scope: Any, receive: Any, send: Any) -> None:
        await receive()
        try:
            await send({"type": "lifespan.startup.complete"})
            startup_entered.set()
            await receive()
            await send({"type": "lifespan.shutdown.complete"})
        finally:
            cleanup_complete.set()
            if cleanup_fails:
                raise OSError("private cleanup detail")

    def start_then_fail(thread: threading.Thread) -> None:
        original_start(thread)
        assert startup_entered.wait(2)
        raise primary

    monkeypatch.setattr(threading.Thread, "start", start_then_fail)
    monkeypatch.setattr(threading, "excepthook", thread_errors.append)
    owner = OwnedServiceApplication(app)
    try:
        with pytest.raises(RuntimeError) as caught:
            owner.start()
        assert caught.value is primary
        closed_at_return = owner.closed
        cleanup_at_return = cleanup_complete.is_set()
    finally:
        with suppress(BaseException):
            owner.stop()
    assert thread_errors == []
    assert closed_at_return and cleanup_at_return
    assert owner.closed and not owner.healthy
    assert owner._thread is not None and not owner._thread.is_alive()
    assert owner._loop is not None and owner._loop.is_closed()
    if cleanup_fails:
        notes = getattr(primary, "__notes__", [])
        assert any("lifespan invocation: OSError" in note for note in notes)
        assert all("private cleanup detail" not in note for note in notes)


def test_thread_start_failure_before_target_initialization_retains_ownership(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    primary = RuntimeError("injected failure before target initialization")
    target_entered = threading.Event()
    allow_loop = threading.Event()
    finalized = threading.Event()
    thread_errors: list[threading.ExceptHookArgs] = []
    owner = OwnedServiceApplication(normal_app)
    loop = asyncio.new_event_loop()
    original_run = owner._run
    original_start = threading.Thread.start
    original_submit = loop.call_soon_threadsafe
    original_shutdown = loop.shutdown_default_executor

    def delayed_run() -> None:
        target_entered.set()
        allow_loop.wait()
        original_run()

    def start_then_fail(thread: threading.Thread) -> None:
        original_start(thread)
        assert target_entered.wait(2)
        assert not loop.is_running()
        raise primary

    def submit(callback: Any, *args: Any, **kwargs: Any) -> Any:
        handle = original_submit(callback, *args, **kwargs)
        allow_loop.set()
        return handle

    async def finish_executor() -> None:
        await original_shutdown()
        finalized.set()

    monkeypatch.setattr(owner, "_run", delayed_run)
    monkeypatch.setattr(asyncio, "new_event_loop", lambda: loop)
    monkeypatch.setattr(threading.Thread, "start", start_then_fail)
    monkeypatch.setattr(threading, "excepthook", thread_errors.append)
    monkeypatch.setattr(loop, "call_soon_threadsafe", submit)
    monkeypatch.setattr(loop, "shutdown_default_executor", finish_executor)
    try:
        with pytest.raises(RuntimeError) as caught:
            owner.start()
        assert caught.value is primary
        closed_at_return = owner.closed
        finalized_at_return = finalized.is_set()
    finally:
        allow_loop.set()
        with suppress(BaseException):
            owner.stop()
    assert thread_errors == []
    assert closed_at_return and finalized_at_return
    assert owner.closed and not owner.healthy
    assert owner._thread is not None and not owner._thread.is_alive()
    assert loop.is_closed()


def test_stop_queued_before_loop_initialization_is_owned(monkeypatch: pytest.MonkeyPatch) -> None:
    owner = OwnedServiceApplication(normal_app)
    thread_entered = threading.Event()
    allow_loop = threading.Event()
    stop_queued = threading.Event()
    callback_errors: list[dict[str, Any]] = []
    original_run = owner._run

    def delayed_run() -> None:
        thread_entered.set()
        allow_loop.wait()
        original_run()

    monkeypatch.setattr(owner, "_run", delayed_run)
    pool = ThreadPoolExecutor(max_workers=2)
    try:
        started = pool.submit(owner.start)
        assert thread_entered.wait(2)
        assert owner._loop is not None
        owner._loop.set_exception_handler(lambda loop, context: callback_errors.append(context))
        original_submit = owner._loop.call_soon_threadsafe

        def submit(callback: Any, *args: Any, **kwargs: Any) -> Any:
            handle = original_submit(callback, *args, **kwargs)
            stop_queued.set()
            return handle

        monkeypatch.setattr(owner._loop, "call_soon_threadsafe", submit)
        stopped = pool.submit(owner.stop)
        assert stop_queued.wait(2)
        allow_loop.set()
        with pytest.raises(RuntimeError):
            started.result(timeout=2)
        with pytest.raises(RuntimeError):
            stopped.result(timeout=2)
        assert owner.closed
        assert callback_errors == []
    finally:
        allow_loop.set()
        with suppress(BaseException):
            owner.stop()
        pool.shutdown(wait=True)


def test_request_task_creation_failure_settles_waiter(monkeypatch: pytest.MonkeyPatch) -> None:
    owner = OwnedServiceApplication(normal_app)
    failed = threading.Event()
    original_create_task = asyncio.create_task

    def create_task(coro: Any, **kwargs: Any) -> Any:
        if coro.cr_code.co_name == "_request":
            failed.set()
            raise ValueError("task construction failed")
        return original_create_task(coro, **kwargs)

    async def request() -> None:
        pytest.fail("factory should not run")

    pool = ThreadPoolExecutor(max_workers=1)
    try:
        owner.start()
        monkeypatch.setattr(asyncio, "create_task", create_task)
        result = pool.submit(owner.call, request)
        assert failed.wait(2)
        with pytest.raises(ValueError, match="task construction failed"):
            result.result(timeout=1)
    finally:
        monkeypatch.undo()
        owner.stop()
        pool.shutdown(wait=True)


def test_loop_close_failure_does_not_strand_waiters(monkeypatch: pytest.MonkeyPatch) -> None:
    owner = OwnedServiceApplication(normal_app)
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        owner.start()
        assert owner._loop is not None
        close = owner._loop.close

        def fail_after_close() -> None:
            close()
            raise OSError("loop close failed")

        monkeypatch.setattr(owner._loop, "close", fail_after_close)
        stopped = pool.submit(owner.stop)
        with pytest.raises(OSError, match="loop close failed"):
            stopped.result(timeout=1)
        assert owner.closed
    finally:
        monkeypatch.undo()
        # A broken implementation strands stop; unblock it only for test cleanup.
        if not owner._finished.done():
            owner._finished.set_result(None)
        with suppress(BaseException):
            owner.stop()
        pool.shutdown(wait=True)


def test_stop_during_startup_does_not_cancel_lifespan_finalizer_twice() -> None:
    startup_entered = threading.Event()
    cleanup_entered = threading.Event()
    release = threading.Event()
    interrupted = threading.Event()
    owner: OwnedServiceApplication

    async def app(scope: Any, receive: Any, send: Any) -> None:
        await receive()
        startup_entered.set()
        try:
            await asyncio.Event().wait()
        finally:
            cleanup_entered.set()
            try:
                await asyncio.to_thread(release.wait)
            except asyncio.CancelledError:
                interrupted.set()
                raise

    owner = OwnedServiceApplication(app)
    pool = ThreadPoolExecutor(max_workers=2)
    try:
        started = pool.submit(owner.start)
        assert startup_entered.wait(2)
        stopped = pool.submit(owner.stop)
        assert cleanup_entered.wait(2)
        # Queue a loop barrier after the cleanup driver, then release from that
        # callback; this deterministically gives any second cancellation a turn.
        assert owner._loop is not None
        loop = owner._loop
        loop.call_soon_threadsafe(lambda: loop.call_soon(release.set))
        with pytest.raises(RuntimeError):
            stopped.result(timeout=2)
        with pytest.raises(RuntimeError):
            started.result(timeout=2)
        assert not interrupted.is_set()
        assert owner.closed
    finally:
        release.set()
        with suppress(BaseException):
            owner.stop()
        pool.shutdown(wait=True)


def test_finalization_closes_async_generator_and_default_executor() -> None:
    generator_closed = threading.Event()
    executor_thread: threading.Thread
    generator: Any

    async def values() -> Any:
        try:
            yield "value"
        finally:
            generator_closed.set()

    async def request() -> None:
        nonlocal generator, executor_thread
        generator = values()
        assert await anext(generator) == "value"
        executor_thread = await asyncio.to_thread(threading.current_thread)

    owner = OwnedServiceApplication(normal_app)
    try:
        owner.start()
        owner.call(request)
        assert not generator_closed.is_set()
        assert executor_thread.is_alive()
    finally:
        owner.stop()
    assert generator_closed.is_set()
    assert not executor_thread.is_alive()


@pytest.mark.parametrize("phase", ["startup", "shutdown"])
@pytest.mark.parametrize("error_type", [ValueError, SystemExit])
def test_failed_message_preserves_application_exception_and_cleanup(
    phase: str, error_type: type[BaseException]
) -> None:
    error = error_type("original application failure")
    cleanup: list[str] = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        await receive()
        if phase == "shutdown":
            await send({"type": "lifespan.startup.complete"})
            await receive()
        try:
            raise error
        except BaseException:
            await send({"type": f"lifespan.{phase}.failed", "message": "private details"})
            await asyncio.sleep(0)
            cleanup.append("application cleanup finished")
            raise

    owner = OwnedServiceApplication(app)
    try:
        if phase == "shutdown":
            owner.start()
        with pytest.raises(error_type) as caught:
            if phase == "startup":
                owner.start()
            else:
                owner.stop()
        assert caught.value is error
        assert cleanup == ["application cleanup finished"]
        assert owner.closed
    finally:
        with suppress(BaseException):
            owner.stop()


def test_async_generator_shutdown_failure_still_attempts_executor_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = OwnedServiceApplication(normal_app)
    executor_shutdown = threading.Event()

    async def fail_generators() -> None:
        raise ValueError("generator finalization failed")

    async def finish_executor() -> None:
        executor_shutdown.set()

    try:
        owner.start()
        assert owner._loop is not None
        monkeypatch.setattr(owner._loop, "shutdown_asyncgens", fail_generators)
        monkeypatch.setattr(owner._loop, "shutdown_default_executor", finish_executor)
        with pytest.raises(ValueError, match="generator finalization failed"):
            owner.stop()
        assert executor_shutdown.is_set()
        assert owner.closed
    finally:
        with suppress(BaseException):
            owner.stop()


def test_startup_primary_retains_distinct_cleanup_failure_diagnostics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    primary = ValueError("private startup detail")
    cleanup_stages: list[str] = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        await receive()
        raise primary

    loop = asyncio.new_event_loop()

    async def fail_generators() -> None:
        cleanup_stages.append("async generators")
        raise OSError("private generator detail")

    async def fail_executor() -> None:
        cleanup_stages.append("default executor")
        raise RuntimeError("private executor detail")

    monkeypatch.setattr(loop, "shutdown_asyncgens", fail_generators)
    monkeypatch.setattr(loop, "shutdown_default_executor", fail_executor)
    monkeypatch.setattr(asyncio, "new_event_loop", lambda: loop)
    owner = OwnedServiceApplication(app)

    try:
        with pytest.raises(ValueError) as caught:
            owner.start()
        assert caught.value is primary
        assert cleanup_stages == ["async generators", "default executor"]
        assert getattr(primary, "__notes__", []) == [
            "secondary application failure 1 during async-generator shutdown: OSError",
            "secondary application failure 2 during default-executor shutdown: RuntimeError",
        ]
        assert owner.closed
    finally:
        with suppress(BaseException):
            owner.stop()


def test_concurrent_stop_waits_for_actual_request_finalizer_once() -> None:
    request_started = threading.Event()
    cleanup_started = threading.Event()
    release_cleanup = threading.Event()
    shutdown = threading.Event()
    events: list[str] = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        await receive()
        await send({"type": "lifespan.startup.complete"})
        await receive()
        events.append("shutdown")
        shutdown.set()
        await send({"type": "lifespan.shutdown.complete"})

    async def request() -> None:
        request_started.set()
        try:
            await asyncio.Event().wait()
        finally:
            events.append("cleanup-start")
            cleanup_started.set()
            await asyncio.to_thread(release_cleanup.wait)
            events.append("cleanup-end")

    owner = OwnedServiceApplication(app)
    pool = ThreadPoolExecutor(max_workers=3)
    try:
        owner.start()
        request_result = pool.submit(owner.call, request)
        assert request_started.wait(2)
        stop_one = pool.submit(owner.stop)
        assert cleanup_started.wait(2)
        stop_two = pool.submit(owner.stop)
        assert not owner.closed
        assert not shutdown.is_set()
        assert not request_result.done()
        release_cleanup.set()
        stop_one.result(timeout=2)
        stop_two.result(timeout=2)
        with pytest.raises(asyncio.CancelledError):
            request_result.result(timeout=2)
        assert events == ["cleanup-start", "cleanup-end", "shutdown"]
        assert owner.closed
    finally:
        release_cleanup.set()
        owner.stop()
        pool.shutdown(wait=True)


def test_shutdown_complete_waits_for_application_return() -> None:
    complete = threading.Event()
    release = threading.Event()

    async def app(scope: Any, receive: Any, send: Any) -> None:
        await receive()
        await send({"type": "lifespan.startup.complete"})
        await receive()
        await send({"type": "lifespan.shutdown.complete"})
        complete.set()
        await asyncio.to_thread(release.wait)

    owner = OwnedServiceApplication(app)
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        owner.start()
        stopped = pool.submit(owner.stop)
        assert complete.wait(2)
        assert not stopped.done() and not owner.closed
        release.set()
        stopped.result(timeout=2)
        assert owner.closed
    finally:
        release.set()
        owner.stop()
        pool.shutdown(wait=True)
