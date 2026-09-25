# Guest-empty accepted fixture view — bounded implementation proposal

> **For ROOT:** apply and verify this proposal through the existing accepted custody workflow only. This is a source-audited proposal, not native acceptance or permission to execute another lifecycle.

**Goal:** let the ten already-selected guest consumers retain their original literal `subject_count == 0` oracle and original household/device/session seeds while using the existing issued-install `lockout_case` lifetime.

**Architecture:** an explicit `guest_identity_base` view in the existing fixture. It skips only the fixture's synthetic owner/household seed, retains the same accounting factory and complete real identity composition, and returns before canonical credential insertion and ownership reconciliation. No production changes, new factory, native owner, engine, reopen, authority fallback, family entry or grant are introduced.

**Stack:** existing pytest indirect fixture, SQLCipher accepted custody helpers, production identity builder and exact `ClosedEnrollmentAuthority(..., execution_provenance="offline_fixture")`.

## Source audit and boundary

No source blocker found for this narrow view. Runtime acceptance is still outstanding.

- `tests/integration/deploy/test_installation_ownership_lifecycle.py::_prepare` consumes the actual issued preflight and prepares the signed installation ownership intent; `_dispatch` invokes the real `storage sqlcipher-init` path against the exact issued layout. Neither creates a household or subject.
- `deploy/installation_ownership.py::initialize_installed_ownership` retains its existing positive lease, encrypted migrations, readback and signed ready publication. `adapters/sqlcipher/installation_ownership.py::seed_genesis_in_tx` updates the installation-ownership singleton to eligible; it does not create identity rows. Its history check is specifically owner history, not a substitute for the consumers' global empty-subject assertion. The fresh migration sources contain no household/subject/current-owner seed.
- `tests/owner_lockout_support.py::_seed_lockout_owner` is the explicit precomposition household, subject and current-owner writer. Only the new exact parameter skips that function. Every prior parameter and the default still execute it unchanged.
- `build_test_task1_accounting_factory` still calls the real base factory exactly once, constructs the real budget guard, and registers the same provider accounting facade. The fixture observer remains installed before dispatch/allocation and checks the actual factory receiver.
- `bootstrap/container.py::build_task1_identity_container` and its services/private builders construct dependencies, read schema/revision metadata for the capability stage, register the actual owner-lockout integrity facade and commit signals, and return. They do not provision an owner or invoke a family mutation. The revocation processor's `available` check validates the already-read capability stage; worker constructors create bookkeeping/events, not running worker tasks. Signal registration records targets without invoking them.
- `deploy/owner_lockout_scope.py::ClosedEnrollmentAuthority.__init__` checks exact layout/factory types and provenance, then binds them. `require_uow_factory` checks identity only. The enrolled-fence requirement remains in lease acquisition/validation, not construction. `InstallationOwnedMutationScope`, `OwnerLockoutFamilyQualificationGuard`, profile/enrollment constructors and recovery/local-presence constructors bind and validate dependencies without entering that lease. The guest services retain their exact factory and real signer/audit dependencies. No constructor check is weakened.
- This view intentionally leaves the installation at its actual initialized, eligible pre-enrollment state. It does not claim an enrolled fence, recovery qualification, WebAuthn issuance, current owner, or authenticated family permission. It must not be used as an alternate family writer fixture. The guest tests supply synthetic historical guest inputs and exercise the real guest service checks.
- `require_owner_observation` and `close_owner_custody` validate actual resource/release state, not presence of a seeded owner. The unchanged enclosing `finally: await _close_fixture(custody, primary)` owns teardown even when the new branch returns. There is no cleanup bypass or manual close in this patch.

## Exact fixture patch

Only modify `tests/owner_lockout_support.py` with these three hunks. No imports or other branches change.

```diff
*** Begin Patch
*** Update File: tests/owner_lockout_support.py
@@
         if phase in {
             "action_evidence",
+            "guest_identity_base",
             "identity_base",
@@
-        _seed_lockout_owner(custody, clock.now(), keys)
+        if getattr(request, "param", "pending_action") != "guest_identity_base":
+            _seed_lockout_owner(custody, clock.now(), keys)
         if getattr(request, "param", "pending_action") == "identity_services_only_inputs":
@@
         services = identity.identity_services
         assert not factory._registration_closed
         assert "owner_lockout" in factory._repository_facades
+        if getattr(request, "param", "pending_action") == "guest_identity_base":
+            # Preserve empty identity tables for the existing guest-only tests.
+            # Composition binds real authority but never enters family custody.
+            assert custody["originals"] == []
+            assert identity.uow_factory is factory
+            assert identity.identity_services is services
+            scope_authority.require_uow_factory(factory)
+            services.authentication.require_uow_factory(factory)
+            services.enrollment_mutations.mutation_scope.require_uow_factory(factory)
+            require_owner_observation(custody)
+            yield SimpleNamespace(
+                phase="guest_identity_base",
+                identity=identity,
+                services=services,
+                keys=keys,
+                clock=clock,
+                factory=factory,
+                custody=custody,
+                layout=issued_install.layout,
+                snapshot=lambda: _canonical_snapshot(factory),
+            )
+            return
         if getattr(request, "param", "pending_action") == "identity_base":
*** End Patch
```

The exact public test-view fields are `phase`, `identity`, `services`, `keys`, `clock`, `factory`, `custody`, `layout`, `snapshot`. It exposes **no** `household_id`, `owner_subject_id`, credential, qualification or enrolled fence. Existing guest setup must create its original household/device/session data. The snapshot callable uses the existing canonical tracked reader; it is not invoked during view creation. At yield, the observed factory still has no original and its registration remains open.

## ROOT-only application and verification plan

- [ ] Review this fixture delta together with the exact ten consumer replacements before application. Their original household creation must remain, not adapt to a fixture owner.
- [ ] If using a fixture-boundary RED, first apply a selected original consumer's `guest_identity_base` adaptation without the fixture patch. The current unsupported-phase assertion is the expected boundary; record terminal failure and positive accepted cleanup, not a service regression or native acceptance.
- [ ] Apply the three fixture hunks and no production change. Compare unaffected fixture prefix/branches/tail and the unchanged `finally` against the prior source. Existing `identity_base`, `action_evidence`, services-only and default lockout branches must remain byte-identical except the shared conditional that is true for all of them.
- [ ] Execute only the selected existing guest nodes through ROOT's existing bounded native-alone accepted supervisor, using the same issued-install fixture. Preserve all original literal `subject_count == 0` assertions; do not filter out the owner, subtract a fixture row, change to a per-household count, or replace the success path with a recovery deny. No new scenarios or native CLI matrix are authorized here.
- [ ] Retain actual terminal exit, cleanup/custody evidence and final source pins. Native execution must establish that the fresh guest view works with the unmodified production builders and all original guest predicates. Statics and final source review follow ROOT's existing process.

No Python/import/runtime/native/Git command was run by this proposal author. Until ROOT's selected runtime evidence and independent review exist, the new view remains a proposed boundary, not an approved or verified capability.
