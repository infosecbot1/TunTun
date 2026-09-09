from __future__ import annotations

import asyncio
from uuid import UUID

from tuntun_contracts.events import EventEnvelope, EventType, StopRequestedPayload
from tuntun_contracts.reachy import StopSignal

_MAX_PENDING_STOP_SIGNALS = 1


class ReachySignedStopInputPort:
    """Queue-backed StopInputPort fed only by verified, replay-accepted Reachy events."""

    def __init__(self) -> None:
        self._signals: asyncio.Queue[StopSignal] = asyncio.Queue(
            maxsize=_MAX_PENDING_STOP_SIGNALS
        )

    @property
    def pending_count(self) -> int:
        return self._signals.qsize()

    async def receive(self) -> StopSignal:
        signal = await self._signals.get()
        if type(signal) is not StopSignal:
            raise PermissionError("reachy-stop-input-rejected")
        return signal

    def publish_verified_stop(self, event: EventEnvelope) -> None:
        signal = _stop_signal_from_verified_event(event)
        _coalesce_stop_signal(self._signals, signal)


def _coalesce_stop_signal(
    signals: asyncio.Queue[StopSignal],
    signal: StopSignal,
) -> None:
    while True:
        try:
            signals.put_nowait(signal)
            return
        except asyncio.QueueFull:
            try:
                signals.get_nowait()
            except asyncio.QueueEmpty:
                continue


def _stop_signal_from_verified_event(event: EventEnvelope) -> StopSignal:
    if type(event) is not EventEnvelope:
        raise TypeError("event must be an exact EventEnvelope")
    event_id = event.event_id
    if type(event_id) is not UUID or event_id.int == 0:
        raise PermissionError("reachy-stop-input-rejected")
    payload = event.payload
    if (
        type(payload) is not StopRequestedPayload
        or event.event_type is not EventType.STOP_REQUESTED
        or payload.kind != EventType.STOP_REQUESTED.value
    ):
        raise PermissionError("unsupported_verified_reachy_event")
    return StopSignal(
        signal_id=event_id,
        source=payload.source,
        occurred_at=event.occurred_at,
    )


__all__ = ("ReachySignedStopInputPort",)
