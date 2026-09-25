# Search operation handoff — Task2 brief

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

- [ ] Add a production-builder identity assertion for exact self.core.operations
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

- [ ] Write genuine LangGraph explicit-cancel RED while real façade.prepare is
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

- [ ] Build the two-engine matrix through existing build_workflow with real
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

- [ ] For each real engine cancel through actual sessions before plan, in the
  pending-plan gap, and during provider/receipt work. Forwarding answer gate can
  delay consumption before calling the real answer; never fabricate a plan. Leaf
  finally/cleanup events prove quiescence before wrapper/session completion.
  Repeat waiter cancellation while independent cleanup is held. Original public
  wrapper outcome is cancelled/failed as appropriate, not a test-created raised
  cancellation assertion. Restore/release gates and join all owners before DB teardown.

- [ ] Run the new engine suite, existing search_workflow_branching, controlled
  composition, full test_guest_bootstrap, personalized conversation, contract workflow adapter and unit
  workflow suites; Ruff/format edited Python, strict two-source mypy and diffcheck.
  Record exact commands/terminal output/RED/GREEN/hash in report and obtain review.
  No native/home/privacy-reopening qualification is inferred from tracker(None).


