# Shared uncaptured-prebind denial implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development or
> superpowers:executing-plans, with test-driven-development and independent review.
> ROOT retains all runtime until an explicit handoff. This brief is source-only;
> its author ran no tests, imports, Python/Node, linters, or installed operations.

**Goal:** Prevent a UnitOfWork from acknowledging terminal release when its failed
open returned only a SQLCipherCleanupError retaining an uncaptured native and guard.

**Architecture:** Retain the exact cleanup exception in a private sticky slot on
the existing NativeTerminal before UnitOfWork calls `_terminate`. That slot makes
`complete` false permanently; the existing bounded close path reports incomplete
without adopting or closing the uncaptured resource. No second cleanup algorithm,
terminal receipt, native owner, reset, or factory quarantine is introduced.

**Tech Stack:** Existing Python 3.12, SQLAlchemy NullPool, sqlcipher3, pytest/asyncio,
temporary directories, synthetic 32-byte keys, existing `.venv` only.

## Global constraints and exact scope

- Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Modify only `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py` and
  `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py`.
- Create only `tests/integration/storage/test_prebind_native_terminal.py` for tests.
- A task report may be written to `.superpowers/sdd/native-prebind-denial-task-report.md`.
  No other file edits without ROOT's bounded scope adjustment.
- No Git writes, installs/downloads/sync/`uv run`, network/listeners, robot/VPN,
  installed DB/Keychain/credentials, native authentication/capture, or installed
  clock/settings queries. Use only ROOT-authorized temporary/synthetic runtime.
- Preserve all accepted captured/rejected native, wrapper-first, creator-worker,
  guard-stage, transaction outcome, exception identity and cause invariants.
- Do not edit accepted producer/migration code or existing test fixtures. Publisher,
  restore, AsyncUnitOfWork, factory fail-fast quarantine, and startup remain deferred.
- No commit step: the standing no-Git-write hold overrides the skill default.

## Why this is independently testable, and its limit

Actual `open_sqlcipher` may fail before `_bind_path_guard` publishes capture. If its
native close also fails, SQLCipherCleanupError owns the connection and still-local
guard. The current empty NativeTerminal reports complete; UnitOfWork `_terminate`
sets `_closed=True`. AsyncUnitOfWork then clears its sync original and releases
factory admission despite those resources. ROOT already reproduced the equivalent
producer boundary, and the new tests below must prove this shared boundary RED.

The minimal fix changes no wait algorithm. Original `close`/`aclose` calls still
finish with a finite incomplete error. In the async case `_sync`, original task,
and admission lock remain owned. Same-owning-task `factory.aclose()` already rejects
before waiting. Other-task admission or factory shutdown can still wait: **this
prerequisite does not provide operational recovery or factory fail-fast quarantine**.
The connected managed-restore increment must add that guard and pre-registered lease
retention before it claims restore qualification.

Tests therefore never await another task's factory close. One admission waiter is
cancelled and drained while it is still waiting for the existing lock. Test-only
physical cleanup runs on the recorded creator worker, then shuts down that already
idle executor directly. It never clears terminal state, releases the factory's
admission lock, or manufactures a complete outcome. Even after physical cleanup,
the prebind terminal stays denied because native release was never capture-qualified.

## One task: narrow terminal retention and real regressions

**Interfaces consumed:** actual SQLCipherCleanupError `.connection`, `.guard`,
`.initialization_error`, `.close_error`; NativeTerminal `.native`, `.complete`,
`.close_once`; UnitOfWork `_terminate`; existing async original/lock ownership.

**Interface added:** `NativeTerminal._pending_initialization:
SQLCipherCleanupError | None`. This is private strong retention and negative state,
not a public terminal flag or new close authority. No public signature changes.

- [ ] **1. Record ROOT's beforeimages/hashes and add the complete test file below.**
  Do not alter production before observing the expected RED. The tests use the real
  engine/opener/native/guard/UoW/factory; only guard binding and that exact initial
  native-close attempt are fault-injected.

