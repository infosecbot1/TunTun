from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
from tuntun_contracts.budget import LlmUsageUnits, WebSearchUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import (
    RouteAuthorization,
    RouteAuthorizationRequest,
    RouteConsumption,
)
from tuntun_contracts.search import NormalizedSearchExcerpt
from tuntun_core.adapters.openai.search import (
    OpenAISearchReasoner,
    build_openai_search_reasoning_wire_request,
)
from tuntun_core.services.providers.attempts import (
    AttemptRunner,
    TransientProviderError,
)
from tuntun_core.services.providers.gateway import (
    GatewayResult,
    ProviderUsageObservation,
    ProviderUsageUnknownError,
)
from tuntun_core.services.search.reasoning_execution import (
    SearchReasoningAttemptContext,
    SearchReasoningAttemptExecutionAuthority,
)
from tuntun_core.services.search.two_pass import SearchReasoningInput
from tuntun_testing.fake_clock import FakeClock
from tuntun_testing.fake_providers import RecordingBudget, RecordingTurnAttempts

NOW = datetime(2026, 9, 6, 8, 30, tzinfo=UTC)
ROOT = b"r" * 32
KEY_ID = "search-reasoning-wire-v1"
DEFAULT_TURN_ID = UUID(int=201)
DEFAULT_SESSION_ID = UUID(int=202)
DEFAULT_PROVIDER_USAGE_RECEIPT_ID = UUID(int=90_001)


@dataclass(frozen=True, slots=True)
class GatewayCall:
    route: RouteAuthorization
    consumption: RouteConsumption
    redaction_receipt_id: UUID


class RecordingCloudRouteAuthorizer:
    def __init__(
        self,
        clock: FakeClock,
        mutate_route: Callable[[RouteAuthorization], RouteAuthorization] | None = None,
    ) -> None:
        self.clock = clock
        self.mutate_route = mutate_route
        self.requests: list[RouteAuthorizationRequest] = []

    async def authorize(self, request: RouteAuthorizationRequest) -> RouteAuthorization:
        self.requests.append(request)
        route = RouteAuthorization(
            authorization_id=UUID(int=len(self.requests) + 30_001),
            request_id=request.request_id,
            attempt_id=request.attempt_id,
            purpose=request.purpose,
            household_id=request.household_id,
            subject_id=request.subject_id,
            session_id=request.session_id,
            turn_id=request.turn_id,
            provider=request.provider,
            model=request.model,
            request_commitment=request.request_commitment,
            max_input_bytes=request.max_input_bytes,
            max_input_units=request.max_input_units,
            privacy_receipt_id=request.privacy_receipt_id,
            consent_receipt_ids=request.consent_receipt_ids,
            budget_reservation_id=request.budget_reservation_id,
            maximum_sensitivity=request.maximum_sensitivity,
            expires_at=self.clock.now() + timedelta(seconds=30),
        )
        if self.mutate_route is not None:
            return self.mutate_route(route)
        return route


class OrderingCloudRouteAuthorizer(RecordingCloudRouteAuthorizer):
    def __init__(self, clock: FakeClock, events: list[str]) -> None:
        super().__init__(clock)
        self._events = events

    async def authorize(self, request: RouteAuthorizationRequest) -> RouteAuthorization:
        self._events.append("route.authorize")
        return await super().authorize(request)


