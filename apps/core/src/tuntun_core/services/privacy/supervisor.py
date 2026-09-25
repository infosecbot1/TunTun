from __future__ import annotations

import asyncio
import math
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import UUID

from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyAckName,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    require_component_receipt_matches_request,
)
from tuntun_core.services.privacy.finish_registry import PrivacyFinishRegistry

if TYPE_CHECKING:
    from tuntun_core.services.privacy.observations import (
        PrivacyObservationOperation,
        PrivacyObservationStore,
    )

RECEIPT_TAIL_SECONDS = 0.025
PRIVACY_RESPONSE_DEADLINE_SECONDS = 0.500


@dataclass(frozen=True, slots=True)
class PrivacyActivationReceipt:
    receipt_id: UUID
    authority_generation: int
    local_authority_closed: bool
    edge_acknowledged: bool
    state: str
    missing_acknowledgements: tuple[PrivacyAckName, ...]
    source: str
    reconciliation_pending: bool
    recovery_state: str


class PrivacyActivationLockTicket:
    def __init__(self, lock: asyncio.Lock) -> None:
        self._lock = lock
        self._released = False

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        self._lock.release()


class CancellationSafePrivacyActivationLock:
    """Ticket lock that releases acquisitions racing timeout or cancellation."""

    def __init__(self, monotonic: object | None = None) -> None:
        self._lock = asyncio.Lock()
        self._late_ticket_count = 0
        self._monotonic = monotonic

    @property
    def locked(self) -> bool:
        return self._lock.locked()

    @property
    def late_ticket_count(self) -> int:
        return self._late_ticket_count

    def _now(self, monotonic: Callable[[], float] | None = None) -> float:
        selected = monotonic if monotonic is not None else self._monotonic
        if callable(selected):
            return float(selected())
        return asyncio.get_running_loop().time()

    async def _acquire_ticket(self) -> PrivacyActivationLockTicket:
        await self._lock.acquire()
        return PrivacyActivationLockTicket(self._lock)

    async def acquire_until(
        self,
        deadline: float,
        *,
        monotonic: Callable[[], float] | None = None,
    ) -> PrivacyActivationLockTicket:
        remaining = deadline - self._now(monotonic)
        if (
            not math.isfinite(remaining)
            or remaining <= 0
            or (monotonic is not None and remaining > PRIVACY_RESPONSE_DEADLINE_SECONDS)
        ):
            raise TimeoutError("privacy_activation_lock_deadline_elapsed")
        coroutine = self._acquire_ticket()
        try:
            waiter = asyncio.create_task(
                coroutine,
                name="privacy-activation-lock-ticket",
            )
        except BaseException:
            with suppress(BaseException):
                coroutine.close()
            raise
        try:
            return await asyncio.wait_for(asyncio.shield(waiter), timeout=remaining)
        except BaseException:
            waiter.cancel()
            ticket: PrivacyActivationLockTicket | None = None
            with suppress(BaseException):
                ticket = await asyncio.shield(waiter)
            if ticket is not None:
                self._late_ticket_count += 1
                try:
                    ticket.release()
                finally:
                    self._late_ticket_count -= 1
            raise


