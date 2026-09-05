from __future__ import annotations

import hmac
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from inspect import isawaitable
from typing import Literal, Protocol, cast
from uuid import UUID

import httpx
import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.base import (
    ContractParseError,
    parse_bounded_json_value,
    parse_contract_json,
)
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import (
    ProviderName,
    ProviderResponse,
    RouteAuthorization,
    RouteConsumption,
    SanitizedProviderMessage,
    SanitizedProviderRequest,
    SanitizedToolReference,
)
from tuntun_contracts.qwen import QWEN_MODEL
from tuntun_core.adapters.keychain.provider import SECRET_IDS, SecretProvider
from tuntun_core.services.providers.gateway import GatewayResult, ProviderUsageObservation
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.qwen_activation import (
    VerifiedQwenActivationMaterial,
    ensure_verified_qwen_material,
)

MAX_QWEN_RESPONSE_BYTES = 131_072
MAX_QWEN_CONTENT_BYTES = 32_000
_QWEN_TIMEOUT_SECONDS = 60.0


class QwenTransport(Protocol):
    max_retries: int
    follow_redirects: bool
    trust_env: bool

    async def create_chat_completion(
        self,
        payload: dict[str, object],
        *,
        timeout: float,
    ) -> object: ...


@dataclass(frozen=True, slots=True)
class BoundedQwenResponse:
    value: dict[str, object]


class BoundedQwenHttpTransport:
    def __init__(self, client: httpx.AsyncClient, api_key: str | None = None) -> None:
        self._client = client
        if api_key is not None and not _valid_api_key(api_key):
            raise PermissionError("qwen_owner_credential_required")
        self._api_key = api_key
        self.max_retries: int = 0
        self.follow_redirects: bool = False
        self.trust_env: bool = False
        self.peak_response_buffer_bytes = 0

    async def create_chat_completion(
        self,
        payload: dict[str, object],
        *,
        timeout: float,
    ) -> object:
        body = rfc8785.dumps(cast(Rfc8785Value, payload))
        headers = {
            "accept": "application/json",
            "content-type": "application/json",
        }
        if self._api_key is not None:
            headers["authorization"] = f"Bearer {self._api_key}"
        async with self._client.stream(
            "POST",
            "chat/completions",
            content=body,
            headers=headers,
            timeout=timeout,
        ) as response:
            if 300 <= response.status_code < 400:
                raise PermissionError("qwen_provider_transport_failed")
            response.raise_for_status()
            self._require_declared_response_size(response)
            raw = await self._read_bounded_response(response)
        parsed = parse_bounded_json_value(
            raw,
            max_bytes=MAX_QWEN_RESPONSE_BYTES,
            max_depth=12,
            max_containers=256,
            max_structure_tokens=2_048,
        )
        if type(parsed) is not dict:
            raise PermissionError("qwen_provider_response_invalid")
        return BoundedQwenResponse(cast(dict[str, object], parsed))

    def _require_declared_response_size(self, response: httpx.Response) -> None:
        declared = response.headers.get("content-length")
        if declared is None:
            return
        try:
            size = int(declared, 10)
        except ValueError:
            raise PermissionError("qwen_provider_response_invalid") from None
        if size > MAX_QWEN_RESPONSE_BYTES:
            raise PermissionError("qwen_provider_response_too_large")

    async def _read_bounded_response(self, response: httpx.Response) -> bytes:
        chunks = bytearray()
        async for chunk in response.aiter_bytes():
            if not chunk:
                continue
            remaining = MAX_QWEN_RESPONSE_BYTES + 1 - len(chunks)
            if remaining <= 0:
                self.peak_response_buffer_bytes = max(
                    self.peak_response_buffer_bytes,
                    len(chunks),
                )
                raise PermissionError("qwen_provider_response_too_large")
            chunks.extend(chunk[:remaining])
            self.peak_response_buffer_bytes = max(
                self.peak_response_buffer_bytes,
                len(chunks),
            )
            if len(chunks) > MAX_QWEN_RESPONSE_BYTES:
                raise PermissionError("qwen_provider_response_too_large")
        return bytes(chunks)

    async def aclose(self) -> None:
        await self._client.aclose()


class QwenCredentialProvider(Protocol):
    def require_api_key(self, verified_material: VerifiedQwenActivationMaterial) -> str: ...


class KeychainQwenCredentialProvider:
    def __init__(self, secrets: SecretProvider) -> None:
        self._secrets = secrets

    def require_api_key(self, verified_material: VerifiedQwenActivationMaterial) -> str:
        ensure_verified_qwen_material(verified_material)
        service, account = SECRET_IDS["qwen"]
        try:
            api_key = self._secrets.get(service, account).decode("ascii")
        except Exception:
            raise PermissionError("qwen_owner_credential_required") from None
        if not _valid_api_key(api_key):
            raise PermissionError("qwen_owner_credential_required")
        return api_key


def _valid_api_key(api_key: object) -> bool:
    return type(api_key) is str and api_key.startswith("sk-") and api_key == api_key.strip()


