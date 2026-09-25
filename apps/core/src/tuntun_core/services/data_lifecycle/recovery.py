from __future__ import annotations

import base64
import binascii
import fcntl
import hashlib
import hmac
import json
import os
import platform
import re
import stat
import subprocess
import threading
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID, uuid4

from sqlalchemy import text
from tuntun_core.api.auth_dtos import PasskeyAssertionApi
from tuntun_core.config.secure_paths import ensure_private_directory
from tuntun_core.services.audit.verifier import AuditVerifier
from tuntun_core.services.auth.webauthn import (
    StoredWebAuthnCredential,
    WebAuthnCeremonyRejected,
    WebAuthnCeremonyVerifier,
    WebAuthnRelyingParty,
)
from tuntun_core.services.secrets import SECRET_IDS, SecretProvider
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from .backup import recovery_private_key_to_identity
from .backup_format import (
    BackupFormatError,
    BackupReader,
    RecoveryKeyBundle,
    VerifiedBackup,
    VerifiedBackupStagedSnapshot,
    _parse_header,
    stage_current_verified_backup_snapshot,
)
from .deletion import ProfileDeletionOutcome
from .restore_reconciliation import restore_requires_reconciliation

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
_RECOVERY_WEBAUTHN_ACTION = "tuntun.owner-recovery.restore.v1"
_RECOVERY_WEBAUTHN_OPTIONS_RP_NAME = "Tuntun Owner Console"
_RECOVERY_WEBAUTHN_RP_ID = "localhost"
_RECOVERY_WEBAUTHN_ORIGIN = "http://localhost:8787"
_RECOVERY_WEBAUTHN_CHALLENGE_BYTES = 32
_RECOVERY_WEBAUTHN_CHALLENGE_TTL = timedelta(seconds=120)
_RECOVERY_HMAC_BINDING_LABEL = b"tuntun.restore.webauthn.binding.v1:"
_RECOVERY_HMAC_SNAPSHOT_LABEL = b"tuntun.restore.webauthn.snapshot.v1:"
_RECOVERY_JOURNAL_SCHEMA = "tuntun.restore.journal.v2"
_RECOVERY_JOURNAL_HMAC_LABEL = b"tuntun.restore.journal.v2:"
_RECOVERY_JOURNAL_SECRET_LABEL = b"tuntun.restore.journal.secret.v2:"
_RECOVERY_STAGING_INVENTORY_SCHEMA = "tuntun.restore.staging.v1"
_RECOVERY_STAGING_INVENTORY_HMAC_LABEL = b"tuntun.restore.staging.inventory.v1:"
_RECOVERY_STAGING_SECRET_LABEL = b"tuntun.restore.staging.secret.v1:"
_MAX_RECOVERY_JOURNAL_BYTES = 1_048_576
_MAX_RECOVERY_STAGING_INVENTORY_BYTES = 1_048_576
_MAX_RECOVERY_FILE_IDENTITY_BYTES = 4_294_967_296
_MAX_RECOVERY_JOURNAL_SECRETS = 16
_MAX_RECOVERY_JOURNAL_TEXT_BYTES = 256
_MAX_RECOVERY_JOURNAL_PATH_BYTES = 4096
_JOURNAL_HEX32 = re.compile(r"^[0-9a-f]{32}$", flags=re.ASCII)
_JOURNAL_HEX64 = re.compile(r"^[0-9a-f]{64}$", flags=re.ASCII)
_RECOVERY_JOURNAL_PHASES = frozenset(
    {
        "prepared",
        "database_staged",
        "database_publishing",
        "database_restored",
        "target_secrets_importing",
        "local_backup_slot_generated",
        "secrets_imported",
    }
)
_RECOVERY_JOURNAL_FIELDS = frozenset(
    {
        "archive_id",
        "database_identity",
        "database_path",
        "imported_secrets",
        "journal_hmac_b64",
        "journal_hmac_key_id",
        "manifest_sha256",
        "phase",
        "restore_id",
        "schema_version",
        "staged_secrets",
        "staging_database",
        "staging_database_identity",
    }
)
_RECOVERY_JOURNAL_IDENTITY_FIELDS = frozenset(
    {
        "bytes",
        "device",
        "inode",
        "mode",
        "nlink",
        "sha256",
        "uid",
    }
)
_RECOVERY_STAGING_INVENTORY_FIELDS = frozenset(
    {
        "archive_id",
        "inventory_hmac_b64",
        "manifest_sha256",
        "restore_id",
        "schema_version",
        "staged_secrets",
    }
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
    assertion: PasskeyAssertionApi | str = ""
    challenge: str = ""
    signature_b64: str = ""

    def __post_init__(self) -> None:
        _require_text(self.credential_id, "restored passkey credential id")
        if type(self.assertion) is str and len(self.assertion) > 16_384:
            raise ValueError("restored passkey assertion must be bounded text")
        if type(self.assertion) not in {str, PasskeyAssertionApi}:
            raise TypeError("restored passkey assertion must be exact")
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


class FreshMacRestoreBoundaryPort(Protocol):
    async def run(
        self,
        *,
        database: Path,
        key: bytes,
        operation_id: UUID,
        publish: Callable[[], Awaitable[RestoreReceipt]],
    ) -> RestoreReceipt: ...

    async def replay(
        self,
        *,
        database: Path,
        journal_exists: Callable[[], bool],
        rollback: Callable[[], Awaitable[None]],
    ) -> None: ...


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
    staging_inventory_path: Path | None = None
    restore_id: str = field(default_factory=lambda: str(uuid4()))
    restored_passkey_challenge: bytes = field(
        default_factory=lambda: os.urandom(_RECOVERY_WEBAUTHN_CHALLENGE_BYTES)
    )
    restored_passkey_id: str = "restored-passkey"
    unused_recovery_code: str = "unused-code-1"

    def __post_init__(self) -> None:
        _require_text(self.restore_id, "restore id")
        _require_key_material(self.restored_passkey_challenge, "restored_passkey_challenge")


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


class ProfileDeletionStartupReconcilerPort(Protocol):
    async def reconcile_pending(self) -> tuple[ProfileDeletionOutcome, ...]: ...


class ActionResultCleanupPort(Protocol):
    async def cleanup_orphaned_results(self, *, limit: int) -> tuple[str, ...]: ...


class OwnerRecoveryStateRecorderPort(Protocol):
    async def record(self, state: OwnerRecoveryState) -> None: ...


class RecoveryLockLeasePort(Protocol):
    def release(self) -> None: ...


class RecoveryLockPort(Protocol):
    def acquire(self) -> RecoveryLockLeasePort: ...


@dataclass(frozen=True, slots=True)
class StartupReconciliationResult:
    deletion_outcomes: tuple[ProfileDeletionOutcome, ...] = ()
    expired_download_tokens: tuple[str, ...] = ()


class DataLifecycleStartupReconciler:
    def __init__(
        self,
        *,
        restore_switcher: RestoreSwitcherPort | None = None,
        restore_stager: RestoreStagerPort | None = None,
        ownership_reconcile: Callable[[], Awaitable[None]] | None = None,
        profile_deletions: ProfileDeletionStartupReconcilerPort | None = None,
        action_results: ActionResultCleanupPort | None = None,
        download_cleanup_limit: int = 1024,
    ) -> None:
        if type(download_cleanup_limit) is not int or download_cleanup_limit < 1:
            raise ValueError("startup download cleanup limit must be positive")
        self._restore_switcher = restore_switcher
        self._restore_stager = restore_stager
        self._ownership_reconcile = ownership_reconcile
        self._profile_deletions = profile_deletions
        self._action_results = action_results
        self._download_cleanup_limit = download_cleanup_limit

    async def reconcile_pending(self) -> StartupReconciliationResult:
        if self._restore_switcher is not None:
            await self._restore_switcher.rollback_incomplete_restore()
        if self._restore_stager is not None:
            await _rollback_incomplete_stage(self._restore_stager)
        if self._ownership_reconcile is not None:
            await self._ownership_reconcile()
        deletion_outcomes: tuple[ProfileDeletionOutcome, ...] = ()
        if self._profile_deletions is not None:
            deletion_outcomes = await self._profile_deletions.reconcile_pending()
        expired_download_tokens: tuple[str, ...] = ()
        if self._action_results is not None:
            expired_download_tokens = await self._action_results.cleanup_orphaned_results(
                limit=self._download_cleanup_limit,
            )
        return StartupReconciliationResult(
            deletion_outcomes=deletion_outcomes,
            expired_download_tokens=expired_download_tokens,
        )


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


class _InProcessRecoveryLock:
    def __init__(self) -> None:
        self._lock = threading.Lock()

    def acquire(self) -> RecoveryLockLeasePort:
        if not self._lock.acquire(blocking=False):
            raise PermissionError("recovery_already_running")
        return _InProcessRecoveryLease(self._lock)


class _InProcessRecoveryLease:
    def __init__(self, lock: threading.Lock) -> None:
        self._lock = lock
        self._released = False

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        self._lock.release()


class FileRecoveryLock:
    """Process-wide recovery lock backed by an owner-only lockfile and kernel lock."""

    def __init__(self, path: Path) -> None:
        if not isinstance(path, Path):
            raise TypeError("recovery lock path must be a pathlib path")
        self._path = path

    def acquire(self) -> RecoveryLockLeasePort:
        ensure_private_directory(self._path.parent)
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
        descriptor = -1
        try:
            descriptor = os.open(self._path, flags, 0o600)
            stat_result = os.fstat(descriptor)
            _require_owned_regular_stat(
                stat_result,
                max_bytes=4096,
                invalid_code="recovery_lock_invalid",
                allow_empty=True,
            )
            os.fchmod(descriptor, 0o600)
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise PermissionError("recovery_already_running") from error
            except OSError as error:
                if getattr(error, "errno", None) in {
                    getattr(os, "EAGAIN", object()),
                    getattr(os, "EWOULDBLOCK", object()),
                }:
                    raise PermissionError("recovery_already_running") from error
                raise
            os.ftruncate(descriptor, 0)
            _write_all_descriptor(descriptor, f"pid={os.getpid()}\n".encode("ascii"))
            os.fsync(descriptor)
            return _FileRecoveryLease(descriptor)
        except PermissionError:
            if descriptor >= 0:
                os.close(descriptor)
            raise
        except OSError as error:
            if descriptor >= 0:
                os.close(descriptor)
            raise PermissionError("recovery_lock_invalid") from error


class _FileRecoveryLease:
    def __init__(self, descriptor: int) -> None:
        self._descriptor = descriptor
        self._released = False

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        try:
            fcntl.flock(self._descriptor, fcntl.LOCK_UN)
        finally:
            os.close(self._descriptor)

    def __del__(self) -> None:
        with suppress(BaseException):
            self.release()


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
        staging_inventory_path: Path | None = None,
    ) -> None:
        self._secrets = secret_provider
        self._staging_inventory_path = (
            None if staging_inventory_path is None else Path(staging_inventory_path)
        )

    async def decrypt_private(self, verified: object) -> KeychainStagedRestore:
        if type(verified) is not VerifiedBackup or verified.recovery_key_bundle is None:
            raise PermissionError("recovery_bundle_required")
        bundle = verified.recovery_key_bundle
        stage_id = uuid4().hex
        restore_id = str(uuid4())
        restored_passkey_challenge = os.urandom(_RECOVERY_WEBAUTHN_CHALLENGE_BYTES)
        staged: list[StagedSecret] = []
        staged_values: dict[tuple[str, str], bytes] = {}
        inventory_key: bytes | None = None
        try:
            for target, value in _restore_targets(bundle):
                staging = StagedSecret(
                    staging_service=_STAGING_SERVICE,
                    staging_account=f"{stage_id}.{target[0]}.{target[1]}",
                    target_service=target[0],
                    target_account=target[1],
                )
                staged_values[(staging.staging_service, staging.staging_account)] = value
                if inventory_key is None:
                    inventory_key = value
                self._write_staging_inventory(
                    verified=verified,
                    restore_id=restore_id,
                    staged=(*staged, staging),
                    staged_values=staged_values,
                    inventory_key=inventory_key,
                )
                self._secrets.set(staging.staging_service, staging.staging_account, value)
                staged.append(staging)
            return KeychainStagedRestore(
                verified=verified,
                recovery_bundle=bundle,
                staged_secrets=tuple(staged),
                database_snapshot=verified.path,
                secret_provider=self._secrets,
                staging_inventory_path=self._staging_inventory_path,
                restore_id=restore_id,
                restored_passkey_challenge=restored_passkey_challenge,
            )
        except BaseException:
            for secret in staged:
                with suppress(BaseException):
                    self._secrets.delete(secret.staging_service, secret.staging_account)
            raise

    async def rollback_incomplete_stage(self) -> None:
        if self._staging_inventory_path is None:
            return
        inventory = _read_recovery_staging_inventory(self._staging_inventory_path)
        if inventory is None:
            return
        staged = _staging_inventory_secrets(inventory)
        if not staged:
            _delete_recovery_staging_inventory(self._staging_inventory_path)
            return
        first_secret = staged[0][0]
        try:
            inventory_key = _require_secret(
                self._secrets,
                first_secret.staging_service,
                first_secret.staging_account,
            )
        except Exception:
            if any(
                self._secrets.exists(secret.staging_service, secret.staging_account)
                for secret, _owner_hmac_b64 in staged
            ):
                raise PermissionError("restore_staging_inventory_unverified") from None
            _delete_recovery_staging_inventory(self._staging_inventory_path)
            return
        _verify_recovery_staging_inventory(inventory, inventory_key)
        for secret, owner_hmac_b64 in staged:
            if not self._secrets.exists(secret.staging_service, secret.staging_account):
                continue
            value = _require_secret(self._secrets, secret.staging_service, secret.staging_account)
            expected = _staging_secret_owner_hmac(secret, value, inventory_key)
            if not hmac.compare_digest(owner_hmac_b64, expected):
                raise PermissionError("restore_staging_inventory_invalid")
        for secret, _owner_hmac_b64 in staged:
            self._secrets.delete(secret.staging_service, secret.staging_account)
        if any(
            self._secrets.exists(secret.staging_service, secret.staging_account)
            for secret, _owner_hmac_b64 in staged
        ):
            raise PermissionError("restore_staging_cleanup_failed")
        _delete_recovery_staging_inventory(self._staging_inventory_path)

    def _write_staging_inventory(
        self,
        *,
        verified: VerifiedBackup,
        restore_id: str,
        staged: Sequence[StagedSecret],
        staged_values: Mapping[tuple[str, str], bytes],
        inventory_key: bytes,
    ) -> None:
        if self._staging_inventory_path is None:
            return
        if not staged:
            return
        ensure_private_directory(self._staging_inventory_path.parent)
        payload: dict[str, object] = {
            "archive_id": verified.manifest.archive_id,
            "manifest_sha256": verified.manifest.manifest_sha256,
            "restore_id": restore_id,
            "schema_version": _RECOVERY_STAGING_INVENTORY_SCHEMA,
            "staged_secrets": [
                [
                    secret.staging_service,
                    secret.staging_account,
                    secret.target_service,
                    secret.target_account,
                    _staging_secret_owner_hmac(
                        secret,
                        staged_values[(secret.staging_service, secret.staging_account)],
                        inventory_key,
                    ),
                ]
                for secret in staged
            ],
        }
        payload["inventory_hmac_b64"] = _staging_inventory_hmac_b64(payload, inventory_key)
        _write_recovery_staging_inventory(self._staging_inventory_path, payload)


