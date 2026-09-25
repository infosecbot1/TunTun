from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol, cast
from unicodedata import category, name, normalize
from uuid import UUID

from tuntun_contracts.base import Commitment, Sensitivity, parse_contract_json
from tuntun_contracts.budget import TtsUsageUnits
from tuntun_contracts.provider import ProviderResponse, RouteAuthorization, RouteConsumption
from tuntun_contracts.speech import AuthorizedSynthesisRequest, SpeechChunk
from tuntun_core.services.providers._stream_cleanup import close_streams, join_cleanup
from tuntun_core.services.providers.attempts import (
    AttemptTemplate,
    AuthorizationPreparer,
    RetryPolicy,
)
from tuntun_core.services.providers.consent_guard import ConsentEvidence
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_core.services.providers.tts_wire import build_openai_tts_wire_request


@dataclass(frozen=True, slots=True)
class OutputContext:
    household_id: UUID
    subject_id: UUID | None
    session_id: UUID
    turn_id: UUID


@dataclass(frozen=True, slots=True)
class ValidatedAssistantOutput:
    turn: AssistantTurn
    route: RouteAuthorization
    response_receipt: VerifiedProviderResponseReceipt


@dataclass(frozen=True, repr=False, slots=True)
class SanitizedTtsSegment:
    """Content-bearing ephemeral result backed by one persisted redaction receipt."""

    text: str
    redaction_receipt_id: UUID
    output_commitment: Commitment
    removed_categories: tuple[str, ...]
    policy_version: str
    maximum_sensitivity: Sensitivity

    def __post_init__(self) -> None:
        if (
            type(self.text) is not str
            or self.text != normalize("NFC", self.text)
            or not 1 <= len(self.text) <= 4_096
            or type(self.redaction_receipt_id) is not UUID
            or self.redaction_receipt_id.int == 0
            or type(self.output_commitment) is not Commitment
            or not _valid_removed_categories(self.removed_categories)
            or type(self.policy_version) is not str
            or self.policy_version != normalize("NFC", self.policy_version)
            or not 1 <= len(self.policy_version.encode("utf-8")) <= 128
            or type(self.maximum_sensitivity) is not Sensitivity
        ):
            raise ValueError("sanitized_tts_segment_invalid")


def _valid_removed_categories(value: object) -> bool:
    if (
        type(value) is not tuple
        or len(value) > 16
        or any(
            type(category) is not str
            or category != normalize("NFC", category)
            or not 1 <= len(category) <= 64
            for category in value
        )
    ):
        return False
    return tuple(sorted(set(value))) == value


@dataclass(frozen=True, repr=False, slots=True)
class TtsSegmentAttempt:
    """One detached TTS segment whose route is bound after budget reservation."""

    template: AttemptTemplate
    text: str
    text_commitment: Commitment
    segment_index: int
    segment_count: int
    language: Literal["en", "hi", "hinglish"]
    dlp_receipt_id: UUID
    authorization_preparer: AuthorizationPreparer | None = None

    def __post_init__(self) -> None:
        template = self.template
        try:
            _, provider_body = build_openai_tts_wire_request(
                text=self.text,
                model=template.model,
            )
        except (AttributeError, TypeError, ValueError):
            provider_body = b""
        if (
            type(template) is not AttemptTemplate
            or template.purpose != "cloud_tts"
            or template.category != "tts"
            or template.provider != "openai"
            or type(self.text) is not str
            or self.text != normalize("NFC", self.text)
            or not 1 <= len(self.text) <= 4_096
            or type(self.text_commitment) is not Commitment
            or self.text_commitment != template.request_commitment
            or type(self.segment_index) is not int
            or type(self.segment_count) is not int
            or not 1 <= self.segment_count <= 256
            or not 0 <= self.segment_index < self.segment_count
            or self.language not in {"en", "hi", "hinglish"}
            or type(self.dlp_receipt_id) is not UUID
            or self.dlp_receipt_id.int == 0
            or template.input_bytes != len(provider_body)
            or template.max_input_bytes != len(provider_body)
            or template.max_input_units != len(self.text)
            or template.input_units != len(self.text)
            or type(template.usage_ceiling) is not TtsUsageUnits
            or template.usage_ceiling.characters != len(self.text)
            or template.sanitized_input_commitment is not None
            or template.qwen_fallback_claim_id is not None
            or (
                self.authorization_preparer is not None
                and template.privacy_receipt_id != self.dlp_receipt_id
            )
            or (
                self.authorization_preparer is not None
                and not callable(self.authorization_preparer)
            )
        ):
            raise ValueError("tts_segment_attempt_invalid")

    def bind(self, route: RouteAuthorization) -> AuthorizedSynthesisRequest:
        if type(route) is not RouteAuthorization or not _route_matches_tts_template(
            route,
            self.template,
            dynamic_privacy_receipt=self.authorization_preparer is not None,
        ):
            raise PermissionError("tts_segment_route_mismatch")
        return AuthorizedSynthesisRequest(
            request_id=self.template.request_id,
            turn_id=self.template.turn_id,
            text=self.text,
            text_commitment=self.text_commitment,
            segment_index=self.segment_index,
            segment_count=self.segment_count,
            language=self.language,
            dlp_receipt_id=self.dlp_receipt_id,
            route=route,
        )


