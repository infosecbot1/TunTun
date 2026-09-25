# Durable Search Positive Fixture Companion Proposal

> SOURCE ONLY. Use `superpowers:executing-plans` only after ROOT adopts a complete combined plan. No implementation, runtime, Git operation or new authority is granted here.

**Goal:** Convert real-start fixtures to authentic, exact-context subject admission without changing their original transaction or cleanup oracles.

**Architecture:** Reuse the capture helper's real SQL subject read, manager admission and production context issuer. Keep process-first database custody unchanged. Distinguish first-turn helper conversion from persistent-manager/multiple-turn and borrowed-native-manager work; those are not interchangeable lifetimes.

**Tech stack:** Existing Python/pytest, SQLCipher, SessionManager, production subject provider and private status bridge.

## Global constraints and source checkpoint

- Read against the durable plan's concrete gaps 1–5 at lines 1171–1200, capture plan `8dd01442…`, and compatibility plan. This proposal does not modify those plans or activate their code.
- Keep the accepted 24-file process boundary and shared `_Database.additional_cleanup_tasks/errors`. No replacement factory, engine URL inference, extra process lease, UUID restart proof, reset or fake completed token.
- Every owner context enters inline in the actual test/producer task. A pytest async fixture task must not acquire the test's body ownership.
- Capture setup transactions remain separate from operation `originals` counters. Retain every bound operation original before its first await.
- Existing expected faults remain faults. A genuine session barrier is not a durable `mark_cleanup_complete` event. The five inherited Gate B cancellation failures must not become green by changing assertions or swallowing cleanup errors.
- No runtime proposed below is authorized now. Future commands use ROOT's existing 180-second process-group runner; no wait exceeds ten seconds.

## Exact interface map

| Existing site | Proposed signature/result | Scope |
| --- | --- | --- |
| shared `search_status_owned._owner` | existing arguments; `@asynccontextmanager async def`; `_Owner` gains final `subject: SearchSubjectSnapshot` | Compatibility Task 2 already supplies complete body. |
| mutations local `_owner(database, budget_evidence, *, household_id=None)` | same arguments; inline async context; local `_Owner` gains `originals: list` | Complete replacement below; not shared `_Owner`. |
| bridge `_receipt_owner(database)` | `@asynccontextmanager async def _receipt_owner(database)` yielding existing four values, dependencies gain `capture` | Complete first-turn replacement below. Multi-turn callers remain explicitly unresolved. |
| bridge mechanics `_owner()`, `_deciding_cursor(...)` | unchanged | `_deciding_cursor` at 409 writes `_apply_candidate`/`bridge_probe`, not a real repository start. Do not create sidecars for it. |
| workflow shell `_case(..., *, begin=True)` | same signature; `_Case` gains retained `capture`, exact `context` | Capture once before instrumentation/actual begin; exact transfer snippets below. |
| answer `answer_fixture(...)` | same public positive signature; yields `f.context`, `f.subject`, `f.sessions`, `f.source` as well as current fields | Requires resource-root extraction and existing-subject/session capture, not a second adult. |
| proposed answer `answer_resources(database, clock, catalog, evidence, *, invoke, orchestrators)` | inline async context yielding existing financial/identity/route roots, **no** admission/capture/workflow start | Used by binding_case so it remains sole issuer of its production source; extraction is not yet a complete body. |
| composition `_workflow_fixture(workflow_module, status_graph, *, first_pass_wire_body_builder=...)` | inline async context; return existing tuple plus retained capture in an explicit case object | Needs actual graph database metadata and captured-subject authority adapter. Not a tuple appended to `ControlledSearchWorkflow(**dependencies)`. |
| handoff `_dependencies(status_graph)` | retain synchronous constructor-only negative recipe; add separate inline async actual-start recipe | Constructor checks need no invented capture. Real-start positive calls need the exact context and session-owning scope. |

Shared callers: keep compatibility Task 3's thirteen files, plus data-lifecycle `_source_chain`'s shared `_lifetime` entry. Process-first factory aliases are already implemented: do not reapply them. Fix random explicit SessionAdmission context IDs with `one_turn_context=False`; do not normalize intentionally malformed admissions in negative tests.

## 1. Complete representative: local mutation owner

