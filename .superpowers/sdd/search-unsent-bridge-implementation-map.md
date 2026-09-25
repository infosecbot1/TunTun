# Ordinary unsent removal: bridge implementation map

2026-09-23. Source-only implementation map prepared by
`/root/unsent_owner_bridge_design`. No production/test source changes, Python,
tests, statics, Git writes, network, installed runtime or robot execution were
performed. Line numbers below identify the inspected source and can move during
implementation. This map is aligned with the fully read adopted internal spec
`docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md` and the
bounded source preparation. It does not release or accept implementation.

## Scope and dependency decision

Implement zero or one current route under the actual live `_Cleanup` owner.
Retain the actual original before its entry await, capture source proof in that
original, seal ownership, claim before the first write, retain the candidate
before callback return, fully exit/recover, and acknowledge the same slot.
Historical removal, consent authority, terminal audit/completion and GateB remain
separate. Source absence never supplies historical authority or cleanup success.

`SearchRouteTurnLifecycle.close_owned_turn(*, handoff, record, cleanup, reason)`
uses only `handoff._uow_factory`, `handoff._status_repository` and the handoff's
bridge. Before creating an original, require `_cleanup_owner(record, cleanup)`
and `handoff.routes is self`. Keep these references local to the call. Do not add
another retained owner, dependency DTO, or lifecycle status/repository constructor
arguments. Its old factory is for the separate unowned entry only; never compare
the two factory callables for identity. Observing fixture factories legitimately
return the same actual native original through a different callable.

The repository capture method authenticates the preparation token and original
through its own worker facet. Its removal continuation claims the sealed permit
through that facet before finance, consume, source or outbox writes. A repository
from another bridge therefore fails even on checked-empty capture. There is no
optional permit, inferred owner, alternate factory or uninstrumented deletion
fallback. Extend `_HandoffStatusWriter` and `_WorkflowStatusWriter` with required
capture/removal methods; use TYPE_CHECKING owner imports in the route service.

The repository interface is fixed; scope comes from the authentic preparation
token for capture and the immutable sealed permit for removal:

```python
capture_route_removal_in_uow(db: UnitOfWorkProtocol,
    *, preparation: _RouteRemovalToken) -> None
remove_route_source_in_uow(db: UnitOfWorkProtocol,
    *, ownership: SearchStatusMutationPermit) -> None
```

Neither callback returns a capture, model or source descriptor to the loop.

## Private state to add in status_writes.py

Keep `_Attempt` (currently lines175-182) unchanged for body/cleanup/finish. Add
`_StatusSlot.route_removal: _RouteRemovalAttempt | None = None` and a bounded
`route_removal_ack: tuple[_RouteRemovalToken, _RouteRemovalAck] | None = None`.
At most one of `slot.attempt` and `slot.route_removal` may exist. The last route
ack stores only an opaque token and disposition, not original, source bytes,
cursor, candidate, task, or a history. Replace it on the next route preparation
and clear it on actual slot retirement.

Define `_RouteRemovalToken` as opaque, frozen, slotted, identity-only, without a
public initializer. Its issuer/epoch/owner-nonce/attempt-nonce and bounded
primitive query-scope fields are minted from the actual admitted start and
acknowledged cursor. The repository reads that scope only after the authentic
read gate. The token must not retain slot, original, task, complete cursor or
capture objects. A copied token cannot select an attempt.

```python
@dataclass(slots=True)
class _RouteRemovalAttempt:
    token: _RouteRemovalToken
    owner_ref: weakref.ReferenceType[asyncio.Task[object]]
    settlement: asyncio.Future[None]
    start: SearchStatusStartPermit
    cursor: _Cursor | None
    scope: _RouteRemovalScope
    original: _RouteOriginalUoW | None = None
    entry_settled: bool = False
    bound: bool = False
    transaction_id: UUID | None = None
    capture_started: bool = False
    capture_stored: bool = False
    capture: _RouteRemovalCapture | None = None
    sealed: bool = False
    ownership: SearchStatusMutationPermit | None = None
    source_fence: SearchStatusSourceFence | None = None
    expected_sources: _SourceIds | None = None
    claimed: bool = False
    candidate: _Candidate | Literal["preserved_sent"] | None = None

    @property
    def owner(self) -> asyncio.Task[object] | None:
        return self.owner_ref()
```