class RecoveryIntegrityVerifier:
    def __init__(
        self,
        *,
        database_opener: Callable[[Path, bytes], Any],
        engine_factory: Callable[[Path, bytes], Any],
        webauthn_verifier: WebAuthnCeremonyVerifier | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._database_opener = database_opener
        self._engine_factory = engine_factory
        self._webauthn_verifier = webauthn_verifier or _default_recovery_webauthn_verifier()
        self._clock = clock or _utc_now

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
            _prepare_restored_webauthn_challenge(
                database,
                temp,
                verifier=self._webauthn_verifier,
                now=self._clock(),
            )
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
        webauthn_verifier: WebAuthnCeremonyVerifier | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._database_opener = database_opener
        self._webauthn_verifier = webauthn_verifier or _default_recovery_webauthn_verifier()
        self._clock = clock or _utc_now

    async def verify_restored(self, factor: object, temp: object) -> bool:
        if type(temp) is not KeychainStagedRestore:
            return False
        database = self._database_opener(
            temp.database_snapshot,
            temp.recovery_bundle.sqlcipher_db_key.root_key,
        )
        try:
            if type(factor) is RestoredPasskey:
                return _verify_restored_passkey(
                    database,
                    factor,
                    temp,
                    verifier=self._webauthn_verifier,
                    now=self._clock(),
                )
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
        restore_boundary: FreshMacRestoreBoundaryPort,
        journal_path: Path | None = None,
        crash_after_phase: str | None = None,
        local_backup_slot_key_source: Callable[[], bytes] | None = None,
    ) -> None:
        self._secrets = secret_provider
        self._database_path = Path(database_path)
        self._restore_boundary = restore_boundary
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
        operation_id = UUID(temp.restore_id)
        return await self._restore_boundary.run(
            database=self._database_path,
            key=temp.recovery_bundle.sqlcipher_db_key.root_key,
            operation_id=operation_id,
            publish=lambda: self._atomic_import_without_provider_or_tls_locked(temp),
        )

    async def _atomic_import_without_provider_or_tls_locked(
        self, temp: KeychainStagedRestore
    ) -> RestoreReceipt:
        self._require_no_prohibited_credentials()
        imported: list[tuple[str, str, str]] = []
        staging_database: VerifiedBackupStagedSnapshot | None = None
        try:
            self._write_journal(
                phase="prepared",
                temp=temp,
                staging_database=None,
                imported=imported,
            )
            staging_database = self._copy_database_to_staging(temp.verified)
            self._write_journal(
                phase="database_staged",
                temp=temp,
                staging_database=staging_database.path,
                imported=imported,
            )
            self._write_journal(
                phase="database_publishing",
                temp=temp,
                staging_database=staging_database.path,
                imported=imported,
            )
            self._publish_database_noreplace(staging_database)
            self._write_journal(
                phase="database_restored",
                temp=temp,
                staging_database=staging_database.path,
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
                planned_import = self._planned_import(
                    temp,
                    secret.target_service,
                    secret.target_account,
                    value,
                )
                self._write_journal(
                    phase="target_secrets_importing",
                    temp=temp,
                    staging_database=staging_database.path,
                    imported=(*imported, planned_import),
                )
                self._secrets.set(secret.target_service, secret.target_account, value)
                self._crash_if("target_secret_written_before_confirm_journal")
                imported.append(planned_import)
                self._write_journal(
                    phase="target_secrets_importing",
                    temp=temp,
                    staging_database=staging_database.path,
                    imported=imported,
                )
            if not self._secrets.exists(*SECRET_IDS["backup"]):
                local_slot = _require_key_material(
                    self._local_backup_slot_key_source(),
                    "local_backup_slot",
                )
                planned_import = self._planned_import(
                    temp,
                    *SECRET_IDS["backup"],
                    local_slot,
                )
                self._write_journal(
                    phase="local_backup_slot_generated",
                    temp=temp,
                    staging_database=staging_database.path,
                    imported=(*imported, planned_import),
                )
                self._secrets.set(*SECRET_IDS["backup"], local_slot)
                self._crash_if("local_backup_slot_written_before_confirm_journal")
                imported.append(planned_import)
                self._write_journal(
                    phase="local_backup_slot_generated",
                    temp=temp,
                    staging_database=staging_database.path,
                    imported=imported,
                )
            self._require_no_prohibited_credentials()
            self._write_journal(
                phase="secrets_imported",
                temp=temp,
                staging_database=staging_database.path,
                imported=imported,
            )
            for secret in temp.staged_secrets:
                self._secrets.delete(secret.staging_service, secret.staging_account)
            staging_database.unlink_if_named()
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
                await self._rollback_incomplete_restore_locked()
            raise
        finally:
            if staging_database is not None:
                with suppress(OSError):
                    staging_database.close()

    async def rollback_temp_keys_and_data(self, temp: object) -> None:
        if type(temp) is not KeychainStagedRestore:
            return
        errors: list[BaseException] = []
        for secret in temp.staged_secrets:
            try:
                self._secrets.delete(secret.staging_service, secret.staging_account)
            except BaseException as error:
                errors.append(error)
        if errors:
            raise RuntimeError(_error_code(errors[0])) from errors[0]

    async def rollback_incomplete_restore(self) -> None:
        await self._restore_boundary.replay(
            database=self._database_path,
            journal_exists=lambda: os.path.lexists(self._journal_path),
            rollback=self._rollback_incomplete_restore_locked,
        )

    async def _rollback_incomplete_restore_locked(self) -> None:
        journal = self._read_journal()
        if journal is None:
            return
        phase = _journal_phase(journal)
        database_path = _journal_path(journal, "database_path")
        if database_path is None or database_path != self._database_path:
            raise PermissionError("restore_journal_invalid")
        journal_hmac_key = _journal_hmac_key(journal, self._secrets)
        owned_imports: list[tuple[str, str]] = []
        for service, account, owner_hmac_b64 in _journal_imported_secrets(journal):
            if _journal_secret_owned(
                self._secrets,
                service,
                account,
                owner_hmac_b64,
                journal_hmac_key,
            ):
                owned_imports.append((service, account))
        errors: list[BaseException] = []
        unsafe_recovery_state = False
        database_owned = _journal_database_owned_for_phase(
            phase=phase,
            database_path=database_path,
            journal=journal,
        )
        if database_path.exists() and not database_owned:
            unsafe_recovery_state = True
        staging_database = _journal_path(journal, "staging_database")
        staging_deleted = False
        if staging_database is not None:
            _require_staging_database_path(staging_database, self._database_path.parent)
            if _journal_identity_matches(
                staging_database,
                journal.get("staging_database_identity"),
            ):
                try:
                    staging_database.unlink()
                    staging_deleted = True
                except FileNotFoundError:
                    staging_deleted = True
                except OSError as error:
                    errors.append(error)
        if database_owned:
            try:
                database_path.unlink()
            except FileNotFoundError:
                pass
            except OSError as error:
                errors.append(error)
        if staging_database is not None and not staging_deleted:
            if _journal_identity_matches(
                staging_database,
                journal.get("staging_database_identity"),
            ):
                try:
                    staging_database.unlink()
                    staging_deleted = True
                except FileNotFoundError:
                    staging_deleted = True
                except OSError as error:
                    errors.append(error)
            elif staging_database.exists():
                unsafe_recovery_state = True
        if unsafe_recovery_state:
            _fsync_parent(self._database_path)
            return
        for service, account in owned_imports:
            try:
                self._secrets.delete(service, account)
            except BaseException as error:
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

    def _copy_database_to_staging(self, verified: VerifiedBackup) -> VerifiedBackupStagedSnapshot:
        ensure_private_directory(self._database_path.parent)
        if self._database_path.exists():
            raise PermissionError("restore_database_exists")
        temporary = self._database_path.with_name(f".{self._database_path.name}.{uuid4().hex}.tmp")
        staged: VerifiedBackupStagedSnapshot | None = None
        try:
            staged = stage_current_verified_backup_snapshot(
                verified,
                temporary,
                invalid_code="restore_verified_snapshot_invalid",
            )
            _fsync_parent(temporary)
            return staged
        except BaseException:
            if staged is not None:
                with suppress(OSError):
                    staged.close()
            with suppress(OSError):
                temporary.unlink()
            raise

    def _publish_database_noreplace(self, source: VerifiedBackupStagedSnapshot) -> None:
        if self._database_path.exists():
            raise PermissionError("restore_database_exists")
        source.require_named()
        published_identity: Mapping[str, object] | None = None
        try:
            os.link(source.path, self._database_path)
            source.require_published_at(self._database_path)
            published_identity = _file_identity(self._database_path)
            os.fsync(source.descriptor)
            _fsync_parent(self._database_path)
        except BaseException:
            if published_identity is not None and _journal_identity_matches(
                self._database_path,
                published_identity,
            ):
                with suppress(OSError):
                    self._database_path.unlink()
            raise

    def _require_no_prohibited_credentials(self) -> None:
        if any(
            self._secrets.exists(*secret_id)
            for secret_id in (*_PROHIBITED_SECRET_IDS, *_TLS_PRIVATE_SECRET_IDS)
        ):
            raise PermissionError("restore_imported_prohibited_credentials")

    def _planned_import(
        self,
        temp: KeychainStagedRestore,
        service: str,
        account: str,
        value: bytes,
    ) -> tuple[str, str, str]:
        _, hmac_key = _restore_webauthn_hmac_material(temp)
        return (
            service,
            account,
            _journal_secret_owner_hmac(service, account, value, hmac_key),
        )

    def _write_journal(
        self,
        *,
        phase: str,
        temp: KeychainStagedRestore,
        staging_database: Path | None,
        imported: Sequence[tuple[str, str, str]],
    ) -> None:
        _require_text(phase, "owner recovery journal phase")
        if phase not in _RECOVERY_JOURNAL_PHASES:
            raise PermissionError("restore_journal_invalid")
        ensure_private_directory(self._journal_path.parent)
        hmac_key_id, hmac_key = _restore_webauthn_hmac_material(temp)
        payload = {
            "archive_id": temp.verified.manifest.archive_id,
            "database_path": str(self._database_path),
            "database_identity": _file_identity(self._database_path),
            "imported_secrets": [
                [service, account, _journal_hmac_text(owner_hmac_b64)]
                for service, account, owner_hmac_b64 in imported
            ],
            "journal_hmac_key_id": hmac_key_id,
            "manifest_sha256": temp.verified.manifest.manifest_sha256,
            "phase": phase,
            "restore_id": temp.restore_id,
            "schema_version": _RECOVERY_JOURNAL_SCHEMA,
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
            "staging_database_identity": None
            if staging_database is None
            else _file_identity(staging_database),
        }
        payload["journal_hmac_b64"] = _journal_hmac_b64(payload, hmac_key)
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
        raw = _read_owned_regular_file(
            self._journal_path,
            max_bytes=_MAX_RECOVERY_JOURNAL_BYTES,
            invalid_code="restore_journal_invalid",
            allow_empty=False,
            max_links=1,
        )
        if raw is None:
            return None
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as error:
            raise PermissionError("restore_journal_invalid") from error
        if type(parsed) is not dict:
            raise PermissionError("restore_journal_invalid")
        _validate_recovery_journal_schema(parsed, expected_database_path=self._database_path)
        _verify_journal_hmac(parsed, self._secrets)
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
        recovery_lock: RecoveryLockPort | None = None,
    ) -> None:
        self._install = install
        self._requests = RecoveryRequestVerifier(presence_verifier, archive_labels)
        self._reader = reader
        self._stager = stager
        self._integrity = integrity
        self._factor_verifier = factor_verifier
        self._switcher = switcher
        self._states = state_recorder or _NoopOwnerRecoveryStateRecorder()
        self._recovery_lock = recovery_lock or _InProcessRecoveryLock()

    async def stage(self, request: RecoveryRequest) -> StagedRestore:
        temp: object | None = None
        lease: RecoveryLockLeasePort | None = None
        try:
            lease = self._recovery_lock.acquire()
            await self._switcher.rollback_incomplete_restore()
            await _rollback_incomplete_stage(self._stager)
            self._install.require_empty()
            await self._requests.require_exact(request)
            verified = self._reader.verify(request.archive, request.recovery_private_key)
            temp = await self._stager.decrypt_private(verified)
            await self._integrity.verify_database_keys_segments(temp)
            await self._states.record(OwnerRecoveryState(phase="staged"))
            return StagedRestore(
                temp,
                self._factor_verifier,
                self._switcher,
                self._states,
                recovery_lock_lease=lease,
            )
        except BaseException as error:
            if temp is not None:
                await _rollback_preserving(
                    switcher=self._switcher,
                    temp=temp,
                    states=self._states,
                    primary=error,
                )
            if lease is not None:
                lease.release()
            raise


