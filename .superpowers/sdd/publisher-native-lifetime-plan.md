# Exact original SQLCipher lifetime repair implementation plan

2026-09-24 ROOT status: standalone Task1 is implemented and accepted source/offline;
see native-original-terminal-task-1-root-acceptance.md (92 tests, statics, v2 review).
Actual accepted source plus original brief supplements and review-fix brief supersede
the historical Task1 code below, including rejected-original retention and exception
cause preservation. Do not replay Task1. All deferred publisher/restore/readback
integration is still unaccepted; native-restore-integration-reconciliation.md records
the necessary dependency/order/test corrections before further dispatch.

> **For agentic workers:** Use superpowers:executing-plans to implement this finite prerequisite. ROOT retains runtime ownership until explicitly transferred. This document is source-only; no tests, imports, native code, Git, formatter or installed commands were run to prepare it.

**Goal:** Prevent publication, rollback, positive readiness, and async admission release while the exact qualified native connection that performed the operation still owns its path guard.

**Architecture:** One private `NativeTerminal` captures the qualified connection and its original guard before fallible initialization. UnitOfWork and short connection scopes share this terminal. Restore publication additionally binds it to the factory's admitted invocation and a pre-registered installation-lease holder; pending native cleanup denies file mutation and permanently quarantines factory admission.

**Tech Stack:** Existing Python, SQLAlchemy NullPool, sqlcipher3, asyncio single-worker executor, pytest synthetic temporary encrypted fixtures.

## Global constraints

- No new authority, reset, unquarantine, public terminal flag, signer or installed listener.
- Preserve original error/cancellation identity. Retain exact original resources; never reopen to prove release.
- Registry snapshots remain negative rejection only. No terminal inference from wrapper.closed, worker return, missing filenames, counts or timeouts.
- Three bounded explicit terminal attempts; a wrapper may already have attempted native close. No unbounded retry or parked async task.
- Keep file identities, digests, finalization, historical-schema policy and existing ordinary auth unchanged except necessary pending-native cleanup suppression.
- Tests use temporary paths, synthetic keys and explicit events; no installed DB, Keychain, actual credentials, clocks, network, robot or VPN.
- Existing terminal-quarantine and projection changes in the recovery appendix are dependencies, not duplicated alternatives. This plan repairs their underlying sync.closed evidence too.

## Source diagnosis

`QualifiedSQLCipherConnection.close()` clears `_path_guard` only after native close, reservation release and owned-parent close. SQLAlchemy NullPool may catch/log its DBAPI close failure and still finish `Connection.close()`. Consequently `UnitOfWork._terminate()` currently marks `_closed=True` without native evidence; `AsyncUnitOfWork._release_terminal_ownership()` trusts that value. `_checkpoint_sqlcipher_wal()` similarly loses the original inside `with engine.connect()`. `_replace_database_sync()` then rolls back/unlinks target, rollback copy and sidecars despite a surviving original guard. Direct `probe_storage()` propagates close failure, but loses the connection while CLI restore's exception handler unlinks staging. Initialization has the same hazard before `engine.connect()` returns a wrapper.

No major policy decision is needed. ROOT agreed that fixing sync.closed with the same primitive is required so projection's async terminal acknowledgement becomes truthful.

The installed SQLAlchemy source distinguishes wrapper failure before release from swallowed DBAPI failure after release. In `.venv/lib/python3.12/site-packages/sqlalchemy/engine/base.py`, `Connection.close` at line 1221 closes its transaction before releasing `_dbapi_connection` (lines 1246–1271). `RootTransaction._close_impl` at line 2720 may raise from rollback before `Connection.close` reaches that release. `Connection.closed` at line 538 means `_dbapi_connection is None and not __can_reconnect`; it describes wrapper release only. In `.venv/lib/python3.12/site-packages/sqlalchemy/pool/base.py`, `_close_connection` at line 363 catches/logs ordinary DBAPI close exceptions. Therefore a raised wrapper close while `wrapper.closed` is false must retain the live native for the original wrapper's retry; direct native retry is allowed only after wrapper close returns or that actual wrapper is closed. Even then native terminal acknowledgement still requires every original guard stage.

## File map

- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/connection.py`: private capture hook immediately after guard binding, plus preserve the captured guard in cleanup errors.
- Create `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py`: the single native terminal, short scopes and typed publisher invocation.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py`: retain terminal before connect; close/closed derive from it.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py`: optional owned publisher admission and permanent fail-fast quarantine. Existing async transaction/facade rules remain.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`: short owned checkpoint scope and pending-native rollback suppression.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/probe.py`: short owned direct-native scope.
- Modify `apps/core/src/tuntun_core/cli/commands/storage_probe.py`: pending-native cleanup suppression.
- Modify planned `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py`: pre-register lease holder and pass it to the admitted publisher; skip projection/scope disposal while retained.
- Modify planned `apps/core/src/tuntun_core/deploy/installation_ownership.py`: readback uses repaired UnitOfWork and retains its terminal.
- Modify only `_ScriptedConnection` support in `tests/integration/storage/test_transactions.py` to supply its concrete driver-proxy shape; no production permissive fallback.
- Create `tests/integration/storage/test_native_terminal_lifetime.py`; add connected publisher coverage to the recovery appendix's planned `tests/integration/data_lifecycle/test_installation_restore_ownership.py`.

## Task 1: Capture and truthful terminal, including initialization

This task is independently executable now: implement only `connection.py`, the standalone `NativeTerminal`/`preserve` portion of `native_terminal.py`, `unit_of_work.py`, the exact scripted-fixture shape below, and `tests/integration/storage/test_native_terminal_lifetime.py`. The primitive imports no continuity/projection module. Do not implement `PublisherInvocation`, `owned_connection`, publisher state/imports, factory publisher wiring or positive readback in this standalone step; those are explicitly deferred integration sections.

**Interfaces:** `NativeTerminal.capture()` scopes the existing opener, `attach(wrapper)` records its SQLAlchemy wrapper, `close_once()` retries only its original, `complete` checks original guard stages, and `primary` retains original failure. Short scopes own exactly three calls to `close_once`; UnitOfWork makes one per existing close invocation so the appendix's three original `aclose()` attempts remain meaningful.

- [ ] Add `Callable` and `ContextVar` imports to `connection.py`; place the following declaration **after the complete QualifiedSQLCipherConnection class**, before `_CHECKPOINTS`:

```python
from collections.abc import Callable
from contextvars import ContextVar

_native_capture: ContextVar[Callable[[QualifiedSQLCipherConnection], None] | None] = (
    ContextVar("sqlcipher_native_capture", default=None)
)
```

The global is resolved when `_bind_path_guard` runs, after module initialization. In `_bind_path_guard`, after `self._path_guard = guard`, add:

```python
        observer = _native_capture.get()
        if observer is not None:
            observer(self)
```

When constructing `SQLCipherCleanupError` in `open_sqlcipher`, replace its last `guard` argument with:

```python
                        connection._path_guard
                        if isinstance(connection, QualifiedSQLCipherConnection)
                        else guard,
```

No guard release/open behavior changes. Capturing occurs before the first keyed read, including when SQLAlchemy never returns a wrapper. The original cleanup error still owns its original connection.

- [ ] Create standalone `native_terminal.py` with this complete body, ending at `NativeTerminal.close_once`:

```python
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from threading import get_ident

from sqlalchemy.engine import Connection

from .connection import (
    DatabasePathGuard, QualifiedSQLCipherConnection, _native_capture,
)


def preserve(primary: BaseException | None, error: BaseException) -> BaseException:
    if primary is None:
        return error
    if primary is not error:
        BaseException.add_note(primary, "additional original native cleanup failure")
    return primary


class NativeTerminal:
    def __init__(self) -> None:
        self.native: QualifiedSQLCipherConnection | None = None
        self.guard: DatabasePathGuard | None = None
        self.wrapper: Connection | None = None
        self.primary: BaseException | None = None
        self.thread: int | None = None
        self.failed = False
        self._wrapper_complete = False

    def _capture(self, native: QualifiedSQLCipherConnection) -> None:
        if type(native) is not QualifiedSQLCipherConnection or self.native is not None:
            raise RuntimeError("exact_single_native_original_required")
        # Assign original resources before any subsequent validation can fail.
        self.native = native
        self.guard = native._path_guard
        self.thread = get_ident()
        if self.guard is None:
            raise RuntimeError("original_native_guard_required")

    @contextmanager
    def capture(self) -> Iterator[None]:
        token = _native_capture.set(self._capture)
        try:
            yield
        finally:
            _native_capture.reset(token)

    def attach(self, wrapper: Connection) -> None:
        self.wrapper = wrapper

    @property
    def complete(self) -> bool:
        if self.native is None:
            # No qualified handle was ever returned to the guarded opener.
            return self.wrapper is None or self._wrapper_complete
        guard = self.guard
        return (
            guard is not None
            and self.native._path_guard is None
            and guard.reservation.released
            and guard._registry_released
            and guard._closed
            and (self.wrapper is None or self._wrapper_complete)
        )

    def close_once(self) -> None:
        if self.thread is not None and self.thread != get_ident():
            raise RuntimeError("native_original_worker_required")
        error: BaseException | None = None
        if self.wrapper is not None and not self._wrapper_complete:
            try:
                self.wrapper.close()
            except BaseException as failure:
                error = failure
                # A wrapper that still owns its transaction must retry first.
                # closed here proves only wrapper release, never native release.
                if self.wrapper.closed:
                    self._wrapper_complete = True
            else:
                self._wrapper_complete = True
        native = self.native
        wrapper_released = self.wrapper is None or self._wrapper_complete
        if wrapper_released and native is not None and native._path_guard is not None:
            try:
                native.close()
            except BaseException as failure:
                error = preserve(error, failure)
        if error is None and not self.complete:
            error = RuntimeError("original_native_terminal_incomplete")
        if error is not None:
            self.failed = True
            self.primary = preserve(self.primary, error)
            raise error
