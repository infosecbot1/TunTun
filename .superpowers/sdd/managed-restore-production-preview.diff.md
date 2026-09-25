# Managed restore production preview — not acceptance

Snapshot of in-flight production delta only. Tests and gates are still being authored. Baseline is exact pre-dispatch beforeimages, not HEAD (user dirty tree). No Git writes.


## apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py

```diff
--- .superpowers/sdd/managed-restore-continuity-task-before/apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py	2026-09-24 01:52:53
+++ apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py	2026-09-24 01:56:56
@@ -1,25 +1,30 @@
 from __future__ import annotations
 
-from collections.abc import Iterator
+from collections.abc import Callable, Iterator
 from contextlib import contextmanager
+from contextvars import ContextVar
+from pathlib import Path
 from threading import get_ident
+from typing import Any
 
+from sqlalchemy import Engine
 from sqlalchemy.engine import Connection
 
 from .connection import (
     DatabasePathGuard,
     QualifiedSQLCipherConnection,
     SQLCipherCleanupError,
     _native_capture,
+    open_sqlcipher,
 )
 
 
 def preserve(primary: BaseException | None, error: BaseException) -> BaseException:
     if primary is None:
         return error
     if primary is not error:
         BaseException.add_note(primary, "additional original native cleanup failure")
     return primary
 
 
 def _guard_released(native: QualifiedSQLCipherConnection, guard: DatabasePathGuard | None) -> bool:
@@ -109,12 +114,134 @@
         if wrapper_released and native is not None and native._path_guard is not None:
             try:
                 native.close()
             except BaseException as failure:
                 error = preserve(error, failure)
         if error is None and not self.complete:
             error = RuntimeError("original_native_terminal_incomplete")
         if error is not None:
             self.failed = True
             if self.primary is None:
                 self.primary = error
             raise error
+
+
+_publisher: ContextVar[PublisherInvocation | None] = ContextVar(
+    "sqlcipher_publisher_original", default=None,
+)
+_unscoped_originals: list[NativeTerminal] = []
+
+
+class PublisherInvocation:
+    def __init__(self, factory: object, owner: object, lease: Any) -> None:
+        self.factory = factory
+        self.owner = owner
+        self.lease = lease
+        self.original: NativeTerminal | None = None
+        self.pending: NativeTerminal | None = None
+        self.worker: int | None = None
+        self.finished = False
+
+    @contextmanager
+    def worker_scope(self) -> Iterator[None]:
+        if self.worker is not None or self.finished:
+            raise RuntimeError("publisher_invocation_already_started")
+        self.worker = get_ident()
+        token = _publisher.set(self)
+        try:
+            yield
+        finally:
+            self.finished = True
+            _publisher.reset(token)
+
+    def issue(self) -> NativeTerminal:
+        if self.worker != get_ident() or self.finished or self.pending is not None:
+            raise RuntimeError("active_publisher_worker_required")
+        if self.original is not None and not self.original.complete:
+            raise RuntimeError("publisher_original_still_active")
+        self.original = NativeTerminal()
+        return self.original
+
+    def retain_unreleased(self, original: NativeTerminal) -> None:
+        if (
+            type(original) is not NativeTerminal
+            or self.original is not original
+            or self.pending is not original
+            or self.worker != get_ident()
+            or self.finished
+            or original.complete
+            or not original.failed
+            or (original.native is None and original._rejected_native is None
+                and original._pending_initialization is None)
+        ):
+            raise RuntimeError("failed_original_publisher_required")
+        self.lease.retain_unreleased(original)
+
+
+def publisher_cleanup_pending() -> bool:
+    invocation = _publisher.get()
+    return invocation is not None and invocation.pending is not None
+
+
+@contextmanager
+def owned_connection(
+    engine: Engine | None = None, *, path: Path | None = None,
+    key: bytes | None = None,
+    retain_unreleased: Callable[[NativeTerminal], None] | None = None,
+) -> Iterator[Any]:
+    invocation = _publisher.get()
+    original = NativeTerminal() if invocation is None else invocation.issue()
+    if invocation is None:
+        _unscoped_originals.append(original)
+    primary: BaseException | None = None
+    try:
+        with original.capture():
+            if engine is not None:
+                connection = engine.connect()
+                original.attach(connection)
+            else:
+                if path is None or key is None:
+                    raise TypeError("native path and key required")
+                connection = open_sqlcipher(path, key)
+        returned_native = (
+            connection.connection.driver_connection if engine is not None else connection
+        )
+        if type(returned_native) is not QualifiedSQLCipherConnection or (
+            original.native is not returned_native
+        ):
+            if isinstance(returned_native, QualifiedSQLCipherConnection):
+                original.retain_rejected(returned_native)
+            raise RuntimeError("original_qualified_capture_required")
+        yield connection
+    except BaseException as error:
+        if isinstance(error, SQLCipherCleanupError) and error.connection is not original.native:
+            original._pending_initialization = error
+        primary = error
+        original.primary = error
+    finally:
+        for _ in range(3):
+            try:
+                original.close_once()
+            except BaseException as error:
+                primary = preserve(primary, error)
+            if original.complete:
+                break
+        if not original.complete:
+            # Exact issued original and deny state precede validators/observers.
+            # Registration before open already retains invocation and lease.
+            if invocation is not None:
+                invocation.pending = original
+                invocation.lease.original = original
+                invocation.lease.reconciliation.terminal_quarantined = True
+            primary = preserve(primary, RuntimeError("original_native_terminal_incomplete"))
+            original.primary = primary
+            try:
+                if invocation is not None:
+                    invocation.retain_unreleased(original)
+                elif retain_unreleased is not None:
+                    retain_unreleased(original)
+            except BaseException as error:
+                primary = preserve(primary, error)
+        elif invocation is None:
+            _unscoped_originals.remove(original)
+    if primary is not None:
+        raise primary.with_traceback(primary.__traceback__)

```

## apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py

```diff
--- .superpowers/sdd/managed-restore-continuity-task-before/apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py	2026-09-24 01:52:53
+++ apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py	2026-09-24 01:57:53
@@ -1,33 +1,35 @@
 from __future__ import annotations
 
 import asyncio
 import inspect
+import sys
 from collections.abc import Callable, Mapping
 from concurrent.futures import ThreadPoolExecutor
 from dataclasses import replace
 from threading import Lock
 from types import TracebackType
-from typing import Protocol, TypeVar, cast, runtime_checkable
+from typing import Any, Protocol, TypeVar, cast, runtime_checkable
 
 from sqlalchemy import Engine
 from tuntun_core.services.transactions.protocols import TransactionOutcome, UnitOfWorkProtocol
 
 from .repository_facade import (
     _OwnedResultEnvelope,
     _reject_awaitable,
     _reject_worker_result,
     _RejectedDeferredResult,
 )
 from .unit_of_work import UnitOfWork
+from .native_terminal import PublisherInvocation
 
 ResultT = TypeVar("ResultT")
 _ASYNC_CLEANUP_NOTE = "additional async unit-of-work cleanup failure"
 _FACTORY_QUARANTINE_LIMIT = 64
 _RESULT_SOURCE_RETENTION_LIMIT = 64
 _CAPTURED_RESULT_SOURCE_RETENTION_LIMIT = 4096
 _PROCESS_LIFETIME_REJECTED_VALUES: list[object] = []
 _PROCESS_LIFETIME_QUARANTINE_LOCK = Lock()
 
 
 def _retain_for_process_lifetime(values: tuple[object, ...]) -> None:
     """Retain trusted-code invariant violations without invoking their cleanup."""
@@ -100,24 +102,25 @@
         self._repository_facades = repository_facades
         self._commit_signals = commit_signals
         self._signal_failures = signal_failures
         self._require_loop = require_loop
         self._entry_guard = entry_guard
         self._claim_owner = claim_owner
         self._release_owner = release_owner
         self._quarantine_rejected = quarantine_rejected
         self._signals_after_commit: set[str] = set()
         self._sync: UnitOfWork | None = None
         self._last_outcome: TransactionOutcome | None = None
         self._terminal_release_complete = False
+        self._terminal_cleanup_failed = False
         self._entered = False
         self._terminal_closed = False
         self._owns_lock = False
         self._owner_claimed = False
         self._task_owner: asyncio.Task[object] | None = None
         self._poisoned = False
         self._result_sources_until_unlock: list[object] = []
         self._result_source_ids: set[int] = set()
         self._captured_sources_until_unlock: list[object] = []
         self._captured_source_ids: set[int] = set()
 
     @property
@@ -424,41 +427,41 @@
             raise cancellation
 
     async def rollback(self) -> None:
         sync = self._active_sync()
         self._signals_after_commit.clear()
         await self._terminal_call(sync.rollback)
 
     async def aclose(self) -> None:
         self._require_loop()
         if self._task_owner is not None:
             self._require_task_owner()
         sync = self._sync
-        if sync is None:
-            self._release_terminal_ownership()
-            return
-        primary: BaseException | None = None
-        try:
-            await self._terminal_call(sync.close)
-        except BaseException as close_error:
-            primary = close_error
+        primary: BaseException | None = None
+        if sync is not None:
+            try:
+                await self._terminal_call(sync.close)
+            except BaseException as close_error:
+                primary = close_error
         try:
             self._release_terminal_ownership()
         except BaseException as release_error:
             if primary is None:
                 primary = release_error
             else:
                 _record_cleanup_failure(primary, "ownership release", release_error)
         if primary is not None:
+            self._terminal_cleanup_failed = not self._terminal_release_complete
             raise primary
+        self._terminal_cleanup_failed = False
 
     async def __aexit__(
         self,
         exc_type: type[BaseException] | None,
         exc: BaseException | None,
         traceback: TracebackType | None,
     ) -> bool:
         self._require_loop()
         if self._task_owner is not None:
             self._require_task_owner()
         primary = await self._finish_exit(exc_type, exc, traceback)
         if primary is not None and primary is not exc:
@@ -482,24 +485,27 @@
         self._registration_closed = False
         self._closing = False
         self._closed = False
         self._executor = ThreadPoolExecutor(
             max_workers=1,
             thread_name_prefix="tuntun-sqlcipher",
         )
         self._loop_guard = Lock()
         self._loop: asyncio.AbstractEventLoop | None = None
         self._transaction_lock = asyncio.Lock()
         self._shutdown_task: asyncio.Task[None] | None = None
         self._active_owner: asyncio.Task[object] | None = None
+        self._terminal_quarantine_original: AsyncUnitOfWork | None = None
+        self._active_publisher: PublisherInvocation | None = None
+        self._publisher_quarantine: PublisherInvocation | None = None
         self._quarantined_results: list[object] = []
         self._quarantined_result_ids: set[int] = set()
         self._quarantined_result_total = 0
         self._quarantine_overflowed = False
 
     def register_repository_facades(
         self,
         repository_facades: Mapping[str, _RepositoryFacadeFactory],
     ) -> None:
         if (
             self._registration_closed
             or self._closing
@@ -565,30 +571,90 @@
                 self._quarantine_overflowed = True
         if overflow:
             _retain_for_process_lifetime(tuple(overflow))
 
     def _transfer_quarantine_to_process_lifetime(self) -> None:
         if not self._quarantined_results:
             return
         retained = tuple(self._quarantined_results)
         _retain_for_process_lifetime(retained)
         self._quarantined_results.clear()
 
     def _ensure_entry_allowed(self) -> None:
+        self._require_no_publisher_quarantine()
+        self._require_no_terminal_quarantine()
         if self._closed:
             raise RuntimeError("unit-of-work factory is shut down")
         if self._closing:
             raise RuntimeError("unit-of-work factory is shutting down")
         if self._quarantine_overflowed:
             raise RuntimeError("unit-of-work factory rejected too many unsafe results")
+
+    @property
+    def terminal_cleanup_quarantined(self) -> bool:
+        return (
+            self._terminal_quarantine_original is not None
+            or self._publisher_quarantine is not None
+        )
+
+    def _require_no_terminal_quarantine(self) -> None:
+        if self._terminal_quarantine_original is not None:
+            raise RuntimeError("sqlcipher_terminal_cleanup_quarantined")
+
+    def _require_no_publisher_quarantine(self) -> None:
+        if self._publisher_quarantine is not None:
+            raise RuntimeError("sqlcipher_publisher_terminal_quarantined")
+
+    def quarantine_original_uow(self, original: AsyncUnitOfWork) -> None:
+        self._require_loop()
+        caller = asyncio.current_task()
+        if (
+            type(original) is not AsyncUnitOfWork
+            or caller is None
+            or original._task_owner is not caller
+            or original._engine is not self._engine
+            or original._executor is not self._executor
+            or original._transaction_lock is not self._transaction_lock
+            or original.terminal_release_complete
+            or original._terminal_cleanup_failed is not True
+        ):
+            raise RuntimeError("original_terminal_quarantine_required")
+        prior = self._terminal_quarantine_original
+        if prior is not None and prior is not original:
+            raise RuntimeError("original_terminal_quarantine_conflict")
+        self._terminal_quarantine_original = original
+
+    def quarantine_original_publisher(self, invocation: PublisherInvocation) -> None:
+        self._require_loop()
+        original = invocation.pending if type(invocation) is PublisherInvocation else None
+        if (
+            type(invocation) is not PublisherInvocation
+            or self._active_publisher is not invocation
+            or invocation.factory is not self
+            or invocation.owner is not asyncio.current_task()
+            or self._active_owner is not invocation.owner
+            or not invocation.finished
+            or original is None
+            or original is not invocation.original
+            or original.complete
+            or not original.failed
+            or (original.native is None and original._rejected_native is None
+                and original._pending_initialization is None)
+            or not invocation.lease.retained
+        ):
+            raise RuntimeError("failed_issued_publisher_original_required")
+        prior = self._publisher_quarantine
+        if prior is not None and prior is not invocation:
+            raise RuntimeError("failed_issued_publisher_original_required")
+        self._publisher_quarantine = invocation
 
     def _require_loop(self) -> None:
         current_loop = asyncio.get_running_loop()
         with self._loop_guard:
             owner_loop = self._loop
             if owner_loop is None:
                 self._loop = current_loop
                 return
             if owner_loop is not current_loop:
                 raise RuntimeError("async unit-of-work factory belongs to another event loop")
 
     def _claim_transaction_owner(self) -> None:
@@ -611,77 +677,103 @@
             self._repository_facades,
             self._commit_signals,
             self._signal_failures,
             self._require_loop,
             self._ensure_entry_allowed,
             self._claim_transaction_owner,
             self._release_transaction_owner,
             self._quarantine_rejected_results,
         )
 
     async def run_exclusive_sync(
         self,
-        operation: Callable[[Engine], ResultT],
+        operation: Callable[[Engine], ResultT], *,
+        _publisher_lease: Any | None = None,
     ) -> ResultT:
         self._require_loop()
         self._ensure_entry_allowed()
         owner = asyncio.current_task()
         if owner is None:
             raise RuntimeError("unit-of-work task ownership invariant failed")
         if self._active_owner is owner:
             raise RuntimeError("cannot enter exclusive storage boundary from active transaction")
         await self._transaction_lock.acquire()
         self._active_owner = owner
+        invocation: PublisherInvocation | None = None
         try:
             self._ensure_entry_allowed()
+            if _publisher_lease is not None:
+                invocation = PublisherInvocation(self, owner, _publisher_lease)
+                self._active_publisher = invocation
+                _publisher_lease.invocation = invocation
+
+            def invoke() -> ResultT:
+                if invocation is None:
+                    return operation(self._engine)
+                with invocation.worker_scope():
+                    return operation(self._engine)
+
             loop = asyncio.get_running_loop()
-            worker_call = loop.run_in_executor(self._executor, operation, self._engine)
+            worker_call = loop.run_in_executor(self._executor, invoke)
             cancellation: asyncio.CancelledError | None = None
             while not worker_call.done():
                 try:
                     await asyncio.shield(worker_call)
                 except asyncio.CancelledError as error:
                     if cancellation is None:
                         cancellation = error
                 except BaseException:
                     pass
             try:
                 result = worker_call.result()
             except BaseException as operation_error:
                 if cancellation is not None:
                     _record_cleanup_failure(
                         cancellation,
                         "exclusive worker operation",
                         operation_error,
                     )
                     raise cancellation from None
                 raise
             if cancellation is not None:
                 raise cancellation
             return result
         finally:
-            self._active_owner = None
-            self._transaction_lock.release()
+            if invocation is not None and invocation.pending is not None:
+                self._publisher_quarantine = invocation
+                primary = sys.exception()
+                try:
+                    self.quarantine_original_publisher(invocation)
+                except BaseException as error:
+                    if primary is None:
+                        raise
+                    _record_cleanup_failure(primary, "publisher quarantine", error)
+            else:
+                self._active_publisher = None
+                self._active_owner = None
+                self._transaction_lock.release()
 
     async def _shutdown(self) -> None:
         await self._transaction_lock.acquire()
         try:
             self._executor.shutdown(wait=True, cancel_futures=False)
             self._transfer_quarantine_to_process_lifetime()
             self._closed = True
         finally:
             self._transaction_lock.release()
 
     async def aclose(self) -> None:
         self._require_loop()
+        self._require_no_publisher_quarantine()
+        self._require_no_terminal_quarantine()
         if self._closed:
             return
         if self._active_owner is asyncio.current_task():
             raise RuntimeError("cannot shut down factory from its active transaction")
         self._registration_closed = True
         self._closing = True
         if self._shutdown_task is None:
             self._shutdown_task = asyncio.create_task(self._shutdown())
         cancellation: asyncio.CancelledError | None = None
         while not self._shutdown_task.done():
             try:
                 await asyncio.shield(self._shutdown_task)

```

## apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py

```diff
--- /dev/null	2026-09-24 02:02:15
+++ apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py	2026-09-24 01:58:41
@@ -0,0 +1,282 @@
+from __future__ import annotations
+
+import asyncio
+from collections.abc import Awaitable, Callable
+from contextlib import AbstractContextManager
+from dataclasses import dataclass
+from pathlib import Path
+from threading import Lock
+from typing import Any, TypeVar
+from uuid import UUID
+
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
+    AsyncUnitOfWork,
+    AsyncUnitOfWorkFactory,
+)
+from tuntun_core.adapters.sqlcipher.installation_ownership import _present, close_ownership_in_tx
+from tuntun_core.adapters.sqlcipher.native_terminal import NativeTerminal, PublisherInvocation
+from tuntun_core.deploy.ownership_store import LockedOwnershipStore, OwnershipStore
+from tuntun_core.services.data_lifecycle.restore_reconciliation import (
+    RestoreReconciliationState,
+    mark_restore_failure,
+    register_restore_state,
+    restore_requires_reconciliation,
+    retire_restore_state,
+)
+from tuntun_core.services.identity.installation_ownership import OwnershipFence
+
+ResultT = TypeVar("ResultT")
+_TERMINAL_CLOSE_ATTEMPTS = 3
+
+
+def project_restore_closure_in_tx(tx: Any, *, fence: OwnershipFence) -> bool:
+    if type(fence) is not OwnershipFence:
+        raise TypeError("exact ownership fence required")
+    if not _present(tx):
+        require_known_legacy_negative_in_tx(tx)
+        return False
+    return close_ownership_in_tx(
+        tx, state="closed_restore", closure_id=fence.first_operation_id
+    )
+
+
+class PublicationCompletion:
+    def __init__(self, reconciliation: RestoreReconciliationState) -> None:
+        self._guard = Lock()
+        self._state = reconciliation
+
+    def mark_completed(self) -> None:
+        with self._guard:
+            self._state.publication_completed = True
+
+    def completed(self) -> bool:
+        with self._guard:
+            return self._state.publication_completed
+
+
+class PublisherLease:
+    def __init__(
+        self, context: AbstractContextManager[LockedOwnershipStore],
+        ownership: LockedOwnershipStore, factory: AsyncUnitOfWorkFactory,
+        caller: asyncio.Task[Any], reconciliation: RestoreReconciliationState,
+    ) -> None:
+        self.context = context
+        self.ownership = ownership
+        self.factory = factory
+        self.caller = caller
+        self.reconciliation = reconciliation
+        self.invocation: PublisherInvocation | None = None
+        self.original: NativeTerminal | None = None
+        self.projection_original: AsyncUnitOfWork | None = None
+
+    @property
+    def retained(self) -> bool:
+        return self.reconciliation.terminal_quarantined or (
+            self.invocation is not None and self.invocation.pending is not None
+        )
+
+    def retain_unreleased(self, original: NativeTerminal) -> None:
+        self.original = original
+
+
+_PUBLISHER_LEASES: list[PublisherLease] = []
+
+
+@dataclass(frozen=True, slots=True)
+class _QuarantinedProjection:
+    original: AsyncUnitOfWork
+    factory: AsyncUnitOfWorkFactory
+    caller: asyncio.Task[Any]
+    ownership_context: AbstractContextManager[LockedOwnershipStore]
+    ownership: LockedOwnershipStore
+    operation_id: UUID
+
+
+_QUARANTINED_PROJECTIONS: list[_QuarantinedProjection] = []
+
+
+def _preserve(primary: BaseException | None, secondary: BaseException) -> BaseException:
+    if primary is None:
+        return secondary
+    if primary is not secondary:
+        BaseException.add_note(primary, "additional restore terminal cleanup failure")
+    return primary
+
+
+async def _close_original(
+    original: AsyncUnitOfWork, primary: BaseException | None
+) -> BaseException | None:
+    for _ in range(_TERMINAL_CLOSE_ATTEMPTS):
+        if original.terminal_release_complete:
+            break
+        try:
+            await original.aclose()
+        except BaseException as error:
+            primary = _preserve(primary, error)
+    return primary
+
+
+async def run_fenced_restore(
+    *, database: Path, factory: AsyncUnitOfWorkFactory, operation_id: UUID,
+    publish: Callable[[PublicationCompletion, PublisherLease], Awaitable[ResultT]],
+) -> ResultT:
+    if type(factory) is not AsyncUnitOfWorkFactory or type(operation_id) is not UUID:
+        raise TypeError("exact restore factory and operation required")
+    if not isinstance(database, Path) or not callable(publish):
+        raise TypeError("restore database and publisher required")
+    if factory.terminal_cleanup_quarantined:
+        raise RuntimeError("sqlcipher_terminal_cleanup_quarantined")
+    caller = asyncio.current_task()
+    if caller is None:
+        raise RuntimeError("restore caller task required")
+    context: AbstractContextManager[LockedOwnershipStore] | None = None
+    ownership: LockedOwnershipStore | None = None
+    holder: PublisherLease | None = None
+    original: AsyncUnitOfWork | None = None
+    primary: BaseException | None = None
+    state = RestoreReconciliationState(operation_id)
+    completion = PublicationCompletion(state)
+    holder_registered = False
+    state_registered = False
+    result: ResultT
+    try:
+        context = OwnershipStore(database).locked()
+        ownership = context.__enter__()
+        holder = PublisherLease(context, ownership, factory, caller, state)
+        state.keepalive = holder
+        _PUBLISHER_LEASES.append(holder)
+        holder_registered = True
+        register_restore_state(state)
+        state_registered = True
+        # Both registrations precede fence/publication/projection SQL.
+        fence = ownership.fence("restore", operation_id)
+        if type(fence) is not OwnershipFence:
+            raise TypeError("exact ownership fence required")
+        result = await publish(completion, holder)
+        if holder.retained:
+            raise RuntimeError("restore_publisher_terminal_pending")
+        if not completion.completed():
+            raise RuntimeError("restore_publication_completion_required")
+        ownership.require_fenced()
+        original = factory()
+        holder.projection_original = original
+        await original.__aenter__()
+        await original.run_sync(lambda tx: project_restore_closure_in_tx(tx, fence=fence))
+        await original.commit()
+    except BaseException as error:
+        primary = error
+        state.error = error
+    finally:
+        if holder is not None and holder.retained:
+            state.terminal_quarantined = True
+            primary = _preserve(primary, RuntimeError("restore_publisher_terminal_pending"))
+            state.error = primary
+        if original is not None:
+            primary = await _close_original(original, primary)
+            state.error = primary
+            if not original.terminal_release_complete:
+                state.terminal_quarantined = True
+                factory._terminal_quarantine_original = original
+                if primary is None:
+                    primary = RuntimeError("restore_terminal_cleanup_incomplete")
+                state.error = primary
+                assert holder is not None and ownership is not None and context is not None
+                try:
+                    retained = _QuarantinedProjection(
+                        original, factory, caller, context, ownership, operation_id,
+                    )
+                    _QUARANTINED_PROJECTIONS.append(retained)
+                    factory.quarantine_original_uow(original)
+                except BaseException as error:
+                    primary = _preserve(primary, error)
+        if not state.terminal_quarantined:
+            if primary is None:
+                outcome = None if original is None else original.transaction_outcome
+                if (
+                    original is None or not original.terminal_release_complete
+                    or outcome is None or outcome.state != "committed"
+                    or outcome.exit_complete is not True
+                ):
+                    primary = RuntimeError("restore_projection_commit_not_acknowledged")
+            if ownership is not None and context is not None:
+                try:
+                    context.__exit__(
+                        None if primary is None else type(primary), primary,
+                        None if primary is None else primary.__traceback__,
+                    )
+                except BaseException as error:
+                    primary = _preserve(primary, error)
+    state.error = primary
+    classification_attached = primary is None
+    if primary is not None:
+        try:
+            mark_restore_failure(state, primary)
+            classification_attached = True
+        except BaseException as error:
+            primary = _preserve(primary, error)
+    if not state.terminal_quarantined and classification_attached:
+        if state_registered:
+            retire_restore_state(state)
+        if holder_registered:
+            assert holder is not None
+            _PUBLISHER_LEASES.remove(holder)
+    if primary is not None:
+        raise primary.with_traceback(primary.__traceback__)
+    return result
+
+
+_KNOWN_LEGACY_OWNERSHIP_HEADS = frozenset({
+    "0001_foundation", "0002_profiles_consent_enrollment",
+    "0003_biometric_template_enrollment_binding", "0004_authentication",
+    "0005_memory", "0006_timers", "0007_privacy_post_response_jobs",
+    "0008_prepared_mutations", "0009_lifecycle_action_results",
+    "0010_production_webauthn", "0011_local_presence_recovery",
+    "0012_managed_backups", "0013_restore_webauthn_challenge_compat",
+    "0014_argon2id_human_credentials", "0015_owner_action_sessions",
+    "0016_private_beta_child_trial_consent", "0017_failed_backup_creation",
+    "0018_owner_backup_page_index", "0019_child_memory_proposal_auth",
+    "0020_child_memory_record_auth", "0021_child_memory_locators",
+    "0022_owner_approval_evidence", "0023_search_status_lifecycle",
+})
+
+
+def require_known_legacy_negative_in_tx(tx: Any) -> None:
+    from tuntun_core.services.identity.capability_state import (
+        SEARCH_FEATURE_HEAD, SEARCH_VERSION_TABLE, capability_schema_inventory,
+        capability_schema_names,
+    )
+    rows = tx.exec_driver_sql(
+        "SELECT type,name FROM sqlite_master WHERE type IN ('table','view')"
+    ).fetchall()
+    names = {str(row[1]) for row in rows}
+    tables = {str(row[1]) for row in rows if row[0] == "table"}
+    if "installation_ownership" in names or "alembic_version" not in tables:
+        raise PermissionError("ownership_legacy_schema_invalid")
+    versions = tx.exec_driver_sql(
+        "SELECT substr(version_num,1,129),length(CAST(version_num AS BLOB)),"
+        "typeof(version_num) FROM alembic_version LIMIT 2"
+    ).fetchall()
+    if (
+        len(versions) != 1 or versions[0][2] != "text"
+        or type(versions[0][0]) is not str or not 1 <= versions[0][1] <= 128
+        or versions[0][0] not in _KNOWN_LEGACY_OWNERSHIP_HEADS
+    ):
+        raise PermissionError("ownership_legacy_schema_invalid")
+    inventory = capability_schema_inventory("search_capabilities", names)
+    if SEARCH_VERSION_TABLE not in tables:
+        if inventory:
+            raise PermissionError("ownership_legacy_schema_invalid")
+        return
+    expected = capability_schema_names("search_capabilities")
+    if inventory != expected or not expected.issubset(tables):
+        raise PermissionError("ownership_legacy_schema_invalid")
+    feature = tx.exec_driver_sql(
+        f"SELECT substr(version_num,1,129),length(CAST(version_num AS BLOB)),"
+        f"typeof(version_num) FROM {SEARCH_VERSION_TABLE} LIMIT 2"
+    ).fetchall()
+    if (
+        len(feature) != 1 or feature[0][2] != "text"
+        or feature[0][0] != SEARCH_FEATURE_HEAD
+        or feature[0][1] != len(SEARCH_FEATURE_HEAD.encode("utf-8"))
+    ):
+        raise PermissionError("ownership_legacy_schema_invalid")

```

## apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py

```diff
--- .superpowers/sdd/managed-restore-continuity-task-before/apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py	2026-09-24 01:52:54
+++ apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py	2026-09-24 01:59:09
@@ -23,24 +23,33 @@
 
 from pydantic import ValidationError
 from sqlalchemy import Engine
 from sqlalchemy.exc import IntegrityError as SqlAlchemyIntegrityError
 from sqlalchemy.exc import OperationalError as SqlAlchemyOperationalError
 from tuntun_contracts.actions import ActionReceipt
 from tuntun_contracts.budget import BudgetSettlementRequest
 from tuntun_contracts.memory import MemoryReadContext, MemoryRecord
 from tuntun_contracts.policy import AuthContext
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.connection import _registry_snapshot, open_sqlcipher
+from tuntun_core.adapters.sqlcipher.native_terminal import (
+    owned_connection,
+    publisher_cleanup_pending,
+)
+from tuntun_core.adapters.sqlcipher.restore_ownership import (
+    PublicationCompletion,
+    PublisherLease,
+    run_fenced_restore,
+)
 from tuntun_core.adapters.sqlcipher.identity_repositories import (
     finalize_revoked_subject_provider_calls_in_transaction,
 )
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.memory_projection import current_memory_owner_generation
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.config.secure_paths import ensure_private_directory
 from tuntun_core.domain.profile import Profile
 from tuntun_core.services.actions.approval_closure_port import ApprovalClosureHistoryPort
 from tuntun_core.services.budget.guard import BudgetGuard
 from tuntun_core.services.data_lifecycle.backup import (
     BackupCreateCommand,
@@ -4049,52 +4058,65 @@
         database = open_sqlcipher(snapshot, sqlcipher_key)
         try:
             rows = database.execute(
                 "SELECT id FROM subjects WHERE active=1 AND revoked_at IS NULL ORDER BY id"
             ).fetchall()
         finally:
             database.close()
         return tuple(_uuid_field(row[0], "backup content index row corrupt") for row in rows)
 
 
 class SqlBackupRestoreSwitcher:
     def __init__(
-        self, uow_factory: AsyncUnitOfWorkFactory, *, database_path: Path | None = None
+        self, uow_factory: AsyncUnitOfWorkFactory, *, database_path: Path
     ) -> None:
         if type(uow_factory) is not AsyncUnitOfWorkFactory:
             raise TypeError("SQL backup restore switcher requires exact unit-of-work factory")
+        if not isinstance(database_path, Path) or not database_path.is_absolute():
+            raise TypeError("restore database path must be absolute")
         self._uow_factory = uow_factory
         self._engine: Engine = uow_factory._engine
         self._database_path = database_path
 
     async def atomic_restore(
         self, backup_id: UUID, verified: VerifiedBackup
     ) -> BackupRestoreReceipt:
-        if type(backup_id) is not UUID:
-            raise TypeError("backup id must be exact UUID")
-        if type(verified) is not VerifiedBackup:
-            raise TypeError("verified backup must be exact")
-        await self._uow_factory.run_exclusive_sync(
-            lambda engine: self._replace_database_sync(engine, verified)
-        )
-        return BackupRestoreReceipt(
-            backup_id=backup_id,
-            manifest_sha256=verified.manifest.manifest_sha256,
-            verified=verified,
-            provider_credentials_restored=False,
-            tls_credentials_restored=False,
+        if type(backup_id) is not UUID or type(verified) is not VerifiedBackup:
+            raise TypeError("restore arguments must be exact")
+
+        async def publish(
+            completion: PublicationCompletion, publisher_lease: PublisherLease,
+        ) -> BackupRestoreReceipt:
+            def replace(engine: Engine) -> None:
+                self._replace_database_sync(engine, verified)
+                completion.mark_completed()
+
+            await self._uow_factory.run_exclusive_sync(
+                replace, _publisher_lease=publisher_lease,
+            )
+            return BackupRestoreReceipt(
+                backup_id=backup_id,
+                manifest_sha256=verified.manifest.manifest_sha256,
+                verified=verified,
+                provider_credentials_restored=False,
+                tls_credentials_restored=False,
+            )
+
+        return await run_fenced_restore(
+            database=self._database_path, factory=self._uow_factory,
+            operation_id=backup_id, publish=publish,
         )
 
     def _replace_database_sync(self, engine: Engine, verified: VerifiedBackup) -> None:
-        target = self._database_path or self._database_path_sync()
+        target = self._database_path
         ensure_private_directory(target.parent)
         backup = target.with_name(f".{target.name}.{uuid4().hex}.rollback")
         staging = target.with_name(f".{target.name}.{uuid4().hex}.restore")
         backup_identity: _RestoreDatabaseIdentity | None = None
         published_identity: _RestoreDatabaseIdentity | None = None
         cleanup_target_sidecars = True
         discard_rollback_backup = True
         self._prepare_target_for_restore(engine, target)
         staged = stage_verified_backup_snapshot(
             verified,
             staging,
             invalid_code="restore_verified_snapshot_invalid",
@@ -4113,24 +4135,28 @@
                 staged.require_published_at(target)
                 published_identity = _restore_database_identity(
                     target,
                     invalid_code="restore_target_invalid",
                 )
                 _fsync_file_and_parent(target)
                 self._verify_restored_target(engine, target)
                 staged.require_published_at(target)
                 with suppress(OSError):
                     backup.unlink()
                 backup_identity = None
             except BaseException as error:
+                if publisher_cleanup_pending():
+                    cleanup_target_sidecars = False
+                    discard_rollback_backup = False
+                    raise
                 staged.unlink_if_named()
                 if backup_identity is not None and backup.exists():
                     try:
                         if _restore_target_replaced(target, published_identity):
                             cleanup_target_sidecars = False
                             discard_rollback_backup = False
                             error.add_note(
                                 "restore rollback skipped because target identity changed"
                             )
                         elif _restore_database_identity_matches(backup, backup_identity):
                             with suppress(FileNotFoundError):
                                 target.unlink()
@@ -4174,40 +4200,31 @@
             _checkpoint_sqlcipher_wal(engine)
             _reject_active_sqlcipher_connections(target)
         engine.dispose()
         _reject_active_sqlcipher_connections(target)
         _unlink_sqlcipher_sidecars(target)
 
     def _verify_restored_target(self, engine: Engine, target: Path) -> None:
         engine.dispose()
         _reject_active_sqlcipher_connections(target)
         _checkpoint_sqlcipher_wal(engine)
         engine.dispose()
 
-    def _database_path_sync(self) -> Path:
-        with self._engine.connect() as connection:
-            row = connection.exec_driver_sql("PRAGMA database_list").fetchone()
-        if row is None or len(row) < 3 or type(row[2]) is not str or not row[2]:
-            raise ManagedBackupReconciliationPending("database_path_unavailable")
-        path = Path(row[2])
-        if not path.is_absolute():
-            raise ManagedBackupReconciliationPending("database_path_unavailable")
-        return path
-
-
 def _checkpoint_sqlcipher_wal(engine: Engine) -> None:
     try:
-        with engine.connect() as connection:
+        with owned_connection(engine) as connection:
             row = connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
     except SqlAlchemyOperationalError as error:
+        if publisher_cleanup_pending():
+            raise
         raise PermissionError("restore_active_sqlcipher_connections") from error
     if row is not None and len(row) >= 1 and row[0] != 0:
         raise PermissionError("restore_active_sqlcipher_connections")
 
 
 def _reject_active_sqlcipher_connections(path: Path) -> None:
     snapshot = _registry_snapshot(path)
     if snapshot is None:
         return
     if snapshot.active or snapshot.initializing or snapshot.failed_closes:
         raise PermissionError("restore_active_sqlcipher_connections")
 

```

