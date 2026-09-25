# Owner Search Task4 composition/fixture staged-test brief

Checkout: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

This independent source-only subtask prepares the future composition RED. Read
owner-search-task4-implementation-brief.md in full: it contains all exact task
requirements and global constraints. Its NOT RELEASED status still governs all
actual source/test files. You may prepare artifacts only.

## Allowed artifact work

Own only .superpowers/sdd/owner-search-task4-staged-composition-tests.patch and
.superpowers/sdd/owner-search-task4-staged-composition-report.md. Produce a complete
apply_patch payload for Step1 changes in the five existing test modules:
- tests/unit/api/test_owner_read_composition.py
- tests/integration/storage/test_owner_read_runtime.py
- tests/integration/storage/test_owner_profile_results.py
- tests/integration/storage/test_owner_profile_mutations.py
- tests/integration/storage/test_owner_memory_mutations.py

Do not include production binding, HTTP test additions, Task3 paths, dependencies,
configuration or other source edits. The payload must preserve existing assertions
and migrate only the exact five fieldless provider-default fixtures specified in
the full Task4 requirements, plus the named composition/runtime test additions.
Keep the payload rooted at repository-relative paths and preserve base hashes.

Inspect relevant composition constructors and fixture signatures source-only. The
future composition RED must be behavioral: adding a spy through monkeypatch must
not fail simply because the target import does not exist yet; state whether the
future implementer needs a constructor import-only scaffold or use a controlled
monkeypatch raising=False if correct for this existing harness. Do not claim a
missing attribute/import failure as RED. The healthy runtime search assertion must
use real authorization and valid encrypted selected profile labels.

No runtime of any kind: no Python, SQL, pytest/import/collection, Node, statics,
build, browser/listener/network/install/Git/live/device/VPN/credential operations.
Task3 owns sole Python/SQL runtime. Actual app/test sources are read-only. Use
apply_patch for artifacts, and report all proposed runtime commands as NOT RUN.

Self-review fixture compatibility and exact assertions, provide source-based
rationale for expected failure before binding and expected success after it.
Record exact five base hashes and patch hash (report hash at handoff), any concrete
concerns, and enough references for independent review. Final summary under15lines.