```

### Deferred connected scope additions — not part of standalone implementation

Only when executing Task 2, append the following code to `native_terminal.py` and add these imports. `PublisherInvocation` contains the same terminal, not another close implementation. Skip this entire subsection during standalone implementation; continue at “Standalone UnitOfWork and fixture wiring” below.

```python
from collections.abc import Callable
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from .connection import open_sqlcipher


_publisher: ContextVar[PublisherInvocation | None] = ContextVar(
    "sqlcipher_publisher_original", default=None
)


class PublisherInvocation:
    def __init__(self, factory: object, owner: object, lease: Any) -> None:
        self.factory = factory
        self.owner = owner
        self.lease = lease
        self.original: NativeTerminal | None = None
        self.pending: NativeTerminal | None = None
        self.worker: int | None = None
        self.finished = False

    @contextmanager
    def worker_scope(self) -> Iterator[None]:
        if self.worker is not None or self.finished:
            raise RuntimeError("publisher_invocation_already_started")
        self.worker = get_ident()
        token = _publisher.set(self)
        try:
            yield
        finally:
            self.finished = True
            _publisher.reset(token)

    def issue(self) -> NativeTerminal:
        if self.worker != get_ident() or self.finished or self.pending is not None:
            raise RuntimeError("active_publisher_worker_required")
        if self.original is not None and not self.original.complete:
            raise RuntimeError("publisher_original_still_active")
        self.original = NativeTerminal()
        return self.original

    def retain_unreleased(self, original: NativeTerminal) -> None:
        if (
            type(original) is not NativeTerminal
            or self.original is not original
            or self.worker != get_ident()
            or self.finished
            or original.native is None
            or original.complete
            or not original.failed
        ):
            raise RuntimeError("failed_original_publisher_required")
        # Set deny state before any observer code. The already registered lease
        # owns this invocation, so observer failure cannot release it.
        self.pending = original
        self.lease.retain_unreleased(original)


def publisher_cleanup_pending() -> bool:
    invocation = _publisher.get()
    return invocation is not None and invocation.pending is not None


@contextmanager
def owned_connection(
    engine: Engine | None = None, *, path: Path | None = None,
    key: bytes | None = None,
    retain_unreleased: Callable[[NativeTerminal], None] | None = None,
) -> Iterator[Any]:
    invocation = _publisher.get()
    original = NativeTerminal() if invocation is None else invocation.issue()
    if invocation is None:
        # Registration happens before opening, including standalone diagnostics
        # and an explicit deny-only observer that might itself raise.
        _unscoped_originals.append(original)
    primary: BaseException | None = None
    try:
        with original.capture():
            if engine is not None:
                connection = engine.connect()
                original.attach(connection)
            else:
                if path is None or key is None:
                    raise TypeError("native path and key required")
                connection = open_sqlcipher(path, key)
        yield connection
    except BaseException as error:
        primary = error
        original.primary = error
    finally:
        for _ in range(3):
            try:
                original.close_once()
            except BaseException as error:
                primary = preserve(primary, error)
            if original.complete:
                break
        if not original.complete:
            primary = preserve(primary, RuntimeError("original_native_terminal_incomplete"))
            original.primary = primary
            try:
                if invocation is not None:
                    invocation.retain_unreleased(original)
                elif retain_unreleased is not None:
                    retain_unreleased(original)
            except BaseException as error:
                primary = preserve(primary, error)
        elif invocation is None:
            _unscoped_originals.remove(original)
    if primary is not None:
        raise primary


# Ordinary standalone diagnostics have no installation lease. A failed diagnostic
# still retains its exact original rather than letting native __del__ become proof.
_unscoped_originals: list[NativeTerminal] = []
```

`complete` requires native guard stages whenever a native was captured. The no-native branch supports existing non-SQLCipher UnitOfWork fixtures; it must never be used to bypass capture on production SQLCipher connections. Add an exact returned-native identity check in the `owned_connection` opening block immediately before `yield`:

```python
        returned_native = (
            connection.connection.driver_connection if engine is not None else connection
        )
        if type(returned_native) is not QualifiedSQLCipherConnection or (
            original.native is not returned_native
        ):
            raise RuntimeError("original_qualified_capture_required")
```

### Standalone UnitOfWork and fixture wiring

- [ ] Before `_ScriptedConnection` in `tests/integration/storage/test_transactions.py`, add this complete test-only proxy:

```python
class _ScriptedDriverProxy:
    def __init__(self) -> None:
        self.driver_connection = object()
```

In `_ScriptedConnection.__init__`, immediately after `self.closed = False`, add:

```python
        self.connection = _ScriptedDriverProxy()
