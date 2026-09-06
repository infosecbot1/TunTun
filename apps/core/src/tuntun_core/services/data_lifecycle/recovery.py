from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import platform
import re
import shutil
import subprocess
import threading
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed25519
from sqlalchemy import text
from tuntun_core.config.secure_paths import ensure_private_directory
from tuntun_core.services.audit.verifier import AuditVerifier
from tuntun_core.services.secrets import SECRET_IDS, SecretProvider

from .backup import recovery_private_key_to_identity
from .backup_format import (
    BackupFormatError,
    BackupReader,
    RecoveryKeyBundle,
    VerifiedBackup,
    _parse_header,
)

_BACKUP_LABEL = re.compile(r"^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$", flags=re.ASCII)
_BOUND_BACKUP_LABEL = re.compile(
    r"^backup-[0-9a-f]{12}-[0-9a-f]{12}-[0-9a-f]{12}$",
    flags=re.ASCII,
)
_STAGING_SERVICE = "tuntun.recovery.staging"
_PROHIBITED_SECRET_IDS = (
    SECRET_IDS["openai"],
    SECRET_IDS["qwen"],
    SECRET_IDS["edge_ca"],
    SECRET_IDS["device_signing"],
)
_TLS_PRIVATE_SECRET_IDS = (
    ("tuntun.household.tls", "private-v1"),
    ("tuntun.edge.tls", "private-v1"),
)
_PROHIBITED_MATERIAL_TOKENS = (
    "openai",
    "passkey.private",
    "passkey-private",
    "provider",
    "recovery-code.private",
    "recovery-code-private",
    "qwen",
    "device.signing",
    "device-signing",
    "tls.private",
    "tls-private",
    "household.tls",
    "edge.tls",
)
_KNOWN_MATERIAL_TARGETS = {
    "audit.hmac": SECRET_IDS["audit"],
    "audit.chain": ("tuntun.identity.audit-chain", "root-v1"),
    "audit.payload": ("tuntun.identity.audit-payload", "root-v1"),
    "identity.action_parameters": ("tuntun.identity.action-parameters", "root-v1"),
    "identity.audit_chain": ("tuntun.identity.audit-chain", "root-v1"),
    "identity.audit_payload": ("tuntun.identity.audit-payload", "root-v1"),
    "identity.receipts": ("tuntun.identity.receipts", "root-v1"),
    "identity.profile": ("tuntun.identity.profile", "root-v1"),
    "records.root": SECRET_IDS["records"],
}
_LOCAL_BACKUP_SLOT_KEY_BYTES = 32


@dataclass(frozen=True, slots=True)
class RecoveryPresenceReceipt:
    local_console: bool
    filevault: bool
    os_auth: bool
    ssh: bool = False

    def __post_init__(self) -> None:
        for name, value in (
            ("local_console", self.local_console),
            ("filevault", self.filevault),
            ("os_auth", self.os_auth),
            ("ssh", self.ssh),
        ):
            if type(value) is not bool:
                raise TypeError(f"{name} must be an exact bool")


@dataclass(frozen=True, slots=True)
class RecoveryRequest:
    archive: Path
    exact_label: str
    recovery_private_key: str
    presence: RecoveryPresenceReceipt

    def __post_init__(self) -> None:
        if not isinstance(self.archive, Path):
            raise TypeError("recovery archive must be a concrete Path")
        if type(self.exact_label) is not str or _BACKUP_LABEL.fullmatch(self.exact_label) is None:
            raise ValueError("recovery archive label is invalid")
        if type(self.recovery_private_key) is not str or not self.recovery_private_key.startswith(
            "AGE-SECRET-KEY-"
        ):
            raise ValueError("recovery private key is invalid")
        if type(self.presence) is not RecoveryPresenceReceipt:
            raise TypeError("recovery presence receipt must be exact")


@dataclass(frozen=True, slots=True)
class RestoredPasskey:
    credential_id: str
    assertion: str = ""
    challenge: str = ""
    signature_b64: str = ""

    def __post_init__(self) -> None:
        _require_text(self.credential_id, "restored passkey credential id")
        if type(self.assertion) is not str or len(self.assertion) > 16_384:
            raise ValueError("restored passkey assertion must be bounded text")
        if type(self.challenge) is not str or len(self.challenge) > 16_384:
            raise ValueError("restored passkey challenge must be bounded text")
        if type(self.signature_b64) is not str or len(self.signature_b64) > 16_384:
            raise ValueError("restored passkey signature must be bounded text")


@dataclass(frozen=True, slots=True)
class RestoredPinAndCode:
    pin: str
    recovery_code: str

    def __post_init__(self) -> None:
        _require_text(self.pin, "restored PIN")
        _require_text(self.recovery_code, "restored recovery code")


@dataclass(frozen=True, slots=True)
class RestoreReceipt:
    provider_credentials_restored: bool
    tls_credentials_restored: bool
    database_restored: bool

    def __post_init__(self) -> None:
        for name, value in (
            ("provider_credentials_restored", self.provider_credentials_restored),
            ("tls_credentials_restored", self.tls_credentials_restored),
            ("database_restored", self.database_restored),
        ):
            if type(value) is not bool:
                raise TypeError(f"{name} must be an exact bool")


