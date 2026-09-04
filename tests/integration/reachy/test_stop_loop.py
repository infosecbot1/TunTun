from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.reachy import SafetyReceipt, StopSignal
from tuntun_core.services.sessions.stop_loop import StopLoop


class _StopInput:
    def __init__(self, signal: StopSignal) -> None:
        self._signal = signal

    async def receive(self) -> StopSignal:
        return self._signal


class _Coordinator:
    def __init__(self, active_turn_id: UUID | None, *, fail_cancel: bool = False) -> None:
        self._active_turn_id = active_turn_id
        self._fail_cancel = fail_cancel
        self.cancelled: list[tuple[UUID, str]] = []

    def active_turn_id(self) -> UUID | None:
        return self._active_turn_id

    async def cancel(self, turn_id: UUID, reason: str) -> None:
        if self._fail_cancel:
            raise RuntimeError("coordinator_cancel_failed")
        self.cancelled.append((turn_id, reason))
        if turn_id == self._active_turn_id:
            self._active_turn_id = None


class _Reachy:
    def __init__(self, *, complete: bool = True) -> None:
        self._complete = complete
        self.stopped_turns: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stopped_turns.append(turn_id)
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=self._complete,
            motion_stopped=self._complete,
            buffers_cleared=self._complete,
        )


def _signal(source: str) -> StopSignal:
    return StopSignal(
        signal_id=uuid4(),
        source=source,  # type: ignore[arg-type]
        occurred_at=datetime(2026, 9, 4, 1, 2, 3, tzinfo=UTC),
    )


@pytest.mark.asyncio
async def test_stop_signal_cancels_current_turn_with_safe_reason() -> None:
    turn_id = uuid4()
    coordinator = _Coordinator(turn_id)
    reachy = _Reachy()
    loop = StopLoop(_StopInput(_signal("edge_keyword")), coordinator, reachy)

    await loop.run_once()

    assert coordinator.active_turn_id() is None
    assert coordinator.cancelled == [(turn_id, "stop")]
    assert reachy.stopped_turns == []


@pytest.mark.asyncio
async def test_physical_stop_signal_uses_physical_stop_cancellation_reason() -> None:
    turn_id = uuid4()
    coordinator = _Coordinator(turn_id)
    loop = StopLoop(_StopInput(_signal("physical_input")), coordinator, _Reachy())

    await loop.run_once()

    assert coordinator.cancelled == [(turn_id, "physical_stop")]


@pytest.mark.asyncio
async def test_stop_signal_without_active_turn_issues_household_idle_stop() -> None:
    coordinator = _Coordinator(None)
    reachy = _Reachy()
    loop = StopLoop(_StopInput(_signal("owner_console")), coordinator, reachy)

    await loop.run_once()

    assert coordinator.cancelled == []
    assert reachy.stopped_turns == [None]


@pytest.mark.asyncio
async def test_stop_signal_without_active_turn_requires_complete_safety_receipt() -> None:
    coordinator = _Coordinator(None)
    loop = StopLoop(_StopInput(_signal("owner_console")), coordinator, _Reachy(complete=False))

    with pytest.raises(RuntimeError, match="idle_stop_safety_incomplete"):
        await loop.run_once()


@pytest.mark.asyncio
async def test_stop_signal_falls_back_to_direct_reachy_stop_when_cancellation_fails() -> None:
    turn_id = uuid4()
    coordinator = _Coordinator(turn_id, fail_cancel=True)
    reachy = _Reachy()
    loop = StopLoop(_StopInput(_signal("watchdog")), coordinator, reachy)

    with pytest.raises(RuntimeError, match="coordinator_cancel_failed"):
        await loop.run_once()

    assert coordinator.cancelled == []
    assert reachy.stopped_turns == [turn_id]
