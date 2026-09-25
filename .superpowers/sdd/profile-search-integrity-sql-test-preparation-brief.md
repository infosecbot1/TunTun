# Profile-search SQL integrity — source-only regression preparation

2026-09-23. Prepare the real SQL graph validation regressions for the already
accepted profile cleanup boundary while the accounting author runs its gates.
This does not release production implementation, tests, migrations, or runtime.

## Ownership

Create only `tests/integration/data_lifecycle/test_profile_search_integrity.py`
and `.superpowers/sdd/profile-search-integrity-sql-test-preparation-report.md`.
Verify the test path is absent before creation. Use apply_patch for every edit.
Preserve every other source, including prior prepared tests and frozen caller
patches. No imports, Python/pytest/static tools, SQL execution, Node, Git writes,
network, devices, credentials, installed state, or child agents. Another author
owns the sole runtime. Raise exact interface questions instead of guessing APIs.

## Governing contract

Read the profile graph-validator and pending compatibility requirements in
`search-settled-cleanup-production-blueprint.md` Task 2 and its explicit gap.
The future concrete adapter is
`SqlProfileDeletionSourceIntegrity(uow_factory)` in
`tuntun_core.adapters.sqlcipher.data_lifecycle`, exposing
`async require_profile_search_cleanup_complete(profile_id: UUID) -> None`.
It owns a read-only UoW/rollback and shares the exact graph validator used by
active destruction. This task tests that actual adapter, not an integrity fake.

The validator scans routes, receipts, and consume markers independently. Target
routes/receipts block; missing route lineage and malformed/mixed evidence block;
a valid wholly unrelated graph does not block and remains unchanged. It cannot
assign an orphan by age, provider-call IDs, or an outbox. No repair/delete,
historical backfill, broad purge, or inferred authority is allowed.

## Real fixture boundary

Use the existing scratch SQLCipher fixtures and genuine producer chain in
`tests/integration/search/test_search_receipts.py`: `_settled_route`, `_draft`,
and `_store` may be reused after reading their actual signatures. They create
real BudgetGuard reservation/pricing, canonical consumed route, provider call,
signed usage, cost ledger, and stored SearchReceipt. Choose target/unrelated
profile IDs from the actual resulting route subjects; do not rewrite happy-path
ownership/accounting rows. Use real receipt storage before any negative mutation.
For negatives only, narrowly mutate a valid existing chain in the scratch DB.
Canonical mutation helpers must consume cursor results inside the sync callback
and return None across run_sync. Never import the future status persistence test,
which itself has missing implementation dependencies.

## Required tests

Prepare focused cases proving exact errors and read-only behavior:

1. Empty graph succeeds without changes.
2. Genuine target settled route/receipt/marker graph raises
   `ManagedBackupReconciliationPending("profile_search_evidence_retained")`.
3. Genuine target route with no receipt also blocks as retained evidence; add a
   narrowly corrupted no-marker control so a target route is not discovered
   only through receipts or markers.
4. Genuine valid receipt with its route AND consume marker removed raises
   `profile_search_receipt_orphan_unassignable`, even with no marker to find it.
5. Malformed persisted receipt and wrong canonical receipt key/turn binding raise
   `profile_search_receipt_integrity`.
6. A valid-shaped receipt referencing existing routes with mixed subjects or
   households/turns raises `profile_search_receipt_integrity`; construct this
   negative from two genuine independent chains, not fabricated ledger rows.
7. Missing or mismatched marker for a receipt-referenced route raises
   `profile_search_receipt_integrity` when the selected deletion target is a
   third profile (so target-retained precedence cannot mask integrity proof).
8. Orphan consume marker with route/receipt absent raises
   `profile_search_consumption_orphan_unassignable`; parameterize current and
   expired marker to prove expiry does not grant deletion authority.
9. A complete canonical unrelated graph succeeds and keeps exact route, receipt,
   marker, call, reservation, and ledger bytes unchanged.

For orphan/corrupt unrelated graphs use an unrelated deletion target to isolate
the global-unassignable requirement. Compare before/after source snapshots on
both success and failure. Add a focused SQL statement listener if needed to
prove no DML reaches the adapter's validation path; fixture mutations happen
outside that observation window. Do not make SQL spelling incidental assertions.

The service-ordering unit test is already prepared separately. Do not duplicate
its fake-port choreography here, call private production validators exclusively,
or label these tests as proof of destruction/archive contents. Fresh/adopted
archive proof and actual transactional destroy tests remain required later.

## Handoff

Report source hash, focused test inventory, exact future dependency, questions,
and source-only status. Missing adapter imports/constructor support are missing
implementation prerequisites, not behavioral RED. Later runtime owner must
confirm producer fixtures and then observe intended adapter assertion failures.
Freeze both artifacts at handoff. Main accounting gates name explicit files and
must not collect this new future-dependency module prematurely.
