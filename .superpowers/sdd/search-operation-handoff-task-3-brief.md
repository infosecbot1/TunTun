# Search operation handoff — Task3 brief

Read this first; these are your exact requirements. Constructor kwargs are
frozen and implemented; Task1 lifecycle body is still in progress. Own only your
assigned files and report. Do not change Task1 files; report missing behavior to
root. Work in parallel on your independent wiring/witnesses; final covering runs
need the frozen dependency. No commits/external operations. Read the fixture-map
and complete selected spec for actual scope before implementation.

## Global Constraints

- No Git writes, installs/dependencies, network/listeners/browser/SSH/VPN/Reachy, provider calls, recording, installed DB/Keychain/credentials or commissioning.
- Existing offline tools and private synthetic boundaries only. Preserve the417 dirty paths captured by search-operation-handoff-baseline.json, except assigned overlaps.
- The existing SessionManager, TurnCoordinator, privacy tracker and cancellation owners remain authoritative.
- No new admission, native permit refresh/capture, context lease or authority from caller UUIDs.
- Production has no optional untracked mode; the two direct test constructors must explicitly supply real admitted tracking fixtures.
- No record, lease, private signal or Task enters public DTOs, graph state/checkpoints, route persistence or external APIs.
- Never join/retain the enclosing engine/caller as a synthetic search child.
- Do not extend coordinator/engine deadlines or auto-reopen a blocked turn.
- Route close returning is not worker-drain proof; no second reconciler or global wait_all.
- Full Phase1, global worker/transport privacy, enrollment and home readiness remain open.

Spec: `docs/superpowers/specs/2026-09-21-search-operation-handoff-design.md`.
Main-read evidence inputs are the scratch root-notes, state-contract-input
(including superseding terminal-close addendum), and fixture-map under the same
search-operation-handoff prefix. Use their actual source paths and fixture
adapters; no speculative production seam is required.


### Task 3: Real late SQL reservation and reconciliation witness

**Files:** Create `tests/integration/search/test_search_operation_budget_drain.py`.
No production edit is preassigned; report a proven source gap to root if found.
**Consumes:** actual Task1 façade, existing production policy/persistence/lifecycle,
real BudgetGuard/AsyncUnitOfWork, actual wrapper and manager/coordinator.
**Produces:** causal durable evidence for reserve-commit cancellation, not a new
budget owner or outbox completion contract.
**Report:** `.superpowers/sdd/search-operation-handoff-task-3-report.md`.

- [ ] Use exact fixture-map construction: provider_routes/budget pytest plugins,
  real BudgetGuard, SearchBudgetService, WebModePolicy, SqlSearchRouteAuthorizations,
  production _SqlSearchRoutePersistence and SearchRouteTurnLifecycle. Register
  `search_route_revocation` CommitSignalProbe before the first UoW. Clock/consent
  witnesses must agree. No provider call should be reached.

- [ ] Gate the actual synchronous UnitOfWork.commit for the web_search reservation
  transaction (not an earlier completed-audio claim). Use the fixture-map's exact
  request/attempt/category query and independent threading.Event, with bounded
  failure cleanup. ObservedBudget delegates reserve/release/reconcile and records
  both commit-worker completion and actual guard/UoW exit in finally.

  ```python
  await entered.wait()
  cancellation = asyncio.create_task(sessions.cancel(turn.turn_id, "privacy"))
  await join_entered.wait()  # forwarding original coordinator join boundary
  assert not worker_terminal.is_set() and not reserve_terminal.is_set()
  assert not budget.scans_after_terminal and not cancellation.done()
  assert not provider_invocations and not public_run.done()
  allow_commit.set()
  await cancellation
  output = await public_run
  assert output.outcome == "cancelled"
  ```

  Use the actual contract wrapper/linear engine so existing coordinator cancellation
  reaches its tracked execute Task; no extra production canceller or manual work
  cancellation to make success pass. A forwarding join observer must call original.
  Do not issue another UoW while the deliberate transaction lock is held.

- [ ] Query exact recorded request/attempt after terminal release. Reuse
  `_durable_state`; require released/finished, canonical BudgetTurnBindingV1 for
  household/turn/request/attempt, zero provider_calls and cost_ledger, no late
  search route for this turn, idle manager/coordinator, zero tracked attempts.
  Reconcile again through actual guard; require empty result and identical state.
  This window commits reserve before any route exists: explicitly distinguish
  coordinator reconciliation from final route scanning/outbox completion.
  Keep Task1 direct drain tests, because a tracked wrapper alone can hide an
  absent search lease even when this SQL scenario passes.

- [ ] Validate RED against actual pre-handoff source if the new contract makes
  this composed witness already pass: report that as an existing composition
  control, not fabricated RED. Add a direct-façade unregistered reserve variant
  using the existing real cancellation/drain pattern when necessary to demonstrate
  that missing pre-reserve coverage permits early reconciliation. The gate must
  hold the actual worker and record actual scans, not merely call counts.
  Use isolated in-memory source loading or the preserved before-files only for
  an explicit negative control; never overwrite another agent's working sources.

- [ ] Run new SQL suite plus search_budget, search_route_persistence,
  search_revocation, provider_operation_budget_drain and turn_cancellation_drain;
  Ruff/format owned test and full diffcheck. Report exact evidence/hashes and get
  independent review. Release every gate, join all test/application owners and
  UoW workers before fixture DB teardown, including failure paths.