The shared capture discriminator is `empty|unsent|preserved`; derive the loop
effect `unsent|sent` from it instead of storing a second mutable classification.
Scope is the exact separately retained primitive token scope; its sequence is
None iff no acknowledged cursor exists. The owner property preserves fault-test
inspection while retaining only a weak reference. `expected_sources` retains
the exact minted source value and is also checked against the primitive capture.

`_RouteRemovalCapture` is a closed immutable primitive tuple type, with fixed
arities and validated exact builtin leaves for the complete checked proof.
UUIDs are bytes; times are validated storage strings. The type is not a model,
NamedTuple subclass, mapping, open `tuple[object, ...]`, bytes envelope or codec.
Validate every branch/leaf and bound outside the lock; retain the complete tuple
unchanged. Include the captured source bytes, full classification and source/
current/index/accounting/receipt facts needed for exact reobservation and the
candidate's actual call/cost IDs. The root's repository implementation owns the
matching closed tuple layout; both bridge checks and repository use that one
layout, without independent serialization or decoding.

The owner weak reference is for exact identity, not transferable ownership:
loop-side methods require a non-None `owner_ref()` that is the current task.
No new task may revive a dead owner reference. The actual cleanup task/fallback
and native original already keep their required live ownership references;
the bridge need not add a task-to-attempt reference cycle. Keep the original
strongly retained until its known full-exit disposition; a dead task is not proof
of release and must not clear an unresolved original.

`_RouteOriginalUoW` extends the current async-original contract with the native
`AsyncUnitOfWorkReleaseSource` observer and `aclose`. Do not widen every existing
body writer's protocol merely to introduce this lifecycle requirement. The
native prerequisite currently exposes `terminal_release_complete`; consume the
public observation, not `_sync`, `_task_owner` or another private native field.

`transaction_id` is the first ID actually observed from the retained original.
It is not authorization. `bound` is the successful-active-entry authorization
bit. `entry_settled` becomes true when successful active bind occurs or when the
entry-failure path is explicitly recorded. Once settled without binding, the
attempt can never bind. No separate failed-entry ID is necessary.

Use a separate `_RouteRemovalAck` closed result set: `"committed"`,
`"checked_empty"`, `"rolled_back"`, `"not_started"`, `"no_transaction"`,
`"unresolved"`. The three noncommitted entry dispositions do not imply that
resource cleanup succeeded. The shell still propagates its original exception.
Do not change generic `_Ack` or overwrite generic body retry acknowledgement.

## Exact loop-side operations

Add the following handoff methods. Each uses exact current record/cleanup checks
and passes `asyncio.current_task()` into the bridge. Once an original exists,
every method additionally requires the exact task retained on the attempt; a
different cleanup task or fallback driver cannot take it over.

```python
_status_prepare_route_removal(record: _Record, cleanup: _Cleanup) -> _RouteRemovalToken
_status_note_route_original(record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken, original: _RouteOriginalUoW) -> None
_status_bind_route_original(record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken, original: _RouteOriginalUoW) -> None
_status_route_entry_failed(record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken, original: _RouteOriginalUoW) -> None
_status_seal_route_removal(record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken) -> SearchStatusMutationPermit | None
_status_route_effect(record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken) -> tuple[Literal["unsent", "sent"], UUID, tuple[UUID, ...]]
_status_ack_route_original(record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken) -> _RouteRemovalAck
_status_abandon_route_preparation(record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken) -> None
_status_route_recovery_failed(record: _Record, cleanup: _Cleanup,
    token: _RouteRemovalToken) -> None
```

Bridge counterparts take `(slot: _StatusSlot, token: _RouteRemovalToken,
owner: asyncio.Task[object] | None, ...)`; preparation takes `(slot, owner)`.
None accepts a caller-supplied transaction ID/outcome/committed
flag. No method accepts a replacement cursor or refreshed expected revision.

1. **Prepare.** Allocate the loop Future outside the lock. Under the lock require
   current nonretired slot, `closing=True`, no finish attempt, no ordinary or
   route attempt, and a retained start admission. Capture the exact current
   admitted start and acknowledged `_Cursor` references, possibly None for the
   cursor, and a weak reference to the actual task. Create the token/attempt and
   clear the preceding bounded route acknowledgement. A None cursor authorizes
   only subsequent proof of this admission's empty set; never a write.
2. **Note original.** Atomically retain the exact factory-returned object by
   identity before `await original.__aenter__()` and before any protocol or
   property observation that could raise. Require no previous original,
   unsettled entry, no capture/permit/claim/candidate. Validate the required
   protocols/observers only after retention, outside the lock in bind, failed
   entry or ack. Note must not require an active outcome or release observation.
