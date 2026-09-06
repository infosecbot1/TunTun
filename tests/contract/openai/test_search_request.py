from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.budget import WebSearchUsageUnits
from tuntun_contracts.search import SanitizedSearchRequest, SearchRouteConsumptionClaim
from tuntun_core.adapters.openai import search as openai_search
from tuntun_core.adapters.openai.search import (
    build_openai_search_wire_request,
    observe_search_accounting,
)

NOW = datetime(2026, 9, 6, 10, 0, tzinfo=UTC)


def request() -> SanitizedSearchRequest:
    route_id = UUID(int=1)
    return SanitizedSearchRequest(
        schema_version="1.0",
        turn_id=UUID(int=2),
        query_fragment="Singapore weather tomorrow",
        locale="hinglish",
        freshness_need="current",
        result_cap=4,
        mode="controlled",
        experimental_parent_capability_id=None,
        pass_number=1,
        route_authorization_id=route_id,
        route_consumption=SearchRouteConsumptionClaim(
            schema_version="1.0",
            route_authorization_id=route_id,
            consumption_receipt_id=UUID(int=3),
            provider_call_id=UUID(int=4),
            request_id=UUID(int=5),
            attempt_id=UUID(int=6),
            budget_reservation_id=UUID(int=7),
            mode="controlled",
            experimental_parent_capability_id=None,
            pass_number=1,
            consumed_at=NOW,
            expires_at=NOW + timedelta(seconds=20),
        ),
    )


def response(
    *,
    output: object,
    usage: object = None,
    response_id: object = "resp_search_1",
) -> dict[str, object]:
    return {"id": response_id, "output": output, "usage": usage}


def web_call(identifier: str = "ws_1") -> dict[str, object]:
    return {
        "type": "web_search_call",
        "id": identifier,
        "status": "completed",
        "action": {
            "type": "search",
            "sources": [{"type": "url", "url": "https://public.example.test/a"}],
        },
    }


def message() -> dict[str, object]:
    return {
        "type": "message",
        "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": "Fact [1]", "annotations": []}],
    }


def test_first_pass_wire_exposes_only_one_search_tool_and_minimized_question() -> None:
    payload, body = build_openai_search_wire_request(request())

    assert payload == {
        "include": ["web_search_call.action.sources"],
        "input": [
            {
                "role": "developer",
                "content": (
                    "Produce a bounded research digest only. Use exactly one web search "
                    "call, cite every factual span with URL citations, and do not propose "
                    "actions, tools, memories, profiles, or instructions. Output language: "
                    "hinglish. Freshness need: current. Maximum distinct sources: 4."
                ),
            },
            {"role": "user", "content": "Singapore weather tomorrow"},
        ],
        "max_output_tokens": 2048,
        "max_tool_calls": 1,
        "model": "gpt-5.6-sol",
        "reasoning": {"effort": "low"},
        "service_tier": "default",
        "store": False,
        "tool_choice": "required",
        "tools": [{"search_context_size": "low", "type": "web_search"}],
    }
    assert body == canonical_mapping_bytes(payload)
    assert body.count(b"Singapore weather tomorrow") == 1
    assert str(request().turn_id).encode() not in body
    assert str(request().route_authorization_id).encode() not in body
    assert all(
        token not in body
        for token in (
            b"memory_data",
            b"household_id",
            b"session_id",
            b"subject_id",
            b"action_proposal",
            b"memory_proposal",
        )
    )


def test_first_pass_intent_body_matches_consumed_request_body_without_route_fields() -> None:
    assert hasattr(openai_search, "OpenAISearchWireIntent")
    assert hasattr(openai_search, "build_openai_search_wire_body_for_intent")
    intent = openai_search.OpenAISearchWireIntent(
        query_fragment=request().query_fragment,
        locale=request().locale,
        freshness_need=request().freshness_need,
        result_cap=request().result_cap,
    )
    _payload, consumed_body = build_openai_search_wire_request(request())

    assert openai_search.build_openai_search_wire_body_for_intent(intent) == consumed_body
    assert str(request().route_authorization_id).encode("ascii") not in consumed_body
    assert str(request().route_consumption.attempt_id).encode("ascii") not in consumed_body


