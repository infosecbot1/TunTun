from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment
from tuntun_contracts.search import SearchRouteAuthorization, WebModeDecision
from tuntun_core.services.personalized_turn_context import (
    ProviderTurnContext,
    provider_messages_sha256,
)
from tuntun_core.workflows.conversation import (
    BaselineNoWebBranch,
    ControlledSearchAnswerBranch,
    ControlledSearchPlannedBranch,
    LinearConversationEngine,
    OfflineOnlyBranch,
    ProviderEgressAuthorizer,
    TurnOutcome,
    TurnRequest,
)
from tuntun_core.workflows.langgraph_adapter import LangGraphConversationEngine

EngineKind = Literal["linear", "langgraph"]
_HOUSEHOLD_ID = UUID(int=701)
_SUBJECT_ID = UUID(int=702)
_SESSION_ID = UUID(int=703)
_CONSENT_RECEIPT_ID = UUID(int=704)
_SEARCH_ROUTE_AUTHORIZATION_ID = UUID(int=705)
_SEARCH_REQUEST_ID = UUID(int=706)
_SEARCH_ATTEMPT_ID = UUID(int=707)
_SEARCH_BUDGET_RESERVATION_ID = UUID(int=708)
_SEARCH_IDEMPOTENCY_KEY = UUID(int=709)
_CITATION_ID = "cit_000000000000000000000001"


def _provider_context() -> ProviderTurnContext:
    messages = (
        {"role": "system", "content": "private-system-instruction"},
        {"role": "user", "content": "private-current-question"},
    )
    return ProviderTurnContext(
        messages=messages,
        reply_mode="en",
        prompt_bundle_sha256="a" * 64,
        provider_messages_sha256=provider_messages_sha256(messages),
    )


def _commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="test-search-wire",
        value_b64="A" * 43 + "=",
    )


def _controlled_route(turn_id: UUID) -> SearchRouteAuthorization:
    return SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=_SEARCH_ROUTE_AUTHORIZATION_ID,
        request_id=_SEARCH_REQUEST_ID,
        attempt_id=_SEARCH_ATTEMPT_ID,
        household_id=_HOUSEHOLD_ID,
        subject_id=_SUBJECT_ID,
        subject_authority_generation=1,
        session_id=_SESSION_ID,
        turn_id=turn_id,
        experimental_parent_capability_id=None,
        pass_number=1,
        consent_receipt_id=_CONSENT_RECEIPT_ID,
        consent_generation=1,
        privacy_generation=1,
        purpose="web_search",
        provider="openai",
        model="gpt-5.6-sol",
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version="pricing-v1",
        citation_review_version="citation-review-v1",
        source_cap=8,
        pass_cap=1,
        budget_reservation_id=_SEARCH_BUDGET_RESERVATION_ID,
        idempotency_key=_SEARCH_IDEMPOTENCY_KEY,
        request_commitment=_commitment(),
        issued_at=_Clock().now(),
        expires_at=_Clock().now().replace(second=20),
    )


def _decision(
    *,
    route: SearchRouteAuthorization | None = None,
    offline: bool = False,
) -> WebModeDecision:
    return WebModeDecision(
        schema_version="1.0",
        cloud_state="OFFLINE_ONLY" if offline else "ONLINE_ALLOWED",
        web_mode="controlled" if route is not None else "no_web",
        reason_code="offline_only" if offline else "test_search_decision",
        reasoning_route_allowed=not offline,
        search_authorization=route,
    )


@dataclass(frozen=True, slots=True)
class _ConsentEvidence:
    receipt_id: UUID


@dataclass(frozen=True, slots=True)
class _RouteDraft:
    household_id: UUID = _HOUSEHOLD_ID
    subject_id: UUID | None = _SUBJECT_ID
    session_id: UUID = _SESSION_ID
    required_consent_purposes: tuple[str, ...] = ("cloud_reasoning",)
    consent_receipt_ids: tuple[UUID, ...] = ()

    def with_consent_receipt_ids(self, receipt_ids: tuple[UUID, ...]) -> _RouteDraft:
        return replace(self, consent_receipt_ids=receipt_ids)

    def to_route_authorization_request(self) -> _RouteDraft:
        return self


