# Owner Lockout Fixture Custody Correction Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans only after ROOT dispatch. This is source-only complete-code planning, not runtime authority.

**Goal:** Retain every genuine fixture original and prevent observers/deletion after incomplete release, while preserving the original operation exception.

**Architecture:** One narrow test-only custody module serves both the seven retention cases and the proposed main lockout fixture. Passive forwarding hooks register native connections/guards before initialization, lexical SQLAlchemy wrappers/engines, the real factory before initialization and real originals before use. Neither task completion nor factory/engine close substitutes for actual original/native/registry release proof. No native recovery is attempted from a different task.

**Tech Stack:** Existing pytest, asyncio and SQLAlchemy/SQLCipher; no dependencies.

## Constraints and dependencies

Only this appendix and `owner-lockout-challenge-retention-plan.md` are authored. No Python/runtime/import/lint/Git/main-plan edits. Main source plan checkpoint is `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`; independent retention review is `8766ca56` (read completely). Do not clear quarantine, replace real owners, suppress cleanup-only failures, or unlink while a shutdown task is pending. This is not a new production abstraction or a new failure matrix.

This successor corrects the independent early-native-capture P1 against custody `06a063807cd41f303fc610fe6cdc6cfbadb623089fc9d35ba7df4a8ad98a8594` and retention `6bb215ce5a16ea4a09570150fe89533bb0d746a6751b1301ab4163f74324d655`. Source verification: `connection.py:384–391,412–424,482–565`, `native_terminal.py:34–41,68–73`, `engine.py:14–30`, `migrations/env.py:44–62`. The old SQLAlchemy connect-event inventory did not capture native initialization failures and its public-close flag missed successful internal cleanup. Those mechanisms are removed, not left as alternate evidence.

The patterns follow existing `tests/fixtures/search_answer_capture_observation.py` (real `__call__` forwarding and `terminal_release_complete`) and `tests/integration/search/test_search_status_budget_writes.py::_database_at` (global strong roots, shield-free bounded wait on retained shutdown, primary notes, conditional deletion). Unlike a bare pytest yielding fixture, an async context-manager body propagates the exact body exception into its finalizer; retention cases use that form explicitly.

## Task 1: Shared narrow test-only custody implementation

**Create:** `tests/fixtures/owner_lockout_custody.py` with this complete code. Other appendices consume these exact names; do not duplicate the custody implementation.

