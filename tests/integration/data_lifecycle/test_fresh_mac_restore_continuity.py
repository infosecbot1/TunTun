from __future__ import annotations

import asyncio
from contextlib import suppress
from datetime import UTC, datetime
from threading import get_ident
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from sqlalchemy import Engine
from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
from tuntun_core.adapters.sqlcipher import fresh_mac_restore as boundary_module
from tuntun_core.adapters.sqlcipher import restore_ownership as projection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.connection import QualifiedSQLCipherConnection, open_sqlcipher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.fresh_mac_restore import SqlCipherFreshMacRestoreBoundary
from tuntun_core.adapters.sqlcipher.installation_ownership import seed_genesis_in_tx
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.deploy import installation_ownership, ownership_store
from tuntun_core.deploy.ownership_store import OwnershipStore
from tuntun_core.services.data_lifecycle import recovery as recovery_module
from tuntun_core.services.data_lifecycle.backup import age_secret_key_from_private_bytes
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupKeyBundle,
    BackupRecipient,
    BackupWriter,
)
from tuntun_core.services.data_lifecycle.recovery import (
    BackupArchiveLabelVerifier,
    BackupArchiveRecoveryReader,
    FileRecoveryLock,
    InMemoryOwnerRecoveryStateRepository,
    KeychainRecoveryStager,
    KeychainRestoreSwitcher,
    MacOSEmptyInstallDetector,
    MacOSRecoveryPresenceVerifier,
    RecoveryBootstrap,
    RecoveryIntegrityVerifier,
    RecoveryPresenceReceipt,
    RecoveryRequest,
    RestoredOwnerFactorVerifier,
    RestoredPinAndCode,
)

from tests.integration.data_lifecycle.test_fresh_mac_restore import (
    ARCHIVE_KEY,
    AUDIT_KEY,
    DB_KEY,
    RECORD_ROOT,
    _bundle,
    _crashed_restore_with_signed_journal,
    _write_sqlcipher_fixture,
)
from tests.integration.data_lifecycle.test_restore_ownership_projection import (
    _assert_factory_denied,
    _holder_for,
    _snapshot_restore_paths,
)
from tests.integration.storage.test_installation_ownership import fixture_intent