async def _rollback_incomplete_stage(stager: RestoreStagerPort) -> None:
    rollback = getattr(stager, "rollback_incomplete_stage", None)
    if callable(rollback):
        await rollback()


class StagedRestore:
    def __init__(
        self,
        temp: object,
        factor_verifier: RestoredFactorVerifierPort,
        switcher: RestoreSwitcherPort,
        states: OwnerRecoveryStateRecorderPort | None = None,
        recovery_lock_lease: RecoveryLockLeasePort | None = None,
    ) -> None:
        self._temp = temp
        self._factor_verifier = factor_verifier
        self._switcher = switcher
        self._states = states or _NoopOwnerRecoveryStateRecorder()
        self._recovery_lock_lease = recovery_lock_lease
        self._closed = False

    async def activate(self, factor: object) -> RestoreReceipt:
        primary: BaseException | None = None
        completed_import = False
        receipt: RestoreReceipt | None = None
        try:
            if self._closed:
                raise PermissionError("restore_stage_closed")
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
                completed_import = True
                await self._states.record(OwnerRecoveryState(phase="activated"))
            except BaseException as error:
                if completed_import or restore_requires_reconciliation(error):
                    await self._record_pending_preserving(error)
                else:
                    await _rollback_preserving(
                        switcher=self._switcher,
                        temp=self._temp,
                        states=self._states,
                        primary=error,
                    )
                raise
        except BaseException as error:
            primary = error
        finally:
            primary = await self._finish_cleanup(primary, completed_import=completed_import)
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)
        assert receipt is not None
        return receipt

    async def _record_pending_preserving(self, primary: BaseException) -> None:
        try:
            await self._states.record(
                OwnerRecoveryState(
                    phase="restore_closure_pending",
                    primary_error=_error_code(primary),
                )
            )
        except BaseException as error:
            _note_recovery_cleanup(primary, error)

    async def abort(self) -> None:
        primary: BaseException | None = None
        try:
            if not self._closed:
                await _rollback_preserving(
                    switcher=self._switcher,
                    temp=self._temp,
                    states=self._states,
                    primary=PermissionError("restore_stage_aborted"),
                )
        except BaseException as error:
            primary = error
        finally:
            primary = await self._finish_cleanup(primary, completed_import=False)
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

    async def _finish_cleanup(
        self, primary: BaseException | None, *, completed_import: bool
    ) -> BaseException | None:
        cleanups: tuple[Callable[[], None], ...] = (
            lambda: _delete_staging_inventory_for_temp(self._temp),
            self._release_recovery_lock,
        )
        for cleanup in cleanups:
            try:
                cleanup()
            except BaseException as error:
                if primary is None:
                    primary = error
                    if completed_import:
                        await self._record_pending_preserving(primary)
                else:
                    _note_recovery_cleanup(primary, error)
        return primary

    def _release_recovery_lock(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._recovery_lock_lease is not None:
            self._recovery_lock_lease.release()

    def __del__(self) -> None:
        with suppress(BaseException):
            self._release_recovery_lock()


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
    try:
        await states.record(
            OwnerRecoveryState(
                phase=phase,
                primary_error=_error_code(primary),
                rollback_errors=tuple(rollback_errors),
            )
        )
    except BaseException as error:
        _note_recovery_cleanup(primary, error)


def _note_recovery_cleanup(primary: BaseException, secondary: BaseException) -> None:
    if primary is not secondary:
        try:  # noqa: SIM105 - diagnostics must not allocate a context manager.
            BaseException.add_note(primary, "additional recovery cleanup failure")
        except BaseException:
            pass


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


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _default_recovery_webauthn_verifier() -> WebAuthnCeremonyVerifier:
    return WebAuthnCeremonyVerifier(
        WebAuthnRelyingParty(
            rp_id=_RECOVERY_WEBAUTHN_RP_ID,
            origin=_RECOVERY_WEBAUTHN_ORIGIN,
            rp_name=_RECOVERY_WEBAUTHN_OPTIONS_RP_NAME,
        )
    )


def _prepare_restored_webauthn_challenge(
    database: Any,
    temp: KeychainStagedRestore,
    *,
    verifier: WebAuthnCeremonyVerifier,
    now: datetime,
) -> None:
    if not (
        _sqlite_table_exists(database, "webauthn_credentials")
        and _sqlite_table_exists(database, "webauthn_challenges")
    ):
        return
    existing = database.execute(
        "SELECT 1 FROM webauthn_challenges WHERE id=?",
        (temp.restore_id,),
    ).fetchone()
    if existing is not None:
        return
    credential_rows = database.execute(
        "SELECT household_id,subject_id,credential_id_bytes,rp_id,origin,owner_generation,"
        "profile_version FROM webauthn_credentials "
        "WHERE capability='owner_admin' AND revoked_at IS NULL AND rp_id=? AND origin=? "
        "ORDER BY created_at,id LIMIT 32",
        (_RECOVERY_WEBAUTHN_RP_ID, _RECOVERY_WEBAUTHN_ORIGIN),
    ).fetchall()
    if not credential_rows:
        return
    household_id, subject_id, _, rp_id, origin, owner_generation, profile_version = credential_rows[
        0
    ]
    allow_credentials = tuple(_db_blob(row[2], "webauthn credential id") for row in credential_rows)
    options = verifier.authentication_options(
        challenge=temp.restored_passkey_challenge,
        allow_credential_ids=allow_credentials,
    )
    binding_json = _restore_webauthn_binding_json(temp)
    hmac_key_id, hmac_key = _restore_webauthn_hmac_material(temp)
    binding_hmac = _restore_webauthn_binding_hmac(binding_json, hmac_key)
    challenge_sha256 = hashlib.sha256(temp.restored_passkey_challenge).digest()
    snapshot_hmac = _restore_webauthn_snapshot_hmac(
        challenge=temp.restored_passkey_challenge,
        binding_json=binding_json,
        binding_hmac=binding_hmac,
        key=hmac_key,
    )
    database.execute(
        "INSERT INTO webauthn_challenges "
        "(id,purpose,challenge_bytes,challenge_sha256,public_key_options_json,binding_json,"
        "binding_hmac_key_id,binding_hmac,snapshot_hmac_key_id,snapshot_hmac,household_id,"
        "subject_id,credential_id,prepared_mutation_id,auth_grant_id,admin_session_id,"
        "idempotency_key,access_mode,rp_id,origin,capability,owner_generation,profile_version,"
        "session_version,issued_at,expires_at,consumed_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            temp.restore_id,
            "restore",
            temp.restored_passkey_challenge,
            challenge_sha256,
            options.public_key_options_json.encode("utf-8"),
            binding_json,
            hmac_key_id,
            binding_hmac,
            hmac_key_id,
            snapshot_hmac,
            _db_text(household_id, "webauthn household"),
            _db_text(subject_id, "webauthn subject"),
            None,
            None,
            None,
            None,
            temp.restore_id,
            "loopback",
            _db_text(rp_id, "webauthn rp"),
            _db_text(origin, "webauthn origin"),
            "owner_admin",
            _db_int(owner_generation, "webauthn owner generation"),
            _db_int(profile_version, "webauthn profile version"),
            None,
            utc_storage(now),
            utc_storage(now + _RECOVERY_WEBAUTHN_CHALLENGE_TTL),
            None,
        ),
    )
    database.commit()


