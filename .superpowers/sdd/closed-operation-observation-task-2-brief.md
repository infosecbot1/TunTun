# Closed Operation Observation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.

**Goal:** Add an exact closed-native global registry drain proof for actual privacy reconciliation.

**Architecture:** Constant-sized opaque observation/proof handles reuse the existing
passive tracker and bounded waiters. Native state and health are rechecked; no
admission/cancellation ownership changes. Worker/SQL integration follows separately.

**Tech Stack:** Existing Python 3.12, asyncio, native privacy authority, pytest,
Ruff and strict mypy. No new dependencies.

## Global Constraints

- No Git writes, installs/dependencies, network/listeners/browser/SSH/VPN/Reachy, provider calls, recording, installed DB/Keychain/credentials or commissioning.
- Preserve all426 baseline dirty paths except the assigned operation_lifetime.py overlap. Baseline: .superpowers/sdd/closed-operation-observation-baseline.sha256; exact source-before file alongside it.
- Exact existing PrivacyAuthorityStore and tracker remain authoritative; no native API, public DTO, BudgetPort or cancellation-owner change.
- Reuse existing waiter limits and absolute deadlines; no polling, new Task owner, permanent seal, new admission or automatic reopen.
- This proof covers tracked operations only, not robot safety, manager finalizers, all SQL writers or Phase1/home qualification.
- Source edits use apply_patch. All task/process handles must be terminal or explicitly handed off with their original ID.

Spec: docs/superpowers/specs/2026-09-21-closed-operation-observation-design.md.
No open design choice requires a major-design approval. No commits/staging.
Root owns docs, baseline, independent reviews and final gate. Implementer owns
only the source below and the new unit test. Root may inspect worker/composition
and write separate diagnostic evidence while implementation runs.

### Task 2: Real late SQL producer witness

**Files:** Create tests/integration/budget/test_closed_operation_sql_drain.py only.
**Consumes:** Task1 frozen observe_closed/wait/require_current signatures.
**Produces:** real native/runner/UoW regression evidence, no production changes.
**Report:** .superpowers/sdd/closed-operation-observation-task-2-report.md.

- [ ] Build the actual BudgetGuard/TurnCoordinator/SessionManager/AttemptRunner
  with the route_uow_factory, route_clock, catalog, provider_reviews and
  budget_evidence fixtures. Use an opened synthetic native authority and the same
  PrivacyOperationTracker for coordinator and runner. Preserve default coordinator
  timeouts. Use RecordingRouteAuthorizer only at the external authorization seam;
  invocation must fail the test if reached. Reuse _reasoning_template and
  _durable_state/_SyntheticReachy fixture utilities from the existing actual
  provider-operation and turn-cancellation SQL regressions.

- [ ] Gate the actual UnitOfWork.commit via a test-only forwarding monkeypatch:

  ```python
  original_commit = UnitOfWork.commit
  held = False
  def gated_commit(uow):
      nonlocal held
      if not held:
          held = True
          loop.call_soon_threadsafe(commit_entered.set)
          if not allow_commit.wait(5.0):
              raise TimeoutError("test commit gate was not released")
      original_commit(uow)
  ```

  Open the real session, start the actual runner without registering its caller
  Task with the coordinator, and await commit_entered. Close native authority,
  capture the exact closed observation, request work.cancel(), and start a proof
  waiter whose first action sets an Event. Await that Event and assert the SQL
  gate is still held, work and proof waiter both pending, and tracked attempts
  empty. This witness must rely on actual lexical operation coverage, not an
  enclosing tracked Task. Release the SQL gate, join the cancelled runner, then
  obtain and validate proof against the exact tracker. Record actual first-run
  result; if Task1 already exists, report it as a first-green integration control.

- [ ] Read the resulting reservation by the real request ID: reserved/not_claimed,
  exact canonical mapping, no provider call or ledger. Then call existing
  sessions.cancel(turn, "privacy") to reconcile the orphan; verify released /
  finished with no ledger and repeat guard.reconcile_turn as an idempotent no-op.
  Proof remains valid after session retirement under the same closed observation.
  In finally release the threading gate and join every started Task plus existing
  session cleanup; never leave a UoW worker live or extend production deadlines.

- [ ] Run the new file and both predecessor SQL-drain files, then Ruff check and
  format for the new file; record exact hashes and terminal results. Obtain a
  separate Spec/Quality review after Task1 source freezes.

  ```sh
  .venv/bin/pytest -q tests/integration/budget/test_closed_operation_sql_drain.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/budget/test_turn_cancellation_drain.py --junitxml=.superpowers/sdd/closed-operation-observation-task-2-covering.xml
  .venv/bin/ruff check tests/integration/budget/test_closed_operation_sql_drain.py
  .venv/bin/ruff format --check tests/integration/budget/test_closed_operation_sql_drain.py
  ```
