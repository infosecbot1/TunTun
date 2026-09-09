from __future__ import annotations

import asyncio
from typing import NoReturn, Protocol
from uuid import UUID

from tuntun_contracts.reachy import SafetyReceipt, StopSignal
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator


class StopInput(Protocol):
    async def receive(self) -> StopSignal: ...


class IdleReachySafety(Protocol):
    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt: ...


class ReachyStopLoopError(PermissionError):
    def __init__(self) -> None:
        super().__init__("reachy-stop-input-rejected")

    def __repr__(self) -> str:
        return "ReachyStopLoopError()"


class ReachyStopLoop:
    """Long-lived consumer for verified household stop input."""

    def __init__(
        self,
        *,
        stop_input: StopInput,
        coordinator: TurnCoordinator,
        reachy: IdleReachySafety,
    ) -> None:
        if not callable(getattr(stop_input, "receive", None)):
            raise TypeError("reachy stop input required")
        if type(coordinator) is not TurnCoordinator:
            raise TypeError("turn coordinator must be an exact TurnCoordinator")
        if not callable(getattr(reachy, "stop_all", None)):
            raise TypeError("reachy safety port required")
        self._stop_input = stop_input
        self._coordinator = coordinator
        self._reachy = reachy

    async def run_once(self) -> None:
        try:
            signal = await self._stop_input.receive()
            if type(signal) is not StopSignal:
                raise ReachyStopLoopError
            await self._apply_stop()
        except asyncio.CancelledError:
            raise
        except ReachyStopLoopError:
            raise
        except Exception:
            raise ReachyStopLoopError from None

    async def run(self) -> NoReturn:
        while True:
            await self.run_once()

    async def _apply_stop(self) -> None:
        turn_id = self._coordinator.active_turn_id()
        if turn_id is None:
            await self._stop_idle()
            return
        if type(turn_id) is not UUID or turn_id.int == 0:
            raise ReachyStopLoopError
        await self._coordinator.cancel(turn_id, "physical_stop")

    async def _stop_idle(self) -> None:
        receipt = await self._reachy.stop_all(None)
        if not _complete_idle_receipt(receipt):
            raise ReachyStopLoopError


def _complete_idle_receipt(receipt: object) -> bool:
    return (
        type(receipt) is SafetyReceipt
        and receipt.turn_id is None
        and receipt.playback_stopped is True
        and receipt.motion_stopped is True
        and receipt.buffers_cleared is True
    )


__all__ = ("ReachyStopLoop", "ReachyStopLoopError")
