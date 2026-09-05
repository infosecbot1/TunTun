from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal, Protocol, cast
from uuid import UUID

from tuntun_contracts.provider import (
    ProviderName,
    ProviderResponse,
    RouteAuthorization,
    SanitizedProviderMessage,
    SanitizedProviderRequest,
)
from tuntun_core.services.providers.attempts import AttemptTemplate


class GatewayBackedReasoningClient(Protocol):
    gateway_boundary: Literal["ProviderGateway"]

    async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse: ...


@dataclass(frozen=True, slots=True)
class ReasoningRequestDraft:
    request_id: UUID
    messages: tuple[tuple[Literal["system", "user", "assistant"], str], ...]
    allowed_tools: tuple[str, ...]
    max_output_tokens: int
    store: Literal[False]
    redaction_receipt_id: UUID
    timeout_ms: int

    def __post_init__(self) -> None:
        if (
            type(self.request_id) is not UUID
            or type(self.messages) is not tuple
            or not 1 <= len(self.messages) <= 32
            or type(self.allowed_tools) is not tuple
            or any(type(name) is not str or not name for name in self.allowed_tools)
            or type(self.max_output_tokens) is not int
            or not 1 <= self.max_output_tokens <= 16_384
            or self.store is not False
            or type(self.redaction_receipt_id) is not UUID
            or type(self.timeout_ms) is not int
            or not 1_000 <= self.timeout_ms <= 120_000
        ):
            raise ValueError("reasoning_request_draft_invalid")
        for role, content in self.messages:
            if role not in {"system", "user", "assistant"} or type(content) is not str:
                raise ValueError("reasoning_request_draft_invalid")
            if not 1 <= len(content.encode("utf-8")) <= 32_000:
                raise ValueError("reasoning_request_draft_invalid")

    def to_provider_request(self, route: RouteAuthorization) -> SanitizedProviderRequest:
        if type(route) is not RouteAuthorization:
            raise TypeError("route must be an exact RouteAuthorization")
        if route.request_id != self.request_id:
            raise PermissionError("provider_request_route_mismatch")
        if self.allowed_tools:
            raise PermissionError("provider_request_tools_forbidden")
        return SanitizedProviderRequest(
            request_id=self.request_id,
            provider=ProviderName(route.provider),
            model=route.model,
            messages=tuple(
                SanitizedProviderMessage(role=role, content=content)
                for role, content in self.messages
            ),
            allowed_tools=(),
            max_output_tokens=self.max_output_tokens,
            store=False,
            redaction_receipt_id=self.redaction_receipt_id,
            route=route,
            timeout_ms=self.timeout_ms,
        )


def build_qwen_fallback_template(primary_template: AttemptTemplate) -> AttemptTemplate:
    if type(primary_template) is not AttemptTemplate:
        raise TypeError("primary_template must be an exact AttemptTemplate")
    if primary_template.purpose != "cloud_reasoning" or primary_template.category != "llm":
        raise ValueError("qwen fallback supports only reasoning templates")
    return replace(
        primary_template,
        provider="qwen",
        model="qwen3.7-plus",
    )


def require_gateway_backed_client(value: object) -> GatewayBackedReasoningClient:
    complete = getattr(value, "complete", None)
    if getattr(value, "gateway_boundary", None) != "ProviderGateway" or not callable(complete):
        raise TypeError("expected a gateway-backed provider client")
    return cast(GatewayBackedReasoningClient, value)