@dataclass(frozen=True, slots=True)
class OwnerRecoveryState:
    phase: str
    primary_error: str | None = None
    rollback_errors: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_text(self.phase, "owner recovery phase")
        if self.primary_error is not None:
            _require_text(self.primary_error, "owner recovery primary error")
        if type(self.rollback_errors) is not tuple or any(
            type(item) is not str or not item for item in self.rollback_errors
        ):
            raise TypeError("owner recovery rollback errors must be exact text")


@dataclass(frozen=True, slots=True)
class StagedSecret:
    staging_service: str
    staging_account: str
    target_service: str
    target_account: str


@dataclass(frozen=True, slots=True)
class KeychainStagedRestore:
    verified: VerifiedBackup
    recovery_bundle: RecoveryKeyBundle
    staged_secrets: tuple[StagedSecret, ...]
    database_snapshot: Path
    secret_provider: SecretProvider
    restored_passkey_id: str = "restored-passkey"
    unused_recovery_code: str = "unused-code-1"


class EmptyInstallPort(Protocol):
    def require_empty(self) -> None: ...


class PhysicalRecoveryPresenceVerifierPort(Protocol):
    async def require_physical_non_ssh_filevault_os_auth(
        self,
        presence: RecoveryPresenceReceipt,
    ) -> None: ...


class ArchiveLabelVerifierPort(Protocol):
    def require_exact(self, archive: Path, exact_label: str) -> None: ...


class RecoveryBackupReaderPort(Protocol):
    def verify(self, archive: Path, recovery_private_key: str) -> object: ...


class RestoreStagerPort(Protocol):
    async def decrypt_private(self, verified: object) -> object: ...


class RestoreIntegrityPort(Protocol):
    async def verify_database_keys_segments(self, temp: object) -> None: ...


class RestoredFactorVerifierPort(Protocol):
    async def verify_restored(self, factor: object, temp: object) -> bool: ...


class RestoreSwitcherPort(Protocol):
    async def atomic_import_without_provider_or_tls(self, temp: object) -> RestoreReceipt: ...

    async def rollback_temp_keys_and_data(self, temp: object) -> None: ...

    async def rollback_incomplete_restore(self) -> None: ...


class OwnerRecoveryStateRecorderPort(Protocol):
    async def record(self, state: OwnerRecoveryState) -> None: ...


class InMemoryOwnerRecoveryStateRepository:
    def __init__(self) -> None:
        self.records: list[OwnerRecoveryState] = []

    async def record(self, state: OwnerRecoveryState) -> None:
        if type(state) is not OwnerRecoveryState:
            raise TypeError("owner recovery state must be exact")
        self.records.append(state)