In `tests/integration/search/test_search_status_mutations.py`, retain `contextmanager` for other existing synchronous managers and add the capture import. Change only local owner use sites to `async with`; leave all mutation/assertion bodies intact. Extend its local frozen `_Owner` with final `originals: list[Any]`.

```python
from tests.fixtures.search_subject_capture import search_subject_capture


@asynccontextmanager
async def _owner(database, budget_evidence, *, household_id=None):
    admission = SessionAdmission(
        household_id or uuid4(), uuid4(),
        context_session_id=uuid4(), one_turn_context=False,
    )
    tracker = PrivacyOperationTracker(None, max_turns=2)
    clock = FakeClock(_NOW)
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(_SearchProcessBinding(
        lease=database.process_lease, factory=database.factory,
        database=database.path, epoch=database.process_epoch,
    ))
    repository = SqlSearchStatusRepository(
        budget_evidence=budget_evidence, clock=clock, status=bridge._worker_facet(),
    )
    originals = []
    async with search_subject_capture(
        database, clock, bridge, tracker, admission, originals=originals,
    ) as capture:
        def resolve(turn_id):
            active = capture.sessions.active
            return active if active is not None and active.turn_id == turn_id else None

        handoff = _OperationHandoff(
            tracker, resolve, _UnusedResources(), _UnusedResources(),
            status=bridge, uow_factory=_forbidden_receipt_factory,
            status_repository=repository,
        )
        record = handoff.begin(admission.turn_id, provider_context=capture.context)
        capture.record = record
        yield _Owner(
            handoff, record, repository, clock, handoff.status_start(record), originals,
        )
```

The direct original allocation in each of `_commit` (257), `_reject` (295), and `_rollback` (432) becomes exactly:

```python
original = database.factory()
owner.originals.append(original)
```

Do the same at the local foreign-original test's explicitly bound original (510). Its deliberately wrong `other_database.factory()` original remains owned by that other database's context; do not relabel it as authority. The capture helper's factory-active-owner, quarantine, lock and bound-slot checks remain mandatory even with this list.

Representative existing behavioral node: `test_real_admitted_start_allocates_once_and_selection_is_read_only`. Also retain the genuine malformed-start/foreign-original/rollback-retry nodes, not only a helper smoke. Before migration implementation the standalone durable-linkage RED belongs to ROOT; this helper is not a substitute RED.

One necessary assertion adaptation is not mechanical: that positive node's current `before.keys() - {"search_status_household", "search_status_current"}` equality loop (417) must also exclude the newly expected sidecar, then explicitly assert exactly one new binding for the returned operation/household/sequence and captured subject through the genuine verifier. Do not remove whole-database equality from denied/rollback tests. The exact new binding assertion belongs with the main plan's authenticated repository test helpers; without it this node would reject the intended additive write.

**Bound:** This owner never calls `handoff.finish`. Its actual body release/session barrier is capture-fixture teardown, not proof that the persisted starting/deciding row is completed. Existing deliberately unproven originals must resolve under their original test protocol before context exit; failure holds the shared database.

## 2. Complete representative: receipt first-turn setup

In `tests/integration/search/test_search_status_bridge_transactions.py`, use the capture import above. Extend existing `_ReceiptDependencies` with final `capture: Any`. The following code is complete for creating the **first** actual receipt turn only:

```python
@asynccontextmanager
async def _receipt_owner(database):
    from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
    from tuntun_core.services.budget.evidence import BudgetEvidenceService

    clock = FakeClock(NOW)
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(_SearchProcessBinding(
        lease=database.process_lease, factory=database.factory,
        database=database.path, epoch=database.process_epoch,
    ))
    evidence = BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock)
    repository = SqlSearchStatusRepository(
        budget_evidence=evidence, clock=clock, status=bridge._worker_facet(),
    )
    originals = []

    def original_factory():
        original = database.factory()
        originals.append(original)
        return original

    tracker = PrivacyOperationTracker(None, max_turns=2)
    admission = SessionAdmission(
        uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False,
    )
    async with search_subject_capture(
        database, clock, bridge, tracker, admission, originals=originals,
    ) as capture:
        def resolve(turn_id):
            active = capture.sessions.active
            return active if active is not None and active.turn_id == turn_id else None

        handoff = _OperationHandoff(
            tracker, resolve, _Resources(), _Resources(), status=bridge,
            uow_factory=original_factory, status_repository=repository,
        )
        dependencies = _ReceiptDependencies(
            original_factory, repository, evidence, originals, capture,
        )
        yield handoff, bridge, admission, dependencies


def _begin_receipt_turn(handoff, dependencies):
    capture = dependencies.capture
    assert capture.record is None
    record = handoff.begin(
        capture.admission.turn_id, provider_context=capture.context,
    )
    capture.record = record
    return record
```