## apps/core/src/tuntun_core/services/data_lifecycle/restore_reconciliation.py

```diff
--- /dev/null	2026-09-24 02:02:17
+++ apps/core/src/tuntun_core/services/data_lifecycle/restore_reconciliation.py	2026-09-24 01:56:17
@@ -0,0 +1,65 @@
+from __future__ import annotations
+
+from dataclasses import dataclass
+from uuid import UUID
+
+_SEAL = object()
+_ATTRIBUTE = "_tuntun_restore_projection_failure"
+
+
+class RestoreReconciliationState:
+    def __init__(self, operation_id: UUID) -> None:
+        self.operation_id = operation_id
+        self.publication_completed = False
+        self.terminal_quarantined = False
+        self.error: BaseException | None = None
+        self.keepalive: object | None = None
+
+
+_RESTORE_STATES: list[RestoreReconciliationState] = []
+
+
+def register_restore_state(state: RestoreReconciliationState) -> None:
+    _RESTORE_STATES.append(state)
+
+
+def retire_restore_state(state: RestoreReconciliationState) -> None:
+    if state.terminal_quarantined:
+        raise RuntimeError("restore_quarantine_is_permanent")
+    _RESTORE_STATES.remove(state)
+    state.keepalive = None
+
+
+@dataclass(frozen=True, slots=True)
+class _ProjectionFailure:
+    seal: object
+    operation_id: UUID
+    publication_completed: bool
+    terminal_quarantined: bool
+
+
+def mark_restore_failure(state: RestoreReconciliationState, error: BaseException) -> None:
+    # The original reference precedes optional allocation and attribute attachment.
+    state.error = error
+    marker = _ProjectionFailure(
+        _SEAL, state.operation_id, state.publication_completed, state.terminal_quarantined,
+    )
+    BaseException.__setattr__(error, _ATTRIBUTE, marker)
+
+
+def restore_requires_reconciliation(error: BaseException) -> bool:
+    # No tuple/snapshot/callback allocation precedes the fail-closed fallback.
+    for state in _RESTORE_STATES:
+        if state.error is error and (
+            state.publication_completed or state.terminal_quarantined
+        ):
+            return True
+    try:
+        marker = BaseException.__getattribute__(error, _ATTRIBUTE)
+    except AttributeError:
+        return False
+    return (
+        type(marker) is _ProjectionFailure
+        and marker.seal is _SEAL
+        and (marker.publication_completed or marker.terminal_quarantined)
+    )

```

