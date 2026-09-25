# ptt-operation-lifetime incremental review accepted-v4

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/privacy/operation_lifetime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/privacy/operation_lifetime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
index 1b20ba4..c4c5fc9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
@@ -1,32 +1,38 @@
-"""Bounded, passive coverage of lexical provider bodies for one event loop."""
+"""Bounded, passive coverage of operation bodies and their actual descendants."""
 
 from __future__ import annotations
 
 import asyncio
 import math
 import threading
 from collections.abc import Callable
-from dataclasses import dataclass
+from dataclasses import dataclass, field
 from enum import StrEnum
+from typing import TypeVar, cast
 from uuid import UUID
 
 from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
 from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
 
 _HANDLE_KEY = object()
+_T = TypeVar("_T")
 
 
 class CoverageFaultCode(StrEnum):
     OWNER_EXIT_WITH_OPEN_BODY = "owner_exit_with_open_body"
     CALLBACK_REGISTRATION = "callback_registration"
     SOURCE_CLOSE_UNPROVEN = "source_close_unproven"
+    RETAINED_CAPACITY = "retained_capacity"
+    ATTACHMENT_FAILED = "attachment_failed"
+    COMPLETION_PROCESSING_FAILED = "completion_processing_failed"
+    CLEANUP_REQUEST_FAILED = "cleanup_request_failed"
 
 
 class TurnBinding:
     """Opaque process-local identity; only the admitting tracker can use it."""
 
     __slots__ = ("_tracker", "_household", "_turn", "_permit")
 
     def __init__(
         self,
         key: object,
@@ -37,60 +43,116 @@ class TurnBinding:
     ) -> None:
         if key is not _HANDLE_KEY:
             raise TypeError("operation_private_handle")
         self._tracker = tracker
         self._household = household
         self._turn = turn
         self._permit = permit
 
 
 class OperationLease:
-    __slots__ = ("_tracker", "_binding", "_finished")
+    __slots__ = ("_tracker", "_binding", "_finished", "_attachments")
 
     def __init__(self, key: object, tracker: PrivacyOperationTracker, binding: TurnBinding):
         if key is not _HANDLE_KEY:
             raise TypeError("operation_private_handle")
         self._tracker = tracker
         self._binding = binding
         self._finished = False
+        self._attachments = OperationAttachments(_HANDLE_KEY, self)
+
+    @property
+    def attachments(self) -> OperationAttachments:
+        return self._attachments
+
+    def _body_entry(self) -> _Entry:
+        entry = self._tracker._entry(self)
+        if not entry.body_open:
+            raise RuntimeError("operation_body_finished")
+        return entry
 
     def require_active(self) -> None:
-        self._tracker._entry(self)
+        self._body_entry()
         self._tracker._active(self._binding)
 
     def suspend_body(self) -> None:
-        entry = self._tracker._entry(self)
+        entry = self._body_entry()
         if entry.task is not asyncio.current_task():
             raise RuntimeError("operation_execution_owner")
         self._tracker._unbind(entry)
 
     def resume_body(self) -> None:
-        entry = self._tracker._entry(self)
+        entry = self._body_entry()
         if entry.task is not None:
             raise RuntimeError("operation_body_already_running")
         self._tracker._bind(entry)
 
     def finish_body(self) -> None:
         self._tracker._affinity()
         if self._finished:
             return
         entry = self._tracker._entry(self)
         if entry.task is None or (
             entry.task is not asyncio.current_task() and not asyncio.Future.done(entry.task)
         ):
             raise RuntimeError("operation_execution_owner")
         self._tracker._unbind(entry)
-        del self._tracker._entries[id(self)]
+        entry.body_open = False
         self._finished = True
+        for record in tuple(entry.retained.values()):
+            self._tracker._release_record(entry, record)
+        self._tracker._release_entry(entry)
         self._tracker._notify()
 
 
+class OperationAttachments:
+    """Opaque attachment capability; possession alone does not authorize retain."""
+
+    __slots__ = ("_lease", "_scope_active")
+
+    def __init__(self, key: object, lease: OperationLease, *, scoped: bool = False) -> None:
+        if key is not _HANDLE_KEY:
+            raise TypeError("operation_private_handle")
+        self._lease = lease
+        self._scope_active: bool | None = True if scoped else None
+
+    def retain(
+        self, future: asyncio.Future[_T], *, completion: bool = False
+    ) -> CompletionTicket | None:
+        return self._lease._tracker._retain(
+            self, cast(asyncio.Future[object], future), completion=completion
+        )
+
+    def coverage_failed(self, *, code: CoverageFaultCode) -> None:
+        tracker = self._lease._tracker
+        tracker._affinity()
+        if self._scope_active is False:
+            raise RuntimeError("operation_attachment_owner")
+        tracker.coverage_failed(code=code)
+
+
+class CompletionTicket:
+    """One synchronous terminal processor reserved against one actual Future."""
+
+    __slots__ = ("_lease", "_record", "_started")
+
+    def __init__(self, key: object, lease: OperationLease, record: _RetainedRecord) -> None:
+        if key is not _HANDLE_KEY:
+            raise TypeError("operation_private_handle")
+        self._lease = lease
+        self._record = record
+        self._started = False
+
+    def finish(self, process: Callable[[OperationAttachments], None]) -> None:
+        self._lease._tracker._finish_ticket(self, process)
+
+
 class TurnDrain:
     __slots__ = ("_tracker", "_binding")
 
     def __init__(self, key: object, tracker: PrivacyOperationTracker, binding: TurnBinding):
         if key is not _HANDLE_KEY:
             raise TypeError("operation_private_handle")
         self._tracker = tracker
         self._binding = binding
 
     def require_not_joining(self, requester: asyncio.Task[object] | None) -> None:
@@ -141,45 +203,64 @@ class TurnDrain:
 
 @dataclass(slots=True)
 class _TurnState:
     binding: TurnBinding
     drain: TurnDrain | None = None
 
 
 @dataclass(slots=True)
 class _Entry:
     lease: OperationLease
+    body_open: bool = True
+    retained: dict[int, _RetainedRecord] = field(default_factory=dict)
     task: asyncio.Task[object] | None = None
     token: object | None = None
     callback: Callable[[asyncio.Future[object]], None] | None = None
 
 
+@dataclass(slots=True)
+class _RetainedRecord:
+    future: asyncio.Future[object]
+    tickets: dict[int, CompletionTicket] = field(default_factory=dict)
+    callback: Callable[[asyncio.Future[object]], None] | None = None
+
+
 class PrivacyOperationTracker:
     def __init__(
         self,
         authority: PrivacyAuthorityStore | None,
         *,
         max_turns: int = 1,
         max_operations: int = 16,
         max_waiters: int = 4,
+        max_retained_records: int = 128,
+        max_pending_completion_tickets: int = 8,
     ) -> None:
         if authority is not None and type(authority) is not PrivacyAuthorityStore:
             raise TypeError("operation_exact_authority_required")
         if any(
             type(limit) is not int or not 1 <= limit <= upper
-            for limit, upper in ((max_turns, 16), (max_operations, 256), (max_waiters, 16))
+            for limit, upper in (
+                (max_turns, 16),
+                (max_operations, 256),
+                (max_waiters, 16),
+                (max_retained_records, 128),
+                (max_pending_completion_tickets, 8),
+            )
         ):
             raise ValueError("operation_positive_capacity_required")
         self._authority = authority
         self._max_turns = max_turns
         self._max_operations = max_operations
         self._max_waiters = max_waiters
+        self._max_retained_records = max_retained_records
+        self._max_pending_completion_tickets = max_pending_completion_tickets
         self._loop: asyncio.AbstractEventLoop | None = None
         self._thread: int | None = None
         self._turns: dict[UUID, _TurnState] = {}
         self._entries: dict[int, _Entry] = {}
         self._waiters: dict[int, asyncio.Future[None]] = {}
         self._fault: CoverageFaultCode | None = None
         self._fault_count = 0
 
     @property
     def authority(self) -> PrivacyAuthorityStore | None:
@@ -268,21 +349,28 @@ class PrivacyOperationTracker:
             self._unbind(entry)
             del self._entries[id(lease)]
             raise
         return lease
 
     def require_not_joining(
         self, binding: TurnBinding, requester: asyncio.Task[object] | None
     ) -> None:
         self._state(binding)
         if requester is not None and any(
-            entry.lease._binding is binding and entry.task is requester
+            entry.lease._binding is binding
+            and (
+                entry.task is requester
+                or any(
+                    record.future is requester and not asyncio.Future.done(record.future)
+                    for record in entry.retained.values()
+                )
+            )
             for entry in self._entries.values()
         ):
             raise RuntimeError("operation_self_join")
 
     def seal_turn(self, binding: TurnBinding) -> TurnDrain:
         state = self._state(binding)
         if state.drain is None:
             state.drain = TurnDrain(_HANDLE_KEY, self, binding)
         return state.drain
 
@@ -303,20 +391,174 @@ class PrivacyOperationTracker:
         self._fault_count = min(255, self._fault_count + 1)
         self._notify()
 
     def _entry(self, lease: OperationLease) -> _Entry:
         self._affinity()
         entry = self._entries.get(id(lease))
         if entry is None or entry.lease is not lease:
             raise RuntimeError("operation_invalid_lease")
         return entry
 
+    def _attachment_entry(self, attachments: OperationAttachments) -> _Entry:
+        self._affinity()
+        lease = attachments._lease
+        entry = self._entries.get(id(lease))
+        task = asyncio.current_task()
+        if (
+            entry is not None
+            and entry.lease is lease
+            and (
+                attachments._scope_active is True
+                or (
+                    attachments is lease._attachments
+                    and task is not None
+                    and (
+                        (entry.body_open and entry.task is task)
+                        or any(
+                            record.future is task and not asyncio.Future.done(record.future)
+                            for record in entry.retained.values()
+                        )
+                    )
+                )
+            )
+        ):
+            return entry
+        self.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
+        raise RuntimeError("operation_attachment_owner")
+
+    def _retain(
+        self,
+        attachments: OperationAttachments,
+        future: asyncio.Future[object],
+        *,
+        completion: bool,
+    ) -> CompletionTicket | None:
+        entry = self._attachment_entry(attachments)
+        try:
+            valid = (
+                isinstance(future, asyncio.Future)
+                and asyncio.Future.get_loop(future) is self._loop
+                and type(completion) is bool
+            )
+        except BaseException:
+            valid = False
+        if not valid:
+            self.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
+            raise TypeError("operation_bound_future_required")
+        # Completion may be observable before its queued callback is dispatched.
+        # Capacity counts live obligations, not that callback scheduling delay.
+        for previous in tuple(entry.retained.values()):
+            self._release_record(entry, previous)
+        record = entry.retained.get(id(future))
+        fresh = record is None
+        if record is None:
+            if len(entry.retained) >= self._max_retained_records:
+                self.coverage_failed(code=CoverageFaultCode.RETAINED_CAPACITY)
+                raise RuntimeError("operation_retained_capacity")
+            record = _RetainedRecord(future)
+            entry.retained[id(future)] = record
+        elif record.future is not future:
+            self.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
+            raise RuntimeError("operation_attachment_identity")
+        ticket = None
+        if completion:
+            if len(record.tickets) >= self._max_pending_completion_tickets:
+                self.coverage_failed(code=CoverageFaultCode.RETAINED_CAPACITY)
+                raise RuntimeError("operation_completion_ticket_capacity")
+            ticket = CompletionTicket(_HANDLE_KEY, entry.lease, record)
+            record.tickets[id(ticket)] = ticket
+        if fresh:
+            self._register_retained(entry, record)
+        self._release_record(entry, record)
+        if fresh or ticket is not None:
+            self._notify()
+        return ticket
+
+    def _register_retained(self, entry: _Entry, record: _RetainedRecord) -> None:
+        def retained_done(owner: asyncio.Future[object]) -> None:
+            self._affinity()
+            if (
+                self._entries.get(id(entry.lease)) is not entry
+                or entry.retained.get(id(record.future)) is not record
+            ):
+                return
+            if owner is not record.future or not asyncio.Future.done(record.future):
+                self.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
+                return
+            self._release_record(entry, record)
+
+        record.callback = retained_done
+        try:
+            self._install_retained_callback(record.future, retained_done)
+        except BaseException:
+            self.coverage_failed(code=CoverageFaultCode.CALLBACK_REGISTRATION)
+            raise RuntimeError("operation_callback_registration") from None
+
+    @staticmethod
+    def _install_retained_callback(
+        future: asyncio.Future[object], callback: Callable[[asyncio.Future[object]], None]
+    ) -> None:
+        asyncio.Future.add_done_callback(future, callback)
+
+    def _finish_ticket(
+        self, ticket: CompletionTicket, process: Callable[[OperationAttachments], None]
+    ) -> None:
+        self._affinity()
+        entry = self._entries.get(id(ticket._lease))
+        record = ticket._record
+        if (
+            entry is None
+            or entry.lease is not ticket._lease
+            or entry.retained.get(id(record.future)) is not record
+            or record.tickets.get(id(ticket)) is not ticket
+            or ticket._started
+            or not asyncio.Future.done(record.future)
+        ):
+            self.coverage_failed(code=CoverageFaultCode.COMPLETION_PROCESSING_FAILED)
+            raise RuntimeError("operation_completion_ticket")
+        ticket._started = True
+        scoped = OperationAttachments(_HANDLE_KEY, entry.lease, scoped=True)
+        try:
+            # Validate runtime callback contracts even when an untyped caller lies.
+            result = cast(Callable[[OperationAttachments], object], process)(scoped)
+            if result is not None:
+                raise RuntimeError("operation_completion_processor_must_return_none")
+        except BaseException:
+            self.coverage_failed(code=CoverageFaultCode.COMPLETION_PROCESSING_FAILED)
+            raise
+        finally:
+            scoped._scope_active = False
+        del record.tickets[id(ticket)]
+        self._release_record(entry, record)
+        self._notify()
+
+    def _release_record(self, entry: _Entry, record: _RetainedRecord) -> None:
+        if (
+            entry.retained.get(id(record.future)) is record
+            and asyncio.Future.done(record.future)
+            and not record.tickets
+        ):
+            if record.callback is not None:
+                asyncio.Future.remove_done_callback(record.future, record.callback)
+                record.callback = None
+            del entry.retained[id(record.future)]
+            self._release_entry(entry)
+            self._notify()
+
+    def _release_entry(self, entry: _Entry) -> None:
+        if (
+            not entry.body_open
+            and not entry.retained
+            and self._entries.get(id(entry.lease)) is entry
+        ):
+            del self._entries[id(entry.lease)]
+
     def _bind(self, entry: _Entry) -> None:
         task = asyncio.current_task()
         if task is None:
             raise RuntimeError("operation_task_required")
         token = object()
         entry.task, entry.token = task, token
 
         def owner_done(owner: asyncio.Future[object]) -> None:
             if entry.token is token and entry.task is owner:
                 self.coverage_failed(code=CoverageFaultCode.OWNER_EXIT_WITH_OPEN_BODY)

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
index e69de29..7b582eb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/operation_tasks.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/operation_tasks.py
@@ -0,0 +1,189 @@
+"""Gated task creation for passive operation ownership."""
+
+from __future__ import annotations
+
+import asyncio
+from collections.abc import Awaitable, Callable, Coroutine
+from contextlib import suppress
+from inspect import CORO_CREATED, getcoroutinestate, isawaitable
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
+        gate.cancel()
+        if getcoroutinestate(wrapper) == CORO_CREATED:
+            wrapper.close()
+        else:
+            # A factory may start an eager owner, then raise without returning
+            # its identity. Wake its gate, but do not close its live coroutine
+            # or claim terminal coverage for an owner we could not retain.
+            _coverage_failed(attachments, CoverageFaultCode.ATTACHMENT_FAILED)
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
+    # The input is now a coroutine. ensure_future would close the gated wrapper
+    # itself on RuntimeError, including one already running in an eager Task.
+    return _gated_owner(coroutine, asyncio.create_task, operation_attachments, before_start)

## apps/core/src/tuntun_core/services/poc/ptt_execution.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/ptt_execution.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/ptt_execution.py
index e69de29..2775d22 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/ptt_execution.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/ptt_execution.py
@@ -0,0 +1,240 @@
+"""Same-task PTT preparation and resource close, outside session finalization."""
+
+from __future__ import annotations
+
+import asyncio
+import math
+from collections.abc import Awaitable, Callable
+from dataclasses import dataclass
+from enum import StrEnum
+from inspect import isawaitable
+from typing import Protocol, cast
+from uuid import UUID
+
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    OperationAttachments,
+    PrivacyOperationTracker,
+    TurnBinding,
+)
+from tuntun_core.services.sessions.turn_coordinator import PttCleanupRegistration
+
+from .deadlines import _capture_asyncio_future
+from .operation_tasks import _create_attached_task
+
+
+class _PhaseState(StrEnum):
+    FACTORY = "factory"
+    READY = "ready"
+    RUNNING = "running"
+    CLOSING = "closing"
+    CLOSED = "closed"
+
+
+class PttCleanupTarget(Protocol):
+    def request_operation_cleanup(self, *, turn_id: UUID, triggered_at: float) -> None: ...
+
+
+@dataclass(frozen=True, slots=True)
+class ExecutionCloseReport:
+    complete: bool
+    error: BaseException | None
+    cancellation: asyncio.CancelledError | None
+    seal_requested: bool
+
+
+class PttExecutionPhase:
+    def __init__(
+        self,
+        *,
+        tracker: PrivacyOperationTracker,
+        binding: TurnBinding,
+        register_cleanup: Callable[[Callable[[float], None]], PttCleanupRegistration],
+    ) -> None:
+        if type(tracker) is not PrivacyOperationTracker or not callable(register_cleanup):
+            raise TypeError("ptt_execution_dependencies")
+        self._loop = asyncio.get_running_loop()
+        self._owner = asyncio.current_task()
+        self._state = _PhaseState.FACTORY
+        self._transport_close: Callable[[], Awaitable[None]] | None = None
+        self._supervisor: PttCleanupTarget | None = None
+        self._requested_at: float | None = None
+        self._report: ExecutionCloseReport | None = None
+        self._lease = tracker.enter(binding)
+        registration: PttCleanupRegistration | None = None
+        try:
+            registration = register_cleanup(self._request_cleanup)
+            if (
+                type(registration) is not PttCleanupRegistration
+                or registration.binding is not binding
+            ):
+                raise RuntimeError("ptt_execution_registration")
+            self._registration = registration
+            self._turn_id = registration.turn_id
+            self._lease.require_active()
+        except BaseException:
+            tracker.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)
+            if type(registration) is PttCleanupRegistration and registration.binding is binding:
+                registration.dispose()
+            self._lease.finish_body()
+            raise
+
+    @property
+    def attachments(self) -> OperationAttachments:
+        return self._lease.attachments
+
+    def _require_owner(self) -> None:
+        if (
+            asyncio.get_running_loop() is not self._loop
+            or asyncio.current_task() is not self._owner
+        ):
+            raise RuntimeError("ptt_execution_owner")
+
+    def install_transport(self, close: Callable[[], Awaitable[None]]) -> None:
+        self._require_owner()
+        if self._state is not _PhaseState.FACTORY or self._transport_close is not None:
+            raise RuntimeError("ptt_execution_state")
+        if not callable(close):
+            raise TypeError("ptt_execution_transport")
+        self._transport_close = close
+
+    def ready(self) -> None:
+        self._require_owner()
+        if self._state is not _PhaseState.FACTORY or self._transport_close is None:
+            raise RuntimeError("ptt_execution_state")
+        self._state = _PhaseState.READY
+
+    def begin_execution(self) -> None:
+        self._require_owner()
+        if self._state is not _PhaseState.READY:
+            raise RuntimeError("ptt_execution_state")
+        self._state = _PhaseState.RUNNING
+
+    def bind_supervisor(self, *, turn_id: UUID, supervisor: PttCleanupTarget) -> None:
+        self._require_owner()
+        if (
+            self._state is not _PhaseState.RUNNING
+            or self._supervisor is not None
+            or type(turn_id) is not UUID
+            or turn_id != self._turn_id
+            or not callable(getattr(supervisor, "request_operation_cleanup", None))
+        ):
+            raise RuntimeError("ptt_execution_supervisor")
+        self._supervisor = supervisor
+        if self._requested_at is not None:
+            self._deliver_request()
+
+    def _request_cleanup(self, triggered_at: float) -> None:
+        if asyncio.get_running_loop() is not self._loop:
+            raise RuntimeError("ptt_execution_affinity")
+        if type(triggered_at) is not float or not math.isfinite(triggered_at):
+            raise ValueError("ptt_execution_timestamp")
+        if self._state is _PhaseState.CLOSED or self._requested_at is not None:
+            return
+        self._requested_at = triggered_at
+        if self._supervisor is not None:
+            self._deliver_request()
+
+    def _deliver_request(self) -> None:
+        assert self._supervisor is not None and self._requested_at is not None
+        try:
+            request = cast(Callable[..., object], self._supervisor.request_operation_cleanup)
+            result = request(turn_id=self._turn_id, triggered_at=self._requested_at)
+            if result is not None:
+                raise RuntimeError("ptt_execution_request_invalid")
+        except BaseException:
+            self.attachments.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)
+            raise
+
+    async def _close_transport(self) -> None:
+        close = self._transport_close
+        if close is None:
+            return
+        candidate = cast(Callable[[], object], close)()
+        if not isawaitable(candidate):
+            raise TypeError("ptt_execution_close_invalid")
+        if isinstance(candidate, asyncio.Future):
+            try:
+                self.attachments.retain(candidate)
+            except BaseException:
+                self.attachments.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
+            outcome = await _capture_asyncio_future(candidate)
+            if outcome.error is not None:
+                raise outcome.error
+            result = outcome.value
+        else:
+            result = await candidate
+        if result is not None:
+            raise RuntimeError("ptt_execution_close_invalid")
+
+    async def _close_transport_outcome(self) -> BaseException | None:
+        # Scalar exceptions must be captured before reaching asyncio.Task's
+        # special SystemExit/KeyboardInterrupt handling and stopping the loop.
+        try:
+            await self._close_transport()
+        except BaseException as error:
+            return error
+        return None
+
+    async def close_execution(self) -> ExecutionCloseReport:
+        self._require_owner()
+        if self._report is not None:
+            return self._report
+        if self._state is _PhaseState.CLOSING:
+            raise RuntimeError("ptt_execution_state")
+        self._state = _PhaseState.CLOSING
+        complete = False
+        error: BaseException | None = None
+        cancellation: asyncio.CancelledError | None = None
+        try:
+            operation = self._close_transport_outcome()
+            try:
+                close_task = _create_attached_task(
+                    operation,
+                    operation_attachments=self.attachments,
+                    name="ptt-execution-transport-close",
+                )
+            except BaseException as creation_error:
+                operation.close()
+                error = creation_error
+                if isinstance(creation_error, asyncio.CancelledError):
+                    cancellation = creation_error
+                try:
+                    await self._close_transport()
+                    complete = True
+                except BaseException as fallback_error:
+                    if isinstance(fallback_error, asyncio.CancelledError) and cancellation is None:
+                        cancellation = fallback_error
+            else:
+                while not asyncio.Future.done(close_task):
+                    try:
+                        await asyncio.shield(close_task)
+                    except asyncio.CancelledError as caught:
+                        if (
+                            self._owner is not None
+                            and self._owner.cancelling()
+                            and cancellation is None
+                        ):
+                            cancellation = caught
+                    except BaseException:
+                        pass
+                try:
+                    error = asyncio.Future.result(close_task)
+                    complete = error is None
+                except BaseException as close_error:
+                    error = close_error
+        finally:
+            if not complete:
+                self.attachments.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+            sealed = self._registration.dispose()
+            self._lease.finish_body()
+            self._supervisor = None
+            self._transport_close = None
+            self._state = _PhaseState.CLOSED
+            self._report = ExecutionCloseReport(complete, error, cancellation, sealed)
+        return self._report
+
+    def require_closed(self) -> ExecutionCloseReport:
+        if asyncio.get_running_loop() is not self._loop or self._report is None:
+            raise RuntimeError("ptt_execution_not_closed")
+        return self._report

