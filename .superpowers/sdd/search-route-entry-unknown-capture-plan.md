# Held UNKNOWN Route-Entry Capture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. ROOT owns release and runtime; this document grants neither.

**Goal:** Contain the one original UNKNOWN route-entry test in a dedicated child while proving the actual pending-close refusal and retained custody.

**Architecture:** Keep the original body, native commit injection, SQL reads, owner probe and normal fixture unwind. A dedicated fixture calls the existing child launcher, observes actual capture close with `primary=None`, and invokes the genuine database finalizer once after catching the close error. It does not call or modify the normal-close lifetime runner.

**Tech Stack:** Existing Python 3.12, asyncio, pytest, SQLAlchemy and genuine scratch SQLCipher fixtures; no dependencies added.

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

## Task 1: Two-path implementation, after explicit release

**Files:**

- Modify: `tests/integration/search/test_search_owned_route_entry_faults.py`, only the UNKNOWN import/wrapper/body seam and passive final-body evidence.
- Create: `tests/fixtures/search_route_entry_unknown_capture_probe.py`.
- Test: existing exact UNKNOWN selector. No new acceptance modes or mirrored unit tests.

**Interfaces:**

- Parent: `run_capture_child(tmp_path, scenario)` accepts only `"unknown_commit"`; delegates to existing `run_entry_capture_child(tmp_path, *, module_name, scenario, label)`.
- Original body: `_run_owned_route_unknown_commit_retains_original_without_finish_or_replay(database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None)`.
- Child: `_probe(root)` consumes that body and fixed evidence keys. Evidence root keys are `route_fixture`, `entry`, `body`, `body_complete`, `harness`, `harness_complete`, `capture`, `graph`, `inventories`, `registration_closed`, `close_observed`. There are no optional success modes.

- [ ] Re-freeze the accepted caller and shared dependencies; retain a source-only beforeimage artifact. Confirm grouped8 acceptance and this plan's separate approval before touching Python.
- [ ] Add this exact caller import alongside the other entry probe imports:

```python
from tests.fixtures.search_route_entry_unknown_capture_probe import (
    run_capture_child as run_unknown_capture_child,
)
```

- [ ] Replace only the UNKNOWN function's signature and opening `_entry_case` statement with this wrapper and helper header. Keep the existing body from `primary = _EntryFault(...)` through its final `assert len(case.factory_tasks) == 1` exactly, including nesting, injection and all assertions:

```python
async def test_owned_route_unknown_commit_retains_original_without_finish_or_replay(tmp_path):
    run_unknown_capture_child(tmp_path, "unknown_commit")


async def _run_owned_route_unknown_commit_retains_original_without_finish_or_replay(
    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None
):
    async with _entry_case(
        database,
        route_clock,
        catalog,
        budget_evidence,
        monkeypatch,
        capture_evidence=capture_evidence,
    ) as case:
```

- [ ] Immediately after that unchanged final assertion, still inside `_entry_case`, append only this passive evidence block. No earlier hooks or SQL callback changes are needed: reaching this block proves every original body assertion and the existing read-only context have completed.

```python
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                case=case,
                task=asyncio.current_task(),
                primary=primary,
                cancellation=case.body_primary,
                cancellation_notes=tuple(getattr(case.body_primary, "__notes__", ())),
                cleanup=cleanup,
                cleanup_owner=cleanup.owner,
                cleanup_settlement=cleanup.settlement,
                owner_result=cleanup.owner.result(),
                settlement_result=cleanup.settlement.result(),
                original=original,
                outcome=outcome,
                committed=tuple(committed),
                native_commit=native_commit,
                restored_commit=Connection.commit,
                read_original=read_original,
                read_outcome=read_original.transaction_outcome,
                events=tuple(events),
                attempt=attempt,
                candidate=attempt.candidate,
                proof=(
                    attempt.token,
                    attempt.start,
                    attempt.cursor,
                    attempt.scope,
                    attempt.capture,
                    attempt.ownership,
                    attempt.source_fence,
                    attempt.expected_sources,
                    attempt.settlement,
                ),
                attempt_flags=(
                    attempt.entry_settled,
                    attempt.bound,
                    attempt.capture_started,
                    attempt.capture_stored,
                    attempt.sealed,
                    attempt.claimed,
                ),
                record=(
                    case.owner.record.lease,
                    case.owner.record.cleanup,
                    case.owner.record.producer_quiescent,
                    case.owner.record.phase,
                    case.owner.record.closing,
                    case.owner.record.plan,
                ),
                slot=(
                    case.slot.body_task,
                    case.slot.attempt,
                    case.slot.route_removal,
                    case.slot.route_removal_ack,
                    case.slot.cursor,
                    case.slot.acknowledged,
                    case.slot.acknowledgment,
                    case.slot.finish_attempted,
                    case.slot.finish_permit,
                    case.slot.retired,
                ),
                owner_items=tuple(case.owner.originals),
                owner_outcomes=tuple(item.transaction_outcome for item in case.owner.originals),
                factory_tasks=tuple(case.factory_tasks),
                route_tasks=tuple(case.route_tasks),
                route_errors=tuple(case.route_errors),
                pending_probes=tuple(case.pending_probes),
                signals=tuple(case.signals),
                network_calls=tuple(case.network_calls),
            )
            capture_evidence["body_complete"] = True
```

