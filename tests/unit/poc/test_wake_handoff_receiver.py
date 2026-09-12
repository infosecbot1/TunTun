from __future__ import annotations

import asyncio
import base64
import traceback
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
async def test_core_receiver_reads_exact_length_prefixed_payload() -> None:
    frame = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=3,
        wav_bytes=encode_post_wake_pcm16_mono_wav(PCM),
    )
    chunks = [frame[:WAKE_HANDOFF_PREFIX_BYTES], frame[WAKE_HANDOFF_PREFIX_BYTES:]]
    requests: list[int] = []

    async def read_exactly(size: int) -> bytes:
        requests.append(size)
        return chunks.pop(0)

    captured = await read_captured_wake_handoff(
        read_exactly,
        expected_handoff_generation=3,
        timeout_seconds=1.0,
    )

    assert requests == [WAKE_HANDOFF_PREFIX_BYTES, len(frame) - WAKE_HANDOFF_PREFIX_BYTES]
    assert captured.claim_pcm() == bytearray(PCM)


@pytest.mark.asyncio
async def test_core_receiver_propagates_cancellation_without_wrapping_private_errors() -> None:
    async def blocked_read_exactly(size: int) -> bytes:
        del size
        await asyncio.Future()
        raise RuntimeError("private-reader-detail")

    task = asyncio.create_task(
        read_captured_wake_handoff(
            blocked_read_exactly,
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
            expected_handoff_generation=3,
            timeout_seconds=1.0,
        )

    assert error.value.__cause__ is None
    rendered = "".join(
        traceback.format_exception(error.type, error.value, error.value.__traceback__),
    )
    assert "private-reader-detail" not in rendered


def test_core_receiver_module_keeps_core_to_contract_dependency_direction() -> None:
    imports = captured_turn_from_wake_handoff_frame.__globals__

    assert "decode_wake_handoff_frame" in imports
    assert all(not key.startswith("tuntun_edge") for key in imports)