```python
from __future__ import annotations

import asyncio
from threading import get_ident

import pytest
from tuntun_core.adapters.sqlcipher import connection as connection_module
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    SQLCipherCleanupError,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork

KEY = bytes(range(32))
WAIT_SECONDS = 10


class _PrebindFault:
    """Test-only capture at creation; never a production ownership substitute."""

    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.real_bind = QualifiedSQLCipherConnection._bind_path_guard
        self.real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
        self.initialization = RuntimeError("private synthetic prebind failure")
        self.close_failure = RuntimeError("private synthetic prebind close failure")
        self.originals = []
        self.attempts = []

        def bind(native, guard):
            self.originals.append((native, guard, get_ident()))
            raise self.initialization

        def close(native):
            self.attempts.append(native)
            raise self.close_failure

        monkeypatch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", bind)
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", close)

    def restore_methods(self):
        self.monkeypatch.setattr(
            QualifiedSQLCipherConnection, "_bind_path_guard", self.real_bind
        )
        self.monkeypatch.setattr(
            QualifiedSQLCipherConnection, "_close_sqlcipher_base", self.real_close
        )

    def close_exact_originals_on_creator(self):
        for native, guard, creator in self.originals:
            assert get_ident() == creator
            # This fixture observed the exact constructor thread, unlike the
            # production terminal. Finish physical cleanup without resetting it.
            native.close()
            with connection_module._hold_open_lock():
                guard.rollback_connect_failure_locked()


def test_sync_prebind_error_retained_before_termination_without_outer_close(
    tmp_path, monkeypatch
):
    path = tmp_path.resolve() / "prebind-sync.db"
    engine = create_sqlcipher_engine(path, KEY)
    original = UnitOfWork(engine)
    terminal = original._native_terminal
    fault = _PrebindFault(monkeypatch)
    before_terminate = []
    real_terminate = original._terminate

    def observe_terminate(primary):
        before_terminate.append(
            (primary, getattr(terminal, "_pending_initialization", None))
        )
        return real_terminate(primary)

    monkeypatch.setattr(original, "_terminate", observe_terminate)
    try:
        with pytest.raises(SQLCipherCleanupError) as caught:
            original.__enter__()
        error = caught.value
        # Meaningful baseline RED: old source falsely sets original.closed.
        assert not original.closed
        assert not original.transaction_outcome.exit_complete
        assert len(fault.originals) == 1
        native, guard, _ = fault.originals[0]
        assert type(error) is SQLCipherCleanupError
        assert error.initialization_error is fault.initialization
        assert error.close_error is fault.close_failure
        assert error.__cause__ is fault.close_failure
        assert error.connection is native and error.guard is guard
        assert before_terminate[0] == (error, error)
        assert terminal._pending_initialization is error
        assert terminal.native is None and terminal.guard is None
        assert terminal.thread is None and terminal.wrapper is None
        assert terminal._rejected_native is None
        assert native._path_guard is None
        assert fault.attempts == [native]
        assert not guard.reservation.released
        assert not guard._registry_released and not guard._closed
        for _ in range(3):
            with pytest.raises(RuntimeError, match="original_native_terminal_incomplete"):
                original.close()
        assert fault.attempts == [native]
        assert terminal.failed and terminal.primary is error
        assert not terminal.complete and not original.closed
        assert "private synthetic" not in " ".join(getattr(error, "__notes__", ()))
        assert error.__cause__ is fault.close_failure
    finally:
        fault.restore_methods()
        fault.close_exact_originals_on_creator()
        engine.dispose()
    assert connection_module._registry_snapshot(path) is None
    # Physical test cleanup is not capture-qualified terminal acknowledgement.
    assert not terminal.complete and not original.closed
    assert not original.transaction_outcome.exit_complete


@pytest.mark.parametrize("fail_before_open", [False, True])
def test_no_native_resource_keeps_normal_terminal_completion(
    tmp_path, monkeypatch, fail_before_open
):
    engine = create_sqlcipher_engine(tmp_path.resolve() / "unused.db", KEY)
    original = UnitOfWork(engine)
    failure = RuntimeError("synthetic error before the native opener")

    def fail_connect():
        raise failure

    if fail_before_open:
        monkeypatch.setattr(engine, "connect", fail_connect)
    try:
        if fail_before_open:
            with pytest.raises(RuntimeError) as caught:
                original.__enter__()
            assert caught.value is failure
        else:
            original.close()
        assert original.closed and original._native_terminal.complete
        assert original.transaction_outcome.state == "not_started"
        assert original.transaction_outcome.exit_complete
        assert original._native_terminal.native is None
        assert original._native_terminal._pending_initialization is None
    finally:
        original.close()
        engine.dispose()


@pytest.mark.asyncio
async def test_async_prebind_error_retains_original_admission_without_receipt(
    tmp_path, monkeypatch
):
    path = tmp_path.resolve() / "prebind-async.db"
    engine = create_sqlcipher_engine(path, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    original = factory()
    fault = _PrebindFault(monkeypatch)
    loop = asyncio.get_running_loop()
    waiter = None
    waiter_started = asyncio.Event()

    async def wait_for_admission():
        waiter_started.set()
        async with factory():
            raise AssertionError("pending original released factory admission")

    try:
        with pytest.raises(SQLCipherCleanupError) as caught:
            await original.__aenter__()
        error = caught.value
        # Meaningful baseline RED: old source falsely acknowledges release.
        assert not original.terminal_release_complete
        assert original._sync is not None
        sync = original._sync
        terminal = sync._native_terminal
        assert terminal._pending_initialization is error
        assert terminal.native is None and terminal.thread is None
        assert not sync.closed and not terminal.complete
        assert original.transaction_outcome is not None
        assert original.transaction_outcome.state == "not_started"
        assert not original.transaction_outcome.exit_complete
        assert original._task_owner is asyncio.current_task()
        assert factory._active_owner is asyncio.current_task()
        assert factory._transaction_lock.locked()
        assert len(fault.originals) == 1
        native, guard, creator = fault.originals[0]
        assert creator != get_ident()
        assert type(error) is SQLCipherCleanupError
        assert error.connection is native and error.guard is guard
        assert error.initialization_error is fault.initialization
        assert error.close_error is fault.close_failure
        assert error.__cause__ is fault.close_failure
        assert fault.attempts == [native]
        for _ in range(3):
            with pytest.raises(RuntimeError, match="original_native_terminal_incomplete"):
                await original.aclose()
        assert original._sync is sync and terminal.primary is error
        assert fault.attempts == [native]
        with pytest.raises(RuntimeError, match="not active"):
            await original.commit()
        # Existing same-owner shutdown rejection is finite; no other-task
        # shutdown is awaited and no new fail-fast quarantine is claimed.
        with pytest.raises(RuntimeError, match="active transaction"):
            await factory.aclose()
        waiter = asyncio.create_task(wait_for_admission())
        await asyncio.wait_for(waiter_started.wait(), WAIT_SECONDS)
        assert not waiter.done()
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(waiter, WAIT_SECONDS)
        assert factory._active_owner is asyncio.current_task()
        assert factory._transaction_lock.locked()
        assert not guard.reservation.released and not guard._closed
        assert error.__cause__ is fault.close_failure
    finally:
        fault.restore_methods()
        if waiter is not None:
            if not waiter.done():
                waiter.cancel()
            # The waiter never acquired admission or submitted native work.
            await asyncio.wait_for(
                asyncio.gather(waiter, return_exceptions=True), WAIT_SECONDS
            )
        try:
            await loop.run_in_executor(
                factory._executor, fault.close_exact_originals_on_creator
            )
            await loop.run_in_executor(factory._executor, engine.dispose)
        finally:
            # There is now no worker call outstanding. Do not reset a production
            # terminal, release its lock, or call factory.aclose while retained.
            factory._executor.shutdown(wait=True, cancel_futures=False)
    assert connection_module._registry_snapshot(path) is None
    assert not original.terminal_release_complete
    assert original._sync is not None and not original._sync.closed
    assert not original._sync._native_terminal.complete
    assert original._task_owner is asyncio.current_task()
    assert factory._active_owner is asyncio.current_task()
    assert factory._transaction_lock.locked()
```

