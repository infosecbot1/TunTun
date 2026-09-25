# ptt-operation-lifetime incremental review task-4-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/poc/session_supervisor.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/session_supervisor.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/session_supervisor.py
index 3cd1fd1..15e2db8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/session_supervisor.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/session_supervisor.py
@@ -1,24 +1,25 @@
 """One-shot in-memory Core supervisor for the disposable Reachy PTT turn."""
 
 from __future__ import annotations
 
 import asyncio
 from collections import deque
-from collections.abc import AsyncIterator, Awaitable, Coroutine
+from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
 from contextlib import suppress
 from copy import deepcopy
 from dataclasses import dataclass
 from enum import StrEnum
+from inspect import CORO_CREATED, getcoroutinestate, iscoroutine
 from math import isfinite
 from sys import exception as active_exception
-from typing import Any, cast
+from typing import TYPE_CHECKING, Any, cast
 from uuid import UUID
 from weakref import WeakKeyDictionary
 
 from tuntun_contracts.poc.framing import (
     MAX_DIRECTION_BYTES,
     MAX_FEED_BYTES,
     MAX_MEDIA_SAMPLES,
     MAX_TRANSPORT_PCM_FRAME_BYTES,
     TRANSPORT_AUDIO_FORMAT,
     ControlFrame,
@@ -34,20 +35,21 @@ from tuntun_contracts.poc.framing import (
     PttInputMode,
     PttSessionOutcome,
     SafetyPayload,
     StreamDirection,
     WireFrame,
     encode_control_frame,
     encode_pcm_frame,
 )
 from tuntun_contracts.speech import SpeechChunk
 
+from ..privacy.operation_lifetime import CompletionTicket, CoverageFaultCode, OperationAttachments
 from .deadlines import (
     DeadlineCleanupIncomplete,
     DeadlineClockError,
     DeadlineExceeded,
     DeadlineGuard,
     _capture,
     _detach_exception,
     _Outcome,
     masks_cleanup_incomplete,
 )
@@ -55,20 +57,23 @@ from .ports import (
     CapturedTurn,
     CorePttEvent,
     CorePttInputPort,
     MonotonicClock,
     ProviderCancellationPort,
     PttBridgePort,
     PttSendCommit,
     VoiceTurnPort,
 )
 
+if TYPE_CHECKING:
+    from .ptt_execution import PttExecutionPhase
+
 _HANDSHAKE_SECONDS = 5.0
 _CAPTURE_TRANSITION_SECONDS = 2.0
 _CAPTURE_SECONDS = 90.0
 _PROVIDER_SECONDS = 120.0
 _PLAYBACK_SECONDS = 90.0
 _PLAYBACK_CONTENT_SAMPLES = 16_000 * 85
 _TURN_SECONDS = 310.0
 _HEARTBEAT_SECONDS = 1.0
 _PROVIDER_CLOSE_SECONDS = 0.5
 _PROVIDER_JOIN_SECONDS = 1.0
@@ -276,65 +281,76 @@ def _strict_speech_chunk(value: object) -> SpeechChunk | None:
         return None
     return validated
 
 
 async def _close_iterator(iterator: object) -> None:
     closer = getattr(iterator, "aclose", None)
     if closer is not None:
         await closer()
 
 
+def _close_unstarted(operation: Awaitable[Any]) -> None:
+    if iscoroutine(operation) and getcoroutinestate(operation) == CORO_CREATED:
+        operation.close()
+
+
 class CorePttSessionSupervisor:
     """Own every task and mutable buffer for exactly one Core PTT session."""
 
     def __init__(
         self,
         *,
         input_mode: PttInputMode,
         input_port: CorePttInputPort | None,
         bridge: PttBridgePort,
         pipeline: VoiceTurnPort,
         provider_cancellation: ProviderCancellationPort,
         clock: MonotonicClock,
+        execution: PttExecutionPhase | None = None,
     ) -> None:
         terminal_input = input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
         if (
             type(input_mode) is not PttInputMode
             or terminal_input is not (input_port is not None)
             or (input_port is not None and not isinstance(input_port, CorePttInputPort))
             or not isinstance(bridge, PttBridgePort)
             or not isinstance(pipeline, VoiceTurnPort)
             or not isinstance(provider_cancellation, ProviderCancellationPort)
             or not isinstance(clock, MonotonicClock)
             or pipeline.clock is not clock
         ):
             raise ValueError("invalid-core-ptt-supervisor")
         self._input_mode = input_mode
         self._input = input_port
         self._bridge = bridge
         self._pipeline = pipeline
         self._provider_cancellation = provider_cancellation
-        self._deadlines = DeadlineGuard(clock)
+        self._execution = execution
+        self._operation_attachments: OperationAttachments | None = (
+            execution.attachments if execution is not None else None
+        )
+        self._deadlines = DeadlineGuard(clock, operation_attachments=self._operation_attachments)
         self._started = False
         self._bridge_closed = False
         self._bridge_close_complete = True
         self._bridge_close_task: asyncio.Task[_Outcome[None]] | None = None
         self._bridge_close_fatal: BaseException | None = None
         self._bridge_close_started_at: float | None = None
         self._bridge_close_deadline: float | None = None
         self._capture = bytearray()
         self._playback = bytearray()
         self._tasks: set[asyncio.Task[Any]] = set()
         self._completion_times: WeakKeyDictionary[asyncio.Future[Any], float | None] = (
             WeakKeyDictionary()
         )
         self._provider_task: asyncio.Task[_Outcome[bytearray]] | None = None
+        self._provider_disposal_ticket: CompletionTicket | None = None
         self._provider_result_wiped = False
         self._late_provider_cleanup_registered = False
         self._child_fatal: BaseException | None = None
         self._child_failed = False
         self._accept_child_failures = True
 
     async def run(self, turn_id: UUID) -> PttSessionOutcome:
         if self._started:
             raise RuntimeError("core-ptt-session-already-run")
         self._started = True
@@ -363,24 +379,28 @@ class CorePttSessionSupervisor:
         self._cleanup_deadline_t0: float | None = None
         self._normal_output_closed = asyncio.Event()
         self._all_output_closed = asyncio.Event()
         self._finalizing = asyncio.Event()
         self._final_ack_committed = asyncio.Event()
         cancelled: asyncio.CancelledError | None = None
         primary_fatal: BaseException | None = None
         teardown_fatal: BaseException | None = None
         outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
         try:
+            if self._execution is not None:
+                self._execution.bind_supervisor(turn_id=turn_id, supervisor=self)
             total_deadline = self._deadlines.deadline_after(_TURN_SECONDS)
             self._spawn(self._writer(), "core-ptt-writer")
             self._spawn(self._reader(), "core-ptt-reader")
             self._spawn(self._heartbeat(), "core-ptt-heartbeat")
+            if self._interrupt.is_set():
+                self._raise_interrupt()
             outcome = await self._run_turn(total_deadline)
         except asyncio.CancelledError as error:
             if _cancellation_requested():
                 cancelled = error
                 outcome, cancelled = await self._cleanup_despite_cancellation(
                     _SessionFailure(
                         PttSessionOutcome.CANCELLED,
                         PttErrorReason.TURN_CANCELLED,
                     ),
                     first=cancelled,
@@ -433,33 +453,56 @@ class CorePttSessionSupervisor:
                     ),
                     first=cancelled,
                 )
             except asyncio.CancelledError as cleanup_cancellation:
                 if cancelled is None:
                     cancelled = cleanup_cancellation
             except BaseException as cleanup_error:
                 _detach_exception(cleanup_error)
                 outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
         finally:
