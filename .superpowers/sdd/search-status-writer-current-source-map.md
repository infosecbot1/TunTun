# Search status writer — current source map

2026-09-23. Source-only readiness audit against accepted blueprint sections 7
and 10 and `search-status-task3-design-acceptance.md`. Paths below are relative
to this worktree; line numbers identify the source inspected for this report.
Only this report was created. No imports, runtime, tests, migration, database,
network, Git writes, installed credentials, providers or devices were used.
Schema 0023 acceptance is an input, not a runtime claim. The repository and
`services/search/status_writes.py` remain absent. Gate B policy is not selected.

## Finding

The accepted private bridge maps onto the existing handoff without another
operation owner or lease, but cannot yet be implemented as a complete writer
integration by adding permit classes alone. The current source lacks a durable
cursor, per-transaction claim/result acknowledgement, an explicit successful
finish proof, and original-UoW terminal outcome reporting. Real reservation,
route and receipt writers must claim inside their existing worker callbacks;
their callers must acknowledge that same transaction after commit and exit.

The smallest useful private slice is the bridge plus real handoff issuance,
revocation, suspension/resumption and finish integration, with a narrow
transaction-outcome contract. That slice establishes ownership mechanics only.
A runnable production slice additionally needs the repository/source verifier,
mandatory real writer plumbing and composition; it cannot truthfully claim
coverage by replacing these with optional hooks or pure bridge tests.

## Existing owner and exact seams

All handoff references are
`apps/core/src/tuntun_core/services/search/operation_handoff.py`.

| Existing signature / location | Source fact | Required bridge attachment |
| --- | --- | --- |
| `_Record` :89 | Contains binding, exact admission, existing lease, producer-quiescent future, phase, closing flag, plan, cleanup. No status key, durable revision, publication token or body task identity. | Keep the current record as authority; give its bounded private slot a nonce/cursor and captured issuing task. Do not put the record, lease, task or callbacks in permits. |
| `_admitted(turn_id) -> tuple[SessionAdmission, TurnBinding]` :114; `begin(turn_id) -> _Record` :125 | Resolves exact admission, requires active turn, rejects reused current binding or a predecessor with live lease, enters one lease, stores one current record. | Generate the operation UUID/start token once here, capturing exact household/turn/context-session. Add unresolved-transaction and pending-completion replacement gates; the present `previous.lease is not None` test ceases protecting the record after finish. |
| `check(record) -> None` :135 | Checks closing then lease activity. Does not compare `self.current is record` or current task. | Body issuance must additionally check both exact current record and task identity before capturing committed key/revision/event/source IDs. |
| `publish_plan(record, plan) -> None` :141 | Checks, stores plan, suspends body, sets `PENDING_PLAN`, signals quiescence. | Require all transaction results acknowledged; revoke unused tokens and clear issuing task before suspension. |
| `answer(turn_id, plan) -> _Record` :149 | Requires identical plan, pending phase, same turn/admission/binding; resumes the same lease and replaces quiescence future. | Capture resumed task identity and continue acknowledged cursor; never mint a second start. Cross-task resume is intentional. |
| `failed(record, primary) -> None` :180 | Calls `_request`, suspends body, signals quiescence, waits existing cleanup, preserves primary exception. | Revoke unclaimed body work synchronously; preserve/resolve claimed original transaction before cursor transfer or competing close mutation. |
| `_request(record, reason) -> _Cleanup` :224 | Immediately sets closing and clears plan; creates one gated cleanup task or records setup failure. Reuses existing cleanup. | Under the shared short lock revoke issued/unclaimed permits and close body issuance at this fence. Claimed work retains its already-admitted transaction and bounded result. |
| `_capture(record, cleanup, gate) -> _Result` :250; `_wait(record, cleanup) -> None` :264 | Cleanup owner is existing task; fallback driver is the waiting current task after setup failure. Both await producer quiescence. Self-join is rejected. | Check actual `_Cleanup.owner` / `fallback_driver` for close issuance. Never accept arbitrary record holders or spawn a separate status cleanup task. |
| `_clean(record, cleanup) -> None` :306 | May close routes before quiescence, then resumes existing lease, performs route/citation cleanup for scopes, and calls `finish` unconditionally in `finally`. | The early route-removal transaction must participate in claimed-work/cursor coordination. Commit source-backed terminal transition while the existing cleanup body still owns the lease; an unresolved/failed durable obligation cannot pass the unconditional successful completion path. |
| `finish(record, disposition) -> None` :169 | Calls real `lease.finish_body()`, signals quiescence, clears lease/plan/future/cleanup, stores private disposition. No returned proof. | Derive the one-shot completion permit only after actual successful finish with required source/cleanup proof. Keep the bounded cursor/completion gate until original completion transaction commits/exits or exact projection removal is acknowledged. `CLEANUP_FAILED` produces no completion permit. |
| `close(turn_id, reason) -> None` :192; `_direct(turn_id, reason) -> None` :208 | Live record uses owned cleanup; pre-decide close installs a closed record with no lease; terminal/no-current close runs invocation-local route/citation cleanup. | Pre-decide close must not mint an admission start. Invocation-local cleanup must not mutate a replacement record. Source-fenced removal and body admission are different permit variants. |

