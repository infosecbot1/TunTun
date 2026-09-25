# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

import asyncio
from collections.abc import Coroutine, Iterator, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID, uuid4, uuid5

import pytest
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.bootstrap.lifecycle import PrivacyPostResponseLifecycle
from tuntun_core.services.privacy.authority_store import (
    PrivacyAuthorityObservation,
    PrivacyAuthorityStore,
)
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyAckName,
    PrivacyComponentAckPort,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    PrivacyComponentAckSet,
    PrivacyComponentReconciler,
    ReachyPrivacyAckAdapter,
    component_receipt_matches_request,
    privacy_component_idempotency_key,
    require_component_receipt_matches_request,
    require_reachy_safety_receipt,
)
from tuntun_core.services.privacy.finish_registry import PrivacyFinishRegistry
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyEffectName,
    PrivacyJobCorrupt,
    PrivacyPostResponseComponentRow,
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
    PrivacyPostResponseJobDraft,
    PrivacyPostResponseJobRow,
    PrivacyPostResponseOutstandingJob,
    privacy_effect_idempotency_key,
)
from tuntun_core.services.privacy.supervisor import (
    CancellationSafePrivacyActivationLock,
    PrivacyActivationReceipt,
    PrivacySupervisor,
)
from tuntun_core.workers import privacy_post_response_worker as worker_module
from tuntun_core.workers.privacy_post_response_worker import (
    PrivacyEffectBatchError,
    PrivacyPostResponseWorker,
    PrivacyRecoveryDeferred,
    PrivacyRecoveryReceipt,
    PrivacyRecoveryReceiptFactory,
)

NOW = datetime(2026, 8, 27, 1, 2, 3, tzinfo=UTC)
PROCESS_EPOCH = UUID("11111111-2222-3333-4444-555555555555")
ASYNC_TEST_WAIT_TIMEOUT_SECONDS = 1.0


class Seed:
    def __init__(self, generation: int) -> None:
        self.process_epoch = PROCESS_EPOCH
        self.generation = generation
        self.exhausted = False
        self.receipt_id = UUID(int=60_000 + generation)
        self.job_id = UUID(int=61_000 + generation)


class NativeClose:
    def __init__(self, seed: Seed, closed_monotonic: float) -> None:
        self.seed = seed
        self.closed_monotonic = closed_monotonic
        self.tick_failure_code = None


class ManualClock:
    def __init__(self) -> None:
        self._now = NOW
        self._monotonic = 100.0

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._monotonic

    async def sleep(self, seconds: float) -> None:
        self.advance(seconds)
        await asyncio.sleep(0)

    async def wait_or_stop(self, stop: asyncio.Event, *, seconds: float) -> None:
        if stop.is_set():
            return
        await self.sleep(seconds)

    def advance(self, seconds: float) -> None:
        self._monotonic += seconds
        self._now += timedelta(seconds=seconds)


class BlockingClock(ManualClock):
    def __init__(self) -> None:
        super().__init__()
        self.sleep_started = asyncio.Event()
        self.release_sleep = asyncio.Event()

    async def sleep(self, seconds: float) -> None:
        self.sleep_started.set()
        await self.release_sleep.wait()
        self.advance(seconds)


def activation(index: int = 1) -> PrivacyActivation:
    return PrivacyActivation(source="owner_console", turn_id=UUID(int=10_000 + index))


def draft(
    index: int,
    *,
    job_id: UUID | None = None,
    missing: tuple[PrivacyAckName, ...] = ("reachy", "identity_buffers"),
    created_at: datetime | None = None,
) -> PrivacyPostResponseJobDraft:
    return PrivacyPostResponseJobDraft(
        job_id=job_id or UUID(int=20_000 + index),
        activation_receipt_id=UUID(int=21_000 + index),
        authority_generation=7 + index,
        activation=activation(index),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=missing,
        recovery_state="queued_job",
        created_at=created_at or NOW + timedelta(microseconds=index),
    )


class MemoryPrivacyJobRepository:
    def __init__(self) -> None:
        self.jobs: dict[UUID, PrivacyPostResponseJobRow] = {}
        self.components: dict[tuple[UUID, PrivacyAckName], PrivacyPostResponseComponentRow] = {}
        self.component_mark_count: dict[tuple[UUID, PrivacyAckName], int] = {}
        self.retry_calls: list[tuple[UUID, str]] = []
        self.completed: list[UUID] = []
        self.renew_count = 0
        self.insert_started = asyncio.Event()
        self.pause_retry = asyncio.Event()
        self.release_retry = asyncio.Event()
        self.fail_insert_once: BaseException | None = None
        self.fail_renew = False
        self.corrupt_on_outstanding = False

    async def insert_once(
        self,
        job: PrivacyPostResponseJobDraft,
    ) -> PrivacyPostResponseJobRow:
        self.insert_started.set()
        await asyncio.sleep(0)
        if self.fail_insert_once is not None:
            raise self.fail_insert_once
        existing = self.jobs.get(job.job_id)
        if existing is not None:
            return existing
        row = PrivacyPostResponseJobRow(
            job_id=job.job_id,
            activation_receipt_id=job.activation_receipt_id,
            authority_generation=job.authority_generation,
            activation=job.activation,
            receipt_state=job.receipt_state,
            local_authority_closed=job.local_authority_closed,
            edge_acknowledged=job.edge_acknowledged,
            missing_ack_codes=job.missing_ack_codes,
            state="pending",
            lease_owner=None,
            lease_fence=0,
            lease_heartbeat_at=None,
            leased_until=None,
            attempt_count=0,
            transport_reconciled=False,
            transport_receipt_id=None,
            budget_reconciled=False,
            budget_receipt_id=None,
            audit_appended=False,
            audit_receipt_id=None,
            recovery_state=job.recovery_state,
            created_at=job.created_at,
            completed_at=None,
            last_error=None,
        )
        self.jobs[job.job_id] = row
        for code in job.missing_ack_codes:
            self.components[(job.job_id, code)] = PrivacyPostResponseComponentRow(
                job_id=job.job_id,
                component_code=code,
                idempotency_key=f"privacy-job:{job.job_id}:component:{code}",
                state="pending",
                downstream_receipt_id=None,
                completed_at=None,
                last_error=None,
            )
        return row

    async def recover_stale(self, now: datetime) -> int:
        changed = 0
        for job_id, row in tuple(self.jobs.items()):
            if (
                row.state == "processing"
                and row.leased_until is not None
                and row.leased_until <= now
            ):
                self.jobs[job_id] = replace(
                    row,
                    state="pending",
                    lease_owner=None,
                    lease_heartbeat_at=None,
                    leased_until=None,
                    last_error="stale_lease_recovered",
                )
                changed += 1
        return changed

    async def claim_next(self, now: datetime) -> PrivacyPostResponseJobClaim | None:
        for row in sorted(self.jobs.values(), key=lambda item: (item.created_at, str(item.job_id))):
            if row.state == "pending":
                owner = uuid4()
                leased_until = now + timedelta(seconds=30)
                claimed = replace(
                    row,
                    state="processing",
                    lease_owner=owner,
                    lease_fence=row.lease_fence + 1,
                    lease_heartbeat_at=now,
                    leased_until=leased_until,
                    attempt_count=row.attempt_count + 1,
                    last_error=None,
                )
                self.jobs[row.job_id] = claimed
                return PrivacyPostResponseJobClaim(
                    job=claimed,
                    owner=owner,
                    fence=claimed.lease_fence,
                    leased_until=leased_until,
                )
        return None

    def _live(self, claim: PrivacyPostResponseJobClaim, now: datetime) -> bool:
        row = self.jobs.get(claim.job.job_id)
        return bool(
            row is not None
            and row.state == "processing"
            and row.lease_owner == claim.owner
            and row.lease_fence == claim.fence
            and row.leased_until is not None
            and row.leased_until > now
        )

    async def renew(self, claim: PrivacyPostResponseJobClaim, now: datetime) -> bool:
        if self.fail_renew:
            return False
        if not self._live(claim, now):
            return False
        self.renew_count += 1
        row = self.jobs[claim.job.job_id]
        self.jobs[row.job_id] = replace(
            row,
            lease_heartbeat_at=now,
            leased_until=now + timedelta(seconds=30),
        )
        return True

    async def pending_components(
        self,
        claim: PrivacyPostResponseJobClaim,
        now: datetime,
    ) -> tuple[PrivacyPostResponseComponentRow, ...]:
        if not self._live(claim, now):
            raise RuntimeError("privacy_job_claim_lost")
        return tuple(
            component
            for component in self.components.values()
            if component.job_id == claim.job.job_id and component.state == "pending"
        )

    async def mark_component_once(
        self,
        claim: PrivacyPostResponseJobClaim,
        receipt: PrivacyComponentAckReceipt,
        now: datetime,
    ) -> PrivacyPostResponseComponentRow:
        if not self._live(claim, now):
            raise RuntimeError("privacy_job_claim_lost")
        key = (claim.job.job_id, receipt.component_code)
        current = self.components[key]
        if current.state == "completed":
            if current.downstream_receipt_id != receipt.downstream_receipt_id:
                raise RuntimeError("privacy_component_receipt_collision")
            return current
        updated = replace(
            current,
            state="completed",
            downstream_receipt_id=receipt.downstream_receipt_id,
            completed_at=now,
        )
        self.components[key] = updated
        self.component_mark_count[key] = self.component_mark_count.get(key, 0) + 1
        return updated

    async def mark_effect_once(
        self,
        claim: PrivacyPostResponseJobClaim,
        receipt: PrivacyPostResponseEffectReceipt,
        now: datetime,
    ) -> PrivacyPostResponseJobRow:
        if not self._live(claim, now):
            raise RuntimeError("privacy_job_claim_lost")
        row = self.jobs[claim.job.job_id]
        if receipt.effect_name == "transport":
            row = replace(
                row,
                transport_reconciled=True,
                transport_receipt_id=receipt.downstream_receipt_id,
            )
        elif receipt.effect_name == "budget":
            row = replace(
                row,
                budget_reconciled=True,
                budget_receipt_id=receipt.downstream_receipt_id,
            )
        elif receipt.effect_name == "audit":
            row = replace(row, audit_appended=True, audit_receipt_id=receipt.downstream_receipt_id)
        self.jobs[row.job_id] = row
        return row

    async def complete(
        self,
        claim: PrivacyPostResponseJobClaim,
        now: datetime,
    ) -> PrivacyPostResponseJobRow:
        if not self._live(claim, now):
            raise RuntimeError("privacy_job_claim_lost")
        row = self.jobs[claim.job.job_id]
        incomplete_components = [
            component
            for component in self.components.values()
            if component.job_id == row.job_id and component.state != "completed"
        ]
        if incomplete_components or not (
            row.transport_reconciled and row.budget_reconciled and row.audit_appended
        ):
            raise RuntimeError("privacy_job_completion_incomplete")
        completed = replace(
            row,
            state="completed",
            lease_owner=None,
            lease_heartbeat_at=None,
            leased_until=None,
            completed_at=now,
            last_error=None,
        )
        self.jobs[row.job_id] = completed
        self.completed.append(row.job_id)
        return completed

    async def retry_pending(
        self,
        claim: PrivacyPostResponseJobClaim,
        reason_code: str,
        now: datetime,
    ) -> None:
        if self.pause_retry.is_set():
            await self.release_retry.wait()
        if not self._live(claim, now):
            raise RuntimeError("privacy_job_claim_lost")
        row = self.jobs[claim.job.job_id]
        self.jobs[row.job_id] = replace(
            row,
            state="pending",
            lease_owner=None,
            lease_heartbeat_at=None,
            leased_until=None,
            last_error=reason_code,
        )
        self.retry_calls.append((row.job_id, reason_code))

    async def outstanding(
        self,
        now: datetime,
    ) -> tuple[PrivacyPostResponseOutstandingJob, ...]:
        if self.corrupt_on_outstanding:
            from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
                PrivacyJobCorrupt,
            )

            raise PrivacyJobCorrupt("privacy_job_row_corrupt")
        return tuple(
            PrivacyPostResponseOutstandingJob(
                raw_job_id=str(row.job_id),
                job_id=row.job_id,
                activation_receipt_id=row.activation_receipt_id,
                state=row.state,
                lease_unexpired=row.leased_until is not None and row.leased_until > now,
                last_error=row.last_error,
            )
            for row in self.jobs.values()
            if row.state != "completed"
        )

    async def has_outstanding_jobs(self, now: datetime) -> bool:
        return bool(await self.outstanding(now))


class LeaseLostBeforeEffectsRepository(MemoryPrivacyJobRepository):
    async def pending_components(
        self,
        claim: PrivacyPostResponseJobClaim,
        now: datetime,
    ) -> tuple[PrivacyPostResponseComponentRow, ...]:
        del claim, now
        raise RuntimeError("privacy_job_lease_lost")


class FailingRecoverRepository(MemoryPrivacyJobRepository):
    async def recover_stale(self, now: datetime) -> int:
        del now
        raise OSError("recover stale failed")


