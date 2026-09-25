# Genuine Search Subject Fixture Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. This appendix is source-only until ROOT adopts it with the durable admission plan and capture-helper plan.

**Goal:** Preserve existing owned budget, route, cancellation and accounting tests under mandatory genuine process/subject admission.

**Architecture:** The existing private SQLCipher database fixture owns one acquired lease and one epoch for its entire lifetime. Every inline async owner uses the real capture helper and that same process root. Existing financial/source writers and negative cleanup tripwires remain unchanged.

**Tech Stack:** Existing Python 3.12 virtualenv, pytest, SQLCipher, real SessionManager and original UnitOfWork; no new dependencies.

## Global Constraints

- This is part of the indivisible durable search admission slice, not an optional test bypass.
- No Git writes, network, installed-state access, dependency operations, robot or VPN actions.
- ROOT retains all runtime. Source-only authors must not execute/import tests.
- Preserve all behavioral assertions, genuine original transactions and existing cleanup failures. Synthetic upstream identity and unrelated Reachy/budget teardown ports are explicitly isolated inputs, not installed recognition/safety proof.
- Use `apply_patch` for changes. Existing unrelated dirty work belongs to the user.
- No fixture may create a positive sidecar/current/status row or fabricate a subject snapshot.

## Task 1: Retain the process-first database lifetime

The earlier `2026-09-24-search-process-binding-first.md` slice now owns the complete shared `_Database`/`_database_at` implementation, including `.path`, `.process_lease`, `.process_epoch`, additional actual factories and retained native cleanup tasks. This durable-capture appendix must preserve that implementation, not replace it with an older two-field database or weaker teardown. No database code change is required by this task once the process-first slice is accepted.

The future capture implementation must register its actual retained teardown task with that owning database barrier before first wait. A failed or pending capture/session teardown cannot permit the parent fixture to dispose the engine, delete scratch files or release its process exclusion. The capture-helper plan now specifies this connection (SHA256 8dd014420576a83cef84c3a56934a3d419401f5e7b4f70400edcbf0a6db8b206): setup failure before yield and every cleanup failure register the original error in the shared sticky hold, and the genuine finish task registers before waiting. ROOT read the scoped correction 350299/bd409c/d3c522. This resolves that source-plan gap only; full durable activation still needs the complete combined plan, genuine regression and finite gates.

## Task 2: Genuine capture in the shared inline owner

Modify `tests/fixtures/search_status_owned.py`:

- Replace `contextmanager` import with `asynccontextmanager` (this file has no other sync context manager).
- Add imports `_SearchProcessBinding` from `tuntun_core.bootstrap.search_process_binding`, `SearchSubjectSnapshot` from `tuntun_core.services.search.subject_binding`, and `search_subject_capture` from `tests.fixtures.search_subject_capture`.
- Add `subject: SearchSubjectSnapshot` as the final `_Owner` field.
- Replace the entire `_owner` definition with this code. Capture helper is completely specified in `2026-09-24-search-subject-capture-fixture.md`, with real sessions/provider and teardown custody; it is not a stub.

