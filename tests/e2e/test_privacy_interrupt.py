from __future__ import annotations

import asyncio
import os
import threading
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
import rfc8785
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    BackupActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_contracts.ports import TurnInput
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    SqlDatabaseMaintenance,
    SqlManagedBackupCatalog,
    SqlOneTimeActionResultStore,
    SqlProfileDeletionJobRepository,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
    PrivacyPostResponseJobRepository,
)
from tuntun_core.domain.offline import OfflineMatch
from tuntun_core.offline.actions import OfflinePreemptivePrivacyService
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
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupIdentity,
    BackupKeyBundle,
    BackupReader,
    BackupRecipient,
    BackupWriter,
)
from tuntun_core.services.data_lifecycle.deletion import (
    ManagedBackupReconciliationPending,
    ProfileDeletionCommand,
    ProfileDeletionService,
)
from tuntun_core.services.data_lifecycle.export import ActionResult
from tuntun_core.services.identity.enrollment import EnrollmentService
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.component_ack_adapters import DiscardingPrivacyAckAdapter
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyAckName,
    PrivacyComponentAckPort,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    PrivacyComponentReconciler,
    ReachyPrivacyAckAdapter,
)
from tuntun_core.services.privacy.finish_registry import PrivacyFinishRegistry
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyEffectName,
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobDraft,
)
from tuntun_core.services.privacy.supervisor import (
    CancellationSafePrivacyActivationLock,
    PrivacySupervisor,
)
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
from tuntun_core.workers.privacy_post_response_worker import (
    PrivacyPostResponseWorker,
    PrivacyRecoveryReceiptFactory,
)
from tuntun_core.workflows.contract_workflow import ContractConversationWorkflow
from tuntun_core.workflows.conversation import (
    SYNTHETIC_NO_PROVIDER_TRANSPORT,
    LinearConversationEngine,
)
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures.privacy_worker_boundary import WorkerOnlyPrivacyBoundary
from tests.identity_support import FakeEnrollmentActionOwnership, _cancel_enrollment_command

_ACTIVE_STAGES = ("audio", "start", "stt", "identity", "llm", "tts", "playback")
_NOW = datetime(2026, 8, 27, tzinfo=UTC)
_COMMITMENT_ROOT = b"C23 e2e privacy root key 0000000"
_COMMITMENT_KEY_ID = "c23-e2e-privacy"
_SQLCIPHER_KEY = bytes(range(32))


@dataclass(frozen=True, slots=True)
class _SqlcipherE2EDatabase:
    path: Path
    key: bytes
    engine: Engine


@pytest.fixture
def e2e_sqlcipher_database(tmp_path: Path) -> Iterator[_SqlcipherE2EDatabase]:
    private_root = Path(os.path.realpath(tmp_path)) / "private"
    private_root.mkdir(mode=0o700)
    private_root.chmod(0o700)
    path = private_root / "privacy-e2e.db"
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = _SQLCIPHER_KEY
    command.upgrade(config, "head")
    database = _SqlcipherE2EDatabase(
        path, _SQLCIPHER_KEY, create_sqlcipher_engine(path, _SQLCIPHER_KEY)
    )
    try:
        yield database
    finally:
        database.engine.dispose()
        for candidate in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
            candidate.unlink(missing_ok=True)


def _uuid(label: str) -> UUID:
    from uuid import NAMESPACE_URL, uuid5

    return uuid5(NAMESPACE_URL, f"tuntun-c23-e2e-privacy:{label}")


def _open_privacy_authority(label: str) -> PrivacyAuthorityStore:
    authority = PrivacyAuthorityStore(
        process_epoch=_uuid(f"{label}:authority:{uuid4()}"),
        initial_generation=1,
    )
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    return authority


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


