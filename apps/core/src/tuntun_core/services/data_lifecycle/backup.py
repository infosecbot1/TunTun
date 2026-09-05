from __future__ import annotations

import base64
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Protocol
from uuid import UUID

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.config.secure_paths import ensure_private_directory
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)

from .backup_format import (
    BackupIdentity,
    BackupKeyBundle,
    BackupManifest,
    BackupReader,
    BackupRecipient,
    BackupWriter,
    VerifiedBackup,
)

BackupLifecycleState = Literal[
    "creating",
    "available",
    "verified",
    "restore_running",
    "restored",
    "failed",
]
BackupIntegrityState = Literal["not_verified", "verified", "failed", "unavailable"]

_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$", flags=re.ASCII)
_LOCAL_SLOT_RECIPIENT_ID = "local-slot"
_LOCAL_SLOT_KEY_ID = "local-slot-v1"


@dataclass(frozen=True, slots=True)
class OneTimePrivateRecoveryKeyView:
    recipient_id: str
    public_key: bytes
    private_key: str


@dataclass(frozen=True, slots=True)
class BackupRecoveryRecipientCommand:
    household_id: UUID
    proposal_id: UUID
    idempotency_key: UUID
    recipient_key_id: str
    binding: ActionBinding

    def __post_init__(self) -> None:
        _require_uuid(self.household_id, "recovery recipient household id")
        _require_uuid(self.proposal_id, "recovery recipient proposal id")
        _require_uuid(self.idempotency_key, "recovery recipient idempotency key")
        _require_token(self.recipient_key_id, "recovery recipient key id")


@dataclass(frozen=True, slots=True)
class BackupCreateCommand:
    household_id: UUID
    proposal_id: UUID
    idempotency_key: UUID
    backup_id: UUID
    recipient_key_id: str
    destination: Path
    binding: ActionBinding

    def __post_init__(self) -> None:
        _require_uuid(self.household_id, "backup household id")
        _require_uuid(self.proposal_id, "backup proposal id")
        _require_uuid(self.idempotency_key, "backup idempotency key")
        _require_uuid(self.backup_id, "backup id")
        _require_token(self.recipient_key_id, "backup recipient key id")
        if not isinstance(self.destination, Path):
            raise TypeError("backup destination must be an exact Path")


@dataclass(frozen=True, slots=True)
class BackupVerifyCommand:
    household_id: UUID
    proposal_id: UUID
    idempotency_key: UUID
    backup_id: UUID
    manifest_sha256: str
    binding: ActionBinding

    def __post_init__(self) -> None:
        _require_uuid(self.household_id, "backup household id")
        _require_uuid(self.proposal_id, "backup proposal id")
        _require_uuid(self.idempotency_key, "backup idempotency key")
        _require_uuid(self.backup_id, "backup id")
        _require_sha256(self.manifest_sha256, "backup manifest sha256")


@dataclass(frozen=True, slots=True)
class BackupRestoreCommand:
    household_id: UUID
    proposal_id: UUID
    idempotency_key: UUID
    backup_id: UUID
    manifest_sha256: str
    binding: ActionBinding

    def __post_init__(self) -> None:
        _require_uuid(self.household_id, "backup household id")
        _require_uuid(self.proposal_id, "backup proposal id")
        _require_uuid(self.idempotency_key, "backup idempotency key")
        _require_uuid(self.backup_id, "backup id")
        _require_sha256(self.manifest_sha256, "backup manifest sha256")


@dataclass(frozen=True, slots=True)
class ManagedBackup:
    backup_id: UUID
    path: Path
    confirmation_label: str
    manifest: BackupManifest
    manifest_sha256: str
    state: BackupLifecycleState
    integrity_state: BackupIntegrityState
    created_at: datetime
    completed_at: datetime | None = None
    verified_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class BackupVerificationResult:
    backup_id: UUID
    manifest_sha256: str
    integrity_state: BackupIntegrityState
    verified: VerifiedBackup


