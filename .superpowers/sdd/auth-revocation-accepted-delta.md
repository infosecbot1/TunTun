# Accepted Local-Authority Revocation Test Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. ROOT alone applies Python changes and performs runtime validation; this artifact is a source-only proposal.

**Goal:** Migrate the one existing local-authority revocation integration case onto `lockout_case[identity_base]`, retaining its actual authentication flow, four exact closed-row assertions, and consumed-grant denial.

**Architecture:** Reuse the accepted fixture's existing full identity container, authentication service, keys, clock, household/current owner, factory, and custody. Run the original service sequence in one tracked canonical worker; perform explicit caller-owned transactions using `owner_original` and the readback using `_canonical_sql`. The fixture remains the sole closer.

**Tech Stack:** Existing pytest-asyncio integration test, real `LocalAuthenticationService`, real offline `LocalCredentialBootstrapService`, current SQLCipher repositories and accepted owner-custody fixture.

## Global Constraints

- Modify only `tests/integration/identity/test_local_authentication.py`, limited to its imports/plugin declaration and `test_subject_revocation_closes_local_auth_authorities`.
- No production or fixture changes; no new test cases, owners, engines, factories, authority objects, fake grants/principals, or family qualification.
- Retain `_binding` and `_bootstrap` unchanged. The passkey secret remains the existing test-only local-secret bootstrap input; this does not claim a WebAuthn ceremony or recovery qualification.
- ROOT alone edits Python and runs any Python/import/pytest/static/native operation. This author has run none.
- Keep all unrelated tests and their existing fixture dependencies unchanged. Do not run the legacy whole module as part of this bounded slice.
- The existing accepted fixture owns factory and engine closure; do not add an `aclose`, alternate closer, or manual cleanup.

## Task 1: Migrate the one actual revocation case

**Files:**

- Modify: `tests/integration/identity/test_local_authentication.py`.
- Selected test: `tests/integration/identity/test_local_authentication.py::test_subject_revocation_closes_local_auth_authorities[identity_base]`.

**Interfaces:**

- `lockout_case[identity_base]` supplies `identity`, `services`, `keys`, `clock`, `factory`, `custody`, `household_id`, and `owner_subject_id` before this test runs.
- `_canonical_await(factory, coroutine)` tracks and settles the one real worker, checking its originals have released.
- `owner_original(factory)` retains each exact allocated original through exit and verified positive close, including the denial/rollback path.
- `_canonical_sql(factory, operation)` runs the read operation in an owned original, rolls back its read transaction, and checks terminal release. It is awaited inside the same tracked worker; no extra worker or native owner is introduced.
- `case.identity.transactional_subject_revocation_handlers["action_authorities"]` is the actual already-composed handler. Its existing SQL closure collaborator does not require an action-runtime facade.

- [ ] ROOT/reviewer compares the exact patch below against fresh source and confirms the preserved oracles listed after it. There is no need or authorization to execute the old independent-owner node to manufacture a migration RED result.
- [ ] ROOT applies this complete test-only patch.
- [ ] ROOT performs the selected-node validation in the repository's already-approved runtime environment. The command below selects one parametrized case, not the other legacy native tests in this file:

```bash
pytest 'tests/integration/identity/test_local_authentication.py::test_subject_revocation_closes_local_auth_authorities[identity_base]' -q
```

Expected after migration: one selected case passes, including fixture custody finalization. This is an expectation, not an executed result.

- [ ] ROOT source/static-checks the touched file, verifies its sole named full-builder expression is removed, and records the actual validation result. Do not interpret this single-node result as acceptance of the rest of the file.

## Complete apply_patch-style delta

The patch removes the only references to `build_task1_identity_container` and the imported `migrated_database` fixture in this file. `build_test_task1_accounting_factory` and all other existing imports remain because unrelated tests still use them. The indirect marker is on this test only; the plugin declaration merely makes the existing fixture available.

