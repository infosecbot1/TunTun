"""Thread-owned, persistent ASGI application lifetime for the installed service."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable, Coroutine
from concurrent.futures import Future
from typing import Any, TypeVar

T = TypeVar("T")
_MAX_SECONDARY_FAILURE_DIAGNOSTICS = 8


def _thread_was_started(thread: threading.Thread) -> bool:
    """Include pending native bootstrap in the retained CPython 3.12 runtime.

    Thread.start registers in limbo before native acquisition; enumerate snapshots
    limbo and active threads under the registry lock. Bootstrap publishes ident
    before leaving limbo, and ident persists after termination. Read ident AFTER
    that snapshot so a thread exiting between observations cannot disappear from
    both. An interrupted, ambiguous acquisition stays owned until its target exits.
    """
    registered = thread in threading.enumerate()
    return registered or thread.ident is not None


class OwnedServiceApplication:
    """Own one loop, strict lifespan, and all synchronously submitted requests.

    Shutdown waits for cooperative application cleanup without a timeout. Arbitrary
    detached application tasks are not a supported substitute for lifespan ownership.
    """

    def __init__(self, app: Any) -> None:
        self._app = app
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._started = False
        self._stopping = False
        self._admitting = False
        self._finalized = False
        self._failure: BaseException | None = None
        self._diagnostic_failures: list[BaseException] = []
        self._startup: Future[None] = Future()
        self._finished: Future[None] = Future()
        self._waiters: set[Future[Any]] = set()
        self._requests: dict[asyncio.Task[Any], Future[Any]] = {}
        self._lifespan: asyncio.Task[None] | None = None
        self._lifespan_cancelled = False
        self._state: dict[str, Any] = {}
        self._phase = "new"
        self._messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._changed = asyncio.Event()
        self._failed = asyncio.Event()
        self._stop_requested = asyncio.Event()

    def _reject_loop_reentry(self) -> None:
        if threading.current_thread() is self._thread:
            raise RuntimeError("blocking application API cannot run on its owned loop")

    def start(self) -> None:
        self._reject_loop_reentry()
        start_error: BaseException | None = None
        with self._lock:
            if self._started or self._stopping:
                raise RuntimeError("application start is single-use")
            self._started = True
            try:
                self._loop = asyncio.new_event_loop()
                self._thread = threading.Thread(target=self._run, name="tuntun-service-application")
                self._thread.start()
            except BaseException as primary:
                if self._thread is not None and _thread_was_started(self._thread):
                    # Native bootstrap may still be pending without an identity.
                    # Only that thread may finalize its loop and completion future.
                    self._failure = start_error = primary
                else:
                    try:
                        if self._loop is not None:
                            self._loop.close()
                    except BaseException as cleanup:
                        primary.add_note(f"application loop close failed: {type(cleanup).__name__}")
                    finally:
                        self._finalized = self._loop is None or self._loop.is_closed()
                        self._finished.set_result(None)
                    raise
        try:
            if start_error is not None:
                raise start_error
            self._startup.result()
        except BaseException as primary:
            try:
                self.stop()
            except BaseException as cleanup:
                if cleanup is not primary:
                    primary.add_note(f"application cleanup failed: {type(cleanup).__name__}")
            raise

    def call(self, factory: Callable[[], Coroutine[Any, Any, T]]) -> T:
        self._reject_loop_reentry()
        waiter: Future[T] = Future()
        with self._lock:
            if not self._admitting or self._loop is None:
                raise RuntimeError("application is not accepting requests")
            self._waiters.add(waiter)
            # Registration and admission closure are serialized by this same lock.
            try:
                self._loop.call_soon_threadsafe(self._submit, factory, waiter)
            except BaseException:
                self._waiters.remove(waiter)
                raise
        return waiter.result()

    def close_admission(self) -> None:
        with self._lock:
            self._admitting = False

    def stop(self) -> None:
        self._reject_loop_reentry()
        with self._lock:
            self._admitting = False
            if not self._stopping:
                self._stopping = True
                if not self._started:
                    self._finalized = True
                    self._finished.set_result(None)
                elif not self._finished.done():
                    assert self._loop is not None
                    self._loop.call_soon_threadsafe(self._request_stop)
            thread = self._thread
        self._finished.result()
        if thread is not None and thread.ident is not None:
            thread.join()
        if self._failure is not None:
            raise self._failure

    @property
    def healthy(self) -> bool:
        with self._lock:
            return self._admitting and self._failure is None

    @property
    def closed(self) -> bool:
        with self._lock:
            return self._finalized and (self._thread is None or not self._thread.is_alive())

    def scope_state(self) -> dict[str, Any]:
        if threading.current_thread() is not self._thread:
            raise RuntimeError("lifespan state is only available on the owned loop")
        return self._state.copy()

    def _fail(self, error: BaseException, *, stage: str) -> None:
        with self._lock:
            self._admitting = False
            if self._failure is None:
                self._failure = error
            elif (
                error is not self._failure
                and len(self._diagnostic_failures) < _MAX_SECONDARY_FAILURE_DIAGNOSTICS
                and not any(recorded is error for recorded in self._diagnostic_failures)
            ):
                self._diagnostic_failures.append(error)
                self._failure.add_note(
                    "secondary application failure "
                    f"{len(self._diagnostic_failures)} during {stage}: {type(error).__name__}"
                )
        self._failed.set()
        self._changed.set()

    def _request_stop(self) -> None:
        self._stop_requested.set()
        if self._phase == "startup" and self._lifespan is not None:
            if self._failure is None:
                self._fail(RuntimeError("application stopped during startup"), stage="startup stop")
            self._cancel_lifespan()

    def _cancel_lifespan(self) -> None:
        if not self._lifespan_cancelled and self._lifespan is not None:
            self._lifespan_cancelled = True
            self._lifespan.cancel()

    def _submit(self, factory: Callable[[], Coroutine[Any, Any, Any]], waiter: Future[Any]) -> None:
        coroutine = self._request(factory)
        try:
            task = asyncio.create_task(coroutine)
        except BaseException as error:
            coroutine.close()
            with self._lock:
                self._waiters.remove(waiter)
            waiter.set_exception(error)
            return
        self._requests[task] = waiter
        task.add_done_callback(self._request_done)

    async def _request(self, factory: Callable[[], Coroutine[Any, Any, Any]]) -> tuple[Any, Any]:
        try:
            with self._lock:
                admitted = self._admitting
            if not admitted or self._lifespan is None or self._lifespan.done():
                raise RuntimeError("application is not accepting requests")
            return await factory(), None
        except BaseException as error:
            # SystemExit/KeyboardInterrupt must never escape an asyncio task step.
            return None, error

    def _request_done(self, task: asyncio.Task[Any]) -> None:
        waiter = self._requests.pop(task)
        try:
            result, error = task.result()
        except BaseException as cancelled_before_execution:
            result, error = None, cancelled_before_execution
        with self._lock:
            self._waiters.remove(waiter)
            if error is None and (
                self._failure is not None or self._lifespan is None or self._lifespan.done()
            ):
                error = RuntimeError("application is not accepting requests")
            # Successful completion and application failure share the admission
            # boundary. These private futures have no blocking user callbacks.
            if error is None:
                waiter.set_result(result)
            else:
                waiter.set_exception(error)

    async def _send(self, message: dict[str, Any]) -> None:
        event = message.get("type")
        if self._phase == "startup" and event == "lifespan.startup.complete":
            self._phase = "running"
            self._changed.set()
        elif self._phase == "shutdown" and event == "lifespan.shutdown.complete":
            self._phase = "complete"
        elif self._phase in {"startup", "shutdown"} and event == f"lifespan.{self._phase}.failed":
            # Frameworks send this valid failure message before re-raising the
            # original exception. Let their cleanup finish and preserve that cause.
            self._phase = f"{self._phase}_failed"
            self._changed.set()
        else:
            error = RuntimeError("invalid ASGI lifespan transition")
            self._fail(error, stage="lifespan protocol")
            raise error

    async def _invoke_lifespan(self) -> None:
        try:
            await self._app(
                {
                    "type": "lifespan",
                    "asgi": {"version": "3.0", "spec_version": "2.0"},
                    "state": self._state,
                },
                self._messages.get,
                self._send,
            )
            if self._phase != "complete":
                self._fail(
                    RuntimeError("ASGI lifespan returned before shutdown completion"),
                    stage="lifespan invocation",
                )
        except BaseException as error:
            self._fail(error, stage="lifespan invocation")
        finally:
            self._changed.set()

    async def _serve(self) -> None:
        self._phase = "startup"
        self._lifespan = asyncio.create_task(self._invoke_lifespan())
        self._messages.put_nowait({"type": "lifespan.startup"})
        try:
            if self._stop_requested.is_set():
                raise RuntimeError("application stopped during startup")
            await self._changed.wait()
            # Let an application returning just after startup-complete become terminal.
            await asyncio.sleep(0)
            if self._phase == "startup_failed":
                await self._lifespan
            if self._failure is not None:
                raise self._failure
            if self._phase != "running" or self._lifespan.done():
                raise RuntimeError("ASGI lifespan is not alive after startup")
            with self._lock:
                if self._stopping:
                    raise RuntimeError("application stopped during startup")
                self._admitting = True
            self._startup.set_result(None)
            await self._stop_requested.wait()
        except BaseException as error:
            self._fail(error, stage="application service")
        finally:
            self.close_admission()
            # Submissions queued before closure run before this next loop turn.
            await asyncio.sleep(0)
            requests = list(self._requests)
            for request in requests:
                request.cancel()
            if requests:
                await asyncio.gather(*requests, return_exceptions=True)
            await self._finish_lifespan()
            if not self._startup.done():
                self._startup.set_exception(self._failure or RuntimeError("startup failed"))

    async def _finish_lifespan(self) -> None:
        assert self._lifespan is not None
        if not self._lifespan.done():
            if self._failure is not None:
                self._cancel_lifespan()
            else:
                self._phase = "shutdown"
                self._messages.put_nowait({"type": "lifespan.shutdown"})
                failed = asyncio.create_task(self._failed.wait())
                try:
                    await asyncio.wait(
                        (self._lifespan, failed), return_when=asyncio.FIRST_COMPLETED
                    )
                    if self._failure is not None and not self._lifespan.done():
                        self._cancel_lifespan()
                finally:
                    failed.cancel()
                    await asyncio.gather(failed, return_exceptions=True)
            await self._lifespan

    async def _finalize(self) -> None:
        remaining = asyncio.all_tasks() - {asyncio.current_task()}
        for task in remaining:
            task.cancel()
        if remaining:
            await asyncio.gather(*remaining, return_exceptions=True)
        assert self._loop is not None
        cleanups = (
            ("async-generator shutdown", self._loop.shutdown_asyncgens),
            ("default-executor shutdown", self._loop.shutdown_default_executor),
        )
        for stage, cleanup in cleanups:
            try:
                await cleanup()
            except BaseException as error:
                self._fail(error, stage=stage)

    def _run(self) -> None:
        assert self._loop is not None
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._serve())
        except BaseException as error:
            self._fail(error, stage="service loop")
        finally:
            try:
                self._loop.run_until_complete(self._finalize())
            except BaseException as error:
                self._fail(error, stage="loop finalization")
            finally:
                try:
                    self._loop.close()
                except BaseException as error:
                    self._fail(error, stage="loop close")
                finally:
                    asyncio.set_event_loop(None)
                with self._lock:
                    self._admitting = False
                    self._finalized = self._loop.is_closed()
                    waiters = tuple(self._waiters)
                    self._waiters.clear()
                failure = self._failure or RuntimeError("application loop closed")
                for waiter in waiters:
                    if not waiter.done():
                        waiter.set_exception(failure)
                if not self._startup.done():
                    self._startup.set_exception(failure)
                self._finished.set_result(None)
