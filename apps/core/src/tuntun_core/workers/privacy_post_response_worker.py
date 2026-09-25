from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import Callable, Coroutine
from contextlib import suppress
from dataclasses import dataclass
from itertools import count
from typing import Any, Protocol, cast
from uuid import UUID, uuid5

from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
    PrivacyJobCorrupt,
    PrivacyJobLeaseLost,
)
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityObservation
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyAckName,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    require_component_receipt_matches_request,
)
from tuntun_core.services.privacy.observations import (
    OperationOrigin,
    PrivacyObservationOperation,
    PrivacyObservationStore,
)
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyEffectName,
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
    PrivacyPostResponseJobDraft,
    PrivacyPostResponseOutstandingJob,
    privacy_effect_idempotency_key,
    privacy_global_effect_idempotency_key,
    require_effect_receipt_matches_job,
    require_global_effect_receipt_matches,
)
from tuntun_privacy_atomic import GENERATION_MAX, decode_word

JOB_EFFECT_TIMEOUT_SECONDS = 120.0
GLOBAL_EFFECT_TIMEOUT_SECONDS = 15.0
HEARTBEAT_INTERVAL_SECONDS = 10.0
STARTUP_RECOVERY_WAIT_SECONDS = 35.0


class PrivacyEffectBatchError(RuntimeError):
    """One or more independent post-response effects failed or timed out."""


class PrivacyRecoveryDeferred(RuntimeError):
    """Startup recovery is waiting on a still-live foreign lease."""


class ClockPort(Protocol):
    def now(self) -> Any: ...

    def monotonic(self) -> float: ...

    async def sleep(self, seconds: float) -> None: ...


class PrivacyComponentReconcilerPort(Protocol):
    async def reconcile(
        self,
        request: PrivacyComponentAckRequest,
        *,
        observation_operation: PrivacyObservationOperation | None = None,
    ) -> PrivacyComponentAckReceipt: ...


@dataclass(frozen=True, slots=True)
class PrivacyRecoveryReceipt:
    receipt_id: UUID
    idempotency_key: str
    source: str
    authority_generation: int
    local_authority_closed: bool
    created_at: object


@dataclass(frozen=True, slots=True)
class PrivacyPostResponseHealthSnapshot:
    backlog_size: int
    durable_state_known: bool
    durable_corrupt: bool
    cycle_stalled: bool


@dataclass(frozen=True, slots=True)
class _GlobalPrivacyAttempt:
    receipt: PrivacyRecoveryReceipt
    observation: PrivacyAuthorityObservation
    observation_operation: PrivacyObservationOperation | None = None


def _observation_is_exact(observation: object) -> bool:
    if type(observation) is not PrivacyAuthorityObservation:
        return False
    if type(observation.process_epoch) is not UUID or type(observation.closed) is not bool:
        return False
    if type(observation.generation) is not int or type(observation.raw_word) is not int:
        return False
    try:
        closed, exhausted, generation = decode_word(observation.raw_word)
    except (OverflowError, RuntimeError, TypeError, ValueError):
        return False
    return (
        generation >= 1
        and generation == observation.generation
        and closed is observation.closed
        and (not exhausted or (closed and generation == GENERATION_MAX))
    )


class PrivacyRecoveryReceiptFactory:
    def __init__(self) -> None:
        self._sequence = count(1)

    def new_global_sweep(
        self,
        observation: Any,
        source: str,
        created_at: object,
    ) -> PrivacyRecoveryReceipt:
        if source not in {"startup_recovery", "periodic_recovery"}:
            raise ValueError("privacy recovery source")
        process_epoch = observation.process_epoch
        generation = observation.generation
        closed = observation.closed
        if type(process_epoch) is not UUID or type(generation) is not int:
            raise TypeError("privacy recovery observation invalid")
        sequence = next(self._sequence)
        receipt_id = uuid5(
            process_epoch,
            f"privacy-recovery:{source}:{generation}:{sequence}",
        )
        return PrivacyRecoveryReceipt(
            receipt_id=receipt_id,
            idempotency_key=f"privacy-global:{receipt_id}",
            source=source,
            authority_generation=generation,
            local_authority_closed=bool(closed),
            created_at=created_at,
        )


def _dispose_unobserved(task: asyncio.Task[Any]) -> None:
    def observe(completed: asyncio.Task[Any]) -> None:
        with suppress(BaseException):
            completed.result()

    task.add_done_callback(observe)


def _create_task(
    factory: Callable[[], Coroutine[Any, Any, Any]],
    *,
    name: str,
) -> asyncio.Task[Any]:
    coroutine = factory()
    try:
        return asyncio.create_task(coroutine, name=name)
    except BaseException:
        with suppress(BaseException):
            coroutine.close()
        raise


