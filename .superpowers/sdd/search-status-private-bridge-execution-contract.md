# Search Status private bridge — executable internal contract

2026-09-23. SOURCE-ONLY preparation for the accepted Task 3 repository blueprint
§4 and §10. This document narrows interfaces and sequencing; it does not reopen
the phase relation, Gate B, retention, audit policy or original-UoW contract.
Only this report was written. No production/test edit, import, runtime, SQL,
test, installation, external access, Git write or child agent was used.

## 1. Implementability verdict and corrected prerequisite

The bounded bridge and real handoff mechanics are implementable with the
accepted original transaction accessor. No UoW/facade change is needed. A
production-usable status writer remains dependent on the actual repository and
mandatory producer integration. The small bridge/handoff slice can establish
ownership and cancellation mechanics in staged tests, not production coverage.

Read in full: accepted blueprint §4 and §10; writer current source map;
transaction-outcome-contract.md; transaction-outcome-root-acceptance.md. The
writer map's missing-outcome claims are superseded by the accepted implementation.
Current protocols.py:14–45 defines the immutable observation and separate
TransactionOutcomeSource; unit_of_work.py:63–81, :149–174, :176–209 retains actual
state/identity; async_unit_of_work.py:126–130, :268–313 retains the original
snapshot through actual connection close, lock and result-source release.

Important source correction: the worker is typed UnitOfWorkProtocol but receives
the actual sync UnitOfWork. async_unit_of_work.py:363–373 calls operation(sync).
repository_facade.py:1577–1585 forwards that transaction into the repository
factory; it does not substitute an outcome-less transaction object. The data-only
restriction applies to callback RESULTS. The accepted real-adapter test
test_transaction_outcomes.py:336–355 already reads the worker's transaction ID
and compares it with the outer original async UoW's ID. Thus a separate narrow
TransactionOutcomeSource check on the worker is available without probing
_sync, widening UnitOfWorkProtocol, or sending a private handle across a result
boundary. A future adapter lacking that accessor must reject status mutation
before source writes; structural UnitOfWorkProtocol alone is insufficient.

## 2. Private values and bounded state

Use the existing SearchOperationKey and SearchOperationPhase in status_lifecycle.py.
Its positive admission_sequence and exact UUID validation remain unchanged.
Its process observation revision is never the SQL revision.

Only status_writes.py defines the following private machinery. Export the permit
type names needed for typed producer/repository arguments, but no public issuer.
Both permit classes are frozen/slotted/init=False/eq=False/repr=False, reject
normal construction, and are matched by object identity against the live slot.
Copying fields, copying a token, or constructing the same UUIDs fails.

SearchStatusStartPermit fields:

```python
_issuer_id: UUID
_process_epoch: UUID
_owner_nonce: UUID
_household_id: UUID
_operation_id: UUID
_turn_id: UUID
_context_session_id: UUID
_admitted_at: datetime
```

SearchStatusMutationPermit fields:

```python
_issuer_id: UUID
_process_epoch: UUID
_owner_nonce: UUID
_owner_kind: Literal['body', 'cleanup', 'finish', 'lifecycle', 'restart']
_key: SearchOperationKey | None
_expected_revision: int
_event: _WriteEvent
_sources: _SourceIds
_source_fence: SearchStatusSourceFence | None
_turn_id: UUID | None
_context_session_id: UUID | None
_cause_generation: int | None
_causes: frozenset[SearchCloseReason] | None
```

Cleanup failure/interruption terminalization and cleanup close_requested permits
capture both cause fields from the actual owner. Other body/source permits use
None; startup uses its distinct actual restart cause. These are bounded captured
values, not caller-supplied causes or an unbounded request history. §5 specifies
their atomic validation at worker claim and late-cause processing.

_SourceIds is a frozen method-free record containing optional exact UUID fields
reservation_id, route_authorization_id, receipt_id, provider_call_id,
cost_ledger_id, decision_audit_receipt_id; validate externally at construction.
An event-specific exact shape is mandatory, not permission to pass arbitrary
subsets. Receipt binding captures route/receipt/reservation IDs; other IDs are
captured when already known and verified again by the actual repository. No
receipt/audit content, money, callback, task, UoW, lease or _Record enters a permit.

_WriteEvent is exactly the accepted eight SearchStatusTransitionEvent values
plus 'bind_reservation', 'bind_route', 'bind_receipt', 'remove_route_source',
'mark_cleanup_complete', and 'remove_profile_projection'. These last six are
private discriminants for separate repository methods, not new generic phase
transitions. Profile removal retains its separately accepted source transaction.

SearchStatusSourceFence has only the accepted discriminated forms:

```python
# legacy: operation_key/current_revision are None
legacy_key: LegacySearchRouteKey | None
operation_key: SearchOperationKey | None
route_authorization_id: UUID
index_revision: int
current_revision: int | None
```

Exactly one key form; for the new variant current_revision is required when
current survives and absent for an already retained index-only target. The
legacy route ID equals legacy_key.route_authorization_id. A profile current
projection with no route uses a separate private captured operation-key/revision
target; do not invent a route UUID or force it into this route-only fence.