def _seed_live_subject(
    database: _SqlcipherE2EDatabase,
    *,
    household_id: UUID,
    subject_id: UUID,
) -> None:
    from tuntun_core.services.storage_time import utc_storage

    now_text = utc_storage(_NOW)
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT OR IGNORE INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"privacy-e2e-household", "Asia/Singapore", now_text),
        )
        connection.exec_driver_sql(
            "INSERT OR IGNORE INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                None,
                0,
                "adult",
                b"privacy-e2e-profile-label-ciphertext-has-enough-bytes",
                None,
                b"[]",
                1,
                1,
                1,
                None,
                now_text,
                now_text,
            ),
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
        from tuntun_core.adapters.sqlcipher.data_lifecycle import _profile_deletion_tombstone_id

        del expected_version
        self.destroyed.append(profile_id)
        return _profile_deletion_tombstone_id(profile_id, auth.binding.idempotency_key)


class _RestorePreparationHandler:
    def __init__(
        self,
        *,
        archive_path: Path,
        identity: BackupIdentity,
        quarantine_dir: Path,
    ) -> None:
        self._archive_path = archive_path
        self._identity = identity
        self._quarantine_dir = quarantine_dir
        self._release = threading.Event()
        self.started = asyncio.Event()
        self.command: ExternalServiceActionCommand | None = None
        self.verified_plaintext_bytes: int | None = None

    def release(self) -> None:
        self._release.set()

    async def execute(
        self,
        command: ExternalServiceActionCommand,
        auth: AuthContext,
    ) -> ExternalActionOutput:
        del auth
        if command.action_name != "backup.restore":
            raise AssertionError("restore handler received the wrong action")
        self.command = command
        loop = asyncio.get_running_loop()

        def before_publish(context: object) -> None:
            del context
            loop.call_soon_threadsafe(self.started.set)
            if not self._release.wait(timeout=5):
                raise TimeoutError("restore_preparation_release_timeout")

        verified = await asyncio.to_thread(
            BackupReader(self._quarantine_dir, before_publish=before_publish).verify,
            self._archive_path,
            self._identity,
        )
        manifest_sha256 = str(command.parameters["manifest_sha256"])
        if verified.manifest.manifest_sha256 != manifest_sha256:
            raise PermissionError("restore_manifest_mismatch")
        self.verified_plaintext_bytes = verified.plaintext_bytes
        return ExternalActionOutput(
            reason_code=_reason(command.action_name),
            result_document={
                "backup_id": str(command.resource_id),
                "manifest_sha256": verified.manifest.manifest_sha256,
                "plaintext_bytes": verified.plaintext_bytes,
            },
            result_filename="restore-prepared.json",
        )


