# Explicit accepted non-family identity base

2026-09-25. Source-only exact patch proposal. ROOT owns Python edits, imports,
runtime/native work and all verification. No new engine, factory, native lifetime,
permission, installed-auth operation or cleanup is proposed outside the existing
accepted `lockout_case` lifetime.

## Chosen seam

Add one explicit `lockout_case` parameter: `identity_base`. Selection and complete
identity composition occur before its first original and before action-facade
registration. The branch uses the existing canonical fixture credential producer
and repository insertion, then the existing ownership reconciler to reach the
actual enrolled fence. It yields immediately, without old-action setup, local
PIN/recovery credential setup, reservation, replacement, login or qualification.

Retain/expose the existing full identity container, services, keys, clock, budget
guard, exact closed authority, issued installation/layout, factory and custody.
These are existing composition objects, not a new builder or eligibility token.
The base remains `offline_fixture` and **unqualified**. No original setup request
or attended-installed claim is added.

Default branches retain their order and existing behavior after the new early
branch. In particular `_compose_action_surfaces` still runs exactly once for every
old branch, before its first original; it never runs for `identity_base`.
Early return after yield still traverses the fixture's existing exception handler
and `_close_fixture(custody, primary)` finally. No caller closes its factory.

## Exact fixture patch

Apply this patch to `tests/owner_lockout_support.py` after ROOT review:

```diff
*** Begin Patch
*** Update File: tests/owner_lockout_support.py
@@
         phase = getattr(request, "param", "pending_action")
         if phase in {
+            "identity_base",
             "snapshot_probe",
             "reservation_inputs",
@@
-        services = build_task1_identity_container(
+        identity = build_task1_identity_container(
             factory,
             clock,
             keys,
             owner_lockout_authority=scope_authority,
             budget_guard=guard,
-        ).identity_services
+        )
+        services = identity.identity_services
         assert not factory._registration_closed
         assert "owner_lockout" in factory._repository_facades
+        if getattr(request, "param", "pending_action") == "identity_base":
+            # Select this explicit view before the first original. Reuse the
+            # accepted issued-install owner lifetime and exact bound factory.
+            assert custody["originals"] == []
+            base_credential = replace(
+                _credential(HOUSEHOLD_ID, OWNER_ID), id=uuid4(), created_at=clock.now()
+            )
+            async with owner_original(factory) as original:
+                await original.webauthn_credentials.insert_in_uow(base_credential)
+                counts = await original.run_sync(
+                    lambda tx: tuple(
+                        tx.exec_driver_sql(
+                            "SELECT (SELECT count(*) FROM owner_lockout_runs),"
+                            "(SELECT count(*) FROM owner_lockout_qualifications)"
+                        ).one()
+                    )
+                )
+                assert counts == (0, 0)
+                await original.commit()
+            assert original.transaction_outcome.state == "committed"
+            assert original.transaction_outcome.exit_complete
+            assert original.terminal_release_complete
+            await InstallationOwnershipReconciler(
+                issued_install.layout.database, factory
+            ).reconcile()
+            base_fence = require_installation_fenced(issued_install.layout.database)
+            assert base_fence.reason == "enrolled"
+            assert base_fence.first_operation_id == str(base_credential.id)
+            scope_authority.require_uow_factory(factory)
+            assert identity.identity_services is services
+            require_owner_observation(custody)
+            yield SimpleNamespace(
+                phase="identity_base",
+                identity=identity,
+                services=services,
+                keys=keys,
+                clock=clock,
+                budget_guard=guard,
+                scope_authority=scope_authority,
+                issued_install=issued_install,
+                layout=issued_install.layout,
+                factory=factory,
+                custody=custody,
+                household_id=HOUSEHOLD_ID,
+                owner_subject_id=OWNER_ID,
+                closed_enrollment_fence=base_fence,
+                snapshot=lambda: _canonical_snapshot(factory),
+            )
+            return
         authenticator = OwnerLockoutRecordAuthenticator(
             PrivateCommitmentService(keys.action_parameters)
         )
*** End Patch
```

All referenced imports/functions already exist in that file. The original
`record_probe` and `phase` handling later in the fixture remain unchanged. The base
does not expose `make_owner_login`, recovery keys, prepared displays or the old
action fixture; consumers cannot mistake it for `reservation_inputs`.

## One direct caller migration: preserve the eight-consent predicate

Migrate only
`test_real_child_can_hold_all_eight_eligible_current_consent_purposes` in
`tests/integration/storage/test_child_trial_consent.py` (one direct full-builder
call in `family-builder-caller-migration.md`). Other tests/helpers in that file
remain unchanged; this is not a claim that its remaining native tests are migrated.

This is a **non-family-entry consent service** test. It still seeds its pre-existing
child fixture directly and uses its existing `_runtime_grant_command` and
`_runtime_auth` service inputs. Those inputs are not a real WebAuthn ceremony and
are not presented as family recovery qualification. The actual `ConsentService`
produces/signs/persists all eight receipts on the existing installation-owned
scope. A denial-only probe makes any family-guard call fail, and final SQL checks
prove no recovery run/qualification was created.

Use the base's existing household/current owner; do not insert a new household or
replace installation owner authority. Seed exactly one additional child as the
original test's pre-existing data, through an owned original on the existing raw
factory. The assertions remain ordered current pointers and eight distinct
eligible purposes; they are not replaced with a qualification error expectation.

First apply these import/plugin additions (deduplicate only if already present):

