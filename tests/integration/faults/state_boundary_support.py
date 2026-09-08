from __future__ import annotations

import importlib
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from tuntun_contracts.actions import (
    ActionBinding,
    AuditActionDraft,
    BackupActionDraft,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import MemoryProposalDraft
from tuntun_contracts.provider import RedactionReceipt
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.domain.timer import TimerCreate, new_timer
from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier
from tuntun_core.services.data_lifecycle.deletion import ManagedBackupCatalog
from tuntun_core.services.data_lifecycle.export import ActionResult, OneTimeActionResultStore
from tuntun_core.services.resilience.faults import FaultPolicy
from tuntun_core.services.resilience.recovery import RestartRecovery
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator, route_post_wake
from tuntun_core.workflows.conversation import (
    SYNTHETIC_NO_PROVIDER_TRANSPORT,
    LinearConversationEngine,
    TurnRequest,
)
from tuntun_core.workflows.ephemeral_turn_context import EphemeralTurnContext
from tuntun_edge.audio.buffer import AudioRing
from tuntun_testing.privacy_supervisor_probe import run_privacy_supervisor_activation_probe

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


async def _exercise_wake(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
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
    del runtime, boundary
    receipt = RedactionReceipt(
        receipt_id=_uuid("redaction:receipt"),
        purpose="cloud_reasoning",
        input_commitment=_commitment("redaction-input"),
        output_commitment=_commitment("redaction-output"),
        removed_categories=("subject",),
        removed_count=1,
        policy_version="phase1-test",
        maximum_sensitivity=Sensitivity.SENSITIVE,
    )
    return f"redaction:{receipt.receipt_id}"


async def _exercise_budget(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime
    request = BudgetReconciliationRequest(turn_id=_uuid(f"{boundary}:turn"), proofs=())
    return f"budget:{request.turn_id}"


async def _exercise_validation(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime, boundary
    timer_id = _uuid("validation:timer")
    draft = TimerCreateActionDraft(
        proposal_id=_uuid("validation:proposal"),
        schema_version="1.0",
        resource_type="timer",
        resource_id=timer_id,
        parameters_commitment=_commitment("validation"),
        uncertainty_micros=0,
        expires_at=NOW + timedelta(minutes=5),
        idempotency_key=_uuid("validation:idempotency"),
        action_name="timer.create",
        duration_seconds=60,
        label="Tea",
    )
    binding = _binding(
        "validation",
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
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
        resource_scope=f"timer:{timer_id}",
        required_assurance="identified",
    )
    return f"validation:{proposal.draft.idempotency_key}"


async def _exercise_proposal(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime, boundary
    proposal = MemoryProposalDraft(
        proposal_id=_uuid("proposal:memory"),
        schema_version="1.0",
        operation="delete",
        household_id=_uuid("proposal:household"),
        subject_id=_uuid("proposal:subject"),
        session_id=_uuid("proposal:session"),
        turn_id=_uuid("proposal:turn"),
        idempotency_key=_uuid("proposal:idempotency"),
        content=None,
        audience=None,
        target_memory_id=_uuid("proposal:target-memory"),
        expected_version=1,
        sensitivity=Sensitivity.PERSONAL,
        confidence_micros=900_000,
        reason="public retention cleanup",
        claim_commitment=_commitment("proposal"),
        source_receipt_ids=(_uuid("proposal:source-receipt"),),
        expires_at=NOW + timedelta(minutes=5),
    )
    draft = AuditActionDraft(
        proposal_id=_uuid("proposal:audit"),
        schema_version="1.0",
        resource_type="audit",
        resource_id=None,
        parameters_commitment=_commitment("proposal-audit"),
        uncertainty_micros=0,
        expires_at=NOW + timedelta(minutes=5),
        idempotency_key=_uuid("proposal:audit-idempotency"),
        action_name="audit.verify",
        from_ordinal=1,
    )
    if proposal.operation != "delete" or draft.action_name != "audit.verify":
        raise AssertionError("proposal contracts were not exercised")
    return f"proposal:{proposal.idempotency_key}"


async def _exercise_audit(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime, boundary
    draft = AuditDraft(
        event_id=_uuid("audit:event"),
        occurred_at=NOW,
        actor_pseudonym="public-actor",
        action_code="privacy.interrupt",
        outcome="blocked",
        reason_code="privacy_activation",
        correlation_id=_uuid("audit:correlation"),
        payload_commitment=_commitment("audit"),
    )
    return f"audit:{draft.event_id}"


async def _exercise_timer(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime, boundary
    timer_id = _uuid("timer:id")
    view = new_timer(
        TimerCreate(
            timer_id=timer_id,
            household_id=_uuid("timer:household"),
            session_id=_uuid("timer:session"),
            subject_id=None,
            duration_seconds=60,
            label="Tea",
            idempotency_key=_uuid("timer:idempotency"),
        ),
        NOW,
    )
    if view.due_at != NOW + timedelta(seconds=60):
        raise AssertionError("timer due time mismatch")
    return f"timer:{view.timer_id}"


async def _exercise_export(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime, boundary
    subject_id = _uuid("export:subject")
    proposal_id = _uuid("export:proposal")
    result = ActionResult(
        proposal_id=proposal_id,
        idempotency_key=_uuid("export:idempotency"),
        subject_id=subject_id,
        media_type="application/json",
        cache_control="no-store",
        document={"status": "prepared"},
        expires_at=NOW + timedelta(minutes=5),
        filename="export.json",
    )
    store = OneTimeActionResultStore(clock=_Clock(), token_factory=lambda: "export-token")
    first = await store.publish_once(result)
    second = await store.publish_once(result)
    if first.token != "export-token" or second.token != first.token:
        raise AssertionError("export result was not idempotent")
    return f"export:{proposal_id}"


async def _exercise_backup(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime, boundary
    profile_id = _uuid("backup:profile")
    catalog = ManagedBackupCatalog(
        profile_backup_ids={profile_id: (_uuid("backup:one"), _uuid("backup:two"))},
    )
    deleted = await catalog.delete_all_containing(profile_id)
    if catalog.contains_profile(profile_id) or len(deleted.deleted_backup_ids) != 2:
        raise AssertionError("backup catalog reconciliation failed")
    return f"backup:{profile_id}"


async def _exercise_restore(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime, boundary
    backup_id = _uuid("restore:backup")
    draft = BackupActionDraft(
        proposal_id=_uuid("restore:proposal"),
        schema_version="1.0",
        resource_type="backup",
        resource_id=backup_id,
        parameters_commitment=_commitment("restore"),
        uncertainty_micros=0,
        expires_at=NOW + timedelta(minutes=5),
        idempotency_key=_uuid("restore:idempotency"),
        action_name="backup.restore",
        backup_id=backup_id,
        recipient_key_id=None,
        manifest_sha256="a" * 64,
    )
    binding = _binding(
        "restore",
        action_name="backup.restore",
        resource_type="backup",
        resource_id=backup_id,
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
        required_assurance="recovery_verified",
    )
    return f"restore:{proposal.draft.idempotency_key}"


async def _exercise_privacy_ack(runtime: BoundaryFaultRuntime, boundary: BoundaryName) -> str:
    del runtime, boundary
    result = await run_privacy_supervisor_activation_probe(23)
    if not (
        result.receipt.local_authority_closed
        and result.receipt.edge_acknowledged
        and result.circuit_open_observed
        and result.global_sweep_requested
    ):
        raise AssertionError("privacy supervisor acknowledgement path failed")
    return f"privacy_ack:{result.receipt.receipt_id}"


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
        "tuntun_contracts.provider",
        "RedactionReceipt",
        _exercise_redaction,
    ),
    "budget": ProductionBoundaryProbe(
        "budget",
        "tuntun_contracts.budget",
        "BudgetReconciliationRequest",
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
        "tuntun_contracts.actions",
        "ValidatedActionProposal",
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
        "tuntun_contracts.memory",
        "MemoryProposalDraft",
        _exercise_proposal,
    ),
    "audit": ProductionBoundaryProbe(
        "audit",
        "tuntun_contracts.audit",
        "AuditDraft",
        _exercise_audit,
    ),
    "timer": ProductionBoundaryProbe(
        "timer",
        "tuntun_core.domain.timer",
        "new_timer",
        _exercise_timer,
    ),
    "export": ProductionBoundaryProbe(
        "export",
        "tuntun_core.services.data_lifecycle.export",
        "OneTimeActionResultStore.publish_once",
        _exercise_export,
    ),
    "backup": ProductionBoundaryProbe(
        "backup",
        "tuntun_core.services.data_lifecycle.deletion",
        "ManagedBackupCatalog.delete_all_containing",
        _exercise_backup,
    ),
    "restore": ProductionBoundaryProbe(
        "restore",
        "tuntun_contracts.actions",
        "BackupActionDraft",
        _exercise_restore,
    ),
    "privacy_ack": ProductionBoundaryProbe(
        "privacy_ack",
        "tuntun_core.services.privacy.supervisor",
        "PrivacySupervisor.activate",
        _exercise_privacy_ack,
    ),
}


class BoundaryFaultRuntime:
    """Crash/restart harness that invokes the named production boundary under test."""

    def __init__(self, *, private_sentinel: str) -> None:
        if type(private_sentinel) is not str or not private_sentinel:
            raise ValueError("private sentinel required")
        self._private_sentinel = private_sentinel
        self._ephemeral_private: str | None = private_sentinel
        self._public_effects: dict[BoundaryName, str] = {}
        self._completed: list[BoundaryName] = []
        self._duplicates: list[BoundaryName] = []
        self._production_paths: dict[BoundaryName, str] = {}
        self._recovery_events: list[str] = []
        self.state = "running"
        self.recovery_steps: tuple[str, ...] = ()

    async def run_and_restart(self, *, boundary: str, injection: str) -> None:
        target = self._require_boundary(boundary)
        point = self._require_injection(injection)
        try:
            if point == "before":
                raise InjectedBoundaryFailure("state_boundary_failed")
            await self._exercise(target)
            if point == "after":
                raise InjectedBoundaryFailure("state_boundary_failed")
        except InjectedBoundaryFailure as error:
            decision = FaultPolicy().decide(error)
            self.state = decision.runtime_state
            await self._recover()
        else:
            raise AssertionError("fault injection did not fire")
        await self._exercise(target)

    async def _exercise(self, boundary: BoundaryName) -> None:
        probe = PRODUCTION_BOUNDARY_PROBES[boundary]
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
    "BoundaryFaultRuntime",
    "BoundaryName",
    "InjectedBoundaryFailure",
    "InjectionPoint",
    "ProductionBoundaryProbe",
]
