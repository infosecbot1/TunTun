"""Production preparation of one exact redacted TTS segment."""

from __future__ import annotations

import hmac
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID, uuid4

from tuntun_contracts.base import Commitment
from tuntun_contracts.budget import TtsUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import RedactionReceipt
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.privacy.route_receipts import (
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptV1,
)
from tuntun_core.services.providers.attempts import AttemptTemplate
from tuntun_core.services.providers.output_pipeline import (
    OutputContext,
    SanitizedTtsSegment,
    TtsSegmentAttempt,
)
from tuntun_core.services.providers.privacy_route_attempts import (
    PrivacyRouteAttemptMetadata,
    PrivacyRouteAttemptPreparer,
)
from tuntun_core.services.providers.redactor import Redactor
from tuntun_core.services.providers.tts_wire import build_openai_tts_wire_request

from .production_live_attempts import LiveVoicePolicySnapshot

_MODEL = "tts-1"
_RETENTION_ACTIONS = ("provider_store_false", "ram_only_turn_cleanup")


class RedactionReceiptWriter(Protocol):
    async def record(self, receipt: RedactionReceipt) -> None: ...


class PrivacyRouteReceiptWriter(Protocol):
    async def record_once(self, draft: PrivacyRouteReceiptDraft) -> PrivacyRouteReceiptV1: ...


class WallClock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, repr=False, slots=True)
class _PreparedTtsSegment:
    output_commitment: Commitment
    removed_categories: tuple[str, ...]
    policy_version: str