```python
@asynccontextmanager
async def _owner(
    database, clock, catalog, evidence, *, hard=150_000_000, soft=100_000_000, admission=None
):
    # Async generator body executes inline in the actual TEST TASK.
    if admission is None:
        admission = SessionAdmission(
            uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False,
        )
    tracker = PrivacyOperationTracker(None, max_turns=2)
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(_SearchProcessBinding(
        lease=database.process_lease, factory=database.factory,
        database=database.path, epoch=database.process_epoch,
    ))
    status = bridge._worker_facet()
    repository = SqlSearchStatusRepository(budget_evidence=evidence, clock=clock, status=status)
    originals: list[AsyncUnitOfWork] = []

    def original_factory() -> AsyncUnitOfWork:
        original = database.factory()
        originals.append(original)
        return original

    guard = BudgetGuard(
        original_factory, clock, catalog,
        SqlcipherCurrentProviderReviews(_RuntimeIdentities()), evidence,
        hard_limit=hard, soft_limit=soft,
    )
    service = SearchBudgetService(guard, status=status, status_repository=repository)
    async with search_subject_capture(
        database, clock, bridge, tracker, admission, originals=originals,
    ) as capture:
        def resolve_admission(turn_id):
            active = capture.sessions.active
            return active if active is not None and active.turn_id == turn_id else None

        handoff = _OperationHandoff(
            tracker, resolve_admission, _NoResources(), _NoResources(), status=bridge,
            uow_factory=original_factory, status_repository=repository,
        )
        record = handoff.begin(capture.admission.turn_id, provider_context=capture.context)
        capture.record = record
        assert record.admission == capture.sessions.active
        yield _Owner(
            handoff, record, status, repository, guard, service, clock, evidence,
            originals, capture.subject,
        )
```

Remove the old manual `tracker.admit_turn`: the real session manager owns admission now. Do not change `_NoResources`, `_commit_status`, `start_deciding` or budget authority. Capture must not append its own setup transactions to `originals`, whose length existing tests use to observe budget/route work; it retains its own exact setup originals separately.

## Task 3: Convert only shared-owner call sites

Every listed call already occurs in an async test/function or inline async context manager. In exactly these files replace each `with _owner(` with `async with _owner(`, preserving the call arguments, indentation, bodies and assertions:

```text
tests/integration/search/test_search_status_budget_writes.py
tests/integration/search/test_search_status_budget_shell.py
tests/integration/search/test_search_status_route_writes.py
tests/integration/search/test_search_status_route_shell.py
tests/integration/search/test_search_status_route_policy.py
tests/integration/search/test_search_status_validation_transitions.py
tests/integration/search/test_search_status_start_replay.py
tests/integration/search/test_search_route_persistence.py
tests/integration/search/test_search_owned_route_empty_released.py
tests/integration/search/test_search_owned_route_entry_faults.py
tests/integration/search/test_search_accounting_verification.py
tests/integration/search/test_search_budget.py
tests/unit/budget/test_boundaries.py
```

Do not apply this replacement to `test_search_status_mutations.py` or `test_search_status_bridge_transactions.py`: their local helpers are different APIs and covered by the main durable plan. In validation-transitions `_lifetime` replace its stale "synchronous fixture" comment with "The inline async fixture enters the body in this actual test task." All existing outer finalizers still close their own originals before exiting `_owner`.

## Task 4: Bind the four factory-only sites to an owning fixture

No change to the broad provider-routes fixtures is needed. Add this explicit alias import in `tests/unit/budget/test_boundaries.py`, `tests/integration/search/test_search_budget.py` and `tests/integration/search/test_search_accounting_verification.py`:

```python
from tests.integration.search.test_search_status_budget_writes import database as search_database
```

Export `search_database` via each module's `__all__` (append to an existing list; otherwise create `__all__ = ["search_database"]`) so Ruff recognizes the intentionally imported pytest fixture.

In exactly these definitions replace parameter `async_uow_factory` with `search_database`:

```text
tests/unit/budget/test_boundaries.py::test_web_search_budget_requires_exact_current_provider_review_purpose
tests/unit/budget/test_boundaries.py::test_web_search_budget_uses_real_provider_review_price_and_inserts_reservation
tests/integration/search/test_search_budget.py::test_search_call_count_is_server_issued_and_exactly_one
tests/integration/search/test_search_accounting_verification.py::source_case
```

Insert this alias as the first body statement of those four definitions:

```python
async_uow_factory = search_database.factory
```

Replace their four `database = SimpleNamespace(factory=async_uow_factory)` statements with `database = search_database`. Existing review setup, reads, accounting repository and test assertions continue to use the exact same aliased original factory. Remove `SimpleNamespace` imports only when genuinely unused: accounting and search-budget still use it elsewhere. Other functions' provider-route `async_uow_factory` fixtures are unchanged.