The _OperationHandoff owns one _StatusSlot through its current _Record. A slot
holds one start token, one current acknowledged cursor, at most one outstanding
permit/attempt/candidate, and one designated finish permit. Completed ordinary
mutation tokens are not retained in a history. The start token's committed
key/admission tuple may remain for verification-only start replay until retirement.
Retain at most the most recent attempt acknowledgment for idempotent same-token
ack; older tokens fail. No UUID tombstone, global transaction registry or new lease.

Private cursor fields are key, revision, phase, validation_entered,
cleanup_complete and bounded source-reference IDs. The repository records these
facts only after its actual verified CAS; acknowledgment installs them after
the original transaction commits and exits. A terminal-source tag is restricted
to 'receipt' or the later approved audit kind plus its exact ID; it is an internal
repository-produced fact, never caller-supplied success authority. Until Gate B
exists only authentic receipt terminal proof is available to this bridge chain.

The slot also holds body task identity while running, exact cleanup identity
while cleaning, closing/retired flags, a six-member actual-cause set, finish
state, and one attempt. The attempt holds the exact original outer outcome
source reference, its captured transaction_id, claim flag, candidate and a
bounded loop-side settlement signal. It holds no worker transaction reference.
The outer source is retained only until acknowledgment/owned resolution; it
never appears in a permit, worker result, public observation or evidence DTO.
Unknown attempts remain bounded and unresolved; they cannot be evicted to make
room for a replacement. Strong active body-task references clear at suspension/
finish. After successful real finish, retain only
finish_owner_ref: weakref.ReferenceType[asyncio.Task[object]] | None for the
exact designated finishing task while completion is pending. This non-owning
witness is private slot state, not body authority or a permit field. Retirement
clears it and the remaining references after completion/removal acknowledgment.

For implementation, _Candidate has these exact fields (externally validated,
frozen/slotted, no custom instance methods):

```python
effect: Literal['cursor', 'removed']
key: SearchOperationKey | None
revision: int | None
phase: SearchOperationPhase | None
validation_entered: bool | None
cleanup_complete: bool | None
sources: _SourceIds
terminal_source_kind: Literal['receipt', 'approved_audit'] | None
terminal_source_id: UUID | None
removed_source_fence: SearchStatusSourceFence | None
removed_operation_key: SearchOperationKey | None
removed_operation_revision: int | None
```

Cursor effect requires key/revision/phase/bool/bool and no removed target; start
revision is 0 and every later surviving-current effect is captured revision+1.
Removed effect carries exactly the captured source fence or route-less operation
target and has no successor cursor. Surviving-current route removal is a cursor
effect with the route pointer absent; its token retains the deleted source fence.
Repository validates source tags/IDs, terminal phase/session minimization and
all accepted event predicates before recording. The acknowledged cursor retains
the cursor-effect fields only. _Candidate is internal: its nested validated key
does not make it an allowed run_sync result.

## 3. Concrete call surface and identity binding

The following are proposed exact private entry points. _Record and _Cleanup
remain private to operation_handoff.py; status_writes.py does not import them.
The handoff performs actual record/lease/task checks, then invokes underscore
slot methods. Producers never receive the slot or its minting methods.

The private bridge constructor is
_SearchStatusBridge(*, process_epoch: UUID, clock: _Clock), where
_Clock.now() -> datetime is the existing trusted clock shape. Add required
keyword-only status: _SearchStatusBridge to the existing _OperationHandoff
constructor. The bridge owns one slot for that handoff and provides its same
validation facet to the repository; it is not a global registry of handoffs.

```python
# Existing actual owner; begin/answer/publish_plan retain their current signatures.
_OperationHandoff.status_start(record: _Record) -> SearchStatusStartPermit
_OperationHandoff.status_mutation(
    record: _Record, *, event: _WriteEvent, sources: _SourceIds,
) -> SearchStatusMutationPermit
_OperationHandoff._status_cleanup_mutation(
    record: _Record, cleanup: _Cleanup, *, event: _WriteEvent,
    sources: _SourceIds,
) -> SearchStatusMutationPermit
_OperationHandoff.status_bind_transaction(
    record: _Record, permit: _Permit, original: _AsyncOutcomeUoW,
) -> None
_OperationHandoff.status_acknowledge(record: _Record, permit: _Permit) -> _Ack
_OperationHandoff.status_retry(record: _Record, permit: _Permit) -> None
_OperationHandoff._status_wait_attempt(record: _Record) -> None
```

_Permit means the two permit types. _AsyncOutcomeUoW is a private structural
intersection of AsyncUnitOfWorkProtocol and TransactionOutcomeSource; it adds
no requirement to the accepted base protocols. _Ack is the closed string
'committed', 'rolled_back', 'unresolved', or 'unclaimed'. It is not authority.
The private slot's worker-facing validation facet, injected into the repository
and instrumented source writers, exposes only:

