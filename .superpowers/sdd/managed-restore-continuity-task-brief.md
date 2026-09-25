# Managed restore continuity implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development or
> superpowers:executing-plans for implementation and independent review. ROOT owns
> all runtime until explicit transfer. This author performed source reads only.

**Goal:** Connect real BackupService restore, the admitted managed publisher, its
exact native lifetime, permanent exclusion and owned SQL closure, while preserving
original errors/cancellation and preventing catalog writes behind quarantine.

**Architecture:** One pre-registered holder spans publication and projection under
the installation lock. Factory-issued worker originals and original async UoWs have
separate sticky denial slots. A service-level negative classification record is
registered before SQL and retains that holder if optional diagnostic allocation
fails; successful and ordinarily classified terminal operations retire their records.

**Tech Stack:** Existing Python 3.12, SQLAlchemy/SQLCipher, asyncio, Alembic, pytest,
synthetic archive fixtures, existing `.venv`; no packages or installed execution.

## Constraints, accepted prerequisites and exact paths

The shared prerequisite in `.superpowers/sdd/native-prebind-denial-task-brief.md`
is ROOT-accepted: fresh 234 passed in 33.97s (chunk `8c19c6`), Ruff3/format3/mypy2
pass, independent Compliant/Approved review. Its `NativeTerminal._pending_initialization` sticky
denial and UnitOfWork acquisition retention are dependencies, not work to replay.
Accepted producer v2, immutable witness store, strict SQL ownership projection,
canonical enrollment closure, migration native cleanup and original native worker
rules also remain inputs. Preserve all unrelated dirty work. No commits/Git writes,
network, installs/uv, native auth/Keychain, installed DB, clock/settings, device or
VPN operations. This brief grants no runtime authority.

One connected increment, eight production paths (the shared prebind UoW path has
been removed from this ownership list; the service-layer correction adds one path):

1. Modify `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py` — append
   publisher invocation/short scope; preserve accepted NativeTerminal class.
2. Modify `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py` —
   original-UoW cleanup evidence and two fail-fast factory quarantines.
3. Create `apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py` —
   registered lifetime holder, fenced managed publication, original SQL projection.
4. Modify `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py` — actual
   managed switcher, configured target, checkpoint lifetime, destructive guards.
5. Create `apps/core/src/tuntun_core/services/data_lifecycle/restore_reconciliation.py`
   — dependency-free negative classification, no adapter import or positive authority.
6. Modify `apps/core/src/tuntun_core/services/data_lifecycle/backup.py` — actual
   no-catalog-write reconciliation gate.
7. Modify `apps/core/src/tuntun_core/bootstrap/action_memory.py` — known path in the
   real default-switcher builder; preserve injected backups/switcher behavior.
8. Modify `apps/core/src/tuntun_core/bootstrap/container.py` — pass configured path.

Test ownership: create
`tests/integration/data_lifecycle/test_restore_ownership_projection.py`; narrowly
modify `tests/integration/data_lifecycle/test_backup_restore.py` for existing
file-only fixtures; add the exact path assertion below in
`tests/integration/identity/test_production_container_wiring.py`. Existing native,
prebind, transaction and dependency-direction suites are gate inputs, not edit
targets. Write implementation evidence only to
`.superpowers/sdd/managed-restore-continuity-task-report.md`.

Deferred: synchronous CLI/probe restore, fresh-Mac/StagedRestore, startup,
old-release upgrade/repair rollback, general migration closure and whole Phase 1.
Do not import fresh-Mac test modules or copy their callback/scope implementations.
No `probe.py`, `storage_probe.py`, `unit_of_work.py`, or migration edit belongs here.

## Source selection and supersession

Paths in this section are `.superpowers/sdd/` relative. ROOT must read each selected
complete body before runtime dispatch. These are incorporation references, not
permission to invent bodies or copy the historical plans wholesale.

- `installation-ownership-projection-plan-appendix.md` §1, lines 36–114: use its
  complete `AsyncUnitOfWork.aclose`, `_terminal_cleanup_failed` constructor field,
  and complete `quarantine_original_uow` / `_require_no_terminal_quarantine` bodies.
  The combined quarantine property and call ordering are replaced below.
- Same appendix §2: use unchanged complete `project_restore_closure_in_tx`
  (149–157), `_preserve` (213–219), `_QuarantinedProjection` and its process list
  (221–233), and `_close_original` (236–247). Replace every other §2 body with the
  complete bodies below. In particular do not retain its post-failure-only holder
  allocation or its unguarded `_mark_failure` call.
- Same appendix §4, lines 518–612: use its complete frozen
  `_KNOWN_LEGACY_OWNERSHIP_HEADS` and `require_known_legacy_negative_in_tx` unchanged.
  This negative legacy helper stays restore-only; the shared SQL parser stays strict.
- `publisher-native-lifetime-plan.md` “Deferred connected scope additions,”
  lines 186–324, and Task 2, lines 434–604: the complete corrected bodies below
  supersede their publisher/holder/factory wiring, including both `native is not
  None` validators. Do not replay historical Task 1 or positive-readback wiring.
- `native-restore-integration-reconciliation.md` “Preserve pending checkpoint error
  identity” is incorporated exactly below. Its “finite finally” policy is retained
  in the new connected tests, including RED cleanup before invocation assignment.
- `postproducer-execution-audit.md` is the requirements checklist for this brief.
  No unchanged draft sentence overrides its destructive-cleanup exception or
  preassignment requirements.

## Task 1: Tests and meaningful RED before connected implementation

- [ ] Save ROOT-owned beforeimages/hashes of the eight existing paths that will be
  edited (six production and two existing tests). New files have no beforeimage.
- [ ] First add only the existing-fixture behavioral RED below to
  `test_restore_ownership_projection.py`. It imports no absent new module. The
  actual managed switcher must return without an external fence on baseline source;
  the assertion exposes that missing behavior, rather than merely failing import.

