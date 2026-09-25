from __future__ import annotations

import base64
import contextlib
import hashlib
import hmac
import json
import multiprocessing
import os
import sys
import time
import types
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import cbor2
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, x25519
from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
from tuntun_core.adapters.sqlcipher import restore_ownership
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.fresh_mac_restore import SqlCipherFreshMacRestoreBoundary
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.api.auth_dtos import PasskeyAssertionApi
from tuntun_core.deploy.ownership_store import OwnershipStore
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
    VerifiedBackupStagedSnapshot,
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
from tuntun_core.services.storage_time import utc_storage

DB_KEY = bytes(range(1, 33))
AUDIT_KEY = bytes(range(34, 66))
RECORD_ROOT = bytes(range(67, 99))
ARCHIVE_KEY = bytes(range(100, 132))
WEBAUTHN_RP_ID = "localhost"
WEBAUTHN_ORIGIN = "http://localhost:8787"
WEBAUTHN_USER_HANDLE = bytes.fromhex("11" * 32)
WEBAUTHN_CREDENTIAL_ID = bytes(range(1, 33))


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


@pytest.mark.asyncio
async def test_recovery_lock_spans_empty_check_stage_and_activation(
    tmp_path: Path,
) -> None:
    fresh, archive = _fresh(tmp_path)
    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    with pytest.raises(PermissionError, match="recovery_already_running"):
        await fresh.recovery.stage(
            archive.request(local_console=True, filevault=True, os_auth=True)
        )

    assert fresh.install.require_empty_calls == 1
    with pytest.raises(PermissionError, match="restored_owner_factor"):
        await staged.activate(None)

    staged_again = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )
    receipt = await staged_again.activate(
        RestoredPinAndCode(pin="correct", recovery_code=archive.unused_code)
    )

    assert receipt.database_restored is True


@pytest.mark.asyncio
async def test_staged_restore_abort_rolls_back_and_releases_recovery_lock(
    tmp_path: Path,
) -> None:
    fresh, archive = _fresh(tmp_path)
    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    with pytest.raises(PermissionError, match="recovery_already_running"):
        await fresh.recovery.stage(
            archive.request(local_console=True, filevault=True, os_auth=True)
        )

    await staged.abort()
    staged_again = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    assert fresh.switcher.rollbacks == [fresh.temp]
    await staged_again.abort()
    assert fresh.switcher.rollbacks == [fresh.temp, fresh.temp]


@pytest.mark.asyncio
async def test_stage_reconciles_incomplete_restore_before_empty_check(
    tmp_path: Path,
) -> None:
    fresh, archive = _fresh(tmp_path)
    fresh.install.empty = False

    staged = await fresh.recovery.stage(
        archive.request(local_console=True, filevault=True, os_auth=True)
    )

    assert fresh.install.require_empty_calls == 1
    await staged.abort()


def _wait_until_exists(path: Path, process: multiprocessing.Process) -> None:
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if path.exists():
            return
        if process.exitcode is not None:
            raise AssertionError(f"lock holder exited early with status {process.exitcode}")
        time.sleep(0.02)
    raise AssertionError("lock holder did not become ready")


def _hold_file_recovery_lock(lock_path: Path, ready: Path, release: Path) -> None:
    lease = recovery_module.FileRecoveryLock(lock_path).acquire()
    try:
        ready.write_text("ready", encoding="utf-8")
        while not release.exists():
            time.sleep(0.02)
    finally:
        lease.release()


def test_file_recovery_lock_blocks_other_processes_and_releases_on_exit(tmp_path: Path) -> None:
    lock_path = tmp_path / "fresh" / "owner-recovery.lock"
    ready = tmp_path / "holder-ready"
    release = tmp_path / "holder-release"
    context = multiprocessing.get_context("fork")
    process = context.Process(
        target=_hold_file_recovery_lock,
        args=(lock_path, ready, release),
    )
    process.start()
    try:
        _wait_until_exists(ready, process)
        with pytest.raises(PermissionError, match="recovery_already_running"):
            recovery_module.FileRecoveryLock(lock_path).acquire()
        release.write_text("release", encoding="utf-8")
        process.join(timeout=5)
        assert process.exitcode == 0
        lease = recovery_module.FileRecoveryLock(lock_path).acquire()
        lease.release()
    finally:
        if process.is_alive():
            process.kill()
            process.join(timeout=5)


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


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _json_bytes(payload: dict[str, object]) -> bytes:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _client_data(*, challenge: bytes, origin: str = WEBAUTHN_ORIGIN) -> bytes:
    return _json_bytes(
        {
            "type": "webauthn.get",
            "challenge": _b64url(challenge),
            "origin": origin,
            "crossOrigin": False,
        }
    )


def _cose_p256_public_key(private_key: ec.EllipticCurvePrivateKey) -> bytes:
    numbers = private_key.public_key().public_numbers()
    return cbor2.dumps(
        {
            1: 2,
            3: -7,
            -1: 1,
            -2: numbers.x.to_bytes(32, "big"),
            -3: numbers.y.to_bytes(32, "big"),
        }
    )


