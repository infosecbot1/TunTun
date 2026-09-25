# Receipt prerequisite custody correction

SOURCE-ONLY recipe, not implementation or runtime evidence. This strengthens the
existing 1,067-line series proposal; its retained-before-entry contract is not
narrowed. Do not replace `database.factory`, proxy the database, change production
repositories, or change the standalone capture API. ROOT owns implementation and
runtime. Only the files and helper paths below need fixture changes.

## Allocation rules

For the newly plumbed receipt helpers, `dependencies.original_factory()` owns the
sole insertion of each original into `dependencies.originals`. Pass it as the
optional `original_factory` below. The already-retaining `_attempt` and `_stores`
paths keep their own sole insertion, as specified below. Every call still allocates an exact original
from the retained `database.factory`; that object, its engine/pool/process binding,
and production capture source factory remain unchanged.

Provider-review seeding and legacy-index installation are setup work. Their
originals go only into the selected `turn.setup_originals`, through a separate
`setup_factory`. Profile seeding/capture setup remains as proposed. Local adapter
or store observation lists may also reference an original, but insert it only
once into the shared receipt-custody list. Never deduplicate after entry.

All optional arguments default to `None`, preserving existing non-series call
paths and their operation-count oracles. Select a factory with an explicit
`is None` check, never truthiness. An explicit factory owns shared retention;
callers must not append its returned original to shared custody again.

## Exact helper changes

Apply the following signature/body substitutions, retaining all unmentioned
SQL, acknowledgment, exception, and assertion code verbatim.

### `tests/fixtures/search_status_owned.py`

1. Change `_setting` to
   `async def _setting(database: Any, key: str, value: dict[str, Any], now: datetime, *, original_factory=None) -> None:`.
   Immediately before its transaction select
   `factory = database.factory if original_factory is None else original_factory`;
   replace its single `async with database.factory()` with `async with factory()`.
2. Change `_commit_status` to
   `async def _commit_status(database, owner, permit, write, *, original_factory=None) -> None:`.
   Replace `original = database.factory()` with
   `original = (database.factory if original_factory is None else original_factory)()`.
   Do not add another `owner.originals.append`.
3. Change `start_deciding` to
   `async def start_deciding(database: Any, owner: _Owner, *, setup_factory=None, original_factory=None) -> None:`.
   Use `(database.factory if setup_factory is None else setup_factory)()` for
   legacy-index installation. Pass `original_factory=original_factory` to BOTH
   `_commit_status` calls (start and decision transition).

These address current allocations at lines 91, 234 and 253. `_Owner` needs no new
field: it already has `subject`, and its originals list remains receipt custody.

### `tests/integration/search/test_search_status_budget_writes.py`

Change only `_ready`, currently at line 189:

```python
async def _ready(database: _Database, owner: _Owner, *, setup_factory=None, original_factory=None) -> None:
    await _setting(
        database, "provider.review.openai", _review(owner.clock.now()), owner.clock.now(),
        original_factory=setup_factory,
    )
    await start_deciding(
        database, owner, setup_factory=setup_factory, original_factory=original_factory,
    )
```

`_reserve` already calls the owner's guard, constructed with the retained receipt
factory. `_snapshot`, budget `_assert_bound`, and unrelated fault helpers are not
called by the receipt `_validated` chain and need no edits for this correction.

### `tests/integration/search/test_search_status_route_writes.py`

Change `_reserved_route` to
`async def _reserved_route(database, owner, *, setup_factory=None, original_factory=None):`.
Its initial `_ready` call forwards both keywords; all route fields stay unchanged.

Replace `_adapter` (currently lines 268–282) with:

```python
def _adapter(database, owner, *, original_factory=None):
    originals = []

    def factory():
        original = (database.factory if original_factory is None else original_factory)()
        originals.append(original)  # Local observation list only.
        return original

    adapter = _SqlSearchRoutePersistence(
        uow_factory=factory,
        routes=SqlSearchRouteAuthorizations(),
        status=owner.status,
        status_repository=owner.repository,
    )
    return adapter, originals
```

The explicit factory appends to shared custody before this local append and before
the adapter enters the original. `_persist` needs no change.

### `tests/integration/search/test_search_status_validation_transitions.py`

