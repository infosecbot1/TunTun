# Receipt completion fault and race implementation-plan fragment

2026-09-23. SOURCE-ONLY proposed test content. No test, Python, SQL or static
command was executed; no production/test file was edited. The adopted design
was read in full and its SHA-256 matched
`ecda7a5f0ca5590f30472cdfa78610451d41334919d072d983c5bfe1ae68f0e9`.
The root adjudication, planning inputs and complete
`search-status-receipt-completion-next-source-map.md` were also read.

**Unresolved production-proof dependency:** ID-only receipt/accounting proof
cannot meet exact signed-byte drift coverage through A completion and later B
admission. Root confirmed this independently against the existing authentic
HMAC-fault tests. The proposed drift cases below expose that design/source-proof
gap; this artifact does not claim implementation readiness, define a new durable
authentication design, or waive any case. No runtime action was performed by
this source-only author.

This fragment supplies families 3–7 and 9. Root's other fragments own normal
workflow completion, positive resource semantics, same-household B admission,
constructor migration and production changes. This fragment imports only
existing source helpers, never a helper proposed by another fragment. The two
new production methods have exactly the adopted signatures:
`_write_receipt_close(record, cleanup) -> Literal['committed', 'superseded']`
and `_write_receipt_completion(record, *, ownership) -> None`.

## Files and execution boundary

- Create `tests/integration/search/test_search_status_completion_shells.py`
  with the concatenated Python blocks below, in order.
- The class import `_CleanupCloseSuperseded` intentionally makes the initial
  RED expose that adopted private claim diagnostic is not yet implemented.
- Run only after root releases the sole execution owner. Proposed focused RED
  and GREEN command: the repository's existing approved pytest invocation with
  `tests/integration/search/test_search_status_completion_shells.py -q`.
  Expected RED: missing adopted methods/diagnostic or failed behavior assertions.
  Expected GREEN: every parameterized case passes without skip/xfail.
- Root's full affected-suite/static/manifest gates remain mandatory. These
  snippets are proposed content, not an execution or acceptance report.

## Shared real-owner helpers

`_owned_receipt_case` delegates to the existing real `answer_fixture`; it runs
actual admission, policy, reservation, route consumption, provider accounting
and validation. `_prepare` and `_record` produce the signed receipt through the
real store. Neither terminal candidates nor transaction outcomes are assigned.
The fixture installs the real lifecycle on both existing consumers. The
handoff's observing factory returns exactly `database.factory()` originals.

`_drive` is important: close-shell scenarios execute inside a forwarding method
on the actual `_clean` task. The scenario's recovery and acknowledgment are
therefore in that same original-owning task. Its outer caller only observes the
delivered result/error. Completion scenarios execute in the actual finishing
test task. No helper returns a fabricated successful close result.

