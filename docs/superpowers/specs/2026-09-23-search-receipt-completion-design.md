# Receipt-backed search completion and next admission

2026-09-23. Root design under the user's delegated small-design authority.
Source grounded, awaiting independent design review and implementation planning;
this document is not a production edit, runtime release, or completion claim.

## Objective and authority

Complete the already required receipt-backed producer path: acknowledge a live
cleanup request without changing the receipt outcome, persist cleanup completion
only after actual successful body finish, and admit another operation in the
same household without altering the predecessor's receipt or accounting.

Both outcomes are mandatory: `answered_with_citations`/`answered` and
`no_accepted_public_sources`/`rejected`. Normal answer completion and live-owner
close are distinct entry paths to the same durable completion rule. This is one
part of full D/Phase 1, not a replacement objective or acceptance waiver.

Controlling existing contracts under `.superpowers/sdd/`:

- `search-status-task3-repository-blueprint.md`, sections 4, 6, 10.3 and 10.4.
- `search-status-private-bridge-execution-contract.md`, especially section 5,
  plus its root adjudication and acceptance.
- `search-status-receipt-completion-next-source-map.md`, full source inventory,
  SHA-256 `ee11be154dc1202da3912789e4aeb6cf7c4fa4441102ca97f6b2970cb994cf53`.

The new decisions here concern private lexical writer placement and precise
classification of an obsolete cleanup request. No consent, identity, audit,
public API, schema, lease or task policy changes are adopted.

## Investigation and alternatives

Current `workflow.answer` discards the real finish permit. `_clean` has neither
an authentic close-request writer nor a completion writer. The repository admits
only active-body transitions and unconditionally rejects an existing current
operation at start, even if its completion were genuinely recorded. These are
four connected missing seams, not a failing-test fixture problem.

1. **Selected:** phase-specific private lexical methods on `_OperationHandoff`,
   supplied the same required native factory and repository as its workflow.
   That owner already controls close, original acknowledgement and the exact
   finishing task. This avoids a new service ownership cycle or callback broker.
2. Workflow-only callbacks passed into cleanup would share dependencies but add
   an indirect owner/callback relationship without simplifying the lifecycle.
   Do not choose this for the repair.
3. Completion-only SQL would be smaller but leave live close and same-household
   replacement broken. It does not meet the existing required final behavior.

The selected private wiring is a small implementation design change. Major
consent parking and identified-subject choices remain unanswered and unadopted.

## Global constraints

- Work only in the existing `live-cloud-production-composition` worktree.
- Preserve all unrelated dirty work. No Git writes, commits, pushes, PRs,
  cleanup, installs, downloads, dependency synchronization or `uv run`.
- No external service, browser/listener, SSH, VPN/Reachy/provider action, native
  capture, installed database, Keychain or real credential access.
- One explicitly transferred Python/SQL/test/static owner; all other agents
  remain source-only. A live handle is never restarted because a wait expires.
- Real native originals and same-task exit/recovery only. No UoW proxy,
  fabricated transaction outcome, receipt, finance, terminal candidate or owner.
- No optional production completion writer, status bypass, public retry,
  service-held history, second lease, new cleanup task or generic mutation broker.
- Public observers remain read-only. No source repair/backfill or invented
  audit-backed terminal result. Unknown/incomplete outcomes stay fenced.
- All original tests retain their intent. No xfail/skip, caught-to-pass failure,
  fabricated cleanup bit or new graph to escape an unfinished predecessor.

## 1. Private interfaces and dependency graph

Add required native-factory and repository dependencies to `_OperationHandoff`.
Use local structural protocols for the factory/original and repository; do not
import the workflow or concrete SQL adapter into the handoff. The workflow's
existing repository protocol includes the completion method and passes its
exact existing dependencies to the handoff. Container wiring still supplies
one graph, not a second factory/repository/bridge.

The handoff owns these phase-specific methods:

```python
async def _write_receipt_close(
    self, record: _Record, cleanup: _Cleanup
) -> Literal["committed", "superseded"]:
    # committed: known committed/full-exit/ack close event.
    # superseded: proven obsolete selection; a new event must be selected.
    # All independent failures propagate.

async def _write_receipt_completion(
    self, record: _Record, *, ownership: SearchStatusMutationPermit
) -> None:
    # Return only after known committed/full-exit/ack completion.
```

These are not generic SQL callback entry points. Close issuance occurs inside
the first method after checking the actual cleanup owner and committed cursor.
Completion consumes only the exact permit returned by real `finish` in the
designated task; it cannot call `finish` again or manufacture another permit.

Repository entry points retain the accepted signatures:

```python
transition_in_uow(uow, *, key, expected_revision, phase,
                  validation_entered, event, ownership) -> int
mark_cleanup_complete_in_uow(uow, *, key, expected_revision, ownership) -> int
start_in_uow(uow, *, household_id, operation_id, turn_id,
             context_session_id, admitted_at, ownership) -> SearchOperationKey
```

