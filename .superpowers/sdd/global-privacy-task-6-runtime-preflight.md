# Global Privacy Task 6 — root runtime witness notes

2026-09-21. Source-inspected implementation input, not Task6 authorization or
acceptance. Consume accepted Tasks1–5 before creating its two new test modules.

## Fixture composition and scope of claims

Use exact NativeCase Core/Guard/repository/factory/tracker/session/coordinator
objects with the concrete transport and budget adapters and actual worker/job
repository. Real component reconciliation can consume synthetic physical ACK
ports. The worker clock should keep lease time deterministic without making its
heartbeat spin/advance an entire fake lease while a test gate is held; absolute
effect deadlines remain the actual loop clock.

Existing production_provider_gateway_case can prepare historical reservations and
authenticated evidence over the same factory. Its standalone Guard/recording call
repository are not the composition proof graph. Fresh producers in SQL and
provider/PTT/search witnesses must belong to the exact native graph.

The real PrivacyAuditReceiptAdapter in services/audit/privacy_receipts.py provides
append_privacy_once and durable job replay, but NO global audit method. Use it for
all job independence/marker/replay assertions. An explicitly synthetic, validated
scope-free global audit port can isolate global cache/cancellation witnesses, but
those tests cannot claim durable global audit implementation. Do not silently add
a global audit production API under Task6's test-only ownership.

Task5 must separately prove actual ProductionContainer wiring and a real global
zero-row worker sweep; native test support alone does not replace that evidence.

## Independence must identify who changed the row

Seed a historical row for a DIFFERENT turn than the active session, then make the
actual coordinator's Reachy stop return an invalid SafetyReceipt or fail. Its
existing barrier records SAFETY_BLOCKED after draining; operation coverage can
remain healthy. Run a real claimed job through the worker. Require:
- concrete transport remains unmarked and coordinator really is SAFETY_BLOCKED;
- all-open budget resolves the different-turn row and marks its receipt;
- actual audit commits and marks; selected component markers can still progress.
A failed component ACK alone does not prove the coordinator/transport failed.
Using the active turn's row would let ordinary coordinator.reconcile_turn hide a
missing all-open sweep, so do not use it as the only accounting witness.

For sticky coverage failure, use tracker.coverage_failed with the real enum while
entries are empty. Capture reservation SQL only, not all factory activity: audit,
component and job bookkeeping legitimately still access the same database.
Assert zero all-open reservation SELECTs/mutations/budget marker, but real audit
and independently successful component markers remain.

## Marker transaction failure must be real

PrivacyPostResponseJobRepository.mark_effect_once performs an UPDATE setting
budget_reconciled=1 and budget_receipt_id inside its own UoW, followed by commit.
Tag that exact UnitOfWork by its executed UPDATE text, then inject a one-shot
failure in its actual commit before delegating. This proves rollback of the
marker transaction AFTER the separate accounting transaction committed; merely
raising at method entry is a weaker witness.

Retain/delegate the concrete budget adapter only to record received scope, receipt
and downstream ID. First run must leave the ledger terminal/unique but job budget
marker false and retryable. Claim the ORIGINAL job again with a fresh fence/scope;
all-open must actually rescan (including empty final absence), return the same
deterministic downstream ID, mark and complete without another ledger entry.
Use the real audit adapter and assert audit replay identity as relevant.

## Global completion and retained physical owners

For final stale scope, gate a real independent component/audit return after actual
transport/budget have completed, reopen/reclose native, then release; final worker
credit must be denied and the exact attempt remains retryable. Do not substitute
a fake global worker result for real concrete adapter work.

For concurrent same-attempt credit, reach a gate from BOTH real invocations and
verify they captured the same cached receipt identity before release. Only one
may pop/count; the loser reports partial scope failure. Assert scope objects are
distinct but target/key equal.

For no-active physical orphan, reuse the causal old Reachy attempt pattern from
accepted transport tests. Confirm actual producer proof succeeds while the exact
background Task is nonterminal and actual transport denies. Explicitly release
the old attempt in a local finally even though NativeCase teardown can cancel it.

## Real producer paths

Reuse actual Qwen/AttemptRunner pre-reservation boundaries from production identity
wiring tests, controlled-search handoff/SQL gates from the accepted search tests,
and PttExecutionPhase retained-child pattern from
test_ptt_execution_lifetime.py::test_execution_phase_retained_child_outlives_body.
Attach the actual retained task, finish the lexical body, and reach a forwarding
drain Event before asserting no reservation SELECT. Release/join every original
owner and descendant in finally. A single fake Future is not coverage for these
three production paths. No default coordinator timeout override is allowed.

The companion SQL preflight now includes root qualifications on fresh-producer
identity and fixture-contract expectations. Read those qualifications first.

