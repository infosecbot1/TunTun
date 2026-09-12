from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.claim_audit import ActionClaimAuditMapper
from tuntun_core.services.actions.claims import ActionExecutionClaim
from tuntun_core.services.actions.proposals import StagedActionProposal

_NOW = datetime(2026, 9, 4, 20, 0, tzinfo=UTC)
_ClaimState = Literal[
    "pending",
    "sent",
    "succeeded",
    "ambiguous",
    "cancelled_subject_revoked",
    "settled_subject_revoked",
]


def _commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="parameters-test-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )


def _proposal() -> StagedActionProposal:
    proposal_id = uuid4()
    household_id = uuid4()
    subject_id = uuid4()
    timer_id = uuid4()
    idempotency_key = uuid4()
    parameter_commitment = _commitment()
    draft = TimerCreateActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        parameters_commitment=parameter_commitment,
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=idempotency_key,
        duration_seconds=60,
        label="private-tea-label",
    )
    binding = ActionBinding(
        household_id=household_id,
        proposal_id=proposal_id,
        turn_id=uuid4(),
        idempotency_key=idempotency_key,
        action_name="timer.create",
        resource_type="timer",
        resource_id=timer_id,
        parameter_commitment=parameter_commitment,
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=subject_id,
    )
    return StagedActionProposal(
        validated=ValidatedActionProposal(
            draft=draft,
            binding=binding,
            resource_scope=f"timer:{timer_id}",
            required_assurance="confirmed",
        ),
        origin="local",
        provenance_receipt_id=uuid4(),
        subject_authority_generation=7,
        status="pending",
        execution_receipt_id=None,
        created_at=_NOW,
        expires_at=draft.expires_at,
    )


def _auth(proposal: StagedActionProposal) -> AuthContext:
    return AuthContext(
        grant_id=uuid4(),
        subject_id=proposal.validated.binding.subject_id,
        binding=proposal.validated.binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=_NOW,
    )


def _claim(
    proposal: StagedActionProposal,
    auth: AuthContext,
    *,
    state: _ClaimState = "pending",
    sent_at: datetime | None = None,
    finished_at: datetime | None = None,
) -> ActionExecutionClaim:
    if auth.grant_id is None:
        raise AssertionError("claim audit tests require a grant-backed auth context")
    return ActionExecutionClaim(
        claim_id=uuid4(),
        proposal_id=proposal.proposal_id,
        grant_id=auth.grant_id,
        provider_name="timer_external",
        state=state,
        receipt_id=None,
        created_at=_NOW,
        sent_at=sent_at,
        finished_at=finished_at,
    )


def _expected_payload(
    *,
    transition: str,
    claim: ActionExecutionClaim,
    proposal: StagedActionProposal,
    auth: AuthContext,
) -> bytes:
    binding = proposal.validated.binding
    return canonical_mapping_bytes(
        {
            "action_name": binding.action_name,
            "auth_assurance": auth.assurance.value,
            "auth_assurance_source": auth.assurance_source,
            "auth_consumed_at": auth.consumed_at,
            "auth_subject_id": auth.subject_id,
            "claim_created_at": claim.created_at,
            "claim_finished_at": claim.finished_at,
            "claim_id": claim.claim_id,
            "claim_receipt_id": claim.receipt_id,
            "claim_sent_at": claim.sent_at,
            "claim_state": claim.state,
            "grant_id": claim.grant_id,
            "household_id": binding.household_id,
            "idempotency_key": binding.idempotency_key,
            "parameter_commitment": binding.parameter_commitment.model_dump(mode="python"),
            "policy_version": binding.policy_version,
            "proposal_id": proposal.proposal_id,
            "proposal_status": proposal.status,
            "provider_name": claim.provider_name,
            "resource_id": binding.resource_id,
            "resource_scope": proposal.validated.resource_scope,
            "resource_type": binding.resource_type,
            "schema_version": "action.execution-claim.audit.v1",
            "session_id": binding.session_id,
            "subject_authority_generation": proposal.subject_authority_generation,
            "subject_id": binding.subject_id,
            "transition": transition,
            "turn_id": binding.turn_id,
        }
    )


class _Ids:
    def __init__(self, event_id: UUID) -> None:
        self.event_id = event_id
        self.calls = 0

    def uuid4(self) -> UUID:
        self.calls += 1
        return self.event_id


class _Pseudonyms:
    def __init__(self) -> None:
        self.calls: list[tuple[UUID, UUID | None]] = []

    def for_subject(self, household_id: UUID, subject_id: UUID | None) -> str:
        self.calls.append((household_id, subject_id))
        return "actor:pseudonym:v1:opaque"


