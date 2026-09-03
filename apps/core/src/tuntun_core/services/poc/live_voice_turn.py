"""Guarded live-cloud voice seam for supervised PTT turns."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import suppress
from typing import Literal
from unicodedata import is_normalized

from tuntun_contracts.base import ContractModel
from tuntun_contracts.poc.framing import MAX_DIRECTION_BYTES, TRANSPORT_AUDIO_FORMAT
from tuntun_contracts.ports import LanguageModelPort, SpeechToTextPort
from tuntun_contracts.provider import ProviderResponse, SanitizedProviderRequest
from tuntun_contracts.speech import AuthorizedTranscriptionRequest, SpeechChunk, TranscriptResult
from tuntun_core.services.providers.output_pipeline import OutputContext, OutputPipeline

from .ports import CapturedTurn, MonotonicClock, VoiceAttemptAuthorizerPort

_LANGUAGE_HINTS: tuple[Literal["en", "hi"], ...] = ("en", "hi")
_REASONING_TIMEOUT_MS = 45_000
_SUPPORTED_TRANSCRIPT_LANGUAGES = frozenset({"en", "hi", "hinglish"})


class LiveCloudVoiceTurnError(RuntimeError):
    """Content-free failure of one guarded live-cloud voice turn."""

    def __init__(self) -> None:
        super().__init__("live-cloud-voice-turn-rejected")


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


class LiveCloudVoiceTurnPipeline:
    """Run STT/SOL through live-cloud adapters and delegate speech output to OutputPipeline."""

    def __init__(
        self,
        *,
        stt: SpeechToTextPort,
        llm: LanguageModelPort,
        authorizer: VoiceAttemptAuthorizerPort,
        output_pipeline: OutputPipeline,
        output_context: OutputContext,
        clock: MonotonicClock,
    ) -> None:
        if (
            not isinstance(stt, SpeechToTextPort)
            or not isinstance(llm, LanguageModelPort)
            or not isinstance(authorizer, VoiceAttemptAuthorizerPort)
            or type(output_pipeline) is not OutputPipeline
            or type(output_context) is not OutputContext
            or not isinstance(clock, MonotonicClock)
        ):
            raise ValueError("invalid-live-cloud-voice-turn-pipeline")
        self._stt = stt
        self._llm = llm
        self._authorizer = authorizer
        self._output_pipeline = output_pipeline
        self._output_context = output_context
        self._clock = clock

    @property
    def clock(self) -> MonotonicClock:
        return self._clock

    async def observe_quarantine(self, *, deadline: float) -> bool:
        del deadline
        return True

    def run(self, captured: CapturedTurn) -> AsyncIterator[SpeechChunk]:
        if type(captured) is not CapturedTurn:
            raise ValueError("invalid-captured-turn")
        return self._run(captured)

    async def _run(self, captured: CapturedTurn) -> AsyncIterator[SpeechChunk]:
        pcm: bytearray | None = None
        view: memoryview | None = None
        try:
            if self._output_context.turn_id != captured.turn_id:
                raise PermissionError("live_voice_context_binding")
            pcm = captured.claim_pcm()
            turn_id = captured.turn_id
            duration_ms = captured.duration_ms

            view = memoryview(pcm).toreadonly()
            try:
                transcription_candidate = await self._authorizer.authorize_transcription(
                    turn_id=turn_id,
                    audio_format=TRANSPORT_AUDIO_FORMAT,
                    pcm=view,
                    duration_ms=duration_ms,
                    language_hints=_LANGUAGE_HINTS,
                )
            finally:
                view.release()
                view = None
            transcription_request = _strict_contract(
                transcription_candidate,
                AuthorizedTranscriptionRequest,
            )
            if transcription_request is None or not self._valid_transcription_request(
                transcription_request,
                turn_id=turn_id,
                audio_bytes=len(pcm),
                duration_ms=duration_ms,
            ):
                raise LiveCloudVoiceTurnError

            transcript_candidate = await self._stt.transcribe(
                transcription_request,
                _one_chunk(pcm),
            )
            _wipe(pcm)
            pcm = None
            transcript = _strict_contract(transcript_candidate, TranscriptResult)
            if transcript is None or not self._valid_transcript(
                transcript,
                request=transcription_request,
                duration_ms=duration_ms,
            ):
                raise LiveCloudVoiceTurnError

            reasoning_candidate = await self._authorizer.authorize_reasoning(
                turn_id=turn_id,
                transcript=transcript,
            )
            reasoning_request = _strict_contract(
                reasoning_candidate,
                SanitizedProviderRequest,
            )
            if reasoning_request is None or not self._valid_reasoning_request(
                reasoning_request,
                turn_id=turn_id,
            ):
                raise LiveCloudVoiceTurnError

            response_candidate = await self._llm.complete(reasoning_request)
            response = _strict_contract(response_candidate, ProviderResponse)
            if response is None or response.request_id != reasoning_request.request_id:
                raise PermissionError("live_voice_response_binding")
            if response.language != transcript.language:
                raise PermissionError("live_voice_language_binding")
            if not is_normalized("NFC", response.text):
                raise LiveCloudVoiceTurnError

            output = await self._output_pipeline.validate(response, reasoning_request.route)
            async for chunk in self._output_pipeline.synthesize(output, self._output_context):
                yield chunk
        finally:
            if view is not None:
                view.release()
            if pcm is not None:
                _wipe(pcm)
            captured.clear()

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