- [ ] **2. Run only the two behavioral regressions before production changes.**

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_prebind_native_terminal.py::test_sync_prebind_error_retained_before_termination_without_outer_close tests/integration/storage/test_prebind_native_terminal.py::test_async_prebind_error_retains_original_admission_without_receipt --tb=short
```

Expected: two assertion failures at `not original.closed` and
`not original.terminal_release_complete`, not collection/import errors. Both test
finally blocks finish the real native and separate guard even on baseline RED.
Do not run the new normal-control tests until the typed field exists: their direct
field assertion would be an unhelpful missing-attribute failure before implementation.

- [ ] **3. Apply these two exact production edits after confirming RED.**

In `native_terminal.py`, add `SQLCipherCleanupError` to the existing `.connection`
import. Add this field at the end of `NativeTerminal.__init__`:

```python
        self._pending_initialization: SQLCipherCleanupError | None = None
```

Replace only the `complete` property with this complete body:

```python
    @property
    def complete(self) -> bool:
        if self._pending_initialization is not None:
            # Its native was never capture-qualified. Even later physical guard
            # cleanup cannot manufacture terminal authority for this original.
            return False
        if self._rejected_native is not None and not _guard_released(
            self._rejected_native, self._rejected_guard
        ):
            return False
        if self.native is None:
            return self.wrapper is None or self._wrapper_complete
        return _guard_released(self.native, self.guard) and (
            self.wrapper is None or self._wrapper_complete
        )
