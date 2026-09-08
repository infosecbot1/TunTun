from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import TtsUsageUnits
from tuntun_contracts.provider import ProviderResponse, ProviderResponseReceipt, RouteAuthorization
from tuntun_contracts.speech import AuthorizedSynthesisRequest, SpeechChunk
from tuntun_core.services.providers.attempts import (
    AttemptAuthorizationContext,
    AttemptRunner,
    AttemptTemplate,
)
from tuntun_core.services.providers.consent_guard import ConsentEvidence
from tuntun_core.services.providers.output_pipeline import (
    OutputContext,
    OutputPipeline,
    SanitizedTtsSegment,
    TtsSegmentAttempt,
)
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_core.services.providers.tts_wire import build_openai_tts_wire_request
from tuntun_testing.fake_clock import FakeClock
from tuntun_testing.fake_providers import (
    RecordingBudget,
    RecordingRouteAuthorizer,
    RecordingTurnAttempts,
)


def _commitment(fill: str = "A") -> Commitment:
    value_b64 = "A" * 43 + "=" if fill == "A" else "AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI="
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="route-hmac-v1",
        value_b64=value_b64,
    )


def _route(request_id: UUID, turn_id: UUID) -> RouteAuthorization:
    return RouteAuthorization(
        authorization_id=uuid4(),
        request_id=request_id,
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=uuid4(),
        subject_id=uuid4(),
        session_id=uuid4(),
        turn_id=turn_id,
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=_commitment(),
        max_input_bytes=32_000,
        max_input_units=8_000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(uuid4(),),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=datetime(2026, 8, 27, tzinfo=UTC),
    )


@dataclass(slots=True)
class Captures:
    output_dlp_calls: int = 0
    tts_consent_checks: int = 0
    provider_response_receipts: int = 0
    dlp_inputs: list[str] | None = None
    tts_languages: list[str] | None = None
    dlp_receipt_ids: list[UUID] | None = None
    tts_request_ids: list[UUID] | None = None
    privacy_order: list[str] | None = None
    pcm_chunk_sizes: list[int] | None = None
    pcm_segment_totals: list[int] | None = None

    def __post_init__(self) -> None:
        self.dlp_inputs = []
        self.tts_languages = []
        self.dlp_receipt_ids = []
        self.tts_request_ids = []
        self.privacy_order = []
        self.pcm_chunk_sizes = []
        self.pcm_segment_totals = []


class Dlp:
    def __init__(self, captures: Captures) -> None:
        self.captures = captures

    async def sanitize_output(self, text: str, turn_id: UUID):
        del turn_id
        self.captures.output_dlp_calls += 1
        assert self.captures.dlp_inputs is not None
        assert self.captures.privacy_order is not None
        self.captures.dlp_inputs.append(text)
        self.captures.privacy_order.append(f"dlp:{text}")
        receipt_id = uuid4()
        assert self.captures.dlp_receipt_ids is not None
        self.captures.dlp_receipt_ids.append(receipt_id)
        return SanitizedTtsSegment(
            text=text,
            redaction_receipt_id=receipt_id,
            output_commitment=_commitment(),
            removed_categories=(),
            policy_version="test-redaction-v1",
            maximum_sensitivity=Sensitivity.HOUSEHOLD,
        )


class Consent:
    def __init__(self, captures: Captures) -> None:
        self.captures = captures

    async def require(self, household_id, subject_id, session_id, purposes, now):
        del now
        assert purposes == ("cloud_tts",)
        self.captures.tts_consent_checks += 1
        assert self.captures.privacy_order is not None
        self.captures.privacy_order.append("consent")
        return (
            ConsentEvidence(
                receipt_id=uuid4(),
                household_id=household_id,
                subject_id=subject_id,
                session_id=None if subject_id is not None else session_id,
                purpose="cloud_tts",
                expires_at=None,
            ),
        )


class Segmenter:
    def sentences(self, text: str, *, max_chars: int, max_segments: int) -> tuple[str, ...]:
        del max_chars, max_segments
        return tuple(part.strip() for part in text.split(".") if part.strip())


