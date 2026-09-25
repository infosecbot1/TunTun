"""Real increment-A workflow producers and native original failure boundaries.

Positive start/decision status comes only from actual workflow/repository shells.
Resource ports deliberately fail; lifetime teardown supplies no durable proof.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from threading import Event

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import DBAPIError
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.search_status_repository import (
    SearchStatusSourceUnavailable,
    SearchStatusWriteConflict,
    SqlSearchStatusRepository,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.search import workflow as workflow_module
from tuntun_core.services.search.operation_handoff import (
    _Cleanup,
    _OperationHandoff,
    _Record,
    _SearchOperationClosed,
)
from tuntun_core.services.search.status_writes import _SearchStatusBridge, _SourceIds, _WorkerFacet
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.workflows.conversation import SearchCloseReason

from tests.integration.search import test_controlled_search_workflow_composition as ports
from tests.integration.search.test_search_status_budget_writes import database, route_clock

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]
WAIT_SECONDS = 5


class _Primary(RuntimeError):
    def __str__(self):
        raise AssertionError("primary string conversion is forbidden")

    def __repr__(self):
        raise AssertionError("primary repr is forbidden")

    def add_note(self, note):
        raise AssertionError("overridden primary note hook is forbidden")


class _Secondary(RuntimeError):
    def __str__(self):
        raise AssertionError("secondary string conversion is forbidden")

    def __repr__(self):
        raise AssertionError("secondary repr is forbidden")


class _AuthorityStop(BaseException):
    """Outside the existing narrow no_web mapping; never a successful result."""


class _UnavailableResources:
    def registry_for(self, **kwargs):
        raise AssertionError("no answer or citation allocation in this increment")

    async def close_turn(self, **kwargs):
        raise PermissionError("full_lifecycle_prerequisite_missing")

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
        raise PermissionError("full_lifecycle_prerequisite_missing")


@dataclass
class _Case:
    workflow: object
    bridge: object
    repository: object
    admission: object
    originals: list = field(default_factory=list)
    acknowledgments: list = field(default_factory=list)
    callback_results: list = field(default_factory=list)
    observing: bool = False

    @property
    def handoff(self):
        return self.workflow._handoff

    @property
    def record(self):
        assert self.handoff.current is not None
        return self.handoff.current

    @property
    def start(self):
        assert self.record.status.start is not None
        return self.record.status.start


def _cursor(case):
    value = case.record.status.cursor
    return (
        None
        if value is None
        else (
            value.key,
            value.revision,
            value.phase,
            value.validation_entered,
            value.cleanup_complete,
            value.sources,
        )
    )


def _forbidden(*args, **kwargs):
    raise AssertionError("read/unbound original cannot obtain mutation authority")


@asynccontextmanager
async def _case(database, route_clock, budget_evidence, monkeypatch, *, begin=True):
    # This generator is entered INLINE by the actual test task.
    owner_task = asyncio.current_task()
    admission = SessionAdmission(
        ports.HOUSEHOLD_ID, ports.TURN_ID, context_session_id=ports.SESSION_ID
    )
    operations = PrivacyOperationTracker(None)
    operations.admit_turn(
        household_id=admission.household_id, turn_id=admission.turn_id, permit=None
    )
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=route_clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    repository = SqlSearchStatusRepository(
        budget_evidence=budget_evidence, clock=route_clock, status=bridge._worker_facet()
    )
    resources = _UnavailableResources()
    events = []
    workflow = workflow_module.ControlledSearchWorkflow(
        operations=operations,
        resolve_admission=lambda turn: admission,
        authority_provider=ports._AuthorityProvider(events, workflow_module),
        intent_builder=ports._IntentBuilder(events, workflow_module),
        mode_policy=ports._ModePolicy(events),
        adapter_authorizer=ports._AdapterAuthorizer(events),
        orchestrator_factory=ports._OrchestratorFactory(events),
        citation_registries=resources,
        route_lifecycle=resources,
        first_pass_wire_body_builder=ports._first_pass_wire_body,
        commitment_root=ports.ROOT,
        request_commitment_key_id=ports.KEY_ID,
        uow_factory=database.factory,
        status=bridge,
        status_repository=repository,
    )
    assert workflow._uow_factory is database.factory
    assert workflow._status_repository is repository
    assert workflow._handoff.status is bridge
    case = _Case(workflow, bridge, repository, admission)
    # Only actual production installer prepares coverage; no seeded status rows.
    async with database.factory() as original:
        await original.run_sync(repository.install_legacy_index_in_uow)
        await original.commit()
    make, run, acknowledge = (
        AsyncUnitOfWorkFactory.__call__,
        AsyncUnitOfWork.run_sync,
        _OperationHandoff.status_acknowledge,
    )

    def observe_make(factory):
        original = make(factory)
        if factory is database.factory and case.observing:
            assert asyncio.current_task() is owner_task
            assert type(original) is AsyncUnitOfWork
            case.originals.append(original)
        return original

    async def observe_run(original, callback):
        result = await run(original, callback)
        if original in case.originals:
            case.callback_results.append(result)
            assert result is None  # Includes the actual result quarantine.
        return result

    def observe_ack(handoff, record, token):
        result = acknowledge(handoff, record, token)
        if handoff is case.handoff:
            case.acknowledgments.append((token, result, _cursor(case)))
        return result

    with monkeypatch.context() as patch:
        patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
        patch.setattr(AsyncUnitOfWork, "run_sync", observe_run)
        patch.setattr(_OperationHandoff, "status_acknowledge", observe_ack)
        try:
            if begin:
                case.handoff.begin(admission.turn_id)
            yield case
        finally:
            case.observing = False
            assert asyncio.current_task() is owner_task
            # Tests assert recovery BEFORE this lifetime-only finalizer.
            for original in case.originals:
                await original.aclose()
            record = case.handoff.current
            if record is not None:
                cleanup = record.cleanup
                if cleanup is not None and cleanup.owner is not None:
                    if record.lease is not None:
                        record.lease.suspend_body()
                        bridge._suspend(record.status)
                    signal = record.producer_quiescent
                    if signal is not None and not signal.done():
                        signal.set_result(None)
                    done, pending = await asyncio.wait((cleanup.owner,), timeout=WAIT_SECONDS)
                    assert done == {cleanup.owner} and not pending
                    assert cleanup.owner.result().error is not None
                if record.lease is not None:
                    record.lease.finish_body()


async def _call(case, path):
    case.observing = True
    try:
        if path == "start":
            return await case.workflow._start_status(case.record, ownership=case.start)
        if path == "decision":
            return await case.workflow._enter_decision(case.record)
        if path == "read":
            return await case.workflow._read_committed_start(case.record, ownership=case.start)
        assert path == "decide"
        return await case.workflow.decide(case.admission.turn_id, ports._provider_context())
    finally:
        case.observing = False


async def _prepare(case, path):
    if path != "start":
        await _call(case, "start")


async def _snapshot(database):
    def read(tx):
        return (
            tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    "SELECT * FROM search_status_household ORDER BY household_id"
                ).fetchall()
            ),
            tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    "SELECT * FROM search_status_current ORDER BY household_id"
                ).fetchall()
            ),
        )

    async with database.factory() as original:
        return await original.run_sync(read)


async def _assert_rows(database, case, phase, revision):
    start = case.start

    def read(tx):
        return (
            tuple(
                tx.exec_driver_sql(
                    "SELECT last_sequence,current_operation_id,current_sequence "
                    "FROM search_status_household WHERE household_id=?",
                    (start._household_id.bytes,),
                ).fetchone()
            ),
            tuple(
                tx.exec_driver_sql(
                    "SELECT operation_id,admission_sequence,turn_id,context_session_id,"
                    "admitted_at,phase,revision,cleanup_complete "
                    "FROM search_status_current WHERE household_id=?",
                    (start._household_id.bytes,),
                ).fetchone()
            ),
        )

    async with database.factory() as original:
        household, current = await original.run_sync(read)
    assert household == (1, start._operation_id.bytes, 1)
    assert current == (
        start._operation_id.bytes,
        1,
        start._turn_id.bytes,
        start._context_session_id.bytes,
        utc_storage(start._admitted_at),
        phase,
        revision,
        0,
    )
    assert _cursor(case)[1:5] == (revision, phase, False, False)


def _resolved(case, original, state):
    outcome = original.transaction_outcome
    assert outcome is not None and outcome.state == state and outcome.exit_complete
    # Observe the existing ack, without a repair acknowledgment in this assertion.
    slot = case.record.status
    assert slot.attempt is None and slot.acknowledgment == state
    assert case.acknowledgments[-1][:2] == (slot.acknowledged, state)
    return slot.acknowledged


@contextmanager
def _worker_action(action):
    loop, released, handles, failures = asyncio.get_running_loop(), Event(), [], []

    def on_loop():
        try:
            action()
        except BaseException as error:
            failures.append(error)
        finally:
            released.set()

    def pause():
        handles.append(loop.call_soon_threadsafe(on_loop))
        assert released.wait(WAIT_SECONDS), "worker action did not release"
        if failures:
            raise failures[0]

    try:
        yield pause
    finally:
        released.set()
        for handle in handles:
            handle.cancel()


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


def _writes(statements):
    return [sql for sql in statements if sql.startswith(("INSERT", "UPDATE", "DELETE"))]


@contextmanager
def _read_only(monkeypatch):
    with monkeypatch.context() as patch:
        for name in ("status_bind_transaction", "status_acknowledge", "status_retry"):
            patch.setattr(_OperationHandoff, name, _forbidden)
        patch.setattr(_WorkerFacet, "claim", _forbidden)
        patch.setattr(_WorkerFacet, "_record_candidate", _forbidden)
        patch.setattr(AsyncUnitOfWork, "commit", _forbidden)
        patch.setattr(SqlSearchStatusRepository, "start_in_uow", _forbidden)
        patch.setattr(SqlSearchStatusRepository, "transition_in_uow", _forbidden)
        yield patch


async def test_real_start_then_decision_originals_and_acknowledged_rows(
    database, route_clock, budget_evidence, monkeypatch
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        token, admitted_at = case.start, route_clock.now()
        assert token._admitted_at == admitted_at
        assert token._household_id == case.admission.household_id
        assert token._turn_id == case.admission.turn_id
        assert token._context_session_id == case.admission.context_session_id
        assert await _call(case, "start") is None
        _resolved(case, case.originals[0], "committed")
        await _assert_rows(database, case, "starting", 0)
        key = _cursor(case)[0]
        assert await _call(case, "decision") is None
        _resolved(case, case.originals[1], "committed")
        await _assert_rows(database, case, "deciding", 1)
        assert case.start is token and case.start._admitted_at == admitted_at
        assert _cursor(case)[0] == key and key.admission_sequence == 1
        assert len(case.originals) == 2
        assert case.originals[0] is not case.originals[1]
        assert case.originals[0].transaction_outcome.transaction_id != (
            case.originals[1].transaction_outcome.transaction_id
        )
        assert case.callback_results == [None, None]
        assert [item[1] for item in case.acknowledgments] == ["committed", "committed"]


@pytest.mark.parametrize("failure_at", ("authority", "start", "decision"))
async def test_public_decide_orders_real_shells_and_preserves_failed_close(
    database, route_clock, budget_evidence, monkeypatch, failure_at
):
    async with _case(database, route_clock, budget_evidence, monkeypatch, begin=False) as case:
        events, authority_calls = [], []
        primary = _AuthorityStop() if failure_at == "authority" else _Primary()
        start = workflow_module.ControlledSearchWorkflow._start_status
        decision = workflow_module.ControlledSearchWorkflow._enter_decision
        run = AsyncUnitOfWork.run_sync
        prepare_authority = case.workflow._authority_provider.prepare
        fail = False

        async def starting(workflow, record, *, ownership):
            nonlocal fail
            fail = failure_at == "start"
            result = await start(workflow, record, ownership=ownership)
            _resolved(case, case.originals[-1], "committed")
            events.append("start_ack")
            return result

        async def deciding(workflow, record):
            nonlocal fail
            fail = failure_at == "decision"
            result = await decision(workflow, record)
            _resolved(case, case.originals[-1], "committed")
            events.append("decision_ack")
            return result

        async def before_worker(original, callback):
            if fail:
                raise primary
            return await run(original, callback)

        async def authority(**kwargs):
            authority_calls.append(kwargs)
            assert events == ["start_ack", "decision_ack"]
            assert all(value.transaction_outcome.exit_complete for value in case.originals)
            events.append("authority")
            await prepare_authority(**kwargs)
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(workflow_module.ControlledSearchWorkflow, "_start_status", starting)
            patch.setattr(workflow_module.ControlledSearchWorkflow, "_enter_decision", deciding)
            patch.setattr(AsyncUnitOfWork, "run_sync", before_worker)
            patch.setattr(case.workflow._authority_provider, "prepare", authority)
            with pytest.raises(type(primary)) as caught:
                await _call(case, "decide")
            assert caught.value is primary
        assert len(authority_calls) == (1 if failure_at == "authority" else 0)
        assert len(case.originals) == (1 if failure_at == "start" else 2)
        assert case.record.closing and not case.record.status.retired
        assert case.record.status.cursor is None or not case.record.status.cursor.cleanup_complete
        # Actual failed() and actual failing resource cleanup were not replaced.
        assert case.record.phase == "CLEANUP_FAILED"
        with pytest.raises(RuntimeError, match="^operation_coverage_unproven$"):
            case.handoff.begin(case.admission.turn_id)
        if failure_at != "authority":
            assert case.record.status.acknowledgment == "rolled_back"


@pytest.mark.parametrize("path", ("start", "decision"))
@pytest.mark.parametrize(
    "fault", ("before_worker", "source_cas", "cancel_candidate", "lost_commit", "cancel_commit")
)
async def test_write_faults_use_actual_original_candidate_and_ack(
    database, route_clock, budget_evidence, monkeypatch, path, fault
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _prepare(case, path)
        before, prior = await _snapshot(database), _cursor(case)
        count = len(case.originals)
        commit, execute = AsyncUnitOfWork.commit, Connection.exec_driver_sql
        method = "start_in_uow" if path == "start" else "transition_in_uow"
        source = getattr(SqlSearchStatusRepository, method)
        primary, task, source_hits = _Primary(), asyncio.current_task(), []

        async def preworker(original, callback):
            raise primary

        async def committed(original):
            await commit(original)
            if fault == "cancel_commit":
                raise asyncio.CancelledError("committed delivery cancellation")
            raise primary

        def sql_failure(connection, statement, *args, **kwargs):
            if path == "start" and statement.startswith("INSERT INTO search_status_current "):
                source_hits.append("insert")
                statement = statement.replace(
                    "INSERT INTO search_status_current ",
                    "INSERT INTO absent_status_shell_table ",
                    1,
                )
            elif path == "decision" and statement.startswith(
                "UPDATE search_status_current SET phase="
            ):
                source_hits.append("cas")
                statement += " AND 0=1"
            return execute(connection, statement, *args, **kwargs)

        with _worker_action(lambda: task.cancel("workflow candidate cancellation")) as pause:

            def candidate(repository, tx, **kwargs):
                result = source(repository, tx, **kwargs)
                pause()
                return result

            with monkeypatch.context() as patch:
                if fault == "before_worker":
                    patch.setattr(AsyncUnitOfWork, "run_sync", preworker)
                elif fault == "source_cas":
                    patch.setattr(Connection, "exec_driver_sql", sql_failure)
                elif fault == "cancel_candidate":
                    patch.setattr(SqlSearchStatusRepository, method, candidate)
                else:
                    patch.setattr(AsyncUnitOfWork, "commit", committed)
                expected = (
                    asyncio.CancelledError
                    if fault in {"cancel_candidate", "cancel_commit"}
                    else (DBAPIError if path == "start" else SearchStatusWriteConflict)
                    if fault == "source_cas"
                    else _Primary
                )
                with pytest.raises(expected) as caught:
                    await _call(case, path)
                if fault in {"before_worker", "lost_commit"}:
                    assert caught.value is primary
        assert len(case.originals) == count + 1
        state = "committed" if fault in {"lost_commit", "cancel_commit"} else "rolled_back"
        token = _resolved(case, case.originals[-1], state)
        assert not database.factory._transaction_lock.locked()
        if fault == "source_cas":
            assert source_hits == (["insert"] if path == "start" else ["cas"])
        if state == "rolled_back":
            assert await _snapshot(database) == before and _cursor(case) == prior
            # No implicit second attempt; explicit retry is an owner-only action.
            assert len(case.originals) == count + 1
            with pytest.raises(PermissionError):
                case.handoff.status_mutation(
                    case.record, event="decision_entered", sources=_SourceIds()
                )
            if path == "start":
                assert token is case.start
                case.handoff.status_retry(case.record, token)
                assert await _call(case, "start") is None
                assert case.record.status.acknowledged is token
                await _assert_rows(database, case, "starting", 0)
        else:
            await _assert_rows(
                database,
                case,
                "starting" if path == "start" else "deciding",
                0 if path == "start" else 1,
            )


@pytest.mark.parametrize("path", ("start", "decision", "read"))
async def test_partial_entry_native_close_recovers_same_original_before_primary(
    database, route_clock, budget_evidence, monkeypatch, path
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _prepare(case, path)
        before, prior, count = await _snapshot(database), _cursor(case), len(case.originals)
        enter, close_connection, close = (
            UnitOfWork.__enter__,
            Connection.close,
            AsyncUnitOfWork.aclose,
        )
        primary, entered, attempts, recovered = _Primary(), [], [], []
        task = asyncio.current_task()
        ack_count = len(case.acknowledgments)

        def entry(unit):
            enter(unit)
            assert unit.active and unit.connection is not None
            entered.append(unit)
            raise primary

        def close_once(connection):
            assert connection is entered[0].connection
            attempts.append(connection)
            if len(attempts) == 1:
                raise _Secondary()
            return close_connection(connection)

        async def recovery(original):
            assert asyncio.current_task() is task and original is case.originals[count]
            assert original._sync is entered[0]
            assert not original.transaction_outcome.exit_complete
            await close(original)
            recovered.append(original)
            assert original.transaction_outcome.exit_complete

        with monkeypatch.context() as patch:
            patch.setattr(UnitOfWork, "__enter__", entry)
            patch.setattr(Connection, "close", close_once)
            patch.setattr(AsyncUnitOfWork, "aclose", recovery)
            for name in ("__aexit__", "run_sync", "commit"):
                patch.setattr(AsyncUnitOfWork, name, _forbidden)
            for name in ("status_bind_transaction", "status_acknowledge"):
                patch.setattr(_OperationHandoff, name, _forbidden)
            patch.setattr(_WorkerFacet, "claim", _forbidden)
            with pytest.raises(_Primary) as caught:
                await _call(case, path)
            assert caught.value is primary
            assert recovered == [case.originals[count]] and len(attempts) == 2
            assert case.originals[count]._sync is None
            assert not database.factory._transaction_lock.locked()
        assert len(case.acknowledgments) == ack_count
        assert await _snapshot(database) == before and _cursor(case) == prior
        if path != "read":
            token = case.record.status.attempt.permit
            assert case.handoff.status_acknowledge(case.record, token) == "unclaimed"
            with pytest.raises(PermissionError):
                case.handoff.status_retry(case.record, token)


@pytest.mark.parametrize("path", ("start", "decision"))
@pytest.mark.parametrize("secondary", ("exit", "ack", "incomplete"))
@pytest.mark.parametrize("kind", ("failure", "cancel"))
async def test_primary_survives_secondary_faults_opaquely(
    database, route_clock, budget_evidence, monkeypatch, path, secondary, kind
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _prepare(case, path)
        before, prior = await _snapshot(database), _cursor(case)
        primary = asyncio.CancelledError("primary cancellation") if kind == "cancel" else _Primary()
        run, exit_uow = AsyncUnitOfWork.run_sync, AsyncUnitOfWork.__aexit__
        close, task, recoveries = AsyncUnitOfWork.aclose, asyncio.current_task(), []

        async def lost_result(original, callback):
            await run(original, callback)
            raise primary

        async def exit_failure(original, *args):
            await exit_uow(original, *args)
            raise _Secondary()

        def secondary_failure(*args, **kwargs):
            raise _Secondary()

        async def recovery(original):
            assert asyncio.current_task() is task and original is case.originals[-1]
            recoveries.append(original)
            return await close(original)

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "run_sync", lost_result)
            if secondary == "exit":
                patch.setattr(AsyncUnitOfWork, "__aexit__", exit_failure)
            elif secondary == "ack":
                patch.setattr(_OperationHandoff, "status_acknowledge", secondary_failure)
            else:
                patch.setattr(Connection, "close", secondary_failure)
                patch.setattr(AsyncUnitOfWork, "aclose", recovery)
            with pytest.raises(type(primary)) as caught:
                await _call(case, path)
            assert caught.value is primary
            assert getattr(primary, "__notes__", ())
            original = case.originals[-1]
            assert original.transaction_outcome.state == "rolled_back"
            if secondary == "incomplete":
                assert recoveries and not original.transaction_outcome.exit_complete
                assert database.factory._transaction_lock.locked()
            if secondary != "exit":
                token = case.record.status.attempt.permit
                with pytest.raises(PermissionError):
                    case.handoff.status_retry(case.record, token)
                assert _cursor(case) == prior
        if secondary == "incomplete":
            await original.aclose()
        if secondary != "exit":
            # Explicit resolution belongs to this test, never its finalizer.
            assert case.handoff.status_acknowledge(case.record, token) == "rolled_back"
        _resolved(case, original, "rolled_back")
        assert await _snapshot(database) == before and _cursor(case) == prior


@pytest.mark.parametrize("path", ("start", "decision"))
@pytest.mark.parametrize("fault", ("unknown", "incomplete_commit"))
async def test_unknown_or_incomplete_commit_stays_fenced(
    database, route_clock, budget_evidence, monkeypatch, path, fault
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _prepare(case, path)
        prior = _cursor(case)
        commit, primary = Connection.commit, _Primary()

        def ambiguous(connection):
            commit(connection)
            raise primary

        def incomplete(connection):
            raise _Secondary()

        with monkeypatch.context() as patch:
            patch.setattr(
                Connection,
                "commit" if fault == "unknown" else "close",
                ambiguous if fault == "unknown" else incomplete,
            )
            with pytest.raises(_Primary if fault == "unknown" else _Secondary):
                await _call(case, path)
            original = case.originals[-1]
            assert original.transaction_outcome.state == (
                "unknown" if fault == "unknown" else "committed"
            )
            assert original.transaction_outcome.exit_complete == (fault == "unknown")
            token = case.record.status.attempt.permit
            assert case.handoff.status_acknowledge(case.record, token) == "unresolved"
            assert _cursor(case) == prior
            with pytest.raises(PermissionError):
                case.handoff.status_retry(case.record, token)
            with pytest.raises(PermissionError):
                case.handoff.status_mutation(
                    case.record, event="decision_entered", sources=_SourceIds()
                )
            with pytest.raises(PermissionError):
                await _call(case, "read")
        if fault == "incomplete_commit":
            await original.aclose()
            assert case.handoff.status_acknowledge(case.record, token) == "committed"
        else:
            # Actual driver success plus delivery loss is UNKNOWN; no SQL inference.
            assert case.record.status.attempt.original is original


@pytest.mark.parametrize("later_decision", (False, True))
async def test_read_shell_checks_original_admission_around_full_read_exit(
    database, route_clock, budget_evidence, monkeypatch, later_decision
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _call(case, "start")
        if later_decision:
            await _call(case, "decision")
            assert case.record.status.acknowledged is not case.start
        before, prior, count = await _snapshot(database), _cursor(case), len(case.originals)
        lookup = _OperationHandoff._status_committed_start
        verify = SqlSearchStatusRepository.verify_started_in_uow
        events = []

        def owner_lookup(handoff, record, permit):
            result = lookup(handoff, record, permit)
            assert permit is case.start
            if events:
                assert case.originals[-1].transaction_outcome.exit_complete
            events.append("owner")
            return result

        def verified(repository, tx, **kwargs):
            assert events == ["owner"]
            assert kwargs == dict(
                key=prior[0],
                household_id=case.start._household_id,
                operation_id=case.start._operation_id,
                turn_id=case.start._turn_id,
                context_session_id=case.start._context_session_id,
                admitted_at=case.start._admitted_at,
            )
            result = verify(repository, tx, **kwargs)
            events.append("read")
            return result

        with _read_only(monkeypatch) as patch, _sql(database) as statements:
            patch.setattr(_OperationHandoff, "_status_committed_start", owner_lookup)
            patch.setattr(SqlSearchStatusRepository, "verify_started_in_uow", verified)
            assert await _call(case, "read") is None
        assert events == ["owner", "read", "owner"]
        assert len(case.originals) == count + 1
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(case) == prior


@pytest.mark.parametrize(
    "fault",
    ("sql_read", "cancel", "cancel_exit", "partial_exit", "close_in_read", "close_after_exit"),
)
async def test_read_faults_and_owner_closure_never_repair_or_mutate(
    database, route_clock, budget_evidence, monkeypatch, fault
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _call(case, "start")
        before, prior = await _snapshot(database), _cursor(case)
        verify, exit_uow, execute = (
            SqlSearchStatusRepository.verify_started_in_uow,
            AsyncUnitOfWork.__aexit__,
            Connection.exec_driver_sql,
        )
        task, reads, closes, cancellations = asyncio.current_task(), [], [], []
        run = AsyncUnitOfWork.run_sync

        async def observe_cancellation(original, callback):
            try:
                return await run(original, callback)
            except asyncio.CancelledError as error:
                cancellations.append(error)
                raise

        def close_owner():
            closes.append(case.handoff._request(case.record, "cancel"))

        def action():
            if fault in {"cancel", "cancel_exit"}:
                task.cancel("read cancellation")
            else:
                close_owner()

        with _worker_action(action) as pause:

            def verified(repository, tx, **kwargs):
                result = verify(repository, tx, **kwargs)
                reads.append(True)
                if fault in {"cancel", "cancel_exit", "close_in_read"}:
                    pause()
                return result

            def read_failure(connection, statement, *args, **kwargs):
                if statement.startswith("SELECT") and "search_status_current" in statement:
                    statement = statement.replace(
                        "search_status_current", "absent_status_shell_table"
                    )
                return execute(connection, statement, *args, **kwargs)

            async def exiting(original, *args):
                result = await exit_uow(original, *args)
                close_owner()
                return result

            close_connection, attempts = Connection.close, []

            def close_once(connection):
                attempts.append(connection)
                if len(attempts) == 1:
                    raise _Secondary()
                return close_connection(connection)

            with _read_only(monkeypatch) as patch, _sql(database) as statements:
                patch.setattr(SqlSearchStatusRepository, "verify_started_in_uow", verified)
                patch.setattr(AsyncUnitOfWork, "run_sync", observe_cancellation)
                if fault == "sql_read":
                    patch.setattr(Connection, "exec_driver_sql", read_failure)
                elif fault in {"partial_exit", "cancel_exit"}:
                    patch.setattr(Connection, "close", close_once)
                elif fault == "close_after_exit":
                    patch.setattr(AsyncUnitOfWork, "__aexit__", exiting)
                expected = (
                    SearchStatusSourceUnavailable
                    if fault == "sql_read"
                    else asyncio.CancelledError
                    if fault in {"cancel", "cancel_exit"}
                    else _Secondary
                    if fault == "partial_exit"
                    else _SearchOperationClosed
                )
                with pytest.raises(expected) as caught:
                    await _call(case, "read")
                if fault in {"cancel", "cancel_exit"}:
                    assert cancellations == [caught.value]
                assert case.originals[-1].transaction_outcome.exit_complete
                assert not database.factory._transaction_lock.locked()
                assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(case) == prior
        if fault.startswith("close_"):
            assert closes and case.record.closing
            assert not case.record.status.retired
        if fault in {"partial_exit", "cancel_exit"}:
            assert len(attempts) == 2


@pytest.mark.parametrize("path", ("start", "decision", "read"))
async def test_entry_before_begin_is_unclaimed_never_rollback_proof(
    database, route_clock, budget_evidence, monkeypatch, path
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _prepare(case, path)
        before, prior = await _snapshot(database), _cursor(case)
        primary, ack_count = _Primary(), len(case.acknowledgments)

        def fail_connect(*args, **kwargs):
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(Engine, "connect", fail_connect)
            patch.setattr(AsyncUnitOfWork, "__aexit__", _forbidden)
            patch.setattr(AsyncUnitOfWork, "run_sync", _forbidden)
            patch.setattr(_OperationHandoff, "status_bind_transaction", _forbidden)
            patch.setattr(_OperationHandoff, "status_acknowledge", _forbidden)
            patch.setattr(_WorkerFacet, "claim", _forbidden)
            with pytest.raises(_Primary) as caught:
                await _call(case, path)
            assert caught.value is primary
            assert case.originals[-1].transaction_outcome.exit_complete
            assert not database.factory._transaction_lock.locked()
        assert len(case.acknowledgments) == ack_count
        assert await _snapshot(database) == before and _cursor(case) == prior
        if path != "read":
            token = case.record.status.attempt.permit
            assert case.handoff.status_acknowledge(case.record, token) == "unclaimed"
            with pytest.raises(PermissionError):
                case.handoff.status_retry(case.record, token)


@pytest.mark.parametrize("path", ("start", "decision", "read"))
async def test_cross_task_record_possession_cannot_run_real_shell(
    database, route_clock, budget_evidence, monkeypatch, path
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _prepare(case, path)
        before, prior = await _snapshot(database), _cursor(case)

        async def foreign():
            # Invoke the genuine producer directly: no private task-owner swapping.
            if path == "start":
                await case.workflow._start_status(case.record, ownership=case.start)
            elif path == "decision":
                await case.workflow._enter_decision(case.record)
            else:
                await case.workflow._read_committed_start(case.record, ownership=case.start)

        task = asyncio.create_task(foreign())
        try:
            done, pending = await asyncio.wait((task,), timeout=WAIT_SECONDS)
            assert done == {task} and not pending
            with pytest.raises(PermissionError):
                task.result()
        finally:
            if not task.done():
                task.cancel()
            done, pending = await asyncio.wait((task,), timeout=WAIT_SECONDS)
            assert done == {task} and not pending
            if not task.cancelled():
                task.exception()
        assert await _snapshot(database) == before and _cursor(case) == prior