def _route_matches_tts_template(
    route: RouteAuthorization,
    template: AttemptTemplate,
    *,
    dynamic_privacy_receipt: bool,
) -> bool:
    privacy_matches = (
        type(route.privacy_receipt_id) is UUID and route.privacy_receipt_id.int != 0
        if dynamic_privacy_receipt
        else route.privacy_receipt_id == template.privacy_receipt_id
    )
    return (
        route.request_id == template.request_id
        and route.purpose == template.purpose
        and route.household_id == template.household_id
        and route.subject_id == template.subject_id
        and route.session_id == template.session_id
        and route.turn_id == template.turn_id
        and route.provider == template.provider
        and route.model == template.model
        and route.request_commitment == template.request_commitment
        and route.max_input_bytes == template.max_input_bytes
        and route.max_input_units == template.max_input_units
        and privacy_matches
        and route.consent_receipt_ids == template.consent_receipt_ids
        and route.maximum_sensitivity == template.maximum_sensitivity
        and route.sanitized_input_commitment == template.sanitized_input_commitment
        and route.qwen_fallback_claim_id == template.qwen_fallback_claim_id
    )


class AssistantProposalHandlerPort(Protocol):
    async def stage(
        self,
        output: ValidatedAssistantOutput,
        context: OutputContext,
    ) -> object: ...


class BoundedSentenceSegmenter:
    """Split bilingual assistant text without truncating or breaking Unicode clusters."""

    _TERMINATORS = frozenset({".", "!", "?", "।"})

    def sentences(
        self,
        text: str,
        *,
        max_chars: int,
        max_segments: int,
    ) -> tuple[str, ...]:
        if (
            type(text) is not str
            or text != normalize("NFC", text)
            or not text.strip()
            or type(max_chars) is not int
            or not 1 <= max_chars <= 4_096
            or type(max_segments) is not int
            or not 1 <= max_segments <= 256
        ):
            raise ValueError("assistant output text invalid")
        remaining = text.strip()
        segments: list[str] = []
        while remaining:
            if len(segments) >= max_segments:
                raise ValueError("assistant output segment limit")
            if len(remaining) <= max_chars:
                segment = remaining
                remaining = ""
            else:
                boundary = self._preferred_boundary(remaining, max_chars)
                if boundary <= 0:
                    raise ValueError("assistant output segment boundary")
                segment = remaining[:boundary].strip()
                remaining = remaining[boundary:].strip()
            if not segment or len(segment) > max_chars:
                raise ValueError("assistant output segment boundary")
            segments.append(segment)
        return tuple(segments)

    @classmethod
    def _preferred_boundary(cls, text: str, maximum: int) -> int:
        sentence_boundary = 0
        for index, character in enumerate(text[:maximum], start=1):
            if character in cls._TERMINATORS and (index == len(text) or text[index].isspace()):
                sentence_boundary = index
        if sentence_boundary:
            return sentence_boundary
        whitespace_boundary = max(
            (index for index in range(1, maximum + 1) if text[index - 1].isspace()),
            default=0,
        )
        if whitespace_boundary:
            return whitespace_boundary
        boundary = maximum
        while boundary > 0 and not cls._unicode_boundary_is_safe(text, boundary):
            boundary -= 1
        return boundary

    @staticmethod
    def _unicode_boundary_is_safe(text: str, boundary: int) -> bool:
        if boundary <= 0 or boundary >= len(text):
            return boundary == len(text)
        previous = text[boundary - 1]
        following = text[boundary]
        previous_name = name(previous, "")
        return not (
            category(following).startswith("M")
            or previous in {"\u200c", "\u200d"}
            or following in {"\u200c", "\u200d"}
            or "VIRAMA" in previous_name
            or "HALANT" in previous_name
            or "\U0001f3fb" <= following <= "\U0001f3ff"
        )