`_Cleanup.scopes` :80 is `dict[bool, SearchCloseReason]`; `_request` :227–233
uses `setdefault(wide, reason)`. This suffices for narrow/wide cleanup scope
coalescing but does **not** retain every terminal cause: `error` then `cancel`
share the false bucket. Accepted interruption-over-error precedence needs a
bounded actual-cause set or equivalent explicit cause capture in the existing
cleanup owner. A disposition string is insufficient.

`services/privacy/operation_lifetime.py:76` requires lease activity through the
tracker; :80/:86 suspend/resume own the task binding; :92 `finish_body() -> None`
is synchronous and idempotent and releases the actual body. Tracker affinity at
:368 and :531 requires the original loop/thread. Worker claim must use only the
bridge lock and immutable captured token, never `require_active()`.
`services/sessions/manager.py:30` admission has household, turn, context session
and one-turn flag but no admission timestamp: the new start issuance needs a
trusted clock capture retained unchanged through retry.

## Public observation is not mutation authority

`services/search/status_lifecycle.py:153` has its own lock, process epoch,
immutable observation and one active publication identity. Existing signatures:

- `begin(expected, *, household_id, operation_id) -> (publication, observation)` :164.
- `attach_committed_key(publication, expected, key) -> observation` :194.
- `publish_phase(publication, expected, *, key, phase) -> observation` :222.
- `reset(publication, expected, *, key) -> observation` :248.

Its revision increments for process publications; it is not the SQL revision.
It accepts the caller's operation UUID, knows nothing about `_Record`, UoW,
source IDs, committed transactions or cleanup completion, and cannot enforce
the repository event relation. A source search finds no production use of this
class outside its own module. Keep it as post-commit observation: rejected stale
publication must not undo a known committed private cursor or prompt a retry
with a fresh durable revision.

## Real producer / transaction boundaries

| Source path and current signature | Executable boundary / change needed |
| --- | --- |
| `services/search/workflow.py:802` `ControlledSearchWorkflow.decide(turn_id, context)` | `begin` :810 precedes `_decide`; first authority await is :827. Persist and acknowledge start plus `decision_entered` before this await. Many authority/intent/mode fallback returns converge on synchronous `finish(..., "NO_WEB")` :817; these require real Gate B decision evidence before a durable no-web terminal claim. |
| `workflow.py:915` `answer(turn_id, plan)`; `_answer(...)` :939 | Resumes at :928; authentic adapter authorization returns :946–955; orchestration enters :967. First-pass transition belongs after valid authorization and before actual search dispatch. Success currently calls `finish(..., "SUCCEEDED")` :933 without durable completion. |
| `services/search/mode_policy.py:125` `WebModePolicy.decide(preflight, context)`; `consent_budget.py:33` `reserve_one_call(*, context, input_token_ceiling, output_token_ceiling)` | Thread captured operation ownership through this real chain to `BudgetGuard.reserve`. After reservation acknowledgement mint the route bind token from the new cursor, before route persistence await :252. Context alone currently carries no status capability. |
| `services/budget/guard.py:94` `BudgetGuard.reserve(request) -> BudgetReservation` | `reserve_locked(db)` :115 inserts reservation :176, exact `budget.turn` binding :221, possible warning :228. Claim before first source mutation, bind status in this same callback/UoW. Outer :248–251 runs callback then commit. Both allowed and denied source rows are produced here; denial must remain deciding. Non-search reserve contract must remain usable. |
| `bootstrap/container.py:1715` `_SqlSearchRoutePersistence.persist_issued(route) -> None` | Owns actual route UoW, calls repository then commits :1718–1720. It is the route commit/exit acknowledgement owner, not the inner repository. |
| `services/search/route_authorization.py:1495` `SqlSearchRouteAuthorizations.persist_issued_in_uow(uow, route) -> None` | `persist(db)` :1505 does existing-route equality return :1517, budget check :1519, INSERT :1527, rowcount check. Claim and first bind/index mutation belong here. Existing identical-route return must verify required status linkage; it must not silently skip missing index detection. |
| `services/search/two_pass.py:155` `run(*, request, route, session_id)`; `_run_started_turn(...)` :183 | Search dispatch :191; exact result/turn/route/cap checks :192–199; validation loop starts :202. Persist and acknowledge `validation_entered` between checks and loop, using verified successful first-pass accounting. Accepted/rejected receipt calls are :261 and :283. Pass mandatory current-owner access/captured receipt permit through both branches. |
| `services/search/receipts.py:164` `ControlledSearchReceiptStore.record(draft) -> SearchReceipt` | One outer UoW :169, but route read :170, settlement callback :177, and insert callback :188 are separate awaits. Final canonical route + settlement verification, worker claim, first receipt INSERT and status bind must occur in one synchronous callback; pure earlier reads may remain. Commit :196 and exit precede acknowledgement/publication. |
| `receipts.py:465` `_insert_or_require_same_receipt(db, *, key, receipt, updated_at)` | Always attempts `INSERT OR IGNORE` :474 then verifies exact bytes. Accepted replay must be a separate verification-only path; missing source after legitimate deletion must not recreate it. First insertion needs exact ownership claim and affected-row proof. |