@pytest.fixture(autouse=True)
def _no_installed_authority(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("installed ownership/signing is forbidden")

    monkeypatch.setattr(installation_ownership, "installed_ownership_context", forbidden)
    monkeypatch.setattr(ownership_store, "sign_record", forbidden)
    monkeypatch.setattr(ownership_store.MacOSLocalPresenceSigner, "sign", forbidden)


def _capture_scope(monkeypatch):
    observed = {}
    real_create = boundary_module.create_sqlcipher_engine
    real_close = AsyncUnitOfWorkFactory.aclose
    real_dispose = Engine.dispose

    def create(database, key):
        engine = real_create(database, key)
        observed["engine"] = engine
        return engine

    def factory(engine):
        instance = AsyncUnitOfWorkFactory(engine)
        observed["factory"] = instance
        return instance

    async def close(instance):
        if instance is observed.get("factory"):
            holder = _holder_for(instance)
            assert holder is not None
            assert holder.projection_original.terminal_release_complete
            assert holder.projection_original.transaction_outcome.exit_complete
            assert holder.projection_original.transaction_outcome.state == "committed"
            holder.ownership.require_fenced()
            observed["holder"] = holder
            observed["close"] = True
        await real_close(instance)

    def dispose(engine, *args, **kwargs):
        if engine is observed.get("engine"):
            assert observed["close"]
            assert _holder_for(observed["factory"]) is observed["holder"]
            observed["dispose"] = True
        return real_dispose(engine, *args, **kwargs)

    monkeypatch.setattr(boundary_module, "create_sqlcipher_engine", create)
    monkeypatch.setattr(boundary_module, "AsyncUnitOfWorkFactory", factory)
    monkeypatch.setattr(AsyncUnitOfWorkFactory, "aclose", close)
    monkeypatch.setattr(Engine, "dispose", dispose)
    return observed


async def _pipeline(tmp_path, *, source_state="unavailable"):
    source = tmp_path / "source.sqlcipher"
    upgrade_encrypted(source, DB_KEY, backup=None)
    _write_sqlcipher_fixture(source)
    engine = create_sqlcipher_engine(source, DB_KEY)
    try:
        with UnitOfWork(engine) as tx:
            if source_state == "eligible":
                seed_genesis_in_tx(tx, fixture_intent())
                tx.commit()
        with engine.connect() as tx:
            assert (
                tx.exec_driver_sql("SELECT state FROM installation_ownership").scalar_one()
                == source_state
            )
    finally:
        engine.dispose()
    private = x25519.X25519PrivateKey.from_private_bytes(bytes(range(32)))
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    archive = tmp_path / "fresh.ttbk"
    manifest = BackupWriter(archive).write(
        source,
        (BackupRecipient.x25519("owner-recovery", "owner-recovery", public),),
        BackupKeyBundle(archive_key=ARCHIVE_KEY, recovery_bundle=_bundle()),
    )
    label = f"backup-{uuid4().hex[:12]}-{manifest.archive_id[:12]}-{manifest.manifest_sha256[:12]}"
    provider = InMemorySecretProvider()
    states = InMemoryOwnerRecoveryStateRepository()
    target = tmp_path / "fresh" / "database.sqlcipher"
    inventory = target.parent / "inventory.json"
    lock = FileRecoveryLock(target.parent / "recovery.lock")
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    bootstrap = RecoveryBootstrap(
        install=MacOSEmptyInstallDetector(secret_provider=provider, database_path=target),
        presence_verifier=MacOSRecoveryPresenceVerifier(
            system_name="Darwin",
            ssh_environ={},
            console_user="owner",
            filevault_status="FileVault is On.",
            os_authenticated=True,
        ),
        archive_labels=BackupArchiveLabelVerifier(),
        reader=BackupArchiveRecoveryReader(quarantine_dir=tmp_path / "quarantine"),
        stager=KeychainRecoveryStager(secret_provider=provider, staging_inventory_path=inventory),
        integrity=RecoveryIntegrityVerifier(
            database_opener=open_sqlcipher,
            engine_factory=create_sqlcipher_engine,
            clock=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        ),
        factor_verifier=RestoredOwnerFactorVerifier(
            database_opener=open_sqlcipher, clock=lambda: datetime(2026, 1, 1, tzinfo=UTC)
        ),
        switcher=switcher,
        state_recorder=states,
        recovery_lock=lock,
    )
    staged = await bootstrap.stage(
        RecoveryRequest(
            archive=archive,
            exact_label=label,
            recovery_private_key=age_secret_key_from_private_bytes(bytes(range(32))),
            presence=RecoveryPresenceReceipt(local_console=True, filevault=True, os_auth=True),
        )
    )
    return staged, switcher, provider, states, target, inventory, lock


def _factor():
    return RestoredPinAndCode(pin="000000", recovery_code="unused-code-1")


def _assert_keys(provider):
    for name, value in (
        ("database", DB_KEY),
        ("audit", AUDIT_KEY),
        ("records", RECORD_ROOT),
        ("backup", b"L" * 32),
    ):
        assert provider.get(*SECRET_IDS[name]) == value
    for name in ("openai", "qwen", "edge_ca", "device_signing"):
        assert not provider.exists(*SECRET_IDS[name])


def _assert_import(provider, target):
    _assert_keys(provider)
    database = open_sqlcipher(target, DB_KEY)
    try:
        assert (
            database.execute("SELECT value FROM proof WHERE kind='db'").fetchone()[0] == "restored"
        )
        return database.execute("SELECT state,closure_id FROM installation_ownership").fetchone()
    finally:
        database.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("source_state", ["unavailable", "eligible"])
async def test_fresh_restore_fences_before_publish_and_returns_after_closure(
    tmp_path, monkeypatch, source_state
):
    staged, switcher, provider, states, target, inventory, lock = await _pipeline(
        tmp_path, source_state=source_state
    )
    scope = _capture_scope(monkeypatch)
    original = switcher._publish_database_noreplace
    seen = []

    def publish(snapshot):
        holder = _holder_for(scope["factory"])
        assert holder is not None
        seen.append(holder.ownership.require_fenced())
        return original(snapshot)

    monkeypatch.setattr(switcher, "_publish_database_noreplace", publish)
    receipt = await staged.activate(_factor())
    assert (
        receipt.database_restored
        and not receipt.provider_credentials_restored
        and not receipt.tls_credentials_restored
    )
    assert len(seen) == 1
    assert scope["close"] and scope["dispose"]
    assert scope["factory"]._closed
    assert _holder_for(scope["factory"]) is None
    assert _assert_import(provider, target) == ("closed_restore", seen[0].first_operation_id)
    assert not switcher._journal_path.exists() and not inventory.exists()
    assert states.records[-1].phase == "activated"
    lock.acquire().release()
    with OwnershipStore(target).locked() as store:
        assert store.require_fenced() == seen[0]
        with pytest.raises(PermissionError, match="ownership_closed"):
            store.require_open()


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel", [False, True])
async def test_fresh_completed_import_survives_projection_failure(tmp_path, monkeypatch, cancel):
    staged, switcher, provider, states, target, inventory, lock = await _pipeline(tmp_path)
    primary = RuntimeError("projection failure")
    rollbacks = []

    def fail(tx, **kwargs):
        assert not switcher._journal_path.exists()
        assert tx.exec_driver_sql("SELECT value FROM proof").scalar_one() == "restored"
        raise primary

    async def rollback(temp):
        rollbacks.append(temp)

    if cancel:
        real_run = AsyncUnitOfWork.run_sync
        entered = asyncio.Event()
        release = asyncio.Event()
        cancellations = []

        async def cancel_projection(original, operation):
            await real_run(original, operation)
            assert not switcher._journal_path.exists()
            entered.set()
            try:
                await asyncio.wait_for(release.wait(), timeout=10)
            except asyncio.CancelledError as error:
                cancellations.append(error)
                raise

        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", cancel_projection)
    else:
        monkeypatch.setattr(projection, "project_restore_closure_in_tx", fail)
    monkeypatch.setattr(switcher, "rollback_temp_keys_and_data", rollback)
    if cancel:
        task = asyncio.create_task(staged.activate(_factor()))
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            task.cancel()
            with pytest.raises(asyncio.CancelledError) as caught:
                await task
            assert len(cancellations) == 1
            primary = cancellations[0]
        finally:
            release.set()
            if not task.done():
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
    else:
        with pytest.raises(BaseException) as caught:
            await staged.activate(_factor())
    assert caught.value is primary
    assert not rollbacks
    assert states.records[-1].phase == "restore_closure_pending"
    assert _assert_import(provider, target)[0] == "unavailable"
    assert not inventory.exists()
    lock.acquire().release()


@pytest.mark.asyncio
@pytest.mark.parametrize("secondary", ["state", "inventory", "recovery_release"])
async def test_fresh_pending_cleanup_preserves_primary(tmp_path, monkeypatch, secondary):
    staged, switcher, provider, states, target, inventory, lock = await _pipeline(tmp_path)
    primary = RuntimeError("projection primary")
    primary.__notes__ = ()
    cleanup = RuntimeError("secondary cleanup")
    observed = []
    real_delete = recovery_module._delete_staging_inventory_for_temp
    real_release = staged._recovery_lock_lease.release
    real_record = states.record

    def fail(tx, **kwargs):
        assert not switcher._journal_path.exists()
        raise primary

    async def record(state):
        observed.append(state.phase)
        if secondary == "state" and state.phase == "restore_closure_pending":
            raise cleanup
        await real_record(state)

    def delete(temp):
        observed.append("inventory")
        real_delete(temp)
        if secondary == "inventory":
            raise cleanup

    def release():
        observed.append("release")
        real_release()
        if secondary == "recovery_release":
            raise cleanup

    async def rollback(temp):
        observed.append("rollback")

    monkeypatch.setattr(projection, "project_restore_closure_in_tx", fail)
    monkeypatch.setattr(states, "record", record)
    monkeypatch.setattr(recovery_module, "_delete_staging_inventory_for_temp", delete)
    monkeypatch.setattr(staged._recovery_lock_lease, "release", release)
    monkeypatch.setattr(switcher, "rollback_temp_keys_and_data", rollback)
    with pytest.raises(BaseException) as caught:
        await staged.activate(_factor())
    assert caught.value is primary
    assert primary.__notes__ == ()
    assert observed == ["restore_closure_pending", "inventory", "release"]
    _assert_import(provider, target)
    assert not inventory.exists()
    lock.acquire().release()


@pytest.mark.asyncio
async def test_fresh_valid_receipt_state_failure_is_not_rollback(tmp_path, monkeypatch):
    staged, switcher, provider, states, target, inventory, lock = await _pipeline(tmp_path)
    primary = RuntimeError("activated state unavailable")
    phases = []
    real_record = states.record

    async def record(state):
        phases.append(state.phase)
        if state.phase == "activated":
            raise primary
        await real_record(state)

    async def rollback(temp):
        phases.append("rollback")

    monkeypatch.setattr(states, "record", record)
    monkeypatch.setattr(switcher, "rollback_temp_keys_and_data", rollback)
    with pytest.raises(RuntimeError) as caught:
        await staged.activate(_factor())
    assert caught.value is primary
    assert phases == ["activated", "restore_closure_pending"]
    assert _assert_import(provider, target)[0] == "closed_restore"
    assert not inventory.exists()
    lock.acquire().release()


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["factory_close", "engine_dispose", "constructor"])
async def test_fresh_scope_cleanup_preserves_first_error(tmp_path, monkeypatch, phase):
    staged, switcher, provider, states, target, inventory, lock = await _pipeline(tmp_path)
    primary = RuntimeError("first scope failure")
    primary.__notes__ = ()
    secondary = RuntimeError("second scope failure")
    observed = []
    real_create = boundary_module.create_sqlcipher_engine
    real_close = AsyncUnitOfWorkFactory.aclose
    real_dispose = Engine.dispose
    owned = {}

    def create(database, key):
        engine = real_create(database, key)
        owned["engine"] = engine
        return engine

    def constructor(engine):
        assert engine is owned["engine"]
        observed.append("constructor")
        raise primary

    async def close(factory):
        if factory._engine is owned.get("engine"):
            assert not switcher._journal_path.exists()
            observed.append("close")
            await real_close(factory)
            if phase == "factory_close":
                raise primary
        else:
            await real_close(factory)

    def dispose(engine, *args, **kwargs):
        result = real_dispose(engine, *args, **kwargs)
        if engine is owned.get("engine"):
            observed.append("dispose")
            raise primary if phase == "engine_dispose" else secondary
        return result

    monkeypatch.setattr(boundary_module, "create_sqlcipher_engine", create)
    monkeypatch.setattr(AsyncUnitOfWorkFactory, "aclose", close)
    monkeypatch.setattr(Engine, "dispose", dispose)
    if phase == "constructor":
        monkeypatch.setattr(boundary_module, "AsyncUnitOfWorkFactory", constructor)
    with pytest.raises(RuntimeError) as caught:
        await staged.activate(_factor())
    assert caught.value is primary
    assert primary.__notes__ == ()
    if phase == "constructor":
        assert observed == ["constructor", "dispose"]
        assert not target.exists()
        assert not (OwnershipStore(target).root / "closed.json").exists()
        assert states.records[-1].phase == "rolled_back"
    else:
        assert observed == ["close", "dispose"]
        assert states.records[-1].phase == "restore_closure_pending"
        assert _assert_import(provider, target)[0] == "closed_restore"
    assert not inventory.exists()
    lock.acquire().release()