## apps/core/src/tuntun_core/services/sessions/manager.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/sessions/manager.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/manager.py
index fa5117d..f658cf2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/sessions/manager.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/manager.py
@@ -2,26 +2,28 @@ from __future__ import annotations
 
 import asyncio
 from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
 from contextlib import asynccontextmanager
 from dataclasses import dataclass
 from typing import Any, Literal, TypeVar
 from uuid import UUID
 
 from tuntun_core.domain.conversation import Transition
 from tuntun_core.services.personalized_turn_context import ActiveSessionContext
+from tuntun_core.services.privacy.operation_lifetime import TurnBinding
 from tuntun_core.services.providers.privacy_admission import (
     RoutePrivacyPermit,
     capture_privacy_permit,
 )
 from tuntun_core.services.sessions.turn_coordinator import (
     CoordinatorState,
+    PttCleanupRegistration,
     TurnCoordinator,
 )
 
 _OperationResultT = TypeVar("_OperationResultT")
 _OperationKind = Literal["finish", "cancel"]
 _MAX_RETAINED_OPERATIONS = 4
 
 
 @dataclass(frozen=True, slots=True)
 class SessionAdmission:
@@ -201,20 +203,25 @@ class SessionManager:
                 self._turn_context_sessions[turn_id] = context_id
                 self._known_context_sessions.add(context_id)
                 self._context_session_households[context_id] = household_id
                 if one_turn_context:
                     self._one_turn_context_turns.add(turn_id)
                 return admission
         except _RejectedStart as rejected:
             await self._cleanup_rejected_start(rejected.turn_id)
             raise self._privacy_rejection() from None
 
+    def register_ptt_cleanup(
+        self, binding: TurnBinding, request: Callable[[float], None]
+    ) -> PttCleanupRegistration:
+        return self._coordinator.register_ptt_cleanup(binding, request)
+
     async def finish(self, turn_id: UUID) -> bool:
         _require_uuid(turn_id, name="turn_id")
         self._coordinator.require_operation_join_allowed(turn_id)
         cancellation = self._operations.get((turn_id, "cancel"))
         if cancellation is not None:
             await asyncio.shield(cancellation)
             return False
         operation = self._operations.get((turn_id, "finish"))
         if operation is None:
             fallback = False

## apps/core/src/tuntun_core/services/sessions/turn_coordinator.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
index 3177c76..8f26eeb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
@@ -10,29 +10,31 @@ from datetime import datetime
 from enum import StrEnum
 from typing import Any, Protocol, TypeVar
 from uuid import UUID
 
 from tuntun_contracts.budget import BudgetReconciliationRequest, TransportProof
 from tuntun_contracts.ports import BudgetPort, ClockPort, ReachyPort
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch
 from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
 from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
     PrivacyOperationTracker,
     TurnBinding,
     TurnDrain,
 )
 from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
 
 _TaskResultT = TypeVar("_TaskResultT")
 _MAX_TRACKED_ATTEMPTS = 8
 _CONSENT_RESPONSE_REQUIRED = "active_consent_challenge_response_required"
+_PTT_CLEANUP_KEY = object()
 _CANCELLATION_REASONS = frozenset(
     {
         "cancel",
         "disconnect",
         "physical_stop",
         "privacy",
         "privacy_shield",
         "shutdown",
         "stop",
         "timeout",
@@ -58,20 +60,74 @@ class SafetyBlockedRecord:
     reason: str
     attempts: int
     failure_codes: tuple[str, ...]
     observed_at: datetime | None
 
 
 class SafetyBlockedError(RuntimeError):
     """The active turn cannot be released without a verified safety recovery."""
 
 
+class PttCleanupRegistration:
+    """Identity-bound synchronous request; disposal never ends an operation body."""
+
+    def __init__(
+        self,
+        key: object,
+        coordinator: TurnCoordinator,
+        binding: TurnBinding,
+        turn_id: UUID,
+        request: Callable[[float], None],
+    ) -> None:
+        if key is not _PTT_CLEANUP_KEY:
+            raise TypeError("ptt_cleanup_private_registration")
+        self._coordinator = coordinator
+        self._binding = binding
+        self._turn_id = turn_id
+        self._request: Callable[[float], None] | None = request
+        self._loop = asyncio.get_running_loop()
+        self._sealed = False
+        self._delivered = False
+        self._disposed = False
+
+    @property
+    def binding(self) -> TurnBinding:
+        return self._binding
+
+    @property
+    def turn_id(self) -> UUID:
+        return self._turn_id
+
+    def _affinity(self) -> None:
+        if asyncio.get_running_loop() is not self._loop:
+            raise RuntimeError("ptt_cleanup_affinity")
+
+    def dispose(self) -> bool:
+        self._affinity()
+        if self._coordinator._ptt_cleanup is self:
+            self._coordinator._ptt_cleanup = None
+        self._disposed = True
+        self._request = None
+        return self._sealed
+
+    def _deliver(self, *, triggered_at: float) -> None:
+        self._affinity()
+        if self._disposed or self._delivered:
+            return
+        if not self._sealed or self._coordinator._ptt_cleanup is not self:
+            raise RuntimeError("ptt_cleanup_binding")
+        self._delivered = True
+        request, self._request = self._request, None
+        if request is None or request(triggered_at) is not None:
+            raise RuntimeError("ptt_cleanup_request_invalid")
+
+
 @dataclass(frozen=True, slots=True)
 class OfflineCompleted:
     turn_id: UUID
     local_outcome: object
 
 
 @dataclass(frozen=True, slots=True)
 class CloudCandidate:
     turn_id: UUID
     wav_bytes: bytes
@@ -230,20 +286,22 @@ class TurnCoordinator:
             or operations.authority is not privacy_authority
         ):
             raise TypeError("operation_privacy_authority_mismatch")
         self._budget = budget
         self._reachy = reachy
         self._clock = clock
         self._privacy_authority = privacy_authority
         self._operations = operations
         self._operation_binding: TurnBinding | None = None
         self._operation_drain: TurnDrain | None = None
+        self._ptt_cleanup: PttCleanupRegistration | None = None
+        self._sealed_ptt_cleanup: PttCleanupRegistration | None = None
         self._health = health or CancellationHealthRecorder()
         self._owner_recovery = owner_recovery
         self._safety_retry_limit = safety_retry_limit
         self._safety_attempt_timeout = float(safety_attempt_timeout)
         self._tracked_join_timeout = float(tracked_join_timeout)
         self._reconciliation_timeout = float(reconciliation_timeout)
 
         self._active: UUID | None = None
         self._state = CoordinatorState.IDLE
         self._tasks: dict[UUID, set[asyncio.Task[Any]]] = defaultdict(set)
@@ -460,27 +518,54 @@ class TurnCoordinator:
         )
         async with self._lock:
             if self._process_restart_required:
                 raise SafetyBlockedError("turn_safety_blocked:process_restart_required")
             if turn_id != self._active or self._state is not CoordinatorState.SAFETY_BLOCKED:
                 raise RuntimeError("turn is not safety blocked")
             self._state = CoordinatorState.CANCELLING
             barrier = self._create_barrier(turn_id, "verified_owner_recovery")
         await asyncio.shield(barrier)
 
+    def register_ptt_cleanup(
+        self, binding: TurnBinding, request: Callable[[float], None]
+    ) -> PttCleanupRegistration:
+        if (
+            self._operations is None
+            or type(binding) is not TurnBinding
+            or binding is not self._operation_binding
+            or self._active is None
+            or self._state is not CoordinatorState.ACTIVE
+            or self._operation_drain is not None
+        ):
+            raise RuntimeError("ptt_cleanup_binding")
+        if not callable(request):
+            raise TypeError("ptt_cleanup_request_required")
+        # Validate the opaque binding and owner loop without joining any requester.
+        self._operations.require_not_joining(binding, None)
+        if self._ptt_cleanup is not None:
+            raise RuntimeError("ptt_cleanup_registered")
+        registration = PttCleanupRegistration(
+            _PTT_CLEANUP_KEY, self, binding, self._active, request
+        )
+        self._ptt_cleanup = registration
+        return registration
+
     def _seal_operations(self) -> None:
         if self._operations is None:
             return
         binding = self._operation_binding
         if binding is None:
             raise RuntimeError("operation_turn_binding_missing")
         self._operation_drain = self._operations.seal_turn(binding)
+        self._sealed_ptt_cleanup = self._ptt_cleanup
+        if self._sealed_ptt_cleanup is not None:
+            self._sealed_ptt_cleanup._sealed = True
 
     def _require_registration_open(self, turn_id: UUID) -> None:
         if turn_id != self._active or self._state is CoordinatorState.IDLE:
             raise RuntimeError("stale turn")
         if self._state is not CoordinatorState.ACTIVE or turn_id in self._cancelling:
             raise RuntimeError("turn cancellation in progress")
 
     def _create_barrier(self, turn_id: UUID, reason: str) -> asyncio.Task[None]:
         try:
             barrier = self._spawn_owned(
@@ -585,20 +670,29 @@ class TurnCoordinator:
                 return_when=asyncio.FIRST_COMPLETED,
             )
             if first_reachy_attempt_started not in started_or_safety_done:
                 first_reachy_attempt_started.cancel()
                 self._process_restart_required = True
                 failure_codes = ("reachy_safety_factory_unavailable",)
                 with suppress(BaseException):
                     await asyncio.shield(safety)
                 raise SafetyBlockedError("turn_safety_blocked:process_restart_required")
 
+            registration = self._sealed_ptt_cleanup
+            if registration is not None:
+                try:
+                    registration._deliver(triggered_at=asyncio.get_running_loop().time())
+                except BaseException:
+                    assert self._operations is not None
+                    self._operations.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)
+                    failure_codes = (*failure_codes, "ptt_cleanup:request_failed")
+
             for task in tasks:
                 task.cancel()
             task_join = self._retain_background(
                 self._spawn_owned(
                     lambda: self._join_tracked(turn_id, tasks),
                     name=f"tracked_task_join:{turn_id}",
                 )
             )
 
             try:
@@ -839,20 +933,23 @@ class TurnCoordinator:
         return await self._reachy.stop_all(turn_id)
 
     def _release_turn(self, turn_id: UUID) -> None:
         if self._operations is not None:
             binding = self._operation_binding
             if binding is None:
                 raise RuntimeError("operation_turn_binding_missing")
             self._operations.retire_turn(binding)
             self._operation_binding = None
             self._operation_drain = None