```diff
*** Begin Patch
*** Update File: tests/integration/identity/test_local_authentication.py
@@
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
 from tuntun_core.adapters.sqlcipher.foundation_0001 import FOUNDATION_0001_METADATA
-from tuntun_core.bootstrap.container import (
-    build_task1_identity_container,
-)
 from tuntun_core.services.auth import local as local_auth_module
@@
 from tests.identity_support import (
     build_test_local_authentication,
     build_test_task1_accounting_factory,
     task1_test_identity_keys,
 )
-from tests.integration.storage.conftest import migrated_database as migrated_database
+from tests.owner_lockout_support import _canonical_await, _canonical_sql
+
+pytest_plugins = ("tests.owner_lockout_support",)
 
 _OWNER_PASSKEY_SECRET = "owner-passkey-fixture-0123456789abcdef0123456789abcdef"
@@
 @pytest.mark.asyncio
+@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
 async def test_subject_revocation_closes_local_auth_authorities(
-    migrated_database,
-    clock,
+    lockout_case,
 ) -> None:
-    keys = task1_test_identity_keys()
-    household_id = uuid4()
-    owner_id = uuid4()
-    now = clock.now()
-    _seed_subject(
-        migrated_database.engine,
-        household_id=household_id,
-        subject_id=owner_id,
-        profile_class="owner",
-        now=now,
-    )
-    uow_factory, uow_factory_budget_guard = build_test_task1_accounting_factory(
-        migrated_database.engine,
-        clock,
-        keys,
-    )
-    try:
-        container = build_task1_identity_container(
-            uow_factory,
-            clock,
-            keys,
-            budget_guard=uow_factory_budget_guard,
-        )
-        auth = container.identity_services.authentication
+    case = lockout_case
+    assert case.phase == "identity_base"
+    container = case.identity
+    assert container.identity_services is case.services
+    auth = case.services.authentication
+    uow_factory = case.factory
+    assert case.custody["factory"] is uow_factory
+    auth.require_uow_factory(uow_factory)
+    keys = case.keys
+    household_id = case.household_id
+    owner_id = case.owner_subject_id
+    now = case.clock.now()
+
+    async def exercise() -> None:
+        # Existing offline local-secret flow, not WebAuthn/recovery qualification.
         await _bootstrap(auth).provision_credential(
             household_id=household_id,
             subject_id=owner_id,
             factor="passkey",
             capability="owner_admin",
             secret=_OWNER_PASSKEY_SECRET,
@@
         principal = await auth.open_local_admin_session(
             session_grant.grant_id,
             session_binding,
             access_mode="loopback",
         )
 
-        async with uow_factory() as uow:
+        async with owner_original(uow_factory) as uow:
             await container.transactional_subject_revocation_handlers[
                 "action_authorities"
             ].revoke_in_uow(
                 uow,
                 household_id=household_id,
                 subject_id=owner_id,
                 through_generation=2,
                 reason="profile_revoked",
                 now=now,
             )
             await uow.commit()
 
-        with migrated_database.engine.connect() as connection:
-            credential = connection.exec_driver_sql(
+        def read_closed_authorities(tx):
+            credential = tx.exec_driver_sql(
                 "SELECT active,revoked_at FROM auth_credentials WHERE subject_id=?",
                 (str(owner_id),),
             ).one()
-            challenge = connection.exec_driver_sql(
+            challenge = tx.exec_driver_sql(
                 "SELECT state,verified_at FROM authentication_challenges WHERE id=?",
                 (str(open_challenge.challenge_id),),
             ).one()
-            grant = connection.exec_driver_sql(
+            grant = tx.exec_driver_sql(
                 "SELECT consumed_at FROM authentication_grants WHERE id=?",
                 (str(unconsumed_grant.grant_id),),
             ).one()
-            session = connection.exec_driver_sql(
+            session = tx.exec_driver_sql(
                 "SELECT revoked_at FROM admin_sessions WHERE id=?",
                 (str(principal.admin_session_id),),
             ).one()
+            return tuple(credential), tuple(challenge), tuple(grant), tuple(session)
+
+        credential, challenge, grant, session = await _canonical_sql(
+            uow_factory, read_closed_authorities
+        )
 
         assert tuple(credential) == (0, utc_storage(now))
         assert tuple(challenge) == ("expired", utc_storage(now))
         assert grant[0] == utc_storage(now)
         assert session[0] == utc_storage(now)
-        async with uow_factory() as uow:
+        async with owner_original(uow_factory) as uow:
             with pytest.raises(PermissionError, match="auth_grant_already_consumed"):
                 await auth.consume_in_uow(uow, unconsumed_grant.grant_id, grant_binding)
             await uow.rollback()
-    finally:
-        await uow_factory.aclose()
+
+    await _canonical_await(uow_factory, exercise())
 
 
 def _bootstrap(auth: object) -> LocalCredentialBootstrapService:
*** End Patch
```

