# Search Process Fixture Roots Implementation Plan

> **For agentic workers:** Use `superpowers:executing-plans` only after ROOT adopts this appendix with the mandatory process-guard plan. SOURCE-ONLY drafting does not authorize implementation or runtime.

**Goal:** Give the graph, cancellation and manual production-composition fixtures genuine acquired process roots for their actual SQLCipher database.

**Architecture:** Reuse the shared leased `_Database` for low-level search graphs and the genuine exact-target `_production_case` for real production construction. Carry the same configured process epoch into privacy authority construction; configure the process binding once before an operation slot. Keep all existing subject/capture behavior unchanged in this process-only slice.

**Tech Stack:** Existing Python/pytest/SQLCipher, `CoreProcessLease`, production container and process binding. No dependencies added.

## Global Constraints

- No subject activation, subject fields, synthetic subject snapshots, async `_owner` conversion or capture helper changes in this slice.
- No optional positive process bypass, engine-URL inference, new lease per operation, public restart proof or replacement process UUID as recovery evidence.
- Source-only plan; no source/test edits or runtime by this author.
- ROOT owns runtime, adoption, beforeimages and final verification. No Git writes, installed-state, provider/hardware/network/browser/native operations are authorized here.
- Existing financial, cancellation, cleanup and baseline assertions stay intact. These fixtures do not prove durable cleanup or restart recovery.
- Planned process commands have a 180-second bound; added asynchronous teardown waits are at most ten seconds.

## Required fixed interfaces

The main process plan provides:

```python
_SearchProcessBinding(*, lease: CoreProcessLease, factory: AsyncUnitOfWorkFactory,
                     database: Path, epoch: UUID)
bridge._configure_process_binding(binding)
```

The guard retains `_lease`, `_factory`, `_database`, `_epoch`; the bridge retains `_process_binding`. The constructor requires the actual held lease at `database.parent / "core-process.lock"`. Original/native target checks occur on actual start, not through fixture declarations.

ROOT's process-only shared `_Database` exposes `.engine`, `.factory`, `.path`, `.process_lease`, `.process_epoch`, plus `.additional_cleanup_tasks: list[asyncio.Task[None]]` with `field(default_factory=list)`. That list is retained by the same shared database custody as its factories and lease. Before factory shutdown, shared teardown requires each registered original cleanup task to be done and successful (`task.result()`), without another wait or replacement task. A pending, cancelled or failed cleanup retains every root and prohibits factory close, engine disposal, unlink and lease release. After successful cleanup, finish factory shutdown, dispose engine, remove exact scratch DB/WAL/SHM while exclusion is still held, then release the lease and remove custody. The main process plan owns this shared implementation. Do not import the later subject compatibility `_owner` implementation. This appendix does not modify `tests/fixtures/provider_routes.py`.

The same database custody also backs `.additional_cleanup_errors: list[BaseException]` with `field(default_factory=list)`. Shared teardown checks this list first, before cleanup tasks or any factory/native teardown, and raises its retained original error if nonempty. Failure to construct a cleanup task therefore cannot be mistaken for absence of cleanup ownership.

Exact owned implementation paths for this appendix:

```text
tests/integration/search/test_search_status_graph.py
tests/integration/search/test_search_process_binding_baseline.py  # narrow ROOT-approved fixture API only
tests/integration/search/test_controlled_search_workflow_composition.py  # _status_graph + status_graph only
tests/integration/search/test_search_operation_budget_drain.py
tests/integration/privacy/global_reconciliation_support.py
tests/integration/privacy/test_global_reconciliation_runtime.py
tests/integration/privacy/test_transport_reconciliation.py
tests/integration/api/test_guest_bootstrap.py
```

## Task 1: Make the genuine production graph use its real configured database

The old graph `_production` passed an unrelated `core.db` engine into a builder that independently chose another ApplicationPaths `data/tuntun.db`. Replace it with the real baseline fixture. ROOT approved the following narrow optional fixture API; baseline test bodies/assertions do not change.

- [ ] In `test_search_process_binding_baseline.py`, change only the `_production_case` signature and privacy construction/scanner lines:

```python
@asynccontextmanager
async def _production_case(tmp_path, clock, *, wrong_database=False, privacy=True):
```

Inside its existing `ProductionContainer.build` call use:

```python
privacy_post_response_enabled=privacy,
privacy_component_ports=_privacy_component_ports() if privacy else None,
privacy_audit_appender=_PrivacyAuditAppender() if privacy else None,
```