class ResponseReceipts:
    def __init__(self, captures: Captures) -> None:
        self.captures = captures
        self.verified: VerifiedProviderResponseReceipt | None = None

    async def record(self, route, turn, *, provider_usage_receipt_id):
        del provider_usage_receipt_id
        self.captures.provider_response_receipts += 1
        receipt = ProviderResponseReceipt(
            receipt_id=uuid4(),
            request_id=route.request_id,
            attempt_id=route.attempt_id,
            authorization_id=route.authorization_id,
            household_id=route.household_id,
            subject_id=route.subject_id,
            session_id=route.session_id,
            turn_id=route.turn_id,
            provider=route.provider,
            model=route.model,
            output_schema_version="assistant-turn-v1",
            response_commitment=_commitment(),
            receipt_hmac_key_id="provider-response-v1",
            receipt_hmac_b64="A" * 43 + "=",
            produced_at=datetime(2026, 8, 27, tzinfo=UTC),
        )
        self.verified = VerifiedProviderResponseReceipt(receipt)
        return receipt

    async def require_exact(self, receipt_id, route, turn, *, provider_usage_receipt_id):
        del receipt_id, route, turn, provider_usage_receipt_id
        assert self.verified is not None
        return self.verified


class TemplateFactory:
    def __init__(
        self,
        captures: Captures,
        *,
        prepared_contexts: list[AttemptAuthorizationContext] | None = None,
        bind_consent: bool = True,
        bind_redaction: bool = True,
    ) -> None:
        self.captures = captures
        self.prepared_contexts = prepared_contexts
        self.bind_consent = bind_consent
        self.bind_redaction = bind_redaction

    def tts_segment(
        self,
        context: OutputContext,
        redaction: SanitizedTtsSegment,
        index: int,
        count: int,
        consent_receipt_ids: tuple[UUID, ...],
        language: Literal["en", "hi", "hinglish"],
    ):
        assert language in {"en", "hi", "hinglish"}
        assert self.captures.tts_languages is not None
        self.captures.tts_languages.append(language)
        text = redaction.text
        dlp_receipt_id = redaction.redaction_receipt_id
        commitment = redaction.output_commitment if self.bind_redaction else _commitment("B")
        _, provider_body = build_openai_tts_wire_request(text=text, model="tts-1")
        request_id = uuid4()
        assert self.captures.tts_request_ids is not None
        self.captures.tts_request_ids.append(request_id)
        template = AttemptTemplate(
            request_id=request_id,
            purpose="cloud_tts",
            household_id=context.household_id,
            subject_id=context.subject_id,
            session_id=context.session_id,
            turn_id=context.turn_id,
            provider="openai",
            model="tts-1",
            request_commitment=commitment,
            max_input_bytes=len(provider_body),
            max_input_units=len(text),
            input_bytes=len(provider_body),
            input_units=len(text),
            privacy_receipt_id=(dlp_receipt_id if self.prepared_contexts is not None else uuid4()),
            consent_receipt_ids=(consent_receipt_ids if self.bind_consent else (uuid4(),)),
            maximum_sensitivity=Sensitivity.HOUSEHOLD,
            month_key="2026-08",
            category="tts",
            usage_ceiling=TtsUsageUnits(category="tts", characters=len(text)),
        )

        async def prepare(context: AttemptAuthorizationContext) -> UUID:
            assert self.prepared_contexts is not None
            self.prepared_contexts.append(context)
            return uuid4()

        return TtsSegmentAttempt(
            template=template,
            text=text,
            text_commitment=commitment,
            segment_index=index,
            segment_count=count,
            language=language,
            dlp_receipt_id=dlp_receipt_id,
            authorization_preparer=(prepare if self.prepared_contexts is not None else None),
        )