```python
"""Genuine receipt completion/close shells, races, rollback and no-repair."""

from __future__ import annotations

import asyncio
import gc
import weakref
from contextlib import asynccontextmanager, contextmanager
from copy import copy
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.engine import Connection, Engine
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.search_status_repository import (
    SearchStatusSourceUnavailable,
    SearchStatusWriteConflict,
    SqlSearchStatusRepository,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.privacy.operation_lifetime import OperationLease
from tuntun_core.services.search.operation_handoff import (
    _OperationHandoff,
    _SearchOperationClosed,
)
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteTurnLifecycle,
)
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    _CleanupCloseSuperseded,
    _WorkerFacet,
)

from tests.fixtures.search_answer_path import _provider_context, answer_fixture
from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_openai_search_adapter import provider_response
from tests.integration.search.test_search_receipts import _owned_receipt_case
from tests.integration.search.test_search_status_answer_path import _ReceiptFactory
from tests.integration.search.test_search_status_budget_shell import _worker_loop_action
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_receipt_integrity import (
    _inject_one_persisted_fault,
)
from tests.integration.search.test_search_status_receipt_signing import (
    _draft,
    _prepare,
    _record,
)
from tests.integration.search.test_search_status_route_writes import _sql, _writes

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]

DECISIONS = ("answered_with_citations", "no_accepted_public_sources")
PATHS = ("close", "completion")


class Primary(RuntimeError):
    def add_note(self, note):
        raise AssertionError("must use opaque built-in notes")


class Secondary(RuntimeError):
    pass


def forbidden(*args, **kwargs):
    raise AssertionError("unexpected replay or authority invention")


def _sources(snapshot):
    # Exclude only the two projections these operations may change. Includes
    # exact signed settings, consume markers, finance, outbox and watermark.
    return tuple(
        item for item in snapshot
        if item[0] not in {"search_status_current", "search_status_route_index"}
    )


async def _rows(f):
    async with f.database.factory() as original:
        result = await original.run_sync(
            lambda db: (
                dict(db.exec_driver_sql(
                    "SELECT * FROM search_status_current WHERE household_id=?",
                    (f.admission.household_id.bytes,),
                ).mappings().one()),
                dict(db.exec_driver_sql(
                    "SELECT * FROM search_status_route_index "
                    "WHERE route_authorization_id=?",
                    (f.route.route_authorization_id.bytes,),
                ).mappings().one()),
            )
        )
        await original.rollback()
    return result


def _pending(f):
    assert not f.record.status.retired
    # Re-entering the same actual admitted binding is an explicit process-fence
    # check. The positive *different-turn same-household* B test is in root's
    # admission fragment; this helper does not claim that proof.
    with pytest.raises(PermissionError, match="search_operation_already_used"):
        f.handoff.begin(f.admission.turn_id)


def _quiesce(f):
    # Exactly the existing ordinary-receipt-close recipe: all actual producer
    # calls are awaited before the actual body is suspended/signalled.
    assert all(item.transaction_outcome.exit_complete for item in f.originals)
    assert f.record.lease is not None
    assert f.record.producer_quiescent is not None
    assert not f.record.producer_quiescent.done()
    f.record.lease.suspend_body()
    f.handoff.status._suspend(f.record.status)
    f.record.producer_quiescent.set_result(None)


@asynccontextmanager
async def _case(database, clock, catalog, evidence, decision, *, receipt=True):
    async with _owned_receipt_case(database, clock, catalog, evidence) as f:
        f.handoff._status_repository = f.repository
        f.lifecycle = SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=SearchRouteRevocationEffects(
                f.identity_container.search_route_revocation_outbox
            ),
            clock=clock.now,
        )
        f.workflow._route_lifecycle = f.handoff.routes = f.lifecycle
        f.draft = _draft(f.route, clock.now(), decision)
        f.receipt_permit, f.prepared = await _prepare(
            f, f.receipts, f.draft, f.sources, f.originals
        )
        if receipt:
            f.receipt = await _record(f.receipts, f, f.draft, f.receipt_permit)
            assert f.record.status.attempt is None
            assert _cursor(f)[1] == 6
            assert _cursor(f)[2] == (
                "answered" if decision == "answered_with_citations" else "rejected"
            )
        f.mutation_originals = []
        f.bound = []
        f.acks = []
        f.finishes = []

        def factory():
            original = database.factory()
            f.mutation_originals.append(original)
            return original

        f.handoff._uow_factory = factory
        yield f
        # Every scenario drains its own incomplete original in its actual owner.
        # An unknown outcome may remain fenced, but its native exit must finish.
        assert all(
            o._sync is None
            and (o.transaction_outcome is None or o.transaction_outcome.exit_complete)
            for o in f.mutation_originals
        )


@contextmanager
def _observe(f, monkeypatch):
    bind = _OperationHandoff.status_bind_transaction
    ack = _OperationHandoff.status_acknowledge
    finish = _OperationHandoff.finish

    def binding(handoff, record, permit, original):
        result = bind(handoff, record, permit, original)
        if handoff is f.handoff:
            f.bound.append((permit, original, asyncio.current_task()))
        return result

    def acknowledging(handoff, record, permit):
        if handoff is f.handoff:
            attempt = record.status.attempt
            assert attempt is not None and attempt.original is not None
            original = attempt.original
            outcome = original.transaction_outcome
            result = ack(handoff, record, permit)
            f.acks.append((permit, original, outcome, result, asyncio.current_task()))
            return result
        return ack(handoff, record, permit)

    def finishing(handoff, record, disposition):
        result = finish(handoff, record, disposition)
        if handoff is f.handoff:
            f.finishes.append((result, asyncio.current_task(), disposition))
        return result

    with monkeypatch.context() as patch:
        patch.setattr(_OperationHandoff, "status_bind_transaction", binding)
        patch.setattr(_OperationHandoff, "status_acknowledge", acknowledging)
        patch.setattr(_OperationHandoff, "finish", finishing)
        yield


async def _drive(f, path, monkeypatch, scenario):
    if path == "completion":
        permit = f.handoff.finish(f.record, "SUCCEEDED")
        assert type(permit) is SearchStatusMutationPermit
        assert permit._owner_kind == "finish"
        assert f.record.lease is None and f.record.cleanup is None
        assert f.record.status.finish_owner_ref() is asyncio.current_task()

        async def call():
            return await f.handoff._write_receipt_completion(
                f.record, ownership=permit
            )

        return await scenario(call, permit)

    native = _OperationHandoff._write_receipt_close

    async def forwarding(handoff, record, cleanup):
        assert handoff is f.handoff and record is f.record
        assert asyncio.current_task() in {cleanup.owner, cleanup.fallback_driver}

        async def call():
            return await native(handoff, record, cleanup)

        return await scenario(call, None)

    _quiesce(f)
    with monkeypatch.context() as patch:
        patch.setattr(_OperationHandoff, "_write_receipt_close", forwarding)
        return await f.workflow.close_turn(f.route.turn_id, "error")


async def _assert_terminal(f, revision):
    current, index = await _rows(f)
    assert current["revision"] == index["revision"] == revision
    assert current["cleanup_complete"] == 1
    assert "cleanup_complete" not in index
    assert current["context_session_id"] is None
    assert current["validation_entered"] == index["validation_entered"] == 1
    assert current["phase"] == index["phase"] == (
        "answered" if f.receipt.decision_code == DECISIONS[0] else "rejected"
    )
    assert current["receipt_id"] == index["receipt_id"] == f.receipt.receipt_id.bytes
    slot = f.record.status
    assert slot.retired and slot.attempt is None and slot.finish_owner_ref is None
    assert slot.finish_permit is None and slot.cursor is None and slot.start is None
    assert canonical_bytes(await f.receipts.load_for_turn(f.route.turn_id)) == canonical_bytes(
        f.receipt
    )
```

## Both native shells: forwarding failures, cancellation and recovery

The following helper parameterizes actual native operations; it never proxies
the original or replaces its `transaction_outcome`. All injected worker and
commit delivery errors occur after forwarding the real operation. The
connection-commit ambiguity forwards the driver commit then raises, which is
the existing native recipe for a real `unknown` outcome. Entry recovery does
not bind an attempt. `primary is caught.value` and opaque notes are asserted.

