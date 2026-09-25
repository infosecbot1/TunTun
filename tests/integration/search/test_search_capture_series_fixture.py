"""Qualify bounded multi-turn subject capture before receipt activation."""

from __future__ import annotations

import sys
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.personalized_turn_context import ProviderTurnContext
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

from tests.fixtures import search_subject_capture as capture_fixture
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

__all__ = ["database", "route_clock"]
pytestmark = pytest.mark.asyncio


async def test_series_five_actual_capture_turns_share_roots_and_reject_sixth_before_sql(
    database, route_clock
):
    series_api = getattr(capture_fixture, "SearchCaptureSeries", None)
    assert callable(series_api), "SearchCaptureSeries API is required"
    series_custody = getattr(capture_fixture, "_CAPTURE_SERIES_CUSTODY", None)
    assert type(series_custody) is list, "SearchCaptureSeries custody is required"
    assert type(route_clock) is FakeClock

    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=route_clock)
    process_binding = _SearchProcessBinding(
        lease=database.process_lease,
        factory=database.factory,
        database=database.path,
        epoch=database.process_epoch,
    )
    bridge._configure_process_binding(process_binding)
    tracker = PrivacyOperationTracker(None)
    operation_originals = []
    custody_before = tuple(series_custody)
    series = series_api(
        database=database,
        clock=route_clock,
        bridge=bridge,
        tracker=tracker,
        originals=operation_originals,
    )

    assert tuple(series_custody) == (*custody_before, series)
    assert series.database is database and series.clock is route_clock
    assert series.bridge is bridge and series.tracker is tracker
    assert type(series.sessions) is SessionManager
    assert type(series.source) is _ProductionSearchTurnAuthorityProvider
    assert series.source._sessions is series.sessions
    assert series.source._uow_factory is database.factory
    assert series.source._status is bridge
    assert series.source._context_producer is series.provider
    assert series.provider._sessions is series.sessions
    assert series.provider._search_subjects is series.source
    assert series.sessions._coordinator.operations is tracker
    assert bridge._subject_source is series.source
    assert bridge._process_binding is process_binding
    assert process_binding._lease is database.process_lease
    assert process_binding._factory is database.factory
    assert process_binding._database == database.path
    assert process_binding._epoch == database.process_epoch
    assert database.factory._engine is database.engine
    engine, pool = database.engine, database.engine.pool
    sessions, provider, source = series.sessions, series.provider, series.source

    def require_stable_capture_roots():
        assert series.sessions is sessions
        assert series.provider is provider
        assert series.source is source
        assert bridge._subject_source is source
        assert source._sessions is sessions and source._context_producer is provider
        assert provider._sessions is sessions and provider._search_subjects is source

    finished_turns = []
    primary = None
    try:
        for _ in range(5):
            admission = SessionAdmission(
                household_id=uuid4(),
                turn_id=uuid4(),
                context_session_id=uuid4(),
                one_turn_context=False,
            )
            turn = await series.open_turn(admission)
            assert turn.admission == admission and series.current is turn
            assert series.sessions.active is turn.admission
            require_stable_capture_roots()
            assert series.sessions is series.source._sessions
            assert series.provider._sessions is series.sessions
            assert series.source._context_producer is series.provider
            assert series.tracker is tracker
            assert series.database.factory is database.factory
            assert database.factory._engine is engine
            assert database.engine is engine and database.engine.pool is pool
            assert database.process_lease is process_binding._lease
            assert bridge.process_epoch == process_binding._epoch == database.process_epoch

            context = await series.prepare_context(turn)
            require_stable_capture_roots()
            assert type(context) is ProviderTurnContext and turn.context is context
            assert turn.adult is not None and turn.adult.profile_class is ProfileClass.ADULT
            assert turn.subject is not None and turn.subject.subject_id == turn.adult.id
            assert turn.subject.household_id == admission.household_id
            assert turn.subject.turn_id == admission.turn_id
            assert turn.subject.context_session_id == admission.context_session_id
            assert turn.subject.subject_authority_generation == turn.adult.authority_generation
            assert turn.subject.profile_class is ProfileClass.ADULT
            assert turn.identity_calls == turn.projection_calls == 1
            assert bridge._subject_for_context(admission.turn_id, context) is turn.subject
            assert turn.record is None and bridge._slot is None

            await series.finish_turn(turn, record=None)
            require_stable_capture_roots()
            assert turn.session_finished and turn.body_released
            assert turn.finish_task is not None and turn.finish_task.done()
            assert not turn.finish_task.cancelled()
            assert turn.finish_task.exception() is None and turn.finish_task.result() is None
            assert any(
                retained is turn.finish_task for retained in database.additional_cleanup_tasks
            )
            assert series.sessions.active is None
            assert series.sessions.inflight_operation_count == 0
            assert bridge._subject_preparation is None and bridge._slot is None
            with pytest.raises(RuntimeError, match="^operation_unknown_turn$"):
                tracker.require_active_turn(
                    household_id=admission.household_id,
                    turn_id=admission.turn_id,
                )
            finished_turns.append(turn)

        assert len({turn.adult.id for turn in finished_turns}) == 5
        assert len({id(turn.context) for turn in finished_turns}) == 5
        assert len({id(turn.subject) for turn in finished_turns}) == 5
        assert len({turn.admission.turn_id for turn in finished_turns}) == 5
        assert len({turn.admission.context_session_id for turn in finished_turns}) == 5
        assert all(turn.record is None for turn in finished_turns)
        assert operation_originals == []

        before_sixth_sql = await _snapshot(database)
        before_sixth_tables = dict(before_sixth_sql)
        expected_generations = {
            (str(turn.adult.id), str(turn.adult.household_id)): turn.adult.authority_generation
            for turn in finished_turns
        }
        assert {
            (row[0], row[1]): row[9] for row in before_sixth_tables["subjects"]
        } == expected_generations
        assert before_sixth_tables["search_status_current"] == ()
        assert before_sixth_tables["search_status_route_index"] == ()
        assert before_sixth_tables["search_operation_subject_bindings"] == ()

        turns_before = tuple(series.turns)
        setup_originals_before = tuple(tuple(turn.setup_originals) for turn in series.turns)
        cleanup_tasks_before = tuple(database.additional_cleanup_tasks)
        sixth = SessionAdmission(
            household_id=uuid4(),
            turn_id=uuid4(),
            context_session_id=uuid4(),
            one_turn_context=False,
        )
        allocations, admissions = [], []
        make_original, open_session = AsyncUnitOfWorkFactory.__call__, SessionManager.open

        def observe_allocation(factory, *args, **kwargs):
            if factory is database.factory:
                allocations.append(factory)
            return make_original(factory, *args, **kwargs)

        async def observe_admission(manager, *args, **kwargs):
            if manager is sessions:
                admissions.append(manager)
            return await open_session(manager, *args, **kwargs)

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_allocation)
            patch.setattr(SessionManager, "open", observe_admission)
            with pytest.raises(RuntimeError, match="^search_capture_series_turn_limit$"):
                await series.open_turn(sixth)
        assert allocations == admissions == []
        require_stable_capture_roots()

        assert tuple(series.turns) == turns_before
        assert tuple(tuple(turn.setup_originals) for turn in series.turns) == (
            setup_originals_before
        )
        assert tuple(database.additional_cleanup_tasks) == cleanup_tasks_before
        assert series.sessions.active is None
        with pytest.raises(RuntimeError, match="^operation_unknown_turn$"):
            tracker.require_active_turn(
                household_id=sixth.household_id,
                turn_id=sixth.turn_id,
            )
        assert database.factory._active_owner is None
        assert not database.factory._transaction_lock.locked()
        assert not database.factory.terminal_cleanup_quarantined
        assert await _snapshot(database) == before_sixth_sql
        database.process_lease.require_held()
    except BaseException:
        primary = sys.exception()
        raise
    finally:
        await series.close(primary=primary)

    assert series.closed and tuple(series_custody) == custody_before
    assert database.additional_cleanup_errors == []
    # These are retained manager-lifetime tasks; no handoff/status owner existed.
    assert tuple(database.additional_cleanup_tasks) == tuple(
        turn.finish_task for turn in finished_turns
    )
    assert all(
        task is not None
        and task.done()
        and not task.cancelled()
        and task.exception() is None
        and task.result() is None
        for task in database.additional_cleanup_tasks
    )
    assert bridge._slot is None and bridge._subject_preparation is None
    assert operation_originals == []
    database.process_lease.require_held()