## apps/core/src/tuntun_core/services/data_lifecycle/backup.py

```diff
--- .superpowers/sdd/managed-restore-continuity-task-before/apps/core/src/tuntun_core/services/data_lifecycle/backup.py	2026-09-24 01:52:55
+++ apps/core/src/tuntun_core/services/data_lifecycle/backup.py	2026-09-24 01:59:16
@@ -867,24 +867,29 @@
                 or receipt.manifest_sha256 != command.manifest_sha256
                 or receipt.verified != verified
             ):
                 raise PermissionError("backup_restore_receipt_mismatch")
             if receipt.provider_credentials_restored or receipt.tls_credentials_restored:
                 raise PermissionError("restore_imported_prohibited_credentials")
             await self._catalog.mark_restored(
                 command.backup_id,
                 restore_id=command.idempotency_key,
             )
             return receipt
         except BaseException as error:
+            from tuntun_core.services.data_lifecycle.restore_reconciliation import (
+                restore_requires_reconciliation,
+            )
+            if restore_requires_reconciliation(error):
+                raise
             try:
                 await self._catalog.mark_failed(
                     command.backup_id,
                     type(error).__name__,
                     restore_id=command.idempotency_key,
                 )
             except Exception:
                 error.add_note("backup failure state persistence failed")
             raise
 
     async def read_private_key_again(self, recipient_id: str) -> None:
         _require_token(recipient_id, "recovery recipient id")

```

