# Direct Storage Restore Continuity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> `superpowers:subagent-driven-development` (recommended) or
> `superpowers:executing-plans` to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fence the real synchronous `storage restore` CLI, retain its exact probe
native on cleanup failure, and return success only after owned SQL closure and
direct-scope cleanup complete.

**Architecture:** Reuse the accepted managed `run_fenced_restore` boundary and its
publisher lease, projection, legacy-schema and negative-classification behavior.
Add one optional private `finish_scope` callback for locally owned factory/engine
cleanup, execute the existing direct file publisher on the factory's single worker,
and put both real source and staging probes inside the issued publisher scope. This
checkpoint ends at the direct CLI; lifecycle upgrade/repair rollback remains a later
increment.

**Tech Stack:** Existing Python 3.12, asyncio, SQLAlchemy/SQLCipher, Typer,
`AsyncUnitOfWorkFactory`, pytest, Ruff and mypy; existing temporary synthetic
fixtures only; no new dependency.

## Global Constraints

- The managed restore implementation exclusively owns its current production/test
  paths until all-terminal handback and ROOT acceptance. Do not edit
  `restore_ownership.py` or begin this plan before that acceptance.
- This plan is source-only. It grants no runtime authority. Every command below is a
  future ROOT-owned offline command after explicit runtime transfer.
- No Git writes, commits, installs, downloads, network, installed database/runtime,
  native authentication, Keychain/real credentials, clock/settings, device, robot or
  VPN operations.
- Modify only the three selected production paths:
  `adapters/sqlcipher/restore_ownership.py`, `adapters/sqlcipher/probe.py`, and
  `cli/commands/storage_probe.py`.
- Test ownership is one new direct suite and the existing direct file-mechanics
  suite. Managed tests are compatibility gates only. Do not edit lifecycle,
  `ownership_store.py`, backup CLI, managed switcher, fresh-Mac/StagedRestore,
  startup, migration, producer, credential or install-failure code.
- Preserve the accepted `NativeTerminal`, rejected/prebind distinction, exact
  publisher quarantine, original-error identity, three bounded close attempts,
  sticky no-reset policy and producer/failure-install fencing.
- Preserve the direct restore file body except for its name and the first-statement
  pending guard. Do not change fd identities, source/staging verification order,
  copy/fsync/rename rules, rollback behavior or descriptor cleanup.
- `tuntunctl storage restore` is this checkpoint. `tuntunctl backup restore` already
  uses `BackupService`/`SqlBackupRestoreSwitcher` and is not another caller to edit.
- A failed exact native remains physically cleaned only by the test fixture on the
  exact creator worker. Test cleanup never clears quarantine, removes retained
  records or creates production reset authority.
- The existing installed-storage help subprocess is not part of this gate. Select
  only `-k storage_restore` from that module.

---

## Files and interface map

Production:

- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py`:
  add optional `finish_scope` to `run_fenced_restore` and add the synchronous
  `restore_with_sql_closure` composition boundary.
- Modify `apps/core/src/tuntun_core/adapters/sqlcipher/probe.py`: use the accepted
  `owned_connection(path=path, key=key)` short scope.
- Modify `apps/core/src/tuntun_core/cli/commands/storage_probe.py`: retain the public
  function name, factor the existing file body to a locked private function, execute
  it through `restore_with_sql_closure`, and suppress destructive cleanup while its
  issued probe original is pending.

Tests:

- Create `tests/integration/cli/test_direct_restore_continuity.py`: real temporary
  CLI/probe/closure, failure-classification, direct-scope cleanup and constructor
  failure tests.
- Modify `tests/integration/cli/test_installed_storage_cli.py`: add one explicit
  named `file_only_restore_scope` fixture and request it only from the eleven existing
  byte-oriented `test_storage_restore_*` nodes.

Interfaces consumed after managed acceptance are
`run_fenced_restore(*, database: Path, factory: AsyncUnitOfWorkFactory,
operation_id: UUID, publish: Callable[[PublicationCompletion, PublisherLease],
Awaitable[ResultT]], finish_scope: Callable[[], Awaitable[None]] | None = None)
-> ResultT`, `owned_connection(engine: Engine | None = None, *, path: Path | None
= None, key: bytes | None = None, retain_unreleased: Callable[[NativeTerminal],
None] | None = None) -> Iterator[Any]`, and `publisher_cleanup_pending() -> bool`.
Their complete selected bodies are in Tasks 2 and 3 or in the accepted managed
source.

The interface produced for this and the later parent rollback increment is
`restore_with_sql_closure(*, database: Path, key: bytes, operation_id: UUID,
publish: Callable[[], None]) -> None`; its complete body is in Task 2.

`finish_scope` is private composition cleanup, not authorization. Shared managed
callers omit it and retain their long-lived factory. The direct wrapper passes it
because it creates and owns a one-operation factory/engine.

### Task 1: Establish one meaningful behavioral RED through the existing CLI

**Files:**

- Create: `tests/integration/cli/test_direct_restore_continuity.py`
- Test: `tests/integration/cli/test_direct_restore_continuity.py`

**Interfaces:**

- Consumes the already-existing Typer `storage restore` entry point and existing
  ownership store/SQL schema.
- Imports no prospective `restore_with_sql_closure` symbol, so baseline failure is
  behavioral rather than missing-import/collection failure.

- [ ] **Step 1: Confirm managed handback before writing the RED.**

ROOT must first accept the managed slice and record the exact accepted hashes for
`restore_ownership.py`, `native_terminal.py`, `async_unit_of_work.py`, its connected
test and reconciliation helper. Save beforeimages of the three production files and
the existing installed-storage test. Do not run a command or edit an owned path while
the managed worker is active.

- [ ] **Step 2: Create the initial test file with this complete content.**

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.cli.commands import storage_probe as storage_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy.lifecycle import ReleaseLayout
from tuntun_core.deploy.ownership_store import OwnershipStore
from typer.testing import CliRunner

KEY = bytes(range(32))


@dataclass(frozen=True, slots=True)
class _RealRestore:
    layout: ReleaseLayout
    backup: Path


def _write_probe(path: Path, value: str) -> None:
    database = open_sqlcipher(path, KEY)
    try:
        database.execute("CREATE TABLE direct_restore_probe(value TEXT NOT NULL)")
        database.execute("INSERT INTO direct_restore_probe(value) VALUES (?)", (value,))
    finally:
        database.close()


def _read_database(path: Path) -> tuple[str, str, str | None]:
    database = open_sqlcipher(path, KEY)
    try:
        probe = str(database.execute("SELECT value FROM direct_restore_probe").fetchone()[0])
        state, closure_id = database.execute(
            "SELECT state,closure_id FROM installation_ownership WHERE singleton=1"
        ).fetchone()
        return probe, str(state), None if closure_id is None else str(closure_id)
    finally:
        database.close()


@pytest.fixture
def real_restore(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _RealRestore:
    layout = ReleaseLayout.for_home(tmp_path.resolve() / "account")
    layout.ensure_owner_only_roots()
    backup = tmp_path.resolve() / "verified-source.db"
    upgrade_encrypted(backup, KEY, backup=None)
    _write_probe(backup, "restored")
    upgrade_encrypted(layout.database, KEY, backup=None)
    _write_probe(layout.database, "prior")
    monkeypatch.setattr(storage_commands, "layout", lambda: layout)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key", lambda: KEY)
    return _RealRestore(layout, backup)


def test_storage_restore_cli_fences_and_projects_real_database(real_restore: _RealRestore) -> None:
    result = CliRunner().invoke(
        app,
        ["storage", "restore", "--backup", str(real_restore.backup), "--json"],
    )

    assert result.exit_code == 0, result.output
    with OwnershipStore(real_restore.layout.database).locked() as ownership:
        fence = ownership.require_fenced()
    assert fence.reason == "restore"
    assert _read_database(real_restore.layout.database) == (
        "restored",
        "closed_restore",
        fence.first_operation_id,
    )
    assert _read_database(real_restore.backup) == ("restored", "unavailable", None)
```

