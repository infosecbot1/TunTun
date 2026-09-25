from __future__ import annotations

import asyncio
import hashlib
import importlib
import os
import stat
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    BackupActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher import data_lifecycle as sql_data_lifecycle_module
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    SqlBackupRestoreSwitcher,
    SqlManagedBackupCatalog,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.data_lifecycle.backup import (
    BackupCreateCommand,
    BackupExternalActionProvider,
    BackupLifecycleActionCommandMapper,
    BackupRecoveryRecipientCommand,
    BackupRestoreCommand,
    BackupRestoreReceipt,
    BackupService,
    BackupVerifyCommand,
    InMemoryManagedBackupCatalog,
    OneTimePrivateRecoveryKeyView,
    backup_create_parameters,
    backup_recovery_key_create_parameters,
    backup_restore_parameters,
    backup_verify_parameters,
    recovery_private_key_to_identity,
)
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupIdentity,
    BackupKeyBundle,
    BackupKeyMaterial,
    BackupManifest,
    BackupReader,
    BackupRecipient,
    RecoveryKeyBundle,
    VerifiedBackup,
)

NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
PARAMETER_ROOT = b"C" * 32
PARAMETER_KEY_ID = "backup-params-v1"
SQLCIPHER_DB_KEY = b"D" * 32
AUDIT_CHAIN_KEY = b"H" * 32
AUDIT_PAYLOAD_KEY = b"I" * 32
RECORD_ROOT_KEY = b"R" * 32
PROFILE_ROOT_KEY = b"P" * 32


@pytest.fixture(autouse=True)
def _file_mechanics_restore_projection(monkeypatch):
    from tuntun_core.adapters.sqlcipher import restore_ownership

    monkeypatch.setattr(restore_ownership, "project_restore_closure_in_tx", lambda tx, **kw: False)


class _PresenceVerifier:
    async def verify_and_consume(
        self,
        presence_receipt: object,
        *,
        binding: ActionBinding,
        purpose: str,
        physical_non_ssh: bool,
        max_age_seconds: int,
    ) -> None:
        assert presence_receipt == "signed-local-presence"
        assert binding.action_name == "backup.recovery_key.create"
        assert purpose == "backup_recovery_key_create"
        assert physical_non_ssh is True
        assert max_age_seconds == 60


class _Recipients:
    def __init__(self) -> None:
        self._records: dict[str, bytes] = {}

    async def store_public_recovery_recipient(
        self,
        *,
        recipient_key_id: str,
        public_key: bytes,
    ) -> str:
        self._records[recipient_key_id] = public_key
        return recipient_key_id

    async def active_recipients(self) -> tuple[BackupRecipient, ...]:
        return tuple(
            BackupRecipient.x25519(recipient_id, recipient_id, public_key)
            for recipient_id, public_key in sorted(self._records.items())
        )


class _Database:
    def __init__(self, snapshot: Path) -> None:
        self.snapshot = snapshot
        self.reads = 0

    async def verified_online_backup_after_checkpoint(self) -> Path:
        self.reads += 1
        return self.snapshot


class _Keys:
    def __init__(self) -> None:
        self.local_slot_key = b"L" * 32
        self.archive_key = b"A" * 32
        self.sqlcipher_db_key = SQLCIPHER_DB_KEY
        self.audit_keys = (AUDIT_CHAIN_KEY, AUDIT_PAYLOAD_KEY)
        self.record_roots = (RECORD_ROOT_KEY, PROFILE_ROOT_KEY)
        self.bundle_reads = 0
        self.identity_reads = 0
        self.provider_tls_passkey_private = (
            b"provider-api-secret",
            b"tls-private-key",
            b"passkey-private-key",
            b"recovery-private-key",
        )

    async def required_recovery_bundle_without_provider_tls_passkey_private(
        self,
    ) -> BackupKeyBundle:
        self.bundle_reads += 1
        return BackupKeyBundle(
            local_slot_key=self.local_slot_key,
            archive_key=self.archive_key,
            recovery_bundle=_recovery_bundle(self.archive_key),
        )

    async def local_identity(self) -> BackupIdentity:
        self.identity_reads += 1
        return BackupIdentity.local_slot("local-slot", "local-slot-v1", self.local_slot_key)

    def debug_secret_storage(self) -> bytes:
        return b"".join((self.local_slot_key, *self.provider_tls_passkey_private))


class _Switcher:
    def __init__(self) -> None:
        self.backup_id: UUID | None = None
        self.provider_credentials_restored = False
        self.tls_credentials_restored = False
        self.fail_with: BaseException | None = None
        self.restored_paths: list[Path] = []

    async def atomic_restore(self, backup_id: UUID, verified) -> BackupRestoreReceipt:
        self.restored_paths.append(verified.path)
        if self.fail_with is not None:
            raise self.fail_with
        if self.backup_id is None:
            self.backup_id = backup_id
        if self.backup_id != backup_id:
            raise AssertionError("test switcher backup id mismatch")
        return BackupRestoreReceipt(
            backup_id=backup_id,
            manifest_sha256=verified.manifest.manifest_sha256,
            verified=verified,
            provider_credentials_restored=self.provider_credentials_restored,
            tls_credentials_restored=self.tls_credentials_restored,
        )


