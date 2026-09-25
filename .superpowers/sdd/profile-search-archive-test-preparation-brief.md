# Profile-search archive content — source-only regression preparation

2026-09-23. This is the archive regression portion of the approved settled-search
cleanup plan, prepared independently while accounting owns Python/SQL execution.
Do not implement production, run/import/collect tests, or claim RED/GREEN.

## Ownership and boundaries

Own only `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py`,
its exact original copy at
`.superpowers/sdd/profile-search-archive-before/test_delete_backup_no_resurrection.py`,
`.superpowers/sdd/profile-search-archive-test-preparation-report.md`, and
`.superpowers/sdd/profile-search-archive-test-preparation.diff`.
Capture the actual dirty-before file with apply_patch before editing; hash it.
Use apply_patch for every file write/copy/report/diff. Preserve all existing
assertions and unrelated cases. No Python, imports, pytest, SQL execution,
static checks, Node, Git writes, installs, network, devices, credentials,
installed state, or child agents. The accounting author owns the shared
test_export_delete.py, test_search_receipts.py, and tests/identity_support.py;
read their actual interfaces but never edit them. Ask root about an interface
gap instead of inventing APIs or weakening an authentic fixture.

## Required behavior

Extend the two existing fresh/adopted archive scenarios:

- `test_startup_reconciliation_finishes_delete_after_process_kill_boundaries`
  (all existing crash-boundary parameter values).
- `test_startup_reconciliation_adopts_post_deletion_creating_row_after_begin_create_crash`.

Before their deletion/crash, persist one genuine settled target-owned search
route, exact SearchReceipt, exact consume marker, provider call, reservation,
and unique cost ledger through the actual producers. Keep the known exact IDs
and pre-delete accounting bytes only in the test process. Do not persist a new
manifest/tombstone/ownership source. The chain must use the actual target
profile/household, clock and the same synthetic key material/configuration as
the lifecycle deletion fixture, so authentic terminal verification can succeed
after restart; no raw happy-path reservation/call/ledger fabrication or rewriting
signed ownership after settlement. A small local helper may use the existing
build_test_budget_guard(factory, clock, keys), BudgetEvidenceService, route
persist/consume, ProviderCallRepository and real BudgetGuard settlement.
Read their concrete signatures first. Reuse existing receipt draft/store
helpers when their unchanged interfaces fit. Keep any local fixture logic
bounded and report why reuse could not cover explicit target ownership.

Pass the known source IDs and exact pre-delete accounting snapshots to
`_assert_archives_cannot_resurrect_profile`. After BackupReader.verify returns
the verified decrypted snapshot path, open that scratch snapshot through the
real SQLCipher engine and assert:

1. Zero rows at the exact target route key and canonical SearchReceipt key.
2. Zero marker rows for the exact search.route.consume route/attempt triple.
3. The exact provider-call, reservation and cost-ledger rows remain and match
   their pre-delete settled values byte-for-byte.
4. Existing active-profile exclusion and every pre-delete archive physical
   absence assertion still run. Do not substitute catalog/index membership for
   actual decrypted archive content.

Use the same content proof for newly created and crash-adopted post-delete
archives. Remove listeners/close engines/factories in finally. Any sync callback
must consume/close its cursor and return immutable data, never a CursorResult.
Do not add real network/provider/device calls, new production backup/index
behavior, a schema migration or a retained ownership repair. Production search
destruction/source-integrity support is known missing; collection/import errors
are not behavioral RED. Existing process-kill runtime is NOT released here.

## Handoff

Freeze source, original before copy, report and exact dirty-before diff.
Report hashes, changed scenario/helper inventory, authentic producer binding,
exact prerequisites, questions and source-only status. The future runtime
owner must verify intended pre-fix assertion failure after dependencies exist,
then GREEN through actual deletion and both verified archive paths. No test,
destruction, backup, acceptance or home-readiness claim from source preparation.
