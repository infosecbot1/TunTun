# Provider-free guest context admission implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.

**Goal:** Allow local guest consent before physical turn creation without weakening voice safety.
**Architecture:** SqlGuestVoiceSessions owns a durable context independently of physical turns; installed admission uses that context lifecycle.
**Tech Stack:** Python 3.12, SQLCipher/head, asyncio, pytest, existing .venv.

## Global Constraints

- Keep SessionManager, TurnCoordinator and ReachyLivePttSafetyAuthority unchanged.
- No production fake bridge/safety receipt, unbound Stop bypass or recovery-based clearing. Synthetic bridge receipts are permitted only at the external boundary of actual-voice tests, never to admit the local consent context.
- All real voice turns retain normal manager/coordinator and bridge-bound safety checks.
- Abort writes cancelled; successful context close writes closed.
- Exact household/device/context receipt bindings, purpose ordering and freshness remain.
- Own commit-race cleanup using _durable_active before commit, even if _opened_once is false.
- Bind pre-publication abort to staged opened_at and initial last_activity_at plus exact scope/state; preserve a differently stamped replacement row after rollback.
- Only this wrapper's active physical turn or exact context blocks its SQL abort/close; unrelated manager activity must not strand the owned context.
- Do not adopt, overwrite or terminalize an existing foreign session row.
- Preserve primary errors/cancellation and observe owned cleanup to completion.
- No public wire/schema/provider policy/dependency or installed state changes.
- Existing .venv only; synthetic temporary SQLCipher/keys allowed.
- No network, listeners, hardware, Keychain, real DB/secrets/provider calls, installs, staging, commits or other git mutations.
- Preserve all existing dirty work.

## Task 1: Separate SQL guest context from physical voice turn

**Files:**
- Modify `apps/core/src/tuntun_core/bootstrap/live_voice.py`
- Modify `apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py`
- Modify `tests/unit/poc/test_installed_live_cloud_admission.py`
- Create `tests/integration/test_installed_guest_context_lifecycle.py`
- If a shared test helper is unavoidable, ask root before widening file ownership.
- Report `.superpowers/sdd/ptt-guest-context-task-1-report.md`.

**Interfaces:**

```python
@dataclass(frozen=True, slots=True)
class GuestVoiceContextAdmission:
    household_id: UUID
    device_id: UUID
    context_session_id: UUID
    # Validate all fields as exact nonzero UUID in __post_init__.

async def SqlGuestVoiceSessions.open_context(
    self, household_id: UUID, *, context_session_id: UUID
) -> GuestVoiceContextAdmission: ...

async def SqlGuestVoiceSessions.abort_context(self) -> None: ...
```

Keep open(turn), finish(turn), cancel(turn) and close_context signatures unchanged.
Store a boolean _manager_context_opened initialized False, set immediately after
successful manager.open. Use it when deciding whether manager.end_context_session
is required. Preserve handling of existing callers that go straight to open(turn).

- [x] Read the SQLCipher reproduction and existing guest-session tests. Add a
  fully migrated temporary SQLCipher fixture local to the new integration module.
  Reuse production create_sqlcipher_engine and migration head, fixture-only keys,
  and real SessionManager, TurnCoordinator and ReachyLivePttSafetyAuthority. Use
  in-memory budget and local disclosure input only. Do not use the global
  mislabeled SQLite fixture or stub physical safety/turn manager methods.
- [x] Add a failing regression calling real InstalledGuestLiveAdmissionService and
  SqlGuestVoiceSessions with valid guest consent. Use real SQL disclosure writer,
  GuestSessionConsentService and GuestCloudConsentBootstrapService; use their
  existing test fixtures as patterns, with only human input/response substituted.
  Assert no physical turn/safety block and three durable purpose consent receipts.
  Run before implementation; record the expected current ceremony failure.
- [x] Add GuestVoiceContextAdmission and open_context. Bind scope, reject closed/
  already-open wrapper and busy manager, call _open_or_touch_durable(allow_existing=False).
  On failed/cancelled commit, observe an owned context-only abort if _durable_active
  is True, set terminal state and preserve the original failure. On success set
  _opened_once/_durable_active and return the exact scoped admission; no manager.open.
- [x] Add abort_context and refactor close_context only enough to share safe SQL
  terminalization. Reject this wrapper's active physical turn or exact context,
  but allow SQL cleanup while an unrelated manager context is active.
  Abort must terminalize an owned
  row even before _opened_once was published; unknown/foreign rows must not be
  touched. Before a real turn, skip unknown-manager context end; after real turn,
  retain normal handler notification/end behavior.
- [x] Update InstalledGuestLiveAdmissionService protocol validation to require
  open_context/abort_context as well as ordinary turn/session methods. Replace
  ceremony open/finish/cancel with:

```python
context_admission = await sessions.open_context(
    context.household_id, context_session_id=context.context_session_id
)
opened = True
# Validate exact GuestVoiceContextAdmission household/device/context bindings.
# Keep actual collector, consent call and _require_consent_result unchanged.
# On failure after open:
await sessions.abort_context()
```

  Remove ceremony_turn_id_factory and its obsolete validation/storage; retain
  _require_generated_uuid because the separate Reachy ceremony adapter uses it.
  Failed-admission cleanup remains shielded/joined and sanitizes error details.
- [x] Update affected unit tests to the context-only contract; retain declined,
  revoked, timeout, cancellation, process-control and cleanup failure coverage.
  Replace the obsolete incomplete-turn-finish case with malformed context binding
  and incomplete/invalid abort result checks. Assert no turn methods called.
- [x] Extend real SQLCipher tests for declined consent, cancellation after durable
  commit but before open returns (event-gated real commit wrapper), scope mismatch,
  existing-row and differently stamped post-rollback replacement preservation,
  cleanup with an unrelated manager context active, owned-active-turn rejection,
  close before first voice, and normal first actual
  turn with synthetic in-memory bound bridge. Assert same durable context,
  coordinator idle after closure, handlers exactly once after actual voice, and
  actual unbound voice finish still fails. Ensure every test closes its UOW and
  engine and drains any event-gated task.
- [x] Run new module, existing test_live_voice_sql_sessions, installed admission/
  production/context/composer tests, and SessionManager/TurnCoordinator focused
  suites. Run scoped Ruff/format and strict mypy over the two changed production
  modules. Report inherited warnings/diagnostics explicitly.
- [x] Self-review and save exact RED/GREEN evidence. Root will inspect diff, request
  independent task review, rerun integrated scoped matrix and update checkpoint.
  No commits.

## Self-review

The requested guest SQL context is already the consent authority, while physical
turn authority is unchanged. New interfaces are internal to bootstrap and the
existing structural session port. No fake readiness or safety receipts are used
to manufacture a passed admission. This task is independent of the activation
comparison and physical turn cleanup repairs.
