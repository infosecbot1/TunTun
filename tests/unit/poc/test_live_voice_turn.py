from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterable
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, NoReturn, cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import TtsUsageUnits
from tuntun_contracts.poc.framing import MAX_TRANSPORT_PCM_FRAME_BYTES, TRANSPORT_AUDIO_FORMAT
from tuntun_contracts.provider import (
    ProviderName,
    ProviderResponse,
    ProviderResponseReceipt,
    RouteAuthorization,
    SanitizedProviderMessage,
    SanitizedProviderRequest,
)
from tuntun_contracts.speech import (
    AudioFormat,
    AuthorizedSynthesisRequest,
    AuthorizedTranscriptionRequest,
    SpeechChunk,
    TranscriptResult,
)
from tuntun_core.services.poc import deadlines as deadline_module
from tuntun_core.services.poc.deadlines import DeadlineCleanupIncomplete
from tuntun_core.services.poc.live_voice_turn import (
    LiveCloudVoiceTurnError,
    LiveCloudVoiceTurnPipeline,
)
from tuntun_core.services.poc.ports import CapturedTurn
from tuntun_core.services.providers.attempts import AttemptRunner, AttemptTemplate
from tuntun_core.services.providers.output_pipeline import OutputContext, OutputPipeline
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]
from tuntun_testing.fake_providers import (  # type: ignore[import-untyped]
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
TTS_SOURCE_FORMAT = AudioFormat(
    sample_format="s16le",
    sample_rate_hz=24_000,
    channels=1,
    interleaved=False,
    channel_layout="mono",
)
TTS_SOURCE_PCM = bytes(index % 251 for index in range(9_604))
COMMITMENT = Commitment(
    algorithm="HMAC-SHA-256",
    key_id="route-hmac-v1",
    value_b64="A" * 43 + "=",
)


class _MonotonicClock:
    def now(self) -> float:
        return asyncio.get_running_loop().time()

    async def sleep_until(self, deadline: float) -> None:
        await asyncio.sleep(max(0.0, deadline - self.now()))


class _DeadlineClock:
    def __init__(self) -> None:
        self.current = 0.0
        self.sleepers: list[tuple[float, asyncio.Future[None]]] = []

    def now(self) -> float:
        return self.current

    async def sleep_until(self, deadline: float) -> None:
        future = asyncio.get_running_loop().create_future()
        self.sleepers.append((deadline, future))
        await future

    def expire(self, deadline: float) -> None:
        self.current = deadline
        for scheduled, future in self.sleepers:
            if scheduled == deadline and not future.done():
                future.set_result(None)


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
    proposal_stages: int = 0
    response_receipts: int = 0
    tts_texts: list[str] = field(default_factory=list)


class _VoiceAuthorizer:
    async def authorize_transcription(
        self,
        *,
        turn_id: UUID,
        audio_format: AudioFormat,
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
    def __init__(self, *, language: str = "hinglish", text: str = "bolo status") -> None:
        self._language = language
        self._text = text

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
            text=self._text,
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
    def __init__(self, segments: tuple[str, ...] | None = None) -> None:
        self._segments = segments

    def sentences(self, text: str, *, max_chars: int, max_segments: int) -> tuple[str, ...]:
        assert max_chars == 4_096
        assert max_segments == 256
        if self._segments is not None:
            return self._segments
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
    def __init__(
        self,
        captures: _Captures,
        budget: RecordingBudget,
        items: Iterable[object] | None = None,
    ) -> None:
        self._captures = captures
        self._budget = budget
        self._items = tuple(items) if items is not None else None

    def synthesize(self, request: AuthorizedSynthesisRequest) -> AsyncIterator[SpeechChunk]:
        async def stream() -> AsyncIterator[SpeechChunk]:
            assert request.text == "Speak this only"
            assert not request.text.startswith("{")
            assert request.language == "hinglish"
            await self._budget.mark_sent(
                request.route.budget_reservation_id, request.route.attempt_id
            )
            final_sequence = 1
            if self._items is None:
                yield SpeechChunk(
                    request_id=request.request_id,
                    sequence=0,
                    pcm=TTS_SOURCE_PCM,
                    final=False,
                )
            else:
                final_sequence = len(self._items)
                for sequence, item in enumerate(self._items):
                    if type(item) is bytes:
                        yield SpeechChunk(
                            request_id=request.request_id,
                            sequence=sequence,
                            pcm=item,
                            final=False,
                        )
                    else:
                        yield cast(SpeechChunk, item)
            self._budget.record_exact_usage(request.route.attempt_id)
            yield SpeechChunk(
                request_id=request.request_id,
                sequence=final_sequence,
                pcm=b"",
                final=True,
            )

        return stream()


class _BlockingCloseTtsStream:
    def __init__(self) -> None:
        self.closed = 0
        self.close_entered = asyncio.Event()
        self.close_cancelled = asyncio.Event()
        self.release_close = asyncio.Event()
        self._sent = False
        self._request_id: UUID | None = None

    def bind(self, request_id: UUID) -> _BlockingCloseTtsStream:
        self._request_id = request_id
        return self

    def __aiter__(self) -> _BlockingCloseTtsStream:
        return self

    async def __anext__(self) -> SpeechChunk:
        request_id = self._request_id
        if request_id is None or self._sent:
            raise StopAsyncIteration
        self._sent = True
        return SpeechChunk(request_id=request_id, sequence=0, pcm=b"\x03", final=False)

    async def aclose(self) -> None:
        self.closed += 1
        self.close_entered.set()
        try:
            await self.release_close.wait()
        except asyncio.CancelledError:
            self.close_cancelled.set()
            raise


class _BlockingCloseTts:
    def __init__(self, stream: _BlockingCloseTtsStream, budget: RecordingBudget) -> None:
        self._stream = stream
        self._budget = budget

    def synthesize(self, request: AuthorizedSynthesisRequest) -> AsyncIterator[SpeechChunk]:
        budget = self._budget
        inner = self._stream.bind(request.request_id)

        class Stream:
            def __init__(self) -> None:
                self._marked = False

            def __aiter__(self) -> Stream:
                return self

            async def __anext__(self) -> SpeechChunk:
                if not self._marked:
                    await budget.mark_sent(
                        request.route.budget_reservation_id, request.route.attempt_id
                    )
                    self._marked = True
                return await inner.__anext__()

            async def aclose(self) -> None:
                await inner.aclose()

        return Stream()


class _Converter:
    def __init__(self, converted_items: Iterable[object] | None = None) -> None:
        self.calls = 0
        self.source: AudioFormat | None = None
        self.target: AudioFormat | None = None
        self.observed_source = b""
        self.input_iterator: AsyncIterator[bytes] | None = None
        self._converted_items = tuple(converted_items) if converted_items is not None else None

    def convert(
        self,
        audio: AsyncIterator[bytes],
        source: AudioFormat,
        target: AudioFormat,
    ) -> AsyncIterator[bytes]:
        self.calls += 1
        self.source = source
        self.target = target
        self.input_iterator = audio
        return self._convert(audio)

    async def _convert(self, audio: AsyncIterator[bytes]) -> AsyncIterator[bytes]:
        self.observed_source = b"".join([chunk async for chunk in audio])
        items = self._converted_items
        if items is None:
            source_samples = len(self.observed_source) // 2
            target_samples = (
                source_samples * TRANSPORT_AUDIO_FORMAT.sample_rate_hz
                + TTS_SOURCE_FORMAT.sample_rate_hz // 2
            ) // TTS_SOURCE_FORMAT.sample_rate_hz
            items = (b"\x05\x00" * target_samples,)
        for item in items:
            yield cast(bytes, item)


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


class _ProposalHandler:
    def __init__(self, captures: _Captures) -> None:
        self._captures = captures

    async def stage(self, output: object, context: object) -> object:
        del output, context
        self._captures.proposal_stages += 1
        return object()


def _output_pipeline(
    captures: _Captures,
    *,
    segmenter: _Segmenter | None = None,
    tts_items: Iterable[object] | None = None,
    tts_override: object | None = None,
    proposal_handler: object | None = None,
) -> tuple[OutputPipeline, RecordingBudget]:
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
            segmenter or _Segmenter(),
            _TemplateFactory(captures),
            tts_override or _Tts(captures, budget, tts_items),
            _ResponseReceipts(captures),
            provider_clock,
            proposal_handler=cast(Any, proposal_handler),
        ),
        budget,
    )