```python
claim(permit: _Permit, transaction: UnitOfWorkProtocol) -> None
require_claim(permit: _Permit, transaction: UnitOfWorkProtocol) -> None
_record_candidate(
    permit: _Permit, transaction: UnitOfWorkProtocol, *, candidate: _Candidate,
) -> None
```

Only actual repository mutation implementations call _record_candidate after
their successful checks/CAS. Source writers call claim before their first
INSERT/UPDATE/DELETE, then the repository calls require_claim in that same
callback. Repository-owned start/transition/completion operations claim directly.
claim is single-entry: a second claim, even in the same transaction, rejects;
require_claim permits the one repository continuation. This distinguishes a
source writer's bind continuation from duplicate callback execution. Exactly
one candidate is accepted per claimed attempt; callback errors can leave none.

Binding sequence:

1. The actual owner issues the immutable token before the producer await, using
   the acknowledged cursor. Enter the real outer UoW in that same owning task.
2. status_bind_transaction validates exact current owner/token and reads
   original.transaction_outcome directly: exact TransactionOutcome, active,
   exit_complete=False, non-nil ID. Retain original by identity and this ID in
   the attempt; accept no outcome DTO argument. A closed/reused/mismatched source
   cannot replace it. No SQL is performed here.
3. The actual worker callback receives transaction. Before any source mutation,
   claim reads its separate outcome accessor locally and compares its active
   transaction_id with the bound outer ID. Compare the exact token/issuer/epoch/
   nonce/event/captured revision under the slot lock and mark claimed. Never call
   current_task, OperationLease.require_active or another loop API in the worker.
   For cleanup terminal/close events also compare captured cause_generation and
   cause set, and validate the selected event under this same lock (§5). That
   successful worker claim is the event-selection linearization point.
4. The source mutation and repository CAS execute in that original transaction.
   Store the complete bounded _Candidate under the slot lock BEFORE returning
   from the callback. The candidate includes key/revision/phase/v/source IDs,
   cleanup flag, or exact removed-target identity; it has no raw rows or handles.
5. Commit and exit remain with the original outer owner. In an outer finally,
   after async-with exit has run, status_acknowledge reads the RETAINED ORIGINAL
   source property itself. It accepts no transaction_id/outcome/candidate from
   the caller. Both matching ID and terminal state plus exit_complete=True are
   required. A copied DTO, another UoW with equal-looking data, callback return,
   post-commit signal, exception type and closed flag cannot acknowledge.

For a finish-kind permit, status_bind_transaction, status_acknowledge and
status_retry first require a non-null finish_owner_ref resolving by object
identity to the actual current_task(). Holding the token is insufficient.
An expired witness or a different task rejects, preserving pending recovery.
The witness never permits another task to close/release the original UoW.

The worker object is checked locally, not returned or captured into the slot.
This binds its transaction to the actual original async source without retaining
a sync connection or transferring a private handle. Real adapters generate the
ID, so a producer-supplied DTO cannot stand in for either source. The trusted
construction/composition boundary remains necessary: Python's structural
protocol alone is not authentication of arbitrary attacker-defined objects.

No generic async execute(operation) broker is needed. The existing producer
retains its ordinary lexical synchronous callback; the bridge does not receive,
store, return or transport that callback. For example, the eventual start owner
has this structural flow (not production-ready code):

```python
permit = handoff.status_start(record)
original = existing_uow_factory()
try:
    async with original:
        handoff.status_bind_transaction(record, permit, original)
        def write_start(db):
            repository.start_in_uow(db, ownership=permit, **captured_inputs)
            # Repository already stored its candidate; cross result boundary as None.
        await original.run_sync(write_start)
        await original.commit()
finally:
    handoff.status_acknowledge(record, permit)
```

The omitted existing producer error handling preserves its primary exception.
If exit is incomplete, same original task performs only the existing owned
aclose recovery; the closer never calls an entered async UoW from another task.
If entry never succeeds and no binding/claim exists, acknowledge is unclaimed,
not rollback proof; reissuing a different start is still forbidden. Failure
handling fences that same token and record normally.

Repository §4's synchronous signatures/return types remain unchanged. Do not
return SearchOperationKey, TransactionOutcome, permits, callbacks or private
state through run_sync merely because they are frozen. SearchOperationKey and
TransactionOutcome contain custom __post_init__; repository_facade.py:1205–1244
and its frozen-record validator enforce method-free normalized results. Use
None for bridge-only callbacks or existing permitted primitive/method-free
producer results. The acknowledged internal cursor already retains the key.
No exception or cancellation handler can lose a stored candidate by losing the
normal result delivery.

## 4. Attempt state machine and close handoff

All issuance/revocation/claim/candidate/ack mutations share one ordinary Lock.
Never hold it while performing SQL, awaiting, acquiring another ownership lock,
reading an arbitrary accessor, or invoking a callback. Read the real outcome
outside the slot lock, then recheck attempt identity inside it. Worker writes
are serialized by the original UoW; terminal acknowledgment occurs after its
worker has stopped. State changes cannot rebind an already claimed attempt.

