# Receipt Completion Test and Constructor Implementation Plan Fragment

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prove authentic receipt completion for both decisions, authentic live cleanup for both decisions, and same-graph/same-household replacement for all four decision pairs, without changing existing mechanics-test meaning.

**Architecture:** Constructor-contract RED precedes required dependency wiring and its complete eleven-site migration. Behavioral RED then uses the actual workflow, receipt store, native original UoWs, route lifecycle, repository and bridge; transparent observations delegate to original methods and capture only genuine results.

**Tech Stack:** Existing Python, pytest/pytest-asyncio, SQLAlchemy and private SQLCipher fixture databases.

## Global Constraints

- This is a source-only proposed plan fragment, not an implementation or execution release.
- Work only in the existing `live-cloud-production-composition` worktree.
- Preserve all unrelated dirty work. No Git writes, commits, pushes, PRs, cleanup, installs, downloads, dependency synchronization or `uv run`.
- No external service, browser/listener, SSH, VPN/Reachy/provider action, native capture, installed database, Keychain or real credential access.
- One explicitly transferred Python/SQL/test/static owner; all other agents remain source-only. A live handle is never restarted because a wait expires.
- Real native originals and same-task exit/recovery only. No UoW proxy, fabricated transaction outcome, receipt, finance, terminal candidate or owner.
- No optional production completion writer, status bypass, public retry, service-held history, second lease, new cleanup task or generic mutation broker.
- Public observers remain read-only. No source repair/backfill or invented audit-backed terminal result. Unknown/incomplete outcomes stay fenced.
- All original tests retain their intent. No xfail/skip, caught-to-pass failure, fabricated cleanup bit or new graph to escape an unfinished predecessor.
- Adopted design identity: `docs/superpowers/specs/2026-09-23-search-receipt-completion-design.md`, SHA-256 `ecda7a5f0ca5590f30472cdfa78610451d41334919d072d983c5bfe1ae68f0e9`.
- Root must read, self-review and incorporate this fragment before any implementation release. Only root transfers runtime ownership.

---

## Task 1: Constructor contract RED, then all required wiring

**Files:**

- Modify: `tests/integration/search/test_search_status_graph.py`.
- Modify: `apps/core/src/tuntun_core/services/search/workflow.py`.
- Modify: `tests/fixtures/search_status_owned.py`.
- Modify: `tests/unit/search/test_status_writes.py`.
- Modify: `tests/integration/search/test_search_status_mutations.py`.
- Modify: `tests/integration/search/test_search_status_bridge_transactions.py`.
- Modify: `tests/integration/search/test_search_status_answer_shells.py`.

**Interfaces:**

- Consumes: adopted `_OperationHandoff(..., *, status, uow_factory, status_repository)` constructor, with exact storage names `_uow_factory` and `_status_repository`.
- Produces: all eleven literal/inherited/indirect constructor sites correctly wired; no completion behavior implemented by these changes.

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

- [ ] With runtime ownership explicitly released by root, run the graph constructor test using the repository's already-qualified Python executable and test invocation. The old constructor must fail: removing `uow_factory` leaves unexpected `status_repository`, and removing `status_repository` leaves unexpected `uow_factory`; neither exception matches the expected missing-required-argument error. The identity assertions also fail against old composition. Record these as constructor-contract RED, separate from completion behavior.
- [ ] Apply the required production constructor/protocol changes from the handoff fragment and migrate all eleven sites below before behavioral RED. There is no optional fallback.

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

    def mark_cleanup_complete_in_uow(self, uow, *, key, expected_revision, ownership):
        raise AssertionError("isolated ownership probe cannot write receipt completion")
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

    def mark_cleanup_complete_in_uow(self, uow, *, key, expected_revision, ownership):
        raise AssertionError("bridge-only probe cannot write receipt completion")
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

- [ ] Rerun the graph constructor gate after migrations. Require the complete existing graph module and isolated unit ownership module to pass before interpreting behavioral receipt RED. A missing-argument, unexpected-keyword, fixture-construction or wrong owner-task exception is not the intended behavioral RED.

## Task 2: Complete genuine completion integration module

