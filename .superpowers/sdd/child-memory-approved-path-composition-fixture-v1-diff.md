# child-memory-approved-path incremental review composition-fixture-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 585e73e..02f4b00 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -110,42 +110,50 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
     reads = object.__new__(OwnerReadPorts)
     action_memory = object.__new__(ActionMemoryRuntime)
+    child_memory_consents = object()
     for name in (
         "action_provider_registry",
         "action_results",
         "action_provenance",
         "local_action_sources",
         "action_proposals",
         "action_parameter_commitments",
         "action_mutations",
     ):
         object.__setattr__(action_memory, name, object())
+    object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
     authentication = object.__new__(LocalAuthenticationService)
     relying_party = WebAuthnRelyingParty(
         rp_id="localhost",
         origin="http://localhost:8787",
         rp_name="Tuntun",
     )
     read_calls: list[dict[str, object]] = []
+    locator_calls: list[dict[str, object]] = []
+    locator = object()
 
     def build_reads(**dependencies: object) -> OwnerReadPorts:
         read_calls.append(dependencies)
         return reads
 
+    def build_locator(**dependencies: object) -> object:
+        locator_calls.append(dependencies)
+        return locator
+
     class _Coordinator:
         async def prepare(self, *args: object) -> None:
             del args
 
         async def execute(self, *args: object) -> None:
             del args
 
     class _Results:
         async def view_for_receipt(self, *args: object) -> None:
             del args
@@ -155,45 +163,49 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
 
     coordinator = _Coordinator()
     results = _Results()
     monkeypatch.setattr(
         owner_mutations,
         "require_lifecycle_external_action_provider_ready",
         lambda _: None,
     )
     monkeypatch.setattr(owner_mutations, "build_production_owner_auth_ports", lambda **_: auth)
     monkeypatch.setattr(owner_mutations, "build_owner_read_ports", build_reads)
+    monkeypatch.setattr(owner_mutations, "SqlMemoryApprovalLocatorService", build_locator)
     monkeypatch.setattr(owner_mutations, "ProfileLifecycleActionMapper", lambda **_: object())
     monkeypatch.setattr(owner_mutations, "AtomicMutationScope", lambda _: object())
     monkeypatch.setattr(owner_mutations, "MutationCoordinator", lambda **_: coordinator)
     monkeypatch.setattr(owner_mutations, "OwnerProfileExportResults", lambda **_: results)
 
     runtime = owner_mutations.build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         action_memory=action_memory,
         authentication=authentication,
         relying_party=relying_party,
     )
 
     assert runtime.auth is auth
     assert runtime.reads is reads
+    assert runtime.memory_approvals is locator
     assert len(read_calls) == 1
     assert read_calls[0] == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "auth": auth,
     }
+    assert len(locator_calls) == 1
+    assert locator_calls[0]["consents"] is child_memory_consents
 
 
 @pytest.mark.asyncio
 async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
