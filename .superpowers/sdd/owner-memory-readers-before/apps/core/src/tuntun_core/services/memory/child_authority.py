from __future__ import annotations

import hmac
from datetime import timedelta
from typing import Literal, Protocol, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
from tuntun_contracts.memory import MemoryContent, MemoryProposalDraft, ProposalContext

_PURPOSE = "memory.child.proposal.authority.v1"


class _CommitmentService(Protocol):
    key_id: str

    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...


class ChildMemoryProposalAuthority(BaseModel):
    """Immutable unsigned child authority captured with one pending proposal."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    proposal_id: UUID
    proposal_version: int = Field(ge=1)
    household_id: UUID
    subject_id: UUID
    child_profile_class: Literal["k2", "n1"]
    subject_authority_generation: int = Field(ge=1)
    guardian_id: UUID
    guardian_generation: int = Field(ge=1)
    child_consent_receipt_id: UUID
    operation: Literal["create", "replace"]
    audience: Literal["guardian_child", "household_all"]
    target_memory_id: UUID | None
    target_memory_version: int | None = Field(default=None, ge=1)
    captured_at: AwareDatetime


class AuthenticatedChildMemoryProposalAuthority(ChildMemoryProposalAuthority):
    """Signed envelope persisted at the SQL worker boundary."""

    commitment: Commitment


class ChildMemoryRecordAuthority(BaseModel):
    """Version-specific evidence; never itself a write authorization capability."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    memory_id: UUID
    memory_version: int = Field(ge=1)
    household_id: UUID
    subject_id: UUID
    child_profile_class: Literal["k2", "n1"]
    subject_authority_generation: int = Field(ge=1)
    guardian_id: UUID
    guardian_generation: int = Field(ge=1)
    child_consent_receipt_id: UUID
    kind: Literal["episodic", "semantic", "preference", "procedural", "relational", "policy"]
    audience: Literal["guardian_child", "household_all"]
    sensitivity: Sensitivity
    proposal_id: UUID
    proposal_version: int = Field(ge=1)
    proposal_authority_commitment: Commitment
    action_proposal_id: UUID
    approval_grant_id: UUID
    child_safe_audience_approval_grant_id: UUID | None
    decision_kind: Literal["approve", "edit_approve"]
    decision_policy_version: str = Field(min_length=1, max_length=128)
    approved_at: AwareDatetime
    valid_until: AwareDatetime | None
    source_receipt_ids: tuple[UUID, ...] = Field(min_length=1, max_length=8)
    final_claim_commitment: Commitment

    @model_validator(mode="after")
    def exact_evidence(self) -> Self:
        if self.approved_at.utcoffset() != timedelta(0) or (
            self.valid_until is not None and self.valid_until.utcoffset() != timedelta(0)
        ):
            raise ValueError("child memory authority timestamps must be UTC")
        if self.action_proposal_id == self.proposal_id:
            raise ValueError("action and memory proposals must be distinct")
        if len(set(self.source_receipt_ids)) != len(self.source_receipt_ids):
            raise ValueError("duplicate source receipt")
        expected = self.approval_grant_id if self.audience == "household_all" else None
        if self.child_safe_audience_approval_grant_id != expected:
            raise ValueError("child safe audience approval mismatch")
        return self


class AuthenticatedChildMemoryRecordAuthority(ChildMemoryRecordAuthority):
    commitment: Commitment


