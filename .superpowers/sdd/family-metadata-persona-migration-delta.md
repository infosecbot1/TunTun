# Owner metadata persona test: narrow accepted-base migration

2026-09-25. SOURCE-ONLY proposal. No Python files, imports, tests, native calls,
Git, or network were used. ROOT alone applies and executes. This changes one
existing test case in `tests/integration/storage/test_owner_metadata_views.py`;
there is no new parameter cross-product.

## Compatibility and preservation

The accepted `test_owner_consent_views.metadata_runtime` is suitable under a
distinct local fixture alias. It creates a synthetic persisted owner session
linked to the base's actual credential, and uses the real
`ProductionOwnerPasskeyAuthService.require_current_in_uow` to validate it. This
preserves the old test's synthetic-session/real-reader-authority boundary; it
does not become a genuine WebAuthn ceremony or family-qualified mutation.

That fixture does not expose a metadata `reader`, so the replacement explicitly
constructs the real `SqlOwnerMetadataReader` with `rt.service` as its owner
authority. The persona mutation `AuthContext` is never supplied to that reader.
The seed helper from the accepted consent module preserves this module's exact
`LABEL` value (`Asha 花 é 🌻`), unlike the persona module's differently spelled
default label. Use that seed helper, not `persona._profile`.

The current `persona.Runtime` requires the accepted installation scope, household,
owner, and custody fields. Its `_read_profile`, `_grant_personalization`, and
`_update_persona` helpers already operate in tracked workers/owned originals.
The proposal uses those actual helpers rather than recreating a builder or
passing a legacy factory into the new runtime shape.

Preserved original predicates are versions 2 then 3 after real replacement then
clear, and exact Unicode display label from both the actual detail projection
and first adult-list projection after each mutation. The production reader still
decrypts using the persisted current version. Added before/after base checks
confirm no recovery run/qualification or owner epoch was introduced.

The module's existing `runtime` fixture, its `Runtime` type, `_profile` and
enrollment helpers, all other tests, and
`test_real_child_approvals_keep_independent_schedules_then_real_expiry` remain
untouched. Importing the aliased fixture does not switch existing consumers of
`runtime`; only this test requests the alias and `identity_base` parameter.

## Exact complete patch