```python
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from pathlib import Path

import pytest
from sqlalchemy.engine import Connection, Engine
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection, _native_capture, _registry_snapshot,
)


OWNER_LOCKOUT_CUSTODY = []
_OWNER_SQL_CONSTRUCTION = ContextVar("owner_fixture_sql_construction", default=None)


def owner_cleanup_note(primary, message):
    try:
        BaseException.add_note(primary, message)
    except BaseException:
        pass


def new_owner_custody(path):
    if not isinstance(path, Path) or not path.is_absolute():
        raise TypeError("owner_fixture_absolute_path_required")
    custody = dict(
        paths=(path, Path(f"{path}-wal"), Path(f"{path}-shm")),
        engine=None, pool=None, factory=None, factory_initialized=False,
        originals=[], native_connections=[], engines=[], connections=[],
        shutdowns=[], errors=[], diagnostics=[],
        factory_closed=False, engine_closed=False, patch=None,
        primary=None, pending_original=None, pending_native=None,
        pending_engine=None, pending_connection=None, install=None, dispatch=None,
    )
    OWNER_LOCKOUT_CUSTODY.append(custody)
    _observe_owner_allocations(custody)  # Before dispatch, migration or raw opens.
    return custody


def _root_owner_engine(custody, engine):
    if not any(item["engine"] is engine for item in custody["engines"]):
        custody["pending_engine"] = engine
        custody["engines"].append(dict(engine=engine, pool=engine.pool, disposed=False))
        custody["pending_engine"] = None


def _observe_owner_allocations(custody):
    patch = pytest.MonkeyPatch()
    custody["patch"] = patch
    initialize = AsyncUnitOfWorkFactory.__init__
    make = AsyncUnitOfWorkFactory.__call__
    bind = QualifiedSQLCipherConnection._bind_path_guard
    sql_initialize = Connection.__init__
    dispose = Engine.dispose

    def observe_initialize(factory, *args, **kwargs):
        owned_engine = args[0] if args else kwargs["engine"]
        owned = owned_engine is custody["engine"]
        if owned:
            if custody["factory"] is not None:
                raise RuntimeError("owner_fixture_second_factory_requires_explicit_custody")
            custody["factory"] = factory  # Before real executor/lock allocation.
        initialize(factory, *args, **kwargs)
        if owned:
            custody["factory_initialized"] = True

    def observe_make(factory):
        original = make(factory)
        if factory is custody["factory"]:
            custody["pending_original"] = original
            custody["originals"].append((original, asyncio.current_task()))
            custody["pending_original"] = None
        return original

    def observe_sql_initialize(connection, engine, *args, **kwargs):
        # This lexical record exists before engine.raw_connection() can open a
        # native handle. The native capture associates it with the exact path.
        record = dict(connection=connection, engine=engine, initialized=False)
        token = _OWNER_SQL_CONSTRUCTION.set(record)
        try:
            sql_initialize(connection, engine, *args, **kwargs)
            record["initialized"] = True
        finally:
            _OWNER_SQL_CONSTRUCTION.reset(token)

    def observe_bind(connection, guard):
        previous = _native_capture.get()

        def capture(native):
            if guard.path == custody["paths"][0]:
                # Root first, before existing NativeTerminal validation or any
                # later initialization checkpoint can raise. Never replace its
                # callback: it still captures its exact native on its thread.
                custody["pending_native"] = native
                custody["native_connections"].append((native, native._path_guard))
                custody["pending_native"] = None
                construction = _OWNER_SQL_CONSTRUCTION.get()
                if construction is not None:
                    custody["pending_connection"] = construction
                    _root_owner_engine(custody, construction["engine"])
                    if not any(item is construction for item in custody["connections"]):
                        custody["connections"].append(construction)
                    custody["pending_connection"] = None
            if previous is not None:
                previous(native)

        token = _native_capture.set(capture)
        try:
            return bind(connection, guard)
        finally:
            _native_capture.reset(token)

    def observe_dispose(engine, *args, **kwargs):
        result = dispose(engine, *args, **kwargs)
        for item in custody["engines"]:
            if item["engine"] is engine:
                item["disposed"] = True
        return result

    patch.setattr(AsyncUnitOfWorkFactory, "__init__", observe_initialize)
    patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
    patch.setattr(Connection, "__init__", observe_sql_initialize)
    patch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", observe_bind)
    patch.setattr(Engine, "dispose", observe_dispose)


def observe_owner_engine(custody, engine):
    if custody["engine"] is not None and custody["engine"] is not engine:
        raise RuntimeError("owner_fixture_main_engine_already_registered")
    custody["engine"], custody["pool"] = engine, engine.pool
    _root_owner_engine(custody, engine)


def owner_custody_for(factory):
    matches = [item for item in OWNER_LOCKOUT_CUSTODY if item["factory"] is factory]
    if len(matches) != 1:
        raise RuntimeError("owner_fixture_custody_required")
    return matches[0]


def require_owner_originals_released(custody, *, worker=None):
    if custody["pending_original"] is not None:
        raise RuntimeError("owner_fixture_original_registration_incomplete")
    for original, owner in custody["originals"]:
        if worker is None or owner is worker:
            if not original.terminal_release_complete:
                raise RuntimeError("owner_fixture_original_release_incomplete")
            outcome = original.transaction_outcome
            if outcome is not None and not outcome.exit_complete:
                raise RuntimeError("owner_fixture_original_exit_incomplete")


def require_owner_observation(custody):
    require_owner_originals_released(custody)
    if any(custody[name] is not None for name in (
        "pending_native", "pending_engine", "pending_connection",
    )):
        raise RuntimeError("owner_fixture_native_registration_incomplete")
    for native, guard in custody["native_connections"]:
        # Actual postconditions shared by normal close and successful internal
        # initialization-failure close; no test-owned close flag is authority.
        if (guard is None or native._path_guard is not None
                or not guard.reservation.released or not guard._registry_released
                or not guard._closed):
            raise RuntimeError("owner_fixture_native_release_incomplete")
    for item in custody["connections"]:
        connection = item["connection"]
        if item["initialized"]:
            if not connection.closed:
                raise RuntimeError("owner_fixture_sqlalchemy_connection_still_open")
        elif getattr(connection, "_dbapi_connection", None) is not None:
            raise RuntimeError("owner_fixture_partial_sqlalchemy_connection_retained")
    if _registry_snapshot(custody["paths"][0]) is not None:
        raise RuntimeError("owner_fixture_native_registry_not_released")
    if custody["errors"]:
        raise custody["errors"][0]


@contextmanager
def owner_sync_connection(custody, *, commit=False):
    require_owner_observation(custody)
    connection, primary = None, None
    try:
        connection = custody["engine"].connect()
        if commit:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        yield connection
        if commit:
            connection.commit()
        else:
            connection.rollback()
    except BaseException as error:
        primary = error
    finally:
        if connection is not None:
            try:
                connection.close()
            except BaseException as cleanup:
                custody["diagnostics"].append(cleanup)
                if primary is None:
                    primary = cleanup
                elif cleanup is not primary:
                    owner_cleanup_note(primary, f"owner_sync_close_secondary:{type(cleanup).__name__}")
        try:
            require_owner_observation(custody)
        except BaseException as cleanup:
            custody["errors"].append(cleanup)
            if primary is None:
                primary = cleanup
            elif cleanup is not primary:
                owner_cleanup_note(primary, f"owner_sync_release_retained:{type(cleanup).__name__}")
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


async def close_owner_original(factory, original, primary):
    custody = owner_custody_for(factory)
    try:
        owners = [owner for value, owner in custody["originals"] if value is original]
        if len(owners) != 1 or owners[0] is not asyncio.current_task():
            raise RuntimeError("owner_fixture_original_close_wrong_task")
        if not original.terminal_release_complete:
            # This is the genuine original, on its actual allocating task.
            # timeout() does not create a replacement task or native owner.
            async with asyncio.timeout(10):
                await original.aclose()
        if not original.terminal_release_complete:
            raise RuntimeError("owner_fixture_original_close_incomplete")
        outcome = original.transaction_outcome
        if outcome is not None and not outcome.exit_complete:
            raise RuntimeError("owner_fixture_original_close_exit_incomplete")
    except BaseException as cleanup:
        custody["diagnostics"].append(cleanup)
        if not original.terminal_release_complete:
            custody["errors"].append(cleanup)
        if primary is None:
            raise
        owner_cleanup_note(primary, f"owner_original_close_secondary:{type(cleanup).__name__}")


@asynccontextmanager
async def owner_original(factory):
    custody = owner_custody_for(factory)
    require_owner_observation(custody)
    original = factory()
    primary = None
    entered = False
    try:
        await original.__aenter__()
        entered = True
        yield original
    except BaseException as error:
        primary = error
    finally:
        if entered:
            try:
                await original.__aexit__(
                    type(primary) if primary is not None else None,
                    primary, primary.__traceback__ if primary is not None else None,
                )
            except BaseException as cleanup:
                custody["diagnostics"].append(cleanup)
                if primary is None:
                    primary = cleanup
                elif cleanup is not primary:
                    owner_cleanup_note(primary, f"owner_sql_exit_secondary:{type(cleanup).__name__}")
        # Entry/exit may have failed after allocation or partial release. One
        # actual same-owner close attempt precedes the unchanged proof gate.
        try:
            await close_owner_original(factory, original, primary)
        except BaseException as cleanup:
            if primary is None:
                primary = cleanup
            elif cleanup is not primary:
                owner_cleanup_note(primary, f"owner_sql_close_secondary:{type(cleanup).__name__}")
        try:
            require_owner_originals_released(custody, worker=asyncio.current_task())
        except BaseException as cleanup:
            custody["errors"].append(cleanup)
            if primary is None:
                primary = cleanup
            else:
                owner_cleanup_note(primary, f"owner_sql_release_retained:{type(cleanup).__name__}")
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


async def close_owner_custody(custody, primary):
    custody["primary"] = primary
    try:
        require_owner_observation(custody)
        factory = custody["factory"]
        if factory is not None:
            if not custody["factory_initialized"]:
                raise RuntimeError("owner_fixture_partial_factory_requires_reconciliation")
            coroutine = factory.aclose()
            try:
                shutdown = asyncio.create_task(coroutine)
            except BaseException:
                coroutine.close()
                raise
            custody["shutdowns"].append(shutdown)
            done, _ = await asyncio.wait({shutdown}, timeout=10)
            if shutdown not in done:
                raise RuntimeError("owner_fixture_factory_shutdown_pending")
            shutdown.result()
            if (not factory._closed or factory.terminal_cleanup_quarantined
                    or factory._publisher_quarantine is not None
                    or factory._active_owner is not None or factory._transaction_lock.locked()):
                raise RuntimeError("owner_fixture_factory_shutdown_unproved")
            custody["factory_closed"] = True
        require_owner_observation(custody)
        for item in custody["engines"]:
            if not item["disposed"]:
                item["engine"].dispose()
            if not item["disposed"]:
                raise RuntimeError("owner_fixture_engine_disposal_unproved")
        custody["engine_closed"] = all(item["disposed"] for item in custody["engines"])
        require_owner_observation(custody)
        custody["patch"].undo()
        for exact in custody["paths"]:
            exact.unlink(missing_ok=True)
    except BaseException as cleanup:
        custody["errors"].append(cleanup)
        if primary is None:
            raise
        owner_cleanup_note(primary, f"owner_fixture_cleanup_retained:{type(cleanup).__name__}")
        return
    OWNER_LOCKOUT_CUSTODY.remove(custody)
```

