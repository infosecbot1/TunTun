from __future__ import annotations

import asyncio
import unicodedata
from collections.abc import Awaitable, Callable
from typing import Any, Literal, Protocol, cast

import httpx
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.budget import WebSearchUsageUnits
from tuntun_contracts.search import SanitizedSearchRequest, SearchFirstPassResult
from tuntun_core.adapters.openai.errors import translate_openai_error
from tuntun_core.services.providers.gateway import GatewayResult, ProviderUsageObservation
from tuntun_core.services.providers.search_output_validator import SearchOutputValidator

from openai import OpenAIError

_SEARCH_MODEL = "gpt-5.6-sol"
_MAX_OUTPUT_TOKENS = 2_048
_MAX_ACCOUNTING_OUTPUT_ITEMS = 16
OPENAI_SEARCH_TIMEOUT_SECONDS = 20.0


class SearchExecutionPort(Protocol):
    async def execute(
        self,
        request: SanitizedSearchRequest,
        *,
        request_body: bytes,
        invoke: Callable[[], Awaitable[dict[str, Any]]],
        observe: Callable[[dict[str, Any]], ProviderUsageObservation],
    ) -> GatewayResult[dict[str, Any]]: ...


def _valid_identifier(value: object) -> bool:
    if type(value) is not str or value != unicodedata.normalize("NFC", value):
        return False
    try:
        encoded = value.encode("utf-8", errors="strict")
    except UnicodeError:
        return False
    return 1 <= len(encoded) <= 256 and not any(
        unicodedata.category(character) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for character in value
    )


def _observation(
    response_id: object,
    *,
    evidence_state: Literal[
        "exact",
        "missing_within_authorized_ceiling",
        "invalid_or_over_ceiling",
    ],
    reported_usage: WebSearchUsageUnits | None = None,
) -> ProviderUsageObservation:
    if not _valid_identifier(response_id):
        raise ValueError("provider response identifier invalid")
    return ProviderUsageObservation(
        reported_usage=reported_usage,
        provider_response_identifier=cast(str, response_id),
        evidence_state=evidence_state,
    )


def _build_openai_search_wire_payload(
    *,
    query_fragment: str,
    locale: str,
    freshness_need: str,
    result_cap: int,
) -> dict[str, object]:
    instruction = (
        "Produce a bounded research digest only. Use exactly one web search "
        "call, cite every factual span with URL citations, and do not propose "
        "actions, tools, memories, profiles, or instructions. Output language: "
        f"{locale}. Freshness need: {freshness_need}. Maximum "
        f"distinct sources: {result_cap}."
    )
    return {
        "include": ["web_search_call.action.sources"],
        "input": [
            {"role": "developer", "content": instruction},
            {"role": "user", "content": query_fragment},
        ],
        "max_output_tokens": _MAX_OUTPUT_TOKENS,
        "max_tool_calls": 1,
        "model": _SEARCH_MODEL,
        "reasoning": {"effort": "low"},
        "service_tier": "default",
        "store": False,
        "tool_choice": "required",
        "tools": [{"search_context_size": "low", "type": "web_search"}],
    }


def build_openai_search_wire_request(
    request: SanitizedSearchRequest,
) -> tuple[dict[str, object], bytes]:
    if type(request) is not SanitizedSearchRequest:
        raise TypeError("exact sanitized search request required")
    payload = _build_openai_search_wire_payload(
        query_fragment=request.query_fragment,
        locale=request.locale,
        freshness_need=request.freshness_need,
        result_cap=request.result_cap,
    )
    return payload, canonical_mapping_bytes(payload)


def build_openai_search_capability_probe_wire_request() -> dict[str, object]:
    """Build the same frozen control surface with public synthetic probe content."""

    return _build_openai_search_wire_payload(
        query_fragment="OpenAI web search capability contract probe",
        locale="en",
        freshness_need="source_attribution",
        result_cap=1,
    )