@dataclass(frozen=True, slots=True)
class BackupRestoreReceipt:
    backup_id: UUID
    manifest_sha256: str
    verified: VerifiedBackup
    provider_credentials_restored: bool = False
    tls_credentials_restored: bool = False


class BackupDatabasePort(Protocol):
    async def verified_online_backup_after_checkpoint(self) -> Path: ...


class BackupKeyProviderPort(Protocol):
    async def required_recovery_bundle_without_provider_tls_passkey_private(
        self,
    ) -> BackupKeyBundle: ...

    async def local_identity(self) -> BackupIdentity: ...


class BackupRecipientRepositoryPort(Protocol):
    async def store_public_recovery_recipient(
        self,
        *,
        recipient_key_id: str,
        public_key: bytes,
    ) -> str: ...

    async def active_recipients(self) -> Sequence[BackupRecipient]: ...


class LocalPresenceVerifierPort(Protocol):
    async def verify_and_consume(
        self,
        presence_receipt: object,
        *,
        binding: ActionBinding,
        purpose: str,
        physical_non_ssh: bool,
        max_age_seconds: int,
    ) -> None: ...


class BackupCatalogPort(Protocol):
    async def begin_create(self, command: BackupCreateCommand) -> None: ...

    async def complete_create(
        self,
        command: BackupCreateCommand,
        *,
        manifest: BackupManifest,
        path: Path,
        confirmation_label: str,
    ) -> ManagedBackup: ...

    async def mark_failed(self, backup_id: UUID, reason: str) -> None: ...

    async def list_backups(self) -> tuple[ManagedBackup, ...]: ...

    async def require_backup(self, backup_id: UUID) -> ManagedBackup: ...

    async def mark_verified(
        self,
        backup_id: UUID,
        *,
        manifest_sha256: str,
    ) -> ManagedBackup: ...

    async def mark_restore_running(self, backup_id: UUID) -> ManagedBackup: ...

    async def mark_restored(self, backup_id: UUID) -> ManagedBackup: ...


class BackupSwitcherPort(Protocol):
    async def atomic_restore(self, verified: VerifiedBackup) -> object: ...


class InMemoryBackupRecipientRepository:
    def __init__(self) -> None:
        self._public_by_key_id: dict[str, bytes] = {}

    async def store_public_recovery_recipient(
        self,
        *,
        recipient_key_id: str,
        public_key: bytes,
    ) -> str:
        _require_token(recipient_key_id, "recovery recipient key id")
        if type(public_key) is not bytes or len(public_key) != 32:
            raise ValueError("recovery recipient public key must be raw X25519 bytes")
        self._public_by_key_id[recipient_key_id] = public_key
        return recipient_key_id

    async def active_recipients(self) -> tuple[BackupRecipient, ...]:
        return tuple(
            BackupRecipient.x25519(key_id, key_id, public_key)
            for key_id, public_key in sorted(self._public_by_key_id.items())
        )


