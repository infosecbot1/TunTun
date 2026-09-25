# Owner lockout family builder activation: exact proposed source delta

2026-09-25. SOURCE-ONLY proposal. No Python files changed and no Python, imports,
native calls, tests, Git writes, network, installed state, or credentials used.
ROOT applies and verifies this together with the required writer delta. The
patches below contain concrete source, not replacement algorithms or placeholders.

## Production and public/private builders

The concrete authority is required at both public identity composition entry
points. Its protocol cast preserves the same object and raw factory identity;
it does not wrap or reconstruct either. Production obtains the layout from the
existing account-home resolver and cross-checks root, data, and database against
the selected application paths. It never infers a path from the engine URL.

```diff
*** Begin Patch
*** Update File: apps/core/src/tuntun_core/bootstrap/container.py
@@
 from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
     owner_auth_repository_facades,
 )
+from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
+    OwnerLockoutFactorVerifier,
+)
@@
 from tuntun_core.config.paths import ApplicationPaths
+from tuntun_core.deploy.lifecycle import ReleaseLayout, owner_home
+from tuntun_core.deploy.owner_lockout_scope import ClosedEnrollmentAuthority
@@
 from tuntun_core.services.auth.local import (
     ActionAuthoritySubjectRevocationHandler,
     LocalAuthenticationService,
 )
+from tuntun_core.services.auth.local_presence import LocalPresenceKeychainAuthority
+from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
+from tuntun_core.services.auth.owner_lockout_family import OwnerLockoutFamilyQualificationGuard
+from tuntun_core.services.auth.owner_lockout_ports import (
+    ClosedEnrollmentAuthority as ClosedEnrollmentAuthorityPort,
+)
+from tuntun_core.services.auth.owner_lockout_ports import OwnerLockoutUnitOfWorkFactory
+from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutRecordAuthenticator
@@
     IdentityAuditLedger,
-    IdentityUnitOfWorkContextFactory,
     PrivateCommitmentService,
-    SqlIdentityMutationScope,
@@
+from tuntun_core.services.transactions.installation_mutation_scope import (
+    InstallationOwnedMutationScope,
+)
 from tuntun_core.services.transactions.protocols import (
@@
         if configured_state_root != application_paths.data:
             raise ValueError("production_state_root_application_paths_mismatch")
+        installation_layout = ReleaseLayout.for_home(owner_home())
+        if (
+            installation_layout.root != application_paths.root
+            or installation_layout.data != application_paths.data
+            or installation_layout.database
+            != configured_state_root / _PRODUCTION_DATABASE_NAME
+        ):
+            raise ValueError("production_owner_lockout_layout_mismatch")
+        owner_lockout_authority = ClosedEnrollmentAuthority(
+            installation_layout,
+            sqlcipher_uow_factory,
+            execution_provenance="installed_intact",
+        )
         provider_defaults = load_provider_defaults(provider_defaults_path)
@@
             task1_identity = build_task1_identity_container(
                 sqlcipher_uow_factory,
                 clock,
                 task1_keys,
+                owner_lockout_authority=owner_lockout_authority,
                 budget_guard=budget_guard,
@@
 def _build_task1_identity_services(
@@
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
+    *,
+    owner_lockout_authority: ClosedEnrollmentAuthority,
     privacy_authority: Any | None = None,
 ) -> Task1IdentityMutationServices:
-    mutation_scope = SqlIdentityMutationScope(
-        cast(IdentityUnitOfWorkContextFactory, async_uow_factory)
+    owner_lockout_factory = cast(OwnerLockoutUnitOfWorkFactory, async_uow_factory)
+    mutation_scope = InstallationOwnedMutationScope(
+        owner_lockout_factory,
+        cast(ClosedEnrollmentAuthorityPort, owner_lockout_authority),
+    )
+    lockout_family = OwnerLockoutFamilyQualificationGuard(
+        owner_lockout_factory, mutation_scope, clock
     )
@@
         clock,
         SqlEnrollmentActionOwnershipBoundary(),
+        lockout_family=lockout_family,
         privacy_authority=privacy_authority,
@@
         binding_verifier,
         clock,
+        lockout_family=lockout_family,
     )
     authentication = LocalAuthenticationService(
@@
         binding_key_id=keys.action_parameters.key_id,
     )
+    owner_lockout_factors = OwnerLockoutFactorVerifier(
+        authentication,
+        LocalPresenceKeychainAuthority(
+            keys.receipt.root_key, key_id=keys.receipt.key_id
+        ),
+        AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock),
+        audit_root=keys.audit_payload.root_key,
+        audit_key_id=keys.audit_payload.key_id,
+    )
+    owner_lockout_factors.require_uow_factory(async_uow_factory)
+    owner_lockout_facade = owner_auth_repository_facades(
+        owner_lockout_authenticator=OwnerLockoutRecordAuthenticator(
+            PrivateCommitmentService(keys.action_parameters)
+        ),
+        owner_lockout_challenges=OwnerLockoutChallengeVerifier(
+            binding_root=keys.action_parameters.root_key,
+            binding_key_id=keys.action_parameters.key_id,
+        ),
+        owner_lockout_factors=owner_lockout_factors,
+    )["owner_lockout"]
+    async_uow_factory.register_repository_facades({"owner_lockout": owner_lockout_facade})
     local_presence = build_local_presence_service(
@@
 def build_task1_identity_services_container(
@@
     keys: Task1IdentityKeyBundle,
     *,
+    owner_lockout_authority: ClosedEnrollmentAuthority,
     capability_stage: CapabilityStagePort | None = None,
@@
 ) -> Task1IdentityServicesContainer:
+    if type(owner_lockout_authority) is not ClosedEnrollmentAuthority:
+        raise TypeError("task1_owner_lockout_authority_required")
+    owner_lockout_authority.require_uow_factory(async_uow_factory)
     base_required = TASK1_REQUIRED_IDENTITY_REPOSITORY_FACADES - {"provider_calls"}
@@
         runtime_clock,
         keys,
+        owner_lockout_authority=owner_lockout_authority,
         privacy_authority=privacy_authority,
@@
 def build_task1_identity_container(
@@
     keys: Task1IdentityKeyBundle,
     *,
+    owner_lockout_authority: ClosedEnrollmentAuthority,
     budget_guard: BudgetGuard,
@@
     services = build_task1_identity_services_container(
         async_uow_factory,
         clock,
         keys,
+        owner_lockout_authority=owner_lockout_authority,
         capability_stage=capability_stage,
*** End Patch
```

