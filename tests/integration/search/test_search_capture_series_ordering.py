"""Real series ordering denials preserve the current turn and predecessor."""

from __future__ import annotations

from contextlib import AsyncExitStack, asynccontextmanager, contextmanager
from copy import copy
from dataclasses import fields
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager

from tests.fixtures import search_subject_capture as support
from tests.fixtures.search_status_owned import _NoResources
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot_in_uow,
    database,
    route_clock,
)

__all__ = ["database", "route_clock"]
pytestmark = pytest.mark.asyncio


def _admission():
    return SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4(), one_turn_context=False)


@asynccontextmanager
async def _series(database, clock):
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    series = support.SearchCaptureSeries(
        database=database,
        clock=clock,
        bridge=bridge,
        tracker=PrivacyOperationTracker(None),
        originals=[],
    )
    primary = None
    try:
        yield series
    except BaseException as error:
        primary = error
        raise
    finally:
        await series.close(primary=primary)
    assert series.closed
    assert all(
        turn.session_finished
        and turn.finish_task is not None
        and turn.finish_task.done()
        and not turn.finish_task.cancelled()
        and turn.finish_task.result() is None
        and any(task is turn.finish_task for task in database.additional_cleanup_tasks)
        for turn in series.turns
    )


def _original(series):
    original = series.database.factory()
    series.originals.append(original)
    return original


async def _snapshot(series):
    # Test-owned observations use genuine originals retained before entry too.
    original = _original(series)
    async with original:
        rows = await original.run_sync(_snapshot_in_uow)
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.exit_complete
    assert original.transaction_outcome.state == "rolled_back"
    return rows


def _original_state(originals):
    return tuple(
        (
            id(original),
            original.terminal_release_complete,
            original.transaction_outcome.state,
            original.transaction_outcome.exit_complete,
        )
        for original in originals
    )


def _state(series):
    database, bridge = series.database, series.bridge
    return (
        tuple(id(item) for item in support._CAPTURE_SERIES_CUSTODY),
        id(series.current),
        series.closed,
        id(series.sessions),
        id(series.sessions.active),
        series.sessions.inflight_operation_count,
        id(series.provider),
        id(series.source),
        id(series.tracker),
        series.tracker._fault,
        id(bridge._subject_source),
        id(bridge._subject_preparation),
        id(bridge._slot),
        id(bridge._process_binding),
        id(database.factory),
        id(database.engine),
        id(database.engine.pool),
        id(database.process_lease),
        database.process_epoch,
        tuple(id(item) for item in database.additional_cleanup_tasks),
        tuple(id(item) for item in database.additional_cleanup_errors),
        _original_state(series.originals),
        tuple(_turn_state(turn) for turn in series.turns),
    )


def _turn_state(turn):
    return (
        id(turn),
        id(turn.admission),
        id(turn.adult),
        id(turn.context),
        id(turn.subject),
        id(turn.record),
        turn.opened,
        turn.body_released,
        turn.session_finished,
        id(turn.finish_task),
        id(turn.setup_error),
        tuple(id(error) for error in turn.cleanup_errors),
        turn.identity_calls,
        turn.projection_calls,
        _original_state(turn.setup_originals),
    )


@contextmanager
def _observe_work(database, *series):
    allocations, admissions = [], []
    make_original, open_session = AsyncUnitOfWorkFactory.__call__, SessionManager.open

    def observe_allocation(factory, *args, **kwargs):
        if factory is database.factory:
            allocations.append(factory)
        return make_original(factory, *args, **kwargs)

    async def observe_admission(manager, *args, **kwargs):
        if any(manager is item.sessions for item in series):
            admissions.append(manager)
        return await open_session(manager, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_allocation)
        patch.setattr(SessionManager, "open", observe_admission)
        yield allocations, admissions


