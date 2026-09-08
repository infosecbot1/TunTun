from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

import pytest
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import RedactionReceipt
from tuntun_core.services.poc.production_live_attempts import LiveVoicePolicySnapshot
from tuntun_core.services.poc.production_tts import ProductionTtsSegmentFactory
from tuntun_core.services.privacy.route_receipts import (
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptV1,
)
from tuntun_core.services.providers.attempts import AttemptAuthorizationContext
from tuntun_core.services.providers.output_pipeline import OutputContext
from tuntun_core.services.providers.redactor import Redactor
from tuntun_core.services.providers.tts_wire import build_openai_tts_wire_request

NOW = datetime(2026, 9, 9, 8, tzinfo=UTC)
ROOT = b"t" * 32
KEY_ID = "phase1-live-tts-v1"
HOUSEHOLD_ID = UUID(int=301)
SUBJECT_ID = UUID(int=302)
SESSION_ID = UUID(int=303)
TURN_ID = UUID(int=304)
CONSENT_ID = UUID(int=305)
PROMPT_SHA256 = "a" * 64
MODEL_SHA256 = "b" * 64


class _Clock:
    def now(self) -> datetime:
        return NOW


class _RedactionReceipts:
    def __init__(self, *, fail: bool = False) -> None:
        self.items: list[RedactionReceipt] = []
        self.fail = fail

    async def record(self, receipt: RedactionReceipt) -> None:
        if self.fail:
            raise RuntimeError("PRIVATE_TTS_SEGMENT")
        self.items.append(receipt)


def _route_receipt(draft: PrivacyRouteReceiptDraft) -> PrivacyRouteReceiptV1:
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


class _PrivacyReceipts:
    def __init__(self) -> None:
        self.drafts: list[PrivacyRouteReceiptDraft] = []

    async def record_once(self, draft: PrivacyRouteReceiptDraft) -> PrivacyRouteReceiptV1:
        self.drafts.append(draft)
        return _route_receipt(draft)


def _policy() -> LiveVoicePolicySnapshot:
    return LiveVoicePolicySnapshot(
        identity_mode="verified_subject",
        identity_confidence_band="high",
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        prompt_bundle_sha256=PROMPT_SHA256,
        policy_version="phase1-live-voice-v1",
        model_manifest_sha256=MODEL_SHA256,
        reasoning_max_input_bytes=65_536,
        reasoning_max_input_units=8_000,
        reasoning_max_output_tokens=1_024,
    )


def _factory(
    *,
    redaction_receipts: _RedactionReceipts | None = None,
) -> tuple[ProductionTtsSegmentFactory, _RedactionReceipts, _PrivacyReceipts]:
    redaction_receipts = redaction_receipts or _RedactionReceipts()
    privacy = _PrivacyReceipts()
    return (
        ProductionTtsSegmentFactory(
            context=OutputContext(HOUSEHOLD_ID, SUBJECT_ID, SESSION_ID, TURN_ID),
            redactor=Redactor(ROOT, KEY_ID),
            redaction_receipts=redaction_receipts,
            privacy_receipts=privacy,
            clock=_Clock(),
            commitment_root=ROOT,
            commitment_key_id=KEY_ID,
            policy=_policy(),
        ),
        redaction_receipts,
        privacy,
    )