In the two unit-budget functions, make the explicit random context IDs coherent with real sessions by replacing their admission construction with:

```python
admission = SessionAdmission(
    request.household_id, request.turn_id, context_session_id=uuid4(), one_turn_context=False,
)
```

## Task 5: Route inputs reflect the actual captured subject

Modify `_reserved_route` in `tests/integration/search/test_search_status_route_writes.py` by replacing only its two subject fields:

```python
subject_id=owner.subject.subject_id,
subject_authority_generation=owner.subject.subject_authority_generation,
```

In accounting `source_case.build` add those same two keyword lines inside the existing `values.update(...)` used to build `SearchRouteAuthorization`. In route-policy `_case`, add them inside the existing `state.context = context(...)` call. Do not change the budget/route ID, finance, timestamp, cancellation or immutable-input assertions.

### Preserve the mixed-selected-set negative without impossible subjects

`test_search_owned_route_entry_faults.py::_another_real_route` formerly replaces the second route's subject with the first route's subject despite a different random household. Real stored profiles cannot belong to both households. The test's intended boundary is an unowned mixed selection failing before any financial mutation; it does not need that impossible identity setup.

- Remove `_another_real_route`'s keyword-only `subject_id` parameter and `_changed` import.
- Replace its fabricated route line with `route = await _reserved_route(database, owner)`.
- In `test_unowned_mixed_selected_set_rejects_before_first_financial_mutation`, remove `subject_id=first_route.subject_id` from `_another_real_route(...)`.
- Add these assertions after both genuine routes exist and before consumption:

```python
assert first_route.subject_id != second_route.subject_id
assert first_route.household_id != second_route.household_id
```

- Change only that test's cleanup selector to `subject_id=None, purpose="web_search"`. Both genuinely admitted routes are selected. Keep its consumed minimum-ID route, exact owner-required exception, zero observed destructive statements, whole-DB equality, both cursor equality and no signal assertions unchanged. This is test selection, not a production policy expansion or target-only deletion qualification.

## Task 6: Finite compatibility verification

Existing body ownership, cancellation and financial assertions are the regression oracle. Runtime begins only after ROOT adopts the complete source/test checkpoint; no broad full-suite run.

First run the genuine production baseline unchanged:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_process_binding_baseline.py
```

Expected: all three cases PASS, including released-lease and wrong-native-target denials. Those two cases are already true RED on unchanged production (8e9d88).

Then run this exact shared-fixture representative gate under ROOT's 180-second process-group bound:

```sh
.venv/bin/pytest -q \
 tests/unit/budget/test_boundaries.py::test_web_search_budget_requires_exact_current_provider_review_purpose \
 tests/unit/budget/test_boundaries.py::test_web_search_budget_uses_real_provider_review_price_and_inserts_reservation \
 tests/integration/search/test_search_budget.py::test_search_call_count_is_server_issued_and_exactly_one \
 tests/integration/search/test_search_status_budget_writes.py::test_malformed_actual_ownership_rejects_before_any_source_insert \
 tests/integration/search/test_search_status_route_writes.py::test_wrong_authentic_owner_or_forged_capability_rejects_without_source_write \
 tests/integration/search/test_search_status_start_replay.py::test_exact_record_and_start_identity_rejects_without_read \
 tests/integration/search/test_search_accounting_verification.py::test_real_success_reopens_in_caller_uow_without_writes \
 tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_mixed_selected_set_rejects_before_first_financial_mutation
```

Expected all collected cases PASS. This is representative compatibility, not a claim that all cancellation/route shells have been exercised. The main durable plan adds explicit cancellation, source-integrity and own local-helper gates before acceptance.

For every changed file run scoped Ruff check and Ruff format --check. Production strict mypy selection belongs to the main durable plan. Save raw commands/results and final hashes. On setup failures report fixture defects separately from a behavioral regression; do not convert positive tests to denial expectations or weaken production checks.
