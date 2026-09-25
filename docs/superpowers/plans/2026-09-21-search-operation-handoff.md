# Controlled Search Operation Handoff Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Keep actual search preparation, reservation, cross-task plan handoff,
answer and required cleanup visible until terminal before session reconciliation.

**Architecture:** One private exact-admission record owns an existing tracker
lease. Producer quiescence permits suspended-body adoption by one shared cleanup
owner without joining engine callers; completed-provider metadata close stays
directly awaited. Existing production builder and both actual engines consume it.

**Tech Stack:** Existing Python3.12/asyncio, SQLCipher, pytest, Ruff, strict mypy.
No dependencies or live services.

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

## Ownership and order

Task1 owns façade/private lifecycle plus direct tests. After its constructor/API
freezes, Task2 owns production injection/LangGraph and engine tests;
Task3 owns the independent SQL cancellation witness. Tasks2/3 may run in parallel
with the remaining Task1 lifecycle implementation on disjoint files, using only
the frozen constructor and unchanged façade protocol. Their covering evidence and
connected acceptance must be refreshed after dependency source freezes. No worker
edits a predecessor's source without root assigning
the correction. Root owns docs, immutable baseline, final gate, review and audit.
No commits. Brief/report/diff/hash versions are unique scratch artifacts.

### Task 1: Actual façade ownership and private cleanup handoff

**Files:** Modify `apps/core/src/tuntun_core/services/search/workflow.py`;
create `apps/core/src/tuntun_core/services/search/operation_handoff.py`;
modify `tests/integration/search/test_controlled_search_workflow_composition.py`;
create `tests/integration/search/test_search_operation_handoff.py`.
**Consumes:** existing tracker/TurnBinding/OperationLease/SessionAdmission.
**Produces:** unchanged decide/answer/close_turn public protocol and required
constructor `operations: PrivacyOperationTracker`,
`resolve_admission: Callable[[UUID], SessionAdmission]`. Internal lifecycle helper
names are local to this task; do not expose another consumer API.
**Report:** `.superpowers/sdd/search-operation-handoff-task-1-report.md`.

- [x] Test missing/wrong constructor dependencies and exact resolver/admission
  validation, then add only required dependency storage. Update the two direct
  test constructors to provide an explicitly admitted tracker and SessionAdmission
  before calling the façade, never admission inside resolve_admission. Preserve
  every existing commitment, minimization, privacy, authority and citation assertion.
  Existing pending-plan tests must explicitly close their real lease after their
  assertions rather than relying on loop shutdown.

  ```python
  tracker = PrivacyOperationTracker(None)
  binding = tracker.admit_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID, permit=None)
  admission = SessionAdmission(HOUSEHOLD_ID, TURN_ID, context_session_id=SESSION_ID)
  def resolve_admission(turn_id):
      if turn_id != admission.turn_id:
          raise PermissionError("search_admission_unavailable")
      return admission
  # Pass tracker and this resolver to the actual fixture constructor.
  ```

- [x] Before implementing body ownership, capture a behavioral RED holding the
  existing actual authority provider at prepare. The real façade is the producer;
  a test-only forwarding prepare gate is not an alternate owner:

  ```python
  original_prepare = authority.prepare
  async def held_prepare(**kwargs):
      entered.set()
      try:
          await release.wait()
          return await original_prepare(**kwargs)
      finally:
          producer_terminal.set()
  work = asyncio.create_task(facade.decide(TURN_ID, _provider_context()))
  await entered.wait()
  drain = tracker.seal_turn(binding)
  with pytest.raises(RuntimeError, match="operation_pending"):
      drain.require_drained()
  assert not work.done() and not producer_terminal.is_set()
  ```

  Attach this forwarder through the constructor's existing authority_provider
  seam. In finally release gates, join work and actual close, then retire only a
  proven healthy terminal binding. Keep this witness separate from a wrapper's
  tracked Task: that outer Task alone can mask missing search lease coverage.
  Repeat gates at policy.decide, adapter_authorizer.authorize and actual
  TwoPassSearchOrchestrator.run to cover the whole producing path.