def _commit(parameters: dict[str, object]):
    return commit_private(
        PARAMETER_ROOT,
        PARAMETER_KEY_ID,
        "action.parameters",
        canonical_mapping_bytes(parameters),
    )


def _key_material(name: str, key_id: str, root_key: bytes) -> BackupKeyMaterial:
    return BackupKeyMaterial(name=name, key_id=key_id, root_key=root_key)


def _recovery_bundle(archive_key: bytes) -> RecoveryKeyBundle:
    return RecoveryKeyBundle(
        sqlcipher_db_key=_key_material("sqlcipher.database", "database-root-v1", SQLCIPHER_DB_KEY),
        audit_hmac_keys=(
            _key_material("audit.chain", "audit-chain-v1", AUDIT_CHAIN_KEY),
            _key_material("audit.payload", "audit-payload-v1", AUDIT_PAYLOAD_KEY),
        ),
        record_encryption_roots=(
            _key_material("records", "records-root-v1", RECORD_ROOT_KEY),
            _key_material("identity.profile", "profile-root-v1", PROFILE_ROOT_KEY),
        ),
        archive_data_key=_key_material("backup.archive", "archive-data-v1", archive_key),
    )


def _write_sqlcipher_probe(path: Path, value: str) -> None:
    database = open_sqlcipher(path, SQLCIPHER_DB_KEY)
    try:
        database.execute("CREATE TABLE IF NOT EXISTS restore_probe(value TEXT NOT NULL)")
        database.execute("DELETE FROM restore_probe")
        database.execute("INSERT INTO restore_probe(value) VALUES (?)", (value,))
        database.commit()
        database.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    finally:
        database.close()


def _read_sqlcipher_probe(path: Path) -> tuple[str, ...]:
    database = open_sqlcipher(path, SQLCIPHER_DB_KEY)
    try:
        rows = database.execute("SELECT value FROM restore_probe ORDER BY value").fetchall()
        database.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    finally:
        database.close()
    return tuple(str(row[0]) for row in rows)


def _verified_sqlcipher_backup(path: Path) -> VerifiedBackup:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    identity = path.stat()
    return VerifiedBackup(
        manifest=BackupManifest(
            archive_id="a" * 32,
            manifest_sha256=digest,
            plaintext_sha256=digest,
            total_plaintext_bytes=len(raw),
            chunk_count=1,
        ),
        path=path,
        device=identity.st_dev,
        inode=identity.st_ino,
        plaintext_bytes=len(raw),
        plaintext_sha256=digest,
    )


def _write_stale_sqlcipher_sidecars(path: Path) -> tuple[Path, Path]:
    sidecars = (Path(f"{path}-wal"), Path(f"{path}-shm"))
    snapshots: dict[Path, bytes] = {}
    database = open_sqlcipher(path, SQLCIPHER_DB_KEY)
    try:
        database.execute("PRAGMA wal_autocheckpoint=0")
        database.execute("INSERT INTO restore_probe(value) VALUES ('closed-wal-before-restore')")
        database.commit()
        snapshots = {sidecar: sidecar.read_bytes() for sidecar in sidecars}
    finally:
        database.close()
    for sidecar, content in snapshots.items():
        sidecar.write_bytes(content)
        sidecar.chmod(0o600)
    assert all(sidecar.exists() for sidecar in sidecars)
    return sidecars


def _binding(
    *,
    action_name: str,
    resource_id: UUID | None,
    actor_id: UUID,
    parameters: dict[str, object],
) -> ActionBinding:
    return ActionBinding(
        household_id=uuid4(),
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        action_name=action_name,
        resource_type="backup",
        resource_id=resource_id,
        parameter_commitment=_commit(parameters),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=actor_id,
    )


def _auth(binding: ActionBinding) -> AuthContext:
    assert binding.subject_id is not None
    return AuthContext(
        grant_id=uuid4(),
        subject_id=binding.subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=NOW,
    )


def _recovery_command(recipient_key_id: str) -> BackupRecoveryRecipientCommand:
    actor_id = uuid4()
    binding = _binding(
        action_name="backup.recovery_key.create",
        resource_id=None,
        actor_id=actor_id,
        parameters=backup_recovery_key_create_parameters(recipient_key_id=recipient_key_id),
    )
    return BackupRecoveryRecipientCommand(
        household_id=binding.household_id,
        proposal_id=binding.proposal_id,
        idempotency_key=binding.idempotency_key,
        recipient_key_id=recipient_key_id,
        binding=binding,
    )


def _create_command(tmp_path: Path, backup_id: UUID, recipient_key_id: str) -> BackupCreateCommand:
    actor_id = uuid4()
    binding = _binding(
        action_name="backup.create",
        resource_id=backup_id,
        actor_id=actor_id,
        parameters=backup_create_parameters(
            backup_id=backup_id,
            recipient_key_id=recipient_key_id,
        ),
    )
    return BackupCreateCommand(
        household_id=binding.household_id,
        proposal_id=binding.proposal_id,
        idempotency_key=binding.idempotency_key,
        backup_id=backup_id,
        recipient_key_id=recipient_key_id,
        destination=tmp_path / "managed" / "backup.ttbk",
        binding=binding,
    )


