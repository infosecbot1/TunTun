# Search operation handoff: fixture map

Review correction2026-09-21: the historical construction skeleton below used a
5.0s tracked-join timeout. That suggestion conflicts with the plan's unchanged-
deadline constraint and is superseded: omit the override, using the actual1.0s
coordinator default. Both new witnesses were corrected and independently reviewed;
root final-v2 passes647cases under that default. Keep the independent test gate/
failure-containment bounds; they are not production cancellation policy.

2026-09-21. Bounded source inspection and test design only. Read root-notes and
state-contract-input completely, including the terminal-close addendum. No tests,
engine diagnostics, providers, network, installations, database creation, or source
edits were performed. The chosen contract is assumed, not reopened here.

## Existing seams worth reusing

| Existing module | Exact useful objects / limits |
| --- | --- |
| `tests/fixtures/provider_routes.py` | `route_database`, `route_uow_factory`, `route_clock`. Real migrated temporary SQLCipher engine; `AsyncUnitOfWorkFactory` owns one worker and transaction lock; fixture teardown awaits factory close before engine disposal. Clock is 2026-08-27 01:02:03.000004 UTC. |
| `tests/fixtures/budget.py` | `catalog`, `provider_reviews`, `budget_evidence`; catalog has web-search prices, separate fixed tool-call charge and conservative missing-evidence policy. Its provider-review fake has the **budget** signature including `uow`; do not pass it to WebModePolicy. |
| `tests/integration/budget/test_provider_operation_budget_drain.py` | `test_unregistered_runner_drain_discovers_commit_after_cancelled_reserve`, its `UnitOfWork.commit` thread gate and `_ObservedBudget` pattern. This is real reserve/UoW coverage for AttemptRunner, not search coverage. |
| `tests/integration/budget/test_turn_cancellation_drain.py` | `_SyntheticReachy`, `_event`, `_durable_state`. The latter reads reservation terminal fields, canonical `budget.turn.<reservation_id>` binding, provider-call count and ledger count. |
| `tests/unit/search/test_mode_policy.py` | `ConsentRepo(expected_now=...)`, `ProviderReviews`, `PolicyVersions`, `compliance_store(now=...)`; combine with **real** WebModePolicy and SearchBudgetService for the SQL witness. `Budget`/`Routes` there are fake and must not replace the SQL witness's reserve/persistence. |
| `tests/integration/search/test_controlled_search_workflow_composition.py` | `_AuthorityProvider`, `_IntentBuilder`, `_ModePolicy`, `_AdapterAuthorizer`, `_first_pass_wire_body`, `_provider_context`, IDs/ROOT/KEY_ID, `_workflow_fixture`. Current tests exercise the real facade with fake lifecycle/citations/orchestrator and no admitted operation binding. Update the two direct constructors when dependencies become mandatory. |
| `tests/integration/search/test_search_workflow_branching.py` | `_Ports` and `_provider_egress` supply synthetic media and baseline routing. `_engine` bypasses the contract wrapper; `_SearchBranch`, `_BlockingCloseSearchBranch`, and release-on-close behavior are **not** decisive fixtures. |
| `tests/integration/search/test_two_pass_search.py` | `Search`, `Resolver`, `Reasoner`, `ReceiptWriter`, `_orchestrator`: real TwoPassSearchOrchestrator/normalizer/gate with synthetic network/reasoner boundaries. `_registry` has deterministic tokens. Its `_request`, `_route`, NOW/session IDs do not match the facade-composition fixture. |
| `tests/security/search/test_redirect_gate.py` | `HeadTransport.route(url, status=200)` and `HeadTransport.head`; synthetic pinned HEAD result for real `InMemoryCitationRegistryManager.inspect`. `Resolver` here consumes configured answers; the two-pass `Resolver` always returns the public test address. |
| `tests/integration/search/test_search_revocation.py` | `CommitSignalProbe.offer_nowait`, for registering the actual route lifecycle's post-commit signal. |
| `tests/contract/reachy/test_completed_turn_audio.py` | `_CompletedAudioSource`, `_Chunks`, `_stream`; usable with real `BoundedCompletedTurnAudio` and `PersistentTurnAudioClaims` on temporary SQLCipher. Avoid that module's `_NoopClaims` for the strongest wrapper fixture. |
| `tests/contract/test_conversation_workflow_adapter.py` | Public output/citation-marker expectations and cancellation behavior. Its coordinator/engine are fakes; those are unsuitable for the composed witnesses. |