3. **Successful bind.** Read native outcome/release outside the lock. Under the
   lock recheck exact slot/token/task/original, `entry_settled=False` and
   `bound=False`; require active real outcome, `exit_complete=False` and native
   release false. Pin its ID and atomically set both flags true. Ignore an entry
   return alias: only the noted original is eligible.
4. **Failed entry.** In the actual entry exception path, first lock/check exact
   identity, no bind/claim/candidate, and set `entry_settled=True`. Then observe
   the retained original outside the lock. Recheck identity and pin any real ID
   observed, rejecting replacement of an existing ID. Keep `bound=False` even
   when the observed transaction is active. An accessor failure must not undo
   the settled-entry marker or drop the original. Idempotent reobservation of
   this same unbound attempt is allowed; successful bind thereafter is not.
   The same unbound-settlement path is required if entry returned but active
   bind itself failed before setting bound: preserve the bind exception and
   recover the original instead of leaving entry_settled false forever. It must
   not overwrite an already-successful bind if an observer raised afterwards.
5. **Seal using the token only.** Snapshot the attempt, original and complete
   stored capture under lock; observe native outcome/release outside it; then
   recheck exact slot/token/task/original, active bound transaction, unchanged
   admitted start/cursor, capture_stored and identical retained capture under
   lock. Require sealed false and set it exactly once. A validated nonempty
   tuple mints immutable `SearchStatusMutationPermit` with owner_kind lifecycle,
   event remove_route_source, the exact source fence and persisted canonical
   source bytes. Reservation/receipt input fields and cause fields are None.
   Retain the actual minted fence separately as attempt.source_fence and require
   `ownership._source_fence is attempt.source_fence` on every worker access,
   claim and candidate record. This detects an equal replacement fence even if
   a same-identity permit was tampered with. Never mutate a frozen permit.
   Checked empty sets sealed true with ownership and source_fence None, and
   returns None; it does not fabricate a permit.
6. **Get checked effect.** Snapshot attempt/original under lock, observe its
   active actual outcome/release outside it, then recheck exact owner and
   identities. Require bound, sealed nonempty capture, claimed and its required
   retained candidate. Return only `(classification, subject_id, revoked_ids)`
   derived from the retained checked tuple: unsent has the one removed route ID;
   sent has empty revoked IDs. UUID conversion occurs outside the lock. Empty,
   missing candidate, terminal original, foreign task and unclaimed attempt
   reject. This accessor does not export the capture or accept caller IDs. The
   shell calls it after the removal callback and before same-original outbox
   enqueue/commit; an empty seal never calls it.
7. **Ack.** Snapshot attempt/original under lock, observe outcome and native
   release outside it, then recheck all identities under lock before applying
   the outcome table below. Future resolution occurs on the loop after dropping
   the lock. No native accessor, parse, clock call, await or external equality
   callback runs while holding the slot lock.
8. **Factory failure.** Abandon preparation only when its exact original is
   still None and no entry/capture/claim exists. Resolve the signal, clear this
   attempt and record `no_transaction`; rethrow the factory exception. This is
   not the path for an entry exception after an original was returned.
9. **Recovery failure notification.** After the owner has attempted original
   exit/aclose and ack and is propagating an unresolved failure, resolve the
   attempt signal but retain the attempt, original, owner reference, capture and
   candidate. The signal means a published disposition, not successful SQL exit.
   This lets `_status_wait_attempt` report pending recovery instead of hanging
   forever on an active/incomplete original whose driver already failed.

For an empty seal with a cursor, preserve its exact key/revision/sources. With
no cursor, prove absence for the admitted operation/turn without borrowing an
unrelated preceding completed current. Both cases explicitly seal the retained
checked tuple, return None and deliberately roll back. There is no lifecycle
mutation permit, invented key or unused revision value for empty. Worker claim,
effect lookup and candidate recording reject empty mode.

## Worker facet and retained proof

Add explicit lifecycle operations to `_WorkerFacet` (currently lines423-437):

```python
require_route_original(token: _RouteRemovalToken,
    transaction: UnitOfWorkProtocol) -> _RouteRemovalScope
_record_route_capture(token: _RouteRemovalToken,
    transaction: UnitOfWorkProtocol, *, capture: _RouteRemovalCapture) -> None
route_removal_write_capture(ownership: SearchStatusMutationPermit,
    transaction: UnitOfWorkProtocol) -> _RouteRemovalCapture
claim_route_removal(ownership: SearchStatusMutationPermit,
    transaction: UnitOfWorkProtocol, *, observed_capture: _RouteRemovalCapture) -> None
require_route_removal_claim(ownership: SearchStatusMutationPermit,
    transaction: UnitOfWorkProtocol) -> None
_record_route_removal_candidate(ownership: SearchStatusMutationPermit,
    transaction: UnitOfWorkProtocol,
    *, candidate: _Candidate | Literal["preserved_sent"]) -> None
```

