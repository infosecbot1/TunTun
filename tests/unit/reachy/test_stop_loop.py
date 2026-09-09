from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.events import EventEnvelope, EventType, StopRequestedPayload
from tuntun_contracts.reachy import SafetyReceipt, StopSignal
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
from tuntun_testing.fake_clock import FakeClock


class _BudgetFake:
    def __init__(self) -> None:
        self.reconciliations: list[BudgetReconciliationRequest] = []

    async def reconcile_turn(
        self,
        request: BudgetReconciliationRequest,
    ) -> tuple[()]:
        self.reconciliations.append(request)
        return ()


class _ReachyFake:
    def __init__(self) -> None:
        self.stopped_turns: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stopped_turns.append(turn_id)
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


class _GatedReachy(_ReachyFake):
    def __init__(self) -> None:
        super().__init__()
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stopped_turns.append(turn_id)
        self.entered.set()
        await self.release.wait()
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


class _PrivateFailureReachy(_ReachyFake):
    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        del turn_id
        raise RuntimeError("private-device-path")


class _QueuedStopInput:
    def __init__(self, *signals: StopSignal) -> None:
        self._signals: asyncio.Queue[StopSignal] = asyncio.Queue()
        for signal in signals:
            self._signals.put_nowait(signal)

    async def receive(self) -> StopSignal:
        return await self._signals.get()


class _BlockingStopInput:
    def __init__(self) -> None:
        self.entered = asyncio.Event()

    async def receive(self) -> StopSignal:
        self.entered.set()
        await asyncio.Event().wait()
        raise AssertionError("unreachable")


def _stop_loop_types() -> tuple[type[Any], type[PermissionError]]:
    try:
        from tuntun_core.services.reachy.stop_loop import ReachyStopLoop, ReachyStopLoopError
    except ModuleNotFoundError:
        pytest.fail("ReachyStopLoop is missing")
    return ReachyStopLoop, ReachyStopLoopError


def _stop_input_type() -> type[Any]:
    try:
        from tuntun_core.adapters.reachy.stop_input import ReachySignedStopInputPort
    except ModuleNotFoundError:
        pytest.fail("ReachySignedStopInputPort is missing")
    return ReachySignedStopInputPort


def _coordinator(reachy: _ReachyFake) -> TurnCoordinator:
    return TurnCoordinator(
        budget=_BudgetFake(),
        reachy=reachy,
        clock=FakeClock(datetime(2026, 8, 27, tzinfo=UTC)),
    )


def _stop_signal() -> StopSignal:
    return StopSignal(
        signal_id=uuid4(),
        source="physical_input",
        occurred_at=datetime(2026, 8, 27, 17, 30, tzinfo=UTC),
    )


def _verified_stop_event(event_id: UUID) -> EventEnvelope:
    turn_id = uuid4()
    payload = StopRequestedPayload(
        kind=EventType.STOP_REQUESTED.value,
        turn_id=turn_id,
        source="physical_input",
    )
    return EventEnvelope(
        schema_version="1.0",
        event_id=event_id,
        event_type=EventType.STOP_REQUESTED,
        household_id=uuid4(),
        device_id=uuid4(),
        session_id=None,
        correlation_id=turn_id,
        causation_id=None,
        device_sequence=1,
        occurred_at=datetime(2026, 8, 27, 17, 30, tzinfo=UTC),
        sensitivity=Sensitivity.HOUSEHOLD,
        payload_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="reachy-stop-test",
            value_b64=base64.b64encode(b"x" * 32).decode("ascii"),
        ),
        payload=payload,
    )


@pytest.mark.asyncio
async def test_stop_input_coalesces_valid_signed_flood_to_one_pending_signal() -> None:
    stop_input = _stop_input_type()()
    first = uuid4()
    second = uuid4()

    stop_input.publish_verified_stop(_verified_stop_event(first))
    stop_input.publish_verified_stop(_verified_stop_event(second))

    assert stop_input.pending_count == 1
    signal = await stop_input.receive()
    assert signal.signal_id == second
    assert stop_input.pending_count == 0


