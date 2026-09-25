# Next global worker/budget boundary: root design notes

SELECTED UPDATE: main fully read170-line privacy-global-worker-scope-design-input.md.
Choose explicit required scope= on internal transport/budget ports, not ContextVar.
Boundary preflight uses existing tracker._require_not_joining_any before any process
wrapper, so an original producing caller is rejected even when native is OPEN.
Batch scope capture defers closed/health failure to transport/budget, preserving
independent audit/component progress. One real-loop absolute deadline per attempt;
all-open SQL and retained children keep that exact scope. Production durations and
native/reopen semantics unchanged. Worker cache stores full observation/receipt,
checks cache identity + current scope before credit, avoiding duplicate concurrent
credit for the same attempt. This is selected internal design, not implementation;
write the next formal spec/plan only after current prerequisite acceptance.

2026-09-21. DESIGN INPUT, NOT implemented/accepted. The current closed-operation
observation task is a prerequisite. Full Phase1/global reconciliation remains open.
Main read scope contract, all-open budget design and147-line producer coverage audit.

## Established source and diagnostic facts

- Actual worker calls reconcile_open_once(job,key) and reconcile_all_open_once(gen,key).
  Existing PrivacyBudgetReconciliationAdapter has neither; real-worker probe fails
  budget while unrelated transport/audit complete (privacy-global-budget-trace.md).
- Actual global worker reopens/recloses during a gated effect yet credits success;
  two root native probes are recorded in privacy-global-worker-scope-diagnostic.md.
- C11 requires independently started component/transport/budget/audit effects.
  Healthy operation drain can permit budget despite failed robot acknowledgement;
  full transport completion separately requires retained manager/coordinator owners.
- Coverage audit finds one composed reservation Guard/gateway/repository/factory,
  covered by the exact shared tracker in native-enabled ProductionContainer.
  Terminal-only revocation/expiry writers serialize in the same UoW. This is not
  a claim about every SQL writer, commissioning CLI or all process network traffic.
- Native-unbound installed mode cannot mint proof; do not enable it in this patch.

## Candidate explicit internal boundary

One composition-owned boundary binds exact authority/tracker/sessions/Guard/shared
UoW/existing ExpiredBudgetReconciler. Construct after manager exists (the current
privacy runtime is built before coordinator/manager). Validate actual object
relationships, not covers_database=True, path names or job household claims.
No new periodic reconciler/accounting owner/public BudgetPort method.

Each worker effect attempt needs ONE exact immutable observation and ONE finite
absolute existing effect deadline; all consumers must keep that scope across
awaits and retries. Old durable jobs bind effect receipt identity to original job
ID/generation while scanning under the CURRENT closed observation; epochs cannot
be numerically ordered. Global calls bind to exact current registered sweep scope.

Historical alternative considered: worker receives the concrete boundary and
enters its synchronous per-attempt context before child-effect Task creation.
An instance-owned ContextVar carries a private scope object inherited by those
children; adapters validate exact boundary/job/key/generation identity. Context
tokens reset in finally; children retain their own scope on timeout. This preserves
existing worker method signatures without a mutable shared latest-scope slot or
unbounded registry. Alternative is an explicit private scope keyword on internal
transport/budget ports, with all call sites/fixtures migrated. Need choose simplicity
and exact ownership, not hide material dependencies in ambient context.

Original-caller self-join must be checked before worker.process creates its owned
wrapper and before global effect Tasks. Checking only the adapter child would
hide an enclosing producing caller. Existing manager cancellation remains shielded
and owned; budget wait cancellation only abandons the waiter, never the producer.

Do not let a producer-health/transport failure prevent independent audit/component
startup. In particular, old job + currently open authority must leave transport/
budget pending while audit/component effects may still run; a boundary constructor
that raises outside the batch would incorrectly serialize/suppress those effects.
Capture immutable scope first; exact closed/current/health checks belong to each
reconciliation consumer. Invalid original-caller self-join is a request failure,
not a successful alternative scope. Global native-open entry remains denied.

## Budget side

Both null-turn and turn-bound global privacy activations need reservation-driven
all-open coverage of the composed DB. Reuse actual existing Guard locked release/
settlement and ExpiredBudgetReconciler. Validate every selected row's exact bounded
canonical budget.turn mapping; missing/corrupt mapping rolls back selected batch,
then uses existing quarantine/freeze. No join/parse filter hides an open row.
No independent household provenance is claimed: schema lacks authenticated binding.

Boundary awaits ClosedOperationDrain and mints a private DB-bound proof containing
exact operation proof, observation and factory/Guard/reconciler identities. On loop,
validate issuer, native scope, healthy-empty tracker and deadline. Inside actual
BEGIN IMMEDIATE SQL callback before EVERY SELECT, check only exact native scope
(tracker APIs are loop-affine). Same factory serializes fresh generation reserves.
If reopen occurs after this check, fresh writes wait behind the old transaction;
postcommit mismatch denies completion, though safe historical batches may persist.
Reopen before acquisition/selection fails before any live fresh rows are selected.

Finite keyset batches start with count N and maximum open ID, never offset. Final
checked transaction must find no open rows without high-water/cursor filtering.
Repeat scans are idempotent on terminal state. Preserve expiry/restart selectors,
ledger rules, authenticated usage, conservatism and quarantine semantics.

## Transport side

Invoke/join only existing sessions.cancel(active.turn_id,"privacy") when active.
Then await same operation proof and synchronously require current closed state,
no active/blocked coordinator, no unfinished manager finish/cancel/context-finalizer
owners and no unfinished coordinator background/tracked/reconciliation owners.
No-active alone is insufficient: old timed-out Reachy attempts can outlive release.
Use exact retained Future identity/base terminal inspection, no process discovery,
second canceller, native sealing, owner recovery or deadline extension. Pending
owners remain a retryable effect failure; never report robot safety from emptiness.

## Worker completion and remaining decisions

Global completion rechecks exact observation immediately before increment/receipt.
Use the complete recorded scope for comparisons; do not infer current closure from
generation alone. Native tests show the final generation is created only already
exhausted/closed, and repeated terminal close keeps that word unchanged; there is
no demonstrated same-generation closed-word transition at exhaustion. Native scope
checks are revocable observations, not a lock.
Job markers remain historical effects owned/fenced by repository. No database
transaction or lease is replaced by an in-memory receipt/cache.

Need concrete API choice for scope plumbing, cancellation-attempt lifetime and
receipt revalidation; actual worker tests for independent effect progress, old
job/current closure, exact reopen/reclose, malformed raw state, retained
physical owners, late SQL worker commit, marker retry and unchanged normal deadlines.