class InMemoryManagedBackupCatalog:
    def __init__(self, *, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or _utc_now
        self._backups: dict[UUID, ManagedBackup] = {}

    async def begin_create(self, command: BackupCreateCommand) -> None:
        if type(command) is not BackupCreateCommand:
            raise TypeError("managed backup create command must be exact")
        if command.backup_id in self._backups:
            existing = self._backups[command.backup_id]
            if existing.state != "failed":
                raise PermissionError("managed_backup_idempotency_conflict")

    async def complete_create(
        self,
        command: BackupCreateCommand,
        *,
        manifest: BackupManifest,
        path: Path,
        confirmation_label: str,
    ) -> ManagedBackup:
        now = self._clock()
        record = ManagedBackup(
            backup_id=command.backup_id,
            path=path,
            confirmation_label=confirmation_label,
            manifest=manifest,
            manifest_sha256=manifest.manifest_sha256,
            state="available",
            integrity_state="not_verified",
            created_at=now,
            completed_at=now,
        )
        self._backups[record.backup_id] = record
        return record

    async def mark_failed(self, backup_id: UUID, reason: str) -> None:
        del reason
        if type(backup_id) is not UUID:
            raise TypeError("managed backup id must be exact")
        existing = self._backups.get(backup_id)
        if existing is not None:
            self._backups[backup_id] = replace(
                existing,
                state="failed",
                integrity_state="failed",
            )

    async def list_backups(self) -> tuple[ManagedBackup, ...]:
        return tuple(
            sorted(
                self._backups.values(),
                key=lambda backup: (backup.created_at, backup.backup_id.int),
                reverse=True,
            )
        )

    async def require_backup(self, backup_id: UUID) -> ManagedBackup:
        if type(backup_id) is not UUID:
            raise TypeError("managed backup id must be exact")
        backup = self._backups.get(backup_id)
        if backup is None:
            raise PermissionError("managed_backup_not_found")
        return backup

    async def mark_verified(
        self,
        backup_id: UUID,
        *,
        manifest_sha256: str,
    ) -> ManagedBackup:
        backup = await self.require_backup(backup_id)
        _require_sha256(manifest_sha256, "backup manifest sha256")
        verified = replace(
            backup,
            state="verified",
            integrity_state="verified",
            manifest_sha256=manifest_sha256,
            verified_at=self._clock(),
        )
        self._backups[backup_id] = verified
        return verified

    async def mark_restore_running(self, backup_id: UUID) -> ManagedBackup:
        backup = await self.require_backup(backup_id)
        running = replace(backup, state="restore_running")
        self._backups[backup_id] = running
        return running

    async def mark_restored(self, backup_id: UUID) -> ManagedBackup:
        backup = await self.require_backup(backup_id)
        restored = replace(backup, state="restored", integrity_state="verified")
        self._backups[backup_id] = restored
        return restored


class BackupService:
    def __init__(
        self,
        *,
        database: BackupDatabasePort,
        keys: BackupKeyProviderPort,
        recipients: BackupRecipientRepositoryPort,
        catalog: BackupCatalogPort | None = None,
        presence: LocalPresenceVerifierPort,
        binding_verifier: ActionBindingVerifier,
        parameter_verifier: ActionParameterBindingVerifier | None = None,
        switcher: BackupSwitcherPort | None = None,
        quarantine_dir: Path | None = None,
        recovery_private_key_source: Callable[[], x25519.X25519PrivateKey] | None = None,
        writer_factory: Callable[[Path], BackupWriter] | None = None,
        reader_factory: Callable[[Path], BackupReader] | None = None,
    ) -> None:
        if type(binding_verifier) is not ActionBindingVerifier:
            raise TypeError("backup service requires an exact binding verifier")
        if recovery_private_key_source is not None and not callable(recovery_private_key_source):
            raise TypeError("recovery private key source must be callable")
        self._database = database
        self._keys = keys
        self._recipients = recipients
        self._catalog = catalog or InMemoryManagedBackupCatalog()
        self._presence = presence
        self._binding_verifier = binding_verifier
        self._parameter_verifier = parameter_verifier
        self._switcher = switcher
        self._quarantine_dir = (
            Path(".tuntun-restore-quarantine") if quarantine_dir is None else quarantine_dir
        )
        self._recovery_private_key_source = (
            x25519.X25519PrivateKey.generate
            if recovery_private_key_source is None
            else recovery_private_key_source
        )
        self._writer_factory = BackupWriter if writer_factory is None else writer_factory
        self._reader_factory = BackupReader if reader_factory is None else reader_factory

    async def create_recovery_recipient(
        self,
        command: BackupRecoveryRecipientCommand,
        auth: AuthContext,
        presence_receipt: object,
    ) -> OneTimePrivateRecoveryKeyView:
        self._require_passkey_bound(
            command,
            auth,
            action_name="backup.recovery_key.create",
            resource_id=None,
            parameters=backup_recovery_key_create_parameters(
                recipient_key_id=command.recipient_key_id,
            ),
        )
        await self._presence.verify_and_consume(
            presence_receipt,
            binding=command.binding,
            purpose="backup_recovery_key_create",
            physical_non_ssh=True,
            max_age_seconds=60,
        )
        private_key = self._recovery_private_key_source()
        if not isinstance(private_key, x25519.X25519PrivateKey):
            raise TypeError("recovery private key source must return X25519 private keys")
        private_bytes = private_key.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption(),
        )
        public_bytes = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        recipient_id = await self._recipients.store_public_recovery_recipient(
            recipient_key_id=command.recipient_key_id,
            public_key=public_bytes,
        )
        return OneTimePrivateRecoveryKeyView(
            recipient_id=recipient_id,
            public_key=public_bytes,
            private_key=_age_secret(private_bytes),
        )

    async def create(
        self,
        command: BackupCreateCommand,
        auth: AuthContext,
    ) -> ManagedBackup:
        self._require_passkey_bound(
            command,
            auth,
            action_name="backup.create",
            resource_id=command.backup_id,
            parameters=backup_create_parameters(
                backup_id=command.backup_id,
                recipient_key_id=command.recipient_key_id,
            ),
        )
        ensure_private_directory(command.destination.parent)
        await self._catalog.begin_create(command)
        try:
            snapshot = await self._database.verified_online_backup_after_checkpoint()
            key_bundle = (
                await self._keys.required_recovery_bundle_without_provider_tls_passkey_private()
            )
            recipients = await self._active_recipients(command.recipient_key_id)
            manifest = self._writer_factory(command.destination).write(
                snapshot,
                recipients,
                key_bundle,
            )
            return await self._catalog.complete_create(
                command,
                manifest=manifest,
                path=command.destination,
                confirmation_label=_confirmation_label(command.backup_id, manifest),
            )
        except BaseException as error:
            await self._catalog.mark_failed(command.backup_id, type(error).__name__)
            raise

    async def list(self) -> tuple[ManagedBackup, ...]:
        return await self._catalog.list_backups()

    async def verify(
        self,
        command: BackupVerifyCommand,
        auth: AuthContext,
    ) -> BackupVerificationResult:
        self._require_passkey_bound(
            command,
            auth,
            action_name="backup.verify",
            resource_id=command.backup_id,
            parameters=backup_verify_parameters(
                backup_id=command.backup_id,
                manifest_sha256=command.manifest_sha256,
            ),
        )
        backup = await self._catalog.require_backup(command.backup_id)
        if backup.manifest_sha256 != command.manifest_sha256:
            raise PermissionError("backup_manifest_mismatch")
        verified = await self._verify_archive(
            backup,
            command.idempotency_key,
        )
        if verified.manifest.manifest_sha256 != command.manifest_sha256:
            raise PermissionError("backup_manifest_mismatch")
        await self._catalog.mark_verified(
            command.backup_id,
            manifest_sha256=verified.manifest.manifest_sha256,
        )
        return BackupVerificationResult(
            backup_id=command.backup_id,
            manifest_sha256=verified.manifest.manifest_sha256,
            integrity_state="verified",
            verified=verified,
        )

    async def restore(
        self,
        command: BackupRestoreCommand,
        auth: AuthContext,
    ) -> BackupRestoreReceipt:
        self._require_passkey_bound(
            command,
            auth,
            action_name="backup.restore",
            resource_id=command.backup_id,
            parameters=backup_restore_parameters(
                backup_id=command.backup_id,
                manifest_sha256=command.manifest_sha256,
            ),
        )
        backup = await self._catalog.require_backup(command.backup_id)
        if backup.manifest_sha256 != command.manifest_sha256:
            raise PermissionError("backup_manifest_mismatch")
        await self._catalog.mark_restore_running(command.backup_id)
        verified = await self._verify_archive(
            backup,
            command.idempotency_key,
        )
        if verified.manifest.manifest_sha256 != command.manifest_sha256:
            raise PermissionError("backup_manifest_mismatch")
        if self._switcher is not None:
            await self._switcher.atomic_restore(verified)
        await self._catalog.mark_restored(command.backup_id)
        return BackupRestoreReceipt(
            backup_id=command.backup_id,
            manifest_sha256=verified.manifest.manifest_sha256,
            verified=verified,
        )

    async def read_private_key_again(self, recipient_id: str) -> None:
        _require_token(recipient_id, "recovery recipient id")
        return None

    def keychain_dump(self) -> bytes:
        debug = getattr(self._keys, "debug_secret_storage", None)
        if not callable(debug):
            return b""
        value = debug()
        if type(value) is not bytes:
            raise TypeError("backup debug secret storage must be bytes")
        return value

    async def _active_recipients(
        self, required_recipient_key_id: str
    ) -> tuple[BackupRecipient, ...]:
        external = tuple(await self._recipients.active_recipients())
        if any(type(item) is not BackupRecipient for item in external):
            raise TypeError("backup recipients must be exact")
        if required_recipient_key_id not in {recipient.key_id for recipient in external}:
            raise PermissionError("backup_recipient_required")
        return (
            BackupRecipient.local_slot(_LOCAL_SLOT_RECIPIENT_ID, _LOCAL_SLOT_KEY_ID),
            *external,
        )

    async def _verify_archive(
        self,
        backup: ManagedBackup,
        idempotency_key: UUID,
    ) -> VerifiedBackup:
        if type(backup) is not ManagedBackup:
            raise TypeError("managed backup must be exact")
        identity = await self._keys.local_identity()
        quarantine = self._quarantine_dir / idempotency_key.hex
        ensure_private_directory(quarantine)
        return self._reader_factory(quarantine).verify(backup.path, identity)

    def _require_passkey_bound(
        self,
        command: object,
        auth: AuthContext,
        *,
        action_name: str,
        resource_id: UUID | None,
        parameters: Mapping[str, object],
    ) -> None:
        if type(auth) is not AuthContext:
            raise TypeError("backup operation requires exact auth context")
        if (
            auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
            or auth.assurance_source != "passkey"
            or auth.subject_id is None
            or auth.grant_id is None
        ):
            raise PermissionError("passkey_verified_assurance_required")
        binding = _command_binding(command)
        household_id = _command_uuid(command, "household_id")
        proposal_id = _command_uuid(command, "proposal_id")
        idempotency_key = _command_uuid(command, "idempotency_key")
        self._binding_verifier.require_exact(binding, auth.binding)
        self._binding_verifier.require_parts(
            binding,
            household_id=household_id,
            proposal_id=proposal_id,
            turn_id=binding.turn_id,
            idempotency_key=idempotency_key,
            action_name=action_name,
            resource_type="backup",
            resource_id=resource_id,
            parameter_commitment=binding.parameter_commitment,
            policy_version=binding.policy_version,
            session_id=binding.session_id,
            subject_id=auth.subject_id,
        )
        if self._parameter_verifier is not None:
            self._parameter_verifier.require(
                binding,
                action_name=action_name,
                resource_type="backup",
                resource_id=resource_id,
                actor_id=auth.subject_id,
                parameters=parameters,
            )