- [ ] **Step 3: ROOT runs the single RED node.**

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/integration/cli/test_direct_restore_continuity.py::test_storage_restore_cli_fences_and_projects_real_database \
  --tb=short
```

Expected baseline: one failure at `ownership.require_fenced()` with
`ownership_closure_unconfirmed`. The existing CLI itself must have returned zero and
restored the real temporary SQLCipher file. An import/collection error or a failure
before the current entry point publishes is not an accepted RED.

### Task 2: Add private scope cleanup and the synchronous composition boundary

**Files:**

- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py`
- Test: `tests/integration/cli/test_direct_restore_continuity.py`

**Interfaces:**

- Consumes accepted managed holder/state/projection bodies unchanged.
- Produces the optional `finish_scope` interface and the exact synchronous
  `restore_with_sql_closure` interface stated above.

- [ ] **Step 1: Extend imports exactly.**

Add `Engine` and `create_sqlcipher_engine`; retain all accepted imports:

```python
from sqlalchemy import Engine
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
```

- [ ] **Step 2: Replace only `run_fenced_restore` with this complete body.**

```python
async def run_fenced_restore[ResultT](
    *,
    database: Path,
    factory: AsyncUnitOfWorkFactory,
    operation_id: UUID,
    publish: Callable[[PublicationCompletion, PublisherLease], Awaitable[ResultT]],
    finish_scope: Callable[[], Awaitable[None]] | None = None,
) -> ResultT:
    if type(factory) is not AsyncUnitOfWorkFactory or type(operation_id) is not UUID:
        raise TypeError("exact restore factory and operation required")
    if (
        not isinstance(database, Path)
        or not callable(publish)
        or (finish_scope is not None and not callable(finish_scope))
    ):
        raise TypeError("restore database and publisher required")
    if factory.terminal_cleanup_quarantined:
        raise RuntimeError("sqlcipher_terminal_cleanup_quarantined")
    caller = asyncio.current_task()
    if caller is None:
        raise RuntimeError("restore caller task required")
    context: AbstractContextManager[LockedOwnershipStore] | None = None
    ownership: LockedOwnershipStore | None = None
    holder: PublisherLease | None = None
    original: AsyncUnitOfWork | None = None
    primary: BaseException | None = None
    state = RestoreReconciliationState(operation_id)
    completion = PublicationCompletion(state)
    holder_registered = False
    state_registered = False
    result: ResultT
    try:
        context = OwnershipStore(database).locked()
        ownership = context.__enter__()
        holder = PublisherLease(context, ownership, factory, caller, state)
        state.keepalive = holder
        _PUBLISHER_LEASES.append(holder)
        holder_registered = True
        register_restore_state(state)
        state_registered = True
        # Both registrations precede fence/publication/projection SQL.
        fence = ownership.fence("restore", operation_id)
        if type(fence) is not OwnershipFence:
            raise TypeError("exact ownership fence required")
        result = await publish(completion, holder)
        if holder.retained:
            raise RuntimeError("restore_publisher_terminal_pending")
        if not completion.completed():
            raise RuntimeError("restore_publication_completion_required")
        ownership.require_fenced()
        original = factory()
        holder.projection_original = original
        await original.__aenter__()
        await original.run_sync(lambda tx: project_restore_closure_in_tx(tx, fence=fence))
        await original.commit()
    except BaseException as error:
        primary = error
        state.error = error
    finally:
        if holder is not None and holder.retained:
            state.terminal_quarantined = True
            primary = _preserve(primary, RuntimeError("restore_publisher_terminal_pending"))
            state.error = primary
        if original is not None:
            primary = await _close_original(original, primary)
            state.error = primary
            if not original.terminal_release_complete:
                state.terminal_quarantined = True
                factory._terminal_quarantine_original = original
                if primary is None:
                    primary = RuntimeError("restore_terminal_cleanup_incomplete")
                state.error = primary
                assert holder is not None and ownership is not None and context is not None
                try:
                    retained = _QuarantinedProjection(
                        original,
                        factory,
                        caller,
                        context,
                        ownership,
                        operation_id,
                    )
                    _QUARANTINED_PROJECTIONS.append(retained)
                    factory.quarantine_original_uow(original)
                except BaseException as error:
                    primary = _preserve(primary, error)
        if not state.terminal_quarantined:
            if primary is None:
                outcome = None if original is None else original.transaction_outcome
                if (
                    original is None
                    or not original.terminal_release_complete
                    or outcome is None
                    or outcome.state != "committed"
                    or outcome.exit_complete is not True
                ):
                    primary = RuntimeError("restore_projection_commit_not_acknowledged")
            # Direct/fresh locally owned scopes finish while the ownership lease and
            # negative-classification state are still registered. Shared managed
            # callers omit this callback and retain their long-lived factory.
            if finish_scope is not None:
                try:
                    await finish_scope()
                except BaseException as error:
                    primary = _preserve(primary, error)
            if ownership is not None and context is not None:
                try:
                    context.__exit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    primary = _preserve(primary, error)
    state.error = primary
    classification_attached = primary is None
    if primary is not None:
        try:
            mark_restore_failure(state, primary)
            classification_attached = True
        except BaseException as error:
            primary = _preserve(primary, error)
    if not state.terminal_quarantined and classification_attached:
        if state_registered:
            retire_restore_state(state)
        if holder_registered:
            assert holder is not None
            _PUBLISHER_LEASES.remove(holder)
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)
    return result
```