def _external_service_provider(
    restore_handler: _RestorePreparationHandler,
    *,
    privacy_authority: PrivacyAuthorityStore | None = None,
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
        privacy_authority=privacy_authority,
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


class _PrivacyDiscardTarget:
    def __init__(self) -> None:
        self.discarded: list[UUID] = []

    def discard(self, turn_id: UUID) -> None:
        self.discarded.append(turn_id)


class _PrivacyEffectPort:
    def __init__(self, effect_name: PrivacyEffectName) -> None:
        self._effect_name = effect_name

    async def reconcile_open_once(
        self,
        job: object,
        *,
        idempotency_key: str,
        scope: object,
    ) -> PrivacyPostResponseEffectReceipt:
        del scope
        return self._receipt(job, idempotency_key=idempotency_key)

    async def reconcile_all_open_once(
        self,
        *,
        authority_generation: int,
        idempotency_key: str,
        scope: object,
    ) -> PrivacyPostResponseEffectReceipt:
        del scope
        return PrivacyPostResponseEffectReceipt(
            job_id=_uuid(f"global:{authority_generation}:{self._effect_name}"),
            effect_name=self._effect_name,
            authority_generation=authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=_uuid(
                f"global:{authority_generation}:{self._effect_name}:receipt"
            ),
        )

    async def append_privacy_once(
        self,
        job: object,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        return self._receipt(job, idempotency_key=idempotency_key)

    def _receipt(self, job: object, *, idempotency_key: str) -> PrivacyPostResponseEffectReceipt:
        job_id = getattr(job, "job_id", None)
        authority_generation = getattr(job, "authority_generation", None)
        if type(job_id) is not UUID or type(authority_generation) is not int:
            raise TypeError("privacy job contract mismatch")
        return PrivacyPostResponseEffectReceipt(
            job_id=job_id,
            effect_name=self._effect_name,
            authority_generation=authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=_uuid(f"{job_id}:{self._effect_name}:receipt"),
        )


def _component_receipt(
    request: PrivacyComponentAckRequest,
    *,
    label: str,
) -> PrivacyComponentAckReceipt:
    safety = None
    if request.component_code == "reachy":
        safety = SafetyReceipt(
            turn_id=request.turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )
    return PrivacyComponentAckReceipt(
        job_id=request.job_id,
        component_code=request.component_code,
        authority_generation=request.authority_generation,
        idempotency_key=request.idempotency_key,
        downstream_receipt_id=_uuid(f"{label}:{request.job_id}:{request.component_code}:receipt"),
        reachy_safety_receipt=safety,
    )


def _privacy_job_draft(label: str) -> PrivacyPostResponseJobDraft:
    return PrivacyPostResponseJobDraft(
        job_id=_uuid(f"{label}:privacy-job"),
        activation_receipt_id=_uuid(f"{label}:privacy-receipt"),
        authority_generation=1,
        activation=PrivacyActivation(source="edge_keyword", turn_id=_uuid(f"{label}:turn")),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=ACK_NAMES,
        recovery_state="global_sweep_required",
        created_at=_NOW,
    )


class _SlowPrivacyAckPort:
    def __init__(self, component_code: PrivacyAckName, *, delay_seconds: float = 0.35) -> None:
        self._component_code = component_code
        self._delay_seconds = delay_seconds
        self.started = asyncio.Event()

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        if request.component_code != self._component_code:
            raise AssertionError("privacy ack component mismatch")
        self.started.set()
        await asyncio.sleep(self._delay_seconds)
        return _component_receipt(request, label="slow-ack")


class _SqlOutputCancellationAckPort:
    def __init__(self, store: SqlOneTimeActionResultStore, subject_id: UUID) -> None:
        self._store = store
        self._subject_id = subject_id
        self.requests: list[PrivacyComponentAckRequest] = []
        self.cancelled_tokens: tuple[str, ...] = ()

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        if request.component_code != "outputs":
            raise AssertionError("privacy ack component mismatch")
        self.requests.append(request)
        self.cancelled_tokens = await self._store.cancel_for_privacy_activation(self._subject_id)
        return _component_receipt(request, label="outputs-cancel")


class _EnrollmentCancellationAckPort:
    def __init__(
        self,
        *,
        identity_env: object,
        enrollment_service: EnrollmentService,
        captured_session: Any,
        owner_id: UUID,
    ) -> None:
        self._identity_env = identity_env
        self._enrollment_service = enrollment_service
        self._captured_session = captured_session
        self._owner_id = owner_id
        self.requests: list[PrivacyComponentAckRequest] = []
        self.cancelled_state: str | None = None

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        if request.component_code != "identity_buffers":
            raise AssertionError("privacy ack component mismatch")
        self.requests.append(request)
        scope = self._identity_env.scope
        async with scope.open() as uow:
            cancel_command = _cancel_enrollment_command(self._identity_env, self._captured_session)
            cancelled = await self._enrollment_service.cancel_in_uow(
                uow,
                cancel_command,
                self._identity_env.auth_context(self._owner_id, cancel_command.action_binding),
            )
            await uow.commit()
        self.cancelled_state = cancelled.state
        return _component_receipt(request, label="identity-cancel")


class _SqlPrivacySupervisorHarness:
    def __init__(
        self,
        database: _SqlcipherE2EDatabase,
        *,
        authority: PrivacyAuthorityStore | None = None,
        overrides: Mapping[PrivacyAckName, PrivacyComponentAckPort] | None = None,
        saturated: bool = False,
        slow_components: tuple[PrivacyAckName, ...] = (),
    ) -> None:
        self.database = database
        self.factory = AsyncUnitOfWorkFactory(database.engine)
        self.clock = FakeClock(_NOW)
        self.authority = authority or _open_privacy_authority("privacy-supervisor")
        ports: dict[PrivacyAckName, PrivacyComponentAckPort] = {
            "reachy": ReachyPrivacyAckAdapter(_Reachy()),
        }
        ports.update(
            {
                name: DiscardingPrivacyAckAdapter(name, _PrivacyDiscardTarget())
                for name in ACK_NAMES
                if name != "reachy"
            }
        )
        self.slow_ports = {name: _SlowPrivacyAckPort(name) for name in slow_components}
        ports.update(self.slow_ports)
        if overrides is not None:
            ports.update(overrides)
        components = PrivacyComponentReconciler(ports)
        self.repository = PrivacyPostResponseJobRepository(self.factory)
        self.worker = PrivacyPostResponseWorker(
            repository=self.repository,
            components=components,
            transport=_PrivacyEffectPort("transport"),
            budget=_PrivacyEffectPort("budget"),
            audit=_PrivacyEffectPort("audit"),
            receipt_factory=PrivacyRecoveryReceiptFactory(),
            clock=self.clock,
            reconciliation_boundary=WorkerOnlyPrivacyBoundary(self.authority),
            authority=self.authority,
            capacity=1 if saturated else 128,
        )
        if saturated and not self.worker.offer_draft_nowait(_privacy_job_draft("saturated")):
            raise AssertionError("privacy worker saturation prefill failed")
        self.supervisor = PrivacySupervisor(
            authority=self.authority,
            finish_registry=PrivacyFinishRegistry(),
            post_response=self.worker,
            components=components,
            activation_lock=CancellationSafePrivacyActivationLock(),
        )

    async def activate_edge_privacy(
        self,
        *,
        label: str,
        turn_id: UUID,
        subject_id: UUID | None,
    ) -> Any:
        return await OfflinePreemptivePrivacyService(privacy_supervisor=self.supervisor).execute(
            OfflineMatch(intent="privacy_on", confidence_micros=1_000_000),
            _privacy_action_context(label, turn_id=turn_id, subject_id=subject_id),
        )

    async def persist_accepted_drafts(self) -> None:
        await self.worker.persist_accepted_drafts()

    def activation_job_count(self, receipt_id: UUID) -> int:
        with self.database.engine.connect() as connection:
            return int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM privacy_post_response_jobs WHERE activation_receipt_id=?",
                    (str(receipt_id),),
                ).scalar_one()
            )

    def action_result_state(self, proposal_id: UUID) -> str:
        with self.database.engine.connect() as connection:
            state = connection.exec_driver_sql(
                "SELECT state FROM lifecycle_action_results WHERE proposal_id=?",
                (str(proposal_id),),
            ).scalar_one()
        return str(state)

    def deletion_state(self, command: ProfileDeletionCommand) -> str:
        with self.database.engine.connect() as connection:
            state = connection.exec_driver_sql(
                "SELECT state FROM idempotency_receipts "
                "WHERE operation='profile.delete' AND scope=? AND idempotency_key=?",
                (f"profile:{command.profile_id}", str(command.idempotency_key)),
            ).scalar_one()
        return str(state)

    async def close(self) -> None:
        await asyncio.sleep(0)
        await self.factory.aclose()


