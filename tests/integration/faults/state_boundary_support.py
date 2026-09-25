from __future__ import annotations

import asyncio
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    BackupActionDraft,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.workflows.ephemeral_turn_context import EphemeralTurnContext

from tests.fixtures.privacy_worker_boundary import WorkerOnlyPrivacyBoundary

if TYPE_CHECKING:
    from tuntun_core.services.data_lifecycle.deletion import ProfileDeletionCommand

BoundaryName = Literal[
    "wake",
    "session",
    "audio",
    "stt",
    "identity",
    "policy",
    "recall",
    "redaction",
    "budget",
    "llm",
    "validation",
    "tts",
    "playback",
    "proposal",
    "audit",
    "timer",
    "export",
    "backup",
    "restore",
    "privacy_ack",
]
InjectionPoint = Literal["before", "after"]
BoundaryDurability = Literal["durable", "ephemeral"]
BoundaryExercise = Callable[["BoundaryFaultRuntime", BoundaryName], Awaitable[str]]

NOW = datetime(2026, 8, 27, 1, 2, 3, tzinfo=UTC)
COMMITMENT_ROOT = b"C23 production boundary root 000"
COMMITMENT_KEY_ID = "c23-production-boundary"
BOUNDARIES: tuple[BoundaryName, ...] = (
    "wake",
    "session",
    "audio",
    "stt",
    "identity",
    "policy",
    "recall",
    "redaction",
    "budget",
    "llm",
    "validation",
    "tts",
    "playback",
    "proposal",
    "audit",
    "timer",
    "export",
    "backup",
    "restore",
    "privacy_ack",
)
BOUNDARY_DURABILITY: MappingProxyType[BoundaryName, BoundaryDurability] = MappingProxyType(
    {
        "wake": "ephemeral",
        "session": "ephemeral",
        "audio": "ephemeral",
        "stt": "ephemeral",
        "identity": "ephemeral",
        "policy": "ephemeral",
        "recall": "ephemeral",
        "redaction": "ephemeral",
        "budget": "ephemeral",
        "llm": "ephemeral",
        "validation": "ephemeral",
        "tts": "ephemeral",
        "playback": "ephemeral",
        "proposal": "durable",
        "audit": "durable",
        "timer": "durable",
        "export": "durable",
        "backup": "durable",
        "restore": "durable",
        "privacy_ack": "durable",
    }
)


class InjectedBoundaryFailure(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class ProductionBoundaryProbe:
    name: BoundaryName
    module_path: str
    qualname: str
    exercise: BoundaryExercise

    @property
    def production_path(self) -> str:
        return f"{self.module_path}.{self.qualname}"

    def resolve(self) -> object:
        target: object = importlib.import_module(self.module_path)
        for part in self.qualname.split("."):
            target = getattr(target, part)
        return target


@dataclass(frozen=True, slots=True)
class BoundaryCrashRestartRunEvidence:
    boundary: BoundaryName
    injection: InjectionPoint
    crash_pid: int
    replay_pid: int
    crash_invocations: tuple[BoundaryName, ...]
    replay_invocations: tuple[BoundaryName, ...]
    production_path: str
    persistence_adapter: str
    persisted_effect_count_before_replay: int
    persisted_effect_count_after_replay: int
    duplicate_effect_count: int


@dataclass(frozen=True, slots=True)
class BoundaryRestartEvidence:
    before_pid: int
    after_pid: int
    persisted_before_crash: tuple[BoundaryName, ...]
    replayed_after_restart: tuple[BoundaryName, ...]
    c11_acknowledgements: tuple[str, ...]
    runs: tuple[BoundaryCrashRestartRunEvidence, ...] = ()


class _ErrorSafeLatch:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def enter_error_safe(self, reason: str) -> None:
        if reason != "restart_reconciliation_failed":
            raise ValueError("unexpected recovery reason")
        self._events.append("error_safe")


class _Clock:
    def __init__(self) -> None:
        self._now = NOW

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return 100.0


class _PostWakeTurn:
    def __init__(self, turn_id: UUID, wav_bytes: bytes) -> None:
        self._turn_id = turn_id
        self._wav_bytes = wav_bytes

    @property
    def turn_id(self) -> UUID:
        return self._turn_id

    @property
    def wav_bytes(self) -> bytes:
        return self._wav_bytes

    @property
    def action_context(self) -> None:
        return None

    @property
    def consent_challenge(self) -> None:
        return None


class _ConversationPorts:
    def __init__(self) -> None:
        self.events: list[str] = []

    async def start(self, turn_id: UUID) -> None:
        self.events.append(f"start:{turn_id}")

    async def transcribe(self, wav_bytes: bytes) -> object:
        if wav_bytes != b"post-wake-audio":
            raise AssertionError("unexpected audio")
        self.events.append("stt")
        return object()

    async def guest_identity(self) -> str:
        self.events.append("identity")
        return "guest"

    async def generate(self, transcript: object, identity: str) -> str:
        del transcript
        if identity != "guest":
            raise AssertionError("unexpected identity")
        self.events.append("llm")
        return "public-safe-response"

    async def synthesize(self, answer: str) -> bytes:
        if answer != "public-safe-response":
            raise AssertionError("unexpected answer")
        self.events.append("tts")
        return b"public-pcm"

    async def play(self, turn_id: UUID, pcm: bytes) -> None:
        if type(turn_id) is not UUID or pcm != b"public-pcm":
            raise AssertionError("unexpected playback")
        self.events.append("playback")

    async def finish(self, turn_id: UUID) -> None:
        self.events.append(f"finish:{turn_id}")


class _CoordinatorReachy:
    def __init__(self) -> None:
        self.stop_calls: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stop_calls.append(turn_id)
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


class _CoordinatorBudget:
    def __init__(self) -> None:
        self.reconciliations: list[BudgetReconciliationRequest] = []

    async def reconcile_turn(
        self,
        request: BudgetReconciliationRequest,
    ) -> tuple[()]:
        self.reconciliations.append(request)
        return ()


class _ImmediatePrivacyAckPort:
    def __init__(self, component_code: str) -> None:
        self._component_code = component_code

    async def acknowledge_privacy_component(self, request: object) -> object:
        from tuntun_core.services.privacy.component_reconciliation import (
            PrivacyComponentAckReceipt,
            PrivacyComponentAckRequest,
        )

        if (
            type(request) is not PrivacyComponentAckRequest
            or request.component_code != self._component_code
        ):
            raise AssertionError("privacy acknowledgement component mismatch")
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=uuid5(
                request.job_id,
                f"c23-boundary-ack:{request.component_code}",
            ),
        )


def _uuid(label: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"tuntun-c23-production-boundary:{label}")


def _commitment(label: str) -> Commitment:
    return commit_private(
        COMMITMENT_ROOT,
        COMMITMENT_KEY_ID,
        "action.parameters",
        json.dumps({"label": label}, sort_keys=True, separators=(",", ":")).encode("utf-8"),
    )


def _binding(
    label: str,
    *,
    action_name: str,
    resource_type: str,
    resource_id: UUID | None,
    subject_id: UUID | None = None,
    commitment: Commitment | None = None,
) -> ActionBinding:
    return ActionBinding(
        household_id=_uuid(f"{label}:household"),
        proposal_id=_uuid(f"{label}:proposal"),
        turn_id=_uuid(f"{label}:turn"),
        idempotency_key=_uuid(f"{label}:idempotency"),
        action_name=action_name,
        resource_type=resource_type,
        resource_id=resource_id,
        parameter_commitment=commitment or _commitment(label),
        policy_version="phase1-test",
        session_id=_uuid(f"{label}:session"),
        subject_id=subject_id,
    )


def _task1_test_root(seed: int) -> bytes:
    return bytes(((seed + index) % 251) + 1 for index in range(32))


def _task1_identity_keys() -> object:
    from tuntun_core.services.identity.runtime import (
        Task1IdentityKeyBundle,
        Task1IdentityKeyMaterial,
    )

    return Task1IdentityKeyBundle(
        profile=Task1IdentityKeyMaterial(_task1_test_root(1), "task1-profile-test-v1"),
        receipt=Task1IdentityKeyMaterial(_task1_test_root(33), "task1-receipt-test-v1"),
        action_parameters=Task1IdentityKeyMaterial(
            _task1_test_root(65),
            "task1-action-parameters-test-v1",
        ),
        audit_chain=Task1IdentityKeyMaterial(
            _task1_test_root(97),
            "task1-audit-chain-test-v1",
        ),
        audit_payload=Task1IdentityKeyMaterial(
            _task1_test_root(129),
            "task1-audit-payload-test-v1",
        ),
    )


def _scope_ids(label: str) -> tuple[UUID, UUID, UUID]:
    return (
        _uuid(f"{label}:household"),
        _uuid(f"{label}:device"),
        _uuid(f"{label}:session"),
    )


