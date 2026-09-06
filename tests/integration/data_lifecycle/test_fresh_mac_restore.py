from __future__ import annotations

import base64
import hashlib
import hmac
import os
import sys
import types
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, x25519
from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.services.data_lifecycle import recovery as recovery_module
from tuntun_core.services.data_lifecycle.backup import age_secret_key_from_private_bytes
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupKeyBundle,
    BackupKeyMaterial,
    BackupManifest,
    BackupRecipient,
    BackupWriter,
    RecoveryKeyBundle,
    VerifiedBackup,
)
from tuntun_core.services.data_lifecycle.recovery import (
    BackupArchiveLabelVerifier,
    BackupArchiveRecoveryReader,
    InMemoryOwnerRecoveryStateRepository,
    KeychainRecoveryStager,
    KeychainRestoreSwitcher,
    MacOSEmptyInstallDetector,
    MacOSRecoveryPresenceVerifier,
    OwnerRecoveryState,
    RecoveryBootstrap,
    RecoveryIntegrityVerifier,
    RecoveryPresenceReceipt,
    RecoveryRequest,
    RestoredOwnerFactorVerifier,
    RestoredPasskey,
    RestoredPinAndCode,
    RestoreReceipt,
)

DB_KEY = bytes(range(1, 33))
AUDIT_KEY = bytes(range(34, 66))
RECORD_ROOT = bytes(range(67, 99))
ARCHIVE_KEY = bytes(range(100, 132))


@dataclass(frozen=True, slots=True)
class _TempRestore:
    restored_passkey_id: str = "restored-passkey"
    unused_recovery_code: str = "unused-code"


class _EmptyInstall:
    def __init__(self) -> None:
        self.empty = True
        self.listeners: list[str] = []
        self.require_empty_calls = 0

    def require_empty(self) -> None:
        self.require_empty_calls += 1
        if not self.empty:
            raise PermissionError("empty_install_required")


class _PresenceVerifier:
    def __init__(self) -> None:
        self.calls: list[RecoveryPresenceReceipt] = []

    async def require_physical_non_ssh_filevault_os_auth(
        self,
        presence: RecoveryPresenceReceipt,
    ) -> None:
        if (
            type(presence) is not RecoveryPresenceReceipt
            or not presence.local_console
            or not presence.filevault
            or not presence.os_auth
            or presence.ssh
        ):
            raise PermissionError("physical_non_ssh_filevault_os_auth")
        self.calls.append(presence)


class _ArchiveLabels:
    def __init__(self, archive: Path, label: str) -> None:
        self.archive = archive
        self.label = label
        self.calls: list[tuple[Path, str]] = []

    def require_exact(self, archive: Path, exact_label: str) -> None:
        if archive != self.archive or exact_label != self.label:
            raise PermissionError("archive_label_mismatch")
        self.calls.append((archive, exact_label))


class _Reader:
    def __init__(self, verified: object) -> None:
        self.verified = verified
        self.calls: list[tuple[Path, str]] = []

    def verify(self, archive: Path, recovery_private_key: str) -> object:
        self.calls.append((archive, recovery_private_key))
        return self.verified


class _Stager:
    def __init__(self, temp: _TempRestore) -> None:
        self.temp = temp
        self.calls: list[object] = []

    async def decrypt_private(self, verified: object) -> _TempRestore:
        self.calls.append(verified)
        return self.temp


def _require_temp(value: object) -> _TempRestore:
    if type(value) is not _TempRestore:
        raise TypeError("test temp restore must be exact")
    return value


class _Integrity:
    def __init__(self, fail_with: BaseException | None = None) -> None:
        self.fail_with = fail_with
        self.calls: list[_TempRestore] = []

    async def verify_database_keys_segments(self, temp: object) -> None:
        checked = _require_temp(temp)
        self.calls.append(checked)
        if self.fail_with is not None:
            raise self.fail_with