class FailingOutstandingRepository(MemoryPrivacyJobRepository):
    async def outstanding(
        self,
        now: datetime,
    ) -> tuple[PrivacyPostResponseOutstandingJob, ...]:
        del now
        raise OSError("database unavailable")


class StartGate:
    def __init__(self, expected: int) -> None:
        self.expected = expected
        self.started: list[str] = []
        self.all_started = asyncio.Event()

    async def arrive(self, name: str) -> None:
        self.started.append(name)
        if len(self.started) >= self.expected:
            self.all_started.set()
        await self.all_started.wait()


class BlockingStartGate(StartGate):
    def __init__(self, expected: int) -> None:
        super().__init__(expected)
        self.release = asyncio.Event()

    async def arrive(self, name: str) -> None:
        self.started.append(name)
        if len(self.started) >= self.expected:
            self.all_started.set()
        await self.release.wait()


async def _join_exact_worker_tasks(
    worker: PrivacyPostResponseWorker,
    *owners: asyncio.Task[object] | None,
) -> None:
    selected = [task for task in owners if task is not None]
    selected.extend(tuple(worker._owned_tasks))
    exact = tuple({id(task): task for task in selected}.values())
    if exact:
        await asyncio.gather(*exact, return_exceptions=True)
    remaining = tuple(worker._owned_tasks)
    if remaining:
        await asyncio.gather(*remaining, return_exceptions=True)


async def _release_and_join_global_gate(
    worker: PrivacyPostResponseWorker,
    gate: BlockingStartGate,
    *owners: asyncio.Task[object] | None,
) -> None:
    gate.release.set()
    await _join_exact_worker_tasks(worker, *owners)


class ScriptedComponents:
    def __init__(
        self,
        gate: StartGate | None = None,
        *,
        fail: set[PrivacyAckName] | None = None,
        hang: set[PrivacyAckName] | None = None,
        mismatch: set[PrivacyAckName] | None = None,
        generic: set[PrivacyAckName] | None = None,
    ) -> None:
        self.gate = gate
        self.fail = fail or set()
        self.hang = hang or set()
        self.mismatch = mismatch or set()
        self.generic = generic or set()
        self.started: list[str] = []
        self.cancelled: list[str] = []
        self.release_hangs = asyncio.Event()

    async def reconcile(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        self.started.append(f"component:{request.component_code}")
        if self.gate is not None:
            await self.gate.arrive(f"component:{request.component_code}")
        if request.component_code in self.fail:
            raise RuntimeError(f"{request.component_code}_failed")
        if request.component_code in self.hang:
            try:
                await self.release_hangs.wait()
            except asyncio.CancelledError:
                self.cancelled.append(request.component_code)
                raise
        if request.component_code in self.generic:
            return cast(PrivacyComponentAckReceipt, object())
        if request.component_code in self.mismatch:
            return PrivacyComponentAckReceipt(
                job_id=request.job_id,
                component_code=request.component_code,
                authority_generation=request.authority_generation + 1,
                idempotency_key=request.idempotency_key,
                downstream_receipt_id=UUID(int=31_000 + ACK_NAMES.index(request.component_code)),
            )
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
            downstream_receipt_id=UUID(int=30_000 + ACK_NAMES.index(request.component_code)),
            reachy_safety_receipt=safety,
        )

    def require_exact_ack(
        self,
        request: PrivacyComponentAckRequest,
        receipt: PrivacyComponentAckReceipt,
    ) -> None:
        if (
            type(receipt) is not PrivacyComponentAckReceipt
            or receipt.job_id != request.job_id
            or receipt.component_code != request.component_code
            or receipt.authority_generation != request.authority_generation
            or receipt.idempotency_key != request.idempotency_key
        ):
            raise RuntimeError("privacy_component_ack_receipt_scope_mismatch")


