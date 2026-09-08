from __future__ import annotations

from base64 import b64encode
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import LlmUsageUnits, SttUsageUnits
from tuntun_core.services.privacy.route_receipts import (
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptV1,
)
from tuntun_core.services.providers.attempts import (
    AttemptAuthorizationContext,
    AttemptTemplate,
)
from tuntun_core.services.providers.privacy_route_attempts import (
    PrivacyRouteAttemptMetadata,
    PrivacyRouteAttemptPreparer,
)

NOW = datetime(2026, 9, 8, 12, tzinfo=UTC)
RECEIPT_ID = UUID(int=101)
ATTEMPT_ID = UUID(int=102)
RESERVATION_ID = UUID(int=103)
REDACTION_RECEIPT_ID = UUID(int=104)


def _commitment(value: str = "A") -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="route-hmac-v1",
        value_b64=b64encode(value.encode("ascii") * 32).decode("ascii"),
    )


def _template() -> AttemptTemplate:
    return AttemptTemplate(
        request_id=UUID(int=110),
        purpose="cloud_reasoning",
        household_id=UUID(int=111),
        subject_id=UUID(int=112),
        session_id=UUID(int=113),
        turn_id=UUID(int=114),
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=_commitment("A"),
        max_input_bytes=32_000,
        max_input_units=8_000,
        input_bytes=1_024,
        input_units=1_024,
        privacy_receipt_id=REDACTION_RECEIPT_ID,
        consent_receipt_ids=(UUID(int=115),),
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        month_key="2026-09",
        category="llm",
        usage_ceiling=LlmUsageUnits(
            category="llm",
            input_tokens=8_000,
            output_tokens=4_096,
        ),
        sanitized_input_commitment=_commitment("B"),
    )


def _metadata() -> PrivacyRouteAttemptMetadata:
    return PrivacyRouteAttemptMetadata(
        identity_mode="verified_subject",
        identity_confidence_band="high",
        language_mode="hinglish",
        removed_categories=("exact_location",),
        prompt_bundle_sha256="a" * 64,
        policy_version="phase1-poc-privacy-v1",
        model_manifest_sha256="b" * 64,
        memory_item_count=0,
        memory_item_types=(),
        redaction_receipt_id=REDACTION_RECEIPT_ID,
        outcome="authorized",
        retention_actions=("provider_store_false", "local_commitments_only"),
    )


def _receipt(draft: PrivacyRouteReceiptDraft) -> PrivacyRouteReceiptV1:
    return PrivacyRouteReceiptV1(
        schema_version="tuntun.privacy-route-receipt.v1",
        receipt_id=draft.receipt_id,
        request_id=draft.request_id,
        attempt_id=draft.attempt_id,
        purpose=draft.purpose,
        budget_category=draft.budget_category,
        household_id=draft.household_id,
        subject_id=draft.subject_id,
        session_id=draft.session_id,
        turn_id=draft.turn_id,
        correlation_id=draft.correlation_id,
        identity_mode=draft.identity_mode,
        identity_confidence_band=draft.identity_confidence_band,
        language_mode=draft.language_mode,
        removed_categories=draft.removed_categories,
        maximum_outbound_sensitivity=draft.maximum_outbound_sensitivity,
        provider=draft.provider,
        model=draft.model,
        request_commitment=draft.request_commitment,
        max_input_bytes=draft.max_input_bytes,
        max_input_units=draft.max_input_units,
        prompt_bundle_sha256=draft.prompt_bundle_sha256,
        policy_version=draft.policy_version,
        model_manifest_sha256=draft.model_manifest_sha256,
        store=draft.store,
        memory_item_count=draft.memory_item_count,
        memory_item_types=draft.memory_item_types,
        consent_receipt_ids=draft.consent_receipt_ids,
        redaction_receipt_id=draft.redaction_receipt_id,
        budget_reservation_id=draft.budget_reservation_id,
        outcome=draft.outcome,
        retention_actions=draft.retention_actions,
        expires_at=draft.expires_at,
        receipt_hmac_key_id="privacy-route-hmac-v1",
        receipt_hmac_b64="A" * 43 + "=",
    )