class _Factors:
    async def verify_restored(self, factor: object, temp: object) -> bool:
        checked = _require_temp(temp)
        if type(factor) is RestoredPinAndCode:
            return factor.pin == "correct" and factor.recovery_code == checked.unused_recovery_code
        if type(factor) is RestoredPasskey:
            return (
                factor.credential_id == checked.restored_passkey_id and factor.assertion == "valid"
            )
        return False


class _Switcher:
    def __init__(
        self,
        install: _EmptyInstall,
        *,
        fail_import: bool = False,
        fail_rollback: bool = False,
        provider_credentials_restored: bool = False,
        tls_credentials_restored: bool = False,
    ) -> None:
        self.install = install
        self.fail_import = fail_import
        self.fail_rollback = fail_rollback
        self.provider_credentials_restored = provider_credentials_restored
        self.tls_credentials_restored = tls_credentials_restored
        self.imports: list[_TempRestore] = []
        self.rollbacks: list[_TempRestore] = []

    async def atomic_import_without_provider_or_tls(
        self,
        temp: object,
    ) -> RestoreReceipt:
        checked = _require_temp(temp)
        self.imports.append(checked)
        if self.fail_import:
            raise RuntimeError("atomic_import_failed")
        self.install.empty = False
        return RestoreReceipt(
            provider_credentials_restored=self.provider_credentials_restored,
            tls_credentials_restored=self.tls_credentials_restored,
            database_restored=True,
        )

    async def rollback_temp_keys_and_data(self, temp: object) -> None:
        checked = _require_temp(temp)
        self.rollbacks.append(checked)
        if self.fail_rollback:
            raise RuntimeError("rollback_temp_failed")
        self.install.empty = True
        self.install.listeners.clear()

    async def rollback_incomplete_restore(self) -> None:
        self.install.empty = True


class _StateRecorder:
    def __init__(self) -> None:
        self.records: list[OwnerRecoveryState] = []

    async def record(self, state: object) -> None:
        if type(state) is not OwnerRecoveryState:
            raise TypeError("owner recovery state must be exact")
        self.records.append(state)


@dataclass(slots=True)
class _FreshHarness:
    recovery: RecoveryBootstrap
    install: _EmptyInstall
    reader: _Reader
    switcher: _Switcher
    states: _StateRecorder
    temp: _TempRestore

    @property
    def listeners(self) -> list[str]:
        return self.install.listeners


@dataclass(frozen=True, slots=True)
class _Archive:
    path: Path
    exact_label: str = "backup-freshmac-0001"
    recovery_private_key: str = "AGE-SECRET-KEY-synthetic"
    unused_code: str = "unused-code"

    def request(
        self,
        *,
        local_console: bool,
        filevault: bool,
        os_auth: bool,
        ssh: bool = False,
    ) -> RecoveryRequest:
        return RecoveryRequest(
            archive=self.path,
            exact_label=self.exact_label,
            recovery_private_key=self.recovery_private_key,
            presence=RecoveryPresenceReceipt(
                local_console=local_console,
                filevault=filevault,
                os_auth=os_auth,
                ssh=ssh,
            ),
        )


def _fresh(
    tmp_path: Path,
    *,
    fail_import: bool = False,
    fail_rollback: bool = False,
    integrity_failure: BaseException | None = None,
    provider_credentials_restored: bool = False,
    tls_credentials_restored: bool = False,
) -> tuple[_FreshHarness, _Archive]:
    archive = _Archive(tmp_path / "backup.ttbk")
    archive.path.write_bytes(b"synthetic encrypted backup archive")
    archive.path.chmod(0o600)
    install = _EmptyInstall()
    temp = _TempRestore()
    reader = _Reader(verified=object())
    switcher = _Switcher(
        install,
        fail_import=fail_import,
        fail_rollback=fail_rollback,
        provider_credentials_restored=provider_credentials_restored,
        tls_credentials_restored=tls_credentials_restored,
    )
    states = _StateRecorder()
    recovery = RecoveryBootstrap(
        install=install,
        presence_verifier=_PresenceVerifier(),
        archive_labels=_ArchiveLabels(archive.path, archive.exact_label),
        reader=reader,
        stager=_Stager(temp),
        integrity=_Integrity(integrity_failure),
        factor_verifier=_Factors(),
        switcher=switcher,
        state_recorder=states,
    )
    return _FreshHarness(recovery, install, reader, switcher, states, temp), archive


