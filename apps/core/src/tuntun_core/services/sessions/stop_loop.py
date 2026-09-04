from __future__ import annotations

from typing import Protocol
from uuid import UUID

from tuntun_contracts.reachy import SafetyReceipt, StopSignal


class StopInputPort(Protocol):
    async def receive(self) -> StopSignal: ...


class TurnCoordinatorPort(Protocol):
    def active_turn_id(self) -> UUID | None: ...

    async def cancel(self, turn_id: UUID, reason: str) -> None: ...


class ReachyStopPort(Protocol):
    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt: ...


class StopLoop:
    def __init__(
        self,
        stop_input: StopInputPort,
        coordinator: TurnCoordinatorPort,
        reachy: ReachyStopPort,
    ) -> None:
        self._stop_input = stop_input
        self._coordinator = coordinator
        self._reachy = reachy

    async def run_once(self) -> None:
        signal = await self._stop_input.receive()
        if type(signal) is not StopSignal:
            raise TypeError("stop input must return an exact StopSignal")
        turn_id = self._coordinator.active_turn_id()
        if turn_id is None:
            receipt = await self._reachy.stop_all(None)
            _require_complete_safety(receipt)
            return
        try:
            await self._coordinator.cancel(turn_id, _cancellation_reason(signal.source))
        except Exception:
            receipt = await self._reachy.stop_all(turn_id)
            _require_complete_safety(receipt)
            raise


def _cancellation_reason(source: str) -> str:
    if source == "physical_input":
        return "physical_stop"
    if source == "watchdog":
        return "watchdog"
    return "stop"


def _require_complete_safety(receipt: SafetyReceipt) -> None:
    if type(receipt) is not SafetyReceipt:
        raise TypeError("idle stop requires an exact SafetyReceipt")
    if not (receipt.playback_stopped and receipt.motion_stopped and receipt.buffers_cleared):
        raise RuntimeError("idle_stop_safety_incomplete")


__all__ = ["StopLoop"]