@pytest.mark.asyncio
async def test_stop_loop_cancels_the_exact_active_turn() -> None:
    reachy = _ReachyFake()
    coordinator = _coordinator(reachy)
    turn_id = uuid4()
    await coordinator.start(turn_id)
    ReachyStopLoop, _ReachyStopLoopError = _stop_loop_types()

    loop = ReachyStopLoop(
        stop_input=_QueuedStopInput(_stop_signal()),
        coordinator=coordinator,
        reachy=reachy,
    )
    await loop.run_once()

    assert reachy.stopped_turns == [turn_id]
    assert coordinator.active_turn_id() is None
    assert coordinator.state is CoordinatorState.IDLE


@pytest.mark.asyncio
async def test_stop_loop_uses_one_barrier_for_concurrent_active_stops() -> None:
    reachy = _GatedReachy()
    coordinator = _coordinator(reachy)
    turn_id = uuid4()
    await coordinator.start(turn_id)
    ReachyStopLoop, _ReachyStopLoopError = _stop_loop_types()
    loop = ReachyStopLoop(
        stop_input=_QueuedStopInput(_stop_signal(), _stop_signal()),
        coordinator=coordinator,
        reachy=reachy,
    )

    first = asyncio.create_task(loop.run_once())
    await asyncio.wait_for(reachy.entered.wait(), timeout=1)
    second = asyncio.create_task(loop.run_once())
    await asyncio.sleep(0)
    reachy.release.set()
    await asyncio.wait_for(asyncio.gather(first, second), timeout=1)

    assert reachy.stopped_turns == [turn_id]
    assert coordinator.active_turn_id() is None
    assert coordinator.state is CoordinatorState.IDLE


@pytest.mark.asyncio
async def test_stop_loop_issues_idle_household_stop() -> None:
    reachy = _ReachyFake()
    coordinator = _coordinator(reachy)
    ReachyStopLoop, _ReachyStopLoopError = _stop_loop_types()
    loop = ReachyStopLoop(
        stop_input=_QueuedStopInput(_stop_signal()),
        coordinator=coordinator,
        reachy=reachy,
    )

    await loop.run_once()

    assert reachy.stopped_turns == [None]
    assert coordinator.active_turn_id() is None
    assert coordinator.state is CoordinatorState.IDLE


@pytest.mark.asyncio
async def test_stop_loop_sanitizes_idle_stop_failures() -> None:
    reachy = _PrivateFailureReachy()
    coordinator = _coordinator(reachy)
    ReachyStopLoop, ReachyStopLoopError = _stop_loop_types()
    loop = ReachyStopLoop(
        stop_input=_QueuedStopInput(_stop_signal()),
        coordinator=coordinator,
        reachy=cast(Any, reachy),
    )

    with pytest.raises(ReachyStopLoopError) as failure:
        await loop.run_once()

    assert str(failure.value) == "reachy-stop-input-rejected"
    assert "private-device-path" not in repr(failure.value)
    assert failure.value.__cause__ is None


@pytest.mark.asyncio
async def test_stop_loop_run_preserves_owner_cancellation() -> None:
    stop_input = _BlockingStopInput()
    reachy = _ReachyFake()
    coordinator = _coordinator(reachy)
    ReachyStopLoop, _ReachyStopLoopError = _stop_loop_types()
    loop = ReachyStopLoop(stop_input=stop_input, coordinator=coordinator, reachy=reachy)

    runner = asyncio.create_task(loop.run())
    await asyncio.wait_for(stop_input.entered.wait(), timeout=1)
    runner.cancel("owner-stop-loop-cancel")

    with pytest.raises(asyncio.CancelledError) as failure:
        await runner
    assert failure.value.args == ("owner-stop-loop-cancel",)
    assert reachy.stopped_turns == []