class _Commitments:
    def __init__(self) -> None:
        self.calls: list[tuple[str, bytes]] = []
        self.result = Commitment(
            algorithm="HMAC-SHA-256",
            key_id="audit-test-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        )

    def commit_private(self, purpose: str, payload: bytes) -> Commitment:
        self.calls.append((purpose, payload))
        return self.result


def _mapper(
    event_id: UUID | None = None,
) -> tuple[
    ActionClaimAuditMapper,
    _Ids,
    _Pseudonyms,
    _Commitments,
]:
    ids = _Ids(event_id or uuid4())
    pseudonyms = _Pseudonyms()
    commitments = _Commitments()
    return ActionClaimAuditMapper(ids, pseudonyms, commitments), ids, pseudonyms, commitments


def test_prepared_claim_audit_binds_claim_proposal_auth_and_safe_payload() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(proposal, auth)
    event_id = uuid4()
    mapper, ids, pseudonyms, commitments = _mapper(event_id)

    draft = mapper.prepared(claim, proposal, auth)

    assert type(draft) is AuditDraft
    assert draft.event_id == event_id
    assert draft.occurred_at == claim.created_at
    assert draft.actor_pseudonym == "actor:pseudonym:v1:opaque"
    assert draft.action_code == proposal.validated.binding.action_name
    assert draft.outcome == "prepared"
    assert draft.reason_code == "external_claim_prepared"
    assert draft.correlation_id == claim.claim_id
    assert draft.payload_commitment == commitments.result
    assert ids.calls == 1
    assert pseudonyms.calls == [(proposal.validated.binding.household_id, auth.subject_id)]
    assert commitments.calls == [
        (
            "action.execution-claim.audit.v1",
            _expected_payload(
                transition="prepared",
                claim=claim,
                proposal=proposal,
                auth=auth,
            ),
        )
    ]
    payload_text = commitments.calls[0][1]
    assert b"private-tea-label" not in payload_text
    assert b"duration_seconds" not in payload_text
    json.loads(payload_text.decode("utf-8"))


def test_sent_claim_audit_uses_sent_timestamp_and_state() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(
        proposal,
        auth,
        state="sent",
        sent_at=_NOW + timedelta(seconds=1),
    )
    mapper, _ids, _pseudonyms, commitments = _mapper()

    draft = mapper.sent(claim, proposal, auth)

    assert draft.occurred_at == claim.sent_at
    assert draft.outcome == "sent"
    assert draft.reason_code == "external_claim_sent"
    assert commitments.calls == [
        (
            "action.execution-claim.audit.v1",
            _expected_payload(
                transition="sent",
                claim=claim,
                proposal=proposal,
                auth=auth,
            ),
        )
    ]


def test_ambiguous_claim_audit_uses_finished_timestamp_and_state() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(
        proposal,
        auth,
        state="ambiguous",
        sent_at=_NOW + timedelta(seconds=1),
        finished_at=_NOW + timedelta(seconds=2),
    )
    mapper, _ids, _pseudonyms, commitments = _mapper()

    draft = mapper.ambiguous(claim, proposal, auth)

    assert draft.occurred_at == claim.finished_at
    assert draft.outcome == "ambiguous"
    assert draft.reason_code == "external_claim_ambiguous"
    assert commitments.calls == [
        (
            "action.execution-claim.audit.v1",
            _expected_payload(
                transition="ambiguous",
                claim=claim,
                proposal=proposal,
                auth=auth,
            ),
        )
    ]


def test_claim_audit_rejects_auth_binding_substitution_before_side_effects() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(proposal, auth)
    other_auth = _auth(_proposal())
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_binding_mismatch"):
        mapper.prepared(claim, proposal, other_auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []


def test_claim_audit_rejects_auth_subject_substitution_before_side_effects() -> None:
    proposal = _proposal()
    auth = _auth(proposal).model_copy(update={"subject_id": uuid4()})
    claim = _claim(proposal, auth)
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_binding_mismatch"):
        mapper.prepared(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []


def test_claim_audit_rejects_untrusted_commitment_result() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(proposal, auth)
    mapper, ids, pseudonyms, commitments = _mapper()
    commitments.result = commitments.result.model_copy(
        update={"algorithm": "PLAINTEXT", "value_b64": "not-base64"}
    )

    with pytest.raises(PermissionError, match="action_claim_audit_commitment_invalid"):
        mapper.prepared(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert len(commitments.calls) == 1


@pytest.mark.parametrize(
    "case",
    ("grant_consumed_after_claim", "claim_before_proposal", "claim_at_expiry"),
)
def test_claim_audit_rejects_cross_object_timestamp_mismatch(case: str) -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(proposal, auth)
    if case == "grant_consumed_after_claim":
        auth = auth.model_copy(update={"consumed_at": claim.created_at + timedelta(seconds=1)})
        claim = replace(claim, grant_id=auth.grant_id)
    elif case == "claim_before_proposal":
        auth = auth.model_copy(update={"consumed_at": proposal.created_at - timedelta(seconds=2)})
        claim = replace(claim, created_at=proposal.created_at - timedelta(seconds=1))
    else:
        claim = replace(claim, created_at=proposal.expires_at)
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_binding_mismatch"):
        mapper.prepared(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []


def test_claim_audit_rejects_insufficient_assurance() -> None:
    proposal = _proposal()
    proposal = replace(
        proposal,
        validated=proposal.validated.model_copy(update={"required_assurance": "passkey_verified"}),
    )
    auth = _auth(proposal)
    claim = _claim(proposal, auth)
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_binding_mismatch"):
        mapper.prepared(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []


@pytest.mark.parametrize("required", ("confirmed", "passkey_verified"))
def test_claim_audit_rejects_recovery_assurance_for_non_recovery_requirement(
    required: str,
) -> None:
    proposal = _proposal()
    proposal = replace(
        proposal,
        validated=proposal.validated.model_copy(update={"required_assurance": required}),
    )
    auth = _auth(proposal).model_copy(
        update={
            "assurance": AssuranceLevel.RECOVERY_VERIFIED,
            "assurance_source": "recovery",
        }
    )
    claim = _claim(proposal, auth)
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_binding_mismatch"):
        mapper.prepared(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []


def test_claim_audit_rejects_hostile_nested_commitment_before_side_effects() -> None:
    proposal = _proposal()
    hostile = proposal.validated.binding.parameter_commitment.model_copy(
        update={"algorithm": "PLAINTEXT", "value_b64": "not-base64"}
    )
    hostile_draft = proposal.validated.draft.model_copy(update={"parameters_commitment": hostile})
    hostile_binding = proposal.validated.binding.model_copy(
        update={"parameter_commitment": hostile}
    )
    proposal = replace(
        proposal,
        validated=proposal.validated.model_copy(
            update={"draft": hostile_draft, "binding": hostile_binding}
        ),
    )
    auth = _auth(proposal)
    claim = _claim(proposal, auth)
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_binding_mismatch"):
        mapper.prepared(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []


def test_claim_audit_rejects_tampered_outer_expiry_projection() -> None:
    proposal = _proposal()
    original_expiry = proposal.validated.draft.expires_at
    proposal = replace(proposal, expires_at=original_expiry + timedelta(minutes=5))
    auth = _auth(proposal)
    claim = replace(
        _claim(proposal, auth),
        created_at=original_expiry + timedelta(seconds=1),
    )
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_binding_mismatch"):
        mapper.prepared(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []


def test_claim_audit_rejects_mutated_exact_claim_before_side_effects() -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(proposal, auth)
    object.__setattr__(claim, "provider_name", "../hostile-provider")
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_binding_mismatch"):
        mapper.prepared(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []


def test_claim_audit_rejects_missing_subject_generation_projection() -> None:
    proposal = replace(_proposal(), subject_authority_generation=None)
    auth = _auth(proposal)
    claim = _claim(proposal, auth)
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_binding_mismatch"):
        mapper.prepared(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []


@pytest.mark.parametrize("substitution", ("proposal_id", "grant_id"))
def test_claim_audit_rejects_claim_substitution_before_side_effects(
    substitution: str,
) -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(proposal, auth)
    if substitution == "proposal_id":
        claim = ActionExecutionClaim(
            claim_id=claim.claim_id,
            proposal_id=uuid4(),
            grant_id=claim.grant_id,
            provider_name=claim.provider_name,
            state=claim.state,
            receipt_id=claim.receipt_id,
            created_at=claim.created_at,
            sent_at=claim.sent_at,
            finished_at=claim.finished_at,
        )
    else:
        claim = ActionExecutionClaim(
            claim_id=claim.claim_id,
            proposal_id=claim.proposal_id,
            grant_id=uuid4(),
            provider_name=claim.provider_name,
            state=claim.state,
            receipt_id=claim.receipt_id,
            created_at=claim.created_at,
            sent_at=claim.sent_at,
            finished_at=claim.finished_at,
        )
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_binding_mismatch"):
        mapper.prepared(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []


@pytest.mark.parametrize(
    ("method", "state", "sent_at", "finished_at"),
    (
        ("prepared", "sent", _NOW + timedelta(seconds=1), None),
        ("sent", "pending", None, None),
        (
            "ambiguous",
            "sent",
            _NOW + timedelta(seconds=1),
            None,
        ),
    ),
)
def test_claim_audit_rejects_wrong_transition_state_before_side_effects(
    method: str,
    state: _ClaimState,
    sent_at: datetime | None,
    finished_at: datetime | None,
) -> None:
    proposal = _proposal()
    auth = _auth(proposal)
    claim = _claim(
        proposal,
        auth,
        state=state,
        sent_at=sent_at,
        finished_at=finished_at,
    )
    mapper, ids, pseudonyms, commitments = _mapper()

    with pytest.raises(PermissionError, match="action_claim_audit_state_mismatch"):
        getattr(mapper, method)(claim, proposal, auth)

    assert ids.calls == 0
    assert pseudonyms.calls == []
    assert commitments.calls == []
