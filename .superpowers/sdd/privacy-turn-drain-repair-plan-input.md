# TurnCoordinator drain-before-budget repair input

2026-09-21. Read-only source/test inspection; only this file written. No source/test edits or tests run. This is a bounded repair input, not global-quiescence design or implementation acceptance. `core/` means `apps/core/src/tuntun_core/`; line numbers reflect inspected source.

## Exact repair boundary

Root's `.superpowers/sdd/privacy-quiescence-root-reproduction.md` records real-coordinator RED: `budget_scan` precedes `work_drained`. Source confirms `_run_cancellation_barrier` (`core/services/sessions/turn_coordinator.py:490`) starts `_join_tracked` then immediately creates `budget_reconciliation` (`:532–551`), observing join only later. A reservation committed during a tracked task's cancellation cleanup can therefore be absent from the authoritative scan.

Smallest source change: move the existing reconciliation-creation block after successful tracked-task join. Do not change public cancellation APIs, add claims/receipts, or replace BudgetGuard. Keep this sequence:

1. Snapshot registered tasks; start/retain Reachy safety and await first actual invocation signal exactly as now. Preserve failure handling when no inner safety owner can start.
2. Cancel registered tasks and create/retain the existing `_join_tracked` owner with the same task name and fallback machinery.
3. Observe safety and join. The smallest movement leaves the current `await shield(safety)` followed by `await shield(task_join)` order intact: the two operations already execute concurrently, so join is not delayed by this observation order. Capture a separate `join_failed` flag if observing join raises; do not infer successful join from `stubborn_tasks == ()` when the original task snapshot was empty.
4. Only if join returned successfully with no pending tasks, execute the unchanged live-reconciliation check, `_reconciliation_request`, `_spawn_owned`/`_retain_background`/`_retain_reconciliation` creation and bounded reconciliation wait. On stubborn or failed join, do not create or invoke reconciliation.
5. Preserve final failure precedence/latching where practical: invalid Reachy safety prevents release; stubborn tasks prevent release; reconciliation failure/timeout/cancellation prevents release; still-live reconciliation prevents release. Set `barrier_verified` only when all pass. Keep the finally block's `_release_turn` versus `_latch_barrier_failure` behavior.

Budget reconciliation can still execute after tasks have drained when Reachy returns an invalid safety receipt: it is useful accounting cleanup and does not qualify physical safety. Keeping that behavior avoids turning this accounting-order fix into a change to best-effort cleanup policy. Delay the existing `if not safety_verified` raise until after the drained-work accounting attempt, as in today's final checks. A join failure must always fail closed even with an empty task tuple; add an explicit join-failure condition rather than relying solely on that tuple's truthiness.

## Invariants to preserve

- **Early physical stop:** `_retry_reachy_safety` (`:691`) / `_invoke_reachy_stop` publish the first-invocation future before task cancellation. Do not move Reachy invocation behind join or budget. Existing physical-stop ordering test requires this.
- **Stubborn tasks:** `_join_tracked` (`:662`) uses `_tracked_join_timeout`, gathers done tasks, retains pending tasks in `_tasks`, cancels them again and retains background observation. Keep it unchanged. A timed-out task is not drained even if it finishes one tick later; recovery can retry after terminal observation. Keep `tracked_task_restart_required` and the existing recoverable safety-block semantics (`requires_process_restart` remains false in the tested case).
- **Proof identity:** `_reconciliation_request` (`:613`) caches the exact tuple in `_reconciliation_proofs`; owner recovery reuses original reservation/attempt/proof timestamps and reason. Move the initial call after join; do not recompute or clear a cached tuple on retries. A first attempt blocked at join need not create a proof tuple yet. `_release_turn` clears it only on verified release.
- **Late untracked reservation:** real `BudgetGuard.reconcile_turn` (`core/services/budget/guard.py:750`) discovers all canonical durable bindings for the turn; it does not depend on the coordinator proof tuple being exhaustive. An empty proof tuple can discover/release a late committed reservation. Never register fake tracked attempt IDs to make the fixture work.
- **Reconciliation timeout:** retain `_reconciliation_timeout`, task cancellation on timeout, `_retain_reconciliation` and `_live_reconciliation_tasks`. A cancellation-resistant reconciliation remains a live veto on recovery until it actually terminates. Do not `gather` it indefinitely or forget it when the timed wait expires. The timeout starts at the reconciliation wait after drain; previous overlap with safety/join disappears, which is intentional and should be documented rather than compensated by shrinking the configured timeout.
- **Single owner:** public `cancel` remains shielded/idempotent for the owned barrier; cancelled waiters cannot cancel it. Retain `_spawn_owned` fallback/task names so existing task-factory injection tests still exercise the same paths.
- **No claim beyond tracked scope:** successful coordinator cleanup remains evidence for its registered work only. This repair does not cover PTT/search/detached work automatically.