class RecordingReasoningGateway:
    def __init__(
        self,
        budget: RecordingBudget,
        *,
        receipt_id: UUID = DEFAULT_PROVIDER_USAGE_RECEIPT_ID,
        fail_before_mark_sent: BaseException | None = None,
    ) -> None:
        self.budget = budget
        self.receipt_id = receipt_id
        self.fail_before_mark_sent = fail_before_mark_sent
        self.calls: list[GatewayCall] = []
        self.inside_send = False
        self.started = asyncio.Event()

    async def send(
        self,
        route: RouteAuthorization,
        consumption: RouteConsumption,
        redaction_receipt_id: UUID | None,
        invoke: Callable[[], Awaitable[dict[str, Any]]],
        observe: Callable[[dict[str, Any]], Awaitable[ProviderUsageObservation]],
    ) -> GatewayResult[dict[str, Any]]:
        if self.fail_before_mark_sent is not None:
            raise self.fail_before_mark_sent
        if type(redaction_receipt_id) is not UUID:
            raise TypeError("redaction receipt required")
        self.calls.append(GatewayCall(route, consumption, redaction_receipt_id))
        await self.budget.mark_sent(route.budget_reservation_id, route.attempt_id)
        self.started.set()
        self.inside_send = True
        try:
            value = await invoke()
            observation = await observe(value)
        finally:
            self.inside_send = False
        if (
            type(observation) is not ProviderUsageObservation
            or observation.reported_usage is None
            or observation.reported_usage.category != "llm"
        ):
            raise ProviderUsageUnknownError("provider_usage_invalid_unknown_overage")
        self.budget.record_exact_usage(route.attempt_id)
        return GatewayResult(value=value, provider_usage_receipt_id=self.receipt_id)


class OrderingReasoningGateway(RecordingReasoningGateway):
    def __init__(self, budget: RecordingBudget, events: list[str]) -> None:
        super().__init__(budget)
        self._events = events

    async def send(
        self,
        route: RouteAuthorization,
        consumption: RouteConsumption,
        redaction_receipt_id: UUID | None,
        invoke: Callable[[], Awaitable[dict[str, Any]]],
        observe: Callable[[dict[str, Any]], Awaitable[ProviderUsageObservation]],
    ) -> GatewayResult[dict[str, Any]]:
        self._events.append("gateway.send")
        return await super().send(route, consumption, redaction_receipt_id, invoke, observe)


@dataclass(frozen=True, slots=True)
class ReasoningCase:
    request: SearchReasoningInput
    body: bytes
    context: SearchReasoningAttemptContext
    authority: SearchReasoningAttemptExecutionAuthority
    route_authorizer: RecordingCloudRouteAuthorizer
    budget: RecordingBudget
    attempts: RecordingTurnAttempts
    gateway: RecordingReasoningGateway


def _excerpt() -> NormalizedSearchExcerpt:
    return NormalizedSearchExcerpt(
        schema_version="1.0",
        citation_id="cit_000000000000000000000001",
        source_commitment=_commitment("source-v1"),
        domain_commitment=_commitment("domain-v1"),
        normalized_text="The source says the current answer is bounded.",
        observed_at=NOW,
        valid_until=NOW + timedelta(minutes=10),
    )


def _commitment(key_id: str = KEY_ID) -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id=key_id,
        value_b64="A" * 43 + "=",
    )


def _request(
    *, turn_id: UUID = DEFAULT_TURN_ID, session_id: UUID = DEFAULT_SESSION_ID
) -> SearchReasoningInput:
    return SearchReasoningInput(
        turn_id=turn_id,
        session_id=session_id,
        locale="en",
        current_question="What is the current bounded answer?",
        excerpts=(_excerpt(),),
    )


def _response() -> dict[str, Any]:
    return {
        "id": "resp_search_reasoning_1",
        "status": "completed",
        "output": [
            {
                "id": "msg_search_reasoning_1",
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "annotations": [],
                        "text": (
                            '{"schema_version":"1.0","answer_text":"Bounded answer.",'
                            '"citation_ids":["cit_000000000000000000000001"]}'
                        ),
                    }
                ],
            }
        ],
        "usage": {"input_tokens": 17, "output_tokens": 11},
    }


def _observe(_: dict[str, Any]) -> ProviderUsageObservation:
    return ProviderUsageObservation(
        reported_usage=LlmUsageUnits(category="llm", input_tokens=17, output_tokens=11),
        provider_response_identifier="resp_search_reasoning_1",
    )


