from __future__ import annotations

import asyncio
from typing import cast
from uuid import UUID

import pytest
from tuntun_contracts.poc.framing import PttErrorReason, PttSafetyReceipt, PttSessionOutcome
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.reachy.production_ptt import ReachyLivePttSafetyAuthority

TURN_ID = UUID(int=404)


class _SafetyBridge:
    def __init__(
        self,
        *,
        receipt: PttSafetyReceipt | None,
        outcome: PttSessionOutcome | None,
    ) -> None:
        self._receipt = receipt
        self._outcome = outcome
        self.close_reasons: list[PttErrorReason] = []

    @property
    def final_safety_receipt(self) -> PttSafetyReceipt | None:
        return self._receipt

    @property
    def final_outcome(self) -> PttSessionOutcome | None:
        return self._outcome

    async def close(
        self,
        *,
        reason: PttErrorReason = PttErrorReason.TURN_CANCELLED,
    ) -> None:
        self.close_reasons.append(reason)


class _SlowSafetyBridge(_SafetyBridge):
    def __init__(
        self,
        *,
        receipt: PttSafetyReceipt | None,
        outcome: PttSessionOutcome | None,
    ) -> None:
        super().__init__(receipt=receipt, outcome=outcome)
        self.close_started = asyncio.Event()
        self.close_released = asyncio.Event()
        self.close_cancelled = 0

    async def close(
        self,
        *,
        reason: PttErrorReason = PttErrorReason.TURN_CANCELLED,
    ) -> None:
        self.close_reasons.append(reason)
        self.close_started.set()
        try:
            await self.close_released.wait()
        except asyncio.CancelledError:
            self.close_cancelled += 1
            raise


def _complete_ptt_receipt(turn_id: UUID = TURN_ID) -> PttSafetyReceipt:
    return PttSafetyReceipt(
        turn_id=turn_id,
        new_capture_rejected=True,
        recording_stopped=True,
        playback_stopped=True,
        motion_stopped=True,
        audio_reactive_disabled=True,
        owned_buffers_cleared=True,
    )


def _expected_safety_receipt(turn_id: UUID = TURN_ID) -> SafetyReceipt:
    return SafetyReceipt(
        turn_id=turn_id,
        playback_stopped=True,
        motion_stopped=True,
        buffers_cleared=True,
    )


def _expected_global_safety_receipt() -> SafetyReceipt:
    return SafetyReceipt(
        turn_id=None,
        playback_stopped=True,
        motion_stopped=True,
        buffers_cleared=True,
    )


async def _completed_close_task() -> asyncio.Task[None]:
    async def close() -> None:
        return None

    task = asyncio.create_task(close())
    await task
    return task


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_returns_exact_global_idle_receipt() -> None:
    authority = ReachyLivePttSafetyAuthority()

    receipt = await authority.stop_all(None)

    assert receipt == _expected_global_safety_receipt()
    assert type(receipt) is SafetyReceipt


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "corrupt_state",
    (
        "turn-without-bridge",
        "bridge-without-turn",
        "retained-close-task",
        "failed-close-latch",
        "falsey-failed-close-latch",
    ),
)
async def test_live_ptt_safety_authority_global_idle_fails_closed_when_inconsistent(
    corrupt_state: str,
) -> None:
    authority = ReachyLivePttSafetyAuthority()
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )

    if corrupt_state == "turn-without-bridge":
        authority._active_turn_id = TURN_ID
    elif corrupt_state == "bridge-without-turn":
        authority._active_bridge = bridge
    elif corrupt_state == "retained-close-task":
        authority._close_task = await _completed_close_task()
    elif corrupt_state == "failed-close-latch":
        authority._close_task_failed = True
    elif corrupt_state == "falsey-failed-close-latch":
        authority._close_task_failed = cast(bool, 0)

    with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
        await authority.stop_all(None)


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_global_idle_rejects_pending_owned_close() -> None:
    authority = ReachyLivePttSafetyAuthority()
    bridge = _SlowSafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )

    async with authority.bind(turn_id=TURN_ID, bridge=bridge):
        first_stop = asyncio.create_task(authority.stop_all(TURN_ID))
        await asyncio.wait_for(bridge.close_started.wait(), timeout=1)
        with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
            await authority.stop_all(None)
        bridge.close_released.set()
        assert await first_stop == _expected_safety_receipt()

    assert await authority.stop_all(None) == _expected_global_safety_receipt()
    assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]
    assert bridge.close_cancelled == 0
