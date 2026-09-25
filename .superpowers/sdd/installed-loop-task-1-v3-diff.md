# Installed loop incremental review task-1-v3

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/deploy/service_application.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/apps/core/src/tuntun_core/deploy/service_application.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/deploy/service_application.py
index e69de29..6b7a040 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/apps/core/src/tuntun_core/deploy/service_application.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/deploy/service_application.py
@@ -0,0 +1,350 @@
+"""Thread-owned, persistent ASGI application lifetime for the installed service."""
+
+from __future__ import annotations
+
+import asyncio
+import threading
+from collections.abc import Callable, Coroutine
+from concurrent.futures import Future
+from typing import Any, TypeVar
+
+T = TypeVar("T")
+_MAX_SECONDARY_FAILURE_DIAGNOSTICS = 8
+
+
+class OwnedServiceApplication:
+    """Own one loop, strict lifespan, and all synchronously submitted requests.
+
+    Shutdown waits for cooperative application cleanup without a timeout. Arbitrary
+    detached application tasks are not a supported substitute for lifespan ownership.
+    """
+
+    def __init__(self, app: Any) -> None:
+        self._app = app
+        self._lock = threading.Lock()
+        self._thread: threading.Thread | None = None
+        self._loop: asyncio.AbstractEventLoop | None = None
+        self._started = False
+        self._stopping = False
+        self._admitting = False
+        self._finalized = False
+        self._failure: BaseException | None = None
+        self._diagnostic_failures: list[BaseException] = []
+        self._startup: Future[None] = Future()
+        self._finished: Future[None] = Future()
+        self._waiters: set[Future[Any]] = set()
+        self._requests: dict[asyncio.Task[Any], Future[Any]] = {}
+        self._lifespan: asyncio.Task[None] | None = None
+        self._lifespan_cancelled = False
+        self._state: dict[str, Any] = {}
+        self._phase = "new"
+        self._messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
+        self._changed = asyncio.Event()
+        self._failed = asyncio.Event()
+        self._stop_requested = asyncio.Event()
+
+    def _reject_loop_reentry(self) -> None:
+        if threading.current_thread() is self._thread:
+            raise RuntimeError("blocking application API cannot run on its owned loop")
+
+    def start(self) -> None:
+        self._reject_loop_reentry()
+        start_error: BaseException | None = None
+        with self._lock:
+            if self._started or self._stopping:
+                raise RuntimeError("application start is single-use")
+            self._started = True
+            try:
+                self._loop = asyncio.new_event_loop()
+                self._thread = threading.Thread(target=self._run, name="tuntun-service-application")
+                self._thread.start()
+            except BaseException as primary:
+                if self._thread is not None and self._thread.ident is not None:
+                    # Thread.start can raise after bootstrap has started the target.
+                    # That thread owns finalization even before its loop is running.
+                    self._failure = start_error = primary
+                else:
+                    try:
+                        if self._loop is not None:
+                            self._loop.close()
+                    except BaseException as cleanup:
+                        primary.add_note(f"application loop close failed: {type(cleanup).__name__}")
+                    finally:
+                        self._finalized = self._loop is None or self._loop.is_closed()
+                        self._finished.set_result(None)
+                    raise
+        try:
+            if start_error is not None:
+                raise start_error
+            self._startup.result()
+        except BaseException as primary:
+            try:
+                self.stop()
+            except BaseException as cleanup:
+                if cleanup is not primary:
+                    primary.add_note(f"application cleanup failed: {type(cleanup).__name__}")
+            raise
+
+    def call(self, factory: Callable[[], Coroutine[Any, Any, T]]) -> T:
+        self._reject_loop_reentry()
+        waiter: Future[T] = Future()
+        with self._lock:
+            if not self._admitting or self._loop is None:
+                raise RuntimeError("application is not accepting requests")
+            self._waiters.add(waiter)
+            # Registration and admission closure are serialized by this same lock.
+            try:
+                self._loop.call_soon_threadsafe(self._submit, factory, waiter)
+            except BaseException:
+                self._waiters.remove(waiter)
+                raise
+        return waiter.result()
+
+    def close_admission(self) -> None:
+        with self._lock:
+            self._admitting = False
+
+    def stop(self) -> None:
+        self._reject_loop_reentry()
+        with self._lock:
+            self._admitting = False
+            if not self._stopping:
+                self._stopping = True
+                if not self._started:
+                    self._finalized = True
+                    self._finished.set_result(None)
+                elif not self._finished.done():
+                    assert self._loop is not None
+                    self._loop.call_soon_threadsafe(self._request_stop)
+            thread = self._thread
+        self._finished.result()
+        if thread is not None and thread.ident is not None:
+            thread.join()
+        if self._failure is not None:
+            raise self._failure
+
+    @property
+    def healthy(self) -> bool:
+        with self._lock:
+            return self._admitting and self._failure is None
+
+    @property
+    def closed(self) -> bool:
+        with self._lock:
+            return self._finalized and (self._thread is None or not self._thread.is_alive())
+
+    def scope_state(self) -> dict[str, Any]:
+        if threading.current_thread() is not self._thread:
+            raise RuntimeError("lifespan state is only available on the owned loop")
+        return self._state.copy()
+
+    def _fail(self, error: BaseException, *, stage: str) -> None:
+        with self._lock:
+            self._admitting = False
+            if self._failure is None:
+                self._failure = error
+            elif (
+                error is not self._failure
+                and len(self._diagnostic_failures) < _MAX_SECONDARY_FAILURE_DIAGNOSTICS
+                and not any(recorded is error for recorded in self._diagnostic_failures)
+            ):
+                self._diagnostic_failures.append(error)
+                self._failure.add_note(
+                    "secondary application failure "
+                    f"{len(self._diagnostic_failures)} during {stage}: {type(error).__name__}"
+                )
+        self._failed.set()
+        self._changed.set()
+
+    def _request_stop(self) -> None:
+        self._stop_requested.set()
+        if self._phase == "startup" and self._lifespan is not None:
+            if self._failure is None:
+                self._fail(RuntimeError("application stopped during startup"), stage="startup stop")
+            self._cancel_lifespan()
+
+    def _cancel_lifespan(self) -> None:
+        if not self._lifespan_cancelled and self._lifespan is not None:
+            self._lifespan_cancelled = True
+            self._lifespan.cancel()
+
+    def _submit(self, factory: Callable[[], Coroutine[Any, Any, Any]], waiter: Future[Any]) -> None:
+        coroutine = self._request(factory)
+        try:
+            task = asyncio.create_task(coroutine)
+        except BaseException as error:
+            coroutine.close()
+            with self._lock:
+                self._waiters.remove(waiter)
+            waiter.set_exception(error)
+            return
+        self._requests[task] = waiter
+        task.add_done_callback(self._request_done)
+
+    async def _request(self, factory: Callable[[], Coroutine[Any, Any, Any]]) -> tuple[Any, Any]:
+        try:
+            with self._lock:
+                admitted = self._admitting
+            if not admitted or self._lifespan is None or self._lifespan.done():
+                raise RuntimeError("application is not accepting requests")
+            return await factory(), None
+        except BaseException as error:
+            # SystemExit/KeyboardInterrupt must never escape an asyncio task step.
+            return None, error
+
+    def _request_done(self, task: asyncio.Task[Any]) -> None:
+        waiter = self._requests.pop(task)
+        try:
+            result, error = task.result()
+        except BaseException as cancelled_before_execution:
+            result, error = None, cancelled_before_execution
+        with self._lock:
+            self._waiters.remove(waiter)
+        if error is None:
+            waiter.set_result(result)
+        else:
+            waiter.set_exception(error)
+
+    async def _send(self, message: dict[str, Any]) -> None:
+        event = message.get("type")
+        if self._phase == "startup" and event == "lifespan.startup.complete":
+            self._phase = "running"
+            self._changed.set()
+        elif self._phase == "shutdown" and event == "lifespan.shutdown.complete":
+            self._phase = "complete"
+        elif self._phase in {"startup", "shutdown"} and event == f"lifespan.{self._phase}.failed":
+            # Frameworks send this valid failure message before re-raising the
+            # original exception. Let their cleanup finish and preserve that cause.
+            self._phase = f"{self._phase}_failed"
+            self._changed.set()
+        else:
+            error = RuntimeError("invalid ASGI lifespan transition")
+            self._fail(error, stage="lifespan protocol")
+            raise error
+
+    async def _invoke_lifespan(self) -> None:
+        try:
+            await self._app(
+                {
+                    "type": "lifespan",
+                    "asgi": {"version": "3.0", "spec_version": "2.0"},
+                    "state": self._state,
+                },
+                self._messages.get,
+                self._send,
+            )
+            if self._phase != "complete":
+                self._fail(
+                    RuntimeError("ASGI lifespan returned before shutdown completion"),
+                    stage="lifespan invocation",
+                )
+        except BaseException as error:
+            self._fail(error, stage="lifespan invocation")
+        finally:
+            self._changed.set()
+
+    async def _serve(self) -> None:
+        self._phase = "startup"
+        self._lifespan = asyncio.create_task(self._invoke_lifespan())
+        self._messages.put_nowait({"type": "lifespan.startup"})
+        try:
+            if self._stop_requested.is_set():
+                raise RuntimeError("application stopped during startup")
+            await self._changed.wait()
+            # Let an application returning just after startup-complete become terminal.
+            await asyncio.sleep(0)
+            if self._phase == "startup_failed":
+                await self._lifespan
+            if self._failure is not None:
+                raise self._failure
+            if self._phase != "running" or self._lifespan.done():
+                raise RuntimeError("ASGI lifespan is not alive after startup")
+            with self._lock:
+                if self._stopping:
+                    raise RuntimeError("application stopped during startup")
+                self._admitting = True
+            self._startup.set_result(None)
+            await self._stop_requested.wait()
+        except BaseException as error:
+            self._fail(error, stage="application service")
+        finally:
+            self.close_admission()
+            # Submissions queued before closure run before this next loop turn.
+            await asyncio.sleep(0)
+            requests = list(self._requests)
+            for request in requests:
+                request.cancel()
+            if requests:
+                await asyncio.gather(*requests, return_exceptions=True)
+            await self._finish_lifespan()
+            if not self._startup.done():
+                self._startup.set_exception(self._failure or RuntimeError("startup failed"))
+
+    async def _finish_lifespan(self) -> None:
+        assert self._lifespan is not None
+        if not self._lifespan.done():
+            if self._failure is not None:
+                self._cancel_lifespan()
+            else:
+                self._phase = "shutdown"
+                self._messages.put_nowait({"type": "lifespan.shutdown"})
+                failed = asyncio.create_task(self._failed.wait())
+                try:
+                    await asyncio.wait(
+                        (self._lifespan, failed), return_when=asyncio.FIRST_COMPLETED
+                    )
+                    if self._failure is not None and not self._lifespan.done():
+                        self._cancel_lifespan()
+                finally:
+                    failed.cancel()
+                    await asyncio.gather(failed, return_exceptions=True)
+            await self._lifespan
+
+    async def _finalize(self) -> None:
+        remaining = asyncio.all_tasks() - {asyncio.current_task()}
+        for task in remaining:
+            task.cancel()
+        if remaining:
+            await asyncio.gather(*remaining, return_exceptions=True)
+        assert self._loop is not None
+        cleanups = (
+            ("async-generator shutdown", self._loop.shutdown_asyncgens),
+            ("default-executor shutdown", self._loop.shutdown_default_executor),
+        )
+        for stage, cleanup in cleanups:
+            try:
+                await cleanup()
+            except BaseException as error:
+                self._fail(error, stage=stage)
+
+    def _run(self) -> None:
+        assert self._loop is not None
+        asyncio.set_event_loop(self._loop)
+        try:
+            self._loop.run_until_complete(self._serve())
+        except BaseException as error:
+            self._fail(error, stage="service loop")
+        finally:
+            try:
+                self._loop.run_until_complete(self._finalize())
+            except BaseException as error:
+                self._fail(error, stage="loop finalization")
+            finally:
+                try:
+                    self._loop.close()
+                except BaseException as error:
+                    self._fail(error, stage="loop close")
+                finally:
+                    asyncio.set_event_loop(None)
+                with self._lock:
+                    self._admitting = False
+                    self._finalized = self._loop.is_closed()
+                    waiters = tuple(self._waiters)
+                    self._waiters.clear()
+                failure = self._failure or RuntimeError("application loop closed")
+                for waiter in waiters:
+                    if not waiter.done():
+                        waiter.set_exception(failure)
+                if not self._startup.done():
+                    self._startup.set_exception(failure)
+                self._finished.set_result(None)