- [ ] Create the complete new fixture below. Parent import loads only standard-library modules and the existing standard-library launcher module. Third-party/domain imports occur only inside `_probe`. This fixture does not use the shared normal-close probe, native task observers, any fabricated manager failure, or additional SQL reads.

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

## Task 2: Frozen-source review, then ROOT-only qualification

- [ ] Review all two-path source bytes independently before runtime. Reverse exactly the import, wrapper/helper header, `_entry_case` argument and trailing passive block; compare the resulting **whole caller** byte-for-byte and by SHA to the just-frozen accepted caller. Also compare the original UNKNOWN inner body, including comments and injection, to baseline. Merely counting assertions is insufficient. No shared helper or grouped8 edits are allowed.
- [ ] Verify the fixture has only one real close delegation on the success path and one genuine DB finalizer invocation; no manually appended cleanup errors/tasks, no extra native close/read, no factory stub, and no manager observation or task creation. Root records all source hashes and reads the complete new file and caller diff.
- [ ] ROOT may then run existing installed tooling on only the two released paths:

```sh
.venv/bin/ruff format --no-cache --check tests/integration/search/test_search_owned_route_entry_faults.py tests/fixtures/search_route_entry_unknown_capture_probe.py
.venv/bin/ruff check --no-cache tests/integration/search/test_search_owned_route_entry_faults.py tests/fixtures/search_route_entry_unknown_capture_probe.py
```

If formatting changes bytes, preserve original-body formatting and unrelated caller content, re-freeze, reconstruct and review again before runtime. Both final checks must exit0. No contributor runs any checks in the plan-only phase.

- [ ] ROOT qualifies the exact singleton first, using the unchanged established bounded command recipe below. This is a command recipe only; do not add infrastructure files or clone the parent-facing launcher. Each command gets a fresh private scratch directory/process group, the 512 MiB prelaunch floor, 180-second deadline, exact group kill on interruption/timeout, 10-second reap, no pytest cache/bytecode, and the launcher's unchanged child40/kill-reap5 limits. Use short tool polling; no blocking tool wait exceeds 60 seconds. At most two groups run concurrently; controls start only after singleton success.

```sh
tuntun_entry_capture_group() {
    local tuntun_entry_group="$1"
    shift
    local tuntun_entry_scratch
    tuntun_entry_scratch=$(mktemp -d "/private/tmp/tuntun-entry-unknown-${tuntun_entry_group}.XXXXXX") || return
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -c '
import os, signal, subprocess, sys
disk = os.statvfs(".")
if disk.f_bavail * disk.f_frsize < 512 * 1024 * 1024:
    raise SystemExit("insufficient scratch space: test not launched")
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp", PYTHONDONTWRITEBYTECODE="1")
child = subprocess.Popen(sys.argv[1:], start_new_session=True, env=child_env)
try:
    result = child.wait(timeout=180)
except BaseException:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=10)
    raise
raise SystemExit(result)
' .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider \
        --basetemp="$tuntun_entry_scratch" "$@"
}
tuntun_entry_capture_group unknown1 'tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_unknown_commit_retains_original_without_finish_or_replay'
```

Expected: exit0, one pass, no teardown error; known warning remains recorded. Failure of a source-derived predicate requires examination, not relaxed outcomes, extra cleanup, or acceptance modes. A green parent represents contained refusal, not successful cleanup.

- [ ] After target success, run every accepted72 control exactly once on the frozen source. Preserve the established positive selector splits, parameter families and bounds:

