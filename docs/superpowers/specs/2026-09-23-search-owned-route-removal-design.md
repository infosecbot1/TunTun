# Owned ordinary search route removal

2026-09-23. Adopted small internal repair under the user's delegated design
authority. This fixes the actual live cleanup path; it changes no persistent
schema, signing policy, consent timing, identity selection or household API.
Implementation is not released by this spec alone. Full Phase 1 remains the goal.

## Evidence and choice

Current native persistence baseline fe7d9b/session53444/3d0cc5: two failures,
five passes, one inherited warning, 4.03s. Both genuine signed route cases delete
the source but leave one status index where zero is required. Handoff `_clean`
also discards its actual ownership at both route close sites, can retry after an
early close failure, and can erase cleanup ownership with an unresolved original.

Considered: let the generic turn-ID deletion update status (cannot establish the
live slot's captured revision/owner); replace the whole lifecycle system now
(unnecessarily joins historical, consent and terminal-completion policy); add an
exact zero-or-one-current-route operation to the existing cleanup owner (chosen).
This coherent repair includes authority, atomic SQL, native cancellation/entry/
exit, acknowledgement, bypass rejection and the actual workflow callers.

Native full-release observation and the shared read-only unsent accounting proof
are accepted prerequisites, not work to repeat. Their root verification reports
are `search-original-release-root-verification.md` and
`search-unsent-budget-proof-root-verification.md` under `.superpowers/sdd/`.

## Scope and ownership

Add mandatory `SearchRouteTurnLifecycle.close_owned_turn(*, handoff, record,
cleanup, reason)`. First require the actual handoff cleanup owner and
`handoff.routes is self`. Use exclusively that handoff's existing native factory,
repository and bridge. Do not add independent constructor dependencies, compare
observing factory callables for identity, retain invocation state on the shared
lifecycle, accept optional ownership, or create a replacement bound service.

Split route and citation ports. Both live `_clean` sites call the owned route
method; citations retain their existing turn/reason interface. Keep unowned
`_direct` separate; turn IDs do not acquire live or historical write authority.
Workflow constructor validation and exact composition tests require the owned
method, and repository ports require capture/removal methods. Use TYPE_CHECKING
owner imports where needed to avoid reciprocal runtime imports.

## Private retained attempt

Add one separate route-removal attempt to the status slot, mutually exclusive
with its ordinary attempt. It retains an opaque identity-only preparation token,
exact original cleanup-task identity, settlement Future, original admitted start
and acknowledged cursor, exact original UoW, observed real transaction ID,
entry-settled/bound flags, capture-started/stored/sealed flags, complete primitive
capture, classification, optional immutable lifecycle mutation permit, claim and
required candidate. A bounded last token/disposition enables exact duplicate ack;
it is not a history and retains no task/original/capture after resolution.

Prepare only on the actual closed, nonretired, nonfinishing slot after prior
original settlement. Capture the acknowledged cursor, never a refreshed SQL
revision. A missing cursor permits only proof of this admission's empty target
set. Note the exact factory-returned original before awaiting entry; ignore entry
return aliases. Native property reads and SQL stay outside the bridge lock.

Successful bind pins the active original's real ID and sets entry-settled/bound.
Exceptional entry, or failed binding before a successful bind, settles entry
without binding and observes any actual ID without granting worker permission.
Once settled unbound it cannot later bind. Never convert an observed ID back to
no transaction. Read, claim and candidate gates all require successful binding.

Factory failure can abandon only the same unnoted preparation. Once returned,
the original remains owned through entry, callback, commit, exit and same-task
`aclose` recovery. No replacement original or foreign-task recovery is allowed.
The separate native `terminal_release_complete` observation is required; it is
not itself commit/rollback evidence or write authority.

## Retained capture and sealing

Repository `capture_route_removal_in_uow` uses its own worker facet to authenticate
the exact preparation and bound transaction before reading, including empty
results. A different bridge's repository therefore rejects before any write.
The read gate marks capture started once. The worker validates and retains the
entire checked immutable primitive tuple capture before returning only `None`.
Repeated capture rejects, even if equal. There is no caller-supplied descriptor,
new bytes-envelope codec or returned envelope identity used as provenance.

Closed tuple structure and all leaves are exact, bounded builtins; convert UUIDs
to bytes and times to validated storage strings. Keep no SQL rows/mappings,
models, closures, worker UoWs or mutable objects in the capture. Validation occurs
outside the bridge lock. Only validated closed values are compared inside it.

The loop seals using only the exact preparation token. It verifies same owner,
original, active outcome, unchanged admission/cursor and stored capture. Unsent
and preserved targets obtain an immutable lifecycle permit with the exact fence;
checked empty is explicitly sealed with **no fabricated mutation permit**.
Sealing never mutates an already-frozen permit. Cause fields remain None: resource
removal neither acknowledges nor authorizes terminal cleanup causes.

Before its first write the repository reopens the complete target set and all
proof, creates a local observed capture, and asks its facet to claim against the
retained capture by exact deep equality and identity checks under the lock. Claim
precedes financial, consume, source, status and outbox mutations. No SQL or native
accessor executes under that lock. Lost read-result delivery cannot seal, claim,
refresh or replay an attempt.

## Source proof and classification

Require complete coverage. Exhaustively scan canonical route sources and indexed
targets for the exact admitted turn; reject malformed, missing, extra, legacy or
other-operation targets. The ordinary specialization accepts zero or one target,
not a hidden historical batch. Verify household pointer/watermark, current/index
mirror, exact captured operation key/revision/admission/session, canonical source
bytes and strict accounting/receipt/state proof. SQL's latest revision never
replaces the captured revision. The canonical route contract has no revision;
compare its exact persisted UTF-8 bytes, not a reserialization.
Nonterminal current session equals the admitted session. An authentic preserved
answered/rejected current instead has the required null terminal session; its
retained route still binds the original admitted session. Do not reject genuine
receipt preservation by requiring that null field to equal the original UUID.

Unsent means the shared real proof establishes unconsumed not-claimed, consumed
claim-begun, or already released/finished with the corresponding authentic marker
and call evidence. Sent/settled is a distinct preservation branch only after full
strict proof. Validation=true continues to require settled successful accounting;
the phase name alone cannot make such a route unsent. Missing an expected route
or index is corruption, not checked empty.

Checked empty with a cursor requires no expected route/receipt and a fully proved
empty target set for that same cursor. With no acknowledged cursor, prove absence
for the admitted operation and turn; an unrelated preceding completed current
must not be borrowed as this admission's cursor or starting revision.

## Atomic writer

For a proved unsent target, use the existing genuine release helper (which again
validates proof) and exact affected-row checks. Close only the captured begun call
and release its reservation. Delete a consumed marker by its exact captured
id/operation/scope/idempotency-key/state/expiry; never broadly delete markers for
an unconsumed source. Delete canonical source by exact key and BLOB byte equality.
Delete index by exact household, route, operation, sequence, captured revision,
ordering, turn, reservation, issue time, phase, validation and null receipt.

CAS the surviving current once: same household/operation/sequence/revision,
admission/session, phase/validation, source pointers, cleanup=0, stored timestamps
and null receipt/audit; set route NULL, phase closing, revision r+1 and transition
time. Preserve reservation, validation, admission/session, household pointer,
watermark and pending cleanup. Do not run strict mirror proof in the temporary
middle state between deletes and current CAS. Reopen it after consistency.

Record an immutable surviving-cursor candidate before worker return. Same key,
r+1, closing, unchanged validation, cleanup false, no route/receipt/audit, and real
reopened reservation/call/cost IDs are required. A legitimate consumed route may
add its real call ID even when the earlier acknowledged cursor predates consume;
do not require stale accounting IDs to remain empty. No removed-operation effect,
terminal source, cause acknowledgement or slot retirement is produced.

Preserved sent/settled keeps source/index/current/finance unchanged and records a
distinct verified preservation candidate. Both nonempty branches enqueue the
genuine reconciliation outbox in this same original: actual route ID for removed
unsent, empty revoked IDs for preservation. Subject and IDs come only from checked
retained proof. Checked empty writes nothing and deliberately rolls back.

Any failed predicate or outbox failure rolls the entire transaction back. Old
generic destructive-helper callers must whole-set preflight before their first
financial mutation and reject an unprepared indexed/current-linked removable
target. Complete coverage plus a missing index is corruption, not permission for
legacy fallback. Earlier writes in the calling transaction must also roll back.
This guard is not a substitute for the still-required authentic historical and
consent removal workflows.

## Exit, acknowledgement and failure retention

The same actual cleanup task fully exits/recovers its exact original and then
acknowledges it. Preserve the first exception object; cleanup/ack failures add
content-free secondary notes. Never infer outcome from an exception or delivery.

| Observed exact original | Result |
| --- | --- |
| Settled unbound entry, no ID ever observed, outcome None, native release exactly True | No transaction; no rollback or cleanup-success claim. |
| Settled unbound entry, genuine not_started, matching ID, outcome exit complete and native release true | Never started; not rolled back. |
| Genuine rolled_back, matching ID and both complete indicators | Clear attempt; checked-empty only if the exact bound empty capture was sealed. No cursor change. |
| Genuine committed, matching ID and both complete indicators | Require bound/sealed/claimed and its retained candidate; install one unsent cursor or preserve the unchanged sent cursor. |
| Unknown, incomplete, mismatch, committed without required candidate, unexpected failed-entry commit | Retain original and attempt, remain fenced and unresolved. |

Known committed cancellation installs the retained candidate only after full
release, then propagates the original cancellation. Ack releases bounded retained
references outside the lock and never changes causes, acknowledged generations,
applied scopes, cleanup_complete, finish proof or retirement. Late close causes
remain recorded and pending; they do not revoke this cause-neutral removal.

After failed recovery, publish a done settlement signal while retaining unresolved
state so observers report pending recovery instead of hanging. A done signal is
not proof of successful exit. Native recovery is attempted before the original
task returns; no new cross-task recovery service is invented.

Every ordinary issuance/retry/claim, suspend publication, finish and retirement
gate must account for this separate attempt. Pending lookup includes noted but
unbound entry. `finish` must check pending state before its one-shot flag, lease
release or record cleanup; it must not erase the original owner. Early owned
close failure sets drained=false and cannot retry through the later scope loop.
Fallback ownership is retained while its exact original is unresolved.
The finish guard covers retained ordinary originals too: failure while draining
the preceding body transaction must not let finally erase that recovery owner.

## Verification and delivery boundary

Use actual migrated SQLCipher, real signed start/reserve/route producers, actual
`_request`-created cleanup task, native originals and real empty citation manager.
Migrate both failing persistence cases and the sent case without dropping existing
finance/marker/outbox assertions. Prove r3→r4, preserved admission/session/validation/
reservation/watermark and strict post-write selection. At immediate owned-method
return, cause acknowledgement/scopes remain unchanged. Outer cleanup still reports
pending recovery because terminal/completion Gate B is not implemented here.

Add genuine empty/rolled-back-start, wrong-owner/bridge/token/original, duplicate
capture/claim, stale/extra/missing source, SQL-trigger rollback at every destructive
stage, late cause, result loss, commit cancellation, failed/partial entry, incomplete
close/source release, unknown commit, missing candidate and acknowledgement failure
cases. Recovery must execute in the actual original cleanup task, never fixture
teardown. Prove old helper cannot partially mutate a mixed selected set before
rejecting an indexed target. Existing body/receipt/finish regressions stay intact.

Implementation scope: status_writes.py, operation_handoff.py,
search_status_repository.py, route_authorization.py, workflow.py; exact affected
test fixtures and tests identified in the implementation plan. No production
container constructor change is needed. No schema/dependency/Git/network/install/
credential/native-capture/provider/Reachy/VPN operation is authorized. Historical,
consent, receipt/terminal completion, startup, API/UI, identity/privacy and real
home/elapsed acceptance remain required parts of full Phase 1.
