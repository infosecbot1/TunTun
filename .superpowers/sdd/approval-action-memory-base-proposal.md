# Empty identity-input view for the full producer batch — implementation proposal

> **For agentic workers:** use subagent-driven-development. This is source-only until the complete dependent producer helper/test batch and independent reviews are ready. ROOT alone applies Python and executes checks.

**Goal:** Preserve the original full identity/action-memory composition for all29 remaining ordinary-production cases, including action_authorities_installed=True, without a second factory or native owner.

**Architecture:** Add one empty-seed selection to the existing services-only input branch. Both selections retain the same exact base factory and bound ClosedEnrollmentAuthority under existing issued-install custody; only the new one omits the default owner seed. The dependent test helper installs genuine accounting, actual identity with True, and actual full action-memory runtime before the first original.

**Tech stack:** existing pytest fixture and unchanged SQLCipher/production composition; no dependency/install.

## Global constraints

- Original identity handler flag True, original 32-byte opaque owner label, original budget-evidence root/id, original five seed statements/one commit and all original27+2 oracles remain; clock epoch adaptations are explicit.
- No new native owner, factory allocation site, lease, lifecycle start/stop, alternate authority, registry reopening, production policy or finalizer behavior.
- Existing phase branches and their original owner seed remain unchanged for every existing phase value.
- Do not alter shared legacy fixture/helpers or implement pending HTTP major design.
- No deliberate legacy-native or missing-helper RED. This is a migration of existing tests, not new production behavior.

## Exact base patch against owner support06f6850f

```diff
*** Begin Patch
*** Update File: tests/owner_lockout_support.py
@@
             "search_capture_inputs",
             "identity_services_only_inputs",
+            "guest_identity_services_only_inputs",
             "snapshot_probe",
@@
-        if getattr(request, "param", "pending_action") != "guest_identity_base":
+        if getattr(request, "param", "pending_action") not in {
+            "guest_identity_base",
+            "guest_identity_services_only_inputs",
+        }:
             _seed_lockout_owner(custody, clock.now(), keys)
-        if getattr(request, "param", "pending_action") == "identity_services_only_inputs":
+        if getattr(request, "param", "pending_action") in {
+            "identity_services_only_inputs",
+            "guest_identity_services_only_inputs",
+        }:
@@
-                phase="identity_services_only_inputs",
+                phase=request.param,
*** End Patch
```

The existing branch still checks initialized solefactory identity, zero originals, open registration, no provider accounting/owner-lockout facades and empty commit signals; it constructs the same offline-fixture ClosedEnrollmentAuthority and yields the same fields. The new phase yields before the ordinary accounting/full-identity branches. The outer unchanged finalizer handles both success and partial composition on that original observed factory.

## Dependent helper and verification interface

The complete ordinary proposal must define _accepted_action_memory_production(case), require this exact new phase and zero originals/open registration, build genuine BudgetGuard via build_test_budget_guard, register the same task1_revocation_accounting_repository_facades, call build_task1_identity_container with case.scope_authority and action_authorities_installed=True, and call actual build_sqlcipher_action_memory_runtime. It must not call the allocation-owning build_test_task1_accounting_factory. Keep original BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", case.clock). Verify exact bindings/facade deltas and unchanged open registration before committing the original five-statement owner/device/session seed through one canonical original. Return a local harness, not a proxy factory/engine or narrowed runtime.

- [ ] Independent source/design review of the exact base patch and actual dependent constructors.
- [ ] Complete helper + eight ordinary definitions/27cases and separate cancellation definition/2cases, independently reviewed; no applying an incomplete phase-only witness.
- [ ] ROOT exact source/AST/import preservation checks and Ruff/format.
- [ ] ROOT supervised first witness: original exact production-composition singleton plus create/replace/delete memory facts, all using the new phase; no production.stop/native cleanup.
- [ ] ROOT exact29 batch plus prior20 accepted cases, and unchanged test_task1_identity_services_container_composes_without_provider_workers as existing-branch regression.
- [ ] Terminal runtime/source evidence and independent audit; no whole-module claim until both k2/n1 child cases are separately migrated.

The helper/ordinary/cancellation code lives in their separate complete proposal documents. This base patch alone is NOT ready for application. Its purpose is an exact independently reviewable interface, not an unexecuted success claim.