class PrivacySupervisor:
    """Deadline-bound public privacy activation and post-response handoff."""

    def __init__(
        self,
        *,
        authority: Any,
        finish_registry: PrivacyFinishRegistry,
        post_response: Any,
        components: Any,
        activation_lock: CancellationSafePrivacyActivationLock,
        observation_store: PrivacyObservationStore | None = None,
    ) -> None:
        self._authority = authority
        self._finish_registry = finish_registry
        self._post_response = post_response
        self._components = components
        self._activation_lock = activation_lock
        self._observation_store = observation_store
        monotonic = getattr(authority, "monotonic", None)
        if not callable(monotonic):
            raise TypeError("privacy_authority_monotonic_required")
        self._monotonic = monotonic
        self.last_closed_at: float | None = None
        self.last_deadline: float | None = None

    async def activate(self, request: PrivacyActivation) -> PrivacyActivationReceipt:
        native_close = self._authority.close_and_capture()
        seed = native_close.seed
        observation_operation = None
        if self._observation_store is not None:
            try:
                self._observation_store.require_authority(self._authority)
                observation_operation = self._observation_store.register_operation(
                    origin="activation",
                    job_id=seed.job_id,
                    turn_id=request.turn_id,
                    observation=self._authority.state_snapshot(),
                )
            except BaseException:
                observation_operation = None
        source = self._source(request)
        closed_at = native_close.closed_monotonic
        if closed_at is None:
            return self._last_resort(seed, source)
        try:
            observed_at = float(self._monotonic())
        except BaseException:
            return self._last_resort(seed, source)
        if (
            not math.isfinite(closed_at)
            or not math.isfinite(observed_at)
            or closed_at < 0
            or observed_at < closed_at
        ):
            return self._last_resort(seed, source)
        deadline = closed_at + PRIVACY_RESPONSE_DEADLINE_SECONDS
        if observed_at >= deadline:
            return self._last_resort(seed, source)
        self.last_closed_at = closed_at
        self.last_deadline = deadline
        try:
            barrier = self._finish_registry.start(
                seed.receipt_id,
                lambda: self._finish(
                    seed,
                    request,
                    source,
                    deadline,
                    observation_operation=observation_operation,
                ),
            )
        except BaseException:
            return await self._finish_without_registry(
                seed,
                request,
                source,
                deadline,
                observation_operation=observation_operation,
            )
        return await self._await_finish(barrier, seed, source)

    async def _finish_without_registry(
        self,
        seed: Any,
        request: PrivacyActivation,
        source: str,
        deadline: float,
        *,
        observation_operation: PrivacyObservationOperation | None = None,
    ) -> PrivacyActivationReceipt:
        coroutine = self._finish(
            seed,
            request,
            source,
            deadline,
            publish=False,
            force_degraded=True,
            observation_operation=observation_operation,
        )
        try:
            barrier = asyncio.create_task(
                coroutine,
                name=f"privacy-inline-finish:{seed.receipt_id}",
            )
        except BaseException:
            self._request_global_sweep(
                "privacy_inline_finish_task_start_failed",
                seed.receipt_id,
            )
            receipt = await coroutine
            owner = asyncio.current_task()
            if owner is not None and owner.cancelling() > 0:
                raise asyncio.CancelledError from None
            return receipt
        barrier.add_done_callback(_observe_task)
        return await self._await_finish(barrier, seed, source)

    @staticmethod
    def _source(request: object) -> str:
        if type(request) is PrivacyActivation:
            return request.source
        return "invalid"

    def _remaining(self, deadline: float) -> float:
        now = float(self._monotonic())
        remaining = deadline - now
        if (
            not math.isfinite(remaining)
            or remaining <= 0
            or remaining > PRIVACY_RESPONSE_DEADLINE_SECONDS
        ):
            return 0.0
        return remaining

    async def _await_finish(
        self,
        barrier: asyncio.Task[Any],
        seed: Any,
        source: str,
    ) -> PrivacyActivationReceipt:
        owner = asyncio.current_task()
        drained = 0
        receipt: PrivacyActivationReceipt | None = None
        while not barrier.done():
            try:
                receipt = await asyncio.shield(barrier)
                break
            except asyncio.CancelledError:
                count_value = owner.cancelling() if owner is not None else 0
                if count_value > 0:
                    for _ in range(count_value):
                        if owner is not None:
                            owner.uncancel()
                    drained += count_value
                    if not barrier.done():
                        continue
                break
        if receipt is None:
            try:
                receipt = barrier.result()
            except BaseException:
                receipt = self._last_resort(seed, source)
        if drained and owner is not None:
            for _ in range(drained):
                owner.cancel()
            raise asyncio.CancelledError
        if drained:
            raise asyncio.CancelledError
        return receipt

    async def _finish(
        self,
        seed: Any,
        request: PrivacyActivation,
        source: str,
        deadline: float,
        *,
        publish: bool = True,
        force_degraded: bool = False,
        observation_operation: PrivacyObservationOperation | None = None,
    ) -> PrivacyActivationReceipt:
        tail_deadline = deadline - RECEIPT_TAIL_SECONDS
        ticket = None
        tasks: dict[PrivacyAckName, asyncio.Task[PrivacyComponentAckReceipt]] = {}
        requests: dict[PrivacyAckName, PrivacyComponentAckRequest] = {}
        adopted: set[PrivacyAckName] = set()
        acknowledged: dict[PrivacyAckName, bool] = {name: False for name in ACK_NAMES}
        try:
            ticket = await self._activation_lock.acquire_until(
                tail_deadline,
                monotonic=self._monotonic,
            )
            for name in ACK_NAMES:
                if self._remaining(tail_deadline) <= 0:
                    break
                ack_request = PrivacyComponentAckRequest.for_job(
                    seed.job_id,
                    name,
                    authority_generation=seed.generation,
                    turn_id=request.turn_id,
                )
                requests[name] = ack_request
                task = self._start_ack_task(
                    name,
                    ack_request,
                    observation_operation=observation_operation,
                )
                if task is not None:
                    tasks[name] = task
            if tasks and self._remaining(tail_deadline) > 0:
                done, pending = await asyncio.wait(
                    set(tasks.values()),
                    timeout=self._remaining(tail_deadline),
                )
            else:
                done = set()
                pending = set(tasks.values())
            for name, task in tasks.items():
                if task in pending or task not in done or task.cancelled():
                    continue
                try:
                    ack_receipt = task.result()
                    require_component_receipt_matches_request(requests[name], ack_receipt)
                    acknowledged[name] = True
                except BaseException:
                    acknowledged[name] = False
            pending_by_name = {name: task for name, task in tasks.items() if task in pending}
            if pending_by_name:
                try:
                    self._post_response.adopt_inflight_nowait(seed.receipt_id, pending_by_name)
                    adopted.update(pending_by_name)
                except BaseException:
                    self._request_global_sweep(
                        "privacy_ack_adoption_failed",
                        seed.receipt_id,
                    )
            missing = tuple(name for name in ACK_NAMES if not acknowledged[name])
            receipt = PrivacyActivationReceipt(
                receipt_id=seed.receipt_id,
                authority_generation=seed.generation,
                local_authority_closed=True,
                edge_acknowledged=acknowledged["reachy"],
                state="active" if not missing else "degraded_local_blocked",
                missing_acknowledgements=missing,
                source=source,
                reconciliation_pending=True,
                recovery_state="queued_job",
            )
            if force_degraded:
                receipt = PrivacyActivationReceipt(
                    receipt_id=receipt.receipt_id,
                    authority_generation=receipt.authority_generation,
                    local_authority_closed=True,
                    edge_acknowledged=receipt.edge_acknowledged,
                    state="degraded_local_blocked",
                    missing_acknowledgements=receipt.missing_acknowledgements,
                    source=receipt.source,
                    reconciliation_pending=True,
                    recovery_state="global_sweep_required",
                )
                self._request_global_sweep(
                    "privacy_finish_registry_unavailable",
                    seed.receipt_id,
                )
            try:
                queued = self._post_response.offer_nowait(seed, request, receipt)
            except BaseException:
                queued = False
            if not queued:
                with suppress(BaseException):
                    self._post_response.mark_adoption_orphaned_nowait(seed.receipt_id)
                receipt = self._with_global_sweep(receipt)
            if publish:
                self._finish_registry.publish(receipt)
            return receipt
        except BaseException:
            receipt = self._last_resort(seed, source)
            if publish:
                with suppress(BaseException):
                    self._finish_registry.publish(receipt)
            return receipt
        finally:
            unfinished = {
                name: task
                for name, task in tasks.items()
                if name not in adopted and not task.done()
            }
            if unfinished:
                try:
                    self._post_response.adopt_inflight_nowait(seed.receipt_id, unfinished)
                except BaseException:
                    self._request_global_sweep(
                        "privacy_ack_adoption_failed",
                        seed.receipt_id,
                    )
            if ticket is not None:
                ticket.release()

    def _start_ack_task(
        self,
        name: PrivacyAckName,
        request: PrivacyComponentAckRequest,
        *,
        observation_operation: PrivacyObservationOperation | None = None,
    ) -> asyncio.Task[PrivacyComponentAckReceipt] | None:
        coroutine = None
        try:
            if observation_operation is None:
                coroutine = self._components.reconcile(request)
            else:
                coroutine = self._components.reconcile(
                    request,
                    observation_operation=observation_operation,
                )
            task = asyncio.create_task(coroutine, name=f"privacy-ack:{name}")
        except BaseException:
            if coroutine is not None:
                close = getattr(coroutine, "close", None)
                if callable(close):
                    with suppress(BaseException):
                        close()
            self._request_global_sweep("privacy_ack_task_start_failed", request.job_id)
            return None
        try:
            task.add_done_callback(_observe_task)
        except BaseException:
            task.cancel()
            _observe_task(task)
            self._request_global_sweep("privacy_ack_callback_failed", request.job_id)
            return None
        return task

    def _last_resort(
        self,
        seed: Any,
        source: str,
    ) -> PrivacyActivationReceipt:
        self._request_global_sweep("privacy_activation_degraded")
        return PrivacyActivationReceipt(
            receipt_id=seed.receipt_id,
            authority_generation=seed.generation,
            local_authority_closed=True,
            edge_acknowledged=False,
            state="degraded_local_blocked",
            missing_acknowledgements=ACK_NAMES,
            source=source,
            reconciliation_pending=True,
            recovery_state="global_sweep_required",
        )

    def _request_global_sweep(
        self,
        reason: str,
        incident_id: object | None = None,
    ) -> None:
        with suppress(BaseException):
            self._post_response.request_global_sweep_nowait(reason, incident_id)

    @staticmethod
    def _with_global_sweep(receipt: PrivacyActivationReceipt) -> PrivacyActivationReceipt:
        return PrivacyActivationReceipt(
            receipt_id=receipt.receipt_id,
            authority_generation=receipt.authority_generation,
            local_authority_closed=receipt.local_authority_closed,
            edge_acknowledged=receipt.edge_acknowledged,
            state=receipt.state,
            missing_acknowledgements=receipt.missing_acknowledgements,
            source=receipt.source,
            reconciliation_pending=True,
            recovery_state="global_sweep_required",
        )


def _observe_task(task: asyncio.Task[Any]) -> None:
    with suppress(BaseException):
        task.result()


__all__ = [
    "ACK_NAMES",
    "CancellationSafePrivacyActivationLock",
    "PrivacyActivationReceipt",
    "PrivacySupervisor",
]