def backup_recovery_key_create_parameters(*, recipient_key_id: str) -> dict[str, object]:
    _require_token(recipient_key_id, "recovery recipient key id")
    return {"recipient_key_id": recipient_key_id}


def backup_create_parameters(*, backup_id: UUID, recipient_key_id: str) -> dict[str, object]:
    _require_uuid(backup_id, "backup id")
    _require_token(recipient_key_id, "backup recipient key id")
    return {
        "backup_id": str(backup_id),
        "recipient_key_id": recipient_key_id,
    }


def backup_verify_parameters(*, backup_id: UUID, manifest_sha256: str) -> dict[str, object]:
    _require_uuid(backup_id, "backup id")
    _require_sha256(manifest_sha256, "backup manifest sha256")
    return {
        "backup_id": str(backup_id),
        "manifest_sha256": manifest_sha256,
    }


def backup_restore_parameters(*, backup_id: UUID, manifest_sha256: str) -> dict[str, object]:
    return backup_verify_parameters(backup_id=backup_id, manifest_sha256=manifest_sha256)


def recovery_private_key_to_identity(
    *,
    recipient_id: str,
    key_id: str,
    private_key: str,
) -> BackupIdentity:
    return BackupIdentity.x25519(
        recipient_id,
        key_id,
        _private_key_from_age_secret(private_key),
    )