```

This gives the existing intentionally nonnative fixture the concrete `connection.driver_connection` shape. Its close behavior, failure ordering, counters and every test assertion remain unchanged. Production still unconditionally reads the real wrapper's driver connection and requires identity with any returned qualified native; do not use `getattr`, `hasattr`, exception swallowing or a permissive acquisition fallback to accommodate the fixture.

- [ ] In UnitOfWork import `NativeTerminal` and `QualifiedSQLCipherConnection`, initialize `self._native_terminal = NativeTerminal()`, replace the first connection-acquisition try/except in `__enter__` with:

```python
        try:
            with self._native_terminal.capture():
                self.connection = self.engine.connect()
                self._native_terminal.attach(self.connection)
            returned_native = self.connection.connection.driver_connection
            if isinstance(returned_native, QualifiedSQLCipherConnection) and (
                self._native_terminal.native is not returned_native
            ):
                raise RuntimeError("original_qualified_capture_required")
        except BaseException as error:
            primary = self._terminate(error)
            assert primary is not None
            raise primary
```

Replace the later `__enter__` BEGIN-failure cleanup block with:

```python
        except BaseException as error:
            primary = self._terminate(error)
            assert primary is not None
            raise primary
```

Replace `_terminate` entirely:

```python
    def _terminate(self, primary: BaseException | None) -> BaseException | None:
        if primary is not None:
            self._native_terminal.primary = primary
        if self.connection is not None and self._begun and not self._finished:
            try:
                self.rollback()
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    _record_cleanup_failure(primary, "rollback", error)
        if not self._closed:
            try:
                self._native_terminal.close_once()
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    _record_cleanup_failure(primary, "close", error)
            if self._native_terminal.complete:
                self._closed = True
                self._record_closed_outcome()
        return primary
```

No other outcome/commit/facade code changes. Initialization failure with a captured native can no longer set closed until that original is released. Existing AsyncUnitOfWork admission stays owned because sync.closed remains false.

### Deferred positive-readback wiring after its continuity module exists

This section is not part of Task 1's standalone gate. Replace the planned positive `_readback` body with the following; preserve existing positive lease pre-registration before SQL:

```python
def _readback(engine: Engine, intent: OwnershipIntent, lease: _PositiveLease) -> None:
    original = UnitOfWork(engine)
    primary: BaseException | None = None
    try:
        with original:
            require_exact_genesis_in_tx(original, intent)
    except BaseException as error:
        primary = error
    for _ in range(3):
        if original.closed:
            break
        try:
            original.close()
        except BaseException as error:
            primary = preserve(primary, error)
    if not original.closed:
        # Exact terminal also retains wrapper, native, guard and primary.
        lease._pending_native = original._native_terminal
        try:
            lease.retain_unreleased((original, original._native_terminal, engine))
        except BaseException as error:
            primary = preserve(primary, error)
        primary = preserve(primary, RuntimeError("ownership_original_cleanup_incomplete"))
    if primary is not None:
        raise primary
```

Import `NativeTerminal, preserve` from `native_terminal`. Ready signing/publication remains after this function returns successfully. Add `self._pending_native: NativeTerminal | None = None` to `_PositiveLease.__init__` and replace its quarantined property's return with `return self._pending_native is not None or bool(self._retained)`. Its existing pre-registration now retains the terminal even if tuple retention raises. This deny-only slot is never cleared.

## Task 2: Factory-issued publisher ownership and lease retention

**Interfaces:** Preserve existing `run_exclusive_sync(operation)` callers. Add keyword-only `_publisher_lease: PublisherLease | None = None`. Only restore's already-held lease helper supplies it. The invocation is issued inside admitted factory execution, not by a caller boolean or a surrogate UoW.

- [ ] Add this holder to planned `restore_ownership.py`, importing `PublisherInvocation, NativeTerminal` and `TracebackType`. Register it before any publication SQL; no callback appends after native failure.

```python
_PUBLISHER_LEASES: list[PublisherLease] = []


class PublisherLease:
    def __init__(self, context: Any, ownership: Any) -> None:
        self.context = context
        self.ownership = ownership
        self.invocation: PublisherInvocation | None = None
        self.original: NativeTerminal | None = None

    @property
    def retained(self) -> bool:
        invocation = self.invocation
        return self.original is not None or (
            invocation is not None and invocation.pending is not None
        )

    def retain_unreleased(self, original: NativeTerminal) -> None:
        self.original = original
```

Immediately after acquiring ownership in `run_fenced_restore`, create the holder and append it before fencing or native work; define `publisher_lease: PublisherLease | None = None` before the try. The append can fail before publication safely:

```python
        publisher_lease = PublisherLease(ownership_context, ownership)
        _PUBLISHER_LEASES.append(publisher_lease)
```

Change its `publish` annotation to `Callable[[PublicationCompletion, PublisherLease], Awaitable[ResultT]]`, and its call to `result = await publish(completion, publisher_lease)`. Immediately after that call reject retained publication even if publisher swallowed its exception:

```python
        if publisher_lease.retained:
            raise RuntimeError("restore_publisher_terminal_pending")