class RecordingReasoningContextFactory:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.calls: list[SearchReasoningAttemptContext] = []

    def build(
        self,
        request: SearchReasoningInput,
        *,
        request_id: UUID,
        request_commitment: Commitment,
        input_bytes: int,
        input_units: int,
        redaction_receipt_id: UUID | None = None,
    ) -> SearchReasoningAttemptContext:
        self._events.append("context.build")
        context = SearchReasoningAttemptContext(
            request_id=request_id,
            household_id=UUID(int=204),
            subject_id=UUID(int=205),
            session_id=request.session_id,
            turn_id=request.turn_id,
            request_commitment=request_commitment,
            max_input_bytes=65_536,
            max_input_units=8_000,
            input_units=input_units,
            privacy_receipt_id=UUID(int=206),
            consent_receipt_ids=(UUID(int=207),),
            redaction_receipt_id=redaction_receipt_id or UUID(int=208),
            maximum_sensitivity=Sensitivity.HOUSEHOLD,
            month_key="2026-09",
            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=8_000, output_tokens=4_096),
        )
        assert input_bytes <= context.max_input_bytes
        self.calls.append(context)
        return context


class RecordingResponsesClient:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.payloads: list[dict[str, Any]] = []

    async def create(self, **payload: Any) -> dict[str, Any]:
        self._events.append("client.create")
        self.payloads.append(dict(payload))
        return _response()


class RecordingOpenAIClient:
    def __init__(self, events: list[str]) -> None:
        self.responses = RecordingResponsesClient(events)
        self.options: list[dict[str, Any]] = []

    def with_options(self, **options: Any) -> RecordingOpenAIClient:
        self.options.append(dict(options))
        return self


class RecordingSearchReasoningRedactionReceipts:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.calls: list[tuple[SearchReasoningInput, bytes, Commitment]] = []

    async def record(
        self,
        *,
        request: SearchReasoningInput,
        request_body: bytes,
        request_commitment: Commitment,
    ) -> UUID:
        self._events.append("redaction.record")
        self.calls.append((request, request_body, request_commitment))
        return UUID(int=208)


def _case(
    *,
    request: SearchReasoningInput | None = None,
    request_commitment: Commitment | None = None,
    mutate_route: Callable[[RouteAuthorization], RouteAuthorization] | None = None,
    fail_before_mark_sent: BaseException | None = None,
) -> ReasoningCase:
    clock = FakeClock(NOW)
    actual_request = request or _request()
    _, body = build_openai_search_reasoning_wire_request(actual_request)
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    route_authorizer = RecordingCloudRouteAuthorizer(clock, mutate_route=mutate_route)
    runner = AttemptRunner(route_authorizer, budget, attempts, clock)
    gateway = RecordingReasoningGateway(budget, fail_before_mark_sent=fail_before_mark_sent)
    context = SearchReasoningAttemptContext(
        request_id=UUID(int=203),
        household_id=UUID(int=204),
        subject_id=UUID(int=205),
        session_id=actual_request.session_id,
        turn_id=actual_request.turn_id,
        request_commitment=request_commitment
        or commit_private(ROOT, KEY_ID, "provider.request.cloud_reasoning", body),
        max_input_bytes=65_536,
        max_input_units=8_000,
        input_units=512,
        privacy_receipt_id=UUID(int=206),
        consent_receipt_ids=(UUID(int=207),),
        redaction_receipt_id=UUID(int=208),
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        month_key="2026-09",
        usage_ceiling=LlmUsageUnits(category="llm", input_tokens=8_000, output_tokens=4_096),
    )
    authority = SearchReasoningAttemptExecutionAuthority(
        runner=runner,
        gateway=gateway,
        context=context,
        commitment_root=ROOT,
    )
    return ReasoningCase(
        request=actual_request,
        body=body,
        context=context,
        authority=authority,
        route_authorizer=route_authorizer,
        budget=budget,
        attempts=attempts,
        gateway=gateway,
    )