def _passkey_assertion(
    *,
    private_key: ec.EllipticCurvePrivateKey,
    challenge: bytes,
    origin: str = WEBAUTHN_ORIGIN,
    user_handle: bytes | None = WEBAUTHN_USER_HANDLE,
    sign_count: int = 2,
) -> PasskeyAssertionApi:
    client_data_json = _client_data(challenge=challenge, origin=origin)
    authenticator_data = (
        hashlib.sha256(WEBAUTHN_RP_ID.encode("ascii")).digest()
        + bytes([0x05])
        + sign_count.to_bytes(4, "big")
    )
    signature = private_key.sign(
        authenticator_data + hashlib.sha256(client_data_json).digest(),
        ec.ECDSA(hashes.SHA256()),
    )
    return PasskeyAssertionApi(
        credential_id_b64=_b64(WEBAUTHN_CREDENTIAL_ID),
        client_data_json_b64=_b64(client_data_json),
        authenticator_data_b64=_b64(authenticator_data),
        signature_b64=_b64(signature),
        user_handle_b64=_b64(user_handle) if user_handle is not None else None,
    )


def _write_webauthn_credentials(
    database: Any,
    *,
    private_key: ec.EllipticCurvePrivateKey,
    current_sign_count: int = 0,
) -> None:
    database.execute(
        "CREATE TABLE webauthn_credentials "
        "(id TEXT PRIMARY KEY, household_id TEXT NOT NULL, subject_id TEXT NOT NULL, "
        "capability TEXT NOT NULL, credential_id_bytes BLOB NOT NULL, "
        "credential_id_sha256 BLOB NOT NULL, public_key_cose BLOB NOT NULL, "
        "user_handle BLOB NOT NULL, sign_count INTEGER NOT NULL, transports_json TEXT NOT NULL, "
        "rp_id TEXT NOT NULL, origin TEXT NOT NULL, owner_generation INTEGER NOT NULL, "
        "profile_version INTEGER NOT NULL, credential_version INTEGER NOT NULL, "
        "aaguid TEXT NOT NULL, "
        "attestation_format TEXT NOT NULL, device_type TEXT NOT NULL, backed_up INTEGER NOT NULL, "
        "created_at TEXT NOT NULL, last_used_at TEXT, revoked_at TEXT)"
    )
    database.execute(
        "CREATE TABLE webauthn_challenges "
        "(id TEXT PRIMARY KEY, purpose TEXT NOT NULL, challenge_bytes BLOB NOT NULL, "
        "challenge_sha256 BLOB NOT NULL, public_key_options_json BLOB NOT NULL, "
        "binding_json BLOB, binding_hmac_key_id TEXT, binding_hmac BLOB, "
        "snapshot_hmac_key_id TEXT NOT NULL, snapshot_hmac BLOB NOT NULL, "
        "household_id TEXT NOT NULL, subject_id TEXT, credential_id TEXT, "
        "prepared_mutation_id TEXT, auth_grant_id TEXT, admin_session_id TEXT, "
        "idempotency_key TEXT, access_mode TEXT NOT NULL, rp_id TEXT NOT NULL, "
        "origin TEXT NOT NULL, "
        "capability TEXT, owner_generation INTEGER NOT NULL, profile_version INTEGER NOT NULL, "
        "session_version INTEGER, issued_at TEXT NOT NULL, expires_at TEXT NOT NULL, "
        "consumed_at TEXT)"
    )
    now = datetime(2026, 1, 1, tzinfo=UTC)
    database.execute(
        "INSERT INTO webauthn_credentials "
        "(id,household_id,subject_id,capability,credential_id_bytes,credential_id_sha256,"
        "public_key_cose,user_handle,sign_count,transports_json,rp_id,origin,owner_generation,"
        "profile_version,credential_version,aaguid,attestation_format,device_type,backed_up,"
        "created_at,last_used_at,revoked_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            "00000000-0000-0000-0000-000000000003",
            "00000000-0000-0000-0000-000000000001",
            "00000000-0000-0000-0000-000000000002",
            "owner_admin",
            WEBAUTHN_CREDENTIAL_ID,
            hashlib.sha256(WEBAUTHN_CREDENTIAL_ID).digest(),
            _cose_p256_public_key(private_key),
            WEBAUTHN_USER_HANDLE,
            current_sign_count,
            '["internal"]',
            WEBAUTHN_RP_ID,
            WEBAUTHN_ORIGIN,
            1,
            1,
            1,
            "00000000-0000-0000-0000-000000000000",
            "none",
            "single_device",
            1,
            utc_storage(now),
            None,
            None,
        ),
    )


def _write_sqlcipher_fixture(
    path: Path,
    *,
    proof_value: str = "restored",
    include_factor_commitments: bool = True,
    passkey_public_key: bytes | None = None,
    passkey_private_key: ec.EllipticCurvePrivateKey | None = None,
    webauthn_current_sign_count: int = 0,
) -> None:
    database = open_sqlcipher(path, DB_KEY)
    try:
        database.execute("CREATE TABLE proof (kind TEXT PRIMARY KEY, value TEXT NOT NULL)")
        database.execute("INSERT INTO proof(kind, value) VALUES ('db', ?)", (proof_value,))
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
        if passkey_private_key is not None:
            _write_webauthn_credentials(
                database,
                private_key=passkey_private_key,
                current_sign_count=webauthn_current_sign_count,
            )
        database.commit()
    finally:
        database.close()


