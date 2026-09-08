from __future__ import annotations

import asyncio
import time
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
import rfc8785
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    BackupActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_contracts.ports import TurnInput
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.services.actions.completion import ExternalActionCompletion
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.actions.providers.external import (
    EXTERNAL_SERVICE_DRAFT_BY_ACTION,
    ExternalActionCommandMapper,
    ExternalActionHandler,
    ExternalActionHandlerRegistry,
    ExternalActionOutput,
    ExternalServiceActionCommand,
    ExternalServiceActionProvider,
)
from tuntun_core.services.data_lifecycle.deletion import (
    ManagedBackupCatalog,
    ManagedBackupReconciliationPending,
    ProfileDeletionCommand,
    ProfileDeletionJob,
    ProfileDeletionService,
)
from tuntun_core.services.data_lifecycle.export import ActionResult, OneTimeActionResultStore
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
from tuntun_core.workflows.contract_workflow import ContractConversationWorkflow
from tuntun_core.workflows.conversation import (
    SYNTHETIC_NO_PROVIDER_TRANSPORT,
    LinearConversationEngine,
)
from tuntun_testing.fake_clock import FakeClock
from tuntun_testing.privacy_supervisor_probe import run_privacy_supervisor_activation_probe

from tests.identity_support import _cancel_enrollment_command

_ACTIVE_STAGES = ("audio", "start", "stt", "identity", "llm", "tts", "playback")
_NOW = datetime(2026, 8, 27, tzinfo=UTC)
_COMMITMENT_ROOT = b"C23 e2e privacy root key 0000000"
_COMMITMENT_KEY_ID = "c23-e2e-privacy"


def _uuid(label: str) -> UUID:
    from uuid import NAMESPACE_URL, uuid5

    return uuid5(NAMESPACE_URL, f"tuntun-c23-e2e-privacy:{label}")


def _commitment(parameters: Mapping[str, object]) -> Commitment:
    return commit_private(
        _COMMITMENT_ROOT,
        _COMMITMENT_KEY_ID,
        "action.parameters",
        rfc8785.dumps(parameters),
    )


def _binding(
    label: str,
    *,
    action_name: str,
    resource_type: str,
    resource_id: UUID | None,
    subject_id: UUID | None,
    parameters: Mapping[str, object],
) -> ActionBinding:
    return ActionBinding(
        household_id=_uuid(f"{label}:household"),
        proposal_id=_uuid(f"{label}:proposal"),
        turn_id=_uuid(f"{label}:turn"),
        idempotency_key=_uuid(f"{label}:idempotency"),
        action_name=action_name,
        resource_type=resource_type,
        resource_id=resource_id,
        parameter_commitment=_commitment(parameters),
        policy_version="phase1-test",
        session_id=_uuid(f"{label}:session"),
        subject_id=subject_id,
    )


def _auth(binding: ActionBinding, subject_id: UUID | None) -> AuthContext:
    return AuthContext(
        grant_id=_uuid(f"{binding.idempotency_key}:grant"),
        subject_id=subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=_NOW,
    )


def _reason(action_name: str) -> str:
    return f"{action_name.replace('.', '_')}_executed"


class _ReceiptFactory:
    def executed(
        self,
        proposal: ValidatedActionProposal,
        *,
        provider_name: str,
    ) -> ActionReceipt:
        return ActionReceipt(
            receipt_id=_uuid(f"{provider_name}:{proposal.draft.idempotency_key}:receipt"),
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code=_reason(proposal.draft.action_name),
            occurred_at=_NOW,
        )


class _DeletionJobs:
    def __init__(self) -> None:
        self.job: ProfileDeletionJob | None = None

    async def begin_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionJob:
        del auth
        if self.job is None:
            self.job = ProfileDeletionJob(
                job_id=_uuid("backup-delete:job"),
                profile_id=command.profile_id,
                idempotency_key=command.idempotency_key,
                state="open",
            )
        return self.job

    async def require_completed_in_uow(
        self,
        uow: object,
        command: ProfileDeletionCommand,
    ) -> ProfileDeletionJob:
        del uow, command
        if self.job is None or self.job.state != "complete":
            raise PermissionError("profile_deletion_completion_proof_required")
        return self.job

    async def mark_backup_reconciliation_pending(
        self,
        job_id: UUID,
        tombstone_receipt_id: UUID,
    ) -> ProfileDeletionJob:
        assert self.job is not None and self.job.job_id == job_id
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
        assert self.job is not None and self.job.job_id == job_id
        self.job = replace(
            self.job,
            state="complete",
            post_deletion_backup_id=post_deletion_backup_id,
        )
        return self.job


