# Capability-specific action-evidence composition

2026-09-25. Exact source-only production proposal for ROOT application/review.
No Python edit/import/runtime/native call, Git write, network, listener,
installed-state access or cleanup was performed. Release-ceremony composition is
deliberately unchanged; its consent dependency is a separate slice.

## Shape and invariants

Use the existing `bootstrap/action_memory.py`, not another mutually importing
bootstrap module. A frozen dataclass collects the existing concrete composition
objects; it is not a lifecycle owner or an execution provider. Two explicit
helpers compose real local authentication and action evidence respectively.

- `build_sqlcipher_action_evidence_authentication(factory, clock, keys)` invokes
  the same real `LocalAuthenticationService` constructor/key mapping as the
  production identity builder. It creates no factory, engine, original or scope.
- `build_sqlcipher_action_evidence_runtime(factory, clock, keys, *,
  authentication, budget_evidence)` accepts that exact factory-bound auth service
  or the general identity builder's existing service. It retains all existing
  real proposal/source/approval/audit/crypto/claim/receipt collaborators.
- The general builder keeps its exact `InstallationOwnedMutationScope` check and
  factory check **before** calling the narrower helper or registering anything.
  Its family/memory provider and coordinator behavior remains unchanged.
- The narrow helper registers proposals, signed receipts, then signed claims in
  the original order; real claim authority holds the supplied authentication
  object. `ProductionActionReceiptFactory` is still constructed between the
  first and second registration calls. General action-result registration still
  follows those three registrations.
- The helper returns no provider registry, executor, mutation coordinator,
  identity/enrollment service, memory service, one-time action-result store or
  cleanup method. `ActionProposalService` can still stage authentic evidence;
  therefore the object is called *action evidence*, not a read-only runtime.
- Security suppression uses the smaller composition only for its unchanged
  rollback-only real verifier. Engine/factory acquisition, error cleanup,
  candidate/secret/path checks and receipt validation are unchanged.

The return dataclass contains the common objects the remaining general builder
uses, avoiding duplicate registries/verifiers/audit/commitment instances after the
extraction. `authentication.require_uow_factory` is the existing real service's
factory-identity guard and runs before the new helper's first registration.
There is no optional authentication, authority, family allow, dummy collaborator
or tests-only import.

## Complete patch

Apply exactly this patch to the current source after ROOT review. All untouched
statements in the old common block become the body of the narrower helper; the
patch's boundary after claim registration makes that extraction unambiguous.

