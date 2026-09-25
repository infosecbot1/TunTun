# child-memory-approved-path incremental review core-writer-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## packages/contracts/src/tuntun_contracts/actions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/src/tuntun_contracts/actions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/src/tuntun_contracts/actions.py
index 27cd995..bcd7a7c 100644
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
@@ -155,41 +155,66 @@ class ComponentStatusActionDraft(ActionDraftBase):
         if self.component != self.action_name.removesuffix(".status"):
             raise ValueError("status component mismatch")
         return self
 
 
 class DiagnosticActionDraft(ActionDraftBase):
     action_name: Literal["reachy.gesture_test", "offline.prompt_test"]
     registered_asset_id: Annotated[str, Field(min_length=1, max_length=128)]
 
 
+class ChildMemoryDecisionEvidence(ContractModel):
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
index 6956f76..5c1cdac 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/services/actions/parameter_binding.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/actions/parameter_binding.py
@@ -1,33 +1,71 @@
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
index e69de29..62d1740 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py
@@ -0,0 +1,410 @@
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
+        row = await uow.run_sync(lambda tx: _proposal_row(tx, command.proposal_id))
+        if (
+            row is None
+            or row["status"] != "pending"
+            or row["proposal_version"] != command.expected_version
+        ):
+            raise PermissionError("child memory proposal not pending")
+        proposal = _proposal_draft_from_row(row)
+        context = _proposal_context_from_row(row)
+        _require_child_proposal_draft(proposal)
+        if proposal.expires_at <= now:
+            raise PermissionError("child memory proposal expired")
+        child = await _load_exact_scoped_profile(uow, proposal.household_id, proposal.subject_id)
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
+            captured = _child_proposal_authority(tx, proposal.proposal_id, command.expected_version)
+            if captured is None:
+                raise PermissionError("child memory proposal authority required")
+            return captured.model_dump_json()
+
+        captured = AuthenticatedChildMemoryProposalAuthority.model_validate_json(
+            await uow.run_sync(capture_json), strict=True
+        )
+        self._commitments.require_proposal(proposal, context, captured)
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
+        ):
+            raise PermissionError("child memory proposal authority changed")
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
index 58a689e..309c881 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py
@@ -1,19 +1,20 @@
 from __future__ import annotations
 
 from collections.abc import Callable, Mapping
 from contextlib import suppress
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
     MemoryQuery,
@@ -107,27 +108,43 @@ class ChildMemoryConsentVerifierPort(Protocol):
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
@@ -281,20 +298,25 @@ class LocalMemoryProposalService:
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
index c4b8aea..90bf5a0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/core/src/tuntun_core/bootstrap/action_memory.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/action_memory.py
@@ -16,20 +16,21 @@ from tuntun_contracts.ports import ClockPort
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
     SqlMemoryBodyDecryptor,
     SqlMemoryExportProjectionPolicy,
     SqlOneTimeActionResultStore,
     SqlProfileDataDestroyer,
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
@@ -662,20 +665,34 @@ def build_sqlcipher_action_memory_runtime(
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
     )
     proposal_stager = AssistantProposalStager(
         uow_factory=async_uow_factory,
         provider_receipts=cast(
             ProviderResponseReceiptVerifierPort,

## tests/integration/memory/test_child_memory_decisions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/memory/test_child_memory_decisions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_decisions.py
index e69de29..ac5a72b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/integration/memory/test_child_memory_decisions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_decisions.py
@@ -0,0 +1,914 @@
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
+async def test_edit_and_reject_exact_results(child_runtime, decision):
+    edit = _contents(child_runtime)["preference"] if decision == "edit" else None
+    staged, grant, _, proposal = await _prepare(
+        child_runtime, edited=edit, decision="reject" if decision == "reject" else "approve"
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
+            assert (
+                "short"
+                in db.exec_driver_sql("SELECT content_json FROM memory_records").scalar_one()
+            )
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
+        "content",
+        "floor_downgrade",
+        "current_adult",
+        "wrong_grant_subject",
+    ),
+)
+async def test_changed_authority_denies_and_rolls_back_consumption(child_runtime, failure):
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
+    with pytest.raises((PermissionError, ValueError)):
+        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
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
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("kind", ("procedural", "relational", "policy"))
+async def test_owner_only_content_requires_actual_current_owner(child_runtime, kind):
+    output, output_context = await _actual_provider_output(child_runtime)
+    draft, context = await _actual_mapped_draft(child_runtime, output, output_context)
+    draft = _alter_draft(draft, content=_contents(child_runtime)[kind])
+    staged, grant, _, _ = await _prepare(child_runtime, proposal=draft, context=context)
+    with child_runtime.engine.begin() as db:
+        db.exec_driver_sql(
+            "UPDATE subjects SET profile_class='owner' WHERE id=?",
+            (str(child_runtime.guardian_id),),
+        )
+    with pytest.raises(PermissionError, match="current_owner_guardian_required"):
+        await child_runtime.runtime.action_mutations.execute(staged.proposal_id, grant)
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
index 599201e..6024284 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/schema/v1/contracts.schema.json
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/schema/v1/contracts.schema.json
@@ -553,20 +553,116 @@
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
@@ -1575,20 +1671,83 @@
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
@@ -2273,20 +2432,31 @@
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
@@ -4110,20 +4280,83 @@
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
@@ -5159,20 +5392,31 @@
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
@@ -14407,20 +14651,83 @@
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
@@ -15456,20 +15763,31 @@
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
@@ -17299,20 +17617,31 @@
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
index 04e19fe..605e184 100644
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
+    "ChildMemoryDecisionEvidence": "{\"child_consent_receipt_id\":\"00000000-0000-0000-0000-00000000007d\",\"guardian_generation\":1,\"guardian_id\":\"00000000-0000-0000-0000-00000000007c\",\"proposal_authority_commitment\":{\"algorithm\":\"HMAC-SHA-256\",\"key_id\":\"fixture-v1\",\"value_b64\":\"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\"},\"result_memory_id\":\"00000000-0000-0000-0000-00000000007e\",\"subject_authority_generation\":1,\"target_valid_until\":\"2026-08-27T00:00:00.000000Z\"}",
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
@@ -95,429 +96,443 @@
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
index 6a24b25..bb7b5ed 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -2410,20 +2410,89 @@ components:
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
@@ -3165,20 +3234,63 @@ components:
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
@@ -3648,20 +3760,25 @@ components:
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
@@ -4956,20 +5073,63 @@ components:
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
@@ -5698,20 +5858,25 @@ components:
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
@@ -12534,20 +12699,63 @@ components:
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
@@ -13276,20 +13484,25 @@ components:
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
@@ -14559,20 +14772,25 @@ components:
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
index 56b3c13..ce1c076 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -1086,20 +1086,56 @@ export interface components {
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
@@ -1603,21 +1639,45 @@ export interface components {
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
@@ -2619,20 +2679,42 @@ export interface components {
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
@@ -3067,20 +3149,22 @@ export interface components {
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
@@ -6790,20 +6874,22 @@ export interface components {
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
@@ -6883,20 +6969,42 @@ export interface components {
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
@@ -7331,20 +7439,22 @@ export interface components {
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
@@ -14485,20 +14595,22 @@ export interface components {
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
@@ -15746,20 +15858,22 @@ export interface components {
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
