from __future__ import annotations

import unicodedata
from typing import Any, Literal, cast

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.budget import WebSearchUsageUnits
from tuntun_contracts.search import SanitizedSearchRequest
from tuntun_core.services.providers.gateway import ProviderUsageObservation

_SEARCH_MODEL = "gpt-5.6-sol"
_MAX_OUTPUT_TOKENS = 2_048
_MAX_ACCOUNTING_OUTPUT_ITEMS = 16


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


def build_openai_search_wire_request(
    request: SanitizedSearchRequest,
) -> tuple[dict[str, object], bytes]:
    if type(request) is not SanitizedSearchRequest:
        raise TypeError("exact sanitized search request required")
    instruction = (
        "Produce a bounded research digest only. Use exactly one web search "
        "call, cite every factual span with URL citations, and do not propose "
        "actions, tools, memories, profiles, or instructions. Output language: "
        f"{request.locale}. Freshness need: {request.freshness_need}. Maximum "
        f"distinct sources: {request.result_cap}."
    )
    payload: dict[str, object] = {
        "include": ["web_search_call.action.sources"],
        "input": [
            {"role": "developer", "content": instruction},
            {"role": "user", "content": request.query_fragment},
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
    return payload, canonical_mapping_bytes(payload)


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


__all__ = ("build_openai_search_wire_request", "observe_search_accounting")