def _read_sqlcipher_fixture_proof(path: Path) -> tuple[str, ...]:
    database = open_sqlcipher(path, DB_KEY)
    try:
        rows = database.execute("SELECT value FROM proof ORDER BY value").fetchall()
        database.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    finally:
        database.close()
    return tuple(str(row[0]) for row in rows)


def _verified_restore(path: Path, bundle: RecoveryKeyBundle) -> VerifiedBackup:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    identity = path.stat()
    return VerifiedBackup(
        manifest=BackupManifest(
            archive_id="a" * 32,
            manifest_sha256="b" * 64,
            plaintext_sha256=digest,
            total_plaintext_bytes=len(raw),
            chunk_count=1,
        ),
        path=path,
        device=identity.st_dev,
        inode=identity.st_ino,
        plaintext_bytes=len(raw),
        plaintext_sha256=digest,
        recovery_key_bundle=bundle,
    )


async def _crashed_restore_with_signed_journal(
    tmp_path: Path,
) -> tuple[InMemorySecretProvider, Path, Path]:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    journal = tmp_path / "fresh" / "restore-journal.json"
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        crash_after_phase="secrets_imported",
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    with pytest.raises(RuntimeError, match="injected_restore_crash"):
        await switcher.atomic_import_without_provider_or_tls(temp)
    return provider, target_db, journal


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
async def test_restored_pin_recovery_code_is_single_use_and_atomically_consumed(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    verifier = RestoredOwnerFactorVerifier(database_opener=open_sqlcipher)
    factor = RestoredPinAndCode(pin="000000", recovery_code="unused-code-1")

    verified = await verifier.verify_restored(factor, temp)
    replayed = await verifier.verify_restored(factor, temp)

    database = open_sqlcipher(source_db, DB_KEY)
    try:
        used = database.execute(
            "SELECT recovery_code_used FROM owner_recovery_factors WHERE kind='pin_recovery_code'"
        ).fetchone()[0]
    finally:
        database.close()

    assert verified is True
    assert replayed is False
    assert used == 1


@pytest.mark.asyncio
async def test_restored_owner_factor_verifier_rejects_legacy_static_ed25519_passkey(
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

    assert verified is False
    assert stale is False


@pytest.mark.asyncio
async def test_recovery_integrity_prepares_fresh_restore_bound_webauthn_challenge(
    tmp_path: Path,
) -> None:
    private = ec.generate_private_key(ec.SECP256R1())
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db, passkey_private_key=private)
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )

    await RecoveryIntegrityVerifier(
        database_opener=open_sqlcipher,
        engine_factory=create_sqlcipher_engine,
    ).verify_database_keys_segments(temp)

    database = open_sqlcipher(source_db, DB_KEY)
    try:
        row = database.execute(
            "SELECT purpose,challenge_bytes,binding_json,binding_hmac,"
            "snapshot_hmac,consumed_at FROM webauthn_challenges"
        ).fetchone()
    finally:
        database.close()

    assert row is not None
    purpose, challenge, binding_json, binding_hmac, snapshot_hmac, consumed_at = row
    binding = json.loads(binding_json)
    assert purpose == "restore"
    assert challenge == temp.restored_passkey_challenge
    assert binding["action"] == "tuntun.owner-recovery.restore.v1"
    assert binding["restore_id"] == temp.restore_id
    assert binding["archive_id"] == temp.verified.manifest.archive_id
    assert binding["manifest_sha256"] == temp.verified.manifest.manifest_sha256
    assert binding["database_snapshot"]["device"] == temp.verified.device
    assert binding["database_snapshot"]["inode"] == temp.verified.inode
    assert len(binding_hmac) == 32
    assert len(snapshot_hmac) == 32
    assert consumed_at is None


@pytest.mark.asyncio
async def test_restored_passkey_uses_production_webauthn_once_and_updates_counter(
    tmp_path: Path,
) -> None:
    private = ec.generate_private_key(ec.SECP256R1())
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db, passkey_private_key=private)
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    await RecoveryIntegrityVerifier(
        database_opener=open_sqlcipher,
        engine_factory=create_sqlcipher_engine,
    ).verify_database_keys_segments(temp)
    assertion = _passkey_assertion(
        private_key=private,
        challenge=temp.restored_passkey_challenge,
        sign_count=2,
    )
    factor = RestoredPasskey(credential_id=assertion.credential_id_b64, assertion=assertion)
    verifier = RestoredOwnerFactorVerifier(database_opener=open_sqlcipher)

    verified = await verifier.verify_restored(factor, temp)
    replayed = await verifier.verify_restored(factor, temp)

    database = open_sqlcipher(source_db, DB_KEY)
    try:
        consumed_at = database.execute(
            "SELECT consumed_at FROM webauthn_challenges WHERE purpose='restore'"
        ).fetchone()[0]
        sign_count = database.execute(
            "SELECT sign_count FROM webauthn_credentials WHERE credential_id_sha256=?",
            (hashlib.sha256(WEBAUTHN_CREDENTIAL_ID).digest(),),
        ).fetchone()[0]
    finally:
        database.close()

    assert verified is True
    assert replayed is False
    assert type(consumed_at) is str and consumed_at
    assert sign_count == 2