class FileOwnerRecoveryStateRepository:
    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    async def record(self, state: OwnerRecoveryState) -> None:
        if type(state) is not OwnerRecoveryState:
            raise TypeError("owner recovery state must be exact")
        ensure_private_directory(self._path.parent)
        payload = {
            "phase": state.phase,
            "primary_error": state.primary_error,
            "rollback_errors": list(state.rollback_errors),
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
        descriptor = os.open(
            self._path,
            os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_CLOEXEC,
            0o600,
        )
        try:
            _write_all_descriptor(descriptor, raw)
            os.fchmod(descriptor, 0o600)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        _fsync_parent(self._path)


class _NoopOwnerRecoveryStateRecorder:
    async def record(self, state: OwnerRecoveryState) -> None:
        if type(state) is not OwnerRecoveryState:
            raise TypeError("owner recovery state must be exact")


class MacOSEmptyInstallDetector:
    def __init__(
        self,
        *,
        secret_provider: SecretProvider,
        database_path: Path,
    ) -> None:
        self._secrets = secret_provider
        self._database_path = Path(database_path)

    def require_empty(self) -> None:
        if self._database_path.exists():
            raise PermissionError("empty_install_required")
        for secret_id in (
            SECRET_IDS["database"],
            SECRET_IDS["audit"],
            SECRET_IDS["backup"],
            SECRET_IDS["records"],
            *_PROHIBITED_SECRET_IDS,
            *_TLS_PRIVATE_SECRET_IDS,
        ):
            if self._secrets.exists(*secret_id):
                raise PermissionError("empty_install_required")


class MacOSRecoveryPresenceVerifier:
    def __init__(
        self,
        *,
        system_name: str | None = None,
        ssh_environ: Mapping[str, str] | None = None,
        console_user: str | None = None,
        filevault_status: str | None = None,
        os_authenticated: bool | None = None,
        system_probe: Callable[[], str] | None = None,
        console_user_probe: Callable[[], str | None] | None = None,
        filevault_status_probe: Callable[[], str] | None = None,
        local_authenticator: Callable[[], bool] | None = None,
    ) -> None:
        if system_probe is not None and system_name is not None:
            raise ValueError("macOS recovery system source must be unique")
        if console_user_probe is not None and console_user is not None:
            raise ValueError("macOS recovery console source must be unique")
        if filevault_status_probe is not None and filevault_status is not None:
            raise ValueError("macOS recovery FileVault source must be unique")
        if local_authenticator is not None and os_authenticated is not None:
            raise ValueError("macOS recovery auth source must be unique")
        if system_name is not None:
            fixed_system_name = system_name

            def fixed_system() -> str:
                return fixed_system_name

            self._system_probe: Callable[[], str] = fixed_system
        else:
            self._system_probe = system_probe or platform.system
        self._ssh_environ = dict(os.environ if ssh_environ is None else ssh_environ)
        if console_user is not None:
            fixed_console_user = console_user

            def fixed_console() -> str:
                return fixed_console_user

            self._console_user_probe: Callable[[], str | None] = fixed_console
        else:
            self._console_user_probe = console_user_probe or _macos_console_user
        if filevault_status is not None:
            fixed_filevault_status = filevault_status

            def fixed_filevault() -> str:
                return fixed_filevault_status

            self._filevault_status_probe: Callable[[], str] = fixed_filevault
        else:
            self._filevault_status_probe = filevault_status_probe or _macos_filevault_status
        if os_authenticated is not None:
            fixed_os_auth = os_authenticated

            def fixed_auth() -> bool:
                return fixed_os_auth

            self._local_authenticator: Callable[[], bool] = fixed_auth
        else:
            self._local_authenticator = local_authenticator or _macos_local_authentication
        self.real_physical_ceremony_claimed = False

    async def require_physical_non_ssh_filevault_os_auth(
        self,
        presence: RecoveryPresenceReceipt,
    ) -> None:
        system_name = self._system_probe()
        console_user = self._console_user_probe()
        filevault_status = self._filevault_status_probe()
        os_authenticated = self._local_authenticator()
        if (
            type(presence) is not RecoveryPresenceReceipt
            or system_name != "Darwin"
            or not presence.local_console
            or not presence.filevault
            or not presence.os_auth
            or presence.ssh
            or self._ssh_environ.get("SSH_CONNECTION")
            or self._ssh_environ.get("SSH_CLIENT")
            or self._ssh_environ.get("SSH_TTY")
            or type(console_user) is not str
            or not console_user
            or type(filevault_status) is not str
            or not filevault_status.startswith("FileVault is On")
            or os_authenticated is not True
        ):
            raise PermissionError("physical_non_ssh_filevault_os_auth")


class BackupArchiveLabelVerifier:
    def require_exact(self, archive: Path, exact_label: str) -> None:
        if not isinstance(archive, Path) or not archive.exists():
            raise PermissionError("archive_label_mismatch")
        if type(exact_label) is not str or _BOUND_BACKUP_LABEL.fullmatch(exact_label) is None:
            raise PermissionError("archive_label_mismatch")
        try:
            with archive.open("rb") as handle:
                prefix = BackupReader(Path("/")).parse_prefix(handle.read(9))
                header = _parse_header(handle.read(prefix.header_length))
        except (BackupFormatError, OSError):
            raise PermissionError("archive_label_mismatch") from None
        archive_id = header.public_manifest.archive_id[:12]
        manifest_sha256 = header.public_manifest.manifest_sha256[:12]
        if not exact_label.endswith(f"-{archive_id}-{manifest_sha256}"):
            raise PermissionError("archive_label_mismatch")


class BackupArchiveRecoveryReader:
    def __init__(
        self,
        *,
        quarantine_dir: Path,
        recipient_id: str = "owner-recovery",
        key_id: str = "owner-recovery",
    ) -> None:
        self._quarantine_dir = Path(quarantine_dir)
        self._recipient_id = recipient_id
        self._key_id = key_id

    def verify(self, archive: Path, recovery_private_key: str) -> VerifiedBackup:
        ensure_private_directory(self._quarantine_dir)
        return BackupReader(self._quarantine_dir).verify(
            archive,
            recovery_private_key_to_identity(
                recipient_id=self._recipient_id,
                key_id=self._key_id,
                private_key=recovery_private_key,
            ),
        )


class KeychainRecoveryStager:
    def __init__(
        self,
        *,
        secret_provider: SecretProvider,
    ) -> None:
        self._secrets = secret_provider

    async def decrypt_private(self, verified: object) -> KeychainStagedRestore:
        if type(verified) is not VerifiedBackup or verified.recovery_key_bundle is None:
            raise PermissionError("recovery_bundle_required")
        bundle = verified.recovery_key_bundle
        stage_id = uuid4().hex
        staged: list[StagedSecret] = []
        try:
            for target, value in _restore_targets(bundle):
                staging = StagedSecret(
                    staging_service=_STAGING_SERVICE,
                    staging_account=f"{stage_id}.{target[0]}.{target[1]}",
                    target_service=target[0],
                    target_account=target[1],
                )
                self._secrets.set(staging.staging_service, staging.staging_account, value)
                staged.append(staging)
            return KeychainStagedRestore(
                verified=verified,
                recovery_bundle=bundle,
                staged_secrets=tuple(staged),
                database_snapshot=verified.path,
                secret_provider=self._secrets,
            )
        except BaseException:
            for secret in staged:
                with suppress(BaseException):
                    self._secrets.delete(secret.staging_service, secret.staging_account)
            raise


class RecoveryIntegrityVerifier:
    def __init__(
        self,
        *,
        database_opener: Callable[[Path, bytes], Any],
        engine_factory: Callable[[Path, bytes], Any],
    ) -> None:
        self._database_opener = database_opener
        self._engine_factory = engine_factory

    async def verify_database_keys_segments(self, temp: object) -> None:
        if type(temp) is not KeychainStagedRestore:
            return
        bundle = temp.recovery_bundle
        _require_key_material(bundle.sqlcipher_db_key.root_key, "sqlcipher")
        for material in (*bundle.audit_hmac_keys, *bundle.record_encryption_roots):
            _require_key_material(material.root_key, material.name)
        _require_key_material(bundle.archive_data_key.root_key, "archive")
        for secret in temp.staged_secrets:
            value = self._read_staged(temp, secret)
            if type(value) is not bytes or not value:
                raise PermissionError("restore_staged_key_invalid")
        database = self._database_opener(
            temp.database_snapshot,
            bundle.sqlcipher_db_key.root_key,
        )
        try:
            integrity = database.execute("PRAGMA cipher_integrity_check").fetchall()
            if integrity:
                raise PermissionError("restore_database_integrity")
            self._verify_record_root_commitments(database, bundle)
        finally:
            database.close()
        self._verify_audit_chain(temp.database_snapshot, bundle)

    def _read_staged(self, temp: KeychainStagedRestore, secret: StagedSecret) -> bytes:
        return _require_secret(
            temp.secret_provider,
            secret.staging_service,
            secret.staging_account,
        )

    def _verify_record_root_commitments(self, database: Any, bundle: RecoveryKeyBundle) -> None:
        if not _sqlite_table_exists(database, "recovery_record_root_commitments"):
            return
        roots = {
            (material.name, material.key_id): material.root_key
            for material in bundle.record_encryption_roots
        }
        rows = database.execute(
            "SELECT name, key_id, hmac_b64 FROM recovery_record_root_commitments ORDER BY name"
        ).fetchall()
        if not rows:
            raise PermissionError("restore_record_root_integrity")
        for name, key_id, hmac_b64 in rows:
            key = roots.get((name, key_id))
            if key is None:
                raise PermissionError("restore_record_root_integrity")
            expected = _record_root_commitment_hmac(name, key_id, key)
            if not hmac.compare_digest(expected, _require_b64_text(hmac_b64)):
                raise PermissionError("restore_record_root_integrity")

    def _verify_audit_chain(self, database_snapshot: Path, bundle: RecoveryKeyBundle) -> None:
        audit_keys = {material.key_id: material.root_key for material in bundle.audit_hmac_keys}
        engine = self._engine_factory(database_snapshot, bundle.sqlcipher_db_key.root_key)
        try:
            with engine.connect() as connection:
                if not _sqlalchemy_table_exists(connection, "audit_receipts"):
                    return
                verification = AuditVerifier(audit_keys).verify(connection)
                if not verification.valid:
                    raise PermissionError("restore_audit_chain_integrity")
        finally:
            engine.dispose()


class RestoredOwnerFactorVerifier:
    def __init__(
        self,
        *,
        database_opener: Callable[[Path, bytes], Any],
    ) -> None:
        self._database_opener = database_opener

    async def verify_restored(self, factor: object, temp: object) -> bool:
        if type(temp) is not KeychainStagedRestore:
            return False
        database = self._database_opener(
            temp.database_snapshot,
            temp.recovery_bundle.sqlcipher_db_key.root_key,
        )
        try:
            if type(factor) is RestoredPasskey:
                return _verify_restored_passkey(database, factor)
            if type(factor) is RestoredPinAndCode:
                return _verify_restored_pin_code(
                    database,
                    factor,
                    temp.recovery_bundle.audit_hmac_keys[0].root_key,
                )
            return False
        finally:
            database.close()


class KeychainRestoreSwitcher:
    def __init__(
        self,
        *,
        secret_provider: SecretProvider,
        database_path: Path,
        journal_path: Path | None = None,
        crash_after_phase: str | None = None,
        local_backup_slot_key_source: Callable[[], bytes] | None = None,
    ) -> None:
        self._secrets = secret_provider
        self._database_path = Path(database_path)
        self._journal_path = (
            Path(journal_path)
            if journal_path is not None
            else self._database_path.parent / ".tuntun-restore-journal.json"
        )
        self._crash_after_phase = crash_after_phase
        self._local_backup_slot_key_source = local_backup_slot_key_source or (
            lambda: os.urandom(_LOCAL_BACKUP_SLOT_KEY_BYTES)
        )

    async def atomic_import_without_provider_or_tls(self, temp: object) -> RestoreReceipt:
        if type(temp) is not KeychainStagedRestore:
            raise TypeError("keychain staged restore must be exact")
        self._require_no_prohibited_credentials()
        imported: list[tuple[str, str]] = []
        staging_database: Path | None = None
        try:
            self._write_journal(
                phase="prepared",
                temp=temp,
                staging_database=None,
                imported=imported,
            )
            staging_database = self._copy_database_to_staging(temp.database_snapshot)
            self._write_journal(
                phase="database_staged",
                temp=temp,
                staging_database=staging_database,
                imported=imported,
            )
            self._publish_database_noreplace(staging_database)
            self._write_journal(
                phase="database_restored",
                temp=temp,
                staging_database=staging_database,
                imported=imported,
            )
            for secret in temp.staged_secrets:
                if self._secrets.exists(secret.target_service, secret.target_account):
                    raise PermissionError("restore_target_secret_exists")
            self._require_no_prohibited_credentials()
            self._crash_if("database_restored")
            for secret in temp.staged_secrets:
                value = _require_secret(
                    self._secrets,
                    secret.staging_service,
                    secret.staging_account,
                )
                self._secrets.set(secret.target_service, secret.target_account, value)
                imported.append((secret.target_service, secret.target_account))
                self._write_journal(
                    phase="target_secrets_importing",
                    temp=temp,
                    staging_database=staging_database,
                    imported=imported,
                )
            if not self._secrets.exists(*SECRET_IDS["backup"]):
                local_slot = _require_key_material(
                    self._local_backup_slot_key_source(),
                    "local_backup_slot",
                )
                self._secrets.set(*SECRET_IDS["backup"], local_slot)
                imported.append(SECRET_IDS["backup"])
                self._write_journal(
                    phase="local_backup_slot_generated",
                    temp=temp,
                    staging_database=staging_database,
                    imported=imported,
                )
            self._require_no_prohibited_credentials()
            self._write_journal(
                phase="secrets_imported",
                temp=temp,
                staging_database=staging_database,
                imported=imported,
            )
            for secret in temp.staged_secrets:
                self._secrets.delete(secret.staging_service, secret.staging_account)
            with suppress(OSError):
                staging_database.unlink()
            _fsync_parent(self._database_path)
            self._delete_journal()
            return RestoreReceipt(
                provider_credentials_restored=False,
                tls_credentials_restored=False,
                database_restored=True,
            )
        except _InjectedRestoreCrash:
            raise
        except BaseException:
            with suppress(BaseException):
                await self.rollback_incomplete_restore()
            raise

    async def rollback_temp_keys_and_data(self, temp: object) -> None:
        if type(temp) is not KeychainStagedRestore:
            return
        errors: list[BaseException] = []
        for secret in temp.staged_secrets:
            for target in (
                (secret.staging_service, secret.staging_account),
                (secret.target_service, secret.target_account),
            ):
                try:
                    self._secrets.delete(*target)
                except BaseException as error:
                    errors.append(error)
        with suppress(OSError):
            self._database_path.unlink()
        if errors:
            raise RuntimeError(_error_code(errors[0])) from errors[0]

    async def rollback_incomplete_restore(self) -> None:
        journal = self._read_journal()
        if journal is None:
            return
        errors: list[BaseException] = []
        for service, account in _journal_imported_secrets(journal):
            try:
                self._secrets.delete(service, account)
            except BaseException as error:
                errors.append(error)
        database_path = _journal_path(journal, "database_path")
        if database_path == self._database_path:
            try:
                database_path.unlink()
            except FileNotFoundError:
                pass
            except OSError as error:
                errors.append(error)
        staging_database = _journal_path(journal, "staging_database")
        if staging_database is not None:
            try:
                staging_database.unlink()
            except FileNotFoundError:
                pass
            except OSError as error:
                errors.append(error)
        for secret in _journal_staged_secrets(journal):
            try:
                self._secrets.delete(secret.staging_service, secret.staging_account)
            except BaseException as error:
                errors.append(error)
        if errors:
            raise RuntimeError(_error_code(errors[0])) from errors[0]
        self._delete_journal()
        _fsync_parent(self._database_path)

    def _copy_database_to_staging(self, source: Path) -> Path:
        ensure_private_directory(self._database_path.parent)
        if self._database_path.exists():
            raise PermissionError("restore_database_exists")
        temporary = self._database_path.with_name(f".{self._database_path.name}.{uuid4().hex}.tmp")
        try:
            shutil.copyfile(source, temporary)
            os.chmod(temporary, 0o600)
            _fsync_file_and_parent(temporary)
            return temporary
        except BaseException:
            with suppress(OSError):
                temporary.unlink()
            raise

    def _publish_database_noreplace(self, source: Path) -> None:
        if self._database_path.exists():
            raise PermissionError("restore_database_exists")
        os.link(source, self._database_path)
        os.chmod(self._database_path, 0o600)
        _fsync_file_and_parent(self._database_path)

    def _require_no_prohibited_credentials(self) -> None:
        if any(
            self._secrets.exists(*secret_id)
            for secret_id in (*_PROHIBITED_SECRET_IDS, *_TLS_PRIVATE_SECRET_IDS)
        ):
            raise PermissionError("restore_imported_prohibited_credentials")

    def _write_journal(
        self,
        *,
        phase: str,
        temp: KeychainStagedRestore,
        staging_database: Path | None,
        imported: Sequence[tuple[str, str]],
    ) -> None:
        _require_text(phase, "owner recovery journal phase")
        ensure_private_directory(self._journal_path.parent)
        payload = {
            "database_path": str(self._database_path),
            "imported_secrets": [[service, account] for service, account in imported],
            "phase": phase,
            "staged_secrets": [
                [
                    secret.staging_service,
                    secret.staging_account,
                    secret.target_service,
                    secret.target_account,
                ]
                for secret in temp.staged_secrets
            ],
            "staging_database": None if staging_database is None else str(staging_database),
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        temporary = self._journal_path.with_name(f".{self._journal_path.name}.{uuid4().hex}.tmp")
        descriptor = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC,
            0o600,
        )
        try:
            _write_all_descriptor(descriptor, raw)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        os.replace(temporary, self._journal_path)
        os.chmod(self._journal_path, 0o600)
        _fsync_file_and_parent(self._journal_path)
        self._crash_if(phase)

    def _read_journal(self) -> Mapping[str, object] | None:
        try:
            raw = self._journal_path.read_bytes()
        except FileNotFoundError:
            return None
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as error:
            raise PermissionError("restore_journal_invalid") from error
        if type(parsed) is not dict:
            raise PermissionError("restore_journal_invalid")
        return parsed

    def _delete_journal(self) -> None:
        with suppress(FileNotFoundError):
            self._journal_path.unlink()
        _fsync_parent(self._journal_path)

    def _crash_if(self, phase: str) -> None:
        if self._crash_after_phase == phase:
            raise _InjectedRestoreCrash("injected_restore_crash")


class RecoveryRequestVerifier:
    def __init__(
        self,
        presence_verifier: PhysicalRecoveryPresenceVerifierPort,
        archive_labels: ArchiveLabelVerifierPort,
    ) -> None:
        self._presence = presence_verifier
        self._labels = archive_labels

    async def require_exact(self, request: RecoveryRequest) -> None:
        if type(request) is not RecoveryRequest:
            raise TypeError("recovery request must be exact")
        await self._presence.require_physical_non_ssh_filevault_os_auth(request.presence)
        self._labels.require_exact(request.archive, request.exact_label)


class RecoveryBootstrap:
    def __init__(
        self,
        *,
        install: EmptyInstallPort,
        presence_verifier: PhysicalRecoveryPresenceVerifierPort,
        archive_labels: ArchiveLabelVerifierPort,
        reader: RecoveryBackupReaderPort,
        stager: RestoreStagerPort,
        integrity: RestoreIntegrityPort,
        factor_verifier: RestoredFactorVerifierPort,
        switcher: RestoreSwitcherPort,
        state_recorder: OwnerRecoveryStateRecorderPort | None = None,
    ) -> None:
        self._install = install
        self._requests = RecoveryRequestVerifier(presence_verifier, archive_labels)
        self._reader = reader
        self._stager = stager
        self._integrity = integrity
        self._factor_verifier = factor_verifier
        self._switcher = switcher
        self._states = state_recorder or _NoopOwnerRecoveryStateRecorder()

    async def stage(self, request: RecoveryRequest) -> StagedRestore:
        temp: object | None = None
        try:
            self._install.require_empty()
            await self._requests.require_exact(request)
            verified = self._reader.verify(request.archive, request.recovery_private_key)
            temp = await self._stager.decrypt_private(verified)
            await self._integrity.verify_database_keys_segments(temp)
            await self._states.record(OwnerRecoveryState(phase="staged"))
            return StagedRestore(temp, self._factor_verifier, self._switcher, self._states)
        except BaseException as error:
            if temp is not None:
                await _rollback_preserving(
                    switcher=self._switcher,
                    temp=temp,
                    states=self._states,
                    primary=error,
                )
            raise


class StagedRestore:
    def __init__(
        self,
        temp: object,
        factor_verifier: RestoredFactorVerifierPort,
        switcher: RestoreSwitcherPort,
        states: OwnerRecoveryStateRecorderPort | None = None,
    ) -> None:
        self._temp = temp
        self._factor_verifier = factor_verifier
        self._switcher = switcher
        self._states = states or _NoopOwnerRecoveryStateRecorder()

    async def activate(self, factor: object) -> RestoreReceipt:
        if not await self._factor_verifier.verify_restored(factor, self._temp):
            error = PermissionError("restored_owner_factor")
            await _rollback_preserving(
                switcher=self._switcher,
                temp=self._temp,
                states=self._states,
                primary=error,
            )
            raise error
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
            await self._states.record(OwnerRecoveryState(phase="activated"))
            return receipt
        except BaseException as error:
            await _rollback_preserving(
                switcher=self._switcher,
                temp=self._temp,
                states=self._states,
                primary=error,
            )
            raise


async def _rollback_preserving(
    *,
    switcher: RestoreSwitcherPort,
    temp: object,
    states: OwnerRecoveryStateRecorderPort,
    primary: BaseException,
) -> None:
    rollback_errors: list[str] = []
    try:
        await switcher.rollback_temp_keys_and_data(temp)
    except BaseException as rollback_error:
        rollback_errors.append(_error_code(rollback_error))
    phase = "rollback_incomplete" if rollback_errors else "rolled_back"
    await states.record(
        OwnerRecoveryState(
            phase=phase,
            primary_error=_error_code(primary),
            rollback_errors=tuple(rollback_errors),
        )
    )


def _restore_targets(bundle: RecoveryKeyBundle) -> tuple[tuple[tuple[str, str], bytes], ...]:
    result: list[tuple[tuple[str, str], bytes]] = [
        (SECRET_IDS["database"], bundle.sqlcipher_db_key.root_key),
    ]
    _require_exact_material(bundle.sqlcipher_db_key.name, bundle.sqlcipher_db_key.key_id)
    _require_exact_material(bundle.archive_data_key.name, bundle.archive_data_key.key_id)
    if (bundle.sqlcipher_db_key.name, bundle.sqlcipher_db_key.key_id) != (
        "sqlcipher.database",
        "root-v1",
    ):
        raise PermissionError("restore_unknown_key_material")
    if (bundle.archive_data_key.name, bundle.archive_data_key.key_id) != (
        "backup.archive",
        "archive-data-v1",
    ):
        raise PermissionError("restore_unknown_key_material")
    for material in bundle.audit_hmac_keys:
        result.append(
            (
                _target_for_material(material.name, material.key_id),
                material.root_key,
            )
        )
    for material in bundle.record_encryption_roots:
        result.append(
            (
                _target_for_material(material.name, material.key_id),
                material.root_key,
            )
        )
    targets = [target for target, _ in result]
    if len(set(targets)) != len(targets):
        raise PermissionError("restore_target_secret_collision")
    return tuple(result)


def _target_for_material(name: str, key_id: str) -> tuple[str, str]:
    _require_exact_material(name, key_id)
    known = _KNOWN_MATERIAL_TARGETS.get(name)
    if known is not None:
        return known
    raise PermissionError("restore_unknown_key_material")


def _require_exact_material(name: str, key_id: str) -> None:
    for value in (name, key_id):
        _require_text(value, "restore key material")
        lowered = value.lower().replace("_", "-")
        if any(token in lowered for token in _PROHIBITED_MATERIAL_TOKENS):
            raise PermissionError("restore_prohibited_key_material")


def _require_secret(provider: SecretProvider, service: str, account: str) -> bytes:
    value = provider.get(service, account)
    if type(value) is not bytes or not value:
        raise PermissionError("restore_staged_key_invalid")
    return value


def _require_key_material(value: object, label: str) -> bytes:
    if type(value) is not bytes or len(value) != 32:
        raise PermissionError(f"restore_{label}_key_invalid")
    return value


def _sqlite_table_exists(database: Any, table: str) -> bool:
    row = database.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    ).fetchone()
    return row is not None