| State | Allowed action/result |
| --- | --- |
| issued, no source | bind original active source; synchronous close revokes token |
| bound, unclaimed | worker claim; close revokes; original owner still exits its UoW |
| claimed, no candidate | record one candidate or exit with error; new issuance blocked |
| claimed, candidate | await original commit/exit; neither callback success nor cancellation advances cursor |
| original committed + exit complete | require complete matching candidate, install cursor once; missing candidate is unresolved integrity failure, not success |
| original rolled_back + exit complete | keep old cursor, discard candidate, release attempt source; retain captured token/input for explicit same-owner retry |
| active/unknown/not_started/None or exit incomplete after claim | unresolved; prohibit retry, replacement, new mutation and completion |
| revoked before claim | reject delayed callback before source mutation; settle original if bound; never reactivate after close |
| acknowledged committed | old token verification-only; no first-write fallback or source recreation |

An unclaimed attempt must still observe actual terminal exit before another
status transaction competes with its original bound UoW. Rolled-back retry uses
the SAME token/event/key/revision/admitted_at/source IDs, then a new real UoW ID;
status_retry checks exact original live task/owner, unchanged cursor, no close,
no intervening mutation and no retirement. No new start UUID/token. A rollback
after closing revokes permanently and hands the unchanged cursor to cleanup.
Successful commit after closing hands the resulting cursor to cleanup even if
the body receives CancelledError. Publication failure never rolls the cursor
back, refreshes the losing token or causes another source mutation.

_status_wait_attempt waits only the one bounded attempt-settlement signal, not
the enclosing conversation task. The original owner completes this signal on
terminal acknowledgment or an explicit unresolved outcome; unresolved wakes
cleanup with pending-recovery failure rather than falsely authorizing work.
No worker calls asyncio.Future methods. An incomplete original exit remains
owned by its original task and pending; this bridge does not schedule recovery.

Unknown after actual exit may later be resolved only by an OWNED exact read-only
repository verification of the saved candidate/key/source identity. There is
no resolve_unknown(True) API in the small slice. Until that repository path
exists, remain unresolved. Absence/conflict never establishes rollback. A later
implementation must record the verification transaction's own successful exit
before releasing the unresolved slot; it must not re-enter allocation/bind.

## 5. Exact actual-handoff changes

_Record gains its private slot; _Cleanup gains causes: set[SearchCloseReason],
cause_generation: int, acknowledged_cause_generation: int and the existing
resource-scope application bookkeeping. Existing scopes still
coalesces resource cleanup by narrow/wide scope. The actual cause set contains
only cancel, privacy_shield, restart, session_end, stop, error (conversation.py:154).
Validate the literal at entry. _request adds EVERY real cause, even when
setdefault would discard error→cancel in the same narrow bucket. Interruption
precedence is over error; an already committed receipt takes precedence over
both. A cause never creates the missing audit/source. Increment cause_generation
only when a new member of this six-cause set or a previously absent physical
scope bucket is recorded; duplicate requests do not increment it. There remain
only two physical scope buckets. A cause in an already applied bucket can need
durable acknowledgment without repeating unchanged successful resource cleanup.

When selecting failure_finalized/interruption_finalized, snapshot the exact
cause set and generation into the permit. Selection uses interruption over
error and still requires the actual accepted source proof. Under the shared
slot lock, claim compares those values to current actual causes/generation
and verifies that the selected event is still the event authorized by them.
No caller can select failure_finalized from an error-only snapshot after a
pre-claim cancel has been recorded. A newly recorded cause/scope before claim
invalidates the unclaimed terminal token; if already bound, its original UoW
must terminate and be acknowledged before a new owned event can be issued.
Never refresh the losing token's event, generation or revision.

After claim, a new cause does not revoke that admitted transaction. Resolve its
original outcome normally. If committed, preserve the exact resulting terminal
phase/source/cursor, including failed; process additional actual causes through
the accepted terminal-preserving close_requested edge and acknowledge its
commit/exit. Apply any new resource scope successfully before finish. This is
not a failed→interrupted transition, nor an unconditional pending substitute
for the accepted terminal-preservation edge. If the original rolls back,
select a new owned terminal event using unchanged committed cursor and current
causes. Unknown remains unresolved. The same generation check protects the
new cleanup close_requested permit; a later cause before its claim requires
another owned selection after the original bound attempt settles, and a later
cause after its claim requires a subsequent preservation acknowledgment.
acknowledged_cause_generation advances only on the relevant committed/exited
event; a new generation cannot be covered merely by rerunning resource cleanup.
A committed receipt continues to take precedence over failure/interruption.
require_claim, _record_candidate and terminal acknowledgment retain the saved
successful claim's generation/event; they must not retrospectively require it
to equal the newly changed cause generation. They still enforce original token/
attempt/UoW identity and the accepted repository event/source predicates. The
new generation fences subsequent event selection and finish readiness, not the
already-admitted transaction's candidate/known-commit acknowledgment.

