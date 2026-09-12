from __future__ import annotations

import asyncio
import base64
import traceback
from collections.abc import Awaitable, Callable
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.poc.framing import TRANSPORT_AUDIO_FORMAT
from tuntun_contracts.poc.wake_handoff import (
    WAKE_HANDOFF_PREFIX_BYTES,
    encode_post_wake_pcm16_mono_wav,
    encode_wake_handoff_frame,
)
from tuntun_core.services.poc.wake_handoff import (
    CoreWakeHandoffError,
    captured_turn_from_wake_handoff_frame,
    read_captured_wake_handoff,
)

TURN_ID = UUID("12345678-1234-5678-1234-567812345678")
PCM = b"\x01\x00\x02\x00"
ReadAtMost = Callable[[int], Awaitable[bytes]]
ReadExactly = Callable[[int], Awaitable[bytes]]


def _frame(body: bytes) -> bytes:
    return len(body).to_bytes(WAKE_HANDOFF_PREFIX_BYTES, "big") + body


def test_core_receiver_admits_valid_wake_handoff_as_single_use_captured_turn() -> None:
    frame = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=3,
        wav_bytes=encode_post_wake_pcm16_mono_wav(PCM),
    )

    captured = captured_turn_from_wake_handoff_frame(
        frame,
        expected_handoff_generation=3,
    )

    assert captured.turn_id == TURN_ID
    assert captured.handoff_generation == 3
    assert captured.audio_format == TRANSPORT_AUDIO_FORMAT
    assert captured.audio_bytes == len(PCM)
    assert captured.claim_pcm() == bytearray(PCM)


@pytest.mark.parametrize("generation", (2, 4))
def test_core_receiver_rejects_stale_and_future_wake_handoff_generation(
    generation: int,
) -> None:
    frame = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=generation,
        wav_bytes=encode_post_wake_pcm16_mono_wav(PCM),
    )

    with pytest.raises(CoreWakeHandoffError, match="^core-wake-handoff-rejected$"):
        captured_turn_from_wake_handoff_frame(
            frame,
            expected_handoff_generation=3,
        )


def test_core_receiver_rejects_external_prewake_claim_when_present() -> None:
    body = canonical_mapping_bytes(
        {
            "capture_scope": "pre_and_post_wake",
            "handoff_generation": 3,
            "turn_id": str(TURN_ID),
            "version": 1,
            "wav_b64": "cHJpdmF0ZQ==",
        },
    )

    with pytest.raises(CoreWakeHandoffError, match="^core-wake-handoff-rejected$"):
        captured_turn_from_wake_handoff_frame(
            _frame(body),
            expected_handoff_generation=3,
        )


def test_core_receiver_redacts_private_contract_errors() -> None:
    private_audio = b"private-" + b"audio"
    private_b64 = base64.b64encode(private_audio).decode("ascii")
    body = canonical_mapping_bytes(
        {
            "capture_scope": "post_wake_only",
            "handoff_generation": 3,
            "turn_id": str(TURN_ID),
            "version": 1,
            "wav_b64": private_b64,
        },
    )

    with pytest.raises(CoreWakeHandoffError) as error:
        captured_turn_from_wake_handoff_frame(
            _frame(body),
            expected_handoff_generation=3,
        )

    assert str(error.value) == "core-wake-handoff-rejected"
    assert error.value.__cause__ is None
    rendered = "".join(
        traceback.format_exception(error.type, error.value, error.value.__traceback__),
    )
    assert private_b64 not in rendered
    assert "private-audio" not in repr(error.value)
    assert "private-audio" not in rendered


@pytest.mark.asyncio
async def test_core_receiver_reads_exact_length_prefixed_payload_and_requires_eof() -> None:
    frame = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=3,
        wav_bytes=encode_post_wake_pcm16_mono_wav(PCM),
    )
    chunks = [frame[:WAKE_HANDOFF_PREFIX_BYTES], frame[WAKE_HANDOFF_PREFIX_BYTES:]]
    requests: list[int] = []
    eof_requests: list[int] = []

    async def read_exactly(size: int) -> bytes:
        requests.append(size)
        return chunks.pop(0)

    async def read_at_most(size: int) -> bytes:
        eof_requests.append(size)
        return b""

    captured = await read_captured_wake_handoff(
        read_exactly,
        read_at_most,
        expected_handoff_generation=3,
        timeout_seconds=1.0,
    )

    assert requests == [WAKE_HANDOFF_PREFIX_BYTES, len(frame) - WAKE_HANDOFF_PREFIX_BYTES]
    assert eof_requests == [1]
    assert captured.claim_pcm() == bytearray(PCM)


