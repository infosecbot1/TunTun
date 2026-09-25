# Reservation-driven privacy budget design input

2026-09-21; design only. Read requested notes and sources. Only this report written.
`core/` means `apps/core/src/tuntun_core/`. No implementation, tests, Git writes,
network/dependencies/providers/listeners/hardware/credentials/installed DB use.
Existing dirty source/search/PTT unchanged.

## Minimal owner and API

Reuse the existing `core/services/budget/reconciler.py:ExpiredBudgetReconciler`
instance and its SQL batch machinery; `BudgetGuard` remains the accounting owner.
Do not instantiate another periodic reconciler or alter public `BudgetPort`.
Add this internal service entrypoint (names of proof/result are proposed):
```python
async def reconcile_all_open(
    self, *, quiescence: ClosedGlobalQuiescenceProof, deadline: float,
) -> BudgetAllOpenCompletion: ...
```
The injected existing global boundary supplies the opaque, issuer-validated proof;
budget cannot manufacture one from a generation, UUID, boolean or empty scan.
Proof identifies exact authority object, epoch/generation/raw word, producer-drain
completion and covered database/UoW ownership. It must cover every producer able
to reserve or mutate transport evidence in that DB, including late SQL commits.
Result contains proof identity/observation, selected/released/settled counts and
`remaining_open=0`, only after committed work/final empty scan; not a new ledger.

Keep worker adapter signatures in `core/services/budget/privacy_reconciliation.py`:
`reconcile_open_once(job, *, idempotency_key)` and
`reconcile_all_open_once(*, authority_generation, idempotency_key)`.
Inject the shared boundary and existing reconciler into that adapter. Its methods
obtain/await the real shared drain result internally, then call the service above.
Transport and budget may be scheduled concurrently only if both await the same
boundary; a transport receipt alone is insufficient. No synthetic job/claim.
Reject wrong exact job type/key before drain or SQL; validate global generation/key
against the current registered sweep scope. Do not parse an arbitrary key as proof.

## Reservation discovery, mapping and household provenance

`guard.py:176,213` atomically writes reservation plus canonical `budget.turn.<id>`.
`guard.py:750` instead discovers mappings by JSON turn ID; do not use that selector
for all-open work. `reconciler.py:42` already scans reservation rows but only expired
or restart-cutoff rows. Add an explicit all-open selector with neither time filter:
`WHERE state IN ('reserved','sent') ORDER BY id LIMIT ?` (keyset continuation below).

For EACH selected reservation, load the exact mapping key in the same transaction.
Parse `BudgetTurnBindingV1` with canonical JSON and 1024-byte limit, as guard does;
validate canonical UUIDs and mapping request/attempt against the selected row.
Avoid `json_extract` before bounded parsing. Missing, malformed, mismatched or
out-of-covered-scope mappings fail the batch; never omit the reservation via join,
turn filter or successful-parse filter. Never reconstruct a binding from the job.
A mapping for another turn within the covered DB is included, not out of scope.
Terminal rows are not recharged; this is an open-reservation sweep, not a separate
integrity audit of every historical terminal row or orphan mapping.

`adapters/sqlcipher/foundation_0001.py:345,504,642` has no household/turn columns
on reservations, calls or ledger. `evidence.py:29` signed pricing binds request,
attempt and usage/quote, NOT household/turn. Canonical mapping is not independently
authenticated household provenance. `provider_response_receipts` has household and
turn but exists only for some completed responses; route envelopes cannot cover
never-authorized reservations. Neither can be the universal all-open selector.
Minimal safe scope is the ENTIRE DB covered by the same global producer boundary;
do not describe this as independently verified household accounting or infer DB
ownership from the activation. If the composed boundary covers only one household
in a shared DB, stop: existing columns cannot safely exclude foreign open rows.
An explicit trusted composition invariant covering the whole DB is required.
If stronger tamper-resistant per-reservation household provenance is required,
that needs a narrowly designed persisted/authenticated binding migration; do not
silently claim the current mapping proves it or expand this patch into that work.

For a known mapping violation, roll back the whole selected batch, leave its rows
open, and invoke Guard's existing quarantine/freeze path with that reservation's
month after rollback; return failure, not an empty completion. Use a specific
stable reason code. Ordinary transport-shape errors retain their existing failure
semantics; do not accidentally label every exception authenticated-usage failure.

## Accounting order and finite iteration

Factor only the existing row-dispatch mechanics so expiry/restart/all-open share
the same behavior. Guard `_release_unsent_locked` and `_settle_locked` remain the
only release/settlement mutations. Existing expiry/restart scopes stay unchanged.

1. Validate issuer/proof/DB scope on its owning loop, finite deadline, bounded batch size.
2. Enter SAME factory UoW; inside SQL callback, compare native observation to proof's
   closed epoch/generation/raw word BEFORE SELECT; never invoke loop-affine tracker there.
3. Initial transaction records open count N and maximum open ID. Process bounded
   ordered pages using `id > cursor AND id <= high_water`; never OFFSET. N gives
   a finite attempt budget of at most ceil(N/batch_size)+1 page calls, plus final
   absence check. Under the proof no new rows enter; concurrent settlements reduce
   work. A deadline/cancellation/progress violation fails instead of looping forever.
4. Validate selected mappings, then apply existing transport evidence classification.
   Reserved/not_claimed/no call or exact claim_begun/started/no usage releases with
   no ledger row. Sent started marked_sent/network_invocation_starting becomes
   ambiguous and is conservatively charged by Guard. Successful usage must pass
   its existing authenticated receipt/pricing checks. Preserve unknown-overage,
   estimate-overrun/hard-cap freeze and atomic terminal transition + ledger insert.