class StreamingTts:
    def __init__(self, captures: Captures, budget: RecordingBudget) -> None:
        self.captures = captures
        self.budget = budget
        self.second_chunk_requested = False
        self.allow_second = False

    def synthesize(self, request: AuthorizedSynthesisRequest):
        async def source():
            assert request.route.attempt_id != request.route.authorization_id
            await self.budget.mark_sent(
                request.route.budget_reservation_id,
                request.route.attempt_id,
            )
            first = b"a" * min(65_536, max(1, len(request.text.encode())))
            self.captures.pcm_chunk_sizes.append(len(first))
            self.captures.pcm_segment_totals.append(len(first))
            yield SpeechChunk(request_id=request.request_id, sequence=0, pcm=first, final=False)
            self.budget.record_exact_usage(request.route.attempt_id)
            yield SpeechChunk(request_id=request.request_id, sequence=1, pcm=b"", final=True)

        return source()


class ProposalHandler:
    def __init__(self, captures: Captures, *, fail: bool = False) -> None:
        self.captures = captures
        self.fail = fail
        self.calls: list[tuple[object, OutputContext]] = []

    async def stage(self, output: object, context: OutputContext) -> None:
        assert self.captures.output_dlp_calls == 0
        assert self.captures.tts_consent_checks == 0
        assert self.captures.pcm_chunk_sizes == []
        self.calls.append((output, context))
        if self.fail:
            raise RuntimeError("private-proposal-staging-detail")


def _proposal_response(route: RouteAuthorization) -> ProviderResponse:
    turn = AssistantTurn(
        answer_text="I can remember that and prepare a timer.",
        answer_language="hinglish",
        memory_proposals=(
            {
                "kind": "remember_preference",
                "subject_ref": "subject:current",
                "category": "answer_style",
                "key": "detail",
                "value": "brief",
                "confidence_micros": 900_000,
                "reason": "speaker requested it",
            },
        ),
        action_proposals=(
            {
                "kind": "timer_create",
                "duration_seconds": 60,
                "label": "tea",
                "confidence_micros": 900_000,
                "reason": "speaker requested it",
            },
        ),
        uncertainty_micros=100_000,
    )
    return ProviderResponse(
        request_id=route.request_id,
        text=turn.model_dump_json(),
        language="hinglish",
        provider_usage_receipt_id=uuid4(),
    )


def _pipeline_with_proposal_handler(
    handler: ProposalHandler,
) -> tuple[OutputPipeline, Captures, RecordingBudget, RecordingTurnAttempts]:
    captures = handler.captures
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)
    return (
        OutputPipeline(
            Dlp(captures),
            Consent(captures),
            runner,
            Segmenter(),
            TemplateFactory(captures),
            StreamingTts(captures, budget),
            ResponseReceipts(captures),
            clock,
            proposal_handler=handler,
        ),
        captures,
        budget,
        attempts,
    )


@pytest.fixture
def output_pipeline_case():
    captures = Captures()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)
    pipeline = OutputPipeline(
        Dlp(captures),
        Consent(captures),
        runner,
        Segmenter(),
        TemplateFactory(captures),
        StreamingTts(captures, budget),
        ResponseReceipts(captures),
        clock,
    )
    turn_id = uuid4()
    route = _route(uuid4(), turn_id)
    turn = AssistantTurn(
        answer_text="One. Two. Three.",
        answer_language="hinglish",
        memory_proposals=(),
        action_proposals=(),
        uncertainty_micros=0,
    )
    response = ProviderResponse(
        request_id=route.request_id,
        text=turn.model_dump_json(),
        language="hinglish",
        provider_usage_receipt_id=uuid4(),
    )
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=turn_id,
    )
    return pipeline, captures, response, route, context, budget, attempts


@pytest.mark.asyncio
async def test_each_tts_segment_rechecks_dlp_consent_and_gets_fresh_attempt(
    output_pipeline_case,
) -> None:
    pipeline, captures, response, route, context, budget, attempts = output_pipeline_case

    validated = await pipeline.validate(response, route)
    chunks = [chunk async for chunk in pipeline.synthesize(validated, context)]

    assert chunks
    assert captures.output_dlp_calls == 3
    assert captures.dlp_inputs == ["One", "Two", "Three"]
    assert captures.privacy_order == [
        "consent",
        "dlp:One",
        "consent",
        "dlp:Two",
        "consent",
        "dlp:Three",
    ]
    assert captures.tts_languages == ["hinglish", "hinglish", "hinglish"]
    assert captures.dlp_receipt_ids is not None
    assert len(set(captures.dlp_receipt_ids)) == 3
    assert captures.tts_request_ids is not None
    assert len(set(captures.tts_request_ids)) == 3
    assert captures.tts_consent_checks == 3
    assert len(set(budget.reservation_ids)) == 3
    assert len(set(attempt[2] for attempt in attempts.tracked)) == 3
    assert captures.provider_response_receipts == 1
    assert all(chunk_size <= 65_536 for chunk_size in captures.pcm_chunk_sizes)
    assert all(total <= 8_388_608 for total in captures.pcm_segment_totals)