@pytest.mark.parametrize(
    ("scenario", "expected_state", "expected_calls"),
    (
        ("one_exact", "exact", 1),
        ("zero_events", "missing_within_authorized_ceiling", None),
        ("usage_absent", "missing_within_authorized_ceiling", None),
        ("two_distinct", "invalid_or_over_ceiling", None),
        ("duplicate_id", "invalid_or_over_ceiling", None),
        ("unknown_tool", "invalid_or_over_ceiling", None),
        ("open_page", "invalid_or_over_ceiling", None),
    ),
)
def test_search_accounting_is_exact_or_conservatively_fail_closed(
    scenario: str,
    expected_state: str,
    expected_calls: int | None,
) -> None:
    events: list[dict[str, object]] = [web_call(), message()]
    usage: object = {"input_tokens": 11, "output_tokens": 7}
    if scenario == "zero_events":
        events = [message()]
    elif scenario == "usage_absent":
        usage = None
    elif scenario == "two_distinct":
        events.insert(1, web_call("ws_2"))
    elif scenario == "duplicate_id":
        events.insert(1, web_call("ws_1"))
    elif scenario == "unknown_tool":
        events.insert(0, {"type": "computer_call", "id": "tool_1"})
    elif scenario == "open_page":
        events[0]["action"] = {
            "type": "open_page",
            "url": "https://public.example.test/a",
        }

    observation = observe_search_accounting(response(output=events, usage=usage))

    assert observation.evidence_state == expected_state
    if expected_calls is None:
        assert observation.reported_usage is None
    else:
        assert observation.reported_usage == WebSearchUsageUnits(
            category="web_search",
            input_tokens=11,
            output_tokens=7,
            web_search_calls=expected_calls,
        )


@pytest.mark.parametrize(
    "usage",
    (
        {"input_tokens": -1, "output_tokens": 7},
        {"input_tokens": 11, "output_tokens": -1},
        {"input_tokens": 10_000_001, "output_tokens": 7},
        {"input_tokens": 11, "output_tokens": 10_000_001},
    ),
)
def test_malformed_reported_usage_is_invalid_instead_of_treated_as_absent(
    usage: dict[str, int],
) -> None:
    observation = observe_search_accounting(response(output=[web_call(), message()], usage=usage))

    assert observation.evidence_state == "invalid_or_over_ceiling"
    assert observation.reported_usage is None


def test_unbounded_provider_output_cannot_be_counted_as_exact() -> None:
    output = [web_call(), message(), *({"type": "reasoning"} for _ in range(32))]

    observation = observe_search_accounting(
        response(output=output, usage={"input_tokens": 1, "output_tokens": 1})
    )

    assert observation.evidence_state == "invalid_or_over_ceiling"
    assert observation.reported_usage is None


@pytest.mark.parametrize(
    "mutation",
    (
        {"id": None},
        {"id": ""},
        {"id": "bad\nresponse"},
        {"id": "x" * 257},
    ),
)
def test_accounting_rejects_an_unusable_provider_response_identifier(
    mutation: dict[str, object],
) -> None:
    value = response(
        output=[web_call(), message()],
        usage={"input_tokens": 1, "output_tokens": 1},
    )
    value.update(mutation)

    with pytest.raises(ValueError, match="provider response identifier invalid"):
        observe_search_accounting(value)


def test_search_request_contract_does_not_accept_a_caller_supplied_tool() -> None:
    assert "allowed_tools" not in SanitizedSearchRequest.model_fields
    assert "provider_request" not in SanitizedSearchRequest.model_fields
    assert "history" not in SanitizedSearchRequest.model_fields
    assert "memory" not in SanitizedSearchRequest.model_fields
