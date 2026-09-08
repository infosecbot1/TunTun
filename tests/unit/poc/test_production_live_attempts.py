from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.poc.framing import TRANSPORT_AUDIO_FORMAT
from tuntun_contracts.provider import RedactionReceipt
from tuntun_contracts.speech import TranscriptResult
from tuntun_core.services.personalized_turn_context import (
    ProviderTurnContext,
    TranscribedTurn,
    provider_messages_sha256,
)
from tuntun_core.services.poc.production_live_attempts import (
    LiveVoicePolicySnapshot,
    ProductionLiveVoiceAttemptFactory,
)
from tuntun_core.services.privacy.route_receipts import (
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptV1,
)
from tuntun_core.services.providers.attempts import AttemptAuthorizationContext
from tuntun_core.services.providers.consent_guard import ConsentEvidence
from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
from tuntun_core.services.providers.output_pipeline import OutputContext
from tuntun_core.services.providers.redactor import Redactor

NOW = datetime(2026, 9, 9, 8, tzinfo=UTC)
ROOT = b"p" * 32
KEY_ID = "phase1-live-voice-v1"
HOUSEHOLD_ID = UUID(int=201)
SUBJECT_ID = UUID(int=202)
SESSION_ID = UUID(int=203)
TURN_ID = UUID(int=204)
PROMPT_SHA256 = "a" * 64
MODEL_SHA256 = "b" * 64


class _Clock:
    def now(self) -> datetime:
        return NOW


class _Consent:
    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    async def require(
        self,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        purposes: tuple[str, ...],
        now: datetime,
    ) -> tuple[ConsentEvidence, ...]:
        assert household_id == HOUSEHOLD_ID
        assert subject_id == SUBJECT_ID
        assert session_id == SESSION_ID
        assert now == NOW
        self.calls.append(purposes)
        return (
            ConsentEvidence(
                receipt_id=UUID(int=210 + len(self.calls)),
                household_id=HOUSEHOLD_ID,
                subject_id=SUBJECT_ID,
                session_id=None,
                purpose=purposes[0],
                expires_at=NOW + timedelta(minutes=5),
            ),
        )


class _Contexts:
    def __init__(
        self,
        *,
        prompt_sha256: str = PROMPT_SHA256,
        substitute_user: str | None = None,
    ) -> None:
        self.prompt_sha256 = prompt_sha256
        self.substitute_user = substitute_user
        self.transcribed: list[TranscribedTurn] = []

    async def prepare(self, turn_id: UUID, transcript: TranscribedTurn) -> ProviderTurnContext:
        assert turn_id == TURN_ID
        self.transcribed.append(transcript)
        messages = (
            {"role": "system", "content": "Be concise and follow the speaker's language."},
            {
                "role": "user",
                "content": (
                    transcript.text if self.substitute_user is None else self.substitute_user
                ),
            },
        )
        return ProviderTurnContext(
            messages=messages,
            reply_mode="hinglish",
            prompt_bundle_sha256=self.prompt_sha256,
            provider_messages_sha256=provider_messages_sha256(messages),
        )


class _RedactionReceipts:
    def __init__(self) -> None:
        self.items: list[RedactionReceipt] = []

    async def record(self, receipt: RedactionReceipt) -> None:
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