@pytest.mark.asyncio
async def test_restored_passkey_rejects_restore_binding_substitution_without_consuming(
    tmp_path: Path,
) -> None:
    private = ec.generate_private_key(ec.SECP256R1())
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db, passkey_private_key=private)
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    await RecoveryIntegrityVerifier(
        database_opener=open_sqlcipher,
        engine_factory=create_sqlcipher_engine,
    ).verify_database_keys_segments(temp)
    assertion = _passkey_assertion(
        private_key=private,
        challenge=temp.restored_passkey_challenge,
        sign_count=2,
    )
    database = open_sqlcipher(source_db, DB_KEY)
    try:
        binding = json.loads(
            database.execute(
                "SELECT binding_json FROM webauthn_challenges WHERE purpose='restore'"
            ).fetchone()[0]
        )
        binding["manifest_sha256"] = "0" * 64
        database.execute(
            "UPDATE webauthn_challenges SET binding_json=? WHERE purpose='restore'",
            (_json_bytes(binding),),
        )
        database.commit()
    finally:
        database.close()

    verified = await RestoredOwnerFactorVerifier(database_opener=open_sqlcipher).verify_restored(
        RestoredPasskey(credential_id=assertion.credential_id_b64, assertion=assertion),
        temp,
    )

    database = open_sqlcipher(source_db, DB_KEY)
    try:
        consumed_at = database.execute(
            "SELECT consumed_at FROM webauthn_challenges WHERE purpose='restore'"
        ).fetchone()[0]
    finally:
        database.close()

    assert verified is False
    assert consumed_at is None


@pytest.mark.parametrize(
    "scenario",
    ("stale_challenge", "wrong_origin", "wrong_user_handle", "counter_replay"),
)
@pytest.mark.asyncio
async def test_restored_passkey_rejects_invalid_production_webauthn_assertions_without_consuming(
    tmp_path: Path,
    scenario: str,
) -> None:
    private = ec.generate_private_key(ec.SECP256R1())
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(
        source_db,
        passkey_private_key=private,
        webauthn_current_sign_count=2 if scenario == "counter_replay" else 0,
    )
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    await RecoveryIntegrityVerifier(
        database_opener=open_sqlcipher,
        engine_factory=create_sqlcipher_engine,
    ).verify_database_keys_segments(temp)
    assertion = _passkey_assertion(
        private_key=private,
        challenge=b"wrong-restore-challenge-000001"
        if scenario == "stale_challenge"
        else temp.restored_passkey_challenge,
        origin="https://evil.example" if scenario == "wrong_origin" else WEBAUTHN_ORIGIN,
        user_handle=bytes.fromhex("22" * 32)
        if scenario == "wrong_user_handle"
        else WEBAUTHN_USER_HANDLE,
        sign_count=2,
    )

    verified = await RestoredOwnerFactorVerifier(database_opener=open_sqlcipher).verify_restored(
        RestoredPasskey(credential_id=assertion.credential_id_b64, assertion=assertion),
        temp,
    )

    database = open_sqlcipher(source_db, DB_KEY)
    try:
        consumed_at = database.execute(
            "SELECT consumed_at FROM webauthn_challenges WHERE purpose='restore'"
        ).fetchone()[0]
    finally:
        database.close()

    assert verified is False
    assert consumed_at is None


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
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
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
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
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
async def test_keychain_restore_switcher_recovers_crash_after_staging_unlink_before_journal_delete(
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
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    real_unlink_if_named = VerifiedBackupStagedSnapshot.unlink_if_named

    def crash_after_staging_unlink(
        staging_database: VerifiedBackupStagedSnapshot,
    ) -> None:
        real_unlink_if_named(staging_database)
        assert not staging_database.path.exists()
        raise recovery_module._InjectedRestoreCrash("injected_restore_crash")

    monkeypatch.setattr(
        VerifiedBackupStagedSnapshot,
        "unlink_if_named",
        crash_after_staging_unlink,
    )

    with pytest.raises(RuntimeError, match="injected_restore_crash"):
        await switcher.atomic_import_without_provider_or_tls(temp)

    payload = json.loads(journal.read_text(encoding="utf-8"))
    staging_database = Path(str(payload["staging_database"]))
    assert payload["phase"] == "secrets_imported"
    assert not staging_database.exists()
    assert target_db.stat().st_nlink == 1
    assert provider.exists(*SECRET_IDS["database"])

    restarted = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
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
    assert not provider.exists(*SECRET_IDS["backup"])


@pytest.mark.asyncio
async def test_rollback_temp_restore_preserves_foreign_target_without_verified_journal(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    provider = InMemorySecretProvider()
    provider.set(*SECRET_IDS["database"], b"F" * 32)
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    target_db.parent.mkdir(mode=0o700)
    target_db.write_bytes(b"foreign database")
    target_db.chmod(0o600)
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=tmp_path / "fresh" / "restore-journal.json",
    )

    await switcher.rollback_temp_keys_and_data(temp)

    assert target_db.read_bytes() == b"foreign database"
    assert provider.get(*SECRET_IDS["database"]) == b"F" * 32
    assert all(
        not provider.exists(secret.staging_service, secret.staging_account)
        for secret in temp.staged_secrets
    )


@pytest.mark.asyncio
async def test_rollback_rejects_forged_open_journal_without_deleting_foreign_state(
    tmp_path: Path,
) -> None:
    provider = InMemorySecretProvider()
    provider.set(*SECRET_IDS["database"], b"F" * 32)
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    journal = tmp_path / "fresh" / "restore-journal.json"
    target_db.parent.mkdir(mode=0o700)
    target_db.write_bytes(b"foreign database")
    target_db.chmod(0o600)
    journal.write_text(
        json.dumps(
            {
                "database_path": str(target_db),
                "imported_secrets": [list(SECRET_IDS["database"])],
                "phase": "secrets_imported",
                "staged_secrets": [],
                "staging_database": None,
            }
        ),
        encoding="utf-8",
    )
    journal.chmod(0o600)
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
    )

    with pytest.raises(PermissionError, match="restore_journal_invalid"):
        await switcher.rollback_incomplete_restore()

    assert target_db.read_bytes() == b"foreign database"
    assert provider.get(*SECRET_IDS["database"]) == b"F" * 32
    assert journal.exists()