@pytest.mark.asyncio
async def test_attempt_backed_reasoner_commits_second_pass_body_before_attempt_preparation() -> (
    None
):
    from tuntun_core.services.search.workflow import AttemptBackedSearchReasoner

    events: list[str] = []
    request = _request()
    _payload, body = build_openai_search_reasoning_wire_request(request)
    expected_commitment = commit_private(
        ROOT,
        KEY_ID,
        "provider.request.cloud_reasoning",
        body,
    )
    clock = FakeClock(NOW)
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    route_authorizer = OrderingCloudRouteAuthorizer(clock, events)
    runner = AttemptRunner(route_authorizer, budget, attempts, clock)
    gateway = OrderingReasoningGateway(budget, events)
    context_factory = RecordingReasoningContextFactory(events)
    redaction_receipts = RecordingSearchReasoningRedactionReceipts(events)
    client = RecordingOpenAIClient(events)

    answer = await AttemptBackedSearchReasoner(
        wire_request_builder=build_openai_search_reasoning_wire_request,
        reasoner_builder=lambda execution: OpenAISearchReasoner(
            client=client,
            execution=execution,
        ),
        attempt_runner=runner,
        gateway=gateway,
        context_factory=context_factory,
        redaction_receipts=redaction_receipts,
        commitment_root=ROOT,
        request_commitment_key_id=KEY_ID,
        id_factory=lambda: UUID(int=203),
        input_unit_counter=lambda _: 512,
    ).answer(request)

    assert answer.answer_text == "Bounded answer."
    assert context_factory.calls[0].request_commitment == expected_commitment
    assert redaction_receipts.calls == [(request, body, expected_commitment)]
    assert route_authorizer.requests[0].request_commitment == expected_commitment
    assert events == [
        "redaction.record",
        "context.build",
        "route.authorize",
        "gateway.send",
        "client.create",
    ]
    assert client.options == [{"max_retries": 0}]


@pytest.mark.asyncio
async def test_attempt_backed_reasoner_rejects_wire_body_mismatch_before_side_effects() -> None:
    from tuntun_core.services.search.workflow import AttemptBackedSearchReasoner

    events: list[str] = []
    clock = FakeClock(NOW)
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    route_authorizer = OrderingCloudRouteAuthorizer(clock, events)
    runner = AttemptRunner(route_authorizer, budget, attempts, clock)
    gateway = OrderingReasoningGateway(budget, events)
    context_factory = RecordingReasoningContextFactory(events)
    redaction_receipts = RecordingSearchReasoningRedactionReceipts(events)

    def mismatched_builder(request: SearchReasoningInput) -> tuple[dict[str, Any], bytes]:
        payload, body = build_openai_search_reasoning_wire_request(request)
        return payload, body + b" "

    def forbidden_reasoner(_execution: object) -> object:
        raise AssertionError("reasoner built after wire mismatch")

    with pytest.raises(PermissionError, match="search_reasoning_wire_body_mismatch"):
        await AttemptBackedSearchReasoner(
            wire_request_builder=mismatched_builder,
            reasoner_builder=forbidden_reasoner,  # type: ignore[arg-type]
            attempt_runner=runner,
            gateway=gateway,
            context_factory=context_factory,
            redaction_receipts=redaction_receipts,
            commitment_root=ROOT,
            request_commitment_key_id=KEY_ID,
        ).answer(_request())

    assert events == []
    assert redaction_receipts.calls == []
    assert context_factory.calls == []
    assert route_authorizer.requests == []
    assert budget.reservation_ids == []


