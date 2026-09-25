from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from pydantic_core import PydanticSerializationError
from tuntun_contracts.actions import SearchActionDraft, TimerCreateActionDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.provider import ProviderResponseReceipt
from tuntun_core.services.actions.parameter_binding import ActionResourceScopeBuilder
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt

_NOW = datetime(2026, 9, 4, 16, 0, tzinfo=UTC)


def _commitment(key_id: str = "test-key") -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id=key_id,
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )


def _draft() -> TimerCreateActionDraft:
    return TimerCreateActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=uuid4(),
        parameters_commitment=_commitment(),
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=uuid4(),
        duration_seconds=60,
        label="tea",
    )


def _search_draft(**updates: object) -> SearchActionDraft:
    subject_id = UUID(int=800)
    values: dict[str, object] = {
        "proposal_id": UUID(int=801),
        "schema_version": "1.0",
        "action_name": "search.profile_mode.change",
        "resource_type": "search",
        "resource_id": subject_id,
        "parameters_commitment": _commitment("search-key"),
        "uncertainty_micros": 0,
        "expires_at": _NOW + timedelta(minutes=5),
        "idempotency_key": UUID(int=802),
        "subject_id": subject_id,
        "expected_profile_version": 1,
        "mode": "no_web",
    }
    values.update(updates)
    return SearchActionDraft(**values)


class _Clock:
    def now(self) -> datetime:
        return _NOW


def _verified() -> VerifiedProviderResponseReceipt:
    return VerifiedProviderResponseReceipt(
        ProviderResponseReceipt(
            receipt_id=uuid4(),
            request_id=uuid4(),
            attempt_id=uuid4(),
            authorization_id=uuid4(),
            household_id=uuid4(),
            subject_id=uuid4(),
            session_id=uuid4(),
            turn_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            output_schema_version="assistant-turn-v1",
            response_commitment=_commitment("response-key"),
            receipt_hmac_key_id="response-key",
            receipt_hmac_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            produced_at=_NOW,
        )
    )


def _context(verified: VerifiedProviderResponseReceipt) -> ProposalContext:
    receipt = verified.receipt
    return ProposalContext(
        household_id=receipt.household_id,
        subject_id=receipt.subject_id,
        actor_subject_id=receipt.subject_id,
        session_id=receipt.session_id,
        turn_id=receipt.turn_id,
    )


def test_provider_attestation_is_exact_object_scope_and_content_bound() -> None:
    provenance = ActionProposalProvenance(b"p" * 32, key_id="provenance-key")
    draft = _draft()
    verified = _verified()
    provenance.attach(draft, verified)

    attestation = provenance.require_exact_draft(draft, _context(verified))

    assert attestation.origin == "provider"
    assert attestation.source_receipt_id == verified.receipt_id
    provenance.require_persisted_attestation(attestation, draft, _context(verified))


def test_equal_clone_without_mapper_identity_is_rejected() -> None:
    provenance = ActionProposalProvenance(b"p" * 32, key_id="provenance-key")
    draft = _draft()
    verified = _verified()
    provenance.attach(draft, verified)
    clone = TimerCreateActionDraft.model_validate(draft.model_dump(mode="python"))

    with pytest.raises(PermissionError, match="action_proposal_provenance_mismatch"):
        provenance.require_exact_draft(clone, _context(verified))


def test_attestation_rejects_context_or_draft_mutation() -> None:
    provenance = ActionProposalProvenance(b"p" * 32, key_id="provenance-key")
    draft = _draft()
    verified = _verified()
    context = _context(verified)
    provenance.attach(draft, verified)

    with pytest.raises(PermissionError, match="action_proposal_provenance_mismatch"):
        provenance.require_exact_draft(
            draft,
            context.model_copy(update={"turn_id": uuid4()}),
        )

    object.__setattr__(draft, "label", "coffee")
    with pytest.raises(PermissionError, match="action_proposal_provenance_mismatch"):
        provenance.require_exact_draft(draft, context)


def test_local_attestation_requires_explicit_server_receipt_and_origin() -> None:
    provenance = ActionProposalProvenance(b"p" * 32, key_id="provenance-key")
    draft = _draft()
    verified = _verified()
    context = _context(verified)
    source_receipt_id = uuid4()

    attestation = provenance.attach_local(
        draft,
        context,
        source_receipt_id=source_receipt_id,
        origin="local",
    )

    assert attestation.origin == "local"
    assert attestation.source_receipt_id == source_receipt_id
    assert provenance.require_exact_draft(draft, context) == attestation


def test_provenance_registry_has_a_hard_capacity() -> None:
    provenance = ActionProposalProvenance(
        b"p" * 32,
        key_id="provenance-key",
        capacity=2,
    )
    entries = [(_draft(), _verified()) for _ in range(3)]
    for draft, verified in entries:
        provenance.attach(draft, verified)

    with pytest.raises(PermissionError, match="action_proposal_provenance_mismatch"):
        provenance.require_exact_draft(entries[0][0], _context(entries[0][1]))
    assert provenance.require_exact_draft(entries[-1][0], _context(entries[-1][1]))


def test_search_session_identity_changes_real_provenance_commitment() -> None:
    provenance = ActionProposalProvenance(b"p" * 32, key_id="provenance-key")
    verified = _verified()
    context = _context(verified)
    source_receipt_id = UUID(int=810)
    drafts = (
        _search_draft(),
        _search_draft(
            scope="conversation_session",
            target_context_session_id=UUID(int=811),
            expected_context_revision=1,
        ),
        _search_draft(
            scope="conversation_session",
            target_context_session_id=UUID(int=812),
            expected_context_revision=1,
        ),
        _search_draft(
            scope="conversation_session",
            target_context_session_id=UUID(int=811),
            expected_context_revision=2,
        ),
    )
    commitments = {
        provenance.attach_local(
            draft,
            context,
            source_receipt_id=source_receipt_id,
            origin="local",
        ).commitment.value_b64
        for draft in drafts
    }
    assert len(commitments) == 4


def test_malformed_search_is_rejected_before_provenance_or_validation_acceptance() -> None:
    provenance = ActionProposalProvenance(b"p" * 32, key_id="provenance-key")
    valid = _search_draft()
    malformed = valid.model_copy(update={"target_context_session_id": UUID(int=811)})
    verified = _verified()

    with pytest.raises(PydanticSerializationError):
        provenance.attach(malformed, verified)
    with pytest.raises(PermissionError, match="action_proposal_provenance_mismatch"):
        provenance.require_exact_draft(malformed, _context(verified))

    validator = ActionValidator(
        ActionRegistry.default(),
        ActionResourceScopeBuilder(),
        _Clock(),
    )
    with pytest.raises(PydanticSerializationError):
        validator.validate(malformed, _context(verified))
