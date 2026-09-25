from __future__ import annotations

import asyncio
from pathlib import Path
from threading import Event, get_ident
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Connection
from tuntun_core.adapters.sqlcipher import connection as connection_module
from tuntun_core.adapters.sqlcipher import restore_ownership as projection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    SQLCipherCleanupError,
    open_sqlcipher,
)
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlBackupRestoreSwitcher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.native_terminal import (
    NativeTerminal,
    PublisherInvocation,
    owned_connection,
)
from tuntun_core.adapters.sqlcipher.restore_ownership import PublisherLease
from tuntun_core.deploy.ownership_store import OwnershipStore
from tuntun_core.services.data_lifecycle import restore_reconciliation as reconciliation

from tests.integration.data_lifecycle import test_backup_restore as managed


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

    async def mark_failed(self, *args: object, **kwargs: object) -> None:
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


WAIT_SECONDS = 10


def _holder_for(factory):
    return next((item for item in projection._PUBLISHER_LEASES if item.factory is factory), None)


def _snapshot_restore_paths(target):
    paths = [target, *target.parent.glob(f".{target.name}.*.rollback")]
    paths += [Path(str(target) + suffix) for suffix in ("-wal", "-shm")]
    return {path: (path.stat().st_ino, path.read_bytes()) for path in paths if path.exists()}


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
async def test_managed_success_returns_only_after_sql_closure(tmp_path):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    try:
        receipt = await service.restore(restore, managed._auth(restore.binding))
        assert receipt.backup_id == restore.backup_id
        async with factory() as uow:
            state = await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT state FROM installation_ownership WHERE singleton=1"
                ).scalar_one()
            )
        assert state == "closed_restore"
        assert catalog.failed_writes == 0
        assert managed._read_sqlcipher_probe(target) == ("restored",)
        _assert_fenced(target)
        assert _holder_for(factory) is None
        assert not any(
            state.keepalive is not None and state.keepalive.factory is factory
            for state in reconciliation._RESTORE_STATES
        )
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "phase,validator_fails",
    [("publisher", False), ("publisher", True), ("projection", False)],
)
async def test_restore_note_failure_cannot_drop_original(
    tmp_path,
    monkeypatch,
    phase,
    validator_fails,
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    primary = RuntimeError("synthetic original operation failure")
    primary.__notes__ = ()
    cleanup = RuntimeError("synthetic distinct native close failure")
    validator = MemoryError("synthetic publisher quarantine validator failure")
    assert cleanup is not primary
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    real_verify = SqlBackupRestoreSwitcher._verify_restored_target
    real_execute = Connection.exec_driver_sql
    real_project = projection.project_restore_closure_in_tx
    observed = {"post": False, "close_calls": 0, "validator_calls": 0}

    def remember(holder, terminal, native):
        observed["holder"] = holder
        observed["terminal"] = terminal
        observed["native"] = native
        observed["worker"] = get_ident()
        assert terminal.native is native
        assert terminal.thread == get_ident()

    def verify(switcher, current_engine, current_target):
        observed["post"] = True
        return real_verify(switcher, current_engine, current_target)

    def execute(wrapper, statement, *args, **kwargs):
        result = real_execute(wrapper, statement, *args, **kwargs)
        if (
            phase == "publisher"
            and observed["post"]
            and statement == "PRAGMA wal_checkpoint(TRUNCATE)"
        ):
            invocation = factory._active_publisher
            observed["invocation"] = invocation
            remember(invocation.lease, invocation.original, wrapper.connection.driver_connection)
            raise primary
        return result

    def project(tx, **kwargs):
        if phase != "projection":
            return real_project(tx, **kwargs)
        holder = _holder_for(factory)
        observed["original"] = holder.projection_original
        remember(holder, tx._native_terminal, tx.connection.connection.driver_connection)
        assert tx.exec_driver_sql("SELECT value FROM restore_probe").scalar_one() == "restored"
        raise primary

    def close(native):
        if native is observed.get("native"):
            assert get_ident() == observed["worker"]
            observed["close_calls"] += 1
            if "snapshot" not in observed:
                # Snapshot after ordinary checkpoint/transaction rollback effects,
                # immediately before the first failed native close.
                observed["snapshot"] = _snapshot_restore_paths(target)
            raise cleanup
        return real_close(native)

    def fail_validator(invocation):
        observed["validator_calls"] += 1
        assert factory._publisher_quarantine is invocation
        assert invocation is observed["invocation"]
        assert invocation.pending is observed["terminal"]
        assert invocation.lease.retained
        raise validator

    monkeypatch.setattr(SqlBackupRestoreSwitcher, "_verify_restored_target", verify)
    monkeypatch.setattr(Connection, "exec_driver_sql", execute)
    monkeypatch.setattr(projection, "project_restore_closure_in_tx", project)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", close)
    if validator_fails:
        monkeypatch.setattr(factory, "quarantine_original_publisher", fail_validator)
    try:
        # Run on this exact task. The sentinel catalog makes baseline's erroneous
        # failure write observable without ever waiting on the retained SQL lock.
        with pytest.raises(Exception) as caught:
            await service.restore(restore, managed._auth(restore.binding))
        assert caught.value is primary
        assert primary.__notes__ == ()
        assert observed["close_calls"] > 0
        assert observed["validator_calls"] == int(validator_fails)
        holder = observed["holder"]
        terminal = observed["terminal"]
        assert _holder_for(factory) is holder
        assert holder.factory is factory and holder.caller is asyncio.current_task()
        assert holder.retained and holder.reconciliation.error is primary
        assert terminal.native is observed["native"] and not terminal.complete
        assert terminal.thread == observed["worker"]
        assert factory.terminal_cleanup_quarantined
        assert factory._transaction_lock.locked()
        assert catalog.failed_writes == 0
        assert reconciliation.restore_requires_reconciliation(primary)
        if phase == "publisher":
            invocation = observed["invocation"]
            assert factory._publisher_quarantine is invocation
            assert invocation.finished and invocation.owner is asyncio.current_task()
            assert invocation.pending is terminal and invocation.original is terminal
            assert holder.original is terminal and holder.projection_original is None
            assert any(path.name.endswith(".rollback") for path in observed["snapshot"])
        else:
            original = observed["original"]
            assert holder.projection_original is original
            assert factory._terminal_quarantine_original is original
            assert original._sync._native_terminal is terminal
            assert original._task_owner is asyncio.current_task()
            assert not original.terminal_release_complete
        _assert_snapshot_unchanged(observed["snapshot"])
        assert _snapshot_restore_paths(target) == observed["snapshot"]
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(target).locked(),
        ):
            raise AssertionError("diagnostic failure released installation admission")
        # Baseline exits at exact-primary assertion above, before these awaits.
        # The quarantine assertion and helper's synchronous factory() assertion
        # must stay before its exclusive/shutdown checks.
        await _assert_factory_denied(factory)
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        monkeypatch.setattr(SqlBackupRestoreSwitcher, "_verify_restored_target", real_verify)
        monkeypatch.setattr(Connection, "exec_driver_sql", real_execute)
        monkeypatch.setattr(projection, "project_restore_closure_in_tx", real_project)
        loop = asyncio.get_running_loop()
        terminal = observed.get("terminal")
        if terminal is not None:
            if phase == "projection":
                # Baseline also retains this exact original even without a
                # quarantine slot. Never discover cleanup solely from that slot.
                original = observed["original"]
                await original.aclose()
                assert original.terminal_release_complete
            else:

                def close_on_creator():
                    assert get_ident() == observed["worker"]
                    terminal.close_once()

                await loop.run_in_executor(factory._executor, close_on_creator)
            assert terminal.complete
        await loop.run_in_executor(factory._executor, engine.dispose)
        holder = observed.get("holder")
        if holder is not None and _holder_for(factory) is holder:
            # Fixed quarantine and baseline's prematurely escaped projection
            # both retain the installation context. Ordinary baseline publisher
            # failure already retired it, so do not exit that context twice.
            holder.context.__exit__(None, None, None)
        if factory.terminal_cleanup_quarantined:
            factory._executor.shutdown(wait=True, cancel_futures=False)
            assert holder.retained
        else:
            # Reached only after exact-original physical cleanup released any
            # baseline projection lock; never wait behind an unresolved original.
            await factory.aclose()
    assert factory.terminal_cleanup_quarantined
    assert connection_module._registry_snapshot(target) is None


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
        assert _holder_for(factory) is None
        assert not any(
            state.keepalive is not None and state.keepalive.factory is factory
            for state in reconciliation._RESTORE_STATES
        )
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
        task.cancel("first projection cancellation")
        await asyncio.sleep(0)
        task.cancel("later projection cancellation")
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(target).locked(),
        ):
            raise AssertionError("ownership lease released before real projection terminal")
        assert not task.done()
        release.set()
        with pytest.raises(asyncio.CancelledError) as caught:
            await task
        assert caught.value.args == ("first projection cancellation",)
        assert projection.restore_requires_reconciliation(caught.value)
        assert catalog.failed_writes == 0
        assert not factory.terminal_cleanup_quarantined
        assert managed._read_sqlcipher_probe(target) == ("restored",)
        _assert_fenced(target)
    finally:
        release.set()
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_persistent_close_quarantines_exact_original_and_prevents_catalog_deadlock(
    tmp_path, monkeypatch
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)
    native_close = Connection.close
    captured: dict[str, object] = {}
    attempts = 0
    failure = RuntimeError("synthetic native close failure")
    actual_project = projection.project_restore_closure_in_tx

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
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(target).locked(),
        ):
            raise AssertionError("quarantined lease was released")
        await _assert_factory_denied(factory)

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
        monkeypatch.setattr(Connection, "close", native_close)
        if retained is None:
            retained = next(
                (item for item in projection._QUARANTINED_PROJECTIONS if item.factory is factory),
                None,
            )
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


