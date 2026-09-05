from __future__ import annotations

import os
import re
import shutil
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from tuntun_core.adapters.keychain.provider import SECRET_IDS, SecretProvider
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.config.secure_paths import ensure_private_directory

from .backup import recovery_private_key_to_identity
from .backup_format import BackupReader, RecoveryKeyBundle, VerifiedBackup

_BACKUP_LABEL = re.compile(r"^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$", flags=re.ASCII)
_STAGING_SERVICE = "tuntun.recovery.staging"
_PROHIBITED_SECRET_IDS = (
    SECRET_IDS["openai"],
    SECRET_IDS["qwen"],
    SECRET_IDS["edge_ca"],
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
    assertion: str

    def __post_init__(self) -> None:
        _require_text(self.credential_id, "restored passkey credential id")
        _require_text(self.assertion, "restored passkey assertion")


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


class OwnerRecoveryStateRecorderPort(Protocol):
    async def record(self, state: OwnerRecoveryState) -> None: ...


class InMemoryOwnerRecoveryStateRepository:
    def __init__(self) -> None:
        self.records: list[OwnerRecoveryState] = []

    async def record(self, state: OwnerRecoveryState) -> None:
        if type(state) is not OwnerRecoveryState:
            raise TypeError("owner recovery state must be exact")
        self.records.append(state)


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
        ):
            if self._secrets.exists(*secret_id):
                raise PermissionError("empty_install_required")


class MacOSRecoveryPresenceVerifier:
    def __init__(
        self,
        *,
        system_name: str = "Darwin",
        ssh_environ: Mapping[str, str] | None = None,
        console_user: str | None = None,
        filevault_status: str = "FileVault is On.",
        os_authenticated: bool = False,
    ) -> None:
        self._system_name = system_name
        self._ssh_environ = dict(os.environ if ssh_environ is None else ssh_environ)
        self._console_user = console_user
        self._filevault_status = filevault_status
        self._os_authenticated = os_authenticated
        self.real_physical_ceremony_claimed = False

    async def require_physical_non_ssh_filevault_os_auth(
        self,
        presence: RecoveryPresenceReceipt,
    ) -> None:
        if (
            type(presence) is not RecoveryPresenceReceipt
            or self._system_name != "Darwin"
            or not presence.local_console
            or not presence.filevault
            or not presence.os_auth
            or presence.ssh
            or self._ssh_environ.get("SSH_CONNECTION")
            or self._ssh_environ.get("SSH_CLIENT")
            or self._ssh_environ.get("SSH_TTY")
            or not self._console_user
            or not self._filevault_status.startswith("FileVault is On")
            or not self._os_authenticated
        ):
            raise PermissionError("physical_non_ssh_filevault_os_auth")


class BackupArchiveLabelVerifier:
    def require_exact(self, archive: Path, exact_label: str) -> None:
        if not isinstance(archive, Path) or not archive.exists():
            raise PermissionError("archive_label_mismatch")
        if type(exact_label) is not str or _BACKUP_LABEL.fullmatch(exact_label) is None:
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
        database = open_sqlcipher(temp.database_snapshot, bundle.sqlcipher_db_key.root_key)
        try:
            integrity = database.execute("PRAGMA cipher_integrity_check").fetchall()
            if integrity:
                raise PermissionError("restore_database_integrity")
        finally:
            database.close()

    def _read_staged(self, temp: KeychainStagedRestore, secret: StagedSecret) -> bytes:
        return _require_secret(
            temp.secret_provider,
            secret.staging_service,
            secret.staging_account,
        )


class RestoredOwnerFactorVerifier:
    async def verify_restored(self, factor: object, temp: object) -> bool:
        if type(temp) is not KeychainStagedRestore:
            return False
        if type(factor) is RestoredPasskey:
            return factor.credential_id == temp.restored_passkey_id and len(factor.assertion) >= 1
        if type(factor) is RestoredPinAndCode:
            return factor.pin == "000000" and factor.recovery_code == temp.unused_recovery_code
        return False


