# Lifecycle owner, batch and removed-candidate refinement

2026-09-23. Proposal only; neither adopted interfaces nor implemented/verified
behavior. Read the complete preparation report, private bridge execution
contract §§2–6/8, repository blueprint §§4/6/10, private bridge root adjudication
and relevant actual source. The A writer was active during these reads: line
numbers below are inspection anchors, not a frozen revision or review acceptance.
Only this report was written. No Python, imports, SQL execution, tests, statics,
Git operation, external access, cleanup or child agent was used.

## 1. Recommendation and actual seams

Use one private lifecycle batch for one original UoW on the **existing bridge**.
It owns a finite vector of exact route permits and candidate slots, one original
source, one owner task witness and one settlement signal. Individual routes do
not own transactions, tasks, leases, commit decisions or acknowledgments. The
existing worker facet resolves both live body attempts and this lifecycle batch.
No live status slot is required to resolve a legacy member.

This is smaller than per-target owners: those would duplicate original/task/
outcome state and still require a coordinator to prevent partial acknowledgment.
Independent per-target acknowledgment cannot satisfy consent's one-original
atomicity. A batch containing one target also handles ordinary turn close.

Current source explains the required changes:

* `services/search/status_writes.py` defines the source fence at :63, `_Candidate`
  at :154, `_Attempt` at :184 and `_WorkerFacet` at :424. `_candidate_values`
  (:318) currently rejects removed effects; `_worker`/`_ack` resolve through
  `self._slot` and expect a surviving cursor. A legacy route cannot use them
  unchanged. `_mutation_value` does not issue lifecycle fences.
* `services/search/operation_handoff.py`: `_cleanup_owner` checks the actual
  existing owner/fallback; `_request` synchronously closes status and schedules
  its existing cleanup; `_clean` drains before early route close. `_direct`
  remains invocation-local. The route port currently accepts only turn/reason.
* `services/search/route_authorization.py`: `SearchRouteTurnLifecycle.close_turn`
  (:559) owns its UoW, the shared helper (:980) releases genuine unsent accounting
  and deletes source/marker, and `invalidate_subject_purpose_in_uow` (:1805)
  reaches it from an already-entered UoW. `SearchRouteConsentRevocationHandler`
  presently discards auth. None supplies the missing owner/batch protocol.
* `adapters/sqlcipher/search_status_repository.py`: required facet injection at
  :274; route binding at :550; `_household` at :1151, `_same_copy` at :1124,
  `_prove` at :1334 and `_state` at :1414 reopen exact relations. There is no
  ordinary route-removal method. Preserve these read checks, not read repair.
* `bootstrap/container.py:_SqlSearchRoutePersistence.persist_issued` owns entry,
  binding, commit, full exit, same-task `aclose` recovery and acknowledgment.
  Reuse that lexical error-handling pattern with mandatory production identities.

## 2. Authority and exact private state

Three concepts stay separate: an authentic outer authorization preparation,
the existing live resource-cleanup owner when present, and the task owning this
mutation original. A consent coordinator may own the third while the existing
`_Cleanup` still owns resource cleanup. That does not transfer its lease or UoW.

The narrow external input here is the separate auth investigation's private,
issuer-validated preparation: exact command/authority/version/scope retained by
its genuine owner, usable only by that actual task after its read original has
fully exited. This report calls it `_AuthorizedRemovalPreparation` as a role,
not a proposed replacement auth implementation. It must have an exact-object
issuer check and synchronous scope/fence attachment; a copied `AuthContext`,
receipt, source DTO or tuple of IDs is insufficient. Auth policy, grant checking,
subject matching and expiry rules remain with that investigation. Its final
concrete type can replace this role without changing the batch mechanics.

The parallel auth refinement now proposes `_PreparedConsentRevocation` and
`_PreparedSubjectRevocation`, exact issuer/task/bridge/factory-bound tickets;
`_GrantRead` and `_ConsentRevokeRead` are value-only observations. Consume those
opaque preparations, never the value records as authority. Its
`_BoundRevocationBatch`/`_ClaimedRevocationBatch` should be narrow views of this
same retained batch state, not additional owners or independently claimable
registries.

