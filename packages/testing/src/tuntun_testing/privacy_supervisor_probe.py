from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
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
from tuntun_core.services.privacy.post_response_jobs import PrivacyPostResponseJobDraft
from tuntun_core.services.privacy.supervisor import (
    CancellationSafePrivacyActivationLock,
    PrivacyActivationReceipt,
    PrivacySupervisor,
)
from tuntun_core.services.resilience.backpressure import PriorityLane, WorkQueueFullError
from tuntun_core.services.resilience.circuit_breaker import (
    CircuitBreaker,
    CircuitOpenError,
    CircuitState,
)
from tuntun_core.workers.privacy_post_response_worker import (
    PrivacyPostResponseWorker,
    PrivacyRecoveryReceiptFactory,
)

_NOW = datetime(2026, 8, 27, 1, 2, 3, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class PrivacySupervisorProbeResult:
    elapsed_ms: int
    receipt: PrivacyActivationReceipt
    reachy_stop_calls: tuple[UUID | None, ...]
    work_queue_full_observed: bool
    safety_queue_evictions: int
    circuit_open_observed: bool
    post_response_queue_saturated: bool
    global_sweep_requested: bool


@dataclass(frozen=True, slots=True)
class _ProbeClosureSeed:
    process_epoch: UUID
    generation: int
    exhausted: bool = False

    @property
    def receipt_id(self) -> UUID:
        return uuid5(self.process_epoch, f"activation-receipt:{self.generation}")

    @property
    def job_id(self) -> UUID:
        return uuid5(self.process_epoch, f"post-response-job:{self.generation}")


@dataclass(frozen=True, slots=True)
class _ProbeNativeClose:
    seed: _ProbeClosureSeed
    closed_monotonic: float


@dataclass(frozen=True, slots=True)
class _ProbeAuthorityObservation:
    process_epoch: UUID
    generation: int
    closed: bool


class _ProbeAuthority:
    def __init__(self, process_epoch: UUID) -> None:
        self._process_epoch = process_epoch
        self._generation = 1
        self._closed = False
        self._closed_monotonic: float | None = None

    def monotonic(self) -> float:
        return time.monotonic()

    def close_and_capture(self) -> _ProbeNativeClose:
        self._closed = True
        self._generation += 1
        self._closed_monotonic = self.monotonic()
        return _ProbeNativeClose(
            seed=_ProbeClosureSeed(
                process_epoch=self._process_epoch,
                generation=self._generation,
            ),
            closed_monotonic=self._closed_monotonic,
        )

    def state_snapshot(self) -> _ProbeAuthorityObservation:
        return _ProbeAuthorityObservation(
            process_epoch=self._process_epoch,
            generation=self._generation,
            closed=self._closed,
        )


class _ProbeClock:
    def __init__(self) -> None:
        self._now = _NOW
        self._monotonic = 100.0

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._monotonic

    async def sleep(self, seconds: float) -> None:
        self._monotonic += seconds
        self._now += timedelta(seconds=seconds)
        await asyncio.sleep(0)

    async def wait_or_stop(self, stop: asyncio.Event, *, seconds: float) -> None:
        if stop.is_set():
            return
        await self.sleep(seconds)


class _SlowProviderTimeout(Exception):
    pass


class _CircuitBreakerAckPort:
    def __init__(self, component_code: PrivacyAckName, clock: _ProbeClock) -> None:
        self._component_code = component_code
        self._breaker = CircuitBreaker(
            clock=clock,
            transient_errors=(_SlowProviderTimeout,),
            failure_threshold=1,
            recovery_timeout_seconds=60.0,
        )
        self.slow_provider_observed = False
        self.circuit_open_observed = False

    async def prime_slow_provider_failure(self) -> None:
        async def fail_slow_provider() -> None:
            raise _SlowProviderTimeout("slow_provider_timeout")

        try:
            await self._breaker.call(fail_slow_provider)
        except _SlowProviderTimeout:
            self.slow_provider_observed = True
        if self._breaker.snapshot().state is not CircuitState.OPEN:
            raise AssertionError("privacy probe circuit did not open")

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        if request.component_code != self._component_code:
            raise AssertionError("privacy probe component mismatch")

        async def unreachable_provider_call() -> None:
            raise AssertionError("open circuit admitted a slow provider")

        try:
            await self._breaker.call(unreachable_provider_call)
        except CircuitOpenError:
            self.circuit_open_observed = True

        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=uuid5(
                request.job_id,
                f"b2-circuit-ack:{request.component_code}:{request.authority_generation}",
            ),
        )


