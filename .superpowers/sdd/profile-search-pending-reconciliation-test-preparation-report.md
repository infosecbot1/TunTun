# Profile-search pending reconciliation test preparation report

Status: **SOURCE-PREPARED ONLY**. This preparation did not execute Python, imports,
pytest, Ruff, mypy, SQL, Node, Git, network access, installed applications, or devices.
It is neither a RED/PASS claim nor acceptance of the profile-search cleanup implementation.

## Owned paths and hashes

Only these two new paths were created:

1. `tests/integration/data_lifecycle/test_profile_search_pending_reconciliation.py`
2. `.superpowers/sdd/profile-search-pending-reconciliation-test-preparation-report.md`

Both paths were `ABSENT` at dispatch. Root reopened the same-author source after reviewing
test SHA-256 `f6753b194c3e737fdc3d17f0ac3c5b6b6ecec2b540ed2741e9054422c92d49d2`
and report SHA-256 `aa11742ec7e303a373fb8c9797bd50dcec7a3c16d050a4fe2c5b71b8182fd826`.
The corrected prepared test source is 502 lines with SHA-256
`f1d1076582094217557ff655904fa010d3293898d8cc9f52442b8decdaf2cb7a`.
The corrected report's final SHA-256 is returned in the handoff message rather than
embedded in itself.

The source was prepared against the released implementation brief SHA-256
`9d38ad1147d9cb73cf6c53b25cf82f7ac7f10851f9cb312076f53cc194502247`
and the Task 2 pending-job requirements in blueprint SHA-256
`45b0257ba2b04dcb5759fc4cddfaa19b23dbbec025dd5d4cba9b674616f90c78`.
All earlier prepared files and all production/shared sources remained untouched.

## Exact public seam

The current public service method is `ProfileDeletionService.reconcile_pending()`; there is
no `reconcile_pending_backup_jobs` method. The tests call the exact existing public method.
They instantiate the actual `ProfileDeletionService`, actual
`SqlProfileDeletionJobRepository`, and actual `SqlProfileDeletionSourceIntegrity`.

The SQL integrity implementation and service-first ordering are still owned by the main
profile cleanup implementer. At source preparation time the adapter method is a placeholder
and the service does not yet invoke it first. This module therefore must not be executed in
the source-only lane and makes no observed-failure claim.

## Eight collected cases

1. A real full-head SQLCipher pending job plus an authentic settled target-owned
   route/receipt/consume-marker/call/reservation/ledger graph must raise
   `profile_search_evidence_retained` before any downstream effect.
2. A valid canonical receipt from the authenticated accounting chain, retained after its
   exact route and marker are removed, must raise
   `profile_search_receipt_orphan_unassignable`.
3. A persisted receipt whose value is malformed canonical JSON for the receipt schema must
   raise `profile_search_receipt_integrity`.
4. A canonical, model-valid multi-pass receipt that references one genuine route and one
   missing route/reservation/settlement identity must raise
   `profile_search_receipt_orphan_unassignable`.
5. A canonical, model-valid receipt that references two genuine routes belonging to
   different subjects and households must raise `profile_search_receipt_integrity`.
6. A current orphan consume marker retained after its route and receipt are removed must
   raise `profile_search_consumption_orphan_unassignable`.
7. The same orphan marker with an expiry before the trusted clock must raise the same exact
   reason; age is not cleanup authority.
8. A complete authentic unrelated route/receipt/marker/call/reservation/ledger graph must
   pass integrity, remain byte-for-byte unchanged, and allow the actual SQL job repository
   to move the target job to `complete` after the deterministic downstream sequence.

## Authentic setup and persistence

- Each test uses the explicitly imported full-head real SQLCipher `migrated_database`
  fixture.
- Each case obtains a real factory/guard pair from
  `build_test_task1_accounting_factory`. Its provider and controlled-receipt operations all
  share one `BudgetEvidenceService` constructed from the same `keys.receipt` root/key ID
  and the exact local clock used by the guard.
