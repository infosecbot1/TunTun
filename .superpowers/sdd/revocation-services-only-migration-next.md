# Services-only caller — exact accepted precomposition migration

2026-09-25. Source-only proposal, revised after ROOT explicitly selected the
precomposition branch. No Python/import/runtime/native operation, engine/factory
creation, Git operation, network, installed-state access or cleanup was
performed. ROOT alone applies Python and verifies runtime behavior.

## Verdict and preserved target

The proposed small fixture adaptation is source-supported. Preserve the exact
single target `test_task1_identity_services_container_composes_without_provider_workers`
and all eight original assertions. Do not substitute the adjacent auth-denial
test, remove the provider-facade assertion, or return a projected container.

The already-yielded `identity_base` is unsuitable: its factory contains
`provider_calls`, its full container has workers, and first-original allocation
has closed registration. Instead select a new explicit
`identity_services_only_inputs` branch inside the existing accepted fixture,
before the accounting helper is called. Construct the actual base factory once
and an exact `ClosedEnrollmentAuthority` for the existing issued layout and
`offline_fixture` provenance. Yield these uncalled inputs. Keep the actual
services-only builder invocation visible in the migrated test, adding its
required authority keyword.

## Ownership check

`_observe_owner_allocations` in `tests/fixtures/owner_lockout_custody.py` patches
the real `AsyncUnitOfWorkFactory.__init__` and `__call__`, independent of either
builder helper. For the exact observed engine it roots the receiver **before**
the real initializer allocates its executor/locks, marks successful initialization
afterward, and rejects a second factory. The existing accounting helper already
calls this same base builder; this branch chooses that inner constructor alone,
not an additional factory or a replacement owner.

The branch remains after existing issued-install preparation/dispatch,
`observe_owner_engine` and owner seeding. Native and SQLAlchemy connection
observers are already active before all those steps. The services-only builder's
existing capability-stage schema inspection uses this same observed engine and
is covered by the existing `Connection.__init__`/native capture observers; it is
not claimed to be native-free merely because no async original is allocated.

The branch yields within the same outer try/finally and returns through the
unchanged `_close_fixture`/`close_owner_custody`. That cleanup permits an empty
original list, still checks real native observation, shuts down the exact rooted
factory, verifies its closed/quarantine/owner/lock state, disposes the observed
engine, and retains on incomplete cleanup. No manual close, no-op-close wrapper,
reopen, transfer, second engine, fixture-global lifetime change or cleanup bypass
is added.

`ClosedEnrollmentAuthority` construction requires the exact real factory/layout
and binds their identity; it does not issue permission or acquire a lease.
The test constructs the real services graph without opening its mutation scope.
No enrolled-fence/qualification, authenticated action or successful family write
is invented or claimed. This matches the existing fixture's authority-before-
first-original composition ordering.

## Complete narrow patch