The only managed-body changes are the optional parameter/validation and callback
block. It runs for success and ordinary publication/projection failure, because both
still own a local direct scope. It never runs after publisher or projection terminal
quarantine. It precedes ownership-context exit, error classification and holder/state
retirement.

- [ ] **Step 3: Append this complete synchronous wrapper before the frozen legacy-head constants.**

```python
def restore_with_sql_closure(
    *,
    database: Path,
    key: bytes,
    operation_id: UUID,
    publish: Callable[[], None],
) -> None:
    async def scoped() -> None:
        engine = create_sqlcipher_engine(database, key)
        try:
            factory = AsyncUnitOfWorkFactory(engine)
        except BaseException as error:
            primary = error
            try:
                engine.dispose()
            except BaseException as dispose_error:
                primary = _preserve(primary, dispose_error)
            raise primary.with_traceback(primary.__traceback__)

        async def publication(
            completion: PublicationCompletion,
            publisher_lease: PublisherLease,
        ) -> None:
            def invoke(worker_engine: Engine) -> None:
                del worker_engine
                publish()
                completion.mark_completed()

            await factory.run_exclusive_sync(
                invoke,
                _publisher_lease=publisher_lease,
            )

        async def finish_scope() -> None:
            primary: BaseException | None = None
            try:
                await factory.aclose()
            except BaseException as error:
                primary = error
            try:
                engine.dispose()
            except BaseException as error:
                primary = _preserve(primary, error)
            if primary is not None:
                raise primary.with_traceback(primary.__traceback__)

        await run_fenced_restore(
            database=database,
            factory=factory,
            operation_id=operation_id,
            publish=publication,
            finish_scope=finish_scope,
        )

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(scoped())
    else:
        raise RuntimeError("synchronous restore boundary cannot run inside an event loop")
```

The constructor `except` is mandatory. Factory creation happens before
`run_fenced_restore` can allocate/register a holder; therefore only the already-created
engine can be disposed there. Preserve the constructor error if disposal also fails.
Do not publish a fence or attach restore reconciliation to a restore that never
entered the helper.

### Task 3: Put real probes in the publisher scope and wrap the existing file body

**Files:**

- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/probe.py`
- Modify: `apps/core/src/tuntun_core/cli/commands/storage_probe.py`
- Test: `tests/integration/cli/test_direct_restore_continuity.py`

**Interfaces:**

- Consumes `owned_connection`, `publisher_cleanup_pending`, and
  `restore_with_sql_closure`.
- Keeps `_restore_verified_sqlcipher_backup` as the CLI-facing function and produces
  `_restore_verified_sqlcipher_backup_locked` for the worker callback and direct
  tests.

- [ ] **Step 1: Replace `probe.py` with this complete file.**

```python
from __future__ import annotations

import platform
from dataclasses import asdict, dataclass
from pathlib import Path

from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]

from .connection import SQLCIPHER_OPEN_FLAGS, qualified_database_identity
from .native_terminal import owned_connection


@dataclass(frozen=True, slots=True)
class StorageProbe:
    operating_system: str
    architecture: str
    python: str
    driver: str
    sqlite: str
    cipher: str
    open_flags: int
    integrity_ok: bool
    mode: str

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def probe_storage(path: Path, key: bytes) -> StorageProbe:
    with owned_connection(path=path, key=key) as db:
        db.revalidate_storage_path()
        qualified_database_identity(path)
        cipher = str(db.execute("PRAGMA cipher_version").fetchone()[0])
        integrity = not db.execute("PRAGMA cipher_integrity_check").fetchall()
        return StorageProbe(
            platform.platform(),
            platform.machine(),
            platform.python_version(),
            "sqlcipher3==0.6.2",
            sqlcipher3.sqlite_version,
            cipher,
            SQLCIPHER_OPEN_FLAGS,
            integrity,
            "0o600",
        )
```

- [ ] **Step 2: Add the two direct CLI imports.**

In `storage_probe.py`, add:

```python
from uuid import uuid4

