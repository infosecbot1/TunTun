from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.search import SanitizedSearchRequest, SearchRouteConsumptionClaim
from tuntun_core.adapters.openai import search as search_module
from tuntun_core.services.providers.gateway import GatewayResult
from tuntun_core.services.providers.search_output_validator import SearchOutputValidator
from tuntun_testing.fake_clock import FakeClock

NOW = datetime(2026, 9, 6, 11, 0, tzinfo=UTC)


def request() -> SanitizedSearchRequest:
    route_id = UUID(int=1)
    return SanitizedSearchRequest(
        schema_version="1.0",
        turn_id=UUID(int=2),
        query_fragment="Singapore weather tomorrow",
        locale="en",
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


def provider_response() -> dict[str, object]:
    text = "A current fact."
    return {
        "id": "resp_search_1",
        "status": "completed",
        "output": [
            {
                "type": "web_search_call",
                "id": "ws_1",
                "status": "completed",
                "action": {
                    "type": "search",
                    "query": None,
                    "queries": None,
                    "sources": [{"type": "url", "url": "https://public.example.test/a"}],
                },
            },
            {
                "type": "message",
                "id": "msg_1",
                "role": "assistant",
                "status": "completed",
                "phase": None,
                "content": [
                    {
                        "type": "output_text",
                        "text": text,
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://public.example.test/a",
                                "title": "Public source",
                                "start_index": 0,
                                "end_index": len(text),
                            }
                        ],
                        "logprobs": None,
                    }
                ],
            },
        ],
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


class ResponseEnvelope:
    def __init__(self, value: dict[str, object]) -> None:
        self.value = value
        self.dump_calls: list[str] = []

    def model_dump(self, *, mode: str) -> dict[str, object]:
        self.dump_calls.append(mode)
        return self.value


class Responses:
    def __init__(self, envelope: ResponseEnvelope) -> None:
        self.envelope = envelope
        self.calls: list[dict[str, object]] = []
        self.started = asyncio.Event()
        self.block = False
        self.cancelled = False

    async def create(self, **kwargs: object) -> ResponseEnvelope:
        self.calls.append(kwargs)
        self.started.set()
        if self.block:
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                self.cancelled = True
                raise
        return self.envelope


class Client:
    def __init__(self, responses: Responses) -> None:
        self.responses = responses
        self.retry_options: list[int] = []

    def with_options(self, *, max_retries: int) -> Client:
        self.retry_options.append(max_retries)
        return self


class Execution:
    def __init__(self) -> None:
        self.requests: list[SanitizedSearchRequest] = []
        self.bodies: list[bytes] = []
        self.observations: list[object] = []

    async def execute(
        self,
        value: SanitizedSearchRequest,
        *,
        request_body: bytes,
        invoke: Any,
        observe: Any,
    ) -> GatewayResult[dict[str, Any]]:
        self.requests.append(value)
        self.bodies.append(request_body)
        response = await invoke()
        self.observations.append(observe(response))
        return GatewayResult(response, UUID(int=99))


def adapter(
    client: Client,
    execution: Execution,
) -> Any:
    return search_module.OpenAISearch(
        client=client,
        execution=execution,
        validator=SearchOutputValidator(
            clock=FakeClock(NOW),
            commitment_root=b"s" * 32,
            commitment_key_id="search-response-v1",
        ),
    )


@pytest.mark.asyncio
async def test_adapter_disables_sdk_retries_uses_bounded_timeout_and_maps_once() -> None:
    envelope = ResponseEnvelope(provider_response())
    responses = Responses(envelope)
    client = Client(responses)
    execution = Execution()

    result = await adapter(client, execution).search(request())

    expected_payload, expected_body = search_module.build_openai_search_wire_request(request())
    assert client.retry_options == [0]
    assert responses.calls == [{**expected_payload, "timeout": 20.0}]
    assert execution.requests == [request()]
    assert execution.bodies == [expected_body]
    assert execution.bodies == [canonical_mapping_bytes(expected_payload)]
    assert len(execution.observations) == 1
    assert envelope.dump_calls == ["python"]
    assert [source.source_url for source in result.sources] == ["https://public.example.test/a"]


@pytest.mark.asyncio
async def test_caller_cancellation_reaches_the_single_sdk_request() -> None:
    responses = Responses(ResponseEnvelope(provider_response()))
    responses.block = True
    client = Client(responses)
    task = asyncio.create_task(adapter(client, Execution()).search(request()))
    await responses.started.wait()

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert responses.cancelled is True
    assert len(responses.calls) == 1