class OutputPipeline:
    def __init__(
        self,
        dlp: Any,
        consent: Any,
        attempt_runner: Any,
        segmenter: Any,
        template_factory: Any,
        tts: Any,
        response_receipts: Any,
        clock: Any,
        *,
        proposal_handler: AssistantProposalHandlerPort | None = None,
    ) -> None:
        self._dlp = dlp
        self._consent = consent
        self._attempt_runner = attempt_runner
        self._segmenter = segmenter
        self._template_factory = template_factory
        self._tts = tts
        self._response_receipts = response_receipts
        self._clock = clock
        self._proposal_handler = proposal_handler

    async def validate(
        self,
        provider_response: ProviderResponse,
        route: RouteAuthorization,
    ) -> ValidatedAssistantOutput:
        if type(provider_response) is not ProviderResponse:
            raise TypeError("provider_response must be an exact ProviderResponse")
        if type(route) is not RouteAuthorization:
            raise TypeError("route must be an exact RouteAuthorization")
        if provider_response.request_id != route.request_id or route.purpose != "cloud_reasoning":
            raise PermissionError("provider_response_receipt_binding")
        if provider_response.provider_usage_receipt_id is None:
            raise PermissionError("provider_response_usage_unverified")
        turn = parse_contract_json(
            AssistantTurn,
            provider_response.text.encode("utf-8", errors="strict"),
            max_bytes=32_000,
            require_canonical=False,
        )
        if provider_response.language != turn.answer_language:
            raise ValueError("assistant output language mismatch")
        receipt = await self._response_receipts.record(
            route,
            turn,
            provider_usage_receipt_id=provider_response.provider_usage_receipt_id,
        )
        verified = await self._response_receipts.require_exact(
            receipt.receipt_id,
            route,
            turn,
            provider_usage_receipt_id=provider_response.provider_usage_receipt_id,
        )
        return ValidatedAssistantOutput(turn=turn, route=route, response_receipt=verified)

    async def synthesize(
        self,
        output: ValidatedAssistantOutput,
        context: OutputContext,
    ) -> AsyncIterator[SpeechChunk]:
        if type(output) is not ValidatedAssistantOutput:
            raise TypeError("output must be an exact ValidatedAssistantOutput")
        if type(context) is not OutputContext:
            raise TypeError("context must be an exact OutputContext")
        output.response_receipt.require_scope(
            context.household_id,
            context.subject_id,
            context.session_id,
            context.turn_id,
        )
        if output.turn.memory_proposals or output.turn.action_proposals:
            if self._proposal_handler is None:
                raise RuntimeError("assistant_proposal_handler_required")
            staging_failed = False
            try:
                await self._proposal_handler.stage(output, context)
            except Exception:
                staging_failed = True
            if staging_failed:
                raise RuntimeError("assistant_proposal_staging_failed")
        segments = self._segmenter.sentences(
            output.turn.answer_text,
            max_chars=4_096,
            max_segments=256,
        )
        if (
            type(segments) is not tuple
            or not 1 <= len(segments) <= 256
            or any(
                type(segment) is not str
                or segment != normalize("NFC", segment)
                or not 1 <= len(segment) <= 4_096
                for segment in segments
            )
        ):
            raise ValueError("assistant output segment empty")
        dlp_receipt_ids: set[UUID] = set()
        for index, raw_segment in enumerate(segments):
            consent_checked_at = self._clock.now()
            consent_candidate = await self._consent.require(
                context.household_id,
                context.subject_id,
                context.session_id,
                ("cloud_tts",),
                consent_checked_at,
            )
            consent_receipt_ids = _require_tts_consent_evidence(
                consent_candidate,
                context=context,
                checked_at=consent_checked_at,
            )
            redaction = await self._dlp.sanitize_output(
                raw_segment,
                context.turn_id,
            )
            if type(redaction) is not SanitizedTtsSegment:
                raise PermissionError("tts_segment_redaction_invalid")
            dlp_receipt_id = redaction.redaction_receipt_id
            if dlp_receipt_id in dlp_receipt_ids:
                raise PermissionError("tts_segment_redaction_invalid")
            dlp_receipt_ids.add(dlp_receipt_id)
            attempt = self._template_factory.tts_segment(
                context,
                redaction,
                index,
                len(segments),
                consent_receipt_ids,
                output.turn.answer_language,
            )
            if type(attempt) is not TtsSegmentAttempt:
                raise TypeError("tts_segment_factory_result_invalid")
            if attempt.template.consent_receipt_ids != consent_receipt_ids:
                raise PermissionError("tts_segment_consent_receipt_mismatch")
            if (
                attempt.text != redaction.text
                or attempt.dlp_receipt_id != dlp_receipt_id
                or attempt.text_commitment != redaction.output_commitment
                or attempt.template.request_commitment != redaction.output_commitment
                or attempt.template.maximum_sensitivity != redaction.maximum_sensitivity
                or attempt.language != output.turn.answer_language
            ):
                raise PermissionError("tts_segment_evidence_mismatch")

            def invoke(
                route: RouteAuthorization,
                _consumption: RouteConsumption,
                request_attempt: TtsSegmentAttempt = attempt,
            ) -> AsyncIterator[SpeechChunk]:
                request = request_attempt.bind(route)
                return cast(AsyncIterator[SpeechChunk], self._tts.synthesize(request))

            stream = self._attempt_runner.stream(
                attempt.template,
                RetryPolicy(max_attempts=2, base_delay_ms=1),
                invoke,
                prepare_authorization=attempt.authorization_preparer,
            )
            try:
                async for chunk in stream:
                    yield chunk
            finally:
                await join_cleanup(close_streams(stream))


def _require_tts_consent_evidence(
    candidate: object,
    *,
    context: OutputContext,
    checked_at: object,
) -> tuple[UUID, ...]:
    if (
        type(candidate) is not tuple
        or len(candidate) != 1
        or type(checked_at) is not datetime
        or checked_at.tzinfo is None
        or checked_at.utcoffset() is None
    ):
        raise PermissionError("cloud_tts_consent_evidence_invalid")
    evidence = candidate[0]
    if (
        type(evidence) is not ConsentEvidence
        or type(evidence.receipt_id) is not UUID
        or evidence.receipt_id.int == 0
        or evidence.household_id != context.household_id
        or evidence.subject_id != context.subject_id
        or evidence.session_id != (context.session_id if context.subject_id is None else None)
        or evidence.purpose != "cloud_tts"
        or (
            evidence.expires_at is not None
            and (
                type(evidence.expires_at) is not datetime
                or evidence.expires_at.tzinfo is None
                or evidence.expires_at.utcoffset() is None
                or evidence.expires_at <= checked_at
            )
        )
    ):
        raise PermissionError("cloud_tts_consent_evidence_invalid")
    return (evidence.receipt_id,)
