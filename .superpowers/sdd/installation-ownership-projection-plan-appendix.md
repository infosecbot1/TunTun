# Owned post-finalization restore projection appendix

Execution status: projection-only proposal; **Task 3 is not execution-ready** until
the exact publisher-native terminal prerequisite in section 6 has complete reviewed
code. That observed preexisting close-failure path cannot be covered by pretending
an exclusive worker's return proves native release. Task 1's strict SQL contract is
independent and must not gain a missing-table fallback from this appendix.

Source-only complete-code proposal, 2026-09-23. ROOT must review before implementation.
No production/test file was edited and no application, test, formatter, native, network
or Git command was executed while writing this appendix. This supersedes only the
projection/lifetime portions of Tasks 3 and 5 in the installation-continuity plan.
It does not authorize an installed owner listener or any additional recovery authority.

## Selected boundary

Persist the permanent external fence first. Finish the existing restore publication,
snapshot checks, rollback-copy cleanup, and fresh-Mac recovery-journal deletion without
changing those bodies. Then project SQL closure in a separately owned AsyncUnitOfWork,
under the same installation lease, before returning the public receipt. An error after
publication is a reconciliation condition; it never re-enters file/import rollback.

The exclusive restore callback and the SQL projection are separate factory admissions.
The installation lease spans both. `run_exclusive_sync` already waits for its worker
through cancellation; the projection uses the stronger original AsyncUnitOfWork terminal
acknowledgement. Exactly three `aclose()` attempts are permitted. Persistent terminal
failure retains the exact original UoW, factory, task and installation lease for the
process lifetime and rejects subsequent factory admission immediately. There is no
reset, unquarantine, cross-task close or manufactured terminal acknowledgement.

This deliberately retains resources on an unrecoverable cleanup failure. It neither
busy-spins nor parks an immortal async task. Normal process shutdown is not a claim of
transaction rollback; restart must reconcile the permanent fence before setup admission.
Quarantine objects are private process state, never DTOs, JSON or public diagnostics.

## 1. Strict factory terminal quarantine

Modify `adapters/sqlcipher/async_unit_of_work.py` in these exact places. Add
`self._terminal_cleanup_failed = False` in `AsyncUnitOfWork.__init__`. In `aclose`,
replace the complete `aclose` method with the following. The `sync is None` case is
included: result-source release itself can fail after native close and writer unlock.

```python
    async def aclose(self) -> None:
        self._require_loop()
        if self._task_owner is not None:
            self._require_task_owner()
        sync = self._sync
        primary: BaseException | None = None
        if sync is not None:
            try:
                await self._terminal_call(sync.close)
            except BaseException as close_error:
                primary = close_error
        try:
            self._release_terminal_ownership()
        except BaseException as release_error:
            if primary is None:
                primary = release_error
            else:
                _record_cleanup_failure(primary, "ownership release", release_error)
        if primary is not None:
            self._terminal_cleanup_failed = not self._terminal_release_complete
            raise primary
        self._terminal_cleanup_failed = False
```

This is failure evidence created by the original terminal method, not a caller flag.
Do not change `_terminal_call`, `_release_terminal_ownership`, task checks, commit
outcomes, or repository-facade validation. Add this field to the factory constructor:

```python
        self._terminal_quarantine_original: AsyncUnitOfWork | None = None
```

Add these complete methods to `AsyncUnitOfWorkFactory`:

```python
    @property
    def terminal_cleanup_quarantined(self) -> bool:
        return self._terminal_quarantine_original is not None

    def _require_no_terminal_quarantine(self) -> None:
        if self._terminal_quarantine_original is not None:
            raise RuntimeError("sqlcipher_terminal_cleanup_quarantined")

    def quarantine_original_uow(self, original: AsyncUnitOfWork) -> None:
        self._require_loop()
        caller = asyncio.current_task()
        if (
            type(original) is not AsyncUnitOfWork
            or caller is None
            or original._task_owner is not caller
            or original._engine is not self._engine
            or original._executor is not self._executor
            or original._transaction_lock is not self._transaction_lock
            or original.terminal_release_complete
            or original._terminal_cleanup_failed is not True
        ):
            raise RuntimeError("original_terminal_quarantine_required")
        prior = self._terminal_quarantine_original
        if prior is not None and prior is not original:
            raise RuntimeError("original_terminal_quarantine_conflict")
        self._terminal_quarantine_original = original
```

Call `self._require_no_terminal_quarantine()` as the first statement in
`_ensure_entry_allowed`, and immediately after `_require_loop()` in factory `aclose`.
The latter matters: otherwise a caller can deadlock while trying to close a factory
whose admission lock belongs to its quarantined original. Existing `__call__` and
`run_exclusive_sync` already use `_ensure_entry_allowed`, including rechecking after
admission. Do not add an unquarantine method. A later successful direct close of the
original UoW does not reopen the factory.

## 2. Complete projection-lifetime module

Create `adapters/sqlcipher/restore_ownership.py` with the following entire body.
The callback and publication witness are internal composition only. The witness
classifies an error; it cannot authorize a restore, SQL write, setup or authentication.
The wrapper creates the witness and the actual restore implementation marks it only
after its original finalization succeeds. It is not accepted from an API or CLI input.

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

from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.installation_ownership import _present, close_ownership_in_tx
from tuntun_core.deploy.ownership_store import LockedOwnershipStore, OwnershipStore
from tuntun_core.services.identity.installation_ownership import OwnershipFence

ResultT = TypeVar("ResultT")
_FAILURE_SEAL = object()
_FAILURE_ATTRIBUTE = "_tuntun_restore_projection_failure"
_TERMINAL_CLOSE_ATTEMPTS = 3


def project_restore_closure_in_tx(tx: Any, *, fence: OwnershipFence) -> bool:
    if type(fence) is not OwnershipFence:
        raise TypeError("exact ownership fence required")
    if not _present(tx):
        require_known_legacy_negative_in_tx(tx)
        return False
    return close_ownership_in_tx(
        tx, state="closed_restore", closure_id=fence.first_operation_id
    )


class PublicationCompletion:
    """Process-local observation of the existing publisher's successful return."""

    def __init__(self) -> None:
        self._guard = Lock()
        self._completed = False

    def mark_completed(self) -> None:
        with self._guard:
            self._completed = True

    def completed(self) -> bool:
        with self._guard:
            return self._completed


@dataclass(frozen=True, slots=True)
class _ProjectionFailure:
    seal: object
    operation_id: UUID
    publication_completed: bool
    terminal_quarantined: bool


def _mark_failure(
    error: BaseException,
    *,
    operation_id: UUID,
    publication_completed: bool,
    terminal_quarantined: bool,
) -> None:
    # Preserve the exact original exception, including CancelledError identity.
    BaseException.__setattr__(
        error,
        _FAILURE_ATTRIBUTE,
        _ProjectionFailure(
            _FAILURE_SEAL, operation_id, publication_completed, terminal_quarantined
        ),
    )


def restore_requires_reconciliation(error: BaseException) -> bool:
    try:
        marker = BaseException.__getattribute__(error, _FAILURE_ATTRIBUTE)
    except AttributeError:
        return False
    return (
        type(marker) is _ProjectionFailure
        and marker.seal is _FAILURE_SEAL
        and (marker.publication_completed or marker.terminal_quarantined)
    )