+        if self._ptt_cleanup is not None:
+            self._ptt_cleanup.dispose()
+        self._sealed_ptt_cleanup = None
         self._active = None
         self._state = CoordinatorState.IDLE
         self._safety_blocked_record = None
         self._process_restart_required = False
         self._tasks.pop(turn_id, None)
         self._attempts.pop(turn_id, None)
         self._reconciliation_proofs.pop(turn_id, None)
         self._reconciliation_tasks.pop(turn_id, None)
 
     def _latch_barrier_failure(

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

## apps/core/src/tuntun_core/adapters/reachy/production_ptt.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
index fb034b6..c3366a4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
@@ -1,17 +1,17 @@
 """Production Reachy SSH composition for the supervised fake-provider PTT diagnostic."""
 
 from __future__ import annotations
 
 import asyncio
 from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
-from contextlib import AbstractAsyncContextManager, asynccontextmanager
+from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
 from dataclasses import dataclass
 from typing import Any, Protocol, runtime_checkable
 from uuid import UUID, uuid4, uuid5
 from weakref import WeakSet, ref
 
 from tuntun_contracts.poc.framing import (
     PttErrorReason,
     PttInputMode,
     PttSafetyReceipt,
     PttSessionOutcome,
@@ -25,20 +25,21 @@ from tuntun_core.adapters.reachy.commissioning import (
     ReachyA05StateStatus,
     state_expectation,
 )
 from tuntun_core.adapters.reachy.ssh_forced import ProcessFactory, SshBridgeError
 from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge, SshPttBridgeError
 from tuntun_core.services.poc.ports import (
     MonotonicClock,
     ProviderCancellationPort,
     VoiceTurnPort,
 )
+from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
 from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
 
 _RUN_OPERATION_NAMESPACE = UUID("b949d21b-e00e-5197-bb3f-2d0ca30a5b7c")
 
 
 class ReachyTalkError(PermissionError):
     def __init__(self) -> None:
         super().__init__("reachy-talk-rejected")
 
     def __repr__(self) -> str:
@@ -57,26 +58,28 @@ class ReachyTalkReadiness:
             raise ValueError("invalid Reachy talk readiness")
 
 
 @dataclass(frozen=True, repr=False, slots=True)
 class ReachyLiveVoiceTurn:
     """One turn-scoped live pipeline and the transport cleanup that owns it."""
 
     pipeline: VoiceTurnPort
     provider_cancellation: ProviderCancellationPort
     finalizer: Callable[[PttSessionOutcome | None], Awaitable[None]]
+    execution: PttExecutionPhase | None = None
 
     def __post_init__(self) -> None:
         if (
             not isinstance(self.pipeline, VoiceTurnPort)
             or not isinstance(self.provider_cancellation, ProviderCancellationPort)
             or not callable(self.finalizer)
+            or (self.execution is not None and type(self.execution) is not PttExecutionPhase)
         ):
             raise ValueError("invalid Reachy live voice turn")
 
     async def finalize(self, outcome: PttSessionOutcome | None) -> None:
         if outcome is not None and type(outcome) is not PttSessionOutcome:
             raise ValueError("invalid Reachy live voice outcome")
         await self.finalizer(outcome)
 
 
 class ReachyLivePttSafetyError(PermissionError):
@@ -401,79 +404,113 @@ class ReachyA05TalkRuntime:
                 safety_binding = live_factory.bind_live_ptt_bridge(
                     turn_id=turn_id,
                     bridge=bridge,
                 )
                 await safety_binding.__aenter__()
                 safety_binding_entered = True
                 candidate = await live_factory.open(turn_id=turn_id, clock=clock)
                 if type(candidate) is not ReachyLiveVoiceTurn:
                     raise ReachyTalkError
                 live_voice = candidate
+                if live_voice.execution is not None:
+                    live_voice.execution.begin_execution()
                 if live_voice.pipeline.clock is not clock:
                     raise ReachyTalkError
                 pipeline = live_voice.pipeline
                 provider_cancellation = live_voice.provider_cancellation
             input_port = (
                 TerminalPttInput()
                 if deployment.ptt_input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
                 else None
             )
             supervisor = CorePttSessionSupervisor(
                 input_mode=deployment.ptt_input_mode,
                 input_port=input_port,
                 bridge=bridge,
                 pipeline=pipeline,
                 provider_cancellation=provider_cancellation,
                 clock=clock,
+                execution=live_voice.execution if live_voice is not None else None,
             )
             outcome = await supervisor.run(turn_id)
         except asyncio.CancelledError as error:
             failure = error
         except ReachyTalkError as error:
             failure = error
         except (
             OSError,
             PermissionError,
             ReachyA05RepositoryError,
             RuntimeError,
             SshBridgeError,
             SshPttBridgeError,
             TypeError,
             ValueError,
         ):
             failure = ReachyTalkError()
         except BaseException as error:
             failure = error
         finally:
+            outcome, failure = await _close_live_voice_execution(live_voice, outcome, failure)
             cleanup_error, cleanup_cancellation = await _run_turn_cleanup_uninterrupted(
                 live_voice=live_voice,
                 outcome=outcome if failure is None else None,
                 bridge=bridge,
                 safety_binding=safety_binding,
                 safety_binding_entered=safety_binding_entered,
             )
             if failure is not None:
                 _attach_turn_cleanup_failure(failure, cleanup_error)
                 if cleanup_cancellation is not None:
-                    failure.add_note("additional Reachy turn cleanup cancellation")
+                    _add_cleanup_note(failure, "additional Reachy turn cleanup cancellation")
             elif cleanup_cancellation is not None:
                 _attach_turn_cleanup_failure(cleanup_cancellation, cleanup_error)
                 failure = cleanup_cancellation
             elif cleanup_error is not None:
                 failure = cleanup_error
         if failure is not None:
             raise failure from None
         if type(outcome) is not PttSessionOutcome:
             raise ReachyTalkError
         return outcome
 
 
+def _add_cleanup_note(error: BaseException, note: str) -> None:
+    """Diagnostics must never replace a failure or interrupt remaining cleanup."""
+    with suppress(BaseException):
+        BaseException.add_note(error, note)
+
+
+async def _close_live_voice_execution(
+    live_voice: ReachyLiveVoiceTurn | None,
+    outcome: PttSessionOutcome | None,
+    failure: BaseException | None,
+) -> tuple[PttSessionOutcome | None, BaseException | None]:
+    if live_voice is None or live_voice.execution is None:
+        return outcome, failure
+    close_failure: BaseException | None
+    try:
+        report = await live_voice.execution.close_execution()
+    except BaseException as error:
+        close_failure = error
+    else:
+        if report.seal_requested and outcome is PttSessionOutcome.COMPLETED:
+            outcome = PttSessionOutcome.CANCELLED
+        close_failure = report.cancellation if report.cancellation is not None else report.error
+    if close_failure is not None:
+        if failure is None:
+            failure = close_failure
+        else:
+            _add_cleanup_note(failure, "additional PTT execution close failure")
+    return outcome, failure
+
+
 async def _run_turn_cleanup_uninterrupted(
     *,
     live_voice: ReachyLiveVoiceTurn | None,
     outcome: PttSessionOutcome | None,
     bridge: SshPttBridge | None,
     safety_binding: AbstractAsyncContextManager[None] | None,
     safety_binding_entered: bool,
 ) -> tuple[BaseException | None, asyncio.CancelledError | None]:
     coroutine = _cleanup_turn(
         live_voice=live_voice,
@@ -482,21 +519,21 @@ async def _run_turn_cleanup_uninterrupted(
         safety_binding=safety_binding,
         safety_binding_entered=safety_binding_entered,
     )
     creation_error: BaseException | None = None
     try:
         cleanup = asyncio.create_task(coroutine, name="reachy-ptt-turn-cleanup")
     except BaseException as error:
         coroutine.close()
         if isinstance(error, Exception):
             creation_error = ReachyTalkError()
-            creation_error.add_note("Reachy turn cleanup task creation failure")
+            _add_cleanup_note(creation_error, "Reachy turn cleanup task creation failure")
         else:
             creation_error = error
         fallback = _cleanup_turn(
             live_voice=live_voice,
             outcome=outcome,
             bridge=bridge,
             safety_binding=safety_binding,
             safety_binding_entered=safety_binding_entered,
         )
         try:
@@ -506,21 +543,21 @@ async def _run_turn_cleanup_uninterrupted(
                 name="reachy-ptt-turn-cleanup",
             )
         except BaseException as fallback_error:
             fallback.close()
             if isinstance(creation_error, Exception) and not isinstance(
                 fallback_error,
                 Exception,
             ):
                 return fallback_error, None
             if isinstance(creation_error, Exception):
-                creation_error.add_note("additional Reachy cleanup owner failure")
+                _add_cleanup_note(creation_error, "additional Reachy cleanup owner failure")
             return creation_error, None
 
     cancellation: asyncio.CancelledError | None = None
     while not cleanup.done():
         try:
             await asyncio.shield(cleanup)
         except asyncio.CancelledError as error:
             if cancellation is None:
                 cancellation = error
         except BaseException:
@@ -544,77 +581,77 @@ async def _cleanup_turn(
     safety_binding_entered: bool,
 ) -> BaseException | None:
     primary: BaseException | None = None
     if live_voice is not None:
         try:
             await live_voice.finalize(outcome)
         except asyncio.CancelledError as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional live provider cleanup cancellation")
+                _add_cleanup_note(primary, "additional live provider cleanup cancellation")
         except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
             if primary is None:
                 primary = ReachyTalkError()
             else:
-                primary.add_note("additional live provider cleanup failure")
+                _add_cleanup_note(primary, "additional live provider cleanup failure")
         except BaseException as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional live provider cleanup failure")
+                _add_cleanup_note(primary, "additional live provider cleanup failure")
     if bridge is not None:
         try:
             await bridge.close()
         except asyncio.CancelledError as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional Reachy SSH cleanup cancellation")
+                _add_cleanup_note(primary, "additional Reachy SSH cleanup cancellation")
         except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
             if primary is None:
                 primary = ReachyTalkError()
             else:
-                primary.add_note("additional Reachy SSH cleanup failure")
+                _add_cleanup_note(primary, "additional Reachy SSH cleanup failure")
         except BaseException as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional Reachy SSH cleanup failure")
+                _add_cleanup_note(primary, "additional Reachy SSH cleanup failure")
     if safety_binding_entered and safety_binding is not None:
         try:
             await safety_binding.__aexit__(None, None, None)
         except asyncio.CancelledError as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional live PTT safety release cancellation")
+                _add_cleanup_note(primary, "additional live PTT safety release cancellation")
         except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
             if primary is None:
                 primary = ReachyTalkError()
             else:
-                primary.add_note("additional live PTT safety release failure")
+                _add_cleanup_note(primary, "additional live PTT safety release failure")
         except BaseException as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional live PTT safety release failure")
+                _add_cleanup_note(primary, "additional live PTT safety release failure")
     return primary
 
 
 def _attach_turn_cleanup_failure(
     primary: BaseException,
     cleanup_error: BaseException | None,
 ) -> None:
     if cleanup_error is None:
         return
-    primary.add_note("additional Reachy turn cleanup failure")
+    _add_cleanup_note(primary, "additional Reachy turn cleanup failure")
 
 
 def _run_operation_id(
     commissioning_id: UUID,
     state_generation: int,
     turn_id: UUID,
 ) -> UUID:
     return uuid5(
         _RUN_OPERATION_NAMESPACE,
         (f"tuntun.reachy-a05.run-ptt.v1:{commissioning_id}:{state_generation}:{turn_id}"),

## apps/core/src/tuntun_core/services/poc/live_voice_turn.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/live_voice_turn.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/live_voice_turn.py
index ebfe9e7..cbd62d7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/live_voice_turn.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/live_voice_turn.py
@@ -22,20 +22,21 @@ from tuntun_contracts.provider import (
     RouteAuthorization,
     RouteConsumption,
     SanitizedProviderRequest,
 )
 from tuntun_contracts.speech import (
     AudioFormat,
     AuthorizedTranscriptionRequest,
     SpeechChunk,
     TranscriptResult,
 )
+from tuntun_core.services.privacy.operation_lifetime import OperationAttachments
 from tuntun_core.services.providers.attempts import RetryPolicy
 from tuntun_core.services.providers.output_pipeline import (
     OutputContext,
     OutputPipeline,
     ValidatedAssistantOutput,
 )
 
 from .deadlines import (
     DeadlineCleanupIncomplete,
     DeadlineGuard,
@@ -151,20 +152,21 @@ class LiveCloudVoiceTurnPipeline:
         *,
         stt: SpeechToTextPort,
         llm: LanguageModelPort,
         attempt_factory: LiveVoiceAttemptFactory,
         attempt_runner: LiveAttemptExecutor,
         output_pipeline: OutputPipeline,
         output_context: OutputContext,
         converter: AudioConverterPort,
         tts_source_format: AudioFormat,
         clock: MonotonicClock,
+        operation_attachments: OperationAttachments | None = None,
     ) -> None:
         if (
             not isinstance(stt, SpeechToTextPort)
             or not isinstance(llm, LanguageModelPort)
             or not isinstance(attempt_factory, LiveVoiceAttemptFactory)
             or not isinstance(attempt_runner, LiveAttemptExecutor)
             or type(output_pipeline) is not OutputPipeline
             or type(output_context) is not OutputContext
             or not isinstance(converter, AudioConverterPort)
             or not _is_canonical_audio_format(tts_source_format)
@@ -172,21 +174,21 @@ class LiveCloudVoiceTurnPipeline:
         ):
             raise ValueError("invalid-live-cloud-voice-turn-pipeline")
         self._stt = stt
         self._llm = llm
         self._attempt_factory = attempt_factory
         self._attempt_runner = attempt_runner
         self._output_pipeline = output_pipeline
         self._output_context = output_context
         self._converter = converter
         self._tts_source_format = tts_source_format
-        self._deadlines = DeadlineGuard(clock)
+        self._deadlines = DeadlineGuard(clock, operation_attachments=operation_attachments)
 
     @property
     def clock(self) -> MonotonicClock:
         return self._deadlines.clock
 
     async def observe_quarantine(self, *, deadline: float) -> bool:
         try:
             return await self._deadlines.observe_quarantine(deadline=deadline)
         except BaseException as error:
             self = cast(LiveCloudVoiceTurnPipeline, None)

## apps/core/src/tuntun_core/bootstrap/live_voice.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/bootstrap/live_voice.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/live_voice.py
index a8d91fc..324b458 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/bootstrap/live_voice.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/live_voice.py
@@ -1,23 +1,25 @@
 """Fail-closed production composition helpers for supervised live voice."""
 
 from __future__ import annotations
 
 import asyncio
-from collections.abc import Awaitable
+from collections.abc import Awaitable, Callable
 from dataclasses import dataclass
 from datetime import datetime
 from typing import Any, cast
 from uuid import UUID
 
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.services.privacy.operation_lifetime import TurnBinding
 from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
+from tuntun_core.services.sessions.turn_coordinator import PttCleanupRegistration
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
 
 _OPEN_FAILURE_REASON = "workflow_cancelled"
 _TURN_FAILURE_REASON = "workflow_cancelled"
 _MAX_CONTEXT_TURNS = 50
 
 
 @dataclass(frozen=True, slots=True)
 class GuestVoiceContextAdmission:
@@ -159,20 +161,37 @@ class SqlGuestVoiceSessions:
                 await self._cleanup_failed_open(turn_id, owns_durable=self._durable_active)
                 raise error
             except Exception:
                 await self._cleanup_failed_open(turn_id, owns_durable=self._durable_active)
                 raise PermissionError("live_voice_session_persistence_required") from None
             self._opened_once = True
             self._pending_insert_timestamp = None
             self._durable_active = True
             return admission
 
+    def register_ptt_cleanup(
+        self, binding: TurnBinding, request: Callable[[float], None]
+    ) -> PttCleanupRegistration:
+        active = self._manager.active
+        if (
+            self._terminal
+            or not self._opened_once
+            or not self._durable_active
+            or self._lock.locked()
+            or active is None
+            or active.turn_id != self._active_turn_id
+            or active.household_id != self._household_id
+            or active.context_session_id != self._context_session_id
+        ):
+            raise PermissionError("live_voice_ptt_cleanup_scope")
+        return self._manager.register_ptt_cleanup(binding, request)
+
     async def finish(self, turn_id: UUID) -> bool:
         _require_uuid(turn_id, "live_voice_turn_invalid")
         async with self._lock:
             if self._terminal or not self._durable_active:
                 return False
             if not self._owns_active_turn(turn_id):
                 return False
             try:
                 result = await _observe_to_completion(self._manager.finish(turn_id))
             except BaseException as error:

## apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
index 8724a85..c7fe1c5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
@@ -1,17 +1,19 @@
 """PTT bridge that upgrades a pinned SSH dispatcher stdio stream into Task 1 frames."""
 
 from __future__ import annotations
 
 import asyncio
 import contextlib
+import inspect
 from collections.abc import Mapping
+from dataclasses import dataclass
 from uuid import UUID
 
 from tuntun_contracts.poc.framing import (
     MAX_FEED_BYTES,
     AckPayload,
     ControlFrame,
     ControlKind,
     FrameDecoder,
     FrameErrorCode,
     FrameProtocolError,
@@ -47,20 +49,36 @@ PTT_CLEANUP_SECONDS = 3.5
 class SshPttBridgeError(PermissionError):
     """Content-free PTT bridge failure."""
 
     def __init__(self) -> None:
         super().__init__("ssh-ptt-bridge-rejected")
 
     def __repr__(self) -> str:
         return "SshPttBridgeError()"
 
 
+@dataclass(frozen=True, slots=True)
+class _CleanupResult:
+    error: BaseException | None = None
+
+
+@dataclass(slots=True)
+class _BridgeCleanup:
+    reason: PttErrorReason
+    settlement: asyncio.Future[_CleanupResult]
+    owner: asyncio.Task[_CleanupResult] | None = None
+    started: bool = False
+    setup_error: BaseException | None = None
+    fallback_started: bool = False
+    fallback_driver: asyncio.Task[object] | None = None
+
+
 class SshPttBridge:
     def __init__(
         self,
         *,
         process: SshForcedCommandProcess,
         turn_id: UUID,
         input_mode: PttInputMode,
         expected_generation: int,
     ) -> None:
         self._process = process
@@ -70,21 +88,21 @@ class SshPttBridge:
         self._guard = PttDuplexGuard(turn_id=turn_id, input_mode=input_mode)
         self._receive_decoder = FrameDecoder()
         self._receive_decoder_finished = False
         self._closed = False
         self._cleanup_started = False
         self._final_outcome: PttSessionOutcome | None = None
         self._final_safety_receipt: PttSafetyReceipt | None = None
         self._next_core_sequence = 0
         self._next_edge_sequence = 0
         self._now = 0.0
-        self._close_lock = asyncio.Lock()
+        self._cleanup: _BridgeCleanup | None = None
 
     @classmethod
     async def connect(
         cls,
         repository: ReachyA05CommissioningRepository,
         *,
         turn_id: UUID,
         input_mode: PttInputMode,
         operation_id: UUID,
         expectation: ReachyA05StateExpectation,
@@ -119,20 +137,24 @@ class SshPttBridge:
         except BaseException as error:
             await bridge._fail_closed(
                 PttErrorReason.PROTOCOL_REJECTED,
                 primary_error=error,
             )
             raise
         return bridge
 
     @property
     def final_outcome(self) -> PttSessionOutcome | None:
+        if self._cleanup is not None and self._cleanup.setup_error is not None:
+            # Setup failure is publicly sticky while the inline fallback still
+            # needs the original protocol state for its one best-effort attempt.
+            return PttSessionOutcome.CLEANUP_INCOMPLETE
         return self._final_outcome
 
     @property
     def final_safety_receipt(self) -> PttSafetyReceipt | None:
         return self._final_safety_receipt
 
     @property
     def stderr_summary(self) -> SshStderrSummary:
         return self._process.stderr_summary
 
@@ -217,63 +239,135 @@ class SshPttBridge:
             raise
         except (SshPttBridgeError, FrameProtocolError, SshBridgeError):
             bridge_error = SshPttBridgeError()
             await self._fail_closed(
                 PttErrorReason.PROTOCOL_REJECTED,
                 primary_error=bridge_error,
             )
             raise bridge_error from None
 
     async def close(self, *, reason: PttErrorReason = PttErrorReason.TURN_CANCELLED) -> None:
-        async with self._close_lock:
-            if self._closed:
-                return
-            self._closed = True
-            await self._cleanup_and_close(reason, primary_error=None)
+        await self._fail_closed(reason)
 
     async def _fail_closed(
         self,
         reason: PttErrorReason,
         *,
         primary_error: BaseException | None = None,
     ) -> None:
-        if self._closed:
+        cleanup = self._get_cleanup(reason)
+        current = asyncio.current_task()
+        if current is not None and (current is cleanup.owner or current is cleanup.fallback_driver):
+            self._force_cleanup_incomplete()
+            raise SshPttBridgeError()
+        cancellation: asyncio.CancelledError | None = None
+        if cleanup.owner is not None:
+            cancellation = await _join_terminal(cleanup.owner)
+            if not asyncio.Future.done(cleanup.settlement):
+                try:
+                    result = asyncio.Future.result(cleanup.owner)
+                except BaseException as error:
+                    result = _CleanupResult(error)
+                if cleanup.started:
+                    cleanup.settlement.set_result(result)
+                else:
+                    cleanup.setup_error = SshPttBridgeError()
+
+        if cleanup.setup_error is not None and not cleanup.fallback_started:
+            cleanup.fallback_started = True
+            cleanup.fallback_driver = current
+            # Rejected/unstarted owners get one inline attempt. It is not
+            # cancellation-isolated and can never establish healthy closure.
+            try:
+                await self._cleanup_and_close(cleanup.reason)
+            except asyncio.CancelledError as error:
+                if cancellation is None:
+                    cancellation = error
+            except BaseException:
+                pass
+            finally:
+                cleanup.fallback_driver = None
+                self._force_cleanup_incomplete()
+                cleanup.settlement.set_result(_CleanupResult(cleanup.setup_error))
+
+        later_cancellation = await _join_terminal(cleanup.settlement)
+        if cancellation is None:
+            cancellation = later_cancellation
+        result = asyncio.Future.result(cleanup.settlement)
+        if primary_error is not None:
+            if result.error is not None:
+                _safe_note(primary_error, "additional PTT cleanup failure")
             return
+        if cancellation is not None:
+            raise cancellation
+        if result.error is not None:
+            if isinstance(result.error, asyncio.CancelledError):
+                raise result.error
+            raise SshPttBridgeError() from None
+
+    def _get_cleanup(self, reason: PttErrorReason) -> _BridgeCleanup:
+        if self._cleanup is not None:
+            return self._cleanup
         self._closed = True
-        await self._cleanup_and_close(reason, primary_error=primary_error)
+        loop = asyncio.get_running_loop()
+        cleanup = _BridgeCleanup(reason=reason, settlement=loop.create_future())
+        self._cleanup = cleanup
+        gate: asyncio.Future[None] = loop.create_future()
+        coroutine = self._capture_cleanup(cleanup, gate)
+        try:
+            cleanup.owner = asyncio.create_task(coroutine, name="ssh-ptt-cleanup")
+        except BaseException as error:
+            # The start gate prevents eager factories from beginning cleanup
+            # before its identity is published. No nested coroutine exists yet.
+            cleanup.setup_error = error
+            gate.cancel()
+            if inspect.getcoroutinestate(coroutine) == inspect.CORO_CREATED:
+                coroutine.close()
+        else:
+            if not gate.done():
+                gate.set_result(None)
+        return cleanup
+
+    async def _capture_cleanup(
+        self, cleanup: _BridgeCleanup, gate: asyncio.Future[None]
+    ) -> _CleanupResult:
+        try:
+            await gate
+            cleanup.started = True
+            await self._cleanup_and_close(cleanup.reason)
+        except BaseException as error:
+            if cleanup.started:
+                self._force_cleanup_incomplete()
+            elif cleanup.setup_error is None:
+                cleanup.setup_error = SshPttBridgeError()
+            return _CleanupResult(error)
+        return _CleanupResult()
 
     async def _cleanup_and_close(
         self,
         reason: PttErrorReason,
-        *,
-        primary_error: BaseException | None,
     ) -> None:
-        local_error = primary_error
+        local_error: BaseException | None = None
         try:
             await self._cleanup_protocol(reason)
         except BaseException as error:
             self._force_cleanup_incomplete()
-            if local_error is None:
-                local_error = error
-            else:
-                local_error.add_note("additional PTT cleanup failure")
+            local_error = error
         try:
             await self._process.close()
         except BaseException as close_error:
             self._force_cleanup_incomplete()
             if local_error is not None:
-                local_error.add_note("additional SSH process close failure")
-            elif isinstance(close_error, asyncio.CancelledError):
-                raise
+                _safe_note(local_error, "additional SSH process close failure")
             else:
-                raise SshPttBridgeError() from None
-        if local_error is not None and primary_error is None:
+                local_error = close_error
+        if local_error is not None:
             raise local_error
 
     def _force_cleanup_incomplete(self) -> None:
         self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
 
     def _publish_committed_outcome(self, outcome: PttSessionOutcome) -> None:
         if self._final_outcome is not PttSessionOutcome.CLEANUP_INCOMPLETE:
             self._final_outcome = outcome
 
     async def _cleanup_protocol(self, reason: PttErrorReason) -> None:
@@ -373,20 +467,54 @@ class SshPttBridge:
         if self._receive_decoder_finished:
             return
         try:
             self._receive_decoder.finish()
         except FrameProtocolError:
             self._guard.abort()
             raise
         self._receive_decoder_finished = True
 
 
+async def _join_terminal[T](future: asyncio.Future[T]) -> asyncio.CancelledError | None:
+    """Join trusted terminal state without cancelling the shared operation."""
+    cancellation: asyncio.CancelledError | None = None
+    wake: asyncio.Future[None] = asyncio.get_running_loop().create_future()
+
+    def terminal(_done: asyncio.Future[T]) -> None:
+        if not wake.done():
+            wake.set_result(None)
+
+    asyncio.Future.add_done_callback(future, terminal)
+    try:
+        while not asyncio.Future.done(future):
+            try:
+                await asyncio.shield(wake)
+            except asyncio.CancelledError as error:
+                if cancellation is None:
+                    cancellation = error
+        # Deliver cancellation already requested at the terminal-completion tie,
+        # even when a factory returned an already-terminal Task.
+        try:
+            await asyncio.sleep(0)
+        except asyncio.CancelledError as error:
+            if cancellation is None:
+                cancellation = error
+    finally:
+        asyncio.Future.remove_done_callback(future, terminal)
+    return cancellation
+
+
+def _safe_note(error: BaseException, note: str) -> None:
+    with contextlib.suppress(BaseException):
+        BaseException.add_note(error, note)
+
+
 def _decode_one_frame(raw: bytes) -> ControlFrame | PcmFrame:
     decoder = FrameDecoder()
     frames = decoder.feed(raw)
     decoder.finish()
     if len(frames) != 1:
         raise SshPttBridgeError()
     return frames[0]
 
 
 def _reason_to_outcome(reason: PttErrorReason) -> PttSessionOutcome:

## tests/unit/privacy/test_operation_lifetime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/privacy/test_operation_lifetime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/privacy/test_operation_lifetime.py
index 285030d..5c5a1a4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/privacy/test_operation_lifetime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/privacy/test_operation_lifetime.py
@@ -1,33 +1,54 @@
 from __future__ import annotations
 
 import asyncio
+from contextvars import ContextVar, copy_context
 from uuid import uuid4
 
 import pytest
 from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
 from tuntun_core.services.privacy.operation_lifetime import (
     CoverageFaultCode,
     PrivacyOperationTracker,
 )
 from tuntun_core.services.providers.privacy_admission import (
     RoutePrivacyPermit,
     capture_privacy_permit,
 )
 
 
 def admit(tracker: PrivacyOperationTracker):
     return tracker.admit_turn(
         household_id=uuid4(), turn_id=uuid4(), permit=capture_privacy_permit(tracker.authority)
     )
 
 
+@pytest.mark.asyncio
+async def test_retained_future_keeps_closed_body_pending():
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    ticket = lease.attachments.retain(future, completion=True)
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    future.set_result(None)
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    assert ticket is not None
+    ticket.finish(lambda scoped: None)
+    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+    tracker.retire_turn(binding)
+
+
 @pytest.mark.asyncio
 async def test_lexical_finish_does_not_join_surrounding_task() -> None:
     tracker = PrivacyOperationTracker(None)
     binding = admit(tracker)
     lease = tracker.enter(binding)
     drain = tracker.seal_turn(binding)
     with pytest.raises(RuntimeError, match="operation_self_join"):
         drain.require_not_joining(asyncio.current_task())
     with pytest.raises(RuntimeError):
         drain.require_drained()
@@ -416,10 +437,646 @@ async def test_cancelled_waiter_rechecks_coverage_before_qualifying_failure() ->
 
     waiter = asyncio.create_task(wait())
     await ready.wait()
     waiter.cancel()
     tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
     with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
         await waiter
     assert not tracker._waiters
     lease.resume_body()
     lease.finish_body()
+
+
+@pytest.mark.asyncio
+async def test_retained_completion_attaches_blocked_descendant_after_body_finish() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    ticket = lease.attachments.retain(future, completion=True)
+    gate = asyncio.Event()
+    child = asyncio.create_task(gate.wait())
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    future.set_result(None)
+    assert ticket is not None
+    ticket.finish(lambda scoped: scoped.retain(child))
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    gate.set()
+    await child
+    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+
+
+@pytest.mark.asyncio
+async def test_retained_duplicate_already_done_has_distinct_tickets() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    future.set_result(None)
+    first = lease.attachments.retain(future, completion=True)
+    second = lease.attachments.retain(future, completion=True)
+    assert first is not None and second is not None and first is not second
+    assert len(tracker._entries[id(lease)].retained) == 1
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    first.finish(lambda scoped: None)
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    second.finish(lambda scoped: None)
+    drain.require_drained()
+
+
+@pytest.mark.asyncio
+async def test_retained_ordinary_capability_follows_body_task_migration() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    attachments = lease.attachments
+    assert attachments is lease.attachments
+    lease.suspend_body()
+    future = asyncio.get_running_loop().create_future()
+
+    async def resume() -> None:
+        lease.resume_body()
+        assert attachments.retain(future) is None
+        lease.finish_body()
+
+    await asyncio.create_task(resume())
+    future.set_result(None)
+    await tracker.seal_turn(binding).wait(deadline=asyncio.get_running_loop().time() + 1)
+    for action in (lease.resume_body, lease.suspend_body):
+        with pytest.raises(RuntimeError):
+            action()
+
+
+@pytest.mark.asyncio
+async def test_retained_live_task_can_attach_after_seal_and_cannot_join_itself() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    gate = asyncio.Event()
+    future = asyncio.get_running_loop().create_future()
+    drain = tracker.seal_turn(binding)
+
+    async def child() -> None:
+        await gate.wait()
+        with pytest.raises(RuntimeError, match="operation_self_join"):
+            drain.require_not_joining(asyncio.current_task())
+        with pytest.raises(RuntimeError, match="operation_self_join"):
+            await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+        lease.attachments.retain(future)
+
+    task = asyncio.create_task(child())
+    lease.attachments.retain(task)
+    lease.finish_body()
+    drain.require_not_joining(asyncio.current_task())
+    gate.set()
+    await task
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    future.set_result(None)
+    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("plain_parent", [False, True])
+async def test_retained_unrelated_task_or_callback_has_no_authority(plain_parent) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    parent = asyncio.get_running_loop().create_future()
+    lease.attachments.retain(parent)
+    lease.finish_body()
+    observed = asyncio.get_running_loop().create_future()
+
+    def unauthorized() -> None:
+        try:
+            with pytest.raises(RuntimeError, match="operation_attachment_owner"):
+                lease.attachments.retain(future)
+        except BaseException as exc:
+            observed.set_exception(exc)
+        else:
+            observed.set_result(None)
+
+    async def unrelated() -> None:
+        unauthorized()
+
+    if plain_parent:
+        parent.add_done_callback(lambda done: unauthorized())
+        parent.set_result(None)
+    else:
+        await asyncio.create_task(unrelated())
+        parent.set_result(None)
+    await observed
+    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
+    future.cancel()
+
+
+@pytest.mark.asyncio
+async def test_retained_dead_task_cannot_authorize_callback_descendants() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    gate = asyncio.Event()
+    task = asyncio.create_task(gate.wait())
+    lease.attachments.retain(task, completion=True)
+    lease.finish_body()
+    gate.set()
+    await task
+    with pytest.raises(RuntimeError, match="operation_attachment_owner"):
+        lease.attachments.retain(asyncio.get_running_loop().create_future())
+    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
+
+
+@pytest.mark.asyncio
+async def test_retained_processor_scope_is_distinct_and_expires() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    ticket = lease.attachments.retain(future, completion=True)
+    scopes = []
+    future.set_result(None)
+    assert ticket is not None
+    ticket.finish(lambda scoped: scopes.append(scoped))
+    assert scopes[0] is not lease.attachments
+    with pytest.raises(RuntimeError, match="operation_attachment_owner"):
+        scopes[0].retain(asyncio.get_running_loop().create_future())
+    lease.finish_body()
+    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
+
+
+@pytest.mark.asyncio
+async def test_retained_ticket_replay_never_runs_processor_twice() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    ticket = lease.attachments.retain(future, completion=True)
+    future.set_result(None)
+    count = []
+    assert ticket is not None
+    ticket.finish(lambda scoped: count.append(1))
+    with pytest.raises(RuntimeError):
+        ticket.finish(lambda scoped: count.append(2))
+    assert count == [1]
+    lease.finish_body()
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        tracker.seal_turn(binding).require_drained()
+
+
+@pytest.mark.asyncio
+async def test_retained_ticket_cannot_process_pending_future() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    ticket = lease.attachments.retain(future, completion=True)
+    count = []
+    assert ticket is not None
+    with pytest.raises(RuntimeError):
+        ticket.finish(lambda scoped: count.append(1))
+    assert not count
+    assert tracker._fault is CoverageFaultCode.COMPLETION_PROCESSING_FAILED
+    future.set_result(None)
+    ticket.finish(lambda scoped: count.append(1))
+    lease.finish_body()
+    assert not tracker._entries
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("kind", ["raises", "coroutine", "future", "value"])
+async def test_retained_processor_failure_preserves_record_and_ticket(kind) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    ticket = lease.attachments.retain(future, completion=True)
+    future.set_result(None)
+    lease.finish_body()
+
+    async def work() -> None:
+        pass
+
+    returned = work() if kind == "coroutine" else future if kind == "future" else 3
+    calls = []
+
+    def process(scoped):
+        calls.append(1)
+        if kind == "raises":
+            raise ValueError("synthetic processor failure")
+        return returned
+
+    assert ticket is not None
+    try:
+        with pytest.raises((RuntimeError, ValueError)):
+            ticket.finish(process)
+        assert tracker._fault is CoverageFaultCode.COMPLETION_PROCESSING_FAILED
+        assert len(tracker._entries[id(lease)].retained) == 1
+        with pytest.raises(RuntimeError):
+            ticket.finish(process)
+        assert calls == [1]
+        with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+            tracker.seal_turn(binding).require_drained()
+    finally:
+        if kind == "coroutine":
+            returned.close()
+
+
+@pytest.mark.asyncio
+async def test_retained_base_descriptors_bypass_future_hooks_and_do_not_read_result() -> None:
+    class HookedFuture(asyncio.Future):
+        __hash__ = None
+
+        def __eq__(self, other):
+            raise AssertionError("equality hook")
+
+        def get_loop(self):
+            raise AssertionError("get_loop hook")
+
+        def done(self):
+            raise AssertionError("done hook")
+
+        def add_done_callback(self, *args, **kwargs):
+            raise AssertionError("add_done_callback hook")
+
+        def remove_done_callback(self, *args, **kwargs):
+            raise AssertionError("remove_done_callback hook")
+
+        def result(self):
+            raise AssertionError("result consumption")
+
+        def exception(self):
+            raise AssertionError("exception consumption")
+
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = HookedFuture()
+    ticket = lease.attachments.retain(future, completion=True)
+    lease.attachments.retain(future)
+    future.set_result(None)
+    lease.finish_body()
+    assert ticket is not None
+    ticket.finish(lambda scoped: None)
+    tracker.seal_turn(binding).require_drained()
+
+
+@pytest.mark.asyncio
+async def test_retained_callback_wrong_owner_cannot_release_record() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    lease.attachments.retain(future)
+    record = tracker._entries[id(lease)].retained[id(future)]
+    assert record.callback is not None
+    wrong = asyncio.get_running_loop().create_future()
+    wrong.set_result(None)
+    record.callback(wrong)
+    assert len(tracker._entries[id(lease)].retained) == 1
+    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
+    future.set_result(None)
+    lease.finish_body()
+    await asyncio.sleep(0)
+    assert not tracker._entries
+
+
+@pytest.mark.asyncio
+async def test_retained_callback_registration_failure_keeps_inserted_record(monkeypatch) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+
+    def reject(*args):
+        raise RuntimeError("synthetic base callback registration failure")
+
+    monkeypatch.setattr(tracker, "_install_retained_callback", reject)
+    with pytest.raises(RuntimeError, match="operation_callback_registration"):
+        lease.attachments.retain(future, completion=True)
+    record = tracker._entries[id(lease)].retained[id(future)]
+    assert record.future is future and len(record.tickets) == 1
+    assert tracker._fault is CoverageFaultCode.CALLBACK_REGISTRATION
+    lease.finish_body()
+    future.set_result(None)
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        tracker.seal_turn(binding).require_drained()
+
+
+@pytest.mark.asyncio
+async def test_retained_capacity_allows_duplicate_and_preserves_existing_records() -> None:
+    tracker = PrivacyOperationTracker(None, max_retained_records=1)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    lease.attachments.retain(future)
+    ticket = lease.attachments.retain(future, completion=True)
+    assert ticket is not None
+    other = asyncio.get_running_loop().create_future()
+    with pytest.raises(RuntimeError, match="operation_retained_capacity"):
+        lease.attachments.retain(other)
+    assert len(tracker._entries[id(lease)].retained) == 1
+    assert tracker._fault is CoverageFaultCode.RETAINED_CAPACITY
+    future.set_result(None)
+    ticket.finish(lambda scoped: None)
+    lease.attachments.retain(other)
+    other.set_result(None)
+    lease.finish_body()
+    await asyncio.sleep(0)
+    assert not tracker._entries
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        tracker.seal_turn(binding).require_drained()
+
+
+@pytest.mark.asyncio
+async def test_retained_ticket_capacity_is_per_record_and_atomic() -> None:
+    tracker = PrivacyOperationTracker(None, max_pending_completion_tickets=1)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    ticket = lease.attachments.retain(future, completion=True)
+    lease.attachments.retain(future)
+    with pytest.raises(RuntimeError, match="operation_completion_ticket_capacity"):
+        lease.attachments.retain(future, completion=True)
+    assert len(tracker._entries[id(lease)].retained[id(future)].tickets) == 1
+    assert tracker._fault is CoverageFaultCode.RETAINED_CAPACITY
+    future.set_result(None)
+    assert ticket is not None
+    ticket.finish(lambda scoped: None)
+    lease.finish_body()
+    assert not tracker._entries
+
+
+@pytest.mark.asyncio
+async def test_retained_more_than_128_sequential_records_reclaims_immediately() -> None:
+    tracker = PrivacyOperationTracker(None, max_retained_records=1)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    for _ in range(260):
+        future = asyncio.get_running_loop().create_future()
+        ticket = lease.attachments.retain(future, completion=True)
+        future.set_result(None)
+        assert ticket is not None
+        ticket.finish(lambda scoped: None)
+        assert not tracker._entries[id(lease)].retained
+    lease.finish_body()
+    tracker.seal_turn(binding).require_drained()
+    tracker.retire_turn(binding)
+
+
+@pytest.mark.asyncio
+async def test_retained_native_close_cleanup_drain_and_fresh_reopen() -> None:
+    authority = PrivacyAuthorityStore(uuid4())
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    tracker = PrivacyOperationTracker(authority)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    ticket = lease.attachments.retain(future, completion=True)
+    drain = tracker.seal_turn(binding)
+    authority.close_and_capture()
+    lease.finish_body()
+    future.set_result(None)
+    cleanup = asyncio.get_running_loop().create_future()
+    assert ticket is not None
+    ticket.finish(lambda scoped: scoped.retain(cleanup))
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    cleanup.set_result(None)
+    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+    tracker.retire_turn(binding)
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    fresh = admit(tracker)
+    tracker.enter(fresh).finish_body()
+
+
+@pytest.mark.asyncio
+async def test_retained_wrong_thread_rejects_before_fault_mutation() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    ticket = lease.attachments.retain(future, completion=True)
+    future.set_result(None)
+
+    async def foreign() -> None:
+        assert ticket is not None
+        for action in (
+            lambda: lease.attachments.retain(future),
+            lambda: ticket.finish(lambda scoped: None),
+            lambda: lease.attachments.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED),
+        ):
+            with pytest.raises(RuntimeError, match="operation_affinity"):
+                action()
+
+    await asyncio.to_thread(lambda: asyncio.run(foreign()))
+    assert tracker._fault is None
+    assert ticket is not None
+    ticket.finish(lambda scoped: None)
+    lease.finish_body()
+    tracker.seal_turn(binding).require_drained()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("foreign", [False, True])
+async def test_retained_invalid_future_or_foreign_future_latches_fault(foreign) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    loop = asyncio.new_event_loop()
+    try:
+        future = loop.create_future() if foreign else object()
+        with pytest.raises((TypeError, RuntimeError)):
+            lease.attachments.retain(future)
+        assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
+        lease.finish_body()
+    finally:
+        loop.close()
+
+
+@pytest.mark.parametrize(
+    "options",
+    [
+        {"max_retained_records": 0},
+        {"max_retained_records": 129},
+        {"max_retained_records": True},
+        {"max_pending_completion_tickets": 0},
+        {"max_pending_completion_tickets": 9},
+        {"max_pending_completion_tickets": 1.0},
+    ],
+)
+def test_retained_configuration_exact_positive_bounded(options) -> None:
+    with pytest.raises(ValueError):
+        PrivacyOperationTracker(None, **options)
+
+
+@pytest.mark.asyncio
+async def test_retained_capacity_reclaims_done_record_before_callback_dispatch() -> None:
+    tracker = PrivacyOperationTracker(None, max_retained_records=1)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    for _ in range(260):
+        future = asyncio.get_running_loop().create_future()
+        lease.attachments.retain(future)
+        future.set_result(None)
+    lease.finish_body()
+    await tracker.seal_turn(binding).wait(deadline=asyncio.get_running_loop().time() + 1)
+    assert tracker._fault is None
+
+
+@pytest.mark.asyncio
+async def test_retained_stale_ticket_and_callback_cannot_release_reused_future() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    first = lease.attachments.retain(future, completion=True)
+    callback = tracker._entries[id(lease)].retained[id(future)].callback
+    future.set_result(None)
+    assert first is not None
+    first.finish(lambda scoped: None)
+    second = lease.attachments.retain(future, completion=True)
+    lease.finish_body()
+    assert callback is not None and second is not None
+    callback(future)
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        tracker.seal_turn(binding).require_drained()
+    with pytest.raises(RuntimeError):
+        first.finish(lambda scoped: pytest.fail("replayed processor"))
+    assert len(tracker._entries[id(lease)].retained[id(future)].tickets) == 1
+    second.finish(lambda scoped: None)
+    assert not tracker._entries
+
+
+@pytest.mark.asyncio
+async def test_retained_closed_capability_cannot_revive_removed_entry() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    lease.finish_body()
+    with pytest.raises(RuntimeError, match="operation_attachment_owner"):
+        lease.attachments.retain(asyncio.get_running_loop().create_future())
+    assert not tracker._entries
+    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
+
+
+@pytest.mark.asyncio
+async def test_retained_processor_ordinary_capability_is_not_scoped_authority() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    ticket = lease.attachments.retain(future, completion=True)
+    future.set_result(None)
+    lease.finish_body()
+
+    def process(scoped):
+        with pytest.raises(RuntimeError, match="operation_attachment_owner"):
+            lease.attachments.retain(asyncio.get_running_loop().create_future())
+        child = asyncio.get_running_loop().create_future()
+        child.set_result(None)
+        scoped.retain(child)
+
+    assert ticket is not None
+    ticket.finish(process)
+    assert not tracker._entries
+    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
+
+
+def test_retained_same_thread_foreign_loop_cannot_mutate_fault_or_ticket() -> None:
+    tracker = PrivacyOperationTracker(None)
+    owner_loop = asyncio.new_event_loop()
+    foreign_loop = asyncio.new_event_loop()
+
+    async def setup():
+        binding = admit(tracker)
+        lease = tracker.enter(binding)
+        future = asyncio.get_running_loop().create_future()
+        ticket = lease.attachments.retain(future, completion=True)
+        future.set_result(None)
+        lease.suspend_body()
+        return binding, lease, future, ticket
+
+    binding, lease, future, ticket = owner_loop.run_until_complete(setup())
+
+    async def foreign():
+        for action in (
+            lambda: lease.attachments.retain(future),
+            lambda: ticket.finish(lambda scoped: None),
+            lambda: lease.attachments.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED),
+        ):
+            with pytest.raises(RuntimeError, match="operation_affinity"):
+                action()
+
+    async def cleanup():
+        assert tracker._fault is None
+        ticket.finish(lambda scoped: None)
+        lease.resume_body()
+        lease.finish_body()
+        tracker.seal_turn(binding).require_drained()
+
+    try:
+        foreign_loop.run_until_complete(foreign())
+        owner_loop.run_until_complete(cleanup())
+    finally:
+        foreign_loop.close()
+        owner_loop.close()
+
+
+@pytest.mark.asyncio
+async def test_retained_finish_body_reclaims_actual_done_before_callback_dispatch() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    lease.attachments.retain(future)
+    future.set_result(None)
+    lease.finish_body()
+    tracker.seal_turn(binding).require_drained()
+
+
+@pytest.mark.asyncio
+async def test_retained_copied_context_is_not_execution_authority() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    capability = ContextVar("test_retained_capability")
+    token = capability.set(lease.attachments)
+
+    async def unrelated() -> None:
+        assert capability.get() is lease.attachments
+        with pytest.raises(RuntimeError, match="operation_attachment_owner"):
+            capability.get().retain(asyncio.get_running_loop().create_future())
+
+    try:
+        await asyncio.create_task(unrelated(), context=copy_context())
+    finally:
+        capability.reset(token)
+        lease.finish_body()
+    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
+
+
+@pytest.mark.asyncio
+async def test_retained_completion_record_and_ticket_exist_before_callback_install(monkeypatch):
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    future = asyncio.get_running_loop().create_future()
+    future.set_result(None)
+
+    def install(actual, callback):
+        record = tracker._entries[id(lease)].retained[id(actual)]
+        assert record.future is actual and len(record.tickets) == 1
+        callback(actual)
+        assert tracker._entries[id(lease)].retained[id(actual)] is record
+        asyncio.Future.add_done_callback(actual, callback)
+
+    monkeypatch.setattr(tracker, "_install_retained_callback", install)
+    ticket = lease.attachments.retain(future, completion=True)
+    lease.finish_body()
+    assert ticket is not None
+    ticket.finish(lambda scoped: None)
+    tracker.seal_turn(binding).require_drained()

## tests/unit/poc/test_session_deadlines.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_session_deadlines.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_session_deadlines.py
index e2493fd..df83264 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_session_deadlines.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_session_deadlines.py
@@ -1,29 +1,37 @@
 from __future__ import annotations
 
 import asyncio
 import gc
+import inspect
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
@@ -39,27 +47,845 @@ class _Clock:
 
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
+@pytest.mark.parametrize("error_type", [RuntimeError, asyncio.CancelledError])
+@pytest.mark.parametrize("eager", [False, True])
+@pytest.mark.parametrize(
+    ("helper", "tracked", "hook"),
+    [
+        ("create", True, "none"),
+        ("create", True, "dispose"),
+        ("create", True, "fail"),
+        ("create", False, "dispose"),
+        ("ensure", True, "none"),
+        ("guard", True, "none"),
+    ],
+)
+async def test_rejected_factory_settles_actual_eager_owner_without_closing_live_wrapper(
+    error_type: type[BaseException], eager: bool, helper: str, tracked: bool, hook: str
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    lease = tracker.enter(binding)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    primary = error_type("factory-first")
+    calls: list[Coroutine[Any, Any, Any]] = []
+    witnesses: list[asyncio.Task[Any]] = []
+    hook_calls: list[bool] = []
+    ran: list[bool] = []
+    nested = _coroutine(None)
+
+    async def body() -> None:
+        ran.append(True)
+
+    original = body()
+
+    class CountedCoroutine(Coroutine[Any, Any, None]):
+        close_calls = 0
+
+        def __await__(self) -> Any:
+            return original.__await__()
+
+        def send(self, value: Any) -> Any:
+            return original.send(value)
+
+        def throw(self, *args: Any) -> Any:
+            return original.throw(*args)
+
+        def close(self) -> None:
+            self.close_calls += 1
+            original.close()
+
+    candidate = CountedCoroutine()
+
+    def dispose_nested() -> None:
+        hook_calls.append(True)
+        nested.close()
+        if hook == "fail":
+            raise _FatalProbe("secondary-disposal-failure")
+
+    def reject(loop: asyncio.AbstractEventLoop, coroutine: Any, **kwargs: Any) -> asyncio.Task[Any]:
+        calls.append(coroutine)
+        if eager:
+            task = asyncio.Task(coroutine, loop=loop, eager_start=True, **kwargs)
+            witnesses.append(task)
+            assert not task.done()
+            assert inspect.getcoroutinestate(coroutine) == inspect.CORO_SUSPENDED
+        raise primary
+
+    loop.set_task_factory(reject)
+    try:
+        with pytest.raises(error_type) as caught:
+            if helper == "ensure":
+                operation_tasks._ensure_attached_future(
+                    candidate, operation_attachments=lease.attachments
+                )
+            elif helper == "guard":
+                guard = DeadlineGuard(_Clock(), operation_attachments=lease.attachments)
+                guard._create_attached_task(candidate)
+            else:
+                operation_tasks._create_attached_task(
+                    candidate,
+                    operation_attachments=lease.attachments if tracked else None,
+                    on_unstarted=dispose_nested if hook != "none" else None,
+                )
+        assert caught.value is primary
+        assert len(calls) == 1
+        assert len(witnesses) == int(eager)
+        assert candidate.close_calls == 1
+        assert inspect.getcoroutinestate(original) == inspect.CORO_CLOSED
+        assert hook_calls == ([] if hook == "none" else [True])
+        if hook != "none":
+            assert inspect.getcoroutinestate(nested) == inspect.CORO_CLOSED
+
+        loop.set_task_factory(previous)
+        # Success observations precede failure-only cancellation in finally.
+        await asyncio.sleep(0)
+        assert all(task.done() for task in witnesses)
+        assert all(task.cancelled() for task in witnesses)
+        assert all(inspect.getcoroutinestate(wrapper) == inspect.CORO_CLOSED for wrapper in calls)
+        assert candidate.close_calls == 1
+        assert hook_calls == ([] if hook == "none" else [True])
+        assert not ran
+        expected_fault = (
+            CoverageFaultCode.ATTACHMENT_FAILED
+            if eager and tracked
+            else CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+            if hook == "fail"
+            else None
+        )
+        assert tracker._fault is expected_fault
+        drain = tracker.seal_turn(binding)
+        lease.finish_body()
+        if expected_fault is None:
+            drain.require_drained()
+        else:
+            with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+                drain.require_drained()
+    finally:
+        loop.set_task_factory(previous)
+        for task in witnesses:
+            if not task.done():
+                task.cancel()
+        # Bounded teardown also consumes the broken implementation's RuntimeError.
+        await asyncio.sleep(0)
+        assert all(task.done() for task in witnesses)
+        for task in witnesses:
+            if not task.cancelled():
+                task.exception()
+        original.close()
+        nested.close()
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

## tests/integration/test_ptt_execution_lifetime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_ptt_execution_lifetime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_ptt_execution_lifetime.py
index e69de29..5d0ba78 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_ptt_execution_lifetime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_ptt_execution_lifetime.py
@@ -0,0 +1,826 @@
+from __future__ import annotations
+
+import asyncio
+from contextlib import contextmanager
+from uuid import uuid4
+
+import pytest
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker, TurnDrain
+from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, SafetyBlockedError
+
+from tests.integration.test_provider_operation_drain import _composition, _event
+
+
+@contextmanager
+def _close_task_factory(eager: bool):
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    loop.set_task_factory(asyncio.eager_task_factory if eager else None)
+    try:
+        yield
+    finally:
+        loop.set_task_factory(previous)
+
+
+@pytest.mark.parametrize("eager", (False, True))
+@pytest.mark.parametrize("future_close", (False, True))
+@pytest.mark.parametrize("error_type", (SystemExit, KeyboardInterrupt))
+def test_execution_phase_scalar_close_stays_inside_runner(
+    eager: bool, future_close: bool, error_type: type[BaseException]
+) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    error = error_type("synthetic scalar close")
+    progress: list[str] = []
+
+    async def caller() -> None:
+        tracker, budget, reachy, coordinator, sessions = _composition()
+        household, turn = uuid4(), uuid4()
+        await sessions.open(household, turn)
+        binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+        phase = PttExecutionPhase(
+            tracker=tracker,
+            binding=binding,
+            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+        )
+
+        async def coroutine_close() -> None:
+            raise error
+
+        source = asyncio.get_running_loop().create_future()
+
+        def original_future_close():
+            asyncio.get_running_loop().call_soon(source.set_exception, error)
+            return source
+
+        phase.install_transport(original_future_close if future_close else coroutine_close)
+        phase.ready()
+        phase.begin_execution()
+        with _close_task_factory(eager):
+            report = await phase.close_execution()
+        assert report.error is error
+        assert not report.complete and report.cancellation is None
+        assert phase.require_closed() is report
+        assert await phase.close_execution() is report
+        assert tracker._fault is not None and not tracker._entries
+        progress.append("report")
+        with pytest.raises(SafetyBlockedError):
+            await sessions.cancel(turn, "cancel")
+        assert reachy.stopped_turns == [turn]
+        assert not budget.reconciliations
+        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+        progress.append("remaining caller cleanup")
+
+    escaped = None
+    try:
+        asyncio.run(caller())
+    except BaseException as caught:
+        escaped = caught
+    assert escaped is None, f"close escaped asyncio.run: {escaped!r}; progress={progress}"
+    assert progress == ["report", "remaining caller cleanup"]
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("creation_cancelled", (False, True))
+async def test_execution_phase_note_hook_cannot_replace_creation_error(
+    creation_cancelled: bool,
+) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    hook_calls: list[str] = []
+
+    class CreationError(RuntimeError):
+        def add_note(self, note: str) -> None:
+            hook_calls.append(note)
+            raise RuntimeError("synthetic note hook failure")
+
+    class CreationCancelled(asyncio.CancelledError):
+        def add_note(self, note: str) -> None:
+            hook_calls.append(note)
+            raise RuntimeError("synthetic note hook failure")
+
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+    error = CreationCancelled("creation cancelled") if creation_cancelled else CreationError()
+    fallback_error = RuntimeError("synthetic fallback failure")
+    owners = []
+    creations = []
+
+    async def close() -> None:
+        owners.append(asyncio.current_task())
+        raise fallback_error
+
+    def reject(loop, coroutine, **kwargs):
+        creations.append(coroutine)
+        raise error
+
+    phase.install_transport(close)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    loop.set_task_factory(reject)
+    try:
+        report = await phase.close_execution()
+    finally:
+        loop.set_task_factory(previous)
+    assert not hook_calls
+    assert report.error is error and not report.complete
+    assert report.cancellation is (error if creation_cancelled else None)
+    assert phase.require_closed() is report
+    assert await phase.close_execution() is report
+    assert owners == [asyncio.current_task()]
+    assert len(creations) == 1 and creations[0].cr_frame is None
+    assert tracker._fault is not None and not tracker._entries
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+    assert reachy.stopped_turns == [turn]
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_runs_after_reachy_before_tracked_cancel() -> None:
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    lease = tracker.enter(binding)
+    started, cancelled, requested = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    observations: list[tuple[bool, bool, float]] = []
+
+    async def child() -> None:
+        started.set()
+        try:
+            await asyncio.Event().wait()
+        finally:
+            cancelled.set()
+
+    def request(triggered_at: float) -> None:
+        observations.append((reachy.stopped_turns == [turn], cancelled.is_set(), triggered_at))
+        requested.set()
+
+    registration = sessions.register_ptt_cleanup(binding, request)
+    tracked = asyncio.create_task(child())
+    coordinator.track_task(turn, tracked)
+    completion = None
+    try:
+        await _event(started)
+        completion = asyncio.create_task(sessions.cancel(turn, "privacy"))
+        await _event(requested)
+        assert observations[0][:2] == (True, False)
+        assert len(observations) == 1
+        assert observations[0][2] <= asyncio.get_running_loop().time()
+        assert not budget.reconciliations
+        assert registration.dispose() is True
+        assert registration.dispose() is True
+        lease.finish_body()
+        await completion
+        assert coordinator.state is CoordinatorState.IDLE
+        assert len(budget.reconciliations) == 1
+    finally:
+        registration.dispose()
+        lease.finish_body()
+        tracked.cancel()
+        async with asyncio.timeout(5):
+            await asyncio.gather(
+                tracked, *(() if completion is None else (completion,)), return_exceptions=True
+            )
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_disposed_before_normal_finish_is_not_called() -> None:
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    requested: list[float] = []
+    registration = sessions.register_ptt_cleanup(binding, requested.append)
+    assert registration.binding is binding
+    assert registration.turn_id == turn
+    assert registration.dispose() is False
+    assert await sessions.finish(turn)
+    assert not requested
+    assert coordinator.state is CoordinatorState.IDLE
+    assert len(budget.reconciliations) == 1
+    assert registration.dispose() is False
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_rejects_foreign_duplicate_and_stale_binding() -> None:
+    tracker, _, _, _, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    foreign = PrivacyOperationTracker(None).admit_turn(
+        household_id=household, turn_id=turn, permit=None
+    )
+    with pytest.raises(RuntimeError, match="ptt_cleanup_binding"):
+        sessions.register_ptt_cleanup(foreign, lambda _: None)
+    old = sessions.register_ptt_cleanup(binding, lambda _: None)
+    with pytest.raises(RuntimeError, match="ptt_cleanup_registered"):
+        sessions.register_ptt_cleanup(binding, lambda _: None)
+    old.dispose()
+    requested: list[float] = []
+    current = sessions.register_ptt_cleanup(binding, requested.append)
+    old.dispose()
+    await sessions.cancel(turn, "privacy")
+    assert len(requested) == 1
+    assert current.dispose() is True
+    with pytest.raises(RuntimeError, match="ptt_cleanup_binding"):
+        sessions.register_ptt_cleanup(binding, lambda _: None)
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_failure_preserves_safety_but_blocks_budget() -> None:
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+
+    def request(_: float) -> None:
+        raise RuntimeError("synthetic cleanup request failure")
+
+    registration = sessions.register_ptt_cleanup(binding, request)
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "privacy")
+    assert reachy.stopped_turns == [turn]
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert tracker._fault is not None
+    assert "ptt_cleanup:request_failed" in coordinator.safety_blocked_record.failure_codes
+    assert registration.dispose() is True
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_sealed_before_disposal_never_replays() -> None:
+    tracker, _, _, _, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    requested: list[float] = []
+    registration = sessions.register_ptt_cleanup(binding, requested.append)
+    completion = asyncio.create_task(sessions.cancel(turn, "privacy"))
+    await _event(sessions._coordinator.cancel_started)
+    assert registration.dispose() is True
+    with pytest.raises(RuntimeError):
+        sessions.register_ptt_cleanup(binding, requested.append)
+    await completion
+    assert not requested
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_holds_real_session_until_transport_close() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+    entered, release = asyncio.Event(), asyncio.Event()
+    close_calls = 0
+
+    async def close() -> None:
+        nonlocal close_calls
+        close_calls += 1
+        entered.set()
+        await release.wait()
+
+    phase.install_transport(close)
+    phase.ready()
+    phase.begin_execution()
+
+    async def cancel_while_closing() -> None:
+        await _event(entered)
+        cancelling = asyncio.create_task(sessions.cancel(turn, "privacy"))
+        try:
+            await _event(coordinator.cancel_started)
+            assert not budget.reconciliations
+            assert not cancelling.done()
+        finally:
+            release.set()
+        await cancelling
+
+    cancelling = asyncio.create_task(cancel_while_closing())
+    try:
+        report = await phase.close_execution()
+        await cancelling
+        assert report.complete and report.seal_requested
+        assert report.error is None and report.cancellation is None
+        assert phase.require_closed() is report
+        assert await phase.close_execution() is report
+        assert close_calls == 1
+        assert len(budget.reconciliations) == 1
+        assert coordinator.state is CoordinatorState.IDLE
+    finally:
+        release.set()
+        await asyncio.gather(cancelling, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_rejects_wrong_task_and_repeated_begin() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, _, _, _, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+
+    async def close() -> None:
+        return None
+
+    phase.install_transport(close)
+    phase.ready()
+
+    async def foreign() -> None:
+        with pytest.raises(RuntimeError, match="ptt_execution_owner"):
+            phase.begin_execution()
+
+    await asyncio.create_task(foreign())
+    phase.begin_execution()
+    with pytest.raises(RuntimeError, match="ptt_execution_state"):
+        phase.begin_execution()
+    assert (await phase.close_execution()).complete
+    assert await sessions.finish(turn)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("eager", (False, True))
+async def test_execution_phase_close_report_preserves_repeated_cancellation(eager: bool) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, _, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    entered, released, observed = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    close_count = 0
+
+    async def caller():
+        phase = PttExecutionPhase(
+            tracker=tracker,
+            binding=binding,
+            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+        )
+
+        async def close() -> None:
+            nonlocal close_count
+            close_count += 1
+            entered.set()
+            await released.wait()
+
+        phase.install_transport(close)
+        phase.ready()
+        phase.begin_execution()
+        with _close_task_factory(eager):
+            report = await phase.close_execution()
+        observed.set()
+        await sessions.cancel(turn, "cancel")
+        return report
+
+    task = asyncio.create_task(caller())
+    try:
+        await _event(entered)
+        task.cancel("first")
+        task.cancel("second")
+        assert not observed.is_set()
+        released.set()
+        report = await task
+        assert report.complete
+        assert isinstance(report.cancellation, asyncio.CancelledError)
+        assert report.cancellation.args == ("first",)
+        assert close_count == 1
+        assert coordinator.state is CoordinatorState.IDLE
+    finally:
+        released.set()
+        await asyncio.gather(task, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("eager", (False, True))
+@pytest.mark.parametrize("error_type", (None, RuntimeError, asyncio.CancelledError))
+async def test_execution_phase_retains_original_future_close(
+    eager: bool, error_type: type[BaseException] | None
+) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+    source = asyncio.get_running_loop().create_future()
+    entered = asyncio.Event()
+    error = error_type("original future error") if error_type is not None else None
+    close_calls = 0
+
+    def close():
+        nonlocal close_calls
+        close_calls += 1
+        entered.set()
+        return source
+
+    phase.install_transport(close)
+    phase.ready()
+    phase.begin_execution()
+
+    async def observe_and_complete() -> None:
+        try:
+            await _event(entered)
+            entry = next(iter(tracker._entries.values()))
+            assert entry.body_open
+            assert entry.retained[id(source)].future is source
+            assert not source.done() and not budget.reconciliations
+        finally:
+            if not source.done():
+                if error is None:
+                    source.set_result(None)
+                else:
+                    source.set_exception(error)
+
+    observer = asyncio.create_task(observe_and_complete())
+    try:
+        with _close_task_factory(eager):
+            report = await phase.close_execution()
+        await observer
+        assert report.complete is (error is None)
+        assert report.error is error and report.cancellation is None
+        assert source.done() and not source.cancelled()
+        assert phase.require_closed() is report
+        assert await phase.close_execution() is report
+        assert close_calls == 1 and not tracker._entries
+        if error is None:
+            assert tracker._fault is None
+            assert await sessions.finish(turn)
+            assert coordinator.state is CoordinatorState.IDLE
+            assert len(budget.reconciliations) == 1
+        else:
+            assert tracker._fault is not None
+            with pytest.raises(SafetyBlockedError):
+                await sessions.cancel(turn, "cancel")
+            assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+            assert not budget.reconciliations
+    finally:
+        if not source.done():
+            source.set_result(None)
+        await asyncio.gather(observer, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("eager", (False, True))
+async def test_execution_phase_retained_child_outlives_body(
+    eager: bool, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    from tuntun_core.services.poc.operation_tasks import _create_attached_task
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    entered, released, body_closed = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    draining = asyncio.Event()
+    children = []
+    original_wait = TurnDrain.wait
+
+    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
+        draining.set()
+        await original_wait(drain, deadline=deadline)
+
+    monkeypatch.setattr(TurnDrain, "wait", observed_wait)
+
+    async def caller():
+        phase = PttExecutionPhase(
+            tracker=tracker,
+            binding=binding,
+            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+        )
+
+        async def child() -> None:
+            entered.set()
+            await released.wait()
+
+        async def close() -> None:
+            return None
+
+        phase.install_transport(close)
+        phase.ready()
+        phase.begin_execution()
+        with _close_task_factory(eager):
+            children.append(_create_attached_task(child(), operation_attachments=phase.attachments))
+            await _event(entered)
+            report = await phase.close_execution()
+        body_closed.set()
+        return phase, report
+
+    owner = asyncio.create_task(caller())
+    completion = None
+    try:
+        await _event(body_closed)
+        phase, report = await owner
+        assert report.complete and phase.require_closed() is report
+        entry = next(iter(tracker._entries.values()))
+        assert not entry.body_open and entry.task is None
+        assert entry.retained[id(children[0])].future is children[0]
+        assert not children[0].done() and tracker._fault is None
+        completion = asyncio.create_task(sessions.finish(turn))
+        await _event(draining)
+        assert reachy.stopped_turns == [turn]
+        assert not budget.reconciliations and not completion.done()
+        released.set()
+        assert await completion
+        assert children[0].done() and not tracker._entries
+        assert len(budget.reconciliations) == 1
+        assert coordinator.state is CoordinatorState.IDLE
+    finally:
+        released.set()
+        async with asyncio.timeout(5):
+            await asyncio.gather(
+                owner,
+                *children,
+                *(() if completion is None else (completion,)),
+                return_exceptions=True,
+            )
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_failed_close_faults_before_body_exit() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+    error = RuntimeError("synthetic close failure")
+
+    async def close() -> None:
+        raise error
+
+    phase.install_transport(close)
+    phase.ready()
+    report = await phase.close_execution()
+    assert report.complete is False
+    assert report.error is error
+    assert tracker._fault is not None
+    assert not tracker._entries
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_rejects_foreign_loop_before_mutation() -> None:
+    tracker, _, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+
+    async def foreign() -> None:
+        with pytest.raises(RuntimeError, match="operation_affinity"):
+            sessions.register_ptt_cleanup(binding, lambda _: None)
+
+    await asyncio.to_thread(asyncio.run, foreign())
+    assert coordinator._ptt_cleanup is None
+    assert await sessions.finish(turn)
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_preserves_prebind_request_timestamp() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, _, _, _, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    delivered = asyncio.Event()
+    timestamps: list[float] = []
+
+    def register(request):
+        def observed(timestamp):
+            request(timestamp)
+            timestamps.append(timestamp)
+            delivered.set()
+
+        return sessions.register_ptt_cleanup(binding, observed)
+
+    phase = PttExecutionPhase(tracker=tracker, binding=binding, register_cleanup=register)
+
+    async def close():
+        return None
+
+    class Target:
+        def __init__(self):
+            self.calls = []
+
+        def request_operation_cleanup(self, *, turn_id, triggered_at):
+            self.calls.append((turn_id, triggered_at))
+
+    target = Target()
+    phase.install_transport(close)
+    phase.ready()
+    phase.begin_execution()
+    completion = asyncio.create_task(sessions.cancel(turn, "privacy"))
+    try:
+        await _event(delivered)
+        assert not target.calls
+        phase.bind_supervisor(turn_id=turn, supervisor=target)
+        assert target.calls == [(turn, timestamps[0])]
+        with pytest.raises(RuntimeError, match="ptt_execution_supervisor"):
+            phase.bind_supervisor(turn_id=turn, supervisor=target)
+        assert (await phase.close_execution()).seal_requested
+        await completion
+    finally:
+        await phase.close_execution()
+        await asyncio.gather(completion, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_registration_failure_faults_without_open_body() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, _, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    failure = RuntimeError("synthetic registration failure")
+
+    def reject(request):
+        raise failure
+
+    with pytest.raises(RuntimeError) as caught:
+        PttExecutionPhase(tracker=tracker, binding=binding, register_cleanup=reject)
+    assert caught.value is failure
+    assert not tracker._entries
+    assert tracker._fault is not None
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+    assert not budget.reconciliations
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_close_factory_failure_attempts_same_body_fallback(
+    monkeypatch,
+) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, _, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+    owners = []
+
+    async def close():
+        owners.append(asyncio.current_task())
+
+    phase.install_transport(close)
+    phase.ready()
+    failure = RuntimeError("synthetic creation failure")
+
+    def reject(coroutine, *, name=None, context=None):
+        raise failure
+
+    with monkeypatch.context() as scope:
+        scope.setattr(asyncio, "create_task", reject)
+        report = await phase.close_execution()
+    assert report.error is failure
+    assert report.complete
+    assert owners == [asyncio.current_task()]
+    assert tracker._fault is None
+    await sessions.cancel(turn, "cancel")
+    assert coordinator.state is CoordinatorState.IDLE
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_abandoned_creator_does_not_silently_release() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+
+    async def creator():
+        return PttExecutionPhase(
+            tracker=tracker,
+            binding=binding,
+            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+        )
+
+    phase = await asyncio.create_task(creator())
+    with pytest.raises(RuntimeError, match="ptt_execution_owner"):
+        await phase.close_execution()
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+    assert tracker._entries
+    assert tracker._fault is not None
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_late_close_does_not_recover_timed_out_session() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, coordinator, sessions = _composition(timeout=0.01)
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+
+    async def close():
+        return None
+
+    phase.install_transport(close)
+    phase.ready()
+    with pytest.raises(SafetyBlockedError):
+        await asyncio.create_task(sessions.cancel(turn, "privacy"))
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    report = await phase.close_execution()
+    assert report.complete and report.seal_requested
+    assert not tracker._entries
+    assert tracker._fault is None
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert not budget.reconciliations
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_interrupted_close_fallback_faults(monkeypatch) -> None:
+    from tuntun_core.services.poc import ptt_execution
+
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    entered = asyncio.Event()
+    error = RuntimeError("synthetic close owner creation failure")
+    creations = []
+
+    def reject(coroutine, **kwargs):
+        creations.append(coroutine)
+        raise error
+
+    async def caller():
+        phase = ptt_execution.PttExecutionPhase(
+            tracker=tracker,
+            binding=binding,
+            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+        )
+
+        async def close():
+            entered.set()
+            await asyncio.Event().wait()
+
+        phase.install_transport(close)
+        return await phase.close_execution()
+
+    with monkeypatch.context() as scope:
+        scope.setattr(ptt_execution, "_create_attached_task", reject)
+        task = asyncio.create_task(caller())
+        await _event(entered)
+        task.cancel("fallback cancelled")
+        report = await task
+    assert report.error is error and not report.complete
+    assert report.cancellation.args == ("fallback cancelled",)
+    assert len(creations) == 1 and creations[0].cr_frame is None
+    assert tracker._fault is not None
+    assert not tracker._entries
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED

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
 

## tests/integration/test_live_voice_sql_sessions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_live_voice_sql_sessions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_live_voice_sql_sessions.py
index 449069a..a52a2c4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_live_voice_sql_sessions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_live_voice_sql_sessions.py
@@ -6,20 +6,21 @@ from typing import Any, Protocol, cast
 from uuid import UUID, uuid4
 
 import pytest
 from sqlalchemy import Engine
 from tuntun_contracts.budget import BudgetReconciliationRequest
 from tuntun_contracts.ports import BudgetPort, ReachyPort
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.bootstrap.live_voice import SqlGuestVoiceSessions
 from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
 from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
 from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
 from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]
 
 HOUSEHOLD_ID = UUID(int=501)
 DEVICE_ID = UUID(int=502)
 OTHER_DEVICE_ID = UUID(int=503)
 CONTEXT_SESSION_ID = UUID(int=504)
@@ -111,20 +112,72 @@ def _sessions(
 def _session_row(engine: Engine) -> tuple[object, ...] | None:
     with engine.connect() as connection:
         row = connection.exec_driver_sql(
             "SELECT household_id,device_id,state,speaker_subject_id,"
             "opened_at,last_activity_at,closed_at FROM sessions WHERE id=?",
             (str(CONTEXT_SESSION_ID),),
         ).fetchone()
     return None if row is None else tuple(row)
 
 
+@pytest.mark.asyncio
+async def test_guest_voice_forwards_only_owned_active_ptt_cleanup_registration(
+    migrated_sqlcipher_engine: _EngineFixture,
+) -> None:
+    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
+    clock = FakeClock(NOW)
+    tracker = PrivacyOperationTracker(None)
+    coordinator = TurnCoordinator(
+        budget=cast(BudgetPort, _Budget()),
+        reachy=cast(ReachyPort, _Reachy()),
+        clock=clock,
+        operations=tracker,
+    )
+    manager = SessionManager(coordinator)
+    kwargs = dict(
+        manager=manager,
+        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
+        clock=clock,
+        household_id=HOUSEHOLD_ID,
+        device_id=DEVICE_ID,
+        context_session_id=CONTEXT_SESSION_ID,
+    )
+    sessions = SqlGuestVoiceSessions(**kwargs)
+    unowned = SqlGuestVoiceSessions(**kwargs)
+    await sessions.open(HOUSEHOLD_ID, TURN_ID, context_session_id=CONTEXT_SESSION_ID)
+    binding = tracker.require_active_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID)
+    foreign = PrivacyOperationTracker(None).admit_turn(
+        household_id=HOUSEHOLD_ID,
+        turn_id=TURN_ID,
+        permit=None,
+    )
+    requests: list[float] = []
+    try:
+        with pytest.raises(PermissionError, match="live_voice_ptt_cleanup_scope"):
+            unowned.register_ptt_cleanup(binding, requests.append)
+        with pytest.raises(RuntimeError, match="ptt_cleanup_binding"):
+            sessions.register_ptt_cleanup(foreign, requests.append)
+        registration = sessions.register_ptt_cleanup(binding, requests.append)
+        assert registration.binding is binding and registration.turn_id == TURN_ID
+        with pytest.raises(RuntimeError, match="ptt_cleanup_registered"):
+            sessions.register_ptt_cleanup(binding, requests.append)
+        await sessions.cancel(TURN_ID, "privacy")
+        assert len(requests) == 1
+        assert registration.dispose() is True
+        with pytest.raises(PermissionError, match="live_voice_ptt_cleanup_scope"):
+            sessions.register_ptt_cleanup(binding, requests.append)
+        row = _session_row(migrated_sqlcipher_engine.engine)
+        assert row is not None and row[2] == "cancelled"
+    finally:
+        await sessions.cancel(TURN_ID, "test_cleanup")
+
+
 @pytest.mark.asyncio
 @pytest.mark.parametrize("preopened_context", (False, True))
 @pytest.mark.parametrize("invalidation_timing", ("before", "after_start"))
 async def test_guest_native_privacy_denial_leaves_no_durable_active_session(
     migrated_sqlcipher_engine: _EngineFixture,
     preopened_context: bool,
     invalidation_timing: str,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     _seed_household_and_devices(migrated_sqlcipher_engine.engine)

## tests/integration/test_installed_guest_ptt_offline.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_installed_guest_ptt_offline.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
index 3d941fc..bf2ecab 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_installed_guest_ptt_offline.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
@@ -31,42 +31,45 @@ from tuntun_contracts.poc.framing import (
     PcmFrame,
     PttControl,
     PttErrorReason,
     PttInputMode,
     PttSessionOutcome,
 )
 from tuntun_core.adapters.keychain.provider import SECRET_IDS
 from tuntun_core.adapters.openai import client as openai_client
 from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
 from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime
+from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge
 from tuntun_core.adapters.sqlcipher.connection import _registry_snapshot
 from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
 from tuntun_core.bootstrap import container as container_module
 from tuntun_core.bootstrap import installed_live_cloud_production as installed
 from tuntun_core.bootstrap.live_cloud_poc import (
     live_cloud_talk_gate_available,
     production_live_cloud_dependencies,
     run_live_cloud_reachy_managed,
 )
 from tuntun_core.config.paths import ApplicationPaths
 from tuntun_core.resources import live_cloud_bundle
 from tuntun_core.services.identity.runtime import _TASK1_SECRET_MATERIAL_SLOTS
+from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
 from tuntun_core.services.providers.openai_speech_activation_commissioning import (
     openai_speech_activation_snapshot_uuid,
 )
 from tuntun_core.services.providers.tts_activation import (
     bind_cloud_stt_activation_evidence,
     bind_cloud_tts_activation_evidence,
     encode_cloud_stt_activation_evidence,
     encode_cloud_tts_activation_evidence,
 )
 from tuntun_core.services.storage_time import utc_storage
+from tuntun_edge.poc.reachy_ptt import ReachyPttSession
 from tuntun_testing.openai_runtime_identity import (
     TestProductionMacOSKeychainSecretProvider as FixtureKeychain,
 )
 from tuntun_testing.openai_runtime_identity import (
     installed_test_production_openai_runtime_identity,
 )
 
 from tests.fixtures import offline_reachy_ptt as boundary_module
 from tests.fixtures import reachy_a05_commissioning as commissioning
 from tests.fixtures.offline_reachy_ptt import (
@@ -280,25 +283,39 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
         trace_lifecycle("factory_built")
         state.factories.append(factory)
         return factory
 
     monkeypatch.setattr(installed._InstalledLiveCloudAssembly, "_build_live_factory", build_factory)
     original_open = installed.OpenAILiveVoiceTurnFactory.open
 
     async def open_voice(factory: Any, **kwargs: Any) -> Any:
         trace_lifecycle("voice_open")
         try:
-            return await original_open(factory, **kwargs)
+            turn = await original_open(factory, **kwargs)
+            assert turn.execution is not None
+            assert turn.pipeline._deadlines._operation_attachments is turn.execution.attachments
+            state.executions.append(turn.execution)
+            return turn
         finally:
             trace_lifecycle("voice_open_returned")
 
     monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", open_voice)
+    state.executions = []
+    original_supervisor_init = CorePttSessionSupervisor.__init__
+
+    def init_supervisor(supervisor: Any, **kwargs: Any) -> None:
+        original_supervisor_init(supervisor, **kwargs)
+        execution = kwargs["execution"]
+        assert execution is state.executions[-1]
+        assert supervisor._deadlines._operation_attachments is execution.attachments
+
+    monkeypatch.setattr(CorePttSessionSupervisor, "__init__", init_supervisor)
 
     def require_committed_consent(event: str) -> None:
         assert state.decisions == PURPOSES
         with state.accesses[-1].engine.connect() as connection:
             rows = connection.exec_driver_sql(
                 "SELECT c.id,c.session_id,c.purpose,c.granted,e.device_sequence "
                 "FROM guest_session_consent_receipts c "
                 "JOIN event_receipts e ON e.id=c.presentation_receipt_id "
                 "ORDER BY e.device_sequence"
             ).all()
@@ -649,20 +666,100 @@ def test_installed_startup_timeout_preserves_received_safety_proof(
     assert isinstance(acknowledgements[0], AckPayload) and acknowledgements[0].accepted
     coordinator = state.containers[0].turn_coordinator
     tracker = state.containers[0].core.operations
     assert coordinator.state.value == "idle"
     assert coordinator.safety_blocked_record is None
     assert tracker._fault is None
     assert not tracker._entries and not tracker._turns and not tracker._waiters
     assert not clock.waiters
 
 
+def test_installed_eof_cleanup_survives_supervisor_reader_cancellation(
+    installed_offline_ptt: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    state = installed_offline_ptt
+    reader_entered_cleanup = asyncio.Event()
+    process_close_started = asyncio.Event()
+    release_edge_close = asyncio.Event()
+    edge_ack_accepted = False
+    reader_was_cancelled = False
+    original_fail_closed = SshPttBridge._fail_closed
+    original_process_close = InMemoryPttProcess.close
+    original_edge_close = _BoundaryEdgeTransport.close
+    original_teardown = CorePttSessionSupervisor._teardown
+    original_dispatch = ReachyPttSession._dispatch_core_frame
+
+    async def observe_reader_cleanup(bridge: Any, *args: Any, **kwargs: Any) -> None:
+        nonlocal reader_was_cancelled
+        task = asyncio.current_task()
+        is_reader = task is not None and task.get_name() == "core-ptt-reader"
+        if is_reader:
+            reader_entered_cleanup.set()
+        try:
+            await original_fail_closed(bridge, *args, **kwargs)
+        finally:
+            if is_reader and task is not None and task.cancelling():
+                reader_was_cancelled = True
+
+    async def observe_process_close(process: Any) -> None:
+        process_close_started.set()
+        await original_process_close(process)
+
+    async def hold_edge_after_eof(transport: Any) -> None:
+        await original_edge_close(transport)
+        await asyncio.wait_for(release_edge_close.wait(), timeout=2)
+
+    async def teardown_after_reader_cleanup(supervisor: Any) -> bool:
+        await asyncio.wait_for(reader_entered_cleanup.wait(), timeout=2)
+        await asyncio.wait_for(process_close_started.wait(), timeout=2)
+        # Both actual EOF cleanup and actual supervisor teardown have reached the
+        # contested boundary. Release on the next callback; no deadline expires.
+        asyncio.get_running_loop().call_soon(release_edge_close.set)
+        return await original_teardown(supervisor)
+
+    async def observe_ack(edge: Any, frame: Any) -> None:
+        nonlocal edge_ack_accepted
+        await original_dispatch(edge, frame)
+        if edge._ack_received.is_set() and edge._ack_accepted:
+            edge_ack_accepted = True
+
+    monkeypatch.setattr(SshPttBridge, "_fail_closed", observe_reader_cleanup)
+    monkeypatch.setattr(InMemoryPttProcess, "close", observe_process_close)
+    monkeypatch.setattr(_BoundaryEdgeTransport, "close", hold_edge_after_eof)
+    monkeypatch.setattr(CorePttSessionSupervisor, "_teardown", teardown_after_reader_cleanup)
+    monkeypatch.setattr(ReachyPttSession, "_dispatch_core_frame", observe_ack)
+
+    outcomes = _rehearse_installed_guest_turn(state)
+    assert outcomes == [PttSessionOutcome.COMPLETED]
+    assert edge_ack_accepted and reader_was_cancelled
+    boundary = state.boundary
+    assert boundary.edge_outcomes == [PttSessionOutcome.COMPLETED]
+    assert all(task.done() and not task.cancelled() for task in boundary.edge_tasks)
+    assert len(boundary.processes) == 1 and boundary.processes[0].close_calls == 1
+    bridge = boundary.bridges[0]
+    assert bridge.final_outcome is PttSessionOutcome.COMPLETED
+    assert bridge.final_safety_receipt is not None and bridge.final_safety_receipt.is_complete()
+    assert (
+        sum(
+            isinstance(frame, ControlFrame) and frame.control.kind is ControlKind.SAFETY_ACK
+            for frame in boundary.processes[0].core_frames
+        )
+        == 1
+    )
+    coordinator = state.containers[0].turn_coordinator
+    tracker = state.containers[0].core.operations
+    assert coordinator.state.value == "idle" and coordinator.safety_blocked_record is None
+    assert tracker._fault is None
+    assert not tracker._entries and not tracker._turns and not tracker._waiters
+
+
 def _rehearse_installed_guest_turn(state: Any) -> list[PttSessionOutcome]:
     assert live_cloud_talk_gate_available() is True
     dependencies = production_live_cloud_dependencies()
 
     async def rehearse() -> list[PttSessionOutcome]:
         primary: BaseException | None = None
         preexisting_tasks = asyncio.all_tasks()
         try:
             outcomes = await run_live_cloud_reachy_managed(
                 dependencies,
@@ -674,20 +771,22 @@ def _rehearse_installed_guest_turn(state: Any) -> list[PttSessionOutcome]:
             assert state.background_tasks and all(task.done() for task in state.background_tasks)
             assert all(
                 task.cancelled() or task.exception() is None for task in state.background_tasks
             )
             assert all(task.done() for task in state.boundary.edge_tasks)
             assert all(process.closed for process in state.boundary.processes)
             assert all(source.closed for source in state.boundary.inputs)
             assert all(access.uow_factory._closed for access in state.accesses)
             assert all(transport.closed for transport in state.transports)
             assert all(client.is_closed() for client in state.clients)
+            assert state.executions
+            assert all(execution.require_closed().complete for execution in state.executions)
             for container in state.containers:
                 with pytest.raises(RuntimeError, match="core_process_lease_not_held"):
                     container.core_process_lease.require_held()
             assert _registry_snapshot(state.database) is None
             assert not (asyncio.all_tasks() - preexisting_tasks)
             return outcomes
         except BaseException as error:
             primary = error
             # Closed codes/counts only, captured before failure-only fallback
             # cleanup mutates owners. No transcript, PCM, keys or exception args.
@@ -707,20 +806,39 @@ def _rehearse_installed_guest_turn(state: Any) -> list[PttSessionOutcome]:
                 )
             primary.add_note(
                 repr(
                     {
                         "offline_ptt_lifecycle": state.lifecycle_trace,
                         "offline_ptt_controls": state.control_trace,
                         "offline_ptt_edge_outcomes": [
                             outcome.value for outcome in state.boundary.edge_outcomes
                         ],
                         "offline_ptt_owner_states": snapshots,
+                        "offline_ptt_bridge_states": [
+                            {
+                                "closed": bridge._closed,
+                                "outcome": None
+                                if bridge.final_outcome is None
+                                else bridge.final_outcome.value,
+                                "receipt_complete": bridge.final_safety_receipt is not None
+                                and bridge.final_safety_receipt.is_complete(),
+                            }
+                            for bridge in state.boundary.bridges
+                        ],
+                        "offline_ptt_edge_task_states": [
+                            {
+                                "done": task.done(),
+                                "cancelled": task.cancelled(),
+                                "cancelling": task.cancelling(),
+                            }
+                            for task in state.boundary.edge_tasks
+                        ],
                     }
                 )
             )
             raise
         finally:
             # Fallback cleanup is failure-only and follows the observations above.
             # Preserve the first failure if an additional cleanup operation fails.
             if primary is not None:
 
                 async def attempt_cleanup(operation: Any) -> None:

## tests/unit/poc/test_ssh_ptt.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_ssh_ptt.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_ssh_ptt.py
index e46d15d..36eec83 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_ssh_ptt.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_ssh_ptt.py
@@ -1,13 +1,14 @@
 from __future__ import annotations
 
 import asyncio
+import inspect
 import os
 import signal
 from pathlib import Path
 from uuid import UUID
 
 import pytest
 from tuntun_contracts.poc.framing import (
     PREFIX,
     ControlFrame,
     FrameDecoder,
@@ -17,27 +18,37 @@ from tuntun_contracts.poc.framing import (
     PttInputMode,
     PttSafetyReceipt,
     PttSessionOutcome,
     encode_control_frame,
 )
 from tuntun_core.adapters.reachy.commissioning import (
     ReachyA05CommissioningRepository,
     ReachyA05CommissioningStateV1,
     ReachyA05StateStatus,
 )
+from tuntun_core.adapters.reachy.production_ptt import (
+    ReachyLivePttSafetyAuthority,
+    ReachyLivePttSafetyError,
+)
 from tuntun_core.adapters.reachy.ssh_forced import (
     SshBridgeError,
     SshBridgeErrorCode,
     SshDispatcherResponse,
 )
 from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge, SshPttBridgeError
+from tuntun_core.services.poc.deadlines import DeadlineGuard
 from tuntun_core.services.poc.ports import PttSendCommit
+from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    PrivacyOperationTracker,
+)
 
 from tests.fixtures.reachy_a05_commissioning import (
     private_repository,
     publish_state_with_status,
     valid_expectation,
 )
 
 OPERATION_ID = UUID("51000000-0000-4000-8000-000000000001")
 TURN_ID = UUID("52000000-0000-4000-8000-000000000001")
 
@@ -960,26 +971,614 @@ async def test_ptt_bridge_close_failure_cannot_later_look_successful(
         repository,
         turn_id=TURN_ID,
         input_mode=PttInputMode.REACHY_LOCAL,
         operation_id=OPERATION_ID,
         expectation=valid_expectation(state),
         process_factory=factory,
     )
 
     with pytest.raises(SshPttBridgeError):
         await bridge.close(reason=PttErrorReason.TURN_CANCELLED)
-    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)
+    with pytest.raises(SshPttBridgeError):
+        await bridge.close(reason=PttErrorReason.TURN_CANCELLED)
 
     assert signals == [signal.SIGTERM, signal.SIGKILL]
     assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
 
 
+class _HeldCloseProcess(_SyntheticBridgeProcess):
+    def __init__(self, *, close_error: BaseException | None = None) -> None:
+        super().__init__(
+            [
+                encode_control_frame(
+                    sequence=0,
+                    control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+                )
+            ]
+        )
+        self.close_entered = asyncio.Event()
+        self.close_release = asyncio.Event()
+        self.close_cancelled = False
+        self.close_error = close_error
+
+    async def close(self) -> None:
+        self.close_calls += 1
+        self.close_entered.set()
+        try:
+            await self.close_release.wait()
+        except asyncio.CancelledError:
+            self.close_cancelled = True
+            raise
+        if self.close_error is not None:
+            raise self.close_error
+
+
+async def _completed_bridge(process: _SyntheticBridgeProcess) -> SshPttBridge:
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+    await bridge.send(
+        encode_control_frame(
+            sequence=0,
+            control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
+        )
+    )
+    await bridge.receive(65_536)
+    await bridge.send(
+        encode_control_frame(
+            sequence=1,
+            control=PttControl.safety_ack(TURN_ID, accepted=True),
+        )
+    )
+    assert bridge.final_outcome is PttSessionOutcome.COMPLETED
+    return bridge
+
+
+async def _event_loop_turn() -> None:
+    reached = asyncio.Event()
+    asyncio.get_running_loop().call_soon(reached.set)
+    await reached.wait()
+
+
+@pytest.mark.asyncio
+async def test_shared_cleanup_eof_and_explicit_close_join_through_reader_cancellation() -> None:
+    process = _HeldCloseProcess()
+    bridge = await _completed_bridge(process)
+    reader = asyncio.create_task(bridge.receive(65_536))
+    await process.close_entered.wait()
+    closer = asyncio.create_task(bridge.close())
+    try:
+        await _event_loop_turn()
+        assert not closer.done(), "explicit close returned before EOF cleanup settled"
+        reader.cancel("first-reader-cancel")
+        await _event_loop_turn()
+        reader.cancel("second-reader-cancel")
+        await _event_loop_turn()
+        assert not reader.done(), "cancelled reader released live cleanup ownership"
+        assert not closer.done()
+        assert not process.close_cancelled
+        assert process.close_calls == 1
+    finally:
+        process.close_release.set()
+        results = await asyncio.gather(reader, closer, return_exceptions=True)
+    assert isinstance(results[0], asyncio.CancelledError)
+    assert results[1] is None
+    assert bridge.final_outcome is PttSessionOutcome.COMPLETED
+    assert len(_accepted_safety_acks(process.writes)) == 1
+
+
+@pytest.mark.asyncio
+async def test_shared_cleanup_two_cancelled_waiters_keep_first_cancellation_and_late_failure() -> (
+    None
+):
+    process = _HeldCloseProcess(close_error=RuntimeError("private process detail"))
+    bridge = await _completed_bridge(process)
+    first = asyncio.create_task(bridge.close())
+    await process.close_entered.wait()
+    second = asyncio.create_task(bridge.close())
+    try:
+        await _event_loop_turn()
+        for task in (first, second):
+            task.cancel("first cancellation")
+        await _event_loop_turn()
+        for task in (first, second):
+            task.cancel("later cancellation")
+        await _event_loop_turn()
+        assert not first.done()
+        assert not second.done()
+        assert not process.close_cancelled
+    finally:
+        process.close_release.set()
+        for task in (first, second):
+            with pytest.raises(asyncio.CancelledError) as caught:
+                await task
+            assert caught.value.args == ("first cancellation",)
+    with pytest.raises(SshPttBridgeError, match="^ssh-ptt-bridge-rejected$"):
+        await bridge.close()
+    assert process.close_calls == 1
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("cancel_before_release", (False, True))
+async def test_shared_cleanup_completion_cancellation_tie(cancel_before_release: bool) -> None:
+    process = _HeldCloseProcess()
+    bridge = await _completed_bridge(process)
+    closer = asyncio.create_task(bridge.close())
+    await process.close_entered.wait()
+    if cancel_before_release:
+        closer.cancel("completion tie")
+        process.close_release.set()
+    else:
+        process.close_release.set()
+        closer.cancel("completion tie")
+    with pytest.raises(asyncio.CancelledError) as caught:
+        await closer
+    assert caught.value.args == ("completion tie",)
+    await bridge.close()
+    assert not process.close_cancelled
+    assert process.close_calls == 1
+    assert bridge.final_outcome is PttSessionOutcome.COMPLETED
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("prestart_cancel", (False, True))
+async def test_shared_cleanup_setup_failure_uses_one_shared_failed_fallback(
+    prestart_cancel: bool,
+) -> None:
+    process = _HeldCloseProcess()
+    bridge = await _completed_bridge(process)
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+    factory_calls = 0
+
+    def factory(loop, coroutine, **kwargs):
+        nonlocal factory_calls
+        factory_calls += 1
+        loop.set_task_factory(original_factory)
+        if not prestart_cancel:
+            raise RuntimeError("private factory detail")
+        task = asyncio.Task(coroutine, loop=loop, **kwargs)
+        task.cancel()
+        return task
+
+    async def close_with_factory() -> None:
+        loop.set_task_factory(factory)
+        try:
+            await bridge.close()
+        finally:
+            loop.set_task_factory(original_factory)
+
+    closer = asyncio.create_task(close_with_factory())
+    await process.close_entered.wait()
+    loop.set_task_factory(original_factory)
+    observer = asyncio.create_task(bridge.close())
+    try:
+        await _event_loop_turn()
+        assert factory_calls == 1, "bridge did not acquire its shared owner"
+        assert not observer.done(), "fallback observer skipped unsettled cleanup"
+    finally:
+        process.close_release.set()
+        results = await asyncio.gather(closer, observer, return_exceptions=True)
+        loop.set_task_factory(original_factory)
+    assert all(isinstance(result, SshPttBridgeError) for result in results)
+    with pytest.raises(SshPttBridgeError):
+        await bridge.close()
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.close_calls == 1
+
+
+@pytest.mark.parametrize("scalar", (SystemExit, KeyboardInterrupt))
+def test_shared_cleanup_scalar_is_contained_by_actual_safety_authority(scalar) -> None:
+    async def scenario() -> None:
+        process = _SyntheticBridgeProcess(
+            [
+                encode_control_frame(
+                    sequence=0,
+                    control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+                )
+            ],
+            ack_error=scalar("private cleanup detail"),
+        )
+        bridge = SshPttBridge(
+            process=process,  # type: ignore[arg-type]
+            turn_id=TURN_ID,
+            input_mode=PttInputMode.REACHY_LOCAL,
+            expected_generation=3,
+        )
+        authority = ReachyLivePttSafetyAuthority()
+        # Both stop and binding release must see the cached failure through the
+        # authority's actual raw close Task, without terminating this event loop.
+        with pytest.raises(ReachyLivePttSafetyError):
+            async with authority.bind(turn_id=TURN_ID, bridge=bridge):
+                with pytest.raises(ReachyLivePttSafetyError):
+                    await authority.stop_all(TURN_ID)
+        with pytest.raises(SshPttBridgeError, match="^ssh-ptt-bridge-rejected$"):
+            await bridge.close()
+        assert process.close_calls == 1
+        assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+
+    try:
+        asyncio.run(scenario())
+    except (SystemExit, KeyboardInterrupt):
+        pytest.fail("internal cleanup scalar escaped the actual authority close Task")
+
+
+@pytest.mark.asyncio
+async def test_shared_cleanup_retained_parent_keeps_sealed_drain_pending() -> None:
+    class Clock:
+        def now(self) -> float:
+            return asyncio.get_running_loop().time()
+
+        async def sleep_until(self, deadline: float) -> None:
+            await asyncio.sleep(max(0, deadline - self.now()))
+
+    process = _HeldCloseProcess()
+    bridge = await _completed_bridge(process)
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=OPERATION_ID, turn_id=TURN_ID, permit=None)
+    lease = tracker.enter(binding)
+    guard = DeadlineGuard(Clock(), operation_attachments=lease.attachments)
+    parent = guard._create_attached_task(bridge.close())
+    await process.close_entered.wait()
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    try:
+        parent.cancel("outer close deadline")
+        await _event_loop_turn()
+        await _event_loop_turn()
+        assert not parent.done(), "retained parent lost its nested cleanup owner"
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+        assert not process.close_cancelled
+    finally:
+        process.close_release.set()
+        await asyncio.gather(parent, return_exceptions=True)
+    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+    tracker.retire_turn(binding)
+    assert tracker._fault is None
+    assert not tracker._entries
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_shared_cleanup_replay_reaches_actual_source_close_fault_callback() -> None:
+    process = _HeldCloseProcess(close_error=RuntimeError("private process detail"))
+    process.close_release.set()
+    bridge = await _completed_bridge(process)
+    with pytest.raises(SshPttBridgeError):
+        await bridge.receive(65_536)
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(household_id=OPERATION_ID, turn_id=TURN_ID, permit=None)
+    lease = tracker.enter(binding)
+    # Exercise the actual completion-ticket callback independently of the full
+    # supervisor's turn startup; its only required state is the exact attachment.
+    supervisor = object.__new__(CorePttSessionSupervisor)
+    supervisor._operation_attachments = lease.attachments
+    parent = asyncio.create_task(bridge.close())
+    lease.attachments.retain(parent)
+    supervisor._register_source_close(parent)
+    drain = tracker.seal_turn(binding)
+    lease.finish_body()
+    await asyncio.gather(parent, return_exceptions=True)
+    await _event_loop_turn()
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        drain.require_drained()
+    assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("eager", (False, True))
+async def test_shared_cleanup_trusts_terminal_state_including_eager_factory(eager: bool) -> None:
+    process = _HeldCloseProcess()
+    bridge = await _completed_bridge(process)
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+    owner_tasks = []
+
+    class EarlyAwaitTask(asyncio.Task):
+        def __await__(self):
+            raise AssertionError("owner __await__ must not substitute terminal proof")
+
+    def factory(loop, coroutine, **kwargs):
+        task = EarlyAwaitTask(coroutine, loop=loop, eager_start=eager, **kwargs)
+        owner_tasks.append(task)
+        return task
+
+    async def close_with_factory() -> None:
+        loop.set_task_factory(factory)
+        try:
+            await bridge.close()
+        finally:
+            loop.set_task_factory(original_factory)
+
+    closer = asyncio.create_task(close_with_factory())
+    await process.close_entered.wait()
+    loop.set_task_factory(original_factory)
+    try:
+        assert len(owner_tasks) == 1
+        assert not asyncio.Future.done(owner_tasks[0])
+        assert not closer.done()
+    finally:
+        process.close_release.set()
+        await closer
+        loop.set_task_factory(original_factory)
+    assert asyncio.Future.done(owner_tasks[0])
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_shared_cleanup_internal_owner_cancellation_is_cached_failure() -> None:
+    process = _HeldCloseProcess()
+    bridge = await _completed_bridge(process)
+    closer = asyncio.create_task(bridge.close())
+    await process.close_entered.wait()
+    assert bridge._cleanup is not None
+    assert bridge._cleanup.owner is not None
+    bridge._cleanup.owner.cancel("internal cleanup cancellation")
+    with pytest.raises(asyncio.CancelledError) as first:
+        await closer
+    with pytest.raises(asyncio.CancelledError) as replay:
+        await bridge.close()
+    assert first.value is replay.value
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_shared_cleanup_interrupted_fallback_settles_as_failed_for_observers() -> None:
+    process = _HeldCloseProcess()
+    bridge = await _completed_bridge(process)
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+
+    def factory(loop, coroutine, **kwargs):
+        loop.set_task_factory(original_factory)
+        raise RuntimeError("private setup detail")
+
+    async def close_with_factory() -> None:
+        loop.set_task_factory(factory)
+        try:
+            await bridge.close()
+        finally:
+            loop.set_task_factory(original_factory)
+
+    closer = asyncio.create_task(close_with_factory())
+    await process.close_entered.wait()
+    observer = asyncio.create_task(bridge.close())
+    try:
+        await _event_loop_turn()
+        assert not observer.done()
+        closer.cancel("fallback interrupted")
+        with pytest.raises(asyncio.CancelledError) as caught:
+            await closer
+        assert caught.value.args == ("fallback interrupted",)
+        with pytest.raises(SshPttBridgeError):
+            await observer
+    finally:
+        process.close_release.set()
+        await asyncio.gather(closer, observer, return_exceptions=True)
+        loop.set_task_factory(original_factory)
+    with pytest.raises(SshPttBridgeError):
+        await bridge.close()
+    assert process.close_cancelled
+    assert process.close_calls == 1
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+
+
+@pytest.mark.asyncio
+async def test_shared_cleanup_primary_error_survives_cancellation_and_hostile_note() -> None:
+    class PrimaryError(Exception):
+        def add_note(self, _note: str) -> None:
+            raise AssertionError("overridden annotation hook must not run")
+
+    primary = PrimaryError("caller-owned detail")
+    process = _HeldCloseProcess(close_error=RuntimeError("cleanup detail"))
+    bridge = await _completed_bridge(process)
+
+    async def failing_caller() -> None:
+        try:
+            raise primary
+        except PrimaryError:
+            await bridge._fail_closed(PttErrorReason.PROTOCOL_REJECTED, primary_error=primary)
+            raise
+
+    caller = asyncio.create_task(failing_caller())
+    await process.close_entered.wait()
+    try:
+        caller.cancel("secondary caller cancellation")
+        await _event_loop_turn()
+        assert not caller.done()
+        assert not process.close_cancelled
+    finally:
+        process.close_release.set()
+        result = (await asyncio.gather(caller, return_exceptions=True))[0]
+    assert result is primary
+    assert primary.__notes__ == ["additional PTT cleanup failure"]
+    assert process.close_calls == 1
+    with pytest.raises(SshPttBridgeError):
+        await bridge.close()
+
+
+@pytest.mark.asyncio
+async def test_shared_cleanup_rejected_eager_factory_does_not_close_live_coroutine() -> None:
+    process = _HeldCloseProcess()
+    bridge = await _completed_bridge(process)
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+    rejected_tasks = []
+
+    def factory(loop, coroutine, **kwargs):
+        loop.set_task_factory(original_factory)
+        rejected_tasks.append(asyncio.Task(coroutine, loop=loop, eager_start=True, **kwargs))
+        raise RuntimeError("rejected after eager start")
+
+    async def close_with_factory() -> None:
+        loop.set_task_factory(factory)
+        try:
+            await bridge.close()
+        finally:
+            loop.set_task_factory(original_factory)
+
+    closer = asyncio.create_task(close_with_factory())
+    await process.close_entered.wait()
+    try:
+        assert len(rejected_tasks) == 1
+        rejected = rejected_tasks[0]
+        assert rejected.done() or inspect.getcoroutinestate(rejected.get_coro()) != "CORO_CLOSED"
+    finally:
+        process.close_release.set()
+        await asyncio.gather(closer, return_exceptions=True)
+        for task in rejected_tasks:
+            if not task.done():
+                task.cancel()
+        rejected_results = await asyncio.gather(*rejected_tasks, return_exceptions=True)
+        loop.set_task_factory(original_factory)
+    assert not any(isinstance(result, BaseException) for result in rejected_results)
+    assert process.close_calls == 1
+    with pytest.raises(SshPttBridgeError):
+        await bridge.close()
+
+
+@pytest.mark.asyncio
+async def test_shared_cleanup_eager_owner_cancelled_at_start_gate_uses_failed_fallback() -> None:
+    process = _HeldCloseProcess()
+    process.close_release.set()
+    bridge = await _completed_bridge(process)
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+    owner_tasks = []
+
+    def factory(loop, coroutine, **kwargs):
+        loop.set_task_factory(original_factory)
+        task = asyncio.Task(coroutine, loop=loop, eager_start=True, **kwargs)
+        owner_tasks.append(task)
+        task.cancel()
+        return task
+
+    loop.set_task_factory(factory)
+    try:
+        with pytest.raises(SshPttBridgeError):
+            await bridge.close()
+    finally:
+        loop.set_task_factory(original_factory)
+        await asyncio.gather(*owner_tasks, return_exceptions=True)
+    assert len(owner_tasks) == 1
+    assert process.close_calls == 1
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("reject_factory", (False, True))
+async def test_shared_cleanup_rejects_owner_and_fallback_self_join(reject_factory: bool) -> None:
+    class ReentrantProcess(_HeldCloseProcess):
+        async def close(self) -> None:
+            self.close_calls += 1
+            self.close_entered.set()
+            await bridge.close()
+
+    process = ReentrantProcess()
+    bridge = await _completed_bridge(process)
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+
+    def factory(loop, coroutine, **kwargs):
+        loop.set_task_factory(original_factory)
+        raise RuntimeError("private setup detail")
+
+    async def close_with_factory() -> None:
+        if reject_factory:
+            loop.set_task_factory(factory)
+        try:
+            await bridge.close()
+        finally:
+            loop.set_task_factory(original_factory)
+
+    closer = asyncio.create_task(close_with_factory())
+    await process.close_entered.wait()
+    try:
+        for _ in range(4):
+            await _event_loop_turn()
+        assert closer.done(), "cleanup driver recursively joined its own settlement"
+        with pytest.raises(SshPttBridgeError):
+            await closer
+    finally:
+        if not closer.done() and bridge._cleanup is not None:
+            # Failed RED teardown only: a self-join cannot be unwound by caller
+            # cancellation because the production join deliberately resists it.
+            bridge._cleanup.settlement.cancel()
+        closer.cancel()
+        await asyncio.gather(closer, return_exceptions=True)
+        loop.set_task_factory(original_factory)
+    assert process.close_calls == 1
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("prestart_cancel", (False, True))
+async def test_shared_cleanup_failed_setup_still_attempts_protocol_before_process_close(
+    prestart_cancel: bool,
+) -> None:
+    process = _HeldCloseProcess()
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+    factory_calls = 0
+
+    def factory(loop, coroutine, **kwargs):
+        nonlocal factory_calls
+        factory_calls += 1
+        loop.set_task_factory(original_factory)
+        if not prestart_cancel:
+            raise RuntimeError("private setup detail")
+        task = asyncio.Task(coroutine, loop=loop, eager_start=True, **kwargs)
+        task.cancel()
+        return task
+
+    async def close_with_factory() -> None:
+        loop.set_task_factory(factory)
+        try:
+            await bridge.close()
+        finally:
+            loop.set_task_factory(original_factory)
+
+    closer = asyncio.create_task(close_with_factory())
+    await process.close_entered.wait()
+    observer = asyncio.create_task(bridge.close())
+    try:
+        await _event_loop_turn()
+        assert [_decode_control_frame(raw).control.kind.value for raw in process.writes] == [
+            "abort",
+            "safety_ack",
+        ]
+        assert bridge.final_safety_receipt == _complete_receipt()
+        assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+        assert not observer.done()
+    finally:
+        process.close_release.set()
+        results = await asyncio.gather(closer, observer, return_exceptions=True)
+        loop.set_task_factory(original_factory)
+    assert all(isinstance(result, SshPttBridgeError) for result in results)
+    assert factory_calls == 1
+    assert process.close_calls == 1
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+
+
 @pytest.mark.asyncio
 async def test_ptt_bridge_negative_or_missing_receipt_fails_closed(
     tmp_path: Path,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     incomplete = _complete_receipt().model_copy(update={"motion_stopped": False})
     receipt = encode_control_frame(
         sequence=0,
         control=PttControl.safety_receipt(TURN_ID, incomplete),
     )

## docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md
index e69de29..bc006b4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md
@@ -0,0 +1,359 @@
+# Connected PTT operation lifetime
+
+## Scope and decision
+
+Internal ownership/correctness work under the user's standing small-design
+approval. Connect the existing passive operation tracker to actual PTT factory,
+execution, provider transport close, both DeadlineGuards and retained cleanup.
+Accept only the connected production path, not an unused registry extension.
+
+No Git writes, installs, dependencies, network/listener/browser/SSH/VPN/Reachy/
+provider calls, installed DB/Keychain/credentials, recording or commissioning.
+Existing offline tools and private synthetic boundaries only. Preserve all405
+captured dirty paths except assigned overlaps; prefix `ptt-operation-lifetime`.
+Full Phase1, search handoff/router work and global privacy sweep remain open.
+
+Options considered:
+
+1. Keep one exact same-task execution lease through resource close, attach real
+   descendant work and reserved completion processors; existing coordinator owns
+   cancellation. Selected: covers preparation and late work without self-joining
+   the outer session finalizer.
+2. Register the entire caller/finalizer Task as coordinator work. Rejected: that
+   task awaits session cancellation, creating a join cycle.
+3. Infer completion from quarantine size, relay/shield completion or another loop
+   tick. Rejected: these do not prove actual Future completion or late PCM wipe.
+
+## Passive retained-work contract
+
+Extend `services/privacy/operation_lifetime.py`; keep the registry passive. It
+must not create/cancel work, consume results, run async cleanup or reopen privacy.
+Keep exact authority/permit/turn identities, affinity and lexical stream behavior.
+
+```python
+lease.attachments  # one opaque OperationAttachments capability for this entry
+attachments.retain(future, *, completion=False) -> CompletionTicket | None
+attachments.coverage_failed(*, code: CoverageFaultCode) -> None
+ticket.finish(process: Callable[[OperationAttachments], None]) -> None
+lease.finish_body()  # closes body, not any remaining attached work
+```
+
+No public retained-owner handle: consumers need no operation on such a handle.
+Only genuine asyncio.Future/Task instances on the bound loop can be retained.
+Use base Future descriptors for loop/done/callbacks, identity integer keys and
+strong `is`-checked references; never Future hashing/equality/subclass overrides.
+Keep body-open state separate from entry lifetime. Body finish unbinds the task;
+remove the entry only after body closed and all retained records discharged.
+Suspend/resume remains legal only for an open body. Finished body cannot resume.
+
+Every retain checks actual authority: currently bound body Task, a genuinely
+unfinished retained Task of this entry, or the distinct short-lived capability
+passed to a running ticket processor. Possessing the ordinary capability or a
+copied ContextVar is not authority. A plain Future authorizes descendants only
+through its reserved processor. A live admitted child may attach cleanup after
+seal/body finish without rechecking new-work admission. Never revive a removed
+entry or use a completed Task as a live parent. Include live retained Tasks in
+self-join checks; do not bind the outer finalizer because it once ran a body.
+
+Retain duplicates share one identity record. `completion=True` reserves a new,
+distinct ticket atomically before completion callback installation; one consumer
+cannot discharge another's processing. A record is released only after trusted
+Future completion and every ticket has finished. Already-done input follows the
+same rule. No delayed-tick assumption. Reclaim terminal records/tickets immediately
+when conditions hold; stale tickets/capabilities cannot mutate a reused record.
+
+`ticket.finish` requires the original Future truly done, an exact pending ticket
+and correct loop/thread. It invokes the synchronous processor with a new scoped
+capability, invalidates that capability on exit, then removes the ticket only on
+successful None return. Processor attaches any real async child before returning.
+Exception or awaitable/non-None return faults coverage; never count it completed.
+Repeated ticket use rejects without running the processor twice. The registry
+does not close returned coroutines or consume returned Futures to hide misuse.
+
+Add constructor capacities `max_retained_records=128` per entry and
+`max_pending_completion_tickets=8` per record, exact ints in1..128 and1..8.
+Existing turn/operation/waiter bounds1/16/4 remain. These are conservative live
+thresholds, not proven maxima: repeated accepted cleanup controls can burst new
+Tasks. More than128 cumulative frame/heartbeat tasks is ordinary and must not
+exhaust capacity after genuine completion. Duplicate record admission works when
+record capacity is full; distinct tickets still obey ticket capacity.
+
+Add closed codes RETAINED_CAPACITY, ATTACHMENT_FAILED, COMPLETION_PROCESSING_FAILED,
+and CLEANUP_REQUEST_FAILED. Registration failure uses CALLBACK_REGISTRATION;
+unproven transport/data teardown uses SOURCE_CLOSE_UNPROVEN. Invalid retain,
+capacity/registration/processing failure latches the existing bounded sticky fault
+before raising; never evict work or roll back into healthy empty coverage. Even
+after a fault, existing owners may retain/complete cleanup within capacity; new
+lexical admission and all drain qualification stay denied. Wrong-thread/loop
+calls reject before mutation; they cannot mutate the owner loop's fault state.
+
+## Guard attachment and task-start ordering
+
+`DeadlineGuard(clock, *, operation_attachments=None)` preserves explicit legacy
+behavior when None. Production pipeline and supervisor receive the same exact
+capability, including native-authority-None production composition.
+
+For incoming Future arguments to run/cancel-one/cancel-many, attach the substantive
+original Future after self-owner rejection and before the first await, including
+invalid deadline/clock/discard exits. A relay or shield is never a substitute.
+Private notification Futures, startup gates and registry waiters are not resources
+and must not become independent retention obligations.
+
+Add private guard helpers `_create_attached_task(coroutine, *, name=None,
+before_start=None, on_unstarted=None)` and
+`_ensure_attached_future(operation, *, before_start=None)`.
+They delegate to the matching private functions in `services/poc/operation_tasks.py`,
+which take the additional keyword `operation_attachments`. The execution phase
+uses that same private task primitive without constructing an unrelated clock.
+The former returns the genuine Task; the latter preserves genuine Future identity.
+`before_start` is a synchronous callback registering actual completion processing.
+In tracked mode gate coroutine execution on one initially pending private Future,
+call the configured current-loop task factory once, retain the returned real owner,
+install required processing callbacks/tickets, then release the gate. After genuine
+Future passthrough and awaitable normalization, tracked ensure uses create_task
+for its native gated wrapper: this avoids ensure_future's RuntimeError handler
+closing an already-started wrapper before local failure handling can run.
+Use this on every real explicit creation site in guards/supervisor/shared close
+helpers. This supports default, custom non-eager and eager task factories without
+rejecting all custom factories, bypassing them or retrying their side effects.
+Preserve original validation for non-awaitables. No-registry mode uses raw paths.
+An explicit synchronous `on_unstarted` hook opts task creation into once-only
+nested-original disposal even without a registry. Tracked disposal runs inside
+the existing reserved completion ticket; creation rejection disposes synchronously.
+Close only locally owned native coroutines still unstarted, never borrowed running
+ones. Hook failure faults unproved closure without replacing an earlier primary
+error/cancellation. Normal cleanup that could not start remains unproved even if
+the nested coroutine was disposed. No-hook legacy mode keeps its raw factory path.
+
+Attachment failures fault coverage but do not suppress ordinary existing cleanup
+or quarantine registration. Release a successfully created gate after hook failure
+so the existing owner can perform its ordinary cleanup; never manufacture a proof.
+On task creation failure close only locally owned unstarted wrappers/coroutines,
+preserve original exception/cancellation identity and existing fallback policy.
+Cancel the private startup gate even when the factory raises after starting its
+wrapper. Never close that live wrapper directly; it must terminate through its
+gate/finally. If the factory started an owner without returning its identity,
+latch ATTACHMENT_FAILED rather than claiming healthy terminal coverage.
+Cancellation before gate startup cannot leak or accidentally execute an unstarted
+coroutine; retain the existing operation_started/discard semantics.
+
+Guard `_retain` always performs existing completion registration/passive marking/
+quarantine or id-keyed unhashable fallback even when privacy attachment fails.
+Reserve a ticket once per actual completion callback, not on every duplicate
+retain. Run record_completion's real bookkeeping in that processor; swallowed
+callback errors must also fault coverage. Guard cleanup/observer Tasks are retained
+so their later child attachments have actual authority. Do not put a guard's
+quarantine observer into that same quarantine merely because it is retained in
+the operation registry; that would self-join.
+
+Shared `voice_turn._await_untrusted` and `_close` are used by the live pipeline:
+attach actual accepted target, passive observer and close-capture Task. Preserve
+protected-task rejection, borrowed-Future non-cancellation, dedupe, error precedence
+and existing cleanup semantics. Future-returning timer/close operations must retain
+the actual returned Future before an observing wrapper can finish independently.
+
+## Execution phase and session cleanup registration
+
+Create `services/poc/ptt_execution.py` with `PttExecutionPhase` and an immutable
+`ExecutionCloseReport(complete, error, cancellation, seal_requested)`; error and
+cancellation are ephemeral existing-owner outcomes, never registry history.
+
+```python
+phase = PttExecutionPhase(tracker=tracker, binding=binding,
+                         register_cleanup=register_cleanup)
+phase.install_transport(transport.aclose)
+phase.ready()
+phase.begin_execution()
+phase.attachments
+phase.bind_supervisor(turn_id=turn_id, supervisor=supervisor)
+report = await phase.close_execution()
+report = phase.require_closed()  # finalizer only, no transport retry
+```
+
+Constructor enters the exact binding on the current Task and synchronously
+registers before any client allocation. The registrar is
+`Callable[[Callable[[float], None]], PttCleanupRegistration]`; factory binds its
+actual SessionManager and exact TurnBinding. Failed registration faults and closes
+the just-entered body before rethrowing. No alternate or UUID-only admission.
+States FACTORY -> READY -> RUNNING -> CLOSING -> CLOSED; factory/ready may close
+directly. Same actual Task/loop owns the factory return and execution/close;
+no suspend/resume handoff. ready/begin/bind/install are one-shot and reject foreign
+Task/repeated use without dropping ownership. Abandoned returned resource leaves
+the body open; creator Task exit triggers existing OWNER_EXIT_WITH_OPEN_BODY.
+Explicit close from READY is abandonment cleanup. No GC witness or silent expiry.
+
+`SessionManager.register_ptt_cleanup(binding, request)` forwards synchronously to
+the coordinator's single-slot identity-bound registration. Reject mismatched/
+sealed binding or occupied slot. `PttCleanupRegistration.dispose()` synchronously
+removes only that exact slot and returns its sealed bit; disposal is idempotent.
+Read-only registration binding/turn_id identify the exact registration to the
+phase. The installed SqlGuestVoiceSessions wrapper forwards registration only
+for its currently owned active durable turn to the same real SessionManager;
+terminal or foreign wrapper state must not gain another turn's registration.
+Coordinator seal marks the captured registration sealed without calling user code.
+In the existing cancellation barrier, deliver `request(loop.time())` only after
+the first Reachy stop attempt is confirmed started, before tracked cancellations.
+Delivery is once and synchronous; callback failure faults and leaves the barrier
+blocked while existing safety/join work still proceeds. No provider Future cancel
+or session release from this callback. Disposal is the race cutoff: requests after
+disposal cannot alter the closed phase. Dispose/finish-body has no await gap.
+
+Phase caches delivered request and its original timestamp until an initialized
+supervisor binds. Supervisor exposes task-free `request_operation_cleanup(*,
+turn_id, triggered_at)` to latch cancellation/output fence/interrupt while
+respecting stronger signals. It must not call current task-spawning `_set_signal`
+wholesale. Bind inside run's existing try after initialization and before first
+await; start required cleanup machinery, then check pending interrupt before
+normal handshake/capture/provider work. Keep async lane cleanup in existing owner.
+
+Pre-bind request is coverage, not guaranteed prompt interruption of bridge spawn.
+If startup exceeds existing operation-drain timeout, remain SAFETY_BLOCKED; later
+cleanup does not automatically retire/reopen. Do not extend any deadline.
+
+## Close, finalization and failure handling
+
+Actual factory enters phase after validated admission, before client construction;
+install the wrapped close method, pass attachments to pipeline, mark ready and
+return phase in `ReachyLiveVoiceTurn.execution`. Field defaults to None only for
+explicit untracked legacy fixtures/factories. Installed production must supply it.
+If a returned client cannot be wrapped/closed, latch SOURCE_CLOSE_UNPROVEN. An
+exception inside the client factory remains that factory's cleanup contract.
+The actual OpenAI transport receives the exact phase attachments at construction.
+If client.close returns a Future, retain/cache that original and observe trusted
+base-Future completion, not its overridable await protocol. Borrower cancellation
+must not cancel it or cause another client.close invocation. Mark transport closed
+only after genuine terminal success; explicit legacy None remains direct-await.
+
+Both actual callers begin execution immediately after accepting the returned turn,
+before clock checks, simulated bridge spawn, input or supervisor construction.
+Their outer finally closes execution in that SAME Task, always then performs
+existing finalization/bridge/safety-binding cleanup even if phase close fails.
+Aggregate errors/cancellation only after all existing cleanup attempts.
+The two callers share one private same-task close-report/outcome/error helper;
+it creates no Task and preserves legacy None-phase behavior. Diagnostic notes
+must be best-effort and cannot replace primary failure or skip later cleanup,
+including the factory's failure-path session cancellation.
+
+Phase close retains an actual gated transport-close Task, observes it despite
+repeated caller cancellation, and returns a report rather than raising terminal
+close/cancellation outcomes before other cleanup. Preserve the first cancellation
+object. Task creation failure closes the unstarted wrapper and attempts close in
+the same body; interrupted/unproven fallback faults, never silently proves close.
+No new task-factory bypass/retry. After terminal close attempt, synchronously
+dispose registration and finish body; retained descendants can keep drain pending.
+Failed close faults before body exit. Repeated close returns cached report without
+reopening transport. Programmer misuse still rejects; callers' finally must still
+attempt remaining cleanup. Finalizer requires CLOSED; never retain the separate
+session-finalizer/production cleanup Task as a child of this operation.
+
+Normal coordinator.finish also executes its barrier, so release registration/body
+before either finish or cancel. Session success needs original COMPLETED, proven
+close, no close error/cancellation and no sealed bit; otherwise use cancel. If a
+seal was observed before phase disposal, normalize a returned COMPLETED to
+CANCELLED in both callers. Never upgrade any other outcome. Finalizer retry may
+retry session release but never transport close. Legacy None-phase behavior stays.
+
+## Supervisor data and completion obligations
+
+All actual Task creation sites use guard gating/retention, including final teardown,
+cleanup, writer/reader/heartbeat, provider, waits/interrupts, send/latch, iterator,
+bridge/input/provider close and both quarantine observers. `_track` reserves a
+ticket before registering its settled callback; preserve ordinary task tracking
+on attachment failure. Timestamp processing and separate late-close processing
+each get their own ticket. Future completion alone cannot discharge these.
+
+Reserve a distinct provider-result disposal ticket before provider can execute or
+completion callbacks register. Keep ticket independent of `_provider_task` pointer.
+Normal success transfers playback to the still-open body (`self._playback`) before
+discharging the ticket. Error/late path wipes actual bytearray and clears owned
+pointers inside the reserved processor. Never wipe successful playback early or
+infer wipe from callback order. Callback registration/processor failure faults
+while leaving ordinary disposal ownership intact.
+
+Provider task creation occurs after capture ownership moved: on failure, close
+unstarted wrappers and clear the actual CapturedTurn synchronously, not just empty
+self._capture. Final teardown Task is retained before execution. If its creation
+fails, attempt actual teardown in the same body; abrupt/unproved teardown faults
+SOURCE_CLOSE_UNPROVEN even when provider transport close succeeds. Preserve
+ordinary cancellation/scalar-error precedence and content-free outward errors.
+
+## Shared bridge cleanup settlement (installed regression followup)
+
+The actual installed Event-gated diagnostic established that EOF makes the reader
+own bridge/process cleanup; the supervisor then cancels that reader while its
+explicit close returns early on `_closed`. Edge already accepted the final ACK.
+This is a concrete matching causal reproduction, not proof of the original failed
+run's exact interleaving. Preserve the accepted receipt/batch/decoder fixes.
+
+Selected internal fix: one cached bridge cleanup owner/result, with `_closed`
+remaining only the send/receive admission fence. Every `close` and `_fail_closed`
+joins the same terminal cleanup, including repeated waiter cancellation. A lock-only
+change still cancels the reader-owned cleanup; fixture-only shielding still leaves
+production bridge settlement false. Neither is sufficient. No fixture shielding,
+protocol/timeout change, tracker API or new authority is part of this repair.
+
+The first requester chooses reason and publishes startup state before work runs,
+including eager factories. The owner performs existing protocol cleanup and actual
+process close once, captures BaseException as benign private result and never
+awaits a caller. No lock held while joining. Every waiter observes trusted terminal
+state, remembers its first cancellation and restores it only after the owner ends.
+Waiter cancellation alone cannot poison a healthy cleanup; internal cleanup failure
+still makes CLEANUP_INCOMPLETE sticky. `_fail_closed` preserves its caller primary
+and existing send-commit/receive-error semantics; annotation uses base add_note
+best-effort. Internal non-cancellation failures, including scalar failures, map to
+content-free SshPttBridgeError at the public close boundary, so the actual safety
+authority's raw close Task cannot leak SystemExit/KeyboardInterrupt. Internal
+CancelledError remains a failure, not successful waiter cancellation.
+
+Cached exceptional cleanup is replayed to every later observer without retrying
+protocol/process close. This intentionally refines the old second-close no-raise
+test: a failure consumed by the reader must still reach the supervisor's existing
+source-close fault callback. Negative/missing receipt outcome semantics stay.
+
+Normal ownership is transitive: retained actual reader/dedicated bridge-close
+Tasks cannot finish before their nested cleanup owner. An outer observation
+deadline still returns unproved; cancelling the waiter leaves it retained until
+cleanup terminal. Late completion never reopens a blocked session. No detached
+work can outlive every waiter under this contract.
+
+Factory rejection or cancellation before the new owner starts disposes only
+unstarted local coroutines, caches setup failure and attempts one same-caller
+cleanup fallback. Concurrent callers join its benign settlement Future; publish
+terminal failure in finally even if fallback is interrupted. This fallback cannot
+claim cancellation isolation or proven terminal process cleanup. Its cached error
+must reach the source-close callback and deny healthy qualification. Do not retry
+the task factory or bypass it with direct Task construction. Reject self-join,
+including by the inline fallback driver. Immediate public setup-failure state
+must not make the private protocol cleanup short-circuit its required fallback
+ABORT/receipt/ACK attempt; the final public outcome remains incomplete throughout.
+
+Unit proof covers EOF and explicit-close races, repeated/tie cancellation, exactly
+one close, failed-close replay, factory/prestart fallback, internal scalar through
+actual safety authority, and existing malformed/sticky receipt cases. Root adds
+an installed SQL/actual Core+Edge regression gated by EOF/cleanup events, verifies
+ACK acceptance, uncancelled completed Edge, one ACK/process close, idle coordinator,
+healthy empty registry, and managed resource release before loop exit.
+
+## Acceptance matrix
+
+- [x] Real retained Future/Task, completed callback with blocked descendant,
+  tickets, already-done input, stale scope, duplicate/full capacity, turnover,
+  affinity, self-join and faults establish passive lifetime without cancellation.
+- [x] Both real guards and shared close helpers preserve original Future identity,
+  fallback quarantine and disposal under invalid deadline, cancellation, eager
+  startup, callback rejection, hook failure and tiny capacity.
+- [x] Actual supervisor normal transfer and late PCM wipe precede successful drain;
+  final-teardown/provider-task creation failures never erase data obligations.
+- [x] Both real callers/factory preserve exact phase/capability identity, preparation,
+  close and separate-finalizer order with native-enabled and authority-None paths.
+- [x] Coordinator Reachy-first request, normal finish, pre-bind timeout, final-ACK
+  race, stale disposal and callback failure preserve blocked/recovery semantics.
+- [x] Actual bridge shared cleanup joins through reader cancellation and exposes
+  cached failures; installed EOF/teardown ordering regression releases real owners.
+- [x] Real installed SQL/offline path plus all affected existing suites, statics,
+  independent task/final reviews, reviewed hashes and405path preservation pass.
+
+Self-review: all choices are internal ownership/failure behavior, not new consent,
+provider authority, timeout, public protocol, controller or installed activation.
+Registry, guard consumers, phase/session split and actual supervisor/caller wiring
+form one connected acceptance increment. Search/global worker coverage is separate.

## docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md
index e69de29..8227e71 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md
@@ -0,0 +1,410 @@
+# Connected PTT Operation Lifetime Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.
+
+**Goal:** Keep actual PTT preparation, execution, transport and retained cleanup
+visible until real terminal processing, before existing session reconciliation.
+
+**Architecture:** Extend the passive registry with owned descendants and explicit
+completion tickets. One same-task execution phase ends before the separate session
+finalizer; existing coordinator delivers a task-free Reachy-first cleanup request.
+Both real guards and every actual PTT producer use the same attachment capability.
+
+**Tech Stack:** Existing Python3.12/asyncio, SQLCipher/native synthetic fixtures,
+pytest, Ruff and strict mypy. No new dependencies.
+
+## Global Constraints
+
+- No Git writes, installs, dependencies, network/listener/browser/SSH/VPN/Reachy/provider calls, installed DB/Keychain/credentials, recording or commissioning.
+- Existing offline tools and private synthetic boundaries only; apply_patch for source/docs.
+- Preserve all405 captured dirty paths except assigned overlaps; prefix ptt-operation-lifetime.
+- Registry is passive: no work creation/cancellation, result consumption, transport/DB ownership, reset or privacy reopen.
+- Capacities: existing1live turn/16operations/4waiters; new128live retained records per entry and8pending tickets per record, downward configurable exact integers only.
+- No timeout, protocol, physical safety, consent or provider authority relaxation.
+- Actual production shares the same exact attachments in both guards even with native authority None; explicit legacy untracked composition stays distinct.
+- No entire caller/finalizer Task retention; close execution before session finish/cancel and preserve original requester self-join checks.
+- Connected production acceptance required; search handoff/router/global privacy/fullPhase1/home qualification remain open.
+
+## Execution ownership
+
+Task1 owns registry/test. Task2 owns DeadlineGuard/shared voice-close helper and
+their tests. Task3 owns new phase, session registration and new integration test.
+Task4 owns supervisor and its tests. Task5 owns factory, actual callers, pipeline
+forwarding and production tests. Never edit another task's files concurrently.
+Task1 interface freezes before dependent implementation; Task3 test preparation
+can proceed alongside it. Task2 and Task3 then have disjoint editing domains.
+Task4 depends on Task1–3; Task5 depends on the frozen cross-component signatures.
+Each task gets independent spec/quality review and fixes before its consumers
+are accepted. Root performs final connected gate and preservation audit.
+
+Full contract: `docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md`.
+No commits. Task briefs/reports/packets use unique ptt-operation-lifetime names in
+`.superpowers/sdd/`; do not overwrite prior baselines or review versions.
+
+### Task 1: Passive descendants and explicit terminal processors
+
+**Files:** Modify `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py`
+and `tests/unit/privacy/test_operation_lifetime.py` only.
+**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-1-report.md`.
+**Consumes:** existing tracker/binding/lease/drain and exact native authority.
+**Produces:** `OperationAttachments`, `CompletionTicket`, `OperationLease.attachments`;
+retain/coverage_failed/ticket.finish signatures and capacities exactly as spec.
+
+- [x] Add real-Future behavioral RED using existing `admit` test helper:
+
+  ```python
+  @pytest.mark.asyncio
+  async def test_retained_future_keeps_closed_body_pending():
+      tracker = PrivacyOperationTracker(None)
+      binding = admit(tracker)
+      lease = tracker.enter(binding)
+      future = asyncio.get_running_loop().create_future()
+      ticket = lease.attachments.retain(future, completion=True)
+      drain = tracker.seal_turn(binding)
+      lease.finish_body()
+      with pytest.raises(RuntimeError, match="operation_pending"):
+          drain.require_drained()
+      future.set_result(None)
+      with pytest.raises(RuntimeError, match="operation_pending"):
+          drain.require_drained()
+      assert ticket is not None
+      ticket.finish(lambda scoped: None)
+      await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
+      tracker.retire_turn(binding)
+  ```
+
+  Run `.venv/bin/pytest -q tests/unit/privacy/test_operation_lifetime.py -k retained`.
+  Record missing attachment behavior before implementation, not a passing mock.
+- [x] Implement identity records and tickets. Keep existing entry map, add body-open
+  state and retained-record dictionary; only retire the entry when both are empty.
+  Base Future descriptors establish loop, done and callbacks. Insert record and
+  ticket before callback installation, notify on actual state changes, and check
+  trusted done again when ticket processing completes. The release predicate is:
+
+  ```python
+  record_releasable = asyncio.Future.done(record.future) and not record.tickets
+  entry_releasable = not entry.body_open and not entry.retained
+  ```
+
+  These are private record fields, not new public diagnostics. Use opaque keyed
+  handles and generation/identity checks; duplicate retention shares a record.
+  Authorize body Task/live retained Task/distinct active processor capability.
+  Complete processors after seal/body finish without rechecking admission. Reject
+  future result consumption, ContextVar authority, stale scope and closed revival.
+- [x] Add RED/GREEN focused cases for blocked descendant attached in completion
+  processing, two tickets on the same already-done Future, body-task migration,
+  live retained-task self-join, dead-parent rejection, no ticket replay, foreign
+  loop/thread, unhashable/hooked Future, wrong callback owner and base callback
+  installation failure. Processor raising or returning awaitable/non-None must
+  fault before successful zero; callers explicitly dispose any test coroutine.
+- [x] Add tiny-capacity tests (duplicate at capacity still succeeds), ticket limit,
+  >128 sequential records with no growth, postfault ordinary cleanup, and healthy
+  retirement/native reopen after genuine drain. Existing old lexical tests remain.
+  Capacity/identity/processing failures preserve records and latch closed fault
+  codes; registration uses existing CALLBACK_REGISTRATION. Wrong affinity cannot
+  mutate the owner loop. No extra retained-owner public handle is required.
+- [x] Run full registry suite plus `tests/integration/providers/test_attempt_operation_lifetime.py`
+  and `tests/integration/test_provider_operation_drain.py`; Ruff/format2files,
+  strict source mypy. Write exact RED/GREEN/statics, freeze for independent review.
+
+### Task 2: Real guards and shared cleanup owners
+
+**Files:** Modify `apps/core/src/tuntun_core/services/poc/deadlines.py`,
+`apps/core/src/tuntun_core/services/poc/voice_turn.py`,
+`tests/unit/poc/test_session_deadlines.py`, `tests/unit/poc/test_voice_turn.py`.
+Create `apps/core/src/tuntun_core/services/poc/operation_tasks.py` for the shared
+private gated-task primitives used by the guards and execution phase.
+**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-2-report.md`.
+**Consumes:** frozen Task1 capability/ticket API.
+**Produces:** `DeadlineGuard(clock, *, operation_attachments=None)` and private
+generic `_create_attached_task(coroutine, *, name=None, before_start=None, on_unstarted=None)` /
+`_ensure_attached_future(operation, *, before_start=None)` helpers, genuine return
+Task/Future and synchronous typed pre-start callback.
+The private module functions have the same names and an additional keyword
+`operation_attachments: OperationAttachments | None`; guard methods forward it.
+This keeps the phase close task on the identical primitive without a dummy clock.
+
+- [x] Write actual guard RED with the existing `_Clock`, real tracker and
+  unhashable pending Future: invalid deadline/discard or canceled relay returns
+  while original Future is live. Close lexical body/seal and assert drain stays
+  pending until actual input completion; prove original Future was not canceled.
+  Use the guard itself, not a replacement timeout or direct private quarantine.
+- [x] Add optional attachments; attach genuine incoming Future before first await
+  in run/cancel-one/cancel-many after current-owner rejection. Keep ordinary
+  cleanup when a hook faults. Reserve a completion ticket once at the actual
+  guard record_completion registration and process its bookkeeping inside it.
+
+  ```python
+  # Rename the existing record_completion callback body to process_completion;
+  # keep its exact existing state updates, and let its failures reach this wrapper.
+  # process_completion is a local Callable[[asyncio.Future[Any]], None].
+  ticket = attachments.retain(task, completion=True)
+  def record_completion(done):
+      def process(scoped):
+          process_completion(done)
+      if ticket is None:
+          process(None)
+      else:
+          ticket.finish(process)
+  ```
+
+  Factor the actual current completion logic into the private processor; do not
+  duplicate it. Hook failures must still run the existing processor/quarantine
+  and leave a sticky fault. Failed ordinary processor cannot be hidden as success.
+- [x] Implement tracked task-start gate before coroutine execution, invoking each
+  configured current-loop task factory once. Retain returned Task, reserve processing via
+  before_start, then release gate. No-registry helpers use the original raw call.
+  Incoming Future preserves identity; nonawaitable validation stays synchronous.
+  Close locally owned unstarted coroutine on creation or pre-start cancellation;
+  preserve operation_started/discard, scalar errors and first cancellation.
+  Optional synchronous on_unstarted disposes the nested original once, in the
+  existing completion ticket or synchronously on creation rejection. Explicit
+  hook mode is gated even without tracking; no-hook legacy factory behavior stays.
+  After original Future passthrough and awaitable normalization, tracked ensure
+  supplies its gated native coroutine to asyncio.create_task, avoiding the stdlib
+  ensure_future RuntimeError handler that closes an already-started wrapper.
+  This still invokes the same configured factory exactly once, without bypass.
+  Unproved/failed normal cleanup faults; never close borrowed started coroutines
+  or replace earlier primary errors with cleanup-factory failures.
+  For a factory that eagerly starts an owner and then raises, cancel the private
+  start gate, close only an unstarted wrapper, and latch ATTACHMENT_FAILED for
+  the unreturned owner identity. Actual eager-Task RED/GREEN must prove terminal
+  cleanup without loop shutdown, once-only original/hook disposal, exact primary
+  identity, no retry, and no healthy drain. Keep ordinary rejection controls.
+  Apply at all nine existing guard creation sites (cancel-one, observe-quarantine,
+  cancel-many, two discard ensures, discard cleanup, work, timer, final cleanup).
+- [x] In shared voice close helpers, replace the actual three creation sites with
+  guard helpers; attach accepted target itself before its observer, preserve
+  protected-task rejection and never cancel borrowed Future because of tracking.
+  Also retain actual Future returned by timer/close operations before wrapping.
+  Do not retain inert notification gates or add observers to their own quarantine.
+- [x] Verify real default/custom/eager factories, hook/base-registration failure,
+  tiny capacities and repeated turnover; enforce same factory calls/names and no
+  early body execution. Existing fan-out/deadline/fallback/exception/scrubbing
+  cases stay intact. Run both owned suites plus registry and
+  `tests/unit/poc/test_live_voice_turn.py`; Ruff/format5files/strict3sources.
+  Freeze/report and get independent spec/quality review.
+
+### Task 3: Same-task phase and Reachy-first session request
+
+**Files:** Create `apps/core/src/tuntun_core/services/poc/ptt_execution.py` and
+`tests/integration/test_ptt_execution_lifetime.py`; modify
+`apps/core/src/tuntun_core/services/sessions/manager.py` and
+`apps/core/src/tuntun_core/services/sessions/turn_coordinator.py`.
+**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-3-report.md`.
+**Consumes:** Task1 lease/attachments; Task2 gated helper where used for close.
+**Produces:** `PttExecutionPhase`, `ExecutionCloseReport` and
+`PttCleanupRegistration`; exact spec signatures and manager registration method.
+
+- [x] Use real manager/coordinator/tracker with existing `_composition` scheduling
+  fixture from test_provider_operation_drain. Write RED holding actual transport
+  close, launch external session cancel and observe first Reachy attempt/request
+  ordering and no budget scan until phase body/children finish. Also normal finish
+  after phase disposal must succeed without request or original-requester self-join.
+- [x] Implement coordinator single registration and identity disposal. Seal stores
+  sealed bit and captured registration only; barrier delivers original loop time
+  after existing first-attempt-start gate and before tracked cancellations:
+
+  ```python
+  # Existing successful first-attempt-start check precedes this block.
+  if registration is not None and registration.is_live:
+      registration.deliver(triggered_at=asyncio.get_running_loop().time())
+  # Existing tracked task cancellations and genuine drain follow.
+  ```
+
+  is_live/deliver are private owner methods, not public authorization. Failure
+  marks CLEANUP_REQUEST_FAILED and a bounded barrier code while preserving later
+  safety/join work. Skip reconciliation/retirement on failed coverage. Manager
+  forwarding is synchronous. Normal finish also uses the barrier; do not change it.
+- [x] Implement spec phase state and same-task identity, one-shot transport install,
+  ready/begin/bind, pending request timestamp, close report and closed assertion.
+  Constructor registration failure finishes its new lease and latches fault before
+  propagation. Closing returns errors/cancellation instead of bypassing later
+  caller cleanup. In its terminal finally, dispose and finish_body synchronously.
+  On real close task failure, preserve current fallback policy and fault unproven
+  source; no factory retries/bypass. Keep explicit same-body close fallback.
+- [x] Verify wrong-task/repeated begin, abandoned factory return/task exit,
+  registration/delivery failure, pre-bind request beyond existing drain timeout,
+  repeated cancellation during close, actual close task creation failure, no close
+  replay at finalizer retry, retained child after body exit, and stale registration
+  cannot affect a new turn. Never automatically retire a timed-out blocked turn.
+- [x] Run new integration plus existing provider-operation/session/native admission
+  and budget-drain suites. Ruff/format4files/strict3sources; report/freeze/review.
+
+### Task 4: Supervisor owners and actual late disposal
+
+**Files:** Modify `apps/core/src/tuntun_core/services/poc/session_supervisor.py`
+and `tests/unit/poc/test_session_supervisor.py`.
+**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-4-report.md`.
+**Consumes:** Task2 guard helpers and Task3 optional phase.
+**Produces:** supervisor optional `execution: PttExecutionPhase | None = None`,
+same-capability guard and synchronous `request_operation_cleanup(*, turn_id,
+triggered_at)`; no additional public cancellation owner.
+
+- [x] RED actual late provider result: gate a real provider Task, allow existing
+  supervisor teardown/phase body to exit, settle provider before late callback
+  dispatch and assert operation drain is still pending until actual PCM is wiped.
+  Add normal successful playback transfer control so premature wiping fails.
+- [x] Bind initialized supervisor inside run's try before first await; task-free
+  request only latches stronger-signal-preserving cleanup/output fence/interrupt.
+  After needed writer/reader setup explicitly `_raise_interrupt()` before normal
+  work. Factor synchronous signal latching, keep existing async lane cleanup owner.
+- [x] Route every explicit create_task through guard's tracked gate, retaining
+  actual owners before execution. Keep ordinary `_tasks` semantics distinct from
+  registry observation. Reserve settled/timestamp/late-close processor tickets
+  before callback registration. _wait_task retains underlying Task before shield.
+  `_track` uses a ticket processor around existing terminal/error logic.
+- [x] Reserve provider disposal ticket before startup and keep it independently
+  of `_provider_task`. On success first assign self._playback then discharge; on
+  error/late completion wipe and clear pointer inside its processor:
+
+  ```python
+  def dispose(scoped):
+      self._wipe_completed_provider_result(done)
+      if self._provider_task is done:
+          self._provider_task = None
+  disposal_ticket.finish(dispose)
+  ```
+
+  Run original cleanup even if ticket installation failed; fault prevents false
+  qualification. CapturedTurn handed off before provider creation must be cleared
+  if creation fails. Close unstarted wrappers, not a live foreign coroutine.
+- [x] Retain final teardown before execution. Creation failure attempts same-task
+  teardown; abrupt/unproven teardown faults even if transport closed. Verify
+  final-teardown factory failure, provider creation with captured PCM, final ACK
+  cancellation, hooks/capacity/callback failures and repeated signals. Preserve
+  all legacy unit behavior in None mode. Run supervisor, deadlines, voice/live
+  pipeline and phase suites; Ruff/format2files/strict supervisor; report/review.
+
+### Task 5: Actual factory/callers and connected acceptance
+
+**Files:** Modify `apps/core/src/tuntun_core/adapters/openai/poc_voice.py`,
+`apps/core/src/tuntun_core/adapters/reachy/production_ptt.py`,
+`apps/core/src/tuntun_core/services/poc/live_voice_turn.py`,
+`apps/core/src/tuntun_core/bootstrap/live_voice.py`;
+`tests/unit/poc/test_openai_poc_voice.py`,
+`tests/unit/poc/test_reachy_a05_talk_runtime.py`,
+`tests/unit/poc/test_live_voice_turn.py`,
+`tests/integration/test_installed_guest_ptt_offline.py` and
+`tests/integration/test_managed_reachy_ptt_cleanup.py` and
+`tests/integration/test_live_voice_sql_sessions.py` where required.
+Root owns spec/plan/checkpoint/reviews/verification/progress/handoff records.
+**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-5-report.md`.
+**Consumes:** all frozen APIs above.
+**Produces:** `ReachyLiveVoiceTurn.execution: PttExecutionPhase | None = None`,
+actual installed phase and both real guard capability identities.
+
+- [x] RED real factory enters ownership before client construction, carries exact
+  capability through pipeline/supervisor and blocks real session release during
+  final transport close. Use actual production tracker for both native/None paths,
+  not a substitute finalizer mock. Capture lost-owner factory-return failure.
+- [x] After validated sessions.open, require exact active binding and construct
+  phase before client allocation. Install transport, forward attachments into
+  pipeline, call ready and return phase. Preserve explicit legacy None tracking.
+  On client wrapping failure fault; phase close/body exit precedes _cancel_open.
+  Pass exact phase attachments into actual OpenAITurnTransport. Cache/retain any
+  substantive original client-close Future and use trusted base-Future observation;
+  cancellation of a borrower must neither cancel it nor replay client.close.
+  Verify actual factory/phase/session with ordinary and early-await Futures,
+  success/late-error/cancellation, attachment failure and explicit legacy None.
+- [x] Forward synchronous cleanup registration through actual SqlGuestVoiceSessions
+  to its real SessionManager for the exact currently owned durable turn. Preserve
+  opaque binding validation; terminal/foreign wrapper cannot register against a
+  different active turn. Actual installed RED established the missing method;
+  verify real SQL wrapper scope and both installed guest cases after repair.
+- [x] Both real runners call begin immediately after candidate acceptance and
+  pass execution to supervisor. In finally always run existing remaining cleanup:
+
+  ```python
+  outcome, failure = await _close_live_voice_execution(live_voice, outcome, failure)
+  cleanup_error, cleanup_cancellation = await _run_turn_cleanup_uninterrupted(
+      live_voice=live_voice,
+      outcome=outcome if failure is None else None,
+      bridge=bridge,
+      safety_binding=safety_binding,
+      safety_binding_entered=safety_binding_entered,
+  )
+  ```
+
+  This is the production caller's existing-variable shape; preserve its following
+  concrete error aggregation. One private helper in production_ptt.py performs
+  the same-task close and report/outcome/error fold, and poc_voice.py imports it
+  alongside its existing Reachy turn DTO dependency. No new cleanup Task. In the
+  simulated caller pass its `lease` variable and preserve existing finalize/
+  bridge-close blocks. None-phase returns the original outcome/failure unchanged.
+  Preserve first failure/cancellation identity, normalize only COMPLETED after
+  observed seal, and ensure diagnostic annotation cannot throw before remaining
+  cleanup (including factory failure before _cancel_open). This minor internal
+  consolidation resolves the review's plan-mandated duplication under the user's
+  standing small-design approval; it does not change external behavior/authority.
+  Move real transport closure out of tracked finalizer; require_closed, choose
+  finish only for completed/proven/unsealed/no-error/no-cancellation, else cancel.
+  Session retry does not reclose transport. Normalize only COMPLETED to CANCELLED
+  for seal before disposal. Production separate cleanup Task remains unretained.
+- [x] Verify clock/constructor/bridge-spawn failures, cancellation before bind,
+  transport close repeated cancellation/factory failure, separate finalizer,
+  final ACK/seal race and all installed fixture owner teardown before loop exit.
+  Keep original successful guest and delayed-timeout receipt assertions unchanged.
+- [x] Run combined original35-suite receipt/operation gate plus new phase,
+  session_deadlines, voice_turn, managed cleanup and simulated voice suites. Save
+  unique JUnit, compare all original914 case IDs, exact frozen hashes, Ruff/format
+  all scoped Python and strict changed-source mypy/full diffcheck. Obtain task
+  and fresh final integrated reviews; audit405baseline with only scoped overlaps.
+- [x] Close only verified checkboxes, record source/offline acceptance and remaining
+  search/global/privacy/home work. Keep full goal active and Git untouched.
+
+### Task 6: Shared bridge cleanup and installed EOF/teardown regression
+
+**Files:** Worker owns `apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py` and
+`tests/unit/poc/test_ssh_ptt.py`. Root owns the disjoint actual installed regression
+in `tests/integration/test_installed_guest_ptt_offline.py` and these documents.
+**Report:** `.superpowers/sdd/ptt-operation-lifetime-bridge-close-report.md`.
+**Consumes:** unchanged process protocol, existing retained supervisor callers and
+source-close callback. **Produces:** unchanged public bridge API with shared terminal
+close semantics, no new tracker binding or detached-child API.
+
+- [x] Write actual bridge RED for EOF reader owning close, held process settlement,
+  concurrent explicit close and reader cancellation. Assert second waiter cannot
+  complete early; cancellation must not reach actual cleanup; close count is one.
+  Run `.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k shared_cleanup`.
+- [x] Implement one cached owner plus benign terminal result, published before
+  startup, no join-held lock. Structure the owner as:
+
+  ```python
+  async def capture_cleanup():
+      try:
+          await existing_cleanup_and_process_close()
+      except BaseException as error:
+          return CleanupResult(error=error)
+      return CleanupResult(error=None)
+  ```
+
+  Factor existing logic instead of duplicating it. Observe true terminal state
+  through shield; cache first per-waiter cancellation and restore only after join.
+  Preserve caller primary separately; safe notes cannot skip process close.
+  Cache/replay exceptional failure without redoing cleanup. Internal scalar errors
+  become content-free bridge errors at public close, not raw Task exceptions.
+- [x] Add genuine RED/GREEN for repeated cancellation/completion tie, two callers,
+  late failure, actual authority scalar containment, rejected owner creation and
+  prestart cancellation. Setup failure remains cached/sticky, one same-caller
+  fallback with shared settlement in finally, no factory retry/bypass. Keep all
+  existing receipt negatives; explicitly revise only failed second-close no-raise
+  expectation to failed replay while preserving close-once/outcome assertions.
+- [x] Root converts diagnostic into installed Event-gated regression, with Edge
+  transport EOF held until Core teardown observes reader cleanup entry. Release
+  using loop.call_soon, no arbitrary timing or enlarged deadline. Existing actual
+  managed rehearsal must return COMPLETED with Edge completed/uncancelled, exactly
+  one ACK/process close and actual idle manager/empty healthy operation registry.
+  Add content-free bridge/task states to failure snapshots before fallback cleanup.
+- [x] Worker runs bridge unit + offline boundary + supervisor + installed/managed
+  cleanup covering suites once after focused GREEN; Ruff/format two files, strict
+  bridge mypy and diffcheck. Freeze/report, independent spec/quality review.
+  Root full gate then includes these three added paths, all original914 IDs and
+  existing increment tests, statics/hash review/405path preservation. No acceptance
+  merely because a later combined run passes; record demonstrated race disposition
+  and the remaining uncertainty about the original run's initiating interleaving.
+
+Self-review: all spec sections map to Tasks1–6; methods/types are shared exactly,
+no new owner authority or timeout. Connected acceptance cannot be inferred from
+Task1 utility or an isolated successful turn. Use actual callbacks/Tasks and
+Events for temporal claims; tests clean up owners before event-loop shutdown.