```diff
*** Begin Patch
*** Update File: apps/core/src/tuntun_core/bootstrap/action_memory.py
@@
 from tuntun_core.services.providers.response_receipts import (
     ProviderResponseReceiptRepository,
     ProviderResponseReceiptService,
 )
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory
 from tuntun_core.services.transactions.installation_mutation_scope import (
     InstallationOwnedMutationScope,
 )
@@
 @dataclass(frozen=True, slots=True)
+class ActionEvidenceRuntime:
+    authentication: LocalAuthenticationService
+    policy_registry: ActionRegistry
+    ids: UuidFactory
+    audit_commitments: PrivateCommitmentService
+    action_parameter_commitments: PrivateCommitmentService
+    approval_commitments: ApprovalEvidenceCommitments
+    approval_evidence: ApprovalEvidenceRepository
+    pseudonyms: ActionActorPseudonymService
+    action_commitments: ActionReceiptCommitmentService
+    action_audit: AsyncAuditLedger
+    binding_verifier: ActionBindingVerifier
+    parameter_verifier: ActionParameterBindingVerifier
+    receipt_validator: ActionReceiptValidator
+    provider_response_receipts: ProviderResponseReceiptService
+    action_provenance: ActionProposalProvenance
+    local_action_sources: AuditActionSourceReceiptService
+    action_proposals: ActionProposalService
+    action_receipts: ProductionActionReceiptFactory
+
+
+@dataclass(frozen=True, slots=True)
 class ActionMemoryRuntime:
@@
-def build_sqlcipher_action_memory_runtime(
+def build_sqlcipher_action_evidence_authentication(
+    async_uow_factory: AsyncUnitOfWorkFactory,
+    clock: ClockPort,
+    keys: Task1IdentityKeyBundle,
+) -> LocalAuthenticationService:
+    """Compose real local authentication without an identity mutation runtime."""
+    return LocalAuthenticationService(
+        cast(IdentityUnitOfWorkFactory, async_uow_factory),
+        clock,
+        ActionBindingVerifier(),
+        ActionParameterBindingVerifier(
+            keys.action_parameters.root_key,
+            key_id=keys.action_parameters.key_id,
+        ),
+        secret_root=keys.receipt.root_key,
+        secret_key_id=keys.receipt.key_id,
+        binding_root=keys.action_parameters.root_key,
+        binding_key_id=keys.action_parameters.key_id,
+    )
+
+
+def build_sqlcipher_action_evidence_runtime(
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     *,
-    identity_services: Task1IdentityMutationServices,
+    authentication: LocalAuthenticationService,
     budget_evidence: BudgetEvidenceService,
-    privacy_authority: Any | None = None,
-) -> ActionMemoryRuntime:
-    mutation_scope = identity_services.enrollment_mutations.mutation_scope
-    if type(mutation_scope) is not InstallationOwnedMutationScope:
-        raise TypeError("action_memory_installation_mutation_scope_required")
-    mutation_scope.require_uow_factory(async_uow_factory)
+) -> ActionEvidenceRuntime:
+    """Compose authenticated action evidence, without family/memory execution."""
+    authentication.require_uow_factory(async_uow_factory)
     policy_registry = ActionRegistry.default()
@@
             ActionExecutionClaimAuthorityService(
                 proposals=action_proposals,
-                authentication=cast(Any, identity_services.authentication),
+                authentication=cast(Any, authentication),
                 binding_verifier=binding_verifier,
                 receipt_validator=receipt_validator,
             ),
         )
     )
+    return ActionEvidenceRuntime(
+        authentication=authentication,
+        policy_registry=policy_registry,
+        ids=ids,
+        audit_commitments=audit_commitments,
+        action_parameter_commitments=action_parameter_commitments,
+        approval_commitments=approval_commitments,
+        approval_evidence=approval_evidence,
+        pseudonyms=pseudonyms,
+        action_commitments=action_commitments,
+        action_audit=action_audit,
+        binding_verifier=binding_verifier,
+        parameter_verifier=parameter_verifier,
+        receipt_validator=receipt_validator,
+        provider_response_receipts=provider_response_receipts,
+        action_provenance=action_provenance,
+        local_action_sources=local_sources,
+        action_proposals=action_proposals,
+        action_receipts=action_receipts,
+    )
+
+
+def build_sqlcipher_action_memory_runtime(
+    async_uow_factory: AsyncUnitOfWorkFactory,
+    clock: ClockPort,
+    keys: Task1IdentityKeyBundle,
+    *,
+    identity_services: Task1IdentityMutationServices,
+    budget_evidence: BudgetEvidenceService,
+    privacy_authority: Any | None = None,
+) -> ActionMemoryRuntime:
+    mutation_scope = identity_services.enrollment_mutations.mutation_scope
+    if type(mutation_scope) is not InstallationOwnedMutationScope:
+        raise TypeError("action_memory_installation_mutation_scope_required")
+    mutation_scope.require_uow_factory(async_uow_factory)
+    evidence = build_sqlcipher_action_evidence_runtime(
+        async_uow_factory,
+        clock,
+        keys,
+        authentication=cast(LocalAuthenticationService, identity_services.authentication),
+        budget_evidence=budget_evidence,
+    )
+    policy_registry = evidence.policy_registry
+    ids = evidence.ids
+    audit_commitments = evidence.audit_commitments
+    action_parameter_commitments = evidence.action_parameter_commitments
+    approval_commitments = evidence.approval_commitments
+    approval_evidence = evidence.approval_evidence
+    pseudonyms = evidence.pseudonyms
+    action_commitments = evidence.action_commitments
+    action_audit = evidence.action_audit
+    binding_verifier = evidence.binding_verifier
+    parameter_verifier = evidence.parameter_verifier
+    receipt_validator = evidence.receipt_validator
+    provider_response_receipts = evidence.provider_response_receipts
+    action_provenance = evidence.action_provenance
+    local_sources = evidence.local_action_sources
+    action_proposals = evidence.action_proposals
+    action_receipts = evidence.action_receipts
     action_provider_registry = ActionProviderRegistry()
@@
 __all__ = [
     "ActionActorPseudonymService",
+    "ActionEvidenceRuntime",
     "ActionMemoryRuntime",
@@
     "build_backup_external_action_provider",
+    "build_sqlcipher_action_evidence_authentication",
+    "build_sqlcipher_action_evidence_runtime",
     "build_sqlcipher_action_memory_runtime",
*** Update File: scripts/security_gate.py
@@
         from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
         from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
-        from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
-        from tuntun_core.bootstrap.container import (
-            build_task1_identity_services_container,
-            build_task1_sqlcipher_uow_factory,
+        from tuntun_core.bootstrap.action_memory import (
+            build_sqlcipher_action_evidence_authentication,
+            build_sqlcipher_action_evidence_runtime,
         )
+        from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
@@
             uow_factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
             self._uow_factory = uow_factory
-            identity = build_task1_identity_services_container(
+            authentication = build_sqlcipher_action_evidence_authentication(
                 uow_factory,
                 clock,
                 keys,
             )
-            action_memory = build_sqlcipher_action_memory_runtime(
+            action_evidence = build_sqlcipher_action_evidence_runtime(
                 uow_factory,
                 clock,
                 keys,
-                identity_services=identity.identity_services,
+                authentication=authentication,
                 budget_evidence=BudgetEvidenceService(
@@
                 proposals=cast(
                     _ActionProposalReaderPort,
-                    action_memory.action_proposals,
+                    action_evidence.action_proposals,
                 ),
                 authentication=cast(
                     _ConsumedAuthenticationReaderPort,
-                    identity.identity_services.authentication,
+                    authentication,
                 ),
*** End Patch
```

