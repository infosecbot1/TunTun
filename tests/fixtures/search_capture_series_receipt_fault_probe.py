"""Source-linked verification custody survives the actual native release failure."""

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
    _assert_receipt_entry_audit,
    _receipt_cursor,
    _receipt_owner,
)
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _database_at,
)

_PROBE_ROOTS: list[object] = []


async def _probe(root):
    context = _database_at(root)
    database = await context.__aenter__()
    (custody,) = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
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
        assert dependencies is not None and dependencies.turn is not None
        record = dependencies.turn.record
        assert record is not None and record.status.cursor.revision == 6
        assert record.status.cursor.phase == "answered"
        assert record.status.cursor.terminal_source_kind == "receipt"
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
                for turn in dependencies.series.turns
                for item in turn.setup_originals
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
                    database,
                    handoff,
                    bridge,
                    record,
                    catalog.__wrapped__(),
                    dependencies=deps,
                )
        assert caught.value is sentinel and type(caught.value) is RuntimeError
        assert caught.value.args == ("synthetic_receipt_verification_release_failure",)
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
        assert len(dependencies.entry_audits) == 1
        audit = dependencies.entry_audits[0]
        _assert_receipt_entry_audit(dependencies, audit)
        assert audit["entries"][-1] == ("signed_verification", "operation", original)
        assert len(turn.cleanup_errors) == 1
        pending_error = turn.cleanup_errors[0]
        assert type(pending_error) is RuntimeError
        assert pending_error.args == ("search_capture_fixture_original_pending",)
        assert len(database.additional_cleanup_errors) == 2
        assert database.additional_cleanup_errors[0] is sentinel
        assert database.additional_cleanup_errors[1] is pending_error
        assert "Receipt fixture original drainage also failed." in sentinel.__notes__
        assert "Search capture series custody retained: RuntimeError" in sentinel.__notes__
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
        assert not (
            {id(item) for item in dependencies.originals}
            & {id(item) for item in turn.setup_originals}
        )
        assert database.factory is factory and database.process_epoch == epoch
        registration_closed = factory._registration_closed
        # Drive the real finalizer outside the preceding exception handler.
        with pytest.raises(RuntimeError) as finalizer:
            await context.__aexit__(None, None, None)
        assert finalizer.value is sentinel and type(finalizer.value) is RuntimeError
        assert finalizer.value.args == ("synthetic_receipt_verification_release_failure",)
        _database_roots(database, custody, engine, pool, factory, lease)
        assert factory._registration_closed is registration_closed
        assert database.additional_cleanup_errors[0] is sentinel
        assert any(item is series for item in _CAPTURE_SERIES_CUSTODY)
        assert sum(item is original for item in dependencies.originals) == 1
        assert database.additional_cleanup_errors == [sentinel, pending_error]
        assert turn.cleanup_errors == [pending_error]
        assert turn.finish_task is None and database.additional_cleanup_tasks == []
        assert not turn.session_finished and not turn.body_released and not series.closed
        assert series.sessions.active is turn.admission
        assert original.transaction_outcome.state == "rolled_back"
        assert not original.transaction_outcome.exit_complete
        assert not original.terminal_release_complete
        assert original._task_owner is asyncio.current_task()
        assert database.factory is factory and database.process_epoch == epoch
        _assert_receipt_entry_audit(dependencies, audit)
        _PROBE_ROOTS.append((original, sentinel, pending_error, state, audit))
    # Restoring the fault injector is not recovery. Do not close, reset, clear,
    # delete, dispose, or release any retained original/error/database/lease.


def main():
    (raw_root,) = sys.argv[1:]
    root = Path(raw_root)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_probe(root))
    print(
        json.dumps(
            {
                "scenario": "receipt_verification_original",
                "pid": os.getpid(),
                "pgid": os.getpgrp(),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
