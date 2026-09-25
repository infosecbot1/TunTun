from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.policy import AuthContext
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)

DeletionJobState = Literal["open", "backup_reconciliation_pending", "complete"]
_POST_DELETION_BACKUP_NAMESPACE = uuid5(
    NAMESPACE_URL,
    "https://tuntun.local/profile-deletion/post-backup/v1",
)


class ManagedBackupReconciliationPending(RuntimeError):
    """Managed backups still need deterministic reconciliation before receipting."""


@dataclass(frozen=True, slots=True)
class ProfileDeletionCommand:
    household_id: UUID
    proposal_id: UUID
    idempotency_key: UUID
    profile_id: UUID
    expected_version: int
    binding: ActionBinding

    def __post_init__(self) -> None:
        if self.expected_version < 1:
            raise ValueError("profile deletion expected version must be positive")


@dataclass(frozen=True, slots=True)
class ProfileDeletionJob:
    job_id: UUID
    profile_id: UUID
    idempotency_key: UUID
    state: DeletionJobState
    tombstone_receipt_id: UUID | None = None
    post_deletion_backup_id: UUID | None = None
    household_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class ProfileDeletionOutcome:
    job_id: UUID
    profile_id: UUID
    state: Literal["complete"]
    post_deletion_backup_id: UUID


@dataclass(frozen=True, slots=True)
class PostDeletionBackup:
    job_id: UUID
    profile_id: UUID
    backup_id: UUID


@dataclass(frozen=True, slots=True)
class BackupReconciliationResult:
    deleted_backup_ids: tuple[UUID, ...]


class ProfileDeletionSourceIntegrityPort(Protocol):
    async def require_profile_search_cleanup_complete(self, profile_id: UUID) -> None: ...


class ProfileSessionRevocationPort(Protocol):
    async def revoke_subject(self, profile_id: UUID) -> None: ...


class ProfileActionResultCleanupPort(Protocol):
    async def cancel_available_for_deleted_profile(self, profile_id: UUID) -> tuple[str, ...]: ...


