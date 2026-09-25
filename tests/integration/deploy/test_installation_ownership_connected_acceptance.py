from __future__ import annotations

import base64
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from tuntun_core.adapters.keychain.provider import InMemorySecretProvider
from tuntun_core.adapters.sqlcipher import restore_ownership as projection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlBackupRestoreSwitcher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.fresh_mac_restore import (
    SqlCipherFreshMacRestoreBoundary,
)
from tuntun_core.adapters.sqlcipher.migrations import encrypted_backup
from tuntun_core.cli.main import app
from tuntun_core.deploy import installation_ownership as ownership_module
from tuntun_core.deploy import lifecycle as lifecycle_module
from tuntun_core.deploy import ownership_store
from tuntun_core.deploy.lifecycle import ReleaseLayout
from tuntun_core.deploy.ownership_store import LockedOwnershipStore, OwnershipStore
from tuntun_core.services.data_lifecycle.backup import (
    age_secret_key_from_private_bytes,
)
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupKeyBundle,
    BackupRecipient,
    BackupWriter,
    RecoveryKeyBundle,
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
from tuntun_core.services.identity.installation_ownership import OwnershipIntent
from typer.testing import CliRunner

from tests.integration.data_lifecycle.test_backup_restore import (
    _verified_sqlcipher_backup,
)
from tests.integration.data_lifecycle.test_fresh_mac_restore import (
    ARCHIVE_KEY,
    AUDIT_KEY,
    RECORD_ROOT,
    _pin_hmac,
    _record_root_commitment,
)
from tests.integration.data_lifecycle.test_restore_ownership_projection import (
    _holder_for,
)
from tests.integration.deploy.test_installation_ownership_lifecycle import (
    KEY,
    IssuedInstall,
    _connect_installer,
    _dispatch,
    _prepare,
)
from tests.integration.deploy.test_installation_ownership_lifecycle import (
    issued_install as issued_install,
)


def _witness_bytes(issued: IssuedInstall) -> dict[str, bytes]:
    root = OwnershipStore(issued.layout.database).root
    return {name: (root / name).read_bytes() for name in ("intent.json", "ready.json")}


def _produce(issued: IssuedInstall):
    _, _, intent = _prepare(issued)
    result = _dispatch(issued)
    assert result.exit_code == 0, result.output
    assert ownership_module.require_installed_ownership_ready(issued.layout, KEY) == intent
    return intent, _witness_bytes(issued)


def _write_probe(path: Path, value: str) -> None:
    database = open_sqlcipher(path, KEY)
    try:
        database.execute("CREATE TABLE IF NOT EXISTS connected_restore_probe(value TEXT NOT NULL)")
        database.execute("DELETE FROM connected_restore_probe")
        database.execute(
            "INSERT INTO connected_restore_probe(value) VALUES (?)",
            (value,),
        )
        database.commit()
        database.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    finally:
        database.close()


def _read_probe_and_ownership(path: Path) -> tuple[str, str, str | None]:
    database = open_sqlcipher(path, KEY)
    try:
        probe = str(database.execute("SELECT value FROM connected_restore_probe").fetchone()[0])
        state, closure_id = database.execute(
            "SELECT state,closure_id FROM installation_ownership WHERE singleton=1"
        ).fetchone()
        return probe, str(state), None if closure_id is None else str(closure_id)
    finally:
        database.close()


def _assert_genesis_scope(path: Path, intent: OwnershipIntent) -> None:
    database = open_sqlcipher(path, KEY)
    try:
        row = database.execute(
            "SELECT scope_json,scope_sha256 FROM installation_ownership WHERE singleton=1"
        ).fetchone()
        assert row == (intent.canonical().decode("utf-8"), intent.digest())
    finally:
        database.close()


def _eligible_snapshot(issued: IssuedInstall, name: str) -> tuple[Path, bytes]:
    _write_probe(issued.layout.database, "snapshot")
    backup = issued.layout.backups / name
    encrypted_backup(issued.layout.database, backup, KEY)
    return backup, backup.read_bytes()


def test_connected_eligible_snapshot_direct_restore_denies_ready(
    issued_install: IssuedInstall,
) -> None:
    intent, witnesses = _produce(issued_install)
    backup, backup_bytes = _eligible_snapshot(issued_install, "direct-eligible.db")
    _write_probe(issued_install.layout.database, "live")

    result = CliRunner().invoke(
        app,
        ["storage", "restore", "--backup", str(backup), "--json"],
    )

    assert result.exit_code == 0, result.output
    with OwnershipStore(issued_install.layout.database).locked() as store:
        fence = store.require_fenced()
    assert fence.reason == "restore"
    assert _read_probe_and_ownership(issued_install.layout.database) == (
        "snapshot",
        "closed_restore",
        fence.first_operation_id,
    )
    _assert_genesis_scope(issued_install.layout.database, intent)
    assert backup.read_bytes() == backup_bytes
    assert _read_probe_and_ownership(backup) == ("snapshot", "eligible", None)
    assert _witness_bytes(issued_install) == witnesses
    with pytest.raises(PermissionError, match="ownership_closed"):
        ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)