def _private_key_from_age_secret(value: str) -> x25519.X25519PrivateKey:
    prefix = "AGE-SECRET-KEY-"
    if type(value) is not str or not value.startswith(prefix):
        raise PermissionError("recovery_private_key_invalid")
    encoded = value.removeprefix(prefix)
    padding = "=" * (-len(encoded) % 4)
    try:
        raw = base64.urlsafe_b64decode((encoded + padding).encode("ascii"))
    except (ValueError, UnicodeEncodeError) as error:
        raise PermissionError("recovery_private_key_invalid") from error
    if len(raw) != 32:
        raise PermissionError("recovery_private_key_invalid")
    try:
        return x25519.X25519PrivateKey.from_private_bytes(raw)
    except ValueError as error:
        raise PermissionError("recovery_private_key_invalid") from error


def _age_secret(raw_private_key: bytes) -> str:
    if type(raw_private_key) is not bytes or len(raw_private_key) != 32:
        raise ValueError("recovery private key must be raw X25519 bytes")
    encoded = base64.urlsafe_b64encode(raw_private_key).decode("ascii").rstrip("=")
    return f"AGE-SECRET-KEY-{encoded}"


def _confirmation_label(backup_id: UUID, manifest: BackupManifest) -> str:
    return f"backup-{backup_id.hex[:12]}-{manifest.archive_id[:12]}"


