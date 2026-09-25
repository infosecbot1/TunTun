# Owner Approval Snapshot Implementation — Independent Review v2

## Review basis

Read in full:

- `.superpowers/sdd/owner-approval-snapshot-implementation-brief.md`
- `.superpowers/sdd/owner-approval-snapshot-implementation-review.md`
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py`
- `tests/integration/storage/test_owner_approval_snapshots.py`
- the corresponding before-copy under `.superpowers/sdd/owner-approval-snapshot-implementation-before/`

The frozen bytes matched the supplied hashes at review time:

- source: `20a372fd00b60f631fd69cb782fe475776c0357b2fe0e7f1fb8778ffabf2ec0e`
- test: `5a6fbbcb6c8b976d710376b1c416b910908063896c7d6b6a7b50a239ea2dc356`

This was a source-only review. I did not import the graph, execute SQL, or rerun tests because the author owns the live full SQL and later combined gates.

## Verdict

**Spec Compliance: Approved, conditional on the already-required full SQL and combined gates completing successfully.**

**Task Quality: Approved, conditional on those same gates.**

I found no Critical, Important, or Minor source/test finding in the frozen packet.

## Findings

None.

## Review evidence

- The selector projects explicit scalar columns only; `_COLUMNS` omits private draft/body fields, and the table/column/association fragments are closed internal constants rather than caller-controlled SQL (`owner_approval_snapshots.py:23-62`, `207-252`, `262-278`). The SQL-observer test first proves the observer detects a private-column read and a write, verifies rollback restoration, then requires the actual two-stage read to contain neither writes nor private columns (`test_owner_approval_snapshots.py:607-708`).
- Worker-boundary conversion rejects non-canonical UUID text, non-UTC/non-canonical stored times, invalid versions/markers, malformed bytes, invalid enums, and invalid provider names before returning primitive snapshot data (`owner_approval_snapshots.py:126-198`). Tests exercise typed scalar transfer, non-canonical UUID rejection, real-schema version rejection with restoration, and invalid calendar-time rejection (`test_owner_approval_snapshots.py:399-423`, `481-490`, `607-648`, `813-824`).
- Stage one is household-scoped, retains elapsed/inactive candidates, probes the combined action-plus-memory 4,096 limit, and retrieves request/event evidence only for selected candidate IDs in bounded parameterized batches (`owner_approval_snapshots.py:207-253`). The tests cover household exclusion, retained elapsed/inactive state, 4,096 success versus 4,097 denial, missing/legacy/cross-linked evidence, and 129 authenticated IDs without per-request N+1 behavior (`test_owner_approval_snapshots.py:434-604`).
- Stage two validates the exact nine-field selection shape, canonical sorted/unique UUID vectors, and the cumulative authenticated-envelope/support budget (`owner_approval_snapshots.py:313-346`). It expands every adopted association route—including references discovered from prepared rows and claims—and returns deterministic table/UUID order (`owner_approval_snapshots.py:298-346`). The tests cover original claim plus later receipt, absent retained rows, contradictory associations, prepared-reference union, enrollment result/create-grant union, exact cancellation target, and same-subject inventory exclusion (`test_owner_approval_snapshots.py:711-887`).
- `_Support.select` batches at 128, paginates by the physical row identity, deduplicates the same row reached through multiple routes, rejects conflicting duplicate material, and continues probing even after the remaining unique capacity reaches zero (`owner_approval_snapshots.py:256-296`). The corrected capacity tests establish exactly 4,096 unique rows versus a later unseen overflow and a full 128-row duplicate enrollment page before the unseen 129th row (`test_owner_approval_snapshots.py:924-1047`). This closes the earlier review's duplicate-page-loop concern.
- The real-schema witnesses now avoid writing generated columns, perform destructive version probing inside the actual caller-owned unit of work, roll it back, compare restored bytes, and successfully reread afterward (`test_owner_approval_snapshots.py:505-563`, `607-648`, `890-921`). This closes the earlier review's transaction-fidelity concern.
- Enrollment household binding is derived through the real subject join, and the test confirms enabled foreign keys prevent a selected enrollment from being detached to a missing subject (`owner_approval_snapshots.py:50-61`; `test_owner_approval_snapshots.py:1050-1066`). Cross-household/wrong-subject retained support remains visible to the pure verifier rather than being silently filtered (`test_owner_approval_snapshots.py:827-864`).

## Qualifications / cannot verify in this component

- The author's full SQL module gate and later combined gate were not terminal evidence supplied to this reviewer. Acceptance should remain conditional on their successful terminal results and unchanged frozen hashes.
- These selector tests appropriately synthesize some retained support/evidence rows to exercise selection and corruption behavior. They do not, and this storage-only task is not expected to, prove semantic writer placement, endpoint authentication/authorization, or final HTTP projection behavior.
- Final authenticity, association coherence, and approved/unavailable reduction belong to the already-separated pure history verifier and downstream reader/HTTP tasks; this review does not treat selection of contradictory retained rows as acceptance of those rows.