Replace its unconditional empty-index scanner with:

```python
if privacy:
    async with factory() as original:
        await original.run_sync(production._search_status_repository.install_legacy_index_in_uow)
        await original.commit()
```

Keep ROOT's corrected fixture teardown (current pre-edit hash `89ce25eda0d88b56f4151a5bb9e54931837416b6654024311e87c95583eed9c8`): original session/body teardown, factory close, engine disposal, then original lease release; preserve custody and primary on uncertainty. Default `privacy=True` preserves all three existing process baseline cases, including deliberate `wrong_database=True`. Record a fresh hash after this authorized helper-only edit.

- [ ] In `test_search_status_graph.py`, remove imports `sys`, `AsyncUnitOfWorkFactory`, both `_build_*production_container` helpers, `migrated_sqlcipher_engine`, and its `__all__` fixture-export line. Keep `suppress` only if still used elsewhere in the file. Add:

```python
from tests.integration.search.test_search_process_binding_baseline import _production_case
```

Replace the complete `_production` helper with:

```python
@asynccontextmanager
async def _production(tmp_path, clock, *, privacy=True):
    # Every genuine build owns a distinct actual database/application root.
    # Unique parent also supports nested home/foreign construction in one test.
    root = tmp_path / f"search-graph-{uuid4()}"
    root.mkdir(mode=0o700)
    async with _production_case(root, clock, privacy=privacy) as (production, factory):
        if privacy:
            binding = production._search_status_bridge._process_binding
            assert binding._lease is production.core_process_lease
            assert binding._factory is factory
            assert binding._database == root.resolve() / "search-process-binding" / "data" / "tuntun.db"
            assert binding._epoch == production.privacy_post_response.authority.state_snapshot().process_epoch
            production.core_process_lease.require_held()
        yield production, factory
```

Complete replacement for the first graph test (moves its empty-count evidence onto the actual configured database):

```python
@pytest.mark.asyncio
async def test_build_retains_closed_authority_graph_without_admission(tmp_path, clock):
    async with _production(tmp_path, clock) as (production, factory):
        assert _status_row_counts(factory._engine) == (0, 0, 0)
        _assert_unadmitted(production)
        lifecycle, bridge, repository = _graph(production)
        authority = production.privacy_post_response.authority
        before = authority.state_snapshot()
        assert authority.state_snapshot() == before
        assert lifecycle.observe().process_epoch is before.process_epoch
        assert bridge.process_epoch is before.process_epoch
        assert bridge.clock is clock
        assert repository._clock is clock
        assert repository._budget_evidence is production.core.budget_evidence
        assert repository._status is bridge._worker_facet()
        assert production.core.sqlcipher_uow_factory is factory
        assert production.controlled_search is None
        assert _status_row_counts(factory._engine) == (0, 0, 0)
```

In the remaining tests in **this file only**:

1. Remove the now-unused `migrated_sqlcipher_engine` function parameter.
2. Replace every `_production(tmp_path, migrated_sqlcipher_engine.engine, clock` with `_production(tmp_path, clock`, preserving `privacy=False` and all other keywords.
3. Replace the two remaining `_status_row_counts(migrated_sqlcipher_engine.engine)` calls with `_status_row_counts(factory._engine)` within their existing live helper scope.
4. In `test_fresh_real_containers_have_distinct_authority_epochs_and_private_leases`, replace the obsolete shared-database comment with: `# Each build has a separate actual scratch database, private root and epoch; the preceding helper fully closes before sequential reuse.`

The nested foreign-runtime test still constructs two genuine roots, keeps the same receiver-root denial assertion and verifies the foreign producer is untouched. No installed runtime or test-only fake process lease is introduced. Baseline import paths were source-checked: baseline imports shared budget fixture, not graph; this adds no cycle.

## Task 2: Explicit process roots in `_status_graph` and its ordinary fixture

The helper is defined in `test_controlled_search_workflow_composition.py`, not in `test_search_status_graph.py`. Add `_SearchProcessBinding` import from `tuntun_core.bootstrap.search_process_binding` and replace the helper with:

```python
def _status_graph(database, clock, evidence):
    """Exact passed fixture roots; caller owns original transaction lifetime."""
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(_SearchProcessBinding(
        lease=database.process_lease, factory=database.factory,
        database=database.path, epoch=database.process_epoch,
    ))
    repository = SqlSearchStatusRepository(
        budget_evidence=evidence, clock=clock, status=bridge._worker_facet(),
    )
    return {"uow_factory": database.factory, "status": bridge, "status_repository": repository}
```

