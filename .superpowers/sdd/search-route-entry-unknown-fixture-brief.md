# UNKNOWN dedicated fixture task — RELEASED

ROOT accepted plan d3f3b362 and independent plan review c9ed499b (full ROOT read 02d9c9). Grouped72 is already accepted. This is source-only implementation.

Workdir: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Only edit tests/fixtures/search_route_entry_unknown_capture_probe.py and this task's report .superpowers/sdd/search-route-entry-unknown-fixture-report.md. ROOT edits the caller concurrently. No imports, runtime, tests, collection, lint, format, Git writes, install, network, installed DB, native auth, robot/VPN or deletion. Use apply_patch. The TDD RED is already recorded below; ROOT alone owns all GREEN verification. These restrictions override template defaults.

## Global constraints and authority

- PLAN ONLY. ROOT must first accept grouped8, separately review this plan, and explicitly release the two Python paths below. No Python source, imports, collection, tests, lint, format, Git, installation, network, native/installed database, robot, VPN or deletion actions were performed while writing this plan.
- Minor topology selected by ROOT: dedicated UNKNOWN child; reuse `run_entry_capture_child` and `_database_roots` only as shared lifetime/launch infrastructure, plus the existing pure `_same_items` utility through a lazy import. Do not broaden `run_entry_capture_probe` or modify accepted helpers.
- Never clear attempts, acknowledge/replay UNKNOWN, release custody, manufacture a manager error/task, preinsert the route primary C in database errors, add cleanup tasks, or report successful session/database cleanup.
- Preserve every original UNKNOWN assertion, SQL call, commit-injection statement and default `None` close path. New caller statements only record passive evidence or connect the unchanged body to the child.
- The current caller is SHA-256 `234265dec686be50c6c0e8e6c5cda53caf52a792e42f356ca2f5afed5b1d1b8a`. ROOT reports its unchanged UNKNOWN body reconstructs to baseline caller `04e55f967d671e0b753fb8c7b8f786984ca391331b0f3f9b6f5e2e49d87a2289`. Grouped8 may change before acceptance: re-read and freeze the entire current caller immediately before implementation; preserve those changes and reverse only this plan's additions for exact beforeimage comparison.
- Accepted assessment: `.superpowers/sdd/search-route-entry-unknown-boundary-assessment.md`, SHA `94ff8105df10fbd21dba157c780029bd38b427a372b145348555ffc7380a44f5`. ROOT read `b2f845`. Exact RED: `.superpowers/sdd/search-route-entry-unknown-baseline-terminal.json`, SHA `4054e56f65b9db37766f04728c1a966ebd17deaddb34237154b1d848b0dcfa54`; launch `970301`, session `80285`, terminal `06b350`, exit1, 1 failure + 1 teardown error + known warning in 2.47 seconds.

## Source-derived contract

`_entry_case` retains the actual body task, initial owner/adapter originals and slot cursor/acknowledgment. Its lifecycle factory calls `case.original_factory`, which appends the lifecycle original to `owner.originals`; `case.originals` is a distinct list containing that same object. At entry, `owner.originals` contains the committed reservation original. After cleanup it contains that original followed by UNKNOWN. Adapter originals remain the one committed route-persistence original. Capture setup originals are the committed synthetic-profile original and the rolled-back neutral-profile original (`search_subject_capture.py:205-239,253,287`; `search_status_owned.py:166-169`; `guard.py:564-579`). These three inventory lists are distinct and their objects disjoint; the case-list/lifecycle alias is intentional. The body's read-only original is separate and rolled back by normal exit. Do not apply a generic affirmative-outcome predicate to the owner list.

The original `_EntryFault` C stays in `case.route_errors` and the actual cleanup `_Result`. Producer cancellation is a different `CancelledError` with the one opaque note. `_clean` resumes the lease and sets record phase `CLEANING`; `finish` immediately returns on pending status, retaining lease/cleanup/producer and leaving finish unattempted. Producer `failed` has suspended the slot body task. The route attempt is bound/captured/sealed/claimed; its immutable revision-4 closing candidate is retained, while the installed cursor stays revision 3/reserved. `_fault` records `CLEANUP_REQUEST_FAILED`. None of these facts is the outward capture primary.

