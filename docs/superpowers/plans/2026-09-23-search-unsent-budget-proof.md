# Read-only unsent-budget proof implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.

**Goal:** Supply one shared read-only unsent-budget classification for owned route removal without changing existing release behavior.

**Architecture:** Extract the current release helper's read/validation prefix into a private function. The writer consumes that function in its original transaction; future owned capture can consume it without mutations.

**Tech Stack:** Python 3.12, existing SQLCipher/SQLAlchemy native async UoW, pytest.

## Global Constraints

- Source/offline only in the existing linked worktree and existing `.venv`.
- Preserve dirty work; edit with apply_patch; no Git writes or commits.
- One named runtime owner; no install/sync/download/network/installed state/Keychain/provider/native capture/VPN/Reachy actions.
- Keep release helper signature, clock-validation ordering, error codes, SQL predicates and row-count checks unchanged.
- No schema, consent, identity, signing or public API changes.
- Both known lifecycle index failures remain required unresolved work; never remove, skip or weaken them.

### Task 1: Extract and verify the shared read-only proof

Read this task as the complete implementation brief. Root expressly transfers
sole Python/test/static runtime for this task. Binding constraints:

- Source/offline only in the existing linked worktree and existing `.venv`.
- Preserve dirty work; edit with apply_patch; no Git writes or commits.
- One named runtime owner; no install/sync/download/network/installed state/Keychain/provider/native capture/VPN/Reachy actions.
- Keep release helper signature, clock-validation ordering, error codes, SQL predicates and row-count checks unchanged.
- No schema, consent, identity, signing or public API changes.
- Both known lifecycle index failures remain required unresolved work; never remove, skip or weaken them.

**Files:**
- Modify `apps/core/src/tuntun_core/services/search/route_authorization.py` only around `_release_proven_unsent_search_route_budget_in_transaction`.
- Create `tests/integration/search/test_search_unsent_budget_proof.py`.
- Write `.superpowers/sdd/search-unsent-budget-proof-task-1-report.md` and a before-relative review diff/manifest.

**Interfaces:**
- Consumes the existing `_classify_proven_unsent_search_route`, `_budget_row_matches_route`, `_trusted_route_boundary_now`, and genuine `_real_route` fixture.
- Produces the private function below. This is a read observation, not ownership.

```python
def _prove_unsent_search_route_budget_in_transaction(
    db: UnitOfWorkProtocol,
    route: SearchRouteAuthorization,
) -> tuple[_SearchRouteConsumptionClass, UUID | None, str, bool]:
    """Read unsent accounting in this transaction; this is not write authority."""
```

- [ ] **Step 1: Preserve starting source and write native RED tests.**

Use an apply_patch-created before-copy of the one existing production file for
the review package (no Git snapshot writes). The test module imports these real
fixtures; expose imported fixture names with `__all__` as neighboring tests do:

```python
from tests.integration.search.test_search_route_persistence import _real_route
from tests.integration.search.test_search_status_budget_writes import database, route_clock
from tests.integration.search.test_search_status_route_writes import _snapshot, _sql, _writes
from tuntun_core.services.search import route_authorization as routes

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]
```

Write the positive test first. Obtain the new function with `getattr` inside the
test and assert it callable, so absence is an assertion RED rather than broken
collection. Remove this availability assertion after the implementation exists
if direct import improves the final test; retain exact initial RED evidence.

```python
@pytest.mark.parametrize("consumed", (False, True))
@pytest.mark.parametrize("released", (False, True))
async def test_native_unsent_proof_is_read_only(
    database, route_clock, catalog, budget_evidence, consumed, released
):
    prove = getattr(routes, "_prove_unsent_search_route_budget_in_transaction", None)
    assert callable(prove), "read-only unsent proof is missing"
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, route, adapter, signals
    ):
        expected_call = None
        if consumed:
            async with database.factory() as original:
                _, claim = await routes.SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                    original, route.route_authorization_id, route_clock.now()
                )
                expected_call = claim.provider_call_id
                await original.commit()
        if released:
            async with database.factory() as original:
                await original.run_sync(
                    lambda tx: routes._release_proven_unsent_search_route_budget_in_transaction(
                        tx, route, route_clock.now()
                    )
                )
                await original.commit()
        before = await _snapshot(database)
        async with database.factory() as original:
            def read(tx):
                classification, call_id, phase, already = prove(tx, route)
                return classification, None if call_id is None else call_id.bytes, phase, already
            with _sql(database) as statements:
                result = await original.run_sync(read)
            assert not _writes(statements)
        assert result == (
            "consumed" if consumed else "unconsumed",
            None if expected_call is None else expected_call.bytes,
            "finished" if released else "claim_begun" if consumed else "not_claimed",
            released,
        )
        assert await _snapshot(database) == before
        assert signals == []
```