def _assistant_response(
    *,
    request_id: UUID = LLM_REQUEST_ID,
    response_language: str = "hinglish",
    answer_language: str = "hinglish",
    provider_usage_receipt_id: UUID | None = None,
    with_proposals: bool = False,
) -> ProviderResponse:
    turn = AssistantTurn(
        answer_text="Speak this only",
        answer_language=answer_language,  # type: ignore[arg-type]
        memory_proposals=(
            (
                {
                    "kind": "remember_preference",
                    "subject_ref": "subject:current",
                    "category": "answer_style",
                    "key": "detail",
                    "value": "brief",
                    "confidence_micros": 900_000,
                    "reason": "speaker requested it",
                },
            )
            if with_proposals
            else ()
        ),
        action_proposals=(
            (
                {
                    "kind": "timer_create",
                    "duration_seconds": 60,
                    "label": "tea",
                    "confidence_micros": 900_000,
                    "reason": "speaker requested it",
                },
            )
            if with_proposals
            else ()
        ),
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
    clock: object | None = None,
    converter: _Converter | None = None,
    segmenter: _Segmenter | None = None,
    tts_items: Iterable[object] | None = None,
    tts_override: object | None = None,
    proposal_handler: object | None = None,
) -> tuple[LiveCloudVoiceTurnPipeline, RecordingBudget, _Converter]:
    output_pipeline, budget = _output_pipeline(
        captures,
        segmenter=segmenter,
        tts_items=tts_items,
        tts_override=tts_override,
        proposal_handler=proposal_handler,
    )
    selected_converter = converter or _Converter()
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
            converter=selected_converter,
            tts_source_format=TTS_SOURCE_FORMAT,
            clock=cast(_MonotonicClock, clock or _MonotonicClock()),
        ),
        budget,
        selected_converter,
    )


