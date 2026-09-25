from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any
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
from tuntun_core.services.data_lifecycle.deletion import (
    BackupReconciliationResult,
    ManagedBackupReconciliationPending,
    PostDeletionBackup,
    ProfileDeletionCommand,
    ProfileDeletionJob,
    ProfileDeletionOutcome,
    ProfileDeletionService,
    profile_delete_parameters,
)

NOW = datetime(2026, 9, 23, 10, tzinfo=UTC)
PARAMETER_ROOT = b"P" * 32
PARAMETER_KEY_ID = "params-v1"

Event = tuple[Any, ...]


def _command(
    profile_id: UUID,
    household_id: UUID,
    idempotency_key: UUID,
) -> tuple[ProfileDeletionCommand, AuthContext]:
    proposal_id = uuid4()
    parameters = profile_delete_parameters(profile_id=profile_id, expected_version=3)
    binding = ActionBinding(
        household_id=household_id,
        proposal_id=proposal_id,
        turn_id=uuid4(),
        idempotency_key=idempotency_key,
        action_name="profile.delete",
        resource_type="profile",
        resource_id=profile_id,
        parameter_commitment=commit_private(
            PARAMETER_ROOT,
            PARAMETER_KEY_ID,
            "action.parameters",
            canonical_mapping_bytes(parameters),
        ),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=profile_id,
    )
    command = ProfileDeletionCommand(
        household_id=household_id,
        proposal_id=proposal_id,
        idempotency_key=idempotency_key,
        profile_id=profile_id,
        expected_version=3,
        binding=binding,
    )
    auth = AuthContext(
        grant_id=uuid4(),
        subject_id=profile_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=NOW,
    )
    return command, auth


class _SourceIntegrity:
    """Deterministic port fake; it does not model SQL graph ownership."""

    def __init__(
        self,
        events: list[Event],
        outcomes: tuple[str | None, ...] = (),
    ) -> None:
        self.events = events
        self.outcomes = list(outcomes)
        self.profile_ids: list[UUID] = []

    async def require_profile_search_cleanup_complete(self, profile_id: UUID) -> None:
        self.events.append(("source_integrity", profile_id))
        self.profile_ids.append(profile_id)
        outcome = self.outcomes.pop(0) if self.outcomes else None
        if outcome is not None:
            raise ManagedBackupReconciliationPending(outcome)


class _SuspendingSourceIntegrity:
    def __init__(self, events: list[Event]) -> None:
        self.events = events
        self.profile_ids: list[UUID] = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def require_profile_search_cleanup_complete(self, profile_id: UUID) -> None:
        self.events.append(("source_integrity", profile_id))
        self.profile_ids.append(profile_id)
        self.entered.set()
        await self.release.wait()


class _Sessions:
    def __init__(self, events: list[Event]) -> None:
        self.events = events

    async def revoke_subject(self, profile_id: UUID) -> None:
        self.events.append(("sessions", profile_id))


class _ActionResults:
    def __init__(self, events: list[Event]) -> None:
        self.events = events

    async def cancel_available_for_deleted_profile(self, profile_id: UUID) -> tuple[str, ...]:
        self.events.append(("action_results", profile_id))
        return ()


