# Turn Cancellation Drain Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ensure cancellation reconciles only after registered work drains and never accepts a failed empty join.

**Architecture:** Keep the existing TurnCoordinator and BudgetGuard. Move reconciliation creation behind successful join, with an explicit failure flag. Use independent real-SQL regression evidence for late durable reservation discovery.

**Tech Stack:** Existing Python asyncio, pytest, SQLCipher, Ruff and mypy.

## Global Constraints

- No Git writes, installs, downloads, live network, robot, VPN, provider, recording, installed database, Keychain or credential access.
- Use existing offline dependencies and private test databases only. All unrelated work is preserved.
- Initiate the real Reachy stop attempt before cancelling registered tasks.
- Create/invoke budget reconciliation only after join returns successfully with no pending tasks. An exception is never a successful join, even for no tasks.
- Preserve exact cached reconciliation proofs across owner recovery, task names, task-factory fallback, shielded cancellation ownership, late-registration rejection, reconciliation timeout/retention and live-task recovery veto.
- The reconciliation timeout starts after drain. Do not reduce any configured timeout to compensate for removal of the old overlap.
- This proves only the coordinator's registered-task scope.

## Execution and ownership

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
Baseline prefix `privacy-turn-drain` captured 373 dirty paths before edits.
Task 1 implementer owns the coordinator and existing cancellation tests. Root owns
Task 2 new SQL test, docs and checkpoint. Prepare tests concurrently; source is
gated on both tasks' behavioral RED. Do not edit another owner's files.

### Task 1: Reorder existing barrier and fail closed on join errors

**Files:**
- Modify: `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py`
- Test: `tests/integration/test_turn_cancellation.py`

**Interfaces:**
- Consumes unchanged `_join_tracked(turn_id, tasks)`, `_reconciliation_request(turn_id, reason)`, budget `reconcile_turn(request)` and Reachy `stop_all(turn_id)`.
- Produces unchanged public cancellation/recovery API; only ordering and join-error qualification change.

- [x] **Step 1: Add tests and observe RED before source edits.** Add an event-gated registered cleanup and budget observer that records whether work is terminal when invoked. Observe the real join stage with a delegating test wrapper; release cleanup from that stage rather than waiting for a budget call. Assert scan after drain. Inject `_join_tracked` raising RuntimeError with empty tasks and assert SafetyBlockedError, active turn retained, zero budget requests. Strengthen the stubborn-task test to require zero requests before terminal recovery and one after it. Also assert failed physical safety still allows accounting after a successful drain. Essential assertions:

```python
assert observed_scan_drained == [True]
assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
assert coordinator.active_turn_id() == turn_id
assert budget.reconciliations == []
```

Run `.venv/bin/pytest tests/integration/test_turn_cancellation.py -q --tb=short`.
Expected new ordering/no-scan/empty-join assertions fail on old source. Report RED
and wait for root's Task 2 RED before editing production.

- [x] **Step 2: Apply the bounded source repair.** Keep Reachy initiation and join creation unchanged. Move the whole existing `reconciliation` creation/live-veto/request block below the safety and task-join observations. Add explicit join state and use it to gate both creation and final qualification:

```python
join_failed = False
try:
    stubborn_tasks = await asyncio.shield(task_join)
except BaseException as error:
    join_failed = True
    stubborn_tasks = tasks
    failure_codes = (*failure_codes, f"tracked_tasks:{type(error).__name__}")

reconciliation: asyncio.Task[tuple[Any, ...]] | None = None
reconciliation_error: BaseException | None = None
if not join_failed and not stubborn_tasks:
    if self._live_reconciliation_tasks(turn_id):
        reconciliation_error = SafetyBlockedError(
            "turn_safety_blocked:prior_reconciliation_live"
        )
    else:
        try:
            request = self._reconciliation_request(turn_id, reason)
            reconciliation = self._retain_reconciliation(
                turn_id,
                self._retain_background(
                    self._spawn_owned(
                        lambda: self._budget.reconcile_turn(request),
                        name=f"budget_reconciliation:{turn_id}",
                    )
                ),
            )
        except BaseException as error:
            reconciliation_error = error
```

