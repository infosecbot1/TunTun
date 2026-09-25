# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

import pytest
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.services.privacy import supervisor as supervisor_module
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyAckName,
    PrivacyComponentAckPort,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    PrivacyComponentReconciler,
)
from tuntun_core.services.privacy.finish_registry import PrivacyFinishRegistry
from tuntun_core.services.privacy.supervisor import (
    CancellationSafePrivacyActivationLock,
    PrivacyActivationReceipt,
    PrivacySupervisor,
)

PROCESS_EPOCH = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
TURN_ID = UUID("11111111-2222-3333-4444-555555555555")
WAIT_SECONDS = 1.0


class UtcClock:
    def __init__(self, *, fail_after: int | None = None) -> None:
        self.value = datetime(2026, 9, 21, tzinfo=UTC)
        self.calls = 0
        self.fail_after = fail_after

    def now(self) -> datetime:
        self.calls += 1
        if self.fail_after is not None and self.calls > self.fail_after:
            raise RuntimeError("diagnostic clock unavailable")
        result = self.value
        self.value += timedelta(microseconds=1)
        return result


class AckPort(PrivacyComponentAckPort):
    def __init__(self, name: PrivacyAckName, mode: str = "ok") -> None:
        self.name = name
        self.mode = mode
        self.calls = 0
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        self.calls += 1
        self.started.set()
        if self.mode == "gate":
            await self.release.wait()
        safety = None
        if request.component_code == "reachy":
            safety = SafetyReceipt(
                turn_id=request.turn_id,
                playback_stopped=True,
                motion_stopped=True,
                buffers_cleared=True,
            )
        generation = request.authority_generation
        if self.mode == "wrong_generation":
            generation += 1
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=UUID(int=50_000 + ACK_NAMES.index(request.component_code)),
            reachy_safety_receipt=safety,
        )


class CapturingPostResponse:
    def __init__(self) -> None:
        self.offers: list[tuple[object, PrivacyActivation, PrivacyActivationReceipt]] = []
        self.adopted: dict[UUID, dict[str, asyncio.Task[object]]] = {}
        self.orphaned: list[UUID] = []
        self.sweeps: list[tuple[str, object | None]] = []

    def offer_nowait(
        self,
        seed: object,
        activation: PrivacyActivation,
        receipt: PrivacyActivationReceipt,
    ) -> bool:
        self.offers.append((seed, activation, receipt))
        return True

    def adopt_inflight_nowait(
        self,
        receipt_id: UUID,
        tasks: dict[str, asyncio.Task[object]],
    ) -> None:
        self.adopted.setdefault(receipt_id, {}).update(tasks)

    def mark_adoption_orphaned_nowait(self, receipt_id: UUID) -> None:
        self.orphaned.append(receipt_id)

    def request_global_sweep_nowait(
        self,
        reason: str,
        incident_id: object | None = None,
    ) -> None:
        self.sweeps.append((reason, incident_id))


class FailingStartRegistry(PrivacyFinishRegistry):
    def start(self, receipt_id: UUID, finish_factory: object) -> asyncio.Task[object]:
        del receipt_id, finish_factory
        raise MemoryError("task allocation failed")

    def publish(self, receipt: object) -> None:
        raise AssertionError("inline fallback must not publish")


def build_supervisor(
    *,
    modes: dict[PrivacyAckName, str] | None = None,
    clock: UtcClock | None = None,
    registry: PrivacyFinishRegistry | None = None,
) -> tuple[
    PrivacyAuthorityStore,
    object,
    dict[PrivacyAckName, AckPort],
    CapturingPostResponse,
    PrivacyFinishRegistry,
    PrivacySupervisor,
]:
    selected_clock = clock or UtcClock()
    authority = PrivacyAuthorityStore(PROCESS_EPOCH, observation_clock=selected_clock)
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    source = authority.observations
    assert source is not None
    selected_modes = modes or {}
    ports = {name: AckPort(name, selected_modes.get(name, "ok")) for name in ACK_NAMES}
    components = PrivacyComponentReconciler(ports, observations=source)
    post_response = CapturingPostResponse()
    selected_registry = registry or PrivacyFinishRegistry()
    supervisor = PrivacySupervisor(
        authority=authority,
        finish_registry=selected_registry,
        post_response=post_response,
        components=components,
        activation_lock=CancellationSafePrivacyActivationLock(),
        observation_store=source,
    )
    return authority, source, ports, post_response, selected_registry, supervisor


def activation() -> PrivacyActivation:
    return PrivacyActivation(source="owner_console", turn_id=TURN_ID)


def observed_by_name(snapshot):
    return dict(zip(ACK_NAMES, snapshot.components, strict=True))