```python
SHELL_FAULTS = (
    "factory", "connect", "partial_entry", "worker_delivery", "worker_cancel",
    "commit_delivery", "commit_cancel", "exit_delivery", "ack_delivery", "unknown",
    "rollback_unknown",
    "incomplete_exit", "secondary_exit", "secondary_recovery", "secondary_ack",
)


@contextmanager
def _fault(f, monkeypatch, fault, primary):
    native_run = AsyncUnitOfWork.run_sync
    native_commit = AsyncUnitOfWork.commit
    native_exit = AsyncUnitOfWork.__aexit__
    native_enter = UnitOfWork.__enter__
    native_driver_commit = Connection.commit
    native_driver_rollback = Connection.rollback
    native_connection_close = Connection.close
    native_ack = _OperationHandoff.status_acknowledge
    state = SimpleNamespace(hits=[], entered=[], closes=0)

    def factory_failure():
        state.hits.append("factory")
        raise primary

    def connect_failure(*args, **kwargs):
        state.hits.append("connect")
        raise primary

    def partial_entry(unit):
        native_enter(unit)
        assert unit.active and unit.connection is not None
        state.entered.append(unit)
        raise primary

    def partial_close(connection):
        state.closes += 1
        if state.closes == 1:
            raise Secondary("PRIVATE ENTRY CLEANUP")
        return native_connection_close(connection)

    async def lost_worker(original, callback):
        result = await native_run(original, callback)
        if original in f.mutation_originals:
            state.hits.append("worker")
            raise primary
        return result

    async def lost_commit(original):
        result = await native_commit(original)
        if original in f.mutation_originals:
            state.hits.append("commit")
            raise primary
        return result

    async def lost_exit(original, *args):
        result = await native_exit(original, *args)
        if original in f.mutation_originals:
            state.hits.append("exit")
            if fault == "secondary_exit":
                raise Secondary("PRIVATE EXIT DETAIL")
            raise primary
        return result

    def unknown(connection):
        native_driver_commit(connection)
        state.hits.append("unknown")
        raise primary

    def unknown_rollback(connection):
        native_driver_rollback(connection)
        state.hits.append("unknown_rollback")
        raise Secondary("PRIVATE ROLLBACK DELIVERY")

    def lost_ack(handoff, record, permit):
        state.hits.append("ack_delivery")
        native_ack(handoff, record, permit)
        raise primary

    def incomplete(connection):
        state.hits.append("close")
        if fault == "secondary_recovery":
            raise Secondary("PRIVATE CLOSE DETAIL")
        raise primary

    def ack_failure(handoff, record, permit):
        assert handoff is f.handoff
        assert record.status.attempt.original.transaction_outcome.exit_complete
        state.hits.append("ack")
        raise Secondary("PRIVATE ACK DETAIL")

    with monkeypatch.context() as patch:
        if fault == "factory":
            patch.setattr(f.handoff, "_uow_factory", factory_failure)
        elif fault == "connect":
            patch.setattr(Engine, "connect", connect_failure)
        elif fault == "partial_entry":
            patch.setattr(UnitOfWork, "__enter__", partial_entry)
            patch.setattr(Connection, "close", partial_close)
        elif fault in {"worker_delivery", "worker_cancel"}:
            patch.setattr(AsyncUnitOfWork, "run_sync", lost_worker)
        elif fault in {"commit_delivery", "commit_cancel"}:
            patch.setattr(AsyncUnitOfWork, "commit", lost_commit)
        elif fault == "exit_delivery":
            patch.setattr(AsyncUnitOfWork, "__aexit__", lost_exit)
        elif fault == "unknown":
            patch.setattr(Connection, "commit", unknown)
        elif fault == "rollback_unknown":
            patch.setattr(AsyncUnitOfWork, "run_sync", lost_worker)
            patch.setattr(Connection, "rollback", unknown_rollback)
        elif fault == "ack_delivery":
            patch.setattr(_OperationHandoff, "status_acknowledge", lost_ack)
        elif fault == "incomplete_exit":
            patch.setattr(Connection, "close", incomplete)
        else:
            patch.setattr(AsyncUnitOfWork, "run_sync", lost_worker)
            if fault == "secondary_exit":
                patch.setattr(AsyncUnitOfWork, "__aexit__", lost_exit)
            elif fault == "secondary_recovery":
                patch.setattr(Connection, "close", incomplete)
            else:
                assert fault == "secondary_ack"
                patch.setattr(_OperationHandoff, "status_acknowledge", ack_failure)
        yield state


@pytest.mark.parametrize("decision", DECISIONS)
@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("fault", SHELL_FAULTS)
async def test_native_shell_fault_preserves_primary_outcome_and_owner(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision, path, fault,
):
    async with _case(database, route_clock, catalog, budget_evidence, decision) as f:
        before, cursor = await _snapshot(database), _cursor(f)
        primary = (
            asyncio.CancelledError("native delivery cancellation")
            if fault in {"worker_cancel", "commit_cancel"}
            else Primary("native original failure")
        )

        async def scenario(call, finish_permit):
            task = asyncio.current_task()
            with _fault(f, monkeypatch, fault, primary) as injected:
                with pytest.raises(type(primary)) as caught:
                    await call()
                assert caught.value is primary
                if fault.startswith("secondary_") or fault == "rollback_unknown":
                    assert primary.__notes__
                    assert all("PRIVATE" not in n for n in primary.__notes__)
                if fault == "ack_delivery":
                    assert injected.hits == ["ack_delivery"]
                if fault in {"factory", "connect", "partial_entry"}:
                    assert f.bound == [] and f.acks == []
                    assert _cursor(f) == cursor
                    assert f.record.status.attempt.original is None
                    if finish_permit is not None:
                        assert f.record.status.attempt.permit is finish_permit
                    if fault == "partial_entry":
                        assert len(injected.entered) == 1 and injected.closes == 2
                    if fault != "factory":
                        assert len(f.mutation_originals) == 1
                        assert f.mutation_originals[0]._sync is None
                    _pending(f)
                else:
                    assert len(f.mutation_originals) == len(f.bound) == 1
                    permit, original, owner = f.bound[0]
                    assert owner is task
                    state = original.transaction_outcome
                    expected = (
                        "unknown" if fault in {"unknown", "rollback_unknown"}
                        else "committed" if fault in {
                            "commit_delivery", "commit_cancel", "exit_delivery", "ack_delivery",
                            "incomplete_exit"
                        } else "rolled_back"
                    )
                    assert state.state == expected
                    assert state.exit_complete == (
                        fault not in {"incomplete_exit", "secondary_recovery"}
                    )
                    if fault in {"unknown", "rollback_unknown", "incomplete_exit", "secondary_recovery"}:
                        assert f.record.status.attempt.permit is permit
                        assert f.handoff.status_acknowledge(f.record, permit) == "unresolved"
                        with pytest.raises(PermissionError):
                            f.handoff.status_retry(f.record, permit)
                        assert _cursor(f) == cursor
                        _pending(f)
            # Faults restored BEFORE recovery; still this exact actual owner.
            if fault in {"incomplete_exit", "secondary_recovery", "secondary_ack"}:
                permit, original, owner = f.bound[0]
                assert asyncio.current_task() is owner
                await original.aclose()
                expected = "committed" if fault == "incomplete_exit" else "rolled_back"
                assert f.handoff.status_acknowledge(f.record, permit) == expected
            if fault not in {"factory", "connect", "partial_entry", "unknown", "rollback_unknown"}:
                permits = [entry for entry in f.acks if entry[3] != "unresolved"]
                assert len(permits) == 1
                _, original, outcome, acknowledgment, owner = permits[0]
                assert outcome.exit_complete and owner is task
                assert acknowledgment == outcome.state
            after = await _snapshot(database)
            assert _sources(after) == _sources(before)
            if fault in {
                "factory", "connect", "partial_entry", "worker_delivery", "worker_cancel",
                "secondary_exit", "secondary_recovery", "secondary_ack",
            }:
                assert after == before and _cursor(f) == cursor
                _pending(f)
            elif fault not in {"unknown", "rollback_unknown"} and path == "completion":
                await _assert_terminal(f, 7)
                count = len(f.mutation_originals)
                with pytest.raises(PermissionError):
                    await call()
                assert len(f.mutation_originals) == count
            # Deliver the same asserted primary through the real caller. A
            # caught expected shell failure never turns into close success.
            raise primary

        with _observe(f, monkeypatch), pytest.raises(type(primary)) as delivered:
            await _drive(f, path, monkeypatch, scenario)
        assert delivered.value is primary
        assert _sources(await _snapshot(database)) == _sources(before)
        if path == "completion":
            assert len(f.finishes) == 1
        else:
            assert not any(item[0] is not None for item in f.finishes)
```

