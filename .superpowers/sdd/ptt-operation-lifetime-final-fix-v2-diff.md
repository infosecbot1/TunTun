# ptt-operation-lifetime incremental review final-fix-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/poc/deadlines.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/deadlines.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/deadlines.py
index 219bfbd..89c8fcf 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/deadlines.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/deadlines.py
@@ -1,24 +1,31 @@
 """Fail-closed absolute deadlines in the injected monotonic-clock domain."""
 
 from __future__ import annotations
 
 import asyncio
-from collections.abc import Awaitable
+from collections.abc import Awaitable, Callable, Coroutine
 from contextlib import suppress
 from dataclasses import dataclass
-from inspect import iscoroutine
+from inspect import CORO_CREATED, getcoroutinestate, iscoroutine
 from math import isfinite
 from sys import exception as active_exception
 from typing import Any, TypeVar, cast
 from weakref import ReferenceType, ref
 
+from ..privacy.operation_lifetime import CompletionTicket, CoverageFaultCode, OperationAttachments
+from .operation_tasks import (
+    _attach_future,
+    _coverage_failed,
+    _create_attached_task,
+    _ensure_attached_future,
+)
 from .ports import MonotonicClock
 
 _T = TypeVar("_T")
 # Cancellation remains fail-closed, but a 50 ms join budget was shorter than an
 # ordinary task finalizer can receive on the supported Intel host under load.
 # Output is already fenced before this observation; this only gives owned work
 # enough time to prove that it actually stopped.
 _CANCEL_OBSERVE_SECONDS = 0.250
 _MAX_CLEANUP_OBSERVE_SECONDS = 4.0
 _EXCEPTION_SCAN_LIMIT = 64
@@ -381,51 +388,109 @@ def _trusted_add_done_callback(
 
 
 class DeadlineGuard:
     """Validate one clock domain and race operations against absolute deadlines."""
 
     __slots__ = (
         "_clock",
         "_completion_times",
         "_fallback_quarantine",
         "_last_now",
+        "_operation_attachments",
         "_passive_quarantine",
         "_quarantine",
         "_retention_generation",
         "_settled_tombstones",
         "_tombstone_sequence",
     )
 
-    def __init__(self, clock: MonotonicClock) -> None:
+    def __init__(
+        self, clock: MonotonicClock, *, operation_attachments: OperationAttachments | None = None
+    ) -> None:
         if not isinstance(clock, MonotonicClock):
             raise ValueError("invalid-deadline-clock")
         self._clock = clock
+        self._operation_attachments = operation_attachments
         self._last_now: float | None = None
         self._quarantine: set[asyncio.Future[Any]] = set()
         self._fallback_quarantine: dict[int, asyncio.Future[Any]] = {}
         self._passive_quarantine: set[int] = set()
         self._settled_tombstones: dict[int, _SettledEvidence] = {}
         self._tombstone_sequence = 0
         self._retention_generation = 0
         self._completion_times: dict[
             int,
             tuple[
                 ReferenceType[asyncio.Future[Any]],
                 float | None,
                 int,
             ],
         ] = {}
 
     @property
     def clock(self) -> MonotonicClock:
         return self._clock
 
+    def _create_attached_task[T](
+        self,
+        coroutine: Coroutine[Any, Any, T],
+        *,
+        name: str | None = None,
+        before_start: Callable[[asyncio.Task[T]], None] | None = None,
+        on_unstarted: Callable[[], None] | None = None,
+    ) -> asyncio.Task[T]:
+        def register(task: asyncio.Task[T]) -> None:
+            self._register_completion_time(task)
+            if before_start is not None:
+                before_start(task)
+
+        return _create_attached_task(
+            coroutine,
+            operation_attachments=self._operation_attachments,
+            name=name,
+            before_start=register if self._operation_attachments is not None else before_start,
+            on_unstarted=on_unstarted,
+        )
+
+    def _dispose_unstarted(self, operation: Awaitable[Any]) -> None:
+        """Release only an input whose coroutine body has never acquired ownership."""
+        if iscoroutine(operation):
+            if getcoroutinestate(operation) == CORO_CREATED:
+                operation.close()
+            if operation.cr_frame is None:
+                return
+        elif isinstance(operation, asyncio.Future) and _trusted_done(operation) is True:
+            return
+        _coverage_failed(self._operation_attachments, CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+
+    def _ensure_attached_future[T](
+        self,
+        operation: Awaitable[T],
+        *,
+        before_start: Callable[[asyncio.Future[T]], None] | None = None,
+    ) -> asyncio.Future[T]:
+        def register(future: asyncio.Future[T]) -> None:
+            self._register_completion_time(future)
+            if before_start is not None:
+                before_start(future)
+
+        return _ensure_attached_future(
+            operation,
+            operation_attachments=self._operation_attachments,
+            before_start=register if self._operation_attachments is not None else before_start,
+        )
+
+    def _attach_operation(self, task: asyncio.Future[Any]) -> None:
+        if task is asyncio.current_task():
+            raise ValueError("deadline-operation-self-owner")
+        _attach_future(task, self._operation_attachments)
+
     def _register_completion_time(
         self,
         task: asyncio.Future[Any],
     ) -> BaseException | None:
         identity = id(task)
         existing = self._completion_times.get(identity)
         if existing is not None and self._completion_owner(existing) is task:
             return None
 
         if _trusted_done(task) is None:
@@ -436,61 +501,87 @@ class DeadlineGuard:
 
         try:
             owner = ref(task, forget)
         except TypeError:
             return DeadlineCleanupIncomplete()
         self._tombstone_sequence += 1
         token = self._tombstone_sequence
         self._completion_times[identity] = (owner, None, token)
         loop = asyncio.get_running_loop()
 
-        def record_completion(completed: asyncio.Future[Any]) -> None:
+        ticket: CompletionTicket | None = None
+        if self._operation_attachments is not None:
             try:
-                current = self._completion_times.get(identity)
-                if (
-                    completed is not task
-                    or current is None
-                    or self._completion_owner(current) is not task
-                    or _trusted_done(task) is not True
-                ):
-                    return
-                completed_at = loop.time()
-                self._completion_times[identity] = (current[0], completed_at, token)
-                if self._is_retained(task):
-                    passive = identity in self._passive_quarantine
-                    evidence = self._settled_evidence(
+                ticket = self._operation_attachments.retain(task, completion=True)
+            except BaseException:
+                _coverage_failed(self._operation_attachments, CoverageFaultCode.ATTACHMENT_FAILED)
+
+        def process_completion(completed: asyncio.Future[Any]) -> None:
+            current = self._completion_times.get(identity)
+            if (
+                completed is not task
+                or current is None
+                or self._completion_owner(current) is not task
+                or _trusted_done(task) is not True
+            ):
+                return
+            completed_at = loop.time()
+            self._completion_times[identity] = (current[0], completed_at, token)
+            if self._is_retained(task):
+                passive = identity in self._passive_quarantine
+                evidence = self._settled_evidence(
+                    task,
+                    completed_at=completed_at,
+                    passive=passive,
+                )
+                self._discard_retained(task)
+                self._settled_tombstones[token] = evidence
+            else:
+                existing_evidence = self._settled_tombstones.get(token)
+                if existing_evidence is not None and existing_evidence.completed_at is None:
+                    self._settled_tombstones[token] = self._settled_evidence(
                         task,
                         completed_at=completed_at,
-                        passive=passive,
+                        passive=existing_evidence.passive,
                     )
-                    self._discard_retained(task)
-                    self._settled_tombstones[token] = evidence
                 else:
-                    existing_evidence = self._settled_tombstones.get(token)
-                    if existing_evidence is not None and existing_evidence.completed_at is None:
-                        self._settled_tombstones[token] = self._settled_evidence(
-                            task,
-                            completed_at=completed_at,
-                            passive=existing_evidence.passive,
-                        )
-                    else:
-                        self._observe_terminal(task, passive=False)
+                    self._observe_terminal(task, passive=False)
+
+        def record_completion(completed: asyncio.Future[Any]) -> None:
+            processed = False
+
+            def process(_: OperationAttachments | None) -> None:
+                nonlocal processed
+                processed = True
+                process_completion(completed)
+
+            try:
+                if ticket is None:
+                    process(None)
+                else:
+                    ticket.finish(process)
             except BaseException:
-                # Callback failures must never escape through the event loop. A
-                # missing completion timestamp is handled conservatively by the
-                # bounded observer that still owns ``task``.
-                return
+                _coverage_failed(
+                    self._operation_attachments, CoverageFaultCode.COMPLETION_PROCESSING_FAILED
+                )
+                if not processed:
+                    with suppress(BaseException):
+                        process(None)
 
         try:
             if not _trusted_add_done_callback(task, record_completion):
+                _coverage_failed(
+                    self._operation_attachments, CoverageFaultCode.CALLBACK_REGISTRATION
+                )
                 return DeadlineCleanupIncomplete()
         except BaseException as error:
+            _coverage_failed(self._operation_attachments, CoverageFaultCode.CALLBACK_REGISTRATION)
             return error
         return None
 
     @staticmethod
     def _observe_terminal(
         task: asyncio.Future[Any],
         *,
         passive: bool,
     ) -> _CleanupReport:
         if _trusted_done(task) is not True:
@@ -742,27 +833,28 @@ class DeadlineGuard:
         return report.complete and not report.cleanup_incomplete
 
     async def _cancel_and_report[T](
         self,
         task: asyncio.Future[T],
         *,
         deadline: float | None = None,
     ) -> tuple[_CleanupReport, asyncio.CancelledError | None]:
         """Return bounded cancellation evidence without deciding owner precedence."""
 
+        self._attach_operation(task)
         normalized_deadline = _coerce_cleanup_deadline(
             deadline,
             default_seconds=_CANCEL_OBSERVE_SECONDS,
         )
         absolute = normalized_deadline.absolute
         first_cancellation = await _claim_entry_cancellation()
-        cleanup_task = asyncio.create_task(
+        cleanup_task = self._create_attached_task(
             self._cancel_all_until(
                 task,
                 deadline=absolute,
                 deadline_valid=normalized_deadline.valid,
             ),
             name="deadline-cancel-one-cleanup",
         )
         report, cleanup_cancellation = await self._finish_cleanup_despite_cancellation(
             cleanup_task,
             first=first_cancellation,
@@ -827,21 +919,21 @@ class DeadlineGuard:
                     self._discard_retained(task)
                     self._settled_tombstones[token] = evidence
                 if completed_at is None or completed_at >= deadline:
                     passive_complete = False
             return _CleanupReport(
                 complete=active_report.complete and passive_complete,
                 fatal_error=active_report.fatal_error,
                 cleanup_incomplete=active_report.cleanup_incomplete,
             )
 
-        cleanup_task = asyncio.create_task(
+        cleanup_task = self._create_attached_task(
             cleanup(),
             name="deadline-observe-quarantine-cleanup",
         )
         report, cleanup_cancellation = await self._finish_cleanup_despite_cancellation(
             cleanup_task,
             first=first_cancellation,
         )
         if first_cancellation is not None:
             _detach_exception(first_cancellation)
             raise first_cancellation from None
@@ -886,27 +978,29 @@ class DeadlineGuard:
             tasks = ()
             _detach_or_cleanup_incomplete(error)
             raise error from None
 
     async def _cancel_many_owned(
         self,
         tasks: tuple[asyncio.Future[Any], ...],
     ) -> bool:
         """Apply one fan-out cancellation behind the scrubbed public boundary."""
 
+        for task in tasks:
+            self._attach_operation(task)
         first_cancellation = await _claim_entry_cancellation()
 
         async def cleanup() -> _CleanupReport:
             deadline = asyncio.get_running_loop().time() + _CANCEL_OBSERVE_SECONDS
             return await self._cancel_all_until(*tasks, deadline=deadline)
 
-        cleanup_task = asyncio.create_task(cleanup(), name="deadline-cancel-many-cleanup")
+        cleanup_task = self._create_attached_task(cleanup(), name="deadline-cancel-many-cleanup")
         report, cleanup_cancellation = await self._finish_cleanup_despite_cancellation(
             cleanup_task,
             first=first_cancellation,
         )
         if first_cancellation is not None:
             raise first_cancellation
         if cleanup_cancellation is not None:
             raise cleanup_cancellation
         if report.fatal_error is not None:
             raise report.fatal_error
@@ -938,20 +1032,21 @@ class DeadlineGuard:
             if isinstance(error, asyncio.CancelledError):
                 return _CleanupReport(complete=False, cleanup_incomplete=True), None
             raise
 
     async def _discard[T](
         self,
         operation: Awaitable[T],
         *,
         deadline: float,
         owner_cancellation: asyncio.CancelledError | None = None,
+        primary_error: BaseException | None = None,
     ) -> _CleanupReport:
         """Dispose of work that cannot safely be admitted to the event loop."""
 
         normalized_deadline = _coerce_cleanup_deadline(deadline)
         deadline = normalized_deadline.absolute
         first_cancellation = (
             owner_cancellation
             if owner_cancellation is not None
             else await _claim_entry_cancellation()
         )
@@ -969,26 +1064,26 @@ class DeadlineGuard:
                         cleanup_incomplete=True,
                     )
                 return self._observe_terminal(operation, passive=True)
             if iscoroutine(operation):
                 try:
                     operation.close()
                 except BaseException as error:
                     setup_errors.append(error)
                 if operation.cr_frame is not None:
                     try:
-                        discarded_future = asyncio.ensure_future(operation)
+                        discarded_future = self._ensure_attached_future(operation)
                     except BaseException as error:
                         setup_errors.append(error)
             else:
                 try:
-                    discarded_future = asyncio.ensure_future(operation)
+                    discarded_future = self._ensure_attached_future(operation)
                 except BaseException as error:
                     setup_errors.append(error)
             if discarded_future is not None:
                 cancel_report = await self._cancel_all_until(
                     discarded_future,
                     deadline=deadline,
                     deadline_valid=normalized_deadline.valid,
                 )
                 if _trusted_done(discarded_future) is True:
                     try:
@@ -1009,21 +1104,32 @@ class DeadlineGuard:
                         cancel_report.fatal_error
                         if cancel_report.fatal_error is not None
                         else terminal_fatal
                     )
                 ),
                 cleanup_incomplete=(
                     setup_incomplete or cancel_report.cleanup_incomplete or terminal_incomplete
                 ),
             )
 
-        cleanup_task = asyncio.create_task(dispose(), name="deadline-discard-cleanup")
+        try:
+            cleanup_task = self._create_attached_task(
+                dispose(),
+                name="deadline-discard-cleanup",
+                on_unstarted=lambda: self._dispose_unstarted(operation),
+            )
+        except BaseException:
+            if first_cancellation is not None:
+                raise first_cancellation from None
+            if primary_error is not None and _is_scalar_fatal(primary_error):
+                raise primary_error from None
+            raise
         report, cleanup_cancellation = await self._finish_cleanup_despite_cancellation(
             cleanup_task,
             first=first_cancellation,
         )
         if first_cancellation is not None:
             raise first_cancellation
         if first_cancellation is None and cleanup_cancellation is not None:
             raise cleanup_cancellation
         return report
 
@@ -1126,20 +1232,22 @@ class DeadlineGuard:
         operation = cast(Awaitable[_T], None)
         if signal == "cleanup-incomplete":
             raise DeadlineCleanupIncomplete from None
         if signal == "clock-error":
             raise DeadlineClockError from None
         raise DeadlineExceeded from None
 
     async def _run_owned(self, operation: Awaitable[_T], *, deadline: float) -> _T:
         """Run one operation while retaining ownership through bounded cleanup."""
 
+        if isinstance(operation, asyncio.Future):
+            self._attach_operation(operation)
         loop = asyncio.get_running_loop()
         entry_cancellation = await _claim_entry_cancellation()
         if entry_cancellation is not None:
             await self._discard(
                 operation,
                 deadline=loop.time() + _CANCEL_OBSERVE_SECONDS,
                 owner_cancellation=entry_cancellation,
             )
             raise entry_cancellation
 
@@ -1161,20 +1269,21 @@ class DeadlineGuard:
             if report.cleanup_incomplete or not report.complete:
                 raise DeadlineCleanupIncomplete
             raise DeadlineClockError
 
         try:
             observed = self.now()
         except BaseException as admission_error:
             report = await self._discard(
                 operation,
                 deadline=loop.time() + _CANCEL_OBSERVE_SECONDS,
+                primary_error=admission_error,
             )
             if _is_scalar_fatal(admission_error):
                 raise admission_error
             if report.fatal_error is not None:
                 raise report.fatal_error from None
             if (
                 masks_cleanup_incomplete(admission_error)
                 or report.cleanup_incomplete
                 or not report.complete
             ):
@@ -1197,29 +1306,41 @@ class DeadlineGuard:
         async def capture() -> _Outcome[_T]:
             nonlocal operation_started
             operation_started = True
             if owned_future is not None:
                 return await _capture_asyncio_future(owned_future)
             return await _capture(operation)
 
         async def capture_timer() -> _Outcome[None]:
             try:
                 sleeper = self._clock.sleep_until(absolute)
+                if isinstance(sleeper, asyncio.Future):
+                    self._attach_operation(sleeper)
             except BaseException as error:
                 return _Outcome(error=error)
             return await _capture(cast(Awaitable[None], sleeper))
 
-        work = asyncio.ensure_future(capture())
+        try:
+            work = self._ensure_attached_future(capture())
+        except BaseException:
+            if not operation_started and iscoroutine(operation):
+                try:
+                    operation.close()
+                except BaseException:
+                    _coverage_failed(
+                        self._operation_attachments, CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+                    )
+            raise
         timer: asyncio.Future[_Outcome[None]] | None = None
         first_cancellation: asyncio.CancelledError | None = None
         try:
-            timer_task = asyncio.ensure_future(capture_timer())
+            timer_task = self._ensure_attached_future(capture_timer())
             timer = timer_task
             raced: set[asyncio.Future[Any]] = {work, timer_task}
             done, _ = await asyncio.wait(
                 raced,
                 return_when=asyncio.FIRST_COMPLETED,
             )
 
             timer_outcome = _completed_outcome(timer_task) if timer_task in done else None
             work_outcome = _completed_outcome(work) if work in done else None
             for candidate in (timer_outcome, work_outcome):
@@ -1316,21 +1437,37 @@ class DeadlineGuard:
                         ),
                     )
                 if self._quarantine_snapshot() or self._settled_tombstones:
                     report = _CleanupReport(
                         complete=False,
                         fatal_error=report.fatal_error,
                         cleanup_incomplete=True,
                     )
                 return report
 