1. Change `_route` to
   `async def _route(database, owner, *, consume=True, setup_factory=None, original_factory=None):`.
   Forward both keywords to `_reserved_route`; forward `original_factory` to
   `_adapter`. Replace the existing unconditional transfer with:

   ```python
   try:
       await _persist(adapter, owner, route, permit)
   finally:
       if original_factory is None:
           owner.originals.extend(originals)
   ```

   In the `if consume` block, use
   `(database.factory if original_factory is None else original_factory)()`.
   This covers current line 130 and prevents duplicate shared insertion from
   current line 113.
2. Change `_advance_accounting` to
   `async def _advance_accounting(database, owner, route, claim, stage="succeeded", *, original_factory=None):`.
   Immediately before `calls = ProviderCallRepository(...)`, select
   `factory = database.factory if original_factory is None else original_factory`.
   Pass `factory` to BOTH `ProviderCallRepository` and
   `RedactionReceiptRepository(factory, owner.clock)` (current lines 275/277).
   Preserve all guard methods, stage branches, usage evidence, and settlement.
3. Change `_validation_sources` to
   `async def _validation_sources(database, owner, route, *, original_factory=None):`.
   Its single transaction uses
   `(database.factory if original_factory is None else original_factory)()`.
4. Leave `_attempt` unchanged: it already creates the original from the real
   database factory and appends to `owner.originals` before entry (lines 162–163).
   Do not also pass a retaining factory into it. `_accounting` and `_enter_first`
   are not in this receipt chain and need no edits.

### `tests/integration/search/test_search_status_receipt_signing.py`

Change `_validated` to
`async def _validated(database, owner, *, setup_factory=None, original_factory=None):`.
Replace its three relevant calls:

```python
route, claim = await _route(
    database, owner, setup_factory=setup_factory, original_factory=original_factory,
)
# The first-pass _attempt remains unchanged.
await _advance_accounting(database, owner, route, claim, original_factory=original_factory)
sources = await _validation_sources(database, owner, route, original_factory=original_factory)
# The validation _attempt remains unchanged.
```

Change `_assert_bound` to
`async def _assert_bound(database, owner, permit, prepared, result, *, original_factory=None):`.
Its final read at current line 273 uses
`(database.factory if original_factory is None else original_factory)()`.

Leave `_stores` unchanged: its factory already appends each exact original to its
local list AND `owner.originals` before entry (lines 114–118). `_prepare`,
`_record`, `_outcome`, and draft/signing logic need no changes. In particular do
not pass the retained receipt factory into `_stores` without also removing its
existing shared append; this recipe intentionally avoids that duplicate path.

### `tests/integration/search/test_search_status_bridge_transactions.py`

In the proposed `_receipt_cursor`, after obtaining `turn`, `originals` and
`original_offset`, define:

```python
def setup_factory():
    original = database.factory()
    turn.setup_originals.append(original)
    return original
```

Replace the proposed `_validated` and `_assert_bound` invocations:

```python
route, sources = await signing._validated(
    database, owner,
    setup_factory=setup_factory,
    original_factory=dependencies.original_factory,
)
# _stores/_draft/_prepare/_record/_outcome remain as proposed.
await signing._assert_bound(
    database, owner, permit, prepared, result,
    original_factory=dependencies.original_factory,
)
```

Keep the existing guard/handoff factory identities and repository identities.
Keep the proposal's sticky `database.additional_cleanup_errors.append(error)`
when draining receipt originals fails. This correction does not touch ROOT's
separate closing-containment cases or redefine any real cleanup error.

## Complete allocation/caller inventory for the series receipt path

| Allocation stage | Sole shared insertion | Separate local list |
| --- | --- | --- |
| Provider-review setting, legacy index | `setup_factory` → selected turn setup | None |
| Start and decision writes | explicit receipt factory | None |
| Budget reserve/mark-sent/settle | owner's retained guard factory | None |
| Route persistence | explicit receipt factory | `_adapter.originals` |
| Route consume | explicit receipt factory | None |
| First-pass and validation transitions | existing `_attempt` append | None |
| Provider-call/redaction repository work | explicit receipt factory | None |
| Validation-source read | explicit receipt factory | None |
| Receipt input/record | existing `_stores.factory` append | `_stores.originals` |
| Signed-receipt verification read | explicit receipt factory | None |
| Durable receipt/sidecar snapshots and probe candidates | proposal's receipt factory | None |