```diff
*** Begin Patch
*** Update File: tests/integration/storage/test_child_trial_consent.py
@@
 from tuntun_core.domain.profile import (
     ConsentPurpose,
     ConsentReceipt,
     GrantConsent,
+    Profile,
+    ProfileClass,
     RevokeConsent,
 )
+from tuntun_core.services.auth.owner_lockout_family import OwnerLockoutFamilyQualificationGuard
@@
 from tests.integration.storage.test_migrations import KEY, _config, _private_path
+from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
+from tests.owner_lockout_support import _canonical_await, _canonical_sql
+
+pytest_plugins = ("tests.owner_lockout_support",)
*** End Patch
```

Then replace the one named test with this complete definition. No shared existing
helper is changed, no `migrated_database` is requested, and no direct engine open or
factory `aclose` remains in this migrated test.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_real_child_can_hold_all_eight_eligible_current_consent_purposes(
    lockout_case,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = lockout_case
    assert base.phase == "identity_base"
    assert base.identity.identity_services is base.services
    assert base.issued_install.layout is base.layout
    assert base.custody["factory"] is base.factory
    base.scope_authority.require_uow_factory(base.factory)
    service = base.services.consents
    household_id, guardian_id, child_id = (
        base.household_id,
        base.owner_subject_id,
        uuid4(),
    )
    now = base.clock.now()
    child = Profile(
        id=child_id,
        household_id=household_id,
        guardian_id=guardian_id,
        guardian_generation=1,
        profile_class=ProfileClass.K2,
        encrypted_display_label=base.services.profiles._profile_crypto.seal_display_label(
            household_id, child_id, 1, "Existing consent-test child"
        ),
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(),
        active=True,
        authority_generation=1,
        version=1,
        next_reenrollment_reminder_at=None,
        created_at=now,
        updated_at=now,
    )

    async def seed_existing_child():
        async with owner_original(base.factory) as original:
            generation = await original.profiles.require_current_owner_guardian_generation(
                household_id, guardian_id, base.clock.now()
            )
            assert generation == child.guardian_generation
            await original.profiles.insert(child)
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(base.factory, seed_existing_child())
    guard_calls = []

    async def forbidden_family_guard(service, original, **kwargs):
        guard_calls.append((service, original, kwargs))
        raise AssertionError("non-family consent invoked recovery qualification")

    purposes = (
        ConsentPurpose.FACE,
        ConsentPurpose.VOICE,
        ConsentPurpose.PERSONALIZATION,
        ConsentPurpose.CLOUD_STT,
        ConsentPurpose.CLOUD_REASONING,
        ConsentPurpose.CLOUD_TTS,
        ConsentPurpose.CHILD_DURABLE_MEMORY,
        ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL,
    )
    receipt_ids = []
    with monkeypatch.context() as patch:
        patch.setattr(
            OwnerLockoutFamilyQualificationGuard,
            "require_lockout_recovery_qualified_in_uow",
            forbidden_family_guard,
        )
        for purpose in purposes:
            command = _runtime_grant_command(
                base.keys,
                household_id=household_id,
                guardian_id=guardian_id,
                child_id=child_id,
                purpose=purpose,
            )
            receipt = await _canonical_await(
                base.factory,
                service.grant(command, _runtime_auth(command, base.clock.now())),
            )
            receipt_ids.append(receipt.id)
    assert guard_calls == []

    def read_preserved_predicate(tx):
        current_blob = tx.exec_driver_sql(
            "SELECT current_consent_receipt_ids FROM subjects WHERE id=?",
            (str(child_id),),
        ).scalar_one()
        purposes_count = tx.exec_driver_sql(
            "SELECT count(DISTINCT purpose) FROM consent_receipts WHERE subject_id=?",
            (str(child_id),),
        ).scalar_one()
        recovery_counts = tuple(
            tx.exec_driver_sql(
                "SELECT (SELECT count(*) FROM owner_lockout_runs),"
                "(SELECT count(*) FROM owner_lockout_qualifications)"
            ).one()
        )
        owner = tuple(
            tx.exec_driver_sql(
                "SELECT subject_id,owner_generation FROM current_owner_authority "
                "WHERE household_id=?",
                (str(household_id),),
            ).one()
        )
        return current_blob, purposes_count, recovery_counts, owner

    current_blob, purposes_count, recovery_counts, owner = await _canonical_await(
        base.factory, _canonical_sql(base.factory, read_preserved_predicate)
    )
    assert json.loads(bytes(current_blob).decode("ascii")) == [
        str(receipt_id) for receipt_id in receipt_ids
    ]
    assert purposes_count == 8
    assert recovery_counts == (0, 0)
    assert owner == (str(guardian_id), 1)
    require_owner_observation(base.custody)
```

## Review/verification boundary

For later ROOT verification, select only this migrated test first; it is one
native case, not the file's unrelated migration/schema/ad-hoc engine tests.
Verify its fixture reaches the exact early base branch, no action/recovery setup
runs, all originals are observed and positively closed, and the existing fixture
finally owns factory/engine cleanup. Then rerun a bounded already-green default
`reservation_inputs` case to check unchanged branch behavior.

This exposes a reusable **owned non-family base**, not an uncalled-factory
pre-composition view, action-memory runtime, reopen/crash seam or qualified family
base. Those distinct consumers must still be migrated deliberately. It removes
one actual missing-authority builder caller while retaining its original predicate.
No execution or success claim accompanies this source proposal.
