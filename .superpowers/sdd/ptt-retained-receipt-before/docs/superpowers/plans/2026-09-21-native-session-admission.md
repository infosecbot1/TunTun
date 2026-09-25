# Native Session Admission Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Fence real fresh/deferred session admission with its original native
privacy permit without losing actual cleanup ownership after a rejected start.

**Architecture:** The exact coordinator owns the native-store binding; its exact
manager derives that store and captures per-request permits before awaits. Existing
retained cancellation owners clean unpublished starts outside admission locks.

**Tech Stack:** Existing Python/asyncio, native privacy word, pytest, private
SQLCipher fixtures, Ruff and mypy; no new dependencies.

## Global Constraints

- No Git writes, dependency changes, live network/listeners/browser/SSH/VPN/Reachy/provider operations, real credentials, installed database or commissioning are authorized.
- Use existing offline tools and private synthetic SQLCipher/native-authority fixtures. Preserve prior dirty work.
- Missing, foreign, closed or stale permits raise `PermissionError("route_invalidated:privacy")` at the configured coordinator boundary.
- Add `privacy_blocked` to `SessionRejected.reason` with `retry_after_ms=None`.
- Promotion uses the original permit, never a refreshed one.
- No cancellation or registry drain may execute under the manager lock, including with an eager task factory.
- Completion means this admission repair is accepted SOURCE/OFFLINE only.

## Execution and ownership

Baseline prefix `privacy-session-fence`, 378 prior dirty paths. Task 1 owns only
coordinator/manager and its new direct/fault integration tests. Root Task 1B owns
`tests/integration/test_native_session_admission_queue.py`, the complementary
lock-wait/deferred/coalescing regression matrix from Task 1 Step 4, to execute in
parallel without shared-file edits. It imports only the native test authority/
coordinator helpers and existing gated Reachy fixture. Task 2 (root) owns container,
existing production-wiring test and existing SQL voice-session test. Task 2 writes
behavioral tests before Task 1 source changes and waits for its interface before
production wiring. Existing prior changes are included in baseline snapshots, not
silently replaced. Use apply_patch for manual changes. Freeze each task with the
existing incremental artifact helper, not a whole-branch diff.

### Task 1: Native fresh/deferred admission and rejected-start cleanup

**Files:**
- Modify: `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py`
- Modify: `apps/core/src/tuntun_core/services/sessions/manager.py`
- Create: `tests/integration/test_native_session_admission.py`
- Create (root Task 1B): `tests/integration/test_native_session_admission_queue.py`

**Interfaces:**
- Add `TurnCoordinator(..., *, privacy_authority: PrivacyAuthorityStore | None = None)`.
- Add read-only `TurnCoordinator.privacy_authority` property.
- Extend `start(self, turn_id: UUID, *, privacy_permit: RoutePrivacyPermit | None = None) -> None`.
- Preserve `SessionManager(coordinator)`; it derives the exact coordinator's store.
- Use existing `capture_privacy_permit`, `RoutePrivacyPermit.require_current`,
  `_spawn_operation` and actual coordinator.cancel. No tracker API is introduced.

- [x] **Step 1: Establish behavioral RED before production changes.**

Use actual native authority and actual manager/coordinator, with fake Reachy/budget
only. Before the new constructor exists a fixture may attach `_privacy_authority`
to the existing exact coordinator solely to demonstrate ignored native closure;
replace that transitional fixture with the real constructor once implemented.

```python
authority = PrivacyAuthorityStore(uuid4())
coordinator = TurnCoordinator(budget, reachy, clock)
coordinator._privacy_authority = authority  # RED-only setup, remove for GREEN
manager = SessionManager(coordinator)
authority.close_and_capture()
with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
    await manager.open(household_id, turn_id)
assert manager.active is None
assert coordinator.active_turn_id() is None
```

Run `.venv/bin/pytest tests/integration/test_native_session_admission.py -q --tb=short`;
expect admission-does-not-reject failure, not an import or fixture error. Ensure any
unexpected admitted turn is cancelled in finally so the RED itself leaves no work.

- [x] **Step 2: Implement the publication fences with the existing native API.**

The coordinator's in-lock last check has this logic:

```python
if self._privacy_authority is None:
    if privacy_permit is not None:
        raise PermissionError("route_invalidated:privacy")
else:
    if (type(privacy_permit) is not RoutePrivacyPermit
            or privacy_permit.authority is not self._privacy_authority):
        raise PermissionError("route_invalidated:privacy")
    privacy_permit.require_current()
self._active = turn_id
self._state = CoordinatorState.ACTIVE
```

The manager captures before acquiring its lock and passes/rechecks that same object:

```python
permit = capture_privacy_permit(self._coordinator.privacy_authority)
# Existing manager lock and busy/context checks remain.
if self._coordinator.privacy_authority is None:
    await self._coordinator.start(turn_id)
else:
    await self._coordinator.start(turn_id, privacy_permit=permit)
if permit is not None:
    permit.require_current()
# Publish admission/context maps without an intervening await.
```

Translate only the native permission denial to typed SessionRejected. Preserve
existing busy/safety semantics and no-authority fixture behavior. If the post-start
check fails, raise a private `_RejectedStart(turn_id)` signal out of the lock rather
than publishing manager state. A private helper may centralize this start/check
sequence for fresh and deferred callers to avoid duplicated control flow.

- [x] **Step 3: Retain deferred permits and own rejected-start cancellation.**

Add `_deferred_privacy_permit`; clear it with both existing deferred fields. Queue
captures before lock, checks before publication; promote never captures. A stale
pre-start permit clears/returns None. A post-start failure clears/raises the private
signal. Catch the signal outside the manager lock in all four callers: open,
admit_deferred_if_safe, _finish_and_finalize, _cancel_and_finalize.

