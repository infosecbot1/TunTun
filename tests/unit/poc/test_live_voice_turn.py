from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import TtsUsageUnits
from tuntun_contracts.poc.framing import TRANSPORT_AUDIO_FORMAT
from tuntun_contracts.provider import (
    ProviderName,
    ProviderResponse,
    ProviderResponseReceipt,
    RouteAuthorization,
    SanitizedProviderMessage,
    SanitizedProviderRequest,
)
from tuntun_contracts.speech import (
    AuthorizedSynthesisRequest,
    AuthorizedTranscriptionRequest,
    SpeechChunk,
    TranscriptResult,
)
from tuntun_core.services.poc.live_voice_turn import LiveCloudVoiceTurnPipeline
from tuntun_core.services.poc.ports import CapturedTurn
from tuntun_core.services.providers.attempts import AttemptRunner, AttemptTemplate
from tuntun_core.services.providers.output_pipeline import OutputContext, OutputPipeline
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_testing.fake_clock import FakeClock
from tuntun_testing.fake_providers import (
    RecordingBudget,
    RecordingRouteAuthorizer,
    RecordingTurnAttempts,
)

TURN_ID = UUID("90000000-0000-4000-8000-000000000001")
STT_REQUEST_ID = UUID("91000000-0000-4000-8000-000000000001")
LLM_REQUEST_ID = UUID("92000000-0000-4000-8000-000000000001")
HOUSEHOLD_ID = UUID("93000000-0000-4000-8000-000000000001")
SESSION_ID = UUID("94000000-0000-4000-8000-000000000001")
PRIVACY_RECEIPT_ID = UUID("95000000-0000-4000-8000-000000000001")
CONSENT_RECEIPT_ID = UUID("96000000-0000-4000-8000-000000000001")
COMMITMENT = Commitment(
    algorithm="HMAC-SHA-256",
    key_id="route-hmac-v1",
    value_b64="A" * 43 + "=",
)


class _MonotonicClock:
    def __init__(self) -> None:
        self.current = 0.0

    def now(self) -> float:
        return self.current

    async def sleep_until(self, deadline: float) -> None:
        self.current = deadline


def _captured_turn() -> CapturedTurn:
    return CapturedTurn.take_ownership(
        turn_id=TURN_ID,
        audio_format=TRANSPORT_AUDIO_FORMAT,
        pcm=bytearray(b"\x01\x00\x02\x00"),
    )


def _route(
    *,
    request_id: UUID,
    purpose: str,
    model: str,
    turn_id: UUID = TURN_ID,
    subject_id: UUID | None = None,
) -> RouteAuthorization:
    return RouteAuthorization(
        authorization_id=uuid4(),
        request_id=request_id,
        attempt_id=uuid4(),
        purpose=purpose,  # type: ignore[arg-type]
        household_id=HOUSEHOLD_ID,
        subject_id=subject_id,
        session_id=SESSION_ID,
        turn_id=turn_id,
        provider="openai",
        model=model,
        request_commitment=COMMITMENT,
        max_input_bytes=32_000,
        max_input_units=8_000,
        privacy_receipt_id=PRIVACY_RECEIPT_ID,
        consent_receipt_ids=(CONSENT_RECEIPT_ID,),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        expires_at=datetime(2026, 9, 4, tzinfo=UTC),
    )


@dataclass(slots=True)
class _Captures:
    dlp_inputs: list[str] = field(default_factory=list)
    consent_purposes: list[tuple[str, ...]] = field(default_factory=list)
    response_receipts: int = 0
    tts_texts: list[str] = field(default_factory=list)