@pytest.mark.asyncio
async def test_tts_factory_persists_exact_segment_proof_and_prepares_bound_route() -> None:
    factory, redactions, privacy = _factory()

    redaction = await factory.sanitize_output(
        "Email person@example.test in हिन्दी",
        TURN_ID,
    )
    attempt = factory.tts_segment(
        OutputContext(HOUSEHOLD_ID, SUBJECT_ID, SESSION_ID, TURN_ID),
        redaction,
        0,
        1,
        (CONSENT_ID,),
        "hinglish",
    )

    assert redaction.text == "Email [CONTACT] in हिन्दी"
    assert len(redactions.items) == 1
    receipt = redactions.items[0]
    _, body = build_openai_tts_wire_request(text=redaction.text, model="tts-1")
    assert receipt.receipt_id == redaction.redaction_receipt_id
    assert receipt.output_commitment == commit_private(
        ROOT,
        KEY_ID,
        "provider.request.cloud_tts",
        body,
    )
    assert attempt.template.request_commitment == receipt.output_commitment
    assert attempt.template.input_bytes == attempt.template.max_input_bytes == len(body)
    assert attempt.template.input_units == attempt.template.max_input_units == len(redaction.text)
    assert attempt.template.privacy_receipt_id == receipt.receipt_id
    assert attempt.template.consent_receipt_ids == (CONSENT_ID,)
    assert attempt.language == "hinglish"
    assert "Email" not in repr(redaction)
    assert "CONTACT" not in repr(redaction)
    assert "Email" not in repr(attempt)

    assert attempt.authorization_preparer is not None
    await attempt.authorization_preparer(
        AttemptAuthorizationContext(
            template=attempt.template,
            attempt_id=UUID(int=306),
            budget_reservation_id=UUID(int=307),
            reservation_expires_at=NOW + timedelta(seconds=30),
        )
    )
    route = privacy.drafts[0]
    assert route.purpose == "cloud_tts"
    assert route.request_commitment == receipt.output_commitment
    assert route.redaction_receipt_id == receipt.receipt_id
    assert route.removed_categories == ("email",)
    assert route.language_mode == "hinglish"
    assert route.consent_receipt_ids == (CONSENT_ID,)
    assert route.budget_reservation_id == UUID(int=307)
    assert route.store is False
    assert route.expires_at == NOW + timedelta(seconds=30)


@pytest.mark.asyncio
async def test_tts_factory_rejects_segment_substitution_and_receipt_replay() -> None:
    factory, redactions, privacy = _factory()
    redaction = await factory.sanitize_output("Original segment", TURN_ID)
    substituted = replace(redaction, text="Different segment")
    context = OutputContext(HOUSEHOLD_ID, SUBJECT_ID, SESSION_ID, TURN_ID)

    with pytest.raises(PermissionError, match="^tts_segment_redaction_mismatch$"):
        factory.tts_segment(context, substituted, 0, 1, (CONSENT_ID,), "en")

    attempt = factory.tts_segment(context, redaction, 0, 1, (CONSENT_ID,), "en")
    with pytest.raises(PermissionError, match="^tts_segment_redaction_mismatch$"):
        factory.tts_segment(context, redaction, 0, 1, (CONSENT_ID,), "en")

    assert attempt.text == "Original segment"
    assert len(redactions.items) == 1
    assert privacy.drafts == []


@pytest.mark.asyncio
async def test_tts_redaction_persistence_failure_is_content_free() -> None:
    receipts = _RedactionReceipts(fail=True)
    factory, _, privacy = _factory(redaction_receipts=receipts)

    with pytest.raises(
        PermissionError,
        match="^tts_redaction_receipt_persistence_failed$",
    ) as error:
        await factory.sanitize_output("PRIVATE_TTS_SEGMENT", TURN_ID)

    assert error.value.__cause__ is None
    assert error.value.__context__ is None
    assert "PRIVATE_TTS_SEGMENT" not in repr(error.value)
    assert privacy.drafts == []


def test_tts_factory_rejects_malformed_context_with_stable_error() -> None:
    with pytest.raises(ValueError, match="^tts_output_context_invalid$"):
        ProductionTtsSegmentFactory(
            context=OutputContext(
                cast(UUID, []),
                SUBJECT_ID,
                SESSION_ID,
                TURN_ID,
            ),
            redactor=Redactor(ROOT, KEY_ID),
            redaction_receipts=_RedactionReceipts(),
            privacy_receipts=_PrivacyReceipts(),
            clock=_Clock(),
            commitment_root=ROOT,
            commitment_key_id=KEY_ID,
            policy=_policy(),
        )