## tests/unit/deploy/test_service_application.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/tests/unit/deploy/test_service_application.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/deploy/test_service_application.py
index e69de29..f1e40c9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/installed-loop-review-before/tests/unit/deploy/test_service_application.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/deploy/test_service_application.py
@@ -0,0 +1,842 @@
+from __future__ import annotations
+
+import asyncio
+import threading
+from concurrent.futures import ThreadPoolExecutor
+from contextlib import suppress
+from typing import Any
+
+import pytest
+from tuntun_core.deploy.service_application import OwnedServiceApplication
+
+
+def test_lifespan_and_calls_share_one_persistent_loop() -> None:
+    events: list[str] = []
+    loops: list[asyncio.AbstractEventLoop] = []
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        assert scope["type"] == "lifespan"
+        assert await receive() == {"type": "lifespan.startup"}
+        events.append("startup")
+        loops.append(asyncio.get_running_loop())
+        await send({"type": "lifespan.startup.complete"})
+        assert await receive() == {"type": "lifespan.shutdown"}
+        events.append("shutdown")
+        loops.append(asyncio.get_running_loop())
+        await send({"type": "lifespan.shutdown.complete"})
+
+    async def read_loop() -> asyncio.AbstractEventLoop:
+        events.append("request")
+        loops.append(asyncio.get_running_loop())
+        return asyncio.get_running_loop()
+
+    owner = OwnedServiceApplication(app)
+    try:
+        owner.start()
+        assert owner.healthy
+        assert owner.call(read_loop) is owner.call(read_loop)
+    finally:
+        owner.stop()
+    assert owner.closed and not owner.healthy
+    assert events == ["startup", "request", "request", "shutdown"]
+    assert all(loop is loops[0] for loop in loops)
+    assert loops[0].is_closed()
+
+
+async def normal_app(scope: Any, receive: Any, send: Any) -> None:
+    await receive()
+    scope["state"]["shared"] = []
+    await send({"type": "lifespan.startup.complete"})
+    await receive()
+    await send({"type": "lifespan.shutdown.complete"})
+
+
+@pytest.mark.parametrize(
+    "mode",
+    [
+        "failed",
+        "wrong",
+        "duplicate",
+        "return",
+        "later_return",
+        "exception",
+        "base_exception",
+        "cancelled",
+    ],
+)
+def test_startup_failure_is_terminal(mode: str) -> None:
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        if mode == "failed":
+            await send({"type": "lifespan.startup.failed", "message": "private"})
+        elif mode == "wrong":
+            await send({"type": "lifespan.shutdown.complete"})
+        elif mode == "exception":
+            raise ValueError("startup error")
+        elif mode == "base_exception":
+            raise SystemExit("startup exit")
+        elif mode == "cancelled":
+            raise asyncio.CancelledError()
+        elif mode != "return":
+            await send({"type": "lifespan.startup.complete"})
+            if mode == "duplicate":
+                await send({"type": "lifespan.startup.complete"})
+            elif mode == "later_return":
+                await asyncio.sleep(0)
+
+    owner = OwnedServiceApplication(app)
+    try:
+        expected = {
+            "exception": ValueError,
+            "base_exception": SystemExit,
+            "cancelled": asyncio.CancelledError,
+        }.get(mode, RuntimeError)
+        with pytest.raises(expected):
+            owner.start()
+        assert owner.closed and not owner.healthy
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+@pytest.mark.parametrize(
+    "mode", ["failed", "return", "wrong", "duplicate", "exception", "base_exception", "cancelled"]
+)
+def test_shutdown_failure_still_closes_loop(mode: str) -> None:
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        await send({"type": "lifespan.startup.complete"})
+        await receive()
+        if mode == "failed":
+            await send({"type": "lifespan.shutdown.failed"})
+        elif mode == "wrong":
+            await send({"type": "lifespan.startup.complete"})
+        elif mode == "exception":
+            raise ValueError("shutdown error")
+        elif mode == "base_exception":
+            raise KeyboardInterrupt("shutdown interrupt")
+        elif mode == "cancelled":
+            raise asyncio.CancelledError()
+        elif mode == "duplicate":
+            await send({"type": "lifespan.shutdown.complete"})
+            await send({"type": "lifespan.shutdown.complete"})
+
+    owner = OwnedServiceApplication(app)
+    owner.start()
+    try:
+        expected = {
+            "exception": ValueError,
+            "base_exception": KeyboardInterrupt,
+            "cancelled": asyncio.CancelledError,
+        }.get(mode, RuntimeError)
+        with pytest.raises(expected):
+            owner.stop()
+        assert owner.closed and not owner.healthy
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+@pytest.mark.parametrize(
+    "error_type", [ValueError, SystemExit, KeyboardInterrupt, asyncio.CancelledError]
+)
+@pytest.mark.parametrize("in_factory", [True, False])
+def test_request_failures_settle_caller_without_killing_loop(
+    error_type: type[BaseException], in_factory: bool
+) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    error = error_type("request failed")
+
+    async def request() -> None:
+        raise error
+
+    def factory() -> Any:
+        assert threading.current_thread() is not threading.main_thread()
+        if in_factory:
+            raise error
+        return request()
+
+    try:
+        owner.start()
+        with pytest.raises(error_type) as caught:
+            owner.call(factory)
+        assert caught.value is error
+        assert owner.healthy
+    finally:
+        owner.stop()
+
+
+def test_state_is_loop_only_and_each_scope_gets_shallow_copy() -> None:
+    owner = OwnedServiceApplication(normal_app)
+
+    async def request() -> None:
+        first = owner.scope_state()
+        second = owner.scope_state()
+        assert first is not second
+        assert first["shared"] is second["shared"]
+        first["local"] = True
+        assert "local" not in owner.scope_state()
+
+    try:
+        owner.start()
+        with pytest.raises(RuntimeError):
+            owner.scope_state()
+        owner.call(request)
+    finally:
+        owner.stop()
+
+
+def test_blocking_reentry_and_duplicate_start_are_rejected() -> None:
+    owner = OwnedServiceApplication(normal_app)
+
+    async def request() -> None:
+        for method in (owner.start, owner.stop, lambda: owner.call(request)):
+            with pytest.raises(RuntimeError):
+                method()
+
+    try:
+        owner.start()
+        with pytest.raises(RuntimeError):
+            owner.start()
+        owner.call(request)
+        assert owner.healthy
+    finally:
+        owner.stop()
+    owner.stop()
+    with pytest.raises(RuntimeError):
+        owner.start()
+
+
+def test_stop_before_start_is_terminal() -> None:
+    owner = OwnedServiceApplication(normal_app)
+    owner.stop()
+    owner.stop()
+    assert owner.closed
+    with pytest.raises(RuntimeError):
+        owner.start()
+
+
+def test_closed_admission_never_invokes_factory() -> None:
+    owner = OwnedServiceApplication(normal_app)
+
+    def factory() -> Any:
+        pytest.fail("rejected factory was invoked")
+
+    try:
+        with pytest.raises(RuntimeError):
+            owner.call(factory)
+        owner.start()
+        owner.close_admission()
+        assert not owner.healthy
+        with pytest.raises(RuntimeError):
+            owner.call(factory)
+    finally:
+        owner.stop()
+
+
+def test_unexpected_lifespan_exit_closes_admission() -> None:
+    exit_lifespan: asyncio.Event
+    exited = threading.Event()
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        nonlocal exit_lifespan
+        exit_lifespan = asyncio.Event()
+        await receive()
+        await send({"type": "lifespan.startup.complete"})
+        await exit_lifespan.wait()
+        exited.set()
+
+    async def trigger_exit() -> None:
+        exit_lifespan.set()
+        await asyncio.sleep(0)
+
+    owner = OwnedServiceApplication(app)
+    try:
+        owner.start()
+        owner.call(trigger_exit)
+        assert exited.wait(2)
+        assert not owner.healthy
+        with pytest.raises(RuntimeError):
+            owner.call(trigger_exit)
+        with pytest.raises(RuntimeError):
+            owner.stop()
+        assert owner.closed
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+def test_queued_request_rechecks_admission_before_invoking_factory() -> None:
+    owner = OwnedServiceApplication(normal_app)
+    blocked = threading.Event()
+    unblock = threading.Event()
+    submitted = threading.Event()
+    factory_called = threading.Event()
+    pool = ThreadPoolExecutor(max_workers=3)
+
+    async def block_loop() -> None:
+        blocked.set()
+        unblock.wait()
+
+    async def rejected_request() -> None:
+        factory_called.set()
+
+    def enqueue() -> None:
+        # Observe actual queue submission without relying on a scheduling sleep.
+        assert owner._loop is not None
+        original = owner._loop.call_soon_threadsafe
+
+        def tracked(callback: Any, *args: Any, **kwargs: Any) -> Any:
+            result = original(callback, *args, **kwargs)
+            submitted.set()
+            return result
+
+        with pytest.MonkeyPatch.context() as patch:
+            patch.setattr(owner._loop, "call_soon_threadsafe", tracked)
+            owner.call(rejected_request)
+
+    try:
+        owner.start()
+        blocking_result = pool.submit(owner.call, block_loop)
+        assert blocked.wait(2)
+        queued = pool.submit(enqueue)
+        assert submitted.wait(2)
+        owner.close_admission()
+        stopped = pool.submit(owner.stop)
+        unblock.set()
+        blocking_result.result(timeout=2)
+        with pytest.raises((RuntimeError, asyncio.CancelledError)):
+            queued.result(timeout=2)
+        stopped.result(timeout=2)
+        assert not factory_called.is_set()
+        assert owner.closed
+    finally:
+        unblock.set()
+        owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_lifespan_owned_worker_survives_calls_and_finalizes() -> None:
+    worker_started = threading.Event()
+    worker_closed = threading.Event()
+    worker: asyncio.Task[None]
+
+    async def background() -> None:
+        worker_started.set()
+        try:
+            await asyncio.Event().wait()
+        finally:
+            worker_closed.set()
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        nonlocal worker
+        await receive()
+        worker = asyncio.create_task(background())
+        await send({"type": "lifespan.startup.complete"})
+        await receive()
+        worker.cancel()
+        await asyncio.gather(worker, return_exceptions=True)
+        await send({"type": "lifespan.shutdown.complete"})
+
+    async def check_worker() -> None:
+        assert worker_started.is_set()
+        assert not worker.done()
+
+    owner = OwnedServiceApplication(app)
+    try:
+        owner.start()
+        owner.call(check_worker)
+        owner.call(check_worker)
+    finally:
+        owner.stop()
+    assert worker_closed.is_set()
+
+
+def test_loop_acquisition_failure_remains_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
+    owner = OwnedServiceApplication(normal_app)
+
+    def fail() -> Any:
+        raise OSError("loop acquisition")
+
+    monkeypatch.setattr(asyncio, "new_event_loop", fail)
+    with pytest.raises(OSError, match="loop acquisition"):
+        owner.start()
+    assert owner.closed
+    owner.stop()
+
+
+def test_thread_start_failure_closes_acquired_loop(monkeypatch: pytest.MonkeyPatch) -> None:
+    owner = OwnedServiceApplication(normal_app)
+
+    def fail(thread: threading.Thread) -> None:
+        raise OSError("thread start")
+
+    monkeypatch.setattr(threading.Thread, "start", fail)
+    with pytest.raises(OSError, match="thread start"):
+        owner.start()
+    assert owner.closed
+    assert owner._loop is not None and owner._loop.is_closed()
+    owner.stop()
+
+
+@pytest.mark.parametrize("cleanup_fails", [False, True])
+def test_thread_start_failure_after_lifespan_entry_drains_owned_thread(
+    monkeypatch: pytest.MonkeyPatch, cleanup_fails: bool
+) -> None:
+    primary = RuntimeError("injected failure after actual thread start")
+    startup_entered = threading.Event()
+    cleanup_complete = threading.Event()
+    thread_errors: list[threading.ExceptHookArgs] = []
+    original_start = threading.Thread.start
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        try:
+            await send({"type": "lifespan.startup.complete"})
+            startup_entered.set()
+            await receive()
+            await send({"type": "lifespan.shutdown.complete"})
+        finally:
+            cleanup_complete.set()
+            if cleanup_fails:
+                raise OSError("private cleanup detail")
+
+    def start_then_fail(thread: threading.Thread) -> None:
+        original_start(thread)
+        assert startup_entered.wait(2)
+        raise primary
+
+    monkeypatch.setattr(threading.Thread, "start", start_then_fail)
+    monkeypatch.setattr(threading, "excepthook", thread_errors.append)
+    owner = OwnedServiceApplication(app)
+    try:
+        with pytest.raises(RuntimeError) as caught:
+            owner.start()
+        assert caught.value is primary
+        closed_at_return = owner.closed
+        cleanup_at_return = cleanup_complete.is_set()
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+    assert thread_errors == []
+    assert closed_at_return and cleanup_at_return
+    assert owner.closed and not owner.healthy
+    assert owner._thread is not None and not owner._thread.is_alive()
+    assert owner._loop is not None and owner._loop.is_closed()
+    if cleanup_fails:
+        notes = getattr(primary, "__notes__", [])
+        assert any("lifespan invocation: OSError" in note for note in notes)
+        assert all("private cleanup detail" not in note for note in notes)
+
+
+def test_thread_start_failure_before_target_initialization_retains_ownership(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    primary = RuntimeError("injected failure before target initialization")
+    target_entered = threading.Event()
+    allow_loop = threading.Event()
+    finalized = threading.Event()
+    thread_errors: list[threading.ExceptHookArgs] = []
+    owner = OwnedServiceApplication(normal_app)
+    loop = asyncio.new_event_loop()
+    original_run = owner._run
+    original_start = threading.Thread.start
+    original_submit = loop.call_soon_threadsafe
+    original_shutdown = loop.shutdown_default_executor
+
+    def delayed_run() -> None:
+        target_entered.set()
+        allow_loop.wait()
+        original_run()
+
+    def start_then_fail(thread: threading.Thread) -> None:
+        original_start(thread)
+        assert target_entered.wait(2)
+        assert not loop.is_running()
+        raise primary
+
+    def submit(callback: Any, *args: Any, **kwargs: Any) -> Any:
+        handle = original_submit(callback, *args, **kwargs)
+        allow_loop.set()
+        return handle
+
+    async def finish_executor() -> None:
+        await original_shutdown()
+        finalized.set()
+
+    monkeypatch.setattr(owner, "_run", delayed_run)
+    monkeypatch.setattr(asyncio, "new_event_loop", lambda: loop)
+    monkeypatch.setattr(threading.Thread, "start", start_then_fail)
+    monkeypatch.setattr(threading, "excepthook", thread_errors.append)
+    monkeypatch.setattr(loop, "call_soon_threadsafe", submit)
+    monkeypatch.setattr(loop, "shutdown_default_executor", finish_executor)
+    try:
+        with pytest.raises(RuntimeError) as caught:
+            owner.start()
+        assert caught.value is primary
+        closed_at_return = owner.closed
+        finalized_at_return = finalized.is_set()
+    finally:
+        allow_loop.set()
+        with suppress(BaseException):
+            owner.stop()
+    assert thread_errors == []
+    assert closed_at_return and finalized_at_return
+    assert owner.closed and not owner.healthy
+    assert owner._thread is not None and not owner._thread.is_alive()
+    assert loop.is_closed()
+
+
+def test_stop_queued_before_loop_initialization_is_owned(monkeypatch: pytest.MonkeyPatch) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    thread_entered = threading.Event()
+    allow_loop = threading.Event()
+    stop_queued = threading.Event()
+    callback_errors: list[dict[str, Any]] = []
+    original_run = owner._run
+
+    def delayed_run() -> None:
+        thread_entered.set()
+        allow_loop.wait()
+        original_run()
+
+    monkeypatch.setattr(owner, "_run", delayed_run)
+    pool = ThreadPoolExecutor(max_workers=2)
+    try:
+        started = pool.submit(owner.start)
+        assert thread_entered.wait(2)
+        assert owner._loop is not None
+        owner._loop.set_exception_handler(lambda loop, context: callback_errors.append(context))
+        original_submit = owner._loop.call_soon_threadsafe
+
+        def submit(callback: Any, *args: Any, **kwargs: Any) -> Any:
+            handle = original_submit(callback, *args, **kwargs)
+            stop_queued.set()
+            return handle
+
+        monkeypatch.setattr(owner._loop, "call_soon_threadsafe", submit)
+        stopped = pool.submit(owner.stop)
+        assert stop_queued.wait(2)
+        allow_loop.set()
+        with pytest.raises(RuntimeError):
+            started.result(timeout=2)
+        with pytest.raises(RuntimeError):
+            stopped.result(timeout=2)
+        assert owner.closed
+        assert callback_errors == []
+    finally:
+        allow_loop.set()
+        with suppress(BaseException):
+            owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_request_task_creation_failure_settles_waiter(monkeypatch: pytest.MonkeyPatch) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    failed = threading.Event()
+    original_create_task = asyncio.create_task
+
+    def create_task(coro: Any, **kwargs: Any) -> Any:
+        if coro.cr_code.co_name == "_request":
+            failed.set()
+            raise ValueError("task construction failed")
+        return original_create_task(coro, **kwargs)
+
+    async def request() -> None:
+        pytest.fail("factory should not run")
+
+    pool = ThreadPoolExecutor(max_workers=1)
+    try:
+        owner.start()
+        monkeypatch.setattr(asyncio, "create_task", create_task)
+        result = pool.submit(owner.call, request)
+        assert failed.wait(2)
+        with pytest.raises(ValueError, match="task construction failed"):
+            result.result(timeout=1)
+    finally:
+        monkeypatch.undo()
+        owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_loop_close_failure_does_not_strand_waiters(monkeypatch: pytest.MonkeyPatch) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    pool = ThreadPoolExecutor(max_workers=1)
+    try:
+        owner.start()
+        assert owner._loop is not None
+        close = owner._loop.close
+
+        def fail_after_close() -> None:
+            close()
+            raise OSError("loop close failed")
+
+        monkeypatch.setattr(owner._loop, "close", fail_after_close)
+        stopped = pool.submit(owner.stop)
+        with pytest.raises(OSError, match="loop close failed"):
+            stopped.result(timeout=1)
+        assert owner.closed
+    finally:
+        monkeypatch.undo()
+        # A broken implementation strands stop; unblock it only for test cleanup.
+        if not owner._finished.done():
+            owner._finished.set_result(None)
+        with suppress(BaseException):
+            owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_stop_during_startup_does_not_cancel_lifespan_finalizer_twice() -> None:
+    startup_entered = threading.Event()
+    cleanup_entered = threading.Event()
+    release = threading.Event()
+    interrupted = threading.Event()
+    owner: OwnedServiceApplication
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        startup_entered.set()
+        try:
+            await asyncio.Event().wait()
+        finally:
+            cleanup_entered.set()
+            try:
+                await asyncio.to_thread(release.wait)
+            except asyncio.CancelledError:
+                interrupted.set()
+                raise
+
+    owner = OwnedServiceApplication(app)
+    pool = ThreadPoolExecutor(max_workers=2)
+    try:
+        started = pool.submit(owner.start)
+        assert startup_entered.wait(2)
+        stopped = pool.submit(owner.stop)
+        assert cleanup_entered.wait(2)
+        # Queue a loop barrier after the cleanup driver, then release from that
+        # callback; this deterministically gives any second cancellation a turn.
+        assert owner._loop is not None
+        loop = owner._loop
+        loop.call_soon_threadsafe(lambda: loop.call_soon(release.set))
+        with pytest.raises(RuntimeError):
+            stopped.result(timeout=2)
+        with pytest.raises(RuntimeError):
+            started.result(timeout=2)
+        assert not interrupted.is_set()
+        assert owner.closed
+    finally:
+        release.set()
+        with suppress(BaseException):
+            owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_finalization_closes_async_generator_and_default_executor() -> None:
+    generator_closed = threading.Event()
+    executor_thread: threading.Thread
+    generator: Any
+
+    async def values() -> Any:
+        try:
+            yield "value"
+        finally:
+            generator_closed.set()
+
+    async def request() -> None:
+        nonlocal generator, executor_thread
+        generator = values()
+        assert await anext(generator) == "value"
+        executor_thread = await asyncio.to_thread(threading.current_thread)
+
+    owner = OwnedServiceApplication(normal_app)
+    try:
+        owner.start()
+        owner.call(request)
+        assert not generator_closed.is_set()
+        assert executor_thread.is_alive()
+    finally:
+        owner.stop()
+    assert generator_closed.is_set()
+    assert not executor_thread.is_alive()
+
+
+@pytest.mark.parametrize("phase", ["startup", "shutdown"])
+@pytest.mark.parametrize("error_type", [ValueError, SystemExit])
+def test_failed_message_preserves_application_exception_and_cleanup(
+    phase: str, error_type: type[BaseException]
+) -> None:
+    error = error_type("original application failure")
+    cleanup: list[str] = []
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        if phase == "shutdown":
+            await send({"type": "lifespan.startup.complete"})
+            await receive()
+        try:
+            raise error
+        except BaseException:
+            await send({"type": f"lifespan.{phase}.failed", "message": "private details"})
+            await asyncio.sleep(0)
+            cleanup.append("application cleanup finished")
+            raise
+
+    owner = OwnedServiceApplication(app)
+    try:
+        if phase == "shutdown":
+            owner.start()
+        with pytest.raises(error_type) as caught:
+            if phase == "startup":
+                owner.start()
+            else:
+                owner.stop()
+        assert caught.value is error
+        assert cleanup == ["application cleanup finished"]
+        assert owner.closed
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+def test_async_generator_shutdown_failure_still_attempts_executor_cleanup(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    owner = OwnedServiceApplication(normal_app)
+    executor_shutdown = threading.Event()
+
+    async def fail_generators() -> None:
+        raise ValueError("generator finalization failed")
+
+    async def finish_executor() -> None:
+        executor_shutdown.set()
+
+    try:
+        owner.start()
+        assert owner._loop is not None
+        monkeypatch.setattr(owner._loop, "shutdown_asyncgens", fail_generators)
+        monkeypatch.setattr(owner._loop, "shutdown_default_executor", finish_executor)
+        with pytest.raises(ValueError, match="generator finalization failed"):
+            owner.stop()
+        assert executor_shutdown.is_set()
+        assert owner.closed
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+def test_startup_primary_retains_distinct_cleanup_failure_diagnostics(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    primary = ValueError("private startup detail")
+    cleanup_stages: list[str] = []
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        raise primary
+
+    loop = asyncio.new_event_loop()
+
+    async def fail_generators() -> None:
+        cleanup_stages.append("async generators")
+        raise OSError("private generator detail")
+
+    async def fail_executor() -> None:
+        cleanup_stages.append("default executor")
+        raise RuntimeError("private executor detail")
+
+    monkeypatch.setattr(loop, "shutdown_asyncgens", fail_generators)
+    monkeypatch.setattr(loop, "shutdown_default_executor", fail_executor)
+    monkeypatch.setattr(asyncio, "new_event_loop", lambda: loop)
+    owner = OwnedServiceApplication(app)
+
+    try:
+        with pytest.raises(ValueError) as caught:
+            owner.start()
+        assert caught.value is primary
+        assert cleanup_stages == ["async generators", "default executor"]
+        assert getattr(primary, "__notes__", []) == [
+            "secondary application failure 1 during async-generator shutdown: OSError",
+            "secondary application failure 2 during default-executor shutdown: RuntimeError",
+        ]
+        assert owner.closed
+    finally:
+        with suppress(BaseException):
+            owner.stop()
+
+
+def test_concurrent_stop_waits_for_actual_request_finalizer_once() -> None:
+    request_started = threading.Event()
+    cleanup_started = threading.Event()
+    release_cleanup = threading.Event()
+    shutdown = threading.Event()
+    events: list[str] = []
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        await send({"type": "lifespan.startup.complete"})
+        await receive()
+        events.append("shutdown")
+        shutdown.set()
+        await send({"type": "lifespan.shutdown.complete"})
+
+    async def request() -> None:
+        request_started.set()
+        try:
+            await asyncio.Event().wait()
+        finally:
+            events.append("cleanup-start")
+            cleanup_started.set()
+            await asyncio.to_thread(release_cleanup.wait)
+            events.append("cleanup-end")
+
+    owner = OwnedServiceApplication(app)
+    pool = ThreadPoolExecutor(max_workers=3)
+    try:
+        owner.start()
+        request_result = pool.submit(owner.call, request)
+        assert request_started.wait(2)
+        stop_one = pool.submit(owner.stop)
+        assert cleanup_started.wait(2)
+        stop_two = pool.submit(owner.stop)
+        assert not owner.closed
+        assert not shutdown.is_set()
+        assert not request_result.done()
+        release_cleanup.set()
+        stop_one.result(timeout=2)
+        stop_two.result(timeout=2)
+        with pytest.raises(asyncio.CancelledError):
+            request_result.result(timeout=2)
+        assert events == ["cleanup-start", "cleanup-end", "shutdown"]
+        assert owner.closed
+    finally:
+        release_cleanup.set()
+        owner.stop()
+        pool.shutdown(wait=True)
+
+
+def test_shutdown_complete_waits_for_application_return() -> None:
+    complete = threading.Event()
+    release = threading.Event()
+
+    async def app(scope: Any, receive: Any, send: Any) -> None:
+        await receive()
+        await send({"type": "lifespan.startup.complete"})
+        await receive()
+        await send({"type": "lifespan.shutdown.complete"})
+        complete.set()
+        await asyncio.to_thread(release.wait)
+
+    owner = OwnedServiceApplication(app)
+    pool = ThreadPoolExecutor(max_workers=1)
+    try:
+        owner.start()
+        stopped = pool.submit(owner.stop)
+        assert complete.wait(2)
+        assert not stopped.done() and not owner.closed
+        release.set()
+        stopped.result(timeout=2)
+        assert owner.closed
+    finally:
+        release.set()
+        owner.stop()
+        pool.shutdown(wait=True)