```

At the **start** of its existing finally block, before original-UoW closure, insert:

```python
        if publisher_lease is not None and publisher_lease.retained:
            quarantined = True
            primary = _preserve(primary, RuntimeError("restore_publisher_terminal_pending"))
```

The existing `if not quarantined` branches now skip projection scope cleanup and ownership-context exit. When ordinary ownership-context exit succeeds, remove the pre-registered holder:

```python
                if publisher_lease is not None:
                    _PUBLISHER_LEASES.remove(publisher_lease)
```

Place that removal after `ownership_context.__exit__` inside its try. If exit raises, the holder stays retained. The private `_mark_failure` already propagates terminal_quarantined into reconciliation classification, so catalog/rollback gates need no new status format.

- [ ] In AsyncUnitOfWorkFactory initialize:

```python
        self._active_publisher: PublisherInvocation | None = None
        self._publisher_quarantine: PublisherInvocation | None = None
```

Import `PublisherInvocation` from `native_terminal`. Add these methods:

```python
    def _require_no_publisher_quarantine(self) -> None:
        if self._publisher_quarantine is not None:
            raise RuntimeError("sqlcipher_publisher_terminal_quarantined")

    def quarantine_original_publisher(self, invocation: PublisherInvocation) -> None:
        self._require_loop()
        original = invocation.pending if type(invocation) is PublisherInvocation else None
        if (
            type(invocation) is not PublisherInvocation
            or self._active_publisher is not invocation
            or invocation.factory is not self
            or invocation.owner is not asyncio.current_task()
            or self._active_owner is not invocation.owner
            or not invocation.finished
            or original is None
            or original is not invocation.original
            or original.native is None
            or original.complete
            or not original.failed
            or not invocation.lease.retained
        ):
            raise RuntimeError("failed_issued_publisher_original_required")
        self._publisher_quarantine = invocation
```

Call `_require_no_publisher_quarantine()` first in `_ensure_entry_allowed()` and immediately after `_require_loop()` in factory `aclose()`. Preserve separate appendix original-UoW quarantine checks. Include publisher quarantine in `terminal_cleanup_quarantined`'s result so public helper fail-fast includes both causes.

- [ ] Extend `run_exclusive_sync` signature with `_publisher_lease: Any | None = None` (the private holder's protocol crosses a module cycle; don't import `restore_ownership` here). Preserve the existing cancellation-drain/result handling exactly. Inside the admitted try, after `_ensure_entry_allowed()` and before submission, use:

```python
            invocation: PublisherInvocation | None = None
            if _publisher_lease is not None:
                invocation = PublisherInvocation(self, owner, _publisher_lease)
                self._active_publisher = invocation
                _publisher_lease.invocation = invocation

            def invoke() -> ResultT:
                if invocation is None:
                    return operation(self._engine)
                with invocation.worker_scope():
                    return operation(self._engine)

            loop = asyncio.get_running_loop()
            worker_call = loop.run_in_executor(self._executor, invoke)
```

Declare `invocation = None` before the outer try as well, so every error path can use it. In the current finally, replace unconditional owner release/unlock with:

```python
            if invocation is not None and invocation.pending is not None:
                # The lease was retained in the worker before file cleanup.
                # Keep admission claimed even if this validation itself fails.
                self.quarantine_original_publisher(invocation)
            else:
                self._active_publisher = None
                self._active_owner = None
                self._transaction_lock.release()
```

To preserve original exception/cancellation if the quarantine validation raises, wrap just the validation call and record it on the propagating exception using `sys.exception()` and existing `_record_cleanup_failure`; install deny state **before** calling validation:

```python
                self._publisher_quarantine = invocation
                primary = sys.exception()
                try:
                    self.quarantine_original_publisher(invocation)
                except BaseException as error:
                    if primary is None:
                        raise
                    _record_cleanup_failure(primary, "publisher quarantine", error)
```

The preassignment is internal conservative denial, not public admission/terminal proof. Public quarantine method still rejects forged, cross-factory, cross-task, active, unfailed and completed originals. Later test-only physical cleanup must never clear quarantine or reopen admission.

- [ ] In every appendix `publish` closure add second parameter `publisher_lease: PublisherLease`. For managed and synchronous CLI exclusive publisher calls pass `_publisher_lease=publisher_lease`. The fresh-Mac async publisher does not open native SQL during its existing file publication; it accepts the holder but does not invent a native invocation. Its projection continues through repaired UnitOfWork.

Managed call becomes:

```python
            await self._uow_factory.run_exclusive_sync(
                replace, _publisher_lease=publisher_lease
            )
```

The main plan's `restore_with_sql_closure` currently runs `publish()` directly in its async caller. Replace its nested `publication` function completely with this worker-owned version:

```python
        async def publication(
            completion: PublicationCompletion, publisher_lease: PublisherLease
        ) -> None:
            def invoke(engine: Engine) -> None:
                del engine
                publish()
                completion.mark_completed()

            await factory.run_exclusive_sync(
                invoke, _publisher_lease=publisher_lease
            )