## Both CAS failures, one-shot finishing and exact rollback retry

The SQL fault appends a false predicate to the real UPDATE; it does not provide
an artificial cursor or row count. The second-CAS case proves the first update
was rolled back. Retry is an explicit caller operation after real rollback and
ack. A direct second writer call before `status_retry` must reject.

```python
@pytest.mark.parametrize("decision", DECISIONS)
@pytest.mark.parametrize("table", ("search_status_current", "search_status_route_index"))
async def test_completion_cas_rollback_retries_exact_permit_in_same_finisher(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision, table,
):
    async with _case(database, route_clock, catalog, budget_evidence, decision) as f:
        before, cursor = await _snapshot(database), _cursor(f)
        execute, hits = Connection.exec_driver_sql, []

        def conflict(connection, statement, *args, **kwargs):
            if statement.startswith(f"UPDATE {table} SET"):
                hits.append(statement)
                statement += " AND 0=1"
            return execute(connection, statement, *args, **kwargs)

        async def scenario(call, permit):
            with monkeypatch.context() as patch:
                patch.setattr(Connection, "exec_driver_sql", conflict)
                with pytest.raises(SearchStatusWriteConflict):
                    await call()
            assert len(hits) == len(f.mutation_originals) == 1
            original = f.mutation_originals[0]
            assert original.transaction_outcome.state == "rolled_back"
            assert original.transaction_outcome.exit_complete
            assert f.record.status.acknowledged is permit
            assert f.record.status.acknowledgment == "rolled_back"
            assert _cursor(f) == cursor and await _snapshot(database) == before
            with pytest.raises(PermissionError):
                await call()
            assert len(f.mutation_originals) == 1
            with pytest.raises(PermissionError):
                await asyncio.create_task(call())
            with pytest.raises(PermissionError):
                f.handoff.status_retry(f.record, copy(permit))
            assert len(f.mutation_originals) == 1
            f.handoff.status_retry(f.record, permit)
            with monkeypatch.context() as patch:
                patch.setattr(_OperationHandoff, "finish", forbidden)
                await call()
            assert f.bound[0][0] is f.bound[1][0] is permit
            assert f.bound[0][1] is not f.bound[1][1]
            assert all(entry[2] is asyncio.current_task() for entry in f.bound)
            assert [entry[3] for entry in f.acks] == ["rolled_back", "committed"]

        with _observe(f, monkeypatch):
            await _drive(f, "completion", monkeypatch, scenario)
        assert len(f.finishes) == 1
        await _assert_terminal(f, 7)
        assert _sources(await _snapshot(database)) == _sources(before)


@pytest.mark.parametrize("table", ("search_status_current", "search_status_route_index"))
async def test_close_cas_failure_rolls_back_without_retrying_old_cleanup_token(
    database, route_clock, catalog, budget_evidence, monkeypatch, table,
):
    async with _case(database, route_clock, catalog, budget_evidence, DECISIONS[0]) as f:
        before = await _snapshot(database)
        execute, hits = Connection.exec_driver_sql, []

        def conflict(connection, statement, *args, **kwargs):
            if statement.startswith(f"UPDATE {table} SET"):
                hits.append(statement)
                statement += " AND 0=1"
            return execute(connection, statement, *args, **kwargs)

        async def scenario(call, permit):
            with monkeypatch.context() as patch:
                patch.setattr(Connection, "exec_driver_sql", conflict)
                with pytest.raises(SearchStatusWriteConflict) as caught:
                    await call()
            token, original, owner = f.bound[0]
            assert token._owner_kind == "cleanup" and owner is asyncio.current_task()
            assert original.transaction_outcome.state == "rolled_back"
            assert original.transaction_outcome.exit_complete
            with pytest.raises(PermissionError):
                f.handoff.status_retry(f.record, token)
            assert await _snapshot(database) == before and len(hits) == 1
            raise caught.value

        with _observe(f, monkeypatch), pytest.raises(SearchStatusWriteConflict):
            await _drive(f, "close", monkeypatch, scenario)
        _pending(f)
        assert not any(token is not None for token, _, _ in f.finishes)


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("stage", ("candidate", "commit"))
async def test_actual_owner_cancel_waits_for_real_worker_then_acknowledges(
    database, route_clock, catalog, budget_evidence, monkeypatch, path, stage,
):
    async with _case(database, route_clock, catalog, budget_evidence, DECISIONS[0]) as f:
        before = await _snapshot(database)

        async def scenario(call, permit):
            owner = asyncio.current_task()
            method = (
                "mark_cleanup_complete_in_uow" if path == "completion" else "transition_in_uow"
            )
            mutation, commit = getattr(SqlSearchStatusRepository, method), UnitOfWork.commit
            finished = []
            with _worker_loop_action(lambda: owner.cancel("actual completion cancellation")) as pause:
                def candidate(repository, tx, **kwargs):
                    result = mutation(repository, tx, **kwargs)
                    if stage == "candidate":
                        pause()
                        finished.append(stage)
                    return result

                def committed(tx):
                    result = commit(tx)
                    if stage == "commit":
                        pause()
                        finished.append(stage)
                    return result

                with monkeypatch.context() as patch:
                    patch.setattr(SqlSearchStatusRepository, method, candidate)
                    patch.setattr(UnitOfWork, "commit", committed)
                    with pytest.raises(asyncio.CancelledError, match="actual completion cancellation") as caught:
                        await call()
            assert finished == [stage]
            assert len(f.acks) == 1 and f.acks[0][2].exit_complete
            assert f.acks[0][3] == ("rolled_back" if stage == "candidate" else "committed")
            assert f.acks[0][4] is owner
            assert not database.factory._transaction_lock.locked()
            if stage == "candidate":
                assert await _snapshot(database) == before
                _pending(f)
            elif path == "completion":
                await _assert_terminal(f, 7)
            raise caught.value

        with _observe(f, monkeypatch), pytest.raises(asyncio.CancelledError):
            await _drive(f, path, monkeypatch, scenario)
```