In `_receipt_cursor`, the shared `_Owner` positional construction must become:

```python
owner = _Owner(
    handoff, record, status, repository, guard, service, clock, evidence,
    originals, dependencies.capture.subject,
)
```

This also causes actual signing/route construction to use the captured subject through compatibility Task 5. `_receipt_sources`, immutable receipt assertions, `_apply_candidate` and probe-only completion remain unchanged.

**Not yet executable as a whole-module conversion:** `_admit_replacement` (542+) manually changes tracker/resolver after the receipt. `test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement` (558+) and the later replacement/replay tests need a persistent actual SessionManager and the **same** source/provider across turns. The bridge only permits a new capture after the old slot is retired (`status_writes.py:1105–1113`). Their probe completion intentionally preserves real SQL/current/index; it is not durable completed-predecessor authority. No new source, private reset, retained-context replay, or manufactured SQL completion is permitted. The dead-weak-owner case (1358+) also starts in a child task: enter its capture scope in the actual owner task, not the parent's async fixture. Failure/weak-owner lifetime expectations must be reconciled explicitly before that node is released.

## 3. Workflow-shell exact-context seam

`test_search_status_workflow_shell.py::_case` currently admits manually (148), begins without context (223), and `_call(..., "decide")` reconstructs `ports._provider_context()` (258). Replace manual admission with the capture helper after repository construction and before monkeypatch observation starts. Keep `owner_task` and every observer unchanged; capture SQL must not inflate `case.originals` or callback result assertions.

Add `capture` and `context` fields to `_Case`; instantiate it inside that capture scope. Preserve existing coverage installation and the entire original-drain/cleanup-owner finalizer inside this scope. Immediately before leaving it assign the actual current record, including the deferred case:

```python
if begin:
    capture.record = case.handoff.begin(
        admission.turn_id, provider_context=capture.context,
    )
case.capture = capture
case.context = capture.context
```

The deferred public call is exactly:

```python
try:
    return await case.workflow.decide(case.admission.turn_id, case.context)
finally:
    case.capture.record = case.handoff.current
```

The `finally` is essential when decide starts and then raises. No second prepare and no replacement context. Retain `begin=False` as a real public-decide path, not manual pre-start. Its synthetic authority port presently checks a frozen context; it must accept the exact captured object while preserving the test's event-order assertions. Full `_case` replacement still requires explicit primary-preserving integration of its intentionally failing cleanup owner with capture/session teardown. Do not swallow its recorded cleanup fault to close the database.

## 4. Answer roots and binding_case must separate before capture

Actual source: `search_answer_path.py:198–421` provisions a real consented adult, provider review, budget/route/receipt roots, then manually admits a tracker and creates synthetic `_Authority`. The capture helper above seeds another adult and always creates its own manager, so using it unchanged here would bind the wrong consent subject.

The smallest coherent extraction is `answer_resources(...)` for the existing pre-admission initialization and workflow ports; positive `answer_fixture(...)` then owns one genuine manager, production source and personalized context for its **existing** adult. Its resulting `f.context` replaces every `_provider_context()` positive decide argument. `_Authority.prepare` at124 must no longer compare a frozen DTO or bypass the shared source; use the actual source with `f.identity_services.profiles` and `.consent_evidence`, preserving genuine consent and persona reads. The existing `_Intent` remains the unrelated synthetic intent port.

`test_search_subject_binding.py::binding_case` (90–187) must consume `answer_resources`, not a pre-capturing `answer_fixture`. Delete only its now-unneeded retirement of the former empty admission (105–113). It remains the sole constructor/configurer of its tested `_Identity`, `_Profiles`, source and provider, and retains its deliberate identity/projection mutations. Do not configure a second source or clear the positive fixture's live capture. Its source-setup/session-cleanup failure paths also need the shared database task/error hold, including before first yield. Current bare timeout-based finish is not the approved custody connection.