Naming correction: current SQL budget implementation is
`tuntun_core.services.budget.guard.BudgetGuard`. There is no `SqlBudgetGuard`
symbol in the inspected source/tests. This report uses `BudgetGuard` for that real
SQL-backed class.

## Minimal shared harness and production changes

Suggested new modules are
`tests/integration/search/test_search_operation_budget_drain.py` and
`tests/integration/search/test_search_operation_engine_handoff.py`. Keep tiny
adapters local unless both files truly share them. A separate
`tests/integration/search/search_operation_support.py` is reasonable for the
admitted facade builder and synthetic orchestrator factory, without introducing a
suite-wide conftest/plugin.

Use `pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")`.
Create one real `PrivacyOperationTracker(None)`, exact `TurnCoordinator`, and exact
`SessionManager`. `None` authority follows the existing session/runner fixture; it
does not qualify native privacy reopening or enrolled consent. Admission is always
`await sessions.open(household_id, turn_id, context_session_id=session_id)`.
The manager default would otherwise set session ID to the turn ID, which conflicts
with the current facade fixtures' distinct `SESSION_ID`.

The synchronous resolver passed to the new facade dependency can be exactly:

```python
def resolve_admission(turn_id):
    admission = sessions.active
    if admission is None or admission.turn_id != turn_id:
        raise PermissionError("search_admission_unavailable")
    return admission
```

Do not call tracker.admit_turn directly in composed witnesses. SessionManager /
TurnCoordinator already perform that admission with the shared tracker.

Unavoidable production edits are confined to the chosen private state machine in
`services/search/workflow.py`, injecting `self.core.operations` plus this resolver
at the sole production facade constructor in `bootstrap/container.py`, and the
narrow LangGraph `_owns_controlled_search_turn` predicate in
`workflows/langgraph_adapter.py` (published plan OR decision-started with branch
None). Neither `build_workflow` nor ContractConversationWorkflow needs a new API:
the existing builder already passes controlled_search to both engines and uses
`session_manager` as the wrapper's task-tracking/finish/cancel boundary.
No production-only test gate, new cancellation owner, external provider, audio
device, or installed-live-cloud builder change is necessary.

## Real SQL reservation commit held across cancellation

Compose these actual components:

```python
guard = BudgetGuard(route_uow_factory, route_clock, catalog, provider_reviews,
                    budget_evidence, hard_limit=150_000_000,
                    soft_limit=100_000_000)
tracker = PrivacyOperationTracker(None)
# ObservedBudget delegates reserve, release_unsent and reconcile_turn to guard.
budget = ObservedBudget(guard)
coordinator = TurnCoordinator(budget, _SyntheticReachy(), route_clock,
                              operations=tracker, tracked_join_timeout=5.0)
sessions = SessionManager(coordinator)
signal = CommitSignalProbe()
route_uow_factory.register_commit_signal("search_route_revocation", signal)
routes = SqlSearchRouteAuthorizations()
persistence = _SqlSearchRoutePersistence(uow_factory=route_uow_factory,
                                        routes=routes)
lifecycle = SearchRouteTurnLifecycle(
    uow_factory=route_uow_factory,
    revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
    clock=route_clock.now,
)
policy = WebModePolicy(
    clock=route_clock.now,
    consents=ConsentRepo(expected_now=route_clock.now()),
    budget=SearchBudgetService(budget), routes=persistence,
    citation_compliance=compliance_store(now=route_clock.now()),
    provider_reviews=ProviderReviews(), policy_versions=PolicyVersions(),
)
```

`_SqlSearchRoutePersistence` is the existing private production adapter in
`bootstrap/container.py:1662`; importing it for this connected witness avoids a
new implementation. If private imports are disallowed by local conventions,
copy exactly its three-operation adapter into test support: open actual UoW,
`await routes.persist_issued_in_uow(uow, route)`, `await uow.commit()`.
That is a test adapter, not a fake repository or transaction.

Register the signal **before the first UoW** (including a completed-audio claim).
The factory closes registration on first use. A real route-present close calls
`signal_after_commit`; an unregistered signal would fail the cleanup witness.
The probe acknowledges scheduling only; do not start an outbox worker or assert
that route close globally completed all revocation effects.