class EffectPort:
    def __init__(
        self,
        effect_name: PrivacyEffectName,
        gate: StartGate | None = None,
        *,
        fail: bool = False,
        hang: bool = False,
    ) -> None:
        self.effect_name = effect_name
        self.gate = gate
        self.fail = fail
        self.hang = hang
        self.started: list[str] = []
        self.idempotency_keys: list[str] = []
        self.scopes: list[object] = []
        self.release_hang = asyncio.Event()

    async def reconcile_open_once(
        self,
        job: PrivacyPostResponseJobRow,
        *,
        idempotency_key: str,
        scope: object,
    ) -> PrivacyPostResponseEffectReceipt:
        self.idempotency_keys.append(idempotency_key)
        self.scopes.append(scope)
        self.started.append(self.effect_name)
        if self.gate is not None:
            await self.gate.arrive(self.effect_name)
        if self.fail:
            raise RuntimeError(f"{self.effect_name}_failed")
        if self.hang:
            await self.release_hang.wait()
        return PrivacyPostResponseEffectReceipt(
            job_id=job.job_id,
            effect_name=self.effect_name,
            authority_generation=job.authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=UUID(
                int=40_000 + ("transport", "budget", "audit").index(self.effect_name),
            ),
        )

    async def reconcile_all_open_once(
        self,
        *,
        authority_generation: int,
        idempotency_key: str,
        scope: object,
    ) -> PrivacyPostResponseEffectReceipt:
        self.idempotency_keys.append(idempotency_key)
        self.scopes.append(scope)
        self.started.append(self.effect_name)
        if self.gate is not None:
            await self.gate.arrive(self.effect_name)
        if self.fail:
            raise RuntimeError(f"{self.effect_name}_failed")
        if self.hang:
            await self.release_hang.wait()
        return self._global_receipt(
            authority_generation=authority_generation,
            idempotency_key=idempotency_key,
        )

    def _global_receipt(
        self,
        *,
        authority_generation: int,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        job_id = UUID(int=90_000 + authority_generation)
        return PrivacyPostResponseEffectReceipt(
            job_id=job_id,
            effect_name=self.effect_name,
            authority_generation=authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=UUID(
                int=50_000 + ("transport", "budget", "audit").index(self.effect_name),
            ),
        )


class MismatchingEffectPort(EffectPort):
    async def reconcile_open_once(
        self,
        job: PrivacyPostResponseJobRow,
        *,
        idempotency_key: str,
        scope: object,
    ) -> PrivacyPostResponseEffectReceipt:
        del idempotency_key, scope
        self.started.append(self.effect_name)
        return PrivacyPostResponseEffectReceipt(
            job_id=job.job_id,
            effect_name=self.effect_name,
            authority_generation=job.authority_generation,
            idempotency_key="wrong-idempotency-key",
            downstream_receipt_id=UUID(int=41_000),
        )

    async def reconcile_all_open_once(
        self,
        *,
        authority_generation: int,
        idempotency_key: str,
        scope: object,
    ) -> PrivacyPostResponseEffectReceipt:
        del idempotency_key, scope
        self.started.append(self.effect_name)
        return PrivacyPostResponseEffectReceipt(
            job_id=UUID(int=91_000 + authority_generation),
            effect_name=self.effect_name,
            authority_generation=authority_generation,
            idempotency_key="wrong-global-idempotency-key",
            downstream_receipt_id=UUID(int=51_000),
        )


class AuditPort(EffectPort):
    def __init__(self, gate: StartGate | None = None, *, fail: bool = False) -> None:
        super().__init__("audit", gate, fail=fail)
        self.global_receipts: list[object] = []

    async def append_privacy_once(
        self,
        job: PrivacyPostResponseJobRow,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        self.started.append(self.effect_name)
        if self.gate is not None:
            await self.gate.arrive(self.effect_name)
        if self.fail:
            raise RuntimeError(f"{self.effect_name}_failed")
        return PrivacyPostResponseEffectReceipt(
            job_id=job.job_id,
            effect_name="audit",
            authority_generation=job.authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=UUID(int=40_002),
        )

    async def append_global_privacy_recovery_once(
        self,
        receipt: PrivacyRecoveryReceipt,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        self.global_receipts.append(receipt)
        self.started.append(self.effect_name)
        if self.gate is not None:
            await self.gate.arrive(self.effect_name)
        if self.fail:
            raise RuntimeError(f"{self.effect_name}_failed")
        return self._global_receipt(
            authority_generation=receipt.authority_generation,
            idempotency_key=idempotency_key,
        )


@dataclass(frozen=True, slots=True)
class WorkerScope:
    owner: object
    target: object
    observation: PrivacyAuthorityObservation | None
    deadline: float


class WorkerReconciliationBoundary:
    """Worker-only scope double; it makes no production database coverage claim."""

    def __init__(self, authority: object | None) -> None:
        self.authority = authority
        self.healthy = True
        self.producing_callers: set[asyncio.Task[object]] = set()
        self.issued: list[WorkerScope] = []

    def require_caller_not_producing(self, requester: asyncio.Task[object] | None) -> None:
        if requester in self.producing_callers:
            raise RuntimeError("operation_self_join")

    def issue_scope(
        self,
        *,
        target: object,
        observation: PrivacyAuthorityObservation | None,
        deadline: float,
    ) -> WorkerScope:
        scope = WorkerScope(self, target, observation, deadline)
        self.issued.append(scope)
        return scope

    def require_current(self, scope: WorkerScope) -> None:
        if type(scope) is not WorkerScope or scope.owner is not self:
            raise RuntimeError("privacy_effect_scope_invalid")
        if asyncio.get_running_loop().time() >= scope.deadline:
            raise TimeoutError("privacy_effect_scope_expired")
        if not self.healthy:
            raise RuntimeError("privacy_operation_tracker_unhealthy")
        observation = scope.observation
        if type(observation) is not PrivacyAuthorityObservation or observation.closed is not True:
            raise PermissionError("privacy_effect_observation_closed_required")
        if self.authority is None or self.authority.state_snapshot() != observation:
            raise PermissionError("privacy_generation_stale")


_DEFAULT_AUTHORITY = object()


def worker_with(
    repository: MemoryPrivacyJobRepository,
    clock: ManualClock,
    *,
    components: ScriptedComponents | None = None,
    transport: EffectPort | None = None,
    budget: EffectPort | None = None,
    audit: AuditPort | None = None,
    authority: object = _DEFAULT_AUTHORITY,
    reconciliation_boundary: WorkerReconciliationBoundary | None = None,
    job_timeout: float = 0.2,
    completed_cache_capacity: int = 1_024,
) -> PrivacyPostResponseWorker:
    selected_authority = StaticAuthority(clock) if authority is _DEFAULT_AUTHORITY else authority
    boundary = reconciliation_boundary or WorkerReconciliationBoundary(selected_authority)
    return PrivacyPostResponseWorker(
        repository=repository,
        components=components or ScriptedComponents(),
        transport=transport or EffectPort("transport"),
        budget=budget or EffectPort("budget"),
        audit=audit or AuditPort(),
        receipt_factory=PrivacyRecoveryReceiptFactory(),
        clock=clock,
        reconciliation_boundary=boundary,
        authority=selected_authority,
        job_effect_timeout_seconds=job_timeout,
        global_effect_timeout_seconds=0.05,
        heartbeat_interval_seconds=0.01,
        capacity=1,
        completed_cache_capacity=completed_cache_capacity,
    )


def test_worker_recovery_factory_and_health_guards_fail_closed() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    worker = worker_with(repository, clock)

    assert worker.clock is clock
    assert worker.retry_draft_id is None
    with pytest.raises(ValueError, match="privacy completed cache capacity must be positive"):
        worker_with(repository, clock, completed_cache_capacity=0)
    with pytest.raises(ValueError, match="privacy recovery source"):
        PrivacyRecoveryReceiptFactory().new_global_sweep(
            StaticAuthority(clock).state_snapshot(),
            "manual",
            clock.now(),
        )
    with pytest.raises(TypeError, match="privacy recovery observation invalid"):
        PrivacyRecoveryReceiptFactory().new_global_sweep(
            type(
                "BadObservation",
                (),
                {"process_epoch": "epoch", "generation": True, "closed": True},
            )(),
            "startup_recovery",
            clock.now(),
        )

    assert worker.offer_draft_nowait(draft(300)) is True
    assert worker.offer_draft_nowait(draft(301)) is False
    assert worker.global_sweep_requested is True

    with pytest.raises(RuntimeError, match="privacy_post_response_unhealthy"):
        worker.require_healthy_snapshot()
    worker._durable_state_known = True
    worker._durable_backlog_size = 0
    worker._retry_draft = None
    while not worker._mailbox.empty():
        worker._mailbox.get_nowait()
        worker._mailbox.task_done()
    worker.available = False
    with pytest.raises(RuntimeError, match="privacy_post_response_unhealthy"):
        worker.require_healthy_snapshot()
    worker.available = True
    worker._cycle_started_at = clock.monotonic() - 10
    with pytest.raises(RuntimeError, match="privacy_post_response_unhealthy"):
        worker.require_healthy_snapshot(max_cycle_stall_seconds=5)


@pytest.mark.asyncio
async def test_create_task_failure_closes_coroutine_without_runtime_warning(
    monkeypatch: pytest.MonkeyPatch,
    recwarn: pytest.WarningsRecorder,
) -> None:
    closed = False

    class CloseTrackingCoroutine:
        def close(self) -> None:
            nonlocal closed
            closed = True

        def __await__(self) -> Iterator[None]:
            return iter(())

    def never_started() -> Coroutine[Any, Any, None]:
        return cast(Coroutine[Any, Any, None], CloseTrackingCoroutine())

    def fail_create_task(coroutine, *args, **kwargs):
        del coroutine, args, kwargs
        raise RuntimeError("task allocation failed")

    monkeypatch.setattr(asyncio, "create_task", fail_create_task)

    with pytest.raises(RuntimeError, match="task allocation failed"):
        worker_module._create_task(never_started, name="privacy-test")

    assert closed is True
    assert not [warning for warning in recwarn if warning.category is RuntimeWarning]


@pytest.mark.asyncio
async def test_start_and_collect_reports_creation_failure_timeout_and_task_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    worker = worker_with(repository, clock)

    async def never_started() -> None:
        await asyncio.sleep(0)

    def fail_create_task(coroutine, *args, **kwargs):
        del coroutine, args, kwargs
        raise RuntimeError("task allocation failed")

    monkeypatch.setattr(asyncio, "create_task", fail_create_task)
    results, errors, pending = await worker._start_and_collect(
        {"bad": never_started},
        deadline=asyncio.get_running_loop().time() + 0.01,
    )
    assert results == {}
    assert pending == {}
    assert isinstance(errors["bad"], RuntimeError)

    monkeypatch.undo()
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def ok() -> str:
        return "ok"

    async def failing() -> None:
        raise OSError("downstream corrupt")

    async def slow() -> None:
        started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.set()
            raise

    results, errors, pending = await worker._start_and_collect(
        {"ok": ok, "failing": failing, "slow": slow},
        deadline=asyncio.get_running_loop().time() + 0.01,
        drain_cancelled=frozenset({"slow"}),
    )

    assert await asyncio.wait_for(started.wait(), timeout=0.1) is True
    assert results == {"ok": "ok"}
    assert isinstance(errors["failing"], OSError)
    assert isinstance(errors["slow"], TimeoutError)
    assert tuple(pending) == ("slow",)
    assert cancelled.is_set()


@pytest.mark.asyncio
async def test_start_and_collect_cancellation_preserves_noncancelable_and_cancels_rest() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    worker = worker_with(repository, clock)
    started: set[str] = set()
    all_started = asyncio.Event()
    cancelable_cancelled = asyncio.Event()
    preserved: dict[str, asyncio.Task[object]] = {}

    async def wait_forever(name: str) -> object:
        started.add(name)
        if started == {"reachy", "graph"}:
            all_started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            if name == "graph":
                cancelable_cancelled.set()
            raise
        raise AssertionError("privacy test waiter returned unexpectedly")

    collector = asyncio.create_task(
        worker._start_and_collect(
            {
                "reachy": lambda: wait_forever("reachy"),
                "graph": lambda: wait_forever("graph"),
            },
            deadline=asyncio.get_running_loop().time() + 10,
            noncancelable=frozenset({"reachy"}),
            preserve_noncancelable=preserved.update,
        ),
    )
    try:
        await asyncio.wait_for(
            all_started.wait(),
            timeout=ASYNC_TEST_WAIT_TIMEOUT_SECONDS,
        )

        collector.cancel()
        with pytest.raises(asyncio.CancelledError):
            await collector

        assert set(preserved) == {"reachy"}
        assert preserved["reachy"].done() is False
        assert cancelable_cancelled.is_set()
    finally:
        if not collector.done():
            collector.cancel()
        await asyncio.gather(collector, return_exceptions=True)
        preserved_tasks = tuple(preserved.values())
        for preserved_task in preserved_tasks:
            if not preserved_task.done():
                preserved_task.cancel()
        if preserved_tasks:
            await asyncio.gather(*preserved_tasks, return_exceptions=True)


@pytest.mark.asyncio
async def test_worker_adoption_replaces_failed_ack_and_prunes_orphaned_finished_ack() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    worker = worker_with(repository, clock)
    receipt_id = UUID(int=70_001)

    async def successful_ack() -> object:
        return object()

    async def failed_ack() -> object:
        raise RuntimeError("old ack failed")

    async def pending_ack() -> object:
        await asyncio.Event().wait()
        return object()

    first = asyncio.create_task(successful_ack())
    await first
    retained = asyncio.create_task(pending_ack())
    worker.adopt_inflight_nowait(receipt_id, {"graph": first})
    worker.adopt_inflight_nowait(receipt_id, {"graph": retained})
    assert worker._live_ack_tasks[(receipt_id, "graph")] is first
    assert retained in worker._owned_tasks

    failed = asyncio.create_task(failed_ack())
    await asyncio.gather(failed, return_exceptions=True)
    replacement = asyncio.create_task(pending_ack())
    worker.adopt_inflight_nowait(receipt_id, {"stt": failed})
    worker.adopt_inflight_nowait(receipt_id, {"stt": replacement})
    assert worker._live_ack_tasks[(receipt_id, "stt")] is replacement

    other = asyncio.create_task(pending_ack())
    finished = asyncio.create_task(successful_ack())
    await finished
    worker.adopt_inflight_nowait(UUID(int=70_002), {"graph": other})
    worker.adopt_inflight_nowait(receipt_id, {"tts": finished})
    worker.mark_adoption_orphaned_nowait(receipt_id)

    assert worker.owns_live_ack(UUID(int=70_002), "graph") is True
    assert worker.owns_live_ack(receipt_id, "tts") is False
    assert worker.owns_live_ack(receipt_id, "stt") is True
    replacement.cancel()
    retained.cancel()
    other.cancel()
    await asyncio.gather(replacement, retained, other, return_exceptions=True)


@pytest.mark.asyncio
async def test_worker_rejects_adopted_corrupt_component_receipt_without_publishing_marker() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(310, missing=("graph",))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    worker = worker_with(repository, clock)

    async def wrong_receipt() -> PrivacyComponentAckReceipt:
        return PrivacyComponentAckReceipt(
            job_id=first.job_id,
            component_code="graph",
            authority_generation=first.authority_generation + 1,
            idempotency_key=f"privacy-job:{first.job_id}:component:graph",
            downstream_receipt_id=UUID(int=73_001),
        )

    adopted = asyncio.create_task(wrong_receipt())
    await adopted
    worker.adopt_inflight_nowait(first.activation_receipt_id, {"graph": adopted})

    with pytest.raises(PrivacyEffectBatchError, match="privacy_effect_batch_failed"):
        await worker.process(claim)

    assert repository.components[(first.job_id, "graph")].state == "pending"
    assert repository.component_mark_count == {}
    assert repository.jobs[first.job_id].state == "pending"
    assert repository.retry_calls == [(first.job_id, "worker_error:PrivacyEffectBatchError")]
    assert worker.owns_live_ack(first.activation_receipt_id, "graph") is False


@pytest.mark.asyncio
async def test_worker_rejects_corrupt_effect_receipt_and_keeps_completion_atomic() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(311, missing=())
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    worker = worker_with(repository, clock, transport=MismatchingEffectPort("transport"))

    with pytest.raises(PrivacyEffectBatchError, match="privacy_effect_batch_failed"):
        await worker.process(claim)

    row = repository.jobs[first.job_id]
    assert row.transport_reconciled is False
    assert row.budget_reconciled is True
    assert row.audit_appended is True
    assert row.state == "pending"
    assert repository.completed == []


@pytest.mark.asyncio
async def test_worker_fence_loss_after_effects_prevents_late_markers_and_completion() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(312, missing=("graph",))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    worker = worker_with(repository, clock)
    lease_lost = asyncio.Event()
    lease_lost.set()

    with pytest.raises(PrivacyEffectBatchError, match="privacy_effect_batch_failed"):
        await worker._run_effects_once(claim, lease_lost)

    row = repository.jobs[first.job_id]
    assert repository.components[(first.job_id, "graph")].state == "pending"
    assert row.transport_reconciled is False
    assert row.budget_reconciled is False
    assert row.audit_appended is False
    assert row.state == "processing"
    assert repository.completed == []


@pytest.mark.asyncio
async def test_worker_claim_lost_runtime_error_does_not_retry_under_stale_fence() -> None:
    repository = LeaseLostBeforeEffectsRepository()
    clock = ManualClock()
    first = draft(313, missing=())
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    worker = worker_with(repository, clock)

    with pytest.raises(RuntimeError, match="privacy_job_lease_lost"):
        await worker.process(claim)

    assert repository.retry_calls == []
    assert repository.jobs[first.job_id].state == "processing"


@pytest.mark.asyncio
async def test_worker_refresh_and_startup_fail_closed_edges() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    worker = worker_with(repository, clock)

    repository.corrupt_on_outstanding = True
    with pytest.raises(PrivacyJobCorrupt, match="privacy_job_row_corrupt"):
        await worker._refresh_outstanding_health()
    assert worker.health_snapshot().durable_state_known is True
    assert worker.health_snapshot().durable_corrupt is True

    repository.corrupt_on_outstanding = False

    repository = FailingOutstandingRepository()
    worker = worker_with(repository, clock)
    with pytest.raises(OSError, match="database unavailable"):
        await worker._refresh_outstanding_health()
    assert worker.health_snapshot().durable_state_known is False

    corrupt_repository = MemoryPrivacyJobRepository()
    failed = draft(314, missing=())
    await corrupt_repository.insert_once(failed)
    corrupt_repository.jobs[failed.job_id] = replace(
        corrupt_repository.jobs[failed.job_id],
        state="failed_corrupt",
    )
    worker = worker_with(corrupt_repository, clock)
    with pytest.raises(PrivacyJobCorrupt, match="privacy_job_row_corrupt"):
        await worker.drain_until_quiescent()

    blocked_repository = MemoryPrivacyJobRepository()
    blocked = draft(315, missing=())
    await blocked_repository.insert_once(blocked)
    claim = await blocked_repository.claim_next(clock.now())
    assert claim is not None
    blocked_worker = worker_with(blocked_repository, clock)
    with pytest.raises(PrivacyRecoveryDeferred, match="privacy_recovery_deferred_live_lease"):
        await blocked_worker.drain_until_quiescent(max_wait_seconds=0.02)


@pytest.mark.asyncio
async def test_worker_global_recovery_guards_and_mismatched_receipts_fail_closed() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    authority = StaticAuthority(clock)
    worker = worker_with(repository, clock, authority=authority)
    worker.available = False
    with pytest.raises(RuntimeError, match="privacy_recovery_worker_unavailable"):
        await worker.global_reconcile_once(authority, "startup_recovery")
    with pytest.raises(RuntimeError, match="privacy_recovery_worker_unavailable"):
        await worker.recover_before_ready()

    worker = worker_with(repository, clock, authority=authority)
    authority.closed = False
    with pytest.raises(RuntimeError, match="privacy_global_sweep_requires_closed_authority"):
        await worker.global_reconcile_once(authority, "startup_recovery")

    authority.closed = True
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        transport=MismatchingEffectPort("transport"),
    )
    with pytest.raises(PrivacyEffectBatchError, match="privacy_global_sweep_partial:transport"):
        await worker.global_reconcile_once(authority, "periodic_recovery")
    assert worker.global_sweep_count == 0
    assert len(worker._global_attempts) == 1

    worker = worker_with(
        repository,
        clock,
        authority=authority,
        components=ScriptedComponents(mismatch={"graph"}),
    )
    with pytest.raises(PrivacyEffectBatchError, match="component:graph"):
        await worker.global_reconcile_once(authority, "periodic_recovery")
    assert worker.global_sweep_count == 0


@pytest.mark.asyncio
async def test_worker_global_stale_native_reopen_reclose_denies_final_credit() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    authority = PrivacyAuthorityStore(PROCESS_EPOCH, initial_generation=8)
    authority.close_and_capture()
    original_observation = authority.state_snapshot()
    gate = BlockingStartGate(expected=len(ACK_NAMES) + 3)
    worker = worker_with(
        repository,
        clock,
        authority=cast(Any, authority),
        components=ScriptedComponents(gate),
        transport=EffectPort("transport", gate),
        budget=EffectPort("budget", gate),
        audit=AuditPort(gate),
    )

    reconciliation: asyncio.Task[PrivacyRecoveryReceipt] | None = None
    try:
        reconciliation = asyncio.create_task(
            worker.global_reconcile_once(authority, "periodic_recovery")
        )
        await asyncio.wait_for(gate.all_started.wait(), ASYNC_TEST_WAIT_TIMEOUT_SECONDS)
        authority.reopen_after_verified_owner(original_observation)
        authority.close_and_capture()
        gate.release.set()

        with pytest.raises(PrivacyEffectBatchError, match="privacy_global_sweep_partial:scope"):
            await reconciliation

        assert worker.global_sweep_count == 0
        assert len(worker._global_attempts) == 1
    finally:
        await _release_and_join_global_gate(worker, gate, reconciliation)


@pytest.mark.asyncio
async def test_worker_global_concurrent_duplicate_invocations_credit_only_once() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    authority = PrivacyAuthorityStore(PROCESS_EPOCH, initial_generation=8)
    authority.close_and_capture()
    gate = BlockingStartGate(expected=2 * (len(ACK_NAMES) + 3))
    worker = worker_with(
        repository,
        clock,
        authority=cast(Any, authority),
        components=ScriptedComponents(gate),
        transport=EffectPort("transport", gate),
        budget=EffectPort("budget", gate),
        audit=AuditPort(gate),
    )

    first: asyncio.Task[PrivacyRecoveryReceipt] | None = None
    second: asyncio.Task[PrivacyRecoveryReceipt] | None = None
    try:
        first = asyncio.create_task(worker.global_reconcile_once(authority, "periodic_recovery"))
        second = asyncio.create_task(worker.global_reconcile_once(authority, "periodic_recovery"))
        await asyncio.wait_for(gate.all_started.wait(), ASYNC_TEST_WAIT_TIMEOUT_SECONDS)
        gate.release.set()
        outcomes = await asyncio.gather(first, second, return_exceptions=True)

        assert sum(type(outcome) is PrivacyRecoveryReceipt for outcome in outcomes) == 1
        assert sum(type(outcome) is PrivacyEffectBatchError for outcome in outcomes) == 1
        assert worker.global_sweep_count == 1
    finally:
        await _release_and_join_global_gate(worker, gate, first, second)


@pytest.mark.asyncio
async def test_worker_preflight_rejects_producing_original_caller_before_open_shortcuts() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(901, missing=())
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    authority = StaticAuthority(clock)
    authority.closed = False
    boundary = WorkerReconciliationBoundary(authority)
    current = asyncio.current_task()
    assert current is not None
    boundary.producing_callers.add(current)
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        reconciliation_boundary=boundary,
    )
    worker._remember_completed_claim(first.job_id)

    with pytest.raises(RuntimeError, match="operation_self_join"):
        await worker.process(claim)
    with pytest.raises(RuntimeError, match="operation_self_join"):
        await worker.global_reconcile_once(authority, "periodic_recovery")

    assert worker._active_claims == set()
    assert worker._global_attempts == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_mode", ["snapshot", "open", "unhealthy"])
async def test_worker_job_scope_failure_keeps_audit_and_components_independent(
    failure_mode: str,
) -> None:
    class SnapshotFailureAuthority(StaticAuthority):
        def state_snapshot(self) -> PrivacyAuthorityObservation:
            raise RuntimeError("snapshot unavailable")

    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(902, missing=("graph",))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    authority: StaticAuthority = (
        SnapshotFailureAuthority(clock) if failure_mode == "snapshot" else StaticAuthority(clock)
    )
    if failure_mode == "open":
        authority.closed = False
    boundary = WorkerReconciliationBoundary(authority)
    if failure_mode == "unhealthy":
        boundary.healthy = False
    components = ScriptedComponents()
    transport = EffectPort("transport")
    budget = EffectPort("budget")
    audit = AuditPort()
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        reconciliation_boundary=boundary,
        components=components,
        transport=transport,
        budget=budget,
        audit=audit,
    )

    with pytest.raises(PrivacyEffectBatchError, match="privacy_effect_batch_failed"):
        await worker.process(claim)

    row = repository.jobs[first.job_id]
    assert repository.component_mark_count[(first.job_id, "graph")] == 1
    assert row.audit_appended is True
    assert row.transport_reconciled is False
    assert row.budget_reconciled is False
    assert components.started == ["component:graph"]
    assert transport.started == ["transport"]
    assert budget.started == ["budget"]
    assert audit.started == ["audit"]