def _enrollment_service_with_privacy(
    identity_env: object,
    authority: PrivacyAuthorityStore,
) -> EnrollmentService:
    return EnrollmentService(
        identity_env.uow_factory,
        identity_env.scope,
        identity_env.consent_service,
        identity_env.parameter_verifier,
        identity_env.binding_verifier,
        identity_env.audit,
        identity_env.clock,
        FakeEnrollmentActionOwnership(),
        lockout_family=identity_env.lockout_family,
        privacy_authority=authority,
    )


def _privacy_action_context(
    label: str,
    *,
    turn_id: UUID,
    subject_id: UUID | None,
) -> object:
    return SimpleNamespace(
        proposal_context=ProposalContext(
            household_id=_uuid(f"{label}:privacy-household"),
            subject_id=subject_id,
            actor_subject_id=subject_id,
            session_id=_uuid(f"{label}:privacy-session"),
            turn_id=turn_id,
        )
    )


@pytest.mark.asyncio
async def test_offline_privacy_on_activates_authoritative_supervisor_path(
    e2e_sqlcipher_database: _SqlcipherE2EDatabase,
) -> None:
    authority = _open_privacy_authority("offline")
    subject_id = _uuid("offline-privacy:subject")
    turn_id = _uuid("offline-privacy:turn")
    harness = _SqlPrivacySupervisorHarness(
        e2e_sqlcipher_database,
        authority=authority,
        slow_components=("llm",),
    )
    try:
        result = await harness.activate_edge_privacy(
            label="offline-privacy",
            turn_id=turn_id,
            subject_id=subject_id,
        )
        await harness.persist_accepted_drafts()
    finally:
        await harness.close()

    assert result.receipt_id is not None
    assert harness.activation_job_count(result.receipt_id) == 1
    assert authority.is_closed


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
async def test_privacy_supervisor_interrupt_cancels_enrollment_and_blocks_continuation(
    e2e_sqlcipher_database: _SqlcipherE2EDatabase,
    identity_env,
    mutation_scope,
    bound_enrollment_request_factory,
    owner_passkey_grant_factory,
    owner,
) -> None:
    authority = _open_privacy_authority("enrollment")
    enrollment_service = _enrollment_service_with_privacy(identity_env, authority)
    command = bound_enrollment_request_factory()
    owner_passkey_grant_factory(command.action_binding)
    session = await enrollment_service.request(
        command,
        identity_env.auth_context(owner.id, command.action_binding),
    )
    async with mutation_scope.open() as uow:
        capturing = await enrollment_service.begin_capture_in_uow(uow, session.id)
        await uow.commit()

    identity_ack = _EnrollmentCancellationAckPort(
        identity_env=identity_env,
        enrollment_service=enrollment_service,
        captured_session=capturing,
        owner_id=owner.id,
    )
    harness = _SqlPrivacySupervisorHarness(
        e2e_sqlcipher_database,
        authority=authority,
        overrides={"identity_buffers": identity_ack},
        slow_components=("llm",),
    )
    try:
        result = await harness.activate_edge_privacy(
            label="enrollment",
            turn_id=command.action_binding.turn_id,
            subject_id=owner.id,
        )
        await harness.persist_accepted_drafts()
        async with mutation_scope.open() as uow:
            with pytest.raises(PermissionError, match="privacy_authority_closed"):
                await enrollment_service.mark_calibrating_in_uow(uow, capturing.id)
            await uow.rollback()
    finally:
        await harness.close()

    assert capturing.state == "capturing"
    assert result.receipt_id is not None
    assert harness.activation_job_count(result.receipt_id) == 1
    assert identity_ack.requests
    assert identity_ack.requests[0].turn_id == command.action_binding.turn_id
    assert identity_ack.cancelled_state == "cancelled"
    assert authority.is_closed


