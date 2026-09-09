from __future__ import annotations

import base64
import hashlib
from typing import Any

import pytest
from tuntun_core.adapters.openai.activation_commissioning import (
    OpenAIProductionSpeechActivationClient,
)


class _StreamingResponse:
    def __init__(self, body: bytes, *, request_id: str) -> None:
        self._body = body
        self.request_id = request_id
        self.headers = {"content-length": str(len(body))}

    async def __aenter__(self) -> _StreamingResponse:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def iter_bytes(self, *, chunk_size: int | None = None):
        del chunk_size
        yield self._body


class _Endpoint:
    def __init__(self, response: _StreamingResponse) -> None:
        self._response = response
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> _StreamingResponse:
        self.calls.append(kwargs)
        return self._response


class _WithStreamingResponse:
    def __init__(self, endpoint: _Endpoint) -> None:
        self.create = endpoint.create


class _Speech:
    def __init__(self, endpoint: _Endpoint) -> None:
        self.with_streaming_response = _WithStreamingResponse(endpoint)


class _Transcriptions:
    def __init__(self, endpoint: _Endpoint) -> None:
        self.with_streaming_response = _WithStreamingResponse(endpoint)


class _Audio:
    def __init__(self, *, speech: _Endpoint, transcriptions: _Endpoint) -> None:
        self.speech = _Speech(speech)
        self.transcriptions = _Transcriptions(transcriptions)


class _OpenAIClient:
    def __init__(self, *, tts_body: bytes, stt_body: bytes) -> None:
        self.speech_endpoint = _Endpoint(
            _StreamingResponse(tts_body, request_id="req_tts_activation"),
        )
        self.transcriptions_endpoint = _Endpoint(
            _StreamingResponse(stt_body, request_id="req_stt_activation"),
        )
        self.audio = _Audio(
            speech=self.speech_endpoint,
            transcriptions=self.transcriptions_endpoint,
        )
        self.close_calls = 0

    def close(self) -> None:
        self.close_calls += 1


@pytest.mark.asyncio
async def test_openai_activation_adapter_uses_tts_pcm_as_stt_wav_source() -> None:
    tts_pcm = b"".join(
        sample.to_bytes(2, "little", signed=True)
        for sample in range(-300, 300)
    )
    stt_json = (
        b'{"text":"Tuntun activation probe.",'
        b'"usage":{"seconds":1,"type":"duration"}}'
    )
    raw_private_pcm_marker = b"\xd4\xfe\xd5\xfe\xd6\xfe"
    client = _OpenAIClient(tts_body=tts_pcm + raw_private_pcm_marker, stt_body=stt_json)
    adapter = OpenAIProductionSpeechActivationClient(client)

    tts_capture = await adapter.collect_tts_activation_evidence()
    stt_capture = await adapter.collect_stt_activation_evidence()
    await adapter.aclose()

    assert client.close_calls == 1
    assert tts_capture.provider_request_id == "req_tts_activation"
    assert stt_capture.provider_request_id == "req_stt_activation"
    assert len(client.speech_endpoint.calls) == 1
    assert len(client.transcriptions_endpoint.calls) == 1
    stt_call = client.transcriptions_endpoint.calls[0]
    assert stt_call["model"] == "gpt-transcribe"
    assert stt_call["languages"] == ["en", "hi"]
    assert stt_call["response_format"] == "json"
    file_name, file_body, content_type = stt_call["file"]
    wav_bytes = file_body.getvalue()
    assert file_name == "turn.wav"
    assert content_type == "audio/wav"
    assert wav_bytes.startswith(b"RIFF")
    assert _sha256_b64(wav_bytes).encode("ascii") in stt_capture.request_body
    assert _sha256_b64(tts_pcm + raw_private_pcm_marker).encode("ascii") in stt_capture.request_body
    assert raw_private_pcm_marker not in stt_capture.request_body


@pytest.mark.asyncio
async def test_openai_activation_adapter_requires_tts_before_stt() -> None:
    client = _OpenAIClient(
        tts_body=b"\x00\x00" * 12,
        stt_body=b'{"text":"ok","usage":{"seconds":1,"type":"duration"}}',
    )
    adapter = OpenAIProductionSpeechActivationClient(client)

    with pytest.raises(ValueError, match="openai activation tts pcm source invalid"):
        await adapter.collect_stt_activation_evidence()

    assert client.transcriptions_endpoint.calls == []


def _sha256_b64(value: bytes) -> str:
    return base64.b64encode(hashlib.sha256(value).digest()).decode("ascii")