def _verify_restored_pin_code(
    database: Any,
    factor: RestoredPinAndCode,
    hmac_key: bytes,
) -> bool:
    if not _sqlite_table_exists(database, "owner_recovery_factors"):
        return False
    database.execute("BEGIN IMMEDIATE")
    try:
        row = database.execute(
            "SELECT credential_id, salt_b64, pin_hmac_b64, recovery_code_hmac_b64 "
            "FROM owner_recovery_factors "
            "WHERE kind='pin_recovery_code' AND recovery_code_used=0 "
            "ORDER BY credential_id LIMIT 1"
        ).fetchone()
        if row is None:
            database.rollback()
            return False
        credential_id, salt_b64, pin_hmac_b64, recovery_code_hmac_b64 = row
        salt = base64.b64decode(_require_b64_text(salt_b64), validate=True)
        expected_pin = _pin_code_hmac(factor.pin, salt, hmac_key)
        expected_code = _pin_code_hmac(factor.recovery_code, salt, hmac_key)
        verified = hmac.compare_digest(
            expected_pin,
            _require_b64_text(pin_hmac_b64),
        ) and hmac.compare_digest(
            expected_code,
            _require_b64_text(recovery_code_hmac_b64),
        )
        if not verified:
            database.rollback()
            return False
        changed = database.execute(
            "UPDATE owner_recovery_factors SET recovery_code_used=1 "
            "WHERE kind='pin_recovery_code' AND credential_id=? AND recovery_code_used=0",
            (credential_id,),
        ).rowcount
        if changed != 1:
            database.rollback()
            return False
        database.commit()
        return True
    except (PermissionError, ValueError):
        with suppress(BaseException):
            database.rollback()
        return False