class _ProfileData:
    def __init__(self, events: list[Event], tombstone_receipt_id: UUID) -> None:
        self.events = events
        self.tombstone_receipt_id = tombstone_receipt_id

    async def destroy_profile_data(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        assert type(auth) is AuthContext
        self.events.append(("destroy", profile_id, expected_version))
        return self.tombstone_receipt_id


class _DeletionJobs:
    def __init__(self, events: list[Event], job: ProfileDeletionJob) -> None:
        self.events = events
        self.job = job

    async def begin_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionJob:
        assert type(command) is ProfileDeletionCommand
        assert type(auth) is AuthContext
        self.events.append(("job_lookup", command.profile_id, command.idempotency_key))
        return self.job

    async def require_completed_in_uow(
        self,
        uow: object,
        command: ProfileDeletionCommand,
    ) -> ProfileDeletionJob:
        del uow, command
        raise AssertionError("completion lookup is outside this boundary")

    async def mark_backup_reconciliation_pending(
        self,
        job_id: UUID,
        tombstone_receipt_id: UUID,
    ) -> ProfileDeletionJob:
        self.events.append(("mark_pending", job_id, tombstone_receipt_id))
        self.job = replace(
            self.job,
            state="backup_reconciliation_pending",
            tombstone_receipt_id=tombstone_receipt_id,
        )
        return self.job

    async def complete_once(
        self,
        job_id: UUID,
        post_deletion_backup_id: UUID,
    ) -> ProfileDeletionJob:
        self.events.append(("complete", job_id, post_deletion_backup_id))
        self.job = replace(
            self.job,
            state="complete",
            post_deletion_backup_id=post_deletion_backup_id,
        )
        return self.job

    async def pending_backup_reconciliation_jobs(self) -> tuple[ProfileDeletionJob, ...]:
        self.events.append(("pending_job_lookup",))
        if self.job.state == "backup_reconciliation_pending":
            return (self.job,)
        return ()


class _Backups:
    def __init__(self, events: list[Event], post_deletion_backup_id: UUID) -> None:
        self.events = events
        self.post_deletion_backup_id = post_deletion_backup_id

    async def delete_all_containing(self, profile_id: UUID) -> BackupReconciliationResult:
        self.events.append(("backups", profile_id))
        return BackupReconciliationResult(deleted_backup_ids=())

    async def create_verified_post_deletion_once(
        self,
        job_id: UUID,
        profile_id: UUID,
    ) -> PostDeletionBackup:
        self.events.append(("archive_adopt", job_id, profile_id))
        return PostDeletionBackup(
            job_id=job_id,
            profile_id=profile_id,
            backup_id=self.post_deletion_backup_id,
        )


class _PostDeletionBackups:
    def __init__(self, events: list[Event], backup_id: UUID) -> None:
        self.events = events
        self.backup_id = backup_id

    async def create_verified_post_deletion_backup(
        self,
        *,
        job_id: UUID,
        profile_id: UUID,
        household_id: UUID,
    ) -> PostDeletionBackup:
        self.events.append(("archive_create", job_id, profile_id, household_id))
        return PostDeletionBackup(
            job_id=job_id,
            profile_id=profile_id,
            backup_id=self.backup_id,
        )


class _Database:
    def __init__(self, events: list[Event]) -> None:
        self.events = events

    async def checkpoint_truncate_wal(self) -> None:
        self.events.append(("wal",))


@dataclass(slots=True)
class _Harness:
    service: ProfileDeletionService
    jobs: _DeletionJobs
    integrity: Any
    events: list[Event]
    profile_id: UUID
    household_id: UUID
    job_id: UUID
    idempotency_key: UUID
    tombstone_receipt_id: UUID
    post_deletion_backup_id: UUID
    command: ProfileDeletionCommand
    auth: AuthContext


def _service_dependencies(
    *,
    events: list[Event],
    jobs: _DeletionJobs,
    tombstone_receipt_id: UUID,
    post_deletion_backup_id: UUID,
) -> dict[str, object]:
    return {
        "sessions": _Sessions(events),
        "profile_data": _ProfileData(events, tombstone_receipt_id),
        "deletion_jobs": jobs,
        "backups": _Backups(events, post_deletion_backup_id),
        "database": _Database(events),
        "binding_verifier": ActionBindingVerifier(),
        "parameter_verifier": ActionParameterBindingVerifier(
            PARAMETER_ROOT,
            key_id=PARAMETER_KEY_ID,
        ),
        "post_deletion_backups": _PostDeletionBackups(events, post_deletion_backup_id),
        "action_results": _ActionResults(events),
    }


def _harness(
    *,
    state: str = "backup_reconciliation_pending",
    integrity: Any | None = None,
    integrity_outcomes: tuple[str | None, ...] = (),
) -> _Harness:
    events: list[Event] = []
    profile_id = uuid4()
    household_id = uuid4()
    job_id = uuid4()
    idempotency_key = uuid4()
    tombstone_receipt_id = uuid4()
    post_deletion_backup_id = uuid4()
    command, auth = _command(profile_id, household_id, idempotency_key)
    job = ProfileDeletionJob(
        job_id=job_id,
        profile_id=profile_id,
        idempotency_key=idempotency_key,
        state=state,  # type: ignore[arg-type]
        tombstone_receipt_id=(
            tombstone_receipt_id if state == "backup_reconciliation_pending" else None
        ),
        household_id=household_id,
    )
    jobs = _DeletionJobs(events, job)
    source_integrity = integrity or _SourceIntegrity(events, integrity_outcomes)
    dependencies = _service_dependencies(
        events=events,
        jobs=jobs,
        tombstone_receipt_id=tombstone_receipt_id,
        post_deletion_backup_id=post_deletion_backup_id,
    )
    service = ProfileDeletionService(
        **dependencies,
        source_integrity=source_integrity,
    )
    return _Harness(
        service=service,
        jobs=jobs,
        integrity=source_integrity,
        events=events,
        profile_id=profile_id,
        household_id=household_id,
        job_id=job_id,
        idempotency_key=idempotency_key,
        tombstone_receipt_id=tombstone_receipt_id,
        post_deletion_backup_id=post_deletion_backup_id,
        command=command,
        auth=auth,
    )


def _event_names(events: list[Event]) -> list[str]:
    return [str(event[0]) for event in events]


def _bare_dependencies() -> dict[str, object]:
    events: list[Event] = []
    profile_id, household_id, idempotency_key = uuid4(), uuid4(), uuid4()
    jobs = _DeletionJobs(
        events,
        ProfileDeletionJob(
            job_id=uuid4(),
            profile_id=profile_id,
            idempotency_key=idempotency_key,
            state="backup_reconciliation_pending",
            tombstone_receipt_id=uuid4(),
            household_id=household_id,
        ),
    )
    return _service_dependencies(
        events=events,
        jobs=jobs,
        tombstone_receipt_id=uuid4(),
        post_deletion_backup_id=uuid4(),
    )


def test_source_integrity_is_a_required_constructor_dependency() -> None:
    with pytest.raises(TypeError):
        ProfileDeletionService(**_bare_dependencies())


@pytest.mark.parametrize(
    "invalid",
    [
        object(),
        type("MissingIntegrityMethod", (), {})(),
        type(
            "NonCallableIntegrity",
            (),
            {"require_profile_search_cleanup_complete": None},
        )(),
    ],
)
def test_source_integrity_rejects_missing_or_noncallable_method(invalid: object) -> None:
    with pytest.raises(TypeError):
        ProfileDeletionService(**_bare_dependencies(), source_integrity=invalid)


def test_source_integrity_accepts_a_correctly_shaped_async_port() -> None:
    events: list[Event] = []
    integrity = _SourceIntegrity(events)

    service = ProfileDeletionService(
        **_bare_dependencies(),
        source_integrity=integrity,
    )

    assert type(service) is ProfileDeletionService


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "reason",
    [
        "profile_search_evidence_retained",
        "profile_search_receipt_orphan_unassignable",
        "profile_search_receipt_integrity",
        "profile_search_consumption_orphan_unassignable",
    ],
)
async def test_startup_pending_job_propagates_integrity_reason_before_effects(
    reason: str,
) -> None:
    harness = _harness(integrity_outcomes=(reason,))

    with pytest.raises(ManagedBackupReconciliationPending) as caught:
        await harness.service.reconcile_pending()

    assert caught.value.args == (reason,)
    assert harness.integrity.profile_ids == [harness.profile_id]
    assert harness.events == [
        ("pending_job_lookup",),
        ("source_integrity", harness.profile_id),
    ]
    assert harness.jobs.job.state == "backup_reconciliation_pending"
    assert harness.jobs.job.profile_id == harness.profile_id
    assert not {
        "sessions",
        "action_results",
        "backups",
        "wal",
        "archive_create",
        "archive_adopt",
        "destroy",
        "complete",
    }.intersection(_event_names(harness.events))