@pytest.mark.parametrize("misuse", ("foreign", "copied", "finished"))
@pytest.mark.parametrize("operation", ("prepare", "finish"))
async def test_series_rejects_wrong_turn_without_mutating_either_owner(
    database, route_clock, misuse, operation
):
    custody_before = tuple(support._CAPTURE_SERIES_CUSTODY)
    async with AsyncExitStack() as stack:
        series = await stack.enter_async_context(_series(database, route_clock))
        turn = await series.open_turn(_admission())
        await series.prepare_context(turn)
        watched = [series]
        if misuse == "foreign":
            foreign = await stack.enter_async_context(_series(database, route_clock))
            rejected = await foreign.open_turn(_admission())
            await foreign.prepare_context(rejected)
            watched.append(foreign)
        elif misuse == "copied":
            rejected = copy(turn)
            assert rejected is not turn and rejected.context is turn.context
        else:
            assert misuse == "finished"
            await series.finish_turn(turn, record=None)
            rejected = turn
            assert rejected.session_finished and series.current is turn

        rows = await _snapshot(series)
        states = tuple(_state(item) for item in watched)
        rejected_before = _turn_state(rejected)
        with (
            _observe_work(database, *watched) as (allocations, admissions),
            pytest.raises(RuntimeError) as caught,
        ):
            if operation == "prepare":
                await series.prepare_context(rejected)
            else:
                assert operation == "finish"
                await series.finish_turn(rejected, record=rejected.record)
        assert type(caught.value) is RuntimeError
        assert caught.value.args == ("search_capture_series_wrong_or_closed_turn",)
        assert allocations == admissions == []
        assert tuple(_state(item) for item in watched) == states
        assert _turn_state(rejected) == rejected_before
        assert await _snapshot(series) == rows
        assert database.additional_cleanup_errors == []
        database.process_lease.require_held()

    assert tuple(support._CAPTURE_SERIES_CUSTODY) == custody_before
    assert database.additional_cleanup_errors == []


async def test_series_predecessor_prepare_refusal_preserves_slot_permit_source_and_sql(
    database, route_clock
):
    custody_before = tuple(support._CAPTURE_SERIES_CUSTODY)
    async with _series(database, route_clock) as series:
        bridge = series.bridge
        evidence = BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", route_clock)
        repository = SqlSearchStatusRepository(
            budget_evidence=evidence, clock=route_clock, status=bridge._worker_facet()
        )

        def resolve(turn_id):
            admission = series.sessions.active
            assert admission is not None and admission.turn_id == turn_id
            return admission

        handoff = _OperationHandoff(
            series.tracker,
            resolve,
            _NoResources(),
            _NoResources(),
            status=bridge,
            uow_factory=lambda: _original(series),
            status_repository=repository,
        )
        previous = await series.open_turn(_admission())
        await series.prepare_context(previous)
        record = handoff.begin(previous.admission.turn_id, provider_context=previous.context)
        previous.record = record
        permit = handoff.status_start(record)
        slot = record.status
        assert slot is not None and slot.start is permit and not slot.retired

        # Finish the real lifetime only. No durable status completion is claimed.
        await series.finish_turn(previous, record=record)
        assert previous.finish_task is not None and previous.finish_task.done()
        assert previous.finish_task.result() is None and previous.session_finished
        assert not slot.retired and slot.start is permit
        replacement = await series.open_turn(_admission())
        assert replacement.context is None and replacement.subject is None
        rows = await _snapshot(series)
        before = _state(series)
        cursor, attempt, finish_permit = slot.cursor, slot.attempt, slot.finish_permit
        source, preparation = bridge._subject_source, bridge._subject_preparation
        original_identities = tuple(series.originals)
        slot_fields = tuple((field.name, id(getattr(slot, field.name))) for field in fields(slot))

        with (
            _observe_work(database, series) as (allocations, admissions),
            pytest.raises(PermissionError) as caught,
        ):
            await series.prepare_context(replacement)
        assert type(caught.value) is PermissionError
        assert caught.value.args == ("search_capture_series_predecessor_pending",)
        assert allocations == admissions == []
        assert _state(series) == before
        assert tuple(series.originals) == original_identities
        assert tuple((field.name, id(getattr(slot, field.name))) for field in fields(slot)) == (
            slot_fields
        )
        assert handoff.current is record and record.status is slot and bridge._slot is slot
        assert slot.start is permit and slot.cursor is cursor and slot.attempt is attempt
        assert slot.finish_permit is finish_permit and not slot.retired
        assert bridge._subject_source is source is series.source
        assert bridge._subject_preparation is preparation
        assert replacement.context is None and replacement.subject is None
        assert replacement.setup_error is None and replacement.cleanup_errors == []
        assert replacement.identity_calls == replacement.projection_calls == 0
        assert await _snapshot(series) == rows
        assert database.additional_cleanup_errors == []
        database.process_lease.require_held()

    assert series.closed and tuple(support._CAPTURE_SERIES_CUSTODY) == custody_before
    assert database.additional_cleanup_errors == []
    assert bridge._slot is slot and not slot.retired and slot.start is permit