| Current source seam | Required executable change |
| --- | --- |
| begin :125–133 | Before operations.enter, reject predecessor unresolved/pending-completion slot even if lease is None. After actual admission/lease entry, capture actual current_task, trusted UTC clock once, new operation UUID/record nonce once; create sole start permit. If slot creation fails, unwind the newly entered lease without leaving a minted reusable admission. |
| check :135–139 | Require self.current is record and exact issuing task as well as existing active lease/closing checks for body issuance; copied record holder is insufficient. |
| publish_plan :141–147 | Reject claimed/bound/unacknowledged attempts; revoke merely unused token; require committed start/cursor for instrumented path. Suspend actual lease then clear issuing task and publish pending plan. Never publish pending after unresolved transaction. |
| answer :149–167 | Preserve identical plan/admission/binding validation. After actual resume succeeds capture new actual task identity; continue existing cursor; no second start. Failed resume must not consume plan or grant ownership. |
| _request :224–248 | In the same synchronous non-awaiting fence, set closing, revoke unclaimed body work, clear plan and record every cause. A new cause/scope generation invalidates an unclaimed cleanup terminal/close token; duplicates do not manufacture a generation. Preserve one existing cleanup owner/fallback. Claimed work remains admitted; new body tokens reject. |
| _capture/_wait :250–304 | Cleanup issuance checks record.cleanup is cleanup and current task is exactly cleanup.owner or current non-null fallback_driver; retain self-join checks. No new status cleanup task. |
| _clean :306–347 | At its authorized outer loop boundary, before entering any route-removal mutation UoW, fence/drain prior bound/claimed status work to original exit/ack; never wait inside the new UoW. Native privacy/close fencing remains immediate. Then removal revalidates its actual lifecycle source fence in the new transaction (§6). After producer quiescence resume existing lease and continue actual cleanup scopes. Closing never borrows a stale body token. |
| finish :169–178 | Enforce actual owner/current record, no unresolved attempt, and exact acknowledged repository terminal proof for successful durable completion. Call the actual finish_body once; only successful return seals one finish permit. Keep slot/completion gate after clearing lease/task/plan. A private disposition alone is not proof. |
| close :192–206 | Preserve pre-decide fencing with no start token. Do not replace a different record merely because its lease is None while its status slot is unresolved/pending. Invocation-local _direct must not mutate a replacement slot. |

Select a required private bridge dependency on _OperationHandoff construction,
created by composition with process_epoch and its existing trusted clock; do
not add optional status=None or an enabled flag. _OperationHandoff.begin remains
the only admission start authority. The clock/epoch are constructor dependencies,
not body-supplied start arguments. Composition must supply the same process
epoch as its SearchStatusLifecycle; never read public observation to mint permits.

The minimal successful-finish signature correction is:

```python
_OperationHandoff.finish(
    record: _Record, disposition: str,
) -> SearchStatusMutationPermit | None
```

Returned token is the designated mark_cleanup_complete permit, bound to the
actual finishing owner/record and last committed revision. No external
finish_proof, cleanup_ok bool, caller-provided terminal DTO, or public mint method.
The body/cleanup must already have committed and acknowledged its real terminal
event while owning the existing body, and cleanup must have applied every
recorded scope successfully. Snapshot the cause generation when selecting a
terminal transaction and validate it at claim as above. A new cause/scope during
the await invalidates completion readiness; pre-claim invalidation and post-claim
terminal preservation have the distinct paths above. Immediately before finish,
require current cause_generation == acknowledged_cause_generation and all
required physical scopes successfully applied. Recheck synchronously after the
last acknowledgment; there is no await between the final check, actual
finish_body and one-shot sealing. Receipt preservation still wins.

CLEANUP_FAILED/resource failure/missing terminal proof emits no finish permit.
Release actual lifetime as required by existing privacy failure semantics, but
retain pending status/recovery fence; do not equate lease release with successful
durable completion. Replace _clean's unconditional success-in-finally path with
separate resource release/failure and successful durable completion sequencing.
finish_body raising leaves no success proof. Repeated finish cannot mint another
permit. mark_cleanup_complete retry after affirmative rollback reuses that one
permit under the exact designated completion owner; it cannot repeat real finish.
This is a separate completion-retry branch in status_retry: the ordinary body's
active-lease/not-closing predicate above does not apply after actual finish.
Instead require the sealed one-shot finish state, same designated finishing
owner, unchanged acknowledged cursor and no projection-removal/retirement.

On actual successful finish_body return, clear active body-task authority and
store weakref.ref(the_actual_finishing_task) in finish_owner_ref while sealing
the one-shot token. Compare current_task() is finish_owner_ref() on completion
binding/ack/retry; reject a null/dead witness or different task. The local task
must exist at sealing; no strong task reference, task join, new task or renewed
lease is retained by this finish state. Clear the weak witness on acknowledged
completion, exact owned projection removal, or retirement. If the designated
task dies before completion, the pending persisted work requires the distinct
real restart owner; an arbitrary closer cannot take over using the token.
Incomplete original UoW exit remains exclusively with its original owning task.

