from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.cli.commands.backup import _json_ready
from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier
from tuntun_core.services.data_lifecycle.backup import (
    BackupCreateCommand,
    BackupRestoreCommand,
    BackupService,
    FailedBackupCreation,
    InMemoryManagedBackupCatalog,
    ManagedBackup,
    backup_create_parameters,
    backup_restore_parameters,
)
from tuntun_core.services.data_lifecycle.backup_format import BackupManifest

NOW = datetime(2026, 9, 20, 9, 30, tzinfo=UTC)
LATER = NOW + timedelta(seconds=7)
PARAMETER_ROOT = b"P" * 32
PARAMETER_KEY_ID = "failed-backup-test-v1"
MANIFEST_SHA256 = "a" * 64


def _binding(
    *,
    action_name: str,
    resource_id: UUID,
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
        parameter_commitment=commit_private(
            PARAMETER_ROOT,
            PARAMETER_KEY_ID,
            "action.parameters",
            canonical_mapping_bytes(parameters),
        ),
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


def _create_command(tmp_path: Path, backup_id: UUID) -> BackupCreateCommand:
    recipient_key_id = "owner-recovery-v1"
    actor_id = uuid4()
    parameters = backup_create_parameters(
        backup_id=backup_id,
        recipient_key_id=recipient_key_id,
    )
    binding = _binding(
        action_name="backup.create",
        resource_id=backup_id,
        actor_id=actor_id,
        parameters=parameters,
    )
    return BackupCreateCommand(
        household_id=binding.household_id,
        proposal_id=binding.proposal_id,
        idempotency_key=binding.idempotency_key,
        backup_id=backup_id,
        recipient_key_id=recipient_key_id,
        destination=tmp_path / f"{backup_id}.ttbk",
        binding=binding,
    )


def _restore_command(backup_id: UUID) -> BackupRestoreCommand:
    actor_id = uuid4()
    parameters = backup_restore_parameters(
        backup_id=backup_id,
        manifest_sha256=MANIFEST_SHA256,
    )
    binding = _binding(
        action_name="backup.restore",
        resource_id=backup_id,
        actor_id=actor_id,
        parameters=parameters,
    )
    return BackupRestoreCommand(
        household_id=binding.household_id,
        proposal_id=binding.proposal_id,
        idempotency_key=binding.idempotency_key,
        backup_id=backup_id,
        manifest_sha256=MANIFEST_SHA256,
        binding=binding,
    )


def _manifest() -> BackupManifest:
    return BackupManifest(
        archive_id="archive-1",
        manifest_sha256=MANIFEST_SHA256,
        plaintext_sha256="b" * 64,
        total_plaintext_bytes=1,
        chunk_count=1,
    )


@pytest.mark.asyncio
async def test_creation_failure_is_listed_without_fabricated_archive_metadata(
    tmp_path: Path,
) -> None:
    times = iter((NOW, LATER, LATER))
    catalog = InMemoryManagedBackupCatalog(clock=lambda: next(times))
    failed_command = _create_command(tmp_path, uuid4())

    assert await catalog.begin_create(failed_command) is None
    await catalog.mark_failed(failed_command.backup_id, "RuntimeError")

    assert await catalog.list_backups() == (
        FailedBackupCreation(
            backup_id=failed_command.backup_id,
            path=failed_command.destination,
            created_at=NOW,
            completed_at=LATER,
        ),
    )
    failed = (await catalog.list_backups())[0]
    assert failed.confirmation_label is None
    assert failed.manifest is None
    assert failed.manifest_sha256 is None
    assert failed.verified_at is None
    assert failed.restore_run_id is None
    assert failed.restored_at is None
    assert _json_ready(failed) == {
        "backup_id": str(failed_command.backup_id),
        "path": str(failed_command.destination),
        "created_at": "2026-09-20T09:30:00Z",
        "completed_at": "2026-09-20T09:30:07Z",
        "state": "failed",
        "integrity_state": "failed",
        "confirmation_label": None,
        "manifest": None,
        "manifest_sha256": None,
        "verified_at": None,
        "restore_run_id": None,
        "restored_at": None,
    }

    with pytest.raises(PermissionError, match="managed_backup_not_found"):
        await catalog.require_backup(failed_command.backup_id)
    with pytest.raises(PermissionError, match="managed_backup_create_failed"):
        await catalog.begin_create(failed_command)
    with pytest.raises(PermissionError, match="managed_backup_create_failed"):
        await catalog.complete_create(
            failed_command,
            manifest=_manifest(),
            path=failed_command.destination,
            confirmation_label="must-not-complete",
        )


@pytest.mark.asyncio
async def test_complete_records_retain_success_and_failure_semantics(tmp_path: Path) -> None:
    catalog = InMemoryManagedBackupCatalog(clock=lambda: NOW)
    command = _create_command(tmp_path, uuid4())
    assert await catalog.begin_create(command) is None
    completed = await catalog.complete_create(
        command,
        manifest=_manifest(),
        path=command.destination,
        confirmation_label="backup-complete",
    )

    assert type(completed) is ManagedBackup
    assert await catalog.begin_create(command) is completed
    await catalog.mark_failed(command.backup_id, "RuntimeError")
    listed = await catalog.list_backups()
    assert len(listed) == 1
    assert type(listed[0]) is ManagedBackup
    assert listed[0].state == "failed"
    assert listed[0].integrity_state == "failed"
    assert listed[0].manifest is completed.manifest
    with pytest.raises(PermissionError, match="managed_backup_create_failed"):
        await catalog.begin_create(command)


class _FailingDatabase:
    def __init__(self, error: Exception) -> None:
        self.error = error

    async def verified_online_backup_after_checkpoint(self) -> Path:
        raise self.error


class _FailingIdentityKeys:
    def __init__(self, error: Exception) -> None:
        self.error = error

    async def local_identity(self) -> object:
        raise self.error


class _FailurePersistenceCatalog(InMemoryManagedBackupCatalog):
    def __init__(self, persistence_error: Exception) -> None:
        super().__init__(clock=lambda: NOW)
        self.persistence_error = persistence_error
        self.restore_ids: list[UUID | None] = []

    async def mark_failed(
        self,
        backup_id: UUID,
        reason: str,
        *,
        restore_id: UUID | None = None,
    ) -> None:
        del backup_id, reason
        self.restore_ids.append(restore_id)
        raise self.persistence_error


class _Unused:
    pass


def _service(*, database: object, keys: object, catalog: object, tmp_path: Path) -> BackupService:
    return BackupService(
        database=database,  # type: ignore[arg-type]
        keys=keys,  # type: ignore[arg-type]
        recipients=_Unused(),  # type: ignore[arg-type]
        catalog=catalog,  # type: ignore[arg-type]
        presence=_Unused(),  # type: ignore[arg-type]
        binding_verifier=ActionBindingVerifier(),
        switcher=_Unused(),  # type: ignore[arg-type]
        quarantine_dir=tmp_path / "quarantine",
    )


@pytest.mark.asyncio
async def test_create_preserves_original_error_when_failure_persistence_fails(
    tmp_path: Path,
) -> None:
    original = RuntimeError("original create failure")
    persistence = ValueError("secondary persistence failure")
    catalog = _FailurePersistenceCatalog(persistence)
    command = _create_command(tmp_path, uuid4())
    service = _service(
        database=_FailingDatabase(original),
        keys=_Unused(),
        catalog=catalog,
        tmp_path=tmp_path,
    )

    with pytest.raises(RuntimeError) as caught:
        await service.create(command, _auth(command.binding))

    assert caught.value is original
    assert caught.value.__notes__ == ["backup failure state persistence failed"]
    assert catalog.restore_ids == [None]


@pytest.mark.asyncio
async def test_restore_preserves_original_error_and_restore_run_ownership(
    tmp_path: Path,
) -> None:
    original = RuntimeError("original restore failure")
    persistence = ValueError("secondary persistence failure")
    catalog = _FailurePersistenceCatalog(persistence)
    create = _create_command(tmp_path, uuid4())
    await catalog.complete_create(
        create,
        manifest=_manifest(),
        path=create.destination,
        confirmation_label="backup-complete",
    )
    restore = _restore_command(create.backup_id)
    service = _service(
        database=_Unused(),
        keys=_FailingIdentityKeys(original),
        catalog=catalog,
        tmp_path=tmp_path,
    )

    with pytest.raises(RuntimeError) as caught:
        await service.restore(restore, _auth(restore.binding))

    assert caught.value is original
    assert caught.value.__notes__ == ["backup failure state persistence failed"]
    assert catalog.restore_ids == [restore.idempotency_key]