The fixture keeps every observed real engine/pool and SQLAlchemy Connection (including partially constructed wrappers), every original and its actual allocating task, every native with its saved path guard, shutdown tasks, primary and cleanup errors. Hooks are installed by `new_owner_custody` before any raw setup/migration operation. `_bind_path_guard` forwards through the actual `_native_capture` on the calling thread; capture roots resources before forwarding the existing callback, preserving NativeTerminal's genuine ownership. This works when a worker replaces the outer ContextVar and when initialization fails before any SQLAlchemy connect event. Hooks remain strongly owned and installed on unresolved paths; ROOT must stop/reconcile before another gate. No original recovery/exit moves tasks. Diagnostics from failed exits remain recorded after successful actual close; unresolved release remains a hold.

Successful initialization-failure cleanup is observed through the saved guard's real `reservation.released`, `_registry_released`, `_closed` and native `_path_guard is None`, matching `connection.py:412–424` and `native_terminal.py::_guard_released`. It is not misclassified merely because public `close()` was bypassed. A returned SQLAlchemy Connection must also actually be closed; a failed constructor may be accepted only when it never retained a DBAPI connection and all captured native guards released. No flag is assigned on a native, guard, reservation or registry. `NullPool.dispose()` is never used as native-close evidence; final `_registry_snapshot(exact_path) is None` is required before unlink. A setup failure before factory construction can dispose already-released synchronous resources without inventing an async factory; a partially initialized factory remains held.

