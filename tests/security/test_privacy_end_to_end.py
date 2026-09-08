from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from uuid import UUID, uuid4, uuid5

import pytest
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import ReachyState, SafetyReceipt
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyAckName,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    PrivacyComponentReconciler,
    ReachyPrivacyAckAdapter,
)
from tuntun_core.services.privacy.finish_registry import PrivacyFinishRegistry
from tuntun_core.services.privacy.supervisor import (
    CancellationSafePrivacyActivationLock,
    PrivacySupervisor,
)
from tuntun_edge.reachy.client import ReachyClient


class _Clock:
    def monotonic(self) -> float:
        return time.monotonic()

    def now(self) -> datetime:
        return datetime.now(UTC)


class _AckPort:
    def __init__(self, name: PrivacyAckName, authority: PrivacyAuthorityStore) -> None:
        self._name = name
        self._authority = authority
        self.calls: list[PrivacyComponentAckRequest] = []

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        assert self._authority.is_closed is True
        self.calls.append(request)
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=uuid5(request.job_id, f"ack:{self._name}"),
            reachy_safety_receipt=(
                SafetyReceipt(
                    turn_id=request.turn_id,
                    playback_stopped=True,
                    motion_stopped=True,
                    buffers_cleared=True,
                )
                if self._name == "reachy"
                else None
            ),
        )


class _PostResponse:
    def __init__(self) -> None:
        self.offers: list[tuple[object, PrivacyActivation, object]] = []
        self.sweeps: list[str] = []

    def adopt_inflight_nowait(
        self,
        receipt_id: UUID,
        tasks: dict[str, asyncio.Task[object]],
    ) -> None:
        del receipt_id, tasks

    def offer_nowait(
        self,
        seed: object,
        activation: PrivacyActivation,
        receipt: object,
    ) -> bool:
        self.offers.append((seed, activation, receipt))
        return True

    def mark_adoption_orphaned_nowait(self, receipt_id: UUID) -> None:
        del receipt_id

    def request_global_sweep_nowait(
        self,
        reason: str,
        incident_id: object | None = None,
    ) -> None:
        del incident_id
        self.sweeps.append(reason)


class _UnavailableFinishRegistry(PrivacyFinishRegistry):
    def start(self, receipt_id: UUID, finish_factory: object) -> asyncio.Task[object]:
        del receipt_id, finish_factory
        raise MemoryError("primary finish registry unavailable")


class _ReachyDaemon:
    def __init__(self) -> None:
        self.running = ["synthetic-safe-gesture"]
        self.stopped_movements: list[str] = []
        self.playback_stop_count = 0
        self.states: list[ReachyState] = []

    async def running_ids(self) -> tuple[str, ...]:
        return tuple(self.running)

    async def stop(self, movement_id: str) -> None:
        self.stopped_movements.append(movement_id)
        self.running.remove(movement_id)

    async def stop_playback(self) -> None:
        self.playback_stop_count += 1

    async def play_stream(self, stream_id: UUID) -> None:
        raise AssertionError(stream_id)

    async def set_state(self, state: ReachyState) -> None:
        self.states.append(state)

    async def gesture(self, gesture_id: str) -> None:
        raise AssertionError(gesture_id)

    async def connected(self) -> bool:
        return True

    async def queue_depth(self) -> int:
        return 0


class _ReachyBuffers:
    def __init__(self) -> None:
        self.clear_count = 0

    async def clear(self) -> None:
        self.clear_count += 1


@pytest.mark.asyncio
async def test_authority_closes_before_complete_edge_and_component_acknowledgements() -> None:
    authority = PrivacyAuthorityStore(uuid4())
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    daemon = _ReachyDaemon()
    buffers = _ReachyBuffers()
    clock = _Clock()
    reachy = ReachyClient(daemon, buffers, clock)
    generic_ports = {name: _AckPort(name, authority) for name in ACK_NAMES if name != "reachy"}
    ports = {**generic_ports, "reachy": ReachyPrivacyAckAdapter(reachy)}
    post_response = _PostResponse()
    registry = PrivacyFinishRegistry()
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=registry,
        post_response=post_response,
        components=PrivacyComponentReconciler(ports),
        activation_lock=CancellationSafePrivacyActivationLock(),
    )
    turn_id = uuid4()

    started = time.monotonic_ns()
    receipt = await supervisor.activate(
        PrivacyActivation(source="physical_input", turn_id=turn_id)
    )
    elapsed_ms = (time.monotonic_ns() - started + 999_999) // 1_000_000

    assert authority.is_closed is True
    assert receipt.local_authority_closed is True
    assert receipt.edge_acknowledged is True
    assert receipt.state == "active"
    assert receipt.missing_acknowledgements == ()
    assert registry.query(receipt.receipt_id) == receipt
    assert all(len(port.calls) == 1 for port in generic_ports.values())
    assert daemon.playback_stop_count == 1
    assert daemon.stopped_movements == ["synthetic-safe-gesture"]
    assert buffers.clear_count == 1
    assert daemon.states == [ReachyState.ERROR_SAFE, ReachyState.IDLE]
    assert elapsed_ms <= 250
    assert len(post_response.offers) == 1


@pytest.mark.asyncio
async def test_registry_failure_preserves_one_fanout_per_authority_generation() -> None:
    authority = PrivacyAuthorityStore(uuid4())
    ports = {name: _AckPort(name, authority) for name in ACK_NAMES}
    post_response = _PostResponse()
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=_UnavailableFinishRegistry(),
        post_response=post_response,
        components=PrivacyComponentReconciler(ports),
        activation_lock=CancellationSafePrivacyActivationLock(),
    )
    request = PrivacyActivation(source="owner_console", turn_id=uuid4())

    receipts = await asyncio.gather(*(supervisor.activate(request) for _ in range(16)))

    assert authority.is_closed is True
    assert len({receipt.receipt_id for receipt in receipts}) == 16
    assert sorted(receipt.authority_generation for receipt in receipts) == list(range(2, 18))
    assert all(receipt.state == "degraded_local_blocked" for receipt in receipts)
    assert all(receipt.recovery_state == "global_sweep_required" for receipt in receipts)
    assert {name: len(port.calls) for name, port in ports.items()} == {
        name: 16 for name in ACK_NAMES
    }
    for port in ports.values():
        assert len({request.idempotency_key for request in port.calls}) == 16
    assert len(post_response.offers) == 16
    assert post_response.sweeps.count("privacy_finish_registry_unavailable") == 16
