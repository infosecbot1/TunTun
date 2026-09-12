"""Core-side parser boundary for local post-wake handoff frames."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable

from tuntun_contracts.poc.framing import TRANSPORT_AUDIO_FORMAT
from tuntun_contracts.poc.wake_handoff import (
    MAX_WAKE_HANDOFF_BODY_BYTES,
    MAX_WAKE_HANDOFF_GENERATION,
    WAKE_HANDOFF_PREFIX_BYTES,
    decode_post_wake_pcm16_mono_wav,
    decode_wake_handoff_frame,
)

from .ports import CapturedTurn

_CONTROL_FLOW_ERRORS: tuple[type[BaseException], ...] = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)
ReadExactly = Callable[[int], Awaitable[bytes]]
ReadAtMost = Callable[[int], Awaitable[bytes]]


class CoreWakeHandoffError(RuntimeError):
    """Content-free Core wake handoff rejection."""

    def __init__(self) -> None:
        super().__init__("core-wake-handoff-rejected")

    def __repr__(self) -> str:
        return "CoreWakeHandoffError()"


def captured_turn_from_wake_handoff_frame(
    frame: bytes,
    *,
    expected_handoff_generation: int,
) -> CapturedTurn:
    if not _is_valid_generation(expected_handoff_generation):
        raise CoreWakeHandoffError()
    pcm: bytearray | None = None
    try:
        payload = decode_wake_handoff_frame(frame)
        if payload.handoff_generation != expected_handoff_generation:
            raise CoreWakeHandoffError()
        pcm = bytearray(decode_post_wake_pcm16_mono_wav(payload.wav_bytes()))
        captured = CapturedTurn.take_ownership(
            turn_id=payload.turn_id,
            audio_format=TRANSPORT_AUDIO_FORMAT,
            pcm=pcm,
            handoff_generation=payload.handoff_generation,
        )
        pcm = None
        return captured
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        if pcm is not None:
            pcm[:] = b"\x00" * len(pcm)
            pcm.clear()
        raise CoreWakeHandoffError() from None


async def read_captured_wake_handoff(
    read_exactly: ReadExactly,
    read_at_most: ReadAtMost,
    *,
    expected_handoff_generation: int,
    timeout_seconds: float,
) -> CapturedTurn:
    if (
        not callable(read_exactly)
        or not callable(read_at_most)
        or not _is_valid_generation(expected_handoff_generation)
        or not _is_valid_timeout(timeout_seconds)
    ):
        raise CoreWakeHandoffError()
    loop = asyncio.get_running_loop()
    deadline = loop.time() + float(timeout_seconds)
    try:
        header = await _read_exactly_with_deadline(
            read_exactly,
            WAKE_HANDOFF_PREFIX_BYTES,
            deadline=deadline,
        )
        declared_length = int.from_bytes(header, "big")
        if not 1 <= declared_length <= MAX_WAKE_HANDOFF_BODY_BYTES:
            raise CoreWakeHandoffError()
        body = await _read_exactly_with_deadline(
            read_exactly,
            declared_length,
            deadline=deadline,
        )
        extra = await _read_at_most_with_deadline(read_at_most, 1, deadline=deadline)
        if extra != b"":
            raise CoreWakeHandoffError()
        return captured_turn_from_wake_handoff_frame(
            header + body,
            expected_handoff_generation=expected_handoff_generation,
        )
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise CoreWakeHandoffError() from None


async def _read_exactly_with_deadline(
    read_exactly: ReadExactly,
    size: int,
    *,
    deadline: float,
) -> bytes:
    remaining = deadline - asyncio.get_running_loop().time()
    if remaining <= 0.0:
        raise CoreWakeHandoffError()
    raw = await asyncio.wait_for(read_exactly(size), timeout=remaining)
    if type(raw) is not bytes or len(raw) != size:
        raise CoreWakeHandoffError()
    return raw


async def _read_at_most_with_deadline(
    read_at_most: ReadAtMost,
    size: int,
    *,
    deadline: float,
) -> bytes:
    remaining = deadline - asyncio.get_running_loop().time()
    if remaining <= 0.0:
        raise CoreWakeHandoffError()
    raw = await asyncio.wait_for(read_at_most(size), timeout=remaining)
    if type(raw) is not bytes or len(raw) > size:
        raise CoreWakeHandoffError()
    return raw


def _is_valid_timeout(value: float) -> bool:
    return (type(value) is float or type(value) is int) and math.isfinite(value) and value > 0.0


def _is_valid_generation(value: int) -> bool:
    return type(value) is int and 0 <= value <= MAX_WAKE_HANDOFF_GENERATION