class ProfileDataDestroyerPort(Protocol):
    async def destroy_profile_data(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID: ...


class ProfileDeletionJobRepositoryPort(Protocol):
    async def begin_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionJob: ...

    async def require_completed_in_uow(
        self,
        uow: object,
        command: ProfileDeletionCommand,
    ) -> ProfileDeletionJob: ...

    async def mark_backup_reconciliation_pending(
        self,
        job_id: UUID,
        tombstone_receipt_id: UUID,
    ) -> ProfileDeletionJob: ...

    async def complete_once(
        self,
        job_id: UUID,
        post_deletion_backup_id: UUID,
    ) -> ProfileDeletionJob: ...

    async def pending_backup_reconciliation_jobs(self) -> tuple[ProfileDeletionJob, ...]: ...


class ManagedBackupCatalogPort(Protocol):
    async def delete_all_containing(self, profile_id: UUID) -> BackupReconciliationResult: ...

    async def create_verified_post_deletion_once(
        self,
        job_id: UUID,
        profile_id: UUID,
    ) -> PostDeletionBackup: ...


class PostDeletionBackupCreatorPort(Protocol):
    async def create_verified_post_deletion_backup(
        self,
        *,
        job_id: UUID,
        profile_id: UUID,
        household_id: UUID,
    ) -> PostDeletionBackup: ...


class DatabaseMaintenancePort(Protocol):
    async def checkpoint_truncate_wal(self) -> None: ...


class PrivacyAuthorityPort(Protocol):
    def require_open(self) -> None: ...


@dataclass(slots=True)
class ManagedBackupCatalog:
    profile_backup_ids: Mapping[UUID, Sequence[UUID]] = field(default_factory=dict)
    _fail_after_delete: bool = False
    _containing_by_profile: dict[UUID, set[UUID]] = field(init=False)

    def __post_init__(self) -> None:
        self._containing_by_profile = {
            profile_id: set(backup_ids)
            for profile_id, backup_ids in self.profile_backup_ids.items()
        }

    def fail_after_deleting_containing_backups(self) -> None:
        self._fail_after_delete = True

    async def delete_all_containing(self, profile_id: UUID) -> BackupReconciliationResult:
        deleted = tuple(self._containing_by_profile.get(profile_id, ()))
        self._containing_by_profile[profile_id] = set()
        if self._fail_after_delete:
            self._fail_after_delete = False
            raise ManagedBackupReconciliationPending("managed_backup_reconciliation_pending")
        return BackupReconciliationResult(deleted_backup_ids=deleted)

    async def create_verified_post_deletion_once(
        self,
        job_id: UUID,
        profile_id: UUID,
    ) -> PostDeletionBackup:
        return PostDeletionBackup(job_id=job_id, profile_id=profile_id, backup_id=uuid4())

    def contains_profile(self, profile_id: UUID) -> bool:
        return bool(self._containing_by_profile.get(profile_id, ()))


class ProfileDeletionService:
    def __init__(
        self,
        *,
        sessions: ProfileSessionRevocationPort,
        source_integrity: ProfileDeletionSourceIntegrityPort,
        profile_data: ProfileDataDestroyerPort,
        deletion_jobs: ProfileDeletionJobRepositoryPort,
        backups: ManagedBackupCatalogPort,
        database: DatabaseMaintenancePort,
        binding_verifier: ActionBindingVerifier,
        parameter_verifier: ActionParameterBindingVerifier | None = None,
        post_deletion_backups: PostDeletionBackupCreatorPort | None = None,
        action_results: ProfileActionResultCleanupPort | None = None,
        privacy_authority: PrivacyAuthorityPort | None = None,
    ) -> None:
        if not callable(getattr(source_integrity, "require_profile_search_cleanup_complete", None)):
            raise TypeError("source integrity must expose require_profile_search_cleanup_complete")
        self._source_integrity = source_integrity
        self._sessions = sessions
        self._profile_data = profile_data
        self._deletion_jobs = deletion_jobs
        self._backups = backups
        self._database = database
        self._binding_verifier = binding_verifier
        self._parameter_verifier = parameter_verifier
        self._post_deletion_backups = post_deletion_backups
        self._action_results = action_results
        if privacy_authority is not None and not callable(
            getattr(privacy_authority, "require_open", None)
        ):
            raise TypeError("privacy authority must expose require_open")
        self._privacy_authority = privacy_authority

    async def delete(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionOutcome:
        return await self.delete_or_resume(command, auth)

    async def delete_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionOutcome:
        self._require_privacy_open()
        self._require_authorized(command, auth)
        job = await self._deletion_jobs.begin_or_resume(command, auth)
        if job.state == "complete":
            return _complete_outcome(job)
        sessions_already_revoked = False
        if job.state == "open":
            await self._sessions.revoke_subject(command.profile_id)
            sessions_already_revoked = True
            tombstone_receipt_id = await self._profile_data.destroy_profile_data(
                command.profile_id,
                command.expected_version,
                auth,
            )
            job = await self._deletion_jobs.mark_backup_reconciliation_pending(
                job.job_id,
                tombstone_receipt_id,
            )
        if job.state != "backup_reconciliation_pending":
            raise PermissionError("profile_deletion_job_state_invalid")
        if job.tombstone_receipt_id is None:
            raise PermissionError("profile_deletion_tombstone_missing")
        return await self._finish_pending_backup_reconciliation(
            job,
            household_id=command.household_id,
            revoke_sessions=not sessions_already_revoked,
        )

    async def reconcile_pending(self) -> tuple[ProfileDeletionOutcome, ...]:
        outcomes: list[ProfileDeletionOutcome] = []
        for job in await self._deletion_jobs.pending_backup_reconciliation_jobs():
            if job.state != "backup_reconciliation_pending":
                raise PermissionError("profile_deletion_job_state_invalid")
            if job.tombstone_receipt_id is None:
                raise PermissionError("profile_deletion_tombstone_missing")
            if job.household_id is None:
                raise ManagedBackupReconciliationPending("profile_deletion_household_missing")
            outcomes.append(
                await self._finish_pending_backup_reconciliation(
                    job,
                    household_id=job.household_id,
                    revoke_sessions=True,
                )
            )
        return tuple(outcomes)

    async def _finish_pending_backup_reconciliation(
        self,
        job: ProfileDeletionJob,
        *,
        household_id: UUID,
        revoke_sessions: bool,
    ) -> ProfileDeletionOutcome:
        await self._source_integrity.require_profile_search_cleanup_complete(job.profile_id)
        if revoke_sessions:
            await self._sessions.revoke_subject(job.profile_id)
        await self._cancel_action_results_for_deleted_profile(job.profile_id)
        try:
            await self._backups.delete_all_containing(job.profile_id)
        except ManagedBackupReconciliationPending:
            raise
        except Exception as error:
            raise ManagedBackupReconciliationPending(
                "managed_backup_reconciliation_pending"
            ) from error
        await self._database.checkpoint_truncate_wal()
        if self._post_deletion_backups is not None:
            await self._post_deletion_backups.create_verified_post_deletion_backup(
                job_id=job.job_id,
                profile_id=job.profile_id,
                household_id=household_id,
            )
        post_deletion = await self._backups.create_verified_post_deletion_once(
            job.job_id,
            job.profile_id,
        )
        complete = await self._deletion_jobs.complete_once(
            job.job_id,
            post_deletion.backup_id,
        )
        return _complete_outcome(complete)

    async def _cancel_action_results_for_deleted_profile(self, profile_id: UUID) -> None:
        if self._action_results is None:
            return
        try:
            await self._action_results.cancel_available_for_deleted_profile(profile_id)
        except ManagedBackupReconciliationPending:
            raise
        except Exception as error:
            raise ManagedBackupReconciliationPending(
                "profile_deletion_action_result_reconciliation_pending"
            ) from error

    async def completed_self_delete_outcome_in_uow(
        self,
        uow: object,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionOutcome:
        self._require_authorized(command, auth)
        if (
            auth.grant_id is None
            or auth.subject_id != command.profile_id
            or command.binding.subject_id != command.profile_id
            or command.binding.resource_id != command.profile_id
        ):
            raise PermissionError("profile_deletion_completion_proof_required")
        job = await self._deletion_jobs.require_completed_in_uow(uow, command)
        if job.state != "complete":
            raise PermissionError("profile_deletion_completion_proof_required")
        return _complete_outcome(job)

    def _require_authorized(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> None:
        if type(command) is not ProfileDeletionCommand or type(auth) is not AuthContext:
            raise TypeError("profile deletion requires exact command and auth values")
        self._binding_verifier.require_exact(command.binding, auth.binding)
        self._binding_verifier.require_parts(
            command.binding,
            household_id=command.household_id,
            proposal_id=command.proposal_id,
            turn_id=command.binding.turn_id,
            idempotency_key=command.idempotency_key,
            action_name="profile.delete",
            resource_type="profile",
            resource_id=command.profile_id,
            parameter_commitment=command.binding.parameter_commitment,
            policy_version=command.binding.policy_version,
            session_id=command.binding.session_id,
            subject_id=auth.subject_id,
        )
        if self._parameter_verifier is not None:
            self._parameter_verifier.require(
                command.binding,
                action_name="profile.delete",
                resource_type="profile",
                resource_id=command.profile_id,
                actor_id=auth.subject_id,
                parameters=profile_delete_parameters(
                    profile_id=command.profile_id,
                    expected_version=command.expected_version,
                ),
            )

    def _require_privacy_open(self) -> None:
        if self._privacy_authority is not None:
            self._privacy_authority.require_open()


def profile_delete_parameters(
    *,
    profile_id: UUID,
    expected_version: int,
) -> dict[str, object]:
    return {
        "expected_version": expected_version,
        "subject_id": str(profile_id),
    }


def _complete_outcome(job: ProfileDeletionJob) -> ProfileDeletionOutcome:
    if job.state != "complete" or job.post_deletion_backup_id is None:
        raise PermissionError("profile_deletion_job_state_invalid")
    return ProfileDeletionOutcome(
        job_id=job.job_id,
        profile_id=job.profile_id,
        state="complete",
        post_deletion_backup_id=job.post_deletion_backup_id,
    )


def post_deletion_backup_id(job_id: UUID, profile_id: UUID) -> UUID:
    if type(job_id) is not UUID or type(profile_id) is not UUID:
        raise TypeError("post deletion backup ids must be exact UUIDs")
    return uuid5(_POST_DELETION_BACKUP_NAMESPACE, f"{job_id}:{profile_id}")


__all__ = [
    "BackupReconciliationResult",
    "ManagedBackupCatalog",
    "ManagedBackupReconciliationPending",
    "PostDeletionBackup",
    "PostDeletionBackupCreatorPort",
    "ProfileActionResultCleanupPort",
    "ProfileDeletionCommand",
    "ProfileDeletionJob",
    "ProfileDeletionOutcome",
    "ProfileDeletionService",
    "post_deletion_backup_id",
    "profile_delete_parameters",
]