@pytest.mark.asyncio
async def test_core_receiver_rejects_trailing_stream_bytes() -> None:
    frame = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=3,
        wav_bytes=encode_post_wake_pcm16_mono_wav(PCM),
    )
    read_exactly = _read_exactly_from_chunks(frame[:WAKE_HANDOFF_PREFIX_BYTES], frame[4:])

    async def read_at_most(size: int) -> bytes:
        assert size == 1
        return b"x"

    with pytest.raises(CoreWakeHandoffError, match="^core-wake-handoff-rejected$"):
        await read_captured_wake_handoff(
            read_exactly,
            read_at_most,
            expected_handoff_generation=3,
            timeout_seconds=1.0,
        )


@pytest.mark.asyncio
async def test_core_receiver_times_out_during_eof_check() -> None:
    frame = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=3,
        wav_bytes=encode_post_wake_pcm16_mono_wav(PCM),
    )
    read_exactly = _read_exactly_from_chunks(frame[:WAKE_HANDOFF_PREFIX_BYTES], frame[4:])

    async def blocked_read_at_most(size: int) -> bytes:
        del size
        await asyncio.Future()
        return b""

    with pytest.raises(CoreWakeHandoffError) as error:
        await read_captured_wake_handoff(
            read_exactly,
            blocked_read_at_most,
            expected_handoff_generation=3,
            timeout_seconds=0.01,
        )

    assert error.value.__cause__ is None


@pytest.mark.asyncio
async def test_core_receiver_suppresses_private_eof_failure_causes() -> None:
    frame = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=3,
        wav_bytes=encode_post_wake_pcm16_mono_wav(PCM),
    )
    read_exactly = _read_exactly_from_chunks(frame[:WAKE_HANDOFF_PREFIX_BYTES], frame[4:])

    async def failed_read_at_most(size: int) -> bytes:
        del size
        raise RuntimeError("private-eof-detail")

    with pytest.raises(CoreWakeHandoffError) as error:
        await read_captured_wake_handoff(
            read_exactly,
            failed_read_at_most,
            expected_handoff_generation=3,
            timeout_seconds=1.0,
        )

    assert error.value.__cause__ is None
    rendered = "".join(
        traceback.format_exception(error.type, error.value, error.value.__traceback__),
    )
    assert "private-eof-detail" not in repr(error.value)
    assert "private-eof-detail" not in rendered


@pytest.mark.asyncio
async def test_core_receiver_propagates_cancellation_during_eof_check() -> None:
    frame = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=3,
        wav_bytes=encode_post_wake_pcm16_mono_wav(PCM),
    )
    read_exactly = _read_exactly_from_chunks(frame[:WAKE_HANDOFF_PREFIX_BYTES], frame[4:])

    async def blocked_read_at_most(size: int) -> bytes:
        del size
        await asyncio.Future()
        return b""

    task = asyncio.create_task(
        read_captured_wake_handoff(
            read_exactly,
            blocked_read_at_most,
            expected_handoff_generation=3,
            timeout_seconds=10.0,
        ),
    )
    await asyncio.sleep(0)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_core_receiver_propagates_cancellation_without_wrapping_private_errors() -> None:
    async def blocked_read_exactly(size: int) -> bytes:
        del size
        await asyncio.Future()
        raise RuntimeError("private-reader-detail")

    task = asyncio.create_task(
        read_captured_wake_handoff(
            blocked_read_exactly,
            _empty_eof,
            expected_handoff_generation=3,
            timeout_seconds=10.0,
        ),
    )
    await asyncio.sleep(0)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_core_receiver_suppresses_private_reader_failure_causes() -> None:
    async def failed_read_exactly(size: int) -> bytes:
        del size
        raise RuntimeError("private-reader-detail")

    with pytest.raises(CoreWakeHandoffError) as error:
        await read_captured_wake_handoff(
            failed_read_exactly,
            _empty_eof,
            expected_handoff_generation=3,
            timeout_seconds=1.0,
        )

    assert error.value.__cause__ is None
    rendered = "".join(
        traceback.format_exception(error.type, error.value, error.value.__traceback__),
    )
    assert "private-reader-detail" not in rendered


def _read_exactly_from_chunks(*chunks: bytes) -> ReadExactly:
    pending = list(chunks)

    async def read_exactly(size: int) -> bytes:
        assert pending
        chunk = pending.pop(0)
        assert len(chunk) == size
        return chunk

    return read_exactly


async def _empty_eof(size: int) -> bytes:
    del size
    return b""


def test_core_receiver_module_keeps_core_to_contract_dependency_direction() -> None:
    imports = captured_turn_from_wake_handoff_frame.__globals__

    assert "decode_wake_handoff_frame" in imports
    assert all(not key.startswith("tuntun_edge") for key in imports)