def _verify_restored_passkey(
    database: Any,
    factor: RestoredPasskey,
    temp: KeychainStagedRestore,
    *,
    verifier: WebAuthnCeremonyVerifier,
    now: datetime,
) -> bool:
    if type(factor.assertion) is not PasskeyAssertionApi:
        return False
    if factor.credential_id != factor.assertion.credential_id_b64:
        return False
    if factor.challenge or factor.signature_b64:
        return False
    if not (
        _sqlite_table_exists(database, "webauthn_credentials")
        and _sqlite_table_exists(database, "webauthn_challenges")
    ):
        return False
    try:
        credential_id = _decode_canonical_b64(factor.assertion.credential_id_b64, "credential id")
        credential_hash = hashlib.sha256(credential_id).digest()
        challenge_hash = hashlib.sha256(temp.restored_passkey_challenge).digest()
        database.execute("BEGIN IMMEDIATE")
        credential_row = database.execute(
            "SELECT id,household_id,subject_id,credential_id_bytes,public_key_cose,user_handle,"
            "sign_count,rp_id,origin,owner_generation,profile_version FROM webauthn_credentials "
            "WHERE credential_id_sha256=? AND capability='owner_admin' AND revoked_at IS NULL "
            "ORDER BY credential_version DESC LIMIT 1",
            (credential_hash,),
        ).fetchone()
        if credential_row is None:
            database.rollback()
            return False
        (
            credential_uuid,
            credential_household,
            credential_subject,
            stored_credential_id,
            public_key_cose,
            user_handle,
            current_sign_count,
            credential_rp_id,
            credential_origin,
            credential_owner_generation,
            credential_profile_version,
        ) = credential_row
        stored_credential_id = _db_blob(stored_credential_id, "webauthn credential id")
        if not hmac.compare_digest(stored_credential_id, credential_id):
            database.rollback()
            return False
        challenge_row = database.execute(
            "SELECT id,challenge_bytes,binding_json,binding_hmac_key_id,binding_hmac,"
            "snapshot_hmac_key_id,snapshot_hmac,household_id,subject_id,rp_id,origin,capability,"
            "owner_generation,profile_version,expires_at,consumed_at FROM webauthn_challenges "
            "WHERE purpose='restore' AND challenge_sha256=? ORDER BY issued_at DESC LIMIT 1",
            (challenge_hash,),
        ).fetchone()
        if challenge_row is None:
            database.rollback()
            return False
        if not _restored_webauthn_challenge_matches(
            challenge_row,
            temp,
            credential_household=_db_text(credential_household, "webauthn household"),
            credential_subject=_db_text(credential_subject, "webauthn subject"),
            credential_rp_id=_db_text(credential_rp_id, "webauthn rp"),
            credential_origin=_db_text(credential_origin, "webauthn origin"),
            credential_owner_generation=_db_int(
                credential_owner_generation,
                "webauthn owner generation",
            ),
            credential_profile_version=_db_int(
                credential_profile_version,
                "webauthn profile version",
            ),
            now=now,
        ):
            database.rollback()
            return False
        verified = verifier.verify_assertion(
            assertion=factor.assertion,
            expected_challenge=temp.restored_passkey_challenge,
            credential=StoredWebAuthnCredential(
                credential_id=stored_credential_id,
                public_key_cose=_db_blob(public_key_cose, "webauthn public key"),
                current_sign_count=_db_int(current_sign_count, "webauthn sign count"),
                user_handle=_db_blob(user_handle, "webauthn user handle"),
            ),
        )
        if not hmac.compare_digest(verified.credential_id, stored_credential_id):
            database.rollback()
            return False
        if not hmac.compare_digest(
            verified.user_handle or b"",
            _db_blob(user_handle, "webauthn user handle"),
        ):
            database.rollback()
            return False
        now_text = utc_storage(now)
        changed = database.execute(
            "UPDATE webauthn_challenges SET consumed_at=? "
            "WHERE id=? AND purpose='restore' AND consumed_at IS NULL AND expires_at>?",
            (now_text, _db_text(challenge_row[0], "webauthn challenge"), now_text),
        ).rowcount
        if changed != 1:
            database.rollback()
            return False
        changed = database.execute(
            "UPDATE webauthn_credentials SET sign_count=?,last_used_at=? "
            "WHERE id=? AND sign_count=? AND revoked_at IS NULL",
            (
                verified.new_sign_count,
                now_text,
                _db_text(credential_uuid, "webauthn credential"),
                _db_int(current_sign_count, "webauthn sign count"),
            ),
        ).rowcount
        if changed != 1:
            database.rollback()
            return False
        database.commit()
        return True
    except (
        PermissionError,
        ValueError,
        TypeError,
        WebAuthnCeremonyRejected,
        binascii.Error,
    ):
        with suppress(BaseException):
            database.rollback()
        return False


def _restored_webauthn_challenge_matches(
    row: Sequence[object],
    temp: KeychainStagedRestore,
    *,
    credential_household: str,
    credential_subject: str,
    credential_rp_id: str,
    credential_origin: str,
    credential_owner_generation: int,
    credential_profile_version: int,
    now: datetime,
) -> bool:
    (
        challenge_id,
        challenge_bytes,
        binding_json,
        binding_hmac_key_id,
        binding_hmac,
        snapshot_hmac_key_id,
        snapshot_hmac,
        household_id,
        subject_id,
        rp_id,
        origin,
        capability,
        owner_generation,
        profile_version,
        expires_at,
        consumed_at,
    ) = row
    try:
        if _db_text(challenge_id, "webauthn challenge") != temp.restore_id:
            return False
        if consumed_at is not None:
            return False
        if parse_utc_storage(_db_text(expires_at, "webauthn challenge expiry")) <= now:
            return False
        if not hmac.compare_digest(
            _db_blob(challenge_bytes, "webauthn challenge"),
            temp.restored_passkey_challenge,
        ):
            return False
        if _db_text(household_id, "webauthn household") != credential_household:
            return False
        if _db_text(subject_id, "webauthn subject") != credential_subject:
            return False
        if _db_text(rp_id, "webauthn rp") != credential_rp_id:
            return False
        if _db_text(origin, "webauthn origin") != credential_origin:
            return False
        if _db_text(capability, "webauthn capability") != "owner_admin":
            return False
        if _db_int(owner_generation, "webauthn owner generation") != credential_owner_generation:
            return False
        if _db_int(profile_version, "webauthn profile version") != credential_profile_version:
            return False
        expected_binding = _restore_webauthn_binding_json(temp)
        actual_binding = _db_blob(binding_json, "webauthn restore binding")
        if not hmac.compare_digest(actual_binding, expected_binding):
            return False
        expected_hmac_key_id, hmac_key = _restore_webauthn_hmac_material(temp)
        if _db_text(binding_hmac_key_id, "webauthn binding key") != expected_hmac_key_id:
            return False
        if _db_text(snapshot_hmac_key_id, "webauthn snapshot key") != expected_hmac_key_id:
            return False
        actual_binding_hmac = _db_blob(binding_hmac, "webauthn binding hmac")
        expected_binding_hmac = _restore_webauthn_binding_hmac(expected_binding, hmac_key)
        if not hmac.compare_digest(actual_binding_hmac, expected_binding_hmac):
            return False
        expected_snapshot_hmac = _restore_webauthn_snapshot_hmac(
            challenge=temp.restored_passkey_challenge,
            binding_json=expected_binding,
            binding_hmac=expected_binding_hmac,
            key=hmac_key,
        )
        return hmac.compare_digest(
            _db_blob(snapshot_hmac, "webauthn snapshot hmac"),
            expected_snapshot_hmac,
        )
    except (PermissionError, ValueError, TypeError):
        return False