@pytest.mark.asyncio
async def test_privacy_supervisor_outputs_ack_cancels_sqlcipher_export_result(
    e2e_sqlcipher_database: _SqlcipherE2EDatabase,
) -> None:
    factory = AsyncUnitOfWorkFactory(e2e_sqlcipher_database.engine)
    authority = _open_privacy_authority("export")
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
    _seed_live_subject(
        e2e_sqlcipher_database,
        household_id=binding.household_id,
        subject_id=subject_id,
    )
    store = SqlOneTimeActionResultStore(
        factory,
        clock=FakeClock(_NOW),
        token_factory=lambda: "privacy-export-token-000000000000000000",
        privacy_authority=authority,
    )
    try:
        result_without_receipt = ActionResult(
            proposal_id=binding.proposal_id,
            idempotency_key=binding.idempotency_key,
            subject_id=subject_id,
            media_type="application/json",
            cache_control="no-store",
            document={"status": "prepared"},
            expires_at=_NOW + timedelta(minutes=5),
            grant_id=auth.grant_id,
            receipt_id=_uuid("export:receipt"),
            profile_id=subject_id,
            filename="profile-export.json",
        )
        receipt = ActionReceipt(
            receipt_id=result_without_receipt.receipt_id,
            proposal_id=binding.proposal_id,
            household_id=binding.household_id,
            action_name="profile.export",
            resource_scope=f"profile:{subject_id}",
            resource_id=subject_id,
            idempotency_key=binding.idempotency_key,
            outcome="executed",
            reason_code="lifecycle.executed",
            occurred_at=_NOW,
        )
        published = await store.publish_once(
            replace(result_without_receipt, receipt=receipt),
        )
        assert published.token is not None

        outputs_ack = _SqlOutputCancellationAckPort(store, subject_id)
        harness = _SqlPrivacySupervisorHarness(
            e2e_sqlcipher_database,
            authority=authority,
            overrides={"outputs": outputs_ack},
            slow_components=("stt",),
        )
        try:
            privacy = await harness.activate_edge_privacy(
                label="export",
                turn_id=binding.turn_id,
                subject_id=subject_id,
            )
            await harness.persist_accepted_drafts()
        finally:
            await harness.close()

        assert privacy.receipt_id is not None
        assert harness.activation_job_count(privacy.receipt_id) == 1
        assert outputs_ack.requests
        assert outputs_ack.requests[0].turn_id == binding.turn_id
        assert outputs_ack.cancelled_tokens == (published.token,)
        assert harness.action_result_state(binding.proposal_id) == "cancelled"
        with pytest.raises(PermissionError, match="privacy_authority_closed"):
            await store.consume_authenticated_once(
                published.token,
                auth,
                receipt=receipt,
            )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_privacy_supervisor_keeps_sqlcipher_backup_delete_pending_under_saturation(
    e2e_sqlcipher_database: _SqlcipherE2EDatabase,
) -> None:
    factory = AsyncUnitOfWorkFactory(e2e_sqlcipher_database.engine)
    authority = _open_privacy_authority("backup")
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
    service = ProfileDeletionService(
        source_integrity=_CleanProfileSearchIntegrity(),
        sessions=_ProfileSessions(),
        profile_data=_ProfileData(),
        deletion_jobs=SqlProfileDeletionJobRepository(factory, FakeClock(_NOW)),
        backups=SqlManagedBackupCatalog(),
        database=SqlDatabaseMaintenance(factory),
        binding_verifier=ActionBindingVerifier(),
        privacy_authority=authority,
    )
    harness = _SqlPrivacySupervisorHarness(
        e2e_sqlcipher_database,
        authority=authority,
        saturated=True,
        slow_components=("stt",),
    )
    try:
        with pytest.raises(
            ManagedBackupReconciliationPending,
            match="managed_backup_catalog_unavailable",
        ):
            await service.delete_or_resume(command, auth)
        assert harness.deletion_state(command) == "backup_reconciliation_pending"

        privacy = await harness.activate_edge_privacy(
            label="backup",
            turn_id=binding.turn_id,
            subject_id=profile_id,
        )

        assert privacy.receipt_id is not None
        assert authority.is_closed
        assert harness.worker.global_sweep_requested
        assert harness.activation_job_count(privacy.receipt_id) == 0
        with pytest.raises(PermissionError, match="privacy_authority_closed"):
            await service.delete_or_resume(command, auth)
        assert harness.deletion_state(command) == "backup_reconciliation_pending"
    finally:
        await harness.close()
        await factory.aclose()