```

Do not change `close_once`, `retain_rejected`, `capture`, `_capture`, `attach`, or
`preserve`. In this no-capture branch the unchanged `close_once` has no owned native
to close, observes `complete=False`, and raises the existing finite incomplete
error. The first primary is already retained by `_terminate`.

In `unit_of_work.py`, replace the single-class connection import with:

```python
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    SQLCipherCleanupError,
)
```

Replace only the **first** acquisition `except BaseException as error` block in
`UnitOfWork.__enter__` (immediately before the BEGIN retry block) with:

```python
        except BaseException as error:
            if (
                isinstance(error, SQLCipherCleanupError)
                and error.connection is not self._native_terminal.native
            ):
                # The exact error strongly retains the uncaptured native and
                # separate guard before any termination, allocation or callback.
                # It grants neither captured-worker identity nor close authority.
                self._native_terminal._pending_initialization = error
            self._terminate(error)
            raise
```

The direct slot assignment is intentionally before `_terminate`: there is no
fallible aggregation, helper callback, adoption, or validator before retention.
Captured initialization errors still use their accepted original native/guard
cleanup path because their connection identity matches `.native`. The second
BEGIN exception block and the entire `_terminate` body remain unchanged.

- [ ] **4. Run the complete new suite GREEN.**

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_prebind_native_terminal.py --tb=short
```

Expected: 4 passed (sync failure, async failure, and two normal controls). Preserve
the first error/cause and opaque cleanup notes. If test teardown fails, stop and
repair the exact fixture cleanup before expanding the gate; never unlink a live
database or clear production denial to obtain green.

- [ ] **5. Run the bounded compatibility gates and statics.**

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_prebind_native_terminal.py tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_migrations.py tests/integration/storage/test_migration_native_terminal.py --tb=short

env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/deploy/test_installation_ownership_lifecycle.py -k readback_retains_uncaptured_prebind_error_before_parent_recovery --tb=short

env TMPDIR=/private/tmp .venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py tests/integration/storage/test_prebind_native_terminal.py

env TMPDIR=/private/tmp .venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py tests/integration/storage/test_prebind_native_terminal.py

env TMPDIR=/private/tmp MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
```

Expected: all selected tests pass; second gate selects the two accepted producer
prebind variants. Existing captured-initialization cleanup, rejected-original,
wrapper-ordering, normal transaction outcomes, and migration no-outer-retry tests
must remain green. Statics pass on three checked files / two source files; record
any inherited warning separately rather than editing unrelated configuration.

## Synthetic source audit and review handoff

The new suite uses `tmp_path.resolve()` and `bytes(range(32))`; engine construction
does not open the database. Fault injection replaces only `_bind_path_guard` before
the real native receives its guard, and `_close_sqlcipher_base` for the real opener's
failed cleanup. It does not replace UnitOfWork, NativeTerminal, AsyncUnitOfWork,
factory admission, SQLAlchemy close, result/transaction outcomes, or registry logic.
The sync `_terminate` wrapper records its inputs then calls the original unchanged.
The normal control substitutes `engine.connect` only to model an error *before*
any native open; it cannot authorize cleanup of an acquired resource.

The fixture records the true creator worker in the binding seam, restores hooks,
closes only those exact natives on that worker, then releases their separate guards
under the real opener lock. Registry absence is checked only as negative leak
evidence after cleanup, never as production terminal acknowledgement. No production
flag, registry entry, lock or guard field is overwritten by tests.

Existing compatibility fixtures are already accepted temporary/synthetic suites;
the producer gate reuses actual issued test preflight and fixed synthetic installed
readers, not real installed data. No new fixture capability is authorized here.

- [ ] Report exact commands, complete RED/GREEN outputs, final hashes, and any live
  handles. Explicitly hand back all runtime only when every command is terminal.
- [ ] ROOT independently reviews retention-before-termination, unchanged captured
  cleanup behavior, no outer retry, sticky post-physical-cleanup denial, and finite
  teardown, then runs a fresh proportional gate before acceptance.
- [ ] Mark only this negative prerequisite accepted. The shared native change does
  not replace accepted producer-local strong lease retention or migration policy.
  No managed restore, factory fail-fast quarantine, installed readiness, or whole
  Phase-1 completion claim is permitted.
