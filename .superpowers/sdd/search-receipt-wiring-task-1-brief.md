# Task brief: receipt cleanup dependency wiring

Read this first. The complete single-task plan is reproduced below, including its
global constraints and exact code. This is your only implementation scope.

## Release and report contract

At dispatch you may only read source and this brief. ROOT currently owns the one
baseline test handle. Wait for the explicit ownership-transfer message before any
edit, before-image capture, Python/test/static process or other implementation action.
After transfer you become the sole runtime owner and sole writer of the eight
production/test/helper paths. Root and other agents remain source-only on them.

Use the existing worktree and venv only. No commits or any other Git mutation.
The root-requested durable-authentication major design is unanswered and unadopted.
This prerequisite is independently authorized small wiring only.

Report to `.superpowers/sdd/search-receipt-wiring-implementation-report.md`.
Include exact RED/GREEN commands, relevant output and terminal handles, eight
before/final source hashes, the before-image directory and before-relative
full-context diff path, static results, self-review, any concerns, and explicit
all-terminal source/runtime handback. Do not run commands outside the explicit
test/static scope without asking root. Formatter only on the eight paths.
Before final verification, finish all code and formatter changes; final evidence
must match final source bytes. Preserve every pre-existing assertion.

Return only DONE / DONE_WITH_CONCERNS / NEEDS_CONTEXT / BLOCKED, a short test
summary, report path, concerns and ownership status. No commits are authorized.

---

# Receipt Cleanup Dependency Wiring Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Require the existing search handoff to retain its workflow's exact native factory and status repository, with all real and isolated-probe constructors migrated and verified.

**Architecture:** Add local structural protocols and two required handoff dependencies without changing cleanup or receipt behavior. Wire the existing graph once, construct genuine receipt-test dependencies before their owners, and preserve every ownership and source-snapshot assertion. This is an independently testable prerequisite of the still-required full cleanup repair, not a replacement for it.

**Tech Stack:** Existing Python 3.12 venv, pytest/pytest-asyncio, SQLAlchemy, scratch SQLCipher/native privacy fixtures, Ruff and mypy.

## Global Constraints

- Work only in the existing `live-cloud-production-composition` worktree.
- Preserve all unrelated dirty work. No Git writes, commits, pushes, PRs, cleanup, installs, downloads, dependency synchronization or `uv run`.
- No external service, browser/listener, SSH, VPN/Reachy/provider action, native capture, installed database, Keychain or real credential access.
- One explicitly transferred Python/SQL/test/static owner; all other agents remain source-only. A live handle is never restarted because a wait expires.
- Real native originals and same-task exit/recovery only. No UoW proxy, fabricated transaction outcome, receipt, finance, terminal candidate or owner.
- No optional production completion writer, status bypass, public retry, service-held history, second lease, new cleanup task or generic mutation broker.
- Public observers remain read-only. No source repair/backfill or invented audit-backed terminal result. Unknown/incomplete outcomes stay fenced.
- All original tests retain their intent. No xfail/skip, caught-to-pass failure, fabricated cleanup bit or new graph to escape an unfinished predecessor.
- This task changes only two production files and six existing test/helper files named in Task 1.
- Durable receipt authentication and legacy-record handling have NOT received user approval. Do not implement them or assume an automatic goal continuation grants that approval.
- The full completion design, all nine proof families and every other Phase 1 obligation remain required and unfinished.
- Use `apply_patch` for authored edits; preserve before-images, reviewed inputs and immutable prior reports.

## Authority and current boundary

Root adopted private dependency identity under the user's small-design authority in
`.superpowers/sdd/search-receipt-completion-root-adjudication.md`.
The discovered integrity gap holds the behavioral completion/storage work; it does
not invalidate required factory/repository identity. The old concrete repository
does not yet implement completion, so the staged protocol above avoids inventing a
stub or temporarily making the real production composition untypeable.