## Preserved predicates and source/API audit

The full unchanged middle of the original test remains between the two displayed contextual hunks. There are no omissions requiring implementation decisions:

1. `_bootstrap(auth).provision_credential` remains real, using the original factor, capability, and `_OWNER_PASSKEY_SECRET`.
2. `_binding` still creates exact HMAC-bound action parameters from the real accepted keys. `timer.cancel` retains a random timer resource ID, `{"reason": "subject revoked"}`, and `PASSKEY_VERIFIED`; its challenge stays open.
3. `timer.create` retains a random timer resource ID, `{"duration_seconds": 300, "label": "tea"}`, `CONFIRMED`, the actual `CONFIRM` verification, and `occurred_at=now`; its grant remains unconsumed until the revocation handler closes it.
4. `access.change` retains resource type `access`, ID `None`, `{"access_mode": "loopback", "expected_access_version": 1}`, actual passkey challenge/verification, and actual `open_local_admin_session(..., access_mode="loopback")`. No synthetic principal or grant replaces these calls.
5. The actual transactional `action_authorities` handler still receives `through_generation=2`, `reason="profile_revoked"`, and `now` in the same committed original.
6. The exact SQL predicates remain unchanged. The read materializes all four rows as tuples before the read original exits. The four assertion lines remain verbatim, including `utc_storage(now)` and challenge state `expired`.
7. The original confirmation grant and original binding still produce `PermissionError` matching `auth_grant_already_consumed`, followed by an explicit rollback of the same owned original.

Fresh source inspected for this proposal:

- Target test at `tests/integration/identity/test_local_authentication.py:3599–3751`, plus existing `_bootstrap` and `_binding`.
- Accepted base at `tests/owner_lockout_support.py:2041–2089`: real current installation/owner, one base WebAuthn credential, zero lockout runs/qualifications, same full container and sole factory. No owner seeding remains in the target test.
- `_canonical_await`, `_canonical_sql`, worker settlement, and fixture finalization in `tests/owner_lockout_support.py`; `owner_original` / `close_owner_custody` in `tests/fixtures/owner_lockout_custody.py`.
- `LocalAuthenticationService._provision_bootstrap_credential`, `start`, `open_local_admin_session`, and `LocalCredentialBootstrapService` in `apps/core/src/tuntun_core/services/auth/local.py`. The real service may create its internal originals, all on the one tracked worker and observed accepted factory. Explicit test-owned originals use `owner_original`.
- The actual `ActionAuthoritySubjectRevocationHandler` and `_revoke_local_auth_authorities` legitimately revoke the accepted owner's base WebAuthn credential as well as the four existing local-auth surfaces. That additional existing handler effect needs no new owner or family qualification and violates no fixture finalizer active-credential invariant.

No runtime result is claimed. This plan deliberately does not broaden the test to signed action-proposal approval closure, attended WebAuthn, recovery, another owner, or unrelated module tests.