No listed producer signature currently carries a status permit or captured
durable revision. Store `SearchStatusStartPermit` / `SearchStatusMutationPermit`
as opaque frozen identity capabilities as accepted; body callers must not
construct or refresh them from public observation or newly selected SQL state.
Reserve/route/receipt retries retain the original captured inputs. Pure exact
replay cannot return authority for a new write or re-admit an old operation.

## Original-UoW commit and exit acknowledgement: concrete missing contract

`adapters/sqlcipher/unit_of_work.py`:

- `__enter__() -> UnitOfWork` :57 owns `BEGIN IMMEDIATE` :71.
- `commit() -> None` :127 sets `_finished=True` only after connection commit returns.
- `rollback() -> None` :131 sets `_finished=True` in `finally`, including rollback failure.
- `_terminate(primary)` :138 rolls back unfinished work, closes connection and preserves errors.
- `close() -> None` :162 retries terminal close; `__exit__(exc_type, exc, traceback) -> Literal[False]` :171 delegates termination.
- Public `active` :100 and `closed` :110 say neither committed nor proven rolled back.

`adapters/sqlcipher/async_unit_of_work.py`:

- `__aenter__() -> AsyncUnitOfWork` :302 binds current task and serial writer lock.
- `run_sync(operation: Callable[[UnitOfWorkProtocol], ResultT]) -> ResultT` :345 invokes callback on worker :351. Claim belongs at callback execution, not submission.
- `_terminal_call(operation) -> ResultT` :147 shields the original worker to terminal state; cancellation can conceal its successful returned candidate (:186–191) or a worker failure (:168–171). Candidate must already be stored in bounded bridge state before callback return.
- `commit() -> None` :390 awaits actual sync commit, delivers fixed signals, then can re-raise saved cancellation :402–403 even after commit.
- `rollback() -> None` :405 awaits sync rollback. `__aexit__(...) -> bool` :433 and `aclose() -> None` :410 retain task affinity and original close ownership.
- `_finish_exit(...)` :277 calls original sync exit; `_release_terminal_ownership()` :258 keeps ownership while connection remains open, then clears `_sync`, releases lock and task reference.
- `signal_after_commit(name)` :365 delivers registered no-argument `offer_nowait()` signals before exit; signal failures are counted/swallowed :371–388. This is neither per-permit result receipt nor proof of connection exit.

`services/transactions/protocols.py:13–39` exposes execute/run_sync,
commit/rollback and fixed signals, but no transaction identity/result/terminal
exit acknowledgement. Consequently a writer cannot prove rollback from a
`CancelledError`, `active=False`, `_finished`, or missing source; closed alone
also does not distinguish commit from rollback. Raw private-attribute probing
would lose evidence when async exit clears `_sync`.

Needed internal decision, not implemented here: select the narrow original-UoW
outcome handoff (for example bounded transaction-bound terminal evidence) that
records successful commit versus affirmative rollback completion separately
from connection exit, survives cancellation/result delivery, and is consumed
exactly once by the existing owner. Scope must include the actual sync/async
UoW implementations and their protocol if that solution changes their API.
Do not spawn a child task to call an already-entered async UoW: task-owner checks
at :202–208 reject it. Unknown outcome remains unresolved; only after original
connection exit may owned exact read-only verification confirm a matching
committed result. Absence still cannot establish rollback.

## Existing removal and restart owners