```sh
tuntun_entry_capture_group partial1 'tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_partial_entry_recovers_before_owner_returns'
tuntun_entry_capture_group sql7 'tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage'
tuntun_entry_capture_group factory1 'tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_factory_failure_abandons_only_unnoted_attempt'
tuntun_entry_capture_group constructor1 'tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_constructor_failure_observes_native_no_transaction'
tuntun_entry_capture_group route14 'tests/integration/search/test_search_owned_route_empty_released.py' 'tests/integration/search/test_search_route_persistence.py'
tuntun_entry_capture_group closing12 \
  'tests/integration/search/test_search_route_closing_capture_faults.py' \
  'tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_indexed_route_callers_fail_closed_without_mutation' \
  'tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_mixed_selected_set_rejects_before_first_financial_mutation' \
  'tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation' \
  'tests/integration/search/test_search_owned_route_entry_faults.py::test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard'
tuntun_entry_capture_group policy8 \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_closed_owner_blocks_release_despite_real_complete_rollback' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_nonaffirmative_rollback_never_releases_on_escaped_error'
tuntun_entry_capture_group policy13 \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_issues_once_after_genuine_reservation_acknowledgment' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_cancelled_callback_retains_exact_private_continuation_before_close' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_completed_rollback_releases_exact_real_reservation_once_and_abandons' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_genuine_denied_reservation_stops_before_route_and_release' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_genuine_first_substitution_never_releases_arbitrary_identifier' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_valid_substituted_pricing_fails_real_source_proof_before_insert' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_real_release_failure_keeps_primary_and_only_opaque_secondary_note'
tuntun_entry_capture_group answer9 'tests/integration/search/test_search_status_answer_path.py'
tuntun_entry_capture_group components6 'tests/integration/search/test_search_status_answer_components.py'
```

Counts: `1+7+1+1+14+12+8+13+9+6 = 72` controls, plus UNKNOWN1 = **73 distinct nodes**. SQL parameter IDs remain `provider_call_close`, `reservation_release`, `marker_delete`, `index_delete`, `canonical_delete`, `current_cas`, `outbox_insert`. Use the same positive-selector no-cache collection witness if needed to identify parameter IDs; collection alone is not runtime evidence. Do not replace these groups with a whole-module run or negative filters, and do not silently repeat passing controls without a changed-source/failure reason.

- [ ] Save complete commands, all source hashes, positive selector/collection witnesses, launch/session/chunk IDs, full terminal output, exit codes, counts/warnings and any timeout/reap result. Retain scratch and diagnostic artifacts. Independently review source-to-run binding, exact whole-beforeimage restoration, unchanged accepted dependencies and all 73 distinct terminal results before acceptance. Requalify affected groups after any source correction; old results do not bind new bytes.
- [ ] ROOT acceptance must state that UNKNOWN remains held and the test contains its genuine failed close/finalizer. No session/database cleanup, production change, Gate B/D, Phase1, installed-database, robot, VPN or home acceptance is implied. No commit is part of this plan's release.

## Shared source freeze read for this plan

| Source | SHA-256 |
| --- | --- |
| `tests/fixtures/search_route_entry_capture_lifetime.py` | `ab8d24532376da0b05bebf18c98dee5a628cd071515c680ca8f2f02e1a0615e4` |
| `tests/fixtures/search_capture_fault_probe.py` | `e99f421ba75bdb73aaec94173b6d684bb3ff6d1858df6af560a0cb0251b5e708` |
| `tests/fixtures/search_answer_direct_capture_probe.py` | `2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934` |
| `tests/fixtures/search_subject_capture.py` | `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759` |
| `tests/fixtures/search_status_owned.py` | `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0` |
| `tests/integration/search/test_search_route_persistence.py` | `2f4bcd39bdc67f11e9472a1e483cc25a4d62c088bf74e5bbd6b28ae7cbcbb46e` |
| `tests/integration/search/test_search_status_route_writes.py` | `cd6e44037534521a2a4e4fb801122e08a0fa4e3e1561a86031b8338592b9eb43` |
| `tests/integration/search/test_search_status_budget_writes.py` | `2d2aaf4acc28efd112ac40a46aeb7d485ce22c60038fe78a3a0535df61d989ba` |
| `apps/core/src/tuntun_core/services/search/operation_handoff.py` | `14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc` |
| `apps/core/src/tuntun_core/services/search/status_writes.py` | `b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242` |

Self-review: the two-path topology keeps the original body and guard order; fixed evidence includes historical body/result/slot/candidate/native outcome and explicit intentional inventory aliasing. The existing pure `_same_items` is imported lazily rather than duplicated. The probe independently saves `Connection.commit` before running the body and binds all body/restored/current references to that genuine method. Outcome and attempt transaction IDs must both be exact, nonzero UUIDs and equal. Only actual E enters the shared error lists; the real finalizer runs outside the catch and preserves roots with no tasks/shutdown; launcher and all positive control splits/bounds are unchanged. All added predicates remain source-derived pending ROOT qualification. Plan review and source release remain separate.