```

Import `Engine` for this annotation. The rest of that synchronous wrapper remains unchanged. The source/staging probes now run inside admitted native ownership and `asyncio.run` cannot lead to projection after their failure.

## Task 3: Guard actual file mutation boundaries

- [ ] Import `owned_connection, publisher_cleanup_pending` in the lifecycle adapter. Replace only `with engine.connect() as connection:` in `_checkpoint_sqlcipher_wal` with:

```python
        with owned_connection(engine) as connection:
```

Also use this short scope in `_database_path_sync` if that method remains reachable. Configured production database paths continue to avoid discovery entirely. Keep operational-error translation, WAL busy rejection, registry negative checks, disposal and all existing identity checks.

- [ ] At the **first statement** in `_replace_database_sync`'s inner `except BaseException as error`, before `staged.unlink_if_named()`, add:

```python
                if publisher_cleanup_pending():
                    cleanup_target_sidecars = False
                    discard_rollback_backup = False
                    raise
```

The flags suppress the inner finally's destructive work. Its directory fsync and outer `staged.close()` are safe descriptor cleanup. Preparation failure occurs before staging/publication and already propagates; no target mutation follows it. Post-publication pending failure leaves target, rollback copy and sidecars intact and never reaches backup.unlink success cleanup.

- [ ] In `probe.py` import `owned_connection`; replace the acquisition/try/finally in `probe_storage` with one scoped block, keeping its body unchanged:

```python
def probe_storage(path: Path, key: bytes) -> StorageProbe:
    with owned_connection(path=path, key=key) as db:
        db.revalidate_storage_path()
        qualified_database_identity(path)
        cipher = str(db.execute("PRAGMA cipher_version").fetchone()[0])
        integrity = not db.execute("PRAGMA cipher_integrity_check").fetchall()
        return StorageProbe(
            platform.platform(), platform.machine(), platform.python_version(),
            "sqlcipher3==0.6.2", sqlcipher3.sqlite_version, cipher,
            SQLCIPHER_OPEN_FLAGS, integrity, "0o600",
        )
```

- [ ] In CLI `_restore_verified_sqlcipher_backup_locked` import `publisher_cleanup_pending`; immediately inside its existing `except BaseException:` add:

```python
        if publisher_cleanup_pending():
            raise
```

The existing outer finally still closes ordinary descriptors. It must not call native cleanup or unlink open staging. Source verification and staging verification both run inside the same factory-issued publication worker. Receipt/projection cannot occur on retained failure.

## Task 4: Deterministic RED, then connected regression

Run only after ROOT delegates runtime ownership. These tests execute temporary synthetic native fixtures; authoring this plan did not run them. Use only the repository's already-provisioned `.venv/bin/python`; `uv run` is prohibited, including offline/no-sync variants.

- [ ] Add this entire first test file as `tests/integration/storage/test_native_terminal_lifetime.py`. It gives a deterministic RED against current code: the wrapper claims closed while native remains guarded. Patch the exact returned native's base close through the class method; never patch `sqlalchemy.Connection.close` for this bug.

```python
from __future__ import annotations

import pytest
from sqlalchemy.engine import Connection

from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection, SQLCipherCleanupError,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork

KEY = bytes(range(32))


def test_uow_does_not_acknowledge_swallowed_native_close(tmp_path, monkeypatch):
    engine = create_sqlcipher_engine(tmp_path.resolve() / "app.db", KEY)
    uow = UnitOfWork(engine)
    uow.__enter__()
    native = uow.connection.connection.driver_connection
    guard = native._path_guard
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    failure = RuntimeError("synthetic original native close failure")
    attempts = []

    def fail_only_original(connection):
        if connection is native:
            attempts.append(connection)
            raise failure
        return real_close(connection)

    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_only_original)
    try:
        with pytest.raises(RuntimeError) as caught:
            uow.close()
        assert caught.value is failure
        assert uow.connection.closed
        assert not uow.closed
        assert native._path_guard is guard
        assert not guard.reservation.released
        assert not guard._closed
        assert attempts and all(item is native for item in attempts)
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        uow.close()
        # RED against old code may already have falsely set uow.closed. Finish
        # the captured exact original regardless, so RED never leaks a handle.
        if native._path_guard is not None:
            native.close()
        engine.dispose()
    assert uow.closed
    assert native._path_guard is None
    assert guard.reservation.released and guard._closed