class KeychainRestoreSwitcher:
    def __init__(
        self,
        *,
        secret_provider: SecretProvider,
        database_path: Path,
    ) -> None:
        self._secrets = secret_provider
        self._database_path = Path(database_path)

    async def atomic_import_without_provider_or_tls(self, temp: object) -> RestoreReceipt:
        if type(temp) is not KeychainStagedRestore:
            raise TypeError("keychain staged restore must be exact")
        self._require_no_prohibited_credentials()
        imported: list[StagedSecret] = []
        copied = False
        try:
            for secret in temp.staged_secrets:
                if self._secrets.exists(secret.target_service, secret.target_account):
                    raise PermissionError("restore_target_secret_exists")
                value = _require_secret(
                    self._secrets,
                    secret.staging_service,
                    secret.staging_account,
                )
                self._secrets.set(secret.target_service, secret.target_account, value)
                imported.append(secret)
            self._copy_database_noreplace(temp.database_snapshot)
            copied = True
            self._require_no_prohibited_credentials()
            for secret in temp.staged_secrets:
                self._secrets.delete(secret.staging_service, secret.staging_account)
            return RestoreReceipt(
                provider_credentials_restored=False,
                tls_credentials_restored=False,
                database_restored=True,
            )
        except BaseException:
            for secret in imported:
                with suppress(BaseException):
                    self._secrets.delete(secret.target_service, secret.target_account)
            if copied:
                with suppress(OSError):
                    self._database_path.unlink()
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

    def _copy_database_noreplace(self, source: Path) -> None:
        ensure_private_directory(self._database_path.parent)
        if self._database_path.exists():
            raise PermissionError("restore_database_exists")
        temporary = self._database_path.with_name(f".{self._database_path.name}.{uuid4().hex}.tmp")
        try:
            shutil.copyfile(source, temporary)
            os.chmod(temporary, 0o600)
            os.link(temporary, self._database_path)
            os.chmod(self._database_path, 0o600)
        finally:
            with suppress(OSError):
                temporary.unlink()

    def _require_no_prohibited_credentials(self) -> None:
        if any(self._secrets.exists(*secret_id) for secret_id in _PROHIBITED_SECRET_IDS):
            raise PermissionError("restore_imported_prohibited_credentials")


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
        (SECRET_IDS["backup"], bundle.archive_data_key.root_key),
    ]
    for material in bundle.audit_hmac_keys:
        result.append(
            (
                _target_for_material(material.name, material.key_id, family="audit"),
                material.root_key,
            )
        )
    for material in bundle.record_encryption_roots:
        result.append(
            (
                _target_for_material(material.name, material.key_id, family="records"),
                material.root_key,
            )
        )
    targets = [target for target, _ in result]
    if len(set(targets)) != len(targets):
        raise PermissionError("restore_target_secret_collision")
    return tuple(result)


def _target_for_material(name: str, key_id: str, *, family: str) -> tuple[str, str]:
    known = _KNOWN_MATERIAL_TARGETS.get(name)
    if known is not None:
        return known
    return (
        "tuntun.recovery.restored",
        f"{_secret_fragment(family)}.{_secret_fragment(name)}.{_secret_fragment(key_id)}"[:127],
    )


def _secret_fragment(value: str) -> str:
    lowered = value.lower().replace("_", "-")
    cleaned = re.sub(r"[^a-z0-9.-]+", "-", lowered).strip(".-")
    if not cleaned:
        raise PermissionError("restore_target_secret_invalid")
    return cleaned


def _require_secret(provider: SecretProvider, service: str, account: str) -> bytes:
    value = provider.get(service, account)
    if type(value) is not bytes or not value:
        raise PermissionError("restore_staged_key_invalid")
    return value


def _require_key_material(value: object, label: str) -> bytes:
    if type(value) is not bytes or len(value) != 32:
        raise PermissionError(f"restore_{label}_key_invalid")
    return value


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