from tuntun_core.adapters.sqlcipher.native_terminal import publisher_cleanup_pending
```

Keep the existing `open_sqlcipher` import because migration-graph verification later
in this module still uses it.

- [ ] **Step 3: Replace the existing restore function with this wrapper and complete locked body.**

```python
def _restore_verified_sqlcipher_backup(
    backup_path: Path,
    database: Path,
    key: bytes,
) -> None:
    from tuntun_core.adapters.sqlcipher.restore_ownership import restore_with_sql_closure

    restore_with_sql_closure(
        database=database,
        key=key,
        operation_id=uuid4(),
        publish=lambda: _restore_verified_sqlcipher_backup_locked(
            backup_path,
            database,
            key,
        ),
    )


def _restore_verified_sqlcipher_backup_locked(
    backup_path: Path,
    database: Path,
    key: bytes,
) -> None:
    parent = database.parent
    parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    parent_fd = _open_restore_directory(parent)
    backup_fd = -1
    prior_fd = -1
    staging_fd = -1
    rollback_fd = -1
    staging_name: str | None = None
    staging_identity: _RestoreFileIdentity | None = None
    rollback_name: str | None = None
    rollback_identity: _RestoreFileIdentity | None = None
    published = False
    try:
        prior_fd, prior_identity = _open_optional_restore_file(parent_fd, database.name)
        backup_fd, backup_identity = _open_restore_source(backup_path)
        _verify_sqlcipher_file(backup_path, key)
        _require_path_identity(backup_path, backup_identity)
        staging_name, staging_fd = _create_restore_temp(parent_fd, database.name, "restore.tmp")
        _copy_regular_fd(backup_fd, staging_fd, backup_identity.size)
        os.fsync(staging_fd)
        staging_identity = _identity_from_fd(staging_fd)
        _require_named_identity(parent_fd, staging_name, staging_identity)
        _close_fd(staging_fd)
        staging_fd = -1
        _require_path_identity(backup_path, backup_identity)
        _verify_sqlcipher_file(parent / staging_name, key)
        _require_named_identity(parent_fd, staging_name, staging_identity)
        if prior_fd >= 0 and prior_identity is not None:
            rollback_name, rollback_fd = _create_restore_temp(
                parent_fd,
                database.name,
                "rollback",
            )
            _copy_regular_fd(prior_fd, rollback_fd, prior_identity.size)
            os.fsync(rollback_fd)
            rollback_identity = _identity_from_fd(rollback_fd)
            _require_named_identity(parent_fd, rollback_name, rollback_identity)
            _close_fd(rollback_fd)
            rollback_fd = -1
        _require_optional_existing_identity(parent_fd, database.name, prior_identity)
        os.replace(
            staging_name,
            database.name,
            src_dir_fd=parent_fd,
            dst_dir_fd=parent_fd,
        )
        published = True
        staging_name = None
        _require_named_identity(parent_fd, database.name, staging_identity)
        _fsync_named_restore_file(parent_fd, database.name)
        os.fsync(parent_fd)
        if rollback_name is not None and rollback_identity is not None:
            with suppress(OSError):
                _unlink_named_if_identity(parent_fd, rollback_name, rollback_identity)
                rollback_name = None
                rollback_identity = None
                os.fsync(parent_fd)
    except BaseException:
        if publisher_cleanup_pending():
            raise
        if staging_fd >= 0:
            _close_fd(staging_fd)
        if rollback_fd >= 0:
            _close_fd(rollback_fd)
        if staging_name is not None and staging_identity is not None:
            with suppress(OSError):
                _unlink_named_if_identity(parent_fd, staging_name, staging_identity)
        if published and staging_identity is not None:
            if rollback_name is not None and rollback_identity is not None:
                if _named_identity_matches(
                    parent_fd,
                    database.name,
                    staging_identity,
                ) and _named_identity_matches(parent_fd, rollback_name, rollback_identity):
                    with suppress(OSError):
                        os.replace(
                            rollback_name,
                            database.name,
                            src_dir_fd=parent_fd,
                            dst_dir_fd=parent_fd,
                        )
                        rollback_name = None
                        rollback_identity = None
            else:
                with suppress(OSError):
                    _unlink_named_if_identity(parent_fd, database.name, staging_identity)
        if not published and rollback_name is not None and rollback_identity is not None:
            with suppress(OSError):
                _unlink_named_if_identity(parent_fd, rollback_name, rollback_identity)
        with suppress(OSError):
            os.fsync(parent_fd)
        raise
    finally:
        for fd in (rollback_fd, staging_fd, prior_fd, backup_fd, parent_fd):
            _close_fd(fd)
```

The pending guard is the first exception statement. It intentionally skips even the
staging-fd close in that branch because ordinary descriptor cleanup still occurs in
the outer `finally`; no database/staging/rollback pathname is unlinked or replaced
while the exact SQLCipher original remains pending.

- [ ] **Step 4: ROOT reruns the Task 1 node and requires GREEN.**

Use the exact Task 1 command. Expected: one pass, real restored probe value,
permanent external fence and `closed_restore` with the same fence operation ID.

### Task 4: Replace the initial RED file with complete lifetime and cleanup coverage

**Files:**

- Modify: `tests/integration/cli/test_direct_restore_continuity.py`
- Test: `tests/integration/cli/test_direct_restore_continuity.py`

**Interfaces:**

- Exercises the real Typer entry point for success, projection failure and exact
  source/staging native failure.
- Uses the direct function only for cleanup-error, constructor-error and event-loop
  boundary contracts.

- [ ] **Step 1: Replace the initial test file with this complete final content.**

```python
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from threading import get_ident
from uuid import uuid4

