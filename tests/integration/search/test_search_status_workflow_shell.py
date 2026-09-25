"""Real increment-A workflow producers and native original failure boundaries.

Positive start/decision status comes only from actual workflow/repository shells.
Resource ports deliberately fail; lifetime teardown supplies no durable proof.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager, suppress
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
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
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

from tests.fixtures.search_subject_capture import (
    close_search_subject_capture,
    prepare_existing_search_subject_capture,
    prepare_search_subject_capture,
)
from tests.integration.search import test_controlled_search_workflow_composition as ports
from tests.integration.search.test_search_existing_subject_capture_fixture import _capture_inputs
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
    capture: object | None = None
    cleanups: list = field(default_factory=list)
    primary: BaseException | None = None
    lifetime_errors: list = field(default_factory=list)
    authority_originals: list = field(default_factory=list)
    observing_authority: bool = False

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


class _CapturedAuthorityObservation:
    """Synthetic observation only; never a SearchTurnAuthorityContext."""

    def __init__(self):
        self.capture = None

    async def prepare(self, *, turn_id, provider_context):
        assert self.capture is not None
        assert turn_id == self.capture.admission.turn_id
        assert provider_context is self.capture.context
        return None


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
async def _case(
    database, route_clock, budget_evidence, monkeypatch, *, begin=True, existing_adult=None
):
    owner_task = asyncio.current_task()
    if existing_adult is None:
        admission = SessionAdmission(
            ports.HOUSEHOLD_ID,
            ports.TURN_ID,
            context_session_id=ports.SESSION_ID,
            one_turn_context=False,
        )
        operations = PrivacyOperationTracker(None)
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
    else:
        seed, admission = existing_adult
        assert seed.database is database and seed.clock is route_clock
        assert seed.evidence is budget_evidence
        assert seed.workflow._handoff.current is None
        bridge, operations, repository = seed.bridge, seed.tracker, seed.repository
        assert bridge._slot is None and bridge._subject_preparation is None
        assert bridge._subject_source is None
        assert operations.authority is seed.privacy
        seed.privacy.require_open()
    case = _Case(None, bridge, repository, admission)
    # Choose the capture source before preparing any context or binding a source.
    if existing_adult is None:
        capture = await prepare_search_subject_capture(
            database=database,
            clock=route_clock,
            bridge=bridge,
            tracker=operations,
            admission=admission,
            originals=case.originals,
        )
    else:
        capture = await prepare_existing_search_subject_capture(
            **_capture_inputs(seed, admission, case.originals)
        )
    case.capture = capture
    case.admission = admission = capture.admission
    primary = None
    first_cleanup_error = None

    def retain_error(error):
        nonlocal first_cleanup_error
        if first_cleanup_error is None:
            first_cleanup_error = error
        if not any(item is error for item in case.lifetime_errors):
            case.lifetime_errors.append(error)
        if not any(item is error for item in database.additional_cleanup_errors):
            database.additional_cleanup_errors.append(error)
        note_target = primary if primary is not None else case.primary
        if note_target is None and first_cleanup_error is not error:
            note_target = first_cleanup_error
        if note_target is not None and note_target is not error:
            with suppress(BaseException):
                BaseException.add_note(
                    note_target,
                    f"Search shell lifetime failure retained: {type(error).__name__}",
                )

    try:
        resources, events = _UnavailableResources(), []
        if existing_adult is None:
            authority = _CapturedAuthorityObservation()
            authority.capture = capture
        else:
            authority = capture.source
            assert type(authority) is _ProductionSearchTurnAuthorityProvider
        workflow = workflow_module.ControlledSearchWorkflow(
            operations=operations,
            resolve_admission=lambda turn: (
                capture.sessions.active if turn == capture.admission.turn_id else None
            ),
            authority_provider=authority,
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
        case.workflow = workflow
        assert asyncio.current_task() is owner_task
        assert capture.context is not None and capture.admission == admission
        assert capture.sessions.active is capture.admission
        assert capture.sessions._coordinator.operations is operations
        assert workflow._uow_factory is database.factory
        assert workflow._status_repository is repository
        assert workflow._handoff.status is bridge
        if existing_adult is None:
            # Actual installer; never include this setup transaction among the
            # shell originals whose counts/order/result quarantine are asserted.
            original = database.factory()
            capture.setup_originals.append(original)
            async with original:
                await original.run_sync(repository.install_legacy_index_in_uow)
                await original.commit()
            assert original.terminal_release_complete
        make, run, acknowledge, request = (
            AsyncUnitOfWorkFactory.__call__,
            AsyncUnitOfWork.run_sync,
            _OperationHandoff.status_acknowledge,
            _OperationHandoff._request,
        )

        def observe_make(factory):
            original = make(factory)
            if factory is database.factory and (case.observing_authority or case.observing):
                assert asyncio.current_task() is owner_task
                assert type(original) is AsyncUnitOfWork
                if case.observing_authority:
                    case.authority_originals.append(original)
                    capture.setup_originals.append(original)
                else:
                    case.originals.append(original)
            return original

        async def observe_run(original, callback):
            result = await run(original, callback)
            if original in case.originals:
                case.callback_results.append(result)
                assert result is None
            return result

        def observe_ack(handoff, record, token):
            result = acknowledge(handoff, record, token)
            if handoff is case.handoff:
                case.acknowledgments.append((token, result, _cursor(case)))
            return result

        def observe_request(handoff, record, reason):
            cleanup = request(handoff, record, reason)
            if handoff is case.handoff:
                if not any(item is cleanup for item in case.cleanups):
                    case.cleanups.append(cleanup)
                task = cleanup.owner
                if task is not None and not any(
                    item is task for item in database.additional_cleanup_tasks
                ):
                    database.additional_cleanup_tasks.append(task)
            return cleanup

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
            patch.setattr(AsyncUnitOfWork, "run_sync", observe_run)
            patch.setattr(_OperationHandoff, "status_acknowledge", observe_ack)
            patch.setattr(_OperationHandoff, "_request", observe_request)
            if begin:
                try:
                    case.handoff.begin(admission.turn_id, provider_context=capture.context)
                finally:
                    capture.record = case.handoff.current
            yield case
    except BaseException as error:
        primary = error
        raise
    finally:
        case.observing = case.observing_authority = False
        capture.record = None if case.workflow is None else case.handoff.current
        # Each operation below is real drainage. Retain errors and proceed to
        # the actual capture close, preserving the first escaping primary.
        try:
            assert asyncio.current_task() is owner_task
        except BaseException as error:
            retain_error(error)
        else:
            for original in (*case.authority_originals, *case.originals):
                try:
                    await original.aclose()
                except BaseException as error:
                    retain_error(error)
            record = capture.record
            cleanup = None if record is None else record.cleanup
            if cleanup is not None:
                if not any(item is cleanup for item in case.cleanups):
                    case.cleanups.append(cleanup)
                if cleanup.owner is not None and not any(
                    task is cleanup.owner for task in database.additional_cleanup_tasks
                ):
                    database.additional_cleanup_tasks.append(cleanup.owner)
                try:
                    if record.lease is not None:
                        record.lease.suspend_body()
                        bridge._suspend(record.status)
                    signal = record.producer_quiescent
                    if signal is not None and not signal.done():
                        signal.set_result(None)
                except BaseException as error:
                    retain_error(error)
            for cleanup in case.cleanups:
                if cleanup.owner is None:
                    if cleanup.setup_error is not None:
                        retain_error(cleanup.setup_error)
                    continue
                try:
                    done, pending = await asyncio.wait((cleanup.owner,), timeout=WAIT_SECONDS)
                    if done != {cleanup.owner} or pending:
                        raise RuntimeError("search_shell_cleanup_owner_pending")
                    result = cleanup.owner.result()
                    if result.error is not None:
                        retain_error(result.error)
                except BaseException as error:
                    retain_error(error)
        try:
            # No primary argument: actually observe a close refusal, then keep
            # its exact exception alongside any earlier native cleanup error.
            await close_search_subject_capture(capture, record=capture.record)
        except BaseException as error:
            retain_error(error)
        if primary is None and first_cleanup_error is not None:
            raise first_cleanup_error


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
        return await case.workflow.decide(case.admission.turn_id, case.capture.context)
    finally:
        case.capture.record = case.handoff.current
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


async def test_public_decide_authority_failure_precedes_status_ownership(
    database, route_clock, budget_evidence, monkeypatch
):
    async with _case(database, route_clock, budget_evidence, monkeypatch, begin=False) as case:
        before = await _snapshot(database)
        capture, primary, calls = case.capture, _AuthorityStop(), []
        prepare = case.workflow._authority_provider.prepare

        async def authority(*, turn_id, provider_context):
            assert turn_id == case.admission.turn_id
            assert provider_context is capture.context
            assert case.handoff.current is None
            assert case.originals == case.acknowledgments == case.callback_results == []
            calls.append((turn_id, provider_context))
            assert await prepare(turn_id=turn_id, provider_context=provider_context) is None
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(case.workflow._authority_provider, "prepare", authority)
            patch.setattr(_OperationHandoff, "begin", _forbidden)
            patch.setattr(workflow_module.ControlledSearchWorkflow, "_start_status", _forbidden)
            patch.setattr(workflow_module.ControlledSearchWorkflow, "_enter_decision", _forbidden)
            patch.setattr(_OperationHandoff, "failed", _forbidden)
            with pytest.raises(_AuthorityStop) as caught:
                await _call(case, "decide")
        assert caught.value is primary
        case.primary = primary
        assert calls == [(case.admission.turn_id, capture.context)]
        assert case.handoff.current is capture.record is None
        assert case.originals == case.acknowledgments == case.callback_results == []
        assert case.cleanups == []
        assert case.bridge._slot is None and case.bridge._subject_preparation is None
        assert await _snapshot(database) == before
    assert capture.session_finished and capture.body_released
    assert capture.sessions.active is None
    assert capture.sessions.inflight_operation_count == 0
    assert capture.finish_task is not None and capture.finish_task.done()
    assert capture.finish_task.result() is None
    assert capture.cleanup_errors == database.additional_cleanup_errors == []
    assert database.additional_cleanup_tasks == [capture.finish_task]


async def _public_write_failure_oracle(database, case, monkeypatch, *, seed, cloud, failure_at):
    assert failure_at in {"start", "decision"}
    capture, source = case.capture, case.capture.source
    assert type(source) is _ProductionSearchTurnAuthorityProvider
    assert case.workflow._authority_provider is source is case.bridge._subject_source
    assert source._sessions is capture.sessions
    assert source._uow_factory is database.factory
    assert source._profiles is seed.identity_services.profiles
    assert source._consent_evidence is seed.identity_services.consent_evidence
    assert source._privacy_authority is seed.privacy is capture.source_privacy
    assert capture.tracker is seed.tracker
    assert capture.tracker.authority is seed.privacy
    assert source._context_producer is capture.provider
    assert capture.record is case.handoff.current is None
    assert case.originals == case.authority_originals == []
    assert cloud.subject_id == capture.adult.id
    assert cloud.household_id == capture.admission.household_id
    assert cloud.id in capture.adult.current_consent_receipt_ids
    before = await _snapshot(database)
    primary, events, authorities, authority_calls = _Primary(), [], [], []
    case.primary = primary
    start = workflow_module.ControlledSearchWorkflow._start_status
    decision = workflow_module.ControlledSearchWorkflow._enter_decision
    run = AsyncUnitOfWork.run_sync
    prepare_authority = source.prepare
    fail = False

    async def authority(*, turn_id, provider_context):
        assert turn_id == case.admission.turn_id
        assert provider_context is capture.context
        assert case.handoff.current is None and case.bridge._slot is None
        assert case.originals == case.acknowledgments == case.callback_results == []
        assert events == []
        authority_calls.append((turn_id, provider_context))
        assert not case.observing_authority
        case.observing_authority = True
        try:
            result = await prepare_authority(turn_id=turn_id, provider_context=provider_context)
        finally:
            case.observing_authority = False
        assert type(result) is workflow_module.SearchTurnAuthorityContext
        assert result.subject_id == capture.subject.subject_id == cloud.subject_id
        assert result.household_id == cloud.household_id == case.admission.household_id
        assert result.turn_id == case.admission.turn_id
        assert result.session_id == case.admission.context_session_id
        assert result.profile_class is capture.adult.profile_class
        assert result.subject_authority_generation == capture.adult.authority_generation
        assert result.reasoning.consent_receipt_ids == (cloud.id,)
        assert result.reasoning.privacy_receipt_id == seed.privacy.receipt_id_for(
            result.privacy_generation
        )
        assert case.authority_originals
        assert all(item.terminal_release_complete for item in case.authority_originals)
        assert all(
            item.transaction_outcome.state == "rolled_back" for item in case.authority_originals
        )
        assert all(
            any(item is retained for retained in capture.setup_originals)
            for item in case.authority_originals
        )
        assert case.originals == case.acknowledgments == case.callback_results == []
        authorities.append(result)
        events.append("authority")
        return result

    async def starting(workflow, record, *, ownership):
        nonlocal fail
        assert workflow is case.workflow and record is case.record
        assert ownership is case.start and ownership._subject is capture.subject
        assert events == ["authority"] and len(authorities) == 1
        fail = failure_at == "start"
        result = await start(workflow, record, ownership=ownership)
        _resolved(case, case.originals[-1], "committed")
        events.append("start_ack")
        return result

    async def deciding(workflow, record):
        nonlocal fail
        assert workflow is case.workflow and record is case.record
        assert events == ["authority", "start_ack"]
        fail = failure_at == "decision"
        result = await decision(workflow, record)
        _resolved(case, case.originals[-1], "committed")
        events.append("decision_ack")
        return result

    async def before_worker(original, callback):
        if fail and any(item is original for item in case.originals):
            assert original is case.originals[-1]
            raise primary
        return await run(original, callback)

    with monkeypatch.context() as patch:
        patch.setattr(source, "prepare", authority)
        patch.setattr(workflow_module.ControlledSearchWorkflow, "_start_status", starting)
        patch.setattr(workflow_module.ControlledSearchWorkflow, "_enter_decision", deciding)
        patch.setattr(workflow_module.ControlledSearchWorkflow, "_decide", _forbidden)
        patch.setattr(AsyncUnitOfWork, "run_sync", before_worker)
        with pytest.raises(_Primary) as caught:
            await _call(case, "decide")
    assert caught.value is primary
    assert authority_calls == [(case.admission.turn_id, capture.context)]
    assert len(authorities) == 1
    assert events == (["authority"] if failure_at == "start" else ["authority", "start_ack"])
    assert len(case.originals) == (1 if failure_at == "start" else 2)
    assert case.callback_results == ([] if failure_at == "start" else [None])
    assert [item[1] for item in case.acknowledgments] == (
        ["rolled_back"] if failure_at == "start" else ["committed", "rolled_back"]
    )
    assert all(item.terminal_release_complete for item in case.originals)
    assert not any(
        shell_original is authority_original
        for shell_original in case.originals
        for authority_original in case.authority_originals
    )
    assert not database.factory._transaction_lock.locked()
    _resolved(case, case.originals[-1], "rolled_back")
    record = case.record
    assert capture.record is record
    assert record.closing and record.phase == "CLEANUP_FAILED"
    assert not record.status.retired
    assert record.status.cursor is None or not record.status.cursor.cleanup_complete
    assert record.status.acknowledgment == "rolled_back"
    assert len(case.cleanups) == 1
    cleanup = case.cleanups[0]
    assert cleanup.owner is not None and cleanup.owner.done()
    assert not cleanup.owner.cancelled()
    error = cleanup.owner.result().error
    assert type(error) is PermissionError
    assert str(error) == "full_lifecycle_prerequisite_missing"
    assert any(task is cleanup.owner for task in database.additional_cleanup_tasks)
    assert getattr(primary, "__notes__", ())
    with pytest.raises(RuntimeError, match="^operation_coverage_unproven$"):
        case.handoff.begin(case.admission.turn_id, provider_context=capture.context)
    if failure_at == "start":
        assert await _snapshot(database) == before
        assert _cursor(case) is None
    else:
        await _assert_rows(database, case, "starting", 0)
        assert case.originals[0].transaction_outcome.state == "committed"
        assert case.originals[0] is not case.originals[1]
        assert (
            case.originals[0].transaction_outcome.transaction_id
            != case.originals[1].transaction_outcome.transaction_id
        )
    return authorities[0], cleanup, error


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


async def _commit_fence_oracle(database, case, monkeypatch, *, path, fault):
    await _prepare(case, path)
    prior = _cursor(case)
    commit, primary = Connection.commit, _Primary()
    count = len(case.originals)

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
        with pytest.raises(_Primary if fault == "unknown" else _Secondary) as caught:
            await _call(case, path)
        case.primary = caught.value
        if fault == "unknown":
            assert caught.value is primary
        original = case.originals[-1]
        assert len(case.originals) == count + 1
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
        assert case.record.status.attempt.original is original
        assert original.terminal_release_complete
        assert len(case.originals) == count + 1
    return original, token, prior


@pytest.mark.parametrize("path", ("start", "decision"))
@pytest.mark.parametrize("fault", ("incomplete_commit",))
async def test_unknown_or_incomplete_commit_stays_fenced(
    database, route_clock, budget_evidence, monkeypatch, path, fault
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _commit_fence_oracle(database, case, monkeypatch, path=path, fault=fault)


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


async def _read_fault_oracle(database, case, monkeypatch, *, fault):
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
                statement = statement.replace("search_status_current", "absent_status_shell_table")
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
            case.primary = caught.value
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
    return before, prior, closes


@pytest.mark.parametrize("fault", ("sql_read", "cancel", "cancel_exit", "partial_exit"))
async def test_read_faults_and_owner_closure_never_repair_or_mutate(
    database, route_clock, budget_evidence, monkeypatch, fault
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _read_fault_oracle(database, case, monkeypatch, fault=fault)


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