**File:** Create `tests/integration/search/test_search_receipt_completion.py`.

**Interfaces:**

- Uses the existing `answer_fixture(database, clock, catalog, evidence, *, invoke, orchestrators)` and `_ReceiptFactory(fixture, branch)` unchanged.
- Uses `_owned_receipt_case(..., *, path="preparation")`, `_prepare`, `_record`, `_outcome`, `_assert_bound` for actual receipt preparation/recording.
- Uses `_actual_graph(database, clock, catalog, evidence)` for actual route lifecycle and both dynamic resolvers.
- Observes real bind/commit/exit/ack/finish methods without replacing originals, outcomes or candidates.
- Uses adopted completion method only indirectly through production normal answer/live cleanup. Thus initial tests reach genuine missing completion even before the private writer exists.

- [ ] Add the following complete new module after Task 1's constructor gate is stable.

```python
"""Genuine receipt completion and same-household replacement, using native originals."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.providers.privacy_admission import capture_privacy_permit
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_core.services.search.receipts import ControlledSearchReceiptStore
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteTurnLifecycle,
)
from tuntun_core.services.search.status_writes import SearchStatusMutationPermit
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch

from tests.fixtures.search_answer_path import _provider_context, answer_fixture
from tests.integration.search.test_openai_search_adapter import provider_response
from tests.integration.search.test_search_operation_handoff import _actual_graph
from tests.integration.search.test_search_receipts import _owned_receipt_case
from tests.integration.search.test_search_status_answer_path import _ReceiptFactory
from tests.integration.search.test_search_status_budget_writes import database, route_clock
from tests.integration.search.test_search_status_persistence import _select
from tests.integration.search.test_search_status_receipt_signing import (
    _assert_bound,
    _draft,
    _outcome,
    _prepare,
    _record,
    _resume,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]

BRANCHES = (
    ("answer", "answered_with_citations", "answered"),
    ("no_sources", "no_accepted_public_sources", "rejected"),
)


def _primitive_rows(tx, sql, parameters):
    rows = tuple(tuple(row) for row in tx.exec_driver_sql(sql, parameters).fetchall())
    assert all(
        value is None or type(value) in (str, bytes, int, float)
        for row in rows
        for value in row
    )
    return rows


def _row(tx, sql, parameters):
    row = tx.exec_driver_sql(sql, parameters).mappings().one_or_none()
    if row is None:
        return None
    values = dict(row)
    assert all(
        value is None or type(value) in (str, bytes, int, float)
        for value in values.values()
    )
    return values


def _state_in_uow(tx, route):
    # Current and index are read independently. The index has no cleanup column.
    current = _row(
        tx,
        "SELECT * FROM search_status_current WHERE household_id=?",
        (route.household_id.bytes,),
    )
    household = _row(
        tx,
        "SELECT * FROM search_status_household WHERE household_id=?",
        (route.household_id.bytes,),
    )
    index = _row(
        tx,
        "SELECT * FROM search_status_route_index WHERE route_authorization_id=?",
        (route.route_authorization_id.bytes,),
    )
    sources = (
        (
            "route",
            _primitive_rows(
                tx,
                "SELECT key,value_json,version,updated_at FROM runtime_settings WHERE key=?",
                (f"search.route.authorization.{route.route_authorization_id}",),
            ),
        ),
        (
            "receipt",
            _primitive_rows(
                tx,
                "SELECT key,value_json,version,updated_at FROM runtime_settings WHERE key=?",
                (f"search.receipt.{route.turn_id}",),
            ),
        ),
        (
            "reservation",
            _primitive_rows(
                tx,
                "SELECT * FROM budget_reservations WHERE id=? AND attempt_id=? ORDER BY id",
                (str(route.budget_reservation_id), str(route.attempt_id)),
            ),
        ),
        (
            "budget_turn",
            _primitive_rows(
                tx,
                "SELECT key,value_json,version,updated_at FROM runtime_settings WHERE key=?",
                (f"budget.turn.{route.budget_reservation_id}",),
            ),
        ),
        (
            "calls",
            _primitive_rows(
                tx,
                "SELECT * FROM provider_calls WHERE authorization_id=? "
                "OR budget_reservation_id=? OR attempt_id=? ORDER BY id",
                (
                    str(route.route_authorization_id),
                    str(route.budget_reservation_id),
                    str(route.attempt_id),
                ),
            ),
        ),
        (
            "ledger",
            _primitive_rows(
                tx,
                "SELECT * FROM cost_ledger WHERE reservation_id=? ORDER BY id",
                (str(route.budget_reservation_id),),
            ),
        ),
        (
            "consume",
            _primitive_rows(
                tx,
                "SELECT * FROM idempotency_receipts "
                "WHERE operation='search.route.consume' AND scope=? ORDER BY id",
                (str(route.route_authorization_id),),
            ),
        ),
    )
    return {"current": current, "household": household, "index": index, "sources": sources}


async def _state(database, route):
    async with database.factory() as original:
        result = await original.run_sync(lambda tx: _state_in_uow(tx, route))
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete
    return result


def _observe_native(monkeypatch, handoff):
    trace = SimpleNamespace(bindings=[], events=[], finishes=[])
    native_bind = _OperationHandoff.status_bind_transaction
    native_commit = AsyncUnitOfWork.commit
    native_exit = AsyncUnitOfWork.__aexit__
    native_ack = _OperationHandoff.status_acknowledge
    native_finish = _OperationHandoff.finish

    def binding(owner, record, permit, original):
        result = native_bind(owner, record, permit, original)
        if owner is handoff:
            assert type(original) is AsyncUnitOfWork
            observation = SimpleNamespace(
                record=record,
                permit=permit,
                original=original,
                task=asyncio.current_task(),
                acknowledgments=[],
            )
            trace.bindings.append(observation)
            trace.events.append(("bind", observation))
        return result

    async def commit(original):
        result = await native_commit(original)
        for observation in trace.bindings:
            if observation.original is original:
                assert asyncio.current_task() is observation.task
                assert original.transaction_outcome.state == "committed"
                assert not original.transaction_outcome.exit_complete
                trace.events.append(("commit", observation))
        return result

    async def exiting(original, exc_type, exc, tb):
        result = await native_exit(original, exc_type, exc, tb)
        for observation in trace.bindings:
            if observation.original is original:
                assert asyncio.current_task() is observation.task
                assert original.transaction_outcome.exit_complete
                trace.events.append(("exit", observation))
        return result

    def acknowledging(owner, record, permit):
        observations = [
            item for item in trace.bindings if item.record is record and item.permit is permit
        ]
        observation = observations[-1] if owner is handoff and observations else None
        if observation is not None:
            assert asyncio.current_task() is observation.task
        result = native_ack(owner, record, permit)
        if observation is not None:
            observation.acknowledgments.append(result)
            trace.events.append(("ack", observation))
            if result == "committed":
                assert observation.original.transaction_outcome.state == "committed"
                assert observation.original.transaction_outcome.exit_complete
                assert ("exit", observation) in trace.events
        return result

    def finishing(owner, record, disposition):
        task = asyncio.current_task()
        result = native_finish(owner, record, disposition)
        if owner is handoff:
            trace.finishes.append((record, disposition, result, task))
            trace.events.append(("finish", result))
        return result

    monkeypatch.setattr(_OperationHandoff, "status_bind_transaction", binding)
    monkeypatch.setattr(AsyncUnitOfWork, "commit", commit)
    monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", exiting)
    monkeypatch.setattr(_OperationHandoff, "status_acknowledge", acknowledging)
    monkeypatch.setattr(_OperationHandoff, "finish", finishing)
    return trace


def _assert_order(trace, record, expected_events):
    observations = [item for item in trace.bindings if item.record is record]
    actual = [
        item.permit._event
        for item in observations
        if type(item.permit) is SearchStatusMutationPermit
        and item.permit._event in {"bind_receipt", "close_requested", "mark_cleanup_complete"}
    ]
    assert actual == expected_events
    selected = [
        item
        for item in observations
        if type(item.permit) is SearchStatusMutationPermit
        and item.permit._event in expected_events
    ]
    for item in selected:
        assert item.acknowledgments == ["committed"]
        events = [name for name, value in trace.events if value is item]
        assert events == ["bind", "commit", "exit", "ack"]
        assert item.original.transaction_outcome.state == "committed"
        assert item.original.transaction_outcome.exit_complete
    finishes = [item for item in trace.finishes if item[0] is record]
    assert len(finishes) == 1
    _, _, completion, task = finishes[0]
    assert type(completion) is SearchStatusMutationPermit
    assert completion._owner_kind == "finish"
    assert completion._event == "mark_cleanup_complete"
    completion_write = [item for item in selected if item.permit is completion]
    assert len(completion_write) == 1 and completion_write[0].task is task
    assert trace.events.index(("finish", completion)) < trace.events.index(
        ("bind", completion_write[0])
    )
    for previous, following in zip(selected, selected[1:]):
        assert trace.events.index(("ack", previous)) < trace.events.index(("bind", following))
    return completion


def _assert_retired(record):
    assert record.lease is None and record.cleanup is None and record.plan is None
    slot = record.status
    assert slot.retired and slot.finish_attempted
    assert slot.body_task is None and slot.finish_owner_ref is None
    assert slot.attempt is None and slot.start is None and slot.cursor is None
    assert slot.finish_permit is None and slot.acknowledged is None


def _assert_terminal(before, after, *, phase, revision):
    assert before["current"]["revision"] == before["index"]["revision"] == 6
    assert before["current"]["cleanup_complete"] == 0
    assert before["current"]["phase"] == before["index"]["phase"] == phase
    assert before["current"]["context_session_id"] is None
    assert before["current"]["validation_entered"] == before["index"]["validation_entered"] == 1
    assert all(rows for _, rows in before["sources"])
    expected_current = dict(before["current"])
    expected_current.update(
        revision=revision,
        cleanup_complete=1,
        transitioned_at=after["current"]["transitioned_at"],
    )
    assert after["current"] == expected_current
    assert after["current"]["transitioned_at"] >= before["current"]["transitioned_at"]
    expected_index = dict(before["index"])
    expected_index["revision"] = revision
    assert after["index"] == expected_index
    assert "cleanup_complete" not in after["index"]
    assert after["household"] == before["household"]
    assert after["sources"] == before["sources"]


def _observe_receipts(monkeypatch, fixture, observations):
    native_record = ControlledSearchReceiptStore.record

    async def record(store, draft, **kwargs):
        result = await native_record(store, draft, **kwargs)
        if kwargs["handoff"] is fixture.workflow._handoff:
            owner = kwargs["record"]
            permit = kwargs["ownership"]
            assert owner.status.cursor.revision == 6
            assert owner.status.attempt is None
            assert owner.status.acknowledgment == "committed"
            assert owner.status.acknowledged is permit
            assert not owner.status.cursor.cleanup_complete
            observations.append(
                SimpleNamespace(
                    record=owner,
                    receipt=result,
                    permit=permit,
                    route=draft.route,
                    before=await _state(fixture.database, draft.route),
                )
            )
        return result

    monkeypatch.setattr(ControlledSearchReceiptStore, "record", record)


async def _assert_selected(fixture, route, receipt, revision, phase):
    selected = await _select(fixture.database, fixture.repository, route.household_id)
    assert selected.phase == phase
    assert selected.revision == revision and selected.validation_entered
    assert selected.search_receipt_id == receipt.receipt_id
    assert selected.receipt_outcome == receipt.decision_code
    assert selected.route_authorization_id == route.route_authorization_id
    assert selected.reservation_id == route.budget_reservation_id
    return selected


@pytest.mark.parametrize(("branch", "decision", "phase"), BRANCHES)
async def test_normal_full_workflow_completes_after_actual_receipt_exit_and_ack(
    database, route_clock, catalog, budget_evidence, monkeypatch, branch, decision, phase
):
    async def invoke(payload):
        return provider_response()

    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=invoke,
        orchestrators=lambda f: _ReceiptFactory(f, branch),
    ) as f:
        trace = _observe_native(monkeypatch, f.workflow._handoff)
        receipts = []
        _observe_receipts(monkeypatch, f, receipts)
        plan = await f.workflow.decide(f.admission.turn_id, _provider_context())
        assert type(plan) is ControlledSearchPlannedBranch
        answer = await f.workflow.answer(f.admission.turn_id, plan)
        assert answer is not None and len(receipts) == 1
        observed = receipts[0]
        assert observed.receipt.decision_code == decision
        assert await f.receipts.load_for_turn(f.admission.turn_id) == observed.receipt
        _assert_retired(observed.record)
        assert observed.record.phase == "SUCCEEDED"
        completion = _assert_order(
            trace, observed.record, ["bind_receipt", "mark_cleanup_complete"]
        )
        assert completion._expected_revision == 6
        assert completion._sources == observed.permit._sources
        after = await _state(database, plan.route)
        _assert_terminal(observed.before, after, phase=phase, revision=7)
        selected = await _assert_selected(f, plan.route, observed.receipt, 7, phase)
        assert selected.operation_key == completion._key


@pytest.mark.parametrize(("branch", "decision", "phase"), BRANCHES)
async def test_live_owner_close_preserves_receipt_then_completes_in_cleanup_task(
    database, route_clock, catalog, budget_evidence, monkeypatch, branch, decision, phase
):
    del branch
    async with _owned_receipt_case(database, route_clock, catalog, budget_evidence) as f:
        trace = _observe_native(monkeypatch, f.handoff)
        draft = _draft(f.route, f.route.issued_at, decision)
        permit, prepared = await _prepare(f, f.receipts, draft, f.sources, f.originals)
        receipt = await _record(f.receipts, f, draft, permit)
        _outcome(f, f.originals, permit, "committed")
        await _assert_bound(database, f, permit, prepared, receipt)
        before = await _state(database, f.route)
        lifecycle = SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=SearchRouteRevocationEffects(
                f.identity_container.search_route_revocation_outbox
            ),
            clock=route_clock.now,
        )
        f.workflow._route_lifecycle = f.handoff.routes = lifecycle
        assert f.record.phase == "ANSWERING" and f.record.status.attempt is None
        assert all(item.original.transaction_outcome.exit_complete for item in trace.bindings)
        producer_task = asyncio.current_task()
        # All genuine producer work is awaited. Publish its actual suspension;
        # no status candidate, completion bit or finishing task is substituted.
        assert f.record.lease is not None and f.record.producer_quiescent is not None
        f.record.lease.suspend_body()
        f.handoff.status._suspend(f.record.status)
        f.record.producer_quiescent.set_result(None)
        try:
            await f.workflow.close_turn(f.route.turn_id, "cancel")
        finally:
            assert (await _state(database, f.route))["sources"] == before["sources"]
            assert await f.receipts.load_for_turn(f.route.turn_id) == receipt
        _assert_retired(f.record)
        assert f.record.phase == "CLOSED"
        completion = _assert_order(
            trace, f.record, ["bind_receipt", "close_requested", "mark_cleanup_complete"]
        )
        assert completion._expected_revision == 7
        assert completion._sources == permit._sources
        close = [
            item
            for item in trace.bindings
            if type(item.permit) is SearchStatusMutationPermit
            and item.permit._event == "close_requested"
        ]
        assert len(close) == 1
        assert close[0].permit._owner_kind == "cleanup"
        assert close[0].permit._expected_revision == 6
        assert close[0].permit._sources == permit._sources
        assert close[0].task is not producer_task
        assert trace.finishes[0][3] is close[0].task
        after = await _state(database, f.route)
        _assert_terminal(before, after, phase=phase, revision=8)
        selected = await _assert_selected(f, f.route, receipt, 8, phase)
        assert selected.operation_key == completion._key
        with pytest.raises(PermissionError):
            await _resume(f.receipts, f)
        assert (await _state(database, f.route)) == after


@pytest.mark.parametrize(("a_branch", "a_decision", "a_phase"), BRANCHES)
@pytest.mark.parametrize(("b_branch", "b_decision", "b_phase"), BRANCHES)
async def test_same_graph_same_household_all_four_receipt_outcome_pairs(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    a_branch,
    a_decision,
    a_phase,
    b_branch,
    b_decision,
    b_phase,
):
    async with _actual_graph(database, route_clock, catalog, budget_evidence) as f:
        facade, handoff = f.workflow, f.workflow._handoff
        graph = (facade, handoff, f.bridge, f.repository, facade._uow_factory, f.tracker)
        assert handoff._uow_factory is facade._uow_factory
        assert handoff._status_repository is f.repository
        trace = _observe_native(monkeypatch, handoff)
        receipts = []
        _observe_receipts(monkeypatch, f, receipts)
        facade._orchestrator_factory = _ReceiptFactory(f, a_branch)
        a_admission = f.admission
        a_plan = await facade.decide(a_admission.turn_id, _provider_context())
        a_record = handoff.current
        a_start = a_record.status.start
        assert await facade.answer(a_admission.turn_id, a_plan) is not None
        assert len(receipts) == 1
        a_receipt = receipts[0].receipt
        assert a_receipt.decision_code == a_decision
        _assert_retired(a_record)
        a_completion = _assert_order(
            trace, a_record, ["bind_receipt", "mark_cleanup_complete"]
        )
        a_done = await _state(database, a_plan.route)
        _assert_terminal(receipts[0].before, a_done, phase=a_phase, revision=7)
        a_selected = await _assert_selected(f, a_plan.route, a_receipt, 7, a_phase)

        f.tracker.seal_turn(a_record.binding).require_drained()
        f.tracker.retire_turn(a_record.binding)
        f.admission = SessionAdmission(
            a_admission.household_id,
            uuid4(),
            context_session_id=a_admission.context_session_id,
        )
        f.tracker.admit_turn(
            household_id=f.admission.household_id,
            turn_id=f.admission.turn_id,
            permit=capture_privacy_permit(f.privacy),
        )
        facade._resolve_admission = lambda turn: f.admission
        handoff.resolve_admission = facade._resolve_admission
        facade._orchestrator_factory = _ReceiptFactory(f, b_branch)
        original_start = facade._start_status
        starts = []

        async def observe_start(record, *, ownership):
            await original_start(record, ownership=ownership)
            assert record.status.attempt is None
            assert record.status.acknowledgment == "committed"
            starts.append(await _state(database, a_plan.route))

        monkeypatch.setattr(facade, "_start_status", observe_start)
        b_plan = await facade.decide(f.admission.turn_id, _provider_context())
        assert type(b_plan) is ControlledSearchPlannedBranch
        b_record = handoff.current
        assert b_record is not a_record and b_record.admission == f.admission
        assert len(starts) == 1
        started = starts[0]
        assert started["index"] == a_done["index"]
        assert started["sources"] == a_done["sources"]
        current = started["current"]
        assert current["household_id"] == a_admission.household_id.bytes
        assert current["operation_id"] != a_done["current"]["operation_id"]
        assert current["admission_sequence"] == a_done["current"]["admission_sequence"] + 1
        assert current["turn_id"] == f.admission.turn_id.bytes
        assert current["context_session_id"] == f.admission.context_session_id.bytes
        assert (current["revision"], current["phase"], current["validation_entered"]) == (
            0,
            "starting",
            0,
        )
        assert current["cleanup_complete"] == 0
        assert all(
            current[name] is None
            for name in (
                "reservation_id",
                "route_authorization_id",
                "receipt_id",
                "decision_audit_receipt_id",
            )
        )
        assert started["household"]["last_sequence"] == a_done["household"]["last_sequence"] + 1
        assert started["household"]["current_operation_id"] == current["operation_id"]
        assert started["household"]["current_sequence"] == current["admission_sequence"]

        before_stale = await _state(database, b_plan.route)
        with pytest.raises(PermissionError, match="search_plan"):
            await facade.answer(f.admission.turn_id, a_plan)
        for stale in (a_start, receipts[0].permit, a_completion):
            async with database.factory() as original:
                with pytest.raises(PermissionError):
                    await original.run_sync(
                        lambda tx, token=stale: f.bridge._worker_facet().claim(token, tx)
                    )
                await original.rollback()
            assert original.transaction_outcome.state == "rolled_back"
            assert original.transaction_outcome.exit_complete
        with pytest.raises(PermissionError):
            handoff.status_start(a_record)
        with pytest.raises(PermissionError):
            handoff.status_acknowledge(a_record, a_completion)
        with pytest.raises(PermissionError):
            handoff.status_retry(a_record, a_completion)
        assert await _state(database, b_plan.route) == before_stale
        assert handoff.current is b_record and b_record.plan is b_plan

        assert await facade.answer(f.admission.turn_id, b_plan) is not None
        assert len(receipts) == 2 and receipts[1].record is b_record
        b_receipt = receipts[1].receipt
        assert b_receipt.decision_code == b_decision
        _assert_retired(b_record)
        _assert_order(trace, b_record, ["bind_receipt", "mark_cleanup_complete"])
        b_done = await _state(database, b_plan.route)
        _assert_terminal(receipts[1].before, b_done, phase=b_phase, revision=7)
        b_selected = await _assert_selected(f, b_plan.route, b_receipt, 7, b_phase)
        assert b_selected.operation_key != a_selected.operation_key
        assert b_selected.admission_sequence == a_selected.admission_sequence + 1
        retained_a = await _state(database, a_plan.route)
        assert retained_a["index"] == a_done["index"]
        assert retained_a["sources"] == a_done["sources"]
        assert retained_a["current"] == b_done["current"]
        assert await f.receipts.load_for_turn(a_admission.turn_id) == a_receipt
        assert await f.receipts.load_for_turn(f.admission.turn_id) == b_receipt
        assert (facade, handoff, f.bridge, f.repository, facade._uow_factory, f.tracker) == graph
        assert handoff._uow_factory is facade._uow_factory
        assert handoff._status_repository is f.repository
```