## Actual receipt claim and cleanup-generation races

No `_ScriptedCleanup`, `_apply_candidate` or named pre-persistence “receipt”
stage is used. Claim timing comes from `_worker_loop_action`; scope timing comes
from forwarding the actual resource method. The first losing bound cleanup
claim is the only place the new private subtype is accepted.

```python
@pytest.mark.parametrize("decision", DECISIONS)
@pytest.mark.parametrize("boundary", ("before", "after"))
async def test_close_races_actual_receipt_claim_and_keeps_no_receipt_obligation_visible(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision, boundary,
):
    async with _case(database, route_clock, catalog, budget_evidence, decision, receipt=False) as f:
        claim = _WorkerFacet.claim
        received, cleanup, events = [], [], []
        native_ack = _OperationHandoff.status_acknowledge
        native_close = _OperationHandoff._write_receipt_close

        def request():
            cleanup.append(f.handoff._request(f.record, "stop"))

        def ack(handoff, record, permit):
            attempt = record.status.attempt
            if permit is f.receipt_permit:
                assert attempt.original.transaction_outcome.exit_complete
                events.append("receipt_exit")
            result = native_ack(handoff, record, permit)
            if permit is f.receipt_permit:
                events.append("receipt_ack")
            return result

        async def close(handoff, record, owner):
            assert events == ["receipt_exit", "receipt_ack"]
            events.append("close")
            return await native_close(handoff, record, owner)

        with _worker_loop_action(request) as pause:
            def racing(facet, permit, tx):
                if permit is f.receipt_permit and boundary == "before":
                    pause()
                result = claim(facet, permit, tx)
                if permit is f.receipt_permit:
                    received.append(permit)
                    if boundary == "after":
                        pause()
                return result

            with monkeypatch.context() as patch:
                patch.setattr(_WorkerFacet, "claim", racing)
                patch.setattr(_OperationHandoff, "status_acknowledge", ack)
                patch.setattr(_OperationHandoff, "_write_receipt_close", close)
                if boundary == "before":
                    with pytest.raises(PermissionError):
                        await _record(f.receipts, f, f.draft, f.receipt_permit)
                else:
                    f.receipt = await _record(f.receipts, f, f.draft, f.receipt_permit)
                assert f.record.closing and len(cleanup) == 1
                with pytest.raises(_SearchOperationClosed):
                    f.handoff.check(f.record)
                # Original worker and exit/ack are now over: this is actual
                # body quiescence, not a signal while a provider is running.
                _quiesce(f)
                if boundary == "before":
                    with pytest.raises(PermissionError):
                        await f.handoff._wait(f.record, cleanup[0])
                    assert await f.receipts.load_for_turn(f.route.turn_id) is None
                    assert received == [] and not f.record.status.retired
                    assert f.record.status.finish_permit is None
                    assert (await _rows(f))[0]["cleanup_complete"] == 0
                else:
                    await f.handoff._wait(f.record, cleanup[0])
                    assert received == [f.receipt_permit]
                    assert events == ["receipt_exit", "receipt_ack", "close"]
                    await _assert_terminal(f, 8)


@pytest.mark.parametrize("decision", DECISIONS)
@pytest.mark.parametrize("boundary", ("pre_bind", "before_claim", "after_claim", "after_scope"))
@pytest.mark.parametrize("new_cause", ("error", "cancel", "stop"))
async def test_actual_cause_generation_reselects_only_obsolete_close_and_applies_scopes_once(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision, boundary, new_cause,
):
    async with _case(database, route_clock, catalog, budget_evidence, decision) as f:
        before = await _snapshot(database)
        native_claim, native_enter = _WorkerFacet.claim, AsyncUnitOfWork.__aenter__
        native_close = _OperationHandoff._write_receipt_close
        native_citations = type(f.handoff.citations).close_turn
        fired, attempts, scopes, signals = [], [], [], []
        changed = new_cause != "error"

        def advance():
            if not fired:
                fired.append(True)
                f.handoff._request(f.record, new_cause)

        async def entered(original):
            result = await native_enter(original)
            if boundary == "pre_bind" and original in f.mutation_originals:
                advance()
            return result

        async def closed(handoff, record, cleanup):
            result = await native_close(handoff, record, cleanup)
            attempts.append(result)
            return result

        async def citations(manager, *, turn_id, reason):
            result = await native_citations(manager, turn_id=turn_id, reason=reason)
            scopes.append(reason)
            if boundary == "after_scope":
                advance()
            return result

        with _worker_loop_action(advance) as pause:
            def claiming(facet, permit, tx):
                target = permit._owner_kind == "cleanup" and not fired
                if target and boundary == "before_claim":
                    pause()
                try:
                    result = native_claim(facet, permit, tx)
                except _CleanupCloseSuperseded as error:
                    signals.append((permit, error))
                    raise
                if target and boundary == "after_claim":
                    pause()
                return result

            _quiesce(f)
            with _observe(f, monkeypatch), monkeypatch.context() as patch:
                patch.setattr(_WorkerFacet, "claim", claiming)
                patch.setattr(AsyncUnitOfWork, "__aenter__", entered)
                patch.setattr(_OperationHandoff, "_write_receipt_close", closed)
                patch.setattr(type(f.handoff.citations), "close_turn", citations)
                await f.workflow.close_turn(f.route.turn_id, "error")
        assert fired == [True]
        obsolete = changed and boundary in {"pre_bind", "before_claim"}
        close_commits = 1 + int(changed and not obsolete)
        assert attempts == (["superseded", "committed"] if obsolete else ["committed"] * close_commits)
        assert len(signals) == int(changed and boundary == "before_claim")
        assert scopes == (["error", "stop"] if new_cause == "stop" else ["error"])
        close_acks = [entry for entry in f.acks if entry[0]._owner_kind == "cleanup"]
        assert [entry[3] for entry in close_acks] == (
            (["rolled_back"] if changed and boundary == "before_claim" else [])
            + ["committed"] * close_commits
        )
        assert all(entry[2].exit_complete for entry in f.acks)
        if obsolete:
            assert f.mutation_originals[0].transaction_outcome.state == "rolled_back"
            assert f.mutation_originals[0].transaction_outcome.exit_complete
        assert len(f.finishes) == 1 and f.finishes[0][0] is not None
        await _assert_terminal(f, 7 + close_commits)
        assert _sources(await _snapshot(database)) == _sources(before)
```