The finishing owner writes/commits/exits completion in its next real UoW and
acknowledges before replacement. Exact owned projection-removal acknowledgment
is the only other retirement path. Late direct close uses its own lifecycle
transaction; it cannot turn a stale finish token into authority for a new record.
workflow.py:817/:933 currently invoke synchronous finish and then return;
eventual writer integration must await completion acknowledgment there. A failure
after real finish needs its dedicated pending-completion handling: do not call
failed's current assert-lease path (:185) with lease=None or fabricate a new lease.

Process publication is a separate post-ack best-effort operation using the
existing private publication token/expected observation. If attach/publish/reset
rejects as stale, retain durable cursor/known outcome and fail closed for public
observation. No fresh public observation is write ownership.

## 6. Distinct lifecycle and restart variants

The small body bridge does not expose make_lifecycle_permit(source_fence),
make_restart_permit(key), or authorization-free pre_cancel(target_ids) to
arbitrary callers. Target IDs/source fences alone grant no cancellation or
cleanup authority. Later lifecycle integration has two strictly ordered parts:

1. At the genuine authorized OUTER LOOP owner, establish the exact authorized
   scope, synchronously fence/revoke matching unclaimed work, and drain only
   prior bound/claimed attempts to original terminal exit and acknowledgment.
   Keep that owner's fence effective across entry into the later mutation UoW.
   Unknown or incomplete original outcome leaves removal pending. This preflight
   is before the mutation UoW, not a callback in it. Never await the old attempt
   while holding the new writer transaction, commit somebody else's UoW, or
   call loop-owned admission/cleanup APIs from a worker.
2. Only after that preflight, enter the new mutation UoW. Capture/revalidate
   actual authorization and exact source/current/index target there, issue and
   bind the distinct lifecycle permit via owner-controlled plumbing, claim
   before the first associated mutation, execute the existing atomic release/
   removal plus status changes, and store its candidate. That same original
   outer owner commits, exits and acknowledges. If target reads must return to
   the loop for issuance, return only explicit permitted primitive descriptors
   and revalidate them in the writing callback within this UoW. Never return a
   validated SearchOperationKey, private permit or worker/UoW handle.

Exact integration sites and missing caller work:

* Ordinary close: SearchRouteTurnLifecycle.close_turn at
  route_authorization.py:553–584 currently enters at :559 before selecting and
  calling release_and_delete_proven_unsent_search_routes_in_transaction. The
  genuine authorized close owner must supply preflight before that entry. The
  synchronous helper remains target revalidation/claim/atomic mutation only.
* Consent: SearchRouteConsentRevocationHandler.apply_in_uow and
  invalidate_subject_purpose_in_uow already receive an entered UoW. Moreover,
  ConsentService.revoke (identity/consent.py:423–432) can reuse an active UoW,
  and _revoke_in_active_uow appends the replacement consent receipt at :490–495
  before invoking the revocations at :496–501. The actual coordinated caller is
  IdentityMutationCoordinator.revoke_consent/:1166 through _run/:1177–1181:
  it opens the scope, consumes authentication in that UoW, invokes revoke, then
  commits. This real outer path needs explicit refactoring for authorized
  preflight before mutation entry and same-transaction authorization/source
  revalidation afterward. Current in-UoW authentication consumption is not an
  existing pre-entry authority proof. This document does not invent one from
  command IDs or split/commit its authentication transaction. Until the genuine
  authorization flow supplies that preflight, the entered helper must reject
  unprepared status mutation, not wait or silently skip fencing. Standalone
  ConsentService.revoke needs the same authorized ordering before _scope.open;
  every externally owned revoke_in_uow caller must carry the genuine preflight.
* Privacy: PrivacyRouteReceiptRepository.revoke_turn at
  privacy/route_receipts.py:420–463 owns the outer transaction. Its authorized
  caller preflight must precede :460 entry and the worker's first privacy receipt
  deletion at :446, not merely the later search removal helper at :453.
* Profile removal: the actual data_lifecycle deletion owner must preflight before
  its mutation UoW, then revalidate complete target/authorization and preserve
  existing atomic provider finalization plus search destruction. The worker
  _destroy_profile_search_dependencies (:2853–2875) already finalizes provider
  work before search destruction; it cannot add loop-side drain at that point.
  _destroy_with_subject_revocation_cascade (:2877 onward) opens its UoW before
  profile version/authority checks and preceding writes, so the outer path must
  supply genuine preflight and repeat those checks inside the mutation. Retain
  watermark/accounting/audit and backup obligations. Retained-index-only and
  route-less-current targets remain explicit variants, not fabricated admission.
* Startup: bootstrap/lifecycle.py recovery after budget recovery/old-session
  cancellation and before ready. Check actual process_lease.require_held and
  admission quiescence, use one fresh owner nonce and exact pending key/revision;
  no old body task, _Record, _Cleanup or OperationLease reconstruction. Commit/
  acknowledge close_requested, then only allowed source-backed terminal and
  owned-restart completion. Missing Gate B proof keeps pending/readiness withdrawn.