def _sqlalchemy_table_exists(connection: Any, table: str) -> bool:
    row = connection.execute(
        text("SELECT 1 FROM sqlite_master WHERE type='table' AND name=:name"),
        {"name": table},
    ).first()
    return row is not None


def _require_b64_text(value: object) -> str:
    if type(value) is not str:
        raise PermissionError("restore_commitment_invalid")
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as error:
        raise PermissionError("restore_commitment_invalid") from error
    if base64.b64encode(decoded).decode("ascii") != value:
        raise PermissionError("restore_commitment_invalid")
    return value


def _record_root_commitment_hmac(name: str, key_id: str, key: bytes) -> str:
    payload = f"tuntun.record-root-commitment.v1:{name}:{key_id}".encode()
    return base64.b64encode(hmac.new(key, payload, hashlib.sha256).digest()).decode("ascii")


def _verify_restored_pin_code(
    database: Any,
    factor: RestoredPinAndCode,
    hmac_key: bytes,
) -> bool:
    if not _sqlite_table_exists(database, "owner_recovery_factors"):
        return False
    row = database.execute(
        "SELECT salt_b64, pin_hmac_b64, recovery_code_hmac_b64 "
        "FROM owner_recovery_factors "
        "WHERE kind='pin_recovery_code' AND recovery_code_used=0 "
        "ORDER BY credential_id LIMIT 1"
    ).fetchone()
    if row is None:
        return False
    salt_b64, pin_hmac_b64, recovery_code_hmac_b64 = row
    try:
        salt = base64.b64decode(_require_b64_text(salt_b64), validate=True)
        expected_pin = _pin_code_hmac(factor.pin, salt, hmac_key)
        expected_code = _pin_code_hmac(factor.recovery_code, salt, hmac_key)
        return hmac.compare_digest(
            expected_pin,
            _require_b64_text(pin_hmac_b64),
        ) and hmac.compare_digest(
            expected_code,
            _require_b64_text(recovery_code_hmac_b64),
        )
    except (PermissionError, ValueError):
        return False