**Actual unresolved timing conflict:** a fully exited authorization read does
not, by itself, prove that irreversible cancellation remains authorized at the
later synchronous fence. The auth investigator found no existing rule granting
that authority from a stale preflight observation. Thus the protocol below is
conditional on an approved way to keep that authority current across the fence;
ticket identity prevents forgery but does not solve authority expiry/change.
Full authority-writer serialization or an explicit root policy adjudication
may be needed. A reversible pre-entry barrier followed by irreversible close
after in-UoW revalidation would change the controlling immediate-close-before-
entry requirement and is **not** silently substituted here. Until resolved,
consent cases needing that live cancellation reject before cancellation/writes;
ordinary already-authorized cleanup mechanics remain the proposed usable core.

For a live ordinary close, the issuer is `_OperationHandoff` after
`_cleanup_owner(record, cleanup)` and the existing close authorization. Retain
the exact `record.status` reference and record/cleanup identity in handoff-owned
plumbing; only the slot anchor reaches the bridge. For direct historical close,
the genuine authorized outer close invocation must supply its own private
preparation; the present `_direct(turn_id, reason)` signature does not prove it.
Do not reconstruct a `_Record`/lease from an old route. Bare-ID direct callers
remain unsupported until that genuine outer ownership is threaded.

Proposed private types, confined to `status_writes.py` except opaque annotations:

```text
_LifecycleBatchPermit: opaque frozen/slotted/init=False/eq=False/repr=False
    issuer_id, process_epoch, owner_nonce                 # immutable UUIDs only

_LifecycleOwnerState: one optional bridge._lifecycle cell
    permit: exact _LifecycleBatchPermit
    owner_ref: weak reference to the actual owning asyncio task
    preparation: exact issuer-owned preparation reference
    matched_slot: _StatusSlot | None                     # never latest-slot lookup
    matched_cursor: _Cursor | None                      # captured AFTER prior drain
    original: exact _AsyncOutcomeUoW | None
    transaction_id: UUID | None
    entry_attempted, bound, sealed, claimed: bool
    targets: tuple[_RemovalTarget, ...]
    candidates: one _Candidate | None per target
    last_ack: _Ack | None; settlement: one loop Future

_RemovalTarget: private immutable retained input
    permit: exact SearchStatusMutationPermit
    fence: SearchStatusSourceFence
    source_bytes: exact canonical route contract bytes
    prior_cursor: _Cursor | None                         # new-current only
```

The owner cell is private retained state, never an evidence DTO or worker result.
No worker transaction is retained. No caller-provided outcome or callback is
stored. No new public token constructor or `make_lifecycle_permit(ids)` appears.
An issuer/epoch/nonce comparison supplements, never replaces, `is` comparisons
against the retained batch and member objects. All loop operations check the
actual task against `owner_ref`; a dead witness cannot transfer original exit
authority to another task. The existing fallback owns a batch only when it
already is the actual fallback driver before entry; no mid-original transfer.

Each target uses the existing mutation type with owner kind `lifecycle`, event
`remove_route_source`, batch nonce and captured fence. For current-new, `_key`
and `_expected_revision` are the exact current key/revision; current/index
revisions agree. `_sources` denotes the resulting retained sources, with route
and receipt absent and reservation preserved. For legacy, `_key=None`,
`_expected_revision=fence.index_revision`, `_sources=_SourceIds()`; this integer
is an index precondition, never a current cursor. The exact route/reservation/
turn/session relation remains in captured source bytes and the fence. Legacy
does not acquire an operation ID/admission sequence. Body reservation/route
input fields and cause fields remain None; source bytes live in the private
target rather than pretending to be a body route-bind input.

## 3. Concrete surface and one-original ordering

Names below are proposed. The lifecycle facet is private to the actual outer
owners; the same repository-injected `_WorkerFacet` serves all worker calls.