`Task1CapabilityStage.from_uow_factory` performs its existing synchronous schema
inspection, but does not call the raw factory. Consequently facade registration
remains open at this insertion. No original is allocated by scope, guard, or
factor construction. Registering just `owner_lockout` avoids duplicate ordinary
auth repository names. The production recovery producer is outside this bounded
family-builder wiring change; its existing constructor is unchanged.

## Production action coordinator shares the exposed identity scope

The enrollment coordinator's public property returns the general mutation scope
protocol, so narrow it with an exact type check before checking raw factory
identity. This rejects accidental plain scopes and checks before registering any
action facades. Keep the existing action coordinator's `cast(Any, ...)` for its
action UoW protocol projection.

```diff
*** Begin Patch
*** Update File: apps/core/src/tuntun_core/bootstrap/action_memory.py
@@
-from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
+from tuntun_core.services.transactions.installation_mutation_scope import (
+    InstallationOwnedMutationScope,
+)
@@
 ) -> ActionMemoryRuntime:
+    mutation_scope = identity_services.enrollment_mutations.mutation_scope
+    if type(mutation_scope) is not InstallationOwnedMutationScope:
+        raise TypeError("action_memory_installation_mutation_scope_required")
+    mutation_scope.require_uow_factory(async_uow_factory)
     policy_registry = ActionRegistry.default()
@@
-        mutation_scope=cast(Any, AtomicMutationScope(async_uow_factory)),
+        mutation_scope=cast(Any, mutation_scope),
*** End Patch
```

## Accepted isolated fixture activation

