from __future__ import annotations

import stat
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.data_lifecycle.backup import (
    BackupCreateCommand,
    BackupRecoveryRecipientCommand,
    BackupRestoreCommand,
    BackupService,
    BackupVerifyCommand,
    backup_create_parameters,
    backup_recovery_key_create_parameters,
    backup_restore_parameters,
    backup_verify_parameters,
)
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupIdentity,
    BackupKeyBundle,
    BackupRecipient,
)

NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
PARAMETER_ROOT = b"C" * 32
PARAMETER_KEY_ID = "backup-params-v1"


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
        )

    async def local_identity(self) -> BackupIdentity:
        self.identity_reads += 1
        return BackupIdentity.local_slot("local-slot", "local-slot-v1", self.local_slot_key)

    def debug_secret_storage(self) -> bytes:
        return b"".join((self.local_slot_key, *self.provider_tls_passkey_private))


class _Switcher:
    def __init__(self) -> None:
        self.restored_paths: list[Path] = []

    async def atomic_restore(self, verified) -> object:
        self.restored_paths.append(verified.path)
        return verified


def _commit(parameters: dict[str, object]):
    return commit_private(
        PARAMETER_ROOT,
        PARAMETER_KEY_ID,
        "action.parameters",
        canonical_mapping_bytes(parameters),
    )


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
        catalog=None,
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
        b"provider-api-secret",
        b"tls-private-key",
        b"passkey-private-key",
        b"recovery-private-key",
        plaintext,
    ):
        assert forbidden not in archive_bytes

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
        catalog=None,
        presence=_PresenceVerifier(),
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
