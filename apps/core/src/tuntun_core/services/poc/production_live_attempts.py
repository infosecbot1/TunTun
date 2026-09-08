"""Production attempt preparation for one supervised live-cloud voice turn."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from re import fullmatch
from typing import Literal, Protocol, cast
from uuid import UUID, uuid4

from tuntun_contracts.base import Sensitivity
from tuntun_contracts.budget import SttUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.poc.framing import TRANSPORT_AUDIO_FORMAT
from tuntun_contracts.provider import RedactionReceipt
from tuntun_contracts.speech import AudioFormat, TranscriptResult
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.personalized_turn_context import (
    ProviderTurnContext,
    TranscribedTurn,
)
from tuntun_core.services.privacy.route_receipts import (
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptV1,
)
from tuntun_core.services.providers.attempts import AttemptTemplate
from tuntun_core.services.providers.consent_guard import ConsentEvidence
from tuntun_core.services.providers.fallback import (
    ProductionReasoningTemplateFactory,
    ReasoningRequestDraft,
)
from tuntun_core.services.providers.output_pipeline import OutputContext
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.privacy_route_attempts import (
    PrivacyRouteAttemptMetadata,
    PrivacyRouteAttemptPreparer,
)
from tuntun_core.services.providers.reasoning_wire import (
    build_openai_reasoning_wire_request,
)
from tuntun_core.services.providers.redactor import Redactor

from .live_attempts import LiveReasoningAttempt, LiveTranscriptionAttempt

_MAX_AUDIO_BYTES = 8_388_608
_MAX_AUDIO_MILLIS = 90_000
_REASONING_TIMEOUT_MS = 45_000
_SAFE_TOKEN = r"[a-z0-9_.-]+"
_RETENTION_ACTIONS = ("provider_store_false", "ram_only_turn_cleanup")


class ConsentEvidenceReader(Protocol):
    async def require(
        self,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        purposes: tuple[str, ...],
        now: datetime,
    ) -> tuple[ConsentEvidence, ...]: ...


class PersonalizedContextReader(Protocol):
    async def prepare(
        self,
        turn_id: UUID,
        transcript: TranscribedTurn,
    ) -> ProviderTurnContext: ...


class RedactionReceiptWriter(Protocol):
    async def record(self, receipt: RedactionReceipt) -> None: ...


class PrivacyRouteReceiptWriter(Protocol):
    async def record_once(self, draft: PrivacyRouteReceiptDraft) -> PrivacyRouteReceiptV1: ...


class WallClock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, slots=True)
class LiveVoicePolicySnapshot:
    identity_mode: str
    identity_confidence_band: str
    maximum_sensitivity: Sensitivity
    prompt_bundle_sha256: str
    policy_version: str
    model_manifest_sha256: str
    reasoning_max_input_bytes: int
    reasoning_max_input_units: int
    reasoning_max_output_tokens: int

    def __post_init__(self) -> None:
        if (
            not _safe_token(self.identity_mode, 64)
            or not _safe_token(self.identity_confidence_band, 32)
            or type(self.maximum_sensitivity) is not Sensitivity
            or not _sha256(self.prompt_bundle_sha256)
            or not _safe_token(self.policy_version, 128)
            or not _sha256(self.model_manifest_sha256)
            or type(self.reasoning_max_input_bytes) is not int
            or not 1 <= self.reasoning_max_input_bytes <= 8_388_608
            or type(self.reasoning_max_input_units) is not int
            or not 1 <= self.reasoning_max_input_units <= 1_000_000
            or type(self.reasoning_max_output_tokens) is not int
            or not 1 <= self.reasoning_max_output_tokens <= 16_384
        ):
            raise ValueError("live_voice_policy_snapshot_invalid")


class ProductionLiveVoiceAttemptFactory:
    """Create detached attempts without authorizing or invoking a provider."""

    def __init__(
        self,
        *,
        context: OutputContext,
        consent: ConsentEvidenceReader,
        contexts: PersonalizedContextReader,
        redactor: Redactor,
        redaction_receipts: RedactionReceiptWriter,
        privacy_receipts: PrivacyRouteReceiptWriter,
        templates: ProductionReasoningTemplateFactory,
        clock: WallClock,
        commitment_root: bytes,
        commitment_key_id: str,
        policy: LiveVoicePolicySnapshot,
        request_id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        if type(context) is not OutputContext or not _valid_context(context):
            raise ValueError("live_voice_output_context_invalid")
        if not callable(getattr(consent, "require", None)):
            raise TypeError("live_voice_consent_reader_required")
        if not callable(getattr(contexts, "prepare", None)):
            raise TypeError("live_voice_context_reader_required")
        if type(redactor) is not Redactor:
            raise TypeError("live_voice_redactor_required")
        if not callable(getattr(redaction_receipts, "record", None)):
            raise TypeError("live_voice_redaction_writer_required")
        if not callable(getattr(privacy_receipts, "record_once", None)):
            raise TypeError("live_voice_privacy_writer_required")
        if type(templates) is not ProductionReasoningTemplateFactory:
            raise TypeError("live_voice_reasoning_template_factory_required")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("live_voice_clock_required")
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("live_voice_commitment_root_invalid")
        if not _safe_token(commitment_key_id, 128):
            raise ValueError("live_voice_commitment_key_id_invalid")
        if type(policy) is not LiveVoicePolicySnapshot:
            raise TypeError("live_voice_policy_snapshot_required")
        if not callable(request_id_factory):
            raise TypeError("live_voice_request_id_factory_required")
        self._context = context
        self._consent = consent
        self._contexts = contexts
        self._redactor = redactor
        self._redaction_receipts = redaction_receipts
        self._privacy_receipts = privacy_receipts
        self._templates = templates
        self._clock = clock
        self._root = commitment_root
        self._key_id = commitment_key_id
        self._policy = policy
        self._request_id_factory = request_id_factory
        self._issued_ids: set[UUID] = set()

    async def transcription(
        self,
        *,
        turn_id: UUID,
        audio_format: AudioFormat,
        pcm: memoryview,
        duration_ms: int,
        language_hints: tuple[Literal["en", "hi"], ...],
    ) -> LiveTranscriptionAttempt:
        self._require_turn(turn_id)
        if type(audio_format) is not AudioFormat or audio_format != TRANSPORT_AUDIO_FORMAT:
            raise ValueError("live_voice_transcription_format_invalid")
        if (
            type(pcm) is not memoryview
            or not pcm.readonly
            or pcm.ndim != 1
            or pcm.itemsize != 1
            or not pcm.c_contiguous
            or pcm.format not in {"B", "b", "c"}
            or not 1 <= pcm.nbytes <= _MAX_AUDIO_BYTES
            or pcm.nbytes % 2
        ):
            raise ValueError("live_voice_transcription_audio_invalid")
        expected_duration = ((pcm.nbytes // 2) * 1_000 + 15_999) // 16_000
        if (
            type(duration_ms) is not int
            or duration_ms != expected_duration
            or not 1 <= duration_ms <= _MAX_AUDIO_MILLIS
            or language_hints != ("en", "hi")
        ):
            raise ValueError("live_voice_transcription_binding_invalid")
        checked_at, consent_receipt_ids = await self._require_consent("cloud_stt")
        request_id = self._fresh_id(*consent_receipt_ids)
        privacy_seed_id = self._fresh_id(request_id, *consent_receipt_ids)
        audio = pcm.tobytes()
        commitment = commit_private(
            self._root,
            self._key_id,
            "provider.request.cloud_stt",
            audio,
        )
        del audio
        template = AttemptTemplate(
            request_id=request_id,
            purpose="cloud_stt",
            household_id=self._context.household_id,
            subject_id=self._context.subject_id,
            session_id=self._context.session_id,
            turn_id=turn_id,
            provider="openai",
            model="gpt-transcribe",
            request_commitment=commitment,
            max_input_bytes=pcm.nbytes,
            max_input_units=duration_ms,
            input_bytes=pcm.nbytes,
            input_units=duration_ms,
            privacy_receipt_id=privacy_seed_id,
            consent_receipt_ids=consent_receipt_ids,
            maximum_sensitivity=self._policy.maximum_sensitivity,
            month_key=singapore_month_key(checked_at),
            category="stt",
            usage_ceiling=SttUsageUnits(category="stt", audio_millis=duration_ms),
        )
        preparer = PrivacyRouteAttemptPreparer(
            self._privacy_receipts,
            self._privacy_metadata(
                language_mode="auto_en_hi",
                removed_categories=(),
                redaction_receipt_id=None,
            ),
        )
        return LiveTranscriptionAttempt(
            template=template,
            request_id=request_id,
            turn_id=turn_id,
            audio_format=audio_format,
            audio_commitment=commitment,
            audio_bytes=pcm.nbytes,
            duration_ms=duration_ms,
            language_hints=language_hints,
            authorization_preparer=preparer,
        )

    async def reasoning(
        self,
        *,
        turn_id: UUID,
        transcript: TranscriptResult,
    ) -> LiveReasoningAttempt:
        self._require_turn(turn_id)
        if type(transcript) is not TranscriptResult:
            raise TypeError("live_voice_transcript_required")
        checked_at, consent_receipt_ids = await self._require_consent("cloud_reasoning")
        provider_context = await self._contexts.prepare(
            turn_id,
            TranscribedTurn(
                text=transcript.text,
                stt_language=transcript.language,
            ),
        )
        if (
            type(provider_context) is not ProviderTurnContext
            or provider_context.prompt_bundle_sha256
            != self._policy.prompt_bundle_sha256
        ):
            raise PermissionError("live_voice_prompt_bundle_mismatch")
        system_text, user_text = _system_and_user(provider_context)
        if user_text != transcript.text:
            raise PermissionError("live_voice_provider_context_invalid")
        redacted = self._redactor.sanitize(
            purpose="cloud_reasoning",
            session_label=str(self._context.session_id),
            system_text=system_text,
            user_text=user_text,
            memory_texts=(),
        )
        _, body = build_openai_reasoning_wire_request(
            model="gpt-5.6-sol",
            messages=redacted.provider_messages,
            allowed_tools=(),
            max_output_tokens=self._policy.reasoning_max_output_tokens,
            store=False,
            output_schema=AssistantTurn.model_json_schema(),
        )
        if len(body) > self._policy.reasoning_max_input_bytes:
            raise PermissionError("live_voice_reasoning_input_too_large")
        request_id = self._fresh_id(*consent_receipt_ids)
        receipt = self._redactor.finalize(
            redacted,
            purpose="cloud_reasoning",
            canonical_provider_body=body,
            policy_version=self._policy.policy_version,
            maximum_sensitivity=self._policy.maximum_sensitivity,
            output_binding="sanitized_reasoning_input",
        )
        self._claim_external_id(receipt.receipt_id, request_id, *consent_receipt_ids)
        messages = _reasoning_messages(redacted.provider_messages)
        draft = ReasoningRequestDraft(
            request_id=request_id,
            household_id=self._context.household_id,
            subject_id=self._context.subject_id,
            session_id=self._context.session_id,
            turn_id=turn_id,
            messages=messages,
            allowed_tools=(),
            max_output_tokens=self._policy.reasoning_max_output_tokens,
            store=False,
            redaction_receipt_id=receipt.receipt_id,
            consent_receipt_ids=consent_receipt_ids,
            maximum_sensitivity=self._policy.maximum_sensitivity,
            month_key=singapore_month_key(checked_at),
            max_input_bytes=self._policy.reasoning_max_input_bytes,
            max_input_units=self._policy.reasoning_max_input_units,
            timeout_ms=_REASONING_TIMEOUT_MS,
        )
        template = self._templates.reasoning(
            draft,
            provider="openai",
            model="gpt-5.6-sol",
        )
        if (
            template.sanitized_input_commitment != receipt.output_commitment
            or template.privacy_receipt_id != receipt.receipt_id
            or template.input_bytes != len(body)
        ):
            raise PermissionError("live_voice_reasoning_redaction_mismatch")
        await self._redaction_receipts.record(receipt)
        preparer = PrivacyRouteAttemptPreparer(
            self._privacy_receipts,
            self._privacy_metadata(
                language_mode=provider_context.reply_mode,
                removed_categories=redacted.removed_categories,
                redaction_receipt_id=receipt.receipt_id,
            ),
        )
        return LiveReasoningAttempt(
            template=template,
            draft=draft,
            authorization_preparer=preparer,
        )

    async def _require_consent(self, purpose: str) -> tuple[datetime, tuple[UUID, ...]]:
        checked_at = self._clock.now()
        if (
            type(checked_at) is not datetime
            or checked_at.tzinfo is None
            or checked_at.utcoffset() is None
        ):
            raise PermissionError("live_voice_clock_invalid")
        candidate = await self._consent.require(
            self._context.household_id,
            self._context.subject_id,
            self._context.session_id,
            (purpose,),
            checked_at,
        )
        if type(candidate) is not tuple or len(candidate) != 1:
            raise PermissionError("live_voice_consent_evidence_invalid")
        evidence = candidate[0]
        expected_session = self._context.session_id if self._context.subject_id is None else None
        if (
            type(evidence) is not ConsentEvidence
            or type(evidence.receipt_id) is not UUID
            or evidence.receipt_id.int == 0
            or evidence.household_id != self._context.household_id
            or evidence.subject_id != self._context.subject_id
            or evidence.session_id != expected_session
            or evidence.purpose != purpose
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
            raise PermissionError("live_voice_consent_evidence_invalid")
        return checked_at, (evidence.receipt_id,)

    def _privacy_metadata(
        self,
        *,
        language_mode: str,
        removed_categories: tuple[str, ...],
        redaction_receipt_id: UUID | None,
    ) -> PrivacyRouteAttemptMetadata:
        return PrivacyRouteAttemptMetadata(
            identity_mode=self._policy.identity_mode,
            identity_confidence_band=self._policy.identity_confidence_band,
            language_mode=language_mode,
            removed_categories=removed_categories,
            prompt_bundle_sha256=self._policy.prompt_bundle_sha256,
            policy_version=self._policy.policy_version,
            model_manifest_sha256=self._policy.model_manifest_sha256,
            memory_item_count=0,
            memory_item_types=(),
            redaction_receipt_id=redaction_receipt_id,
            outcome="authorized",
            retention_actions=_RETENTION_ACTIONS,
        )

    def _require_turn(self, turn_id: UUID) -> None:
        if type(turn_id) is not UUID or turn_id != self._context.turn_id:
            raise PermissionError("live_voice_turn_mismatch")

    def _fresh_id(self, *reserved: UUID) -> UUID:
        value = self._request_id_factory()
        self._claim_external_id(value, *reserved)
        return value

    def _claim_external_id(self, value: UUID, *reserved: UUID) -> None:
        context_ids = {
            self._context.household_id,
            self._context.session_id,
            self._context.turn_id,
            *self._issued_ids,
            *reserved,
        }
        if self._context.subject_id is not None:
            context_ids.add(self._context.subject_id)
        if type(value) is not UUID or value.int == 0 or value in context_ids:
            raise PermissionError("live_voice_identifier_invalid")
        self._issued_ids.add(value)


def _system_and_user(context: ProviderTurnContext) -> tuple[str, str]:
    if len(context.messages) != 2:
        raise PermissionError("live_voice_provider_context_invalid")
    system, user = context.messages
    if (
        set(system) != {"role", "content"}
        or set(user) != {"role", "content"}
        or system["role"] != "system"
        or user["role"] != "user"
        or type(system["content"]) is not str
        or type(user["content"]) is not str
    ):
        raise PermissionError("live_voice_provider_context_invalid")
    return system["content"], user["content"]


def _reasoning_messages(
    messages: tuple[object, ...],
) -> tuple[tuple[Literal["system", "user", "assistant"], str], ...]:
    prepared: list[tuple[Literal["system", "user", "assistant"], str]] = []
    for candidate in messages:
        role = getattr(candidate, "role", None)
        content = getattr(candidate, "content", None)
        if role not in {"system", "user", "assistant"} or type(content) is not str:
            raise PermissionError("live_voice_reasoning_messages_invalid")
        prepared.append((cast(Literal["system", "user", "assistant"], role), content))
    return tuple(prepared)


def _valid_context(context: OutputContext) -> bool:
    return (
        type(context.household_id) is UUID
        and context.household_id.int != 0
        and (
            context.subject_id is None
            or (type(context.subject_id) is UUID and context.subject_id.int != 0)
        )
        and type(context.session_id) is UUID
        and context.session_id.int != 0
        and type(context.turn_id) is UUID
        and context.turn_id.int != 0
        and len(
            {
                context.household_id,
                context.subject_id,
                context.session_id,
                context.turn_id,
            }
        )
        == 4
    )


def _safe_token(value: object, maximum: int) -> bool:
    return (
        type(value) is str
        and 1 <= len(value.encode("ascii", errors="ignore")) <= maximum
        and fullmatch(_SAFE_TOKEN, value) is not None
    )


def _sha256(value: object) -> bool:
    return type(value) is str and fullmatch(r"[0-9a-f]{64}", value) is not None