Create its same concrete authority earlier with the already-issued layout and
fixed offline provenance. The authority constructor performs no closed-enrollment
read, so reconciliation retains its existing lifecycle position. Keep the fixture
authenticator for assertions and row producers; do not preserve the duplicate
facade registration. Before/after assertions below directly enforce the builder
registration boundary inside the accepted fixture, without new native factories
or forged qualification records.

```diff
*** Begin Patch
*** Update File: tests/owner_lockout_support.py
@@
 from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
     SqlWebAuthnCredentialRepository,
-    owner_auth_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
-    OwnerLockoutFactorVerifier,
     SqlOwnerLockoutRepository,
 )
@@
 from tuntun_core.services.auth.local_presence import (
     LocalConsoleObservation,
-    LocalPresenceKeychainAuthority,
     LocalPresenceReceipt,
 )
@@
-from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
@@
 from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
+from tuntun_core.services.actions.providers.identity import IdentityLocalActionProvider
@@
     endpoint = _SyntheticActionEndpoint(factory, clock)
     providers = ActionProviderRegistry()
     providers.register_external(endpoint, replay_policy="deny")
     ids = UuidFactory()
+    providers.register_local(
+        IdentityLocalActionProvider(
+            services.enrollments, ProductionActionReceiptFactory(ids, clock)
+        )
+    )
+    mutation_scope = services.enrollment_mutations.mutation_scope
+    mutation_scope.require_uow_factory(factory)
@@
-        mutation_scope=AtomicMutationScope(factory),
+        mutation_scope=mutation_scope,
@@
         factory, guard = build_test_task1_accounting_factory(engine, clock, keys)
         assert custody["factory"] is factory and custody["factory_initialized"]
+        scope_authority = ClosedEnrollmentAuthority(
+            issued_install.layout, factory, execution_provenance="offline_fixture"
+        )
+        assert not factory._registration_closed
+        assert "owner_lockout" not in factory._repository_facades
         services = build_task1_identity_container(
-            factory, clock, keys, budget_guard=guard
+            factory,
+            clock,
+            keys,
+            owner_lockout_authority=scope_authority,
+            budget_guard=guard,
         ).identity_services
+        assert not factory._registration_closed
+        assert "owner_lockout" in factory._repository_facades
         authenticator = OwnerLockoutRecordAuthenticator(
             PrivateCommitmentService(keys.action_parameters)
         )
         audit_chain = AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)
         actions = _compose_action_surfaces(factory, services, clock, keys, audit_chain)
-        factors = OwnerLockoutFactorVerifier(
-            services.authentication,
-            LocalPresenceKeychainAuthority(keys.receipt.root_key, key_id=keys.receipt.key_id),
-            audit_chain,
-            audit_root=keys.audit_payload.root_key,
-            audit_key_id=keys.audit_payload.key_id,
-        )
-        factors.require_uow_factory(factory)
-        facade = owner_auth_repository_facades(
-            owner_lockout_authenticator=authenticator,
-            owner_lockout_challenges=OwnerLockoutChallengeVerifier(
-                binding_root=keys.action_parameters.root_key,
-                binding_key_id=keys.action_parameters.key_id,
-            ),
-            owner_lockout_factors=factors,
-        )["owner_lockout"]
-        factory.register_repository_facades({"owner_lockout": facade})
@@
         fence = require_installation_fenced(issued_install.layout.database)
         assert fence.reason == "enrolled" and fence.first_operation_id == str(old.id)
-        scope_authority = ClosedEnrollmentAuthority(
-            issued_install.layout, factory, execution_provenance="offline_fixture"
-        )
         services = replace(
*** End Patch
```

Remove the fixture-only `LocalPresenceKeychainAuthority` import: its only use
moves into the production builder. Retain the `AtomicMutationScope` import:
the independent owner mutation mapper at line
814 still needs it and does not route family creation/enrollment. The companion
family-custody test proposal adds `actions=actions` and its prepared display
cipher to the `reservation_inputs` SimpleNamespace (the ordinary `LockoutCase`
already exposes actions).

## Minimal builder wiring tests

