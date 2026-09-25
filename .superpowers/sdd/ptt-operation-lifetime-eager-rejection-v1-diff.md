# ptt-operation-lifetime incremental review eager-rejection-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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

## docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md
index e69de29..70c9206 100644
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
+- [ ] Real retained Future/Task, completed callback with blocked descendant,
+  tickets, already-done input, stale scope, duplicate/full capacity, turnover,
+  affinity, self-join and faults establish passive lifetime without cancellation.
+- [ ] Both real guards and shared close helpers preserve original Future identity,
+  fallback quarantine and disposal under invalid deadline, cancellation, eager
+  startup, callback rejection, hook failure and tiny capacity.
+- [ ] Actual supervisor normal transfer and late PCM wipe precede successful drain;
+  final-teardown/provider-task creation failures never erase data obligations.
+- [ ] Both real callers/factory preserve exact phase/capability identity, preparation,
+  close and separate-finalizer order with native-enabled and authority-None paths.
+- [ ] Coordinator Reachy-first request, normal finish, pre-bind timeout, final-ACK
+  race, stale disposal and callback failure preserve blocked/recovery semantics.
+- [ ] Actual bridge shared cleanup joins through reader cancellation and exposes
+  cached failures; installed EOF/teardown ordering regression releases real owners.
+- [ ] Real installed SQL/offline path plus all affected existing suites, statics,
+  independent task/final reviews, reviewed hashes and405path preservation pass.
+
+Self-review: all choices are internal ownership/failure behavior, not new consent,
+provider authority, timeout, public protocol, controller or installed activation.
+Registry, guard consumers, phase/session split and actual supervisor/caller wiring
+form one connected acceptance increment. Search/global worker coverage is separate.

## docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-ptt-operation-lifetime.md
index e69de29..40232c7 100644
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
+- [ ] Add real-Future behavioral RED using existing `admit` test helper:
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
+- [ ] Implement identity records and tickets. Keep existing entry map, add body-open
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
+- [ ] Add RED/GREEN focused cases for blocked descendant attached in completion
+  processing, two tickets on the same already-done Future, body-task migration,
+  live retained-task self-join, dead-parent rejection, no ticket replay, foreign
+  loop/thread, unhashable/hooked Future, wrong callback owner and base callback
+  installation failure. Processor raising or returning awaitable/non-None must
+  fault before successful zero; callers explicitly dispose any test coroutine.
+- [ ] Add tiny-capacity tests (duplicate at capacity still succeeds), ticket limit,
+  >128 sequential records with no growth, postfault ordinary cleanup, and healthy
+  retirement/native reopen after genuine drain. Existing old lexical tests remain.
+  Capacity/identity/processing failures preserve records and latch closed fault
+  codes; registration uses existing CALLBACK_REGISTRATION. Wrong affinity cannot
+  mutate the owner loop. No extra retained-owner public handle is required.
+- [ ] Run full registry suite plus `tests/integration/providers/test_attempt_operation_lifetime.py`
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
+- [ ] Write actual guard RED with the existing `_Clock`, real tracker and
+  unhashable pending Future: invalid deadline/discard or canceled relay returns
+  while original Future is live. Close lexical body/seal and assert drain stays
+  pending until actual input completion; prove original Future was not canceled.
+  Use the guard itself, not a replacement timeout or direct private quarantine.
+- [ ] Add optional attachments; attach genuine incoming Future before first await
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
+- [ ] Implement tracked task-start gate before coroutine execution, invoking each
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
+- [ ] In shared voice close helpers, replace the actual three creation sites with
+  guard helpers; attach accepted target itself before its observer, preserve
+  protected-task rejection and never cancel borrowed Future because of tracking.
+  Also retain actual Future returned by timer/close operations before wrapping.
+  Do not retain inert notification gates or add observers to their own quarantine.
+- [ ] Verify real default/custom/eager factories, hook/base-registration failure,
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
+- [ ] Use real manager/coordinator/tracker with existing `_composition` scheduling
+  fixture from test_provider_operation_drain. Write RED holding actual transport
+  close, launch external session cancel and observe first Reachy attempt/request
+  ordering and no budget scan until phase body/children finish. Also normal finish
+  after phase disposal must succeed without request or original-requester self-join.
+- [ ] Implement coordinator single registration and identity disposal. Seal stores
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
+- [ ] Implement spec phase state and same-task identity, one-shot transport install,
+  ready/begin/bind, pending request timestamp, close report and closed assertion.
+  Constructor registration failure finishes its new lease and latches fault before
+  propagation. Closing returns errors/cancellation instead of bypassing later
+  caller cleanup. In its terminal finally, dispose and finish_body synchronously.
+  On real close task failure, preserve current fallback policy and fault unproven
+  source; no factory retries/bypass. Keep explicit same-body close fallback.
+- [ ] Verify wrong-task/repeated begin, abandoned factory return/task exit,
+  registration/delivery failure, pre-bind request beyond existing drain timeout,
+  repeated cancellation during close, actual close task creation failure, no close
+  replay at finalizer retry, retained child after body exit, and stale registration
+  cannot affect a new turn. Never automatically retire a timed-out blocked turn.
+- [ ] Run new integration plus existing provider-operation/session/native admission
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
+- [ ] RED actual late provider result: gate a real provider Task, allow existing
+  supervisor teardown/phase body to exit, settle provider before late callback
+  dispatch and assert operation drain is still pending until actual PCM is wiped.
+  Add normal successful playback transfer control so premature wiping fails.
+- [ ] Bind initialized supervisor inside run's try before first await; task-free
+  request only latches stronger-signal-preserving cleanup/output fence/interrupt.
+  After needed writer/reader setup explicitly `_raise_interrupt()` before normal
+  work. Factor synchronous signal latching, keep existing async lane cleanup owner.
+- [ ] Route every explicit create_task through guard's tracked gate, retaining
+  actual owners before execution. Keep ordinary `_tasks` semantics distinct from
+  registry observation. Reserve settled/timestamp/late-close processor tickets
+  before callback registration. _wait_task retains underlying Task before shield.
+  `_track` uses a ticket processor around existing terminal/error logic.
+- [ ] Reserve provider disposal ticket before startup and keep it independently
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
+- [ ] Retain final teardown before execution. Creation failure attempts same-task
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
+- [ ] RED real factory enters ownership before client construction, carries exact
+  capability through pipeline/supervisor and blocks real session release during
+  final transport close. Use actual production tracker for both native/None paths,
+  not a substitute finalizer mock. Capture lost-owner factory-return failure.
+- [ ] After validated sessions.open, require exact active binding and construct
+  phase before client allocation. Install transport, forward attachments into
+  pipeline, call ready and return phase. Preserve explicit legacy None tracking.
+  On client wrapping failure fault; phase close/body exit precedes _cancel_open.
+  Pass exact phase attachments into actual OpenAITurnTransport. Cache/retain any
+  substantive original client-close Future and use trusted base-Future observation;
+  cancellation of a borrower must neither cancel it nor replay client.close.
+  Verify actual factory/phase/session with ordinary and early-await Futures,
+  success/late-error/cancellation, attachment failure and explicit legacy None.
+- [ ] Forward synchronous cleanup registration through actual SqlGuestVoiceSessions
+  to its real SessionManager for the exact currently owned durable turn. Preserve
+  opaque binding validation; terminal/foreign wrapper cannot register against a
+  different active turn. Actual installed RED established the missing method;
+  verify real SQL wrapper scope and both installed guest cases after repair.
+- [ ] Both real runners call begin immediately after candidate acceptance and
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
+- [ ] Verify clock/constructor/bridge-spawn failures, cancellation before bind,
+  transport close repeated cancellation/factory failure, separate finalizer,
+  final ACK/seal race and all installed fixture owner teardown before loop exit.
+  Keep original successful guest and delayed-timeout receipt assertions unchanged.
+- [ ] Run combined original35-suite receipt/operation gate plus new phase,
+  session_deadlines, voice_turn, managed cleanup and simulated voice suites. Save
+  unique JUnit, compare all original914 case IDs, exact frozen hashes, Ruff/format
+  all scoped Python and strict changed-source mypy/full diffcheck. Obtain task
+  and fresh final integrated reviews; audit405baseline with only scoped overlaps.
+- [ ] Close only verified checkboxes, record source/offline acceptance and remaining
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
+- [ ] Write actual bridge RED for EOF reader owning close, held process settlement,
+  concurrent explicit close and reader cancellation. Assert second waiter cannot
+  complete early; cancellation must not reach actual cleanup; close count is one.
+  Run `.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k shared_cleanup`.
+- [ ] Implement one cached owner plus benign terminal result, published before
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
+- [ ] Add genuine RED/GREEN for repeated cancellation/completion tie, two callers,
+  late failure, actual authority scalar containment, rejected owner creation and
+  prestart cancellation. Setup failure remains cached/sticky, one same-caller
+  fallback with shared settlement in finally, no factory retry/bypass. Keep all
+  existing receipt negatives; explicitly revise only failed second-close no-raise
+  expectation to failed replay while preserving close-once/outcome assertions.
+- [ ] Root converts diagnostic into installed Event-gated regression, with Edge
+  transport EOF held until Core teardown observes reader cleanup entry. Release
+  using loop.call_soon, no arbitrary timing or enlarged deadline. Existing actual
+  managed rehearsal must return COMPLETED with Edge completed/uncancelled, exactly
+  one ACK/process close and actual idle manager/empty healthy operation registry.
+  Add content-free bridge/task states to failure snapshots before fallback cleanup.
+- [ ] Worker runs bridge unit + offline boundary + supervisor + installed/managed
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
