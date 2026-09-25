# Route writer continuation — source preparation

2026-09-23. SOURCE ONLY. No production/test changes, execution, imports, SQL,
collection, network or children. This proposes the next route-only contract;
it does not amend the budget writer's active implementation scope or release work.

## Verdict and exact evidence

**Confirmed interface gap, not an executed failing test.** The adopted source-writer
report §§1/3/4 requires unchanged route retry and known-commit verification, but
does not retain the complete route in an authentic capability or provide a callable
that recovers that input after its writing coroutine raises. Its root adjudication
already requires distinct first-write/replay paths and forbids release merely from
a route-persistence exception. Blueprint §§4/6/10 supplies the unchanged owner,
claim, CAS and original-transaction rules. The budget amendment resolves this same
lifetime problem for reservations only; it does not silently fix route inputs.

Source paths below are relative to this worktree. `search/` abbreviates
`apps/core/src/tuntun_core/services/search/`; `frozen/` abbreviates
`.superpowers/sdd/search-status-budget-writer-implementation-before/apps/core/src/tuntun_core/services/search/`.

- `search/mode_policy.py:190–250` allocates request/attempt and route/idempotency
  IDs, captures route times and builds the full authorization in a local variable.
  `:251–259` awaits persistence and, for every ordinary Exception, releases its
  reservation before rethrowing. Cancellation is a BaseException and bypasses
  this particular handler; cancellation still needs original-outcome accounting.
- `bootstrap/container.py:1703–1720` owns the route UoW, awaits the source callback
  and commit, but currently neither binds nor acknowledges a status permit.
  A successful commit followed by an ordinary delivery/exit failure therefore
  reaches the policy's generic release branch. Source inspection proves this
  branch has no commit distinction; it does not prove every UoW raises that way.
- `search/route_authorization.py:1495–1538` canonicalizes the current argument,
  returns early for an equal existing source, or matches budget tuple fields and
  inserts. It has no status claim/bind. Equality only compares against a row that
  exists now: rollback removes that comparison baseline. Changing, for example,
  a valid policy/review version or idempotency key with the same route/reservation
  IDs can satisfy current route validation and the same budget tuple. No original
  bytes exist there to reject it. `:643–658` already supplies strict canonical
  parsing with a 65,536-byte bound; `:1540–1554` is an async source read only.
- `frozen/status_writes.py:87–100` authentic mutation permits contain IDs,
  event and captured revision, but no route bytes. `:264–274` checks bind_route's
  reservation/route tuple. `:125–140,616–716` retains one attempt or most-recent
  authentic acknowledgement and supports same-token rollback retry. It preserves
  neither a route object nor its original canonical bytes. `_retry` proves owner
  state/revision, not input equivalence. Copying a permit remains rejected.
- `frozen/operation_handoff.py:139–144,180–204` exposes issuance/bind/ack/retry
  only when the caller already has its permit. There is no route-attempt lookup.
  `:256–295` separates DECIDING, published-plan suspension and ANSWERING;
  `:326–338` closes/suspends on failure. `search/workflow.py:810–820` immediately
  calls that failure path after an exception escapes `_decide`. Thus re-invoking
  public decide after failure is not an existing retry path, and neither a new
  task nor the later answer body may recover deciding-route authority.
- Current `search_status_repository.py` has no `bind_route_in_uow` or
  `verify_bound_route_in_uow` definitions. These remain next-writer dependencies,
  not accepted source-binding implementation. Existing general coverage/source
  verification should be reused rather than duplicated.

On rollback, the current route bytes survive only while an original local/object
reference survives; no bounded production recovery holder records them. On commit,
canonical bytes survive in SQL, but SQL existence is not the original permit or
permission to replay. Merely adding adopted owner/permit keywords would retain
the genuine token in the slot after acknowledgement, yet still lose the input
baseline and leave no narrow route lookup. The gap is therefore contractual as
well as the expected unimplemented source-writer work.

## Minimal decision proposed for root adoption

