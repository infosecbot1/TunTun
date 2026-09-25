from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from pydantic_core import PydanticSerializationError
from tuntun_contracts.actions import (
    ActionBinding,
    SearchActionDraft,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto

_NOW = datetime(2026, 9, 4, 18, 0, tzinfo=UTC)


def _proposal() -> ValidatedActionProposal:
    household_id = uuid4()
    subject_id = uuid4()
    proposal_id = uuid4()
    timer_id = uuid4()
    idempotency_key = uuid4()
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="action-parameters-test-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )
    draft = TimerCreateActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        parameters_commitment=commitment,
        uncertainty_micros=10_000,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=idempotency_key,
        duration_seconds=90,
        label="chai",
    )
    return ValidatedActionProposal(
        draft=draft,
        binding=ActionBinding(
            household_id=household_id,
            proposal_id=proposal_id,
            turn_id=uuid4(),
            idempotency_key=idempotency_key,
            action_name="timer.create",
            resource_type="timer",
            resource_id=timer_id,
            parameter_commitment=commitment,
            policy_version="phase1-v1",
            session_id=uuid4(),
            subject_id=subject_id,
        ),
        resource_scope=f"timer:{timer_id}",
        required_assurance="confirmed",
    )


def _crypto(seed: int = 0) -> ActionProposalCrypto:
    root = bytes(((seed + index) % 251) + 1 for index in range(32))
    return ActionProposalCrypto(root, source_key_id=f"action-parameters-root-{seed}-v1")


def _search_proposal(**updates: object) -> ValidatedActionProposal:
    subject_id = UUID(int=900)
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="search-parameters-test-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )
    values: dict[str, object] = {
        "proposal_id": UUID(int=901),
        "schema_version": "1.0",
        "action_name": "search.profile_mode.change",
        "resource_type": "search",
        "resource_id": subject_id,
        "parameters_commitment": commitment,
        "uncertainty_micros": 0,
        "expires_at": _NOW + timedelta(minutes=5),
        "idempotency_key": UUID(int=902),
        "subject_id": subject_id,
        "expected_profile_version": 1,
        "mode": "no_web",
    }
    values.update(updates)
    draft = SearchActionDraft(**values)
    return ValidatedActionProposal(
        draft=draft,
        binding=ActionBinding(
            household_id=UUID(int=903),
            proposal_id=draft.proposal_id,
            turn_id=UUID(int=904),
            idempotency_key=draft.idempotency_key,
            action_name=draft.action_name,
            resource_type=draft.resource_type,
            resource_id=draft.resource_id,
            parameter_commitment=draft.parameters_commitment,
            policy_version="phase1-v1",
            session_id=UUID(int=905),
            subject_id=draft.subject_id,
        ),
        resource_scope=f"search:{subject_id}",
        required_assurance="passkey_verified",
    )


def test_action_proposal_envelope_round_trips_and_hides_plaintext() -> None:
    proposal = _proposal()
    crypto = _crypto()

    envelope = crypto.seal(proposal)

    assert b"chai" not in envelope.ciphertext
    assert len(envelope.nonce) == 24
    assert len(envelope.wrapped_dek) == 48
    assert envelope.root_key_id != envelope.draft_commitment.key_id
    assert (
        crypto.open(
            envelope,
            household_id=proposal.binding.household_id,
            proposal_id=proposal.draft.proposal_id,
        )
        == proposal
    )


@pytest.mark.parametrize("field", ("household_id", "proposal_id"))
def test_action_proposal_envelope_is_bound_to_exact_row_context(field: str) -> None:
    proposal = _proposal()
    crypto = _crypto()
    envelope = crypto.seal(proposal)
    context = {
        "household_id": proposal.binding.household_id,
        "proposal_id": proposal.draft.proposal_id,
    }
    context[field] = uuid4()

    with pytest.raises(PermissionError, match="action_proposal_envelope_invalid"):
        crypto.open(envelope, **context)


@pytest.mark.parametrize(
    "mutation",
    (
        lambda envelope: replace(
            envelope,
            ciphertext=envelope.ciphertext[:-1] + bytes((envelope.ciphertext[-1] ^ 1,)),
        ),
        lambda envelope: replace(
            envelope,
            nonce=bytes((envelope.nonce[0] ^ 1,)) + envelope.nonce[1:],
        ),
        lambda envelope: replace(
            envelope,
            wrapped_dek=envelope.wrapped_dek[:-1] + bytes((envelope.wrapped_dek[-1] ^ 1,)),
        ),
        lambda envelope: replace(
            envelope,
            draft_commitment=envelope.draft_commitment.model_copy(
                update={"value_b64": "AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}
            ),
        ),
    ),
)
def test_action_proposal_envelope_rejects_every_tampered_component(mutation) -> None:
    proposal = _proposal()
    crypto = _crypto()
    envelope = mutation(crypto.seal(proposal))

    with pytest.raises(PermissionError, match="action_proposal_envelope_invalid"):
        crypto.open(
            envelope,
            household_id=proposal.binding.household_id,
            proposal_id=proposal.draft.proposal_id,
        )


def test_action_proposal_envelope_rejects_wrong_rotation_key() -> None:
    proposal = _proposal()
    envelope = _crypto().seal(proposal)

    with pytest.raises(PermissionError, match="action_proposal_envelope_invalid"):
        _crypto(40).open(
            envelope,
            household_id=proposal.binding.household_id,
            proposal_id=proposal.draft.proposal_id,
        )


@pytest.mark.parametrize(
    ("root", "key_id"),
    (
        (b"short", "action-parameters-root-v1"),
        (bytes(range(32)), "bad key id with spaces"),
    ),
)
def test_action_proposal_crypto_rejects_invalid_source_key_material(
    root: bytes,
    key_id: str,
) -> None:
    with pytest.raises(ValueError):
        ActionProposalCrypto(root, source_key_id=key_id)


def test_action_proposal_crypto_rejects_non_exact_context_identifiers() -> None:
    class _DerivedUuid(UUID):
        pass

    proposal = _proposal()
    crypto = _crypto()
    envelope = crypto.seal(proposal)

    with pytest.raises(TypeError, match="exact UUID"):
        crypto.open(
            envelope,
            household_id=_DerivedUuid(str(proposal.binding.household_id)),
            proposal_id=proposal.draft.proposal_id,
        )


def test_search_session_identity_changes_crypto_commitment() -> None:
    crypto = _crypto(10)
    profile = _search_proposal()
    session = _search_proposal(
        scope="conversation_session",
        target_context_session_id=UUID(int=910),
        expected_context_revision=1,
    )
    other_target = _search_proposal(
        scope="conversation_session",
        target_context_session_id=UUID(int=911),
        expected_context_revision=1,
    )
    other_revision = _search_proposal(
        scope="conversation_session",
        target_context_session_id=UUID(int=910),
        expected_context_revision=2,
    )

    commitments = {
        crypto.seal(proposal).draft_commitment.value_b64
        for proposal in (profile, session, other_target, other_revision)
    }
    assert len(commitments) == 4


def test_crypto_seal_propagates_fail_closed_search_serialization_boundary() -> None:
    proposal = _search_proposal()
    malformed = proposal.draft.model_copy(update={"target_context_session_id": UUID(int=910)})
    unchecked = proposal.model_copy(update={"draft": malformed})

    with pytest.raises(PydanticSerializationError):
        _crypto().seal(unchecked)