@pytest.mark.asyncio
async def test_worker_failed_snapshot_is_not_recaptured_during_effect_attempt() -> None:
    class FailsThenClosesAuthority(StaticAuthority):
        def __init__(self, clock: ManualClock) -> None:
            super().__init__(clock)
            self.snapshot_calls = 0

        def state_snapshot(self) -> PrivacyAuthorityObservation:
            self.snapshot_calls += 1
            if self.snapshot_calls == 1:
                raise RuntimeError("snapshot unavailable")
            return super().state_snapshot()

    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(907, missing=("graph",))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    authority = FailsThenClosesAuthority(clock)
    boundary = WorkerReconciliationBoundary(authority)
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        reconciliation_boundary=boundary,
    )

    with pytest.raises(PrivacyEffectBatchError, match="budget,transport"):
        await worker._run_effects_once(claim, asyncio.Event())

    assert authority.snapshot_calls == 1
    assert boundary.issued[0].observation is None
    row = repository.jobs[first.job_id]
    assert repository.component_mark_count[(first.job_id, "graph")] == 1
    assert row.audit_appended is True


@pytest.mark.asyncio
async def test_worker_uses_loop_deadline_current_observation_and_original_job_identity() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    old_process_epoch = UUID("aaaaaaaa-1111-2222-3333-444444444444")
    current_process_epoch = UUID("bbbbbbbb-1111-2222-3333-444444444444")
    first = replace(
        draft(903, missing=()),
        job_id=uuid5(old_process_epoch, "old-privacy-job"),
        activation_receipt_id=uuid5(old_process_epoch, "old-privacy-receipt"),
    )
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    authority = StaticAuthority(clock, process_epoch=current_process_epoch)
    authority.seed = Seed(91)
    boundary = WorkerReconciliationBoundary(authority)
    transport = EffectPort("transport")
    budget = EffectPort("budget")
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        reconciliation_boundary=boundary,
        transport=transport,
        budget=budget,
        job_timeout=1.0,
    )
    loop = asyncio.get_running_loop()
    started = loop.time()

    await worker.process(claim)

    finished = loop.time()
    scope = boundary.issued[0]
    assert started + 0.9 < scope.deadline <= finished + 1.1
    assert scope.deadline != clock.monotonic() + 1.0
    assert scope.observation == authority.state_snapshot()
    assert old_process_epoch != current_process_epoch
    assert scope.observation is not None
    assert scope.observation.process_epoch == current_process_epoch
    assert scope.target is claim.job
    assert transport.scopes == [scope]
    assert budget.scopes == [scope]
    assert transport.idempotency_keys == [privacy_effect_idempotency_key(first.job_id, "transport")]
    assert budget.idempotency_keys == [privacy_effect_idempotency_key(first.job_id, "budget")]
    row = repository.jobs[first.job_id]
    assert row.job_id == uuid5(old_process_epoch, "old-privacy-job")
    assert row.activation_receipt_id == uuid5(old_process_epoch, "old-privacy-receipt")
    assert row.authority_generation == first.authority_generation
    assert row.transport_reconciled and row.budget_reconciled


@pytest.mark.asyncio
async def test_worker_global_rejects_malformed_observation_and_foreign_authority() -> None:
    class MalformedAuthority:
        def state_snapshot(self) -> PrivacyAuthorityObservation:
            return PrivacyAuthorityObservation(PROCESS_EPOCH, True, 8, 1)

    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    malformed = MalformedAuthority()
    malformed_boundary = WorkerReconciliationBoundary(malformed)
    malformed_worker = worker_with(
        repository,
        clock,
        authority=malformed,
        reconciliation_boundary=malformed_boundary,
    )
    with pytest.raises(ValueError, match="privacy_global_sweep_observation_invalid"):
        await malformed_worker.global_reconcile_once(malformed, "periodic_recovery")
    assert malformed_worker._global_attempts == {}

    authority = StaticAuthority(clock)
    worker = worker_with(repository, clock, authority=authority)
    with pytest.raises(RuntimeError, match="privacy_reconciliation_authority_mismatch"):
        await worker.global_reconcile_once(StaticAuthority(clock), "periodic_recovery")
    assert worker._global_attempts == {}


@pytest.mark.asyncio
async def test_worker_global_attempt_retains_exact_observation_and_four_part_key() -> None:
    class FixedObservationAuthority:
        def __init__(self) -> None:
            self.observation = PrivacyAuthorityObservation(
                PROCESS_EPOCH,
                True,
                93,
                (93 << 2) | 1,
            )

        def state_snapshot(self) -> PrivacyAuthorityObservation:
            return self.observation

    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    authority = FixedObservationAuthority()
    boundary = WorkerReconciliationBoundary(authority)
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        reconciliation_boundary=boundary,
        components=ScriptedComponents(fail={"graph"}),
    )

    with pytest.raises(PrivacyEffectBatchError, match="component:graph"):
        await worker.global_reconcile_once(authority, "periodic_recovery")

    expected_key = (
        "periodic_recovery",
        PROCESS_EPOCH,
        authority.observation.generation,
        authority.observation.raw_word,
    )
    attempt = worker._global_attempts[expected_key]
    assert attempt.observation is authority.observation
    assert boundary.issued[0].target is attempt.receipt


@pytest.mark.asyncio
async def test_worker_retry_uses_fresh_scope_and_same_effect_identity() -> None:
    class FailOnceEffect(EffectPort):
        async def reconcile_open_once(
            self,
            job: PrivacyPostResponseJobRow,
            *,
            idempotency_key: str,
            scope: object,
        ) -> PrivacyPostResponseEffectReceipt:
            if not self.scopes:
                self.scopes.append(scope)
                self.idempotency_keys.append(idempotency_key)
                raise RuntimeError("transport_failed_once")
            return await super().reconcile_open_once(
                job,
                idempotency_key=idempotency_key,
                scope=scope,
            )

    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(904, missing=())
    await repository.insert_once(first)
    first_claim = await repository.claim_next(clock.now())
    assert first_claim is not None
    authority = StaticAuthority(clock)
    boundary = WorkerReconciliationBoundary(authority)
    transport = FailOnceEffect("transport")
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        reconciliation_boundary=boundary,
        transport=transport,
    )

    with pytest.raises(PrivacyEffectBatchError, match="transport"):
        await worker.process(first_claim)
    retry_claim = await repository.claim_next(clock.now())
    assert retry_claim is not None
    await worker.process(retry_claim)

    assert len(transport.scopes) == 2
    assert transport.scopes[0] is not transport.scopes[1]
    assert transport.idempotency_keys[0] == transport.idempotency_keys[1]


@pytest.mark.asyncio
async def test_worker_timed_out_child_keeps_original_scope_while_retry_gets_fresh_scope() -> None:
    class RetainedOnceEffect(EffectPort):
        def __init__(self) -> None:
            super().__init__("transport")
            self.release_old = asyncio.Event()

        async def reconcile_open_once(
            self,
            job: PrivacyPostResponseJobRow,
            *,
            idempotency_key: str,
            scope: object,
        ) -> PrivacyPostResponseEffectReceipt:
            self.scopes.append(scope)
            self.idempotency_keys.append(idempotency_key)
            if len(self.scopes) == 1:
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    await self.release_old.wait()
            return PrivacyPostResponseEffectReceipt.for_job(
                job.job_id,
                "transport",
                authority_generation=job.authority_generation,
                downstream_receipt_id=UUID(int=95_001),
            )

    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(905, missing=())
    await repository.insert_once(first)
    first_claim = await repository.claim_next(clock.now())
    assert first_claim is not None
    authority = StaticAuthority(clock)
    boundary = WorkerReconciliationBoundary(authority)
    transport = RetainedOnceEffect()
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        reconciliation_boundary=boundary,
        transport=transport,
        job_timeout=0.01,
    )

    old_task: asyncio.Task[object] | None = None
    try:
        with pytest.raises(PrivacyEffectBatchError, match="transport"):
            await worker.process(first_claim)
        old_task = next(
            task
            for task in worker._owned_tasks
            if task.get_name() == "privacy-effect:transport" and not task.done()
        )
        retry_claim = await repository.claim_next(clock.now())
        assert retry_claim is not None
        await worker.process(retry_claim)

        assert len(transport.scopes) == 2
        assert transport.scopes[0] is not transport.scopes[1]
        assert transport.idempotency_keys[0] == transport.idempotency_keys[1]
        assert old_task.done() is False
    finally:
        transport.release_old.set()
        await _join_exact_worker_tasks(worker, old_task)


@pytest.mark.asyncio
async def test_worker_marker_commit_is_historical_when_native_recloses_mid_transaction() -> None:
    class TransitioningRepository(MemoryPrivacyJobRepository):
        def __init__(self, authority: PrivacyAuthorityStore) -> None:
            super().__init__()
            self.authority = authority
            self.transitioned = False

        async def mark_effect_once(
            self,
            claim: PrivacyPostResponseJobClaim,
            receipt: PrivacyPostResponseEffectReceipt,
            now: datetime,
        ) -> PrivacyPostResponseJobRow:
            row = await super().mark_effect_once(claim, receipt, now)
            if receipt.effect_name == "transport" and not self.transitioned:
                self.transitioned = True
                observed = self.authority.state_snapshot()
                self.authority.reopen_after_verified_owner(observed)
                self.authority.close_and_capture()
            return row

    clock = ManualClock()
    authority = PrivacyAuthorityStore(PROCESS_EPOCH, initial_generation=96)
    repository = TransitioningRepository(authority)
    first = draft(906, missing=())
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    boundary = WorkerReconciliationBoundary(authority)
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        reconciliation_boundary=boundary,
    )

    with pytest.raises(PrivacyEffectBatchError, match="budget"):
        await worker.process(claim)

    row = repository.jobs[first.job_id]
    assert row.transport_reconciled is True
    assert row.budget_reconciled is False
    assert row.audit_appended is True


