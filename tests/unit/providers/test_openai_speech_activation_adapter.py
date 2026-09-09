from __future__ import annotations

import base64
import hashlib
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

import pytest
from tuntun_core.adapters.openai.activation_commissioning import (
    OpenAIProductionSpeechActivationClient,
)
from tuntun_core.services.providers.openai_speech_activation_commissioning import (
    OpenAIProviderProbeCapture,
    OpenAISpeechActivationGovernanceReceipt,
    OpenAISpeechActivationPolicySnapshot,
    OpenAISpeechActivationProviderResponse,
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

    async def iter_bytes(self, *, chunk_size: int | None = None) -> AsyncIterator[bytes]:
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


class _DenyingGateway:
    async def run_probe(
        self,
        *,
        policy: OpenAISpeechActivationPolicySnapshot,
        purpose: Literal["cloud_stt", "cloud_tts"],
        model: Literal["gpt-transcribe", "tts-1"],
        request_capture: bytes,
        input_bytes: int,
        input_units: int,
        usage_ceiling_units: int,
        invoke: Callable[[], Awaitable[OpenAISpeechActivationProviderResponse]],
    ) -> OpenAIProviderProbeCapture:
        del (
            policy,
            purpose,
            model,
            request_capture,
            input_bytes,
            input_units,
            usage_ceiling_units,
            invoke,
        )
        raise PermissionError("governance denied before network")


class _RecordingGateway:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def run_probe(
        self,
        *,
        policy: OpenAISpeechActivationPolicySnapshot,
        purpose: Literal["cloud_stt", "cloud_tts"],
        model: Literal["gpt-transcribe", "tts-1"],
        request_capture: bytes,
        input_bytes: int,
        input_units: int,
        usage_ceiling_units: int,
        invoke: Callable[[], Awaitable[OpenAISpeechActivationProviderResponse]],
    ) -> OpenAIProviderProbeCapture:
        del model, input_bytes, usage_ceiling_units
        self.calls.append({"purpose": purpose})
        response = await invoke()
        is_tts = purpose == "cloud_tts"
        billable_units = input_units if is_tts else response.reported_usage_units
        if type(billable_units) is not int:
            raise TypeError("billable units required")
        receipt = OpenAISpeechActivationGovernanceReceipt(
            purpose="cloud_tts" if is_tts else "cloud_stt",
            provider="openai",
            model="tts-1" if is_tts else "gpt-transcribe",
            route_authorization_id=UUID(int=101 if is_tts else 201),
            budget_reservation_id=UUID(int=102 if is_tts else 202),
            attempt_id=UUID(int=103 if is_tts else 203),
            provider_call_id=UUID(int=104 if is_tts else 204),
            provider_usage_receipt_id=UUID(int=105 if is_tts else 205),
            policy_commitment_sha256=policy.commitment_sha256(),
            request_capture_sha256_b64=_sha256_b64(request_capture),
            response_capture_sha256_b64=_sha256_b64(response.response_body),
            provider_request_id=response.provider_request_id,
            accounting_basis="request_bound_exact" if is_tts else "provider_reported_exact",
            input_bytes=len(request_capture),
            input_units=input_units,
            billable_units=billable_units,
            issued_at=datetime(2026, 9, 9, 9, tzinfo=UTC),
            finished_at=datetime(2026, 9, 9, 9, tzinfo=UTC),
            expires_at=datetime(2026, 9, 9, 9, 5, tzinfo=UTC),
        )
        return OpenAIProviderProbeCapture(
            provider_request_id=response.provider_request_id,
            request_body=request_capture,
            response_body=response.response_body,
            governance_receipt=receipt,
        )


def _snapshot() -> OpenAISpeechActivationPolicySnapshot:
    return OpenAISpeechActivationPolicySnapshot(
        provider="openai",
        endpoint="https://api.openai.com/v1",
        region="global",
        review_version=7,
        project_id_commitment_sha256="a" * 64,
        provider_review_canonical_sha256="b" * 64,
        provider_review_source_sha256="c" * 64,
        provider_review_expires_at=datetime(2026, 9, 10, 9, tzinfo=UTC),
        hard_limit_settings_commitment_sha256="d" * 64,
        hard_limit_dashboard_evidence_sha256="e" * 64,
        hard_limit_threshold_micros_usd=100_000_000,
        hard_limit_currency="USD",
        hard_limit_interval="provider_month",
        hard_limit_enforcement_status="enforcing",
        runtime_credential_kind="project_service_account",
        runtime_admin_key_present=False,
        stt_model="gpt-transcribe",
        tts_model="tts-1",
    )


@pytest.mark.asyncio
async def test_openai_activation_adapter_routes_tts_through_governance_before_sdk_call() -> None:
    client = _OpenAIClient(
        tts_body=b"\x01\x00" * 12,
        stt_body=b'{"text":"ok","usage":{"seconds":1,"type":"duration"}}',
    )
    adapter = OpenAIProductionSpeechActivationClient(client, gateway=_DenyingGateway())

    with pytest.raises(PermissionError, match="governance denied before network"):
        await adapter.collect_tts_activation_evidence(_snapshot())

    assert client.speech_endpoint.calls == []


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
    gateway = _RecordingGateway()
    adapter = OpenAIProductionSpeechActivationClient(client, gateway=gateway)

    tts_capture = await adapter.collect_tts_activation_evidence(_snapshot())
    stt_capture = await adapter.collect_stt_activation_evidence(_snapshot())
    await adapter.aclose()

    assert client.close_calls == 1
    assert tts_capture.provider_request_id == "req_tts_activation"
    assert stt_capture.provider_request_id == "req_stt_activation"
    assert len(client.speech_endpoint.calls) == 1
    assert len(client.transcriptions_endpoint.calls) == 1
    assert [call["purpose"] for call in gateway.calls] == ["cloud_tts", "cloud_stt"]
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
    adapter = OpenAIProductionSpeechActivationClient(client, gateway=_RecordingGateway())

    with pytest.raises(ValueError, match="openai activation tts pcm source invalid"):
        await adapter.collect_stt_activation_evidence(_snapshot())

    assert client.transcriptions_endpoint.calls == []


def _sha256_b64(value: bytes) -> str:
    return base64.b64encode(hashlib.sha256(value).digest()).decode("ascii")