All commands run from:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
The worktree is already isolated, not a submodule, on
`feat/live-cloud-production-composition`, HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09`. No new checkout or setup is needed.

---
## Task 1: Constructor contract RED, then all required wiring

**Files:**

- Modify: `tests/integration/search/test_search_status_graph.py`.
- Modify: `apps/core/src/tuntun_core/services/search/workflow.py`.
- Modify: `apps/core/src/tuntun_core/services/search/operation_handoff.py`.
- Modify: `tests/fixtures/search_status_owned.py`.
- Modify: `tests/unit/search/test_status_writes.py`.
- Modify: `tests/integration/search/test_search_status_mutations.py`.
- Modify: `tests/integration/search/test_search_status_bridge_transactions.py`.
- Modify: `tests/integration/search/test_search_status_answer_shells.py`.

**Interfaces:**

- Consumes: adopted required `_OperationHandoff` constructor, with exact storage names `_uow_factory` and `_status_repository`.
- Produces: all eleven literal/inherited/indirect constructor sites correctly wired; no completion behavior implemented by these changes.

- [ ] Before the first test edit, capture all eight existing files and their hashes in a unique before-image directory. Preserve unrelated dirty work and all older manifests.
- [ ] First extend the existing graph missing-argument matrix and provide all handoff arguments in its existing indirect constructor table. Preserve every other matrix entry, dispatch tripwire and final graph assertion.

```diff
@@
         ("route", "status_repository"),
+        ("handoff", "uow_factory"),
         ("handoff", "status"),
+        ("handoff", "status_repository"),
@@
-                    {"status": bridge},
+                    {
+                        "uow_factory": factory,
+                        "status": bridge,
+                        "status_repository": repository,
+                    },
```

Add these assertions to `_assert_composed_graph` immediately after `assert workflow._handoff.status is bridge`:

```python
    assert workflow._handoff._uow_factory is factory
    assert workflow._handoff._status_repository is repository
```

- [ ] With runtime ownership explicitly transferred by root, run `.venv/bin/pytest -q tests/integration/search/test_search_status_graph.py::test_required_graph_arguments_have_no_implicit_writer_fallback --tb=short`. The old constructor must fail: removing `uow_factory` leaves unexpected `status_repository`, and removing `status_repository` leaves unexpected `uow_factory`; neither exception matches the expected missing-required-argument error. The identity assertions also fail against old composition. Record these as constructor-contract RED, separate from completion behavior.
- [ ] After recording the constructor-contract RED, apply the complete production changes below and all eleven caller migrations. There is no optional fallback.

### Required local handoff types and constructor

Extend the existing imports in `apps/core/src/tuntun_core/services/search/operation_handoff.py` as follows, retaining all unrelated imports:

```diff
@@
-from typing import Literal, Protocol
+from types import TracebackType
+from typing import Literal, Protocol, Self
@@
-from tuntun_core.services.search.status_lifecycle import SearchOperationKey
+from tuntun_core.services.search.status_lifecycle import SearchOperationKey, SearchOperationPhase
@@
 from tuntun_core.services.sessions.manager import SessionAdmission
+from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
```

Insert these complete structural declarations after `_Lifecycle`. Their defensive bodies are protocol declarations, not concrete fallback services.

```python
class _HandoffStatusOriginalUoW(_AsyncOutcomeUoW, Protocol):
    async def __aenter__(self) -> Self:
        raise NotImplementedError

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        raise NotImplementedError

    async def aclose(self) -> None:
        raise NotImplementedError


class _HandoffStatusUoWFactory(Protocol):
    def __call__(self) -> _HandoffStatusOriginalUoW:
        raise NotImplementedError


class _HandoffStatusWriter(Protocol):
    def transition_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        phase: SearchOperationPhase,
        validation_entered: bool,
        event: Literal["close_requested"],
        ownership: SearchStatusMutationPermit,
    ) -> int:
        raise NotImplementedError
```

The narrow consumer event is compatible with the actual repository's broader event union.
For this independently testable dependency task, declare only this existing repository
method. Do not add `mark_cleanup_complete_in_uow` to either production writer protocol
until the real repository method is implemented in its separately authorized behavior
task. This is staging of a required method, not an optional completion fallback or a
relaxation of the full completion design.

Replace only `_OperationHandoff.__init__`:

```python
    def __init__(
        self,
        operations: PrivacyOperationTracker,
        resolve_admission: Callable[[UUID], SessionAdmission],
        routes: _Lifecycle,
        citations: _Lifecycle,
        *,
        status: _SearchStatusBridge,
        uow_factory: _HandoffStatusUoWFactory,
        status_repository: _HandoffStatusWriter,
    ) -> None:
        self.operations = operations
        self.resolve_admission = resolve_admission
        self.routes = routes
        self.citations = citations
        self.current: _Record | None = None
        self.status = status
        self._uow_factory = uow_factory
        self._status_repository = status_repository