async def _collect(stream: AsyncIterator[SpeechChunk]) -> tuple[SpeechChunk, ...]:
    return tuple([chunk async for chunk in stream])


@pytest.mark.asyncio
async def test_live_cloud_pipeline_speaks_answer_text_from_assistant_turn_json() -> None:
    captures = _Captures()
    pipeline, budget, converter = _pipeline_case(captures=captures)

    chunks = await _collect(pipeline.run(_captured_turn()))

    assert [len(chunk.pcm) for chunk in chunks] == [MAX_TRANSPORT_PCM_FRAME_BYTES, 2, 0]
    assert [chunk.final for chunk in chunks] == [False, False, True]
    assert [chunk.request_id for chunk in chunks] == [LLM_REQUEST_ID] * 3
    assert captures.response_receipts == 1
    assert captures.dlp_inputs == ["Speak this only"]
    assert captures.consent_purposes == [("cloud_tts",)]
    assert captures.tts_texts == ["Speak this only"]
    assert len(budget.reservation_ids) == 1
    assert converter.calls == 1
    assert converter.source == TTS_SOURCE_FORMAT
    assert converter.target == TRANSPORT_AUDIO_FORMAT
    assert converter.observed_source == TTS_SOURCE_PCM


@pytest.mark.asyncio
async def test_live_cloud_pipeline_rejects_response_request_mismatch_before_output_effects() -> (
    None
):
    captures = _Captures()
    pipeline, budget, _converter = _pipeline_case(
        captures=captures,
        sol=_Sol(_assistant_response(request_id=uuid4())),
    )

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await _collect(pipeline.run(_captured_turn()))

    assert captures.response_receipts == 0
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    assert budget.reservation_ids == []


@pytest.mark.asyncio
async def test_live_cloud_pipeline_rejects_language_mismatch_before_output_effects() -> None:
    captures = _Captures()
    pipeline, budget, _converter = _pipeline_case(
        captures=captures,
        stt=_Stt(language="hi"),
        sol=_Sol(_assistant_response(response_language="hinglish", answer_language="hinglish")),
    )

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await _collect(pipeline.run(_captured_turn()))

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
    pipeline, budget, _converter = _pipeline_case(
        captures=captures,
        sol=_Sol(response_without_usage),
    )

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await _collect(pipeline.run(_captured_turn()))

    assert captures.response_receipts == 0
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    assert budget.reservation_ids == []


@pytest.mark.asyncio
async def test_live_cloud_pipeline_rejects_unhandled_proposals_before_output_effects() -> None:
    captures = _Captures()
    pipeline, budget, converter = _pipeline_case(
        captures=captures,
        sol=_Sol(_assistant_response(with_proposals=True)),
    )

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await _collect(pipeline.run(_captured_turn()))

    assert captures.response_receipts == 1
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    assert budget.reservation_ids == []
    assert converter.calls == 0