@dataclass(frozen=True, slots=True)
class _PreparedBackupArchive:
    path: Path
    quarantine_dir: Path
    identity: BackupIdentity
    manifest_sha256: str


def _prepared_backup_archive(tmp_path: Path) -> _PreparedBackupArchive:
    source = tmp_path / "profile.snapshot"
    source.write_bytes(b"privacy-safe-restore-source" * 256)
    source.chmod(0o600)
    quarantine = tmp_path / "quarantine"
    quarantine.mkdir(mode=0o700)
    quarantine.chmod(0o700)
    destination = tmp_path / "backup.ttbk"
    local_slot_key = b"L" * 32
    manifest = BackupWriter(destination).write(
        source,
        (BackupRecipient.local_slot("owner-local", "slot-v1"),),
        BackupKeyBundle(local_slot_key=local_slot_key, archive_key=b"A" * 32),
    )
    return _PreparedBackupArchive(
        path=destination,
        quarantine_dir=quarantine,
        identity=BackupIdentity.local_slot("owner-local", "slot-v1", local_slot_key),
        manifest_sha256=manifest.manifest_sha256,
    )


@pytest.mark.asyncio
async def test_privacy_supervisor_blocks_restore_preparation_publish_after_backup_verify(
    e2e_sqlcipher_database: _SqlcipherE2EDatabase,
    tmp_path: Path,
) -> None:
    authority = _open_privacy_authority("restore")
    subject_id = _uuid("restore:subject")
    backup_id = _uuid("restore:backup")
    archive = _prepared_backup_archive(tmp_path)
    parameters = {
        "backup_id": str(backup_id),
        "manifest_sha256": archive.manifest_sha256,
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
        manifest_sha256=archive.manifest_sha256,
    )
    proposal = ValidatedActionProposal(
        draft=draft,
        binding=binding,
        resource_scope=f"backup:{backup_id}",
        required_assurance="recovery_verified",
    )
    auth = _auth(binding, subject_id)
    restore_handler = _RestorePreparationHandler(
        archive_path=archive.path,
        identity=archive.identity,
        quarantine_dir=archive.quarantine_dir,
    )
    provider = _external_service_provider(
        restore_handler,
        privacy_authority=authority,
    )
    harness = _SqlPrivacySupervisorHarness(
        e2e_sqlcipher_database,
        authority=authority,
        saturated=True,
        slow_components=("tts",),
    )
    restore_task = asyncio.create_task(provider.execute(proposal, auth))
    try:
        await asyncio.wait_for(restore_handler.started.wait(), timeout=2)
        privacy = await harness.activate_edge_privacy(
            label="restore",
            turn_id=binding.turn_id,
            subject_id=subject_id,
        )
        restore_handler.release()
        with pytest.raises(PermissionError, match="privacy_authority_closed"):
            await asyncio.wait_for(restore_task, timeout=2)
    finally:
        restore_handler.release()
        if not restore_task.done():
            restore_task.cancel()
            await asyncio.gather(restore_task, return_exceptions=True)
        await harness.close()

    assert restore_handler.command is not None
    assert restore_handler.command.action_name == "backup.restore"
    assert dict(restore_handler.command.parameters) == parameters
    assert restore_handler.verified_plaintext_bytes is not None
    assert privacy.receipt_id is not None
    assert authority.is_closed
    assert harness.worker.global_sweep_requested
    assert harness.activation_job_count(privacy.receipt_id) == 0


class _CleanProfileSearchIntegrity:
    async def require_profile_search_cleanup_complete(self, profile_id: UUID) -> None:
        assert type(profile_id) is UUID