def _verify_command(backup_id: UUID, manifest_sha256: str) -> BackupVerifyCommand:
    actor_id = uuid4()
    binding = _binding(
        action_name="backup.verify",
        resource_id=backup_id,
        actor_id=actor_id,
        parameters=backup_verify_parameters(
            backup_id=backup_id,
            manifest_sha256=manifest_sha256,
        ),
    )
    return BackupVerifyCommand(
        household_id=binding.household_id,
        proposal_id=binding.proposal_id,
        idempotency_key=binding.idempotency_key,
        backup_id=backup_id,
        manifest_sha256=manifest_sha256,
        binding=binding,
    )


def _restore_command(backup_id: UUID, manifest_sha256: str) -> BackupRestoreCommand:
    actor_id = uuid4()
    binding = _binding(
        action_name="backup.restore",
        resource_id=backup_id,
        actor_id=actor_id,
        parameters=backup_restore_parameters(
            backup_id=backup_id,
            manifest_sha256=manifest_sha256,
        ),
    )
    return BackupRestoreCommand(
        household_id=binding.household_id,
        proposal_id=binding.proposal_id,
        idempotency_key=binding.idempotency_key,
        backup_id=backup_id,
        manifest_sha256=manifest_sha256,
        binding=binding,
    )


def test_backup_service_requires_activation_switcher(tmp_path: Path) -> None:
    snapshot = tmp_path / "snapshot.sqlcipher"
    snapshot.write_bytes(b"synthetic encrypted sqlcipher pages")
    snapshot.chmod(0o600)

    with pytest.raises(TypeError, match="backup restore switcher required"):
        BackupService(
            database=_Database(snapshot),
            keys=_Keys(),
            recipients=_Recipients(),
            catalog=InMemoryManagedBackupCatalog(clock=lambda: NOW),
            presence=_PresenceVerifier(),
            quarantine_dir=tmp_path / "restore-quarantine",
            binding_verifier=ActionBindingVerifier(),
            parameter_verifier=ActionParameterBindingVerifier(
                PARAMETER_ROOT,
                key_id=PARAMETER_KEY_ID,
            ),
        )


@pytest.mark.asyncio
async def test_sql_managed_backup_catalog_persists_lifecycle_and_idempotency(
    migrated_sqlcipher_engine,
    tmp_path: Path,
) -> None:
    migration = importlib.import_module("apps.core.migrations.versions.0012_managed_backups")
    with migrated_sqlcipher_engine.engine.begin() as connection:
        migration.op = Operations(MigrationContext.configure(connection))  # type: ignore[attr-defined]
        migration.upgrade()
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    catalog = SqlManagedBackupCatalog(factory, clock=lambda: NOW)
    backup_id = uuid4()
    command = _create_command(tmp_path, backup_id, "owner-recovery-v1")
    manifest = BackupManifest(
        archive_id="b" * 32,
        plaintext_sha256="c" * 64,
        manifest_sha256="e" * 64,
        chunk_count=1,
        total_plaintext_bytes=128,
    )
    path = tmp_path / "managed" / "backup.ttbk"

    await catalog.begin_create(command)
    created = await catalog.complete_create(
        command,
        manifest=manifest,
        path=path,
        confirmation_label="backup-bbbb-eeeeeeeeeeee",
    )

    restarted = SqlManagedBackupCatalog(factory, clock=lambda: NOW + timedelta(seconds=5))
    listed = await restarted.list_backups()
    assert listed == (created,)
    assert await restarted.require_backup(backup_id) == created

    replay = await restarted.begin_create(command)
    assert replay == created
    with pytest.raises(PermissionError, match="managed_backup_idempotency_conflict"):
        await restarted.begin_create(
            BackupCreateCommand(
                household_id=command.household_id,
                proposal_id=command.proposal_id,
                idempotency_key=uuid4(),
                backup_id=backup_id,
                recipient_key_id=command.recipient_key_id,
                destination=command.destination,
                binding=command.binding,
            )
        )

    verified = await restarted.mark_verified(backup_id, manifest_sha256=manifest.manifest_sha256)
    assert verified.integrity_state == "verified"
    assert verified.state == "verified"
    restore_id = uuid4()
    competing_restore_id = uuid4()
    running = await restarted.mark_restore_running(backup_id, restore_id=restore_id)
    assert running.state == "restore_running"
    assert running.restore_run_id == restore_id
    with pytest.raises(PermissionError, match="managed_backup_restore_running"):
        await restarted.mark_restore_running(backup_id, restore_id=competing_restore_id)
    with pytest.raises(PermissionError, match="managed_backup_restore_run_mismatch"):
        await restarted.mark_restored(backup_id, restore_id=competing_restore_id)
    restored = await restarted.mark_restored(backup_id, restore_id=restore_id)
    assert restored.state == "restored"
    assert restored.restore_run_id == restore_id


@pytest.mark.asyncio
async def test_sql_backup_restore_switcher_rejects_active_writer_without_replacing(
    tmp_path: Path,
) -> None:
    target = tmp_path / "live" / "app.db"
    source = tmp_path / "backup" / "app.db"
    _write_sqlcipher_probe(target, "target")
    _write_sqlcipher_probe(source, "restored")
    factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(target, SQLCIPHER_DB_KEY))
    switcher = SqlBackupRestoreSwitcher(factory, database_path=target)
    writer = open_sqlcipher(target, SQLCIPHER_DB_KEY)
    try:
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("INSERT INTO restore_probe(value) VALUES ('uncommitted-writer')")
        with pytest.raises(PermissionError, match="restore_active_sqlcipher_connections"):
            await switcher.atomic_restore(uuid4(), _verified_sqlcipher_backup(source))
    finally:
        with suppress(BaseException):
            writer.execute("ROLLBACK")
        writer.close()
        with suppress(BaseException):
            await factory.aclose()

    assert _read_sqlcipher_probe(target) == ("target",)
    assert _read_sqlcipher_probe(source) == ("restored",)