- [ ] Run this exact module before implementing completion behavior. Expected initial behavioral RED: full workflow leaves the authentic revision-6 owner unretired; live close cannot durably complete the authentic receipt; A→B stops at A's genuine missing completion. Constructor/missing-helper errors are test-plan defects and must be fixed before recording behavioral RED.
- [ ] After normal/live completion exists but before predecessor replacement exists, rerun the four A→B cases and retain their genuine second-stage RED at B admission to the same household. Do not change household or graph to obtain a pass.
- [ ] After completed-predecessor replacement exists, require all eight new cases to pass. Capture actual commands/results only under root's runtime release. New SQL here is read-only; these tests never seed status rows or cleanup bits.

## Task 3: Preserve and extend original acceptance assertions

### Original actual answer-path branches

In `tests/integration/search/test_search_status_answer_path.py`, retain the entire existing `test_all_actual_two_pass_branches_forward_owned_receipt` test, including all three branches, the original `record` wrapper and permit/fence/accounting pointer assertions, receipt load equality, and non-null outcome. Replace only its obsolete final pending-completion block with this complete block:

```python
        record = fixture.workflow._handoff.current
        slot = record.status
        assert slot.retired and slot.finish_attempted
        assert slot.cursor is None and slot.attempt is None
        assert slot.finish_permit is None and slot.finish_owner_ref is None
        assert slot.start is None and slot.acknowledged is None and slot.body_task is None
        assert record.lease is None and record.cleanup is None and record.plan is None

        def read(db):
            return (
                tuple(
                    db.exec_driver_sql(
                        "SELECT revision,phase,validation_entered,cleanup_complete,"
                        "context_session_id,receipt_id FROM search_status_current "
                        "WHERE household_id=? AND turn_id=?",
                        (fixture.admission.household_id.bytes, fixture.admission.turn_id.bytes),
                    ).one()
                ),
                tuple(
                    db.exec_driver_sql(
                        "SELECT revision,phase,validation_entered,receipt_id "
                        "FROM search_status_route_index WHERE route_authorization_id=?",
                        (plan.route.route_authorization_id.bytes,),
                    ).one()
                ),
            )

        async with database.factory() as original:
            current, index = await original.run_sync(read)
            await original.rollback()
        phase = "answered" if branch == "answer" else "rejected"
        assert current == (7, phase, 1, 1, None, observed[0].receipt_id.bytes)
        assert index == (7, phase, 1, observed[0].receipt_id.bytes)
```