## Existing tests: impact assessment

Read `tests/integration/test_turn_cancellation.py` in the relevant sections. No inspected assertion requires early concurrent budget reconciliation, an accounting call before tracked work terminates, or accounting completion before Reachy ACK. Existing tests should not need relaxed assertions to permit the repair.

| Existing test / line | Required unchanged behavior |
|---|---|
| `test_physical_stop_invokes_reachy_before_cancelling_tracked_work` / 407 | First two events are Reachy invocation and tracked-task cancellation. |
| `test_cancel_conservatively_settles_every_tracked_attempt` / 206 | Exact attempt set and unknown transport proofs, one reconciliation. |
| `test_reconciliation_failure_cannot_skip_reachy_stop_or_release` / 313 | Reachy invoked, failure leaves turn safety-blocked. |
| `test_internal_reconciliation_cancellation_is_a_safety_failure` / 334 | Internal cancellation translated to reconciliation safety failure. |
| `test_verified_owner_recovery_retries_the_exact_attempt_set` / 348 | Both reconciliations have identical proof tuples; invalid owner recovery rejected. |
| `test_cancelled_waiter_cannot_cancel_the_owned_barrier` / 383 | Leader cancellation leaves follower awaiting real barrier; one reconciliation. |
| `test_late_work_registration_is_rejected_after_cancel_publication` / 436 | No new task/reservation registration after CANCELLING. |
| `test_inexact_safety_proof_latches_active_turn` / 491 and `test_safety_timeout_retries_are_bounded_and_latch` / 517 | Exact receipt and retry semantics, including exact timeout failure codes. |
| `test_tracked_task_timeout_remains_blocked_until_task_is_terminal` / 557 | Stubborn task retained, turn blocked, later verified recovery succeeds. Strengthen with budget-call count zero before terminal join, then one on recovery. Current test does not inspect budget-call count. |
| `test_reconciliation_timeout_is_observed_and_retried_by_recovery` / 592 | Retained hanging reconciliation prevents overlapping recovery; release then retry exact attempts. |
| `test_single_task_factory_failure_uses_owned_fallback` / 637 | Names `outer_barrier`, `reachy_safety`, `tracked_task_join`, `budget_reconciliation`, `reachy_attempt` remain injectable. |
| `test_unavailable_outer_owner_latches_restart_only` / 663 and inner safety equivalent / 699 | Factory failures cannot silently release. |
| `test_clock_failure_still_stops_reachy_and_records_no_timestamp` / 740 | `_reconciliation_request` clock failure still happens after early safety and blocks release. |

There is a useful additional negative case: injected join-owner failure with an empty task snapshot must not authorize a budget scan or release. This closes the potential vacuous-success edge introduced by gating only on `stubborn_tasks`.

## Real SQL fixture: use the small existing composition

Prefer adding the new durable regression alongside cancellation tests, using the existing plugins `tests.fixtures.provider_routes` and `tests.fixtures.budget` (follow repository pytest plugin registration conventions). Do not use the foundation-only `tests/conftest.py:create_database`, which migrates only to `0001_foundation`.

Exact reusable definitions:

- `tests/fixtures/provider_routes.py:32`: `route_database` creates the migrated SQLCipher test database; `route_uow_factory` (`:55`) owns async executor lifecycle; `route_clock` (`:66`) provides the fixed aware test clock.
- `tests/fixtures/budget.py:12`: `catalog`; `provider_reviews` (`:144`); `budget_evidence` (`:164`, synthetic `b"e" * 32` test key). These are offline fixtures, not real installed credentials.
- Construct `BudgetGuard(route_uow_factory, route_clock, catalog, provider_reviews, budget_evidence, hard_limit=150_000_000, soft_limit=100_000_000)`, exactly the composition pattern in `tests/fixtures/provider_egress.py:966`.
- `BudgetReservationRequest`: fresh household/turn/request/attempt UUIDs; provider `openai`, model `gpt-5.6-sol`, category `llm`, `LlmUsageUnits(category="llm", input_tokens=2, output_tokens=2)`, `singapore_month_key(route_clock.now())`. Assert outcome is allow/allow_soft_warning. Actual guard inserts both the reservation and canonical `budget.turn.*` binding.
- Keep `_ReachyFake` or a gated exact `SafetyReceipt` implementation from the cancellation file. Only the physical target is synthetic; budget/reconciliation/UoW must be real.
- Existing real discovery evidence: `tests/integration/budget/test_expiry_reconciliation.py:446`, `test_empty_in_memory_proofs_discover_durable_turn_binding`, uses `production_provider_gateway_case`, actual guard reconciliation and durable ledger assertions. It demonstrates that empty proofs are valid when actual DB bindings exist.