@pytest.mark.asyncio
async def test_fresh_projection_quarantine_retains_exact_original(tmp_path, monkeypatch):
    staged, switcher, provider, states, target, inventory, lock = await _pipeline(tmp_path)
    primary = RuntimeError("projection primary")
    primary.__notes__ = ()
    secondary = RuntimeError("distinct native close failure")
    observed = {}
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    real_project = projection.project_restore_closure_in_tx
    real_factory = boundary_module.AsyncUnitOfWorkFactory
    real_dispose = Engine.dispose
    disposed = []
    real_rollback = switcher.rollback_temp_keys_and_data

    async def rollback(temp):
        observed["rollback"] = True
        await real_rollback(temp)

    def factory(engine):
        instance = real_factory(engine)
        observed["factory"] = instance
        observed["engine"] = engine
        return instance

    def project(tx, **kwargs):
        assert not switcher._journal_path.exists()
        holder = _holder_for(observed["factory"])
        observed["holder"] = holder
        observed["original"] = holder.projection_original
        observed["terminal"] = tx._native_terminal
        observed["native"] = tx.connection.connection.driver_connection
        observed["worker"] = get_ident()
        assert tx.exec_driver_sql("SELECT value FROM proof").scalar_one() == "restored"
        raise primary

    def close(native):
        if native is observed.get("native"):
            assert get_ident() == observed["worker"]
            observed.setdefault("snapshot", _snapshot_restore_paths(target))
            raise secondary
        return real_close(native)

    def dispose(engine, *args, **kwargs):
        if engine is observed.get("engine"):
            disposed.append(engine)
        return real_dispose(engine, *args, **kwargs)

    monkeypatch.setattr(boundary_module, "AsyncUnitOfWorkFactory", factory)
    monkeypatch.setattr(projection, "project_restore_closure_in_tx", project)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", close)
    monkeypatch.setattr(Engine, "dispose", dispose)
    monkeypatch.setattr(switcher, "rollback_temp_keys_and_data", rollback)
    try:
        with pytest.raises(RuntimeError) as caught:
            await staged.activate(_factor())
        assert caught.value is primary
        assert primary.__notes__ == ()
        factory = observed["factory"]
        holder = observed["holder"]
        original = observed["original"]
        terminal = observed["terminal"]
        assert _holder_for(factory) is holder
        assert holder.projection_original is original
        assert factory._terminal_quarantine_original is original
        assert original._sync._native_terminal is terminal
        assert terminal.native is observed["native"] and terminal.thread == observed["worker"]
        assert holder.retained and factory.terminal_cleanup_quarantined
        assert factory._transaction_lock.locked() and not original.terminal_release_complete
        assert not disposed
        assert "rollback" not in observed
        _assert_keys(provider)
        assert _snapshot_restore_paths(target) == observed["snapshot"]
        assert states.records[-1].phase == "restore_closure_pending"
        assert not inventory.exists()
        lock.acquire().release()
        with (
            pytest.raises(PermissionError, match="ownership_busy"),
            OwnershipStore(target).locked(),
        ):
            raise AssertionError("retained installation admission escaped")
        await _assert_factory_denied(factory)
        assert not disposed
        assert _snapshot_restore_paths(target) == observed["snapshot"]
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        monkeypatch.setattr(projection, "project_restore_closure_in_tx", real_project)
        if "original" in observed:
            await observed["original"].aclose()
            assert observed["original"].terminal_release_complete
            assert observed["terminal"].complete
        if "factory" in observed:
            factory = observed["factory"]
            await asyncio.get_running_loop().run_in_executor(
                factory._executor, observed["engine"].dispose
            )
            if "holder" in observed:
                observed["holder"].context.__exit__(None, None, None)
            if factory.terminal_cleanup_quarantined:
                factory._executor.shutdown(wait=True, cancel_futures=False)
            else:
                await factory.aclose()