## apps/core/src/tuntun_core/bootstrap/action_memory.py

```diff
--- .superpowers/sdd/managed-restore-continuity-task-before/apps/core/src/tuntun_core/bootstrap/action_memory.py	2026-09-24 01:52:56
+++ apps/core/src/tuntun_core/bootstrap/action_memory.py	2026-09-24 01:59:30
@@ -370,24 +370,25 @@
             raise PermissionError("backup_owner_presence_receipt_mismatch")
         observation = await console.observe()
         return await local_presence.issue(observation, auth.binding)
 
     return issue
 
 
 def build_backup_external_action_provider(
     keys: Task1IdentityKeyBundle,
     *,
     receipts: ProductionActionReceiptFactory,
     destination_root: Path,
+    database_path: Path | None = None,
     async_uow_factory: AsyncUnitOfWorkFactory | None = None,
     clock: ClockPort | None = None,
     secret_provider: SecretProvider | None = None,
     switcher: BackupSwitcherPort | None = None,
     backups: BackupOperationsPort | None = None,
 ) -> BackupExternalActionProvider:
     if (
         type(keys) is not Task1IdentityKeyBundle
         or type(receipts) is not ProductionActionReceiptFactory
     ):
         raise TypeError("backup provider production composition incomplete")
     if not isinstance(destination_root, Path) or not destination_root.is_absolute():
@@ -397,25 +398,27 @@
         if type(backup_id) is not UUID:
             raise TypeError("backup destination id must be exact UUID")
         return destination_root / f"{backup_id}.ttbk"
 
     if backups is None:
         if (
             type(async_uow_factory) is not AsyncUnitOfWorkFactory
             or clock is None
             or secret_provider is None
         ):
             raise TypeError("backup provider production composition incomplete")
         if switcher is None:
-            switcher = SqlBackupRestoreSwitcher(async_uow_factory)
+            if not isinstance(database_path, Path) or not database_path.is_absolute():
+                raise TypeError("backup restore database path must be absolute")
+            switcher = SqlBackupRestoreSwitcher(async_uow_factory, database_path=database_path)
         local_presence = _build_local_presence_service(
             async_uow_factory=async_uow_factory,
             clock=clock,
             keys=keys,
         )
         backups = BackupService(
             database=SqlDatabaseMaintenance(
                 async_uow_factory,
                 snapshot_root=destination_root / ".online-snapshots",
             ),
             keys=SecretProviderBackupKeyProvider(secret_provider, keys),
             recipients=SqlBackupRecipientRepository(async_uow_factory, clock=clock.now),

```

## apps/core/src/tuntun_core/bootstrap/container.py

```diff
--- .superpowers/sdd/managed-restore-continuity-task-before/apps/core/src/tuntun_core/bootstrap/container.py	2026-09-24 01:52:57
+++ apps/core/src/tuntun_core/bootstrap/container.py	2026-09-24 01:59:33
@@ -2951,24 +2951,25 @@
                 )
             install_lifecycle_external_action_provider(
                 action_memory.action_provider_registry,
                 lifecycle_provider,
             )
             require_lifecycle_external_action_provider_ready(
                 action_memory.action_provider_registry,
             )
             backup_provider = build_backup_external_action_provider(
                 task1_keys,
                 receipts=action_memory.action_receipts,
                 destination_root=configured_state_root / "backups",
+                database_path=configured_state_root / _PRODUCTION_DATABASE_NAME,
                 async_uow_factory=sqlcipher_uow_factory,
                 clock=clock,
                 secret_provider=secrets,
             )
             install_backup_external_action_provider(
                 action_memory.action_provider_registry,
                 backup_provider,
             )
             require_backup_external_action_provider_ready(
                 action_memory.action_provider_registry,
             )
             container = cls(

```