### Original ordinary-close receipt test

In `tests/integration/search/test_search_receipts.py::test_completed_receipt_survives_ordinary_turn_close`, preserve every receipt/accounting/route/outbox/resource/retired-owner assertion and preserve its `try/finally` so failures never hide accounting drift. Its last `_cursor(f)[4] is True` assumes a retained cursor and conflicts with the required cleared retired slot. Replace only that final line with:

```python
        assert f.record.status.retired and f.record.status.cursor is None
        assert f.record.status.attempt is None and f.record.status.finish_permit is None

        def completed(db):
            return (
                tuple(
                    db.exec_driver_sql(
                        "SELECT revision,phase,validation_entered,cleanup_complete,"
                        "context_session_id,receipt_id FROM search_status_current "
                        "WHERE household_id=? AND turn_id=?",
                        (route.household_id.bytes, route.turn_id.bytes),
                    ).one()
                ),
                tuple(
                    db.exec_driver_sql(
                        "SELECT revision,phase,validation_entered,receipt_id "
                        "FROM search_status_route_index WHERE route_authorization_id=?",
                        (route.route_authorization_id.bytes,),
                    ).one()
                ),
            )

        async with database.factory() as original:
            current, index = await original.run_sync(completed)
            await original.rollback()
        phase = "answered" if decision_code == "answered_with_citations" else "rejected"
        assert current == (8, phase, 1, 1, None, receipt.receipt_id.bytes)
        assert index == (8, phase, 1, receipt.receipt_id.bytes)
```