```python
import pytest
from tuntun_core.deploy.ownership_store import OwnershipStore
from tests.integration.data_lifecycle import test_backup_restore as managed
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlBackupRestoreSwitcher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine


@pytest.mark.asyncio
async def test_managed_restore_requires_permanent_external_exclusion(tmp_path):
    source = tmp_path.resolve() / "source.db"
    target = tmp_path.resolve() / "target.db"
    managed._write_sqlcipher_probe(source, "restored")
    managed._write_sqlcipher_probe(target, "prior")
    engine = create_sqlcipher_engine(target, managed.SQLCIPHER_DB_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    # This first RED exercises the ownership boundary before any absent helper
    # import. Acquire a real verified archive through the final fixture below
    # instead of constructing an unauthenticated VerifiedBackup.
    from uuid import uuid4
    service = managed.BackupService(
        database=managed._Database(source), keys=managed._Keys(),
        recipients=managed._Recipients(),
        catalog=managed.InMemoryManagedBackupCatalog(clock=lambda: managed.NOW),
        presence=managed._PresenceVerifier(),
        switcher=SqlBackupRestoreSwitcher(factory, database_path=target),
        quarantine_dir=tmp_path / "quarantine",
        binding_verifier=managed.ActionBindingVerifier(),
        parameter_verifier=managed.ActionParameterBindingVerifier(
            managed.PARAMETER_ROOT, key_id=managed.PARAMETER_KEY_ID,
        ),
    )
    try:
        recipient = managed._recovery_command("owner-recovery-v1")
        await service.create_recovery_recipient(
            recipient, managed._auth(recipient.binding), "signed-local-presence",
        )
        create = managed._create_command(tmp_path, uuid4(), "owner-recovery-v1")
        created = await service.create(create, managed._auth(create.binding))
        restore = managed._restore_command(create.backup_id, created.manifest_sha256)
        await service.restore(restore, managed._auth(restore.binding))
        with OwnershipStore(target).locked() as store:
            store.require_fenced()
    finally:
        await factory.aclose()
        engine.dispose()
```

Run this exact node:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_restore_ownership_projection.py::test_managed_restore_requires_permanent_external_exclusion --tb=short
```

Expected baseline failure is
`ownership_closure_unconfirmed` after actual restore. Replace this baseline-only
file with the complete selected fixture/tests in Task 4 before production work;
the final fixtures use migrated source snapshots, not this file-only baseline.

## Task 2: Complete production additions and corrected retention bodies

### 2A. Layer-safe classification registered before SQL

Create `services/data_lifecycle/restore_reconciliation.py` with this complete body.
The process list is private negative evidence. Nothing here authorizes a SQL write,
restore, close, owner session or successful receipt. No adapter import is permitted.

```python
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

_SEAL = object()
_ATTRIBUTE = "_tuntun_restore_projection_failure"


class RestoreReconciliationState:
    def __init__(self, operation_id: UUID) -> None:
        self.operation_id = operation_id
        self.publication_completed = False
        self.terminal_quarantined = False
        self.error: BaseException | None = None
        self.keepalive: object | None = None


_RESTORE_STATES: list[RestoreReconciliationState] = []


def register_restore_state(state: RestoreReconciliationState) -> None:
    _RESTORE_STATES.append(state)


def retire_restore_state(state: RestoreReconciliationState) -> None:
    if state.terminal_quarantined:
        raise RuntimeError("restore_quarantine_is_permanent")
    _RESTORE_STATES.remove(state)
    state.keepalive = None


@dataclass(frozen=True, slots=True)
class _ProjectionFailure:
    seal: object
    operation_id: UUID
    publication_completed: bool
    terminal_quarantined: bool


def mark_restore_failure(state: RestoreReconciliationState, error: BaseException) -> None:
    # The original reference precedes optional allocation and attribute attachment.
    state.error = error
    marker = _ProjectionFailure(
        _SEAL, state.operation_id, state.publication_completed, state.terminal_quarantined,
    )
    BaseException.__setattr__(error, _ATTRIBUTE, marker)


def restore_requires_reconciliation(error: BaseException) -> bool:
    # No tuple/snapshot/callback allocation precedes the fail-closed fallback.
    for state in _RESTORE_STATES:
        if state.error is error and (
            state.publication_completed or state.terminal_quarantined
        ):
            return True
    try:
        marker = BaseException.__getattribute__(error, _ATTRIBUTE)
    except AttributeError:
        return False
    return (
        type(marker) is _ProjectionFailure
        and marker.seal is _SEAL
        and (marker.publication_completed or marker.terminal_quarantined)
    )
```

### 2B. Publisher originals: preserve captured, rejected and prebind distinctions

In `native_terminal.py` add imports `Callable`, `ContextVar`, `Path`, `Any`,
`Engine`, and `.connection.open_sqlcipher` (SQLCipherCleanupError is present from
the accepted prerequisite). Append the following whole bodies; keep the accepted
NativeTerminal unchanged.

```python
_publisher: ContextVar[PublisherInvocation | None] = ContextVar(
    "sqlcipher_publisher_original", default=None,
)
_unscoped_originals: list[NativeTerminal] = []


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
            or self.pending is not original
            or self.worker != get_ident()
            or self.finished
            or original.complete
            or not original.failed
            or (original.native is None and original._rejected_native is None
                and original._pending_initialization is None)
        ):
            raise RuntimeError("failed_original_publisher_required")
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
        returned_native = (
            connection.connection.driver_connection if engine is not None else connection
        )
        if type(returned_native) is not QualifiedSQLCipherConnection or (
            original.native is not returned_native
        ):
            if isinstance(returned_native, QualifiedSQLCipherConnection):
                original.retain_rejected(returned_native)
            raise RuntimeError("original_qualified_capture_required")
        yield connection
    except BaseException as error:
        if isinstance(error, SQLCipherCleanupError) and error.connection is not original.native:
            original._pending_initialization = error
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
            # Exact issued original and deny state precede validators/observers.
            # Registration before open already retains invocation and lease.
            if invocation is not None:
                invocation.pending = original
                invocation.lease.original = original
                invocation.lease.reconciliation.terminal_quarantined = True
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
        raise primary.with_traceback(primary.__traceback__)
```

Do not set native/thread from a rejected or prebind handle. The exact exception or
accepted rejected pair retains those resources; neither is outer native-close
authority. This short scope adds no alternative cleanup algorithm.

### 2C. Factory denial and admitted publisher execution

Apply appendix §1's complete `AsyncUnitOfWork.aclose` and its evidence field.
Add factory fields and imports `sys`, `Any`, `PublisherInvocation`:

```python
        self._terminal_quarantine_original: AsyncUnitOfWork | None = None
        self._active_publisher: PublisherInvocation | None = None
        self._publisher_quarantine: PublisherInvocation | None = None
