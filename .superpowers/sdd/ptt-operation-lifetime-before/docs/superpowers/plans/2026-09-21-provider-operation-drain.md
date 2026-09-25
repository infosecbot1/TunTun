# Provider Operation Drain Implementation Plan

Accepted 2026-09-21, SOURCE/OFFLINE only, uncommitted. Root final-v4: 914 passed;
independent reviews, statics, exact reviewed hashes and preservation verified.
Full Phase 1, global privacy coverage and real home/robot qualification remain open.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Make actual production provider attempts visible before reservation and
join their lexical lifetime before the coordinator's authoritative budget scan.

**Architecture:** Passive bounded tracker with opaque turn/operation handles;
existing coordinator owns cancellation and reconciliation. Real runner and every
production factory are connected in this increment.

**Tech Stack:** Existing Python/asyncio/native authority/SQLCipher, pytest, Ruff/mypy.

## Global Constraints

- No Git writes, installs, new dependencies, network/listener/browser/SSH/VPN/Reachy/provider calls, installed DB/Keychain/credentials or commissioning.
- Existing offline tools/private synthetic SQLCipher/native/physical/provider fixtures only.
- Preserve all392 captured dirty paths except explicitly assigned overlaps.
- Registry cancels no work, owns no transport/DB/reopen, has no reset or global receipt API.
- Production initial bounds are1live turn,16live lexical operations and4private waiters.
- Actual production shares one tracker even when native privacy is disabled; no unknown UUID auto-admission.
- Preserve accepted native-session, registered-task drain and joined-stream behavior; no GC completion witness.
- This increment is source/offline only; PTT quarantine/search handoff/global privacy/fullPhase1/home remain open.

## Ownership and interface

Prefix provider-operation-drain baseline392 captured before docs/source.
Task1 worker owns new tracker and registry tests only. Root Task2 owns coordinator/
manager/new session and SQL regressions. A disjoint Task3 worker owns attempts.py/
new provider lifetime tests after interface freeze. Task4 one owner handles all
production composition files/fixtures. No parallel edits to shared files. Use
apply_patch; no commits. Same implementer fixes its own review findings.

The exact Task1 methods/types/semantics are the spec's Passive registry section.
Signatures use UUID, RoutePrivacyPermit|None, asyncio.Task[Any], floats and opaque
TurnBinding/OperationLease/TurnDrain. coverage_failed uses exact CoverageFaultCode;
drain.wait is async, all other methods synchronous. authority property returns the
exact constructor authority. Default limits1/16/4, all exact positive ints with
explicit upper bounds max_turns<=16/max_operations<=256/max_waiters<=16.
Clean capacity/identity/admission rejection raises RuntimeError/PermissionError;
CoverageFault disqualification raises RuntimeError("operation_coverage_unproven").
Self-join raises RuntimeError("operation_self_join"). No exception data in state.

### Task 1: Bounded lexical registry with stream execution binding

**Files:** Create apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
and tests/unit/privacy/test_operation_lifetime.py. Report
.superpowers/sdd/provider-operation-drain-task-1-report.md.

- [x] Write focused tests first for admitted body, sealed pending drain, finish
  while caller stays live, stale/foreign/native permit rejection, exact None pair,
  retirement and fresh native reopen. Use real native store and actual tasks.

```python
binding = tracker.admit_turn(household_id=household, turn_id=turn, permit=None)
lease = tracker.enter(binding)
drain = tracker.seal_turn(binding)
with pytest.raises(RuntimeError, match="operation_self_join"):
    drain.require_not_joining(asyncio.current_task())
lease.finish_body()
drain.require_drained()
tracker.retire_turn(binding)
```

Run `.venv/bin/pytest tests/unit/privacy/test_operation_lifetime.py -q --tb=short`.
Initial missing API failure is recorded, then add minimum implementation for GREEN.
- [x] Implement spec algorithms with private construction/identity checks, lazy
  loop/thread affinity, bounded maps/waiters, insert/revalidate/rollback admission,
  sticky closed-enum faults and token-guarded execution-task callbacks. Explicit
  suspend/resume must keep an entry live across task migration while permitting
  cleanup after seal/closure. No retain/global methods. Drain loop is:

```python
while True:
    self._require_healthy_sealed()
    self.require_not_joining(asyncio.current_task())
    if self._empty():
        return
    waiter = self._register_private_waiter()
    try:
        async with asyncio.timeout_at(deadline):
            await waiter
    finally:
        self._detach_private_waiter(waiter)
```

Keep validations before mutation; methods above are private implementation
operations, not new consumer APIs. On wake and immediately before return recheck
fault/identity. Cancel only private waiter during detach.
- [x] Add deterministic tests: caller cancellation/expired deadline doesn't erase
  work;16entries plus clean17th denial;4waiters plus clean5th denial; repeated100
  normal turns retire without history growth; old handles cannot revive; queued
  old task callbacks cannot fault resumed driver; actual owner exit faults even at
  zero; callback rejection faults; foreign loop/thread rejects; suspend/close from
  a new task succeeds after native close. Use Events, no sleeps as proof.
- [x] Run registry suite, Ruff/format on2files and strict mypy source. Report exact
  RED/GREEN/static results and freeze for independent spec/quality review.

### Task 2: Coordinator/session consumer and durable pre-reserve regression

**Files:** Modify services/sessions/turn_coordinator.py and manager.py under
apps/core/src/tuntun_core; create tests/integration/test_provider_operation_drain.py
and tests/integration/budget/test_provider_operation_budget_drain.py. Report
.superpowers/sdd/provider-operation-drain-task-2-report.md.