Every operation observes the worker transaction outcome outside the bridge lock,
then requires exact retained identity, `entry_settled=True`, `bound=True`, matching
actual transaction ID and an active worker. Never retain the worker handle.
Require no ordinary attempt and no retired/finishing slot. Generic claim/bind/
ack/retry entry points must reject lifecycle permits explicitly rather than
treating them as body or generic cleanup ownership.

`require_route_original` is a one-shot read gate, not a write claim. Under lock
it rejects capture_started and atomically marks capture_started before any SQL.
The gate returns the authentic token's retained primitive `_RouteRemovalScope`;
the repository does not directly inspect token fields. Its admission sequence is
None exactly when the acknowledged cursor is None; SQL cannot fill it in. The
repository proves the
complete zero/one target classification and source/current/index/accounting in
the bound original. Before returning, it calls `_record_route_capture` with the
complete checked primitive tuple, then returns only None. The store operation
requires capture_started true, capture_stored false and no seal/claim; it retains
all contents and sets capture_stored. A second read gate or store rejects even
when equal; a failed read does not reset the gate. No loop getter, bytes codec,
decoder or returned-envelope identity is involved. Lost/cancelled callback result
delivery cannot lose the stored proof or authorize continued sealing/claiming.
Route/domain objects, SQL rows, mappings, closures, repositories, worker handles
and mutable values cannot be retained in the tuple or returned from the callback.

`route_removal_write_capture` is the explicit pre-claim sealed-read accessor.
It authenticates the active bound transaction, exact immutable permit and
separately retained fence identity, sealed/stored nonempty capture and unchanged
admission/cursor, then returns that closed tuple only to the synchronous worker
caller. It does not claim or mutate proof. The repository derives its reopening
scope from the sealed permit and this retained tuple before constructing the
local observed_capture. Requiring an existing write claim here would reverse
the necessary proof-before-write ordering. Do not return this tuple through
native run_sync or export it to the lifecycle loop.

The seal binds classification, exact canonical source bytes, captured admission,
current key/revision and equal current/index revisions. Its current-route fence
requires `legacy_key=None`, `operation_key=captured.key`, route ID equal to the
captured cursor route, and both revisions equal to the captured revision. Empty
means no target expected by that cursor and a complete empty selected target
set. Missing expected route/source/index is corruption. Legacy/multiple/foreign
current targets reject; observed newer SQL state cannot refresh the slot.
For nonterminal current, session must equal original admission. Authentic
answered/rejected preservation requires current.session None; the canonical
route still binds the original admitted session. Do not compare a required null
terminal session to the admission UUID and reject a genuine receipt.

The first writing callback reopens the complete target set and proof, validates
a local `_RouteRemovalCapture` outside the lock, then passes it as the required
`observed_capture` argument to `claim_route_removal`. The facet observes the
active native worker outside the lock; under lock it rechecks exact permit/
original/transaction identity and seal, deep-compares every validated primitive
against the retained checked capture, and only then marks claimed. No write is
allowed before this atomic comparison/claim, including release, consume, source,
status or outbox. SQL and native accessors never execute under the lock.
Record a cursor `_Candidate` for unsent removal after the surviving current is
proved consistent. Validate with a new lifecycle-specific validator; do not
teach generic `_candidate` (line354) that all remove_route_source permits are
valid. Require effect cursor, same key, revision exactly r+1, phase closing,
unchanged validation, cleanup_complete false, unchanged reservation, route None,
no receipt/audit, and call/cost IDs established by the retained captured proof
and verified again in the reopened released-current proof. The acknowledged r3
cursor may predate real consume and have no call ID; its legitimate cancelled
call ID must appear in the r4 candidate. Do not require equality to stale cursor
accounting IDs or to previous sources with only route removed. No terminal-source
kind/ID or effect removed is allowed for this unsent candidate.
Reuse `_candidate_values` for the exact `_Candidate` branch's primitive checks
outside the lock; dispatch the exact sent marker separately. Source IDs and
fences must be validated closed types before any equality comparison under lock.