class _VoiceAuthorizer:
    async def authorize_transcription(
        self,
        *,
        turn_id: UUID,
        audio_format,
        pcm: memoryview,
        duration_ms: int,
        language_hints: tuple[str, ...],
    ) -> AuthorizedTranscriptionRequest:
        return AuthorizedTranscriptionRequest(
            request_id=STT_REQUEST_ID,
            turn_id=turn_id,
            audio_format=audio_format,
            audio_commitment=COMMITMENT,
            audio_bytes=len(pcm),
            duration_ms=duration_ms,
            language_hints=language_hints,  # type: ignore[arg-type]
            route=_route(request_id=STT_REQUEST_ID, purpose="cloud_stt", model="gpt-transcribe"),
        )

    async def authorize_reasoning(
        self,
        *,
        turn_id: UUID,
        transcript: TranscriptResult,
    ) -> SanitizedProviderRequest:
        return SanitizedProviderRequest(
            request_id=LLM_REQUEST_ID,
            provider=ProviderName.OPENAI,
            model="gpt-5.6-sol",
            messages=(SanitizedProviderMessage(role="user", content=transcript.text),),
            allowed_tools=(),
            max_output_tokens=512,
            store=False,
            redaction_receipt_id=uuid4(),
            route=_route(request_id=LLM_REQUEST_ID, purpose="cloud_reasoning", model="gpt-5.6-sol"),
            timeout_ms=45_000,
        )

    async def authorize_synthesis(
        self,
        *,
        turn_id: UUID,
        response: ProviderResponse,
    ) -> AuthorizedSynthesisRequest:
        raise AssertionError("live cloud must authorize synthesis through OutputPipeline")


class _Stt:
    def __init__(self, *, language: str = "hinglish") -> None:
        self._language = language

    async def transcribe(
        self,
        request: AuthorizedTranscriptionRequest,
        audio: AsyncIterator[bytes],
    ) -> TranscriptResult:
        received = bytearray()
        async for chunk in audio:
            received.extend(chunk)
        assert bytes(received) == b"\x01\x00\x02\x00"
        return TranscriptResult(
            request_id=request.request_id,
            text="bolo status",
            language=self._language,  # type: ignore[arg-type]
            duration_ms=request.duration_ms,
        )


class _Sol:
    def __init__(self, response: ProviderResponse | None = None) -> None:
        self._response = response

    async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse:
        if self._response is not None:
            return self._response
        turn = AssistantTurn(
            answer_text="Speak this only",
            answer_language="hinglish",
            memory_proposals=(),
            action_proposals=(),
            uncertainty_micros=0,
        )
        return ProviderResponse(
            request_id=request.request_id,
            text=turn.model_dump_json(),
            language="hinglish",
            provider_usage_receipt_id=uuid4(),
        )


class _Dlp:
    def __init__(self, captures: _Captures) -> None:
        self._captures = captures

    async def sanitize_output(self, text: str, turn_id: UUID) -> tuple[str, UUID]:
        assert turn_id == TURN_ID
        self._captures.dlp_inputs.append(text)
        return text, uuid4()


class _Consent:
    def __init__(self, captures: _Captures) -> None:
        self._captures = captures

    async def require(
        self,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        purposes: tuple[str, ...],
        now: datetime,
    ) -> None:
        assert household_id == HOUSEHOLD_ID
        assert subject_id is None
        assert session_id == SESSION_ID
        assert now == datetime(2026, 9, 4, tzinfo=UTC)
        self._captures.consent_purposes.append(purposes)


class _Segmenter:
    def sentences(self, text: str, *, max_chars: int, max_segments: int) -> tuple[str, ...]:
        assert max_chars == 4_096
        assert max_segments == 256
        return (text,)


class _TemplateFactory:
    def __init__(self, captures: _Captures) -> None:
        self._captures = captures

    def tts_segment(
        self,
        context: OutputContext,
        text: str,
        index: int,
        count: int,
        dlp_receipt_id: UUID,
    ) -> tuple[AttemptTemplate, AuthorizedSynthesisRequest]:
        assert context.household_id == HOUSEHOLD_ID
        assert context.subject_id is None
        assert context.session_id == SESSION_ID
        assert context.turn_id == TURN_ID
        assert dlp_receipt_id
        self._captures.tts_texts.append(text)
        request_id = uuid4()
        template = AttemptTemplate(
            request_id=request_id,
            purpose="cloud_tts",
            household_id=context.household_id,
            subject_id=context.subject_id,
            session_id=context.session_id,
            turn_id=context.turn_id,
            provider="openai",
            model="tts-1",
            request_commitment=COMMITMENT,
            max_input_bytes=4_096,
            max_input_units=len(text),
            input_bytes=len(text.encode("utf-8")),
            input_units=len(text),
            privacy_receipt_id=PRIVACY_RECEIPT_ID,
            consent_receipt_ids=(CONSENT_RECEIPT_ID,),
            maximum_sensitivity=Sensitivity.HOUSEHOLD,
            month_key="2026-09",
            category="tts",
            usage_ceiling=TtsUsageUnits(category="tts", characters=len(text)),
        )
        route = _route(request_id=request_id, purpose="cloud_tts", model="tts-1")
        request = AuthorizedSynthesisRequest(
            request_id=request_id,
            turn_id=context.turn_id,
            text=text,
            text_commitment=COMMITMENT,
            segment_index=index,
            segment_count=count,
            language="hinglish",
            dlp_receipt_id=dlp_receipt_id,
            route=route,
        )
        return template, request