class _Clock:
    def now(self) -> datetime:
        return datetime(2026, 9, 6, tzinfo=UTC)


class _RouteDraftSource:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def provider_route_draft(self, context: ProviderTurnContext) -> _RouteDraft:
        assert context == _provider_context()
        self._events.append("baseline.draft")
        return _RouteDraft()


class _ConsentEvidenceReader:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def require(
        self,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        purposes: tuple[str, ...],
        now: datetime,
    ) -> tuple[_ConsentEvidence, ...]:
        assert (household_id, subject_id, session_id) == (
            _HOUSEHOLD_ID,
            _SUBJECT_ID,
            _SESSION_ID,
        )
        assert purposes == ("cloud_reasoning",)
        assert now == _Clock().now()
        self._events.append("baseline.consent")
        return (_ConsentEvidence(_CONSENT_RECEIPT_ID),)


class _RouteAuthorizer:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def authorize(self, request: object) -> object:
        assert type(request) is _RouteDraft
        assert request.consent_receipt_ids == (_CONSENT_RECEIPT_ID,)
        self._events.append("baseline.authorize")
        return object()


class _RouteBinder:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def bind_route_authorization(
        self,
        context: ProviderTurnContext,
        authorization: object,
    ) -> ProviderTurnContext:
        assert context == _provider_context()
        assert type(authorization) is object
        self._events.append("baseline.bind")
        return context


def _provider_egress(events: list[str]) -> ProviderEgressAuthorizer:
    return ProviderEgressAuthorizer(
        route_drafts=_RouteDraftSource(events),
        consent_evidence=_ConsentEvidenceReader(events),
        route_authorizer=_RouteAuthorizer(events),
        binder=_RouteBinder(events),
        clock=_Clock(),
    )


class _ContextProvider:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def prepare(self, turn_id: UUID, transcript: object) -> ProviderTurnContext:
        assert type(turn_id) is UUID
        assert transcript == "private-transcript"
        self._events.append("context.prepare")
        return _provider_context()


class _Ports:
    def __init__(self, events: list[str], expected_answer: str) -> None:
        self._events = events
        self._expected_answer = expected_answer

    async def start(self, turn_id: UUID) -> None:
        assert type(turn_id) is UUID
        self._events.append("start")

    async def transcribe(self, wav_bytes: bytes) -> object:
        assert wav_bytes == b"private-audio"
        self._events.append("transcribe")
        return "private-transcript"

    async def generate(self, context: ProviderTurnContext) -> str:
        assert context == _provider_context()
        self._events.append("baseline.generate")
        return "baseline-answer"

    async def synthesize(self, answer: str) -> bytes:
        assert answer == self._expected_answer
        self._events.append("synthesize")
        return b"private-pcm"

    async def play(self, turn_id: UUID, pcm: bytes) -> None:
        assert type(turn_id) is UUID
        assert pcm == b"private-pcm"
        self._events.append("play")

    async def finish(self, turn_id: UUID) -> None:
        assert type(turn_id) is UUID
        self._events.append("finish")


class _FailingBaselinePorts(_Ports):
    async def generate(self, context: ProviderTurnContext) -> str:
        assert context == _provider_context()
        self._events.append("baseline.generate")
        raise RuntimeError("baseline-generation-failed")


class _BlockingBaselinePorts(_Ports):
    def __init__(self, events: list[str]) -> None:
        super().__init__(events, "unreachable")
        self.generate_started = asyncio.Event()
        self.release_generate = asyncio.Event()

    async def generate(self, context: ProviderTurnContext) -> str:
        assert context == _provider_context()
        self._events.append("baseline.generate.start")
        self.generate_started.set()
        await self.release_generate.wait()
        self._events.append("baseline.generate.finish")
        return "baseline-answer"


