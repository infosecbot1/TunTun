# Ordinary removal capture and failed-entry identity

2026-09-23. Root consolidation of source-only repository/owner reviews. This is
input to the ordinary removal design, not implementation release or completion.
It supersedes the earlier suggestion to return a capture envelope to the loop.

## Capture must remain private

The repository worker retains the entire checked immutable primitive capture in
the exact bridge attempt before returning `None`. The owning loop seals only the
exact preparation token, never a caller-provided descriptor. Native result
snapshotting means envelope identity returned across `run_sync` is not provenance;
a boolean saying a read occurred is also insufficient. A nonce bound to all
content would duplicate the retained capture without removing the need for it.

Worker APIs distinguish capture scope, capture recording, sealed write scope and
write claim. All require exact preparation, original transaction, captured
admission/cursor, closed nonretired slot, and no competing attempt. The read gate
marks capture started once. Recording stores once; even an equal repeated capture
rejects. The capture consists solely of bounded exact builtin primitive tuples;
no rows, mappings, models, mutable objects, handles, closures or transactions.
Validate the closed shape outside the bridge lock before retaining it.

The loop verifies actual cleanup-task ownership and active exact original before
sealing. Empty captures are explicitly sealed without inventing a mutation permit.
A removable target receives an immutable lifecycle permit with exact source fence.
The sealed writer reopens and proves the complete source/accounting set, constructs
the observed primitive capture, then claims under the bridge lock after exact
deep equality. Claim precedes every financial, source, status and outbox write.
SQL and transaction-outcome property access remain outside the bridge lock.

Empty is read-only rollback/full-exit acknowledgement. Sent/settled preservation
has a claimed, checked no-status-effect completion and genuine same-original
outbox; unsent removal retains the reopened cursor candidate before returning.
The owner-side effect accessor supplies only checked subject and disposition;
revoked IDs come from the retained fence. Lost capture delivery grants no sealing,
writing or replay authority. The worker never calls `asyncio.current_task()` or
settles an event-loop future.

## Failed entry: observation is not worker authorization

Retain one observed transaction ID plus `entry_settled` and `bound` booleans, not a
second failed-entry identity. Note the exact original before its entry await.
Successful binding requires unsettled entry, active exact-original outcome and
incomplete release; it atomically pins its real ID and sets both flags true.

After exceptional entry unwinds, an exact-cleanup-owner failure observation marks
entry settled under the lock, reads outcome/release outside it, rechecks identity,
and pins or compares an actual non-None transaction ID. It leaves `bound=False`
permanently. Observation failure retains the original and settled flag; preserve
the entry exception while still attempting same-task `aclose()`. Every worker
capture, claim and candidate gate additionally requires `entry_settled and bound`.

Acknowledgement reobserves the retained original after original-task cleanup. It
may pin the first real ID only on this settled/unbound failed-entry path. Once an
ID was observed, a later None must never be interpreted as no transaction.

| Entry result | Required acknowledgement |
| --- | --- |
| Factory raises before returning original | Only exact owner abandons exact unclaimed preparation with original None; no transaction/rollback claim. |
| Preallocation None | Settled, unbound, no ID ever observed and native release exactly True; acknowledge no transaction, not rollback. |
| Real not_started | Actual matching ID, outcome exit complete and native release complete; never call it rolled back. |
| Partial BEGIN then rolled_back | Matching real ID and both complete indicators; clear attempt without cursor/cause advancement. |
| Active or incomplete | Retain attempt/original/ID; only original task recovers and reobserves. |
| Unknown, even fully released | Unresolved and fenced; release does not prove rollback. |
| Unexpected committed on failed entry | Unresolved: no bound worker, claim or cursor candidate authorizes acknowledgement. |

No replacement original, foreign-task recovery, manufactured outcome, caller ID,
cause acknowledgement, resource-scope completion, slot retirement or Gate B is
granted by any of these observations. All full Phase 1 obligations remain open.