`owner_sync_connection(custody, *, commit=False)` is the only new caller interface. It owns the actual synchronous Connection lexically, explicitly begins `BEGIN IMMEDIATE` for seed/mutation callbacks, preserves body/commit primary through real close, and checks captured native/wrapper/registry release before returning. It does not retry a native on another thread or clear a hold. A close failure swallowed by SQLAlchemy is detected by actual guard/registry checks. Migration passes its actual yielded Connection through Alembic's supported `sqlalchemy_connection` attribute and lets the existing environment own migration transaction semantics; no extra begin is injected for that call.

The ten-second same-task `asyncio.timeout` is cooperative, not a promised hard native deadline: current `_terminal_call` drains its real worker even after cancellation. An already-closed/never-entered original has no native close work, and a genuine `aclose()` supplies release proof promptly. A stuck native close stays on the original owner; its retained outer worker must be bounded by `_canonical_await`/`_settle_worker`, and the existing 180-second process wrapper remains the final bound. Do not replace this with `wait_for(original.aclose())` (new task), assert a deadline that native code cannot honor, or delete after timeout. There is one close attempt, no retry loop and no terminal-flag assignment.

## Task 2: Exact main fixture changes

**Future target:** `tests/owner_lockout_support.py` as supplied in main plan lines 4254–5127; no edits to that frozen plan here.