```text
_lifecycle_prepare(preparation, *, matched_slot=None) -> _LifecycleBatchPermit
    # loop-only; exact issuer/owner/scope check; reserve sole cell and fence
_lifecycle_drained(batch) -> None
    # loop-only; preceding attempts acknowledged; capture matched cursor
_lifecycle_note_original(batch, original) -> None
    # loop-only; retain exact factory original before the entry await, once
_lifecycle_bind(batch, original) -> None
    # after entry: same object, active real outcome, bind its transaction_id
_lifecycle_seal(batch, *, descriptors: tuple[primitive tuples, ...])
    -> tuple[SearchStatusMutationPermit, ...]
    # owner loop; complete target set, immutable member permits, one seal
_lifecycle_acknowledge(batch) -> _Ack
    # same task; no outcome/candidate/ID argument; retained original only
_lifecycle_release(batch) -> None
    # only settled known result or never-entered unclaimed cancellation

_WorkerFacet.claim(batch_or_body_permit, transaction) -> None
_WorkerFacet.require_claim(batch_or_member_or_body_permit, transaction) -> None
_WorkerFacet._record_candidate(member_or_body_permit, transaction, *, candidate)
    -> None
_WorkerFacet._complete_lifecycle_batch(batch, transaction) -> None
    # require exact sealed target set and one candidate for every member

repository.capture_removal_targets_in_uow(db, *, authorized_scope, page_after)
    -> primitive descriptor page
repository.remove_route_source_in_uow(db, *, source_fence, ownership) -> None
```

The scope argument to capture is only a query constraint; the already-bound
batch is the authority. Production composition must supply this same bridge,
facet and repository to every caller; no optional writer/status parameter.
`_complete_lifecycle_batch` records a final complete flag, not a public success
boolean. It may finalize an explicitly sealed empty vector.

Execution is:

1. Genuine outer preparation fully exits its read original. Synchronously
   attach/reserve the private batch and its effective fence, closing matching
   unclaimed production immediately. A duplicate competing lifecycle request
   cannot create another retained batch; fail pending/busy before opening its
   mutation original, or wait outside it on the existing settlement and obtain
   a fresh genuine preparation. Do not maintain a queue/history of owners.
2. Drain only preexisting bound/claimed originals, including any already-started
   cleanup mutation, through their actual owners' exit/ack. No whole conversation
   or cleanup-task join. Unknown/incomplete outcome prevents the next entry.
3. Retain this task's actual mutation original before awaiting entry; bind its
   active real outcome immediately after entry, before capture callbacks.
   Revalidate the outer auth preparation and read/canonicalize the complete
   target scope, without consuming auth or making associated writes yet.
4. Return only primitive pages from this original. After the complete scan,
   the owning loop constructs exact fences/member permits and seals the set.
   For any live matching current, the captured source revision must equal its
   drained cursor, not replace it. Data read from a worker is not authorization.
5. In the original's first writing callback, `claim(batch, db)` linearizes this
   one associated mutation. Then revalidate the same authorization and exact
   complete target set/source bytes/revisions before the first write. Perform
   genuine authentication consumption, consent replacement and other caller
   mutations only after claim. A handler reached later uses `require_claim`;
   it cannot claim an individual member or drain/prepare inside the UoW.
6. Apply release/removal for every sealed target with the same original. Each
   repository call requires its exact member of the already-claimed batch and
   records one candidate. Mark complete only when every expected member is
   present. Preserve consent/audit/outbox and genuine after-commit signalling
   in the existing original. Commit, full exit and same-owner batch ack follow.

Multiple synchronous callbacks are permissible after the one claim if existing
facades require them: each checks the same real active transaction ID and batch
claim. Nothing can commit between them. Duplicate member callback/candidate,
an extra member, different original or second batch claim rejects. Target
enumeration must include genuinely retained sent/settled routes as checked
non-removal classifications; malformed relations are errors, not exclusions.
Do not seal a target as removable and later silently skip its missing candidate.

## 4. Fence retention and existing cleanup ownership

Reserve and attach the batch **before** invoking the synchronous close request
which schedules `_Cleanup.owner`. Extend cleanup's pre-mutation wait to observe
the attached lifecycle batch as well as its old slot attempt. The coordinator
waits only preexisting originals; the existing cleanup waits this coordinator's
batch settlement before opening its own route UoW. This avoids the cycle in
which the coordinator waits the entire cleanup while cleanup waits its batch.
It also prevents the scheduled cleanup from entering a competing ordinary
removal while the consent original is still being prepared.

