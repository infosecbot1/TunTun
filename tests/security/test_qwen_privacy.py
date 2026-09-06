from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import (
    ProviderName,
    RouteAuthorization,
    SanitizedProviderMessage,
    SanitizedProviderRequest,
)
from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
from tuntun_core.adapters.qwen.client import (
    MAX_QWEN_RESPONSE_BYTES,
    BoundedQwenHttpTransport,
    KeychainQwenCredentialProvider,
    QwenClient,
    build_qwen_transport,
)
from tuntun_core.services.providers.gateway import ProviderUsageObservation
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.qwen_activation import VerifiedQwenActivationMaterial
from tuntun_core.services.providers.reasoning_wire import build_qwen_reasoning_wire_request

_ROOT = b"q" * 32
_KEY_ID = "route-hmac-v1"
_NOW = datetime(2026, 9, 5, 4, 0, tzinfo=UTC)


class Clock:
    def now(self) -> datetime:
        return _NOW


def _commitment(label: str) -> Commitment:
    return commit_private(_ROOT, _KEY_ID, label, canonical_mapping_bytes({"label": label}))


def _assistant_json(text: str = "fallback") -> str:
    return AssistantTurn(
        answer_text=text,
        answer_language="en",
        memory_proposals=(),
        action_proposals=(),
        uncertainty_micros=100_000,
    ).model_dump_json()


def _wire_response() -> dict[str, object]:
    return {
        "id": "chatcmpl_qwen_test_1",
        "object": "chat.completion",
        "created": 1_809_000_000,
        "model": "qwen3.7-plus-2026-05-26",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": _assistant_json(),
                    "tool_calls": None,
                    "function_call": None,
                    "audio": None,
                    "refusal": None,
                },
                "finish_reason": "stop",
                "logprobs": None,
            }
        ],
        "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
        "system_fingerprint": "",
    }


@dataclass
class FakeVerifiedMaterial:
    authority: object
    price_schedule: tuple[object, ...]
    fx: object


@pytest.fixture
def verified_qwen_material() -> VerifiedQwenActivationMaterial:
    authority = SimpleNamespace(
        model="qwen3.7-plus",
        resolved_model_snapshot="qwen3.7-plus-2026-05-26",
        base_url="https://llm-owner.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
    )
    return VerifiedQwenActivationMaterial._from_verified(
        authority=authority,
        price_schedule=(),
        fx=SimpleNamespace(micros_sgd_per_usd=1_500_000),
    )


def _qwen_request_with_messages(
    messages: tuple[SanitizedProviderMessage, ...],
    *,
    allow_forbidden_memory_route_commitment: bool = False,
) -> SanitizedProviderRequest:
    if allow_forbidden_memory_route_commitment:
        body = canonical_mapping_bytes(
            {
                "max_tokens": 256,
                "messages": [message.model_dump(mode="json") for message in messages],
                "model": "qwen3.7-plus",
                "response_format": {"type": "json_object"},
                "stream": False,
            }
        )
    else:
        _, body = build_qwen_reasoning_wire_request(
            model="qwen3.7-plus",
            messages=messages,
            allowed_tools=(),
            max_output_tokens=256,
            store=False,
        )
    request_id = uuid4()
    attempt_id = uuid4()
    route = RouteAuthorization(
        authorization_id=uuid4(),
        request_id=request_id,
        attempt_id=attempt_id,
        purpose="cloud_reasoning",
        household_id=uuid4(),
        subject_id=uuid4(),
        session_id=uuid4(),
        turn_id=uuid4(),
        provider="qwen",
        model="qwen3.7-plus",
        request_commitment=commit_private(_ROOT, _KEY_ID, "provider.request.cloud_reasoning", body),
        max_input_bytes=len(body),
        max_input_units=sum(len(message.content.encode("utf-8")) for message in messages),
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(uuid4(),),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        expires_at=_NOW + timedelta(seconds=30),
        sanitized_input_commitment=_commitment("shared-sanitized-input"),
        qwen_fallback_claim_id=uuid4(),
    )
    return SanitizedProviderRequest(
        request_id=request_id,
        provider=ProviderName.QWEN,
        model="qwen3.7-plus",
        messages=messages,
        allowed_tools=(),
        max_output_tokens=256,
        redaction_receipt_id=uuid4(),
        route=route,
        timeout_ms=30_000,
    )