Use the composition module's real authority dataclass and intent builder with
the admitted IDs. The SQL test stops before answer; adapter_authorizer and
orchestrator factory should record any invocation and raise AssertionError if
reached. Real citation manager can use the synthetic gate/HEAD transport described
below. Supply real policy and lifecycle to the actual ControlledSearchWorkflow.

Prefer the actual linear engine via build_workflow and the real contract wrapper
for this witness. Coordinator cancellation then cancels the already-tracked
execute task: no extra `work.cancel()` or invented search canceller is needed.
The two-engine matrix below proves the other engine independently.

Install the commit gate only after normal fixture setup; target the web-search
reservation transaction rather than the first arbitrary commit (audio consumes
also commit). A concrete gated-commit adapter is:

```python
original_commit = UnitOfWork.commit
loop = asyncio.get_running_loop()
entered = asyncio.Event()
allow_commit = threading.Event()
worker_terminal = threading.Event()
held = False

def gated_commit(uow):
    nonlocal held
    request = budget.reservations[-1] if budget.reservations else None
    row = None if request is None else uow.exec_driver_sql(
        "SELECT id FROM budget_reservations "
        "WHERE request_id=? AND attempt_id=? AND category='web_search'",
        (str(request.request_id), str(request.attempt_id)),
    ).fetchone()
    if held or row is None:
        return original_commit(uow)
    held = True
    loop.call_soon_threadsafe(entered.set)
    try:
        if not allow_commit.wait(5.0):
            raise TimeoutError("test commit gate was not released")
        original_commit(uow)
    finally:
        worker_terminal.set()

monkeypatch.setattr(UnitOfWork, "commit", gated_commit)
```

`ObservedBudget.reserve` appends the exact request, calls actual guard.reserve,
and sets `reserve_terminal` in its finally **after guard's async with exits**.
`reconcile_turn` records both `worker_terminal.is_set()` and
`reserve_terminal.is_set()` before delegating; `release_unsent` delegates unchanged.
This separates synchronous commit completion from actual AsyncUnitOfWork exit.
Do not gate AsyncUnitOfWork.commit with an asyncio event: that would not hold a
real worker through the cancellation-preserving terminal join.

Sequence and assertions:

1. Open the real admitted session. Start `public_run = create_task(workflow.run(turn))`.
2. Wait for `entered`. Start only `sessions.cancel(turn_id, "privacy")` as the
   cancellation trigger. A forwarding monkeypatch of `TurnCoordinator._join_tracked`
   may set `join_entered` before delegating; its entry follows the coordinator's
   actual `task.cancel()` loop. Wait for that event, not a guessed sleep.
3. While `allow_commit` remains unset: worker_terminal and reserve_terminal are
   unset, reconciliation observations are empty, cancellation/public_run remain
   pending, adapter/provider/orchestrator invocation lists are empty. Do not issue
   a separate UoW query here: the actual transaction lock is intentionally held.
4. Release `allow_commit`; await cancellation and public_run within the fixture's
   established timeout. Public wrapper result is `outcome == "cancelled"`, rather
   than an expected raised CancelledError. Actual UoW commits then re-raises the
   deferred cancellation; actual policy never obtains the reservation result and
   therefore cannot persist a route.
5. Find reservation ID by recorded request_id/attempt_id, then `_durable_state`.
   Assert state/transport `("released", "finished")`, canonical BudgetTurnBindingV1
   exactly matches household/turn/request/attempt, provider_calls and cost_ledger
   are zero, scans all saw worker and reserve terminal, coordinator has no tracked
   attempts, and `sessions.active is None` / coordinator state IDLE.
6. Query runtime_settings for `search.route.authorization.%`, parse any values as
   SearchRouteAuthorization, and assert none for this turn. In this cancellation
   window no route should exist at all; do not pretend a final route scan released
   the orphan reservation. Coordinator reconciliation supplies that proof.
7. Repeat actual `guard.reconcile_turn(BudgetReconciliationRequest(turn_id=..., proofs=()))`:
   assert `()` and identical durable state. Do not assert exactly one outbox event
   in other scenarios with routes; duplicate scans are permitted by current lifecycle.