@pytest.mark.asyncio
async def test_fresh_replay_fence_failure_preserves_owned_state(tmp_path, monkeypatch):
    provider, target, journal = await _crashed_restore_with_signed_journal(tmp_path)
    switcher = KeychainRestoreSwitcher(
        secret_provider=provider,
        database_path=target,
        journal_path=journal,
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
    )
    snapshot = (target.read_bytes(), journal.read_bytes(), dict(provider._values))
    primary = RuntimeError("fence failed")
    callbacks = []

    def fail(store, reason, operation_id):
        raise primary

    async def rollback():
        callbacks.append(True)

    monkeypatch.setattr(ownership_store.LockedOwnershipStore, "fence", fail)
    monkeypatch.setattr(switcher, "_rollback_incomplete_restore_locked", rollback)
    with pytest.raises(RuntimeError) as caught:
        await switcher.rollback_incomplete_restore()
    assert caught.value is primary and not callbacks
    assert (target.read_bytes(), journal.read_bytes(), dict(provider._values)) == snapshot


@pytest.mark.asyncio
async def test_fresh_replay_preserves_marker_and_foreign_state(tmp_path):
    provider, target, journal = await _crashed_restore_with_signed_journal(tmp_path)
    switcher = KeychainRestoreSwitcher(
        secret_provider=provider,
        database_path=target,
        journal_path=journal,
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
    )
    marker = OwnershipStore(target).root / "closed.json"
    marker_bytes = marker.read_bytes()
    signed = journal.read_bytes()
    secrets = dict(provider._values)
    journal.write_bytes(b'{"phase":"prepared"}')
    with pytest.raises(PermissionError):
        await switcher.rollback_incomplete_restore()
    assert target.exists() and dict(provider._values) == secrets
    assert marker.read_bytes() == marker_bytes
    journal.write_bytes(signed)
    owned = target.with_name("fixture-owned-original.sqlcipher")
    target.rename(owned)
    target.write_bytes(b"foreign database")
    target.chmod(0o600)
    await switcher.rollback_incomplete_restore()
    assert target.read_bytes() == b"foreign database"
    assert dict(provider._values) == secrets
    assert marker.read_bytes() == marker_bytes
    target.unlink()
    owned.rename(target)
    await switcher.rollback_incomplete_restore()
    await switcher.rollback_incomplete_restore()
    assert not target.exists() and not journal.exists()
    assert marker.read_bytes() == marker_bytes
    with (
        OwnershipStore(target).locked() as store,
        pytest.raises(PermissionError, match="ownership_closed"),
    ):
        store.require_open()


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["inventory", "recovery_release"])
async def test_fresh_completed_receipt_cleanup_failure_returns_no_success(
    tmp_path, monkeypatch, phase
):
    staged, switcher, provider, states, target, inventory, lock = await _pipeline(tmp_path)
    primary = RuntimeError("final cleanup failed")
    primary.__notes__ = ()
    observed = []
    real_delete = recovery_module._delete_staging_inventory_for_temp
    real_release = staged._recovery_lock_lease.release

    def delete(temp):
        observed.append("inventory")
        real_delete(temp)
        if phase == "inventory":
            raise primary

    def release():
        observed.append("release")
        real_release()
        if phase == "recovery_release":
            raise primary

    async def rollback(temp):
        observed.append("rollback")

    monkeypatch.setattr(recovery_module, "_delete_staging_inventory_for_temp", delete)
    monkeypatch.setattr(staged._recovery_lock_lease, "release", release)
    monkeypatch.setattr(switcher, "rollback_temp_keys_and_data", rollback)
    with pytest.raises(RuntimeError) as caught:
        await staged.activate(_factor())
    assert caught.value is primary
    assert observed == ["inventory", "release"]
    assert states.records[-1].phase == "restore_closure_pending"
    assert _assert_import(provider, target)[0] == "closed_restore"
    assert not inventory.exists()
    lock.acquire().release()