Adopt logical continuation using the existing permit/slot, matching the already
adopted reservation approach without changing it. Literal live-call locals are
adequate only if all retries happen before that call returns/raises; that narrower
choice cannot satisfy recovery after a propagated writer failure. A second holder,
service-bound owner, archive or generic execution broker is unnecessary.

Add `_route_input: bytes | None` to SearchStatusMutationPermit, nonempty exact
canonical SearchRouteAuthorization bytes only for bind_route, otherwise None.
Retain the existing reservation field unchanged. Use the existing canonical route
format and 65,536-byte parser bound, not a new wire/schema format. This captures
ALL contract fields: IDs/admission tuple, subject/consent/privacy generations,
provider/model/review/policy/pricing/citation versions, caps/pass/parent,
request commitment, idempotency key, issue and expiry times, including defaults.
Primitive bytes/type/length checks occur outside the slot lock; canonical parsing
and route validation do not run inside it. No owner, task, UoW or mutable model
enters the payload. A later mutation supersedes recovery eligibility; retirement
drops active references. Holding an old immutable token externally is no authority.

Proposed exact private callable surface (in addition to adopted owner keywords):

```python
def _OperationHandoff.status_route(
    self, record: _Record, *, route_authorization_id: UUID,
    budget_reservation_id: UUID, route_input: bytes,
) -> SearchStatusMutationPermit: ...

def _OperationHandoff._status_route_attempt(
    self, record: _Record,
) -> tuple[SearchStatusMutationPermit, Literal['rolled_back', 'committed']]: ...

async def _SqlSearchRoutePersistence.persist_issued(
    self, route: SearchRouteAuthorization, *, handoff: _OperationHandoff,
    record: _Record, ownership: SearchStatusMutationPermit,
) -> None: ...

async def _SqlSearchRoutePersistence._resume_issued(
    self, *, handoff: _OperationHandoff, record: _Record,
) -> SearchRouteAuthorization: ...

async def _SqlSearchRoutePersistence._read_committed_issued(
    self, *, handoff: _OperationHandoff, record: _Record,
    ownership: SearchStatusMutationPermit,
) -> SearchRouteAuthorization: ...
```

RoutePersistencePort requires these route adapter operations where called; no
default owner/permit or optional status injection. The existing SQL source method
keeps the adopted required `key`, `expected_revision`, `ownership`, `status`,
`status_repository` keywords. Add the adopted synchronous require/insert source
kernels and repository `bind_route_in_uow` / `verify_bound_route_in_uow` signatures
unchanged from source-writer report §3/§4. Pure canonical encoding/parsing already
exists; do not create a second serializer.

`status_route` requires the exact active deciding task/record, DECIDING/no plan/
not closing and today's reserved/no-route cursor with the same reservation ID.
Generic `status_mutation(... event='bind_route')` must reject; no unsealed issuer.
The new lookup requires that same original deciding owner, no outstanding attempt,
and the exact most-recent authentic route permit with a genuine resolved ack.
Rollback requires original key/r, reserved/no-route and matching reservation;
commit requires key/r+1, reserved and the matching bound reservation/route tuple.
Reject unclaimed/unresolved/incomplete exit, supersession, closure, retirement,
copied record/token, other task and later ANSWERING even if it holds the record.
The lookup does not infer outcome from SQL or a caller flag.

Policy builds the route once and seals canonical bytes immediately before its
writer await. Adapter and SQL source entry compare full canonical argument bytes
with the authentic baseline before opening a write UoW / before INSERT respectively;
also require exact event/source/admission/key/revision. Independently valid changed
input rejects before INSERT. Equality never replaces worker claim. The callback
claims first, rejects existing source as first-write conflict, verifies/inserts
the genuine source and performs bind/CAS/candidate capture in the same UoW.
The adopted original-UoW shell resolves commit plus exit and acknowledges even
when no callback/commit return was delivered; preserve primary exceptions.

