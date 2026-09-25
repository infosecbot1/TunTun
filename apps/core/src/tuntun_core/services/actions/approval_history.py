"""Accepted-action evidence semantics inside the caller's transaction."""

from __future__ import annotations

import hmac
from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

from tuntun_contracts.actions import ActionBinding, ValidatedActionProposal
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.approval_evidence import (
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
)
from tuntun_core.services.actions.approval_evidence_port import ApprovalEventEvidencePort
from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier
from tuntun_core.services.actions.proposals import StagedActionProposal
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol


class AcceptedActionApprovalHistoryPort(Protocol):
    async def require_action_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *, proposal: StagedActionProposal
    ) -> None: ...

    async def record_accepted_action_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        *,
        proposal: StagedActionProposal,
        auth: AuthContext,
        claim_id: UUID | None,
        receipt_id: UUID | None,
        enrollment_id: UUID | None,
    ) -> None: ...

    async def require_accepted_action_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        *,
        proposal: StagedActionProposal,
        claim_id: UUID | None,
        receipt_id: UUID | None,
        grant_id: UUID | None = None,
    ) -> UUID | None: ...


class ActionApprovalClosurePort(Protocol):
    def close_pending_actor_requests_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        household_id: UUID,
        actor_subject_id: UUID,
        through_generation: int,
        closed_at: datetime,
    ) -> None: ...


