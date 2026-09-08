from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterable
from contextlib import suppress
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, Literal, NoReturn, cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import LlmUsageUnits, SttUsageUnits, TtsUsageUnits
from tuntun_contracts.poc.framing import MAX_TRANSPORT_PCM_FRAME_BYTES, TRANSPORT_AUDIO_FORMAT
from tuntun_contracts.provider import (
    ProviderResponse,
    ProviderResponseReceipt,
    RouteAuthorization,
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
from tuntun_core.services.poc.live_attempts import (
    LiveReasoningAttempt,
    LiveTranscriptionAttempt,
)
from tuntun_core.services.poc.live_voice_turn import (
    LiveCloudVoiceTurnError,
    LiveCloudVoiceTurnPipeline,
)
from tuntun_core.services.poc.ports import CapturedTurn
from tuntun_core.services.providers.attempts import (
    AttemptRunner,
    AttemptTemplate,
    TransientProviderError,
)
from tuntun_core.services.providers.consent_guard import ConsentEvidence
from tuntun_core.services.providers.fallback import ReasoningRequestDraft
from tuntun_core.services.providers.output_pipeline import (
    OutputContext,
    OutputPipeline,
    SanitizedTtsSegment,
    TtsSegmentAttempt,
)
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_core.services.providers.tts_wire import build_openai_tts_wire_request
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


class _AttemptFactory:
    async def transcription(
        self,
        *,
        turn_id: UUID,
        audio_format: AudioFormat,
        pcm: memoryview,
        duration_ms: int,
        language_hints: tuple[Literal["en", "hi"], ...],
    ) -> LiveTranscriptionAttempt:
        template = AttemptTemplate(
            request_id=STT_REQUEST_ID,
            purpose="cloud_stt",
            household_id=HOUSEHOLD_ID,
            subject_id=None,
            session_id=SESSION_ID,
            turn_id=turn_id,
            provider="openai",
            model="gpt-transcribe",
            request_commitment=COMMITMENT,
            max_input_bytes=len(pcm),
            max_input_units=duration_ms,
            input_bytes=len(pcm),
            input_units=duration_ms,
            privacy_receipt_id=PRIVACY_RECEIPT_ID,
            consent_receipt_ids=(CONSENT_RECEIPT_ID,),
            maximum_sensitivity=Sensitivity.PERSONAL,
            month_key="2026-09",
            category="stt",
            usage_ceiling=SttUsageUnits(category="stt", audio_millis=duration_ms),
        )
        return LiveTranscriptionAttempt(
            template=template,
            request_id=STT_REQUEST_ID,
            turn_id=turn_id,
            audio_format=audio_format,
            audio_commitment=COMMITMENT,
            audio_bytes=len(pcm),
            duration_ms=duration_ms,
            language_hints=language_hints,  # type: ignore[arg-type]
        )

    async def reasoning(
        self,
        *,
        turn_id: UUID,
        transcript: TranscriptResult,
    ) -> LiveReasoningAttempt:
        draft = ReasoningRequestDraft(
            request_id=LLM_REQUEST_ID,
            household_id=HOUSEHOLD_ID,
            subject_id=None,
            session_id=SESSION_ID,
            turn_id=turn_id,
            messages=(("user", transcript.text),),
            allowed_tools=(),
            max_output_tokens=512,
            store=False,
            redaction_receipt_id=PRIVACY_RECEIPT_ID,
            consent_receipt_ids=(CONSENT_RECEIPT_ID,),
            maximum_sensitivity=Sensitivity.HOUSEHOLD,
            month_key="2026-09",
            max_input_bytes=32_000,
            max_input_units=8_000,
            timeout_ms=45_000,
        )
        template = AttemptTemplate(
            request_id=LLM_REQUEST_ID,
            purpose="cloud_reasoning",
            household_id=HOUSEHOLD_ID,
            subject_id=None,
            session_id=SESSION_ID,
            turn_id=turn_id,
            provider="openai",
            model="gpt-5.6-sol",
            request_commitment=COMMITMENT,
            max_input_bytes=32_000,
            max_input_units=8_000,
            input_bytes=len(transcript.text.encode("utf-8")),
            input_units=len(transcript.text),
            privacy_receipt_id=PRIVACY_RECEIPT_ID,
            consent_receipt_ids=(CONSENT_RECEIPT_ID,),
            maximum_sensitivity=Sensitivity.HOUSEHOLD,
            month_key="2026-09",
            category="llm",
            usage_ceiling=LlmUsageUnits(
                category="llm",
                input_tokens=8_000,
                output_tokens=512,
            ),
            sanitized_input_commitment=COMMITMENT,
        )
        return LiveReasoningAttempt(template=template, draft=draft)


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


class _RetryOnceSol(_Sol):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse:
        self.calls += 1
        if self.calls == 1:
            raise TransientProviderError(503, "never_sent", "test_reasoning_never_sent")
        return await super().complete(request)


class _SentFailureSol(_Sol):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse:
        del request
        self.calls += 1
        raise TransientProviderError(503, "sent", "test_reasoning_sent")


class _BlockingStt(_Stt):
    def __init__(self) -> None:
        super().__init__()
        self.entered = asyncio.Event()

    async def transcribe(
        self,
        request: AuthorizedTranscriptionRequest,
        audio: AsyncIterator[bytes],
    ) -> TranscriptResult:
        async for _chunk in audio:
            pass
        self.entered.set()
        await asyncio.Event().wait()
        raise AssertionError("unreachable")


class _Dlp:
    def __init__(self, captures: _Captures) -> None:
        self._captures = captures

    async def sanitize_output(self, text: str, turn_id: UUID) -> SanitizedTtsSegment:
        assert turn_id == TURN_ID
        self._captures.dlp_inputs.append(text)
        return SanitizedTtsSegment(
            text=text,
            redaction_receipt_id=uuid4(),
            output_commitment=COMMITMENT,
            removed_categories=(),
            policy_version="test-redaction-v1",
            maximum_sensitivity=Sensitivity.HOUSEHOLD,
        )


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
    ) -> tuple[ConsentEvidence, ...]:
        assert household_id == HOUSEHOLD_ID
        assert subject_id is None
        assert session_id == SESSION_ID
        assert now == datetime(2026, 9, 4, tzinfo=UTC)
        self._captures.consent_purposes.append(purposes)
        return (
            ConsentEvidence(
                receipt_id=CONSENT_RECEIPT_ID,
                household_id=household_id,
                subject_id=subject_id,
                session_id=session_id,
                purpose="cloud_tts",
                expires_at=None,
            ),
        )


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
        redaction: SanitizedTtsSegment,
        index: int,
        count: int,
        consent_receipt_ids: tuple[UUID, ...],
        language: Literal["en", "hi", "hinglish"],
    ) -> TtsSegmentAttempt:
        assert context.household_id == HOUSEHOLD_ID
        assert context.subject_id is None
        assert context.session_id == SESSION_ID
        assert context.turn_id == TURN_ID
        text = redaction.text
        dlp_receipt_id = redaction.redaction_receipt_id
        assert dlp_receipt_id
        assert consent_receipt_ids == (CONSENT_RECEIPT_ID,)
        assert language == "hinglish"
        self._captures.tts_texts.append(text)
        request_id = uuid4()
        _, provider_body = build_openai_tts_wire_request(text=text, model="tts-1")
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
            max_input_bytes=len(provider_body),
            max_input_units=len(text),
            input_bytes=len(provider_body),
            input_units=len(text),
            privacy_receipt_id=PRIVACY_RECEIPT_ID,
            consent_receipt_ids=consent_receipt_ids,
            maximum_sensitivity=Sensitivity.HOUSEHOLD,
            month_key="2026-09",
            category="tts",
            usage_ceiling=TtsUsageUnits(category="tts", characters=len(text)),
        )
        return TtsSegmentAttempt(
            template=template,
            text=text,
            text_commitment=COMMITMENT,
            segment_index=index,
            segment_count=count,
            language=language,
            dlp_receipt_id=dlp_receipt_id,
        )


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
) -> tuple[OutputPipeline, RecordingBudget, AttemptRunner, RecordingTurnAttempts]:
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
        runner,
        attempts,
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
) -> tuple[
    LiveCloudVoiceTurnPipeline,
    RecordingBudget,
    RecordingTurnAttempts,
    _Converter,
]:
    output_pipeline, budget, runner, attempts = _output_pipeline(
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
            attempt_factory=_AttemptFactory(),
            attempt_runner=runner,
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
        attempts,
        selected_converter,
    )