def _preserve(primary: BaseException | None, secondary: BaseException) -> BaseException:
    if primary is None:
        return secondary
    if primary is not secondary:
        BaseException.add_note(primary, "additional restore terminal cleanup failure")
    return primary


@dataclass(frozen=True, slots=True)
class _QuarantinedProjection:
    original: AsyncUnitOfWork
    factory: AsyncUnitOfWorkFactory
    caller: asyncio.Task[Any]
    ownership_context: AbstractContextManager[LockedOwnershipStore]
    ownership: LockedOwnershipStore
    operation_id: UUID


# Strong references intentionally last until process exit. Do not expose these
# objects in status output or clear them from normal recovery/startup code.
_QUARANTINED_PROJECTIONS: list[_QuarantinedProjection] = []


async def _close_original(
    original: AsyncUnitOfWork, primary: BaseException | None
) -> BaseException | None:
    for _ in range(_TERMINAL_CLOSE_ATTEMPTS):
        if original.terminal_release_complete:
            break
        try:
            await original.aclose()
        except BaseException as error:
            primary = _preserve(primary, error)
    return primary


async def run_fenced_restore(
    *,
    database: Path,
    factory: AsyncUnitOfWorkFactory,
    operation_id: UUID,
    publish: Callable[[PublicationCompletion], Awaitable[ResultT]],
    finish_scope: Callable[[], Awaitable[None]] | None = None,
) -> ResultT:
    if type(factory) is not AsyncUnitOfWorkFactory or type(operation_id) is not UUID:
        raise TypeError("exact restore factory and operation required")
    if not isinstance(database, Path) or not callable(publish):
        raise TypeError("restore database and publisher required")
    if factory.terminal_cleanup_quarantined:
        raise RuntimeError("sqlcipher_terminal_cleanup_quarantined")
    ownership_context: AbstractContextManager[LockedOwnershipStore] | None = None
    ownership: LockedOwnershipStore | None = None
    original: AsyncUnitOfWork | None = None
    primary: BaseException | None = None
    completion = PublicationCompletion()
    quarantined = False
    result: ResultT
    try:
        ownership_context = OwnershipStore(database).locked()
        ownership = ownership_context.__enter__()
        fence = ownership.fence("restore", operation_id)
        if type(fence) is not OwnershipFence:
            raise TypeError("exact ownership fence required")
        result = await publish(completion)
        if not completion.completed():
            raise RuntimeError("restore_publication_completion_required")
        ownership.require_fenced()
        original = factory()
        await original.__aenter__()
        await original.run_sync(lambda tx: project_restore_closure_in_tx(tx, fence=fence))
        await original.commit()
    except BaseException as error:
        primary = error
    finally:
        if original is not None:
            primary = await _close_original(original, primary)
            if not original.terminal_release_complete:
                if primary is None:
                    primary = RuntimeError("restore_terminal_cleanup_incomplete")
                caller = asyncio.current_task()
                if caller is None:
                    raise AssertionError("restore caller task missing")
                if ownership is None or ownership_context is None:
                    raise AssertionError("restore ownership lease missing")
                retained = _QuarantinedProjection(
                    original, factory, caller, ownership_context, ownership, operation_id
                )
                # Retain the lease before installing the fail-fast admission guard.
                # Even an invariant error here must not destroy a live SQL lease.
                _QUARANTINED_PROJECTIONS.append(retained)
                quarantined = True
                try:
                    factory.quarantine_original_uow(original)
                except BaseException as error:
                    primary = _preserve(primary, error)
        if not quarantined:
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
            # Only the helper's exact retained-original decision controls this.
            # A failed factory-guard registration cannot lead to an aclose wait.
            if finish_scope is not None:
                try:
                    await finish_scope()
                except BaseException as error:
                    primary = _preserve(primary, error)
        if not quarantined and ownership is not None and ownership_context is not None:
            try:
                ownership_context.__exit__(
                    None if primary is None else type(primary),
                    primary,
                    None if primary is None else primary.__traceback__,
                )
            except BaseException as error:
                primary = _preserve(primary, error)
    if primary is not None:
        _mark_failure(
            primary,
            operation_id=operation_id,
            publication_completed=completion.completed(),
            terminal_quarantined=quarantined,
        )
        raise primary
    return result
```

No exception text is used as authorization. A forged/missing status marker cannot
enable work; the only effect of its private predicate is to avoid a retry/write and
report incomplete reconciliation. Existing ordinary non-restore errors keep their
existing handlers. This helper never calls `factory.aclose()` for a shared factory.
`finish_scope` is private composition cleanup, not an authority flag. Only fresh-Mac
passes it; it runs while the lease is held and inside the completed-publication error
classification boundary. A quarantined original skips it even if guard registration
raises. A factory registration invariant failure retains its live lease and is fatal;
it is never interpreted as successful cleanup or permission to proceed.

## 3. Exact connected wrappers and caller handling

Replace only `SqlBackupRestoreSwitcher.atomic_restore` with the following method;
retain `_replace_database_sync` completely unchanged. Its constructor continues to
require exact `AsyncUnitOfWorkFactory` and now requires its configured database path,
as the main plan already specifies. Import the two helper names used below.

```python
    async def atomic_restore(
        self, backup_id: UUID, verified: VerifiedBackup
    ) -> BackupRestoreReceipt:
        if type(backup_id) is not UUID or type(verified) is not VerifiedBackup:
            raise TypeError("restore arguments must be exact")

        async def publish(completion: PublicationCompletion) -> BackupRestoreReceipt:
            def replace(engine: Engine) -> None:
                self._replace_database_sync(engine, verified)
                # The worker can complete even if its awaiting task was cancelled.
                completion.mark_completed()

            await self._uow_factory.run_exclusive_sync(replace)
            return BackupRestoreReceipt(
                backup_id=backup_id,
                manifest_sha256=verified.manifest.manifest_sha256,
                verified=verified,
                provider_credentials_restored=False,
                tls_credentials_restored=False,
            )

        return await run_fenced_restore(
            database=self._database_path,
            factory=self._uow_factory,
            operation_id=backup_id,
            publish=publish,
        )
```

In `BackupService.restore`, immediately inside the existing `except BaseException
as error` and before `catalog.mark_failed`, insert:

```python
            if restore_requires_reconciliation(error):
                raise