The only callers requiring explicit new arguments are the chain just listed:
`_receipt_cursor → signing._validated → _route → _reserved_route → _ready →
(_setting, start_deciding → _commit_status)`;
`_route → _adapter` and consume;
`signing._validated → (_advance_accounting, _validation_sources)`;
`_receipt_cursor → signing._assert_bound`.
All other callers omit the new optional keywords and preserve their prior
behavior. The six proposed receipt test bodies need no additional factory edits.

## First source-linked custody fault test

New exact node:
`tests/integration/search/test_search_capture_series_fixture_faults.py::test_receipt_verification_original_is_retained_before_entry_and_finalizer_refuses_release`.

Use a new child module `tests/fixtures/search_capture_series_receipt_fault_probe.py`.
Reuse the existing subprocess harness shape from
`test_search_subject_capture_fixture_faults.py:20`: invoke this exact module with
`sys.executable -B -m`, the absolute `tmp_path`, inherited process group,
`PYTHONDONTWRITEBYTECODE=1`, and resolved existing `sys.path` as `PYTHONPATH`.
Use its 40-second communicate bound/5-second kill-reap fallback. Success requires
the exact child PID reaped normally with status zero and the JSON below matching
its PID and the parent's process group. Retained scratch DB must still exist.
No subprocess pytest, catalog downloads, factory substitution, or SQL repair.

The complete child body is below. This specifically targets `_assert_bound`'s
formerly bypassing read, reached through the ACTUAL `_receipt_cursor`, after the
receipt store has already committed. The test never appends the target original
itself. For a behavior-specific red, land the optional signatures/forwarding and
other allocation plumbing first but leave `_assert_bound`'s line-273 read using
`database.factory()`. The before-entry identity assertion must then fail on that
exact read; a missing keyword/signature failure is not this custody red. Apply the
single `_assert_bound` factory substitution for green: genuine terminal release
fails, the normal cursor drain records the
exact error, and the genuine DB finalizer must refuse disposal. Neither the error
list nor quarantine flags are manually populated.