The existing historical comments describing missing completion may be updated to describe the new durable requirement, but no existing check is removed except the obsolete cursor representation check, whose stronger replacement above verifies durable completion and retirement.

### Original two-pass next-turn helper

In `tests/integration/search/test_two_pass_search.py`, replace the complete helper with:

```python
async def _admit_next_owned_turn_after_finish(f):
    from uuid import uuid4

    from tuntun_core.services.providers.privacy_admission import capture_privacy_permit
    from tuntun_core.services.sessions.manager import SessionAdmission

    completion = f.handoff.finish(f.record, "SUCCEEDED")
    assert completion is not None
    await f.handoff._write_receipt_completion(f.record, ownership=completion)
    assert f.record.status.retired, "durable search finish has not retired the original owner"
    f.tracker.seal_turn(f.record.binding).require_drained()
    f.tracker.retire_turn(f.record.binding)
    f.admission = SessionAdmission(
        f.route.household_id, uuid4(), context_session_id=f.route.session_id
    )
    f.tracker.admit_turn(
        household_id=f.admission.household_id,
        turn_id=f.admission.turn_id,
        permit=capture_privacy_permit(f.privacy),
    )
    f.workflow._resolve_admission = lambda turn: f.admission
    f.handoff.resolve_admission = f.workflow._resolve_admission
```