def _commit_with_key(parameters: object, *, root: bytes, key_id: str) -> Commitment:
    return commit_private(
        root,
        key_id,
        "action.parameters",
        json.dumps(parameters, sort_keys=True, separators=(",", ":")).encode("utf-8"),
    )


def _audit_draft(label: str) -> AuditDraft:
    return AuditDraft(
        event_id=_uuid(f"{label}:audit-event"),
        occurred_at=NOW,
        actor_pseudonym="public-actor",
        action_code="privacy.interrupt",
        outcome="blocked",
        reason_code=f"{label}_boundary_reconciled",
        correlation_id=_uuid(f"{label}:correlation"),
        payload_commitment=_commitment(label),
    )


def _export_receipt(result: object, *, household_id: UUID) -> ActionReceipt:
    receipt_id = result.receipt_id
    if type(receipt_id) is not UUID:
        raise AssertionError("export result receipt id missing")
    return ActionReceipt(
        receipt_id=receipt_id,
        proposal_id=result.proposal_id,
        household_id=household_id,
        action_name="profile.export",
        resource_scope=f"profile:{result.profile_id}",
        resource_id=result.profile_id,
        idempotency_key=result.idempotency_key,
        outcome="executed",
        reason_code="lifecycle.executed",
        occurred_at=NOW,
    )


class _RestorePreparationHandler:
    def __init__(
        self,
        *,
        archive_path: Path,
        identity: object,
        quarantine_dir: Path,
    ) -> None:
        self._archive_path = archive_path
        self._identity = identity
        self._quarantine_dir = quarantine_dir

    async def restore(self, command: object, auth: AuthContext) -> object:
        from tuntun_core.services.actions.providers.external import (
            ExternalActionOutput,
            ExternalServiceActionCommand,
        )
        from tuntun_core.services.data_lifecycle.backup_format import (
            BackupIdentity,
            BackupReader,
        )

        if (
            type(command) is not ExternalServiceActionCommand
            or command.action_name != "backup.restore"
        ):
            raise AssertionError("restore handler received the wrong action")
        if type(auth) is not AuthContext:
            raise AssertionError("restore handler received invalid auth")
        if type(self._identity) is not BackupIdentity:
            raise AssertionError("restore handler identity is invalid")
        verified = await asyncio.to_thread(
            BackupReader(self._quarantine_dir).verify,
            self._archive_path,
            self._identity,
        )
        manifest_sha256 = command.parameters.get("manifest_sha256")
        if verified.manifest.manifest_sha256 != manifest_sha256:
            raise PermissionError("restore_manifest_mismatch")
        return ExternalActionOutput(
            reason_code="phase1_external_services.executed",
            result_document={
                "backup_id": str(command.resource_id),
                "manifest_sha256": verified.manifest.manifest_sha256,
                "plaintext_bytes": verified.plaintext_bytes,
            },
            result_filename="restore-prepared.json",
        )


class _ExternalReceiptFactory:
    def executed(
        self,
        proposal: ValidatedActionProposal,
        *,
        provider_name: str,
    ) -> ActionReceipt:
        if type(proposal) is not ValidatedActionProposal:
            raise PermissionError("restore proposal mismatch")
        return ActionReceipt(
            receipt_id=_uuid(f"restore:{provider_name}:receipt"),
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code=f"{provider_name}.executed",
            occurred_at=NOW,
        )


