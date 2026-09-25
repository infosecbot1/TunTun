# Actual source writers: concrete internal interface decision

2026-09-23. SOURCE-ONLY, unexecuted proposal, not implementation acceptance.
Accepted blueprint §§4/6/10 and bridge §§2–5 govern; old outcome/accounting gaps are superseded.

## 1. Recommendation and exact boundaries

Use required `handoff: _OperationHandoff, record: _Record` keywords on the async chain.
These are actual objects, not a context DTO. Services run inline in the same task
and call actual bind/ack; never retain owners on shared services or in callbacks.
Authority is exact current-record/task checks plus identity permit, not annotation.

Reject a per-record bound service: it adds another retained owner/lifetime.
Use postponed annotations and `TYPE_CHECKING` owner imports in producers;
status_writes imports neither. Avoid runtime budget→handoff→workflow cycles.
Local synchronous repository Protocols describe binds/verifiers, never issuers.

Composition creates the actual handoff's one bridge. Repository construction is
`SqlSearchStatusRepository(budget_evidence=evidence, clock=clock,
status=bridge._worker_facet())`. Supply that same facet/repository pair to
`SearchBudgetService`, `_SqlSearchRoutePersistence`, and
`ControlledSearchReceiptStore` as required `status`/`status_repository` keywords.
No defaults/nullable dependencies. Generic guard and route read/consume constructors
stay unchanged. The pair is trusted wiring, not a caller authority DTO.

Proposed required async signatures (ellipsis means existing typed parameters):

```python
WebModePolicy.decide(preflight, context, *, handoff: _OperationHandoff,
                     record: _Record) -> WebModeDecision
SearchBudgetService.reserve_one_call(*, context, input_token_ceiling,
    output_token_ceiling, handoff: _OperationHandoff,
    record: _Record) -> BudgetReservation
BudgetGuard.reserve(request: BudgetReservationRequest) -> BudgetReservation
BudgetGuard._reserve_search(prepared: _PreparedReservation, *,
    handoff: _OperationHandoff, record: _Record,
    ownership: SearchStatusMutationPermit, status: _WorkerFacet,
    status_repository: _ReservationStatusWriter) -> BudgetReservation
_SqlSearchRoutePersistence.persist_issued(route, *, handoff: _OperationHandoff,
    record: _Record, ownership: SearchStatusMutationPermit) -> None
SqlSearchRouteAuthorizations.persist_issued_in_uow(uow, route, *,
    key: SearchOperationKey, expected_revision: int,
    ownership: SearchStatusMutationPermit, status: _WorkerFacet,
    status_repository: _RouteStatusWriter) -> None
TwoPassSearchOrchestrator.run(..., *, handoff: _OperationHandoff, record: _Record,
    first_pass_key: SearchOperationKey, first_pass_revision: int) -> TwoPassSearchOutcome
ControlledSearchReceiptStore.record(draft: SearchReceiptDraft, *,
    handoff: _OperationHandoff, record: _Record,
    ownership: SearchStatusMutationPermit) -> SearchReceipt
```

`run` already has keyword-only arguments: append the two keywords, not a second
literal `*`. Propagate them through `_run_started_turn`, `_limitation_outcome`,
policy `_persist_route`, workflow `_decide`/`_answer` and their ports. The route
and receipt call sites issue permits immediately before the writer await.
SearchBudgetService does so after synchronous reservation preparation below.
All downstream captured key/revision arguments come from that immutable permit
(`ownership._key`, `ownership._expected_revision`), never SQL/public observation.
Validate exact event/source shape before opening a UoW; the worker claim and
repository still independently enforce the captured values.

## 2. Reservation ID birth and shared financial kernel

Keep non-search reserve behavior/UUID/time. Reject web_search before preparation;
production search uses mandatory `_reserve_search`. BudgetReservePort describes
preparation/search/release; SearchBudgetService is its sole async search adapter.

Extract current guard logic into these genuine shared production kernels:

```python
BudgetGuard._prepare_reservation(request: BudgetReservationRequest, *,
    reservation_id: UUID) -> _PreparedReservation
BudgetGuard._reserve_prepared_in_uow(db: UnitOfWorkProtocol, *,
    prepared: _PreparedReservation) -> BudgetReservation
```

`_PreparedReservation` is immutable input, not authority/result: exact reservation
UUID, canonical request, created_at/expiry and captured quote/signed pricing fields
as bytes/primitives. No mutable handle/owner/callback/UoW; revalidate in kernel.
Preparation preserves month/category, quote failure, expiry and signing semantics.
Kernel preserves review/freeze/monthly commitments/warnings, reservation/turn/warning
INSERTs and rowcounts. Non-search uses these same genuine production kernels.

```python
# SearchBudgetService.reserve_one_call, still on actual deciding task:
request = build_existing_one_call_request(context, ceilings)
reservation_id = uuid4()                 # once, before token or relevant await
prepared = budget._prepare_reservation(request, reservation_id=reservation_id)
permit = handoff.status_mutation(record, event='bind_reservation',
    sources=_SourceIds(reservation_id=reservation_id))
return await budget._reserve_search(prepared, handoff=handoff, record=record,
    ownership=permit, status=self._status, status_repository=self._repository)

# _reserve_search's lexical synchronous callback captures only these values:
def write_reservation(db):
    status.claim(permit, db)               # before ANY source mutation
    result = guard._reserve_prepared_in_uow(db, prepared=prepared)
    repository.bind_reservation_in_uow(db, key=key, expected_revision=revision,
        ownership=permit, reservation_id=prepared.reservation_id,
        recorded_at=prepared.created_at)   # require_claim; CAS; _record_candidate
    return result                         # existing permitted contract result
```

Guard owns §3's shell. Allowed and denied rows/turn bindings go through the bind:
verify created_at/household/turn; allowed→reserved, denied→deciding; increment once
and record candidate before return. CAS failure rolls back source/binding/warning.
Return denial after ack; stop before route construction or allowed-reservation
release. Existing closed denial handling grants no no_web audit proof; Gate B held.

Retry retains the exact `prepared`, permit, request/attempt/reservation IDs,
created_at and expiry in the original invocation. Do not call preparation or
reserve_one_call again as a retry. Fresh transaction reads still recheck live
budget constraints; no new request, quote or time replaces captured input.
Only affirmative rollback plus `handoff.status_retry(record, permit)` permits
unchanged retry. Cancellation propagates; invalid/revoked owner or changed cursor
fails. Known commit never prepares, signs pricing, allocates IDs or writes again.

## 3. Original transaction shell and immutable replay

Use this sequence inside each existing async transaction owner; it is repeated
lexical control flow, not a new execute(callback) broker:

```python
original = existing_uow_factory()
primary = None
try:
    async with original:
        handoff.status_bind_transaction(record, permit, original)
        value = await original.run_sync(the_local_source_callback)
        await original.commit()
except BaseException as error:
    primary = error
finally:
    # async-with exit already ran, including on cancelled commit/result delivery.
    ack = handoff.status_acknowledge(record, permit)
    # Preserve primary if ack itself fails; retain unresolved ownership.
if primary is not None:
    raise primary
if ack != 'committed':
    raise existing_closed_failure
return value
```

The comments denote required exception-preserving handling, not executable
unconditional exception replacement. If entry failed, no worker can have run;
unclaimed is not rollback. A bound but unclaimed UoW must still exit. Incomplete
exit uses only the existing original-task close recovery; unresolved blocks
new mutation/completion. The real outcome accessor plus stored repository
candidate supplies the committed cursor even when `value` was never delivered.
No owner reference, _Candidate, UoW or coroutine crosses the callback boundary.
Publish only after committed ack; publication failure cannot refresh the token.

Add narrow read-only repository verifiers, not worker-facet methods:

```python
verify_bound_reservation_in_uow(db, *, key, resulting_revision,
    reservation_id, recorded_at) -> None
verify_bound_route_in_uow(db, *, key, resulting_revision,
    route_authorization_id, budget_reservation_id, issued_at) -> None
verify_bound_receipt_in_uow(db, *, key, resulting_revision,
    route_authorization_id, receipt_id, decision_code, occurred_at) -> None
```

Require complete coverage, authentic source/current/index agreement, captured key,
tuple and resulting revision (captured+1 for latest ack). Never write/claim/record
candidate/repair links. Later mutations retire this bounded ack; no replay archive.

Known-commit delivery recovery/replay is selected only from the real original
acknowledgment in the actual task; idempotent `status_acknowledge(record, permit)`
checks the retained most-recent attempt. Do not accept a caller `committed=True`.
In a separate read-only UoW, reopen the exact canonical source and run the
verifier; exit before delivering its ordinary contract result. Do not rebind
the committed permit to that read UoW or call the first-write callback. Missing,
different or removed source/index fails with no INSERT, phase change or repair.
Cancellation is still re-raised; a caller losing receipt delivery does not need
a receipt return for the already-stored cursor to transfer to cleanup. Unknown
outcome remains fenced; these reads are not a new unknown-resolution API.

Known-committed START replay separately needs genuine read-only owner/repository
seams: `_OperationHandoff._status_committed_start(record, permit)` returns the
retained original admission tuple + committed key only after exact current owner,
start-token and committed-start checks; repository `verify_started_in_uow(db, *,
key, household_id, operation_id, turn_id, context_session_id, admitted_at)` checks
that exact current operation; use retained original session, not terminal-null session,
as admission proof. Recheck owner after read exit. Never rebind/claim committed start.
These seams are proposed work, not present behavior: initial mutation tests cover
rollback retry only. Add committed-start replay/retired-or-replaced rejection tests.

## 4. Route persistence, validation evidence and receipt insertion

After reservation ack, mode policy builds the route once with its existing ID
factory. Issue bind_route with route/reservation IDs; await persistence with owner
pair/permit. Adapter owns §3; inner repository receives worker-safe values only.
Extract synchronous source helpers:

```python
_require_issued_route_source_in_uow(db, route_id: UUID) -> SearchRouteAuthorization
_insert_issued_route_source_in_uow(db, route: SearchRouteAuthorization) -> None
```

The latter preserves canonical bytes, exact budget matching and rowcount=1 from
the present callback. In the first-write callback: `status.claim(permit, db)`;
check source absence; call the insertion kernel; call bind_route with captured
key/revision/permit/route/reservation/issued_at. Bind uses `require_claim`,
verifies sources, inserts index, CASes current and records its candidate.

Existing equal source is NOT first-write success. The old early equality branch
must run exact source + status-link verification; a missing index is integrity
failure, never an index backfill. Even intact equality in a fresh attempt is a
conflict because that attempt has no acknowledged insertion. Only the separate
known-commit path in §3 may return verification-only success. Different canonical
source conflicts. A committed route with lost callback/commit delivery cannot
fall into the current generic persistence-failure budget release path: reconcile
the original ack first; release only through the existing authorized proven-unsent
cleanup when that action is justified, never from exception type alone.

`SearchFirstPassResult` (`packages/contracts/src/tuntun_contracts/search.py:188`) has no call or
ledger IDs; `BudgetGuard.require_accounting_context` is sent/pre-settlement proof.
Neither supplies validation evidence. Add required `first_pass_key` and
`first_pass_revision` keywords to orchestrator `run`/`_run_started_turn`: workflow
captures them from its acknowledged first_pass_entered permit (`_key`,
`_expected_revision + 1`) before dispatch. Keep this owner/record/key/revision
unchanged across search and evidence-preflight awaits; never select latest SQL.
Inject existing UoW factory, budget evidence, clock and status repository into
TwoPassSearchOrchestrator and its actual factory; no new generic owner service.