```

Construction invokes no clock, factory, writer, body or resource operation.
Do not change `_clean`, `finish`, worker claims, workflow answer behavior, SQL writers,
receipt signing or persistent source verification in this task.

### Site 1: production workflow constructor

Replace only the handoff construction in `ControlledSearchWorkflow.__init__`:

```python
        self._handoff = _OperationHandoff(
            operations,
            resolve_admission,
            route_lifecycle,
            citation_registries,
            status=status,
            uow_factory=uow_factory,
            status_repository=status_repository,
        )
```

### Site 2: shared authentic owner fixture

In `tests/fixtures/search_status_owned.py::_owner`, replace the region from `bridge =` through the observing factory definition with this exact region. The remainder of `_owner`, including the real BudgetGuard factory, actual `begin` in the test task, and lifetime-only teardown, stays unchanged.

```python
    bridge = _SearchStatusBridge(process_epoch=uuid4(), clock=clock)
    status = bridge._worker_facet()
    repository = SqlSearchStatusRepository(budget_evidence=evidence, clock=clock, status=status)
    originals: list[AsyncUnitOfWork] = []

    def original_factory() -> AsyncUnitOfWork:
        # Observe identity only; return the actual original, never an ownership wrapper.
        original = database.factory()
        originals.append(original)
        return original

    handoff = _OperationHandoff(
        tracker,
        lambda _: admission,
        _NoResources(),
        _NoResources(),
        status=bridge,
        uow_factory=original_factory,
        status_repository=repository,
    )
```

### Sites 3 and 4: unit-only ownership probes

Add this complete local helper code after `_ResourceLifecycle` in `tests/unit/search/test_status_writes.py`:

```python
def _forbidden_receipt_factory():
    raise AssertionError("isolated ownership probe cannot open receipt storage")


class _ForbiddenReceiptWriter:
    def transition_in_uow(
        self, uow, *, key, expected_revision, phase, validation_entered, event, ownership
    ):
        raise AssertionError("isolated ownership probe cannot write receipt close")

```

Replace the unit fixture's construction:

```python
    handoff = _OperationHandoff(
        tracker,
        resolve,
        _ResourceLifecycle(),
        _ResourceLifecycle(),
        status=bridge,
        uow_factory=_forbidden_receipt_factory,
        status_repository=_ForbiddenReceiptWriter(),
    )
```

Replace the BrokenClock test's construction:

```python
    handoff = _OperationHandoff(
        tracker,
        lambda _: admission,
        _ResourceLifecycle(),
        _ResourceLifecycle(),
        status=_SearchStatusBridge(process_epoch=uuid4(), clock=BrokenClock()),
        uow_factory=_forbidden_receipt_factory,
        status_repository=_ForbiddenReceiptWriter(),
    )
```

Keep its `ValueError("trusted clock unavailable")` from `begin`, empty tracker-entry assertion and `current is None` assertion. Neither construction may call the factory or clock.

### Site 5: direct repository mutation fixture

Add this local helper after `_UnusedResources` in `tests/integration/search/test_search_status_mutations.py`:

```python
def _forbidden_receipt_factory():
    raise AssertionError("direct mutation fixture does not run receipt cleanup")
```

Replace the region from `bridge =` through `repository =` in its `_owner`:

```python
    bridge = _SearchStatusBridge(process_epoch=uuid4(), clock=clock)
    repository = SqlSearchStatusRepository(
        budget_evidence=budget_evidence, clock=clock, status=bridge._worker_facet()
    )
    handoff = _OperationHandoff(
        tracker,
        lambda _: admission,
        _UnusedResources(),
        _UnusedResources(),
        status=bridge,
        uow_factory=_forbidden_receipt_factory,
        status_repository=repository,
    )
```

Its actual mutation originals continue to come from each test's database. Do not change its 28 existing `_owner` callers or weaken repository assertions.

### Site 6: source-less bridge mechanics fixture

Add these helpers after `_Resources` in `tests/integration/search/test_search_status_bridge_transactions.py`:

```python
def _forbidden_receipt_factory():
    raise AssertionError("bridge-only probe cannot open receipt storage")


class _ForbiddenReceiptWriter:
    def transition_in_uow(
        self, uow, *, key, expected_revision, phase, validation_entered, event, ownership
    ):
        raise AssertionError("bridge-only probe cannot write receipt close")

```

Replace the construction in `_owner`:

```python
    handoff = _OperationHandoff(
        tracker,
        lambda _: admission,
        _Resources(),
        _Resources(),
        status=bridge,
        uow_factory=_forbidden_receipt_factory,
        status_repository=_ForbiddenReceiptWriter(),
    )
