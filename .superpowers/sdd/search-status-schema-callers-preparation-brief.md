# Search Status schema current-head caller patch preparation

2026-09-23. SOURCE-ONLY artifact preparation, no actual source adoption/runtime.
Parent schema/test patches211b4efb/552e677a and reportee909699 remain frozen.
Root fullyread them c829b6,9b558f,f71fe9. Schema review is in progress.
This extends only the explicit caller inventory, not schema or product policy.

Own ONLY:
.superpowers/sdd/search-status-schema-callers-prepared.patch
.superpowers/sdd/search-status-schema-callers-preparation-report.md
exact before-copies beneath .superpowers/sdd/search-status-schema-callers-before/

Patch targets, but DO NOT EDIT actual working files yet:
tests/integration/storage/test_migrations.py
tests/integration/storage/test_owner_approval_evidence_migration.py

Read the complete schema preparation report and accepted migration patch,
and inspect relevant surrounding source for every caller hunk. Capture exact
dirty before-images with apply_patch and cmp/hash before generating the patch.
Use apply_patch-compatible Update File hunks. Preserve all unrelated dirty work.

Task1 test_migrations: add exactly4 status tables to EXPECTED_HEAD_TABLES and
adjust its exact60 count to64; preserve foundation tables/trigger assertions.
Update current-head test name, get_heads expectation to
search_status_lifecycle_v1, adding explicit parent0022 link while preserving
all historical links. Update only assertions/verification calls intentionally
describing the CURRENT head; report inventory of every0022 occurrence and why
changed/preserved. Expected current-head sites were294,402,434,485,1780/1782,
1802,1826,1844,1869/1871,1897,1933,1960,2040,2117. Do not blindly bulk-replace
all old revision strings: preserve history, predecessor and intermediate graph
boundaries. Do not change experimental-search activation semantics. Keep exact
tables/rows/trigger checks, failure/recovery/pathguard assertions, not subsets.

Task2 owner-approval historical migration tests: keep _HEAD=0022 and parent0021.
Pin command.upgrade calls currently requesting 'head' to this existing _HEAD
where they are testing historical0022 migration/round-trip/rollback behavior
(source inventory lines202,252,277,437,467). Preserve fixture/source data,
authentic schema assertions, introduced-failure boundaries and oldspec scope.
Do not change prepared future persistence's predecessor0022 or source imports.

No production/migration/schema patch/testschema changes or any new target.
These caller updates are coupled to later migration adoption; they do not prove
runtime behavior and must not be applied before source release/TDD handoff.
Root first runs the missing-schema test alone for genuine RED, then adopts
migration+these reviewed caller updates and executes the explicit affected
migration tests. You execute NO Python/import/pytest/Ruff/mypy/SQL/Node/CLI,
Git writes/network/installs/installedDB/Keychain/device/credentials or childagents.
Root owns sole runtime34842; respect its exact process lifetime. All artifact
writes/copies/patches via apply_patch. Return frozen patch/report/before hashes,
changed/preserved occurrence inventory, any scope conflict, NOT RUN/NOT PASS.

