from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.services.data_lifecycle.backup import age_secret_key_from_private_bytes
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupKeyBundle,
    BackupRecipient,
    BackupWriter,
    RecoveryKeyBundle,
)
from tuntun_core.services.data_lifecycle.recovery import (
    BackupArchiveLabelVerifier,
    BackupArchiveRecoveryReader,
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


class _Integrity:
    def __init__(self, fail_with: BaseException | None = None) -> None:
        self.fail_with = fail_with
        self.calls: list[_TempRestore] = []

    async def verify_database_keys_segments(self, temp: _TempRestore) -> None:
        self.calls.append(temp)
        if self.fail_with is not None:
            raise self.fail_with


class _Factors:
    async def verify_restored(self, factor: object, temp: _TempRestore) -> bool:
        if type(factor) is RestoredPinAndCode:
            return factor.pin == "correct" and factor.recovery_code == temp.unused_recovery_code
        if type(factor) is RestoredPasskey:
            return factor.credential_id == temp.restored_passkey_id and factor.assertion == "valid"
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
        temp: _TempRestore,
    ) -> RestoreReceipt:
        self.imports.append(temp)
        if self.fail_import:
            raise RuntimeError("atomic_import_failed")
        self.install.empty = False
        return RestoreReceipt(
            provider_credentials_restored=self.provider_credentials_restored,
            tls_credentials_restored=self.tls_credentials_restored,
            database_restored=True,
        )

    async def rollback_temp_keys_and_data(self, temp: _TempRestore) -> None:
        self.rollbacks.append(temp)
        if self.fail_rollback:
            raise RuntimeError("rollback_temp_failed")
        self.install.empty = True
        self.install.listeners.clear()


class _StateRecorder:
    def __init__(self) -> None:
        self.records: list[object] = []

    async def record(self, state: object) -> None:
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


def _write_sqlcipher_fixture(path: Path) -> None:
    database = open_sqlcipher(path, DB_KEY)
    try:
        database.execute("CREATE TABLE proof (kind TEXT PRIMARY KEY, value TEXT NOT NULL)")
        database.execute("INSERT INTO proof(kind, value) VALUES ('db', 'restored')")
    finally:
        database.close()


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
    BackupWriter(archive).write(
        source_db,
        (BackupRecipient.x25519("owner-recovery", "owner-recovery", recipient_public),),
        BackupKeyBundle(archive_key=ARCHIVE_KEY, recovery_bundle=_bundle()),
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
        integrity=RecoveryIntegrityVerifier(),
        factor_verifier=RestoredOwnerFactorVerifier(),
        switcher=KeychainRestoreSwitcher(
            secret_provider=provider,
            database_path=target_db,
        ),
        state_recorder=state,
    )

    staged = await bootstrap.stage(
        RecoveryRequest(
            archive=archive,
            exact_label="backup-freshmac-0001",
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