class _SearchBranch:
    def __init__(
        self,
        events: list[str],
        mode: Literal["baseline", "controlled", "offline"],
        *,
        block_answer: bool = False,
        release_on_close: bool = False,
    ) -> None:
        self._events = events
        self._mode = mode
        self.answer_started = asyncio.Event()
        self.release_answer = asyncio.Event()
        self._block_answer = block_answer
        self._release_on_close = release_on_close
        self.close_calls: list[tuple[UUID, str]] = []

    async def decide(self, turn_id: UUID, context: ProviderTurnContext) -> object:
        assert type(turn_id) is UUID
        assert context == _provider_context()
        self._events.append("search.decide")
        if self._mode == "baseline":
            return BaselineNoWebBranch(decision=_decision())
        if self._mode == "offline":
            return OfflineOnlyBranch(
                decision=_decision(offline=True),
                local_outcome="offline-only-answer",
            )
        route = _controlled_route(turn_id)
        return ControlledSearchPlannedBranch(
            decision=_decision(route=route),
            route=route,
            request_intent=object(),
        )

    async def answer(
        self,
        turn_id: UUID,
        plan: ControlledSearchPlannedBranch,
    ) -> ControlledSearchAnswerBranch:
        assert type(turn_id) is UUID
        assert plan.route.route_authorization_id == _SEARCH_ROUTE_AUTHORIZATION_ID
        self._events.append("search.answer")
        self.answer_started.set()
        if self._block_answer:
            await self.release_answer.wait()
        return ControlledSearchAnswerBranch(
            decision=plan.decision,
            answer_text="controlled-answer",
            citation_ids=(_CITATION_ID,),
            decision_code="answered_with_citations",
            accepted_source_count=1,
            first_pass_response_commitment=_commitment(),
        )

    async def close_turn(self, turn_id: UUID, reason: str) -> None:
        self._events.append(f"search.close.{reason}")
        self.close_calls.append((turn_id, reason))
        if self._release_on_close:
            self.release_answer.set()


class _LateClosingSearchBranch(_SearchBranch):
    def __init__(self, events: list[str], closed: dict[str, bool]) -> None:
        super().__init__(events, "controlled")
        self._closed = closed

    async def answer(
        self,
        turn_id: UUID,
        plan: ControlledSearchPlannedBranch,
    ) -> str:
        answer = await super().answer(turn_id, plan)
        self._closed["value"] = True
        return answer


class _BlockingCloseSearchBranch(_SearchBranch):
    def __init__(self, events: list[str]) -> None:
        super().__init__(events, "controlled", block_answer=True)
        self.close_started = asyncio.Event()
        self.release_close = asyncio.Event()
        self.close_finished_count = 0
        self.close_cancelled_count = 0

    async def close_turn(self, turn_id: UUID, reason: str) -> None:
        self._events.append(f"search.close.{reason}.start")
        self.close_calls.append((turn_id, reason))
        self.close_started.set()
        try:
            await self.release_close.wait()
        except asyncio.CancelledError:
            self.close_cancelled_count += 1
            self._events.append(f"search.close.{reason}.cancelled")
            raise
        self.close_finished_count += 1
        self._events.append(f"search.close.{reason}.finish")


def _engine(
    kind: EngineKind,
    *,
    events: list[str],
    search: _SearchBranch,
    expected_answer: str,
) -> LinearConversationEngine | LangGraphConversationEngine:
    kwargs = {
        "context_provider": _ContextProvider(events),
        "provider_egress": _provider_egress(events),
        "controlled_search": search,
    }
    ports = _Ports(events, expected_answer)
    if kind == "linear":
        return LinearConversationEngine(ports, **kwargs)
    return LangGraphConversationEngine(ports, **kwargs)


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("linear", "langgraph"))
async def test_no_web_online_preserves_existing_baseline_order(kind: EngineKind) -> None:
    events: list[str] = []
    search = _SearchBranch(events, "baseline")
    engine = _engine(
        kind,
        events=events,
        search=search,
        expected_answer="baseline-answer",
    )

    outcome = await engine.run(TurnRequest(uuid4(), b"private-audio"))

    assert outcome == TurnOutcome(spoken=True)
    assert events == [
        "start",
        "transcribe",
        "context.prepare",
        "search.decide",
        "baseline.draft",
        "baseline.consent",
        "baseline.authorize",
        "baseline.bind",
        "baseline.generate",
        "synthesize",
        "play",
        "finish",
    ]
    assert search.close_calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("linear", "langgraph"))