@pytest.mark.asyncio
async def test_restore_accepts_pin_code_and_starts_no_listener_early(tmp_path: Path) -> None:
    fresh, archive = _fresh(tmp_path)

    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    assert fresh.listeners == []
    with pytest.raises(PermissionError, match="restored_owner_factor"):
        await staged.activate(None)
    assert fresh.listeners == []
    assert fresh.switcher.rollbacks == [fresh.temp]

    fresh, archive = _fresh(tmp_path)
    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    receipt = await staged.activate(
        RestoredPinAndCode(pin="correct", recovery_code=archive.unused_code)
    )

    assert receipt.provider_credentials_restored is False
    assert receipt.tls_credentials_restored is False
    assert receipt.database_restored is True
    assert fresh.switcher.imports == [fresh.temp]
    assert fresh.install.empty is False


@pytest.mark.asyncio
async def test_restore_accepts_restored_passkey_branch(tmp_path: Path) -> None:
    fresh, archive = _fresh(tmp_path)
    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    receipt = await staged.activate(
        RestoredPasskey(credential_id="restored-passkey", assertion="valid")
    )

    assert receipt.database_restored is True
    assert receipt.provider_credentials_restored is False
    assert receipt.tls_credentials_restored is False


@pytest.mark.asyncio
async def test_stage_rejects_missing_physical_os_proof_before_archive_read(tmp_path: Path) -> None:
    fresh, archive = _fresh(tmp_path)

    with pytest.raises(PermissionError, match="physical_non_ssh_filevault_os_auth"):
        await fresh.recovery.stage(
            archive.request(local_console=True, filevault=False, os_auth=True)
        )

    assert fresh.reader.calls == []
    assert fresh.listeners == []
    assert fresh.install.empty is True


@pytest.mark.asyncio
async def test_activate_rolls_back_temp_restore_on_atomic_import_failure(tmp_path: Path) -> None:
    fresh, archive = _fresh(tmp_path, fail_import=True)
    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    with pytest.raises(RuntimeError, match="atomic_import_failed"):
        await staged.activate(RestoredPasskey(credential_id="restored-passkey", assertion="valid"))

    assert fresh.switcher.rollbacks == [fresh.temp]
    assert fresh.install.empty is True
    assert fresh.listeners == []


@pytest.mark.asyncio
async def test_stage_integrity_failure_wipes_temp_restore_and_preserves_primary_error(
    tmp_path: Path,
) -> None:
    fresh, archive = _fresh(
        tmp_path,
        integrity_failure=RuntimeError("integrity_failed"),
        fail_rollback=True,
    )

    with pytest.raises(RuntimeError, match="integrity_failed"):
        await fresh.recovery.stage(
            archive.request(local_console=True, filevault=True, os_auth=True)
        )

    assert fresh.switcher.rollbacks == [fresh.temp]
    latest = fresh.states.records[-1]
    assert latest.phase == "rollback_incomplete"
    assert latest.primary_error == "integrity_failed"
    assert latest.rollback_errors == ("rollback_temp_failed",)


@pytest.mark.asyncio
async def test_activate_prohibited_provider_tls_receipt_rolls_back_and_records_state(
    tmp_path: Path,
) -> None:
    fresh, archive = _fresh(
        tmp_path,
        provider_credentials_restored=True,
        tls_credentials_restored=True,
    )
    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    with pytest.raises(PermissionError, match="restore_imported_prohibited_credentials"):
        await staged.activate(RestoredPasskey(credential_id="restored-passkey", assertion="valid"))

    assert fresh.switcher.rollbacks == [fresh.temp]
    assert fresh.states.records[-1].phase == "rolled_back"