@pytest.mark.asyncio
async def test_authenticated_pending_replay_checks_integrity_before_downstream_effects() -> None:
    reason = "profile_search_evidence_retained"
    harness = _harness(integrity_outcomes=(reason,))

    with pytest.raises(ManagedBackupReconciliationPending) as caught:
        await harness.service.delete_or_resume(harness.command, harness.auth)

    assert caught.value.args == (reason,)
    assert harness.events == [
        ("job_lookup", harness.profile_id, harness.idempotency_key),
        ("source_integrity", harness.profile_id),
    ]
    assert harness.jobs.job.state == "backup_reconciliation_pending"
    assert "destroy" not in _event_names(harness.events)


@pytest.mark.asyncio
async def test_positive_startup_control_runs_guard_before_reconciliation_sequence() -> None:
    harness = _harness()

    outcomes = await harness.service.reconcile_pending()

    assert outcomes == (
        ProfileDeletionOutcome(
            job_id=harness.job_id,
            profile_id=harness.profile_id,
            state="complete",
            post_deletion_backup_id=harness.post_deletion_backup_id,
        ),
    )
    assert harness.events == [
        ("pending_job_lookup",),
        ("source_integrity", harness.profile_id),
        ("sessions", harness.profile_id),
        ("action_results", harness.profile_id),
        ("backups", harness.profile_id),
        ("wal",),
        ("archive_create", harness.job_id, harness.profile_id, harness.household_id),
        ("archive_adopt", harness.job_id, harness.profile_id),
        ("complete", harness.job_id, harness.post_deletion_backup_id),
    ]
    assert harness.jobs.job.state == "complete"


