# Prompt control formatting repair incremental diff

Two baseline-clean files, no commits. Only builder inserted LF replaced by spaces;
new actual PersonaBuilder-to-Redactor regression. Boundaries/policies/assets unchanged.

diff --git a/apps/core/src/tuntun_core/services/persona_builder.py b/apps/core/src/tuntun_core/services/persona_builder.py
index 38016ef..73a2d1a 100644
--- a/apps/core/src/tuntun_core/services/persona_builder.py
+++ b/apps/core/src/tuntun_core/services/persona_builder.py
@@ -248,38 +248,38 @@ class PersonaBuilder:
             raise TypeError("persona must be an exact PersonaProjection")
         _require_safe_projection(persona)
         if type(language) is not str:
             raise TypeError("language must be an exact str")
         if language not in {"en", "hi", "hi_romanized", "hinglish"}:
             raise ValueError("unknown language mode")
         rules = (
             self._rules.role.model_dump(mode="python")[persona.role],
             self._rules.context.model_dump(mode="python")[persona.context],
             self._rules.tone.model_dump(mode="python")[persona.tone],
             self._rules.depth.model_dump(mode="python")[persona.depth],
             self._rules.learning.model_dump(mode="python")[persona.learning_level],
         )
         language_rule = {
             "en": "Reply in English.",
             "hi": "Reply in Devanagari Hindi.",
             "hi_romanized": "Reply in Romanized Hindi without switching to Devanagari.",
             "hinglish": "Follow the speaker's Hindi-English mixing naturally.",
         }[cast(Literal["en", "hi", "hi_romanized", "hinglish"], language)]
         prompt = (
-            f"{self._base}\n"
-            f"Prompt bundle SHA-256: {self.prompt_bundle_sha256}\n"
+            f"{self._base} "
+            f"Prompt bundle SHA-256: {self.prompt_bundle_sha256} "
             f"{' '.join(rules)} {language_rule}"
         )
         if len(prompt.encode("utf-8")) > _SYSTEM_PROMPT_MAX_BYTES:
             raise ValueError("system prompt outside provider bounds")
         return prompt
 
 
 def _require_safe_projection(persona: PersonaProjection) -> None:
     if (
         persona.role,
         persona.context,
         persona.tone,
         persona.depth,
         persona.learning_level,
     ) not in _SAFE_PROJECTION_MATRIX:
         raise ValueError("unsafe persona projection")
diff --git a/tests/unit/persona/test_persona_builder.py b/tests/unit/persona/test_persona_builder.py
index 9fa06b1..b1691f7 100644
--- a/tests/unit/persona/test_persona_builder.py
+++ b/tests/unit/persona/test_persona_builder.py
@@ -1,30 +1,31 @@
 from __future__ import annotations
 
 import json
 import shutil
 from pathlib import Path
 
 import pytest
 import tuntun_core.services.persona_builder as persona_builder_module
 from tuntun_contracts.identity import PersonaProjection
 from tuntun_core.services.persona_builder import PersonaBuilder, _read_prompt_text
+from tuntun_core.services.providers.redactor import Redactor
 
 
 def test_child_persona_contains_no_identity_or_adult_private_fact() -> None:
     persona = PersonaProjection(
         role="n1",
         context="early_learning",
         tone="warm",
         depth="brief",
         learning_level="n1",
     )
 
     prompt = PersonaBuilder.from_directory(Path("prompts")).build(
         persona=persona, language="hinglish"
     )
 
     assert "n1" not in prompt.casefold()
     assert "private adult" not in prompt.lower()
     assert "very short" in prompt.lower()
 
 
@@ -130,40 +131,63 @@ def test_prompt_files_are_the_executable_prompt_not_dead_documentation(tmp_path:
         PersonaProjection(
             role="guest",
             context="general",
             tone="neutral",
             depth="brief",
             learning_level="none",
         ),
         language="en",
     )
 
     assert Path("prompts/conversation/base.md").read_text(encoding="utf-8").strip() in prompt
     assert builder.prompt_bundle_sha256 in prompt
     changed = tmp_path / "prompts"
     shutil.copytree("prompts", changed)
     (changed / "conversation/base.md").write_text("different reviewed base", encoding="utf-8")
     assert (
         PersonaBuilder.from_directory(changed).prompt_bundle_sha256 != builder.prompt_bundle_sha256
     )
 
 
+def test_canonical_persona_prompt_is_accepted_by_redactor() -> None:
+    prompt = PersonaBuilder.from_directory(Path("prompts")).build(
+        PersonaProjection(
+            role="guest",
+            context="general",
+            tone="neutral",
+            depth="brief",
+            learning_level="none",
+        ),
+        language="en",
+    )
+
+    draft = Redactor(root_key=b"k" * 32, key_id="route-hmac-v1").sanitize(
+        purpose="cloud_reasoning",
+        session_label="session-1",
+        system_text=prompt,
+        user_text="hello",
+        memory_texts=(),
+    )
+
+    assert draft.system_text == prompt
+
+
 @pytest.mark.parametrize(
     "mutation",
     (
         "duplicate",
         "alias",
         "tag",
         "extra",
         "oversize",
         "base_symlink",
     ),
 )
 def test_prompt_controls_are_exact_bounded_and_nofollow(tmp_path: Path, mutation: str) -> None:
     root = tmp_path / "prompts"
     shutil.copytree("prompts", root)
     rules = root / "conversation/family-role-rules.yaml"
     versions = root / "versions.yaml"
     if mutation == "duplicate":
         versions.write_text(versions.read_text(encoding="utf-8") + "\nbase: 1\n", encoding="utf-8")
     elif mutation == "alias":
         versions.write_text(