def assert_one_winning_ack_per_component(snapshot, ports) -> None:
    assert len(snapshot.components) == len(ACK_NAMES) == 9
    assert (
        tuple(None if item is None else item.request.component_code for item in snapshot.components)
        == ACK_NAMES
    )
    assert all(item is not None for item in snapshot.components)
    assert all(ports[name].calls == 1 for name in ACK_NAMES)
    assert (
        len({item.downstream_receipt_id for item in snapshot.components if item is not None}) == 9
    )


@pytest.mark.asyncio
async def test_supervisor_immediate_acks_publish_exact_canonical_observations() -> None:
    authority, source, ports, post_response, _registry, supervisor = build_supervisor()

    receipt = await supervisor.activate(activation())

    assert authority.is_closed is True
    assert authority.native_close_count == 1
    assert receipt.state == "active"
    assert receipt.edge_acknowledged is True
    assert receipt.missing_acknowledgements == ()
    assert len(post_response.offers) == 1
    assert post_response.adopted == {}
    snapshot = source.snapshot()
    assert snapshot.origin == "activation_close"
    assert snapshot.authority == authority.state_snapshot()
    assert_one_winning_ack_per_component(snapshot, ports)
    for name, item in observed_by_name(snapshot).items():
        assert item is not None
        assert item.request.job_id == post_response.offers[0][0].job_id
        assert item.request.authority_generation == receipt.authority_generation
        assert item.request.turn_id == TURN_ID
        assert item.request.idempotency_key.endswith(f":component:{name}")
        assert item.requested_at is not None
        assert item.acknowledged_at is not None
        assert item.downstream_receipt_id == UUID(int=50_000 + ACK_NAMES.index(name))


@pytest.mark.asyncio
async def test_supervisor_invalid_receipt_keeps_request_fact_without_ack_fact() -> None:
    authority, source, ports, post_response, _registry, supervisor = build_supervisor(
        modes={"graph": "wrong_generation"}
    )

    receipt = await supervisor.activate(activation())

    assert authority.native_close_count == 1
    assert receipt.state == "degraded_local_blocked"
    assert receipt.missing_acknowledgements == ("graph",)
    assert len(post_response.offers) == 1
    assert all(port.calls == 1 for port in ports.values())
    records = observed_by_name(source.snapshot())
    graph = records["graph"]
    assert graph is not None
    assert graph.requested_at is not None
    assert graph.acknowledged_at is None
    assert graph.downstream_receipt_id is None
    assert all(
        records[name] is not None and records[name].downstream_receipt_id is not None
        for name in ACK_NAMES
        if name != "graph"
    )


@pytest.mark.asyncio
async def test_supervisor_registry_failure_runs_one_observed_inline_finish() -> None:
    registry = FailingStartRegistry()
    authority, source, ports, post_response, _registry, supervisor = build_supervisor(
        registry=registry
    )

    receipt = await supervisor.activate(activation())

    assert authority.native_close_count == 1
    assert receipt.state == "degraded_local_blocked"
    assert receipt.recovery_state == "global_sweep_required"
    assert receipt.missing_acknowledgements == ()
    assert receipt.edge_acknowledged is True
    assert len(post_response.offers) == 1
    assert post_response.sweeps
    assert_one_winning_ack_per_component(source.snapshot(), ports)