Do not use `provider_egress._seed_reservation`: it manually inserts a transport fixture row and does not exercise genuine reservation creation/canonical turn binding. `production_provider_gateway_case` also reserves immediately during construction; it is useful for existing settlement coverage but cannot be the late-reservation event by itself.

## New regression construction

### A. Deterministic source-order regression

Extend root's event probe into a test with `work_entered`, `cleanup_entered`, `allow_cleanup_finish`, `work_drained` and observed budget-invocation events. The registered task waits, catches cancellation, signals cleanup entry, and cannot finish until its gate opens. The budget probe records whether `work_drained` was already set at invocation. Drive cancellation with an independent test task and release the gate only after the barrier has reached its join stage. Use a test-only join-stage observer (delegates unchanged to original `_join_tracked`) rather than making cleanup wait for a budget invocation; the latter deadlocks the fixed implementation. At completion assert every budget invocation observed the registered task terminal, plus Reachy-before-cancellation order.

For strict RED determinism, instrument the synchronous reconciliation creation point (`_spawn_owned` name `budget_reconciliation:`) to record if cleanup was still gated, and use an explicit event-loop scheduling checkpoint/observer before releasing the test gate. Do not rely on arbitrary millisecond sleeps or assert a negative event immediately after scheduling. The durable test below should assert final DB state as well as invocation ordering; instrumentation must not perform the reconciliation itself.

### B. Late real reservation during tracked cleanup

Use the real guard composition above and one real registered task. Its cancellation handler signals `cleanup_entered`, waits on `allow_reserve`, calls **actual** `guard.reserve(request)`, records the returned reservation, and signals `reservation_committed` only after reserve returns. Keep it blocked on a separate `allow_cleanup_finish` event until the test has read the durable reservation/binding. Then mark `work_drained` in finally and terminate. This models previously admitted work completing a durable reservation after cancellation without depending on a valid late coordinator registration (which correctly rejects).

A narrow observing budget port delegates `reconcile_turn` to the real guard and records `work_drained` at call time; no synthetic settlements. Coordinator uses this port; the worker uses the actual guard to reserve. At the join-stage gate, release `allow_reserve`, await `reservation_committed`, and inspect DB via a separate UoW: row is `reserved`, ordering 1, phase `not_claimed`; canonical binding matches exact turn/request/attempt; no provider call exists. Release `allow_cleanup_finish`, await tracked task and cancellation owner, then assert:

- all reconciliation invocations occurred after tracked task termination;
- late reservation is `released`, not left `reserved` or claimed as sent;
- no cost-ledger charge/provider call was manufactured;
- coordinator is IDLE, no active turn, no tracked attempts;
- replaying real `reconcile_turn` with empty proofs is harmless and leaves the same terminal state.

Before the repair, hold the reservation gate long enough through the explicit barrier-stage observer to let the old scan complete, then commit the reservation; source-order probe proves this schedule occurred. Do not build the final regression driver around waiting for `scan_completed` unconditionally: fixed code intentionally has no early scan. A combined harness can race `join_stage_observed`/`scan_started` for diagnostic observation but must release cleanup from a join-stage trigger independent of scan. Keep the invariant assertions authoritative even if an alternative scheduling interleaving would incidentally see the row.

### C. Real in-flight transaction variant (if needed for cancellation-during-commit coverage)

Wrap the fixture UoW factory with a test-only delegating context whose `commit` sets `commit_entered` and awaits `allow_commit` before forwarding to the real `commit`. Arm this wrapper only for the reservation operation; do not gate reconciliation commits. The task catches/defer-observes cancellation until that operation exits. Use the wrapper only to gate async boundaries; do not return fabricated DB results or manually insert rows. A writer transaction already holding the shared UoW/SQLite lock may force the old scan to wait and accidentally hide the bug, so retain test B's pre-reservation gate as the actual ordering regression. Variant C verifies drain waits for durable cleanup, not the original RED by itself.

All gates must be released in test `finally`, and every spawned task joined with bounded waits so assertion failures do not leak live tasks/DB executors. Use event timeouts only as deadlock protection. No provider network or hardware call is needed.

## Suggested focused verification for later implementation

Run the cancellation integration file including the new real SQL regression, and the existing durable-binding discovery test. The cancellation file already covers proof replay, timeout retention, safety priority and task-factory faults; do not broaden into unrelated global/privacy suites unless the actual implementation touches them. Completion wording should say the coordinator now reconciles after its registered tasks drain, with real late-reservation evidence—not that all production privacy work is globally quiescent.