def _verify_restored_passkey(database: Any, factor: RestoredPasskey) -> bool:
    if not _sqlite_table_exists(database, "owner_recovery_factors"):
        return False
    row = database.execute(
        "SELECT challenge, public_key_b64 "
        "FROM owner_recovery_factors "
        "WHERE kind='passkey' AND credential_id=? AND recovery_code_used=0 "
        "LIMIT 1",
        (factor.credential_id,),
    ).fetchone()
    if row is None:
        return False
    challenge, public_key_b64 = row
    if factor.challenge != challenge or not factor.signature_b64:
        return False
    try:
        public_key = ed25519.Ed25519PublicKey.from_public_bytes(
            base64.b64decode(_require_b64_text(public_key_b64), validate=True)
        )
        signature = base64.b64decode(_require_b64_text(factor.signature_b64), validate=True)
        public_key.verify(signature, _passkey_challenge_message(factor.challenge))
        return True
    except (InvalidSignature, PermissionError, ValueError):
        return False


def _pin_code_hmac(value: str, salt: bytes, hmac_key: bytes) -> str:
    payload = b"tuntun.restore.pin-code.v1:" + salt + value.encode("utf-8")
    return base64.b64encode(hmac.new(hmac_key, payload, hashlib.sha256).digest()).decode("ascii")