@pytest.mark.asyncio
async def test_connected_eligible_snapshot_managed_restore_denies_ready(
    issued_install: IssuedInstall,
) -> None:
    intent, witnesses = _produce(issued_install)
    backup, backup_bytes = _eligible_snapshot(issued_install, "managed-eligible.db")
    verified = _verified_sqlcipher_backup(backup)
    _write_probe(issued_install.layout.database, "live")
    engine = create_sqlcipher_engine(issued_install.layout.database, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    leases_before = len(projection._PUBLISHER_LEASES)
    try:
        receipt = await SqlBackupRestoreSwitcher(
            factory,
            database_path=issued_install.layout.database,
        ).atomic_restore(uuid4(), verified)
        assert receipt.verified is verified
        with OwnershipStore(issued_install.layout.database).locked() as store:
            fence = store.require_fenced()
        assert fence.reason == "restore"
        async with factory() as uow:
            row = await uow.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT state,closure_id FROM installation_ownership WHERE singleton=1"
                    ).one()
                )
            )
        assert row == ("closed_restore", fence.first_operation_id)
        assert _read_probe_and_ownership(issued_install.layout.database) == (
            "snapshot",
            "closed_restore",
            fence.first_operation_id,
        )
        _assert_genesis_scope(issued_install.layout.database, intent)
        assert backup.read_bytes() == backup_bytes
        assert _read_probe_and_ownership(backup) == ("snapshot", "eligible", None)
        assert _witness_bytes(issued_install) == witnesses
        with pytest.raises(PermissionError, match="ownership_closed"):
            ownership_module.require_installed_ownership_ready(issued_install.layout, KEY)
        assert _holder_for(factory) is None
    finally:
        await factory.aclose()
        engine.dispose()
    assert len(projection._PUBLISHER_LEASES) == leases_before


def _add_recovery_only_rows(path: Path) -> None:
    database = open_sqlcipher(path, KEY)
    try:
        database.execute(
            "CREATE TABLE recovery_record_root_commitments "
            "(name TEXT PRIMARY KEY, key_id TEXT NOT NULL, hmac_b64 TEXT NOT NULL)"
        )
        database.execute(
            "INSERT INTO recovery_record_root_commitments(name,key_id,hmac_b64) "
            "VALUES ('records.root','root-v1',?)",
            (_record_root_commitment(),),
        )
        database.execute(
            "CREATE TABLE owner_recovery_factors "
            "(kind TEXT NOT NULL, credential_id TEXT NOT NULL, challenge TEXT, "
            "public_key_b64 TEXT, salt_b64 TEXT, pin_hmac_b64 TEXT, "
            "recovery_code_hmac_b64 TEXT, recovery_code_used INTEGER NOT NULL DEFAULT 0)"
        )
        salt = b"S" * 16
        database.execute(
            "INSERT INTO owner_recovery_factors"
            "(kind,credential_id,salt_b64,pin_hmac_b64,recovery_code_hmac_b64,"
            "recovery_code_used) VALUES ('pin_recovery_code','owner-pin-v1',?,?,?,0)",
            (
                base64.b64encode(salt).decode("ascii"),
                _pin_hmac("000000", salt),
                _pin_hmac("unused-code-1", salt),
            ),
        )
        database.commit()
        database.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    finally:
        database.close()


