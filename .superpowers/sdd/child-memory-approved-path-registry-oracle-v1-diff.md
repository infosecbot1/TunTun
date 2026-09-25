# child-memory-approved-path incremental review registry-oracle-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## tests/contract/test_v1_types_and_ports.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/contract/test_v1_types_and_ports.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_v1_types_and_ports.py
index 0395d7e..961fdc1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-approved-path-review-before/tests/contract/test_v1_types_and_ports.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_v1_types_and_ports.py
@@ -330,23 +330,29 @@ def test_every_registered_contract_model_is_strict_closed_and_frozen() -> None:
         for model in registered
         if model.model_config.get("strict") is not True
         or model.model_config.get("extra") != "forbid"
         or model.model_config.get("frozen") is not True
     }
     assert violations == {}
 
 
 def test_root_exports_registry_and_public_type_families_are_exact() -> None:
     exports = tuntun_contracts.__all__
+    registered = registered_contract_models()
     assert type(exports) is tuple
-    assert len(exports) == len(set(exports)) == 184
-    assert len(registered_contract_models()) == 132
+    assert len(exports) == len(set(exports)) == 186
+    assert len(registered) == 133
+
+    assert (
+        tuntun_contracts.ChildMemoryDecisionEvidence is action_contracts.ChildMemoryDecisionEvidence
+    )
+    assert tuntun_contracts.ChildMemoryDecisionEvidence in registered
 
     enum_names = {
         name
         for name in exports
         if isinstance(exported := getattr(tuntun_contracts, name), type)
         and issubclass(exported, Enum)
     }
     assert enum_names == {
         "AssuranceLevel",
         "EventType",