@pytest.mark.asyncio
async def test_activate_rollback_failure_preserves_factor_error_and_records_incomplete(
    tmp_path: Path,
) -> None:
    fresh, archive = _fresh(tmp_path, fail_rollback=True)
    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    with pytest.raises(PermissionError, match="restored_owner_factor"):
        await staged.activate(None)

    latest = fresh.states.records[-1]
    assert latest.phase == "rollback_incomplete"
    assert latest.primary_error == "restored_owner_factor"
    assert latest.rollback_errors == ("rollback_temp_failed",)


def _bundle() -> RecoveryKeyBundle:
    return RecoveryKeyBundle.single(
        sqlcipher_db_key=DB_KEY,
        audit_hmac_key=AUDIT_KEY,
        record_encryption_root=RECORD_ROOT,
        archive_data_key=ARCHIVE_KEY,
    )


def _pin_hmac(value: str, salt: bytes) -> str:
    payload = b"tuntun.restore.pin-code.v1:" + salt + value.encode("utf-8")
    return base64.b64encode(hmac.new(AUDIT_KEY, payload, hashlib.sha256).digest()).decode("ascii")


def _record_root_commitment() -> str:
    payload = b"tuntun.record-root-commitment.v1:records.root:root-v1"
    return base64.b64encode(hmac.new(RECORD_ROOT, payload, hashlib.sha256).digest()).decode("ascii")


def _write_sqlcipher_fixture(
    path: Path,
    *,
    include_factor_commitments: bool = True,
    passkey_public_key: bytes | None = None,
) -> None:
    database = open_sqlcipher(path, DB_KEY)
    try:
        database.execute("CREATE TABLE proof (kind TEXT PRIMARY KEY, value TEXT NOT NULL)")
        database.execute("INSERT INTO proof(kind, value) VALUES ('db', 'restored')")
        database.execute(
            "CREATE TABLE recovery_record_root_commitments "
            "(name TEXT PRIMARY KEY, key_id TEXT NOT NULL, hmac_b64 TEXT NOT NULL)"
        )
        database.execute(
            "INSERT INTO recovery_record_root_commitments(name,key_id,hmac_b64) "
            "VALUES ('records.root','root-v1',?)",
            (_record_root_commitment(),),
        )
        if include_factor_commitments:
            salt = b"S" * 16
            public_key = passkey_public_key or b"P" * 32
            database.execute(
                "CREATE TABLE owner_recovery_factors "
                "(kind TEXT NOT NULL, credential_id TEXT NOT NULL, challenge TEXT, "
                "public_key_b64 TEXT, salt_b64 TEXT, pin_hmac_b64 TEXT, "
                "recovery_code_hmac_b64 TEXT, recovery_code_used INTEGER NOT NULL DEFAULT 0)"
            )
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
            database.execute(
                "INSERT INTO owner_recovery_factors"
                "(kind,credential_id,challenge,public_key_b64,recovery_code_used) "
                "VALUES ('passkey','restored-passkey','restore-challenge-v1',?,0)",
                (base64.b64encode(public_key).decode("ascii"),),
            )
        database.commit()
    finally:
        database.close()


def _verified_restore(path: Path, bundle: RecoveryKeyBundle) -> VerifiedBackup:
    return VerifiedBackup(
        manifest=BackupManifest(
            archive_id="a" * 32,
            manifest_sha256="b" * 64,
            plaintext_sha256="c" * 64,
            total_plaintext_bytes=path.stat().st_size,
            chunk_count=1,
        ),
        path=path,
        device=path.stat().st_dev,
        inode=path.stat().st_ino,
        plaintext_bytes=path.stat().st_size,
        plaintext_sha256="c" * 64,
        recovery_key_bundle=bundle,
    )


def test_archive_label_verifier_binds_label_to_archive_manifest(tmp_path: Path) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    archive = tmp_path / "freshmac.ttbk"
    private = x25519.X25519PrivateKey.from_private_bytes(bytes(range(32)))
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    manifest = BackupWriter(archive).write(
        source_db,
        (BackupRecipient.x25519("owner-recovery", "owner-recovery", public),),
        BackupKeyBundle(archive_key=ARCHIVE_KEY, recovery_bundle=_bundle()),
    )
    verifier = BackupArchiveLabelVerifier()
    backup_id = uuid4()
    exact = (
        f"backup-{backup_id.hex[:12]}-{manifest.archive_id[:12]}-{manifest.manifest_sha256[:12]}"
    )

    verifier.require_exact(archive, exact)
    with pytest.raises(PermissionError, match="archive_label_mismatch"):
        verifier.require_exact(
            archive,
            f"backup-{backup_id.hex[:12]}-{manifest.archive_id[:12]}-{'0' * 12}",
        )