```

### Receipt prerequisites for bridge tests

Add this complete passive dependency bundle and positive owner helper immediately after `_owner`. This is an additional deliberately real construction, not a bypass of site 6. Do not begin a body in this helper: the weak-owner test must still begin in its actual child task.

```python
@dataclass(frozen=True, slots=True)
class _ReceiptDependencies:
    original_factory: Any
    repository: Any
    evidence: Any
    originals: list[Any]


def _receipt_owner(database):
    from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
    from tuntun_core.services.budget.evidence import BudgetEvidenceService

    clock = FakeClock(NOW)
    bridge = _SearchStatusBridge(process_epoch=uuid4(), clock=clock)
    status = bridge._worker_facet()
    evidence = BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock)
    repository = SqlSearchStatusRepository(budget_evidence=evidence, clock=clock, status=status)
    originals = []

    def original_factory():
        original = database.factory()
        originals.append(original)
        return original

    tracker = PrivacyOperationTracker(None, max_turns=2)
    admission = SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4())
    tracker.admit_turn(household_id=admission.household_id, turn_id=admission.turn_id, permit=None)
    handoff = _OperationHandoff(
        tracker,
        lambda _: admission,
        _Resources(),
        _Resources(),
        status=bridge,
        uow_factory=original_factory,
        status_repository=repository,
    )
    dependencies = _ReceiptDependencies(original_factory, repository, evidence, originals)
    return handoff, bridge, admission, dependencies