No change to public status evidence is needed. Preserve the parsed current-row
cleanup bit as a private `_StatusRow` field; index rows have no such column and
retain a discriminated absent value. Do not add a schema flag to the index or
expose it as new write authority.

## 2. Receipt-preserving close and completion SQL

Extend the closed transition relation only for actual cleanup-owned
`close_requested` on authentic answered/rejected rows in this package. Keep
the existing active-body relation intact. Non-receipt, restart and audit-backed
events remain subject to their separate implementation/source requirements.

Both writers claim the exact permit before mutation. They check exact type,
owner kind/event, captured key/revision, real native original identity, full
source tuple and exact current household pointer/current/index equality. Sample
the trusted clock once, require nondecreasing transition time, and reopen the
existing canonical route, genuine accounting and exact signed receipt proof.
The route's original session must agree with the permit's admission; the
terminal SQL session is intentionally NULL and must not be compared as though
it were still an active session.

The close edge preserves receipt-derived phase, validation=true, NULL session,
all source pointers and cleanup=false. Completion requires kind `finish`, event
`mark_cleanup_complete`, the same genuine terminal proof and cleanup=false;
it changes only cleanup to true and transition/revision metadata. Each writer
advances current and exact bound index revision once, in one original UoW with
exact row counts. Predicates include the captured old key/revision and expected
terminal/source fields. Reopen the resulting copies before recording the real
candidate. The candidate retains `terminal_source_kind='receipt'` and the exact
receipt ID; only completion has cleanup_complete=true.

No source row, receipt bytes, reservation/call/ledger/consume marker or receipt
outcome changes. No SQL transaction may commit one projection without the other.
Already-complete, mismatched, corrupted, missing or unsupported source forms
reject rather than repair. Arbitrary terminal refresh remains forbidden.

## 3. Lexical original ownership and error rules