@pytest.mark.asyncio
async def test_worker_global_reconcile_forgets_adopted_corrupt_component_receipt() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    authority = StaticAuthority(clock)
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        components=ScriptedComponents(fail={"graph"}),
    )
    with pytest.raises(PrivacyEffectBatchError, match="component:graph"):
        await worker.global_reconcile_once(authority, "periodic_recovery")
    receipt = next(iter(worker._global_attempts.values())).receipt

    async def corrupt_graph_ack() -> PrivacyComponentAckReceipt:
        return PrivacyComponentAckReceipt(
            job_id=receipt.receipt_id,
            component_code="graph",
            authority_generation=receipt.authority_generation + 1,
            idempotency_key=f"privacy-job:{receipt.receipt_id}:component:graph",
            downstream_receipt_id=UUID(int=74_001),
        )

    adopted = asyncio.create_task(corrupt_graph_ack())
    await adopted
    worker.adopt_inflight_nowait(receipt.receipt_id, {"graph": adopted})

    with pytest.raises(PrivacyEffectBatchError, match="component:graph"):
        await worker.global_reconcile_once(authority, "periodic_recovery")

    assert worker.owns_live_ack(receipt.receipt_id, "graph") is False
    assert worker.global_sweep_count == 0


@pytest.mark.asyncio
async def test_periodic_cycle_suppresses_or_clears_sweeps_by_authority_state() -> None:
    clock = ManualClock()
    open_authority = StaticAuthority(clock)
    open_authority.closed = False
    worker = worker_with(
        MemoryPrivacyJobRepository(),
        clock,
        authority=open_authority,
    )
    worker.request_global_sweep_nowait("transient")

    await worker.run_one_periodic_cycle()

    assert worker.global_sweep_requested is False
    assert worker.global_sweep_count == 0

    failed_worker = worker_with(FailingRecoverRepository(), clock, authority=None)
    await failed_worker.run_one_periodic_cycle()
    assert failed_worker.global_sweep_requested is True

    closed_authority = StaticAuthority(clock)
    partial_worker = worker_with(
        MemoryPrivacyJobRepository(),
        clock,
        authority=closed_authority,
        components=ScriptedComponents(fail={"graph"}),
    )
    partial_worker.request_global_sweep_nowait("periodic")
    await partial_worker.run_one_periodic_cycle()
    assert partial_worker.global_sweep_requested is True
    assert partial_worker.global_sweep_count == 0

    complete_worker = worker_with(
        MemoryPrivacyJobRepository(),
        clock,
        authority=closed_authority,
    )
    complete_worker.request_global_sweep_nowait("periodic")
    await complete_worker.run_one_periodic_cycle()
    assert complete_worker.global_sweep_requested is False
    assert complete_worker.global_sweep_count == 1


@pytest.mark.asyncio
async def test_periodic_cycle_reraises_corruption_and_run_loop_records_fatal_errors() -> None:
    clock = ManualClock()
    corrupt_repository = MemoryPrivacyJobRepository()
    corrupt_repository.corrupt_on_outstanding = True
    corrupt_worker = worker_with(corrupt_repository, clock)

    with pytest.raises(PrivacyJobCorrupt, match="privacy_job_row_corrupt"):
        await corrupt_worker.run_one_periodic_cycle()

    unavailable = worker_with(MemoryPrivacyJobRepository(), clock)
    unavailable.available = False
    with pytest.raises(RuntimeError, match="privacy_recovery_worker_unavailable"):
        await unavailable.run_periodically(asyncio.Event(), lambda error: None)

    fatal_errors: list[BaseException] = []
    fatal_worker = worker_with(corrupt_repository, clock)
    with pytest.raises(PrivacyJobCorrupt, match="privacy_job_row_corrupt"):
        await fatal_worker.run_periodically(asyncio.Event(), fatal_errors.append)
    assert fatal_worker.available is False
    assert type(fatal_errors[0]) is PrivacyJobCorrupt


@pytest.mark.asyncio
async def test_run_periodically_distinguishes_shutdown_cancel_from_unexpected_cancel() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = BlockingClock()
    worker = worker_with(repository, clock)
    stop = asyncio.Event()
    fatal_errors: list[BaseException] = []
    running = asyncio.create_task(worker.run_periodically(stop, fatal_errors.append))
    try:
        await asyncio.wait_for(
            clock.sleep_started.wait(),
            timeout=ASYNC_TEST_WAIT_TIMEOUT_SECONDS,
        )

        running.cancel()
        with pytest.raises(asyncio.CancelledError):
            await running
        assert worker.available is False
        assert type(fatal_errors[0]) is asyncio.CancelledError
    finally:
        if not running.done():
            running.cancel()
        await asyncio.gather(running, return_exceptions=True)

    clock = BlockingClock()
    worker = worker_with(MemoryPrivacyJobRepository(), clock)
    stop = asyncio.Event()
    fatal_errors = []
    running = asyncio.create_task(worker.run_periodically(stop, fatal_errors.append))
    try:
        await asyncio.wait_for(
            clock.sleep_started.wait(),
            timeout=ASYNC_TEST_WAIT_TIMEOUT_SECONDS,
        )
        stop.set()
        running.cancel()

        with pytest.raises(asyncio.CancelledError):
            await running
        assert worker.available is True
        assert fatal_errors == []
    finally:
        if not running.done():
            running.cancel()
        await asyncio.gather(running, return_exceptions=True)


@pytest.mark.asyncio
async def test_worker_shutdown_drain_persists_mailbox_and_finishes_privacy_completion() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    worker = worker_with(repository, clock)
    first = draft(316, missing=("identity_buffers",))
    assert worker.offer_draft_nowait(first) is True

    await worker.shutdown_drain()

    assert repository.completed == [first.job_id]
    assert await repository.has_outstanding_jobs(clock.now()) is False
    worker.require_healthy_snapshot()


@pytest.mark.asyncio
async def test_worker_happy_path_starts_all_effects_concurrently_and_completes_once() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(1, missing=("reachy", "identity_buffers"))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    gate = StartGate(expected=5)
    components = ScriptedComponents(gate)
    transport = EffectPort("transport", gate)
    budget = EffectPort("budget", gate)
    audit = AuditPort(gate)
    worker = worker_with(
        repository,
        clock,
        components=components,
        transport=transport,
        budget=budget,
        audit=audit,
    )

    await worker.process(claim)
    await worker.process(claim)

    assert set(gate.started[:5]) == {
        "component:reachy",
        "component:identity_buffers",
        "transport",
        "budget",
        "audit",
    }
    assert repository.completed == [first.job_id]
    assert await repository.has_outstanding_jobs(clock.now()) is False


@pytest.mark.asyncio
async def test_worker_completed_claim_deduplication_cache_is_bounded() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    worker = worker_with(repository, clock, completed_cache_capacity=2)

    for index in range(401, 404):
        item = draft(index, missing=())
        await repository.insert_once(item)
        claim = await repository.claim_next(clock.now())
        assert claim is not None
        await worker.process(claim)

    assert tuple(worker._completed_claims) == (
        UUID(int=20_402),
        UUID(int=20_403),
    )


@pytest.mark.asyncio
async def test_worker_persists_sibling_successes_when_one_effect_fails_and_one_hangs() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(2, missing=("graph", "admin_cache"))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    gate = StartGate(expected=5)
    components = ScriptedComponents(gate, fail={"graph"}, hang={"admin_cache"})
    worker = worker_with(
        repository,
        clock,
        components=components,
        transport=EffectPort("transport", gate),
        budget=EffectPort("budget", gate),
        audit=AuditPort(gate),
        job_timeout=0.01,
    )

    with pytest.raises(PrivacyEffectBatchError, match="privacy_effect_batch_failed"):
        await worker.process(claim)

    row = repository.jobs[first.job_id]
    assert set(gate.started) == {
        "component:graph",
        "component:admin_cache",
        "transport",
        "budget",
        "audit",
    }
    assert row.transport_reconciled is False
    assert row.budget_reconciled is False
    assert row.audit_appended is True
    assert repository.components[(first.job_id, "admin_cache")].state == "pending"
    assert repository.components[(first.job_id, "graph")].state == "pending"
    assert repository.jobs[first.job_id].state == "pending"
    assert repository.retry_calls == [(first.job_id, "worker_error:PrivacyEffectBatchError")]


@pytest.mark.asyncio
async def test_worker_renews_long_claim_and_prevents_second_claim_until_complete() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(3, missing=("reachy",))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    components = ScriptedComponents(hang={"reachy"})
    worker = worker_with(repository, clock, components=components, job_timeout=0.3)
    processing = asyncio.create_task(worker.process(claim))
    await asyncio.sleep(0.05)

    assert repository.renew_count > 0
    assert await repository.claim_next(clock.now()) is None
    components.release_hangs.set()
    await processing

    assert repository.jobs[first.job_id].state == "completed"


@pytest.mark.asyncio
async def test_worker_backlog_counts_inflight_processing_for_readiness() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(33, missing=("reachy",))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    components = ScriptedComponents(hang={"reachy"})
    worker = worker_with(repository, clock, components=components, job_timeout=0.3)
    processing = asyncio.create_task(worker.process(claim))
    await asyncio.sleep(0.05)

    assert worker.unsafe_backlog_size() > 0
    components.release_hangs.set()
    await processing
    assert worker.unsafe_backlog_size() == 0


@pytest.mark.asyncio
async def test_worker_lease_loss_stops_new_markers_and_rejects_late_completion() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(4, missing=("reachy",))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    repository.fail_renew = True
    components = ScriptedComponents(hang={"reachy"})
    worker = worker_with(repository, clock, components=components, job_timeout=0.3)

    with pytest.raises(RuntimeError, match="privacy_job_lease_lost"):
        await worker.process(claim)

    assert worker.unsafe_backlog_size() > 0
    assert worker.owns_live_ack(first.activation_receipt_id, "reachy") is True
    assert components.started.count("component:reachy") == 1
    assert repository.components[(first.job_id, "reachy")].state == "pending"
    assert repository.jobs[first.job_id].state == "processing"

    repository.fail_renew = False
    clock.advance(31)
    await repository.recover_stale(clock.now())
    retry_claim = await repository.claim_next(clock.now())
    assert retry_claim is not None
    retry = asyncio.create_task(worker.process(retry_claim))
    await asyncio.sleep(0.05)

    assert components.started.count("component:reachy") == 1
    components.release_hangs.set()
    await retry

    assert worker.unsafe_backlog_size() == 0
    assert repository.component_mark_count[(first.job_id, "reachy")] == 1
    assert repository.jobs[first.job_id].state == "completed"


@pytest.mark.asyncio
async def test_repeated_job_retry_does_not_retain_adopted_reachy_waiters() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(40, missing=("reachy",))
    await repository.insert_once(first)
    components = ScriptedComponents(hang={"reachy"})
    worker = worker_with(repository, clock, components=components, job_timeout=0.01)

    for _ in range(4):
        claim = await repository.claim_next(clock.now())
        assert claim is not None
        with pytest.raises(PrivacyEffectBatchError, match="privacy_effect_batch_failed"):
            await worker.process(claim)
        await asyncio.sleep(0)
        assert components.started.count("component:reachy") == 1
        assert worker.owns_live_ack(first.activation_receipt_id, "reachy") is True
        assert len(worker._owned_tasks) == 1

    components.release_hangs.set()
    final_claim = await repository.claim_next(clock.now())
    assert final_claim is not None
    await worker.process(final_claim)

    assert worker.owns_live_ack(first.activation_receipt_id, "reachy") is False
    assert worker.unsafe_backlog_size() == 0
    assert repository.component_mark_count[(first.job_id, "reachy")] == 1


@pytest.mark.asyncio
async def test_worker_repeated_cancellation_waits_for_retry_cleanup_then_restores_cancel() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(5, missing=())
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    repository.pause_retry.set()
    worker = worker_with(repository, clock, transport=EffectPort("transport", fail=True))
    processing = asyncio.create_task(worker.process(claim))
    while not repository.pause_retry.is_set():
        await asyncio.sleep(0)
    await asyncio.sleep(0)
    processing.cancel()
    processing.cancel()
    await asyncio.sleep(0)

    assert processing.done() is False
    repository.release_retry.set()
    with pytest.raises(asyncio.CancelledError):
        await processing
    assert repository.jobs[first.job_id].state == "pending"
    assert repository.retry_calls == [(first.job_id, "worker_error:PrivacyEffectBatchError")]


@pytest.mark.asyncio
async def test_worker_mailbox_retry_draft_survives_failed_insert_while_queue_refills() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    worker = worker_with(repository, clock)
    first = draft(6)
    second = draft(7)

    assert worker.offer_draft_nowait(first) is True
    repository.fail_insert_once = OSError("disk full")
    persistence = asyncio.create_task(worker.persist_accepted_drafts())
    await repository.insert_started.wait()
    assert worker.offer_draft_nowait(second) is True
    with pytest.raises(OSError, match="disk full"):
        await persistence

    assert worker.retry_draft_id == first.job_id
    assert worker.queued_draft_ids == (second.job_id,)
    assert worker.global_sweep_requested is True
    repository.fail_insert_once = None
    repository.insert_started.clear()
    await worker.persist_accepted_drafts()
    assert set(repository.jobs) == {first.job_id, second.job_id}