@pytest.mark.asyncio
async def test_second_pass_uses_one_cloud_reasoning_attempt_and_gateway_send() -> None:
    case = _case()

    async def invoke() -> dict[str, Any]:
        assert case.gateway.inside_send is True
        return _response()

    result = await case.authority.execute(
        case.request,
        request_body=case.body,
        invoke=invoke,
        observe=_observe,
    )

    assert result == GatewayResult(value=_response(), provider_usage_receipt_id=UUID(int=90_001))
    assert len(case.route_authorizer.requests) == 1
    route_request = case.route_authorizer.requests[0]
    assert route_request.purpose == "cloud_reasoning"
    assert route_request.provider == "openai"
    assert route_request.model == "gpt-5.6-sol"
    assert route_request.request_commitment == case.context.request_commitment
    assert route_request.household_id == case.context.household_id
    assert route_request.subject_id == case.context.subject_id
    assert route_request.session_id == case.context.session_id
    assert route_request.turn_id == case.context.turn_id
    assert route_request.privacy_receipt_id == case.context.privacy_receipt_id
    assert route_request.consent_receipt_ids == case.context.consent_receipt_ids
    assert route_request.max_input_bytes == case.context.max_input_bytes
    assert route_request.max_input_units == case.context.max_input_units
    assert route_request.maximum_sensitivity == case.context.maximum_sensitivity
    assert case.budget.reservation_ids == [route_request.budget_reservation_id]
    assert case.attempts.tracked == case.attempts.completed
    assert case.gateway.calls == [
        GatewayCall(
            route=RouteAuthorization(
                authorization_id=UUID(int=30_002),
                request_id=route_request.request_id,
                attempt_id=route_request.attempt_id,
                purpose="cloud_reasoning",
                household_id=route_request.household_id,
                subject_id=route_request.subject_id,
                session_id=route_request.session_id,
                turn_id=route_request.turn_id,
                provider="openai",
                model="gpt-5.6-sol",
                request_commitment=route_request.request_commitment,
                max_input_bytes=route_request.max_input_bytes,
                max_input_units=route_request.max_input_units,
                privacy_receipt_id=route_request.privacy_receipt_id,
                consent_receipt_ids=route_request.consent_receipt_ids,
                budget_reservation_id=route_request.budget_reservation_id,
                maximum_sensitivity=route_request.maximum_sensitivity,
                expires_at=NOW + timedelta(seconds=30),
            ),
            consumption=RouteConsumption(
                request_id=route_request.request_id,
                attempt_id=route_request.attempt_id,
                purpose="cloud_reasoning",
                household_id=route_request.household_id,
                subject_id=route_request.subject_id,
                session_id=route_request.session_id,
                turn_id=route_request.turn_id,
                provider="openai",
                model="gpt-5.6-sol",
                request_commitment=route_request.request_commitment,
                input_bytes=len(case.body),
                input_units=case.context.input_units,
                consumed_at=NOW,
            ),
            redaction_receipt_id=case.context.redaction_receipt_id,
        )
    ]


@pytest.mark.asyncio
async def test_commitment_mismatch_fails_before_reservation_or_provider_send() -> None:
    case = _case(
        request_commitment=commit_private(
            ROOT,
            KEY_ID,
            "provider.request.cloud_reasoning",
            canonical_mapping_bytes({"tampered": True}),
        )
    )
    invoked = False

    async def invoke() -> dict[str, Any]:
        nonlocal invoked
        invoked = True
        return _response()

    with pytest.raises(PermissionError, match="search_reasoning_wire_commitment_mismatch"):
        await case.authority.execute(
            case.request,
            request_body=case.body,
            invoke=invoke,
            observe=_observe,
        )

    assert invoked is False
    assert case.route_authorizer.requests == []
    assert case.budget.reservation_ids == []
    assert case.attempts.tracked == []
    assert case.gateway.calls == []