@pytest.mark.asyncio
async def test_sql_backup_restore_switcher_waits_for_active_uow_before_replacing(
    tmp_path: Path,
) -> None:
    target = tmp_path / "live" / "app.db"
    source = tmp_path / "backup" / "app.db"
    _write_sqlcipher_probe(target, "target")
    _write_sqlcipher_probe(source, "restored")
    factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(target, SQLCIPHER_DB_KEY))
    switcher = SqlBackupRestoreSwitcher(factory, database_path=target)
    restore_task: asyncio.Task[BackupRestoreReceipt] | None = None
    try:
        async with factory() as uow:

            def hold_write_transaction(tx) -> None:
                tx.exec_driver_sql("INSERT INTO restore_probe(value) VALUES ('pending-uow')")

            await uow.run_sync(hold_write_transaction)
            restore_task = asyncio.create_task(
                switcher.atomic_restore(uuid4(), _verified_sqlcipher_backup(source))
            )
            done, _ = await asyncio.wait({restore_task}, timeout=0.05)
            assert done == set()
            await uow.rollback()

        assert restore_task is not None
        await asyncio.wait_for(restore_task, timeout=20)
    finally:
        if restore_task is not None and not restore_task.done():
            restore_task.cancel()
            with suppress(BaseException):
                await restore_task
        with suppress(BaseException):
            await factory.aclose()

    assert _read_sqlcipher_probe(target) == ("restored",)


@pytest.mark.asyncio
async def test_sql_backup_restore_switcher_removes_stale_wal_sidecars_and_reopens_target(
    tmp_path: Path,
) -> None:
    target = tmp_path / "live" / "app.db"
    source = tmp_path / "backup" / "app.db"
    _write_sqlcipher_probe(target, "target")
    _write_sqlcipher_probe(source, "restored")
    sidecars = _write_stale_sqlcipher_sidecars(target)
    factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(target, SQLCIPHER_DB_KEY))
    switcher = SqlBackupRestoreSwitcher(factory, database_path=target)
    try:
        receipt = await switcher.atomic_restore(uuid4(), _verified_sqlcipher_backup(source))
    finally:
        with suppress(BaseException):
            await factory.aclose()

    assert receipt.provider_credentials_restored is False
    assert receipt.tls_credentials_restored is False
    assert all(not sidecar.exists() for sidecar in sidecars)
    assert _read_sqlcipher_probe(target) == ("restored",)


@pytest.mark.asyncio
async def test_sql_backup_restore_switcher_fsyncs_live_directory_after_publish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "live" / "app.db"
    source = tmp_path / "backup" / "app.db"
    _write_sqlcipher_probe(target, "target")
    _write_sqlcipher_probe(source, "restored")
    opened_directories: list[Path] = []
    real_open = sql_data_lifecycle_module.os.open

    def record_directory_open(
        path: str | bytes,
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        if flags & sql_data_lifecycle_module.os.O_DIRECTORY:
            opened_directories.append(Path(path))
        if dir_fd is None:
            return real_open(path, flags, mode)
        return real_open(path, flags, mode, dir_fd=dir_fd)

    monkeypatch.setattr(sql_data_lifecycle_module.os, "open", record_directory_open)
    factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(target, SQLCIPHER_DB_KEY))
    switcher = SqlBackupRestoreSwitcher(factory, database_path=target)
    try:
        await switcher.atomic_restore(uuid4(), _verified_sqlcipher_backup(source))
    finally:
        with suppress(BaseException):
            await factory.aclose()

    assert target.parent in opened_directories
    assert _read_sqlcipher_probe(target) == ("restored",)


@pytest.mark.asyncio
async def test_sql_backup_restore_switcher_rolls_back_target_when_publish_fsync_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "live" / "app.db"
    source = tmp_path / "backup" / "app.db"
    _write_sqlcipher_probe(target, "target")
    _write_sqlcipher_probe(source, "restored")
    factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(target, SQLCIPHER_DB_KEY))
    switcher = SqlBackupRestoreSwitcher(factory, database_path=target)
    real_fsync = sql_data_lifecycle_module._fsync_file_and_parent

    def fail_target_publish_fsync(path: Path) -> None:
        if path == target:
            raise RuntimeError("restore publish fsync failed")
        real_fsync(path)

    monkeypatch.setattr(
        sql_data_lifecycle_module,
        "_fsync_file_and_parent",
        fail_target_publish_fsync,
    )

    try:
        with pytest.raises(RuntimeError, match="restore publish fsync failed"):
            await switcher.atomic_restore(uuid4(), _verified_sqlcipher_backup(source))
    finally:
        with suppress(BaseException):
            await factory.aclose()

    assert _read_sqlcipher_probe(target) == ("target",)
    assert _read_sqlcipher_probe(source) == ("restored",)
    assert list(target.parent.glob(f".{target.name}.*.rollback")) == []
    assert list(target.parent.glob(f".{target.name}.*.restore")) == []


