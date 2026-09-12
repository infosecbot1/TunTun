"""Length-prefixed post-wake audio handoff for the local Reachy POC."""

from __future__ import annotations

import base64
import binascii
import io
import json
import wave
from struct import Struct
from typing import Annotated, Any, Final, Literal, NoReturn, Self
from uuid import UUID

from pydantic import Field, ValidationError, field_validator, model_validator

from tuntun_contracts.base import (
    JCS_MAX_SAFE_INTEGER,
    ContractModel,
    canonical_bytes,
)
from tuntun_contracts.poc.framing import (
    MAX_DIRECTION_BYTES,
    MAX_MEDIA_SAMPLES,
    TRANSPORT_AUDIO_FORMAT,
)
from tuntun_contracts.speech import PCM16_MONO_WAV_HEADER_BYTES

WAKE_HANDOFF_VERSION: Final = 1
WAKE_HANDOFF_PREFIX = Struct(">I")
WAKE_HANDOFF_PREFIX_BYTES: Final = WAKE_HANDOFF_PREFIX.size
MAX_WAKE_HANDOFF_GENERATION: Final = JCS_MAX_SAFE_INTEGER
MAX_POST_WAKE_WAV_BYTES: Final = MAX_DIRECTION_BYTES + PCM16_MONO_WAV_HEADER_BYTES
MAX_WAKE_HANDOFF_BODY_BYTES: Final = 12 * 1024 * 1024
MAX_WAKE_HANDOFF_WAV_B64_BYTES: Final = 4 * ((MAX_POST_WAKE_WAV_BYTES + 2) // 3)


class WakeHandoffContractError(ValueError):
    """Content-free wake handoff parse or validation rejection."""

    def __init__(self) -> None:
        super().__init__("wake-handoff-contract-rejected")

    def __repr__(self) -> str:
        return "WakeHandoffContractError()"


class _DuplicateJSONKeyError(ValueError):
    pass


class WakeHandoffPayload(ContractModel):
    version: Literal[1]
    capture_scope: Literal["post_wake_only"]
    turn_id: UUID
    handoff_generation: Annotated[int, Field(ge=0, le=MAX_WAKE_HANDOFF_GENERATION)]
    wav_b64: Annotated[
        str,
        Field(min_length=4, max_length=MAX_WAKE_HANDOFF_WAV_B64_BYTES, repr=False),
    ]

    @field_validator("wav_b64")
    @classmethod
    def canonical_post_wake_wav_base64(cls, value: str) -> str:
        wav_bytes = _decode_canonical_base64(value)
        validate_post_wake_wav(wav_bytes)
        return value

    @model_validator(mode="after")
    def exact_version_and_scope(self) -> Self:
        if self.version != WAKE_HANDOFF_VERSION or self.capture_scope != "post_wake_only":
            raise ValueError("wake handoff version or capture scope mismatch")
        return self

    def wav_bytes(self) -> bytes:
        wav_bytes = _decode_canonical_base64(self.wav_b64)
        return validate_post_wake_wav(wav_bytes)


def encode_post_wake_pcm16_mono_wav(pcm: bytes) -> bytes:
    checked = _require_post_wake_pcm(pcm)
    destination = io.BytesIO()
    try:
        with wave.open(destination, "wb") as wav_file:
            wav_file.setnchannels(TRANSPORT_AUDIO_FORMAT.channels)
            wav_file.setsampwidth(2)
            wav_file.setframerate(TRANSPORT_AUDIO_FORMAT.sample_rate_hz)
            wav_file.writeframes(checked)
    except (EOFError, OSError, TypeError, ValueError, wave.Error):
        raise ValueError("invalid post-wake wav") from None
    return destination.getvalue()


def validate_post_wake_wav(wav_bytes: bytes) -> bytes:
    try:
        decode_post_wake_pcm16_mono_wav(wav_bytes)
        return wav_bytes
    except (TypeError, ValueError):
        raise ValueError("invalid post-wake wav") from None


def decode_post_wake_pcm16_mono_wav(wav_bytes: bytes) -> bytes:
    if (
        type(wav_bytes) is not bytes
        or len(wav_bytes) <= PCM16_MONO_WAV_HEADER_BYTES
        or len(wav_bytes) > MAX_POST_WAKE_WAV_BYTES
    ):
        raise ValueError("invalid post-wake wav")
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wav_file:
            if (
                wav_file.getnchannels() != TRANSPORT_AUDIO_FORMAT.channels
                or wav_file.getsampwidth() != 2
                or wav_file.getframerate() != TRANSPORT_AUDIO_FORMAT.sample_rate_hz
            ):
                raise ValueError("invalid post-wake wav")
            pcm = wav_file.readframes(wav_file.getnframes())
    except (EOFError, OSError, TypeError, ValueError, wave.Error):
        raise ValueError("invalid post-wake wav") from None
    _require_post_wake_pcm(pcm)
    if wav_bytes != encode_post_wake_pcm16_mono_wav(pcm):
        raise ValueError("invalid post-wake wav")
    return pcm


def encode_wake_handoff_frame(
    *,
    turn_id: UUID,
    handoff_generation: int,
    wav_bytes: bytes,
) -> bytes:
    try:
        payload = WakeHandoffPayload(
            version=WAKE_HANDOFF_VERSION,
            capture_scope="post_wake_only",
            turn_id=turn_id,
            handoff_generation=handoff_generation,
            wav_b64=base64.b64encode(validate_post_wake_wav(wav_bytes)).decode("ascii"),
        )
        body = canonical_bytes(payload)
    except (TypeError, ValueError, ValidationError):
        raise WakeHandoffContractError() from None
    if not 1 <= len(body) <= MAX_WAKE_HANDOFF_BODY_BYTES:
        raise WakeHandoffContractError()
    return WAKE_HANDOFF_PREFIX.pack(len(body)) + body


def decode_wake_handoff_frame(
    frame: bytes,
    *,
    max_body_bytes: int = MAX_WAKE_HANDOFF_BODY_BYTES,
) -> WakeHandoffPayload:
    if (
        type(frame) is not bytes
        or type(max_body_bytes) is not int
        or not 1 <= max_body_bytes <= MAX_WAKE_HANDOFF_BODY_BYTES
        or len(frame) <= WAKE_HANDOFF_PREFIX_BYTES
    ):
        raise WakeHandoffContractError()
    try:
        (declared_length,) = WAKE_HANDOFF_PREFIX.unpack(frame[:WAKE_HANDOFF_PREFIX_BYTES])
        body = frame[WAKE_HANDOFF_PREFIX_BYTES:]
        if not 1 <= declared_length <= max_body_bytes or declared_length != len(body):
            raise WakeHandoffContractError()
        _reject_duplicate_json_keys(body)
        payload = WakeHandoffPayload.model_validate_json(body, strict=True)
        if canonical_bytes(payload) != body:
            raise WakeHandoffContractError()
        return payload
    except WakeHandoffContractError:
        raise
    except (TypeError, ValueError, ValidationError, RecursionError):
        raise WakeHandoffContractError() from None


def _require_post_wake_pcm(pcm: bytes) -> bytes:
    if (
        type(pcm) is not bytes
        or not pcm
        or len(pcm) > MAX_DIRECTION_BYTES
        or len(pcm) % 2 != 0
        or len(pcm) // 2 > MAX_MEDIA_SAMPLES
    ):
        raise ValueError("invalid post-wake pcm")
    return pcm


def _decode_canonical_base64(value: str) -> bytes:
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError("invalid canonical wake handoff base64") from error
    if not decoded or base64.b64encode(decoded).decode("ascii") != value:
        raise ValueError("invalid canonical wake handoff base64")
    return decoded


def _reject_duplicate_json_keys(raw: bytes) -> None:
    try:
        text = raw.decode("utf-8", errors="strict")
        value = json.loads(
            text,
            object_pairs_hook=_unique_json_object,
            parse_int=_bounded_json_int,
            parse_float=_reject_json_number,
            parse_constant=_reject_json_number,
        )
    except (UnicodeError, json.JSONDecodeError, _DuplicateJSONKeyError) as error:
        raise ValueError("invalid wake handoff JSON") from error
    if type(value) is not dict:
        raise ValueError("invalid wake handoff JSON")


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateJSONKeyError
        result[key] = value
    return result


def _bounded_json_int(value: str) -> int:
    if len(value.removeprefix("-")) > 16:
        raise _DuplicateJSONKeyError
    parsed = int(value)
    if not -JCS_MAX_SAFE_INTEGER <= parsed <= JCS_MAX_SAFE_INTEGER:
        raise _DuplicateJSONKeyError
    return parsed


def _reject_json_number(value: str) -> NoReturn:
    raise _DuplicateJSONKeyError(value)