async def _collect(stream: AsyncIterator[SpeechChunk]) -> tuple[SpeechChunk, ...]:
    return tuple([chunk async for chunk in stream])


def _assert_attempts_terminal(
    budget: RecordingBudget,
    attempts: RecordingTurnAttempts,
    expected: int,
) -> None:
    assert len(budget.reservation_ids) == expected
    assert len(budget.terminal_pairs) == expected
    assert len(attempts.tracked) == expected
    assert attempts.completed == attempts.tracked
    assert attempts.all_completions_after_budget_commit(budget)


@pytest.mark.asyncio
async def test_live_transcription_attempt_rejects_usage_ceiling_mismatch() -> None:
    captured = _captured_turn()
    pcm = captured.claim_pcm()
    view = memoryview(pcm).toreadonly()
    try:
        attempt = await _AttemptFactory().transcription(
            turn_id=TURN_ID,
            audio_format=TRANSPORT_AUDIO_FORMAT,
            pcm=view,
            duration_ms=captured.duration_ms,
            language_hints=("en", "hi"),
        )
    finally:
        view.release()
        captured.clear()
        pcm[:] = b"\x00" * len(pcm)
        pcm.clear()

    mismatched = SttUsageUnits(
        category="stt",
        audio_millis=attempt.duration_ms + 1,
    )
    with pytest.raises(ValueError, match="^live_transcription_attempt_invalid$"):
        replace(
            attempt,
            template=replace(attempt.template, usage_ceiling=mismatched),
        )