```diff
*** Begin Patch
*** Update File: tests/integration/storage/test_owner_metadata_views.py
@@
 from tests.integration.storage import test_production_owner_passkeys as auth
+from tests.integration.storage.test_owner_consent_views import (
+    metadata_runtime as persona_metadata_runtime,  # noqa: F401
+)
+from tests.owner_lockout_support import _canonical_await
 
+pytest_plugins = ("tests.owner_lockout_support",)
 pytestmark = pytest.mark.asyncio
@@
-async def test_genuine_persona_replace_and_clear_preserve_current_version_label(
-    runtime: Runtime,
-) -> None:
-    from tuntun_contracts.identity import PersonaTraits
-    from tuntun_core.bootstrap.container import build_task1_identity_container
-
-    from tests.integration.storage import test_profile_persona_version_coherence as persona
-
-    rt = runtime
-    subject = _profile(rt)
-    identity = build_task1_identity_container(
-        rt.factory,
-        rt.clock,
-        rt.keys,
-        budget_guard=rt.budget_guard,
-    )
-    service = identity.identity_services.profiles
-    support = persona.Runtime(
-        rt.factory,
-        service,
-        identity.identity_services.consents,
-        service._scope,
-        rt.crypto,
-        rt.keys,
-        rt.clock,
-    )
-    async with rt.factory() as uow:
-        original = await uow.profiles.get(subject)
-        await uow.rollback()
-    await persona._grant_personalization(support, original)
-    traits = PersonaTraits(
-        context="technical_security", tone="precise", depth="detailed", learning_level="none"
-    )
-    for expected_version, replacement in ((2, traits), (3, None)):
-        async with rt.factory() as uow:
-            before = await uow.profiles.get(subject)
-            await uow.rollback()
-        command, mutation_auth = persona._command(support, before, replacement)
-        async with support.scope.open() as uow:
-            changed = await service.update_persona_traits_in_uow(uow, command, mutation_auth)
-            await uow.commit()
-        assert changed.version == expected_version
-        # Read authority remains the actual production owner service, never mutation_auth.
-        assert (await rt.reader.profile(rt.context, subject)).display_label == LABEL
-        assert (
-            await rt.reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.ADULT))
-        ).profiles[0].display_label == LABEL
+@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
+async def test_genuine_persona_replace_and_clear_preserve_current_version_label(
+    persona_metadata_runtime: Any,
+) -> None:
+    from tuntun_contracts.identity import PersonaTraits
+    from tuntun_core.services.transactions.installation_mutation_scope import (
+        InstallationOwnedMutationScope,
+    )
+
+    from tests.integration.storage import test_profile_persona_version_coherence as persona
+    from tests.integration.storage.test_owner_consent_views import (
+        _profile as seed_existing_profile,
+    )
+
+    rt = persona_metadata_runtime
+    base = rt.base
+    assert base.phase == "identity_base"
+    assert rt.factory is base.factory
+    assert rt.clock is base.clock and rt.keys is base.keys
+    service = base.services.profiles
+    scope = service._scope
+    assert type(scope) is InstallationOwnedMutationScope
+    assert base.services.consents._scope is scope
+    scope.require_uow_factory(rt.factory)
+    support = persona.Runtime(
+        factory=rt.factory,
+        service=service,
+        consents=base.services.consents,
+        scope=scope,
+        crypto=rt.crypto,
+        keys=rt.keys,
+        clock=rt.clock,
+        household_id=rt.household,
+        owner_subject_id=rt.owner,
+        custody=base.custody,
+    )
+    await persona._assert_unqualified_base(support)
+    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
+    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
+        household_id=rt.household,
+        async_uow_factory=rt.factory,
+        clock=rt.clock,
+        keys=rt.keys,
+        authority=rt.service,
+    )
+    subject = await seed_existing_profile(rt)
+    original = await persona._read_profile(support, subject)
+    await persona._grant_personalization(support, original)
+    traits = PersonaTraits(
+        context="technical_security", tone="precise", depth="detailed", learning_level="none"
+    )
+    for expected_version, replacement in ((2, traits), (3, None)):
+        before = await persona._read_profile(support, subject)
+        command, mutation_auth = persona._command(support, before, replacement)
+        changed = await persona._update_persona(support, command, mutation_auth)
+        assert changed.version == expected_version
+        # Read authority remains the actual production owner service, never mutation_auth.
+        detail = await _canonical_await(rt.factory, reader.profile(rt.context, subject))
+        assert detail.display_label == LABEL
+        page = await _canonical_await(
+            rt.factory,
+            reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.ADULT)),
+        )
+        assert page.profiles[0].display_label == LABEL
+    await persona._assert_unqualified_base(support)
*** End Patch
```

The explicit fixture alias import is consumed by pytest, hence its narrow F401
annotation. No global `identity_base` parameter is added to this module. The
existing module-wide asyncio mark remains unchanged.

## ROOT verification boundary

Only the one exact persona metadata test is newly eligible for the already
accepted native route. It remains one case; the two versions are a loop inside
that case. Run its exact node selection under the existing ROOT supervisor and
check source preservation/formatting separately. Do not run the whole metadata
module or the remaining genuine-enrollment test on the strength of this patch.
The latter still has its old required-authority/lifetime migration obligation.

No factory allocation occurs during the imported fixture's module import. Its
own SQL listener is attached/removed by the accepted fixture, and the underlying
`lockout_case` remains sole owner of native/factory cleanup. No family allow,
guard bypass, simulated native close, or new long-lived resource is introduced.