For sent, record the exact closed `preserved_sent` marker only after the callback
proves the sealed source/current/index/accounting were preserved. It does not
pretend to advance a cursor. The outbox still runs in this original before
commit; a later outbox failure causes rollback. Empty has no writing callback,
claim or cursor candidate: seal checked capture and deliberately roll back.

Cause timing for this bounded resource operation: lifecycle permits carry no
cleanup-cause authority. A later `_request` records the new causes/scopes but
does not invalidate this same-owner route removal solely because a new reason
arrived. The complete original still must settle before any second operation.
No lifecycle ack consumes those new or old causes; generic cleanup finalization
continues to enforce its existing generation/claim boundary independently.

## Entry and acknowledgement outcomes

All observations below come from the exact retained original. Once an ID has
been observed, every later non-None outcome must have that ID and a later None
cannot erase it. On the settled failed-entry path only, the first later real
outcome may establish an ID if the initial observation failed or returned None.

| Original observation | Required bridge result |
| --- | --- |
| Factory failed with no returned original | Explicit abandonment only: no_transaction; no cursor change. |
| Settled failed entry, unbound, no ID ever observed, outcome None, native release true | no_transaction; no write/cause/cleanup success. |
| Same preallocation case with release false or invalid/missing observer | unresolved; retain and recover exact original. |
| Genuine not_started with matching actual ID, exit_complete and release true, unbound | not_started; never label rollback. |
| Genuine rolled_back with matching ID, exit_complete and release true | checked_empty only for bound, sealed checked-empty; otherwise rolled_back. Neither installs a cursor. |
| Committed with matching ID, exit_complete and release true | Require bound, sealed nonempty mode, claim and its required retained candidate; install unsent cursor or preserve sent cursor, return committed. |
| Committed failed entry or committed missing candidate | unresolved, even if release completed. |
| Active, incomplete exit, incomplete native release, mismatch, unknown | unresolved. Native release alone never establishes rollback/commit. |

Ack snapshots do not mutate a cursor before full exit. Candidate delivery failure
does not license replay; a known committed cancellation installs the retained
candidate after full exit and then propagates the same cancellation. Unknown
retains all bounded recovery state and forbids replacement work.

On a terminal disposition, save only token/disposition in `route_removal_ack`,
remove the active route attempt, and release its original, capture, candidate,
source fence and owner reference outside the lock. Preserve `slot.causes`, both cause generations,
finish state, cleanup scopes and retirement. A second ack for the retained last
token returns the same disposition without mutation. A stale different token
rejects. Do not route this through generic `_ack`, which currently advances
acknowledged_cause_generation for cleanup permits at lines914-917.

## Complete existing slot gate inventory

The following includes every current `slot.attempt` site and associated lifetime
gate in status_writes.py. Add direct route checks where stated; do not rely only
on incidental `closing` rejection for mutual exclusion.