class StaticAuthority:
    def __init__(self, clock: ManualClock, *, process_epoch: UUID = PROCESS_EPOCH) -> None:
        self.clock = clock
        self.process_epoch = process_epoch
        self.seed = Seed(generation=8)
        self.close_count = 0
        self.closed = True

    def close_and_capture(self) -> NativeClose:
        self.close_count += 1
        return NativeClose(
            seed=self.seed,
            closed_monotonic=self.clock.monotonic(),
        )

    def monotonic(self) -> float:
        return self.clock.monotonic()

    def state_snapshot(self) -> PrivacyAuthorityObservation:
        return PrivacyAuthorityObservation(
            process_epoch=self.process_epoch,
            generation=self.seed.generation,
            closed=self.closed,
            raw_word=(self.seed.generation << 2) | (1 if self.closed else 0),
        )

    @property
    def is_closed(self) -> bool:
        return self.closed


class NativeDomainAuthority(StaticAuthority):
    """Authority whose native CLOCK_MONOTONIC domain differs from loop.time()."""

    def __init__(self, clock: ManualClock) -> None:
        super().__init__(clock)
        self.native_monotonic = 12.5

    def close_and_capture(self) -> NativeClose:
        self.close_count += 1
        return NativeClose(
            seed=self.seed,
            closed_monotonic=self.native_monotonic,
        )

    def monotonic(self) -> float:
        return self.native_monotonic


@pytest.mark.asyncio
async def test_worker_startup_requires_authority_and_always_runs_closed_global_sweep() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()

    missing_authority = worker_with(repository, clock, authority=None)
    with pytest.raises(RuntimeError, match="privacy_recovery_authority_required"):
        await missing_authority.recover_before_ready()

    authority = StaticAuthority(clock)
    worker = worker_with(repository, clock, authority=authority)
    await worker.recover_before_ready()

    assert worker.startup_global_sweep_count == 1
    assert worker.health_snapshot().durable_state_known is True


@pytest.mark.asyncio
async def test_failed_global_attempt_cache_discards_unreachable_prior_generations() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    authority = StaticAuthority(clock)
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        components=ScriptedComponents(fail={"graph"}),
    )

    for generation in range(20, 32):
        authority.seed = Seed(generation)
        with pytest.raises(PrivacyEffectBatchError, match="privacy_global_sweep_partial"):
            await worker.global_reconcile_once(authority, "periodic_recovery")

    assert len(worker._global_attempts) == 1


@pytest.mark.asyncio
async def test_global_retry_reuses_unfinished_non_cancelable_reachy_ack() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    authority = StaticAuthority(clock)
    components = ScriptedComponents(hang={"reachy"})
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        components=components,
    )

    with pytest.raises(PrivacyEffectBatchError, match="privacy_global_sweep_partial"):
        await worker.global_reconcile_once(authority, "periodic_recovery")

    receipt = next(iter(worker._global_attempts.values())).receipt
    assert components.started.count("component:reachy") == 1
    assert components.cancelled == []
    assert worker.owns_live_ack(receipt.receipt_id, "reachy") is True

    retry = asyncio.create_task(worker.global_reconcile_once(authority, "periodic_recovery"))
    await asyncio.sleep(0.01)
    assert components.started.count("component:reachy") == 1
    components.release_hangs.set()
    await retry

    assert components.started.count("component:reachy") == 1
    assert worker.owns_live_ack(receipt.receipt_id, "reachy") is False


@pytest.mark.asyncio
async def test_repeated_global_retry_does_not_retain_adopted_reachy_waiters() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    authority = StaticAuthority(clock)
    components = ScriptedComponents(hang={"reachy"})
    worker = worker_with(
        repository,
        clock,
        authority=authority,
        components=components,
    )

    with pytest.raises(PrivacyEffectBatchError, match="privacy_global_sweep_partial"):
        await worker.global_reconcile_once(authority, "periodic_recovery")

    receipt = next(iter(worker._global_attempts.values())).receipt
    initial_backlog = worker.unsafe_backlog_size()
    assert components.started.count("component:reachy") == 1
    assert len(worker._owned_tasks) == 1

    for _ in range(3):
        with pytest.raises(PrivacyEffectBatchError, match="privacy_global_sweep_partial"):
            await worker.global_reconcile_once(authority, "periodic_recovery")
        await asyncio.sleep(0)
        assert components.started.count("component:reachy") == 1
        assert worker.owns_live_ack(receipt.receipt_id, "reachy") is True
        assert len(worker._owned_tasks) == 1
        assert worker.unsafe_backlog_size() == initial_backlog

    components.release_hangs.set()
    await worker.global_reconcile_once(authority, "periodic_recovery")

    assert worker.owns_live_ack(receipt.receipt_id, "reachy") is False
    assert worker.unsafe_backlog_size() == 0


@pytest.mark.asyncio
async def test_worker_harvests_late_adopted_reachy_ack_once_without_duplicate_stop() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(34, missing=("reachy",))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    components = ScriptedComponents(hang={"reachy"})
    worker = worker_with(repository, clock, components=components, job_timeout=0.3)
    request = PrivacyComponentAckRequest(
        job_id=first.job_id,
        component_code="reachy",
        authority_generation=first.authority_generation,
        idempotency_key=f"privacy-job:{first.job_id}:component:reachy",
        turn_id=first.activation.turn_id,
    )
    late_ack = asyncio.create_task(components.reconcile(request), name="late-reachy-ack")
    await asyncio.sleep(0)
    worker.adopt_inflight_nowait(first.activation_receipt_id, {"reachy": late_ack})

    processing = asyncio.create_task(worker.process(claim))
    await asyncio.sleep(0.05)
    assert components.started.count("component:reachy") == 1
    assert worker.unsafe_backlog_size() > 0

    components.release_hangs.set()
    await processing

    assert components.started.count("component:reachy") == 1
    assert repository.component_mark_count[(first.job_id, "reachy")] == 1
    assert worker.unsafe_backlog_size() == 0


@pytest.mark.asyncio
async def test_worker_retries_after_terminal_failed_adopted_ack() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(340, missing=("graph",))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    components = ScriptedComponents(fail={"graph"})
    worker = worker_with(repository, clock, components=components)
    request = PrivacyComponentAckRequest(
        job_id=first.job_id,
        component_code="graph",
        authority_generation=first.authority_generation,
        idempotency_key=f"privacy-job:{first.job_id}:component:graph",
        turn_id=first.activation.turn_id,
    )
    failed_ack = asyncio.create_task(components.reconcile(request))
    await asyncio.gather(failed_ack, return_exceptions=True)
    worker.adopt_inflight_nowait(first.activation_receipt_id, {"graph": failed_ack})

    with pytest.raises(PrivacyEffectBatchError, match="privacy_effect_batch_failed"):
        await worker.process(claim)

    components.fail.clear()
    retry_claim = await repository.claim_next(clock.now())
    assert retry_claim is not None
    await worker.process(retry_claim)

    assert components.started.count("component:graph") == 2
    assert repository.component_mark_count[(first.job_id, "graph")] == 1
    assert worker.owns_live_ack(first.activation_receipt_id, "graph") is False


@pytest.mark.asyncio
async def test_worker_retains_timed_out_reachy_ack_for_retry_without_duplicate_stop() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()
    first = draft(35, missing=("reachy",))
    await repository.insert_once(first)
    claim = await repository.claim_next(clock.now())
    assert claim is not None
    components = ScriptedComponents(hang={"reachy"})
    worker = worker_with(repository, clock, components=components, job_timeout=0.01)

    with pytest.raises(PrivacyEffectBatchError, match="privacy_effect_batch_failed"):
        await worker.process(claim)

    assert components.cancelled == []
    assert components.started.count("component:reachy") == 1
    assert worker.owns_live_ack(first.activation_receipt_id, "reachy") is True

    retry_claim = await repository.claim_next(clock.now())
    assert retry_claim is not None
    components.release_hangs.set()
    await worker.process(retry_claim)

    assert components.started.count("component:reachy") == 1
    assert repository.component_mark_count[(first.job_id, "reachy")] == 1
    assert worker.owns_live_ack(first.activation_receipt_id, "reachy") is False


class SupervisorAckPort(PrivacyComponentAckPort):
    def __init__(self, code: PrivacyAckName, mode: str = "ok") -> None:
        self.code = code
        self.mode = mode
        self.cancel_count = 0
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        self.started.set()
        if self.mode == "hang":
            try:
                await self.release.wait()
            except asyncio.CancelledError:
                self.cancel_count += 1
                raise
        if self.mode == "wrong":
            return PrivacyComponentAckReceipt(
                job_id=request.job_id,
                component_code=request.component_code,
                authority_generation=request.authority_generation + 1,
                idempotency_key=request.idempotency_key,
                downstream_receipt_id=UUID(int=50_000 + ACK_NAMES.index(request.component_code)),
            )
        if self.mode == "generic":
            return cast(PrivacyComponentAckReceipt, object())
        if request.component_code == "reachy" and self.mode == "reachy_incomplete":
            return PrivacyComponentAckReceipt(
                job_id=request.job_id,
                component_code="reachy",
                authority_generation=request.authority_generation,
                idempotency_key=request.idempotency_key,
                downstream_receipt_id=UUID(int=50_001),
                reachy_safety_receipt=SafetyReceipt(
                    turn_id=request.turn_id,
                    playback_stopped=True,
                    motion_stopped=False,
                    buffers_cleared=True,
                ),
            )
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
            downstream_receipt_id=UUID(int=50_000 + ACK_NAMES.index(request.component_code)),
            reachy_safety_receipt=safety,
        )


def component_reconciler_with(
    **modes: str,
) -> tuple[PrivacyComponentReconciler, dict[PrivacyAckName, SupervisorAckPort]]:
    ports = {code: SupervisorAckPort(code, modes.get(code, "ok")) for code in ACK_NAMES}
    return PrivacyComponentReconciler(ports), ports


@pytest.mark.asyncio
async def test_component_reconciler_central_validation_rejects_hostile_and_incomplete_reachy() -> (
    None
):
    class HostileMatchingReceiptPort(PrivacyComponentAckPort):
        async def acknowledge_privacy_component(
            self,
            request: PrivacyComponentAckRequest,
        ) -> PrivacyComponentAckReceipt:
            return cast(
                PrivacyComponentAckReceipt,
                type(
                    "HostileMatchingReceipt",
                    (),
                    {
                        "job_id": request.job_id,
                        "component_code": request.component_code,
                        "authority_generation": request.authority_generation,
                        "idempotency_key": request.idempotency_key,
                        "downstream_receipt_id": UUID(int=55_555),
                        "reachy_safety_receipt": None,
                    },
                )(),
            )

    hostile_ports: dict[PrivacyAckName, PrivacyComponentAckPort] = {
        code: SupervisorAckPort(code) for code in ACK_NAMES
    }
    hostile_ports["identity_buffers"] = HostileMatchingReceiptPort()
    hostile = PrivacyComponentReconciler(hostile_ports)
    request = PrivacyComponentAckRequest.for_job(
        UUID(int=66_000),
        "identity_buffers",
        authority_generation=12,
        turn_id=UUID(int=66_001),
    )

    with pytest.raises(RuntimeError, match="privacy_component_ack_receipt_contract_mismatch"):
        await hostile.reconcile(request)

    incomplete, _ports = component_reconciler_with(reachy="reachy_incomplete")
    reachy_request = PrivacyComponentAckRequest.for_job(
        UUID(int=66_002),
        "reachy",
        authority_generation=12,
        turn_id=UUID(int=66_003),
    )
    with pytest.raises(RuntimeError, match="privacy_reachy_safety_receipt_incomplete"):
        await incomplete.reconcile(reachy_request)