class MemoryChildAuthorityCommitments:
    def __init__(self, commitments: _CommitmentService) -> None:
        if not callable(getattr(commitments, "commit_private", None)):
            raise TypeError("child memory authority commitment service required")
        self._commitments = commitments

    def commit_final_claim(
        self, content: MemoryContent, authority: ChildMemoryRecordAuthority
    ) -> Commitment:
        if type(authority) is not ChildMemoryRecordAuthority:
            raise TypeError("unsigned child memory record authority required")
        closed = ChildMemoryRecordAuthority.model_validate(
            authority.model_dump(mode="python"), strict=True
        )
        if content.kind != closed.kind:
            raise PermissionError("child memory final claim invalid")
        return self._commitments.commit_private(
            "memory.child.final.claim.v1",
            canonical_mapping_bytes(
                {
                    "content": content.model_dump(mode="json"),
                    **closed.model_dump(
                        mode="json",
                        include={
                            "memory_id",
                            "memory_version",
                            "household_id",
                            "subject_id",
                            "kind",
                            "audience",
                            "sensitivity",
                            "source_receipt_ids",
                            "valid_until",
                        },
                    ),
                }
            ),
        )

    def require_final_claim(
        self, content: MemoryContent, authority: ChildMemoryRecordAuthority
    ) -> None:
        self._require_equal(
            authority.final_claim_commitment, self.commit_final_claim(content, authority)
        )

    def commit_record(self, authority: ChildMemoryRecordAuthority) -> Commitment:
        if type(authority) is not ChildMemoryRecordAuthority:
            raise TypeError("unsigned child memory record authority required")
        closed = ChildMemoryRecordAuthority.model_validate(
            authority.model_dump(mode="python"), strict=True
        )
        return self._commitments.commit_private(
            "memory.child.record.authority.v1",
            canonical_mapping_bytes(closed.model_dump(mode="json")),
        )

    def require_record(
        self, authority: AuthenticatedChildMemoryRecordAuthority
    ) -> ChildMemoryRecordAuthority:
        if type(authority) is not AuthenticatedChildMemoryRecordAuthority:
            raise PermissionError("child memory record authority invalid")
        unsigned = ChildMemoryRecordAuthority.model_validate(
            authority.model_dump(mode="python", exclude={"commitment"}), strict=True
        )
        self._require_equal(authority.commitment, self.commit_record(unsigned))
        return unsigned

    def _require_equal(self, actual: Commitment, expected: Commitment) -> None:
        if (
            actual.algorithm != "HMAC-SHA-256"
            or actual.algorithm != expected.algorithm
            or actual.key_id != self._commitments.key_id
            or actual.key_id != expected.key_id
            or not hmac.compare_digest(actual.value_b64, expected.value_b64)
        ):
            raise PermissionError("child memory record authority invalid")

    def commit_proposal(
        self,
        draft: MemoryProposalDraft,
        context: ProposalContext,
        authority: ChildMemoryProposalAuthority,
    ) -> Commitment:
        if type(draft) is not MemoryProposalDraft or type(context) is not ProposalContext:
            raise TypeError("child memory authority requires exact proposal values")
        if type(authority) is not ChildMemoryProposalAuthority:
            raise TypeError("unsigned child memory authority required")
        return self._commitments.commit_private(
            _PURPOSE,
            canonical_mapping_bytes(
                {
                    "draft": draft.model_dump(mode="json"),
                    "context": context.model_dump(mode="json"),
                    "authority": authority.model_dump(mode="json"),
                }
            ),
        )

    def require_proposal(
        self,
        draft: MemoryProposalDraft,
        context: ProposalContext,
        authority: AuthenticatedChildMemoryProposalAuthority,
    ) -> ChildMemoryProposalAuthority:
        if type(authority) is not AuthenticatedChildMemoryProposalAuthority:
            raise PermissionError("child memory proposal authority invalid")
        unsigned = ChildMemoryProposalAuthority.model_validate(
            authority.model_dump(mode="python", exclude={"commitment"}),
            strict=True,
        )
        expected = self.commit_proposal(draft, context, unsigned)
        actual = authority.commitment
        if (
            actual.algorithm != "HMAC-SHA-256"
            or actual.algorithm != expected.algorithm
            or actual.key_id != self._commitments.key_id
            or actual.key_id != expected.key_id
            or not hmac.compare_digest(actual.value_b64, expected.value_b64)
        ):
            raise PermissionError("child memory proposal authority invalid")
        return unsigned


__all__ = [
    "AuthenticatedChildMemoryRecordAuthority",
    "ChildMemoryRecordAuthority",
    "AuthenticatedChildMemoryProposalAuthority",
    "ChildMemoryProposalAuthority",
    "MemoryChildAuthorityCommitments",
]