import pytest
from sqlalchemy import Engine
from tuntun_core.adapters.sqlcipher import connection as connection_module
from tuntun_core.adapters.sqlcipher import native_terminal
from tuntun_core.adapters.sqlcipher import restore_ownership
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    open_sqlcipher,
)
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.adapters.sqlcipher.probe import probe_storage
from tuntun_core.cli.commands import storage_probe as storage_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy.lifecycle import ReleaseLayout
from tuntun_core.deploy.ownership_store import OwnershipStore
from tuntun_core.services.data_lifecycle.restore_reconciliation import (
    restore_requires_reconciliation,
)
from typer.testing import CliRunner

KEY = bytes(range(32))


@dataclass(frozen=True, slots=True)
class _RealRestore:
    layout: ReleaseLayout
    backup: Path


def _write_probe(path: Path, value: str) -> None:
    database = open_sqlcipher(path, KEY)
    try:
        database.execute("CREATE TABLE direct_restore_probe(value TEXT NOT NULL)")
        database.execute("INSERT INTO direct_restore_probe(value) VALUES (?)", (value,))
    finally:
        database.close()


def _read_database(path: Path) -> tuple[str, str, str | None]:
    database = open_sqlcipher(path, KEY)
    try:
        probe = str(database.execute("SELECT value FROM direct_restore_probe").fetchone()[0])
        state, closure_id = database.execute(
            "SELECT state,closure_id FROM installation_ownership WHERE singleton=1"
        ).fetchone()
        return probe, str(state), None if closure_id is None else str(closure_id)
    finally:
        database.close()


def _restore_temps(target: Path, suffix: str) -> list[Path]:
    return list(target.parent.glob(f".{target.name}.*.{suffix}"))


def _finish_retained_publisher(holder: restore_ownership.PublisherLease) -> None:
    invocation = holder.invocation
    assert invocation is not None
    original = invocation.pending
    assert original is not None
    factory = holder.factory

    async def finish_on_creator() -> None:
        loop = asyncio.get_running_loop()

        def close_original() -> None:
            assert get_ident() == invocation.worker
            original.close_once()

        await loop.run_in_executor(factory._executor, close_original)
        assert original.complete
        await loop.run_in_executor(factory._executor, factory._engine.dispose)

    asyncio.run(finish_on_creator())
    factory._executor.shutdown(wait=True, cancel_futures=False)
    holder.context.__exit__(None, None, None)
    assert factory._publisher_quarantine is invocation
    assert holder in restore_ownership._PUBLISHER_LEASES