-            teardown_task = asyncio.create_task(
-                _capture(self._teardown()),
-                name="core-ptt-final-teardown",
-            )
-            teardown_outcome, cancelled = await self._finish_despite_cancellation(
-                teardown_task,
-                first=cancelled,
-            )
+            try:
+                teardown_task = self._create_captured_task(
+                    self._teardown(), name="core-ptt-final-teardown"
+                )
+            except BaseException as error:
+                if isinstance(error, asyncio.CancelledError) and cancelled is None:
+                    cancelled = error
+                elif _is_scalar_fatal(error):
+                    teardown_fatal = error
+                else:
+                    _detach_exception(error)
+                outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
+                teardown_outcome = await _capture(self._teardown())
+            else:
+                try:
+                    teardown_outcome, cancelled = await self._finish_despite_cancellation(
+                        teardown_task, first=cancelled
+                    )
+                except BaseException as error:
+                    self._coverage_failed(CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+                    if isinstance(error, asyncio.CancelledError) and cancelled is None:
+                        cancelled = error
+                    elif _is_scalar_fatal(error):
+                        teardown_fatal = error
+                    else:
+                        _detach_exception(error)
+                    teardown_outcome = await _capture(self._teardown())
             teardown_complete = teardown_outcome.value is True
             if teardown_outcome.error is not None:
+                if isinstance(teardown_outcome.error, asyncio.CancelledError) and cancelled is None:
+                    cancelled = teardown_outcome.error
                 if _is_scalar_fatal(teardown_outcome.error):
                     teardown_fatal = teardown_outcome.error
                 teardown_complete = False
+            if teardown_outcome.error is not None:
+                self._coverage_failed(CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
             if not teardown_complete and cancelled is None:
                 outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
         self._accept_child_failures = False
         bridge_close_task = self._bridge_close_task
         if bridge_close_task is not None and bridge_close_task.done():
             self._bridge_close_task = None
             if not bridge_close_task.cancelled():
                 try:
                     bridge_close_outcome = bridge_close_task.result()
                 except BaseException as bridge_close_error:
@@ -485,25 +528,22 @@ class CorePttSessionSupervisor:
             _detach_exception(fatal)
             raise fatal from None
         return outcome
 
     async def _cleanup_despite_cancellation(
         self,
         failure: _SessionFailure,
         *,
         first: asyncio.CancelledError | None,
     ) -> tuple[PttSessionOutcome, asyncio.CancelledError | None]:
-        cleanup_task = self._track(
-            asyncio.create_task(
-                self._cleanup(failure),
-                name="core-ptt-session-cleanup",
-            )
+        cleanup_task = self._create_task(
+            self._cleanup(failure), name="core-ptt-session-cleanup", track=True
         )
         while not cleanup_task.done():
             try:
                 await asyncio.shield(cleanup_task)
             except asyncio.CancelledError as error:
                 if first is None:
                     first = error
             except BaseException as error:
                 if first is None and _is_scalar_fatal(error):
                     self._record_child_failure(error)
@@ -529,36 +569,172 @@ class CorePttSessionSupervisor:
             except asyncio.CancelledError as error:
                 if first is None:
                     first = error
         return task.result(), first
 
     def _spawn(
         self,
         coroutine: Coroutine[Any, Any, object],
         name: str,
     ) -> asyncio.Task[_Outcome[object]]:
-        task: asyncio.Task[_Outcome[object]] = asyncio.create_task(
-            _capture(coroutine),
-            name=name,
-        )
-        return self._track(task, report_child=True)
+        return self._create_captured_task(coroutine, name=name, track=True, report_child=True)
+
+    def _coverage_failed(self, code: CoverageFaultCode) -> None:
+        if self._operation_attachments is not None:
+            with suppress(BaseException):
+                self._operation_attachments.coverage_failed(code=code)
+
+    def _retain_completion(self, task: asyncio.Future[Any]) -> CompletionTicket | None:
+        if self._operation_attachments is None:
+            return None
+        try:
+            return self._operation_attachments.retain(task, completion=True)
+        except BaseException:
+            self._coverage_failed(CoverageFaultCode.ATTACHMENT_FAILED)
+            return None
+
+    def _retain_candidate(self, operation: Awaitable[Any], *, source_close: bool = False) -> None:
+        if isinstance(operation, asyncio.Future):
+            self._deadlines._ensure_attached_future(
+                operation, before_start=self._register_source_close if source_close else None
+            )
+
+    def _register_source_close(self, task: asyncio.Future[Any]) -> None:
+        def settled(done: asyncio.Future[Any]) -> None:
+            try:
+                result = done.result()
+            except BaseException:
+                self._coverage_failed(CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+                return
+            if isinstance(result, _Outcome) and result.error is not None:
+                self._coverage_failed(CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+
+        self._completion_callback(task, settled)
+
+    def _process_completion(
+        self, ticket: CompletionTicket | None, process: Callable[[], None]
+    ) -> None:
+        started = False
+
+        def finish(scoped: OperationAttachments) -> None:
+            nonlocal started
+            started = True
+            process()
+
+        try:
+            if ticket is None:
+                started = True
+                process()
+            else:
+                ticket.finish(finish)
+        except BaseException as error:
+            self._coverage_failed(CoverageFaultCode.COMPLETION_PROCESSING_FAILED)
+            if not started:
+                process()
+            _detach_exception(error)
+
+    def _completion_callback[T](
+        self, task: asyncio.Future[T], process: Callable[[asyncio.Future[T]], None]
+    ) -> None:
+        ticket = self._retain_completion(task)
+
+        def completed(done: asyncio.Future[T]) -> None:
+            self._process_completion(ticket, lambda: process(done))
+
+        self._install_callback(task, completed)
+
+    def _install_callback[T](
+        self, task: asyncio.Future[T], callback: Callable[[asyncio.Future[T]], None]
+    ) -> None:
+        try:
+            task.add_done_callback(callback)
+        except BaseException:
+            self._coverage_failed(CoverageFaultCode.CALLBACK_REGISTRATION)
+            asyncio.Future.add_done_callback(task, callback)
+
+    def _create_task[T](
+        self,
+        coroutine: Coroutine[Any, Any, T],
+        *,
+        name: str | None = None,
+        track: bool = False,
+        report_child: bool = False,
+        before_start: Callable[[asyncio.Task[T]], None] | None = None,
+        on_unstarted: Callable[[], None] | None = None,
+    ) -> asyncio.Task[T]:
+        def register(task: asyncio.Task[T]) -> None:
+            if on_unstarted is not None:
+                self._completion_callback(task, lambda done: on_unstarted())
+            if track:
+                self._track(task, report_child=report_child)
+            if before_start is not None:
+                before_start(task)
+
+        try:
+            return self._deadlines._create_attached_task(
+                coroutine, name=name, before_start=register
+            )
+        except BaseException:
+            coroutine.close()
+            if on_unstarted is not None:
+                on_unstarted()
+            raise
+
+    def _create_captured_task[T](
+        self,
+        coroutine: Coroutine[Any, Any, T],
+        *,
+        name: str,
+        track: bool = False,
+        report_child: bool = False,
+        before_start: Callable[[asyncio.Task[_Outcome[T]]], None] | None = None,
+        on_unstarted: Callable[[], None] | None = None,
+    ) -> asyncio.Task[_Outcome[T]]:
+        started = False
+
+        async def capture() -> _Outcome[T]:
+            nonlocal started
+            started = True
+            return await _capture(coroutine)
+
+        def close_unstarted(done: asyncio.Future[_Outcome[T]]) -> None:
+            if not started:
+                coroutine.close()
+                if on_unstarted is not None:
+                    on_unstarted()
+
+        def register(task: asyncio.Task[_Outcome[T]]) -> None:
+            self._completion_callback(task, close_unstarted)
+            if before_start is not None:
+                before_start(task)
+
+        try:
+            return self._create_task(
+                capture(), name=name, track=track, report_child=report_child, before_start=register
+            )
+        except BaseException:
+            coroutine.close()
+            if on_unstarted is not None:
+                on_unstarted()
+            raise
 
     def _track[T](
         self,
         task: asyncio.Task[T],
         *,
         report_child: bool = False,
     ) -> asyncio.Task[T]:
         self._register_completion_time(task)
         self._tasks.add(task)
 
-        def settled(completed: asyncio.Task[T]) -> None:
+        def settled(completed: asyncio.Future[T]) -> None:
+            assert isinstance(completed, asyncio.Task)
             self._tasks.discard(completed)
             if completed.cancelled():
                 return
             try:
                 result = completed.result()
             except asyncio.CancelledError:
                 return
             except BaseException as error:
                 if report_child:
                     self._record_child_failure(error)
@@ -566,21 +742,21 @@ class CorePttSessionSupervisor:
                     _detach_exception(error)
                 return
             if (
                 report_child
                 and isinstance(result, _Outcome)
                 and result.error is not None
                 and not isinstance(result.error, asyncio.CancelledError)
             ):
                 self._record_child_failure(result.error)
 
-        task.add_done_callback(settled)
+        self._completion_callback(task, settled)
         return task
 
     def _record_child_failure(self, error: BaseException) -> None:
         _detach_exception(error)
         if not self._accept_child_failures:
             return
         if _is_scalar_fatal(error):
             if self._child_fatal is None:
                 self._child_fatal = error
         else:
@@ -591,21 +767,21 @@ class CorePttSessionSupervisor:
 
     def _register_completion_time(self, task: asyncio.Future[Any]) -> None:
         if task in self._completion_times:
             return
         self._completion_times[task] = None
         loop = asyncio.get_running_loop()
 
         def record_completion(completed: asyncio.Future[Any]) -> None:
             self._completion_times[completed] = loop.time()
 
-        task.add_done_callback(record_completion)
+        self._completion_callback(task, record_completion)
 
     async def _run_turn(self, total_deadline: float) -> PttSessionOutcome:
         handshake_deadline = min(
             self._deadlines.deadline_after(_HANDSHAKE_SECONDS),
             total_deadline,
         )
         try:
             await self._send_control(
                 PttControl.session_open(self._turn_id, self._input_mode),
                 deadline=handshake_deadline,
@@ -631,40 +807,50 @@ class CorePttSessionSupervisor:
                 audio_format=TRANSPORT_AUDIO_FORMAT,
                 pcm=capture,
             )
         except Exception:
             _wipe(capture)
             raise _SessionFailure(
                 PttSessionOutcome.CAPTURE_FAILED,
                 PttErrorReason.CAPTURE_FAILED,
             ) from None
 
-        provider_deadline = min(
-            self._deadlines.deadline_after(_PROVIDER_SECONDS),
-            total_deadline,
-        )
-        self._provider_task = asyncio.create_task(
-            _capture(self._collect_playback(captured)),
-            name="core-ptt-provider",
-        )
-        self._register_completion_time(self._provider_task)
+        def retain_provider(task: asyncio.Task[_Outcome[bytearray]]) -> None:
+            self._provider_disposal_ticket = self._retain_completion(task)
+            self._register_completion_time(task)
+
+        try:
+            provider_deadline = min(
+                self._deadlines.deadline_after(_PROVIDER_SECONDS),
+                total_deadline,
+            )
+            self._provider_task = self._create_captured_task(
+                self._collect_playback(captured),
+                name="core-ptt-provider",
+                before_start=retain_provider,
+                on_unstarted=captured.clear,
+            )
+        except BaseException:
+            captured.clear()
+            raise
         playback_claimed = False
         try:
             provider_outcome = await self._wait_task(
                 self._provider_task,
                 deadline=provider_deadline,
             )
             if provider_outcome.error is not None:
                 raise provider_outcome.error
             if type(provider_outcome.value) is not bytearray:
                 raise CorePttSessionError("provider-playback-rejected")
             playback = provider_outcome.value
+            self._playback = playback
             playback_claimed = True
         except DeadlineCleanupIncomplete:
             raise _SessionFailure(
                 PttSessionOutcome.CLEANUP_INCOMPLETE,
                 PttErrorReason.CLEANUP_INCOMPLETE,
             ) from None
         except DeadlineExceeded:
             raise _SessionFailure(
                 PttSessionOutcome.PROVIDER_FAILED,
                 PttErrorReason.PROVIDER_FAILED,
@@ -688,24 +874,21 @@ class CorePttSessionSupervisor:
                 PttSessionOutcome.PROVIDER_FAILED,
                 PttErrorReason.PROVIDER_FAILED,
             ) from None
         except Exception:
             raise _SessionFailure(
                 PttSessionOutcome.PROVIDER_FAILED,
                 PttErrorReason.PROVIDER_FAILED,
             ) from None
         finally:
             if self._provider_task is not None and self._provider_task.done():
-                if not playback_claimed:
-                    self._wipe_completed_provider_result(self._provider_task)
-                self._provider_task = None
-        self._playback = playback
+                self._finish_provider_result(self._provider_task, claimed=playback_claimed)
         await self._play(playback, total_deadline)
 
         cleanup_deadline = min(
             self._deadlines.deadline_after(_CLEANUP_ACK_SECONDS),
             total_deadline,
         )
         try:
             await self._wait_event(self._receipt, deadline=cleanup_deadline)
             complete = self._receipt_complete is True
             await self._prepare_final_ack()
@@ -845,21 +1028,21 @@ class CorePttSessionSupervisor:
                 PttErrorReason.CAPTURE_FAILED,
             )
         return min(self._capture_started_at + _CAPTURE_SECONDS, total_deadline)
 
     async def _next_input(self, *, deadline: float) -> CorePttEvent:
         if self._input is None:
             raise _SessionFailure(
                 PttSessionOutcome.CAPTURE_FAILED,
                 PttErrorReason.CAPTURE_FAILED,
             )
-        receive = asyncio.create_task(self._input.receive())
+        receive = self._create_task(self._input.receive())
         try:
             result = await self._wait_task(receive, deadline=deadline)
         except DeadlineExceeded:
             raise _SessionFailure(
                 PttSessionOutcome.SESSION_TIMEOUT,
                 PttErrorReason.SESSION_TIMEOUT,
             ) from None
         except asyncio.CancelledError:
             if _cancellation_requested():
                 raise
@@ -911,22 +1094,22 @@ class CorePttSessionSupervisor:
             if self._finalizing.is_set():
                 return
             self._set_signal(_Signal.ADAPTER_FAILED)
 
     async def _capture_or_input(self, *, deadline: float) -> CorePttEvent | None:
         if self._input is None:
             return None
         capture: asyncio.Task[bool] | None = None
         user_input: asyncio.Task[CorePttEvent] | None = None
         try:
-            capture = asyncio.create_task(self._capture_started.wait())
-            user_input = asyncio.create_task(self._input.receive())
+            capture = self._create_task(self._capture_started.wait())
+            user_input = self._create_task(self._input.receive())
 
             async def race() -> CorePttEvent | None:
                 if capture is None or user_input is None:
                     raise CorePttSessionError("invalid-capture-input-race")
                 done, _ = await asyncio.wait(
                     {capture, user_input},
                     return_when=asyncio.FIRST_COMPLETED,
                 )
                 if user_input in done:
                     return user_input.result()
@@ -1029,20 +1212,21 @@ class CorePttSessionSupervisor:
                 (iterator, stream)
                 if iterator is not None and stream is not None and iterator is not stream
                 else (iterator if iterator is not None else stream,)
             )
             for close_target in close_targets:
                 if close_target is None:
                     continue
                 try:
                     await _close_iterator(close_target)
                 except BaseException as error:
+                    self._coverage_failed(CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
                     close_failures.append(error)
             captured.clear()
 
         fatal_failure: BaseException | None = None
         failures = tuple(
             failure for failure in (body_failure, *close_failures) if failure is not None
         )
         for failure in failures:
             if _is_scalar_fatal(failure):
                 fatal_failure = failure
@@ -1154,50 +1338,66 @@ class CorePttSessionSupervisor:
         if priority:
             await self._lane.put_priority(draft)
         else:
             await self._lane.put_normal(draft)
         if deadline is None:
             await sent
         else:
             await self._wait_operation(asyncio.shield(sent), deadline=deadline)
 
     async def _wait_operation[T](self, operation: Awaitable[T], *, deadline: float) -> T:
-        interrupt = asyncio.create_task(self._interrupt.wait())
-        work = asyncio.ensure_future(operation)
+        interrupt = self._create_task(self._interrupt.wait())
+        work = self._deadlines._ensure_attached_future(operation)
 
         async def race() -> T:
-            done, _ = await asyncio.wait({work, interrupt}, return_when=asyncio.FIRST_COMPLETED)
+            participants: set[asyncio.Future[Any]] = {work, interrupt}
+            done, _ = await asyncio.wait(participants, return_when=asyncio.FIRST_COMPLETED)
             if interrupt in done:
                 self._raise_interrupt()
             return work.result()
 
         try:
             return await self._deadlines.run(race(), deadline=deadline)
         finally:
             cleanup_complete = await self._deadlines.cancel_many(work, interrupt)
             if not cleanup_complete and not isinstance(
                 active_exception(),
                 asyncio.CancelledError,
             ):
                 raise DeadlineCleanupIncomplete
 
     async def _wait_event(self, event: asyncio.Event, *, deadline: float) -> None:
         await self._wait_operation(event.wait(), deadline=deadline)
 
     async def _wait_task[T](self, task: asyncio.Task[T], *, deadline: float) -> T:
+        self._deadlines._ensure_attached_future(task)
         try:
             return await self._wait_operation(asyncio.shield(task), deadline=deadline)
         except BaseException:
             if task is self._provider_task:
-                self._wipe_completed_provider_result(task)
+                self._finish_provider_result(task)
             raise
 
+    def _finish_provider_result[T](self, task: asyncio.Future[T], *, claimed: bool = False) -> None:
+        if not task.done():
+            return
+        ticket = self._provider_disposal_ticket
+        self._provider_disposal_ticket = None
+
+        def dispose() -> None:
+            if not claimed:
+                self._wipe_completed_provider_result(task)
+            if self._provider_task is task:
+                self._provider_task = None
+
+        self._process_completion(ticket, dispose)
+
     def _wipe_completed_provider_result[T](self, task: asyncio.Future[T]) -> None:
         if self._provider_result_wiped or not task.done() or task.cancelled():
             return
         try:
             result = task.result()
         except BaseException:
             return
         payload: object | None = result
         if isinstance(payload, _Outcome):
             if payload.error is not None:
@@ -1210,25 +1410,23 @@ class CorePttSessionSupervisor:
 
     def _register_late_provider_cleanup(
         self,
         task: asyncio.Task[_Outcome[bytearray]],
     ) -> None:
         if self._late_provider_cleanup_registered:
             return
         self._late_provider_cleanup_registered = True
 
         def settled(done: asyncio.Future[_Outcome[bytearray]]) -> None:
-            self._wipe_completed_provider_result(done)
-            if self._provider_task is done:
-                self._provider_task = None
+            self._finish_provider_result(done)
 
-        task.add_done_callback(settled)
+        self._install_callback(task, settled)
 
     def _raise_interrupt(self) -> None:
         if self._child_fatal is not None:
             fatal = self._child_fatal
             self._child_fatal = None
             _detach_exception(fatal)
             raise fatal from None
         if self._child_failed:
             raise _SessionFailure(
                 PttSessionOutcome.CLEANUP_INCOMPLETE,
@@ -1319,42 +1517,48 @@ class CorePttSessionSupervisor:
                     self._guard_transaction = transaction
                 if guarded.disposition is not GuardDisposition.ACCEPTED:
                     async with self._guard_lock:
                         if self._guard_transaction is transaction:
                             self._guard = transaction.before
                             self._guard_transaction = None
                     self._lane._reject(draft)
                     active = None
                     continue
                 operation = self._bridge.send(encoded, priority=draft.priority)
+                self._retain_candidate(operation)
 
                 async def admit(
                     candidate: Awaitable[PttSendCommit] = operation,
                     is_final_ack: bool = final_ack,
                 ) -> PttSendCommit:
                     resolution = await candidate
                     if (
                         is_final_ack
                         and type(resolution) is PttSendCommit
                         and resolution is PttSendCommit.COMMITTED
                     ):
                         self._final_ack_committed.set()
                     return resolution
 
-                send_task = self._track(
-                    asyncio.create_task(
-                        admit(),
-                        name="core-ptt-wire-send",
-                    )
+                def close_unstarted_send(
+                    candidate: Awaitable[PttSendCommit] = operation,
+                ) -> None:
+                    _close_unstarted(candidate)
+
+                send_task = self._create_task(
+                    admit(),
+                    name="core-ptt-wire-send",
+                    track=True,
+                    on_unstarted=close_unstarted_send,
                 )
                 active_send = send_task
-                output_latched = asyncio.create_task(
+                output_latched = self._create_task(
                     (
                         self._all_output_closed.wait()
                         if draft.priority
                         else self._normal_output_closed.wait()
                     ),
                     name="core-ptt-output-latch",
                 )
                 active_latch = output_latched
                 try:
                     done, _ = await asyncio.wait(
@@ -1630,44 +1834,55 @@ class CorePttSessionSupervisor:
         except asyncio.CancelledError:
             if _cancellation_requested():
                 raise
             self._set_signal(_Signal.CLOCK_FAILED)
         except BaseExceptionGroup:
             self._set_signal(_Signal.CLOCK_FAILED)
         except Exception:
             self._set_signal(_Signal.CLOCK_FAILED)
 
     def _set_signal(self, signal: _Signal, *, triggered_at: float | None = None) -> None:
+        hard_stop = self._latch_signal(signal, triggered_at=triggered_at)
+        self._spawn(
+            self._lane.latch_cleanup(poisoned=hard_stop),
+            "core-ptt-output-latch-cleanup",
+        )
+        if hard_stop:
+            self._begin_bridge_close_once()
+
+    def request_operation_cleanup(self, *, turn_id: UUID, triggered_at: float) -> None:
+        if type(turn_id) is not UUID or turn_id != self._turn_id:
+            raise CorePttSessionError("core-ptt-cleanup-turn")
+        if type(triggered_at) is not float or not isfinite(triggered_at):
+            raise CorePttSessionError("core-ptt-cleanup-timestamp")
+        self._latch_signal(_Signal.CLEANUP, triggered_at=triggered_at)
+
+    def _latch_signal(self, signal: _Signal, *, triggered_at: float | None = None) -> bool:
         self._latch_cleanup_trigger_t0(triggered_at)
         self._normal_output_closed.set()
         hard_stop = signal in {
             _Signal.PEER_CLOSED,
             _Signal.ADAPTER_FAILED,
             _Signal.PROTOCOL_POISONED,
             _Signal.WRITER_FAILED,
             _Signal.CLOCK_FAILED,
         }
         if hard_stop:
             self._all_output_closed.set()
         if (
             self._signal is _Signal.NONE
             or signal is _Signal.PROTOCOL_POISONED
             or (self._signal is _Signal.CLEANUP and hard_stop)
         ):
             self._signal = signal
-        self._spawn(
-            self._lane.latch_cleanup(poisoned=hard_stop),
-            "core-ptt-output-latch-cleanup",
-        )
         self._interrupt.set()
-        if hard_stop:
-            self._begin_bridge_close_once()
+        return hard_stop
 
     async def _cleanup(self, failure: _SessionFailure) -> PttSessionOutcome:
         if self._cleanup_started:
             return PttSessionOutcome.CLEANUP_INCOMPLETE
         self._cleanup_started = True
         loop = asyncio.get_running_loop()
         cleanup_t0 = self._latch_cleanup_trigger_t0()
         deadline_t0 = self._cleanup_deadline_anchor_t0(cleanup_t0)
         self._cleanup_loop_deadline = deadline_t0 + _CLEANUP_TOTAL_SECONDS
         poisoned = failure.poisoned or self._signal is _Signal.PROTOCOL_POISONED
@@ -1683,47 +1898,49 @@ class CorePttSessionSupervisor:
         self._normal_output_closed.set()
         if poisoned or transport_unusable:
             self._all_output_closed.set()
         if self._provider_task is not None and not self._provider_task.done():
             self._provider_task.cancel()
 
         cleanup_complete = True
         provider_close_fatal: BaseException | None = None
         abort_sent: asyncio.Task[None] | None = None
         if not poisoned and not transport_unusable:
-            abort_sent = self._track(
-                asyncio.create_task(
-                    self._send_control(
-                        PttControl.abort(self._turn_id, failure.reason),
-                        priority=True,
-                    ),
-                    name="core-ptt-abort-send",
-                )
+            abort_sent = self._create_task(
+                self._send_control(
+                    PttControl.abort(self._turn_id, failure.reason),
+                    priority=True,
+                ),
+                name="core-ptt-abort-send",
+                track=True,
             )
         provider_close: asyncio.Task[None] | None = None
         try:
             provider_close_operation = self._provider_cancellation.close_active_transport(
                 turn_id=self._turn_id
             )
+            self._retain_candidate(provider_close_operation, source_close=True)
 
             async def finish_provider_close(
                 candidate: Awaitable[None] = provider_close_operation,
             ) -> None:
                 await candidate
 
-            provider_close = self._track(
-                asyncio.create_task(
-                    finish_provider_close(),
-                    name="core-ptt-provider-close",
-                )
+            provider_close = self._create_task(
+                finish_provider_close(),
+                name="core-ptt-provider-close",
+                track=True,
+                before_start=self._register_source_close,
+                on_unstarted=lambda: _close_unstarted(provider_close_operation),
             )
         except BaseException as error:
+            self._coverage_failed(CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
             cleanup_complete = False
             if _is_scalar_fatal(error):
                 provider_close_fatal = error
             else:
                 _detach_exception(error)
         await self._lane.latch_cleanup(poisoned=poisoned)
 
         if provider_close is not None:
             try:
                 if not await self._observe_task_until(
@@ -1767,28 +1984,27 @@ class CorePttSessionSupervisor:
             return PttSessionOutcome.CLEANUP_INCOMPLETE
 
         ack_deadline = deadline_t0 + _CLEANUP_ACK_SECONDS
         try:
             remaining = ack_deadline - loop.time()
             if remaining <= 0:
                 raise TimeoutError
             await asyncio.wait_for(self._receipt.wait(), timeout=remaining)
             accepted = self._receipt_complete is True
             await self._prepare_final_ack()
-            ack_sent = self._track(
-                asyncio.create_task(
-                    self._send_control(
-                        PttControl.safety_ack(self._turn_id, accepted=accepted),
-                        priority=True,
-                    ),
-                    name="core-ptt-ack-send",
-                )
+            ack_sent = self._create_task(
+                self._send_control(
+                    PttControl.safety_ack(self._turn_id, accepted=accepted),
+                    priority=True,
+                ),
+                name="core-ptt-ack-send",
+                track=True,
             )
             if not await self._observe_task_until(
                 ack_sent,
                 deadline=ack_deadline,
                 cancelled_ok=False,
             ):
                 raise TimeoutError
             cleanup_complete = cleanup_complete and accepted
         except Exception:
             cleanup_complete = False
@@ -1893,67 +2109,74 @@ class CorePttSessionSupervisor:
                 self._bridge_close_task = None
         return self._bridge_close_complete
 
     def _begin_bridge_close_once(self) -> asyncio.Task[_Outcome[None]] | None:
         if self._bridge_closed:
             return self._bridge_close_task
         self._bridge_closed = True
         loop = asyncio.get_running_loop()
         self._bridge_close_started_at = loop.time()
         self._bridge_close_deadline = self._bridge_close_started_at + _BRIDGE_CLOSE_SECONDS
+
+        def release_late_close(completed: asyncio.Future[_Outcome[None]]) -> None:
+            if self._accept_child_failures or self._bridge_close_task is not completed:
+                return
+            self._bridge_close_task = None
+            if completed.cancelled():
+                return
+            try:
+                outcome = completed.result()
+            except BaseException as error:
+                _detach_exception(error)
+                return
+            if outcome.error is not None:
+                _detach_exception(outcome.error)
+
+        def register_close(task: asyncio.Task[_Outcome[None]]) -> None:
+            self._register_source_close(task)
+            self._completion_callback(task, release_late_close)
+
         try:
             close_operation = self._bridge.close()
+            self._retain_candidate(close_operation, source_close=True)
 
             async def finish_close(
                 candidate: Awaitable[None] = close_operation,
             ) -> None:
                 await candidate
 
-            close_task: asyncio.Task[_Outcome[None]] = self._track(
-                asyncio.create_task(
-                    _capture(finish_close()),
-                    name="core-ptt-bridge-close",
-                )
+            close_task = self._create_captured_task(
+                finish_close(),
+                name="core-ptt-bridge-close",
+                track=True,
+                before_start=register_close,
+                on_unstarted=lambda: _close_unstarted(close_operation),
             )
         except BaseException as error:
+            self._coverage_failed(CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
             self._bridge_close_complete = False
             if _is_scalar_fatal(error):
                 self._bridge_close_fatal = error
             else:
                 _detach_exception(error)
             return None
         self._bridge_close_task = close_task
 
-        def release_late_close(completed: asyncio.Task[_Outcome[None]]) -> None:
-            if self._accept_child_failures or self._bridge_close_task is not completed:
-                return
-            self._bridge_close_task = None
-            if completed.cancelled():
-                return
-            try:
-                outcome = completed.result()
-            except BaseException as error:
-                _detach_exception(error)
-                return
-            if outcome.error is not None:
-                _detach_exception(outcome.error)
-
-        close_task.add_done_callback(release_late_close)
         return close_task
 
     async def _teardown(self) -> bool:
         _wipe(self._capture)
         _wipe(self._playback)
         self._begin_bridge_close_once()
         await self._discard_guard_transaction()
-        bridge_close = asyncio.create_task(
-            _capture(self._close_bridge_once(deadline=None)),
+        bridge_close = self._create_captured_task(
+            self._close_bridge_once(deadline=None),
             name="core-ptt-bridge-close-once",
         )
         await self._lane.stop()
         loop = asyncio.get_running_loop()
         deadline = getattr(
             self,
             "_cleanup_loop_deadline",
             loop.time() + _CLEANUP_TOTAL_SECONDS,
         )
         deadline = _finite_absolute_deadline(
@@ -1972,117 +2195,136 @@ class CorePttSessionSupervisor:
             owned.append(cast(asyncio.Task[object], self._provider_task))
         for task in owned:
             if not task.done():
                 task.cancel()
 
         close_complete = True
         fatal_error: BaseException | None = None
 
         def record_teardown_error(error: BaseException) -> None:
             nonlocal close_complete, fatal_error
+            self._coverage_failed(CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
             close_complete = False
             if fatal_error is None and _is_scalar_fatal(error):
                 fatal_error = error
 
         async def observe(task: asyncio.Task[Any]) -> bool:
             try:
                 return await self._observe_task_until(
                     task,
                     deadline=deadline,
                     cancelled_ok=False,
                 )
             except BaseException as error:
                 record_teardown_error(error)
                 return False
 
         input_close: asyncio.Task[_Outcome[None]] | None = None
         if self._input is not None:
             try:
                 input_close_operation = self._input.close()
+                self._retain_candidate(input_close_operation, source_close=True)
 
                 async def finish_input_close(
                     candidate: Awaitable[None] = input_close_operation,
                 ) -> None:
                     await candidate
 
-                input_close = self._track(
-                    asyncio.create_task(
-                        _capture(finish_input_close()),
-                        name="core-ptt-input-close",
-                    )
+                input_close = self._create_captured_task(
+                    finish_input_close(),
+                    name="core-ptt-input-close",
+                    track=True,
+                    before_start=self._register_source_close,
+                    on_unstarted=lambda: _close_unstarted(input_close_operation),
                 )
             except BaseException as error:
+                self._coverage_failed(CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
                 record_teardown_error(error)
 
         pipeline_cleanup_complete = False
         pipeline_cleanup: asyncio.Task[_Outcome[bool]] | None = None
         try:
             pipeline_cleanup_operation = self._pipeline.observe_quarantine(deadline=deadline)
+            self._retain_candidate(pipeline_cleanup_operation, source_close=True)
 
             async def finish_pipeline_cleanup(
                 candidate: Awaitable[bool] = pipeline_cleanup_operation,
             ) -> bool:
                 return await candidate
 
-            pipeline_cleanup = self._track(
-                asyncio.create_task(
-                    _capture(finish_pipeline_cleanup()),
-                    name="core-ptt-pipeline-quarantine",
-                )
+            pipeline_cleanup = self._create_captured_task(
+                finish_pipeline_cleanup(),
+                name="core-ptt-pipeline-quarantine",
+                track=True,
+                before_start=self._register_source_close,
+                on_unstarted=lambda: _close_unstarted(pipeline_cleanup_operation),
             )
         except BaseException as error:
             record_teardown_error(error)
 
-        deadline_cleanup = self._track(
-            asyncio.create_task(
-                _capture(self._deadlines.observe_quarantine(deadline=deadline)),
+        deadline_cleanup: asyncio.Task[_Outcome[bool]] | None = None
+        try:
+            deadline_cleanup = self._create_captured_task(
+                self._deadlines.observe_quarantine(deadline=deadline),
                 name="core-ptt-deadline-quarantine",
+                track=True,
+                before_start=self._register_source_close,
             )
-        )
+        except BaseException as error:
+            record_teardown_error(error)
 
         if owned:
             remaining = max(0.0, deadline - loop.time())
             await asyncio.wait(owned, timeout=remaining)
             await asyncio.sleep(0)
         runtime_live = {task for task in owned if not task.done()}
 
         if input_close is not None and not await observe(input_close):
             close_complete = False
         if pipeline_cleanup is not None and await observe(pipeline_cleanup):
             try:
                 pipeline_cleanup_complete = self._task_value(pipeline_cleanup) is True
             except BaseException as error:
                 record_teardown_error(error)
 
         deadline_cleanup_complete = False
-        if await observe(deadline_cleanup):
+        if deadline_cleanup is not None and await observe(deadline_cleanup):
             try:
                 deadline_cleanup_complete = self._task_value(deadline_cleanup) is True
             except BaseException as error:
                 record_teardown_error(error)
         try:
             bridge_outcome = await bridge_close
             if bridge_outcome.error is not None:
                 raise bridge_outcome.error
             if bridge_outcome.value is not True:
                 close_complete = False
         except BaseException as error:
             record_teardown_error(error)
         live = {task for task in self._tasks if not task.done()}
         self._tasks.intersection_update(live)
         if self._provider_task is not None and self._provider_task.done():
-            self._wipe_completed_provider_result(self._provider_task)
-            self._provider_task = None
+            self._finish_provider_result(self._provider_task)
         elif self._provider_task is not None:
             self._register_late_provider_cleanup(self._provider_task)
         self._decoder.abort()
         if fatal_error is not None:
             _detach_exception(fatal_error)
             raise fatal_error from None
-        return (
+        complete = (
             close_complete
             and pipeline_cleanup_complete
             and deadline_cleanup_complete
             and not runtime_live
             and not live
             and self._provider_task is None
         )
+        remaining_cleanup = (input_close, pipeline_cleanup, deadline_cleanup, bridge_close)
+        if (
+            not complete
+            and not runtime_live
+            and not live
+            and self._provider_task is None
+            and all(task is None or task.done() for task in remaining_cleanup)
+        ):
+            self._coverage_failed(CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+        return complete

## tests/unit/poc/test_session_supervisor.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_session_supervisor.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_session_supervisor.py
index 100f441..228b828 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_session_supervisor.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_session_supervisor.py
@@ -1,14 +1,16 @@
 from __future__ import annotations
 
 import asyncio
+import inspect
 from collections.abc import AsyncIterator, Awaitable, Callable, Iterable
+from contextlib import suppress
 from typing import Any, cast
 from uuid import UUID
 
 import pytest
 from tuntun_contracts.poc.framing import (
     MAX_FEED_BYTES,
     TRANSPORT_AUDIO_FORMAT,
     AckPayload,
     ControlFrame,
     ControlKind,
@@ -25,20 +27,24 @@ from tuntun_contracts.poc.framing import (
     StreamDirection,
     WireFrame,
     encode_control_frame,
     encode_pcm_frame,
 )
 from tuntun_contracts.speech import SpeechChunk
 from tuntun_core.services.poc import deadlines as deadline_module
 from tuntun_core.services.poc import session_supervisor as supervisor_module
 from tuntun_core.services.poc.ports import CapturedTurn, CorePttEvent, PttSendCommit
 from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    PrivacyOperationTracker,
+)
 
 TURN_ID = UUID("30000000-0000-4000-8000-000000000001")
 REQUEST_ID = UUID("31000000-0000-4000-8000-000000000001")
 CAPTURE_PCM = b"\x01\x00\x02\x00"
 PLAYBACK_PCM = b"\x03\x00\x04\x00"
 _RECEIPT_DEADLINE_GAP_SECONDS = 0.05
 _RECEIPT_DEADLINE_TOLERANCE_SECONDS = 0.01
 _CLEANUP_DEADLINE_TOLERANCE_SECONDS = 0.01
 _CANCELLATION_SUPPRESSING_SETUP_SECONDS = 5.0
 
@@ -1296,24 +1302,25 @@ def _record_cleanup_dispatches(
     original_dispatch = CorePttSessionSupervisor._dispatch
 
     def record_dispatch(
         self: CorePttSessionSupervisor,
         frame: WireFrame,
         *,
         now: float,
         cleanup_trigger_t0: float | None = None,
     ) -> None:
         original_dispatch(self, frame, now=now, cleanup_trigger_t0=cleanup_trigger_t0)
-        if (
-            isinstance(frame, ControlFrame)
-            and frame.control.kind in {ControlKind.STOP, ControlKind.CANCEL, ControlKind.ERROR}
-        ):
+        if isinstance(frame, ControlFrame) and frame.control.kind in {
+            ControlKind.STOP,
+            ControlKind.CANCEL,
+            ControlKind.ERROR,
+        }:
             dispatches.append(
                 (
                     frame.control.kind,
                     cleanup_trigger_t0,
                     self._cleanup_trigger_t0,  # noqa: SLF001
                     self._cleanup_deadline_t0,  # noqa: SLF001
                 )
             )
 
     monkeypatch.setattr(CorePttSessionSupervisor, "_dispatch", record_dispatch)
@@ -4612,10 +4619,816 @@ async def test_provider_completion_tie_wipes_the_unclaimed_success_buffer_once(
         clock.current = deadline
 
     with pytest.raises(
         (deadline_module.DeadlineExceeded, supervisor_module._SessionFailure)  # noqa: SLF001
     ):
         await supervisor._wait_task(provider, deadline=deadline)  # noqa: SLF001
 
     supervisor._wipe_completed_provider_result(provider)  # noqa: SLF001 - finalizer replay
     assert playback == bytearray()
     assert wipe_calls == [16]
+
+
+@pytest.mark.asyncio
+async def test_operation_drain_waits_for_actual_late_provider_pcm_disposal(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    for name in ("_PROVIDER_CLOSE_SECONDS", "_PROVIDER_JOIN_SECONDS"):
+        monkeypatch.setattr(supervisor_module, name, 0.005)
+    for name in ("_CLEANUP_ACK_SECONDS", "_CLEANUP_TOTAL_SECONDS", "_BRIDGE_CLOSE_SECONDS"):
+        monkeypatch.setattr(supervisor_module, name, 0.03)
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=REQUEST_ID, turn_id=TURN_ID, permit=None)
+    clock = _Clock()
+    pipeline = _CancellationSuppressingResultPipeline(clock)
+    input_port = _Input((CorePttEvent.START, CorePttEvent.SUBMIT))
+    supervisor = _supervisor(
+        mode=PttInputMode.CORE_TERMINAL_TOGGLE,
+        clock=clock,
+        bridge=_Bridge(mode=PttInputMode.CORE_TERMINAL_TOGGLE),
+        pipeline=pipeline,
+        input_port=input_port,
+    )
+    held: list[tuple[Callable[..., Any], Any]] = []
+
+    class HeldDisposalTask(asyncio.Task[Any]):
+        def add_done_callback(self, fn: Callable[..., Any], *, context: Any = None) -> None:
+            if (
+                self.get_name() == "core-ptt-provider"
+                and supervisor._late_provider_cleanup_registered  # noqa: SLF001
+            ):
+                held.append((fn, context))
+            else:
+                super().add_done_callback(fn, context=context)
+
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    loop.set_task_factory(lambda loop, coro, **kw: HeldDisposalTask(coro, loop=loop, **kw))
+
+    async def execute() -> PttSessionOutcome:
+        lease = tracker.enter(binding)
+        supervisor._operation_attachments = lease.attachments  # noqa: SLF001
+        supervisor._deadlines = deadline_module.DeadlineGuard(  # noqa: SLF001
+            clock, operation_attachments=lease.attachments
+        )
+        try:
+            return await supervisor.run(TURN_ID)
+        finally:
+            lease.finish_body()
+
+    run = asyncio.create_task(execute())
+    try:
+        await asyncio.wait_for(pipeline.entered.wait(), 1)
+        input_port.put(CorePttEvent.CANCEL)
+        assert await asyncio.wait_for(run, 1) is PttSessionOutcome.CLEANUP_INCOMPLETE
+        provider = supervisor._provider_task  # noqa: SLF001
+        assert provider is not None
+        drain = tracker.seal_turn(binding)
+        pipeline.release.set()
+        for _ in range(50):
+            if provider.done():
+                break
+            await asyncio.sleep(0)
+        assert provider.done()
+        await asyncio.sleep(0)
+        assert provider.result().value == bytearray(PLAYBACK_PCM)
+        assert held
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+        for callback, context in held:
+            if context is None:
+                callback(provider)
+            else:
+                context.run(callback, provider)
+        assert provider.result().value == bytearray()
+        await drain.wait(deadline=loop.time() + 1)
+        assert supervisor._provider_task is None  # noqa: SLF001
+    finally:
+        loop.set_task_factory(previous)
+        pipeline.release.set()
+        if not run.done():
+            run.cancel()
+        await asyncio.gather(run, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+async def test_provider_task_creation_failure_clears_handed_off_capture(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    clock = _Clock()
+    captured_buffers: list[bytearray] = []
+    original_take = CapturedTurn.take_ownership
+
+    def take(**kwargs: Any) -> CapturedTurn:
+        captured_buffers.append(kwargs["pcm"])
+        return original_take(**kwargs)
+
+    monkeypatch.setattr(CapturedTurn, "take_ownership", take)
+    original_create = asyncio.create_task
+
+    def create(coro: Any, *, name: str | None = None, **kwargs: Any) -> Any:
+        if name == "core-ptt-provider":
+            raise RuntimeError("provider-task-creation")
+        return original_create(coro, name=name, **kwargs)
+
+    monkeypatch.setattr(asyncio, "create_task", create)
+    supervisor = _supervisor(
+        mode=PttInputMode.REACHY_LOCAL,
+        clock=clock,
+        bridge=_Bridge(mode=PttInputMode.REACHY_LOCAL),
+        pipeline=_Pipeline(clock),
+        input_port=None,
+    )
+    assert await supervisor.run(TURN_ID) is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert len(captured_buffers) == 1
+    assert captured_buffers[0] == bytearray()
+
+
+@pytest.mark.asyncio
+async def test_final_teardown_task_creation_failure_attempts_actual_teardown(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    clock = _Clock()
+    bridge = _Bridge(mode=PttInputMode.REACHY_LOCAL)
+    supervisor = _supervisor(
+        mode=PttInputMode.REACHY_LOCAL,
+        clock=clock,
+        bridge=bridge,
+        pipeline=_Pipeline(clock),
+        input_port=None,
+    )
+    original_create = asyncio.create_task
+
+    def create(coro: Any, *, name: str | None = None, **kwargs: Any) -> Any:
+        if name == "core-ptt-final-teardown":
+            raise RuntimeError("teardown-task-creation")
+        return original_create(coro, name=name, **kwargs)
+
+    monkeypatch.setattr(asyncio, "create_task", create)
+    assert await supervisor.run(TURN_ID) is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert bridge.closed == 1
+    assert supervisor._tasks == set()  # noqa: SLF001
+
+
+@pytest.mark.asyncio
+async def test_provider_cancelled_before_start_clears_handed_off_capture(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    clock = _Clock()
+    captured_buffers: list[bytearray] = []
+    original_take = CapturedTurn.take_ownership
+
+    def take(**kwargs: Any) -> CapturedTurn:
+        captured_buffers.append(kwargs["pcm"])
+        return original_take(**kwargs)
+
+    monkeypatch.setattr(CapturedTurn, "take_ownership", take)
+    original_create = asyncio.create_task
+
+    def create(coro: Any, *, name: str | None = None, **kwargs: Any) -> Any:
+        task = original_create(coro, name=name, **kwargs)
+        if name == "core-ptt-provider":
+            task.cancel()
+        return task
+
+    monkeypatch.setattr(asyncio, "create_task", create)
+    pipeline = _Pipeline(clock)
+    supervisor = _supervisor(
+        mode=PttInputMode.REACHY_LOCAL,
+        clock=clock,
+        bridge=_Bridge(mode=PttInputMode.REACHY_LOCAL),
+        pipeline=pipeline,
+        input_port=None,
+    )
+    outcome = await supervisor.run(TURN_ID)
+    assert captured_buffers == [bytearray()]
+    assert pipeline.calls == 0
+    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+
+
+@pytest.mark.asyncio
+async def test_terminal_input_close_failure_denies_operation_drain() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=REQUEST_ID, turn_id=TURN_ID, permit=None)
+    lease = tracker.enter(binding)
+    clock = _Clock()
+
+    class FailingInputClose(_Input):
+        async def close(self) -> None:
+            raise RuntimeError("private-close-error")
+
+    supervisor = _supervisor(
+        mode=PttInputMode.CORE_TERMINAL_TOGGLE,
+        clock=clock,
+        bridge=_Bridge(mode=PttInputMode.CORE_TERMINAL_TOGGLE),
+        pipeline=_Pipeline(clock),
+        input_port=FailingInputClose((CorePttEvent.START, CorePttEvent.SUBMIT)),
+    )
+    supervisor._operation_attachments = lease.attachments  # noqa: SLF001
+    supervisor._deadlines = deadline_module.DeadlineGuard(  # noqa: SLF001
+        clock, operation_attachments=lease.attachments
+    )
+    assert await supervisor.run(TURN_ID) is PttSessionOutcome.CLEANUP_INCOMPLETE
+    lease.finish_body()
+    await asyncio.sleep(0)
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        tracker.seal_turn(binding).require_drained()
+    assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN  # noqa: SLF001
+
+
+@pytest.mark.parametrize(
+    "factory_kind", ["default", "eager", "reject_callback", "capacity", "hook_failure"]
+)
+@pytest.mark.asyncio
+async def test_tracked_playback_transfer_and_completion_failure_containment(
+    factory_kind: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    tracker = PrivacyOperationTracker(
+        None, max_pending_completion_tickets=1 if factory_kind == "capacity" else 8
+    )
+    binding = tracker.admit_turn(household_id=REQUEST_ID, turn_id=TURN_ID, permit=None)
+    lease = tracker.enter(binding)
+    clock = _Clock()
+    bridge = _Bridge(mode=PttInputMode.REACHY_LOCAL)
+    pipeline = _Pipeline(clock)
+    supervisor = _supervisor(
+        mode=PttInputMode.REACHY_LOCAL,
+        clock=clock,
+        bridge=bridge,
+        pipeline=pipeline,
+        input_port=None,
+    )
+    supervisor._operation_attachments = lease.attachments  # noqa: SLF001
+    supervisor._deadlines = deadline_module.DeadlineGuard(  # noqa: SLF001
+        clock, operation_attachments=lease.attachments
+    )
+    if factory_kind == "hook_failure":
+        original_track = supervisor._track  # noqa: SLF001
+        failed = False
+
+        def fail_once(task, *, report_child=False):
+            nonlocal failed
+            result = original_track(task, report_child=report_child)
+            if not failed:
+                failed = True
+                raise RuntimeError("private-before-start-hook")
+            return result
+
+        monkeypatch.setattr(supervisor, "_track", fail_once)
+
+    class RejectCallbackTask(asyncio.Task[Any]):
+        def add_done_callback(self, fn: Callable[..., Any], *, context: Any = None) -> None:
+            if getattr(fn, "__name__", None) == "completed":
+                raise RuntimeError("callback-rejected")
+            super().add_done_callback(fn, context=context)
+
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    if factory_kind == "eager":
+        loop.set_task_factory(asyncio.eager_task_factory)
+    elif factory_kind == "reject_callback":
+        loop.set_task_factory(lambda loop, coro, **kw: RejectCallbackTask(coro, loop=loop, **kw))
+    try:
+        outcome = await supervisor.run(TURN_ID)
+    finally:
+        loop.set_task_factory(previous)
+        lease.finish_body()
+    assert outcome is PttSessionOutcome.COMPLETED
+    assert (
+        b"".join(frame.pcm for frame in bridge.sent if isinstance(frame, PcmFrame)) == PLAYBACK_PCM
+    )
+    assert supervisor._playback == bytearray()  # noqa: SLF001
+    assert supervisor._provider_task is None  # noqa: SLF001
+    assert supervisor._tasks == set()  # noqa: SLF001
+    assert pipeline.finalized == 1
+    drain = tracker.seal_turn(binding)
+    if factory_kind in {"reject_callback", "capacity", "hook_failure"}:
+        with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+            drain.require_drained()
+    else:
+        await drain.wait(deadline=loop.time() + 1)
+
+
+@pytest.mark.asyncio
+async def test_operation_cleanup_request_is_task_free_and_preserves_stronger_signal() -> None:
+    clock = _Clock()
+    pipeline = _BlockingPipeline(clock)
+    supervisor = _supervisor(
+        mode=PttInputMode.CORE_TERMINAL_TOGGLE,
+        clock=clock,
+        bridge=_Bridge(mode=PttInputMode.CORE_TERMINAL_TOGGLE),
+        pipeline=pipeline,
+        input_port=_Input((CorePttEvent.START, CorePttEvent.SUBMIT)),
+    )
+    run = asyncio.create_task(supervisor.run(TURN_ID))
+    await pipeline.entered.wait()
+    tasks_before = asyncio.all_tasks()
+    started = asyncio.get_running_loop().time()
+    supervisor.request_operation_cleanup(turn_id=TURN_ID, triggered_at=started)
+    assert asyncio.all_tasks() == tasks_before
+    assert supervisor._cleanup_trigger_t0 == started  # noqa: SLF001
+    assert supervisor._normal_output_closed.is_set()  # noqa: SLF001
+    assert supervisor._interrupt.is_set()  # noqa: SLF001
+    supervisor._signal = supervisor_module._Signal.PROTOCOL_POISONED  # noqa: SLF001
+    supervisor.request_operation_cleanup(turn_id=TURN_ID, triggered_at=started + 1)
+    assert supervisor._signal is supervisor_module._Signal.PROTOCOL_POISONED  # noqa: SLF001
+    assert supervisor._cleanup_trigger_t0 == started  # noqa: SLF001
+    assert asyncio.all_tasks() == tasks_before
+    with pytest.raises(supervisor_module.CorePttSessionError, match="cleanup-turn"):
+        supervisor.request_operation_cleanup(turn_id=REQUEST_ID, triggered_at=started)
+    assert await asyncio.wait_for(run, 1) is PttSessionOutcome.CLEANUP_INCOMPLETE
+
+
+@pytest.mark.asyncio
+async def test_final_teardown_cancelled_before_start_faults_coverage(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=REQUEST_ID, turn_id=TURN_ID, permit=None)
+    lease = tracker.enter(binding)
+    clock = _Clock()
+    supervisor = _supervisor(
+        mode=PttInputMode.REACHY_LOCAL,
+        clock=clock,
+        bridge=_Bridge(mode=PttInputMode.REACHY_LOCAL),
+        pipeline=_Pipeline(clock),
+        input_port=None,
+    )
+    supervisor._operation_attachments = lease.attachments  # noqa: SLF001
+    supervisor._deadlines = deadline_module.DeadlineGuard(  # noqa: SLF001
+        clock, operation_attachments=lease.attachments
+    )
+    original_create = asyncio.create_task
+
+    def create(coro: Any, *, name: str | None = None, **kwargs: Any) -> Any:
+        task = original_create(coro, name=name, **kwargs)
+        if name == "core-ptt-final-teardown":
+            task.cancel("teardown-pre-start")
+        return task
+
+    monkeypatch.setattr(asyncio, "create_task", create)
+    try:
+        with pytest.raises(asyncio.CancelledError):
+            await supervisor.run(TURN_ID)
+        lease.finish_body()
+        assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN  # noqa: SLF001
+    finally:
+        # Test cleanup has explicit descendant authority while the body remains open.
+        if not lease._finished:  # noqa: SLF001
+            await supervisor._teardown()  # noqa: SLF001
+            lease.finish_body()
+        else:
+            for task in tuple(supervisor._tasks):  # noqa: SLF001
+                task.cancel()
+            await asyncio.gather(*supervisor._tasks, return_exceptions=True)  # noqa: SLF001
+
+
+@pytest.mark.parametrize("late_error", [False, True])
+@pytest.mark.asyncio
+async def test_bridge_close_retains_original_future_even_when_await_returns_early(
+    late_error: bool,
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=REQUEST_ID, turn_id=TURN_ID, permit=None)
+    lease = tracker.enter(binding)
+
+    class EarlyAwaitFuture(asyncio.Future[None]):
+        def __await__(self):
+            if False:
+                yield
+            return None
+
+    original_close = EarlyAwaitFuture()
+
+    class FutureCloseBridge(_Bridge):
+        def close(self) -> Awaitable[None]:
+            self.output_fenced = True
+            self.closed += 1
+            return original_close
+
+    clock = _Clock()
+    supervisor = _supervisor(
+        mode=PttInputMode.REACHY_LOCAL,
+        clock=clock,
+        bridge=FutureCloseBridge(mode=PttInputMode.REACHY_LOCAL),
+        pipeline=_Pipeline(clock),
+        input_port=None,
+    )
+    supervisor._operation_attachments = lease.attachments  # noqa: SLF001
+    supervisor._deadlines = deadline_module.DeadlineGuard(  # noqa: SLF001
+        clock, operation_attachments=lease.attachments
+    )
+    assert await supervisor.run(TURN_ID) is PttSessionOutcome.COMPLETED
+    lease.finish_body()
+    drain = tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    if late_error:
+        original_close.set_exception(RuntimeError("private-late-close"))
+        original_close.exception()
+        with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+            await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+    else:
+        original_close.set_result(None)
+        await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+
+
+@pytest.mark.asyncio
+async def test_terminal_provider_transport_close_failure_denies_operation_drain() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=REQUEST_ID, turn_id=TURN_ID, permit=None)
+    lease = tracker.enter(binding)
+    clock = _Clock()
+    supervisor = _supervisor(
+        mode=PttInputMode.CORE_TERMINAL_TOGGLE,
+        clock=clock,
+        bridge=_Bridge(mode=PttInputMode.CORE_TERMINAL_TOGGLE),
+        pipeline=_Pipeline(clock),
+        input_port=_Input((CorePttEvent.CANCEL,)),
+        cancellation=_SynchronousFailingCancellation(RuntimeError("private-close")),
+    )
+    supervisor._operation_attachments = lease.attachments  # noqa: SLF001
+    supervisor._deadlines = deadline_module.DeadlineGuard(  # noqa: SLF001
+        clock, operation_attachments=lease.attachments
+    )
+    assert await supervisor.run(TURN_ID) is PttSessionOutcome.CLEANUP_INCOMPLETE
+    lease.finish_body()
+    assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN  # noqa: SLF001
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        tracker.seal_turn(binding).require_drained()
+
+
+@pytest.mark.asyncio
+async def test_bridge_close_task_creation_failure_closes_only_unstarted_wrapper(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    close_operations: list[Any] = []
+
+    class ObservedCloseBridge(_Bridge):
+        def close(self) -> Awaitable[None]:
+            operation = super().close()
+            close_operations.append(operation)
+            return operation
+
+    original_create = asyncio.create_task
+
+    def create(coro: Any, *, name: str | None = None, **kwargs: Any) -> Any:
+        if name == "core-ptt-bridge-close":
+            raise RuntimeError("close-task-creation")
+        return original_create(coro, name=name, **kwargs)
+
+    monkeypatch.setattr(asyncio, "create_task", create)
+    clock = _Clock()
+    supervisor = _supervisor(
+        mode=PttInputMode.REACHY_LOCAL,
+        clock=clock,
+        bridge=ObservedCloseBridge(mode=PttInputMode.REACHY_LOCAL),
+        pipeline=_Pipeline(clock),
+        input_port=None,
+    )
+    assert await supervisor.run(TURN_ID) is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert len(close_operations) == 1
+    assert inspect.getcoroutinestate(close_operations[0]) == inspect.CORO_CLOSED
+
+
+@pytest.mark.parametrize("request_at", ["before_bind", "final_ack"])
+@pytest.mark.asyncio
+async def test_real_phase_binds_supervisor_and_closes_after_session_cleanup_request(
+    request_at: str, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    from tests.integration.test_provider_operation_drain import _composition
+
+    for name in ("_CLEANUP_ACK_SECONDS", "_CLEANUP_TOTAL_SECONDS", "_BRIDGE_CLOSE_SECONDS"):
+        monkeypatch.setattr(supervisor_module, name, 0.03)
+    tracker, budget, reachy, _, sessions = _composition()
+    await sessions.open(REQUEST_ID, TURN_ID)
+    binding = tracker.require_active_turn(household_id=REQUEST_ID, turn_id=TURN_ID)
+    requested = asyncio.Event()
+    original_requests: list[float] = []
+
+    def register(request):
+        def deliver(triggered_at: float) -> None:
+            original_requests.append(triggered_at)
+            request(triggered_at)
+            requested.set()
+
+        return sessions.register_ptt_cleanup(binding, deliver)
+
+    phase = PttExecutionPhase(tracker=tracker, binding=binding, register_cleanup=register)
+    transport_closes: list[None] = []
+
+    async def close_transport() -> None:
+        transport_closes.append(None)
+
+    phase.install_transport(close_transport)
+    phase.ready()
+    phase.begin_execution()
+    ack_entered, ack_release = asyncio.Event(), asyncio.Event()
+
+    class AckBridge(_Bridge):
+        async def send(self, frame: bytes, *, priority: bool = False) -> PttSendCommit:
+            decoded = FrameDecoder().feed(frame)
+            result = await super().send(frame, priority=priority)
+            if (
+                decoded
+                and isinstance(decoded[0], ControlFrame)
+                and decoded[0].control.kind is ControlKind.SAFETY_ACK
+            ):
+                ack_entered.set()
+                await ack_release.wait()
+            return result
+
+    clock = _Clock()
+    bridge = AckBridge(mode=PttInputMode.REACHY_LOCAL)
+    pipeline = _Pipeline(clock)
+    supervisor = CorePttSessionSupervisor(
+        input_mode=PttInputMode.REACHY_LOCAL,
+        input_port=None,
+        bridge=bridge,
+        pipeline=pipeline,
+        provider_cancellation=_Cancellation(),
+        clock=clock,
+        execution=phase,
+    )
+    assert supervisor._operation_attachments is phase.attachments  # noqa: SLF001
+    assert supervisor._deadlines._operation_attachments is phase.attachments  # noqa: SLF001
+
+    async def cancel_session() -> None:
+        if request_at == "final_ack":
+            await ack_entered.wait()
+        await sessions.cancel(TURN_ID, "privacy")
+
+    cancellation = asyncio.create_task(cancel_session())
+
+    async def release_ack() -> None:
+        await requested.wait()
+        assert not budget.reconciliations
+        assert reachy.stopped_turns == [TURN_ID]
+        ack_release.set()
+
+    release = asyncio.create_task(release_ack())
+    try:
+        if request_at == "before_bind":
+            await asyncio.wait_for(requested.wait(), 1)
+        outcome = await supervisor.run(TURN_ID)
+        report = await phase.close_execution()
+        await asyncio.wait_for(cancellation, 1)
+        await release
+        assert report.complete and report.seal_requested
+        assert transport_closes == [None]
+        assert supervisor._cleanup_trigger_t0 == original_requests[0]  # noqa: SLF001
+        assert len(budget.reconciliations) == 1
+        kinds = [frame.control.kind for frame in bridge.sent if isinstance(frame, ControlFrame)]
+        if request_at == "before_bind":
+            assert pipeline.calls == 0
+            assert ControlKind.SESSION_OPEN not in kinds
+            assert outcome is not PttSessionOutcome.COMPLETED
+        else:
+            assert kinds.count(ControlKind.SAFETY_ACK) == 1
+            assert ControlKind.ABORT not in kinds
+    finally:
+        ack_release.set()
+        await phase.close_execution()
+        await asyncio.gather(cancellation, release, return_exceptions=True)
+
+
+@pytest.mark.parametrize("target", ["pcm_send", "provider_close"])
+@pytest.mark.parametrize("failure", ["creation", "pre_start_cancel"])
+@pytest.mark.asyncio
+async def test_nested_operation_is_disposed_when_its_owner_never_starts(
+    target: str, failure: str, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=REQUEST_ID, turn_id=TURN_ID, permit=None)
+    lease = tracker.enter(binding)
+    clock = _Clock()
+    operations: list[Any] = []
+    reject_next_send = False
+
+    class ObservedSendBridge(_Bridge):
+        def send(self, frame: bytes, *, priority: bool = False) -> Awaitable[PttSendCommit]:
+            nonlocal reject_next_send
+            operation = super().send(frame, priority=priority)
+            if target == "pcm_send" and isinstance(FrameDecoder().feed(frame)[0], PcmFrame):
+                operations.append(operation)
+                reject_next_send = True
+            return operation
+
+    class ObservedCancellation(_Cancellation):
+        def close_active_transport(self, *, turn_id: UUID) -> Awaitable[None]:
+            operation = super().close_active_transport(turn_id=turn_id)
+            operations.append(operation)
+            return operation
+
+    original_create = asyncio.create_task
+
+    def create(coro: Any, *, name: str | None = None, **kwargs: Any) -> Any:
+        nonlocal reject_next_send
+        affected = (target == "provider_close" and name == "core-ptt-provider-close") or (
+            target == "pcm_send" and name == "core-ptt-wire-send" and reject_next_send
+        )
+        if affected:
+            reject_next_send = False
+            if failure == "creation":
+                raise RuntimeError("nested-owner-creation")
+        task = original_create(coro, name=name, **kwargs)
+        if affected:
+            task.cancel("nested-owner-pre-start")
+        return task
+
+    monkeypatch.setattr(asyncio, "create_task", create)
+    supervisor = _supervisor(
+        mode=PttInputMode.CORE_TERMINAL_TOGGLE,
+        clock=clock,
+        bridge=ObservedSendBridge(mode=PttInputMode.CORE_TERMINAL_TOGGLE),
+        pipeline=_Pipeline(clock),
+        input_port=_Input(
+            (CorePttEvent.CANCEL,)
+            if target == "provider_close"
+            else (CorePttEvent.START, CorePttEvent.SUBMIT)
+        ),
+        cancellation=ObservedCancellation() if target == "provider_close" else None,
+    )
+    supervisor._operation_attachments = lease.attachments  # noqa: SLF001
+    supervisor._deadlines = deadline_module.DeadlineGuard(  # noqa: SLF001
+        clock, operation_attachments=lease.attachments
+    )
+    try:
+        assert await supervisor.run(TURN_ID) is PttSessionOutcome.CLEANUP_INCOMPLETE
+        lease.finish_body()
+        assert len(operations) == 1
+        assert inspect.getcoroutinestate(operations[0]) == inspect.CORO_CLOSED
+        assert operations[0].cr_frame is None
+        drain = tracker.seal_turn(binding)
+        if target == "provider_close":
+            with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+                drain.require_drained()
+        else:
+            await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+    finally:
+        for operation in operations:
+            if inspect.getcoroutinestate(operation) == inspect.CORO_CREATED:
+                operation.close()
+        lease.finish_body()
+
+
+@pytest.mark.parametrize("observer", ["pipeline", "deadline"])
+@pytest.mark.parametrize("failure", ["factory", "immediate", "late"])
+@pytest.mark.asyncio
+async def test_observer_failure_cannot_be_masked_by_a_late_provider(
+    observer: str, failure: str, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    for name in ("_PROVIDER_CLOSE_SECONDS", "_PROVIDER_JOIN_SECONDS"):
+        monkeypatch.setattr(supervisor_module, name, 0.005)
+    for name in ("_CLEANUP_ACK_SECONDS", "_CLEANUP_TOTAL_SECONDS", "_BRIDGE_CLOSE_SECONDS"):
+        monkeypatch.setattr(supervisor_module, name, 0.03)
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=REQUEST_ID, turn_id=TURN_ID, permit=None)
+    clock = _Clock()
+    pipeline = _CancellationSuppressingResultPipeline(clock)
+    input_port = _Input((CorePttEvent.START, CorePttEvent.SUBMIT))
+    supervisor = _supervisor(
+        mode=PttInputMode.CORE_TERMINAL_TOGGLE,
+        clock=clock,
+        bridge=_Bridge(mode=PttInputMode.CORE_TERMINAL_TOGGLE),
+        pipeline=pipeline,
+        input_port=input_port,
+    )
+    observer_release = asyncio.Event()
+    observer_tasks: list[asyncio.Task[Any]] = []
+
+    async def fail_observer() -> bool:
+        task = asyncio.current_task()
+        assert task is not None
+        observer_tasks.append(task)
+        if failure == "late":
+            while not observer_release.is_set():
+                with suppress(asyncio.CancelledError):
+                    await observer_release.wait()
+        raise RuntimeError("private-quarantine-observer-failure")
+
+    def failing_observer(*, deadline: float) -> Awaitable[bool]:
+        if failure == "factory":
+            raise RuntimeError("private-quarantine-observer-factory")
+        return fail_observer()
+
+    if observer == "pipeline":
+        monkeypatch.setattr(pipeline, "observe_quarantine", failing_observer)
+    else:
+        original_observe = deadline_module.DeadlineGuard.observe_quarantine
+
+        def deadline_observer(guard, *, deadline):
+            if guard is supervisor._deadlines:  # noqa: SLF001
+                return failing_observer(deadline=deadline)
+            return original_observe(guard, deadline=deadline)
+
+        monkeypatch.setattr(deadline_module.DeadlineGuard, "observe_quarantine", deadline_observer)
+
+    async def execute() -> PttSessionOutcome:
+        lease = tracker.enter(binding)
+        supervisor._operation_attachments = lease.attachments  # noqa: SLF001
+        supervisor._deadlines = deadline_module.DeadlineGuard(  # noqa: SLF001
+            clock, operation_attachments=lease.attachments
+        )
+        try:
+            return await supervisor.run(TURN_ID)
+        finally:
+            lease.finish_body()
+
+    run = asyncio.create_task(execute())
+    try:
+        await asyncio.wait_for(pipeline.entered.wait(), 1)
+        input_port.put(CorePttEvent.CANCEL)
+        assert await asyncio.wait_for(run, 1) is PttSessionOutcome.CLEANUP_INCOMPLETE
+        provider = supervisor._provider_task  # noqa: SLF001
+        assert provider is not None and not provider.done()
+        drain = tracker.seal_turn(binding)
+        if failure == "late":
+            assert tracker._fault is None  # noqa: SLF001 - unfinished is not a terminal failure
+            with pytest.raises(RuntimeError, match="operation_pending"):
+                drain.require_drained()
+        pipeline.release.set()
+        await asyncio.wait_for(asyncio.shield(provider), 1)
+        observer_release.set()
+        await asyncio.gather(*observer_tasks, return_exceptions=True)
+        await asyncio.sleep(0)
+        assert provider.result().value == bytearray()
+        assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN  # noqa: SLF001
+        with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+            await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+    finally:
+        pipeline.release.set()
+        observer_release.set()
+        await asyncio.gather(run, *observer_tasks, return_exceptions=True)
+
+
+@pytest.mark.parametrize("target", ["pcm_send", "provider_close"])
+@pytest.mark.asyncio
+async def test_nested_disposal_does_not_close_a_live_borrowed_coroutine(
+    target: str, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=REQUEST_ID, turn_id=TURN_ID, permit=None)
+    lease = tracker.enter(binding)
+    entered, release = asyncio.Event(), asyncio.Event()
+
+    async def foreign_operation() -> Any:
+        entered.set()
+        await release.wait()
+        return PttSendCommit.COMMITTED if target == "pcm_send" else None
+
+    operation = foreign_operation()
+    foreign_owner = asyncio.create_task(operation)
+    lease.attachments.retain(foreign_owner)
+    await entered.wait()
+    reject_send = False
+
+    class BorrowingBridge(_Bridge):
+        def send(self, frame: bytes, *, priority: bool = False) -> Awaitable[PttSendCommit]:
+            nonlocal reject_send
+            if target == "pcm_send" and isinstance(FrameDecoder().feed(frame)[0], PcmFrame):
+                reject_send = True
+                return operation
+            return super().send(frame, priority=priority)
+
+    class BorrowingCancellation(_Cancellation):
+        def close_active_transport(self, *, turn_id: UUID) -> Awaitable[None]:
+            return operation
+
+    original_create = asyncio.create_task
+
+    def create(coro: Any, *, name: str | None = None, **kwargs: Any) -> Any:
+        if (target == "provider_close" and name == "core-ptt-provider-close") or (
+            target == "pcm_send" and name == "core-ptt-wire-send" and reject_send
+        ):
+            raise RuntimeError("borrowed-wrapper-creation")
+        return original_create(coro, name=name, **kwargs)
+
+    monkeypatch.setattr(asyncio, "create_task", create)
+    clock = _Clock()
+    supervisor = _supervisor(
+        mode=PttInputMode.CORE_TERMINAL_TOGGLE,
+        clock=clock,
+        bridge=BorrowingBridge(mode=PttInputMode.CORE_TERMINAL_TOGGLE),
+        pipeline=_Pipeline(clock),
+        input_port=_Input(
+            (CorePttEvent.CANCEL,)
+            if target == "provider_close"
+            else (CorePttEvent.START, CorePttEvent.SUBMIT)
+        ),
+        cancellation=BorrowingCancellation() if target == "provider_close" else None,
+    )
+    supervisor._operation_attachments = lease.attachments  # noqa: SLF001
+    supervisor._deadlines = deadline_module.DeadlineGuard(  # noqa: SLF001
+        clock, operation_attachments=lease.attachments
+    )
+    try:
+        assert await supervisor.run(TURN_ID) is PttSessionOutcome.CLEANUP_INCOMPLETE
+        assert inspect.getcoroutinestate(operation) == inspect.CORO_SUSPENDED
+        assert not foreign_owner.done() and not foreign_owner.cancelling()
+    finally:
+        release.set()
+        await foreign_owner
+        lease.finish_body()
