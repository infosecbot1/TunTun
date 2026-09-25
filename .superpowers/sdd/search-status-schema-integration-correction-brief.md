# Search Status schema integration correction — source preparation

2026-09-23. Root source adjudication and bounded artifact release.
Root is sole Python/SQL. All agents remain SOURCE-ONLY. No actual target edits.

## Evidence and adopted small design correction

Independent caller review found that storage_probe._verify_linear_migration_graph
requires each sorted migration to have its sequential numeric prefix and matching
filename stem. Root confirmed actual CLI source608–628 (22a3c0). The originally
prepared search_status_lifecycle.py / search_status_lifecycle_v1 violates both.
Use apps/core/migrations/versions/0023_search_status_lifecycle.py and revision
0023_search_status_lifecycle instead. Parent stays0022_owner_approval_evidence.
Schema, privacy, source ownership and Gate B contracts do not change. This is an
internal naming compatibility correction under delegated minor-design authority.
Original blueprint/design acceptance and original patches/reviews stay immutable;
this brief supersedes only their new migration filename/revision tokens.

Root also verified pre-existing packaging omissions: apps/core/pyproject.toml
wheel force-include and Makefile core-wheel-smoke end at0021; hatch_build.py only
adds unrelated resource files. Both0022 and0023 must be shipped. Current graph
deploy expectation and unit package smoke also end at0021. Do not weaken the
production graph verifier, remove smoke checks, add dependencies or run uv/install.

## Exclusive artifacts for source-preparation author

Read original schema migration/test patches, caller patch/report, blueprint
section2, CLI graph verifier, apps/core/hatch_build.py, pyproject, Makefile,
tests/unit/test_package_smoke.py and relevant actual deploy test body.
Create ONLY these new artifacts via apply_patch:
- search-status-schema-migration-v2.patch: original migration payload with only
  Add File filename and revision changed to the accepted0023 names.
- search-status-schema-tests-v2.patch: original test payload with only _HEAD
  updated. No test selection/setup/assertion weakening.
- search-status-schema-callers-v2.patch: original two-file caller patch, only
  new revision tokens corrected to0023_search_status_lifecycle.
- search-status-schema-package-tests-prepared.patch: test-only update payload
  for tests/unit/test_package_smoke.py and tests/integration/deploy/
  test_core_macos_lifecycle.py. Preserve all original assertions and historical
  fixtures. Update current-head expectation to0023; add exact force-includes
  and wheel-smoke presence for0022 and0023 plus initial incomplete status marker
  and new tables, retaining old migration/crypto/schema checks.
- search-status-schema-package-prepared.patch: exact apps/core/pyproject.toml
  force-includes for0022 and0023 plus corresponding Makefile smoke assertions,
  expected final0023 revision and four status tables/incomplete coverage marker.
  No dependency/environment or unrelated Makefile changes. Do NOT run Makefile.
- search-status-schema-integration-correction-report.md: hashes, exact source
  provenance and changes; all artifacts NOT APPLIED/NOT RUN, no pass claims.

Before preparing package test/config patches capture exact current four files
under search-status-schema-package-before/ using apply_patch, authenticate cmp
and hashes. Existing two storage caller before-images must still match sources.
Record a complete token-only equality check for all three v2 payloads against
originals after undoing the explicitly authorized filename/revision substitution.

No actual migration/test/package source changes. No Python/SQL/import/pytest/
Ruff/mypy/Node/CLI execution, Git writes, network, install/download, installed DB,
credentials, provider, browser, hardware or child agents. Root release tests may
run against current0022 while this preparation happens. Sources stay frozen.

## Later root adoption gates (not delegated here)

Root will independently review v2 and package patches, recheck graph/target
absence, apply schema and package/deploy TEST payloads first, and observe genuine
missing-schema and missing-package-wiring failures. Then adopt migration plus
caller/package source payloads and run complete schema, historical/current
migration and relevant deploy/package gates. Actual wheel artifact verification
must be offline with existing build tools; no installation/new venv/network.
Do not claim a built wheel from text assertions alone. Full repository/producer/
Gate B/owner-reader/UI and Phase1 work remains required.