Normal close raises E, exactly `RuntimeError("search_capture_fixture_status_original_pending")`, at `search_subject_capture.py:330`, before body release or finish-task creation. Only the genuine close appends E to capture/database error lists. `_database_at` checks that list first and, on normal exit, raises its first E before any shutdown coroutine, task, disposal, unlink or lease release (`test_search_status_budget_writes.py:121-164`). The finalizer must be invoked once outside the E catch. Existing factory allocations have already closed registration (`async_unit_of_work.py:674-678`); snapshot the actual value and require it unchanged, never assume it was open.



## Exact complete implementation

Transcribe the following complete module; no design changes. Source self-review only. If a source issue prevents faithful implementation, report it instead of expanding scope.

```python
"""Contain genuine route UNKNOWN custody without starting capture finish."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from uuid import UUID

from tests.fixtures.search_route_entry_capture_lifetime import run_entry_capture_child

_SCENARIO = "unknown_commit"
_PROBE_ROOTS: list[object] = []


def run_capture_child(tmp_path, scenario):
    assert scenario == _SCENARIO
    run_entry_capture_child(
        tmp_path, module_name=__name__, scenario=scenario, label="entry unknown"
    )


async def _probe(root):
    import pytest
    from sqlalchemy.engine import Connection
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
    from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
    from tuntun_core.services.search.operation_handoff import _Result
    from tuntun_core.services.search.status_writes import _Candidate, _SourceIds
    from tuntun_testing.fake_clock import FakeClock

    from tests.fixtures import search_subject_capture as support
    from tests.fixtures.budget import budget_evidence, catalog
    from tests.fixtures.search_answer_direct_capture_probe import _same_items
    from tests.fixtures.search_capture_fault_probe import _database_roots
    from tests.fixtures.search_status_owned import _cursor
    from tests.integration.search.test_search_owned_route_entry_faults import (
        _EntryFault,
        _run_owned_route_unknown_commit_retains_original_without_finish_or_replay as run_body,
    )
    from tests.integration.search.test_search_status_budget_writes import (
        _DATABASE_CUSTODY,
        _NOW,
        _database_at,
    )

    context = _database_at(root)
    database = await context.__aenter__()
    (custody,) = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    body_task = asyncio.current_task()
    assert body_task is not None
    evidence, closes = {}, []
    _PROBE_ROOTS.append(
        (context, database, custody, engine, pool, factory, lease, body_task, evidence, closes)
    )
    _database_roots(database, custody, engine, pool, factory, lease)
    saved_close = support.close_search_subject_capture
    genuine_commit = Connection.commit

    def require_domain():
        entry, body, harness, fixture = (
            evidence["entry"], evidence["body"], evidence["harness"], evidence["route_fixture"]
        )
        case, owner, record, slot = entry["case"], entry["owner"], entry["record"], entry["slot"]
        assert case is body["case"] is harness["case"]
        assert owner is case.owner is fixture["owner"]
        assert owner.record is record and record.status is case.slot is slot
        assert entry["body_task"] is body["task"] is harness["task"] is body_task
        assert case.route is entry["route"] is fixture["route"]
        assert entry["adapter"] is fixture["adapter"]
        assert case.signals is entry["signals"] is fixture["signals"]
        assert case.signals == case.network_calls == []
        assert body["signals"] == body["network_calls"] == ()
        assert evidence["body_complete"] is evidence["harness_complete"] is True
        assert case.probe_unknown and case.producer_handoff_started and case.route_finished.is_set()
        assert owner.handoff._uow_factory is case.original_factory
        assert owner.handoff.routes is case.lifecycle and case.factory_fault is None
        assert body["restored_commit"] is body["native_commit"] is genuine_commit
        assert Connection.commit is genuine_commit

        cleanup, task, settlement = body["cleanup"], body["cleanup_owner"], body["cleanup_settlement"]
        assert cleanup is case.cleanup is record.cleanup is harness["cleanup"]
        assert task is cleanup.owner and task is not body_task
        assert task.done() and not task.cancelled() and task.exception() is None
        assert settlement is cleanup.settlement and settlement.done() and not settlement.cancelled()
        result = task.result()
        assert type(result) is _Result
        assert result is settlement.result() is body["owner_result"] is body["settlement_result"]
        primary = body["primary"]
        assert result.error is primary and type(primary) is _EntryFault
        assert primary.args == ("private original commit delivery failure",)
        assert getattr(primary, "__notes__", ()) == ()
        cancellation = case.body_primary
        assert body["cancellation"] is cancellation and cancellation is not primary
        assert type(cancellation) is asyncio.CancelledError
        assert cancellation.args == ("original body cancellation",)
        assert tuple(getattr(cancellation, "__notes__", ())) == body["cancellation_notes"]
        assert body["cancellation_notes"] == ("additional search cleanup failure: _EntryFault",)
        _same_items(case.route_errors, body["route_errors"])
        _same_items(case.route_errors, [primary])
        _same_items(case.route_tasks, body["route_tasks"])
        _same_items(case.route_tasks, [task])
        _same_items(case.factory_tasks, body["factory_tasks"])
        _same_items(case.factory_tasks, [task])
        assert cleanup.started and cleanup.setup_error is None
        assert not cleanup.fallback_started and cleanup.fallback_driver is None
        assert cleanup.scopes == {False: "cancel"} and cleanup.applied_scopes == set()
        assert cleanup.causes == slot.causes == {"cancel"}
        assert cleanup.cause_generation == slot.cause_generation == 1
        assert cleanup.acknowledged_cause_generation == slot.acknowledged_cause_generation == 0

        (original,) = case.originals
        assert case.originals is harness["originals"] and body["original"] is original
        assert len(body["committed"]) == 1
        outcome = original.transaction_outcome
        assert outcome is body["outcome"] and outcome.state == "unknown" and outcome.exit_complete
        assert type(outcome.transaction_id) is UUID and outcome.transaction_id.int != 0
        attempt = body["attempt"]
        assert slot.route_removal is attempt and case.preparations == [attempt]
        assert attempt.original is original and attempt.owner is task
        assert type(attempt.transaction_id) is UUID and attempt.transaction_id.int != 0
        assert attempt.transaction_id == outcome.transaction_id
        assert body["attempt_flags"] == (True, True, True, True, True, True)
        assert (
            attempt.entry_settled, attempt.bound, attempt.capture_started,
            attempt.capture_stored, attempt.sealed, attempt.claimed,
        ) == body["attempt_flags"]
        _same_items(
            (attempt.token, attempt.start, attempt.cursor, attempt.scope, attempt.capture,
             attempt.ownership, attempt.source_fence, attempt.expected_sources, attempt.settlement),
            body["proof"],
        )
        assert attempt.start is slot.start
        assert attempt.capture is not None and attempt.capture[0] == "unsent"
        assert attempt.ownership is not None and attempt.source_fence is not None
        assert attempt.expected_sources == _SourceIds(reservation_id=case.route.budget_reservation_id)
        candidate = attempt.candidate
        assert candidate is body["candidate"] and type(candidate) is _Candidate
        assert candidate.effect == "cursor" and candidate.key == slot.cursor.key
        assert candidate.revision == 4 and candidate.phase == "closing"
        assert not candidate.validation_entered and not candidate.cleanup_complete
        assert candidate.sources == attempt.expected_sources
        assert candidate.terminal_source_kind is candidate.terminal_source_id is None
        assert candidate.removed_source_fence is candidate.removed_operation_key is None
        assert candidate.removed_operation_revision is None
        assert attempt.settlement is not settlement
        assert attempt.settlement.done() and not attempt.settlement.cancelled()
        assert attempt.settlement.result() is None
        assert owner.handoff.status._pending(slot) is attempt.settlement
        assert case.pending_probes == [(attempt, task)]
        _same_items(case.pending_probes, body["pending_probes"])

        assert record.lease is entry["lease"] is body["record"][0] and record.lease is not None
        assert record.cleanup is body["record"][1] is cleanup
        producer = record.producer_quiescent
        assert producer is entry["producer"] is body["record"][2]
        assert producer.done() and not producer.cancelled() and producer.result() is None
        assert (record.phase, record.closing, record.plan) == body["record"][3:]
        assert record.phase == "CLEANING" and record.closing and record.plan is None
        assert slot.body_task is slot.attempt is slot.route_removal_ack is slot.finish_permit is None
        assert not slot.finish_attempted and not slot.retired
        assert slot.cursor is entry["cursor"] is attempt.cursor is body["slot"][4]
        assert slot.acknowledged is entry["acknowledged"] is body["slot"][5]
        assert slot.acknowledgment == entry["acknowledgment"] == body["slot"][6]
        assert body["slot"] == (
            None, None, attempt, None, slot.cursor, slot.acknowledged,
            slot.acknowledgment, False, None, False,
        )
        assert _cursor(owner) == case.cursor
        assert case.cursor[1:] == (
            3, "reserved", False, False,
            _SourceIds(reservation_id=case.route.budget_reservation_id,
                       route_authorization_id=case.route.route_authorization_id),
        )
        assert evidence["capture"].tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
        assert len(body["events"]) == 1
        assert body["events"][0].revoked_route_authorization_ids == (case.route.route_authorization_id,)

        inventories = evidence["inventories"]
        assert tuple(len(items) for items, _, _ in inventories) == (2, 1, 2)
        assert inventories[0][0] is owner.originals is fixture["owner_originals"]
        assert inventories[1][0] is fixture["adapter_originals"]
        assert inventories[2][0] is evidence["capture"].setup_originals
        assert len({id(items) for items, _, _ in inventories}) == 3
        _same_items(owner.originals, (*entry["owner_items"], original))
        _same_items(owner.originals, body["owner_items"])
        _same_items(tuple(item.transaction_outcome for item in owner.originals), body["owner_outcomes"])
        _same_items(fixture["adapter_originals"], entry["adapter_items"])
        states = (("committed", "unknown"), ("committed",), ("committed", "rolled_back"))
        for (items, exact, outcomes), expected in zip(inventories, states, strict=True):
            _same_items(items, exact)
            assert tuple(item.state for item in outcomes) == expected
            for item, native in zip(items, outcomes, strict=True):
                assert type(item) is AsyncUnitOfWork and item.transaction_outcome is native
                assert native.exit_complete and item.terminal_release_complete
                assert item._sync is item._task_owner is None
                assert not item._owns_lock and not item._owner_claimed
                assert sum(value is item for group, _, _ in inventories for value in group) == 1
        read_original = body["read_original"]
        assert type(read_original) is AsyncUnitOfWork
        assert all(read_original is not item for items, _, _ in inventories for item in items)
        read_outcome = read_original.transaction_outcome
        assert read_outcome is body["read_outcome"]
        assert read_outcome.state == "rolled_back" and read_outcome.exit_complete
        assert read_original.terminal_release_complete
        assert read_original._sync is read_original._task_owner is None
        assert not read_original._owns_lock and not read_original._owner_claimed

    def require_roots():
        capture, owner = evidence["capture"], evidence["entry"]["owner"]
        _database_roots(database, custody, engine, pool, factory, lease)
        assert factory._registration_closed is evidence["registration_closed"]
        assert factory._active_owner is None and not factory._transaction_lock.locked()
        assert not factory.terminal_cleanup_quarantined
        assert capture.database is database and capture.record is owner.record
        assert capture.setup_complete and capture.setup_error is None
        assert capture.subject is owner.subject and capture.originals is owner.originals
        assert owner.handoff.status is capture.bridge
        assert owner.handoff.operations is capture.tracker is capture.sessions._coordinator.operations
        assert capture.sessions.active is capture.admission is owner.record.admission
        assert capture.bridge._subject_source is capture.source
        assert capture.source._uow_factory is factory and capture.source._sessions is capture.sessions
        assert capture.source._context_producer is capture.provider
        assert capture.provider._sessions is capture.sessions
        assert capture.provider._search_subjects is capture.source
        process = capture.bridge._process_binding
        assert process is not owner.record.binding
        assert process._lease is lease and process._factory is factory
        assert process._database == database.path and process._epoch == database.process_epoch
        assert capture.bridge.process_epoch == database.process_epoch
        _same_items(
            (capture.provider, capture.context, capture.subject, capture.source, capture.bridge,
             capture.sessions, capture.tracker, capture.admission, owner.record.binding, process),
            evidence["graph"],
        )
        assert any(item is capture for item in support._CAPTURE_FIXTURE_CUSTODY)
        assert not capture.body_released and not capture.session_finished
        assert capture.finish_task is None
        assert database.additional_cleanup_tasks == [] and custody["shutdowns"] == []

    async def observe_close(capture, *, record, primary=None):
        entry = evidence.get("entry")
        if entry is None or capture.database is not database or record is not entry["record"]:
            return await saved_close(capture, record=record, primary=primary)
        closes.append((capture, record, primary, asyncio.current_task()))
        if (
            primary is not None
            or evidence.get("body_complete") is not True
            or evidence.get("harness_complete") is not True
        ):
            return await saved_close(capture, record=record, primary=primary)
        assert len(closes) == 1 and asyncio.current_task() is body_task
        (selected,) = [
            item for item in support._CAPTURE_FIXTURE_CUSTODY
            if item.database is database and item.record is record
            and item.originals is entry["owner"].originals
        ]
        assert selected is capture
        evidence["capture"] = capture
        evidence["graph"] = (
            capture.provider, capture.context, capture.subject, capture.source, capture.bridge,
            capture.sessions, capture.tracker, capture.admission, record.binding,
            capture.bridge._process_binding,
        )
        evidence["inventories"] = tuple(
            (items, tuple(items), tuple(item.transaction_outcome for item in items))
            for items in (
                capture.originals, evidence["route_fixture"]["adapter_originals"], capture.setup_originals
            )
        )
        evidence["registration_closed"] = factory._registration_closed
        require_domain()
        require_roots()
        assert capture.cleanup_errors == database.additional_cleanup_errors == []
        evidence["close_observed"] = True
        return await saved_close(capture, record=record, primary=primary)

    clock, escaped = FakeClock(_NOW), None
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(support, "close_search_subject_capture", observe_close)
        try:
            await run_body(
                database, clock, catalog.__wrapped__(), budget_evidence.__wrapped__(clock), patch,
                capture_evidence=evidence,
            )
        except BaseException as error:
            escaped = error
        if (
            evidence.get("body_complete") is not True
            or evidence.get("harness_complete") is not True
            or evidence.get("close_observed") is not True
        ):
            raise AssertionError("UNKNOWN body, harness or actual close incomplete") from escaped
    assert support.close_search_subject_capture is saved_close
    _PROBE_ROOTS.append(escaped)

    def require_refusal():
        require_domain()
        require_roots()
        capture = evidence["capture"]
        assert len(closes) == 1
        _same_items(closes[0], (capture, capture.record, None, body_task))
        assert type(escaped) is RuntimeError
        assert escaped.args == ("search_capture_fixture_status_original_pending",)
        assert escaped is not evidence["body"]["primary"]
        assert escaped is not evidence["body"]["cancellation"]
        _same_items(capture.cleanup_errors, [escaped])
        _same_items(database.additional_cleanup_errors, [escaped])

    require_refusal()
    # Outside the close-error catch: run the genuine normal-exit finalizer once.
    refused = None
    try:
        await context.__aexit__(None, None, None)
    except BaseException as error:
        refused = error
    assert refused is escaped
    _PROBE_ROOTS.append(refused)
    require_refusal()


if __name__ == "__main__":
    scenario, raw_root = sys.argv[1:]
    assert scenario == _SCENARIO
    selected_root = Path(raw_root)
    assert selected_root.is_absolute() and selected_root.is_dir()
    asyncio.run(_probe(selected_root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
```

## Report

Write the full report to .superpowers/sdd/search-route-entry-unknown-fixture-report.md: files changed, SHA-256, source self-review, RED reference, GREEN explicitly not run by you/ROOT pending, concerns. Return DONE / DONE_WITH_CONCERNS / BLOCKED / NEEDS_CONTEXT, no commit, source-only test summary and report path.