@pytest.mark.asyncio
async def test_live_reasoning_attempt_rejects_usage_ceiling_mismatch() -> None:
    transcript = TranscriptResult(
        request_id=STT_REQUEST_ID,
        text="bolo status",
        language="hinglish",
        duration_ms=1,
    )
    attempt = await _AttemptFactory().reasoning(turn_id=TURN_ID, transcript=transcript)
    mismatched = LlmUsageUnits(
        category="llm",
        input_tokens=attempt.draft.max_input_units,
        output_tokens=attempt.draft.max_output_tokens - 1,
    )

    with pytest.raises(ValueError, match="^live_reasoning_attempt_invalid$"):
        replace(
            attempt,
            template=replace(attempt.template, usage_ceiling=mismatched),
        )


@pytest.mark.asyncio
async def test_live_cloud_pipeline_speaks_answer_text_from_assistant_turn_json() -> None:
    captures = _Captures()
    pipeline, budget, attempts, converter = _pipeline_case(captures=captures)

    chunks = await _collect(pipeline.run(_captured_turn()))

    assert [len(chunk.pcm) for chunk in chunks] == [MAX_TRANSPORT_PCM_FRAME_BYTES, 2, 0]
    assert [chunk.final for chunk in chunks] == [False, False, True]
    assert [chunk.request_id for chunk in chunks] == [LLM_REQUEST_ID] * 3
    assert captures.response_receipts == 1
    assert captures.dlp_inputs == ["Speak this only"]
    assert captures.consent_purposes == [("cloud_tts",)]
    assert captures.tts_texts == ["Speak this only"]
    _assert_attempts_terminal(budget, attempts, 3)
    assert converter.calls == 1
    assert converter.source == TTS_SOURCE_FORMAT
    assert converter.target == TRANSPORT_AUDIO_FORMAT
    assert converter.observed_source == TTS_SOURCE_PCM


@pytest.mark.asyncio
async def test_live_cloud_pipeline_retries_only_proven_unsent_reasoning_attempt() -> None:
    captures = _Captures()
    sol = _RetryOnceSol()
    pipeline, budget, attempts, _converter = _pipeline_case(captures=captures, sol=sol)

    chunks = await _collect(pipeline.run(_captured_turn()))

    assert chunks[-1].final is True
    assert sol.calls == 2
    _assert_attempts_terminal(budget, attempts, 4)
    assert len(budget.released_pairs) == 1


@pytest.mark.asyncio
async def test_live_cloud_pipeline_does_not_retry_sent_reasoning_failure() -> None:
    captures = _Captures()
    sol = _SentFailureSol()
    pipeline, budget, attempts, converter = _pipeline_case(captures=captures, sol=sol)

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await _collect(pipeline.run(_captured_turn()))

    assert sol.calls == 1
    _assert_attempts_terminal(budget, attempts, 2)
    assert budget.released_pairs == set()
    assert captures.tts_texts == []
    assert converter.calls == 0


@pytest.mark.asyncio
async def test_live_cloud_pipeline_cancellation_terminalizes_reserved_stt_attempt() -> None:
    captures = _Captures()
    stt = _BlockingStt()
    owned_pcm = bytearray(b"\x01\x00\x02\x00")
    captured = CapturedTurn.take_ownership(
        turn_id=TURN_ID,
        audio_format=TRANSPORT_AUDIO_FORMAT,
        pcm=owned_pcm,
    )
    pipeline, budget, attempts, converter = _pipeline_case(captures=captures, stt=stt)
    run = asyncio.create_task(_collect(pipeline.run(captured)))

    await stt.entered.wait()
    run.cancel()
    with pytest.raises(asyncio.CancelledError):
        await run

    _assert_attempts_terminal(budget, attempts, 1)
    assert len(budget.released_pairs) == 1
    assert owned_pcm == bytearray()
    assert converter.calls == 0