@pytest.mark.asyncio
async def test_tts_segment_prepares_reservation_bound_privacy_route_before_authorization() -> None:
    captures = Captures()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    authority = RecordingRouteAuthorizer(clock)
    prepared_contexts: list[AttemptAuthorizationContext] = []
    pipeline = OutputPipeline(
        Dlp(captures),
        Consent(captures),
        AttemptRunner(authority, budget, attempts, clock),
        Segmenter(),
        TemplateFactory(captures, prepared_contexts=prepared_contexts),
        StreamingTts(captures, budget),
        ResponseReceipts(captures),
        clock,
    )
    turn_id = uuid4()
    route = _route(uuid4(), turn_id)
    response = ProviderResponse(
        request_id=route.request_id,
        text=AssistantTurn(
            answer_text="One segment",
            answer_language="hinglish",
            memory_proposals=(),
            action_proposals=(),
            uncertainty_micros=0,
        ).model_dump_json(),
        language="hinglish",
        provider_usage_receipt_id=uuid4(),
    )
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=turn_id,
    )

    validated = await pipeline.validate(response, route)
    chunks = [chunk async for chunk in pipeline.synthesize(validated, context)]

    assert chunks[-1].final is True
    assert len(prepared_contexts) == 1
    prepared = prepared_contexts[0]
    assert prepared.budget_reservation_id == budget.reservation_ids[0]
    assert prepared.attempt_id == attempts.tracked[0][2]
    assert authority.attempt_ids == [prepared.attempt_id]


@pytest.mark.asyncio
async def test_tts_template_consent_drift_fails_before_reservation_or_provider_io() -> None:
    captures = Captures()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    pipeline = OutputPipeline(
        Dlp(captures),
        Consent(captures),
        AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock),
        Segmenter(),
        TemplateFactory(captures, bind_consent=False),
        StreamingTts(captures, budget),
        ResponseReceipts(captures),
        clock,
    )
    turn_id = uuid4()
    route = _route(uuid4(), turn_id)
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=turn_id,
    )

    validated = await pipeline.validate(
        _proposal_response(route).model_copy(
            update={
                "text": AssistantTurn(
                    answer_text="Safe text",
                    answer_language="hinglish",
                    memory_proposals=(),
                    action_proposals=(),
                    uncertainty_micros=0,
                ).model_dump_json(),
            }
        ),
        route,
    )
    with pytest.raises(PermissionError, match="^tts_segment_consent_receipt_mismatch$"):
        _ = [chunk async for chunk in pipeline.synthesize(validated, context)]

    assert budget.reservation_ids == []
    assert attempts.tracked == []
    assert captures.pcm_chunk_sizes == []


@pytest.mark.asyncio
async def test_tts_template_redaction_drift_fails_before_reservation_or_provider_io() -> None:
    captures = Captures()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    pipeline = OutputPipeline(
        Dlp(captures),
        Consent(captures),
        AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock),
        Segmenter(),
        TemplateFactory(captures, bind_redaction=False),
        StreamingTts(captures, budget),
        ResponseReceipts(captures),
        clock,
    )
    turn_id = uuid4()
    route = _route(uuid4(), turn_id)
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=turn_id,
    )
    response = _proposal_response(route).model_copy(
        update={
            "text": AssistantTurn(
                answer_text="Safe text",
                answer_language="hinglish",
                memory_proposals=(),
                action_proposals=(),
                uncertainty_micros=0,
            ).model_dump_json(),
        }
    )

    validated = await pipeline.validate(response, route)
    with pytest.raises(PermissionError, match="^tts_segment_evidence_mismatch$"):
        _ = [chunk async for chunk in pipeline.synthesize(validated, context)]

    assert budget.reservation_ids == []
    assert attempts.tracked == []
    assert captures.pcm_chunk_sizes == []


