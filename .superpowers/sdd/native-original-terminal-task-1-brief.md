# Native original-terminal Task 1 — standalone source repair

Prepared by ROOT for dispatch after ownership foundation acceptance. Do not execute until ROOT explicitly transfers runtime. Full Phase1 remains unfinished.

## ROOT regression supplement (2026-09-24)

Implementation reached four new lifetime cases GREEN. The connected gate then
reported 74 passed / 5 failed: four preserved opaque-secondary-note cases and the
preopened real contender's capture requirement. Do not weaken their assertions.

The sixth allowed path is `tests/integration/storage/test_transaction_outcomes.py`,
only `test_failed_real_begin_has_not_started_identity_and_complete_release`.
Its SHA256-verified beforeimage is saved beside the other originals. The fixture
must preopen its same contender under its own UnitOfWork native capture on the
factory's original executor worker, before the main holder starts. The constructor
seam subsequently returns that same UnitOfWork and the connection seam returns that
same wrapper. Preserve the actual failing BEGIN IMMEDIATE, locked database error,
transaction identity, no-start outcome and terminal-release assertions. Attach the
wrapper at preparation so early-failure cleanup can close the same original on the
same executor before factory shutdown. No production fallback accepting uncaptured
native handles and no synthetic OperationalError. Ruff scope becomes six paths;
strict mypy remains the same three production paths. Final pytest gate unchanged.

The opaque note regression is a shared primitive issue, not a test expectation to
relax. `NativeTerminal.close_once` must retain its first primary without adding a
second caller-facing note when a caller already selected that primary: replace
`self.primary = preserve(self.primary, error)` with `if self.primary is None:
self.primary = error`. The outer UnitOfWork already adds its exact opaque cleanup
note via BaseException.add_note, and deferred owned scopes similarly own their
outward note. Keep `preserve(error, failure)` for two errors within one close_once
attempt and preserve original identity and failure state. Verify the existing
opaque-note failures RED before this correction, then GREEN; never edit their
assertions.

Workdir: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Exact scope: modify `apps/core/src/tuntun_core/adapters/sqlcipher/connection.py`, `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py`, and only the scripted-fixture proxy in `tests/integration/storage/test_transactions.py`; create `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py` and `tests/integration/storage/test_native_terminal_lifetime.py`. No other source/test files. Use apply_patch. Preserve unrelated dirty work. No commits/Git writes.

No installs/downloads/sync/uv run/network/listeners/native-auth/Keychain/installed DB or credentials/clock/settings/browser/providers/robot/VPN. All tests temporary/synthetic in existing .venv. Only one runtime owner. Report all live/terminal handles and explicit all-runtime handback. Do not modify the ownership foundation or unrelated accepted repairs.

Use TDD: four new cases first, expect two defect failures and two preservation passes against old implementation. Preserve exact originals and finite test cleanup. Then implement the complete code below (format/import fixes allowed). No PublisherInvocation/owned_connection or future continuity modules in this standalone task. Cross-task publisher/positive-readback wiring remains held separately.

Final finite gate: `.venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_installation_ownership.py --tb=short`. Audit existing fixtures before execution. Run Ruff check/format on five changed Python paths; strict source-aware no-cache mypy on three production paths using original ownership brief MYPYPATH. No full repository suite or installs.

Write full report with exact RED/GREEN commands/output/exits, changedpaths, checks, self-review and concerns to `.superpowers/sdd/native-original-terminal-task-1-report.md`. Return concise status and handback, not Phase1 completion.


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