## Generation changes cannot swallow independent failures

Test failures at pre-entry, post-entry, callback, rollback and acknowledgment
while an actual new cause arrives. Generic `PermissionError` must never be
interpreted as `_CleanupCloseSuperseded`. The subtype itself is observed only
from the original bridge claim in the preceding test, not fabricated here.

```python
@pytest.mark.parametrize("fault", ("factory", "entry", "callback", "rollback", "ack"))
async def test_new_cause_does_not_hide_an_independent_close_failure(
    database, route_clock, catalog, budget_evidence, monkeypatch, fault,
):
    async with _case(database, route_clock, catalog, budget_evidence, DECISIONS[0]) as f:
        primary = PermissionError("independent permission/storage failure")
        before = await _snapshot(database)
        native_factory = f.handoff._uow_factory
        enter = AsyncUnitOfWork.__aenter__
        claim = _WorkerFacet.claim
        rollback = AsyncUnitOfWork.rollback
        acknowledged = []

        def advance():
            f.handoff._request(f.record, "cancel")

        def failed_factory():
            advance()
            raise primary

        async def failed_entry(original):
            await enter(original)
            advance()
            raise primary

        async def failed_rollback(original):
            await rollback(original)
            raise primary

        def failed_ack(handoff, record, permit):
            acknowledged.append(permit)
            raise primary

        with _worker_loop_action(advance) as pause:
            def failed_claim(facet, permit, tx):
                if fault == "callback":
                    pause()
                    raise primary
                return claim(facet, permit, tx)

            async def scenario(call, permit):
                with monkeypatch.context() as patch:
                    if fault == "factory":
                        patch.setattr(f.handoff, "_uow_factory", failed_factory)
                    elif fault == "entry":
                        patch.setattr(AsyncUnitOfWork, "__aenter__", failed_entry)
                    elif fault == "callback":
                        patch.setattr(_WorkerFacet, "claim", failed_claim)
                    else:
                        async def superseding_entry(original):
                            result = await enter(original)
                            advance()
                            return result
                        patch.setattr(AsyncUnitOfWork, "__aenter__", superseding_entry)
                        if fault == "rollback":
                            patch.setattr(AsyncUnitOfWork, "rollback", failed_rollback)
                        else:
                            # Bound before-claim supersession requires actual
                            # rollback acknowledgment; use that branch for ack.
                            patch.setattr(AsyncUnitOfWork, "__aenter__", enter)
                            def superseding_claim(facet, token, tx):
                                pause()
                                return claim(facet, token, tx)
                            patch.setattr(_WorkerFacet, "claim", superseding_claim)
                            patch.setattr(_OperationHandoff, "status_acknowledge", failed_ack)
                    with pytest.raises(PermissionError) as caught:
                        await call()
                    assert caught.value is primary
                # Entry and ack faults may leave a real original unresolved;
                # settle/ack only inside this same cleanup task after restoration.
                for original in f.mutation_originals:
                    await original.aclose()
                attempt = f.record.status.attempt
                if attempt is not None and attempt.original is not None:
                    assert f.handoff.status_acknowledge(f.record, attempt.permit) == "rolled_back"
                assert await _snapshot(database) == before
                raise primary

            with _observe(f, monkeypatch), pytest.raises(PermissionError) as delivered:
                await _drive(f, "close", monkeypatch, scenario)
            assert delivered.value is primary
        assert f.handoff._uow_factory is native_factory
        assert not f.record.status.retired and f.record.status.finish_permit is None
        assert bool(acknowledged) == (fault == "ack")
```

## Actual resource, setup and finish failure

These failures use the real live graph and genuine terminal receipt. Resource
failure is injected after forwarding actual cleanup, then actual citation
cleanup is also allowed to run; finish failure forwards actual body release
before losing delivery. A second finish is never interpreted as success.
The workflow test checks its separate finish boundary by forbidding `failed`.

