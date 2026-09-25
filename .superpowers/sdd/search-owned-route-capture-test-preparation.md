# Owned route capture authority test preparation

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans only after root releases this test packet. This document contains proposed tests, not permission to execute them.

**Goal:** Prove exact owner/bridge/token/original authority and complete retained-capture comparison before the first route-removal write.

**Architecture:** Reuse the released genuine `_entry_case` harness, real signed route producer, actual `_request` cleanup task and native originals. Intercept only a boundary to inject a negative argument or real same-transaction SQL drift; successful first capture/claim always delegates to the genuine implementation.

**Tech Stack:** Existing pytest/asyncio, migrated SQLCipher and SQLAlchemy connection statement observation.

## Global constraints

- Source document only; no production/test source edits, Python, tests, statics, Git or external execution was performed for this preparation.
- Adopted spec: `docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md`, read in full.
- Shared schema: `.superpowers/sdd/search-unsent-owned-bridge-code-plan.md` Task 1 and `.superpowers/sdd/search-unsent-owned-repository-code-plan.md`. Target13 is canonical/index/household/current/budget/markers/calls/accounting/preserved-proof/classification/subject/proof-call/already-released. Slot 8 is always the exact preserved-proof 2-tuple. No independent codec or schema is introduced here.
- No synthetic successful cursor, candidate, claim, outcome, owner, finance row or capture is used. Malformed values and SQL corruption are negative-only inputs, inside an actual cleanup original that must roll back completely.
- SQL-trigger and generic old-helper guard tests belong to the repository writer's packet. Native callback/commit delivery, acknowledgement and close/release faults belong to the separate native fault packet.
- Root owns execution and acceptance. Terminal/completion Gate B remains outside these tests' success claims.

## Single implementation task

**Create, only after release:** `tests/integration/search/test_search_owned_route_capture_authority.py`.

**Existing genuine helpers:** Import `_entry_case`, `_request_cleanup`, `_wait_event`, `_quiesce_producer_once` from `tests/integration/search/test_search_owned_route_entry_faults.py`. `_entry_case` itself uses `_real_route`, which invokes genuine start/reserve/signed route producers, and installs a real empty citation manager. Do not copy or replace that harness.

**Fixed authority interfaces exercised:**

```python
capture_route_removal_in_uow(db, *, preparation) -> None
remove_route_source_in_uow(db, *, ownership) -> None
require_route_original(preparation, db) -> _RouteRemovalScope
_record_route_capture(preparation, db, *, capture) -> None
route_removal_write_capture(ownership, db) -> _RouteRemovalCapture
claim_route_removal(ownership, db, *, observed_capture) -> None
```

- [ ] Create the complete test module below. All observations inside synchronous repository/facet interception execute in the actual cleanup original's native worker. Connection listeners retain strings only and are removed before that callback exits.