@pytest.mark.asyncio
async def test_component_reconciliation_rejects_malformed_contracts_and_receipts() -> None:
    request = PrivacyComponentAckRequest.for_job(
        UUID(int=67_000),
        "reachy",
        authority_generation=4,
        turn_id=UUID(int=67_001),
    )
    receipt = PrivacyComponentAckReceipt(
        job_id=request.job_id,
        component_code=request.component_code,
        authority_generation=request.authority_generation,
        idempotency_key=request.idempotency_key,
        downstream_receipt_id=UUID(int=67_002),
        reachy_safety_receipt=SafetyReceipt(
            turn_id=request.turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        ),
    )

    with pytest.raises(TypeError, match="privacy job id must be exact UUID"):
        privacy_component_idempotency_key(cast(UUID, "not-a-uuid"), "reachy")
    with pytest.raises(TypeError, match="privacy ack component set must be a tuple"):
        PrivacyComponentAckSet.from_missing(cast(tuple[str, ...], ["reachy"]))
    with pytest.raises(ValueError, match="privacy_ack_component_duplicate"):
        PrivacyComponentAckSet.from_missing(("reachy", "reachy"))
    with pytest.raises(TypeError, match="privacy job id must be exact UUID"):
        PrivacyComponentAckRequest(
            job_id=cast(UUID, "not-a-uuid"),
            component_code="reachy",
            authority_generation=4,
            idempotency_key="x",
            turn_id=None,
        )
    with pytest.raises(TypeError, match="privacy turn id must be exact UUID or None"):
        PrivacyComponentAckRequest(
            job_id=request.job_id,
            component_code="reachy",
            authority_generation=4,
            idempotency_key=request.idempotency_key,
            turn_id=cast(UUID, "not-a-uuid"),
        )
    with pytest.raises(ValueError, match="privacy authority generation must be positive"):
        PrivacyComponentAckRequest(
            job_id=request.job_id,
            component_code="reachy",
            authority_generation=0,
            idempotency_key=request.idempotency_key,
            turn_id=None,
        )
    with pytest.raises(ValueError, match="privacy component idempotency key mismatch"):
        PrivacyComponentAckRequest(
            job_id=request.job_id,
            component_code="reachy",
            authority_generation=4,
            idempotency_key="wrong",
            turn_id=None,
        )
    with pytest.raises(TypeError, match="privacy job id must be exact UUID"):
        PrivacyComponentAckReceipt(
            job_id=cast(UUID, "not-a-uuid"),
            component_code="reachy",
            authority_generation=4,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=UUID(int=67_003),
        )
    with pytest.raises(ValueError, match="privacy authority generation must be positive"):
        PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code="reachy",
            authority_generation=0,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=UUID(int=67_003),
        )
    with pytest.raises(ValueError, match="privacy component idempotency key required"):
        PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code="reachy",
            authority_generation=4,
            idempotency_key="",
            downstream_receipt_id=UUID(int=67_003),
        )
    with pytest.raises(RuntimeError, match="reachy_safety_receipt_contract_mismatch"):
        PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code="reachy",
            authority_generation=4,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=UUID(int=67_003),
            reachy_safety_receipt=cast(SafetyReceipt, object()),
        )

    mismatched = PrivacyComponentAckReceipt(
        job_id=request.job_id,
        component_code=request.component_code,
        authority_generation=request.authority_generation + 1,
        idempotency_key=request.idempotency_key,
        downstream_receipt_id=UUID(int=67_004),
    )
    assert component_receipt_matches_request(request, mismatched) is False
    assert (
        component_receipt_matches_request(
            request,
            cast(PrivacyComponentAckReceipt, object()),
        )
        is False
    )
    with pytest.raises(TypeError, match="privacy_component_ack_request_contract_mismatch"):
        require_component_receipt_matches_request(
            cast(PrivacyComponentAckRequest, object()),
            receipt,
        )
    with pytest.raises(RuntimeError, match="privacy_component_ack_receipt_contract_mismatch"):
        require_component_receipt_matches_request(
            request,
            cast(PrivacyComponentAckReceipt, object()),
        )
    bad_downstream = PrivacyComponentAckReceipt(
        job_id=UUID(int=67_010),
        component_code="graph",
        authority_generation=4,
        idempotency_key=privacy_component_idempotency_key(UUID(int=67_010), "graph"),
        downstream_receipt_id=cast(UUID, "not-a-uuid"),
    )
    graph_request = PrivacyComponentAckRequest.for_job(
        UUID(int=67_010),
        "graph",
        authority_generation=4,
        turn_id=None,
    )
    with pytest.raises(TypeError, match="privacy downstream receipt id must be exact UUID"):
        require_component_receipt_matches_request(graph_request, bad_downstream)

    with pytest.raises(TypeError, match="privacy_component_ack_request_contract_mismatch"):
        require_reachy_safety_receipt(cast(PrivacyComponentAckRequest, object()), None)
    with pytest.raises(RuntimeError, match="privacy_reachy_safety_receipt_incomplete"):
        require_reachy_safety_receipt(request, None)
    with pytest.raises(RuntimeError, match="privacy_reachy_safety_receipt_binding_mismatch"):
        require_reachy_safety_receipt(
            request,
            SafetyReceipt(
                turn_id=UUID(int=67_011),
                playback_stopped=True,
                motion_stopped=True,
                buffers_cleared=True,
            ),
        )
    with pytest.raises(RuntimeError, match="privacy_reachy_safety_receipt_incomplete"):
        require_reachy_safety_receipt(
            request,
            SafetyReceipt(
                turn_id=request.turn_id,
                playback_stopped=True,
                motion_stopped=False,
                buffers_cleared=True,
            ),
        )


@pytest.mark.asyncio
async def test_reachy_ack_adapter_rejects_wrong_scope_and_bad_safety_receipts() -> None:
    class ReachyPort:
        def __init__(self, response: object) -> None:
            self.response = response

        async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
            del turn_id
            return cast(SafetyReceipt, self.response)

    request = PrivacyComponentAckRequest.for_job(
        UUID(int=68_000),
        "reachy",
        authority_generation=5,
        turn_id=UUID(int=68_001),
    )
    adapter = ReachyPrivacyAckAdapter(ReachyPort(object()))
    with pytest.raises(TypeError, match="privacy component ack request must be exact"):
        await adapter.acknowledge_privacy_component(cast(PrivacyComponentAckRequest, object()))
    with pytest.raises(ValueError, match="reachy privacy adapter can only ack reachy"):
        await adapter.acknowledge_privacy_component(
            PrivacyComponentAckRequest.for_job(
                request.job_id,
                "graph",
                authority_generation=request.authority_generation,
                turn_id=request.turn_id,
            )
        )
    with pytest.raises(RuntimeError, match="reachy_safety_receipt_contract_mismatch"):
        await adapter.acknowledge_privacy_component(request)

    mismatch = ReachyPrivacyAckAdapter(
        ReachyPort(
            SafetyReceipt(
                turn_id=UUID(int=68_002),
                playback_stopped=True,
                motion_stopped=True,
                buffers_cleared=True,
            )
        )
    )
    with pytest.raises(RuntimeError, match="reachy_safety_receipt_binding_mismatch"):
        await mismatch.acknowledge_privacy_component(request)

    incomplete = ReachyPrivacyAckAdapter(
        ReachyPort(
            SafetyReceipt(
                turn_id=request.turn_id,
                playback_stopped=True,
                motion_stopped=True,
                buffers_cleared=False,
            )
        )
    )
    with pytest.raises(RuntimeError, match="reachy_safety_receipt_incomplete"):
        await incomplete.acknowledge_privacy_component(request)


@pytest.mark.asyncio
async def test_component_reconciler_registration_and_runtime_edges() -> None:
    with pytest.raises(ValueError, match="privacy_component_ack_ports_unknown"):
        PrivacyComponentReconciler({cast(PrivacyAckName, "unknown"): SupervisorAckPort("reachy")})
    with pytest.raises(ValueError, match="privacy_component_ack_ports_missing"):
        PrivacyComponentReconciler({})

    class DuplicatePorts(Mapping[PrivacyAckName, PrivacyComponentAckPort]):
        def __iter__(self) -> Iterator[PrivacyAckName]:
            duplicates: tuple[PrivacyAckName, PrivacyAckName] = ("reachy", "reachy")
            return iter(duplicates)

        def __len__(self) -> int:
            return 2

        def __getitem__(self, key: PrivacyAckName) -> PrivacyComponentAckPort:
            del key
            return SupervisorAckPort("reachy")

    with pytest.raises(ValueError, match="privacy_component_ack_ports_duplicate"):
        PrivacyComponentReconciler(DuplicatePorts())

    reconciler, _ports = component_reconciler_with()
    assert reconciler.registered_ack_names == ACK_NAMES
    with pytest.raises(TypeError, match="privacy component ack request must be exact"):
        await reconciler.reconcile(cast(PrivacyComponentAckRequest, object()))
    reconciler._ports.pop("graph")
    with pytest.raises(RuntimeError, match="privacy_component_ack_port_missing"):
        await reconciler.reconcile(
            PrivacyComponentAckRequest.for_job(
                UUID(int=69_000),
                "graph",
                authority_generation=6,
                turn_id=None,
            )
        )


class FailingStartRegistry(PrivacyFinishRegistry):
    def start(self, receipt_id: UUID, finish_factory: object) -> asyncio.Task[object]:
        raise MemoryError("task allocation failed")

    def publish(self, receipt: object) -> None:
        raise AssertionError("inline fallback must not publish to failed registry")


@pytest.mark.asyncio
async def test_supervisor_uses_authority_native_monotonic_domain_for_deadline() -> None:
    clock = ManualClock()
    authority = NativeDomainAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    components, _ports = component_reconciler_with()
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=PrivacyFinishRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )

    receipt = await supervisor.activate(activation(19))

    assert receipt.state == "active"
    assert receipt.missing_acknowledgements == ()
    assert supervisor.last_closed_at == 12.5
    assert supervisor.last_deadline == 13.0


@pytest.mark.asyncio
async def test_supervisor_deadline_tail_adopts_hung_ack_without_cancelling_it() -> None:
    clock = ManualClock()
    authority = StaticAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    components, ports = component_reconciler_with(identity_buffers="hang")
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=PrivacyFinishRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )

    receipt = await asyncio.wait_for(supervisor.activate(activation(20)), timeout=0.8)

    assert authority.close_count == 1
    assert receipt.state == "degraded_local_blocked"
    assert receipt.local_authority_closed is True
    assert receipt.missing_acknowledgements == ("identity_buffers",)
    assert worker.owns_live_ack(receipt.receipt_id, "identity_buffers") is True
    assert ports["identity_buffers"].cancel_count == 0
    assert worker.queued_draft_ids == (authority.seed.job_id,)


@pytest.mark.asyncio
async def test_supervisor_registry_start_failure_runs_inline_finish_and_offers_job() -> None:
    clock = ManualClock()
    authority = StaticAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    components, _ports = component_reconciler_with()
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=FailingStartRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )

    receipt = await supervisor.activate(activation(25))

    assert receipt.receipt_id == authority.seed.receipt_id
    assert receipt.state == "degraded_local_blocked"
    assert receipt.recovery_state == "global_sweep_required"
    assert worker.global_sweep_requested is True
    assert worker.queued_draft_ids == (authority.seed.job_id,)


@pytest.mark.asyncio
async def test_supervisor_task_factory_failure_still_signals_recovery_without_leak(
    monkeypatch: pytest.MonkeyPatch,
    recwarn: pytest.WarningsRecorder,
) -> None:
    clock = ManualClock()
    authority = StaticAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    components, _ports = component_reconciler_with()

    def fail_task_factory(coroutine, *args, **kwargs):
        del coroutine, args, kwargs
        raise MemoryError("task allocation failed")

    monkeypatch.setattr(asyncio, "create_task", fail_task_factory)
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=PrivacyFinishRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )

    receipt = await supervisor.activate(activation(250))

    assert receipt.state == "degraded_local_blocked"
    assert receipt.recovery_state == "global_sweep_required"
    assert worker.global_sweep_requested is True
    assert worker.queued_draft_ids == ()
    assert not [warning for warning in recwarn if warning.category is RuntimeWarning]


@pytest.mark.asyncio
async def test_supervisor_registry_fallback_restores_repeated_caller_cancellation() -> None:
    clock = ManualClock()
    authority = StaticAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    components, ports = component_reconciler_with(identity_buffers="hang")
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=FailingStartRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )
    request = asyncio.create_task(supervisor.activate(activation(251)))
    await ports["identity_buffers"].started.wait()

    request.cancel()
    request.cancel()

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(request, timeout=0.8)
    assert request.cancelling() == 2
    assert worker.queued_draft_ids == (authority.seed.job_id,)


class CancelledBarrierRegistry(PrivacyFinishRegistry):
    def start(self, receipt_id: UUID, finish_factory: object) -> asyncio.Task[object]:
        del receipt_id, finish_factory

        async def cancel_owned() -> object:
            await asyncio.Event().wait()
            raise AssertionError("unreachable")

        task = asyncio.create_task(cancel_owned())
        asyncio.get_running_loop().call_soon(task.cancel)
        return task


@pytest.mark.asyncio
async def test_supervisor_owned_barrier_cancellation_degrades_without_cancelling_caller() -> None:
    clock = ManualClock()
    authority = StaticAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    components, _ports = component_reconciler_with()
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=CancelledBarrierRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )

    receipt = await supervisor.activate(activation(252))

    assert receipt.state == "degraded_local_blocked"
    assert receipt.recovery_state == "global_sweep_required"
    current_task = asyncio.current_task()
    assert current_task is not None
    assert current_task.cancelling() == 0