-            cleanup_task = asyncio.create_task(cleanup(), name="deadline-owned-cleanup")
+            def cleanup_unstarted() -> None:
+                # No owner ran the cancellation/observation protocol. Disposing
+                # the nested input cannot itself prove that protocol completed.
+                _coverage_failed(
+                    self._operation_attachments, CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+                )
+                if not operation_started and owned_future is None:
+                    self._dispose_unstarted(operation)
+
+            try:
+                cleanup_task = self._create_attached_task(
+                    cleanup(), name="deadline-owned-cleanup", on_unstarted=cleanup_unstarted
+                )
+            except BaseException:
+                if primary_failure is not None:
+                    raise primary_failure from None
+                raise
             report, cleanup_cancellation = await self._finish_cleanup_despite_cancellation(
                 cleanup_task,
                 first=first_cancellation,
             )
             if first_cancellation is None and cleanup_cancellation is not None:
                 raise cleanup_cancellation
             if first_cancellation is None:
                 if primary_failure is not None and _is_scalar_fatal(primary_failure):
                     pass
                 elif report.fatal_error is not None:

## apps/core/src/tuntun_core/services/poc/operation_tasks.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/operation_tasks.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/operation_tasks.py
index e69de29..b17c36b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/operation_tasks.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/operation_tasks.py
@@ -0,0 +1,180 @@
+"""Gated task creation for passive operation ownership."""
+
+from __future__ import annotations
+
+import asyncio
+from collections.abc import Awaitable, Callable, Coroutine
+from contextlib import suppress
+from inspect import isawaitable
+from typing import Any
+
+from ..privacy.operation_lifetime import CoverageFaultCode, OperationAttachments
+
+
+def _coverage_failed(attachments: OperationAttachments | None, code: CoverageFaultCode) -> None:
+    if attachments is not None:
+        with suppress(BaseException):
+            attachments.coverage_failed(code=code)
+
+
+def _attach_future[T](
+    future: asyncio.Future[T],
+    attachments: OperationAttachments | None,
+) -> None:
+    if attachments is not None:
+        try:
+            attachments.retain(future)
+        except BaseException:
+            _coverage_failed(attachments, CoverageFaultCode.ATTACHMENT_FAILED)
+
+
+def _before_start[T](
+    future: asyncio.Future[T],
+    callback: Callable[[asyncio.Future[T]], None] | None,
+    attachments: OperationAttachments | None,
+) -> None:
+    if callback is not None:
+        try:
+            callback(future)
+        except BaseException:
+            _coverage_failed(attachments, CoverageFaultCode.CALLBACK_REGISTRATION)
+
+
+def _gated_owner[T](
+    coroutine: Coroutine[Any, Any, T],
+    create: Callable[[Coroutine[Any, Any, T]], asyncio.Future[T]],
+    attachments: OperationAttachments | None,
+    before_start: Callable[[asyncio.Future[T]], None] | None,
+    on_unstarted: Callable[[], None] | None = None,
+) -> asyncio.Future[T]:
+    gate = asyncio.get_running_loop().create_future()
+    started = False
+    disposal_failed = False
+    disposed = False
+
+    def close_unstarted() -> None:
+        nonlocal disposal_failed, disposed
+        if not started and not disposed:
+            disposed = True
+            try:
+                coroutine.close()
+            except BaseException:
+                disposal_failed = True
+                _coverage_failed(attachments, CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+            if on_unstarted is not None:
+                try:
+                    on_unstarted()
+                except BaseException:
+                    disposal_failed = True
+                    _coverage_failed(attachments, CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+
+    async def gated() -> T:
+        nonlocal started
+        try:
+            await gate
+            started = True
+            return await coroutine
+        finally:
+            close_unstarted()
+
+    wrapper = gated()
+    try:
+        owner = create(wrapper)
+    except BaseException:
+        wrapper.close()
+        close_unstarted()
+        raise
+    ticket = None
+    if attachments is not None:
+        try:
+            ticket = attachments.retain(owner, completion=True)
+        except BaseException:
+            _coverage_failed(attachments, CoverageFaultCode.ATTACHMENT_FAILED)
+
+    def finish_disposal(_: asyncio.Future[T]) -> None:
+        processed = False
+
+        def process(_: OperationAttachments | None) -> None:
+            nonlocal processed
+            processed = True
+            close_unstarted()
+            if disposal_failed:
+                raise RuntimeError("operation_unstarted_disposal_failed")
+
+        try:
+            if ticket is None:
+                process(None)
+            else:
+                ticket.finish(process)
+        except BaseException:
+            _coverage_failed(attachments, CoverageFaultCode.COMPLETION_PROCESSING_FAILED)
+            if not processed:
+                close_unstarted()
+
+    try:
+        asyncio.Future.add_done_callback(owner, finish_disposal)
+    except BaseException:
+        _coverage_failed(attachments, CoverageFaultCode.CALLBACK_REGISTRATION)
+    _before_start(owner, before_start, attachments)
+    if not gate.done():
+        gate.set_result(None)
+    return owner
+
+
+def _create_attached_task[T](
+    coroutine: Coroutine[Any, Any, T],
+    *,
+    operation_attachments: OperationAttachments | None,
+    name: str | None = None,
+    before_start: Callable[[asyncio.Task[T]], None] | None = None,
+    on_unstarted: Callable[[], None] | None = None,
+) -> asyncio.Task[T]:
+    if operation_attachments is None and on_unstarted is None:
+        task = asyncio.create_task(coroutine, name=name)
+        if before_start is not None:
+            before_start(task)
+        return task
+
+    def register(future: asyncio.Future[T]) -> None:
+        assert isinstance(future, asyncio.Task)
+        if before_start is not None:
+            before_start(future)
+
+    result = _gated_owner(
+        coroutine,
+        lambda gated: asyncio.create_task(gated, name=name),
+        operation_attachments,
+        register,
+        on_unstarted,
+    )
+    assert isinstance(result, asyncio.Task)
+    return result
+
+
+def _ensure_attached_future[T](
+    operation: Awaitable[T],
+    *,
+    operation_attachments: OperationAttachments | None,
+    before_start: Callable[[asyncio.Future[T]], None] | None = None,
+) -> asyncio.Future[T]:
+    if operation_attachments is None:
+        future = asyncio.ensure_future(operation)
+        if before_start is not None:
+            before_start(future)
+        return future
+    if isinstance(operation, asyncio.Future):
+        _attach_future(operation, operation_attachments)
+        _before_start(operation, before_start, operation_attachments)
+        return operation
+    if not isawaitable(operation):
+        # Preserve asyncio's synchronous argument validation.
+        return asyncio.ensure_future(operation)
+    if isinstance(operation, Coroutine):
+        coroutine = operation
+    else:
+
+        async def await_operation() -> T:
+            return await operation
+
+        coroutine = await_operation()
+    return _gated_owner(coroutine, asyncio.ensure_future, operation_attachments, before_start)

## apps/core/src/tuntun_core/adapters/openai/poc_voice.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/adapters/openai/poc_voice.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/openai/poc_voice.py
index 3deaa31..64df1b4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/adapters/openai/poc_voice.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/openai/poc_voice.py
@@ -18,30 +18,38 @@ from tuntun_contracts.poc.framing import (
 from tuntun_core.adapters.openai.sol import OpenAISol
 from tuntun_core.adapters.openai.transcribe import OpenAITranscriber
 from tuntun_core.adapters.openai.tts import OPENAI_TTS_SOURCE_FORMAT, OpenAITTS
 from tuntun_core.adapters.poc.fake_voice import ScriptedPttInput, SimulatedEdgeBridge
 from tuntun_core.adapters.poc.pcm16_converter import Pcm16Converter
 from tuntun_core.adapters.reachy.production_ptt import (
     ReachyLivePttSafetyAuthority,
     ReachyLivePttSafetyBridge,
     ReachyLiveVoiceTurn,
     ReachyLiveVoiceTurnFactory,
+    _add_cleanup_note,
+    _close_live_voice_execution,
 )
+from tuntun_core.services.poc.deadlines import _capture_asyncio_future
 from tuntun_core.services.poc.live_voice_turn import LiveCloudVoiceTurnPipeline
 from tuntun_core.services.poc.ports import CorePttEvent, MonotonicClock
 from tuntun_core.services.poc.production_live_attempts import (
     LiveVoicePolicySnapshot,
     ProductionLiveVoiceAttemptFactory,
 )
 from tuntun_core.services.poc.production_tts import ProductionTtsSegmentFactory
+from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
 from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
-from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    OperationAttachments,
+    PrivacyOperationTracker,
+)
 from tuntun_core.services.providers.attempts import AttemptRunner
 from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
 from tuntun_core.services.providers.output_pipeline import (
     BoundedSentenceSegmenter,
     OutputContext,
     OutputPipeline,
 )
 from tuntun_core.services.providers.redactor import Redactor
 from tuntun_core.services.resilience import ProductionResilienceRuntime, ProviderCircuitKey
 
@@ -67,102 +75,145 @@ class _LoopMonotonicClock:
     def now(self) -> float:
         return self._loop.time()
 
     async def sleep_until(self, deadline: float) -> None:
         await asyncio.sleep(max(0.0, deadline - self.now()))
 
 
 class OpenAITurnTransport:
     """Close exactly the OpenAI client owned by one voice turn."""
 
-    __slots__ = ("_close", "_closed", "_lock", "_turn_id")
+    __slots__ = (
+        "_close",
+        "_close_future",
+        "_closed",
+        "_lock",
+        "_operation_attachments",
+        "_turn_id",
+    )
 
-    def __init__(self, client: Any, *, turn_id: UUID) -> None:
+    def __init__(
+        self,
+        client: Any,
+        *,
+        turn_id: UUID,
+        operation_attachments: OperationAttachments | None = None,
+    ) -> None:
         close = getattr(client, "close", None)
         if not callable(close):
             raise TypeError("openai_turn_client_close_required")
         if type(turn_id) is not UUID or turn_id.int == 0:
             raise ValueError("openai_turn_id_invalid")
         self._close = cast(Callable[[], object], close)
         self._turn_id = turn_id
         self._lock = asyncio.Lock()
         self._closed = False
+        self._operation_attachments = operation_attachments
+        self._close_future: asyncio.Future[object] | None = None
 
     async def close_active_transport(self, *, turn_id: UUID) -> None:
         if type(turn_id) is not UUID or turn_id != self._turn_id:
             raise PermissionError("openai_turn_transport_mismatch")
         await self._close_once()
 
     async def aclose(self) -> None:
         await self._close_once()
 
     async def _close_once(self) -> None:
         async with self._lock:
             if self._closed:
                 return
-            candidate = self._close()
+            candidate = self._close_future if self._close_future is not None else self._close()
             if not isawaitable(candidate):
                 raise TypeError("openai_turn_client_close_invalid")
-            result = await candidate
+            if self._operation_attachments is not None and isinstance(candidate, asyncio.Future):
+                # Keep the borrowed original across observer cancellation and
+                # retries; wrapper completion cannot prove client closure.
+                if self._close_future is None:
+                    self._close_future = candidate
+                    try:
+                        self._operation_attachments.retain(candidate)
+                    except BaseException:
+                        self._operation_attachments.coverage_failed(
+                            code=CoverageFaultCode.ATTACHMENT_FAILED
+                        )
+                outcome = await _capture_asyncio_future(candidate)
+                if outcome.error is not None:
+                    raise outcome.error
+                result = outcome.value
+            else:
+                result = await candidate
             if result is not None:
                 raise RuntimeError("openai_turn_client_close_invalid")
             self._closed = True
 
     def __repr__(self) -> str:
         return "OpenAITurnTransport()"
 
 
 class _OpenAITurnFinalizer:
-    __slots__ = ("_done", "_lock", "_sessions", "_transport", "_turn_id")
+    __slots__ = ("_done", "_execution", "_lock", "_sessions", "_transport", "_turn_id")
 
     def __init__(
         self,
         *,
         transport: OpenAITurnTransport,
         sessions: Any,
         turn_id: UUID,
+        execution: PttExecutionPhase | None = None,
     ) -> None:
         self._transport = transport
+        self._execution = execution
         self._sessions = sessions
         self._turn_id = turn_id
         self._lock = asyncio.Lock()
         self._done = False
 
     async def finalize(self, outcome: PttSessionOutcome | None) -> None:
         if outcome is not None and type(outcome) is not PttSessionOutcome:
             raise ValueError("openai_turn_outcome_invalid")
         async with self._lock:
             if self._done:
                 return
             primary: BaseException | None = None
-            try:
-                await self._transport.aclose()
-            except BaseException as error:
-                primary = error
-            successful = outcome is PttSessionOutcome.COMPLETED and primary is None
+            if self._execution is None:
+                try:
+                    await self._transport.aclose()
+                except BaseException as error:
+                    primary = error
+                successful = outcome is PttSessionOutcome.COMPLETED and primary is None
+            else:
+                report = self._execution.require_closed()
+                primary = report.cancellation if report.cancellation is not None else report.error
+                successful = (
+                    outcome is PttSessionOutcome.COMPLETED
+                    and report.complete
+                    and not report.seal_requested
+                    and primary is None
+                )
             try:
                 if successful:
                     finished = await self._sessions.finish(self._turn_id)
                     if finished is not True:
                         raise RuntimeError("openai_turn_finish_incomplete")
                 else:
                     cancelled = await self._sessions.cancel(
                         self._turn_id,
                         _LIVE_TURN_FAILED,
                     )
                     if cancelled is not None:
                         raise RuntimeError("openai_turn_cancel_invalid")
             except BaseException as error:
                 if primary is None:
                     primary = error
                 else:
-                    primary.add_note("additional live session finalization failure")
+                    _add_cleanup_note(primary, "additional live session finalization failure")
             if primary is not None:
                 raise primary from None
             self._done = True
 
 
 class OpenAILiveVoiceTurnFactory:
     """Compose one real, governed OpenAI voice pipeline after session admission."""
 
     def __init__(
         self,
@@ -327,23 +378,48 @@ class OpenAILiveVoiceTurnFactory:
             context_session_id=self._context_session_id,
         )
         if (
             getattr(admission, "household_id", None) != self._household_id
             or getattr(admission, "turn_id", None) != turn_id
             or getattr(admission, "context_session_id", None) != self._context_session_id
         ):
             await self._cancel_open(turn_id)
             raise PermissionError("openai_live_session_binding_invalid")
         transport: OpenAITurnTransport | None = None
+        execution: PttExecutionPhase | None = None
         try:
+            if self._operations is not None:
+                binding = self._operations.require_active_turn(
+                    household_id=self._household_id, turn_id=turn_id
+                )
+                execution = PttExecutionPhase(
+                    tracker=self._operations,
+                    binding=binding,
+                    register_cleanup=lambda request: self._sessions.register_ptt_cleanup(
+                        binding, request
+                    ),
+                )
             client = self._client_factory()
-            transport = OpenAITurnTransport(client, turn_id=turn_id)
+            try:
+                transport = OpenAITurnTransport(
+                    client,
+                    turn_id=turn_id,
+                    operation_attachments=execution.attachments if execution is not None else None,
+                )
+            except BaseException:
+                if execution is not None:
+                    execution.attachments.coverage_failed(
+                        code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+                    )
+                raise
+            if execution is not None:
+                execution.install_transport(transport.aclose)
             context = OutputContext(
                 household_id=self._household_id,
                 subject_id=self._subject_id,
                 session_id=self._context_session_id,
                 turn_id=turn_id,
             )
             attempt_runner = AttemptRunner(
                 self._authority,
                 self._budget,
                 self._turn_attempts,
@@ -405,41 +481,53 @@ class OpenAILiveVoiceTurnFactory:
             pipeline = LiveCloudVoiceTurnPipeline(
                 stt=stt,
                 llm=llm,
                 attempt_factory=attempts,
                 attempt_runner=attempt_runner,
                 output_pipeline=output,
                 output_context=context,
                 converter=Pcm16Converter(),
                 tts_source_format=OPENAI_TTS_SOURCE_FORMAT,
                 clock=clock,
+                operation_attachments=execution.attachments if execution is not None else None,
             )
             finalizer = _OpenAITurnFinalizer(
                 transport=transport,
                 sessions=self._sessions,
                 turn_id=turn_id,
+                execution=execution,
             )
+            if execution is not None:
+                execution.ready()
             return ReachyLiveVoiceTurn(
                 pipeline=pipeline,
                 provider_cancellation=transport,
                 finalizer=finalizer.finalize,
+                execution=execution,
             )
         except BaseException as error:
-            if transport is not None:
+            if execution is not None:
+                try:
+                    report = await execution.close_execution()
+                    if report.error is not None or report.cancellation is not None:
+                        _add_cleanup_note(error, "additional live client cleanup failure")
+                except BaseException:
+                    _add_cleanup_note(error, "additional live client cleanup failure")
+            elif transport is not None:
                 try:
                     await transport.aclose()
                 except BaseException:
-                    error.add_note("additional live client cleanup failure")
+                    _add_cleanup_note(error, "additional live client cleanup failure")
             try:
                 await self._cancel_open(turn_id)
             except BaseException:
-                error.add_note("additional live session cleanup failure")
+                _add_cleanup_note(error, "additional live session cleanup failure")
             raise
 
     async def _cancel_open(self, turn_id: UUID) -> None:
         result = await self._sessions.cancel(turn_id, _LIVE_OPEN_FAILED)
         if result is not None:
             raise RuntimeError("openai_live_open_cancel_invalid")
 
 
 async def run_live_cloud_simulated_turn(
     factory: ReachyLiveVoiceTurnFactory,
@@ -468,82 +556,88 @@ async def run_live_cloud_simulated_turn(
     clock = _LoopMonotonicClock()
     lease: ReachyLiveVoiceTurn | None = None
     bridge: SimulatedEdgeBridge | None = None
     outcome: PttSessionOutcome | None = None
     failure: BaseException | None = None
     try:
         candidate = await factory.open(turn_id=turn_id, clock=clock)
         if type(candidate) is not ReachyLiveVoiceTurn:
             raise LiveCloudSimulatedTurnError
         lease = candidate
+        if lease.execution is not None:
+            lease.execution.begin_execution()
         if lease.pipeline.clock is not clock:
             raise LiveCloudSimulatedTurnError
         bridge = await SimulatedEdgeBridge.spawn(
             turn_id=turn_id,
             input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
             capture_pcm=capture_pcm,
             edge_command=edge_command,
         )
         supervisor = CorePttSessionSupervisor(
             input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
             input_port=ScriptedPttInput(input_events),
             bridge=bridge,
             pipeline=lease.pipeline,
             provider_cancellation=lease.provider_cancellation,
             clock=clock,
+            execution=lease.execution,
         )
         outcome = await supervisor.run(turn_id)
     except asyncio.CancelledError as error:
         failure = error
     except LiveCloudSimulatedTurnError as error:
         failure = error
     except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
         failure = LiveCloudSimulatedTurnError()
     except BaseException as error:
         failure = error
     finally:
+        outcome, failure = await _close_live_voice_execution(lease, outcome, failure)
         if lease is not None:
             try:
                 await lease.finalize(outcome if failure is None else None)
             except asyncio.CancelledError as error:
                 if failure is None:
                     failure = error
                 else:
-                    failure.add_note("additional live simulated finalization cancellation")
+                    _add_cleanup_note(
+                        failure, "additional live simulated finalization cancellation"
+                    )
             except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
                 if failure is None:
                     failure = LiveCloudSimulatedTurnError()
                 else:
-                    failure.add_note("additional live simulated finalization failure")
+                    _add_cleanup_note(failure, "additional live simulated finalization failure")
             except BaseException as error:
                 if failure is None:
                     failure = error
                 else:
-                    failure.add_note("additional live simulated finalization failure")
+                    _add_cleanup_note(failure, "additional live simulated finalization failure")
         if bridge is not None:
             try:
                 await bridge.close()
             except asyncio.CancelledError as error:
                 if failure is None:
                     failure = error
                 else:
-                    failure.add_note("additional live simulated bridge cancellation")
+                    _add_cleanup_note(failure, "additional live simulated bridge cancellation")
             except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
                 if failure is None:
                     failure = LiveCloudSimulatedTurnError()
                 else:
-                    failure.add_note("additional live simulated bridge failure")
+                    _add_cleanup_note(failure, "additional live simulated bridge failure")
             except BaseException as error:
                 if failure is None:
                     failure = error
                 else:
-                    failure.add_note("additional live simulated bridge failure")
+                    _add_cleanup_note(failure, "additional live simulated bridge failure")
     if failure is not None:
         raise failure from None
     if type(outcome) is not PttSessionOutcome:
         raise LiveCloudSimulatedTurnError
     return outcome
 
 
 __all__ = [
     "LiveCloudSimulatedTurnError",
     "OpenAILiveVoiceTurnFactory",

## tests/unit/poc/test_session_deadlines.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_session_deadlines.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_session_deadlines.py
index e2493fd..cda6c0d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_session_deadlines.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_session_deadlines.py
@@ -1,29 +1,36 @@
 from __future__ import annotations
 
 import asyncio
 import gc
 import sys
 from collections.abc import Awaitable, Coroutine
 from contextlib import suppress
 from typing import Any, cast
+from uuid import uuid4
 from weakref import ref
 
 import pytest
 from tuntun_core.services.poc import deadlines as deadline_module
+from tuntun_core.services.poc import operation_tasks
 from tuntun_core.services.poc.deadlines import (
     DeadlineCleanupIncomplete,
     DeadlineClockError,
     DeadlineExceeded,
     DeadlineGuard,
     masks_cleanup_incomplete,
 )
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    OperationAttachments,
+    PrivacyOperationTracker,
+)
 
 
 class _FatalProbe(BaseException):
     pass
 
 
 class _HookedFatal(BaseException):
     def __setattr__(self, name: str, value: object) -> None:
         if name in {"__cause__", "__context__", "__traceback__", "__suppress_context__"}:
             raise RuntimeError(f"private-hook-{name}")
@@ -39,27 +46,713 @@ class _Clock:
 
     def now(self) -> float:
         return self.current
 
     async def sleep_until(self, deadline: float) -> None:
         self.sleep_entered.set()
         await self.release_sleep.wait()
         self.current = deadline if self.wake_at is None else self.wake_at
 
 
+@pytest.mark.asyncio
+async def test_guard_original_future_survives_invalid_deadline_until_actual_completion() -> None:
+    class UnhashableFuture(asyncio.Future[None]):
+        __hash__ = None  # type: ignore[assignment]
+
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    original = UnhashableFuture()
+    try:
+        with pytest.raises(DeadlineCleanupIncomplete):
+            await guard.run(original, deadline=float("nan"))
+        assert not asyncio.Future.done(original)
+        assert not asyncio.Future.cancelled(original)
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+        original.set_result(None)
+        await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+    finally:
+        if not asyncio.Future.done(original):
+            original.set_result(None)
+        lease.finish_body()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("factory_kind", ["default", "custom", "eager"])
+@pytest.mark.parametrize("helper", ["create", "ensure"])
+async def test_attached_task_gate_registers_before_body_with_actual_factory(
+    factory_kind: str, helper: str
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    calls: list[object] = []
+    registered: list[asyncio.Future[int]] = []
+
+    def factory(
+        loop: asyncio.AbstractEventLoop, coroutine: Any, **kwargs: Any
+    ) -> asyncio.Task[Any]:
+        calls.append(coroutine)
+        return asyncio.Task(coroutine, loop=loop, eager_start=factory_kind == "eager", **kwargs)
+
+    async def body() -> int:
+        assert registered == [asyncio.current_task()]
+        child = loop.create_future()
+        lease.attachments.retain(child)
+        child.set_result(None)
+        return 42
+
+    if factory_kind != "default":
+        loop.set_task_factory(factory)
+    try:
+        if helper == "create":
+            task = operation_tasks._create_attached_task(
+                body(),
+                operation_attachments=lease.attachments,
+                name="ptt-gated-probe",
+                before_start=registered.append,
+            )
+            assert task.get_name() == "ptt-gated-probe"
+        else:
+            task = operation_tasks._ensure_attached_future(
+                body(), operation_attachments=lease.attachments, before_start=registered.append
+            )
+        assert isinstance(task, asyncio.Task)
+        assert len(calls) == (0 if factory_kind == "default" else 1)
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        assert await task == 42
+        await drain.wait(deadline=loop.time() + 1)
+    finally:
+        loop.set_task_factory(previous)
+        lease.finish_body()
+
+
+@pytest.mark.asyncio
+async def test_attached_helpers_preserve_future_identity_and_close_unstarted_coroutine() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    future = asyncio.get_running_loop().create_future()
+    assert guard._ensure_attached_future(future) is future
+    ran = False
+
+    async def body() -> None:
+        nonlocal ran
+        ran = True
+
+    coroutine = body()
+    task = guard._create_attached_task(coroutine)
+    task.cancel()
+    with pytest.raises(asyncio.CancelledError):
+        await task
+    assert not ran
+    assert coroutine.cr_frame is None
+    future.set_result(None)
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+
+
+@pytest.mark.asyncio
+async def test_attached_factory_failure_closes_coroutine_without_retry() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    error = RuntimeError("factory-probe")
+    calls = 0
+
+    def factory(
+        loop: asyncio.AbstractEventLoop, coroutine: Any, **kwargs: Any
+    ) -> asyncio.Task[Any]:
+        nonlocal calls
+        calls += 1
+        raise error
+
+    coroutine = _coroutine(None)
+    loop.set_task_factory(factory)
+    try:
+        with pytest.raises(RuntimeError) as caught:
+            operation_tasks._create_attached_task(
+                coroutine, operation_attachments=lease.attachments
+            )
+        assert caught.value is error
+        assert calls == 1
+        assert coroutine.cr_frame is None
+    finally:
+        loop.set_task_factory(previous)
+        lease.finish_body()
+
+
+@pytest.mark.asyncio
+async def test_attached_guard_work_factory_failure_closes_original_coroutine() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    error = RuntimeError("work-factory-probe")
+
+    def factory(
+        loop: asyncio.AbstractEventLoop, coroutine: Any, **kwargs: Any
+    ) -> asyncio.Task[Any]:
+        raise error
+
+    operation = _coroutine(None)
+    loop.set_task_factory(factory)
+    try:
+        with pytest.raises(RuntimeError) as caught:
+            await guard.run(operation, deadline=10.0)
+        assert caught.value is error
+        assert operation.cr_frame is None
+    finally:
+        loop.set_task_factory(previous)
+        operation.close()
+        lease.finish_body()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("cleanup_kind", ["discard", "owned"])
+@pytest.mark.parametrize("failure", ["reject", "cancel-before-start"])
+async def test_guard_cleanup_start_failure_disposes_original_resource(
+    cleanup_kind: str, failure: str
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    rejection = RuntimeError("cleanup-factory-rejected")
+    primary = _FatalProbe("timer-factory-rejected")
+    calls: list[str] = []
+    owners: list[asyncio.Task[Any]] = []
+    ran = False
+
+    async def resource(candidate: bytearray) -> None:
+        nonlocal ran
+        ran = True
+        await asyncio.Event().wait()
+        candidate.clear()
+
+    operation = resource(bytearray(b"private-synthetic-resource"))
+
+    def factory(
+        loop: asyncio.AbstractEventLoop, coroutine: Any, **kwargs: Any
+    ) -> asyncio.Task[Any]:
+        actual = coroutine.cr_frame.f_locals["coroutine"]
+        name = actual.cr_code.co_name
+        calls.append(name)
+        if name == "capture_timer":
+            raise primary
+        if name in {"dispose", "cleanup"} and failure == "reject":
+            raise rejection
+        task = asyncio.Task(coroutine, loop=loop, **kwargs)
+        owners.append(task)
+        if name in {"capture", "dispose", "cleanup"}:
+            task.cancel("prestart-resource-probe")
+        return task
+
+    loop.set_task_factory(factory)
+    try:
+        with pytest.raises(BaseException) as caught:
+            await guard.run(operation, deadline=float("nan") if cleanup_kind == "discard" else 10)
+        if cleanup_kind == "owned":
+            assert caught.value is primary
+        elif failure == "reject":
+            assert caught.value is rejection
+        else:
+            assert isinstance(caught.value, DeadlineCleanupIncomplete)
+        assert not ran
+        assert operation.cr_frame is None
+        assert calls == (
+            ["dispose"] if cleanup_kind == "discard" else ["capture", "capture_timer", "cleanup"]
+        )
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        if cleanup_kind == "owned":
+            assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+            with pytest.raises(RuntimeError):
+                drain.require_drained()
+        else:
+            await drain.wait(deadline=loop.time() + 1)
+    finally:
+        loop.set_task_factory(previous)
+        await asyncio.gather(*owners, return_exceptions=True)
+        operation.close()
+        lease.finish_body()
+
+
+@pytest.mark.asyncio
+async def test_guard_discard_rejection_does_not_close_started_borrowed_coroutine() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    finalized: list[bool] = []
+
+    async def resource() -> None:
+        try:
+            await asyncio.sleep(0)
+        finally:
+            finalized.append(True)
+
+    operation = resource()
+    operation.send(None)
+    rejection = RuntimeError("discard-rejected")
+
+    def reject(loop: asyncio.AbstractEventLoop, coroutine: Any, **kwargs: Any) -> Any:
+        raise rejection
+
+    loop.set_task_factory(reject)
+    try:
+        with pytest.raises(RuntimeError) as caught:
+            await guard.run(operation, deadline=float("nan"))
+        assert caught.value is rejection
+        assert operation.cr_frame is not None
+        assert not finalized
+        assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        with pytest.raises(RuntimeError):
+            drain.require_drained()
+    finally:
+        loop.set_task_factory(previous)
+        operation.close()
+        lease.finish_body()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("secondary_kind", ["ordinary", "scalar", "cancellation"])
+@pytest.mark.parametrize("caller_cancelled", [False, True])
+async def test_initial_scalar_clock_error_precedes_discard_factory_rejection(
+    secondary_kind: str, caller_cancelled: bool
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    primary = _FatalProbe("initial-clock-primary")
+    secondary = {
+        "ordinary": RuntimeError("discard-factory-secondary"),
+        "scalar": _FatalProbe("discard-factory-secondary"),
+        "cancellation": asyncio.CancelledError("discard-factory-secondary"),
+    }[secondary_kind]
+    owner = asyncio.current_task()
+    assert owner is not None
+
+    class Clock(_Clock):
+        def now(self) -> float:
+            if caller_cancelled:
+                owner.cancel("actual-owner-cancellation")
+            raise primary
+
+    guard = DeadlineGuard(Clock(), operation_attachments=lease.attachments)
+    original = _coroutine(bytearray(b"synthetic-clock-disposal"))
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    calls = 0
+
+    def reject(loop: asyncio.AbstractEventLoop, coroutine: Any, **kwargs: Any) -> Any:
+        nonlocal calls
+        calls += 1
+        raise secondary
+
+    loop.set_task_factory(reject)
+    try:
+        with pytest.raises(BaseException) as caught:
+            await guard.run(original, deadline=10)
+        assert caught.value is not secondary
+        if caller_cancelled:
+            assert isinstance(caught.value, asyncio.CancelledError)
+            assert caught.value.args == ("actual-owner-cancellation",)
+        else:
+            assert caught.value is primary
+        assert calls == 1
+        assert original.cr_frame is None
+        assert tracker._fault is None
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        drain.require_drained()
+    finally:
+        loop.set_task_factory(previous)
+        original.close()
+        lease.finish_body()
+        if caller_cancelled:
+            owner.uncancel()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("tracked", [False, True])
+@pytest.mark.parametrize("factory_kind", ["default", "custom", "eager"])
+@pytest.mark.parametrize("cancel", [False, True])
+async def test_nested_prestart_disposal_is_once_only_and_retained(
+    tracked: bool, factory_kind: str, cancel: bool, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    original = _coroutine(bytearray(b"synthetic-frame"))
+    hook_calls: list[bool] = []
+    factory_calls: list[object] = []
+    premature: list[bool] = []
+
+    def dispose_nested() -> None:
+        hook_calls.append(True)
+        original.close()
+
+    async def cleanup() -> None:
+        original.close()
+
+    def install(future: asyncio.Future[Any], callback: Any) -> None:
+        def inspect_after_registry(done: asyncio.Future[Any]) -> None:
+            callback(done)
+            try:
+                drain.require_drained()
+            except RuntimeError:
+                premature.append(False)
+            else:
+                premature.append(original.cr_frame is not None)
+
+        asyncio.Future.add_done_callback(future, inspect_after_registry)
+
+    def factory(
+        loop: asyncio.AbstractEventLoop, coroutine: Any, **kwargs: Any
+    ) -> asyncio.Task[Any]:
+        factory_calls.append(coroutine)
+        return asyncio.Task(coroutine, loop=loop, eager_start=factory_kind == "eager", **kwargs)
+
+    monkeypatch.setattr(
+        PrivacyOperationTracker, "_install_retained_callback", staticmethod(install)
+    )
+    if factory_kind != "default":
+        loop.set_task_factory(factory)
+    try:
+        task = operation_tasks._create_attached_task(
+            cleanup(),
+            operation_attachments=lease.attachments if tracked else None,
+            on_unstarted=dispose_nested,
+            name="nested-disposal-owner",
+        )
+        assert task.get_name() == "nested-disposal-owner"
+        if cancel:
+            task.cancel("first")
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        if cancel:
+            with pytest.raises(asyncio.CancelledError) as caught:
+                await task
+            assert caught.value.args == ("first",)
+        else:
+            await task
+        assert hook_calls == ([True] if cancel else [])
+        assert original.cr_frame is None
+        assert factory_calls == ([] if factory_kind == "default" else [task.get_coro()])
+        assert premature == ([False] if tracked else [])
+        await drain.wait(deadline=loop.time() + 1)
+    finally:
+        loop.set_task_factory(previous)
+        original.close()
+        lease.finish_body()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("failure", ["reject", "cancel-before-start"])
+async def test_nested_disposal_failure_keeps_primary_and_faults(failure: str) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    primary = asyncio.CancelledError("creation-first")
+    calls: list[bool] = []
+    wrapper = _coroutine(None)
+
+    def failed_disposal() -> None:
+        calls.append(True)
+        raise _FatalProbe("nested-close-failed")
+
+    def reject(loop: asyncio.AbstractEventLoop, coroutine: Any, **kwargs: Any) -> Any:
+        raise primary
+
+    try:
+        if failure == "reject":
+            loop.set_task_factory(reject)
+            with pytest.raises(asyncio.CancelledError) as caught:
+                operation_tasks._create_attached_task(
+                    wrapper, operation_attachments=lease.attachments, on_unstarted=failed_disposal
+                )
+            assert caught.value is primary
+        else:
+            task = operation_tasks._create_attached_task(
+                wrapper, operation_attachments=lease.attachments, on_unstarted=failed_disposal
+            )
+            task.cancel("owner-first")
+            with pytest.raises(asyncio.CancelledError) as caught:
+                await task
+            assert caught.value.args == ("owner-first",)
+        assert calls == [True]
+        assert wrapper.cr_frame is None
+        assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        with pytest.raises(RuntimeError):
+            drain.require_drained()
+    finally:
+        loop.set_task_factory(previous)
+        lease.finish_body()
+
+
+@pytest.mark.asyncio
+async def test_guard_discard_factory_rejection_preserves_original_cancellation() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    primary = asyncio.CancelledError("original-owner-cancellation")
+    original = _coroutine(bytearray(b"synthetic-candidate"))
+
+    def reject(loop: asyncio.AbstractEventLoop, coroutine: Any, **kwargs: Any) -> Any:
+        raise RuntimeError("secondary-factory-rejection")
+
+    loop.set_task_factory(reject)
+    try:
+        with pytest.raises(asyncio.CancelledError) as caught:
+            await guard._discard(original, deadline=loop.time() + 1, owner_cancellation=primary)
+        assert caught.value is primary
+        assert original.cr_frame is None
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        drain.require_drained()
+    finally:
+        loop.set_task_factory(previous)
+        original.close()
+        lease.finish_body()
+
+
+@pytest.mark.asyncio
+async def test_attached_prestart_disposal_reserves_processing_before_future_done(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    operation = _coroutine(None)
+    premature: list[bool] = []
+
+    def install(future: asyncio.Future[Any], callback: Any) -> None:
+        def inspect_after_registry_done(done: asyncio.Future[Any]) -> None:
+            callback(done)
+            try:
+                drain.require_drained()
+            except RuntimeError:
+                premature.append(False)
+            else:
+                premature.append(operation.cr_frame is not None)
+
+        asyncio.Future.add_done_callback(future, inspect_after_registry_done)
+
+    monkeypatch.setattr(
+        PrivacyOperationTracker, "_install_retained_callback", staticmethod(install)
+    )
+    task = operation_tasks._create_attached_task(operation, operation_attachments=lease.attachments)
+    task.cancel()
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    with pytest.raises(asyncio.CancelledError):
+        await task
+    assert premature == [False]
+    assert operation.cr_frame is None
+    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+
+
+@pytest.mark.asyncio
+async def test_attached_failed_unstarted_disposal_faults_without_replacing_cancellation() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    operation = _started_coroutine_whose_close_raises()
+    task = operation_tasks._create_attached_task(operation, operation_attachments=lease.attachments)
+    task.cancel("first-cancellation")
+    with pytest.raises(asyncio.CancelledError) as caught:
+        await task
+    assert caught.value.args == ("first-cancellation",)
+    assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    with pytest.raises(RuntimeError):
+        drain.require_drained()
+
+
+@pytest.mark.asyncio
+async def test_attached_foreign_loop_future_faults_without_cancelling_or_replacing_it() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    foreign_loop = asyncio.new_event_loop()
+    future = foreign_loop.create_future()
+    try:
+        assert (
+            operation_tasks._ensure_attached_future(future, operation_attachments=lease.attachments)
+            is future
+        )
+        assert not future.done()
+        assert not future.cancelled()
+        assert tracker._fault is not None
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        with pytest.raises(RuntimeError):
+            drain.require_drained()
+    finally:
+        future.set_result(None)
+        lease.finish_body()
+        foreign_loop.close()
+
+
 async def _forever(finalized: asyncio.Event) -> None:
     try:
         await asyncio.Event().wait()
     finally:
         finalized.set()
 
 
+@pytest.mark.asyncio
+async def test_attached_guard_hook_failure_preserves_unhashable_quarantine(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    class UnhashableFuture(asyncio.Future[None]):
+        __hash__ = None  # type: ignore[assignment]
+
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    future = UnhashableFuture()
+
+    def fail(*args: Any, **kwargs: Any) -> None:
+        raise RuntimeError("attachment-probe")
+
+    monkeypatch.setattr(OperationAttachments, "retain", fail)
+    try:
+        with pytest.raises(DeadlineCleanupIncomplete):
+            await guard.run(future, deadline=float("nan"))
+        assert guard._fallback_quarantine[id(future)] is future
+        assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
+        assert not future.cancelled()
+    finally:
+        future.set_result(None)
+        lease.finish_body()
+    await asyncio.sleep(0)
+    assert id(future) not in guard._fallback_quarantine
+
+
+@pytest.mark.asyncio
+async def test_attached_guard_reclaims_small_capacity_across_repeated_tasks() -> None:
+    tracker = PrivacyOperationTracker(None, max_retained_records=1)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    for index in range(140):
+        assert await guard._create_attached_task(_coroutine(index)) == index
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+    assert tracker._fault is None
+
+
+@pytest.mark.asyncio
+async def test_attached_before_start_failure_faults_but_releases_body() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+
+    def fail(task: asyncio.Task[None]) -> None:
+        raise RuntimeError("callback-probe")
+
+    task = operation_tasks._create_attached_task(
+        _coroutine(None), operation_attachments=lease.attachments, before_start=fail
+    )
+    assert await task is None
+    assert tracker._fault is CoverageFaultCode.CALLBACK_REGISTRATION
+    lease.finish_body()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("failure", ["callback-registration", "processor"])
+async def test_attached_guard_completion_failures_remain_sticky(
+    failure: str, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    future = asyncio.get_running_loop().create_future()
+
+    if failure == "callback-registration":
+        monkeypatch.setattr(deadline_module, "_trusted_add_done_callback", lambda *args: False)
+    else:
+
+        def fail(*args: Any, **kwargs: Any) -> Any:
+            raise RuntimeError("completion-probe")
+
+        monkeypatch.setattr(DeadlineGuard, "_observe_terminal", fail)
+    guard._ensure_attached_future(future)
+    future.set_result(None)
+    await asyncio.sleep(0)
+    assert tracker._fault is (
+        CoverageFaultCode.CALLBACK_REGISTRATION
+        if failure == "callback-registration"
+        else CoverageFaultCode.COMPLETION_PROCESSING_FAILED
+    )
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    with pytest.raises(RuntimeError):
+        drain.require_drained()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("api", ["run", "cancel-one", "cancel-many"])
+async def test_attached_guard_rejects_current_owner_before_retention(api: str) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    task = asyncio.current_task()
+    assert task is not None
+    with pytest.raises(DeadlineCleanupIncomplete if api == "run" else ValueError):
+        if api == "run":
+            await guard.run(task, deadline=float("nan"))
+        elif api == "cancel-one":
+            await guard.cancel_and_observe(task)
+        else:
+            await guard.cancel_many(task)
+    assert tracker._fault is None
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    drain.require_drained()
+
+
 async def _settle_after_loaded_loop_cancellation(
     entered: asyncio.Event,
     finalized: asyncio.Event,
 ) -> None:
     entered.set()
     try:
         await asyncio.Event().wait()
     except asyncio.CancelledError:
         # A loaded Intel event loop can take materially longer than one scheduler
         # tick to run ordinary task finalizers, even when they do not suppress

## tests/unit/poc/test_openai_poc_voice.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_openai_poc_voice.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_openai_poc_voice.py
index 3c4b690..c7435be 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_openai_poc_voice.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_openai_poc_voice.py
@@ -1,15 +1,17 @@
 from __future__ import annotations
 
 import asyncio
 import gc
+from contextlib import asynccontextmanager, suppress
 from datetime import UTC, datetime
+from pathlib import Path
 from types import SimpleNamespace
 from typing import cast
 from uuid import UUID, uuid4
 from weakref import ref
 
 import pytest
 import tuntun_core.adapters.openai.poc_voice as poc_voice
 import tuntun_core.adapters.reachy.production_ptt as production_ptt
 from tuntun_contracts.base import Sensitivity
 from tuntun_contracts.poc.framing import PttErrorReason, PttSafetyReceipt, PttSessionOutcome
@@ -18,42 +20,51 @@ from tuntun_core.adapters.openai.poc_voice import (
     LiveCloudSimulatedTurnError,
     OpenAILiveVoiceTurnFactory,
     OpenAITurnTransport,
     run_live_cloud_simulated_turn,
 )
 from tuntun_core.adapters.openai.sol import OpenAISol
 from tuntun_core.adapters.openai.transcribe import OpenAITranscriber
 from tuntun_core.adapters.openai.tts import OpenAITTS
 from tuntun_core.adapters.reachy.production_ptt import ReachyLiveVoiceTurn
 from tuntun_core.services.poc.live_voice_turn import LiveCloudVoiceTurnPipeline
+from tuntun_core.services.poc.operation_tasks import _create_attached_task
 from tuntun_core.services.poc.production_live_attempts import LiveVoicePolicySnapshot
 from tuntun_core.services.poc.production_tts import ProductionTtsSegmentFactory
-from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
+from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    PrivacyOperationTracker,
+)
 from tuntun_core.services.providers.attempts import AttemptRunner, TransientProviderError
 from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
 from tuntun_core.services.providers.output_pipeline import (
     BoundedSentenceSegmenter,
     OutputPipeline,
 )
 from tuntun_core.services.providers.redactor import Redactor
 from tuntun_core.services.resilience import (
     ProductionResilienceRuntime,
     ProviderCircuitKey,
     build_production_resilience_runtime,
 )
 from tuntun_core.services.sessions.manager import SessionManager
 from tuntun_core.services.sessions.turn_coordinator import (
     CoordinatorState,
     SafetyBlockedError,
     TurnCoordinator,
 )
 
+from tests.fixtures.reachy_a05_commissioning import private_repository, publish_state_with_status
+from tests.integration.test_native_session_admission import _authority
+from tests.integration.test_turn_cancellation import _BudgetFake, _ReachyFake
+
 HOUSEHOLD_ID = UUID(int=401)
 SUBJECT_ID = UUID(int=402)
 SESSION_ID = UUID(int=403)
 TURN_ID = UUID(int=404)
 NOW = datetime(2026, 9, 9, 9, tzinfo=UTC)
 ROOT = b"v" * 32
 KEY_ID = "phase1-openai-live-v1"
 
 
 class _MonotonicClock:
@@ -110,20 +121,57 @@ class _Sessions:
 class _Client:
     def __init__(self, events: list[str]) -> None:
         self.events = events
         self.close_calls = 0
 
     async def close(self) -> None:
         self.events.append("client.close")
         self.close_calls += 1
 
 
+class _TrackedSessions(SessionManager):
+    def __init__(self, coordinator: TurnCoordinator, events: list[str]) -> None:
+        super().__init__(coordinator)
+        self.events = events
+        self.finished: list[UUID] = []
+        self.cancelled: list[tuple[UUID, str]] = []
+
+    async def open(self, *args: object, **kwargs: object) -> object:
+        self.events.append("session.open")
+        return await super().open(*args, **kwargs)
+
+    async def finish(self, turn_id: UUID) -> bool:
+        self.events.append("session.finish")
+        self.finished.append(turn_id)
+        return await super().finish(turn_id)
+
+    async def cancel(self, turn_id: UUID, reason: str) -> None:
+        self.events.append("session.cancel")
+        self.cancelled.append((turn_id, reason))
+        await super().cancel(turn_id, reason)
+
+
+def _tracked_sessions(events: list[str], *, native: bool = False):
+    authority = _authority() if native else None
+    tracker = PrivacyOperationTracker(authority)
+    budget, reachy = _BudgetFake(), _ReachyFake()
+    coordinator = TurnCoordinator(
+        budget,
+        reachy,
+        _CoordinatorClock(),
+        privacy_authority=authority,
+        operations=tracker,
+        tracked_join_timeout=0.05,
+    )
+    return tracker, _TrackedSessions(coordinator, events), coordinator, budget, reachy
+
+
 class _Gateway:
     async def send(self, *_args: object, **_kwargs: object) -> object:
         raise AssertionError
 
     def open_stream(self, *_args: object, **_kwargs: object) -> object:
         raise AssertionError
 
 
 class _Authority:
     async def authorize(self, *_args: object, **_kwargs: object) -> object:
@@ -856,29 +904,28 @@ def test_live_factory_requires_exact_resilience_runtime() -> None:
         _live_factory(
             sessions=_Sessions([]),
             client_factory=lambda: _Client([]),
             resilience=object(),  # type: ignore[arg-type]
         )
 
 
 @pytest.mark.asyncio
 async def test_live_factory_composes_exact_production_pipeline_after_session_admission() -> None:
     events: list[str] = []
-    sessions = _Sessions(events)
+    operations, sessions, _, _, _ = _tracked_sessions(events)
     client = _Client(events)
 
     def build_client() -> _Client:
         events.append("client.open")
         return client
 
     resilience = _resilience()
-    operations = PrivacyOperationTracker(None)
     lease = await _live_factory(
         sessions=sessions,
         client_factory=build_client,
         resilience=resilience,
         operations=operations,
     ).open(turn_id=TURN_ID, clock=_MonotonicClock())
 
     assert events == ["session.open", "client.open"]
     assert type(lease.pipeline) is LiveCloudVoiceTurnPipeline
     assert type(lease.pipeline._stt) is OpenAITranscriber
@@ -897,33 +944,964 @@ async def test_live_factory_composes_exact_production_pipeline_after_session_adm
     assert (
         lease.pipeline._stt._provider_circuit_breaker
         is resilience.provider_circuit_breakers[stt_key]
     )
     assert lease.pipeline._attempt_runner._provider_circuit_breakers == {
         reasoning_key: resilience.provider_circuit_breakers[reasoning_key],
         tts_key: resilience.provider_circuit_breakers[tts_key],
     }
     assert stt_key not in lease.pipeline._attempt_runner._provider_circuit_breakers
 
+    assert lease.execution is not None
+    assert lease.pipeline._deadlines._operation_attachments is lease.execution.attachments
+    await lease.execution.close_execution()
     await lease.finalize(PttSessionOutcome.COMPLETED)
 
     assert events == [
         "session.open",
         "client.open",
         "client.close",
         "session.finish",
     ]
     assert client.close_calls == 1
     assert sessions.finished == [TURN_ID]
     assert sessions.cancelled == []
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("native", (False, True))
+async def test_tracked_factory_owns_allocation_and_final_transport_close(native: bool) -> None:
+    events: list[str] = []
+    tracker, sessions, coordinator, budget, _ = _tracked_sessions(events, native=native)
+    started, release = asyncio.Event(), asyncio.Event()
+    opened = asyncio.Event()
+    close_reports = []
+    turns = []
+
+    class Client(_Client):
+        async def close(self) -> None:
+            started.set()
+            await release.wait()
+            await super().close()
+
+    client = Client(events)
+
+    def build_client() -> Client:
+        binding = tracker.require_active_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID)
+        with pytest.raises(RuntimeError, match="operation_self_join"):
+            tracker.require_not_joining(binding, asyncio.current_task())
+        return client
+
+    async def owner() -> None:
+        turn = await _live_factory(
+            sessions=sessions,
+            client_factory=build_client,
+            operations=tracker,
+        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+        turns.append(turn)
+        assert turn.execution is not None
+        assert turn.pipeline._deadlines._operation_attachments is turn.execution.attachments
+        turn.execution.begin_execution()
+        opened.set()
+        close_reports.append(await turn.execution.close_execution())
+
+    work = asyncio.create_task(owner())
+    opened_wait = asyncio.create_task(opened.wait())
+    completion = None
+    try:
+        async with asyncio.timeout(2):
+            await asyncio.wait({work, opened_wait}, return_when=asyncio.FIRST_COMPLETED)
+            if work.done():
+                await work
+            await started.wait()
+        completion = asyncio.create_task(sessions.cancel(TURN_ID, "privacy"))
+        for _ in range(100):
+            if coordinator.state is CoordinatorState.CANCELLING:
+                break
+            await asyncio.sleep(0)
+        assert coordinator.state is CoordinatorState.CANCELLING
+        assert not completion.done() and not work.done()
+        assert not budget.reconciliations
+        release.set()
+        await work
+        await completion
+        report = close_reports[0]
+        assert report.complete and report.seal_requested
+        assert report.error is None and report.cancellation is None
+        await asyncio.create_task(turns[0].finalize(PttSessionOutcome.COMPLETED))
+        assert client.close_calls == 1
+        assert sessions.finished == []
+        assert coordinator.state is CoordinatorState.IDLE
+    finally:
+        release.set()
+        opened_wait.cancel()
+        await asyncio.gather(
+            work,
+            opened_wait,
+            *(() if completion is None else (completion,)),
+            return_exceptions=True,
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("native", (False, True))
+@pytest.mark.parametrize("early_return", (False, True))
+@pytest.mark.parametrize("terminal", ("success", "error", "cancel"))
+async def test_factory_transport_retains_original_close_future_until_real_terminal(
+    native: bool, early_return: bool, terminal: str
+) -> None:
+    tracker, sessions, coordinator, budget, _ = _tracked_sessions([], native=native)
+    started = asyncio.Event()
+    turns = []
+    reports = []
+    failure = RuntimeError("synthetic-client-close")
+
+    class EarlyFuture(asyncio.Future[None]):
+        def __await__(self):
+            if False:
+                yield
+            return None
+
+        def done(self):
+            raise AssertionError("subclass done must not prove terminal completion")
+
+        def result(self):
+            raise AssertionError("subclass result must not prove successful close")
+
+    original = EarlyFuture() if early_return else asyncio.get_running_loop().create_future()
+
+    class Client(_Client):
+        def close(self):
+            self.close_calls += 1
+            started.set()
+            return original
+
+    client = Client([])
+
+    async def owner():
+        turn = await _live_factory(
+            sessions=sessions, client_factory=lambda: client, operations=tracker
+        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+        turns.append(turn)
+        assert turn.execution is not None
+        reports.append(await turn.execution.close_execution())
+        try:
+            await turn.finalize(PttSessionOutcome.COMPLETED)
+        except BaseException as error:
+            return error
+        return None
+
+    work = asyncio.create_task(owner())
+    try:
+        async with asyncio.timeout(2):
+            await started.wait()
+            assert not asyncio.Future.done(original)
+            assert not work.done()
+            assert not reports
+            assert not budget.reconciliations
+            assert sessions.finished == [] and sessions.cancelled == []
+            transport = turns[0].provider_cancellation
+            assert not transport._closed
+            retained = [
+                record.future
+                for entry in tracker._entries.values()
+                for record in entry.retained.values()
+            ]
+            assert any(future is original for future in retained)
+            assert transport._operation_attachments is turns[0].execution.attachments
+            if terminal == "success":
+                asyncio.Future.set_result(original, None)
+            elif terminal == "error":
+                asyncio.Future.set_exception(original, failure)
+            else:
+                asyncio.Future.cancel(original)
+            observed = await work
+        report = reports[0]
+        assert client.close_calls == 1
+        if terminal == "success":
+            assert observed is None and report.complete and report.error is None
+            assert tracker._fault is None
+            assert coordinator.state is CoordinatorState.IDLE
+            assert len(budget.reconciliations) == 1
+            assert transport._closed
+            await transport.aclose()
+            assert client.close_calls == 1
+        else:
+            assert not report.complete
+            assert observed is report.error
+            if terminal == "error":
+                assert observed is failure
+            else:
+                assert isinstance(observed, asyncio.CancelledError)
+            assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+            assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+            assert not budget.reconciliations
+            assert not transport._closed
+    finally:
+        if not asyncio.Future.done(original):
+            asyncio.Future.set_result(original, None)
+        await asyncio.gather(work, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("native", (False, True))
+async def test_factory_transport_cancelled_borrower_preserves_original_and_single_close(
+    native: bool,
+) -> None:
+    tracker, sessions, coordinator, budget, _ = _tracked_sessions([], native=native)
+    original = asyncio.get_running_loop().create_future()
+    started = asyncio.Event()
+
+    class Client(_Client):
+        def close(self):
+            self.close_calls += 1
+            started.set()
+            return original
+
+    client = Client([])
+    turn = await _live_factory(
+        sessions=sessions, client_factory=lambda: client, operations=tracker
+    ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+    assert turn.execution is not None
+    transport = turn.provider_cancellation
+    borrower = _create_attached_task(
+        transport.close_active_transport(turn_id=TURN_ID),
+        operation_attachments=turn.execution.attachments,
+    )
+    try:
+        await started.wait()
+        borrower.cancel("synthetic-borrower-cancel")
+        with pytest.raises(asyncio.CancelledError):
+            await borrower
+        assert not asyncio.Future.done(original)
+        assert not transport._closed
+        assert not budget.reconciliations
+        assert any(
+            record.future is original
+            for entry in tracker._entries.values()
+            for record in entry.retained.values()
+        )
+    finally:
+        if not asyncio.Future.done(original):
+            asyncio.Future.set_result(original, None)
+        report = await turn.execution.close_execution()
+        with suppress(BaseException):
+            await turn.finalize(PttSessionOutcome.COMPLETED)
+    assert report.complete and report.error is None
+    assert client.close_calls == 1
+    assert coordinator.state is CoordinatorState.IDLE
+    assert len(budget.reconciliations) == 1
+
+
+@pytest.mark.asyncio
+async def test_factory_transport_attachment_failure_still_observes_original(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    tracker, sessions, coordinator, budget, _ = _tracked_sessions([])
+    original = asyncio.get_running_loop().create_future()
+    registered = asyncio.Event()
+    register = tracker._install_retained_callback
+
+    def reject_original(future, callback):
+        if future is original:
+            registered.set()
+            raise RuntimeError("synthetic-retain-callback")
+        register(future, callback)
+
+    monkeypatch.setattr(tracker, "_install_retained_callback", reject_original)
+
+    class Client:
+        def close(self):
+            return original
+
+    reports = []
+
+    async def owner():
+        turn = await _live_factory(
+            sessions=sessions, client_factory=Client, operations=tracker
+        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+        reports.append(await turn.execution.close_execution())
+        with pytest.raises(SafetyBlockedError):
+            await turn.finalize(PttSessionOutcome.COMPLETED)
+
+    work = asyncio.create_task(owner())
+    try:
+        async with asyncio.timeout(2):
+            await registered.wait()
+            assert not work.done() and not asyncio.Future.done(original)
+            assert not reports and not budget.reconciliations
+            assert tracker._fault is CoverageFaultCode.CALLBACK_REGISTRATION
+            asyncio.Future.set_result(original, None)
+            await work
+        assert reports[0].complete
+        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+        assert not budget.reconciliations
+    finally:
+        if not asyncio.Future.done(original):
+            asyncio.Future.set_result(original, None)
+        await asyncio.gather(work, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+async def test_turn_transport_explicit_legacy_none_preserves_direct_await() -> None:
+    class EarlyFuture(asyncio.Future[None]):
+        def __await__(self):
+            if False:
+                yield
+            return None
+
+    original = EarlyFuture()
+
+    class Client(_Client):
+        def close(self):
+            self.close_calls += 1
+            return original
+
+    client = Client([])
+    try:
+        transport = OpenAITurnTransport(client, turn_id=TURN_ID, operation_attachments=None)
+        await transport.aclose()
+        await transport.aclose()
+        assert transport._closed
+        assert not asyncio.Future.done(original)
+        assert client.close_calls == 1
+    finally:
+        asyncio.Future.set_result(original, None)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("stage", ("client", "wrap", "pipeline"))
+async def test_tracked_factory_failure_exits_body_before_session_cleanup(
+    stage: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    client = _Client(events)
+
+    def build_client() -> object:
+        binding = tracker.require_active_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID)
+        with pytest.raises(RuntimeError, match="operation_self_join"):
+            tracker.require_not_joining(binding, asyncio.current_task())
+        if stage == "client":
+            raise LookupError("construction")
+        return object() if stage == "wrap" else client
+
+    if stage == "pipeline":
+
+        def reject_pipeline(**kwargs: object) -> object:
+            raise LookupError("composition")
+
+        monkeypatch.setattr(poc_voice, "LiveCloudVoiceTurnPipeline", reject_pipeline)
+    with pytest.raises((LookupError, TypeError)):
+        await _live_factory(
+            sessions=sessions, client_factory=build_client, operations=tracker
+        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+    assert not tracker._entries
+    assert sessions.cancelled == [(TURN_ID, "live_cloud_open_failed")]
+    if stage == "wrap":
+        assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    else:
+        assert tracker._fault is None
+        assert coordinator.state is CoordinatorState.IDLE
+    assert client.close_calls == (1 if stage == "pipeline" else 0)
+
+
+@pytest.mark.asyncio
+async def test_tracked_factory_return_cannot_lose_its_execution_owner(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    tracker, sessions, coordinator, _, _ = _tracked_sessions([])
+    faulted = asyncio.Event()
+    original_fault = tracker.coverage_failed
+
+    def observe_fault(*, code: CoverageFaultCode) -> None:
+        original_fault(code=code)
+        faulted.set()
+
+    monkeypatch.setattr(tracker, "coverage_failed", observe_fault)
+    client = _Client([])
+
+    async def abandon() -> ReachyLiveVoiceTurn:
+        return await _live_factory(
+            sessions=sessions, client_factory=lambda: client, operations=tracker
+        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+
+    task = asyncio.create_task(abandon())
+    turn = await task
+    assert turn.execution is not None
+    async with asyncio.timeout(2):
+        await faulted.wait()
+    assert tracker._fault is CoverageFaultCode.OWNER_EXIT_WITH_OPEN_BODY
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(TURN_ID, "abandoned")
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    await turn.provider_cancellation.close_active_transport(turn_id=TURN_ID)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("runner", ("production", "simulated"))
+@pytest.mark.parametrize(
+    "stage", ("success", "clock", "constructor", "phase_close", "sealed", "provider_failed")
+)
+async def test_actual_callers_own_phase_and_always_finish_remaining_cleanup(
+    runner: str,
+    stage: str,
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    client = _Client(events)
+    actual_factory = _live_factory(
+        sessions=sessions, client_factory=lambda: client, operations=tracker
+    )
+    turns = []
+    cancellations = []
+    owner = asyncio.current_task()
+    original_begin = PttExecutionPhase.begin_execution
+    original_close = PttExecutionPhase.close_execution
+
+    def begin(phase: PttExecutionPhase) -> None:
+        assert asyncio.current_task() is owner
+        events.append("phase.begin")
+        original_begin(phase)
+
+    async def close(phase: PttExecutionPhase):
+        assert asyncio.current_task() is owner
+        assert "phase.begin" in events
+        report = await original_close(phase)
+        events.append("phase.closed")
+        if stage == "phase_close":
+            raise RuntimeError("phase-close-failed")
+        return report
+
+    monkeypatch.setattr(PttExecutionPhase, "begin_execution", begin)
+    monkeypatch.setattr(PttExecutionPhase, "close_execution", close)
+
+    class Factory:
+        @asynccontextmanager
+        async def bind_live_ptt_bridge(self, **kwargs: object):
+            try:
+                yield
+            finally:
+                events.append("safety.release")
+
+        async def open(self, *, turn_id: UUID, clock: object) -> ReachyLiveVoiceTurn:
+            turn = await actual_factory.open(turn_id=turn_id, clock=clock)
+            turns.append(turn)
+            if stage == "clock":
+                turn.pipeline._deadlines._clock = _MonotonicClock()
+            return turn
+
+    class Bridge:
+        async def send(self, message: object) -> None:
+            raise AssertionError("stub run must not use bridge")
+
+        async def receive(self) -> object:
+            raise AssertionError("stub run must not use bridge")
+
+        async def close(self) -> None:
+            events.append("bridge.close")
+
+    async def connect(*args: object, **kwargs: object) -> Bridge:
+        return Bridge()
+
+    supervisor_class = poc_voice.CorePttSessionSupervisor
+
+    class Supervisor(supervisor_class):
+        def __init__(self, **kwargs: object) -> None:
+            assert "phase.begin" in events
+            execution = kwargs.get("execution")
+            assert execution is turns[0].execution
+            super().__init__(**kwargs)
+            assert self._deadlines._operation_attachments is execution.attachments
+            assert turns[0].pipeline._deadlines._operation_attachments is execution.attachments
+            if stage == "constructor":
+                raise RuntimeError("constructor-failed")
+
+        async def run(self, turn_id: UUID) -> PttSessionOutcome:
+            if stage == "sealed":
+                cancellation = asyncio.create_task(sessions.cancel(turn_id, "privacy"))
+                cancellations.append(cancellation)
+                while coordinator.state is not CoordinatorState.CANCELLING:
+                    await asyncio.sleep(0)
+            return (
+                PttSessionOutcome.PROVIDER_FAILED
+                if stage == "provider_failed"
+                else PttSessionOutcome.COMPLETED
+            )
+
+    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
+    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
+    if runner == "production":
+        repository = private_repository(tmp_path)
+        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
+        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
+    else:
+        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
+    try:
+        if stage in ("success", "sealed", "provider_failed"):
+            result = await operation
+            expected = {
+                "success": PttSessionOutcome.COMPLETED,
+                "sealed": PttSessionOutcome.CANCELLED,
+                "provider_failed": PttSessionOutcome.PROVIDER_FAILED,
+            }
+            assert result is expected[stage]
+        else:
+            with pytest.raises(
+                (production_ptt.ReachyTalkError, LiveCloudSimulatedTurnError, RuntimeError)
+            ):
+                await operation
+        assert client.close_calls == 1
+        assert "phase.closed" in events
+        assert events.index("client.close") < events.index("phase.closed")
+        assert (
+            events.index("phase.closed")
+            < events.index("session.finish" if stage == "success" else "session.cancel")
+            or stage == "sealed"
+        )
+        if not (runner == "simulated" and stage == "clock"):
+            assert "bridge.close" in events
+        if runner == "production":
+            assert events[-1] == "safety.release"
+        assert coordinator.state is CoordinatorState.IDLE
+        assert tracker._fault is None
+    finally:
+        if turns and turns[0].execution is not None:
+            await original_close(turns[0].execution)
+        await asyncio.gather(*cancellations, return_exceptions=True)
+        if sessions.active is not None:
+            await sessions.cancel(sessions.active.turn_id, "test_cleanup")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("entry", ("factory_failure", "production", "simulated"))
+async def test_actual_execution_close_survives_repeated_caller_cancellation(
+    entry: str,
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    entered, release = asyncio.Event(), asyncio.Event()
+    reports = []
+    original_close = PttExecutionPhase.close_execution
+
+    async def observe_close(phase: PttExecutionPhase):
+        report = await original_close(phase)
+        reports.append(report)
+        return report
+
+    monkeypatch.setattr(PttExecutionPhase, "close_execution", observe_close)
+
+    class Client(_Client):
+        async def close(self) -> None:
+            entered.set()
+            await release.wait()
+            await super().close()
+
+    client = Client(events)
+    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
+
+    class Factory:
+        @asynccontextmanager
+        async def bind_live_ptt_bridge(self, **kwargs: object):
+            try:
+                yield
+            finally:
+                events.append("safety.release")
+
+        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
+            return await actual.open(**kwargs)
+
+    class Bridge:
+        async def close(self) -> None:
+            events.append("bridge.close")
+
+    async def connect(*args: object, **kwargs: object) -> Bridge:
+        return Bridge()
+
+    class Supervisor:
+        def __init__(self, **kwargs: object) -> None:
+            assert kwargs["execution"] is not None
+
+        async def run(self, turn_id: UUID) -> PttSessionOutcome:
+            return PttSessionOutcome.COMPLETED
+
+    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
+    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
+    original_failure = LookupError("factory-composition-failed")
+    if entry == "factory_failure":
+
+        def reject_pipeline(**kwargs: object) -> object:
+            raise original_failure
+
+        monkeypatch.setattr(poc_voice, "LiveCloudVoiceTurnPipeline", reject_pipeline)
+        operation = actual.open(turn_id=TURN_ID, clock=_MonotonicClock())
+    elif entry == "production":
+        repository = private_repository(tmp_path)
+        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
+        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
+    else:
+        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
+    task = asyncio.create_task(operation)
+    try:
+        async with asyncio.timeout(2):
+            await entered.wait()
+        task.cancel("first-close-cancellation")
+        await asyncio.sleep(0)
+        task.cancel("second-close-cancellation")
+        await asyncio.sleep(0)
+        assert not task.done()
+        assert sessions.active is not None
+        assert client.close_calls == 0
+        release.set()
+        if entry == "factory_failure":
+            with pytest.raises(LookupError) as caught:
+                await task
+            assert caught.value is original_failure
+        else:
+            with pytest.raises(asyncio.CancelledError) as caught_cancel:
+                await task
+            assert caught_cancel.value is reports[0].cancellation
+            assert caught_cancel.value.args == ("first-close-cancellation",)
+        assert reports[0].complete
+        assert client.close_calls == 1
+        assert sessions.active is None
+        assert coordinator.state is CoordinatorState.IDLE
+        assert tracker._fault is None
+        if entry != "factory_failure":
+            assert "bridge.close" in events
+        if entry == "production":
+            assert events[-1] == "safety.release"
+    finally:
+        release.set()
+        await asyncio.gather(task, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+async def test_live_simulated_bridge_spawn_failure_closes_started_execution(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    client = _Client(events)
+    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
+    turns = []
+
+    class Factory:
+        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
+            turn = await actual.open(**kwargs)
+            turns.append(turn)
+            return turn
+
+    async def reject_spawn(**kwargs: object) -> object:
+        assert turns[0].execution._state.value == "running"
+        raise OSError("synthetic-spawn-failed")
+
+    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", reject_spawn)
+    with pytest.raises(LiveCloudSimulatedTurnError):
+        await run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
+    assert turns[0].execution.require_closed().complete
+    assert client.close_calls == 1
+    assert coordinator.state is CoordinatorState.IDLE
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("runner", ("production", "simulated"))
+@pytest.mark.parametrize("close_kind", ("report", "raised"))
+async def test_caller_note_hook_failure_never_skips_remaining_cleanup(
+    runner: str,
+    close_kind: str,
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    class NoteRejectingFailure(BaseException):
+        def add_note(self, note: str) -> None:
+            raise AssertionError("diagnostic-hook-must-not-control-cleanup")
+
+    primary = NoteRejectingFailure("operation-primary")
+    secondary = NoteRejectingFailure("close-secondary")
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    original_close = PttExecutionPhase.close_execution
+    owner = asyncio.current_task()
+
+    class Client(_Client):
+        async def close(self) -> None:
+            await super().close()
+            if close_kind == "report":
+                raise secondary
+
+    async def close(phase: PttExecutionPhase):
+        assert asyncio.current_task() is owner
+        report = await original_close(phase)
+        events.append("phase.closed")
+        if close_kind == "raised":
+            raise secondary
+        return report
+
+    monkeypatch.setattr(PttExecutionPhase, "close_execution", close)
+    client = Client(events)
+    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
+    turns = []
+
+    class SafetyBinding:
+        async def __aenter__(self) -> None:
+            pass
+
+        async def __aexit__(self, *args: object) -> None:
+            events.append("safety.release")
+            raise RuntimeError("safety-release-secondary")
+
+    class Factory:
+        def bind_live_ptt_bridge(self, **kwargs: object) -> SafetyBinding:
+            return SafetyBinding()
+
+        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
+            turn = await actual.open(**kwargs)
+            turns.append(turn)
+            return turn
+
+    class Bridge:
+        async def close(self) -> None:
+            events.append("bridge.close")
+            raise RuntimeError("bridge-close-secondary")
+
+    async def connect(*args: object, **kwargs: object) -> Bridge:
+        return Bridge()
+
+    class Supervisor:
+        def __init__(self, **kwargs: object) -> None:
+            assert kwargs["execution"] is turns[0].execution
+
+        async def run(self, turn_id: UUID) -> PttSessionOutcome:
+            raise primary
+
+    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
+    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
+    if runner == "production":
+        repository = private_repository(tmp_path)
+        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
+        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
+    else:
+        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
+    try:
+        with pytest.raises(NoteRejectingFailure) as caught:
+            await operation
+        assert caught.value is primary
+        assert events.index("phase.closed") < events.index("session.cancel")
+        assert events.index("session.cancel") < events.index("bridge.close")
+        if runner == "production":
+            assert events[-1] == "safety.release"
+        assert client.close_calls == 1
+        assert coordinator.state is (
+            CoordinatorState.SAFETY_BLOCKED if close_kind == "report" else CoordinatorState.IDLE
+        )
+    finally:
+        if turns:
+            await original_close(turns[0].execution)
+        if coordinator.state is CoordinatorState.ACTIVE:
+            with suppress(SafetyBlockedError):
+                await sessions.cancel(sessions.active.turn_id, "test_cleanup")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("close_kind", ("report", "raised", "legacy"))
+async def test_factory_note_hook_failure_never_skips_session_cleanup(
+    close_kind: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    class NoteRejectingFailure(BaseException):
+        def add_note(self, note: str) -> None:
+            raise AssertionError("diagnostic-hook-must-not-control-cleanup")
+
+    primary = NoteRejectingFailure("factory-primary")
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    original_close = PttExecutionPhase.close_execution
+
+    class Client(_Client):
+        async def close(self) -> None:
+            await super().close()
+            if close_kind != "raised":
+                raise RuntimeError("transport-close-secondary")
+
+    async def close(phase: PttExecutionPhase):
+        report = await original_close(phase)
+        if close_kind == "raised":
+            raise RuntimeError("phase-close-secondary")
+        return report
+
+    def reject_pipeline(**kwargs: object) -> object:
+        raise primary
+
+    monkeypatch.setattr(PttExecutionPhase, "close_execution", close)
+    monkeypatch.setattr(poc_voice, "LiveCloudVoiceTurnPipeline", reject_pipeline)
+    client = Client(events)
+    try:
+        with pytest.raises(NoteRejectingFailure) as caught:
+            await _live_factory(
+                sessions=sessions,
+                client_factory=lambda: client,
+                operations=None if close_kind == "legacy" else tracker,
+            ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+        assert caught.value is primary
+        assert events == ["session.open", "client.close", "session.cancel"]
+        assert client.close_calls == 1
+        assert not tracker._entries
+    finally:
+        if coordinator.state is CoordinatorState.ACTIVE:
+            with suppress(SafetyBlockedError):
+                await sessions.cancel(TURN_ID, "test_cleanup")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("runner", ("production", "simulated"))
+@pytest.mark.parametrize("raises_bool", (False, True))
+async def test_actual_caller_never_truth_tests_close_cancellation(
+    runner: str,
+    raises_bool: bool,
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    bool_calls: list[bool] = []
+
+    class UntrustedCancellation(asyncio.CancelledError):
+        def __bool__(self) -> bool:
+            bool_calls.append(True)
+            if raises_bool:
+                raise AssertionError("cancellation-truthiness-must-not-run")
+            return False
+
+    cancellation = UntrustedCancellation("close-task-creation-cancelled")
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    client = _Client(events)
+    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+    rejected_coroutines = []
+    turns = []
+
+    def reject_close_owner(loop: object, coroutine: object, **kwargs: object):
+        asyncio.get_running_loop().set_task_factory(original_factory)
+        rejected_coroutines.append(coroutine)
+        raise cancellation
+
+    class Factory:
+        @asynccontextmanager
+        async def bind_live_ptt_bridge(self, **kwargs: object):
+            try:
+                yield
+            finally:
+                events.append("safety.release")
+
+        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
+            turn = await actual.open(**kwargs)
+            turns.append(turn)
+            return turn
+
+    class Bridge:
+        async def close(self) -> None:
+            events.append("bridge.close")
+
+    async def connect(*args: object, **kwargs: object) -> Bridge:
+        return Bridge()
+
+    class Supervisor:
+        def __init__(self, **kwargs: object) -> None:
+            assert kwargs["execution"] is turns[0].execution
+
+        async def run(self, turn_id: UUID) -> PttSessionOutcome:
+            loop.set_task_factory(reject_close_owner)
+            return PttSessionOutcome.COMPLETED
+
+    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
+    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
+    if runner == "production":
+        repository = private_repository(tmp_path)
+        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
+        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
+    else:
+        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
+    try:
+        with pytest.raises(UntrustedCancellation) as caught:
+            await operation
+        assert caught.value is cancellation
+        assert bool_calls == []
+        assert len(rejected_coroutines) == 1
+        assert rejected_coroutines[0].cr_frame is None
+        assert client.close_calls == 1
+        assert sessions.active is None and coordinator.state is CoordinatorState.IDLE
+        assert events[-1] == ("safety.release" if runner == "production" else "bridge.close")
+    finally:
+        loop.set_task_factory(original_factory)
+        if turns:
+            await turns[0].execution.close_execution()
+        if sessions.active is not None:
+            await sessions.cancel(sessions.active.turn_id, "test_cleanup")
+
+
+@pytest.mark.asyncio
+async def test_tracked_finalizer_requires_closed_and_retries_session_without_reclosing_transport(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    tracker, sessions, coordinator, _, _ = _tracked_sessions([])
+    client = _Client([])
+    turn = await _live_factory(
+        sessions=sessions,
+        client_factory=lambda: client,
+        operations=tracker,
+    ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+    assert turn.execution is not None
+    try:
+        with pytest.raises(RuntimeError, match="ptt_execution_not_closed"):
+            await asyncio.create_task(turn.finalize(PttSessionOutcome.COMPLETED))
+        assert client.close_calls == 0
+        assert coordinator.state is CoordinatorState.ACTIVE
+        await turn.execution.close_execution()
+        original_finish = sessions.finish
+        calls = 0
+
+        async def fail_first_finish(turn_id: UUID) -> bool:
+            nonlocal calls
+            calls += 1
+            if calls == 1:
+                raise RuntimeError("retry-session-finalization")
+            return await original_finish(turn_id)
+
+        monkeypatch.setattr(sessions, "finish", fail_first_finish)
+        with pytest.raises(RuntimeError, match="retry-session-finalization"):
+            await asyncio.create_task(turn.finalize(PttSessionOutcome.COMPLETED))
+        await asyncio.create_task(turn.finalize(PttSessionOutcome.COMPLETED))
+        assert calls == 2
+        assert client.close_calls == 1
+        assert coordinator.state is CoordinatorState.IDLE
+        assert tracker._fault is None
+    finally:
+        await turn.execution.close_execution()
+        if sessions.active is not None:
+            await sessions.cancel(TURN_ID, "test_cleanup")
+
+
 @pytest.mark.asyncio
 async def test_live_factory_cancels_session_for_noncompleted_turn_after_transport_close() -> None:
     events: list[str] = []
     sessions = _Sessions(events)
     client = _Client(events)
     lease = await _live_factory(
         sessions=sessions,
         client_factory=lambda: client,
     ).open(turn_id=TURN_ID, clock=_MonotonicClock())
 