def _require_api_key(
    credentials: object,
    verified_material: VerifiedQwenActivationMaterial,
) -> str:
    if type(credentials) is str or not callable(getattr(credentials, "require_api_key", None)):
        raise TypeError("QwenCredentialProvider required")
    api_key = cast(QwenCredentialProvider, credentials).require_api_key(verified_material)
    if not _valid_api_key(api_key):
        raise PermissionError("qwen_owner_credential_required")
    return api_key


def build_qwen_transport(
    credentials: QwenCredentialProvider, verified_material: VerifiedQwenActivationMaterial
) -> QwenTransport:
    material = ensure_verified_qwen_material(verified_material)
    api_key = _require_api_key(credentials, material)
    transport = httpx.AsyncHTTPTransport(retries=0)
    http_client = httpx.AsyncClient(
        transport=transport,
        base_url=str(material.authority.base_url).rstrip("/") + "/",
        timeout=httpx.Timeout(connect=5.0, read=60.0, write=30.0, pool=5.0),
        limits=httpx.Limits(max_connections=2, max_keepalive_connections=1),
        follow_redirects=False,
        trust_env=False,
    )
    return BoundedQwenHttpTransport(http_client, api_key=api_key)


class QwenClock(Protocol):
    def now(self) -> datetime: ...


class QwenGateway(Protocol):
    async def send(
        self,
        route: RouteAuthorization,
        consumption: RouteConsumption,
        redaction_receipt_id: UUID,
        invoke: Callable[[], Awaitable[object]],
        observe: Callable[[object], Awaitable[ProviderUsageObservation]],
    ) -> GatewayResult[object]: ...


def build_qwen_client(
    credentials: QwenCredentialProvider,
    gateway: QwenGateway,
    commitment_root: bytes,
    clock: QwenClock,
    verified_material: VerifiedQwenActivationMaterial,
) -> QwenClient:
    return QwenClient(
        build_qwen_transport(credentials, verified_material),
        gateway,
        commitment_root,
        clock,
        verified_material,
    )


def _messages(messages: tuple[SanitizedProviderMessage, ...]) -> list[dict[str, str]]:
    return [{"role": message.role, "content": message.content} for message in messages]


def build_qwen_reasoning_wire_request(
    *,
    model: str,
    messages: tuple[SanitizedProviderMessage, ...],
    allowed_tools: tuple[SanitizedToolReference, ...],
    max_output_tokens: int,
    store: bool,
) -> tuple[dict[str, object], bytes]:
    if model != QWEN_MODEL:
        raise ValueError("qwen_model_not_allowed")
    if (
        type(messages) is not tuple
        or not 1 <= len(messages) <= 32
        or any(type(message) is not SanitizedProviderMessage for message in messages)
    ):
        raise TypeError("qwen messages must be an exact non-empty sanitized tuple")
    if any(message.role == "memory_data" for message in messages):
        raise PermissionError("qwen_memory_data_forbidden")
    if type(allowed_tools) is not tuple or allowed_tools:
        raise ValueError("qwen tools are disabled in Phase 1")
    if type(max_output_tokens) is not int or not 1 <= max_output_tokens <= 16_384:
        raise ValueError("qwen max output tokens outside bounds")
    if store is not False:
        raise ValueError("qwen store must be false")
    payload: dict[str, object] = {
        "max_tokens": max_output_tokens,
        "messages": _messages(messages),
        "model": model,
        "response_format": {"type": "json_object"},
        "stream": False,
    }
    return payload, rfc8785.dumps(cast(Rfc8785Value, payload))


def _wire_payload(request: SanitizedProviderRequest) -> tuple[dict[str, object], bytes]:
    return build_qwen_reasoning_wire_request(
        model=request.model,
        messages=request.messages,
        allowed_tools=request.allowed_tools,
        max_output_tokens=request.max_output_tokens,
        store=request.store,
    )


def _bounded_response_value(value: object) -> dict[str, object]:
    if type(value) is BoundedQwenResponse:
        return value.value
    try:
        raw = rfc8785.dumps(cast(Rfc8785Value, value))
        parsed = parse_bounded_json_value(
            raw,
            max_bytes=MAX_QWEN_RESPONSE_BYTES,
            max_depth=12,
            max_containers=256,
            max_structure_tokens=2_048,
        )
    except (TypeError, UnicodeError, ValueError, ContractParseError):
        raise PermissionError("qwen_provider_response_too_large") from None
    if type(parsed) is not dict:
        raise PermissionError("qwen_provider_response_invalid")
    return cast(dict[str, object], parsed)