An ordinary live cleanup already running in its genuine owner is the batch's
owner and does not wait on its own batch. Late causes still close immediately
and update existing cause/scope generations. They cannot revoke an already
claimed batch. Removal acknowledgment does **not** advance
`acknowledged_cause_generation`, declare a terminal result, mark scopes applied
or manufacture successful finish. The existing cleanup must separately perform
its required scope/cause/terminal work using the transferred cursor.

For a matching live slot, hold the exact slot/cursor anchor and prohibit its
replacement until this batch settles. Worker lookup never uses whichever slot
is current when a delayed callback arrives. A direct historical invocation has
no matching anchor; a legitimate unrelated replacement may continue and its
cursor/flags cannot be changed by acknowledgment of the historical target.
If replacement changes a supposed current-new target into retained index-only
before capture/revalidation, reject that target; it is not ordinary legacy.

Scope coverage must survive new admissions/production between outer preflight
and mutation entry. `SessionAdmission` (`sessions/manager.py:30`) has household,
turn and session, **no subject field**. A subject-to-live-owner match cannot be
invented by comparing a public admission DTO. The authorization investigation
must ground the fence in actual authority/subject ownership and integrate its
continuing checks at relevant admission/producer seams. A route list observed
before drain is insufficient to prove that a route-less matching producer is
fenced. If the approved auth preparation cannot supply this coverage, consent
integration remains blocked; the batch alone cannot repair that authority gap.

## 5. Exact deletion and candidates

Inspect the intact source/index/current relation and authentic accounting
before release. Reuse the authoritative consumed/unconsumed unsent classifier
and row-counted release kernel in `route_authorization.py:899`. Claimed work
closes its exact begun call; retain existing already-released marker checks.
Then repository removal rechecks captured source/fence and released accounting
while source/marker still exist, removes the exact marker when consumed, source
and index, and applies the one current CAS where required. No intermediate
commit and no read through a temporarily dangling relationship. Final surviving
current proof runs after the whole relation is consistent again.

Current-new: exact household/operation/sequence/current revision/route, equal
index revision, receipt absent and cleanup pending. Delete the exact new index
and canonical source; simultaneously set the current phase to closing, clear
route, preserve reservation/validation/ownership and advance r to r+1 once.
Trusted transition time obeys the existing monotonic checks. The index receives
no successor revision. Reopen the route-less current with its real released
reservation before recording:

```text
_Candidate(effect='cursor', key=retained_key, revision=r+1,
           phase='closing', validation_entered=retained_validation,
           cleanup_complete=False, sources=retained_sources_without_route,
           terminal_source_kind=None, terminal_source_id=None,
           removed_source_fence=None, removed_operation_key=None,
           removed_operation_revision=None)
```

The permit retains the deleted fence; a surviving-current candidate does not
pretend the current itself was removed. Candidate validation compares captured
prior cursor and token, not a freshly read latest revision. Authentically
validating data requires successful settled accounting and therefore cannot
pass genuine unsent release; the accepted phase table does not override this.
Source-backed failed/interrupted preservation remains held until its real
approved source exists; this report does not create such a fixture or policy.

Legacy: require household/route/index revision and legacy discriminator, with
NULL operation/sequence/phase/validation/receipt. Require one exact index and
one unchanged canonical source deletion. Do not modify any current row or
watermark, including an unrelated current in the same household. Record:

```text
_Candidate(effect='removed', key=None, revision=None, phase=None,
           validation_entered=None, cleanup_complete=None, sources=_SourceIds(),
           terminal_source_kind=None, terminal_source_id=None,
           removed_source_fence=the_exact_retained_legacy_fence,
           removed_operation_key=None, removed_operation_revision=None)
```

Validate this removed shape only for the lifecycle member whose retained legacy
fence matches. No synthetic start/current/phase/cursor and no deletion revision
r+1. Retained non-current new indexes and route-less profile targets are distinct
held work, not this legacy branch. Source absence, unexpected receipts, extra
accounting rows and dangling indexes never become a successful empty removal.

## 6. Same facet without a live slot; atomic acknowledgment

Under the bridge's existing short lock, worker resolution first distinguishes
the exact supported token type/owner kind, then searches the one matching
retained attempt: the current body slot for body/cleanup/finish, or the single
batch/member vector for lifecycle. A lifecycle member must be `is` one retained
member, its batch must be active/sealed/claimed, and its immutable issuer/epoch/
nonce/event/fence must match. A linear search is adequate; no global token or
transaction registry is required. No slot means legacy still resolves in that
one batch cell. Copied/public fences cannot register a target or claim a batch.