- [x] Implement one private exact-binding record with DECIDING/PENDING_PLAN/
  ANSWERING/CLEANING and compact terminal dispositions. Keep one current slot;
  duplicate decide on the same binding rejects even after fallback/success/failure.
  Different valid binding replaces only a terminal record. Before first await:

  ```python
  admission = resolve_admission(checked_turn_id)
  binding = operations.require_active_turn(
      household_id=admission.household_id, turn_id=checked_turn_id)
  lease = operations.enter(binding)
  # Publish the private DECIDING record before authority.prepare is awaited.
  ```

  Validate household/session/turn of prepared authority and route. Binding failures
  stay outside no-web downgrade catches. Keep existing business-policy fallbacks.
  On a planned result, publish the exact plan `is`, suspend and signal without
  await. On answer, validate plan/binding before consumption/resume, then require
  active. After each façade await/final publication, check closing/active before
  starting another stage. On success finish body before return without citations
  close. Test copied/equal/foreign/stale plans, concurrent answer and exact replay.

- [x] Implement producer-quiescent handoff and shared unfinished-lease cleanup.
  A producer failure performs this ordering, not a join on its enclosing Task:

  ```python
  primary = error
  record.closing = True
  # Ensure/publish the same cleanup operation that external close uses.
  record.lease.suspend_body()
  record.producer_quiescent.set_result(None)
  # Only now join shared cleanup; preserve primary after all required attempts.
  ```

  Private field names in this code are the required concepts, not an API outside
  the helper. Early route scan when producing, actual signal join, lease resume,
  final route scan, final citation close, then synchronous body/terminal release.
  Early error does not skip later attempts. Coalesce bounded turn/all citation
  scopes so narrow cancel cannot suppress wide stop. Record final unproven cleanup
  through CLEANUP_REQUEST_FAILED. Never recheck new-work admission for cleanup.

- [x] Give the actual shared Task a startup gate and captured benign BaseException
  result. Publish before release; preserve exact configured-factory invocation,
  trusted terminal observation and first waiter cancellation. On factory failure,
  cancel gate/close only CORO_CREATED wrappers, fail coverage, and allow one
  same-caller fallback after quiescence with driver identity and settlement in
  finally. Prestart cancellation follows the same failed fallback. No factory
  retry, PTT import, whole-method Task, global Task discovery or new canceller.
  Add direct witnesses for eager/custom rejection, prestart/internal/repeated
  cancellation, scalar failure, owner/fallback self-join and failing add_note.
  Record actual stage-level RED/GREEN. If an edge guard already existed when its
  detailed control was added, explicitly report that first-run GREEN rather than
  claiming a historical per-edge RED that was not observed.

- [x] Preserve terminal/retired direct close exactly as lifecycle work, with safe
  two-attempt error aggregation. No private terminal metadata task/cache. Hold old
  direct close across a genuinely admitted replacement using the same façade;
  verify the new record remains usable and unchanged. Add no-web/success/failure
  duplicate-decision controls and bounded repeated-turn turnover. A close before
  decide latches only an exact existing active binding; no binding creation.

- [x] Run focused RED/GREEN while iterating, then:

  ```sh
  .venv/bin/pytest -q tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py tests/unit/search tests/integration/search/test_two_pass_search.py tests/unit/privacy/test_operation_lifetime.py --junitxml=.superpowers/sdd/search-operation-handoff-task-1-covering.xml
  .venv/bin/ruff check apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py
  .venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py
  .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py
  git diff --check
  ```

  Report exact terminal outputs, failures, warnings, RED/GREEN and frozen hashes.
  Obtain independent Spec/Quality approval before connected acceptance.

### Task 2: Production injection and both actual engine boundaries

**Files:** Modify `apps/core/src/tuntun_core/bootstrap/container.py` and
`apps/core/src/tuntun_core/workflows/langgraph_adapter.py`; create
`tests/integration/search/test_search_operation_engine_handoff.py`; modify
`tests/integration/api/test_guest_bootstrap.py` for actual constructor wiring proof.
Modify `tests/integration/search/test_search_workflow_branching.py` only if a
specific existing expectation must reflect the narrow in-progress-close contract.
**Consumes:** frozen Task1 required dependencies/unchanged façade protocol.
**Produces:** actual installed builder wiring and verified real engine/wrapper
ownership. No new build_workflow/ContractConversationWorkflow interface.
**Report:** `.superpowers/sdd/search-operation-handoff-task-2-report.md`.