class _Tts:
    def __init__(self, captures: _Captures, budget: RecordingBudget) -> None:
        self._captures = captures
        self._budget = budget

    def synthesize(self, request: AuthorizedSynthesisRequest) -> AsyncIterator[SpeechChunk]:
        async def stream() -> AsyncIterator[SpeechChunk]:
            assert request.text == "Speak this only"
            assert not request.text.startswith("{")
            assert request.language == "hinglish"
            await self._budget.mark_sent(
                request.route.budget_reservation_id, request.route.attempt_id
            )
            yield SpeechChunk(
                request_id=request.request_id,
                sequence=0,
                pcm=b"\x03\x00",
                final=False,
            )
            self._budget.record_exact_usage(request.route.attempt_id)
            yield SpeechChunk(request_id=request.request_id, sequence=1, pcm=b"", final=True)

        return stream()


class _ResponseReceipts:
    def __init__(self, captures: _Captures) -> None:
        self._captures = captures
        self._verified: VerifiedProviderResponseReceipt | None = None

    async def record(
        self,
        route: RouteAuthorization,
        turn: AssistantTurn,
        *,
        provider_usage_receipt_id: UUID,
    ) -> ProviderResponseReceipt:
        assert route.purpose == "cloud_reasoning"
        assert turn.answer_text == "Speak this only"
        assert provider_usage_receipt_id
        self._captures.response_receipts += 1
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
            response_commitment=COMMITMENT,
            receipt_hmac_key_id="provider-response-v1",
            receipt_hmac_b64="A" * 43 + "=",
            produced_at=datetime(2026, 9, 4, tzinfo=UTC),
        )
        self._verified = VerifiedProviderResponseReceipt(receipt)
        return receipt

    async def require_exact(
        self,
        receipt_id: UUID,
        route: RouteAuthorization,
        turn: AssistantTurn,
        *,
        provider_usage_receipt_id: UUID,
    ) -> VerifiedProviderResponseReceipt:
        del receipt_id, route, turn, provider_usage_receipt_id
        assert self._verified is not None
        return self._verified


def _output_pipeline(captures: _Captures) -> tuple[OutputPipeline, RecordingBudget]:
    provider_clock = FakeClock(datetime(2026, 9, 4, tzinfo=UTC))
    budget = RecordingBudget(provider_clock)
    attempts = RecordingTurnAttempts(budget)
    runner = AttemptRunner(
        RecordingRouteAuthorizer(provider_clock), budget, attempts, provider_clock
    )
    return (
        OutputPipeline(
            _Dlp(captures),
            _Consent(captures),
            runner,
            _Segmenter(),
            _TemplateFactory(captures),
            _Tts(captures, budget),
            _ResponseReceipts(captures),
            provider_clock,
        ),
        budget,
    )


def _assistant_response(
    *,
    request_id: UUID = LLM_REQUEST_ID,
    response_language: str = "hinglish",
    answer_language: str = "hinglish",
    provider_usage_receipt_id: UUID | None = None,
) -> ProviderResponse:
    turn = AssistantTurn(
        answer_text="Speak this only",
        answer_language=answer_language,  # type: ignore[arg-type]
        memory_proposals=(),
        action_proposals=(),
        uncertainty_micros=0,
    )
    return ProviderResponse(
        request_id=request_id,
        text=turn.model_dump_json(),
        language=response_language,  # type: ignore[arg-type]
        provider_usage_receipt_id=provider_usage_receipt_id or uuid4(),
    )