@pytest.fixture
def real_restore(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _RealRestore:
    layout = ReleaseLayout.for_home(tmp_path.resolve() / "account")
    layout.ensure_owner_only_roots()
    backup = tmp_path.resolve() / "verified-source.db"
    upgrade_encrypted(backup, KEY, backup=None)
    _write_probe(backup, "restored")
    upgrade_encrypted(layout.database, KEY, backup=None)
    _write_probe(layout.database, "prior")
    monkeypatch.setattr(storage_commands, "layout", lambda: layout)
    monkeypatch.setattr(storage_commands, "_read_lifecycle_database_key", lambda: KEY)
    return _RealRestore(layout, backup)


def test_storage_restore_cli_fences_projects_and_finishes_local_scope(
    real_restore: _RealRestore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    factories: list[AsyncUnitOfWorkFactory] = []
    before = len(restore_ownership._PUBLISHER_LEASES)
    real_factory_close = AsyncUnitOfWorkFactory.aclose
    real_engine_dispose = Engine.dispose

    async def observe_factory_close(factory: AsyncUnitOfWorkFactory) -> None:
        active = [
            holder
            for holder in restore_ownership._PUBLISHER_LEASES[before:]
            if holder.factory is factory
        ]
        assert len(active) == 1
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(real_restore.layout.database).locked():
                raise AssertionError("direct finish_scope lost ownership lease")
        events.append("factory:close")
        factories.append(factory)
        await real_factory_close(factory)

    def observe_engine_dispose(engine: Engine, close: bool = True) -> None:
        assert factories and engine is factories[-1]._engine
        events.append("engine:dispose")
        real_engine_dispose(engine, close=close)

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "aclose", observe_factory_close)
    monkeypatch.setattr(Engine, "dispose", observe_engine_dispose)
    result = CliRunner().invoke(
        app,
        ["storage", "restore", "--backup", str(real_restore.backup), "--json"],
    )

    assert result.exit_code == 0, result.output
    assert events == ["factory:close", "engine:dispose"]
    assert len(factories) == 1 and factories[0]._closed
    assert len(restore_ownership._PUBLISHER_LEASES) == before
    with OwnershipStore(real_restore.layout.database).locked() as ownership:
        fence = ownership.require_fenced()
    assert fence.reason == "restore"
    assert _read_database(real_restore.layout.database) == (
        "restored",
        "closed_restore",
        fence.first_operation_id,
    )
    assert _read_database(real_restore.backup) == ("restored", "unavailable", None)


def test_storage_restore_projection_failure_keeps_published_data_and_fence(
    real_restore: _RealRestore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failure = RuntimeError("synthetic direct projection failure")
    before = len(restore_ownership._PUBLISHER_LEASES)

    def fail_projection(tx: object, *, fence: object) -> bool:
        del tx, fence
        raise failure

    monkeypatch.setattr(
        restore_ownership,
        "project_restore_closure_in_tx",
        fail_projection,
    )
    result = CliRunner().invoke(
        app,
        ["storage", "restore", "--backup", str(real_restore.backup), "--json"],
    )

    assert result.exit_code == 70, result.output
    assert "synthetic direct projection failure" in result.output
    assert restore_requires_reconciliation(failure)
    assert len(restore_ownership._PUBLISHER_LEASES) == before
    assert connection_module._registry_snapshot(real_restore.layout.database) is None
    with OwnershipStore(real_restore.layout.database).locked() as ownership:
        ownership.require_fenced()
    assert _read_database(real_restore.layout.database) == ("restored", "unavailable", None)
    assert _restore_temps(real_restore.layout.database, "restore.tmp") == []
    assert _restore_temps(real_restore.layout.database, "rollback") == []


@pytest.mark.parametrize("failure_point", ["source", "staging"])
def test_storage_restore_probe_close_pending_suppresses_destructive_cleanup(
    real_restore: _RealRestore,
    monkeypatch: pytest.MonkeyPatch,
    failure_point: str,
) -> None:
    target = real_restore.layout.database
    prior_bytes = target.read_bytes()
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    failure = RuntimeError(f"synthetic direct {failure_point} probe close failure")
    attempts: list[QualifiedSQLCipherConnection] = []
    captured: list[QualifiedSQLCipherConnection] = []
    before = len(restore_ownership._PUBLISHER_LEASES)

    def selected(native: QualifiedSQLCipherConnection) -> bool:
        guard = native._path_guard
        if guard is None:
            return False
        if failure_point == "source":
            return guard.path == real_restore.backup
        return (
            guard.path.parent == target.parent
            and guard.path.name.startswith(f".{target.name}.")
            and guard.path.name.endswith(".restore.tmp")
        )

    def fail_selected(native: QualifiedSQLCipherConnection) -> None:
        if selected(native):
            if not captured:
                captured.append(native)
            assert captured[0] is native
            attempts.append(native)
            raise failure
        real_close(native)

    monkeypatch.setattr(
        QualifiedSQLCipherConnection,
        "_close_sqlcipher_base",
        fail_selected,
    )
    try:
        result = CliRunner().invoke(
            app,
            ["storage", "restore", "--backup", str(real_restore.backup), "--json"],
        )
        retained = restore_ownership._PUBLISHER_LEASES[before:]
        assert result.exit_code == 70, result.output
        assert str(failure) in result.output
        assert len(retained) == 1
        holder = retained[0]
        invocation = holder.invocation
        assert invocation is not None and invocation.pending is invocation.original
        assert invocation.pending is not None
        assert invocation.pending.native is captured[0]
        assert invocation.pending.guard is not None
        assert invocation.pending.thread == invocation.worker
        assert len(attempts) == 3 and all(item is captured[0] for item in attempts)
        assert holder.reconciliation.terminal_quarantined
        assert holder.factory._publisher_quarantine is invocation
        assert not holder.factory._closed
        assert holder.ownership.require_fenced().reason == "restore"
        assert restore_requires_reconciliation(failure)
        assert target.read_bytes() == prior_bytes
        staging = _restore_temps(target, "restore.tmp")
        if failure_point == "source":
            assert staging == []
        else:
            assert staging == [invocation.pending.guard.path]
        assert _restore_temps(target, "rollback") == []
    finally:
        monkeypatch.setattr(
            QualifiedSQLCipherConnection,
            "_close_sqlcipher_base",
            real_close,
        )
        for holder in restore_ownership._PUBLISHER_LEASES[before:]:
            _finish_retained_publisher(holder)


def test_standalone_probe_retains_failed_original_and_cleans_on_creator_thread(
    real_restore: _RealRestore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    failure = RuntimeError("synthetic standalone probe close failure")
    attempts: list[QualifiedSQLCipherConnection] = []
    before = len(native_terminal._unscoped_originals)

    def fail_backup(native: QualifiedSQLCipherConnection) -> None:
        guard = native._path_guard
        if guard is not None and guard.path == real_restore.backup:
            attempts.append(native)
            raise failure
        real_close(native)

    monkeypatch.setattr(
        QualifiedSQLCipherConnection,
        "_close_sqlcipher_base",
        fail_backup,
    )
    original: native_terminal.NativeTerminal | None = None
    try:
        with pytest.raises(RuntimeError) as caught:
            probe_storage(real_restore.backup, KEY)
        assert caught.value is failure
        retained = native_terminal._unscoped_originals[before:]
        assert len(retained) == 1
        original = retained[0]
        assert original.thread == get_ident()
        assert len(attempts) == 3
        assert original.native is attempts[0]
        assert all(item is attempts[0] for item in attempts)
        assert not original.complete
    finally:
        monkeypatch.setattr(
            QualifiedSQLCipherConnection,
            "_close_sqlcipher_base",
            real_close,
        )
        retained = native_terminal._unscoped_originals[before:]
        if retained:
            # Recover the exact fixture-owned original even if an assertion
            # failed before the local `original` assignment above.
            for terminal in retained:
                assert terminal.thread == get_ident()
                terminal.close_once()
        elif attempts:
            # Baseline-only failure cleanup: this synchronous fixture observed
            # the original on the current creator thread before any retention.
            attempts[0].close()
    assert original is not None and original.complete
    assert original in native_terminal._unscoped_originals
    assert connection_module._registry_snapshot(real_restore.backup) is None


def test_direct_scope_cleanup_preserves_factory_error_before_engine_error(
    real_restore: _RealRestore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory_error = RuntimeError("synthetic direct factory cleanup failure")
    engine_error = RuntimeError("synthetic direct engine cleanup failure")
    factories: list[AsyncUnitOfWorkFactory] = []
    events: list[str] = []
    before = len(restore_ownership._PUBLISHER_LEASES)
    real_factory_close = AsyncUnitOfWorkFactory.aclose
    real_engine_dispose = Engine.dispose

    async def fail_after_factory_close(factory: AsyncUnitOfWorkFactory) -> None:
        await real_factory_close(factory)
        factories.append(factory)
        events.append("factory:close")
        raise factory_error

    def fail_after_engine_dispose(engine: Engine, close: bool = True) -> None:
        real_engine_dispose(engine, close=close)
        if factories and engine is factories[-1]._engine:
            events.append("engine:dispose")
            raise engine_error

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "aclose", fail_after_factory_close)
    monkeypatch.setattr(Engine, "dispose", fail_after_engine_dispose)
    operation_id = uuid4()
    with pytest.raises(RuntimeError) as caught:
        restore_ownership.restore_with_sql_closure(
            database=real_restore.layout.database,
            key=KEY,
            operation_id=operation_id,
            publish=lambda: storage_commands._restore_verified_sqlcipher_backup_locked(
                real_restore.backup,
                real_restore.layout.database,
                KEY,
            ),
        )

    assert caught.value is factory_error
    assert events == ["factory:close", "engine:dispose"]
    assert "additional restore terminal cleanup failure" in " ".join(
        getattr(factory_error, "__notes__", ())
    )
    assert restore_requires_reconciliation(factory_error)
    assert len(factories) == 1 and factories[0]._closed
    assert len(restore_ownership._PUBLISHER_LEASES) == before
    with OwnershipStore(real_restore.layout.database).locked() as ownership:
        fence = ownership.require_fenced()
    assert fence.first_operation_id == str(operation_id)
    assert _read_database(real_restore.layout.database) == (
        "restored",
        "closed_restore",
        str(operation_id),
    )


def test_direct_factory_constructor_failure_disposes_engine_and_preserves_first_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = tmp_path.resolve() / "unused.db"
    factory_error = RuntimeError("synthetic direct factory constructor failure")
    engine_error = RuntimeError("synthetic constructor engine disposal failure")
    events: list[str] = []
    before = len(restore_ownership._PUBLISHER_LEASES)

    class _Engine:
        def dispose(self) -> None:
            events.append("engine:dispose")
            raise engine_error

    engine = _Engine()

    def create_engine(path: Path, key: bytes) -> _Engine:
        assert path == database and key == KEY
        return engine

    def create_factory(value: object) -> None:
        assert value is engine
        events.append("factory:construct")
        raise factory_error

    monkeypatch.setattr(restore_ownership, "create_sqlcipher_engine", create_engine)
    monkeypatch.setattr(restore_ownership, "AsyncUnitOfWorkFactory", create_factory)
    with pytest.raises(RuntimeError) as caught:
        restore_ownership.restore_with_sql_closure(
            database=database,
            key=KEY,
            operation_id=uuid4(),
            publish=lambda: pytest.fail("publication ran after factory construction failure"),
        )

    assert caught.value is factory_error
    assert events == ["factory:construct", "engine:dispose"]
    assert "additional restore terminal cleanup failure" in " ".join(
        getattr(factory_error, "__notes__", ())
    )
    assert not restore_requires_reconciliation(factory_error)
    assert len(restore_ownership._PUBLISHER_LEASES) == before
    assert not (database.parent / "ownership-continuity").exists()


@pytest.mark.asyncio
async def test_direct_restore_boundary_rejects_an_existing_event_loop(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden_engine(path: Path, key: bytes) -> None:
        del path, key
        raise AssertionError("engine created inside caller event loop")

    monkeypatch.setattr(restore_ownership, "create_sqlcipher_engine", forbidden_engine)
    with pytest.raises(RuntimeError, match="cannot run inside an event loop"):
        restore_ownership.restore_with_sql_closure(
            database=tmp_path.resolve() / "unused.db",
            key=KEY,
            operation_id=uuid4(),
            publish=lambda: pytest.fail("publication ran inside caller event loop"),
        )
```

- [ ] **Step 2: ROOT runs the complete direct suite.**

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/integration/cli/test_direct_restore_continuity.py --tb=short
```

Expected: eight collected cases pass (the source/staging parameterization contributes
two). No test may clear `_publisher_quarantine`, remove retained holder/original
records, close an original on a different thread, or leave an ownership flock,
executor or SQLCipher registry entry live.

### Task 5: Preserve the eleven byte-oriented file-mechanics fixtures explicitly

**Files:**

- Modify: `tests/integration/cli/test_installed_storage_cli.py`
- Test: `tests/integration/cli/test_installed_storage_cli.py`

**Interfaces:**

- The old tests intentionally use arbitrary bytes and a stub verifier to isolate fd
  identity/rename/fsync behavior. They cannot enter real SQL projection.
- The fixture is named and opt-in, never autouse, so it cannot affect the new real
  acceptance suite.

- [ ] **Step 1: Add exact imports for the fixture.**

```python
from collections.abc import Callable
from uuid import UUID

from tuntun_core.adapters.sqlcipher import restore_ownership
```

- [ ] **Step 2: Add this fixture immediately before `_patch_storage_restore_key_and_verifier`.**

```python
@pytest.fixture
def file_only_restore_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    def publish_only(
        *,
        database: Path,
        key: bytes,
        operation_id: UUID,
        publish: Callable[[], None],
    ) -> None:
        assert database.is_absolute()
        assert key == KEY
        assert type(operation_id) is UUID and operation_id.int != 0
        publish()

    monkeypatch.setattr(restore_ownership, "restore_with_sql_closure", publish_only)
```

This is a test-only scope bypass for legacy arbitrary-byte fixtures. It does not
stand in for direct continuity evidence; the new suite supplies that evidence.

- [ ] **Step 3: Add `file_only_restore_scope: None` to all eleven existing restore test signatures.**

Make no body change. The exact functions are:

```text
test_storage_restore_ignores_precreated_predictable_symlink_without_clobbering_external_file
test_storage_restore_rejects_backup_symlink_and_preserves_prior_database
test_storage_restore_rejects_backup_hardlink_and_preserves_prior_database
test_storage_restore_rejects_backup_path_swap_after_secure_open_and_cleans_staging
test_storage_restore_rejects_existing_database_symlink_without_touching_external_target
test_storage_restore_rejects_existing_database_nonregular_without_publish
test_storage_restore_rejects_existing_database_hardlink_before_publish
test_storage_restore_fsyncs_staged_regular_file_before_rename_and_parent_after_rename
test_storage_restore_replace_failure_preserves_prior_database_and_removes_staging
test_storage_restore_publish_fsync_failure_rolls_back_prior_database
test_storage_restore_cleans_staging_and_preserves_prior_database_when_verification_fails
```

The explicit fixture parameter is required even on nodes that do not call
`_patch_storage_restore_key_and_verifier`; no module-wide or autouse projection stub
is permitted.

- [ ] **Step 4: ROOT runs only the direct file-mechanics selection.**

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/integration/cli/test_installed_storage_cli.py -k 'storage_restore' --tb=short
```

Expected: eleven selected passes. The installed help subprocess and unrelated
preflight nodes must be deselected.

### Task 6: Finite compatibility, statics and source audit

**Files:**

- Verify only; repair only an observed failure inside the selected paths.

- [ ] **Step 1: ROOT runs the audited real probe and exact native lifetime gates.**

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/security/test_sqlcipher.py::test_probe_is_sanitized_and_records_driver_runtime \
  tests/integration/storage/test_native_terminal_lifetime.py::test_uncaptured_qualified_original_never_acknowledges_swallowed_close \
  tests/integration/storage/test_prebind_native_terminal.py::test_sync_prebind_error_retained_before_termination_without_outer_close \
  --tb=short
```

Expected: three passes. These use temporary synthetic SQLCipher only and no installed
state or native authentication.

- [ ] **Step 2: ROOT runs the accepted managed-helper default-caller compatibility nodes.**

After managed acceptance, use the exact accepted node names in
`tests/integration/data_lifecycle/test_restore_ownership_projection.py`:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_native_close_pending_preserves_published_files \
  tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_projection_failure_preserves_completed_restore_and_original_error \
  tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_success_returns_only_after_sql_closure \
  --tb=short
```

Expected: four passes. These prove callers omitting `finish_scope` retain their
accepted long-lived behavior. If accepted managed naming differs at handback, ROOT
must update this brief to the exact accepted node names before dispatch rather than
silently broadening the gate.

- [ ] **Step 3: ROOT runs statics on only the selected source/test paths.**

```text
.venv/bin/python -m ruff check --no-cache \
  apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/probe.py \
  apps/core/src/tuntun_core/cli/commands/storage_probe.py \
  tests/integration/cli/test_direct_restore_continuity.py \
  tests/integration/cli/test_installed_storage_cli.py

.venv/bin/python -m ruff format --check --no-cache \
  apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/probe.py \
  apps/core/src/tuntun_core/cli/commands/storage_probe.py \
  tests/integration/cli/test_direct_restore_continuity.py \
  tests/integration/cli/test_installed_storage_cli.py

env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src \
  .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null \
  apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/probe.py \
  apps/core/src/tuntun_core/cli/commands/storage_probe.py
```

Expected: Ruff, format check and strict mypy all pass. Do not run an autoformatter;
repair only the selected source through reviewed patches.

- [ ] **Step 4: Perform the final source audit.**

ROOT reads the exact diff and verifies:

- only the three selected production paths and two selected test paths changed;
- the managed helper body differs only by the approved optional callback plus the
  new synchronous wrapper/imports;
- callback order is projection terminal acknowledgement, direct factory close,
  engine dispose, ownership-context exit, failure classification, then holder/state
  retirement;
- constructor failure disposes the engine before any holder/fence exists and keeps
  the constructor error primary;
- source and staging probes execute inside one factory-issued publisher worker;
- the pending guard is first in the locked file body's exception branch;
- descriptor cleanup remains in `finally`, while pending-native pathname cleanup is
  suppressed;
- managed/default callers pass no `finish_scope` and remain unchanged;
- the named file-only fixture cannot affect the new real suite;
- no lifecycle rollback, installed state, Keychain, native auth, clock, device, VPN,
  network or Git scope entered the change; and
- the checkpoint is reported only as direct storage restore continuity, not
  previous-release rollback, fresh-Mac continuity, whole installation continuity or
  Phase 1 completion.

## Self-review record

- **Spec coverage:** meaningful existing-entrypoint RED, approved optional cleanup,
  worker-owned direct publication, source/staging pending suppression, standalone
  probe retention, creator-worker cleanup, projection failure, cleanup-error order,
  constructor failure, event-loop rejection, legacy byte fixture isolation and
  finite compatibility gates are all mapped above.
- **No placeholders:** every production replacement and every new test body is
  complete. Existing byte-test bodies are intentionally unchanged; all eleven exact
  function names and the sole signature addition are enumerated.
- **Type consistency:** the publisher callback takes both `PublicationCompletion`
  and `PublisherLease`; `finish_scope` is `Callable[[], Awaitable[None]] | None`;
  the synchronous publisher remains `Callable[[], None]`; the locked file body keeps
  `(Path, Path, bytes) -> None`.
- **Scope:** lifecycle upgrade/repair rollback is explicitly deferred. No existing
  major policy question is changed.

This plan was authored from source only. No test, import, interpreter, linter,
formatter, type checker, Git command or external/installed/native operation was run.

## ROOT pre-dispatch corrections (2026-09-24)

Preserve the accepted PEP 695 `run_fenced_restore[ResultT]` spelling and all three
non-throwing diagnostic-note guards added by the managed review correction. Do not
replace `_preserve`, `NativeTerminal`, or async-UoW cleanup code from older drafts.
The optional callback and synchronous wrapper are the only managed-helper behavior
changes in this scope. Mechanical Ruff formatting is permitted on the exact five
owned paths if required; the preceding no-autoformatter wording is superseded.
The implementation worker may execute only these named offline gates after ROOT
explicitly transfers runtime custody. All external/installed/Git holds remain.