@pytest.mark.asyncio
async def test_connected_eligible_snapshot_fresh_mac_restore_denies_ready(
    issued_install: IssuedInstall,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    intent, witnesses = _produce(issued_install)
    source_context = ownership_module.installed_ownership_context(issued_install.layout)
    _add_recovery_only_rows(issued_install.layout.database)
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    backup, backup_bytes = _eligible_snapshot(issued_install, "fresh-eligible.db")

    private = x25519.X25519PrivateKey.from_private_bytes(bytes(range(32)))
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    archive = tmp_path.resolve() / "connected-fresh.ttbk"
    recovery_bundle = RecoveryKeyBundle.single(
        sqlcipher_db_key=KEY,
        audit_hmac_key=AUDIT_KEY,
        record_encryption_root=RECORD_ROOT,
        archive_data_key=ARCHIVE_KEY,
    )
    manifest = BackupWriter(archive).write(
        backup,
        (BackupRecipient.x25519("owner-recovery", "owner-recovery", public),),
        BackupKeyBundle(
            archive_key=ARCHIVE_KEY,
            recovery_bundle=recovery_bundle,
        ),
    )
    label = f"backup-{uuid4().hex[:12]}-{manifest.archive_id[:12]}-{manifest.manifest_sha256[:12]}"

    fresh_layout = ReleaseLayout.for_home(tmp_path.resolve() / "fresh-account")
    fresh_layout.ensure_owner_only_roots()
    provider = InMemorySecretProvider()
    states = InMemoryOwnerRecoveryStateRepository()
    inventory = fresh_layout.data / "restore-inventory.json"
    recovery_lock = FileRecoveryLock(fresh_layout.data / "recovery.lock")
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=fresh_layout.database,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    bootstrap = RecoveryBootstrap(
        install=MacOSEmptyInstallDetector(
            secret_provider=provider,
            database_path=fresh_layout.database,
        ),
        presence_verifier=MacOSRecoveryPresenceVerifier(
            system_name="Darwin",
            ssh_environ={},
            console_user="owner",
            filevault_status="FileVault is On.",
            os_authenticated=True,
        ),
        archive_labels=BackupArchiveLabelVerifier(),
        reader=BackupArchiveRecoveryReader(quarantine_dir=tmp_path / "quarantine"),
        stager=KeychainRecoveryStager(
            secret_provider=provider,
            staging_inventory_path=inventory,
        ),
        integrity=RecoveryIntegrityVerifier(
            database_opener=open_sqlcipher,
            engine_factory=create_sqlcipher_engine,
            clock=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        ),
        factor_verifier=RestoredOwnerFactorVerifier(
            database_opener=open_sqlcipher,
            clock=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        ),
        switcher=switcher,
        state_recorder=states,
        recovery_lock=recovery_lock,
    )

    def forbidden(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise AssertionError("fresh restore accessed installed ownership/signing")

    monkeypatch.setattr(ownership_module, "installed_ownership_context", forbidden)
    monkeypatch.setattr(ownership_module, "sign_record", forbidden)
    monkeypatch.setattr(ownership_store, "sign_record", forbidden)
    monkeypatch.setattr(ownership_store.MacOSLocalPresenceSigner, "sign", forbidden)

    staged = await bootstrap.stage(
        RecoveryRequest(
            archive=archive,
            exact_label=label,
            recovery_private_key=age_secret_key_from_private_bytes(bytes(range(32))),
            presence=RecoveryPresenceReceipt(
                local_console=True,
                filevault=True,
                os_auth=True,
            ),
        )
    )
    receipt = await staged.activate(RestoredPinAndCode(pin="000000", recovery_code="unused-code-1"))
    assert receipt.database_restored
    assert not receipt.provider_credentials_restored
    assert not receipt.tls_credentials_restored
    with OwnershipStore(fresh_layout.database).locked() as store:
        fence = store.require_fenced()
        assert store.read("intent.json") is None
        assert store.read("ready.json") is None
    assert fence.reason == "restore"
    assert _read_probe_and_ownership(fresh_layout.database) == (
        "snapshot",
        "closed_restore",
        fence.first_operation_id,
    )
    _assert_genesis_scope(fresh_layout.database, intent)
    assert backup.read_bytes() == backup_bytes
    assert _read_probe_and_ownership(backup) == ("snapshot", "eligible", None)
    assert _witness_bytes(issued_install) == witnesses
    assert _read_probe_and_ownership(issued_install.layout.database) == (
        "snapshot",
        "eligible",
        None,
    )
    assert states.records[-1].phase == "activated"
    assert not switcher._journal_path.exists()
    assert not inventory.exists()
    recovery_lock.acquire().release()

    real_read = LockedOwnershipStore.read

    def no_positive_read(store: LockedOwnershipStore, name: str) -> bytes | None:
        if name in {"intent.json", "ready.json"}:
            raise AssertionError("closed readiness attempted a positive record read")
        return real_read(store, name)

    def fresh_context(layout: ReleaseLayout):
        assert layout == fresh_layout
        return source_context

    monkeypatch.setattr(ownership_module, "installed_ownership_context", fresh_context)
    monkeypatch.setattr(ownership_module, "verify_record", forbidden)
    monkeypatch.setattr(LockedOwnershipStore, "read", no_positive_read)
    with pytest.raises(PermissionError, match="ownership_closed"):
        ownership_module.require_installed_ownership_ready(fresh_layout, KEY)


def test_connected_positive_witnesses_survive_runtime_uninstall(
    issued_install: IssuedInstall,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    installer, ops = _connect_installer(issued_install, monkeypatch)
    installer.install_verified(
        issued_install.candidate,
        issued_install.preflight.verification_seal.candidate_version,
        issued_install.preflight,
    )
    intent = ops.production._ownership_intent
    assert intent is not None
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    witnesses = _witness_bytes(issued_install)

    def forbidden_subprocess(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise AssertionError("runtime uninstall launched a subprocess")

    monkeypatch.setattr(lifecycle_module.subprocess, "run", forbidden_subprocess)
    preserved = installer.uninstall_preserving_state()

    assert preserved == (
        issued_install.layout.data,
        issued_install.layout.models,
        issued_install.layout.backups,
    )
    assert not issued_install.layout.runtime.exists()
    assert _witness_bytes(issued_install) == witnesses
    assert ownership_module.require_installed_ownership_ready(issued_install.layout, KEY) == intent
    assert ops.events[-2:] == ["service:stop", "launch_agent:remove"]