Add the following complete file as
`tests/integration/storage/test_owner_lockout_family_builder.py`. The first test
checks all public/private signatures. The second uses the accepted fixture only:
the fixture's added assertions prove builder installation occurred before first
factory allocation, and this test inspects the genuinely bound repository's
integrity triple through the accepted `owner_original` helper. It claims wiring,
not successful qualification or family writer acceptance; those are companion
genuine lifecycle tests.

```python
from __future__ import annotations

import inspect

import pytest
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    OwnerLockoutFactorVerifier,
    SqlOwnerLockoutRepository,
)
from tuntun_core.bootstrap.container import (
    _build_task1_identity_services,
    build_task1_identity_container,
    build_task1_identity_services_container,
)
from tuntun_core.services.audit.ledger import AuditLedger
from tuntun_core.services.auth.local_presence import LocalPresenceKeychainAuthority
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_family import OwnerLockoutFamilyQualificationGuard
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutRecordAuthenticator
from tuntun_core.services.transactions.installation_mutation_scope import (
    InstallationOwnedMutationScope,
)

from tests.fixtures.owner_lockout_custody import owner_original
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)


@pytest.mark.parametrize(
    "builder",
    [
        build_task1_identity_container,
        build_task1_identity_services_container,
        _build_task1_identity_services,
    ],
)
def test_identity_builders_require_explicit_lockout_authority(builder):
    parameter = inspect.signature(builder).parameters["owner_lockout_authority"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_accepted_builder_shares_scope_and_real_integrity_facade(lockout_case):
    case = lockout_case
    services = case.services
    scope = services.enrollment_mutations.mutation_scope
    assert type(scope) is InstallationOwnedMutationScope
    scope.require_uow_factory(case.factory)
    assert scope._installation_authority is case.scope_authority
    assert services.profiles._scope is scope
    assert services.enrollments._scope is scope
    assert services.consents._scope is scope
    assert services.mutations._scope is scope
    assert case.actions.coordinator._scope is scope
    guard = services.profiles._lockout_family
    assert type(guard) is OwnerLockoutFamilyQualificationGuard
    assert services.enrollments._lockout_family is guard
    assert guard._custody is scope
    assert guard._clock is services.profiles._clock
    assert guard._clock is services.enrollments._clock
    guard.require_uow_factory(case.factory)
    with pytest.raises(TypeError, match="owner_lockout_factory_mismatch"):
        guard.require_uow_factory(object())
    with pytest.raises(TypeError, match="owner_lockout_scope_factory_mismatch"):
        scope.require_uow_factory(object())

    async def observe():
        async with owner_original(case.factory) as original:
            repository = original.owner_lockout
            assert type(repository) is SqlOwnerLockoutRepository
            assert type(repository._authenticator) is OwnerLockoutRecordAuthenticator
            assert type(repository._challenges) is OwnerLockoutChallengeVerifier
            factors = repository._factors
            assert type(factors) is OwnerLockoutFactorVerifier
            assert factors.authentication is services.authentication
            assert type(factors.presence) is LocalPresenceKeychainAuthority
            assert type(factors.audit_chain) is AuditLedger
            factors.require_uow_factory(case.factory)
        assert original.terminal_release_complete

    await _canonical_await(case.factory, observe())
```

## Required caller migration and verification boundary

The inventory's 107 full-builder calls in 29 test files plus one direct
services-builder caller remain an explicit migration obligation. This proposal
does not make them silently optional and does not create arbitrary installed
layouts for their engines. Accepted owner fixture callers pass its exact real
offline authority. Legacy uninstalled positive family tests need deliberate
isolated fixture conversion; negative-only or pure writer harnesses require
explicit rejecting guard composition as specified by the writer proposal.
ROOT must finish/reconcile that migration before claiming full-suite activation.

ROOT should verify imports/types/style and execute the accepted fixture's builder
test plus genuine family entry tests under the existing native custody workflow.
No new test engine helper, installed database path, provenance override, late
facade rebuild, mocked qualification, or replacement qualification producer is
introduced here. Existing external action endpoint completion retains its real
coordinator writer release boundary.