async def test_controlled_search_never_mints_baseline_reasoning_route(kind: EngineKind) -> None:
    events: list[str] = []
    search = _SearchBranch(events, "controlled")
    engine = _engine(
        kind,
        events=events,
        search=search,
        expected_answer="controlled-answer",
    )

    outcome = await engine.run(TurnRequest(uuid4(), b"private-audio"))

    assert outcome == TurnOutcome(spoken=True, citation_ids=(_CITATION_ID,))
    assert events == [
        "start",
        "transcribe",
        "context.prepare",
        "search.decide",
        "search.answer",
        "synthesize",
        "play",
        "finish",
    ]
    assert search.close_calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("linear", "langgraph"))
async def test_offline_only_skips_all_cloud_egress(kind: EngineKind) -> None:
    events: list[str] = []
    search = _SearchBranch(events, "offline")
    engine = _engine(
        kind,
        events=events,
        search=search,
        expected_answer="unreachable",
    )

    outcome = await engine.run(TurnRequest(uuid4(), b"private-audio"))

    assert outcome == TurnOutcome(
        spoken=False,
        route="offline",
        local_outcome="offline-only-answer",
    )
    assert events == ["start", "transcribe", "context.prepare", "search.decide", "finish"]
    assert search.close_calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("linear", "langgraph"))
async def test_controlled_search_cleanup_on_cancel(kind: EngineKind) -> None:
    events: list[str] = []
    search = _SearchBranch(events, "controlled", block_answer=True)
    engine = _engine(
        kind,
        events=events,
        search=search,
        expected_answer="unreachable",
    )
    turn_id = uuid4()
    running = asyncio.create_task(engine.run(TurnRequest(turn_id, b"private-audio")))
    await asyncio.wait_for(search.answer_started.wait(), timeout=1)

    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running

    assert search.close_calls == [(turn_id, "cancel")]
    assert events == [
        "start",
        "transcribe",
        "context.prepare",
        "search.decide",
        "search.answer",
        "search.close.cancel",
        "finish",
    ]


@pytest.mark.asyncio
async def test_linear_controlled_search_close_turn_survives_repeated_task_cancellation() -> None:
    events: list[str] = []
    search = _BlockingCloseSearchBranch(events)
    engine = _engine(
        "linear",
        events=events,
        search=search,
        expected_answer="unreachable",
    )
    turn_id = uuid4()
    running = asyncio.create_task(engine.run(TurnRequest(turn_id, b"private-audio")))
    await asyncio.wait_for(search.answer_started.wait(), timeout=1)

    running.cancel()
    await asyncio.wait_for(search.close_started.wait(), timeout=1)
    running.cancel()
    await asyncio.sleep(0)
    search.release_close.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(running, timeout=1)

    assert search.close_calls == [(turn_id, "cancel")]
    assert search.close_cancelled_count == 0
    assert search.close_finished_count == 1
    assert events == [
        "start",
        "transcribe",
        "context.prepare",
        "search.decide",
        "search.answer",
        "search.close.cancel.start",
        "search.close.cancel.finish",
        "finish",
    ]


