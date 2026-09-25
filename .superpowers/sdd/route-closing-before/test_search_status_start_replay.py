"""Committed-start handoff/repository verification with genuine native originals.

Positive status comes from actual same-task original commit/exit/ack. This core
protocol suite does not prove terminalization, replacement or cleanup completion.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager
from copy import copy
from dataclasses import fields
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Connection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.search_status_repository import (
    SearchStatusSourceUnavailable,
    SearchStatusWriteConflict,
    SqlSearchStatusRepository,
)
from tuntun_core.services.search.operation_handoff import _OperationHandoff, _SearchOperationClosed
from tuntun_core.services.search.status_lifecycle import SearchOperationKey
from tuntun_core.services.search.status_writes import (
    SearchStatusStartPermit,
    _SourceIds,
    _WorkerFacet,
)
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.search_status_owned import _cursor, _owner
from tests.integration.search.test_search_status_bridge_transactions import WAIT_SECONDS
from tests.integration.search.test_search_status_budget_shell import _worker_loop_action
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _DeliveryLost(RuntimeError):
    pass


def _forbidden(*args, **kwargs):
    raise AssertionError("committed-start read cannot acquire write authority")


@contextmanager
def _read_only(monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(_WorkerFacet, "claim", _forbidden)
        patch.setattr(_WorkerFacet, "_record_candidate", _forbidden)
        for name in (
            "status_start",
            "status_mutation",
            "status_bind_transaction",
            "status_acknowledge",
            "status_retry",
        ):
            patch.setattr(_OperationHandoff, name, _forbidden)
        patch.setattr(SqlSearchStatusRepository, "start_in_uow", _forbidden)
        patch.setattr(SqlSearchStatusRepository, "transition_in_uow", _forbidden)
        patch.setattr(SqlSearchStatusRepository, "select_in_uow", _forbidden)
        patch.setattr(AsyncUnitOfWork, "commit", _forbidden)
        yield patch


@contextmanager
def _sql(database):
    statements = []

    def observe(connection, cursor, statement, parameters, context, executemany):
        statements.append(" ".join(statement.upper().split()))

    event.listen(database.engine, "before_cursor_execute", observe)
    try:
        yield statements
    finally:
        event.remove(database.engine, "before_cursor_execute", observe)


def _assert_read_sql(statements):
    assert not [
        sql
        for sql in statements
        if sql.startswith(("INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "ALTER", "DROP"))
    ]


@asynccontextmanager
async def _case(database, route_clock, catalog, budget_evidence):
    """Own originals in the test task; finalization supplies no success evidence."""
    task, primary = asyncio.current_task(), None
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        originals = []
        try:
            yield owner, originals
        except BaseException as error:
            primary = error
            raise
        finally:
            assert asyncio.current_task() is task
            failures = []
            # Fault contexts in each test unwind before this finally. Use the
            # SAME originals in the SAME owner, including failed-entry originals.
            for original in originals:
                try:
                    async with asyncio.timeout(WAIT_SECONDS):
                        await original.aclose()
                except BaseException as error:
                    failures.append(error)
            cleanup = owner.record.cleanup
            if cleanup is not None:
                try:
                    assert owner.record.lease is not None and owner.record.status is not None
                    owner.record.lease.suspend_body()
                    owner.handoff.status._suspend(owner.record.status)
                    signal = owner.record.producer_quiescent
                    assert signal is not None and cleanup.owner is not None
                    if not signal.done():
                        signal.set_result(None)
                    done, pending = await asyncio.wait((cleanup.owner,), timeout=WAIT_SECONDS)
                    assert done == {cleanup.owner} and not pending, "existing cleanup did not drain"
                    # Shared _NoResources fails deliberately; never assert success.
                    assert cleanup.owner.result().error is not None
                except BaseException as error:
                    failures.append(error)
            if failures:
                if primary is not None:
                    for _ in failures:
                        BaseException.add_note(primary, "start replay fixture finalization failed")
                else:
                    raise failures[0]


def _new_original(database, originals):
    original = database.factory()
    originals.append(original)
    return original


async def _install(database, owner, originals):
    repository = owner.repository
    async with _new_original(database, originals) as original:
        await original.run_sync(repository.install_legacy_index_in_uow)
        await original.commit()


def _inputs(start):
    return dict(
        household_id=start._household_id,
        operation_id=start._operation_id,
        turn_id=start._turn_id,
        context_session_id=start._context_session_id,
        admitted_at=start._admitted_at,
    )


def _start_callback(repository, start):
    args = _inputs(start)

    def write(tx):
        repository.start_in_uow(tx, **args, ownership=start)
        # Ignore the candidate key return; only real acknowledgement grants it.

    return write


async def _start(database, owner, originals):
    await _install(database, owner, originals)
    start = owner.handoff.status_start(owner.record)
    original = _new_original(database, originals)
    async with original:
        owner.handoff.status_bind_transaction(owner.record, start, original)
        assert await original.run_sync(_start_callback(owner.repository, start)) is None
        await original.commit()
        assert owner.handoff.status_acknowledge(owner.record, start) == "unresolved"
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete
    assert owner.handoff.status_acknowledge(owner.record, start) == "committed"
    return start


async def _decision(database, owner, originals):
    permit = owner.handoff.status_mutation(
        owner.record, event="decision_entered", sources=_SourceIds()
    )
    repository = owner.repository

    def write(tx):
        repository.transition_in_uow(
            tx,
            key=permit._key,
            expected_revision=permit._expected_revision,
            phase="deciding",
            validation_entered=False,
            event="decision_entered",
            ownership=permit,
        )

    async with _new_original(database, originals) as original:
        owner.handoff.status_bind_transaction(owner.record, permit, original)
        assert await original.run_sync(write) is None
        await original.commit()
    assert owner.handoff.status_acknowledge(owner.record, permit) == "committed"
    return permit


def _lookup(owner, start):
    return owner.handoff._status_committed_start(owner.record, start)


def _verification_callback(repository, retained, **changes):
    household, operation, turn, session, admitted, key = retained
    args = dict(
        key=key,
        household_id=household,
        operation_id=operation,
        turn_id=turn,
        context_session_id=session,
        admitted_at=admitted,
    )
    args.update(changes)

    def read(tx):
        assert repository.verify_started_in_uow(tx, **args) is None

    return read


async def _read(database, owner, start, originals):
    """Test-only core protocol, NOT the production workflow producer shell."""
    retained = _lookup(owner, start)
    read = _verification_callback(owner.repository, retained)
    async with _new_original(database, originals) as original:
        assert await original.run_sync(read) is None
    assert original.transaction_outcome.exit_complete
    assert _lookup(owner, start) == retained
    # The future workflow returns None. Test assertions inspect this loop-side
    # tuple; no owner/permit/key/UoW/coroutine crosses the worker result boundary.
    return retained


@pytest.mark.parametrize("decision", (False, True))
async def test_start_replay_after_own_or_later_ack_is_exact_and_read_only(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        start = await _start(database, owner, originals)
        start_original, start_outcome = originals[-1], originals[-1].transaction_outcome
        if decision:
            await _decision(database, owner, originals)
            assert owner.record.status.acknowledged is not start
        prior, before = _cursor(owner), await _snapshot(database)
        expected = (*_inputs(start).values(), prior[0])
        assert type(prior[0]) is SearchOperationKey and prior[0].admission_sequence == 1
        actual_lookup, lookups = _OperationHandoff._status_committed_start, []

        def lookup(handoff, record, permit):
            if len(lookups) % 2:
                assert originals[-1].transaction_outcome.exit_complete
            result = actual_lookup(handoff, record, permit)
            lookups.append(result)
            return result

        with _read_only(monkeypatch) as patch, _sql(database) as statements:
            patch.setattr(_OperationHandoff, "_status_committed_start", lookup)
            for _ in range(3):
                assert await _read(database, owner, start, originals) == expected
        assert lookups == [expected] * 6
        _assert_read_sql(statements)
        assert start_original.transaction_outcome == start_outcome
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize(
    "bad", ("copied_start", "forged_start", "copied_record", "foreign_start", "foreign_record")
)
async def test_exact_record_and_start_identity_rejects_without_read(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    bad,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        start = await _start(database, owner, originals)
        async with _owner(database, route_clock, catalog, budget_evidence) as foreign:
            record, token = owner.record, start
            if bad == "copied_start":
                token = copy(start)
            elif bad == "forged_start":
                token = object.__new__(SearchStatusStartPermit)
                for field in fields(start):
                    object.__setattr__(token, field.name, getattr(start, field.name))
            elif bad == "copied_record":
                record = copy(record)
            elif bad == "foreign_start":
                token = foreign.handoff.status_start(foreign.record)
            else:
                record = foreign.record
            before, prior = await _snapshot(database), _cursor(owner)
            with (
                _read_only(monkeypatch),
                _sql(database) as statements,
                pytest.raises(PermissionError),
            ):
                owner.handoff._status_committed_start(record, token)
            assert statements == []
            assert await _snapshot(database) == before and _cursor(owner) == prior


async def test_foreign_task_cannot_lookup_actual_retained_start(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        start = await _start(database, owner, originals)

        async def foreign():
            with pytest.raises(PermissionError):
                _lookup(owner, start)

        task, primary = asyncio.create_task(foreign()), None
        try:
            done, pending = await asyncio.wait((task,), timeout=WAIT_SECONDS)
            assert done == {task} and not pending
            task.result()
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                if not task.done():
                    task.cancel()
                done, pending = await asyncio.wait((task,), timeout=WAIT_SECONDS)
                assert done == {task} and not pending
                if not task.cancelled():
                    task.exception()
            except BaseException:
                if primary is None:
                    raise
                BaseException.add_note(primary, "foreign rejection task finalization failed")
        assert await _read(database, owner, start, originals) == _lookup(owner, start)


@pytest.mark.parametrize(
    "state",
    ("unclaimed", "bound_unclaimed", "claimed_pending", "committed_pending_exit", "rolled_back"),
)
async def test_start_without_complete_committed_ack_cannot_lookup(
    database,
    route_clock,
    catalog,
    budget_evidence,
    state,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        await _install(database, owner, originals)
        start = owner.handoff.status_start(owner.record)
        if state == "unclaimed":
            assert owner.handoff.status_acknowledge(owner.record, start) == "unclaimed"
            with pytest.raises(PermissionError):
                _lookup(owner, start)
            return
        before = await _snapshot(database)
        async with _new_original(database, originals) as original:
            owner.handoff.status_bind_transaction(owner.record, start, original)
            if state != "bound_unclaimed":
                await original.run_sync(_start_callback(owner.repository, start))
            if state == "committed_pending_exit":
                await original.commit()
            assert owner.handoff.status_acknowledge(owner.record, start) == "unresolved"
            with pytest.raises(PermissionError):
                _lookup(owner, start)
            if state == "rolled_back":
                await original.rollback()
        if state == "committed_pending_exit":
            # Even complete native commit/exit is not an owner acknowledgement.
            with pytest.raises(PermissionError):
                _lookup(owner, start)
            assert owner.handoff.status_acknowledge(owner.record, start) == "committed"
            assert _lookup(owner, start)[-1] == _cursor(owner)[0]
        else:
            assert original.transaction_outcome.state == "rolled_back"
            assert owner.handoff.status_acknowledge(owner.record, start) == "rolled_back"
            with pytest.raises(PermissionError):
                _lookup(owner, start)
            assert await _snapshot(database) == before and _cursor(owner) is None


@pytest.mark.parametrize("fault", ("unknown", "incomplete"))
async def test_native_unknown_or_incomplete_start_never_grants_lookup(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    fault,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        await _install(database, owner, originals)
        start = owner.handoff.status_start(owner.record)
        original = _new_original(database, originals)
        real_commit = Connection.commit

        def unknown(connection):
            real_commit(connection)
            raise _DeliveryLost("native ambiguous commit")

        def incomplete(connection):
            raise _DeliveryLost("native incomplete exit")

        with monkeypatch.context() as patch, pytest.raises(_DeliveryLost):
            async with original:
                owner.handoff.status_bind_transaction(owner.record, start, original)
                await original.run_sync(_start_callback(owner.repository, start))
                if fault == "unknown":
                    patch.setattr(Connection, "commit", unknown)
                await original.commit()
                patch.setattr(Connection, "close", incomplete)
        outcome = original.transaction_outcome
        assert outcome.state == ("unknown" if fault == "unknown" else "committed")
        assert outcome.exit_complete is (fault == "unknown")
        assert owner.handoff.status_acknowledge(owner.record, start) == "unresolved"
        with pytest.raises(PermissionError):
            _lookup(owner, start)
        # Same native original after seams restore; never alter outcome flags.
        await original.aclose()
        if fault == "unknown":
            assert owner.handoff.status_acknowledge(owner.record, start) == "unresolved"
            with pytest.raises(PermissionError):
                _lookup(owner, start)
        else:
            assert owner.handoff.status_acknowledge(owner.record, start) == "committed"
            assert await _read(database, owner, start, originals) == _lookup(owner, start)


@pytest.mark.parametrize("kind", ("error", "cancel"))
async def test_genuine_commit_lost_delivery_retains_key_only_after_exit_and_ack(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    kind,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        await _install(database, owner, originals)
        start = owner.handoff.status_start(owner.record)
        original = _new_original(database, originals)
        primary = (
            asyncio.CancelledError("lost delivery")
            if kind == "cancel"
            else _DeliveryLost("lost delivery")
        )
        real_commit = AsyncUnitOfWork.commit

        async def lose(original):
            await real_commit(original)
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "commit", lose)
            with pytest.raises(type(primary)) as caught:
                async with original:
                    owner.handoff.status_bind_transaction(owner.record, start, original)
                    await original.run_sync(_start_callback(owner.repository, start))
                    await original.commit()
            assert caught.value is primary
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete
        with pytest.raises(PermissionError):
            _lookup(owner, start)
        assert owner.handoff.status_acknowledge(owner.record, start) == "committed"
        with _read_only(monkeypatch), _sql(database) as statements:
            assert (await _read(database, owner, start, originals))[-1] == _cursor(owner)[0]
        _assert_read_sql(statements)


@pytest.mark.parametrize(
    "field", ("household_id", "operation_id", "turn_id", "context_session_id", "admitted_at", "key")
)
async def test_repository_rejects_changed_original_tuple_without_repair(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    field,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        start = await _start(database, owner, originals)
        await _decision(database, owner, originals)
        retained = _lookup(owner, start)
        bad = uuid4()
        if field == "admitted_at":
            bad = retained[4] - timedelta(microseconds=1)
        elif field == "key":
            bad = SearchOperationKey(retained[0], retained[1], retained[-1].admission_sequence + 1)
        before, prior = await _snapshot(database), _cursor(owner)
        with (
            _read_only(monkeypatch),
            _sql(database) as statements,
            pytest.raises((SearchStatusWriteConflict, SearchStatusSourceUnavailable)),
        ):
            async with _new_original(database, originals) as original:
                await original.run_sync(
                    _verification_callback(owner.repository, retained, **{field: bad})
                )
        _assert_read_sql(statements)
        assert await _snapshot(database) == before and _cursor(owner) == prior


def _corruption(start, kind):
    # Explicit negative tamper only. These statements NEVER produce valid state.
    household = start._household_id.bytes
    if kind == "pointer":
        return "UPDATE search_status_household SET current_operation_id=? WHERE household_id=?", (
            uuid4().bytes,
            household,
        )
    if kind == "missing_row":
        return "DELETE FROM search_status_current WHERE household_id=?", (household,)
    if kind == "coverage":
        return "DELETE FROM search_status_coverage", ()
    column = {
        "turn": "turn_id",
        "session": "context_session_id",
        "admitted": "admitted_at",
        "source": "reservation_id",
    }[kind]
    value = (
        utc_storage(start._admitted_at - timedelta(microseconds=1))
        if kind == "admitted"
        else uuid4().bytes
    )
    return f"UPDATE search_status_current SET {column}=? WHERE household_id=?", (value, household)


@pytest.mark.parametrize(
    "kind", ("pointer", "missing_row", "coverage", "turn", "session", "admitted", "source")
)
async def test_independent_corruption_rejects_exact_replay_without_repair(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    kind,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        start = await _start(database, owner, originals)
        sql, parameters = _corruption(start, kind)

        def damage(tx):
            tx.exec_driver_sql(sql, parameters)

        async with _new_original(database, originals) as original:
            await original.run_sync(damage)
            await original.commit()
        before, prior = await _snapshot(database), _cursor(owner)
        with (
            _read_only(monkeypatch),
            _sql(database) as statements,
            pytest.raises((SearchStatusWriteConflict, SearchStatusSourceUnavailable)),
        ):
            await _read(database, owner, start, originals)
        _assert_read_sql(statements)
        assert await _snapshot(database) == before and _cursor(owner) == prior


async def test_real_close_between_owner_lookups_fences_delivery_after_full_read_exit(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        start = await _start(database, owner, originals)
        await _decision(database, owner, originals)
        before, prior = await _snapshot(database), _cursor(owner)
        verify, lookup = (
            SqlSearchStatusRepository.verify_started_in_uow,
            _OperationHandoff._status_committed_start,
        )
        lookups, verified, delivered = [], [], []

        def request_close():
            owner.handoff._request(owner.record, "stop")
            assert owner.record.closing

        def observe(handoff, record, permit):
            if lookups:
                assert verified == [True] and originals[-1].transaction_outcome.exit_complete
            lookups.append(True)
            return lookup(handoff, record, permit)

        with _worker_loop_action(request_close) as pause:

            def read(repository, tx, **kwargs):
                verify(repository, tx, **kwargs)
                verified.append(True)
                pause()

            with _read_only(monkeypatch) as patch, _sql(database) as statements:
                patch.setattr(SqlSearchStatusRepository, "verify_started_in_uow", read)
                patch.setattr(_OperationHandoff, "_status_committed_start", observe)
                with pytest.raises(_SearchOperationClosed):
                    delivered.append(await _read(database, owner, start, originals))
        assert len(lookups) == 2 and delivered == []
        _assert_read_sql(statements)
        assert await _snapshot(database) == before and _cursor(owner) == prior
        # _case closes originals and bounded-drains the EXISTING failed cleanup.


async def test_tuple_changed_after_lookup_rejects_and_never_refreshes_owner_cursor(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        start = await _start(database, owner, originals)
        retained = _lookup(owner, start)
        await _decision(database, owner, originals)
        # A genuine later ack is allowed; old retained admission/key stays exact.
        assert _lookup(owner, start) == retained
        prior = _cursor(owner)
        sql, parameters = _corruption(start, "session")

        def damage(tx):
            tx.exec_driver_sql(sql, parameters)

        async with _new_original(database, originals) as original:
            await original.run_sync(damage)
            await original.commit()
        before = await _snapshot(database)
        with (
            _read_only(monkeypatch),
            _sql(database) as statements,
            pytest.raises((SearchStatusWriteConflict, SearchStatusSourceUnavailable)),
        ):
            async with _new_original(database, originals) as original:
                await original.run_sync(_verification_callback(owner.repository, retained))
        _assert_read_sql(statements)
        assert await _snapshot(database) == before and _cursor(owner) == prior
        assert _lookup(owner, start) == retained


@pytest.mark.parametrize("stage", ("issued", "claimed", "committed"))
async def test_pending_later_decision_fences_start_until_its_real_ack(
    database,
    route_clock,
    catalog,
    budget_evidence,
    stage,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        start = await _start(database, owner, originals)
        retained = _lookup(owner, start)
        permit = owner.handoff.status_mutation(
            owner.record, event="decision_entered", sources=_SourceIds()
        )
        repository = owner.repository

        def write(tx):
            repository.transition_in_uow(
                tx,
                key=permit._key,
                expected_revision=permit._expected_revision,
                phase="deciding",
                validation_entered=False,
                event="decision_entered",
                ownership=permit,
            )

        if stage == "issued":
            with pytest.raises(PermissionError):
                _lookup(owner, start)
        async with _new_original(database, originals) as original:
            owner.handoff.status_bind_transaction(owner.record, permit, original)
            await original.run_sync(write)
            if stage == "claimed":
                with pytest.raises(PermissionError):
                    _lookup(owner, start)
            await original.commit()
            if stage == "committed":
                with pytest.raises(PermissionError):
                    _lookup(owner, start)
        with pytest.raises(PermissionError):
            _lookup(owner, start)
        assert owner.handoff.status_acknowledge(owner.record, permit) == "committed"
        assert await _read(database, owner, start, originals) == retained


async def test_genuine_revision_change_at_read_exit_adds_no_lookup_authority(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    async with _case(database, route_clock, catalog, budget_evidence) as (owner, originals):
        start = await _start(database, owner, originals)
        retained, prior = _lookup(owner, start), _cursor(owner)
        real_exit, mutation = AsyncUnitOfWork.__aexit__, _OperationHandoff.status_mutation
        read_original, issued, decision = [], [], []

        def observe(handoff, record, **kwargs):
            token = mutation(handoff, record, **kwargs)
            issued.append(token)
            return token

        async def exit_then_decide(original, *args):
            result = await real_exit(original, *args)
            if not read_original:
                read_original.append(original)  # Guard against decision-exit recursion.
                assert original.transaction_outcome.exit_complete
                decision.append(await _decision(database, owner, originals))
            return result

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "__aexit__", exit_then_decide)
            patch.setattr(_OperationHandoff, "status_mutation", observe)
            assert await _read(database, owner, start, originals) == retained
        assert issued == decision and len(issued) == 1
        assert decision[0]._key == prior[0] and decision[0]._expected_revision == prior[1]
        assert _cursor(owner) == (prior[0], 1, "deciding", False, False, _SourceIds())
        # Only the actual decision producer advanced authority. The read has no
        # revision argument/result, performs no refresh, and creates no new token.