```

Replace `_receipt_cursor` with this full function. It preserves the actual signer, all existing emitted-candidate assertions, `_outcome`, `_assert_bound`, first-error preservation and passive `_Owner` identity; it drains only originals created by this invocation.

```python
async def _receipt_cursor(
    database: _Database,
    handoff: _OperationHandoff,
    bridge: _SearchStatusBridge,
    record: Any,
    catalog: Any,
    reservation_permits: list[Any] | None = None,
    *,
    dependencies: _ReceiptDependencies,
) -> _Candidate:
    """Produce a genuine owned receipt before isolated bridge cleanup mechanics."""
    from tuntun_core.services.budget.guard import BudgetGuard
    from tuntun_core.services.providers.review import SqlcipherCurrentProviderReviews
    from tuntun_core.services.search.consent_budget import SearchBudgetService

    from tests.fixtures.search_status_owned import _Owner, _RuntimeIdentities
    from tests.integration.search import test_search_status_receipt_signing as signing

    # Local signing import avoids the WAIT_SECONDS import cycle.
    handoff.check(record)
    clock, status = bridge.clock, bridge._worker_facet()
    repository, evidence = dependencies.repository, dependencies.evidence
    originals = dependencies.originals
    original_offset = len(originals)
    assert handoff._uow_factory is dependencies.original_factory
    assert handoff._status_repository is repository
    assert repository._status is status
    guard = BudgetGuard(
        dependencies.original_factory,
        clock,
        catalog,
        SqlcipherCurrentProviderReviews(_RuntimeIdentities()),
        evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    service = SearchBudgetService(guard, status=status, status_repository=repository)
    owner = _Owner(handoff, record, status, repository, guard, service, clock, evidence, originals)
    observed: dict[str, Any] = {}
    record_candidate = _WorkerFacet._record_candidate

    def observe(facet, permit, tx, *, candidate):
        result = record_candidate(facet, permit, tx, candidate=candidate)
        if facet is status and type(permit) is SearchStatusMutationPermit:
            if permit._event == "bind_reservation":
                observed["reservation"] = permit
            elif permit._event == "bind_receipt":
                observed["receipt"] = candidate
        return result

    primary = None
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(_WorkerFacet, "_record_candidate", observe)
            route, sources = await signing._validated(database, owner)
            store, _, _, receipt_originals = signing._stores(database, owner)
            draft = signing._draft(route, clock.now(), "answered_with_citations")
            permit, prepared = await signing._prepare(
                owner, store, draft, sources, receipt_originals
            )
            result = await signing._record(store, owner, draft, permit)
            signing._outcome(owner, receipt_originals, permit, "committed")
            await signing._assert_bound(database, owner, permit, prepared, result)
        candidate = observed["receipt"]
        assert type(candidate) is _Candidate
        assert candidate.key == permit._key and candidate.revision == 6
        assert candidate.phase == "answered" and candidate.validation_entered
        assert candidate.sources == permit._sources
        assert candidate.terminal_source_kind == "receipt"
        assert candidate.terminal_source_id == result.receipt_id
        if reservation_permits is not None:
            reservation_permits.append(observed["reservation"])
        return candidate
    except BaseException as error:
        primary = error
        raise
    finally:
        faults = []
        for original in originals[original_offset:]:
            try:
                await original.aclose()
            except BaseException as error:
                faults.append(error)
        if faults:
            if primary is None:
                raise faults[0]
            with suppress(BaseException):
                BaseException.add_note(primary, "Receipt fixture original drainage also failed.")
```

Change only these exact setup/call lines in the six existing receipt-dependent test functions; retain every original body assertion, including wrong-task bind/ack/retry, weak reference collection, source snapshot equality, probe rollback/retry, cleanup scopes and bounded turnover assertions.

In `test_real_finish_seals_one_completion_permit_and_acknowledgment_gates_replacement`:

```python
    handoff, bridge, admission, dependencies = _receipt_owner(database)
    record = handoff.begin(admission.turn_id)
    stale_start = handoff.status_start(record)
    terminal = await _receipt_cursor(
        database, handoff, bridge, record, catalog, dependencies=dependencies
    )
```

In `test_dead_weak_finish_owner_cannot_be_replaced_or_taken_over`, replace the outer `_owner` assignment and only the receipt call inside `finish_owner`:

```python
    handoff, bridge, admission, dependencies = _receipt_owner(database)
```

```python
        await _receipt_cursor(
            database, handoff, bridge, record, catalog, dependencies=dependencies
        )
```

Keep `record = handoff.begin(admission.turn_id)` inside `finish_owner`, the child task, and leave all weak-ref and wrong-task assertions untouched.

In `test_real_finish_failure_never_seals_completion`:

```python
    handoff, bridge, admission, dependencies = _receipt_owner(database)
    record = handoff.begin(admission.turn_id)
    await _receipt_cursor(
        database, handoff, bridge, record, catalog, dependencies=dependencies
    )
```

In `test_bounded_turnover_clears_retired_slot_and_never_revives_stale_permits`, replace the owner assignment and the receipt call respectively:

```python
    handoff, bridge, admission, dependencies = _receipt_owner(database)
```

```python
        terminal = await _receipt_cursor(
            database, handoff, bridge, record, catalog, old, dependencies=dependencies
        )
```

### Sites 7–10: all four inherited constructors

In `test_actual_cleanup_cause_generation_linearizes_at_worker_claim`, keep `base, bridge, admission = _owner()` and replace its `_ScriptedCleanup` construction:

```python
    handoff = _ScriptedCleanup(
        base.operations,
        base.resolve_admission,
        base.routes,
        base.citations,
        status=bridge,
        uow_factory=base._uow_factory,
        status_repository=base._status_repository,
    )
```

In `test_receipt_preserved_and_late_close_generation_needs_own_ack`, replace its setup through the receipt call:

```python
    base, bridge, admission, dependencies = _receipt_owner(database)
    handoff = _ScriptedCleanup(
        base.operations,
        base.resolve_admission,
        base.routes,
        base.citations,
        status=bridge,
        uow_factory=base._uow_factory,
        status_repository=base._status_repository,
    )
    record = handoff.begin(admission.turn_id)
    terminal = await _receipt_cursor(
        database, handoff, bridge, record, catalog, dependencies=dependencies
    )
```

In `test_finish_without_all_scopes_or_cause_ack_keeps_pending`, replace its setup through the receipt call:

```python
    base, bridge, admission, dependencies = _receipt_owner(database)
    handoff = _ScriptedCleanup(
        base.operations,
        base.resolve_admission,
        base.routes,
        base.citations,
        status=bridge,
        uow_factory=base._uow_factory,
        status_repository=base._status_repository,
    )
    record = handoff.begin(admission.turn_id)
    terminal = await _receipt_cursor(
        database, handoff, bridge, record, catalog, dependencies=dependencies
    )
```

In `test_terminal_cleanup_selection_requires_already_applied_resource_scopes`, keep `base, bridge, admission = _owner()` and replace its `_ScriptedCleanup` construction:

```python
    handoff = _ScriptedCleanup(
        base.operations,
        base.resolve_admission,
        base.routes,
        base.citations,
        status=bridge,
        uow_factory=base._uow_factory,
        status_repository=base._status_repository,
    )
```

### Site 11: indirect graph constructor

The table change at the start of Task 1 is the complete migration of this site. Preserve the original missing-`status` test alongside the two added cases. Preserve every existing `_ScriptedCleanup`, `_apply_candidate` and source-snapshot assertion: they remain isolated bridge mechanics and are never counted as genuine completion evidence.

### Existing answer-shell observing factory

The existing `tests/integration/search/test_search_status_answer_shells.py::_case` installs an observing factory after construction. Keep the newly required handoff dependency on that exact same factory, so its `originals` list also observes genuine close/completion originals. Add the single line shown below beside the three existing assignments; this returns the native original directly and does not introduce a UoW proxy.

```python
        f.workflow._uow_factory = factory
        f.handoff._uow_factory = factory
        f.orchestrator._uow_factory = factory
        f.receipts._uow_factory = factory
```

- [ ] Run every verification command below. Required-constructor GREEN proves the new dependency contract only, not receipt completion. Missing-argument, unexpected-keyword, fixture-construction or wrong owner-task exceptions in any migrated caller are regressions.


## Exact verification and review handback

- [ ] Capture the eight existing file bytes and hashes in a unique before-image directory before edits. Use a new manifest; never overwrite the final answer-wave manifest or its before-images.
- [ ] Record the constructor-contract RED before the production edit. It must be the actual missing-required-dependency contract mismatch, not an import or fixture failure.
- [ ] Run the complete affected-module gate after migration:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_graph.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_answer_shells.py --tb=short
```

Expected: all cases pass; existing warning, if present, is recorded. No selected case is waived.

- [ ] Run the explicit shared-owner regression gate once on final bytes:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_budget_writes.py tests/integration/search/test_search_status_budget_shell.py tests/integration/search/test_search_status_route_writes.py tests/integration/search/test_search_status_route_shell.py tests/integration/search/test_search_status_validation_transitions.py tests/integration/search/test_search_status_answer_path.py tests/integration/search/test_search_status_receipt_signing.py tests/integration/search/test_search_status_receipt_integrity.py --tb=short
```

Expected: all cases pass; no full Phase 1 or cleanup claim follows from this bounded selection.

- [ ] Run statics on the exact changed paths:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/services/search/workflow.py tests/fixtures/search_status_owned.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_graph.py tests/integration/search/test_search_status_answer_shells.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/services/search/workflow.py tests/fixtures/search_status_owned.py tests/unit/search/test_status_writes.py tests/integration/search/test_search_status_mutations.py tests/integration/search/test_search_status_bridge_transactions.py tests/integration/search/test_search_status_graph.py tests/integration/search/test_search_status_answer_shells.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/operation_handoff.py apps/core/src/tuntun_core/services/search/workflow.py
```

Expected: clean Ruff/check formatting and mypy success. Existing inherited config notes must be reported. Mechanical formatter is permitted only on these eight paths; any formatting change requires final-byte statics and covering tests.

- [ ] Produce a before-relative full-context diff for these eight files and a manifest of before/final hashes, plus the exact command/output/terminal-handle report at `.superpowers/sdd/search-receipt-wiring-implementation-report.md`. Do not use HEAD's already-dirty diff as this task's change set.
- [ ] Hand back all source/runtime ownership explicitly only after every started handle is terminal. No commits.
- [ ] Root obtains an independent spec/quality review against this task's exact diff and resolves its findings before accepting dependency wiring.
- [ ] Root verifies final identity and fresh graph/unit contract evidence after handback. Retain the known full cleanup, source-authentication and wider lifecycle failures; none is hidden by this prerequisite.

## Root self-review checklist

- [x] Cover all eleven original constructions and the existing answer-shell factory reassignment.
- [x] Preserve weak-owner begin inside its actual finishing task and real receipt prerequisites in all six functions/eight cases.
- [x] Keep original assertions, real native originals, exact same graph, no construction-time dispatch and required keyword contracts.
- [x] Scan for undefined helper references, incomplete code, and signature mismatch. Confirm the staged protocol matches the actual current repository rather than a nonexistent completion stub.
- [x] Confirm no durable-authentication or other major policy decision is inferred.

Root complete read2521ec/f87a78; placeholder scan f87a78 returned no matches.
The independent source-only eleven-site preflight confirmed constructor order,
owner-task preservation and the local signing import cycle. Its omitted-file/
unspecified-protocol findings were addressed by the complete production section;
the two unnecessary test completion stubs were removed. The required completion
protocol method remains a future genuine-implementation obligation, not a stub.
These are plan/source checks, not passing implementation evidence.