After existing result/turn/route/cap checks and before the validation loop, use
one read-only UoW to reopen/compare the canonical route and call existing
`verify_search_accounting_in_uow(db, reservation_id=route.budget_reservation_id,
household_id=route.household_id, turn_id=route.turn_id, route=route,
budget_evidence=evidence, now=clock_now)`. Require settled, transport finished,
call succeeded, non-null provider_call_id/cost_ledger_id/settled_at and no receipt.
Return only `(provider_call_id, cost_ledger_id)` through run_sync; rollback/exit
the read UoW. The local private preflight signature is
`_validation_sources(route) -> _SourceIds` (async); it constructs exactly the
reservation/route/call/ledger tuple, with receipt/audit absent. It grants no permit.
After exit `handoff.check(record)` and issue `validation_entered` with this tuple;
require permit key/revision equal the captured first-pass values before binding.
Original-UoW shell §3 executes repository transition to validating/v=true: claim,
reopen same route/accounting, compare ALL tuple IDs, CAS and record candidate.
Only commit+exit+ack authorizes entering validation. Drift/close/conflict fails;
rollback retry retains tuple/key/revision/token and revalidates, never refreshes.

Keep `validation_sources` locally after that ack and forward it as a required
keyword to `_limitation_outcome` (both no-source and rejected-citation paths).
Both receipt branches build the draft once, derive UUID5 with the existing name
`tuntun.search-receipt.v1`, and issue bind_receipt with
`replace(validation_sources, receipt_id=receipt_id)`. Mandatory call/ledger IDs
thus exactly retain the acknowledged validating tuple; the bridge checks that
equality against its cursor. No public issuer/cursor DTO or new owner is needed.
Pass owner pair/permit to record; retain draft/IDs through same-permit retry.

Refactor the existing receipt builder into a private reusable `_ReceiptSource`
constructed with the existing signing root/key, evidence and trusted clock.
Its synchronous `_build_verified_in_uow(db, *, draft, now) -> SearchReceipt`
reopens the canonical route with the synchronous helper, compares the draft,
checks controlled result shape, reopens real successful settlement, checks time
and invokes the unchanged commitment builder. Bind reopens accounting and requires
its call/ledger IDs equal permit._sources, not just the receipt's ledger tuple.
`_insert_receipt_source_in_uow` inserts canonical bytes, requires rowcount=1; split the
current INSERT OR IGNORE helper into first-insert and read-only exact equality.

```python
def write_receipt(db):
    status.claim(permit, db)  # queued stale/closed work fails before source writes
    receipt = source._build_verified_in_uow(db, draft=draft, now=captured_now)
    require(receipt.receipt_id == captured_receipt_id)
    _insert_receipt_source_in_uow(db, receipt=receipt,
        updated_at=receipt.occurred_at)
    repository.bind_receipt_in_uow(db, key=key, expected_revision=revision,
        ownership=permit, route_authorization_id=route_id,
        receipt_id=receipt.receipt_id, decision_code=receipt.decision_code,
        occurred_at=receipt.occurred_at)  # require_claim, verify, CAS, candidate
    return receipt
```

Final route/settlement verification, insertion and bind share ONE sync callback.
Capture now once before storage await; retain during rollback retry. §3 replay
rebuilds/compares signed bytes from same draft/settlement. Close before claim
rejects; after claim, original commit+exit+ack transfers answered/rejected to the
existing closer even if cancellation hides the SearchReceipt return.

## 5. Honest predecessor fixture and concrete file/test map

`test_search_status_persistence.py:118` creates migration0022 storage. Replace
reserve :282, route persistence :345 and receipt record :444 with scratch UoWs
calling shared kernels. Keep actual route consume, mark_sent, provider-call
finish/attestation and guard.settle :435. Assert predecessor revision, then close,
migrate and install as today. Seed no status table/sequence or pretend permit.