Retain the existing bounded reconciliation observation and final safety check.
After that safety check, add `if join_failed: raise SafetyBlockedError("turn_safety_blocked:tracked_task_restart_required")`
before the existing stubborn timeout branch, which retains its timeout failure
code. No other production function needs alteration.

- [x] **Step 3: Verify, self-review and freeze.** Run all existing cancellation tests and `tests/integration/budget/test_expiry_reconciliation.py`, Ruff check/format on both files and strict mypy on the coordinator. Record commands, exact RED/GREEN, warnings and changed paths in `.superpowers/sdd/privacy-turn-drain-task-1-report.md`. No commits. Freeze source and notify root for independent review.

### Task 2: Prove late real reservation cannot escape cancellation

**Files:**
- Create: `tests/integration/budget/test_turn_cancellation_drain.py`

**Interfaces:**
- Consumes unchanged actual `BudgetGuard`, `BudgetReservationRequest`, `BudgetReconciliationRequest`, `TurnCoordinator`, `AsyncUnitOfWorkFactory`; fixture plugins `tests.fixtures.provider_routes` and `tests.fixtures.budget`.
- Produces an offline durable integration regression, no production API.

- [x] **Step 1: Construct the real fixture and deterministic RED.** Compose actual BudgetGuard with route UoW/clock/catalog/reviews/evidence and limits 150000000/100000000. Reserve an actual OpenAI gpt-5.6-sol llm request with 2 input/2 output tokens, fresh UUIDs and Singapore month. Do not seed SQL rows or register invented attempt proofs. Registered work catches cancellation and waits before actual reserve, then waits after commit before terminal cleanup. A delegating budget observer records `work.done()` and calls actual `guard.reconcile_turn`. A synchronous `_spawn_owned` observer records early reconciliation creation; a delegating join wrapper signals join entry. At join entry, only if early creation was observed, await its completed real scan before opening reserve gate. Both paths then open the gate, inspect actual reserved/not_claimed row and exact canonical binding, release cleanup and join. This deterministic scheduler branch does not change final assertions:

```python
assert scan_observed_terminal == [True]
assert reservation_state == ("released", "finished")
assert provider_call_count == 0
assert cost_ledger_count == 0
assert coordinator.state is CoordinatorState.IDLE
assert coordinator.active_turn_id() is None
assert await guard.reconcile_turn(BudgetReconciliationRequest(turn_id=turn_id, proofs=())) == ()
```

Release every event and boundedly join every task in `finally`. Timeouts only guard
deadlocks; no arbitrary sleeps. Run `.venv/bin/pytest tests/integration/budget/test_turn_cancellation_drain.py -q --tb=short` before authorizing Task 1 source edits. Expected old code scans before task terminal and leaves the late reservation reserved.

- [x] **Step 2: Verify GREEN and freeze.** On repaired source rerun the new test, Ruff check/format; document exact durable states and no-leak cleanup in `.superpowers/sdd/privacy-turn-drain-task-2-report.md`. Obtain independent spec/quality review of this test.

## Integration acceptance

- [x] Run combined cancellation, real late-reservation, expiry/restart reconciliation, sessions, provider attempt and privacy-budget regression slices selected from actual call sites; disclose warnings. Check Ruff/format on all three touched code/test files and strict mypy on coordinator.
- [x] Independent Task 1 and Task 2 reviews plus fresh final increment review pass. Compare final source/test hashes to tested and reviewed packets, audit 373-path preservation, unchanged HEAD and empty index, then update checkpoint/progress/handoff. Keep full Phase 1/home goal active.

Plan self-review: all eight spec behaviors covered by Tasks 1/2 and integration;
unchanged API names verified against current source. No approval pause for this
preapproved small repair; no Git commit or environment setup steps authorized.
Source check before Task 2 implementation corrected its terminal phase assertion:
BudgetGuard release transitions `not_claimed` to `finished`; no behavior change.