def parse_qwen_response(response: object, expected_models: frozenset[str]) -> AssistantTurn:
    value = _bounded_response_value(response)
    try:
        choices = value["choices"]
        if type(choices) is not list or len(choices) != 1:
            raise ValueError("choice cardinality")
        choice = choices[0]
        if type(choice) is not dict:
            raise ValueError("choice shape")
        message = choice["message"]
        if type(message) is not dict:
            raise ValueError("message shape")
        content = message["content"]
        forbidden = tuple(
            message.get(name) for name in ("tool_calls", "function_call", "audio", "refusal")
        )
        if (
            message.get("role") != "assistant"
            or type(content) is not str
            or not content.strip()
            or len(content.encode("utf-8", errors="strict")) > MAX_QWEN_CONTENT_BYTES
            or any(item not in (None, [], ()) for item in forbidden)
            or choice.get("finish_reason") != "stop"
            or value.get("model") not in expected_models
        ):
            raise ValueError("provider response shape")
        turn = parse_contract_json(
            AssistantTurn,
            content.encode("utf-8", errors="strict"),
            max_bytes=MAX_QWEN_CONTENT_BYTES,
            require_canonical=False,
        )
        if turn.memory_proposals or turn.action_proposals:
            raise ValueError("read-only fallback proposals")
        return turn
    except (ContractParseError, IndexError, KeyError, TypeError, UnicodeError, ValueError):
        raise PermissionError("qwen_provider_response_invalid") from None


def _usage_observation(response: object) -> ProviderUsageObservation:
    value = _bounded_response_value(response)
    usage = value.get("usage")
    response_id = value.get("id")
    if (
        type(usage) is not dict
        or type(response_id) is not str
        or type(usage.get("prompt_tokens")) is not int
        or type(usage.get("completion_tokens")) is not int
        or usage["prompt_tokens"] < 0
        or usage["completion_tokens"] < 0
    ):
        raise ValueError("qwen_usage_unavailable")
    return ProviderUsageObservation(
        LlmUsageUnits(
            category="llm",
            input_tokens=usage["prompt_tokens"],
            output_tokens=usage["completion_tokens"],
        ),
        response_id,
    )


class QwenClient:
    gateway_boundary: Literal["ProviderGateway"] = "ProviderGateway"

    def __init__(
        self,
        transport: QwenTransport,
        gateway: QwenGateway,
        commitment_root: bytes,
        clock: QwenClock,
        verified_material: VerifiedQwenActivationMaterial,
    ) -> None:
        material = ensure_verified_qwen_material(verified_material)
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("Qwen route commitment root must be 32 bytes")
        if getattr(transport, "max_retries", None) != 0:
            raise PermissionError("qwen_sdk_retries_disabled_required")
        if getattr(transport, "follow_redirects", None) is not False:
            raise PermissionError("qwen_redirects_disabled_required")
        if getattr(transport, "trust_env", None) is not False:
            raise PermissionError("qwen_environment_transport_forbidden")
        self._transport = transport
        self._gateway = gateway
        self._root = commitment_root
        self._clock = clock
        self._expected_response_models = frozenset(
            {material.model, material.resolved_model_snapshot}
        )

    async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse:
        if type(request) is not SanitizedProviderRequest:
            raise TypeError("SanitizedProviderRequest required")
        if (
            request.provider is not ProviderName.QWEN
            or request.model != QWEN_MODEL
            or request.route.provider != "qwen"
            or request.route.model != QWEN_MODEL
            or request.route.purpose != "cloud_reasoning"
            or request.allowed_tools
        ):
            raise PermissionError("qwen_route_binding")
        payload, body = _wire_payload(request)
        expected = commit_private(
            self._root,
            request.route.request_commitment.key_id,
            "provider.request.cloud_reasoning",
            body,
        )
        if not hmac.compare_digest(expected.value_b64, request.route.request_commitment.value_b64):
            raise PermissionError("qwen_request_commitment_mismatch")
        consumption = RouteConsumption(
            request_id=request.route.request_id,
            attempt_id=request.route.attempt_id,
            purpose=request.route.purpose,
            household_id=request.route.household_id,
            subject_id=request.route.subject_id,
            session_id=request.route.session_id,
            turn_id=request.route.turn_id,
            provider=request.route.provider,
            model=request.route.model,
            request_commitment=request.route.request_commitment,
            input_bytes=len(body),
            input_units=sum(len(message.content.encode("utf-8")) for message in request.messages),
            consumed_at=self._clock.now(),
            sanitized_input_commitment=request.route.sanitized_input_commitment,
            qwen_fallback_claim_id=request.route.qwen_fallback_claim_id,
        )

        async def invoke() -> object:
            return await self._transport.create_chat_completion(
                payload,
                timeout=min(request.timeout_ms / 1_000.0, _QWEN_TIMEOUT_SECONDS),
            )

        async def observe(response: object) -> ProviderUsageObservation:
            return _usage_observation(response)

        try:
            result = await self._gateway.send(
                request.route, consumption, request.redaction_receipt_id, invoke, observe
            )
        except httpx.HTTPError as error:
            raise PermissionError("qwen_provider_transport_failed") from error
        response = result.value
        provider_usage_receipt_id = result.provider_usage_receipt_id
        turn = parse_qwen_response(response, self._expected_response_models)
        return ProviderResponse(
            request_id=request.request_id,
            text=turn.model_dump_json(),
            language=turn.answer_language,
            provider_usage_receipt_id=provider_usage_receipt_id,
        )

    async def aclose(self) -> None:
        close = getattr(self._transport, "aclose", None)
        if not callable(close):
            return
        result = close()
        if isawaitable(result):
            await result