class _BoundarySqlcipherRuntime:
    def __init__(self, private_root: Path) -> None:
        from alembic import command
        from alembic.config import Config
        from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
        from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine

        private_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        private_root.chmod(0o700)
        self.private_root = private_root
        self.path = private_root / "boundary.db"
        self.key = bytes(range(32))
        if not self.path.exists():
            config = Config(os.fspath(_project_root() / "apps/core/alembic.ini"))
            config.attributes["sqlcipher_path"] = self.path
            config.attributes["sqlcipher_key"] = self.key
            command.upgrade(config, "head")
        self.engine = create_sqlcipher_engine(self.path, self.key)
        self.factory = AsyncUnitOfWorkFactory(self.engine)

    async def close(self) -> None:
        await self.factory.aclose()
        self.engine.dispose()

    def persistence_adapter(self, boundary: BoundaryName) -> str:
        adapters = {
            "proposal": "SQLCipher:ActionProposalService.stage",
            "audit": "SQLCipher:AuditLedger.append",
            "timer": "SQLCipher:SqlTimerRepository.create",
            "export": "SQLCipher:SqlOneTimeActionResultStore.publish_once",
            "backup": (
                "SQLCipher:SqlProfileDeletionJobRepository.mark_backup_reconciliation_pending"
            ),
            "restore": "private-filesystem:BackupReader.verify",
            "privacy_ack": "SQLCipher:PrivacySupervisor.activate+PrivacyPostResponseJobRepository",
        }
        try:
            return adapters[boundary]
        except KeyError as error:
            raise ValueError("boundary does not have a durable adapter") from error

    def effect_count(self, boundary: BoundaryName) -> int:
        if boundary == "restore":
            return len(self._restore_verified_snapshots(boundary))
        query, parameters = self._effect_query(boundary)
        with self.engine.connect() as connection:
            return int(connection.exec_driver_sql(query, parameters).scalar_one())

    def durable_token(self, boundary: BoundaryName) -> str:
        if boundary == "proposal":
            return f"proposal:{_uuid(f'{boundary}:proposal')}"
        if boundary == "audit":
            return f"audit:{self._audit_receipt_id(boundary)}"
        if boundary == "timer":
            return f"timer:{_uuid(f'{boundary}:timer')}"
        if boundary == "export":
            return f"export:{_uuid(f'{boundary}:proposal')}:export-token-00000000000000000000"
        if boundary == "backup":
            return f"backup:{_uuid(f'{boundary}:profile')}:backup_reconciliation_pending"
        if boundary == "restore":
            snapshots = self._restore_verified_snapshots(boundary)
            if len(snapshots) != 1:
                raise AssertionError("restore durable snapshot was not uniquely persisted")
            return f"restore:{snapshots[0].name}"
        if boundary == "privacy_ack":
            return f"privacy_ack:{self._privacy_ack_receipt_id(boundary)}"
        raise ValueError("boundary does not have a durable token")

    def _restore_verified_snapshots(self, boundary: BoundaryName) -> tuple[Path, ...]:
        return tuple(
            sorted((self.private_root / f"{boundary}-quarantine").glob("verified-*.snapshot"))
        )

    async def append_audit_once(self, boundary: BoundaryName) -> str:
        from sqlalchemy.exc import IntegrityError
        from tuntun_core.services.audit.ledger import AuditLedger

        async with self.factory() as uow:
            try:
                await uow.run_sync(
                    lambda tx: str(
                        AuditLedger(
                            "boundary-audit-chain-v1",
                            COMMITMENT_ROOT,
                            _Clock(),
                        )
                        .append(
                            tx,
                            _audit_draft(boundary),
                            receipt_id=self._audit_receipt_id(boundary),
                        )
                        .receipt_id
                    )
                )
                await uow.commit()
            except IntegrityError:
                await uow.rollback()
        return f"audit:{self._audit_receipt_id(boundary)}"

    async def create_timer_once(self, boundary: BoundaryName) -> str:
        from tuntun_core.adapters.sqlcipher.timer_repository import SqlTimerRepository
        from tuntun_core.domain.timer import TimerCreate

        timer_id = _uuid(f"{boundary}:timer")
        household_id, _device_id, session_id = _scope_ids(boundary)
        request = TimerCreate(
            timer_id=timer_id,
            household_id=household_id,
            session_id=session_id,
            subject_id=None,
            duration_seconds=60,
            label="Tea",
            idempotency_key=_uuid(f"{boundary}:idempotency"),
        )
        async with self.factory() as uow:
            await uow.run_sync(lambda tx: self._ensure_household_session_tx(tx, boundary))
            stored_timer_id = await uow.run_sync(
                lambda tx: str(
                    SqlTimerRepository()
                    .create(
                        tx,
                        request,
                        NOW,
                        _commitment(boundary),
                    )[0]
                    .timer_id
                )
            )
            await uow.commit()
        if stored_timer_id != str(timer_id):
            raise AssertionError("SQL timer repository did not bind timer id")
        return f"timer:{stored_timer_id}"

    def replace_database_with_template(self, template_path: Path) -> None:
        if type(template_path) is not Path or not template_path.is_file():
            raise RuntimeError("SQLCipher boundary template unavailable")
        self.engine.dispose()
        shutil.copy2(template_path, self.path)

    async def publish_export_once(self, boundary: BoundaryName) -> str:
        from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlOneTimeActionResultStore
        from tuntun_core.services.data_lifecycle.export import ActionResult

        household_id, _device_id, _session_id = _scope_ids(boundary)
        subject_id = _uuid(f"{boundary}:subject")
        result_without_receipt = ActionResult(
            proposal_id=_uuid(f"{boundary}:proposal"),
            idempotency_key=_uuid(f"{boundary}:idempotency"),
            subject_id=subject_id,
            grant_id=_uuid(f"{boundary}:grant"),
            receipt_id=_uuid(f"{boundary}:receipt"),
            result_id=_uuid(f"{boundary}:result"),
            media_type="application/json",
            cache_control="no-store",
            document={"status": "prepared"},
            expires_at=NOW + timedelta(minutes=5),
            profile_id=subject_id,
            filename="export.json",
        )
        result = replace(
            result_without_receipt,
            receipt=_export_receipt(result_without_receipt, household_id=household_id),
        )
        store = SqlOneTimeActionResultStore(
            self.factory,
            clock=_Clock(),
            token_factory=lambda: "export-token-00000000000000000000",
        )
        async with self.factory() as uow:
            await uow.run_sync(
                lambda tx: self._ensure_household_session_tx(
                    tx,
                    boundary,
                    subject_id=subject_id,
                )
            )
            await uow.commit()
        first = await store.publish_once(result)
        second = await store.publish_once(result)
        if second.token != first.token:
            raise AssertionError("SQL export result was not idempotent")
        return f"export:{first.proposal_id}:{first.token}"

    async def mark_profile_deletion_backup_pending_once(self, boundary: BoundaryName) -> str:
        from tuntun_core.adapters.sqlcipher.data_lifecycle import (
            SqlProfileDeletionJobRepository,
            _profile_deletion_tombstone_id,
        )

        profile_id = _uuid(f"{boundary}:profile")
        command = self._profile_deletion_command(boundary, profile_id)
        auth = self._auth_context(boundary, command.binding, profile_id)
        repository = SqlProfileDeletionJobRepository(self.factory, _Clock())
        job = await repository.begin_or_resume(command, auth)
        pending = await repository.mark_backup_reconciliation_pending(
            job.job_id,
            _profile_deletion_tombstone_id(profile_id, command.idempotency_key),
        )
        if pending.state != "backup_reconciliation_pending":
            raise AssertionError("SQL profile deletion job did not persist backup reconciliation")
        return self.durable_token(boundary)

    async def activate_privacy_ack_once(self, boundary: BoundaryName) -> str:
        import asyncio

        from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
            PrivacyPostResponseJobRepository,
        )
        from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
        from tuntun_core.services.privacy.component_reconciliation import (
            ACK_NAMES,
            PrivacyComponentReconciler,
            ReachyPrivacyAckAdapter,
        )
        from tuntun_core.services.privacy.finish_registry import PrivacyFinishRegistry
        from tuntun_core.services.privacy.supervisor import (
            CancellationSafePrivacyActivationLock,
            PrivacySupervisor,
        )
        from tuntun_core.workers.privacy_post_response_worker import (
            PrivacyRecoveryReceiptFactory,
        )

        class _EffectPort:
            def __init__(self, effect_name: str) -> None:
                self.effect_name = effect_name

            async def reconcile_open_once(
                self,
                job: object,
                *,
                idempotency_key: str,
                scope: object,
            ) -> object:
                del scope
                from tuntun_core.services.privacy.post_response_jobs import (
                    PrivacyPostResponseEffectReceipt,
                )

                return PrivacyPostResponseEffectReceipt.for_job(
                    job.job_id,
                    self.effect_name,
                    authority_generation=job.authority_generation,
                    downstream_receipt_id=uuid5(
                        job.job_id,
                        idempotency_key,
                    ),
                )

        class _AuditPort:
            async def append_privacy_once(
                self,
                job: object,
                *,
                idempotency_key: str,
            ) -> object:
                from tuntun_core.services.privacy.post_response_jobs import (
                    PrivacyPostResponseEffectReceipt,
                )

                return PrivacyPostResponseEffectReceipt.for_job(
                    job.job_id,
                    "audit",
                    authority_generation=job.authority_generation,
                    downstream_receipt_id=uuid5(job.job_id, idempotency_key),
                )

        class _RuntimeClock:
            def now(self) -> datetime:
                return NOW

            def monotonic(self) -> float:
                return 100.0

            async def sleep(self, seconds: float) -> None:
                del seconds
                await asyncio.sleep(0)

        repository = PrivacyPostResponseJobRepository(self.factory)
        authority = PrivacyAuthorityStore(_uuid(f"{boundary}:privacy-process"))
        ack_ports = {
            "reachy": ReachyPrivacyAckAdapter(_CoordinatorReachy()),
            **{name: _ImmediatePrivacyAckPort(name) for name in ACK_NAMES if name != "reachy"},
        }
        reconciler = PrivacyComponentReconciler(ack_ports)
        from tuntun_core.workers.privacy_post_response_worker import PrivacyPostResponseWorker

        worker = PrivacyPostResponseWorker(
            repository=repository,
            components=reconciler,
            transport=_EffectPort("transport"),
            budget=_EffectPort("budget"),
            audit=_AuditPort(),
            receipt_factory=PrivacyRecoveryReceiptFactory(),
            clock=_RuntimeClock(),
            reconciliation_boundary=WorkerOnlyPrivacyBoundary(authority),
            authority=authority,
        )
        supervisor = PrivacySupervisor(
            authority=authority,
            finish_registry=PrivacyFinishRegistry(),
            post_response=worker,
            components=reconciler,
            activation_lock=CancellationSafePrivacyActivationLock(),
        )
        receipt = await supervisor.activate(
            PrivacyActivation(source="watchdog", turn_id=_uuid(f"{boundary}:turn")),
        )
        if receipt.receipt_id != self._privacy_ack_receipt_id(boundary):
            raise AssertionError("privacy acknowledgement receipt did not bind durable seed")
        await worker.persist_accepted_drafts()
        if self.effect_count(boundary) != 1:
            raise AssertionError("privacy acknowledgement job was not persisted")
        return self.durable_token(boundary)

    async def stage_action_proposal_once(self, boundary: BoundaryName) -> str:
        from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
        from tuntun_core.bootstrap.container import (
            build_task1_identity_container,
        )
        from tuntun_core.services.budget.evidence import BudgetEvidenceService

        from tests.identity_support import build_test_task1_accounting_factory

        keys = _task1_identity_keys()
        factory, factory_budget_guard = build_test_task1_accounting_factory(
            self.engine, _Clock(), keys
        )
        try:
            identity = build_task1_identity_container(
                factory,
                _Clock(),
                keys,
                budget_guard=factory_budget_guard,
                action_authorities_installed=True,
            )
            runtime = build_sqlcipher_action_memory_runtime(
                factory,
                _Clock(),
                keys,
                identity_services=identity.identity_services,
                budget_evidence=BudgetEvidenceService(
                    bytes(range(32)), "budget-evidence-v1", _Clock()
                ),
            )
            draft = _timer_draft(boundary)
            context = ProposalContext(
                household_id=_uuid(f"{boundary}:household"),
                subject_id=None,
                actor_subject_id=None,
                session_id=_uuid(f"{boundary}:session"),
                turn_id=_uuid(f"{boundary}:turn"),
            )
            async with factory() as uow:
                await uow.run_sync(lambda tx: self._ensure_household_session_tx(tx, boundary))
                source_receipt_id = await runtime.local_action_sources.issue_in_uow(
                    uow,
                    context,
                    origin="local",
                    receipt_id=_uuid(f"{boundary}:source-receipt"),
                )
                await uow.commit()
            runtime.action_provenance.attach_local(
                draft,
                context,
                source_receipt_id=source_receipt_id,
                origin="local",
            )
            staged = await runtime.action_proposals.stage(draft, context)
        finally:
            await factory.aclose()
        return f"proposal:{staged.proposal_id}"

    async def execute_restore_once(self, boundary: BoundaryName) -> str:
        from tuntun_core.services.actions.completion import ExternalActionCompletion
        from tuntun_core.services.actions.providers.external import (
            EXTERNAL_SERVICE_DRAFT_BY_ACTION,
            ExternalActionHandler,
            ExternalActionHandlerRegistry,
            ExternalServiceActionProvider,
        )
        from tuntun_core.services.data_lifecycle.backup_format import (
            BackupIdentity,
            BackupKeyBundle,
            BackupRecipient,
            BackupWriter,
        )

        async def unsupported(command: object, auth: AuthContext) -> object:
            del command, auth
            raise AssertionError("unexpected external action")

        backup_id = _uuid(f"{boundary}:backup")
        local_slot_key = bytes([67]) * 32
        source_path = self.private_root / f"{boundary}-source.snapshot"
        archive_path = self.private_root / f"{boundary}.ttbk"
        manifest_path = self.private_root / f"{boundary}.manifest-sha256"
        if archive_path.exists() and manifest_path.exists():
            manifest_sha256 = manifest_path.read_text(encoding="utf-8").strip()
        else:
            source_path.write_bytes(b"public-restore-boundary" * 64)
            source_path.chmod(0o600)
            manifest = BackupWriter(archive_path).write(
                source_path,
                (BackupRecipient.local_slot("boundary-owner", "slot-v1"),),
                BackupKeyBundle(local_slot_key=local_slot_key, archive_key=bytes([68]) * 32),
            )
            manifest_sha256 = manifest.manifest_sha256
            manifest_path.write_text(f"{manifest_sha256}\n", encoding="utf-8")
            manifest_path.chmod(0o600)
        quarantine_dir = self.private_root / f"{boundary}-quarantine"
        quarantine_dir.mkdir(mode=0o700, exist_ok=True)
        quarantine_dir.chmod(0o700)
        parameters = {
            "backup_id": str(backup_id),
            "manifest_sha256": manifest_sha256,
        }
        draft = BackupActionDraft(
            proposal_id=_uuid(f"{boundary}:proposal"),
            schema_version="1.0",
            resource_type="backup",
            resource_id=backup_id,
            parameters_commitment=_commit_with_key(
                parameters,
                root=COMMITMENT_ROOT,
                key_id=COMMITMENT_KEY_ID,
            ),
            uncertainty_micros=0,
            expires_at=NOW + timedelta(minutes=5),
            idempotency_key=_uuid(f"{boundary}:idempotency"),
            action_name="backup.restore",
            backup_id=backup_id,
            recipient_key_id=None,
            manifest_sha256=manifest_sha256,
        )
        binding = _binding(
            boundary,
            action_name="backup.restore",
            resource_type="backup",
            resource_id=backup_id,
            subject_id=_uuid(f"{boundary}:actor"),
            commitment=draft.parameters_commitment,
        ).model_copy(
            update={
                "proposal_id": draft.proposal_id,
                "idempotency_key": draft.idempotency_key,
            }
        )
        proposal = ValidatedActionProposal(
            draft=draft,
            binding=binding,
            resource_scope=f"backup:{backup_id}",
            required_assurance="passkey_verified",
        )
        auth = AuthContext(
            grant_id=_uuid(f"{boundary}:grant"),
            subject_id=cast(UUID, binding.subject_id),
            binding=binding,
            assurance=AssuranceLevel.PASSKEY_VERIFIED,
            assurance_source="passkey",
            consumed_at=NOW,
        )
        handlers = {
            name: ExternalActionHandler(name, draft_type, unsupported)
            for name, draft_type in EXTERNAL_SERVICE_DRAFT_BY_ACTION.items()
        }
        handlers["backup.restore"] = ExternalActionHandler(
            "backup.restore",
            EXTERNAL_SERVICE_DRAFT_BY_ACTION["backup.restore"],
            _RestorePreparationHandler(
                archive_path=archive_path,
                identity=BackupIdentity.local_slot(
                    "boundary-owner",
                    "slot-v1",
                    local_slot_key,
                ),
                quarantine_dir=quarantine_dir,
            ).restore,
        )
        provider = ExternalServiceActionProvider(
            ExternalActionHandlerRegistry(tuple(handlers.values())),
            command_mapper=__import__(
                "tuntun_core.services.actions.providers.external",
                fromlist=["ExternalActionCommandMapper"],
            ).ExternalActionCommandMapper(
                ActionParameterBindingVerifier(COMMITMENT_ROOT, key_id=COMMITMENT_KEY_ID)
            ),
            receipts=_ExternalReceiptFactory(),
        )
        completion = await provider.execute(proposal, auth)
        if type(completion) is ExternalActionCompletion:
            receipt = completion.receipt
            result = completion.result
            if result is None or result.document.get("manifest_sha256") != manifest_sha256:
                raise AssertionError("restore provider did not return verified backup evidence")
        else:
            receipt = completion
        if type(receipt) is not ActionReceipt or receipt.action_name != "backup.restore":
            raise AssertionError("external restore provider did not return restore receipt")
        return f"restore:{receipt.receipt_id}"

    def _effect_query(self, boundary: BoundaryName) -> tuple[str, tuple[object, ...]]:
        if boundary == "proposal":
            return "SELECT count(*) FROM action_proposals WHERE id=?", (
                str(_uuid(f"{boundary}:proposal")),
            )
        if boundary == "audit":
            return "SELECT count(*) FROM audit_receipts WHERE id=?", (
                str(self._audit_receipt_id(boundary)),
            )
        if boundary == "timer":
            return "SELECT count(*) FROM timers WHERE timer_id=?", (
                str(_uuid(f"{boundary}:timer")),
            )
        if boundary == "export":
            return "SELECT count(*) FROM lifecycle_action_results WHERE proposal_id=?", (
                str(_uuid(f"{boundary}:proposal")),
            )
        if boundary == "backup":
            return (
                "SELECT count(*) FROM idempotency_receipts "
                "WHERE operation='profile.delete' AND scope=? AND idempotency_key=? "
                "AND state='backup_reconciliation_pending'",
                (
                    f"profile:{_uuid(f'{boundary}:profile')}",
                    str(_uuid(f"{boundary}:idempotency")),
                ),
            )
        if boundary == "privacy_ack":
            return (
                "SELECT count(*) FROM privacy_post_response_jobs WHERE activation_receipt_id=?",
                (str(self._privacy_ack_receipt_id(boundary)),),
            )
        raise ValueError("durable boundary effect query missing")

    def _context(self, boundary: BoundaryName) -> ProposalContext:
        household_id, _device_id, session_id = _scope_ids(boundary)
        return ProposalContext(
            household_id=household_id,
            subject_id=None,
            actor_subject_id=None,
            session_id=session_id,
            turn_id=_uuid(f"{boundary}:turn"),
        )

    def _audit_receipt_id(self, boundary: BoundaryName) -> UUID:
        return _uuid(f"{boundary}:audit-receipt")

    def _privacy_ack_receipt_id(self, boundary: BoundaryName) -> UUID:
        from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore

        return PrivacyAuthorityStore(_uuid(f"{boundary}:privacy-process")).receipt_id_for(2)

    def _profile_deletion_command(
        self,
        boundary: BoundaryName,
        profile_id: UUID,
    ) -> ProfileDeletionCommand:
        from tuntun_core.services.data_lifecycle.deletion import ProfileDeletionCommand

        binding = _binding(
            boundary,
            action_name="profile.delete",
            resource_type="profile",
            resource_id=profile_id,
            subject_id=profile_id,
            commitment=_commit_with_key(
                {"expected_version": 1, "subject_id": str(profile_id)},
                root=COMMITMENT_ROOT,
                key_id=COMMITMENT_KEY_ID,
            ),
        )
        return ProfileDeletionCommand(
            household_id=binding.household_id,
            proposal_id=binding.proposal_id,
            idempotency_key=binding.idempotency_key,
            profile_id=profile_id,
            expected_version=1,
            binding=binding,
        )

    def _auth_context(
        self,
        boundary: BoundaryName,
        binding: ActionBinding,
        subject_id: UUID,
    ) -> AuthContext:
        return AuthContext(
            grant_id=_uuid(f"{boundary}:grant"),
            subject_id=subject_id,
            binding=binding,
            assurance=AssuranceLevel.PASSKEY_VERIFIED,
            assurance_source="passkey",
            consumed_at=NOW,
        )

    def _ensure_household_session_tx(
        self,
        tx: object,
        boundary: BoundaryName,
        *,
        subject_id: UUID | None = None,
    ) -> None:
        from tuntun_core.services.storage_time import utc_storage

        household_id, device_id, session_id = _scope_ids(boundary)
        now_text = utc_storage(NOW)
        tx.exec_driver_sql(
            "INSERT OR IGNORE INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"boundary-household", "Asia/Singapore", now_text),
        )
        tx.exec_driver_sql(
            "INSERT OR IGNORE INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,signing_key_id,"
            "last_sequence,paired_at,revoked_at) VALUES (?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(household_id),
                "boundary-device",
                f"fingerprint-{device_id}",
                b"public-key",
                "signing-key",
                now_text,
            ),
        )
        if subject_id is not None:
            tx.exec_driver_sql(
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
                    b"boundary-profile-label-ciphertext-has-enough-bytes",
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
        tx.exec_driver_sql(
            "INSERT OR IGNORE INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,last_activity_at,"
            "closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                None,
                now_text,
                now_text,
            ),
        )


