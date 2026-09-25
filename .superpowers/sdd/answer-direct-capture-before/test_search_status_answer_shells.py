"""Actual B2/C lexical shells with genuine authorization and finance sources."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import timedelta

import pytest
from sqlalchemy.engine import Connection, Engine
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.search_status_repository import (
    SearchStatusWriteConflict,
    SqlSearchStatusRepository,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.search.operation_handoff import _OperationHandoff, _SearchOperationClosed
from tuntun_core.services.search.receipts import ControlledSearchReceiptStore
from tuntun_core.services.search.status_writes import _WorkerFacet
from tuntun_core.services.search.two_pass import TwoPassSearchOrchestrator
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch

from tests.fixtures.search_answer_path import _provider_context, answer_fixture
from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_openai_search_adapter import provider_response
from tests.integration.search.test_search_status_answer_path import _ReceiptFactory
from tests.integration.search.test_search_status_budget_shell import _worker_loop_action
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_receipt_signing import _draft, _prepare
from tests.integration.search.test_search_status_validation_transitions import _attempt

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]

_WRITES = ("first_pass", "validation", "receipt")
_READS = ("validation_read", "preparation", "committed_read")
_PATHS = _WRITES + _READS


class _Primary(RuntimeError):
    def add_note(self, note):
        raise AssertionError("must use opaque built-in notes")


class _Secondary(RuntimeError):
    pass


def _forbidden(*args, **kwargs):
    raise AssertionError("unexpected authority/native operation")


@asynccontextmanager
async def _observed_answer_fixture(database, clock, catalog, evidence, *, invoke, subject_mode):
    captured = None
    primary = None
    with pytest.MonkeyPatch.context() as patch:
        try:
            async with answer_fixture(
                database,
                clock,
                catalog,
                evidence,
                invoke=invoke,
                orchestrators=lambda f: _ReceiptFactory(f, "answer"),
                subject_mode=subject_mode,
            ) as f:
                if subject_mode == "captured":
                    captured = f
                    f.capture_originals = f.originals
                    f.capture_entries = []
                    f.capture_cleanups = []
                    f.capture_observation_complete = False
                    f.capture_observation_error = None
                    try:
                        _observe_answer_capture(f, patch)
                    except BaseException as error:
                        f.capture_observation_error = error
                        _retain_answer_capture_error(f, error)
                        raise
                    f.capture_observation_complete = True
                yield f
        except BaseException as error:
            primary = error
            raise
        finally:
            if captured is not None:
                try:
                    _check_answer_capture(captured)
                except BaseException as error:
                    _retain_answer_capture_error(captured, error)
                    if primary is None:
                        raise
                    with suppress(BaseException):
                        BaseException.add_note(
                            primary, f"Answer original custody retained: {type(error).__name__}"
                        )


def _retain_answer_capture_error(f, error):
    if not any(item is error for item in f.database.additional_cleanup_errors):
        f.database.additional_cleanup_errors.append(error)


def _observe_answer_capture(f, patch):
    capture = f.capture
    assert capture is not None and f.originals is capture.originals
    assert f.provider_context is capture.context and f.subject is capture.subject
    assert f.sessions is capture.sessions and f.sessions.active is f.admission
    assert f.tracker is capture.tracker and f.adult is capture.adult
    assert f.bridge._subject_source is capture.source
    assert capture.source._uow_factory is f.database.factory
    make, enter, request = (
        AsyncUnitOfWorkFactory.__call__,
        AsyncUnitOfWork.__aenter__,
        _OperationHandoff._request,
    )

    def observe_make(factory):
        original = make(factory)
        if factory is f.database.factory:
            try:
                assert not any(item is original for item in f.capture_originals)
                assert not any(item is original for item in capture.setup_originals)
                f.capture_originals.append(original)
            except BaseException as error:
                _retain_answer_capture_error(f, error)
                raise
        return original

    async def observe_enter(original):
        if original._transaction_lock is f.database.factory._transaction_lock:
            try:
                assert sum(item is original for item in f.capture_originals) == 1
                assert not any(item is original for item in f.capture_entries)
                f.capture_entries.append(original)
            except BaseException as error:
                _retain_answer_capture_error(f, error)
                raise
        return await enter(original)

    def observe_request(handoff, record, reason):
        cleanup = request(handoff, record, reason)
        if handoff is f.workflow._handoff:
            if not any(item is cleanup for item in f.capture_cleanups):
                f.capture_cleanups.append(cleanup)
            task = cleanup.owner
            if task is not None:
                retained = f.database.additional_cleanup_tasks
                if not any(item is task for item in retained):
                    retained.append(task)
                assert sum(item is task for item in retained) == 1
        return cleanup

    patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
    patch.setattr(AsyncUnitOfWork, "__aenter__", observe_enter)
    patch.setattr(_OperationHandoff, "_request", observe_request)


def _check_answer_capture(f):
    if not f.capture_observation_complete:
        if f.capture_observation_error is not None:
            raise f.capture_observation_error
        raise RuntimeError("answer_capture_observation_incomplete")
    assert f.capture.originals is f.capture_originals
    for original in f.capture_originals:
        assert sum(item is original for item in f.capture_originals) == 1
        assert sum(item is original for item in f.capture_entries) == 1
        if not original.terminal_release_complete:
            raise RuntimeError("answer_capture_original_pending")
    for cleanup in f.capture_cleanups:
        if cleanup.setup_error is not None:
            raise cleanup.setup_error
        task = cleanup.owner
        if task is None or not task.done():
            raise RuntimeError("answer_capture_cleanup_pending")
        result = task.result()
        if result.error is not None:
            raise result.error


@asynccontextmanager
async def _case(database, clock, catalog, evidence, path, *, subject_mode="unprepared"):
    async def invoke(payload):
        return provider_response()

    async with _observed_answer_fixture(
        database,
        clock,
        catalog,
        evidence,
        invoke=invoke,
        subject_mode=subject_mode,
    ) as f:
        context = f.provider_context if subject_mode == "captured" else _provider_context()
        plan = await f.workflow.decide(f.admission.turn_id, context)
        assert type(plan) is ControlledSearchPlannedBranch
        f.handoff = f.workflow._handoff
        f.record = f.handoff.answer(f.admission.turn_id, plan)
        intent = plan.request_intent
        request = await f.workflow._adapter_authorizer.authorize(
            route_authorization_id=plan.route.route_authorization_id,
            turn_id=f.admission.turn_id,
            query_fragment=intent.query_fragment,
            locale=intent.locale,
            freshness_need=intent.freshness_need,
            result_cap=intent.result_cap,
            pass_number=1,
        )
        f.route, f.request = plan.route, request
        citations = f.workflow._citation_registries.registry_for(
            session_id=plan.route.session_id,
            turn_id=plan.route.turn_id,
            provider_review_version=plan.route.provider_review_version,
            policy_version=plan.route.policy_version,
        )
        f.orchestrator = f.workflow._orchestrator_factory.build_for(
            planned=plan,
            citations=citations,
        )
        if path != "first_pass":
            f.fence = await f.workflow._enter_first_pass(f.record, route=f.route)
            await f.adapter.search(request)
            if path != "validation_read":
                f.sources = await f.orchestrator._validation_sources(f.route)
                if path != "validation":
                    await f.orchestrator._enter_validation(
                        handoff=f.handoff,
                        record=f.record,
                        route=f.route,
                        first_pass_key=f.fence[0],
                        first_pass_revision=f.fence[1],
                        validation_sources=f.sources,
                    )
                    f.draft = _draft(f.route, clock.now(), "answered_with_citations")
                    if path != "preparation":
                        clock.advance(timedelta(seconds=1))
                        prepared_originals = []
                        original_factory = f.receipts._uow_factory

                        def preparation_factory():
                            original = original_factory()
                            prepared_originals.append(original)
                            return original

                        f.receipts._uow_factory = preparation_factory
                        f.permit, f.prepared = await _prepare(
                            f,
                            f.receipts,
                            f.draft,
                            f.sources,
                            prepared_originals,
                        )
                        if path == "committed_read":
                            await f.receipts.record(
                                f.draft, handoff=f.handoff, record=f.record, ownership=f.permit
                            )
        f.originals = []

        def factory():
            original = database.factory()
            f.originals.append(original)
            return original

        f.workflow._uow_factory = factory
        f.handoff._uow_factory = factory
        f.orchestrator._uow_factory = factory
        f.receipts._uow_factory = factory
        primary = None
        try:
            yield f
        except BaseException as error:
            primary = error
            raise
        finally:
            # Assertions in each case precede this same-task native drain.
            if subject_mode == "captured":
                try:
                    for original in f.originals:
                        await original.aclose()
                except BaseException as error:
                    _retain_answer_capture_error(f, error)
                    if primary is None:
                        raise
                    with suppress(BaseException):
                        BaseException.add_note(
                            primary,
                            f"Answer counted-original close retained: {type(error).__name__}",
                        )
            else:
                for original in f.originals:
                    await original.aclose()


async def _call(f, path):
    if path == "first_pass":
        return await f.workflow._enter_first_pass(f.record, route=f.route)
    if path == "validation_read":
        return await f.orchestrator._validation_sources(f.route)
    if path == "validation":
        return await f.orchestrator._enter_validation(
            handoff=f.handoff,
            record=f.record,
            route=f.route,
            first_pass_key=f.fence[0],
            first_pass_revision=f.fence[1],
            validation_sources=f.sources,
        )
    if path == "preparation":
        return await f.receipts._prepare_input(f.draft, validation_sources=f.sources)
    if path == "receipt":
        return await f.receipts.record(
            f.draft, handoff=f.handoff, record=f.record, ownership=f.permit
        )
    return await f.receipts._read_committed_receipt(
        handoff=f.handoff,
        record=f.record,
        ownership=f.permit,
    )


@pytest.mark.parametrize("path", _PATHS)
async def test_pre_begin_failure_never_binds_claims_or_acknowledges(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior, before = _cursor(f), await _snapshot(database)
        primary = _Primary("connect failed")

        def fail(*args, **kwargs):
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(Engine, "connect", fail)
            for method in ("__aexit__", "run_sync", "commit"):
                patch.setattr(AsyncUnitOfWork, method, _forbidden)
            for method in ("status_bind_transaction", "status_acknowledge"):
                patch.setattr(_OperationHandoff, method, _forbidden)
            patch.setattr(_WorkerFacet, "claim", _forbidden)
            with pytest.raises(_Primary) as caught:
                await _call(f, path)
            assert caught.value is primary
        assert len(f.originals) == 1 and f.originals[0]._sync is None
        assert not database.factory._transaction_lock.locked()
        assert _cursor(f) == prior and await _snapshot(database) == before
        if path in _WRITES:
            permit = f.record.status.attempt.permit
            assert f.handoff.status_acknowledge(f.record, permit) == "unclaimed"
            with pytest.raises(PermissionError):
                f.handoff.status_retry(f.record, permit)


async def _drain_close(f):
    primary = _Primary("intentional closed operation")
    await f.handoff.failed(f.record, primary)
    assert f.record.phase == "CLEANUP_FAILED" and f.record.lease is None
    assert any("additional search cleanup failure" in note for note in primary.__notes__)


@pytest.mark.parametrize("path", _WRITES)
@pytest.mark.parametrize("boundary", ("before_claim", "after_claim"))
async def test_actual_close_claim_race_retains_only_authentic_transaction_outcome(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
    boundary,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior = _cursor(f)
        claim = _WorkerFacet.claim
        claimed = []
        with _worker_loop_action(lambda: f.handoff._request(f.record, "stop")) as pause:

            def racing(facet, permit, tx):
                if boundary == "before_claim":
                    pause()
                result = claim(facet, permit, tx)
                claimed.append(permit)
                if boundary == "after_claim":
                    pause()
                return result

            with monkeypatch.context() as patch:
                patch.setattr(_WorkerFacet, "claim", racing)
                if boundary == "before_claim":
                    with pytest.raises(PermissionError):
                        await _call(f, path)
                else:
                    await _call(f, path)
        original = f.originals[0]
        assert original.transaction_outcome.exit_complete
        assert original.transaction_outcome.state == (
            "rolled_back" if boundary == "before_claim" else "committed"
        )
        assert len(claimed) == (0 if boundary == "before_claim" else 1)
        assert _cursor(f)[1] == prior[1] + (boundary == "after_claim")
        assert f.record.closing
        with pytest.raises(_SearchOperationClosed):
            f.handoff.check(f.record)
        await _drain_close(f)


@pytest.mark.parametrize("path", ("validation", "receipt", "committed_read"))
async def test_close_during_actual_read_exit_fences_producer_after_await(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
):
    setup = "first_pass" if path == "validation" else "preparation" if path == "receipt" else path
    async with _case(database, route_clock, catalog, budget_evidence, setup) as f:
        active, exits = [], []
        exit_uow = AsyncUnitOfWork.__aexit__
        if path == "validation":
            f.fence = await f.workflow._enter_first_pass(f.record, route=f.route)
        fence = _cursor(f)[:2]
        prior_count = len(f.originals)

        async def closing(original, *args):
            result = await exit_uow(original, *args)
            if active and original in f.originals:
                assert original.transaction_outcome.state == "rolled_back"
                assert original.transaction_outcome.exit_complete
                exits.append(original)
                f.handoff._request(f.record, "stop")
            return result

        validation_read = TwoPassSearchOrchestrator._validation_sources
        preparation = ControlledSearchReceiptStore._prepare_input

        async def observing_validation(self, *args, **kwargs):
            active.append(True)
            try:
                return await validation_read(self, *args, **kwargs)
            finally:
                active.pop()

        async def observing_preparation(self, *args, **kwargs):
            active.append(True)
            try:
                return await preparation(self, *args, **kwargs)
            finally:
                active.pop()

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "__aexit__", closing)
            patch.setattr(TwoPassSearchOrchestrator, "_validation_sources", observing_validation)
            patch.setattr(ControlledSearchReceiptStore, "_prepare_input", observing_preparation)
            with pytest.raises(_SearchOperationClosed):
                if path == "validation":
                    await f.orchestrator.run(
                        request=f.request,
                        route=f.route,
                        session_id=f.route.session_id,
                        handoff=f.handoff,
                        record=f.record,
                        first_pass_key=f.fence[0],
                        first_pass_revision=f.fence[1],
                    )
                elif path == "receipt":
                    await f.orchestrator._record_receipt(
                        f.draft,
                        handoff=f.handoff,
                        record=f.record,
                        validation_key=fence[0],
                        validation_revision=fence[1],
                        validation_sources=f.sources,
                    )
                else:
                    active.append(True)
                    try:
                        await _call(f, path)
                    finally:
                        active.pop()
        assert len(exits) == 1 and len(f.originals) == prior_count + 1
        assert _cursor(f)[:2] == fence
        await _drain_close(f)


@pytest.mark.parametrize("path", ("validation", "receipt"))
async def test_same_task_legitimate_refresh_during_read_rejects_retained_fence_before_write(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
):
    setup = "first_pass" if path == "validation" else "preparation"
    async with _case(database, route_clock, catalog, budget_evidence, setup) as f:
        if path == "validation":
            f.fence = await f.workflow._enter_first_pass(f.record, route=f.route)
        fence = _cursor(f)[:2]
        prior_count, refreshes = len(f.originals), []

        async def refresh():
            cursor = f.record.status.cursor
            permit = f.handoff.status_mutation(
                f.record, event="active_phase_refresh", sources=cursor.sources
            )
            await _attempt(
                database, f, permit, phase=cursor.phase, validation=cursor.validation_entered
            )
            refreshes.append(permit)

        validation_read = TwoPassSearchOrchestrator._validation_sources
        preparation = ControlledSearchReceiptStore._prepare_input

        async def drift_validation(self, *args, **kwargs):
            result = await validation_read(self, *args, **kwargs)
            await refresh()
            return result

        async def drift_preparation(self, *args, **kwargs):
            result = await preparation(self, *args, **kwargs)
            await refresh()
            return result

        with monkeypatch.context() as patch:
            patch.setattr(TwoPassSearchOrchestrator, "_validation_sources", drift_validation)
            patch.setattr(ControlledSearchReceiptStore, "_prepare_input", drift_preparation)
            with pytest.raises(PermissionError, match="fence_mismatch"):
                if path == "validation":
                    await f.orchestrator.run(
                        request=f.request,
                        route=f.route,
                        session_id=f.route.session_id,
                        handoff=f.handoff,
                        record=f.record,
                        first_pass_key=f.fence[0],
                        first_pass_revision=f.fence[1],
                    )
                else:
                    await f.orchestrator._record_receipt(
                        f.draft,
                        handoff=f.handoff,
                        record=f.record,
                        validation_key=fence[0],
                        validation_revision=fence[1],
                        validation_sources=f.sources,
                    )
        assert len(refreshes) == 1 and len(f.originals) == prior_count + 2
        assert _cursor(f)[:2] == (fence[0], fence[1] + 1)
        assert f.record.status.attempt.original is None  # No stale-fence mutation original.


@pytest.mark.parametrize("decision", ("answered_with_citations", "no_accepted_public_sources"))
async def test_close_after_genuine_receipt_commit_fences_private_result_delivery(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    decision,
):
    from dataclasses import replace

    from tests.integration.search.test_search_receipts import _accounting_snapshot
    from tests.integration.search.test_search_status_receipt_signing import _draft

    async with _case(database, route_clock, catalog, budget_evidence, "preparation") as f:
        draft = _draft(f.route, route_clock.now(), decision)
        finance = await _accounting_snapshot(async_uow_factory=database.factory, route=f.route)
        key, revision = _cursor(f)[:2]
        write, committed = ControlledSearchReceiptStore.record, []

        async def close_after_write(store, *args, **kwargs):
            result = await write(store, *args, **kwargs)
            original = f.originals[-1]
            assert original.transaction_outcome.state == "committed"
            assert original.transaction_outcome.exit_complete
            assert f.record.status.attempt is None
            committed.append(result)
            f.handoff._request(f.record, "stop")
            return result

        try:
            with monkeypatch.context() as patch:
                patch.setattr(ControlledSearchReceiptStore, "record", close_after_write)
                with pytest.raises(_SearchOperationClosed):
                    await f.orchestrator._record_receipt(
                        draft,
                        handoff=f.handoff,
                        record=f.record,
                        validation_key=key,
                        validation_revision=revision,
                        validation_sources=f.sources,
                    )
            assert len(committed) == 1
            assert await f.receipts.load_for_turn(f.route.turn_id) == committed[0]
            assert _cursor(f)[:2] == (key, revision + 1)
            assert _cursor(f)[5] == replace(f.sources, receipt_id=committed[0].receipt_id)
            assert (
                await _accounting_snapshot(async_uow_factory=database.factory, route=f.route)
                == finance
            )
        finally:
            # The real close remains failed, never manufactured durable D.
            await _drain_close(f)
            assert (
                await _accounting_snapshot(async_uow_factory=database.factory, route=f.route)
                == finance
            )


@pytest.mark.parametrize("path", _PATHS)
async def test_partial_entry_recovers_same_original_before_primary_delivery(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior, before = _cursor(f), await _snapshot(database)
        enter, connection_close, close = (
            UnitOfWork.__enter__,
            Connection.close,
            AsyncUnitOfWork.aclose,
        )
        primary, entered, closed, recovered = _Primary("partial entry"), [], [], []
        task = asyncio.current_task()

        def entry(unit):
            enter(unit)
            assert unit.active and unit.connection is not None
            entered.append(unit)
            raise primary

        def close_once(connection):
            assert connection is entered[0].connection
            closed.append(connection)
            if len(closed) == 1:
                raise _Secondary("private cleanup detail")
            return connection_close(connection)

        async def recovery(original):
            assert asyncio.current_task() is task and original is f.originals[0]
            assert not original.transaction_outcome.exit_complete
            await close(original)
            recovered.append(original)
            assert original.transaction_outcome.exit_complete

        with monkeypatch.context() as patch:
            patch.setattr(UnitOfWork, "__enter__", entry)
            patch.setattr(Connection, "close", close_once)
            patch.setattr(AsyncUnitOfWork, "aclose", recovery)
            for method in ("__aexit__", "run_sync", "commit"):
                patch.setattr(AsyncUnitOfWork, method, _forbidden)
            for method in ("status_bind_transaction", "status_acknowledge"):
                patch.setattr(_OperationHandoff, method, _forbidden)
            patch.setattr(_WorkerFacet, "claim", _forbidden)
            with pytest.raises(_Primary) as caught:
                await _call(f, path)
            assert caught.value is primary
            assert recovered == [f.originals[0]] and len(closed) == 2
            assert f.originals[0]._sync is None
            assert not database.factory._transaction_lock.locked()
        assert _cursor(f) == prior and await _snapshot(database) == before


@pytest.mark.parametrize("path", _PATHS)
@pytest.mark.parametrize("kind", ("failure", "cancel"))
async def test_lost_worker_delivery_drains_real_rollback_without_authority_invention(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
    kind,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior, before = _cursor(f), await _snapshot(database)
        primary = (
            asyncio.CancelledError("lost result") if kind == "cancel" else _Primary("lost result")
        )
        run = AsyncUnitOfWork.run_sync

        async def lost(original, callback):
            await run(original, callback)
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "run_sync", lost)
            if path in _READS:
                for method in ("status_bind_transaction", "status_acknowledge", "status_retry"):
                    patch.setattr(_OperationHandoff, method, _forbidden)
                patch.setattr(_WorkerFacet, "claim", _forbidden)
            with pytest.raises(type(primary)) as caught:
                await _call(f, path)
            assert caught.value is primary
        assert len(f.originals) == 1
        outcome = f.originals[0].transaction_outcome
        assert outcome.state == "rolled_back" and outcome.exit_complete
        assert _cursor(f) == prior and await _snapshot(database) == before
        if path in _WRITES:
            assert f.record.status.acknowledgment == "rolled_back"
            assert f.record.status.attempt is None


@pytest.mark.parametrize("path", _WRITES)
@pytest.mark.parametrize("kind", ("failure", "cancel"))
async def test_lost_commit_delivery_acknowledges_only_after_full_exit(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
    kind,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior = _cursor(f)
        primary = (
            asyncio.CancelledError("lost commit") if kind == "cancel" else _Primary("lost commit")
        )
        commit, acknowledge = AsyncUnitOfWork.commit, _OperationHandoff.status_acknowledge
        acknowledged = []

        async def lost(original):
            await commit(original)
            raise primary

        def ack(handoff, record, permit):
            original = f.originals[0]
            assert original.transaction_outcome.exit_complete
            assert original.transaction_outcome.state == "committed"
            result = acknowledge(handoff, record, permit)
            acknowledged.append(result)
            return result

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "commit", lost)
            patch.setattr(_OperationHandoff, "status_acknowledge", ack)
            with pytest.raises(type(primary)) as caught:
                await _call(f, path)
            assert caught.value is primary
        assert len(f.originals) == 1 and acknowledged == ["committed"]
        assert _cursor(f)[0] == prior[0] and _cursor(f)[1] == prior[1] + 1
        assert f.record.status.attempt is None


@pytest.mark.parametrize("path", _WRITES)
@pytest.mark.parametrize("fault", ("unknown", "incomplete_commit"))
async def test_unknown_or_incomplete_native_commit_remains_fenced(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
    fault,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior = _cursor(f)
        commit, primary = Connection.commit, _Primary("ambiguous driver delivery")

        def ambiguous(connection):
            commit(connection)
            raise primary

        def incomplete(connection):
            raise _Secondary("incomplete close")

        with monkeypatch.context() as patch:
            patch.setattr(
                Connection,
                "commit" if fault == "unknown" else "close",
                ambiguous if fault == "unknown" else incomplete,
            )
            with pytest.raises(_Primary if fault == "unknown" else _Secondary):
                await _call(f, path)
            original = f.originals[0]
            assert original.transaction_outcome.state == (
                "unknown" if fault == "unknown" else "committed"
            )
            assert original.transaction_outcome.exit_complete == (fault == "unknown")
            permit = f.record.status.attempt.permit
            assert f.handoff.status_acknowledge(f.record, permit) == "unresolved"
            assert _cursor(f) == prior
            with pytest.raises(PermissionError):
                f.handoff.status_retry(f.record, permit)
            if path == "receipt":
                with pytest.raises(PermissionError):
                    f.handoff._status_receipt_attempt(f.record)
        if fault == "incomplete_commit":
            await original.aclose()
            assert f.handoff.status_acknowledge(f.record, permit) == "committed"


@pytest.mark.parametrize("path", _WRITES + ("committed_read",))
async def test_foreign_task_rejects_before_native_original(
    database,
    route_clock,
    catalog,
    budget_evidence,
    path,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior = _cursor(f)
        with pytest.raises(PermissionError):
            await asyncio.create_task(_call(f, path))
        assert f.originals == [] and _cursor(f) == prior


@pytest.mark.parametrize("path", _WRITES)
@pytest.mark.parametrize("table", ("search_status_current", "search_status_route_index"))
async def test_real_status_cas_conflict_rolls_back_source_and_both_projections(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
    table,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior, before = _cursor(f), await _snapshot(database)
        execute, hits = Connection.exec_driver_sql, []

        def conflict(connection, statement, *args, **kwargs):
            if statement.startswith(f"UPDATE {table} SET"):
                hits.append(statement)
                statement += " AND 0=1"
            return execute(connection, statement, *args, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(Connection, "exec_driver_sql", conflict)
            with pytest.raises(SearchStatusWriteConflict):
                await _call(f, path)
        assert len(hits) == 1 and len(f.originals) == 1
        assert f.originals[0].transaction_outcome.exit_complete
        assert f.originals[0].transaction_outcome.state == "rolled_back"
        assert f.record.status.acknowledgment == "rolled_back"
        assert _cursor(f) == prior and await _snapshot(database) == before


@pytest.mark.parametrize("path", _WRITES)
@pytest.mark.parametrize("stage", ("candidate", "commit"))
async def test_actual_worker_cancellation_drains_before_acknowledgment(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
    stage,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior, before = _cursor(f), await _snapshot(database)
        task = asyncio.current_task()
        method = "bind_receipt_in_uow" if path == "receipt" else "transition_in_uow"
        mutation = getattr(SqlSearchStatusRepository, method)
        commit, acknowledge = UnitOfWork.commit, _OperationHandoff.status_acknowledge
        completed, acknowledged = [], []

        def ack(handoff, record, permit):
            assert completed == [stage]
            assert f.originals[0].transaction_outcome.exit_complete
            result = acknowledge(handoff, record, permit)
            acknowledged.append(result)
            return result

        with _worker_loop_action(lambda: task.cancel("actual answer worker cancellation")) as pause:

            def candidate(repository, tx, **kwargs):
                result = mutation(repository, tx, **kwargs)
                if stage == "candidate":
                    pause()
                    completed.append(stage)
                return result

            def committed(tx):
                commit(tx)
                if stage == "commit":
                    pause()
                    completed.append(stage)

            with monkeypatch.context() as patch:
                patch.setattr(SqlSearchStatusRepository, method, candidate)
                patch.setattr(UnitOfWork, "commit", committed)
                patch.setattr(_OperationHandoff, "status_acknowledge", ack)
                with pytest.raises(
                    asyncio.CancelledError, match="actual answer worker cancellation"
                ):
                    await _call(f, path)
        state = "rolled_back" if stage == "candidate" else "committed"
        assert acknowledged == [state] and len(f.originals) == 1
        assert not database.factory._transaction_lock.locked()
        if state == "rolled_back":
            assert _cursor(f) == prior and await _snapshot(database) == before
        else:
            assert _cursor(f)[1] == prior[1] + 1


@pytest.mark.parametrize("path", _PATHS)
@pytest.mark.parametrize("secondary", ("exit", "recovery"))
async def test_original_primary_survives_secondary_exit_and_close_failure(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
    secondary,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior, before = _cursor(f), await _snapshot(database)
        primary = _Primary("original operation failure")
        run, exit_uow, close = (
            AsyncUnitOfWork.run_sync,
            AsyncUnitOfWork.__aexit__,
            AsyncUnitOfWork.aclose,
        )
        recovered, faults = [], []
        task = asyncio.current_task()

        async def lost(original, callback):
            await run(original, callback)
            raise primary

        async def exiting(original, *args):
            await exit_uow(original, *args)
            faults.append("exit")
            raise _Secondary("PRIVATE SECONDARY DETAIL")

        def failing_close(connection):
            faults.append("connection")
            raise _Secondary("PRIVATE SECONDARY DETAIL")

        async def recovering(original):
            assert asyncio.current_task() is task and original is f.originals[0]
            recovered.append(original)
            await close(original)

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "run_sync", lost)
            if secondary == "exit":
                patch.setattr(AsyncUnitOfWork, "__aexit__", exiting)
            else:
                patch.setattr(Connection, "close", failing_close)
                patch.setattr(AsyncUnitOfWork, "aclose", recovering)
            with pytest.raises(_Primary) as caught:
                await _call(f, path)
            assert caught.value is primary
            assert primary.__notes__ and all("PRIVATE" not in note for note in primary.__notes__)
            assert faults
            if secondary == "recovery":
                assert recovered == [f.originals[0]]
                assert not f.originals[0].transaction_outcome.exit_complete
                if path in _WRITES:
                    assert f.record.status.attempt is not None
                    pending = f.record.status.attempt.permit
                    assert f.record.status.acknowledged is not pending
                    assert f.handoff.status_acknowledge(f.record, pending) == "unresolved"
        if secondary == "recovery":
            await f.originals[0].aclose()
            if path in _WRITES:
                assert (
                    f.handoff.status_acknowledge(
                        f.record,
                        f.record.status.attempt.permit,
                    )
                    == "rolled_back"
                )
        assert _cursor(f) == prior and await _snapshot(database) == before


@pytest.mark.parametrize("path", _WRITES)
async def test_acknowledgment_secondary_cannot_replace_original_failure(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        primary, run = _Primary("original callback failure"), AsyncUnitOfWork.run_sync

        async def lost(original, callback):
            await run(original, callback)
            raise primary

        def ack(*args):
            assert f.originals[0].transaction_outcome.exit_complete
            raise _Secondary("PRIVATE SECONDARY DETAIL")

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "run_sync", lost)
            patch.setattr(_OperationHandoff, "status_acknowledge", ack)
            with pytest.raises(_Primary) as caught:
                await _call(f, path)
            assert caught.value is primary
            assert primary.__notes__ and all("PRIVATE" not in note for note in primary.__notes__)
        assert (
            f.handoff.status_acknowledge(f.record, f.record.status.attempt.permit) == "rolled_back"
        )


@pytest.mark.parametrize("path", _READS)
@pytest.mark.parametrize("stage", ("rollback", "exit"))
async def test_read_cancellation_after_real_rollback_or_exit_grants_nothing(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    path,
    stage,
):
    async with _case(database, route_clock, catalog, budget_evidence, path) as f:
        prior, before = _cursor(f), await _snapshot(database)
        method = "rollback" if stage == "rollback" else "__aexit__"
        original_method = getattr(AsyncUnitOfWork, method)
        primary = asyncio.CancelledError("read cancellation")

        async def cancelled(original, *args):
            await original_method(original, *args)
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, method, cancelled)
            for forbidden in ("status_bind_transaction", "status_acknowledge", "status_retry"):
                patch.setattr(_OperationHandoff, forbidden, _forbidden)
            patch.setattr(_WorkerFacet, "claim", _forbidden)
            with pytest.raises(asyncio.CancelledError) as caught:
                await _call(f, path)
            assert caught.value is primary
        assert len(f.originals) == 1 and f.originals[0].transaction_outcome.exit_complete
        assert _cursor(f) == prior and await _snapshot(database) == before