```python
from __future__ import annotations

import asyncio
from contextlib import contextmanager
from copy import copy
from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy import event
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.search import status_writes
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.search.status_writes import _SearchStatusBridge, _WorkerFacet

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_owned_route_entry_faults import (
    _entry_case,
    _quiesce_producer_once,
    _request_cleanup,
    _wait_event,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    _snapshot_in_uow,
    alternate_database,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "alternate_database", "route_clock"]


@contextmanager
def _trace_sql(db):
    assert type(db) is UnitOfWork and db.connection is not None
    connection = db.connection
    statements = []

    def observed(conn, cursor, statement, parameters, context, executemany):
        assert conn is connection
        statements.append(statement)

    event.listen(connection, "before_cursor_execute", observed)
    try:
        yield statements
    finally:
        event.remove(connection, "before_cursor_execute", observed)


def _writes(statements):
    verbs = {"INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "DROP", "ALTER"}
    return [sql for sql in statements if sql.lstrip().split(None, 1)[0].upper() in verbs]


def _attempt_in_worker(case, db):
    attempt = case.slot.route_removal
    assert attempt is not None and case.cleanup is not None
    assert attempt.owner is case.cleanup.owner
    assert attempt.original is case.originals[-1]
    assert attempt.entry_settled and attempt.bound
    outcome = db.transaction_outcome
    assert outcome is not None and outcome.state == "active" and not outcome.exit_complete
    assert attempt.transaction_id == outcome.transaction_id
    assert not case.originals[-1].terminal_release_complete
    assert not case.owner.handoff.status._lock.locked()
    return attempt


async def _finish_rejection(case, database, before, cursor, signals, *, originals=1):
    await _wait_event(case.route_finished)
    await _quiesce_producer_once(case)
    cleanup = case.cleanup
    assert cleanup is not None and cleanup.owner is not None
    assert cleanup.owner.done() and not cleanup.owner.cancelled()
    assert cleanup.settlement.done()
    result = cleanup.settlement.result()
    assert result is cleanup.owner.result()
    assert len(case.route_errors) == 1 and result.error is case.route_errors[0]
    primary = case.route_errors[0]
    assert isinstance(primary, PermissionError)
    assert case.route_tasks == [cleanup.owner]
    assert len(case.originals) == len(case.factory_tasks) == originals
    assert case.factory_tasks == [cleanup.owner] * originals
    assert getattr(case.body_primary, "__notes__", ()) == [
        f"additional search cleanup failure: {type(primary).__name__}"
    ]
    for original in case.originals:
        assert original.terminal_release_complete is True
    original = case.originals[-1]
    outcome = original.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back" and outcome.exit_complete
    attempt = case.preparations[-1]
    assert attempt.settlement.done() and attempt.original is None
    assert attempt.capture is None and attempt.candidate is None
    assert case.slot.route_removal is None
    assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
    assert case.slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
    assert cleanup.applied_scopes == set()
    assert case.slot.finish_permit is None and not case.slot.retired
    assert case.owner.record.lease is None and case.owner.record.cleanup is None
    assert _cursor(case.owner) == cursor
    assert case.signals == signals and case.network_calls == []
    assert await _snapshot(database) == before
    return primary


@pytest.mark.parametrize("empty", [False, True], ids=["route", "checked-empty-target"])
async def test_owned_route_wrong_repository_bridge_rejects_before_capture_sql(
    database, route_clock, catalog, budget_evidence, monkeypatch, empty
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        baseline = {
            "sql": await _snapshot(database), "cursor": _cursor(case.owner),
            "signals": list(case.signals),
        }
        other = _SearchStatusBridge(process_epoch=uuid4(), clock=route_clock)
        foreign = SqlSearchStatusRepository(
            budget_evidence=budget_evidence, clock=route_clock, status=other._worker_facet()
        )
        foreign_capture = foreign.capture_route_removal_in_uow
        probes = []

        def capture(db, *, preparation):
            attempt = _attempt_in_worker(case, db)
            assert attempt.token is preparation and not attempt.capture_started
            assert (attempt.cursor.sources.route_authorization_id is None) is empty
            with _trace_sql(db) as statements:
                try:
                    foreign_capture(db, preparation=preparation)
                finally:
                    assert statements == []
                    assert not attempt.capture_started and not attempt.capture_stored
                    assert not attempt.claimed and attempt.candidate is None
                    probes.append("foreign bridge rejected before SQL")

        observed_route = case.lifecycle.close_owned_turn

        async def empty_then_foreign(*, handoff, record, cleanup, reason):
            assert asyncio.current_task() is cleanup.owner
            # This is a real complete removal, not a fabricated empty cursor.
            await case.owned_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
            assert len(case.originals) == 1
            first = case.originals[0]
            assert first.terminal_release_complete
            assert first.transaction_outcome.state == "committed"
            assert first.transaction_outcome.exit_complete
            assert _cursor(case.owner)[1:3] == (4, "closing")
            assert _cursor(case.owner)[5].route_authorization_id is None
            assert cleanup.applied_scopes == set() and cleanup.acknowledged_cause_generation == 0

            def prove_empty(db):
                selected = case.owner.repository.select_in_uow(db, household_id=case.route.household_id)
                assert selected is not None and selected.revision == 4
                assert selected.route_authorization_id is None and selected.phase == "closing"

            async with database.factory() as read:
                await read.run_sync(prove_empty)
            baseline.update(
                sql=await _snapshot(database), cursor=_cursor(case.owner), signals=list(case.signals)
            )
            handoff._status_repository = foreign
            await observed_route(handoff=handoff, record=record, cleanup=cleanup, reason=reason)

        with monkeypatch.context() as patch:
            patch.setattr(foreign, "capture_route_removal_in_uow", capture)
            if empty:
                patch.setattr(case.lifecycle, "close_owned_turn", empty_then_foreign)
            else:
                patch.setattr(case.owner.handoff, "_status_repository", foreign)
            _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _finish_rejection(
                case, database, baseline["sql"], baseline["cursor"], baseline["signals"],
                originals=2 if empty else 1,
            )
        assert probes == ["foreign bridge rejected before SQL"]


@pytest.mark.parametrize("token_kind", ["wrong", "copied"])
async def test_owned_route_wrong_or_copied_token_rejects_before_capture_sql(
    database, route_clock, catalog, budget_evidence, monkeypatch, token_kind
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        real_capture = case.owner.repository.capture_route_removal_in_uow
        probes = []

        def capture(db, *, preparation):
            attempt = _attempt_in_worker(case, db)
            assert attempt.token is preparation
            invalid = object() if token_kind == "wrong" else copy(preparation)
            assert invalid is not preparation
            with _trace_sql(db) as statements:
                try:
                    real_capture(db, preparation=invalid)
                finally:
                    assert statements == [] and not attempt.capture_started
                    assert not attempt.capture_stored and not attempt.claimed
                    probes.append(token_kind)

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.repository, "capture_route_removal_in_uow", capture)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert probes == [token_kind]


async def test_owned_route_binding_rejects_a_different_genuine_original(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        wrong = case.owner.originals[0]
        assert wrong.terminal_release_complete and wrong.transaction_outcome.exit_complete
        bind = case.owner.handoff._status_bind_route_original
        probes = []

        def wrong_bind(record, cleanup, token, original):
            assert asyncio.current_task() is cleanup.owner
            attempt = case.slot.route_removal
            assert attempt.original is original is case.originals[-1]
            assert wrong is not original
            assert original.transaction_outcome.state == "active"
            assert original.transaction_outcome.transaction_id != wrong.transaction_outcome.transaction_id
            try:
                bind(record, cleanup, token, wrong)
            finally:
                assert attempt.original is original and not attempt.bound
                assert not attempt.capture_started and not attempt.claimed
                probes.append("wrong original")

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.handoff, "_status_bind_route_original", wrong_bind)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert probes == ["wrong original"]
        assert case.preparations[-1].entry_settled and not case.preparations[-1].bound


async def test_owned_route_worker_rejects_a_different_real_active_transaction(
    database, alternate_database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before, other_before = await _snapshot(database), await _snapshot(alternate_database)
        real_capture = case.owner.repository.capture_route_removal_in_uow
        probes = []

        def capture(db, *, preparation):
            attempt = _attempt_in_worker(case, db)
            foreign = UnitOfWork(alternate_database.engine)
            try:
                with foreign:
                    observed = foreign.transaction_outcome
                    assert observed is not None and observed.state == "active"
                    assert observed.transaction_id != attempt.transaction_id
                    with _trace_sql(foreign) as statements:
                        try:
                            real_capture(foreign, preparation=preparation)
                        finally:
                            assert statements == [] and not attempt.capture_started
                            probes.append("different active transaction")
            finally:
                assert foreign.transaction_outcome.state == "rolled_back"
                assert foreign.connection is None

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.repository, "capture_route_removal_in_uow", capture)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert probes == ["different active transaction"]
        assert await _snapshot(alternate_database) == other_before


@pytest.mark.parametrize("boundary", ["capture", "store", "claim"])
async def test_owned_route_capture_store_and_claim_are_one_shot(
    database, route_clock, catalog, budget_evidence, monkeypatch, boundary
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        real_capture = case.owner.repository.capture_route_removal_in_uow
        real_store = _WorkerFacet._record_route_capture
        real_claim = _WorkerFacet.claim_route_removal
        firsts = []

        def duplicate_capture(db, *, preparation):
            assert real_capture(db, preparation=preparation) is None
            attempt = _attempt_in_worker(case, db)
            retained = attempt.capture
            assert attempt.capture_started and attempt.capture_stored and retained is not None
            firsts.append("capture")
            with _trace_sql(db) as statements:
                try:
                    real_capture(db, preparation=preparation)
                finally:
                    assert statements == [] and attempt.capture is retained
                    assert not attempt.claimed and attempt.candidate is None

        def duplicate_store(facet, preparation, db, *, capture):
            if facet is not case.owner.status:
                return real_store(facet, preparation, db, capture=capture)
            assert real_store(facet, preparation, db, capture=capture) is None
            attempt = _attempt_in_worker(case, db)
            assert attempt.capture is capture and attempt.capture_stored
            firsts.append("store")
            with _trace_sql(db) as statements:
                try:
                    real_store(facet, preparation, db, capture=capture)
                finally:
                    assert statements == [] and attempt.capture is capture
                    assert not attempt.claimed and attempt.candidate is None

        def duplicate_claim(facet, ownership, db, *, observed_capture):
            if facet is not case.owner.status:
                return real_claim(facet, ownership, db, observed_capture=observed_capture)
            attempt = _attempt_in_worker(case, db)
            assert attempt.sealed and attempt.ownership is ownership and not attempt.claimed
            # observed_capture came from the real writer's complete reopening.
            assert observed_capture == attempt.capture
            assert real_claim(facet, ownership, db, observed_capture=observed_capture) is None
            assert attempt.claimed and attempt.candidate is None
            firsts.append("claim")
            with _trace_sql(db) as statements:
                try:
                    real_claim(facet, ownership, db, observed_capture=observed_capture)
                finally:
                    assert statements == [] and attempt.claimed and attempt.candidate is None

        with monkeypatch.context() as patch:
            if boundary == "capture":
                patch.setattr(case.owner.repository, "capture_route_removal_in_uow", duplicate_capture)
            elif boundary == "store":
                patch.setattr(_WorkerFacet, "_record_route_capture", duplicate_store)
            else:
                patch.setattr(_WorkerFacet, "claim_route_removal", duplicate_claim)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert firsts == [boundary]


async def test_owned_route_equal_replacement_fence_is_not_the_minted_fence(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        real_remove = case.owner.repository.remove_route_source_in_uow
        probes = []

        def remove(db, *, ownership):
            attempt = _attempt_in_worker(case, db)
            assert attempt.sealed and attempt.ownership is ownership
            minted = ownership._source_fence
            assert minted is not None and attempt.source_fence is minted
            equal_replacement = replace(minted)
            assert equal_replacement == minted and equal_replacement is not minted
            # Deliberate negative tampering, not a way to mint positive authority.
            object.__setattr__(ownership, "_source_fence", equal_replacement)
            try:
                with _trace_sql(db) as statements:
                    try:
                        real_remove(db, ownership=ownership)
                    finally:
                        assert statements == [] and not attempt.claimed
                        assert attempt.candidate is None and attempt.source_fence is minted
                        probes.append("same permit, different equal fence")
            finally:
                object.__setattr__(ownership, "_source_fence", minted)

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.repository, "remove_route_source_in_uow", remove)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert probes == ["same permit, different equal fence"]


def _replace_path(value, path, replacement):
    if not path:
        return replacement
    assert type(value) is tuple
    index, *rest = path
    return value[:index] + (_replace_path(value[index], rest, replacement),) + value[index + 1:]


@pytest.mark.parametrize("boundary", ["store", "claim"])
@pytest.mark.parametrize("bad_kind", ["object", "bytes-subclass", "tuple-subclass", "list", "sql-row", "bool-revision"])
async def test_owned_route_nested_nonprimitive_capture_rejects_outside_lock(
    database, route_clock, catalog, budget_evidence, monkeypatch, boundary, bad_kind
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        real_store, real_claim = _WorkerFacet._record_route_capture, _WorkerFacet.claim_route_removal
        validate = status_writes._route_capture_values
        comparisons, validation_locks, injected = [], [], []

        def explosive_eq(self, other):
            comparisons.append(case.owner.handoff.status._lock.locked())
            raise AssertionError("a foreign capture leaf must never be compared")

        class Foreign:
            __eq__ = explosive_eq

        class ForeignBytes(bytes):
            __eq__ = explosive_eq

        class ForeignTuple(tuple):
            __eq__ = explosive_eq

        def validate_outside_lock(value):
            locked = case.owner.handoff.status._lock.locked()
            validation_locks.append(locked)
            assert not locked
            return validate(value)

        def malformed(db, capture):
            assert type(capture) is tuple and capture[0] == "unsent"
            assert type(capture[6][7]) is tuple and type(capture[6][7][0]) is bytes
            path = (6, 7, 0)
            if bad_kind == "object":
                bad = Foreign()
            elif bad_kind == "bytes-subclass":
                bad = ForeignBytes(capture[6][7][0])
            elif bad_kind == "tuple-subclass":
                path, bad = (6, 7), ForeignTuple(capture[6][7])
            elif bad_kind == "list":
                bad = [capture[6][7][0]]
            elif bad_kind == "sql-row":
                bad = db.exec_driver_sql("SELECT 1").one()
            else:
                path, bad = (5, 5), True
            injected.append((boundary, bad_kind))
            return _replace_path(capture, path, bad)

        def store(facet, preparation, db, *, capture):
            if facet is not case.owner.status:
                return real_store(facet, preparation, db, capture=capture)
            attempt = _attempt_in_worker(case, db)
            assert attempt.capture_started and not attempt.capture_stored
            bad = malformed(db, capture)
            try:
                real_store(facet, preparation, db, capture=bad)
            finally:
                assert not attempt.capture_stored and attempt.capture is None
                assert not attempt.claimed and comparisons == []

        def claim(facet, ownership, db, *, observed_capture):
            if facet is not case.owner.status:
                return real_claim(facet, ownership, db, observed_capture=observed_capture)
            attempt = _attempt_in_worker(case, db)
            assert attempt.capture_stored and attempt.sealed and not attempt.claimed
            retained = attempt.capture
            bad = malformed(db, observed_capture)
            try:
                real_claim(facet, ownership, db, observed_capture=bad)
            finally:
                assert not attempt.claimed and attempt.capture is retained
                assert attempt.candidate is None and comparisons == []

        with monkeypatch.context() as patch:
            patch.setattr(status_writes, "_route_capture_values", validate_outside_lock)
            if boundary == "store":
                patch.setattr(_WorkerFacet, "_record_route_capture", store)
            else:
                patch.setattr(_WorkerFacet, "claim_route_removal", claim)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert injected == [(boundary, bad_kind)]
        assert validation_locks and not any(validation_locks) and comparisons == []


def _drift(db, case, kind):
    route = case.route
    household, route_id = route.household_id.bytes, route.route_authorization_id.bytes
    key = SqlSearchRouteAuthorizations._key(route.route_authorization_id)

    def write(sql, parameters):
        assert db.exec_driver_sql(sql, parameters).rowcount == 1

    if kind == "watermark":
        # Still a valid current proof; only complete retained-capture equality rejects it.
        write("UPDATE search_status_household SET last_sequence=last_sequence+1 WHERE household_id=?", (household,))
    elif kind == "revision":
        write("UPDATE search_status_current SET revision=revision+1 WHERE household_id=?", (household,))
        write("UPDATE search_status_route_index SET revision=revision+1 WHERE route_authorization_id=?", (route_id,))
    elif kind == "missing-source":
        write("DELETE FROM runtime_settings WHERE key=?", (key,))
    elif kind == "missing-index":
        write("DELETE FROM search_status_route_index WHERE route_authorization_id=?", (route_id,))
    elif kind == "source-bytes":
        write("UPDATE runtime_settings SET value_json=value_json||' ' WHERE key=?", (key,))
    elif kind == "extra-source":
        write(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
            "SELECT ?,value_json,version,updated_at FROM runtime_settings WHERE key=?",
            (SqlSearchRouteAuthorizations._key(uuid4()), key),
        )
    elif kind == "extra-index":
        # Negative extra legacy target; do not pretend it is authentic finance authority.
        write(
            "INSERT INTO search_status_route_index "
            "(route_authorization_id,household_id,turn_id,reservation_id,issued_at,receipt_id,"
            "ordering_kind,operation_id,admission_sequence,revision,phase,validation_entered) "
            "SELECT ?,household_id,turn_id,?,issued_at,NULL,'legacy_issue_time',NULL,NULL,0,NULL,NULL "
            "FROM search_status_route_index WHERE route_authorization_id=?",
            (uuid4().bytes, uuid4().bytes, route_id),
        )
    elif kind == "current-operation":
        changed = uuid4().bytes
        write("UPDATE search_status_current SET operation_id=? WHERE household_id=?", (changed, household))
        write("UPDATE search_status_household SET current_operation_id=? WHERE household_id=?", (changed, household))
        write("UPDATE search_status_route_index SET operation_id=? WHERE route_authorization_id=?", (changed, route_id))
    elif kind == "historical-index":
        write(
            "UPDATE search_status_route_index SET ordering_kind='legacy_issue_time',"
            "operation_id=NULL,admission_sequence=NULL,revision=0,phase=NULL,validation_entered=NULL "
            "WHERE route_authorization_id=?",
            (route_id,),
        )
    else:
        raise AssertionError(kind)


@pytest.mark.parametrize(
    "kind",
    ["watermark", "revision", "missing-source", "missing-index", "source-bytes",
     "extra-source", "extra-index", "current-operation", "historical-index"],
)
async def test_owned_route_reopens_whole_target_set_before_first_write(
    database, route_clock, catalog, budget_evidence, monkeypatch, kind
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        real_remove, real_claim = case.owner.repository.remove_route_source_in_uow, _WorkerFacet.claim_route_removal
        probes, compared = [], []

        def claim(facet, ownership, db, *, observed_capture):
            if facet is case.owner.status:
                attempt = _attempt_in_worker(case, db)
                assert not attempt.claimed and attempt.capture is not None
                compared.append((kind, observed_capture != attempt.capture))
            return real_claim(facet, ownership, db, observed_capture=observed_capture)

        def remove(db, *, ownership):
            attempt = _attempt_in_worker(case, db)
            assert attempt.capture_stored and attempt.sealed and attempt.ownership is ownership
            assert not attempt.claimed and attempt.candidate is None
            captured = attempt.capture
            pristine = _snapshot_in_uow(db)
            _drift(db, case, kind)
            drifted = _snapshot_in_uow(db)
            assert drifted != pristine
            with _trace_sql(db) as statements:
                try:
                    real_remove(db, ownership=ownership)
                finally:
                    assert statements and not _writes(statements)
                    assert not attempt.claimed and attempt.candidate is None
                    assert attempt.capture is captured
                    probes.append(kind)
            # Normal return is forbidden: the error must escape this callback
            # and force native original rollback of the injected SQL too.
            raise AssertionError("reobserved drift was accepted")

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.repository, "remove_route_source_in_uow", remove)
            patch.setattr(_WorkerFacet, "claim_route_removal", claim)
            _request_cleanup(case)
            await _finish_rejection(case, database, before, case.cursor, [])
        assert probes == [kind]
        if kind == "watermark":
            # This proof was valid enough to reach the genuine atomic deep comparison.
            assert compared == [("watermark", True)]
        else:
            assert not compared or compared == [(kind, True)]
```