@pytest.mark.parametrize("tamper", ("invalid_phase", "path_substitution"))
@pytest.mark.asyncio
async def test_rollback_incomplete_restore_rejects_signed_journal_tampering_without_deleting(
    tmp_path: Path,
    tamper: str,
) -> None:
    provider, target_db, journal = await _crashed_restore_with_signed_journal(tmp_path)
    original_database_secret = provider.get(*SECRET_IDS["database"])
    payload = json.loads(journal.read_text(encoding="utf-8"))
    if tamper == "invalid_phase":
        payload["phase"] = "activated"
    else:
        foreign_db = tmp_path / "fresh" / "foreign.sqlcipher"
        foreign_db.write_bytes(b"foreign database")
        foreign_db.chmod(0o600)
        payload["database_path"] = str(foreign_db)
    journal.write_text(json.dumps(payload), encoding="utf-8")
    journal.chmod(0o600)

    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
    )
    with pytest.raises(PermissionError, match="restore_journal_invalid"):
        await switcher.rollback_incomplete_restore()

    assert target_db.exists()
    assert provider.get(*SECRET_IDS["database"]) == original_database_secret


@pytest.mark.asyncio
async def test_rollback_incomplete_restore_rejects_secret_substitution_before_db_unlink(
    tmp_path: Path,
) -> None:
    provider, target_db, journal = await _crashed_restore_with_signed_journal(tmp_path)
    provider.set(*SECRET_IDS["database"], b"F" * 32)
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
    )

    with pytest.raises(PermissionError, match="restore_journal_invalid"):
        await switcher.rollback_incomplete_restore()

    assert target_db.exists()
    assert provider.get(*SECRET_IDS["database"]) == b"F" * 32
    assert journal.exists()


@pytest.mark.asyncio
async def test_rollback_incomplete_restore_replay_is_noop_after_owned_cleanup(
    tmp_path: Path,
) -> None:
    provider, target_db, journal = await _crashed_restore_with_signed_journal(tmp_path)
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
    )

    await switcher.rollback_incomplete_restore()
    await switcher.rollback_incomplete_restore()

    assert not journal.exists()
    assert not target_db.exists()
    assert not provider.exists(*SECRET_IDS["database"])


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
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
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


def _resign_recovery_journal(payload: dict[str, object]) -> dict[str, object]:
    payload.pop("journal_hmac_b64", None)
    payload["journal_hmac_b64"] = recovery_module._journal_hmac_b64(payload, AUDIT_KEY)
    return payload


@pytest.mark.asyncio
async def test_rollback_rejects_symlinked_restore_journal_without_cleanup(
    tmp_path: Path,
) -> None:
    provider, target_db, journal = await _crashed_restore_with_signed_journal(tmp_path)
    linked_payload = tmp_path / "attacker-journal.json"
    linked_payload.write_bytes(journal.read_bytes())
    linked_payload.chmod(0o600)
    journal.unlink()
    journal.symlink_to(linked_payload)
    original_database_secret = provider.get(*SECRET_IDS["database"])
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
    )

    with pytest.raises(PermissionError, match="restore_journal_invalid"):
        await switcher.rollback_incomplete_restore()

    assert target_db.exists()
    assert provider.get(*SECRET_IDS["database"]) == original_database_secret
    assert journal.is_symlink()


@pytest.mark.asyncio
async def test_rollback_rejects_oversized_restore_journal_without_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider, target_db, journal = await _crashed_restore_with_signed_journal(tmp_path)
    original_database_secret = provider.get(*SECRET_IDS["database"])
    monkeypatch.setattr(recovery_module, "_MAX_RECOVERY_JOURNAL_BYTES", 8, raising=False)
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
    )

    with pytest.raises(PermissionError, match="restore_journal_invalid"):
        await switcher.rollback_incomplete_restore()

    assert target_db.exists()
    assert provider.get(*SECRET_IDS["database"]) == original_database_secret
    assert journal.exists()


@pytest.mark.asyncio
async def test_rollback_rejects_signed_journal_with_open_schema_without_cleanup(
    tmp_path: Path,
) -> None:
    provider, target_db, journal = await _crashed_restore_with_signed_journal(tmp_path)
    original_database_secret = provider.get(*SECRET_IDS["database"])
    payload = json.loads(journal.read_text(encoding="utf-8"))
    payload["unexpected_field"] = "must fail closed"
    journal.write_text(json.dumps(_resign_recovery_journal(payload)), encoding="utf-8")
    journal.chmod(0o600)
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
    )

    with pytest.raises(PermissionError, match="restore_journal_invalid"):
        await switcher.rollback_incomplete_restore()

    assert target_db.exists()
    assert provider.get(*SECRET_IDS["database"]) == original_database_secret
    assert journal.exists()