```

Import that predicate from `adapters.sqlcipher.restore_ownership` using a local import
inside this exception handler to avoid introducing a backup-format import cycle. This
also prevents the concrete catalog's factory write from blocking behind retained
terminal ownership. The error propagates unchanged; no public success is recorded.

For fresh-Mac recovery, rename the current method to
`_atomic_import_without_provider_or_tls_locked` with the same existing `temp` argument.
Keep its complete publication/secret import/finalization body unchanged, including
journal deletion and the receipt it returns internally. Change only its exception
cleanup call to the separately factored `_rollback_incomplete_restore_locked`, because
the public wrapper already owns the installation lease. Add this complete public
method; it uses no signer/native prompt and the verified bundle's SQLCipher key.

```python
    async def atomic_import_without_provider_or_tls(self, temp: object) -> RestoreReceipt:
        from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
        from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
        from tuntun_core.adapters.sqlcipher.restore_ownership import (
            PublicationCompletion,
            run_fenced_restore,
        )

        if type(temp) is not KeychainStagedRestore:
            raise TypeError("keychain staged restore must be exact")
        operation_id = UUID(temp.restore_id)
        engine = create_sqlcipher_engine(
            self._database_path, temp.recovery_bundle.sqlcipher_db_key.root_key
        )
        factory = AsyncUnitOfWorkFactory(engine)
        async def publish(completion: PublicationCompletion) -> RestoreReceipt:
            result = await self._atomic_import_without_provider_or_tls_locked(temp)
            completion.mark_completed()
            return result

        async def finish_scope() -> None:
            primary: BaseException | None = None
            try:
                await factory.aclose()
            except BaseException as error:
                primary = error
            try:
                engine.dispose()
            except BaseException as error:
                if primary is None:
                    primary = error
                elif primary is not error:
                    BaseException.add_note(primary, "additional restore engine cleanup failure")
            if primary is not None:
                raise primary

        return await run_fenced_restore(
            database=self._database_path,
            factory=factory,
            operation_id=operation_id,
            publish=publish,
            finish_scope=finish_scope,
        )
```

Add `UUID` to the recovery module's existing `uuid` import. Keep the public
`rollback_incomplete_restore` wrapper from the main plan: it obtains the ownership
lock, fences if a journal exists, then calls the factored locked implementation.
It is not invoked after successful old-body finalization.

In `StagedRestore.activate`, replace its inner switcher/receipt/state-recording try
block with the following complete block. The outer factor handler and finally remain
unchanged. The local completion observation controls negative status only; it is set
only after the switcher returns a receipt satisfying the existing exact contract.

```python
            completed_import = False
            try:
                receipt = await self._switcher.atomic_import_without_provider_or_tls(self._temp)
                if type(receipt) is not RestoreReceipt:
                    raise TypeError("restore receipt must be exact")
                if (
                    receipt.provider_credentials_restored
                    or receipt.tls_credentials_restored
                    or not receipt.database_restored
                ):
                    raise PermissionError("restore_imported_prohibited_credentials")
                completed_import = True
                await self._states.record(OwnerRecoveryState(phase="activated"))
                return receipt
            except BaseException as error:
                from tuntun_core.adapters.sqlcipher.restore_ownership import (
                    restore_requires_reconciliation,
                )

                if completed_import or restore_requires_reconciliation(error):
                    try:
                        await self._states.record(
                            OwnerRecoveryState(
                                phase="restore_closure_pending",
                                primary_error=type(error).__name__,
                            )
                        )
                    except BaseException as state_error:
                        if state_error is not error:
                            BaseException.add_note(
                                error, "restore closure pending status persistence failed"
                            )
                else:
                    await _rollback_preserving(
                        switcher=self._switcher,
                        temp=self._temp,
                        states=self._states,
                        primary=error,
                    )
                raise
```

Do not change the factor-failure handler. Existing finally cleanup removes only
staging inventory and releases the separate recovery lease; it does not delete the
completed database/imported target secrets. `OwnerRecoveryState.phase` already accepts
strict nonempty text, so this requires no journal schema or DTO weakening.

## 4. Qualified legacy negative result

Missing ownership SQL is not enough. Append this complete helper to the new
`restore_ownership.py` module in section 2. The restore-only wrapper defined there
checks absence before calling Task 1's unchanged strict `close_ownership_in_tx`.
The only legacy-compatible operation is the restore projection whose caller has
already required the permanent fence; canonical enrolled/failed/genesis operations
remain strict. Do not add this fallback to the shared SQL ownership adapter.
It admits only known packaged historical main revisions 0001–0023, never an arbitrary
or absent Alembic head. The optional search namespace follows the current release
verifier's recognized namespace/inventory contract; it cannot contain unknown sibling
tables/views or an unrecognized feature revision. This is negative compatibility only.
Parent old-release rollback still runs the stronger exact executing-release head gate.

```python
_KNOWN_LEGACY_OWNERSHIP_HEADS = frozenset({
    "0001_foundation",
    "0002_profiles_consent_enrollment",
    "0003_biometric_template_enrollment_binding",
    "0004_authentication",
    "0005_memory",
    "0006_timers",
    "0007_privacy_post_response_jobs",
    "0008_prepared_mutations",
    "0009_lifecycle_action_results",
    "0010_production_webauthn",
    "0011_local_presence_recovery",
    "0012_managed_backups",
    "0013_restore_webauthn_challenge_compat",
    "0014_argon2id_human_credentials",
    "0015_owner_action_sessions",
    "0016_private_beta_child_trial_consent",
    "0017_failed_backup_creation",
    "0018_owner_backup_page_index",
    "0019_child_memory_proposal_auth",
    "0020_child_memory_record_auth",
    "0021_child_memory_locators",
    "0022_owner_approval_evidence",
    "0023_search_status_lifecycle",
})


def require_known_legacy_negative_in_tx(tx: Any) -> None:
    from tuntun_core.services.identity.capability_state import (
        SEARCH_FEATURE_HEAD,
        SEARCH_VERSION_TABLE,
        capability_schema_inventory,
        capability_schema_names,
    )

    rows = tx.exec_driver_sql(
        "SELECT type,name FROM sqlite_master WHERE type IN ('table','view')"
    ).fetchall()
    names = {str(row[1]) for row in rows}
    tables = {str(row[1]) for row in rows if row[0] == "table"}
    if "installation_ownership" in names or "alembic_version" not in tables:
        raise PermissionError("ownership_legacy_schema_invalid")
    versions = tx.exec_driver_sql(
        "SELECT substr(version_num,1,129),length(CAST(version_num AS BLOB)),"
        "typeof(version_num) FROM alembic_version LIMIT 2"
    ).fetchall()
    if (
        len(versions) != 1
        or versions[0][2] != "text"
        or type(versions[0][0]) is not str
        or not 1 <= versions[0][1] <= 128
        or versions[0][0] not in _KNOWN_LEGACY_OWNERSHIP_HEADS
    ):
        raise PermissionError("ownership_legacy_schema_invalid")
    inventory = capability_schema_inventory("search_capabilities", names)
    if SEARCH_VERSION_TABLE not in tables:
        if inventory:
            raise PermissionError("ownership_legacy_schema_invalid")
        return
    expected = capability_schema_names("search_capabilities")
    if inventory != expected or not expected.issubset(tables):
        raise PermissionError("ownership_legacy_schema_invalid")
    # SEARCH_VERSION_TABLE is a fixed production constant, never request input.
    feature = tx.exec_driver_sql(
        f"SELECT substr(version_num,1,129),length(CAST(version_num AS BLOB)),"
        f"typeof(version_num) FROM {SEARCH_VERSION_TABLE} LIMIT 2"
    ).fetchall()
    if (
        len(feature) != 1
        or feature[0][2] != "text"
        or feature[0][0] != SEARCH_FEATURE_HEAD
        or feature[0][1] != len(SEARCH_FEATURE_HEAD.encode("utf-8"))
    ):
        raise PermissionError("ownership_legacy_schema_invalid")