class _Repository:
    def __init__(self, *, drift_field: str | None = None) -> None:
        self.drafts: list[PrivacyRouteReceiptDraft] = []
        self.drift_field = drift_field

    async def record_once(self, draft: PrivacyRouteReceiptDraft) -> PrivacyRouteReceiptV1:
        self.drafts.append(draft)
        receipt = _receipt(draft)
        if self.drift_field is not None:
            receipt = receipt.model_copy(update={self.drift_field: UUID(int=999)})
        return receipt


def _context() -> AttemptAuthorizationContext:
    return AttemptAuthorizationContext(
        template=_template(),
        attempt_id=ATTEMPT_ID,
        budget_reservation_id=RESERVATION_ID,
        reservation_expires_at=NOW + timedelta(seconds=30),
    )


@pytest.mark.asyncio
async def test_preparer_records_exact_reservation_bound_privacy_route_receipt() -> None:
    repository = _Repository()
    preparer = PrivacyRouteAttemptPreparer(
        repository,
        _metadata(),
        receipt_id_factory=lambda: RECEIPT_ID,
    )

    receipt_id = await preparer.prepare(_context())

    assert receipt_id == RECEIPT_ID
    assert len(repository.drafts) == 1
    draft = repository.drafts[0]
    template = _template()
    assert draft.receipt_id == RECEIPT_ID
    assert draft.request_id == template.request_id
    assert draft.attempt_id == ATTEMPT_ID
    assert draft.budget_reservation_id == RESERVATION_ID
    assert draft.expires_at == NOW + timedelta(seconds=30)
    assert draft.request_commitment == template.sanitized_input_commitment
    assert draft.redaction_receipt_id == REDACTION_RECEIPT_ID
    assert draft.consent_receipt_ids == template.consent_receipt_ids
    assert draft.store is False


@pytest.mark.asyncio
@pytest.mark.parametrize("drift_field", ("receipt_id", "attempt_id", "budget_reservation_id"))
async def test_preparer_rejects_repository_receipt_binding_drift(drift_field: str) -> None:
    preparer = PrivacyRouteAttemptPreparer(
        _Repository(drift_field=drift_field),
        _metadata(),
        receipt_id_factory=lambda: RECEIPT_ID,
    )

    with pytest.raises(PermissionError, match="^privacy_route_attempt_receipt_mismatch$"):
        await preparer.prepare(_context())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_receipt_id",
    (UUID(int=0), REDACTION_RECEIPT_ID, UUID(int=115)),
)
async def test_preparer_rejects_reserved_or_zero_receipt_id_before_write(
    bad_receipt_id: UUID,
) -> None:
    repository = _Repository()
    preparer = PrivacyRouteAttemptPreparer(
        repository,
        _metadata(),
        receipt_id_factory=lambda: bad_receipt_id,
    )

    with pytest.raises(PermissionError, match="^privacy_route_attempt_receipt_id_invalid$"):
        await preparer.prepare(_context())

    assert repository.drafts == []


def test_stt_dynamic_receipt_cannot_reuse_the_template_seed_id() -> None:
    template = replace(
        _template(),
        purpose="cloud_stt",
        category="stt",
        provider="openai",
        model="gpt-transcribe",
        privacy_receipt_id=UUID(int=130),
        sanitized_input_commitment=None,
        usage_ceiling=SttUsageUnits(category="stt", audio_millis=1_024),
    )
    metadata = replace(_metadata(), redaction_receipt_id=None)
    preparer = PrivacyRouteAttemptPreparer(
        _Repository(),
        metadata,
        receipt_id_factory=lambda: template.privacy_receipt_id,
    )
    context = replace(_context(), template=template)

    with pytest.raises(PermissionError, match="^privacy_route_attempt_receipt_id_invalid$"):
        preparer.draft_for(context)


def test_reasoning_metadata_must_bind_template_redaction_receipt() -> None:
    metadata = replace(_metadata(), redaction_receipt_id=UUID(int=999))
    preparer = PrivacyRouteAttemptPreparer(
        _Repository(),
        metadata,
        receipt_id_factory=lambda: RECEIPT_ID,
    )

    with pytest.raises(PermissionError, match="^privacy_route_attempt_metadata_mismatch$"):
        preparer.draft_for(_context())