In its `status_graph` fixture, replace only:

```python
graph = _status_graph(database, FakeClock(NOW), budget_evidence)
```

Keep actual legacy-index installation and all current synthetic workflow dependencies unchanged. No subject source is configured by this helper in the process-only slice.

## Task 3: Cancellation and privacy callers use the same leased database

- [ ] In `test_search_operation_budget_drain.py`, import/export the shared fixture alias:

```python
from tests.integration.search.test_search_status_budget_writes import database as search_database
```

Append `search_database` to an existing `__all__`, or use `__all__ = ["search_database"]` if absent. Add the following module-local fixture, intentionally shadowing the provider-route plugin fixture only in this module:

```python
@pytest_asyncio.fixture
async def route_uow_factory(search_database):
    # Shared database fixture owns shutdown/lease; no independent factory here.
    yield search_database.factory
```

Add `search_database` to `search_harness` parameters and replace its graph call with:

```python
assert route_uow_factory is search_database.factory
graph = composition._status_graph(search_database, route_clock, budget_evidence)
```

All three existing tests retain the `route_uow_factory` argument; it now resolves to this exact same factory as the harness. Preserve their reservation barriers, commits, wrapper ownership, cancellation and genuine settlement assertions. No other provider-route fixture changes.

- [ ] In `global_reconciliation_support.py`, import `UUID` alongside `uuid4`, add keyword `process_epoch: UUID | None = None` at the end of `make_native_case`, and replace only authority construction with:

```python
authority = PrivacyAuthorityStore(uuid4() if process_epoch is None else process_epoch)
```

This is an original test composition input, not a setter, public restart proof or replacement of an existing authority. Core, tracker, session manager, coordinator and reconciliation boundary still consume that one constructed authority.

- [ ] In `test_global_reconciliation_runtime.py`, add/export the shared `search_database` alias above. Add optional keyword-only `process_epoch: UUID | None = None` to `_native`, add optional keyword `process_epoch: UUID | None = None` to `_runtime`, and propagate exactly:

```python
# _native's existing make_native_case call:
process_epoch=process_epoch,

# _runtime's first statement:
native = _native(provider, provider_route_request, reachy, process_epoch=process_epoch)
```

Only in `test_controlled_search_pending_handoff_is_covered_before_budget_scan`, replace parameter `route_uow_factory` with `search_database`, insert `route_uow_factory = search_database.factory` as the first body statement, and change its existing runtime/graph construction to:

```python
runtime = _runtime(provider, provider_route_request, reachy=_SafeReachy(),
                   process_epoch=search_database.process_epoch)
# Existing native assignment, genuine reopen/session admission and search budget setup remain.
assert native.authority.state_snapshot().process_epoch == search_database.process_epoch
graph = search_case._status_graph(search_database, provider.clock, provider.evidence)
```

The test's provider namespace still holds that exact aliased factory. Keep every existing `_cleanup_native` step and pending-handoff/coverage assertion. Other tests retain their old factory and independently generated native epoch.

- [ ] In `test_transport_reconciliation.py`, import `sys`, add/export `search_database` as above, and add this one search-specific fixture. Do not change the existing general `case_factory`.

```python
_SEARCH_NATIVE_CUSTODY: list[dict[str, Any]] = []


@pytest_asyncio.fixture
async def search_native_case(search_database, route_clock, catalog, provider_reviews,
                             budget_evidence, provider_route_request):
    native = make_native_case(
        factory=search_database.factory, clock=route_clock, catalog=catalog,
        provider_reviews=provider_reviews, budget_evidence=budget_evidence,
        provider_defaults=load_provider_defaults(Path("config/providers/default.yaml")),
        route_request=provider_route_request, reachy=_Reachy(),
        process_epoch=search_database.process_epoch,
    )
    custody: dict[str, Any] = {"native": native, "cleanup_task": None}
    _SEARCH_NATIVE_CUSTODY.append(custody)
    try:
        yield native
    finally:
        primary = sys.exception()
        try:
            coroutine = native.aclose()
            try:
                task = asyncio.create_task(coroutine, name="search-native-fixture-close")
            except BaseException as construction_error:
                search_database.additional_cleanup_errors.append(construction_error)
                with suppress(BaseException):
                    coroutine.close()
                raise
            custody["cleanup_task"] = task
            search_database.additional_cleanup_tasks.append(task)
            done, _ = await asyncio.wait({task}, timeout=10)
            if task not in done:
                raise AssertionError("search native cleanup remains pending")
            task.result()
        except BaseException as cleanup:
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(primary, f"search native cleanup retained: {type(cleanup).__name__}")
        else:
            _SEARCH_NATIVE_CUSTODY.remove(custody)
```

