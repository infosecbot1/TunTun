from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from inspect import isawaitable
from pathlib import Path
from typing import Literal, Protocol, cast
from uuid import UUID

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from pydantic import ValidationError
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    BackupActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.config.secure_paths import ensure_private_directory
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort
from tuntun_core.services.auth.local_presence import (
    LOCAL_PRESENCE_PURPOSE_ID,
    LocalPresenceReceipt,
    LocalPresenceService,
)
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.secrets import SECRET_IDS, SecretProvider

from .backup_format import (
    BackupIdentity,
    BackupKeyBundle,
    BackupKeyMaterial,
    BackupManifest,
    BackupReader,
    BackupRecipient,
    BackupWriter,
    RecoveryKeyBundle,
    VerifiedBackup,
)
from .deletion import (
    ManagedBackupReconciliationPending,
    PostDeletionBackup,
    post_deletion_backup_id,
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
_AGE_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_AGE_SECRET_HRP = "age-secret-key-"
_AGE_RECIPIENT_HRP = "age"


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
    restore_run_id: UUID | None = None
    restored_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class FailedBackupCreation:
    backup_id: UUID
    path: Path
    created_at: datetime
    completed_at: datetime
    state: Literal["failed"] = "failed"
    integrity_state: Literal["failed"] = "failed"
    confirmation_label: None = None
    manifest: None = None
    manifest_sha256: None = None
    verified_at: None = None
    restore_run_id: None = None
    restored_at: None = None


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


class BackupLocalPresenceVerifier:
    def __init__(
        self,
        *,
        local_presence: LocalPresenceService | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if local_presence is not None and type(local_presence) is not LocalPresenceService:
            raise TypeError("backup local presence service must be exact")
        if clock is not None and not callable(clock):
            raise TypeError("backup local presence clock must be callable")
        self._local_presence = local_presence

    async def verify_and_consume(
        self,
        presence_receipt: object,
        *,
        binding: ActionBinding,
        purpose: str,
        physical_non_ssh: bool,
        max_age_seconds: int,
    ) -> None:
        if type(binding) is not ActionBinding:
            raise TypeError("backup presence binding must be exact")
        if (
            purpose != "backup_recovery_key_create"
            or physical_non_ssh is not True
            or type(max_age_seconds) is not int
            or not 1 <= max_age_seconds <= 60
        ):
            raise PermissionError("backup_owner_presence_receipt_mismatch")
        if self._local_presence is None:
            raise PermissionError("backup_owner_presence_receipt_unavailable")
        if (
            type(presence_receipt) is not LocalPresenceReceipt
            or presence_receipt.purpose_id != LOCAL_PRESENCE_PURPOSE_ID
        ):
            raise PermissionError("backup_owner_presence_receipt_required")
        verified = await self._local_presence.verify(presence_receipt, binding)
        async with self._local_presence.uow_factory() as uow:
            await self._local_presence.consume_verified_in_uow(uow, verified)
            await uow.commit()


class BackupCatalogPort(Protocol):
    async def begin_create(self, command: BackupCreateCommand) -> ManagedBackup | None: ...

    async def complete_create(
        self,
        command: BackupCreateCommand,
        *,
        manifest: BackupManifest,
        path: Path,
        confirmation_label: str,
        content_profile_ids: Sequence[UUID] | None = None,
    ) -> ManagedBackup: ...

    async def mark_failed(
        self,
        backup_id: UUID,
        reason: str,
        *,
        restore_id: UUID | None = None,
    ) -> None: ...

    async def list_backups(self) -> tuple[ManagedBackup | FailedBackupCreation, ...]: ...

    async def require_backup(self, backup_id: UUID) -> ManagedBackup: ...

    async def mark_verified(
        self,
        backup_id: UUID,
        *,
        manifest_sha256: str,
    ) -> ManagedBackup: ...

    async def mark_restore_running(self, backup_id: UUID, *, restore_id: UUID) -> ManagedBackup: ...

    async def mark_restored(self, backup_id: UUID, *, restore_id: UUID) -> ManagedBackup: ...


class BackupSwitcherPort(Protocol):
    async def atomic_restore(
        self, backup_id: UUID, verified: VerifiedBackup
    ) -> BackupRestoreReceipt: ...


class BackupContentIndexerPort(Protocol):
    async def active_profile_ids(
        self, snapshot: Path, sqlcipher_key: bytes
    ) -> tuple[UUID, ...]: ...


class BackupOperationsPort(Protocol):
    async def create_recovery_recipient(
        self,
        command: BackupRecoveryRecipientCommand,
        auth: AuthContext,
        presence_receipt: object,
    ) -> OneTimePrivateRecoveryKeyView: ...

    async def create(self, command: BackupCreateCommand, auth: AuthContext) -> object: ...

    async def verify(self, command: BackupVerifyCommand, auth: AuthContext) -> object: ...

    async def restore(self, command: BackupRestoreCommand, auth: AuthContext) -> object: ...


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
        self._pending_creates: dict[UUID, tuple[BackupCreateCommand, datetime]] = {}
        self._failed_creates: dict[UUID, FailedBackupCreation] = {}
        self._create_idempotency: dict[UUID, UUID] = {}

    async def begin_create(self, command: BackupCreateCommand) -> ManagedBackup | None:
        if type(command) is not BackupCreateCommand:
            raise TypeError("managed backup create command must be exact")
        if command.backup_id in self._backups:
            existing = self._backups[command.backup_id]
            if self._create_idempotency.get(command.backup_id) != command.idempotency_key:
                raise PermissionError("managed_backup_idempotency_conflict")
            if existing.state == "failed":
                raise PermissionError("managed_backup_create_failed")
            return existing
        if command.backup_id in self._failed_creates:
            if self._create_idempotency.get(command.backup_id) != command.idempotency_key:
                raise PermissionError("managed_backup_idempotency_conflict")
            raise PermissionError("managed_backup_create_failed")
        if command.backup_id in self._pending_creates:
            if self._create_idempotency.get(command.backup_id) != command.idempotency_key:
                raise PermissionError("managed_backup_idempotency_conflict")
            return None
        self._create_idempotency[command.backup_id] = command.idempotency_key
        self._pending_creates[command.backup_id] = (command, self._clock())
        return None

    async def complete_create(
        self,
        command: BackupCreateCommand,
        *,
        manifest: BackupManifest,
        path: Path,
        confirmation_label: str,
        content_profile_ids: Sequence[UUID] | None = None,
    ) -> ManagedBackup:
        del content_profile_ids
        if command.backup_id in self._failed_creates:
            raise PermissionError("managed_backup_create_failed")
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
        self._pending_creates.pop(record.backup_id, None)
        self._create_idempotency[record.backup_id] = command.idempotency_key
        return record

    async def mark_failed(
        self,
        backup_id: UUID,
        reason: str,
        *,
        restore_id: UUID | None = None,
    ) -> None:
        del reason
        if type(backup_id) is not UUID:
            raise TypeError("managed backup id must be exact")
        if restore_id is not None and type(restore_id) is not UUID:
            raise TypeError("managed backup restore id must be exact")
        existing = self._backups.get(backup_id)
        if existing is not None:
            if restore_id is not None and existing.restore_run_id != restore_id:
                return
            self._backups[backup_id] = replace(
                existing,
                state="failed",
                integrity_state="failed",
            )
            return
        if restore_id is not None or backup_id in self._failed_creates:
            return
        pending = self._pending_creates.pop(backup_id, None)
        if pending is None:
            return
        command, created_at = pending
        self._failed_creates[backup_id] = FailedBackupCreation(
            backup_id=backup_id,
            path=command.destination,
            created_at=created_at,
            completed_at=self._clock(),
        )

    async def list_backups(self) -> tuple[ManagedBackup | FailedBackupCreation, ...]:
        return tuple(
            sorted(
                (*self._backups.values(), *self._failed_creates.values()),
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

    async def mark_restore_running(self, backup_id: UUID, *, restore_id: UUID) -> ManagedBackup:
        backup = await self.require_backup(backup_id)
        if type(restore_id) is not UUID:
            raise TypeError("managed backup restore id must be exact")
        if backup.state == "restore_running" and backup.restore_run_id == restore_id:
            return backup
        if backup.state == "restore_running":
            raise PermissionError("managed_backup_restore_running")
        if backup.state == "failed":
            raise PermissionError("managed_backup_not_found")
        running = replace(backup, state="restore_running", restore_run_id=restore_id)
        self._backups[backup_id] = running
        return running

    async def mark_restored(self, backup_id: UUID, *, restore_id: UUID) -> ManagedBackup:
        backup = await self.require_backup(backup_id)
        if type(restore_id) is not UUID:
            raise TypeError("managed backup restore id must be exact")
        if backup.state != "restore_running" or backup.restore_run_id != restore_id:
            raise PermissionError("managed_backup_restore_run_mismatch")
        restored = replace(
            backup,
            state="restored",
            integrity_state="verified",
            restored_at=self._clock(),
        )
        self._backups[backup_id] = restored
        return restored


class SecretProviderBackupKeyProvider:
    def __init__(
        self,
        secret_provider: SecretProvider,
        identity_keys: Task1IdentityKeyBundle,
        *,
        archive_key_source: Callable[[], bytes] | None = None,
    ) -> None:
        if type(identity_keys) is not Task1IdentityKeyBundle:
            raise TypeError("backup key provider requires exact Task 1 identity keys")
        if archive_key_source is not None and not callable(archive_key_source):
            raise TypeError("archive data key source must be callable")
        self._secrets = secret_provider
        self._identity_keys = identity_keys
        self._archive_key_source = (
            _generate_archive_data_key if archive_key_source is None else archive_key_source
        )

    async def required_recovery_bundle_without_provider_tls_passkey_private(
        self,
    ) -> BackupKeyBundle:
        local_slot_key = self._read_secret("backup")
        archive_key = self._archive_key_source()
        _require_exact_key(archive_key, "archive data key")
        recovery_bundle = RecoveryKeyBundle(
            sqlcipher_db_key=BackupKeyMaterial(
                name="sqlcipher.database",
                key_id=SECRET_IDS["database"][1],
                root_key=self._read_secret("database"),
            ),
            audit_hmac_keys=(
                BackupKeyMaterial(
                    name="audit.hmac",
                    key_id=SECRET_IDS["audit"][1],
                    root_key=self._read_secret("audit"),
                ),
                BackupKeyMaterial(
                    name="identity.receipts",
                    key_id=self._identity_keys.receipt.key_id,
                    root_key=self._identity_keys.receipt.root_key,
                ),
                BackupKeyMaterial(
                    name="identity.action_parameters",
                    key_id=self._identity_keys.action_parameters.key_id,
                    root_key=self._identity_keys.action_parameters.root_key,
                ),
                BackupKeyMaterial(
                    name="identity.audit_chain",
                    key_id=self._identity_keys.audit_chain.key_id,
                    root_key=self._identity_keys.audit_chain.root_key,
                ),
                BackupKeyMaterial(
                    name="identity.audit_payload",
                    key_id=self._identity_keys.audit_payload.key_id,
                    root_key=self._identity_keys.audit_payload.root_key,
                ),
            ),
            record_encryption_roots=(
                BackupKeyMaterial(
                    name="records.root",
                    key_id=SECRET_IDS["records"][1],
                    root_key=self._read_secret("records"),
                ),
                BackupKeyMaterial(
                    name="identity.profile",
                    key_id=self._identity_keys.profile.key_id,
                    root_key=self._identity_keys.profile.root_key,
                ),
            ),
            archive_data_key=BackupKeyMaterial(
                name="backup.archive",
                key_id="archive-data-v1",
                root_key=archive_key,
            ),
        )
        return BackupKeyBundle(
            local_slot_key=local_slot_key,
            archive_key=archive_key,
            recovery_bundle=recovery_bundle,
        )

    async def local_identity(self) -> BackupIdentity:
        return BackupIdentity.local_slot(
            _LOCAL_SLOT_RECIPIENT_ID,
            _LOCAL_SLOT_KEY_ID,
            self._read_secret("backup"),
        )

    def _read_secret(self, name: str) -> bytes:
        service, account = SECRET_IDS[name]
        return _require_exact_key(self._secrets.get(service, account), f"{name} secret")


class SecretProviderProfileExportKeyProvider:
    def __init__(
        self,
        secret_provider: SecretProvider,
        *,
        archive_key_source: Callable[[], bytes] | None = None,
    ) -> None:
        if archive_key_source is not None and not callable(archive_key_source):
            raise TypeError("profile export archive data key source must be callable")
        self._secrets = secret_provider
        self._archive_key_source = (
            _generate_archive_data_key if archive_key_source is None else archive_key_source
        )

    async def required_profile_export_data_key_bundle(self) -> BackupKeyBundle:
        archive_key = self._archive_key_source()
        _require_exact_key(archive_key, "profile export archive data key")
        service, account = SECRET_IDS["backup"]
        return BackupKeyBundle(
            local_slot_key=_require_exact_key(
                self._secrets.get(service, account),
                "backup secret",
            ),
            archive_key=archive_key,
            recovery_bundle=None,
        )


class SecretProviderProfileExportIdentityProvider:
    def __init__(self, secret_provider: SecretProvider) -> None:
        self._secrets = secret_provider

    async def local_profile_export_identity(self) -> BackupIdentity:
        service, account = SECRET_IDS["backup"]
        return BackupIdentity.local_slot(
            _LOCAL_SLOT_RECIPIENT_ID,
            _LOCAL_SLOT_KEY_ID,
            _require_exact_key(self._secrets.get(service, account), "backup secret"),
        )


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
        content_indexer: BackupContentIndexerPort | None = None,
        quarantine_dir: Path | None = None,
        recovery_private_key_source: Callable[[], x25519.X25519PrivateKey] | None = None,
        writer_factory: Callable[[Path], BackupWriter] | None = None,
        reader_factory: Callable[[Path], BackupReader] | None = None,
    ) -> None:
        if type(binding_verifier) is not ActionBindingVerifier:
            raise TypeError("backup service requires an exact binding verifier")
        if catalog is None:
            raise TypeError("backup catalog required")
        if switcher is None:
            raise TypeError("backup restore switcher required")
        if recovery_private_key_source is not None and not callable(recovery_private_key_source):
            raise TypeError("recovery private key source must be callable")
        self._database = database
        self._keys = keys
        self._recipients = recipients
        self._catalog = catalog
        self._presence = presence
        self._binding_verifier = binding_verifier
        self._parameter_verifier = parameter_verifier
        self._switcher = switcher
        self._content_indexer = content_indexer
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
            private_key=age_secret_key_from_private_bytes(private_bytes),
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
        existing = await self._catalog.begin_create(command)
        if existing is not None:
            return existing
        try:
            snapshot = await self._database.verified_online_backup_after_checkpoint()
            key_bundle = (
                await self._keys.required_recovery_bundle_without_provider_tls_passkey_private()
            )
            content_profile_ids = await self._content_profile_ids(snapshot, key_bundle)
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
                content_profile_ids=content_profile_ids,
            )
        except BaseException as error:
            try:
                await self._catalog.mark_failed(command.backup_id, type(error).__name__)
            except Exception:
                error.add_note("backup failure state persistence failed")
            raise

    async def list(self) -> tuple[ManagedBackup | FailedBackupCreation, ...]:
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
        await self._catalog.mark_restore_running(
            command.backup_id,
            restore_id=command.idempotency_key,
        )
        try:
            verified = await self._verify_archive(
                backup,
                command.idempotency_key,
            )
            if verified.manifest.manifest_sha256 != command.manifest_sha256:
                raise PermissionError("backup_manifest_mismatch")
            receipt = await self._switcher.atomic_restore(command.backup_id, verified)
            if type(receipt) is not BackupRestoreReceipt:
                raise TypeError("backup restore switch receipt must be exact")
            if (
                receipt.backup_id != command.backup_id
                or receipt.manifest_sha256 != command.manifest_sha256
                or receipt.verified != verified
            ):
                raise PermissionError("backup_restore_receipt_mismatch")
            if receipt.provider_credentials_restored or receipt.tls_credentials_restored:
                raise PermissionError("restore_imported_prohibited_credentials")
            await self._catalog.mark_restored(
                command.backup_id,
                restore_id=command.idempotency_key,
            )
            return receipt
        except BaseException as error:
            from tuntun_core.services.data_lifecycle.restore_reconciliation import (
                restore_requires_reconciliation,
            )

            if restore_requires_reconciliation(error):
                raise
            try:
                await self._catalog.mark_failed(
                    command.backup_id,
                    type(error).__name__,
                    restore_id=command.idempotency_key,
                )
            except Exception:
                error.add_note("backup failure state persistence failed")
            raise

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

    async def _content_profile_ids(
        self,
        snapshot: Path,
        key_bundle: BackupKeyBundle,
    ) -> tuple[UUID, ...] | None:
        if self._content_indexer is None:
            return None
        recovery_bundle = key_bundle.recovery_bundle
        if recovery_bundle is None:
            return ()
        return await self._content_indexer.active_profile_ids(
            snapshot,
            recovery_bundle.sqlcipher_db_key.root_key,
        )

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


class PostDeletionBackupArchiveCreator:
    def __init__(
        self,
        *,
        database: BackupDatabasePort,
        keys: BackupKeyProviderPort,
        catalog: BackupCatalogPort,
        destination_resolver: Callable[[UUID], Path],
        content_indexer: BackupContentIndexerPort,
        quarantine_dir: Path,
        writer_factory: Callable[[Path], BackupWriter] | None = None,
        reader_factory: Callable[[Path], BackupReader] | None = None,
    ) -> None:
        if not callable(destination_resolver):
            raise TypeError("post deletion backup destination resolver must be callable")
        self._database = database
        self._keys = keys
        self._catalog = catalog
        self._destination_resolver = destination_resolver
        self._content_indexer = content_indexer
        self._quarantine_dir = Path(quarantine_dir)
        self._writer_factory = BackupWriter if writer_factory is None else writer_factory
        self._reader_factory = BackupReader if reader_factory is None else reader_factory

    async def create_verified_post_deletion_backup(
        self,
        *,
        job_id: UUID,
        profile_id: UUID,
        household_id: UUID,
    ) -> PostDeletionBackup:
        if (
            type(job_id) is not UUID
            or type(profile_id) is not UUID
            or type(household_id) is not UUID
        ):
            raise TypeError("post deletion backup ids must be exact UUIDs")
        backup_id = post_deletion_backup_id(job_id, profile_id)
        destination = self._destination_resolver(backup_id)
        if not isinstance(destination, Path) or not destination.is_absolute():
            raise TypeError("post deletion backup destination must be absolute Path")
        command = _post_deletion_backup_create_command(
            household_id=household_id,
            job_id=job_id,
            profile_id=profile_id,
            backup_id=backup_id,
            destination=destination,
        )
        existing = await self._catalog.begin_create(command)
        if existing is None:
            existing = await self._create_or_adopt_archive(
                command,
                profile_id=profile_id,
            )
        verified, content_profile_ids = await self._verify_archive_content(existing, backup_id)
        if verified.manifest.manifest_sha256 != existing.manifest_sha256:
            raise ManagedBackupReconciliationPending("post_deletion_backup_manifest_mismatch")
        if profile_id in set(content_profile_ids):
            raise ManagedBackupReconciliationPending("post_deletion_profile_still_present")
        if existing.state != "verified" or existing.integrity_state != "verified":
            existing = await self._catalog.mark_verified(
                backup_id,
                manifest_sha256=verified.manifest.manifest_sha256,
            )
        if existing.backup_id != backup_id:
            raise ManagedBackupReconciliationPending("post_deletion_backup_id_mismatch")
        return PostDeletionBackup(job_id=job_id, profile_id=profile_id, backup_id=backup_id)

    async def _create_or_adopt_archive(
        self,
        command: BackupCreateCommand,
        *,
        profile_id: UUID,
    ) -> ManagedBackup:
        ensure_private_directory(command.destination.parent)
        key_bundle = (
            await self._keys.required_recovery_bundle_without_provider_tls_passkey_private()
        )
        identity = await self._keys.local_identity()
        db_key = _post_deletion_sqlcipher_key(key_bundle)
        if command.destination.exists():
            quarantine_dir = self._quarantine_dir / command.backup_id.hex
            ensure_private_directory(quarantine_dir)
            verified = self._reader_factory(quarantine_dir).verify(command.destination, identity)
            content_profile_ids = await self._content_indexer.active_profile_ids(
                verified.path,
                db_key,
            )
            manifest = verified.manifest
        else:
            snapshot = await self._database.verified_online_backup_after_checkpoint()
            content_profile_ids = await self._content_indexer.active_profile_ids(snapshot, db_key)
            if profile_id in set(content_profile_ids):
                raise ManagedBackupReconciliationPending("post_deletion_profile_still_present")
            manifest = self._writer_factory(command.destination).write(
                snapshot,
                (BackupRecipient.local_slot(_LOCAL_SLOT_RECIPIENT_ID, _LOCAL_SLOT_KEY_ID),),
                key_bundle,
            )
            quarantine_dir = self._quarantine_dir / command.backup_id.hex
            ensure_private_directory(quarantine_dir)
            verified = self._reader_factory(quarantine_dir).verify(command.destination, identity)
            if verified.manifest.manifest_sha256 != manifest.manifest_sha256:
                raise ManagedBackupReconciliationPending("post_deletion_backup_manifest_mismatch")
        if profile_id in set(content_profile_ids):
            raise ManagedBackupReconciliationPending("post_deletion_profile_still_present")
        return await self._catalog.complete_create(
            command,
            manifest=manifest,
            path=command.destination,
            confirmation_label=f"post-deletion-{profile_id.hex[:12]}-{command.backup_id.hex[:12]}",
            content_profile_ids=content_profile_ids,
        )

    async def _verify_archive_content(
        self,
        backup: ManagedBackup,
        backup_id: UUID,
    ) -> tuple[VerifiedBackup, tuple[UUID, ...]]:
        key_bundle = (
            await self._keys.required_recovery_bundle_without_provider_tls_passkey_private()
        )
        identity = await self._keys.local_identity()
        quarantine_dir = self._quarantine_dir / f"{backup_id.hex}-verify"
        ensure_private_directory(quarantine_dir)
        verified = self._reader_factory(quarantine_dir).verify(backup.path, identity)
        content_profile_ids = await self._content_indexer.active_profile_ids(
            verified.path,
            _post_deletion_sqlcipher_key(key_bundle),
        )
        return verified, content_profile_ids


class BackupLifecycleActionCommandMapper:
    def __init__(self, *, destination_resolver: Callable[[UUID], Path]) -> None:
        if not callable(destination_resolver):
            raise TypeError("backup destination resolver must be callable")
        self._destination_resolver = destination_resolver

    def backup(
        self,
        draft: BackupActionDraft,
        binding: ActionBinding,
    ) -> (
        BackupRecoveryRecipientCommand
        | BackupCreateCommand
        | BackupVerifyCommand
        | BackupRestoreCommand
    ):
        if type(draft) is not BackupActionDraft or type(binding) is not ActionBinding:
            raise PermissionError("action_provider_operation_mismatch")
        if draft.action_name == "backup.recovery_key.create":
            if draft.recipient_key_id is None:
                raise PermissionError("action_provider_operation_mismatch")
            return BackupRecoveryRecipientCommand(
                household_id=binding.household_id,
                proposal_id=draft.proposal_id,
                idempotency_key=draft.idempotency_key,
                recipient_key_id=draft.recipient_key_id,
                binding=binding,
            )
        if draft.action_name == "backup.create":
            if draft.backup_id is None or draft.recipient_key_id is None:
                raise PermissionError("action_provider_operation_mismatch")
            return BackupCreateCommand(
                household_id=binding.household_id,
                proposal_id=draft.proposal_id,
                idempotency_key=draft.idempotency_key,
                backup_id=draft.backup_id,
                recipient_key_id=draft.recipient_key_id,
                destination=self._destination_resolver(draft.backup_id),
                binding=binding,
            )
        if draft.action_name == "backup.verify":
            if draft.backup_id is None or draft.manifest_sha256 is None:
                raise PermissionError("action_provider_operation_mismatch")
            return BackupVerifyCommand(
                household_id=binding.household_id,
                proposal_id=draft.proposal_id,
                idempotency_key=draft.idempotency_key,
                backup_id=draft.backup_id,
                manifest_sha256=draft.manifest_sha256,
                binding=binding,
            )
        if draft.action_name == "backup.restore":
            if draft.backup_id is None or draft.manifest_sha256 is None:
                raise PermissionError("action_provider_operation_mismatch")
            return BackupRestoreCommand(
                household_id=binding.household_id,
                proposal_id=draft.proposal_id,
                idempotency_key=draft.idempotency_key,
                backup_id=draft.backup_id,
                manifest_sha256=draft.manifest_sha256,
                binding=binding,
            )
        raise PermissionError("action_provider_operation_mismatch")


class BackupExternalActionProvider:
    provider_name = "backup"
    action_names = frozenset(
        {
            "backup.create",
            "backup.verify",
            "backup.recovery_key.create",
            "backup.restore",
        }
    )

    def __init__(
        self,
        *,
        backups: BackupOperationsPort,
        command_mapper: BackupLifecycleActionCommandMapper,
        receipts: ActionReceiptFactoryPort,
        presence_receipt_source: Callable[[ValidatedActionProposal, AuthContext], object]
        | Callable[[ValidatedActionProposal, AuthContext], Awaitable[object]]
        | None = None,
    ) -> None:
        if type(command_mapper) is not BackupLifecycleActionCommandMapper:
            raise TypeError("backup external provider command mapper must be exact")
        if presence_receipt_source is not None and not callable(presence_receipt_source):
            raise TypeError("backup presence receipt source must be callable")
        self._backups = backups
        self._command_mapper = command_mapper
        self._receipts = receipts
        self._presence_receipt_source = (
            _fail_closed_backup_presence_receipt_source
            if presence_receipt_source is None
            else presence_receipt_source
        )

    async def execute(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt:
        closed = self._require_closed_operation(proposal)
        draft = closed.draft
        if type(draft) is not BackupActionDraft:
            raise PermissionError("action_provider_operation_mismatch")
        command = self._command_mapper.backup(draft, closed.binding)
        if type(command) is BackupRecoveryRecipientCommand:
            presence = self._presence_receipt_source(closed, auth)
            if isawaitable(presence):
                presence = await cast(Awaitable[object], presence)
            await self._backups.create_recovery_recipient(command, auth, presence)
        elif type(command) is BackupCreateCommand:
            await self._backups.create(command, auth)
        elif type(command) is BackupVerifyCommand:
            await self._backups.verify(command, auth)
        elif type(command) is BackupRestoreCommand:
            await self._backups.restore(command, auth)
        else:
            raise PermissionError("action_provider_operation_mismatch")
        return self._receipts.executed(closed, provider_name=self.provider_name)

    @staticmethod
    def _require_closed_operation(
        proposal: ValidatedActionProposal,
    ) -> ValidatedActionProposal:
        if type(proposal) is not ValidatedActionProposal:
            raise PermissionError("action_provider_operation_mismatch")
        try:
            closed = ValidatedActionProposal.model_validate(
                proposal.model_dump(mode="python"),
                strict=True,
            )
        except (TypeError, ValueError, ValidationError) as exc:
            raise PermissionError("action_provider_operation_mismatch") from exc
        draft = closed.draft
        if (
            type(draft) is not BackupActionDraft
            or draft.action_name not in BackupExternalActionProvider.action_names
        ):
            raise PermissionError("action_provider_operation_mismatch")
        suffix = "singleton" if draft.resource_id is None else str(draft.resource_id)
        if closed.resource_scope != f"backup:{suffix}":
            raise PermissionError("action_provider_operation_mismatch")
        return closed


def _fail_closed_backup_presence_receipt_source(
    proposal: ValidatedActionProposal,
    auth: AuthContext,
) -> object:
    del proposal, auth
    raise PermissionError("backup_owner_presence_receipt_unavailable")


class FailClosedBackupOperations:
    async def create_recovery_recipient(
        self,
        command: BackupRecoveryRecipientCommand,
        auth: AuthContext,
        presence_receipt: object,
    ) -> OneTimePrivateRecoveryKeyView:
        _ = (command, auth, presence_receipt)
        raise RuntimeError("backup_runtime_unavailable")

    async def create(
        self,
        command: BackupCreateCommand,
        auth: AuthContext,
    ) -> ManagedBackup:
        _ = (command, auth)
        raise RuntimeError("backup_runtime_unavailable")

    async def verify(
        self,
        command: BackupVerifyCommand,
        auth: AuthContext,
    ) -> BackupVerificationResult:
        _ = (command, auth)
        raise RuntimeError("backup_runtime_unavailable")

    async def restore(
        self,
        command: BackupRestoreCommand,
        auth: AuthContext,
    ) -> BackupRestoreReceipt:
        _ = (command, auth)
        raise RuntimeError("backup_runtime_unavailable")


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
    if type(value) is not str:
        raise PermissionError("recovery_private_key_invalid")
    try:
        hrp, raw = _bech32_decode(value)
    except ValueError as error:
        raise PermissionError("recovery_private_key_invalid") from error
    if hrp != _AGE_SECRET_HRP or len(raw) != 32:
        raise PermissionError("recovery_private_key_invalid")
    try:
        return x25519.X25519PrivateKey.from_private_bytes(raw)
    except ValueError as error:
        raise PermissionError("recovery_private_key_invalid") from error


def age_secret_key_from_private_bytes(raw_private_key: bytes) -> str:
    if type(raw_private_key) is not bytes or len(raw_private_key) != 32:
        raise ValueError("recovery private key must be raw X25519 bytes")
    return _bech32_encode(_AGE_SECRET_HRP, raw_private_key).upper()


def recipient_to_age_public_key(public_key: bytes) -> str:
    if type(public_key) is not bytes or len(public_key) != 32:
        raise ValueError("recovery public key must be raw X25519 bytes")
    try:
        x25519.X25519PublicKey.from_public_bytes(public_key)
    except ValueError as error:
        raise ValueError("recovery public key must be valid X25519 bytes") from error
    return _bech32_encode(_AGE_RECIPIENT_HRP, public_key)


def age_public_key_to_recipient(value: str) -> bytes:
    try:
        hrp, raw = _bech32_decode(value)
    except ValueError as error:
        raise PermissionError("recovery_public_key_invalid") from error
    if hrp != _AGE_RECIPIENT_HRP or len(raw) != 32:
        raise PermissionError("recovery_public_key_invalid")
    try:
        x25519.X25519PublicKey.from_public_bytes(raw)
    except ValueError as error:
        raise PermissionError("recovery_public_key_invalid") from error
    return raw


def _bech32_polymod(values: Sequence[int]) -> int:
    generator = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
    checksum = 1
    for value in values:
        top = checksum >> 25
        checksum = (checksum & 0x1FFFFFF) << 5 ^ value
        for index, item in enumerate(generator):
            if (top >> index) & 1:
                checksum ^= item
    return checksum


def _bech32_hrp_expand(hrp: str) -> list[int]:
    return (
        [ord(character) >> 5 for character in hrp]
        + [0]
        + [ord(character) & 31 for character in hrp]
    )


def _bech32_checksum(hrp: str, data: Sequence[int]) -> list[int]:
    polymod = _bech32_polymod((*_bech32_hrp_expand(hrp), *data, 0, 0, 0, 0, 0, 0)) ^ 1
    return [(polymod >> 5 * (5 - index)) & 31 for index in range(6)]


def _convert_bits(
    data: Sequence[int],
    *,
    from_bits: int,
    to_bits: int,
    pad: bool,
) -> list[int]:
    accumulator = 0
    bits = 0
    maximum = (1 << to_bits) - 1
    result: list[int] = []
    for value in data:
        if type(value) is not int or value < 0 or value >> from_bits:
            raise ValueError("invalid Bech32 payload")
        accumulator = (accumulator << from_bits) | value
        bits += from_bits
        while bits >= to_bits:
            bits -= to_bits
            result.append((accumulator >> bits) & maximum)
    if pad:
        if bits:
            result.append((accumulator << (to_bits - bits)) & maximum)
    elif bits >= from_bits or ((accumulator << (to_bits - bits)) & maximum):
        raise ValueError("invalid Bech32 padding")
    return result


def _bech32_encode(hrp: str, payload: bytes) -> str:
    if type(hrp) is not str or not hrp or any(not 33 <= ord(character) <= 126 for character in hrp):
        raise ValueError("invalid Bech32 HRP")
    data = _convert_bits(payload, from_bits=8, to_bits=5, pad=True)
    combined = (*data, *_bech32_checksum(hrp, data))
    return f"{hrp}1{''.join(_AGE_CHARSET[value] for value in combined)}"


def _bech32_decode(value: str) -> tuple[str, bytes]:
    if type(value) is not str or not value or value.lower() != value and value.upper() != value:
        raise ValueError("invalid Bech32 string")
    lowered = value.lower()
    separator = lowered.rfind("1")
    if separator < 1 or separator + 7 > len(lowered) or len(lowered) > 128:
        raise ValueError("invalid Bech32 string")
    hrp = lowered[:separator]
    data = []
    for character in lowered[separator + 1 :]:
        try:
            data.append(_AGE_CHARSET.index(character))
        except ValueError:
            raise ValueError("invalid Bech32 character") from None
    if _bech32_polymod((*_bech32_hrp_expand(hrp), *data)) != 1:
        raise ValueError("invalid Bech32 checksum")
    return hrp, bytes(_convert_bits(data[:-6], from_bits=5, to_bits=8, pad=False))


def _generate_archive_data_key() -> bytes:
    return os.urandom(32)


def _require_exact_key(value: object, label: str) -> bytes:
    if type(value) is not bytes or len(value) != 32:
        raise RuntimeError(f"{label} unavailable")
    return value


def _confirmation_label(backup_id: UUID, manifest: BackupManifest) -> str:
    return f"backup-{backup_id.hex[:12]}-{manifest.archive_id[:12]}-{manifest.manifest_sha256[:12]}"


def _post_deletion_backup_create_command(
    *,
    household_id: UUID,
    job_id: UUID,
    profile_id: UUID,
    backup_id: UUID,
    destination: Path,
) -> BackupCreateCommand:
    binding = ActionBinding(
        household_id=household_id,
        proposal_id=job_id,
        turn_id=job_id,
        idempotency_key=backup_id,
        action_name="backup.post_deletion.create",
        resource_type="backup",
        resource_id=backup_id,
        parameter_commitment=_post_deletion_commitment(job_id, profile_id, backup_id),
        policy_version="phase1-internal-v1",
        session_id=job_id,
        subject_id=profile_id,
    )
    return BackupCreateCommand(
        household_id=household_id,
        proposal_id=job_id,
        idempotency_key=backup_id,
        backup_id=backup_id,
        recipient_key_id=_LOCAL_SLOT_KEY_ID,
        destination=destination,
        binding=binding,
    )


def _post_deletion_commitment(job_id: UUID, profile_id: UUID, backup_id: UUID) -> Commitment:
    payload = f"post-deletion-backup:{job_id}:{profile_id}:{backup_id}".encode("ascii")
    key = hashlib.sha256(b"tuntun.post-deletion-backup.internal-binding.v1").digest()
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="post-deletion-backup-internal-v1",
        value_b64=base64.b64encode(hmac.new(key, payload, hashlib.sha256).digest()).decode("ascii"),
    )


def _post_deletion_sqlcipher_key(key_bundle: BackupKeyBundle) -> bytes:
    recovery_bundle = key_bundle.recovery_bundle
    if recovery_bundle is None:
        raise ManagedBackupReconciliationPending("post_deletion_backup_key_unavailable")
    return recovery_bundle.sqlcipher_db_key.root_key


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
    "BackupContentIndexerPort",
    "BackupCreateCommand",
    "BackupDatabasePort",
    "BackupExternalActionProvider",
    "BackupIntegrityState",
    "BackupKeyProviderPort",
    "BackupLifecycleState",
    "BackupLifecycleActionCommandMapper",
    "BackupOperationsPort",
    "BackupRecipientRepositoryPort",
    "BackupRecoveryRecipientCommand",
    "BackupRestoreCommand",
    "BackupRestoreReceipt",
    "BackupService",
    "BackupSwitcherPort",
    "BackupVerificationResult",
    "BackupVerifyCommand",
    "FailedBackupCreation",
    "FailClosedBackupOperations",
    "InMemoryBackupRecipientRepository",
    "InMemoryManagedBackupCatalog",
    "LocalPresenceVerifierPort",
    "ManagedBackup",
    "OneTimePrivateRecoveryKeyView",
    "PostDeletionBackupArchiveCreator",
    "SecretProviderBackupKeyProvider",
    "SecretProviderProfileExportIdentityProvider",
    "SecretProviderProfileExportKeyProvider",
    "age_public_key_to_recipient",
    "age_secret_key_from_private_bytes",
    "backup_create_parameters",
    "backup_recovery_key_create_parameters",
    "backup_restore_parameters",
    "backup_verify_parameters",
    "recipient_to_age_public_key",
    "recovery_private_key_to_identity",
]