def _passkey_challenge_message(challenge: str) -> bytes:
    return b"tuntun.restore.passkey.v1:" + challenge.encode("utf-8")


def _journal_imported_secrets(journal: Mapping[str, object]) -> tuple[tuple[str, str], ...]:
    raw = journal.get("imported_secrets")
    if type(raw) is not list:
        raise PermissionError("restore_journal_invalid")
    result: list[tuple[str, str]] = []
    for item in raw:
        if (
            type(item) is not list
            or len(item) != 2
            or type(item[0]) is not str
            or type(item[1]) is not str
        ):
            raise PermissionError("restore_journal_invalid")
        result.append((item[0], item[1]))
    return tuple(result)


def _journal_staged_secrets(journal: Mapping[str, object]) -> tuple[StagedSecret, ...]:
    raw = journal.get("staged_secrets")
    if type(raw) is not list:
        raise PermissionError("restore_journal_invalid")
    result: list[StagedSecret] = []
    for item in raw:
        if (
            type(item) is not list
            or len(item) != 4
            or any(type(value) is not str for value in item)
        ):
            raise PermissionError("restore_journal_invalid")
        result.append(StagedSecret(item[0], item[1], item[2], item[3]))
    return tuple(result)


def _journal_path(journal: Mapping[str, object], key: str) -> Path | None:
    value = journal.get(key)
    if value is None:
        return None
    if type(value) is not str or not value:
        raise PermissionError("restore_journal_invalid")
    return Path(value)