@pytest.mark.asyncio
async def test_sql_backup_restore_switcher_preserves_unowned_target_swap_on_publish_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "live" / "app.db"
    source = tmp_path / "backup" / "app.db"
    foreign = tmp_path / "foreign" / "app.db"
    _write_sqlcipher_probe(target, "target")
    _write_sqlcipher_probe(source, "restored")
    _write_sqlcipher_probe(foreign, "foreign")
    factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(target, SQLCIPHER_DB_KEY))
    switcher = SqlBackupRestoreSwitcher(factory, database_path=target)
    real_fsync = sql_data_lifecycle_module._fsync_file_and_parent

    def swap_target_after_publish(path: Path) -> None:
        if path == target:
            foreign.replace(target)
            raise RuntimeError("restore publish fsync failed after target swap")
        real_fsync(path)

    monkeypatch.setattr(
        sql_data_lifecycle_module,
        "_fsync_file_and_parent",
        swap_target_after_publish,
    )

    try:
        with pytest.raises(RuntimeError, match="restore publish fsync failed after target swap"):
            await switcher.atomic_restore(uuid4(), _verified_sqlcipher_backup(source))
    finally:
        with suppress(BaseException):
            await factory.aclose()

    assert _read_sqlcipher_probe(target) == ("foreign",)
    rollback_files = list(target.parent.glob(f".{target.name}.*.rollback"))
    assert len(rollback_files) == 1
    assert _read_sqlcipher_probe(rollback_files[0]) == ("target",)
    assert list(target.parent.glob(f".{target.name}.*.restore")) == []


@pytest.mark.asyncio
async def test_sql_backup_restore_switcher_rejects_verified_source_replacement(
    tmp_path: Path,
) -> None:
    target = tmp_path / "live" / "app.db"
    source = tmp_path / "backup" / "app.db"
    replacement = tmp_path / "replacement" / "app.db"
    _write_sqlcipher_probe(target, "target")
    _write_sqlcipher_probe(source, "restored")
    _write_sqlcipher_probe(replacement, "foreign")
    verified = _verified_sqlcipher_backup(source)
    replacement.replace(source)
    factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(target, SQLCIPHER_DB_KEY))
    switcher = SqlBackupRestoreSwitcher(factory, database_path=target)

    try:
        with pytest.raises(PermissionError, match="restore_verified_snapshot_invalid"):
            await switcher.atomic_restore(uuid4(), verified)
    finally:
        with suppress(BaseException):
            await factory.aclose()

    assert _read_sqlcipher_probe(target) == ("target",)
    assert _read_sqlcipher_probe(source) == ("foreign",)
    assert list(target.parent.glob(f".{target.name}.*.rollback")) == []
    assert list(target.parent.glob(f".{target.name}.*.restore")) == []


@pytest.mark.asyncio
async def test_sql_backup_restore_switcher_rejects_verified_source_symlink(
    tmp_path: Path,
) -> None:
    target = tmp_path / "live" / "app.db"
    source = tmp_path / "backup" / "app.db"
    foreign = tmp_path / "foreign" / "app.db"
    _write_sqlcipher_probe(target, "target")
    _write_sqlcipher_probe(source, "restored")
    _write_sqlcipher_probe(foreign, "foreign")
    verified = _verified_sqlcipher_backup(source)
    source.unlink()
    source.symlink_to(foreign)
    factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(target, SQLCIPHER_DB_KEY))
    switcher = SqlBackupRestoreSwitcher(factory, database_path=target)

    try:
        with pytest.raises(PermissionError, match="restore_verified_snapshot_invalid"):
            await switcher.atomic_restore(uuid4(), verified)
    finally:
        with suppress(BaseException):
            await factory.aclose()

    assert source.is_symlink()
    assert _read_sqlcipher_probe(target) == ("target",)
    assert _read_sqlcipher_probe(foreign) == ("foreign",)
    assert list(target.parent.glob(f".{target.name}.*.rollback")) == []
    assert list(target.parent.glob(f".{target.name}.*.restore")) == []


@pytest.mark.asyncio
async def test_sql_backup_restore_switcher_rejects_verified_source_mutation_during_copy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "live" / "app.db"
    source = tmp_path / "backup" / "app.db"
    _write_sqlcipher_probe(target, "target")
    _write_sqlcipher_probe(source, "restored")
    original = source.read_bytes()
    tampered = bytes([original[0] ^ 0xFF]) + original[1:]
    verified = _verified_sqlcipher_backup(source)
    factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(target, SQLCIPHER_DB_KEY))
    switcher = SqlBackupRestoreSwitcher(factory, database_path=target)
    real_read = os.read
    mutated = False

    def mutate_source_after_first_read(descriptor: int, count: int) -> bytes:
        nonlocal mutated
        chunk = real_read(descriptor, count)
        if not mutated and chunk:
            source.write_bytes(tampered)
            source.chmod(0o600)
            mutated = True
        return chunk

    monkeypatch.setattr(os, "read", mutate_source_after_first_read)

    try:
        with pytest.raises(PermissionError, match="restore_verified_snapshot_invalid"):
            await switcher.atomic_restore(uuid4(), verified)
    finally:
        with suppress(BaseException):
            await factory.aclose()

    assert mutated
    assert _read_sqlcipher_probe(target) == ("target",)
    assert source.read_bytes() == tampered
    assert list(target.parent.glob(f".{target.name}.*.rollback")) == []
    assert list(target.parent.glob(f".{target.name}.*.restore")) == []