| Existing method / current line | Required route-attempt treatment |
| --- | --- |
| `_begin`450, assignment472, replacement474 | New slot starts with neither route attempt nor last route ack. Existing slot cannot be replaced unless actually retired; retired invariant requires no retained route original. |
| `_body`479 / `_current`520 | Keep exact slot/task/retired identity checks. These do not grant route ownership. Route helpers add their own actual task check. |
| `_committed_start`492, pending check502 | Reject any route attempt; do not let a pending source operation validate a body start continuation. |
| `_body_mutation`547, pending check563, assignment579 | Reject any route attempt before minting/overwriting generic acknowledgement. This covers `_mutation`, `_reservation`, `_route`, `_receipt`. |
| `_route_attempt`606 / `_receipt_attempt`657 / `_reservation_attempt`704 | Add route-attempt exclusion alongside each existing attempt/finish check (615/666/713); no body retry lookup during removal. |
| `_cleanup_mutation`742, check748, assignment760 | Reject route attempt before minting close/finalization. Removal acknowledgement is not this method's cleanup-cause acknowledgement. |
| `_mutation_value`763 | Keep ordinary mint semantics. New route seal builds its closed lifecycle permit separately, including exact fence/input; do not widen this helper into an unconstrained issuer. |
| `_bind`794, lookup802 | Reject lifecycle permit and any route attempt. Only new note/bind methods support pre-entry retention. |
| `_worker`813, lookup832 | Reject lifecycle permit and any route attempt. Lifecycle has dedicated original/claim/candidate checks including bound. |
| `_ack`861, lookup864, recheck879 | Reject lifecycle permit; reject the invariant of both active attempt kinds. An exact already-settled ordinary duplicate ack may return its unchanged stored result while route work exists, but cannot modify that work or its cursor. |
| `_ack` retirement918-932 | Assert no active route attempt before setting retired; clear bounded last route ack together with existing terminal slot references. |
| `_retry`940, check947, assignment961 | Reject lifecycle permit and any route attempt. No retry inferred from unknown, checked-empty or observation-only failed entry. A later route invocation requires prior exact terminal resolution. |
| `_close`963 | Preserve ordinary body/cleanup revocation. Do not drop a route original or apply generic cause-generation revocation to this cause-neutral resource operation. Record all new causes/scopes. |
| `_before_suspend`984 | Reject any route attempt, including one not yet entered; no body plan transfer while owned removal exists. |
| `_suspend`994 | May release/revoke only ordinary unbound body state. Never revoke/drop route state when the producer signals quiescence while early cleanup is running. |
| `_resume`1002 | Explicitly reject route attempt as well as existing closing/body-owner rules; do not transfer its original task. |
| `_pending`1009 | Return the route settlement signal whenever route_removal exists, including noted-but-unbound partial entry. If both attempt kinds exist, reject the invariant rather than choosing one. |
| `_finish_owner`1015 | Reject active route attempt before authorizing finish recovery. |
| `_prepare_finish`1028 | Check route attempt OR ordinary attempt with retained original BEFORE mutating finish_attempted. Return false without revoking/removing either or changing finish state. An ordinary unnoted attempt keeps existing revocation semantics; terminal/cause prerequisites remain. |
| `_released`1055, assignment1070 | Refuse release/finish issuance while route attempt or retained ordinary original exists; no body/task clearing on this path. Its successful call must see zero pending originals and no route attempt. |

`status_lifecycle.py` needs no authority change. Its publication token/revision,
`publish_phase`, `reset`, and `citation_from_evidence` are process observations;
none may settle an original, acknowledge causes, bypass the bridge cursor, or
make this incomplete cleanup terminal.

## Handoff lifecycle sites that must change together

- `_status_owner`322: explicitly reject lifecycle permits from generic bind/ack/
  retry. Add route wrappers with the exact retained owner checks above.
- `_status_wait_attempt`361: use the expanded pending lookup. After the signal
  resolves, a still-retained attempt means pending recovery. Never infer success
  from a done Future. Reject self-wait on the route original's own task.
- `begin`385 and `close`495 replacement predicates: preserve their nonretired
  slot barrier. No unknown/incomplete route disposition may retire the slot or
  fall through into an invocation-local destructive close.
- `finish`453: check route attempt OR ordinary attempt with a retained original
  before `_prepare_finish`, `lease.finish_body`, `_released`, or clearing
  `record.cleanup`, lease and producer signal. Return None without those
  mutations when either pending original exists. The `_clean` caller reports
  pending recovery; it cannot turn that return into CLOSED. This includes a
  failure while draining the preceding body original, before any route attempt
  was prepared, not only failure inside route removal.
- Split `_Lifecycle`39 into the route port (required close_owned_turn plus the
  separate unowned close_turn) and citation close port. Update workflow's route
  protocol and constructor check; no optional `getattr(..., fallback)` dispatch.
- `_clean` early route call633-639 must pass exact handoff/record/cleanup. Any
  exception sets `drained=False`; current code only assigns primary and can
  re-enter the route path later in the scope loop.
- `_clean` scope call656 must use an owned helper, e.g.
  `_direct_owned(record, cleanup, reason)`, that calls owned route cleanup and
  ordinary citation cleanup while combining exceptions. Keep invocation-local
  `_direct(turn_id, reason)` separate. Never synthesize an owner there.
- `_clean` finally662-675 must preserve record/cleanup and pending ordinary or
  route original state, report coverage failure and keep the primary error.
  It cannot publish a finish permit. After successfully acknowledged resource
  removal, existing missing terminal/completion integration still reports
  pending recovery honestly; this change does not complete GateB.
- `_wait` fallback finally612-614: do not erase the exact fallback driver's
  cleanup ownership while a retained ordinary or route original still prevents
  finish. For a route original created by that fallback, its weak owner identity
  still requires the exact original task. A new task is not a recovery
  substitute. Normal resolved fallback continues to clear the driver as existing
  tests require.
- `_capture`568 and `_wait`582: a returned `_Result(error)`/settled cleanup Future
  does not erase an unresolved route attempt or permit replay. Wake observers
  with failure while retaining the exact original. No autonomous cleanup-owner
  restart or fallback takeover after unknown is introduced.

