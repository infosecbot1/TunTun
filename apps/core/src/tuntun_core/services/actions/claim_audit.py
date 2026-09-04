from __future__ import annotations

import hmac
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import ValidationError
from tuntun_contracts.actions import ValidatedActionProposal
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment, canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.policy import AssuranceLevel, AuthContext

from .claims import ActionExecutionClaim
from .proposals import StagedActionProposal

_CLAIM_AUDIT_PURPOSE = "action.execution-claim.audit.v1"
_Transition = Literal["prepared", "sent", "ambiguous"]
_ASSURANCE_RANK = {
    AssuranceLevel.GUEST: 0,
    AssuranceLevel.IDENTIFIED: 1,
    AssuranceLevel.CONFIRMED: 2,
    AssuranceLevel.PIN_VERIFIED: 3,
    AssuranceLevel.PASSKEY_VERIFIED: 4,
    AssuranceLevel.RECOVERY_VERIFIED: 5,
}


class _IdFactoryPort(Protocol):
    def uuid4(self) -> UUID: ...


class _ActorPseudonymPort(Protocol):
    def for_subject(self, household_id: UUID, subject_id: UUID | None) -> str: ...


class _PrivateCommitmentPort(Protocol):
    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...


class ActionClaimAuditMapper:
    def __init__(
        self,
        ids: _IdFactoryPort,
        pseudonyms: _ActorPseudonymPort,
        commitments: _PrivateCommitmentPort,
    ) -> None:
        self._ids = ids
        self._pseudonyms = pseudonyms
        self._commitments = commitments

    def prepared(
        self,
        claim: object,
        proposal: object,
        auth: object,
    ) -> AuditDraft:
        return self._to_audit_draft(
            claim,
            proposal,
            auth,
            transition="prepared",
            state="pending",
            reason_code="external_claim_prepared",
        )

    def sent(
        self,
        claim: object,
        proposal: object,
        auth: object,
    ) -> AuditDraft:
        return self._to_audit_draft(
            claim,
            proposal,
            auth,
            transition="sent",
            state="sent",
            reason_code="external_claim_sent",
        )

    def ambiguous(
        self,
        claim: object,
        proposal: object,
        auth: object,
    ) -> AuditDraft:
        return self._to_audit_draft(
            claim,
            proposal,
            auth,
            transition="ambiguous",
            state="ambiguous",
            reason_code="external_claim_ambiguous",
        )

    def _to_audit_draft(
        self,
        claim: object,
        proposal: object,
        auth: object,
        *,
        transition: _Transition,
        state: str,
        reason_code: str,
    ) -> AuditDraft:
        exact_claim, exact_proposal, exact_auth = self._require_exact_binding(
            claim,
            proposal,
            auth,
        )
        occurred_at = self._require_transition(
            exact_claim,
            transition=transition,
            state=state,
        )
        binding = exact_proposal.validated.binding
        candidate_commitment = self._commitments.commit_private(
            _CLAIM_AUDIT_PURPOSE,
            _payload_bytes(
                transition=transition,
                claim=exact_claim,
                proposal=exact_proposal,
                auth=exact_auth,
            ),
        )
        try:
            if type(candidate_commitment) is not Commitment:
                raise TypeError("claim audit commitment must be exact")
            payload_commitment = Commitment.model_validate(
                {field: getattr(candidate_commitment, field) for field in Commitment.model_fields}
            )
        except (AttributeError, TypeError, ValidationError, ValueError) as exc:
            raise PermissionError("action_claim_audit_commitment_invalid") from exc
        if payload_commitment != candidate_commitment:
            raise PermissionError("action_claim_audit_commitment_invalid")
        event_id = self._ids.uuid4()
        if type(event_id) is not UUID:
            raise TypeError("action claim audit event id must be an exact UUID")
        return AuditDraft(
            event_id=event_id,
            occurred_at=occurred_at,
            actor_pseudonym=self._pseudonyms.for_subject(
                binding.household_id,
                exact_auth.subject_id,
            ),
            action_code=binding.action_name,
            outcome=transition,
            reason_code=reason_code,
            correlation_id=exact_claim.claim_id,
            payload_commitment=payload_commitment,
        )

    @staticmethod
    def _require_exact_binding(
        claim: object,
        proposal: object,
        auth: object,
    ) -> tuple[ActionExecutionClaim, StagedActionProposal, AuthContext]:
        if (
            type(claim) is not ActionExecutionClaim
            or type(proposal) is not StagedActionProposal
            or type(auth) is not AuthContext
        ):
            raise PermissionError("action_claim_audit_binding_mismatch")
        try:
            exact_claim = ActionExecutionClaim(
                claim_id=claim.claim_id,
                proposal_id=claim.proposal_id,
                grant_id=claim.grant_id,
                provider_name=claim.provider_name,
                state=claim.state,
                receipt_id=claim.receipt_id,
                created_at=claim.created_at,
                sent_at=claim.sent_at,
                finished_at=claim.finished_at,
            )
            exact_proposal = ValidatedActionProposal.model_validate(
                proposal.validated.model_dump(
                    mode="python",
                    round_trip=True,
                    warnings="error",
                )
            )
            exact_auth = AuthContext.model_validate(
                auth.model_dump(
                    mode="python",
                    round_trip=True,
                    warnings="error",
                )
            )
            required_assurance = AssuranceLevel(exact_proposal.required_assurance)
            binding_matches = hmac.compare_digest(
                canonical_bytes(exact_proposal.binding),
                canonical_bytes(exact_auth.binding),
            )
            timestamps_match = (
                proposal.expires_at == exact_proposal.draft.expires_at
                and proposal.created_at <= exact_claim.created_at < exact_proposal.draft.expires_at
                and exact_auth.consumed_at <= exact_claim.created_at
            )
            sufficient_assurance = (
                _ASSURANCE_RANK[exact_auth.assurance] >= _ASSURANCE_RANK[required_assurance]
            )
            generation = proposal.subject_authority_generation
            generation_matches = (
                exact_proposal.binding.subject_id is None and generation is None
            ) or (
                exact_proposal.binding.subject_id is not None
                and type(generation) is int
                and generation >= 1
            )
        except (AttributeError, TypeError, ValidationError, ValueError) as exc:
            raise PermissionError("action_claim_audit_binding_mismatch") from exc
        if (
            exact_claim != claim
            or exact_proposal != proposal.validated
            or exact_auth != auth
            or not binding_matches
            or not timestamps_match
            or not sufficient_assurance
            or not generation_matches
            or exact_proposal.draft.proposal_id != exact_claim.proposal_id
            or exact_auth.grant_id != exact_claim.grant_id
            or proposal.status != "pending"
            or proposal.execution_receipt_id is not None
        ):
            raise PermissionError("action_claim_audit_binding_mismatch")
        return exact_claim, proposal, exact_auth

    @staticmethod
    def _require_transition(
        claim: ActionExecutionClaim,
        *,
        transition: _Transition,
        state: str,
    ) -> datetime:
        if claim.state != state or claim.receipt_id is not None:
            raise PermissionError("action_claim_audit_state_mismatch")
        if transition == "prepared":
            if claim.sent_at is not None or claim.finished_at is not None:
                raise PermissionError("action_claim_audit_state_mismatch")
            return claim.created_at
        if transition == "sent":
            if claim.sent_at is None or claim.finished_at is not None:
                raise PermissionError("action_claim_audit_state_mismatch")
            return claim.sent_at
        if claim.sent_at is None or claim.finished_at is None:
            raise PermissionError("action_claim_audit_state_mismatch")
        return claim.finished_at


def _payload_bytes(
    *,
    transition: _Transition,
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
            "schema_version": _CLAIM_AUDIT_PURPOSE,
            "session_id": binding.session_id,
            "subject_authority_generation": proposal.subject_authority_generation,
            "subject_id": binding.subject_id,
            "transition": transition,
            "turn_id": binding.turn_id,
        }
    )