@pytest.mark.asyncio
@pytest.mark.parametrize("body_fails,release_fails", [(False, False), (False, True), (True, True)])
async def test_fresh_abort_inventory_failure_releases_recovery_lock(
    tmp_path, monkeypatch, body_fails, release_fails
):
    staged, switcher, provider, states, target, inventory, lock = await _pipeline(tmp_path)
    inventory_error = OSError("inventory unlink denied before deletion")
    body_error = RuntimeError("abort body failed after staged rollback")
    primary = body_error if body_fails else inventory_error
    primary.__notes__ = ()
    release_error = RuntimeError("distinct recovery release diagnostic")
    observed = []
    real_delete = recovery_module._delete_staging_inventory_for_temp
    real_release = staged._recovery_lock_lease.release
    real_rollback = recovery_module._rollback_preserving

    def fail_delete(temp):
        assert temp is staged._temp
        assert inventory.exists()
        observed.append("inventory")
        raise inventory_error

    def release():
        observed.append("release")
        real_release()
        if release_fails:
            raise release_error

    async def rollback(**kwargs):
        await real_rollback(**kwargs)
        if body_fails:
            raise body_error

    monkeypatch.setattr(recovery_module, "_delete_staging_inventory_for_temp", fail_delete)
    monkeypatch.setattr(staged._recovery_lock_lease, "release", release)
    monkeypatch.setattr(recovery_module, "_rollback_preserving", rollback)
    try:
        with pytest.raises(BaseException) as caught:
            await staged.abort()
        assert caught.value is primary
        assert primary.__notes__ == ()
        assert observed == ["inventory", "release"]
        assert staged._closed
        # Keep the staged object alive: release must not depend on its destructor.
        lock.acquire().release()
        assert inventory.exists()
        assert not target.exists() and not switcher._journal_path.exists()
        assert states.records[-1].phase == "rolled_back"
        assert states.records[-1].primary_error == "restore_stage_aborted"
        assert not provider._values
        # An already closed abort retains the existing single-release behavior.
        monkeypatch.setattr(recovery_module, "_delete_staging_inventory_for_temp", real_delete)
        await staged.abort()
        assert observed == ["inventory", "release"]
        assert not inventory.exists()
    finally:
        # Physical fixture cleanup also runs on the defective baseline.
        real_release()
        real_delete(staged._temp)