@pytest.mark.asyncio
async def test_fresh_authorized_delete_becomes_pending_before_guard_and_rechecks_on_retry() -> None:
    reason = "profile_search_receipt_integrity"
    harness = _harness(state="open", integrity_outcomes=(reason, None))

    with pytest.raises(ManagedBackupReconciliationPending) as caught:
        await harness.service.delete_or_resume(harness.command, harness.auth)

    assert caught.value.args == (reason,)
    assert harness.events == [
        ("job_lookup", harness.profile_id, harness.idempotency_key),
        ("sessions", harness.profile_id),
        ("destroy", harness.profile_id, 3),
        ("mark_pending", harness.job_id, harness.tombstone_receipt_id),
        ("source_integrity", harness.profile_id),
    ]
    assert harness.jobs.job.state == "backup_reconciliation_pending"
    assert not {
        "action_results",
        "backups",
        "wal",
        "archive_create",
        "archive_adopt",
        "complete",
    }.intersection(_event_names(harness.events))

    outcome = await harness.service.delete_or_resume(harness.command, harness.auth)

    assert outcome.state == "complete"
    assert _event_names(harness.events).count("destroy") == 1
    assert harness.integrity.profile_ids == [harness.profile_id, harness.profile_id]
    assert harness.events[5:] == [
        ("job_lookup", harness.profile_id, harness.idempotency_key),
        ("source_integrity", harness.profile_id),
        ("sessions", harness.profile_id),
        ("action_results", harness.profile_id),
        ("backups", harness.profile_id),
        ("wal",),
        ("archive_create", harness.job_id, harness.profile_id, harness.household_id),
        ("archive_adopt", harness.job_id, harness.profile_id),
        ("complete", harness.job_id, harness.post_deletion_backup_id),
    ]


@pytest.mark.asyncio
async def test_suspended_integrity_guard_blocks_every_downstream_effect_until_release() -> None:
    events: list[Event] = []
    integrity = _SuspendingSourceIntegrity(events)
    harness = _harness(integrity=integrity)
    integrity.events = harness.events

    reconciliation = asyncio.create_task(harness.service.reconcile_pending())
    guard_entry = asyncio.create_task(integrity.entered.wait())
    try:
        completed, _pending = await asyncio.wait(
            {reconciliation, guard_entry},
            timeout=1.0,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if not completed:
            raise AssertionError("integrity guard did not start before diagnostic timeout")
        if reconciliation in completed:
            await reconciliation
            if guard_entry not in completed:
                raise AssertionError("pending reconciliation completed without invoking guard")
        await guard_entry
        if reconciliation.done():
            await reconciliation
            raise AssertionError("pending reconciliation completed while guard was suspended")

        assert harness.events == [
            ("pending_job_lookup",),
            ("source_integrity", harness.profile_id),
        ]
        assert harness.jobs.job.state == "backup_reconciliation_pending"

        integrity.release.set()
        outcomes = await reconciliation

        assert outcomes[0].state == "complete"
        assert harness.events[2:] == [
            ("sessions", harness.profile_id),
            ("action_results", harness.profile_id),
            ("backups", harness.profile_id),
            ("wal",),
            ("archive_create", harness.job_id, harness.profile_id, harness.household_id),
            ("archive_adopt", harness.job_id, harness.profile_id),
            ("complete", harness.job_id, harness.post_deletion_backup_id),
        ]
    finally:
        integrity.release.set()
        for owned_task in (guard_entry, reconciliation):
            if not owned_task.done():
                owned_task.cancel()
        await asyncio.gather(guard_entry, reconciliation, return_exceptions=True)