def _restore_webauthn_binding_json(temp: KeychainStagedRestore) -> bytes:
    payload = {
        "action": _RECOVERY_WEBAUTHN_ACTION,
        "archive_id": temp.verified.manifest.archive_id,
        "database_snapshot": {
            "bytes": temp.verified.plaintext_bytes,
            "device": temp.verified.device,
            "inode": temp.verified.inode,
            "path": str(temp.database_snapshot),
            "plaintext_sha256": temp.verified.plaintext_sha256,
        },
        "manifest_sha256": temp.verified.manifest.manifest_sha256,
        "restore_id": temp.restore_id,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _restore_webauthn_hmac_material(temp: KeychainStagedRestore) -> tuple[str, bytes]:
    if not temp.recovery_bundle.audit_hmac_keys:
        raise PermissionError("restore_webauthn_hmac_key_missing")
    material = temp.recovery_bundle.audit_hmac_keys[0]
    _require_exact_material(material.name, material.key_id)
    return f"{material.name}:{material.key_id}", _require_key_material(
        material.root_key,
        "webauthn_hmac",
    )


def _restore_webauthn_binding_hmac(binding_json: bytes, key: bytes) -> bytes:
    return hmac.new(key, _RECOVERY_HMAC_BINDING_LABEL + binding_json, hashlib.sha256).digest()


def _restore_webauthn_snapshot_hmac(
    *,
    challenge: bytes,
    binding_json: bytes,
    binding_hmac: bytes,
    key: bytes,
) -> bytes:
    payload = (
        _RECOVERY_HMAC_SNAPSHOT_LABEL
        + challenge
        + hashlib.sha256(binding_json).digest()
        + binding_hmac
    )
    return hmac.new(key, payload, hashlib.sha256).digest()


def _decode_canonical_b64(value: str, label: str) -> bytes:
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as error:
        raise PermissionError(f"restore_webauthn_{label.replace(' ', '_')}_invalid") from error
    if base64.b64encode(decoded).decode("ascii") != value:
        raise PermissionError(f"restore_webauthn_{label.replace(' ', '_')}_invalid")
    if not decoded:
        raise PermissionError(f"restore_webauthn_{label.replace(' ', '_')}_invalid")
    return decoded


def _db_blob(value: object, label: str) -> bytes:
    if type(value) is bytes and value:
        return value
    if type(value) is memoryview and len(value) > 0:
        return bytes(value)
    raise PermissionError(f"restore_{label.replace(' ', '_')}_invalid")


def _db_text(value: object, label: str) -> str:
    if type(value) is str and value:
        return value
    raise PermissionError(f"restore_{label.replace(' ', '_')}_invalid")


def _db_int(value: object, label: str) -> int:
    if type(value) is int and value >= 0:
        return value
    raise PermissionError(f"restore_{label.replace(' ', '_')}_invalid")


def _pin_code_hmac(value: str, salt: bytes, hmac_key: bytes) -> str:
    payload = b"tuntun.restore.pin-code.v1:" + salt + value.encode("utf-8")
    return base64.b64encode(hmac.new(hmac_key, payload, hashlib.sha256).digest()).decode("ascii")


def _file_identity(path: Path) -> dict[str, object] | None:
    opened = _open_owned_regular_file(
        path,
        max_bytes=_MAX_RECOVERY_FILE_IDENTITY_BYTES,
        invalid_code="restore_file_invalid",
        allow_empty=True,
        max_links=2,
    )
    if opened is None:
        return None
    descriptor, stat_result = opened
    try:
        digest = _file_sha256_from_descriptor(
            descriptor,
            max_bytes=_MAX_RECOVERY_FILE_IDENTITY_BYTES,
            invalid_code="restore_file_invalid",
        )
        _require_descriptor_still_names_path(
            descriptor,
            path,
            stat_result,
            invalid_code="restore_file_invalid",
            max_links=2,
        )
    finally:
        os.close(descriptor)
    return {
        "bytes": stat_result.st_size,
        "device": stat_result.st_dev,
        "inode": stat_result.st_ino,
        "mode": stat.S_IMODE(stat_result.st_mode),
        "nlink": stat_result.st_nlink,
        "sha256": digest,
        "uid": stat_result.st_uid,
    }


def _file_sha256(path: Path) -> str:
    opened = _open_owned_regular_file(
        path,
        max_bytes=_MAX_RECOVERY_FILE_IDENTITY_BYTES,
        invalid_code="restore_file_invalid",
        allow_empty=True,
        max_links=2,
    )
    if opened is None:
        raise FileNotFoundError(path)
    descriptor, initial = opened
    try:
        digest = _file_sha256_from_descriptor(
            descriptor,
            max_bytes=_MAX_RECOVERY_FILE_IDENTITY_BYTES,
            invalid_code="restore_file_invalid",
        )
        _require_descriptor_still_names_path(
            descriptor,
            path,
            initial,
            invalid_code="restore_file_invalid",
            max_links=2,
        )
        return digest
    finally:
        os.close(descriptor)


def _read_owned_regular_file(
    path: Path,
    *,
    max_bytes: int,
    invalid_code: str,
    allow_empty: bool,
    max_links: int,
) -> bytes | None:
    opened = _open_owned_regular_file(
        path,
        max_bytes=max_bytes,
        invalid_code=invalid_code,
        allow_empty=allow_empty,
        max_links=max_links,
    )
    if opened is None:
        return None
    descriptor, initial = opened
    try:
        raw = _read_descriptor_bytes(
            descriptor,
            max_bytes=max_bytes,
            invalid_code=invalid_code,
        )
        if not allow_empty and not raw:
            raise PermissionError(invalid_code)
        _require_descriptor_still_names_path(
            descriptor,
            path,
            initial,
            invalid_code=invalid_code,
            max_links=max_links,
        )
        return raw
    finally:
        os.close(descriptor)


def _open_owned_regular_file(
    path: Path,
    *,
    max_bytes: int,
    invalid_code: str,
    allow_empty: bool,
    max_links: int,
) -> tuple[int, os.stat_result] | None:
    if not isinstance(path, Path) or not path.is_absolute():
        raise PermissionError(invalid_code)
    flags = (
        os.O_RDONLY
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    try:
        descriptor = os.open(path, flags)
    except FileNotFoundError:
        return None
    except OSError as error:
        raise PermissionError(invalid_code) from error
    try:
        initial = os.fstat(descriptor)
        _require_owned_regular_stat(
            initial,
            max_bytes=max_bytes,
            invalid_code=invalid_code,
            allow_empty=allow_empty,
            max_links=max_links,
        )
        return descriptor, initial
    except BaseException:
        os.close(descriptor)
        raise


def _require_owned_regular_stat(
    stat_result: os.stat_result,
    *,
    max_bytes: int,
    invalid_code: str,
    allow_empty: bool,
    max_links: int = 1,
) -> None:
    if (
        not stat.S_ISREG(stat_result.st_mode)
        or stat_result.st_uid != os.geteuid()
        or stat.S_IMODE(stat_result.st_mode) & 0o077
        or stat_result.st_nlink < 1
        or stat_result.st_nlink > max_links
        or stat_result.st_size < 0
        or stat_result.st_size > max_bytes
        or (not allow_empty and stat_result.st_size == 0)
    ):
        raise PermissionError(invalid_code)


def _read_descriptor_bytes(
    descriptor: int,
    *,
    max_bytes: int,
    invalid_code: str,
) -> bytes:
    digestible = bytearray()
    while True:
        chunk = os.read(descriptor, min(1024 * 1024, max_bytes + 1 - len(digestible)))
        if not chunk:
            break
        digestible.extend(chunk)
        if len(digestible) > max_bytes:
            raise PermissionError(invalid_code)
    return bytes(digestible)


def _file_sha256_from_descriptor(
    descriptor: int,
    *,
    max_bytes: int,
    invalid_code: str,
) -> str:
    digest = hashlib.sha256()
    total = 0
    while True:
        chunk = os.read(descriptor, min(1024 * 1024, max_bytes + 1 - total))
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise PermissionError(invalid_code)
        digest.update(chunk)
    return digest.hexdigest()


def _require_descriptor_still_names_path(
    descriptor: int,
    path: Path,
    initial: os.stat_result,
    *,
    invalid_code: str,
    max_links: int,
) -> None:
    final = os.fstat(descriptor)
    _require_owned_regular_stat(
        final,
        max_bytes=max(initial.st_size, final.st_size),
        invalid_code=invalid_code,
        allow_empty=True,
        max_links=max_links,
    )
    try:
        path_stat = os.stat(path, follow_symlinks=False)
    except OSError as error:
        raise PermissionError(invalid_code) from error
    _require_owned_regular_stat(
        path_stat,
        max_bytes=max(initial.st_size, path_stat.st_size),
        invalid_code=invalid_code,
        allow_empty=True,
        max_links=max_links,
    )
    stable_fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_size", "st_nlink")
    if any(getattr(final, field) != getattr(initial, field) for field in stable_fields):
        raise PermissionError(invalid_code)
    if any(getattr(path_stat, field) != getattr(initial, field) for field in stable_fields):
        raise PermissionError(invalid_code)


def _journal_secret_owner_hmac(
    service: str,
    account: str,
    value: bytes,
    key: bytes,
) -> str:
    payload = (
        _RECOVERY_JOURNAL_SECRET_LABEL
        + service.encode("utf-8")
        + b"\x00"
        + account.encode("utf-8")
        + b"\x00"
        + hashlib.sha256(value).digest()
    )
    return base64.b64encode(hmac.new(key, payload, hashlib.sha256).digest()).decode("ascii")


def _journal_hmac_b64(payload: Mapping[str, object], key: bytes) -> str:
    unsigned = dict(payload)
    unsigned.pop("journal_hmac_b64", None)
    raw = json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hmac.new(key, _RECOVERY_JOURNAL_HMAC_LABEL + raw, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("ascii")


def _staging_secret_owner_hmac(
    secret: StagedSecret,
    value: bytes,
    key: bytes,
) -> str:
    payload = (
        _RECOVERY_STAGING_SECRET_LABEL
        + secret.staging_service.encode("utf-8")
        + b"\x00"
        + secret.staging_account.encode("utf-8")
        + b"\x00"
        + secret.target_service.encode("utf-8")
        + b"\x00"
        + secret.target_account.encode("utf-8")
        + b"\x00"
        + hashlib.sha256(value).digest()
    )
    return base64.b64encode(hmac.new(key, payload, hashlib.sha256).digest()).decode("ascii")


def _staging_inventory_hmac_b64(payload: Mapping[str, object], key: bytes) -> str:
    unsigned = dict(payload)
    unsigned.pop("inventory_hmac_b64", None)
    raw = json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hmac.new(
        key,
        _RECOVERY_STAGING_INVENTORY_HMAC_LABEL + raw,
        hashlib.sha256,
    ).digest()
    return base64.b64encode(digest).decode("ascii")


def _write_recovery_staging_inventory(path: Path, payload: Mapping[str, object]) -> None:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(raw) > _MAX_RECOVERY_STAGING_INVENTORY_BYTES:
        raise PermissionError("restore_staging_inventory_invalid")
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    descriptor = os.open(
        temporary,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_CLOEXEC", 0),
        0o600,
    )
    try:
        _write_all_descriptor(descriptor, raw)
        os.fchmod(descriptor, 0o600)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.replace(temporary, path)
    os.chmod(path, 0o600)
    _fsync_file_and_parent(path)


def _read_recovery_staging_inventory(path: Path) -> Mapping[str, object] | None:
    raw = _read_owned_regular_file(
        path,
        max_bytes=_MAX_RECOVERY_STAGING_INVENTORY_BYTES,
        invalid_code="restore_staging_inventory_invalid",
        allow_empty=False,
        max_links=1,
    )
    if raw is None:
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as error:
        raise PermissionError("restore_staging_inventory_invalid") from error
    if type(parsed) is not dict:
        raise PermissionError("restore_staging_inventory_invalid")
    _validate_recovery_staging_inventory_schema(parsed)
    return parsed


def _validate_recovery_staging_inventory_schema(inventory: Mapping[str, object]) -> None:
    if set(inventory) != _RECOVERY_STAGING_INVENTORY_FIELDS:
        raise PermissionError("restore_staging_inventory_invalid")
    if inventory["schema_version"] != _RECOVERY_STAGING_INVENTORY_SCHEMA:
        raise PermissionError("restore_staging_inventory_invalid")
    _journal_uuid_text(inventory["restore_id"])
    _journal_hex_text(inventory["archive_id"], _JOURNAL_HEX32)
    _journal_hex_text(inventory["manifest_sha256"], _JOURNAL_HEX64)
    _journal_hmac_text(inventory["inventory_hmac_b64"])
    _staging_inventory_secrets(inventory)


def _verify_recovery_staging_inventory(
    inventory: Mapping[str, object],
    key: bytes,
) -> None:
    expected = _staging_inventory_hmac_b64(inventory, key)
    supplied = inventory.get("inventory_hmac_b64")
    if type(supplied) is not str or not hmac.compare_digest(supplied, expected):
        raise PermissionError("restore_staging_inventory_invalid")


def _staging_inventory_secrets(
    inventory: Mapping[str, object],
) -> tuple[tuple[StagedSecret, str], ...]:
    raw = inventory.get("staged_secrets")
    if type(raw) is not list or not raw or len(raw) > _MAX_RECOVERY_JOURNAL_SECRETS:
        raise PermissionError("restore_staging_inventory_invalid")
    result: list[tuple[StagedSecret, str]] = []
    for item in raw:
        if type(item) is not list or len(item) != 5:
            raise PermissionError("restore_staging_inventory_invalid")
        result.append(
            (
                StagedSecret(
                    _journal_bounded_text(item[0]),
                    _journal_bounded_text(item[1]),
                    _journal_bounded_text(item[2]),
                    _journal_bounded_text(item[3]),
                ),
                _journal_hmac_text(item[4]),
            )
        )
    if len(set((secret.staging_service, secret.staging_account) for secret, _ in result)) != len(
        result
    ):
        raise PermissionError("restore_staging_inventory_invalid")
    if len(set((secret.target_service, secret.target_account) for secret, _ in result)) != len(
        result
    ):
        raise PermissionError("restore_staging_inventory_invalid")
    return tuple(result)


def _delete_recovery_staging_inventory(path: Path) -> None:
    with suppress(FileNotFoundError):
        path.unlink()
    _fsync_parent(path)


def _delete_staging_inventory_for_temp(temp: object) -> None:
    if type(temp) is not KeychainStagedRestore or temp.staging_inventory_path is None:
        return
    _delete_recovery_staging_inventory(temp.staging_inventory_path)


def _validate_recovery_journal_schema(
    journal: Mapping[str, object],
    *,
    expected_database_path: Path,
) -> None:
    if set(journal) != _RECOVERY_JOURNAL_FIELDS:
        raise PermissionError("restore_journal_invalid")
    if journal["schema_version"] != _RECOVERY_JOURNAL_SCHEMA:
        raise PermissionError("restore_journal_invalid")
    phase = _journal_phase(journal)
    _journal_uuid_text(journal["restore_id"])
    _journal_hex_text(journal["archive_id"], _JOURNAL_HEX32)
    _journal_hex_text(journal["manifest_sha256"], _JOURNAL_HEX64)
    _journal_bounded_text(journal["journal_hmac_key_id"])
    _journal_hmac_text(journal["journal_hmac_b64"])
    database_path = _journal_path(journal, "database_path")
    if database_path != expected_database_path:
        raise PermissionError("restore_journal_invalid")
    database_identity = _journal_identity(journal["database_identity"], allow_none=True)
    staging_database = _journal_path(journal, "staging_database")
    staging_identity = _journal_identity(journal["staging_database_identity"], allow_none=True)
    if staging_database is None:
        if phase != "prepared" or staging_identity is not None:
            raise PermissionError("restore_journal_invalid")
    else:
        _require_staging_database_path(staging_database, expected_database_path.parent)
        if staging_identity is None:
            raise PermissionError("restore_journal_invalid")
    if phase in {"prepared", "database_staged", "database_publishing"}:
        if database_identity is not None:
            raise PermissionError("restore_journal_invalid")
    else:
        if database_identity is None:
            raise PermissionError("restore_journal_invalid")
    imported = _journal_imported_secrets(journal)
    staged = _journal_staged_secrets(journal)
    if not staged or len(staged) > _MAX_RECOVERY_JOURNAL_SECRETS:
        raise PermissionError("restore_journal_invalid")
    if len(imported) > len(staged) + 1:
        raise PermissionError("restore_journal_invalid")
    if len(set((secret.staging_service, secret.staging_account) for secret in staged)) != len(
        staged
    ):
        raise PermissionError("restore_journal_invalid")
    if len(set((secret.target_service, secret.target_account) for secret in staged)) != len(staged):
        raise PermissionError("restore_journal_invalid")
    if len(set((service, account) for service, account, _ in imported)) != len(imported):
        raise PermissionError("restore_journal_invalid")


def _journal_uuid_text(value: object) -> str:
    text_value = _journal_bounded_text(value)
    try:
        UUID(text_value)
    except ValueError as error:
        raise PermissionError("restore_journal_invalid") from error
    return text_value


def _journal_hex_text(value: object, pattern: re.Pattern[str]) -> str:
    text_value = _journal_bounded_text(value)
    if pattern.fullmatch(text_value) is None:
        raise PermissionError("restore_journal_invalid")
    return text_value


def _journal_bounded_text(
    value: object,
    *,
    maximum: int = _MAX_RECOVERY_JOURNAL_TEXT_BYTES,
) -> str:
    if type(value) is not str:
        raise PermissionError("restore_journal_invalid")
    try:
        encoded = value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise PermissionError("restore_journal_invalid") from error
    if not 1 <= len(encoded) <= maximum or "\x00" in value:
        raise PermissionError("restore_journal_invalid")
    return value


def _journal_hmac_text(value: object) -> str:
    text_value = _journal_bounded_text(value)
    try:
        decoded = base64.b64decode(text_value, validate=True)
    except (ValueError, binascii.Error) as error:
        raise PermissionError("restore_journal_invalid") from error
    if len(decoded) != 32 or base64.b64encode(decoded).decode("ascii") != text_value:
        raise PermissionError("restore_journal_invalid")
    return text_value


def _journal_identity(value: object, *, allow_none: bool) -> Mapping[str, object] | None:
    if value is None:
        if allow_none:
            return None
        raise PermissionError("restore_journal_invalid")
    if type(value) is not dict or set(value) != _RECOVERY_JOURNAL_IDENTITY_FIELDS:
        raise PermissionError("restore_journal_invalid")
    for key in ("bytes", "device", "inode", "mode", "nlink", "uid"):
        item = value[key]
        if type(item) is not int or item < 0:
            raise PermissionError("restore_journal_invalid")
    if value["bytes"] > _MAX_RECOVERY_FILE_IDENTITY_BYTES:
        raise PermissionError("restore_journal_invalid")
    if value["mode"] & 0o077:
        raise PermissionError("restore_journal_invalid")
    if value["nlink"] < 1 or value["nlink"] > 2:
        raise PermissionError("restore_journal_invalid")
    _journal_hex_text(value["sha256"], _JOURNAL_HEX64)
    return value


def _verify_journal_hmac(journal: Mapping[str, object], provider: SecretProvider) -> None:
    if journal.get("schema_version") != _RECOVERY_JOURNAL_SCHEMA:
        raise PermissionError("restore_journal_invalid")
    _journal_phase(journal)
    supplied_hmac = journal.get("journal_hmac_b64")
    if type(supplied_hmac) is not str or not supplied_hmac:
        raise PermissionError("restore_journal_invalid")
    key_id = journal.get("journal_hmac_key_id")
    if type(key_id) is not str or not key_id:
        raise PermissionError("restore_journal_invalid")
    key = _journal_hmac_key(journal, provider)
    expected = _journal_hmac_b64(journal, key)
    if not hmac.compare_digest(supplied_hmac, expected):
        raise PermissionError("restore_journal_invalid")


def _journal_hmac_key(journal: Mapping[str, object], provider: SecretProvider) -> bytes:
    for secret in _journal_staged_secrets(journal):
        if (secret.target_service, secret.target_account) == SECRET_IDS["audit"]:
            with suppress(BaseException):
                return _require_secret(provider, secret.staging_service, secret.staging_account)
    with suppress(BaseException):
        return _require_secret(provider, *SECRET_IDS["audit"])
    raise PermissionError("restore_journal_invalid")


def _journal_phase(journal: Mapping[str, object]) -> str:
    phase = journal.get("phase")
    if type(phase) is not str or phase not in _RECOVERY_JOURNAL_PHASES:
        raise PermissionError("restore_journal_invalid")
    return phase


def _journal_secret_owned(
    provider: SecretProvider,
    service: str,
    account: str,
    owner_hmac_b64: str,
    key: bytes,
) -> bool:
    if not provider.exists(service, account):
        return False
    value = _require_secret(provider, service, account)
    expected = _journal_secret_owner_hmac(service, account, value, key)
    if not hmac.compare_digest(owner_hmac_b64, expected):
        raise PermissionError("restore_journal_invalid")
    return True


def _journal_database_owned_for_phase(
    *,
    phase: str,
    database_path: Path | None,
    journal: Mapping[str, object],
) -> bool:
    if database_path is None or not database_path.exists():
        return False
    if phase in {
        "database_restored",
        "target_secrets_importing",
        "local_backup_slot_generated",
    }:
        return _journal_identity_matches(database_path, journal.get("database_identity"))
    if phase == "secrets_imported":
        if _journal_identity_matches(database_path, journal.get("database_identity")):
            return True
        return _journal_finalized_database_identity_matches_after_staging_unlink(
            database_path,
            journal,
        )
    if phase == "database_publishing":
        return _journal_database_published_from_staging(database_path, journal)
    return False


def _journal_identity_matches(path: Path, expected: object) -> bool:
    if expected is None:
        return False
    expected_identity = _journal_identity(expected, allow_none=False)
    if expected_identity is None:
        return False
    current = _file_identity(path)
    if current is None:
        return False
    return all(current[key] == expected_identity[key] for key in _RECOVERY_JOURNAL_IDENTITY_FIELDS)


def _journal_finalized_database_identity_matches_after_staging_unlink(
    database_path: Path,
    journal: Mapping[str, object],
) -> bool:
    staging_database = _journal_path(journal, "staging_database")
    if staging_database is None or _path_entry_exists(staging_database):
        return False
    expected_database = _journal_identity(journal.get("database_identity"), allow_none=False)
    expected_staging = _journal_identity(
        journal.get("staging_database_identity"),
        allow_none=False,
    )
    if (
        expected_database is None
        or expected_staging is None
        or expected_database != expected_staging
    ):
        return False
    if expected_database["nlink"] != 2:
        return False
    current = _file_identity(database_path)
    if current is None or current["nlink"] != 1:
        return False
    identity_fields = _RECOVERY_JOURNAL_IDENTITY_FIELDS - {"nlink"}
    return all(current[key] == expected_database[key] for key in identity_fields)


def _path_entry_exists(path: Path) -> bool:
    try:
        os.lstat(path)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return True


def _journal_database_published_from_staging(
    database_path: Path,
    journal: Mapping[str, object],
) -> bool:
    """Recognize the crash window after hardlink publish but before confirmation."""
    staging_database = _journal_path(journal, "staging_database")
    if staging_database is None or not staging_database.exists():
        return False
    expected = _journal_identity(journal.get("staging_database_identity"), allow_none=False)
    if expected is None or expected["nlink"] != 1:
        return False
    current_database = _file_identity(database_path)
    current_staging = _file_identity(staging_database)
    if current_database is None or current_staging is None:
        return False
    if current_database["nlink"] != 2 or current_staging["nlink"] != 2:
        return False
    expected_fields = _RECOVERY_JOURNAL_IDENTITY_FIELDS - {"nlink"}
    return all(
        current_database[key] == expected[key] and current_staging[key] == expected[key]
        for key in expected_fields
    )


def _require_staging_database_path(path: Path, database_parent: Path) -> None:
    if (
        path.parent != database_parent
        or not path.name.startswith(".")
        or not path.name.endswith(".tmp")
    ):
        raise PermissionError("restore_journal_invalid")


def _journal_imported_secrets(
    journal: Mapping[str, object],
) -> tuple[tuple[str, str, str], ...]:
    raw = journal.get("imported_secrets")
    if type(raw) is not list:
        raise PermissionError("restore_journal_invalid")
    result: list[tuple[str, str, str]] = []
    if len(raw) > _MAX_RECOVERY_JOURNAL_SECRETS + 1:
        raise PermissionError("restore_journal_invalid")
    for item in raw:
        if type(item) is not list or len(item) != 3:
            raise PermissionError("restore_journal_invalid")
        service = _journal_bounded_text(item[0])
        account = _journal_bounded_text(item[1])
        owner_hmac = _journal_hmac_text(item[2])
        result.append((service, account, owner_hmac))
    return tuple(result)


def _journal_staged_secrets(journal: Mapping[str, object]) -> tuple[StagedSecret, ...]:
    raw = journal.get("staged_secrets")
    if type(raw) is not list:
        raise PermissionError("restore_journal_invalid")
    if not raw or len(raw) > _MAX_RECOVERY_JOURNAL_SECRETS:
        raise PermissionError("restore_journal_invalid")
    result: list[StagedSecret] = []
    for item in raw:
        if type(item) is not list or len(item) != 4:
            raise PermissionError("restore_journal_invalid")
        result.append(
            StagedSecret(
                _journal_bounded_text(item[0]),
                _journal_bounded_text(item[1]),
                _journal_bounded_text(item[2]),
                _journal_bounded_text(item[3]),
            )
        )
    return tuple(result)


def _journal_path(journal: Mapping[str, object], key: str) -> Path | None:
    value = journal.get(key)
    if value is None:
        return None
    path = Path(_journal_bounded_text(value, maximum=_MAX_RECOVERY_JOURNAL_PATH_BYTES))
    if not path.is_absolute():
        raise PermissionError("restore_journal_invalid")
    return path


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
        import LocalAuthentication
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
    "DataLifecycleStartupReconciler",
    "EmptyInstallPort",
    "FileRecoveryLock",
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
    "StartupReconciliationResult",
]