@pytest.mark.asyncio
async def test_live_cloud_pipeline_rejects_response_request_mismatch_before_output_effects() -> (
    None
):
    captures = _Captures()
    pipeline, budget, attempts, _converter = _pipeline_case(
        captures=captures,
        sol=_Sol(_assistant_response(request_id=uuid4())),
    )

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await _collect(pipeline.run(_captured_turn()))

    assert captures.response_receipts == 0
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    _assert_attempts_terminal(budget, attempts, 2)


@pytest.mark.asyncio
async def test_live_cloud_pipeline_rejects_language_mismatch_before_output_effects() -> None:
    captures = _Captures()
    pipeline, budget, attempts, _converter = _pipeline_case(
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
    _assert_attempts_terminal(budget, attempts, 2)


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
    pipeline, budget, attempts, _converter = _pipeline_case(
        captures=captures,
        sol=_Sol(response_without_usage),
    )

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await _collect(pipeline.run(_captured_turn()))

    assert captures.response_receipts == 0
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    _assert_attempts_terminal(budget, attempts, 2)


@pytest.mark.asyncio
async def test_live_cloud_pipeline_rejects_unhandled_proposals_before_output_effects() -> None:
    captures = _Captures()
    pipeline, budget, attempts, converter = _pipeline_case(
        captures=captures,
        sol=_Sol(_assistant_response(with_proposals=True)),
    )

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await _collect(pipeline.run(_captured_turn()))

    assert captures.response_receipts == 1
    assert captures.dlp_inputs == []
    assert captures.consent_purposes == []
    assert captures.tts_texts == []
    _assert_attempts_terminal(budget, attempts, 2)
    assert converter.calls == 0


@pytest.mark.asyncio
async def test_live_cloud_pipeline_stages_proposals_then_speaks_answer() -> None:
    captures = _Captures()
    pipeline, budget, attempts, converter = _pipeline_case(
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
    _assert_attempts_terminal(budget, attempts, 3)
    assert converter.calls == 1


@pytest.mark.asyncio
async def test_live_cloud_pipeline_prevalidates_output_scope_before_receipt_effects() -> None:
    captures = _Captures()
    pipeline, budget, attempts, _converter = _pipeline_case(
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
    _assert_attempts_terminal(budget, attempts, 0)


@pytest.mark.asyncio
async def test_live_cloud_pipeline_uses_deadline_guard_and_quarantine_for_stt_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(deadline_module, "_CANCEL_OBSERVE_SECONDS", 0.01, raising=False)
    captures = _Captures()
    clock = _DeadlineClock()
    pipeline, _budget, _attempts, _converter = _pipeline_case(
        captures=captures,
        clock=clock,
    )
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

    pipeline._attempt_factory.transcription = (  # type: ignore[method-assign]  # noqa: SLF001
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
    pipeline, _budget, _attempts, converter = _pipeline_case(
        captures=captures,
        tts_items=malformed_source,
    )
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
    pipeline, _budget, _attempts, _converter = _pipeline_case(
        captures=captures,
        tts_items=(first, malformed_later),
    )

    with pytest.raises(LiveCloudVoiceTurnError, match="^live-cloud-voice-turn-rejected$"):
        await anext(pipeline.run(_captured_turn()))


@pytest.mark.asyncio
async def test_live_cloud_pipeline_flattens_segmented_tts_to_one_stable_playback_request() -> None:
    captures = _Captures()
    pipeline, _budget, _attempts, _converter = _pipeline_case(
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
    pipeline, _budget, _attempts, _converter = _pipeline_case(captures=captures)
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

    pipeline, _budget, _attempts, _converter = _pipeline_case(
        captures=captures,
        sol=PrivateFailureSol(),
    )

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
    output_pipeline, budget, runner, _attempts = _output_pipeline(captures)
    blocked_stream = _BlockingCloseTtsStream()
    output_pipeline._tts = _BlockingCloseTts(blocked_stream, budget)  # noqa: SLF001
    pipeline = LiveCloudVoiceTurnPipeline(
        stt=_Stt(),
        llm=_Sol(),
        attempt_factory=_AttemptFactory(),
        attempt_runner=runner,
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