@pytest.mark.asyncio
async def test_langgraph_explicit_cancel_after_baseline_branch_does_not_close_search() -> None:
    events: list[str] = []
    search = _SearchBranch(events, "baseline")
    ports = _BlockingBaselinePorts(events)
    engine = LangGraphConversationEngine(
        ports,
        context_provider=_ContextProvider(events),
        provider_egress=_provider_egress(events),
        controlled_search=search,
    )
    turn_id = uuid4()
    running = asyncio.create_task(engine.run(TurnRequest(turn_id, b"private-audio")))
    await asyncio.wait_for(ports.generate_started.wait(), timeout=1)

    await engine.cancel(turn_id)
    ports.release_generate.set()
    outcome = await asyncio.wait_for(running, timeout=1)

    assert outcome == TurnOutcome(spoken=False)
    assert search.close_calls == []
    assert events == [
        "start",
        "transcribe",
        "context.prepare",
        "search.decide",
        "baseline.draft",
        "baseline.consent",
        "baseline.authorize",
        "baseline.bind",
        "baseline.generate.start",
        "baseline.generate.finish",
        "finish",
    ]


@pytest.mark.asyncio
async def test_langgraph_explicit_cancel_closes_blocked_search_once() -> None:
    events: list[str] = []
    search = _SearchBranch(
        events,
        "controlled",
        block_answer=True,
        release_on_close=True,
    )
    engine = _engine(
        "langgraph",
        events=events,
        search=search,
        expected_answer="unreachable",
    )
    assert type(engine) is LangGraphConversationEngine
    turn_id = uuid4()
    running = asyncio.create_task(engine.run(TurnRequest(turn_id, b"private-audio")))
    await asyncio.wait_for(search.answer_started.wait(), timeout=1)

    await asyncio.gather(engine.cancel(turn_id), engine.cancel(turn_id))
    outcome = await asyncio.wait_for(running, timeout=1)

    assert outcome == TurnOutcome(spoken=False)
    assert search.close_calls == [(turn_id, "cancel")]
    assert events == [
        "start",
        "transcribe",
        "context.prepare",
        "search.decide",
        "search.answer",
        "search.close.cancel",
        "finish",
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("linear", "langgraph"))
async def test_no_web_failure_does_not_close_nonexistent_search_turn(
    kind: EngineKind,
) -> None:
    events: list[str] = []
    search = _SearchBranch(events, "baseline")
    ports = _FailingBaselinePorts(events, "unreachable")
    kwargs = {
        "context_provider": _ContextProvider(events),
        "provider_egress": _provider_egress(events),
        "controlled_search": search,
    }
    engine: LinearConversationEngine | LangGraphConversationEngine
    if kind == "linear":
        engine = LinearConversationEngine(ports, **kwargs)
    else:
        engine = LangGraphConversationEngine(ports, **kwargs)

    with pytest.raises(RuntimeError, match="baseline-generation-failed"):
        await engine.run(TurnRequest(uuid4(), b"private-audio"))

    assert search.close_calls == []
    assert events == [
        "start",
        "transcribe",
        "context.prepare",
        "search.decide",
        "baseline.draft",
        "baseline.consent",
        "baseline.authorize",
        "baseline.bind",
        "baseline.generate",
        "finish",
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("linear", "langgraph"))
async def test_late_controlled_answer_is_discarded_and_closed(kind: EngineKind) -> None:
    events: list[str] = []
    closed = {"value": False}
    search = _LateClosingSearchBranch(events, closed)
    ports = _Ports(events, "unreachable")
    kwargs = {
        "context_provider": _ContextProvider(events),
        "provider_egress": _provider_egress(events),
        "controlled_search": search,
        "accepts_results": lambda _: not closed["value"],
    }
    engine: LinearConversationEngine | LangGraphConversationEngine
    if kind == "linear":
        engine = LinearConversationEngine(ports, **kwargs)
    else:
        engine = LangGraphConversationEngine(ports, **kwargs)
    turn_id = uuid4()

    outcome = await engine.run(TurnRequest(turn_id, b"private-audio"))

    assert outcome == TurnOutcome(spoken=False)
    assert search.close_calls == [(turn_id, "cancel")]
    assert events == [
        "start",
        "transcribe",
        "context.prepare",
        "search.decide",
        "search.answer",
        "search.close.cancel",
        "finish",
    ]
