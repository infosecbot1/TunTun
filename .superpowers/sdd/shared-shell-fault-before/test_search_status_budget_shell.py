"""Genuine-original budget shell fault and cancellation regressions.

Owner bodies start inside the test task. Financial setup is imported from the
real budget writer fixture. Exact runtime evidence is recorded in the writer report.
"""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from threading import Event

import pytest
from sqlalchemy.engine import Connection, Engine
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.search.operation_handoff import _OperationHandoff, _SearchOperationClosed
from tuntun_core.services.search.status_writes import _WorkerFacet

from tests.integration.search.test_search_status_bridge_transactions import WAIT_SECONDS
from tests.integration.search.test_search_status_budget_writes import (
    _assert_bound,
    _cursor,
    _owner,
    _prepare,
    _ready,
    _request,
    _reserve,
    _snapshot,
    _source_inserts,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio

# Explicit fixture re-exports; no owner is begun by the async database fixture.
__all__ = ["database", "route_clock"]


class _PrimaryFailure(RuntimeError):
    def add_note(self, note):
        raise AssertionError("budget primary note hook must not run")


class _SecondaryFailure(RuntimeError):
    pass


def _primary(kind):
    return (
        asyncio.CancelledError("owner cancellation")
        if kind == "cancel"
        else _PrimaryFailure("primary")
    )


def _forbid_write(*args, **kwargs):
    raise AssertionError("committed continuation must not obtain write authority")


@contextmanager
def _worker_loop_action(action):
    """Worker waits for a deterministic loop-side action, with the existing bound.

    No helper task owns the operation. On an assertion failure the thread barrier
    is still released and pending loop handles are cancelled before scope exit.
    """
    loop = asyncio.get_running_loop()
    released = Event()
    handles = []
    failures = []

    def on_loop():
        try:
            action()
        except BaseException as error:
            failures.append(error)
        finally:
            released.set()

    def pause():
        handles.append(loop.call_soon_threadsafe(on_loop))
        assert released.wait(WAIT_SECONDS), "worker loop action did not release"
        if failures:
            raise failures[0]

    try:
        yield pause
    finally:
        released.set()
        for handle in handles:
            handle.cancel()


async def _close_originals(owner):
    # Called only by the actual original test task, after fault restoration.
    for original in owner.originals:
        await original.aclose()


def _resolved(owner, permit, state):
    original = owner.originals[0]
    outcome = original.transaction_outcome
    assert outcome is not None and outcome.state == state and outcome.exit_complete
    assert owner.handoff.status_acknowledge(owner.record, permit) == state
    assert owner.handoff._status_reservation_attempt(owner.record) == (permit, state)
    return original


async def _resume_readonly(database, owner, request, permit, reservation_id, monkeypatch):
    before, prior = await _snapshot(database), _cursor(owner)
    write_original = owner.originals[0]
    write_outcome = write_original.transaction_outcome
    with monkeypatch.context() as patch, _source_inserts(database) as inserts:
        patch.setattr(BudgetGuard, "_reserve_prepared_in_uow", _forbid_write)
        patch.setattr(_WorkerFacet, "claim", _forbid_write)
        patch.setattr(_OperationHandoff, "status_bind_transaction", _forbid_write)
        patch.setattr(_OperationHandoff, "status_acknowledge", _forbid_write)
        patch.setattr(_OperationHandoff, "status_retry", _forbid_write)
        patch.setattr(AsyncUnitOfWork, "commit", _forbid_write)
        result = await owner.service._resume_reservation(handoff=owner.handoff, record=owner.record)
    assert inserts == []
    assert result.reservation_id == reservation_id
    assert write_original.transaction_outcome == write_outcome
    assert owner.handoff._status_reservation_attempt(owner.record) == (permit, "committed")
    assert await _snapshot(database) == before and _cursor(owner) == prior
    await _assert_bound(database, owner, request, result)
    return result


@pytest.mark.parametrize("stage", ("source", "commit"))
async def test_actual_owner_cancellation_waits_for_original_worker_and_acknowledges(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
):
    """cancel while genuine financial callback/commit is in flight."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        before, prior = await _snapshot(database), _cursor(owner)
        task = asyncio.current_task()
        assert task is not None
        kernel, commit = BudgetGuard._reserve_prepared_in_uow, UnitOfWork.commit
        acknowledgments = []
        acknowledge = _OperationHandoff.status_acknowledge

        def observe_ack(handoff, record, token):
            result = acknowledge(handoff, record, token)
            acknowledgments.append((token, result, _cursor(owner)))
            return result

        try:
            with _worker_loop_action(lambda: task.cancel("original worker cancellation")) as pause:

                def source(guard, tx, *, prepared):
                    result = kernel(guard, tx, prepared=prepared)
                    if stage == "source":
                        pause()
                    return result

                def committed(tx):
                    commit(tx)
                    if stage == "commit":
                        pause()

                with monkeypatch.context() as patch, _source_inserts(database) as inserts:
                    patch.setattr(BudgetGuard, "_reserve_prepared_in_uow", source)
                    patch.setattr(UnitOfWork, "commit", committed)
                    patch.setattr(_OperationHandoff, "status_acknowledge", observe_ack)
                    with pytest.raises(
                        asyncio.CancelledError, match="original worker cancellation"
                    ):
                        await _reserve(owner, prepared, permit)
                assert len(inserts) == 1
            state = "committed" if stage == "commit" else "rolled_back"
            assert len(acknowledgments) == 1
            assert acknowledgments[0][:2] == (permit, state)
            _resolved(owner, permit, state)
            if stage == "source":
                assert await _snapshot(database) == before and _cursor(owner) == prior
            else:
                assert _cursor(owner)[1] == prior[1] + 1
                await _resume_readonly(
                    database, owner, request, permit, reservation_id, monkeypatch
                )
                assert _cursor(owner) == acknowledgments[0][2]
        finally:
            await _close_originals(owner)


@pytest.mark.parametrize("stage", ("callback_result", "commit_delivery"))
@pytest.mark.parametrize("kind", ("failure", "cancel"))
async def test_original_result_delivery_loss_keeps_genuine_outcome(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
    kind,
):
    """lose callback/commit return after the real method completed."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        before, prior = await _snapshot(database), _cursor(owner)
        primary = _primary(kind)
        run, commit = AsyncUnitOfWork.run_sync, AsyncUnitOfWork.commit

        async def lose_callback(original, callback):
            await run(original, callback)
            raise primary

        async def lose_commit(original):
            await commit(original)
            raise primary

        try:
            with monkeypatch.context() as patch, _source_inserts(database) as inserts:
                if stage == "callback_result":
                    patch.setattr(AsyncUnitOfWork, "run_sync", lose_callback)
                else:
                    patch.setattr(AsyncUnitOfWork, "commit", lose_commit)
                with pytest.raises(type(primary)) as caught:
                    await _reserve(owner, prepared, permit)
                assert caught.value is primary
            assert len(inserts) == 1
            state = "committed" if stage == "commit_delivery" else "rolled_back"
            _resolved(owner, permit, state)
            if state == "rolled_back":
                assert await _snapshot(database) == before and _cursor(owner) == prior
                result = await owner.service._resume_reservation(
                    handoff=owner.handoff, record=owner.record
                )
                assert result.reservation_id == reservation_id
                await _assert_bound(database, owner, request, result)
            else:
                await _resume_readonly(
                    database, owner, request, permit, reservation_id, monkeypatch
                )
        finally:
            await _close_originals(owner)


@pytest.mark.parametrize("stage", ("source", "commit_delivery"))
@pytest.mark.parametrize("kind", ("failure", "cancel"))
@pytest.mark.parametrize("secondary", ("exit", "ack"))
async def test_secondary_failure_never_replaces_primary_or_invents_outcome(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
    kind,
    secondary,
):
    """real source/commit followed by primary plus exit/ack fault."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        before, prior = await _snapshot(database), _cursor(owner)
        primary = _primary(kind)
        kernel, commit = BudgetGuard._reserve_prepared_in_uow, AsyncUnitOfWork.commit
        exit_original = AsyncUnitOfWork.__aexit__
        secondary_calls = []

        def fail_source(guard, tx, *, prepared):
            kernel(guard, tx, prepared=prepared)
            raise primary

        async def fail_commit(original):
            await commit(original)
            raise primary

        async def fail_exit(original, exc_type, exc, traceback):
            await exit_original(original, exc_type, exc, traceback)
            secondary_calls.append("exit")
            raise _SecondaryFailure("private-secondary-detail")

        def fail_ack(handoff, record, token):
            secondary_calls.append("ack")
            raise _SecondaryFailure("private-secondary-detail")

        try:
            with monkeypatch.context() as patch, _source_inserts(database) as inserts:
                if stage == "source":
                    patch.setattr(BudgetGuard, "_reserve_prepared_in_uow", fail_source)
                else:
                    patch.setattr(AsyncUnitOfWork, "commit", fail_commit)
                if secondary == "exit":
                    patch.setattr(AsyncUnitOfWork, "__aexit__", fail_exit)
                else:
                    patch.setattr(_OperationHandoff, "status_acknowledge", fail_ack)
                with pytest.raises(type(primary)) as caught:
                    await _reserve(owner, prepared, permit)
                # asyncio may translate a worker-task CancelledError at shield;
                # its delivered primary, not cross-thread exception identity,
                # must survive the shell's secondary failure.
                if stage != "source" or kind != "cancel":
                    assert caught.value is primary
                primary = caught.value
            assert len(inserts) == 1 and secondary_calls
            assert "private-secondary-detail" not in " ".join(getattr(primary, "__notes__", ()))
            assert getattr(primary, "__notes__", ())
            state = "committed" if stage == "commit_delivery" else "rolled_back"
            _resolved(owner, permit, state)
            if state == "rolled_back":
                assert await _snapshot(database) == before and _cursor(owner) == prior
            else:
                await _resume_readonly(
                    database, owner, request, permit, reservation_id, monkeypatch
                )
        finally:
            await _close_originals(owner)


@pytest.mark.parametrize("path", ("write", "committed_read"))
async def test_partial_entry_recovers_same_original_before_propagating(
    database, route_clock, catalog, budget_evidence, monkeypatch, path
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        if path == "committed_read":
            result = await _reserve(owner, prepared, permit)
            await _assert_bound(database, owner, request, result)
        before, prior = await _snapshot(database), _cursor(owner)
        original_count, owner_task = len(owner.originals), asyncio.current_task()
        write_outcome = owner.originals[0].transaction_outcome if path == "committed_read" else None
        primary = _PrimaryFailure("post-BEGIN entry failure")
        secondary = _SecondaryFailure("private partial-entry close payload")
        real_enter, real_exit = UnitOfWork.__enter__, UnitOfWork.__exit__
        real_close, real_sync_close = AsyncUnitOfWork.aclose, UnitOfWork.close
        entered, close_attempts, native_closes, recovered, forbidden = [], [], [], [], []

        def enter_then_fail(unit):
            real_enter(unit)
            assert unit.active and unit.connection is not None
            entered.append(unit)
            raise primary

        def fail_first_close(unit, exc_type, exc, traceback):
            assert unit is entered[0]
            close_attempts.append(unit)
            if len(close_attempts) == 1:
                raise secondary
            return real_exit(unit, exc_type, exc, traceback)

        async def recover_original(original):
            assert original is owner.originals[original_count]
            assert asyncio.current_task() is owner_task
            assert original._sync is entered[0] and original._sync.active
            assert database.factory._transaction_lock.locked()
            assert not original.transaction_outcome.exit_complete
            await real_close(original)
            assert original.transaction_outcome.exit_complete
            recovered.append((original, asyncio.current_task()))

        def observe_native_close(unit):
            assert unit is entered[0]
            native_closes.append(unit)
            return real_sync_close(unit)

        def forbid(*args, **kwargs):
            forbidden.append(True)
            raise AssertionError("partial entry cannot obtain callback/exit/write authority")

        try:
            with monkeypatch.context() as patch, _source_inserts(database) as inserts:
                patch.setattr(UnitOfWork, "__enter__", enter_then_fail)
                patch.setattr(UnitOfWork, "__exit__", fail_first_close)
                patch.setattr(UnitOfWork, "close", observe_native_close)
                patch.setattr(AsyncUnitOfWork, "aclose", recover_original)
                patch.setattr(AsyncUnitOfWork, "__aexit__", forbid)
                patch.setattr(AsyncUnitOfWork, "run_sync", forbid)
                patch.setattr(AsyncUnitOfWork, "commit", forbid)
                patch.setattr(_WorkerFacet, "claim", forbid)
                patch.setattr(_OperationHandoff, "status_bind_transaction", forbid)
                patch.setattr(_OperationHandoff, "status_acknowledge", forbid)
                patch.setattr(_OperationHandoff, "status_retry", forbid)
                with pytest.raises(_PrimaryFailure) as caught:
                    if path == "write":
                        await _reserve(owner, prepared, permit)
                    else:
                        await owner.service._resume_reservation(
                            handoff=owner.handoff, record=owner.record
                        )
                assert caught.value is primary
                original = owner.originals[original_count]
                # Assert production recovery before fixture teardown can mask it.
                assert recovered == [(original, owner_task)]
                assert len(owner.originals) == original_count + 1
                assert len(entered) == 1 and close_attempts == entered and native_closes == entered
                assert original._sync is None and original.transaction_outcome.exit_complete
                assert not database.factory._transaction_lock.locked()
                assert inserts == [] and forbidden == []
                assert "private partial-entry close payload" not in " ".join(primary.__notes__)
                assert primary.__notes__ == [
                    "additional async unit-of-work cleanup failure (close)"
                ]
            assert await _snapshot(database) == before and _cursor(owner) == prior
            if path == "write":
                assert owner.handoff.status_acknowledge(owner.record, permit) == "unclaimed"
                with pytest.raises(PermissionError):
                    owner.handoff.status_retry(owner.record, permit)
                with pytest.raises(PermissionError):
                    await owner.service._resume_reservation(
                        handoff=owner.handoff, record=owner.record
                    )
                assert len(owner.originals) == 1
            else:
                assert owner.originals[0].transaction_outcome == write_outcome
                assert owner.handoff._status_reservation_attempt(owner.record) == (
                    permit,
                    "committed",
                )
                await _resume_readonly(
                    database, owner, request, permit, reservation_id, monkeypatch
                )
        finally:
            # Faults are restored before the actual same-task original is drained,
            # including when the production-recovery assertion fails on RED.
            await _close_originals(owner)


@pytest.mark.parametrize("stage", ("entry", "bind"))
@pytest.mark.parametrize("kind", ("failure", "cancel"))
async def test_preclaim_failure_exits_original_without_granting_rollback_retry(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
    kind,
):
    """absent binding/claim is not affirmative rollback authority."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        prepared, permit, _ = _prepare(owner, _request(owner))
        before, prior = await _snapshot(database), _cursor(owner)
        primary = _primary(kind)
        ack_calls, exits = [], []
        exit_original = AsyncUnitOfWork.__aexit__

        def fail(*args, **kwargs):
            raise primary

        def secondary_ack(*args, **kwargs):
            ack_calls.append(True)
            raise _SecondaryFailure("private-secondary-detail")

        async def observe_exit(original, exc_type, exc, traceback):
            exits.append(original)
            return await exit_original(original, exc_type, exc, traceback)

        try:
            with monkeypatch.context() as patch, _source_inserts(database) as inserts:
                if stage == "entry":
                    patch.setattr(Engine, "connect", fail)
                else:
                    patch.setattr(_OperationHandoff, "status_bind_transaction", fail)
                patch.setattr(_OperationHandoff, "status_acknowledge", secondary_ack)
                patch.setattr(AsyncUnitOfWork, "__aexit__", observe_exit)
                with pytest.raises(type(primary)) as caught:
                    await _reserve(owner, prepared, permit)
                if stage != "entry" or kind != "cancel":
                    assert caught.value is primary
            assert inserts == [] and ack_calls == []
            assert len(owner.originals) == 1
            original = owner.originals[0]
            assert original.transaction_outcome.exit_complete
            assert exits == ([original] if stage == "bind" else [])
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unclaimed"
            with pytest.raises(PermissionError):
                owner.handoff.status_retry(owner.record, permit)
            with pytest.raises(PermissionError):
                await owner.service._resume_reservation(handoff=owner.handoff, record=owner.record)
            assert len(owner.originals) == 1
            assert await _snapshot(database) == before and _cursor(owner) == prior
        finally:
            await _close_originals(owner)


@pytest.mark.parametrize("outcome", ("committed", "unknown"))
@pytest.mark.parametrize("pending_exit", (False, True))
async def test_actual_unknown_and_incomplete_exit_are_fenced_until_original_close(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    outcome,
    pending_exit,
):
    """actual driver ambiguity survives even successful later close."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        prior = _cursor(owner)
        commit = Connection.commit
        primary = _PrimaryFailure("driver commit delivery")
        close_calls = []

        def ambiguous(connection):
            commit(connection)
            raise primary

        def fail_close(connection):
            close_calls.append(connection)
            raise _SecondaryFailure("private-secondary-detail")

        try:
            with monkeypatch.context() as patch, _source_inserts(database) as inserts:
                if outcome == "unknown":
                    patch.setattr(Connection, "commit", ambiguous)
                if pending_exit:
                    patch.setattr(Connection, "close", fail_close)
                if outcome == "unknown" or pending_exit:
                    expected = _PrimaryFailure if outcome == "unknown" else _SecondaryFailure
                    with pytest.raises(expected) as caught:
                        await _reserve(owner, prepared, permit)
                    if outcome == "unknown":
                        assert caught.value is primary
                        if pending_exit:
                            notes = getattr(caught.value, "__notes__", ())
                            assert "private-secondary-detail" not in " ".join(notes)
                            assert "additional unit-of-work cleanup failure (close)" in notes
                else:
                    await _reserve(owner, prepared, permit)
                assert len(inserts) == 1
                original = owner.originals[0]
                observed = original.transaction_outcome
                assert observed.state == outcome and observed.exit_complete is not pending_exit
                if pending_exit or outcome == "unknown":
                    assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
                    assert _cursor(owner) == prior
                    with pytest.raises(PermissionError):
                        owner.handoff.status_retry(owner.record, permit)
                    with pytest.raises(PermissionError):
                        await owner.service._resume_reservation(
                            handoff=owner.handoff, record=owner.record
                        )
                    assert len(owner.originals) == 1
                if pending_exit:
                    assert close_calls
                    outsider = asyncio.create_task(original.aclose())
                    try:
                        async with asyncio.timeout(WAIT_SECONDS):
                            with pytest.raises(RuntimeError):
                                await outsider
                    finally:
                        if not outsider.done():
                            outsider.cancel()
                        async with asyncio.timeout(WAIT_SECONDS):
                            await asyncio.gather(outsider, return_exceptions=True)
            # The same task closes the same object only after restoring the seam.
            await original.aclose()
            assert original.transaction_outcome.state == outcome
            assert original.transaction_outcome.exit_complete
            if outcome == "unknown":
                assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
                assert _cursor(owner) == prior
                with pytest.raises(PermissionError):
                    owner.handoff.status_retry(owner.record, permit)
                with pytest.raises(PermissionError):
                    await owner.service._resume_reservation(
                        handoff=owner.handoff, record=owner.record
                    )
                assert len(owner.originals) == 1
            else:
                _resolved(owner, permit, "committed")
                await _resume_readonly(
                    database, owner, request, permit, reservation_id, monkeypatch
                )
        finally:
            await _close_originals(owner)


@pytest.mark.parametrize("ordering", ("before_claim", "after_claim"))
async def test_close_linearizes_at_actual_worker_claim_without_later_body_write(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    ordering,
):
    """drain real failed cleanup without asserting cleanup success."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        before, prior = await _snapshot(database), _cursor(owner)
        claim = _WorkerFacet.claim
        cleanup = None

        def request_close():
            nonlocal cleanup
            cleanup = owner.handoff._request(owner.record, "error")

        try:
            with _worker_loop_action(request_close) as pause:

                def close_at_claim(facet, token, tx):
                    if ordering == "before_claim":
                        pause()
                    claim(facet, token, tx)
                    if ordering == "after_claim":
                        pause()

                with monkeypatch.context() as patch, _source_inserts(database) as inserts:
                    patch.setattr(_WorkerFacet, "claim", close_at_claim)
                    if ordering == "before_claim":
                        with pytest.raises(PermissionError):
                            await _reserve(owner, prepared, permit)
                    else:
                        result = await _reserve(owner, prepared, permit)
                        assert result.reservation_id == reservation_id
                assert len(inserts) == int(ordering == "after_claim")
            assert cleanup is not None
            original = owner.originals[0]
            assert original.transaction_outcome.exit_complete
            state = "committed" if ordering == "after_claim" else "rolled_back"
            assert original.transaction_outcome.state == state
            assert owner.handoff.status_acknowledge(owner.record, permit) == state
            if ordering == "before_claim":
                assert await _snapshot(database) == before and _cursor(owner) == prior
            else:
                await _assert_bound(database, owner, request, result)
            with _source_inserts(database) as later:
                with pytest.raises(_SearchOperationClosed):
                    await _reserve(owner, prepared, permit)
                with pytest.raises(_SearchOperationClosed):
                    owner.handoff.status_retry(owner.record, permit)
                with pytest.raises(_SearchOperationClosed):
                    await owner.service._resume_reservation(
                        handoff=owner.handoff, record=owner.record
                    )
            assert later == [] and len(owner.originals) == 1
        finally:
            try:
                await _close_originals(owner)
            finally:
                if cleanup is not None:
                    try:
                        # Resolve only from the same restored, genuinely closed
                        # original, including when an earlier assertion failed.
                        if owner.originals:
                            owner.handoff.status_acknowledge(owner.record, permit)
                    finally:
                        try:
                            # Actual suspension, as in handoff.failed(). Signal
                            # quiescence even if an assertion/ack above failed.
                            assert (
                                owner.record.lease is not None and owner.record.status is not None
                            )
                            owner.record.lease.suspend_body()
                            owner.handoff.status._suspend(owner.record.status)
                        finally:
                            signal = owner.record.producer_quiescent
                            assert signal is not None
                            if not signal.done():
                                signal.set_result(None)
                            assert cleanup.owner is not None
                            # _join_terminal absorbs timeout cancellation. This
                            # bounded wait does not; all genuine dependencies
                            # were released above, and timeout is a failure.
                            done, pending = await asyncio.wait(
                                (cleanup.owner,), timeout=WAIT_SECONDS
                            )
                            assert done == {cleanup.owner} and not pending, (
                                "genuine cleanup did not drain"
                            )
                            # _NoResources fails. No cleanup success is fabricated.
                            assert cleanup.owner.result().error is not None


@pytest.mark.parametrize(
    "kind,exit_failure",
    (
        ("failure", False),
        ("failure", True),
        ("cancel", False),
        ("cancel", True),
        ("exit_only", True),
    ),
)
async def test_failed_committed_read_preserves_primary_and_exact_write_eligibility(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    kind,
    exit_failure,
):
    """genuine read/exit failures never deliver or replace write owner."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        expected = await _reserve(owner, prepared, permit)
        await _assert_bound(database, owner, request, expected)
        before, prior = await _snapshot(database), _cursor(owner)
        write_original = owner.originals[0]
        write_outcome = write_original.transaction_outcome
        primary = _primary(kind)
        run, close = AsyncUnitOfWork.run_sync, Connection.close
        secondary = _SecondaryFailure("read exit fault")
        close_calls = []

        async def lose_read(original, callback):
            await run(original, callback)
            raise primary

        def fail_close_once(connection):
            close_calls.append(connection)
            if len(close_calls) == 1:
                raise secondary
            return close(connection)

        try:
            with monkeypatch.context() as patch, _source_inserts(database) as inserts:
                patch.setattr(BudgetGuard, "_reserve_prepared_in_uow", _forbid_write)
                patch.setattr(_WorkerFacet, "claim", _forbid_write)
                patch.setattr(_OperationHandoff, "status_bind_transaction", _forbid_write)
                patch.setattr(_OperationHandoff, "status_acknowledge", _forbid_write)
                patch.setattr(AsyncUnitOfWork, "commit", _forbid_write)
                if kind != "exit_only":
                    patch.setattr(AsyncUnitOfWork, "run_sync", lose_read)
                if exit_failure or kind == "exit_only":
                    patch.setattr(Connection, "close", fail_close_once)
                error = secondary if kind == "exit_only" else primary
                with pytest.raises(type(error)) as caught:
                    await owner.service._resume_reservation(
                        handoff=owner.handoff, record=owner.record
                    )
                assert caught.value is error
            assert inserts == [] and len(owner.originals) == 2
            assert owner.originals[1] is not write_original
            assert owner.originals[1].transaction_outcome.exit_complete
            assert write_original.transaction_outcome == write_outcome
            assert owner.handoff._status_reservation_attempt(owner.record) == (permit, "committed")
            assert await _snapshot(database) == before and _cursor(owner) == prior
            recovered = await _resume_readonly(
                database, owner, request, permit, reservation_id, monkeypatch
            )
            assert recovered == expected
        finally:
            await _close_originals(owner)


@pytest.mark.parametrize("exit_failure", (False, True))
async def test_actual_committed_read_worker_cancellation_preserves_write_ack(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    exit_failure,
):
    """cancellation while the real read callback is still in flight."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        expected = await _reserve(owner, prepared, permit)
        before, prior = await _snapshot(database), _cursor(owner)
        write_original = owner.originals[0]
        write_outcome = write_original.transaction_outcome
        verify = SqlSearchStatusRepository.verify_bound_reservation_in_uow
        close = Connection.close
        close_calls = []
        task = asyncio.current_task()
        assert task is not None

        def fail_close_once(connection):
            close_calls.append(connection)
            if len(close_calls) == 1:
                raise _SecondaryFailure("read exit fault")
            return close(connection)

        try:
            with _worker_loop_action(lambda: task.cancel("committed read cancellation")) as pause:

                def cancel_read(repository, tx, **kwargs):
                    verify(repository, tx, **kwargs)
                    pause()

                with monkeypatch.context() as patch, _source_inserts(database) as inserts:
                    patch.setattr(
                        SqlSearchStatusRepository, "verify_bound_reservation_in_uow", cancel_read
                    )
                    patch.setattr(BudgetGuard, "_reserve_prepared_in_uow", _forbid_write)
                    patch.setattr(_WorkerFacet, "claim", _forbid_write)
                    patch.setattr(_OperationHandoff, "status_bind_transaction", _forbid_write)
                    patch.setattr(_OperationHandoff, "status_acknowledge", _forbid_write)
                    patch.setattr(AsyncUnitOfWork, "commit", _forbid_write)
                    if exit_failure:
                        patch.setattr(Connection, "close", fail_close_once)
                    with pytest.raises(
                        asyncio.CancelledError, match="committed read cancellation"
                    ) as caught:
                        await owner.service._resume_reservation(
                            handoff=owner.handoff, record=owner.record
                        )
                    if exit_failure:
                        notes = getattr(caught.value, "__notes__", ())
                        assert "read exit fault" not in " ".join(notes)
                        assert "additional unit-of-work cleanup failure (close)" in notes
                assert inserts == []
            assert len(owner.originals) == 2
            assert owner.originals[1].transaction_outcome.exit_complete
            assert write_original.transaction_outcome == write_outcome
            assert owner.handoff._status_reservation_attempt(owner.record) == (permit, "committed")
            assert await _snapshot(database) == before and _cursor(owner) == prior
            recovered = await _resume_readonly(
                database, owner, request, permit, reservation_id, monkeypatch
            )
            assert recovered == expected
        finally:
            await _close_originals(owner)


async def test_worker_barrier_assertion_failure_still_exits_original(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        prepared, permit, _ = _prepare(owner, _request(owner))
        before, prior = await _snapshot(database), _cursor(owner)
        kernel = BudgetGuard._reserve_prepared_in_uow
        failure = AssertionError("intentional barrier assertion")

        def assertion_failure():
            raise failure

        try:
            with _worker_loop_action(assertion_failure) as pause:

                def write(guard, tx, *, prepared):
                    kernel(guard, tx, prepared=prepared)
                    pause()

                with monkeypatch.context() as patch:
                    patch.setattr(BudgetGuard, "_reserve_prepared_in_uow", write)
                    with pytest.raises(AssertionError) as caught:
                        await _reserve(owner, prepared, permit)
                    assert caught.value is failure
            _resolved(owner, permit, "rolled_back")
            assert await _snapshot(database) == before and _cursor(owner) == prior
        finally:
            await _close_originals(owner)