- [x] Add a production-builder identity assertion for exact self.core.operations
  and a synchronous resolver of the same SessionManager; missing/wrong turn must
  deny before prepare. Use the actual existing builder boundary, no substitute
  facade or alternate tracker. Existing
  `test_production_container_composes_controlled_search_runtime_and_installs_routes`
  in test_guest_bootstrap.py provides the actual compose_controlled_search seam,
  synthetic fixed-path identity/secret provider and no-listener composition.
  Change its _SearchCore.operations from None to a real tracker and connect that
  same tracker to the real coordinator wherever this admitted witness is used.
  Preserve provider_secrets.reads == [] and forbidden SQL/HEAD leaf assertions.
  The related first-pass-breaker constructor controls remain intact. Implement
  at its one production constructor:

  ```python
  def resolve_search_admission(turn_id: UUID) -> SessionAdmission:
      admission = sessions.active
      if admission is None or admission.turn_id != turn_id:
          raise PermissionError("search_admission_unavailable")
      return admission
  # sessions is the already-required real self.session_manager, captured once.
  # ControlledSearchWorkflow(..., operations=self.core.operations,
  #                          resolve_admission=resolve_search_admission)
  ```

- [x] Write genuine LangGraph explicit-cancel RED while real façade.prepare is
  independently gated before a plan exists. Close must start but remain pending
  until producer naturally exits; close must not release the test gate. Correct
  only the current private ownership predicate:

  ```python
  branch = context.get(_SEARCH_BRANCH_KEY)
  return type(branch) is ControlledSearchPlannedBranch or (
      context.get(_SEARCH_DECISION_STARTED_KEY) is True and branch is None)
  ```

  Add completed no-web/offline controls: started alone cannot broaden ownership.
  No lease/private record enters graph state or new node/checkpoint schema.

- [x] Build the two-engine matrix through existing build_workflow with real
  manager/coordinator/tracker, actual façade and actual TwoPassSearchOrchestrator.
  Use the fixture-map's clock-aligned synthetic search/reasoner/HEAD leaves and
  actual InMemoryCitationRegistryManager. Use bounded completed audio and real
  PersistentTurnAudioClaims on private temporary SQLCipher:

  ```python
  await sessions.open(turn.household_id, turn.turn_id,
                      context_session_id=SESSION_ID)
  public = build_workflow(
      ports, audio, coordinator, context_provider=context_provider,
      provider_egress=baseline_boundary, controlled_search=facade,
      session_manager=sessions, workflow_name=kind)
  output = await public.run(turn)  # kind is parametrized linear/langgraph
  assert output.outcome == "completed"
  assert sessions.active is None and not public._cleanup_reason_codes
  await citations.inspect(output.citation_ids[0], turn.turn_id, SESSION_ID)
  ```

  Keep ports.finish as media/context cleanup, not manager.finish. Forwarding
  observation of actual lease.finish_body and actual manager.finish proves order.
  Assert actual citation IDs/marker paths, no baseline reasoning egress, bounded
  audio closed and idle coordinator/zero tracked attempts before loop shutdown.
  Explicit later façade.close must work with no active admission and dismiss the
  same real citation without reopening a lease.

- [x] For each real engine cancel through actual sessions before plan, in the
  pending-plan gap, and during provider/receipt work. Forwarding answer gate can
  delay consumption before calling the real answer; never fabricate a plan. Leaf
  finally/cleanup events prove quiescence before wrapper/session completion.
  Repeat waiter cancellation while independent cleanup is held. Original public
  wrapper outcome is cancelled/failed as appropriate, not a test-created raised
  cancellation assertion. Restore/release gates and join all owners before DB teardown.

- [x] Run the new engine suite, existing search_workflow_branching, controlled
  composition, full test_guest_bootstrap, personalized conversation, contract workflow adapter and unit
  workflow suites; Ruff/format edited Python, strict two-source mypy and diffcheck.
  Record exact commands/terminal output/RED/GREEN/hash in report and obtain review.
  No native/home/privacy-reopening qualification is inferred from tracker(None).

### Task 3: Real late SQL reservation and reconciliation witness

**Files:** Create `tests/integration/search/test_search_operation_budget_drain.py`.
No production edit is preassigned; report a proven source gap to root if found.
**Consumes:** actual Task1 façade, existing production policy/persistence/lifecycle,
real BudgetGuard/AsyncUnitOfWork, actual wrapper and manager/coordinator.
**Produces:** causal durable evidence for reserve-commit cancellation, not a new
budget owner or outbox completion contract.
**Report:** `.superpowers/sdd/search-operation-handoff-task-3-report.md`.