@pytest.mark.asyncio
@pytest.mark.parametrize("revision", sorted(projection._KNOWN_LEGACY_OWNERSHIP_HEADS))
async def test_known_old_schema_stays_old_and_externally_closed(tmp_path, revision):
    target = tmp_path.resolve() / "old.db"
    _migrate(target, managed.SQLCIPHER_DB_KEY, revision)
    engine = create_sqlcipher_engine(target, managed.SQLCIPHER_DB_KEY)
    factory = AsyncUnitOfWorkFactory(engine)

    async def already_published(completion, publisher_lease):
        completion.mark_completed()
        return "negative-only"

    try:
        assert (
            await projection.run_fenced_restore(
                database=target,
                factory=factory,
                operation_id=uuid4(),
                publish=already_published,
            )
            == "negative-only"
        )
        async with factory() as uow:
            head, count = await uow.run_sync(
                lambda tx: (
                    tx.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one(),
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM sqlite_master WHERE name='installation_ownership'"
                    ).scalar_one(),
                )
            )
        assert head == revision
        assert count == 0
        _assert_fenced(target)
    finally:
        await factory.aclose()
        engine.dispose()


def test_legacy_head_set_is_the_frozen_packaged_history():
    assert (
        frozenset(
            {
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
            }
        )
        == projection._KNOWN_LEGACY_OWNERSHIP_HEADS
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "corruption",
    [
        "zero_rows",
        "two_rows",
        "unknown_head",
        "oversized_head",
        "blob_head",
        "versionless",
        "version_view",
        "ownership_view",
        "unknown_feature_head",
        "feature_two_rows",
        "feature_orphan",
        "feature_unknown_table",
        "feature_view",
    ],
)
async def test_malformed_legacy_metadata_is_rejected_under_permanent_fence(tmp_path, corruption):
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
            database.execute("CREATE TABLE alembic_version_experimental_search(version_num TEXT)")
            database.execute(
                "INSERT INTO alembic_version_experimental_search VALUES (?)",
                (
                    "search_9999_unknown"
                    if corruption == "unknown_feature_head"
                    else "search_0001_experimental_search",
                ),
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

    async def already_published(completion, publisher_lease):
        completion.mark_completed()
        return "must-not-return"

    try:
        with pytest.raises(PermissionError, match="ownership_legacy_schema_invalid") as caught:
            await projection.run_fenced_restore(
                database=target,
                factory=factory,
                operation_id=uuid4(),
                publish=already_published,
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
async def test_restore_never_returns_success_for_terminal_but_noncommitted_projection(
    tmp_path, monkeypatch
):
    service, restore, catalog, factory, engine, target = await _managed_pipeline(tmp_path)

    async def rollback_instead(original):
        await original.rollback()

    monkeypatch.setattr(AsyncUnitOfWork, "commit", rollback_instead)
    try:
        with pytest.raises(
            RuntimeError, match="restore_projection_commit_not_acknowledged"
        ) as caught:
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
@pytest.mark.parametrize("observer_raises", [False, True])
async def test_managed_native_close_pending_preserves_published_files(
    tmp_path, monkeypatch, observer_raises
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
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(target).locked(),
        ):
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
            item = {
                "native": native,
                "guard": guard,
                "worker": get_ident(),
                "wrapper": None,
            }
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
        self.monkeypatch.setattr(
            QualifiedSQLCipherConnection, "_close_sqlcipher_base", self.real_close
        )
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
    tmp_path, monkeypatch, phase, mode, registration_fails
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
            assert terminal._rejected_native is native
            assert terminal._rejected_guard is guard
            assert terminal._pending_initialization is None
            assert fault.close_attempts == []
        assert not guard.reservation.released and not guard._closed
        assert reconciliation.restore_requires_reconciliation(error)
        assert catalog.failed_writes == 0
        await _assert_factory_denied(factory)
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(target).locked(),
        ):
            raise AssertionError("unresolved original released installation admission")
    finally:
        fault.restore_methods()
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(factory._executor, fault.cleanup_on_creator)
        holder = _holder_for(factory)
        if fault.items:
            if (
                phase == "projection"
                and mode == "rejected"
                and holder is not None
                and holder.projection_original is not None
            ):
                await holder.projection_original.aclose()
                assert holder.projection_original.terminal_release_complete
            elif (
                phase == "publisher"
                and mode == "rejected"
                and holder is not None
                and holder.invocation is not None
                and holder.invocation.pending is not None
            ):
                await loop.run_in_executor(factory._executor, holder.invocation.pending.close_once)
                assert holder.invocation.pending.complete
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
async def test_projection_snapshot_failure_retains_original_before_allocation(
    tmp_path, monkeypatch
):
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
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(target).locked(),
        ):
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
    tmp_path, monkeypatch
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
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(target).locked(),
        ):
            raise AssertionError("cancellation released live worker lease")
        release.set()
        with pytest.raises(asyncio.CancelledError) as caught:
            await task
        assert caught.value.args == ("first publisher cancellation",)
        assert invocation.lease.reconciliation.error is caught.value
        assert reconciliation.restore_requires_reconciliation(caught.value)
        assert invocation.finished and invocation.original.complete
        assert not factory.terminal_cleanup_quarantined
        assert catalog.failed_writes == 0
        _assert_fenced(target)
    finally:
        release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_publisher_rejects_fabricated_active_unfailed_and_completed_originals(
    tmp_path,
):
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
        assert (
            await projection.run_fenced_restore(
                database=target,
                factory=factory,
                operation_id=uuid4(),
                publish=publish,
            )
            == "published"
        )
        assert seen["invocation"].pending is None
        assert not factory.terminal_cleanup_quarantined
        assert _holder_for(factory) is None
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_kind", ["registration", "marker"])
async def test_negative_classification_registration_and_snapshot_fail_safely(
    tmp_path, monkeypatch, failure_kind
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
                    database=target,
                    factory=factory,
                    operation_id=uuid4(),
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