def _timer_draft(label: str) -> TimerCreateActionDraft:
    timer_id = _uuid(f"{label}:timer")
    return TimerCreateActionDraft(
        proposal_id=_uuid(f"{label}:proposal"),
        schema_version="1.0",
        resource_type="timer",
        resource_id=timer_id,
        parameters_commitment=_commitment(label),
        uncertainty_micros=0,
        expires_at=NOW + timedelta(minutes=5),
        idempotency_key=_uuid(f"{label}:idempotency"),
        action_name="timer.create",
        duration_seconds=60,
        label="Tea",
    )


def _validated_timer_proposal(label: str) -> ValidatedActionProposal:
    from tuntun_core.services.actions.parameter_binding import ActionResourceScopeBuilder
    from tuntun_core.services.actions.validator import ActionValidator
    from tuntun_core.services.policy.action_registry import ActionRegistry

    draft = _timer_draft(label)
    context = ProposalContext(
        household_id=_uuid(f"{label}:household"),
        subject_id=_uuid(f"{label}:subject"),
        actor_subject_id=_uuid(f"{label}:subject"),
        session_id=_uuid(f"{label}:session"),
        turn_id=_uuid(f"{label}:turn"),
    )
    return ActionValidator(
        ActionRegistry.default(),
        ActionResourceScopeBuilder(),
        _Clock(),
    ).validate(draft, context)