@pytest.mark.asyncio
async def test_live_cloud_pipeline_stages_proposals_then_speaks_answer() -> None:
    captures = _Captures()
    pipeline, budget, converter = _pipeline_case(
        captures=captures,
        sol=_Sol(_assistant_response(with_proposals=True)),
        proposal_handler=_ProposalHandler(captures),
    )

    chunks = await _collect(pipeline.run(_captured_turn()))

    assert chunks[-1].final is True
    assert captures.proposal_stages == 1
    assert captures.dlp_inputs == ["Speak this only"]
    assert captures.consent_purposes == [("cloud_tts",)]
    assert captures.tts_texts == ["Speak this only"]
    assert len(budget.reservation_ids) == 1
    assert converter.calls == 1


@pytest.mark.asyncio
async def test_live_cloud_pipeline_prevalidates_output_scope_before_receipt_effects() -> None:
    captures = _Captures()
    pipeline, budget, _converter = _pipeline_case(
        captures=captures,
        output_context=OutputContext(
            household_id=HOUSEHOLD_ID,
            subject_id=uuid4(),
            session_id=SESSION_ID,
            turn_id=TURN_ID,
        ),
    )

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await _collect(pipeline.run(_captured_turn()))

    assert captures.response_receipts == 0
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    assert budget.reservation_ids == []


@pytest.mark.asyncio
async def test_live_cloud_pipeline_uses_deadline_guard_and_quarantine_for_stt_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(deadline_module, "_CANCEL_OBSERVE_SECONDS", 0.01, raising=False)
    captures = _Captures()
    clock = _DeadlineClock()
    pipeline, _budget, _converter = _pipeline_case(captures=captures, clock=clock)
    release = asyncio.Event()
    cancelled = asyncio.Event()

    async def cancellation_suppressing_authorization(**_: object) -> NoReturn:
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.set()
            while not release.is_set():
                with suppress(asyncio.CancelledError):
                    await release.wait()
            raise
        raise AssertionError

    pipeline._authorizer.authorize_transcription = (  # type: ignore[method-assign]  # noqa: SLF001
        cancellation_suppressing_authorization
    )
    run = asyncio.create_task(_collect(pipeline.run(_captured_turn())))
    try:
        for _ in range(100):
            if any(deadline == 30.0 for deadline, _future in clock.sleepers):
                break
            await asyncio.sleep(0)
        assert any(deadline == 30.0 for deadline, _future in clock.sleepers)

        clock.expire(30.0)

        with pytest.raises(DeadlineCleanupIncomplete, match="^deadline-cleanup-incomplete$"):
            await run
        assert cancelled.is_set()
        assert not await pipeline.observe_quarantine(
            deadline=asyncio.get_running_loop().time() + 0.01
        )
    finally:
        release.set()
    assert await pipeline.observe_quarantine(deadline=asyncio.get_running_loop().time() + 0.1)
    assert captures.response_receipts == 0


@pytest.mark.asyncio
async def test_live_cloud_pipeline_rejects_malformed_source_before_converter_or_yield() -> None:
    captures = _Captures()
    malformed_source = (b"\x03",)
    pipeline, _budget, converter = _pipeline_case(captures=captures, tts_items=malformed_source)
    stream = cast(Any, pipeline.run(_captured_turn()))

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await anext(stream)

    assert converter.calls == 0
    assert stream.ag_frame is None


@pytest.mark.asyncio
async def test_live_cloud_pipeline_buffers_complete_tts_before_first_playback_yield() -> None:
    captures = _Captures()
    first = b"\x03\x00"
    malformed_later = SpeechChunk(request_id=uuid4(), sequence=1, pcm=b"\x04\x00", final=False)
    pipeline, _budget, _converter = _pipeline_case(
        captures=captures,
        tts_items=(first, malformed_later),
    )

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await anext(pipeline.run(_captured_turn()))


@pytest.mark.asyncio
async def test_live_cloud_pipeline_flattens_segmented_tts_to_one_stable_playback_request() -> None:
    captures = _Captures()
    pipeline, _budget, _converter = _pipeline_case(
        captures=captures,
        segmenter=_Segmenter(("Speak this only", "Speak this only")),
    )

    chunks = await _collect(pipeline.run(_captured_turn()))

    assert [chunk.sequence for chunk in chunks] == list(range(len(chunks)))
    assert {chunk.request_id for chunk in chunks} == {LLM_REQUEST_ID}
    assert all(len(chunk.pcm) <= MAX_TRANSPORT_PCM_FRAME_BYTES for chunk in chunks)
    assert chunks[-1].final is True
    assert chunks[-1].pcm == b""
    assert captures.consent_purposes == [("cloud_tts",), ("cloud_tts",)]
    assert captures.tts_texts == ["Speak this only", "Speak this only"]


