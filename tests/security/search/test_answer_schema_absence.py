from __future__ import annotations

import json
from base64 import b64encode
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.search import NormalizedSearchExcerpt, SearchAnswer
from tuntun_core.adapters.openai.search import (
    OPENAI_SEARCH_REASONING_TIMEOUT_SECONDS,
    OpenAISearchReasoner,
    SearchReasoningRejected,
    build_openai_search_reasoning_wire_request,
    observe_search_reasoning_accounting,
)
from tuntun_core.services.providers.gateway import GatewayResult, ProviderUsageObservation
from tuntun_core.services.search.two_pass import SearchReasoningInput

NOW = datetime(2026, 9, 6, 12, 0, tzinfo=UTC)
TURN_ID = UUID("10000000-0000-4000-8000-000000000101")
SESSION_ID = UUID("20000000-0000-4000-8000-000000000202")
USAGE_RECEIPT_ID = UUID("30000000-0000-4000-8000-000000000303")


def _commitment(key_id: str, fill: str) -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id=key_id,
        value_b64=b64encode(fill.encode("ascii") * 32).decode("ascii"),
    )


def _reasoning_input() -> SearchReasoningInput:
    return SearchReasoningInput(
        turn_id=TURN_ID,
        session_id=SESSION_ID,
        locale="hinglish",
        current_question="Aaj Singapore ka current weather kya hai?",
        excerpts=(
            NormalizedSearchExcerpt(
                schema_version="1.0",
                citation_id="citation-0000000000000001",
                source_commitment=_commitment("source-v1", "A"),
                domain_commitment=_commitment("domain-v1", "B"),
                normalized_text="Singapore temperature is 29 C at noon.",
                observed_at=NOW,
                valid_until=NOW + timedelta(minutes=10),
            ),
            NormalizedSearchExcerpt(
                schema_version="1.0",
                citation_id="citation-0000000000000002",
                source_commitment=_commitment("source-v1", "C"),
                domain_commitment=_commitment("domain-v1", "D"),
                normalized_text="Light rain is expected this afternoon.",
                observed_at=NOW,
                valid_until=NOW + timedelta(minutes=10),
            ),
        ),
    )


def _provider_response(
    *,
    output: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    answer = SearchAnswer(
        schema_version="1.0",
        answer_text="Singapore mein abhi 29 C hai.",
        citation_ids=("citation-0000000000000001",),
    )
    return {
        "id": "resp_search_reasoning_1",
        "status": "completed",
        "output": output
        if output is not None
        else [
            {
                "id": "msg_search_reasoning_1",
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": answer.model_dump_json(),
                        "annotations": [],
                        "logprobs": [],
                    }
                ],
            }
        ],
        "usage": {"input_tokens": 100, "output_tokens": 40},
    }


class _Responses:
    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(kwargs)
        return self.response


class _Client:
    def __init__(self, response: dict[str, Any]) -> None:
        self.responses = _Responses(response)
        self.retry_settings: list[int] = []

    def with_options(self, *, max_retries: int) -> _Client:
        self.retry_settings.append(max_retries)
        return self


class _Execution:
    def __init__(
        self,
        *,
        receipt_id: UUID | None = USAGE_RECEIPT_ID,
        observe_response: bool = True,
    ) -> None:
        self.receipt_id = receipt_id
        self.observe_response = observe_response
        self.requests: list[SearchReasoningInput] = []
        self.request_bodies: list[bytes] = []
        self.observations: list[ProviderUsageObservation] = []

    async def execute(
        self,
        request: SearchReasoningInput,
        *,
        request_body: bytes,
        invoke: Callable[[], Any],
        observe: Callable[[dict[str, Any]], ProviderUsageObservation],
    ) -> GatewayResult[dict[str, Any]]:
        self.requests.append(request)
        self.request_bodies.append(request_body)
        response = await invoke()
        if self.observe_response:
            self.observations.append(observe(response))
        return GatewayResult(response, self.receipt_id)