- Search chains use the main-owned authentic transaction helper: real reserve, route persist and
  consume, mark-sent/network-starting, signed exact provider usage, provider finish, guard
  settlement, unique ledger insertion, and controlled receipt storage.
- The pending module depends on the main-owned helper's approved test-only optional
  `turn_id: UUID | None = None` and `record_receipt: bool = True` keywords. The mixed case
  supplies the first route's turn to the second authentic reserve/route/accounting chain
  and sets `record_receipt=False`, so the second chain genuinely finishes and settles but
  does not compete for the same receipt key. It asserts the same turn before constructing
  the one canonical multi-route receipt. This isolates mixed subject/household validation
  from wrong-turn rejection. The published helper signature/body was source-verified at
  SHA-256 `1c25af9b65418b21eb2676b0b73573b08db2f9c5a42b786e58dcb7025ccb53ce`;
  that main-owned file is not part of this preparation's ownership or freeze.
- A real command/auth binding is passed to `SqlProfileDeletionJobRepository.begin_or_resume`,
  followed by the actual repository's `mark_backup_reconciliation_pending` with its
  deterministic tombstone ID. The profile is then placed in the already-revoked upgrade
  shape. No test calls profile destruction.
- Receipt, missing-route, and orphan-marker defects use only bounded fixture mutations after
  an authentic chain exists. Valid-shaped changed receipts are revalidated by the actual
  receipt model and stored as canonical bytes.
- Every `run_sync` callback returns only detached primitives. Every created factory is
  awaited through `aclose()` on setup failure and in each test's `finally` block.

## Ordering and immutability evidence

Failure cases capture complete persisted rows for all search routes/receipts, consume
markers, provider calls, budget reservations, cost ledger, the exact profile deletion job,
the target profile/session, and managed backups. The exact snapshot must be unchanged after
the expected pending error; the actual repository must still enumerate exactly one
`backup_reconciliation_pending` job.

The failure-only downstream object raises if session replay, action-result cleanup, backup
deletion, WAL checkpoint, post-delete archive creation, or catalog post-delete creation is
called. This object is solely an ordering tripwire: the behavior under test remains the real
SQL source-integrity adapter and real service/repository path.

The positive control uses deterministic ordered ports for those downstream boundaries and
asserts this sequence after integrity succeeds:

1. session replay;
2. action-result cleanup;
3. containing-backup deletion;
4. WAL checkpoint;
5. post-delete archive boundary;
6. catalog post-delete creation;
7. actual SQL job-repository completion (proved from its persisted row and empty pending
   enumeration).

The positive test deliberately does not claim that a physical archive was created or
verified. Actual archive correctness remains in the separate backup/no-resurrection suite.

## Required implementation assumptions

1. `SqlProfileDeletionSourceIntegrity.require_profile_search_cleanup_complete` will open a
   read-only UoW, invoke the shared graph validator, and explicitly roll back.
2. `ProfileDeletionService._finish_pending_backup_reconciliation` will invoke that source
   integrity call before sessions, action results, backups, WAL, archive work, or job
   completion.
3. The four approved reason codes and their precedence remain the released contract:
   retained target evidence, receipt orphan, receipt integrity, and consume-marker orphan.
4. `ProfileDeletionService.reconcile_pending()` remains the public startup reconciliation
   seam and continues to consume actual jobs from
   `pending_backup_reconciliation_jobs()` without requiring unavailable replay authority.
5. A valid unrelated complete graph is read-only during reconciliation and cannot be
   deleted, rewritten, or treated as target evidence.
6. The full-head fixture retains the accounting, provider, search, lifecycle, and managed
   backup tables required by the authentic setup.

## Explicit limitations and freeze

These tests prove the pending-job integrity gate and its downstream ordering only. They do
not substitute for direct destruction transaction tests, authenticated open-job replay,
real archive construction/inspection, or the standalone read-only SQL-trace integrity
suite. The positive downstream ports are deterministic boundary recorders, not real backup
or WAL implementations.

Both owned paths are frozen at source handoff. The root owner must review them before
transferring the test module to the sole implementation/runtime owner.