@pytest.mark.parametrize("failed_begin", [False, True])
def test_wrapper_failure_preserves_native_for_original_wrapper_retry(
    tmp_path, monkeypatch, failed_begin
):
    engine = create_sqlcipher_engine(tmp_path.resolve() / "app.db", KEY)
    uow = UnitOfWork(engine)
    real_wrapper_close = Connection.close
    real_execute = Connection.exec_driver_sql
    real_native_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    wrapper_error = RuntimeError("synthetic wrapper close before release")
    begin_error = RuntimeError("synthetic failure after real BEGIN")
    wrapper_attempts = []
    originals = []
    native_attempts = []

    def fail_first_wrapper_close(wrapper):
        if wrapper is uow.connection:
            wrapper_attempts.append(wrapper)
            if len(wrapper_attempts) == 1:
                originals.append(wrapper.connection.driver_connection)
                raise wrapper_error
        return real_wrapper_close(wrapper)

    def execute(wrapper, statement, *args, **kwargs):
        result = real_execute(wrapper, statement, *args, **kwargs)
        if failed_begin and wrapper is uow.connection and statement == "BEGIN IMMEDIATE":
            # SQLAlchemy now owns a real active transaction, while UnitOfWork
            # has not yet set _begun. The original wrapper must unwind this.
            raise begin_error
        return result

    def record_native_close(native):
        if originals and native is originals[0]:
            native_attempts.append(native)
        return real_native_close(native)

    monkeypatch.setattr(Connection, "close", fail_first_wrapper_close)
    monkeypatch.setattr(Connection, "exec_driver_sql", execute)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", record_native_close)
    try:
        with pytest.raises(RuntimeError) as caught:
            if failed_begin:
                uow.__enter__()
            else:
                uow.__enter__()
                uow.close()
        assert caught.value is (begin_error if failed_begin else wrapper_error)
        native = originals[0]
        guard = native._path_guard
        assert native_attempts == []
        assert not uow.connection.closed
        assert not uow.closed
        assert guard is not None and not guard.reservation.released
        assert native.execute("SELECT 1").fetchone() == (1,)
        if failed_begin:
            assert uow.connection.in_transaction()
            assert "additional unit-of-work cleanup failure (close)" in caught.value.__notes__
        monkeypatch.setattr(Connection, "exec_driver_sql", real_execute)
        uow.close()
        assert len(wrapper_attempts) == 2
        assert native_attempts == [native]
        assert uow.closed and uow.connection.closed
        assert native._path_guard is None
        assert guard.reservation.released and guard._closed
    finally:
        monkeypatch.setattr(Connection, "close", real_wrapper_close)
        monkeypatch.setattr(Connection, "exec_driver_sql", real_execute)
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_native_close)
        # Against the flawed first draft, native may already be closed and the
        # first wrapper retry may fail rollback. SQLAlchemy deactivates that
        # transaction in its own finally; bounded original retries finish cleanup.
        for _ in range(3):
            try:
                uow.close()
            except Exception:
                continue
            break
        if originals and originals[0]._path_guard is not None:
            originals[0].close()
        engine.dispose()
        assert uow.closed


def test_initialization_failure_retains_exact_unreturned_wrapper_original(tmp_path, monkeypatch):
    from tuntun_core.adapters.sqlcipher import connection as module

    engine = create_sqlcipher_engine(tmp_path.resolve() / "app.db", KEY)
    uow = UnitOfWork(engine)
    real_checkpoint = module._initialization_checkpoint
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    captured = []
    init_error = RuntimeError("synthetic keyed read failure")
    close_error = RuntimeError("synthetic initialization close failure")

    def checkpoint(name):
        if name == "keyed_read":
            raise init_error
        real_checkpoint(name)

    def fail_close(native):
        if not captured:
            captured.append(native)
        assert captured[0] is native
        raise close_error

    monkeypatch.setattr(module, "_initialization_checkpoint", checkpoint)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_close)
    try:
        with pytest.raises(SQLCipherCleanupError) as caught:
            uow.__enter__()
        assert type(caught.value) is SQLCipherCleanupError
        assert caught.value.initialization_error is init_error
        assert caught.value.close_error is close_error
        assert caught.value.connection is captured[0]
        assert caught.value.guard is captured[0]._path_guard
        assert uow.connection is None
        assert not uow.closed
        assert uow._native_terminal.native is captured[0]
        assert uow._native_terminal.guard is captured[0]._path_guard
    finally:
        monkeypatch.setattr(module, "_initialization_checkpoint", real_checkpoint)
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        uow.close()
        if captured and captured[0]._path_guard is not None:
            captured[0].close()
        engine.dispose()
    assert uow.closed