@pytest.mark.asyncio
async def test_rollback_rejects_signed_journal_with_unbounded_identifiers_without_cleanup(
    tmp_path: Path,
) -> None:
    provider, target_db, journal = await _crashed_restore_with_signed_journal(tmp_path)
    original_database_secret = provider.get(*SECRET_IDS["database"])
    payload = json.loads(journal.read_text(encoding="utf-8"))
    payload["restore_id"] = "x" * 129
    journal.write_text(json.dumps(_resign_recovery_journal(payload)), encoding="utf-8")
    journal.chmod(0o600)
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
    )

    with pytest.raises(PermissionError, match="restore_journal_invalid"):
        await switcher.rollback_incomplete_restore()

    assert target_db.exists()
    assert provider.get(*SECRET_IDS["database"]) == original_database_secret
    assert journal.exists()


def test_file_identity_rejects_path_swap_during_descriptor_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = tmp_path / "database.sqlcipher"
    swapped = tmp_path / "swapped.sqlcipher"
    database.write_bytes(b"owned database")
    database.chmod(0o600)
    swapped.write_bytes(b"foreign database")
    swapped.chmod(0o600)
    real_stat = recovery_module.os.stat
    calls = 0

    def swap_before_name_stability_check(path: object, *args: object, **kwargs: object) -> object:
        nonlocal calls
        if Path(path) == database and kwargs.get("follow_symlinks") is False:
            calls += 1
            if calls == 1:
                database.unlink()
                swapped.rename(database)
        return real_stat(path, *args, **kwargs)

    monkeypatch.setattr(recovery_module.os, "stat", swap_before_name_stability_check)

    with pytest.raises(PermissionError, match="restore_file_invalid"):
        recovery_module._file_identity(database)


def test_file_identity_rejects_fifo_without_blocking(tmp_path: Path) -> None:
    if not hasattr(os, "mkfifo"):
        pytest.skip("FIFO unavailable on this platform")
    fifo = tmp_path / "database.sqlcipher"
    os.mkfifo(fifo)
    fifo.chmod(0o600)
    context = multiprocessing.get_context("fork")
    result = context.Queue()
    process = context.Process(target=_probe_file_identity, args=(fifo, result))
    process.start()
    process.join(timeout=2)
    if process.is_alive():
        process.kill()
        process.join(timeout=5)
        pytest.fail("file identity validation blocked on a FIFO")

    assert process.exitcode == 0
    assert result.get(timeout=1) == "restore_file_invalid"


def _probe_file_identity(path: Path, result: multiprocessing.Queue[str]) -> None:
    try:
        recovery_module._file_identity(path)
    except PermissionError as error:
        result.put(str(error))
        return
    result.put("accepted")


class _DirectorySecretProvider:
    def __init__(self, root: Path) -> None:
        self._root = root
        self._root.mkdir(mode=0o700, parents=True, exist_ok=True)

    def get(self, service: str, account: str) -> bytes:
        try:
            return self._path(service, account).read_bytes()
        except FileNotFoundError:
            raise RuntimeError("missing secret") from None

    def set(self, service: str, account: str, value: bytes) -> None:
        path = self._path(service, account)
        path.write_bytes(value)
        path.chmod(0o600)

    def delete(self, service: str, account: str) -> None:
        with contextlib.suppress(FileNotFoundError):
            self._path(service, account).unlink()

    def exists(self, service: str, account: str) -> bool:
        return self._path(service, account).exists()

    def _path(self, service: str, account: str) -> Path:
        encoded = base64.urlsafe_b64encode(f"{service}\0{account}".encode()).decode("ascii")
        return self._root / encoded


def _stage_recovery_secrets_and_wait(
    secret_root: Path,
    inventory_path: Path,
    source_db: Path,
    ready: Path,
) -> None:
    import asyncio

    provider = _DirectorySecretProvider(secret_root)
    stager = KeychainRecoveryStager(
        secret_provider=provider,
        staging_inventory_path=inventory_path,
    )
    asyncio.run(stager.decrypt_private(_verified_restore(source_db, _bundle())))
    ready.write_text("ready", encoding="utf-8")
    while True:
        time.sleep(0.05)


def _crash_during_restore_journal_phase(
    secret_root: Path,
    inventory_path: Path,
    source_db: Path,
    target_db: Path,
    journal_path: Path,
    phase: str,
) -> None:
    import asyncio

    async def run() -> None:
        provider = _DirectorySecretProvider(secret_root)
        temp = await KeychainRecoveryStager(
            secret_provider=provider,
            staging_inventory_path=inventory_path,
        ).decrypt_private(_verified_restore(source_db, _bundle()))
        await KeychainRestoreSwitcher(
            restore_boundary=SqlCipherFreshMacRestoreBoundary(),
            secret_provider=provider,
            database_path=target_db,
            journal_path=journal_path,
            crash_after_phase=phase,
            local_backup_slot_key_source=lambda: b"L" * 32,
        ).atomic_import_without_provider_or_tls(temp)

    asyncio.run(run())