async def _exercise_wake(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    from tuntun_core.services.sessions.turn_coordinator import route_post_wake

    turn_id = _uuid(f"{boundary}:turn")
    route = await route_post_wake(
        _PostWakeTurn(turn_id, b"post-wake-audio"),
        offline_recognizer=None,
        offline_actions=None,
    )
    if getattr(route, "turn_id", None) != turn_id:
        raise AssertionError("post-wake route did not bind turn")
    return f"wake:{turn_id}"


async def _exercise_session(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator

    del runtime
    reachy = _CoordinatorReachy()
    budget = _CoordinatorBudget()
    coordinator = TurnCoordinator(
        budget=budget,
        reachy=reachy,
        clock=_Clock(),
    )
    turn_id = _uuid(f"{boundary}:turn")
    await coordinator.start(turn_id)
    await coordinator.cancel(turn_id, "privacy")
    if reachy.stop_calls != [turn_id] or len(budget.reconciliations) != 1:
        raise AssertionError("turn coordinator did not close the active session")
    return f"session:{turn_id}"


async def _exercise_audio(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    from tuntun_edge.audio.buffer import AudioRing

    del runtime, boundary
    ring = AudioRing(bytes_per_second=16_000, pre_roll_seconds=3, turn_limit_bytes=96_000)
    ring.append_pre_wake(b"pre")
    ring.begin_turn()
    ring.append_post_wake(b"post")
    snapshot = ring.snapshot_turn()
    ring.clear()
    if snapshot != b"prepost" or ring.pre_wake_size != 0 or ring.post_wake_size != 0:
        raise AssertionError("audio ring boundary did not clear")
    return f"audio:{len(snapshot)}"


async def _exercise_conversation_stage(
    runtime: BoundaryFaultRuntime,
    boundary: BoundaryName,
) -> str:
    from tuntun_core.workflows.conversation import (
        SYNTHETIC_NO_PROVIDER_TRANSPORT,
        LinearConversationEngine,
        TurnRequest,
    )

    del runtime
    ports = _ConversationPorts()
    engine = LinearConversationEngine(
        ports,
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        allow_legacy_guest_identity=True,
    )
    turn_id = _uuid(f"{boundary}:turn")
    outcome = await engine.run(TurnRequest(turn_id=turn_id, wav_bytes=b"post-wake-audio"))
    if not outcome.spoken:
        raise AssertionError("conversation did not complete")
    required = {
        "stt": "stt",
        "identity": "identity",
        "llm": "llm",
        "tts": "tts",
        "playback": "playback",
    }[boundary]
    if required not in ports.events:
        raise AssertionError("conversation stage was not exercised")
    return f"conversation:{boundary}:{turn_id}"


async def _exercise_policy(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime, boundary
    subject_id = _uuid("policy:subject")
    binding = _binding(
        "policy",
        action_name="profile.export",
        resource_type="profile",
        resource_id=subject_id,
        subject_id=subject_id,
    )
    ActionBindingVerifier().require_parts(
        binding,
        household_id=binding.household_id,
        proposal_id=binding.proposal_id,
        turn_id=binding.turn_id,
        idempotency_key=binding.idempotency_key,
        action_name="profile.export",
        resource_type="profile",
        resource_id=subject_id,
        parameter_commitment=binding.parameter_commitment,
        policy_version=binding.policy_version,
        session_id=binding.session_id,
        subject_id=subject_id,
    )
    return f"policy:{binding.idempotency_key}"


async def _exercise_recall(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime
    turn_id = _uuid(f"{boundary}:turn")
    context: EphemeralTurnContext[dict[str, object]] = EphemeralTurnContext()
    context.put(turn_id, {"recall": "public"})
    recalled = context.get(turn_id)
    context.clear(turn_id)
    if recalled != {"recall": "public"} or context.contains(turn_id) or context.count() != 0:
        raise AssertionError("ephemeral recall context was not cleared")
    return f"recall:{turn_id}"


async def _exercise_redaction(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del boundary
    from tuntun_core.config.logging import redact_private_fields

    redacted = redact_private_fields(
        None,
        "info",
        {
            "event": "privacy.boundary",
            "subject_id": runtime._private_sentinel,
            "status": "public",
        },
    )
    if runtime._private_sentinel in repr(redacted):
        raise AssertionError("log redaction boundary leaked private data")
    return f"redaction:{redacted['status']}"


async def _exercise_budget(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime
    from tuntun_core.services.budget.privacy_reconciliation import (
        PrivacyBudgetReconciliationAdapter,
    )
    from tuntun_core.services.privacy.post_response_jobs import (
        PrivacyPostResponseJobClaim,
        PrivacyPostResponseJobRow,
    )

    turn_id = _uuid(f"{boundary}:turn")
    owner = _uuid(f"{boundary}:owner")
    job = PrivacyPostResponseJobRow(
        job_id=_uuid(f"{boundary}:job"),
        activation_receipt_id=_uuid(f"{boundary}:receipt"),
        authority_generation=1,
        activation=PrivacyActivation(source="watchdog", turn_id=turn_id),
        receipt_state="active",
        local_authority_closed=True,
        edge_acknowledged=True,
        missing_ack_codes=(),
        state="processing",
        lease_owner=owner,
        lease_fence=1,
        lease_heartbeat_at=NOW,
        leased_until=NOW + timedelta(seconds=30),
        attempt_count=1,
        transport_reconciled=False,
        transport_receipt_id=None,
        budget_reconciled=False,
        budget_receipt_id=None,
        audit_appended=False,
        audit_receipt_id=None,
        recovery_state="queued_job",
        created_at=NOW,
        completed_at=None,
        last_error=None,
    )
    claim = PrivacyPostResponseJobClaim(
        job=job,
        owner=owner,
        fence=1,
        leased_until=NOW + timedelta(seconds=30),
    )
    budget = _CoordinatorBudget()
    receipt = await PrivacyBudgetReconciliationAdapter(budget).reconcile_privacy_budget(claim)
    if budget.reconciliations != [BudgetReconciliationRequest(turn_id=turn_id, proofs=())]:
        raise AssertionError("privacy budget reconciliation did not bind the turn")
    return f"budget:{receipt.downstream_receipt_id}"


async def _exercise_validation(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime, boundary
    proposal = _validated_timer_proposal("validation")
    return f"validation:{proposal.draft.idempotency_key}"


async def _exercise_proposal(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    return await runtime._required_sql().stage_action_proposal_once(boundary)


async def _exercise_audit(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    return await runtime._required_sql().append_audit_once(boundary)


async def _exercise_timer(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    return await runtime._required_sql().create_timer_once(boundary)


async def _exercise_export(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    return await runtime._required_sql().publish_export_once(boundary)


async def _exercise_backup(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    return await runtime._required_sql().mark_profile_deletion_backup_pending_once(boundary)


async def _exercise_restore(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    return await runtime._required_sql().execute_restore_once(boundary)


async def _exercise_privacy_ack(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    return await runtime._required_sql().activate_privacy_ack_once(boundary)


PRODUCTION_BOUNDARY_PROBES: dict[BoundaryName, ProductionBoundaryProbe] = {
    "wake": ProductionBoundaryProbe(
        "wake",
        "tuntun_core.services.sessions.turn_coordinator",
        "route_post_wake",
        _exercise_wake,
    ),
    "session": ProductionBoundaryProbe(
        "session",
        "tuntun_core.services.sessions.turn_coordinator",
        "TurnCoordinator.cancel",
        _exercise_session,
    ),
    "audio": ProductionBoundaryProbe(
        "audio",
        "tuntun_edge.audio.buffer",
        "AudioRing.clear",
        _exercise_audio,
    ),
    "stt": ProductionBoundaryProbe(
        "stt",
        "tuntun_core.workflows.conversation",
        "LinearConversationEngine.run",
        _exercise_conversation_stage,
    ),
    "identity": ProductionBoundaryProbe(
        "identity",
        "tuntun_core.workflows.conversation",
        "LinearConversationEngine.run",
        _exercise_conversation_stage,
    ),
    "policy": ProductionBoundaryProbe(
        "policy",
        "tuntun_core.services.actions.parameter_binding",
        "ActionBindingVerifier.require_parts",
        _exercise_policy,
    ),
    "recall": ProductionBoundaryProbe(
        "recall",
        "tuntun_core.workflows.ephemeral_turn_context",
        "EphemeralTurnContext.clear",
        _exercise_recall,
    ),
    "redaction": ProductionBoundaryProbe(
        "redaction",
        "tuntun_core.config.logging",
        "redact_private_fields",
        _exercise_redaction,
    ),
    "budget": ProductionBoundaryProbe(
        "budget",
        "tuntun_core.services.budget.privacy_reconciliation",
        "PrivacyBudgetReconciliationAdapter.reconcile_privacy_budget",
        _exercise_budget,
    ),
    "llm": ProductionBoundaryProbe(
        "llm",
        "tuntun_core.workflows.conversation",
        "LinearConversationEngine.run",
        _exercise_conversation_stage,
    ),
    "validation": ProductionBoundaryProbe(
        "validation",
        "tuntun_core.services.actions.validator",
        "ActionValidator.validate",
        _exercise_validation,
    ),
    "tts": ProductionBoundaryProbe(
        "tts",
        "tuntun_core.workflows.conversation",
        "LinearConversationEngine.run",
        _exercise_conversation_stage,
    ),
    "playback": ProductionBoundaryProbe(
        "playback",
        "tuntun_core.workflows.conversation",
        "LinearConversationEngine.run",
        _exercise_conversation_stage,
    ),
    "proposal": ProductionBoundaryProbe(
        "proposal",
        "tuntun_core.services.actions.proposals",
        "ActionProposalService.stage",
        _exercise_proposal,
    ),
    "audit": ProductionBoundaryProbe(
        "audit",
        "tuntun_core.services.audit.ledger",
        "AuditLedger.append",
        _exercise_audit,
    ),
    "timer": ProductionBoundaryProbe(
        "timer",
        "tuntun_core.adapters.sqlcipher.timer_repository",
        "SqlTimerRepository.create",
        _exercise_timer,
    ),
    "export": ProductionBoundaryProbe(
        "export",
        "tuntun_core.adapters.sqlcipher.data_lifecycle",
        "SqlOneTimeActionResultStore.publish_once",
        _exercise_export,
    ),
    "backup": ProductionBoundaryProbe(
        "backup",
        "tuntun_core.adapters.sqlcipher.data_lifecycle",
        "SqlProfileDeletionJobRepository.mark_backup_reconciliation_pending",
        _exercise_backup,
    ),
    "restore": ProductionBoundaryProbe(
        "restore",
        "tuntun_core.services.actions.providers.external",
        "ExternalServiceActionProvider.execute",
        _exercise_restore,
    ),
    "privacy_ack": ProductionBoundaryProbe(
        "privacy_ack",
        "tuntun_core.services.privacy.supervisor",
        "PrivacySupervisor.activate",
        _exercise_privacy_ack,
    ),
}


def _project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _c11_draft() -> object:
    from tuntun_core.services.privacy.component_reconciliation import ACK_NAMES
    from tuntun_core.services.privacy.post_response_jobs import PrivacyPostResponseJobDraft

    return PrivacyPostResponseJobDraft(
        job_id=_uuid("c11:job"),
        activation_receipt_id=_uuid("c11:activation-receipt"),
        authority_generation=7,
        activation=PrivacyActivation(source="watchdog", turn_id=_uuid("c11:turn")),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=ACK_NAMES,
        recovery_state="queued_job",
        created_at=NOW,
    )


def _c11_component_receipt(draft: object, component: str) -> object:
    from tuntun_core.services.privacy.component_reconciliation import (
        PrivacyComponentAckReceipt,
        privacy_component_idempotency_key,
    )

    job_id = draft.job_id
    authority_generation = draft.authority_generation
    safety = None
    if component == "reachy":
        safety = SafetyReceipt(
            turn_id=draft.activation.turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )
    return PrivacyComponentAckReceipt(
        job_id=job_id,
        component_code=component,
        authority_generation=authority_generation,
        idempotency_key=privacy_component_idempotency_key(job_id, component),
        downstream_receipt_id=uuid5(job_id, f"c11-component:{component}"),
        reachy_safety_receipt=safety,
    )


def _c11_effect_receipt(draft: object, effect: str) -> object:
    from tuntun_core.services.privacy.post_response_jobs import PrivacyPostResponseEffectReceipt

    return PrivacyPostResponseEffectReceipt.for_job(
        draft.job_id,
        effect,
        authority_generation=draft.authority_generation,
        downstream_receipt_id=uuid5(draft.job_id, f"c11-effect:{effect}"),
    )


_C11_CHILD_CODE = r"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import timedelta
from pathlib import Path

from tests.integration.faults.state_boundary_support import (
    NOW,
    _c11_component_receipt,
    _c11_draft,
    _c11_effect_receipt,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
    PrivacyPostResponseJobRepository,
)
from tuntun_core.services.privacy.component_reconciliation import ACK_NAMES
from tuntun_core.services.privacy.post_response_jobs import EFFECT_NAMES


def _job_state(path, key, job_id):
    engine = create_sqlcipher_engine(path, key)
    try:
        with engine.connect() as connection:
            return connection.exec_driver_sql(
                "SELECT state FROM privacy_post_response_jobs WHERE id=?",
                (str(job_id),),
            ).scalar_one()
    finally:
        engine.dispose()


async def main() -> int:
    mode = sys.argv[1]
    private_root = Path(sys.argv[2])
    state_path = Path(sys.argv[3])
    private_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    private_root.chmod(0o700)
    path = private_root / "privacy-c11.db"
    key = bytes(range(32))
    draft = _c11_draft()
    if mode == "producer":
        if not path.exists():
            upgrade_encrypted(path, key, None)
        engine = create_sqlcipher_engine(path, key)
        factory = AsyncUnitOfWorkFactory(engine)
        repository = PrivacyPostResponseJobRepository(factory)
        await repository.insert_once(draft)
        first_claim = await repository.claim_next(NOW)
        if first_claim is None:
            raise AssertionError("privacy C11 queued job was not claimable")
        await repository.mark_component_once(
            first_claim,
            _c11_component_receipt(draft, "reachy"),
            NOW + timedelta(seconds=1),
        )
        state_path.write_text(
            json.dumps(
                {
                    "pid": os.getpid(),
                    "steps": ["queued", "claimed", "reachy_ack_committed"],
                    "job_state": _job_state(path, key, draft.job_id),
                },
                sort_keys=True,
            ),
            encoding="utf-8",
        )
        os._exit(173)
    if mode != "recovery":
        raise ValueError("unknown C11 mode")
    engine = create_sqlcipher_engine(path, key)
    factory = AsyncUnitOfWorkFactory(engine)
    repository = PrivacyPostResponseJobRepository(factory)
    try:
        recovered = await repository.recover_stale(NOW + timedelta(seconds=40))
        if recovered != 1:
            raise AssertionError("privacy C11 restart did not recover stale claim")
        replay_claim = await repository.claim_next(NOW + timedelta(seconds=41))
        if replay_claim is None:
            raise AssertionError("privacy C11 replay job was not claimable")
        for component in ACK_NAMES:
            await repository.mark_component_once(
                replay_claim,
                _c11_component_receipt(draft, component),
                NOW + timedelta(seconds=42),
            )
        for effect in EFFECT_NAMES:
            await repository.mark_effect_once(
                replay_claim,
                _c11_effect_receipt(draft, effect),
                NOW + timedelta(seconds=43),
            )
        completed = await repository.complete(replay_claim, NOW + timedelta(seconds=44))
        if completed.state != "completed":
            raise AssertionError("privacy C11 replay did not complete")
        if await repository.outstanding(NOW + timedelta(seconds=45)):
            raise AssertionError("privacy C11 replay left outstanding work")
        state_path.write_text(
            json.dumps(
                {
                    "pid": os.getpid(),
                    "steps": ["recovered", "claimed", "completed"],
                    "job_state": _job_state(path, key, draft.job_id),
                    "recovered": recovered,
                },
                sort_keys=True,
            ),
            encoding="utf-8",
        )
    finally:
        await factory.aclose()
        engine.dispose()
    return 0


raise SystemExit(asyncio.run(main()))
"""


async def _exercise_c11_privacy_ack_restart(private_root: Path) -> tuple[str, ...]:
    private_root.mkdir(mode=0o700, exist_ok=True)
    private_root.chmod(0o700)
    producer_state_path = private_root / "producer.json"
    recovery_state_path = private_root / "recovery.json"
    producer = subprocess.run(
        (
            sys.executable,
            "-c",
            _C11_CHILD_CODE,
            "producer",
            str(private_root),
            str(producer_state_path),
        ),
        cwd=_project_root(),
        check=False,
        capture_output=True,
        timeout=45,
        text=True,
    )
    if producer.returncode != 173:
        raise AssertionError(
            f"privacy C11 producer failed with {producer.returncode}: {producer.stderr}"
        )
    recovery = subprocess.run(
        (
            sys.executable,
            "-c",
            _C11_CHILD_CODE,
            "recovery",
            str(private_root),
            str(recovery_state_path),
        ),
        cwd=_project_root(),
        check=False,
        capture_output=True,
        timeout=45,
        text=True,
    )
    if recovery.returncode != 0:
        raise AssertionError(
            f"privacy C11 recovery failed with {recovery.returncode}: {recovery.stderr}"
        )
    producer_state = json.loads(producer_state_path.read_text(encoding="utf-8"))
    recovery_state = json.loads(recovery_state_path.read_text(encoding="utf-8"))
    if producer_state["pid"] == recovery_state["pid"]:
        raise AssertionError("privacy C11 did not restart in a fresh process")
    if producer_state["job_state"] != "processing" or recovery_state["job_state"] != "completed":
        raise AssertionError("privacy C11 did not crash with a live lease and recover")
    if recovery_state["recovered"] != 1:
        raise AssertionError("privacy C11 stale lease recovery was not proven")
    return ("queued", "recovered", "completed")


_BOUNDARY_CHILD_CODE = r"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from tests.integration.faults.state_boundary_support import BoundaryFaultRuntime


async def main() -> int:
    mode = sys.argv[1]
    boundary_arg = sys.argv[2]
    injection = sys.argv[3]
    state_path = Path(sys.argv[4])
    private_root = Path(sys.argv[5])
    private_sentinel = sys.argv[6]
    runtime = BoundaryFaultRuntime(private_sentinel=private_sentinel, private_root=private_root)
    if mode == "crash":
        boundary = runtime._require_boundary(boundary_arg)
        point = runtime._require_injection(injection)
        invocations = []
        persisted_before = runtime.persisted_effect_count(boundary)
        if point == "after":
            await runtime._exercise(boundary)
            invocations.append(boundary)
        persisted_after = runtime.persisted_effect_count(boundary)
        state_path.write_text(
            json.dumps(
                {
                    "pid": os.getpid(),
                    "target_boundary": boundary,
                    "injection": point,
                    "invocations": invocations,
                    "completed": list(runtime._completed),
                    "duplicates": list(runtime._duplicates),
                    "effects": dict(runtime._public_effects),
                    "production_paths": dict(runtime._production_paths),
                    "persistence_adapter": runtime.persistence_adapter(boundary),
                    "persisted_effect_count_before": persisted_before,
                    "persisted_effect_count_after": persisted_after,
                    "recovery_steps": list(runtime.recovery_steps),
                    "state": "offline_essential",
                },
                sort_keys=True,
            ),
            encoding="utf-8",
        )
        os._exit(173)
    if mode != "replay":
        raise ValueError("unknown child mode")
    try:
        boundary = runtime._require_boundary(boundary_arg)
        point = runtime._require_injection(injection)
        await runtime._recover()
        invocations = []
        persisted_before = runtime.persisted_effect_count(boundary)
        if point == "before" or persisted_before == 0:
            await runtime._exercise(boundary)
            invocations.append(boundary)
        else:
            await runtime._exercise(boundary)
        persisted_after = runtime.persisted_effect_count(boundary)
        output = {
            "pid": os.getpid(),
            "target_boundary": boundary,
            "injection": point,
            "invocations": invocations,
            "completed": list(runtime._completed),
            "duplicates": list(runtime._duplicates),
            "effects": dict(runtime._public_effects),
            "production_paths": dict(runtime._production_paths),
            "persistence_adapter": runtime.persistence_adapter(boundary),
            "persisted_effect_count_before": persisted_before,
            "persisted_effect_count_after": persisted_after,
            "recovery_steps": list(runtime.recovery_steps),
            "state": "offline_essential",
        }
        state_path.write_text(json.dumps(output, sort_keys=True), encoding="utf-8")
    finally:
        await runtime.aclose()
    return 0


raise SystemExit(asyncio.run(main()))
"""


class BoundaryFaultRuntime:
    """Crash/restart harness that invokes the named production boundary under test."""

    def __init__(self, *, private_sentinel: str, private_root: Path | None = None) -> None:
        if type(private_sentinel) is not str or not private_sentinel:
            raise ValueError("private sentinel required")
        self._private_sentinel = private_sentinel
        self._ephemeral_private: str | None = private_sentinel
        self._sql = None if private_root is None else _BoundarySqlcipherRuntime(private_root)
        self._public_effects: dict[BoundaryName, str] = {}
        self._completed: list[BoundaryName] = []
        self._duplicates: list[BoundaryName] = []
        self._production_paths: dict[BoundaryName, str] = {}
        self._recovery_events: list[str] = []
        self._restart_evidence: BoundaryRestartEvidence | None = None
        self.state = "running"
        self.recovery_steps: tuple[str, ...] = ()

    async def run_and_restart(self, *, boundary: str, injection: str) -> None:
        target = self._require_boundary(boundary)
        point = self._require_injection(injection)
        tmp_parent = "/private/tmp" if Path("/private/tmp").is_dir() else None
        with tempfile.TemporaryDirectory(
            prefix=f"tuntun-c23-boundary-{target}-",
            dir=tmp_parent,
        ) as scratch:
            scratch_path = Path(scratch)
            scratch_path.chmod(0o700)
            crash_state, replay_state, run = await self._crash_and_replay_boundary(
                target,
                point,
                scratch_path,
            )
        self._apply_replay_state(replay_state)
        self._restart_evidence = BoundaryRestartEvidence(
            before_pid=int(crash_state["pid"]),
            after_pid=int(replay_state["pid"]),
            persisted_before_crash=(
                (target,) if int(crash_state["persisted_effect_count_after"]) else ()
            ),
            replayed_after_restart=(target,),
            c11_acknowledgements=(),
            runs=(run,),
        )

    async def run_matrix_and_restart(self, *, injection: str) -> None:
        point = self._require_injection(injection)
        tmp_parent = "/private/tmp" if Path("/private/tmp").is_dir() else None
        with tempfile.TemporaryDirectory(
            prefix="tuntun-c23-boundary-",
            dir=tmp_parent,
        ) as scratch:
            scratch_path = Path(scratch)
            scratch_path.chmod(0o700)
            template_private_root = scratch_path / "template" / "private"
            template_runtime = _BoundarySqlcipherRuntime(template_private_root)
            await template_runtime.close()
            template_path = template_runtime.path
            crash_states: list[dict[str, object]] = []
            replay_states: list[dict[str, object]] = []
            runs: list[BoundaryCrashRestartRunEvidence] = []
            for boundary in BOUNDARIES:
                crash_state, replay_state, run = await self._crash_and_replay_boundary(
                    boundary,
                    point,
                    scratch_path,
                    template_path=template_path,
                )
                crash_states.append(crash_state)
                replay_states.append(replay_state)
                runs.append(run)
            c11_acknowledgements = await _exercise_c11_privacy_ack_restart(scratch_path / "private")

        self._public_effects = {}
        self._completed = []
        self._duplicates = []
        self._production_paths = {}
        for state in replay_states:
            for key, value in dict(state["effects"]).items():
                self._public_effects[cast(BoundaryName, key)] = cast(str, value)
            for value in state["completed"]:
                self._completed.append(cast(BoundaryName, value))
            for value in state["duplicates"]:
                self._duplicates.append(cast(BoundaryName, value))
            for key, value in dict(state["production_paths"]).items():
                self._production_paths[cast(BoundaryName, key)] = cast(str, value)
        self._ephemeral_private = None
        self.state = "offline_essential"
        self.recovery_steps = tuple(replay_states[-1]["recovery_steps"]) if replay_states else ()
        self._restart_evidence = BoundaryRestartEvidence(
            before_pid=int(crash_states[0]["pid"]),
            after_pid=int(replay_states[0]["pid"]),
            persisted_before_crash=tuple(
                cast(BoundaryName, state["target_boundary"])
                for state in crash_states
                if int(state["persisted_effect_count_after"])
            ),
            replayed_after_restart=tuple(
                cast(BoundaryName, state["target_boundary"]) for state in replay_states
            ),
            c11_acknowledgements=c11_acknowledgements,
            runs=tuple(runs),
        )

    async def aclose(self) -> None:
        if self._sql is not None:
            await self._sql.close()
            self._sql = None

    def persisted_effect_count(self, boundary: BoundaryName) -> int:
        if BOUNDARY_DURABILITY[boundary] == "ephemeral":
            return 0
        return self._required_sql().effect_count(boundary)

    def persistence_adapter(self, boundary: BoundaryName) -> str:
        if BOUNDARY_DURABILITY[boundary] == "ephemeral":
            return f"ephemeral:{PRODUCTION_BOUNDARY_PROBES[boundary].production_path}"
        return self._required_sql().persistence_adapter(boundary)

    def _required_sql(self) -> _BoundarySqlcipherRuntime:
        if self._sql is None:
            raise RuntimeError("SQLCipher boundary runtime required")
        return self._sql

    async def _crash_and_replay_boundary(
        self,
        boundary: BoundaryName,
        injection: InjectionPoint,
        scratch_path: Path,
        *,
        template_path: Path | None = None,
    ) -> tuple[dict[str, object], dict[str, object], BoundaryCrashRestartRunEvidence]:
        boundary_root = scratch_path / boundary
        boundary_root.mkdir(mode=0o700)
        boundary_root.chmod(0o700)
        private_root = boundary_root / "private"
        await self._prepare_boundary_database(private_root, template_path)
        state_path = boundary_root / f"{boundary}-{injection}.json"
        crash_state = self._run_boundary_child(
            mode="crash",
            boundary=boundary,
            injection=injection,
            state_path=state_path,
            private_root=private_root,
        )
        replay_state = self._run_boundary_child(
            mode="replay",
            boundary=boundary,
            injection=injection,
            state_path=state_path,
            private_root=private_root,
        )
        if (
            crash_state["target_boundary"] != boundary
            or replay_state["target_boundary"] != boundary
        ):
            raise AssertionError("boundary child did not bind the requested boundary")
        if crash_state["injection"] != injection or replay_state["injection"] != injection:
            raise AssertionError("boundary child did not bind the requested injection")
        count_after_replay = int(replay_state["persisted_effect_count_after"])
        duplicate_count = max(0, count_after_replay - 1)
        run = BoundaryCrashRestartRunEvidence(
            boundary=boundary,
            injection=injection,
            crash_pid=int(crash_state["pid"]),
            replay_pid=int(replay_state["pid"]),
            crash_invocations=tuple(
                cast(BoundaryName, value) for value in crash_state["invocations"]
            ),
            replay_invocations=tuple(
                cast(BoundaryName, value) for value in replay_state["invocations"]
            ),
            production_path=cast(str, replay_state["production_paths"][boundary]),
            persistence_adapter=cast(str, replay_state["persistence_adapter"]),
            persisted_effect_count_before_replay=int(replay_state["persisted_effect_count_before"]),
            persisted_effect_count_after_replay=count_after_replay,
            duplicate_effect_count=duplicate_count,
        )
        return crash_state, replay_state, run

    async def _prepare_boundary_database(
        self,
        private_root: Path,
        template_path: Path | None,
    ) -> None:
        private_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        private_root.chmod(0o700)
        path = private_root / "boundary.db"
        if template_path is not None:
            if not template_path.is_file():
                raise RuntimeError("SQLCipher boundary template unavailable")
            shutil.copy2(template_path, path)
            path.chmod(0o600)
            return
        bootstrap = _BoundarySqlcipherRuntime(private_root)
        await bootstrap.close()

    def _apply_replay_state(self, replay_state: dict[str, object]) -> None:
        self._public_effects = {
            cast(BoundaryName, key): cast(str, value)
            for key, value in dict(replay_state["effects"]).items()
        }
        self._completed = [cast(BoundaryName, value) for value in replay_state["completed"]]
        self._duplicates = [cast(BoundaryName, value) for value in replay_state["duplicates"]]
        self._production_paths = {
            cast(BoundaryName, key): cast(str, value)
            for key, value in dict(replay_state["production_paths"]).items()
        }
        self._ephemeral_private = None
        self.state = cast(str, replay_state["state"])
        self.recovery_steps = tuple(cast(tuple[str, ...], replay_state["recovery_steps"]))

    def _run_boundary_child(
        self,
        *,
        mode: Literal["crash", "replay"],
        boundary: BoundaryName,
        injection: InjectionPoint,
        state_path: Path,
        private_root: Path,
    ) -> dict[str, object]:
        code = _BOUNDARY_CHILD_CODE
        result = subprocess.run(
            (
                sys.executable,
                "-c",
                code,
                mode,
                boundary,
                injection,
                str(state_path),
                str(private_root),
                self._private_sentinel,
            ),
            cwd=_project_root(),
            check=False,
            capture_output=True,
            timeout=45,
            text=True,
        )
        expected = 173 if mode == "crash" else 0
        if result.returncode != expected:
            raise AssertionError(
                f"boundary child {mode} failed with {result.returncode}: {result.stderr}"
            )
        if self._private_sentinel in result.stdout or self._private_sentinel in result.stderr:
            raise AssertionError("private sentinel escaped from boundary child")
        loaded = json.loads(state_path.read_text(encoding="utf-8"))
        if type(loaded) is not dict:
            raise AssertionError("boundary child state missing")
        return cast(dict[str, object], loaded)

    async def _exercise(self, boundary: BoundaryName) -> None:
        probe = PRODUCTION_BOUNDARY_PROBES[boundary]
        sql = self._sql
        durable = BOUNDARY_DURABILITY[boundary] == "durable"
        if durable and sql is not None and sql.effect_count(boundary):
            token = sql.durable_token(boundary)
        else:
            token = await probe.exercise(self, boundary)
        if type(token) is not str or not token:
            raise AssertionError("production boundary probe did not return a public token")
        if self._private_sentinel in token:
            raise AssertionError("private sentinel escaped to a public effect")
        self._production_paths[boundary] = probe.production_path
        existing = self._public_effects.get(boundary)
        if existing is None:
            self._public_effects[boundary] = token
            self._completed.append(boundary)
        elif existing != token:
            self._duplicates.append(boundary)

    async def _recover(self) -> None:
        async def settle_ambiguous() -> None:
            self._recovery_events.append("settle_ambiguous")

        async def reconcile_idempotency() -> None:
            self._recovery_events.append("reconcile_idempotency")
            if self.duplicate_effects():
                raise RuntimeError("duplicate boundary effect")

        async def discard_stale_media() -> None:
            self._recovery_events.append("discard_stale_media")
            self._ephemeral_private = None

        async def preserve_unapproved_proposals() -> None:
            self._recovery_events.append("preserve_unapproved_proposals")

        from tuntun_core.services.resilience.recovery import RestartRecovery

        recovery = RestartRecovery(
            settle_ambiguous=settle_ambiguous,
            reconcile_idempotency=reconcile_idempotency,
            discard_stale_media=discard_stale_media,
            preserve_unapproved_proposals=preserve_unapproved_proposals,
            error_safe=_ErrorSafeLatch(self._recovery_events),
        )
        report = await recovery.reconcile()
        self.recovery_steps = report.completed_steps

    @property
    def completed_boundaries(self) -> tuple[str, ...]:
        return tuple(self._completed)

    @property
    def production_paths(self) -> tuple[str, ...]:
        return tuple(self._production_paths[boundary] for boundary in self._completed)

    @property
    def restart_evidence(self) -> BoundaryRestartEvidence:
        if self._restart_evidence is None:
            raise RuntimeError("boundary restart evidence unavailable")
        return self._restart_evidence

    def duplicate_effects(self) -> tuple[str, ...]:
        return tuple(self._duplicates)

    def private_sentinels(self) -> tuple[str, ...]:
        leaked = [
            effect for effect in self._public_effects.values() if self._private_sentinel in effect
        ]
        if self._ephemeral_private is not None:
            leaked.append(self._ephemeral_private)
        return tuple(leaked)

    @staticmethod
    def _require_boundary(value: str) -> BoundaryName:
        if type(value) is not str or value not in BOUNDARIES:
            raise ValueError("state boundary unknown")
        return cast(BoundaryName, value)

    @staticmethod
    def _require_injection(value: str) -> InjectionPoint:
        if type(value) is not str or value not in {"before", "after"}:
            raise ValueError("fault injection point unknown")
        return cast(InjectionPoint, value)


__all__ = [
    "BOUNDARIES",
    "PRODUCTION_BOUNDARY_PROBES",
    "BoundaryCrashRestartRunEvidence",
    "BoundaryFaultRuntime",
    "BoundaryName",
    "InjectedBoundaryFailure",
    "InjectionPoint",
    "ProductionBoundaryProbe",
]