## Exact selectors and evidence

- [ ] Root first runs the eight named functions below after authorizing test source creation; missing production methods should fail at `_entry_case`'s explicit mandatory-owned-method assertion, not be skipped or turned into fallback behavior.

```text
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_wrong_repository_bridge_rejects_before_capture_sql
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_wrong_or_copied_token_rejects_before_capture_sql
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_binding_rejects_a_different_genuine_original
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_worker_rejects_a_different_real_active_transaction
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_capture_store_and_claim_are_one_shot
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_equal_replacement_fence_is_not_the_minted_fence
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_nested_nonprimitive_capture_rejects_outside_lock
tests/integration/search/test_search_owned_route_capture_authority.py::test_owned_route_reopens_whole_target_set_before_first_write
```

The module contains eight named functions and 31 parametrized cases: 2 bridge, 2 token, 1 loop original, 1 active worker transaction, 3 one-shot, 1 fence, 12 malformed capture and 9 reobservation cases. The execution set is exactly these eight selectors, not a second hidden smoke set.

- [ ] Root runs the entire module with the project's existing test command/environment, alongside the released entry-fault cases. No standalone interpreter, replacement DB driver, fake outcome or test-task cleanup recovery is introduced.
- [ ] Every rejection requires actual native rollback/full release, unchanged acknowledged cursor, unchanged full persistent snapshot including outbox, no new commit signal, unchanged cause acknowledgement/scopes and no network calls.
- [ ] For `checked-empty-target`, compare to the genuine first removal's committed snapshot and cursor; the rejected second attempt adds no change. The first removal is not relabeled cleanup completion.

## Production alignment and no additional design change

The final source-to-capture defense already exists in the complete bridge plan: `_route_ownership_locked` verifies `ownership._source_fence is attempt.source_fence`, then `_route_sources_match(attempt.expected_sources, expected)` checks the exact captured proof-derived sources. `_route_worker_claim` validates the local reopened tuple outside the lock and compares it to `attempt.capture` inside the lock before setting `claimed`. These tests require no new production API or design beyond that plan.

This packet does not test SQL-trigger stage rollback, old-helper bypass, original delivery/ack/close faults or historical authorization. Historical/extra rows here are negative corrupt targets that the ordinary authority must reject; none is treated as an authenticated historical removal workflow.