All native recovery is attempted in the original task before it returns. If
recovery still cannot establish full release/known outcome, retain the bounded
original and ownership state and fail closed. This map does not invent a new
cross-task recovery service after that task terminates.

## Exact test additions and migration points

Use a new `tests/integration/search/test_search_status_route_removal.py` with
actual `AsyncUnitOfWorkFactory`, real repository, genuine `_OperationHandoff`
cleanup task and real start/reserve/route writers. Reuse the route/accounting
fixtures from `test_search_status_route_writes.py` and
`test_search_route_persistence.py`. Test observers must wrap/observe the actual
native original; do not provide synthetic TransactionOutcome objects, assign
slot cursors, fake claim/candidate writes, or manually instantiate `_Cleanup` as
authority. Hold actual `_request`-created cleanup with finally-owned gates when
isolating a bridge boundary. Every injected fault must restore hooks and recover
inside the actual owning task before it returns; fixture teardown cannot take
over a native original. Tests of genuinely unknown outcome keep it fenced and
make no invented rollback or replacement-owner claim.

Add these named cases (parameter lists are part of the intended evidence):

| New test | Required genuine observation |
| --- | --- |
| `test_owned_removal_uses_handoff_factory_and_repository` | Hand-off observing factory returns actual originals; lifecycle's separate factory is a raising trap. Exact original gets all entry/read/write/commit/exit/recovery calls. Other bridge's repository rejects even checked-empty capture before writes. |
| `test_route_preparation_requires_actual_cleanup_task_and_exclusive_slot` | Wrong task, copied record/cleanup/token, unrelated lifecycle and ordinary pending original all reject before factory/SQL; actual owner succeeds. |
| `test_factory_failure_abandons_only_unnoted_route_preparation` | Real cleanup factory raises synchronously; no original/SQL, same primary, signal settled and zero active route attempts. A noted original cannot use this abandonment method. |
| `test_preallocation_entry_failure_requires_native_terminal_release` | Fail actual native entry before sync allocation; observe None and release false, then same-owner aclose and release true. No claim/candidate, no invented txID/rollback. |
| `test_allocated_entry_failure_retains_actual_transaction_identity` | Parametrize actual connection/BEGIN failure before started and failure after real BEGIN, with native exit yielding not_started/rolled_back. No successful bind; genuine ID retained and recognized only after complete native release. |
| `test_partial_entry_recovery_never_authorizes_worker` | After real BEGIN make entry fail and native close fail once; unbound active/incomplete original stays retained. First capture/claim and attempted active bind all reject; same-task aclose then real rollback/full-exit ack resolves. |
| `test_failed_entry_outcome_accessor_failure_keeps_original_and_primary` | Fail observer after real entry exception, restore it, recover exact original and observe actual stable ID. Primary exception identity is preserved and no work is authorized. |
| `test_route_capture_is_retained_before_native_result_delivery` | Gate/cancel real native run_sync result delivery after repository capture. Complete immutable primitive tuple is already stored and callback returns only None; no domain result escapes, no replacement capture/source refresh, original rolls back/exits before error. |
| `test_route_capture_read_gate_and_store_are_each_one_shot` | Actual callback marks capture_started before reading and retains the full tuple before None return. Duplicate read, duplicate equal store, store before read gate and reset after failed capture all reject without writes. |
| `test_route_capture_seal_rejects_changed_or_multiple_current_targets` | Parametrize stale current/index/source, foreign operation, legacy target, extra route and missing expected source; keep strict repository proof, unchanged complete SQL snapshot and no release/outbox. |
| `test_route_claim_requires_exact_seal_and_original` | Sealed-read accessor authenticates before any claim. Copied permit, equal replacement fence on the same permit, another real native worker and duplicate claim/candidate reject. Parametrize each changed component of the locally observed tuple and hostile tuple/leaf subclasses; exact deep comparison and identity gate reject before the first finance/source/status/outbox write. |
| `test_unsent_removal_candidate_waits_for_original_full_exit` | Parametrize genuine unconsumed/consumed route. The consumed case has acknowledged r3 before consume with no call ID; reopened proof gives the real cancelled call ID in the retained r4 candidate. Candidate precedes callback return, cursor waits for full exit, and finance/source/index/marker predicates plus strict proof hold. |
| `test_sent_and_checked_empty_are_distinct_acknowledged_outcomes` | Sent preserves source/index/current/finance and real outbox, including authentic receipt current.session None with route bound to original admitted session. Empty has sealed true, no mutation permit, no claim/effect lookup and deliberate rollback. Expected-but-missing source is corruption. |
| `test_route_effect_requires_claimed_candidate_in_active_original` | Real unsent and sent callbacks yield effect subject/IDs exclusively from retained tuple; sent revoked IDs are empty. Wrong task/token, missing candidate, unclaimed attempt, empty and committed/exited original reject. Same original receives actual outbox writes. |
| `test_owned_removal_failure_rolls_back_every_destructive_stage` | Genuine SQL trigger faults after financial update, marker deletion, source deletion, index deletion and current CAS; full before-image restored, cursor unchanged, original known rollback/full exit. |
| `test_committed_removal_lost_delivery_installs_once_without_replay` | Actual cancellation after real candidate and actual committed result loss; known commit/full exit installs once, preserves cancellation and does not reopen removal transaction. |
| `test_route_unknown_or_missing_candidate_stays_retained` | Parametrize real driver commit-then-raise, suppressed real candidate recording, incomplete native close, and ack fault. No cursor guess, new permit/original, finish mutation, retirement or replacement begin. Recoverable close case later uses exact original owner. |
| `test_late_close_cause_does_not_get_acknowledged_by_route_removal` | Real `_request` before/after worker claim records added cause/wide scope. Same route transaction settles once; both acknowledged cause counters and applied scopes remain unchanged by route ack. |
| `test_early_owned_close_failure_does_not_reenter_or_discard_owner` | Gate actual early route original while producer active; fail/recover or leave unresolved. No later scope retry after failure; unresolved keeps exact cleanup, lease, signal, weak task identity and strong original, finish_attempted unchanged. |
| `test_pending_route_attempt_blocks_all_issuance_and_finish_gates` | Exercise public/private handoff entry points with real noted, bound, sealed, claimed and incomplete-exit route states; no generic body/cleanup/finish issuance, retry, suspend publication or slot replacement. |
| `test_failed_ordinary_original_drain_keeps_finish_and_owner_pending` | Before any route attempt, actual preceding body original remains incomplete or unknown and drain fails. `_clean` finally and direct finish leave finish_attempted unchanged and preserve ordinary original, cleanup, lease and producer signal. No cleanup-owner takeover or release follows a done failure signal. |
| `test_route_ack_is_bounded_and_does_not_complete_cleanup` | Repeated exact ack is idempotent; later preparation discards only previous compact ack; successful resource removal leaves cleanup_complete false, no retirement/finish permit, unchanged cause ack and honest GateB failure. |