def _fsync_file_and_parent(path: Path) -> None:
    with Path(path).open("rb") as handle:
        os.fsync(handle.fileno())
    _fsync_parent(path)


def _write_all_descriptor(descriptor: int, raw: bytes) -> None:
    remaining = memoryview(raw)
    while remaining:
        written = os.write(descriptor, remaining)
        if written <= 0:
            raise OSError("short write while persisting recovery state")
        remaining = remaining[written:]


def _fsync_parent(path: Path) -> None:
    parent = Path(path).parent
    if not parent.exists():
        return
    descriptor = os.open(parent, os.O_RDONLY | os.O_CLOEXEC)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _macos_console_user() -> str | None:
    if platform.system() != "Darwin":
        return None
    try:
        result = subprocess.run(
            ("/usr/bin/stat", "-f", "%Su", "/dev/console"),
            check=True,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    value = result.stdout.strip()
    return None if value in {"", "root"} else value


def _macos_filevault_status() -> str:
    if platform.system() != "Darwin":
        return ""
    try:
        result = subprocess.run(
            ("/usr/bin/fdesetup", "status"),
            check=True,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip()


def _macos_local_authentication() -> bool:
    try:
        import LocalAuthentication  # type: ignore[import-not-found]
    except ImportError:
        return False
    context = LocalAuthentication.LAContext.alloc().init()
    error = None
    ok = context.canEvaluatePolicy_error_(
        LocalAuthentication.LAPolicyDeviceOwnerAuthentication,
        error,
    )
    if ok is not True:
        return False
    finished = threading.Event()
    authorized = False

    def reply(success: object, error: object) -> None:
        nonlocal authorized
        authorized = success is True
        finished.set()

    context.evaluatePolicy_localizedReason_reply_(
        LocalAuthentication.LAPolicyDeviceOwnerAuthentication,
        "Authorize TunTun recovery bootstrap",
        reply,
    )
    return finished.wait(timeout=60) and authorized


class _InjectedRestoreCrash(RuntimeError):
    pass


def _error_code(error: BaseException) -> str:
    message = str(error)
    if message:
        return message
    return type(error).__name__


def _require_text(value: object, label: str) -> str:
    if type(value) is not str or not 1 <= len(value) <= 16_384:
        raise ValueError(f"{label} must be bounded text")
    return value


__all__ = [
    "ArchiveLabelVerifierPort",
    "BackupArchiveLabelVerifier",
    "BackupArchiveRecoveryReader",
    "EmptyInstallPort",
    "FileOwnerRecoveryStateRepository",
    "InMemoryOwnerRecoveryStateRepository",
    "KeychainRecoveryStager",
    "KeychainRestoreSwitcher",
    "KeychainStagedRestore",
    "MacOSEmptyInstallDetector",
    "MacOSRecoveryPresenceVerifier",
    "OwnerRecoveryState",
    "OwnerRecoveryStateRecorderPort",
    "PhysicalRecoveryPresenceVerifierPort",
    "RecoveryIntegrityVerifier",
    "RecoveryBackupReaderPort",
    "RecoveryBootstrap",
    "RecoveryPresenceReceipt",
    "RecoveryRequest",
    "RecoveryRequestVerifier",
    "RestoredOwnerFactorVerifier",
    "RestoredFactorVerifierPort",
    "RestoredPasskey",
    "RestoredPinAndCode",
    "RestoreIntegrityPort",
    "RestoreReceipt",
    "RestoreStagerPort",
    "RestoreSwitcherPort",
    "StagedSecret",
    "StagedRestore",
]