@pytest.mark.asyncio
async def test_tts_terminal_marker_follows_receipt_ledger_and_turn_completion(
    output_pipeline_case,
) -> None:
    pipeline, _captures, response, route, context, budget, attempts = output_pipeline_case
    validated = await pipeline.validate(response, route)

    terminal = None
    async for chunk in pipeline.synthesize(validated, context):
        if chunk.final:
            terminal = chunk
            assert chunk.pcm == b""
            assert len(budget.terminal_pairs) == len(attempts.completed) == 1
            break

    assert terminal is not None


@pytest.mark.asyncio
async def test_cross_subject_context_fails_before_dlp_consent_or_tts_reservation(
    output_pipeline_case,
) -> None:
    pipeline, captures, response, route, context, budget, attempts = output_pipeline_case
    validated = await pipeline.validate(response, route)
    wrong_subject_context = OutputContext(
        household_id=context.household_id,
        subject_id=uuid4(),
        session_id=context.session_id,
        turn_id=context.turn_id,
    )

    with pytest.raises(PermissionError, match="provider_response_receipt_binding"):
        _ = [chunk async for chunk in pipeline.synthesize(validated, wrong_subject_context)]

    assert captures.output_dlp_calls == 0
    assert captures.tts_consent_checks == 0
    assert budget.reservation_ids == []
    assert attempts.tracked == []


@pytest.mark.asyncio
async def test_proposal_bearing_output_without_handler_fails_before_output_effects(
    output_pipeline_case,
) -> None:
    pipeline, captures, _response, route, context, budget, attempts = output_pipeline_case
    validated = await pipeline.validate(_proposal_response(route), route)

    with pytest.raises(RuntimeError, match="^assistant_proposal_handler_required$"):
        _ = [chunk async for chunk in pipeline.synthesize(validated, context)]

    assert captures.output_dlp_calls == 0
    assert captures.tts_consent_checks == 0
    assert captures.pcm_chunk_sizes == []
    assert budget.reservation_ids == []
    assert attempts.tracked == []


@pytest.mark.asyncio
async def test_proposal_handler_stages_before_dlp_consent_and_tts() -> None:
    captures = Captures()
    handler = ProposalHandler(captures)
    pipeline, captures, budget, attempts = _pipeline_with_proposal_handler(handler)
    turn_id = uuid4()
    route = _route(uuid4(), turn_id)
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=turn_id,
    )
    validated = await pipeline.validate(_proposal_response(route), route)

    chunks = [chunk async for chunk in pipeline.synthesize(validated, context)]

    assert chunks
    assert handler.calls == [(validated, context)]
    assert captures.output_dlp_calls == 1
    assert captures.tts_consent_checks == 1
    assert budget.reservation_ids
    assert attempts.tracked


@pytest.mark.asyncio
async def test_proposal_handler_failure_is_content_free_and_prevents_audio() -> None:
    captures = Captures()
    handler = ProposalHandler(captures, fail=True)
    pipeline, captures, budget, attempts = _pipeline_with_proposal_handler(handler)
    turn_id = uuid4()
    route = _route(uuid4(), turn_id)
    context = OutputContext(
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=turn_id,
    )
    validated = await pipeline.validate(_proposal_response(route), route)

    with pytest.raises(RuntimeError, match="^assistant_proposal_staging_failed$") as error:
        _ = [chunk async for chunk in pipeline.synthesize(validated, context)]

    assert error.value.__cause__ is None
    assert error.value.__context__ is None
    assert "private-proposal-staging-detail" not in repr(error.value)
    assert captures.output_dlp_calls == 0
    assert captures.tts_consent_checks == 0
    assert captures.pcm_chunk_sizes == []
    assert budget.reservation_ids == []
    assert attempts.tracked == []
