"""Exact answer/receipt custody faults survive until normal child termination."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.fixtures.budget import budget_evidence, catalog
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.integration.search import test_search_status_answer_shells as shells
from tests.integration.search.test_search_receipts import _owned_receipt_case
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
    _snapshot,
)

SCENARIOS = (
    "observer_identity",
    "partial_install",
    "body_primary_close_error",
    "no_primary_close_error",
)
_PROBE_ROOTS: list[object] = []


class _BodyPrimary(RuntimeError):
    def add_note(self, note):
        raise AssertionError("use built-in opaque primary notes")


async def _probe(scenario, root):
    context = _database_at(root)
    database = await context.__aenter__()
    (custody,) = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool = database.engine, database.engine.pool
    factory, lease, epoch = database.factory, database.process_lease, database.process_epoch
    _PROBE_ROOTS.append((context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    assert database.additional_cleanup_errors == database.additional_cleanup_tasks == []

    clock = FakeClock(_NOW)
    primary = _BodyPrimary("answer receipt body primary")
    installation_error = RuntimeError("answer receipt partial observer installation")
    close_error = RuntimeError("answer receipt native counted-original close")
    state = {
        "fixture": None,
        "context": None,
        "install_error": None,
        "partial_calls": 0,
        "target": None,
        "release_calls": [],
        "before": None,
        "body_entered": False,
    }
    real_observe = shells._observe_answer_capture
    real_setattr = pytest.MonkeyPatch.setattr
    real_make = AsyncUnitOfWorkFactory.__call__
    real_enter = AsyncUnitOfWork.__aenter__
    real_request = _OperationHandoff._request
    real_release = AsyncUnitOfWork._release_result_sources_after_unlock

    def observe_fixture(fixture, patch):
        assert state["fixture"] is None
        state["fixture"] = fixture
        state["context"] = fixture.provider_context
        capture = fixture.capture
        assert capture is not None and capture.setup_complete
        assert fixture.provider_context is capture.context
        assert fixture.originals is capture.originals
        assert fixture.sessions.active is fixture.admission is capture.admission
        assert fixture.workflow._handoff.current is None and fixture.bridge._slot is None
        _PROBE_ROOTS.append((fixture, capture, state, primary, installation_error, close_error))
        if scenario == "observer_identity":
            # Corrupt only the caller observation, never the production capture.
            fixture.provider_context = replace(fixture.provider_context)
            assert fixture.provider_context == capture.context
            assert fixture.provider_context is not capture.context
        try:
            return real_observe(fixture, patch)
        except BaseException as error:
            state["install_error"] = error
            raise

    def fail_partial_install(patch, *args, **kwargs):
        if (
            scenario == "partial_install"
            and state["fixture"] is not None
            and len(args) >= 3
            and args[0] is _OperationHandoff
            and args[1] == "_request"
        ):
            assert state["partial_calls"] == 0
            state["partial_calls"] += 1
            # Two real observation hooks were installed; the third has not been.
            assert AsyncUnitOfWorkFactory.__call__ is not real_make
            assert AsyncUnitOfWork.__aenter__ is not real_enter
            assert _OperationHandoff._request is real_request
            raise installation_error
        return real_setattr(patch, *args, **kwargs)

    def fail_counted_native_release(original):
        if original is state["target"]:
            # The real aclose reached release only after actual close/unlock.
            assert original._sync is None and not original._owns_lock
            assert factory._active_owner is None and not factory._transaction_lock.locked()
            assert original._task_owner is asyncio.current_task()
            assert original.transaction_outcome.state == "rolled_back"
            assert not original.transaction_outcome.exit_complete
            state["release_calls"].append(original)
            raise close_error
        return real_release(original)

    escaped = None
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(shells, "_observe_answer_capture", observe_fixture)
        patch.setattr(pytest.MonkeyPatch, "setattr", fail_partial_install)
        patch.setattr(
            AsyncUnitOfWork, "_release_result_sources_after_unlock", fail_counted_native_release
        )
        try:
            async with _owned_receipt_case(
                database,
                clock,
                catalog.__wrapped__(),
                budget_evidence.__wrapped__(clock),
            ) as fixture:
                state["body_entered"] = True
                assert scenario in {"body_primary_close_error", "no_primary_close_error"}
                assert fixture is state["fixture"]
                assert fixture.record.phase == "ANSWERING"
                assert fixture.record.status.cursor.phase == "validating"
                assert fixture.capture.originals is fixture.capture_originals
                assert fixture.originals is not fixture.capture_originals
                state["before"] = await _snapshot(database)
                count = len(fixture.originals)
                target = fixture.receipts._uow_factory()
                state["target"] = target
                assert len(fixture.originals) == count + 1
                assert fixture.originals[-1] is target
                assert sum(item is target for item in fixture.capture_originals) == 1
                assert not target._entered
                await target.__aenter__()
                assert (
                    await target.run_sync(lambda tx: tx.exec_driver_sql("SELECT 1").scalar_one())
                    == 1
                )
                await target.rollback()
                assert target.transaction_outcome.state == "rolled_back"
                assert not target.terminal_release_complete
                assert target._sync is not None and target._owns_lock
                assert state["release_calls"] == []
                # Do not close it here: the real fixture's counted drain owns
                # the actual aclose call that must preserve P alongside C.
                if scenario == "body_primary_close_error":
                    raise primary
        except BaseException as error:
            escaped = error

        fixture = state["fixture"]
        assert fixture is not None
        capture = fixture.capture
        assert capture is not None and capture.context is state["context"]
        assert capture.database is database and capture.sessions is fixture.sessions
        assert (
            capture.tracker is fixture.tracker and capture.source is fixture.bridge._subject_source
        )
        if scenario in {"observer_identity", "partial_install"}:
            assert not state["body_entered"] and state["target"] is None
            expected = state["install_error"]
            assert expected is not None and escaped is expected
            if scenario == "observer_identity":
                assert type(expected) is AssertionError and expected.args == ()
                assert state["partial_calls"] == 0
            else:
                assert expected is installation_error
                assert expected.args == ("answer receipt partial observer installation",)
                assert state["partial_calls"] == 1
            assert fixture.workflow._handoff.current is None and fixture.bridge._slot is None
            assert capture.originals == []
            assert all(original.terminal_release_complete for original in capture.setup_originals)
            # Accepted record-free capture cleanup still runs natively. The
            # adapter installation error must nevertheless hold the database.
            finish = capture.finish_task
            assert finish is not None and finish.done() and not finish.cancelled()
            assert finish.result() is None
            assert capture.session_finished and capture.body_released
            assert capture.sessions.active is None
            assert capture.sessions.inflight_operation_count == 0
            assert database.additional_cleanup_tasks == [finish]
            assert not any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
        else:
            assert state["body_entered"] and state["install_error"] is None
            assert escaped is (primary if scenario == "body_primary_close_error" else close_error)
            expected = close_error
            assert expected.args == ("answer receipt native counted-original close",)
            target = state["target"]
            assert target is not None and state["release_calls"]
            assert all(item is target for item in state["release_calls"])
            assert sum(item is target for item in fixture.originals) == 1
            assert sum(item is target for item in capture.originals) == 1
            assert sum(item is target for item in fixture.capture_entries) == 1
            assert target.transaction_outcome.state == "rolled_back"
            assert not target.transaction_outcome.exit_complete
            assert not target.terminal_release_complete and target._terminal_cleanup_failed
            assert target._sync is None and not target._owns_lock
            assert target._task_owner is asyncio.current_task()
            assert any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
            assert not capture.session_finished and not capture.body_released
            assert capture.finish_task is None and database.additional_cleanup_tasks == []
            assert capture.sessions.active is capture.admission
            assert capture.record is fixture.record
            assert fixture.record.lease is not None and not fixture.record.status.retired
            assert any(
                type(error) is RuntimeError
                and error.args == ("search_capture_fixture_original_pending",)
                for error in capture.cleanup_errors
            )
            if scenario == "body_primary_close_error":
                assert primary.args == ("answer receipt body primary",)
                assert primary.__notes__

        # These assertions intentionally precede the finalizer, so RED never
        # lets a missing hold accidentally dispose the native database.
        assert database.additional_cleanup_errors
        assert database.additional_cleanup_errors[0] is expected
        assert sum(error is expected for error in database.additional_cleanup_errors) == 1
        assert not any(
            type(error) is AttributeError for error in database.additional_cleanup_errors
        )
        _database_roots(database, custody, engine, pool, factory, lease)
        assert database.process_epoch == epoch
        assert not factory._transaction_lock.locked() and factory._active_owner is None
        before = await _snapshot(database)
        if state["before"] is not None:
            assert before == state["before"]
        errors = tuple(database.additional_cleanup_errors)
        tasks = tuple(database.additional_cleanup_tasks)
        registration_closed = factory._registration_closed
        finalizer_error = None
        try:
            await context.__aexit__(None, None, None)
        except BaseException as error:
            finalizer_error = error
        assert finalizer_error is expected
        assert tuple(database.additional_cleanup_errors) == errors
        assert tuple(database.additional_cleanup_tasks) == tasks
        assert factory._registration_closed is registration_closed
        _database_roots(database, custody, engine, pool, factory, lease)
        assert await _snapshot(database) == before
        if state["target"] is not None:
            assert not state["target"].terminal_release_complete
            assert state["target"]._task_owner is asyncio.current_task()
            assert any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
        _PROBE_ROOTS.append((fixture, capture, escaped, expected, errors, tasks, state))


def main():
    scenario, raw_root = sys.argv[1:]
    assert scenario in SCENARIOS
    root = Path(raw_root)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_probe(scenario, root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)


if __name__ == "__main__":
    main()
