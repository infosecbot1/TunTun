"""Answer-wrapper release errors retain real roots until normal child exit."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_answer_path as answer
from tests.fixtures import search_subject_capture as support
from tests.fixtures.budget import budget_evidence, catalog
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
    _snapshot,
)

SCENARIOS = {
    "captured_primary": ("captured", True),
    "captured_no_primary": ("captured", False),
    "unprepared_primary": ("unprepared", True),
    "unprepared_no_primary": ("unprepared", False),
}
_PROBE_ROOTS: list[object] = []


class _Primary(RuntimeError):
    def __str__(self):
        raise AssertionError("primary string conversion is forbidden")

    def __repr__(self):
        raise AssertionError("primary repr is forbidden")

    def add_note(self, note):
        raise AssertionError("overridden primary note hook is forbidden")


class _NoDispatch:
    def __init__(self, fixture):
        self.fixture = fixture

    def build_for(self, **kwargs):
        raise AssertionError("answer-wrapper probe cannot construct provider execution")


async def _probe(scenario, root):
    subject_mode, primary_present = SCENARIOS[scenario]
    release = getattr(answer, "_release_answer_body", None)
    assert callable(release), "actual answer body-release helper is required"
    context = _database_at(root)
    database = await context.__aenter__()
    matching = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    assert len(matching) == 1
    custody = matching[0]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _PROBE_ROOTS.append((context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    assert database.additional_cleanup_errors == database.additional_cleanup_tasks == []
    capture_custody_before = tuple(support._CAPTURE_FIXTURE_CUSTODY)
    primary = _Primary()
    cleanup = RuntimeError("answer_body_release_failed_after_actual_release")
    releases = []
    clock = FakeClock(_NOW)

    async def forbidden(payload):
        raise AssertionError("answer-wrapper probe cannot dispatch a provider request")

    async def release_then_fail(fixture, *, captured):
        await release(fixture, captured=captured)
        releases.append((fixture, captured))
        raise cleanup

    # Patch only the release body; all wrapper, capture, session and database
    # finalization logic remains real. The exception is caught outside the fixture.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(answer, "_release_answer_body", release_then_fail)
        with pytest.raises(RuntimeError) as caught:
            async with answer.answer_fixture(
                database,
                clock,
                catalog.__wrapped__(),
                budget_evidence.__wrapped__(clock),
                invoke=forbidden,
                orchestrators=_NoDispatch,
                subject_mode=subject_mode,
            ) as fixture:
                _PROBE_ROOTS.append((fixture, primary, cleanup, releases))
                assert fixture.subject_mode == subject_mode
                assert fixture.workflow._handoff.current is None
                assert fixture.bridge._slot is None
                assert fixture.originals == []
                before = await _snapshot(database)
                tables = dict(before)
                assert tables["search_status_current"] == tables["search_status_route_index"] == ()
                assert tables["search_operation_subject_bindings"] == ()
                assert database.additional_cleanup_errors == database.additional_cleanup_tasks == []
                capture = fixture.capture
                if subject_mode == "captured":
                    assert capture is not None and capture.setup_complete
                    assert capture.context is fixture.provider_context
                    assert capture.subject is fixture.subject
                    assert capture.admission is fixture.admission is capture.sessions.active
                    assert capture.sessions is fixture.sessions
                    assert capture.tracker is fixture.tracker
                    assert capture.originals is fixture.originals
                    assert capture.source is fixture.workflow._authority_provider
                    assert capture.record is None and capture.finish_task is None
                    assert any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
                    _PROBE_ROOTS.append(
                        (capture, capture.sessions, capture.tracker, capture.source)
                    )
                else:
                    assert capture is None and fixture.provider_context is None
                    assert fixture.bridge._subject_source is None
                    assert fixture.bridge._subject_preparation is None
                if primary_present:
                    raise primary

    assert caught.value is (primary if primary_present else cleanup)
    if primary_present:
        assert "Answer fixture body release failed: RuntimeError" in primary.__notes__
    assert releases == [(fixture, subject_mode == "captured")]
    assert len(database.additional_cleanup_errors) == 1
    assert database.additional_cleanup_errors[0] is cleanup
    assert fixture.workflow._handoff.current is None and fixture.bridge._slot is None
    assert fixture.originals == []
    assert await _snapshot(database) == before
    if subject_mode == "captured":
        assert capture is fixture.capture
        assert capture.session_finished and capture.body_released
        assert capture.sessions.active is None
        assert capture.sessions.inflight_operation_count == 0
        assert capture.record is None
        assert capture.cleanup_errors == []
        assert fixture.bridge._subject_preparation is None
        assert all(original.terminal_release_complete for original in capture.setup_originals)
        finish = capture.finish_task
        assert finish is not None and finish.done() and not finish.cancelled()
        assert finish.result() is None
        assert len(database.additional_cleanup_tasks) == 1
        assert database.additional_cleanup_tasks[0] is finish
        assert not any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
        _PROBE_ROOTS.append(finish)
    else:
        assert fixture.capture is None and fixture.provider_context is None
        assert database.additional_cleanup_tasks == []
    assert tuple(support._CAPTURE_FIXTURE_CUSTODY) == capture_custody_before
    assert database.additional_cleanup_errors == [cleanup]
    _database_roots(database, custody, engine, pool, factory, lease)
    registration_closed = factory._registration_closed
    # Only the actual finalizer call may satisfy this exception expectation.
    with pytest.raises(RuntimeError) as finalizer_caught:
        await context.__aexit__(None, None, None)
    assert finalizer_caught.value is cleanup
    assert database.additional_cleanup_errors[0] is cleanup
    assert len(database.additional_cleanup_errors) == 1
    assert factory._registration_closed is registration_closed
    _database_roots(database, custody, engine, pool, factory, lease)
    assert await _snapshot(database) == before
    assert tuple(support._CAPTURE_FIXTURE_CUSTODY) == capture_custody_before
    if subject_mode == "captured":
        assert database.additional_cleanup_tasks == [finish]
        assert capture.finish_task is finish and finish.result() is None
    else:
        assert fixture.capture is None and database.additional_cleanup_tasks == []


def main():
    scenario, raw_root = sys.argv[1:]
    assert scenario in SCENARIOS
    root = Path(raw_root)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_probe(scenario, root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)


if __name__ == "__main__":
    main()
