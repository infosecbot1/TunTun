from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import TypeVar

ResultT = TypeVar("ResultT")


class BoundedIdentityWorker:
    def __init__(self, *, max_pending: int = 1) -> None:
        if not 1 <= max_pending <= 4:
            raise ValueError("identity_worker_bounds")
        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="tuntun-identity",
        )
        self._max_pending = max_pending
        self._admitted = 0
        self._lock = threading.Lock()
        self._closed = False
        self._late_cleanup_error: BaseException | None = None

    @property
    def late_cleanup_error(self) -> BaseException | None:
        return self._late_cleanup_error

    async def run(
        self,
        fn: Callable[..., ResultT],
        *args: object,
        cleanup: Callable[[ResultT], None] | None = None,
    ) -> ResultT:
        self._admit()
        try:
            future = self._executor.submit(fn, *args)
        except BaseException:
            self._release_admission()
            raise
        wrapped = asyncio.wrap_future(future)
        try:
            result = await wrapped
        except BaseException:
            if future.done():
                self._cleanup_late_result(future, cleanup)
                self._release_admission()
            else:
                future.add_done_callback(
                    lambda done: self._cleanup_late_result_then_release(done, cleanup)
                )
            raise
        self._release_admission()
        return result

    def shutdown(self) -> None:
        with self._lock:
            self._closed = True
        self._executor.shutdown(wait=True, cancel_futures=True)
        self._raise_late_cleanup_if_present()

    def _admit(self) -> None:
        with self._lock:
            self._raise_late_cleanup_if_present_locked()
            if self._closed:
                raise RuntimeError("identity_worker_closed")
            if self._admitted >= self._max_pending:
                raise RuntimeError("identity_worker_overflow")
            self._admitted += 1

    def _release_admission(self) -> None:
        with self._lock:
            if self._admitted <= 0:
                if self._late_cleanup_error is None:
                    self._late_cleanup_error = RuntimeError("identity_worker_slot_underflow")
                return
            self._admitted -= 1

    def _cleanup_late_result(
        self, future: Future[ResultT], cleanup: Callable[[ResultT], None] | None
    ) -> None:
        try:
            result = future.result()
        except BaseException:
            return
        if cleanup is not None:
            try:
                cleanup(result)
            except BaseException as exc:
                self._record_late_cleanup_error(exc)

    def _cleanup_late_result_then_release(
        self,
        future: Future[ResultT],
        cleanup: Callable[[ResultT], None] | None,
    ) -> None:
        self._cleanup_late_result(future, cleanup)
        self._release_admission()

    def _record_late_cleanup_error(self, exc: BaseException) -> None:
        with self._lock:
            if self._late_cleanup_error is None:
                self._late_cleanup_error = exc

    def _raise_late_cleanup_if_present(self) -> None:
        with self._lock:
            self._raise_late_cleanup_if_present_locked()

    def _raise_late_cleanup_if_present_locked(self) -> None:
        if self._late_cleanup_error is not None:
            raise RuntimeError("identity_worker_late_cleanup_failed") from self._late_cleanup_error
