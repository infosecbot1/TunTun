from __future__ import annotations

import ast
import base64
import traceback
import wave
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import pytest
from tuntun_contracts.base import JCS_MAX_SAFE_INTEGER, canonical_mapping_bytes
from tuntun_contracts.poc.wake_handoff import (
    MAX_WAKE_HANDOFF_BODY_BYTES,
    WAKE_HANDOFF_PREFIX_BYTES,
    WakeHandoffContractError,
    WakeHandoffPayload,
    decode_post_wake_pcm16_mono_wav,
    decode_wake_handoff_frame,
    encode_post_wake_pcm16_mono_wav,
    encode_wake_handoff_frame,
    validate_post_wake_wav,
)

TURN_ID = UUID("12345678-1234-5678-1234-567812345678")
PCM = b"\x01\x00\x02\x00"


def _frame(body: bytes) -> bytes:
    return len(body).to_bytes(WAKE_HANDOFF_PREFIX_BYTES, "big") + body


def _body(
    *,
    turn_id: object = str(TURN_ID),
    generation: object = 7,
    wav_b64: object | None = None,
    capture_scope: object = "post_wake_only",
) -> bytes:
    if wav_b64 is None:
        wav_b64 = base64.b64encode(encode_post_wake_pcm16_mono_wav(PCM)).decode("ascii")
    return canonical_mapping_bytes(
        {
            "capture_scope": capture_scope,
            "handoff_generation": generation,
            "turn_id": turn_id,
            "version": 1,
            "wav_b64": wav_b64,
        },
    )


def test_wake_handoff_frame_round_trips_as_canonical_length_prefixed_json() -> None:
    wav = encode_post_wake_pcm16_mono_wav(PCM)

    frame = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=7,
        wav_bytes=wav,
    )

    declared = int.from_bytes(frame[:WAKE_HANDOFF_PREFIX_BYTES], "big")
    body = frame[WAKE_HANDOFF_PREFIX_BYTES:]
    payload = decode_wake_handoff_frame(frame)
    assert declared == len(body)
    assert body == canonical_mapping_bytes(payload.model_dump(mode="python"))
    assert payload == WakeHandoffPayload(
        version=1,
        capture_scope="post_wake_only",
        turn_id=TURN_ID,
        handoff_generation=7,
        wav_b64=base64.b64encode(wav).decode("ascii"),
    )
    assert payload.wav_bytes() == wav
    assert decode_post_wake_pcm16_mono_wav(payload.wav_bytes()) == PCM


@pytest.mark.parametrize("generation", (0, JCS_MAX_SAFE_INTEGER))
def test_wake_handoff_frame_accepts_nonnegative_json_safe_generation(
    generation: int,
) -> None:
    frame = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=generation,
        wav_bytes=encode_post_wake_pcm16_mono_wav(PCM),
    )

    payload = decode_wake_handoff_frame(frame)

    assert payload.handoff_generation == generation


@pytest.mark.parametrize(
    "frame",
    (
        b"",
        b"\x00\x00\x00\x01",
        _frame(_body())[:-1],
        (MAX_WAKE_HANDOFF_BODY_BYTES + 1).to_bytes(WAKE_HANDOFF_PREFIX_BYTES, "big") + b"{}",
    ),
)
def test_wake_handoff_frame_rejects_truncated_and_oversize_inputs(frame: bytes) -> None:
    with pytest.raises(WakeHandoffContractError, match="^wake-handoff-contract-rejected$"):
        decode_wake_handoff_frame(frame)


def test_wake_handoff_frame_rejects_duplicate_and_noncanonical_json() -> None:
    wav_b64 = base64.b64encode(encode_post_wake_pcm16_mono_wav(PCM)).decode("ascii")
    duplicate = (
        b'{"capture_scope":"post_wake_only","handoff_generation":7,'
        + f'"turn_id":"{TURN_ID}","turn_id":"{TURN_ID}",'.encode("ascii")
        + b'"version":1,'
        + f'"wav_b64":"{wav_b64}"'.encode("ascii")
        + b"}"
    )
    noncanonical = (
        b'{"version":1,"turn_id":"'
        + str(TURN_ID).encode("ascii")
        + b'","handoff_generation":7,"capture_scope":"post_wake_only","wav_b64":"'
        + wav_b64.encode("ascii")
        + b'"}'
    )

    for body in (duplicate, noncanonical):
        with pytest.raises(WakeHandoffContractError, match="^wake-handoff-contract-rejected$"):
            decode_wake_handoff_frame(_frame(body))


@pytest.mark.parametrize(
    "body",
    (
        _body(turn_id="not-a-uuid"),
        _body(generation=-1),
        _body(wav_b64=base64.b64encode(b"not-a-wav").decode("ascii")),
        _body(
            wav_b64=base64.b64encode(encode_post_wake_pcm16_mono_wav(PCM)).decode("ascii") + "\n",
        ),
        _body(capture_scope="pre_and_post_wake"),
    ),
)
def test_wake_handoff_payload_rejects_uuid_generation_base64_wav_and_prewake_claims(
    body: bytes,
) -> None:
    with pytest.raises(WakeHandoffContractError, match="^wake-handoff-contract-rejected$"):
        decode_wake_handoff_frame(_frame(body))


def test_wake_handoff_errors_are_content_free_for_private_payloads() -> None:
    private_audio = b"private-" + b"family-audio"
    private_b64 = base64.b64encode(private_audio).decode("ascii")
    body = _body(wav_b64=private_b64)

    with pytest.raises(WakeHandoffContractError) as error:
        decode_wake_handoff_frame(_frame(body))

    assert str(error.value) == "wake-handoff-contract-rejected"
    assert error.value.__cause__ is None
    rendered = "".join(
        traceback.format_exception(error.type, error.value, error.value.__traceback__),
    )
    assert private_b64 not in rendered
    assert "private-family-audio" not in repr(error.value)
    assert "private-family-audio" not in rendered


@pytest.mark.parametrize("helper", ("encode", "decode", "validate"))
def test_public_wav_helpers_suppress_private_wave_causes(
    helper: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wav = encode_post_wake_pcm16_mono_wav(PCM)

    def raise_private_wave_error(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise wave.Error("private-wave-detail")

    monkeypatch.setattr("tuntun_contracts.poc.wake_handoff.wave.open", raise_private_wave_error)
    operations: dict[str, Callable[[], object]] = {
        "encode": lambda: encode_post_wake_pcm16_mono_wav(PCM),
        "decode": lambda: decode_post_wake_pcm16_mono_wav(wav),
        "validate": lambda: validate_post_wake_wav(wav),
    }

    with pytest.raises(ValueError) as error:
        operations[helper]()

    assert str(error.value) == "invalid post-wake wav"
    assert error.value.__cause__ is None
    rendered = "".join(
        traceback.format_exception(error.type, error.value, error.value.__traceback__),
    )
    assert "private-wave-detail" not in repr(error.value)
    assert "private-wave-detail" not in rendered


def test_wake_handoff_contract_does_not_import_core_or_edge() -> None:
    path = Path("packages/contracts/src/tuntun_contracts/poc/wake_handoff.py")
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imported: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")

    assert [name for name in imported if name.startswith(("tuntun_core", "tuntun_edge"))] == []