- [x] Use exact fixture-map construction: provider_routes/budget pytest plugins,
  real BudgetGuard, SearchBudgetService, WebModePolicy, SqlSearchRouteAuthorizations,
  production _SqlSearchRoutePersistence and SearchRouteTurnLifecycle. Register
  `search_route_revocation` CommitSignalProbe before the first UoW. Clock/consent
  witnesses must agree. No provider call should be reached.

- [x] Gate the actual synchronous UnitOfWork.commit for the web_search reservation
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

- [x] Query exact recorded request/attempt after terminal release. Reuse
  `_durable_state`; require released/finished, canonical BudgetTurnBindingV1 for
  household/turn/request/attempt, zero provider_calls and cost_ledger, no late
  search route for this turn, idle manager/coordinator, zero tracked attempts.
  Reconcile again through actual guard; require empty result and identical state.
  This window commits reserve before any route exists: explicitly distinguish
  coordinator reconciliation from final route scanning/outbox completion.
  Keep Task1 direct drain tests, because a tracked wrapper alone can hide an
  absent search lease even when this SQL scenario passes.

- [x] Validate RED against actual pre-handoff source if the new contract makes
  this composed witness already pass: report that as an existing composition
  control, not fabricated RED. Add a direct-façade unregistered reserve variant
  using the existing real cancellation/drain pattern when necessary to demonstrate
  that missing pre-reserve coverage permits early reconciliation. The gate must
  hold the actual worker and record actual scans, not merely call counts.
  Use isolated in-memory source loading or the preserved before-files only for
  an explicit negative control; never overwrite another agent's working sources.

- [x] Run new SQL suite plus search_budget, search_route_persistence,
  search_revocation, provider_operation_budget_drain and turn_cancellation_drain;
  Ruff/format owned test and full diffcheck. Report exact evidence/hashes and get
  independent review. Release every gate, join all test/application owners and
  UoW workers before fixture DB teardown, including failure paths.

### Task 4: Root connected acceptance

Root owns this step and all documentation/evidence. Baseline366 cases already
passed before edits in search-operation-handoff-root-baseline.xml, with inherited
LangChain warning and combined-selection fixture rewrite warning recorded.

- [x] Freeze reviewed Task1–3 files and run the baseline selection plus all new
  tests, search security/privacy/contracts, provider-operation integration and
  existing session cancellation tests. Use a unique final JUnit; preserve all366
  `(classname,name)` multiset members and disclose new failures/warnings/skips.

  ```sh
  .venv/bin/pytest -q tests/unit/search tests/integration/search tests/integration/api/test_guest_bootstrap.py tests/integration/test_personalized_conversation_workflow.py tests/contract/test_conversation_workflow_adapter.py tests/unit/workflows tests/unit/privacy/test_operation_lifetime.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/budget/test_turn_cancellation_drain.py tests/security/search tests/privacy/search tests/contract/search tests/integration/test_provider_operation_drain.py --junitxml=.superpowers/sdd/search-operation-handoff-root-final-v1.xml
  ```

- [x] Run scoped Ruff/format, strict changed-source mypy and full diffcheck;
  independently verify frozen hashes and417baseline preservation. Obtain fresh
  connected review, resolve every actionable finding and verify amended files.
- [x] Close only verified spec/plan checkboxes, record source/offline acceptance
  and next full-goal work. No Git or deployment actions; no global/privacy/home
  qualification inferred from this increment.

Self-review: all spec requirements map to Tasks1–4. No late metadata cleanup is
misrepresented as a provider lease, and no wrapper Task substitutes for direct
producer coverage. Public APIs stay stable except the required private constructor
dependencies; all new temporal claims have actual Task/UoW/citation witnesses.

Review disposition2026-09-21: the original Task1 brief required a separate genuine
RED/GREEN for every edge. Implementation recorded genuine constructor/body and
rejected/prestart-fallback failures, but some defensive edge guards were present
before their detailed controls were added. The process wording above now records
that historical limitation honestly. No behavior, edge witness, review, deadline,
or connected-acceptance requirement was removed; the original brief and report
remain as evidence. Root accepts this minor process deviation under the existing
internal-change authority, not as proof of unobserved RED runs.