@pytest.mark.asyncio
async def test_recovery_stager_rejects_unknown_and_prohibited_key_material_without_staging(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    provider = InMemorySecretProvider()
    unknown = RecoveryKeyBundle(
        sqlcipher_db_key=BackupKeyMaterial("sqlcipher.database", "root-v1", DB_KEY),
        audit_hmac_keys=(BackupKeyMaterial("audit.unknown", "hmac-v1", AUDIT_KEY),),
        record_encryption_roots=(BackupKeyMaterial("records.root", "root-v1", RECORD_ROOT),),
        archive_data_key=BackupKeyMaterial("backup.archive", "archive-data-v1", ARCHIVE_KEY),
    )
    prohibited = RecoveryKeyBundle(
        sqlcipher_db_key=BackupKeyMaterial("sqlcipher.database", "root-v1", DB_KEY),
        audit_hmac_keys=(BackupKeyMaterial("audit.hmac", "hmac-v1", AUDIT_KEY),),
        record_encryption_roots=(
            BackupKeyMaterial("passkey.private", "passkey-private-v1", RECORD_ROOT),
        ),
        archive_data_key=BackupKeyMaterial("backup.archive", "archive-data-v1", ARCHIVE_KEY),
    )
    stager = KeychainRecoveryStager(secret_provider=provider)

    for bundle in (unknown, prohibited):
        with pytest.raises(PermissionError, match="restore_.*key_material"):
            await stager.decrypt_private(_verified_restore(source_db, bundle))

    assert repr(provider) == "InMemorySecretProvider(entries=0)"


@pytest.mark.asyncio
async def test_recovery_stager_rejects_provider_named_material_as_prohibited(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    provider = InMemorySecretProvider()
    prohibited = RecoveryKeyBundle(
        sqlcipher_db_key=BackupKeyMaterial("sqlcipher.database", "root-v1", DB_KEY),
        audit_hmac_keys=(BackupKeyMaterial("audit.hmac", "hmac-v1", AUDIT_KEY),),
        record_encryption_roots=(
            BackupKeyMaterial("openai.provider_credentials", "root-v1", RECORD_ROOT),
        ),
        archive_data_key=BackupKeyMaterial("backup.archive", "archive-data-v1", ARCHIVE_KEY),
    )

    with pytest.raises(PermissionError, match="restore_prohibited_key_material"):
        await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
            _verified_restore(source_db, prohibited)
        )

    assert repr(provider) == "InMemorySecretProvider(entries=0)"


@pytest.mark.asyncio
async def test_recovery_stager_does_not_overwrite_local_backup_slot_with_archive_key(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )

    assert all(
        (secret.target_service, secret.target_account) != SECRET_IDS["backup"]
        for secret in temp.staged_secrets
    )


@pytest.mark.asyncio
async def test_restored_owner_factor_verifier_requires_restored_db_commitments(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db, include_factor_commitments=False)
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )

    verified = await RestoredOwnerFactorVerifier(database_opener=open_sqlcipher).verify_restored(
        RestoredPinAndCode(pin="000000", recovery_code="unused-code-1"),
        temp,
    )

    assert verified is False


@pytest.mark.asyncio
async def test_restored_owner_factor_verifier_accepts_signed_restored_passkey(
    tmp_path: Path,
) -> None:
    private = ed25519.Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db, passkey_public_key=public)
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    challenge = "restore-challenge-v1"
    signature = private.sign(b"tuntun.restore.passkey.v1:" + challenge.encode("utf-8"))

    verifier = RestoredOwnerFactorVerifier(database_opener=open_sqlcipher)
    verified = await verifier.verify_restored(
        RestoredPasskey(
            credential_id="restored-passkey",
            challenge=challenge,
            signature_b64=base64.b64encode(signature).decode("ascii"),
        ),
        temp,
    )
    stale = await verifier.verify_restored(
        RestoredPasskey(
            credential_id="restored-passkey",
            challenge="stale-challenge",
            signature_b64=base64.b64encode(signature).decode("ascii"),
        ),
        temp,
    )

    assert verified is True
    assert stale is False