```

No migration, table creation or version stamping occurs in this helper. A malformed
existing ownership view/table is not a legacy absence. Keep the strict main-plan row
parser and `_present` table checks. Tests that intentionally test only file mechanics
may mock the projection boundary; acceptance tests below use actual migrated snapshots.

## 5. Runnable connected tests

Create `tests/integration/data_lifecycle/test_restore_ownership_projection.py` with
the entire body below. It reuses existing synthetic archive/native fixtures and calls
the actual BackupService/SqlBackupRestoreSwitcher and RecoveryBootstrap/StagedRestore/
KeychainRestoreSwitcher paths. All databases and archives are under `tmp_path`; no
installed-home resolver, native prompt, Keychain provider, network or listener runs.

```python
from __future__ import annotations

import asyncio
from pathlib import Path
from threading import Event
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Connection, Engine

from tuntun_core.adapters.sqlcipher import restore_ownership as projection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlBackupRestoreSwitcher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.deploy.ownership_store import OwnershipStore
from tests.integration.data_lifecycle import test_backup_restore as managed
from tests.integration.data_lifecycle import test_fresh_mac_restore as fresh


def _migrate(path: Path, key: bytes, revision: str = "head") -> None:
    assert path == path.resolve()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = key
    command.upgrade(config, revision)


class _Catalog(managed.InMemoryManagedBackupCatalog):
    def __init__(self) -> None:
        super().__init__(clock=lambda: managed.NOW)
        self.failed_writes = 0

    async def mark_failed(self, *args, **kwargs) -> None:
        self.failed_writes += 1
        raise AssertionError("post-publication failure attempted a catalog writer")