class ProductionTtsSegmentFactory:
    """Redact, persist, and consume one content-minimized segment proof."""

    def __init__(
        self,
        *,
        context: OutputContext,
        redactor: Redactor,
        redaction_receipts: RedactionReceiptWriter,
        privacy_receipts: PrivacyRouteReceiptWriter,
        clock: WallClock,
        commitment_root: bytes,
        commitment_key_id: str,
        policy: LiveVoicePolicySnapshot,
        request_id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        if type(context) is not OutputContext or not _valid_context(context):
            raise ValueError("tts_output_context_invalid")
        if type(redactor) is not Redactor:
            raise TypeError("tts_redactor_required")
        if not callable(getattr(redaction_receipts, "record", None)):
            raise TypeError("tts_redaction_writer_required")
        if not callable(getattr(privacy_receipts, "record_once", None)):
            raise TypeError("tts_privacy_writer_required")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("tts_clock_required")
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("tts_commitment_root_invalid")
        if (
            type(commitment_key_id) is not str
            or not 1 <= len(commitment_key_id.encode("utf-8")) <= 128
        ):
            raise ValueError("tts_commitment_key_id_invalid")
        if type(policy) is not LiveVoicePolicySnapshot:
            raise TypeError("tts_policy_snapshot_required")
        if not callable(request_id_factory):
            raise TypeError("tts_request_id_factory_required")
        self._context = context
        self._redactor = redactor
        self._redaction_receipts = redaction_receipts
        self._privacy_receipts = privacy_receipts
        self._clock = clock
        self._root = commitment_root
        self._key_id = commitment_key_id
        self._policy = policy
        self._request_id_factory = request_id_factory
        self._prepared: dict[UUID, _PreparedTtsSegment] = {}
        self._issued_ids: set[UUID] = set()

    async def sanitize_output(self, text: str, turn_id: UUID) -> SanitizedTtsSegment:
        self._require_turn(turn_id)
        receipt: RedactionReceipt | None = None
        redaction: SanitizedTtsSegment | None = None
        try:
            draft = self._redactor.sanitize(
                purpose="cloud_tts",
                session_label=str(self._context.session_id),
                system_text=None,
                user_text=text,
                memory_texts=(),
            )
            sanitized_text = draft.user_text
            _, body = build_openai_tts_wire_request(
                text=sanitized_text,
                model=_MODEL,
            )
            receipt = self._redactor.finalize(
                draft,
                purpose="cloud_tts",
                canonical_provider_body=body,
                policy_version=self._policy.policy_version,
                maximum_sensitivity=self._policy.maximum_sensitivity,
            )
            expected = commit_private(
                self._root,
                self._key_id,
                "provider.request.cloud_tts",
                body,
            )
            if not _commitment_matches(receipt.output_commitment, expected):
                raise PermissionError
            self._claim_external_id(receipt.receipt_id)
            redaction = SanitizedTtsSegment(
                text=sanitized_text,
                redaction_receipt_id=receipt.receipt_id,
                output_commitment=receipt.output_commitment,
                removed_categories=receipt.removed_categories,
                policy_version=receipt.policy_version,
                maximum_sensitivity=receipt.maximum_sensitivity,
            )
        except Exception:
            pass
        if receipt is None or redaction is None:
            raise PermissionError("tts_segment_redaction_failed")
        persistence_failed = False
        try:
            await self._redaction_receipts.record(receipt)
        except Exception:
            persistence_failed = True
        if persistence_failed:
            raise PermissionError("tts_redaction_receipt_persistence_failed")
        self._prepared[receipt.receipt_id] = _PreparedTtsSegment(
            output_commitment=receipt.output_commitment,
            removed_categories=receipt.removed_categories,
            policy_version=receipt.policy_version,
        )
        return redaction

    def tts_segment(
        self,
        context: OutputContext,
        redaction: SanitizedTtsSegment,
        index: int,
        count: int,
        consent_receipt_ids: tuple[UUID, ...],
        language: Literal["en", "hi", "hinglish"],
    ) -> TtsSegmentAttempt:
        if type(context) is not OutputContext or context != self._context:
            raise PermissionError("tts_segment_context_mismatch")
        if type(redaction) is not SanitizedTtsSegment:
            raise TypeError("exact_sanitized_tts_segment_required")
        prepared = self._prepared.get(redaction.redaction_receipt_id)
        try:
            _, body = build_openai_tts_wire_request(
                text=redaction.text,
                model=_MODEL,
            )
            expected = commit_private(
                self._root,
                self._key_id,
                "provider.request.cloud_tts",
                body,
            )
        except (TypeError, ValueError):
            raise PermissionError("tts_segment_redaction_mismatch") from None
        if (
            prepared is None
            or not _commitment_matches(redaction.output_commitment, expected)
            or not _commitment_matches(prepared.output_commitment, expected)
            or redaction.removed_categories != prepared.removed_categories
            or redaction.policy_version != prepared.policy_version
            or redaction.maximum_sensitivity != self._policy.maximum_sensitivity
            or type(consent_receipt_ids) is not tuple
            or len(consent_receipt_ids) != 1
            or type(consent_receipt_ids[0]) is not UUID
            or consent_receipt_ids[0].int == 0
            or consent_receipt_ids[0] in self._reserved_ids(redaction.redaction_receipt_id)
        ):
            raise PermissionError("tts_segment_redaction_mismatch")
        checked_at = self._clock.now()
        if (
            type(checked_at) is not datetime
            or checked_at.tzinfo is None
            or checked_at.utcoffset() is None
        ):
            raise PermissionError("tts_clock_invalid")
        request_id = self._fresh_id(
            redaction.redaction_receipt_id,
            *consent_receipt_ids,
        )
        template = AttemptTemplate(
            request_id=request_id,
            purpose="cloud_tts",
            household_id=context.household_id,
            subject_id=context.subject_id,
            session_id=context.session_id,
            turn_id=context.turn_id,
            provider="openai",
            model=_MODEL,
            request_commitment=redaction.output_commitment,
            max_input_bytes=len(body),
            max_input_units=len(redaction.text),
            input_bytes=len(body),
            input_units=len(redaction.text),
            privacy_receipt_id=redaction.redaction_receipt_id,
            consent_receipt_ids=consent_receipt_ids,
            maximum_sensitivity=redaction.maximum_sensitivity,
            month_key=singapore_month_key(checked_at),
            category="tts",
            usage_ceiling=TtsUsageUnits(
                category="tts",
                characters=len(redaction.text),
            ),
        )
        preparer = PrivacyRouteAttemptPreparer(
            self._privacy_receipts,
            PrivacyRouteAttemptMetadata(
                identity_mode=self._policy.identity_mode,
                identity_confidence_band=self._policy.identity_confidence_band,
                language_mode=language,
                removed_categories=redaction.removed_categories,
                prompt_bundle_sha256=self._policy.prompt_bundle_sha256,
                policy_version=redaction.policy_version,
                model_manifest_sha256=self._policy.model_manifest_sha256,
                memory_item_count=0,
                memory_item_types=(),
                redaction_receipt_id=redaction.redaction_receipt_id,
                outcome="authorized",
                retention_actions=_RETENTION_ACTIONS,
            ),
        )
        attempt = TtsSegmentAttempt(
            template=template,
            text=redaction.text,
            text_commitment=redaction.output_commitment,
            segment_index=index,
            segment_count=count,
            language=language,
            dlp_receipt_id=redaction.redaction_receipt_id,
            authorization_preparer=preparer.prepare,
        )
        del self._prepared[redaction.redaction_receipt_id]
        return attempt

    def _require_turn(self, turn_id: UUID) -> None:
        if type(turn_id) is not UUID or turn_id != self._context.turn_id:
            raise PermissionError("tts_segment_turn_mismatch")

    def _fresh_id(self, *reserved: UUID) -> UUID:
        value = self._request_id_factory()
        self._claim_external_id(value, *reserved)
        return value

    def _claim_external_id(self, value: UUID, *reserved: UUID) -> None:
        if type(value) is not UUID or value.int == 0 or value in self._reserved_ids(*reserved):
            raise PermissionError("tts_segment_identifier_invalid")
        self._issued_ids.add(value)

    def _reserved_ids(self, *additional: UUID) -> set[UUID]:
        values = {
            self._context.household_id,
            self._context.session_id,
            self._context.turn_id,
            *self._issued_ids,
            *additional,
        }
        if self._context.subject_id is not None:
            values.add(self._context.subject_id)
        return values


def _commitment_matches(actual: Commitment, expected: Commitment) -> bool:
    return (
        type(actual) is Commitment
        and type(expected) is Commitment
        and hmac.compare_digest(actual.algorithm, expected.algorithm)
        and hmac.compare_digest(actual.key_id, expected.key_id)
        and hmac.compare_digest(actual.value_b64, expected.value_b64)
    )


def _valid_context(context: OutputContext) -> bool:
    valid_types = (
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
    )
    if not valid_types:
        return False
    return (
        len(
            {
                context.household_id,
                context.subject_id,
                context.session_id,
                context.turn_id,
            }
        )
        == 4
    )