Each private writer creates its next original from the required factory, enters
it, binds the exact permit, performs its one synchronous repository callback,
commits, fully exits (recovering with that original's `aclose` if necessary),
and acknowledges only its real outcome. Match the current phase-writer shell:
retain the first BaseException, add content-free notes for secondary exit/close/
ack failures, and do not leave another task to finish the original.

A commit return or callback result is not acknowledgement. Unresolved outcome,
incomplete exit or failed acknowledgement cannot unlock B. Known commit plus
lost delivery retains the committed acknowledgement and preserves the primary
failure. Completion acknowledgement retires and clears the slot; never call
acknowledge or the CAS again merely because delivery failed afterward.

After affirmative completion rollback/full-exit/ack, the same actual finishing
task may explicitly call existing `status_retry` and then
`_write_receipt_completion` with the identical permit, never another `finish`.
The completion writer does not implicitly rearm an acknowledged attempt. No automatic indefinite
retry or public retry API is introduced. A factory/entry failure before binding
preserves the unbound exact attempt and propagates. An abandoned finishing task
does not transfer authority to a closer; real restart ownership remains separate.

## 4. Cause supersession is not an arbitrary retry

Additional close causes before claim invalidate the old selection; after claim
they leave that admitted transaction intact and require another close event
after its outcome/exit/ack. Cleanup `status_retry` remains forbidden: select a
new actual event using the unchanged or newly acknowledged committed cursor.

Distinguish two cases without matching a generic PermissionError string:

1. After successful native entry, but before bind, the lexical cleanup method
   can observe that its own just-issued token was removed by a newer actual
   cause generation. Require the same current record/cleanup, unchanged receipt
   cursor and no pending attempt. Do no mutation; fully roll back/exit that
   original. Return superseded only if all entry/rollback/exit work succeeded.
2. If already bound, introduce private `_CleanupCloseSuperseded(PermissionError)`
   at the bridge worker's claim boundary. Emit it only after exact attempt,
   token, original transaction-ID and active native outcome checks establish an
   unclaimed, revoked `cleanup/close_requested` token and a newer actual cause
   generation. All other invalid tokens still reject normally. The lexical
   writer may consume this exact signal only after that same original is
   affirmatively rolled back, fully exited and acknowledged rolled_back.

Do not let concurrent generation advancement hide factory, entry, callback,
storage, cancellation, exit, recovery or acknowledgement failures. After-claim
cause changes never emit this signal. No user-visible policy or authority is
created by this narrow internal diagnostic subtype.

## 5. Actual producer sequencing

Normal `workflow.answer`: produce/ack the genuine receipt and retain existing
post-await ownership fences inside the body-failure handling block. Then, at a
separate finish boundary, call actual `finish` exactly once; require the returned
receipt-completion permit; await its lexical completion; only then return the
answer. A finish/completion exception preserves the error and pending/fault
state without calling `failed`, whose precondition requires a live body. Even
if a raising finish leaves `record.lease` non-null, that is not proof that the
lease can be reused or finished again. Do not
change no-web behavior into receipt success or waive its Gate B obligation.

Live `_clean`: immediately fence new body issuance as now; drain the prior
owned original before opening any new mutation UoW; acknowledge the current
generation receipt-preserving close; perform existing early transport closure
and producer-quiescence/resume behavior; apply the existing narrow/wide scopes.
After any await, if a new generation arrived, select/ack its new preservation
event and apply any new scope. Duplicates do not create revisions; a new cause
in an already-applied narrow bucket still needs its own durable acknowledgement
but does not repeat the already successful resource scope.

Immediately before finish, synchronously require all scopes applied, no setup
or resource failure, no unresolved original, and matching current/acknowledged
generation. No await separates this check from actual `finish` and sealing.
Then await completion with that exact token in the same cleanup task, even
though finish cleared `record.cleanup` and its lease.

Separate resource release on failure from successful durable completion.
Resource/setup/cancellation/finish errors mint no success proof or completion
SQL. Preserve the original error if release itself also fails. Existing
non-receipt cleanup remains visibly pending where its terminal source is absent;
it is not assigned a fake receipt or terminal audit to make tests pass.

A close arriving after actual finish follows the existing invocation-local
direct-close contract; it cannot reopen or retarget the sealed completion owner
or mutate a replacement slot. Historical/direct destructive authority and
consent parking are not adopted here.

## 6. Completed-predecessor replacement

Under B's genuine one-shot start claim, reopen A via the exact household pointer,
prove its receipt terminal state and cleanup_complete=true, and retain its old
key/revision plus pointer/watermark. Reject active, incomplete, corrupt or
unsupported A. Check B UUID conflicts and int64 exhaustion before allocation.

Within that original transaction delete only A's exact replaceable current row,
insert B at revision zero/starting with no sources, and compare-and-swap the
observed old pointer/watermark to B with sequence+1. Keep the existing NULL-old-
pointer path for a genuinely empty current. Do not delete A's index, canonical
route, receipt or finance, reset a watermark, or adopt the latest row for a stale
callback. Any failed current deletion/insert/pointer CAS rolls back everything.

The process bridge must still block B until A's completion commit/full exit/ack.
The SQL cleanup bit alone is not permission to bypass that process fence.

## 7. Required proof and integration scope

Genuine RED/GREEN tests must cover all nine families in the source map:
both normal outcomes; receipt-preserving live close; before/after receipt claim;
before/after cleanup claim and new/duplicate scopes; actual resource/setup/finish
failure; both CAS failures and exact same-task finish rollback retry; native
cancellation/lost-delivery/unknown/incomplete-exit/secondary failures; genuine
same-household A-to-B; adversarial source/current/index/time/no-repair cases.

Use real `answer_fixture` and receipt stores, with actual route lifecycle for
positive close. Same-household replacement updates the fixture's admission and
BOTH workflow/handoff resolvers while retaining its factory/bridge/repository.
The existing bridge replacement helper changes household and is not this proof.
Read current cleanup and index revision using native primitives; the retained
index has no cleanup-complete column. Retained receipt/accounting must remain
byte-for-byte equal through A completion and B admission.

Expected un-interleaved revisions: receipt 6 -> normal completion 7; receipt 6
-> close acknowledgement 7 -> cleanup completion 8. More real generations add
their own revisions. Check actual original exit/ack order, not just final rows.
Engine/handoff stages named `receipt` that pause before actual persistence are
not receipt-backed success cases; their remaining Gate B failures stay visible.

Production edit scope: `services/search/operation_handoff.py`, `workflow.py`,
`status_writes.py`, and `adapters/sqlcipher/search_status_repository.py` under
`apps/core/src/tuntun_core/`. No other producer/policy edit is implied.

Required constructor migration includes `tests/fixtures/search_status_owned.py`,
unit status tests, status mutations and bridge transactions. Existing isolated
probe-only tests may supply explicitly fail-if-called writer dependencies; they
cannot be reused as genuine completion evidence. Positive integration tests
use the real native factory and real repository. Preserve existing assertions.

Add dedicated receipt-completion and completion-shell integration modules;
extend original answer-path, receipts and same-household two-pass assertions.
Full explicit affected/related suites and statics, source diff/manifest, genuine
failure classification and independent review remain required. Source freeze1
is unchanged until its test owner hands back and root verification is complete.

## 8. Remaining full-scope obligations

This design does not complete ordinary unsent source/index removal, Gate B
audit-backed terminalization, consent/profile lifecycle ownership, startup,
publication/API/UI, production identified subject/privacy/probe composition,
installed/home qualification, timed soaks/trials or release. Those requirements
remain part of the active full Phase 1 goal. No Git or external hold is lifted.