def _factory(
    *,
    consent: _Consent | None = None,
    contexts: _Contexts | None = None,
    redaction_receipts: _RedactionReceipts | None = None,
    privacy_receipts: _PrivacyReceipts | None = None,
) -> tuple[
    ProductionLiveVoiceAttemptFactory,
    _Consent,
    _Contexts,
    _RedactionReceipts,
    _PrivacyReceipts,
]:
    consent = consent or _Consent()
    contexts = contexts or _Contexts()
    redaction_receipts = redaction_receipts or _RedactionReceipts()
    privacy_receipts = privacy_receipts or _PrivacyReceipts()
    policy = LiveVoicePolicySnapshot(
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
    return (
        ProductionLiveVoiceAttemptFactory(
            context=OutputContext(HOUSEHOLD_ID, SUBJECT_ID, SESSION_ID, TURN_ID),
            consent=consent,
            contexts=contexts,
            redactor=Redactor(ROOT, KEY_ID),
            redaction_receipts=redaction_receipts,
            privacy_receipts=privacy_receipts,
            templates=ProductionReasoningTemplateFactory(
                commitment_root=ROOT,
                key_id=KEY_ID,
            ),
            clock=_Clock(),
            commitment_root=ROOT,
            commitment_key_id=KEY_ID,
            policy=policy,
        ),
        consent,
        contexts,
        redaction_receipts,
        privacy_receipts,
    )


@pytest.mark.asyncio
async def test_transcription_attempt_binds_audio_consent_and_reserved_privacy_receipt() -> None:
    factory, consent, _contexts, redactions, privacy = _factory()
    pcm = bytearray(b"\x01\x00" * 160)
    view = memoryview(pcm).toreadonly()
    try:
        attempt = await factory.transcription(
            turn_id=TURN_ID,
            audio_format=TRANSPORT_AUDIO_FORMAT,
            pcm=view,
            duration_ms=10,
            language_hints=("en", "hi"),
        )
    finally:
        view.release()

    assert consent.calls == [("cloud_stt",)]
    assert redactions.items == []
    assert attempt.template.request_commitment == commit_private(
        ROOT,
        KEY_ID,
        "provider.request.cloud_stt",
        bytes(pcm),
    )
    assert attempt.template.input_bytes == len(pcm)
    assert attempt.template.input_units == 10
    assert attempt.authorization_preparer is not None
    await attempt.authorization_preparer.prepare(
        AttemptAuthorizationContext(
            template=attempt.template,
            attempt_id=UUID(int=220),
            budget_reservation_id=UUID(int=221),
            reservation_expires_at=NOW + timedelta(seconds=30),
        )
    )
    assert len(privacy.drafts) == 1
    draft = privacy.drafts[0]
    assert draft.purpose == "cloud_stt"
    assert draft.redaction_receipt_id is None
    assert draft.budget_reservation_id == UUID(int=221)
    assert draft.consent_receipt_ids == attempt.template.consent_receipt_ids


@pytest.mark.asyncio
async def test_reasoning_attempt_uses_persona_language_and_shared_redaction_proof() -> None:
    factory, consent, contexts, redactions, privacy = _factory()
    transcript = TranscriptResult(
        request_id=UUID(int=230),
        text="Email person@example.test and answer in Hinglish.",
        language="hinglish",
        duration_ms=500,
    )

    attempt = await factory.reasoning(turn_id=TURN_ID, transcript=transcript)

    assert consent.calls == [("cloud_reasoning",)]
    assert contexts.transcribed == [
        TranscribedTurn(text=transcript.text, stt_language="hinglish")
    ]
    assert len(redactions.items) == 1
    receipt = redactions.items[0]
    assert receipt.receipt_id == attempt.draft.redaction_receipt_id
    assert receipt.output_commitment == attempt.template.sanitized_input_commitment
    assert receipt.output_commitment != attempt.template.request_commitment
    assert "person@example.test" not in repr(attempt.draft)
    assert "[CONTACT]" not in repr(attempt.draft)
    assert "[CONTACT]" in attempt.draft.messages[-1][1]
    assert attempt.authorization_preparer is not None
    await attempt.authorization_preparer.prepare(
        AttemptAuthorizationContext(
            template=attempt.template,
            attempt_id=UUID(int=231),
            budget_reservation_id=UUID(int=232),
            reservation_expires_at=NOW + timedelta(seconds=30),
        )
    )
    route_draft = privacy.drafts[0]
    assert route_draft.language_mode == "hinglish"
    assert route_draft.prompt_bundle_sha256 == PROMPT_SHA256
    assert route_draft.removed_categories == ("email",)
    assert route_draft.redaction_receipt_id == receipt.receipt_id
    assert route_draft.request_commitment == receipt.output_commitment


@pytest.mark.asyncio
async def test_prompt_bundle_drift_fails_before_redaction_receipt_persistence() -> None:
    redactions = _RedactionReceipts()
    factory, _consent, _contexts, _, privacy = _factory(
        contexts=_Contexts(prompt_sha256="c" * 64),
        redaction_receipts=redactions,
    )
    transcript = TranscriptResult(
        request_id=UUID(int=240),
        text="Safe question",
        language="en",
        duration_ms=100,
    )

    with pytest.raises(PermissionError, match="live_voice_prompt_bundle_mismatch"):
        await factory.reasoning(turn_id=TURN_ID, transcript=transcript)

    assert redactions.items == []
    assert privacy.drafts == []


@pytest.mark.asyncio
async def test_context_provider_cannot_substitute_the_transcript() -> None:
    redactions = _RedactionReceipts()
    factory, _consent, _contexts, _, privacy = _factory(
        contexts=_Contexts(substitute_user="Different question"),
        redaction_receipts=redactions,
    )
    transcript = TranscriptResult(
        request_id=UUID(int=250),
        text="Original question",
        language="en",
        duration_ms=100,
    )

    with pytest.raises(PermissionError, match="live_voice_provider_context_invalid"):
        await factory.reasoning(turn_id=TURN_ID, transcript=transcript)

    assert redactions.items == []
    assert privacy.drafts == []
