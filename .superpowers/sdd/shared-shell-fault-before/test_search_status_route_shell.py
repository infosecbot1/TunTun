"""Genuine scratch route integration, activated after exact root handoff.

Actual same-task owners, signed reservation sources and original transactions
provide bounded route evidence. Missing prerequisites and fixture corrections
are reported separately from behavioral RED. These cases do not commission
live consent, provider activation, public retry or complete lifecycle cleanup.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager

import pytest
from sqlalchemy.engine import Connection, Engine
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap.container import _SqlSearchRoutePersistence
from tuntun_core.services.search.operation_handoff import _OperationHandoff, _SearchOperationClosed
from tuntun_core.services.search.status_writes import _WorkerFacet

from tests.fixtures.search_status_owned import _cursor, _owner
from tests.integration.search.test_search_status_budget_shell import _worker_loop_action
from tests.integration.search.test_search_status_route_writes import (
    _adapter,
    _assert_bound,
    _close_originals_and_drain_cleanup,
    _no_preparation,
    _persist,
    _reserved_route,
    _seal,
    _snapshot,
    _sql,
    _writes,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _PrimaryFailure(RuntimeError):
    def add_note(self, note):
        raise AssertionError("route wrapper must bypass overridden note hooks")


class _SecondaryFailure(RuntimeError):
    pass


def _primary(kind):
    return (
        asyncio.CancelledError("delivery cancellation")
        if kind == "cancel"
        else _PrimaryFailure("primary")
    )


def _forbidden(*args, **kwargs):
    raise AssertionError("read continuation must not obtain write authority")


@asynccontextmanager
async def _case(database, route_clock, catalog, budget_evidence):
    # Async generators execute inline in the calling test task, never a fixture task.
    task = asyncio.current_task()
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        originals = []
        try:
            route = await _reserved_route(database, owner)
            permit = _seal(owner, route)
            adapter, originals = _adapter(database, owner)
            yield owner, route, permit, adapter, originals
        finally:
            assert asyncio.current_task() is task
            # All case patch contexts unwind BEFORE this same-task teardown.
            # Never acknowledge here: teardown must not create test success.
            try:
                for original in originals:
                    await original.aclose()
            finally:
                for original in owner.originals:
                    await original.aclose()


def _resolved(owner, permit, original, state):
    outcome = original.transaction_outcome
    assert outcome is not None and outcome.state == state and outcome.exit_complete
    # Lookup alone must already succeed; do not mask a missing wrapper ack.
    actual, acknowledgment = owner.handoff._status_route_attempt(owner.record)
    assert actual is permit and acknowledgment == state
    return outcome


@contextmanager
def _read_only(monkeypatch, owner):
    with _no_preparation(monkeypatch, owner) as patch:
        patch.setattr(_WorkerFacet, "claim", _forbidden)
        patch.setattr(_OperationHandoff, "status_bind_transaction", _forbidden)
        patch.setattr(_OperationHandoff, "status_acknowledge", _forbidden)
        patch.setattr(_OperationHandoff, "status_retry", _forbidden)
        patch.setattr(AsyncUnitOfWork, "commit", _forbidden)
        patch.setattr(_SqlSearchRoutePersistence, "persist_issued", _forbidden)
        patch.setattr(SqlSearchStatusRepository, "bind_route_in_uow", _forbidden)
        yield patch


async def _resume_read(database, owner, route, permit, adapter, originals, monkeypatch):
    before, prior, count = await _snapshot(database), _cursor(owner), len(originals)
    write_original, write_outcome = originals[0], originals[0].transaction_outcome
    with _read_only(monkeypatch, owner), _sql(database) as statements:
        result = await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
    assert canonical_bytes(result) == permit._route_input == canonical_bytes(route)
    assert len(originals) == count + 1 and originals[-1] is not write_original
    assert originals[-1].transaction_outcome.exit_complete
    assert _writes(statements) == []
    assert write_original.transaction_outcome == write_outcome
    _resolved(owner, permit, write_original, "committed")
    assert await _snapshot(database) == before and _cursor(owner) == prior
    await _assert_bound(database, owner, route, permit)


@pytest.mark.parametrize("stage", ("callback", "commit"))
async def test_actual_route_worker_cancellation_drains_before_ack(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
):
    """cancel actual owner while original worker is still in flight."""
    async with _case(database, route_clock, catalog, budget_evidence) as case:
        owner, route, permit, adapter, originals = case
        before, prior = await _snapshot(database), _cursor(owner)
        task = asyncio.current_task()
        assert task is not None
        bind, commit = SqlSearchStatusRepository.bind_route_in_uow, UnitOfWork.commit
        acknowledge = _OperationHandoff.status_acknowledge
        finished, acknowledgments = [], []

        def ack(handoff, record, token):
            assert finished == [stage]
            assert originals[0].transaction_outcome.exit_complete
            result = acknowledge(handoff, record, token)
            acknowledgments.append((token, result))
            return result

        with _worker_loop_action(lambda: task.cancel("route worker cancellation")) as pause:

            def bound(repository, tx, **kwargs):
                result = bind(repository, tx, **kwargs)
                if stage == "callback":
                    pause()
                    finished.append(stage)
                return result

            def committed(tx):
                commit(tx)
                if stage == "commit":
                    pause()
                    finished.append(stage)

            with monkeypatch.context() as patch:
                patch.setattr(SqlSearchStatusRepository, "bind_route_in_uow", bound)
                patch.setattr(UnitOfWork, "commit", committed)
                patch.setattr(_OperationHandoff, "status_acknowledge", ack)
                with pytest.raises(asyncio.CancelledError, match="route worker cancellation"):
                    await _persist(adapter, owner, route, permit)
        state = "committed" if stage == "commit" else "rolled_back"
        assert len(originals) == 1 and acknowledgments == [(permit, state)]
        _resolved(owner, permit, originals[0], state)
        assert not database.factory._transaction_lock.locked()
        if state == "rolled_back":
            assert await _snapshot(database) == before and _cursor(owner) == prior
        else:
            await _resume_read(database, owner, route, permit, adapter, originals, monkeypatch)


@pytest.mark.parametrize("stage", ("callback_result", "commit_delivery"))
@pytest.mark.parametrize("kind", ("failure", "cancel"))
async def test_route_result_delivery_loss_retains_real_original_outcome(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
    kind,
):
    """lost return is neither synthetic commit nor rollback evidence."""
    async with _case(database, route_clock, catalog, budget_evidence) as case:
        owner, route, permit, adapter, originals = case
        before, prior = await _snapshot(database), _cursor(owner)
        primary = _primary(kind)
        run, commit = AsyncUnitOfWork.run_sync, AsyncUnitOfWork.commit

        async def callback(original, operation):
            await run(original, operation)
            raise primary

        async def committed(original):
            await commit(original)
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(
                AsyncUnitOfWork,
                "run_sync" if stage == "callback_result" else "commit",
                callback if stage == "callback_result" else committed,
            )
            with pytest.raises(type(primary)) as caught:
                await _persist(adapter, owner, route, permit)
            assert caught.value is primary
        state = "rolled_back" if stage == "callback_result" else "committed"
        assert len(originals) == 1
        _resolved(owner, permit, originals[0], state)
        if state == "rolled_back":
            assert await _snapshot(database) == before and _cursor(owner) == prior
            with _no_preparation(monkeypatch, owner):
                result = await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
            assert canonical_bytes(result) == permit._route_input == canonical_bytes(route)
            assert len(originals) == 2 and originals[1] is not originals[0]
            _resolved(owner, permit, originals[1], "committed")
            await _assert_bound(database, owner, route, permit)
        else:
            await _resume_read(database, owner, route, permit, adapter, originals, monkeypatch)


@pytest.mark.parametrize("stage", ("callback_result", "commit_delivery"))
@pytest.mark.parametrize("kind", ("failure", "cancel"))
@pytest.mark.parametrize("secondary", ("exit", "ack", "recovery"))
async def test_route_primary_survives_exit_ack_or_native_recovery_failure(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
    kind,
    secondary,
):
    """native cleanup faults never replace the delivered primary."""
    async with _case(database, route_clock, catalog, budget_evidence) as case:
        owner, route, permit, adapter, originals = case
        before, prior = await _snapshot(database), _cursor(owner)
        primary = _primary(kind)
        run, commit = AsyncUnitOfWork.run_sync, AsyncUnitOfWork.commit
        exit_uow, close = AsyncUnitOfWork.__aexit__, AsyncUnitOfWork.aclose
        secondary_calls, recovery_calls = [], []
        owner_task = asyncio.current_task()

        async def callback(original, operation):
            await run(original, operation)
            raise primary

        async def committed(original):
            await commit(original)
            raise primary

        async def exit_failure(original, *args):
            await exit_uow(original, *args)
            secondary_calls.append("exit")
            raise _SecondaryFailure("private-secondary-route-detail")

        def ack_failure(*args):
            secondary_calls.append("ack")
            raise _SecondaryFailure("private-secondary-route-detail")

        def close_failure(connection):
            secondary_calls.append("close")
            raise _SecondaryFailure("private-secondary-route-detail")

        async def recovery(original):
            assert original is originals[0] and asyncio.current_task() is owner_task
            recovery_calls.append(original)
            return await close(original)

        with monkeypatch.context() as patch:
            patch.setattr(
                AsyncUnitOfWork,
                "run_sync" if stage == "callback_result" else "commit",
                callback if stage == "callback_result" else committed,
            )
            if secondary == "exit":
                patch.setattr(AsyncUnitOfWork, "__aexit__", exit_failure)
            elif secondary == "ack":
                patch.setattr(_OperationHandoff, "status_acknowledge", ack_failure)
            else:
                patch.setattr(Connection, "close", close_failure)
                patch.setattr(AsyncUnitOfWork, "aclose", recovery)
            with pytest.raises(type(primary)) as caught:
                await _persist(adapter, owner, route, permit)
            assert caught.value is primary and secondary_calls
            notes = getattr(primary, "__notes__", ())
            assert notes and all("private-secondary-route-detail" not in note for note in notes)
            original = originals[0]
            state = "committed" if stage == "commit_delivery" else "rolled_back"
            assert original.transaction_outcome.state == state
            if secondary == "recovery":
                assert recovery_calls and all(value is original for value in recovery_calls)
                assert not original.transaction_outcome.exit_complete
                assert database.factory._transaction_lock.locked()
                assert _cursor(owner) == prior
            if secondary in {"ack", "recovery"}:
                with pytest.raises(PermissionError):
                    owner.handoff._status_route_attempt(owner.record)
        # Explicit same-original recovery is part of this test, before fixture teardown.
        if secondary == "recovery":
            await original.aclose()
        if secondary in {"ack", "recovery"}:
            assert owner.handoff.status_acknowledge(owner.record, permit) == state
        _resolved(owner, permit, original, state)
        assert not database.factory._transaction_lock.locked()
        if state == "rolled_back":
            assert await _snapshot(database) == before and _cursor(owner) == prior
        else:
            await _resume_read(database, owner, route, permit, adapter, originals, monkeypatch)


@pytest.mark.parametrize("stage", ("entry", "bind"))
@pytest.mark.parametrize("kind", ("failure", "cancel"))
async def test_route_preclaim_failure_has_no_ack_claim_or_retry(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
    kind,
):
    """entered-but-unbound and never-entered originals confer no permit ack."""
    async with _case(database, route_clock, catalog, budget_evidence) as case:
        owner, route, permit, adapter, originals = case
        before, prior = await _snapshot(database), _cursor(owner)
        primary, exits, forbidden = _primary(kind), [], []
        exit_uow = AsyncUnitOfWork.__aexit__

        def fail(*args, **kwargs):
            raise primary

        def forbidden_call(*args, **kwargs):
            forbidden.append(True)
            raise AssertionError("unbound route original cannot claim or acknowledge")

        async def exit_observer(original, *args):
            exits.append(original)
            return await exit_uow(original, *args)

        with monkeypatch.context() as patch, _sql(database) as statements:
            patch.setattr(
                Engine if stage == "entry" else _OperationHandoff,
                "connect" if stage == "entry" else "status_bind_transaction",
                fail,
            )
            patch.setattr(_OperationHandoff, "status_acknowledge", forbidden_call)
            patch.setattr(_WorkerFacet, "claim", forbidden_call)
            patch.setattr(AsyncUnitOfWork, "__aexit__", exit_observer)
            with pytest.raises(type(primary)) as caught:
                await _persist(adapter, owner, route, permit)
            # Native shield may translate CancelledError raised in the entry worker.
            if not (stage == "entry" and kind == "cancel"):
                assert caught.value is primary
        assert forbidden == [] and _writes(statements) == [] and len(originals) == 1
        assert originals[0].transaction_outcome.exit_complete
        assert exits == ([originals[0]] if stage == "bind" else [])
        assert not database.factory._transaction_lock.locked()
        with pytest.raises(PermissionError):
            owner.handoff._status_route_attempt(owner.record)
        with pytest.raises(PermissionError):
            owner.handoff.status_retry(owner.record, permit)
        with pytest.raises(PermissionError):
            await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
        assert len(originals) == 1
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize("path", ("write", "committed_read"))
async def test_route_partial_entry_recovers_same_original_before_return(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
):
    """post-BEGIN failure + one-shot native close fault in BOTH wrappers."""
    async with _case(database, route_clock, catalog, budget_evidence) as case:
        owner, route, permit, adapter, originals = case
        if path == "committed_read":
            await _persist(adapter, owner, route, permit)
        before, prior, count = await _snapshot(database), _cursor(owner), len(originals)
        write_outcome = originals[0].transaction_outcome if count else None
        owner_task = asyncio.current_task()
        primary = _PrimaryFailure("post-BEGIN entry failure")
        enter, connection_close, close = (
            UnitOfWork.__enter__,
            Connection.close,
            AsyncUnitOfWork.aclose,
        )
        entered, attempts, recovered, forbidden = [], [], [], []

        def enter_failure(unit):
            enter(unit)
            assert unit.active and unit.connection is not None
            entered.append(unit)
            raise primary

        def close_once(connection):
            assert connection is entered[0].connection
            attempts.append(connection)
            if len(attempts) == 1:
                raise _SecondaryFailure("private-partial-entry-close")
            return connection_close(connection)

        async def recovery(original):
            assert original is originals[count] and asyncio.current_task() is owner_task
            assert original._sync is entered[0]
            assert not original.transaction_outcome.exit_complete
            assert database.factory._transaction_lock.locked()
            await close(original)
            assert original.transaction_outcome.exit_complete and original._sync is None
            recovered.append((original, asyncio.current_task()))

        def forbid(*args, **kwargs):
            forbidden.append(True)
            raise AssertionError("partial entry cannot exit, bind, claim, ack or execute callback")

        with monkeypatch.context() as patch, _sql(database) as statements:
            patch.setattr(UnitOfWork, "__enter__", enter_failure)
            patch.setattr(Connection, "close", close_once)
            patch.setattr(AsyncUnitOfWork, "aclose", recovery)
            for name in ("__aexit__", "run_sync", "commit"):
                patch.setattr(AsyncUnitOfWork, name, forbid)
            for name in ("status_bind_transaction", "status_acknowledge", "status_retry"):
                patch.setattr(_OperationHandoff, name, forbid)
            patch.setattr(_WorkerFacet, "claim", forbid)
            with pytest.raises(_PrimaryFailure) as caught:
                if path == "write":
                    await _persist(adapter, owner, route, permit)
                else:
                    await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
            assert caught.value is primary
            original = originals[count]
            # These assertions MUST precede teardown; finalizer recovery cannot pass them.
            assert recovered == [(original, owner_task)]
            assert len(originals) == count + 1 and len(entered) == 1 and len(attempts) == 2
            assert original._sync is None and original.transaction_outcome.exit_complete
            assert not database.factory._transaction_lock.locked()
            assert forbidden == [] and _writes(statements) == []
            assert getattr(primary, "__notes__", ())
            assert all("private-partial-entry-close" not in note for note in primary.__notes__)
        assert await _snapshot(database) == before and _cursor(owner) == prior
        if path == "write":
            # Do NOT acknowledge this never-bound original, even during inspection.
            with pytest.raises(PermissionError):
                owner.handoff._status_route_attempt(owner.record)
            with pytest.raises(PermissionError):
                owner.handoff.status_retry(owner.record, permit)
            with pytest.raises(PermissionError):
                await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
            assert len(originals) == 1
        else:
            assert originals[0].transaction_outcome == write_outcome
            _resolved(owner, permit, originals[0], "committed")
            await _resume_read(database, owner, route, permit, adapter, originals, monkeypatch)


@pytest.mark.parametrize(
    "outcome,pending_exit",
    (
        ("unknown", False),
        ("unknown", True),
        ("committed", True),
    ),
)
async def test_route_unknown_commit_and_incomplete_exit_remain_fenced(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    outcome,
    pending_exit,
):
    """driver commit ambiguity cannot become proof by reading SQL."""
    async with _case(database, route_clock, catalog, budget_evidence) as case:
        owner, route, permit, adapter, originals = case
        prior = _cursor(owner)
        commit, primary, close_calls = (
            Connection.commit,
            _PrimaryFailure("driver commit delivery"),
            [],
        )

        def ambiguous(connection):
            commit(connection)
            raise primary

        def fail_close(connection):
            close_calls.append(connection)
            raise _SecondaryFailure("private-incomplete-exit")

        with monkeypatch.context() as patch:
            if outcome == "unknown":
                patch.setattr(Connection, "commit", ambiguous)
            if pending_exit:
                patch.setattr(Connection, "close", fail_close)
            with pytest.raises(
                _PrimaryFailure if outcome == "unknown" else _SecondaryFailure
            ) as caught:
                await _persist(adapter, owner, route, permit)
            if outcome == "unknown":
                assert caught.value is primary
            original = originals[0]
            assert original.transaction_outcome.state == outcome
            assert original.transaction_outcome.exit_complete is not pending_exit
            assert database.factory._transaction_lock.locked() is pending_exit
            assert _cursor(owner) == prior
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
            with pytest.raises(PermissionError):
                owner.handoff.status_retry(owner.record, permit)
            with pytest.raises(PermissionError):
                await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
            assert len(originals) == 1
            if pending_exit:
                assert len(close_calls) >= 2  # Native exit AND real wrapper recovery attempted.
        await original.aclose()  # Same object/task, restored driver, no replacement UoW.
        assert (
            original.transaction_outcome.state == outcome
            and original.transaction_outcome.exit_complete
        )
        assert not database.factory._transaction_lock.locked()
        if outcome == "unknown":
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
            assert _cursor(owner) == prior
            with pytest.raises(PermissionError):
                owner.handoff.status_retry(owner.record, permit)
            with pytest.raises(PermissionError):
                await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
            assert len(originals) == 1
        else:
            assert owner.handoff.status_acknowledge(owner.record, permit) == "committed"
            _resolved(owner, permit, original, "committed")
            await _resume_read(database, owner, route, permit, adapter, originals, monkeypatch)


@pytest.mark.parametrize("ordering", ("before_claim", "after_claim"))
async def test_route_close_linearizes_at_genuine_worker_claim(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    ordering,
):
    """existing close owner drains; _NoResources never claims success."""
    async with _case(database, route_clock, catalog, budget_evidence) as case:
        owner, route, permit, adapter, originals = case
        before, prior = await _snapshot(database), _cursor(owner)
        claim, cleanup, claims = _WorkerFacet.claim, None, []

        def request_close():
            nonlocal cleanup
            cleanup = owner.handoff._request(owner.record, "error")

        try:
            with _worker_loop_action(request_close) as pause:

                def at_claim(facet, token, tx):
                    assert token is permit
                    if ordering == "before_claim":
                        pause()
                    claim(facet, token, tx)
                    claims.append(token)
                    if ordering == "after_claim":
                        pause()

                with monkeypatch.context() as patch, _sql(database) as statements:
                    patch.setattr(_WorkerFacet, "claim", at_claim)
                    if ordering == "before_claim":
                        with pytest.raises(PermissionError):
                            await _persist(adapter, owner, route, permit)
                    else:
                        await _persist(adapter, owner, route, permit)
            assert cleanup is not None and len(originals) == 1
            original = originals[0]
            state = "rolled_back" if ordering == "before_claim" else "committed"
            assert original.transaction_outcome.state == state
            assert original.transaction_outcome.exit_complete
            assert not database.factory._transaction_lock.locked()
            # Closed owner lookup rejects; inspect real already-delivered ack
            # before the cleanup finalizer can idempotently acknowledge again.
            assert owner.record.status is not None
            assert owner.record.status.acknowledged is permit
            assert owner.record.status.acknowledgment == state
            if ordering == "before_claim":
                assert claims == [] and _writes(statements) == []
                assert await _snapshot(database) == before and _cursor(owner) == prior
            else:
                assert claims == [permit]
                assert _cursor(owner)[1] == prior[1] + 1
                await _assert_bound(database, owner, route, permit)
            # A genuine close fence blocks all later body use, including committed reads.
            with _sql(database) as later:
                with pytest.raises(_SearchOperationClosed):
                    await _persist(adapter, owner, route, permit)
                with pytest.raises(_SearchOperationClosed):
                    owner.handoff.status_retry(owner.record, permit)
                with pytest.raises(_SearchOperationClosed):
                    await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
            assert _writes(later) == [] and len(originals) == 1
        finally:
            # Same actual test owner, restored hooks, exact originals. The shared
            # helper always signals producer quiescence and bounded-waits the
            # EXISTING cleanup.owner, whose genuine _NoResources error is required.
            # It never calls handoff.failed/_join_terminal or manufactures success.
            await _close_originals_and_drain_cleanup(owner, permit, originals, cleanup)


@pytest.mark.parametrize(
    "kind,exit_failure",
    (
        ("worker_failure", False),
        ("worker_failure", True),
        ("callback_failure", False),
        ("callback_failure", True),
        ("callback_cancel", False),
        ("callback_cancel", True),
        ("worker_cancel", False),
        ("worker_cancel", True),
        ("exit_only", True),
    ),
)
async def test_route_committed_read_fault_keeps_exact_write_acknowledgment(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    kind,
    exit_failure,
):
    """real read callback/cancellation/exit never replaces committed authority."""
    async with _case(database, route_clock, catalog, budget_evidence) as case:
        owner, route, permit, adapter, originals = case
        await _persist(adapter, owner, route, permit)
        before, prior = await _snapshot(database), _cursor(owner)
        write_original, write_outcome = originals[0], originals[0].transaction_outcome
        task = asyncio.current_task()
        assert task is not None
        run, close = AsyncUnitOfWork.run_sync, Connection.close
        verify = SqlSearchStatusRepository.verify_bound_route_in_uow
        primary = _primary("cancel" if kind == "callback_cancel" else "failure")
        secondary, closes, reads = _SecondaryFailure("private-read-exit"), [], []

        async def lose_read(original, callback):
            await run(original, callback)
            raise primary

        def close_once(connection):
            closes.append(connection)
            if len(closes) == 1:
                raise secondary
            return close(connection)

        with _worker_loop_action(lambda: task.cancel("route read worker cancellation")) as pause:

            def read(repository, tx, **kwargs):
                result = verify(repository, tx, **kwargs)
                reads.append(True)
                if kind == "worker_failure":
                    raise primary
                if kind == "worker_cancel":
                    pause()
                return result

            with _read_only(monkeypatch, owner) as patch, _sql(database) as statements:
                patch.setattr(SqlSearchStatusRepository, "verify_bound_route_in_uow", read)
                if kind.startswith("callback_"):
                    patch.setattr(AsyncUnitOfWork, "run_sync", lose_read)
                if exit_failure:
                    patch.setattr(Connection, "close", close_once)
                error_type = (
                    asyncio.CancelledError
                    if kind == "worker_cancel"
                    else type(secondary if kind == "exit_only" else primary)
                )
                with pytest.raises(error_type) as caught:
                    await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
                if kind != "worker_cancel":
                    assert caught.value is (secondary if kind == "exit_only" else primary)
                else:
                    assert str(caught.value) == "route read worker cancellation"
                if exit_failure and kind != "exit_only":
                    notes = getattr(caught.value, "__notes__", ())
                    assert notes and all("private-read-exit" not in note for note in notes)
                assert len(originals) == 2 and originals[1] is not write_original
                assert originals[1].transaction_outcome.exit_complete
                assert not database.factory._transaction_lock.locked()
                assert reads == [True] and _writes(statements) == []
                if exit_failure:
                    assert len(closes) == 2  # Same wrapper recovered before return.
        assert write_original.transaction_outcome == write_outcome
        _resolved(owner, permit, write_original, "committed")
        assert await _snapshot(database) == before and _cursor(owner) == prior
        await _resume_read(database, owner, route, permit, adapter, originals, monkeypatch)


@pytest.mark.parametrize("stage", ("worker_barrier", "postcondition"))
async def test_route_assertion_failure_restores_faults_and_drains_original(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
):
    """intentional assertions exercise finally, never successful cleanup proof."""
    failure, captured, finalizer_calls = AssertionError("intentional route assertion"), [], []
    close = AsyncUnitOfWork.aclose
    test_task = asyncio.current_task()

    async def observe_close(original):
        assert asyncio.current_task() is test_task
        result = await close(original)
        if any(original is value for value in captured):
            finalizer_calls.append(original)
        return result

    with monkeypatch.context() as observer:
        observer.setattr(AsyncUnitOfWork, "aclose", observe_close)
        with pytest.raises(AssertionError) as caught:
            async with _case(database, route_clock, catalog, budget_evidence) as case:
                owner, route, permit, adapter, originals = case
                bind = SqlSearchStatusRepository.bind_route_in_uow

                def fail_action():
                    raise failure

                def fail_close(connection):
                    raise _SecondaryFailure("assertion fixture keeps exit incomplete")

                try:
                    if stage == "worker_barrier":
                        with _worker_loop_action(fail_action) as pause:

                            def bound(repository, tx, **kwargs):
                                result = bind(repository, tx, **kwargs)
                                pause()
                                return result

                            with monkeypatch.context() as patch:
                                patch.setattr(SqlSearchStatusRepository, "bind_route_in_uow", bound)
                                await _persist(adapter, owner, route, permit)
                    else:
                        with monkeypatch.context() as patch:
                            patch.setattr(Connection, "close", fail_close)
                            with pytest.raises(_SecondaryFailure):
                                await _persist(adapter, owner, route, permit)
                            assert not originals[0].transaction_outcome.exit_complete
                            raise failure
                finally:
                    captured.extend(originals)  # Exact factory objects retained before case exits.
        assert caught.value is failure
    assert len(captured) == 1 and finalizer_calls == captured
    assert captured[0].transaction_outcome.exit_complete
    assert captured[0]._sync is None and not database.factory._transaction_lock.locked()