`_resume_issued` is the concrete selection callable: recover only sealed input
from `_status_route_attempt(record)`. On affirmative rollback call actual
`status_retry(record, permit)`, then the mandatory unchanged writer in a new
original UoW. Reuse UUIDs/times/bytes; never call policy.decide/reservation again.
Live source/authorization rules still apply; original bytes are no expiry waiver.
On commit call `_read_committed_issued`, never retry/bind/claim/insert. Its single
read callback reopens the exact canonical source, compares its FULL bytes to the
sealed input, then verifies coverage/current/index/source at captured key/r+1,
IDs and issued_at. Exit the read UoW before returning that parsed ordinary route.
Repeat the exact committed lookup after read exit and require identical permit
identity/resulting cursor; handoff.check alone is insufficient. Missing/changed/
removed sources or index fail without repair. Historical read verification does
not rerun current consent/expiry policy to alter an already committed result.

## Lost delivery, abandonment and the genuine caller boundary

The policy's generic release branch cannot survive unchanged. It must reconcile
the original route acknowledgement before any release decision. Committed,
unresolved, unclaimed or incomplete exit cannot enter release merely because an
exception was raised. After known commit, propagate cancellation/primary failure
with the acknowledged r+1 available to existing close ownership. Actual later
proven-unsent close may release/remove a committed route under its own authority;
that is distinct from releasing its reservation behind a surviving route/index.

For affirmative rollback, existing authorized proven-unsent release can remain an
**abandonment** action, preserving the primary exception if release fails. Once
abandoned/released or closed, that invocation cannot claim a usable route retry.
The new continuation seam is for the still-active same body before abandonment;
it introduces no automatic retry count or public retry API. A real integration
test must call it after an actual adapter failure from that same live owner.

Bounded consistency check requested by root: current repository `_state`
`:1115–1124` requires allowed accounting and v=false for reserved, **not**
`reservation_state == 'reserved'`. `_prove:1018–1044` reopens real accounting;
`search/receipts.py:511–529` admits authenticated released accounting only with
finished/reconciled transport, no charge/ledger and a compatible cancelled call
if present. Frozen `consent_budget.py:65–82` forwards a never-sent TransportProof;
frozen budget `guard.py:942–1003,1019–1031` independently checks reserved/allowed
state and not-claimed/no-call (or the narrowly proven claim-begun case), then
records released/finished/reconciled in its own UoW. Consequently an authentic
release after affirmative route rollback need not corrupt the reserved projection
or require a newly invented phase transition. It does not prove terminal state
or cleanup completion. Conversely later route INSERT requires budget state
reserved via `route_authorization.py:727–730,1525`, so released accounting cannot
support a successful same-input route retry. Owner authorization, original ack
selection and explicit abandonment remain necessary; the phase name alone is
not a reason to move release into a different owner. If the owner is closing or
the original outcome is not affirmative rollback, defer to the existing actual
owned cleanup chain rather than calling the generic policy release branch.

There is no honest claim of public workflow retry today: workflow:819 closes
immediately. Choosing to invoke a continuation from `_decide` before its existing
failure boundary would require an explicit owner selection there; it must not be
implemented by re-entering public decide or by swallowing cancellation. This
report proposes the internal selection seam and preserves the existing workflow
failure policy. If root instead requires mode-policy-level continuation after
its own failure escapes, its rollback release/abandonment must first be moved to
an explicit owner-abandon path, and a narrow policy continuation returning the
fixed controlled WebModeDecision must be specified. That is the precise remaining
caller-choice, not permission to invent an automatic retry policy.

## Files and genuine verification obligations

Required production files for this proposal: `search/status_writes.py` and
`search/operation_handoff.py` (route-only addition after budget writer acceptance),
`search/mode_policy.py`, `search/route_authorization.py`,
`bootstrap/container.py`, `adapters/sqlcipher/search_status_repository.py`;
`search/workflow.py` only for adopted mandatory owner forwarding/port alignment.
Do not edit budget implementation or receipts/two_pass for this route group.
Composition must inject the same actual worker facet/repository. Predecessor0022
fixture uses genuine extracted source kernels; complete-coverage callers use
mandatory owner wrappers. Adopted source-writer §5 already lists caller migrations.

- `tests/unit/search/test_status_writes.py` and
  `tests/integration/search/test_search_operation_handoff.py`: sealed issuance,
  full bounded payload checks, generic bypass rejection, true owner lookup,
  rollback/committed cursor distinctions, close/plan/task/supersession/retirement.