## Exact retained common construction

For review, the relocated block still creates, with unchanged key choices and
constructor arguments:

1. The default `ActionRegistry`, UUID source, audit-payload commitments and
   action-parameter commitments; approval commitments/evidence; pseudonyms,
   receipt commitments and real audit-chain ledger.
2. Real binding/parameter/receipt validators; provider response receipt service
   with the existing receipt-key, repository, usage evidence and audit objects.
3. Real action provenance under the audit-payload key; local source receipts under
   the actual audit chain/payload keys; proposal service with actual validator,
   provenance, provider/local source evidence, action-parameter encryption,
   binding verification, exact factory, real audit mapper, clock and approval
   evidence/commitments.
4. `action_repository_facades()`; `ProductionActionReceiptFactory(ids, clock)`;
   receipt facade with `ActionReceiptAuthenticator(keys.receipt...)`; claim
   facade with `ActionExecutionClaimAuthenticator(keys.receipt...)` and real
   `ActionExecutionClaimAuthorityService` using the same proposal, supplied
   authentication, binding verifier and receipt validator.

No narrower helper calls the factory. A helper invocation registers only these
three existing evidence facade groups; caller ownership and registration-before-
first-use rules remain with the existing exact factory. Duplicate/late calls
continue to be rejected by that factory rather than becoming idempotent bypasses.

The general builder's remainder—from `ActionProviderRegistry()` through its
unchanged `ActionMemoryRuntime` return—is untouched. Its aliases point to these
same instances, so histories, receipt/claim audits, child-memory commitments,
provenance, local sources and provider response receipts retain the old object
sharing. In particular the caller's existing identity authentication object is
not rebuilt by the general path.

## Verification boundary for ROOT and the parallel fixture proposal

ROOT must review/apply the complete patch and run the established scoped checks.
The companion harness proposal should prove the following without introducing
an unrelated factory/engine owner:

- General invalid/wrong-factory installation scope fails before *any* evidence
  helper/facade registration. The narrower helper does not change that guard.
- Wrong-factory authentication fails before the first evidence registration.
- Real narrow composition retains exact authentication identity, registered
  evidence facade order, cryptographic keys/validators, and actual signed
  proposal/claim/receipt/current consumed-auth checks.
- It does not instantiate/register family/memory providers, coordinator, result
  store or a second scope/factory/original. No successful fake collaborator is an
  acceptable replacement for these checks.
- General composition still shares the genuine installed mutation scope with
  its identity provider/action coordinator and preserves existing family writer
  behavior. Full direct-caller migration is not part of this patch.
- Security suppression still returns the same real verifier and preserves its
  existing candidate/binding/authority-chain/no-write/cleanup behavior. The script
  constructor's current owner lifecycle is unchanged, not newly authorized for
  arbitrary native test execution.

This proposal changes no `release_ceremony_composition.py` code, no public config
or CLI input, no installed provenance rule, no native owner policy and no family
qualification contract. No runtime pass is claimed.
