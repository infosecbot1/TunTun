# child-memory-approved-path incremental review assurance-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
index 57c1bc8..46a22f5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/actions/test_action_validator.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/actions/test_action_validator.py
@@ -1,20 +1,25 @@
 from __future__ import annotations
 
 from datetime import UTC, datetime, timedelta
 from types import SimpleNamespace
+from typing import Literal
 from uuid import UUID, uuid4
 
 import pytest
-from tuntun_contracts.actions import TimerCreateActionDraft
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
@@ -51,20 +56,67 @@ def _draft(**updates) -> TimerCreateActionDraft:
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
@@ -117,20 +169,66 @@ def test_validator_rejects_constructed_model_with_missing_required_field() -> No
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
