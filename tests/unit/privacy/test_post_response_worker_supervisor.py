# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.bootstrap.lifecycle import PrivacyPostResponseLifecycle
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyAckName,
    PrivacyComponentAckPort,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    PrivacyComponentReconciler,
)
from tuntun_core.services.privacy.finish_registry import PrivacyFinishRegistry
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyEffectName,
    PrivacyPostResponseComponentRow,
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
    PrivacyPostResponseJobDraft,
    PrivacyPostResponseJobRow,
    PrivacyPostResponseOutstandingJob,
)
from tuntun_core.services.privacy.supervisor import (
    CancellationSafePrivacyActivationLock,
    PrivacyActivationReceipt,
    PrivacySupervisor,
)
from tuntun_core.workers.privacy_post_response_worker import (
    PrivacyEffectBatchError,
    PrivacyPostResponseWorker,
    PrivacyRecoveryDeferred,
    PrivacyRecoveryReceiptFactory,
)

NOW = datetime(2026, 8, 27, 1, 2, 3, tzinfo=UTC)
PROCESS_EPOCH = UUID("11111111-2222-3333-4444-555555555555")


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


class ScriptedComponents:
    def __init__(
        self,
        gate: StartGate | None = None,
        *,
        fail: set[PrivacyAckName] | None = None,
        hang: set[PrivacyAckName] | None = None,
    ) -> None:
        self.gate = gate
        self.fail = fail or set()
        self.hang = hang or set()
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
        self.release_hang = asyncio.Event()

    async def reconcile_open_once(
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
        return await self.reconcile_open_once(job, idempotency_key=idempotency_key)

    async def append_global_privacy_recovery_once(
        self,
        receipt: object,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        self.global_receipts.append(receipt)
        return await self.reconcile_all_open_once(
            authority_generation=receipt.authority_generation,
            idempotency_key=idempotency_key,
        )


def worker_with(
    repository: MemoryPrivacyJobRepository,
    clock: ManualClock,
    *,
    components: ScriptedComponents | None = None,
    transport: EffectPort | None = None,
    budget: EffectPort | None = None,
    audit: AuditPort | None = None,
    authority: StaticAuthority | None = None,
    job_timeout: float = 0.2,
    completed_cache_capacity: int = 1_024,
) -> PrivacyPostResponseWorker:
    return PrivacyPostResponseWorker(
        repository=repository,
        components=components or ScriptedComponents(),
        transport=transport or EffectPort("transport"),
        budget=budget or EffectPort("budget"),
        audit=audit or AuditPort(),
        receipt_factory=PrivacyRecoveryReceiptFactory(),
        clock=clock,
        authority=authority,
        job_effect_timeout_seconds=job_timeout,
        global_effect_timeout_seconds=0.05,
        heartbeat_interval_seconds=0.01,
        capacity=1,
        completed_cache_capacity=completed_cache_capacity,
    )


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
    assert row.transport_reconciled and row.budget_reconciled and row.audit_appended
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
    def __init__(self, clock: ManualClock) -> None:
        self.clock = clock
        self.seed = Seed(generation=8)
        self.close_count = 0
        self.closed = True

    def close_and_capture(self) -> NativeClose:
        self.close_count += 1
        return NativeClose(
            seed=self.seed,
            closed_monotonic=self.clock.monotonic(),
        )

    def state_snapshot(self) -> object:
        return type(
            "Observation",
            (),
            {
                "process_epoch": PROCESS_EPOCH,
                "generation": self.seed.generation,
                "closed": self.closed,
            },
        )()

    @property
    def is_closed(self) -> bool:
        return self.closed


@pytest.mark.asyncio
async def test_worker_startup_requires_authority_and_always_runs_closed_global_sweep() -> None:
    repository = MemoryPrivacyJobRepository()
    clock = ManualClock()

    missing_authority = worker_with(repository, clock)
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

    receipt = next(iter(worker._global_attempts.values()))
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

    receipt = next(iter(worker._global_attempts.values()))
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
) -> tuple[PrivacyComponentReconciler, dict[str, SupervisorAckPort]]:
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


class FailingStartRegistry(PrivacyFinishRegistry):
    def start(self, receipt_id: UUID, finish_factory: object) -> asyncio.Task[object]:
        raise MemoryError("task allocation failed")

    def publish(self, receipt: object) -> None:
        raise AssertionError("inline fallback must not publish to failed registry")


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
        activation_lock=CancellationSafePrivacyActivationLock(clock.monotonic),
        clock=clock,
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
        activation_lock=CancellationSafePrivacyActivationLock(clock.monotonic),
        clock=clock,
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
        activation_lock=CancellationSafePrivacyActivationLock(clock.monotonic),
        clock=clock,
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
        activation_lock=CancellationSafePrivacyActivationLock(clock.monotonic),
        clock=clock,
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
        activation_lock=CancellationSafePrivacyActivationLock(clock.monotonic),
        clock=clock,
    )

    receipt = await supervisor.activate(activation(252))

    assert receipt.state == "degraded_local_blocked"
    assert receipt.recovery_state == "global_sweep_required"
    assert asyncio.current_task() is not None
    assert asyncio.current_task().cancelling() == 0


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
        activation_lock=CancellationSafePrivacyActivationLock(clock.monotonic),
        clock=clock,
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
    assert registry.query(ids[1]).receipt_id == ids[1]
    assert registry.query(ids[2]).receipt_id == ids[2]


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
        activation_lock=CancellationSafePrivacyActivationLock(clock.monotonic),
        clock=clock,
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
        activation_lock=CancellationSafePrivacyActivationLock(clock.monotonic),
        clock=clock,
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
        activation_lock=CancellationSafePrivacyActivationLock(clock.monotonic),
        clock=clock,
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
        activation_lock=CancellationSafePrivacyActivationLock(clock.monotonic),
        clock=clock,
    )
    request = asyncio.create_task(supervisor.activate(activation(40)))
    await ports["identity_buffers"].started.wait()
    request.cancel()

    with pytest.raises(asyncio.CancelledError):
        await request
    await registry.wait_finished(authority.seed.receipt_id)

    receipt = registry.query(authority.seed.receipt_id)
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