class _QueuedReachyStopAll:
    def __init__(self) -> None:
        self._lane = PriorityLane[str](safety_capacity=1, work_capacity=1)
        self.work_queue_full_observed = False
        self.stop_calls: list[UUID | None] = []

    async def prime_saturated_queue(self) -> None:
        await self._lane.put_work("ordinary-playback")
        try:
            await self._lane.put_work("overflow-provider")
        except WorkQueueFullError:
            self.work_queue_full_observed = True
        await self._lane.put_safety("older-safety-stop")

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stop_calls.append(turn_id)
        await self._lane.put_safety("privacy-stop")
        admitted = await self._lane.next()
        if admitted != "privacy-stop":
            raise AssertionError("privacy stop did not preempt ordinary work")
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )

    @property
    def safety_queue_evictions(self) -> int:
        return int(self._lane.snapshot().evicted_safety_items)


class _UnusedPrivacyJobRepository:
    async def insert_once(self, draft: PrivacyPostResponseJobDraft) -> PrivacyPostResponseJobDraft:
        return draft


class _UnusedEffectPort:
    async def reconcile_privacy_effect(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError("privacy probe should not drain post-response effects")


def _draft_for_prefill(turn_index: int) -> PrivacyPostResponseJobDraft:
    process_epoch = uuid5(NAMESPACE_URL, f"tuntun-b2-prefill:{turn_index}")
    return PrivacyPostResponseJobDraft(
        job_id=uuid5(process_epoch, "post-response-job"),
        activation_receipt_id=uuid5(process_epoch, "activation-receipt"),
        authority_generation=1,
        activation=PrivacyActivation(
            source="watchdog",
            turn_id=uuid5(process_epoch, "turn"),
        ),
        receipt_state="active",
        local_authority_closed=True,
        edge_acknowledged=True,
        missing_ack_codes=(),
        recovery_state="queued_job",
        created_at=_NOW,
    )


async def run_privacy_supervisor_activation_probe(
    turn_index: int,
) -> PrivacySupervisorProbeResult:
    if type(turn_index) is not int or turn_index < 0:
        raise ValueError("invalid-b2-evidence")

    clock = _ProbeClock()
    process_epoch = uuid5(NAMESPACE_URL, f"tuntun-b2-privacy:{turn_index}")
    turn_id = uuid5(process_epoch, "turn")
    authority = _ProbeAuthority(process_epoch)

    reachy = _QueuedReachyStopAll()
    await reachy.prime_saturated_queue()
    slow_ports: list[_CircuitBreakerAckPort] = []
    ack_ports: dict[PrivacyAckName, PrivacyComponentAckPort] = {
        "reachy": ReachyPrivacyAckAdapter(reachy),
    }
    for name in ACK_NAMES:
        if name == "reachy":
            continue
        port = _CircuitBreakerAckPort(name, clock)
        await port.prime_slow_provider_failure()
        slow_ports.append(port)
        ack_ports[name] = port

    components = PrivacyComponentReconciler(ack_ports)
    worker = PrivacyPostResponseWorker(
        repository=_UnusedPrivacyJobRepository(),
        components=components,
        transport=_UnusedEffectPort(),
        budget=_UnusedEffectPort(),
        audit=_UnusedEffectPort(),
        receipt_factory=PrivacyRecoveryReceiptFactory(),
        clock=clock,
        authority=authority,
        capacity=1,
    )
    if not worker.offer_draft_nowait(_draft_for_prefill(turn_index)):
        raise AssertionError("privacy probe prefill failed")

    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=PrivacyFinishRegistry(),
        post_response=worker,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
    )
    started = time.monotonic_ns()
    receipt = await supervisor.activate(
        PrivacyActivation(source="watchdog", turn_id=turn_id),
    )
    elapsed_ms = (time.monotonic_ns() - started + 999_999) // 1_000_000
    post_response_queue_saturated = worker.unsafe_backlog_size() >= 1
    result = PrivacySupervisorProbeResult(
        elapsed_ms=elapsed_ms,
        receipt=receipt,
        reachy_stop_calls=tuple(reachy.stop_calls),
        work_queue_full_observed=reachy.work_queue_full_observed,
        safety_queue_evictions=reachy.safety_queue_evictions,
        circuit_open_observed=all(port.circuit_open_observed for port in slow_ports),
        post_response_queue_saturated=post_response_queue_saturated,
        global_sweep_requested=worker.global_sweep_requested,
    )
    if (
        not result.receipt.local_authority_closed
        or not result.receipt.edge_acknowledged
        or result.receipt.recovery_state != "global_sweep_required"
        or result.receipt.authority_generation < 1
        or result.reachy_stop_calls != (turn_id,)
        or not result.work_queue_full_observed
        or result.safety_queue_evictions < 1
        or not result.circuit_open_observed
        or not result.post_response_queue_saturated
        or not result.global_sweep_requested
    ):
        raise AssertionError("privacy-block-failed")
    return result


async def measure_privacy_supervisor_block_ms(turn_index: int) -> int:
    return (await run_privacy_supervisor_activation_probe(turn_index)).elapsed_ms