- [x] First record behavioral RED with actual coordinator/AttemptRunner/real
  BudgetGuard, private SQLCipher UoW and synthetic physical port. Gate first actual
  reserve commit/exit while runner has no registered reservation/task; cancel turn
  and prove scan currently precedes producer terminal. Keep original UoW/runner
  identities; Events release/real task joins in finally. Assert durable row/binding
  and scan order, not only task counts. Initially test uses current constructors;
  add new explicit tracker arguments after Task1 API exists.
- [x] Extend coordinator constructor operations optional, exact authority pairing,
  start household_id optional (required with tracker), binding/drain lifecycle and
  require_operation_join_allowed. Manager passes household for tracked fresh and
  deferred start, checks original requester before owned finish/cancel paths.

```python
self.require_operation_join_allowed(turn_id)
drain = self._operations.seal_turn(self._operation_binding)
self._operation_drain = drain
self._state = CoordinatorState.CANCELLING
```

Preserve untracked legacy behavior; call no new drain method under lock that waits.
After actual registered-task join, await drain using loop.time()+tracked timeout;
require_drained immediately before budget task spawn. Any drain fault/timeout
skips reconciliation and latches SAFETY_BLOCKED with content-free code. Retire
healthy sealed empty binding before IDLE release. Recovery reuses sealed binding.
- [x] Add actual session regressions for normal finish, original requester direct/
  manager self-join including existing operation, blocked drain, cancelled waiter,
  timeout and recovery after true completion, wrong authority/household and native
  stale deferred behavior. Complete SQL test once runner integration is present;
  cancellation during genuine UoW must not lose the committed row from scan.
- [x] Run new suites plus test_turn_cancellation.py, test_session_exclusivity.py,
  test_native_session_admission.py, test_native_session_admission_queue.py and old
  budget/test_turn_cancellation_drain.py; Ruff/format ownedfiles/strict2sources.
  Freeze exact task packet and independently review spec/quality.

### Task 3: Actual AttemptRunner lexical and stream lifetime

**Files:** Modify apps/core/src/tuntun_core/services/providers/attempts.py; create
tests/integration/providers/test_attempt_operation_lifetime.py. Report
.superpowers/sdd/provider-operation-drain-task-3-report.md.

- [x] Write deterministic actual-runner RED holding preauthorization, retry delay
  and terminal settlement, with real tracker drain. Use existing RecordingBudget/
  RecordingRouteAuthorizer only for scheduling; SQL proof belongs Task2. Preserve
  originals in actual OutputPipeline stream migration/explicit close assertions.
- [x] Add exact optional operations constructor and private lexical context helper.
  Resolve template binding/enter after pure validation before firstawait; finally
  finish_body. Keep one lease through retries and check require_active at each
  retry entry. Indent the actual body rather than introduce unowned forwarding.

```python
with self._operation(template) as operation:
    # Existing attempt loop and joined terminal effects stay in this region.
    if operation is not None:
        operation.require_active()
```

At both real stream yields:

```python
if operation is not None:
    operation.suspend_body()
try:
    yield chunk
finally:
    if operation is not None:
        operation.resume_body()
```

Outer payload error handler stays outside this yield's finally, ensuring cleanup
is driven by the resumed real task. Mark private source close unproven immediately
after invoke returns and proven only after actual close_streams succeeds. Any
exceptional escape with unproven acquired source faults tracker before body finish,
including rejected cleanup task creation. Do not fault merely for accounted
completion callback failure after source close. Preserve all original exceptions.
- [x] Verify actual pre-reserve, retry, settlement, caller-remains-live, stream
  driver migration, suspended unclosed stream, neverstarted generator, repeated
  cancellation, closefailure and taskfactoryrejection. All five existing provider
  runner/pipeline suites must pass. Ruff/format2 and strict attempts mypy; freeze
  and independently review, no changes to accepted helper/pipeline without evidence.

### Task 4: All production factories and integrated acceptance

**Files:** Modify apps/core/src/tuntun_core/bootstrap/container.py,
bootstrap/installed_live_cloud_production.py, adapters/openai/poc_voice.py;
extend tests/integration/identity/test_production_container_wiring.py,
tests/unit/poc/test_openai_poc_voice.py, tests/integration/test_installed_guest_ptt_offline.py
and tests/integration/api/test_guest_bootstrap.py only where required to prove
production identity and preserve explicit legacy-fixture omissions. Root docs/ledger/handoff.

- [x] Write production composition RED for one shared nonNone tracker in both
  privacy-enabled and ordinary ProductionContainer. Assert actual detached-Qwen,
  coordinator, search reasoner and installed per-turn factory/runner identity.
- [x] Construct tracker beside authority selection; pass explicit CoreContainer
  operations field/slot, Qwen builder, coordinator, search runner and installed
  factory dependency. Actual production never omits it. Legacy isolated fixtures
  can omit operations explicitly. Unknown/inactive turns reject before reserve;
  do not auto-admit Qwen or add cancellation owner. Test genuine admitted caller.
- [x] Run root integrated new suites + five provider suites, native/session,
  SQLlivevoice/installedguest, OpenAI/installed factory, production container and
  controlled-search composition regressions. Persist unique JUnit; run Ruff/format
  on exact changedPython and strict mypy changedsources/full diffcheck. No task
  source changes during final gate. Resolve task and fresh final integrated review.
- [x] Verify exact reviewed hashes/392baseline with scoped overlaps, close only
  accepted checkboxes, record remaining PTT/search/global/home/fullPhase1 work.
  Leave Git untouched and full goal active.