@pytest.mark.asyncio
async def test_session_or_turn_mismatch_fails_before_reservation_or_provider_send() -> None:
    case = _case()
    wrong_request = _request(turn_id=case.request.turn_id, session_id=UUID(int=999))

    async def invoke() -> dict[str, Any]:
        raise AssertionError("network invoked after context mismatch")

    with pytest.raises(PermissionError, match="search_reasoning_context_mismatch"):
        await case.authority.execute(
            wrong_request,
            request_body=case.body,
            invoke=invoke,
            observe=_observe,
        )

    assert case.route_authorizer.requests == []
    assert case.budget.reservation_ids == []
    assert case.gateway.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("household_id", UUID(int=301)),
        ("subject_id", UUID(int=302)),
        ("session_id", UUID(int=303)),
        ("privacy_receipt_id", UUID(int=305)),
        ("consent_receipt_ids", (UUID(int=306),)),
        ("request_commitment", _commitment("different-key")),
    ),
)
async def test_route_binding_mismatch_releases_before_provider_send(
    field: str,
    value: object,
) -> None:
    case = _case(mutate_route=lambda route: route.model_copy(update={field: value}))

    async def invoke() -> dict[str, Any]:
        raise AssertionError("network invoked after route binding mismatch")

    with pytest.raises(PermissionError, match="search_reasoning_route_binding_mismatch"):
        await case.authority.execute(
            case.request,
            request_body=case.body,
            invoke=invoke,
            observe=_observe,
        )

    assert len(case.route_authorizer.requests) == 1
    assert case.gateway.calls == []
    assert set(case.budget.released_pairs) == case.budget.terminal_pairs
    assert case.budget.conservative_settlements == []
    assert case.attempts.tracked == case.attempts.completed


@pytest.mark.asyncio
async def test_invalid_usage_observation_settles_sent_attempt_without_receipt() -> None:
    case = _case()

    async def invoke() -> dict[str, Any]:
        return _response()

    def observe_bad_usage(_: dict[str, Any]) -> ProviderUsageObservation:
        return ProviderUsageObservation(
            reported_usage=WebSearchUsageUnits(
                category="web_search",
                input_tokens=1,
                output_tokens=1,
                web_search_calls=1,
            ),
            provider_response_identifier="resp_wrong_usage",
        )

    with pytest.raises(PermissionError, match="search_reasoning_usage_mismatch"):
        await case.authority.execute(
            case.request,
            request_body=case.body,
            invoke=invoke,
            observe=observe_bad_usage,
        )

    assert len(case.gateway.calls) == 1
    assert case.budget.released_pairs == set()
    assert case.budget.conservative_settlements == case.budget.reservation_ids
    assert case.attempts.tracked == case.attempts.completed


@pytest.mark.asyncio
async def test_retryable_never_sent_failure_is_not_retried() -> None:
    case = _case(fail_before_mark_sent=TransientProviderError(503, "never_sent", "connect_failed"))

    async def invoke() -> dict[str, Any]:
        raise AssertionError("gateway failed before provider invocation")

    with pytest.raises(TransientProviderError, match="connect_failed"):
        await case.authority.execute(
            case.request,
            request_body=case.body,
            invoke=invoke,
            observe=_observe,
        )

    assert len(case.route_authorizer.requests) == 1
    assert case.gateway.calls == []
    assert set(case.budget.released_pairs) == case.budget.terminal_pairs
    assert case.attempts.tracked == case.attempts.completed


@pytest.mark.asyncio
async def test_cancellation_after_gateway_send_settles_attempt() -> None:
    case = _case()

    async def invoke() -> dict[str, Any]:
        await asyncio.Future()
        raise AssertionError("unreachable")

    task = asyncio.create_task(
        case.authority.execute(
            case.request,
            request_body=case.body,
            invoke=invoke,
            observe=_observe,
        )
    )
    await asyncio.wait_for(case.gateway.started.wait(), timeout=10)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert len(case.gateway.calls) == 1
    assert case.budget.released_pairs == set()
    assert case.budget.conservative_settlements == case.budget.reservation_ids
    assert case.attempts.tracked == case.attempts.completed