Migrate the existing genuine
`test_search_route_persistence.py::test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity`
(currently line505, consumed/unconsumed parameterization) through actual cleanup
ownership. Preserve every existing finance, marker, canonical source and index
assertion; add exact current revision, watermark/validation and strict proof.
Also migrate
`test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release`
(line613) while retaining its real signal/outbox and finance-preservation checks.

Update existing shape guards deliberately:
`test_status_writes.py::test_private_records_have_only_the_accepted_fields`,
`test_worker_facet_exposes_only_the_three_repository_operations` (rename to the
new closed operation set), and permit opacity coverage for the new token.
Update route doubles/route observers to the required owned signature without
changing citation signatures. Relevant files are `tests/fixtures/search_status_owned.py`,
`tests/fixtures/search_answer_path.py`, `test_controlled_search_workflow_composition.py`,
`test_search_operation_handoff.py`, `test_search_status_workflow_shell.py`,
`test_search_status_bridge_transactions.py`, `test_search_status_mutations.py`
and `test_status_writes.py`. Actual lifecycle constructors need no new deps.

Retain these existing bridge tests as regression boundaries, without weakening
their assertions: `test_actual_clean_drains_original_ack_before_entering_resource_transaction`,
`test_actual_cleanup_cause_generation_linearizes_at_worker_claim`,
`test_known_commit_needs_complete_exit_then_same_owner_aclose_recovery`,
`test_unknown_or_committed_missing_candidate_remains_bounded_and_unresolved`,
`test_terminal_cleanup_selection_requires_already_applied_resource_scopes`,
`test_bounded_turnover_clears_retired_slot_and_never_revives_stale_permits`, and
`test_unmodified_clean_preserves_real_resource_failure_fallback_and_scope_behavior`.
The new route branch does not alter their ordinary `_Attempt` outcome semantics.

Root owns selecting and running the exact test/static packet after implementation;
this source map reports no validation result and changes no release gate.