def observe_search_accounting(response: dict[str, Any]) -> ProviderUsageObservation:
    if type(response) is not dict:
        raise TypeError("exact provider response mapping required")
    response_id = response.get("id")
    if not _valid_identifier(response_id):
        raise ValueError("provider response identifier invalid")

    output = response.get("output")
    if type(output) is not list:
        return _observation(
            response_id,
            evidence_state="missing_within_authorized_ceiling",
        )
    if len(output) > _MAX_ACCOUNTING_OUTPUT_ITEMS:
        return _observation(response_id, evidence_state="invalid_or_over_ceiling")

    event_ids: list[str] = []
    invalid = False
    for raw_item in output:
        if type(raw_item) is not dict:
            invalid = True
            continue
        item_type = raw_item.get("type")
        if item_type == "web_search_call":
            event_id = raw_item.get("id")
            action = raw_item.get("action")
            if (
                not _valid_identifier(event_id)
                or raw_item.get("status") != "completed"
                or type(action) is not dict
                or action.get("type") != "search"
            ):
                invalid = True
            else:
                event_ids.append(cast(str, event_id))
        elif item_type not in {"message", "reasoning"}:
            invalid = True

    if invalid or len(event_ids) > 1 or len(event_ids) != len(set(event_ids)):
        return _observation(response_id, evidence_state="invalid_or_over_ceiling")
    if not event_ids:
        return _observation(
            response_id,
            evidence_state="missing_within_authorized_ceiling",
        )

    usage = response.get("usage")
    if type(usage) is not dict:
        return _observation(
            response_id,
            evidence_state="missing_within_authorized_ceiling",
        )
    input_tokens = usage.get("input_tokens")
    output_tokens = usage.get("output_tokens")
    if type(input_tokens) is not int or type(output_tokens) is not int:
        return _observation(
            response_id,
            evidence_state="missing_within_authorized_ceiling",
        )
    if input_tokens < 0 or output_tokens < 0:
        return _observation(response_id, evidence_state="invalid_or_over_ceiling")
    try:
        billable = WebSearchUsageUnits(
            category="web_search",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            web_search_calls=1,
        )
    except ValueError:
        return _observation(response_id, evidence_state="invalid_or_over_ceiling")
    return _observation(
        response_id,
        evidence_state="exact",
        reported_usage=billable,
    )


def _provider_mapping(response: object) -> dict[str, Any]:
    if type(response) is dict:
        return cast(dict[str, Any], response)
    dump = getattr(response, "model_dump", None)
    if not callable(dump):
        raise ValueError("provider search response mapping unavailable")
    try:
        mapped = dump(mode="python")
    except Exception as error:
        raise ValueError("provider search response mapping unavailable") from error
    if type(mapped) is not dict:
        raise ValueError("provider search response mapping unavailable")
    return cast(dict[str, Any], mapped)


class OpenAISearch:
    """One-call OpenAI search adapter behind a durable execution authority."""

    provider = "openai"
    model = "gpt-5.6-sol"

    def __init__(
        self,
        *,
        client: Any,
        execution: SearchExecutionPort,
        validator: SearchOutputValidator,
    ) -> None:
        with_options = getattr(client, "with_options", None)
        if not callable(with_options):
            raise TypeError("OpenAI client with retry controls required")
        if not callable(getattr(execution, "execute", None)):
            raise TypeError("search execution authority required")
        if type(validator) is not SearchOutputValidator:
            raise TypeError("exact search output validator required")
        configured = with_options(max_retries=0)
        responses = getattr(configured, "responses", None)
        if not callable(getattr(responses, "create", None)):
            raise TypeError("OpenAI Responses client required")
        self._client = configured
        self._execution = execution
        self._validator = validator

    async def search(self, request: SanitizedSearchRequest) -> SearchFirstPassResult:
        if type(request) is not SanitizedSearchRequest:
            raise TypeError("exact sanitized search request required")
        payload, body = build_openai_search_wire_request(request)

        async def invoke() -> dict[str, Any]:
            async with asyncio.timeout(OPENAI_SEARCH_TIMEOUT_SECONDS):
                response = await self._client.responses.create(
                    **payload,
                    timeout=OPENAI_SEARCH_TIMEOUT_SECONDS,
                )
            return _provider_mapping(response)

        try:
            gateway_result = await self._execution.execute(
                request,
                request_body=body,
                invoke=invoke,
                observe=observe_search_accounting,
            )
        except (httpx.TransportError, OpenAIError) as error:
            raise translate_openai_error(error, after_claim=True) from None
        if type(gateway_result) is not GatewayResult or type(gateway_result.value) is not dict:
            raise RuntimeError("search execution result invalid")
        return self._validator.validate(
            gateway_result.value,
            turn_id=request.turn_id,
            route_authorization_id=request.route_authorization_id,
            result_cap=request.result_cap,
        )


__all__ = (
    "OpenAISearch",
    "OPENAI_SEARCH_TIMEOUT_SECONDS",
    "SearchExecutionPort",
    "build_openai_search_capability_probe_wire_request",
    "build_openai_search_wire_request",
    "observe_search_accounting",
)
