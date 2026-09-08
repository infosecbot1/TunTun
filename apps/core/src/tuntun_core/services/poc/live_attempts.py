"""Immutable attempt drafts for the supervised live-cloud voice path."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol, runtime_checkable
from uuid import UUID

from tuntun_contracts.base import Commitment
from tuntun_contracts.budget import LlmUsageUnits, SttUsageUnits
from tuntun_contracts.provider import (
    RouteAuthorization,
    RouteConsumption,
    SanitizedProviderRequest,
)
from tuntun_contracts.speech import (
    AudioFormat,
    AuthorizedTranscriptionRequest,
    TranscriptResult,
)
from tuntun_core.services.providers.attempts import (
    AttemptAuthorizationContext,
    AttemptTemplate,
    AuthorizationPreparer,
    RetryPolicy,
)
from tuntun_core.services.providers.fallback import ReasoningRequestDraft


@runtime_checkable
class LiveAttemptAuthorizationPreparer(Protocol):
    async def prepare(self, context: AttemptAuthorizationContext) -> UUID: ...


@runtime_checkable
class LiveAttemptExecutor(Protocol):
    """Core-facing attempt seam; production policy stays outside the POC service."""

    def run(
        self,
        template: AttemptTemplate,
        policy: RetryPolicy,
        invoke: Callable[[RouteAuthorization, RouteConsumption], Awaitable[Any]],
        *,
        prepare_authorization: AuthorizationPreparer | None = None,
    ) -> Awaitable[Any]: ...


def _route_matches_template(
    route: RouteAuthorization,
    template: AttemptTemplate,
    *,
    dynamic_privacy_receipt: bool,
) -> bool:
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
        and (
            (
                type(route.privacy_receipt_id) is UUID
                and route.privacy_receipt_id.int != 0
            )
            if dynamic_privacy_receipt
            else route.privacy_receipt_id == template.privacy_receipt_id
        )
        and route.consent_receipt_ids == template.consent_receipt_ids
        and route.maximum_sensitivity == template.maximum_sensitivity
        and route.sanitized_input_commitment == template.sanitized_input_commitment
        and route.qwen_fallback_claim_id == template.qwen_fallback_claim_id
    )


@dataclass(frozen=True, slots=True)
class LiveTranscriptionAttempt:
    """One detached STT request draft plus its budget/route template."""

    template: AttemptTemplate
    request_id: UUID
    turn_id: UUID
    audio_format: AudioFormat
    audio_commitment: Commitment
    audio_bytes: int
    duration_ms: int
    language_hints: tuple[Literal["en", "hi"], ...]
    authorization_preparer: LiveAttemptAuthorizationPreparer | None = None

    def __post_init__(self) -> None:
        template = self.template
        if (
            type(template) is not AttemptTemplate
            or template.purpose != "cloud_stt"
            or template.category != "stt"
            or template.provider != "openai"
            or template.model != "gpt-transcribe"
            or type(self.request_id) is not UUID
            or self.request_id != template.request_id
            or type(self.turn_id) is not UUID
            or self.turn_id != template.turn_id
            or type(self.audio_format) is not AudioFormat
            or type(self.audio_commitment) is not Commitment
            or self.audio_commitment != template.request_commitment
            or type(self.audio_bytes) is not int
            or not 1 <= self.audio_bytes <= template.max_input_bytes
            or self.audio_bytes != template.input_bytes
            or type(self.duration_ms) is not int
            or not 1 <= self.duration_ms <= template.max_input_units
            or self.duration_ms != template.input_units
            or type(template.usage_ceiling) is not SttUsageUnits
            or template.usage_ceiling.audio_millis != self.duration_ms
            or type(self.language_hints) is not tuple
            or not self.language_hints
            or len(set(self.language_hints)) != len(self.language_hints)
            or any(language not in {"en", "hi"} for language in self.language_hints)
            or template.sanitized_input_commitment is not None
            or template.qwen_fallback_claim_id is not None
            or (
                self.authorization_preparer is not None
                and not isinstance(
                    self.authorization_preparer,
                    LiveAttemptAuthorizationPreparer,
                )
            )
        ):
            raise ValueError("live_transcription_attempt_invalid")

    def bind(self, route: RouteAuthorization) -> AuthorizedTranscriptionRequest:
        if type(route) is not RouteAuthorization or not _route_matches_template(
            route,
            self.template,
            dynamic_privacy_receipt=self.authorization_preparer is not None,
        ):
            raise PermissionError("live_transcription_route_mismatch")
        return AuthorizedTranscriptionRequest(
            request_id=self.request_id,
            turn_id=self.turn_id,
            audio_format=self.audio_format,
            audio_commitment=self.audio_commitment,
            audio_bytes=self.audio_bytes,
            duration_ms=self.duration_ms,
            language_hints=self.language_hints,
            route=route,
        )


@dataclass(frozen=True, repr=False, slots=True)
class LiveReasoningAttempt:
    """One sanitized reasoning draft plus its budget/route template."""

    template: AttemptTemplate
    draft: ReasoningRequestDraft
    authorization_preparer: LiveAttemptAuthorizationPreparer | None = None

    def __post_init__(self) -> None:
        template = self.template
        draft = self.draft
        if (
            type(template) is not AttemptTemplate
            or type(draft) is not ReasoningRequestDraft
            or template.purpose != "cloud_reasoning"
            or template.category != "llm"
            or template.request_id != draft.request_id
            or template.household_id != draft.household_id
            or template.subject_id != draft.subject_id
            or template.session_id != draft.session_id
            or template.turn_id != draft.turn_id
            or template.max_input_bytes != draft.max_input_bytes
            or template.max_input_units != draft.max_input_units
            or template.privacy_receipt_id != draft.redaction_receipt_id
            or template.consent_receipt_ids != draft.consent_receipt_ids
            or template.maximum_sensitivity != draft.maximum_sensitivity
            or template.month_key != draft.month_key
            or not 1 <= template.input_bytes <= template.max_input_bytes
            or not 1 <= template.input_units <= template.max_input_units
            or template.input_units != min(draft.max_input_units, template.input_bytes)
            or type(template.usage_ceiling) is not LlmUsageUnits
            or template.usage_ceiling.input_tokens != draft.max_input_units
            or template.usage_ceiling.output_tokens != draft.max_output_tokens
            or template.sanitized_input_commitment is None
            or (
                self.authorization_preparer is not None
                and not isinstance(
                    self.authorization_preparer,
                    LiveAttemptAuthorizationPreparer,
                )
            )
        ):
            raise ValueError("live_reasoning_attempt_invalid")

    def bind(self, route: RouteAuthorization) -> SanitizedProviderRequest:
        if type(route) is not RouteAuthorization or not _route_matches_template(
            route,
            self.template,
            dynamic_privacy_receipt=self.authorization_preparer is not None,
        ):
            raise PermissionError("live_reasoning_route_mismatch")
        return self.draft.to_provider_request(route)


@runtime_checkable
class LiveVoiceAttemptFactory(Protocol):
    """Create detached attempts before any budget reservation or provider effect."""

    async def transcription(
        self,
        *,
        turn_id: UUID,
        audio_format: AudioFormat,
        pcm: memoryview,
        duration_ms: int,
        language_hints: tuple[Literal["en", "hi"], ...],
    ) -> LiveTranscriptionAttempt: ...

    async def reasoning(
        self,
        *,
        turn_id: UUID,
        transcript: TranscriptResult,
    ) -> LiveReasoningAttempt: ...
