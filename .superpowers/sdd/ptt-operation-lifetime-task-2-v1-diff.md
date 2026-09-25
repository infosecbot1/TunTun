# ptt-operation-lifetime incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/poc/deadlines.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/deadlines.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/deadlines.py
index 219bfbd..6875ae4 100644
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
 from inspect import iscoroutine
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
@@ -381,51 +388,96 @@ def _trusted_add_done_callback(
 
 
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
+        )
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
@@ -436,61 +488,87 @@ class DeadlineGuard:
 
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
@@ -742,27 +820,28 @@ class DeadlineGuard:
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
@@ -827,21 +906,21 @@ class DeadlineGuard:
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
@@ -886,27 +965,29 @@ class DeadlineGuard:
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
@@ -969,26 +1050,26 @@ class DeadlineGuard:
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
@@ -1009,21 +1090,21 @@ class DeadlineGuard:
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
+        cleanup_task = self._create_attached_task(dispose(), name="deadline-discard-cleanup")
         report, cleanup_cancellation = await self._finish_cleanup_despite_cancellation(
             cleanup_task,
             first=first_cancellation,
         )
         if first_cancellation is not None:
             raise first_cancellation
         if first_cancellation is None and cleanup_cancellation is not None:
             raise cleanup_cancellation
         return report
 
@@ -1126,20 +1207,22 @@ class DeadlineGuard:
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
 
@@ -1197,29 +1280,41 @@ class DeadlineGuard:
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
@@ -1316,21 +1411,21 @@ class DeadlineGuard:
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
+            cleanup_task = self._create_attached_task(cleanup(), name="deadline-owned-cleanup")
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

## apps/core/src/tuntun_core/services/poc/voice_turn.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/voice_turn.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/voice_turn.py
index 49a6abd..80d94c5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/voice_turn.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/voice_turn.py
@@ -76,27 +76,27 @@ def _is_protected_task(
 ) -> bool:
     return any(value is protected for protected in protected_tasks)
 
 
 async def _await_untrusted(
     awaitable: Awaitable[object],
     *,
     deadlines: DeadlineGuard,
     protected_tasks: tuple[asyncio.Task[object], ...],
 ) -> None:
-    if _is_protected_task(awaitable, protected_tasks):
+    if awaitable is asyncio.current_task() or _is_protected_task(awaitable, protected_tasks):
         raise VoiceTurnError
-    target = asyncio.ensure_future(awaitable)
+    target = deadlines._ensure_attached_future(awaitable)
     current = asyncio.current_task()
     if target is current or _is_protected_task(target, protected_tasks):
         raise VoiceTurnError