Read native transaction outcomes outside the lock; compare active transaction
IDs to the bound actual original inside it. Never call loop task/lease APIs in
workers. `_record_candidate` validates the proper current/legacy variant and
stores it before callback return, so lost result delivery cannot erase it.

`_lifecycle_acknowledge` checks same task, exact retained original and matching
transaction ID. It validates **all** candidates and any live anchor first,
preconstructs the replacement cursor, then in one lock section installs the
matching cursor and marks the entire vector acknowledged. Validation failure
changes none of the in-memory cursors/resolutions. No member ack API exists.
Multiple current targets in different households can have invocation-local
candidate cursors; only the one exact matching live slot is updated. Duplicate
targets for the same current operation reject rather than increment it twice.

An acknowledged legacy member resolves just its deleted source fence. An
unanchored current member resolves this invocation's exact result; it does not
create a live slot. Acknowledgment never retires a surviving route-less current
operation or weak finish witness merely because its route was deleted.
The actual cleanup owner receives the matching r+1 cursor, with closing/body
revocation preserved. A stale body token remains stale permanently.

| Actual original result | Whole-batch effect |
| --- | --- |
| committed and full exit, complete matching vector | Install matching current cursor once; resolve every legacy fence together. No source replay. |
| committed but incomplete/missing candidate, bad anchor, or incomplete exit | Unresolved integrity/recovery; no partial ack or replacement. |
| affirmative rolled_back and full exit | Discard all candidate effects; keep prior committed cursors. Database release/source/index/current/auth/outbox rolled back together. |
| active, unknown, missing outcome after attempted entry, or incomplete exit | Keep the same owner/original/targets/fence pending; no removal retry/new batch for that scope. |
| never entered and never bound/claimed | May cancel the unclaimed batch; no rollback or removal assertion. |
| real not_started plus full exit, no claim | Resolve unclaimed, not rolled_back. |

After affirmative rollback, release this batch and let the genuine still-
authorized lifecycle owner select a **new lifecycle event** after preparation
checks; do not call body `_retry` or refresh a body token. Closing remains
effective and pending cleanup remains visible. No retry is licensed by absence.
Same-token ack may return its already-known result while its cell is retained;
release clears the cell, large vector, original and witness. Later old tokens
reject. No history/tombstones are accumulated.

Partial entry is covered by retaining the actual original before the entry
await. Only its original task calls `__aexit__`/`aclose` as appropriate; secondary
exit/ack failures add opaque notes and preserve the primary error. An attempted
entry returning no terminal observation is not invented rollback. A known
commit with cancellation/lost delivery still installs its vector after actual
exit, even if the outer API rethrows its primary cancellation. An after-commit
signal failure cannot erase that known commit. Unknown has no Boolean resolve
API; any future exact read-only resolution needs its separately owned verifier
and completed verification original, not this proposal's authorization.

## 7. Empty targets and finite-state bounds

A genuine standalone close can find no matching removable sources after full
coverage/relation checks. Its real read-only original can roll back and exit;
return ordinary no-target cleanup success with no status candidate/cursor CAS.
If a consent original has no removable routes, explicitly seal an empty vector,
claim its batch before auth/consent writes, complete the empty vector, and ack
its actual commit/exit. This is an authentic associated transaction with zero
status effects, not a fake status acknowledgment. Retained sent/settled sources
remain verified non-removals. Neither variant clears an earlier unknown batch
or proves terminal cleanup. A repeated close after acknowledged deletion is a
new genuine no-target invocation, not a replay of the removal permit.

Bounds are **one original/one batch/no history**, with O(N) retained exact inputs
and candidate cells for that original's N removable routes, plus its complete
enumeration inputs needed for drift checks. This is finite invocation-local
state, not constant-space or a numeric route-count bound. The existing shared
helper selects all canonical route rows; no source-backed maximum for ordinary
consent scope was found. Repository `LIMIT 256` enumeration is paging, not a
policy maximum. Do not truncate, impose an invented cap or split consent into
page commits. Unknown retains this one collection and blocks further batches;
it cannot be evicted for boundedness.