Use real guard preparation/reserve kernel, route insertion kernel and the same
_ReceiptSource verified builder/insert helper. Pricing/HMAC/usage/settlement and
canonical contracts come from production logic, not copies/fakes/legacy flags.
Composition exposes mandatory wrappers only; enumerate kernel callers, allowing
only wrappers and this predecessor fixture. Private names are no Python sandbox.

Exact production changes are confined to guard.py (shared preparation/kernel and
mandatory search entry), consent_budget.py (ID/permit and required dependencies),
mode_policy.py (owner forwarding, route token and denial handling),
route_authorization.py (sync kernel and mandatory captured bind), receipts.py
(source builder, one callback, mandatory record), container.py (same facet/repo
wiring and route original-UoW owner), two_pass.py/workflow.py (actual owner
forwarding/receipt token), and search_status_repository.py (bind continuations
and exact verifiers). Handoff's proposed committed-start seam is read-only.

Required caller migration: `consent_budget.py:46` uses `_reserve_search`;
`services/providers/attempts.py:655` keeps ordinary reserve categories and rejects web_search.
Real web-search setup callers in `tests/integration/search/` include
`test_search_receipts.py:121`, `test_search_provider_execution.py:54`,
`test_search_revocation_accounting.py:54/:186`,
`test_search_accounting_verification.py:165`, and the drain wrapper in
`test_search_operation_budget_drain.py:68`; migrate to actual-owner fixtures.
Migrate `tests/unit/budget/test_boundaries.py:339/:390`, retaining review/pricing assertions;
service/route/receipt doubles adopt mandatory signatures. In `tests/integration/data_lifecycle/`,
update search setup in `test_profile_search_transaction.py:66`,
`test_profile_search_integrity.py:590`, `test_delete_backup_no_resurrection.py:382`
and `test_export_delete.py:7916`. Only the named migration0022 status fixture uses
the predecessor kernel recipe; post-install fixtures use actual-owner wrappers.

Focused proposed TDD paths; none prepared/run by this report:

- `tests/integration/search/test_search_budget.py`: real allowed + every denied
  reservation; fail bind/CAS and assert reservation/turn/warning/status rollback;
  retry same ID/time/quote/token; ordinary non-search behavior and search bypass
  rejection. Denied binds remain deciding and produce no route/call.
- `tests/integration/search/test_search_route_persistence.py`: queue callback,
  close before claim, assert no source/index; fail CAS and assert atomic rollback;
  existing equal source with absent index rejects without repair; committed replay
  preserves bytes/revision; removed source never reappears.
- `tests/integration/search/test_search_receipts.py`: genuine signed settlement;
  stale-before-claim gives no receipt; claimed-before-close commits exactly one
  receipt and terminal/index CAS. Cancel after callback/commit, verify original
  exit and transferred cursor despite missing return. Proven rollback allows only
  unchanged same-owner retry; unknown/incomplete exit blocks further writes.
- `tests/integration/search/test_two_pass_search.py` and
  `tests/integration/search/test_search_operation_handoff.py`: real same-task
  owner forwarded in both receipt branches; cross-task record holder rejected;
  unsettled/missing/swapped call/ledger preflight or mutation-time drift rejects;
  preflight close/revision drift cannot refresh ownership; both receipt branches
  retain acknowledged call/ledger IDs; validation precedes loop; close keeps receipt.
- `tests/integration/search/test_search_status_persistence.py`: adapt genuine
  predecessor fixture as above; additionally use post-install real wrappers for
  new operations, atomic source failures and immutable replay/no resurrection.
- `tests/integration/reachy/test_production_composition.py`: required same
  facet/repository/actual handoff composition; no optional status path and no
  production direct kernel caller. Add named corruption cases with missing index.

Current source anchors: guard.py:233–405; consent_budget.py:10–65; mode_policy.py:125–266;
route_authorization.py:1495–1556; container.py:1703–1720; receipts.py:100–151, :740–866, :972–1014;
two_pass.py:155–294; workflow.py:802–827, :915–976 (superseding old source-map line numbers).
