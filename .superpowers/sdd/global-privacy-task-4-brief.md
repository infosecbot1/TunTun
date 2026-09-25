# Global Privacy — Task 4 Brief

## Global Constraints

- Follow `docs/superpowers/specs/2026-09-21-global-privacy-reconciliation-design.md`.
- Existing Python 3.12, asyncio, native privacy authority, SQLCipher, pytest, Ruff and mypy only.
- No Git writes, installs, new dependencies, network, browser, listeners, SSH, VPN, Reachy hardware, paid providers, recording, installed databases, Keychain, credentials or commissioning.
- All edits use apply_patch; among the existing 430 dirty paths, change only assigned task overlaps and preserve every other path and all existing baseline artifacts.
- No native/reopen semantics, public BudgetPort, durable receipt schema or database schema changes.
- No production auto-enablement; native-unbound installed mode cannot issue usable scopes/proofs.
- Job effects retain 120 seconds; global effects retain 15 seconds; coordinator joins retain 1 second and budget reconciliation retains 2 seconds.
- Frozen operation_lifetime.py and its prerequisite tests are consumed, not edited by this plan.
- Audit/components remain independently started and retain their existing interfaces.
- Existing observe_closed work is implemented/frozen/task-reviewed; overall connected acceptance is HELD for the unexplained unchanged search cancellation timeout. Root may authorize individual tasks after the separately tracked prerequisite test-cleanup correction freezes. This does not accept the historical timing failure; its risk remains open for final qualification.
- Commands below run from the worktree root using its existing `.venv`; they are future verification instructions, not results. No commits/staging/push/PR steps apply.
- Root captures fresh `.superpowers/sdd/global-privacy-baseline.sha256` after the prerequisite test-cleanup fix freezes using expanded `--untracked-files=all` inventory. 430 was the pre-design count; do not overwrite the existing 426-path manifest or infer a current count from it.


### Task 4: Actual worker scope plumbing, independent effects and final credit

**Files:** Modify `apps/core/src/tuntun_core/workers/privacy_post_response_worker.py`,
`tests/unit/privacy/test_post_response_worker_supervisor.py`,
`tests/e2e/test_privacy_interrupt.py`,
`tests/integration/privacy/test_post_response_audit_replay.py`,
`tests/integration/faults/state_boundary_support.py`.

**Consumes:** Task 1 boundary methods; Task 2/3 scoped method contracts (explicit
worker test doubles may implement these without production adapter construction).
**Produces:** required worker constructor `reconciliation_boundary=`,
`_start_and_collect(operations, *, deadline: float, noncancelable=frozenset(), drain_cancelled=frozenset(),
preserve_noncancelable=None)` retaining its existing typed return and existing
callback type; `_GlobalPrivacyAttempt(receipt: PrivacyRecoveryReceipt,
observation: PrivacyAuthorityObservation)` and four-part cache keys.
No process/global public wrapper signature change.

- [ ] First add RED genuine behavioral tests to existing supervisor tests for a
  native gate reopening/reclosing after effects start and for duplicate concurrent
  global invocation credit. Before signature migration these fail because worker
  returns success/counts under stale scope. Assert final count zero and retry entry
  retained for stale native; duplicate invocation yields only one credited return.
- [ ] Run `.venv/bin/pytest -q tests/unit/privacy/test_post_response_worker_supervisor.py -k 'global and (stale or concurrent)'`
  with exact added test names recorded in report; ensure tests are collected.
- [ ] Require boundary and authority identity in constructor; prepend preflight
  to process before all cache/claim/wrapper work and to global entry before effects.
  Capture job observation after pending_components; ordinary shape/acquisition
  errors become None. Do not catch BaseException. Snapshot once, never recapture
  newer native closure after a failed observation.

```python
deadline = asyncio.get_running_loop().time() + self._job_timeout
scope = self._reconciliation_boundary.issue_scope(
    target=job, observation=observation, deadline=deadline,
)
operations["budget"] = lambda: self._budget.reconcile_open_once(
    job, idempotency_key=privacy_effect_idempotency_key(job.job_id, "budget"), scope=scope,
)
```

  Repeat required keyword for transport and both global calls. All factories start
  even if scope is unusable or another factory raises. Keep audit/components APIs.
- [ ] Replace duration collection with keyword deadline and remaining loop time:

```python
done, pending = await asyncio.wait(
    set(tasks.values()),
    timeout=max(0.0, deadline - asyncio.get_running_loop().time()),
)
```

  Preserve `_owned_tasks`, cancellation handling, adopted Reachy, heartbeat and
  repository cleanup ownership. Before scheduling a transport/budget marker call,
  call `boundary.require_current(scope)` in that effect's try block. Other effect
  markers must still be attempted when it fails.
- [ ] Store exact observation/receipt attempt values; prune stale full observations
  with orphan adoption. Derive keys `(source, epoch, generation, raw_word)`. Validate
  exact global closed observation and authority identity before creating receipt;
  scope deadline is one loop-time + global timeout before factories. Final credit:

```python
try:
    if self._global_attempts.get(attempt_key) is not attempt:
        raise RuntimeError("privacy_global_attempt_consumed")
    if attempt.receipt is not scope.target or attempt.observation != scope.observation:
        raise RuntimeError("privacy_global_attempt_scope_mismatch")
    self._reconciliation_boundary.require_current(scope)
except (RuntimeError, PermissionError, TimeoutError, TypeError, ValueError) as error:
    raise PrivacyEffectBatchError("privacy_global_sweep_partial:scope") from error
self._global_attempts.pop(attempt_key)
self.global_sweep_count += 1
if source == "startup_recovery":
    self.startup_global_sweep_count += 1
return receipt
```

  No await in this final block. Retries mint new scope while preserving old task
  scope and receipt key, with no transport/budget success cache.
- [ ] Migrate all four worker fixture builders and every direct collection test.
  `EffectPort`, `MismatchingEffectPort`, `_PrivacyEffectPort`, `_SyntheticOtherEffect`
  and state-boundary nested effect methods require `scope` keyword. Split AuditPort
  and aliases into scope-free shared receipt helpers; do not pass fake None scopes
  through a now-required adapter. StaticAuthority returns exact
  PrivacyAuthorityObservation with valid raw bits. Test-only boundary explicitly
  checks selected scope without claiming database coverage; it is not accepted by
  concrete adapters. Cache assertions use `.receipt` on attempt values.
- [ ] Add tests for producing original caller while OPEN (including completed-cache
  shortcut), snapshot exception/OPEN/unhealthy tracker with independent audit and
  component marks, old job/new epoch, malformed raw state, foreign authority,
  ManualClock=100 vs actual loop deadline, timeout child retaining original scope,
  retry fresh scope with same effect IDs, final no-await stale check and marker
  transaction historical limitation. Join all gate owners in finally.
- [ ] GREEN:
  `.venv/bin/pytest -q tests/unit/privacy/test_post_response_worker_supervisor.py tests/e2e/test_privacy_interrupt.py tests/integration/privacy/test_post_response_audit_replay.py`.
  Production-backed fault scenarios wait for Task 5's builder migration; Task 4
  verifies state_boundary_support through its worker-only scenarios.
  Ruff owned files; independent reviewer checks all four scope call sites and that
  audit independence isn't hidden by a permissive default fixture argument.


## Execution and report contract

Review correction ownership update2026-09-21: also create only
tests/fixtures/privacy_worker_boundary.py to share duplicated worker-only fixture
scope validation. Read global-privacy-task-4-fix-v1-brief.md and review-v1 for the
bounded cleanup/factoring/explicit-new-epoch correction. Runtime ownership unchanged.

Do not discover, list, or kill OS processes. Track and poll exact tool-provided
process/session handles only; no process-list fallback for cleanup verification.

This extracted brief is not task authorization; wait for root dispatch. Work only the paths named in this task. TDD applies to new behavior, with genuine failing behavior/API invocation and honest first-green reporting where prior accepted tasks already implement a requirement. Never fabricate RED by weakening production. Use apply_patch; preserve other agents' work and all baseline artifacts. Source ownership expansion requires root coordination. Do not commit, stage, install or access live systems.

Write `.superpowers/sdd/global-privacy-task-4-report.md` with actual RED/GREEN commands/results, test selectors and warnings, files/hashes, self-review findings, unresolved concerns and terminal/live handle status. Rerun the named covering tests after fixes. Freeze owned files before reporting; return concise DONE/DONE_WITH_CONCERNS/BLOCKED/NEEDS_CONTEXT and report path. The root owns independent review and cross-task acceptance. Original historical search timing risk remains separately open.