```

Use appendix §1's exact public original-UoW quarantine validator unchanged. Add:

```python
    @property
    def terminal_cleanup_quarantined(self) -> bool:
        return (
            self._terminal_quarantine_original is not None
            or self._publisher_quarantine is not None
        )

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
            or original.complete
            or not original.failed
            or (original.native is None and original._rejected_native is None
                and original._pending_initialization is None)
            or not invocation.lease.retained
        ):
            raise RuntimeError("failed_issued_publisher_original_required")
        prior = self._publisher_quarantine
        if prior is not None and prior is not invocation:
            raise RuntimeError("failed_issued_publisher_original_required")
        self._publisher_quarantine = invocation
```

First in `_ensure_entry_allowed`, call publisher and original-UoW guards in that
order, before all existing checks. Immediately after `_require_loop()` in factory
`aclose`, call the same guards, before `_closed` and owner checks. Replace only
`run_exclusive_sync` with this complete body; its worker drain/result handling is
the existing algorithm, with no new task or cancellation timeout:

```python
    async def run_exclusive_sync(
        self, operation: Callable[[Engine], ResultT], *,
        _publisher_lease: Any | None = None,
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
        invocation: PublisherInvocation | None = None
        try:
            self._ensure_entry_allowed()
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
                    _record_cleanup_failure(cancellation, "exclusive worker operation", operation_error)
                    raise cancellation from None
                raise
            if cancellation is not None:
                raise cancellation
            return result
        finally:
            if invocation is not None and invocation.pending is not None:
                self._publisher_quarantine = invocation
                primary = sys.exception()
                try:
                    self.quarantine_original_publisher(invocation)
                except BaseException as error:
                    if primary is None:
                        raise
                    _record_cleanup_failure(primary, "publisher quarantine", error)
            else:
                self._active_publisher = None
                self._active_owner = None
                self._transaction_lock.release()
```

### 2D. Pre-registered holder and complete managed projection wrapper

Create `restore_ownership.py` using these imports, then the unchanged complete
appendix §2 bodies selected above and §4 legacy helper. These imports cover the
selected bodies; omit the superseded appendix marker globals/functions.

```python
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Any, TypeVar
from uuid import UUID

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.installation_ownership import _present, close_ownership_in_tx
from tuntun_core.adapters.sqlcipher.native_terminal import NativeTerminal, PublisherInvocation
from tuntun_core.deploy.ownership_store import LockedOwnershipStore, OwnershipStore
from tuntun_core.services.data_lifecycle.restore_reconciliation import (
    RestoreReconciliationState, mark_restore_failure, register_restore_state,
    restore_requires_reconciliation, retire_restore_state,
)
from tuntun_core.services.identity.installation_ownership import OwnershipFence

ResultT = TypeVar("ResultT")
_TERMINAL_CLOSE_ATTEMPTS = 3
```

Retain the predicate import as an explicit re-export for existing selected tests:
`restore_requires_reconciliation as restore_requires_reconciliation` if Ruff/mypy
require an explicit export. Define these complete new bodies:

```python
class PublicationCompletion:
    def __init__(self, reconciliation: RestoreReconciliationState) -> None:
        self._guard = Lock()
        self._state = reconciliation

    def mark_completed(self) -> None:
        with self._guard:
            self._state.publication_completed = True

    def completed(self) -> bool:
        with self._guard:
            return self._state.publication_completed


class PublisherLease:
    def __init__(
        self, context: AbstractContextManager[LockedOwnershipStore],
        ownership: LockedOwnershipStore, factory: AsyncUnitOfWorkFactory,
        caller: asyncio.Task[Any], reconciliation: RestoreReconciliationState,
    ) -> None:
        self.context = context
        self.ownership = ownership
        self.factory = factory
        self.caller = caller
        self.reconciliation = reconciliation
        self.invocation: PublisherInvocation | None = None
        self.original: NativeTerminal | None = None
        self.projection_original: AsyncUnitOfWork | None = None

    @property
    def retained(self) -> bool:
        return self.reconciliation.terminal_quarantined or (
            self.invocation is not None and self.invocation.pending is not None
        )

    def retain_unreleased(self, original: NativeTerminal) -> None:
        self.original = original


_PUBLISHER_LEASES: list[PublisherLease] = []


async def run_fenced_restore(
    *, database: Path, factory: AsyncUnitOfWorkFactory, operation_id: UUID,
    publish: Callable[[PublicationCompletion, PublisherLease], Awaitable[ResultT]],
) -> ResultT:
    if type(factory) is not AsyncUnitOfWorkFactory or type(operation_id) is not UUID:
        raise TypeError("exact restore factory and operation required")
    if not isinstance(database, Path) or not callable(publish):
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
                # Already registered exact holder owns original/factory/task/lease.
                # Sticky state and factory denial precede snapshots/validators.
                state.terminal_quarantined = True
                factory._terminal_quarantine_original = original
                if primary is None:
                    primary = RuntimeError("restore_terminal_cleanup_incomplete")
                state.error = primary
                assert holder is not None and ownership is not None and context is not None
                try:
                    retained = _QuarantinedProjection(
                        original, factory, caller, context, ownership, operation_id,
                    )
                    _QUARANTINED_PROJECTIONS.append(retained)
                    factory.quarantine_original_uow(original)
                except BaseException as error:
                    primary = _preserve(primary, error)
        if not state.terminal_quarantined:
            if primary is None:
                outcome = None if original is None else original.transaction_outcome
                if (
                    original is None or not original.terminal_release_complete
                    or outcome is None or outcome.state != "committed"
                    or outcome.exit_complete is not True
                ):
                    primary = RuntimeError("restore_projection_commit_not_acknowledged")
            if ownership is not None and context is not None:
                try:
                    context.__exit__(
                        None if primary is None else type(primary), primary,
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
            # Registered state already classifies the exact error; keep it.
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

The optional `_QuarantinedProjection` record is diagnostics/test observability,
not the owner. Failed construction/append/validator cannot drop the pre-registered
holder or reopen the factory. Failed `_ProjectionFailure` construction/attachment
cannot change the error or lose negative classification. Pending holders/states
remain for process lifetime; successful and successfully classified nonquarantined
operations retire both registrations. Fallback classification alone retains an
otherwise terminal failed operation until process exit. There is no reset API.

### 2E. Actual managed publisher, destructive guards and service gate

Add adapter imports `owned_connection, publisher_cleanup_pending` and
`PublicationCompletion, PublisherLease, run_fenced_restore`. Replace switcher
constructor/atomic method with these whole bodies:

```python
    def __init__(
        self, uow_factory: AsyncUnitOfWorkFactory, *, database_path: Path,
    ) -> None:
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("SQL backup restore switcher requires exact unit-of-work factory")
        if not isinstance(database_path, Path) or not database_path.is_absolute():
            raise TypeError("restore database path must be absolute")
        self._uow_factory = uow_factory
        self._engine: Engine = uow_factory._engine
        self._database_path = database_path

    async def atomic_restore(
        self, backup_id: UUID, verified: VerifiedBackup,
    ) -> BackupRestoreReceipt:
        if type(backup_id) is not UUID or type(verified) is not VerifiedBackup:
            raise TypeError("restore arguments must be exact")

        async def publish(
            completion: PublicationCompletion, publisher_lease: PublisherLease,
        ) -> BackupRestoreReceipt:
            def replace(engine: Engine) -> None:
                self._replace_database_sync(engine, verified)
                completion.mark_completed()

            await self._uow_factory.run_exclusive_sync(replace, _publisher_lease=publisher_lease)
            return BackupRestoreReceipt(
                backup_id=backup_id, manifest_sha256=verified.manifest.manifest_sha256,
                verified=verified, provider_credentials_restored=False,
                tls_credentials_restored=False,
            )

        return await run_fenced_restore(
            database=self._database_path, factory=self._uow_factory,
            operation_id=backup_id, publish=publish,
        )
```

In `_replace_database_sync`, replace only target selection with
`target = self._database_path`. Remove only this class's `_database_path_sync`;
keep `SqlDatabaseMaintenance._database_path_sync`. At the FIRST statement of the
inner `except BaseException as error`, before `staged.unlink_if_named`, insert:

```python
                if publisher_cleanup_pending():
                    cleanup_target_sidecars = False
                    discard_rollback_backup = False
                    raise
```

Preserve all remaining staging, target/rollback identity, digest, rename, checkpoint
busy, fsync, descriptor cleanup and ordinary rollback bodies. This guard prevents
staging unlink, target unlink/rollback replacement, sidecar unlink and rollback-copy
unlink when an original is pending; successful backup.unlink is unreachable then.
Preparation failure happens before staging and aborts before publication.

Replace `_checkpoint_sqlcipher_wal` with:

```python
def _checkpoint_sqlcipher_wal(engine: Engine) -> None:
    try:
        with owned_connection(engine) as connection:
            row = connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    except SqlAlchemyOperationalError as error:
        if publisher_cleanup_pending():
            raise
        raise PermissionError("restore_active_sqlcipher_connections") from error
    if row is not None and len(row) >= 1 and row[0] != 0:
        raise PermissionError("restore_active_sqlcipher_connections")
```

At `BackupService.restore`'s actual `except BaseException as error`, before the
existing `try: await self._catalog.mark_failed`, insert:

```python
            from tuntun_core.services.data_lifecycle.restore_reconciliation import (
                restore_requires_reconciliation,
            )
            if restore_requires_reconciliation(error):
                raise
```

This service imports no adapter (including local imports). Preserve the existing
ordinary failure handler and original exception. Do not waive the dependency test.

### 2F. Exact known-path composition

In `build_backup_external_action_provider`, add keyword
`database_path: Path | None = None` after `destination_root`. Replace its sole
default-switcher construction (inside `if backups is None`, `if switcher is None`):

```python
        if switcher is None:
            if not isinstance(database_path, Path) or not database_path.is_absolute():
                raise TypeError("backup restore database path must be absolute")
            switcher = SqlBackupRestoreSwitcher(async_uow_factory, database_path=database_path)
```

Injected `backups` or `switcher` still bypass that requirement. At the actual
`ProductionContainer.build` builder call add:

```python
                database_path=configured_state_root / _PRODUCTION_DATABASE_NAME,
```

In `test_production_container_build_registers_timer_provider_once_on_action_registry`,
beside existing assertions on `backup_provider._backups`, add:

```python
            assert backup_provider._backups._switcher._database_path == (
                application_paths.data / container_module._PRODUCTION_DATABASE_NAME
            )
```

`ProductionContainer.build` assigns `configured_state_root = application_paths.data`;
the fixture supplies that same `ApplicationPaths`. No post-admission path discovery.

## Task 3: Existing file-mechanics fixture compatibility

All ten real switcher constructions in `test_backup_restore.py` already supply
their explicit paths. Preserve them. These existing tests intentionally use
`restore_probe`-only snapshots, not historical/current Alembic schemas. Add this
module-local autouse fixture to that existing test module (not the new acceptance
suite), so they continue testing identity/rollback/file mechanics:

```python
@pytest.fixture(autouse=True)
def _file_mechanics_restore_projection(monkeypatch):
    from tuntun_core.adapters.sqlcipher import restore_ownership
    monkeypatch.setattr(restore_ownership, "project_restore_closure_in_tx", lambda tx, **kw: False)
```

Do not stub the new suite's projection or ownership store. The new suite imports
fixture helpers from `test_backup_restore`, not its pytest fixture definitions, so
the autouse fixture remains scoped to its originating test module. Confirm this
property in the acceptance test by reading actual `closed_restore` SQL.

## Task 4: Complete selected tests and new failure regressions

Construct the new test file from appendix §5 imports and exact complete bodies:
`_migrate`, `_Catalog`, `_managed_pipeline`, `_assert_fenced` (645–703);
`test_managed_projection_failure_preserves_completed_restore_and_original_error`
(706–729); `test_managed_repeated_cancellation_keeps_flock_until_real_projection_terminal`
(732–774); `test_persistent_close_quarantines_exact_original_and_prevents_catalog_deadlock`
(777–853); managed success (972–988); all known/malformed legacy tests (992–1118);
public UoW rejection (1121–1139); transient close (1142–1182); terminal-noncommitted
test (1309–1330). Exclude every fresh-Mac test/helper/import and its cleanup code.
In the two `already_published` test callbacks use the exact signature
`async def already_published(completion, publisher_lease):`; no arity fallback.
Keep their bodies unchanged. `PublicationCompletion` is constructed only by the
wrapper, so the selected tests need no constructor changes.

Additional imports for all following complete test bodies:

```python
from threading import get_ident
from tuntun_core.adapters.sqlcipher import connection as connection_module
from tuntun_core.adapters.sqlcipher.connection import QualifiedSQLCipherConnection, SQLCipherCleanupError
from tuntun_core.adapters.sqlcipher.native_terminal import NativeTerminal, PublisherInvocation, owned_connection
from tuntun_core.adapters.sqlcipher.restore_ownership import PublisherLease
from tuntun_core.services.data_lifecycle import restore_reconciliation as reconciliation
```

Append these complete supplemental test bodies. `WAIT_SECONDS` limits only test
coordination, never production native cleanup. No timeout cancels an undrained
worker or releases production admission.

```python
WAIT_SECONDS = 10


def _holder_for(factory):
    return next((item for item in projection._PUBLISHER_LEASES
                 if item.factory is factory), None)


def _snapshot_restore_paths(target):
    paths = [target, *target.parent.glob(f".{target.name}.*.rollback")]
    paths += [Path(str(target) + suffix) for suffix in ("-wal", "-shm")]
    return {path: (path.stat().st_ino, path.read_bytes())
            for path in paths if path.exists()}


def _assert_snapshot_unchanged(snapshot):
    assert snapshot
    for path, (inode, content) in snapshot.items():
        assert path.stat().st_ino == inode
        assert path.read_bytes() == content


async def _assert_factory_denied(factory):
    with pytest.raises(RuntimeError, match="quarantined"):
        factory()
    with pytest.raises(RuntimeError, match="quarantined"):
        await factory.run_exclusive_sync(lambda ignored: None)
    with pytest.raises(RuntimeError, match="quarantined"):
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("observer_raises", [False, True])
async def test_managed_native_close_pending_preserves_published_files(
    tmp_path, monkeypatch, observer_raises,
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    real_verify = SqlBackupRestoreSwitcher._verify_restored_target
    state = {"post": False, "native": None, "snapshot": None}
    failure = RuntimeError("synthetic post-publication native close failure")

    def verify(switcher, current_engine, current_target):
        state["post"] = True
        return real_verify(switcher, current_engine, current_target)

    def fail_original(native):
        guard = native._path_guard
        if state["post"] and guard is not None and guard.path == target:
            if state["native"] is None:
                state["native"] = native
                state["snapshot"] = _snapshot_restore_paths(target)
            if native is state["native"]:
                raise failure
        return real_close(native)

    def failed_observer(lease, original):
        assert lease.original is original
        assert lease.invocation.pending is original
        assert lease.reconciliation.terminal_quarantined
        raise MemoryError("private synthetic retention observer failure")

    monkeypatch.setattr(SqlBackupRestoreSwitcher, "_verify_restored_target", verify)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_original)
    if observer_raises:
        monkeypatch.setattr(PublisherLease, "retain_unreleased", failed_observer)
    try:
        with pytest.raises(RuntimeError) as caught:
            await service.restore(restore, managed._auth(restore.binding))
        assert caught.value is failure
        assert projection.restore_requires_reconciliation(failure)
        invocation = factory._publisher_quarantine
        assert type(invocation) is PublisherInvocation and invocation.finished
        assert invocation.owner is asyncio.current_task()
        assert invocation.pending.native is state["native"]
        assert invocation.lease.original is invocation.pending
        assert invocation.lease.retained and factory._transaction_lock.locked()
        assert catalog.failed_writes == 0
        assert any(path.name.endswith(".rollback") for path in state["snapshot"])
        _assert_snapshot_unchanged(state["snapshot"])
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(target).locked():
                raise AssertionError("pending publisher released installation admission")
        await _assert_factory_denied(factory)

        async def wrong_task():
            with pytest.raises(RuntimeError, match="failed_issued_publisher_original_required"):
                factory.quarantine_original_publisher(invocation)

        await asyncio.create_task(wrong_task())
        other = AsyncUnitOfWorkFactory(engine)
        try:
            with pytest.raises(RuntimeError, match="failed_issued_publisher_original_required"):
                other.quarantine_original_publisher(invocation)
        finally:
            await other.aclose()
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        # Recover actual issued state even if an assertion failed before assignment.
        invocation = factory.__dict__.get("_publisher_quarantine")
        loop = asyncio.get_running_loop()
        if invocation is not None:
            original = invocation.pending
            assert original is not None
            await loop.run_in_executor(factory._executor, original.close_once)
            assert original.complete
            await loop.run_in_executor(factory._executor, engine.dispose)
            factory._executor.shutdown(wait=True, cancel_futures=False)
            invocation.lease.context.__exit__(None, None, None)
            assert factory._publisher_quarantine is invocation
        else:
            # Baseline RED only: this seam fails DBAPI close after wrapper release.
            native = state["native"]
            if native is not None:
                await loop.run_in_executor(factory._executor, native.close)
                assert native._path_guard is None
            await loop.run_in_executor(factory._executor, engine.dispose)
            await factory.aclose()


class _OpeningFault:
    def __init__(self, monkeypatch, target, mode):
        self.monkeypatch = monkeypatch
        self.target = target
        self.mode = mode
        self.enabled = False
        self.items = []
        self.close_attempts = []
        self.initialization = RuntimeError("private synthetic prebind failure")
        self.cleanup = RuntimeError("private synthetic prebind close failure")
        self.real_bind = QualifiedSQLCipherConnection._bind_path_guard
        self.real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
        self.real_attach = NativeTerminal.attach

        def bind(native, guard):
            if not self.enabled or guard.path != target:
                return self.real_bind(native, guard)
            item = {"native": native, "guard": guard, "worker": get_ident(), "wrapper": None}
            self.items.append(item)
            if mode == "prebind":
                raise self.initialization
            token = connection_module._native_capture.set(None)
            try:
                self.real_bind(native, guard)
            finally:
                connection_module._native_capture.reset(token)

        def close(native):
            if any(item["native"] is native for item in self.items):
                self.close_attempts.append(native)
                if mode == "prebind":
                    raise self.cleanup
            return self.real_close(native)

        def attach(terminal, wrapper):
            self.real_attach(terminal, wrapper)
            native = wrapper.connection.driver_connection
            for item in self.items:
                if item["native"] is native:
                    item["wrapper"] = wrapper

        monkeypatch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", bind)
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", close)
        monkeypatch.setattr(NativeTerminal, "attach", attach)

    def restore_methods(self):
        self.monkeypatch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", self.real_bind)
        self.monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", self.real_close)
        self.monkeypatch.setattr(NativeTerminal, "attach", self.real_attach)

    def cleanup_on_creator(self):
        for item in self.items:
            assert get_ident() == item["worker"]
            if item["wrapper"] is not None:
                item["wrapper"].close()
            native, guard = item["native"], item["guard"]
            if self.mode == "prebind":
                native.close()
                with connection_module._hold_open_lock():
                    guard.rollback_connect_failure_locked()
            elif native._path_guard is not None:
                native.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["publisher", "projection"])
@pytest.mark.parametrize("mode", ["rejected", "prebind"])
@pytest.mark.parametrize("registration_fails", [False, True])
async def test_actual_restore_retains_uncaptured_originals_through_registration_failure(
    tmp_path, monkeypatch, phase, mode, registration_fails,
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    fault = _OpeningFault(monkeypatch, target, mode)
    real_verify = SqlBackupRestoreSwitcher._verify_restored_target
    real_enter = AsyncUnitOfWork.__aenter__
    snapshot = {}

    def verify(switcher, current_engine, current_target):
        if phase == "publisher":
            fault.enabled = True
        return real_verify(switcher, current_engine, current_target)

    async def enter(original):
        if phase == "projection" and original._engine is engine:
            fault.enabled = True
        return await real_enter(original)

    def observer(lease, original):
        snapshot.update(_snapshot_restore_paths(target))
        assert lease.original is original and lease.retained

    def fail_registration(*args):
        holder = _holder_for(factory)
        assert holder is not None and holder.retained
        assert factory.terminal_cleanup_quarantined
        raise MemoryError("private synthetic quarantine registration failure")

    def fail_marker(*args):
        raise MemoryError("private synthetic classification allocation failure")

    monkeypatch.setattr(SqlBackupRestoreSwitcher, "_verify_restored_target", verify)
    monkeypatch.setattr(AsyncUnitOfWork, "__aenter__", enter)
    monkeypatch.setattr(PublisherLease, "retain_unreleased", observer)
    if registration_fails:
        if phase == "publisher":
            monkeypatch.setattr(factory, "quarantine_original_publisher", fail_registration)
        else:
            monkeypatch.setattr(factory, "quarantine_original_uow", fail_registration)
        monkeypatch.setattr(reconciliation, "_ProjectionFailure", fail_marker)
    try:
        with pytest.raises(RuntimeError) as caught:
            await service.restore(restore, managed._auth(restore.binding))
        error = caught.value
        assert len(fault.items) == 1
        native, guard = fault.items[0]["native"], fault.items[0]["guard"]
        holder = _holder_for(factory)
        assert holder is not None and holder.retained
        assert holder.factory is factory and holder.caller is asyncio.current_task()
        assert holder.reconciliation.error is error
        if phase == "publisher":
            terminal = holder.invocation.pending
            assert holder.projection_original is None
            assert holder.invocation.worker == fault.items[0]["worker"]
            assert any(path.name.endswith(".rollback") for path in snapshot)
            _assert_snapshot_unchanged(snapshot)
        else:
            assert holder.projection_original._task_owner is asyncio.current_task()
            terminal = holder.projection_original._sync._native_terminal
        assert terminal.native is None and terminal.thread is None
        assert not terminal.complete
        if mode == "prebind":
            assert type(error) is SQLCipherCleanupError
            assert terminal._pending_initialization is error
            assert error.connection is native and error.guard is guard
            assert error.initialization_error is fault.initialization
            assert error.close_error is fault.cleanup and error.__cause__ is fault.cleanup
            assert fault.close_attempts == [native]
        else:
            assert str(error) == "original_qualified_capture_required"
            assert terminal._rejected_native is native and terminal._rejected_guard is guard
            assert terminal._pending_initialization is None
            assert fault.close_attempts == []
        assert not guard.reservation.released and not guard._closed
        assert reconciliation.restore_requires_reconciliation(error)
        assert catalog.failed_writes == 0
        await _assert_factory_denied(factory)
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(target).locked():
                raise AssertionError("unresolved original released installation admission")
    finally:
        fault.restore_methods()
        loop = asyncio.get_running_loop()
        # Exact creation-seam resources survive even a failed early assertion.
        await loop.run_in_executor(factory._executor, fault.cleanup_on_creator)
        holder = _holder_for(factory)
        if fault.items:
            if (phase == "projection" and mode == "rejected" and holder is not None
                    and holder.projection_original is not None):
                await holder.projection_original.aclose()
                assert holder.projection_original.terminal_release_complete
            elif (phase == "publisher" and mode == "rejected" and holder is not None
                    and holder.invocation is not None and holder.invocation.pending is not None):
                await loop.run_in_executor(factory._executor, holder.invocation.pending.close_once)
                assert holder.invocation.pending.complete
            # Prebind terminal deliberately remains incomplete after physical cleanup.
            # Even RED/early assertion failure must not await factory shutdown
            # behind its shared-prerequisite sticky admission lock.
            await loop.run_in_executor(factory._executor, engine.dispose)
            factory._executor.shutdown(wait=True, cancel_futures=False)
            if holder is not None:
                holder.context.__exit__(None, None, None)
                if factory.terminal_cleanup_quarantined:
                    assert holder.retained
        else:
            await factory.aclose()
            engine.dispose()
    assert connection_module._registry_snapshot(target) is None


@pytest.mark.asyncio
async def test_projection_snapshot_failure_retains_original_before_allocation(tmp_path, monkeypatch):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    real_close = Connection.close
    real_project = projection.project_restore_closure_in_tx
    captured = {}
    primary = RuntimeError("synthetic persistent original wrapper close failure")

    def project(tx, **kwargs):
        captured["wrapper"] = tx.connection
        return real_project(tx, **kwargs)

    def close(wrapper):
        if wrapper is captured.get("wrapper"):
            raise primary
        return real_close(wrapper)

    def fail_snapshot(*args):
        holder = _holder_for(factory)
        assert holder.retained and holder.projection_original is args[0]
        assert factory._terminal_quarantine_original is args[0]
        assert holder.reconciliation.error is primary
        raise MemoryError("private synthetic projection snapshot allocation")

    def fail_marker(*args):
        raise MemoryError("private synthetic diagnostic marker allocation")

    monkeypatch.setattr(projection, "project_restore_closure_in_tx", project)
    monkeypatch.setattr(Connection, "close", close)
    monkeypatch.setattr(projection, "_QuarantinedProjection", fail_snapshot)
    monkeypatch.setattr(reconciliation, "_ProjectionFailure", fail_marker)
    try:
        with pytest.raises(RuntimeError) as caught:
            await service.restore(restore, managed._auth(restore.binding))
        assert caught.value is primary
        assert reconciliation.restore_requires_reconciliation(primary)
        assert catalog.failed_writes == 0
        await _assert_factory_denied(factory)
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(target).locked():
                raise AssertionError("snapshot failure dropped live lease")
    finally:
        monkeypatch.setattr(Connection, "close", real_close)
        holder = _holder_for(factory)
        if holder is not None and holder.retained:
            await holder.projection_original.aclose()
            assert holder.projection_original.terminal_release_complete
            await asyncio.get_running_loop().run_in_executor(factory._executor, engine.dispose)
            factory._executor.shutdown(wait=True, cancel_futures=False)
            holder.context.__exit__(None, None, None)
            assert holder.retained and factory.terminal_cleanup_quarantined
        else:
            await factory.aclose()
            engine.dispose()


@pytest.mark.asyncio
async def test_publisher_cancellation_drains_actual_worker_and_keeps_first_cancellation(
    tmp_path, monkeypatch,
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    loop = asyncio.get_running_loop()
    entered = asyncio.Event()
    release = Event()
    real_verify = SqlBackupRestoreSwitcher._verify_restored_target
    real_execute = Connection.exec_driver_sql
    post = False
    observed = {}

    def verify(switcher, current_engine, current_target):
        nonlocal post
        post = True
        return real_verify(switcher, current_engine, current_target)

    def execute(wrapper, statement, *args, **kwargs):
        value = real_execute(wrapper, statement, *args, **kwargs)
        if post and statement == "PRAGMA wal_checkpoint(TRUNCATE)":
            observed["invocation"] = factory._active_publisher
            observed["native"] = wrapper.connection.driver_connection
            observed["worker"] = get_ident()
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(WAIT_SECONDS)
        return value

    monkeypatch.setattr(SqlBackupRestoreSwitcher, "_verify_restored_target", verify)
    monkeypatch.setattr(Connection, "exec_driver_sql", execute)
    task = asyncio.create_task(service.restore(restore, managed._auth(restore.binding)))
    try:
        await asyncio.wait_for(entered.wait(), WAIT_SECONDS)
        task.cancel("first publisher cancellation")
        await asyncio.sleep(0)
        task.cancel("later publisher cancellation")
        invocation = observed["invocation"]
        assert invocation.owner is task and invocation.worker == observed["worker"]
        assert invocation.original.native is observed["native"]
        assert not invocation.finished and not task.done()
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(target).locked():
                raise AssertionError("cancellation released live worker lease")
        release.set()
        with pytest.raises(asyncio.CancelledError) as caught:
            await task
        assert caught.value.args == ("first publisher cancellation",)
        assert invocation.lease.reconciliation.error is caught.value
        assert reconciliation.restore_requires_reconciliation(caught.value)
        assert invocation.finished and invocation.original.complete
        assert not factory.terminal_cleanup_quarantined and catalog.failed_writes == 0
        _assert_fenced(target)
    finally:
        release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_publisher_rejects_fabricated_active_unfailed_and_completed_originals(tmp_path):
    target = tmp_path.resolve() / "publisher-validation.db"
    _migrate(target, managed.SQLCIPHER_DB_KEY)
    engine = create_sqlcipher_engine(target, managed.SQLCIPHER_DB_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    seen = {}

    async def publish(completion, lease):
        def worker(current_engine):
            invocation = lease.invocation
            seen["invocation"] = invocation
            fabricated = NativeTerminal()
            with pytest.raises(RuntimeError, match="failed_original_publisher_required"):
                invocation.retain_unreleased(fabricated)
            unfailed = invocation.issue()
            assert not unfailed.failed
            with pytest.raises(RuntimeError, match="failed_original_publisher_required"):
                invocation.retain_unreleased(unfailed)
            with owned_connection(current_engine) as connection:
                assert connection.exec_driver_sql("SELECT 1").scalar_one() == 1
                with pytest.raises(RuntimeError, match="failed_original_publisher_required"):
                    invocation.retain_unreleased(invocation.original)
            assert invocation.original.complete
            with pytest.raises(RuntimeError, match="failed_original_publisher_required"):
                invocation.retain_unreleased(invocation.original)
            completion.mark_completed()

        await factory.run_exclusive_sync(worker, _publisher_lease=lease)
        with pytest.raises(RuntimeError, match="failed_issued_publisher_original_required"):
            factory.quarantine_original_publisher(lease.invocation)
        with pytest.raises(RuntimeError, match="failed_issued_publisher_original_required"):
            factory.quarantine_original_publisher(object())
        return "published"

    try:
        assert await projection.run_fenced_restore(
            database=target, factory=factory, operation_id=uuid4(), publish=publish,
        ) == "published"
        assert seen["invocation"].pending is None
        assert not factory.terminal_cleanup_quarantined
        assert _holder_for(factory) is None
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_kind", ["registration", "marker"])
async def test_negative_classification_registration_and_snapshot_fail_safely(
    tmp_path, monkeypatch, failure_kind,
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    failure = RuntimeError("synthetic original projection failure")
    allocation = MemoryError("private synthetic classification failure")
    calls = []

    def fail(*args, **kwargs):
        raise allocation

    def project(tx, **kwargs):
        calls.append(tx)
        raise failure

    if failure_kind == "registration":
        monkeypatch.setattr(projection, "register_restore_state", fail)

        async def forbidden_publish(completion, lease):
            raise AssertionError("registration failure allowed publication")

        try:
            with pytest.raises(MemoryError) as caught:
                await projection.run_fenced_restore(
                    database=target, factory=factory, operation_id=uuid4(),
                    publish=forbidden_publish,
                )
            assert caught.value is allocation
            assert not factory.terminal_cleanup_quarantined
            with OwnershipStore(target).locked():
                pass
            assert _holder_for(factory) is None
        finally:
            await factory.aclose()
            engine.dispose()
        return
    monkeypatch.setattr(projection, "project_restore_closure_in_tx", project)
    monkeypatch.setattr(reconciliation, "_ProjectionFailure", fail)
    try:
        with pytest.raises(RuntimeError) as caught:
            await service.restore(restore, managed._auth(restore.binding))
        assert caught.value is failure
        assert calls and catalog.failed_writes == 0
        assert reconciliation.restore_requires_reconciliation(failure)
        assert not factory.terminal_cleanup_quarantined
        holder = _holder_for(factory)
        assert holder is not None and holder.reconciliation.error is failure
        assert not holder.retained
        _assert_fenced(target)
    finally:
        await factory.aclose()
        engine.dispose()
```

The final test intentionally retains a terminal holder only because marker
allocation failed and the exact error still needs fallback classification. Normal
success and ordinary nonquarantined failure use the attached marker and retire their
registered state/holder. Add these two assertions to the incorporated managed-success
and ordinary-projection-failure tests respectively, before their `finally` blocks:

```python
        assert _holder_for(factory) is None
        assert not any(state.keepalive is not None and state.keepalive.factory is factory
                       for state in reconciliation._RESTORE_STATES)
```

## Task 5: Finite runtime gates, statics and source audit

All commands are proposed execution instructions, not commands run by this author.
Read `.superpowers/sdd/managed-restore-runtime-source-audit.md` before execution:
ROOT has audited the selected archive fixture and the exact container node through
its final cleanup, including temporary ApplicationPaths, both dictionary Keychain
substitutions, fixed receipts/FakeClock, and rejection before console observation.
ROOT audits the final supplemental test source and transfers ALL runtime before execution.
Do not run tests concurrently with another worker's native tests.

- [ ] Run the baseline node from Task 1 RED before adding imports of new modules.
- [ ] After adding the full tests, record supplementary missing-interface RED if
  applicable. Implement the connected production bodies; no partially enabled
  publisher may ship without its destructive guards and BackupService gate.
- [ ] Run the complete new suite GREEN. If finite cleanup fails, repair the exact
  fixture before widening the gate; do not unlink live files, clear registries,
  reset terminal flags, release factory ownership or call cross-task `aclose`.

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_restore_ownership_projection.py --tb=short
```

- [ ] Run this bounded compatibility gate once changes/fixtures are stable:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -q -p no:cacheprovider tests/integration/data_lifecycle/test_restore_ownership_projection.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/storage/test_prebind_native_terminal.py tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/identity/test_production_container_wiring.py::test_production_container_build_registers_timer_provider_once_on_action_registry tests/contract/test_dependency_direction.py --tb=short
```

Expected: all selected tests pass, including real managed SQL `closed_restore`,
all frozen legacy heads and malformed namespace cases, publisher/projection native
denial, cancellation identity/drain, allocation failure and dependency direction.
Report inherited LangChain deprecation separately; do not edit unrelated policy.

- [ ] Run existing Ruff check/format-check (with `--no-cache`) on exactly the eight
  production paths and three owned test paths. If needed, format only those paths.

```text
env TMPDIR=/private/tmp .venv/bin/python -m ruff check --no-cache apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/services/data_lifecycle/restore_reconciliation.py apps/core/src/tuntun_core/services/data_lifecycle/backup.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py tests/integration/data_lifecycle/test_restore_ownership_projection.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/identity/test_production_container_wiring.py

env TMPDIR=/private/tmp .venv/bin/python -m ruff format --check --no-cache apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/services/data_lifecycle/restore_reconciliation.py apps/core/src/tuntun_core/services/data_lifecycle/backup.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py tests/integration/data_lifecycle/test_restore_ownership_projection.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/identity/test_production_container_wiring.py
```

Run strict mypy on exactly these eight source paths:

```text
env TMPDIR=/private/tmp MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py apps/core/src/tuntun_core/adapters/sqlcipher/restore_ownership.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/services/data_lifecycle/restore_reconciliation.py apps/core/src/tuntun_core/services/data_lifecycle/backup.py apps/core/src/tuntun_core/bootstrap/action_memory.py apps/core/src/tuntun_core/bootstrap/container.py
```

The fixture uses temporary resolved paths, the existing fixed synthetic SQLCipher
key, existing archive/authorization/local-presence doubles and in-memory catalog.
Real engine/opener/native guard, UoW/factory, lease, publisher filesystem and SQL
projection remain exercised. `_OpeningFault` bypasses only capture during actual
bind or fails before bind, records the true creator, and cleans exact resources on
that worker. It never promotes a rejected/prebind handle into production capture.
The native-close test's older-source cleanup fallback is valid only for its swallowed
DBAPI-close seam; it is not used for pre-release wrapper failure. Projection wrapper
failure cleanup uses the original task's `aclose`. Tests retain denial after physical
cleanup and terminate the now-idle executor directly, avoiding a quarantined-factory
shutdown wait. All event gates release in `finally`; every spawned task is drained.

## Self-review and final handoff

- [ ] Verify the source implements every acquisition and cleanup guard described
  above, including `_replace_database_sync` exception and destructive finally.
- [ ] Verify every introduced `publish` callback accepts both completion and holder.
- [ ] Verify factory public rejection remains strict; internal preassignment is
  negative retention only and cannot authorize close/SQL/receipt.
- [ ] Verify optional snapshots/classification cannot replace primary or lose
  no-catalog-write denial; success/ordinary terminal failure retires registrations.
- [ ] Verify exact exception/cancellation, caller task, worker and native identities;
  no foreign close, captured promotion, reset, unquarantine or source-state rewrite.
- [ ] Verify real default composition passes `application_paths.data / "tuntun.db"`
  through the existing `_PRODUCTION_DATABASE_NAME` constant, and injected builders
  retain compatibility. Never substitute a discovered path after SQL admission.
- [ ] Report exact RED/GREEN/statics, final hashes and any live handles. Hand runtime
  back only when every command is terminal and fixture resources are accounted for.
- [ ] ROOT performs independent spec/quality review and a fresh proportional gate.
  Acceptance is managed restore only; keep CLI/fresh-Mac/startup/old-release and
  full owner/Phase-1 qualification explicitly unfinished.