- `SearchRouteTurnLifecycle.close_turn(*, turn_id, reason)` in
  `route_authorization.py:553` owns one UoW, reads matching routes, invokes
  `release_and_delete_proven_unsent_search_routes_in_transaction` :974 at :566,
  enqueues existing revocation effects, commits :584. The synchronous helper
  selects/parses exact route keys, matches target, releases unsent budget/call,
  removes exact consume marker :1017 and route :1023. It has no source fence or
  status/index mutation. Add the compound closing+clear-route CAS or exact
  legacy index-only deletion here in the same release transaction.
- The same helper is reached by consent invalidation
  `invalidate_subject_purpose_in_uow(...)` :1710 and
  `SearchRouteConsentRevocationHandler.apply_in_uow(...)` :1801, and privacy
  `services/privacy/route_receipts.py:453` in its transaction committed :462.
  These are actual removal owners; wrapping handoff cleanup alone misses them.
- `_release_proven_unsent_search_route_budget_in_transaction(...)` :889
  currently updates provider call/reservation to cancelled/released but inserts
  no budget release ledger. Accepted authentic-accounting repair is still an
  independent real-writer obligation, not satisfied by a status fence.
- Profile removal uses distinct
  `destroy_profile_search_evidence_in_transaction(db, *, subject_id, now)`
  :1176, called from `adapters/sqlcipher/data_lifecycle.py:2873`. It checks the
  complete route/receipt target set, removes receipts/markers/routes :1234–1256.
  It does not yet revoke/drain status slots or remove current/index projections.
  Preserve watermark/accounting/audit and managed-backup obligations; do not
  conflate this branch with ordinary proven-unsent removal.
- `bootstrap/lifecycle.py:247` performs data-lifecycle recovery and restart
  budget drain; :257 cancels old sessions; `recover_before_ready()` :277 runs
  recovery then sets ready :294. Insert the accepted process-lease-held status
  recovery before readiness, after budget/session work. Its new owner nonce and
  exact persisted-row fence must not recreate an old `_Record`/lease. Gate B
  absence leaves pre-decision/other unproven terminal work pending and readiness
  withdrawn; valid receipt outcomes may be preserved using the accepted edges.

## Smallest coherent implementation and test boundary

1. Settle the internal transaction-outcome delivery shape and bounded slot
   ownership first. Implement `status_writes.py` with captured epoch/nonce,
   one start, one outstanding mutation/result, short lock, worker claim,
   revocation, known commit/rollback/unknown states and finish-completion fence.
   Couple to actual handoff methods above; include exact task checks, cause
   capture, successful finish proof and replacement gate. No SQL writer can
   infer a cursor from a callback return alone.
2. Add the accepted repository/source verifier, then real start/transition,
   reserve, route and receipt plumbing plus mandatory composition. Each source
   mutation and status CAS share the original callback/UoW; only original
   terminal outcome advances cursor. Implement exact verification-only replay.
3. Integrate ordinary/legacy/profile removal owners and process-lease startup
   variants as separate ownership forms. Do not advertise complete coverage
   while uninstrumented real writers remain. Gate B-dependent terminal edges
   stay fail-closed pending the separately approved source contract.

Focused new `tests/unit/search/test_status_writes.py` should establish opaque
identity, captured revision, wrong-task rejection, queued-then-revoked claim,
claim-before-close result transfer, bounded slot retirement, replay and one-shot
finish gates. Those unit tests cannot establish authentic producer integration.

Extend actual-owner tests in
`tests/integration/search/test_search_operation_handoff.py` (existing cross-task
answer :151, close/quiescence :169, fallback :210, cleanup failure :338,
replacement/boundedness :437, coalescing :670) and engine handoff coverage.
Exercise real scratch storage via `test_search_status_persistence.py`,
`test_search_route_persistence.py`, `test_search_receipts.py` and production
composition tests. Reuse storage test boundaries
`tests/integration/storage/test_transactions.py` and `test_async_transactions.py`
(existing cancelled-after-commit signal case :725 and preterminal close failure
case :1181) for terminal evidence under commit/rollback/exit failure.

Required integrated adversarial cases are: delayed queued source callback loses
to close before claim; claimed receipt commits then cancellation delays ack;
proven rollback permits only same-live-owner retry; unknown outcome blocks new
mutation/start/completion; old start after replacement or deletion cannot
allocate; actual finish gates replacement until completion commit/exit; terminal
receipt is preserved through close; ordinary legacy removal rolls back release,
route and index together; profile deletion revokes unclaimed and drains claimed
work; startup preserves exact terminal result or fails readiness without proof.
Tests must inspect authentic source/accounting rows as well as status CAS.

Remaining decisions are internal implementation choices (outcome receipt shape,
trusted-clock/epoch injection, owner/slot interface and finish sequencing), not
permission to alter the accepted event relation or choose Gate B policy. Source
inspection supports this mapping only; no runtime readiness or Task 3 completion
is asserted.