Limitation to make explicit: wrapper tracked-task joining alone can prevent early
reconciliation, even if the new search lease is missing. Keep the direct-facade
lease/drain tests in the plan as well. This composed SQL witness proves the real
worker/finalizer/reconciliation ordering, not the lease's necessity in isolation.

## Both actual engines, actual facade, successful retained citations

For the smallest ownership-success fixture, use the composition module's
`_ModePolicy` and `_AdapterAuthorizer` with matching fixed IDs, the real facade,
real TwoPassSearchOrchestrator, real citation manager, and actual manager/wrapper.
Those synthetic policy/adapter leaves do not qualify SQL accounting or consent;
the separate real-policy SQL case above covers the targeted reservation race.
Coordinator can still use the real BudgetGuard on the empty temporary database.

Use `FakeClock(composition.NOW)` for **all** success components. The two-pass
helper's NOW is 30 minutes earlier than composition.NOW, beyond citation TTL;
blindly importing `_source`/`Search` produces stale citations. Use this clock-bound
synthetic provider adapter instead:

```python
class Search:
    def __init__(self, clock):
        self.clock, self.requests = clock, []

    async def search(self, request):
        self.requests.append(request)
        return SearchFirstPassResult(
            schema_version="1.0", turn_id=request.turn_id,
            route_authorization_id=request.route_authorization_id,
            sources=(SearchSourceCandidate(
                schema_version="1.0", source_url="https://public.example.test/weather",
                observed_at=self.clock.now(), title="Synthetic weather",
                cited_text="Temperature is 25 C.",
            ),), response_commitment=composition._commitment(),
            observed_at=self.clock.now(),
        )

class Orchestrators:
    def build_for(self, *, planned, citations):
        return TwoPassSearchOrchestrator(
            search=search, source_gate=gate,
            normalizer=SourceNormalizer(commitment_root=b"n" * 32,
                                        key_id="search-normalization-v1"),
            citations=citations, reasoner=reasoner, receipts=receipts,
        )
```

`gate = SourceGate(two_pass.Resolver())`; `reasoner = two_pass.Reasoner()`;
`receipts = two_pass.ReceiptWriter()`; `head = HeadTransport()` with the URL above
routed to status 200. Construct actual InMemoryCitationRegistryManager with gate,
head and shared clock. Its real registry is supplied into the actual orchestrator,
which issues real citation IDs; do not return a hard-coded fake citation marker.

Engine ports may reuse branching `_Ports(events, expected_answer=...)`, where the
expected string is `"The current synthetic weather is mild."`. Replace its
context provider with a tiny async `prepare(turn_id, transcript)` returning
`composition._provider_context()`; branching's own `_ContextProvider` returns
different private messages and violates composition fixture assertions. Use
branching `_provider_egress(events)` only as the forbidden baseline boundary:
assert none of its baseline calls occur for controlled search.

Strongest offline completed-audio seam:

```python
turn = TurnInput(turn_id=composition.TURN_ID,
                 household_id=composition.HOUSEHOLD_ID, device_id=uuid4())
stream = CompletedAudioStream(turn_id=turn.turn_id, household_id=turn.household_id,
                              device_id=turn.device_id, duration_ms=40,
                              chunks=_Chunks((b"private-audio",)))
audio_source = _CompletedAudioSource(stream)
audio = BoundedCompletedTurnAudio(
    audio_source, PersistentTurnAudioClaims(route_uow_factory, clock))
await sessions.open(turn.household_id, turn.turn_id,
                    context_session_id=composition.SESSION_ID)
public = build_workflow(
    ports, audio, coordinator, context_provider=context_provider,
    provider_egress=branching._provider_egress(events), controlled_search=facade,
    session_manager=sessions, workflow_name=kind,
)
output = await public.run(turn)  # parametrize kind: linear, langgraph
```

Keep ports.finish as the existing media/context cleanup observation; never call
sessions.finish there. The actual ContractConversationWorkflow owns the tracked
execute Task and only its finalizer invokes sessions.finish/cancel.

Observe actual `OperationLease.finish_body` and `SessionManager.finish` using
forwarding monkeypatches that call originals (SessionManager rejects coordinator
subclasses, so avoid fake/subclass substitutions). Assert search lease finishes
before actual wrapper finish entry. Capture the admitted TurnBinding before run;
at finish entry its sealed drain can be inspected only without adding an early
seal. Prefer checking the recorded actual finish_body event, then let the real
coordinator perform its normal seal/drain. After run assert completed, no wrapper
`public._cleanup_reason_codes`, manager inactive, coordinator IDLE, zero tracked attempts,
one first-pass and reasoner request, no baseline reasoning route calls, actual
marker paths correspond to output.citation_ids, and audio stream was closed.