@pytest.mark.asyncio
async def test_sql_backup_restore_switcher_rejects_staging_swap_before_publish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "live" / "app.db"
    source = tmp_path / "backup" / "app.db"
    foreign = tmp_path / "foreign" / "app.db"
    _write_sqlcipher_probe(target, "target")
    _write_sqlcipher_probe(source, "restored")
    _write_sqlcipher_probe(foreign, "foreign")
    verified = _verified_sqlcipher_backup(source)
    factory = AsyncUnitOfWorkFactory(create_sqlcipher_engine(target, SQLCIPHER_DB_KEY))
    switcher = SqlBackupRestoreSwitcher(factory, database_path=target)
    real_replace = os.replace
    swapped = False

    def swap_staging_before_target_publish(
        src: str | os.PathLike[str],
        dst: str | os.PathLike[str],
    ) -> None:
        nonlocal swapped
        source_path = Path(src)
        if not swapped and Path(dst) == target and source_path.name.endswith(".restore"):
            real_replace(foreign, source_path)
            swapped = True
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", swap_staging_before_target_publish)

    try:
        with pytest.raises(PermissionError, match="restore_target_invalid"):
            await switcher.atomic_restore(uuid4(), verified)
    finally:
        with suppress(BaseException):
            await factory.aclose()

    assert swapped
    assert _read_sqlcipher_probe(target) == ("foreign",)
    rollback_backups = list(target.parent.glob(f".{target.name}.*.rollback"))
    assert len(rollback_backups) == 1
    assert _read_sqlcipher_probe(rollback_backups[0]) == ("target",)
    assert list(target.parent.glob(f".{target.name}.*.restore")) == []


@pytest.mark.asyncio
async def test_create_verify_restore_managed_backup_round_trip(tmp_path: Path) -> None:
    snapshot = tmp_path / "snapshot.sqlcipher"
    plaintext = b"synthetic encrypted sqlcipher pages" * 4
    snapshot.write_bytes(plaintext)
    snapshot.chmod(0o600)
    recipients = _Recipients()
    keys = _Keys()
    switcher = _Switcher()
    service = BackupService(
        database=_Database(snapshot),
        keys=keys,
        recipients=recipients,
        catalog=InMemoryManagedBackupCatalog(clock=lambda: NOW),
        presence=_PresenceVerifier(),
        switcher=switcher,
        quarantine_dir=tmp_path / "restore-quarantine",
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
    )

    recipient = _recovery_command("owner-recovery-v1")
    private_view = await service.create_recovery_recipient(
        recipient, _auth(recipient.binding), "signed-local-presence"
    )
    backup_id = uuid4()
    switcher.backup_id = backup_id
    create = _create_command(tmp_path, backup_id, "owner-recovery-v1")
    created = await service.create(create, _auth(create.binding))

    archive_bytes = created.path.read_bytes()
    assert created.backup_id == backup_id
    assert created.manifest.manifest_sha256 == created.manifest_sha256
    assert stat.S_IMODE(created.path.stat().st_mode) == 0o600
    assert await service.list() == (created,)
    for forbidden in (
        keys.local_slot_key,
        keys.archive_key,
        keys.sqlcipher_db_key,
        *keys.audit_keys,
        *keys.record_roots,
        b"provider-api-secret",
        b"tls-private-key",
        b"passkey-private-key",
        b"recovery-private-key",
        plaintext,
    ):
        assert forbidden not in archive_bytes

    recovery_quarantine = tmp_path / "recovery-key-quarantine"
    recovery_quarantine.mkdir(mode=0o700)
    recovery_quarantine.chmod(0o700)
    recovery_verified = BackupReader(recovery_quarantine).verify(
        created.path,
        recovery_private_key_to_identity(
            recipient_id=private_view.recipient_id,
            key_id=private_view.recipient_id,
            private_key=private_view.private_key,
        ),
    )
    assert recovery_verified.recovery_key_bundle == _recovery_bundle(keys.archive_key)

    verify = _verify_command(backup_id, created.manifest_sha256)
    verification = await service.verify(verify, _auth(verify.binding))
    assert verification.integrity_state == "verified"
    assert verification.manifest_sha256 == created.manifest_sha256

    restore = _restore_command(backup_id, created.manifest_sha256)
    restored = await service.restore(restore, _auth(restore.binding))
    assert restored.provider_credentials_restored is False
    assert restored.tls_credentials_restored is False
    assert len(switcher.restored_paths) == 1
    assert switcher.restored_paths[0].read_bytes() == plaintext