5. Revalidate observation before commit; await actual commit and revalidate afterward.
   `BudgetEvidenceQuarantined`/overflow keeps the existing rollback-then-freeze path.
   No result escapes on quarantine, cancellation, commit error or stale observation.
6. In a final UoW, repeat proof check and query ALL open reservations, without cursor
   or high-water filters. Any remainder fails/defer; do not certify a partial prefix.
   Complete that transaction, recheck observation, then construct completion.
   N=0 still requires this real checked SQL path. Earlier batches may have committed.

SQL serialization handles concurrent expiry/turn settlement: fresh selection sees
terminal rows excluded; selected rows cannot be changed by another writer inside
the transaction. Unique `cost_ledger.reservation_id` and exact terminal guards are
preserved. A retry starts a new scan; it does not replay `settle` on terminal rows.
Do not insert zero-charge receipts for releases or translate failures into success.

## Authority changes: bounded checks, not new reopen authority

`UnitOfWork.__enter__` uses BEGIN IMMEDIATE. `AsyncUnitOfWorkFactory` has one worker
and transaction lock; `run_sync` and `commit` wait for actual worker termination even
under cancellation. `container.py:1248,2449` gives Guard and expiry reconciler the
same `sqlcipher_uow_factory`. Require that identity in proposed composition/tests;
the injected privacy adapter is currently not concretely bound at this seam.

Concrete safe interleaving: proof drains old work; batch enters locked transaction,
checks exact closed observation, selects old rows; authority reopens; new reserve
waits on the UoW writer lock; old rows commit; post-commit check rejects completion.
Earlier settlement is historical partial progress, not an atomic rollback promise.
If reopening/new reserve commits before this batch acquires its transaction, the
inside-transaction observation check fails before SELECT. Old native permits stay
invalid after close/reopen; the supplied drain proof must already have joined old
producers. No live fresh-generation settlement counterexample was found under
these assumptions. Every later page must use the same exact proof, never refresh it
silently. A reopen/reclose is also a changed observation, not renewed validity.

A check only OUTSIDE the transaction is unsafe: check closed; await UoW lock;
reopen and fresh reservation commits; select all open and settle live work. Likewise
checking only once before a multi-batch loop admits fresh rows between batches.
An optional lease blocking reopen through commit/marking gives longer continuous
closure but changes authority semantics; NOT required/proposed for this API.
Completion is scoped to the last checked observation; a later reopening invalidates
its use as current global-safety evidence. Runtime must revalidate before accepting
global success. A historical job effect mark does not authorize future admission.

## Replay scope, old jobs and null turn

Null-turn activation MUST run all-open under current proof and return its JOB-keyed
receipt. For non-null activation, prefer the same all-open scope when it represents
global native closure; if preserving a per-turn path, its receipt can claim only
that turn and cannot substitute for required global reconciliation.
For an old job retry, bind returned receipt to original job ID/generation/effect key,
but bind actual scan completion to the CURRENT closed proof. Original generation
is not a current authority check. Generations from different epochs are not ordered;
the durable job row lacks epoch, so do not require numeric equality or invent lineage.
An old job while authority is open stays pending. Global calls must match the exact
current registered sweep observation and identity; do not reuse old-proof success.
Return stable downstream operation ID derived from job/global scope and effect key
only AFTER successful work; it is not a durable accounting receipt.
After commit-before-mark failure, new claimant rescans terminal state and returns
the same operation ID. Existing job repository retains sole lease/fence/mark owner.

## Concrete verification inputs (not run)

- Extend `tests/integration/budget/test_expiry_reconciliation.py` using existing
  `production_provider_gateway_case`: unexpired multiple turns, both unsent shapes,
  both started-sent shapes, authenticated success, overage/quarantine; batch size 1,
  >2 batches, repeat sweep, and zero rows. Assert exact charges/one settled ledger,
  no release ledger, preserved canonical mappings; expiry/restart regressions pass.
- Add malformed/missing/request-attempt mismatch/foreign-scope mapping cases and
  valid other-turn coverage; verify rollback/freeze/no success and whole-DB coverage.
- Combine real Guard/adapter/worker/job repository with migrated temporary SQLCipher
  from `tests/unit/privacy/sqlcipher_support.py` or `tests/fixtures/provider_routes.py`;
  reuse marker-failure/reclaim tests in `integration/privacy/test_post_response_audit_replay.py`
  for budget. Test null turn, older job/current closure, new epoch, stale lease marks.
- Reuse commit gate in `integration/budget/test_provider_operation_budget_drain.py`:
  late reservation producer must join before proof/scan; cancel during actual commit;
  reopen before lock, inside callback, during commit and between pages; no stale
  completion, no live fresh-generation settlement, retry charges at most once.
  Use synthetic native authority fixture from `test_native_privacy_routes.py` only.
- Test wrong shared factory/database/proof issuer, deadline, invalid batch bounds,
  final unexpected open row, concurrent periodic settlement and post-commit marker
  failure. Major unresolved prerequisite: prove composed boundary's whole-DB producer
  coverage; independently authenticated household attribution is not established.

All reads terminal; no child agents/process handles remain; no tests/diagnostics ran.
Exploratory absent paths: one command exit 1; grouped reads exit 0 with rg/glob
diagnostics. Corrected source reads and report verification succeeded.