Finally call `await citations.inspect(citation_id, turn.turn_id, SESSION_ID)` with
synthetic HEAD. Successful inspection after actual wrapper/session finish proves
preserved citations. Assert registry count remains one before/after inspection.
Then explicitly close the facade as test cleanup and assert that same citation
is rejected. This later direct close runs with no active admission and must not
create/revive a lease. Use the actual route lifecycle on the empty temporary DB
for this fixture; fake mode routes were never persisted, so no SQL success claim
is implied.

## Cancellation matrix and terminal overlap

Add the following to the same two-engine admitted harness, retaining actual
facade/engine/wrapper. All gates are test-only forwarders around a genuine leaf
or method, with independent producer completion:

- Before a plan: authority.prepare signals entry and waits. Actual coordinator
  cancellation cancels engine execution and therefore the awaited leaf; leaf
  finally records termination. Assert cleanup and final wrapper cancellation.
  Separately, LangGraph explicit cancel must invoke real close during this gate
  after the narrow predicate fix; explicit cancel alone is passive, so release
  the authority gate naturally to finish it. Do not have close release that gate.
- Pending-plan gap: direct-facade tests naturally expose the gap by awaiting decide
  then withholding answer. For both composed engines, a test forwarding wrapper
  around ControlledSearchWorkflow.answer can signal/wait **before** calling the
  original answer. This delays consumption of the actual published plan without
  replacing decide/answer behavior. Cancel through sessions and let the existing
  engine finally close the pending real plan. No new production await is needed.
- During answer: block synthetic Search.search, reasoner.answer, or receipts.record
  inside the actual orchestrator. Coordinator cancellation is the sole normal-path
  canceller. Record actual leaf finally before real close/drain/wrapper completion.
  A receipt gate after citation issue also proves final dismissal of late citations.
- Repeated cancellation: cancel the external wrapper/cancel waiter again while
  independently gated cleanup is running; preserve existing shield/join owners.
  A cancellation-aware leaf may await an independent teardown event in its finally.
  No close method may set that event or pretend the producer became terminal.
- Terminal overlap: finish successful turn A through actual wrapper, then hold its
  explicit direct lifecycle close before delegating the real lifecycle call. Open
  turn B through the same manager (different turn AND context-session IDs), and
  run B decide through the **same facade**, using dynamic admission-derived authority
  and matching routes. Release A close independently. B remains usable and its
  pending record/lease are unaffected. Cleanup B before finishing its session.
  Use reason cancel for turn-local citation dismissal; separate stop/global-scope
  tests must preserve current manager-wide dismissal semantics.

Fixed-ID composition helpers need a small parameterization for the last case:
authority uses the synchronous admitted household/turn/context session and passes
those IDs into SearchReasoningAuthorityMaterial; policy returns a route with those
same fields and a fresh request/attempt/route ID; adapter claims copy the exact
route's IDs. Do not grant a replacement merely by changing a UUID, build a second
facade to hide record reuse, or reuse already-consumed completed audio.

## Cleanup ordering and remaining seams

In every gated test use finally to release all independent threading/async gates
first. Then request existing manager cancellation for any still-active turn and
await public run, cancellation waiter, explicit engine-close waiter and any owned
test caller Tasks with return_exceptions under a bounded timeout. Do not abandon
Tasks after a timeout or dispose the DB while a worker can still execute. Only
after application Tasks/UoWs terminate should pytest's route_uow_factory teardown
run aclose, followed by route_database engine disposal/file cleanup. Restore
monkeypatches only after the held worker and all affected Tasks have terminated.

No unresolved production seam blocks these tests. Internal names for the proposed
private record/producer signal are intentionally not invented here: tests that
assert that record's bounded state can use the implementation's eventual names.
The executable snippets are adapters/skeletons, not claimed executed tests.
Assertions about method quiescence versus whole-method return still belong to the
direct facade handoff suite; the source-mapped composed fixtures above provide the
real SQL-worker and actual wrapper witnesses without rerunning Task-identity probes.