Replace both existing invocations (in `test_new_turn_without_public_sources_clears_previous_turn_citations` and `test_cancellation_during_first_pass_closes_the_started_turn_registry`) with:

```python
        await _admit_next_owned_turn_after_finish(f)
```

The second test's later cancelled B can still expose an independent missing non-receipt Gate B terminalization. Report that accurately; neither this helper nor the new tests may relabel it receipt completion.

## Source-only self-review and handoff

The new module has two normal cases, two live-close cases and four A→B cases. All receipt proof originates from genuine source production. Snapshots preserve exact SQL primitive values for route, receipt, reservation, budget-turn binding, calls, ledger and consume rows; index cleanup is never invented. Native observers invoke the real methods and verify actual bind→commit→full exit→ack ordering and the one genuine finishing task. Normal tests use no cleanup fixture leaf, so `_NoResources` cannot become fake positive cleanup. Live close installs the real route lifecycle on both existing references. A→B retains one graph, one household and one session, changes both resolvers, uses the real privacy permit, verifies starting revision zero and no sources, keeps A's index/source bytes, and rejects A's authentic start/receipt/completion permits and old plan.

This fragment intentionally does not implement the separate native fault/supersession matrix or repository corruption/CAS tests assigned elsewhere. Their complete code is still required in the assembled plan. No Python, imports, SQL, tests or statics were executed while preparing this fragment. Source-reading review is not runtime verification.