These owner variants reuse the claim/binding/ack state machine but do not accept
body task/admission authority. They require separately owned call-site plumbing;
the small slice must reject them until that plumbing exists. Their exact source
fences are observations used in an already-authorized transaction, not generic
public authority. A lifecycle committed deletion has no invented successor
revision: only a surviving current summary advances; deleted projection ends.
The current writer lock/BEGIN IMMEDIATE serializes SQL entry but does not prove
bridge acknowledgment or lifecycle authority. The ordering correction is not a
claim that an existing-code deadlock has been demonstrated.

## 7. Small staged slice, owned files, TDD and remaining concrete gaps

Small implementation ownership, once root releases it:

1. New apps/core/src/tuntun_core/services/search/status_writes.py.
2. apps/core/src/tuntun_core/services/search/operation_handoff.py.
3. New tests/unit/search/test_status_writes.py.
4. tests/integration/search/test_search_operation_handoff.py.
5. New tests/integration/search/test_search_status_bridge_transactions.py for
   actual scratch UoW identity/cancellation/exit tests using a minimal test-only
   synchronous writer and real handoff. It must not claim authentic search source
   or phase-proof integration.

No change to protocols.py, unit_of_work.py, async_unit_of_work.py,
repository_facade.py or status_lifecycle.py. Existing transaction-outcome tests
are reference/regression inputs, not owned edits. No schema/policy change.

Before writing production mechanics, TDD first cases are:

* Exact real begin generates one token/UUID/time; another task holding its record
  cannot issue, and forged/copied token cannot claim. Run cross-task answer after
  actual suspension to show legitimate ownership transfer. Missing API is only
  an initial prerequisite RED; demonstrate behavioral RED for subsequent cases.
* Bind real outer UoW A; invoke claim on real worker B: fail before INSERT.
  Worker A matches. Return None; no permit, source, custom validated key or
  TransactionOutcome crosses result quarantine. Fabricated DTO ack is not an API.
* Deterministic event-barrier queued-before-close case: _request revokes before
  worker claim; assert no source mutation. Reverse order: worker claims and saves
  candidate, close waits original terminal ack, receives exactly new cursor.
* Actual run_sync cancellation after candidate capture loses delivery; original
  rollback preserves cursor. Actual commit cancellation after driver success
  plus exit advances once despite CancelledError. Incomplete exit blocks even
  known commit; same owning task's accepted aclose recovery enables ack.
* Proven rollback same live owner reuses token/input with new original UoW;
  wrong task, close, cursor drift or replacement denies retry. Unknown commit
  and missing committed candidate block all new work/replacement/completion.
* Stale Task 2 publication after genuine acknowledgment leaves durable cursor
  advanced; publication revision cannot supply a replacement expected_revision.
* Real successful finish_body plus test-only repository fixture's acknowledged
  terminal candidate yields exactly one completion permit; replacement blocked
  before completion commit/exit and allowed afterward. Failure, missing proof,
  unresolved transaction or second finish cannot produce it. Finish rollback
  retries same completion token without invoking finish_body again.
* Actual error then cancel retains both causes despite one narrow scope; added
  wide scope during cleanup is applied; new scope during terminal await prevents
  premature finish. Existing fallback-owner and self-join cases remain covered.
* Queued-before-claim terminal test: actual error selects failure_finalized at
  generation g, then cancel arrives while its worker is held before claim.
  Verify old token rejection before source/CAS, original bound UoW exit/ack,
  unchanged cursor, then a distinct owned interruption_finalized token at the
  new generation. Repeat for a newly added wide scope. No token refresh or
  second token while the revoked original remains bound; duplicates keep g.
* Claimed-before-new-cause test: worker claims failure_finalized at g, then
  cancel arrives before commit acknowledgment. Known commit must retain failed
  and its exact source/revision. Require terminal-preserving close_requested at
  the new generation, commit/exit/ack and successful outstanding resource scopes
  before finish. Assert no failed→interrupted call and no completion from mere
  rerun of the same narrow bucket. Repeat with a new wide scope. Rollback selects
  a new event from unchanged cursor/current causes; unknown blocks. Receipt
  variant preserves its receipt outcome. These are mechanics fixtures until
  authentic Gate B sources exist, not permission to invent production audits.
* Weak finishing-owner test: after actual finish, active body task authority is
  absent, finish_owner_ref is a weak reference to that exact task, and another
  task holding the token cannot bind/ack/retry completion. Same designated task
  can retry after proven rollback without refinish. After it terminates and test
  references are released, a dead witness cannot authorize takeover or unblock
  replacement; distinct restart ownership is required. Completion/removal/
  retirement clears the witness; the bridge retains no strong finishing task.
* Repeated operation turnover retires bounded slot data; stale token never
  re-registers. Unknown/pending completion cannot be discarded for boundedness.

Use the existing real PrivacyOperationTracker/admission/lease and _OperationHandoff
in ownership tests. A test-only synchronous repository fixture may populate a
candidate through the designated repository-internal path to isolate mechanics;
that fixture is never imported/composed by production. Do not describe it as
proof of canonical search receipt/accounting validation. Follow with actual
repository and real BudgetGuard/route/receipt tests in their next owned slices.

I1's future lifecycle-integration TDD cases belong to the separately released
actual-owner slice, not to permissive lifecycle support in the small body bridge:

* Use event barriers to hold an old claimed original before exit. The authorized
  outer owner fences immediately, and its new UoW entry is not attempted until
  original terminal exit plus bridge acknowledgment. Assert queued unclaimed
  source work loses before mutation and no worker attempts an await/loop check.
* Exercise IdentityMutationCoordinator's genuinely entered consent route with
  no authorized preflight. It must reject before associated consent/search
  mutation, never commit somebody else's UoW or perform an in-UoW drain. On the
  refactored valid route, verify original auth consumption/consent receipt/search
  source/index effects remain atomic with same-transaction reauthorization.
* Change source/current/index revision or consent/profile authority after
  preflight but before the mutation callback. Revalidation must reject and roll
  back every associated effect, not silently select fresh authority. A caller
  supplying only subject/turn IDs must not fence another operation at all.
* Unknown or incomplete original exit prevents lifecycle mutation entry and
  preserves pending recovery. A later exact permitted resolution may continue
  under the same real outer owner's effective fence; no fake absence rollback.

Concrete integration gaps, not reasons to weaken the bridge:

* The repository installation/read foundation is now being implemented in its
  separate lane; its mutation API is still absent. There is no current
  repository-produced terminal candidate, start cursor or cleanup_complete CAS.
  The small slice cannot successfully complete real controlled search on
  fake/optional status. Read-foundation progress is not writer integration.
* _OperationHandoff is constructed only at workflow.py:795–798 with four inputs;
  workflow's constructor has no status clock/epoch/dependency, and its finish
  callers have no completion transaction. Mandatory dependency threading and
  real start/decision/completion awaits belong to the following workflow/
  composition integration (workflow.py, bootstrap/container.py and their tests).
* reserve, route persistence and receipt signatures still lack mandatory permits
  and original-UoW binding/ack. Their exact current seams are recorded in the
  writer source map; no generic bridge can enforce an uninstrumented callback.
* Current _clean early route deletion does not yet use status lifecycle fences.
  Awaiting claimed work in handoff alone cannot cover consent/privacy/profile
  writers; the listed actual lifecycle call sites must be instrumented next.
* No approved Gate B terminal proof exists for no_web/failure/interruption. Such
  paths remain pending. Private strings, no reservation, zero cost and successful
  resource release do not fill that gap.

Therefore the small slice is a STAGED source/TDD package against actual owner
mechanics. It is not a independently deployable production feature. If production
construction/signatures are changed before writer composition is ready, report
the resulting integration prerequisite explicitly; do not make tests pass with
status=None, no-op repositories, a boolean completion override or permissive
minting. Root can accept the narrow mechanics evidence and then integrate the
mandatory repository/writer chain before any production activation/completion
claim. Existing no-status workflow fixtures, notably the replacement loop in
test_search_operation_handoff.py:437–521, must eventually be upgraded to actual
committed completion rather than granted an exemption.

No runtime correctness or production readiness follows from this source report.

## 8. Independent review corrections — I1, I2 and M1

This revision applies the complete independent
search-status-private-bridge-contract-review.md (review203202b9) and root's
search-status-private-bridge-contract-adjudication.md to the reviewed original
contract42122855. Root accepted C0/I2/M1 and authorized these bounded sequencing/
representation corrections; this is not independent rereview acceptance.

* I1 is corrected in §5's _clean row and §6: genuine authorized outer preflight/
  fence/drain precedes entry into the new mutation UoW, remains effective through
  entry, and is followed by same-transaction authorization/target revalidation,
  claim before mutation and original commit/exit/ack. The entered consent route
  is explicitly traced to IdentityMutationCoordinator._run and requires a real
  outer-caller refactor; IDs and inner helper placement cannot supply authority.
  §7 adds barrier, entered-consent, drift/authority and unknown-outcome cases.
* I2 is corrected in the permit value fields and §§3/5: cause generation/event
  validates atomically at worker claim. New pre-claim causes invalidate that
  token; post-claim known commits preserve the real terminal result, then use
  accepted close_requested plus required resource scopes/ack before finish.
  Rollback reselects from unchanged cursor/current causes; unknown remains
  unresolved. §7 separates both interleavings, narrow error→cancel, new wide
  scope, duplicates, rollback/unknown and receipt preservation. No new phase or
  failed→interrupted rewrite is introduced.
* M1 is corrected in §§2/3/5: only a non-owning weak exact finishing-task witness
  survives clearing active body authority. Completion binding/ack/retry checks
  current task identity against it; dead/different tasks cannot take over. §7
  adds wrong-task, same-owner rollback retry, dead-witness and clearing cases.

Original bounded interfaces, one-shot completion/replacement fencing, staged
nondeployable dependency disclosure and Gate B boundary are retained. Lifecycle
variants remain rejected in the small body slice until actual outer-owner
plumbing and its tests exist. No UoW/facade change, lease, task, scheduler,
authorization shortcut, production bypass, policy or audit-source selection was
added. Only this document was edited; no tests or runtime were executed. Real
behavioral RED/GREEN remains required when root releases implementation.