Actual boundary limits also matter: `async_unit_of_work.py:26–27, :221–257`
limits retained record sources to 64 and captured sources to 4096 **cumulatively
until unlock**. Paging frozen records or mutable lists does not defeat those
limits. `repository_facade.py:_inspect_data_value` (:1361 onward) snapshots an
exact tuple without requesting terminal source handoff; `_ResultInspection`
(:63–119) returns no captured sources unless a record/mutable container required
that handoff. No numeric tuple-cardinality limit appears in this inspected path.

Use bounded pages of shallow **exact builtin tuple trees of bytes, str, int,
bool and None**; encode UUIDs as 16-byte values and canonical route JSON as
bytes. Do not return per-target dataclasses, SearchOperationKey, candidate,
permit, arbitrary list/dict, or handles. Rebuild validated private keys only
on the owner loop. Enumerate all pages under the same mutation original before
first write/seal; each page advances an exact canonical-key cursor, with no
commit/ack between pages. Paging limits transient callback traversal, not the
O(N) retained owner vector. Source inspection supports this representation but
real boundary tests, including >256 routes and cumulative retention, are still
required; it is not runtime evidence.

Root must adjudicate this finite-per-original interpretation of the accepted
bounded-state wording. If that wording instead mandates a fixed numeric memory
bound independent of N, arbitrary-sized consent plus retention of every exact
pre-await source cannot be satisfied by this vector. Streaming would require
a separately reviewed protocol (for example changed capture timing and an
aggregate candidate contract), not merely dropping old members or calling a
count/digest authority. No existing route maximum justifies hiding that conflict.

## 8. Required focused tests and unresolved decisions

Required genuine tests, not claims of coverage:

1. Existing I2 consumed/unconsumed cases through actual owner/UoW; one current
   r+1 closing/route-null, real released reservation, exact marker/call/outbox
   effects and unchanged watermark/validation. Read proof after removal.
2. Installed authentic unsent legacy sources with no live slot, including a
   different current in the same household. Exact removed candidate has no
   successor revision and cannot affect that current. No-target repetition.
3. One consent original with multiple legacy plus permissible current targets,
   >256 total routes/pages, sent/settled non-removals, and correct atomic auth/
   consent/accounting/outbox behavior. No per-target acknowledgment. Last-member
   failure restores every earlier member; missing candidate after known commit
   remains unresolved without partially updating the live slot.
4. Copied batch/member/preparation, wrong issuer/epoch/task/transaction, duplicate
   callbacks and candidates, extra/missing/drifted source, stale current/index,
   dangling source/index and replacement races all reject without token refresh.
5. Queued-before-close versus claimed-before-close barriers; no mutation UoW
   entry until original exit/ack; scheduled cleanup parks behind coordinator
   batch without self-join or waiting inside the writer transaction. New causes
   remain immediate and removal does not acknowledge their generations.
6. Actual partial entry/bind failure, rollback at every destructive stage,
   commit cancellation after driver success, lost delivery, exit cleanup error,
   unknown outcome and failed ack. Check full vector and original ownership,
   preservation of primary exceptions and no replacement on unresolved state.
7. Empty batch consent commit and standalone read-only no-target rollback are
   genuine transactions with zero status effects. They cannot clear an older
   unknown, mark completion or authorize a late stale producer.
8. Pure tuple page results through the actual result validator beyond one page
   and many originals. No 64-record/4096-captured-source exhaustion from the
   selected descriptor shape; no retained target history after settlement.

Decisions still required: root adoption of one finite batch/its memory meaning;
the auth investigation's concrete issuer/ticket and continuing scope-fence
coverage, including its unresolved authorization-to-immediate-close race;
authentic historical direct-close caller authority; integration of
existing cleanup scheduling with an externally owned consent batch. There is
no contradiction between current-new and legacy candidate semantics once their
outcomes are explicitly discriminated. There **is** an unresolved authority gap
if only the current public ID-only direct/entered APIs are available, and a real
memory-contract conflict if fixed-size state is demanded for arbitrary N while
retaining all exact sources. Neither is solved with optional status or a second
bridge. Gate B, no_web, terminal/completion, profile and restart source decisions
are unchanged and unselected.