def _command_binding(command: object) -> ActionBinding:
    binding = getattr(command, "binding", None)
    if type(binding) is not ActionBinding:
        raise TypeError("backup command requires exact binding")
    return binding


def _command_uuid(command: object, field_name: str) -> UUID:
    value = getattr(command, field_name, None)
    return _require_uuid(value, f"backup command {field_name}")


def _require_uuid(value: object, label: str) -> UUID:
    if type(value) is not UUID:
        raise TypeError(f"{label} must be an exact UUID")
    return value


def _require_token(value: object, label: str) -> str:
    if type(value) is not str or _TOKEN.fullmatch(value) is None:
        raise ValueError(f"{label} must be bounded canonical ASCII")
    return value


def _require_sha256(value: object, label: str) -> str:
    if type(value) is not str or re.fullmatch(r"^[0-9a-f]{64}$", value, flags=re.ASCII) is None:
        raise ValueError(f"{label} must be a lowercase SHA-256 hex digest")
    return value


def _utc_now() -> datetime:
    return datetime.now(UTC)


__all__ = [
    "BackupCatalogPort",
    "BackupCreateCommand",
    "BackupDatabasePort",
    "BackupIntegrityState",
    "BackupKeyProviderPort",
    "BackupLifecycleState",
    "BackupRecipientRepositoryPort",
    "BackupRecoveryRecipientCommand",
    "BackupRestoreCommand",
    "BackupRestoreReceipt",
    "BackupService",
    "BackupSwitcherPort",
    "BackupVerificationResult",
    "BackupVerifyCommand",
    "InMemoryBackupRecipientRepository",
    "InMemoryManagedBackupCatalog",
    "LocalPresenceVerifierPort",
    "ManagedBackup",
    "OneTimePrivateRecoveryKeyView",
    "backup_create_parameters",
    "backup_recovery_key_create_parameters",
    "backup_restore_parameters",
    "backup_verify_parameters",
    "recovery_private_key_to_identity",
]