- `tests/integration/search/test_search_route_persistence.py`: add real scratch
  UoW/source/status integration. Its current Db at :37 is a SQL-shaped fake and
  cannot establish actual rollback or commit/exit. Seed genuine owned reservation,
  install complete coverage, bind source+index+status in one real transaction.
- Inject failure after real source INSERT and before/at bind CAS: rollback removes
  source/index and preserves r. Resume through the actual adapter with exact same
  token/bytes; assert one route and r+1, no new ID/time/consent/review/reservation.
  Use genuine valid alternate route contracts with the same IDs changing issue/
  expiry together, idempotency key, policy/review/citation values, cap, commitment
  and subject/generation fields. Require pre-INSERT rejection, not merely invalid
  contract construction or mocked signature failures. Test differing IDs too.
- Claim-before-close vs close-before-claim, late callback, unknown original outcome
  and incomplete exit: real worker/UoW outcome evidence, no fresh token rescue.
- Commit source+bind then lose result/commit delivery; verify original exit/ack
  advances r+1. Same-owner committed continuation reads only and returns the exact
  source; assert no INSERT/UPDATE/claim/rebind/release or revision change. Close or
  supersede during read exit rejects delivery. Remove/change source or index and
  assert failure without recreation. Equal source in a new first-write attempt
  conflicts even with intact index; missing index never backfills.
- `tests/unit/search/test_mode_policy.py:569` currently expects unconditional
  persistence-failure release. Replace with outcome-specific abandonment assertions;
  supplement with real policy+adapter integration for committed lost delivery,
  unresolved outcome, cancellation and a failing release preserving primary error.
  `test_search_status_persistence.py` and production composition tests prove
  predecessor compatibility and mandatory actual-owner wiring.

Receipt forward dependency only: `search/receipts.py:782–815` retains draft and
captured now only in the call, derives the receipt at :805, then inserts/commits.
Frozen bind_receipt tokens likewise carry IDs rather than complete draft/input.
Deterministic receipt UUID and authentic settlement cannot distinguish two valid
different drafts under that UUID after rollback. The adopted receipt wording has
the same input-retention/callable-selection issue. Its group must resolve it;
this report neither designs nor releases receipt changes.

## Source identity and unresolved decisions

Inspected SHA-256 values (bridge/handoff are frozen before-images, not concurrent
budget edits):

```text
mode_policy.py        097c85d285e61d8479b4ff562b022ca4499dafb62536d2f2b1fb0e03ea5ef4c2
route_authorization.py 1168fa5bb17b0a49d98074677dfe14b683719a8ea078784ace7c9fbffe8a9526
container.py          56c8e7734da39b997206facc4995cdc8cc6b334a645aa8f293b731b54bf3e4f4
workflow.py           805083a59856bc32f66a6cd3365541b6e53b43a483d1af40b2a0d0e51c72ee8f
receipts.py           68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5
search_status_repository.py ba4607bd2a1954b7d8adaedaf4b85b7ad5994e7598e92fc7a2988cbce437ed78
frozen/status_writes.py 21962398937721b8b32e90f87baa2bff7cebc6bb3615f36889fa934caf7b494b
frozen/operation_handoff.py 571bc988679e13287d9df67076d5e3e41befff1f342ba647275d1226bdecbc20
frozen budget/guard.py d08e8cea8b24042764380007d7dfeb7ee72dadd841b73c9a1b719ce9e4bfd558
frozen/consent_budget.py 4d9e924d7c7dc3ce9842bf5d67c263594631ffbaa3dab9ae5ffbd6abfcd0be2c
```

Root must adopt or reject (1) sealed route input and narrow existing-slot lookup,
(2) adapter-level logical continuation before abandonment versus the wider
policy-level continuation described above. Recommended: adopt (1) and the bounded
adapter callable in (2), with no public retry behavior change. Original-UoW ack,
full-byte equality, no committed generic release and no source/index repair are
requirements already implied by the adopted contract, not optional choices.