@pytest.mark.asyncio
async def test_supervisor_adopted_late_ack_uses_original_handle_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(supervisor_module, "RECEIPT_TAIL_SECONDS", 0.450)
    authority, source, ports, post_response, _registry, supervisor = build_supervisor(
        modes={"identity_buffers": "gate"}
    )
    activation_task = asyncio.create_task(supervisor.activate(activation()))
    try:
        await asyncio.wait_for(ports["identity_buffers"].started.wait(), WAIT_SECONDS)
        receipt = await asyncio.wait_for(activation_task, WAIT_SECONDS)
        assert authority.native_close_count == 1
        assert receipt.state == "degraded_local_blocked"
        assert receipt.missing_acknowledgements == ("identity_buffers",)
        adopted = post_response.adopted[receipt.receipt_id]["identity_buffers"]
        before = source.snapshot()
        pending = before.components[ACK_NAMES.index("identity_buffers")]
        assert pending is not None
        assert pending.acknowledged_at is None
        assert pending.downstream_receipt_id is None

        ports["identity_buffers"].release.set()
        await asyncio.wait_for(asyncio.shield(adopted), WAIT_SECONDS)

        after = source.snapshot()
        completed = after.components[ACK_NAMES.index("identity_buffers")]
        assert completed is not None
        assert completed.request == pending.request
        assert completed.requested_at == pending.requested_at
        assert completed.acknowledged_at is not None
        assert completed.downstream_receipt_id == UUID(
            int=50_000 + ACK_NAMES.index("identity_buffers")
        )
        for index, name in enumerate(ACK_NAMES):
            if name != "identity_buffers":
                assert after.components[index] == before.components[index]
        assert all(port.calls == 1 for port in ports.values())
        assert receipt.state == "degraded_local_blocked"
    finally:
        ports["identity_buffers"].release.set()
        if not activation_task.done():
            activation_task.cancel()
        await asyncio.gather(activation_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_supervisor_completion_after_real_native_reclose_cannot_publish_stale_ack() -> None:
    authority, source, ports, _post_response, _registry, supervisor = build_supervisor(
        modes={"graph": "gate"}
    )
    activation_task = asyncio.create_task(supervisor.activate(activation()))
    try:
        await asyncio.wait_for(ports["graph"].started.wait(), WAIT_SECONDS)
        await asyncio.sleep(0)
        operation_snapshot = source.snapshot()
        graph = operation_snapshot.components[ACK_NAMES.index("graph")]
        assert graph is not None
        assert graph.downstream_receipt_id is None

        replacement = authority.close_and_capture()
        assert replacement.seed.generation != operation_snapshot.authority.generation
        assert authority.state_snapshot().raw_word != operation_snapshot.authority.raw_word
        ports["graph"].release.set()
        receipt = await asyncio.wait_for(activation_task, WAIT_SECONDS)

        assert receipt.state == "active"
        assert receipt.missing_acknowledgements == ()
        assert ports["graph"].calls == 1
        assert source.snapshot().components == (None,) * 9
    finally:
        ports["graph"].release.set()
        if not activation_task.done():
            activation_task.cancel()
        await asyncio.gather(activation_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_supervisor_caller_cancellation_preserves_original_observation_handle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(supervisor_module, "RECEIPT_TAIL_SECONDS", 0.450)
    authority, source, ports, post_response, registry, supervisor = build_supervisor(
        modes={"identity_buffers": "gate"}
    )
    request = asyncio.create_task(supervisor.activate(activation()))
    try:
        await asyncio.wait_for(ports["identity_buffers"].started.wait(), WAIT_SECONDS)
        request.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(request, WAIT_SECONDS)
        await asyncio.wait_for(registry.wait_finished(authority.receipt_id_for(2)), WAIT_SECONDS)
        receipt = cast(
            PrivacyActivationReceipt,
            registry.query(authority.receipt_id_for(2)),
        )
        assert receipt.state == "degraded_local_blocked"
        assert len(post_response.offers) == 1
        pending = source.snapshot().components[ACK_NAMES.index("identity_buffers")]
        assert pending is not None
        assert pending.downstream_receipt_id is None

        adopted = post_response.adopted[receipt.receipt_id]["identity_buffers"]
        ports["identity_buffers"].release.set()
        await asyncio.wait_for(asyncio.shield(adopted), WAIT_SECONDS)
        completed = source.snapshot().components[ACK_NAMES.index("identity_buffers")]
        assert completed is not None
        assert completed.request == pending.request
        assert completed.requested_at == pending.requested_at
        assert completed.downstream_receipt_id == UUID(
            int=50_000 + ACK_NAMES.index("identity_buffers")
        )
        assert ports["identity_buffers"].calls == 1
    finally:
        ports["identity_buffers"].release.set()
        if not request.done():
            request.cancel()
        await asyncio.gather(request, return_exceptions=True)


@pytest.mark.asyncio
async def test_supervisor_clock_fault_marks_timeline_unhealthy_but_preserves_valid_receipts() -> (
    None
):
    clock = UtcClock(fail_after=3)
    authority, source, ports, post_response, _registry, supervisor = build_supervisor(clock=clock)

    receipt = await supervisor.activate(activation())

    assert authority.native_close_count == 1
    assert receipt.state == "active"
    assert receipt.edge_acknowledged is True
    assert receipt.missing_acknowledgements == ()
    assert len(post_response.offers) == 1
    assert all(port.calls == 1 for port in ports.values())
    snapshot = source.snapshot()
    assert snapshot.clock_healthy is False
    assert snapshot.authority_observed_at == datetime(2026, 9, 21, 0, 0, 0, 2, tzinfo=UTC)
    for name, item in observed_by_name(snapshot).items():
        assert item is not None
        assert item.requested_at is None
        assert item.acknowledged_at is None
        assert item.downstream_receipt_id == UUID(int=50_000 + ACK_NAMES.index(name))
