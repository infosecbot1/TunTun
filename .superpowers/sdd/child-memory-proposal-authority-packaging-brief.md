# Disjoint packaging/head integration subtask

Read docs/superpowers/specs/2026-09-20-child-memory-proposal-authority-design.md.
This is the mechanical packaging portion of Task1, concurrently owned separately
from the migration/runtime implementer. No other source edits.

## Exclusive files

- Makefile
- apps/core/pyproject.toml
- tests/unit/test_package_smoke.py
- tests/security/test_scenario_guard.py
- tests/security/test_identity_negative_reachability.py
- tests/integration/deploy/test_core_macos_lifecycle.py
- tests/integration/storage/test_owner_action_sessions.py
- tests/integration/storage/test_migrations.py
- tests/integration/storage/test_durable_face_liveness.py
- tests/integration/storage/test_enrolled_face_templates.py

Runtime implementer confirmed these are untouched and reserved to this worker.
Do not edit the new migration, runtime, new capture tests, existing memory/export
fixtures, production wiring tests, or plan/spec/checkpoint.

## Exact implementation

New migration source is
apps/core/migrations/versions/0019_child_memory_proposal_auth.py.
Revision0019_child_memory_proposal_auth descends from0018_owner_backup_page_index
and adds memory_proposal_child_authorities. Read it if present to align exact
table/index declarations; it is concurrently authored, so ask root for any
needed schema clarification instead of changing it.

Add force-include mapping:

```toml
"migrations/versions/0019_child_memory_proposal_auth.py" = "tuntun_core/_migration_assets/migrations/versions/0019_child_memory_proposal_auth.py"
```

Add the matching installed migration file assertion in Makefile's existing
isolated smoke command and change its SELECT alembic_version expected head.
Update source-only tests to assert this file mapping/existence command, latest
revision, graph head, and actual next link. Preserve existing frozen historical
migration files and tests exercising old0018/0017 versions. In particular,
tests/integration/storage/test_owner_backup_page_index.py stays untouched.

Update current-head expected values in the listed tests. Do not blindly replace
all0018 occurrences: preserve down_revision relationships, historical transitions,
and historical expected data. Ensure latest expected table inventory contains
the new table where exact inventories are asserted.

Use apply_patch. Preserve all existing dirty edits; captured baseline copies
are .superpowers/sdd/child-memory-proposal-authority-before if needed.
No stage/commit/merge/push. No installs/downloads/dependencies, real services,
listeners/browser app subprocess tests, installed DB/Keychain/credentials,
provider/SSH/robot/recording/VPN. Do not run make core-wheel-smoke.

## Verification and report

Write/update the source-only package/head test first and record expected RED
against missing package inventory/current Makefile, then apply minimal packaging
changes and verify GREEN. If the runtime implementer has not yet finished the
migration, defer graph tests and state why, rather than claiming success.

Safe exact test commands from root with installed environment:

```bash
.venv/bin/python -m pytest -q tests/unit/test_package_smoke.py tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head --tb=short
```

Additional source-only tests in test_scenario_guard.py may be selected by exact
node after inspecting them. The whole test_core_macos_lifecycle.py contains live
subprocess bootstrap fixtures and must not be run. Do not run full broad suites
while the other worker edits runtime; root handles integrated verification.

Run Ruff/format check on changed Python files (fix only your touched formatting).
Write report .superpowers/sdd/child-memory-proposal-authority-packaging-report.md:
RED/GREEN exact commands/output, changed files, source-only validation coverage,
anything deferred, concerns. Return concise DONE/DONE_WITH_CONCERNS/
NEEDS_CONTEXT/BLOCKED plus report path. This subtask receives joint Task1 review.