```

Run: `.venv/bin/python -m pytest tests/integration/storage/test_native_terminal_lifetime.py -q`.
Expected before implementation: swallowed-close test fails because `uow.close()` does not raise and/or uow.closed is true; initialization test fails closed evidence. The two wrapper-ordering cases protect existing behavior and fail against the first draft's unconditional native close with `native_attempts != []`. After the corrected Task 1, all four cases pass. Do not add a sleep, registry-count assertion, fake UoW or alternate DB opener to obtain green.

Then run the independent existing compatibility gate:

```text
.venv/bin/python -m pytest tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transactions.py tests/integration/storage/test_transaction_outcomes.py -q
```

This gate includes the original wrapper-retry, failed-BEGIN, body-error and transaction-outcome assertions, including `test_sync_driver_close_failure_requires_owned_retry`. It requires no publisher or continuity module. These are proposed commands only; the source-only correction executed none of them.

- [ ] Add this connected managed test to the appendix's existing planned `test_installation_restore_ownership.py`, reusing its complete `_managed_pipeline` and synthetic `_Catalog` fixture. It goes through real service/archive/switcher/factory/lease, injects only post-publication native close, and finishes exact native cleanup on the original worker. Import `asyncio`, `QualifiedSQLCipherConnection`, and `PublisherLease`.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("observer_raises", [False, True])
async def test_managed_native_close_pending_preserves_published_files(
    tmp_path, monkeypatch, observer_raises
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    original_verify = SqlBackupRestoreSwitcher._verify_restored_target
    state = {"post_publication": False, "native": None, "snapshot": None}
    failure = RuntimeError("synthetic post-publication native close failure")

    if observer_raises:
        def failed_observer(lease, original):
            raise RuntimeError("synthetic retention observer failure")
        monkeypatch.setattr(PublisherLease, "retain_unreleased", failed_observer)

    def verify(switcher, current_engine, current_target):
        state["post_publication"] = True
        return original_verify(switcher, current_engine, current_target)

    def fail_original(native):
        guard = native._path_guard
        if state["post_publication"] and guard is not None and guard.path == target:
            if state["native"] is None:
                state["native"] = native
                paths = [target, *target.parent.glob(f".{target.name}.*.rollback")]
                paths += [Path(str(target) + suffix) for suffix in ("-wal", "-shm")]
                state["snapshot"] = {
                    path: (path.stat().st_ino, path.read_bytes())
                    for path in paths if path.exists()
                }
            if native is state["native"]:
                raise failure
        return real_close(native)

    monkeypatch.setattr(SqlBackupRestoreSwitcher, "_verify_restored_target", verify)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_original)
    invocation = None
    try:
        with pytest.raises(RuntimeError) as caught:
            await service.restore(restore, managed._auth(restore.binding))
        assert caught.value is failure
        assert restore_requires_reconciliation(caught.value)
        invocation = factory._publisher_quarantine
        assert invocation is not None and invocation.finished
        assert invocation.pending.native is state["native"]
        assert invocation.lease.retained
        if observer_raises:
            assert invocation.lease.original is None
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(target).locked():
                raise AssertionError("installation lease was released")
        assert factory._transaction_lock.locked()
        assert catalog.failed_writes == 0
        assert any(path.name.endswith(".rollback") for path in state["snapshot"])
        for path, (inode, content) in state["snapshot"].items():
            assert path.stat().st_ino == inode
            assert path.read_bytes() == content
        for admission in (factory,):
            with pytest.raises(RuntimeError, match="quarantined"):
                admission()
        with pytest.raises(RuntimeError, match="quarantined"):
            await factory.run_exclusive_sync(lambda _: None)
        with pytest.raises(RuntimeError, match="quarantined"):
            await factory.aclose()
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        if invocation is not None:
            # Test-only physical cleanup: original worker and original resources.
            # No production reset and no transaction admission are used.
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(factory._executor, invocation.pending.close_once)
            assert invocation.pending.complete
            await loop.run_in_executor(factory._executor, engine.dispose)
            factory._executor.shutdown(wait=True)
            invocation.lease.context.__exit__(None, None, None)
            assert factory._publisher_quarantine is invocation
            with pytest.raises(RuntimeError, match="quarantined"):
                factory()
        else:
            await factory.aclose()
            engine.dispose()
```

Run the connected regression with `.venv/bin/python -m pytest tests/integration/data_lifecycle/test_installation_restore_ownership.py -k managed_native_close_pending -q`. This later integration gate requires the appendix's real fixture/module to exist; it does not block Task 1's independent native RED/GREEN test. The physical lock assertion uses the foundation's actual nonblocking flock path, whose release attempt correctly avoids unlocking a descriptor that never acquired the lock. The observer-failure parameter verifies denial survives observer exceptions. No test execution or acceptance is claimed here.

## Review and finite handoff

- [ ] ROOT reviews the primitive, UnitOfWork integration, and worker/lease ordering before execution.
- [ ] Runtime owner runs RED first, then native terminal tests and the connected managed regression; runs focused existing SQLCipher/UoW, managed restore, CLI restore, and positive readback tests after affected callsites change.
- [ ] Review every destructive exception/finally branch reached from checkpoint/probe against the pending record. Ensure safe descriptor cleanup remains and no later outer handler performs file rollback/catalog writes on private reconciliation status.
- [ ] Report exact test output and remaining integration failures; no installed or first-owner acceptance follows from these offline checks. No Git writes are authorized by this plan.

This removes the section-6 execution hold only after code and deterministic tests pass. The only source dependencies are the existing ownership foundation and the recovery appendix's already-reviewed projection/lease structure. No new product-policy decision is required.