```python
@pytest.mark.parametrize("fault", ("resource", "resource_secondary", "setup", "finish"))
async def test_live_close_failure_mints_no_completion_or_success_proof(
    database, route_clock, catalog, budget_evidence, monkeypatch, fault,
):
    async with _case(database, route_clock, catalog, budget_evidence, DECISIONS[0]) as f:
        before = await _snapshot(database)
        primary, released = Primary("actual cleanup failure"), []
        routes = SearchRouteTurnLifecycle.close_turn
        citations = type(f.handoff.citations).close_turn
        finish_body = OperationLease.finish_body
        lease = f.record.lease

        async def failed_routes(lifecycle, **kwargs):
            await routes(lifecycle, **kwargs)
            raise primary

        async def failed_citations(manager, **kwargs):
            await citations(manager, **kwargs)
            raise Secondary("PRIVATE RESOURCE DETAIL")

        def failed_setup(coro, **kwargs):
            raise primary

        def failed_finish(body):
            result = finish_body(body)
            if body is lease:
                released.append(body)
                raise primary
            return result

        _quiesce(f)
        with _observe(f, monkeypatch), monkeypatch.context() as patch:
            patch.setattr(_OperationHandoff, "_write_receipt_completion", forbidden)
            if fault.startswith("resource"):
                patch.setattr(SearchRouteTurnLifecycle, "close_turn", failed_routes)
                if fault == "resource_secondary":
                    patch.setattr(type(f.handoff.citations), "close_turn", failed_citations)
            elif fault == "setup":
                patch.setattr(asyncio, "create_task", failed_setup)
            else:
                patch.setattr(OperationLease, "finish_body", failed_finish)
            with pytest.raises(Primary) as caught:
                await f.workflow.close_turn(f.route.turn_id, "error")
            assert caught.value is primary
        if fault == "resource_secondary":
            assert primary.__notes__ and all("PRIVATE" not in n for n in primary.__notes__)
        assert released == ([lease] if fault == "finish" else [])
        assert f.record.status.finish_permit is None and not f.record.status.retired
        assert not any(token is not None for token, _, _ in f.finishes)
        assert (await _rows(f))[0]["cleanup_complete"] == 0
        assert _sources(await _snapshot(database)) == _sources(before)
        _pending(f)


@pytest.mark.parametrize("branch", ("answer", "no_sources"))
@pytest.mark.parametrize("after_release", (False, True))
async def test_workflow_finish_error_does_not_reenter_body_failure_or_finish_twice(
    database, route_clock, catalog, budget_evidence, monkeypatch, branch, after_release,
):
    async def invoke(payload):
        return provider_response()

    async with answer_fixture(
        database, route_clock, catalog, budget_evidence,
        invoke=invoke, orchestrators=lambda f: _ReceiptFactory(f, branch),
    ) as f:
        plan = await f.workflow.decide(f.admission.turn_id, _provider_context())
        record = f.workflow._handoff.current
        lease, native = record.lease, OperationLease.finish_body
        primary, calls = Primary("finish delivery"), []

        def broken(body):
            if body is not lease:
                return native(body)
            calls.append(body)
            if after_release:
                native(body)
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(OperationLease, "finish_body", broken)
            patch.setattr(_OperationHandoff, "failed", forbidden)
            patch.setattr(_OperationHandoff, "_write_receipt_completion", forbidden)
            with pytest.raises(Primary) as caught:
                await f.workflow.answer(f.admission.turn_id, plan)
            assert caught.value is primary
        assert calls == [lease] and not record.status.retired
        assert record.status.finish_permit is None
        assert await f.receipts.load_for_turn(f.admission.turn_id) is not None
        # Resource-only fixture teardown may call native finish_body after the
        # patch; it cannot create a finish permit or write SQL.
```

## Exact owner, copied permit, dead witness and corrupted sources

The corruption helper changes only persisted adversarial inputs AFTER authentic
receipt commit. It never establishes a positive terminal state. Additional
current/index/clock faults below are likewise negative-only. Audit-backed
terminalization remains unavailable: its schema constraint is retained and
tests do not disable it to seed an invented accepted audit state.