```python
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork

from tests.fixtures.budget import catalog
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.fixtures.search_subject_capture import _CAPTURE_SERIES_CUSTODY
from tests.integration.search import test_search_status_receipt_signing as signing
from tests.integration.search.test_search_status_bridge_transactions import (
    _receipt_cursor,
    _receipt_owner,
)
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _database_at,
)

_PROBE_ROOTS = []


async def _probe(root):
    context = _database_at(root)
    database = await context.__aenter__()
    custody, = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool = database.engine, database.engine.pool
    factory, lease, epoch = database.factory, database.process_lease, database.process_epoch
    _PROBE_ROOTS.append((context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    sentinel = RuntimeError("synthetic_receipt_verification_release_failure")
    state = {"armed": False, "target": None, "entries": 0}
    real_bound = signing._assert_bound
    real_enter = AsyncUnitOfWork.__aenter__
    real_release = AsyncUnitOfWork._release_result_sources_after_unlock
    dependencies = None

    async def observe_bound(*args, **kwargs):
        assert not state["armed"] and state["target"] is None
        state["armed"] = True
        try:
            return await real_bound(*args, **kwargs)
        finally:
            state["armed"] = False

    async def observe_enter(original):
        if state["armed"]:
            assert dependencies is not None and dependencies.turn is not None
            assert state["target"] is None
            # This is before the REAL __aenter__, not an after-the-fact transfer.
            assert sum(item is original for item in dependencies.originals) == 1
            assert not any(
                item is original
                for turn in dependencies.series.turns for item in turn.setup_originals
            )
            assert not original._entered and original._engine is engine
            state["target"] = original
            state["entries"] += 1
        return await real_enter(original)

    def fail_exact_release(original):
        if original is state["target"]:
            # Native read/rollback/close and lock release actually happened.
            assert original._sync is None and not original._owns_lock
            assert factory._active_owner is None and not factory._transaction_lock.locked()
            assert original._task_owner is asyncio.current_task()
            assert original.transaction_outcome.state == "rolled_back"
            raise sentinel
        return real_release(original)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(signing, "_assert_bound", observe_bound)
        patch.setattr(AsyncUnitOfWork, "__aenter__", observe_enter)
        patch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", fail_exact_release)
        with pytest.raises(RuntimeError) as caught:
            async with _receipt_owner(database) as (handoff, bridge, admission, deps):
                dependencies = deps
                series, turn = deps.series, deps.turn
                assert turn is not None
                _PROBE_ROOTS.append((series, turn, handoff, bridge, deps))
                record = handoff.begin(admission.turn_id, provider_context=turn.context)
                turn.record = record
                await _receipt_cursor(
                    database, handoff, bridge, record, catalog.__wrapped__(),
                    dependencies=deps,
                )
        assert caught.value is sentinel
        assert state["entries"] == 1 and not state["armed"]
        original = state["target"]
        assert original is not None and dependencies is not None
        series, turn = dependencies.series, dependencies.turn
        assert turn is not None
        assert sum(item is original for item in dependencies.originals) == 1
        assert series.originals is dependencies.originals
        assert any(item is series for item in _CAPTURE_SERIES_CUSTODY)
        assert not series.closed and not turn.session_finished and not turn.body_released
        assert turn.finish_task is None and database.additional_cleanup_tasks == []
        assert database.additional_cleanup_errors[0] is sentinel
        assert turn.cleanup_errors[-1] is database.additional_cleanup_errors[-1]
        assert str(turn.cleanup_errors[-1]) == "search_capture_fixture_original_pending"
        assert not original.terminal_release_complete
        assert original.transaction_outcome.state == "rolled_back"
        assert not original.transaction_outcome.exit_complete
        assert original._task_owner is asyncio.current_task()
        assert series.sessions.active is turn.admission
        assert turn.record.status.cursor.phase == "answered"
        assert turn.record.status.cursor.terminal_source_kind == "receipt"
        assert not turn.record.status.retired
        assert all(item.terminal_release_complete for item in turn.setup_originals)
        assert len({id(item) for item in dependencies.originals}) == len(dependencies.originals)
        assert not ({id(item) for item in dependencies.originals} &
                    {id(item) for item in turn.setup_originals})
        assert database.factory is factory and database.process_epoch == epoch
        registration_closed = factory._registration_closed
        # Drive the real finalizer outside the preceding exception handler.
        with pytest.raises(RuntimeError) as finalizer:
            await context.__aexit__(None, None, None)
        assert finalizer.value is sentinel
        _database_roots(database, custody, engine, pool, factory, lease)
        assert factory._registration_closed is registration_closed
        assert database.additional_cleanup_errors[0] is sentinel
        assert any(item is series for item in _CAPTURE_SERIES_CUSTODY)
        assert sum(item is original for item in dependencies.originals) == 1
        _PROBE_ROOTS.append((original, sentinel, state))
    # Restoring the fault injector is not recovery. Do not close, reset, clear,
    # delete, dispose, or release any retained original/error/database/lease.


def main():
    raw_root, = sys.argv[1:]
    root = Path(raw_root)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_probe(root))
    print(json.dumps({
        "scenario": "receipt_verification_original",
        "pid": os.getpid(), "pgid": os.getpgrp(),
    }), flush=True)


if __name__ == "__main__":
    main()
```

The parent test's expected JSON is exactly
`{"scenario": "receipt_verification_original", "pid": child.pid, "pgid": os.getpgrp()}`.
The child boundary contains intentionally retained failed lifetime roots. A killed
or nonzero child is a failure, never evidence of successful cleanup. Preserve
stderr and retained scratch evidence exactly as the existing harness does.

## Stale dependency prose and qualification order

Replace proposal 1035–1039's pending `_Owner` conversion claim with:
"The shared `_Owner.subject` field and exact captured route subject/generation
authoring are already present. Reuse them. The remaining receipt prerequisite
work is explicit retained-original plumbing described in the custody correction."

Replace proposal 1029–1034's future production activation statement with:
"The sidecar migration, codec/repository reader and exact `require` interface
already exist in source. This proposal consumes them; their runtime qualification
belongs to ROOT's production batch and is not established by this source review."

First qualify the independent series helper as in the source review, then the
source-linked child fault above, then the first real-finish receipt node and all
eight parameterized receipt cases. Add a passive entry audit for the complete
allocation table, armed only inside `_receipt_cursor`: each actual receipt-path entry must already occur exactly once
in receipt custody or setup custody as classified, never both. Preserve local
route/store list counts and unchanged defaults in existing helper tests. No
runtime or implementation was performed while authoring this correction.