```diff
*** Begin Patch
*** Update File: tests/owner_lockout_support.py
@@
-from tuntun_core.bootstrap.container import build_task1_identity_container
+from tuntun_core.bootstrap.container import (
+    build_task1_identity_container,
+    build_task1_sqlcipher_uow_factory,
+)
@@
         if phase in {
             "action_evidence",
             "identity_base",
+            "identity_services_only_inputs",
             "snapshot_probe",
@@
         _seed_lockout_owner(custody, clock.now(), keys)
+        if getattr(request, "param", "pending_action") == "identity_services_only_inputs":
+            # Choose the sole factory's base construction before any accounting
+            # facade, worker composition, or original allocation.
+            factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+            assert custody["factory"] is factory and custody["factory_initialized"]
+            assert custody["originals"] == [] and not factory._registration_closed
+            assert "provider_calls" not in factory._repository_facades
+            assert "owner_lockout" not in factory._repository_facades
+            assert factory._commit_signals == {}
+            scope_authority = ClosedEnrollmentAuthority(
+                issued_install.layout, factory, execution_provenance="offline_fixture"
+            )
+            scope_authority.require_uow_factory(factory)
+            require_owner_observation(custody)
+            yield SimpleNamespace(
+                phase="identity_services_only_inputs",
+                factory=factory,
+                clock=clock,
+                keys=keys,
+                scope_authority=scope_authority,
+                custody=custody,
+            )
+            return
         factory, guard = build_test_task1_accounting_factory(engine, clock, keys)
*** Update File: tests/integration/identity/test_subject_revocation_handlers.py
@@
 from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
 
+from tests.fixtures.owner_lockout_custody import require_owner_observation
 from tests.identity_support import (
@@
 from tests.integration.actions.test_external_execution import (
     head_sqlcipher_engine as head_sqlcipher_engine,
 )
 
+pytest_plugins = ("tests.owner_lockout_support",)
+
 EXPECTED_HANDLER_TYPES = {
@@
+@pytest.mark.parametrize("lockout_case", ["identity_services_only_inputs"], indirect=True)
 def test_task1_identity_services_container_composes_without_provider_workers(
-    migrated_sqlcipher_engine,
-    clock,
+    lockout_case,
 ) -> None:
-    keys = _task1_test_keys()
-    uow_factory = build_task1_sqlcipher_uow_factory(
-        migrated_sqlcipher_engine.engine,
-        clock,
-        keys,
-    )
+    case = lockout_case
+    assert case.phase == "identity_services_only_inputs"
+    uow_factory = case.factory
+    assert case.custody["factory"] is uow_factory
+    assert case.custody["originals"] == [] and not uow_factory._registration_closed
+    assert "provider_calls" not in uow_factory._repository_facades
+    assert "owner_lockout" not in uow_factory._repository_facades
+    assert uow_factory._commit_signals == {}
+    before_facades = set(uow_factory._repository_facades)
+    case.scope_authority.require_uow_factory(uow_factory)
+    require_owner_observation(case.custody)
 
-    services = build_task1_identity_services_container(uow_factory, clock, keys)
+    services = build_task1_identity_services_container(
+        uow_factory,
+        case.clock,
+        case.keys,
+        owner_lockout_authority=case.scope_authority,
+    )
 
     assert services.identity_services.authentication is not None
     assert services.identity_services.policy is not None
     assert services.identity_services.consents is not None
     assert services.identity_services.enrollments is not None
     assert services.subject_revocation_cascade is not None
     assert set(services.transactional_subject_revocation_handlers)
     assert "provider_calls" not in uow_factory._repository_facades
     assert not hasattr(services, "revocation_worker")
+    assert services.uow_factory is uow_factory
+    services.identity_services.authentication.require_uow_factory(uow_factory)
+    scope = services.identity_services.enrollment_mutations.mutation_scope
+    scope.require_uow_factory(uow_factory)
+    assert scope._installation_authority is case.scope_authority
+    assert set(uow_factory._repository_facades) - before_facades == {"owner_lockout"}
+    assert uow_factory._commit_signals == {}
+    assert case.custody["factory"] is uow_factory
+    assert case.custody["originals"] == [] and not uow_factory._registration_closed
+    require_owner_observation(case.custody)
*** End Patch
```

## Verification handoff and accounting

One existing test case is migrated; no parameter matrix or additional case is
created. All other tests and module fixture dependencies remain unchanged. The
test stays synchronous because it exercises synchronous composition only; the
existing `pytest_asyncio.fixture` owns its async setup/teardown. It does not create
an event loop or bind a factory loop through an original. ROOT must verify that
single selected node and accepted teardown under the existing native envelope;
this source review is not runtime evidence. Do not collect the whole legacy
revocation module as part of this slice.

The original `migrated_sqlcipher_engine` dependency is actually a plain
`sqlite+pysqlite` migration fixture; it and the in-memory `clock` fixture are
removed from this target only. The new case deliberately uses accepted native
setup/schema inspection, so label it accepted-custody constructor evidence, not
a no-native unit test or native mutation/lease proof.

Expected behavioral evidence is the real services-only return, all eight
unchanged original predicates, the sole original-free factory, exactly one new
owner-lockout facade, no provider facade and no worker commit signals. Physical
release remains the accepted fixture's real cleanup obligation. No whole-suite,
revocation-handler execution, consent mutation, family qualification, installed
or home acceptance follows.

The textual services-only call intentionally remains in the original test. After
successful application/verification it is one **migrated accepted** services-only
expression, not an eliminated expression. Update outstanding-call accounting by
classifying that existing call as covered; do not claim the source search has
zero services-only matches. The adjacent denial test is not changed or substituted.
