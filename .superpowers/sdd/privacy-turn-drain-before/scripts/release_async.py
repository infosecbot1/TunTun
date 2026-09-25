from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event, Lock, Thread, current_thread
from typing import TypeVar

T = TypeVar("T")


async def drain[DrainT](awaitable: Awaitable[DrainT]) -> DrainT:
    """Await an owned operation to completion without abandoning it on cancellation."""

    operation = asyncio.ensure_future(awaitable)
    caller = asyncio.current_task()
    cancellation: asyncio.CancelledError | None = None
    if caller is not None and caller.cancelling():
        cancellation = asyncio.CancelledError()

    while not operation.done():
        try:
            await asyncio.shield(operation)
        except asyncio.CancelledError as error:
            if cancellation is None:
                cancellation = error
        except BaseException:
            # The terminal outcome is retrieved below after the owned operation
            # is known to be done.
            pass

    try:
        result = operation.result()
    except BaseException as operation_error:
        if cancellation is not None:
            raise cancellation from operation_error
        raise

    if cancellation is None:
        try:
            await asyncio.sleep(0)
        except asyncio.CancelledError as error:
            cancellation = error
    if cancellation is not None:
        raise cancellation
    return result


class SerialWorker:
    """Own one lazy worker thread and one terminal finalizer operation."""

    def __init__(self, finalizer: Callable[[], None]) -> None:
        if not callable(finalizer):
            raise TypeError("serial worker finalizer must be callable")
        self._finalizer = finalizer
        self._lock = Lock()
        self._executor: ThreadPoolExecutor | None = None
        self._worker_thread: Thread | None = None
        self._closing = False
        self._finalizer_future: Future[None] | None = None
        self._shutdown_started = False
        self._shutdown_complete = Event()
        self._shutdown_error: BaseException | None = None

    def call(self, operation: Callable[[], T]) -> T:
        self._reject_reentrant_call()
        _reject_active_event_loop()
        return self._submit(operation).result()

    async def acall(self, operation: Callable[[], T]) -> T:
        self._reject_reentrant_call()
        caller = asyncio.current_task()
        if caller is not None and caller.cancelling():
            raise asyncio.CancelledError
        submitted = self._submit(operation)
        return await drain(asyncio.wrap_future(submitted))

    def close(self) -> None:
        self._reject_reentrant_call()
        _reject_active_event_loop()
        finalizer = self._schedule_finalizer()
        self._finish_close(finalizer)

    async def aclose(self) -> None:
        self._reject_reentrant_call()
        finalizer = self._schedule_finalizer()
        primary: BaseException | None = None
        try:
            await drain(asyncio.wrap_future(finalizer))
        except BaseException as error:
            primary = error
        try:
            self._shutdown_executor()
        except BaseException as shutdown_error:
            if primary is not None:
                raise primary from shutdown_error
            raise
        if primary is not None:
            raise primary

    def _submit(self, operation: Callable[[], T]) -> Future[T]:
        if not callable(operation):
            raise TypeError("serial worker operation must be callable")
        with self._lock:
            if self._closing:
                raise RuntimeError("serial worker is closed")
            executor = self._require_executor_locked()
            return executor.submit(self._execute, operation)

    def _schedule_finalizer(self) -> Future[None]:
        with self._lock:
            finalizer = self._finalizer_future
            if finalizer is not None:
                return finalizer
            self._closing = True
            executor = self._require_executor_locked()
            try:
                finalizer = executor.submit(self._execute, self._finalizer)
            except BaseException as error:
                finalizer = Future()
                finalizer.set_exception(error)
            self._finalizer_future = finalizer
            return finalizer

    def _require_executor_locked(self) -> ThreadPoolExecutor:
        executor = self._executor
        if executor is None:
            executor = ThreadPoolExecutor(
                max_workers=1,
                thread_name_prefix="tuntun-release",
            )
            self._executor = executor
        return executor

    def _execute(self, operation: Callable[[], T]) -> T:
        worker_thread = current_thread()
        with self._lock:
            if self._worker_thread is None:
                self._worker_thread = worker_thread
            elif self._worker_thread is not worker_thread:
                raise RuntimeError("serial worker thread identity changed")
        return operation()

    def _reject_reentrant_call(self) -> None:
        with self._lock:
            worker_thread = self._worker_thread
        if worker_thread is current_thread():
            raise RuntimeError("serial worker reentrant call rejected")

    def _finish_close(self, finalizer: Future[None]) -> None:
        primary: BaseException | None = None
        try:
            finalizer.result()
        except BaseException as error:
            primary = error
        try:
            self._shutdown_executor()
        except BaseException as shutdown_error:
            if primary is not None:
                raise primary from shutdown_error
            raise
        if primary is not None:
            raise primary

    def _shutdown_executor(self) -> None:
        shutdown_owner = False
        with self._lock:
            if not self._shutdown_started:
                self._shutdown_started = True
                shutdown_owner = True
            executor = self._executor
        if shutdown_owner:
            shutdown_error: BaseException | None = None
            try:
                if executor is not None:
                    executor.shutdown(wait=True, cancel_futures=False)
            except BaseException as error:
                shutdown_error = error
            with self._lock:
                self._shutdown_error = shutdown_error
                self._shutdown_complete.set()
        else:
            self._shutdown_complete.wait()
        with self._lock:
            shutdown_error = self._shutdown_error
        if shutdown_error is not None:
            raise shutdown_error


def _reject_active_event_loop() -> None:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return
    raise RuntimeError("serial worker sync call rejected inside an active event loop")