@pytest.mark.asyncio
async def test_keychain_recovery_stager_recovers_process_kill_before_restore_journal(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    secret_root = tmp_path / "keychain"
    inventory_path = tmp_path / "fresh" / "staging-inventory.json"
    ready = tmp_path / "stager-ready"
    context = multiprocessing.get_context("fork")
    process = context.Process(
        target=_stage_recovery_secrets_and_wait,
        args=(secret_root, inventory_path, source_db, ready),
    )
    process.start()
    try:
        _wait_until_exists(ready, process)
        process.kill()
        process.join(timeout=5)
    finally:
        if process.is_alive():
            process.kill()
            process.join(timeout=5)
    assert process.exitcode not in {None, 0}
    assert inventory_path.exists()
    assert any(secret_root.iterdir())

    provider = _DirectorySecretProvider(secret_root)
    stager = KeychainRecoveryStager(
        secret_provider=provider,
        staging_inventory_path=inventory_path,
    )

    await stager.rollback_incomplete_stage()

    assert not inventory_path.exists()
    assert list(secret_root.iterdir()) == []


@pytest.mark.parametrize(
    "phase",
    (
        "prepared",
        "database_staged",
        "database_publishing",
        "database_restored",
        "target_secrets_importing",
        "target_secret_written_before_confirm_journal",
        "local_backup_slot_generated",
        "local_backup_slot_written_before_confirm_journal",
        "secrets_imported",
    ),
)
@pytest.mark.asyncio
async def test_keychain_restore_switcher_reopens_after_process_crash_at_journal_phase(
    tmp_path: Path,
    phase: str,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db)
    secret_root = tmp_path / "keychain"
    inventory_path = tmp_path / "fresh" / "staging-inventory.json"
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    journal_path = tmp_path / "fresh" / "restore-journal.json"
    context = multiprocessing.get_context("fork")
    process = context.Process(
        target=_crash_during_restore_journal_phase,
        args=(secret_root, inventory_path, source_db, target_db, journal_path, phase),
    )
    process.start()
    try:
        process.join(timeout=10)
    finally:
        if process.is_alive():
            process.kill()
            process.join(timeout=5)

    assert process.exitcode not in {None, 0}
    assert journal_path.exists()
    marker = OwnershipStore(target_db).root / "closed.json"
    marker_bytes = marker.read_bytes()
    with OwnershipStore(target_db).locked() as ownership:
        ownership.require_fenced()
        with pytest.raises(PermissionError, match="ownership_closed"):
            ownership.require_open()
    assert inventory_path.exists()
    assert any(secret_root.iterdir())

    provider = _DirectorySecretProvider(secret_root)
    restarted = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal_path,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    stager = KeychainRecoveryStager(
        secret_provider=provider,
        staging_inventory_path=inventory_path,
    )

    await restarted.rollback_incomplete_restore()
    await stager.rollback_incomplete_stage()

    assert marker.read_bytes() == marker_bytes
    assert not journal_path.exists()
    assert not inventory_path.exists()
    assert not target_db.exists()
    assert list(secret_root.iterdir()) == []


@pytest.mark.asyncio
async def test_restore_rollback_cleans_database_published_before_confirm_journal(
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
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    real_publish = switcher._publish_database_noreplace

    def crash_after_publish(source: Path) -> None:
        holder = next(
            holder
            for holder in restore_ownership._PUBLISHER_LEASES
            if str(holder.reconciliation.operation_id) == temp.restore_id
        )
        holder.ownership.require_fenced()
        real_publish(source)
        raise RuntimeError("database published before confirm journal")

    monkeypatch.setattr(switcher, "_publish_database_noreplace", crash_after_publish)

    with pytest.raises(RuntimeError, match="database published before confirm journal"):
        await switcher.atomic_import_without_provider_or_tls(temp)

    assert not journal.exists()
    assert not target_db.exists()
    assert not provider.exists(*SECRET_IDS["database"])
    assert not provider.exists(*SECRET_IDS["audit"])
    assert not provider.exists(*SECRET_IDS["records"])


@pytest.mark.asyncio
async def test_keychain_restore_switcher_rejects_verified_source_replacement_before_activation(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    replacement_db = tmp_path / "replacement.sqlcipher"
    _write_sqlcipher_fixture(source_db, proof_value="restored")
    _write_sqlcipher_fixture(replacement_db, proof_value="foreign")
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    replacement_db.replace(source_db)
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    journal = tmp_path / "fresh" / "restore-journal.json"
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )

    with pytest.raises(PermissionError, match="restore_verified_snapshot_invalid"):
        await switcher.atomic_import_without_provider_or_tls(temp)

    assert not target_db.exists()
    assert not journal.exists()
    assert _read_sqlcipher_fixture_proof(source_db) == ("foreign",)


@pytest.mark.asyncio
async def test_keychain_restore_switcher_rejects_verified_source_symlink_before_activation(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    foreign_db = tmp_path / "foreign.sqlcipher"
    _write_sqlcipher_fixture(source_db, proof_value="restored")
    _write_sqlcipher_fixture(foreign_db, proof_value="foreign")
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    source_db.unlink()
    source_db.symlink_to(foreign_db)
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    journal = tmp_path / "fresh" / "restore-journal.json"
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )

    with pytest.raises(PermissionError, match="restore_verified_snapshot_invalid"):
        await switcher.atomic_import_without_provider_or_tls(temp)

    assert source_db.is_symlink()
    assert not target_db.exists()
    assert not journal.exists()
    assert _read_sqlcipher_fixture_proof(foreign_db) == ("foreign",)
    assert list(target_db.parent.glob(f".{target_db.name}.*.tmp")) == []


@pytest.mark.asyncio
async def test_keychain_restore_switcher_rejects_verified_source_change_during_copy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    _write_sqlcipher_fixture(source_db, proof_value="restored")
    original = source_db.read_bytes()
    tampered = bytes([original[0] ^ 0xFF]) + original[1:]
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    journal = tmp_path / "fresh" / "restore-journal.json"
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    real_read = os.read
    mutated = False

    def mutate_source_after_first_read(descriptor: int, count: int) -> bytes:
        nonlocal mutated
        chunk = real_read(descriptor, count)
        if not mutated and chunk:
            source_db.write_bytes(tampered)
            source_db.chmod(0o600)
            mutated = True
        return chunk

    monkeypatch.setattr(os, "read", mutate_source_after_first_read)

    with pytest.raises(PermissionError, match="restore_verified_snapshot_invalid"):
        await switcher.atomic_import_without_provider_or_tls(temp)

    assert mutated
    assert not target_db.exists()
    assert not journal.exists()
    assert source_db.read_bytes() == tampered
    assert list(target_db.parent.glob(f".{target_db.name}.*.tmp")) == []


@pytest.mark.asyncio
async def test_keychain_restore_switcher_rejects_staging_swap_before_publish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    foreign_db = tmp_path / "foreign.sqlcipher"
    _write_sqlcipher_fixture(source_db, proof_value="restored")
    _write_sqlcipher_fixture(foreign_db, proof_value="foreign")
    foreign_digest = hashlib.sha256(foreign_db.read_bytes()).hexdigest()
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    journal = tmp_path / "fresh" / "restore-journal.json"
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )
    real_link = os.link
    real_replace = os.replace
    swapped = False

    def swap_staging_before_target_publish(
        src: str | os.PathLike[str],
        dst: str | os.PathLike[str],
        *,
        src_dir_fd: int | None = None,
        dst_dir_fd: int | None = None,
        follow_symlinks: bool = True,
    ) -> None:
        nonlocal swapped
        source_path = Path(src)
        if not swapped and Path(dst) == target_db and source_path.name.endswith(".tmp"):
            real_replace(foreign_db, source_path)
            swapped = True
        real_link(
            src,
            dst,
            src_dir_fd=src_dir_fd,
            dst_dir_fd=dst_dir_fd,
            follow_symlinks=follow_symlinks,
        )

    monkeypatch.setattr(os, "link", swap_staging_before_target_publish)

    with pytest.raises(PermissionError, match="restore_target_invalid"):
        await switcher.atomic_import_without_provider_or_tls(temp)

    assert swapped
    assert hashlib.sha256(target_db.read_bytes()).hexdigest() == foreign_digest
    assert journal.exists()
    staging_databases = list(target_db.parent.glob(f".{target_db.name}.*.tmp"))
    assert len(staging_databases) == 1
    assert hashlib.sha256(staging_databases[0].read_bytes()).hexdigest() == foreign_digest


@pytest.mark.asyncio
async def test_rollback_incomplete_restore_preserves_staging_identity_mismatch(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    foreign_db = tmp_path / "foreign.sqlcipher"
    _write_sqlcipher_fixture(source_db, proof_value="restored")
    _write_sqlcipher_fixture(foreign_db, proof_value="foreign")
    provider = InMemorySecretProvider()
    temp = await KeychainRecoveryStager(secret_provider=provider).decrypt_private(
        _verified_restore(source_db, _bundle())
    )
    target_db = tmp_path / "fresh" / "database.sqlcipher"
    journal = tmp_path / "fresh" / "restore-journal.json"
    switcher = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        crash_after_phase="database_staged",
        local_backup_slot_key_source=lambda: b"L" * 32,
    )

    with pytest.raises(RuntimeError, match="injected_restore_crash"):
        await switcher.atomic_import_without_provider_or_tls(temp)

    payload = json.loads(journal.read_text(encoding="utf-8"))
    staging_database = Path(str(payload["staging_database"]))
    os.replace(foreign_db, staging_database)
    restarted = KeychainRestoreSwitcher(
        restore_boundary=SqlCipherFreshMacRestoreBoundary(),
        secret_provider=provider,
        database_path=target_db,
        journal_path=journal,
        local_backup_slot_key_source=lambda: b"L" * 32,
    )

    await restarted.rollback_incomplete_restore()

    assert _read_sqlcipher_fixture_proof(staging_database) == ("foreign",)
    assert journal.exists()
    assert not target_db.exists()


@pytest.mark.asyncio
async def test_production_adapters_restore_fresh_mac_and_reopen_db_audit_records(
    tmp_path: Path,
) -> None:
    source_db = tmp_path / "source.sqlcipher"
    upgrade_encrypted(source_db, DB_KEY, backup=None)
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
            clock=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        ),
        factor_verifier=RestoredOwnerFactorVerifier(
            database_opener=open_sqlcipher,
            clock=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        ),
        switcher=KeychainRestoreSwitcher(
            restore_boundary=SqlCipherFreshMacRestoreBoundary(),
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