```python
@pytest.mark.parametrize(
    "fault", ("copy", "wrong_task", "stale_key", "stale_revision", "unsupported_audit")
)
async def test_completion_rejects_wrong_authority_without_current_adoption(
    database, route_clock, catalog, budget_evidence, monkeypatch, fault,
):
    async with _case(database, route_clock, catalog, budget_evidence, DECISIONS[0]) as f:
        before = await _snapshot(database)
        permit = f.handoff.finish(f.record, "SUCCEEDED")
        assert permit is not None
        rejected = copy(permit) if fault != "wrong_task" else permit
        if fault == "stale_key":
            from dataclasses import replace
            object.__setattr__(rejected, "_key", replace(permit._key, operation_id=uuid4()))
        elif fault == "stale_revision":
            object.__setattr__(rejected, "_expected_revision", permit._expected_revision - 1)
        elif fault == "unsupported_audit":
            from dataclasses import replace
            object.__setattr__(
                rejected, "_sources",
                replace(permit._sources, decision_audit_receipt_id=uuid4()),
            )

        async def call():
            await f.handoff._write_receipt_completion(f.record, ownership=rejected)

        with pytest.raises(PermissionError):
            if fault == "wrong_task":
                await asyncio.create_task(call())
            else:
                await call()
        assert f.mutation_originals == [] and await _snapshot(database) == before
        assert f.record.status.attempt.permit is permit
        await f.handoff._write_receipt_completion(f.record, ownership=permit)
        await _assert_terminal(f, 7)


async def test_dead_actual_finisher_cannot_transfer_completion_to_closer(
    database, route_clock, catalog, budget_evidence,
):
    saved = {}

    async def owner():
        async with _case(database, route_clock, catalog, budget_evidence, DECISIONS[0]) as f:
            permit = f.handoff.finish(f.record, "SUCCEEDED")
            assert permit is not None
            saved.update(f=f, permit=permit, before=await _snapshot(database))

    task = asyncio.create_task(owner())
    await task
    witness = weakref.ref(task)
    del task
    await asyncio.sleep(0)
    gc.collect()
    assert witness() is None
    f, permit = saved["f"], saved["permit"]
    assert f.record.status.finish_owner_ref() is None
    for action in (
        lambda: f.handoff.status_retry(f.record, permit),
        lambda: f.handoff.status_acknowledge(f.record, permit),
    ):
        with pytest.raises(PermissionError):
            action()
    with pytest.raises(PermissionError):
        await f.handoff._write_receipt_completion(f.record, ownership=permit)
    assert f.mutation_originals == []
    _pending(f)
    assert await _snapshot(database) == saved["before"]


CORRUPTIONS = (
    "missing_receipt", "source_set_hmac", "result_hmac", "missing_route_index",
    "changed_current_revision", "missing_route_source", "index_revision",
    "wrong_receipt", "already_complete", "nonterminal", "unsupported_terminal",
    "backwards_time",
)


async def _corrupt(f, fault):
    if fault in {
        "missing_receipt", "source_set_hmac", "result_hmac", "missing_route_index",
        "changed_current_revision", "missing_route_source",
    }:
        await _inject_one_persisted_fault(
            f.database, f, f.receipt_permit, f.prepared, fault
        )
        return
    if fault == "backwards_time":
        captured = f.clock.now() - timedelta(seconds=1)
        # FakeClock.advance rejects negative delays. Inject the repository's
        # trusted-clock input; never mutate a persisted transition timestamp.
        f.repository._clock = SimpleNamespace(now=lambda: captured)
        return

    def corrupt(tx):
        params = (f.admission.household_id.bytes,)
        if fault == "index_revision":
            sql = "UPDATE search_status_route_index SET revision=revision+1 WHERE household_id=?"
        elif fault == "wrong_receipt":
            sql = "UPDATE search_status_current SET receipt_id=? WHERE household_id=?"
            params = (uuid4().bytes, *params)
        elif fault == "already_complete":
            sql = "UPDATE search_status_current SET cleanup_complete=1 WHERE household_id=?"
        elif fault == "nonterminal":
            sql = (
                "UPDATE search_status_current SET phase='validating',receipt_id=NULL,"
                "context_session_id=? WHERE household_id=?"
            )
            params = (f.admission.context_session_id.bytes, *params)
        else:
            assert fault == "unsupported_terminal"
            sql = "UPDATE search_status_current SET phase='failed',receipt_id=NULL WHERE household_id=?"
        assert tx.exec_driver_sql(sql, params).rowcount == 1

    async with f.database.factory() as original:
        await original.run_sync(corrupt)
        await original.commit()


@pytest.mark.parametrize("decision", DECISIONS)
@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("fault", CORRUPTIONS)
async def test_completion_and_close_reopen_exact_sources_and_never_repair(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision, path, fault,
):
    async with _case(database, route_clock, catalog, budget_evidence, decision) as f:
        cursor = _cursor(f)
        await _corrupt(f, fault)
        after_fault = await _snapshot(database)

        async def scenario(call, permit):
            with _sql(database) as statements, pytest.raises(
                (SearchStatusSourceUnavailable, SearchStatusWriteConflict, PermissionError)
            ) as caught:
                await call()
            # Enumerated rejection types only; no success after a catch.
            assert _writes(statements) == []
            assert len(f.mutation_originals) == 1
            original = f.mutation_originals[0]
            assert original.transaction_outcome.state == "rolled_back"
            assert original.transaction_outcome.exit_complete
            assert _cursor(f) == cursor and await _snapshot(database) == after_fault
            _pending(f)
            raise caught.value

        with _observe(f, monkeypatch), pytest.raises(
            (SearchStatusSourceUnavailable, SearchStatusWriteConflict, PermissionError)
        ):
            await _drive(f, path, monkeypatch, scenario)
        assert await _snapshot(database) == after_fault
        assert not f.record.status.retired


@pytest.mark.parametrize("path", PATHS)
async def test_duplicate_repository_callback_rolls_back_first_candidate(
    database, route_clock, catalog, budget_evidence, monkeypatch, path,
):
    async with _case(database, route_clock, catalog, budget_evidence, DECISIONS[0]) as f:
        before = await _snapshot(database)
        method = "mark_cleanup_complete_in_uow" if path == "completion" else "transition_in_uow"
        original = getattr(SqlSearchStatusRepository, method)
        calls = []

        def duplicate(repository, tx, **kwargs):
            result = original(repository, tx, **kwargs)
            calls.append(result)
            # Exact same claimed token + native original; second claim rejects.
            return original(repository, tx, **kwargs)

        async def scenario(call, permit):
            with monkeypatch.context() as patch:
                patch.setattr(SqlSearchStatusRepository, method, duplicate)
                with pytest.raises(PermissionError) as caught:
                    await call()
            assert calls == [7]
            assert len(f.mutation_originals) == 1
            outcome = f.mutation_originals[0].transaction_outcome
            assert outcome.state == "rolled_back" and outcome.exit_complete
            assert await _snapshot(database) == before
            raise caught.value

        with _observe(f, monkeypatch), pytest.raises(PermissionError):
            await _drive(f, path, monkeypatch, scenario)
        _pending(f)
```

## Source-only self-review and integration constraints

Coverage mapping: family 3 uses actual receipt claim races and post-close body
check; family 4 covers pre-bind/bound pre-claim/post-claim/post-scope generations,
narrow-to-narrow, narrow-to-wide and duplicate requests; family 5 covers real
resource/setup/finish failures and workflow finish separation; family 6 covers
both real CAS failures, same-finisher exact-permit retry and wrong/copied/dead
authority; family 7 covers native entry/worker/commit/unknown/exit/recovery/ack
and actual worker-triggered cancellation; family 9 covers exact persisted source
and revision corruption, unsupported/nonterminal forms, time and duplicate
callbacks without repair.

Three integration points require root attention, not silent omission:

1. **Receipt HMAC verification:** existing
   `_inject_one_persisted_fault` proves `source_set_hmac` and `result_hmac`
   corruption passes the general persisted receipt/accounting verifier; the
   actual store rejects it using sealed private preparation. The adopted
   exact-receipt requirement must be implemented with authentic signed input
   evidence available to both writers. These two tests must stay RED if the
   repository only reuses the shape/accounting verifier. Do not delete them or
   classify canonical parse success as exact signature proof.
2. **No unsupported audit seeding:** installed 0023 has
   `decision_audit_receipt_id IS NULL`. The unsupported-terminal negative is an
   adversarial persisted `failed` form, not a fabricated audit-backed positive.
   The wrong-authority matrix additionally calls the writer with a copied permit
   containing `decision_audit_receipt_id=uuid4()` and asserts exact-token rejection
   before mutation; preserving the database constraint is part of this boundary.
3. **B admission and public observer:** `_pending` checks the process slot but
   deliberately does not substitute same-binding rejection for the separately
   assigned genuine B test. Root must join this fragment with its same-household
   B-before-exit/ack tests and read-only observer assertions. Incomplete and
   unknown states above must be the inputs to those tests, not SQL-bit-only
   fixtures. The original answer-shell post-receipt delivery test must be
   migrated from `_drain_close` expecting failure to actual lifecycle completion;
   retain its `_SearchOperationClosed` assertion and finance equality.

The first implementation owner should inspect runtime failures against the
native signatures rather than weaken these checks. In particular, no generic
permission error may be swallowed as supersession, no acknowledged completion
may replay a CAS, and no original may be recovered from the outer test task.