class PrivacyPostResponseWorker:
    """Owns durable post-response persistence, effect markers and recovery."""

    def __init__(
        self,
        *,
        repository: Any,
        components: PrivacyComponentReconcilerPort,
        transport: Any,
        budget: Any,
        audit: Any,
        receipt_factory: PrivacyRecoveryReceiptFactory,
        clock: ClockPort,
        reconciliation_boundary: Any,
        authority: Any | None = None,
        observation_store: PrivacyObservationStore | None = None,
        capacity: int = 128,
        job_effect_timeout_seconds: float = JOB_EFFECT_TIMEOUT_SECONDS,
        global_effect_timeout_seconds: float = GLOBAL_EFFECT_TIMEOUT_SECONDS,
        heartbeat_interval_seconds: float = HEARTBEAT_INTERVAL_SECONDS,
        completed_cache_capacity: int = 1_024,
    ) -> None:
        if type(completed_cache_capacity) is not int or completed_cache_capacity < 1:
            raise ValueError("privacy completed cache capacity must be positive")
        if getattr(reconciliation_boundary, "authority", object()) is not authority:
            raise RuntimeError("privacy_reconciliation_authority_mismatch")
        self.repository = repository
        self.jobs = repository
        self._components = components
        self._transport = transport
        self._budget = budget
        self._audit = audit
        self._receipt_factory = receipt_factory
        self._clock = clock
        self._authority = authority
        self._observation_store = observation_store
        if self._observation_store is not None:
            try:
                self._observation_store.require_authority(cast(Any, self._authority))
            except BaseException:
                self._observation_store = None
        self._reconciliation_boundary = reconciliation_boundary
        self._mailbox: asyncio.Queue[PrivacyPostResponseJobDraft] = asyncio.Queue(
            maxsize=capacity,
        )
        self._retry_draft: PrivacyPostResponseJobDraft | None = None
        self._live_ack_tasks: dict[tuple[UUID, str], asyncio.Task[Any]] = {}
        self._orphaned_ack_keys: set[tuple[UUID, str]] = set()
        self._owned_tasks: set[asyncio.Task[Any]] = set()
        self._inflight_processing: set[asyncio.Task[Any]] = set()
        self._active_claims: set[UUID] = set()
        self._completed_claims: OrderedDict[UUID, None] = OrderedDict()
        self._completed_cache_capacity = completed_cache_capacity
        self._durable_state_known = False
        self._durable_backlog_size = 0
        self._durable_corrupt = False
        self._cycle_started_at: float | None = None
        self._last_cycle_finished_at: float | None = None
        self._sweep_requested = False
        self._sweep_marker: tuple[object, object, str] | None = None
        self._last_swept_marker: tuple[object, object, str] | None = None
        self._global_attempts: dict[tuple[str, UUID, int, int], _GlobalPrivacyAttempt] = {}
        self.global_sweep_count = 0
        self.startup_global_sweep_count = 0
        self.available = True
        self._job_timeout = float(job_effect_timeout_seconds)
        self._global_timeout = float(global_effect_timeout_seconds)
        self._heartbeat_interval = float(heartbeat_interval_seconds)

    @property
    def clock(self) -> ClockPort:
        return self._clock

    @property
    def retry_draft_id(self) -> UUID | None:
        if self._retry_draft is None:
            return None
        return self._retry_draft.job_id

    @property
    def queued_draft_ids(self) -> tuple[UUID, ...]:
        drafts = tuple(getattr(self._mailbox, "_queue", ()))
        return tuple(draft.job_id for draft in drafts)

    @property
    def global_sweep_requested(self) -> bool:
        return self._sweep_requested

    def unsafe_backlog_size(self) -> int:
        self._forget_terminal_owned_tasks()
        retry = 1 if self._retry_draft is not None else 0
        return (
            self._mailbox.qsize()
            + retry
            + len(self._live_ack_tasks)
            + len(self._owned_tasks)
            + len(self._inflight_processing)
            + len(self._active_claims)
            + (self._durable_backlog_size if self._durable_state_known else 0)
        )

    def _forget_terminal_owned_tasks(self) -> None:
        self._owned_tasks = {task for task in self._owned_tasks if not task.done()}
        self._inflight_processing = {task for task in self._inflight_processing if not task.done()}
        for key in tuple(self._orphaned_ack_keys):
            task = self._live_ack_tasks.get(key)
            if task is None or task.done():
                self._forget_ack(key)

    def _retain_owned_task(self, task: asyncio.Task[Any]) -> None:
        self._owned_tasks.add(task)
        task.add_done_callback(self._owned_tasks.discard)
        _dispose_unobserved(task)

    def _remember_completed_claim(self, job_id: UUID) -> None:
        self._completed_claims[job_id] = None
        self._completed_claims.move_to_end(job_id)
        while len(self._completed_claims) > self._completed_cache_capacity:
            self._completed_claims.popitem(last=False)

    def health_snapshot(
        self,
        *,
        max_cycle_stall_seconds: float = 5.0,
    ) -> PrivacyPostResponseHealthSnapshot:
        now = self._clock.monotonic()
        cycle_stalled = (
            self._cycle_started_at is not None
            and now - self._cycle_started_at > max_cycle_stall_seconds
        )
        return PrivacyPostResponseHealthSnapshot(
            backlog_size=self.unsafe_backlog_size(),
            durable_state_known=self._durable_state_known,
            durable_corrupt=self._durable_corrupt,
            cycle_stalled=cycle_stalled,
        )

    def require_healthy_snapshot(
        self,
        *,
        max_cycle_stall_seconds: float = 5.0,
    ) -> None:
        snapshot = self.health_snapshot(max_cycle_stall_seconds=max_cycle_stall_seconds)
        if (
            not self.available
            or not snapshot.durable_state_known
            or snapshot.durable_corrupt
            or snapshot.cycle_stalled
            or snapshot.backlog_size != 0
        ):
            raise RuntimeError("privacy_post_response_unhealthy")

    def offer_draft_nowait(self, draft: PrivacyPostResponseJobDraft) -> bool:
        try:
            self._mailbox.put_nowait(draft)
        except asyncio.QueueFull:
            self.request_global_sweep_nowait("privacy_job_offer_failed", draft.job_id)
            return False
        return True

    def offer_nowait(
        self,
        seed: Any,
        activation: PrivacyActivation,
        receipt: Any,
    ) -> bool:
        draft = PrivacyPostResponseJobDraft(
            job_id=seed.job_id,
            activation_receipt_id=seed.receipt_id,
            authority_generation=seed.generation,
            activation=activation,
            receipt_state=receipt.state,
            local_authority_closed=receipt.local_authority_closed,
            edge_acknowledged=receipt.edge_acknowledged,
            missing_ack_codes=receipt.missing_acknowledgements,
            recovery_state=receipt.recovery_state,
            created_at=self._clock.now(),
        )
        return self.offer_draft_nowait(draft)

    def adopt_inflight_nowait(
        self,
        receipt_id: UUID,
        tasks: dict[str, asyncio.Task[Any]],
    ) -> None:
        for component, task in tasks.items():
            key = (receipt_id, component)
            self._orphaned_ack_keys.discard(key)
            existing = self._live_ack_tasks.get(key)
            if existing is task:
                continue
            if existing is not None:
                if existing.done():
                    try:
                        existing.result()
                    except BaseException:
                        self._live_ack_tasks[key] = task
                        _dispose_unobserved(task)
                        continue
                self._retain_owned_task(task)
                continue
            self._live_ack_tasks[key] = task
            _dispose_unobserved(task)

    def mark_adoption_orphaned_nowait(self, receipt_id: UUID) -> None:
        for key, task in tuple(self._live_ack_tasks.items()):
            if key[0] != receipt_id:
                continue
            self._orphaned_ack_keys.add(key)
            if task.done():
                self._forget_ack(key)
                continue

            def forget_terminal(
                completed: asyncio.Task[Any],
                *,
                ack_key: tuple[UUID, str] = key,
            ) -> None:
                if (
                    ack_key in self._orphaned_ack_keys
                    and self._live_ack_tasks.get(ack_key) is completed
                ):
                    self._forget_ack(ack_key)

            task.add_done_callback(forget_terminal)

    def owns_live_ack(self, receipt_id: UUID, component: str) -> bool:
        return (receipt_id, component) in self._live_ack_tasks

    def _forget_ack(self, key: tuple[UUID, str]) -> None:
        self._live_ack_tasks.pop(key, None)
        self._orphaned_ack_keys.discard(key)

    def request_global_sweep_nowait(
        self,
        reason: str,
        incident_id: object | None = None,
    ) -> None:
        marker_value = str(reason if incident_id is None else incident_id)
        try:
            observation = (
                cast(Any, self._authority).state_snapshot() if self._authority is not None else None
            )
            marker = (
                getattr(observation, "process_epoch", None),
                getattr(observation, "generation", None),
                marker_value,
            )
        except BaseException:
            marker = (None, None, marker_value)
        if marker == self._last_swept_marker:
            return
        self._sweep_marker = marker
        self._sweep_requested = True

    async def persist_accepted_drafts(self) -> None:
        while True:
            from_mailbox = False
            if self._retry_draft is not None:
                draft = self._retry_draft
            else:
                try:
                    draft = self._mailbox.get_nowait()
                    from_mailbox = True
                except asyncio.QueueEmpty:
                    return
            try:
                await self.repository.insert_once(draft)
            except BaseException:
                self._retry_draft = draft
                self.request_global_sweep_nowait("privacy_job_persist_failed", draft.job_id)
                raise
            else:
                if self._retry_draft is draft:
                    self._retry_draft = None
            finally:
                if from_mailbox:
                    self._mailbox.task_done()

    async def _start_and_collect(
        self,
        operations: dict[str, Callable[[], Coroutine[Any, Any, object]]],
        *,
        deadline: float,
        noncancelable: frozenset[str] = frozenset(),
        drain_cancelled: frozenset[str] = frozenset(),
        preserve_noncancelable: Callable[[dict[str, asyncio.Task[object]]], None] | None = None,
    ) -> tuple[
        dict[str, object],
        dict[str, BaseException],
        dict[str, asyncio.Task[object]],
    ]:
        tasks: dict[str, asyncio.Task[object]] = {}
        errors: dict[str, BaseException] = {}
        for name, factory in operations.items():
            try:
                task = _create_task(factory, name=f"privacy-effect:{name}")
            except BaseException as error:
                errors[name] = error
            else:
                tasks[name] = task
                self._retain_owned_task(task)
        if not tasks:
            return {}, errors, {}
        try:
            done, pending = await asyncio.wait(
                set(tasks.values()),
                timeout=max(0.0, deadline - asyncio.get_running_loop().time()),
            )
        except BaseException:
            retained = {name: task for name, task in tasks.items() if name in noncancelable}
            if retained and preserve_noncancelable is not None:
                preserve_noncancelable(retained)
            for name, task in tasks.items():
                if not task.done() and name not in noncancelable:
                    task.cancel()
            raise
        results: dict[str, object] = {}
        pending_by_name: dict[str, asyncio.Task[object]] = {}
        cancelled_pending: list[asyncio.Task[object]] = []
        for task in pending:
            name = next(item_name for item_name, item_task in tasks.items() if item_task is task)
            pending_by_name[name] = task
            if name not in noncancelable:
                task.cancel()
                if name in drain_cancelled:
                    cancelled_pending.append(task)
        if cancelled_pending:
            await asyncio.gather(*cancelled_pending, return_exceptions=True)
        for name, task in tasks.items():
            if task in pending:
                errors[name] = TimeoutError(f"privacy_effect_timeout:{name}")
                continue
            try:
                results[name] = task.result()
            except BaseException as error:
                errors[name] = error
        return results, errors, pending_by_name

    @staticmethod
    def _effect_port_name(name: PrivacyEffectName) -> str:
        return {
            "transport": "transport_reconcile",
            "budget": "budget_reconcile",
            "audit": "audit_append",
        }[name]

    def _component_operation_factory(
        self,
        request: PrivacyComponentAckRequest,
        *,
        observation_operation: PrivacyObservationOperation | None = None,
    ) -> Callable[[], Coroutine[Any, Any, object]]:
        def run() -> Coroutine[Any, Any, object]:
            if observation_operation is not None:
                return cast(
                    Coroutine[Any, Any, object],
                    self._components.reconcile(
                        request,
                        observation_operation=observation_operation,
                    ),
                )
            return cast(Coroutine[Any, Any, object], self._components.reconcile(request))

        return run

    def _adopted_ack_operation_factory(
        self,
        task: asyncio.Task[Any],
    ) -> Callable[[], Coroutine[Any, Any, object]]:
        def run() -> Coroutine[Any, Any, object]:
            return self._await_adopted_ack(task)

        return run

    async def _run_effects_once(
        self,
        claim: PrivacyPostResponseJobClaim,
        lease_lost: asyncio.Event,
    ) -> None:
        job = claim.job
        operation = (
            self._observation_store.operation_for_activation(
                job_id=job.job_id,
                generation=job.authority_generation,
                turn_id=job.activation.turn_id,
            )
            if self._observation_store is not None
            else None
        )
        pending_components = await self.repository.pending_components(claim, self._clock.now())
        observation: PrivacyAuthorityObservation | None = None
        try:
            captured = (
                cast(Any, self._authority).state_snapshot() if self._authority is not None else None
            )
            if _observation_is_exact(captured):
                observation = cast(PrivacyAuthorityObservation, captured)
        except Exception:
            pass
        deadline = asyncio.get_running_loop().time() + self._job_timeout
        scope = self._reconciliation_boundary.issue_scope(
            target=job,
            observation=observation,
            deadline=deadline,
        )
        operations: dict[str, Callable[[], Coroutine[Any, Any, object]]] = {}
        component_requests: dict[str, PrivacyComponentAckRequest] = {}
        adopted_components: set[str] = set()
        noncancelable: set[str] = set()
        for component in pending_components:
            request = PrivacyComponentAckRequest(
                job_id=job.job_id,
                component_code=component.component_code,
                authority_generation=job.authority_generation,
                idempotency_key=component.idempotency_key,
                turn_id=job.activation.turn_id,
            )
            operation_name = f"component:{component.component_code}"
            component_requests[operation_name] = request
            adopted = self._live_ack_tasks.get(
                (job.activation_receipt_id, component.component_code),
            )
            if adopted is None:
                operations[operation_name] = self._component_operation_factory(
                    request,
                    observation_operation=operation,
                )
                if component.component_code == "reachy":
                    noncancelable.add(operation_name)
            else:
                adopted_components.add(operation_name)
                operations[operation_name] = self._adopted_ack_operation_factory(adopted)
        if not job.transport_reconciled:
            operations["transport"] = lambda: self._transport.reconcile_open_once(
                job,
                idempotency_key=privacy_effect_idempotency_key(job.job_id, "transport"),
                scope=scope,
            )
        if not job.budget_reconciled:
            operations["budget"] = lambda: self._budget.reconcile_open_once(
                job,
                idempotency_key=privacy_effect_idempotency_key(job.job_id, "budget"),
                scope=scope,
            )
        if not job.audit_appended:
            operations["audit"] = lambda: self._audit.append_privacy_once(
                job,
                idempotency_key=privacy_effect_idempotency_key(job.job_id, "audit"),
            )

        def preserve_pending_noncancelable(
            pending: dict[str, asyncio.Task[object]],
        ) -> None:
            for name, task in pending.items():
                if name == "component:reachy" and name not in adopted_components:
                    self.adopt_inflight_nowait(
                        job.activation_receipt_id,
                        {"reachy": task},
                    )

        results, errors, pending_tasks = await self._start_and_collect(
            operations,
            deadline=deadline,
            noncancelable=frozenset(noncancelable),
            drain_cancelled=frozenset(adopted_components),
            preserve_noncancelable=preserve_pending_noncancelable,
        )
        for name, task in pending_tasks.items():
            if name == "component:reachy" and name not in adopted_components:
                self.adopt_inflight_nowait(
                    job.activation_receipt_id,
                    {"reachy": task},
                )
        for name in adopted_components:
            request = component_requests[name]
            adopted = self._live_ack_tasks.get(
                (job.activation_receipt_id, request.component_code),
            )
            if adopted is None or not adopted.done() or name not in errors:
                continue
            try:
                adopted.result()
            except BaseException:
                self._forget_ack((job.activation_receipt_id, request.component_code))
        for name, completed in results.items():
            if lease_lost.is_set():
                errors[name] = RuntimeError("privacy_job_lease_lost")
                continue
            try:
                if name.startswith("component:"):
                    request = component_requests[name]
                    component_receipt = cast(PrivacyComponentAckReceipt, completed)
                    try:
                        require_component_receipt_matches_request(request, component_receipt)
                    except BaseException:
                        if name in adopted_components:
                            self._forget_ack(
                                (job.activation_receipt_id, request.component_code),
                            )
                        raise
                    await self.repository.mark_component_once(
                        claim,
                        component_receipt,
                        self._clock.now(),
                    )
                    if name in adopted_components:
                        self._forget_ack((job.activation_receipt_id, request.component_code))
                else:
                    effect_receipt = cast(PrivacyPostResponseEffectReceipt, completed)
                    require_effect_receipt_matches_job(job, effect_receipt, name)
                    if name in {"transport", "budget"}:
                        self._reconciliation_boundary.require_current(scope)
                    await self.repository.mark_effect_once(
                        claim,
                        effect_receipt,
                        self._clock.now(),
                    )
            except BaseException as error:
                errors[name] = error
        if errors:
            codes = ",".join(sorted(errors))
            raise PrivacyEffectBatchError(f"privacy_effect_batch_failed:{codes}")
        await self.repository.complete(claim, self._clock.now())
        self._remember_completed_claim(job.job_id)

    async def _await_adopted_ack(self, task: asyncio.Task[Any]) -> object:
        return await asyncio.shield(task)

    async def _retry_pending_uninterrupted(
        self,
        claim: PrivacyPostResponseJobClaim,
        reason_code: str,
    ) -> None:
        cleanup = _create_task(
            lambda: self.repository.retry_pending(claim, reason_code, self._clock.now()),
            name=f"privacy-retry:{claim.job.job_id}",
        )
        drained = 0
        owner = asyncio.current_task()
        while not cleanup.done():
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                if owner is not None and owner.cancelling() > 0:
                    count_value = owner.cancelling()
                    for _ in range(count_value):
                        owner.uncancel()
                    drained += count_value
        try:
            cleanup.result()
        finally:
            if owner is not None:
                for _ in range(drained):
                    owner.cancel()
        if drained:
            raise asyncio.CancelledError

    async def _process_inner(
        self,
        claim: PrivacyPostResponseJobClaim,
        lease_lost: asyncio.Event,
    ) -> None:
        try:
            await self._run_effects_once(claim, lease_lost)
        except asyncio.CancelledError:
            raise
        except PrivacyJobLeaseLost:
            raise
        except RuntimeError as error:
            if str(error) == "privacy_job_lease_lost":
                raise
            await self._retry_pending_uninterrupted(
                claim,
                f"worker_error:{type(error).__name__}",
            )
            raise
        except BaseException as error:
            await self._retry_pending_uninterrupted(
                claim,
                f"worker_error:{type(error).__name__}",
            )
            raise

    async def _heartbeat(
        self,
        claim: PrivacyPostResponseJobClaim,
        stop: asyncio.Event,
    ) -> None:
        while not stop.is_set():
            await self._clock.sleep(self._heartbeat_interval)
            if stop.is_set():
                return
            renewed = await self.repository.renew(claim, self._clock.now())
            if not renewed:
                raise RuntimeError("privacy_job_lease_lost")

    async def _process_with_renewal(self, claim: PrivacyPostResponseJobClaim) -> None:
        stop = asyncio.Event()
        lease_lost = asyncio.Event()
        heartbeat = _create_task(
            lambda: self._heartbeat(claim, stop),
            name=f"privacy-lease:{claim.job.job_id}",
        )
        try:
            processing = _create_task(
                lambda: self._process_inner(claim, lease_lost),
                name=f"privacy-job:{claim.job.job_id}",
            )
        except BaseException:
            heartbeat.cancel()
            await asyncio.gather(heartbeat, return_exceptions=True)
            raise
        try:
            done, _pending = await asyncio.wait(
                {heartbeat, processing},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if processing in done:
                await processing
                return
            if heartbeat in done:
                lease_lost.set()
                processing.cancel()
                with suppress(BaseException):
                    await asyncio.shield(processing)
                raise RuntimeError("privacy_job_lease_lost") from heartbeat.exception()
            await processing
        finally:
            stop.set()
            if not heartbeat.done():
                heartbeat.cancel()
            if not processing.done():
                processing.cancel()
            await asyncio.gather(heartbeat, processing, return_exceptions=True)

    async def process(self, claim: PrivacyPostResponseJobClaim) -> None:
        self._reconciliation_boundary.require_caller_not_producing(asyncio.current_task())
        if claim.job.job_id in self._completed_claims:
            return
        self._active_claims.add(claim.job.job_id)
        try:
            task = _create_task(
                lambda: self._process_with_renewal(claim),
                name=f"privacy-owned-processing:{claim.job.job_id}",
            )
        except BaseException:
            self._active_claims.discard(claim.job.job_id)
            raise
        self._inflight_processing.add(task)
        task.add_done_callback(self._inflight_processing.discard)
        drained = 0
        owner = asyncio.current_task()
        terminal: BaseException | None = None
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                if owner is not None and owner.cancelling() > 0:
                    count_value = owner.cancelling()
                    for _ in range(count_value):
                        owner.uncancel()
                    drained += count_value
            except BaseException as error:
                terminal = error
                break
        if terminal is None:
            try:
                task.result()
            except BaseException as error:
                terminal = error
        if owner is not None:
            for _ in range(drained):
                owner.cancel()
        if drained:
            self._active_claims.discard(claim.job.job_id)
            raise asyncio.CancelledError
        try:
            if terminal is not None:
                raise terminal
        finally:
            self._active_claims.discard(claim.job.job_id)

    async def drain_once(self) -> int:
        processed = 0
        try:
            await self.repository.recover_stale(self._clock.now())
            await self.persist_accepted_drafts()
            while claim := await self.repository.claim_next(self._clock.now()):
                await self.process(claim)
                processed += 1
        finally:
            await self._refresh_outstanding_health()
        return processed

    async def _refresh_outstanding_health(self) -> tuple[PrivacyPostResponseOutstandingJob, ...]:
        try:
            outstanding = cast(
                tuple[PrivacyPostResponseOutstandingJob, ...],
                await self.repository.outstanding(self._clock.now()),
            )
        except PrivacyJobCorrupt:
            self._durable_state_known = True
            self._durable_corrupt = True
            raise
        except BaseException:
            self._durable_state_known = False
            raise
        self._durable_state_known = True
        self._durable_corrupt = any(item.state == "failed_corrupt" for item in outstanding)
        self._durable_backlog_size = len(outstanding)
        return outstanding

    async def drain_until_quiescent(
        self,
        *,
        max_wait_seconds: float = STARTUP_RECOVERY_WAIT_SECONDS,
    ) -> None:
        deadline = self._clock.monotonic() + max_wait_seconds
        while True:
            await self.repository.recover_stale(self._clock.now())
            await self.drain_once()
            outstanding = await self._refresh_outstanding_health()
            if self._durable_corrupt:
                raise PrivacyJobCorrupt("privacy_job_row_corrupt")
            if not outstanding and self.unsafe_backlog_size() == 0:
                return
            if self._clock.monotonic() >= deadline:
                raise PrivacyRecoveryDeferred("privacy_recovery_deferred_live_lease")
            await self._clock.sleep(min(1.0, deadline - self._clock.monotonic()))

    async def global_reconcile_once(
        self,
        authority: Any,
        source: str,
    ) -> PrivacyRecoveryReceipt:
        self._reconciliation_boundary.require_caller_not_producing(asyncio.current_task())
        if not self.available:
            raise RuntimeError("privacy_recovery_worker_unavailable")
        if authority is not self._authority:
            raise RuntimeError("privacy_reconciliation_authority_mismatch")
        observation = cast(Any, authority).state_snapshot()
        if not _observation_is_exact(observation):
            raise ValueError("privacy_global_sweep_observation_invalid")
        observation = cast(PrivacyAuthorityObservation, observation)
        if observation.closed is not True:
            raise RuntimeError("privacy_global_sweep_requires_closed_authority")
        current_scope = (
            observation.process_epoch,
            observation.generation,
            observation.raw_word,
        )
        for prior_key in tuple(self._global_attempts):
            if prior_key[1:] != current_scope:
                prior = self._global_attempts.pop(prior_key, None)
                if prior is not None:
                    self.mark_adoption_orphaned_nowait(prior.receipt.receipt_id)
        attempt_key = (
            source,
            observation.process_epoch,
            observation.generation,
            observation.raw_word,
        )
        attempt = self._global_attempts.get(attempt_key)
        if attempt is None:
            receipt = self._receipt_factory.new_global_sweep(
                observation,
                source,
                self._clock.now(),
            )
            operation = (
                self._observation_store.register_operation(
                    origin=cast(OperationOrigin, receipt.source),
                    job_id=receipt.receipt_id,
                    turn_id=None,
                    observation=observation,
                )
                if self._observation_store is not None
                else None
            )
            attempt = _GlobalPrivacyAttempt(
                receipt=receipt,
                observation=observation,
                observation_operation=operation,
            )
            self._global_attempts[attempt_key] = attempt
        if (
            self._global_attempts.get(attempt_key) is not attempt
            or attempt.observation != observation
        ):
            raise RuntimeError("privacy_global_attempt_scope_mismatch")
        receipt = attempt.receipt
        deadline = asyncio.get_running_loop().time() + self._global_timeout
        scope = self._reconciliation_boundary.issue_scope(
            target=receipt,
            observation=observation,
            deadline=deadline,
        )
        base_key = receipt.idempotency_key
        operations: dict[str, Callable[[], Coroutine[Any, Any, object]]] = {}
        adopted_components: set[str] = set()
        for component in ACK_NAMES:
            request = PrivacyComponentAckRequest.for_job(
                receipt.receipt_id,
                component,
                authority_generation=receipt.authority_generation,
                turn_id=None,
            )
            operation_name = f"component:{component}"
            adopted = self._live_ack_tasks.get((receipt.receipt_id, component))
            if adopted is None:
                operations[operation_name] = self._component_operation_factory(
                    request,
                    observation_operation=attempt.observation_operation,
                )
            else:
                adopted_components.add(operation_name)
                operations[operation_name] = self._adopted_ack_operation_factory(adopted)
        operations["transport"] = lambda: self._transport.reconcile_all_open_once(
            authority_generation=receipt.authority_generation,
            idempotency_key=privacy_global_effect_idempotency_key(base_key, "transport"),
            scope=scope,
        )
        operations["budget"] = lambda: self._budget.reconcile_all_open_once(
            authority_generation=receipt.authority_generation,
            idempotency_key=privacy_global_effect_idempotency_key(base_key, "budget"),
            scope=scope,
        )
        operations["audit"] = lambda: self._audit.append_global_privacy_recovery_once(
            receipt,
            idempotency_key=privacy_global_effect_idempotency_key(base_key, "audit"),
        )

        def preserve_global_reachy(pending: dict[str, asyncio.Task[object]]) -> None:
            task = pending.get("component:reachy")
            if task is not None and "component:reachy" not in adopted_components:
                self.adopt_inflight_nowait(receipt.receipt_id, {"reachy": task})

        results, errors, pending_tasks = await self._start_and_collect(
            operations,
            deadline=deadline,
            noncancelable=(
                frozenset()
                if "component:reachy" in adopted_components
                else frozenset({"component:reachy"})
            ),
            drain_cancelled=frozenset(adopted_components),
            preserve_noncancelable=preserve_global_reachy,
        )
        preserve_global_reachy(pending_tasks)
        for name, completed in results.items():
            try:
                if name.startswith("component:"):
                    component_code = cast(
                        PrivacyAckName,
                        name.removeprefix("component:"),
                    )
                    require_component_receipt_matches_request(
                        PrivacyComponentAckRequest.for_job(
                            receipt.receipt_id,
                            component_code,
                            authority_generation=receipt.authority_generation,
                            turn_id=None,
                        ),
                        cast(PrivacyComponentAckReceipt, completed),
                    )
                    self._forget_ack((receipt.receipt_id, component_code))
                else:
                    require_global_effect_receipt_matches(
                        cast(PrivacyPostResponseEffectReceipt, completed),
                        effect_name=name,
                        authority_generation=receipt.authority_generation,
                        idempotency_key=privacy_global_effect_idempotency_key(base_key, name),
                    )
            except BaseException as error:
                errors[name] = error
                if name in adopted_components:
                    self._forget_ack((receipt.receipt_id, name.removeprefix("component:")))
        if errors:
            codes = ",".join(sorted(errors))
            raise PrivacyEffectBatchError(f"privacy_global_sweep_partial:{codes}")
        try:
            if self._global_attempts.get(attempt_key) is not attempt:
                raise RuntimeError("privacy_global_attempt_consumed")
            if attempt.receipt is not scope.target or attempt.observation != scope.observation:
                raise RuntimeError("privacy_global_attempt_scope_mismatch")
            self._reconciliation_boundary.require_current(scope)
        except (RuntimeError, PermissionError, TimeoutError, TypeError, ValueError) as error:
            raise PrivacyEffectBatchError("privacy_global_sweep_partial:scope") from error
        self._global_attempts.pop(attempt_key)
        if self._observation_store is not None and attempt.observation_operation is not None:
            self._observation_store.finish_operation(attempt.observation_operation)
        self.global_sweep_count += 1
        if source == "startup_recovery":
            self.startup_global_sweep_count += 1
        return receipt

    async def global_reconcile_before_ready(self, authority: Any) -> PrivacyRecoveryReceipt:
        receipt = await self.global_reconcile_once(authority, "startup_recovery")
        self._sweep_requested = False
        self._last_swept_marker = self._sweep_marker
        self._sweep_marker = None
        return receipt

    async def recover_before_ready(
        self,
        authority: Any | None = None,
    ) -> PrivacyRecoveryReceipt | None:
        if not self.available:
            raise RuntimeError("privacy_recovery_worker_unavailable")
        receipt = None
        target_authority = authority if authority is not None else self._authority
        if target_authority is None:
            self._durable_state_known = False
            raise RuntimeError("privacy_recovery_authority_required")
        receipt = await self.global_reconcile_before_ready(target_authority)
        await self.drain_until_quiescent()
        return receipt

    async def run_one_periodic_cycle(self) -> None:
        self._cycle_started_at = self._clock.monotonic()
        try:
            await self.repository.recover_stale(self._clock.now())
            await self.persist_accepted_drafts()
            await self.drain_once()
        except PrivacyJobCorrupt:
            raise
        except BaseException as error:
            self.request_global_sweep_nowait(type(error).__name__)
        finally:
            self._cycle_started_at = None
            self._last_cycle_finished_at = self._clock.monotonic()
        marker = self._sweep_marker
        if marker is None or not self._sweep_requested or self._authority is None:
            return
        observation = cast(Any, self._authority).state_snapshot()
        if not getattr(observation, "closed", False):
            self._sweep_marker = None
            self._sweep_requested = False
            return
        try:
            await self.global_reconcile_once(self._authority, "periodic_recovery")
        except BaseException:
            return
        if self._sweep_marker == marker:
            self._last_swept_marker = marker
            self._sweep_marker = None
            self._sweep_requested = False

    async def run_periodically(
        self,
        stop: asyncio.Event,
        on_fatal: Callable[[BaseException], object],
    ) -> None:
        if not self.available:
            raise RuntimeError("privacy_recovery_worker_unavailable")
        try:
            while not stop.is_set():
                await self.run_one_periodic_cycle()
                await self._clock.sleep(1.0)
        except asyncio.CancelledError:
            if stop.is_set():
                raise
            self.available = False
            on_fatal(asyncio.CancelledError())
            raise
        except BaseException as error:
            self.available = False
            on_fatal(error)
            raise

    async def shutdown_drain(self) -> None:
        await self.persist_accepted_drafts()
        await self.drain_until_quiescent()


__all__ = [
    "PrivacyEffectBatchError",
    "PrivacyPostResponseWorker",
    "PrivacyRecoveryDeferred",
    "PrivacyRecoveryReceipt",
    "PrivacyRecoveryReceiptFactory",
]