@pytest.mark.asyncio
async def test_restore_fails_closed_when_local_identity_is_unavailable(tmp_path: Path) -> None:
    snapshot = tmp_path / "snapshot.sqlcipher"
    snapshot.write_bytes(b"synthetic encrypted sqlcipher pages")
    snapshot.chmod(0o600)
    recipients = _Recipients()
    keys = _Keys()
    service = BackupService(
        database=_Database(snapshot),
        keys=keys,
        recipients=recipients,
        catalog=InMemoryManagedBackupCatalog(clock=lambda: NOW),
        presence=_PresenceVerifier(),
        switcher=_Switcher(),
        quarantine_dir=tmp_path / "restore-quarantine",
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
    )
    recipient = _recovery_command("owner-recovery-v1")
    await service.create_recovery_recipient(
        recipient, _auth(recipient.binding), "signed-local-presence"
    )
    backup_id = uuid4()
    create = _create_command(tmp_path, backup_id, "owner-recovery-v1")
    created = await service.create(create, _auth(create.binding))

    async def unavailable_identity() -> BackupIdentity:
        raise RuntimeError("local_backup_identity_unavailable")

    keys.local_identity = unavailable_identity  # type: ignore[method-assign]

    restore = _restore_command(backup_id, created.manifest_sha256)
    with pytest.raises(RuntimeError, match="local_backup_identity_unavailable"):
        await service.restore(restore, _auth(restore.binding))

    listed = await service.list()
    assert listed[0].backup_id == backup_id
    assert listed[0].state == "failed"
    assert listed[0].integrity_state == "failed"


@pytest.mark.asyncio
async def test_restore_marks_failed_and_never_reports_success_on_switch_failure(
    tmp_path: Path,
) -> None:
    snapshot = tmp_path / "snapshot.sqlcipher"
    snapshot.write_bytes(b"synthetic encrypted sqlcipher pages")
    snapshot.chmod(0o600)
    recipients = _Recipients()
    keys = _Keys()
    switcher = _Switcher()
    switcher.fail_with = RuntimeError("restore_switch_failed")
    service = BackupService(
        database=_Database(snapshot),
        keys=keys,
        recipients=recipients,
        catalog=InMemoryManagedBackupCatalog(clock=lambda: NOW),
        presence=_PresenceVerifier(),
        switcher=switcher,
        quarantine_dir=tmp_path / "restore-quarantine",
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
    )
    recipient = _recovery_command("owner-recovery-v1")
    await service.create_recovery_recipient(
        recipient, _auth(recipient.binding), "signed-local-presence"
    )
    backup_id = uuid4()
    switcher.backup_id = backup_id
    create = _create_command(tmp_path, backup_id, "owner-recovery-v1")
    created = await service.create(create, _auth(create.binding))

    restore = _restore_command(backup_id, created.manifest_sha256)
    with pytest.raises(RuntimeError, match="restore_switch_failed"):
        await service.restore(restore, _auth(restore.binding))

    assert (await service.list())[0].state == "failed"


@pytest.mark.asyncio
async def test_restore_fails_closed_on_switcher_provider_or_tls_credentials(
    tmp_path: Path,
) -> None:
    snapshot = tmp_path / "snapshot.sqlcipher"
    snapshot.write_bytes(b"synthetic encrypted sqlcipher pages")
    snapshot.chmod(0o600)
    recipients = _Recipients()
    keys = _Keys()
    switcher = _Switcher()
    switcher.provider_credentials_restored = True
    switcher.tls_credentials_restored = True
    service = BackupService(
        database=_Database(snapshot),
        keys=keys,
        recipients=recipients,
        catalog=InMemoryManagedBackupCatalog(clock=lambda: NOW),
        presence=_PresenceVerifier(),
        switcher=switcher,
        quarantine_dir=tmp_path / "restore-quarantine",
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
    )
    recipient = _recovery_command("owner-recovery-v1")
    await service.create_recovery_recipient(
        recipient, _auth(recipient.binding), "signed-local-presence"
    )
    backup_id = uuid4()
    switcher.backup_id = backup_id
    create = _create_command(tmp_path, backup_id, "owner-recovery-v1")
    created = await service.create(create, _auth(create.binding))

    restore = _restore_command(backup_id, created.manifest_sha256)
    with pytest.raises(PermissionError, match="restore_imported_prohibited_credentials"):
        await service.restore(restore, _auth(restore.binding))

    assert (await service.list())[0].state == "failed"


class _ReceiptFactory:
    def __init__(self) -> None:
        self.calls: list[tuple[UUID, str]] = []

    def executed(
        self,
        proposal: ValidatedActionProposal,
        *,
        provider_name: str,
    ) -> ActionReceipt:
        self.calls.append((proposal.draft.proposal_id, provider_name))
        return ActionReceipt(
            receipt_id=uuid4(),
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code=f"{provider_name}_executed",
            occurred_at=NOW,
        )


class _BackupOperations:
    def __init__(self) -> None:
        self.calls: list[tuple[str, object, AuthContext, object | None]] = []

    async def create_recovery_recipient(
        self,
        command: BackupRecoveryRecipientCommand,
        auth: AuthContext,
        presence_receipt: object,
    ) -> OneTimePrivateRecoveryKeyView:
        self.calls.append(("recovery_key", command, auth, presence_receipt))
        return OneTimePrivateRecoveryKeyView(
            recipient_id=command.recipient_key_id,
            public_key=b"R" * 32,
            private_key="AGE-SECRET-KEY-1SYNTHETIC",
        )

    async def create(self, command: BackupCreateCommand, auth: AuthContext) -> object:
        self.calls.append(("create", command, auth, None))
        return object()

    async def verify(self, command: BackupVerifyCommand, auth: AuthContext) -> object:
        self.calls.append(("verify", command, auth, None))
        return object()

    async def restore(self, command: BackupRestoreCommand, auth: AuthContext) -> object:
        self.calls.append(("restore", command, auth, None))
        return object()