class AcceptedActionApprovalHistory:
    def __init__(
        self,
        *,
        evidence: ApprovalEventEvidencePort,
        commitments: ApprovalEvidenceCommitments,
    ) -> None:
        self._evidence = evidence
        self._commitments = commitments

    async def require_action_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *, proposal: StagedActionProposal
    ) -> None:
        self._require_staged(proposal)
        request = await self._evidence.require_initial_request_in_uow(
            uow,
            key=ApprovalRequestKey("action", proposal.proposal_id, 1),
            household_id=proposal.validated.binding.household_id,
        )
        if request is not None:
            self._require_request(request, proposal)

    async def record_accepted_action_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        *,
        proposal: StagedActionProposal,
        auth: AuthContext,
        claim_id: UUID | None,
        receipt_id: UUID | None,
        enrollment_id: UUID | None,
    ) -> None:
        self._require_staged(proposal)
        request = await self._evidence.require_initial_request_in_uow(
            uow,
            key=ApprovalRequestKey("action", proposal.proposal_id, 1),
            household_id=proposal.validated.binding.household_id,
        )
        if request is None:
            return
        self._require_request(request, proposal)
        if (
            type(auth) is not AuthContext
            or type(auth.binding) is not ActionBinding
            or type(auth.binding.parameter_commitment) is not Commitment
        ):
            raise PermissionError("approval_auth_context_mismatch")
        closed_auth = AuthContext.model_validate(auth.model_dump(mode="python"), strict=True)
        if closed_auth != auth or type(auth.grant_id) is not UUID:
            raise PermissionError("approval_auth_context_mismatch")
        ActionBindingVerifier().require_exact(proposal.validated.binding, closed_auth.binding)
        if (
            auth.subject_id != request.actor_subject_id
            or not request.created_at <= auth.consumed_at < request.expires_at
        ):
            raise PermissionError("approval_auth_context_mismatch")
        self._require_workflow(request.action, claim_id, receipt_id, enrollment_id)
        decision = ApprovalDecisionEvidence(
            key=request.key,
            household_id=request.household_id,
            request_commitment=self._commitments.seal_request(request).commitment,
            decision="approved",
            cause="accepted_action",
            actor_subject_id=auth.subject_id,
            reviewed_at=auth.consumed_at,
            grant_consumed_at=auth.consumed_at,
            grant_id=auth.grant_id,
            decision_action_id=proposal.proposal_id,
            claim_id=claim_id,
            receipt_id=receipt_id,
            enrollment_id=enrollment_id,
        )
        await self._evidence.put_decision_in_uow(uow, decision)

    async def require_accepted_action_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        *,
        proposal: StagedActionProposal,
        claim_id: UUID | None,
        receipt_id: UUID | None,
        grant_id: UUID | None = None,
    ) -> UUID | None:
        self._require_staged(proposal)
        if grant_id is not None and type(grant_id) is not UUID:
            raise TypeError("exact approval grant identifier required")
        pair = await self._evidence.require_existing_decision_in_uow(
            uow,
            key=ApprovalRequestKey("action", proposal.proposal_id, 1),
            household_id=proposal.validated.binding.household_id,
        )
        if pair is None:
            return None
        if type(pair) is not tuple or len(pair) != 2:
            raise PermissionError("approval_original_decision_mismatch")
        request, decision = pair
        self._require_request(request, proposal)
        if type(decision) is not ApprovalDecisionEvidence:
            raise PermissionError("approval_original_decision_mismatch")
        decision.__post_init__()
        expected = self._commitments.seal_request(request).commitment
        if (
            decision.key != request.key
            or decision.household_id != request.household_id
            or decision.cause != "accepted_action"
            or decision.decision != "approved"
            or decision.decision_action_id != proposal.proposal_id
            or decision.actor_subject_id != request.actor_subject_id
            or (grant_id is not None and decision.grant_id != grant_id)
            or decision.claim_id != claim_id
            or decision.receipt_id != receipt_id
            or not request.created_at <= decision.reviewed_at < request.expires_at
        ):
            raise PermissionError("approval_original_decision_mismatch")
        self._require_commitment(decision.request_commitment, expected)
        self._require_workflow(request.action, claim_id, receipt_id, decision.enrollment_id)
        return decision.grant_id

    @staticmethod
    def _require_staged(proposal: StagedActionProposal) -> None:
        if type(proposal) is not StagedActionProposal:
            raise TypeError("exact staged action proposal required")
        validated = proposal.validated
        if (
            type(validated) is not ValidatedActionProposal
            or type(validated.binding) is not ActionBinding
            or type(validated.binding.parameter_commitment) is not Commitment
        ):
            raise TypeError("exact validated action proposal required")
        closed = ValidatedActionProposal.model_validate(
            validated.model_dump(mode="python"), strict=True
        )
        if closed != validated or type(closed.draft) is not type(validated.draft):
            raise PermissionError("approval_staged_model_mismatch")
        if (
            type(proposal.origin) is not str
            or proposal.origin not in {"admin", "local", "provider"}
            or type(proposal.provenance_receipt_id) is not UUID
            or type(proposal.status) is not str
            or proposal.status not in {"pending", "executed", "expired"}
            or (
                proposal.execution_receipt_id is not None
                and type(proposal.execution_receipt_id) is not UUID
            )
            or (proposal.status == "executed") != (proposal.execution_receipt_id is not None)
        ):
            raise ValueError("invalid staged action metadata")
        generation = proposal.subject_authority_generation
        if (validated.binding.subject_id is None) != (generation is None) or (
            generation is not None and (type(generation) is not int or generation < 1)
        ):
            raise ValueError("invalid staged actor generation")
        for stamp in (proposal.created_at, proposal.expires_at):
            if (
                type(stamp) is not datetime
                or stamp.tzinfo is None
                or stamp.utcoffset() != timedelta(0)
            ):
                raise ValueError("invalid staged timestamp")
        if (
            not proposal.created_at < proposal.expires_at
            or proposal.expires_at != closed.draft.expires_at
        ):
            raise ValueError("invalid staged deadline")

    @staticmethod
    def _require_request(request: ApprovalRequestEvidence, proposal: StagedActionProposal) -> None:
        if type(request) is not ApprovalRequestEvidence:
            raise TypeError("exact approval request required")
        request.__post_init__()
        validated, binding = proposal.validated, proposal.validated.binding
        if (
            request.key != ApprovalRequestKey("action", proposal.proposal_id, 1)
            or request.actor_authority_generation != proposal.subject_authority_generation
            or request.origin != proposal.origin
            or request.created_at != proposal.created_at
            or request.expires_at != proposal.expires_at
            or request.resource_scope != validated.resource_scope
            or request.required_assurance is not AssuranceLevel(validated.required_assurance)
        ):
            raise PermissionError("approval_request_staged_mismatch")
        assert request.parameter_commitment is not None and request.policy_version is not None
        signed_binding = ActionBinding(
            household_id=request.household_id,
            proposal_id=request.key.request_id,
            turn_id=request.turn_id,
            idempotency_key=request.idempotency_key,
            action_name=request.action,
            resource_type=request.resource_type,
            resource_id=request.resource_id,
            parameter_commitment=Commitment(
                algorithm=request.parameter_commitment.algorithm,
                key_id=request.parameter_commitment.key_id,
                value_b64=request.parameter_commitment.value_b64,
            ),
            policy_version=request.policy_version,
            session_id=request.session_id,
            subject_id=request.actor_subject_id,
        )
        ActionBindingVerifier().require_exact(binding, signed_binding)

    @staticmethod
    def _require_workflow(
        action: str, claim_id: UUID | None, receipt_id: UUID | None, enrollment_id: UUID | None
    ) -> None:
        for identifier in (claim_id, receipt_id, enrollment_id):
            if identifier is not None and type(identifier) is not UUID:
                raise TypeError("exact workflow identifiers required")
        if action == "identity.enroll":
            valid = claim_id is None and receipt_id is not None and enrollment_id is not None
        else:
            valid = (claim_id is None) != (receipt_id is None) and enrollment_id is None
        if not valid:
            raise PermissionError("approval_workflow_mismatch")

    @staticmethod
    def _require_commitment(actual: CommitmentValue, expected: CommitmentValue) -> None:
        if type(actual) is not CommitmentValue:
            raise TypeError("exact request commitment required")
        actual.__post_init__()
        matches = hmac.compare_digest(
            actual.value_b64.encode("ascii"), expected.value_b64.encode("ascii")
        )
        if (
            actual.algorithm != expected.algorithm
            or actual.key_id != expected.key_id
            or not matches
        ):
            raise PermissionError("approval_original_request_commitment_mismatch")
