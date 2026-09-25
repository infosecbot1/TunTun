from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import ActionBinding, ProfileActionDraft, ValidatedActionProposal
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.data_lifecycle.deletion import (
    ManagedBackupCatalog,
    ManagedBackupReconciliationPending,
    ProfileDeletionCommand,
    ProfileDeletionJob,
    ProfileDeletionOutcome,
    ProfileDeletionService,
)
from tuntun_core.services.data_lifecycle.export import (
    LifecycleActionCommandMapper,
    profile_delete_parameters,
)

NOW = datetime(2026, 9, 5, 10, tzinfo=UTC)
PARAMETER_ROOT = b"P" * 32
PARAMETER_KEY_ID = "params-v1"


class _Sessions:
    def __init__(self, profile_id: UUID) -> None:
        self.active_by_profile: dict[UUID, tuple[UUID, ...]] = {profile_id: (uuid4(),)}
        self.revoke_count = 0

    async def revoke_subject(self, profile_id: UUID) -> None:
        self.revoke_count += 1
        self.active_by_profile[profile_id] = ()

    async def active(self, profile_id: UUID) -> tuple[UUID, ...]:
        return self.active_by_profile.get(profile_id, ())


class _ProfileData:
    def __init__(self, profile_id: UUID) -> None:
        self.profile_id = profile_id
        self.read_count = 0
        self.profile_rows = {profile_id}
        self.consent_rows = {profile_id}
        self.enrollment_rows = {profile_id}
        self.memory_rows = {profile_id}
        self.memory_revision_rows = {profile_id}
        self.embedding_rows = {profile_id}
        self.credential_rows = {profile_id}
        self.timer_rows = {profile_id}
        self.cache_rows = {profile_id}
        self.pseudonym_mapping_rows = {profile_id}
        self.wrapped_dek_handles = {profile_id}
        self.index_rows = {profile_id}

    async def destroy_profile_data(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        self.read_count += 1
        assert profile_id == self.profile_id
        assert expected_version == 3
        assert auth.subject_id is not None
        for store in (
            self.profile_rows,
            self.consent_rows,
            self.enrollment_rows,
            self.memory_rows,
            self.memory_revision_rows,
            self.embedding_rows,
            self.credential_rows,
            self.timer_rows,
            self.cache_rows,
            self.pseudonym_mapping_rows,
            self.wrapped_dek_handles,
            self.index_rows,
        ):
            store.discard(profile_id)
        return uuid4()

    def contains(self, profile_id: UUID) -> bool:
        return any(
            profile_id in store
            for store in (
                self.profile_rows,
                self.consent_rows,
                self.enrollment_rows,
                self.memory_rows,
                self.memory_revision_rows,
                self.embedding_rows,
                self.credential_rows,
                self.timer_rows,
                self.cache_rows,
                self.pseudonym_mapping_rows,
                self.wrapped_dek_handles,
                self.index_rows,
            )
        )


class _DeletionJobs:
    def __init__(self, profile_id: UUID, idempotency_key: UUID) -> None:
        self.job = ProfileDeletionJob(
            job_id=uuid4(),
            profile_id=profile_id,
            idempotency_key=idempotency_key,
            state="open",
        )

    async def begin_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionJob:
        del auth
        assert command.profile_id == self.job.profile_id
        assert command.idempotency_key == self.job.idempotency_key
        return self.job

    async def mark_backup_reconciliation_pending(
        self,
        job_id: UUID,
        tombstone_receipt_id: UUID,
    ) -> ProfileDeletionJob:
        assert job_id == self.job.job_id
        self.job = ProfileDeletionJob(
            job_id=self.job.job_id,
            profile_id=self.job.profile_id,
            idempotency_key=self.job.idempotency_key,
            state="backup_reconciliation_pending",
            tombstone_receipt_id=tombstone_receipt_id,
        )
        return self.job

    async def complete_once(
        self,
        job_id: UUID,
        post_deletion_backup_id: UUID,
    ) -> ProfileDeletionJob:
        assert job_id == self.job.job_id
        self.job = ProfileDeletionJob(
            job_id=self.job.job_id,
            profile_id=self.job.profile_id,
            idempotency_key=self.job.idempotency_key,
            state="complete",
            tombstone_receipt_id=self.job.tombstone_receipt_id,
            post_deletion_backup_id=post_deletion_backup_id,
        )
        return self.job

    async def pending_backup_reconciliation_jobs(self) -> tuple[ProfileDeletionJob, ...]:
        if self.job.state == "backup_reconciliation_pending":
            return (self.job,)
        return ()


class _DatabaseMaintenance:
    def __init__(self) -> None:
        self.checkpoints = 0

    async def checkpoint_truncate_wal(self) -> None:
        self.checkpoints += 1


def _commit(parameters: dict[str, object]):
    return commit_private(
        PARAMETER_ROOT,
        PARAMETER_KEY_ID,
        "action.parameters",
        canonical_mapping_bytes(parameters),
    )


def _binding(
    *,
    household_id: UUID,
    proposal_id: UUID,
    idempotency_key: UUID,
    profile_id: UUID,
    actor_id: UUID,
    parameters: dict[str, object],
) -> ActionBinding:
    return ActionBinding(
        household_id=household_id,
        proposal_id=proposal_id,
        turn_id=uuid4(),
        idempotency_key=idempotency_key,
        action_name="profile.delete",
        resource_type="profile",
        resource_id=profile_id,
        parameter_commitment=_commit(parameters),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=actor_id,
    )


def _profile_delete_proposal(profile_id: UUID) -> ValidatedActionProposal:
    household_id = uuid4()
    actor_id = uuid4()
    proposal_id = uuid4()
    idempotency_key = uuid4()
    parameters = profile_delete_parameters(profile_id=profile_id, expected_version=3)
    binding = _binding(
        household_id=household_id,
        proposal_id=proposal_id,
        idempotency_key=idempotency_key,
        profile_id=profile_id,
        actor_id=actor_id,
        parameters=parameters,
    )
    draft = ProfileActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="profile.delete",
        resource_type="profile",
        resource_id=profile_id,
        parameters_commitment=binding.parameter_commitment,
        uncertainty_micros=0,
        expires_at=NOW + timedelta(minutes=10),
        idempotency_key=idempotency_key,
        subject_id=profile_id,
        expected_version=3,
    )
    return ValidatedActionProposal(
        draft=draft,
        binding=binding,
        resource_scope=f"profile:{profile_id}",
        required_assurance="passkey_verified",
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


def _service(
    profile_id: UUID,
    idempotency_key: UUID,
    backups: ManagedBackupCatalog,
) -> tuple[ProfileDeletionService, _Sessions, _ProfileData, _DeletionJobs, _DatabaseMaintenance]:
    sessions = _Sessions(profile_id)
    data = _ProfileData(profile_id)
    jobs = _DeletionJobs(profile_id, idempotency_key)
    database = _DatabaseMaintenance()
    service = ProfileDeletionService(
        source_integrity=_CleanProfileSearchIntegrity(),
        sessions=sessions,
        profile_data=data,
        deletion_jobs=jobs,
        backups=backups,
        database=database,
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
    )
    return service, sessions, data, jobs, database


@pytest.mark.asyncio
async def test_backup_failure_leaves_reconcilable_tombstone_and_no_restore() -> None:
    profile_id = uuid4()
    proposal = _profile_delete_proposal(profile_id)
    command = LifecycleActionCommandMapper(
        ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    ).profile_delete(proposal.draft, proposal.binding)
    backups = ManagedBackupCatalog(profile_backup_ids={profile_id: (uuid4(), uuid4())})
    backups.fail_after_deleting_containing_backups()
    service, sessions, data, jobs, database = _service(
        profile_id,
        proposal.binding.idempotency_key,
        backups,
    )

    with pytest.raises(
        ManagedBackupReconciliationPending,
        match="managed_backup_reconciliation_pending",
    ):
        await service.delete(command, _auth(proposal.binding))

    assert await sessions.active(profile_id) == ()
    assert data.contains(profile_id) is False
    assert backups.contains_profile(profile_id) is False
    assert jobs.job.state == "backup_reconciliation_pending"
    assert jobs.job.tombstone_receipt_id is not None
    assert database.checkpoints == 0


@pytest.mark.asyncio
async def test_profile_operation_substitution_denies_before_profile_read() -> None:
    profile_id = uuid4()
    proposal = _profile_delete_proposal(profile_id)
    command = ProfileDeletionCommand(
        household_id=proposal.binding.household_id,
        proposal_id=proposal.binding.proposal_id,
        idempotency_key=proposal.binding.idempotency_key,
        profile_id=uuid4(),
        expected_version=3,
        binding=proposal.binding,
    )
    backups = ManagedBackupCatalog(profile_backup_ids={profile_id: ()})
    service, sessions, data, _jobs, database = _service(
        profile_id,
        proposal.binding.idempotency_key,
        backups,
    )

    with pytest.raises(PermissionError, match="action_binding_mismatch"):
        await service.delete(command, _auth(proposal.binding))

    assert data.read_count == 0
    assert sessions.revoke_count == 0
    assert database.checkpoints == 0


@pytest.mark.asyncio
async def test_backup_reconciliation_requires_persisted_tombstone_before_backup_delete() -> None:
    profile_id = uuid4()
    proposal = _profile_delete_proposal(profile_id)
    command = LifecycleActionCommandMapper(
        ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    ).profile_delete(proposal.draft, proposal.binding)
    backups = ManagedBackupCatalog(profile_backup_ids={profile_id: (uuid4(),)})
    service, _sessions, _data, jobs, database = _service(
        profile_id,
        proposal.binding.idempotency_key,
        backups,
    )
    jobs.job = ProfileDeletionJob(
        job_id=jobs.job.job_id,
        profile_id=jobs.job.profile_id,
        idempotency_key=jobs.job.idempotency_key,
        state="backup_reconciliation_pending",
        tombstone_receipt_id=None,
    )

    with pytest.raises(PermissionError, match="profile_deletion_tombstone_missing"):
        await service.delete(command, _auth(proposal.binding))

    assert backups.contains_profile(profile_id) is True
    assert database.checkpoints == 0


@pytest.mark.asyncio
async def test_completed_profile_deletion_clears_all_managed_private_stores() -> None:
    profile_id = uuid4()
    other_profile_id = uuid4()
    proposal = _profile_delete_proposal(profile_id)
    command = LifecycleActionCommandMapper(
        ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    ).profile_delete(proposal.draft, proposal.binding)
    backups = ManagedBackupCatalog(
        profile_backup_ids={
            profile_id: (uuid4(),),
            other_profile_id: (uuid4(),),
        }
    )
    service, sessions, data, jobs, database = _service(
        profile_id,
        proposal.binding.idempotency_key,
        backups,
    )

    outcome = await service.delete(command, _auth(proposal.binding))

    assert type(outcome) is ProfileDeletionOutcome
    assert outcome.state == "complete"
    assert await sessions.active(profile_id) == ()
    assert data.contains(profile_id) is False
    assert backups.contains_profile(profile_id) is False
    assert backups.contains_profile(other_profile_id) is True
    assert database.checkpoints == 1
    assert jobs.job.state == "complete"
    assert jobs.job.post_deletion_backup_id == outcome.post_deletion_backup_id


class _CleanProfileSearchIntegrity:
    async def require_profile_search_cleanup_complete(self, profile_id: UUID) -> None:
        assert type(profile_id) is UUID