@pytest.fixture
def qwen_request() -> SanitizedProviderRequest:
    return _qwen_request_with_messages(
        (
            SanitizedProviderMessage(role="system", content="Answer as JSON."),
            SanitizedProviderMessage(role="user", content="Synthetic public question."),
        )
    )


class FakeTransport:
    def __init__(self, response: dict[str, object] | None = None) -> None:
        self.calls: list[dict[str, object]] = []
        self.response = _wire_response() if response is None else response
        self.max_retries = 0
        self.follow_redirects = False
        self.trust_env = False

    async def create_chat_completion(self, payload: dict[str, object], *, timeout: float) -> object:
        self.calls.append({"payload": payload, "timeout": timeout})
        return copy.deepcopy(self.response)


class ClosableFakeTransport(FakeTransport):
    def __init__(self, response: dict[str, object] | None = None) -> None:
        super().__init__(response)
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True


class RejectingGateway:
    def __init__(self) -> None:
        self.network_calls = 0
        self.persisted_usage_receipts = 0

    async def send(self, route, consumption, redaction_receipt_id, invoke, observe):
        del route, consumption, redaction_receipt_id, invoke, observe
        raise PermissionError("route_not_consumed")


class PersistingGateway:
    def __init__(self) -> None:
        self.network_calls = 0
        self.persisted_usage_receipts = 0
        self.observations: list[ProviderUsageObservation] = []
        self.receipt_id = UUID("00000000-0000-0000-0000-000000000701")

    async def send(self, route, consumption, redaction_receipt_id, invoke, observe):
        del route, consumption, redaction_receipt_id
        self.network_calls += 1
        value = await invoke()
        observation = await observe(value)
        self.observations.append(observation)
        self.persisted_usage_receipts += 1
        return SimpleNamespace(value=value, provider_usage_receipt_id=self.receipt_id)


@pytest.mark.asyncio
async def test_adapter_rejects_internal_or_raw_fields(verified_qwen_material) -> None:
    client = QwenClient(FakeTransport(), RejectingGateway(), _ROOT, Clock(), verified_qwen_material)
    assert client.gateway_boundary == "ProviderGateway"
    with pytest.raises(TypeError, match="SanitizedProviderRequest"):
        await client.complete({"raw_audio": b"voice"})  # type: ignore[arg-type]


def test_qwen_transport_builder_requires_keychain_credential_provider(
    verified_qwen_material,
) -> None:
    with pytest.raises(TypeError, match="QwenCredentialProvider"):
        build_qwen_transport("sk-raw-source-value", verified_qwen_material)  # type: ignore[arg-type]

    secrets = InMemorySecretProvider()
    service, account = SECRET_IDS["qwen"]
    secrets.set(service, account, b"sk-fixture-owner-workspace")
    provider = KeychainQwenCredentialProvider(secrets)

    assert provider.require_api_key(verified_qwen_material) == "sk-fixture-owner-workspace"


@pytest.mark.asyncio
async def test_qwen_client_close_releases_owned_transport(verified_qwen_material) -> None:
    transport = ClosableFakeTransport()
    client = QwenClient(transport, RejectingGateway(), _ROOT, Clock(), verified_qwen_material)

    await client.aclose()

    assert transport.closed is True


@pytest.mark.asyncio
async def test_gateway_rejection_prevents_every_qwen_sdk_send(
    qwen_request: SanitizedProviderRequest,
    verified_qwen_material,
) -> None:
    transport = FakeTransport()
    client = QwenClient(transport, RejectingGateway(), _ROOT, Clock(), verified_qwen_material)
    with pytest.raises(PermissionError, match="route_not_consumed"):
        await client.complete(qwen_request)
    assert transport.calls == []


