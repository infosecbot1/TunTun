from __future__ import annotations

import hmac
from typing import Literal, Protocol
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.memory import MemoryProposalDraft, ProposalContext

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


class MemoryChildAuthorityCommitments:
    def __init__(self, commitments: _CommitmentService) -> None:
        if not callable(getattr(commitments, "commit_private", None)):
            raise TypeError("child memory authority commitment service required")
        self._commitments = commitments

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
    "AuthenticatedChildMemoryProposalAuthority",
    "ChildMemoryProposalAuthority",
    "MemoryChildAuthorityCommitments",
]