This extraction and existing-adult capture are genuine incomplete code dependencies, not an optional `capture=False` production bypass or permission to copy an already-issued subject. Full bodies are required before broad answer/binding activation.

## 5. Composition/handoff and borrowed native sessions

Composition `_tracking_dependencies` (414) and handoff `_dependencies` (66) manually admit a None-authority tracker. For real-start positives, make a separate inline capture scope around the unchanged workflow construction, remove this pre-admission, and pass its exact context to decide. Constructor-only absent/wrong dependency tests keep the synchronous recipe; they never write status.

The existing `status_graph` dictionary is expanded directly into workflow constructors. Do not insert `database`, `capture` or `context` keys into it. Pass the real `_Database` separately to the new async fixture API or return a typed case alongside the constructor dictionary. Its bridge retains the original factory/lease/epoch.

Composition's synthetic `_AuthorityProvider`, `_route` and `_provider_context` hard-code `SUBJECT_ID`, generation3 and frozen hashes (`test_controlled_search_workflow_composition.py:100–144,180–227`). A new random captured adult cannot be combined with those fields. Real-start fixtures need an explicit exact-context authority adapter parameterized by the actual captured subject/generation and admission, and route inputs derived from those values; keep existing request-commitment and event-order oracles. Do not forge the subject snapshot to preserve these constants.

Budget-drain and global/transport callers already own real tracker/session runtimes. They must reuse those exact manager/coordinator/authority roots. A useful source-check precondition helper is complete below; it neither admits nor closes a session and grants no subject authority:

```python
def _require_existing_search_session(*, sessions, tracker, bridge, privacy):
    assert type(sessions) is SessionManager
    assert type(sessions._coordinator) is TurnCoordinator
    assert sessions._coordinator.operations is tracker
    assert sessions._coordinator.privacy_authority is tracker.authority
    assert privacy is tracker.authority
    assert privacy.state_snapshot().process_epoch == bridge.process_epoch
    privacy.require_open()
    admission = sessions.active
    assert admission is not None
    tracker.require_active_turn(
        household_id=admission.household_id, turn_id=admission.turn_id,
    )
    return admission
```

Import the real SessionManager/TurnCoordinator types in the eventual owning test helper. Configure its production subject source once before the first capture, using that manager, the existing database, and explicit synthetic upstream identity/projection only. The capture's helper must not call `sessions.open`, reopen privacy, retire a tracker or `sessions.finish` itself when the caller owns those lifecycle actions. Caller native teardown retains its actual task in `additional_cleanup_tasks`; preparation failures enter `additional_cleanup_errors` before propagation. A complete borrowed-manager capture owner is still needed; the standalone helper's setup/close methods cannot be reused by changing their manager reference afterward.

## Decision/dispatch boundary

- No new major policy choice is identified by these fixture adaptations. The unresolved work is concrete lifetime/interface code, except the already-held terminal audit authority.
- The representative local and first-turn bodies are reviewable building blocks, **not** completion of gaps 1–5 or an activation-ready release. Shared caller conversions and exact subject route inputs are already specified elsewhere; preserve them.
- Required next source deliverables: persistent same-source multi-turn receipt fixture; full workflow-shell cleanup integration; answer-resource extraction plus existing-adult capture; composition exact-context adapter; borrowed-manager capture custody. Do not dispatch a subset that makes mandatory durable starts reject all remaining positives.
- ROOT alone selects/runs finite gates after complete-source adoption. Preserve known inherited cancellation failures and original behavioral assertions. No commits, tests, imports or production/test edits occurred in this proposal task.

## Brief standalone baseline source note (unrun)

ROOT's `test_search_durable_subject_binding_baseline.py` uses the same genuine production compose, guest context capture and original start sequence as the accepted process baseline. Its held lease, exact `provider_context`, committed cursor and current-row preservation checks are coherent on current APIs. The final read callback should discard the custom `SearchStatusEvidence` return: unchanged `select_in_uow` returns that custom value, which must not cross `run_sync` quarantine and become a misleading pre-assertion failure. Use a callback with implicit `None`:

```python
def select_for_denial(tx):
    production._search_status_repository.select_in_uow(
        tx, household_id=admission.household_id,
    )

with pytest.raises(PermissionError, match="^search_operation_subject_unavailable$"):
    await reader.run_sync(select_for_denial)
```

No test was executed and no RED result is claimed. ROOT owns any test correction and eventual runtime.