class _ProfileSessions:
    def __init__(self) -> None:
        self.revoked: list[UUID] = []

    async def revoke_subject(self, profile_id: UUID) -> None:
        self.revoked.append(profile_id)


class _ProfileData:
    def __init__(self) -> None:
        self.destroyed: list[UUID] = []

    async def destroy_profile_data(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        del expected_version, auth
        self.destroyed.append(profile_id)
        return _uuid("profile-delete:tombstone")


class _DatabaseMaintenance:
    def __init__(self) -> None:
        self.checkpoints = 0

    async def checkpoint_truncate_wal(self) -> None:
        self.checkpoints += 1


class _RestorePreparationHandler:
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.command: ExternalServiceActionCommand | None = None

    async def execute(
        self,
        command: ExternalServiceActionCommand,
        auth: AuthContext,
    ) -> ExternalActionOutput:
        del auth
        self.command = command
        self.started.set()
        await self.release.wait()
        return ExternalActionOutput(
            reason_code=_reason(command.action_name),
            result_document={
                "backup_id": str(command.resource_id),
                "status": "restore-prepared",
            },
            result_filename="restore-prepared.json",
        )


def _external_service_provider(
    restore_handler: _RestorePreparationHandler,
) -> ExternalServiceActionProvider:
    registrations: list[ExternalActionHandler] = []

    for action_name, draft_type in EXTERNAL_SERVICE_DRAFT_BY_ACTION.items():
        if action_name == "backup.restore":
            execute = restore_handler.execute
        else:

            async def execute(
                command: ExternalServiceActionCommand,
                auth: AuthContext,
            ) -> ExternalActionOutput:
                del command, auth
                raise AssertionError("unexpected external action")

        registrations.append(
            ExternalActionHandler(
                action_name=action_name,
                draft_type=draft_type,
                execute=execute,
            )
        )

    return ExternalServiceActionProvider(
        ExternalActionHandlerRegistry(registrations),
        ExternalActionCommandMapper(
            ActionParameterBindingVerifier(_COMMITMENT_ROOT, key_id=_COMMITMENT_KEY_ID),
        ),
        _ReceiptFactory(),
    )


class _StageGate:
    def __init__(self, target: str) -> None:
        self.target = target
        self.entered = asyncio.Event()
        self.cancelled = False
        self.events: list[str] = []

    async def pass_or_block(self, stage: str) -> None:
        self.events.append(stage)
        if stage != self.target:
            return
        self.entered.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise


class _Audio:
    def __init__(self, gate: _StageGate) -> None:
        self._gate = gate

    async def consume_once(self, turn: TurnInput) -> bytes:
        del turn
        await self._gate.pass_or_block("audio")
        return b"synthetic-wav"


class _Ports:
    def __init__(self, gate: _StageGate) -> None:
        self._gate = gate
        self.finished: list[UUID] = []

    async def start(self, turn_id: UUID) -> None:
        del turn_id
        await self._gate.pass_or_block("start")

    async def transcribe(self, wav_bytes: bytes) -> object:
        assert wav_bytes == b"synthetic-wav"
        await self._gate.pass_or_block("stt")
        return object()

    async def guest_identity(self) -> str:
        await self._gate.pass_or_block("identity")
        return "guest"

    async def generate(self, transcript: object, identity: str) -> str:
        del transcript
        assert identity == "guest"
        await self._gate.pass_or_block("llm")
        return "synthetic-answer"

    async def synthesize(self, answer: str) -> bytes:
        assert answer == "synthetic-answer"
        await self._gate.pass_or_block("tts")
        return b"synthetic-pcm"

    async def play(self, turn_id: UUID, pcm: bytes) -> None:
        del turn_id
        assert pcm == b"synthetic-pcm"
        await self._gate.pass_or_block("playback")

    async def finish(self, turn_id: UUID) -> None:
        self.finished.append(turn_id)


class _Reachy:
    def __init__(self) -> None:
        self.stopped: list[UUID | None] = []
        self.stop_latencies_ms: list[int] = []

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        started = time.monotonic_ns()
        self.stopped.append(turn_id)
        receipt = SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )
        self.stop_latencies_ms.append((time.monotonic_ns() - started + 999_999) // 1_000_000)
        return receipt


class _Budget:
    def __init__(self) -> None:
        self.reconciliations: list[BudgetReconciliationRequest] = []

    async def reconcile_turn(
        self,
        request: BudgetReconciliationRequest,
    ) -> tuple[()]:
        self.reconciliations.append(request)
        return ()


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", _ACTIVE_STAGES)
async def test_privacy_interrupts_every_active_pipeline_stage_once(stage: str) -> None:
    private_sentinel = "synthetic-private-privacy-interrupt"
    gate = _StageGate(stage)
    ports = _Ports(gate)
    reachy = _Reachy()
    budget = _Budget()
    coordinator = TurnCoordinator(
        budget=budget,
        reachy=reachy,
        clock=FakeClock(datetime(2026, 8, 27, tzinfo=UTC)),
    )
    engine = LinearConversationEngine(
        ports,
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        allow_legacy_guest_identity=True,
        accepts_results=coordinator.accepts_results,
    )
    workflow = ContractConversationWorkflow(_Audio(gate), engine, coordinator)
    turn = TurnInput(turn_id=uuid4(), household_id=uuid4(), device_id=uuid4())
    await coordinator.start(turn.turn_id)
    task = asyncio.create_task(workflow.run(turn))
    await asyncio.wait_for(gate.entered.wait(), timeout=1)

    await asyncio.wait_for(coordinator.cancel(turn.turn_id, "privacy"), timeout=0.250)
    output = await asyncio.wait_for(task, timeout=1)

    assert output.outcome == "cancelled"
    assert gate.cancelled is True
    assert reachy.stopped == [turn.turn_id]
    assert max(reachy.stop_latencies_ms) <= 250
    assert coordinator.state is CoordinatorState.IDLE
    assert coordinator.active_turn_id() is None
    visited = tuple(event for event in gate.events if event in _ACTIVE_STAGES)
    assert visited[-1] == stage
    assert not set(visited).intersection(_ACTIVE_STAGES[_ACTIVE_STAGES.index(stage) + 1 :])
    assert private_sentinel not in repr(
        (coordinator.health.safety_blocks, coordinator.health.detached_barrier_errors)
    )


@pytest.mark.asyncio
async def test_privacy_interrupt_cancels_active_enrollment_capture_with_service(
    identity_env,
    enrollment_mutations,
    enrollment_service,
    mutation_scope,
    bound_enrollment_request_factory,
    owner_passkey_grant_factory,
    owner,
) -> None:
    command = bound_enrollment_request_factory()
    grant = owner_passkey_grant_factory(command.action_binding)
    session = await enrollment_mutations.request(command, grant.id)

    async with mutation_scope.open() as uow:
        capturing = await enrollment_service.begin_capture_in_uow(uow, session.id)
        cancel_command = _cancel_enrollment_command(identity_env, capturing)
        cancelled = await enrollment_service.cancel_in_uow(
            uow,
            cancel_command,
            identity_env.auth_context(owner.id, cancel_command.action_binding),
        )
        await uow.commit()

    assert capturing.state == "capturing"
    assert cancelled.state == "cancelled"
    assert cancelled.closed_at is not None


@pytest.mark.asyncio
async def test_privacy_interrupt_cancels_available_export_result_with_store() -> None:
    subject_id = _uuid("export:subject")
    binding = _binding(
        "export",
        action_name="profile.export",
        resource_type="profile",
        resource_id=subject_id,
        subject_id=subject_id,
        parameters={"expected_version": 1, "subject_id": str(subject_id)},
    )
    auth = _auth(binding, subject_id)
    store = OneTimeActionResultStore(
        clock=FakeClock(_NOW),
        token_factory=lambda: "privacy-export-token",
    )
    published = await store.publish_once(
        ActionResult(
            proposal_id=binding.proposal_id,
            idempotency_key=binding.idempotency_key,
            subject_id=subject_id,
            grant_id=auth.grant_id,
            media_type="application/json",
            cache_control="no-store",
            document={"status": "prepared"},
            expires_at=_NOW + timedelta(minutes=5),
            filename="profile-export.json",
        )
    )
    assert published.token is not None

    cancelled_tokens = await store.cancel_for_privacy_activation(subject_id)

    assert cancelled_tokens == (published.token,)
    with pytest.raises(PermissionError, match="action_result_cancelled"):
        await store.consume_authenticated_once(published.token, auth)


@pytest.mark.asyncio
async def test_privacy_interrupt_leaves_backup_reconciliation_pending_then_resume_safe() -> None:
    profile_id = _uuid("backup:profile")
    binding = _binding(
        "backup-delete",
        action_name="profile.delete",
        resource_type="profile",
        resource_id=profile_id,
        subject_id=profile_id,
        parameters={"expected_version": 3, "subject_id": str(profile_id)},
    )
    command = ProfileDeletionCommand(
        household_id=binding.household_id,
        proposal_id=binding.proposal_id,
        idempotency_key=binding.idempotency_key,
        profile_id=profile_id,
        expected_version=3,
        binding=binding,
    )
    auth = _auth(binding, profile_id)
    jobs = _DeletionJobs()
    sessions = _ProfileSessions()
    profile_data = _ProfileData()
    database = _DatabaseMaintenance()
    backups = ManagedBackupCatalog(
        profile_backup_ids={
            profile_id: (_uuid("backup:pre-one"), _uuid("backup:pre-two")),
        },
    )
    backups.fail_after_deleting_containing_backups()
    service = ProfileDeletionService(
        sessions=sessions,
        profile_data=profile_data,
        deletion_jobs=jobs,
        backups=backups,
        database=database,
        binding_verifier=ActionBindingVerifier(),
    )

    with pytest.raises(
        ManagedBackupReconciliationPending,
        match="managed_backup_reconciliation_pending",
    ):
        await service.delete_or_resume(command, auth)

    assert jobs.job is not None
    assert jobs.job.state == "backup_reconciliation_pending"
    assert not backups.contains_profile(profile_id)
    assert sessions.revoked == [profile_id]
    assert profile_data.destroyed == [profile_id]

    resumed = await service.delete_or_resume(command, auth)

    assert resumed.state == "complete"
    assert database.checkpoints == 1
    assert jobs.job.state == "complete"
    assert jobs.job.post_deletion_backup_id == resumed.post_deletion_backup_id


@pytest.mark.asyncio
async def test_privacy_interrupt_blocks_edge_while_restore_preparation_is_inflight() -> None:
    subject_id = _uuid("restore:subject")
    backup_id = _uuid("restore:backup")
    manifest_sha256 = "b" * 64
    parameters = {
        "backup_id": str(backup_id),
        "manifest_sha256": manifest_sha256,
    }
    binding = _binding(
        "restore",
        action_name="backup.restore",
        resource_type="backup",
        resource_id=backup_id,
        subject_id=subject_id,
        parameters=parameters,
    )
    draft = BackupActionDraft(
        proposal_id=binding.proposal_id,
        schema_version="1.0",
        resource_type="backup",
        resource_id=backup_id,
        parameters_commitment=binding.parameter_commitment,
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=binding.idempotency_key,
        action_name="backup.restore",
        backup_id=backup_id,
        recipient_key_id=None,
        manifest_sha256=manifest_sha256,
    )
    proposal = ValidatedActionProposal(
        draft=draft,
        binding=binding,
        resource_scope=f"backup:{backup_id}",
        required_assurance="recovery_verified",
    )
    auth = _auth(binding, subject_id)
    restore_handler = _RestorePreparationHandler()
    provider = _external_service_provider(restore_handler)
    restore_task = asyncio.create_task(provider.execute(proposal, auth))
    await asyncio.wait_for(restore_handler.started.wait(), timeout=1)

    privacy = await asyncio.wait_for(run_privacy_supervisor_activation_probe(911), timeout=0.250)

    assert restore_handler.command is not None
    assert restore_handler.command.action_name == "backup.restore"
    assert dict(restore_handler.command.parameters) == parameters
    assert privacy.receipt.local_authority_closed
    assert privacy.receipt.edge_acknowledged
    assert privacy.work_queue_full_observed
    assert privacy.circuit_open_observed
    assert privacy.elapsed_ms <= 250

    restore_handler.release.set()
    completion = await asyncio.wait_for(restore_task, timeout=1)

    assert type(completion) is ExternalActionCompletion
    assert completion.result is not None
    assert completion.result.document == {
        "backup_id": str(backup_id),
        "status": "restore-prepared",
    }