async def _managed_pipeline(tmp_path: Path):
    tmp_path = tmp_path.resolve()
    source = tmp_path / "source" / "snapshot.db"
    target = tmp_path / "live" / "app.db"
    _migrate(source, managed.SQLCIPHER_DB_KEY)
    managed._write_sqlcipher_probe(source, "restored")
    managed._write_sqlcipher_probe(target, "prior")
    engine = create_sqlcipher_engine(target, managed.SQLCIPHER_DB_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    catalog = _Catalog()
    service = managed.BackupService(
        database=managed._Database(source),
        keys=managed._Keys(),
        recipients=managed._Recipients(),
        catalog=catalog,
        presence=managed._PresenceVerifier(),
        switcher=SqlBackupRestoreSwitcher(factory, database_path=target),
        quarantine_dir=tmp_path / "quarantine",
        binding_verifier=managed.ActionBindingVerifier(),
        parameter_verifier=managed.ActionParameterBindingVerifier(
            managed.PARAMETER_ROOT, key_id=managed.PARAMETER_KEY_ID
        ),
    )
    recipient = managed._recovery_command("owner-recovery-v1")
    await service.create_recovery_recipient(
        recipient, managed._auth(recipient.binding), "signed-local-presence"
    )
    backup_id = uuid4()
    create = managed._create_command(tmp_path, backup_id, "owner-recovery-v1")
    created = await service.create(create, managed._auth(create.binding))
    restore = managed._restore_command(backup_id, created.manifest_sha256)
    return service, restore, catalog, factory, engine, target


def _assert_fenced(path: Path) -> None:
    with OwnershipStore(path).locked() as store:
        store.require_fenced()
        with pytest.raises(PermissionError, match="ownership_closed"):
            store.require_open()


@pytest.mark.asyncio
async def test_managed_projection_failure_preserves_completed_restore_and_original_error(
    tmp_path, monkeypatch
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    failure = RuntimeError("synthetic projection failure")

    def fail(tx, **kwargs):
        assert tx.exec_driver_sql("SELECT value FROM restore_probe").scalar_one() == "restored"
        raise failure

    monkeypatch.setattr(projection, "project_restore_closure_in_tx", fail)
    try:
        with pytest.raises(RuntimeError) as caught:
            await service.restore(restore, managed._auth(restore.binding))
        assert caught.value is failure
        assert projection.restore_requires_reconciliation(caught.value)
        assert not factory.terminal_cleanup_quarantined
        assert catalog.failed_writes == 0
        assert managed._read_sqlcipher_probe(target) == ("restored",)
        _assert_fenced(target)
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_managed_repeated_cancellation_keeps_flock_until_real_projection_terminal(
    tmp_path, monkeypatch
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    loop = asyncio.get_running_loop()
    entered = asyncio.Event()
    release = Event()
    actual = projection.project_restore_closure_in_tx

    def gated(tx, **kwargs):
        loop.call_soon_threadsafe(entered.set)
        assert release.wait(10), "test worker gate not released"
        return actual(tx, **kwargs)

    monkeypatch.setattr(projection, "project_restore_closure_in_tx", gated)
    task = asyncio.create_task(service.restore(restore, managed._auth(restore.binding)))
    try:
        await asyncio.wait_for(entered.wait(), 10)
        task.cancel()
        task.cancel()
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(target).locked():
                raise AssertionError("ownership lease released before native terminal")
        assert not task.done()
        release.set()
        with pytest.raises(asyncio.CancelledError) as caught:
            await task
        assert projection.restore_requires_reconciliation(caught.value)
        assert catalog.failed_writes == 0
        assert not factory.terminal_cleanup_quarantined
        assert managed._read_sqlcipher_probe(target) == ("restored",)
        _assert_fenced(target)
    finally:
        release.set()
        if not task.done():
            task.cancel()
            try:
                await task
            except BaseException:
                pass
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_persistent_close_quarantines_exact_original_and_prevents_catalog_deadlock(
    tmp_path, monkeypatch
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    native_close = Connection.close
    actual_project = projection.project_restore_closure_in_tx
    captured = {}
    attempts = 0
    failure = RuntimeError("synthetic native close failure")

    def project(tx, **kwargs):
        captured["connection"] = tx.connection
        return actual_project(tx, **kwargs)

    def fail_close(connection):
        nonlocal attempts
        if connection is captured.get("connection"):
            attempts += 1
            raise failure
        native_close(connection)

    monkeypatch.setattr(projection, "project_restore_closure_in_tx", project)
    monkeypatch.setattr(Connection, "close", fail_close)
    retained = None
    try:
        # Run on this exact task so finite test cleanup can close its original.
        with pytest.raises(RuntimeError) as caught:
            await service.restore(restore, managed._auth(restore.binding))
        assert caught.value is failure
        assert attempts == 3
        assert catalog.failed_writes == 0
        assert factory.terminal_cleanup_quarantined
        retained = projection._QUARANTINED_PROJECTIONS[-1]
        assert retained.factory is factory
        assert retained.caller is asyncio.current_task()
        assert not retained.original.terminal_release_complete
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(target).locked():
                raise AssertionError("quarantined lease was released")
        with pytest.raises(RuntimeError, match="sqlcipher_terminal_cleanup_quarantined"):
            factory()
        with pytest.raises(RuntimeError, match="sqlcipher_terminal_cleanup_quarantined"):
            await factory.run_exclusive_sync(lambda ignored: None)
        with pytest.raises(RuntimeError, match="sqlcipher_terminal_cleanup_quarantined"):
            await factory.aclose()

        async def wrong_task():
            with pytest.raises(RuntimeError, match="original_terminal_quarantine_required"):
                factory.quarantine_original_uow(retained.original)

        await asyncio.create_task(wrong_task())
        other = AsyncUnitOfWorkFactory(engine)
        try:
            with pytest.raises(RuntimeError, match="original_terminal_quarantine_required"):
                other.quarantine_original_uow(retained.original)
        finally:
            await other.aclose()
    finally:
        # Test-only resource cleanup, on the original owning task. This does not
        # reset production quarantine or remove its process-lifetime record.
        monkeypatch.setattr(Connection, "close", native_close)
        if retained is None:
            retained = next((item for item in projection._QUARANTINED_PROJECTIONS
                             if item.factory is factory), None)
        if retained is not None:
            await retained.original.aclose()
            assert retained.original.terminal_release_complete
            retained.ownership_context.__exit__(None, None, None)
            factory._executor.shutdown(wait=True, cancel_futures=False)
        else:
            await factory.aclose()
        engine.dispose()
    assert factory.terminal_cleanup_quarantined
    with pytest.raises(RuntimeError, match="sqlcipher_terminal_cleanup_quarantined"):
        factory()
    assert managed._read_sqlcipher_probe(target) == ("restored",)
    _assert_fenced(target)


async def _fresh_pipeline(tmp_path: Path):
    tmp_path = tmp_path.resolve()
    source = tmp_path / "source.sqlcipher"
    # The historical fixture creates factor-proof tables. Add an ACTUAL old
    # packaged schema first; its compatibility is negative, never genesis.
    _migrate(source, fresh.DB_KEY, "0001_foundation")
    fresh._write_sqlcipher_fixture(source)
    private = fresh.x25519.X25519PrivateKey.from_private_bytes(bytes(range(32)))
    public = private.public_key().public_bytes(
        encoding=fresh.serialization.Encoding.Raw,
        format=fresh.serialization.PublicFormat.Raw,
    )
    archive = tmp_path / "fresh.ttbk"
    manifest = fresh.BackupWriter(archive).write(
        source,
        (fresh.BackupRecipient.x25519("owner-recovery", "owner-recovery", public),),
        fresh.BackupKeyBundle(archive_key=fresh.ARCHIVE_KEY, recovery_bundle=fresh._bundle()),
    )
    target = tmp_path / "fresh" / "database.sqlcipher"
    provider = fresh.InMemorySecretProvider()
    states = fresh.InMemoryOwnerRecoveryStateRepository()
    switcher = fresh.KeychainRestoreSwitcher(
        secret_provider=provider,
        database_path=target,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    bootstrap = fresh.RecoveryBootstrap(
        install=fresh.MacOSEmptyInstallDetector(secret_provider=provider, database_path=target),
        presence_verifier=fresh.MacOSRecoveryPresenceVerifier(
            system_name="Darwin", ssh_environ={}, console_user="owner",
            filevault_status="FileVault is On.", os_authenticated=True,
        ),
        archive_labels=fresh.BackupArchiveLabelVerifier(),
        reader=fresh.BackupArchiveRecoveryReader(quarantine_dir=tmp_path / "quarantine"),
        stager=fresh.KeychainRecoveryStager(secret_provider=provider),
        integrity=fresh.RecoveryIntegrityVerifier(
            database_opener=open_sqlcipher, engine_factory=create_sqlcipher_engine
        ),
        factor_verifier=fresh.RestoredOwnerFactorVerifier(database_opener=open_sqlcipher),
        switcher=switcher,
        state_recorder=states,
    )
    label = f"backup-{uuid4().hex[:12]}-{manifest.archive_id[:12]}-{manifest.manifest_sha256[:12]}"
    staged = await bootstrap.stage(fresh.RecoveryRequest(
        archive=archive, exact_label=label,
        recovery_private_key=fresh.age_secret_key_from_private_bytes(bytes(range(32))),
        presence=fresh.RecoveryPresenceReceipt(local_console=True, filevault=True, os_auth=True),
    ))
    return staged, switcher, states, provider, target


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel", [False, True])
async def test_fresh_completed_import_survives_projection_error_and_cancellation(
    tmp_path, monkeypatch, cancel
):
    staged, switcher, states, provider, target = await _fresh_pipeline(tmp_path)
    failure = RuntimeError("synthetic closure projection failure")
    loop = asyncio.get_running_loop()
    entered = asyncio.Event()
    release = Event()
    actual = projection.project_restore_closure_in_tx

    def project(tx, **kwargs):
        assert not switcher._journal_path.exists()
        loop.call_soon_threadsafe(entered.set)
        if cancel:
            assert release.wait(10), "test worker gate not released"
            return actual(tx, **kwargs)
        raise failure

    monkeypatch.setattr(projection, "project_restore_closure_in_tx", project)
    task = asyncio.create_task(staged.activate(
        fresh.RestoredPinAndCode(pin="000000", recovery_code="unused-code-1")
    ))
    try:
        await asyncio.wait_for(entered.wait(), 10)
        if cancel:
            task.cancel()
            task.cancel()
            with pytest.raises(PermissionError, match="ownership_busy"):
                with OwnershipStore(target).locked():
                    raise AssertionError("fresh projection released its live lease")
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            with pytest.raises(RuntimeError) as caught:
                await task
            assert caught.value is failure
        assert states.records[-1].phase == "restore_closure_pending"
        assert all(row.phase not in {"activated", "rolled_back"} for row in states.records)
        assert fresh._read_sqlcipher_fixture_proof(target) == ("restored",)
        assert provider.get(*fresh.SECRET_IDS["database"]) == fresh.DB_KEY
        assert provider.get(*fresh.SECRET_IDS["audit"]) == fresh.AUDIT_KEY
        assert not switcher._journal_path.exists()
        await switcher.rollback_incomplete_restore()
        assert fresh._read_sqlcipher_fixture_proof(target) == ("restored",)
        assert provider.get(*fresh.SECRET_IDS["database"]) == fresh.DB_KEY
        _assert_fenced(target)
    finally:
        release.set()
        if not task.done():
            task.cancel()
            try:
                await task
            except BaseException:
                pass
```

Extend this file with a success regression using `_managed_pipeline`: unpatched
`service.restore` must return its real receipt, retain the restored probe, and yield
`installation_ownership.state='closed_restore'`; the actual migrated source ensures
the closure update is exercised. The complete test is:

```python
@pytest.mark.asyncio
async def test_managed_success_returns_only_after_sql_closure(tmp_path):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    try:
        receipt = await service.restore(restore, managed._auth(restore.binding))
        assert receipt.backup_id == restore.backup_id
        async with factory() as uow:
            state = await uow.run_sync(lambda tx: tx.exec_driver_sql(
                "SELECT state FROM installation_ownership WHERE singleton=1"
            ).scalar_one())
        assert state == "closed_restore"
        assert catalog.failed_writes == 0
        _assert_fenced(target)
    finally:
        await factory.aclose()
        engine.dispose()
```

Historical-shape tests go in the same file and use actual Alembic snapshots:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("revision", sorted(projection._KNOWN_LEGACY_OWNERSHIP_HEADS))
async def test_known_old_schema_stays_old_and_externally_closed(tmp_path, revision):
    target = tmp_path.resolve() / "old.db"
    _migrate(target, managed.SQLCIPHER_DB_KEY, revision)
    engine = create_sqlcipher_engine(target, managed.SQLCIPHER_DB_KEY)
    factory = AsyncUnitOfWorkFactory(engine)

    async def already_published(completion):
        completion.mark_completed()
        return "negative-only"

    try:
        assert await projection.run_fenced_restore(
            database=target, factory=factory, operation_id=uuid4(), publish=already_published
        ) == "negative-only"
        async with factory() as uow:
            head, count = await uow.run_sync(lambda tx: (
                tx.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one(),
                tx.exec_driver_sql("SELECT count(*) FROM sqlite_master "
                                   "WHERE name='installation_ownership'").scalar_one(),
            ))
        assert head == revision
        assert count == 0
        _assert_fenced(target)
    finally:
        await factory.aclose()
        engine.dispose()
```

The next complete tests cover malformed historical metadata, exact original quarantine
admission, finite transient cleanup, scoped cleanup after publication, and prepublication
lease acquisition failure. Append them to the same test file.

```python
def test_legacy_head_set_is_the_frozen_packaged_history():
    assert projection._KNOWN_LEGACY_OWNERSHIP_HEADS == frozenset({
        "0001_foundation", "0002_profiles_consent_enrollment",
        "0003_biometric_template_enrollment_binding", "0004_authentication",
        "0005_memory", "0006_timers", "0007_privacy_post_response_jobs",
        "0008_prepared_mutations", "0009_lifecycle_action_results",
        "0010_production_webauthn", "0011_local_presence_recovery",
        "0012_managed_backups", "0013_restore_webauthn_challenge_compat",
        "0014_argon2id_human_credentials", "0015_owner_action_sessions",
        "0016_private_beta_child_trial_consent", "0017_failed_backup_creation",
        "0018_owner_backup_page_index", "0019_child_memory_proposal_auth",
        "0020_child_memory_record_auth", "0021_child_memory_locators",
        "0022_owner_approval_evidence", "0023_search_status_lifecycle",
    })


@pytest.mark.asyncio
@pytest.mark.parametrize("corruption", [
    "zero_rows", "two_rows", "unknown_head", "oversized_head", "blob_head",
    "versionless", "version_view", "ownership_view", "unknown_feature_head",
    "feature_two_rows", "feature_orphan", "feature_unknown_table", "feature_view",
])
async def test_malformed_legacy_metadata_is_rejected_under_permanent_fence(
    tmp_path, corruption
):
    target = tmp_path.resolve() / "old.db"
    _migrate(target, managed.SQLCIPHER_DB_KEY, "0001_foundation")
    database = open_sqlcipher(target, managed.SQLCIPHER_DB_KEY)
    try:
        if corruption == "zero_rows":
            database.execute("DELETE FROM alembic_version")
        elif corruption == "two_rows":
            database.execute("INSERT INTO alembic_version VALUES (?)", ("0004_authentication",))
        elif corruption in {"unknown_head", "oversized_head", "blob_head"}:
            value = {
                "unknown_head": "9999_not_packaged",
                "oversized_head": "x" * 129,
                "blob_head": b"0001_foundation",
            }[corruption]
            database.execute("UPDATE alembic_version SET version_num=?", (value,))
        elif corruption == "versionless":
            database.execute("DROP TABLE alembic_version")
        elif corruption == "version_view":
            database.execute("ALTER TABLE alembic_version RENAME TO old_version")
            database.execute("CREATE VIEW alembic_version AS SELECT * FROM old_version")
        elif corruption == "ownership_view":
            database.execute("CREATE VIEW installation_ownership AS SELECT 1 AS singleton")
        else:
            database.execute(
                "CREATE TABLE alembic_version_experimental_search(version_num TEXT)"
            )
            database.execute(
                "INSERT INTO alembic_version_experimental_search VALUES (?)",
                ("search_9999_unknown" if corruption == "unknown_feature_head"
                 else "search_0001_experimental_search",),
            )
            if corruption == "feature_view":
                database.execute("CREATE VIEW search_capabilities AS SELECT 1 AS id")
            else:
                database.execute("CREATE TABLE search_capabilities(id TEXT)")
            if corruption != "feature_orphan":
                database.execute("CREATE TABLE experimental_search_attempts(id TEXT)")
            if corruption == "feature_two_rows":
                database.execute(
                    "INSERT INTO alembic_version_experimental_search VALUES (?)",
                    ("search_0001_experimental_search",),
                )
            if corruption == "feature_unknown_table":
                database.execute("CREATE TABLE experimental_search_unknown(id TEXT)")
        database.commit()
    finally:
        database.close()
    engine = create_sqlcipher_engine(target, managed.SQLCIPHER_DB_KEY)
    factory = AsyncUnitOfWorkFactory(engine)

    async def already_published(completion):
        completion.mark_completed()
        return "must-not-return"

    try:
        with pytest.raises(PermissionError, match="ownership_legacy_schema_invalid") as caught:
            await projection.run_fenced_restore(
                database=target, factory=factory, operation_id=uuid4(), publish=already_published
            )
        assert projection.restore_requires_reconciliation(caught.value)
        assert not factory.terminal_cleanup_quarantined
        _assert_fenced(target)
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_quarantine_rejects_active_unfailed_and_already_terminal_originals(tmp_path):
    target = tmp_path.resolve() / "data.db"
    _migrate(target, managed.SQLCIPHER_DB_KEY)
    engine = create_sqlcipher_engine(target, managed.SQLCIPHER_DB_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    try:
        original = factory()
        async with original:
            with pytest.raises(RuntimeError, match="original_terminal_quarantine_required"):
                factory.quarantine_original_uow(original)
            assert not factory.terminal_cleanup_quarantined
            await original.rollback()
        with pytest.raises(RuntimeError, match="original_terminal_quarantine_required"):
            factory.quarantine_original_uow(original)
        assert not factory.terminal_cleanup_quarantined
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_transient_close_retries_exact_original_and_preserves_first_failure(
    tmp_path, monkeypatch
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    native_close = Connection.close
    actual_project = projection.project_restore_closure_in_tx
    captured = {}
    attempts = 0
    failure = RuntimeError("synthetic first close failure")

    def project(tx, **kwargs):
        captured["connection"] = tx.connection
        return actual_project(tx, **kwargs)

    def transient_close(connection):
        nonlocal attempts
        if connection is captured.get("connection"):
            attempts += 1
            if attempts < 3:
                raise failure
        native_close(connection)

    monkeypatch.setattr(projection, "project_restore_closure_in_tx", project)
    monkeypatch.setattr(Connection, "close", transient_close)
    try:
        with pytest.raises(RuntimeError) as caught:
            await service.restore(restore, managed._auth(restore.binding))
        assert caught.value is failure
        assert attempts == 3
        assert projection.restore_requires_reconciliation(failure)
        assert not factory.terminal_cleanup_quarantined
        assert catalog.failed_writes == 0
        assert managed._read_sqlcipher_probe(target) == ("restored",)
        _assert_fenced(target)
    finally:
        monkeypatch.setattr(Connection, "close", native_close)
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_kind", [
    "factory_error", "factory_cancel", "engine_error", "projection_and_both_cleanup_errors"
])
async def test_fresh_scope_cleanup_failures_stay_pending_and_preserve_primary(
    tmp_path, monkeypatch, failure_kind
):
    staged, switcher, states, provider, target = await _fresh_pipeline(tmp_path)
    factories = []
    real_init = AsyncUnitOfWorkFactory.__init__
    real_close = AsyncUnitOfWorkFactory.aclose
    real_dispose = Engine.dispose
    real_project = projection.project_restore_closure_in_tx
    projection_error = RuntimeError("synthetic projection error")
    factory_error = (asyncio.CancelledError("synthetic scope cancellation")
                     if failure_kind == "factory_cancel"
                     else RuntimeError("synthetic factory error"))
    engine_error = RuntimeError("synthetic engine dispose error")

    def remember_factory(self, *args, **kwargs):
        real_init(self, *args, **kwargs)
        factories.append(self)

    async def close_factory(self):
        await real_close(self)
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(target).locked():
                raise AssertionError("scope cleanup lost ownership lease")
        if failure_kind != "engine_error":
            raise factory_error

    def dispose_engine(self, *args, **kwargs):
        real_dispose(self, *args, **kwargs)
        if factories and self is factories[-1]._engine:
            if failure_kind in {"engine_error", "projection_and_both_cleanup_errors"}:
                raise engine_error

    def project(tx, **kwargs):
        assert not switcher._journal_path.exists()
        if failure_kind == "projection_and_both_cleanup_errors":
            raise projection_error
        return real_project(tx, **kwargs)

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__init__", remember_factory)
    monkeypatch.setattr(AsyncUnitOfWorkFactory, "aclose", close_factory)
    monkeypatch.setattr(Engine, "dispose", dispose_engine)
    monkeypatch.setattr(projection, "project_restore_closure_in_tx", project)
    expected = (projection_error if failure_kind == "projection_and_both_cleanup_errors"
                else engine_error if failure_kind == "engine_error" else factory_error)
    with pytest.raises(type(expected)) as caught:
        await staged.activate(fresh.RestoredPinAndCode(pin="000000", recovery_code="unused-code-1"))
    assert caught.value is expected
    assert projection.restore_requires_reconciliation(caught.value)
    assert len(factories) == 1
    assert factories[0]._closed
    assert not factories[0].terminal_cleanup_quarantined
    assert states.records[-1].phase == "restore_closure_pending"
    assert all(row.phase not in {"activated", "rolled_back"} for row in states.records)
    assert fresh._read_sqlcipher_fixture_proof(target) == ("restored",)
    assert provider.get(*fresh.SECRET_IDS["database"]) == fresh.DB_KEY
    assert not switcher._journal_path.exists()
    _assert_fenced(target)


@pytest.mark.asyncio
async def test_fresh_ownership_acquisition_failure_closes_unused_scope(tmp_path, monkeypatch):
    staged, switcher, states, provider, target = await _fresh_pipeline(tmp_path)
    factories = []
    disposed = []
    real_init = AsyncUnitOfWorkFactory.__init__
    real_dispose = Engine.dispose

    def remember_factory(self, *args, **kwargs):
        real_init(self, *args, **kwargs)
        factories.append(self)

    def dispose_engine(self, *args, **kwargs):
        real_dispose(self, *args, **kwargs)
        disposed.append(self)

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__init__", remember_factory)
    monkeypatch.setattr(Engine, "dispose", dispose_engine)
    with OwnershipStore(target).locked():
        with pytest.raises(PermissionError, match="ownership_busy") as caught:
            await staged.activate(
                fresh.RestoredPinAndCode(pin="000000", recovery_code="unused-code-1")
            )
    assert not projection.restore_requires_reconciliation(caught.value)
    assert len(factories) == 1
    assert factories[0]._closed
    assert factories[0]._engine in disposed
    assert not factories[0].terminal_cleanup_quarantined
    assert states.records[-1].phase == "rolled_back"
    assert not target.exists()
    assert not provider.exists(*fresh.SECRET_IDS["database"])
    assert not switcher._journal_path.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel", [False, True])
async def test_fresh_completed_receipt_then_state_failure_never_reports_rollback(
    tmp_path, monkeypatch, cancel
):
    staged, switcher, states, provider, target = await _fresh_pipeline(tmp_path)
    actual_record = states.record
    failure = (asyncio.CancelledError("synthetic state cancellation")
               if cancel else RuntimeError("synthetic state failure"))

    async def record(state):
        if state.phase == "activated":
            raise failure
        await actual_record(state)

    monkeypatch.setattr(states, "record", record)
    with pytest.raises(type(failure)) as caught:
        await staged.activate(fresh.RestoredPinAndCode(pin="000000", recovery_code="unused-code-1"))
    assert caught.value is failure
    assert states.records[-1].phase == "restore_closure_pending"
    assert all(row.phase not in {"activated", "rolled_back"} for row in states.records)
    assert fresh._read_sqlcipher_fixture_proof(target) == ("restored",)
    assert provider.get(*fresh.SECRET_IDS["database"]) == fresh.DB_KEY
    assert not switcher._journal_path.exists()
    await switcher.rollback_incomplete_restore()
    assert fresh._read_sqlcipher_fixture_proof(target) == ("restored",)
    _assert_fenced(target)


@pytest.mark.asyncio
async def test_restore_never_returns_success_for_terminal_but_noncommitted_projection(
    tmp_path, monkeypatch
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)

    async def rollback_instead(original):
        await original.rollback()

    monkeypatch.setattr(AsyncUnitOfWork, "commit", rollback_instead)
    try:
        with pytest.raises(RuntimeError, match="restore_projection_commit_not_acknowledged") as caught:
            await service.restore(restore, managed._auth(restore.binding))
        assert projection.restore_requires_reconciliation(caught.value)
        assert not factory.terminal_cleanup_quarantined
        assert catalog.failed_writes == 0
        assert managed._read_sqlcipher_probe(target) == ("restored",)
        _assert_fenced(target)
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_fresh_persistent_close_retains_scoped_factory_and_completed_import(
    tmp_path, monkeypatch
):
    staged, switcher, states, provider, target = await _fresh_pipeline(tmp_path)
    native_close = Connection.close
    actual_project = projection.project_restore_closure_in_tx
    captured = {}
    attempts = 0
    failure = RuntimeError("synthetic fresh close failure")
    retained = None

    def project(tx, **kwargs):
        captured["connection"] = tx.connection
        return actual_project(tx, **kwargs)

    def fail_close(connection):
        nonlocal attempts
        if connection is captured.get("connection"):
            attempts += 1
            raise failure
        native_close(connection)

    monkeypatch.setattr(projection, "project_restore_closure_in_tx", project)
    monkeypatch.setattr(Connection, "close", fail_close)
    try:
        # Keep activation on this task so it alone can acknowledge terminal cleanup.
        with pytest.raises(RuntimeError) as caught:
            await staged.activate(
                fresh.RestoredPinAndCode(pin="000000", recovery_code="unused-code-1")
            )
        assert caught.value is failure
        assert projection.restore_requires_reconciliation(failure)
        assert attempts == 3
        retained = projection._QUARANTINED_PROJECTIONS[-1]
        assert retained.caller is asyncio.current_task()
        assert retained.factory.terminal_cleanup_quarantined
        assert not retained.factory._closed
        assert not retained.original.terminal_release_complete
        assert states.records[-1].phase == "restore_closure_pending"
        assert all(row.phase not in {"activated", "rolled_back"} for row in states.records)
        assert target.exists()
        assert provider.get(*fresh.SECRET_IDS["database"]) == fresh.DB_KEY
        assert not switcher._journal_path.exists()
        with pytest.raises(PermissionError, match="ownership_busy"):
            with OwnershipStore(target).locked():
                raise AssertionError("scoped quarantine lost its installation lease")
    finally:
        monkeypatch.setattr(Connection, "close", native_close)
        if retained is None:
            retained = next((item for item in projection._QUARANTINED_PROJECTIONS
                             if item.operation_id == UUID(staged._temp.restore_id)), None)
        if retained is not None:
            await retained.original.aclose()
            assert retained.original.terminal_release_complete
            retained.ownership_context.__exit__(None, None, None)
            retained.factory._executor.shutdown(wait=True, cancel_futures=False)
            retained.factory._engine.dispose()
    assert retained is not None
    assert retained.factory.terminal_cleanup_quarantined
    assert fresh._read_sqlcipher_fixture_proof(target) == ("restored",)
    _assert_fenced(target)
```

Future ROOT-owned command (not executed by this source-only author):

```bash
.venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_restore_ownership_projection.py tests/integration/storage/test_transaction_outcomes.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/data_lifecycle/test_fresh_mac_restore.py --tb=short
```

## 6. Required bounded publisher-native prerequisite — execution hold

ROOT accepted this separation during source review. Do not implement Tasks 3/restore
from this appendix until the prerequisite has its own complete-code design, exact
original-resource lifetime tests and ROOT review. The projection implementation above
does not solve this separate pre-projection path, and no acceptance claim may imply it
does. Task 1's strict table/row/closure contract is independent of the hold.

Exact current source evidence:

- `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:4197`,
  `_checkpoint_sqlcipher_wal`, uses `with engine.connect()`. It is called by
  `_prepare_target_for_restore` at 4174 and `_verify_restored_target` at 4183.
  A failed real native close may leave an original handle/path guard alive when the
  exclusive callback has nevertheless returned. The registry snapshot at 4208 is a
  useful negative rejection, not acknowledgement that that original released.
- The managed `_replace_database_sync` exception path at 4122 and finally at 4158 can
  unlink a target, restore a prior copy or remove SQLCipher sidecars. Those destructive
  operations must be skipped while this exact publisher-native original is pending.
  Preserve rollback copies and all existing file identity/digest guards. This is the
  sole necessary exception to the otherwise-preserved publication body.
- `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:621`,
  `run_exclusive_sync`, drains its actual worker through cancellation but releases
  factory admission when the worker returns. A second, typed original publisher
  terminal record is required; manufacturing an AsyncUnitOfWork to stand in for the
  checkpoint Connection would falsely claim ownership of a different operation.
- `apps/core/src/tuntun_core/adapters/sqlcipher/connection.py:363`,
  `SQLCipherCleanupError`, already carries its exact failed initialization connection
  and guard. The success-side qualified connection has its actual `_path_guard` and
  clears that only after native close, reservation release and parent close. Capture
  the exact returned native handle before wrapper cleanup; wrapper `.closed`, a
  registry count, missing filename, timeout or callback-return flag is insufficient.
- `apps/core/src/tuntun_core/cli/commands/storage_probe.py:63` delegates verification
  to `adapters/sqlcipher/probe.py:34`, `probe_storage`; its `finally: db.close()` is
  the exact native terminal boundary. `_restore_verified_sqlcipher_backup` at 244 calls it before
  source/staging publication and its exception path at 294 performs file cleanup.
  Its own exact native original must reach the same lease-retention decision if that
  verification close fails. The synchronous wrapper in the main plan is not exempt.

The next bounded design must settle these interfaces without any new authority:

1. A typed, process-private original publisher terminal record, issued for the exact
   factory/invocation/calling task and populated only at the actual opening/checkpoint
   boundary. It retains the exact SQLAlchemy wrapper (when one exists), qualified
   native connection, guard and original primary error. Initialization failures use
   the original `SQLCipherCleanupError` resources, not a later reopened connection.
2. A deny-only `retain_unreleased(original)` observer from that concrete publication
   boundary to its already-held installation lease. It may retain/quarantine; it
   cannot assert release, authorize file mutation or upgrade an old database. The
   observer is not a caller-supplied terminal boolean. Retention precedes any fallible
   disposal/append, and observer failure cannot drop a live lease.
3. Factory fail-fast quarantine for that exact issued publisher original, separately
   validated from `quarantine_original_uow`. Reject other tasks, other factories,
   fabricated/active/unfailed originals and completed terminals. There is no generic
   reset, no native-close-on-different-original substitute and no weakening of strict
   repository facades. The helper must skip SQL projection and scope cleanup on this
   retained publisher path and propagate the original error as pending reconciliation.
4. Bounded retry of only the exact original native close, with explicit quarantine
   thereafter. A native checkpoint close failure after publication skips all file
   rollback/unlink/sidecar cleanup until terminal acknowledgement; independent safe
   descriptor/directory cleanup remains allowed. No new listener or owner permission
   is needed for this negative lifetime invariant.
5. One deterministic actual-managed-publisher regression at the post-publication
   checkpoint: temporary real encrypted source/target, synthetic keys, failed close
   of only the captured exact native connection, unchanged target/rollback files and
   sidecars while pending, held installation lease, blocked factory admission, no
   catalog writer, no receipt. Restore the original close implementation and finish
   that exact original on its required worker/task for finite test cleanup; no test
   may unlink an open DB, leak its executor or install production reset authority.

Minimal production files are the managed SQL lifecycle adapter, the SQLCipher
probe/CLI restore verification boundary, `async_unit_of_work.py`, and this new
`restore_ownership.py` helper; add a connection-layer observer only if needed to carry
the already-existing initialization original safely. Do not re-audit browser/async
repairs, redesign owner composition, or use a broader project audit as this dependency.

## Review checklist for integration

- Keep all original file/journal finalization bodies unchanged apart from private
  method naming, the already-held-lock cleanup delegate and the narrowly required
  publisher-native pending-close guards specified in section 6.
- Do not use the removed synchronous `project_restore_closure(engine, fence)` inside
  an exclusive worker. All newly added async projection uses the owned helper here.
- Update `BackupService` and `StagedRestore` together with their switchers; otherwise
  quarantine can block a catalog write or produce false `rolled_back` history.
- Scope cleanup owns no reset authority. Quarantined factory admission remains denied
  even if tests subsequently finish exact native cleanup to avoid leaked test handles.
- File-only preexisting tests may explicitly stub projection; connected acceptance
  must retain genuine SQLCipher, factory, caller, archive and restoration boundaries.
- No installed/Phase-1/first-owner/recovery-qualification success claim follows from
  these offline tests or from a permanent negative fence alone.
