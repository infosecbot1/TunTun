"""Guarded live-cloud voice seam for supervised PTT turns."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import suppress
from typing import Literal, cast
from unicodedata import is_normalized

from tuntun_contracts.base import ContractModel
from tuntun_contracts.poc.framing import (
    MAX_DIRECTION_BYTES,
    MAX_MEDIA_SAMPLES,
    MAX_PCM_BYTES,
    MAX_TRANSPORT_PCM_FRAME_BYTES,
    TRANSPORT_AUDIO_FORMAT,
)
from tuntun_contracts.ports import AudioConverterPort, LanguageModelPort, SpeechToTextPort
from tuntun_contracts.provider import (
    ProviderResponse,
    RouteAuthorization,
    RouteConsumption,
    SanitizedProviderRequest,
)
from tuntun_contracts.speech import (
    AudioFormat,
    AuthorizedTranscriptionRequest,
    SpeechChunk,
    TranscriptResult,
)
from tuntun_core.services.privacy.operation_lifetime import OperationAttachments
from tuntun_core.services.providers.attempts import RetryPolicy
from tuntun_core.services.providers.output_pipeline import (
    OutputContext,
    OutputPipeline,
    ValidatedAssistantOutput,
)

from .deadlines import (
    DeadlineCleanupIncomplete,
    DeadlineGuard,
    _detach_exception,
    masks_cleanup_incomplete,
)
from .live_attempts import (
    LiveAttemptExecutor,
    LiveReasoningAttempt,
    LiveTranscriptionAttempt,
    LiveVoiceAttemptFactory,
)
from .ports import CapturedTurn, MonotonicClock
from .voice_turn import (
    _cancellation_pending,
    _claim_owner_cancellation,
    _close_all,
    _is_canonical_audio_format,
    _raise_if_cancelling,
    _source_frame_bytes,
)

_LANGUAGE_HINTS: tuple[Literal["en", "hi"], ...] = ("en", "hi")
_STT_SECONDS = 30.0
_REASONING_SECONDS = 45.0
_TTS_SECONDS = 30.0
_PROVIDER_SECONDS = 120.0
_REASONING_TIMEOUT_MS = 45_000
_MAX_SOURCE_SECONDS = 90
_SUPPORTED_TRANSCRIPT_LANGUAGES = frozenset({"en", "hi", "hinglish"})


class LiveCloudVoiceTurnError(RuntimeError):
    """Content-free failure of one guarded live-cloud voice turn."""

    def __init__(self) -> None:
        super().__init__("live-cloud-voice-turn-rejected")

    def __repr__(self) -> str:
        return "LiveCloudVoiceTurnError()"


def _wipe(buffer: bytearray) -> None:
    buffer[:] = b"\x00" * len(buffer)
    with suppress(BufferError):
        buffer.clear()


async def _one_chunk(buffer: bytearray) -> AsyncIterator[bytes]:
    if buffer:
        yield bytes(buffer)


def _strict_contract[ContractT: ContractModel](
    value: object,
    model_type: type[ContractT],
) -> ContractT | None:
    if type(value) is not model_type:
        return None
    try:
        dumped = value.model_dump(mode="python", warnings="error")
        validated = model_type.model_validate(dumped, strict=True)
    except Exception:
        return None
    if dumped != validated.model_dump(mode="python"):
        return None
    return validated


def _route_binds(
    request: AuthorizedTranscriptionRequest | SanitizedProviderRequest,
    *,
    turn_id: object,
    purpose: str,
) -> bool:
    route = request.route
    return (
        route.request_id == request.request_id
        and route.turn_id == turn_id
        and route.purpose == purpose
    )


def _context_binds_route(context: OutputContext, route: object) -> bool:
    if type(context) is not OutputContext or type(route) is not RouteAuthorization:
        return False
    return (
        context.household_id == route.household_id
        and context.subject_id == route.subject_id
        and context.session_id == route.session_id
        and context.turn_id == route.turn_id
    )


def _context_binds_attempt(
    context: OutputContext,
    attempt: LiveTranscriptionAttempt | LiveReasoningAttempt,
) -> bool:
    template = attempt.template
    return (
        context.household_id == template.household_id
        and context.subject_id == template.subject_id
        and context.session_id == template.session_id
        and context.turn_id == template.turn_id
    )


class LiveCloudVoiceTurnPipeline:
    """Run STT/SOL through live-cloud adapters and delegate speech output to OutputPipeline."""

    def __init__(
        self,
        *,
        stt: SpeechToTextPort,
        llm: LanguageModelPort,
        attempt_factory: LiveVoiceAttemptFactory,
        attempt_runner: LiveAttemptExecutor,
        output_pipeline: OutputPipeline,
        output_context: OutputContext,
        converter: AudioConverterPort,
        tts_source_format: AudioFormat,
        clock: MonotonicClock,
        operation_attachments: OperationAttachments | None = None,
    ) -> None:
        if (
            not isinstance(stt, SpeechToTextPort)
            or not isinstance(llm, LanguageModelPort)
            or not isinstance(attempt_factory, LiveVoiceAttemptFactory)
            or not isinstance(attempt_runner, LiveAttemptExecutor)
            or type(output_pipeline) is not OutputPipeline
            or type(output_context) is not OutputContext
            or not isinstance(converter, AudioConverterPort)
            or not _is_canonical_audio_format(tts_source_format)
            or not isinstance(clock, MonotonicClock)
        ):
            raise ValueError("invalid-live-cloud-voice-turn-pipeline")
        self._stt = stt
        self._llm = llm
        self._attempt_factory = attempt_factory
        self._attempt_runner = attempt_runner
        self._output_pipeline = output_pipeline
        self._output_context = output_context
        self._converter = converter
        self._tts_source_format = tts_source_format
        self._deadlines = DeadlineGuard(clock, operation_attachments=operation_attachments)

    @property
    def clock(self) -> MonotonicClock:
        return self._deadlines.clock

    async def observe_quarantine(self, *, deadline: float) -> bool:
        try:
            return await self._deadlines.observe_quarantine(deadline=deadline)
        except BaseException as error:
            self = cast(LiveCloudVoiceTurnPipeline, None)
            deadline = cast(float, None)
            _detach_exception(error)
            raise error from None

    def run(self, captured: CapturedTurn) -> AsyncIterator[SpeechChunk]:
        if type(captured) is not CapturedTurn:
            raise ValueError("invalid-captured-turn")
        return self._run(captured)

    async def _run(self, captured: CapturedTurn) -> AsyncIterator[SpeechChunk]:
        public_owner = asyncio.current_task()
        input_pcm = bytearray()
        source_pcm = bytearray()
        converted_pcm = bytearray()
        transcript_text: list[str] = []
        response_text: list[str] = []
        playback_builder: list[SpeechChunk] = []
        playback_chunks: tuple[SpeechChunk, ...] = ()
        failed = False
        cleanup_incomplete = False
        owner_cancellation: asyncio.CancelledError | None = None
        fatal_failure: BaseException | None = None
        abandoned = False
        view: memoryview | None = None
        transcription_candidate: object | None = None
        transcription_attempt: LiveTranscriptionAttempt | None = None
        transcription_outcome: tuple[AuthorizedTranscriptionRequest, object] | None = None
        transcription_request: AuthorizedTranscriptionRequest | None = None
        transcript_candidate: object | None = None
        transcript: TranscriptResult | None = None
        reasoning_candidate: object | None = None
        reasoning_attempt: LiveReasoningAttempt | None = None
        reasoning_outcome: tuple[SanitizedProviderRequest, object] | None = None
        reasoning_request: SanitizedProviderRequest | None = None
        response_candidate: object | None = None
        response: ProviderResponse | None = None
        output_candidate: object | None = None
        output: ValidatedAssistantOutput | None = None
        try:
            if self._output_context.turn_id != captured.turn_id:
                raise LiveCloudVoiceTurnError
            input_pcm = captured.claim_pcm()
            turn_id = captured.turn_id
            duration_ms = captured.duration_ms

            provider_deadline = self._deadlines.deadline_after(_PROVIDER_SECONDS)
            stt_deadline = min(
                self._deadlines.deadline_after(_STT_SECONDS),
                provider_deadline,
            )

            view = memoryview(input_pcm).toreadonly()
            try:
                transcription_candidate = await self._deadlines.run(
                    self._attempt_factory.transcription(
                        turn_id=turn_id,
                        audio_format=TRANSPORT_AUDIO_FORMAT,
                        pcm=view,
                        duration_ms=duration_ms,
                        language_hints=_LANGUAGE_HINTS,
                    ),
                    deadline=stt_deadline,
                )
                _raise_if_cancelling()
            finally:
                view.release()
                view = None
            if type(transcription_candidate) is not LiveTranscriptionAttempt:
                raise LiveCloudVoiceTurnError
            transcription_attempt = transcription_candidate
            if (
                not _context_binds_attempt(self._output_context, transcription_attempt)
                or transcription_attempt.turn_id != turn_id
                or transcription_attempt.audio_format != TRANSPORT_AUDIO_FORMAT
                or transcription_attempt.audio_bytes != len(input_pcm)
                or transcription_attempt.duration_ms != duration_ms
                or transcription_attempt.language_hints != _LANGUAGE_HINTS
            ):
                raise LiveCloudVoiceTurnError

            async def invoke_transcription(
                route: RouteAuthorization,
                consumption: RouteConsumption,
            ) -> tuple[AuthorizedTranscriptionRequest, object]:
                del consumption
                owned_attempt = transcription_attempt
                if owned_attempt is None:
                    raise LiveCloudVoiceTurnError
                request = owned_attempt.bind(route)
                if not self._valid_transcription_request(
                    request,
                    turn_id=turn_id,
                    audio_bytes=len(input_pcm),
                    duration_ms=duration_ms,
                ):
                    raise LiveCloudVoiceTurnError
                audio = _one_chunk(input_pcm)
                cancelled = False
                try:
                    candidate = await self._stt.transcribe(request, audio)
                    _raise_if_cancelling()
                    return request, candidate
                except asyncio.CancelledError:
                    cancelled = True
                    raise
                finally:
                    await _close_all(
                        audio,
                        deadlines=self._deadlines,
                        protected_tasks=(public_owner,) if public_owner is not None else (),
                        preserve_cancellation=cancelled,
                    )

            transcription_outcome = await self._deadlines.run(
                self._attempt_runner.run(
                    transcription_attempt.template,
                    RetryPolicy(max_attempts=1, base_delay_ms=0),
                    invoke_transcription,
                    prepare_authorization=(
                        None
                        if transcription_attempt.authorization_preparer is None
                        else transcription_attempt.authorization_preparer.prepare
                    ),
                ),
                deadline=stt_deadline,
            )
            _raise_if_cancelling()
            if transcription_outcome is None:
                raise LiveCloudVoiceTurnError
            transcription_request, transcript_candidate = transcription_outcome
            _wipe(input_pcm)
            transcript = _strict_contract(transcript_candidate, TranscriptResult)
            if transcript is None or not self._valid_transcript(
                transcript,
                request=transcription_request,
                duration_ms=duration_ms,
            ):
                raise LiveCloudVoiceTurnError
            transcript_text.append(transcript.text)

            reasoning_deadline = min(
                self._deadlines.deadline_after(_REASONING_SECONDS),
                provider_deadline,
            )
            reasoning_candidate = await self._deadlines.run(
                self._attempt_factory.reasoning(
                    turn_id=turn_id,
                    transcript=transcript,
                ),
                deadline=reasoning_deadline,
            )
            _raise_if_cancelling()
            if type(reasoning_candidate) is not LiveReasoningAttempt:
                raise LiveCloudVoiceTurnError
            reasoning_attempt = reasoning_candidate
            if reasoning_attempt.draft.turn_id != turn_id or not _context_binds_attempt(
                self._output_context, reasoning_attempt
            ):
                raise LiveCloudVoiceTurnError

            async def invoke_reasoning(
                route: RouteAuthorization,
                consumption: RouteConsumption,
            ) -> tuple[SanitizedProviderRequest, object]:
                del consumption
                owned_attempt = reasoning_attempt
                if owned_attempt is None:
                    raise LiveCloudVoiceTurnError
                request = owned_attempt.bind(route)
                if not self._valid_reasoning_request(
                    request, turn_id=turn_id
                ) or not _context_binds_route(self._output_context, request.route):
                    raise LiveCloudVoiceTurnError
                candidate = await self._llm.complete(request)
                _raise_if_cancelling()
                return request, candidate

            reasoning_outcome = await self._deadlines.run(
                self._attempt_runner.run(
                    reasoning_attempt.template,
                    RetryPolicy(max_attempts=2, base_delay_ms=1),
                    invoke_reasoning,
                    prepare_authorization=(
                        None
                        if reasoning_attempt.authorization_preparer is None
                        else reasoning_attempt.authorization_preparer.prepare
                    ),
                ),
                deadline=reasoning_deadline,
            )
            _raise_if_cancelling()
            if reasoning_outcome is None:
                raise LiveCloudVoiceTurnError
            reasoning_request, response_candidate = reasoning_outcome
            response = _strict_contract(response_candidate, ProviderResponse)
            if response is None or response.request_id != reasoning_request.request_id:
                raise LiveCloudVoiceTurnError
            if response.language != transcript.language:
                raise LiveCloudVoiceTurnError
            if not is_normalized("NFC", response.text):
                raise LiveCloudVoiceTurnError
            response_text.append(response.text)

            output_candidate = await self._deadlines.run(
                self._output_pipeline.validate(response, reasoning_request.route),
                deadline=reasoning_deadline,
            )
            if type(output_candidate) is not ValidatedAssistantOutput:
                raise LiveCloudVoiceTurnError
            output = output_candidate

            tts_deadline = min(
                self._deadlines.deadline_after(_TTS_SECONDS),
                provider_deadline,
            )

            async def buffer_owned_source() -> int:
                owned_output = output
                if owned_output is None:
                    raise LiveCloudVoiceTurnError
                try:
                    return await self._buffer_output_source(
                        owned_output,
                        destination=source_pcm,
                        protected_owner=public_owner,
                    )
                finally:
                    if abandoned:
                        _wipe(source_pcm)

            source_samples = await self._deadlines.run(
                buffer_owned_source(),
                deadline=tts_deadline,
            )

            async def buffer_owned_conversion() -> None:
                owned_input = _one_chunk(source_pcm)
                owned_stream: AsyncIterator[bytes] | None = None
                conversion_cancelled = False
                try:
                    owned_stream = self._converter.convert(
                        owned_input,
                        self._tts_source_format,
                        TRANSPORT_AUDIO_FORMAT,
                    )
                    await self._buffer_converted(
                        owned_stream,
                        source_samples=source_samples,
                        destination=converted_pcm,
                        protected_owner=public_owner,
                    )
                except asyncio.CancelledError:
                    conversion_cancelled = True
                    raise
                finally:
                    try:
                        await _close_all(
                            owned_input,
                            deadlines=self._deadlines,
                            protected_tasks=((public_owner,) if public_owner is not None else ()),
                            preserve_cancellation=conversion_cancelled,
                            defer_pending_cancellation=True,
                        )
                    finally:
                        if abandoned:
                            _wipe(converted_pcm)

            await self._deadlines.run(
                buffer_owned_conversion(),
                deadline=tts_deadline,
            )
            _wipe(source_pcm)

            request_id = reasoning_request.request_id
            sequence = 0
            for offset in range(0, len(converted_pcm), MAX_TRANSPORT_PCM_FRAME_BYTES):
                playback_builder.append(
                    SpeechChunk(
                        request_id=request_id,
                        sequence=sequence,
                        pcm=bytes(converted_pcm[offset : offset + MAX_TRANSPORT_PCM_FRAME_BYTES]),
                        final=False,
                    )
                )
                sequence += 1
            playback_builder.append(
                SpeechChunk(
                    request_id=request_id,
                    sequence=sequence,
                    pcm=b"",
                    final=True,
                )
            )
            playback_chunks = tuple(playback_builder)
            playback_builder.clear()
            _wipe(converted_pcm)
            view = None
            transcription_candidate = None
            transcription_attempt = None
            transcription_outcome = None
            transcription_request = None
            transcript_candidate = None
            transcript = None
            reasoning_candidate = None
            reasoning_attempt = None
            reasoning_outcome = None
            reasoning_request = None
            response_candidate = None
            response = None
            output_candidate = None
            output = None
            transcript_text.clear()
            response_text.clear()
            for playback_chunk in playback_chunks:
                yield playback_chunk
        except asyncio.CancelledError as error:
            if _cancellation_pending():
                owner_cancellation = await _claim_owner_cancellation()
            elif masks_cleanup_incomplete(error):
                cleanup_incomplete = True
            else:
                failed = True
        except DeadlineCleanupIncomplete:
            if _cancellation_pending():
                owner_cancellation = await _claim_owner_cancellation()
            else:
                cleanup_incomplete = True
        except BaseExceptionGroup as error:
            if _cancellation_pending():
                owner_cancellation = await _claim_owner_cancellation()
            elif masks_cleanup_incomplete(error):
                cleanup_incomplete = True
            else:
                failed = True
        except LiveCloudVoiceTurnError as error:
            if _cancellation_pending():
                owner_cancellation = await _claim_owner_cancellation()
            elif masks_cleanup_incomplete(error):
                cleanup_incomplete = True
            else:
                failed = True
        except Exception as error:
            if _cancellation_pending():
                owner_cancellation = await _claim_owner_cancellation()
            elif masks_cleanup_incomplete(error):
                cleanup_incomplete = True
            else:
                failed = True
        except BaseException as error:
            if _cancellation_pending():
                owner_cancellation = await _claim_owner_cancellation()
            else:
                fatal_failure = error
        finally:
            abandoned = True
            if view is not None:
                view.release()
            captured.clear()
            _wipe(input_pcm)
            _wipe(source_pcm)
            _wipe(converted_pcm)
            transcript_text.clear()
            response_text.clear()
            view = None
            transcription_candidate = None
            transcription_attempt = None
            transcription_outcome = None
            transcription_request = None
            transcript_candidate = None
            transcript = None
            reasoning_candidate = None
            reasoning_attempt = None
            reasoning_outcome = None
            reasoning_request = None
            response_candidate = None
            response = None
            output_candidate = None
            output = None
            playback_builder.clear()
            playback_chunks = ()
        if owner_cancellation is not None:
            _detach_exception(owner_cancellation)
            raise owner_cancellation from None
        if fatal_failure is not None:
            fatal = fatal_failure
            fatal_failure = None
            _detach_exception(fatal)
            raise fatal from None
        if cleanup_incomplete:
            raise DeadlineCleanupIncomplete
        if failed:
            raise LiveCloudVoiceTurnError

    @staticmethod
    def _valid_transcription_request(
        request: AuthorizedTranscriptionRequest,
        *,
        turn_id: object,
        audio_bytes: int,
        duration_ms: int,
    ) -> bool:
        return (
            request.turn_id == turn_id
            and request.audio_format == TRANSPORT_AUDIO_FORMAT
            and request.audio_bytes == audio_bytes
            and request.duration_ms == duration_ms
            and request.language_hints == _LANGUAGE_HINTS
            and request.audio_commitment == request.route.request_commitment
            and request.route.provider == "openai"
            and request.route.model == "gpt-transcribe"
            and request.route.max_input_bytes >= audio_bytes
            and 1 <= audio_bytes <= MAX_DIRECTION_BYTES
            and _route_binds(request, turn_id=turn_id, purpose="cloud_stt")
        )

    @staticmethod
    def _valid_transcript(
        transcript: TranscriptResult,
        *,
        request: AuthorizedTranscriptionRequest,
        duration_ms: int,
    ) -> bool:
        return (
            transcript.request_id == request.request_id
            and transcript.language in _SUPPORTED_TRANSCRIPT_LANGUAGES
            and transcript.duration_ms == duration_ms
            and type(transcript.text) is str
            and is_normalized("NFC", transcript.text)
        )

    @staticmethod
    def _valid_reasoning_request(
        request: SanitizedProviderRequest,
        *,
        turn_id: object,
    ) -> bool:
        return (
            bool(request.messages)
            and request.allowed_tools == ()
            and request.store is False
            and request.timeout_ms == _REASONING_TIMEOUT_MS
            and request.provider.value == "openai"
            and request.route.provider == "openai"
            and request.model == "gpt-5.6-sol"
            and request.route.model == "gpt-5.6-sol"
            and _route_binds(request, turn_id=turn_id, purpose="cloud_reasoning")
        )

    async def _buffer_output_source(
        self,
        output: ValidatedAssistantOutput,
        *,
        destination: bytearray,
        protected_owner: asyncio.Task[object] | None,
    ) -> int:
        current_request_id: object | None = None
        expected_sequence = 0
        completed_segments = 0
        payload_seen = False
        valid = True
        frame_bytes = _source_frame_bytes(self._tts_source_format)
        source_cancelled = False
        stream: AsyncIterator[SpeechChunk] | None = None
        iterator: AsyncIterator[SpeechChunk] | None = None
        candidate: object | None = None
        chunk: SpeechChunk | None = None
        try:
            stream = self._output_pipeline.synthesize(output, self._output_context)
            iterator = aiter(stream)
            while True:
                try:
                    candidate = await anext(iterator)
                except StopAsyncIteration:
                    break
                _raise_if_cancelling()
                chunk = _strict_contract(candidate, SpeechChunk)
                if chunk is None or type(chunk.pcm) is not bytes:
                    valid = False
                    candidate = None
                    chunk = None
                    continue
                if current_request_id is None:
                    current_request_id = chunk.request_id
                    expected_sequence = 0
                    payload_seen = False
                if chunk.request_id != current_request_id or chunk.sequence != expected_sequence:
                    valid = False
                else:
                    expected_sequence += 1
                if chunk.final:
                    if chunk.pcm or not payload_seen:
                        valid = False
                    else:
                        completed_segments += 1
                    current_request_id = None
                    expected_sequence = 0
                    payload_seen = False
                    candidate = None
                    chunk = None
                    continue
                if (
                    not chunk.pcm
                    or len(chunk.pcm) > MAX_PCM_BYTES
                    or len(chunk.pcm) % frame_bytes
                    or len(destination) + len(chunk.pcm) > MAX_DIRECTION_BYTES
                ):
                    valid = False
                    candidate = None
                    chunk = None
                    continue
                destination.extend(chunk.pcm)
                payload_seen = True
                if (
                    len(destination) // frame_bytes
                    > self._tts_source_format.sample_rate_hz * _MAX_SOURCE_SECONDS
                ):
                    valid = False
                candidate = None
                chunk = None
            _raise_if_cancelling()
            if (
                not valid
                or current_request_id is not None
                or completed_segments == 0
                or not destination
            ):
                raise LiveCloudVoiceTurnError
            return len(destination) // frame_bytes
        except asyncio.CancelledError:
            source_cancelled = True
            raise
        finally:
            try:
                targets = (
                    (iterator, stream)
                    if iterator is not None and stream is not None and iterator is not stream
                    else (iterator if iterator is not None else stream,)
                )
                await _close_all(
                    *targets,
                    deadlines=self._deadlines,
                    protected_tasks=(protected_owner,) if protected_owner is not None else (),
                    preserve_cancellation=source_cancelled,
                    defer_pending_cancellation=True,
                )
            finally:
                stream = None
                iterator = None
                candidate = None
                chunk = None

    async def _buffer_converted(
        self,
        stream: AsyncIterator[bytes],
        *,
        source_samples: int,
        destination: bytearray,
        protected_owner: asyncio.Task[object] | None,
    ) -> None:
        iterator: AsyncIterator[bytes] | None = None
        candidate: object | None = None
        conversion_cancelled = False
        try:
            iterator = aiter(stream)
            while True:
                try:
                    candidate = await anext(iterator)
                except StopAsyncIteration:
                    break
                _raise_if_cancelling()
                if (
                    type(candidate) is not bytes
                    or not candidate
                    or len(candidate) > MAX_PCM_BYTES
                    or len(candidate) % 2
                    or len(destination) + len(candidate) > MAX_DIRECTION_BYTES
                ):
                    raise LiveCloudVoiceTurnError
                destination.extend(candidate)
                if len(destination) // 2 > MAX_MEDIA_SAMPLES:
                    raise LiveCloudVoiceTurnError
                candidate = None
            _raise_if_cancelling()
            if not destination:
                raise LiveCloudVoiceTurnError
            converted_samples = len(destination) // 2
            if (
                abs(
                    converted_samples * self._tts_source_format.sample_rate_hz
                    - source_samples * TRANSPORT_AUDIO_FORMAT.sample_rate_hz
                )
                > self._tts_source_format.sample_rate_hz
            ):
                raise LiveCloudVoiceTurnError
        except asyncio.CancelledError:
            conversion_cancelled = True
            raise
        finally:
            try:
                await _close_all(
                    *((iterator, stream) if iterator is not None else (stream,)),
                    deadlines=self._deadlines,
                    protected_tasks=(protected_owner,) if protected_owner is not None else (),
                    preserve_cancellation=conversion_cancelled,
                    defer_pending_cancellation=True,
                )
            finally:
                iterator = None
                candidate = None
