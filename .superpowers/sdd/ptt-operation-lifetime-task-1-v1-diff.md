# ptt-operation-lifetime incremental review task-1-v1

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