@pytest.mark.asyncio
async def test_keychain_restore_switcher_replays_crash_journal_and_wipes_partial_imports(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    journal = tmp_path / "fresh" / "restore-journal.json"
    switcher = KeychainRestoreSwitcher(
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        crash_after_phase="secrets_imported",
        local_backup_slot_key_source=lambda: b"L" * 32,
    )

    with pytest.raises(RuntimeError, match="injected_restore_crash"):
        await switcher.atomic_import_without_provider_or_tls(temp)

    assert journal.exists()
    assert target_db.exists()
    assert provider.exists(*SECRET_IDS["database"])

    restarted = KeychainRestoreSwitcher(
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    await restarted.rollback_incomplete_restore()

    assert not journal.exists()
    assert not target_db.exists()
    assert not provider.exists(*SECRET_IDS["database"])
    assert not provider.exists(*SECRET_IDS["audit"])
    assert not provider.exists(*SECRET_IDS["records"])


@pytest.mark.asyncio
async def test_keychain_restore_switcher_journal_survives_partial_writes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    journal = tmp_path / "fresh" / "restore-journal.json"
    switcher = KeychainRestoreSwitcher(
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        crash_after_phase="prepared",
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    real_write = os.write

    def partial_write(descriptor: int, data: bytes) -> int:
        return real_write(descriptor, data[: max(1, min(len(data), 7))])

    monkeypatch.setattr(recovery_module.os, "write", partial_write)

    with pytest.raises(RuntimeError, match="injected_restore_crash"):
        await switcher.atomic_import_without_provider_or_tls(temp)

    assert recovery_module.json.loads(journal.read_text())["phase"] == "prepared"


@pytest.mark.asyncio
async def test_production_adapters_restore_fresh_mac_and_reopen_db_audit_records(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    recipient_private = x25519.X25519PrivateKey.from_private_bytes(bytes(range(32)))
    recipient_public = recipient_private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    archive = tmp_path / "freshmac.ttbk"
    manifest = BackupWriter(archive).write(
        source_db,
        (BackupRecipient.x25519("owner-recovery", "owner-recovery", recipient_public),),
        BackupKeyBundle(archive_key=ARCHIVE_KEY, recovery_bundle=_bundle()),
    )
    backup_id = uuid4()
    exact_label = (
        f"backup-{backup_id.hex[:12]}-{manifest.archive_id[:12]}-{manifest.manifest_sha256[:12]}"
    )
    provider = InMemorySecretProvider()
    state = InMemoryOwnerRecoveryStateRepository()
    target_db = tmp_path / "fresh-install" / "database.sqlcipher"
    bootstrap = RecoveryBootstrap(
        install=MacOSEmptyInstallDetector(
            secret_provider=provider,
            database_path=target_db,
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
        stager=KeychainRecoveryStager(secret_provider=provider),
        integrity=RecoveryIntegrityVerifier(
            database_opener=open_sqlcipher,
            engine_factory=create_sqlcipher_engine,
        ),
        factor_verifier=RestoredOwnerFactorVerifier(database_opener=open_sqlcipher),
        switcher=KeychainRestoreSwitcher(
            secret_provider=provider,
            database_path=target_db,
            local_backup_slot_key_source=lambda: b"L" * 32,
        ),
        state_recorder=state,
    )

    staged = await bootstrap.stage(
        RecoveryRequest(
            archive=archive,
            exact_label=exact_label,
            recovery_private_key=age_secret_key_from_private_bytes(bytes(range(32))),
            presence=RecoveryPresenceReceipt(
                local_console=True,
                filevault=True,
                os_auth=True,
            ),
        )
    )
    receipt = await staged.activate(RestoredPinAndCode(pin="000000", recovery_code="unused-code-1"))

    assert receipt.database_restored is True
    assert receipt.provider_credentials_restored is False
    assert receipt.tls_credentials_restored is False
    assert provider.get(*SECRET_IDS["database"]) == DB_KEY
    assert provider.get(*SECRET_IDS["audit"]) == AUDIT_KEY
    assert provider.get(*SECRET_IDS["backup"]) == b"L" * 32
    assert provider.get(*SECRET_IDS["records"]) == RECORD_ROOT
    assert not provider.exists(*SECRET_IDS["openai"])
    assert not provider.exists(*SECRET_IDS["qwen"])
    assert not provider.exists(*SECRET_IDS["edge_ca"])
    restored = open_sqlcipher(target_db, DB_KEY)
    try:
        assert (
            restored.execute("SELECT value FROM proof WHERE kind='db'").fetchone()[0] == "restored"
        )
    finally:
        restored.close()
    assert state.records[-1].phase == "activated"


def test_empty_install_detector_rejects_tls_private_credentials(tmp_path: Path) -> None:
    provider = InMemorySecretProvider()
    provider.set("tuntun.household.tls", "private-v1", b"T" * 32)
    detector = MacOSEmptyInstallDetector(
        secret_provider=provider,
        database_path=tmp_path / "fresh" / "database.sqlcipher",
    )

    with pytest.raises(PermissionError, match="empty_install_required"):
        detector.require_empty()


@pytest.mark.asyncio
async def test_production_presence_adapter_fails_closed_and_never_claims_real_ceremony() -> None:
    verifier = MacOSRecoveryPresenceVerifier(
        system_name="Darwin",
        ssh_environ={"SSH_CONNECTION": "client server"},
        console_user="owner",
        filevault_status="FileVault is On.",
        os_authenticated=True,
    )

    with pytest.raises(PermissionError, match="physical_non_ssh_filevault_os_auth"):
        await verifier.require_physical_non_ssh_filevault_os_auth(
            RecoveryPresenceReceipt(
                local_console=True,
                filevault=True,
                os_auth=True,
                ssh=False,
            )
        )

    assert verifier.real_physical_ceremony_claimed is False


def test_macos_local_authentication_prompts_device_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Context:
        def __init__(self) -> None:
            self.prompted = False

        def canEvaluatePolicy_error_(self, policy: object, error: object) -> bool:
            return policy == "device-owner"

        def evaluatePolicy_localizedReason_reply_(
            self,
            policy: object,
            reason: str,
            reply: object,
        ) -> None:
            self.prompted = policy == "device-owner" and "TunTun recovery" in reason
            reply(True, None)

    context = _Context()

    class _ContextFactory:
        @classmethod
        def alloc(cls) -> object:
            return cls()

        def init(self) -> _Context:
            return context

    fake_local_auth = types.SimpleNamespace(
        LAContext=_ContextFactory,
        LAPolicyDeviceOwnerAuthentication="device-owner",
    )
    monkeypatch.setitem(sys.modules, "LocalAuthentication", fake_local_auth)

    assert recovery_module._macos_local_authentication() is True
    assert context.prompted is True


def test_macos_presence_probes_execute_only_fixed_system_binaries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[tuple[str, ...], object]] = []

    def run(argv: tuple[str, ...], **kwargs: object) -> object:
        calls.append((argv, kwargs.get("stdin")))
        stdout = "owner\n" if argv[0] == "/usr/bin/stat" else "FileVault is On.\n"
        return types.SimpleNamespace(stdout=stdout)

    monkeypatch.setattr(recovery_module.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(recovery_module.subprocess, "run", run)

    assert recovery_module._macos_console_user() == "owner"
    assert recovery_module._macos_filevault_status() == "FileVault is On."
    assert [argv[0] for argv, _ in calls] == ["/usr/bin/stat", "/usr/bin/fdesetup"]
    assert all(stdin is recovery_module.subprocess.DEVNULL for _, stdin in calls)