Only `test_adapter_cancellation_closes_real_controlled_search_owner` changes its arguments to `(search_native_case: Any, search_database: Any)` and its first assignment to `case = search_native_case`. Replace its graph block with:

```python
assert case.core.sqlcipher_uow_factory is search_database.factory
assert case.authority.state_snapshot().process_epoch == search_database.process_epoch
graph = search_fixtures._status_graph(search_database, case.core.clock, case.core.budget_evidence)
```

Preserve real session opening, production adapter cancellation, task draining and all original assertions. The original cleanup task remains in `database.additional_cleanup_tasks`, including after successful local cleanup, so database teardown independently reads its real terminal result. A cleanup error retains native roots and propagates (or is attached to the primary); pending or failed cleanup also prevents outer database disposal/release. Cancellation of the fixture does not cancel the retained cleanup task. This is not a successful transport/durable cleanup receipt.

## Task 4: Manual controlled-search composition gets actual process roots

In `test_guest_bootstrap.py`, import `_SearchProcessBinding` and replace the `_SearchCore` constructor signature and beginning with:

```python
def __init__(self, clock, database, catalog, reviews, evidence) -> None:
    super().__init__(clock)
    factory = database.factory
    database.process_lease.require_held()
    self.privacy_authority = PrivacyAuthorityStore(database.process_epoch, observation_clock=clock)
```

Keep its existing genuine reopen, tracker/resilience/budget construction and other synthetic unrelated dependencies. Immediately after creating its existing `bridge`, add:

```python
bridge._configure_process_binding(_SearchProcessBinding(
    lease=database.process_lease, factory=factory, database=database.path,
    epoch=database.process_epoch,
))
```

Exactly these three test functions construct `_SearchCore`:

```text
test_production_container_composes_controlled_search_runtime_and_installs_routes
test_controlled_search_first_pass_receives_production_web_search_breaker
test_controlled_search_composition_rolls_back_active_canceller_on_adapter_failure
```

In those functions only, use:

```python
core = _SearchCore(clock, database, catalog, provider_reviews, budget_evidence)
process_lease = database.process_lease
```

Keep `_Startup(process_lease)` and `ProductionContainer(core_process_lease=process_lease, ...)` referring to that same acquired instance. Remove the now-unnecessary `# type: ignore[arg-type]` on only those three concrete `core_process_lease` keyword lines. All other object leases in non-search/forged-runtime tests keep their original negative-purpose scope; do not blanket-replace them. The shared database fixture owns lease/native teardown; these three tests must not independently release its lease.

## Task 5: Frozen source checks and finite gates

- [ ] ROOT checks exact `_status_graph` callers (ordinary fixture plus three external callers) all pass database objects; no old `factory, process_epoch=` call remains. Verify source retention metadata, same factory and epoch at each call.
- [ ] Verify the main process-only shared `_Database` implementation is in place before collection. This appendix requires only its process metadata, not later subject capture.
- [ ] Run separate bounded gates only after full plan adoption:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_process_binding_baseline.py tests/integration/search/test_search_status_graph.py
.venv/bin/pytest -q tests/integration/search/test_search_operation_budget_drain.py tests/integration/privacy/test_global_reconciliation_runtime.py::test_controlled_search_pending_handoff_is_covered_before_budget_scan tests/integration/privacy/test_transport_reconciliation.py::test_adapter_cancellation_closes_real_controlled_search_owner
.venv/bin/pytest -q tests/integration/api/test_guest_bootstrap.py::test_production_container_composes_controlled_search_runtime_and_installs_routes tests/integration/api/test_guest_bootstrap.py::test_controlled_search_first_pass_receives_production_web_search_breaker tests/integration/api/test_guest_bootstrap.py::test_controlled_search_composition_rolls_back_active_canceller_on_adapter_failure
```

Each command uses ROOT's existing 180-second process-group runner, not an unbounded shell. Expected: existing assertions pass against the actual process guard, including the two formerly-RED baseline denials. This is not a claim of execution, subject durability, installed activation, hardware safety or whole-phase completion. Scope Ruff/format and any existing typed-file gate to the changed paths; save exact raw results and hashes.