def _backup_proposal(
    action_name: str,
    *,
    backup_id: UUID | None = None,
    recipient_key_id: str | None = None,
    manifest_sha256: str | None = None,
) -> ValidatedActionProposal:
    proposal_id = uuid4()
    idempotency_key = uuid4()
    actor_id = uuid4()
    if action_name == "backup.recovery_key.create":
        assert recipient_key_id is not None
        parameters = backup_recovery_key_create_parameters(recipient_key_id=recipient_key_id)
    elif action_name == "backup.create":
        assert backup_id is not None and recipient_key_id is not None
        parameters = backup_create_parameters(
            backup_id=backup_id,
            recipient_key_id=recipient_key_id,
        )
    elif action_name == "backup.verify":
        assert backup_id is not None and manifest_sha256 is not None
        parameters = backup_verify_parameters(backup_id=backup_id, manifest_sha256=manifest_sha256)
    elif action_name == "backup.restore":
        assert backup_id is not None and manifest_sha256 is not None
        parameters = backup_restore_parameters(backup_id=backup_id, manifest_sha256=manifest_sha256)
    else:
        raise AssertionError("unsupported backup action")
    binding = _binding(
        action_name=action_name,
        resource_id=backup_id,
        actor_id=actor_id,
        parameters=parameters,
    )
    draft = BackupActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name=action_name,  # type: ignore[arg-type]
        resource_type="backup",
        resource_id=backup_id,
        parameters_commitment=binding.parameter_commitment,
        uncertainty_micros=0,
        expires_at=NOW + timedelta(minutes=10),
        idempotency_key=idempotency_key,
        backup_id=backup_id,
        recipient_key_id=recipient_key_id,
        manifest_sha256=manifest_sha256,
    )
    closed_binding = ActionBinding(
        household_id=binding.household_id,
        proposal_id=proposal_id,
        turn_id=binding.turn_id,
        idempotency_key=idempotency_key,
        action_name=action_name,
        resource_type="backup",
        resource_id=backup_id,
        parameter_commitment=binding.parameter_commitment,
        policy_version=binding.policy_version,
        session_id=binding.session_id,
        subject_id=actor_id,
    )
    suffix = "singleton" if backup_id is None else str(backup_id)
    return ValidatedActionProposal(
        draft=draft,
        binding=closed_binding,
        resource_scope=f"backup:{suffix}",
        required_assurance="passkey_verified",
    )


@pytest.mark.asyncio
async def test_backup_external_provider_registers_and_executes_through_finalizer_contract(
    tmp_path: Path,
) -> None:
    operations = _BackupOperations()
    receipts = _ReceiptFactory()
    provider = BackupExternalActionProvider(
        backups=operations,
        command_mapper=BackupLifecycleActionCommandMapper(
            destination_resolver=lambda backup_id: tmp_path / f"{backup_id}.ttbk"
        ),
        receipts=receipts,
        presence_receipt_source=lambda proposal, auth: "signed-local-presence",
    )
    registry = ActionProviderRegistry()
    registry.register_external(provider, replay_policy="idempotent_resume")
    backup_id = uuid4()
    manifest_sha256 = "0" * 64
    proposals = (
        _backup_proposal("backup.recovery_key.create", recipient_key_id="owner-recovery-v1"),
        _backup_proposal(
            "backup.create",
            backup_id=backup_id,
            recipient_key_id="owner-recovery-v1",
        ),
        _backup_proposal(
            "backup.verify",
            backup_id=backup_id,
            manifest_sha256=manifest_sha256,
        ),
        _backup_proposal(
            "backup.restore",
            backup_id=backup_id,
            manifest_sha256=manifest_sha256,
        ),
    )

    for proposal in proposals:
        registration = registry.get(proposal.draft.action_name)
        assert registration.provider_name == "backup"
        receipt = await provider.execute(proposal, _auth(proposal.binding))
        assert receipt.action_name == proposal.draft.action_name
        assert receipt.reason_code == "backup_executed"

    assert [name for name, *_ in operations.calls] == [
        "recovery_key",
        "create",
        "verify",
        "restore",
    ]
    assert all(provider_name == "backup" for _, provider_name in receipts.calls)


@pytest.mark.asyncio
async def test_backup_external_provider_fails_closed_without_signed_local_presence_source(
    tmp_path: Path,
) -> None:
    operations = _BackupOperations()
    provider = BackupExternalActionProvider(
        backups=operations,
        command_mapper=BackupLifecycleActionCommandMapper(
            destination_resolver=lambda backup_id: tmp_path / f"{backup_id}.ttbk"
        ),
        receipts=_ReceiptFactory(),
    )
    proposal = _backup_proposal(
        "backup.recovery_key.create",
        recipient_key_id="owner-recovery-v1",
    )

    with pytest.raises(PermissionError, match="backup_owner_presence_receipt_unavailable"):
        await provider.execute(proposal, _auth(proposal.binding))

    assert operations.calls == []