def _pipeline_case(
    *,
    captures: _Captures,
    stt: _Stt | None = None,
    sol: _Sol | None = None,
    output_context: OutputContext | None = None,
) -> tuple[LiveCloudVoiceTurnPipeline, RecordingBudget]:
    output_pipeline, budget = _output_pipeline(captures)
    return (
        LiveCloudVoiceTurnPipeline(
            stt=stt or _Stt(),
            llm=sol or _Sol(),
            authorizer=_VoiceAuthorizer(),
            output_pipeline=output_pipeline,
            output_context=output_context
            or OutputContext(
                household_id=HOUSEHOLD_ID,
                subject_id=None,
                session_id=SESSION_ID,
                turn_id=TURN_ID,
            ),
            clock=_MonotonicClock(),
        ),
        budget,
    )


@pytest.mark.asyncio
async def test_live_cloud_pipeline_speaks_answer_text_from_assistant_turn_json() -> None:
    captures = _Captures()
    pipeline, budget = _pipeline_case(captures=captures)

    chunks = [chunk async for chunk in pipeline.run(_captured_turn())]

    assert [chunk.pcm for chunk in chunks] == [b"\x03\x00", b""]
    assert [chunk.final for chunk in chunks] == [False, True]
    assert captures.response_receipts == 1
    assert captures.dlp_inputs == ["Speak this only"]
    assert captures.consent_purposes == [("cloud_tts",)]
    assert captures.tts_texts == ["Speak this only"]
    assert len(budget.reservation_ids) == 1


@pytest.mark.asyncio
async def test_live_cloud_pipeline_rejects_response_request_mismatch_before_output_effects() -> (
    None
):
    captures = _Captures()
    pipeline, budget = _pipeline_case(
        captures=captures,
        sol=_Sol(_assistant_response(request_id=uuid4())),
    )

    with pytest.raises(PermissionError, match="live_voice_response_binding"):
        _ = [chunk async for chunk in pipeline.run(_captured_turn())]

    assert captures.response_receipts == 0
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    assert budget.reservation_ids == []


@pytest.mark.asyncio
async def test_live_cloud_pipeline_rejects_language_mismatch_before_output_effects() -> None:
    captures = _Captures()
    pipeline, budget = _pipeline_case(
        captures=captures,
        stt=_Stt(language="hi"),
        sol=_Sol(_assistant_response(response_language="hinglish", answer_language="hinglish")),
    )

    with pytest.raises(PermissionError, match="live_voice_language_binding"):
        _ = [chunk async for chunk in pipeline.run(_captured_turn())]

    assert captures.response_receipts == 0
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    assert budget.reservation_ids == []


@pytest.mark.asyncio
async def test_live_cloud_pipeline_requires_usage_receipt_before_output_effects() -> None:
    captures = _Captures()
    valid_response = _assistant_response()
    response_without_usage = ProviderResponse(
        request_id=valid_response.request_id,
        text=valid_response.text,
        language=valid_response.language,
        provider_usage_receipt_id=None,
    )
    pipeline, budget = _pipeline_case(captures=captures, sol=_Sol(response_without_usage))

    with pytest.raises(PermissionError, match="provider_response_usage_unverified"):
        _ = [chunk async for chunk in pipeline.run(_captured_turn())]

    assert captures.response_receipts == 0
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    assert budget.reservation_ids == []


@pytest.mark.asyncio
async def test_live_cloud_pipeline_reuses_output_scope_binding_before_tts_effects() -> None:
    captures = _Captures()
    pipeline, budget = _pipeline_case(
        captures=captures,
        output_context=OutputContext(
            household_id=HOUSEHOLD_ID,
            subject_id=uuid4(),
            session_id=SESSION_ID,
            turn_id=TURN_ID,
        ),
    )

    with pytest.raises(PermissionError, match="provider_response_receipt_binding"):
        _ = [chunk async for chunk in pipeline.run(_captured_turn())]

    assert captures.response_receipts == 1
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    assert budget.reservation_ids == []