@pytest.mark.asyncio
async def test_live_cloud_pipeline_drops_sensitive_refs_before_first_playback_yield() -> None:
    captures = _Captures()
    pipeline, _budget, _converter = _pipeline_case(captures=captures)
    captured = _captured_turn()
    stream = cast(Any, pipeline.run(captured))

    first = await anext(stream)

    assert first.final is False
    assert stream.ag_frame is not None
    locals_at_yield = stream.ag_frame.f_locals
    for name in {
        "transcription_candidate",
        "transcription_request",
        "transcript_candidate",
        "transcript",
        "reasoning_candidate",
        "reasoning_request",
        "response_candidate",
        "response",
        "output_candidate",
        "output",
        "source_stream",
        "source_iterator",
        "converter_stream",
        "converter_iterator",
    }:
        assert locals_at_yield.get(name) is None, name
    assert locals_at_yield["transcript_text"] == []
    assert locals_at_yield["response_text"] == []
    assert locals_at_yield["input_pcm"] == bytearray()
    assert locals_at_yield["source_pcm"] == bytearray()
    assert locals_at_yield["converted_pcm"] == bytearray()

    await stream.aclose()
    assert stream.ag_frame is None


@pytest.mark.asyncio
async def test_live_cloud_pipeline_error_traceback_retains_no_private_turn_refs() -> None:
    captures = _Captures()

    class PrivateFailureSol(_Sol):
        async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse:
            del request
            raise RuntimeError("private-llm-body")

    pipeline, _budget, _converter = _pipeline_case(captures=captures, sol=PrivateFailureSol())

    with pytest.raises(LiveCloudVoiceTurnError) as error:
        await _collect(pipeline.run(_captured_turn()))

    assert "private-llm-body" not in repr(error.value)
    traceback = error.value.__traceback__
    pipeline_locals: dict[str, object] | None = None
    while traceback is not None:
        if traceback.tb_frame.f_code.co_name == "_run":
            pipeline_locals = dict(traceback.tb_frame.f_locals)
            break
        traceback = traceback.tb_next
    assert pipeline_locals is not None
    for name in {
        "transcription_candidate",
        "transcription_request",
        "transcript_candidate",
        "transcript",
        "reasoning_candidate",
        "reasoning_request",
        "response_candidate",
        "response",
        "output_candidate",
        "output",
        "source_stream",
        "source_iterator",
        "converter_stream",
        "converter_iterator",
    }:
        assert pipeline_locals.get(name) is None, name
    assert pipeline_locals["transcript_text"] == []
    assert pipeline_locals["response_text"] == []
    assert pipeline_locals["input_pcm"] == bytearray()
    assert pipeline_locals["source_pcm"] == bytearray()
    assert pipeline_locals["converted_pcm"] == bytearray()


@pytest.mark.asyncio
async def test_live_cloud_pipeline_retains_blocking_output_close_for_quarantine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(deadline_module, "_CANCEL_OBSERVE_SECONDS", 0.01, raising=False)
    captures = _Captures()
    clock = _DeadlineClock()
    output_pipeline, budget = _output_pipeline(captures)
    blocked_stream = _BlockingCloseTtsStream()
    output_pipeline._tts = _BlockingCloseTts(blocked_stream, budget)  # noqa: SLF001
    pipeline = LiveCloudVoiceTurnPipeline(
        stt=_Stt(),
        llm=_Sol(),
        authorizer=_VoiceAuthorizer(),
        output_pipeline=output_pipeline,
        output_context=OutputContext(
            household_id=HOUSEHOLD_ID,
            subject_id=None,
            session_id=SESSION_ID,
            turn_id=TURN_ID,
        ),
        converter=_Converter(),
        tts_source_format=TTS_SOURCE_FORMAT,
        clock=clock,
    )
    run = asyncio.create_task(_collect(pipeline.run(_captured_turn())))
    try:
        await blocked_stream.close_entered.wait()
        clock.expire(30.0)

        with pytest.raises(DeadlineCleanupIncomplete, match="^deadline-cleanup-incomplete$"):
            await run
        assert blocked_stream.closed == 1
        assert not blocked_stream.close_cancelled.is_set()
        assert not await pipeline.observe_quarantine(
            deadline=asyncio.get_running_loop().time() + 0.01
        )
    finally:
        blocked_stream.release_close.set()
    assert await pipeline.observe_quarantine(deadline=asyncio.get_running_loop().time() + 0.1)