@pytest.mark.asyncio
async def test_supervisor_caller_cancel_wins_same_tick_as_barrier_completion() -> None:
    clock = ManualClock()
    authority = StaticAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    components, _ports = component_reconciler_with()
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=PrivacyFinishRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )
    expected = PrivacyActivationReceipt(
        receipt_id=authority.seed.receipt_id,
        authority_generation=authority.seed.generation,
        local_authority_closed=True,
        edge_acknowledged=True,
        state="active",
        missing_acknowledgements=(),
        source="owner_console",
        reconciliation_pending=True,
        recovery_state="queued_job",
    )
    barrier: asyncio.Future[PrivacyActivationReceipt] = asyncio.get_running_loop().create_future()
    waiter = asyncio.create_task(
        supervisor._await_finish(
            cast(asyncio.Task[PrivacyActivationReceipt], barrier),
            authority.seed,
            "owner_console",
        )
    )
    await asyncio.sleep(0)

    waiter.cancel()
    barrier.set_result(expected)

    with pytest.raises(asyncio.CancelledError):
        await waiter
    assert waiter.cancelling() == 1


@pytest.mark.asyncio
async def test_finish_registry_guard_edges_pending_queries_and_create_task_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValueError, match="privacy finish registry capacity must be positive"):
        PrivacyFinishRegistry(max_entries=0)

    registry = PrivacyFinishRegistry(max_entries=2)

    async def completed() -> None:
        return None

    with pytest.raises(TypeError, match="privacy receipt id must be exact UUID"):
        registry.start(cast(UUID, "not-a-uuid"), completed)
    with pytest.raises(TypeError, match="privacy finish factory must be callable"):
        registry.start(UUID(int=71_010), object())

    receipt_id = UUID(int=71_011)
    barrier = registry.start(receipt_id, completed)
    assert registry.start(receipt_id, completed) is barrier
    await barrier
    assert registry.unobserved_barrier_errors == ()

    pending_id = UUID(int=71_012)

    async def pending() -> None:
        await asyncio.Event().wait()

    pending_barrier = registry.start(pending_id, pending)
    with pytest.raises(LookupError, match="privacy_receipt_pending"):
        registry.query(pending_id)
    with pytest.raises(TypeError, match="privacy receipt must expose exact UUID"):
        registry.publish(object())
    with pytest.raises(LookupError, match="privacy_receipt_unknown_process_epoch"):
        registry.publish(type("Receipt", (), {"receipt_id": UUID(int=71_013)})())
    with pytest.raises(LookupError, match="privacy_receipt_unknown_process_epoch"):
        registry.query(UUID(int=71_014))
    with pytest.raises(LookupError, match="privacy_receipt_unknown_process_epoch"):
        await registry.wait_finished(UUID(int=71_015))

    class CloseFails:
        def __await__(self) -> Iterator[None]:
            return iter(())

        def close(self) -> None:
            raise RuntimeError("close failed")

    def fail_create_task(awaitable, *args, **kwargs):
        del awaitable, args, kwargs
        raise MemoryError("task allocation failed")

    monkeypatch.setattr(asyncio, "create_task", fail_create_task)
    with pytest.raises(MemoryError, match="task allocation failed"):
        registry.start(UUID(int=71_016), lambda: CloseFails())

    pending_barrier.cancel()
    await asyncio.gather(pending_barrier, return_exceptions=True)


@pytest.mark.asyncio
async def test_finish_registry_records_unobserved_barrier_errors_and_capacity_exhaustion() -> None:
    registry = PrivacyFinishRegistry(max_entries=3)

    async def cancelled() -> None:
        await asyncio.Event().wait()

    async def failed() -> None:
        raise PermissionError("finish failed")

    cancelled_id = UUID(int=71_020)
    cancelled_barrier = registry.start(cancelled_id, cancelled)
    cancelled_barrier.cancel()
    await asyncio.gather(cancelled_barrier, return_exceptions=True)

    failed_id = UUID(int=71_021)
    failed_barrier = registry.start(failed_id, failed)
    await asyncio.gather(failed_barrier, return_exceptions=True)

    assert (cancelled_id, "CancelledError") in registry.unobserved_barrier_errors
    assert (failed_id, "PermissionError") in registry.unobserved_barrier_errors

    full = PrivacyFinishRegistry(max_entries=1)
    live_id = UUID(int=71_022)
    live_barrier = full.start(live_id, cancelled)
    with pytest.raises(RuntimeError, match="privacy_finish_registry_capacity_exhausted"):
        full.start(UUID(int=71_023), cancelled)
    live_barrier.cancel()
    await asyncio.gather(live_barrier, return_exceptions=True)


@pytest.mark.asyncio
async def test_finish_registry_evicts_only_terminal_entries_at_fixed_capacity() -> None:
    registry = PrivacyFinishRegistry(max_entries=2)

    class Receipt:
        def __init__(self, receipt_id: UUID) -> None:
            self.receipt_id = receipt_id

    async def completed() -> None:
        return None

    ids = (UUID(int=71_001), UUID(int=71_002), UUID(int=71_003))
    for receipt_id in ids:
        barrier = registry.start(receipt_id, completed)
        await barrier
        registry.publish(Receipt(receipt_id))

    with pytest.raises(LookupError, match="privacy_receipt_unknown_process_epoch"):
        registry.query(ids[0])
    second = cast(Receipt, registry.query(ids[1]))
    third = cast(Receipt, registry.query(ids[2]))
    assert second.receipt_id == ids[1]
    assert third.receipt_id == ids[2]


@pytest.mark.asyncio
async def test_supervisor_ack_task_start_failure_adopts_already_started_ack(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = ManualClock()
    authority = StaticAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    components, ports = component_reconciler_with(identity_buffers="hang")
    real_create_task = asyncio.create_task

    def fail_one_ack_task(coroutine, *args, **kwargs):
        if kwargs.get("name") == "privacy-ack:llm":
            raise RuntimeError("task allocation failed")
        return real_create_task(coroutine, *args, **kwargs)

    monkeypatch.setattr(asyncio, "create_task", fail_one_ack_task)
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=PrivacyFinishRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )

    receipt = await supervisor.activate(activation(26))

    assert receipt.state == "degraded_local_blocked"
    assert set(receipt.missing_acknowledgements) == {"llm", "identity_buffers"}
    assert worker.owns_live_ack(receipt.receipt_id, "identity_buffers") is True
    assert ports["identity_buffers"].cancel_count == 0
    assert worker.global_sweep_requested is True
    assert worker.queued_draft_ids == (authority.seed.job_id,)


@pytest.mark.asyncio
async def test_supervisor_failed_offer_prunes_terminal_orphaned_ack() -> None:
    clock = ManualClock()
    authority = StaticAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    queued = draft(29)
    assert worker.offer_draft_nowait(queued) is True
    components, ports = component_reconciler_with(identity_buffers="hang")
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=PrivacyFinishRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )

    receipt = await supervisor.activate(activation(29))

    assert receipt.recovery_state == "global_sweep_required"
    assert worker.queued_draft_ids == (queued.job_id,)
    assert worker.owns_live_ack(receipt.receipt_id, "identity_buffers") is True
    ports["identity_buffers"].release.set()
    await asyncio.sleep(0)
    await asyncio.sleep(0)

    assert worker.owns_live_ack(receipt.receipt_id, "identity_buffers") is False
    assert worker.unsafe_backlog_size() == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ("wrong", "generic", "reachy_incomplete"))
async def test_supervisor_reachy_mismatch_never_counts_as_edge_ack(mode: str) -> None:
    clock = ManualClock()
    authority = StaticAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    components, _ports = component_reconciler_with(reachy=mode)
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=PrivacyFinishRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )

    receipt = await supervisor.activate(activation(30))

    assert receipt.edge_acknowledged is False
    assert "reachy" in receipt.missing_acknowledgements
    assert receipt.state == "degraded_local_blocked"


@pytest.mark.asyncio
async def test_supervisor_caller_cancellation_preserves_queryable_finish_and_single_job() -> None:
    clock = ManualClock()
    authority = StaticAuthority(clock)
    repository = MemoryPrivacyJobRepository()
    worker = worker_with(repository, clock)
    components, ports = component_reconciler_with(identity_buffers="hang")
    registry = PrivacyFinishRegistry()
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=registry,
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )
    request = asyncio.create_task(supervisor.activate(activation(40)))
    await ports["identity_buffers"].started.wait()
    request.cancel()

    with pytest.raises(asyncio.CancelledError):
        await request
    await registry.wait_finished(authority.seed.receipt_id)

    receipt = cast(PrivacyActivationReceipt, registry.query(authority.seed.receipt_id))
    assert receipt.receipt_id == authority.seed.receipt_id
    assert worker.queued_draft_ids == (authority.seed.job_id,)


@pytest.mark.asyncio
async def test_activation_lock_releases_late_ticket_after_timeout() -> None:
    clock = ManualClock()
    lock = CancellationSafePrivacyActivationLock(clock.monotonic)
    held = await lock.acquire_until(clock.monotonic() + 1)

    with pytest.raises(TimeoutError):
        await lock.acquire_until(clock.monotonic())
    held.release()

    assert lock.locked is False
    assert lock.late_ticket_count == 0


class LifecycleWorker:
    def __init__(self) -> None:
        self.available = True
        self.recovered = False
        self.started = asyncio.Event()
        self.stop_seen = False
        self.fail_recovery: BaseException | None = None
        self.fail_worker: BaseException | None = None
        self.backlog = 0
        self.drain_called = False
        self.defer_recovery_count = 0

    def unsafe_backlog_size(self) -> int:
        return self.backlog

    async def recover_before_ready(self) -> object:
        if self.defer_recovery_count > 0:
            self.defer_recovery_count -= 1
            raise PrivacyRecoveryDeferred("privacy_recovery_deferred_live_lease")
        if self.fail_recovery is not None:
            raise self.fail_recovery
        self.recovered = True
        return object()

    async def run_periodically(self, stop: asyncio.Event, on_fatal) -> None:
        self.started.set()
        if self.fail_worker is not None:
            on_fatal(self.fail_worker)
            raise self.fail_worker
        await stop.wait()
        self.stop_seen = True

    async def shutdown_drain(self) -> None:
        self.drain_called = True
        self.backlog = 0


class ShutdownOrderingWorker(LifecycleWorker):
    def __init__(self) -> None:
        super().__init__()
        self.periodic_alive = False
        self.drain_while_periodic_alive = False

    async def run_periodically(self, stop: asyncio.Event, on_fatal) -> None:
        del on_fatal
        self.periodic_alive = True
        self.started.set()
        try:
            await stop.wait()
            await asyncio.Event().wait()
        finally:
            self.periodic_alive = False

    async def shutdown_drain(self) -> None:
        self.drain_while_periodic_alive = self.periodic_alive
        await super().shutdown_drain()


@pytest.mark.asyncio
async def test_lifecycle_recovers_before_ready_and_fails_closed_on_worker_death() -> None:
    worker = LifecycleWorker()
    lifecycle = PrivacyPostResponseLifecycle(worker=worker, max_safe_backlog=2)

    await lifecycle.start()
    lifecycle.require_ready()
    assert worker.recovered is True

    await lifecycle.stop()
    with pytest.raises(RuntimeError, match="privacy_post_response_unhealthy"):
        lifecycle.require_ready()

    dead = LifecycleWorker()
    dead.fail_worker = RuntimeError("boom")
    unhealthy = PrivacyPostResponseLifecycle(worker=dead, max_safe_backlog=2)
    with pytest.raises(RuntimeError, match="privacy_post_response_unhealthy"):
        await unhealthy.start()
    with pytest.raises(RuntimeError, match="privacy_post_response_unhealthy"):
        unhealthy.require_ready()


@pytest.mark.asyncio
async def test_lifecycle_polls_recovery_deferral_until_safe_before_ready() -> None:
    worker = LifecycleWorker()
    worker.defer_recovery_count = 1
    lifecycle = PrivacyPostResponseLifecycle(worker=worker, max_safe_backlog=2)

    await lifecycle.start()
    lifecycle.require_ready()

    assert worker.recovered is True
    await lifecycle.stop()


@pytest.mark.asyncio
async def test_lifecycle_stop_cancels_periodic_before_shutdown_drain() -> None:
    worker = ShutdownOrderingWorker()
    lifecycle = PrivacyPostResponseLifecycle(worker=worker, max_safe_backlog=2)

    await lifecycle.start()
    await worker.started.wait()
    await lifecycle.stop()

    assert worker.drain_called is True
    assert worker.drain_while_periodic_alive is False


@pytest.mark.asyncio
async def test_lifecycle_blocks_readiness_on_backlog_corruption_and_shutdown_drains() -> None:
    worker = LifecycleWorker()
    worker.backlog = 3
    lifecycle = PrivacyPostResponseLifecycle(worker=worker, max_safe_backlog=2)
    with pytest.raises(RuntimeError, match="privacy_post_response_backlog_unsafe"):
        await lifecycle.start()
    assert worker.recovered is False

    corrupt = LifecycleWorker()
    corrupt.fail_recovery = RuntimeError("privacy_job_row_corrupt")
    corrupt_lifecycle = PrivacyPostResponseLifecycle(worker=corrupt, max_safe_backlog=2)
    with pytest.raises(RuntimeError, match="privacy_post_response_recovery_failed"):
        await corrupt_lifecycle.start()

    drain = LifecycleWorker()
    draining = PrivacyPostResponseLifecycle(worker=drain, max_safe_backlog=2)
    await draining.start()
    drain.backlog = 1
    await draining.stop()
    assert drain.drain_called is True
    assert drain.backlog == 0