Run `.venv/bin/pytest -q tests/integration/search/test_search_unsent_budget_proof.py --tb=short -m 'not live_cloud and not reachy_hardware'`.
Expect four assertion failures for the missing callable before production edits.

- [ ] **Step 2: Extract the existing prefix without changing proof behavior.**

Move the existing function's SELECT, `bound_to_route`, `already_released`,
`_budget_row_matches_route` and classifier calls into the new function. Preserve
every predicate and existing error. Replace its released return with:

```python
classification, call_id = _classify_proven_unsent_search_route(
    db, route, budget_phase="finished", already_released=True
)
return classification, call_id, "finished", True
```

After the existing non-released classifier call, return:

```python
return classification, call_id, phase, False
```

The original release helper starts with:

```python
boundary_now = _trusted_route_boundary_now(now)
classification, call_id, phase, already_released = (
    _prove_unsent_search_route_budget_in_transaction(db, route)
)
if already_released:
    return classification
```

Then retain its exact current `if call_id is not None` UPDATE, reservation UPDATE,
row-count checks and final return. Do not change the bulk deletion helper, status
repository, handoff or any caller. Do not accept an optional supplied proof.

- [ ] **Step 3: Extend the native regression matrix and run focused GREEN.**

Use the same genuine setup as the positive test. For negative fixtures only,
corrupt one real row inside an explicit committed transaction. Test:

1. Actual `owner.guard.mark_sent(reservation_id, attempt_id)` after real consume:
   proof raises `search_route_budget_not_proven_unsent`.
2. Delete only that consume marker: proof raises `search_route_consumption_integrity`.
3. Change exact provider call authorization ID to another UUID: same integrity error.
4. Change reservation request ID to another UUID: not-proven-unsent error.
5. Released consumed row with missing marker: integrity error.

For each, take the full snapshot AFTER negative fixture preparation, observe only
the proof callback's statements and assert no writes. Roll back the read original
and assert unchanged snapshot. Do not repair negative data to obtain success.

Use the same native setup to check the writer still performs actual release, not
only proof return. For reserved unconsumed and consumed routes, call the genuine
release helper and commit. Query budget state/phase/reconciled time; require
released/finished/the supplied canonical boundary time. For consumed require the
exact call cancelled/finished/finished time; for unconsumed require no call. Route,
index and consume marker remain unchanged because this helper releases only.

For consumed writer rollback, parameterize real SQLite triggers:

```sql
CREATE TRIGGER fail_proof_call BEFORE UPDATE OF outcome ON provider_calls
BEGIN SELECT RAISE(IGNORE); END
```

```sql
CREATE TRIGGER fail_proof_budget BEFORE UPDATE OF state ON budget_reservations
BEGIN SELECT RAISE(IGNORE); END
```

Install the selected trigger only after genuine fixture setup, capture snapshot,
run the writer expecting `search_route_cleanup_integrity`, then roll back. Assert
complete snapshot restoration (including a call update rolled back on budget CAS
failure). No fabricated Result or transaction outcome.

For invalid time use `datetime(2026, 9, 23)` (naive): call writer inside an already
entered real original with `_sql` observation, require its existing TypeError,
zero observed SQL from callback, unchanged snapshot. No fake UoW is needed.

Run the focused module again. All new tests must pass.

- [ ] **Step 4: Run affected existing tests and statics.**

Run `.venv/bin/pytest -q tests/integration/search/test_search_unsent_budget_proof.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_status_route_writes.py --tb=short -m 'not live_cloud and not reachy_hardware'`.
The two pre-existing `test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity` cases remain failures; enumerate them explicitly. No new failure is acceptable. Do not remove them or call the entire gate passing.

Run `.venv/bin/ruff check apps/core/src/tuntun_core/services/search/route_authorization.py tests/integration/search/test_search_unsent_budget_proof.py` and `.venv/bin/ruff format --check` on the same two paths. Format only owned files if needed. Run source-aware mypy using `MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/search/route_authorization.py`. Record the actual terminal output, including any inherited notes.

- [ ] **Step 5: Self-review and return frozen evidence.**

Use the preserved before-copy, not HEAD, to create a complete source delta plus
the entire new test file in `.superpowers/sdd/search-unsent-budget-proof-task-1.diff`
via apply_patch. Record SHA-256 for both files and the diff in the report.
Report exact commands/results, RED and GREEN, full existing failing nodes, files,
any concerns, all process handles terminal, and explicit source/runtime handback.
No commit. Independent task review and root verification follow.

## Root self-review

The one task covers the adopted extraction and native regression contract. No
type crosses the async boundary except encoded primitives. No capture/writer
authority is introduced. Full ordinary removal remains required as the next
coherent integration, including partial-entry retention, atomic status deletion,
same-task acknowledgement and native fault tests. Pending major approvals remain
pending; this task neither depends on nor grants them.
