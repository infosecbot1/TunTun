# Global Privacy — Task 5 Brief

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


### Task 5: Production composition and every build/probe migration

**Files:** Modify `apps/core/src/tuntun_core/bootstrap/container.py`,
`packages/testing/src/tuntun_testing/privacy_supervisor_probe.py`,
`tests/integration/identity/test_production_container_wiring.py`,
`tests/integration/providers/test_gateway_runtime_wiring.py`.

**Consumes:** Existing `core`, `reconciler`, `turn_coordinator`, `session_manager`;
Task 1 boundary factory, Task 2 concrete transport, Task 3 concrete budget, Task 4
required worker boundary. **Produces:** native-enabled runtime constructed with
those exact objects; disabled behavior unchanged; no prebuilt transport/budget
override arguments in build or its helper. Components/audit injection remains.

- [ ] Add RED native-enabled production wiring assertion with temporary factory:

```python
worker = container.privacy_post_response.worker
boundary = worker._reconciliation_boundary
assert type(worker._transport) is PrivacyTransportReconciliationAdapter
assert type(worker._budget) is PrivacyBudgetReconciliationAdapter
assert worker._transport._boundary is boundary
assert worker._budget._reconciliation_boundary is boundary
assert boundary._tracker is container.core.operations
assert boundary._guard is container.core.budget_guard
assert boundary._uow_factory is container.core.sqlcipher_uow_factory
assert boundary._reconciler is worker._budget._reconciler
assert boundary._sessions._coordinator is boundary._coordinator
```

  Native disabled cannot issue proof. Foreign pair construction fails. Real worker
  global call with zero rows actually enters SQL through this shared factory.
- [ ] Run `.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py -k privacy`.
  RED is old missing/default concrete composition, not unrelated live setup.
- [ ] Remove `privacy_transport_reconciler`/`privacy_budget_reconciler` from internal
  build and helper signatures and missing-adapter list. Move helper call below
  `session_manager = SessionManager(turn_coordinator)` and pass exact owners:

```python
boundary = PrivacyReconciliationBoundary.from_production_core(
    core=core, sessions=session_manager, coordinator=turn_coordinator, reconciler=reconciler,
)
transport = PrivacyTransportReconciliationAdapter(boundary)
budget = PrivacyBudgetReconciliationAdapter(
    core.budget_guard, reconciliation_boundary=boundary, reconciler=reconciler,
)
```

  Disabled helper returns None before boundary construction. Worker receives these
  concrete adapters and required boundary. Keep one existing expiry reconciler;
  do not create a second reconciler/Guard. Runtime helper now accepts `core`,
  `sessions`, `coordinator`, `reconciler` with the concrete types above.
- [ ] Remove build override arguments at exactly the two wiring fixture files and
  packages/testing privacy_supervisor_probe. Probe still injects synthetic audit
  and component/Reachy boundaries but now exercises real transport/budget. Remove
  only obsolete transport/budget probe branches; preserve unrelated audit behavior.
  Update missing-adapter tests to require components/audit, not the removed inputs.
  Variadic provider fixture stubs must no longer mask actual scoped wiring.
- [ ] Verify source migration with
  `rg -n 'privacy_transport_reconciler|privacy_budget_reconciler' apps tests packages scripts`.
  Expected: no live callers/definitions (documentation references may remain).
  Run `.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py tests/integration/providers/test_gateway_runtime_wiring.py tests/integration/faults/test_scenario_gate.py`.
  Synthetic tests only; do not execute external commissioning/probe programs.
  Ruff/mypy changed production modules; independent reviewer verifies the complete
  graph and unchanged disabled/native authority policy.


## Execution and report contract

Root sequencing update2026-09-21: after Task2 acceptance and existence of the
specified Task3/4 interfaces, Task5 source work may overlap their final testing/
reviews on disjoint files. Task5 acceptance still requires Tasks3/4 accepted.
This supersedes the old source-start dependency only; no contract or gate changes.
Read global-privacy-task-5-preflight.md for current root-verified source seams.

Do not discover, list, or kill OS processes. Track and poll exact tool-provided
process/session handles only; no process-list fallback for cleanup verification.

This extracted brief is not task authorization; wait for root dispatch. Work only the paths named in this task. TDD applies to new behavior, with genuine failing behavior/API invocation and honest first-green reporting where prior accepted tasks already implement a requirement. Never fabricate RED by weakening production. Use apply_patch; preserve other agents' work and all baseline artifacts. Source ownership expansion requires root coordination. Do not commit, stage, install or access live systems.

Write `.superpowers/sdd/global-privacy-task-5-report.md` with actual RED/GREEN commands/results, test selectors and warnings, files/hashes, self-review findings, unresolved concerns and terminal/live handle status. Rerun the named covering tests after fixes. Freeze owned files before reporting; return concise DONE/DONE_WITH_CONCERNS/BLOCKED/NEEDS_CONTEXT and report path. The root owns independent review and cross-task acceptance. Original historical search timing risk remains separately open.