def test_search_answer_schema_has_no_action_tool_memory_or_profile_surface() -> None:
    schema_text = canonical_mapping_bytes(SearchAnswer.model_json_schema()).decode("utf-8")

    assert all(
        token not in schema_text
        for token in (
            "action_proposal",
            "memory_proposal",
            "tool_call",
            "target",
            "profile",
            "policy",
        )
    )
    assert set(SearchAnswer.model_json_schema()["properties"]) == {
        "schema_version",
        "answer_text",
        "citation_ids",
    }


def test_second_pass_wire_has_no_search_tool_and_exact_search_answer_schema() -> None:
    payload, canonical_body = build_openai_search_reasoning_wire_request(_reasoning_input())

    assert canonical_mapping_bytes(payload) == canonical_body
    assert payload["model"] == "gpt-5.6-sol"
    assert payload["store"] is False
    assert payload["tools"] == []
    assert payload["tool_choice"] == "none"
    assert "include" not in payload
    assert "max_tool_calls" not in payload
    response_format = payload["text"]["format"]
    assert response_format["name"] == "search_answer"
    assert response_format["schema"] == SearchAnswer.model_json_schema()
    assert response_format["strict"] is True


def test_second_pass_provider_content_is_only_question_and_normalized_citation_spans() -> None:
    request = _reasoning_input()

    payload, canonical_body = build_openai_search_reasoning_wire_request(request)

    assert [item["role"] for item in payload["input"]] == ["system", "user"]
    provider_input = json.loads(payload["input"][1]["content"])
    assert provider_input == {
        "current_question": request.current_question,
        "locale": "hinglish",
        "normalized_citations": [
            {
                "citation_id": "citation-0000000000000001",
                "normalized_text": "Singapore temperature is 29 C at noon.",
            },
            {
                "citation_id": "citation-0000000000000002",
                "normalized_text": "Light rain is expected this afternoon.",
            },
        ],
    }
    body_text = canonical_body.decode("utf-8")
    assert str(TURN_ID) not in body_text
    assert str(SESSION_ID) not in body_text
    assert "source_commitment" not in body_text
    assert "domain_commitment" not in body_text
    assert "observed_at" not in body_text
    assert "valid_until" not in body_text
    assert "AAAA" not in body_text
    assert "BBBB" not in body_text


def test_second_pass_wire_requires_exact_search_reasoning_input() -> None:
    try:
        build_openai_search_reasoning_wire_request(object())  # type: ignore[arg-type]
    except TypeError as error:
        assert str(error) == "exact search reasoning input required"
    else:
        raise AssertionError("non-contract input was accepted")


@pytest.mark.asyncio
async def test_openai_second_pass_executes_exact_no_tool_request_and_returns_search_answer() -> (
    None
):
    client = _Client(_provider_response())
    execution = _Execution()
    reasoner = OpenAISearchReasoner(client=client, execution=execution)
    request = _reasoning_input()

    answer = await reasoner.answer(request)

    assert answer == SearchAnswer(
        schema_version="1.0",
        answer_text="Singapore mein abhi 29 C hai.",
        citation_ids=("citation-0000000000000001",),
    )
    assert client.retry_settings == [0]
    assert execution.requests == [request]
    assert execution.request_bodies == [build_openai_search_reasoning_wire_request(request)[1]]
    assert len(client.responses.calls) == 1
    sent = client.responses.calls[0]
    assert sent["tools"] == []
    assert sent["tool_choice"] == "none"
    assert sent["store"] is False
    assert sent["timeout"] == OPENAI_SEARCH_REASONING_TIMEOUT_SECONDS
    assert execution.observations[0].evidence_state == "exact"
    assert execution.observations[0].reported_usage is not None
    assert execution.observations[0].reported_usage.category == "llm"


@pytest.mark.asyncio
async def test_openai_second_pass_rejects_any_provider_tool_event() -> None:
    response = _provider_response(
        output=[
            {
                "id": "ws_1",
                "type": "web_search_call",
                "status": "completed",
                "action": {"type": "search"},
            }
        ]
    )
    execution = _Execution()
    reasoner = OpenAISearchReasoner(client=_Client(response), execution=execution)

    with pytest.raises(SearchReasoningRejected, match="reasoning_output_type_invalid"):
        await reasoner.answer(_reasoning_input())

    assert execution.observations[0].evidence_state == "invalid_or_over_ceiling"