@pytest.mark.asyncio
async def test_qwen_adapter_rejects_memory_data_even_with_valid_qwen_route(
    verified_qwen_material,
) -> None:
    request = _qwen_request_with_messages(
        (
            SanitizedProviderMessage(role="system", content="Answer as JSON."),
            SanitizedProviderMessage(role="memory_data", content="Synthetic private preference."),
            SanitizedProviderMessage(role="user", content="Synthetic public question."),
        ),
        allow_forbidden_memory_route_commitment=True,
    )
    transport = FakeTransport()
    gateway = PersistingGateway()
    client = QwenClient(transport, gateway, _ROOT, Clock(), verified_qwen_material)

    with pytest.raises(PermissionError, match="qwen_memory_data_forbidden"):
        await client.complete(request)

    assert gateway.network_calls == 0
    assert transport.calls == []


@pytest.mark.asyncio
async def test_qwen_returns_only_gateway_persisted_usage_receipt(
    qwen_request: SanitizedProviderRequest,
    verified_qwen_material,
) -> None:
    gateway = PersistingGateway()
    client = QwenClient(FakeTransport(), gateway, _ROOT, Clock(), verified_qwen_material)

    response = await client.complete(qwen_request)

    assert response.provider_usage_receipt_id == gateway.receipt_id
    assert response.request_id == qwen_request.request_id
    assert json.loads(response.text)["answer_text"] == "fallback"
    assert len(gateway.observations) == 1
    assert gateway.observations[0].reported_usage == LlmUsageUnits(
        category="llm",
        input_tokens=7,
        output_tokens=3,
    )
    assert tuple(response.model_dump()) == (
        "request_id",
        "text",
        "language",
        "provider_usage_receipt_id",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutation",
    (
        "zero_choices",
        "two_choices",
        "missing_message",
        "wrong_role",
        "null_content",
        "empty_content",
        "oversized_content",
        "tool_calls",
        "function_call",
        "audio",
        "refusal",
        "wrong_finish_reason",
        "wrong_model",
        "malformed_json",
        "extra_json_key",
        "duplicate_json_key",
        "overdeep_json",
        "flat_json_overflow",
        "huge_positive_exponent",
        "huge_negative_exponent",
        "memory_proposal",
        "action_proposal",
    ),
)
async def test_malformed_qwen_response_is_closed_after_usage_is_persisted(
    qwen_request: SanitizedProviderRequest,
    verified_qwen_material,
    mutation: str,
) -> None:
    response = _wire_response()
    if mutation == "zero_choices":
        response["choices"] = []
    elif mutation == "two_choices":
        response["choices"] = [response["choices"][0], response["choices"][0]]  # type: ignore[index]
    elif mutation == "missing_message":
        response["choices"][0].pop("message")  # type: ignore[index,union-attr]
    elif mutation == "wrong_role":
        response["choices"][0]["message"]["role"] = "tool"  # type: ignore[index]
    elif mutation == "null_content":
        response["choices"][0]["message"]["content"] = None  # type: ignore[index]
    elif mutation == "empty_content":
        response["choices"][0]["message"]["content"] = ""  # type: ignore[index]
    elif mutation == "oversized_content":
        response["choices"][0]["message"]["content"] = "x" * 32_001  # type: ignore[index]
    elif mutation in {"tool_calls", "function_call", "audio", "refusal"}:
        response["choices"][0]["message"][mutation] = {"unsafe": True}  # type: ignore[index]
    elif mutation == "wrong_finish_reason":
        response["choices"][0]["finish_reason"] = "length"  # type: ignore[index]
    elif mutation == "wrong_model":
        response["model"] = "qwen3.7-max"
    elif mutation == "malformed_json":
        response["choices"][0]["message"]["content"] = "{"  # type: ignore[index]
    elif mutation == "extra_json_key":
        response["choices"][0]["message"]["content"] = (  # type: ignore[index]
            _assistant_json()[:-1] + ',"extra":true}'
        )
    elif mutation == "duplicate_json_key":
        response["choices"][0]["message"]["content"] = (  # type: ignore[index]
            '{"answer_text":"one","answer_text":"two","answer_language":"en",'
            '"memory_proposals":[],"action_proposals":[],"uncertainty_micros":0}'
        )
    elif mutation == "overdeep_json":
        response["choices"][0]["message"]["content"] = "[" * 33 + "0" + "]" * 33  # type: ignore[index]
    elif mutation == "flat_json_overflow":
        response["choices"][0]["message"]["content"] = (
            "[" + ",".join("0" for _ in range(16_385)) + "]"
        )  # type: ignore[index]
    elif mutation == "huge_positive_exponent":
        response["choices"][0]["message"]["content"] = (  # type: ignore[index]
            '{"answer_text":1e309,"answer_language":"en","memory_proposals":[],'
            '"action_proposals":[],"uncertainty_micros":0}'
        )
    elif mutation == "huge_negative_exponent":
        response["choices"][0]["message"]["content"] = (  # type: ignore[index]
            '{"answer_text":1e-9999,"answer_language":"en","memory_proposals":[],'
            '"action_proposals":[],"uncertainty_micros":0}'
        )
    elif mutation == "memory_proposal":
        response["choices"][0]["message"]["content"] = json.dumps(  # type: ignore[index]
            {
                "answer_text": "fallback",
                "answer_language": "en",
                "memory_proposals": [
                    {
                        "kind": "remember_preference",
                        "subject_ref": "subject:owner",
                        "category": "likes",
                        "key": "fruit",
                        "value": "mango",
                        "confidence_micros": 900_000,
                        "reason": "user said so",
                    }
                ],
                "action_proposals": [],
                "uncertainty_micros": 100_000,
            }
        )
    elif mutation == "action_proposal":
        response["choices"][0]["message"]["content"] = json.dumps(  # type: ignore[index]
            {
                "answer_text": "fallback",
                "answer_language": "en",
                "memory_proposals": [],
                "action_proposals": [
                    {
                        "kind": "timer_create",
                        "duration_seconds": 60,
                        "label": "tea",
                        "confidence_micros": 900_000,
                        "reason": "user asked",
                    }
                ],
                "uncertainty_micros": 100_000,
            }
        )

    gateway = PersistingGateway()
    client = QwenClient(FakeTransport(response), gateway, _ROOT, Clock(), verified_qwen_material)

    with pytest.raises(PermissionError, match="qwen_provider_response_invalid"):
        await client.complete(qwen_request)

    assert gateway.network_calls == 1
    assert gateway.persisted_usage_receipts == 1
    assert len(gateway.observations) == 1