Add these imports and replace the existing `_FIXTURE_CUSTODY = []` with the alias below. Keep `_FIXTURE_WORKERS = []` and `_tracked_worker` unchanged.

```python
from tests.fixtures.owner_lockout_custody import (
    OWNER_LOCKOUT_CUSTODY, close_owner_custody, close_owner_original, new_owner_custody,
    observe_owner_engine, owner_cleanup_note, owner_custody_for, owner_original,
    owner_sync_connection,
    require_owner_observation, require_owner_originals_released,
)

_FIXTURE_CUSTODY = OWNER_LOCKOUT_CUSTODY
```

Replace `_settle_worker`, `_cleanup_note` and `_close_fixture` with these complete bodies:

```python
async def _settle_worker(factory, worker, release, primary):
    release.set()
    custody = owner_custody_for(factory)
    try:
        if not worker.done():
            worker.cancel()
        done, _ = await asyncio.wait((worker,), timeout=10)
        if worker not in done:
            raise RuntimeError("owner_lockout_fixture_worker_unresolved")
        if not worker.cancelled():
            worker.exception()
        require_owner_originals_released(custody, worker=worker)
        _FIXTURE_WORKERS.remove((factory, worker))
    except BaseException as cleanup:
        custody["errors"].append(cleanup)
        if primary is None:
            raise
        owner_cleanup_note(primary, f"owner_lockout_worker_cleanup_unresolved:{type(cleanup).__name__}")


def _cleanup_note(primary, message):
    owner_cleanup_note(primary, message)


async def _close_fixture(custody, primary):
    pending = [worker for factory, worker in _FIXTURE_WORKERS
               if factory is custody["factory"]]
    if pending:
        custody["errors"].append(RuntimeError("owner_lockout_fixture_workers_still_retained"))
    await close_owner_custody(custody, primary)
```

Replace the prefix of `lockout_case` from its decorator through `factory, primary = None, None` and the opening `try`/clock line with this exact prefix; replace its following `seed_owner(engine, clock.now())` with `_seed_lockout_owner(custody, clock.now())`, then retain the remaining statements. Remove its later `custody["factory"] = factory` assignment and replace it with the explicit identity assertion shown below. Existing final `except`/`finally` remain.

```python
@pytest_asyncio.fixture
async def lockout_case(issued_install, monkeypatch, request):
    path = issued_install.layout.database
    custody = new_owner_custody(path)
    custody["install"] = issued_install
    factory, primary = None, None
    try:
        _, _, intent = _prepare(issued_install)
        dispatch = _dispatch(issued_install)
        custody["dispatch"] = dispatch
        assert dispatch.exit_code == 0, dispatch.output
        engine = create_sqlcipher_engine(path, KEY)
        observe_owner_engine(custody, engine)
        clock, keys = FakeClock(NOW), task1_test_identity_keys()
```

Add this fixture-local seed helper before `lockout_case`, preserving the existing `seed_owner` SQL/values but using the shared lexical synchronous scope. Do not modify the imported source helper or its other consumers:

```python
def _seed_lockout_owner(custody, now):
    with owner_sync_connection(custody, commit=True) as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(HOUSEHOLD_ID), b"recovery-runtime-household", "Asia/Singapore", utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (str(OWNER_ID), str(HOUSEHOLD_ID), b"recovery-runtime-owner", b"[]",
             utc_storage(now), utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority"
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(HOUSEHOLD_ID), str(OWNER_ID), utc_storage(now)),
        )
```

Remove only `seed_owner` from the main fixture's now-unused existing import:

```diff
-    HOUSEHOLD_ID, OWNER_ID, PIN, RECOVERY_CODE, seed_owner, binding as ordinary_binding,
+    HOUSEHOLD_ID, OWNER_ID, PIN, RECOVERY_CODE, binding as ordinary_binding,
```

The genuine `_dispatch` stays unchanged: its actual hardened migration implementation already passes `_config(existing_path, key, connection)` to Alembic (`adapters/sqlcipher/migrations.py:562`). The new hooks surround it from before `_prepare` and retain its exact native/guard and lexical SQLAlchemy engine/connection; do not replace signed installation provenance or create a second migration producer. Keep `dispatch` itself strongly rooted as `custody["dispatch"] = dispatch` immediately after its return so its actual exception chain is not lost behind the existing exit-code assertion.

```python
        assert custody["factory"] is factory and custody["factory_initialized"]
```

Before `yield LockoutCase(...)`, insert `require_owner_observation(custody)`. In `LockoutCase.snapshot` and `canonical_counts`, insert `require_owner_observation(owner_custody_for(self.factory))` immediately before their original allocation. After the async-with has exited, verify its original's `terminal_release_complete` before exposing results; use the complete shared `_canonical_sql` below for those bodies instead of returning from inside the context manager:

```python
    async def snapshot(self):
        return await _canonical_sql(self.factory, _snapshot_in_uow)
```

In `canonical_counts`, keep its complete existing `read(tx)` function and replace only its trailing async-with/return with:

```python
        return await _canonical_sql(self.factory, read)
```

### Main/canonical SQL wrapper: preserve exact primary and original identity

Use this single definition in `tests/owner_lockout_support.py`. It replaces the canonical-consumer appendix's existing `_canonical_sql` with the same interface; when that appendix is not staged yet, insert it before `LockoutCase` so both callers resolve. Do not add a second wrapper or native owner.

```python
async def _canonical_sql(factory, operation, *, commit=False):
    async with owner_original(factory) as original:
        result = await original.run_sync(operation)
        if commit:
            await original.commit()
        else:
            await original.rollback()
    outcome = original.transaction_outcome
    assert outcome is not None
    assert outcome.state == ("committed" if commit else "rolled_back")
    assert outcome.exit_complete and original.terminal_release_complete
    return result
```

For asynchronous repository methods, callers use `async with owner_original(factory) as original:` and await the genuine bound facade methods on that exact original, then explicitly commit/rollback as their test requires. The context manager performs the actual same-task exit and preserves a body exception; it returns no replacement owner. High-level service methods still allocate internally through the original factory and are passively registered; `_canonical_await`/`_settle_worker` must retain them on incomplete release. No cross-task retry/recovery is invented.

The pytest main fixture cannot receive an arbitrary test-call exception through its generator finalizer. These corrections preserve exact errors in `_canonical_sql` and `_settle_worker`; pytest retains a test-call failure separately from any cleanup-only teardown failure. Do not claim the fixture's `primary` variable receives test-call failures. For fixture setup exceptions it does receive the exact primary; cleanup notes preserve it. Retention tests use an in-body async context manager and therefore preserve their actual body primary directly.

### Exact readback bind-negative compatibility amendment

Main `test_readback_setup_failure_preserves_original_commit_error[bind]` intentionally allocates a second original before its injected bind failure. An unentered original correctly has `transaction_outcome is None` **and** `terminal_release_complete is False`. Keep the release gate strict: close it through its real method on the allocating finish task, never infer completion from absence of SQL/outcome.

In that test (main plan lines 4194–4241), add these imports:

```python
    from tests.fixtures.owner_lockout_custody import (
        close_owner_original, owner_custody_for, require_owner_originals_released,
    )
    from tests.owner_lockout_support import _canonical_await
```

After the existing injected `bind_original` function and before the monkeypatch statements, insert this exact coroutine. Its finally runs on the same tracked task as allocation, before `_settle_worker` tests release:

```python
    async def invoke_and_close_allocations():
        operation_primary = None
        try:
            return await lockout_case.committer.finish(
                lockout_case.run_id, lockout_case.proof
            )
        except BaseException as error:
            operation_primary = error
            raise
        finally:
            for original in reversed(issued):
                await close_owner_original(lockout_case.factory, original, operation_primary)
```

Replace only the existing wait_for line inside `with pytest.raises(RuntimeError) as error:` with:

```python
        await _canonical_await(lockout_case.factory, invoke_and_close_allocations())
```

Keep all original commit-primary, note, first-outcome and allocation-count assertions. In its `else` bind branch, replace the existing comment and outcome assertion with this exact stronger block, then retain `monkeypatch.undo()` and canonical-count readback:

```python
        # Genuine aclose ran on the allocating finish task; no native outcome
        # is manufactured for an original that never entered.
        assert issued[1].terminal_release_complete
        assert issued[1].transaction_outcome is None
    require_owner_originals_released(owner_custody_for(lockout_case.factory))
```

This does not close a new reader or mutate the real committed effect. If the close cannot finish, the original/worker remain rooted and the same commit primary is propagated with cleanup diagnostics; the release assertion and guarded teardown refuse success. `_canonical_await` must be supplied by the accepted canonical appendix (same existing signature); if that appendix has not been staged, this negative's invocation amendment waits on that explicit source dependency, not a silently recreated task wrapper.

## Narrow applicability to the synchronous migration suite (outline only)

`test_owner_lockout_migration.py` has no AsyncUnitOfWorkFactory; do **not** create one just to satisfy `factory_initialized` or reuse `close_owner_custody` unchanged. Its current `UNCLOSED` path set neither retains the actual failed DBAPI connection nor owns Alembic's internal engine. Until its synchronous custody is amended, the staged module is not released for native RED/GREEN by this appendix.

The minimal synchronous adaptation is a separate fixture-local root containing exact paths, every real SQLAlchemy engine/pool/Connection and every actual QualifiedSQLCipherConnection plus saved guard, primary and close errors, registered **before** the first migration/open. Use the actual release predicates shown above, including the registry check; public `close()` return or a pool close event is insufficient. For native opens that can fail before SQLAlchemy's `connect` event, use the existing `connection._native_capture` hook around the synchronous open/migration call; `_bind_path_guard` publishes the genuine native connection there before later initialization checkpoints. Restore the ContextVar token only after the synchronous call returns; the root keeps the native/guard objects afterward. If an existing NativeTerminal capture is present, preserve/chains its callback on that same thread, rather than overriding ownership.

Prefer the already-supported Alembic `config.attributes["sqlalchemy_connection"]` seam: the fixture creates/roots its real engine and Connection, sets that attribute, and invokes the unchanged migration environment. `env.py:49–62` validates the actual qualified connection/path and runs migrations on it, eliminating an otherwise hidden second engine. Do not substitute a fake migration connection or change BEGIN IMMEDIATE/transactional-DDL semantics. Remove the attribute when the exact connection has been closed; each subsequent migration operation gets its own owned connection.

On each operation, preserve its primary while closing that same real Connection/native handle and then disposing its engine. An engine-dispose return alone is not native-close proof with NullPool. Allow SQL observers or exact three-file unlink only after all actual native/guard/registry release and owned engine disposal are affirmative; retain the root and inhibit deletion on unresolved initialization/close/dispose failure. Successful internal initialization-failure cleanup must be recognized from the actual saved guard, not fabricated or rejected merely because public close was bypassed. A cleanup-only error still fails the test. The existing 180-second process wrapper is the bound for synchronous native blocking; no thread timeout or premature deletion is inferred. ROOT owns the separate synchronous migration-test implementation; this outline grants no implementation/runtime authority and adds no cases.

## Qualification boundary

ROOT independently reviews this code with the retention appendix before staging. Retention's same seven selectors are the finite custody-safe gate; no new failure matrix or runtime is introduced by this appendix. Main/canonical test gates stay with their owning plans and must consume this custody implementation before release. Review checks are exact original registration before use, no done-task shortcut, observer release gates, successful bounded shutdown before disposal/unlink, and retained resources/primary on every failed cleanup path. No test result is claimed.
