# Search operation handoff — Task1 brief

Read this first: these are your requirements. Work only in the existing
linked worktree; Task1 owns only its four assigned files and scratch report.
Read the complete selected specification before source changes. Minor private
implementation choices are preapproved; no Git writes or external operations.
Run stated covering tests and report terminal results; no commits.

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

- [ ] Test missing/wrong constructor dependencies and exact resolver/admission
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

- [ ] Before implementing body ownership, capture a behavioral RED holding the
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

- [ ] Implement one private exact-binding record with DECIDING/PENDING_PLAN/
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

- [ ] Implement producer-quiescent handoff and shared unfinished-lease cleanup.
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

- [ ] Give the actual shared Task a startup gate and captured benign BaseException
  result. Publish before release; preserve exact configured-factory invocation,
  trusted terminal observation and first waiter cancellation. On factory failure,
  cancel gate/close only CORO_CREATED wrappers, fail coverage, and allow one
  same-caller fallback after quiescence with driver identity and settlement in
  finally. Prestart cancellation follows the same failed fallback. No factory
  retry, PTT import, whole-method Task, global Task discovery or new canceller.
  Add genuine RED/GREEN for eager/custom rejection, prestart/internal/repeated
  cancellation, scalar failure, owner/fallback self-join and failing add_note.

- [ ] Preserve terminal/retired direct close exactly as lifecycle work, with safe
  two-attempt error aggregation. No private terminal metadata task/cache. Hold old
  direct close across a genuinely admitted replacement using the same façade;
  verify the new record remains usable and unchanged. Add no-web/success/failure
  duplicate-decision controls and bounded repeated-turn turnover. A close before
  decide latches only an exact existing active binding; no binding creation.

- [ ] Run focused RED/GREEN while iterating, then:

  ```sh
  .venv/bin/pytest -q tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py tests/unit/search tests/integration/search/test_two_pass_search.py tests/unit/privacy/test_operation_lifetime.py --junitxml=.superpowers/sdd/search-operation-handoff-task-1-covering.xml
  .venv/bin/ruff check apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py
  .venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py
  .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py
  git diff --check
  ```

  Report exact terminal outputs, failures, warnings, RED/GREEN and frozen hashes.
  Obtain independent Spec/Quality approval before connected acceptance.