@pytest.mark.asyncio
async def test_owned_qwen_http_transport_rejects_declared_oversize_before_read() -> None:
    read_started = False

    class FailIfRead(httpx.AsyncByteStream):
        async def __aiter__(self):
            nonlocal read_started
            read_started = True
            yield b"{}"

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-length": str(MAX_QWEN_RESPONSE_BYTES + 1)},
            stream=FailIfRead(),
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="https://llm-owner.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1/",
        follow_redirects=False,
        trust_env=False,
    ) as http_client:
        transport = BoundedQwenHttpTransport(http_client)
        with pytest.raises(PermissionError, match="qwen_provider_response_too_large"):
            await transport.create_chat_completion(
                {
                    "messages": [{"role": "user", "content": "hello"}],
                    "model": "qwen3.7-plus",
                    "max_tokens": 16,
                    "response_format": {"type": "json_object"},
                    "stream": False,
                },
                timeout=1.0,
            )

    assert read_started is False


@pytest.mark.asyncio
async def test_owned_qwen_http_transport_caps_chunked_body_buffer_at_max_plus_one() -> None:
    chunk = b"x" * 4_096

    class OversizedChunkedBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            for _ in range((MAX_QWEN_RESPONSE_BYTES // len(chunk)) + 2):
                yield chunk

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, stream=OversizedChunkedBody())

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="https://llm-owner.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1/",
        follow_redirects=False,
        trust_env=False,
    ) as http_client:
        transport = BoundedQwenHttpTransport(http_client)
        with pytest.raises(PermissionError, match="qwen_provider_response_too_large"):
            await transport.create_chat_completion(
                {
                    "messages": [{"role": "user", "content": "hello"}],
                    "model": "qwen3.7-plus",
                    "max_tokens": 16,
                    "response_format": {"type": "json_object"},
                    "stream": False,
                },
                timeout=1.0,
            )

    assert transport.peak_response_buffer_bytes <= MAX_QWEN_RESPONSE_BYTES + 1