-    observer = asyncio.create_task(
+    observer = deadlines._create_attached_task(
         _capture_asyncio_future(target),
         name="voice-turn-passive-awaitable-observer",
     )
     if _trusted_done(target) is not True:
         deadlines.retain_passive(observer)
         raise DeadlineCleanupIncomplete from None
     outcome = await observer
     if outcome.error is not None:
         raise outcome.error
 
@@ -166,21 +166,21 @@ async def _capture_close(
     return None
 
 
 async def _close(
     iterator: object,
     *,
     deadlines: DeadlineGuard,
     protected_tasks: tuple[asyncio.Task[object], ...],
 ) -> None:
     started = asyncio.Event()
-    close_task = asyncio.create_task(
+    close_task = deadlines._create_attached_task(
         _capture_close(
             iterator,
             deadlines=deadlines,
             protected_tasks=protected_tasks,
             started=started,
         ),
         name="voice-turn-close-capture",
     )
     first_cancellation: asyncio.CancelledError | None = None
     while not started.is_set() and not close_task.done():

## apps/core/src/tuntun_core/services/poc/operation_tasks.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/operation_tasks.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/operation_tasks.py
index e69de29..4548a73 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/operation_tasks.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/operation_tasks.py
@@ -0,0 +1,168 @@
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
+    attachments: OperationAttachments,
+    before_start: Callable[[asyncio.Future[T]], None] | None,
+) -> asyncio.Future[T]:
+    gate = asyncio.get_running_loop().create_future()
+    started = False
+    disposal_failed = False
+
+    def close_unstarted() -> None:
+        nonlocal disposal_failed
+        if not started:
+            try:
+                coroutine.close()
+            except BaseException:
+                disposal_failed = True
+                _coverage_failed(attachments, CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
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
+    try:
+        ticket = attachments.retain(owner, completion=True)
+    except BaseException:
+        _coverage_failed(attachments, CoverageFaultCode.ATTACHMENT_FAILED)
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
+) -> asyncio.Task[T]:
+    if operation_attachments is None:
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

## tests/unit/poc/test_session_deadlines.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_session_deadlines.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_session_deadlines.py
index e2493fd..adbd578 100644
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
@@ -39,27 +46,389 @@ class _Clock:
 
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

## tests/unit/poc/test_voice_turn.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_voice_turn.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_voice_turn.py
index 8dbfda8..b13c7f1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_voice_turn.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_voice_turn.py
@@ -1,21 +1,21 @@
 from __future__ import annotations
 
 import asyncio
 import base64
 from collections.abc import AsyncIterator, Awaitable, Iterable
 from contextlib import suppress
 from dataclasses import dataclass
 from datetime import UTC, datetime, timedelta
 from typing import Literal, cast
 from unicodedata import normalize
-from uuid import UUID
+from uuid import UUID, uuid4
 
 import pytest
 from tuntun_contracts.base import Commitment, Sensitivity
 from tuntun_contracts.poc.framing import (
     MAX_DIRECTION_BYTES,
     TRANSPORT_AUDIO_FORMAT,
 )
 from tuntun_contracts.provider import (
     ProviderName,
     ProviderResponse,
@@ -26,23 +26,24 @@ from tuntun_contracts.provider import (
 )
 from tuntun_contracts.speech import (
     AudioFormat,
     AuthorizedSynthesisRequest,
     AuthorizedTranscriptionRequest,
     SpeechChunk,
     TranscriptResult,
 )
 from tuntun_core.services.poc import deadlines as deadline_module
 from tuntun_core.services.poc import voice_turn as voice_turn_module
-from tuntun_core.services.poc.deadlines import DeadlineCleanupIncomplete
+from tuntun_core.services.poc.deadlines import DeadlineCleanupIncomplete, DeadlineGuard
 from tuntun_core.services.poc.ports import CapturedTurn
 from tuntun_core.services.poc.voice_turn import VoiceTurnError, VoiceTurnPipeline
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
 
 TURN_ID = UUID("20000000-0000-4000-8000-000000000001")
 OTHER_TURN_ID = UUID("20000000-0000-4000-8000-000000000002")
 STT_REQUEST_ID = UUID("21000000-0000-4000-8000-000000000001")
 LLM_REQUEST_ID = UUID("22000000-0000-4000-8000-000000000001")
 TTS_REQUEST_ID = UUID("23000000-0000-4000-8000-000000000001")
 NOW = datetime(2026, 9, 1, tzinfo=UTC)
 COMMITMENT = Commitment(
     algorithm="HMAC-SHA-256",
     key_id="task3-test-key",
@@ -54,20 +55,60 @@ TTS_SOURCE_FORMAT = AudioFormat(
     channels=1,
     interleaved=False,
     channel_layout="mono",
 )
 
 
 class _FatalProbe(BaseException):
     pass
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("close_result", [False, True])
+async def test_shared_close_retains_borrowed_future_after_observer_cancellation(
+    close_result: bool,
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+    original = asyncio.get_running_loop().create_future()
+
+    class Closer:
+        def aclose(self) -> asyncio.Future[None]:
+            return original
+
+    try:
+        with pytest.raises(DeadlineCleanupIncomplete):
+            if close_result:
+                await voice_turn_module._close(Closer(), deadlines=guard, protected_tasks=())
+            else:
+                await voice_turn_module._await_untrusted(
+                    original, deadlines=guard, protected_tasks=()
+                )
+        for observer in guard._quarantine_snapshot():
+            observer.cancel()
+        await asyncio.sleep(0)
+        assert not original.done()
+        assert not original.cancelled()
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+        original.set_result(None)
+        await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+    finally:
+        if not original.done():
+            original.set_result(None)
+        lease.finish_body()
+
+
 class _Clock:
     def __init__(self) -> None:
         self.current = 0.0
         self.sleepers: list[tuple[float, asyncio.Event]] = []
         self.sleep_entered = asyncio.Event()
 
     def now(self) -> float:
         return self.current
 
     async def sleep_until(self, deadline: float) -> None:
