# Owner read composition fixture compatibility

Bounded follow-on to approved child-memory final-v4. Own ONLY
tests/unit/api/test_owner_read_composition.py and the matching report. No production
or owner-memory reader implementation; preserve all existing assertions and edits.

Root's existing-source baseline command (consent/profile cursor/read composition/
owner read runtime/child projection) completed1failed261passed,1 inherited warning
in67.73s. JUnit owner-memory-readers-root-baseline-tests.xml records it. Exact failure:

test_owner_profile_runtime_builds_reads_once_from_existing_sources, test line170
-> bootstrap/owner_mutations.py:127 consents=action_memory.child_memory_consents
-> AttributeError: ActionMemoryRuntime object has no attribute child_memory_consents.

Source trace: the test constructs ActionMemoryRuntime with object.__new__, then
populates only old fields. Real composition now correctly passes its real shared
child consent authority to SqlMemoryApprovalLocatorService. Repair the synthetic
construction/wiring observation to reflect current actual production dependencies.
Keep read-bundle identity/exact construction assertions. Assert that child consent
reaches the constructed locator identity-equal, without claiming fake construction
as successful memory authorization. No fallback dependency or production change.

Reproduce the focused RED, implement minimal test correction via apply_patch,
run full test_owner_read_composition.py plus tests/unit/api/test_memory_action_mapper.py,
then scoped Ruff/format/diff. Report exact commands/results, changed paths/hash,
warning and fake-harness limitations to child-memory-composition-fixture-report.md.
Use existing .venv/bin executables only. No Git writes/install/network/live systems.
Notify root at source/test freeze. Do not edit source or other task-owned files.
