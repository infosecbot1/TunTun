# child-memory-approved-path incremental review final-v5

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## packages/contracts/src/tuntun_contracts/actions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/src/tuntun_contracts/actions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/src/tuntun_contracts/actions.py
index 27cd995..18d5a27 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/src/tuntun_contracts/actions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/src/tuntun_contracts/actions.py
@@ -1,21 +1,21 @@
 # packages/contracts/src/tuntun_contracts/actions.py
 from __future__ import annotations
 
 import re
 from collections.abc import Mapping
 from datetime import UTC, datetime
 from types import MappingProxyType
 from typing import Annotated, Any, Literal, Self, TypeAlias, cast
 from uuid import UUID, uuid5
 
-from pydantic import AwareDatetime, Field, model_validator
+from pydantic import AwareDatetime, Field, field_validator, model_validator
 
 from .base import Commitment, ContractModel
 from .identity import PersonaTraits
 from .memory import MemoryContent, MemoryProposalDraft
 
 _SECURITY_FINDING_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_.:-]{0,127}$")
 _SECURITY_FINDING_NAMESPACE = UUID("37df89d1-57ab-53a5-a34e-6ffb2f224781")
 
 
 def security_finding_resource_id(finding_id: str) -> UUID:
@@ -155,41 +155,69 @@ class ComponentStatusActionDraft(ActionDraftBase):
         if self.component != self.action_name.removesuffix(".status"):
             raise ValueError("status component mismatch")
         return self
 
 
 class DiagnosticActionDraft(ActionDraftBase):
     action_name: Literal["reachy.gesture_test", "offline.prompt_test"]
     registered_asset_id: Annotated[str, Field(min_length=1, max_length=128)]
 
 
+class ChildMemoryDecisionEvidence(ContractModel):
+    original_kind: Literal[
+        "episodic", "semantic", "preference", "procedural", "relational", "policy"
+    ]
+    subject_authority_generation: Annotated[int, Field(ge=1)]
+    guardian_id: UUID
+    guardian_generation: Annotated[int, Field(ge=1)]
+    child_consent_receipt_id: UUID
+    proposal_authority_commitment: Commitment
+    result_memory_id: UUID | None
+    target_valid_until: AwareDatetime | None
+
+    @field_validator("target_valid_until")
+    @classmethod
+    def utc_target_validity(cls, value: datetime | None) -> datetime | None:
+        if value is not None and value.utcoffset() != UTC.utcoffset(value):
+            raise ValueError("child memory target validity must be UTC")
+        return value
+
+
 class MemoryActionDraft(ActionDraftBase):
     action_name: Literal[
         "memory.propose",
         "memory.approve",
         "memory.edit_approve",
         "memory.reject",
         "memory.expire",
         "memory.delete",
         "memory.export",
     ]
     subject_id: UUID
     proposal_id_ref: UUID | None = None
     memory_id: UUID | None = None
     expected_version: Annotated[int, Field(ge=1)] | None = None
     decision: Literal["approve", "reject"] | None = None
     edited_content: MemoryContent | None = None
     memory_proposal: MemoryProposalDraft | None = None
     export_format: Literal["json"] | None = None
+    child_decision_evidence: ChildMemoryDecisionEvidence | None = None
 
     @model_validator(mode="after")
     def exact_memory_operation_shape(self) -> MemoryActionDraft:
+        if self.child_decision_evidence is not None:
+            if self.action_name not in {"memory.approve", "memory.edit_approve", "memory.reject"}:
+                raise ValueError("child evidence requires a memory decision")
+            if (self.action_name == "memory.reject") != (
+                self.child_decision_evidence.result_memory_id is None
+            ):
+                raise ValueError("child decision result identity mismatch")
         if self.action_name == "memory.propose":
             if self.memory_proposal is None or self.memory_proposal.subject_id != self.subject_id:
                 raise ValueError("memory.propose requires the exact server-mapped proposal")
             if any(
                 (
                     self.proposal_id_ref,
                     self.memory_id,
                     self.expected_version,
                     self.decision,
                     self.edited_content,

## packages/contracts/src/tuntun_contracts/__init__.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/src/tuntun_contracts/__init__.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/src/tuntun_contracts/__init__.py
index 45e3e41..1ac7321 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/src/tuntun_contracts/__init__.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/src/tuntun_contracts/__init__.py
@@ -1,20 +1,21 @@
 # packages/contracts/src/tuntun_contracts/__init__.py
 from typing import Final
 
 from .actions import (
     ActionBinding,
     ActionDraftBase,
     ActionProposalDraft,
     ActionReceipt,
     AuditActionDraft,
     BackupActionDraft,
+    ChildMemoryDecisionEvidence,
     ComponentStatusActionDraft,
     ConsentActionDraft,
     CredentialActionDraft,
     DiagnosticActionDraft,
     FamilyStageReviewActionDraft,
     IdentityActionDraft,
     LatencyDeviationActionDraft,
     MemoryActionDraft,
     PrivacyReductionActionDraft,
     ProfileActionDraft,
@@ -215,20 +216,21 @@ from .speech import (
 )
 
 __version__: str = "0.1.0-beta.1"
 
 _REGISTERED_CONTRACT_MODELS: Final[tuple[type[ContractModel], ...]] = (
     ActionBinding,
     ActionDraftBase,
     ActionReceipt,
     AuditActionDraft,
     BackupActionDraft,
+    ChildMemoryDecisionEvidence,
     ComponentStatusActionDraft,
     ConsentActionDraft,
     CredentialActionDraft,
     DiagnosticActionDraft,
     FamilyStageReviewActionDraft,
     IdentityActionDraft,
     LatencyDeviationActionDraft,
     MemoryActionDraft,
     PrivacyReductionActionDraft,
     ProfileActionDraft,
@@ -388,20 +390,21 @@ __all__ = (
     "BackupActionDraft",
     "ComponentStatusActionDraft",
     "ConsentActionDraft",
     "CredentialActionDraft",
     "DiagnosticActionDraft",
     "FamilyStageReviewActionDraft",
     "IdentityActionDraft",
     "LatencyDeviationActionDraft",
     "latency_deviation_action_parameters",
     "MemoryActionDraft",
+    "ChildMemoryDecisionEvidence",
     "PrivacyReductionActionDraft",
     "ProfileActionDraft",
     "ProviderActionDraft",
     "ReleaseP1R0ActionDraft",
     "SafetyActionDraft",
     "SearchActionDraft",
     "SecurityFindingActionDraft",
     "TimerCreateActionDraft",
     "TimerTargetActionDraft",
     "ValidatedActionProposal",

## apps/core/src/tuntun_core/services/memory/child_authority.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/memory/child_authority.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/memory/child_authority.py
index 18d9a50..1950492 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/memory/child_authority.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/memory/child_authority.py
@@ -1,19 +1,20 @@
 from __future__ import annotations
 
 import hmac
-from typing import Literal, Protocol
+from datetime import timedelta
+from typing import Literal, Protocol, Self
 from uuid import UUID
 
-from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
-from tuntun_contracts.base import Commitment, canonical_mapping_bytes
-from tuntun_contracts.memory import MemoryProposalDraft, ProposalContext
+from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
+from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
+from tuntun_contracts.memory import MemoryContent, MemoryProposalDraft, ProposalContext
 
 _PURPOSE = "memory.child.proposal.authority.v1"
 
 
 class _CommitmentService(Protocol):
     key_id: str
 
     def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...
 
 
@@ -37,26 +38,147 @@ class ChildMemoryProposalAuthority(BaseModel):
     target_memory_version: int | None = Field(default=None, ge=1)
     captured_at: AwareDatetime
 
 
 class AuthenticatedChildMemoryProposalAuthority(ChildMemoryProposalAuthority):
     """Signed envelope persisted at the SQL worker boundary."""
 
     commitment: Commitment
 
 
+class ChildMemoryRecordAuthority(BaseModel):
+    """Version-specific evidence; never itself a write authorization capability."""
+
+    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
+    memory_id: UUID
+    memory_version: int = Field(ge=1)
+    household_id: UUID
+    subject_id: UUID
+    child_profile_class: Literal["k2", "n1"]
+    subject_authority_generation: int = Field(ge=1)
+    guardian_id: UUID
+    guardian_generation: int = Field(ge=1)
+    child_consent_receipt_id: UUID
+    kind: Literal["episodic", "semantic", "preference", "procedural", "relational", "policy"]
+    audience: Literal["guardian_child", "household_all"]
+    sensitivity: Sensitivity
+    proposal_id: UUID
+    proposal_version: int = Field(ge=1)
+    proposal_authority_commitment: Commitment
+    action_proposal_id: UUID
+    approval_grant_id: UUID
+    child_safe_audience_approval_grant_id: UUID | None
+    decision_kind: Literal["approve", "edit_approve"]
+    decision_policy_version: str = Field(min_length=1, max_length=128)
+    approved_at: AwareDatetime
+    valid_until: AwareDatetime | None
+    source_receipt_ids: tuple[UUID, ...] = Field(min_length=1, max_length=8)
+    final_claim_commitment: Commitment
+
+    @model_validator(mode="after")
+    def exact_evidence(self) -> Self:
+        if self.approved_at.utcoffset() != timedelta(0) or (
+            self.valid_until is not None and self.valid_until.utcoffset() != timedelta(0)
+        ):
+            raise ValueError("child memory authority timestamps must be UTC")
+        if self.action_proposal_id == self.proposal_id:
+            raise ValueError("action and memory proposals must be distinct")
+        if len(set(self.source_receipt_ids)) != len(self.source_receipt_ids):
+            raise ValueError("duplicate source receipt")
+        expected = self.approval_grant_id if self.audience == "household_all" else None
+        if self.child_safe_audience_approval_grant_id != expected:
+            raise ValueError("child safe audience approval mismatch")
+        return self
+
+
+class AuthenticatedChildMemoryRecordAuthority(ChildMemoryRecordAuthority):
+    commitment: Commitment
+
+
 class MemoryChildAuthorityCommitments:
     def __init__(self, commitments: _CommitmentService) -> None:
         if not callable(getattr(commitments, "commit_private", None)):
             raise TypeError("child memory authority commitment service required")
         self._commitments = commitments
 
+    def commit_final_claim(
+        self, content: MemoryContent, authority: ChildMemoryRecordAuthority
+    ) -> Commitment:
+        if type(authority) is not ChildMemoryRecordAuthority:
+            raise TypeError("unsigned child memory record authority required")
+        closed = ChildMemoryRecordAuthority.model_validate(
+            authority.model_dump(mode="python"), strict=True
+        )
+        if content.kind != closed.kind:
+            raise PermissionError("child memory final claim invalid")
+        return self._commitments.commit_private(
+            "memory.child.final.claim.v1",
+            canonical_mapping_bytes(
+                {
+                    "content": content.model_dump(mode="json"),
+                    **closed.model_dump(
+                        mode="json",
+                        include={
+                            "memory_id",
+                            "memory_version",
+                            "household_id",
+                            "subject_id",
+                            "kind",
+                            "audience",
+                            "sensitivity",
+                            "source_receipt_ids",
+                            "valid_until",
+                        },
+                    ),
+                }
+            ),
+        )
+
+    def require_final_claim(
+        self, content: MemoryContent, authority: ChildMemoryRecordAuthority
+    ) -> None:
+        self._require_equal(
+            authority.final_claim_commitment, self.commit_final_claim(content, authority)
+        )
+
+    def commit_record(self, authority: ChildMemoryRecordAuthority) -> Commitment:
+        if type(authority) is not ChildMemoryRecordAuthority:
+            raise TypeError("unsigned child memory record authority required")
+        closed = ChildMemoryRecordAuthority.model_validate(
+            authority.model_dump(mode="python"), strict=True
+        )
+        return self._commitments.commit_private(
+            "memory.child.record.authority.v1",
+            canonical_mapping_bytes(closed.model_dump(mode="json")),
+        )
+
+    def require_record(
+        self, authority: AuthenticatedChildMemoryRecordAuthority
+    ) -> ChildMemoryRecordAuthority:
+        if type(authority) is not AuthenticatedChildMemoryRecordAuthority:
+            raise PermissionError("child memory record authority invalid")
+        unsigned = ChildMemoryRecordAuthority.model_validate(
+            authority.model_dump(mode="python", exclude={"commitment"}), strict=True
+        )
+        self._require_equal(authority.commitment, self.commit_record(unsigned))
+        return unsigned
+
+    def _require_equal(self, actual: Commitment, expected: Commitment) -> None:
+        if (
+            actual.algorithm != "HMAC-SHA-256"
+            or actual.algorithm != expected.algorithm
+            or actual.key_id != self._commitments.key_id
+            or actual.key_id != expected.key_id
+            or not hmac.compare_digest(actual.value_b64, expected.value_b64)
+        ):
+            raise PermissionError("child memory record authority invalid")
+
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
@@ -90,14 +212,16 @@ class MemoryChildAuthorityCommitments:
             or actual.algorithm != expected.algorithm
             or actual.key_id != self._commitments.key_id
             or actual.key_id != expected.key_id
             or not hmac.compare_digest(actual.value_b64, expected.value_b64)
         ):
             raise PermissionError("child memory proposal authority invalid")
         return unsigned
 
 
 __all__ = [
+    "AuthenticatedChildMemoryRecordAuthority",
+    "ChildMemoryRecordAuthority",
     "AuthenticatedChildMemoryProposalAuthority",
     "ChildMemoryProposalAuthority",
     "MemoryChildAuthorityCommitments",
 ]

## apps/core/src/tuntun_core/services/actions/parameter_binding.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/parameter_binding.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/parameter_binding.py
index 6956f76..394ab26 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/parameter_binding.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/parameter_binding.py
@@ -1,33 +1,76 @@
 from __future__ import annotations
 
 import hmac
 import re
 from collections.abc import Mapping
 from typing import Protocol, cast
 from uuid import UUID
 
 import rfc8785
 from rfc8785._impl import _Value as Rfc8785Value
-from tuntun_contracts.actions import ACTION_RESOURCE_TYPE_BY_NAME, ActionBinding
+from tuntun_contracts.actions import ACTION_RESOURCE_TYPE_BY_NAME, ActionBinding, MemoryActionDraft
 from tuntun_contracts.base import Commitment
 from tuntun_contracts.commitments import commit_private
 from tuntun_contracts.identity import PersonaTraits
+from tuntun_contracts.memory import MemoryContent, MemoryProposalDraft
 from tuntun_core.domain.profile import (
     ConsentPurpose,
     GrantConsent,
     Modality,
     ProfileClass,
     RevokeConsent,
 )
 
 
+def child_memory_decision_parameters(
+    *,
+    draft: MemoryActionDraft,
+    memory_proposal: MemoryProposalDraft,
+    final_content: MemoryContent | None,
+) -> dict[str, object]:
+    """One exact, purpose-bound guardian decision payload, including explicit nulls."""
+    if type(draft) is not MemoryActionDraft or type(memory_proposal) is not MemoryProposalDraft:
+        raise TypeError("exact child memory decision contracts required")
+    closed = MemoryActionDraft.model_validate(draft.model_dump(mode="python"), strict=True)
+    proposal = MemoryProposalDraft.model_validate(
+        memory_proposal.model_dump(mode="python"), strict=True
+    )
+    if closed.child_decision_evidence is None:
+        raise PermissionError("child memory decision evidence required")
+    if (
+        proposal.content is None
+        or closed.child_decision_evidence.original_kind != proposal.content.kind
+    ):
+        raise PermissionError("child memory original kind mismatch")
+    return {
+        "action_name": closed.action_name,
+        "decision": closed.decision,
+        "subject_id": str(closed.subject_id),
+        "proposal_id": str(closed.proposal_id_ref),
+        "proposal_version": closed.expected_version,
+        "child_decision_evidence": closed.child_decision_evidence.model_dump(mode="json"),
+        "edited_content": None
+        if closed.edited_content is None
+        else closed.edited_content.model_dump(mode="json"),
+        "final_content": None if final_content is None else final_content.model_dump(mode="json"),
+        "memory_proposal": proposal.model_dump(mode="json"),
+        "audience": None if proposal.audience is None else proposal.audience.value,
+        "sensitivity": proposal.sensitivity.value,
+        "operation": proposal.operation,
+        "target_memory_id": None
+        if proposal.target_memory_id is None
+        else str(proposal.target_memory_id),
+        "target_memory_version": proposal.expected_version,
+    }
+
+
 class _ProfileCreateCommand(Protocol):
     household_id: UUID
     subject_id: UUID
     profile_class: ProfileClass
     guardian_id: UUID | None
     display_label: str
 
 
 class _ProfilePersonaCommand(Protocol):
     subject_id: UUID

## apps/core/src/tuntun_core/services/actions/providers/memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/providers/memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/providers/memory.py
index e69de29..2cffa58 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/providers/memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/providers/memory.py
@@ -0,0 +1,71 @@
+from __future__ import annotations
+
+from typing import Protocol
+
+from tuntun_contracts.actions import ActionReceipt, MemoryActionDraft, ValidatedActionProposal
+from tuntun_contracts.memory import DecideMemoryProposal, MemoryProposal
+from tuntun_contracts.policy import AuthContext
+from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort
+from tuntun_core.services.actions.receipts import ActionReceiptValidator
+from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol
+
+
+class MemoryDecisionPort(Protocol):
+    async def decide_in_uow(
+        self,
+        uow: AsyncUnitOfWorkProtocol,
+        command: DecideMemoryProposal,
+        auth: AuthContext,
+        *,
+        action: ValidatedActionProposal,
+    ) -> MemoryProposal: ...
+
+
+class MemoryLocalActionProvider:
+    provider_name = "memory"
+    action_names = frozenset({"memory.approve", "memory.edit_approve", "memory.reject"})
+
+    def __init__(self, decisions: MemoryDecisionPort, receipts: ActionReceiptFactoryPort) -> None:
+        self._decisions = decisions
+        self._receipts = receipts
+
+    async def execute_in_uow(
+        self, uow: AsyncUnitOfWorkProtocol, proposal: ValidatedActionProposal, auth: AuthContext
+    ) -> ActionReceipt:
+        if type(proposal) is not ValidatedActionProposal:
+            raise PermissionError("action_provider_operation_mismatch")
+        closed = ValidatedActionProposal.model_validate(
+            proposal.model_dump(mode="python"), strict=True
+        )
+        draft = closed.draft
+        if (
+            type(draft) is not MemoryActionDraft
+            or draft.action_name not in self.action_names
+            or draft.proposal_id_ref is None
+            or draft.expected_version is None
+            or draft.decision is None
+            or closed.resource_scope != f"memory:{draft.proposal_id_ref}"
+        ):
+            raise PermissionError("action_provider_operation_mismatch")
+        await self._decisions.decide_in_uow(
+            uow,
+            DecideMemoryProposal(
+                proposal_id=draft.proposal_id_ref,
+                decision=draft.decision,
+                edited_content=draft.edited_content,
+                expected_version=draft.expected_version,
+                decision_parameter_commitment=closed.binding.parameter_commitment,
+            ),
+            auth,
+            action=closed,
+        )
+        receipt = self._receipts.executed(closed, provider_name=self.provider_name)
+        return ActionReceiptValidator().require_exact(
+            receipt,
+            proposal_id=closed.binding.proposal_id,
+            household_id=closed.binding.household_id,
+            action_name=closed.binding.action_name,
+            resource_scope=closed.resource_scope,
+            resource_id=closed.binding.resource_id,
+            idempotency_key=closed.binding.idempotency_key,
+        )

## apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
index e69de29..6007ece 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
@@ -0,0 +1,443 @@
+from __future__ import annotations
+
+import json
+from datetime import datetime, timedelta
+from typing import Literal, Protocol, cast
+from uuid import UUID, uuid4
+
+from tuntun_contracts.actions import MemoryActionDraft, ValidatedActionProposal
+from tuntun_contracts.audit import AuditDraft
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.memory import (
+    ApprovedMemory,
+    DecideMemoryProposal,
+    MemoryAudience,
+    MemoryProposal,
+)
+from tuntun_contracts.policy import AssuranceLevel, AuthContext
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.adapters.sqlcipher.memory_repository import (
+    _ChildMemoryWriteProof,
+    _insert_memory_record,
+    _replace_memory_record,
+)
+from tuntun_core.domain.profile import ConsentPurpose
+from tuntun_core.services.actions.parameter_binding import (
+    ActionParameterBindingVerifier,
+    child_memory_decision_parameters,
+)
+from tuntun_core.services.actions.proposals import ActionProposalService, ActionProposalUnitOfWork
+from tuntun_core.services.audit.ledger import AsyncAuditLedger
+from tuntun_core.services.auth.local import LocalAuthenticationService
+from tuntun_core.services.data_lifecycle.retention import default_memory_lifecycle
+from tuntun_core.services.identity.consent import ConsentDenied
+from tuntun_core.services.identity.runtime import PrivateCommitmentService
+from tuntun_core.services.memory.child_authority import (
+    AuthenticatedChildMemoryProposalAuthority,
+    AuthenticatedChildMemoryRecordAuthority,
+    ChildMemoryRecordAuthority,
+    MemoryChildAuthorityCommitments,
+)
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
+from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol
+
+
+class _Pseudonyms(Protocol):
+    def for_subject(self, household_id: UUID, subject_id: UUID | None) -> str: ...
+
+
+def child_memory_record_authority(
+    tx: UnitOfWorkProtocol, memory_id: UUID, memory_version: int
+) -> AuthenticatedChildMemoryRecordAuthority | None:
+    """Metadata only. Serialize before leaving the SQL worker."""
+    row = (
+        tx.exec_driver_sql(
+            "SELECT * FROM memory_record_child_authorities WHERE memory_id=? AND memory_version=?",
+            (str(memory_id), memory_version),
+        )
+        .mappings()
+        .first()
+    )
+    if row is None:
+        return None
+    try:
+        payload = dict(row)
+        for field in (
+            "proposal_authority_commitment",
+            "final_claim_commitment",
+            "commitment",
+            "source_receipt_ids",
+        ):
+            payload[field] = json.loads(payload.pop(f"{field}_json"))
+        return AuthenticatedChildMemoryRecordAuthority.model_validate_json(
+            json.dumps(payload), strict=True
+        )
+    except (TypeError, ValueError) as error:
+        raise PermissionError("child memory record authority invalid") from error
+
+
+def _insert_record_authority(
+    tx: UnitOfWorkProtocol, authority: AuthenticatedChildMemoryRecordAuthority
+) -> None:
+    values = authority.model_dump(mode="json")
+    for field in (
+        "proposal_authority_commitment",
+        "final_claim_commitment",
+        "commitment",
+        "source_receipt_ids",
+    ):
+        values[f"{field}_json"] = json.dumps(
+            values.pop(field), sort_keys=True, separators=(",", ":")
+        )
+    values["approved_at"] = utc_storage(authority.approved_at)
+    values["valid_until"] = (
+        None if authority.valid_until is None else utc_storage(authority.valid_until)
+    )
+    tx.exec_driver_sql(
+        f"INSERT INTO memory_record_child_authorities ({','.join(values)}) "
+        f"VALUES ({','.join('?' for _ in values)})",
+        tuple(values.values()),
+    )
+
+
+class SqlChildMemoryDecisionService:
+    def __init__(
+        self,
+        *,
+        authentication: LocalAuthenticationService,
+        proposals: ActionProposalService,
+        consents: object,
+        commitments: MemoryChildAuthorityCommitments,
+        parameters: ActionParameterBindingVerifier,
+        clock: ClockPort,
+        audit: AsyncAuditLedger,
+        audit_commitments: PrivateCommitmentService,
+        pseudonyms: _Pseudonyms,
+    ) -> None:
+        if type(authentication) is not LocalAuthenticationService:
+            raise TypeError("real local authentication required")
+        self._authentication = authentication
+        self._proposals = proposals
+        self._consents = consents
+        self._commitments = commitments
+        self._parameters = parameters
+        self._clock = clock
+        self._audit = audit
+        self._audit_commitments = audit_commitments
+        self._pseudonyms = pseudonyms
+
+    async def decide_in_uow(
+        self,
+        uow: AsyncUnitOfWorkProtocol,
+        command: DecideMemoryProposal,
+        auth: AuthContext,
+        *,
+        action: ValidatedActionProposal,
+    ) -> MemoryProposal:
+        # Imported here to preserve the existing proposal parser and avoid a module cycle.
+        from .local_memory import (
+            _CHILD_PROFILE_CLASSES,
+            ChildMemoryConsentVerifierPort,
+            _child_proposal_authority,
+            _decision_action_name,
+            _load_current_active_guardian,
+            _load_exact_scoped_profile,
+            _proposal_admission_metadata,
+            _proposal_context_from_row,
+            _proposal_draft_from_row,
+            _proposal_row,
+            _require_child_proposal_draft,
+            _require_exact_child_consent,
+            _require_exact_child_replacement_target,
+            _update_proposal_status,
+        )
+
+        if (
+            type(command) is not DecideMemoryProposal
+            or type(auth) is not AuthContext
+            or type(action) is not ValidatedActionProposal
+        ):
+            raise PermissionError("child memory decision authority required")
+        command = DecideMemoryProposal.model_validate(
+            command.model_dump(mode="python"), strict=True
+        )
+        action = ValidatedActionProposal.model_validate(
+            action.model_dump(mode="python"), strict=True
+        )
+        auth = AuthContext.model_validate(auth.model_dump(mode="python"), strict=True)
+        draft = action.draft
+        if type(draft) is not MemoryActionDraft or draft.child_decision_evidence is None:
+            raise PermissionError("child memory decision evidence required")
+        evidence = draft.child_decision_evidence
+        if (
+            draft.proposal_id_ref != command.proposal_id
+            or draft.expected_version != command.expected_version
+            or draft.decision != command.decision
+            or draft.edited_content != command.edited_content
+            or draft.action_name != _decision_action_name(command)
+            or draft.proposal_id == command.proposal_id
+            or auth.binding != action.binding
+            or command.decision_parameter_commitment != action.binding.parameter_commitment
+        ):
+            raise PermissionError("child memory decision binding mismatch")
+        now = self._clock.now()
+        if (
+            auth.grant_id is None
+            or auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
+            or auth.assurance_source != "passkey"
+            or action.required_assurance != "passkey_verified"
+            or not timedelta(0) <= now - auth.consumed_at <= timedelta(seconds=120)
+        ):
+            raise PermissionError("fresh child guardian passkey required")
+        exact_auth = await self._authentication.require_consumed_context_in_uow(
+            cast(IdentityUnitOfWork, uow), auth.grant_id, action.binding
+        )
+        if exact_auth != auth:
+            raise PermissionError("child memory consumed grant mismatch")
+        stored_action = await self._proposals.require_pending_current_in_uow(
+            cast(ActionProposalUnitOfWork, uow), draft.proposal_id, action.binding
+        )
+        if stored_action.validated != action:
+            raise PermissionError("child memory stored action mismatch")
+        metadata = await uow.run_sync(
+            lambda tx: _proposal_admission_metadata(tx, command.proposal_id)
+        )
+        if (
+            metadata is None
+            or metadata["proposal_id"] != str(command.proposal_id)
+            or metadata["status"] != "pending"
+            or metadata["proposal_version"] != command.expected_version
+            or metadata["household_id"] != str(action.binding.household_id)
+            or metadata["subject_id"] != str(draft.subject_id)
+        ):
+            raise PermissionError("child memory proposal not pending")
+        if parse_utc_storage(str(metadata["expires_at"])) <= now:
+            raise PermissionError("child memory proposal expired")
+        # The consumed grant and exact stored authenticated action were checked above.
+        # Unsigned proposal metadata cannot change its frozen original classification.
+        if metadata["kind"] != evidence.original_kind:
+            raise PermissionError("child memory proposal kind changed")
+        child = await _load_exact_scoped_profile(uow, action.binding.household_id, draft.subject_id)
+        if child.profile_class not in _CHILD_PROFILE_CLASSES:
+            raise PermissionError("current child authority required")
+        guardian = await _load_current_active_guardian(uow, child)
+        try:
+            receipt = await cast(
+                ChildMemoryConsentVerifierPort, self._consents
+            ).require_current_in_uow(
+                cast(IdentityUnitOfWork, uow), child.id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
+            )
+        except ConsentDenied as error:
+            raise PermissionError("child durable memory consent required") from error
+        _require_exact_child_consent(receipt, child, guardian, now)
+
+        def capture_json(tx: UnitOfWorkProtocol) -> str:
+            captured = _child_proposal_authority(tx, command.proposal_id, command.expected_version)
+            if captured is None:
+                raise PermissionError("child memory proposal authority required")
+            return captured.model_dump_json()
+
+        captured = AuthenticatedChildMemoryProposalAuthority.model_validate_json(
+            await uow.run_sync(capture_json), strict=True
+        )
+        if (
+            draft.subject_id != child.id
+            or action.binding.household_id != child.household_id
+            or auth.subject_id != guardian.id
+            or evidence.guardian_id != guardian.id
+            or evidence.subject_authority_generation != child.authority_generation
+            or captured.subject_authority_generation != child.authority_generation
+            or evidence.guardian_generation != child.guardian_generation
+            or captured.guardian_generation != child.guardian_generation
+            or captured.guardian_id != guardian.id
+            or captured.child_consent_receipt_id != receipt.id
+            or evidence.child_consent_receipt_id != receipt.id
+            or evidence.proposal_authority_commitment != captured.commitment
+            or captured.proposal_id != command.proposal_id
+            or captured.proposal_version != command.expected_version
+            or captured.household_id != child.household_id
+            or captured.subject_id != child.id
+        ):
+            raise PermissionError("child memory proposal authority changed")
+        final_kind = (
+            evidence.original_kind
+            if command.edited_content is None
+            else command.edited_content.kind
+        )
+        if evidence.original_kind == "policy" or (
+            command.decision != "reject" and final_kind in {"procedural", "relational", "policy"}
+        ):
+            await cast(IdentityUnitOfWork, uow).profiles.require_current_owner_guardian_generation(
+                child.household_id, guardian.id, now
+            )
+        # Current child/guardian/original-receipt authority admits the pending body.
+        # Policy bodies additionally require actual ownership, including rejection.
+        # Evidence and its stored commitment are not standalone read capabilities.
+        row = await uow.run_sync(lambda tx: _proposal_row(tx, command.proposal_id))
+        if row is None or any(row[name] != value for name, value in metadata.items()):
+            raise PermissionError("child memory proposal changed")
+        proposal = _proposal_draft_from_row(row)
+        context = _proposal_context_from_row(row)
+        _require_child_proposal_draft(proposal)
+        if proposal.content is None or proposal.content.kind != metadata["kind"]:
+            raise PermissionError("child memory proposal kind changed")
+        self._commitments.require_proposal(proposal, context, captured)
+        final_content = (
+            None if command.decision == "reject" else command.edited_content or proposal.content
+        )
+        if final_content is not None and final_content.kind == "working":
+            raise PermissionError("child durable memory required")
+        self._parameters.require(
+            action.binding,
+            action_name=draft.action_name,
+            resource_type="memory",
+            resource_id=proposal.proposal_id,
+            actor_id=guardian.id,
+            parameters=child_memory_decision_parameters(
+                draft=draft, memory_proposal=proposal, final_content=final_content
+            ),
+        )
+        if final_content is not None and final_content.kind in {
+            "procedural",
+            "relational",
+            "policy",
+        }:
+            await cast(IdentityUnitOfWork, uow).profiles.require_current_owner_guardian_generation(
+                child.household_id, guardian.id, now
+            )
+
+        def persist(tx: UnitOfWorkProtocol) -> MemoryProposal:
+            current = _proposal_row(tx, proposal.proposal_id)
+            if current != row:
+                raise PermissionError("child memory proposal changed")
+            _require_exact_child_replacement_target(tx, proposal)
+            valid_until: datetime | None = None
+            version = 1
+            if proposal.operation == "replace":
+                target = tx.exec_driver_sql(
+                    "SELECT valid_until FROM memory_records WHERE memory_id=?",
+                    (str(proposal.target_memory_id),),
+                ).one()
+                valid_until = None if target[0] is None else parse_utc_storage(str(target[0]))
+                if evidence.target_valid_until != valid_until:
+                    raise PermissionError("child memory target validity changed")
+                version = cast(int, proposal.expected_version) + 1
+            elif evidence.target_valid_until is not None:
+                raise PermissionError("child memory create target validity invalid")
+            if command.decision == "reject":
+                _update_proposal_status(tx, proposal, auth, "rejected", utc_storage(now))
+                return MemoryProposal(draft=proposal, status="rejected")
+            memory_id = evidence.result_memory_id
+            if memory_id is None or final_content is None or proposal.audience is None:
+                raise PermissionError("child memory approval incomplete")
+            if proposal.operation == "replace" and memory_id != proposal.target_memory_id:
+                raise PermissionError("child memory result target mismatch")
+            if proposal.operation == "create" and memory_id in {
+                proposal.proposal_id,
+                draft.proposal_id,
+            }:
+                raise PermissionError("child memory result identity reused")
+            if proposal.operation == "create" and final_content.kind == "episodic":
+                valid_until = default_memory_lifecycle("episodic", created_at=now).expires_at
+            unsigned = ChildMemoryRecordAuthority(
+                memory_id=memory_id,
+                memory_version=version,
+                household_id=child.household_id,
+                subject_id=child.id,
+                child_profile_class=captured.child_profile_class,
+                subject_authority_generation=child.authority_generation,
+                guardian_id=guardian.id,
+                guardian_generation=child.guardian_generation,
+                child_consent_receipt_id=receipt.id,
+                kind=final_content.kind,
+                audience=cast(Literal["guardian_child", "household_all"], proposal.audience.value),
+                sensitivity=proposal.sensitivity,
+                proposal_id=proposal.proposal_id,
+                proposal_version=command.expected_version,
+                proposal_authority_commitment=captured.commitment,
+                action_proposal_id=draft.proposal_id,
+                approval_grant_id=cast(UUID, auth.grant_id),
+                child_safe_audience_approval_grant_id=auth.grant_id
+                if proposal.audience is MemoryAudience.HOUSEHOLD_ALL
+                else None,
+                decision_kind="edit_approve" if command.edited_content is not None else "approve",
+                decision_policy_version=action.binding.policy_version,
+                approved_at=now,
+                valid_until=valid_until,
+                source_receipt_ids=proposal.source_receipt_ids,
+                final_claim_commitment=captured.commitment,
+            )
+            unsigned = ChildMemoryRecordAuthority.model_validate(
+                {
+                    **unsigned.model_dump(mode="python"),
+                    "final_claim_commitment": self._commitments.commit_final_claim(
+                        final_content, unsigned
+                    ),
+                },
+                strict=True,
+            )
+            signed = AuthenticatedChildMemoryRecordAuthority(
+                **unsigned.model_dump(mode="python"),
+                commitment=self._commitments.commit_record(unsigned),
+            )
+            memory = ApprovedMemory(
+                memory_id=memory_id,
+                household_id=child.household_id,
+                subject_id=child.id,
+                content=final_content,
+                audience=proposal.audience,
+                sensitivity=proposal.sensitivity,
+                approved_proposal_id=proposal.proposal_id,
+                source_receipt_ids=proposal.source_receipt_ids,
+                valid_until=valid_until,
+            )
+            if proposal.operation == "create":
+                _insert_memory_record(
+                    tx,
+                    memory,
+                    now_text=utc_storage(now),
+                    child_write_proof=_ChildMemoryWriteProof(
+                        tx, memory, action, auth, self._parameters
+                    ),
+                )
+            else:
+                _replace_memory_record(
+                    tx,
+                    memory_id,
+                    cast(int, proposal.expected_version),
+                    memory,
+                    now_text=utc_storage(now),
+                    preserve_valid_until=True,
+                    child_write_proof=_ChildMemoryWriteProof(
+                        tx, memory, action, auth, self._parameters
+                    ),
+                )
+            _insert_record_authority(tx, signed)
+            _update_proposal_status(tx, proposal, auth, "approved", utc_storage(now))
+            return MemoryProposal(draft=proposal, status="approved")
+
+        result = await uow.run_sync(persist)
+        await self._audit.append(
+            uow,
+            AuditDraft(
+                event_id=uuid4(),
+                occurred_at=now,
+                actor_pseudonym=self._pseudonyms.for_subject(child.household_id, guardian.id),
+                action_code="memory.child.decision",
+                outcome=result.status,
+                reason_code="guardian_decision_recorded",
+                correlation_id=draft.proposal_id,
+                payload_commitment=self._audit_commitments.commit_private(
+                    "memory.child.decision.audit.v1",
+                    canonical_mapping_bytes(
+                        {
+                            "action_proposal_id": str(draft.proposal_id),
+                            "memory_proposal_id": str(proposal.proposal_id),
+                            "decision": result.status,
+                        }
+                    ),
+                ),
+            ),
+        )
+        return result

## apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
index 58a689e..a023a5f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
@@ -1,52 +1,58 @@
 from __future__ import annotations
 
-from collections.abc import Callable, Mapping
-from contextlib import suppress
+from collections.abc import Mapping
 from dataclasses import dataclass
 from datetime import datetime
 from typing import Literal, Protocol, cast
 from uuid import UUID, uuid4
 
+from tuntun_contracts.actions import ValidatedActionProposal
 from tuntun_contracts.base import Commitment, Sensitivity
 from tuntun_contracts.memory import (
     ApprovedMemory,
     DecideMemoryProposal,
     MemoryAudience,
     MemoryContent,
     MemoryKind,
     MemoryProposal,
     MemoryProposalDraft,
-    MemoryQuery,
-    MemoryReadContext,
-    MemoryRecord,
     ProposalContext,
 )
 from tuntun_contracts.policy import AuthContext
 from tuntun_contracts.ports import ClockPort, MemoryRepositoryPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.memory_projection import (
+    MemoryProjectionAuthorization as MemoryProjectionAuthorization,
+)
+from tuntun_core.adapters.sqlcipher.memory_projection import (
+    MemoryProjectionPurpose as MemoryProjectionPurpose,
+)
+from tuntun_core.adapters.sqlcipher.memory_projection import (
+    MemoryProjectionReader,
+)
+from tuntun_core.adapters.sqlcipher.memory_projection import (
+    MemoryReadMetadata as MemoryReadMetadata,
+)
 from tuntun_core.adapters.sqlcipher.memory_repository import (
-    _RECORD_COLUMNS,
     _ensure_active_subject,
     _insert_memory_record,
     _memory_content_from_json,
     _memory_content_json,
     _memory_kind,
-    _memory_row_to_record,
     _optional_uuid_field,
     _receipt_ids_from_json,
     _receipt_ids_json,
     _replace_memory_record,
     _require_elevated_memory_auth,
     _require_non_child_memory_target,
     _require_non_child_subject,
-    _sensitivity_values_up_to,
 )
 from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
 from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
 from tuntun_core.services.data_lifecycle.retention import default_memory_lifecycle
 from tuntun_core.services.memory.child_authority import (
     AuthenticatedChildMemoryProposalAuthority,
     ChildMemoryProposalAuthority,
     MemoryChildAuthorityCommitments,
 )
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
@@ -57,38 +63,20 @@ _ProposalStatus = Literal["pending", "approved", "rejected", "expired"]
 _ProposalOperation = Literal["create", "replace", "delete"]
 _PROPOSAL_COLUMNS = (
     "proposal_id,proposal_version,status,operation,household_id,subject_id,"
     "session_id,turn_id,actor_subject_id,idempotency_key,target_memory_id,"
     "expected_memory_version,kind,audience,sensitivity,content_json,"
     "confidence_micros,reason,claim_commitment_json,source_receipt_ids_json,"
     "expires_at,created_at,decided_at,decided_by_subject_id,decision_grant_id"
 )
 _ADULT_PROFILE_CLASSES = frozenset({ProfileClass.OWNER.value, ProfileClass.ADULT.value})
 _CHILD_PROFILE_CLASSES = frozenset({ProfileClass.K2.value, ProfileClass.N1.value})
-_SUBJECT_PROFILE_COLUMNS = (
-    "id,household_id,profile_class,guardian_id,guardian_generation,active,revoked_at"
-)
-_MEMORY_EXPORT_METADATA_COLUMNS = (
-    "memory_id,household_id,subject_id,version,kind,audience,sensitivity,valid_until"
-)
-
-
-@dataclass(frozen=True, slots=True)
-class _MemoryExportRecordMetadata:
-    memory_id: UUID
-    household_id: UUID
-    subject_id: UUID
-    version: int
-    kind: MemoryKind
-    audience: MemoryAudience
-    sensitivity: Sensitivity
-    valid_until: datetime | None
 
 
 @dataclass(frozen=True, slots=True)
 class _ProfileAuthority:
     id: UUID
     household_id: UUID
     guardian_id: UUID | None
     guardian_generation: int
     profile_class: str
     authority_generation: int
@@ -107,27 +95,43 @@ class ChildMemoryConsentVerifierPort(Protocol):
 class LocalMemoryProposalService:
     def __init__(
         self,
         uow_factory: AsyncUnitOfWorkFactory,
         repository: MemoryRepositoryPort,
         clock: ClockPort,
         *,
         decision_parameter_verifier: ActionParameterBindingVerifier | None = None,
         child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
         child_authority_commitments: MemoryChildAuthorityCommitments | None = None,
+        child_decisions: object | None = None,
     ) -> None:
         self._uow_factory = uow_factory
         self._repository = repository
         self._clock = clock
         self._decision_parameter_verifier = decision_parameter_verifier
         self._child_memory_consents = child_memory_consents
         self._child_authority_commitments = child_authority_commitments
+        self._child_decisions = child_decisions
+
+    async def decide_in_uow(
+        self,
+        uow: AsyncUnitOfWorkProtocol,
+        command: DecideMemoryProposal,
+        auth: AuthContext,
+        *,
+        action: ValidatedActionProposal,
+    ) -> MemoryProposal:
+        from .child_memory_decisions import SqlChildMemoryDecisionService
+
+        if type(self._child_decisions) is not SqlChildMemoryDecisionService:
+            raise PermissionError("child memory action-backed approval required")
+        return await self._child_decisions.decide_in_uow(uow, command, auth, action=action)
 
     async def stage(
         self,
         draft: MemoryProposalDraft,
         context: ProposalContext,
     ) -> MemoryProposal:
         async with self._uow_factory() as uow:
             proposal = await self.stage_in_uow(uow, draft, context)
             await uow.commit()
         return proposal
@@ -281,20 +285,25 @@ class LocalMemoryProposalService:
         if type(command) is not DecideMemoryProposal or type(auth) is not AuthContext:
             raise TypeError("memory proposal decision requires exact contract values")
 
         def decide_in_tx(tx: UnitOfWorkProtocol) -> MemoryProposal:
             row = _proposal_row(tx, command.proposal_id)
             if row is None:
                 raise PermissionError("memory decision authorization denied")
             draft = _proposal_draft_from_row(row)
             _ensure_active_subject(tx, draft.household_id, draft.subject_id)
             _require_non_child_subject(tx, draft.household_id, draft.subject_id)
+            if (
+                _child_proposal_authority(tx, draft.proposal_id, command.expected_version)
+                is not None
+            ):
+                raise PermissionError("child memory mutation requires action-backed approval")
             if draft.target_memory_id is not None:
                 _require_non_child_memory_target(tx, draft.target_memory_id)
             if row["status"] != "pending":
                 raise PermissionError("memory decision authorization denied")
             action_name = _decision_action_name(command)
             parameter_commitment = _decision_parameter_commitment(
                 draft,
                 command,
                 auth,
                 action_name=action_name,
@@ -324,450 +333,39 @@ class LocalMemoryProposalService:
             _apply_approved_memory_decision(tx, draft, command, now_text)
             _update_proposal_status(tx, draft, auth, "approved", now_text)
             return MemoryProposal(draft=draft, status="approved")
 
         async with self._uow_factory() as uow:
             proposal = await uow.run_sync(decide_in_tx)
             await uow.commit()
         return proposal
 
 
-class LocalMemoryQueryService:
-    """Authorized memory projection service.
+class LocalMemoryQueryService(MemoryProjectionReader):
+    """Canonical shared metadata-first memory query and export boundary."""
 
-    ``SqlMemoryRepository.query`` is storage-internal: this service is the public
-    read boundary that evaluates actor profile, target profile, audience, and
-    child durable-memory consent before any memory body is returned.
-    """
-
-    def __init__(
-        self,
-        uow_factory: AsyncUnitOfWorkFactory,
-        clock: ClockPort,
-        *,
-        child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
-    ) -> None:
-        self._uow_factory = uow_factory
-        self._clock = clock
-        self._child_memory_consents = child_memory_consents
-
-    async def query(
-        self,
-        query: MemoryQuery,
-        context: MemoryReadContext,
-    ) -> tuple[MemoryRecord, ...]:
-        if type(query) is not MemoryQuery or type(context) is not MemoryReadContext:
-            raise TypeError("memory query service requires exact contract values")
-        if query.household_id != context.household_id:
-            raise PermissionError("memory query authorization denied")
-        now = self._clock.now()
-        now_text = utc_storage(now)
-
-        def authorize_in_tx(
-            tx: UnitOfWorkProtocol,
-        ) -> tuple[tuple[MemoryAudience, ...], UUID | None]:
-            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
-            target = _subject_profile_row(tx, query.household_id, query.subject_id)
-            if actor is None or target is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            return _memory_query_authorization(actor, target)
-
-        def query_in_tx(tx: UnitOfWorkProtocol) -> tuple[MemoryRecord, ...]:
-            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
-            target = _subject_profile_row(tx, query.household_id, query.subject_id)
-            if actor is None or target is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            current_audiences, current_child_consent_subject_id = _memory_query_authorization(
-                actor,
-                target,
-            )
-            if current_child_consent_subject_id is not None and child_consent_subject_id is None:
-                raise PermissionError("child durable memory consent required")
-            if not current_audiences:
-                return ()
-            kind_placeholders = ",".join("?" for _ in query.kinds)
-            audience_placeholders = ",".join("?" for _ in current_audiences)
-            sensitivity_values = _sensitivity_values_up_to(query.maximum_sensitivity)
-            sensitivity_placeholders = ",".join("?" for _ in sensitivity_values)
-            rows = tx.exec_driver_sql(
-                f"SELECT {_RECORD_COLUMNS} FROM memory_records "
-                "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL "
-                f"AND kind IN ({kind_placeholders}) "
-                f"AND audience IN ({audience_placeholders}) "
-                f"AND sensitivity IN ({sensitivity_placeholders}) "
-                "AND (valid_until IS NULL OR valid_until > ?) "
-                "ORDER BY updated_at DESC, memory_id DESC LIMIT ?",
-                (
-                    str(query.household_id),
-                    str(query.subject_id),
-                    *(kind.value for kind in query.kinds),
-                    *(audience.value for audience in current_audiences),
-                    *sensitivity_values,
-                    now_text,
-                    query.limit,
-                ),
-            ).fetchall()
-            return tuple(
-                _memory_row_to_record(cast(_RowMappingSource, row)._mapping) for row in rows
-            )
-
-        async with self._uow_factory() as uow:
-            allowed_audiences, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
-            if child_consent_subject_id is not None:
-                await _require_child_memory_consent(
-                    self._child_memory_consents,
-                    uow=cast(IdentityUnitOfWork, uow),
-                    child_subject_id=child_consent_subject_id,
-                    now=now,
-                )
-            if not allowed_audiences:
-                await uow.rollback()
-                return ()
-            records = await uow.run_sync(query_in_tx)
-            await uow.rollback()
-        return records
-
-    async def query_for_profile_export(
-        self,
-        *,
-        household_id: UUID,
-        subject_id: UUID,
-        actor_subject_id: UUID,
-        limit: int = 64,
-    ) -> tuple[MemoryRecord, ...]:
-        if (
-            type(household_id) is not UUID
-            or type(subject_id) is not UUID
-            or type(actor_subject_id) is not UUID
-        ):
-            raise TypeError("memory profile export requires exact UUID values")
-        if type(limit) is not int or not 1 <= limit <= 64:
-            raise ValueError("memory profile export limit invalid")
-        now = self._clock.now()
-        child_consent: ConsentReceipt | None = None
-
-        def authorize_in_tx(
-            tx: UnitOfWorkProtocol,
-        ) -> tuple[tuple[MemoryAudience, ...], UUID | None]:
-            actor = _subject_profile_row(tx, household_id, actor_subject_id)
-            target = _subject_profile_row(tx, household_id, subject_id)
-            if actor is None or target is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            return _memory_query_authorization(actor, target)
-
-        def query_in_tx(tx: UnitOfWorkProtocol) -> tuple[_MemoryExportRecordMetadata, ...]:
-            current_time = self._clock.now()
-            now_text = utc_storage(current_time)
-            actor = _subject_profile_row(tx, household_id, actor_subject_id)
-            target = _subject_profile_row(tx, household_id, subject_id)
-            if actor is None or target is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            current_audiences, current_child_consent_subject_id = _memory_query_authorization(
-                actor,
-                target,
-            )
-            if current_child_consent_subject_id is not None and child_consent_subject_id is None:
-                raise PermissionError("child durable memory consent required")
-            if current_child_consent_subject_id is not None and not _child_consent_matches_in_tx(
-                tx, target, child_consent, current_time
-            ):
-                return ()
-            if not current_audiences:
-                return ()
-            audience_placeholders = ",".join("?" for _ in current_audiences)
-            sensitivity_values = _sensitivity_values_up_to(Sensitivity.RESTRICTED)
-            sensitivity_placeholders = ",".join("?" for _ in sensitivity_values)
-            rows = tx.exec_driver_sql(
-                f"SELECT {_MEMORY_EXPORT_METADATA_COLUMNS} FROM memory_records "
-                "WHERE household_id=? AND subject_id=? AND deleted_at IS NULL "
-                f"AND audience IN ({audience_placeholders}) "
-                f"AND sensitivity IN ({sensitivity_placeholders}) "
-                "AND (valid_until IS NULL OR valid_until > ?) "
-                "ORDER BY updated_at DESC, memory_id DESC LIMIT ?",
-                (
-                    str(household_id),
-                    str(subject_id),
-                    *(audience.value for audience in current_audiences),
-                    *sensitivity_values,
-                    now_text,
-                    limit,
-                ),
-            ).fetchall()
-            return tuple(
-                _memory_export_metadata_from_row(cast(_RowMappingSource, row)._mapping)
-                for row in rows
-            )
-
-        async with self._uow_factory() as uow:
-            allowed_audiences, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
-            await uow.rollback()
-        if child_consent_subject_id is not None:
-            child_consent = await _require_child_memory_consent_detached(
-                self._child_memory_consents,
-                household_id=household_id,
-                child_subject_id=child_consent_subject_id,
-                now=now,
-            )
-        async with self._uow_factory() as uow:
-            if not allowed_audiences:
-                await uow.rollback()
-                return ()
-            metadata_rows = await uow.run_sync(query_in_tx)
-            await uow.rollback()
-        records: list[MemoryRecord] = []
-        for metadata in metadata_rows:
-            record = await self._read_profile_export_record_body(
-                metadata,
-                actor_subject_id=actor_subject_id,
-            )
-            if record is not None:
-                records.append(record)
-        return tuple(records)
-
-    async def _read_profile_export_record_body(
-        self,
-        metadata: _MemoryExportRecordMetadata,
-        *,
-        actor_subject_id: UUID,
-    ) -> MemoryRecord | None:
-        now = self._clock.now()
-        child_consent: ConsentReceipt | None = None
-
-        def authorize_in_tx(tx: UnitOfWorkProtocol) -> tuple[bool, UUID | None]:
-            actor = _subject_profile_row(tx, metadata.household_id, actor_subject_id)
-            target = _subject_profile_row(tx, metadata.household_id, metadata.subject_id)
-            if actor is None or target is None:
-                return False, None
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            audiences, child_consent_subject_id = _memory_query_authorization(actor, target)
-            return metadata.audience in audiences, child_consent_subject_id
-
-        def recheck_and_read_in_tx(tx: UnitOfWorkProtocol) -> MemoryRecord | None:
-            current_time = self._clock.now()
-            now_text = utc_storage(current_time)
-            actor = _subject_profile_row(tx, metadata.household_id, actor_subject_id)
-            target = _subject_profile_row(tx, metadata.household_id, metadata.subject_id)
-            if actor is None or target is None:
-                return None
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            current_audiences, current_child_consent_subject_id = _memory_query_authorization(
-                actor,
-                target,
-            )
-            if current_child_consent_subject_id is not None and child_consent_subject_id is None:
-                return None
-            if current_child_consent_subject_id is not None and not _child_consent_matches_in_tx(
-                tx, target, child_consent, current_time
-            ):
-                return None
-            if metadata.audience not in current_audiences:
-                return None
-            row = tx.exec_driver_sql(
-                f"SELECT {_MEMORY_EXPORT_METADATA_COLUMNS} FROM memory_records "
-                "WHERE household_id=? AND subject_id=? AND memory_id=? AND version=? "
-                "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
-                (
-                    str(metadata.household_id),
-                    str(metadata.subject_id),
-                    str(metadata.memory_id),
-                    metadata.version,
-                    now_text,
-                ),
-            ).fetchone()
-            if row is None:
-                return None
-            current_metadata = _memory_export_metadata_from_row(
-                cast(_RowMappingSource, row)._mapping,
-            )
-            if not _memory_export_metadata_matches(current_metadata, metadata):
-                return None
-            valid_until_clause = (
-                "valid_until IS NULL" if metadata.valid_until is None else "valid_until=?"
-            )
-            valid_until_params: tuple[object, ...] = (
-                () if metadata.valid_until is None else (utc_storage(metadata.valid_until),)
-            )
-            body_row = tx.exec_driver_sql(
-                "SELECT content_json FROM memory_records "
-                "WHERE household_id=? AND subject_id=? AND memory_id=? AND version=? "
-                "AND kind=? AND audience=? AND sensitivity=? "
-                f"AND {valid_until_clause} "
-                "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
-                (
-                    str(metadata.household_id),
-                    str(metadata.subject_id),
-                    str(metadata.memory_id),
-                    metadata.version,
-                    metadata.kind.value,
-                    metadata.audience.value,
-                    metadata.sensitivity.value,
-                    *valid_until_params,
-                    now_text,
-                ),
-            ).fetchone()
-            if body_row is None:
-                return None
-            body = cast(_RowMappingSource, body_row)._mapping
-            try:
-                return _memory_row_to_record(
-                    _memory_export_record_row(metadata, body["content_json"])
-                )
-            except ValueError:
-                return None
-
-        async with self._uow_factory() as uow:
-            may_read, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
-            await uow.rollback()
-        if not may_read:
-            return None
-        if child_consent_subject_id is not None:
-            try:
-                child_consent = await _require_child_memory_consent_detached(
-                    self._child_memory_consents,
-                    household_id=metadata.household_id,
-                    child_subject_id=child_consent_subject_id,
-                    now=now,
-                )
-            except PermissionError:
-                return None
-        async with self._uow_factory() as uow:
-            record = await uow.run_sync(recheck_and_read_in_tx)
-            await uow.rollback()
-        return record
-
-    async def authorize_record_body(
-        self,
-        record: MemoryRecord,
-        context: MemoryReadContext,
-    ) -> bool:
-        """Authorize body decryption for one already-selected memory record.
-
-        Export reads a single encrypted row before decrypting its body.  This
-        method reuses the same actor/target/audience/child-consent policy as
-        ``query`` and then rechecks that the exact record version is still live
-        before the caller is allowed to decrypt the previously fetched body.
-        """
-        if type(record) is not MemoryRecord or type(context) is not MemoryReadContext:
-            raise TypeError("memory record authorization requires exact contract values")
-        if record.household_id != context.household_id:
-            raise PermissionError("memory query authorization denied")
-        now = self._clock.now()
-        expected_metadata = _memory_export_metadata_from_record(record)
-        child_consent: ConsentReceipt | None = None
-
-        def authorize_in_tx(tx: UnitOfWorkProtocol) -> tuple[bool, UUID | None]:
-            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
-            target = _subject_profile_row(tx, record.household_id, record.subject_id)
-            if actor is None or target is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            _require_active_profile(target)
-            audiences, child_consent_subject_id = _memory_query_authorization(actor, target)
-            return record.audience in audiences, child_consent_subject_id
-
-        def recheck_in_tx(tx: UnitOfWorkProtocol) -> bool:
-            return _memory_export_record_current_in_tx(
-                tx, expected_metadata, context, child_consent, self._clock.now()
-            )
-
-        async with self._uow_factory() as uow:
-            may_read, child_consent_subject_id = await uow.run_sync(authorize_in_tx)
-            await uow.rollback()
-        if not may_read:
-            return False
-        if child_consent_subject_id is not None:
-            child_consent = await _require_child_memory_consent_detached(
-                self._child_memory_consents,
-                household_id=record.household_id,
-                child_subject_id=child_consent_subject_id,
-                now=now,
-            )
-        async with self._uow_factory() as uow:
-            may_read_after_recheck = await uow.run_sync(recheck_in_tx)
-            await uow.rollback()
-        return may_read_after_recheck
-
-    async def authorize_profile_export_records(
-        self,
-        records: tuple[MemoryRecord, ...],
-        context: MemoryReadContext,
-        *,
-        revalidate_profile: Callable[[UnitOfWorkProtocol], None],
-    ) -> tuple[MemoryRecord, ...]:
-        """Validate the whole selected set in one snapshot after detached policy work."""
-        if (
-            type(context) is not MemoryReadContext
-            or type(records) is not tuple
-            or len(records) > 64
-        ):
-            raise TypeError("memory profile export authorization requires bounded exact values")
-        if any(type(record) is not MemoryRecord for record in records):
-            raise TypeError("memory profile export authorization requires exact records")
-        if any(record.household_id != context.household_id for record in records):
-            raise PermissionError("memory query authorization denied")
-
-        def consent_subjects_in_tx(tx: UnitOfWorkProtocol) -> tuple[UUID | None, ...]:
-            actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
-            if actor is None:
-                raise PermissionError("memory query authorization denied")
-            _require_active_profile(actor)
-            subjects: list[UUID | None] = []
-            for record in records:
-                target = _subject_profile_row(tx, record.household_id, record.subject_id)
-                if target is None:
-                    raise PermissionError("memory query authorization denied")
-                _require_active_profile(target)
-                _, child_id = _memory_query_authorization(actor, target)
-                subjects.append(child_id)
-            return tuple(subjects)
-
-        async with self._uow_factory() as uow:
-            consent_subjects = await uow.run_sync(consent_subjects_in_tx)
-            await uow.rollback()
-        consents: list[ConsentReceipt | None] = []
-        for child_id in consent_subjects:
-            consent = None
-            if child_id is not None:
-                with suppress(PermissionError):
-                    consent = await _require_child_memory_consent_detached(
-                        self._child_memory_consents,
-                        household_id=context.household_id,
-                        child_subject_id=child_id,
-                        now=self._clock.now(),
-                    )
-            consents.append(consent)
-
-        def recheck_records_in_tx(tx: UnitOfWorkProtocol) -> tuple[MemoryRecord, ...]:
-            now = self._clock.now()
-            revalidate_profile(tx)
-            return tuple(
-                record
-                for record, consent in zip(records, consents, strict=True)
-                if _memory_export_record_current_in_tx(
-                    tx, _memory_export_metadata_from_record(record), context, consent, now
-                )
-            )
 
-        async with self._uow_factory() as uow:
-            current_records = await uow.run_sync(recheck_records_in_tx)
-            await uow.rollback()
-        return current_records
+def _proposal_admission_metadata(
+    tx: UnitOfWorkProtocol,
+    proposal_id: UUID,
+) -> dict[str, object] | None:
+    """Load only the pending proposal scope needed before child body admission."""
+    row = (
+        tx.exec_driver_sql(
+            "SELECT proposal_id,household_id,subject_id,proposal_version,status,expires_at,kind "
+            "FROM memory_proposals WHERE proposal_id=?",
+            (str(proposal_id),),
+        )
+        .mappings()
+        .first()
+    )
+    return None if row is None else dict(row)
 
 
 def _proposal_row(
     tx: UnitOfWorkProtocol,
     proposal_id: UUID,
 ) -> dict[str, object] | None:
     row = tx.exec_driver_sql(
         f"SELECT {_PROPOSAL_COLUMNS} FROM memory_proposals WHERE proposal_id=?",
         (str(proposal_id),),
     ).fetchone()
@@ -1036,207 +634,32 @@ def _require_current_stored_child_authority(
         exclude=ignored,
     ):
         raise PermissionError("child memory proposal authority changed")
 
 
 class _RowMappingSource(Protocol):
     @property
     def _mapping(self) -> Mapping[str, object]: ...
 
 
-def _memory_export_metadata_from_record(record: MemoryRecord) -> _MemoryExportRecordMetadata:
-    return _MemoryExportRecordMetadata(
-        memory_id=record.memory_id,
-        household_id=record.household_id,
-        subject_id=record.subject_id,
-        version=record.version,
-        kind=_memory_kind(record.content),
-        audience=record.audience,
-        sensitivity=record.sensitivity,
-        valid_until=record.valid_until,
-    )
-
-
-def _memory_export_metadata_from_row(
-    row: Mapping[str, object],
-) -> _MemoryExportRecordMetadata:
-    reason = "memory export metadata corrupt"
-    return _MemoryExportRecordMetadata(
-        memory_id=_uuid_field(row["memory_id"], reason),
-        household_id=_uuid_field(row["household_id"], reason),
-        subject_id=_uuid_field(row["subject_id"], reason),
-        version=_positive_int_field(row["version"], reason),
-        kind=_memory_kind_field(row["kind"], reason),
-        audience=_memory_audience_field(row["audience"], reason),
-        sensitivity=_sensitivity_field(row["sensitivity"], reason),
-        valid_until=_optional_utc_field(row["valid_until"], reason),
-    )
-
-
-def _memory_export_record_row(
-    metadata: _MemoryExportRecordMetadata,
-    content_json: object,
-) -> Mapping[str, object]:
-    return {
-        "memory_id": str(metadata.memory_id),
-        "household_id": str(metadata.household_id),
-        "subject_id": str(metadata.subject_id),
-        "version": metadata.version,
-        "kind": metadata.kind.value,
-        "audience": metadata.audience.value,
-        "sensitivity": metadata.sensitivity.value,
-        "content_json": content_json,
-        "valid_until": None if metadata.valid_until is None else utc_storage(metadata.valid_until),
-    }
-
-
-def _memory_export_metadata_matches(
-    current: _MemoryExportRecordMetadata,
-    expected: _MemoryExportRecordMetadata,
-) -> bool:
-    return (
-        current.memory_id == expected.memory_id
-        and current.household_id == expected.household_id
-        and current.subject_id == expected.subject_id
-        and current.version == expected.version
-        and current.kind == expected.kind
-        and current.audience == expected.audience
-        and current.sensitivity == expected.sensitivity
-        and current.valid_until == expected.valid_until
-    )
-
-
-def _memory_export_record_current_in_tx(
-    tx: UnitOfWorkProtocol,
-    metadata: _MemoryExportRecordMetadata,
-    context: MemoryReadContext,
-    child_consent: ConsentReceipt | None,
-    now: datetime,
-) -> bool:
-    actor = _subject_profile_row(tx, context.household_id, context.actor_subject_id)
-    target = _subject_profile_row(tx, metadata.household_id, metadata.subject_id)
-    if actor is None or target is None:
-        return False
-    _require_active_profile(actor)
-    _require_active_profile(target)
-    audiences, child_id = _memory_query_authorization(actor, target)
-    if metadata.audience not in audiences:
-        return False
-    if child_id is not None and not _child_consent_matches_in_tx(tx, target, child_consent, now):
-        return False
-    row = tx.exec_driver_sql(
-        f"SELECT {_MEMORY_EXPORT_METADATA_COLUMNS} FROM memory_records "
-        "WHERE household_id=? AND subject_id=? AND memory_id=? AND version=? "
-        "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
-        (
-            str(metadata.household_id),
-            str(metadata.subject_id),
-            str(metadata.memory_id),
-            metadata.version,
-            utc_storage(now),
-        ),
-    ).fetchone()
-    return row is not None and _memory_export_metadata_matches(
-        _memory_export_metadata_from_row(cast(_RowMappingSource, row)._mapping), metadata
-    )
-
-
-def _child_consent_matches_in_tx(
-    tx: UnitOfWorkProtocol,
-    target: Mapping[str, object],
-    receipt: ConsentReceipt | None,
-    now: datetime,
-) -> bool:
-    if (
-        receipt is None
-        or receipt.household_id != _uuid_field(target["household_id"], "memory subject corrupt")
-        or receipt.subject_id != _uuid_field(target["id"], "memory subject corrupt")
-        or receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
-        or not receipt.granted
-        or receipt.created_at > now
-        or (receipt.expires_at is not None and receipt.expires_at <= now)
-        or receipt.guardian_id
-        != _optional_uuid_field(target["guardian_id"], "memory guardian corrupt")
-        or receipt.actor_id != receipt.guardian_id
-        or receipt.guardian_generation
-        != _positive_int_field(target["guardian_generation"], "memory guardian corrupt")
-    ):
-        return False
-    # Retain and compare the verifier's evidence privately; none of these fields enter exports.
-    expected: dict[str, object] = {
-        "id": str(receipt.id),
-        "household_id": str(receipt.household_id),
-        "subject_id": str(receipt.subject_id),
-        "actor_id": str(receipt.actor_id),
-        "guardian_id": None if receipt.guardian_id is None else str(receipt.guardian_id),
-        "guardian_generation": receipt.guardian_generation,
-        "purpose": receipt.purpose.value,
-        "granted": 1,
-        "policy_version": receipt.policy_version,
-        "disclosure_version": receipt.disclosure_version,
-        "commitment_key_id": receipt.commitment_key_id,
-        "receipt_hmac": receipt.receipt_hmac,
-        "created_at": utc_storage(receipt.created_at),
-        "expires_at": None if receipt.expires_at is None else utc_storage(receipt.expires_at),
-    }
-    row = tx.exec_driver_sql(
-        f"SELECT {','.join(expected)} FROM consent_receipts "
-        "WHERE household_id=? AND subject_id=? AND purpose=? ORDER BY created_at DESC LIMIT 1",
-        (str(receipt.household_id), str(receipt.subject_id), receipt.purpose.value),
-    ).fetchone()
-    return row is not None and dict(cast(_RowMappingSource, row)._mapping) == expected
-
-
 def _positive_int_field(value: object, reason: str) -> int:
     if type(value) is bool:
         raise ValueError(reason)
     try:
         result = int(str(value))
     except ValueError:
         raise ValueError(reason) from None
     if result < 1:
         raise ValueError(reason)
     return result
 
 
-def _memory_kind_field(value: object, reason: str) -> MemoryKind:
-    try:
-        return MemoryKind(str(value))
-    except ValueError:
-        raise ValueError(reason) from None
-
-
-def _memory_audience_field(value: object, reason: str) -> MemoryAudience:
-    try:
-        return MemoryAudience(str(value))
-    except ValueError:
-        raise ValueError(reason) from None
-
-
-def _sensitivity_field(value: object, reason: str) -> Sensitivity:
-    try:
-        return Sensitivity(str(value))
-    except ValueError:
-        raise ValueError(reason) from None
-
-
-def _optional_utc_field(value: object, reason: str) -> datetime | None:
-    if value is None:
-        return None
-    if type(value) is not str:
-        raise ValueError(reason)
-    try:
-        return parse_utc_storage(value)
-    except ValueError:
-        raise ValueError(reason) from None
-
-
 def _proposal_draft_from_row(row: Mapping[str, object]) -> MemoryProposalDraft:
     content: MemoryContent | None = (
         None if row["content_json"] is None else _memory_content_from_json(row["content_json"])
     )
     return MemoryProposalDraft(
         proposal_id=_uuid_field(row["proposal_id"], "memory proposal id corrupt"),
         schema_version="1.0",
         operation=cast(_ProposalOperation, str(row["operation"])),
         household_id=_uuid_field(row["household_id"], "memory proposal household id corrupt"),
         subject_id=_uuid_field(row["subject_id"], "memory proposal subject id corrupt"),
@@ -1441,118 +864,10 @@ def _delete_memory_from_approved_proposal(
             now_text,
             str(draft.subject_id),
             str(draft.proposal_id),
             now_text,
             str(draft.target_memory_id),
             draft.expected_version,
         ),
     )
     if updated.rowcount != 1:
         raise PermissionError("memory record authorization denied")
-
-
-def _subject_profile_row(
-    tx: UnitOfWorkProtocol,
-    household_id: UUID,
-    subject_id: UUID,
-) -> dict[str, object] | None:
-    row = tx.exec_driver_sql(
-        f"SELECT {_SUBJECT_PROFILE_COLUMNS} FROM subjects WHERE household_id=? AND id=?",
-        (str(household_id), str(subject_id)),
-    ).fetchone()
-    if row is None:
-        return None
-    return dict(cast(_RowMappingSource, row)._mapping)
-
-
-def _require_active_profile(row: Mapping[str, object]) -> None:
-    if int(str(row["active"])) != 1 or row["revoked_at"] is not None:
-        raise PermissionError("memory query authorization denied")
-
-
-async def _require_child_memory_consent(
-    verifier: ChildMemoryConsentVerifierPort | None,
-    *,
-    uow: IdentityUnitOfWork,
-    child_subject_id: UUID,
-    now: datetime,
-) -> None:
-    if verifier is None:
-        raise PermissionError("child durable memory consent required")
-    try:
-        await verifier.require_current_in_uow(
-            uow,
-            child_subject_id,
-            ConsentPurpose.CHILD_DURABLE_MEMORY,
-            now,
-        )
-    except Exception as error:
-        raise PermissionError("child durable memory consent required") from error
-
-
-async def _require_child_memory_consent_detached(
-    verifier: ChildMemoryConsentVerifierPort | None,
-    *,
-    household_id: UUID,
-    child_subject_id: UUID,
-    now: datetime,
-) -> ConsentReceipt:
-    if verifier is None:
-        raise PermissionError("child durable memory consent required")
-    try:
-        require_current_hmac_valid = getattr(verifier, "require_current_hmac_valid", None)
-        if callable(require_current_hmac_valid):
-            receipt = await require_current_hmac_valid(
-                household_id,
-                child_subject_id,
-                ConsentPurpose.CHILD_DURABLE_MEMORY,
-                now,
-            )
-        else:
-            require_current = getattr(verifier, "require_current", None)
-            if not callable(require_current):
-                raise PermissionError("child durable memory consent required")
-            receipt = await require_current(
-                child_subject_id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
-            )
-        if (
-            type(receipt) is not ConsentReceipt
-            or receipt.household_id != household_id
-            or receipt.subject_id != child_subject_id
-            or receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
-        ):
-            raise PermissionError("child durable memory consent required")
-        return receipt
-    except Exception as error:
-        raise PermissionError("child durable memory consent required") from error
-
-
-def _memory_query_authorization(
-    actor: Mapping[str, object],
-    target: Mapping[str, object],
-) -> tuple[tuple[MemoryAudience, ...], UUID | None]:
-    actor_id = _uuid_field(actor["id"], "memory query actor id corrupt")
-    target_id = _uuid_field(target["id"], "memory query target id corrupt")
-    actor_class = str(actor["profile_class"])
-    target_class = str(target["profile_class"])
-    target_is_child = target_class in _CHILD_PROFILE_CLASSES
-    actor_is_adult = actor_class in _ADULT_PROFILE_CLASSES
-    same_subject = actor_id == target_id
-    audiences: list[MemoryAudience] = []
-
-    if same_subject:
-        audiences.append(MemoryAudience.SUBJECT_PRIVATE)
-    if not target_is_child:
-        if same_subject or actor_is_adult:
-            audiences.append(MemoryAudience.HOUSEHOLD_ADULTS)
-        audiences.append(MemoryAudience.HOUSEHOLD_ALL)
-    elif same_subject:
-        audiences.append(MemoryAudience.HOUSEHOLD_ALL)
-    elif _is_exact_current_guardian(actor_id, target):
-        audiences.extend((MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL))
-
-    return tuple(dict.fromkeys(audiences)), target_id if target_is_child else None
-
-
-def _is_exact_current_guardian(actor_id: UUID, target: Mapping[str, object]) -> bool:
-    guardian_id = _optional_uuid_field(target["guardian_id"], "memory query guardian id corrupt")
-    return guardian_id == actor_id and int(str(target["guardian_generation"])) >= 1

## apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
index 2ad7ef5..3a08a2b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py
@@ -1,35 +1,183 @@
 from __future__ import annotations
 
+import base64
 import json
 from collections.abc import Mapping
+from dataclasses import dataclass
 from datetime import datetime
-from typing import Protocol, cast
+from typing import Literal, Protocol, cast
 from uuid import UUID
 
 from pydantic import TypeAdapter
-from tuntun_contracts.base import Commitment, Sensitivity
+from tuntun_contracts.actions import MemoryActionDraft, ValidatedActionProposal
+from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes
 from tuntun_contracts.memory import (
     ApprovedMemory,
     MemoryAudience,
     MemoryContent,
     MemoryKind,
     MemoryQuery,
     MemoryRecord,
 )
 from tuntun_contracts.policy import AssuranceLevel, AuthContext
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.services.actions.parameter_binding import (
+    ActionParameterBindingVerifier,
+    child_memory_decision_parameters,
+)
+from tuntun_core.services.data_lifecycle.retention import default_memory_lifecycle
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
 
 _CONTENT_ADAPTER: TypeAdapter[MemoryContent] = TypeAdapter(MemoryContent)
+
+
+@dataclass(frozen=True, slots=True)
+class _ChildMemoryWriteProof:
+    """Internal checked decision bound to the exact live transaction and content."""
+
+    transaction: UnitOfWorkProtocol
+    memory: ApprovedMemory
+    action: ValidatedActionProposal
+    auth: AuthContext
+    parameters: ActionParameterBindingVerifier
+
+
+def _require_child_write_proof(
+    tx: UnitOfWorkProtocol,
+    memory: ApprovedMemory,
+    proof: _ChildMemoryWriteProof | None,
+    now_text: str,
+    *,
+    operation: Literal["create", "replace"],
+    target_memory_id: UUID | None,
+    expected_version: int | None,
+) -> None:
+    child = tx.exec_driver_sql(
+        "SELECT profile_class FROM subjects WHERE household_id=? AND id=?",
+        (str(memory.household_id), str(memory.subject_id)),
+    ).fetchone()
+    historical = tx.exec_driver_sql(
+        "SELECT 1 FROM memory_record_child_authorities WHERE memory_id=? "
+        "UNION ALL SELECT 1 FROM memory_proposal_child_authorities WHERE proposal_id=? LIMIT 1",
+        (str(memory.memory_id), str(memory.approved_proposal_id)),
+    ).fetchone()
+    if child is not None and str(child[0]) not in {"k2", "n1"} and historical is None:
+        return
+    if (
+        type(proof) is not _ChildMemoryWriteProof
+        or child is None
+        or str(child[0]) not in {"k2", "n1"}
+        or proof.transaction is not tx
+        or proof.memory != memory
+        or proof.auth.binding != proof.action.binding
+        or proof.auth.assurance is not AssuranceLevel.PASSKEY_VERIFIED
+        or proof.auth.grant_id is None
+        or type(proof.parameters) is not ActionParameterBindingVerifier
+    ):
+        raise PermissionError("child memory mutation requires action-backed approval")
+    row = tx.exec_driver_sql(
+        "SELECT grants.consumed_at,grants.binding_json,actions.parameter_commitment_key_id,"
+        "actions.parameter_commitment_hmac FROM authentication_grants AS grants "
+        "JOIN action_proposals AS actions ON actions.id=? "
+        "JOIN memory_proposals AS proposals ON proposals.proposal_id=? "
+        "WHERE grants.id=? AND grants.subject_id=? AND grants.household_id=? "
+        "AND grants.assurance='passkey_verified' AND grants.assurance_source='passkey' "
+        "AND actions.status='pending' AND actions.subject_id=grants.subject_id "
+        "AND actions.resource_id=proposals.proposal_id "
+        "AND actions.household_id=grants.household_id "
+        "AND actions.required_assurance='passkey_verified' "
+        "AND proposals.status='pending' AND proposals.subject_id=?",
+        (
+            str(proof.action.binding.proposal_id),
+            str(memory.approved_proposal_id),
+            str(proof.auth.grant_id),
+            str(proof.auth.subject_id),
+            str(memory.household_id),
+            str(memory.subject_id),
+        ),
+    ).fetchone()
+    if row is None or row[0] != utc_storage(proof.auth.consumed_at):
+        raise PermissionError("child memory mutation requires action-backed approval")
+    binding = proof.action.binding
+    if (
+        row[1] != canonical_bytes(binding)
+        or row[2] != binding.parameter_commitment.key_id
+        or row[3] != base64.b64decode(binding.parameter_commitment.value_b64, validate=True)
+    ):
+        raise PermissionError("child memory write proof binding mismatch")
+    action = ValidatedActionProposal.model_validate(
+        proof.action.model_dump(mode="python"), strict=True
+    )
+    draft = action.draft
+    if type(draft) is not MemoryActionDraft or draft.child_decision_evidence is None:
+        raise PermissionError("child memory write proof decision required")
+    from .local_memory import _proposal_draft_from_row, _proposal_row
+
+    proposal_row = _proposal_row(tx, memory.approved_proposal_id)
+    if proposal_row is None:
+        raise PermissionError("child memory write proof proposal required")
+    proposal = _proposal_draft_from_row(proposal_row)
+    if (
+        proposal.operation != operation
+        or proposal.target_memory_id != target_memory_id
+        or proposal.expected_version != expected_version
+    ):
+        raise PermissionError("child memory write proof operation or target mismatch")
+    evidence = draft.child_decision_evidence
+    valid_until = None
+    if proposal.operation == "replace":
+        target = tx.exec_driver_sql(
+            "SELECT version,valid_until FROM memory_records "
+            "WHERE memory_id=? AND deleted_at IS NULL",
+            (str(memory.memory_id),),
+        ).fetchone()
+        if target is None or target[0] != proposal.expected_version:
+            raise PermissionError("child memory write proof target mismatch")
+        valid_until = None if target[1] is None else parse_utc_storage(str(target[1]))
+        if (
+            evidence.target_valid_until != valid_until
+            or proposal.target_memory_id != memory.memory_id
+        ):
+            raise PermissionError("child memory write proof target mismatch")
+    elif proposal.operation == "create" and memory.content.kind == "episodic":
+        valid_until = default_memory_lifecycle(
+            "episodic", created_at=parse_utc_storage(now_text)
+        ).expires_at
+    if (
+        draft.decision != "approve"
+        or draft.subject_id != memory.subject_id
+        or draft.proposal_id_ref != memory.approved_proposal_id
+        or evidence.result_memory_id != memory.memory_id
+        or memory.household_id != proposal.household_id
+        or memory.subject_id != proposal.subject_id
+        or memory.content != (draft.edited_content or proposal.content)
+        or memory.audience != proposal.audience
+        or memory.sensitivity != proposal.sensitivity
+        or memory.source_receipt_ids != proposal.source_receipt_ids
+        or memory.valid_until != valid_until
+    ):
+        raise PermissionError("child memory write proof content mismatch")
+    proof.parameters.require(
+        binding,
+        action_name=draft.action_name,
+        resource_type="memory",
+        resource_id=proposal.proposal_id,
+        actor_id=proof.auth.subject_id,
+        parameters=child_memory_decision_parameters(
+            draft=draft, memory_proposal=proposal, final_content=memory.content
+        ),
+    )
+
+
 _SENSITIVITY_ORDER = {
     Sensitivity.PUBLIC: 0,
     Sensitivity.HOUSEHOLD: 1,
     Sensitivity.PERSONAL: 2,
     Sensitivity.SENSITIVE: 3,
     Sensitivity.RESTRICTED: 4,
 }
 _ELEVATED_ASSURANCE = frozenset(
     {
         AssuranceLevel.CONFIRMED,
@@ -153,20 +301,28 @@ def _require_non_child_subject(
     row = tx.exec_driver_sql(
         "SELECT profile_class FROM subjects WHERE household_id=? AND id=? "
         "AND active=1 AND revoked_at IS NULL",
         (str(household_id), str(subject_id)),
     ).fetchone()
     if row is None or str(row[0]) in {"k2", "n1"}:
         raise PermissionError("child memory mutation requires action-backed approval")
 
 
 def _require_non_child_memory_target(tx: UnitOfWorkProtocol, memory_id: UUID) -> None:
+    if (
+        tx.exec_driver_sql(
+            "SELECT 1 FROM memory_record_child_authorities WHERE memory_id=? LIMIT 1",
+            (str(memory_id),),
+        ).fetchone()
+        is not None
+    ):
+        raise PermissionError("child memory mutation requires action-backed approval")
     row = tx.exec_driver_sql(
         "SELECT records.household_id,records.subject_id,subjects.profile_class "
         "FROM memory_records AS records JOIN subjects ON subjects.id=records.subject_id "
         "AND subjects.household_id=records.household_id "
         "WHERE records.memory_id=? AND records.deleted_at IS NULL",
         (str(memory_id),),
     ).fetchone()
     if row is None:
         return
     if str(row[2]) in {"k2", "n1"}:
@@ -221,21 +377,31 @@ def _require_elevated_memory_auth(
         raise PermissionError("memory decision authorization denied")
     if parameter_commitment is not None and binding.parameter_commitment != parameter_commitment:
         raise PermissionError("memory decision authorization denied")
 
 
 def _insert_memory_record(
     tx: UnitOfWorkProtocol,
     memory: ApprovedMemory,
     *,
     now_text: str,
+    child_write_proof: _ChildMemoryWriteProof | None = None,
 ) -> MemoryRecord:
+    _require_child_write_proof(
+        tx,
+        memory,
+        child_write_proof,
+        now_text,
+        operation="create",
+        target_memory_id=None,
+        expected_version=None,
+    )
     kind = _memory_kind(memory.content)
     tx.exec_driver_sql(
         "INSERT INTO memory_records "
         "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,"
         "content_json,approved_proposal_id,source_receipt_ids_json,valid_until,"
         "created_at,updated_at,deleted_at,deleted_by_subject_id,deleted_proposal_id) "
         "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
         (
             str(memory.memory_id),
             str(memory.household_id),
@@ -268,21 +434,38 @@ def _insert_memory_record(
 
 
 def _replace_memory_record(
     tx: UnitOfWorkProtocol,
     memory_id: UUID,
     expected_version: int,
     memory: ApprovedMemory,
     *,
     now_text: str,
     preserve_valid_until: bool = False,
+    child_write_proof: _ChildMemoryWriteProof | None = None,
 ) -> MemoryRecord:
+    if (
+        type(memory_id) is not UUID
+        or memory_id != memory.memory_id
+        or type(expected_version) is not int
+        or expected_version < 1
+    ):
+        raise PermissionError("memory replacement target or version mismatch")
+    _require_child_write_proof(
+        tx,
+        memory,
+        child_write_proof,
+        now_text,
+        operation="replace",
+        target_memory_id=memory_id,
+        expected_version=expected_version,
+    )
     row = _row_to_dict(
         tx.exec_driver_sql(
             "SELECT memory_id,household_id,subject_id,version,valid_until FROM memory_records "
             "WHERE memory_id=? AND deleted_at IS NULL",
             (str(memory_id),),
         ).fetchone()
     )
     if row is None:
         raise PermissionError("memory record authorization denied")
     if (
@@ -328,20 +511,21 @@ def _replace_memory_record(
 
 def _soft_delete_memory_record(
     tx: UnitOfWorkProtocol,
     memory_id: UUID,
     expected_version: int,
     *,
     auth: AuthContext,
     approved_proposal_id: UUID,
     now_text: str,
 ) -> None:
+    _require_non_child_memory_target(tx, memory_id)
     row = _row_to_dict(
         tx.exec_driver_sql(
             "SELECT household_id,subject_id,version FROM memory_records "
             "WHERE memory_id=? AND deleted_at IS NULL",
             (str(memory_id),),
         ).fetchone()
     )
     if row is None:
         raise PermissionError("memory record authorization denied")
     household_id = _uuid_field(row["household_id"], "memory household id corrupt")

## apps/core/src/tuntun_core/bootstrap/action_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/bootstrap/action_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/action_memory.py
index c4b8aea..4e2f8be 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/bootstrap/action_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/action_memory.py
@@ -16,36 +16,37 @@ from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.keychain.provider import SecretProvider
 from tuntun_core.adapters.sqlcipher.action_claim_repositories import (
     action_claim_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
 from tuntun_core.adapters.sqlcipher.action_repositories import (
     action_receipt_repository_facades,
     action_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.child_memory_decisions import SqlChildMemoryDecisionService
 from tuntun_core.adapters.sqlcipher.data_lifecycle import (
     SqlBackupRecipientRepository,
     SqlBackupRestoreSwitcher,
     SqlCipherBackupContentIndexer,
     SqlDatabaseMaintenance,
     SqlManagedBackupCatalog,
-    SqlMemoryBodyDecryptor,
-    SqlMemoryExportProjectionPolicy,
+    SqlMemoryExportProjector,
     SqlOneTimeActionResultStore,
     SqlProfileDataDestroyer,
     SqlProfileDeletionJobRepository,
     SqlProfileExportSource,
     SqlProfileSessionRevocations,
     action_result_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.local_memory import (
+    ChildMemoryConsentVerifierPort,
     LocalMemoryProposalService,
     LocalMemoryQueryService,
 )
 from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.bootstrap.local_presence import build_local_presence_service
 from tuntun_core.services.actions.claim_audit import ActionClaimAuditMapper
 from tuntun_core.services.actions.claims import (
     ActionExecutionClaimAuthenticator,
     ActionExecutionClaimAuthorityService,
@@ -60,26 +61,28 @@ from tuntun_core.services.actions.parameter_binding import (
 from tuntun_core.services.actions.policy_requests import ActionPolicyRequestFactory
 from tuntun_core.services.actions.proposals import (
     ActionProposalService,
     ActionProposalUnitOfWorkFactory,
     StagedActionProposal,
 )
 from tuntun_core.services.actions.provenance import (
     ActionProposalProvenance,
 )
 from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
+from tuntun_core.services.actions.providers.memory import MemoryLocalActionProvider
 from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort
 from tuntun_core.services.actions.receipt_audit import ActionReceiptAuditMapper
 from tuntun_core.services.actions.receipts import ActionReceiptAuthenticator, ActionReceiptValidator
 from tuntun_core.services.actions.source_receipts import AuditActionSourceReceiptService
 from tuntun_core.services.actions.validator import ActionValidator
 from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
+from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.local_presence import (
     LocalPresenceService,
     MacOSLocalConsoleInspector,
 )
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 from tuntun_core.services.data_lifecycle.backup import (
     BackupExternalActionProvider,
     BackupLifecycleActionCommandMapper,
     BackupLocalPresenceVerifier,
     BackupOperationsPort,
@@ -255,20 +258,21 @@ class ActionMemoryRuntime:
     action_receipts: ProductionActionReceiptFactory
     action_results: SqlOneTimeActionResultStore
     action_provenance: ActionProposalProvenance
     local_action_sources: AuditActionSourceReceiptService
     action_proposals: ActionProposalService
     action_parameter_commitments: PrivateCommitmentService
     action_policy_requests: ActionPolicyRequestFactory
     action_mutations: ActionMutationCoordinator
     memory_proposals: LocalMemoryProposalService
     memory_queries: LocalMemoryQueryService
+    child_memory_consents: ChildMemoryConsentVerifierPort
     provider_response_receipts: ProviderResponseReceiptService
     proposal_stager: AssistantProposalStager
 
 
 def install_lifecycle_external_action_provider(
     registry: ActionProviderRegistry,
     provider: LifecycleExternalActionProvider,
 ) -> LifecycleExternalActionProvider:
     if type(registry) is not ActionProviderRegistry:
         raise TypeError("lifecycle action provider registry must be exact")
@@ -462,25 +466,22 @@ def build_sqlcipher_lifecycle_external_action_provider(
         or type(action_results) is not SqlOneTimeActionResultStore
         or type(memory_queries) is not LocalMemoryQueryService
         or type(subject_revocations) is not SubjectAuthorityRevocationCascade
     ):
         raise TypeError("lifecycle provider production composition incomplete")
     binding_verifier = ActionBindingVerifier()
     parameter_verifier = ActionParameterBindingVerifier(
         keys.action_parameters.root_key,
         key_id=keys.action_parameters.key_id,
     )
-    memory_repository = SqlMemoryRepository(async_uow_factory, clock)
     memory_exports = MemoryExportService(
-        memories=memory_repository,
-        projection_policy=SqlMemoryExportProjectionPolicy(memory_queries),
-        decryptor=SqlMemoryBodyDecryptor(),
+        projector=SqlMemoryExportProjector(memory_queries),
         binding_verifier=binding_verifier,
         parameter_verifier=parameter_verifier,
         clock=clock,
     )
     if profile_export_writer is None:
         if secret_provider is None:
             raise TypeError("lifecycle provider profile export composition incomplete")
         profile_export_writer = ProfileExportTtbkWriter(
             keys=SecretProviderProfileExportKeyProvider(secret_provider),
             recipients=_NoProfileExportRecoveryRecipients(),
@@ -662,25 +663,40 @@ def build_sqlcipher_action_memory_runtime(
         mutation_scope=cast(Any, AtomicMutationScope(async_uow_factory)),
     )
     memory_repository = SqlMemoryRepository(async_uow_factory, clock)
     memory_proposals = LocalMemoryProposalService(
         async_uow_factory,
         memory_repository,
         clock,
         decision_parameter_verifier=parameter_verifier,
         child_memory_consents=identity_services.consents,
         child_authority_commitments=MemoryChildAuthorityCommitments(action_parameter_commitments),
+        child_decisions=SqlChildMemoryDecisionService(
+            authentication=cast(LocalAuthenticationService, identity_services.authentication),
+            proposals=action_proposals,
+            consents=identity_services.consents,
+            commitments=MemoryChildAuthorityCommitments(action_parameter_commitments),
+            parameters=parameter_verifier,
+            clock=clock,
+            audit=action_audit,
+            audit_commitments=audit_commitments,
+            pseudonyms=pseudonyms,
+        ),
+    )
+    action_provider_registry.register_local(
+        MemoryLocalActionProvider(memory_proposals, action_receipts)
     )
     memory_queries = LocalMemoryQueryService(
         async_uow_factory,
         clock,
         child_memory_consents=identity_services.consents,
+        child_authority_commitments=MemoryChildAuthorityCommitments(action_parameter_commitments),
     )
     proposal_stager = AssistantProposalStager(
         uow_factory=async_uow_factory,
         provider_receipts=cast(
             ProviderResponseReceiptVerifierPort,
             provider_response_receipts,
         ),
         mapper_factory=cast(
             AssistantProposalMapperFactoryPort,
             CurrentTurnProposalMapperFactory(
@@ -698,20 +714,21 @@ def build_sqlcipher_action_memory_runtime(
         action_receipts=action_receipts,
         action_results=action_results,
         action_provenance=action_provenance,
         local_action_sources=local_sources,
         action_proposals=action_proposals,
         action_parameter_commitments=action_parameter_commitments,
         action_policy_requests=action_policy_requests,
         action_mutations=action_mutations,
         memory_proposals=memory_proposals,
         memory_queries=memory_queries,
+        child_memory_consents=identity_services.consents,
         provider_response_receipts=provider_response_receipts,
         proposal_stager=proposal_stager,
     )
 
 
 def _require_utc_now(value: object) -> datetime:
     if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
         raise RuntimeError("action receipt clock invalid")
     if value.utcoffset() != timedelta(0):
         raise RuntimeError("action receipt clock invalid")

## tests/integration/memory/test_child_memory_decisions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/memory/test_child_memory_decisions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_decisions.py
index e69de29..3056561 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/memory/test_child_memory_decisions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_decisions.py
@@ -0,0 +1,1125 @@
+from __future__ import annotations
+
+from datetime import timedelta
+from uuid import uuid4
+
+import pytest
+from tuntun_contracts.actions import ChildMemoryDecisionEvidence, MemoryActionDraft
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.memory import ProposalContext
+from tuntun_contracts.policy import AssuranceLevel, AuthenticationRequest
+from tuntun_core.services.actions.parameter_binding import child_memory_decision_parameters
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.memory.test_child_memory_proposal_authority import (
+    _actual_mapped_draft,
+    _actual_provider_output,
+    _alter_draft,
+    _Harness,
+    _replace_consent_through_real_service,
+    child_runtime,
+)
+
+__all__ = ["child_runtime"]
+
+
+@pytest.mark.asyncio
+async def test_lower_writer_rejects_bare_approved_child_memory(child_runtime):
+    from tuntun_core.adapters.sqlcipher.memory_repository import _insert_memory_record
+
+    from tests.integration.memory.test_child_memory_proposal_authority import _approved_memory
+
+    async with child_runtime.factory() as uow:
+        with pytest.raises(PermissionError, match="action-backed"):
+            await uow.run_sync(
+                lambda tx: _insert_memory_record(
+                    tx,
+                    _approved_memory(child_runtime),
+                    now_text=utc_storage(child_runtime.clock.now()),
+                )
+            )
+        await uow.rollback()
+
+
+@pytest.mark.asyncio
+async def test_production_staged_child_claim_has_real_memory_decision_provider(
+    child_runtime: _Harness,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+    staged = await child_runtime.runtime.proposal_stager.stage(output, context)
+    assert len(staged.memory_proposal_ids) == 1
+    registration = child_runtime.runtime.action_provider_registry.get("memory.approve")
+    assert registration.effect_kind == "database_local"
+    assert registration.provider_name == "memory"
+
+
+async def _prepare(
+    harness,
+    *,
+    edited=None,
+    decision="approve",
+    proposal=None,
+    context=None,
+    actor_id=None,
+    without_evidence=False,
+):
+    actor_id = actor_id or harness.guardian_id
+    if proposal is None:
+        output, output_context = await _actual_provider_output(harness)
+        proposal, context = await _actual_mapped_draft(harness, output, output_context)
+        await harness.runtime.proposal_stager.stage(output, output_context)
+    else:
+        await harness.runtime.memory_proposals.stage(proposal, context)
+    with harness.engine.connect() as db:
+        captured = db.exec_driver_sql(
+            "SELECT commitment_json FROM memory_proposal_child_authorities WHERE proposal_id=?",
+            (str(proposal.proposal_id),),
+        ).scalar_one()
+    from tuntun_contracts.base import Commitment
+
+    result_id = None if decision == "reject" else proposal.target_memory_id or uuid4()
+    deadline = None
+    if proposal.target_memory_id:
+        from tuntun_core.services.storage_time import parse_utc_storage
+
+        with harness.engine.connect() as db:
+            deadline = db.exec_driver_sql(
+                "SELECT valid_until FROM memory_records WHERE memory_id=?",
+                (str(proposal.target_memory_id),),
+            ).scalar_one()
+        deadline = None if deadline is None else parse_utc_storage(deadline)
+    draft = MemoryActionDraft(
+        proposal_id=uuid4(),
+        schema_version="1.0",
+        resource_type="memory",
+        resource_id=proposal.proposal_id,
+        parameters_commitment=proposal.claim_commitment,
+        uncertainty_micros=0,
+        expires_at=harness.clock.now() + timedelta(seconds=120),
+        idempotency_key=uuid4(),
+        action_name="memory.reject"
+        if decision == "reject"
+        else "memory.edit_approve"
+        if edited
+        else "memory.approve",
+        subject_id=harness.child_id,
+        proposal_id_ref=proposal.proposal_id,
+        expected_version=1,
+        decision=decision,
+        edited_content=edited,
+        child_decision_evidence=ChildMemoryDecisionEvidence(
+            original_kind=proposal.content.kind,
+            subject_authority_generation=1,
+            guardian_id=harness.guardian_id,
+            guardian_generation=1,
+            child_consent_receipt_id=harness.current_consent_id,
+            proposal_authority_commitment=Commitment.model_validate_json(captured),
+            result_memory_id=result_id,
+            target_valid_until=deadline,
+        ),
+    )
+    params = child_memory_decision_parameters(
+        draft=draft,
+        memory_proposal=proposal,
+        final_content=None if decision == "reject" else edited or proposal.content,
+    )
+    commitment = harness.runtime.action_parameter_commitments.commit_private(
+        "action.parameters", canonical_mapping_bytes(params)
+    )
+    draft = MemoryActionDraft.model_validate(
+        {**draft.model_dump(mode="python"), "parameters_commitment": commitment}, strict=True
+    )
+    if without_evidence:
+        draft = draft.model_copy(update={"child_decision_evidence": None})
+    action_context = ProposalContext(
+        household_id=harness.household_id,
+        subject_id=actor_id,
+        actor_subject_id=actor_id,
+        session_id=harness.session_id,
+        turn_id=uuid4(),
+    )
+    with harness.engine.begin() as db:
+        device_id = uuid4()
+        db.exec_driver_sql(
+            "INSERT INTO devices (id,household_id,kind,certificate_fingerprint,signing_public_key,"
+            "signing_key_id,last_sequence,paired_at,revoked_at) VALUES(?,?,?,?,?,?,0,?,NULL)",
+            (
+                str(device_id),
+                str(harness.household_id),
+                "reachy-mini",
+                str(device_id),
+                b"p" * 32,
+                "test-signing-v1",
+                utc_storage(harness.clock.now()),
+            ),
+        )
+        db.exec_driver_sql(
+            "INSERT OR IGNORE INTO sessions (id,household_id,device_id,state,speaker_subject_id,"
+            "opened_at,last_activity_at,closed_at) VALUES(?,?,?,?,?,?,?,NULL)",
+            (
+                str(harness.session_id),
+                str(harness.household_id),
+                str(device_id),
+                "active",
+                str(harness.guardian_id),
+                utc_storage(harness.clock.now()),
+                utc_storage(harness.clock.now()),
+            ),
+        )
+    async with harness.factory() as uow:
+        source = await harness.runtime.local_action_sources.issue_in_uow(
+            uow, action_context, origin="local"
+        )
+        await uow.commit()
+    harness.runtime.action_provenance.attach_local(
+        draft, action_context, source_receipt_id=source, origin="local"
+    )
+    staged = await harness.runtime.action_proposals.stage(draft, action_context)
+    # Credential-boundary seeded grant only. This isolates the core writer; Task3
+    # supplies actual WebAuthn. Consumption, HMAC, binding and coordinator are real.
+    authentication = harness.runtime.action_mutations._authentication
+    challenge = await authentication.start(
+        AuthenticationRequest(
+            subject_id=actor_id,
+            binding=staged.validated.binding,
+            requested_assurance=AssuranceLevel.CONFIRMED,
+        )
+    )
+    grant_id = uuid4()
+    with harness.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE authentication_challenges SET state='verified',verified_at=? WHERE id=?",
+            (utc_storage(harness.clock.now()), str(challenge.challenge_id)),
+        )
+        db.exec_driver_sql(
+            "INSERT INTO authentication_grants (id,challenge_id,household_id,subject_id,"
+            "binding_json,binding_hmac_key_id,binding_hmac,assurance,assurance_source,"
+            "subject_authority_generation,issued_at,expires_at,consumed_at) "
+            "SELECT ?,id,household_id,subject_id,binding_json,binding_hmac_key_id,"
+            "binding_hmac,'passkey_verified','passkey',1,issued_at,expires_at,NULL "
+            "FROM authentication_challenges WHERE id=?",
+            (str(grant_id), str(challenge.challenge_id)),
+        )
+    return staged, grant_id, result_id, proposal
+
+
+@pytest.mark.asyncio
+async def test_real_coordinator_consumes_guardian_grant_and_writes_exact_record(child_runtime):
+    staged, grant_id, result_id, proposal = await _prepare(child_runtime)
+    receipt = await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant_id)
+    assert receipt.outcome == "executed"
+    assert staged.validated.required_assurance == "passkey_verified"
+    with child_runtime.engine.connect() as db:
+        assert (
+            db.exec_driver_sql(
+                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant_id),)
+            ).scalar_one()
+            is not None
+        )
+        assert (
+            db.exec_driver_sql(
+                "SELECT status FROM memory_proposals WHERE proposal_id=?",
+                (str(proposal.proposal_id),),
+            ).scalar_one()
+            == "approved"
+        )
+        assert db.exec_driver_sql("SELECT memory_id FROM memory_records").scalar_one() == str(
+            result_id
+        )
+        assert db.exec_driver_sql(
+            "SELECT action_proposal_id FROM memory_record_child_authorities"
+        ).scalar_one() == str(staged.proposal_id)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("substitution", ("content", "result", "binding", "parameters"))
+async def test_constructed_lower_proof_cannot_substitute_under_real_consumed_grant(
+    child_runtime,
+    substitution,
+):
+    from tuntun_contracts.memory import ApprovedMemory
+    from tuntun_core.adapters.sqlcipher.memory_repository import (
+        _ChildMemoryWriteProof,
+        _insert_memory_record,
+    )
+
+    staged, grant, result_id, original = await _prepare(child_runtime)
+    memory = ApprovedMemory(
+        memory_id=result_id,
+        household_id=original.household_id,
+        subject_id=original.subject_id,
+        content=original.content,
+        audience=original.audience,
+        sensitivity=original.sensitivity,
+        approved_proposal_id=original.proposal_id,
+        source_receipt_ids=original.source_receipt_ids,
+        valid_until=None,
+    )
+    action = staged.validated
+    if substitution == "content":
+        memory = memory.model_copy(update={"content": _contents(child_runtime)["preference"]})
+    elif substitution == "result":
+        memory = memory.model_copy(update={"memory_id": uuid4()})
+    async with child_runtime.factory() as uow:
+        auth = await child_runtime.runtime.action_mutations._authentication.consume_in_uow(
+            uow, grant, action.binding
+        )
+        if substitution == "binding":
+            changed = action.binding.model_copy(update={"turn_id": uuid4()})
+            action = action.model_copy(update={"binding": changed})
+            auth = auth.model_copy(update={"binding": changed})
+        elif substitution == "parameters":
+            commitment = child_runtime.runtime.action_parameter_commitments.commit_private(
+                "action.parameters", b"substituted parameters"
+            )
+            changed = action.binding.model_copy(update={"parameter_commitment": commitment})
+            changed_draft = action.draft.model_copy(update={"parameters_commitment": commitment})
+            action = action.model_copy(update={"binding": changed, "draft": changed_draft})
+            auth = auth.model_copy(update={"binding": changed})
+
+        def attempted_write(tx):
+            proof = _ChildMemoryWriteProof(
+                tx,
+                memory,
+                action,
+                auth,
+                child_runtime.runtime.memory_proposals._decision_parameter_verifier,
+            )
+            return _insert_memory_record(
+                tx, memory, now_text=utc_storage(child_runtime.clock.now()), child_write_proof=proof
+            )
+
+        with pytest.raises(PermissionError):
+            await uow.run_sync(attempted_write)
+        await uow.rollback()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "substitution", ("target", "create_as_replace", "replace_as_create", "version", "bool_version")
+)
+async def test_lower_helper_binds_actual_operation_target_and_version(child_runtime, substitution):
+    from tuntun_contracts.memory import ApprovedMemory
+    from tuntun_core.adapters.sqlcipher.memory_repository import (
+        _ChildMemoryWriteProof,
+        _insert_memory_record,
+        _replace_memory_record,
+    )
+
+    from tests.integration.memory.test_child_memory_proposal_authority import (
+        _approved_memory,
+        _insert_legacy_child_memory_fixture_sql,
+    )
+
+    target = _approved_memory(child_runtime)
+    other = _approved_memory(child_runtime)
+    _insert_legacy_child_memory_fixture_sql(child_runtime, target)
+    _insert_legacy_child_memory_fixture_sql(child_runtime, other)
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    if substitution != "create_as_replace":
+        draft = _alter_draft(
+            draft, operation="replace", target_memory_id=target.memory_id, expected_version=1
+        )
+    staged, grant, result_id, original = await _prepare(
+        child_runtime, proposal=draft, context=context
+    )
+    if substitution == "create_as_replace":
+        # A conflicting existing row must not turn an approved create into replace.
+        target = _approved_memory(child_runtime, memory_id=result_id)
+        _insert_legacy_child_memory_fixture_sql(child_runtime, target)
+    memory = ApprovedMemory(
+        memory_id=result_id,
+        household_id=original.household_id,
+        subject_id=original.subject_id,
+        content=original.content,
+        audience=original.audience,
+        sensitivity=original.sensitivity,
+        approved_proposal_id=original.proposal_id,
+        source_receipt_ids=original.source_receipt_ids,
+        valid_until=None,
+    )
+    actual_target = other.memory_id if substitution == "target" else target.memory_id
+    actual_version = (
+        True if substitution == "bool_version" else 2 if substitution == "version" else 1
+    )
+    with child_runtime.engine.connect() as db:
+        before = tuple(db.exec_driver_sql("SELECT * FROM memory_records ORDER BY memory_id"))
+    async with child_runtime.factory() as uow:
+        auth = await child_runtime.runtime.action_mutations._authentication.consume_in_uow(
+            uow, grant, staged.validated.binding
+        )
+
+        def attempt(tx):
+            proof = _ChildMemoryWriteProof(
+                tx,
+                memory,
+                staged.validated,
+                auth,
+                child_runtime.runtime.memory_proposals._decision_parameter_verifier,
+            )
+            if substitution == "replace_as_create":
+                return _insert_memory_record(
+                    tx,
+                    memory,
+                    now_text=utc_storage(child_runtime.clock.now()),
+                    child_write_proof=proof,
+                )
+            return _replace_memory_record(
+                tx,
+                actual_target,
+                actual_version,
+                memory,
+                now_text=utc_storage(child_runtime.clock.now()),
+                preserve_valid_until=True,
+                child_write_proof=proof,
+            )
+
+        with pytest.raises(PermissionError):
+            await uow.run_sync(attempt)
+        await uow.rollback()
+    with child_runtime.engine.connect() as db:
+        assert (
+            tuple(db.exec_driver_sql("SELECT * FROM memory_records ORDER BY memory_id")) == before
+        )
+        assert (
+            db.exec_driver_sql(
+                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
+            ).scalar_one()
+            is None
+        )
+
+
+def _contents(harness):
+    from tuntun_contracts.memory import (
+        EpisodicContent,
+        PolicyContent,
+        PreferenceContent,
+        ProceduralContent,
+        RelationalContent,
+        SemanticContent,
+    )
+
+    return {
+        "episodic": EpisodicContent(
+            kind="episodic",
+            event_summary="event",
+            occurred_at=harness.clock.now(),
+            participant_ids=(harness.child_id,),
+        ),
+        "semantic": SemanticContent(
+            kind="semantic", subject="child", predicate="enjoys", object="drawing"
+        ),
+        "preference": PreferenceContent(
+            category="voice", key="detail", value="short", strength_micros=900000
+        ),
+        "procedural": ProceduralContent(kind="procedural", name="bedtime", steps=("read",)),
+        "relational": RelationalContent(
+            kind="relational",
+            subject_id=harness.child_id,
+            relation="guardian",
+            object_subject_id=harness.guardian_id,
+        ),
+        "policy": PolicyContent(kind="policy", key="volume", value=3),
+    }
+
+
+def _make_current_owner(harness):
+    with harness.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE subjects SET profile_class='owner' WHERE id=?", (str(harness.guardian_id),)
+        )
+        db.exec_driver_sql(
+            "INSERT INTO current_owner_authority "
+            "(household_id,subject_id,owner_generation,changed_at) VALUES(?,?,1,?)",
+            (str(harness.household_id), str(harness.guardian_id), utc_storage(harness.clock.now())),
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "kind", ("episodic", "semantic", "preference", "procedural", "relational", "policy")
+)
+async def test_all_six_kinds_create_replace_with_immutable_history_and_final_claim(
+    child_runtime, kind
+):
+    from tuntun_core.adapters.sqlcipher.child_memory_decisions import child_memory_record_authority
+    from tuntun_core.services.memory.child_authority import (
+        AuthenticatedChildMemoryRecordAuthority,
+        MemoryChildAuthorityCommitments,
+    )
+
+    if kind in {"procedural", "relational", "policy"}:
+        _make_current_owner(child_runtime)
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    content = _contents(child_runtime)[kind]
+    draft = _alter_draft(draft, content=content)
+    staged, grant, result_id, proposal = await _prepare(
+        child_runtime, proposal=draft, context=context
+    )
+    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    with child_runtime.engine.connect() as db:
+        original = tuple(db.exec_driver_sql("SELECT * FROM memory_record_child_authorities").one())
+        deadline = db.exec_driver_sql("SELECT valid_until FROM memory_records").scalar_one()
+    if kind == "episodic":
+        assert deadline == utc_storage(child_runtime.clock.now() + timedelta(days=180))
+    else:
+        assert deadline is None
+    replaced = _alter_draft(
+        draft,
+        proposal_id=uuid4(),
+        idempotency_key=uuid4(),
+        operation="replace",
+        target_memory_id=result_id,
+        expected_version=1,
+    )
+    staged2, grant2, _, _ = await _prepare(child_runtime, proposal=replaced, context=context)
+    await child_runtime.runtime.action_mutations.execute(staged2.proposal_id, grant2)
+    with child_runtime.engine.connect() as db:
+        assert (
+            tuple(
+                db.exec_driver_sql(
+                    "SELECT * FROM memory_record_child_authorities WHERE memory_version=1"
+                ).one()
+            )
+            == original
+        )
+        assert (
+            db.exec_driver_sql("SELECT count(*) FROM memory_record_child_authorities").scalar_one()
+            == 2
+        )
+        assert db.exec_driver_sql("SELECT version,valid_until FROM memory_records").one() == (
+            2,
+            deadline,
+        )
+        assert (
+            db.exec_driver_sql(
+                "PRAGMA foreign_key_check(memory_record_child_authorities)"
+            ).fetchall()
+            == []
+        )
+    async with child_runtime.factory() as uow:
+        signed_json = await uow.run_sync(
+            lambda tx: child_memory_record_authority(tx, result_id, 2).model_dump_json()
+        )
+        await uow.rollback()
+    commitments = MemoryChildAuthorityCommitments(
+        child_runtime.runtime.action_parameter_commitments
+    )
+    signed = AuthenticatedChildMemoryRecordAuthority.model_validate_json(signed_json, strict=True)
+    unsigned = commitments.require_record(signed)
+    commitments.require_final_claim(content, unsigned)
+    with pytest.raises(PermissionError):
+        commitments.require_final_claim(
+            _contents(child_runtime)["preference"].model_copy(update={"value": "forged"}), unsigned
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("decision", ("edit", "reject"))
+@pytest.mark.parametrize("kind", ("preference", "policy"))
+async def test_edit_and_reject_exact_results(child_runtime, decision, kind):
+    import json
+
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    if kind == "policy":
+        _make_current_owner(child_runtime)
+        draft = _alter_draft(draft, content=_contents(child_runtime)[kind])
+    edit = _contents(child_runtime)[kind] if decision == "edit" else None
+    if kind == "policy" and edit is not None:
+        edit = edit.model_copy(update={"value": 4})
+    staged, grant, _, proposal = await _prepare(
+        child_runtime,
+        edited=edit,
+        decision="reject" if decision == "reject" else "approve",
+        proposal=draft,
+        context=context,
+    )
+    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    with child_runtime.engine.connect() as db:
+        if decision == "reject":
+            assert db.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
+            assert (
+                db.exec_driver_sql(
+                    "SELECT count(*) FROM memory_record_child_authorities"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                db.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one() == "rejected"
+            )
+        else:
+            assert (
+                db.exec_driver_sql(
+                    "SELECT decision_kind FROM memory_record_child_authorities"
+                ).scalar_one()
+                == "edit_approve"
+            )
+            assert json.loads(
+                db.exec_driver_sql("SELECT content_json FROM memory_records").scalar_one()
+            ) == edit.model_dump(mode="json")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "failure",
+    (
+        "pin",
+        "recovery",
+        "generation",
+        "guardian_generation",
+        "receipt",
+        "expired",
+        "proposal_hmac",
+        "proposal_kind",
+        "content",
+        "floor_downgrade",
+        "current_adult",
+        "wrong_grant_subject",
+    ),
+)
+async def test_changed_authority_denies_and_rolls_back_consumption(
+    child_runtime, failure, monkeypatch
+):
+    from sqlalchemy import event
+    from tuntun_core.adapters.sqlcipher.child_memory_decisions import SqlChildMemoryDecisionService
+
+    staged, grant, _, _ = await _prepare(child_runtime)
+    if failure == "receipt":
+        child_runtime.clock.current += timedelta(seconds=1)
+        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+    with child_runtime.engine.begin() as db:
+        if failure in {"pin", "recovery"}:
+            db.exec_driver_sql(
+                "UPDATE authentication_grants SET assurance=?,assurance_source=? WHERE id=?",
+                (f"{failure}_verified", failure, str(grant)),
+            )
+        elif failure == "generation":
+            db.exec_driver_sql(
+                "UPDATE subjects SET authority_generation=2 WHERE id=?",
+                (str(child_runtime.child_id),),
+            )
+        elif failure == "guardian_generation":
+            db.exec_driver_sql(
+                "UPDATE subjects SET guardian_generation=2 WHERE id=?",
+                (str(child_runtime.child_id),),
+            )
+        elif failure == "expired":
+            child_runtime.clock.current += timedelta(minutes=16)
+        elif failure == "proposal_hmac":
+            db.exec_driver_sql(
+                "UPDATE memory_proposal_child_authorities SET "
+                "commitment_json=replace(commitment_json,'HMAC-SHA-256','sha256')"
+            )
+        elif failure == "content":
+            db.exec_driver_sql(
+                "UPDATE memory_proposals SET content_json=replace(content_json,'brief','forged')"
+            )
+        elif failure == "proposal_kind":
+            db.exec_driver_sql("UPDATE memory_proposals SET kind='semantic'")
+        elif failure == "floor_downgrade":
+            db.exec_driver_sql("UPDATE action_proposals SET required_assurance='pin_verified'")
+        elif failure == "current_adult":
+            db.exec_driver_sql(
+                "UPDATE subjects SET profile_class='adult',guardian_id=NULL,"
+                "guardian_generation=0 WHERE id=?",
+                (str(child_runtime.child_id),),
+            )
+        elif failure == "wrong_grant_subject":
+            db.exec_driver_sql(
+                "UPDATE authentication_grants SET subject_id=? WHERE id=?",
+                (str(child_runtime.child_id), str(grant)),
+            )
+    writer_calls = []
+    consumed = []
+    pending_body_selects = []
+    original_decide = SqlChildMemoryDecisionService.decide_in_uow
+
+    async def observe_writer(self, *args, **kwargs):
+        writer_calls.append(True)
+        return await original_decide(self, *args, **kwargs)
+
+    def observe(connection, cursor, statement, parameters, context, executemany):
+        sql = statement.lower().strip()
+        if sql.startswith("update authentication_grants set consumed_at"):
+            consumed.append(sql)
+        if sql.startswith("select") and "from memory_proposals" in sql and "content_json" in sql:
+            pending_body_selects.append(sql)
+
+    monkeypatch.setattr(SqlChildMemoryDecisionService, "decide_in_uow", observe_writer)
+    event.listen(child_runtime.engine, "after_cursor_execute", observe)
+    try:
+        with pytest.raises((PermissionError, ValueError)):
+            await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    finally:
+        event.remove(child_runtime.engine, "after_cursor_execute", observe)
+    with child_runtime.engine.connect() as db:
+        assert (
+            db.exec_driver_sql(
+                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
+            ).scalar_one()
+            is None
+        )
+        assert db.exec_driver_sql("SELECT status FROM action_proposals").scalar_one() == "pending"
+        assert db.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one() == "pending"
+        assert db.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
+        assert (
+            db.exec_driver_sql("SELECT count(*) FROM memory_record_child_authorities").scalar_one()
+            == 0
+        )
+        assert db.exec_driver_sql("SELECT count(*) FROM action_receipts").scalar_one() == 0
+    if failure in {"generation", "guardian_generation", "current_adult"}:
+        assert writer_calls and consumed
+    if failure in {"generation", "guardian_generation", "receipt", "current_adult"}:
+        assert pending_body_selects == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("kind", "decision", "stored_kind"),
+    (
+        ("procedural", "approve", None),
+        ("procedural", "edit", None),
+        ("relational", "approve", None),
+        ("relational", "edit", None),
+        ("policy", "approve", None),
+        ("policy", "edit", None),
+        ("policy", "reject", None),
+        ("policy", "approve", "preference"),
+        ("policy", "edit", "preference"),
+        ("policy", "reject", "preference"),
+    ),
+)
+@pytest.mark.parametrize("guardian_class", ("adult", "owner"))
+async def test_owner_only_content_requires_actual_current_owner(
+    child_runtime, kind, decision, stored_kind, guardian_class, monkeypatch
+):
+    from sqlalchemy import event
+    from tuntun_core.adapters.sqlcipher.child_memory_decisions import SqlChildMemoryDecisionService
+
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    draft = _alter_draft(draft, content=_contents(child_runtime)[kind])
+    staged, grant, _, _ = await _prepare(
+        child_runtime,
+        proposal=draft,
+        context=context,
+        edited=(_contents(child_runtime)["preference"] if stored_kind else draft.content)
+        if decision == "edit"
+        else None,
+        decision="reject" if decision == "reject" else "approve",
+    )
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE subjects SET profile_class=? WHERE id=?",
+            (guardian_class, str(child_runtime.guardian_id)),
+        )
+        if stored_kind is not None:
+            db.exec_driver_sql("UPDATE memory_proposals SET kind=?", (stored_kind,))
+        before_audits = tuple(db.exec_driver_sql("SELECT * FROM audit_receipts ORDER BY id"))
+    writer_calls, consumed, pending_body_selects = [], [], []
+    original_decide = SqlChildMemoryDecisionService.decide_in_uow
+
+    async def observe_writer(self, *args, **kwargs):
+        writer_calls.append(True)
+        return await original_decide(self, *args, **kwargs)
+
+    def observe(connection, cursor, statement, parameters, context, executemany):
+        sql = statement.lower().strip()
+        if sql.startswith("update authentication_grants set consumed_at"):
+            consumed.append(sql)
+        if sql.startswith("select") and "from memory_proposals" in sql and "content_json" in sql:
+            pending_body_selects.append(sql)
+
+    monkeypatch.setattr(SqlChildMemoryDecisionService, "decide_in_uow", observe_writer)
+    event.listen(child_runtime.engine, "after_cursor_execute", observe)
+    denial = None
+    try:
+        try:
+            await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+        except PermissionError as error:
+            denial = error
+    finally:
+        event.remove(child_runtime.engine, "after_cursor_execute", observe)
+    assert writer_calls and consumed
+    assert pending_body_selects == []
+    expected_denial = (
+        "child memory proposal kind changed" if stored_kind else "current_owner_guardian_required"
+    )
+    assert denial is not None and str(denial) == expected_denial
+    with child_runtime.engine.connect() as db:
+        assert (
+            db.exec_driver_sql(
+                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
+            ).scalar_one()
+            is None
+        )
+        assert db.exec_driver_sql("SELECT status FROM action_proposals").scalar_one() == "pending"
+        assert db.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one() == "pending"
+        for table in ("memory_records", "memory_record_child_authorities", "action_receipts"):
+            assert db.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one() == 0
+        assert (
+            tuple(db.exec_driver_sql("SELECT * FROM audit_receipts ORDER BY id")) == before_audits
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("substitution", ("missing", "invalid", "different"))
+async def test_constructed_original_kind_evidence_denies_before_body(child_runtime, substitution):
+    from contextlib import nullcontext
+
+    from sqlalchemy import event
+    from tuntun_contracts.memory import DecideMemoryProposal
+
+    _make_current_owner(child_runtime)
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    draft = _alter_draft(draft, content=_contents(child_runtime)["policy"])
+    staged, grant, _, _ = await _prepare(child_runtime, proposal=draft, context=context)
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql("UPDATE memory_proposals SET kind='preference'")
+        before_audits = tuple(db.exec_driver_sql("SELECT * FROM audit_receipts ORDER BY id"))
+    original = staged.validated
+    evidence = original.draft.child_decision_evidence
+    fields = {name: getattr(evidence, name) for name in type(evidence).model_fields}
+    if substitution == "missing":
+        fields.pop("original_kind", None)
+    else:
+        fields["original_kind"] = "working" if substitution == "invalid" else "preference"
+    changed = original.model_copy(
+        update={
+            "draft": original.draft.model_copy(
+                update={
+                    "child_decision_evidence": ChildMemoryDecisionEvidence.model_construct(**fields)
+                }
+            )
+        }
+    )
+    pending_body_selects, consumed = [], []
+
+    def observe(connection, cursor, statement, parameters, context, executemany):
+        sql = statement.lower().strip()
+        if sql.startswith("update authentication_grants set consumed_at"):
+            consumed.append(sql)
+        if sql.startswith("select") and "from memory_proposals" in sql and "content_json" in sql:
+            pending_body_selects.append(sql)
+
+    event.listen(child_runtime.engine, "after_cursor_execute", observe)
+    try:
+        async with child_runtime.factory() as uow:
+            auth = await child_runtime.runtime.action_mutations._authentication.consume_in_uow(
+                uow, grant, original.binding
+            )
+            with (
+                pytest.warns(UserWarning, match="Pydantic serializer warnings")
+                if substitution in {"missing", "invalid"}
+                else nullcontext(),
+                pytest.raises((PermissionError, ValueError)),
+            ):
+                await child_runtime.runtime.memory_proposals.decide_in_uow(
+                    uow,
+                    DecideMemoryProposal(
+                        proposal_id=draft.proposal_id,
+                        decision="approve",
+                        edited_content=None,
+                        expected_version=1,
+                        decision_parameter_commitment=original.binding.parameter_commitment,
+                    ),
+                    auth,
+                    action=changed,
+                )
+            await uow.rollback()
+    finally:
+        event.remove(child_runtime.engine, "after_cursor_execute", observe)
+    assert consumed
+    assert pending_body_selects == []
+    with child_runtime.engine.connect() as db:
+        assert (
+            db.exec_driver_sql(
+                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
+            ).scalar_one()
+            is None
+        )
+        assert db.exec_driver_sql("SELECT status FROM action_proposals").scalar_one() == "pending"
+        assert db.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one() == "pending"
+        for table in ("memory_records", "memory_record_child_authorities", "action_receipts"):
+            assert db.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one() == 0
+        assert (
+            tuple(db.exec_driver_sql("SELECT * FROM audit_receipts ORDER BY id")) == before_audits
+        )
+
+
+@pytest.mark.asyncio
+async def test_fault_after_observed_consumption_rolls_back_every_write(child_runtime):
+    from sqlalchemy import event
+
+    staged, grant, _, _ = await _prepare(child_runtime)
+    observations = []
+
+    def inject(connection, cursor, statement, parameters, context, executemany):
+        sql = statement.lower()
+        if sql.startswith("update authentication_grants set consumed_at"):
+            observations.append("consumed")
+        if sql.startswith("insert into memory_record_child_authorities"):
+            assert observations == ["consumed"]
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
+                ).scalar_one()
+                is not None
+            )
+            observations.append("record")
+        if sql.startswith("insert into audit") and observations == ["consumed", "record"]:
+            raise RuntimeError("post-consumption audit fault")
+
+    event.listen(child_runtime.engine, "before_cursor_execute", inject)
+    try:
+        with pytest.raises(RuntimeError, match="post-consumption audit fault"):
+            await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    finally:
+        event.remove(child_runtime.engine, "before_cursor_execute", inject)
+    assert observations == ["consumed", "record"]
+    with child_runtime.engine.connect() as db:
+        assert (
+            db.exec_driver_sql(
+                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
+            ).scalar_one()
+            is None
+        )
+        assert db.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one() == "pending"
+        assert db.exec_driver_sql("SELECT status FROM action_proposals").scalar_one() == "pending"
+        for table in ("memory_records", "memory_record_child_authorities", "action_receipts"):
+            assert db.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one() == 0
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("deadline_offset", (None, -1, 60))
+async def test_replacement_preserves_exact_null_past_or_finite_deadline_without_old_body_read(
+    child_runtime,
+    deadline_offset,
+):
+    from sqlalchemy import event
+
+    from tests.integration.memory.test_child_memory_proposal_authority import (
+        _approved_memory,
+        _insert_legacy_child_memory_fixture_sql,
+    )
+
+    memory = _approved_memory(child_runtime)
+    _insert_legacy_child_memory_fixture_sql(child_runtime, memory)
+    deadline = (
+        None
+        if deadline_offset is None
+        else child_runtime.clock.now() + timedelta(days=deadline_offset)
+    )
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE memory_records SET valid_until=?",
+            (None if deadline is None else utc_storage(deadline),),
+        )
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    draft = _alter_draft(
+        draft, operation="replace", target_memory_id=memory.memory_id, expected_version=1
+    )
+    staged, grant, _, _ = await _prepare(child_runtime, proposal=draft, context=context)
+    selects = []
+
+    def observe(connection, cursor, statement, parameters, context, executemany):
+        sql = statement.lower()
+        if sql.startswith("select") and "from memory_records" in sql:
+            assert "content_json" not in sql
+            selects.append(sql)
+
+    event.listen(child_runtime.engine, "before_cursor_execute", observe)
+    try:
+        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    finally:
+        event.remove(child_runtime.engine, "before_cursor_execute", observe)
+    assert selects
+    with child_runtime.engine.connect() as db:
+        expected = None if deadline is None else utc_storage(deadline)
+        assert db.exec_driver_sql("SELECT valid_until FROM memory_records").scalar_one() == expected
+        assert (
+            db.exec_driver_sql(
+                "SELECT valid_until FROM memory_record_child_authorities"
+            ).scalar_one()
+            == expected
+        )
+
+
+@pytest.mark.asyncio
+async def test_explicit_household_all_uses_the_exact_approval_grant(child_runtime):
+    from tuntun_contracts.memory import MemoryAudience
+
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    draft = _alter_draft(draft, audience=MemoryAudience.HOUSEHOLD_ALL)
+    staged, grant, _, _ = await _prepare(child_runtime, proposal=draft, context=context)
+    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    with child_runtime.engine.connect() as db:
+        assert db.exec_driver_sql(
+            "SELECT approval_grant_id,child_safe_audience_approval_grant_id "
+            "FROM memory_record_child_authorities"
+        ).one() == (str(grant), str(grant))
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("race", ("version", "deadline", "target_subject", "target_deleted"))
+async def test_replacement_races_roll_back_the_real_grant(child_runtime, race):
+    from tests.integration.memory.test_child_memory_proposal_authority import (
+        _approved_memory,
+        _insert_legacy_child_memory_fixture_sql,
+    )
+
+    memory = _approved_memory(child_runtime)
+    _insert_legacy_child_memory_fixture_sql(child_runtime, memory)
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    draft = _alter_draft(
+        draft, operation="replace", target_memory_id=memory.memory_id, expected_version=1
+    )
+    staged, grant, _, _ = await _prepare(child_runtime, proposal=draft, context=context)
+    with child_runtime.engine.begin() as db:
+        if race == "version":
+            db.exec_driver_sql("UPDATE memory_records SET version=2")
+        elif race == "deadline":
+            db.exec_driver_sql(
+                "UPDATE memory_records SET valid_until=?", (utc_storage(child_runtime.clock.now()),)
+            )
+        elif race == "target_subject":
+            db.exec_driver_sql(
+                "UPDATE memory_records SET subject_id=?", (str(child_runtime.guardian_id),)
+            )
+        else:
+            db.exec_driver_sql(
+                "UPDATE memory_records SET deleted_at=?,deleted_by_subject_id=?,"
+                "deleted_proposal_id=?",
+                (
+                    utc_storage(child_runtime.clock.now()),
+                    str(child_runtime.guardian_id),
+                    str(draft.proposal_id),
+                ),
+            )
+        before = tuple(db.exec_driver_sql("SELECT * FROM memory_records").one())
+    with pytest.raises(PermissionError):
+        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    with child_runtime.engine.connect() as db:
+        assert tuple(db.exec_driver_sql("SELECT * FROM memory_records").one()) == before
+        assert (
+            db.exec_driver_sql(
+                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
+            ).scalar_one()
+            is None
+        )
+        assert (
+            db.exec_driver_sql("SELECT count(*) FROM memory_record_child_authorities").scalar_one()
+            == 0
+        )
+
+
+@pytest.mark.asyncio
+async def test_child_action_persistence_retry_and_row_only_downgrade(child_runtime):
+    staged, _, _, _ = await _prepare(child_runtime)
+    binding = staged.validated.binding
+    context = ProposalContext(
+        household_id=binding.household_id,
+        subject_id=binding.subject_id,
+        actor_subject_id=binding.subject_id,
+        session_id=binding.session_id,
+        turn_id=binding.turn_id,
+    )
+    child_runtime.runtime.action_provenance.attach_local(
+        staged.validated.draft,
+        context,
+        source_receipt_id=staged.provenance_receipt_id,
+        origin="local",
+    )
+    assert (
+        await child_runtime.runtime.action_proposals.stage(staged.validated.draft, context)
+        == staged
+    )
+    async with child_runtime.factory() as uow:
+        reloaded = await child_runtime.runtime.action_proposals.reload_validated_in_uow(
+            uow, staged.proposal_id
+        )
+        await uow.rollback()
+    assert reloaded == staged
+    assert reloaded.validated.required_assurance == "passkey_verified"
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql("UPDATE action_proposals SET required_assurance='pin_verified'")
+    async with child_runtime.factory() as uow:
+        with pytest.raises(PermissionError, match="action_proposal_projection_mismatch"):
+            await child_runtime.runtime.action_proposals.reload_validated_in_uow(
+                uow, staged.proposal_id
+            )
+        await uow.rollback()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("case", ("missing_evidence", "child_actor", "other_adult"))
+async def test_actual_child_requires_evidence_and_its_current_guardian(child_runtime, case):
+    actor_id = child_runtime.guardian_id
+    if case == "child_actor":
+        with pytest.raises(PermissionError, match="adult_local_auth_subject_required"):
+            await _prepare(child_runtime, actor_id=child_runtime.child_id)
+        with child_runtime.engine.connect() as db:
+            assert (
+                db.exec_driver_sql("SELECT count(*) FROM authentication_grants").scalar_one() == 0
+            )
+        return
+    elif case == "other_adult":
+        actor_id = uuid4()
+        with child_runtime.engine.begin() as db:
+            db.exec_driver_sql(
+                "INSERT INTO subjects SELECT ?,household_id,guardian_id,guardian_generation,"
+                "profile_class,encrypted_display_label,encrypted_persona_traits,"
+                "current_consent_receipt_ids,active,authority_generation,version,"
+                "next_reenrollment_reminder_at,created_at,updated_at,revoked_at "
+                "FROM subjects WHERE id=?",
+                (str(actor_id), str(child_runtime.guardian_id)),
+            )
+    staged, grant, _, _ = await _prepare(
+        child_runtime, actor_id=actor_id, without_evidence=case == "missing_evidence"
+    )
+    with pytest.raises(PermissionError):
+        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    with child_runtime.engine.connect() as db:
+        assert (
+            db.exec_driver_sql(
+                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
+            ).scalar_one()
+            is None
+        )
+        assert db.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
+
+
+@pytest.mark.asyncio
+async def test_create_result_collision_rolls_back_consumption(child_runtime):
+    from sqlalchemy.exc import IntegrityError
+
+    from tests.integration.memory.test_child_memory_proposal_authority import (
+        _approved_memory,
+        _insert_legacy_child_memory_fixture_sql,
+    )
+
+    staged, grant, result_id, _ = await _prepare(child_runtime)
+    _insert_legacy_child_memory_fixture_sql(
+        child_runtime, _approved_memory(child_runtime, memory_id=result_id)
+    )
+    with pytest.raises(IntegrityError):
+        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    with child_runtime.engine.connect() as db:
+        assert (
+            db.exec_driver_sql(
+                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
+            ).scalar_one()
+            is None
+        )
+        assert db.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 1
+        assert (
+            db.exec_driver_sql("SELECT count(*) FROM memory_record_child_authorities").scalar_one()
+            == 0
+        )

## tests/unit/memory/test_child_authority.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/memory/test_child_authority.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/memory/test_child_authority.py
index 9c25689..5dc0bd7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/memory/test_child_authority.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/memory/test_child_authority.py
@@ -13,31 +13,146 @@ from tuntun_contracts.memory import (
     MemoryProposalDraft,
     PreferenceContent,
     ProposalContext,
 )
 from tuntun_core.services.identity.runtime import (
     PrivateCommitmentService,
     Task1IdentityKeyMaterial,
 )
 from tuntun_core.services.memory.child_authority import (
     AuthenticatedChildMemoryProposalAuthority,
+    AuthenticatedChildMemoryRecordAuthority,
     ChildMemoryProposalAuthority,
+    ChildMemoryRecordAuthority,
     MemoryChildAuthorityCommitments,
 )
 
 PURPOSE = "memory.child.proposal.authority.v1"
 ROOT = bytes(range(1, 33))
 OTHER_ROOT = bytes(range(33, 65))
 KEY_ID = "child-memory-authority-test-v1"
 NOW = datetime(2026, 9, 20, 8, 15, 30, 123456, tzinfo=UTC)
 
 
+def _record_authority() -> ChildMemoryRecordAuthority:
+    return ChildMemoryRecordAuthority(
+        memory_id=_uuid(20),
+        memory_version=1,
+        household_id=_uuid(2),
+        subject_id=_uuid(3),
+        child_profile_class="k2",
+        subject_authority_generation=5,
+        guardian_id=_uuid(10),
+        guardian_generation=6,
+        child_consent_receipt_id=_uuid(11),
+        kind="preference",
+        audience="guardian_child",
+        sensitivity=Sensitivity.PERSONAL,
+        proposal_id=_uuid(1),
+        proposal_version=2,
+        proposal_authority_commitment=_claim_commitment(),
+        action_proposal_id=_uuid(21),
+        approval_grant_id=_uuid(22),
+        child_safe_audience_approval_grant_id=None,
+        decision_kind="approve",
+        decision_policy_version="phase1-v1",
+        approved_at=NOW,
+        valid_until=None,
+        source_receipt_ids=(_uuid(8), _uuid(9)),
+        final_claim_commitment=_claim_commitment(),
+    )
+
+
+def test_record_and_final_claim_are_deterministic_and_separate_from_capture() -> None:
+    service = MemoryChildAuthorityCommitments(_private_commitments())
+    unsigned = _record_authority()
+    content = _draft().content
+    final = service.commit_final_claim(content, unsigned)
+    unsigned = _updated(unsigned, {"final_claim_commitment": final})
+    record = service.commit_record(unsigned)
+    assert record == _private_commitments().commit_private(
+        "memory.child.record.authority.v1",
+        canonical_mapping_bytes(unsigned.model_dump(mode="json")),
+    )
+    assert record != final != unsigned.proposal_authority_commitment
+    signed = AuthenticatedChildMemoryRecordAuthority(
+        **unsigned.model_dump(mode="python"), commitment=record
+    )
+    assert service.require_record(signed) == unsigned
+    assert service.require_final_claim(content, unsigned) is None
+    with pytest.raises(PermissionError):
+        MemoryChildAuthorityCommitments(_private_commitments(root=OTHER_ROOT)).require_record(
+            signed
+        )
+    with pytest.raises(PermissionError):
+        MemoryChildAuthorityCommitments(
+            _private_commitments(key_id="another-authority-key-v1")
+        ).require_record(signed)
+
+
+@pytest.mark.parametrize(
+    "changes",
+    (
+        {"memory_id": UUID(int=50)},
+        {"memory_version": 2},
+        {"household_id": UUID(int=51)},
+        {"subject_id": UUID(int=52)},
+        {"subject_authority_generation": 6},
+        {"guardian_id": UUID(int=53)},
+        {"guardian_generation": 7},
+        {"child_consent_receipt_id": UUID(int=54)},
+        {"proposal_id": UUID(int=55)},
+        {"proposal_version": 3},
+        {"action_proposal_id": UUID(int=56)},
+        {"approval_grant_id": UUID(int=57)},
+        {"decision_kind": "edit_approve"},
+        {"decision_policy_version": "other-v1"},
+        {"approved_at": NOW + timedelta(seconds=1)},
+        {"valid_until": NOW},
+        {"source_receipt_ids": (UUID(int=9), UUID(int=8))},
+        {"sensitivity": Sensitivity.SENSITIVE},
+        {"child_profile_class": "n1"},
+    ),
+)
+def test_record_hmac_binds_metadata(changes) -> None:
+    service = MemoryChildAuthorityCommitments(_private_commitments())
+    unsigned = _record_authority()
+    signed = AuthenticatedChildMemoryRecordAuthority(
+        **unsigned.model_dump(mode="python"), commitment=service.commit_record(unsigned)
+    )
+    with pytest.raises(PermissionError):
+        service.require_record(_updated(signed, changes))
+
+
+@pytest.mark.parametrize(
+    "changes",
+    (
+        {"memory_id": UUID(int=50)},
+        {"memory_version": 2},
+        {"household_id": UUID(int=51)},
+        {"subject_id": UUID(int=52)},
+        {"valid_until": NOW},
+        {"source_receipt_ids": (UUID(int=9), UUID(int=8))},
+        {"sensitivity": Sensitivity.SENSITIVE},
+    ),
+)
+def test_final_claim_binds_version_scope_retention_and_ordered_sources(changes) -> None:
+    service = MemoryChildAuthorityCommitments(_private_commitments())
+    unsigned = _record_authority()
+    content = _draft().content
+    unsigned = _updated(
+        unsigned, {"final_claim_commitment": service.commit_final_claim(content, unsigned)}
+    )
+    with pytest.raises(PermissionError):
+        service.require_final_claim(content, _updated(unsigned, changes))
+
+
 def _uuid(value: int) -> UUID:
     return UUID(int=value)
 
 
 def _private_commitments(
     *,
     root: bytes = ROOT,
     key_id: str = KEY_ID,
 ) -> PrivateCommitmentService:
     return PrivateCommitmentService(Task1IdentityKeyMaterial(root, key_id))

## tests/contract/test_v1_fixtures.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/contract/test_v1_fixtures.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_v1_fixtures.py
index 5bdd970..ac03dfb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/contract/test_v1_fixtures.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_v1_fixtures.py
@@ -68,21 +68,21 @@ EXPECTED_GROUP_MODULES: Mapping[str, tuple[str, ...]] = {
         "reachy",
         "reachy_assistant_qualification",
         "reachy_operator",
         "reachy_time",
     ),
     "release_preflight": ("bootstrap_authorization", "host_approval", "preflight_runtime"),
     "search": ("search",),
     "speech": ("speech",),
 }
 EXPECTED_GROUP_COUNTS = {
-    "actions": 23,
+    "actions": 24,
     "audit": 2,
     "budget": 12,
     "events": 8,
     "identity": 5,
     "memory": 15,
     "policy": 10,
     "privacy": 1,
     "provider": 11,
     "reachy": 14,
     "release_preflight": 13,
@@ -296,41 +296,41 @@ def _independent_fixture_registry() -> dict[str, dict[str, type[ContractModel]]]
                     and value.__module__ == module.__name__
                     and not name.startswith("_")
                 ):
                     models[name] = value
         result[group] = dict(sorted(models.items()))
     result["events"]["Commitment"] = Commitment
     result["events"] = dict(sorted(result["events"].items()))
     return dict(sorted(result.items()))
 
 
-def test_fixture_registry_matches_the_independent_132_model_oracle() -> None:
+def test_fixture_registry_matches_the_independent_133_model_oracle() -> None:
     preview = FixtureFactory.preview()
     assert preview.uuid_json() == "00000000-0000-0000-0000-000000000001"
     assert preview.time_json() == "2026-08-27T00:00:00+00:00"
     expected = _independent_fixture_registry()
     expected_models = {model_type for models in expected.values() for model_type in models.values()}
     assert {name: len(models) for name, models in expected.items()} == EXPECTED_GROUP_COUNTS
-    assert len(expected_models) == 132
+    assert len(expected_models) == 133
     assert expected_models == set(registered_contract_models())
     assert fixture_registry() == expected
     assert set(BUILDERS) == expected_models
     assert set(expected["provider"]) >= {
         "QwenEndpointAuthorityV1",
         "QwenWorkspaceProbeReceiptV1",
     }
 
 
 def test_semantic_partition_matches_an_independent_exact_oracle() -> None:
     expected_semantic_models = _expected_semantic_models()
     assert len(expected_semantic_models) == 82
-    assert len(SCHEMA_ONLY_MODELS) == 50
+    assert len(SCHEMA_ONLY_MODELS) == 51
     assert set(semantic_specs()) == set(expected_semantic_models)
     assert set(REQUIRED_SEMANTIC_MODELS) == set(expected_semantic_models)
     assert not (set(REQUIRED_SEMANTIC_MODELS) & set(SCHEMA_ONLY_MODELS))
     assert set(REQUIRED_SEMANTIC_MODELS) | set(SCHEMA_ONLY_MODELS) == set(BUILDERS)
 
 
 def test_repaired_task5_correlations_are_explicit_and_valid() -> None:
     specs = semantic_specs()
     operator_state_type = _contract_model_by_name(
         "tuntun_contracts.reachy_operator.ReachyOperatorStateV1"

## scripts/contract_fixture_builders.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/scripts/contract_fixture_builders.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/scripts/contract_fixture_builders.py
index a9e81f2..a06a1f6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/scripts/contract_fixture_builders.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/scripts/contract_fixture_builders.py
@@ -602,20 +602,21 @@ def _memory_action_values(factory: FixtureFactory) -> dict[str, JSONValue]:
     return {
         **action_base(factory, "memory.propose", "memory", str(proposal.proposal_id)),
         "subject_id": subject_id,
         "proposal_id_ref": None,
         "memory_id": None,
         "expected_version": None,
         "decision": None,
         "edited_content": None,
         "memory_proposal": _model_json(proposal),
         "export_format": None,
+        "child_decision_evidence": None,
     }
 
 
 def _credential_values(factory: FixtureFactory) -> dict[str, JSONValue]:
     credential_id = factory.uuid_json()
     return {
         **action_base(
             factory,
             "credential.passkey.revoke",
             "credential",
@@ -1504,20 +1505,21 @@ def semantic_specs() -> dict[type[ContractModel], SemanticSpec]:
                     "resource_type",
                     "resource_id",
                     "subject_id",
                     "proposal_id_ref",
                     "memory_id",
                     "expected_version",
                     "decision",
                     "edited_content",
                     "memory_proposal",
                     "export_format",
+                    "child_decision_evidence",
                 }
             ),
             _memory_action_values,
         ),
         actions.ProfileActionDraft: SemanticSpec(
             frozenset(
                 {
                     "action_name",
                     "resource_type",
                     "resource_id",
@@ -2184,20 +2186,21 @@ SCHEMA_ONLY_MODELS: frozenset[type[ContractModel]] = frozenset(
         memory.WorkingContent,
         memory.SemanticContent,
         memory.PreferenceContent,
         memory.ProceduralContent,
         memory.RelationalContent,
         memory.PolicyContent,
         memory.ProposalContext,
         actions.ActionDraftBase,
         actions.ActionBinding,
         actions.ActionReceipt,
+        actions.ChildMemoryDecisionEvidence,
         policy.AuthenticationResponse,
         policy.CurrentOwnerAuthority,
         privacy.PrivacyActivation,
         provider.RouteAuthorization,
         provider.RouteAuthorizationRequest,
         provider.RouteConsumption,
         provider.ProviderResponseReceipt,
         provider.SanitizedProviderMessage,
         provider.SanitizedToolReference,
         provider.ProviderResponse,

## packages/contracts/schema/v1/contracts.schema.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/schema/v1/contracts.schema.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/schema/v1/contracts.schema.json
index 599201e..5db5843 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/schema/v1/contracts.schema.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/schema/v1/contracts.schema.json
@@ -553,20 +553,129 @@
         "resource_id",
         "parameters_commitment",
         "uncertainty_micros",
         "expires_at",
         "idempotency_key",
         "action_name"
       ],
       "title": "BackupActionDraft",
       "type": "object"
     },
+    "tuntun_contracts.actions.ChildMemoryDecisionEvidence": {
+      "$defs": {
+        "Commitment": {
+          "additionalProperties": false,
+          "properties": {
+            "algorithm": {
+              "const": "HMAC-SHA-256",
+              "title": "Algorithm",
+              "type": "string"
+            },
+            "key_id": {
+              "maxLength": 128,
+              "minLength": 8,
+              "pattern": "^[A-Za-z0-9_.:-]+$",
+              "title": "Key Id",
+              "type": "string"
+            },
+            "value_b64": {
+              "maxLength": 44,
+              "minLength": 44,
+              "pattern": "^[A-Za-z0-9+/]{43}=$",
+              "title": "Value B64",
+              "type": "string"
+            }
+          },
+          "required": [
+            "algorithm",
+            "key_id",
+            "value_b64"
+          ],
+          "title": "Commitment",
+          "type": "object"
+        }
+      },
+      "additionalProperties": false,
+      "properties": {
+        "original_kind": {
+          "enum": [
+            "episodic",
+            "semantic",
+            "preference",
+            "procedural",
+            "relational",
+            "policy"
+          ],
+          "title": "Original Kind",
+          "type": "string"
+        },
+        "subject_authority_generation": {
+          "minimum": 1,
+          "title": "Subject Authority Generation",
+          "type": "integer"
+        },
+        "guardian_id": {
+          "format": "uuid",
+          "title": "Guardian Id",
+          "type": "string"
+        },
+        "guardian_generation": {
+          "minimum": 1,
+          "title": "Guardian Generation",
+          "type": "integer"
+        },
+        "child_consent_receipt_id": {
+          "format": "uuid",
+          "title": "Child Consent Receipt Id",
+          "type": "string"
+        },
+        "proposal_authority_commitment": {
+          "$ref": "#/models/tuntun_contracts.actions.ChildMemoryDecisionEvidence/$defs/Commitment"
+        },
+        "result_memory_id": {
+          "anyOf": [
+            {
+              "format": "uuid",
+              "type": "string"
+            },
+            {
+              "type": "null"
+            }
+          ],
+          "title": "Result Memory Id"
+        },
+        "target_valid_until": {
+          "anyOf": [
+            {
+              "format": "date-time",
+              "type": "string"
+            },
+            {
+              "type": "null"
+            }
+          ],
+          "title": "Target Valid Until"
+        }
+      },
+      "required": [
+        "original_kind",
+        "subject_authority_generation",
+        "guardian_id",
+        "guardian_generation",
+        "child_consent_receipt_id",
+        "proposal_authority_commitment",
+        "result_memory_id",
+        "target_valid_until"
+      ],
+      "title": "ChildMemoryDecisionEvidence",
+      "type": "object"
+    },
     "tuntun_contracts.actions.ComponentStatusActionDraft": {
       "$defs": {
         "Commitment": {
           "additionalProperties": false,
           "properties": {
             "algorithm": {
               "const": "HMAC-SHA-256",
               "title": "Algorithm",
               "type": "string"
             },
@@ -1575,20 +1684,96 @@
         "metric",
         "observed_ms",
         "limit_ms",
         "release_notes_sha256"
       ],
       "title": "LatencyDeviationActionDraft",
       "type": "object"
     },
     "tuntun_contracts.actions.MemoryActionDraft": {
       "$defs": {
+        "ChildMemoryDecisionEvidence": {
+          "additionalProperties": false,
+          "properties": {
+            "original_kind": {
+              "enum": [
+                "episodic",
+                "semantic",
+                "preference",
+                "procedural",
+                "relational",
+                "policy"
+              ],
+              "title": "Original Kind",
+              "type": "string"
+            },
+            "subject_authority_generation": {
+              "minimum": 1,
+              "title": "Subject Authority Generation",
+              "type": "integer"
+            },
+            "guardian_id": {
+              "format": "uuid",
+              "title": "Guardian Id",
+              "type": "string"
+            },
+            "guardian_generation": {
+              "minimum": 1,
+              "title": "Guardian Generation",
+              "type": "integer"
+            },
+            "child_consent_receipt_id": {
+              "format": "uuid",
+              "title": "Child Consent Receipt Id",
+              "type": "string"
+            },
+            "proposal_authority_commitment": {
+              "$ref": "#/models/tuntun_contracts.actions.MemoryActionDraft/$defs/Commitment"
+            },
+            "result_memory_id": {
+              "anyOf": [
+                {
+                  "format": "uuid",
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "Result Memory Id"
+            },
+            "target_valid_until": {
+              "anyOf": [
+                {
+                  "format": "date-time",
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "Target Valid Until"
+            }
+          },
+          "required": [
+            "original_kind",
+            "subject_authority_generation",
+            "guardian_id",
+            "guardian_generation",
+            "child_consent_receipt_id",
+            "proposal_authority_commitment",
+            "result_memory_id",
+            "target_valid_until"
+          ],
+          "title": "ChildMemoryDecisionEvidence",
+          "type": "object"
+        },
         "Commitment": {
           "additionalProperties": false,
           "properties": {
             "algorithm": {
               "const": "HMAC-SHA-256",
               "title": "Algorithm",
               "type": "string"
             },
             "key_id": {
               "maxLength": 128,
@@ -2273,20 +2458,31 @@
             {
               "const": "json",
               "type": "string"
             },
             {
               "type": "null"
             }
           ],
           "default": null,
           "title": "Export Format"
+        },
+        "child_decision_evidence": {
+          "anyOf": [
+            {
+              "$ref": "#/models/tuntun_contracts.actions.MemoryActionDraft/$defs/ChildMemoryDecisionEvidence"
+            },
+            {
+              "type": "null"
+            }
+          ],
+          "default": null
         }
       },
       "required": [
         "proposal_id",
         "schema_version",
         "resource_type",
         "resource_id",
         "parameters_commitment",
         "uncertainty_micros",
         "expires_at",
@@ -4110,20 +4306,96 @@
             "resource_id",
             "parameters_commitment",
             "uncertainty_micros",
             "expires_at",
             "idempotency_key",
             "action_name"
           ],
           "title": "BackupActionDraft",
           "type": "object"
         },
+        "ChildMemoryDecisionEvidence": {
+          "additionalProperties": false,
+          "properties": {
+            "original_kind": {
+              "enum": [
+                "episodic",
+                "semantic",
+                "preference",
+                "procedural",
+                "relational",
+                "policy"
+              ],
+              "title": "Original Kind",
+              "type": "string"
+            },
+            "subject_authority_generation": {
+              "minimum": 1,
+              "title": "Subject Authority Generation",
+              "type": "integer"
+            },
+            "guardian_id": {
+              "format": "uuid",
+              "title": "Guardian Id",
+              "type": "string"
+            },
+            "guardian_generation": {
+              "minimum": 1,
+              "title": "Guardian Generation",
+              "type": "integer"
+            },
+            "child_consent_receipt_id": {
+              "format": "uuid",
+              "title": "Child Consent Receipt Id",
+              "type": "string"
+            },
+            "proposal_authority_commitment": {
+              "$ref": "#/models/tuntun_contracts.actions.ValidatedActionProposal/$defs/Commitment"
+            },
+            "result_memory_id": {
+              "anyOf": [
+                {
+                  "format": "uuid",
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "Result Memory Id"
+            },
+            "target_valid_until": {
+              "anyOf": [
+                {
+                  "format": "date-time",
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "Target Valid Until"
+            }
+          },
+          "required": [
+            "original_kind",
+            "subject_authority_generation",
+            "guardian_id",
+            "guardian_generation",
+            "child_consent_receipt_id",
+            "proposal_authority_commitment",
+            "result_memory_id",
+            "target_valid_until"
+          ],
+          "title": "ChildMemoryDecisionEvidence",
+          "type": "object"
+        },
         "Commitment": {
           "additionalProperties": false,
           "properties": {
             "algorithm": {
               "const": "HMAC-SHA-256",
               "title": "Algorithm",
               "type": "string"
             },
             "key_id": {
               "maxLength": 128,
@@ -5159,20 +5431,31 @@
                 {
                   "const": "json",
                   "type": "string"
                 },
                 {
                   "type": "null"
                 }
               ],
               "default": null,
               "title": "Export Format"
+            },
+            "child_decision_evidence": {
+              "anyOf": [
+                {
+                  "$ref": "#/models/tuntun_contracts.actions.ValidatedActionProposal/$defs/ChildMemoryDecisionEvidence"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "default": null
             }
           },
           "required": [
             "proposal_id",
             "schema_version",
             "resource_type",
             "resource_id",
             "parameters_commitment",
             "uncertainty_micros",
             "expires_at",
@@ -14407,20 +14690,96 @@
             "resource_id",
             "parameters_commitment",
             "uncertainty_micros",
             "expires_at",
             "idempotency_key",
             "action_name"
           ],
           "title": "BackupActionDraft",
           "type": "object"
         },
+        "ChildMemoryDecisionEvidence": {
+          "additionalProperties": false,
+          "properties": {
+            "original_kind": {
+              "enum": [
+                "episodic",
+                "semantic",
+                "preference",
+                "procedural",
+                "relational",
+                "policy"
+              ],
+              "title": "Original Kind",
+              "type": "string"
+            },
+            "subject_authority_generation": {
+              "minimum": 1,
+              "title": "Subject Authority Generation",
+              "type": "integer"
+            },
+            "guardian_id": {
+              "format": "uuid",
+              "title": "Guardian Id",
+              "type": "string"
+            },
+            "guardian_generation": {
+              "minimum": 1,
+              "title": "Guardian Generation",
+              "type": "integer"
+            },
+            "child_consent_receipt_id": {
+              "format": "uuid",
+              "title": "Child Consent Receipt Id",
+              "type": "string"
+            },
+            "proposal_authority_commitment": {
+              "$ref": "#/models/tuntun_contracts.policy.PolicyRequest/$defs/Commitment"
+            },
+            "result_memory_id": {
+              "anyOf": [
+                {
+                  "format": "uuid",
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "Result Memory Id"
+            },
+            "target_valid_until": {
+              "anyOf": [
+                {
+                  "format": "date-time",
+                  "type": "string"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "title": "Target Valid Until"
+            }
+          },
+          "required": [
+            "original_kind",
+            "subject_authority_generation",
+            "guardian_id",
+            "guardian_generation",
+            "child_consent_receipt_id",
+            "proposal_authority_commitment",
+            "result_memory_id",
+            "target_valid_until"
+          ],
+          "title": "ChildMemoryDecisionEvidence",
+          "type": "object"
+        },
         "Commitment": {
           "additionalProperties": false,
           "properties": {
             "algorithm": {
               "const": "HMAC-SHA-256",
               "title": "Algorithm",
               "type": "string"
             },
             "key_id": {
               "maxLength": 128,
@@ -15456,20 +15815,31 @@
                 {
                   "const": "json",
                   "type": "string"
                 },
                 {
                   "type": "null"
                 }
               ],
               "default": null,
               "title": "Export Format"
+            },
+            "child_decision_evidence": {
+              "anyOf": [
+                {
+                  "$ref": "#/models/tuntun_contracts.policy.PolicyRequest/$defs/ChildMemoryDecisionEvidence"
+                },
+                {
+                  "type": "null"
+                }
+              ],
+              "default": null
             }
           },
           "required": [
             "proposal_id",
             "schema_version",
             "resource_type",
             "resource_id",
             "parameters_commitment",
             "uncertainty_micros",
             "expires_at",
@@ -17299,20 +17669,31 @@
               "$ref": "#/models/tuntun_contracts.policy.PolicyRequest/$defs/ReleaseP1R0ActionDraft"
             }
           ],
           "title": "Action"
         },
         "requested_risk": {
           "$ref": "#/models/tuntun_contracts.policy.PolicyRequest/$defs/RiskTier"
         },
         "assurance": {
           "$ref": "#/models/tuntun_contracts.policy.PolicyRequest/$defs/AssuranceLevel"
+        },
+        "proposal_required_assurance": {
+          "anyOf": [
+            {
+              "$ref": "#/models/tuntun_contracts.policy.PolicyRequest/$defs/AssuranceLevel"
+            },
+            {
+              "type": "null"
+            }
+          ],
+          "default": null
         }
       },
       "required": [
         "household_id",
         "subject_id",
         "action",
         "requested_risk",
         "assurance"
       ],
       "title": "PolicyRequest",

## packages/contracts/fixtures/v1/actions.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/actions.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/actions.json
index 04e19fe..350b9d3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/actions.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/actions.json
@@ -1,35 +1,36 @@
 {
   "canonical_examples": {
     "ActionBinding": "{\"action_name\":\"x\",\"household_id\":\"00000000-0000-0000-0000-000000000065\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000068\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-000000000066\",\"resource_id\":\"00000000-0000-0000-0000-000000000069\",\"resource_type\":\"x\",\"session_id\":\"00000000-0000-0000-0000-00000000006a\",\"subject_id\":\"00000000-0000-0000-0000-00000000006b\",\"turn_id\":\"00000000-0000-0000-0000-000000000067\"}",
     "ActionDraftBase": "{\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000006e\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-00000000006c\",\"resource_id\":\"00000000-0000-0000-0000-00000000006d\",\"resource_type\":\"fixture\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
     "ActionReceipt": "{\"action_name\":\"x\",\"household_id\":\"00000000-0000-0000-0000-000000000071\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000073\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"outcome\":\"executed\",\"proposal_id\":\"00000000-0000-0000-0000-000000000070\",\"reason_code\":\"x\",\"receipt_id\":\"00000000-0000-0000-0000-00000000006f\",\"resource_id\":\"00000000-0000-0000-0000-000000000072\",\"resource_scope\":\"x\"}",
     "AuditActionDraft": "{\"action_name\":\"audit.verify\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"from_ordinal\":1,\"idempotency_key\":\"00000000-0000-0000-0000-000000000077\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-000000000075\",\"resource_id\":\"00000000-0000-0000-0000-000000000074\",\"resource_type\":\"audit\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
     "BackupActionDraft": "{\"action_name\":\"backup.restore\",\"backup_id\":\"00000000-0000-0000-0000-000000000078\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000007b\",\"manifest_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-000000000079\",\"recipient_key_id\":null,\"resource_id\":\"00000000-0000-0000-0000-000000000078\",\"resource_type\":\"backup\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
-    "ComponentStatusActionDraft": "{\"action_name\":\"system.status\",\"component\":\"system\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000007f\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-00000000007d\",\"resource_id\":\"00000000-0000-0000-0000-00000000007c\",\"resource_type\":\"system\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
-    "ConsentActionDraft": "{\"action_name\":\"consent.grant\",\"disclosure_version\":\"x\",\"expected_latest_receipt_id\":null,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"guardian_generation\":null,\"idempotency_key\":\"00000000-0000-0000-0000-000000000083\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-000000000081\",\"purpose\":\"personalization\",\"resource_id\":\"00000000-0000-0000-0000-000000000080\",\"resource_type\":\"consent\",\"schema_version\":\"1.0\",\"subject_id\":\"00000000-0000-0000-0000-000000000080\",\"uncertainty_micros\":0}",
-    "CredentialActionDraft": "{\"action_name\":\"credential.passkey.revoke\",\"capability\":null,\"ceremony_id\":null,\"credential_id\":\"00000000-0000-0000-0000-000000000086\",\"expected_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000089\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-000000000087\",\"resource_id\":\"00000000-0000-0000-0000-000000000086\",\"resource_type\":\"credential\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
-    "DiagnosticActionDraft": "{\"action_name\":\"reachy.gesture_test\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000008d\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-00000000008b\",\"registered_asset_id\":\"fixture.asset\",\"resource_id\":\"00000000-0000-0000-0000-00000000008a\",\"resource_type\":\"reachy\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
-    "FamilyStageReviewActionDraft": "{\"action_name\":\"release.family_stage.review\",\"candidate_commit\":\"0000000000000000000000000000000000000000\",\"candidate_version\":\"x\",\"decision\":\"proceed\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000091\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-00000000008f\",\"resource_id\":\"00000000-0000-0000-0000-00000000008e\",\"resource_type\":\"family_stage\",\"reviewed_stage_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
-    "IdentityActionDraft": "{\"action_name\":\"identity.enroll\",\"enrollment_id\":null,\"expected_consent_receipt_id\":\"00000000-0000-0000-0000-000000000093\",\"expected_profile_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000096\",\"modality\":\"face\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-000000000094\",\"reenrollment_days\":180,\"resource_id\":\"00000000-0000-0000-0000-000000000092\",\"resource_type\":\"identity\",\"schema_version\":\"1.0\",\"subject_id\":\"00000000-0000-0000-0000-000000000092\",\"uncertainty_micros\":0}",
-    "LatencyDeviationActionDraft": "{\"action_name\":\"release.latency.accept\",\"candidate_commit\":\"0000000000000000000000000000000000000000\",\"candidate_version\":\"x\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000009b\",\"limit_ms\":1,\"metric\":\"first_audio_p95_ms\",\"observed_ms\":0,\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-000000000099\",\"release_notes_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"resource_id\":\"00000000-0000-0000-0000-000000000098\",\"resource_type\":\"soak_run\",\"run_id\":\"00000000-0000-0000-0000-000000000098\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
-    "MemoryActionDraft": "{\"action_name\":\"memory.propose\",\"decision\":null,\"edited_content\":null,\"expected_version\":null,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"export_format\":null,\"idempotency_key\":\"00000000-0000-0000-0000-0000000000aa\",\"memory_id\":null,\"memory_proposal\":{\"audience\":\"subject_private\",\"claim_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"confidence_micros\":0,\"content\":{\"category\":\"x\",\"key\":\"x\",\"kind\":\"preference\",\"strength_micros\":0,\"value\":\"x\"},\"expected_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-00000000009f\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000a3\",\"operation\":\"replace\",\"proposal_id\":\"00000000-0000-0000-0000-00000000009e\",\"reason\":\"x\",\"schema_version\":\"1.0\",\"sensitivity\":\"public\",\"session_id\":\"00000000-0000-0000-0000-0000000000a1\",\"source_receipt_ids\":[\"00000000-0000-0000-0000-0000000000a6\"],\"subject_id\":\"00000000-0000-0000-0000-00000000009d\",\"target_memory_id\":\"00000000-0000-0000-0000-0000000000a7\",\"turn_id\":\"00000000-0000-0000-0000-0000000000a2\"},\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000a8\",\"proposal_id_ref\":null,\"resource_id\":\"00000000-0000-0000-0000-00000000009e\",\"resource_type\":\"memory\",\"schema_version\":\"1.0\",\"subject_id\":\"00000000-0000-0000-0000-00000000009d\",\"uncertainty_micros\":0}",
-    "PrivacyReductionActionDraft": "{\"action_name\":\"privacy.off\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000af\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000ad\",\"resource_id\":\"00000000-0000-0000-0000-0000000000ac\",\"resource_type\":\"privacy\",\"schema_version\":\"1.0\",\"typed_confirmation\":\"TURN OFF PRIVACY\",\"uncertainty_micros\":0}",
-    "ProfileActionDraft": "{\"action_name\":\"profile.revoke\",\"clear_persona_traits\":false,\"display_label\":null,\"expected_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"guardian_generation\":null,\"guardian_id\":null,\"idempotency_key\":\"00000000-0000-0000-0000-0000000000b3\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"persona_traits\":null,\"profile_class\":null,\"proposal_id\":\"00000000-0000-0000-0000-0000000000b1\",\"resource_id\":\"00000000-0000-0000-0000-0000000000b0\",\"resource_type\":\"profile\",\"schema_version\":\"1.0\",\"subject_id\":\"00000000-0000-0000-0000-0000000000b0\",\"target_profile_class\":null,\"uncertainty_micros\":0}",
-    "ProviderActionDraft": "{\"access_mode\":null,\"action_name\":\"provider.review\",\"enabled\":null,\"expected_access_version\":null,\"expected_budget_version\":null,\"expected_provider_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"hard_limit_micros_sgd\":null,\"idempotency_key\":\"00000000-0000-0000-0000-0000000000b8\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000b6\",\"provider\":\"openai\",\"resource_id\":\"00000000-0000-0000-0000-0000000000b5\",\"resource_type\":\"provider\",\"review_record_id\":null,\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
-    "ReleaseP1R0ActionDraft": "{\"action_name\":\"release.p1r0\",\"candidate_commit\":\"0000000000000000000000000000000000000000\",\"candidate_version\":\"x\",\"evidence_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000bc\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000ba\",\"resource_id\":\"00000000-0000-0000-0000-0000000000b9\",\"resource_type\":\"release_candidate\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
-    "SafetyActionDraft": "{\"action_name\":\"privacy.on\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000c0\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000be\",\"reason_code\":\"fixture\",\"resource_id\":\"00000000-0000-0000-0000-0000000000bd\",\"resource_type\":\"privacy\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
-    "SearchActionDraft": "{\"action_name\":\"search.profile_mode.change\",\"activation_expires_at\":null,\"activation_issued_at\":null,\"expected_profile_version\":1,\"expected_web_consent_receipt_id\":null,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"feature_generation\":null,\"idempotency_key\":\"00000000-0000-0000-0000-0000000000c4\",\"max_duration_seconds\":null,\"max_passes\":null,\"max_sources\":null,\"mode\":\"no_web\",\"no_authenticated_sites\":null,\"no_files\":null,\"no_memory\":null,\"no_tools\":null,\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"pricing_version\":null,\"privacy_generation\":null,\"proposal_id\":\"00000000-0000-0000-0000-0000000000c2\",\"provider_review_version\":null,\"resource_id\":\"00000000-0000-0000-0000-0000000000c1\",\"resource_type\":\"search\",\"schema_version\":\"1.0\",\"subject_id\":\"00000000-0000-0000-0000-0000000000c1\",\"uncertainty_micros\":0}",
-    "SecurityFindingActionDraft": "{\"action_name\":\"security.finding.suppress\",\"candidate_commit\":\"0000000000000000000000000000000000000000\",\"candidate_version\":\"x\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"finding_code\":\"x\",\"finding_fingerprint\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"finding_id\":\"x\",\"finding_severity\":\"critical\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000c9\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000c7\",\"resource_id\":\"e050c145-38de-58c6-81ad-242e2c568730\",\"resource_type\":\"security_finding\",\"schema_version\":\"1.0\",\"security_policy_version\":\"1.0\",\"suppression_expires_at\":\"2026-08-28T00:00:00.000000Z\",\"suppression_issued_at\":\"2026-08-27T00:00:00.000000Z\",\"uncertainty_micros\":0}",
-    "TimerCreateActionDraft": "{\"action_name\":\"timer.create\",\"duration_seconds\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000cd\",\"label\":\"x\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000cb\",\"resource_id\":\"00000000-0000-0000-0000-0000000000ca\",\"resource_type\":\"timer\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
-    "TimerTargetActionDraft": "{\"action_name\":\"timer.cancel\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000d1\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000cf\",\"resource_id\":\"00000000-0000-0000-0000-0000000000ce\",\"resource_type\":\"timer\",\"schema_version\":\"1.0\",\"timer_id\":\"00000000-0000-0000-0000-0000000000ce\",\"uncertainty_micros\":0}",
-    "ValidatedActionProposal": "{\"binding\":{\"action_name\":\"timer.create\",\"household_id\":\"00000000-0000-0000-0000-0000000000d8\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000d6\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-0000000000d4\",\"resource_id\":\"00000000-0000-0000-0000-0000000000d3\",\"resource_type\":\"timer\",\"session_id\":\"00000000-0000-0000-0000-0000000000dd\",\"subject_id\":\"00000000-0000-0000-0000-0000000000d7\",\"turn_id\":\"00000000-0000-0000-0000-0000000000da\"},\"draft\":{\"action_name\":\"timer.create\",\"duration_seconds\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000d6\",\"label\":\"x\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000d4\",\"resource_id\":\"00000000-0000-0000-0000-0000000000d3\",\"resource_type\":\"timer\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0},\"required_assurance\":\"guest\",\"resource_scope\":\"x\"}"
+    "ChildMemoryDecisionEvidence": "{\"child_consent_receipt_id\":\"00000000-0000-0000-0000-00000000007d\",\"guardian_generation\":1,\"guardian_id\":\"00000000-0000-0000-0000-00000000007c\",\"original_kind\":\"episodic\",\"proposal_authority_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"result_memory_id\":\"00000000-0000-0000-0000-00000000007e\",\"subject_authority_generation\":1,\"target_valid_until\":\"2026-08-27T00:00:00.000000Z\"}",
+    "ComponentStatusActionDraft": "{\"action_name\":\"system.status\",\"component\":\"system\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000082\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-000000000080\",\"resource_id\":\"00000000-0000-0000-0000-00000000007f\",\"resource_type\":\"system\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
+    "ConsentActionDraft": "{\"action_name\":\"consent.grant\",\"disclosure_version\":\"x\",\"expected_latest_receipt_id\":null,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"guardian_generation\":null,\"idempotency_key\":\"00000000-0000-0000-0000-000000000086\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-000000000084\",\"purpose\":\"personalization\",\"resource_id\":\"00000000-0000-0000-0000-000000000083\",\"resource_type\":\"consent\",\"schema_version\":\"1.0\",\"subject_id\":\"00000000-0000-0000-0000-000000000083\",\"uncertainty_micros\":0}",
+    "CredentialActionDraft": "{\"action_name\":\"credential.passkey.revoke\",\"capability\":null,\"ceremony_id\":null,\"credential_id\":\"00000000-0000-0000-0000-000000000089\",\"expected_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000008c\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-00000000008a\",\"resource_id\":\"00000000-0000-0000-0000-000000000089\",\"resource_type\":\"credential\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
+    "DiagnosticActionDraft": "{\"action_name\":\"reachy.gesture_test\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000090\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-00000000008e\",\"registered_asset_id\":\"fixture.asset\",\"resource_id\":\"00000000-0000-0000-0000-00000000008d\",\"resource_type\":\"reachy\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
+    "FamilyStageReviewActionDraft": "{\"action_name\":\"release.family_stage.review\",\"candidate_commit\":\"0000000000000000000000000000000000000000\",\"candidate_version\":\"x\",\"decision\":\"proceed\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000094\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-000000000092\",\"resource_id\":\"00000000-0000-0000-0000-000000000091\",\"resource_type\":\"family_stage\",\"reviewed_stage_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
+    "IdentityActionDraft": "{\"action_name\":\"identity.enroll\",\"enrollment_id\":null,\"expected_consent_receipt_id\":\"00000000-0000-0000-0000-000000000096\",\"expected_profile_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000099\",\"modality\":\"face\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-000000000097\",\"reenrollment_days\":180,\"resource_id\":\"00000000-0000-0000-0000-000000000095\",\"resource_type\":\"identity\",\"schema_version\":\"1.0\",\"subject_id\":\"00000000-0000-0000-0000-000000000095\",\"uncertainty_micros\":0}",
+    "LatencyDeviationActionDraft": "{\"action_name\":\"release.latency.accept\",\"candidate_commit\":\"0000000000000000000000000000000000000000\",\"candidate_version\":\"x\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000009e\",\"limit_ms\":1,\"metric\":\"first_audio_p95_ms\",\"observed_ms\":0,\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-00000000009c\",\"release_notes_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"resource_id\":\"00000000-0000-0000-0000-00000000009b\",\"resource_type\":\"soak_run\",\"run_id\":\"00000000-0000-0000-0000-00000000009b\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
+    "MemoryActionDraft": "{\"action_name\":\"memory.propose\",\"child_decision_evidence\":null,\"decision\":null,\"edited_content\":null,\"expected_version\":null,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"export_format\":null,\"idempotency_key\":\"00000000-0000-0000-0000-0000000000ad\",\"memory_id\":null,\"memory_proposal\":{\"audience\":\"subject_private\",\"claim_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"confidence_micros\":0,\"content\":{\"category\":\"x\",\"key\":\"x\",\"kind\":\"preference\",\"strength_micros\":0,\"value\":\"x\"},\"expected_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-0000000000a2\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000a6\",\"operation\":\"replace\",\"proposal_id\":\"00000000-0000-0000-0000-0000000000a1\",\"reason\":\"x\",\"schema_version\":\"1.0\",\"sensitivity\":\"public\",\"session_id\":\"00000000-0000-0000-0000-0000000000a4\",\"source_receipt_ids\":[\"00000000-0000-0000-0000-0000000000a9\"],\"subject_id\":\"00000000-0000-0000-0000-0000000000a0\",\"target_memory_id\":\"00000000-0000-0000-0000-0000000000aa\",\"turn_id\":\"00000000-0000-0000-0000-0000000000a5\"},\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000ab\",\"proposal_id_ref\":null,\"resource_id\":\"00000000-0000-0000-0000-0000000000a1\",\"resource_type\":\"memory\",\"schema_version\":\"1.0\",\"subject_id\":\"00000000-0000-0000-0000-0000000000a0\",\"uncertainty_micros\":0}",
+    "PrivacyReductionActionDraft": "{\"action_name\":\"privacy.off\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000b2\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000b0\",\"resource_id\":\"00000000-0000-0000-0000-0000000000af\",\"resource_type\":\"privacy\",\"schema_version\":\"1.0\",\"typed_confirmation\":\"TURN OFF PRIVACY\",\"uncertainty_micros\":0}",
+    "ProfileActionDraft": "{\"action_name\":\"profile.revoke\",\"clear_persona_traits\":false,\"display_label\":null,\"expected_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"guardian_generation\":null,\"guardian_id\":null,\"idempotency_key\":\"00000000-0000-0000-0000-0000000000b6\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"persona_traits\":null,\"profile_class\":null,\"proposal_id\":\"00000000-0000-0000-0000-0000000000b4\",\"resource_id\":\"00000000-0000-0000-0000-0000000000b3\",\"resource_type\":\"profile\",\"schema_version\":\"1.0\",\"subject_id\":\"00000000-0000-0000-0000-0000000000b3\",\"target_profile_class\":null,\"uncertainty_micros\":0}",
+    "ProviderActionDraft": "{\"access_mode\":null,\"action_name\":\"provider.review\",\"enabled\":null,\"expected_access_version\":null,\"expected_budget_version\":null,\"expected_provider_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"hard_limit_micros_sgd\":null,\"idempotency_key\":\"00000000-0000-0000-0000-0000000000bb\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000b9\",\"provider\":\"openai\",\"resource_id\":\"00000000-0000-0000-0000-0000000000b8\",\"resource_type\":\"provider\",\"review_record_id\":null,\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
+    "ReleaseP1R0ActionDraft": "{\"action_name\":\"release.p1r0\",\"candidate_commit\":\"0000000000000000000000000000000000000000\",\"candidate_version\":\"x\",\"evidence_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000bf\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000bd\",\"resource_id\":\"00000000-0000-0000-0000-0000000000bc\",\"resource_type\":\"release_candidate\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
+    "SafetyActionDraft": "{\"action_name\":\"privacy.on\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000c3\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000c1\",\"reason_code\":\"fixture\",\"resource_id\":\"00000000-0000-0000-0000-0000000000c0\",\"resource_type\":\"privacy\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
+    "SearchActionDraft": "{\"action_name\":\"search.profile_mode.change\",\"activation_expires_at\":null,\"activation_issued_at\":null,\"expected_profile_version\":1,\"expected_web_consent_receipt_id\":null,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"feature_generation\":null,\"idempotency_key\":\"00000000-0000-0000-0000-0000000000c7\",\"max_duration_seconds\":null,\"max_passes\":null,\"max_sources\":null,\"mode\":\"no_web\",\"no_authenticated_sites\":null,\"no_files\":null,\"no_memory\":null,\"no_tools\":null,\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"pricing_version\":null,\"privacy_generation\":null,\"proposal_id\":\"00000000-0000-0000-0000-0000000000c5\",\"provider_review_version\":null,\"resource_id\":\"00000000-0000-0000-0000-0000000000c4\",\"resource_type\":\"search\",\"schema_version\":\"1.0\",\"subject_id\":\"00000000-0000-0000-0000-0000000000c4\",\"uncertainty_micros\":0}",
+    "SecurityFindingActionDraft": "{\"action_name\":\"security.finding.suppress\",\"candidate_commit\":\"0000000000000000000000000000000000000000\",\"candidate_version\":\"x\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"finding_code\":\"x\",\"finding_fingerprint\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"finding_id\":\"x\",\"finding_severity\":\"critical\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000cc\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000ca\",\"resource_id\":\"e050c145-38de-58c6-81ad-242e2c568730\",\"resource_type\":\"security_finding\",\"schema_version\":\"1.0\",\"security_policy_version\":\"1.0\",\"suppression_expires_at\":\"2026-08-28T00:00:00.000000Z\",\"suppression_issued_at\":\"2026-08-27T00:00:00.000000Z\",\"uncertainty_micros\":0}",
+    "TimerCreateActionDraft": "{\"action_name\":\"timer.create\",\"duration_seconds\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000d0\",\"label\":\"x\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000ce\",\"resource_id\":\"00000000-0000-0000-0000-0000000000cd\",\"resource_type\":\"timer\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0}",
+    "TimerTargetActionDraft": "{\"action_name\":\"timer.cancel\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000d4\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000d2\",\"resource_id\":\"00000000-0000-0000-0000-0000000000d1\",\"resource_type\":\"timer\",\"schema_version\":\"1.0\",\"timer_id\":\"00000000-0000-0000-0000-0000000000d1\",\"uncertainty_micros\":0}",
+    "ValidatedActionProposal": "{\"binding\":{\"action_name\":\"timer.create\",\"household_id\":\"00000000-0000-0000-0000-0000000000db\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000d9\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-0000000000d7\",\"resource_id\":\"00000000-0000-0000-0000-0000000000d6\",\"resource_type\":\"timer\",\"session_id\":\"00000000-0000-0000-0000-0000000000e0\",\"subject_id\":\"00000000-0000-0000-0000-0000000000da\",\"turn_id\":\"00000000-0000-0000-0000-0000000000dd\"},\"draft\":{\"action_name\":\"timer.create\",\"duration_seconds\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000000d9\",\"label\":\"x\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000000d7\",\"resource_id\":\"00000000-0000-0000-0000-0000000000d6\",\"resource_type\":\"timer\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0},\"required_assurance\":\"guest\",\"resource_scope\":\"x\"}"
   },
   "examples": {
     "ActionBinding": {
       "action_name": "x",
       "household_id": "00000000-0000-0000-0000-000000000065",
       "idempotency_key": "00000000-0000-0000-0000-000000000068",
       "parameter_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
@@ -95,429 +96,444 @@
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "proposal_id": "00000000-0000-0000-0000-000000000079",
       "recipient_key_id": null,
       "resource_id": "00000000-0000-0000-0000-000000000078",
       "resource_type": "backup",
       "schema_version": "1.0",
       "uncertainty_micros": 0
     },
+    "ChildMemoryDecisionEvidence": {
+      "child_consent_receipt_id": "00000000-0000-0000-0000-00000000007d",
+      "guardian_generation": 1,
+      "guardian_id": "00000000-0000-0000-0000-00000000007c",
+      "original_kind": "episodic",
+      "proposal_authority_commitment": {
+        "algorithm": "HMAC-SHA-256",
+        "key_id": "fixture-v1",
+        "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
+      },
+      "result_memory_id": "00000000-0000-0000-0000-00000000007e",
+      "subject_authority_generation": 1,
+      "target_valid_until": "2026-08-27T00:00:00Z"
+    },
     "ComponentStatusActionDraft": {
       "action_name": "system.status",
       "component": "system",
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-00000000007f",
+      "idempotency_key": "00000000-0000-0000-0000-000000000082",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-00000000007d",
-      "resource_id": "00000000-0000-0000-0000-00000000007c",
+      "proposal_id": "00000000-0000-0000-0000-000000000080",
+      "resource_id": "00000000-0000-0000-0000-00000000007f",
       "resource_type": "system",
       "schema_version": "1.0",
       "uncertainty_micros": 0
     },
     "ConsentActionDraft": {
       "action_name": "consent.grant",
       "disclosure_version": "x",
       "expected_latest_receipt_id": null,
       "expires_at": "2026-08-27T00:00:00Z",
       "guardian_generation": null,
-      "idempotency_key": "00000000-0000-0000-0000-000000000083",
+      "idempotency_key": "00000000-0000-0000-0000-000000000086",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "policy_version": "x",
-      "proposal_id": "00000000-0000-0000-0000-000000000081",
+      "proposal_id": "00000000-0000-0000-0000-000000000084",
       "purpose": "personalization",
-      "resource_id": "00000000-0000-0000-0000-000000000080",
+      "resource_id": "00000000-0000-0000-0000-000000000083",
       "resource_type": "consent",
       "schema_version": "1.0",
-      "subject_id": "00000000-0000-0000-0000-000000000080",
+      "subject_id": "00000000-0000-0000-0000-000000000083",
       "uncertainty_micros": 0
     },
     "CredentialActionDraft": {
       "action_name": "credential.passkey.revoke",
       "capability": null,
       "ceremony_id": null,
-      "credential_id": "00000000-0000-0000-0000-000000000086",
+      "credential_id": "00000000-0000-0000-0000-000000000089",
       "expected_version": 1,
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-000000000089",
+      "idempotency_key": "00000000-0000-0000-0000-00000000008c",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-000000000087",
-      "resource_id": "00000000-0000-0000-0000-000000000086",
+      "proposal_id": "00000000-0000-0000-0000-00000000008a",
+      "resource_id": "00000000-0000-0000-0000-000000000089",
       "resource_type": "credential",
       "schema_version": "1.0",
       "uncertainty_micros": 0
     },
     "DiagnosticActionDraft": {
       "action_name": "reachy.gesture_test",
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-00000000008d",
+      "idempotency_key": "00000000-0000-0000-0000-000000000090",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-00000000008b",
+      "proposal_id": "00000000-0000-0000-0000-00000000008e",
       "registered_asset_id": "fixture.asset",
-      "resource_id": "00000000-0000-0000-0000-00000000008a",
+      "resource_id": "00000000-0000-0000-0000-00000000008d",
       "resource_type": "reachy",
       "schema_version": "1.0",
       "uncertainty_micros": 0
     },
     "FamilyStageReviewActionDraft": {
       "action_name": "release.family_stage.review",
       "candidate_commit": "0000000000000000000000000000000000000000",
       "candidate_version": "x",
       "decision": "proceed",
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-000000000091",
+      "idempotency_key": "00000000-0000-0000-0000-000000000094",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-00000000008f",
-      "resource_id": "00000000-0000-0000-0000-00000000008e",
+      "proposal_id": "00000000-0000-0000-0000-000000000092",
+      "resource_id": "00000000-0000-0000-0000-000000000091",
       "resource_type": "family_stage",
       "reviewed_stage_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
       "schema_version": "1.0",
       "uncertainty_micros": 0
     },
     "IdentityActionDraft": {
       "action_name": "identity.enroll",
       "enrollment_id": null,
-      "expected_consent_receipt_id": "00000000-0000-0000-0000-000000000093",
+      "expected_consent_receipt_id": "00000000-0000-0000-0000-000000000096",
       "expected_profile_version": 1,
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-000000000096",
+      "idempotency_key": "00000000-0000-0000-0000-000000000099",
       "modality": "face",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-000000000094",
+      "proposal_id": "00000000-0000-0000-0000-000000000097",
       "reenrollment_days": 180,
-      "resource_id": "00000000-0000-0000-0000-000000000092",
+      "resource_id": "00000000-0000-0000-0000-000000000095",
       "resource_type": "identity",
       "schema_version": "1.0",
-      "subject_id": "00000000-0000-0000-0000-000000000092",
+      "subject_id": "00000000-0000-0000-0000-000000000095",
       "uncertainty_micros": 0
     },
     "LatencyDeviationActionDraft": {
       "action_name": "release.latency.accept",
       "candidate_commit": "0000000000000000000000000000000000000000",
       "candidate_version": "x",
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-00000000009b",
+      "idempotency_key": "00000000-0000-0000-0000-00000000009e",
       "limit_ms": 1,
       "metric": "first_audio_p95_ms",
       "observed_ms": 0,
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-000000000099",
+      "proposal_id": "00000000-0000-0000-0000-00000000009c",
       "release_notes_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
-      "resource_id": "00000000-0000-0000-0000-000000000098",
+      "resource_id": "00000000-0000-0000-0000-00000000009b",
       "resource_type": "soak_run",
-      "run_id": "00000000-0000-0000-0000-000000000098",
+      "run_id": "00000000-0000-0000-0000-00000000009b",
       "schema_version": "1.0",
       "uncertainty_micros": 0
     },
     "MemoryActionDraft": {
       "action_name": "memory.propose",
+      "child_decision_evidence": null,
       "decision": null,
       "edited_content": null,
       "expected_version": null,
       "expires_at": "2026-08-27T00:00:00Z",
       "export_format": null,
-      "idempotency_key": "00000000-0000-0000-0000-0000000000aa",
+      "idempotency_key": "00000000-0000-0000-0000-0000000000ad",
       "memory_id": null,
       "memory_proposal": {
         "audience": "subject_private",
         "claim_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
         "confidence_micros": 0,
         "content": {
           "category": "x",
           "key": "x",
           "kind": "preference",
           "strength_micros": 0,
           "value": "x"
         },
         "expected_version": 1,
         "expires_at": "2026-08-27T00:00:00Z",
-        "household_id": "00000000-0000-0000-0000-00000000009f",
-        "idempotency_key": "00000000-0000-0000-0000-0000000000a3",
+        "household_id": "00000000-0000-0000-0000-0000000000a2",
+        "idempotency_key": "00000000-0000-0000-0000-0000000000a6",
         "operation": "replace",
-        "proposal_id": "00000000-0000-0000-0000-00000000009e",
+        "proposal_id": "00000000-0000-0000-0000-0000000000a1",
         "reason": "x",
         "schema_version": "1.0",
         "sensitivity": "public",
-        "session_id": "00000000-0000-0000-0000-0000000000a1",
+        "session_id": "00000000-0000-0000-0000-0000000000a4",
         "source_receipt_ids": [
-          "00000000-0000-0000-0000-0000000000a6"
+          "00000000-0000-0000-0000-0000000000a9"
         ],
-        "subject_id": "00000000-0000-0000-0000-00000000009d",
-        "target_memory_id": "00000000-0000-0000-0000-0000000000a7",
-        "turn_id": "00000000-0000-0000-0000-0000000000a2"
+        "subject_id": "00000000-0000-0000-0000-0000000000a0",
+        "target_memory_id": "00000000-0000-0000-0000-0000000000aa",
+        "turn_id": "00000000-0000-0000-0000-0000000000a5"
       },
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-0000000000a8",
+      "proposal_id": "00000000-0000-0000-0000-0000000000ab",
       "proposal_id_ref": null,
-      "resource_id": "00000000-0000-0000-0000-00000000009e",
+      "resource_id": "00000000-0000-0000-0000-0000000000a1",
       "resource_type": "memory",
       "schema_version": "1.0",
-      "subject_id": "00000000-0000-0000-0000-00000000009d",
+      "subject_id": "00000000-0000-0000-0000-0000000000a0",
       "uncertainty_micros": 0
     },
     "PrivacyReductionActionDraft": {
       "action_name": "privacy.off",
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-0000000000af",
+      "idempotency_key": "00000000-0000-0000-0000-0000000000b2",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-0000000000ad",
-      "resource_id": "00000000-0000-0000-0000-0000000000ac",
+      "proposal_id": "00000000-0000-0000-0000-0000000000b0",
+      "resource_id": "00000000-0000-0000-0000-0000000000af",
       "resource_type": "privacy",
       "schema_version": "1.0",
       "typed_confirmation": "TURN OFF PRIVACY",
       "uncertainty_micros": 0
     },
     "ProfileActionDraft": {
       "action_name": "profile.revoke",
       "clear_persona_traits": false,
       "display_label": null,
       "expected_version": 1,
       "expires_at": "2026-08-27T00:00:00Z",
       "guardian_generation": null,
       "guardian_id": null,
-      "idempotency_key": "00000000-0000-0000-0000-0000000000b3",
+      "idempotency_key": "00000000-0000-0000-0000-0000000000b6",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "persona_traits": null,
       "profile_class": null,
-      "proposal_id": "00000000-0000-0000-0000-0000000000b1",
-      "resource_id": "00000000-0000-0000-0000-0000000000b0",
+      "proposal_id": "00000000-0000-0000-0000-0000000000b4",
+      "resource_id": "00000000-0000-0000-0000-0000000000b3",
       "resource_type": "profile",
       "schema_version": "1.0",
-      "subject_id": "00000000-0000-0000-0000-0000000000b0",
+      "subject_id": "00000000-0000-0000-0000-0000000000b3",
       "target_profile_class": null,
       "uncertainty_micros": 0
     },
     "ProviderActionDraft": {
       "access_mode": null,
       "action_name": "provider.review",
       "enabled": null,
       "expected_access_version": null,
       "expected_budget_version": null,
       "expected_provider_version": 1,
       "expires_at": "2026-08-27T00:00:00Z",
       "hard_limit_micros_sgd": null,
-      "idempotency_key": "00000000-0000-0000-0000-0000000000b8",
+      "idempotency_key": "00000000-0000-0000-0000-0000000000bb",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-0000000000b6",
+      "proposal_id": "00000000-0000-0000-0000-0000000000b9",
       "provider": "openai",
-      "resource_id": "00000000-0000-0000-0000-0000000000b5",
+      "resource_id": "00000000-0000-0000-0000-0000000000b8",
       "resource_type": "provider",
       "review_record_id": null,
       "schema_version": "1.0",
       "uncertainty_micros": 0
     },
     "ReleaseP1R0ActionDraft": {
       "action_name": "release.p1r0",
       "candidate_commit": "0000000000000000000000000000000000000000",
       "candidate_version": "x",
       "evidence_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-0000000000bc",
+      "idempotency_key": "00000000-0000-0000-0000-0000000000bf",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-0000000000ba",
-      "resource_id": "00000000-0000-0000-0000-0000000000b9",
+      "proposal_id": "00000000-0000-0000-0000-0000000000bd",
+      "resource_id": "00000000-0000-0000-0000-0000000000bc",
       "resource_type": "release_candidate",
       "schema_version": "1.0",
       "uncertainty_micros": 0
     },
     "SafetyActionDraft": {
       "action_name": "privacy.on",
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-0000000000c0",
+      "idempotency_key": "00000000-0000-0000-0000-0000000000c3",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-0000000000be",
+      "proposal_id": "00000000-0000-0000-0000-0000000000c1",
       "reason_code": "fixture",
-      "resource_id": "00000000-0000-0000-0000-0000000000bd",
+      "resource_id": "00000000-0000-0000-0000-0000000000c0",
       "resource_type": "privacy",
       "schema_version": "1.0",
       "uncertainty_micros": 0
     },
     "SearchActionDraft": {
       "action_name": "search.profile_mode.change",
       "activation_expires_at": null,
       "activation_issued_at": null,
       "expected_profile_version": 1,
       "expected_web_consent_receipt_id": null,
       "expires_at": "2026-08-27T00:00:00Z",
       "feature_generation": null,
-      "idempotency_key": "00000000-0000-0000-0000-0000000000c4",
+      "idempotency_key": "00000000-0000-0000-0000-0000000000c7",
       "max_duration_seconds": null,
       "max_passes": null,
       "max_sources": null,
       "mode": "no_web",
       "no_authenticated_sites": null,
       "no_files": null,
       "no_memory": null,
       "no_tools": null,
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "pricing_version": null,
       "privacy_generation": null,
-      "proposal_id": "00000000-0000-0000-0000-0000000000c2",
+      "proposal_id": "00000000-0000-0000-0000-0000000000c5",
       "provider_review_version": null,
-      "resource_id": "00000000-0000-0000-0000-0000000000c1",
+      "resource_id": "00000000-0000-0000-0000-0000000000c4",
       "resource_type": "search",
       "schema_version": "1.0",
-      "subject_id": "00000000-0000-0000-0000-0000000000c1",
+      "subject_id": "00000000-0000-0000-0000-0000000000c4",
       "uncertainty_micros": 0
     },
     "SecurityFindingActionDraft": {
       "action_name": "security.finding.suppress",
       "candidate_commit": "0000000000000000000000000000000000000000",
       "candidate_version": "x",
       "expires_at": "2026-08-27T00:00:00Z",
       "finding_code": "x",
       "finding_fingerprint": "0000000000000000000000000000000000000000000000000000000000000000",
       "finding_id": "x",
       "finding_severity": "critical",
-      "idempotency_key": "00000000-0000-0000-0000-0000000000c9",
+      "idempotency_key": "00000000-0000-0000-0000-0000000000cc",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-0000000000c7",
+      "proposal_id": "00000000-0000-0000-0000-0000000000ca",
       "resource_id": "e050c145-38de-58c6-81ad-242e2c568730",
       "resource_type": "security_finding",
       "schema_version": "1.0",
       "security_policy_version": "1.0",
       "suppression_expires_at": "2026-08-28T00:00:00Z",
       "suppression_issued_at": "2026-08-27T00:00:00Z",
       "uncertainty_micros": 0
     },
     "TimerCreateActionDraft": {
       "action_name": "timer.create",
       "duration_seconds": 1,
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-0000000000cd",
+      "idempotency_key": "00000000-0000-0000-0000-0000000000d0",
       "label": "x",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-0000000000cb",
-      "resource_id": "00000000-0000-0000-0000-0000000000ca",
+      "proposal_id": "00000000-0000-0000-0000-0000000000ce",
+      "resource_id": "00000000-0000-0000-0000-0000000000cd",
       "resource_type": "timer",
       "schema_version": "1.0",
       "uncertainty_micros": 0
     },
     "TimerTargetActionDraft": {
       "action_name": "timer.cancel",
       "expires_at": "2026-08-27T00:00:00Z",
-      "idempotency_key": "00000000-0000-0000-0000-0000000000d1",
+      "idempotency_key": "00000000-0000-0000-0000-0000000000d4",
       "parameters_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "proposal_id": "00000000-0000-0000-0000-0000000000cf",
-      "resource_id": "00000000-0000-0000-0000-0000000000ce",
+      "proposal_id": "00000000-0000-0000-0000-0000000000d2",
+      "resource_id": "00000000-0000-0000-0000-0000000000d1",
       "resource_type": "timer",
       "schema_version": "1.0",
-      "timer_id": "00000000-0000-0000-0000-0000000000ce",
+      "timer_id": "00000000-0000-0000-0000-0000000000d1",
       "uncertainty_micros": 0
     },
     "ValidatedActionProposal": {
       "binding": {
         "action_name": "timer.create",
-        "household_id": "00000000-0000-0000-0000-0000000000d8",
-        "idempotency_key": "00000000-0000-0000-0000-0000000000d6",
+        "household_id": "00000000-0000-0000-0000-0000000000db",
+        "idempotency_key": "00000000-0000-0000-0000-0000000000d9",
         "parameter_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
         "policy_version": "x",
-        "proposal_id": "00000000-0000-0000-0000-0000000000d4",
-        "resource_id": "00000000-0000-0000-0000-0000000000d3",
+        "proposal_id": "00000000-0000-0000-0000-0000000000d7",
+        "resource_id": "00000000-0000-0000-0000-0000000000d6",
         "resource_type": "timer",
-        "session_id": "00000000-0000-0000-0000-0000000000dd",
-        "subject_id": "00000000-0000-0000-0000-0000000000d7",
-        "turn_id": "00000000-0000-0000-0000-0000000000da"
+        "session_id": "00000000-0000-0000-0000-0000000000e0",
+        "subject_id": "00000000-0000-0000-0000-0000000000da",
+        "turn_id": "00000000-0000-0000-0000-0000000000dd"
       },
       "draft": {
         "action_name": "timer.create",
         "duration_seconds": 1,
         "expires_at": "2026-08-27T00:00:00Z",
-        "idempotency_key": "00000000-0000-0000-0000-0000000000d6",
+        "idempotency_key": "00000000-0000-0000-0000-0000000000d9",
         "label": "x",
         "parameters_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
-        "proposal_id": "00000000-0000-0000-0000-0000000000d4",
-        "resource_id": "00000000-0000-0000-0000-0000000000d3",
+        "proposal_id": "00000000-0000-0000-0000-0000000000d7",
+        "resource_id": "00000000-0000-0000-0000-0000000000d6",
         "resource_type": "timer",
         "schema_version": "1.0",
         "uncertainty_micros": 0
       },
       "required_assurance": "guest",
       "resource_scope": "x"
     }
   },
   "schema_version": "1.0"
 }

## packages/contracts/fixtures/v1/audit.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/audit.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/audit.json
index 0a34e71..096f26f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/audit.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/audit.json
@@ -1,31 +1,31 @@
 {
   "canonical_examples": {
-    "AuditDraft": "{\"action_code\":\"x\",\"actor_pseudonym\":\"x\",\"correlation_id\":\"00000000-0000-0000-0000-0000000000eb\",\"event_id\":\"00000000-0000-0000-0000-0000000000ea\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"outcome\":\"x\",\"payload_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"reason_code\":\"x\"}",
-    "AuditReceipt": "{\"hmac_b64\":\"x\",\"hmac_key_id\":\"x\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"ordinal\":1,\"public_hash_hex\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"receipt_id\":\"00000000-0000-0000-0000-0000000000ec\"}"
+    "AuditDraft": "{\"action_code\":\"x\",\"actor_pseudonym\":\"x\",\"correlation_id\":\"00000000-0000-0000-0000-0000000000ee\",\"event_id\":\"00000000-0000-0000-0000-0000000000ed\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"outcome\":\"x\",\"payload_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"reason_code\":\"x\"}",
+    "AuditReceipt": "{\"hmac_b64\":\"x\",\"hmac_key_id\":\"x\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"ordinal\":1,\"public_hash_hex\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"receipt_id\":\"00000000-0000-0000-0000-0000000000ef\"}"
   },
   "examples": {
     "AuditDraft": {
       "action_code": "x",
       "actor_pseudonym": "x",
-      "correlation_id": "00000000-0000-0000-0000-0000000000eb",
-      "event_id": "00000000-0000-0000-0000-0000000000ea",
+      "correlation_id": "00000000-0000-0000-0000-0000000000ee",
+      "event_id": "00000000-0000-0000-0000-0000000000ed",
       "occurred_at": "2026-08-27T00:00:00Z",
       "outcome": "x",
       "payload_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "reason_code": "x"
     },
     "AuditReceipt": {
       "hmac_b64": "x",
       "hmac_key_id": "x",
       "occurred_at": "2026-08-27T00:00:00Z",
       "ordinal": 1,
       "public_hash_hex": "0000000000000000000000000000000000000000000000000000000000000000",
-      "receipt_id": "00000000-0000-0000-0000-0000000000ec"
+      "receipt_id": "00000000-0000-0000-0000-0000000000ef"
     }
   },
   "schema_version": "1.0"
 }

## packages/contracts/fixtures/v1/budget.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/budget.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/budget.json
index 8e88355..d5105e2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/budget.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/budget.json
@@ -1,124 +1,124 @@
 {
   "canonical_examples": {
     "BudgetAccountingContext": "{\"category\":\"llm\",\"missing_evidence_policy\":\"freeze_unknown_overage\",\"primary_accounting_basis\":\"provider_reported_exact\",\"usage_ceiling\":{\"category\":\"llm\",\"input_tokens\":1,\"output_tokens\":0}}",
-    "BudgetReconciliationRequest": "{\"proofs\":[],\"turn_id\":\"00000000-0000-0000-0000-0000000000ed\"}",
-    "BudgetReservation": "{\"amount_micros_sgd\":1,\"attempt_id\":\"00000000-0000-0000-0000-0000000000f0\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"outcome\":\"allow\",\"pricing_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"pricing_version\":\"fixture-pricing-v1\",\"request_id\":\"00000000-0000-0000-0000-0000000000ef\",\"reservation_id\":\"00000000-0000-0000-0000-0000000000ee\"}",
-    "BudgetReservationRequest": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000000f4\",\"category\":\"llm\",\"household_id\":\"00000000-0000-0000-0000-0000000000f1\",\"model\":\"x\",\"month_key\":\"2026-08\",\"provider\":\"openai\",\"request_id\":\"00000000-0000-0000-0000-0000000000f3\",\"turn_id\":\"00000000-0000-0000-0000-0000000000f2\",\"usage_ceiling\":{\"category\":\"llm\",\"input_tokens\":1,\"output_tokens\":0}}",
-    "BudgetSettlement": "{\"charged_micros_sgd\":0,\"cloud_egress_frozen\":false,\"conservative_estimate_used\":false,\"estimate_overrun\":false,\"reservation_id\":\"00000000-0000-0000-0000-0000000000f5\"}",
-    "BudgetSettlementRequest": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000000f7\",\"reservation_id\":\"00000000-0000-0000-0000-0000000000f6\"}",
+    "BudgetReconciliationRequest": "{\"proofs\":[],\"turn_id\":\"00000000-0000-0000-0000-0000000000f0\"}",
+    "BudgetReservation": "{\"amount_micros_sgd\":1,\"attempt_id\":\"00000000-0000-0000-0000-0000000000f3\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"outcome\":\"allow\",\"pricing_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"pricing_version\":\"fixture-pricing-v1\",\"request_id\":\"00000000-0000-0000-0000-0000000000f2\",\"reservation_id\":\"00000000-0000-0000-0000-0000000000f1\"}",
+    "BudgetReservationRequest": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000000f7\",\"category\":\"llm\",\"household_id\":\"00000000-0000-0000-0000-0000000000f4\",\"model\":\"x\",\"month_key\":\"2026-08\",\"provider\":\"openai\",\"request_id\":\"00000000-0000-0000-0000-0000000000f6\",\"turn_id\":\"00000000-0000-0000-0000-0000000000f5\",\"usage_ceiling\":{\"category\":\"llm\",\"input_tokens\":1,\"output_tokens\":0}}",
+    "BudgetSettlement": "{\"charged_micros_sgd\":0,\"cloud_egress_frozen\":false,\"conservative_estimate_used\":false,\"estimate_overrun\":false,\"reservation_id\":\"00000000-0000-0000-0000-0000000000f8\"}",
+    "BudgetSettlementRequest": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000000fa\",\"reservation_id\":\"00000000-0000-0000-0000-0000000000f9\"}",
     "LlmUsageUnits": "{\"category\":\"llm\",\"input_tokens\":0,\"output_tokens\":0}",
-    "ProviderUsageReceiptV1": "{\"accounting_basis\":\"provider_reported_exact\",\"attempt_id\":\"00000000-0000-0000-0000-0000000000fc\",\"authorization_id\":\"00000000-0000-0000-0000-0000000000fd\",\"billable_usage\":{\"category\":\"llm\",\"input_tokens\":1,\"output_tokens\":0},\"category\":\"llm\",\"model\":\"x\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"provider\":\"openai\",\"provider_call_id\":\"00000000-0000-0000-0000-0000000000f9\",\"provider_response_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"receipt_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"receipt_id\":\"00000000-0000-0000-0000-0000000000f8\",\"request_id\":\"00000000-0000-0000-0000-0000000000fb\",\"reservation_id\":\"00000000-0000-0000-0000-0000000000fa\",\"schema_version\":\"tuntun.provider-usage-receipt.v1\"}",
+    "ProviderUsageReceiptV1": "{\"accounting_basis\":\"provider_reported_exact\",\"attempt_id\":\"00000000-0000-0000-0000-0000000000ff\",\"authorization_id\":\"00000000-0000-0000-0000-000000000100\",\"billable_usage\":{\"category\":\"llm\",\"input_tokens\":1,\"output_tokens\":0},\"category\":\"llm\",\"model\":\"x\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"provider\":\"openai\",\"provider_call_id\":\"00000000-0000-0000-0000-0000000000fc\",\"provider_response_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"receipt_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"receipt_id\":\"00000000-0000-0000-0000-0000000000fb\",\"request_id\":\"00000000-0000-0000-0000-0000000000fe\",\"reservation_id\":\"00000000-0000-0000-0000-0000000000fd\",\"schema_version\":\"tuntun.provider-usage-receipt.v1\"}",
     "SttUsageUnits": "{\"audio_millis\":0,\"category\":\"stt\"}",
-    "TransportProof": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000000ff\",\"disposition\":\"never_sent\",\"evidence_code\":\"x\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"reservation_id\":\"00000000-0000-0000-0000-0000000000fe\"}",
+    "TransportProof": "{\"attempt_id\":\"00000000-0000-0000-0000-000000000102\",\"disposition\":\"never_sent\",\"evidence_code\":\"x\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"reservation_id\":\"00000000-0000-0000-0000-000000000101\"}",
     "TtsUsageUnits": "{\"category\":\"tts\",\"characters\":0}",
     "WebSearchUsageUnits": "{\"category\":\"web_search\",\"input_tokens\":0,\"output_tokens\":0,\"web_search_calls\":0}"
   },
   "examples": {
     "BudgetAccountingContext": {
       "category": "llm",
       "missing_evidence_policy": "freeze_unknown_overage",
       "primary_accounting_basis": "provider_reported_exact",
       "usage_ceiling": {
         "category": "llm",
         "input_tokens": 1,
         "output_tokens": 0
       }
     },
     "BudgetReconciliationRequest": {
       "proofs": [],
-      "turn_id": "00000000-0000-0000-0000-0000000000ed"
+      "turn_id": "00000000-0000-0000-0000-0000000000f0"
     },
     "BudgetReservation": {
       "amount_micros_sgd": 1,
-      "attempt_id": "00000000-0000-0000-0000-0000000000f0",
+      "attempt_id": "00000000-0000-0000-0000-0000000000f3",
       "expires_at": "2026-08-27T00:00:00Z",
       "outcome": "allow",
       "pricing_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "pricing_version": "fixture-pricing-v1",
-      "request_id": "00000000-0000-0000-0000-0000000000ef",
-      "reservation_id": "00000000-0000-0000-0000-0000000000ee"
+      "request_id": "00000000-0000-0000-0000-0000000000f2",
+      "reservation_id": "00000000-0000-0000-0000-0000000000f1"
     },
     "BudgetReservationRequest": {
-      "attempt_id": "00000000-0000-0000-0000-0000000000f4",
+      "attempt_id": "00000000-0000-0000-0000-0000000000f7",
       "category": "llm",
-      "household_id": "00000000-0000-0000-0000-0000000000f1",
+      "household_id": "00000000-0000-0000-0000-0000000000f4",
       "model": "x",
       "month_key": "2026-08",
       "provider": "openai",
-      "request_id": "00000000-0000-0000-0000-0000000000f3",
-      "turn_id": "00000000-0000-0000-0000-0000000000f2",
+      "request_id": "00000000-0000-0000-0000-0000000000f6",
+      "turn_id": "00000000-0000-0000-0000-0000000000f5",
       "usage_ceiling": {
         "category": "llm",
         "input_tokens": 1,
         "output_tokens": 0
       }
     },
     "BudgetSettlement": {
       "charged_micros_sgd": 0,
       "cloud_egress_frozen": false,
       "conservative_estimate_used": false,
       "estimate_overrun": false,
-      "reservation_id": "00000000-0000-0000-0000-0000000000f5"
+      "reservation_id": "00000000-0000-0000-0000-0000000000f8"
     },
     "BudgetSettlementRequest": {
-      "attempt_id": "00000000-0000-0000-0000-0000000000f7",
-      "reservation_id": "00000000-0000-0000-0000-0000000000f6"
+      "attempt_id": "00000000-0000-0000-0000-0000000000fa",
+      "reservation_id": "00000000-0000-0000-0000-0000000000f9"
     },
     "LlmUsageUnits": {
       "category": "llm",
       "input_tokens": 0,
       "output_tokens": 0
     },
     "ProviderUsageReceiptV1": {
       "accounting_basis": "provider_reported_exact",
-      "attempt_id": "00000000-0000-0000-0000-0000000000fc",
-      "authorization_id": "00000000-0000-0000-0000-0000000000fd",
+      "attempt_id": "00000000-0000-0000-0000-0000000000ff",
+      "authorization_id": "00000000-0000-0000-0000-000000000100",
       "billable_usage": {
         "category": "llm",
         "input_tokens": 1,
         "output_tokens": 0
       },
       "category": "llm",
       "model": "x",
       "observed_at": "2026-08-27T00:00:00Z",
       "provider": "openai",
-      "provider_call_id": "00000000-0000-0000-0000-0000000000f9",
+      "provider_call_id": "00000000-0000-0000-0000-0000000000fc",
       "provider_response_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "receipt_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "receipt_id": "00000000-0000-0000-0000-0000000000f8",
-      "request_id": "00000000-0000-0000-0000-0000000000fb",
-      "reservation_id": "00000000-0000-0000-0000-0000000000fa",
+      "receipt_id": "00000000-0000-0000-0000-0000000000fb",
+      "request_id": "00000000-0000-0000-0000-0000000000fe",
+      "reservation_id": "00000000-0000-0000-0000-0000000000fd",
       "schema_version": "tuntun.provider-usage-receipt.v1"
     },
     "SttUsageUnits": {
       "audio_millis": 0,
       "category": "stt"
     },
     "TransportProof": {
-      "attempt_id": "00000000-0000-0000-0000-0000000000ff",
+      "attempt_id": "00000000-0000-0000-0000-000000000102",
       "disposition": "never_sent",
       "evidence_code": "x",
       "observed_at": "2026-08-27T00:00:00Z",
-      "reservation_id": "00000000-0000-0000-0000-0000000000fe"
+      "reservation_id": "00000000-0000-0000-0000-000000000101"
     },
     "TtsUsageUnits": {
       "category": "tts",
       "characters": 0
     },
     "WebSearchUsageUnits": {
       "category": "web_search",
       "input_tokens": 0,
       "output_tokens": 0,
       "web_search_calls": 0

## packages/contracts/fixtures/v1/events.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/events.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/events.json
index 215a5cd..de07ec1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/events.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/events.json
@@ -1,96 +1,96 @@
 {
   "canonical_examples": {
     "Commitment": "{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"}",
-    "EventEnvelope": "{\"causation_id\":\"00000000-0000-0000-0000-000000000106\",\"correlation_id\":\"00000000-0000-0000-0000-000000000105\",\"device_id\":\"00000000-0000-0000-0000-000000000103\",\"device_sequence\":0,\"event_id\":\"00000000-0000-0000-0000-000000000101\",\"event_type\":\"speech.wake_detected\",\"household_id\":\"00000000-0000-0000-0000-000000000102\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"payload\":{\"kind\":\"speech.wake_detected\",\"score_micros\":0,\"turn_id\":\"00000000-0000-0000-0000-000000000100\"},\"payload_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"schema_version\":\"1.0\",\"sensitivity\":\"public\",\"session_id\":\"00000000-0000-0000-0000-000000000104\"}",
+    "EventEnvelope": "{\"causation_id\":\"00000000-0000-0000-0000-000000000109\",\"correlation_id\":\"00000000-0000-0000-0000-000000000108\",\"device_id\":\"00000000-0000-0000-0000-000000000106\",\"device_sequence\":0,\"event_id\":\"00000000-0000-0000-0000-000000000104\",\"event_type\":\"speech.wake_detected\",\"household_id\":\"00000000-0000-0000-0000-000000000105\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"payload\":{\"kind\":\"speech.wake_detected\",\"score_micros\":0,\"turn_id\":\"00000000-0000-0000-0000-000000000103\"},\"payload_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"schema_version\":\"1.0\",\"sensitivity\":\"public\",\"session_id\":\"00000000-0000-0000-0000-000000000107\"}",
     "GuestDisclosurePresentedPayload": "{\"disclosure_version\":\"phase1-disclosure-v1\",\"kind\":\"identity.guest_disclosure_presented\",\"purpose\":\"cloud_stt\"}",
-    "SignedEventEnvelope": "{\"envelope\":{\"causation_id\":\"00000000-0000-0000-0000-00000000010e\",\"correlation_id\":\"00000000-0000-0000-0000-00000000010d\",\"device_id\":\"00000000-0000-0000-0000-00000000010b\",\"device_sequence\":0,\"event_id\":\"00000000-0000-0000-0000-000000000109\",\"event_type\":\"speech.wake_detected\",\"household_id\":\"00000000-0000-0000-0000-00000000010a\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"payload\":{\"kind\":\"speech.wake_detected\",\"score_micros\":0,\"turn_id\":\"00000000-0000-0000-0000-000000000108\"},\"payload_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"schema_version\":\"1.0\",\"sensitivity\":\"public\",\"session_id\":\"00000000-0000-0000-0000-00000000010c\"},\"signature_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==\",\"signing_key_id\":\"ed25519:fixture:v1\"}",
-    "StopRequestedPayload": "{\"kind\":\"safety.stop_requested\",\"source\":\"edge_keyword\",\"turn_id\":\"00000000-0000-0000-0000-000000000118\"}",
-    "TurnInput": "{\"device_id\":\"00000000-0000-0000-0000-00000000011b\",\"household_id\":\"00000000-0000-0000-0000-00000000011a\",\"turn_id\":\"00000000-0000-0000-0000-000000000119\"}",
-    "TurnOutput": "{\"citation_ids\":[],\"citation_marker_paths\":[],\"outcome\":\"completed\",\"turn_id\":\"00000000-0000-0000-0000-00000000011c\"}",
-    "WakeDetectedPayload": "{\"kind\":\"speech.wake_detected\",\"score_micros\":0,\"turn_id\":\"00000000-0000-0000-0000-00000000011d\"}"
+    "SignedEventEnvelope": "{\"envelope\":{\"causation_id\":\"00000000-0000-0000-0000-000000000111\",\"correlation_id\":\"00000000-0000-0000-0000-000000000110\",\"device_id\":\"00000000-0000-0000-0000-00000000010e\",\"device_sequence\":0,\"event_id\":\"00000000-0000-0000-0000-00000000010c\",\"event_type\":\"speech.wake_detected\",\"household_id\":\"00000000-0000-0000-0000-00000000010d\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"payload\":{\"kind\":\"speech.wake_detected\",\"score_micros\":0,\"turn_id\":\"00000000-0000-0000-0000-00000000010b\"},\"payload_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"schema_version\":\"1.0\",\"sensitivity\":\"public\",\"session_id\":\"00000000-0000-0000-0000-00000000010f\"},\"signature_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==\",\"signing_key_id\":\"ed25519:fixture:v1\"}",
+    "StopRequestedPayload": "{\"kind\":\"safety.stop_requested\",\"source\":\"edge_keyword\",\"turn_id\":\"00000000-0000-0000-0000-00000000011b\"}",
+    "TurnInput": "{\"device_id\":\"00000000-0000-0000-0000-00000000011e\",\"household_id\":\"00000000-0000-0000-0000-00000000011d\",\"turn_id\":\"00000000-0000-0000-0000-00000000011c\"}",
+    "TurnOutput": "{\"citation_ids\":[],\"citation_marker_paths\":[],\"outcome\":\"completed\",\"turn_id\":\"00000000-0000-0000-0000-00000000011f\"}",
+    "WakeDetectedPayload": "{\"kind\":\"speech.wake_detected\",\"score_micros\":0,\"turn_id\":\"00000000-0000-0000-0000-000000000120\"}"
   },
   "examples": {
     "Commitment": {
       "algorithm": "HMAC-SHA-256",
       "key_id": "fixture-v1",
       "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
     },
     "EventEnvelope": {
-      "causation_id": "00000000-0000-0000-0000-000000000106",
-      "correlation_id": "00000000-0000-0000-0000-000000000105",
-      "device_id": "00000000-0000-0000-0000-000000000103",
+      "causation_id": "00000000-0000-0000-0000-000000000109",
+      "correlation_id": "00000000-0000-0000-0000-000000000108",
+      "device_id": "00000000-0000-0000-0000-000000000106",
       "device_sequence": 0,
-      "event_id": "00000000-0000-0000-0000-000000000101",
+      "event_id": "00000000-0000-0000-0000-000000000104",
       "event_type": "speech.wake_detected",
-      "household_id": "00000000-0000-0000-0000-000000000102",
+      "household_id": "00000000-0000-0000-0000-000000000105",
       "occurred_at": "2026-08-27T00:00:00Z",
       "payload": {
         "kind": "speech.wake_detected",
         "score_micros": 0,
-        "turn_id": "00000000-0000-0000-0000-000000000100"
+        "turn_id": "00000000-0000-0000-0000-000000000103"
       },
       "payload_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "schema_version": "1.0",
       "sensitivity": "public",
-      "session_id": "00000000-0000-0000-0000-000000000104"
+      "session_id": "00000000-0000-0000-0000-000000000107"
     },
     "GuestDisclosurePresentedPayload": {
       "disclosure_version": "phase1-disclosure-v1",
       "kind": "identity.guest_disclosure_presented",
       "purpose": "cloud_stt"
     },
     "SignedEventEnvelope": {
       "envelope": {
-        "causation_id": "00000000-0000-0000-0000-00000000010e",
-        "correlation_id": "00000000-0000-0000-0000-00000000010d",
-        "device_id": "00000000-0000-0000-0000-00000000010b",
+        "causation_id": "00000000-0000-0000-0000-000000000111",
+        "correlation_id": "00000000-0000-0000-0000-000000000110",
+        "device_id": "00000000-0000-0000-0000-00000000010e",
         "device_sequence": 0,
-        "event_id": "00000000-0000-0000-0000-000000000109",
+        "event_id": "00000000-0000-0000-0000-00000000010c",
         "event_type": "speech.wake_detected",
-        "household_id": "00000000-0000-0000-0000-00000000010a",
+        "household_id": "00000000-0000-0000-0000-00000000010d",
         "occurred_at": "2026-08-27T00:00:00Z",
         "payload": {
           "kind": "speech.wake_detected",
           "score_micros": 0,
-          "turn_id": "00000000-0000-0000-0000-000000000108"
+          "turn_id": "00000000-0000-0000-0000-00000000010b"
         },
         "payload_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
         "schema_version": "1.0",
         "sensitivity": "public",
-        "session_id": "00000000-0000-0000-0000-00000000010c"
+        "session_id": "00000000-0000-0000-0000-00000000010f"
       },
       "signature_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==",
       "signing_key_id": "ed25519:fixture:v1"
     },
     "StopRequestedPayload": {
       "kind": "safety.stop_requested",
       "source": "edge_keyword",
-      "turn_id": "00000000-0000-0000-0000-000000000118"
+      "turn_id": "00000000-0000-0000-0000-00000000011b"
     },
     "TurnInput": {
-      "device_id": "00000000-0000-0000-0000-00000000011b",
-      "household_id": "00000000-0000-0000-0000-00000000011a",
-      "turn_id": "00000000-0000-0000-0000-000000000119"
+      "device_id": "00000000-0000-0000-0000-00000000011e",
+      "household_id": "00000000-0000-0000-0000-00000000011d",
+      "turn_id": "00000000-0000-0000-0000-00000000011c"
     },
     "TurnOutput": {
       "citation_ids": [],
       "citation_marker_paths": [],
       "outcome": "completed",
-      "turn_id": "00000000-0000-0000-0000-00000000011c"
+      "turn_id": "00000000-0000-0000-0000-00000000011f"
     },
     "WakeDetectedPayload": {
       "kind": "speech.wake_detected",
       "score_micros": 0,
-      "turn_id": "00000000-0000-0000-0000-00000000011d"
+      "turn_id": "00000000-0000-0000-0000-000000000120"
     }
   },
   "schema_version": "1.0"
 }

## packages/contracts/fixtures/v1/identity.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/identity.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/identity.json
index dfa07d4..5efa741 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/identity.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/identity.json
@@ -1,39 +1,39 @@
 {
   "canonical_examples": {
-    "IdentityDecision": "{\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"reason_code\":\"x\",\"status\":\"verified\",\"subject_id\":\"00000000-0000-0000-0000-00000000011e\"}",
-    "IdentityEvidence": "{\"confidence_micros\":0,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"liveness_accepted\":false,\"modality\":\"face\",\"model_version\":\"x\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"quality_micros\":0,\"subject_id\":\"00000000-0000-0000-0000-000000000120\"}",
-    "IdentityRequest": "{\"evidence\":[],\"household_id\":\"00000000-0000-0000-0000-000000000121\",\"session_id\":\"00000000-0000-0000-0000-000000000122\"}",
+    "IdentityDecision": "{\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"reason_code\":\"x\",\"status\":\"verified\",\"subject_id\":\"00000000-0000-0000-0000-000000000121\"}",
+    "IdentityEvidence": "{\"confidence_micros\":0,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"liveness_accepted\":false,\"modality\":\"face\",\"model_version\":\"x\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"quality_micros\":0,\"subject_id\":\"00000000-0000-0000-0000-000000000123\"}",
+    "IdentityRequest": "{\"evidence\":[],\"household_id\":\"00000000-0000-0000-0000-000000000124\",\"session_id\":\"00000000-0000-0000-0000-000000000125\"}",
     "PersonaProjection": "{\"context\":\"general\",\"depth\":\"brief\",\"learning_level\":\"none\",\"role\":\"owner\",\"tone\":\"neutral\"}",
     "PersonaTraits": "{\"context\":\"general\",\"depth\":\"brief\",\"learning_level\":\"none\",\"tone\":\"neutral\"}"
   },
   "examples": {
     "IdentityDecision": {
       "expires_at": "2026-08-27T00:00:00Z",
       "reason_code": "x",
       "status": "verified",
-      "subject_id": "00000000-0000-0000-0000-00000000011e"
+      "subject_id": "00000000-0000-0000-0000-000000000121"
     },
     "IdentityEvidence": {
       "confidence_micros": 0,
       "expires_at": "2026-08-27T00:00:00Z",
       "liveness_accepted": false,
       "modality": "face",
       "model_version": "x",
       "observed_at": "2026-08-27T00:00:00Z",
       "quality_micros": 0,
-      "subject_id": "00000000-0000-0000-0000-000000000120"
+      "subject_id": "00000000-0000-0000-0000-000000000123"
     },
     "IdentityRequest": {
       "evidence": [],
-      "household_id": "00000000-0000-0000-0000-000000000121",
-      "session_id": "00000000-0000-0000-0000-000000000122"
+      "household_id": "00000000-0000-0000-0000-000000000124",
+      "session_id": "00000000-0000-0000-0000-000000000125"
     },
     "PersonaProjection": {
       "context": "general",
       "depth": "brief",
       "learning_level": "none",
       "role": "owner",
       "tone": "neutral"
     },
     "PersonaTraits": {
       "context": "general",

## packages/contracts/fixtures/v1/memory.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/memory.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/memory.json
index 00df631..00ace8b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/memory.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/memory.json
@@ -1,54 +1,54 @@
 {
   "canonical_examples": {
-    "ApprovedMemory": "{\"approved_proposal_id\":\"00000000-0000-0000-0000-000000000127\",\"audience\":\"subject_private\",\"content\":{\"category\":\"x\",\"key\":\"x\",\"kind\":\"preference\",\"strength_micros\":0,\"value\":\"x\"},\"household_id\":\"00000000-0000-0000-0000-000000000125\",\"memory_id\":\"00000000-0000-0000-0000-000000000124\",\"sensitivity\":\"public\",\"source_receipt_ids\":[\"00000000-0000-0000-0000-000000000123\"],\"subject_id\":\"00000000-0000-0000-0000-000000000126\",\"valid_until\":\"2026-08-27T00:00:00.000000Z\"}",
-    "DecideMemoryProposal": "{\"decision\":\"reject\",\"decision_parameter_commitment\":null,\"edited_content\":null,\"expected_version\":1,\"proposal_id\":\"00000000-0000-0000-0000-000000000129\"}",
+    "ApprovedMemory": "{\"approved_proposal_id\":\"00000000-0000-0000-0000-00000000012a\",\"audience\":\"subject_private\",\"content\":{\"category\":\"x\",\"key\":\"x\",\"kind\":\"preference\",\"strength_micros\":0,\"value\":\"x\"},\"household_id\":\"00000000-0000-0000-0000-000000000128\",\"memory_id\":\"00000000-0000-0000-0000-000000000127\",\"sensitivity\":\"public\",\"source_receipt_ids\":[\"00000000-0000-0000-0000-000000000126\"],\"subject_id\":\"00000000-0000-0000-0000-000000000129\",\"valid_until\":\"2026-08-27T00:00:00.000000Z\"}",
+    "DecideMemoryProposal": "{\"decision\":\"reject\",\"decision_parameter_commitment\":null,\"edited_content\":null,\"expected_version\":1,\"proposal_id\":\"00000000-0000-0000-0000-00000000012c\"}",
     "EpisodicContent": "{\"event_summary\":\"x\",\"kind\":\"episodic\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"participant_ids\":[]}",
-    "MemoryProposal": "{\"draft\":{\"audience\":\"subject_private\",\"claim_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"confidence_micros\":0,\"content\":{\"category\":\"x\",\"key\":\"x\",\"kind\":\"preference\",\"strength_micros\":0,\"value\":\"x\"},\"expected_version\":null,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-00000000012b\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000012f\",\"operation\":\"create\",\"proposal_id\":\"00000000-0000-0000-0000-00000000012a\",\"reason\":\"x\",\"schema_version\":\"1.0\",\"sensitivity\":\"public\",\"session_id\":\"00000000-0000-0000-0000-00000000012d\",\"source_receipt_ids\":[\"00000000-0000-0000-0000-000000000133\"],\"subject_id\":\"00000000-0000-0000-0000-000000000132\",\"target_memory_id\":null,\"turn_id\":\"00000000-0000-0000-0000-00000000012e\"},\"status\":\"pending\"}",
-    "MemoryProposalDraft": "{\"audience\":null,\"claim_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"confidence_micros\":0,\"content\":null,\"expected_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-000000000148\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000014c\",\"operation\":\"delete\",\"proposal_id\":\"00000000-0000-0000-0000-000000000147\",\"reason\":\"x\",\"schema_version\":\"1.0\",\"sensitivity\":\"public\",\"session_id\":\"00000000-0000-0000-0000-00000000014a\",\"source_receipt_ids\":[\"00000000-0000-0000-0000-000000000150\"],\"subject_id\":\"00000000-0000-0000-0000-00000000014f\",\"target_memory_id\":\"00000000-0000-0000-0000-000000000151\",\"turn_id\":\"00000000-0000-0000-0000-00000000014b\"}",
-    "MemoryQuery": "{\"household_id\":\"00000000-0000-0000-0000-00000000015a\",\"kinds\":[\"working\"],\"limit\":6,\"maximum_sensitivity\":\"public\",\"subject_id\":\"00000000-0000-0000-0000-00000000015b\"}",
-    "MemoryReadContext": "{\"actor_subject_id\":\"00000000-0000-0000-0000-00000000015d\",\"household_id\":\"00000000-0000-0000-0000-00000000015c\"}",
-    "MemoryRecord": "{\"audience\":\"subject_private\",\"content\":{\"category\":\"x\",\"key\":\"x\",\"kind\":\"preference\",\"strength_micros\":0,\"value\":\"x\"},\"household_id\":\"00000000-0000-0000-0000-000000000161\",\"memory_id\":\"00000000-0000-0000-0000-000000000160\",\"sensitivity\":\"public\",\"subject_id\":\"00000000-0000-0000-0000-000000000162\",\"valid_until\":\"2026-08-27T00:00:00.000000Z\",\"version\":1}",
+    "MemoryProposal": "{\"draft\":{\"audience\":\"subject_private\",\"claim_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"confidence_micros\":0,\"content\":{\"category\":\"x\",\"key\":\"x\",\"kind\":\"preference\",\"strength_micros\":0,\"value\":\"x\"},\"expected_version\":null,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-00000000012e\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000132\",\"operation\":\"create\",\"proposal_id\":\"00000000-0000-0000-0000-00000000012d\",\"reason\":\"x\",\"schema_version\":\"1.0\",\"sensitivity\":\"public\",\"session_id\":\"00000000-0000-0000-0000-000000000130\",\"source_receipt_ids\":[\"00000000-0000-0000-0000-000000000136\"],\"subject_id\":\"00000000-0000-0000-0000-000000000135\",\"target_memory_id\":null,\"turn_id\":\"00000000-0000-0000-0000-000000000131\"},\"status\":\"pending\"}",
+    "MemoryProposalDraft": "{\"audience\":null,\"claim_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"confidence_micros\":0,\"content\":null,\"expected_version\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-00000000014b\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000014f\",\"operation\":\"delete\",\"proposal_id\":\"00000000-0000-0000-0000-00000000014a\",\"reason\":\"x\",\"schema_version\":\"1.0\",\"sensitivity\":\"public\",\"session_id\":\"00000000-0000-0000-0000-00000000014d\",\"source_receipt_ids\":[\"00000000-0000-0000-0000-000000000153\"],\"subject_id\":\"00000000-0000-0000-0000-000000000152\",\"target_memory_id\":\"00000000-0000-0000-0000-000000000154\",\"turn_id\":\"00000000-0000-0000-0000-00000000014e\"}",
+    "MemoryQuery": "{\"household_id\":\"00000000-0000-0000-0000-00000000015d\",\"kinds\":[\"working\"],\"limit\":6,\"maximum_sensitivity\":\"public\",\"subject_id\":\"00000000-0000-0000-0000-00000000015e\"}",
+    "MemoryReadContext": "{\"actor_subject_id\":\"00000000-0000-0000-0000-000000000160\",\"household_id\":\"00000000-0000-0000-0000-00000000015f\"}",
+    "MemoryRecord": "{\"audience\":\"subject_private\",\"content\":{\"category\":\"x\",\"key\":\"x\",\"kind\":\"preference\",\"strength_micros\":0,\"value\":\"x\"},\"household_id\":\"00000000-0000-0000-0000-000000000164\",\"memory_id\":\"00000000-0000-0000-0000-000000000163\",\"sensitivity\":\"public\",\"subject_id\":\"00000000-0000-0000-0000-000000000165\",\"valid_until\":\"2026-08-27T00:00:00.000000Z\",\"version\":1}",
     "PolicyContent": "{\"key\":\"x\",\"kind\":\"policy\",\"value\":\"x\"}",
     "PreferenceContent": "{\"category\":\"x\",\"key\":\"x\",\"kind\":\"preference\",\"strength_micros\":0,\"value\":\"x\"}",
     "ProceduralContent": "{\"kind\":\"procedural\",\"name\":\"x\",\"steps\":[\"x\"],\"tool_label\":null}",
-    "ProposalContext": "{\"actor_subject_id\":\"00000000-0000-0000-0000-000000000167\",\"household_id\":\"00000000-0000-0000-0000-000000000163\",\"session_id\":\"00000000-0000-0000-0000-000000000165\",\"subject_id\":\"00000000-0000-0000-0000-000000000164\",\"turn_id\":\"00000000-0000-0000-0000-000000000166\"}",
-    "RelationalContent": "{\"kind\":\"relational\",\"note\":null,\"object_subject_id\":\"00000000-0000-0000-0000-000000000169\",\"relation\":\"x\",\"subject_id\":\"00000000-0000-0000-0000-000000000168\"}",
+    "ProposalContext": "{\"actor_subject_id\":\"00000000-0000-0000-0000-00000000016a\",\"household_id\":\"00000000-0000-0000-0000-000000000166\",\"session_id\":\"00000000-0000-0000-0000-000000000168\",\"subject_id\":\"00000000-0000-0000-0000-000000000167\",\"turn_id\":\"00000000-0000-0000-0000-000000000169\"}",
+    "RelationalContent": "{\"kind\":\"relational\",\"note\":null,\"object_subject_id\":\"00000000-0000-0000-0000-00000000016c\",\"relation\":\"x\",\"subject_id\":\"00000000-0000-0000-0000-00000000016b\"}",
     "SemanticContent": "{\"kind\":\"semantic\",\"object\":\"x\",\"predicate\":\"x\",\"subject\":\"x\"}",
     "WorkingContent": "{\"kind\":\"working\",\"state_summary\":\"x\",\"unresolved_intents\":[]}"
   },
   "examples": {
     "ApprovedMemory": {
-      "approved_proposal_id": "00000000-0000-0000-0000-000000000127",
+      "approved_proposal_id": "00000000-0000-0000-0000-00000000012a",
       "audience": "subject_private",
       "content": {
         "category": "x",
         "key": "x",
         "kind": "preference",
         "strength_micros": 0,
         "value": "x"
       },
-      "household_id": "00000000-0000-0000-0000-000000000125",
-      "memory_id": "00000000-0000-0000-0000-000000000124",
+      "household_id": "00000000-0000-0000-0000-000000000128",
+      "memory_id": "00000000-0000-0000-0000-000000000127",
       "sensitivity": "public",
       "source_receipt_ids": [
-        "00000000-0000-0000-0000-000000000123"
+        "00000000-0000-0000-0000-000000000126"
       ],
-      "subject_id": "00000000-0000-0000-0000-000000000126",
+      "subject_id": "00000000-0000-0000-0000-000000000129",
       "valid_until": "2026-08-27T00:00:00Z"
     },
     "DecideMemoryProposal": {
       "decision": "reject",
       "decision_parameter_commitment": null,
       "edited_content": null,
       "expected_version": 1,
-      "proposal_id": "00000000-0000-0000-0000-000000000129"
+      "proposal_id": "00000000-0000-0000-0000-00000000012c"
     },
     "EpisodicContent": {
       "event_summary": "x",
       "kind": "episodic",
       "occurred_at": "2026-08-27T00:00:00Z",
       "participant_ids": []
     },
     "MemoryProposal": {
       "draft": {
         "audience": "subject_private",
@@ -60,89 +60,89 @@
         "confidence_micros": 0,
         "content": {
           "category": "x",
           "key": "x",
           "kind": "preference",
           "strength_micros": 0,
           "value": "x"
         },
         "expected_version": null,
         "expires_at": "2026-08-27T00:00:00Z",
-        "household_id": "00000000-0000-0000-0000-00000000012b",
-        "idempotency_key": "00000000-0000-0000-0000-00000000012f",
+        "household_id": "00000000-0000-0000-0000-00000000012e",
+        "idempotency_key": "00000000-0000-0000-0000-000000000132",
         "operation": "create",
-        "proposal_id": "00000000-0000-0000-0000-00000000012a",
+        "proposal_id": "00000000-0000-0000-0000-00000000012d",
         "reason": "x",
         "schema_version": "1.0",
         "sensitivity": "public",
-        "session_id": "00000000-0000-0000-0000-00000000012d",
+        "session_id": "00000000-0000-0000-0000-000000000130",
         "source_receipt_ids": [
-          "00000000-0000-0000-0000-000000000133"
+          "00000000-0000-0000-0000-000000000136"
         ],
-        "subject_id": "00000000-0000-0000-0000-000000000132",
+        "subject_id": "00000000-0000-0000-0000-000000000135",
         "target_memory_id": null,
-        "turn_id": "00000000-0000-0000-0000-00000000012e"
+        "turn_id": "00000000-0000-0000-0000-000000000131"
       },
       "status": "pending"
     },
     "MemoryProposalDraft": {
       "audience": null,
       "claim_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "confidence_micros": 0,
       "content": null,
       "expected_version": 1,
       "expires_at": "2026-08-27T00:00:00Z",
-      "household_id": "00000000-0000-0000-0000-000000000148",
-      "idempotency_key": "00000000-0000-0000-0000-00000000014c",
+      "household_id": "00000000-0000-0000-0000-00000000014b",
+      "idempotency_key": "00000000-0000-0000-0000-00000000014f",
       "operation": "delete",
-      "proposal_id": "00000000-0000-0000-0000-000000000147",
+      "proposal_id": "00000000-0000-0000-0000-00000000014a",
       "reason": "x",
       "schema_version": "1.0",
       "sensitivity": "public",
-      "session_id": "00000000-0000-0000-0000-00000000014a",
+      "session_id": "00000000-0000-0000-0000-00000000014d",
       "source_receipt_ids": [
-        "00000000-0000-0000-0000-000000000150"
+        "00000000-0000-0000-0000-000000000153"
       ],
-      "subject_id": "00000000-0000-0000-0000-00000000014f",
-      "target_memory_id": "00000000-0000-0000-0000-000000000151",
-      "turn_id": "00000000-0000-0000-0000-00000000014b"
+      "subject_id": "00000000-0000-0000-0000-000000000152",
+      "target_memory_id": "00000000-0000-0000-0000-000000000154",
+      "turn_id": "00000000-0000-0000-0000-00000000014e"
     },
     "MemoryQuery": {
-      "household_id": "00000000-0000-0000-0000-00000000015a",
+      "household_id": "00000000-0000-0000-0000-00000000015d",
       "kinds": [
         "working"
       ],
       "limit": 6,
       "maximum_sensitivity": "public",
-      "subject_id": "00000000-0000-0000-0000-00000000015b"
+      "subject_id": "00000000-0000-0000-0000-00000000015e"
     },
     "MemoryReadContext": {
-      "actor_subject_id": "00000000-0000-0000-0000-00000000015d",
-      "household_id": "00000000-0000-0000-0000-00000000015c"
+      "actor_subject_id": "00000000-0000-0000-0000-000000000160",
+      "household_id": "00000000-0000-0000-0000-00000000015f"
     },
     "MemoryRecord": {
       "audience": "subject_private",
       "content": {
         "category": "x",
         "key": "x",
         "kind": "preference",
         "strength_micros": 0,
         "value": "x"
       },
-      "household_id": "00000000-0000-0000-0000-000000000161",
-      "memory_id": "00000000-0000-0000-0000-000000000160",
+      "household_id": "00000000-0000-0000-0000-000000000164",
+      "memory_id": "00000000-0000-0000-0000-000000000163",
       "sensitivity": "public",
-      "subject_id": "00000000-0000-0000-0000-000000000162",
+      "subject_id": "00000000-0000-0000-0000-000000000165",
       "valid_until": "2026-08-27T00:00:00Z",
       "version": 1
     },
     "PolicyContent": {
       "key": "x",
       "kind": "policy",
       "value": "x"
     },
     "PreferenceContent": {
       "category": "x",
@@ -153,32 +153,32 @@
     },
     "ProceduralContent": {
       "kind": "procedural",
       "name": "x",
       "steps": [
         "x"
       ],
       "tool_label": null
     },
     "ProposalContext": {
-      "actor_subject_id": "00000000-0000-0000-0000-000000000167",
-      "household_id": "00000000-0000-0000-0000-000000000163",
-      "session_id": "00000000-0000-0000-0000-000000000165",
-      "subject_id": "00000000-0000-0000-0000-000000000164",
-      "turn_id": "00000000-0000-0000-0000-000000000166"
+      "actor_subject_id": "00000000-0000-0000-0000-00000000016a",
+      "household_id": "00000000-0000-0000-0000-000000000166",
+      "session_id": "00000000-0000-0000-0000-000000000168",
+      "subject_id": "00000000-0000-0000-0000-000000000167",
+      "turn_id": "00000000-0000-0000-0000-000000000169"
     },
     "RelationalContent": {
       "kind": "relational",
       "note": null,
-      "object_subject_id": "00000000-0000-0000-0000-000000000169",
+      "object_subject_id": "00000000-0000-0000-0000-00000000016c",
       "relation": "x",
-      "subject_id": "00000000-0000-0000-0000-000000000168"
+      "subject_id": "00000000-0000-0000-0000-00000000016b"
     },
     "SemanticContent": {
       "kind": "semantic",
       "object": "x",
       "predicate": "x",
       "subject": "x"
     },
     "WorkingContent": {
       "kind": "working",
       "state_summary": "x",

## packages/contracts/fixtures/v1/policy.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/policy.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/policy.json
index 1ee868e..f132777 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/policy.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/policy.json
@@ -1,175 +1,176 @@
 {
   "canonical_examples": {
-    "AdminSessionPrincipal": "{\"absolute_expires_at\":\"2026-08-27T00:00:00.000002Z\",\"access_mode\":\"loopback\",\"admin_session_id\":\"00000000-0000-0000-0000-00000000016a\",\"authenticated_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-00000000016b\",\"idle_expires_at\":\"2026-08-27T00:00:00.000001Z\",\"owner_generation\":1,\"profile_version\":1,\"session_version\":1,\"subject_id\":\"00000000-0000-0000-0000-00000000016c\"}",
-    "AuthContext": "{\"assurance\":\"guest\",\"assurance_source\":\"guest\",\"binding\":{\"action_name\":\"x\",\"household_id\":\"00000000-0000-0000-0000-00000000016d\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000170\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-00000000016e\",\"resource_id\":\"00000000-0000-0000-0000-000000000171\",\"resource_type\":\"x\",\"session_id\":\"00000000-0000-0000-0000-000000000172\",\"subject_id\":null,\"turn_id\":\"00000000-0000-0000-0000-00000000016f\"},\"consumed_at\":\"2026-08-27T00:00:00.000000Z\",\"grant_id\":null,\"subject_id\":null}",
-    "AuthGrant": "{\"assurance\":\"confirmed\",\"assurance_source\":\"explicit_confirmation\",\"binding\":{\"action_name\":\"x\",\"household_id\":\"00000000-0000-0000-0000-00000000017e\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000181\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-00000000017f\",\"resource_id\":\"00000000-0000-0000-0000-000000000182\",\"resource_type\":\"x\",\"session_id\":\"00000000-0000-0000-0000-000000000183\",\"subject_id\":\"00000000-0000-0000-0000-00000000017d\",\"turn_id\":\"00000000-0000-0000-0000-000000000180\"},\"expires_at\":\"2026-08-27T00:00:00.000001Z\",\"grant_id\":\"00000000-0000-0000-0000-000000000185\",\"issued_at\":\"2026-08-27T00:00:00.000000Z\",\"subject_id\":\"00000000-0000-0000-0000-00000000017d\"}",
-    "AuthenticationChallenge": "{\"binding\":{\"action_name\":\"x\",\"household_id\":\"00000000-0000-0000-0000-00000000018f\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000192\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-000000000190\",\"resource_id\":\"00000000-0000-0000-0000-000000000193\",\"resource_type\":\"x\",\"session_id\":\"00000000-0000-0000-0000-000000000194\",\"subject_id\":\"00000000-0000-0000-0000-00000000018e\",\"turn_id\":\"00000000-0000-0000-0000-000000000191\"},\"challenge_id\":\"00000000-0000-0000-0000-000000000196\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"factor\":\"confirmation\",\"subject_id\":\"00000000-0000-0000-0000-00000000018e\"}",
-    "AuthenticationRequest": "{\"binding\":{\"action_name\":\"x\",\"household_id\":\"00000000-0000-0000-0000-0000000001a0\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000001a3\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-0000000001a1\",\"resource_id\":\"00000000-0000-0000-0000-0000000001a4\",\"resource_type\":\"x\",\"session_id\":\"00000000-0000-0000-0000-0000000001a5\",\"subject_id\":\"00000000-0000-0000-0000-00000000019f\",\"turn_id\":\"00000000-0000-0000-0000-0000000001a2\"},\"requested_assurance\":\"guest\",\"subject_id\":\"00000000-0000-0000-0000-00000000019f\"}",
-    "AuthenticationResponse": "{\"challenge_id\":\"00000000-0000-0000-0000-0000000001af\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"response\":\"x\"}",
-    "CurrentOwnerAuthority": "{\"household_id\":\"00000000-0000-0000-0000-0000000001b0\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"owner_generation\":1,\"profile_version\":1,\"subject_id\":\"00000000-0000-0000-0000-0000000001b1\"}",
+    "AdminSessionPrincipal": "{\"absolute_expires_at\":\"2026-08-27T00:00:00.000002Z\",\"access_mode\":\"loopback\",\"admin_session_id\":\"00000000-0000-0000-0000-00000000016d\",\"authenticated_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-00000000016e\",\"idle_expires_at\":\"2026-08-27T00:00:00.000001Z\",\"owner_generation\":1,\"profile_version\":1,\"session_version\":1,\"subject_id\":\"00000000-0000-0000-0000-00000000016f\"}",
+    "AuthContext": "{\"assurance\":\"guest\",\"assurance_source\":\"guest\",\"binding\":{\"action_name\":\"x\",\"household_id\":\"00000000-0000-0000-0000-000000000170\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000173\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-000000000171\",\"resource_id\":\"00000000-0000-0000-0000-000000000174\",\"resource_type\":\"x\",\"session_id\":\"00000000-0000-0000-0000-000000000175\",\"subject_id\":null,\"turn_id\":\"00000000-0000-0000-0000-000000000172\"},\"consumed_at\":\"2026-08-27T00:00:00.000000Z\",\"grant_id\":null,\"subject_id\":null}",
+    "AuthGrant": "{\"assurance\":\"confirmed\",\"assurance_source\":\"explicit_confirmation\",\"binding\":{\"action_name\":\"x\",\"household_id\":\"00000000-0000-0000-0000-000000000181\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000184\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-000000000182\",\"resource_id\":\"00000000-0000-0000-0000-000000000185\",\"resource_type\":\"x\",\"session_id\":\"00000000-0000-0000-0000-000000000186\",\"subject_id\":\"00000000-0000-0000-0000-000000000180\",\"turn_id\":\"00000000-0000-0000-0000-000000000183\"},\"expires_at\":\"2026-08-27T00:00:00.000001Z\",\"grant_id\":\"00000000-0000-0000-0000-000000000188\",\"issued_at\":\"2026-08-27T00:00:00.000000Z\",\"subject_id\":\"00000000-0000-0000-0000-000000000180\"}",
+    "AuthenticationChallenge": "{\"binding\":{\"action_name\":\"x\",\"household_id\":\"00000000-0000-0000-0000-000000000192\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000195\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-000000000193\",\"resource_id\":\"00000000-0000-0000-0000-000000000196\",\"resource_type\":\"x\",\"session_id\":\"00000000-0000-0000-0000-000000000197\",\"subject_id\":\"00000000-0000-0000-0000-000000000191\",\"turn_id\":\"00000000-0000-0000-0000-000000000194\"},\"challenge_id\":\"00000000-0000-0000-0000-000000000199\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"factor\":\"confirmation\",\"subject_id\":\"00000000-0000-0000-0000-000000000191\"}",
+    "AuthenticationRequest": "{\"binding\":{\"action_name\":\"x\",\"household_id\":\"00000000-0000-0000-0000-0000000001a3\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000001a6\",\"parameter_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"proposal_id\":\"00000000-0000-0000-0000-0000000001a4\",\"resource_id\":\"00000000-0000-0000-0000-0000000001a7\",\"resource_type\":\"x\",\"session_id\":\"00000000-0000-0000-0000-0000000001a8\",\"subject_id\":\"00000000-0000-0000-0000-0000000001a2\",\"turn_id\":\"00000000-0000-0000-0000-0000000001a5\"},\"requested_assurance\":\"guest\",\"subject_id\":\"00000000-0000-0000-0000-0000000001a2\"}",
+    "AuthenticationResponse": "{\"challenge_id\":\"00000000-0000-0000-0000-0000000001b2\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"response\":\"x\"}",
+    "CurrentOwnerAuthority": "{\"household_id\":\"00000000-0000-0000-0000-0000000001b3\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"owner_generation\":1,\"profile_version\":1,\"subject_id\":\"00000000-0000-0000-0000-0000000001b4\"}",
     "PolicyDecision": "{\"effect\":\"allow\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"policy_version\":\"x\",\"reason_code\":\"x\",\"required_assurance\":null}",
-    "PolicyRequest": "{\"action\":{\"action_name\":\"timer.create\",\"duration_seconds\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000001b5\",\"label\":\"x\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000001b3\",\"resource_id\":\"00000000-0000-0000-0000-0000000001b2\",\"resource_type\":\"timer\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0},\"assurance\":\"guest\",\"household_id\":\"00000000-0000-0000-0000-0000000001b6\",\"requested_risk\":\"personalization\",\"subject_id\":\"00000000-0000-0000-0000-0000000001b7\"}",
-    "TimerIntent": "{\"duration_seconds\":1,\"idempotency_key\":\"00000000-0000-0000-0000-0000000001bd\",\"label_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"operation\":\"create\",\"timer_id\":\"00000000-0000-0000-0000-0000000001bc\"}"
+    "PolicyRequest": "{\"action\":{\"action_name\":\"timer.create\",\"duration_seconds\":1,\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"idempotency_key\":\"00000000-0000-0000-0000-0000000001b8\",\"label\":\"x\",\"parameters_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"proposal_id\":\"00000000-0000-0000-0000-0000000001b6\",\"resource_id\":\"00000000-0000-0000-0000-0000000001b5\",\"resource_type\":\"timer\",\"schema_version\":\"1.0\",\"uncertainty_micros\":0},\"assurance\":\"guest\",\"household_id\":\"00000000-0000-0000-0000-0000000001b9\",\"proposal_required_assurance\":null,\"requested_risk\":\"personalization\",\"subject_id\":\"00000000-0000-0000-0000-0000000001ba\"}",
+    "TimerIntent": "{\"duration_seconds\":1,\"idempotency_key\":\"00000000-0000-0000-0000-0000000001c0\",\"label_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"operation\":\"create\",\"timer_id\":\"00000000-0000-0000-0000-0000000001bf\"}"
   },
   "examples": {
     "AdminSessionPrincipal": {
       "absolute_expires_at": "2026-08-27T00:00:00.000002Z",
       "access_mode": "loopback",
-      "admin_session_id": "00000000-0000-0000-0000-00000000016a",
+      "admin_session_id": "00000000-0000-0000-0000-00000000016d",
       "authenticated_at": "2026-08-27T00:00:00Z",
-      "household_id": "00000000-0000-0000-0000-00000000016b",
+      "household_id": "00000000-0000-0000-0000-00000000016e",
       "idle_expires_at": "2026-08-27T00:00:00.000001Z",
       "owner_generation": 1,
       "profile_version": 1,
       "session_version": 1,
-      "subject_id": "00000000-0000-0000-0000-00000000016c"
+      "subject_id": "00000000-0000-0000-0000-00000000016f"
     },
     "AuthContext": {
       "assurance": "guest",
       "assurance_source": "guest",
       "binding": {
         "action_name": "x",
-        "household_id": "00000000-0000-0000-0000-00000000016d",
-        "idempotency_key": "00000000-0000-0000-0000-000000000170",
+        "household_id": "00000000-0000-0000-0000-000000000170",
+        "idempotency_key": "00000000-0000-0000-0000-000000000173",
         "parameter_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
         "policy_version": "x",
-        "proposal_id": "00000000-0000-0000-0000-00000000016e",
-        "resource_id": "00000000-0000-0000-0000-000000000171",
+        "proposal_id": "00000000-0000-0000-0000-000000000171",
+        "resource_id": "00000000-0000-0000-0000-000000000174",
         "resource_type": "x",
-        "session_id": "00000000-0000-0000-0000-000000000172",
+        "session_id": "00000000-0000-0000-0000-000000000175",
         "subject_id": null,
-        "turn_id": "00000000-0000-0000-0000-00000000016f"
+        "turn_id": "00000000-0000-0000-0000-000000000172"
       },
       "consumed_at": "2026-08-27T00:00:00Z",
       "grant_id": null,
       "subject_id": null
     },
     "AuthGrant": {
       "assurance": "confirmed",
       "assurance_source": "explicit_confirmation",
       "binding": {
         "action_name": "x",
-        "household_id": "00000000-0000-0000-0000-00000000017e",
-        "idempotency_key": "00000000-0000-0000-0000-000000000181",
+        "household_id": "00000000-0000-0000-0000-000000000181",
+        "idempotency_key": "00000000-0000-0000-0000-000000000184",
         "parameter_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
         "policy_version": "x",
-        "proposal_id": "00000000-0000-0000-0000-00000000017f",
-        "resource_id": "00000000-0000-0000-0000-000000000182",
+        "proposal_id": "00000000-0000-0000-0000-000000000182",
+        "resource_id": "00000000-0000-0000-0000-000000000185",
         "resource_type": "x",
-        "session_id": "00000000-0000-0000-0000-000000000183",
-        "subject_id": "00000000-0000-0000-0000-00000000017d",
-        "turn_id": "00000000-0000-0000-0000-000000000180"
+        "session_id": "00000000-0000-0000-0000-000000000186",
+        "subject_id": "00000000-0000-0000-0000-000000000180",
+        "turn_id": "00000000-0000-0000-0000-000000000183"
       },
       "expires_at": "2026-08-27T00:00:00.000001Z",
-      "grant_id": "00000000-0000-0000-0000-000000000185",
+      "grant_id": "00000000-0000-0000-0000-000000000188",
       "issued_at": "2026-08-27T00:00:00Z",
-      "subject_id": "00000000-0000-0000-0000-00000000017d"
+      "subject_id": "00000000-0000-0000-0000-000000000180"
     },
     "AuthenticationChallenge": {
       "binding": {
         "action_name": "x",
-        "household_id": "00000000-0000-0000-0000-00000000018f",
-        "idempotency_key": "00000000-0000-0000-0000-000000000192",
+        "household_id": "00000000-0000-0000-0000-000000000192",
+        "idempotency_key": "00000000-0000-0000-0000-000000000195",
         "parameter_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
         "policy_version": "x",
-        "proposal_id": "00000000-0000-0000-0000-000000000190",
-        "resource_id": "00000000-0000-0000-0000-000000000193",
+        "proposal_id": "00000000-0000-0000-0000-000000000193",
+        "resource_id": "00000000-0000-0000-0000-000000000196",
         "resource_type": "x",
-        "session_id": "00000000-0000-0000-0000-000000000194",
-        "subject_id": "00000000-0000-0000-0000-00000000018e",
-        "turn_id": "00000000-0000-0000-0000-000000000191"
+        "session_id": "00000000-0000-0000-0000-000000000197",
+        "subject_id": "00000000-0000-0000-0000-000000000191",
+        "turn_id": "00000000-0000-0000-0000-000000000194"
       },
-      "challenge_id": "00000000-0000-0000-0000-000000000196",
+      "challenge_id": "00000000-0000-0000-0000-000000000199",
       "expires_at": "2026-08-27T00:00:00Z",
       "factor": "confirmation",
-      "subject_id": "00000000-0000-0000-0000-00000000018e"
+      "subject_id": "00000000-0000-0000-0000-000000000191"
     },
     "AuthenticationRequest": {
       "binding": {
         "action_name": "x",
-        "household_id": "00000000-0000-0000-0000-0000000001a0",
-        "idempotency_key": "00000000-0000-0000-0000-0000000001a3",
+        "household_id": "00000000-0000-0000-0000-0000000001a3",
+        "idempotency_key": "00000000-0000-0000-0000-0000000001a6",
         "parameter_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
         "policy_version": "x",
-        "proposal_id": "00000000-0000-0000-0000-0000000001a1",
-        "resource_id": "00000000-0000-0000-0000-0000000001a4",
+        "proposal_id": "00000000-0000-0000-0000-0000000001a4",
+        "resource_id": "00000000-0000-0000-0000-0000000001a7",
         "resource_type": "x",
-        "session_id": "00000000-0000-0000-0000-0000000001a5",
-        "subject_id": "00000000-0000-0000-0000-00000000019f",
-        "turn_id": "00000000-0000-0000-0000-0000000001a2"
+        "session_id": "00000000-0000-0000-0000-0000000001a8",
+        "subject_id": "00000000-0000-0000-0000-0000000001a2",
+        "turn_id": "00000000-0000-0000-0000-0000000001a5"
       },
       "requested_assurance": "guest",
-      "subject_id": "00000000-0000-0000-0000-00000000019f"
+      "subject_id": "00000000-0000-0000-0000-0000000001a2"
     },
     "AuthenticationResponse": {
-      "challenge_id": "00000000-0000-0000-0000-0000000001af",
+      "challenge_id": "00000000-0000-0000-0000-0000000001b2",
       "occurred_at": "2026-08-27T00:00:00Z",
       "response": "x"
     },
     "CurrentOwnerAuthority": {
-      "household_id": "00000000-0000-0000-0000-0000000001b0",
+      "household_id": "00000000-0000-0000-0000-0000000001b3",
       "observed_at": "2026-08-27T00:00:00Z",
       "owner_generation": 1,
       "profile_version": 1,
-      "subject_id": "00000000-0000-0000-0000-0000000001b1"
+      "subject_id": "00000000-0000-0000-0000-0000000001b4"
     },
     "PolicyDecision": {
       "effect": "allow",
       "expires_at": "2026-08-27T00:00:00Z",
       "policy_version": "x",
       "reason_code": "x",
       "required_assurance": null
     },
     "PolicyRequest": {
       "action": {
         "action_name": "timer.create",
         "duration_seconds": 1,
         "expires_at": "2026-08-27T00:00:00Z",
-        "idempotency_key": "00000000-0000-0000-0000-0000000001b5",
+        "idempotency_key": "00000000-0000-0000-0000-0000000001b8",
         "label": "x",
         "parameters_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
-        "proposal_id": "00000000-0000-0000-0000-0000000001b3",
-        "resource_id": "00000000-0000-0000-0000-0000000001b2",
+        "proposal_id": "00000000-0000-0000-0000-0000000001b6",
+        "resource_id": "00000000-0000-0000-0000-0000000001b5",
         "resource_type": "timer",
         "schema_version": "1.0",
         "uncertainty_micros": 0
       },
       "assurance": "guest",
-      "household_id": "00000000-0000-0000-0000-0000000001b6",
+      "household_id": "00000000-0000-0000-0000-0000000001b9",
+      "proposal_required_assurance": null,
       "requested_risk": "personalization",
-      "subject_id": "00000000-0000-0000-0000-0000000001b7"
+      "subject_id": "00000000-0000-0000-0000-0000000001ba"
     },
     "TimerIntent": {
       "duration_seconds": 1,
-      "idempotency_key": "00000000-0000-0000-0000-0000000001bd",
+      "idempotency_key": "00000000-0000-0000-0000-0000000001c0",
       "label_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "operation": "create",
-      "timer_id": "00000000-0000-0000-0000-0000000001bc"
+      "timer_id": "00000000-0000-0000-0000-0000000001bf"
     }
   },
   "schema_version": "1.0"
 }

## packages/contracts/fixtures/v1/privacy.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/privacy.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/privacy.json
index 7543e62..72ed672 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/privacy.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/privacy.json
@@ -1,12 +1,12 @@
 {
   "canonical_examples": {
-    "PrivacyActivation": "{\"source\":\"edge_keyword\",\"turn_id\":\"00000000-0000-0000-0000-0000000001be\"}"
+    "PrivacyActivation": "{\"source\":\"edge_keyword\",\"turn_id\":\"00000000-0000-0000-0000-0000000001c1\"}"
   },
   "examples": {
     "PrivacyActivation": {
       "source": "edge_keyword",
-      "turn_id": "00000000-0000-0000-0000-0000000001be"
+      "turn_id": "00000000-0000-0000-0000-0000000001c1"
     }
   },
   "schema_version": "1.0"
 }

## packages/contracts/fixtures/v1/provider.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/provider.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/provider.json
index 0d6b103..b72448c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/provider.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/provider.json
@@ -1,51 +1,51 @@
 {
   "canonical_examples": {
-    "ProviderResponse": "{\"language\":\"en\",\"provider_usage_receipt_id\":\"00000000-0000-0000-0000-0000000001c0\",\"request_id\":\"00000000-0000-0000-0000-0000000001bf\",\"text\":\"x\"}",
-    "ProviderResponseReceipt": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000001c3\",\"authorization_id\":\"00000000-0000-0000-0000-0000000001c4\",\"household_id\":\"00000000-0000-0000-0000-0000000001c5\",\"model\":\"x\",\"output_schema_version\":\"assistant-turn-v1\",\"produced_at\":\"2026-08-27T00:00:00.000000Z\",\"provider\":\"openai\",\"receipt_hmac_b64\":\"x\",\"receipt_hmac_key_id\":\"x\",\"receipt_id\":\"00000000-0000-0000-0000-0000000001c1\",\"request_id\":\"00000000-0000-0000-0000-0000000001c2\",\"response_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"session_id\":\"00000000-0000-0000-0000-0000000001c7\",\"subject_id\":\"00000000-0000-0000-0000-0000000001c6\",\"turn_id\":\"00000000-0000-0000-0000-0000000001c8\"}",
-    "QwenEndpointAuthorityV1": "{\"authority_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"base_url\":\"https://fixture-qwen.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1\",\"endpoint_review_version\":1,\"endpoint_source_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"endpoint_source_url\":\"https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope\",\"evaluation_prompt_sha256\":\"4444444444444444444444444444444444444444444444444444444444444444\",\"evaluation_prompt_version\":\"x\",\"evaluation_report_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"evaluation_report_expires_at\":\"2026-08-27T00:00:05.000000Z\",\"expires_at\":\"2026-08-27T00:00:05.000000Z\",\"fx_effective_at\":\"2026-08-27T00:00:00.000000Z\",\"fx_expires_at\":\"2026-08-27T00:00:05.000000Z\",\"fx_micros_sgd_per_usd\":1,\"fx_record_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"fx_source\":\"x\",\"fx_source_sha256\":\"3333333333333333333333333333333333333333333333333333333333333333\",\"fx_version\":\"x\",\"model\":\"qwen3.7-plus\",\"owner_passkey_receipt_id\":\"00000000-0000-0000-0000-0000000001c9\",\"price_source_sha256\":\"2222222222222222222222222222222222222222222222222222222222222222\",\"price_source_url\":\"https://www.alibabacloud.com/help/en/model-studio/model-pricing\",\"pricing_schedule_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"pricing_version\":\"x\",\"region\":\"ap-southeast-1\",\"resolved_model_snapshot\":\"qwen3.7-plus-2026-05-26\",\"reviewed_at\":\"2026-08-27T00:00:00.000000Z\",\"schema_version\":\"tuntun.qwen-endpoint-authority.v1\",\"terms_review_version\":1,\"terms_reviewed_at\":\"2026-08-27T00:00:00.000000Z\",\"terms_source_sha256\":\"1111111111111111111111111111111111111111111111111111111111111111\",\"terms_source_url\":\"https://www.alibabacloud.com/help/en/model-studio/faq-about-alibaba-cloud-model-studio\",\"workspace_id\":\"fixture-qwen\",\"workspace_probe_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"workspace_probe_expires_at\":\"2026-08-27T00:00:05.000000Z\",\"workspace_probe_generation\":1,\"workspace_probe_receipt_id\":\"00000000-0000-0000-0000-0000000001ca\"}",
-    "QwenWorkspaceProbeReceiptV1": "{\"base_url\":\"https://fixture-qwen.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1\",\"expires_at\":\"2026-08-27T00:00:05.000000Z\",\"generation\":1,\"model\":\"qwen3.7-plus\",\"probe_kind\":\"authenticated_content_free_models_check\",\"probed_at\":\"2026-08-27T00:00:00.000000Z\",\"receipt_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"receipt_id\":\"00000000-0000-0000-0000-0000000001cc\",\"region\":\"ap-southeast-1\",\"resolved_model_snapshot\":\"qwen3.7-plus-2026-05-26\",\"schema_version\":\"tuntun.qwen-workspace-probe-receipt.v1\",\"workspace_id\":\"fixture-qwen\"}",
-    "RedactionReceipt": "{\"input_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"maximum_sensitivity\":\"public\",\"output_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"purpose\":\"cloud_reasoning\",\"receipt_id\":\"00000000-0000-0000-0000-0000000001cd\",\"removed_categories\":[],\"removed_count\":0}",
-    "RouteAuthorization": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000001d0\",\"authorization_id\":\"00000000-0000-0000-0000-0000000001ce\",\"budget_reservation_id\":\"00000000-0000-0000-0000-0000000001d7\",\"consent_receipt_ids\":[\"00000000-0000-0000-0000-0000000001d6\"],\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-0000000001d1\",\"max_input_bytes\":1,\"max_input_units\":1,\"maximum_sensitivity\":\"public\",\"model\":\"x\",\"privacy_receipt_id\":\"00000000-0000-0000-0000-0000000001d5\",\"provider\":\"openai\",\"purpose\":\"cloud_stt\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-0000000001cf\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-0000000001d3\",\"subject_id\":\"00000000-0000-0000-0000-0000000001d2\",\"turn_id\":\"00000000-0000-0000-0000-0000000001d4\"}",
-    "RouteAuthorizationRequest": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000001d9\",\"budget_reservation_id\":\"00000000-0000-0000-0000-0000000001e0\",\"consent_receipt_ids\":[\"00000000-0000-0000-0000-0000000001df\"],\"household_id\":\"00000000-0000-0000-0000-0000000001da\",\"max_input_bytes\":1,\"max_input_units\":1,\"maximum_sensitivity\":\"public\",\"model\":\"x\",\"privacy_receipt_id\":\"00000000-0000-0000-0000-0000000001de\",\"provider\":\"openai\",\"purpose\":\"cloud_stt\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-0000000001d8\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-0000000001dc\",\"subject_id\":\"00000000-0000-0000-0000-0000000001db\",\"turn_id\":\"00000000-0000-0000-0000-0000000001dd\"}",
-    "RouteConsumption": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000001e2\",\"consumed_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-0000000001e3\",\"input_bytes\":0,\"input_units\":0,\"model\":\"x\",\"provider\":\"openai\",\"purpose\":\"cloud_stt\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-0000000001e1\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-0000000001e5\",\"subject_id\":\"00000000-0000-0000-0000-0000000001e4\",\"turn_id\":\"00000000-0000-0000-0000-0000000001e6\"}",
+    "ProviderResponse": "{\"language\":\"en\",\"provider_usage_receipt_id\":\"00000000-0000-0000-0000-0000000001c3\",\"request_id\":\"00000000-0000-0000-0000-0000000001c2\",\"text\":\"x\"}",
+    "ProviderResponseReceipt": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000001c6\",\"authorization_id\":\"00000000-0000-0000-0000-0000000001c7\",\"household_id\":\"00000000-0000-0000-0000-0000000001c8\",\"model\":\"x\",\"output_schema_version\":\"assistant-turn-v1\",\"produced_at\":\"2026-08-27T00:00:00.000000Z\",\"provider\":\"openai\",\"receipt_hmac_b64\":\"x\",\"receipt_hmac_key_id\":\"x\",\"receipt_id\":\"00000000-0000-0000-0000-0000000001c4\",\"request_id\":\"00000000-0000-0000-0000-0000000001c5\",\"response_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"session_id\":\"00000000-0000-0000-0000-0000000001ca\",\"subject_id\":\"00000000-0000-0000-0000-0000000001c9\",\"turn_id\":\"00000000-0000-0000-0000-0000000001cb\"}",
+    "QwenEndpointAuthorityV1": "{\"authority_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"base_url\":\"https://fixture-qwen.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1\",\"endpoint_review_version\":1,\"endpoint_source_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"endpoint_source_url\":\"https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope\",\"evaluation_prompt_sha256\":\"4444444444444444444444444444444444444444444444444444444444444444\",\"evaluation_prompt_version\":\"x\",\"evaluation_report_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"evaluation_report_expires_at\":\"2026-08-27T00:00:05.000000Z\",\"expires_at\":\"2026-08-27T00:00:05.000000Z\",\"fx_effective_at\":\"2026-08-27T00:00:00.000000Z\",\"fx_expires_at\":\"2026-08-27T00:00:05.000000Z\",\"fx_micros_sgd_per_usd\":1,\"fx_record_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"fx_source\":\"x\",\"fx_source_sha256\":\"3333333333333333333333333333333333333333333333333333333333333333\",\"fx_version\":\"x\",\"model\":\"qwen3.7-plus\",\"owner_passkey_receipt_id\":\"00000000-0000-0000-0000-0000000001cc\",\"price_source_sha256\":\"2222222222222222222222222222222222222222222222222222222222222222\",\"price_source_url\":\"https://www.alibabacloud.com/help/en/model-studio/model-pricing\",\"pricing_schedule_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"pricing_version\":\"x\",\"region\":\"ap-southeast-1\",\"resolved_model_snapshot\":\"qwen3.7-plus-2026-05-26\",\"reviewed_at\":\"2026-08-27T00:00:00.000000Z\",\"schema_version\":\"tuntun.qwen-endpoint-authority.v1\",\"terms_review_version\":1,\"terms_reviewed_at\":\"2026-08-27T00:00:00.000000Z\",\"terms_source_sha256\":\"1111111111111111111111111111111111111111111111111111111111111111\",\"terms_source_url\":\"https://www.alibabacloud.com/help/en/model-studio/faq-about-alibaba-cloud-model-studio\",\"workspace_id\":\"fixture-qwen\",\"workspace_probe_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"workspace_probe_expires_at\":\"2026-08-27T00:00:05.000000Z\",\"workspace_probe_generation\":1,\"workspace_probe_receipt_id\":\"00000000-0000-0000-0000-0000000001cd\"}",
+    "QwenWorkspaceProbeReceiptV1": "{\"base_url\":\"https://fixture-qwen.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1\",\"expires_at\":\"2026-08-27T00:00:05.000000Z\",\"generation\":1,\"model\":\"qwen3.7-plus\",\"probe_kind\":\"authenticated_content_free_models_check\",\"probed_at\":\"2026-08-27T00:00:00.000000Z\",\"receipt_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"receipt_id\":\"00000000-0000-0000-0000-0000000001cf\",\"region\":\"ap-southeast-1\",\"resolved_model_snapshot\":\"qwen3.7-plus-2026-05-26\",\"schema_version\":\"tuntun.qwen-workspace-probe-receipt.v1\",\"workspace_id\":\"fixture-qwen\"}",
+    "RedactionReceipt": "{\"input_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"maximum_sensitivity\":\"public\",\"output_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"policy_version\":\"x\",\"purpose\":\"cloud_reasoning\",\"receipt_id\":\"00000000-0000-0000-0000-0000000001d0\",\"removed_categories\":[],\"removed_count\":0}",
+    "RouteAuthorization": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000001d3\",\"authorization_id\":\"00000000-0000-0000-0000-0000000001d1\",\"budget_reservation_id\":\"00000000-0000-0000-0000-0000000001da\",\"consent_receipt_ids\":[\"00000000-0000-0000-0000-0000000001d9\"],\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-0000000001d4\",\"max_input_bytes\":1,\"max_input_units\":1,\"maximum_sensitivity\":\"public\",\"model\":\"x\",\"privacy_receipt_id\":\"00000000-0000-0000-0000-0000000001d8\",\"provider\":\"openai\",\"purpose\":\"cloud_stt\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-0000000001d2\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-0000000001d6\",\"subject_id\":\"00000000-0000-0000-0000-0000000001d5\",\"turn_id\":\"00000000-0000-0000-0000-0000000001d7\"}",
+    "RouteAuthorizationRequest": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000001dc\",\"budget_reservation_id\":\"00000000-0000-0000-0000-0000000001e3\",\"consent_receipt_ids\":[\"00000000-0000-0000-0000-0000000001e2\"],\"household_id\":\"00000000-0000-0000-0000-0000000001dd\",\"max_input_bytes\":1,\"max_input_units\":1,\"maximum_sensitivity\":\"public\",\"model\":\"x\",\"privacy_receipt_id\":\"00000000-0000-0000-0000-0000000001e1\",\"provider\":\"openai\",\"purpose\":\"cloud_stt\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-0000000001db\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-0000000001df\",\"subject_id\":\"00000000-0000-0000-0000-0000000001de\",\"turn_id\":\"00000000-0000-0000-0000-0000000001e0\"}",
+    "RouteConsumption": "{\"attempt_id\":\"00000000-0000-0000-0000-0000000001e5\",\"consumed_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-0000000001e6\",\"input_bytes\":0,\"input_units\":0,\"model\":\"x\",\"provider\":\"openai\",\"purpose\":\"cloud_stt\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-0000000001e4\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-0000000001e8\",\"subject_id\":\"00000000-0000-0000-0000-0000000001e7\",\"turn_id\":\"00000000-0000-0000-0000-0000000001e9\"}",
     "SanitizedProviderMessage": "{\"content\":\"x\",\"role\":\"system\"}",
-    "SanitizedProviderRequest": "{\"allowed_tools\":[],\"max_output_tokens\":1,\"messages\":[{\"content\":\"x\",\"role\":\"system\"}],\"model\":\"fixture-model\",\"provider\":\"openai\",\"redaction_receipt_id\":\"00000000-0000-0000-0000-0000000001f2\",\"request_id\":\"00000000-0000-0000-0000-0000000001e8\",\"route\":{\"attempt_id\":\"00000000-0000-0000-0000-0000000001e9\",\"authorization_id\":\"00000000-0000-0000-0000-0000000001e7\",\"budget_reservation_id\":\"00000000-0000-0000-0000-0000000001f0\",\"consent_receipt_ids\":[\"00000000-0000-0000-0000-0000000001ef\"],\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-0000000001ea\",\"max_input_bytes\":1,\"max_input_units\":1,\"maximum_sensitivity\":\"public\",\"model\":\"fixture-model\",\"privacy_receipt_id\":\"00000000-0000-0000-0000-0000000001ee\",\"provider\":\"openai\",\"purpose\":\"cloud_reasoning\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-0000000001e8\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-0000000001ec\",\"subject_id\":\"00000000-0000-0000-0000-0000000001eb\",\"turn_id\":\"00000000-0000-0000-0000-0000000001ed\"},\"store\":false,\"timeout_ms\":1000}",
+    "SanitizedProviderRequest": "{\"allowed_tools\":[],\"max_output_tokens\":1,\"messages\":[{\"content\":\"x\",\"role\":\"system\"}],\"model\":\"fixture-model\",\"provider\":\"openai\",\"redaction_receipt_id\":\"00000000-0000-0000-0000-0000000001f5\",\"request_id\":\"00000000-0000-0000-0000-0000000001eb\",\"route\":{\"attempt_id\":\"00000000-0000-0000-0000-0000000001ec\",\"authorization_id\":\"00000000-0000-0000-0000-0000000001ea\",\"budget_reservation_id\":\"00000000-0000-0000-0000-0000000001f3\",\"consent_receipt_ids\":[\"00000000-0000-0000-0000-0000000001f2\"],\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-0000000001ed\",\"max_input_bytes\":1,\"max_input_units\":1,\"maximum_sensitivity\":\"public\",\"model\":\"fixture-model\",\"privacy_receipt_id\":\"00000000-0000-0000-0000-0000000001f1\",\"provider\":\"openai\",\"purpose\":\"cloud_reasoning\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-0000000001eb\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-0000000001ef\",\"subject_id\":\"00000000-0000-0000-0000-0000000001ee\",\"turn_id\":\"00000000-0000-0000-0000-0000000001f0\"},\"store\":false,\"timeout_ms\":1000}",
     "SanitizedToolReference": "{\"registered_name\":\"fixture.item\",\"schema_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"schema_version\":\"1.0\"}"
   },
   "examples": {
     "ProviderResponse": {
       "language": "en",
-      "provider_usage_receipt_id": "00000000-0000-0000-0000-0000000001c0",
-      "request_id": "00000000-0000-0000-0000-0000000001bf",
+      "provider_usage_receipt_id": "00000000-0000-0000-0000-0000000001c3",
+      "request_id": "00000000-0000-0000-0000-0000000001c2",
       "text": "x"
     },
     "ProviderResponseReceipt": {
-      "attempt_id": "00000000-0000-0000-0000-0000000001c3",
-      "authorization_id": "00000000-0000-0000-0000-0000000001c4",
-      "household_id": "00000000-0000-0000-0000-0000000001c5",
+      "attempt_id": "00000000-0000-0000-0000-0000000001c6",
+      "authorization_id": "00000000-0000-0000-0000-0000000001c7",
+      "household_id": "00000000-0000-0000-0000-0000000001c8",
       "model": "x",
       "output_schema_version": "assistant-turn-v1",
       "produced_at": "2026-08-27T00:00:00Z",
       "provider": "openai",
       "receipt_hmac_b64": "x",
       "receipt_hmac_key_id": "x",
-      "receipt_id": "00000000-0000-0000-0000-0000000001c1",
-      "request_id": "00000000-0000-0000-0000-0000000001c2",
+      "receipt_id": "00000000-0000-0000-0000-0000000001c4",
+      "request_id": "00000000-0000-0000-0000-0000000001c5",
       "response_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "session_id": "00000000-0000-0000-0000-0000000001c7",
-      "subject_id": "00000000-0000-0000-0000-0000000001c6",
-      "turn_id": "00000000-0000-0000-0000-0000000001c8"
+      "session_id": "00000000-0000-0000-0000-0000000001ca",
+      "subject_id": "00000000-0000-0000-0000-0000000001c9",
+      "turn_id": "00000000-0000-0000-0000-0000000001cb"
     },
     "QwenEndpointAuthorityV1": {
       "authority_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "base_url": "https://fixture-qwen.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
       "endpoint_review_version": 1,
       "endpoint_source_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
@@ -64,21 +64,21 @@
       "fx_micros_sgd_per_usd": 1,
       "fx_record_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "fx_source": "x",
       "fx_source_sha256": "3333333333333333333333333333333333333333333333333333333333333333",
       "fx_version": "x",
       "model": "qwen3.7-plus",
-      "owner_passkey_receipt_id": "00000000-0000-0000-0000-0000000001c9",
+      "owner_passkey_receipt_id": "00000000-0000-0000-0000-0000000001cc",
       "price_source_sha256": "2222222222222222222222222222222222222222222222222222222222222222",
       "price_source_url": "https://www.alibabacloud.com/help/en/model-studio/model-pricing",
       "pricing_schedule_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "pricing_version": "x",
       "region": "ap-southeast-1",
       "resolved_model_snapshot": "qwen3.7-plus-2026-05-26",
@@ -89,177 +89,177 @@
       "terms_source_sha256": "1111111111111111111111111111111111111111111111111111111111111111",
       "terms_source_url": "https://www.alibabacloud.com/help/en/model-studio/faq-about-alibaba-cloud-model-studio",
       "workspace_id": "fixture-qwen",
       "workspace_probe_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "workspace_probe_expires_at": "2026-08-27T00:00:05Z",
       "workspace_probe_generation": 1,
-      "workspace_probe_receipt_id": "00000000-0000-0000-0000-0000000001ca"
+      "workspace_probe_receipt_id": "00000000-0000-0000-0000-0000000001cd"
     },
     "QwenWorkspaceProbeReceiptV1": {
       "base_url": "https://fixture-qwen.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
       "expires_at": "2026-08-27T00:00:05Z",
       "generation": 1,
       "model": "qwen3.7-plus",
       "probe_kind": "authenticated_content_free_models_check",
       "probed_at": "2026-08-27T00:00:00Z",
       "receipt_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "receipt_id": "00000000-0000-0000-0000-0000000001cc",
+      "receipt_id": "00000000-0000-0000-0000-0000000001cf",
       "region": "ap-southeast-1",
       "resolved_model_snapshot": "qwen3.7-plus-2026-05-26",
       "schema_version": "tuntun.qwen-workspace-probe-receipt.v1",
       "workspace_id": "fixture-qwen"
     },
     "RedactionReceipt": {
       "input_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "maximum_sensitivity": "public",
       "output_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "policy_version": "x",
       "purpose": "cloud_reasoning",
-      "receipt_id": "00000000-0000-0000-0000-0000000001cd",
+      "receipt_id": "00000000-0000-0000-0000-0000000001d0",
       "removed_categories": [],
       "removed_count": 0
     },
     "RouteAuthorization": {
-      "attempt_id": "00000000-0000-0000-0000-0000000001d0",
-      "authorization_id": "00000000-0000-0000-0000-0000000001ce",
-      "budget_reservation_id": "00000000-0000-0000-0000-0000000001d7",
+      "attempt_id": "00000000-0000-0000-0000-0000000001d3",
+      "authorization_id": "00000000-0000-0000-0000-0000000001d1",
+      "budget_reservation_id": "00000000-0000-0000-0000-0000000001da",
       "consent_receipt_ids": [
-        "00000000-0000-0000-0000-0000000001d6"
+        "00000000-0000-0000-0000-0000000001d9"
       ],
       "expires_at": "2026-08-27T00:00:00Z",
-      "household_id": "00000000-0000-0000-0000-0000000001d1",
+      "household_id": "00000000-0000-0000-0000-0000000001d4",
       "max_input_bytes": 1,
       "max_input_units": 1,
       "maximum_sensitivity": "public",
       "model": "x",
-      "privacy_receipt_id": "00000000-0000-0000-0000-0000000001d5",
+      "privacy_receipt_id": "00000000-0000-0000-0000-0000000001d8",
       "provider": "openai",
       "purpose": "cloud_stt",
       "qwen_fallback_claim_id": null,
       "request_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "request_id": "00000000-0000-0000-0000-0000000001cf",
+      "request_id": "00000000-0000-0000-0000-0000000001d2",
       "sanitized_input_commitment": null,
-      "session_id": "00000000-0000-0000-0000-0000000001d3",
-      "subject_id": "00000000-0000-0000-0000-0000000001d2",
-      "turn_id": "00000000-0000-0000-0000-0000000001d4"
+      "session_id": "00000000-0000-0000-0000-0000000001d6",
+      "subject_id": "00000000-0000-0000-0000-0000000001d5",
+      "turn_id": "00000000-0000-0000-0000-0000000001d7"
     },
     "RouteAuthorizationRequest": {
-      "attempt_id": "00000000-0000-0000-0000-0000000001d9",
-      "budget_reservation_id": "00000000-0000-0000-0000-0000000001e0",
+      "attempt_id": "00000000-0000-0000-0000-0000000001dc",
+      "budget_reservation_id": "00000000-0000-0000-0000-0000000001e3",
       "consent_receipt_ids": [
-        "00000000-0000-0000-0000-0000000001df"
+        "00000000-0000-0000-0000-0000000001e2"
       ],
-      "household_id": "00000000-0000-0000-0000-0000000001da",
+      "household_id": "00000000-0000-0000-0000-0000000001dd",
       "max_input_bytes": 1,
       "max_input_units": 1,
       "maximum_sensitivity": "public",
       "model": "x",
-      "privacy_receipt_id": "00000000-0000-0000-0000-0000000001de",
+      "privacy_receipt_id": "00000000-0000-0000-0000-0000000001e1",
       "provider": "openai",
       "purpose": "cloud_stt",
       "qwen_fallback_claim_id": null,
       "request_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "request_id": "00000000-0000-0000-0000-0000000001d8",
+      "request_id": "00000000-0000-0000-0000-0000000001db",
       "sanitized_input_commitment": null,
-      "session_id": "00000000-0000-0000-0000-0000000001dc",
-      "subject_id": "00000000-0000-0000-0000-0000000001db",
-      "turn_id": "00000000-0000-0000-0000-0000000001dd"
+      "session_id": "00000000-0000-0000-0000-0000000001df",
+      "subject_id": "00000000-0000-0000-0000-0000000001de",
+      "turn_id": "00000000-0000-0000-0000-0000000001e0"
     },
     "RouteConsumption": {
-      "attempt_id": "00000000-0000-0000-0000-0000000001e2",
+      "attempt_id": "00000000-0000-0000-0000-0000000001e5",
       "consumed_at": "2026-08-27T00:00:00Z",
-      "household_id": "00000000-0000-0000-0000-0000000001e3",
+      "household_id": "00000000-0000-0000-0000-0000000001e6",
       "input_bytes": 0,
       "input_units": 0,
       "model": "x",
       "provider": "openai",
       "purpose": "cloud_stt",
       "qwen_fallback_claim_id": null,
       "request_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "request_id": "00000000-0000-0000-0000-0000000001e1",
+      "request_id": "00000000-0000-0000-0000-0000000001e4",
       "sanitized_input_commitment": null,
-      "session_id": "00000000-0000-0000-0000-0000000001e5",
-      "subject_id": "00000000-0000-0000-0000-0000000001e4",
-      "turn_id": "00000000-0000-0000-0000-0000000001e6"
+      "session_id": "00000000-0000-0000-0000-0000000001e8",
+      "subject_id": "00000000-0000-0000-0000-0000000001e7",
+      "turn_id": "00000000-0000-0000-0000-0000000001e9"
     },
     "SanitizedProviderMessage": {
       "content": "x",
       "role": "system"
     },
     "SanitizedProviderRequest": {
       "allowed_tools": [],
       "max_output_tokens": 1,
       "messages": [
         {
           "content": "x",
           "role": "system"
         }
       ],
       "model": "fixture-model",
       "provider": "openai",
-      "redaction_receipt_id": "00000000-0000-0000-0000-0000000001f2",
-      "request_id": "00000000-0000-0000-0000-0000000001e8",
+      "redaction_receipt_id": "00000000-0000-0000-0000-0000000001f5",
+      "request_id": "00000000-0000-0000-0000-0000000001eb",
       "route": {
-        "attempt_id": "00000000-0000-0000-0000-0000000001e9",
-        "authorization_id": "00000000-0000-0000-0000-0000000001e7",
-        "budget_reservation_id": "00000000-0000-0000-0000-0000000001f0",
+        "attempt_id": "00000000-0000-0000-0000-0000000001ec",
+        "authorization_id": "00000000-0000-0000-0000-0000000001ea",
+        "budget_reservation_id": "00000000-0000-0000-0000-0000000001f3",
         "consent_receipt_ids": [
-          "00000000-0000-0000-0000-0000000001ef"
+          "00000000-0000-0000-0000-0000000001f2"
         ],
         "expires_at": "2026-08-27T00:00:00Z",
-        "household_id": "00000000-0000-0000-0000-0000000001ea",
+        "household_id": "00000000-0000-0000-0000-0000000001ed",
         "max_input_bytes": 1,
         "max_input_units": 1,
         "maximum_sensitivity": "public",
         "model": "fixture-model",
-        "privacy_receipt_id": "00000000-0000-0000-0000-0000000001ee",
+        "privacy_receipt_id": "00000000-0000-0000-0000-0000000001f1",
         "provider": "openai",
         "purpose": "cloud_reasoning",
         "qwen_fallback_claim_id": null,
         "request_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
-        "request_id": "00000000-0000-0000-0000-0000000001e8",
+        "request_id": "00000000-0000-0000-0000-0000000001eb",
         "sanitized_input_commitment": null,
-        "session_id": "00000000-0000-0000-0000-0000000001ec",
-        "subject_id": "00000000-0000-0000-0000-0000000001eb",
-        "turn_id": "00000000-0000-0000-0000-0000000001ed"
+        "session_id": "00000000-0000-0000-0000-0000000001ef",
+        "subject_id": "00000000-0000-0000-0000-0000000001ee",
+        "turn_id": "00000000-0000-0000-0000-0000000001f0"
       },
       "store": false,
       "timeout_ms": 1000
     },
     "SanitizedToolReference": {
       "registered_name": "fixture.item",
       "schema_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="

## packages/contracts/fixtures/v1/reachy.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/reachy.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/reachy.json
index 9d473d0..32b9561 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/reachy.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/reachy.json
@@ -1,48 +1,48 @@
 {
   "canonical_examples": {
-    "CameraWindowGrant": "{\"action_name\":\"identity.enroll\",\"device_id\":\"00000000-0000-0000-0000-000000000200\",\"expires_at\":\"2026-08-27T00:00:05.000000Z\",\"grant_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"grant_id\":\"00000000-0000-0000-0000-0000000001fe\",\"household_id\":\"00000000-0000-0000-0000-0000000001ff\",\"issued_at\":\"2026-08-27T00:00:00.000000Z\",\"max_frame_bytes\":1024,\"max_frames\":2,\"max_frames_per_second\":1,\"max_total_bytes\":2048,\"purpose\":\"explicit_enrollment\",\"session_id\":\"00000000-0000-0000-0000-000000000201\",\"subject_id\":\"00000000-0000-0000-0000-0000000001fd\",\"turn_id\":\"00000000-0000-0000-0000-000000000202\"}",
+    "CameraWindowGrant": "{\"action_name\":\"identity.enroll\",\"device_id\":\"00000000-0000-0000-0000-000000000203\",\"expires_at\":\"2026-08-27T00:00:05.000000Z\",\"grant_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"grant_id\":\"00000000-0000-0000-0000-000000000201\",\"household_id\":\"00000000-0000-0000-0000-000000000202\",\"issued_at\":\"2026-08-27T00:00:00.000000Z\",\"max_frame_bytes\":1024,\"max_frames\":2,\"max_frames_per_second\":1,\"max_total_bytes\":2048,\"purpose\":\"explicit_enrollment\",\"session_id\":\"00000000-0000-0000-0000-000000000204\",\"subject_id\":\"00000000-0000-0000-0000-000000000200\",\"turn_id\":\"00000000-0000-0000-0000-000000000205\"}",
     "CoreTimeProofV1": "{\"authority_health_generation\":1,\"core_utc\":\"2026-08-27T00:00:00.000000Z\",\"endpoint_generation\":1,\"request_nonce_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\",\"schema_version\":\"tuntun.core-time-proof.v1\",\"signature_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==\",\"signing_key_id\":\"ed25519:fixture:v1\",\"time_sequence\":1}",
     "CoreTimeRequestV1": "{\"request_nonce_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\",\"schema_version\":\"tuntun.core-time-request.v1\"}",
     "ReachyAcceptedCapabilityV1": "{\"acceptance_receipt_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"capability_report_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"daemon_version\":\"1.2.3\",\"python_abi\":\"cp311\",\"python_executable\":\"/venvs/apps_venv/bin/python3\",\"python_version\":\"3.11\",\"runtime_inventory_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"sdk_version\":\"1.2.3\",\"selected_wheel_tag\":\"py3-none-any\",\"ssh_username\":\"tuntunops\",\"target_tag_set_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\"}",
     "ReachyAssistantInventoryV1": "{\"managed_app_ids\":[],\"recovery_hook_ids\":[],\"schema_version\":\"tuntun.reachy-assistant-inventory.v1\"}",
-    "ReachyBootIdentityV1": "{\"boot_uuid\":\"00000000-0000-0000-0000-000000000204\",\"commissioning_generation\":1,\"schema_version\":\"tuntun.reachy-boot-identity.v1\"}",
-    "ReachyCommand": "{\"command_id\":\"00000000-0000-0000-0000-000000000205\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"gesture_id\":null,\"kind\":\"state\",\"media_stream_id\":null,\"state\":\"idle\",\"turn_id\":\"00000000-0000-0000-0000-000000000206\"}",
+    "ReachyBootIdentityV1": "{\"boot_uuid\":\"00000000-0000-0000-0000-000000000207\",\"commissioning_generation\":1,\"schema_version\":\"tuntun.reachy-boot-identity.v1\"}",
+    "ReachyCommand": "{\"command_id\":\"00000000-0000-0000-0000-000000000208\",\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"gesture_id\":null,\"kind\":\"state\",\"media_stream_id\":null,\"state\":\"idle\",\"turn_id\":\"00000000-0000-0000-0000-000000000209\"}",
     "ReachyHealth": "{\"daemon_connected\":false,\"queue_depth\":0,\"state\":\"booting\"}",
-    "ReachyNetworkCountersV1": "{\"boot_uuid\":\"00000000-0000-0000-0000-000000000207\",\"commissioning_generation\":1,\"counter_epoch\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"cumulative_package_download_dns_or_connect_count\":0,\"firewall_generation\":1,\"sample_sequence\":1,\"schema_version\":\"tuntun.reachy-network-counters.v1\"}",
+    "ReachyNetworkCountersV1": "{\"boot_uuid\":\"00000000-0000-0000-0000-00000000020a\",\"commissioning_generation\":1,\"counter_epoch\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"cumulative_package_download_dns_or_connect_count\":0,\"firewall_generation\":1,\"sample_sequence\":1,\"schema_version\":\"tuntun.reachy-network-counters.v1\"}",
     "ReachyOperatorStateV1": "{\"accepted_capability\":{\"acceptance_receipt_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"capability_report_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"daemon_version\":\"1.2.3\",\"python_abi\":\"cp311\",\"python_executable\":\"/venvs/apps_venv/bin/python3\",\"python_version\":\"3.11\",\"runtime_inventory_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"sdk_version\":\"1.2.3\",\"selected_wheel_tag\":\"py3-none-any\",\"ssh_username\":\"tuntunops\",\"target_tag_set_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\"},\"commissioning_generation\":1,\"commissioning_state_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"core_ipv4\":\"192.168.10.10\",\"dhcp_receipt_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"pinned_ssh_host_key_sha256\":\"0000000000000000000000000000000000000000000000000000000000000000\",\"reachy_ipv4\":\"192.168.10.20\",\"schema_version\":\"tuntun.reachy-operator-state.v1\",\"ssh_username\":\"tuntunops\"}",
-    "ReachyReceipt": "{\"accepted\":false,\"command_id\":\"00000000-0000-0000-0000-000000000208\",\"reason_code\":\"x\"}",
-    "SafetyReceipt": "{\"buffers_cleared\":false,\"motion_stopped\":false,\"playback_stopped\":false,\"turn_id\":\"00000000-0000-0000-0000-000000000209\"}",
-    "StopAllReceiptBundleV1": "{\"command_receipt\":{\"accepted\":false,\"command_id\":\"00000000-0000-0000-0000-00000000020a\",\"reason_code\":\"x\"},\"safety_receipt\":{\"buffers_cleared\":false,\"motion_stopped\":false,\"playback_stopped\":false,\"turn_id\":\"00000000-0000-0000-0000-00000000020b\"},\"schema_version\":\"tuntun.reachy-stop-all-receipts.v1\"}",
-    "StopSignal": "{\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"signal_id\":\"00000000-0000-0000-0000-00000000020c\",\"source\":\"edge_keyword\"}"
+    "ReachyReceipt": "{\"accepted\":false,\"command_id\":\"00000000-0000-0000-0000-00000000020b\",\"reason_code\":\"x\"}",
+    "SafetyReceipt": "{\"buffers_cleared\":false,\"motion_stopped\":false,\"playback_stopped\":false,\"turn_id\":\"00000000-0000-0000-0000-00000000020c\"}",
+    "StopAllReceiptBundleV1": "{\"command_receipt\":{\"accepted\":false,\"command_id\":\"00000000-0000-0000-0000-00000000020d\",\"reason_code\":\"x\"},\"safety_receipt\":{\"buffers_cleared\":false,\"motion_stopped\":false,\"playback_stopped\":false,\"turn_id\":\"00000000-0000-0000-0000-00000000020e\"},\"schema_version\":\"tuntun.reachy-stop-all-receipts.v1\"}",
+    "StopSignal": "{\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"signal_id\":\"00000000-0000-0000-0000-00000000020f\",\"source\":\"edge_keyword\"}"
   },
   "examples": {
     "CameraWindowGrant": {
       "action_name": "identity.enroll",
-      "device_id": "00000000-0000-0000-0000-000000000200",
+      "device_id": "00000000-0000-0000-0000-000000000203",
       "expires_at": "2026-08-27T00:00:05Z",
       "grant_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "grant_id": "00000000-0000-0000-0000-0000000001fe",
-      "household_id": "00000000-0000-0000-0000-0000000001ff",
+      "grant_id": "00000000-0000-0000-0000-000000000201",
+      "household_id": "00000000-0000-0000-0000-000000000202",
       "issued_at": "2026-08-27T00:00:00Z",
       "max_frame_bytes": 1024,
       "max_frames": 2,
       "max_frames_per_second": 1,
       "max_total_bytes": 2048,
       "purpose": "explicit_enrollment",
-      "session_id": "00000000-0000-0000-0000-000000000201",
-      "subject_id": "00000000-0000-0000-0000-0000000001fd",
-      "turn_id": "00000000-0000-0000-0000-000000000202"
+      "session_id": "00000000-0000-0000-0000-000000000204",
+      "subject_id": "00000000-0000-0000-0000-000000000200",
+      "turn_id": "00000000-0000-0000-0000-000000000205"
     },
     "CoreTimeProofV1": {
       "authority_health_generation": 1,
       "core_utc": "2026-08-27T00:00:00Z",
       "endpoint_generation": 1,
       "request_nonce_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
       "schema_version": "tuntun.core-time-proof.v1",
       "signature_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==",
       "signing_key_id": "ed25519:fixture:v1",
       "time_sequence": 1
@@ -63,40 +63,40 @@
       "selected_wheel_tag": "py3-none-any",
       "ssh_username": "tuntunops",
       "target_tag_set_sha256": "0000000000000000000000000000000000000000000000000000000000000000"
     },
     "ReachyAssistantInventoryV1": {
       "managed_app_ids": [],
       "recovery_hook_ids": [],
       "schema_version": "tuntun.reachy-assistant-inventory.v1"
     },
     "ReachyBootIdentityV1": {
-      "boot_uuid": "00000000-0000-0000-0000-000000000204",
+      "boot_uuid": "00000000-0000-0000-0000-000000000207",
       "commissioning_generation": 1,
       "schema_version": "tuntun.reachy-boot-identity.v1"
     },
     "ReachyCommand": {
-      "command_id": "00000000-0000-0000-0000-000000000205",
+      "command_id": "00000000-0000-0000-0000-000000000208",
       "expires_at": "2026-08-27T00:00:00Z",
       "gesture_id": null,
       "kind": "state",
       "media_stream_id": null,
       "state": "idle",
-      "turn_id": "00000000-0000-0000-0000-000000000206"
+      "turn_id": "00000000-0000-0000-0000-000000000209"
     },
     "ReachyHealth": {
       "daemon_connected": false,
       "queue_depth": 0,
       "state": "booting"
     },
     "ReachyNetworkCountersV1": {
-      "boot_uuid": "00000000-0000-0000-0000-000000000207",
+      "boot_uuid": "00000000-0000-0000-0000-00000000020a",
       "commissioning_generation": 1,
       "counter_epoch": "0000000000000000000000000000000000000000000000000000000000000000",
       "cumulative_package_download_dns_or_connect_count": 0,
       "firewall_generation": 1,
       "sample_sequence": 1,
       "schema_version": "tuntun.reachy-network-counters.v1"
     },
     "ReachyOperatorStateV1": {
       "accepted_capability": {
         "acceptance_receipt_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
@@ -115,41 +115,41 @@
       "commissioning_state_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
       "core_ipv4": "192.168.10.10",
       "dhcp_receipt_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
       "pinned_ssh_host_key_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
       "reachy_ipv4": "192.168.10.20",
       "schema_version": "tuntun.reachy-operator-state.v1",
       "ssh_username": "tuntunops"
     },
     "ReachyReceipt": {
       "accepted": false,
-      "command_id": "00000000-0000-0000-0000-000000000208",
+      "command_id": "00000000-0000-0000-0000-00000000020b",
       "reason_code": "x"
     },
     "SafetyReceipt": {
       "buffers_cleared": false,
       "motion_stopped": false,
       "playback_stopped": false,
-      "turn_id": "00000000-0000-0000-0000-000000000209"
+      "turn_id": "00000000-0000-0000-0000-00000000020c"
     },
     "StopAllReceiptBundleV1": {
       "command_receipt": {
         "accepted": false,
-        "command_id": "00000000-0000-0000-0000-00000000020a",
+        "command_id": "00000000-0000-0000-0000-00000000020d",
         "reason_code": "x"
       },
       "safety_receipt": {
         "buffers_cleared": false,
         "motion_stopped": false,
         "playback_stopped": false,
-        "turn_id": "00000000-0000-0000-0000-00000000020b"
+        "turn_id": "00000000-0000-0000-0000-00000000020e"
       },
       "schema_version": "tuntun.reachy-stop-all-receipts.v1"
     },
     "StopSignal": {
       "occurred_at": "2026-08-27T00:00:00Z",
-      "signal_id": "00000000-0000-0000-0000-00000000020c",
+      "signal_id": "00000000-0000-0000-0000-00000000020f",
       "source": "edge_keyword"
     }
   },
   "schema_version": "1.0"
 }

## packages/contracts/fixtures/v1/release_preflight.json

(unchanged)

## packages/contracts/fixtures/v1/search.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/search.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/search.json
index 95616f9..aaa5a42 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/search.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/search.json
@@ -1,24 +1,24 @@
 {
   "canonical_examples": {
     "CitationInspection": "{\"citation_id\":\"citation_fixture_001\",\"display_url\":\"https://example.com/tuntun-search-fixture\",\"expires_at\":\"2026-08-27T00:10:00.000000Z\",\"inspected_at\":\"2026-08-27T00:00:00.000000Z\",\"schema_version\":\"1.0\",\"status\":\"validated_copy_only\"}",
     "NormalizedSearchExcerpt": "{\"citation_id\":\"citation_fixture_001\",\"domain_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"normalized_text\":\"Synthetic normalized excerpt.\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"schema_version\":\"1.0\",\"source_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"valid_until\":\"2026-08-27T00:10:00.000000Z\"}",
-    "SanitizedSearchRequest": "{\"experimental_parent_capability_id\":null,\"freshness_need\":\"current\",\"locale\":\"en\",\"mode\":\"controlled\",\"pass_number\":1,\"query_fragment\":\"synthetic weather lookup\",\"result_cap\":8,\"route_authorization_id\":\"00000000-0000-0000-0000-00000000020d\",\"route_consumption\":{\"attempt_id\":\"00000000-0000-0000-0000-000000000211\",\"budget_reservation_id\":\"00000000-0000-0000-0000-000000000212\",\"consumed_at\":\"2026-08-27T00:00:00.000000Z\",\"consumption_receipt_id\":\"00000000-0000-0000-0000-00000000020f\",\"experimental_parent_capability_id\":null,\"expires_at\":\"2026-08-27T00:00:30.000000Z\",\"mode\":\"controlled\",\"pass_number\":1,\"provider_call_id\":\"00000000-0000-0000-0000-000000000215\",\"request_id\":\"00000000-0000-0000-0000-000000000210\",\"route_authorization_id\":\"00000000-0000-0000-0000-00000000020d\",\"schema_version\":\"1.0\"},\"schema_version\":\"1.0\",\"turn_id\":\"00000000-0000-0000-0000-000000000219\"}",
+    "SanitizedSearchRequest": "{\"experimental_parent_capability_id\":null,\"freshness_need\":\"current\",\"locale\":\"en\",\"mode\":\"controlled\",\"pass_number\":1,\"query_fragment\":\"synthetic weather lookup\",\"result_cap\":8,\"route_authorization_id\":\"00000000-0000-0000-0000-000000000210\",\"route_consumption\":{\"attempt_id\":\"00000000-0000-0000-0000-000000000214\",\"budget_reservation_id\":\"00000000-0000-0000-0000-000000000215\",\"consumed_at\":\"2026-08-27T00:00:00.000000Z\",\"consumption_receipt_id\":\"00000000-0000-0000-0000-000000000212\",\"experimental_parent_capability_id\":null,\"expires_at\":\"2026-08-27T00:00:30.000000Z\",\"mode\":\"controlled\",\"pass_number\":1,\"provider_call_id\":\"00000000-0000-0000-0000-000000000218\",\"request_id\":\"00000000-0000-0000-0000-000000000213\",\"route_authorization_id\":\"00000000-0000-0000-0000-000000000210\",\"schema_version\":\"1.0\"},\"schema_version\":\"1.0\",\"turn_id\":\"00000000-0000-0000-0000-00000000021c\"}",
     "SearchAnswer": "{\"answer_text\":\"Synthetic fixture answer.\",\"citation_ids\":[\"citation_fixture_001\"],\"schema_version\":\"1.0\"}",
-    "SearchFirstPassResult": "{\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"response_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"route_authorization_id\":\"00000000-0000-0000-0000-000000000227\",\"schema_version\":\"1.0\",\"sources\":[{\"cited_text\":\"Synthetic excerpt used only for contract fixtures.\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"schema_version\":\"1.0\",\"source_url\":\"https://example.com/tuntun-search-fixture\",\"title\":\"Synthetic fixture source\"}],\"turn_id\":\"00000000-0000-0000-0000-00000000022d\"}",
+    "SearchFirstPassResult": "{\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"response_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"route_authorization_id\":\"00000000-0000-0000-0000-00000000022a\",\"schema_version\":\"1.0\",\"sources\":[{\"cited_text\":\"Synthetic excerpt used only for contract fixtures.\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"schema_version\":\"1.0\",\"source_url\":\"https://example.com/tuntun-search-fixture\",\"title\":\"Synthetic fixture source\"}],\"turn_id\":\"00000000-0000-0000-0000-000000000230\"}",
     "SearchModeSummaryV1": "{\"controlled_available\":true,\"experimental_available\":false,\"experimental_expires_at\":null,\"pass_cap\":1,\"reason_code\":\"controlled_web_search_available\",\"schema_version\":\"1.0\",\"source_cap\":8,\"web_mode\":\"controlled\"}",
-    "SearchReceipt": "{\"actual_cost_micro_sgd\":1,\"budget_reservation_ids\":[\"00000000-0000-0000-0000-00000000023b\"],\"budget_settlement_ids\":[\"00000000-0000-0000-0000-00000000023d\"],\"citation_count\":1,\"decision_code\":\"answered_with_citations\",\"mode\":\"controlled\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"pass_count\":1,\"provider_id\":\"openai\",\"provider_review_version\":\"openai-web-search-2026-08-27\",\"receipt_id\":\"00000000-0000-0000-0000-00000000023e\",\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"result_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"route_authorization_ids\":[\"00000000-0000-0000-0000-000000000233\"],\"schema_version\":\"1.0\",\"source_count\":1,\"source_set_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"turn_id\":\"00000000-0000-0000-0000-000000000239\"}",
-    "SearchRouteAuthorization": "{\"attempt_id\":\"00000000-0000-0000-0000-000000000246\",\"budget_reservation_id\":\"00000000-0000-0000-0000-00000000024c\",\"citation_review_version\":\"citation-copy-only-v1\",\"consent_generation\":1,\"consent_receipt_id\":\"00000000-0000-0000-0000-00000000024b\",\"experimental_parent_capability_id\":null,\"expires_at\":\"2026-08-27T00:00:30.000000Z\",\"household_id\":\"00000000-0000-0000-0000-000000000247\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000024d\",\"issued_at\":\"2026-08-27T00:00:00.000000Z\",\"model\":\"gpt-5.6-sol\",\"pass_cap\":1,\"pass_number\":1,\"policy_version\":\"adult-web-search-v1\",\"pricing_version\":\"openai-web-search-2026-08-27\",\"privacy_generation\":1,\"provider\":\"openai\",\"provider_review_version\":\"openai-web-search-2026-08-27\",\"purpose\":\"web_search\",\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-000000000245\",\"route_authorization_id\":\"00000000-0000-0000-0000-000000000244\",\"schema_version\":\"1.0\",\"session_id\":\"00000000-0000-0000-0000-000000000249\",\"source_cap\":8,\"subject_authority_generation\":1,\"subject_id\":\"00000000-0000-0000-0000-000000000248\",\"turn_id\":\"00000000-0000-0000-0000-00000000024a\"}",
-    "SearchRouteConsumptionClaim": "{\"attempt_id\":\"00000000-0000-0000-0000-00000000025b\",\"budget_reservation_id\":\"00000000-0000-0000-0000-00000000025c\",\"consumed_at\":\"2026-08-27T00:00:00.000000Z\",\"consumption_receipt_id\":\"00000000-0000-0000-0000-000000000259\",\"experimental_parent_capability_id\":null,\"expires_at\":\"2026-08-27T00:00:30.000000Z\",\"mode\":\"controlled\",\"pass_number\":1,\"provider_call_id\":\"00000000-0000-0000-0000-00000000025f\",\"request_id\":\"00000000-0000-0000-0000-00000000025a\",\"route_authorization_id\":\"00000000-0000-0000-0000-000000000258\",\"schema_version\":\"1.0\"}",
+    "SearchReceipt": "{\"actual_cost_micro_sgd\":1,\"budget_reservation_ids\":[\"00000000-0000-0000-0000-00000000023e\"],\"budget_settlement_ids\":[\"00000000-0000-0000-0000-000000000240\"],\"citation_count\":1,\"decision_code\":\"answered_with_citations\",\"mode\":\"controlled\",\"occurred_at\":\"2026-08-27T00:00:00.000000Z\",\"pass_count\":1,\"provider_id\":\"openai\",\"provider_review_version\":\"openai-web-search-2026-08-27\",\"receipt_id\":\"00000000-0000-0000-0000-000000000241\",\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"result_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"route_authorization_ids\":[\"00000000-0000-0000-0000-000000000236\"],\"schema_version\":\"1.0\",\"source_count\":1,\"source_set_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"turn_id\":\"00000000-0000-0000-0000-00000000023c\"}",
+    "SearchRouteAuthorization": "{\"attempt_id\":\"00000000-0000-0000-0000-000000000249\",\"budget_reservation_id\":\"00000000-0000-0000-0000-00000000024f\",\"citation_review_version\":\"citation-copy-only-v1\",\"consent_generation\":1,\"consent_receipt_id\":\"00000000-0000-0000-0000-00000000024e\",\"experimental_parent_capability_id\":null,\"expires_at\":\"2026-08-27T00:00:30.000000Z\",\"household_id\":\"00000000-0000-0000-0000-00000000024a\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000250\",\"issued_at\":\"2026-08-27T00:00:00.000000Z\",\"model\":\"gpt-5.6-sol\",\"pass_cap\":1,\"pass_number\":1,\"policy_version\":\"adult-web-search-v1\",\"pricing_version\":\"openai-web-search-2026-08-27\",\"privacy_generation\":1,\"provider\":\"openai\",\"provider_review_version\":\"openai-web-search-2026-08-27\",\"purpose\":\"web_search\",\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-000000000248\",\"route_authorization_id\":\"00000000-0000-0000-0000-000000000247\",\"schema_version\":\"1.0\",\"session_id\":\"00000000-0000-0000-0000-00000000024c\",\"source_cap\":8,\"subject_authority_generation\":1,\"subject_id\":\"00000000-0000-0000-0000-00000000024b\",\"turn_id\":\"00000000-0000-0000-0000-00000000024d\"}",
+    "SearchRouteConsumptionClaim": "{\"attempt_id\":\"00000000-0000-0000-0000-00000000025e\",\"budget_reservation_id\":\"00000000-0000-0000-0000-00000000025f\",\"consumed_at\":\"2026-08-27T00:00:00.000000Z\",\"consumption_receipt_id\":\"00000000-0000-0000-0000-00000000025c\",\"experimental_parent_capability_id\":null,\"expires_at\":\"2026-08-27T00:00:30.000000Z\",\"mode\":\"controlled\",\"pass_number\":1,\"provider_call_id\":\"00000000-0000-0000-0000-000000000262\",\"request_id\":\"00000000-0000-0000-0000-00000000025d\",\"route_authorization_id\":\"00000000-0000-0000-0000-00000000025b\",\"schema_version\":\"1.0\"}",
     "SearchSourceCandidate": "{\"cited_text\":\"Synthetic excerpt used only for contract fixtures.\",\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"schema_version\":\"1.0\",\"source_url\":\"https://example.com/tuntun-search-fixture\",\"title\":\"Synthetic fixture source\"}",
-    "SearchStatusV1": "{\"actual_cost_micro_sgd\":1,\"citation_status\":\"validated\",\"cloud_state\":\"ONLINE_ALLOWED\",\"health\":\"healthy\",\"latest_receipt_id\":\"00000000-0000-0000-0000-000000000263\",\"mode\":{\"controlled_available\":true,\"experimental_available\":false,\"experimental_expires_at\":null,\"pass_cap\":1,\"reason_code\":\"controlled_web_search_available\",\"schema_version\":\"1.0\",\"source_cap\":8,\"web_mode\":\"controlled\"},\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"pricing_version\":\"openai-web-search-2026-08-27\",\"provider_review_age_seconds\":1,\"provider_review_version\":\"openai-web-search-2026-08-27\",\"reserved_cost_micro_sgd\":1,\"schema_version\":\"1.0\",\"search_tool_version\":\"controlled-web-v1\",\"valid_until\":\"2026-08-27T00:10:00.000000Z\"}",
-    "WebModeDecision": "{\"cloud_state\":\"ONLINE_ALLOWED\",\"reason_code\":\"controlled_web_search_available\",\"reasoning_route_allowed\":true,\"schema_version\":\"1.0\",\"search_authorization\":{\"attempt_id\":\"00000000-0000-0000-0000-000000000267\",\"budget_reservation_id\":\"00000000-0000-0000-0000-00000000026d\",\"citation_review_version\":\"citation-copy-only-v1\",\"consent_generation\":1,\"consent_receipt_id\":\"00000000-0000-0000-0000-00000000026c\",\"experimental_parent_capability_id\":null,\"expires_at\":\"2026-08-27T00:00:30.000000Z\",\"household_id\":\"00000000-0000-0000-0000-000000000268\",\"idempotency_key\":\"00000000-0000-0000-0000-00000000026e\",\"issued_at\":\"2026-08-27T00:00:00.000000Z\",\"model\":\"gpt-5.6-sol\",\"pass_cap\":1,\"pass_number\":1,\"policy_version\":\"adult-web-search-v1\",\"pricing_version\":\"openai-web-search-2026-08-27\",\"privacy_generation\":1,\"provider\":\"openai\",\"provider_review_version\":\"openai-web-search-2026-08-27\",\"purpose\":\"web_search\",\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-000000000266\",\"route_authorization_id\":\"00000000-0000-0000-0000-000000000265\",\"schema_version\":\"1.0\",\"session_id\":\"00000000-0000-0000-0000-00000000026a\",\"source_cap\":8,\"subject_authority_generation\":1,\"subject_id\":\"00000000-0000-0000-0000-000000000269\",\"turn_id\":\"00000000-0000-0000-0000-00000000026b\"},\"web_mode\":\"controlled\"}"
+    "SearchStatusV1": "{\"actual_cost_micro_sgd\":1,\"citation_status\":\"validated\",\"cloud_state\":\"ONLINE_ALLOWED\",\"health\":\"healthy\",\"latest_receipt_id\":\"00000000-0000-0000-0000-000000000266\",\"mode\":{\"controlled_available\":true,\"experimental_available\":false,\"experimental_expires_at\":null,\"pass_cap\":1,\"reason_code\":\"controlled_web_search_available\",\"schema_version\":\"1.0\",\"source_cap\":8,\"web_mode\":\"controlled\"},\"observed_at\":\"2026-08-27T00:00:00.000000Z\",\"pricing_version\":\"openai-web-search-2026-08-27\",\"provider_review_age_seconds\":1,\"provider_review_version\":\"openai-web-search-2026-08-27\",\"reserved_cost_micro_sgd\":1,\"schema_version\":\"1.0\",\"search_tool_version\":\"controlled-web-v1\",\"valid_until\":\"2026-08-27T00:10:00.000000Z\"}",
+    "WebModeDecision": "{\"cloud_state\":\"ONLINE_ALLOWED\",\"reason_code\":\"controlled_web_search_available\",\"reasoning_route_allowed\":true,\"schema_version\":\"1.0\",\"search_authorization\":{\"attempt_id\":\"00000000-0000-0000-0000-00000000026a\",\"budget_reservation_id\":\"00000000-0000-0000-0000-000000000270\",\"citation_review_version\":\"citation-copy-only-v1\",\"consent_generation\":1,\"consent_receipt_id\":\"00000000-0000-0000-0000-00000000026f\",\"experimental_parent_capability_id\":null,\"expires_at\":\"2026-08-27T00:00:30.000000Z\",\"household_id\":\"00000000-0000-0000-0000-00000000026b\",\"idempotency_key\":\"00000000-0000-0000-0000-000000000271\",\"issued_at\":\"2026-08-27T00:00:00.000000Z\",\"model\":\"gpt-5.6-sol\",\"pass_cap\":1,\"pass_number\":1,\"policy_version\":\"adult-web-search-v1\",\"pricing_version\":\"openai-web-search-2026-08-27\",\"privacy_generation\":1,\"provider\":\"openai\",\"provider_review_version\":\"openai-web-search-2026-08-27\",\"purpose\":\"web_search\",\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-000000000269\",\"route_authorization_id\":\"00000000-0000-0000-0000-000000000268\",\"schema_version\":\"1.0\",\"session_id\":\"00000000-0000-0000-0000-00000000026d\",\"source_cap\":8,\"subject_authority_generation\":1,\"subject_id\":\"00000000-0000-0000-0000-00000000026c\",\"turn_id\":\"00000000-0000-0000-0000-00000000026e\"},\"web_mode\":\"controlled\"}"
   },
   "examples": {
     "CitationInspection": {
       "citation_id": "citation_fixture_001",
       "display_url": "https://example.com/tuntun-search-fixture",
       "expires_at": "2026-08-27T00:10:00Z",
       "inspected_at": "2026-08-27T00:00:00Z",
       "schema_version": "1.0",
       "status": "validated_copy_only"
     },
@@ -40,174 +40,174 @@
       "valid_until": "2026-08-27T00:10:00Z"
     },
     "SanitizedSearchRequest": {
       "experimental_parent_capability_id": null,
       "freshness_need": "current",
       "locale": "en",
       "mode": "controlled",
       "pass_number": 1,
       "query_fragment": "synthetic weather lookup",
       "result_cap": 8,
-      "route_authorization_id": "00000000-0000-0000-0000-00000000020d",
+      "route_authorization_id": "00000000-0000-0000-0000-000000000210",
       "route_consumption": {
-        "attempt_id": "00000000-0000-0000-0000-000000000211",
-        "budget_reservation_id": "00000000-0000-0000-0000-000000000212",
+        "attempt_id": "00000000-0000-0000-0000-000000000214",
+        "budget_reservation_id": "00000000-0000-0000-0000-000000000215",
         "consumed_at": "2026-08-27T00:00:00Z",
-        "consumption_receipt_id": "00000000-0000-0000-0000-00000000020f",
+        "consumption_receipt_id": "00000000-0000-0000-0000-000000000212",
         "experimental_parent_capability_id": null,
         "expires_at": "2026-08-27T00:00:30Z",
         "mode": "controlled",
         "pass_number": 1,
-        "provider_call_id": "00000000-0000-0000-0000-000000000215",
-        "request_id": "00000000-0000-0000-0000-000000000210",
-        "route_authorization_id": "00000000-0000-0000-0000-00000000020d",
+        "provider_call_id": "00000000-0000-0000-0000-000000000218",
+        "request_id": "00000000-0000-0000-0000-000000000213",
+        "route_authorization_id": "00000000-0000-0000-0000-000000000210",
         "schema_version": "1.0"
       },
       "schema_version": "1.0",
-      "turn_id": "00000000-0000-0000-0000-000000000219"
+      "turn_id": "00000000-0000-0000-0000-00000000021c"
     },
     "SearchAnswer": {
       "answer_text": "Synthetic fixture answer.",
       "citation_ids": [
         "citation_fixture_001"
       ],
       "schema_version": "1.0"
     },
     "SearchFirstPassResult": {
       "observed_at": "2026-08-27T00:00:00Z",
       "response_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "route_authorization_id": "00000000-0000-0000-0000-000000000227",
+      "route_authorization_id": "00000000-0000-0000-0000-00000000022a",
       "schema_version": "1.0",
       "sources": [
         {
           "cited_text": "Synthetic excerpt used only for contract fixtures.",
           "observed_at": "2026-08-27T00:00:00Z",
           "schema_version": "1.0",
           "source_url": "https://example.com/tuntun-search-fixture",
           "title": "Synthetic fixture source"
         }
       ],
-      "turn_id": "00000000-0000-0000-0000-00000000022d"
+      "turn_id": "00000000-0000-0000-0000-000000000230"
     },
     "SearchModeSummaryV1": {
       "controlled_available": true,
       "experimental_available": false,
       "experimental_expires_at": null,
       "pass_cap": 1,
       "reason_code": "controlled_web_search_available",
       "schema_version": "1.0",
       "source_cap": 8,
       "web_mode": "controlled"
     },
     "SearchReceipt": {
       "actual_cost_micro_sgd": 1,
       "budget_reservation_ids": [
-        "00000000-0000-0000-0000-00000000023b"
+        "00000000-0000-0000-0000-00000000023e"
       ],
       "budget_settlement_ids": [
-        "00000000-0000-0000-0000-00000000023d"
+        "00000000-0000-0000-0000-000000000240"
       ],
       "citation_count": 1,
       "decision_code": "answered_with_citations",
       "mode": "controlled",
       "occurred_at": "2026-08-27T00:00:00Z",
       "pass_count": 1,
       "provider_id": "openai",
       "provider_review_version": "openai-web-search-2026-08-27",
-      "receipt_id": "00000000-0000-0000-0000-00000000023e",
+      "receipt_id": "00000000-0000-0000-0000-000000000241",
       "request_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "result_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "route_authorization_ids": [
-        "00000000-0000-0000-0000-000000000233"
+        "00000000-0000-0000-0000-000000000236"
       ],
       "schema_version": "1.0",
       "source_count": 1,
       "source_set_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "turn_id": "00000000-0000-0000-0000-000000000239"
+      "turn_id": "00000000-0000-0000-0000-00000000023c"
     },
     "SearchRouteAuthorization": {
-      "attempt_id": "00000000-0000-0000-0000-000000000246",
-      "budget_reservation_id": "00000000-0000-0000-0000-00000000024c",
+      "attempt_id": "00000000-0000-0000-0000-000000000249",
+      "budget_reservation_id": "00000000-0000-0000-0000-00000000024f",
       "citation_review_version": "citation-copy-only-v1",
       "consent_generation": 1,
-      "consent_receipt_id": "00000000-0000-0000-0000-00000000024b",
+      "consent_receipt_id": "00000000-0000-0000-0000-00000000024e",
       "experimental_parent_capability_id": null,
       "expires_at": "2026-08-27T00:00:30Z",
-      "household_id": "00000000-0000-0000-0000-000000000247",
-      "idempotency_key": "00000000-0000-0000-0000-00000000024d",
+      "household_id": "00000000-0000-0000-0000-00000000024a",
+      "idempotency_key": "00000000-0000-0000-0000-000000000250",
       "issued_at": "2026-08-27T00:00:00Z",
       "model": "gpt-5.6-sol",
       "pass_cap": 1,
       "pass_number": 1,
       "policy_version": "adult-web-search-v1",
       "pricing_version": "openai-web-search-2026-08-27",
       "privacy_generation": 1,
       "provider": "openai",
       "provider_review_version": "openai-web-search-2026-08-27",
       "purpose": "web_search",
       "request_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "request_id": "00000000-0000-0000-0000-000000000245",
-      "route_authorization_id": "00000000-0000-0000-0000-000000000244",
+      "request_id": "00000000-0000-0000-0000-000000000248",
+      "route_authorization_id": "00000000-0000-0000-0000-000000000247",
       "schema_version": "1.0",
-      "session_id": "00000000-0000-0000-0000-000000000249",
+      "session_id": "00000000-0000-0000-0000-00000000024c",
       "source_cap": 8,
       "subject_authority_generation": 1,
-      "subject_id": "00000000-0000-0000-0000-000000000248",
-      "turn_id": "00000000-0000-0000-0000-00000000024a"
+      "subject_id": "00000000-0000-0000-0000-00000000024b",
+      "turn_id": "00000000-0000-0000-0000-00000000024d"
     },
     "SearchRouteConsumptionClaim": {
-      "attempt_id": "00000000-0000-0000-0000-00000000025b",
-      "budget_reservation_id": "00000000-0000-0000-0000-00000000025c",
+      "attempt_id": "00000000-0000-0000-0000-00000000025e",
+      "budget_reservation_id": "00000000-0000-0000-0000-00000000025f",
       "consumed_at": "2026-08-27T00:00:00Z",
-      "consumption_receipt_id": "00000000-0000-0000-0000-000000000259",
+      "consumption_receipt_id": "00000000-0000-0000-0000-00000000025c",
       "experimental_parent_capability_id": null,
       "expires_at": "2026-08-27T00:00:30Z",
       "mode": "controlled",
       "pass_number": 1,
-      "provider_call_id": "00000000-0000-0000-0000-00000000025f",
-      "request_id": "00000000-0000-0000-0000-00000000025a",
-      "route_authorization_id": "00000000-0000-0000-0000-000000000258",
+      "provider_call_id": "00000000-0000-0000-0000-000000000262",
+      "request_id": "00000000-0000-0000-0000-00000000025d",
+      "route_authorization_id": "00000000-0000-0000-0000-00000000025b",
       "schema_version": "1.0"
     },
     "SearchSourceCandidate": {
       "cited_text": "Synthetic excerpt used only for contract fixtures.",
       "observed_at": "2026-08-27T00:00:00Z",
       "schema_version": "1.0",
       "source_url": "https://example.com/tuntun-search-fixture",
       "title": "Synthetic fixture source"
     },
     "SearchStatusV1": {
       "actual_cost_micro_sgd": 1,
       "citation_status": "validated",
       "cloud_state": "ONLINE_ALLOWED",
       "health": "healthy",
-      "latest_receipt_id": "00000000-0000-0000-0000-000000000263",
+      "latest_receipt_id": "00000000-0000-0000-0000-000000000266",
       "mode": {
         "controlled_available": true,
         "experimental_available": false,
         "experimental_expires_at": null,
         "pass_cap": 1,
         "reason_code": "controlled_web_search_available",
         "schema_version": "1.0",
         "source_cap": 8,
         "web_mode": "controlled"
       },
@@ -219,48 +219,48 @@
       "schema_version": "1.0",
       "search_tool_version": "controlled-web-v1",
       "valid_until": "2026-08-27T00:10:00Z"
     },
     "WebModeDecision": {
       "cloud_state": "ONLINE_ALLOWED",
       "reason_code": "controlled_web_search_available",
       "reasoning_route_allowed": true,
       "schema_version": "1.0",
       "search_authorization": {
-        "attempt_id": "00000000-0000-0000-0000-000000000267",
-        "budget_reservation_id": "00000000-0000-0000-0000-00000000026d",
+        "attempt_id": "00000000-0000-0000-0000-00000000026a",
+        "budget_reservation_id": "00000000-0000-0000-0000-000000000270",
         "citation_review_version": "citation-copy-only-v1",
         "consent_generation": 1,
-        "consent_receipt_id": "00000000-0000-0000-0000-00000000026c",
+        "consent_receipt_id": "00000000-0000-0000-0000-00000000026f",
         "experimental_parent_capability_id": null,
         "expires_at": "2026-08-27T00:00:30Z",
-        "household_id": "00000000-0000-0000-0000-000000000268",
-        "idempotency_key": "00000000-0000-0000-0000-00000000026e",
+        "household_id": "00000000-0000-0000-0000-00000000026b",
+        "idempotency_key": "00000000-0000-0000-0000-000000000271",
         "issued_at": "2026-08-27T00:00:00Z",
         "model": "gpt-5.6-sol",
         "pass_cap": 1,
         "pass_number": 1,
         "policy_version": "adult-web-search-v1",
         "pricing_version": "openai-web-search-2026-08-27",
         "privacy_generation": 1,
         "provider": "openai",
         "provider_review_version": "openai-web-search-2026-08-27",
         "purpose": "web_search",
         "request_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
-        "request_id": "00000000-0000-0000-0000-000000000266",
-        "route_authorization_id": "00000000-0000-0000-0000-000000000265",
+        "request_id": "00000000-0000-0000-0000-000000000269",
+        "route_authorization_id": "00000000-0000-0000-0000-000000000268",
         "schema_version": "1.0",
-        "session_id": "00000000-0000-0000-0000-00000000026a",
+        "session_id": "00000000-0000-0000-0000-00000000026d",
         "source_cap": 8,
         "subject_authority_generation": 1,
-        "subject_id": "00000000-0000-0000-0000-000000000269",
-        "turn_id": "00000000-0000-0000-0000-00000000026b"
+        "subject_id": "00000000-0000-0000-0000-00000000026c",
+        "turn_id": "00000000-0000-0000-0000-00000000026e"
       },
       "web_mode": "controlled"
     }
   },
   "schema_version": "1.0"
 }

## packages/contracts/fixtures/v1/speech.json

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/speech.json b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/speech.json
index 5eefdfc..76e4bd9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/fixtures/v1/speech.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/fixtures/v1/speech.json
@@ -1,130 +1,130 @@
 {
   "canonical_examples": {
     "AudioFormat": "{\"channel_layout\":\"mono\",\"channels\":1,\"interleaved\":false,\"sample_format\":\"float32_le\",\"sample_rate_hz\":8000}",
-    "AuthorizedSynthesisRequest": "{\"dlp_receipt_id\":\"00000000-0000-0000-0000-00000000028f\",\"language\":\"en\",\"request_id\":\"00000000-0000-0000-0000-000000000284\",\"route\":{\"attempt_id\":\"00000000-0000-0000-0000-000000000285\",\"authorization_id\":\"00000000-0000-0000-0000-000000000283\",\"budget_reservation_id\":\"00000000-0000-0000-0000-00000000028c\",\"consent_receipt_ids\":[\"00000000-0000-0000-0000-00000000028b\"],\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-000000000286\",\"max_input_bytes\":1,\"max_input_units\":1,\"maximum_sensitivity\":\"public\",\"model\":\"fixture-tts\",\"privacy_receipt_id\":\"00000000-0000-0000-0000-00000000028a\",\"provider\":\"openai\",\"purpose\":\"cloud_tts\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-000000000284\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-000000000288\",\"subject_id\":\"00000000-0000-0000-0000-000000000287\",\"turn_id\":\"00000000-0000-0000-0000-000000000289\"},\"segment_count\":1,\"segment_index\":0,\"text\":\"x\",\"text_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"turn_id\":\"00000000-0000-0000-0000-000000000289\"}",
-    "AuthorizedTranscriptionRequest": "{\"audio_bytes\":1,\"audio_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"audio_format\":{\"channel_layout\":\"mono\",\"channels\":1,\"interleaved\":false,\"sample_format\":\"float32_le\",\"sample_rate_hz\":8000},\"duration_ms\":1,\"language_hints\":[\"en\",\"hi\"],\"request_id\":\"00000000-0000-0000-0000-00000000029b\",\"route\":{\"attempt_id\":\"00000000-0000-0000-0000-00000000029c\",\"authorization_id\":\"00000000-0000-0000-0000-00000000029a\",\"budget_reservation_id\":\"00000000-0000-0000-0000-0000000002a3\",\"consent_receipt_ids\":[\"00000000-0000-0000-0000-0000000002a2\"],\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-00000000029d\",\"max_input_bytes\":1,\"max_input_units\":1,\"maximum_sensitivity\":\"public\",\"model\":\"fixture-stt\",\"privacy_receipt_id\":\"00000000-0000-0000-0000-0000000002a1\",\"provider\":\"openai\",\"purpose\":\"cloud_stt\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-00000000029b\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-00000000029f\",\"subject_id\":\"00000000-0000-0000-0000-00000000029e\",\"turn_id\":\"00000000-0000-0000-0000-0000000002a0\"},\"turn_id\":\"00000000-0000-0000-0000-0000000002a0\"}",
-    "OfflineSynthesisRequest": "{\"language\":\"en\",\"request_id\":\"00000000-0000-0000-0000-0000000002b0\",\"text\":\"x\",\"turn_id\":\"00000000-0000-0000-0000-0000000002b1\"}",
-    "SpeechChunk": "{\"final\":false,\"pcm\":\"\",\"request_id\":\"00000000-0000-0000-0000-0000000002b2\",\"sequence\":0}",
-    "TranscriptResult": "{\"duration_ms\":0,\"language\":\"en\",\"request_id\":\"00000000-0000-0000-0000-0000000002b3\",\"text\":\"x\"}"
+    "AuthorizedSynthesisRequest": "{\"dlp_receipt_id\":\"00000000-0000-0000-0000-000000000292\",\"language\":\"en\",\"request_id\":\"00000000-0000-0000-0000-000000000287\",\"route\":{\"attempt_id\":\"00000000-0000-0000-0000-000000000288\",\"authorization_id\":\"00000000-0000-0000-0000-000000000286\",\"budget_reservation_id\":\"00000000-0000-0000-0000-00000000028f\",\"consent_receipt_ids\":[\"00000000-0000-0000-0000-00000000028e\"],\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-000000000289\",\"max_input_bytes\":1,\"max_input_units\":1,\"maximum_sensitivity\":\"public\",\"model\":\"fixture-tts\",\"privacy_receipt_id\":\"00000000-0000-0000-0000-00000000028d\",\"provider\":\"openai\",\"purpose\":\"cloud_tts\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-000000000287\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-00000000028b\",\"subject_id\":\"00000000-0000-0000-0000-00000000028a\",\"turn_id\":\"00000000-0000-0000-0000-00000000028c\"},\"segment_count\":1,\"segment_index\":0,\"text\":\"x\",\"text_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"turn_id\":\"00000000-0000-0000-0000-00000000028c\"}",
+    "AuthorizedTranscriptionRequest": "{\"audio_bytes\":1,\"audio_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"audio_format\":{\"channel_layout\":\"mono\",\"channels\":1,\"interleaved\":false,\"sample_format\":\"float32_le\",\"sample_rate_hz\":8000},\"duration_ms\":1,\"language_hints\":[\"en\",\"hi\"],\"request_id\":\"00000000-0000-0000-0000-00000000029e\",\"route\":{\"attempt_id\":\"00000000-0000-0000-0000-00000000029f\",\"authorization_id\":\"00000000-0000-0000-0000-00000000029d\",\"budget_reservation_id\":\"00000000-0000-0000-0000-0000000002a6\",\"consent_receipt_ids\":[\"00000000-0000-0000-0000-0000000002a5\"],\"expires_at\":\"2026-08-27T00:00:00.000000Z\",\"household_id\":\"00000000-0000-0000-0000-0000000002a0\",\"max_input_bytes\":1,\"max_input_units\":1,\"maximum_sensitivity\":\"public\",\"model\":\"fixture-stt\",\"privacy_receipt_id\":\"00000000-0000-0000-0000-0000000002a4\",\"provider\":\"openai\",\"purpose\":\"cloud_stt\",\"qwen_fallback_claim_id\":null,\"request_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"request_id\":\"00000000-0000-0000-0000-00000000029e\",\"sanitized_input_commitment\":null,\"session_id\":\"00000000-0000-0000-0000-0000000002a2\",\"subject_id\":\"00000000-0000-0000-0000-0000000002a1\",\"turn_id\":\"00000000-0000-0000-0000-0000000002a3\"},\"turn_id\":\"00000000-0000-0000-0000-0000000002a3\"}",
+    "OfflineSynthesisRequest": "{\"language\":\"en\",\"request_id\":\"00000000-0000-0000-0000-0000000002b3\",\"text\":\"x\",\"turn_id\":\"00000000-0000-0000-0000-0000000002b4\"}",
+    "SpeechChunk": "{\"final\":false,\"pcm\":\"\",\"request_id\":\"00000000-0000-0000-0000-0000000002b5\",\"sequence\":0}",
+    "TranscriptResult": "{\"duration_ms\":0,\"language\":\"en\",\"request_id\":\"00000000-0000-0000-0000-0000000002b6\",\"text\":\"x\"}"
   },
   "examples": {
     "AudioFormat": {
       "channel_layout": "mono",
       "channels": 1,
       "interleaved": false,
       "sample_format": "float32_le",
       "sample_rate_hz": 8000
     },
     "AuthorizedSynthesisRequest": {
-      "dlp_receipt_id": "00000000-0000-0000-0000-00000000028f",
+      "dlp_receipt_id": "00000000-0000-0000-0000-000000000292",
       "language": "en",
-      "request_id": "00000000-0000-0000-0000-000000000284",
+      "request_id": "00000000-0000-0000-0000-000000000287",
       "route": {
-        "attempt_id": "00000000-0000-0000-0000-000000000285",
-        "authorization_id": "00000000-0000-0000-0000-000000000283",
-        "budget_reservation_id": "00000000-0000-0000-0000-00000000028c",
+        "attempt_id": "00000000-0000-0000-0000-000000000288",
+        "authorization_id": "00000000-0000-0000-0000-000000000286",
+        "budget_reservation_id": "00000000-0000-0000-0000-00000000028f",
         "consent_receipt_ids": [
-          "00000000-0000-0000-0000-00000000028b"
+          "00000000-0000-0000-0000-00000000028e"
         ],
         "expires_at": "2026-08-27T00:00:00Z",
-        "household_id": "00000000-0000-0000-0000-000000000286",
+        "household_id": "00000000-0000-0000-0000-000000000289",
         "max_input_bytes": 1,
         "max_input_units": 1,
         "maximum_sensitivity": "public",
         "model": "fixture-tts",
-        "privacy_receipt_id": "00000000-0000-0000-0000-00000000028a",
+        "privacy_receipt_id": "00000000-0000-0000-0000-00000000028d",
         "provider": "openai",
         "purpose": "cloud_tts",
         "qwen_fallback_claim_id": null,
         "request_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
-        "request_id": "00000000-0000-0000-0000-000000000284",
+        "request_id": "00000000-0000-0000-0000-000000000287",
         "sanitized_input_commitment": null,
-        "session_id": "00000000-0000-0000-0000-000000000288",
-        "subject_id": "00000000-0000-0000-0000-000000000287",
-        "turn_id": "00000000-0000-0000-0000-000000000289"
+        "session_id": "00000000-0000-0000-0000-00000000028b",
+        "subject_id": "00000000-0000-0000-0000-00000000028a",
+        "turn_id": "00000000-0000-0000-0000-00000000028c"
       },
       "segment_count": 1,
       "segment_index": 0,
       "text": "x",
       "text_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
-      "turn_id": "00000000-0000-0000-0000-000000000289"
+      "turn_id": "00000000-0000-0000-0000-00000000028c"
     },
     "AuthorizedTranscriptionRequest": {
       "audio_bytes": 1,
       "audio_commitment": {
         "algorithm": "HMAC-SHA-256",
         "key_id": "fixture-v1",
         "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
       },
       "audio_format": {
         "channel_layout": "mono",
         "channels": 1,
         "interleaved": false,
         "sample_format": "float32_le",
         "sample_rate_hz": 8000
       },
       "duration_ms": 1,
       "language_hints": [
         "en",
         "hi"
       ],
-      "request_id": "00000000-0000-0000-0000-00000000029b",
+      "request_id": "00000000-0000-0000-0000-00000000029e",
       "route": {
-        "attempt_id": "00000000-0000-0000-0000-00000000029c",
-        "authorization_id": "00000000-0000-0000-0000-00000000029a",
-        "budget_reservation_id": "00000000-0000-0000-0000-0000000002a3",
+        "attempt_id": "00000000-0000-0000-0000-00000000029f",
+        "authorization_id": "00000000-0000-0000-0000-00000000029d",
+        "budget_reservation_id": "00000000-0000-0000-0000-0000000002a6",
         "consent_receipt_ids": [
-          "00000000-0000-0000-0000-0000000002a2"
+          "00000000-0000-0000-0000-0000000002a5"
         ],
         "expires_at": "2026-08-27T00:00:00Z",
-        "household_id": "00000000-0000-0000-0000-00000000029d",
+        "household_id": "00000000-0000-0000-0000-0000000002a0",
         "max_input_bytes": 1,
         "max_input_units": 1,
         "maximum_sensitivity": "public",
         "model": "fixture-stt",
-        "privacy_receipt_id": "00000000-0000-0000-0000-0000000002a1",
+        "privacy_receipt_id": "00000000-0000-0000-0000-0000000002a4",
         "provider": "openai",
         "purpose": "cloud_stt",
         "qwen_fallback_claim_id": null,
         "request_commitment": {
           "algorithm": "HMAC-SHA-256",
           "key_id": "fixture-v1",
           "value_b64": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
         },
-        "request_id": "00000000-0000-0000-0000-00000000029b",
+        "request_id": "00000000-0000-0000-0000-00000000029e",
         "sanitized_input_commitment": null,
-        "session_id": "00000000-0000-0000-0000-00000000029f",
-        "subject_id": "00000000-0000-0000-0000-00000000029e",
-        "turn_id": "00000000-0000-0000-0000-0000000002a0"
+        "session_id": "00000000-0000-0000-0000-0000000002a2",
+        "subject_id": "00000000-0000-0000-0000-0000000002a1",
+        "turn_id": "00000000-0000-0000-0000-0000000002a3"
       },
-      "turn_id": "00000000-0000-0000-0000-0000000002a0"
+      "turn_id": "00000000-0000-0000-0000-0000000002a3"
     },
     "OfflineSynthesisRequest": {
       "language": "en",
-      "request_id": "00000000-0000-0000-0000-0000000002b0",
+      "request_id": "00000000-0000-0000-0000-0000000002b3",
       "text": "x",
-      "turn_id": "00000000-0000-0000-0000-0000000002b1"
+      "turn_id": "00000000-0000-0000-0000-0000000002b4"
     },
     "SpeechChunk": {
       "final": false,
       "pcm": "",
-      "request_id": "00000000-0000-0000-0000-0000000002b2",
+      "request_id": "00000000-0000-0000-0000-0000000002b5",
       "sequence": 0
     },
     "TranscriptResult": {
       "duration_ms": 0,
       "language": "en",
-      "request_id": "00000000-0000-0000-0000-0000000002b3",
+      "request_id": "00000000-0000-0000-0000-0000000002b6",
       "text": "x"
     }
   },
   "schema_version": "1.0"
 }

## packages/contracts/openapi/admin-v1.yaml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/openapi/admin-v1.yaml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
index 6a24b25..03a801a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -2410,20 +2410,100 @@ components:
       - schema_version
       - resource_type
       - resource_id
       - parameters_commitment
       - uncertainty_micros
       - expires_at
       - idempotency_key
       - action_name
       title: BackupActionDraft
       type: object
+    tuntun_contracts.actions.ChildMemoryDecisionEvidence:
+      $defs:
+        Commitment:
+          additionalProperties: false
+          properties:
+            algorithm:
+              const: HMAC-SHA-256
+              title: Algorithm
+              type: string
+            key_id:
+              maxLength: 128
+              minLength: 8
+              pattern: ^[A-Za-z0-9_.:-]+$
+              title: Key Id
+              type: string
+            value_b64:
+              maxLength: 44
+              minLength: 44
+              pattern: ^[A-Za-z0-9+/]{43}=$
+              title: Value B64
+              type: string
+          required:
+          - algorithm
+          - key_id
+          - value_b64
+          title: Commitment
+          type: object
+      additionalProperties: false
+      properties:
+        original_kind:
+          enum:
+          - episodic
+          - semantic
+          - preference
+          - procedural
+          - relational
+          - policy
+          title: Original Kind
+          type: string
+        subject_authority_generation:
+          minimum: 1
+          title: Subject Authority Generation
+          type: integer
+        guardian_id:
+          format: uuid
+          title: Guardian Id
+          type: string
+        guardian_generation:
+          minimum: 1
+          title: Guardian Generation
+          type: integer
+        child_consent_receipt_id:
+          format: uuid
+          title: Child Consent Receipt Id
+          type: string
+        proposal_authority_commitment:
+          $ref: '#/components/schemas/tuntun_contracts.actions.ChildMemoryDecisionEvidence/$defs/Commitment'
+        result_memory_id:
+          anyOf:
+          - format: uuid
+            type: string
+          - type: 'null'
+          title: Result Memory Id
+        target_valid_until:
+          anyOf:
+          - format: date-time
+            type: string
+          - type: 'null'
+          title: Target Valid Until
+      required:
+      - original_kind
+      - subject_authority_generation
+      - guardian_id
+      - guardian_generation
+      - child_consent_receipt_id
+      - proposal_authority_commitment
+      - result_memory_id
+      - target_valid_until
+      title: ChildMemoryDecisionEvidence
+      type: object
     tuntun_contracts.actions.ComponentStatusActionDraft:
       $defs:
         Commitment:
           additionalProperties: false
           properties:
             algorithm:
               const: HMAC-SHA-256
               title: Algorithm
               type: string
             key_id:
@@ -3165,20 +3245,74 @@ components:
       - candidate_commit
       - run_id
       - metric
       - observed_ms
       - limit_ms
       - release_notes_sha256
       title: LatencyDeviationActionDraft
       type: object
     tuntun_contracts.actions.MemoryActionDraft:
       $defs:
+        ChildMemoryDecisionEvidence:
+          additionalProperties: false
+          properties:
+            original_kind:
+              enum:
+              - episodic
+              - semantic
+              - preference
+              - procedural
+              - relational
+              - policy
+              title: Original Kind
+              type: string
+            subject_authority_generation:
+              minimum: 1
+              title: Subject Authority Generation
+              type: integer
+            guardian_id:
+              format: uuid
+              title: Guardian Id
+              type: string
+            guardian_generation:
+              minimum: 1
+              title: Guardian Generation
+              type: integer
+            child_consent_receipt_id:
+              format: uuid
+              title: Child Consent Receipt Id
+              type: string
+            proposal_authority_commitment:
+              $ref: '#/components/schemas/tuntun_contracts.actions.MemoryActionDraft/$defs/Commitment'
+            result_memory_id:
+              anyOf:
+              - format: uuid
+                type: string
+              - type: 'null'
+              title: Result Memory Id
+            target_valid_until:
+              anyOf:
+              - format: date-time
+                type: string
+              - type: 'null'
+              title: Target Valid Until
+          required:
+          - original_kind
+          - subject_authority_generation
+          - guardian_id
+          - guardian_generation
+          - child_consent_receipt_id
+          - proposal_authority_commitment
+          - result_memory_id
+          - target_valid_until
+          title: ChildMemoryDecisionEvidence
+          type: object
         Commitment:
           additionalProperties: false
           properties:
             algorithm:
               const: HMAC-SHA-256
               title: Algorithm
               type: string
             key_id:
               maxLength: 128
               minLength: 8
@@ -3648,20 +3782,25 @@ components:
           - $ref: '#/components/schemas/tuntun_contracts.actions.MemoryActionDraft/$defs/MemoryProposalDraft'
           - type: 'null'
           default: null
         export_format:
           anyOf:
           - const: json
             type: string
           - type: 'null'
           default: null
           title: Export Format
+        child_decision_evidence:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_contracts.actions.MemoryActionDraft/$defs/ChildMemoryDecisionEvidence'
+          - type: 'null'
+          default: null
       required:
       - proposal_id
       - schema_version
       - resource_type
       - resource_id
       - parameters_commitment
       - uncertainty_micros
       - expires_at
       - idempotency_key
       - action_name
@@ -4956,20 +5095,74 @@ components:
           - schema_version
           - resource_type
           - resource_id
           - parameters_commitment
           - uncertainty_micros
           - expires_at
           - idempotency_key
           - action_name
           title: BackupActionDraft
           type: object
+        ChildMemoryDecisionEvidence:
+          additionalProperties: false
+          properties:
+            original_kind:
+              enum:
+              - episodic
+              - semantic
+              - preference
+              - procedural
+              - relational
+              - policy
+              title: Original Kind
+              type: string
+            subject_authority_generation:
+              minimum: 1
+              title: Subject Authority Generation
+              type: integer
+            guardian_id:
+              format: uuid
+              title: Guardian Id
+              type: string
+            guardian_generation:
+              minimum: 1
+              title: Guardian Generation
+              type: integer
+            child_consent_receipt_id:
+              format: uuid
+              title: Child Consent Receipt Id
+              type: string
+            proposal_authority_commitment:
+              $ref: '#/components/schemas/tuntun_contracts.actions.ValidatedActionProposal/$defs/Commitment'
+            result_memory_id:
+              anyOf:
+              - format: uuid
+                type: string
+              - type: 'null'
+              title: Result Memory Id
+            target_valid_until:
+              anyOf:
+              - format: date-time
+                type: string
+              - type: 'null'
+              title: Target Valid Until
+          required:
+          - original_kind
+          - subject_authority_generation
+          - guardian_id
+          - guardian_generation
+          - child_consent_receipt_id
+          - proposal_authority_commitment
+          - result_memory_id
+          - target_valid_until
+          title: ChildMemoryDecisionEvidence
+          type: object
         Commitment:
           additionalProperties: false
           properties:
             algorithm:
               const: HMAC-SHA-256
               title: Algorithm
               type: string
             key_id:
               maxLength: 128
               minLength: 8
@@ -5698,20 +5891,25 @@ components:
               - $ref: '#/components/schemas/tuntun_contracts.actions.ValidatedActionProposal/$defs/MemoryProposalDraft'
               - type: 'null'
               default: null
             export_format:
               anyOf:
               - const: json
                 type: string
               - type: 'null'
               default: null
               title: Export Format
+            child_decision_evidence:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_contracts.actions.ValidatedActionProposal/$defs/ChildMemoryDecisionEvidence'
+              - type: 'null'
+              default: null
           required:
           - proposal_id
           - schema_version
           - resource_type
           - resource_id
           - parameters_commitment
           - uncertainty_micros
           - expires_at
           - idempotency_key
           - action_name
@@ -12534,20 +12732,74 @@ components:
           - schema_version
           - resource_type
           - resource_id
           - parameters_commitment
           - uncertainty_micros
           - expires_at
           - idempotency_key
           - action_name
           title: BackupActionDraft
           type: object
+        ChildMemoryDecisionEvidence:
+          additionalProperties: false
+          properties:
+            original_kind:
+              enum:
+              - episodic
+              - semantic
+              - preference
+              - procedural
+              - relational
+              - policy
+              title: Original Kind
+              type: string
+            subject_authority_generation:
+              minimum: 1
+              title: Subject Authority Generation
+              type: integer
+            guardian_id:
+              format: uuid
+              title: Guardian Id
+              type: string
+            guardian_generation:
+              minimum: 1
+              title: Guardian Generation
+              type: integer
+            child_consent_receipt_id:
+              format: uuid
+              title: Child Consent Receipt Id
+              type: string
+            proposal_authority_commitment:
+              $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/Commitment'
+            result_memory_id:
+              anyOf:
+              - format: uuid
+                type: string
+              - type: 'null'
+              title: Result Memory Id
+            target_valid_until:
+              anyOf:
+              - format: date-time
+                type: string
+              - type: 'null'
+              title: Target Valid Until
+          required:
+          - original_kind
+          - subject_authority_generation
+          - guardian_id
+          - guardian_generation
+          - child_consent_receipt_id
+          - proposal_authority_commitment
+          - result_memory_id
+          - target_valid_until
+          title: ChildMemoryDecisionEvidence
+          type: object
         Commitment:
           additionalProperties: false
           properties:
             algorithm:
               const: HMAC-SHA-256
               title: Algorithm
               type: string
             key_id:
               maxLength: 128
               minLength: 8
@@ -13276,20 +13528,25 @@ components:
               - $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/MemoryProposalDraft'
               - type: 'null'
               default: null
             export_format:
               anyOf:
               - const: json
                 type: string
               - type: 'null'
               default: null
               title: Export Format
+            child_decision_evidence:
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/ChildMemoryDecisionEvidence'
+              - type: 'null'
+              default: null
           required:
           - proposal_id
           - schema_version
           - resource_type
           - resource_id
           - parameters_commitment
           - uncertainty_micros
           - expires_at
           - idempotency_key
           - action_name
@@ -14559,20 +14816,25 @@ components:
           - $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/SearchActionDraft'
           - $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/SecurityFindingActionDraft'
           - $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/LatencyDeviationActionDraft'
           - $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/FamilyStageReviewActionDraft'
           - $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/ReleaseP1R0ActionDraft'
           title: Action
         requested_risk:
           $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/RiskTier'
         assurance:
           $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/AssuranceLevel'
+        proposal_required_assurance:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_contracts.policy.PolicyRequest/$defs/AssuranceLevel'
+          - type: 'null'
+          default: null
       required:
       - household_id
       - subject_id
       - action
       - requested_risk
       - assurance
       title: PolicyRequest
       type: object
     tuntun_contracts.policy.TimerIntent:
       $defs:

## apps/admin/src/api/generated/admin-v1.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/admin/src/api/generated/admin-v1.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
index 56b3c13..379e227 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -1086,20 +1086,61 @@ export interface components {
                      * @constant
                      */
                     algorithm: "HMAC-SHA-256";
                     /** Key Id */
                     key_id: string;
                     /** Value B64 */
                     value_b64: string;
                 };
             };
         };
+        /** ChildMemoryDecisionEvidence */
+        "tuntun_contracts.actions.ChildMemoryDecisionEvidence": {
+            /**
+             * Original Kind
+             * @enum {string}
+             */
+            original_kind: "episodic" | "semantic" | "preference" | "procedural" | "relational" | "policy";
+            /** Subject Authority Generation */
+            subject_authority_generation: number;
+            /**
+             * Guardian Id
+             * Format: uuid
+             */
+            guardian_id: string;
+            /** Guardian Generation */
+            guardian_generation: number;
+            /**
+             * Child Consent Receipt Id
+             * Format: uuid
+             */
+            child_consent_receipt_id: string;
+            proposal_authority_commitment: components["schemas"]["tuntun_contracts.actions.ChildMemoryDecisionEvidence"]["$defs"]["Commitment"];
+            /** Result Memory Id */
+            result_memory_id: string | null;
+            /** Target Valid Until */
+            target_valid_until: string | null;
+            $defs: {
+                /** Commitment */
+                Commitment: {
+                    /**
+                     * Algorithm
+                     * @constant
+                     */
+                    algorithm: "HMAC-SHA-256";
+                    /** Key Id */
+                    key_id: string;
+                    /** Value B64 */
+                    value_b64: string;
+                };
+            };
+        };
         /** ComponentStatusActionDraft */
         "tuntun_contracts.actions.ComponentStatusActionDraft": {
             /**
              * Proposal Id
              * Format: uuid
              */
             proposal_id: string;
             /**
              * Schema Version
              * @constant
@@ -1603,21 +1644,50 @@ export interface components {
              * @default null
              */
             edited_content: (components["schemas"]["tuntun_contracts.actions.MemoryActionDraft"]["$defs"]["WorkingContent"] | components["schemas"]["tuntun_contracts.actions.MemoryActionDraft"]["$defs"]["EpisodicContent"] | components["schemas"]["tuntun_contracts.actions.MemoryActionDraft"]["$defs"]["SemanticContent"] | components["schemas"]["tuntun_contracts.actions.MemoryActionDraft"]["$defs"]["PreferenceContent"] | components["schemas"]["tuntun_contracts.actions.MemoryActionDraft"]["$defs"]["ProceduralContent"] | components["schemas"]["tuntun_contracts.actions.MemoryActionDraft"]["$defs"]["RelationalContent"] | components["schemas"]["tuntun_contracts.actions.MemoryActionDraft"]["$defs"]["PolicyContent"]) | null;
             /** @default null */
             memory_proposal: components["schemas"]["tuntun_contracts.actions.MemoryActionDraft"]["$defs"]["MemoryProposalDraft"] | null;
             /**
              * Export Format
              * @default null
              */
             export_format: "json" | null;
+            /** @default null */
+            child_decision_evidence: components["schemas"]["tuntun_contracts.actions.MemoryActionDraft"]["$defs"]["ChildMemoryDecisionEvidence"] | null;
             $defs: {
+                /** ChildMemoryDecisionEvidence */
+                ChildMemoryDecisionEvidence: {
+                    /**
+                     * Original Kind
+                     * @enum {string}
+                     */
+                    original_kind: "episodic" | "semantic" | "preference" | "procedural" | "relational" | "policy";
+                    /** Subject Authority Generation */
+                    subject_authority_generation: number;
+                    /**
+                     * Guardian Id
+                     * Format: uuid
+                     */
+                    guardian_id: string;
+                    /** Guardian Generation */
+                    guardian_generation: number;
+                    /**
+                     * Child Consent Receipt Id
+                     * Format: uuid
+                     */
+                    child_consent_receipt_id: string;
+                    proposal_authority_commitment: components["schemas"]["tuntun_contracts.actions.MemoryActionDraft"]["$defs"]["Commitment"];
+                    /** Result Memory Id */
+                    result_memory_id: string | null;
+                    /** Target Valid Until */
+                    target_valid_until: string | null;
+                };
                 /** Commitment */
                 Commitment: {
                     /**
                      * Algorithm
                      * @constant
                      */
                     algorithm: "HMAC-SHA-256";
                     /** Key Id */
                     key_id: string;
                     /** Value B64 */
@@ -2619,20 +2689,47 @@ export interface components {
                      * Recipient Key Id
                      * @default null
                      */
                     recipient_key_id: string | null;
                     /**
                      * Manifest Sha256
                      * @default null
                      */
                     manifest_sha256: string | null;
                 };
+                /** ChildMemoryDecisionEvidence */
+                ChildMemoryDecisionEvidence: {
+                    /**
+                     * Original Kind
+                     * @enum {string}
+                     */
+                    original_kind: "episodic" | "semantic" | "preference" | "procedural" | "relational" | "policy";
+                    /** Subject Authority Generation */
+                    subject_authority_generation: number;
+                    /**
+                     * Guardian Id
+                     * Format: uuid
+                     */
+                    guardian_id: string;
+                    /** Guardian Generation */
+                    guardian_generation: number;
+                    /**
+                     * Child Consent Receipt Id
+                     * Format: uuid
+                     */
+                    child_consent_receipt_id: string;
+                    proposal_authority_commitment: components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["Commitment"];
+                    /** Result Memory Id */
+                    result_memory_id: string | null;
+                    /** Target Valid Until */
+                    target_valid_until: string | null;
+                };
                 /** Commitment */
                 Commitment: {
                     /**
                      * Algorithm
                      * @constant
                      */
                     algorithm: "HMAC-SHA-256";
                     /** Key Id */
                     key_id: string;
                     /** Value B64 */
@@ -3067,20 +3164,22 @@ export interface components {
                      * @default null
                      */
                     edited_content: (components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["WorkingContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["EpisodicContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["SemanticContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["PreferenceContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["ProceduralContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["RelationalContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["PolicyContent"]) | null;
                     /** @default null */
                     memory_proposal: components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["MemoryProposalDraft"] | null;
                     /**
                      * Export Format
                      * @default null
                      */
                     export_format: "json" | null;
+                    /** @default null */
+                    child_decision_evidence: components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["ChildMemoryDecisionEvidence"] | null;
                 };
                 /**
                  * MemoryAudience
                  * @enum {string}
                  */
                 MemoryAudience: "subject_private" | "guardian_child" | "household_adults" | "household_all";
                 /** MemoryProposalDraft */
                 MemoryProposalDraft: {
                     /**
                      * Proposal Id
@@ -6790,20 +6889,22 @@ export interface components {
              * Household Id
              * Format: uuid
              */
             household_id: string;
             /** Subject Id */
             subject_id: string | null;
             /** Action */
             action: components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["TimerCreateActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["TimerTargetActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["SafetyActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["PrivacyReductionActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["ComponentStatusActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["DiagnosticActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["MemoryActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["ProfileActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["ConsentActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["IdentityActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["ProviderActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["CredentialActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["AuditActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["BackupActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["SearchActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["SecurityFindingActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["LatencyDeviationActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["FamilyStageReviewActionDraft"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["ReleaseP1R0ActionDraft"];
             requested_risk: components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["RiskTier"];
             assurance: components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["AssuranceLevel"];
+            /** @default null */
+            proposal_required_assurance: components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["AssuranceLevel"] | null;
             $defs: {
                 /**
                  * AssuranceLevel
                  * @enum {string}
                  */
                 AssuranceLevel: "guest" | "identified" | "confirmed" | "pin_verified" | "passkey_verified" | "recovery_verified";
                 /** AuditActionDraft */
                 AuditActionDraft: {
                     /**
                      * Proposal Id
@@ -6883,20 +6984,47 @@ export interface components {
                      * Recipient Key Id
                      * @default null
                      */
                     recipient_key_id: string | null;
                     /**
                      * Manifest Sha256
                      * @default null
                      */
                     manifest_sha256: string | null;
                 };
+                /** ChildMemoryDecisionEvidence */
+                ChildMemoryDecisionEvidence: {
+                    /**
+                     * Original Kind
+                     * @enum {string}
+                     */
+                    original_kind: "episodic" | "semantic" | "preference" | "procedural" | "relational" | "policy";
+                    /** Subject Authority Generation */
+                    subject_authority_generation: number;
+                    /**
+                     * Guardian Id
+                     * Format: uuid
+                     */
+                    guardian_id: string;
+                    /** Guardian Generation */
+                    guardian_generation: number;
+                    /**
+                     * Child Consent Receipt Id
+                     * Format: uuid
+                     */
+                    child_consent_receipt_id: string;
+                    proposal_authority_commitment: components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["Commitment"];
+                    /** Result Memory Id */
+                    result_memory_id: string | null;
+                    /** Target Valid Until */
+                    target_valid_until: string | null;
+                };
                 /** Commitment */
                 Commitment: {
                     /**
                      * Algorithm
                      * @constant
                      */
                     algorithm: "HMAC-SHA-256";
                     /** Key Id */
                     key_id: string;
                     /** Value B64 */
@@ -7331,20 +7459,22 @@ export interface components {
                      * @default null
                      */
                     edited_content: (components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["WorkingContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["EpisodicContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["SemanticContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["PreferenceContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["ProceduralContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["RelationalContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["PolicyContent"]) | null;
                     /** @default null */
                     memory_proposal: components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["MemoryProposalDraft"] | null;
                     /**
                      * Export Format
                      * @default null
                      */
                     export_format: "json" | null;
+                    /** @default null */
+                    child_decision_evidence: components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["ChildMemoryDecisionEvidence"] | null;
                 };
                 /**
                  * MemoryAudience
                  * @enum {string}
                  */
                 MemoryAudience: "subject_private" | "guardian_child" | "household_adults" | "household_all";
                 /** MemoryProposalDraft */
                 MemoryProposalDraft: {
                     /**
                      * Proposal Id
@@ -14485,20 +14615,22 @@ export interface components {
              * @default null
              */
             edited_content: (components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["WorkingContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["EpisodicContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["SemanticContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["PreferenceContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["ProceduralContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["RelationalContent"] | components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["PolicyContent"]) | null;
             /** @default null */
             memory_proposal: components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["MemoryProposalDraft"] | null;
             /**
              * Export Format
              * @default null
              */
             export_format: "json" | null;
+            /** @default null */
+            child_decision_evidence: components["schemas"]["tuntun_contracts.actions.ValidatedActionProposal"]["$defs"]["ChildMemoryDecisionEvidence"] | null;
         };
         /** SafetyActionDraft */
         SafetyActionDraft: {
             /**
              * Proposal Id
              * Format: uuid
              */
             proposal_id: string;
             /**
              * Schema Version
@@ -15746,20 +15878,22 @@ export interface components {
              * @default null
              */
             edited_content: (components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["WorkingContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["EpisodicContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["SemanticContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["PreferenceContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["ProceduralContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["RelationalContent"] | components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["PolicyContent"]) | null;
             /** @default null */
             memory_proposal: components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["MemoryProposalDraft"] | null;
             /**
              * Export Format
              * @default null
              */
             export_format: "json" | null;
+            /** @default null */
+            child_decision_evidence: components["schemas"]["tuntun_contracts.policy.PolicyRequest"]["$defs"]["ChildMemoryDecisionEvidence"] | null;
         };
         /** SafetyActionDraft */
         "$defs-SafetyActionDraft": {
             /**
              * Proposal Id
              * Format: uuid
              */
             proposal_id: string;
             /**
              * Schema Version

## apps/core/migrations/versions/0020_child_memory_record_auth.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/migrations/versions/0020_child_memory_record_auth.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0020_child_memory_record_auth.py
index e69de29..553fc8f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/migrations/versions/0020_child_memory_record_auth.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0020_child_memory_record_auth.py
@@ -0,0 +1,229 @@
+from __future__ import annotations
+
+import sqlalchemy as sa
+from alembic import op
+from sqlalchemy.schema import SchemaItem
+
+revision = "0020_child_memory_record_auth"
+down_revision = "0019_child_memory_proposal_auth"
+branch_labels = None
+depends_on = None
+
+
+def _uuid_shape(value: str) -> str:
+    return " AND ".join(
+        (
+            f"typeof({value})='text'",
+            f"length({value})=36",
+            f"substr({value},1,8) NOT GLOB '*[^0-9a-f]*'",
+            f"substr({value},9,1)='-'",
+            f"substr({value},10,4) NOT GLOB '*[^0-9a-f]*'",
+            f"substr({value},14,1)='-'",
+            f"substr({value},15,4) NOT GLOB '*[^0-9a-f]*'",
+            f"substr({value},19,1)='-'",
+            f"substr({value},20,4) NOT GLOB '*[^0-9a-f]*'",
+            f"substr({value},24,1)='-'",
+            f"substr({value},25,12) NOT GLOB '*[^0-9a-f]*'",
+        )
+    )
+
+
+def _uuid_check(column: str, *, nullable: bool = False) -> sa.CheckConstraint:
+    shape = _uuid_shape(column)
+    return sa.CheckConstraint(f"{column} IS NULL OR ({shape})" if nullable else shape)
+
+
+def _utc_shape(column: str) -> str:
+    seconds = f"substr({column},1,19)"
+    return " AND ".join(
+        (
+            f"typeof({column})='text'",
+            f"length({column})=27",
+            f"{seconds} GLOB "
+            "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
+            "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]'",
+            f"substr({column},20,1)='.'",
+            f"substr({column},21,6) NOT GLOB '*[^0-9]*'",
+            f"substr({column},27,1)='Z'",
+            f"substr({column},1,4) BETWEEN '0001' AND '9999'",
+            f"COALESCE(strftime('%Y-%m-%dT%H:%M:%S',{seconds},'+0 seconds')={seconds},0)",
+        )
+    )
+
+
+def _commitment_check(column: str) -> sa.CheckConstraint:
+    key_id = f"json_extract({column},'$.key_id')"
+    value = f"json_extract({column},'$.value_b64')"
+    canonical = (
+        '\'{"algorithm":"HMAC-SHA-256","key_id":\' || '
+        f"json_quote({key_id}) || "
+        "',\"value_b64\":' || "
+        f"json_quote({value}) || '}}'"
+    )
+    return sa.CheckConstraint(
+        " AND ".join(
+            (
+                f"typeof({column})='text'",
+                f"length({column}) BETWEEN 1 AND 512",
+                f"json_valid({column})",
+                f"json_type({column})='object'",
+                f"json_type({column},'$.algorithm')='text'",
+                f"json_extract({column},'$.algorithm')='HMAC-SHA-256'",
+                f"json_type({column},'$.key_id')='text'",
+                f"length({key_id}) BETWEEN 8 AND 128",
+                f"{key_id} NOT GLOB '*[^A-Za-z0-9_.:-]*'",
+                f"json_type({column},'$.value_b64')='text'",
+                f"length({value})=44",
+                f"substr({value},1,43) NOT GLOB '*[^A-Za-z0-9+/]*'",
+                f"substr({value},43,1) GLOB '[AEIMQUYcgkosw048]'",
+                f"substr({value},44,1)='='",
+                f"{column}={canonical}",
+            )
+        )
+    )
+
+
+def _source_receipts_check() -> sa.CheckConstraint:
+    column = "source_receipt_ids_json"
+    count = f"json_array_length({column})"
+    parts = [
+        f"typeof({column})='text'",
+        f"length({column}) BETWEEN 1 AND 512",
+        f"json_valid({column})",
+        f"json_type({column})='array'",
+        f"{count} BETWEEN 1 AND 8",
+    ]
+    for index in range(8):
+        item = f"json_extract({column},'$[{index}]')"
+        parts.append(f"({count}<={index} OR ({_uuid_shape(item)}))")
+    for left in range(8):
+        for right in range(left + 1, 8):
+            left_item = f"json_extract({column},'$[{left}]')"
+            right_item = f"json_extract({column},'$[{right}]')"
+            parts.append(f"({count}<={right} OR {left_item}<>{right_item})")
+    canonical_arrays = []
+    for length in range(1, 9):
+        items = ",".join(f"json_extract({column},'$[{index}]')" for index in range(length))
+        canonical_arrays.append(f"({count}={length} AND {column}=json_array({items}))")
+    parts.append(f"({' OR '.join(canonical_arrays)})")
+    return sa.CheckConstraint(" AND ".join(parts))
+
+
+def upgrade() -> None:
+    columns: list[SchemaItem] = [
+        sa.Column(
+            "memory_id",
+            sa.String(36),
+            sa.ForeignKey("memory_records.memory_id"),
+            nullable=False,
+        ),
+        sa.Column("memory_version", sa.Integer, nullable=False),
+        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
+        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
+        sa.Column("child_profile_class", sa.String(16), nullable=False),
+        sa.Column("subject_authority_generation", sa.Integer, nullable=False),
+        sa.Column("guardian_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
+        sa.Column("guardian_generation", sa.Integer, nullable=False),
+        sa.Column(
+            "child_consent_receipt_id",
+            sa.String(36),
+            sa.ForeignKey("consent_receipts.id"),
+            nullable=False,
+        ),
+        sa.Column("kind", sa.String(16), nullable=False),
+        sa.Column("audience", sa.String(32), nullable=False),
+        sa.Column("sensitivity", sa.String(16), nullable=False),
+        sa.Column("proposal_id", sa.String(36), nullable=False),
+        sa.Column("proposal_version", sa.Integer, nullable=False),
+        sa.Column("proposal_authority_commitment_json", sa.Text, nullable=False),
+        sa.Column(
+            "action_proposal_id",
+            sa.String(36),
+            sa.ForeignKey("action_proposals.id"),
+            nullable=False,
+        ),
+        sa.Column(
+            "approval_grant_id",
+            sa.String(36),
+            sa.ForeignKey("authentication_grants.id"),
+            nullable=False,
+        ),
+        sa.Column(
+            "child_safe_audience_approval_grant_id",
+            sa.String(36),
+            sa.ForeignKey("authentication_grants.id"),
+        ),
+        sa.Column("decision_kind", sa.String(16), nullable=False),
+        sa.Column("decision_policy_version", sa.String(128), nullable=False),
+        sa.Column("approved_at", sa.String(27), nullable=False),
+        sa.Column("valid_until", sa.String(27)),
+        sa.Column("source_receipt_ids_json", sa.Text, nullable=False),
+        sa.Column("final_claim_commitment_json", sa.Text, nullable=False),
+        sa.Column("commitment_json", sa.Text, nullable=False),
+        sa.PrimaryKeyConstraint("memory_id", "memory_version"),
+        sa.ForeignKeyConstraint(
+            ["proposal_id", "proposal_version"],
+            [
+                "memory_proposal_child_authorities.proposal_id",
+                "memory_proposal_child_authorities.proposal_version",
+            ],
+        ),
+        _uuid_check("memory_id"),
+        _uuid_check("household_id"),
+        _uuid_check("subject_id"),
+        _uuid_check("guardian_id"),
+        _uuid_check("child_consent_receipt_id"),
+        _uuid_check("proposal_id"),
+        _uuid_check("action_proposal_id"),
+        _uuid_check("approval_grant_id"),
+        _uuid_check("child_safe_audience_approval_grant_id", nullable=True),
+        sa.CheckConstraint("typeof(memory_version)='integer' AND memory_version>=1"),
+        sa.CheckConstraint(
+            "typeof(subject_authority_generation)='integer' AND subject_authority_generation>=1"
+        ),
+        sa.CheckConstraint("typeof(guardian_generation)='integer' AND guardian_generation>=1"),
+        sa.CheckConstraint("typeof(proposal_version)='integer' AND proposal_version>=1"),
+        sa.CheckConstraint("child_profile_class IN ('k2','n1')"),
+        sa.CheckConstraint(
+            "kind IN ('episodic','semantic','preference','procedural','relational','policy')"
+        ),
+        sa.CheckConstraint("audience IN ('guardian_child','household_all')"),
+        sa.CheckConstraint(
+            "sensitivity IN ('public','household','personal','sensitive','restricted')"
+        ),
+        sa.CheckConstraint("decision_kind IN ('approve','edit_approve')"),
+        sa.CheckConstraint("guardian_id<>subject_id"),
+        sa.CheckConstraint("action_proposal_id<>proposal_id"),
+        sa.CheckConstraint("length(decision_policy_version) BETWEEN 1 AND 128"),
+        sa.CheckConstraint(_utc_shape("approved_at")),
+        sa.CheckConstraint(f"valid_until IS NULL OR ({_utc_shape('valid_until')})"),
+        sa.CheckConstraint(
+            "(audience='guardian_child' "
+            "AND child_safe_audience_approval_grant_id IS NULL) OR "
+            "(audience='household_all' "
+            "AND child_safe_audience_approval_grant_id IS NOT NULL "
+            "AND child_safe_audience_approval_grant_id=approval_grant_id)"
+        ),
+        _commitment_check("proposal_authority_commitment_json"),
+        _source_receipts_check(),
+        _commitment_check("final_claim_commitment_json"),
+        _commitment_check("commitment_json"),
+    ]
+    op.create_table("memory_record_child_authorities", *columns)
+    op.execute(
+        "CREATE TRIGGER memory_record_child_authorities_no_update "
+        "BEFORE UPDATE ON memory_record_child_authorities "
+        "BEGIN SELECT RAISE(ABORT,'child memory record authority is immutable'); END"
+    )
+
+
+def downgrade() -> None:
+    connection = op.get_bind()
+    count = int(
+        connection.exec_driver_sql(
+            "SELECT count(*) FROM memory_record_child_authorities"
+        ).scalar_one()
+    )
+    if count:
+        raise RuntimeError("refusing to erase child memory record authority evidence")
+    op.drop_table("memory_record_child_authorities")

## apps/core/pyproject.toml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/pyproject.toml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
index 792877d..6dff930 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/pyproject.toml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/pyproject.toml
@@ -67,13 +67,15 @@ path = "hatch_build.py"
 "migrations/versions/0010_production_webauthn.py" = "tuntun_core/_migration_assets/migrations/versions/0010_production_webauthn.py"
 "migrations/versions/0011_local_presence_recovery.py" = "tuntun_core/_migration_assets/migrations/versions/0011_local_presence_recovery.py"
 "migrations/versions/0012_managed_backups.py" = "tuntun_core/_migration_assets/migrations/versions/0012_managed_backups.py"
 "migrations/versions/0013_restore_webauthn_challenge_compat.py" = "tuntun_core/_migration_assets/migrations/versions/0013_restore_webauthn_challenge_compat.py"
 "migrations/versions/0014_argon2id_human_credentials.py" = "tuntun_core/_migration_assets/migrations/versions/0014_argon2id_human_credentials.py"
 "migrations/versions/0015_owner_action_sessions.py" = "tuntun_core/_migration_assets/migrations/versions/0015_owner_action_sessions.py"
 "migrations/versions/0016_private_beta_child_trial_consent.py" = "tuntun_core/_migration_assets/migrations/versions/0016_private_beta_child_trial_consent.py"
 "migrations/versions/0017_failed_backup_creation.py" = "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
 "migrations/versions/0018_owner_backup_page_index.py" = "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
 "migrations/versions/0019_child_memory_proposal_auth.py" = "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
+"migrations/versions/0020_child_memory_record_auth.py" = "tuntun_core/_migration_assets/migrations/versions/0020_child_memory_record_auth.py"
+"migrations/versions/0021_child_memory_locators.py" = "tuntun_core/_migration_assets/migrations/versions/0021_child_memory_locators.py"
 "src/tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c" = "tuntun_core/_preflight_artifacts/native/preflight-bootstrap/main.c"
 "src/tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c" = "tuntun_core/_preflight_artifacts/native/preflight-spawn/preflight_spawn.c"
 "src/tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json" = "tuntun_core/_preflight_artifacts/security/phase1-preflight-source-policy-v1.json"

## Makefile

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/Makefile b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/Makefile
index 5127858..87c015e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/Makefile
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/Makefile
@@ -90,14 +90,14 @@ core-wheel-smoke:
 	export UV_CACHE_DIR="$$smoke/uv-cache"; \
 	uv build --package tuntun-contracts --wheel --out-dir "$$smoke/dist"; \
 	uv build --package tuntun-privacy-atomic --wheel --out-dir "$$smoke/dist"; \
 	uv build --package tuntun-core --out-dir "$$smoke/dist"; \
 	set -- "$$smoke"/dist/tuntun_core-*.whl; \
 	[ "$$#" -eq 1 ] && [ -f "$$1" ]; \
 	core_wheel="$$1"; \
 	uv venv --python 3.12 "$$smoke/venv"; \
 	uv pip install --resolution highest --find-links "$$smoke/dist" --python "$$smoke/venv/bin/python" "$$core_wheel"; \
 	mkdir -m 700 "$$smoke/private-db"; \
-	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0019_child_memory_proposal_auth.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0019_child_memory_proposal_auth",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
+	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0019_child_memory_proposal_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0020_child_memory_record_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0021_child_memory_locators.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0021_child_memory_locators",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "memory_record_child_authorities" in lifecycle_tables; assert "child_memory_approval_locators" in lifecycle_tables; assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'from datetime import UTC, datetime; from importlib.resources import files as resource_files; from tuntun_core.resources.live_cloud_bundle import load_packaged_live_cloud_poc_resource_bundle; from tuntun_core.services.policy.action_registry import ActionRegistry; policy = resource_files("tuntun_core").joinpath("_policy_assets/default.yaml"); assert policy.is_file(); assert ActionRegistry.default().version == "phase1-v1"; bundle = load_packaged_live_cloud_poc_resource_bundle(); bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC)); assert bundle.resource_sha256("provider-defaults") != "0" * 64; assert bundle.provider_defaults_path.is_file(); assert bundle.resource_sha256("offline-prompt-timer-due") != "0" * 64; assert bundle.offline_prompt_manifest.ids == ("confirm", "unavailable", "timer_due"); assert bundle.offline_prompt_manifest_path.is_file(); assert [row.model for row in bundle.price_catalog.prices] == ["gpt-5.6-sol", "gpt-transcribe", "tts-1"]; assert [entry.model_id for entry in bundle.model_registry.models] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
 	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import os; from pathlib import Path; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; key = bytes(range(32)); db = open_sqlcipher(Path(os.environ["TUNTUN_CORE_WHEEL_DB"]), key); tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "action_%"))}; assert {"action_proposals", "action_execution_claims", "action_receipts"} <= tables; db.close()'
 check: lint typecheck test test-security test-contract web-test web-build verify-private-data scenario-typecheck scenario-check privacy-atomic-wheel-smoke core-wheel-smoke

## tests/integration/storage/test_child_memory_record_authority_migration.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_child_memory_record_authority_migration.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_record_authority_migration.py
index e69de29..93f1ff9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_child_memory_record_authority_migration.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_record_authority_migration.py
@@ -0,0 +1,785 @@
+from __future__ import annotations
+
+import base64
+import json
+from collections.abc import Callable
+from dataclasses import dataclass
+from datetime import UTC, datetime, timedelta
+from pathlib import Path
+from uuid import UUID, uuid4
+
+import pytest
+from alembic import command
+from alembic.config import Config
+from sqlalchemy.engine import Engine
+from sqlalchemy.exc import IntegrityError
+from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
+from tuntun_core.services.storage_time import utc_storage
+
+_KEY = bytes(range(32))
+_NOW = datetime(2026, 9, 20, 9, 0, tzinfo=UTC)
+_COLUMNS = (
+    "memory_id",
+    "memory_version",
+    "household_id",
+    "subject_id",
+    "child_profile_class",
+    "subject_authority_generation",
+    "guardian_id",
+    "guardian_generation",
+    "child_consent_receipt_id",
+    "kind",
+    "audience",
+    "sensitivity",
+    "proposal_id",
+    "proposal_version",
+    "proposal_authority_commitment_json",
+    "action_proposal_id",
+    "approval_grant_id",
+    "child_safe_audience_approval_grant_id",
+    "decision_kind",
+    "decision_policy_version",
+    "approved_at",
+    "valid_until",
+    "source_receipt_ids_json",
+    "final_claim_commitment_json",
+    "commitment_json",
+)
+
+
+@dataclass(frozen=True)
+class _Ids:
+    household: UUID
+    guardian: UUID
+    child: UUID
+    consent: UUID
+    memory: UUID
+    memory_proposal: UUID
+    action_proposal: UUID
+    admin_session: UUID
+    challenge: UUID
+    grant: UUID
+    source_receipts: tuple[UUID, UUID]
+
+
+def _config(path: Path) -> Config:
+    config = Config("apps/core/alembic.ini")
+    config.attributes["sqlcipher_path"] = path
+    config.attributes["sqlcipher_key"] = _KEY
+    return config
+
+
+def _private_database(tmp_path: Path, revision: str) -> tuple[Path, Engine]:
+    private = tmp_path / "private"
+    private.mkdir(mode=0o700)
+    path = private / "migration.db"
+    command.upgrade(_config(path), revision)
+    return path, create_sqlcipher_engine(path, _KEY)
+
+
+def _commitment(seed: int) -> str:
+    return json.dumps(
+        {
+            "algorithm": "HMAC-SHA-256",
+            "key_id": f"record-authority-key-{seed}",
+            "value_b64": base64.b64encode(bytes([seed]) * 32).decode("ascii"),
+        },
+        sort_keys=True,
+        separators=(",", ":"),
+    )
+
+
+def _seed_dependencies(engine: Engine) -> _Ids:
+    ids = _Ids(
+        household=uuid4(),
+        guardian=uuid4(),
+        child=uuid4(),
+        consent=uuid4(),
+        memory=uuid4(),
+        memory_proposal=uuid4(),
+        action_proposal=uuid4(),
+        admin_session=uuid4(),
+        challenge=uuid4(),
+        grant=uuid4(),
+        source_receipts=(uuid4(), uuid4()),
+    )
+    now = utc_storage(_NOW)
+    expires = utc_storage(_NOW + timedelta(hours=1))
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (str(ids.household), b"household", "Asia/Singapore", now),
+        )
+        for subject_id, profile_class, guardian_id, guardian_generation in (
+            (ids.guardian, "owner", None, 0),
+            (ids.child, "k2", ids.guardian, 1),
+        ):
+            connection.exec_driver_sql(
+                "INSERT INTO subjects "
+                "(id,household_id,guardian_id,guardian_generation,profile_class,"
+                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+                "active,authority_generation,version,next_reenrollment_reminder_at,"
+                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+                (
+                    str(subject_id),
+                    str(ids.household),
+                    None if guardian_id is None else str(guardian_id),
+                    guardian_generation,
+                    profile_class,
+                    b"profile",
+                    None,
+                    b"[]",
+                    1,
+                    1,
+                    1,
+                    None,
+                    now,
+                    now,
+                    None,
+                ),
+            )
+        connection.exec_driver_sql(
+            "INSERT INTO consent_receipts "
+            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
+            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
+            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.consent),
+                str(ids.household),
+                str(ids.child),
+                str(ids.guardian),
+                str(ids.guardian),
+                1,
+                "child_durable_memory_v1",
+                1,
+                "phase1-v1",
+                "disclosure-v1",
+                "receipt-key-v1",
+                b"r" * 32,
+                now,
+                expires,
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO admin_sessions "
+            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
+            "session_version,access_mode,authenticated_at,idle_expires_at,"
+            "absolute_expires_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.admin_session),
+                str(ids.household),
+                str(ids.guardian),
+                None,
+                1,
+                1,
+                1,
+                "loopback",
+                now,
+                expires,
+                expires,
+                None,
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO action_proposals "
+            "(id,household_id,subject_id,subject_authority_generation,session_id,turn_id,origin,"
+            "schema_version,action_name,resource_type,resource_id,resource_scope,draft_ciphertext,"
+            "draft_nonce,wrapped_dek,root_key_id,parameter_commitment_key_id,"
+            "parameter_commitment_hmac,draft_commitment_key_id,draft_commitment_hmac,"
+            "provenance_receipt_id,provenance_commitment_key_id,provenance_commitment_hmac,"
+            "uncertainty_micros,idempotency_key,policy_version,required_assurance,status,"
+            "execution_receipt_id,created_at,expires_at,admin_session_id) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.action_proposal),
+                str(ids.household),
+                str(ids.guardian),
+                1,
+                str(ids.admin_session),
+                str(uuid4()),
+                "admin",
+                "1.0",
+                "memory.approve",
+                "memory",
+                str(ids.memory_proposal),
+                f"memory:{ids.memory_proposal}",
+                b"draft",
+                b"nonce",
+                b"wrapped",
+                "root-key-v1",
+                "parameter-key-v1",
+                b"p" * 32,
+                "draft-key-v1",
+                b"d" * 32,
+                str(uuid4()),
+                "provenance-key-v1",
+                b"v" * 32,
+                0,
+                str(uuid4()),
+                "phase1-v1",
+                "passkey_verified",
+                "pending",
+                None,
+                now,
+                expires,
+                str(ids.admin_session),
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO authentication_challenges "
+            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
+            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.challenge),
+                str(ids.household),
+                str(ids.guardian),
+                None,
+                b"{}",
+                "binding-key-v1",
+                b"b" * 32,
+                "passkey_verified",
+                "passkey",
+                "verified",
+                now,
+                expires,
+                now,
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO authentication_grants "
+            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
+            "binding_hmac,assurance,assurance_source,subject_authority_generation,"
+            "issued_at,expires_at,consumed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.grant),
+                str(ids.challenge),
+                str(ids.household),
+                str(ids.guardian),
+                b"{}",
+                "binding-key-v1",
+                b"b" * 32,
+                "passkey_verified",
+                "passkey",
+                1,
+                now,
+                expires,
+                now,
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO memory_proposals "
+            "(proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,"
+            "turn_id,actor_subject_id,idempotency_key,target_memory_id,expected_memory_version,"
+            "kind,audience,sensitivity,content_json,confidence_micros,reason,"
+            "claim_commitment_json,source_receipt_ids_json,expires_at,created_at,decided_at,"
+            "decided_by_subject_id,decision_grant_id) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.memory_proposal),
+                1,
+                "approved",
+                "create",
+                str(ids.household),
+                str(ids.child),
+                str(uuid4()),
+                str(uuid4()),
+                str(ids.child),
+                str(uuid4()),
+                None,
+                None,
+                "preference",
+                "guardian_child",
+                "personal",
+                '{"category":"food","key":"breakfast","kind":"preference",'
+                '"strength_micros":900000,"value":"idli"}',
+                900_000,
+                "asked",
+                _commitment(1),
+                json.dumps([str(value) for value in ids.source_receipts], separators=(",", ":")),
+                expires,
+                now,
+                now,
+                str(ids.guardian),
+                str(ids.grant),
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO memory_proposal_child_authorities "
+            "(proposal_id,proposal_version,household_id,subject_id,child_profile_class,"
+            "subject_authority_generation,guardian_id,guardian_generation,"
+            "child_consent_receipt_id,operation,audience,target_memory_id,"
+            "target_memory_version,captured_at,commitment_json) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.memory_proposal),
+                1,
+                str(ids.household),
+                str(ids.child),
+                "k2",
+                1,
+                str(ids.guardian),
+                1,
+                str(ids.consent),
+                "create",
+                "guardian_child",
+                None,
+                None,
+                now,
+                _commitment(2),
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO memory_records "
+            "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
+            "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
+            "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.memory),
+                str(ids.household),
+                str(ids.child),
+                1,
+                "preference",
+                "guardian_child",
+                "personal",
+                '{"category":"food","key":"breakfast","kind":"preference",'
+                '"strength_micros":900000,"value":"idli"}',
+                str(ids.memory_proposal),
+                json.dumps([str(value) for value in ids.source_receipts], separators=(",", ":")),
+                None,
+                now,
+                now,
+                None,
+                None,
+                None,
+            ),
+        )
+    return ids
+
+
+def _authority_values(ids: _Ids, *, memory_version: int = 1) -> dict[str, object]:
+    return {
+        "memory_id": str(ids.memory),
+        "memory_version": memory_version,
+        "household_id": str(ids.household),
+        "subject_id": str(ids.child),
+        "child_profile_class": "k2",
+        "subject_authority_generation": 1,
+        "guardian_id": str(ids.guardian),
+        "guardian_generation": 1,
+        "child_consent_receipt_id": str(ids.consent),
+        "kind": "preference",
+        "audience": "guardian_child",
+        "sensitivity": "personal",
+        "proposal_id": str(ids.memory_proposal),
+        "proposal_version": 1,
+        "proposal_authority_commitment_json": _commitment(2),
+        "action_proposal_id": str(ids.action_proposal),
+        "approval_grant_id": str(ids.grant),
+        "child_safe_audience_approval_grant_id": None,
+        "decision_kind": "approve",
+        "decision_policy_version": "phase1-v1",
+        "approved_at": utc_storage(_NOW),
+        "valid_until": None,
+        "source_receipt_ids_json": json.dumps(
+            [str(value) for value in ids.source_receipts], separators=(",", ":")
+        ),
+        "final_claim_commitment_json": _commitment(3),
+        "commitment_json": _commitment(4),
+    }
+
+
+def _insert_authority(engine: Engine, values: dict[str, object]) -> None:
+    placeholders = ",".join("?" for _ in _COLUMNS)
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            f"INSERT INTO memory_record_child_authorities ({','.join(_COLUMNS)}) "
+            f"VALUES ({placeholders})",
+            tuple(values[column] for column in _COLUMNS),
+        )
+
+
+def test_0020_upgrade_preserves_prior_memory_rows_and_adds_exact_empty_schema(
+    tmp_path: Path,
+) -> None:
+    path, engine = _private_database(tmp_path, "0019_child_memory_proposal_auth")
+    _seed_dependencies(engine)
+    with engine.connect() as connection:
+        before = {
+            table: connection.exec_driver_sql(f"SELECT * FROM {table}").mappings().all()
+            for table in (
+                "memory_records",
+                "memory_proposals",
+                "memory_proposal_child_authorities",
+            )
+        }
+    engine.dispose()
+
+    command.upgrade(_config(path), "0020_child_memory_record_auth")
+
+    migrated = create_sqlcipher_engine(path, _KEY)
+    try:
+        with migrated.connect() as connection:
+            for table, rows in before.items():
+                assert connection.exec_driver_sql(f"SELECT * FROM {table}").mappings().all() == rows
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_record_child_authorities"
+                ).scalar_one()
+                == 0
+            )
+            pk = {
+                row[1]: row[5]
+                for row in connection.exec_driver_sql(
+                    "PRAGMA table_info(memory_record_child_authorities)"
+                )
+                if row[5]
+            }
+            assert pk == {"memory_id": 1, "memory_version": 2}
+            foreign_keys = {
+                (row[2], row[3], row[4], row[5], row[6])
+                for row in connection.exec_driver_sql(
+                    "PRAGMA foreign_key_list(memory_record_child_authorities)"
+                )
+            }
+            assert (
+                "memory_records",
+                "memory_id",
+                "memory_id",
+                "NO ACTION",
+                "NO ACTION",
+            ) in foreign_keys
+            assert not any(
+                parent == "memory_records" and child == "memory_version"
+                for parent, child, _target, _update, _delete in foreign_keys
+            )
+            assert {
+                ("memory_proposal_child_authorities", "proposal_id", "proposal_id"),
+                (
+                    "memory_proposal_child_authorities",
+                    "proposal_version",
+                    "proposal_version",
+                ),
+                ("action_proposals", "action_proposal_id", "id"),
+                ("authentication_grants", "approval_grant_id", "id"),
+            } <= {(parent, child, target) for parent, child, target, _u, _d in foreign_keys}
+            triggers = {
+                row[0]
+                for row in connection.exec_driver_sql(
+                    "SELECT name FROM sqlite_master WHERE type='trigger' "
+                    "AND tbl_name='memory_record_child_authorities'"
+                )
+            }
+            assert triggers == {"memory_record_child_authorities_no_update"}
+    finally:
+        migrated.dispose()
+
+
+def test_0020_keeps_version_history_immutable_without_prohibiting_delete(tmp_path: Path) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    first = _authority_values(ids)
+    _insert_authority(engine, first)
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE memory_records SET version=2,updated_at=? WHERE memory_id=?",
+            (utc_storage(_NOW + timedelta(seconds=1)), str(ids.memory)),
+        )
+    _insert_authority(engine, _authority_values(ids, memory_version=2))
+
+    with engine.begin() as connection:
+        assert [
+            tuple(row)
+            for row in connection.exec_driver_sql(
+                "SELECT memory_version FROM memory_record_child_authorities "
+                "WHERE memory_id=? ORDER BY memory_version",
+                (str(ids.memory),),
+            )
+        ] == [(1,), (2,)]
+        assert (
+            connection.exec_driver_sql(
+                "PRAGMA foreign_key_check(memory_record_child_authorities)"
+            ).first()
+            is None
+        )
+        with pytest.raises(IntegrityError, match="authority is immutable"):
+            connection.exec_driver_sql(
+                "UPDATE memory_record_child_authorities SET decision_policy_version=? "
+                "WHERE memory_id=? AND memory_version=1",
+                ("phase1-v2", str(ids.memory)),
+            )
+        connection.exec_driver_sql(
+            "DELETE FROM memory_record_child_authorities WHERE memory_id=? AND memory_version=1",
+            (str(ids.memory),),
+        )
+        assert [
+            tuple(row)
+            for row in connection.exec_driver_sql(
+                "SELECT memory_version FROM memory_record_child_authorities"
+            )
+        ] == [(2,)]
+    engine.dispose()
+
+
+def _set(field: str, value: object) -> Callable[[dict[str, object]], None]:
+    def mutate(values: dict[str, object]) -> None:
+        values[field] = value
+
+    return mutate
+
+
+def _duplicate_sources(values: dict[str, object]) -> None:
+    source = json.loads(str(values["source_receipt_ids_json"]))[0]
+    values["source_receipt_ids_json"] = json.dumps([source, source], separators=(",", ":"))
+
+
+def _commitment_with_noncanonical_pad_bits(commitment_json: object) -> str:
+    commitment = json.loads(str(commitment_json))
+    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
+    value = commitment["value_b64"]
+    final_sextet = alphabet.index(value[-2])
+    assert final_sextet % 4 == 0
+    commitment["value_b64"] = value[:-2] + alphabet[final_sextet + 1] + "="
+    return json.dumps(commitment, sort_keys=True, separators=(",", ":"))
+
+
+@pytest.mark.parametrize(
+    "field",
+    (
+        "proposal_authority_commitment_json",
+        "final_claim_commitment_json",
+        "commitment_json",
+    ),
+)
+def test_0020_rejects_noncanonical_base64_pad_bits_in_every_commitment(
+    tmp_path: Path,
+    field: str,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values[field] = _commitment_with_noncanonical_pad_bits(values[field])
+
+    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+def test_0020_rejects_json_escaped_uuid_spelling_in_source_receipts(tmp_path: Path) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    source = str(ids.source_receipts[0])
+    escaped_source = f"\\u{ord(source[0]):04x}{source[1:]}"
+    values["source_receipt_ids_json"] = f'["{escaped_source}"]'
+
+    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+@pytest.mark.parametrize("field", ("approved_at", "valid_until"))
+@pytest.mark.parametrize(
+    "invalid_value",
+    (
+        "0000-09-20T09:00:00.000000Z",
+        "2026-00-20T09:00:00.000000Z",
+        "2026-13-20T09:00:00.000000Z",
+        "2026-09-00T09:00:00.000000Z",
+        "2026-09-31T09:00:00.000000Z",
+        "2026-02-29T09:00:00.000000Z",
+        "2026-09-20T24:00:00.000000Z",
+        "2026-09-20T09:60:00.000000Z",
+        "2026-09-20T09:00:60.000000Z",
+    ),
+)
+def test_0020_rejects_invalid_calendar_and_clock_domains(
+    tmp_path: Path,
+    field: str,
+    invalid_value: str,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values[field] = invalid_value
+
+    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+@pytest.mark.parametrize("field", ("approved_at", "valid_until"))
+@pytest.mark.parametrize(
+    "valid_value",
+    (
+        "0001-01-01T00:00:00.000001Z",
+        "2000-02-29T12:34:56.123456Z",
+        "9999-12-31T23:59:59.999999Z",
+    ),
+)
+def test_0020_preserves_canonical_calendar_extremes_and_leap_day(
+    tmp_path: Path,
+    field: str,
+    valid_value: str,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values[field] = valid_value
+
+    _insert_authority(engine, values)
+
+    with engine.connect() as connection:
+        stored = connection.exec_driver_sql(
+            f"SELECT {field} FROM memory_record_child_authorities"
+        ).scalar_one()
+    assert stored == valid_value
+    engine.dispose()
+
+
+@pytest.mark.parametrize(
+    "valid_until",
+    (
+        None,
+        "2026-09-19T09:00:00.654321Z",
+        "2026-09-21T09:00:00.123456Z",
+    ),
+)
+def test_0020_preserves_null_past_and_future_validity(
+    tmp_path: Path,
+    valid_until: str | None,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values["valid_until"] = valid_until
+
+    _insert_authority(engine, values)
+
+    with engine.connect() as connection:
+        stored = connection.exec_driver_sql(
+            "SELECT valid_until FROM memory_record_child_authorities"
+        ).scalar_one()
+    assert stored == valid_until
+    engine.dispose()
+
+
+@pytest.mark.parametrize(
+    "mutate",
+    (
+        _set("memory_version", 0),
+        _set("guardian_generation", 0),
+        _set("child_profile_class", "adult"),
+        _set("kind", "working"),
+        _set("audience", "subject_private"),
+        _set("sensitivity", "secret"),
+        _set("decision_kind", "reject"),
+        _set("approved_at", "2026-09-20T09:00:00+00:00"),
+        _set("valid_until", "2026-09-21T09:00:00+00:00"),
+        _set("proposal_authority_commitment_json", " " + _commitment(2)),
+        _set(
+            "final_claim_commitment_json",
+            '{"algorithm":"SHA-256","key_id":"record-authority-key-3",'
+            '"value_b64":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}',
+        ),
+        _set("commitment_json", _commitment(4).replace("record-authority-key-4", "bad key")),
+        _set("source_receipt_ids_json", '[ "00000000-0000-0000-0000-000000000001" ]'),
+        _set("source_receipt_ids_json", "[1]"),
+        _set("approval_grant_id", "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA"),
+        _duplicate_sources,
+    ),
+)
+def test_0020_rejects_noncanonical_or_out_of_domain_authority_rows(
+    tmp_path: Path,
+    mutate: Callable[[dict[str, object]], None],
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    mutate(values)
+
+    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+@pytest.mark.parametrize(
+    "field",
+    (
+        "memory_id",
+        "child_consent_receipt_id",
+        "action_proposal_id",
+        "approval_grant_id",
+    ),
+)
+def test_0020_exact_references_reject_missing_canonical_parents(
+    tmp_path: Path,
+    field: str,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values[field] = str(uuid4())
+
+    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+def test_0020_exact_proposal_capture_rejects_missing_version(tmp_path: Path) -> None:
+    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    values = _authority_values(ids)
+    values["proposal_version"] = 2
+
+    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
+        _insert_authority(engine, values)
+    engine.dispose()
+
+
+def test_0020_empty_downgrade_is_allowed(tmp_path: Path) -> None:
+    path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    engine.dispose()
+
+    command.downgrade(_config(path), "0019_child_memory_proposal_auth")
+
+    downgraded = create_sqlcipher_engine(path, _KEY)
+    try:
+        with downgraded.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM sqlite_master WHERE type='table' "
+                    "AND name='memory_record_child_authorities'"
+                ).scalar_one()
+                == 0
+            )
+    finally:
+        downgraded.dispose()
+
+
+def test_0020_populated_downgrade_refuses_evidence_loss(tmp_path: Path) -> None:
+    path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    _insert_authority(engine, _authority_values(ids))
+    engine.dispose()
+
+    with pytest.raises(RuntimeError, match="refusing to erase child memory record authority"):
+        command.downgrade(_config(path), "0019_child_memory_proposal_auth")
+
+    preserved = create_sqlcipher_engine(path, _KEY)
+    try:
+        with preserved.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_record_child_authorities"
+                ).scalar_one()
+                == 1
+            )
+            assert (
+                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
+                == "0020_child_memory_record_auth"
+            )
+    finally:
+        preserved.dispose()

## tests/integration/storage/test_migrations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_migrations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
index 3d0e860..b50f461 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_migrations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_migrations.py
@@ -45,20 +45,21 @@ EXPECTED_TABLES = {
     "cost_ledger",
     "runtime_settings",
     "reachy_core_tx_sequences",
     "reachy_duplex_correlations",
 }
 EXPECTED_TRIGGERS = {"audit_receipts_no_update", "audit_receipts_no_delete"}
 EXPECTED_HEAD_TRIGGERS = EXPECTED_TRIGGERS | {
     "action_proposals_admin_session_binding",
     "action_proposals_session_binding_immutable",
     "admin_sessions_action_binding_immutable",
+    "memory_record_child_authorities_no_update",
 }
 TASK1_TABLES = {
     "subjects",
     "current_owner_authority",
     "consent_receipts",
     "guest_disclosure_challenges",
     "guest_session_consent_receipts",
     "enrollment_sessions",
     "biometric_templates",
     "subject_revocation_outbox",
@@ -69,20 +70,22 @@ TASK1_TABLES = {
     "admin_sessions",
     "action_proposals",
     "action_execution_claims",
     "action_receipts",
     "timers",
 }
 MEMORY_TABLES = {
     "memory_records",
     "memory_proposals",
     "memory_proposal_child_authorities",
+    "memory_record_child_authorities",
+    "child_memory_approval_locators",
 }
 PRIVACY_TABLES = {
     "privacy_post_response_jobs",
     "privacy_post_response_component_jobs",
 }
 OWNER_AUTH_TABLES = {
     "prepared_mutations",
     "lan_origin_commissioning",
     "lan_admin_sessions",
     "lan_origin_cleanup_jobs",
@@ -113,21 +116,21 @@ EXPECTED_HEAD_TABLES = (
     | PRIVACY_TABLES
     | OWNER_AUTH_TABLES
     | LIFECYCLE_TABLES
     | WEBAUTHN_TABLES
     | LOCAL_PRESENCE_TABLES
     | BACKUP_TABLES
 )
 MAX_QUOTE_MICROS_SGD = 1_000_000_000_000
 
 assert len(EXPECTED_TABLES) == 17
-assert len(EXPECTED_HEAD_TABLES) == 54
+assert len(EXPECTED_HEAD_TABLES) == 56
 
 PRIVACY_ACK_NAMES = {
     "reachy",
     "stt",
     "llm",
     "tts",
     "outputs",
     "graph",
     "ephemeral",
     "identity_buffers",
@@ -264,27 +267,33 @@ def _private_path(tmp_path: Path, name: str) -> Path:
     return root / name
 
 
 def _config(path: Path, key: bytes = KEY) -> Config:
     config = Config("apps/core/alembic.ini")
     config.attributes["sqlcipher_path"] = path
     config.attributes["sqlcipher_key"] = key
     return config
 
 
-def test_release_migration_graph_has_single_child_memory_proposal_authority_head(
+def test_release_migration_graph_has_single_child_memory_approval_locator_head(
     tmp_path: Path,
 ) -> None:
     config = _config(_private_path(tmp_path, "single-head.db"))
     script = ScriptDirectory.from_config(config)
 
-    assert script.get_heads() == ["0019_child_memory_proposal_auth"]
+    assert script.get_heads() == ["0021_child_memory_locators"]
+    assert script.get_revision("0021_child_memory_locators").down_revision == (
+        "0020_child_memory_record_auth"
+    )
+    assert script.get_revision("0020_child_memory_record_auth").down_revision == (
+        "0019_child_memory_proposal_auth"
+    )
     assert script.get_revision("0019_child_memory_proposal_auth").down_revision == (
         "0018_owner_backup_page_index"
     )
     assert script.get_revision("0018_owner_backup_page_index").down_revision == (
         "0017_failed_backup_creation"
     )
     assert script.get_revision("0017_failed_backup_creation").down_revision == (
         "0016_private_beta_child_trial_consent"
     )
     assert script.get_revision("0016_private_beta_child_trial_consent").down_revision == (
@@ -369,21 +378,21 @@ def test_upgrade_from_old_0010_rebuilds_webauthn_challenge_restore_checks(
             _insert_restore_webauthn_challenge(
                 db,
                 challenge_id=_owner_auth_uuid(9703),
                 purpose="restore_admin",
             )
         assert db.execute(
             "SELECT purpose FROM webauthn_challenges WHERE id=?",
             (_owner_auth_uuid(9702),),
         ).fetchone() == ("restore",)
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0019_child_memory_proposal_auth",)
+            ("0021_child_memory_locators",)
         ]
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "argon2-legacy-preserve.db")
     config = _config(path)
@@ -401,21 +410,21 @@ def test_0014_argon2id_migration_preserves_legacy_verifier_rows(
             digest=b"d" * 32,
         )
     finally:
         db.close()
 
     command.upgrade(config, "head")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0019_child_memory_proposal_auth",)
+            ("0021_child_memory_locators",)
         ]
         assert db.execute(
             "SELECT verifier_scheme,verifier_salt,verifier_hmac FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("scrypt-sha256-v1", b"s" * 16, b"d" * 32)
     finally:
         db.close()
 
     command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
@@ -452,21 +461,21 @@ def test_0014_argon2id_downgrade_refuses_new_verifiers_fail_closed(
         )
     finally:
         db.close()
 
     with pytest.raises(RuntimeError, match="argon2id verifier downgrade refused"):
         command.downgrade(config, "0013_restore_webauthn_challenge_compat")
 
     db = open_sqlcipher(path, KEY)
     try:
         assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-            ("0019_child_memory_proposal_auth",)
+            ("0021_child_memory_locators",)
         ]
         assert db.execute(
             "SELECT verifier_scheme FROM auth_credentials WHERE id=?",
             (credential_id,),
         ).fetchone() == ("argon2id-v1$m=65536,t=3,p=1",)
     finally:
         db.close()
 
 
 def test_0014_argon2id_migration_rejects_legacy_factor_scheme_mismatch_before_rewrite(
@@ -1747,43 +1756,43 @@ def test_foundation_upgrade_downgrade_upgrade(tmp_path: Path) -> None:
 
 def test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-state.db")
     command.upgrade(_config(path), "head")
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0019_child_memory_proposal_auth",
+        "0021_child_memory_locators",
     ) == {
-        "database_head": "0019_child_memory_proposal_auth",
+        "database_head": "0021_child_memory_locators",
         "search_feature": "absent",
     }
 
 
 def test_lifecycle_migration_state_verifier_rejects_arbitrary_main_head(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-main-drift.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute("DELETE FROM alembic_version")
     db.execute("INSERT INTO alembic_version (version_num) VALUES (?)", ("9999_backdoor",))
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0019_child_memory_proposal_auth",
+            "0021_child_memory_locators",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-drift.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1793,39 +1802,39 @@ def test_lifecycle_migration_state_verifier_rejects_arbitrary_search_namespace(
         "INSERT INTO alembic_version_experimental_search (version_num) VALUES (?)",
         ("search_9999_backdoor",),
     )
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0019_child_memory_proposal_auth",
+            "0021_child_memory_locators",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_search_tables_without_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-table-without-namespace.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0019_child_memory_proposal_auth",
+            "0021_child_memory_locators",
         )
 
 
 def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-exact.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1836,23 +1845,23 @@ def test_lifecycle_migration_state_verifier_accepts_exact_search_namespace(
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     assert storage_commands._verify_installed_migration_state(
         path,
         KEY,
-        "0019_child_memory_proposal_auth",
+        "0021_child_memory_locators",
     ) == {
-        "database_head": "0019_child_memory_proposal_auth",
+        "database_head": "0021_child_memory_locators",
         "search_feature": "present",
     }
 
 
 def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_table(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-missing-table.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -1864,21 +1873,21 @@ def test_lifecycle_migration_state_verifier_rejects_search_namespace_missing_tab
         ("search_0001_experimental_search",),
     )
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0019_child_memory_proposal_auth",
+            "0021_child_memory_locators",
         )
 
 
 @pytest.mark.parametrize(
     "extra_table",
     (
         "alembic_version_experimental_search_shadow",
         "experimental_search_shadow",
         "search_capabilities_shadow",
     ),
@@ -1900,21 +1909,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_ta
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute(f"CREATE TABLE {extra_table} (id TEXT PRIMARY KEY)")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0019_child_memory_proposal_auth",
+            "0021_child_memory_locators",
         )
 
 
 def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_view(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "lifecycle-search-extra-view.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
     db.execute(
@@ -1927,21 +1936,21 @@ def test_lifecycle_migration_state_verifier_rejects_unexpected_search_feature_vi
     db.execute("CREATE TABLE search_capabilities (id TEXT PRIMARY KEY)")
     db.execute("CREATE TABLE experimental_search_attempts (id TEXT PRIMARY KEY)")
     db.execute("CREATE VIEW experimental_search_shadow AS SELECT id FROM search_capabilities")
     db.commit()
     db.close()
 
     with pytest.raises(storage_commands.InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_installed_migration_state(
             path,
             KEY,
-            "0019_child_memory_proposal_auth",
+            "0021_child_memory_locators",
         )
 
 
 def test_revision_0001_ignores_tables_added_to_future_application_metadata(
     tmp_path: Path,
 ) -> None:
     future = Table("future_phase_table", metadata, Column("id", Integer, primary_key=True))
     try:
         path = _private_path(tmp_path, "frozen-0001.db")
         command.upgrade(_config(path), "0001_foundation")
@@ -2007,21 +2016,21 @@ def test_downgrade_ddl_is_atomic_when_revision_fails(
         raise RuntimeError("injected downgrade failure")
 
     monkeypatch.setattr(MetaData, "drop_all", drop_then_fail)
     with pytest.raises(RuntimeError, match="injected downgrade failure"):
         command.downgrade(config, "base")
 
     db = open_sqlcipher(path, KEY)
     assert _non_sqlite_tables(db) == EXPECTED_HEAD_TABLES
     assert _triggers(db) == EXPECTED_HEAD_TRIGGERS
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0019_child_memory_proposal_auth",)
+        ("0021_child_memory_locators",)
     ]
     db.close()
 
 
 def test_enrollment_template_binding_columns_are_migrated(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "biometric-template-binding.db")
     command.upgrade(_config(path), "head")
     db = open_sqlcipher(path, KEY)
@@ -2084,21 +2093,21 @@ def test_enrollment_template_binding_columns_are_migrated(
     db = open_sqlcipher(path, KEY)
     reupgraded_template_columns = {
         str(row[1]): tuple(row) for row in db.execute("PRAGMA table_info('biometric_templates')")
     }
     reupgraded_enrollment_columns = {
         str(row[1]): tuple(row) for row in db.execute("PRAGMA table_info('enrollment_sessions')")
     }
     assert "enrollment_session_id" in reupgraded_template_columns
     assert "synthetic_template_id" in reupgraded_enrollment_columns
     assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [
-        ("0019_child_memory_proposal_auth",)
+        ("0021_child_memory_locators",)
     ]
     db.close()
 
 
 def test_0007_adds_content_minimized_privacy_post_response_jobs(
     tmp_path: Path,
 ) -> None:
     path = _private_path(tmp_path, "privacy-post-response.db")
     config = _config(path)
     command.upgrade(config, "0007_privacy_post_response_jobs")

## tests/integration/storage/test_owner_action_sessions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_owner_action_sessions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_action_sessions.py
index 44dcfd9..23a44a9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_owner_action_sessions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_action_sessions.py
@@ -259,13 +259,13 @@ def test_downgrade_refuses_admin_backed_proposals(migrated_database):
     with migrated_database.engine.begin() as connection:
         _insert_raw(connection, values)
     with pytest.raises(RuntimeError, match="admin-backed action proposal downgrade refused"):
         command.downgrade(_config(migrated_database.path), "0014_argon2id_human_credentials")
     with migrated_database.engine.connect() as connection:
         assert connection.exec_driver_sql(
             "SELECT admin_session_id FROM action_proposals"
         ).scalar_one() == _owner_auth_uuid(9103)
         assert (
             connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
-            == "0019_child_memory_proposal_auth"
+            == "0021_child_memory_locators"
         )
         assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []

## tests/integration/storage/test_durable_face_liveness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_durable_face_liveness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_durable_face_liveness.py
index 8359c69..80f8e45 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_durable_face_liveness.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_durable_face_liveness.py
@@ -629,14 +629,14 @@ async def test_storage_and_public_audit_retain_no_observations_or_raw_binding(
             supplied.proposal_id,
             supplied.turn_id,
             supplied.idempotency_key,
             supplied.session_id,
             supplied.subject_id,
         ):
             assert raw_id is not None
             assert str(raw_id) not in retained
         assert '"steps"' not in retained
         assert "blink" not in retained
-        assert revision == "0019_child_memory_proposal_auth"
+        assert revision == "0021_child_memory_locators"
         assert "identity_challenges" not in tables
     finally:
         await factory.aclose()

## tests/integration/storage/test_enrolled_face_templates.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_enrolled_face_templates.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_enrolled_face_templates.py
index d87ffef..92cd0e8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_enrolled_face_templates.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_enrolled_face_templates.py
@@ -372,21 +372,21 @@ async def test_reader_scope_filters_and_operations_do_not_write(
             )
             assert result.templates == ()
         assert await enrolled.reader.revalidate(enrolled.snapshot) == enrolled.snapshot
         assert _counts(migrated_database) == before
         assert not any(
             hasattr(enrolled.reader, name) for name in ("insert", "update", "delete", "decrypt")
         )
         with migrated_database.engine.connect() as connection:
             assert (
                 connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
-                == "0019_child_memory_proposal_auth"
+                == "0021_child_memory_locators"
             )
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("state", ("calibrating", "revoked", "expired"))
 async def test_unapproved_revoked_or_expired_template_is_not_eligible(
     migrated_database: MigratedDatabase,
     clock,
     state: str,
 ) -> None:

## tests/integration/deploy/test_core_macos_lifecycle.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/deploy/test_core_macos_lifecycle.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
index 15fd094..c3e3535 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/deploy/test_core_macos_lifecycle.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/deploy/test_core_macos_lifecycle.py
@@ -667,21 +667,21 @@ def test_storage_migration_graph_rejects_non_linear_edge(tmp_path: Path) -> None
 
     with pytest.raises(InstallationError, match="phase1 migration graph mismatch"):
         storage_commands._verify_linear_migration_graph(versions)
 
 
 def test_storage_migration_graph_accepts_packaged_current_authoritative_head() -> None:
     root = Path(__file__).resolve().parents[3]
 
     assert (
         storage_commands._verify_linear_migration_graph(root / "apps/core/migrations/versions")
-        == "0019_child_memory_proposal_auth"
+        == "0021_child_memory_locators"
     )
 
 
 def test_storage_migration_graph_derives_newer_linear_authoritative_heads(tmp_path: Path) -> None:
     versions = tmp_path / "versions"
     versions.mkdir()
     previous: str | None = None
     for number in range(1, 13):
         revision = f"{number:04d}_migration"
         (versions / f"{revision}.py").write_text(

## tests/security/test_identity_negative_reachability.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/security/test_identity_negative_reachability.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_identity_negative_reachability.py
index bcc53f6..269dd91 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/security/test_identity_negative_reachability.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_identity_negative_reachability.py
@@ -190,15 +190,15 @@ async def test_head_migrated_sqlcipher_schema_excludes_unknown_candidates(tmp_pa
                 "SELECT version_num FROM alembic_version"
             ).scalar_one()
             schema = [
                 dict(row)
                 for row in connection.exec_driver_sql(
                     "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
                 ).mappings()
             ]
 
         assert isinstance(cipher_version, str) and cipher_version
-        assert revision == "0019_child_memory_proposal_auth"
+        assert revision == "0021_child_memory_locators"
         tables = {row["name"] for row in schema if row["type"] == "table"}
         assert {"subjects", "biometric_templates", "enrollment_sessions"} <= tables
         assert "unknown_identity_candidates" not in tables
         _assert_no_passive_identity(schema)

## tests/security/test_scenario_guard.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/security/test_scenario_guard.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
index c58e684..f7418eb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/security/test_scenario_guard.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/security/test_scenario_guard.py
@@ -1388,26 +1388,29 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     assert "0010_production_webauthn" in makefile
     assert "0011_local_presence_recovery" in makefile
     assert "0012_managed_backups" in makefile
     assert "0013_restore_webauthn_challenge_compat" in makefile
     assert "0014_argon2id_human_credentials" in makefile
     assert "0015_owner_action_sessions" in makefile
     assert "0016_private_beta_child_trial_consent" in makefile
     assert "0017_failed_backup_creation" in makefile
     assert "0018_owner_backup_page_index" in makefile
     assert "0019_child_memory_proposal_auth" in makefile
-    assert '[("0019_child_memory_proposal_auth",)]' in makefile
+    assert "0020_child_memory_record_auth" in makefile
+    assert "0021_child_memory_locators" in makefile
+    assert '[("0021_child_memory_locators",)]' in makefile
     assert "private_beta_child_trial" in makefile
     assert "guardian_generation IS NOT NULL" in makefile
     assert '"lifecycle_action_results" in lifecycle_tables' in makefile
     assert '"local_presence_receipts" in lifecycle_tables' in makefile
     assert '"managed_backups" in lifecycle_tables' in makefile
+    assert '"child_memory_approval_locators" in lifecycle_tables' in makefile
     assert '"synthetic_template_id" in enrollment_columns' in makefile
     assert '"enrollment_session_id" in template_columns' in makefile
     assert '"content_json" in memory_columns' in makefile
     assert '"confidence_micros" in proposal_columns' in makefile
     assert '{"state", "claim_id", "announcement_receipt_id"} <= timer_columns' in makefile
     assert (
         '{"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns'
         in makefile
     )
     assert '("admin_sessions", "admin_session_id", "id") in lan_session_fk' in makefile
@@ -1470,20 +1473,26 @@ with Path(os.environ["TUNTUN_UV_LOG"]).open("a", encoding="utf-8") as handle:
     )
     assert force_include["migrations/versions/0017_failed_backup_creation.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
     )
     assert force_include["migrations/versions/0018_owner_backup_page_index.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
     )
     assert force_include["migrations/versions/0019_child_memory_proposal_auth.py"] == (
         "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
     )
+    assert force_include["migrations/versions/0020_child_memory_record_auth.py"] == (
+        "tuntun_core/_migration_assets/migrations/versions/0020_child_memory_record_auth.py"
+    )
+    assert force_include["migrations/versions/0021_child_memory_locators.py"] == (
+        "tuntun_core/_migration_assets/migrations/versions/0021_child_memory_locators.py"
+    )
     assert all("policies/default.yaml" not in source for source in force_include)
 
 
 def test_guard_is_active_before_a_failing_yaml_import_and_error_is_content_free(
     tmp_path: Path,
 ) -> None:
     shadow = tmp_path / "shadow"
     shadow.mkdir()
     marker = tmp_path / "guard-state.txt"
     (shadow / "yaml.py").write_text(

## tests/unit/test_package_smoke.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/test_package_smoke.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
index 2e40552..4549b3b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/test_package_smoke.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/test_package_smoke.py
@@ -68,27 +68,46 @@ def test_core_wheel_smoke_assertions_track_packaged_migration_head() -> None:
     ) in makefile
     assert (
         force_include["migrations/versions/0019_child_memory_proposal_auth.py"]
         == "tuntun_core/_migration_assets/migrations/versions/"
         "0019_child_memory_proposal_auth.py"
     )
     assert (
         'assert (config_path.parent / "migrations" / "versions" / '
         '"0019_child_memory_proposal_auth.py").is_file()'
     ) in makefile
+    assert (
+        force_include["migrations/versions/0020_child_memory_record_auth.py"]
+        == "tuntun_core/_migration_assets/migrations/versions/"
+        "0020_child_memory_record_auth.py"
+    )
+    assert (
+        'assert (config_path.parent / "migrations" / "versions" / '
+        '"0020_child_memory_record_auth.py").is_file()'
+    ) in makefile
+    assert (
+        force_include["migrations/versions/0021_child_memory_locators.py"]
+        == "tuntun_core/_migration_assets/migrations/versions/"
+        "0021_child_memory_locators.py"
+    )
+    assert (
+        'assert (config_path.parent / "migrations" / "versions" / '
+        '"0021_child_memory_locators.py").is_file()'
+    ) in makefile
     assert (
         'assert db.execute("SELECT version_num FROM alembic_version").fetchall() '
-        '== [("0019_child_memory_proposal_auth",)]'
+        '== [("0021_child_memory_locators",)]'
     ) in makefile
     assert "private_beta_child_trial" in makefile
     assert "guardian_generation IS NOT NULL" in makefile
     assert '"webauthn_credentials" in lifecycle_tables' in makefile
+    assert '"child_memory_approval_locators" in lifecycle_tables' in makefile
 
 
 def test_core_wheel_smoke_assertions_track_live_cloud_resource_bundle() -> None:
     makefile = (_ROOT / "Makefile").read_text()
 
     assert "load_packaged_live_cloud_poc_resource_bundle" in makefile
     assert "bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC))" in makefile
     assert 'bundle.resource_sha256("provider-defaults")' in makefile
     assert "bundle.provider_defaults_path.is_file()" in makefile
     assert 'bundle.resource_sha256("offline-prompt-timer-due")' in makefile

## apps/core/src/tuntun_core/services/actions/assurance.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/assurance.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/assurance.py
index e69de29..cb6133f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/assurance.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/assurance.py
@@ -0,0 +1,31 @@
+from __future__ import annotations
+
+from tuntun_contracts.actions import ActionProposalDraft, MemoryActionDraft
+from tuntun_contracts.policy import AssuranceLevel
+from tuntun_core.services.policy.action_registry import ActionRule
+from tuntun_core.services.policy.assurance import required_assurance_floor
+
+_CHILD_MEMORY_DECISIONS = frozenset(
+    {
+        "memory.approve",
+        "memory.edit_approve",
+        "memory.reject",
+    }
+)
+
+
+def proposal_assurance(
+    rule: ActionRule,
+    draft: ActionProposalDraft,
+) -> AssuranceLevel:
+    configured = rule.assurance
+    if (
+        type(draft) is MemoryActionDraft
+        and draft.action_name in _CHILD_MEMORY_DECISIONS
+        and draft.child_decision_evidence is not None
+    ):
+        return required_assurance_floor(
+            configured,
+            AssuranceLevel.PASSKEY_VERIFIED,
+        )
+    return configured

## apps/core/src/tuntun_core/services/actions/validator.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/validator.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/validator.py
index 7bdf2a5..f73f708 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/validator.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/validator.py
@@ -1,20 +1,21 @@
 from __future__ import annotations
 
 from datetime import datetime
 from typing import Protocol, cast
 
 from pydantic import ValidationError
 from tuntun_contracts.actions import ActionBinding, ActionProposalDraft, ValidatedActionProposal
 from tuntun_contracts.memory import ProposalContext
 from tuntun_core.services.policy.action_registry import ActionRegistry
 
+from .assurance import proposal_assurance
 from .provider_registry import PHASE1_ACTION_PROVIDER_ACTIONS
 
 
 class ClockPort(Protocol):
     def now(self) -> datetime: ...
 
 
 class ResourceScopePort(Protocol):
     def build(self, draft: object) -> str: ...
 
@@ -67,12 +68,12 @@ class ActionValidator:
             resource_id=validated_draft.resource_id,
             parameter_commitment=validated_draft.parameters_commitment,
             policy_version=rule.version,
             session_id=context.session_id,
             subject_id=context.actor_subject_id,
         )
         return ValidatedActionProposal(
             draft=validated_draft,
             binding=binding,
             resource_scope=self._scopes.build(validated_draft),
-            required_assurance=rule.assurance.value,
+            required_assurance=proposal_assurance(rule, validated_draft).value,
         )

## apps/core/src/tuntun_core/services/actions/policy_requests.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/policy_requests.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/policy_requests.py
index 1e1ed89..66c4daa 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/policy_requests.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/policy_requests.py
@@ -1,16 +1,17 @@
 from __future__ import annotations
 
 from pydantic import ValidationError
 from tuntun_contracts.actions import ValidatedActionProposal
-from tuntun_contracts.policy import AuthContext, PolicyRequest
+from tuntun_contracts.policy import AssuranceLevel, AuthContext, PolicyRequest
 from tuntun_core.services.policy.action_registry import ActionRegistry
+from tuntun_core.services.policy.assurance import assurance_satisfies
 
 from .parameter_binding import ActionBindingVerifier
 
 
 class ActionPolicyRequestFactory:
     def __init__(
         self,
         registry: ActionRegistry,
         binding_verifier: ActionBindingVerifier,
     ) -> None:
@@ -35,17 +36,24 @@ class ActionPolicyRequestFactory:
         except ValidationError as exc:
             raise PermissionError("invalid_auth_context") from exc
         if revalidated_auth != auth:
             raise PermissionError("invalid_auth_context")
         self._bindings.require_exact(proposal.binding, revalidated_auth.binding)
         rule = self._registry.get(proposal.draft.action_name)
         if rule is None:
             raise PermissionError("unknown_action")
         if proposal.binding.policy_version != rule.version:
             raise PermissionError("policy_version_changed")
+        try:
+            proposal_floor = AssuranceLevel(proposal.required_assurance)
+        except (TypeError, ValueError) as exc:
+            raise PermissionError("invalid_proposal_required_assurance") from exc
+        if not assurance_satisfies(proposal_floor, rule.assurance):
+            raise PermissionError("proposal_required_assurance_below_registry_floor")
         return PolicyRequest(
             household_id=proposal.binding.household_id,
             subject_id=revalidated_auth.subject_id,
             action=proposal.draft,
             requested_risk=rule.risk,
             assurance=revalidated_auth.assurance,
+            proposal_required_assurance=proposal_floor,
         )

## apps/core/src/tuntun_core/services/actions/executor.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/executor.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/executor.py
index df205ac..d3d696b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/executor.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/executor.py
@@ -13,22 +13,23 @@ from uuid import UUID
 
 from pydantic import ValidationError
 from tuntun_contracts.actions import (
     ActionBinding,
     ActionReceipt,
     MemoryActionDraft,
     ProfileActionDraft,
     ValidatedActionProposal,
 )
 from tuntun_contracts.base import canonical_bytes
-from tuntun_contracts.policy import AuthContext, PolicyDecision, PolicyEffect
+from tuntun_contracts.policy import AssuranceLevel, AuthContext, PolicyDecision, PolicyEffect
 from tuntun_core.services.data_lifecycle.export import ActionResult
+from tuntun_core.services.policy.assurance import assurance_satisfies
 from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol
 
 from .claims import ActionExecutionClaim
 from .completion import ExternalActionCompletion as ExternalActionCompletion
 from .proposals import StagedActionProposal
 from .provider_registry import ActionProviderRegistration
 from .receipts import ActionReceiptValidator
 
 _EXTERNAL_RESULT_MEDIA_TYPE = "application/json"
 _PROFILE_EXPORT_RESULT_MEDIA_TYPE = "application/octet-stream"
@@ -352,20 +353,21 @@ class ActionExecutor:
         self,
         uow: object,
         proposal: ValidatedActionProposal,
         auth: AuthContext,
     ) -> ActionReceipt | PreparedExternalExecution:
         if type(proposal) is not ValidatedActionProposal or type(auth) is not AuthContext:
             raise PermissionError("validated_action_and_auth_required")
         request = self._policy_requests.build(proposal, auth)
         decision = await self._policy.decide_in_uow(uow, request)
         self._require_current_allow(decision, proposal)
+        self._require_proposal_assurance(proposal, auth)
         registration = self._providers.get(proposal.draft.action_name)
         self._require_exact_registration(registration, proposal)
         if registration.effect_kind == "database_local":
             execute = getattr(registration.provider, "execute_in_uow", None)
             if not callable(execute):
                 raise PermissionError("action_provider_not_registered")
             receipt = await execute(uow, proposal, auth)
             return self._receipt_validator.require_exact(
                 receipt,
                 proposal_id=proposal.draft.proposal_id,
@@ -405,20 +407,21 @@ class ActionExecutor:
     ) -> ActionProviderRegistration:
         if (
             type(proposal) is not ValidatedActionProposal
             or type(auth) is not AuthContext
             or type(provider_name) is not str
         ):
             raise PermissionError("validated_action_and_auth_required")
         request = self._policy_requests.build(proposal, auth)
         decision = await self._policy.decide_in_uow(uow, request)
         self._require_current_allow(decision, proposal)
+        self._require_proposal_assurance(proposal, auth)
         registration = self._providers.get(proposal.draft.action_name)
         self._require_exact_registration(registration, proposal)
         execute = getattr(registration.provider, "execute", None)
         if (
             registration.effect_kind != "external_post_commit"
             or registration.replay_policy not in {"deny", "idempotent_resume"}
             or registration.provider_name != provider_name
             or not callable(execute)
         ):
             raise PermissionError("action_provider_registration_changed")
@@ -470,20 +473,35 @@ class ActionExecutor:
         if decision.policy_version != proposal.binding.policy_version:
             raise PermissionError("policy_version_changed")
         if decision.expires_at <= self._clock.now():
             raise PermissionError("policy_decision_expired")
         if decision.effect is PolicyEffect.ALLOW:
             return
         if decision.effect is PolicyEffect.STEP_UP and decision.required_assurance is not None:
             raise PermissionError(f"{decision.required_assurance.value}_assurance_required")
         raise PermissionError(decision.reason_code)
 
+    @staticmethod
+    def _require_proposal_assurance(
+        proposal: ValidatedActionProposal,
+        auth: AuthContext,
+    ) -> None:
+        raw_floor = proposal.required_assurance
+        if type(raw_floor) is not str:
+            raise PermissionError("invalid_proposal_required_assurance")
+        try:
+            floor = AssuranceLevel(raw_floor)
+        except ValueError as exc:
+            raise PermissionError("invalid_proposal_required_assurance") from exc
+        if not assurance_satisfies(auth.assurance, floor):
+            raise PermissionError(f"{floor.value}_assurance_required")
+
     async def _prepare_external_in_uow(
         self,
         uow: object,
         proposal: ValidatedActionProposal,
         auth: AuthContext,
         registration: ActionProviderRegistration,
     ) -> PreparedExternalExecution:
         if type(auth.grant_id) is not UUID:
             raise PermissionError("external_action_grant_required")
         claims = getattr(uow, "action_execution_claims", None)

## apps/core/src/tuntun_core/services/policy/engine.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/policy/engine.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/policy/engine.py
index fe94fb7..bbab187 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/policy/engine.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/policy/engine.py
@@ -106,20 +106,28 @@ class PolicyEngine:
         action = request.action
         adapter = self._registry.draft_adapter(rule.action_name)
         if adapter is None or type(action) is not adapter:
             return self._decision(PolicyEffect.DENY, "invalid_action_draft", rule.version)
         try:
             validated = adapter.model_validate(action.model_dump(mode="python"))
         except ValidationError:
             return self._decision(PolicyEffect.DENY, "invalid_action_draft", rule.version)
         if validated != action:
             return self._decision(PolicyEffect.DENY, "invalid_action_draft", rule.version)
+        try:
+            revalidated_request = PolicyRequest.model_validate(
+                {field: getattr(request, field) for field in PolicyRequest.model_fields}
+            )
+        except (AttributeError, TypeError, ValidationError):
+            return self._decision(PolicyEffect.DENY, "invalid_policy_request", rule.version)
+        if revalidated_request != request:
+            return self._decision(PolicyEffect.DENY, "invalid_policy_request", rule.version)
         return None
 
     def _decide_registered(
         self,
         request: PolicyRequest,
         rule: ActionRule,
         profile_class: ProfileClass,
     ) -> PolicyDecision:
         if profile_class not in rule.allowed_profile_classes:
             if rule.mode == "mutation" and profile_class is ProfileClass.GUEST:
@@ -143,20 +151,25 @@ class PolicyEngine:
                 rule.version,
             )
         if profile_class is ProfileClass.GUEST:
             return self._decision(
                 PolicyEffect.DENY,
                 "guest_mutation_denied",
                 rule.version,
             )
         risk_floor = _RISK_ASSURANCE[effective_risk(rule.risk, request.requested_risk)]
         required = required_assurance_floor(rule.assurance, risk_floor)
+        if request.proposal_required_assurance is not None:
+            required = required_assurance_floor(
+                required,
+                request.proposal_required_assurance,
+            )
         if not assurance_satisfies(request.assurance, required):
             return self._decision(
                 PolicyEffect.STEP_UP,
                 "insufficient_assurance",
                 rule.version,
                 required=required,
             )
         return self._decision(PolicyEffect.ALLOW, "policy_allow", rule.version)
 
     def _decision(

## packages/contracts/src/tuntun_contracts/policy.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/src/tuntun_contracts/policy.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/src/tuntun_contracts/policy.py
index d77a155..fc857a0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/src/tuntun_contracts/policy.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/src/tuntun_contracts/policy.py
@@ -32,20 +32,21 @@ class PolicyEffect(StrEnum):
     DENY = "deny"
     STEP_UP = "step_up"
 
 
 class PolicyRequest(ContractModel):
     household_id: UUID
     subject_id: UUID | None
     action: ActionProposalDraft
     requested_risk: RiskTier
     assurance: AssuranceLevel
+    proposal_required_assurance: AssuranceLevel | None = None
 
 
 class PolicyDecision(ContractModel):
     effect: PolicyEffect
     reason_code: str
     policy_version: str
     required_assurance: AssuranceLevel | None
     expires_at: AwareDatetime
 
     @model_validator(mode="after")

## tests/unit/actions/test_action_validator.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/actions/test_action_validator.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/actions/test_action_validator.py
index 57c1bc8..1ad3d10 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/actions/test_action_validator.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/actions/test_action_validator.py
@@ -1,20 +1,26 @@
 from __future__ import annotations
 
 from datetime import UTC, datetime, timedelta
 from types import SimpleNamespace
+from typing import Literal
 from uuid import UUID, uuid4
 
 import pytest
-from tuntun_contracts.actions import TimerCreateActionDraft
+from pydantic import ValidationError
+from tuntun_contracts.actions import (
+    ChildMemoryDecisionEvidence,
+    MemoryActionDraft,
+    TimerCreateActionDraft,
+)
 from tuntun_contracts.base import Commitment
-from tuntun_contracts.memory import ProposalContext
+from tuntun_contracts.memory import PreferenceContent, ProposalContext
 from tuntun_contracts.policy import AssuranceLevel
 from tuntun_core.services.actions.parameter_binding import ActionResourceScopeBuilder
 from tuntun_core.services.actions.validator import ActionValidator
 from tuntun_core.services.policy.action_registry import ActionRegistry
 
 _NOW = datetime(2026, 9, 4, 14, 0, tzinfo=UTC)
 
 
 class _Clock:
     def now(self) -> datetime:
@@ -51,20 +57,68 @@ def _draft(**updates) -> TimerCreateActionDraft:
         "uncertainty_micros": 100_000,
         "expires_at": _NOW + timedelta(minutes=5),
         "idempotency_key": uuid4(),
         "duration_seconds": 60,
         "label": "tea",
     }
     values.update(updates)
     return TimerCreateActionDraft(**values)
 
 
+def _memory_decision_draft(
+    action_name: Literal["memory.approve", "memory.edit_approve", "memory.reject"],
+    *,
+    child_evidence: bool,
+) -> MemoryActionDraft:
+    memory_proposal_id = uuid4()
+    result_memory_id = None if action_name == "memory.reject" else uuid4()
+    return MemoryActionDraft(
+        proposal_id=uuid4(),
+        schema_version="1.0",
+        action_name=action_name,
+        resource_type="memory",
+        resource_id=memory_proposal_id,
+        parameters_commitment=_commitment(),
+        uncertainty_micros=100_000,
+        expires_at=_NOW + timedelta(minutes=5),
+        idempotency_key=uuid4(),
+        subject_id=uuid4(),
+        proposal_id_ref=memory_proposal_id,
+        expected_version=1,
+        decision="reject" if action_name == "memory.reject" else "approve",
+        edited_content=(
+            PreferenceContent(
+                category="food",
+                key="breakfast",
+                value="idli",
+                strength_micros=875_000,
+            )
+            if action_name == "memory.edit_approve"
+            else None
+        ),
+        child_decision_evidence=(
+            ChildMemoryDecisionEvidence(
+                original_kind="preference",
+                subject_authority_generation=2,
+                guardian_id=uuid4(),
+                guardian_generation=3,
+                child_consent_receipt_id=uuid4(),
+                proposal_authority_commitment=_commitment(),
+                result_memory_id=result_memory_id,
+                target_valid_until=None,
+            )
+            if child_evidence
+            else None
+        ),
+    )
+
+
 def test_validator_builds_exact_binding_and_scope() -> None:
     context = _context()
     draft = _draft()
     validator = ActionValidator(
         ActionRegistry.default(),
         ActionResourceScopeBuilder(),
         _Clock(),
     )
 
     proposal = validator.validate(draft, context)
@@ -117,20 +171,81 @@ def test_validator_rejects_constructed_model_with_missing_required_field() -> No
     validator = ActionValidator(
         ActionRegistry.default(),
         ActionResourceScopeBuilder(),
         _Clock(),
     )
 
     with pytest.raises(PermissionError, match="invalid_action_draft"):
         validator.validate(draft, _context())
 
 
+@pytest.mark.parametrize(
+    "action_name",
+    ("memory.approve", "memory.edit_approve", "memory.reject"),
+)
+def test_child_memory_decision_evidence_raises_only_that_proposal_to_passkey(
+    action_name: Literal["memory.approve", "memory.edit_approve", "memory.reject"],
+) -> None:
+    validator = ActionValidator(
+        ActionRegistry.default(),
+        ActionResourceScopeBuilder(),
+        _Clock(),
+    )
+
+    child = validator.validate(
+        _memory_decision_draft(action_name, child_evidence=True),
+        _context(),
+    )
+    adult = validator.validate(
+        _memory_decision_draft(action_name, child_evidence=False),
+        _context(),
+    )
+
+    assert child.required_assurance == AssuranceLevel.PASSKEY_VERIFIED.value
+    assert adult.required_assurance == AssuranceLevel.PIN_VERIFIED.value
+
+
+def test_validator_rejects_constructed_child_memory_evidence() -> None:
+    draft = _memory_decision_draft("memory.approve", child_evidence=True)
+    assert draft.child_decision_evidence is not None
+    malformed = draft.model_copy(
+        update={
+            "child_decision_evidence": draft.child_decision_evidence.model_copy(
+                update={"guardian_generation": 0}
+            )
+        }
+    )
+    validator = ActionValidator(
+        ActionRegistry.default(),
+        ActionResourceScopeBuilder(),
+        _Clock(),
+    )
+
+    with pytest.raises(PermissionError, match="invalid_action_draft"):
+        validator.validate(malformed, _context())
+
+
+def test_child_evidence_requires_original_kind_without_fallback() -> None:
+    evidence = _memory_decision_draft("memory.approve", child_evidence=True).child_decision_evidence
+    values = evidence.model_dump(mode="python", exclude={"original_kind"})
+    with pytest.raises(ValidationError, match="original_kind"):
+        ChildMemoryDecisionEvidence.model_validate(values, strict=True)
+
+
+@pytest.mark.parametrize("original_kind", (None, "working", "POLICY", "", 1, True))
+def test_child_evidence_rejects_invalid_original_kind(original_kind) -> None:
+    evidence = _memory_decision_draft("memory.approve", child_evidence=True).child_decision_evidence
+    values = {**evidence.model_dump(mode="python"), "original_kind": original_kind}
+    with pytest.raises(ValidationError, match="original_kind"):
+        ChildMemoryDecisionEvidence.model_validate(values, strict=True)
+
+
 @pytest.mark.parametrize(
     "resource_type",
     ("TIMER", "timer/../../secret", "timer:other"),
 )
 def test_scope_builder_rejects_noncanonical_resource_type(resource_type: str) -> None:
     malformed = _draft().model_construct(
         **{
             **_draft().model_dump(mode="python"),
             "resource_type": resource_type,
         }

## tests/unit/actions/test_policy_requests.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/actions/test_policy_requests.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/actions/test_policy_requests.py
index 26c995b..686f846 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/actions/test_policy_requests.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/actions/test_policy_requests.py
@@ -76,20 +76,49 @@ def test_policy_request_uses_registered_risk_and_consumed_auth() -> None:
     proposal = _proposal()
     factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())
 
     request = factory.build(proposal, _auth(proposal))
 
     assert request.household_id == proposal.binding.household_id
     assert request.subject_id == proposal.binding.subject_id
     assert request.action == proposal.draft
     assert request.requested_risk is RiskTier.LOW
     assert request.assurance is AssuranceLevel.CONFIRMED
+    assert request.proposal_required_assurance is AssuranceLevel.CONFIRMED
+
+
+def test_policy_request_preserves_stronger_proposal_assurance_floor() -> None:
+    original = _proposal()
+    proposal = original.model_copy(update={"required_assurance": "passkey_verified"})
+    factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())
+
+    request = factory.build(proposal, _auth(proposal))
+
+    assert request.proposal_required_assurance is AssuranceLevel.PASSKEY_VERIFIED
+
+
+def test_policy_request_rejects_floor_below_current_registry_rule() -> None:
+    original = _proposal()
+    proposal = original.model_copy(update={"required_assurance": "guest"})
+    factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())
+
+    with pytest.raises(PermissionError, match="proposal_required_assurance_below_registry_floor"):
+        factory.build(proposal, _auth(proposal))
+
+
+def test_policy_request_rejects_constructed_invalid_assurance_floor() -> None:
+    original = _proposal()
+    proposal = original.model_copy(update={"required_assurance": "biometric"})
+    factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())
+
+    with pytest.raises(PermissionError, match="invalid_validated_action_proposal"):
+        factory.build(proposal, _auth(proposal))
 
 
 def test_policy_request_rejects_any_auth_binding_substitution() -> None:
     proposal = _proposal()
     auth = _auth(proposal).model_copy(
         update={
             "binding": proposal.binding.model_copy(update={"turn_id": uuid4()}),
         }
     )
     factory = ActionPolicyRequestFactory(ActionRegistry.default(), ActionBindingVerifier())

## tests/unit/actions/test_executor.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/actions/test_executor.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/actions/test_executor.py
index 6b8e4a1..34ca4ca 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/actions/test_executor.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/actions/test_executor.py
@@ -633,20 +633,68 @@ async def test_action_executor_denies_step_up_before_provider_lookup() -> None:
         receipt_validator=ActionReceiptValidator(),
         clock=_Clock(),
     )
 
     with pytest.raises(PermissionError, match="pin_verified_assurance_required"):
         await executor.prepare_in_uow(object(), proposal, auth)
 
     assert providers.lookups == []
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("assurance", "assurance_source"),
+    (
+        (AssuranceLevel.CONFIRMED, "explicit_confirmation"),
+        (AssuranceLevel.RECOVERY_VERIFIED, "recovery"),
+    ),
+)
+async def test_action_executor_proposal_floor_cannot_be_bypassed_by_allow_policy(
+    assurance: AssuranceLevel,
+    assurance_source: str,
+) -> None:
+    original = _proposal()
+    proposal = original.model_copy(update={"required_assurance": "passkey_verified"})
+    auth = _auth(proposal).model_copy(
+        update={"assurance": assurance, "assurance_source": assurance_source}
+    )
+    providers = _Providers()
+    executor = ActionExecutor(
+        policy=_Policy(_decision(PolicyEffect.ALLOW)),
+        policy_requests=_PolicyRequests(),
+        providers=providers,
+        receipt_validator=ActionReceiptValidator(),
+        clock=_Clock(),
+    )
+
+    with pytest.raises(PermissionError, match="passkey_verified_assurance_required"):
+        await executor.prepare_in_uow(object(), proposal, auth)
+
+    assert providers.lookups == []
+
+
+@pytest.mark.asyncio
+async def test_action_executor_rejects_constructed_invalid_proposal_floor() -> None:
+    original = _proposal()
+    proposal = original.model_copy(update={"required_assurance": "biometric"})
+    executor = ActionExecutor(
+        policy=_Policy(_decision(PolicyEffect.ALLOW)),
+        policy_requests=_PolicyRequests(),
+        providers=_Providers(),
+        receipt_validator=ActionReceiptValidator(),
+        clock=_Clock(),
+    )
+
+    with pytest.raises(PermissionError, match="invalid_proposal_required_assurance"):
+        await executor.prepare_in_uow(object(), proposal, _auth(proposal))
+
+
 @pytest.mark.asyncio
 async def test_action_executor_runs_local_provider_in_exact_caller_uow() -> None:
     proposal = _proposal()
     auth = _auth(proposal)
     receipt = _receipt(proposal)
     provider = _LocalProvider(receipt)
     registration = ActionProviderRegistration(
         action_name="timer.create",
         effect_kind="database_local",
         replay_policy="not_applicable",
@@ -858,20 +906,54 @@ async def test_external_completion_rechecks_current_policy_and_exact_provider()
         provider.provider_name,
     )
 
     assert result is registration
     assert requests.calls == [(proposal, auth)]
     assert len(policy.calls) == 1
     assert policy.calls[0][0] is uow
     assert provider.calls == []
 
 
+@pytest.mark.asyncio
+async def test_external_completion_rechecks_proposal_assurance_floor() -> None:
+    original = _external_proposal()
+    proposal = original.model_copy(update={"required_assurance": "passkey_verified"})
+    auth = _auth(proposal)
+    provider = _ExternalProvider()
+    providers = _Providers(
+        ActionProviderRegistration(
+            action_name="reachy.gesture_test",
+            effect_kind="external_post_commit",
+            replay_policy="deny",
+            provider_name=provider.provider_name,
+            provider=provider,
+        )
+    )
+    executor = ActionExecutor(
+        policy=_Policy(_decision(PolicyEffect.ALLOW)),
+        policy_requests=_PolicyRequests(),
+        providers=providers,
+        receipt_validator=ActionReceiptValidator(),
+        clock=_Clock(),
+    )
+
+    with pytest.raises(PermissionError, match="passkey_verified_assurance_required"):
+        await executor.require_external_completion_in_uow(
+            object(),
+            proposal,
+            auth,
+            provider.provider_name,
+        )
+
+    assert providers.lookups == []
+
+
 @pytest.mark.asyncio
 async def test_external_completion_rejects_provider_substitution_before_io() -> None:
     proposal = _external_proposal()
     auth = _auth(proposal)
     provider = _ExternalProvider()
     executor = ActionExecutor(
         policy=_Policy(_decision(PolicyEffect.ALLOW)),
         policy_requests=_PolicyRequests(),
         providers=_Providers(
             ActionProviderRegistration(

## tests/unit/policy/test_risk_matrix.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/policy/test_risk_matrix.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/policy/test_risk_matrix.py
index 5baa2b9..e78f39b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/policy/test_risk_matrix.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/policy/test_risk_matrix.py
@@ -3,20 +3,21 @@ from __future__ import annotations
 from datetime import UTC, datetime
 from importlib.resources import files
 from pathlib import Path
 from types import SimpleNamespace
 from typing import cast
 from uuid import uuid4
 
 import pytest
 from tuntun_contracts.actions import (
     ACTION_RESOURCE_TYPE_BY_NAME,
+    MemoryActionDraft,
     ProviderActionDraft,
     SafetyActionDraft,
     TimerCreateActionDraft,
 )
 from tuntun_contracts.base import Commitment
 from tuntun_contracts.policy import (
     AssuranceLevel,
     PolicyEffect,
     PolicyRequest,
     RiskTier,
@@ -118,20 +119,54 @@ def _safety_request(action_name: str) -> PolicyRequest:
             uncertainty_micros=0,
             expires_at=_NOW,
             idempotency_key=uuid4(),
             reason_code="spoken_request",
         ),
         requested_risk=RiskTier.PERSONALIZATION,
         assurance=AssuranceLevel.GUEST,
     )
 
 
+def _memory_request(
+    *,
+    assurance: AssuranceLevel,
+    proposal_required_assurance: object | None = None,
+) -> PolicyRequest:
+    household_id = uuid4()
+    subject_id = uuid4()
+    memory_proposal_id = uuid4()
+    request = PolicyRequest(
+        household_id=household_id,
+        subject_id=subject_id,
+        action=MemoryActionDraft(
+            proposal_id=uuid4(),
+            schema_version="1.0",
+            action_name="memory.approve",
+            resource_type="memory",
+            resource_id=memory_proposal_id,
+            parameters_commitment=_commitment(),
+            uncertainty_micros=0,
+            expires_at=_NOW,
+            idempotency_key=uuid4(),
+            subject_id=subject_id,
+            proposal_id_ref=memory_proposal_id,
+            expected_version=1,
+            decision="approve",
+        ),
+        requested_risk=RiskTier.MEDIUM,
+        assurance=assurance,
+    )
+    if proposal_required_assurance is None:
+        return request
+    return request.model_copy(update={"proposal_required_assurance": proposal_required_assurance})
+
+
 def test_default_registry_has_exact_contract_action_coverage() -> None:
     registry = ActionRegistry.default()
 
     assert registry.names() == frozenset(ACTION_RESOURCE_TYPE_BY_NAME)
     assert all(registry.draft_adapter(name) is not None for name in registry.names())
     assert all(registry.get(name).allowed_profile_classes for name in registry.names())
 
 
 def test_packaged_default_policy_matches_repository_source() -> None:
     packaged = files("tuntun_core").joinpath("_policy_assets/default.yaml")
@@ -186,20 +221,78 @@ async def test_requested_risk_can_only_raise_required_assurance() -> None:
         _timer_request(
             assurance=AssuranceLevel.CONFIRMED,
             requested_risk=RiskTier.HIGH,
         )
     )
 
     assert decision.effect is PolicyEffect.STEP_UP
     assert decision.required_assurance is AssuranceLevel.PASSKEY_VERIFIED
 
 
+@pytest.mark.asyncio
+async def test_proposal_floor_steps_pin_up_to_passkey_and_allows_passkey() -> None:
+    engine = PolicyEngine(ActionRegistry.default(), _Profiles(ProfileClass.ADULT), _Clock())
+
+    step_up = await engine.decide(
+        _memory_request(
+            assurance=AssuranceLevel.PIN_VERIFIED,
+            proposal_required_assurance=AssuranceLevel.PASSKEY_VERIFIED,
+        )
+    )
+    allowed = await engine.decide(
+        _memory_request(
+            assurance=AssuranceLevel.PASSKEY_VERIFIED,
+            proposal_required_assurance=AssuranceLevel.PASSKEY_VERIFIED,
+        )
+    )
+
+    assert (step_up.effect, step_up.required_assurance) == (
+        PolicyEffect.STEP_UP,
+        AssuranceLevel.PASSKEY_VERIFIED,
+    )
+    assert allowed.effect is PolicyEffect.ALLOW
+
+
+@pytest.mark.asyncio
+async def test_recovery_cannot_substitute_for_proposal_passkey_floor() -> None:
+    engine = PolicyEngine(ActionRegistry.default(), _Profiles(ProfileClass.ADULT), _Clock())
+
+    decision = await engine.decide(
+        _memory_request(
+            assurance=AssuranceLevel.RECOVERY_VERIFIED,
+            proposal_required_assurance=AssuranceLevel.PASSKEY_VERIFIED,
+        )
+    )
+
+    assert (decision.effect, decision.required_assurance) == (
+        PolicyEffect.STEP_UP,
+        AssuranceLevel.PASSKEY_VERIFIED,
+    )
+
+
+@pytest.mark.asyncio
+async def test_policy_engine_denies_constructed_invalid_proposal_floor() -> None:
+    profiles = _Profiles(ProfileClass.ADULT)
+    engine = PolicyEngine(ActionRegistry.default(), profiles, _Clock())
+
+    decision = await engine.decide(
+        _memory_request(
+            assurance=AssuranceLevel.PIN_VERIFIED,
+            proposal_required_assurance="biometric",
+        )
+    )
+
+    assert decision.effect is PolicyEffect.DENY
+    assert decision.reason_code == "invalid_policy_request"
+    assert profiles.calls == []
+
+
 @pytest.mark.parametrize(
     ("actual", "required", "satisfies"),
     (
         (AssuranceLevel.GUEST, AssuranceLevel.GUEST, True),
         (AssuranceLevel.IDENTIFIED, AssuranceLevel.GUEST, True),
         (AssuranceLevel.CONFIRMED, AssuranceLevel.IDENTIFIED, True),
         (AssuranceLevel.PIN_VERIFIED, AssuranceLevel.CONFIRMED, True),
         (AssuranceLevel.PASSKEY_VERIFIED, AssuranceLevel.PIN_VERIFIED, True),
         (AssuranceLevel.CONFIRMED, AssuranceLevel.PIN_VERIFIED, False),
         (AssuranceLevel.RECOVERY_VERIFIED, AssuranceLevel.RECOVERY_VERIFIED, True),

## apps/core/src/tuntun_core/services/auth/owner_passkeys.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/auth/owner_passkeys.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/auth/owner_passkeys.py
index 917b186..9ea3b47 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/auth/owner_passkeys.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/auth/owner_passkeys.py
@@ -54,20 +54,21 @@ from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.persistence import (
     WebAuthnChallengeRecord,
     WebAuthnCredentialRecord,
 )
 from tuntun_core.services.auth.webauthn import (
     StoredWebAuthnCredential,
     WebAuthnCeremonyRejected,
     WebAuthnCeremonyVerifier,
     WebAuthnRelyingParty,
 )
+from tuntun_core.services.policy.assurance import assurance_satisfies
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
 
 _CEREMONY_SECONDS = 120
 _LOOPBACK_IDLE_SECONDS = 15 * 60
 _LOOPBACK_ABSOLUTE_SECONDS = 8 * 60 * 60
 _TOKEN_BYTES = 48
 _NONCE_BYTES = 48
 _USER_HANDLE_BYTES = 32
 _MAX_PASSKEYS_PER_SUBJECT = 32
@@ -93,20 +94,26 @@ class _UowFactory(Protocol):
 
 
 @dataclass(frozen=True, slots=True)
 class _CurrentOwner:
     household_id: UUID
     subject_id: UUID
     owner_generation: int
     profile_version: int
 
 
+@dataclass(frozen=True, slots=True)
+class _PreparedActionAuthority:
+    binding: ActionBinding
+    required_assurance: AssuranceLevel
+
+
 @dataclass(frozen=True, slots=True)
 class _CredentialStepUpGrant:
     grant_id: UUID
     household_id: UUID
     subject_id: UUID
     binding: ActionBinding
     binding_hmac_key_id: str
     binding_hmac: bytes
     assurance: str
     assurance_source: str
@@ -402,28 +409,30 @@ class ProductionOwnerPasskeyAuthService:
             await uow.admin_sessions.require_principal_in_uow(context.principal, now)
             try:
                 prepared = await uow.prepared_mutations.require_for_session(
                     request.prepared_mutation_id,
                     context.principal.admin_session_id,
                     request.idempotency_key,
                     now=now,
                 )
             except (KeyError, PermissionError) as error:
                 raise PermissionError("webauthn_step_up_binding_mismatch") from error
-            binding = await uow.run_sync(
-                lambda tx: _binding_for_prepared(
+            authority = await uow.run_sync(
+                lambda tx: _authority_for_prepared(
                     tx,
                     prepared.id,
                     context,
                     request.idempotency_key,
                 )
             )
+            _require_prepared_assurance(authority, AssuranceLevel.PASSKEY_VERIFIED)
+            binding = authority.binding
             credentials = await uow.webauthn_credentials.list_active_for_subject_in_uow(
                 context.principal.household_id,
                 context.principal.subject_id,
                 now=now,
             )
             await uow.rollback()
         if not credentials:
             raise PermissionError("webauthn_credential_not_active")
         credential_ids = tuple(credential.credential_id_bytes for credential in credentials)
         challenge = secrets.token_bytes(32)
@@ -593,28 +602,30 @@ class ProductionOwnerPasskeyAuthService:
                 prepared = await uow.prepared_mutations.require_for_session(
                     request.prepared_mutation_id,
                     context.principal.admin_session_id,
                     request.idempotency_key,
                     now=now,
                 )
             except KeyError as error:
                 raise PermissionError("prepared_mutation_required") from error
             if prepared.state != "open":
                 raise PermissionError("prepared_mutation_required")
-            binding = await uow.run_sync(
-                lambda tx: _binding_for_prepared(
+            authority = await uow.run_sync(
+                lambda tx: _authority_for_prepared(
                     tx,
                     request.prepared_mutation_id,
                     context,
                     request.idempotency_key,
                 )
             )
+            _require_prepared_assurance(authority, AssuranceLevel.CONFIRMED)
+            binding = authority.binding
             await uow.rollback()
         challenge = await self._local_authentication.start(
             AuthenticationRequest(
                 subject_id=context.principal.subject_id,
                 binding=binding,
                 requested_assurance=AssuranceLevel.CONFIRMED,
             )
         )
         grant = await self._local_authentication.verify_owner_prepared_action(
             AuthenticationResponse(
@@ -645,28 +656,30 @@ class ProductionOwnerPasskeyAuthService:
                 prepared = await uow.prepared_mutations.require_for_session(
                     request.prepared_mutation_id,
                     context.principal.admin_session_id,
                     request.idempotency_key,
                     now=now,
                 )
             except KeyError as error:
                 raise PermissionError("prepared_mutation_required") from error
             if prepared.state != "open":
                 raise PermissionError("prepared_mutation_required")
-            binding = await uow.run_sync(
-                lambda tx: _binding_for_prepared(
+            authority = await uow.run_sync(
+                lambda tx: _authority_for_prepared(
                     tx,
                     request.prepared_mutation_id,
                     context,
                     request.idempotency_key,
                 )
             )
+            _require_prepared_assurance(authority, AssuranceLevel.PIN_VERIFIED)
+            binding = authority.binding
             await uow.rollback()
         challenge = await self._local_authentication.start(
             AuthenticationRequest(
                 subject_id=context.principal.subject_id,
                 binding=binding,
                 requested_assurance=AssuranceLevel.PIN_VERIFIED,
             )
         )
         grant = await self._local_authentication.verify_owner_prepared_action(
             AuthenticationResponse(
@@ -1982,68 +1995,82 @@ def _require_credential_grant_binding(
         or binding.household_id != context.principal.household_id
         or binding.subject_id != context.principal.subject_id
         or binding.idempotency_key != idempotency_key
         or binding.action_name != action_name
         or binding.resource_type != "credential"
         or not resource_matches
     ):
         raise PermissionError("auth_grant_binding_mismatch")
 
 
-def _binding_for_prepared(
+def _require_prepared_assurance(
+    authority: _PreparedActionAuthority,
+    requested: AssuranceLevel,
+) -> None:
+    if not assurance_satisfies(requested, authority.required_assurance):
+        raise PermissionError(f"{authority.required_assurance.value}_assurance_required")
+
+
+def _authority_for_prepared(
     tx: UnitOfWorkProtocol,
     prepared_mutation_id: UUID | None,
     context: OwnerRequestContext,
     idempotency_key: UUID,
-) -> ActionBinding:
+) -> _PreparedActionAuthority:
     if prepared_mutation_id is None:
         raise PermissionError("prepared_mutation_required")
     row = (
         tx.exec_driver_sql(
             "SELECT proposal.id AS proposal_id,proposal.household_id,proposal.subject_id,"
             "proposal.session_id,proposal.turn_id,proposal.action_name,proposal.resource_type,"
             "proposal.resource_id,proposal.parameter_commitment_key_id,"
-            "proposal.parameter_commitment_hmac,proposal.policy_version,proposal.idempotency_key "
+            "proposal.parameter_commitment_hmac,proposal.policy_version,proposal.idempotency_key,"
+            "proposal.required_assurance "
             "FROM prepared_mutations AS prepared "
             "JOIN action_proposals AS proposal ON proposal.id=prepared.proposal_id "
             "WHERE prepared.id=? AND prepared.admin_session_id=? AND prepared.idempotency_key=? "
             "AND prepared.state='open'",
             (
                 str(prepared_mutation_id),
                 str(context.principal.admin_session_id),
                 str(idempotency_key),
             ),
         )
         .mappings()
         .one_or_none()
     )
     if row is None:
         raise PermissionError("prepared_mutation_required")
-    return ActionBinding(
+    try:
+        required_assurance = AssuranceLevel(row["required_assurance"])
+    except (TypeError, ValueError) as error:
+        raise PermissionError("prepared_action_assurance_invalid") from error
+    binding = ActionBinding(
         household_id=UUID(str(row["household_id"])),
         proposal_id=UUID(str(row["proposal_id"])),
         turn_id=UUID(str(row["turn_id"])),
         idempotency_key=UUID(str(row["idempotency_key"])),
         action_name=str(row["action_name"]),
         resource_type=str(row["resource_type"]),
         resource_id=None if row["resource_id"] is None else UUID(str(row["resource_id"])),
         parameter_commitment=Commitment(
             algorithm="HMAC-SHA-256",
             key_id=str(row["parameter_commitment_key_id"]),
             value_b64=base64.b64encode(cast(bytes, row["parameter_commitment_hmac"])).decode(
                 "ascii"
             ),
         ),
         policy_version=str(row["policy_version"]),
         session_id=UUID(str(row["session_id"])),
         subject_id=None if row["subject_id"] is None else UUID(str(row["subject_id"])),
     )
+    return _PreparedActionAuthority(binding=binding, required_assurance=required_assurance)
 
 
 def _insert_passkey_grant(
     tx: UnitOfWorkProtocol,
     *,
     challenge_id: UUID,
     grant_id: UUID,
     household_id: UUID,
     subject_id: UUID,
     binding: ActionBinding,

## tests/integration/storage/test_production_owner_passkeys.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_production_owner_passkeys.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_production_owner_passkeys.py
index d01ff28..034d05a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_production_owner_passkeys.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_production_owner_passkeys.py
@@ -910,20 +910,21 @@ class _RegistrationVerificationClockAdvance:
         return getattr(self._delegate, name)
 
 
 def _seed_prepared_action(
     engine: sa.Engine,
     principal: AdminSessionPrincipal,
     binding: ActionBinding,
     *,
     prepared_mutation_id: UUID,
     admin_session_proposal: bool = False,
+    required_assurance: AssuranceLevel = AssuranceLevel.PASSKEY_VERIFIED,
 ) -> None:
     now_text = utc_storage(_NOW)
     expires_text = utc_storage(_NOW + timedelta(seconds=120))
     with engine.begin() as connection:
         connection.exec_driver_sql(
             "INSERT INTO devices "
             "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
             "signing_key_id,last_sequence,paired_at,revoked_at) "
             "VALUES (?,?,?,?,?,?,0,?,NULL)",
             (
@@ -1001,21 +1002,21 @@ def _seed_prepared_action(
                 binding.parameter_commitment.key_id,
                 base64.b64decode(binding.parameter_commitment.value_b64),
                 "test-draft-commitment",
                 b"d" * 32,
                 str(_uuid(9465)),
                 "test-provenance-commitment",
                 b"v" * 32,
                 0,
                 str(binding.idempotency_key),
                 binding.policy_version,
-                AssuranceLevel.PASSKEY_VERIFIED.value,
+                required_assurance.value,
                 "pending",
                 now_text,
                 expires_text,
                 str(principal.admin_session_id) if admin_session_proposal else None,
             ),
         )
         connection.exec_driver_sql(
             "INSERT INTO prepared_mutations "
             "(id,admin_session_id,proposal_id,idempotency_key,owner_generation,"
             "profile_version,session_version,access_mode,lan_origin_generation,"
@@ -2816,20 +2817,21 @@ async def test_owner_pin_step_up_uses_current_action_binding_and_memory_hard_pin
     binding = _prepared_action_binding(
         principal,
         session_id=_uuid(9602),
         idempotency_key=_uuid(9603),
     )
     _seed_prepared_action(
         migrated_database.engine,
         principal,
         binding,
         prepared_mutation_id=prepared_mutation_id,
+        required_assurance=AssuranceLevel.PIN_VERIFIED,
     )
     factory = AsyncUnitOfWorkFactory(
         migrated_database.engine,
         owner_auth_repository_facades(),
     )
     local_auth = _local_auth(factory)
     await LocalCredentialBootstrapService(local_auth).provision_credential(
         household_id=household_id,
         subject_id=subject_id,
         factor="pin",
@@ -2881,20 +2883,21 @@ async def owner_prepared_issuance(
         principal,
         session_id=principal.admin_session_id if admin_session_proposal else _uuid(9692),
         idempotency_key=_uuid(9693),
     )
     _seed_prepared_action(
         migrated_database.engine,
         principal,
         binding,
         prepared_mutation_id=prepared_id,
         admin_session_proposal=admin_session_proposal,
+        required_assurance=AssuranceLevel.CONFIRMED,
     )
     factory = AsyncUnitOfWorkFactory(migrated_database.engine, owner_auth_repository_facades())
     clock = _MutableClock()
     local_auth = _local_auth(factory, clock)
     try:
         await LocalCredentialBootstrapService(local_auth).provision_credential(
             household_id=household_id,
             subject_id=subject_id,
             factor="pin",
             capability="owner_admin",
@@ -2934,20 +2937,66 @@ async def _issue_owner_prepared_step_up(
 def _owner_local_auth_counts(engine: sa.Engine) -> tuple[int, int]:
     with engine.connect() as connection:
         return (
             connection.exec_driver_sql("SELECT COUNT(*) FROM authentication_grants").scalar_one(),
             connection.exec_driver_sql(
                 "SELECT COUNT(*) FROM authentication_challenges"
             ).scalar_one(),
         )
 
 
+@pytest.mark.parametrize(
+    ("factor", "required"),
+    [
+        ("confirmation", AssuranceLevel.PASSKEY_VERIFIED),
+        ("pin", AssuranceLevel.PASSKEY_VERIFIED),
+        ("confirmation", AssuranceLevel.PIN_VERIFIED),
+        ("passkey", AssuranceLevel.RECOVERY_VERIFIED),
+    ],
+)
+async def test_owner_prepared_issuance_rejects_factor_below_stored_floor(
+    migrated_database: Any,
+    owner_prepared_issuance: tuple[Any, ...],
+    factor: str,
+    required: AssuranceLevel,
+) -> None:
+    factory, clock, auth, principal, prepared_id, binding = owner_prepared_issuance
+    with migrated_database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE action_proposals SET required_assurance=? WHERE id=?",
+            (required.value, str(binding.proposal_id)),
+        )
+    before = _owner_local_auth_counts(migrated_database.engine)
+    with migrated_database.engine.connect() as connection:
+        webauthn_before = connection.exec_driver_sql(
+            "SELECT COUNT(*) FROM webauthn_challenges"
+        ).scalar_one()
+    service = _owner_service(factory, auth, clock)
+    with pytest.raises(PermissionError, match=f"^{required.value}_assurance_required$"):
+        if factor == "passkey":
+            await service.create_passkey_options(
+                BoundActionRequest(
+                    prepared_mutation_id=prepared_id,
+                    idempotency_key=binding.idempotency_key,
+                ),
+                OwnerRequestContext(principal=principal),
+            )
+        else:
+            await _issue_owner_prepared_step_up(service, factor, principal, prepared_id, binding)
+    assert _owner_local_auth_counts(migrated_database.engine) == before
+    with migrated_database.engine.connect() as connection:
+        assert (
+            connection.exec_driver_sql("SELECT COUNT(*) FROM webauthn_challenges").scalar_one()
+            == webauthn_before
+        )
+
+
 @pytest.mark.parametrize("factor", ["confirmation", "pin"])
 @pytest.mark.parametrize(
     ("created_offset", "expires_offset", "expected_error"),
     [
         (1, 120, "prepared_mutation_not_yet_active"),
         (-120, -1, "prepared_mutation_expired"),
         (-120, 0, "prepared_mutation_expired"),
     ],
     ids=["future", "expired-open", "exact-expiry"],
 )

## tests/integration/identity/test_production_container_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/identity/test_production_container_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
index e0c45db..4765cd7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/identity/test_production_container_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
@@ -45,20 +45,21 @@ from tuntun_core.bootstrap.timers import (
 from tuntun_core.config.paths import ApplicationPaths
 from tuntun_core.domain.profile import RequestEnrollment
 from tuntun_core.offline.actions import (
     OfflineActionRouter,
     OfflineTurnRequestContextFactory,
     SqlLiveConsentChallengeSource,
 )
 from tuntun_core.offline.local_asr import LocalAsrRecognizer
 from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
 from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
+from tuntun_core.services.actions.providers.memory import MemoryLocalActionProvider
 from tuntun_core.services.actions.providers.timer import TimerLocalActionProvider
 from tuntun_core.services.auth.local import ActionAuthoritySubjectRevocationHandler
 from tuntun_core.services.auth.local_presence import LocalPresenceService
 from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 from tuntun_core.services.data_lifecycle.backup import BackupExternalActionProvider, BackupService
 from tuntun_core.services.data_lifecycle.export import (
     ActionResult,
     LifecycleExternalActionProvider,
 )
@@ -115,27 +116,31 @@ from tests.integration.storage.test_migrations import (
     _valid_reservation,
 )
 
 PROJECT_ROOT = Path(__file__).parents[3]
 PRODUCTION_ACTION_PROVIDER_NAMES = frozenset(
     {
         "backup.create",
         "backup.recovery_key.create",
         "backup.restore",
         "backup.verify",
+        "memory.approve",
+        "memory.edit_approve",
         "memory.export",
+        "memory.reject",
         "profile.delete",
         "profile.export",
         "timer.cancel",
         "timer.create",
     }
 )
+MEMORY_ACTION_NAMES = frozenset({"memory.approve", "memory.edit_approve", "memory.reject"})
 BACKUP_ACTION_NAMES = frozenset(
     {
         "backup.create",
         "backup.recovery_key.create",
         "backup.restore",
         "backup.verify",
     }
 )
 LIFECYCLE_ACTION_NAMES = frozenset({"memory.export", "profile.delete", "profile.export"})
 
@@ -1202,20 +1207,25 @@ async def test_production_container_exposes_action_memory_runtime_and_facades(
             is production.task1_identity.identity_services.consents
         )
         assert (
             production.action_memory.memory_proposals._child_memory_consents
             is production.task1_identity.identity_services.consents
         )
         assert (
             production.action_memory.memory_proposals._child_authority_commitments._commitments.key_id
             == keys.action_parameters.key_id
         )
+        for action_name in MEMORY_ACTION_NAMES:
+            provider = production.action_memory.action_provider_registry.get(action_name).provider
+            assert type(provider) is MemoryLocalActionProvider
+            assert provider._decisions is production.action_memory.memory_proposals
+            assert provider._receipts is production.action_memory.action_receipts
         for action_name in LIFECYCLE_ACTION_NAMES:
             provider = production.action_memory.action_provider_registry.get(action_name).provider
             assert type(provider) is LifecycleExternalActionProvider
             assert not hasattr(provider._memory_exports, "_action_results")
             assert not hasattr(provider._profile_exports, "_action_results")
             assert startup_lifecycle._profile_deletions is provider.profile_deletions
         for action_name in BACKUP_ACTION_NAMES:
             provider = production.action_memory.action_provider_registry.get(action_name).provider
             assert type(provider) is BackupExternalActionProvider
         async with async_uow_factory() as uow:

## apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
index e69de29..ae70910 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_approval_locators.py
@@ -0,0 +1,286 @@
+from __future__ import annotations
+
+import hmac
+import secrets
+from dataclasses import dataclass
+from datetime import datetime, timedelta
+from typing import Protocol, cast
+from uuid import UUID
+
+from pydantic import TypeAdapter
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.memory import MemoryProposalDraft
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.local_memory import (
+    _CHILD_PROFILE_CLASSES,
+    ChildMemoryConsentVerifierPort,
+    _child_proposal_authority,
+    _load_current_active_guardian,
+    _load_exact_scoped_profile,
+    _proposal_admission_metadata,
+    _proposal_context_from_row,
+    _proposal_draft_from_row,
+    _proposal_row,
+    _require_child_proposal_draft,
+    _require_exact_child_consent,
+    _require_exact_child_replacement_target,
+)
+from tuntun_core.api.owner_admin_dtos import ApprovalHandle
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.domain.profile import ConsentPurpose
+from tuntun_core.services.identity.consent import ConsentDenied
+from tuntun_core.services.identity.runtime import PrivateCommitmentService
+from tuntun_core.services.memory.child_authority import (
+    AuthenticatedChildMemoryProposalAuthority,
+    MemoryChildAuthorityCommitments,
+)
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
+from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol
+
+
+class OwnerAuthorityPort(Protocol):
+    async def require_current_in_uow(
+        self, uow: object, context: OwnerRequestContext, now: datetime
+    ) -> OwnerRequestContext: ...
+
+
+class _Clock(Protocol):
+    def now(self) -> datetime: ...
+
+
+@dataclass(frozen=True, slots=True)
+class CurrentMemoryApproval:
+    proposal: MemoryProposalDraft
+    captured: AuthenticatedChildMemoryProposalAuthority
+    target_valid_until: datetime | None
+    locator_expires_at: datetime
+
+
+class SqlMemoryApprovalLocatorService:
+    """Authenticated internal issuance. A handle locates, but never authorizes."""
+
+    def __init__(
+        self,
+        *,
+        factory: AsyncUnitOfWorkFactory,
+        authority: OwnerAuthorityPort,
+        consents: ChildMemoryConsentVerifierPort,
+        commitments: PrivateCommitmentService,
+        clock: _Clock,
+    ) -> None:
+        self._factory = factory
+        self._authority = authority
+        self._consents = consents
+        self._commitments = commitments
+        self._child_commitments = MemoryChildAuthorityCommitments(commitments)
+        self._clock = clock
+
+    async def issue(
+        self,
+        context: OwnerRequestContext,
+        proposal_id: UUID,
+        *,
+        proposal_version: int = 1,
+    ) -> str:
+        if (
+            type(proposal_id) is not UUID
+            or type(proposal_version) is not int
+            or proposal_version < 1
+        ):
+            raise PermissionError("memory_approval_locator_invalid")
+        async with self._factory() as uow:
+            now = self._clock.now()
+            current = await self._load_current(uow, context, proposal_id, proposal_version, now)
+            handle = "appr_" + secrets.token_urlsafe(32)
+            digest = self._digest(handle)
+            expires_at = min(
+                current.proposal.expires_at,
+                now + timedelta(minutes=5),
+                context.principal.idle_expires_at,
+                context.principal.absolute_expires_at,
+            )
+            values = {
+                "digest": digest,
+                "key_id": self._commitments.key_id,
+                "household_id": str(context.principal.household_id),
+                "guardian_id": str(context.principal.subject_id),
+                "proposal_id": str(proposal_id),
+                "proposal_version": proposal_version,
+                "created_at": utc_storage(now),
+                "expires_at": utc_storage(expires_at),
+            }
+            scope_hmac = self._scope_hmac(values)
+
+            def insert(tx: UnitOfWorkProtocol) -> None:
+                tx.exec_driver_sql(
+                    "DELETE FROM child_memory_approval_locators WHERE expires_at<=?",
+                    (utc_storage(now),),
+                )
+                tx.exec_driver_sql(
+                    "INSERT INTO child_memory_approval_locators "
+                    "(digest,key_id,household_id,guardian_id,proposal_id,proposal_version,"
+                    "created_at,expires_at,scope_hmac) "
+                    "VALUES(?,?,?,?,?,?,?,?,?)",
+                    (*values.values(), scope_hmac),
+                )
+
+            await uow.run_sync(insert)
+            await self._require_owner(uow, context, self._clock.now())
+            await uow.commit()
+            return handle
+        raise PermissionError("memory_approval_issuance_incomplete")
+
+    async def resolve_in_uow(
+        self,
+        uow: AsyncUnitOfWorkProtocol,
+        context: OwnerRequestContext,
+        handle: str,
+    ) -> CurrentMemoryApproval:
+        now = self._clock.now()
+        await self._require_owner(uow, context, now)
+        digest = self._digest(handle)
+
+        def load(tx: UnitOfWorkProtocol) -> dict[str, object] | None:
+            row = (
+                tx.exec_driver_sql(
+                    "SELECT * FROM child_memory_approval_locators WHERE digest=?", (digest,)
+                )
+                .mappings()
+                .first()
+            )
+            return None if row is None else dict(row)
+
+        row = await uow.run_sync(load)
+        if row is None:
+            raise PermissionError("memory_approval_locator_unavailable")
+        signature = row.pop("scope_hmac")
+        if (
+            type(signature) is not str
+            or not hmac.compare_digest(signature, self._scope_hmac(row))
+            or row["key_id"] != self._commitments.key_id
+            or row["household_id"] != str(context.principal.household_id)
+            or row["guardian_id"] != str(context.principal.subject_id)
+            or not parse_utc_storage(str(row["created_at"]))
+            <= now
+            < parse_utc_storage(str(row["expires_at"]))
+        ):
+            raise PermissionError("memory_approval_locator_unavailable")
+        current = await self._load_current(
+            uow, context, UUID(str(row["proposal_id"])), cast(int, row["proposal_version"]), now
+        )
+        return CurrentMemoryApproval(
+            current.proposal,
+            current.captured,
+            current.target_valid_until,
+            parse_utc_storage(str(row["expires_at"])),
+        )
+
+    def _digest(self, handle: str) -> str:
+        try:
+            TypeAdapter(ApprovalHandle).validate_python(handle, strict=True)
+        except (TypeError, ValueError):
+            raise PermissionError("memory_approval_locator_invalid") from None
+        return self._commitments.commit_private(
+            "memory.child.approval.locator.v1", handle.encode("ascii")
+        ).value_b64
+
+    def _scope_hmac(self, values: dict[str, object]) -> str:
+        return self._commitments.commit_private(
+            "memory.child.approval.locator.scope.v1", canonical_mapping_bytes(values)
+        ).value_b64
+
+    async def _require_owner(
+        self, uow: object, context: OwnerRequestContext, now: datetime
+    ) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(now) is not datetime
+            or now.utcoffset() != timedelta(0)
+        ):
+            raise PermissionError("memory_approval_authority_required")
+        current = await self._authority.require_current_in_uow(uow, context, now)
+        if type(current) is not OwnerRequestContext or current != context:
+            raise PermissionError("memory_approval_authority_required")
+
+    async def _load_current(
+        self,
+        uow: AsyncUnitOfWorkProtocol,
+        context: OwnerRequestContext,
+        proposal_id: UUID,
+        version: int,
+        now: datetime,
+    ) -> CurrentMemoryApproval:
+        await self._require_owner(uow, context, now)
+
+        metadata = await uow.run_sync(lambda tx: _proposal_admission_metadata(tx, proposal_id))
+        if (
+            metadata is None
+            or metadata["status"] != "pending"
+            or metadata["proposal_version"] != version
+            or metadata["household_id"] != str(context.principal.household_id)
+            or parse_utc_storage(str(metadata["expires_at"])) <= now
+        ):
+            raise PermissionError("memory_approval_proposal_unavailable")
+        child = await _load_exact_scoped_profile(
+            uow, context.principal.household_id, UUID(str(metadata["subject_id"]))
+        )
+        guardian = await _load_current_active_guardian(uow, child)
+        if (
+            child.profile_class not in _CHILD_PROFILE_CLASSES
+            or guardian.id != context.principal.subject_id
+        ):
+            raise PermissionError("memory_approval_guardian_required")
+        try:
+            receipt = await self._consents.require_current_in_uow(
+                cast(IdentityUnitOfWork, uow), child.id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
+            )
+        except ConsentDenied as error:
+            raise PermissionError("memory_approval_consent_required") from error
+        _require_exact_child_consent(receipt, child, guardian, now)
+
+        def capture(tx: UnitOfWorkProtocol) -> str:
+            authority = _child_proposal_authority(tx, proposal_id, version)
+            if authority is None:
+                raise PermissionError("memory_approval_capture_required")
+            return authority.model_dump_json()
+
+        captured = AuthenticatedChildMemoryProposalAuthority.model_validate_json(
+            await uow.run_sync(capture), strict=True
+        )
+        if (
+            captured.household_id != child.household_id
+            or captured.subject_id != child.id
+            or captured.guardian_id != guardian.id
+            or captured.guardian_generation != child.guardian_generation
+            or captured.subject_authority_generation != child.authority_generation
+            or captured.child_consent_receipt_id != receipt.id
+        ):
+            raise PermissionError("memory_approval_authority_changed")
+        # Only current guardian/child/receipt metadata may admit the pending body.
+        row = await uow.run_sync(lambda tx: _proposal_row(tx, proposal_id))
+        if row is None or any(row[name] != value for name, value in metadata.items()):
+            raise PermissionError("memory_approval_proposal_changed")
+        proposal = _proposal_draft_from_row(row)
+        _require_child_proposal_draft(proposal)
+        self._child_commitments.require_proposal(
+            proposal, _proposal_context_from_row(row), captured
+        )
+
+        def target_deadline(tx: UnitOfWorkProtocol) -> str | None:
+            _require_exact_child_replacement_target(tx, proposal)
+            if proposal.operation == "replace":
+                value = tx.exec_driver_sql(
+                    "SELECT valid_until FROM memory_records WHERE memory_id=?",
+                    (str(proposal.target_memory_id),),
+                ).scalar_one()
+                return cast(str | None, value)
+            return None
+
+        target_expiry = await uow.run_sync(target_deadline)
+        return CurrentMemoryApproval(
+            proposal,
+            captured,
+            None if target_expiry is None else parse_utc_storage(target_expiry),
+            proposal.expires_at,
+        )

## apps/core/src/tuntun_core/api/memory_action_mapper.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/api/memory_action_mapper.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/memory_action_mapper.py
index e69de29..67748b5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/api/memory_action_mapper.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/memory_action_mapper.py
@@ -0,0 +1,340 @@
+from __future__ import annotations
+
+import hmac
+from datetime import datetime, timedelta
+from typing import Annotated, Literal, Protocol, cast
+from uuid import UUID
+
+from pydantic import BaseModel, ConfigDict, Field, field_validator
+from tuntun_contracts.actions import (
+    ChildMemoryDecisionEvidence,
+    MemoryActionDraft,
+    ValidatedActionProposal,
+)
+from tuntun_contracts.base import Commitment, canonical_mapping_bytes
+from tuntun_contracts.memory import (
+    MemoryContent,
+    MemoryProposalDraft,
+    PreferenceContent,
+    ProposalContext,
+)
+from tuntun_core.adapters.sqlcipher.memory_approval_locators import SqlMemoryApprovalLocatorService
+from tuntun_core.api.memory_review import PreparedMemoryReview
+from tuntun_core.api.mutations import MappedOwnerMutation
+from tuntun_core.api.owner_admin_dtos import ApprovalHandle
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.profile_action_mapper import (
+    ProfileDeleteIntent,
+    ProfileExportIntent,
+    ProfileLifecycleActionMapper,
+    _require_context,
+)
+from tuntun_core.services.actions.parameter_binding import (
+    ActionResourceScopeBuilder,
+    child_memory_decision_parameters,
+)
+from tuntun_core.services.actions.provenance import ActionProposalProvenance
+from tuntun_core.services.identity.runtime import PrivateCommitmentService
+from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol
+
+
+class _MemoryIntent(BaseModel):
+    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
+    approval_id: ApprovalHandle
+    confirmed: Literal[True]
+
+    @field_validator("confirmed", mode="before")
+    @classmethod
+    def exact_confirmation(cls, value: object) -> Literal[True]:
+        if value is not True:
+            raise ValueError("exact true confirmation required")
+        return True
+
+
+class MemoryApproveIntent(_MemoryIntent):
+    action_name: Literal["memory.approve"] = "memory.approve"
+
+
+class MemoryRejectIntent(_MemoryIntent):
+    action_name: Literal["memory.reject"] = "memory.reject"
+
+
+class MemoryEditApproveIntent(_MemoryIntent):
+    action_name: Literal["memory.edit_approve"] = "memory.edit_approve"
+    replacement_value: Annotated[str, Field(min_length=1, max_length=512)]
+
+
+type MemoryDecisionIntent = MemoryApproveIntent | MemoryRejectIntent | MemoryEditApproveIntent
+_INTENTS = {MemoryApproveIntent, MemoryRejectIntent, MemoryEditApproveIntent}
+
+
+class _Sources(Protocol):
+    async def issue_in_uow(
+        self,
+        uow: AsyncUnitOfWorkProtocol,
+        context: ProposalContext,
+        *,
+        origin: Literal["admin", "local"],
+    ) -> UUID: ...
+
+
+class _Clock(Protocol):
+    def now(self) -> datetime: ...
+
+
+class _Ids(Protocol):
+    def uuid4(self) -> UUID: ...
+
+
+class MemoryDecisionActionMapper:
+    def __init__(
+        self,
+        *,
+        locators: SqlMemoryApprovalLocatorService,
+        commitments: PrivateCommitmentService,
+        provenance: ActionProposalProvenance,
+        sources: _Sources,
+        clock: _Clock,
+        ids: _Ids,
+    ) -> None:
+        self._locators = locators
+        self._commitments = commitments
+        self._provenance = provenance
+        self._sources = sources
+        self._clock = clock
+        self._ids = ids
+
+    def intent_commitment(
+        self, context: OwnerRequestContext, idempotency_key: UUID, intent: object
+    ) -> Commitment:
+        closed = _require_intent(intent)
+        _require_context(context, idempotency_key)
+        return self._commitments.commit_private(
+            "owner.memory-decision.intent.v1",
+            canonical_mapping_bytes(
+                {
+                    "principal": context.principal.model_dump(mode="json"),
+                    "lan_origin_generation": context.lan_origin_generation,
+                    "idempotency_key": idempotency_key,
+                    "intent": closed.model_dump(mode="json"),
+                }
+            ),
+        )
+
+    async def map_in_uow(
+        self, uow: object, context: OwnerRequestContext, intent: object, idempotency_key: UUID
+    ) -> MappedOwnerMutation:
+        closed = _require_intent(intent)
+        commitment = self.intent_commitment(context, idempotency_key, closed)
+        transaction = cast(AsyncUnitOfWorkProtocol, uow)
+        current = await self._locators.resolve_in_uow(transaction, context, closed.approval_id)
+        proposal, captured = current.proposal, current.captured
+        if proposal.content is None or proposal.content.kind == "working":
+            raise PermissionError("memory_approval_proposal_invalid")
+        final_content = _final_content(closed, proposal.content)
+        evidence = ChildMemoryDecisionEvidence(
+            original_kind=proposal.content.kind,
+            subject_authority_generation=captured.subject_authority_generation,
+            guardian_id=captured.guardian_id,
+            guardian_generation=captured.guardian_generation,
+            child_consent_receipt_id=captured.child_consent_receipt_id,
+            proposal_authority_commitment=captured.commitment,
+            result_memory_id=None
+            if type(closed) is MemoryRejectIntent
+            else (
+                proposal.target_memory_id if proposal.operation == "replace" else self._ids.uuid4()
+            ),
+            target_valid_until=current.target_valid_until,
+        )
+        principal = context.principal
+        draft = MemoryActionDraft(
+            proposal_id=self._ids.uuid4(),
+            schema_version="1.0",
+            action_name=closed.action_name,
+            resource_type="memory",
+            resource_id=proposal.proposal_id,
+            subject_id=proposal.subject_id,
+            proposal_id_ref=proposal.proposal_id,
+            expected_version=captured.proposal_version,
+            decision="reject" if type(closed) is MemoryRejectIntent else "approve",
+            edited_content=final_content if type(closed) is MemoryEditApproveIntent else None,
+            child_decision_evidence=evidence,
+            parameters_commitment=commitment,
+            uncertainty_micros=0,
+            expires_at=min(
+                current.locator_expires_at,
+                proposal.expires_at,
+                self._clock.now() + timedelta(minutes=5),
+                principal.idle_expires_at,
+                principal.absolute_expires_at,
+            ),
+            idempotency_key=idempotency_key,
+        )
+        draft = MemoryActionDraft.model_validate(
+            {
+                **draft.model_dump(mode="python"),
+                "parameters_commitment": self._parameters(draft, proposal, final_content),
+            },
+            strict=True,
+        )
+        proposal_context = ProposalContext(
+            household_id=principal.household_id,
+            subject_id=principal.subject_id,
+            actor_subject_id=principal.subject_id,
+            session_id=principal.admin_session_id,
+            turn_id=self._ids.uuid4(),
+        )
+        source_id = await self._sources.issue_in_uow(transaction, proposal_context, origin="admin")
+        self._provenance.attach_local(
+            draft, proposal_context, source_receipt_id=source_id, origin="admin"
+        )
+        return MappedOwnerMutation(
+            draft=draft,
+            context=proposal_context,
+            resource_scope=ActionResourceScopeBuilder().build(draft),
+            intent_commitment=commitment,
+            display_text="Review the exact child memory decision.",
+        )
+
+    def _parameters(
+        self, draft: MemoryActionDraft, proposal: MemoryProposalDraft, content: MemoryContent | None
+    ) -> Commitment:
+        if type(proposal) is not MemoryProposalDraft:
+            raise PermissionError("memory_approval_proposal_invalid")
+        return self._commitments.commit_private(
+            "action.parameters",
+            canonical_mapping_bytes(
+                child_memory_decision_parameters(
+                    draft=draft, memory_proposal=proposal, final_content=content
+                )
+            ),
+        )
+
+    async def review_in_uow(
+        self,
+        uow: object,
+        context: OwnerRequestContext,
+        intent: object,
+        action: ValidatedActionProposal,
+    ) -> PreparedMemoryReview:
+        closed = _require_intent(intent)
+        current = await self._locators.resolve_in_uow(
+            cast(AsyncUnitOfWorkProtocol, uow), context, closed.approval_id
+        )
+        draft = action.draft
+        if type(draft) is not MemoryActionDraft or draft.child_decision_evidence is None:
+            raise PermissionError("memory_approval_review_invalid")
+        proposal, captured, evidence = (
+            current.proposal,
+            current.captured,
+            draft.child_decision_evidence,
+        )
+        final_content = _final_content(closed, proposal.content)
+        expected = self._parameters(draft, proposal, final_content)
+        if (
+            draft.action_name != closed.action_name
+            or draft.proposal_id_ref != proposal.proposal_id
+            or draft.expected_version != captured.proposal_version
+            or draft.subject_id != proposal.subject_id
+            or action.binding.subject_id != context.principal.subject_id
+            or evidence.guardian_id != captured.guardian_id
+            or evidence.guardian_generation != captured.guardian_generation
+            or evidence.subject_authority_generation != captured.subject_authority_generation
+            or evidence.child_consent_receipt_id != captured.child_consent_receipt_id
+            or evidence.proposal_authority_commitment != captured.commitment
+            or evidence.target_valid_until != current.target_valid_until
+            or draft.edited_content
+            != (final_content if type(closed) is MemoryEditApproveIntent else None)
+            or expected.algorithm != draft.parameters_commitment.algorithm
+            or expected.key_id != draft.parameters_commitment.key_id
+            or not hmac.compare_digest(expected.value_b64, draft.parameters_commitment.value_b64)
+            or action.binding.parameter_commitment != draft.parameters_commitment
+            or draft.expires_at <= self._clock.now()
+        ):
+            raise PermissionError("memory_approval_review_changed")
+        content = final_content if final_content is not None else proposal.content
+        if content is None or proposal.audience is None or proposal.operation == "delete":
+            raise PermissionError("memory_approval_review_invalid")
+        return PreparedMemoryReview(
+            approval_id=closed.approval_id,
+            child_profile_id=proposal.subject_id,
+            decision=cast(
+                Literal["approve", "edit_approve", "reject"],
+                closed.action_name.removeprefix("memory."),
+            ),
+            operation=proposal.operation,
+            proposal_version=captured.proposal_version,
+            target_version=proposal.expected_version,
+            content=content,
+            audience=proposal.audience,
+            sensitivity=proposal.sensitivity,
+            expires_at=draft.expires_at,
+            target_valid_until=current.target_valid_until,
+        )
+
+
+class OwnerActionMapper:
+    """Exact-type dispatch keeps every profile operation on its existing mapper."""
+
+    def __init__(
+        self, *, profiles: ProfileLifecycleActionMapper, memory: MemoryDecisionActionMapper
+    ) -> None:
+        self._profiles, self._memory = profiles, memory
+
+    def _mapper(self, intent: object) -> ProfileLifecycleActionMapper | MemoryDecisionActionMapper:
+        if type(intent) in {ProfileExportIntent, ProfileDeleteIntent}:
+            return self._profiles
+        if type(intent) in _INTENTS:
+            return self._memory
+        raise PermissionError("owner_mutation_intent_invalid")
+
+    def intent_commitment(
+        self, context: OwnerRequestContext, idempotency_key: UUID, intent: object
+    ) -> Commitment:
+        return self._mapper(intent).intent_commitment(context, idempotency_key, intent)
+
+    async def map_in_uow(
+        self, uow: object, context: OwnerRequestContext, intent: object, idempotency_key: UUID
+    ) -> MappedOwnerMutation:
+        return await self._mapper(intent).map_in_uow(uow, context, intent, idempotency_key)
+
+    async def review_in_uow(
+        self,
+        uow: object,
+        context: OwnerRequestContext,
+        intent: object,
+        action: ValidatedActionProposal,
+    ) -> PreparedMemoryReview | None:
+        mapper = self._mapper(intent)
+        if mapper is self._profiles:
+            return None
+        return await self._memory.review_in_uow(uow, context, intent, action)
+
+
+def _require_intent(intent: object) -> MemoryDecisionIntent:
+    if type(intent) not in _INTENTS:
+        raise PermissionError("memory_mutation_intent_invalid")
+    typed = cast(MemoryDecisionIntent, intent)
+    try:
+        closed = type(typed).model_validate(typed.model_dump(mode="python", warnings=False))
+    except (TypeError, ValueError):
+        raise PermissionError("memory_mutation_intent_invalid") from None
+    if closed != typed or set(vars(typed)) != set(type(typed).model_fields):
+        raise PermissionError("memory_mutation_intent_invalid")
+    return closed
+
+
+def _final_content(
+    intent: MemoryDecisionIntent, content: MemoryContent | None
+) -> MemoryContent | None:
+    if content is None or content.kind == "working":
+        raise PermissionError("memory_approval_content_invalid")
+    if type(intent) is MemoryRejectIntent:
+        return None
+    if type(intent) is MemoryEditApproveIntent:
+        if type(content) is not PreferenceContent:
+            raise PermissionError("memory_approval_edit_requires_preference")
+        return PreferenceContent.model_validate(
+            {**content.model_dump(mode="python"), "value": intent.replacement_value}, strict=True
+        )
+    return content

## apps/core/src/tuntun_core/api/memory_review.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/api/memory_review.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/memory_review.py
index e69de29..b5662be 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/api/memory_review.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/memory_review.py
@@ -0,0 +1,26 @@
+from __future__ import annotations
+
+from typing import Literal
+from uuid import UUID
+
+from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
+from tuntun_contracts.base import Sensitivity
+from tuntun_contracts.memory import MemoryAudience, MemoryContent
+from tuntun_core.api.owner_admin_dtos import ApprovalHandle
+
+
+class PreparedMemoryReview(BaseModel):
+    """Internal exact review; public transport requires closed content views."""
+
+    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
+    approval_id: ApprovalHandle
+    child_profile_id: UUID
+    decision: Literal["approve", "edit_approve", "reject"]
+    operation: Literal["create", "replace"]
+    proposal_version: int = Field(ge=1)
+    target_version: int | None = Field(default=None, ge=1)
+    content: MemoryContent
+    audience: MemoryAudience
+    sensitivity: Sensitivity
+    expires_at: AwareDatetime
+    target_valid_until: AwareDatetime | None

## apps/core/src/tuntun_core/api/mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/api/mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/mutations.py
index 4b0d422..2c3f58f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/api/mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/mutations.py
@@ -5,20 +5,21 @@ import hmac
 from collections.abc import AsyncIterator
 from contextlib import AbstractAsyncContextManager, asynccontextmanager
 from dataclasses import dataclass, replace
 from datetime import datetime, timedelta
 from typing import Protocol
 from uuid import UUID
 
 from tuntun_contracts.actions import ActionBinding, ActionReceipt, ValidatedActionProposal
 from tuntun_contracts.base import Commitment
 from tuntun_contracts.memory import ProposalContext
+from tuntun_core.api.memory_review import PreparedMemoryReview
 from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.services.actions.executor import (
     ActionMutationCoordinatorPort,
     PreparedExternalExecution,
 )
 from tuntun_core.services.actions.proposals import StagedActionProposal
 from tuntun_core.services.auth.persistence import (
     EncryptedPreparedMutationDisplay,
     PreparedMutationRecord,
     PreparedMutationRepositoryPort,
@@ -47,20 +48,21 @@ class MappedOwnerMutation:
         if type(self.display_text) is not str or not 1 <= len(self.display_text) <= 256:
             raise ValueError("mapped owner mutation display text is invalid")
 
 
 @dataclass(frozen=True, slots=True)
 class PreparedMutation:
     id: UUID
     proposal: ValidatedActionProposal
     display_text: str
     expires_at: datetime
+    prepared_review: PreparedMemoryReview | None = None
 
     def __post_init__(self) -> None:
         if type(self.id) is not UUID:
             raise TypeError("prepared mutation id must be an exact UUID")
         if type(self.proposal) is not ValidatedActionProposal:
             raise TypeError("prepared mutation proposal must be exact")
         if type(self.display_text) is not str or not 1 <= len(self.display_text) <= 256:
             raise ValueError("prepared mutation display text is invalid")
         if type(self.expires_at) is not datetime:
             raise TypeError("prepared mutation expiry must be an exact datetime")
@@ -81,20 +83,28 @@ class _IdPort(Protocol):
 class _AuthorityPort(Protocol):
     async def require_current_in_uow(
         self,
         uow: object,
         context: OwnerRequestContext,
         now: datetime,
     ) -> OwnerRequestContext: ...
 
 
 class _MapperPort(Protocol):
+    async def review_in_uow(
+        self,
+        uow: object,
+        context: OwnerRequestContext,
+        intent: object,
+        action: ValidatedActionProposal,
+    ) -> PreparedMemoryReview | None: ...
+
     def intent_commitment(
         self,
         context: OwnerRequestContext,
         idempotency_key: UUID,
         intent: object,
     ) -> Commitment: ...
 
     async def map_in_uow(
         self,
         uow: object,
@@ -263,20 +273,21 @@ class MutationCoordinator:
                 )
             except KeyError:
                 existing = None
             if existing is not None:
                 prepared = await self._project_existing(
                     uow,
                     context,
                     idempotency_key,
                     supplied_commitment,
                     existing,
+                    intent,
                 )
                 await self._require_current(uow, context, _require_now(self._clock.now()))
                 await uow.commit()
                 return prepared
 
             mapped = await self._mapper.map_in_uow(uow, context, intent, idempotency_key)
             if type(mapped) is not MappedOwnerMutation:
                 raise PermissionError("mapped_owner_mutation_invalid")
             _require_exact_commitment(
                 supplied_commitment,
@@ -314,27 +325,29 @@ class MutationCoordinator:
                 provider_name=None,
                 receipt_id=None,
                 created_at=now,
                 expires_at=expiry,
                 executed_at=None,
             )
             stored = await uow.prepared_mutations.insert_once_in_uow(candidate, now=now)
             if type(stored) is not PreparedMutationRecord or stored != candidate:
                 raise PermissionError("prepared_mutation_record_mismatch")
             display_text = self._open_display(stored)
+            review = await self._mapper.review_in_uow(uow, context, intent, staged.validated)
             await self._require_current(uow, context, _require_now(self._clock.now()))
             await uow.commit()
             return PreparedMutation(
                 id=stored.id,
                 proposal=staged.validated,
                 display_text=display_text,
                 expires_at=stored.expires_at,
+                prepared_review=review,
             )
 
     async def execute(
         self,
         context: OwnerRequestContext,
         intent: object,
         idempotency_key: UUID,
         step_up_grant_id: UUID,
     ) -> ActionReceipt:
         _require_context(context)
@@ -601,34 +614,37 @@ class MutationCoordinator:
         if type(current) is not OwnerRequestContext or current != context:
             raise PermissionError("owner_mutation_authority_mismatch")
 
     async def _project_existing(
         self,
         uow: object,
         context: OwnerRequestContext,
         idempotency_key: UUID,
         supplied_commitment: Commitment,
         stored: PreparedMutationRecord,
+        intent: object,
     ) -> PreparedMutation:
         self._require_record_scope(stored, context, idempotency_key)
         _require_exact_commitment(
             stored.intent_commitment,
             supplied_commitment,
             reason="prepared_mutation_intent_mismatch",
         )
         staged = await self._proposals.reload_validated_in_uow(uow, stored.proposal_id)
         self._require_persisted_proposal(staged, stored)
+        review = await self._mapper.review_in_uow(uow, context, intent, staged.validated)
         return PreparedMutation(
             id=stored.id,
             proposal=staged.validated,
             display_text=self._open_display(stored),
             expires_at=stored.expires_at,
+            prepared_review=review,
         )
 
     def _open_display(self, stored: PreparedMutationRecord) -> str:
         display_text = self._display.open(
             stored.encrypted_display,
             prepared_mutation_id=stored.id,
             proposal_id=stored.proposal_id,
             admin_session_id=stored.admin_session_id,
         )
         if type(display_text) is not str or not 1 <= len(display_text) <= _MAX_DISPLAY_TEXT_CHARS:

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 7a2a56a..489471d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -1,22 +1,24 @@
 from __future__ import annotations
 
 from dataclasses import dataclass
 from datetime import datetime
 from typing import Any, cast
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.memory_approval_locators import SqlMemoryApprovalLocatorService
 from tuntun_core.adapters.sqlcipher.prepared_display_crypto import PreparedMutationDisplayCipher
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.downloads import OwnerDownloadPorts
+from tuntun_core.api.memory_action_mapper import MemoryDecisionActionMapper, OwnerActionMapper
 from tuntun_core.api.mutations import MutationCoordinator
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.api.profile_action_mapper import ProfileLifecycleActionMapper
 from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
 from tuntun_core.api.profile_results import OwnerProfileExportResults
 from tuntun_core.bootstrap.action_memory import (
     ActionMemoryRuntime,
     UuidFactory,
     require_lifecycle_external_action_provider_ready,
@@ -33,20 +35,21 @@ from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
 
 
 @dataclass(frozen=True, slots=True)
 class OwnerProfileMutationRuntime:
     auth: OwnerAuthPorts
     reads: OwnerReadPorts
     mutations: MutationCoordinator
     profile_mutations: OwnerProfileMutationPorts
     downloads: OwnerDownloadPorts
+    memory_approvals: SqlMemoryApprovalLocatorService
 
 
 class _HouseholdOwnerAuthority:
     def __init__(self, household_id: UUID, service: ProductionOwnerPasskeyAuthService) -> None:
         self._household_id = household_id
         self._service = service
 
     async def require_current_in_uow(
         self,
         uow: object,
@@ -102,29 +105,47 @@ def build_owner_profile_mutation_runtime(
         raise TypeError("owner profile composition authority is incomplete")
     reads = build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
     )
     authority = _HouseholdOwnerAuthority(household_id, ports.sessions)
     ids = UuidFactory()
-    mapper = ProfileLifecycleActionMapper(
+    profiles_mapper = ProfileLifecycleActionMapper(
         authority=authority,
         profile_crypto=ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
         commitments=action_memory.action_parameter_commitments,
         provenance=action_memory.action_provenance,
         sources=action_memory.local_action_sources,
         clock=clock,
         ids=ids,
     )
+    locators = SqlMemoryApprovalLocatorService(
+        factory=async_uow_factory,
+        authority=authority,
+        consents=action_memory.child_memory_consents,
+        commitments=action_memory.action_parameter_commitments,
+        clock=clock,
+    )
+    mapper = OwnerActionMapper(
+        profiles=profiles_mapper,
+        memory=MemoryDecisionActionMapper(
+            locators=locators,
+            commitments=action_memory.action_parameter_commitments,
+            provenance=action_memory.action_provenance,
+            sources=action_memory.local_action_sources,
+            clock=clock,
+            ids=ids,
+        ),
+    )
     mutation_scope = AtomicMutationScope(async_uow_factory)
     coordinator = MutationCoordinator(
         # The SQLCipher factory has registered the concrete repositories for these
         # narrower structural UoW protocols in the existing identity/action builders.
         proposals=cast(Any, action_memory.action_proposals),
         prepared_display=PreparedMutationDisplayCipher(
             keys.profile.root_key,
             source_key_id=keys.profile.key_id,
             household_id=household_id,
         ),
@@ -144,11 +165,12 @@ def build_owner_profile_mutation_runtime(
         clock=clock,
     )
     return OwnerProfileMutationRuntime(
         auth=ports,
         reads=reads,
         mutations=coordinator,
         profile_mutations=OwnerProfileMutationPorts(
             mutations=coordinator, export_view=results.view_for_receipt
         ),
         downloads=OwnerDownloadPorts(consume_once=results.consume_once, monotonic=clock.monotonic),
+        memory_approvals=locators,
     )

## tests/integration/storage/test_owner_memory_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_owner_memory_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
index e69de29..086714f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_owner_memory_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
@@ -0,0 +1,990 @@
+from __future__ import annotations
+
+import base64
+import json
+from contextlib import asynccontextmanager
+from dataclasses import dataclass
+from datetime import timedelta
+from typing import Any
+from uuid import uuid4
+
+import pytest
+from cryptography.hazmat.primitives.asymmetric import ec
+from sqlalchemy import event
+from tuntun_contracts.actions import MemoryActionDraft
+from tuntun_contracts.base import Sensitivity, canonical_bytes
+from tuntun_contracts.commitments import commit_private
+from tuntun_contracts.provider import RouteAuthorization
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
+from tuntun_core.api.auth_dtos import (
+    BoundActionRequest,
+    BoundPasskeyAssertionRequest,
+    PinChallengeRequest,
+    PreparedMutationConfirmationRequest,
+)
+from tuntun_core.api.memory_action_mapper import (
+    MemoryApproveIntent,
+    MemoryEditApproveIntent,
+    MemoryRejectIntent,
+)
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.bootstrap.action_memory import (
+    build_sqlcipher_action_memory_runtime,
+    build_sqlcipher_lifecycle_external_action_provider,
+    install_lifecycle_external_action_provider,
+)
+from tuntun_core.bootstrap.container import (
+    build_task1_identity_container,
+    build_task1_sqlcipher_uow_factory,
+)
+from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
+from tuntun_core.domain.profile import ConsentPurpose
+from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.evidence import BudgetEvidenceService
+from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
+from tuntun_core.services.providers.output_validator import AssistantTurn
+from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.data_lifecycle.test_export_delete import (
+    _CompletingManagedBackupCatalog,
+    _insert_lifecycle_subject,
+    _profile_export_verifier,
+    _profile_export_writer,
+)
+from tests.integration.storage import test_child_trial_consent as consent_support
+from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.integration.storage.test_owner_profile_mutations import Clock
+
+
+@dataclass
+class OwnerMemoryHarness:
+    database: Any
+    private_key: Any
+    context: Any
+    child_id: Any
+    keys: Any
+    clock: Any
+    factory: Any
+    identity: Any
+    actions: Any
+    owner: Any
+    consent: Any
+    proposal_id: Any
+    sign_count: int = 0
+
+
+@asynccontextmanager
+async def _owner_memory_runtime(database, profile_class="k2"):
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    household_id, owner_id = passkeys._seed_owner_and_passkey(database.engine, private_key)
+    principal = passkeys._principal(household_id, owner_id)
+    context = OwnerRequestContext(principal=principal)
+    passkeys._seed_admin_session(database.engine, principal)
+    passkeys._seed_webauthn_session_authority(database.engine, principal)
+    child_id = uuid4()
+    keys, clock = task1_test_identity_keys(), Clock()
+    with database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
+            (
+                ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id).seal_display_label(
+                    household_id, owner_id, 1, "Owner"
+                ),
+                str(owner_id),
+            ),
+        )
+        _insert_lifecycle_subject(
+            connection,
+            household_id=household_id,
+            subject_id=child_id,
+            profile_class=profile_class,
+            guardian_id=owner_id,
+            guardian_generation=1,
+            authority_generation=1,
+            version=1,
+        )
+    factory = build_task1_sqlcipher_uow_factory(database.engine, clock, keys)
+    try:
+        identity = build_task1_identity_container(
+            factory, clock, keys, action_authorities_installed=True
+        )
+        actions = build_sqlcipher_action_memory_runtime(
+            factory,
+            clock,
+            keys,
+            identity_services=identity.identity_services,
+            budget_evidence=BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock),
+        )
+        command = consent_support._runtime_grant_command(
+            keys,
+            household_id=household_id,
+            guardian_id=owner_id,
+            child_id=child_id,
+            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+        )
+        consent = await identity.identity_services.consents.grant(
+            command,
+            consent_support._runtime_auth(command, clock.now()),
+        )
+        assert (
+            await identity.identity_services.consents.require_current(
+                child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, clock.now()
+            )
+            == consent
+        )
+        lifecycle = build_sqlcipher_lifecycle_external_action_provider(
+            factory,
+            clock,
+            keys,
+            receipts=actions.action_receipts,
+            action_results=actions.action_results,
+            memory_queries=actions.memory_queries,
+            subject_revocations=identity.subject_revocation_cascade,
+            backups=_CompletingManagedBackupCatalog(),
+            profile_export_verifier=_profile_export_verifier(),
+            profile_export_writer=_profile_export_writer(database.path.parent),
+        )
+        install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
+        owner = build_owner_profile_mutation_runtime(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            action_memory=actions,
+            authentication=identity.identity_services.authentication,
+            relying_party=WebAuthnRelyingParty(
+                rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
+            ),
+        )
+        harness = OwnerMemoryHarness(
+            database,
+            private_key,
+            context,
+            child_id,
+            keys,
+            clock,
+            factory,
+            identity,
+            actions,
+            owner,
+            consent,
+            None,
+        )
+        harness.proposal_id = await _stage_preference(harness)
+        with database.engine.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM authentication_grants"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
+            )
+        yield harness
+    finally:
+        await factory.aclose()
+
+
+async def _stage_preference(harness):
+    principal = harness.context.principal
+    session_id, turn_id = uuid4(), uuid4()
+    route = RouteAuthorization(
+        authorization_id=uuid4(),
+        request_id=uuid4(),
+        attempt_id=uuid4(),
+        purpose="cloud_reasoning",
+        household_id=principal.household_id,
+        subject_id=harness.child_id,
+        session_id=session_id,
+        turn_id=turn_id,
+        provider="openai",
+        model="gpt-5.6-sol",
+        request_commitment=commit_private(
+            harness.keys.action_parameters.root_key,
+            harness.keys.action_parameters.key_id,
+            "test.request",
+            b"request",
+        ),
+        max_input_bytes=32000,
+        max_input_units=8000,
+        privacy_receipt_id=uuid4(),
+        consent_receipt_ids=(harness.consent.id,),
+        budget_reservation_id=uuid4(),
+        maximum_sensitivity=Sensitivity.PERSONAL,
+        expires_at=harness.clock.now() + timedelta(minutes=5),
+    )
+    turn = AssistantTurn.model_validate(
+        {
+            "answer_text": "Okay",
+            "answer_language": "en",
+            "memory_proposals": (
+                {
+                    "kind": "remember_preference",
+                    "subject_ref": "subject:current",
+                    "category": "voice",
+                    "key": "detail",
+                    "value": "brief",
+                    "confidence_micros": 900000,
+                    "reason": "asked",
+                },
+            ),
+            "action_proposals": (),
+            "uncertainty_micros": 100000,
+        }
+    )
+    commitment = commit_private(
+        harness.keys.receipt.root_key,
+        harness.keys.receipt.key_id,
+        "provider.response.assistant-turn.v1",
+        canonical_bytes(turn),
+    )
+    receipt = harness.actions.provider_response_receipts._build_receipt(
+        route, commitment, harness.clock.now()
+    )
+    raw = harness.database.engine.raw_connection()
+    try:
+        raw.execute("PRAGMA foreign_keys=OFF")
+        raw.execute(
+            "INSERT INTO provider_response_receipts "
+            "(id,request_id,attempt_id,authorization_id,household_id,subject_id,session_id,"
+            "turn_id,provider,model,output_schema_version,response_hmac_key_id,"
+            "response_hmac_b64,receipt_hmac_key_id,receipt_hmac_b64,produced_at) "
+            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(receipt.receipt_id),
+                str(receipt.request_id),
+                str(receipt.attempt_id),
+                str(receipt.authorization_id),
+                str(receipt.household_id),
+                str(receipt.subject_id),
+                str(receipt.session_id),
+                str(receipt.turn_id),
+                receipt.provider,
+                receipt.model,
+                receipt.output_schema_version,
+                receipt.response_commitment.key_id,
+                receipt.response_commitment.value_b64,
+                receipt.receipt_hmac_key_id,
+                receipt.receipt_hmac_b64,
+                utc_storage(receipt.produced_at),
+            ),
+        )
+        raw.commit()
+    finally:
+        raw.close()
+    staged = await harness.actions.proposal_stager.stage(
+        ValidatedAssistantOutput(
+            turn=turn, route=route, response_receipt=VerifiedProviderResponseReceipt(receipt)
+        ),
+        OutputContext(
+            household_id=principal.household_id,
+            subject_id=harness.child_id,
+            session_id=session_id,
+            turn_id=turn_id,
+        ),
+    )
+    (proposal_id,) = staged.memory_proposal_ids
+    return proposal_id
+
+
+@pytest.mark.asyncio
+async def test_owner_memory_preparation_routes_to_exact_child_review(migrated_database):
+    async with _owner_memory_runtime(migrated_database) as harness:
+        handle = await harness.owner.memory_approvals.issue(harness.context, harness.proposal_id)
+        intent = MemoryApproveIntent(approval_id=handle, confirmed=True)
+        prepared = await harness.owner.mutations.prepare(harness.context, intent, uuid4())
+        assert prepared.prepared_review.content.value == "brief"
+
+
+async def _prepare(harness, *, intent_type=MemoryApproveIntent, replacement_value=None):
+    handle = await harness.owner.memory_approvals.issue(harness.context, harness.proposal_id)
+    fields = {"approval_id": handle, "confirmed": True}
+    if replacement_value is not None:
+        fields["replacement_value"] = replacement_value
+    intent = intent_type(**fields)
+    idempotency_key = uuid4()
+    prepared = await harness.owner.mutations.prepare(harness.context, intent, idempotency_key)
+    return intent, idempotency_key, prepared
+
+
+async def _verify(harness, prepared, idempotency_key):
+    harness.sign_count += 1
+    authentication = harness.owner.auth.step_up
+    assert authentication is not None
+    options = await authentication.create_passkey_options(
+        BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=idempotency_key),
+        harness.context,
+    )
+    payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
+    return await authentication.verify_passkey_assertion(
+        BoundPasskeyAssertionRequest(
+            prepared_mutation_id=prepared.id,
+            idempotency_key=idempotency_key,
+            assertion=passkeys._assertion(
+                private_key=harness.private_key,
+                sign_count=harness.sign_count,
+                challenge=passkeys._unb64url(payload["challenge"]),
+                user_handle=passkeys._user_handle(
+                    harness.context.principal.household_id, harness.context.principal.subject_id
+                ),
+            ),
+        ),
+        harness.context,
+    )
+
+
+def _counts(harness):
+    with harness.database.engine.connect() as connection:
+        return tuple(
+            connection.exec_driver_sql(
+                "SELECT (SELECT count(*) FROM memory_records),"
+                "(SELECT count(*) FROM action_proposals),"
+                "(SELECT count(*) FROM memory_record_child_authorities),"
+                "(SELECT count(*) FROM action_receipts),"
+                "(SELECT count(*) FROM audit_receipts)"
+            ).one()
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ("k2", "n1"))
+@pytest.mark.parametrize("decision", ("approve", "edit_approve", "reject"))
+async def test_real_webauthn_child_decision_and_exact_replay(
+    migrated_database, profile_class, decision
+):
+    async with _owner_memory_runtime(migrated_database, profile_class) as h:
+        assert h.actions.child_memory_consents is h.identity.identity_services.consents
+        assert (
+            h.owner.auth.step_up._local_authentication
+            is h.identity.identity_services.authentication
+        )
+        intent_type = {
+            "approve": MemoryApproveIntent,
+            "edit_approve": MemoryEditApproveIntent,
+            "reject": MemoryRejectIntent,
+        }[decision]
+        intent, key, prepared = await _prepare(
+            h,
+            intent_type=intent_type,
+            replacement_value="concise please" if decision == "edit_approve" else None,
+        )
+        draft, review = prepared.proposal.draft, prepared.prepared_review
+        assert type(draft) is MemoryActionDraft
+        assert draft.child_decision_evidence.original_kind == "preference"
+        assert draft.proposal_id != h.proposal_id
+        assert draft.proposal_id_ref == draft.resource_id == h.proposal_id
+        assert draft.subject_id == h.child_id
+        assert prepared.binding.subject_id == h.context.principal.subject_id
+        assert prepared.binding.session_id == h.context.principal.admin_session_id
+        assert prepared.proposal.required_assurance == "passkey_verified"
+        assert review.child_profile_id == h.child_id
+        assert review.content.value == ("concise please" if decision == "edit_approve" else "brief")
+        assert review.approval_id == intent.approval_id
+        for hidden in (
+            h.consent.id,
+            h.proposal_id,
+            draft.proposal_id,
+            h.context.principal.subject_id,
+        ):
+            assert str(hidden) not in review.model_dump_json()
+        assert await h.owner.mutations.prepare(h.context, intent, key) == prepared
+        with h.database.engine.connect() as connection:
+            stored_locator = str(
+                connection.exec_driver_sql("SELECT * FROM child_memory_approval_locators").all()
+            )
+            assert intent.approval_id not in stored_locator
+            assert "brief" not in stored_locator
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM authentication_grants"
+                ).scalar_one()
+                == 0
+            )
+        grant = await _verify(h, prepared, key)
+        with h.database.engine.connect() as connection:
+            row = connection.exec_driver_sql(
+                "SELECT binding_json,assurance,assurance_source,consumed_at "
+                "FROM authentication_grants WHERE id=?",
+                (str(grant.step_up_grant_id),),
+            ).one()
+            assert tuple(row) == (
+                canonical_bytes(prepared.binding),
+                "passkey_verified",
+                "passkey",
+                None,
+            )
+            before_audits = {
+                row[0] for row in connection.exec_driver_sql("SELECT id FROM audit_receipts")
+            }
+        receipt = await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        assert receipt.outcome == "executed"
+        assert receipt.proposal_id == draft.proposal_id
+        with h.database.engine.connect() as connection:
+            assert tuple(
+                connection.exec_driver_sql(
+                    "SELECT status,decided_by_subject_id,decision_grant_id "
+                    "FROM memory_proposals WHERE proposal_id=?",
+                    (str(h.proposal_id),),
+                ).one()
+            ) == (
+                "rejected" if decision == "reject" else "approved",
+                str(h.context.principal.subject_id),
+                str(grant.step_up_grant_id),
+            )
+            assert tuple(
+                connection.exec_driver_sql(
+                    "SELECT state,grant_id,receipt_id FROM prepared_mutations WHERE id=?",
+                    (str(prepared.id),),
+                ).one()
+            ) == ("executed", str(grant.step_up_grant_id), str(receipt.receipt_id))
+            assert tuple(
+                connection.exec_driver_sql(
+                    "SELECT status,execution_receipt_id FROM action_proposals WHERE id=?",
+                    (str(draft.proposal_id),),
+                ).one()
+            ) == ("executed", str(receipt.receipt_id))
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
+                    (str(grant.step_up_grant_id),),
+                ).scalar_one()
+                is not None
+            )
+            audits = [
+                json.loads(row[1])
+                for row in connection.exec_driver_sql(
+                    "SELECT id,canonical_body_json FROM audit_receipts"
+                )
+                if row[0] not in before_audits
+            ]
+            assert any(
+                item["action_code"] == "memory.child.decision"
+                and item["outcome"] == ("rejected" if decision == "reject" else "approved")
+                and item["correlation_id"] == str(draft.proposal_id)
+                for item in audits
+            )
+            assert any(
+                item["reason_code"] == "memory.executed"
+                and item["correlation_id"] == str(draft.proposal_id)
+                for item in audits
+            )
+            if decision != "reject":
+                record = connection.exec_driver_sql(
+                    "SELECT memory_id,content_json FROM memory_records"
+                ).one()
+                assert record[0] == str(draft.child_decision_evidence.result_memory_id)
+                assert json.loads(record[1])["value"] == review.content.value
+        before_replay = _counts(h)
+        assert before_replay[0] == before_replay[2] == (0 if decision == "reject" else 1)
+        assert (
+            await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+            == receipt
+        )
+        assert _counts(h) == before_replay
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("fault_phase", ("proposal_read", "record_authority", "decision_audit"))
+async def test_real_grant_consumption_and_all_effects_roll_back(migrated_database, fault_phase):
+    async with _owner_memory_runtime(migrated_database) as h:
+        intent, key, prepared = await _prepare(h)
+        grant = await _verify(h, prepared, key)
+        before = _counts(h)
+        consumed = False
+        fault = False
+
+        def observe(_connection, _cursor, statement, _parameters, _context, _many):
+            nonlocal consumed, fault
+            if " ".join(statement.split()).startswith(
+                "UPDATE authentication_grants SET consumed_at="
+            ):
+                consumed = True
+            if consumed and (
+                (
+                    fault_phase == "record_authority"
+                    and "INSERT INTO memory_record_child_authorities" in statement
+                )
+                or (fault_phase == "decision_audit" and "INSERT INTO audit_receipts" in statement)
+            ):
+                fault = True
+                raise RuntimeError("synthetic_post_consumption_failure")
+
+        def fail(_connection, _cursor, statement, _parameters, _context, _many):
+            nonlocal fault
+            if fault_phase == "proposal_read" and consumed and "FROM memory_proposals" in statement:
+                fault = True
+                raise RuntimeError("synthetic_post_consumption_failure")
+
+        event.listen(h.database.engine, "after_cursor_execute", observe)
+        event.listen(h.database.engine, "before_cursor_execute", fail)
+        try:
+            with pytest.raises(RuntimeError, match="synthetic_post_consumption_failure"):
+                await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        finally:
+            event.remove(h.database.engine, "after_cursor_execute", observe)
+            event.remove(h.database.engine, "before_cursor_execute", fail)
+        assert consumed and fault
+        assert _counts(h) == before
+        with h.database.engine.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
+                    (str(grant.step_up_grant_id),),
+                ).scalar_one()
+                is None
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT status FROM memory_proposals WHERE proposal_id=?", (str(h.proposal_id),)
+                ).scalar_one()
+                == "pending"
+            )
+            assert tuple(
+                connection.exec_driver_sql(
+                    "SELECT state,grant_id,receipt_id FROM prepared_mutations"
+                ).one()
+            ) == ("open", None, None)
+            assert tuple(
+                connection.exec_driver_sql(
+                    "SELECT status,execution_receipt_id FROM action_proposals"
+                ).one()
+            ) == ("pending", None)
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT consumed_at FROM webauthn_challenges"
+                ).scalar_one()
+                is not None
+            )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("factor", ("confirmation", "pin"))
+async def test_actual_prepared_child_floor_rejects_weaker_factor(migrated_database, factor):
+    async with _owner_memory_runtime(migrated_database) as h:
+        _, key, prepared = await _prepare(h)
+        auth = h.owner.auth.step_up
+        with pytest.raises(PermissionError):
+            if factor == "confirmation":
+                await auth.confirm(
+                    PreparedMutationConfirmationRequest(
+                        prepared_mutation_id=prepared.id, idempotency_key=key, response="confirm"
+                    ),
+                    h.context,
+                )
+            else:
+                await auth.verify_pin(
+                    PinChallengeRequest(
+                        prepared_mutation_id=prepared.id,
+                        idempotency_key=key,
+                        pin="correct horse battery staple",
+                    ),
+                    h.context,
+                )
+        with h.database.engine.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM authentication_grants"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM authentication_challenges"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql("SELECT count(*) FROM webauthn_challenges").scalar_one()
+                == 0
+            )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "change",
+    ("child_generation", "guardian_generation", "guardian", "proposal_body", "consent", "expiry"),
+)
+async def test_fresh_review_and_real_execution_reject_changed_authority(
+    migrated_database, monkeypatch, change
+):
+    from tuntun_core.adapters.sqlcipher.child_memory_decisions import SqlChildMemoryDecisionService
+
+    async with _owner_memory_runtime(migrated_database) as h:
+        intent, key, prepared = await _prepare(h)
+        grant = await _verify(h, prepared, key)
+        if change == "consent":
+            command = consent_support._runtime_grant_command(
+                h.keys,
+                household_id=h.context.principal.household_id,
+                guardian_id=h.context.principal.subject_id,
+                child_id=h.child_id,
+                purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+                expected_latest_receipt_id=h.consent.id,
+            )
+            newer = await h.identity.identity_services.consents.grant(
+                command, consent_support._runtime_auth(command, h.clock.now())
+            )
+            assert newer.id != h.consent.id
+        elif change == "expiry":
+            later = h.clock.now() + timedelta(minutes=6)
+            monkeypatch.setattr(h.clock, "now", lambda: later)
+        else:
+            with h.database.engine.begin() as db:
+                if change == "child_generation":
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET authority_generation=authority_generation+1 "
+                        "WHERE id=?",
+                        (str(h.child_id),),
+                    )
+                elif change == "guardian_generation":
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET guardian_generation=guardian_generation+1 WHERE id=?",
+                        (str(h.child_id),),
+                    )
+                elif change == "guardian":
+                    other = uuid4()
+                    _insert_lifecycle_subject(
+                        db, household_id=h.context.principal.household_id, subject_id=other
+                    )
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET guardian_id=? WHERE id=?",
+                        (str(other), str(h.child_id)),
+                    )
+                else:
+                    db.exec_driver_sql(
+                        "UPDATE memory_proposals SET "
+                        "content_json=json_set(content_json,'$.value','changed') "
+                        "WHERE proposal_id=?",
+                        (str(h.proposal_id),),
+                    )
+        before = _counts(h)
+        with pytest.raises((PermissionError, KeyError)):
+            await h.owner.mutations.prepare(h.context, intent, key)
+        writer_calls = []
+        consumed = []
+        pending_body_selects = []
+        original_decide = SqlChildMemoryDecisionService.decide_in_uow
+
+        async def observe_writer(self, *args, **kwargs):
+            writer_calls.append(True)
+            return await original_decide(self, *args, **kwargs)
+
+        def observe(connection, cursor, statement, parameters, context, executemany):
+            sql = statement.lower().strip()
+            if sql.startswith("update authentication_grants set consumed_at"):
+                consumed.append(sql)
+            if (
+                sql.startswith("select")
+                and "from memory_proposals" in sql
+                and "content_json" in sql
+            ):
+                pending_body_selects.append(sql)
+
+        monkeypatch.setattr(SqlChildMemoryDecisionService, "decide_in_uow", observe_writer)
+        event.listen(h.database.engine, "after_cursor_execute", observe)
+        try:
+            with pytest.raises((PermissionError, KeyError)):
+                await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        finally:
+            event.remove(h.database.engine, "after_cursor_execute", observe)
+        assert _counts(h) == before
+        with h.database.engine.connect() as db:
+            assert (
+                db.exec_driver_sql(
+                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
+                    (str(grant.step_up_grant_id),),
+                ).scalar_one()
+                is None
+            )
+        if change in {"child_generation", "guardian_generation", "guardian"}:
+            assert writer_calls and consumed
+        if change in {"child_generation", "guardian_generation", "guardian", "consent"}:
+            assert pending_body_selects == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "substitution",
+    (
+        "unknown_handle",
+        "scope_mac",
+        "version",
+        "household",
+        "guardian",
+        "wrong_session",
+        "intent_edit",
+        "grant",
+    ),
+)
+async def test_locator_and_prepared_exact_scope_denials(migrated_database, substitution):
+    async with _owner_memory_runtime(migrated_database) as h:
+        intent, key, prepared = await _prepare(h)
+        if substitution == "grant":
+            grant = await _verify(h, prepared, key)
+            second_intent, second_key, _ = await _prepare(h)
+            with pytest.raises((PermissionError, KeyError)):
+                await h.owner.mutations.execute(
+                    h.context, second_intent, second_key, grant.step_up_grant_id
+                )
+            with h.database.engine.connect() as db:
+                assert (
+                    db.exec_driver_sql(
+                        "SELECT consumed_at FROM authentication_grants WHERE id=?",
+                        (str(grant.step_up_grant_id),),
+                    ).scalar_one()
+                    is None
+                )
+            return
+        supplied_context = h.context
+        supplied_intent = intent
+        if substitution == "unknown_handle":
+            supplied_intent = MemoryApproveIntent(approval_id="appr_" + "Z" * 43, confirmed=True)
+            key = uuid4()
+        elif substitution == "wrong_session":
+            from dataclasses import replace
+
+            supplied_context = replace(
+                h.context,
+                principal=h.context.principal.model_copy(update={"admin_session_id": uuid4()}),
+            )
+        elif substitution == "intent_edit":
+            supplied_intent = MemoryEditApproveIntent(
+                approval_id=intent.approval_id, confirmed=True, replacement_value="changed"
+            )
+        else:
+            # A privileged storage fault is not sufficient to mint a usable locator.
+            raw = h.database.engine.raw_connection()
+            try:
+                raw.execute("PRAGMA foreign_keys=OFF")
+                if substitution == "scope_mac":
+                    raw.execute(
+                        "UPDATE child_memory_approval_locators SET scope_hmac=?",
+                        (base64.b64encode(b"x" * 32).decode(),),
+                    )
+                elif substitution == "version":
+                    raw.execute("UPDATE child_memory_approval_locators SET proposal_version=2")
+                else:
+                    column = "household_id" if substitution == "household" else "guardian_id"
+                    raw.execute(
+                        f"UPDATE child_memory_approval_locators SET {column}=?", (str(uuid4()),)
+                    )
+                raw.commit()
+            finally:
+                raw.close()
+        before = _counts(h)
+        with pytest.raises((PermissionError, KeyError)):
+            await h.owner.mutations.prepare(supplied_context, supplied_intent, key)
+        assert _counts(h) == before
+
+
+async def _stage_internal_variant(h, **changes):
+    """Supplemental internal kinds fixture; provider mapper remains preference-only."""
+    from tuntun_contracts.memory import MemoryProposalDraft
+    from tuntun_core.adapters.sqlcipher.local_memory import (
+        _proposal_context_from_row,
+        _proposal_draft_from_row,
+        _proposal_row,
+    )
+
+    async with h.factory() as uow:
+        row = await uow.run_sync(lambda tx: _proposal_row(tx, h.proposal_id))
+    original = _proposal_draft_from_row(row)
+    context = _proposal_context_from_row(row)
+    variant = MemoryProposalDraft.model_validate(
+        {
+            **original.model_dump(mode="python"),
+            "proposal_id": uuid4(),
+            "idempotency_key": uuid4(),
+            **changes,
+        },
+        strict=True,
+    )
+    await h.actions.memory_proposals.stage(variant, context)
+    h.proposal_id = variant.proposal_id
+    return variant
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("scope", ("guardian", "household"))
+async def test_locator_denied_scope_never_selects_pending_claim_body(migrated_database, scope):
+    async with _owner_memory_runtime(migrated_database) as h:
+        with h.database.engine.begin() as db:
+            if scope == "guardian":
+                other = uuid4()
+                _insert_lifecycle_subject(
+                    db, household_id=h.context.principal.household_id, subject_id=other
+                )
+                db.exec_driver_sql(
+                    "UPDATE subjects SET guardian_id=? WHERE id=?", (str(other), str(h.child_id))
+                )
+            else:
+                other = uuid4()
+                db.exec_driver_sql(
+                    "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
+                    "VALUES(?,?,?,?)",
+                    (
+                        str(other),
+                        b"synthetic-household",
+                        "Asia/Singapore",
+                        utc_storage(h.clock.now()),
+                    ),
+                )
+                db.exec_driver_sql(
+                    "UPDATE memory_proposals SET household_id=? WHERE proposal_id=?",
+                    (str(other), str(h.proposal_id)),
+                )
+        bodies = []
+
+        def observe(_connection, _cursor, statement, _parameters, _context, _many):
+            if (
+                statement.lstrip().upper().startswith("SELECT")
+                and "content_json" in statement
+                and "memory_proposals" in statement
+            ):
+                bodies.append(statement)
+
+        event.listen(h.database.engine, "before_cursor_execute", observe)
+        try:
+            with pytest.raises(PermissionError):
+                await h.owner.memory_approvals.issue(h.context, h.proposal_id)
+        finally:
+            event.remove(h.database.engine, "before_cursor_execute", observe)
+        assert bodies == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("kind", "decision"),
+    (
+        ("episodic", "approve"),
+        ("semantic", "approve"),
+        ("preference", "approve"),
+        ("procedural", "approve"),
+        ("relational", "approve"),
+        ("policy", "approve"),
+        ("policy", "reject"),
+    ),
+)
+async def test_full_typed_review_all_durable_kinds_and_preference_only_edit(
+    migrated_database, kind, decision
+):
+    from tuntun_contracts.memory import (
+        EpisodicContent,
+        PolicyContent,
+        PreferenceContent,
+        ProceduralContent,
+        RelationalContent,
+        SemanticContent,
+    )
+
+    async with _owner_memory_runtime(migrated_database) as h:
+        long_value = "A detailed final memory claim. " * 50
+        contents = {
+            "episodic": EpisodicContent(
+                kind="episodic",
+                event_summary=long_value,
+                occurred_at=h.clock.now(),
+                participant_ids=(h.child_id,),
+            ),
+            "semantic": SemanticContent(
+                kind="semantic", subject="child", predicate="likes", object=long_value
+            ),
+            "preference": PreferenceContent(
+                category="voice", key="detail", value=long_value, strength_micros=900000
+            ),
+            "procedural": ProceduralContent(
+                kind="procedural",
+                name="bedtime",
+                steps=tuple("Step " + str(i) + " " + "x" * 400 for i in range(8)),
+            ),
+            "relational": RelationalContent(
+                kind="relational",
+                subject_id=h.child_id,
+                relation="guardian",
+                object_subject_id=h.context.principal.subject_id,
+            ),
+            "policy": PolicyContent(kind="policy", key="volume", value=3),
+        }
+        content = contents[kind]
+        await _stage_internal_variant(h, content=content)
+        intent, key, prepared = await _prepare(
+            h, intent_type=MemoryRejectIntent if decision == "reject" else MemoryApproveIntent
+        )
+        assert prepared.prepared_review.content == content
+        assert prepared.proposal.draft.child_decision_evidence.original_kind == content.kind
+        assert len(prepared.display_text) <= 256
+        assert await h.owner.mutations.prepare(h.context, intent, key) == prepared
+        if kind != "preference":
+            with pytest.raises(PermissionError, match="edit_requires_preference"):
+                await _prepare(h, intent_type=MemoryEditApproveIntent, replacement_value="bounded")
+        grant = await _verify(h, prepared, key)
+        await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        with h.database.engine.connect() as db:
+            if decision == "reject":
+                assert db.exec_driver_sql("SELECT count(*) FROM memory_records").scalar_one() == 0
+                assert (
+                    db.exec_driver_sql(
+                        "SELECT status FROM memory_proposals WHERE proposal_id=?",
+                        (str(h.proposal_id),),
+                    ).scalar_one()
+                    == "rejected"
+                )
+            else:
+                assert json.loads(
+                    db.exec_driver_sql("SELECT content_json FROM memory_records").scalar_one()
+                ) == content.model_dump(mode="json")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("deadline", (None, "past", "future"))
+async def test_prepared_replace_freezes_deadline_and_preserves_authority_history(
+    migrated_database, deadline
+):
+    async with _owner_memory_runtime(migrated_database) as h:
+        intent, key, prepared = await _prepare(h)
+        grant = await _verify(h, prepared, key)
+        await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        result_id = prepared.proposal.draft.child_decision_evidence.result_memory_id
+        exact_deadline = (
+            None
+            if deadline is None
+            else h.clock.now() + timedelta(days=-1 if deadline == "past" else 30)
+        )
+        with h.database.engine.begin() as db:
+            db.exec_driver_sql(
+                "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
+                (None if exact_deadline is None else utc_storage(exact_deadline), str(result_id)),
+            )
+            history = tuple(
+                db.exec_driver_sql("SELECT * FROM memory_record_child_authorities").one()
+            )
+        await _stage_internal_variant(
+            h, operation="replace", target_memory_id=result_id, expected_version=1
+        )
+        intent, key, prepared = await _prepare(h)
+        assert prepared.prepared_review.target_valid_until == exact_deadline
+        assert prepared.prepared_review.target_version == 1
+        assert prepared.proposal.draft.child_decision_evidence.result_memory_id == result_id
+        grant = await _verify(h, prepared, key)
+        await h.owner.mutations.execute(h.context, intent, key, grant.step_up_grant_id)
+        with h.database.engine.connect() as db:
+            assert tuple(
+                db.exec_driver_sql("SELECT version,valid_until FROM memory_records").one()
+            ) == (2, None if exact_deadline is None else utc_storage(exact_deadline))
+            assert (
+                tuple(
+                    db.exec_driver_sql(
+                        "SELECT * FROM memory_record_child_authorities WHERE memory_version=1"
+                    ).one()
+                )
+                == history
+            )
+            assert (
+                db.exec_driver_sql(
+                    "SELECT count(*) FROM memory_record_child_authorities"
+                ).scalar_one()
+                == 2
+            )

## tests/unit/api/test_memory_action_mapper.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/api/test_memory_action_mapper.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_memory_action_mapper.py
index e69de29..5ab74be 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/api/test_memory_action_mapper.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_memory_action_mapper.py
@@ -0,0 +1,47 @@
+from __future__ import annotations
+
+from uuid import uuid4
+
+import pytest
+from pydantic import ValidationError
+from tuntun_core.api.memory_action_mapper import (
+    MemoryApproveIntent,
+    MemoryEditApproveIntent,
+    _require_intent,
+)
+
+
+@pytest.mark.parametrize("value", (False, 1, "true", None))
+def test_constructed_intent_requires_exact_true_confirmation(value):
+    intent = MemoryApproveIntent.model_construct(approval_id="appr_" + "A" * 43, confirmed=value)
+    with pytest.raises(PermissionError):
+        _require_intent(intent)
+
+
+def test_intent_rejects_subclass_extra_authority_and_raw_uuid():
+    class Subclass(MemoryApproveIntent):
+        pass
+
+    with pytest.raises(PermissionError):
+        _require_intent(Subclass(approval_id="appr_" + "A" * 43, confirmed=True))
+    with pytest.raises(ValidationError):
+        MemoryApproveIntent(approval_id=str(uuid4()), confirmed=True)
+    valid = MemoryApproveIntent(approval_id="appr_" + "A" * 43, confirmed=True)
+    with pytest.raises(PermissionError):
+        _require_intent(valid.model_copy(update={"child_profile_id": uuid4()}))
+
+
+def test_preference_edit_keeps_existing_512_character_bound():
+    values = {"approval_id": "appr_" + "A" * 43, "confirmed": True}
+    assert (
+        len(MemoryEditApproveIntent(**values, replacement_value="x" * 512).replacement_value) == 512
+    )
+    with pytest.raises(ValidationError):
+        MemoryEditApproveIntent(**values, replacement_value="x" * 513)
+
+
+def test_public_memory_intent_cannot_supply_original_kind():
+    with pytest.raises(ValidationError):
+        MemoryApproveIntent(
+            approval_id="appr_" + "A" * 43, confirmed=True, original_kind="preference"
+        )

## tests/unit/api/test_owner_mutation_coordinator.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/api/test_owner_mutation_coordinator.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_mutation_coordinator.py
index d3b5bc7..199f646 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/api/test_owner_mutation_coordinator.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_mutation_coordinator.py
@@ -196,20 +196,23 @@ class _LockCheckingAuthority(_Authority):
         self,
         uow: object,
         context: OwnerRequestContext,
         now: datetime,
     ) -> OwnerRequestContext:
         assert self._locks.active
         return await super().require_current_in_uow(uow, context, now)
 
 
 class _Mapper:
+    async def review_in_uow(self, uow, context, intent, action):
+        return None
+
     def __init__(self, mapped: MappedOwnerMutation) -> None:
         self.mapped = mapped
         self.intent_calls: list[tuple[OwnerRequestContext, UUID, object]] = []
         self.calls: list[tuple[object, OwnerRequestContext, object, UUID]] = []
 
     def intent_commitment(
         self,
         context: OwnerRequestContext,
         idempotency_key: UUID,
         intent: object,

## tests/integration/storage/test_owner_profile_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_owner_profile_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
index 0d473c8..f7107a6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_owner_profile_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
@@ -165,20 +165,21 @@ async def test_owner_profile_lifecycle_uses_real_admin_session_without_conversat
         with pytest.raises(PermissionError, match="profile_confirmation_label_mismatch"):
             await coordinator.prepare(
                 context, intent.model_copy(update={"exact_label": "wrong"}), idempotency_key
             )
         with migrated_database.engine.connect() as connection:
             assert (
                 connection.exec_driver_sql("SELECT count(*) FROM prepared_mutations").scalar_one()
                 == 0
             )
         prepared = await coordinator.prepare(context, intent, idempotency_key)
+        assert prepared.prepared_review is None
         repeated = await coordinator.prepare(context, intent, idempotency_key)
         assert repeated == prepared
         with pytest.raises(PermissionError, match="prepared_mutation_intent_mismatch"):
             await coordinator.prepare(
                 context, intent.model_copy(update={"exact_label": "changed"}), idempotency_key
             )
         assert prepared.binding.subject_id == owner_id != profile_id
         assert prepared.binding.session_id == principal.admin_session_id
         assert prepared.binding.resource_id == profile_id
         assert prepared.proposal.required_assurance == "passkey_verified"

## apps/core/migrations/versions/0021_child_memory_locators.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/migrations/versions/0021_child_memory_locators.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0021_child_memory_locators.py
index e69de29..cb922ef 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/migrations/versions/0021_child_memory_locators.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/migrations/versions/0021_child_memory_locators.py
@@ -0,0 +1,124 @@
+from __future__ import annotations
+
+import sqlalchemy as sa
+from alembic import op
+
+revision = "0021_child_memory_locators"
+down_revision = "0020_child_memory_record_auth"
+branch_labels = None
+depends_on = None
+
+
+def _canonical_hmac_check(column: str) -> sa.CheckConstraint:
+    return sa.CheckConstraint(
+        " AND ".join(
+            (
+                f"typeof({column})='text'",
+                f"length({column})=44",
+                f"substr({column},1,42) NOT GLOB '*[^A-Za-z0-9+/]*'",
+                f"substr({column},43,1) GLOB '[AEIMQUYcgkosw048]'",
+                f"substr({column},44,1)='='",
+            )
+        )
+    )
+
+
+def _key_id_check() -> sa.CheckConstraint:
+    return sa.CheckConstraint(
+        "typeof(key_id)='text' AND length(key_id) BETWEEN 8 AND 128 "
+        "AND substr(key_id,1,1) GLOB '[A-Za-z0-9]' "
+        "AND key_id NOT GLOB '*[^A-Za-z0-9_.:-]*'"
+    )
+
+
+def _uuid_check(column: str) -> sa.CheckConstraint:
+    return sa.CheckConstraint(
+        " AND ".join(
+            (
+                f"typeof({column})='text'",
+                f"length({column})=36",
+                f"substr({column},1,8) NOT GLOB '*[^0-9a-f]*'",
+                f"substr({column},9,1)='-'",
+                f"substr({column},10,4) NOT GLOB '*[^0-9a-f]*'",
+                f"substr({column},14,1)='-'",
+                f"substr({column},15,4) NOT GLOB '*[^0-9a-f]*'",
+                f"substr({column},19,1)='-'",
+                f"substr({column},20,4) NOT GLOB '*[^0-9a-f]*'",
+                f"substr({column},24,1)='-'",
+                f"substr({column},25,12) NOT GLOB '*[^0-9a-f]*'",
+            )
+        )
+    )
+
+
+def _utc_check(column: str) -> sa.CheckConstraint:
+    seconds = f"substr({column},1,19)"
+    return sa.CheckConstraint(
+        " AND ".join(
+            (
+                f"typeof({column})='text'",
+                f"length({column})=27",
+                f"{seconds} GLOB "
+                "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
+                "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]'",
+                f"substr({column},20,1)='.'",
+                f"substr({column},21,6) NOT GLOB '*[^0-9]*'",
+                f"substr({column},27,1)='Z'",
+                f"substr({column},1,4) BETWEEN '0001' AND '9999'",
+                f"COALESCE(strftime('%Y-%m-%dT%H:%M:%S',{seconds},'+0 seconds')={seconds},0)",
+            )
+        )
+    )
+
+
+def upgrade() -> None:
+    op.create_table(
+        "child_memory_approval_locators",
+        sa.Column("digest", sa.String(44), primary_key=True),
+        sa.Column("key_id", sa.String(128), nullable=False),
+        sa.Column("scope_hmac", sa.String(44), nullable=False),
+        sa.Column(
+            "household_id",
+            sa.String(36),
+            sa.ForeignKey("households.id", ondelete="CASCADE"),
+            nullable=False,
+        ),
+        sa.Column(
+            "guardian_id",
+            sa.String(36),
+            sa.ForeignKey("subjects.id", ondelete="CASCADE"),
+            nullable=False,
+        ),
+        sa.Column("proposal_id", sa.String(36), nullable=False),
+        sa.Column("proposal_version", sa.Integer, nullable=False),
+        sa.Column("created_at", sa.String(27), nullable=False),
+        sa.Column("expires_at", sa.String(27), nullable=False),
+        sa.ForeignKeyConstraint(
+            ["proposal_id", "proposal_version"],
+            [
+                "memory_proposal_child_authorities.proposal_id",
+                "memory_proposal_child_authorities.proposal_version",
+            ],
+            ondelete="CASCADE",
+        ),
+        sa.CheckConstraint(
+            "typeof(proposal_version)='integer' AND proposal_version BETWEEN 1 AND 9007199254740991"
+        ),
+        _canonical_hmac_check("digest"),
+        _canonical_hmac_check("scope_hmac"),
+        _key_id_check(),
+        _uuid_check("household_id"),
+        _uuid_check("guardian_id"),
+        _uuid_check("proposal_id"),
+        _utc_check("created_at"),
+        _utc_check("expires_at"),
+        sa.CheckConstraint("expires_at>created_at"),
+    )
+    op.create_index(
+        "ix_child_memory_locator_expiry", "child_memory_approval_locators", ["expires_at"]
+    )
+
+
+def downgrade() -> None:
+    # These mappings are ephemeral locators, never approval or record evidence.
+    op.drop_table("child_memory_approval_locators")

## tests/integration/storage/test_child_memory_approval_locator_migration.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_child_memory_approval_locator_migration.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_approval_locator_migration.py
index e69de29..4ad1117 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/storage/test_child_memory_approval_locator_migration.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_child_memory_approval_locator_migration.py
@@ -0,0 +1,509 @@
+from __future__ import annotations
+
+import base64
+from dataclasses import dataclass
+from datetime import UTC, datetime, timedelta
+from pathlib import Path
+from uuid import UUID, uuid4
+
+import pytest
+from alembic import command
+from alembic.config import Config
+from sqlalchemy.engine import Connection, Engine
+from sqlalchemy.exc import IntegrityError
+from tuntun_contracts.base import JCS_MAX_SAFE_INTEGER, Commitment
+from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
+from tuntun_core.services.storage_time import utc_storage
+
+_KEY = bytes(range(32))
+_NOW = datetime(2026, 9, 20, 9, 0, tzinfo=UTC)
+_LOCATOR_COLUMNS = (
+    "digest",
+    "key_id",
+    "household_id",
+    "guardian_id",
+    "proposal_id",
+    "proposal_version",
+    "created_at",
+    "expires_at",
+    "scope_hmac",
+)
+
+
+@dataclass(frozen=True)
+class _Ids:
+    household: UUID
+    guardian: UUID
+    child: UUID
+    consent: UUID
+    proposal: UUID
+
+
+def _config(path: Path) -> Config:
+    config = Config("apps/core/alembic.ini")
+    config.attributes["sqlcipher_path"] = path
+    config.attributes["sqlcipher_key"] = _KEY
+    return config
+
+
+def _private_database(tmp_path: Path, revision: str) -> tuple[Path, Engine]:
+    private = tmp_path / "private"
+    private.mkdir(mode=0o700)
+    path = private / "migration.db"
+    command.upgrade(_config(path), revision)
+    return path, create_sqlcipher_engine(path, _KEY)
+
+
+def _commitment(key_id: str) -> str:
+    return Commitment(
+        algorithm="HMAC-SHA-256",
+        key_id=key_id,
+        value_b64=base64.b64encode(bytes(range(32))).decode("ascii"),
+    ).model_dump_json()
+
+
+def _insert_proposal_authority(
+    connection: Connection,
+    ids: _Ids,
+    *,
+    proposal_id: UUID | None = None,
+    proposal_version: int = 1,
+) -> UUID:
+    captured_proposal = ids.proposal if proposal_id is None else proposal_id
+    connection.exec_driver_sql(
+        "INSERT INTO memory_proposals "
+        "(proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,"
+        "turn_id,actor_subject_id,idempotency_key,target_memory_id,expected_memory_version,"
+        "kind,audience,sensitivity,content_json,confidence_micros,reason,"
+        "claim_commitment_json,source_receipt_ids_json,expires_at,created_at,decided_at,"
+        "decided_by_subject_id,decision_grant_id) "
+        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+        (
+            str(captured_proposal),
+            proposal_version,
+            "pending",
+            "create",
+            str(ids.household),
+            str(ids.child),
+            str(uuid4()),
+            str(uuid4()),
+            str(ids.child),
+            str(uuid4()),
+            None,
+            None,
+            "preference",
+            "guardian_child",
+            "personal",
+            '{"kind":"preference","category":"food","key":"breakfast",'
+            '"value":"idli","strength_micros":900000}',
+            900_000,
+            "asked",
+            _commitment("claim-key-v1"),
+            f'["{uuid4()}"]',
+            utc_storage(_NOW + timedelta(minutes=15)),
+            utc_storage(_NOW),
+            None,
+            None,
+            None,
+        ),
+    )
+    connection.exec_driver_sql(
+        "INSERT INTO memory_proposal_child_authorities "
+        "(proposal_id,proposal_version,household_id,subject_id,child_profile_class,"
+        "subject_authority_generation,guardian_id,guardian_generation,"
+        "child_consent_receipt_id,operation,audience,target_memory_id,target_memory_version,"
+        "captured_at,commitment_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+        (
+            str(captured_proposal),
+            proposal_version,
+            str(ids.household),
+            str(ids.child),
+            "k2",
+            1,
+            str(ids.guardian),
+            1,
+            str(ids.consent),
+            "create",
+            "guardian_child",
+            None,
+            None,
+            utc_storage(_NOW),
+            _commitment("authority-key-v1"),
+        ),
+    )
+    return captured_proposal
+
+
+def _seed_dependencies(engine: Engine) -> _Ids:
+    ids = _Ids(uuid4(), uuid4(), uuid4(), uuid4(), uuid4())
+    now = utc_storage(_NOW)
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (str(ids.household), b"household", "Asia/Singapore", now),
+        )
+        for subject_id, profile_class, guardian_id, guardian_generation in (
+            (ids.guardian, "adult", None, 0),
+            (ids.child, "k2", ids.guardian, 1),
+        ):
+            connection.exec_driver_sql(
+                "INSERT INTO subjects "
+                "(id,household_id,guardian_id,guardian_generation,profile_class,"
+                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+                "active,authority_generation,version,next_reenrollment_reminder_at,"
+                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+                (
+                    str(subject_id),
+                    str(ids.household),
+                    None if guardian_id is None else str(guardian_id),
+                    guardian_generation,
+                    profile_class,
+                    b"profile",
+                    None,
+                    b"[]",
+                    1,
+                    1,
+                    1,
+                    None,
+                    now,
+                    now,
+                    None,
+                ),
+            )
+        connection.exec_driver_sql(
+            "INSERT INTO consent_receipts "
+            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
+            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
+            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(ids.consent),
+                str(ids.household),
+                str(ids.child),
+                str(ids.guardian),
+                str(ids.guardian),
+                1,
+                "child_durable_memory_v1",
+                1,
+                "phase1-v1",
+                "phase1-disclosure-v1",
+                "receipt-key-v1",
+                b"r" * 32,
+                now,
+                utc_storage(_NOW + timedelta(days=1)),
+            ),
+        )
+        _insert_proposal_authority(connection, ids)
+    return ids
+
+
+def _hmac(seed: int) -> str:
+    return base64.b64encode(bytes([seed]) * 32).decode("ascii")
+
+
+def _locator_values(ids: _Ids) -> dict[str, object]:
+    return {
+        "digest": _hmac(1),
+        "key_id": "locator-key:v1",
+        "household_id": str(ids.household),
+        "guardian_id": str(ids.guardian),
+        "proposal_id": str(ids.proposal),
+        "proposal_version": 1,
+        "created_at": utc_storage(_NOW),
+        "expires_at": utc_storage(_NOW + timedelta(minutes=5)),
+        "scope_hmac": _hmac(2),
+    }
+
+
+def _insert_locator(connection: Connection, values: dict[str, object]) -> None:
+    connection.exec_driver_sql(
+        "INSERT INTO child_memory_approval_locators "
+        f"({','.join(_LOCATOR_COLUMNS)}) VALUES({','.join('?' for _ in _LOCATOR_COLUMNS)})",
+        tuple(values[column] for column in _LOCATOR_COLUMNS),
+    )
+
+
+def test_0021_upgrade_preserves_parent_data_and_accepts_only_explicit_locator_rows(
+    tmp_path: Path,
+) -> None:
+    path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
+    ids = _seed_dependencies(engine)
+    with engine.connect() as connection:
+        preserved = {
+            table: connection.exec_driver_sql(f"SELECT * FROM {table} ORDER BY 1").fetchall()
+            for table in (
+                "households",
+                "subjects",
+                "memory_proposals",
+                "memory_proposal_child_authorities",
+            )
+        }
+    engine.dispose()
+
+    command.upgrade(_config(path), "0021_child_memory_locators")
+
+    migrated = create_sqlcipher_engine(path, _KEY)
+    try:
+        with migrated.begin() as connection:
+            for table, rows in preserved.items():
+                assert (
+                    connection.exec_driver_sql(f"SELECT * FROM {table} ORDER BY 1").fetchall()
+                    == rows
+                )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM child_memory_approval_locators"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
+                == "0021_child_memory_locators"
+            )
+            columns = tuple(
+                row[1]
+                for row in connection.exec_driver_sql(
+                    "PRAGMA table_info(child_memory_approval_locators)"
+                )
+            )
+            assert len(columns) == len(_LOCATOR_COLUMNS)
+            assert set(columns) == set(_LOCATOR_COLUMNS)
+            assert {
+                (row[2], row[3], row[4], row[6])
+                for row in connection.exec_driver_sql(
+                    "PRAGMA foreign_key_list(child_memory_approval_locators)"
+                )
+            } == {
+                ("households", "household_id", "id", "CASCADE"),
+                ("subjects", "guardian_id", "id", "CASCADE"),
+                (
+                    "memory_proposal_child_authorities",
+                    "proposal_id",
+                    "proposal_id",
+                    "CASCADE",
+                ),
+                (
+                    "memory_proposal_child_authorities",
+                    "proposal_version",
+                    "proposal_version",
+                    "CASCADE",
+                ),
+            }
+            _insert_locator(connection, _locator_values(ids))
+            assert connection.exec_driver_sql(
+                "SELECT digest,key_id,scope_hmac FROM child_memory_approval_locators"
+            ).one() == (_hmac(1), "locator-key:v1", _hmac(2))
+    finally:
+        migrated.dispose()
+
+
+@pytest.mark.parametrize(
+    ("field", "invalid"),
+    (
+        pytest.param("digest", "!" + _hmac(1)[1:], id="digest-alphabet"),
+        pytest.param("digest", _hmac(1)[:-2] + "B=", id="digest-pad-bits"),
+        pytest.param("digest", _hmac(1)[:-1] + "A", id="digest-padding"),
+        pytest.param("scope_hmac", "!" + _hmac(2)[1:], id="scope-alphabet"),
+        pytest.param("scope_hmac", _hmac(2)[:-2] + "B=", id="scope-pad-bits"),
+        pytest.param("scope_hmac", _hmac(2)[:-1] + "A", id="scope-padding"),
+        pytest.param("key_id", "short", id="key-id-short"),
+        pytest.param("key_id", "-ocator-key:v1", id="key-id-prefix"),
+        pytest.param("key_id", "locator-key@v1", id="key-id-alphabet"),
+        pytest.param(
+            "household_id",
+            "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA",
+            id="household-uppercase",
+        ),
+        pytest.param(
+            "guardian_id",
+            "00000000-0000-0000-0000-00000000000g",
+            id="guardian-alphabet",
+        ),
+        pytest.param(
+            "proposal_id",
+            "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA",
+            id="proposal-uppercase",
+        ),
+        pytest.param("proposal_version", 0, id="proposal-version-zero"),
+        pytest.param("proposal_version", 1.5, id="proposal-version-real"),
+        pytest.param("created_at", "2026-09-20T09:00:00Z", id="created-microseconds"),
+        pytest.param(
+            "created_at",
+            "2026-02-29T09:00:00.000000Z",
+            id="created-calendar",
+        ),
+        pytest.param(
+            "created_at",
+            "2026-00-20T09:00:00.000000Z",
+            id="created-month-zero",
+        ),
+        pytest.param(
+            "created_at",
+            "2026-09-20T24:00:00.000000Z",
+            id="created-hour",
+        ),
+        pytest.param(
+            "expires_at",
+            "2026-13-20T09:05:00.000000Z",
+            id="expiry-month-thirteen",
+        ),
+        pytest.param(
+            "expires_at",
+            "2026-09-20T99:05:00.000000Z",
+            id="expiry-hour-ninety-nine",
+        ),
+        pytest.param(
+            "expires_at",
+            "2026-09-20T09:00:00.000000Z",
+            id="expiry-not-after-created",
+        ),
+    ),
+)
+def test_0021_rejects_noncanonical_or_out_of_contract_locator_fields(
+    tmp_path: Path,
+    field: str,
+    invalid: object,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+    values = _locator_values(ids)
+    values[field] = invalid
+
+    try:
+        with pytest.raises(IntegrityError), engine.begin() as connection:
+            _insert_locator(connection, values)
+    finally:
+        engine.dispose()
+
+
+def test_0021_rejects_proposal_version_above_canonical_contract_bound(
+    tmp_path: Path,
+) -> None:
+    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+    oversized_version = JCS_MAX_SAFE_INTEGER + 1
+    values = _locator_values(ids)
+    values["proposal_version"] = oversized_version
+
+    try:
+        with engine.connect() as connection:
+            # Isolate the locator's own bound: the v1 proposal schema intentionally
+            # admits only version 1, so no oversized parent can be seeded.
+            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
+            with pytest.raises(IntegrityError):
+                _insert_locator(connection, values)
+    finally:
+        engine.dispose()
+
+
+@pytest.mark.parametrize("scope", ("household", "guardian", "proposal", "version"))
+def test_0021_enforces_locator_scope_foreign_keys(tmp_path: Path, scope: str) -> None:
+    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+    values = _locator_values(ids)
+    if scope == "version":
+        values["proposal_version"] = 2
+    else:
+        values[f"{scope}_id"] = str(uuid4())
+
+    try:
+        with pytest.raises(IntegrityError), engine.begin() as connection:
+            _insert_locator(connection, values)
+    finally:
+        engine.dispose()
+
+
+def test_0021_expiry_index_supports_pruning_ephemeral_locators(tmp_path: Path) -> None:
+    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+    expired = _locator_values(ids)
+    expired["created_at"] = utc_storage(_NOW - timedelta(minutes=10))
+    expired["expires_at"] = utc_storage(_NOW - timedelta(minutes=5))
+    current = _locator_values(ids)
+    current["digest"] = _hmac(3)
+    current["scope_hmac"] = _hmac(4)
+
+    try:
+        with engine.begin() as connection:
+            _insert_locator(connection, expired)
+            _insert_locator(connection, current)
+            plan = connection.exec_driver_sql(
+                "EXPLAIN QUERY PLAN DELETE FROM child_memory_approval_locators WHERE expires_at<=?",
+                (utc_storage(_NOW),),
+            ).fetchall()
+            assert "ix_child_memory_locator_expiry" in " ".join(str(row) for row in plan)
+            connection.exec_driver_sql(
+                "DELETE FROM child_memory_approval_locators WHERE expires_at<=?",
+                (utc_storage(_NOW),),
+            )
+            assert connection.exec_driver_sql(
+                "SELECT digest FROM child_memory_approval_locators"
+            ).fetchall() == [(_hmac(3),)]
+    finally:
+        engine.dispose()
+
+
+def test_0021_cascades_only_ephemeral_locator_mappings(tmp_path: Path) -> None:
+    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+
+    try:
+        with engine.begin() as connection:
+            _insert_locator(connection, _locator_values(ids))
+            connection.exec_driver_sql(
+                "DELETE FROM memory_proposal_child_authorities "
+                "WHERE proposal_id=? AND proposal_version=?",
+                (str(ids.proposal), 1),
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM child_memory_approval_locators"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_proposals WHERE proposal_id=?",
+                    (str(ids.proposal),),
+                ).scalar_one()
+                == 1
+            )
+    finally:
+        engine.dispose()
+
+
+def test_0021_populated_downgrade_discards_only_ephemeral_locator_table(
+    tmp_path: Path,
+) -> None:
+    path, engine = _private_database(tmp_path, "0021_child_memory_locators")
+    ids = _seed_dependencies(engine)
+    with engine.begin() as connection:
+        _insert_locator(connection, _locator_values(ids))
+    engine.dispose()
+
+    command.downgrade(_config(path), "0020_child_memory_record_auth")
+
+    downgraded = create_sqlcipher_engine(path, _KEY)
+    try:
+        with downgraded.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM sqlite_master "
+                    "WHERE type='table' AND name='child_memory_approval_locators'"
+                ).scalar_one()
+                == 0
+            )
+            assert (
+                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
+                == "0020_child_memory_record_auth"
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_proposal_child_authorities "
+                    "WHERE proposal_id=? AND proposal_version=?",
+                    (str(ids.proposal), 1),
+                ).scalar_one()
+                == 1
+            )
+    finally:
+        downgraded.dispose()

## apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
index e69de29..d3de196 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py
@@ -0,0 +1,663 @@
+from __future__ import annotations
+
+import json
+from collections.abc import Callable
+from dataclasses import dataclass
+from datetime import datetime
+from typing import Literal, Protocol, cast
+from uuid import UUID
+
+from tuntun_contracts.base import Sensitivity
+from tuntun_contracts.memory import (
+    MemoryAudience,
+    MemoryKind,
+    MemoryQuery,
+    MemoryReadContext,
+    MemoryRecord,
+)
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.child_memory_decisions import child_memory_record_authority
+from tuntun_core.adapters.sqlcipher.memory_repository import (
+    _memory_content_from_json,
+    _sensitivity_values_up_to,
+)
+from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
+from tuntun_core.services.identity.consent import ConsentDenied
+from tuntun_core.services.memory.child_authority import (
+    AuthenticatedChildMemoryRecordAuthority,
+    MemoryChildAuthorityCommitments,
+)
+from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
+from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
+
+MemoryProjectionPurpose = Literal["recall", "profile_export", "single_export"]
+_PURPOSES = frozenset({"recall", "profile_export", "single_export"})
+_CHILDREN = frozenset({"k2", "n1"})
+_ADULTS = frozenset({"owner", "adult"})
+
+
+class ChildMemoryConsentVerifierPort(Protocol):
+    async def require_current_in_uow(
+        self, uow: IdentityUnitOfWork, subject_id: UUID, purpose: ConsentPurpose, now: datetime
+    ) -> ConsentReceipt: ...
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryReadMetadata:
+    memory_id: UUID
+    household_id: UUID
+    subject_id: UUID
+    version: int
+    kind: MemoryKind
+    audience: MemoryAudience
+    sensitivity: Sensitivity
+    valid_until: datetime | None
+    child_authority: AuthenticatedChildMemoryRecordAuthority | None
+    created_at: datetime
+    updated_at: datetime
+    approved_proposal_id: UUID
+    source_receipt_ids: tuple[UUID, ...]
+    historically_child_bound: bool
+
+    def __post_init__(self) -> None:
+        if (
+            any(
+                type(value) is not UUID
+                for value in (
+                    self.memory_id,
+                    self.household_id,
+                    self.subject_id,
+                    self.approved_proposal_id,
+                )
+            )
+            or type(self.version) is not int
+            or self.version < 1
+            or type(self.kind) is not MemoryKind
+            or type(self.audience) is not MemoryAudience
+            or type(self.sensitivity) is not Sensitivity
+            or type(self.source_receipt_ids) is not tuple
+            or any(type(value) is not UUID for value in self.source_receipt_ids)
+            or type(self.historically_child_bound) is not bool
+            or (
+                self.child_authority is not None
+                and type(self.child_authority) is not AuthenticatedChildMemoryRecordAuthority
+            )
+        ):
+            raise TypeError("memory metadata requires exact immutable values")
+        utc_storage(self.created_at)
+        utc_storage(self.updated_at)
+        if self.valid_until is not None:
+            utc_storage(self.valid_until)
+
+
+@dataclass(frozen=True, slots=True)
+class MemoryProjectionAuthorization:
+    may_read_body: bool
+    metadata: MemoryReadMetadata
+    context: MemoryReadContext
+    purpose: MemoryProjectionPurpose
+    checked_at: datetime
+    current_child_consent_receipt_id: UUID | None
+    current_subject_authority_generation: int
+    current_guardian_generation: int | None
+
+
+def current_memory_owner_generation(
+    tx: UnitOfWorkProtocol, household_id: UUID, actor_id: UUID
+) -> int | None:
+    row = (
+        tx.exec_driver_sql(
+            "SELECT o.owner_generation,s.authority_generation,s.active,"
+            "s.revoked_at,s.profile_class "
+            "FROM current_owner_authority o JOIN subjects s "
+            "ON s.id=o.subject_id AND s.household_id=o.household_id "
+            "WHERE o.household_id=? AND o.subject_id=?",
+            (str(household_id), str(actor_id)),
+        )
+        .mappings()
+        .first()
+    )
+    if row is None:
+        return None
+    if type(row["owner_generation"]) is not int or type(row["authority_generation"]) is not int:
+        raise ValueError("memory owner authority corrupt")
+    if (
+        row["owner_generation"] < 1
+        or row["owner_generation"] != row["authority_generation"]
+        or row["profile_class"] != "owner"
+        or row["active"] != 1
+        or row["revoked_at"] is not None
+    ):
+        return None
+    return row["owner_generation"]
+
+
+def _metadata_json(tx: UnitOfWorkProtocol, memory_id: UUID) -> str | None:
+    # The exact-version join never treats retained history as current evidence.
+    row = (
+        tx.exec_driver_sql(
+            "SELECT m.memory_id,m.household_id,m.subject_id,m.version,m.kind,m.audience,"
+            "m.sensitivity,m.valid_until,m.created_at,m.updated_at,m.approved_proposal_id,"
+            "m.source_receipt_ids_json,a.memory_version AS authority_version,"
+            "(EXISTS(SELECT 1 FROM memory_record_child_authorities h WHERE "
+            "h.memory_id=m.memory_id) "
+            "OR EXISTS(SELECT 1 FROM memory_proposal_child_authorities p "
+            "WHERE p.proposal_id=m.approved_proposal_id)) AS historically_child_bound "
+            "FROM memory_records m LEFT JOIN memory_record_child_authorities a "
+            "ON a.memory_id=m.memory_id AND a.memory_version=m.version "
+            "WHERE m.memory_id=? AND m.deleted_at IS NULL",
+            (str(memory_id),),
+        )
+        .mappings()
+        .first()
+    )
+    if row is None:
+        return None
+    snapshot = dict(row)
+    authority = child_memory_record_authority(tx, memory_id, snapshot["version"])
+    if (authority is None) != (snapshot.pop("authority_version") is None):
+        raise ValueError("memory record authority join corrupt")
+    snapshot["child_authority"] = None if authority is None else authority.model_dump(mode="json")
+    return json.dumps(snapshot)
+
+
+def _metadata_from_json(snapshot: str) -> MemoryReadMetadata:
+    row = json.loads(snapshot)
+    version = row["version"]
+    if type(version) is not int or version < 1:
+        raise ValueError("memory record version corrupt")
+    authority = row["child_authority"]
+    receipts = json.loads(row["source_receipt_ids_json"])
+    if type(receipts) is not list or not all(type(value) is str for value in receipts):
+        raise ValueError("memory source receipts corrupt")
+    return MemoryReadMetadata(
+        memory_id=UUID(row["memory_id"]),
+        household_id=UUID(row["household_id"]),
+        subject_id=UUID(row["subject_id"]),
+        version=version,
+        kind=MemoryKind(row["kind"]),
+        audience=MemoryAudience(row["audience"]),
+        sensitivity=Sensitivity(row["sensitivity"]),
+        valid_until=None if row["valid_until"] is None else parse_utc_storage(row["valid_until"]),
+        child_authority=None
+        if authority is None
+        else AuthenticatedChildMemoryRecordAuthority.model_validate_json(
+            json.dumps(authority), strict=True
+        ),
+        created_at=parse_utc_storage(row["created_at"]),
+        updated_at=parse_utc_storage(row["updated_at"]),
+        approved_proposal_id=UUID(row["approved_proposal_id"]),
+        source_receipt_ids=tuple(UUID(value) for value in receipts),
+        historically_child_bound=bool(row["historically_child_bound"]),
+    )
+
+
+def _profile_json(tx: UnitOfWorkProtocol, household_id: UUID, subject_id: UUID) -> str | None:
+    row = (
+        tx.exec_driver_sql(
+            "SELECT id,household_id,profile_class,guardian_id,guardian_generation,"
+            "authority_generation,active,revoked_at FROM subjects WHERE household_id=? AND id=?",
+            (str(household_id), str(subject_id)),
+        )
+        .mappings()
+        .first()
+    )
+    if row is None or row["active"] != 1 or row["revoked_at"] is not None:
+        return None
+    return json.dumps(dict(row))
+
+
+class MemoryProjectionReader:
+    """Shared metadata-first SQL boundary; authorizations are expected snapshots only."""
+
+    def __init__(
+        self,
+        uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        *,
+        child_memory_consents: ChildMemoryConsentVerifierPort | None = None,
+        child_authority_commitments: MemoryChildAuthorityCommitments | None = None,
+    ) -> None:
+        self._uow_factory = uow_factory
+        self._clock = clock
+        self._child_memory_consents = child_memory_consents
+        self._child_authority_commitments = child_authority_commitments
+
+    async def load_metadata_in_uow(
+        self, uow: IdentityUnitOfWork, memory_id: UUID
+    ) -> MemoryReadMetadata | None:
+        if type(memory_id) is not UUID:
+            raise TypeError("memory metadata requires exact UUID")
+        snapshot = await uow.run_sync(lambda tx: _metadata_json(tx, memory_id))
+        if snapshot is None:
+            return None
+        metadata = _metadata_from_json(snapshot)
+        if metadata.child_authority is not None:
+            if self._child_authority_commitments is None:
+                raise PermissionError("child memory record verifier unavailable")
+            self._child_authority_commitments.require_record(metadata.child_authority)
+        return metadata
+
+    async def authorize_metadata_in_uow(
+        self,
+        uow: IdentityUnitOfWork,
+        metadata: MemoryReadMetadata,
+        context: MemoryReadContext,
+        *,
+        purpose: MemoryProjectionPurpose,
+        now: datetime,
+    ) -> MemoryProjectionAuthorization:
+        if type(metadata) is not MemoryReadMetadata or type(context) is not MemoryReadContext:
+            raise TypeError("memory metadata authorization requires exact values")
+        MemoryReadContext.model_validate(context.model_dump(mode="python"), strict=True)
+        utc_storage(now)
+        if purpose not in _PURPOSES:
+            raise ValueError("memory projection purpose invalid")
+        receipt_id: UUID | None = None
+        generation = 0
+        guardian_generation: int | None = None
+
+        def result(allowed: bool) -> MemoryProjectionAuthorization:
+            return MemoryProjectionAuthorization(
+                allowed,
+                metadata,
+                context,
+                purpose,
+                now,
+                receipt_id,
+                generation,
+                guardian_generation,
+            )
+
+        if metadata.household_id != context.household_id:
+            return result(False)
+        current = await self.load_metadata_in_uow(uow, metadata.memory_id)
+        if current != metadata:
+            return result(False)
+        if (
+            metadata.created_at > now
+            or metadata.updated_at > now
+            or (metadata.valid_until is not None and metadata.valid_until <= now)
+        ):
+            return result(False)
+        actor_json, target_json = await uow.run_sync(
+            lambda tx: (
+                _profile_json(tx, context.household_id, context.actor_subject_id),
+                _profile_json(tx, metadata.household_id, metadata.subject_id),
+            )
+        )
+        if actor_json is None or target_json is None:
+            return result(False)
+        actor, target = json.loads(actor_json), json.loads(target_json)
+        generation = target["authority_generation"]
+        if type(generation) is not int or generation < 1:
+            raise ValueError("memory subject authority corrupt")
+        actor_class, target_class = actor["profile_class"], target["profile_class"]
+        if actor_class not in _ADULTS | _CHILDREN:
+            return result(False)
+        signed = metadata.child_authority
+        is_child = (
+            target_class in _CHILDREN or metadata.historically_child_bound or signed is not None
+        )
+        if is_child:
+            if signed is None:
+                return result(False)
+            if self._child_authority_commitments is None:
+                raise PermissionError("child memory record verifier unavailable")
+            authority = self._child_authority_commitments.require_record(signed)
+            if (
+                authority.memory_id != metadata.memory_id
+                or authority.memory_version != metadata.version
+                or authority.household_id != metadata.household_id
+                or authority.subject_id != metadata.subject_id
+                or authority.kind != metadata.kind.value
+                or authority.audience != metadata.audience.value
+                or authority.sensitivity != metadata.sensitivity
+                or authority.valid_until != metadata.valid_until
+                or authority.proposal_id != metadata.approved_proposal_id
+                or authority.source_receipt_ids != metadata.source_receipt_ids
+                or authority.approved_at != metadata.updated_at
+            ):
+                raise PermissionError("child memory record metadata integrity failure")
+            guardian_generation = target["guardian_generation"]
+            if (
+                target_class not in _CHILDREN
+                or authority.approved_at > now
+                or generation != authority.subject_authority_generation
+                or target["guardian_id"] != str(authority.guardian_id)
+                or guardian_generation != authority.guardian_generation
+            ):
+                return result(False)
+            guardian_json = await uow.run_sync(
+                lambda tx: _profile_json(tx, metadata.household_id, authority.guardian_id)
+            )
+            if guardian_json is None or json.loads(guardian_json)["profile_class"] not in _ADULTS:
+                return result(False)
+            if self._child_memory_consents is None:
+                raise PermissionError("child memory consent verifier unavailable")
+            try:
+                receipt = await self._child_memory_consents.require_current_in_uow(
+                    uow, metadata.subject_id, ConsentPurpose.CHILD_DURABLE_MEMORY, now
+                )
+            except ConsentDenied as error:
+                if str(error) in {
+                    "current_consent_required",
+                    "current_primary_guardian_consent_required",
+                }:
+                    return result(False)
+                raise
+            if type(receipt) is not ConsentReceipt:
+                raise TypeError("child memory consent verifier returned invalid receipt")
+            receipt_id = receipt.id
+            if (
+                receipt_id != authority.child_consent_receipt_id
+                or receipt.household_id != metadata.household_id
+                or receipt.subject_id != metadata.subject_id
+                or receipt.guardian_id != authority.guardian_id
+                or receipt.actor_id != authority.guardian_id
+                or receipt.guardian_generation != authority.guardian_generation
+            ):
+                return result(False)
+        if metadata.kind is MemoryKind.POLICY:
+            owner = await uow.run_sync(
+                lambda tx: current_memory_owner_generation(
+                    tx, context.household_id, context.actor_subject_id
+                )
+            )
+            return result(owner is not None)
+        same_subject = context.actor_subject_id == metadata.subject_id
+        if actor_class in _CHILDREN and not same_subject:
+            return result(False)
+        if is_child:
+            if metadata.audience is MemoryAudience.GUARDIAN_CHILD:
+                return result(
+                    same_subject or str(context.actor_subject_id) == target["guardian_id"]
+                )
+            return result(metadata.audience is MemoryAudience.HOUSEHOLD_ALL)
+        if metadata.audience is MemoryAudience.SUBJECT_PRIVATE:
+            return result(same_subject)
+        return result(
+            actor_class in _ADULTS
+            and metadata.audience in {MemoryAudience.HOUSEHOLD_ADULTS, MemoryAudience.HOUSEHOLD_ALL}
+        )
+
+    async def read_authorized_body_in_uow(
+        self,
+        uow: IdentityUnitOfWork,
+        authorization: MemoryProjectionAuthorization,
+        *,
+        now: datetime,
+    ) -> MemoryRecord | None:
+        if type(authorization) is not MemoryProjectionAuthorization:
+            raise TypeError("memory body requires exact authorization snapshot")
+        current = await self.authorize_metadata_in_uow(
+            uow,
+            authorization.metadata,
+            authorization.context,
+            purpose=authorization.purpose,
+            now=now,
+        )
+        if not current.may_read_body:
+            return None
+        metadata = current.metadata
+
+        def body_in_tx(tx: UnitOfWorkProtocol) -> str | None:
+            row = (
+                tx.exec_driver_sql(
+                    "SELECT content_json FROM memory_records WHERE memory_id=? AND version=? "
+                    "AND household_id=? AND subject_id=? AND kind=? AND audience=? AND "
+                    "sensitivity=? "
+                    "AND valid_until IS ? AND updated_at=? AND created_at=? "
+                    "AND approved_proposal_id=? AND json(source_receipt_ids_json)=? "
+                    "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?)",
+                    (
+                        str(metadata.memory_id),
+                        metadata.version,
+                        str(metadata.household_id),
+                        str(metadata.subject_id),
+                        metadata.kind.value,
+                        metadata.audience.value,
+                        metadata.sensitivity.value,
+                        None if metadata.valid_until is None else utc_storage(metadata.valid_until),
+                        utc_storage(metadata.updated_at),
+                        utc_storage(metadata.created_at),
+                        str(metadata.approved_proposal_id),
+                        json.dumps(
+                            [str(value) for value in metadata.source_receipt_ids],
+                            separators=(",", ":"),
+                        ),
+                        utc_storage(now),
+                    ),
+                )
+                .mappings()
+                .first()
+            )
+            if row is None:
+                return None
+            value = row["content_json"]
+            if type(value) is not str:
+                raise ValueError("memory body corrupt")
+            return value
+
+        body = await uow.run_sync(body_in_tx)
+        if body is None:
+            return None
+        content = _memory_content_from_json(body)
+        if content.kind != metadata.kind.value:
+            raise ValueError("memory body kind corrupt")
+        if metadata.child_authority is not None:
+            assert self._child_authority_commitments is not None
+            authority = self._child_authority_commitments.require_record(metadata.child_authority)
+            self._child_authority_commitments.require_final_claim(content, authority)
+        return MemoryRecord(
+            memory_id=metadata.memory_id,
+            household_id=metadata.household_id,
+            subject_id=metadata.subject_id,
+            version=metadata.version,
+            content=content,
+            audience=metadata.audience,
+            sensitivity=metadata.sensitivity,
+            valid_until=metadata.valid_until,
+        )
+
+    async def revalidate_profile_export_records_in_uow(
+        self,
+        uow: IdentityUnitOfWork,
+        fingerprints: tuple[MemoryReadMetadata, ...],
+        context: MemoryReadContext,
+        *,
+        revalidate_profile: Callable[[UnitOfWorkProtocol], None],
+        now: datetime,
+    ) -> tuple[tuple[UUID, int], ...]:
+        if type(fingerprints) is not tuple or len(fingerprints) > 64:
+            raise TypeError("memory profile export requires bounded metadata")
+        await uow.run_sync(revalidate_profile)
+        keys = []
+        for metadata in fingerprints:
+            authorization = await self.authorize_metadata_in_uow(
+                uow, metadata, context, purpose="profile_export", now=now
+            )
+            if authorization.may_read_body:
+                keys.append((metadata.memory_id, metadata.version))
+        return tuple(keys)
+
+    async def _project_candidates(
+        self,
+        candidates: tuple[MemoryReadMetadata, ...],
+        context: MemoryReadContext,
+        purpose: MemoryProjectionPurpose,
+        limit: int,
+    ) -> tuple[tuple[MemoryRecord, MemoryReadMetadata], ...]:
+        projected: list[tuple[MemoryRecord, MemoryReadMetadata]] = []
+        for metadata in candidates:
+            async with self._uow_factory() as raw_uow:
+                uow = cast(IdentityUnitOfWork, raw_uow)
+                authorization = await self.authorize_metadata_in_uow(
+                    uow, metadata, context, purpose=purpose, now=self._clock.now()
+                )
+                await raw_uow.rollback()
+            if not authorization.may_read_body:
+                continue
+            async with self._uow_factory() as raw_uow:
+                record = await self.read_authorized_body_in_uow(
+                    cast(IdentityUnitOfWork, raw_uow), authorization, now=self._clock.now()
+                )
+                await raw_uow.rollback()
+            if record is not None:
+                projected.append((record, authorization.metadata))
+                if len(projected) == limit:
+                    break
+        async with self._uow_factory() as raw_uow:
+            allowed = []
+            for record, metadata in projected:
+                authorization = await self.authorize_metadata_in_uow(
+                    cast(IdentityUnitOfWork, raw_uow),
+                    metadata,
+                    context,
+                    purpose=purpose,
+                    now=self._clock.now(),
+                )
+                if authorization.may_read_body:
+                    allowed.append((record, metadata))
+            await raw_uow.rollback()
+        return tuple(allowed)
+
+    async def query(
+        self, query: MemoryQuery, context: MemoryReadContext
+    ) -> tuple[MemoryRecord, ...]:
+        if type(query) is not MemoryQuery or type(context) is not MemoryReadContext:
+            raise TypeError("memory query service requires exact contract values")
+        MemoryQuery.model_validate(query.model_dump(mode="python"), strict=True)
+        if query.household_id != context.household_id:
+            raise PermissionError("memory query authorization denied")
+        sensitivities = _sensitivity_values_up_to(query.maximum_sensitivity)
+
+        def candidates(tx: UnitOfWorkProtocol) -> tuple[str, ...]:
+            rows = tx.exec_driver_sql(
+                "SELECT memory_id FROM memory_records WHERE household_id=? AND subject_id=? "
+                f"AND kind IN ({','.join('?' for _ in query.kinds)}) "
+                f"AND sensitivity IN ({','.join('?' for _ in sensitivities)}) "
+                "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?) "
+                "ORDER BY updated_at DESC,memory_id DESC",
+                (
+                    str(query.household_id),
+                    str(query.subject_id),
+                    *(kind.value for kind in query.kinds),
+                    *sensitivities,
+                    utc_storage(self._clock.now()),
+                ),
+            ).fetchall()
+            snapshots = tuple(_metadata_json(tx, UUID(row[0])) for row in rows)
+            return tuple(value for value in snapshots if value is not None)
+
+        async with self._uow_factory() as uow:
+            snapshots = await uow.run_sync(candidates)
+            await uow.rollback()
+        return tuple(
+            record
+            for record, _ in await self._project_candidates(
+                tuple(_metadata_from_json(value) for value in snapshots),
+                context,
+                "recall",
+                query.limit,
+            )
+        )
+
+    async def profile_export_projection(
+        self,
+        *,
+        household_id: UUID,
+        subject_id: UUID,
+        actor_subject_id: UUID,
+        limit: int = 64,
+    ) -> tuple[tuple[MemoryRecord, MemoryReadMetadata], ...]:
+        if any(type(value) is not UUID for value in (household_id, subject_id, actor_subject_id)):
+            raise TypeError("memory profile export requires exact UUID values")
+        if type(limit) is not int or not 1 <= limit <= 64:
+            raise ValueError("memory profile export limit invalid")
+
+        def candidates(tx: UnitOfWorkProtocol) -> tuple[str, ...]:
+            snapshots = tuple(
+                _metadata_json(tx, UUID(row[0]))
+                for row in tx.exec_driver_sql(
+                    "SELECT memory_id FROM memory_records WHERE household_id=? AND subject_id=? "
+                    "AND deleted_at IS NULL AND (valid_until IS NULL OR valid_until>?) "
+                    "ORDER BY updated_at DESC,memory_id DESC LIMIT ?",
+                    (str(household_id), str(subject_id), utc_storage(self._clock.now()), limit),
+                ).fetchall()
+            )
+            return tuple(value for value in snapshots if value is not None)
+
+        async with self._uow_factory() as uow:
+            snapshots = await uow.run_sync(candidates)
+            await uow.rollback()
+        return await self._project_candidates(
+            tuple(_metadata_from_json(value) for value in snapshots),
+            MemoryReadContext(household_id=household_id, actor_subject_id=actor_subject_id),
+            "profile_export",
+            limit,
+        )
+
+    async def query_for_profile_export(
+        self,
+        *,
+        household_id: UUID,
+        subject_id: UUID,
+        actor_subject_id: UUID,
+        limit: int = 64,
+    ) -> tuple[MemoryRecord, ...]:
+        return tuple(
+            record
+            for record, _ in await self.profile_export_projection(
+                household_id=household_id,
+                subject_id=subject_id,
+                actor_subject_id=actor_subject_id,
+                limit=limit,
+            )
+        )
+
+    async def project_exact(
+        self,
+        *,
+        household_id: UUID,
+        subject_id: UUID,
+        memory_id: UUID,
+        expected_version: int,
+        context: MemoryReadContext,
+    ) -> MemoryRecord:
+        async with self._uow_factory() as raw_uow:
+            uow = cast(IdentityUnitOfWork, raw_uow)
+            metadata = await self.load_metadata_in_uow(uow, memory_id)
+            if metadata is None or (
+                metadata.household_id,
+                metadata.subject_id,
+                metadata.version,
+            ) != (household_id, subject_id, expected_version):
+                raise PermissionError("memory_export_scope_mismatch")
+            authorization = await self.authorize_metadata_in_uow(
+                uow, metadata, context, purpose="single_export", now=self._clock.now()
+            )
+            await raw_uow.rollback()
+        if not authorization.may_read_body:
+            raise PermissionError("memory_export_not_authorized")
+        async with self._uow_factory() as raw_uow:
+            record = await self.read_authorized_body_in_uow(
+                cast(IdentityUnitOfWork, raw_uow), authorization, now=self._clock.now()
+            )
+            await raw_uow.rollback()
+        if record is None:
+            raise PermissionError("memory_export_not_authorized")
+        async with self._uow_factory() as raw_uow:
+            final = await self.authorize_metadata_in_uow(
+                cast(IdentityUnitOfWork, raw_uow),
+                authorization.metadata,
+                context,
+                purpose="single_export",
+                now=self._clock.now(),
+            )
+            await raw_uow.rollback()
+        if not final.may_read_body:
+            raise PermissionError("memory_export_not_authorized")
+        return record

## apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
index 0b2e29c..8777f93 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
@@ -25,20 +25,21 @@ from pydantic import ValidationError
 from sqlalchemy import Engine
 from sqlalchemy.exc import IntegrityError as SqlAlchemyIntegrityError
 from sqlalchemy.exc import OperationalError as SqlAlchemyOperationalError
 from tuntun_contracts.actions import ActionReceipt
 from tuntun_contracts.memory import MemoryReadContext, MemoryRecord
 from tuntun_contracts.policy import AuthContext
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.connection import _registry_snapshot, open_sqlcipher
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
+from tuntun_core.adapters.sqlcipher.memory_projection import current_memory_owner_generation
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.config.secure_paths import ensure_private_directory
 from tuntun_core.domain.profile import Profile
 from tuntun_core.services.data_lifecycle.backup import (
     BackupCreateCommand,
     BackupIntegrityState,
     BackupLifecycleState,
     BackupRestoreReceipt,
     FailedBackupCreation,
     ManagedBackup,
@@ -55,21 +56,21 @@ from tuntun_core.services.data_lifecycle.deletion import (
     ManagedBackupReconciliationPending,
     PostDeletionBackup,
     ProfileDeletionCommand,
     ProfileDeletionJob,
     post_deletion_backup_id,
 )
 from tuntun_core.services.data_lifecycle.export import (
     ACTION_RESULT_MAX_PAYLOAD_BYTES,
     ActionResult,
     ActionResultMetadata,
-    MemoryExportAuthorization,
+    MemoryExportCommand,
     _receipt_matches_result,
     _sanitize_result_filename,
 )
 from tuntun_core.services.identity.subject_revocation import SubjectAuthorityRevocationCascade
 from tuntun_core.services.search.route_authorization import (
     release_and_delete_proven_unsent_search_routes_in_transaction,
 )
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
 from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol
@@ -268,48 +269,22 @@ def _profile_export_summary(*, available: bool, count: int) -> Mapping[str, obje
 
 
 def _require_profile_export_current_owner_authority(
     tx: UnitOfWorkProtocol,
     *,
     household_id: UUID,
     actor_id: UUID,
 ) -> int:
     if not _table_exists(tx, "current_owner_authority"):
         raise PermissionError("profile_export_not_authorized")
-    row = _row_to_dict(
-        tx.exec_driver_sql(
-            "SELECT owner.owner_generation,subject.authority_generation,"
-            "subject.active,subject.revoked_at,subject.profile_class "
-            "FROM current_owner_authority AS owner "
-            "JOIN subjects AS subject ON subject.id=owner.subject_id "
-            "AND subject.household_id=owner.household_id "
-            "WHERE owner.household_id=? AND owner.subject_id=?",
-            (str(household_id), str(actor_id)),
-        ).fetchone()
-    )
-    if row is None:
-        raise PermissionError("profile_export_not_authorized")
-    owner_generation = _int_field(row["owner_generation"], "profile owner authority row corrupt")
-    authority_generation = _int_field(
-        row["authority_generation"], "profile owner authority row corrupt"
-    )
-    if (
-        _text_field(
-            row["profile_class"],
-            "profile owner authority row corrupt",
-            maximum=16,
-        )
-        != "owner"
-        or _int_field(row["active"], "profile owner authority row corrupt") != 1
-        or row["revoked_at"] is not None
-        or owner_generation != authority_generation
-    ):
+    owner_generation = current_memory_owner_generation(tx, household_id, actor_id)
+    if owner_generation is None:
         raise PermissionError("profile_export_not_authorized")
     return owner_generation
 
 
 def _profile_export_unique_rows(
     rows: tuple[Mapping[str, object], ...],
     *,
     identity_field: str,
     duplicate_reason: str,
 ) -> tuple[Mapping[str, object], ...]:
@@ -2592,74 +2567,57 @@ class SqlProfileExportSource:
         encrypted_persona_traits = snapshot["encrypted_persona_traits"]
         if encrypted_persona_traits is not None:
             persona_traits = self._profile_crypto.open_traits(
                 household_id,
                 profile_id,
                 expected_version,
                 cast(bytes, encrypted_persona_traits),
             ).model_dump(mode="json")
         memory_records: tuple[Mapping[str, object], ...] = ()
         redacted_record_count = 0
-        await revalidate_current_profile_export_authority()
-        try:
-            authorized_records = await self._memory_queries.query_for_profile_export(
-                household_id=household_id,
-                subject_id=profile_id,
-                actor_subject_id=auth.subject_id,
-                limit=64,
-            )
-        except PermissionError as exc:
-            if str(exc) != "child durable memory consent required":
-                raise
-            authorized_records = ()
-        authorized_by_snapshot: dict[
-            tuple[str, int, str, str, str, str | None],
-            MemoryRecord,
-        ] = {}
-        for record in authorized_records:
+        projected = await self._memory_queries.profile_export_projection(
+            household_id=household_id,
+            subject_id=profile_id,
+            actor_subject_id=actor_id,
+            limit=64,
+        )
+        authorized_by_snapshot = {}
+        for record, metadata in projected:
             key = _profile_export_memory_record_key(record)
             if key in authorized_by_snapshot:
                 raise PermissionError("profile_export_memory_projection_corrupt")
-            authorized_by_snapshot[key] = record
-        visible_records: list[MemoryRecord] = []
+            authorized_by_snapshot[key] = (record, metadata)
+        selected = []
         for row in cast(tuple[Mapping[str, object], ...], snapshot["memory_metadata"]):
             candidate = authorized_by_snapshot.get(_profile_export_memory_snapshot_key(row))
             if candidate is None:
                 redacted_record_count += 1
-                continue
-            try:
-                may_emit_body = await self._memory_queries.authorize_record_body(
-                    candidate,
-                    MemoryReadContext(
-                        household_id=household_id,
-                        actor_subject_id=actor_id,
-                    ),
-                )
-            except PermissionError as exc:
-                if str(exc) != "child durable memory consent required":
-                    raise
-                may_emit_body = False
-            if not may_emit_body:
-                redacted_record_count += 1
-                continue
-            visible_records.append(candidate)
-
-        await revalidate_current_profile_export_authority()
-        final_visible_records = await self._memory_queries.authorize_profile_export_records(
-            tuple(visible_records),
-            MemoryReadContext(household_id=household_id, actor_subject_id=actor_id),
-            revalidate_profile=revalidate_in_tx,
-        )
-        redacted_record_count += len(visible_records) - len(final_visible_records)
-        memory_records = tuple(
-            _profile_export_memory_record(record) for record in final_visible_records
-        )
+            else:
+                selected.append(candidate)
+        # One fresh final batch checks the original profile authority and every
+        # exact metadata fingerprint; no body is an authorization input.
+        async with self._uow_factory() as uow:
+            final_keys = await self._memory_queries.revalidate_profile_export_records_in_uow(
+                cast(IdentityUnitOfWork, uow),
+                tuple(metadata for _, metadata in selected),
+                MemoryReadContext(household_id=household_id, actor_subject_id=actor_id),
+                revalidate_profile=revalidate_in_tx,
+                now=self._clock.now(),
+            )
+            final_visible_records = tuple(
+                record for record, _ in selected if (record.memory_id, record.version) in final_keys
+            )
+            redacted_record_count += len(selected) - len(final_visible_records)
+            memory_records = tuple(
+                _profile_export_memory_record(record) for record in final_visible_records
+            )
+            await uow.rollback()
 
         return {
             "schema_version": "tuntun.profile-export.v1",
             "exported_at": exported_at_text,
             "profile": {
                 "account_state": {
                     "active": True,
                     "active_session_count": snapshot["active_session_count"],
                     "admin_sessions": snapshot["admin_sessions"],
                     "audit_summary": _profile_export_summary(available=False, count=0),
@@ -2712,68 +2670,56 @@ class SqlProfileExportSource:
             "memories": {
                 "embedding_summary": _profile_export_summary(available=False, count=0),
                 "records": memory_records,
                 "proposals": snapshot["memory_proposals"],
                 "redacted_record_count": redacted_record_count,
                 "revision_summary": _profile_export_summary(available=False, count=0),
             },
         }
 
 
-class SqlMemoryExportProjectionPolicy:
+class SqlMemoryExportProjector:
     def __init__(self, memory_queries: LocalMemoryQueryService) -> None:
         if type(memory_queries) is not LocalMemoryQueryService:
-            raise TypeError("memory export projection requires canonical memory query service")
+            raise TypeError("memory export requires canonical query service")
         self._memory_queries = memory_queries
 
-    async def authorize_encrypted_metadata(
+    async def project_exact(
         self,
-        encrypted: object,
+        command: MemoryExportCommand,
         auth: AuthContext,
-    ) -> MemoryExportAuthorization:
-        if type(auth) is not AuthContext:
-            raise TypeError("memory export auth must be exact")
-        if type(encrypted) is not MemoryRecord or auth.subject_id is None:
-            return MemoryExportAuthorization(may_decrypt_body=False)
+    ) -> MemoryRecord:
+        if type(command) is not MemoryExportCommand or type(auth) is not AuthContext:
+            raise TypeError("memory export requires exact command and auth")
         binding = auth.binding
         if (
-            binding.action_name != "memory.export"
-            or binding.household_id != encrypted.household_id
-            or binding.resource_id != encrypted.memory_id
+            command.binding != binding
+            or auth.subject_id is None
+            or binding.subject_id != auth.subject_id
+            or binding.action_name != "memory.export"
+            or binding.household_id != command.household_id
+            or binding.resource_id != command.memory_id
+            or binding.resource_type != "memory"
+            or binding.proposal_id != command.proposal_id
+            or binding.idempotency_key != command.idempotency_key
         ):
-            return MemoryExportAuthorization(may_decrypt_body=False)
-        may_decrypt = await self._memory_queries.authorize_record_body(
-            encrypted,
-            MemoryReadContext(
-                household_id=encrypted.household_id,
+            raise PermissionError("memory_export_scope_mismatch")
+        return await self._memory_queries.project_exact(
+            household_id=command.household_id,
+            subject_id=command.subject_id,
+            memory_id=command.memory_id,
+            expected_version=command.expected_version,
+            context=MemoryReadContext(
+                household_id=command.household_id,
                 actor_subject_id=auth.subject_id,
             ),
         )
-        return MemoryExportAuthorization(
-            may_decrypt_body=may_decrypt,
-        )
-
-
-class SqlMemoryBodyDecryptor:
-    async def decrypt_exact(
-        self,
-        encrypted: object,
-        memory_id: UUID,
-        expected_version: int,
-    ) -> object:
-        if (
-            type(encrypted) is not MemoryRecord
-            or encrypted.memory_id != memory_id
-            or encrypted.version != expected_version
-        ):
-            raise PermissionError("memory_export_scope_mismatch")
-        return encrypted.content
 
 
 class SqlProfileSessionRevocations:
     def __init__(self, uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort) -> None:
         self._uow_factory = uow_factory
         self._clock = clock
 
     async def revoke_subject(self, profile_id: UUID) -> None:
         if type(profile_id) is not UUID:
             raise TypeError("profile session revocation requires exact profile id")
@@ -4291,19 +4237,18 @@ def _fsync_parent_directory(path: Path) -> None:
         os.close(parent_fd)
 
 
 __all__ = [
     "SqlBackupRecipientRepository",
     "SqlBackupRestoreSwitcher",
     "SqlCipherBackupContentIndexer",
     "SqlDatabaseMaintenance",
     "SqlManagedBackupCatalog",
     "SqlActionResultRepository",
-    "SqlMemoryBodyDecryptor",
-    "SqlMemoryExportProjectionPolicy",
+    "SqlMemoryExportProjector",
     "SqlOneTimeActionResultStore",
     "SqlProfileDataDestroyer",
     "SqlProfileDeletionJobRepository",
     "SqlProfileExportSource",
     "SqlProfileSessionRevocations",
     "action_result_repository_facades",
 ]

## apps/core/src/tuntun_core/services/data_lifecycle/export.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/data_lifecycle/export.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/data_lifecycle/export.py
index d2d3fb6..89cda64 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/data_lifecycle/export.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/data_lifecycle/export.py
@@ -21,21 +21,21 @@ from tuntun_contracts.actions import (
     MemoryActionDraft,
     ProfileActionDraft,
     ValidatedActionProposal,
 )
 from tuntun_contracts.base import (
     JCS_MAX_SAFE_INTEGER,
     ContractModel,
     ContractParseError,
     canonical_mapping_bytes,
 )
-from tuntun_contracts.memory import MemoryContent
+from tuntun_contracts.memory import MemoryContent, MemoryRecord
 from tuntun_contracts.policy import AuthContext
 from tuntun_core.services.actions.claims import ActionExecutionClaim
 from tuntun_core.services.actions.completion import ExternalActionCompletion
 from tuntun_core.services.actions.parameter_binding import (
     ActionBindingVerifier,
     ActionParameterBindingVerifier,
 )
 from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort
 
 from .backup_format import (
@@ -295,25 +295,20 @@ class ProfileExportCommand:
     idempotency_key: UUID
     profile_id: UUID
     expected_version: int
     binding: ActionBinding
 
     def __post_init__(self) -> None:
         if self.expected_version < 1:
             raise ValueError("profile export expected version must be positive")
 
 
-@dataclass(frozen=True, slots=True)
-class MemoryExportAuthorization:
-    may_decrypt_body: bool
-
-
 class PrivacyAuthorityPort(Protocol):
     def require_open(self) -> None: ...
 
 
 @dataclass(frozen=True, slots=True)
 class ActionResultMetadata:
     """Payload-free routing metadata; never an authorization credential."""
 
     proposal_id: UUID
     household_id: UUID
@@ -675,46 +670,26 @@ class OneTimeActionResultStore:
                 and self._proposal_tombstones.get(tombstone.proposal_id) is tombstone
             ):
                 self._proposal_tombstones.pop(tombstone.proposal_id, None)
             self._entries_by_token.pop(token, None)
 
 
 class ClockPort(Protocol):
     def now(self) -> datetime: ...
 
 
-class MemoryExportRepositoryPort(Protocol):
-    async def get_exact_scoped(
+class MemoryExportProjectorPort(Protocol):
+    async def project_exact(
         self,
-        *,
-        household_id: UUID,
-        subject_id: UUID,
-        memory_id: UUID,
-        expected_version: int,
-    ) -> object: ...
-
-
-class MemoryProjectionPolicyPort(Protocol):
-    async def authorize_encrypted_metadata(
-        self,
-        encrypted: object,
+        command: MemoryExportCommand,
         auth: AuthContext,
-    ) -> MemoryExportAuthorization: ...
-
-
-class MemoryBodyDecryptorPort(Protocol):
-    async def decrypt_exact(
-        self,
-        encrypted: object,
-        memory_id: UUID,
-        expected_version: int,
-    ) -> object: ...
+    ) -> MemoryRecord: ...
 
 
 def _authorized_result_subject(auth: AuthContext) -> UUID:
     subject_id = auth.subject_id
     if type(subject_id) is not UUID:
         raise PermissionError("action_result_actor_required")
     return subject_id
 
 
 class ProfileExportSourcePort(Protocol):
@@ -1074,77 +1049,65 @@ class LifecycleActionCommandMapper:
                     profile_id=command.profile_id,
                     expected_version=command.expected_version,
                 ),
             )
 
 
 class MemoryExportService:
     def __init__(
         self,
         *,
-        memories: MemoryExportRepositoryPort,
-        projection_policy: MemoryProjectionPolicyPort,
-        decryptor: MemoryBodyDecryptorPort,
+        projector: MemoryExportProjectorPort,
         binding_verifier: ActionBindingVerifier,
         parameter_verifier: ActionParameterBindingVerifier | None,
         clock: ClockPort,
     ) -> None:
-        self._memories = memories
-        self._projection_policy = projection_policy
-        self._decryptor = decryptor
+        self._projector = projector
         self._binding_verifier = binding_verifier
         self._parameter_verifier = parameter_verifier
         self._clock = clock
 
     async def create_one(
         self,
         command: MemoryExportCommand,
         auth: AuthContext,
         *,
         receipt_id: UUID | None = None,
         receipt: ActionReceipt | None = None,
     ) -> ActionResult:
         self._require_authorized(command, auth)
         if receipt is not None:
             if type(receipt) is not ActionReceipt:
                 raise PermissionError("memory_export_receipt_mismatch")
             if receipt_id is not None and receipt_id != receipt.receipt_id:
                 raise PermissionError("memory_export_receipt_mismatch")
             receipt_id = receipt.receipt_id
         actor_id = _authorized_result_subject(auth)
-        encrypted = await self._memories.get_exact_scoped(
-            household_id=command.household_id,
-            subject_id=command.subject_id,
-            memory_id=command.memory_id,
-            expected_version=command.expected_version,
-        )
-        authorization = await self._projection_policy.authorize_encrypted_metadata(
-            encrypted,
-            auth,
-        )
+        record = await self._projector.project_exact(command, auth)
         if (
-            type(authorization) is not MemoryExportAuthorization
-            or not authorization.may_decrypt_body
+            type(record) is not MemoryRecord
+            or record.household_id != command.household_id
+            or record.subject_id != command.subject_id
+            or record.memory_id != command.memory_id
+            or record.version != command.expected_version
         ):
+            raise PermissionError("memory_export_scope_mismatch")
+        record = MemoryRecord.model_validate(record.model_dump(mode="python"), strict=True)
+        if record.valid_until is not None and record.valid_until <= self._clock.now():
             raise PermissionError("memory_export_not_authorized")
-        body = await self._decryptor.decrypt_exact(
-            encrypted,
-            command.memory_id,
-            command.expected_version,
-        )
         return ActionResult(
             proposal_id=command.proposal_id,
             idempotency_key=command.idempotency_key,
             subject_id=actor_id,
             media_type="application/json",
             cache_control="no-store",
-            document=_immutable_json_object(_one_memory_document(encrypted, body)),
+            document=_immutable_json_object(_one_memory_document(record, record.content)),
             expires_at=_result_expires_at(self._clock, receipt),
             grant_id=auth.grant_id,
             receipt_id=receipt_id,
             receipt=receipt,
             memory_id=command.memory_id,
             memory_version=command.expected_version,
             profile_id=command.subject_id,
             filename="memory-export.json",
         )
 
@@ -2371,21 +2334,21 @@ def _safe_result_extension(filename: str) -> str:
     if extension.isascii() and extension.isalnum() and 1 <= len(extension) <= 12:
         return f".{extension}"
     return ".json"
 
 
 __all__ = [
     "ActionResult",
     "ACTION_RESULT_MAX_PAYLOAD_BYTES",
     "LifecycleActionCommandMapper",
     "LifecycleExternalActionProvider",
-    "MemoryExportAuthorization",
+    "MemoryExportProjectorPort",
     "MemoryExportCommand",
     "MemoryExportService",
     "OneTimeActionResultStore",
     "ProfileExportArtifact",
     "ProfileExportArchiveVerifierPort",
     "ProfileExportArchiveWriterPort",
     "ProfileExportBackupKeyProviderPort",
     "ProfileExportCommand",
     "ProfileExportRecipientRepositoryPort",
     "ProfileExportService",

## apps/core/src/tuntun_core/services/data_lifecycle/__init__.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/data_lifecycle/__init__.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/data_lifecycle/__init__.py
index 6c74de7..0e5a90a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/data_lifecycle/__init__.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/data_lifecycle/__init__.py
@@ -5,38 +5,38 @@ from .deletion import (
     ManagedBackupReconciliationPending,
     ProfileDeletionCommand,
     ProfileDeletionJob,
     ProfileDeletionOutcome,
     ProfileDeletionService,
 )
 from .export import (
     ActionResult,
     LifecycleActionCommandMapper,
     LifecycleExternalActionProvider,
-    MemoryExportAuthorization,
     MemoryExportCommand,
+    MemoryExportProjectorPort,
     MemoryExportService,
     OneTimeActionResultStore,
     ProfileExportCommand,
     ProfileExportService,
 )
 from .recovery import DataLifecycleStartupReconciler, StartupReconciliationResult
 from .retention import RetentionCandidate, RetentionPlan, RetentionPlanner
 
 __all__ = [
     "ActionResult",
     "DataLifecycleStartupReconciler",
     "LifecycleActionCommandMapper",
     "LifecycleExternalActionProvider",
     "ManagedBackupCatalog",
     "ManagedBackupReconciliationPending",
-    "MemoryExportAuthorization",
+    "MemoryExportProjectorPort",
     "MemoryExportCommand",
     "MemoryExportService",
     "OneTimeActionResultStore",
     "ProfileDeletionCommand",
     "ProfileDeletionJob",
     "ProfileDeletionOutcome",
     "ProfileDeletionService",
     "ProfileExportCommand",
     "ProfileExportService",
     "RetentionCandidate",

## tests/integration/memory/test_child_memory_projection.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/memory/test_child_memory_projection.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_projection.py
index e69de29..ba9f962 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/memory/test_child_memory_projection.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_projection.py
@@ -0,0 +1,556 @@
+from __future__ import annotations
+
+from contextlib import contextmanager
+from dataclasses import replace
+from datetime import timedelta
+from uuid import uuid4
+
+import pytest
+from sqlalchemy import event
+from tuntun_contracts.base import Sensitivity
+from tuntun_contracts.memory import MemoryAudience, MemoryKind, MemoryQuery, MemoryReadContext
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.memory.test_child_memory_decisions import (
+    _contents,
+    _make_current_owner,
+    _prepare,
+)
+from tests.integration.memory.test_child_memory_proposal_authority import (
+    _actual_mapped_draft,
+    _actual_provider_output,
+    _alter_draft,
+    _Harness,
+    _replace_consent_through_real_service,
+    child_runtime,
+)
+
+__all__ = ["child_runtime"]
+
+
+@contextmanager
+def _statements(harness):
+    statements = []
+
+    def observe(_connection, _cursor, statement, _parameters, _context, _executemany):
+        normalized = " ".join(statement.lower().split())
+        if normalized.startswith("select"):
+            statements.append(normalized)
+
+    event.listen(harness.engine, "before_cursor_execute", observe)
+    try:
+        yield statements
+    finally:
+        event.remove(harness.engine, "before_cursor_execute", observe)
+
+
+async def _approve(harness, *, kind="preference", audience=MemoryAudience.GUARDIAN_CHILD):
+    output, output_context = await _actual_provider_output(harness)
+    draft, context = await _actual_mapped_draft(harness, output, output_context)
+    draft = _alter_draft(draft, content=_contents(harness)[kind], audience=audience)
+    staged, grant, memory_id, _ = await _prepare(harness, proposal=draft, context=context)
+    await harness.runtime.action_mutations.execute(staged.proposal_id, grant)
+    return memory_id
+
+
+async def _authorization(harness, memory_id, actor_id=None):
+    queries = harness.runtime.memory_queries
+    async with harness.factory() as uow:
+        metadata = await queries.load_metadata_in_uow(uow, memory_id)
+        assert metadata is not None
+        auth = await queries.authorize_metadata_in_uow(
+            uow,
+            metadata,
+            MemoryReadContext(
+                household_id=harness.household_id,
+                actor_subject_id=actor_id or harness.guardian_id,
+            ),
+            purpose="recall",
+            now=harness.clock.now(),
+        )
+        await uow.rollback()
+    return auth
+
+
+def _add_actor(harness, profile_class):
+    actor_id = uuid4()
+    with harness.engine.begin() as db:
+        db.exec_driver_sql(
+            "INSERT INTO subjects (id,household_id,guardian_id,guardian_generation,profile_class,"
+            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+            "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
+            "updated_at,revoked_at) SELECT ?,household_id,guardian_id,guardian_generation,?,"
+            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+            "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
+            "updated_at,revoked_at FROM subjects WHERE id=?",
+            (
+                str(actor_id),
+                profile_class,
+                str(harness.child_id if profile_class in {"k2", "n1"} else harness.guardian_id),
+            ),
+        )
+    return actor_id
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "kind", ("episodic", "semantic", "preference", "procedural", "relational", "policy")
+)
+@pytest.mark.parametrize("audience", (MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL))
+async def test_real_writer_all_durable_kinds_verify_metadata_before_exact_body(
+    child_runtime, kind, audience
+):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime, kind=kind, audience=audience)
+    with _statements(child_runtime) as statements:
+        auth = await _authorization(child_runtime, memory_id)
+        assert auth.may_read_body
+        async with child_runtime.factory() as uow:
+            record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                uow,
+                auth,
+                now=child_runtime.clock.now(),
+            )
+            await uow.rollback()
+    assert record is not None and record.memory_id == memory_id
+    assert record.content == _contents(child_runtime)[kind]
+    body = [i for i, value in enumerate(statements) if "content_json" in value]
+    assert body == [len(statements) - 1]
+    assert any("memory_record_child_authorities" in value for value in statements[: body[0]])
+    assert any("consent_receipts" in value for value in statements[: body[0]])
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("audience", (MemoryAudience.GUARDIAN_CHILD, MemoryAudience.HOUSEHOLD_ALL))
+@pytest.mark.parametrize("actor", ("guardian", "child", "adult", "owner", "guest", "other_child"))
+async def test_per_record_child_audience_matrix(child_runtime, audience, actor):
+    memory_id = await _approve(child_runtime, audience=audience)
+    actor_id = (
+        child_runtime.guardian_id
+        if actor == "guardian"
+        else child_runtime.child_id
+        if actor == "child"
+        else uuid4()
+        if actor == "guest"
+        else _add_actor(child_runtime, "k2" if actor == "other_child" else actor)
+    )
+    allowed = actor in {"guardian", "child"} or (
+        audience is MemoryAudience.HOUSEHOLD_ALL and actor in {"adult", "owner"}
+    )
+    with _statements(child_runtime) as statements:
+        auth = await _authorization(child_runtime, memory_id, actor_id)
+        # A fabricated True cannot turn an authorization snapshot into a capability.
+        async with child_runtime.factory() as uow:
+            record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                uow,
+                replace(auth, may_read_body=True),
+                now=child_runtime.clock.now(),
+            )
+            await uow.rollback()
+    assert auth.may_read_body is allowed
+    assert (record is not None) is allowed
+    assert sum("content_json" in value for value in statements) == int(allowed)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "change",
+    (
+        "new_receipt",
+        "revoke",
+        "regrant",
+        "guardian",
+        "child_generation",
+        "guardian_inactive",
+        "version",
+        "deletion",
+        "expiry",
+        "class_adult",
+        "class_transition",
+        "evidence_hmac",
+        "receipt_hmac",
+        "final_claim",
+    ),
+)
+async def test_committed_change_between_metadata_and_body_is_rechecked(child_runtime, change):
+    memory_id = await _approve(child_runtime)
+    authorization = await _authorization(child_runtime, memory_id)
+    assert authorization.may_read_body
+    if change == "new_receipt":
+        child_runtime.clock.current += timedelta(seconds=1)
+        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+    elif change in {"revoke", "regrant"}:
+        from tests.integration.memory.test_child_memory_consent_revocation import (
+            _grant_child_memory_consent,
+            _revoke_child_memory_consent,
+        )
+
+        child_runtime.clock.current += timedelta(seconds=1)
+        revoked = await _revoke_child_memory_consent(child_runtime)
+        if change == "regrant":
+            child_runtime.clock.current += timedelta(seconds=1)
+            await _grant_child_memory_consent(child_runtime, revoked.id)
+    else:
+        new_guardian = _add_actor(child_runtime, "adult") if change == "guardian" else None
+        with child_runtime.engine.begin() as db:
+            if change == "guardian":
+                db.exec_driver_sql(
+                    "UPDATE subjects SET guardian_id=?,guardian_generation=2 WHERE id=?",
+                    (str(new_guardian), str(child_runtime.child_id)),
+                )
+            elif change == "child_generation":
+                db.exec_driver_sql(
+                    "UPDATE subjects SET authority_generation=2 WHERE id=?",
+                    (str(child_runtime.child_id),),
+                )
+            elif change == "guardian_inactive":
+                db.exec_driver_sql(
+                    "UPDATE subjects SET active=0 WHERE id=?", (str(child_runtime.guardian_id),)
+                )
+            elif change == "version":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(memory_id),)
+                )
+            elif change == "deletion":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET "
+                    "deleted_at=?,deleted_by_subject_id=?,deleted_proposal_id=? WHERE memory_id=?",
+                    (
+                        utc_storage(child_runtime.clock.now()),
+                        str(child_runtime.guardian_id),
+                        str(uuid4()),
+                        str(memory_id),
+                    ),
+                )
+            elif change == "expiry":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
+                    (utc_storage(child_runtime.clock.now()), str(memory_id)),
+                )
+            elif change in {"class_adult", "class_transition"}:
+                target = (
+                    "adult"
+                    if change == "class_adult"
+                    else "n1"
+                    if authorization.metadata.child_authority.child_profile_class == "k2"
+                    else "k2"
+                )
+                if change == "class_adult":
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET "
+                        "profile_class=?,guardian_id=NULL,guardian_generation=0 WHERE id=?",
+                        (target, str(child_runtime.child_id)),
+                    )
+                else:
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET profile_class=? WHERE id=?",
+                        (target, str(child_runtime.child_id)),
+                    )
+            elif change == "evidence_hmac":
+                db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
+                db.exec_driver_sql(
+                    "UPDATE memory_record_child_authorities SET "
+                    "decision_policy_version='substitution' WHERE memory_id=?",
+                    (str(memory_id),),
+                )
+            elif change == "receipt_hmac":
+                db.exec_driver_sql(
+                    "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
+                    (b"x" * 32, str(child_runtime.current_consent_id)),
+                )
+            elif change == "final_claim":
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET "
+                    "content_json=replace(content_json,'short','altered') WHERE memory_id=?",
+                    (str(memory_id),),
+                )
+    with _statements(child_runtime) as statements:
+        if change in {"receipt_hmac", "final_claim", "evidence_hmac"}:
+            from tuntun_core.services.identity.consent import ConsentDenied
+
+            with pytest.raises((PermissionError, ConsentDenied)):
+                async with child_runtime.factory() as uow:
+                    await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                        uow, authorization, now=child_runtime.clock.now()
+                    )
+        else:
+            async with child_runtime.factory() as uow:
+                record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                    uow, authorization, now=child_runtime.clock.now()
+                )
+                await uow.rollback()
+            assert (record is not None) is (change == "class_transition")
+    assert sum("content_json" in value for value in statements) == int(
+        change in {"class_transition", "final_claim"}
+    )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("change", ("owner_lost", "consent_changed", "legacy"))
+async def test_child_policy_requires_current_owner_and_current_child_authority(
+    child_runtime, change
+):
+    _make_current_owner(child_runtime)
+    memory_id = await _approve(child_runtime, kind="policy")
+    if change == "consent_changed":
+        child_runtime.clock.current += timedelta(seconds=1)
+        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+    else:
+        with child_runtime.engine.begin() as db:
+            if change == "owner_lost":
+                db.exec_driver_sql(
+                    "DELETE FROM current_owner_authority WHERE household_id=?",
+                    (str(child_runtime.household_id),),
+                )
+            else:
+                db.exec_driver_sql(
+                    "DELETE FROM memory_record_child_authorities WHERE memory_id=?",
+                    (str(memory_id),),
+                )
+    with _statements(child_runtime) as statements:
+        auth = await _authorization(child_runtime, memory_id)
+        assert not auth.may_read_body
+    assert not any("content_json" in value for value in statements)
+
+
+@pytest.mark.asyncio
+async def test_recall_final_batch_excludes_earlier_body_changed_during_later_await(
+    child_runtime, monkeypatch
+):
+    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+    from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
+
+    first = await _approve(child_runtime)
+    second = await _approve(child_runtime)
+    seen = []
+    original = LocalMemoryQueryService.read_authorized_body_in_uow
+    original_rollback = AsyncUnitOfWork.rollback
+    pending = set()
+
+    async def after_body(self, uow, authorization, *, now):
+        record = await original(self, uow, authorization, now=now)
+        assert record is not None
+        seen.append(record.memory_id)
+        if len(seen) == 2:
+            pending.add(id(uow))
+        return record
+
+    async def after_body_transaction(self):
+        await original_rollback(self)
+        if id(self) in pending:
+            pending.remove(id(self))
+            with child_runtime.engine.begin() as db:
+                db.exec_driver_sql(
+                    "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(seen[0]),)
+                )
+
+    monkeypatch.setattr(LocalMemoryQueryService, "read_authorized_body_in_uow", after_body)
+    monkeypatch.setattr(AsyncUnitOfWork, "rollback", after_body_transaction)
+    records, body_selects = await _query_with_body_select_observer(child_runtime)
+    assert set(seen) == {first, second}
+    assert tuple(record.memory_id for record in records) == (seen[1],)
+    assert len(body_selects) == 2
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("corruption", ("partial", "child_safe", "sources", "key"))
+async def test_corrupt_record_evidence_raises_before_any_body(child_runtime, corruption):
+    import json
+
+    memory_id = await _approve(child_runtime, audience=MemoryAudience.HOUSEHOLD_ALL)
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql("DROP TRIGGER memory_record_child_authorities_no_update")
+        # Bypass only schema checks to exercise the strict reader against damaged storage.
+        db.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
+        if corruption == "partial":
+            db.exec_driver_sql(
+                "UPDATE memory_record_child_authorities SET final_claim_commitment_json='{}' "
+                "WHERE memory_id=?",
+                (str(memory_id),),
+            )
+        elif corruption == "child_safe":
+            db.exec_driver_sql(
+                "UPDATE memory_record_child_authorities "
+                "SET child_safe_audience_approval_grant_id=NULL "
+                "WHERE memory_id=?",
+                (str(memory_id),),
+            )
+        elif corruption == "sources":
+            db.exec_driver_sql(
+                "UPDATE memory_record_child_authorities SET source_receipt_ids_json=? "
+                "WHERE memory_id=?",
+                (json.dumps([str(uuid4())]), str(memory_id)),
+            )
+        else:
+            commitment = json.loads(
+                db.exec_driver_sql(
+                    "SELECT commitment_json FROM memory_record_child_authorities WHERE memory_id=?",
+                    (str(memory_id),),
+                ).scalar_one()
+            )
+            commitment["key_id"] = "substituted-key"
+            db.exec_driver_sql(
+                "UPDATE memory_record_child_authorities SET commitment_json=? WHERE memory_id=?",
+                (json.dumps(commitment), str(memory_id)),
+            )
+    with _statements(child_runtime) as statements, pytest.raises((PermissionError, ValueError)):
+        await _query_with_body_select_observer(child_runtime)
+    assert not any("content_json" in value for value in statements)
+
+
+@pytest.mark.asyncio
+async def test_original_consent_expiry_equality_denies_body(child_runtime):
+    memory_id = await _approve(child_runtime)
+    authorization = await _authorization(child_runtime, memory_id)
+    assert authorization.may_read_body
+    child_runtime.clock.current += timedelta(days=365)
+    with _statements(child_runtime) as statements:
+        async with child_runtime.factory() as uow:
+            record = await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                uow,
+                authorization,
+                now=child_runtime.clock.now(),
+            )
+            await uow.rollback()
+    assert record is None
+    assert not any("content_json" in value for value in statements)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("missing", ("consent", "commitments"))
+async def test_reader_requires_real_verifiers_for_signed_child_record(child_runtime, missing):
+    from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
+    from tuntun_core.services.memory.child_authority import MemoryChildAuthorityCommitments
+
+    memory_id = await _approve(child_runtime)
+    queries = LocalMemoryQueryService(
+        child_runtime.factory,
+        child_runtime.clock,
+        child_memory_consents=None if missing == "consent" else child_runtime.consents,
+        child_authority_commitments=None
+        if missing == "commitments"
+        else MemoryChildAuthorityCommitments(child_runtime.runtime.action_parameter_commitments),
+    )
+    with (
+        _statements(child_runtime) as statements,
+        pytest.raises(PermissionError, match="verifier unavailable"),
+    ):
+        await queries.project_exact(
+            household_id=child_runtime.household_id,
+            subject_id=child_runtime.child_id,
+            memory_id=memory_id,
+            expected_version=1,
+            context=MemoryReadContext(
+                household_id=child_runtime.household_id,
+                actor_subject_id=child_runtime.guardian_id,
+            ),
+        )
+    assert not any("content_json" in value for value in statements)
+
+
+@pytest.mark.asyncio
+async def test_real_replacement_uses_current_version_authority_and_preserves_history(child_runtime):
+    memory_id = await _approve(child_runtime)
+    prior = await _authorization(child_runtime, memory_id)
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    draft = _alter_draft(draft, operation="replace", target_memory_id=memory_id, expected_version=1)
+    staged, grant, result_id, _ = await _prepare(child_runtime, proposal=draft, context=context)
+    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
+    assert result_id == memory_id
+    with _statements(child_runtime) as statements:
+        async with child_runtime.factory() as uow:
+            assert (
+                await child_runtime.runtime.memory_queries.read_authorized_body_in_uow(
+                    uow,
+                    prior,
+                    now=child_runtime.clock.now(),
+                )
+                is None
+            )
+            await uow.rollback()
+    assert not any("content_json" in value for value in statements)
+    current, _ = await _query_with_body_select_observer(child_runtime)
+    assert len(current) == 1 and current[0].version == 2
+    with child_runtime.engine.connect() as db:
+        assert db.exec_driver_sql(
+            "SELECT memory_version FROM memory_record_child_authorities "
+            "WHERE memory_id=? ORDER BY memory_version",
+            (str(memory_id),),
+        ).fetchall() == [(1,), (2,)]
+
+
+async def _query_with_body_select_observer(
+    harness: _Harness,
+) -> tuple[tuple[object, ...], tuple[str, ...]]:
+    body_selects: list[str] = []
+
+    def observe(
+        _connection: object,
+        _cursor: object,
+        statement: str,
+        _parameters: object,
+        _context: object,
+        _executemany: bool,
+    ) -> None:
+        normalized = " ".join(statement.lower().split())
+        if normalized.startswith("select") and "content_json" in normalized:
+            body_selects.append(normalized)
+
+    event.listen(harness.engine, "before_cursor_execute", observe)
+    try:
+        records = await harness.runtime.memory_queries.query(
+            MemoryQuery(
+                household_id=harness.household_id,
+                subject_id=harness.child_id,
+                kinds=(MemoryKind.PREFERENCE,),
+                maximum_sensitivity=Sensitivity.RESTRICTED,
+                limit=6,
+            ),
+            MemoryReadContext(
+                household_id=harness.household_id,
+                actor_subject_id=harness.guardian_id,
+            ),
+        )
+    finally:
+        event.remove(harness.engine, "before_cursor_execute", observe)
+    return records, tuple(body_selects)
+
+
+@pytest.mark.asyncio
+async def test_recall_denies_before_body_after_new_child_consent_replaces_record_receipt(
+    child_runtime: _Harness,
+) -> None:
+    staged, grant_id, _result_id, _proposal = await _prepare(child_runtime)
+    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant_id)
+
+    child_runtime.clock.current += timedelta(seconds=1)
+    replacement = await _replace_consent_through_real_service(
+        child_runtime,
+        child_runtime.guardian_id,
+        1,
+    )
+    assert replacement.id != child_runtime.current_consent_id
+
+    records, body_selects = await _query_with_body_select_observer(child_runtime)
+
+    assert (records, body_selects) == ((), ())
+
+
+@pytest.mark.asyncio
+async def test_recall_denies_before_body_when_child_record_authority_is_missing(
+    child_runtime: _Harness,
+) -> None:
+    staged, grant_id, result_id, _proposal = await _prepare(child_runtime)
+    await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant_id)
+    assert result_id is not None
+    with child_runtime.engine.begin() as connection:
+        deleted = connection.exec_driver_sql(
+            "DELETE FROM memory_record_child_authorities WHERE memory_id=?",
+            (str(result_id),),
+        )
+        assert deleted.rowcount == 1
+
+    records, body_selects = await _query_with_body_select_observer(child_runtime)
+
+    assert (records, body_selects) == ((), ())

## tests/integration/memory/test_sql_memory.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/memory/test_sql_memory.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_sql_memory.py
index 44d7098..f23df0e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/memory/test_sql_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_sql_memory.py
@@ -878,43 +878,26 @@ def test_memory_local_rejects_malformed_approved_decision_shapes() -> None:
             utc_storage(NOW),
         )
     with pytest.raises(PermissionError, match="memory decision authorization denied"):
         memory_local._delete_memory_from_approved_proposal(
             cast(Any, object()),
             _draft(operation="delete").model_copy(update={"target_memory_id": None}),
             utc_storage(NOW),
         )
 
 
-@pytest.mark.asyncio
-async def test_memory_local_requires_child_consent_verifier_for_child_reads() -> None:
-    with pytest.raises(PermissionError, match="child durable memory consent required"):
-        await memory_local._require_child_memory_consent(
-            None,
-            uow=cast(Any, object()),
-            child_subject_id=CHILD_SUBJECT_ID,
-            now=NOW,
-        )
-
-
 @pytest.mark.asyncio
 async def test_memory_local_rows_return_none_for_missing_persistence(
     memory_database: _MemoryDatabase,
 ) -> None:
     async with _uow_factory(memory_database)() as uow:
         assert await uow.run_sync(lambda tx: memory_local._proposal_row(tx, uuid4())) is None
-        assert (
-            await uow.run_sync(
-                lambda tx: memory_local._subject_profile_row(tx, HOUSEHOLD_ID, uuid4())
-            )
-            is None
-        )
         await uow.rollback()
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("edited", [False, True], ids=["approve", "edit-approve"])
 @pytest.mark.parametrize(
     "deadline",
     [NOW + timedelta(days=90), NOW - timedelta(seconds=1), None],
     ids=["future-deadline", "past-deadline", "null-deadline"],
 )
@@ -1458,63 +1441,64 @@ async def test_memory_query_service_rejects_bad_contexts_and_inactive_profiles(
         _approved_memory(subject_id=OTHER_SUBJECT_ID, audience=MemoryAudience.SUBJECT_PRIVATE)
     )
 
     with pytest.raises(TypeError, match="memory query service requires exact contract values"):
         await service.query(cast(Any, object()), context)
     with pytest.raises(PermissionError, match="memory query authorization denied"):
         await service.query(
             _query().model_copy(update={"household_id": uuid4()}),
             context,
         )
-    with pytest.raises(PermissionError, match="memory query authorization denied"):
+    assert (
         await service.query(
-            _query(),
-            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=uuid4()),
+            _query(), MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=uuid4())
         )
-    with pytest.raises(
-        TypeError, match="memory record authorization requires exact contract values"
-    ):
-        await service.authorize_record_body(cast(Any, object()), context)
-    with pytest.raises(PermissionError, match="memory query authorization denied"):
-        await service.authorize_record_body(
-            record.model_copy(update={"household_id": uuid4()}),
-            context,
-        )
-    with pytest.raises(PermissionError, match="memory query authorization denied"):
-        await service.authorize_record_body(
-            record,
-            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=uuid4()),
-        )
-    assert await service.authorize_record_body(record, context) is True
-    assert await service.authorize_record_body(other_private_record, context) is False
-
+        == ()
+    )
+    async with _uow_factory(memory_database)() as uow:
+        metadata = await service.load_metadata_in_uow(uow, record.memory_id)
+        other_metadata = await service.load_metadata_in_uow(uow, other_private_record.memory_id)
+        assert metadata is not None and other_metadata is not None
+        with pytest.raises(TypeError, match="memory metadata authorization requires exact"):
+            await service.authorize_metadata_in_uow(
+                uow, cast(Any, object()), context, purpose="recall", now=NOW
+            )
+        assert (
+            await service.authorize_metadata_in_uow(
+                uow, metadata, context, purpose="recall", now=NOW
+            )
+        ).may_read_body
+        assert not (
+            await service.authorize_metadata_in_uow(
+                uow, other_metadata, context, purpose="recall", now=NOW
+            )
+        ).may_read_body
+        await uow.rollback()
     with memory_database.engine.begin() as connection:
         connection.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(SUBJECT_ID),))
-
-    with pytest.raises(PermissionError, match="memory query authorization denied"):
-        await service.query(_query(), context)
+    assert await service.query(_query(), context) == ()
 
 
 @pytest.mark.asyncio
 async def test_memory_query_service_returns_empty_without_current_child_audience(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(memory_database, OWNER_SUBJECT_ID, profile_class="owner")
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
         guardian_id=OWNER_SUBJECT_ID,
         guardian_generation=1,
     )
     _insert_child_durable_memory_consent(memory_database, guardian_id=OWNER_SUBJECT_ID)
-    household_record = _insert_child_memory_record_fixture_sql(
+    _insert_child_memory_record_fixture_sql(
         memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.HOUSEHOLD_ALL,
         ),
     )
     child_consents = _ChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
@@ -1522,25 +1506,28 @@ async def test_memory_query_service_returns_empty_without_current_child_audience
         child_memory_consents=child_consents,
     )
 
     assert (
         await service.query(
             _query(subject_id=CHILD_SUBJECT_ID),
             MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
         )
         == ()
     )
-    assert await service.query(
-        _query(subject_id=CHILD_SUBJECT_ID),
-        MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=CHILD_SUBJECT_ID),
-    ) == (household_record,)
-    assert child_consents.calls == 2
+    assert (
+        await service.query(
+            _query(subject_id=CHILD_SUBJECT_ID),
+            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=CHILD_SUBJECT_ID),
+        )
+        == ()
+    )
+    assert child_consents.calls == 0
 
 
 @pytest.mark.asyncio
 async def test_memory_query_service_rechecks_child_audience_after_consent_verification(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
@@ -1586,41 +1573,38 @@ async def test_memory_record_body_authorization_rechecks_authority_and_liveness(
         memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.GUARDIAN_CHILD,
         ),
     )
     _insert_child_durable_memory_consent(memory_database)
     context = MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID)
 
-    assert (
-        await memory_local.LocalMemoryQueryService(
-            _uow_factory(memory_database),
-            _Clock(),
-            child_memory_consents=_ReassigningGuardianInUowChildMemoryConsentVerifier(
-                memory_database,
-            ),
-        ).authorize_record_body(child_record, context)
-        is False
-    )
-    assert (
-        await memory_local.LocalMemoryQueryService(
-            _uow_factory(memory_database),
-            _Clock(),
-            child_memory_consents=_SoftDeletingAfterVerificationChildMemoryConsentVerifier(
-                memory_database,
-                child_record.memory_id,
-            ),
-        ).authorize_record_body(child_record, context)
-        is False
+    service = memory_local.LocalMemoryQueryService(
+        _uow_factory(memory_database),
+        _Clock(),
+        child_memory_consents=_ChildMemoryConsentVerifier(memory_database),
     )
+    async with _uow_factory(memory_database)() as uow:
+        metadata = await service.load_metadata_in_uow(uow, child_record.memory_id)
+        assert metadata is not None
+        authorization = await service.authorize_metadata_in_uow(
+            uow,
+            metadata,
+            context,
+            purpose="recall",
+            now=NOW,
+        )
+        assert not authorization.may_read_body
+        assert await service.read_authorized_body_in_uow(uow, authorization, now=NOW) is None
+        await uow.rollback()
 
 
 @pytest.mark.asyncio
 async def test_memory_repository_persists_all_seven_kinds_and_filters_expiry(
     memory_database: _MemoryDatabase,
 ) -> None:
     clock = _Clock()
     repository = _repository(memory_database, clock)
     expired_id = uuid4()
     episodic_id = uuid4()
@@ -2312,21 +2296,21 @@ async def test_memory_query_service_enforces_audience_and_child_consent(
         guardian_id=OTHER_SUBJECT_ID,
         guardian_generation=1,
     )
     repository = _repository(memory_database)
     private = await repository.create(
         _approved_memory(MemoryKind.SEMANTIC, audience=MemoryAudience.SUBJECT_PRIVATE)
     )
     adult_shared = await repository.create(
         _approved_memory(MemoryKind.POLICY, audience=MemoryAudience.HOUSEHOLD_ADULTS)
     )
-    child_guardian = _insert_child_memory_record_fixture_sql(
+    _insert_child_memory_record_fixture_sql(
         memory_database,
         _approved_memory(
             MemoryKind.PROCEDURAL,
             subject_id=CHILD_SUBJECT_ID,
             audience=MemoryAudience.GUARDIAN_CHILD,
         ),
     )
     child_consents = _ChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
@@ -2341,42 +2325,51 @@ async def test_memory_query_service_enforces_audience_and_child_consent(
     )
     other_adult_records = await service.query(
         _query(subject_id=SUBJECT_ID),
         read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
     )
     owner_records = await service.query(
         _query(subject_id=SUBJECT_ID),
         read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OWNER_SUBJECT_ID),
     )
 
-    assert {record.memory_id for record in self_records} == {
-        private.memory_id,
-        adult_shared.memory_id,
-    }
-    assert [record.memory_id for record in other_adult_records] == [adult_shared.memory_id]
+    # Policy bodies require actual current owner authority, regardless of audience.
+    assert {record.memory_id for record in self_records} == {private.memory_id}
+    assert other_adult_records == owner_records == ()
+    with memory_database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO current_owner_authority "
+            "(household_id,subject_id,owner_generation,changed_at) "
+            "VALUES (?,?,1,?)",
+            (str(HOUSEHOLD_ID), str(OWNER_SUBJECT_ID), utc_storage(NOW)),
+        )
+    owner_records = await service.query(
+        _query(subject_id=SUBJECT_ID),
+        read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OWNER_SUBJECT_ID),
+    )
     assert [record.memory_id for record in owner_records] == [adult_shared.memory_id]
-    assert child_consents.calls == 0
-    with pytest.raises(PermissionError, match="child durable memory consent required"):
+    assert (
         await service.query(
             _query(subject_id=CHILD_SUBJECT_ID),
             read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
         )
-
+        == ()
+    )
     _insert_child_durable_memory_consent(memory_database)
-
-    guardian_records = await service.query(
-        _query(subject_id=CHILD_SUBJECT_ID),
-        read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
+    assert (
+        await service.query(
+            _query(subject_id=CHILD_SUBJECT_ID),
+            read_context(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
+        )
+        == ()
     )
-
-    assert [record.memory_id for record in guardian_records] == [child_guardian.memory_id]
-    assert child_consents.calls == 2
+    assert child_consents.calls == 0
 
 
 @pytest.mark.asyncio
 async def test_memory_query_service_denies_consent_revoked_between_check_and_body_read(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
@@ -2392,28 +2385,27 @@ async def test_memory_query_service_denies_consent_revoked_between_check_and_bod
         ),
     )
     _insert_child_durable_memory_consent(memory_database)
     child_consents = _RevokingAfterVerificationChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
         _Clock(),
         child_memory_consents=child_consents,
     )
 
-    with pytest.raises(PermissionError, match="child durable memory consent required"):
+    assert (
         await service.query(
             _query(subject_id=CHILD_SUBJECT_ID),
-            MemoryReadContext(
-                household_id=HOUSEHOLD_ID,
-                actor_subject_id=OTHER_SUBJECT_ID,
-            ),
+            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
         )
+        == ()
+    )
 
 
 @pytest.mark.asyncio
 async def test_memory_query_service_uses_canonical_sensitivity_rank(
     memory_database: _MemoryDatabase,
 ) -> None:
     repository = _repository(memory_database)
     stored: dict[Sensitivity, MemoryRecord] = {}
     for sensitivity in Sensitivity:
         stored[sensitivity] = await repository.create(
@@ -2473,20 +2465,86 @@ async def test_memory_query_service_filters_disallowed_sensitivity_before_body_r
         _query().model_copy(update={"maximum_sensitivity": maximum}),
         MemoryReadContext(
             household_id=HOUSEHOLD_ID,
             actor_subject_id=SUBJECT_ID,
         ),
     )
 
     assert [record.memory_id for record in records] == [public_record.memory_id]
 
 
+@pytest.mark.asyncio
+async def test_query_filter_snapshot_cannot_rebind_after_candidate_selection(
+    memory_database,
+    monkeypatch,
+):
+    from sqlalchemy import event
+
+    repository = _repository(memory_database)
+    record = await repository.create(
+        _approved_memory().model_copy(update={"sensitivity": Sensitivity.PUBLIC})
+    )
+    service = memory_local.LocalMemoryQueryService(_uow_factory(memory_database), _Clock())
+    original = memory_local.LocalMemoryQueryService._project_candidates
+
+    async def change_before_projection(self, candidates, context, purpose, limit):
+        with memory_database.engine.begin() as db:
+            db.exec_driver_sql(
+                "UPDATE memory_records SET sensitivity='restricted' WHERE memory_id=?",
+                (str(record.memory_id),),
+            )
+        return await original(self, candidates, context, purpose, limit)
+
+    monkeypatch.setattr(
+        memory_local.LocalMemoryQueryService, "_project_candidates", change_before_projection
+    )
+    statements = []
+
+    def observe(_connection, _cursor, statement, _parameters, _context, _executemany):
+        if statement.lower().startswith("select") and "content_json" in statement:
+            statements.append(statement)
+
+    event.listen(memory_database.engine, "before_cursor_execute", observe)
+    try:
+        records = await service.query(
+            _query().model_copy(update={"maximum_sensitivity": Sensitivity.PUBLIC}),
+            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=SUBJECT_ID),
+        )
+    finally:
+        event.remove(memory_database.engine, "before_cursor_execute", observe)
+    assert (records, statements) == ((), [])
+
+
+@pytest.mark.asyncio
+async def test_recall_preserves_six_limit_exact_order_and_expiry(memory_database):
+    repository = _repository(memory_database)
+    records = [await repository.create(_approved_memory()) for _ in range(9)]
+    with memory_database.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
+            (utc_storage(NOW), str(records[0].memory_id)),
+        )
+        expected = tuple(
+            UUID(row[0])
+            for row in db.exec_driver_sql(
+                "SELECT memory_id FROM memory_records WHERE valid_until IS NULL ORDER BY "
+                "updated_at DESC,memory_id DESC LIMIT 6"
+            ).fetchall()
+        )
+    service = memory_local.LocalMemoryQueryService(_uow_factory(memory_database), _Clock())
+    actual = await service.query(
+        _query(), MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=SUBJECT_ID)
+    )
+    assert tuple(record.memory_id for record in actual) == expected
+    assert len(actual) == 6
+
+
 @pytest.mark.asyncio
 async def test_memory_query_service_denies_tampered_child_consent_before_body_read(
     memory_database: _MemoryDatabase,
 ) -> None:
     _insert_subject(
         memory_database,
         CHILD_SUBJECT_ID,
         profile_class="k2",
         guardian_id=OTHER_SUBJECT_ID,
         guardian_generation=1,
@@ -2508,30 +2566,29 @@ async def test_memory_query_service_denies_tampered_child_consent_before_body_re
                 str(stored.memory_id),
             ),
         )
     child_consents = _ChildMemoryConsentVerifier(memory_database)
     service = memory_local.LocalMemoryQueryService(
         _uow_factory(memory_database),
         _Clock(),
         child_memory_consents=child_consents,
     )
 
-    with pytest.raises(PermissionError, match="child durable memory consent required"):
+    assert (
         await service.query(
             _query(subject_id=CHILD_SUBJECT_ID),
-            MemoryReadContext(
-                household_id=HOUSEHOLD_ID,
-                actor_subject_id=OTHER_SUBJECT_ID,
-            ),
+            MemoryReadContext(household_id=HOUSEHOLD_ID, actor_subject_id=OTHER_SUBJECT_ID),
         )
+        == ()
+    )
 
-    assert child_consents.calls == 1
+    assert child_consents.calls == 0
 
 
 @pytest.mark.asyncio
 async def test_memory_failed_decision_rolls_back_without_record_side_effect(
     memory_database: _MemoryDatabase,
 ) -> None:
     repository = _repository(memory_database)
     service = LocalMemoryProposalService(_uow_factory(memory_database), repository, _Clock())
     proposal = await service.stage(_draft(), _context())
 

## tests/integration/data_lifecycle/test_export_delete.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/data_lifecycle/test_export_delete.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_export_delete.py
index 2265031..c04a044 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/data_lifecycle/test_export_delete.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_export_delete.py
@@ -49,22 +49,21 @@ from tuntun_contracts.search import SearchRouteAuthorization
 from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
     AsyncUnitOfWork,
     AsyncUnitOfWorkFactory,
 )
 from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
 from tuntun_core.adapters.sqlcipher.data_lifecycle import (
     SqlCipherBackupContentIndexer,
     SqlDatabaseMaintenance,
     SqlManagedBackupCatalog,
-    SqlMemoryBodyDecryptor,
-    SqlMemoryExportProjectionPolicy,
+    SqlMemoryExportProjector,
     SqlOneTimeActionResultStore,
     SqlProfileDataDestroyer,
     SqlProfileDeletionJobRepository,
     SqlProfileExportSource,
     SqlProfileSessionRevocations,
     _post_deletion_backup_id,
     _profile_deletion_tombstone_id,
 )
 from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
 from tuntun_core.adapters.sqlcipher.identity_repositories import _consent_from_row
@@ -117,21 +116,21 @@ from tuntun_core.services.data_lifecycle.deletion import (
     ProfileDeletionJob,
     ProfileDeletionOutcome,
     ProfileDeletionService,
     post_deletion_backup_id,
 )
 from tuntun_core.services.data_lifecycle.export import (
     ACTION_RESULT_MAX_PAYLOAD_BYTES,
     ActionResult,
     LifecycleActionCommandMapper,
     LifecycleExternalActionProvider,
-    MemoryExportAuthorization,
+    MemoryExportCommand,
     MemoryExportService,
     OneTimeActionResultStore,
     ProfileExportArchiveWriterPort,
     ProfileExportArtifact,
     ProfileExportService,
     ProfileExportTtbkVerifier,
     ProfileExportTtbkWriter,
     memory_export_parameters,
     profile_delete_parameters,
     profile_export_parameters,
@@ -352,75 +351,43 @@ class _ReceiptFactory:
             reason_code=f"{provider_name}_executed",
             occurred_at=NOW,
         )
 
 
 class _MemoryRepository:
     def __init__(self, record: MemoryRecord) -> None:
         self.record = record
         self.read_count = 0
 
-    async def get_exact_scoped(
+    async def project_exact(
         self,
-        *,
-        household_id: UUID,
-        subject_id: UUID,
-        memory_id: UUID,
-        expected_version: int,
+        command: MemoryExportCommand,
+        auth: AuthContext,
     ) -> MemoryRecord:
+        household_id, subject_id = command.household_id, command.subject_id
+        memory_id, expected_version = command.memory_id, command.expected_version
         self.read_count += 1
         if (
             household_id,
             subject_id,
             memory_id,
             expected_version,
         ) != (
             self.record.household_id,
             self.record.subject_id,
             self.record.memory_id,
             self.record.version,
         ):
             raise PermissionError("memory_export_scope_mismatch")
         return self.record
 
 
-class _ProjectionPolicy:
-    def __init__(self, *, may_decrypt_body: bool = True) -> None:
-        self.calls = 0
-        self.may_decrypt_body = may_decrypt_body
-
-    async def authorize_encrypted_metadata(
-        self,
-        encrypted: MemoryRecord,
-        auth: AuthContext,
-    ) -> MemoryExportAuthorization:
-        assert encrypted.memory_id == auth.binding.resource_id
-        self.calls += 1
-        return MemoryExportAuthorization(may_decrypt_body=self.may_decrypt_body)
-
-
-class _MemoryDecryptor:
-    def __init__(self) -> None:
-        self.calls: list[tuple[UUID, int]] = []
-
-    async def decrypt_exact(
-        self,
-        encrypted: MemoryRecord,
-        memory_id: UUID,
-        expected_version: int,
-    ) -> PreferenceContent:
-        self.calls.append((memory_id, expected_version))
-        content = encrypted.content
-        assert type(content) is PreferenceContent
-        return content
-
-
 class _ProfileBundleSource:
     def __init__(self) -> None:
         self.calls: list[tuple[UUID, int]] = []
 
     async def export_profile(
         self,
         profile_id: UUID,
         expected_version: int,
         auth: AuthContext,
     ) -> Mapping[str, object]:
@@ -1200,29 +1167,27 @@ def _insert_child_lifecycle_memory_fixture_sql(
 
 def _sql_memory_export_service(
     database: _LifecycleDatabase,
     *,
     clock: _Clock | _MutableClock,
     child_memory_consents: _SqlChildMemoryConsentVerifier | None = None,
 ) -> tuple[AsyncUnitOfWorkFactory, MemoryExportService, OneTimeActionResultStore]:
     factory = AsyncUnitOfWorkFactory(database.engine)
     action_results = OneTimeActionResultStore(clock=clock, token_factory=lambda: uuid4().hex)
     service = MemoryExportService(
-        memories=SqlMemoryRepository(factory, clock),
-        projection_policy=SqlMemoryExportProjectionPolicy(
+        projector=SqlMemoryExportProjector(
             LocalMemoryQueryService(
                 factory,
                 clock,
                 child_memory_consents=child_memory_consents,
             )
         ),
-        decryptor=SqlMemoryBodyDecryptor(),
         binding_verifier=ActionBindingVerifier(),
         parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
         clock=clock,
     )
     return factory, service, action_results
 
 
 async def _execute_memory_export(
     service: MemoryExportService,
     record: MemoryRecord,
@@ -2120,23 +2085,21 @@ def _provider(
     memory_repository: _MemoryRepository | None = None,
     deletion_service: _DeletionService | ProfileDeletionService | None = None,
     receipts: _ReceiptFactory | None = None,
     profile_source: _ProfileBundleSource | None = None,
     profile_export_writer: ProfileExportArchiveWriterPort | None = None,
     profile_export_verifier: object | None = None,
 ) -> LifecycleExternalActionProvider:
     parameter_verifier = ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
     record = memory_repository or _MemoryRepository(_memory_record())
     memory_exports = MemoryExportService(
-        memories=record,
-        projection_policy=_ProjectionPolicy(),
-        decryptor=_MemoryDecryptor(),
+        projector=record,
         binding_verifier=ActionBindingVerifier(),
         parameter_verifier=parameter_verifier,
         clock=_Clock(),
     )
     profile_exports = ProfileExportService(
         profiles=profile_source or _ProfileBundleSource(),
         archive_writer=profile_export_writer or _SyntheticProfileExportWriter(),
         archive_verifier=profile_export_verifier or _profile_export_verifier(),
         binding_verifier=ActionBindingVerifier(),
         parameter_verifier=parameter_verifier,
@@ -2947,26 +2910,23 @@ async def test_profile_export_coordinator_replay_recovers_sql_result_after_resta
         "token": None,
         "token_sha256": None,
     }
 
 
 @pytest.mark.asyncio
 async def test_memory_export_is_one_exact_projected_record_and_no_store() -> None:
     record = _memory_record()
     action_results = _ActionResults()
     memory_repository = _MemoryRepository(record)
-    decryptor = _MemoryDecryptor()
     parameter_verifier = ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
     memory_exports = MemoryExportService(
-        memories=memory_repository,
-        projection_policy=_ProjectionPolicy(),
-        decryptor=decryptor,
+        projector=memory_repository,
         binding_verifier=ActionBindingVerifier(),
         parameter_verifier=parameter_verifier,
         clock=_Clock(),
     )
     provider = LifecycleExternalActionProvider(
         memory_exports=memory_exports,
         profile_exports=ProfileExportService(
             profiles=_ProfileBundleSource(),
             archive_writer=_SyntheticProfileExportWriter(),
             archive_verifier=_profile_export_verifier(),
@@ -3004,21 +2964,21 @@ async def test_memory_export_is_one_exact_projected_record_and_no_store() -> Non
     assert view.document["memories"] == (
         {
             "memory_id": str(record.memory_id),
             "version": record.version,
             "kind": "preference",
             "audience": "subject_private",
             "sensitivity": "personal",
             "content": record.content.model_dump(mode="json"),
         },
     )
-    assert decryptor.calls == [(record.memory_id, record.version)]
+    assert memory_repository.read_count == 1
     with pytest.raises(PermissionError, match="action_result_consumed"):
         await action_results.consume_authenticated_once(receipt, _auth(proposal.binding))
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("field", ["memory_id", "expected_version", "subject_id"])
 async def test_memory_export_substitution_denies_before_memory_read(field: str) -> None:
     record = _memory_record()
     proposal = _memory_export_proposal(record)
     draft_updates: dict[str, object] = {}
@@ -3190,38 +3150,38 @@ async def test_sql_memory_export_requires_guardian_and_child_durable_consent(
         clock=_Clock(),
         child_memory_consents=consent_verifier,
     )
     try:
         with pytest.raises(PermissionError, match="memory_export_not_authorized"):
             await _execute_memory_export(
                 service,
                 child_memory,
                 actor_id=unrelated_adult_id,
             )
-        with pytest.raises(PermissionError, match="child durable memory consent required"):
+        with pytest.raises(PermissionError, match="memory_export_not_authorized"):
             await _execute_memory_export(service, child_memory, actor_id=guardian_id)
 
         with lifecycle_database.engine.begin() as connection:
             _insert_child_memory_consent(
                 connection,
                 household_id=household_id,
                 child_id=child_id,
                 guardian_id=guardian_id,
                 guardian_generation=7,
             )
-        allowed = await _execute_memory_export(service, child_memory, actor_id=guardian_id)
+        # Consent alone cannot authorize a legacy row without approved record evidence.
+        with pytest.raises(PermissionError, match="memory_export_not_authorized"):
+            await _execute_memory_export(service, child_memory, actor_id=guardian_id)
     finally:
         await factory.aclose()
 
-    assert allowed.memory_id == child_memory.memory_id
-    assert allowed.profile_id == child_id
-    assert consent_verifier.calls >= 1
+    assert consent_verifier.calls == 0
 
 
 @pytest.mark.asyncio
 async def test_lifecycle_export_completion_replay_candidate_is_not_published_by_provider() -> None:
     record = _memory_record()
     store = OneTimeActionResultStore(
         clock=_MutableClock(NOW),
         token_factory=lambda: "replay-token",
     )
     proposal = _memory_export_proposal(record)
@@ -4669,32 +4629,28 @@ async def test_sql_profile_export_omits_unauthorized_memory_body_before_deserial
         subject_id=profile_id,
         audience=MemoryAudience.SUBJECT_PRIVATE,
         content=PreferenceContent(
             category="voice",
             key="detail",
             value="PRIVATE-BODY-MUST-NOT-DESERIALIZE",
             strength_micros=900_000,
         ),
     )
 
-    import tuntun_core.adapters.sqlcipher.local_memory as local_memory_module
-
-    original_row_to_record = local_memory_module._memory_row_to_record
+    import tuntun_core.adapters.sqlcipher.memory_projection as projection_module
 
-    def forbidden_private_body_deserialize(row: Mapping[str, object]) -> MemoryRecord:
-        if row.get("memory_id") == str(memory_record.memory_id):
-            raise AssertionError("unauthorized private body was deserialized")
-        return original_row_to_record(row)
+    def forbidden_private_body_deserialize(raw: object) -> object:
+        raise AssertionError("unauthorized private body was deserialized")
 
     monkeypatch.setattr(
-        local_memory_module,
-        "_memory_row_to_record",
+        projection_module,
+        "_memory_content_from_json",
         forbidden_private_body_deserialize,
     )
     proposal = _profile_proposal(
         action_name="profile.export",
         profile_id=profile_id,
         household_id=household_id,
         actor_id=actor_id,
     )
     command = LifecycleActionCommandMapper(
         ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
@@ -4735,21 +4691,21 @@ async def test_sql_profile_export_omits_unauthorized_memory_body_before_deserial
     )
     decrypted = json.loads(verified.path.read_text("utf-8"))
 
     assert decrypted["memories"]["records"] == []
     assert decrypted["memories"]["redacted_record_count"] == 1
     assert str(memory_record.memory_id) not in verified.path.read_text("utf-8")
     assert "PRIVATE-BODY-MUST-NOT-DESERIALIZE" not in verified.path.read_text("utf-8")
 
 
 @pytest.mark.asyncio
-async def test_sql_profile_export_redacts_authorized_schema_invalid_memory_body(
+async def test_sql_profile_export_raises_for_authorized_schema_invalid_memory_body(
     lifecycle_database: _LifecycleDatabase,
 ) -> None:
     household_id = uuid4()
     profile_id = uuid4()
     keys = _task1_test_keys()
     with lifecycle_database.engine.begin() as connection:
         _insert_lifecycle_household(connection, household_id=household_id)
         _insert_lifecycle_subject(
             connection,
             household_id=household_id,
@@ -4786,35 +4742,32 @@ async def test_sql_profile_export_redacts_authorized_schema_invalid_memory_body(
                         "strength_micros": 900_000,
                         "value": 123,
                     },
                     separators=(",", ":"),
                     sort_keys=True,
                 ),
                 str(memory_record.memory_id),
             ),
         )
 
-    document = await _export_sql_profile_source_document(
-        lifecycle_database,
-        household_id=household_id,
-        profile_id=profile_id,
-        actor_id=profile_id,
-        keys=keys,
-    )
-
-    assert document["memories"]["records"] == ()  # type: ignore[index]
-    assert document["memories"]["redacted_record_count"] == 1  # type: ignore[index]
-    assert "VALID-BODY-BEFORE-CORRUPTION" not in json.dumps(document)
+    with pytest.raises(ValueError):
+        await _export_sql_profile_source_document(
+            lifecycle_database,
+            household_id=household_id,
+            profile_id=profile_id,
+            actor_id=profile_id,
+            keys=keys,
+        )
 
 
 @pytest.mark.asyncio
-async def test_sql_profile_export_final_body_revalidation_rechecks_child_consent(
+async def test_sql_profile_export_legacy_row_stays_hidden_after_consent_change(
     lifecycle_database: _LifecycleDatabase,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     child_id = uuid4()
     guardian_id = uuid4()
     keys = _task1_test_keys()
     with lifecycle_database.engine.begin() as connection:
         _insert_lifecycle_household(connection, household_id=household_id)
         _insert_lifecycle_subject(
@@ -4838,64 +4791,51 @@ async def test_sql_profile_export_final_body_revalidation_rechecks_child_consent
             "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
             (str(household_id), str(guardian_id), utc_storage(NOW)),
         )
         _insert_child_memory_consent(
             connection,
             household_id=household_id,
             child_id=child_id,
             guardian_id=guardian_id,
             guardian_generation=1,
         )
-    memory_record = _insert_child_lifecycle_memory_fixture_sql(
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
         subject_id=child_id,
         audience=MemoryAudience.GUARDIAN_CHILD,
         content=PreferenceContent(
             category="routine",
             key="bedtime",
             value="CONSENT-REVOKED-AFTER-AUTHORIZATION-MUST-NOT-EXPORT",
             strength_micros=900_000,
         ),
     )
-    original_authorize = LocalMemoryQueryService.authorize_record_body
+    original_projection = LocalMemoryQueryService.profile_export_projection
     revoked_after_authorization = False
 
-    async def revoke_child_consent_after_first_authorization(
-        self: LocalMemoryQueryService,
-        record: MemoryRecord,
-        context: object,
-    ) -> bool:
+    async def revoke_after_legacy_projection(self, **kwargs):
         nonlocal revoked_after_authorization
-        may_read = await original_authorize(self, record, context)  # type: ignore[arg-type]
-        if (
-            may_read
-            and record.memory_id == memory_record.memory_id
-            and not revoked_after_authorization
-        ):
-            revoked_after_authorization = True
-            with lifecycle_database.engine.begin() as connection:
-                connection.exec_driver_sql(
-                    "UPDATE consent_receipts SET granted=0 "
-                    "WHERE household_id=? AND subject_id=? AND purpose=?",
-                    (
-                        str(household_id),
-                        str(child_id),
-                        ConsentPurpose.CHILD_DURABLE_MEMORY.value,
-                    ),
-                )
-        return may_read
+        projected = await original_projection(self, **kwargs)
+        assert projected == ()
+        revoked_after_authorization = True
+        with lifecycle_database.engine.begin() as connection:
+            connection.exec_driver_sql(
+                "UPDATE consent_receipts SET granted=0 WHERE household_id=? AND subject_id=?",
+                (str(household_id), str(child_id)),
+            )
+        return projected
 
     monkeypatch.setattr(
         LocalMemoryQueryService,
-        "authorize_record_body",
-        revoke_child_consent_after_first_authorization,
+        "profile_export_projection",
+        revoke_after_legacy_projection,
     )
     proposal = _profile_proposal(
         action_name="profile.export",
         profile_id=child_id,
         household_id=household_id,
         actor_id=guardian_id,
     )
     profile_key = keys.profile
     factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
     try:
@@ -4916,21 +4856,21 @@ async def test_sql_profile_export_final_body_revalidation_rechecks_child_consent
     finally:
         await factory.aclose()
 
     assert revoked_after_authorization is True
     assert document["memories"]["records"] == ()  # type: ignore[index]
     assert document["memories"]["redacted_record_count"] == 1  # type: ignore[index]
     assert "CONSENT-REVOKED-AFTER-AUTHORIZATION-MUST-NOT-EXPORT" not in json.dumps(document)
 
 
 @pytest.mark.asyncio
-async def test_profile_export_memory_body_authorization_uses_detached_child_consent(
+async def test_profile_export_legacy_metadata_denial_needs_no_detached_consent(
     lifecycle_database: _LifecycleDatabase,
 ) -> None:
     household_id = uuid4()
     child_id = uuid4()
     guardian_id = uuid4()
     with lifecycle_database.engine.begin() as connection:
         _insert_lifecycle_household(connection, household_id=household_id)
         _insert_lifecycle_subject(
             connection,
             household_id=household_id,
@@ -4972,30 +4912,38 @@ async def test_profile_export_memory_body_authorization_uses_detached_child_cons
         service = LocalMemoryQueryService(
             factory,
             _Clock(),
             child_memory_consents=verifier,
         )
         records = await service.query_for_profile_export(
             household_id=household_id,
             subject_id=child_id,
             actor_subject_id=guardian_id,
         )
-        may_read = await service.authorize_record_body(
-            memory_record,
-            MemoryReadContext(household_id=household_id, actor_subject_id=guardian_id),
-        )
+        async with factory() as uow:
+            metadata = await service.load_metadata_in_uow(uow, memory_record.memory_id)
+            assert metadata is not None
+            authorization = await service.authorize_metadata_in_uow(
+                uow,
+                metadata,
+                MemoryReadContext(household_id=household_id, actor_subject_id=guardian_id),
+                purpose="profile_export",
+                now=NOW,
+            )
+            may_read = authorization.may_read_body
+            await uow.rollback()
     finally:
         await factory.aclose()
 
-    assert records == (memory_record,)
-    assert may_read is True
-    assert verifier.detached_calls >= 3
+    assert records == ()
+    assert may_read is False
+    assert verifier.detached_calls == 0
     assert verifier.in_uow_calls == 0
 
 
 @pytest.mark.asyncio
 async def test_sql_profile_export_omits_memory_replaced_after_profile_snapshot(
     lifecycle_database: _LifecycleDatabase,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     profile_id = uuid4()
@@ -5020,20 +4968,21 @@ async def test_sql_profile_export_omits_memory_replaced_after_profile_snapshot(
         subject_id=profile_id,
         audience=MemoryAudience.SUBJECT_PRIVATE,
         content=PreferenceContent(
             category="voice",
             key="detail",
             value="ORIGINAL-MEMORY-BODY",
             strength_micros=900_000,
         ),
     )
     replaced = False
+    original_projection = LocalMemoryQueryService.profile_export_projection
 
     async def replace_before_query(
         self: LocalMemoryQueryService,
         *,
         household_id: UUID,
         subject_id: UUID,
         actor_subject_id: UUID,
         limit: int = 64,
     ) -> tuple[MemoryRecord, ...]:
         nonlocal replaced
@@ -5057,27 +5006,32 @@ async def test_sql_profile_export_omits_memory_replaced_after_profile_snapshot(
                     ),
                     audience=MemoryAudience.SUBJECT_PRIVATE,
                     sensitivity=Sensitivity.PERSONAL,
                     approved_proposal_id=uuid4(),
                     source_receipt_ids=(uuid4(),),
                     valid_until=None,
                 ),
             )
         finally:
             await factory.aclose()
-        del self, actor_subject_id, limit
         assert replacement.version == 2
-        return (replacement,)
+        return await original_projection(
+            self,
+            household_id=household_id,
+            subject_id=subject_id,
+            actor_subject_id=actor_subject_id,
+            limit=limit,
+        )
 
     monkeypatch.setattr(
         LocalMemoryQueryService,
-        "query_for_profile_export",
+        "profile_export_projection",
         replace_before_query,
     )
 
     document = await _export_sql_profile_source_document(
         lifecycle_database,
         household_id=household_id,
         profile_id=profile_id,
         actor_id=profile_id,
         keys=keys,
     )
@@ -5124,45 +5078,54 @@ async def test_sql_profile_export_rechecks_audience_after_body_selection(
         subject_id=profile_id,
         audience=MemoryAudience.HOUSEHOLD_ADULTS,
         content=PreferenceContent(
             category="voice",
             key="detail",
             value="AUDIENCE-DRIFT-BODY-MUST-NOT-EXPORT",
             strength_micros=900_000,
         ),
     )
 
+    original_projection = LocalMemoryQueryService.profile_export_projection
+
     async def drift_after_query(
         self: LocalMemoryQueryService,
         *,
         household_id: UUID,
         subject_id: UUID,
         actor_subject_id: UUID,
         limit: int = 64,
     ) -> tuple[MemoryRecord, ...]:
-        del self, actor_subject_id, limit
+        projected = await original_projection(
+            self,
+            household_id=household_id,
+            subject_id=subject_id,
+            actor_subject_id=actor_subject_id,
+            limit=limit,
+        )
+        assert projected
         assert household_id == memory_record.household_id
         assert subject_id == memory_record.subject_id
         with lifecycle_database.engine.begin() as connection:
             connection.exec_driver_sql(
                 "UPDATE memory_records SET audience=?,updated_at=? WHERE memory_id=?",
                 (
                     MemoryAudience.SUBJECT_PRIVATE.value,
                     utc_storage(NOW + timedelta(seconds=1)),
                     str(memory_record.memory_id),
                 ),
             )
-        return (memory_record,)
+        return projected
 
     monkeypatch.setattr(
         LocalMemoryQueryService,
-        "query_for_profile_export",
+        "profile_export_projection",
         drift_after_query,
     )
 
     document = await _export_sql_profile_source_document(
         lifecycle_database,
         household_id=household_id,
         profile_id=profile_id,
         actor_id=owner_id,
         keys=keys,
     )
@@ -5196,21 +5159,21 @@ async def test_sql_profile_export_child_memory_requires_current_guardian_consent
             profile_class="k2",
             guardian_id=guardian_id,
             guardian_generation=1,
             version=3,
         )
         connection.exec_driver_sql(
             "INSERT INTO current_owner_authority "
             "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
             (str(household_id), str(guardian_id), utc_storage(NOW)),
         )
-    memory_record = _insert_child_lifecycle_memory_fixture_sql(
+    _insert_child_lifecycle_memory_fixture_sql(
         lifecycle_database,
         household_id=household_id,
         subject_id=child_id,
         audience=MemoryAudience.GUARDIAN_CHILD,
         content=PreferenceContent(
             category="routine",
             key="bedtime",
             value="CHILD-GUARDIAN-BODY-SENTINEL",
             strength_micros=900_000,
         ),
@@ -5254,40 +5217,22 @@ async def test_sql_profile_export_child_memory_requires_current_guardian_consent
     with lifecycle_database.engine.begin() as connection:
         _insert_child_memory_consent(
             connection,
             household_id=household_id,
             child_id=child_id,
             guardian_id=guardian_id,
             guardian_generation=1,
         )
 
     with_consent = await export_document()
-    assert with_consent["memories"]["redacted_record_count"] == 0
-    assert with_consent["memories"]["records"] == (
-        {
-            "audience": "guardian_child",
-            "body": {
-                "category": "routine",
-                "key": "bedtime",
-                "kind": "preference",
-                "strength_micros": 900000,
-                "value": "CHILD-GUARDIAN-BODY-SENTINEL",
-            },
-            "body_redaction_reason": None,
-            "body_visible": True,
-            "kind": "preference",
-            "memory_id": str(memory_record.memory_id),
-            "sensitivity": "personal",
-            "valid_until": None,
-            "version": 1,
-        },
-    )
+    assert with_consent["memories"]["redacted_record_count"] == 1
+    assert with_consent["memories"]["records"] == ()
 
 
 @pytest.mark.asyncio
 async def test_profile_export_result_requires_authorized_actor_grant_and_receipt() -> None:
     target_profile_id = uuid4()
     household_id = uuid4()
     actor_id = uuid4()
     action_results = OneTimeActionResultStore(
         clock=_MutableClock(NOW),
         token_factory=lambda: "actor-bound-token",

## tests/integration/data_lifecycle/test_memory_export_projection.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/data_lifecycle/test_memory_export_projection.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_memory_export_projection.py
index e69de29..7799e13 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/data_lifecycle/test_memory_export_projection.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_memory_export_projection.py
@@ -0,0 +1,181 @@
+from __future__ import annotations
+
+from dataclasses import replace
+from datetime import timedelta
+from uuid import uuid4
+
+import pytest
+from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlMemoryExportProjector
+from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
+from tuntun_core.services.actions.parameter_binding import (
+    ActionBindingVerifier,
+    ActionParameterBindingVerifier,
+)
+from tuntun_core.services.data_lifecycle.export import (
+    LifecycleActionCommandMapper,
+    MemoryExportService,
+)
+
+from tests.integration.data_lifecycle import test_export_delete as lifecycle
+from tests.integration.memory.test_child_memory_projection import _approve, _statements
+from tests.integration.memory.test_child_memory_proposal_authority import (
+    _replace_consent_through_real_service,
+    child_runtime,
+)
+
+__all__ = ["child_runtime"]
+
+
+async def _command(harness):
+    await _approve(harness)
+    records = await harness.runtime.memory_queries.query_for_profile_export(
+        household_id=harness.household_id,
+        subject_id=harness.child_id,
+        actor_subject_id=harness.guardian_id,
+    )
+    assert len(records) == 1
+    record = records[0]
+    proposal = lifecycle._memory_export_proposal(record, actor_id=harness.guardian_id)
+    verifier = ActionParameterBindingVerifier(
+        lifecycle.PARAMETER_ROOT, key_id=lifecycle.PARAMETER_KEY_ID
+    )
+    command = LifecycleActionCommandMapper(verifier).memory_export(proposal.draft, proposal.binding)
+    return record, command, lifecycle._auth(proposal.binding), verifier
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "change",
+    (
+        "none",
+        "new_receipt",
+        "after_body",
+        "expiry",
+        "wrong_version",
+        "wrong_subject",
+        "wrong_household",
+    ),
+)
+async def test_single_export_real_projection_rechecks_exact_child_authority(
+    child_runtime, change, monkeypatch
+):
+    record, command, auth, verifier = await _command(child_runtime)
+    projector = SqlMemoryExportProjector(child_runtime.runtime.memory_queries)
+    service = MemoryExportService(
+        projector=projector,
+        binding_verifier=ActionBindingVerifier(),
+        parameter_verifier=verifier,
+        clock=child_runtime.clock,
+    )
+    if change == "new_receipt":
+        child_runtime.clock.current += timedelta(seconds=1)
+        await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+    elif change == "expiry":
+        with child_runtime.engine.begin() as db:
+            from tuntun_core.services.storage_time import utc_storage
+
+            db.exec_driver_sql(
+                "UPDATE memory_records SET valid_until=? WHERE memory_id=?",
+                (utc_storage(child_runtime.clock.now()), str(record.memory_id)),
+            )
+    elif change.startswith("wrong_"):
+        command = replace(
+            command,
+            **{
+                "expected_version"
+                if change == "wrong_version"
+                else "subject_id"
+                if change == "wrong_subject"
+                else "household_id": 2 if change == "wrong_version" else uuid4()
+            },
+        )
+    elif change == "after_body":
+        from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+
+        original = LocalMemoryQueryService.read_authorized_body_in_uow
+        original_rollback = AsyncUnitOfWork.rollback
+        pending = set()
+
+        async def change_after_body(self, uow, authorization, *, now):
+            result = await original(self, uow, authorization, now=now)
+            assert result is not None
+            pending.add(id(uow))
+            return result
+
+        async def after_body_transaction(self):
+            await original_rollback(self)
+            if id(self) in pending:
+                pending.remove(id(self))
+                with child_runtime.engine.begin() as db:
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET authority_generation=2 WHERE id=?",
+                        (str(child_runtime.child_id),),
+                    )
+
+        monkeypatch.setattr(
+            LocalMemoryQueryService, "read_authorized_body_in_uow", change_after_body
+        )
+        monkeypatch.setattr(AsyncUnitOfWork, "rollback", after_body_transaction)
+    with _statements(child_runtime) as statements:
+        if change == "none":
+            result = await service.create_one(command, auth)
+            assert result.filename == "memory-export.json"
+            assert result.cache_control == "no-store"
+            assert result.memory_id == record.memory_id
+            assert result.memory_version == record.version
+            assert result.profile_id == child_runtime.child_id
+            assert result.grant_id == auth.grant_id
+            assert result.document["memories"][0]["content"] == record.content.model_dump(
+                mode="json"
+            )
+        else:
+            with pytest.raises(PermissionError):
+                await service.create_one(command, auth)
+    assert sum("content_json" in value for value in statements) == int(
+        change in {"none", "after_body"}
+    )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "substitution", ("object", "household", "subject", "id", "version", "expired", "constructed")
+)
+async def test_export_service_rejects_malformed_projector_result(substitution):
+    record = lifecycle._memory_record()
+    proposal = lifecycle._memory_export_proposal(record)
+    verifier = ActionParameterBindingVerifier(
+        lifecycle.PARAMETER_ROOT, key_id=lifecycle.PARAMETER_KEY_ID
+    )
+    command = LifecycleActionCommandMapper(verifier).memory_export(proposal.draft, proposal.binding)
+
+    class Projector:
+        async def project_exact(self, command, auth):
+            if substitution == "object":
+                return object()
+            field = {
+                "household": "household_id",
+                "subject": "subject_id",
+                "id": "memory_id",
+                "version": "version",
+                "expired": "valid_until",
+                "constructed": "version",
+            }[substitution]
+            value = (
+                record.version + 1
+                if substitution == "version"
+                else lifecycle.NOW
+                if substitution == "expired"
+                else True
+                if substitution == "constructed"
+                else uuid4()
+            )
+            return record.model_copy(update={field: value})
+
+    service = MemoryExportService(
+        projector=Projector(),
+        binding_verifier=ActionBindingVerifier(),
+        parameter_verifier=verifier,
+        clock=lifecycle._Clock(),
+    )
+    with pytest.raises((PermissionError, ValueError)):
+        await service.create_one(command, lifecycle._auth(proposal.binding))

## tests/integration/data_lifecycle/test_profile_export_authority_gate.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/data_lifecycle/test_profile_export_authority_gate.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_profile_export_authority_gate.py
index 35e8a4f..39357d7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/data_lifecycle/test_profile_export_authority_gate.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_profile_export_authority_gate.py
@@ -1,251 +1,126 @@
 from __future__ import annotations
 
-from collections.abc import Callable, Mapping
-from datetime import datetime, timedelta
-from uuid import UUID, uuid4
+from datetime import timedelta
 
 import pytest
-from tuntun_contracts.memory import MemoryAudience, MemoryReadContext, MemoryRecord
-from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlProfileExportSource
-from tuntun_core.adapters.sqlcipher.identity_repositories import _consent_from_row
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
-from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
-from tuntun_core.services.storage_time import utc_storage
 
+from tests.identity_support import task1_test_identity_keys
 from tests.integration.data_lifecycle import test_export_delete as lifecycle
-
-lifecycle_database = lifecycle.lifecycle_database
-
-
-class _ReceiptVerifier(lifecycle._DetachedChildMemoryConsentVerifier):
-    def __init__(
-        self,
-        database: lifecycle._LifecycleDatabase,
-        household_id: UUID,
-        after_verified: Callable[[int], None],
-    ) -> None:
-        super().__init__(database, household_id)
-        self._after_verified = after_verified
-
-    async def require_current(
-        self,
-        subject_id: UUID,
-        purpose: ConsentPurpose,
-        now: datetime,
-    ) -> ConsentReceipt:
-        await super().require_current(subject_id, purpose, now)
-        with self._database.engine.connect() as connection:
-            row = connection.exec_driver_sql(
-                "SELECT * FROM consent_receipts WHERE household_id=? AND subject_id=? "
-                "AND purpose=? ORDER BY created_at DESC LIMIT 1",
-                (str(self.household_id), str(subject_id), purpose.value),
-            ).one()
-        receipt = _consent_from_row(dict(row._mapping))
-        self._after_verified(self.detached_calls)
-        return receipt
-
-
-async def _child_records(
-    database: lifecycle._LifecycleDatabase,
-    count: int = 1,
-) -> tuple[UUID, UUID, UUID, tuple[MemoryRecord, ...]]:
-    household_id, guardian_id, child_id = uuid4(), uuid4(), uuid4()
-    with database.engine.begin() as connection:
-        lifecycle._insert_lifecycle_household(connection, household_id=household_id)
-        lifecycle._insert_lifecycle_subject(
-            connection,
-            household_id=household_id,
-            subject_id=guardian_id,
-            profile_class="owner",
-            version=3,
-        )
-        lifecycle._insert_lifecycle_subject(
-            connection,
-            household_id=household_id,
-            subject_id=child_id,
-            profile_class="k2",
-            guardian_id=guardian_id,
-            guardian_generation=1,
-            version=3,
-        )
-        connection.exec_driver_sql(
-            "INSERT INTO current_owner_authority "
-            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
-            (str(household_id), str(guardian_id), utc_storage(lifecycle.NOW)),
-        )
-        lifecycle._insert_child_memory_consent(
-            connection,
-            household_id=household_id,
-            child_id=child_id,
-            guardian_id=guardian_id,
-            guardian_generation=1,
+from tests.integration.memory.test_child_memory_decisions import _make_current_owner
+from tests.integration.memory.test_child_memory_projection import _approve, _statements
+from tests.integration.memory.test_child_memory_proposal_authority import (
+    _replace_consent_through_real_service,
+    child_runtime,
+)
+
+__all__ = ["child_runtime"]
+
+
+def _source(harness):
+    keys = task1_test_identity_keys()
+    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
+    with harness.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
+            (
+                crypto.seal_display_label(harness.household_id, harness.child_id, 1, "Child"),
+                str(harness.child_id),
+            ),
         )
-    records = tuple(
-        [
-            await lifecycle._create_lifecycle_memory(
-                database,
-                household_id=household_id,
-                subject_id=child_id,
-                audience=MemoryAudience.GUARDIAN_CHILD,
-            )
-            for _ in range(count)
-        ]
+    proposal = lifecycle._profile_proposal(
+        action_name="profile.export",
+        profile_id=harness.child_id,
+        household_id=harness.household_id,
+        actor_id=harness.guardian_id,
+        expected_version=1,
     )
-    return household_id, guardian_id, child_id, records
+    return SqlProfileExportSource(
+        harness.factory,
+        crypto,
+        memory_queries=harness.runtime.memory_queries,
+        clock=harness.clock,
+    ), lifecycle._auth(proposal.binding)
 
 
 @pytest.mark.asyncio
-@pytest.mark.parametrize("operation", ["body_read", "authorization"])
-@pytest.mark.parametrize("change", ["replacement", "expiry", "receipt_fields"])
-async def test_child_memory_gate_revalidates_verified_receipt(
-    lifecycle_database: lifecycle._LifecycleDatabase,
-    operation: str,
-    change: str,
-    monkeypatch: pytest.MonkeyPatch,
-) -> None:
-    household_id, guardian_id, child_id, (record,) = await _child_records(lifecycle_database)
-    clock = lifecycle._MutableClock(lifecycle.NOW)
+@pytest.mark.parametrize(
+    "change", ("unchanged", "consent", "owner_generation", "profile_version", "earlier_record")
+)
+async def test_profile_export_final_gate_revalidates_real_writer_authority(
+    child_runtime,
+    change,
+    monkeypatch,
+):
+    _make_current_owner(child_runtime)
+    first = await _approve(child_runtime)
+    second = await _approve(child_runtime)
+    source, auth = _source(child_runtime)
+    original = LocalMemoryQueryService.profile_export_projection
     changed = False
-    body_reads: list[object] = []
 
-    def change_after_verification(calls: int) -> None:
+    async def after_projection(self, **kwargs):
         nonlocal changed
-        if calls != (2 if operation == "body_read" else 1):
-            return
+        projected = await original(self, **kwargs)
+        assert {record.memory_id for record, _ in projected} == {first, second}
         changed = True
-        if change == "expiry":
-            clock.advance(timedelta(days=31))
-            return
-        with lifecycle_database.engine.begin() as connection:
-            if change == "replacement":
-                connection.exec_driver_sql(
-                    "INSERT INTO consent_receipts SELECT ?,household_id,subject_id,actor_id,"
-                    "guardian_id,guardian_generation,purpose,granted,policy_version,"
-                    "disclosure_version,commitment_key_id,receipt_hmac,?,expires_at "
-                    "FROM consent_receipts WHERE subject_id=?",
-                    (
-                        str(uuid4()),
-                        utc_storage(lifecycle.NOW + timedelta(seconds=1)),
-                        str(child_id),
-                    ),
-                )
-            else:
-                connection.exec_driver_sql(
-                    "UPDATE consent_receipts SET disclosure_version=? WHERE subject_id=?",
-                    ("changed-disclosure", str(child_id)),
-                )
-
-    from tuntun_core.adapters.sqlcipher import local_memory
-
-    original_read = local_memory._memory_row_to_record
-
-    def read_body(row: Mapping[str, object]) -> MemoryRecord:
-        body_reads.append(row["memory_id"])
-        return original_read(row)
-
-    monkeypatch.setattr(local_memory, "_memory_row_to_record", read_body)
-    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
-    try:
-        queries = LocalMemoryQueryService(
-            factory,
-            clock,
-            child_memory_consents=_ReceiptVerifier(
-                lifecycle_database,
-                household_id,
-                change_after_verification,
-            ),
-        )
-        if operation == "body_read":
-            assert (
-                await queries.query_for_profile_export(
-                    household_id=household_id,
-                    subject_id=child_id,
-                    actor_subject_id=guardian_id,
-                )
-                == ()
-            )
+        if change == "consent":
+            child_runtime.clock.current += timedelta(seconds=1)
+            await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+        elif change != "unchanged":
+            with child_runtime.engine.begin() as db:
+                if change == "owner_generation":
+                    db.exec_driver_sql(
+                        "UPDATE current_owner_authority SET owner_generation=2 WHERE "
+                        "household_id=?",
+                        (str(child_runtime.household_id),),
+                    )
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET authority_generation=2 WHERE id=?",
+                        (str(child_runtime.guardian_id),),
+                    )
+                elif change == "profile_version":
+                    db.exec_driver_sql(
+                        "UPDATE subjects SET version=2 WHERE id=?", (str(child_runtime.child_id),)
+                    )
+                else:
+                    db.exec_driver_sql(
+                        "UPDATE memory_records SET version=2 WHERE memory_id=?", (str(first),)
+                    )
+        return projected
+
+    monkeypatch.setattr(LocalMemoryQueryService, "profile_export_projection", after_projection)
+    with _statements(child_runtime) as statements:
+        if change in {"owner_generation", "profile_version"}:
+            with pytest.raises(PermissionError, match="profile_export_not_authorized"):
+                await source.export_profile(child_runtime.child_id, 1, auth)
         else:
-            assert not await queries.authorize_record_body(
-                record,
-                MemoryReadContext(household_id=household_id, actor_subject_id=guardian_id),
+            document = await source.export_profile(child_runtime.child_id, 1, auth)
+            rows = document["memories"]["records"]
+            expected = (
+                {first, second}
+                if change == "unchanged"
+                else {second}
+                if change == "earlier_record"
+                else set()
             )
-    finally:
-        await factory.aclose()
+            assert {row["memory_id"] for row in rows} == {str(value) for value in expected}
+            assert document["memories"]["redacted_record_count"] == 2 - len(expected)
     assert changed
-    assert body_reads == []
+    assert sum("content_json" in value for value in statements) == 2
 
 
 @pytest.mark.asyncio
-@pytest.mark.parametrize("change", ["owner_generation", "profile_version", "earlier_record"])
-async def test_profile_export_final_gate_revalidates_all_selected_authority(
-    lifecycle_database: lifecycle._LifecycleDatabase,
-    change: str,
-) -> None:
-    count = 2 if change == "earlier_record" else 1
-    household_id, guardian_id, child_id, records = await _child_records(lifecycle_database, count)
-    first_record = max(records, key=lambda record: str(record.memory_id))
-    changed = False
-
-    def change_after_final_verification(calls: int) -> None:
-        nonlocal changed
-        if calls != (7 if change == "earlier_record" else 4):
-            return
-        changed = True
-        with lifecycle_database.engine.begin() as connection:
-            if change == "owner_generation":
-                connection.exec_driver_sql(
-                    "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
-                    (str(household_id),),
-                )
-                connection.exec_driver_sql(
-                    "UPDATE subjects SET authority_generation=2 WHERE id=?",
-                    (str(guardian_id),),
-                )
-            elif change == "profile_version":
-                connection.exec_driver_sql(
-                    "UPDATE subjects SET version=4 WHERE id=?",
-                    (str(child_id),),
-                )
-            else:
-                connection.exec_driver_sql(
-                    "UPDATE memory_records SET version=version+1 WHERE memory_id=?",
-                    (str(first_record.memory_id),),
-                )
-
-    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
-    keys = lifecycle._task1_test_keys()
-    proposal = lifecycle._profile_proposal(
-        action_name="profile.export",
-        profile_id=child_id,
-        household_id=household_id,
-        actor_id=guardian_id,
-    )
-    try:
-        source = SqlProfileExportSource(
-            factory,
-            ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
-            memory_queries=LocalMemoryQueryService(
-                factory,
-                lifecycle._Clock(),
-                child_memory_consents=_ReceiptVerifier(
-                    lifecycle_database,
-                    household_id,
-                    change_after_final_verification,
-                ),
-            ),
-            clock=lifecycle._Clock(),
-        )
-        if change == "earlier_record":
-            document = await source.export_profile(child_id, 3, lifecycle._auth(proposal.binding))
-            assert str(first_record.memory_id) not in {
-                row["memory_id"] for row in document["memories"]["records"]
-            }
-            assert document["memories"]["redacted_record_count"] == 1
-        else:
-            with pytest.raises(PermissionError, match="profile_export_not_authorized"):
-                await source.export_profile(child_id, 3, lifecycle._auth(proposal.binding))
-    finally:
-        await factory.aclose()
-    assert changed
+async def test_profile_export_new_receipt_denies_before_body(child_runtime):
+    _make_current_owner(child_runtime)
+    await _approve(child_runtime)
+    source, auth = _source(child_runtime)
+    child_runtime.clock.current += timedelta(seconds=1)
+    await _replace_consent_through_real_service(child_runtime, child_runtime.guardian_id, 1)
+    with _statements(child_runtime) as statements:
+        document = await source.export_profile(child_runtime.child_id, 1, auth)
+    assert document["memories"]["records"] == ()
+    assert document["memories"]["redacted_record_count"] == 1
+    assert not any("content_json" in value for value in statements)

## tests/integration/data_lifecycle/test_profile_export_source_bounds.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/data_lifecycle/test_profile_export_source_bounds.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_profile_export_source_bounds.py
index 6778377..52ded86 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/data_lifecycle/test_profile_export_source_bounds.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/data_lifecycle/test_profile_export_source_bounds.py
@@ -137,21 +137,21 @@ async def test_profile_export_source_bounds_precede_decryption_and_archive_creat
     source_list: SourceList,
     cap: int,
     overflow: bool,
 ) -> None:
     household_id, profile_id = _seed_source_list(
         lifecycle_database, source_list, cap + int(overflow)
     )
     calls: list[str] = []
     original_display = ProfileCrypto.open_display_label
     original_traits = ProfileCrypto.open_traits
-    original_query = LocalMemoryQueryService.query_for_profile_export
+    original_query = LocalMemoryQueryService.profile_export_projection
     original_writer = ProfileExportTtbkWriter.write_profile_export
     documents: list[Mapping[str, object]] = []
 
     def display(self: ProfileCrypto, *args: Any, **kwargs: Any) -> str:
         calls.append("display")
         return original_display(self, *args, **kwargs)
 
     def traits(self: ProfileCrypto, *args: Any, **kwargs: Any) -> Any:
         calls.append("traits")
         return original_traits(self, *args, **kwargs)
@@ -160,21 +160,21 @@ async def test_profile_export_source_bounds_precede_decryption_and_archive_creat
         calls.append("memory-query")
         return await original_query(self, *args, **kwargs)
 
     async def writer(self: ProfileExportTtbkWriter, *args: Any, **kwargs: Any) -> Any:
         calls.append("archive")
         documents.append(kwargs["document"])
         return await original_writer(self, *args, **kwargs)
 
     monkeypatch.setattr(ProfileCrypto, "open_display_label", display)
     monkeypatch.setattr(ProfileCrypto, "open_traits", traits)
-    monkeypatch.setattr(LocalMemoryQueryService, "query_for_profile_export", query)
+    monkeypatch.setattr(LocalMemoryQueryService, "profile_export_projection", query)
     monkeypatch.setattr(ProfileExportTtbkWriter, "write_profile_export", writer)
     proposal = helpers._profile_proposal(
         action_name="profile.export",
         profile_id=profile_id,
         household_id=household_id,
         actor_id=profile_id,
     )
     parameter_verifier = ActionParameterBindingVerifier(
         helpers.PARAMETER_ROOT, key_id=helpers.PARAMETER_KEY_ID
     )

## tests/integration/memory/test_child_memory_end_to_end.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/memory/test_child_memory_end_to_end.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_end_to_end.py
index e69de29..2ce071f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/memory/test_child_memory_end_to_end.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_end_to_end.py
@@ -0,0 +1,133 @@
+from __future__ import annotations
+
+from datetime import timedelta
+
+import pytest
+from sqlalchemy import event
+from tuntun_contracts.base import Sensitivity
+from tuntun_contracts.memory import MemoryKind, MemoryQuery, MemoryReadContext
+from tuntun_core.domain.profile import ConsentPurpose
+
+from tests.integration.storage import test_child_trial_consent as consent_support
+from tests.integration.storage.conftest import MigratedDatabase, migrated_database
+from tests.integration.storage.test_owner_memory_mutations import (
+    _owner_memory_runtime,
+    _prepare,
+    _verify,
+)
+
+__all__ = ["migrated_database"]
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("profile_class", ["k2", "n1"])
+async def test_real_passkey_approved_memory_recall_keeps_original_consent_binding(
+    migrated_database: MigratedDatabase,
+    profile_class: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    async with _owner_memory_runtime(migrated_database, profile_class) as harness:
+        principal = harness.context.principal
+        intent, idempotency_key, prepared = await _prepare(harness)
+        grant = await _verify(harness, prepared, idempotency_key)
+        receipt = await harness.owner.mutations.execute(
+            harness.context, intent, idempotency_key, grant.step_up_grant_id
+        )
+        assert receipt.outcome == "executed"
+        assert prepared.prepared_review is not None
+        async with harness.factory() as uow:
+            stored_action = await harness.actions.action_proposals.reload_validated_in_uow(
+                uow, receipt.proposal_id
+            )
+            await uow.rollback()
+        assert stored_action.status == "executed"
+        assert stored_action.validated == prepared.proposal
+        evidence = stored_action.validated.draft.child_decision_evidence
+        assert evidence is not None
+        assert getattr(evidence, "original_kind", None) == prepared.prepared_review.content.kind
+        # The consumed factor's short lifetime must not become the durable
+        # memory's lifetime; the stored approval remains historical evidence.
+        recall_at = grant.expires_at + timedelta(seconds=1)
+        monkeypatch.setattr(harness.clock, "now", lambda: recall_at)
+        query = MemoryQuery(
+            household_id=principal.household_id,
+            subject_id=harness.child_id,
+            kinds=(MemoryKind.PREFERENCE,),
+            maximum_sensitivity=Sensitivity.RESTRICTED,
+            limit=6,
+        )
+        context = MemoryReadContext(
+            household_id=principal.household_id,
+            actor_subject_id=principal.subject_id,
+        )
+        (record,) = await harness.actions.memory_queries.query(query, context)
+        assert record.content == prepared.prepared_review.content
+        assert record.subject_id == harness.child_id
+        with migrated_database.engine.connect() as connection:
+            original_authority = connection.exec_driver_sql(
+                "SELECT * FROM memory_record_child_authorities WHERE memory_id=?",
+                (str(record.memory_id),),
+            ).fetchall()
+            assert len(original_authority) == 1
+            assert connection.exec_driver_sql(
+                "SELECT approval_grant_id,child_consent_receipt_id "
+                "FROM memory_record_child_authorities WHERE memory_id=?",
+                (str(record.memory_id),),
+            ).one() == (str(grant.step_up_grant_id), str(harness.consent.id))
+
+        renewed_at = harness.clock.now() + timedelta(seconds=1)
+        monkeypatch.setattr(harness.clock, "now", lambda: renewed_at)
+        replacement_command = consent_support._runtime_grant_command(
+            harness.keys,
+            household_id=principal.household_id,
+            guardian_id=principal.subject_id,
+            child_id=harness.child_id,
+            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+            expected_latest_receipt_id=harness.consent.id,
+        )
+        replacement = await harness.identity.identity_services.consents.grant(
+            replacement_command,
+            consent_support._runtime_auth(replacement_command, harness.clock.now()),
+        )
+        assert replacement.id != harness.consent.id
+        assert (
+            await harness.identity.identity_services.consents.require_current(
+                harness.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, harness.clock.now()
+            )
+            == replacement
+        )
+        body_selects: list[str] = []
+
+        def observe(
+            _connection: object,
+            _cursor: object,
+            statement: str,
+            _parameters: object,
+            _context: object,
+            _executemany: bool,
+        ) -> None:
+            normalized = " ".join(statement.lower().split())
+            if normalized.startswith("select") and "content_json" in normalized:
+                body_selects.append(normalized)
+
+        event.listen(migrated_database.engine, "before_cursor_execute", observe)
+        try:
+            records = await harness.actions.memory_queries.query(query, context)
+        finally:
+            event.remove(migrated_database.engine, "before_cursor_execute", observe)
+        assert (records, body_selects) == ((), [])
+        with migrated_database.engine.connect() as connection:
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT * FROM memory_record_child_authorities WHERE memory_id=?",
+                    (str(record.memory_id),),
+                ).fetchall()
+                == original_authority
+            )
+            assert (
+                connection.exec_driver_sql(
+                    "SELECT count(*) FROM memory_records WHERE memory_id=? AND deleted_at IS NULL",
+                    (str(record.memory_id),),
+                ).scalar_one()
+                == 1
+            )

## tests/unit/actions/test_parameter_binding.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/actions/test_parameter_binding.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/actions/test_parameter_binding.py
index e69de29..349ee8a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/actions/test_parameter_binding.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/actions/test_parameter_binding.py
@@ -0,0 +1,57 @@
+from __future__ import annotations
+
+from uuid import uuid4
+
+import pytest
+from tuntun_contracts.base import Sensitivity
+from tuntun_contracts.memory import MemoryAudience, MemoryProposalDraft, PreferenceContent
+from tuntun_core.services.actions.parameter_binding import child_memory_decision_parameters
+
+from tests.unit.actions.test_action_validator import _context, _memory_decision_draft
+
+
+@pytest.mark.parametrize("action_name", ("memory.approve", "memory.edit_approve", "memory.reject"))
+@pytest.mark.parametrize("mismatch", (False, True))
+def test_canonical_child_parameters_require_exact_original_kind(action_name, mismatch):
+    draft = _memory_decision_draft(action_name, child_evidence=True)
+    context = _context()
+    content = PreferenceContent(category="voice", key="detail", value="brief", strength_micros=1)
+    proposal = MemoryProposalDraft(
+        proposal_id=draft.proposal_id_ref,
+        schema_version="1.0",
+        operation="create",
+        household_id=context.household_id,
+        subject_id=draft.subject_id,
+        session_id=context.session_id,
+        turn_id=context.turn_id,
+        idempotency_key=uuid4(),
+        content=content,
+        audience=MemoryAudience.GUARDIAN_CHILD,
+        target_memory_id=None,
+        expected_version=None,
+        sensitivity=Sensitivity.PERSONAL,
+        confidence_micros=1,
+        reason="child claim",
+        claim_commitment=draft.parameters_commitment,
+        source_receipt_ids=(uuid4(),),
+        expires_at=draft.expires_at,
+    )
+    if mismatch:
+        draft = draft.model_copy(
+            update={
+                "child_decision_evidence": draft.child_decision_evidence.model_copy(
+                    update={"original_kind": "policy"}
+                )
+            }
+        )
+    final_content = None if action_name == "memory.reject" else draft.edited_content or content
+    if mismatch:
+        with pytest.raises(PermissionError, match="original kind"):
+            child_memory_decision_parameters(
+                draft=draft, memory_proposal=proposal, final_content=final_content
+            )
+    else:
+        parameters = child_memory_decision_parameters(
+            draft=draft, memory_proposal=proposal, final_content=final_content
+        )
+        assert parameters["child_decision_evidence"]["original_kind"] == "preference"

## tests/contract/test_v1_types_and_ports.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/contract/test_v1_types_and_ports.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_v1_types_and_ports.py
index 0395d7e..961fdc1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/contract/test_v1_types_and_ports.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_v1_types_and_ports.py
@@ -330,23 +330,29 @@ def test_every_registered_contract_model_is_strict_closed_and_frozen() -> None:
         for model in registered
         if model.model_config.get("strict") is not True
         or model.model_config.get("extra") != "forbid"
         or model.model_config.get("frozen") is not True
     }
     assert violations == {}
 
 
 def test_root_exports_registry_and_public_type_families_are_exact() -> None:
     exports = tuntun_contracts.__all__
+    registered = registered_contract_models()
     assert type(exports) is tuple
-    assert len(exports) == len(set(exports)) == 184
-    assert len(registered_contract_models()) == 132
+    assert len(exports) == len(set(exports)) == 186
+    assert len(registered) == 133
+
+    assert (
+        tuntun_contracts.ChildMemoryDecisionEvidence is action_contracts.ChildMemoryDecisionEvidence
+    )
+    assert tuntun_contracts.ChildMemoryDecisionEvidence in registered
 
     enum_names = {
         name
         for name in exports
         if isinstance(exported := getattr(tuntun_contracts, name), type)
         and issubclass(exported, Enum)
     }
     assert enum_names == {
         "AssuranceLevel",
         "EventType",

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 585e73e..02f4b00 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -110,42 +110,50 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
     reads = object.__new__(OwnerReadPorts)
     action_memory = object.__new__(ActionMemoryRuntime)
+    child_memory_consents = object()
     for name in (
         "action_provider_registry",
         "action_results",
         "action_provenance",
         "local_action_sources",
         "action_proposals",
         "action_parameter_commitments",
         "action_mutations",
     ):
         object.__setattr__(action_memory, name, object())
+    object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
     authentication = object.__new__(LocalAuthenticationService)
     relying_party = WebAuthnRelyingParty(
         rp_id="localhost",
         origin="http://localhost:8787",
         rp_name="Tuntun",
     )
     read_calls: list[dict[str, object]] = []
+    locator_calls: list[dict[str, object]] = []
+    locator = object()
 
     def build_reads(**dependencies: object) -> OwnerReadPorts:
         read_calls.append(dependencies)
         return reads
 
+    def build_locator(**dependencies: object) -> object:
+        locator_calls.append(dependencies)
+        return locator
+
     class _Coordinator:
         async def prepare(self, *args: object) -> None:
             del args
 
         async def execute(self, *args: object) -> None:
             del args
 
     class _Results:
         async def view_for_receipt(self, *args: object) -> None:
             del args
@@ -155,45 +163,49 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
 
     coordinator = _Coordinator()
     results = _Results()
     monkeypatch.setattr(
         owner_mutations,
         "require_lifecycle_external_action_provider_ready",
         lambda _: None,
     )
     monkeypatch.setattr(owner_mutations, "build_production_owner_auth_ports", lambda **_: auth)
     monkeypatch.setattr(owner_mutations, "build_owner_read_ports", build_reads)
+    monkeypatch.setattr(owner_mutations, "SqlMemoryApprovalLocatorService", build_locator)
     monkeypatch.setattr(owner_mutations, "ProfileLifecycleActionMapper", lambda **_: object())
     monkeypatch.setattr(owner_mutations, "AtomicMutationScope", lambda _: object())
     monkeypatch.setattr(owner_mutations, "MutationCoordinator", lambda **_: coordinator)
     monkeypatch.setattr(owner_mutations, "OwnerProfileExportResults", lambda **_: results)
 
     runtime = owner_mutations.build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         action_memory=action_memory,
         authentication=authentication,
         relying_party=relying_party,
     )
 
     assert runtime.auth is auth
     assert runtime.reads is reads
+    assert runtime.memory_approvals is locator
     assert len(read_calls) == 1
     assert read_calls[0] == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "auth": auth,
     }
+    assert len(locator_calls) == 1
+    assert locator_calls[0]["consents"] is child_memory_consents
 
 
 @pytest.mark.asyncio
 async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
