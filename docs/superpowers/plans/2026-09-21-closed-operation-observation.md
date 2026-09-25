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

### Task 1: Exact closed-global tracker observation

**Files:** Modify apps/core/src/tuntun_core/services/privacy/operation_lifetime.py;
create tests/unit/privacy/test_closed_operation_observation.py.
**Consumes:** existing PrivacyAuthorityObservation/PrivacyAuthorityStore,
TurnBinding/OperationLease and _entries/_waiters/_healthy/_affinity.
**Produces:** the five exact signatures in the spec, in operation_lifetime.py.
**Report:** .superpowers/sdd/closed-operation-observation-task-1-report.md.

- [ ] Write first real-native behavioral RED without importing nonexistent names:

  ```python
  @pytest.mark.asyncio
  async def test_closed_empty_registry_returns_issuer_checked_proof():
      authority = PrivacyAuthorityStore(uuid4())
      tracker = PrivacyOperationTracker(authority)
      observed = authority.state_snapshot()
      drain = tracker.observe_closed(observed)
      proof = await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
      proof.require_current(tracker=tracker)
      authority.reopen_after_verified_owner(observed)
      with pytest.raises((PermissionError, RuntimeError)):
          proof.require_current(tracker=tracker)
  ```

  Run `.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py`.
  Expected missing observe_closed failure at invocation, not collection/import.
  Record actual terminal RED before editing source.

- [ ] Implement handles using _HANDLE_KEY and copied frozen exact observation.
  Add a shared private exact-observation validator used at observation, drain and
  proof checks. Keep existing TurnDrain behavior unchanged. The global wait uses:

  ```python
  while True:
      self.require_current()
      self.require_not_joining(asyncio.current_task())
      if not tracker._entries:
          proof = ClosedOperationProof(_HANDLE_KEY, tracker, observation)
          proof.require_current(tracker=tracker)
          return proof
      # Use the same _waiters capacity, create_future, timeout_at(deadline),
      # exceptional scope recheck and finally removal as the actual TurnDrain.
  ```

  Avoid copying TurnDrain's full loop if a small private shared wait helper can
  preserve behavior without unrelated changes; exact implementation detail is
  local. Do not introduce a public proof constructor or expose task collections.
  A private observation copy must not silently recapture a newer generation.

- [ ] Add causal cases for every invariant/test in the spec. In particular:

  ```python
  lease = tracker.enter(binding)
  future = asyncio.get_running_loop().create_future()
  ticket = lease.attachments.retain(future, completion=True)
  lease.finish_body()
  authority.close_and_capture()
  drain = tracker.observe_closed(authority.state_snapshot())
  # Start a waiter under an Event boundary; it must stay pending.
  future.set_result(None)
  # Completion alone is insufficient; ticket processing can attach a late child.
  ticket.finish(lambda scoped: scoped.retain(late_child))
  # Only late_child completion and processing permits proof.
  ```

  Use actual base Future inspection for misleading subclasses, actual native
  threaded reopen/close for transition tests, and existing native exhaustion
  fixture patterns. Pending self-join must reject without consuming a waiter.
  Test ordinary close while waiting and after proof, sticky fault at zero, foreign
  tracker/loop/thread and retirement with unchanged closed observation. Preserve
  all predecessor tests and production timeouts. Record first-green controls.

- [ ] Run covering/static gates; report commands, counts, failures, warnings,
  genuine RED/GREEN and frozen hashes. Obtain independent Spec/Quality approval.

  ```sh
  .venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py tests/unit/privacy/test_authority_store.py tests/integration/test_provider_operation_drain.py tests/integration/test_ptt_execution_lifetime.py tests/integration/search/test_search_operation_handoff.py --junitxml=.superpowers/sdd/closed-operation-observation-task-1-covering.xml
  .venv/bin/ruff check apps/core/src/tuntun_core/services/privacy/operation_lifetime.py tests/unit/privacy/test_closed_operation_observation.py
  .venv/bin/ruff format --check apps/core/src/tuntun_core/services/privacy/operation_lifetime.py tests/unit/privacy/test_closed_operation_observation.py
  .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
  git diff --check
  ```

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

### Task 3: Root connected verification and preservation

**Files:** Root-owned spec/plan, checkpoint, progress and recovery handoff only.
**Consumes:** frozen Task1/2 source/tests, independent task approvals.
**Produces:** independent final review and exact-source offline acceptance only.

- [ ] Resolve each review item against source/evidence; rerun the full Task1
  covering command with unique root-final XML after source freezes. Include the
  unchanged native session tests, actual PTT/search SQL-drain witnesses and worker
  regression suite in the root connected gate. No selector removal to get green.
- [ ] Verify JUnit failures/errors/skips, final source hashes, all baseline paths
  outside operation_lifetime.py, HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 and
  empty index; record exactly which paths changed. Resolve any new failure by
  causal investigation, not retries/timeouts alone.
- [ ] Give a fresh final reviewer the exact increment diff/spec/plan and task/root
  evidence. Close checkboxes only after approval. Record next concrete global
  worker/transport/all-open-budget action without claiming it is implemented.

Self-review: exact signatures match; all eleven invariant groups and test families
map to Task1; actual SQL witness maps to Task2; acceptance/preservation maps to Task3. User preapproval replaces an
extra internal design pause; standing no-Git authority replaces commit steps.