The cleanup helper executes only outside that lock:

```python
try:
    self._spawn_operation(
        turn_id, "cancel",
        lambda: self._coordinator.cancel(turn_id, "privacy"),
        name=f"session_rejected_start:{turn_id}",
    )
except BaseException:
    await self._coordinator.cancel(turn_id, "privacy")
```

Reuse observation/fallback ownership; contain and record cleanup failures without
manufacturing safe release or overriding the successful predecessor result. The
original fresh request still reports privacy_blocked. A retained cleanup task must
not be cancellable by the original caller. Check actual behavior under repeated
caller cancellation and operation-capacity fallback; refine helper only as required
to preserve the coordinator's existing shielded barrier ownership.

The direct fallback must defer caller cancellation while the exact coordinator turn
is still ACTIVE and no barrier owns cleanup: retry coordinator.cancel after each
CancelledError in that state. Once cancellation/failure/release ownership is
published, propagate remembered caller cancellation. Do not add another task owner
or retention set to bypass the bounded manager operation inventory. Deterministic
capacity/both-factories-unavailable tests gate the coordinator lock, cancel the
request repeatedly, then release the lock before awaiting the deferred cancellation.

- [x] **Step 4: Exercise deterministic race/fault regressions and freeze.**

Add tests with Event-gated manager/coordinator locks for capture-before-wait,
close/reopen staleness, independently fresh request success, exact authority identity,
missing permit, direct closed start, queue-close and queue-close/reopen for finish,
cancel, explicit promotion and fresh-open promotion. Assert no manager context
publication for rejected starts. Wrap the exact coordinator.start to close native
authority synchronously after it succeeds, proving its manager's final check and
actual retained cancellation. Exercise caller cancellation, task factory fallback,
capacity fallback, physical safety failure, and prevention of overtaking by a new
open. Non-wake False and unchanged first-wake coalescing remain covered.

Run focused new tests while iterating; final covering command:
`.venv/bin/pytest tests/integration/test_native_session_admission.py tests/integration/test_native_session_admission_queue.py tests/integration/test_session_exclusivity.py tests/integration/test_turn_cancellation.py tests/integration/test_turn_lifecycle.py -q --tb=short`.
Run Ruff check/format on all four files and strict mypy on both changed sources.
Write `.superpowers/sdd/privacy-session-fence-task-1-report.md` with exact RED/GREEN,
commands, terminal output, changed paths and concerns. No commit. Freeze source for
an independent task review using the unique task-1-v1 packet.

### Task 2: Real production binding and SQL session boundary

**Files:**
- Modify: `apps/core/src/tuntun_core/bootstrap/container.py`
- Modify: `tests/integration/identity/test_production_container_wiring.py`
- Modify: `tests/integration/test_live_voice_sql_sessions.py`

**Interfaces:** Task 1 exact optional coordinator authority, derived manager store,
typed native denial; existing `_build_privacy_enabled_production` fixture and real
SQL-backed GuestVoiceSessionService factory.

- [x] **Step 1: Add actual production and durable behavioral RED.**

In the existing private production-container fixture, native-close the exact
production.privacy_post_response.authority then call the actual session manager;
assert privacy_blocked and no active coordinator turn. Do not replace manager/start
or native word with mocks. Release an unexpectedly admitted turn in finally.

In the actual SQL voice fixture, bind real authority, close it before Guest open,
assert rejection and query real durable session storage to prove no active session
survives and no manager admission/context is published. Inspect SQL session factory
ordering: if durable creation precedes manager admission, verify existing cleanup's
actual terminal state rather than asserting that no row was ever inserted.

Run the named new tests before Task 1 production changes. Record behavior failure.

- [x] **Step 2: Pass the actual native authority to the actual coordinator.**

```python
turn_coordinator = TurnCoordinator(
    core.budget_guard,
    reachy_runtime,
    clock,
    privacy_authority=privacy_authority,
)
```

Assert object identity between coordinator property and the already shared native
store. Preserve None when the existing composition has no native authority; do not
enable adapters or change creation/start order. Add foreign/missing/stale native
coverage via Task 1, and real Guest SQL failed-open/reopen/fresh-context coverage
here. No live transport/credentials.

- [x] **Step 3: Cover, freeze and independently review.**

Run `.venv/bin/pytest tests/integration/identity/test_production_container_wiring.py tests/integration/test_live_voice_sql_sessions.py tests/integration/test_installed_guest_context_lifecycle.py -q --tb=short` plus Ruff check/format for three files and strict container mypy.
Write `.superpowers/sdd/privacy-session-fence-task-2-report.md`, freeze task-2-v1,
and obtain independent spec/quality review. No commit.

### Task 3: Integrated verification and acceptance

**Files:** This spec/plan, ignored verification/review/checkpoint artifacts, existing
progress ledger and outer recovery handoff. No new product scope.

- [x] Run combined all Task 1/2 suites plus `tests/integration/api/test_guest_bootstrap.py`,
  `tests/unit/poc/test_openai_poc_voice.py`, `tests/integration/providers/test_native_privacy_routes.py`,
  `tests/e2e/test_privacy_interrupt.py`, and `tests/integration/budget/test_turn_cancellation_drain.py`.
  Persist JUnit; inspect terminal command result and test counts. Run all seven-file
  Ruff/format, three-source strict mypy and diff check.
- [x] Resolve each task-review finding and unchanged-owner obligation; obtain fresh
  integrated review of exact seven-source/test plus two-doc incremental packet.
- [x] Verify all accepted hashes and 378-path baseline preservation; only planned
  overlaps may differ. HEAD/index remain unchanged. Close acceptance checkboxes only
  after evidence, record source/offline scope, leave the full Phase 1 goal active.
