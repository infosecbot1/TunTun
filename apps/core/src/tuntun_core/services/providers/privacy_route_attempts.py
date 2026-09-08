"""Reservation-bound privacy-route receipts for provider attempts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from re import fullmatch
from typing import Protocol
from uuid import UUID, uuid4

from tuntun_core.services.privacy.route_receipts import (
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptV1,
)
from tuntun_core.services.providers.attempts import AttemptAuthorizationContext


class PrivacyRouteReceiptWriter(Protocol):
    async def record_once(self, draft: PrivacyRouteReceiptDraft) -> PrivacyRouteReceiptV1: ...


@dataclass(frozen=True, slots=True)
class PrivacyRouteAttemptMetadata:
    """Sanitized, non-reservation evidence shared by one logical attempt."""

    identity_mode: str
    identity_confidence_band: str
    language_mode: str
    removed_categories: tuple[str, ...]
    prompt_bundle_sha256: str
    policy_version: str
    model_manifest_sha256: str
    memory_item_count: int
    memory_item_types: tuple[str, ...]
    redaction_receipt_id: UUID | None
    outcome: str
    retention_actions: tuple[str, ...]

    def __post_init__(self) -> None:
        if (
            not _bounded_text(self.identity_mode, 64)
            or not _bounded_text(self.identity_confidence_band, 32)
            or not _bounded_text(self.language_mode, 32)
            or not _bounded_unique_text_tuple(self.removed_categories, 16, 64)
            or not _sha256(self.prompt_bundle_sha256)
            or not _bounded_text(self.policy_version, 128)
            or not _sha256(self.model_manifest_sha256)
            or type(self.memory_item_count) is not int
            or not 0 <= self.memory_item_count <= 256
            or not _bounded_unique_text_tuple(self.memory_item_types, 16, 64)
            or (self.memory_item_count == 0) != (not self.memory_item_types)
            or (
                self.redaction_receipt_id is not None
                and (
                    type(self.redaction_receipt_id) is not UUID
                    or self.redaction_receipt_id.int == 0
                )
            )
            or not _bounded_text(self.outcome, 64)
            or not 1 <= len(self.retention_actions) <= 16
            or not _bounded_unique_text_tuple(self.retention_actions, 16, 64)
        ):
            raise ValueError("privacy_route_attempt_metadata_invalid")


class PrivacyRouteAttemptPreparer:
    """Persist the exact privacy receipt after reservation and before route authorization."""

    def __init__(
        self,
        repository: PrivacyRouteReceiptWriter,
        metadata: PrivacyRouteAttemptMetadata,
        *,
        receipt_id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        if not callable(getattr(repository, "record_once", None)):
            raise TypeError("privacy route receipt writer required")
        if type(metadata) is not PrivacyRouteAttemptMetadata:
            raise TypeError("exact privacy route attempt metadata required")
        if not callable(receipt_id_factory):
            raise TypeError("privacy route receipt id factory required")
        self._repository = repository
        self._metadata = metadata
        self._receipt_id_factory = receipt_id_factory

    async def prepare(self, context: AttemptAuthorizationContext) -> UUID:
        draft = self.draft_for(context)
        receipt = await self._repository.record_once(draft)
        if type(receipt) is not PrivacyRouteReceiptV1 or not _receipt_matches_draft(
            receipt,
            draft,
        ):
            raise PermissionError("privacy_route_attempt_receipt_mismatch")
        receipt_id = receipt.receipt_id
        if type(receipt_id) is not UUID:
            raise PermissionError("privacy_route_attempt_receipt_mismatch")
        return receipt_id

    def draft_for(self, context: AttemptAuthorizationContext) -> PrivacyRouteReceiptDraft:
        if type(context) is not AttemptAuthorizationContext:
            raise TypeError("exact attempt authorization context required")
        template = context.template
        metadata = self._metadata
        expected_redaction = (
            template.privacy_receipt_id
            if template.purpose in {"cloud_reasoning", "cloud_tts"}
            else None
        )
        if metadata.redaction_receipt_id != expected_redaction:
            raise PermissionError("privacy_route_attempt_metadata_mismatch")
        receipt_id = self._receipt_id_factory()
        reserved_ids = {
            template.request_id,
            template.session_id,
            template.turn_id,
            template.privacy_receipt_id,
            context.attempt_id,
            context.budget_reservation_id,
            *template.consent_receipt_ids,
        }
        if metadata.redaction_receipt_id is not None:
            reserved_ids.add(metadata.redaction_receipt_id)
        if (
            type(receipt_id) is not UUID
            or receipt_id.int == 0
            or receipt_id in reserved_ids
        ):
            raise PermissionError("privacy_route_attempt_receipt_id_invalid")
        request_commitment = (
            template.sanitized_input_commitment
            if template.sanitized_input_commitment is not None
            else template.request_commitment
        )
        return PrivacyRouteReceiptDraft(
            receipt_id=receipt_id,
            request_id=template.request_id,
            attempt_id=context.attempt_id,
            purpose=template.purpose,
            budget_category=template.category,
            household_id=template.household_id,
            subject_id=template.subject_id,
            session_id=template.session_id,
            turn_id=template.turn_id,
            correlation_id=template.request_id,
            identity_mode=metadata.identity_mode,
            identity_confidence_band=metadata.identity_confidence_band,
            language_mode=metadata.language_mode,
            removed_categories=metadata.removed_categories,
            maximum_outbound_sensitivity=template.maximum_sensitivity.value,
            provider=template.provider,
            model=template.model,
            request_commitment=request_commitment,
            max_input_bytes=template.max_input_bytes,
            max_input_units=template.max_input_units,
            prompt_bundle_sha256=metadata.prompt_bundle_sha256,
            policy_version=metadata.policy_version,
            model_manifest_sha256=metadata.model_manifest_sha256,
            store=False,
            memory_item_count=metadata.memory_item_count,
            memory_item_types=metadata.memory_item_types,
            consent_receipt_ids=template.consent_receipt_ids,
            redaction_receipt_id=metadata.redaction_receipt_id,
            budget_reservation_id=context.budget_reservation_id,
            outcome=metadata.outcome,
            retention_actions=metadata.retention_actions,
            expires_at=context.reservation_expires_at,
        )


def _receipt_matches_draft(
    receipt: PrivacyRouteReceiptV1,
    draft: PrivacyRouteReceiptDraft,
) -> bool:
    return (
        receipt.receipt_id == draft.receipt_id
        and receipt.request_id == draft.request_id
        and receipt.attempt_id == draft.attempt_id
        and receipt.purpose == draft.purpose
        and receipt.budget_category == draft.budget_category
        and receipt.household_id == draft.household_id
        and receipt.subject_id == draft.subject_id
        and receipt.session_id == draft.session_id
        and receipt.turn_id == draft.turn_id
        and receipt.correlation_id == draft.correlation_id
        and receipt.identity_mode == draft.identity_mode
        and receipt.identity_confidence_band == draft.identity_confidence_band
        and receipt.language_mode == draft.language_mode
        and receipt.removed_categories == draft.removed_categories
        and receipt.maximum_outbound_sensitivity
        == draft.maximum_outbound_sensitivity
        and receipt.provider == draft.provider
        and receipt.model == draft.model
        and receipt.request_commitment == draft.request_commitment
        and receipt.max_input_bytes == draft.max_input_bytes
        and receipt.max_input_units == draft.max_input_units
        and receipt.prompt_bundle_sha256 == draft.prompt_bundle_sha256
        and receipt.policy_version == draft.policy_version
        and receipt.model_manifest_sha256 == draft.model_manifest_sha256
        and receipt.store is draft.store
        and receipt.memory_item_count == draft.memory_item_count
        and receipt.memory_item_types == draft.memory_item_types
        and receipt.consent_receipt_ids == draft.consent_receipt_ids
        and receipt.redaction_receipt_id == draft.redaction_receipt_id
        and receipt.budget_reservation_id == draft.budget_reservation_id
        and receipt.outcome == draft.outcome
        and receipt.retention_actions == draft.retention_actions
        and receipt.expires_at == draft.expires_at
    )


def _bounded_text(value: object, maximum: int) -> bool:
    return type(value) is str and 1 <= len(value) <= maximum


def _bounded_unique_text_tuple(value: object, maximum_items: int, maximum_text: int) -> bool:
    return (
        type(value) is tuple
        and len(value) <= maximum_items
        and len(set(value)) == len(value)
        and all(_bounded_text(item, maximum_text) for item in value)
    )


def _sha256(value: object) -> bool:
    return type(value) is str and fullmatch(r"[0-9a-f]{64}", value) is not None