@pytest.mark.asyncio
async def test_openai_second_pass_requires_settled_provider_usage() -> None:
    reasoner = OpenAISearchReasoner(
        client=_Client(_provider_response()),
        execution=_Execution(receipt_id=None),
    )

    with pytest.raises(RuntimeError, match="search_reasoning_execution_unsettled"):
        await reasoner.answer(_reasoning_input())


@pytest.mark.parametrize(
    ("case", "reason"),
    (
        ("bad_identifier", "reasoning_response_identifier_invalid"),
        ("failed_status", "reasoning_response_status_invalid"),
        ("empty_output", "reasoning_output_invalid"),
        ("non_mapping_output", "reasoning_output_invalid"),
        ("unregistered_reasoning_field", "reasoning_provider_field_unregistered"),
        ("duplicate_message", "reasoning_message_count_invalid"),
        ("missing_message_identifier", "reasoning_message_invalid"),
        ("bad_message_identifier", "reasoning_message_invalid"),
        ("commentary_phase", "reasoning_message_invalid"),
        ("wrong_role", "reasoning_message_invalid"),
        ("empty_content", "reasoning_message_content_invalid"),
        ("non_mapping_content", "reasoning_message_content_invalid"),
        ("unregistered_content_field", "reasoning_provider_field_unregistered"),
        ("remote_annotation", "reasoning_message_content_invalid"),
        ("invalid_answer", "search_answer_invalid"),
    ),
)
@pytest.mark.asyncio
async def test_openai_second_pass_rejects_ambiguous_or_extended_provider_output(
    case: str,
    reason: str,
) -> None:
    response = _provider_response()
    message = response["output"][0]
    content = message["content"]
    if case == "bad_identifier":
        response["id"] = "\n"
    elif case == "failed_status":
        response["status"] = "failed"
    elif case == "empty_output":
        response["output"] = []
    elif case == "non_mapping_output":
        response["output"] = ["message"]
    elif case == "unregistered_reasoning_field":
        response["output"] = [{"type": "reasoning", "unknown": True}, message]
    elif case == "duplicate_message":
        response["output"] = [message, dict(message)]
    elif case == "missing_message_identifier":
        del message["id"]
    elif case == "bad_message_identifier":
        message["id"] = "\n"
    elif case == "commentary_phase":
        message["phase"] = "commentary"
    elif case == "wrong_role":
        message["role"] = "developer"
    elif case == "empty_content":
        message["content"] = []
    elif case == "non_mapping_content":
        message["content"] = ["text"]
    elif case == "unregistered_content_field":
        content[0]["tool_calls"] = []
    elif case == "remote_annotation":
        content[0]["annotations"] = [{"type": "url_citation"}]
    elif case == "invalid_answer":
        content[0]["text"] = json.dumps(
            {
                "schema_version": "1.0",
                "answer_text": "Unsupported",
                "citation_ids": ["citation-0000000000000001"],
                "action_proposal": {"target": "device"},
            }
        )
    else:
        raise AssertionError(f"unknown case: {case}")
    reasoner = OpenAISearchReasoner(
        client=_Client(response),
        execution=_Execution(observe_response=False),
    )

    with pytest.raises(SearchReasoningRejected, match=reason):
        await reasoner.answer(_reasoning_input())


@pytest.mark.parametrize(
    ("mutation", "evidence_state"),
    (
        ({"output": []}, "invalid_or_over_ceiling"),
        ({"output": [{"type": "message"}, {"type": "message"}]}, "invalid_or_over_ceiling"),
        ({"output": [{"type": "web_search_call"}]}, "invalid_or_over_ceiling"),
        ({"usage": None}, "missing_within_authorized_ceiling"),
        (
            {"usage": {"input_tokens": True, "output_tokens": 1}},
            "missing_within_authorized_ceiling",
        ),
        ({"usage": {"input_tokens": -1, "output_tokens": 1}}, "invalid_or_over_ceiling"),
    ),
)
def test_second_pass_accounting_fails_closed_for_missing_or_invalid_evidence(
    mutation: dict[str, Any],
    evidence_state: str,
) -> None:
    response = _provider_response()
    response.update(mutation)

    observation = observe_search_reasoning_accounting(response)

    assert observation.evidence_state == evidence_state
    assert observation.reported_usage is None
