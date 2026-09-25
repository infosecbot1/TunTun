from __future__ import annotations

import asyncio
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.search_status_repository import SearchStatusSourceUnavailable
from tuntun_core.services.search import route_authorization as routes
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.status_writes import _SourceIds
from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.search_route_empty_capture_probe import (
    run_capture_child as run_empty_capture_child,
)
from tests.fixtures.search_route_orphan_capture_probe import (
    run_capture_child as run_orphan_capture_child,
)
from tests.fixtures.search_route_persistence_capture_probe import run_capture_child
from tests.fixtures.search_status_owned import _cursor, _owner, start_deciding
from tests.integration.search.test_search_owned_route_capture_authority import (
    _trace_sql,
    _writes,
)
from tests.integration.search.test_search_route_persistence import (
    _cleanup_completion_state,
    _close_through_actual_cleanup,
    _real_route,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@pytest.mark.parametrize("stage", ("never_started", "rolled_back_start", "deciding"))
async def test_owned_empty_route_is_read_only_and_fully_released(tmp_path, stage):
    run_empty_capture_child(
        tmp_path,
        {
            "never_started": "empty_never_started",
            "rolled_back_start": "empty_rolled_back_start",
            "deciding": "empty_deciding",
        }[stage],
    )


async def _run_owned_empty_route_is_read_only_and_fully_released(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
    *,
    capture_evidence=None,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        if capture_evidence is not None:
            capture_evidence["admitted"] = dict(
                owner=owner,
                record=owner.record,
                slot=owner.record.status,
                initial_attempt=owner.record.status.attempt,
                initial_start=owner.record.status.start,
                initial_settlement=owner.record.status.attempt.settlement,
                body_task=asyncio.current_task(),
                owner_originals=owner.originals,
            )
        if stage == "deciding":
            await start_deciding(database, owner)
        else:
            async with database.factory() as original:
                await original.run_sync(owner.repository.install_legacy_index_in_uow)
                await original.commit()
            if stage == "rolled_back_start":
                start = owner.handoff.status_start(owner.record)
                original = database.factory()
                async with original:
                    owner.handoff.status_bind_transaction(owner.record, start, original)

                    def write(tx):
                        owner.repository.start_in_uow(
                            tx,
                            household_id=start._household_id,
                            operation_id=start._operation_id,
                            turn_id=start._turn_id,
                            context_session_id=start._context_session_id,
                            admitted_at=start._admitted_at,
                            ownership=start,
                        )

                    await original.run_sync(write)
                    await original.rollback()
                assert owner.handoff.status_acknowledge(owner.record, start) == "rolled_back"
                assert original.terminal_release_complete is True
                assert _cursor(owner) is None

        before = await _snapshot(database)
        before_cursor = _cursor(owner)
        handoff, record = owner.handoff, owner.record
        slot = record.status
        assert slot is not None
        lifecycle = routes.SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=routes.SearchRouteRevocationEffects(
                routes.SearchRouteRevocationOutbox()
            ),
            clock=route_clock.now,
        )
        owned = getattr(lifecycle, "close_owned_turn", None)
        assert callable(owned), "mandatory owned route lifecycle is missing"
        native_factory = handoff._uow_factory
        originals, returned = [], []

        class NoNetwork:
            async def resolve(self, hostname, port):
                raise AssertionError("empty route cleanup must not resolve sources")

            async def head(self, *args, **kwargs):
                raise AssertionError("empty route cleanup must not contact sources")

        network = NoNetwork()
        handoff.citations = InMemoryCitationRegistryManager(
            source_gate=SourceGate(network), head_transport=network, clock=route_clock
        )
        handoff.routes = lifecycle

        def native_original():
            assert asyncio.current_task() is cleanup.owner
            if capture_evidence is not None:
                capture_attempt = slot.route_removal
            original = native_factory()
            originals.append(original)
            if capture_evidence is not None:
                capture_evidence["setup"]["allocations"].append(
                    (
                        capture_attempt,
                        capture_attempt.token,
                        capture_attempt.settlement,
                        asyncio.current_task(),
                        original,
                    )
                )
            return original

        async def observe_owned(*, handoff, record, cleanup, reason):
            assert asyncio.current_task() is cleanup.owner
            completion = _cleanup_completion_state(slot, cleanup)
            await owned(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
            assert _cleanup_completion_state(slot, cleanup) == completion
            assert _cursor(owner) == before_cursor
            assert slot.route_removal is None
            assert len(originals) == 1
            outcome = originals[0].transaction_outcome
            assert outcome is not None and type(outcome.transaction_id) is UUID
            assert outcome.transaction_id.int != 0 and outcome.state == "rolled_back"
            assert outcome.exit_complete is True
            assert originals[0].terminal_release_complete is True
            assert originals[0]._task_owner is None and originals[0]._sync is None
            returned.append(outcome.transaction_id)
            if capture_evidence is not None:
                capture_evidence["resource_return"] = dict(
                    original=originals[0],
                    outcome=outcome,
                    completion=completion,
                    cursor=slot.cursor,
                    route_ack=slot.route_removal_ack,
                    task=asyncio.current_task(),
                )

        monkeypatch.setattr(handoff, "_uow_factory", native_original)
        monkeypatch.setattr(lifecycle, "close_owned_turn", observe_owned)
        if capture_evidence is not None:
            capture_evidence["setup"] = dict(
                stage=stage,
                owner=owner,
                record=record,
                slot=slot,
                before=before,
                before_cursor=before_cursor,
                cursor=slot.cursor,
                acknowledged=slot.acknowledged,
                acknowledgment=slot.acknowledgment,
                lease=record.lease,
                producer=record.producer_quiescent,
                native_factory=native_factory,
                lifecycle=lifecycle,
                citations=handoff.citations,
                originals=originals,
                returned=returned,
                allocations=[],
            )
        cleanup = handoff._request(record, "cancel")
        assert cleanup.owner is not None
        primary = asyncio.CancelledError("genuine empty route producer cancellation")
        if capture_evidence is not None:
            capture_evidence["cleanup"] = dict(
                cleanup=cleanup,
                cleanup_owner=cleanup.owner,
                cleanup_settlement=cleanup.settlement,
                primary=primary,
            )
        with pytest.raises(asyncio.CancelledError) as caught:
            try:
                raise primary
            except asyncio.CancelledError as error:
                await handoff.failed(record, error)
                raise
        assert caught.value is primary
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done() and len(returned) == 1
        assert slot.route_removal is None and _cursor(owner) == before_cursor
        assert not slot.retired and slot.finish_permit is None
        assert slot.acknowledged_cause_generation == 0
        assert cleanup.acknowledged_cause_generation == 0
        assert await _snapshot(database) == before
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                owner=owner,
                record=record,
                slot=slot,
                stage=stage,
                before=before,
                cursor=slot.cursor,
                phase=record.phase,
                acknowledged=slot.acknowledged,
                acknowledgment=slot.acknowledgment,
                owner_result=cleanup.owner.result(),
                settlement_result=cleanup.settlement.result(),
                error=cleanup.owner.result().error,
                primary_notes=tuple(getattr(primary, "__notes__", ())),
                originals=originals,
                returned=returned,
                allocations=capture_evidence["setup"]["allocations"],
            )
            capture_evidence["body_complete"] = True


@pytest.mark.parametrize("consumed", (False, True))
async def test_owned_already_released_unsent_route_removes_only_owned_sources(tmp_path, consumed):
    run_capture_child(
        tmp_path, "already_released_consumed" if consumed else "already_released_unconsumed"
    )


async def _run_owned_already_released_unsent_route_removes_only_owned_sources(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    consumed,
    *,
    capture_evidence=None,
):
    async with _real_route(
        database, route_clock, catalog, budget_evidence, capture_evidence=capture_evidence
    ) as (
        owner,
        route,
        adapter,
        signals,
    ):
        call_id = None
        async with database.factory() as original:
            if consumed:
                _, claim = await routes.SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                    original, route.route_authorization_id, route_clock.now()
                )
                call_id = claim.provider_call_id
            await original.run_sync(
                lambda tx: routes._release_proven_unsent_search_route_budget_in_transaction(
                    tx, route, route_clock.now()
                )
            )
            await original.commit()
        before = dict(await _snapshot(database))
        removed = _SourceIds(reservation_id=route.budget_reservation_id, provider_call_id=call_id)
        await _close_through_actual_cleanup(
            database,
            owner,
            route,
            route_clock,
            monkeypatch,
            removed_sources=removed,
            capture_evidence=capture_evidence,
        )
        after = dict(await _snapshot(database))
        assert after["budget_reservations"] == before["budget_reservations"]
        assert after["provider_calls"] == before["provider_calls"]
        assert after["cost_ledger"] == before["cost_ledger"]
        assert signals == ["search_route_revocation"]
        async with database.factory() as original:
            events = await routes.SearchRouteRevocationOutbox().pending_in_uow(original)
            assert len(events) == 1
            assert events[0].revoked_route_authorization_ids == (route.route_authorization_id,)
            selected = await original.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT phase,revision,cleanup_complete,route_authorization_id "
                        "FROM search_status_current WHERE household_id=?",
                        (route.household_id.bytes,),
                    ).one()
                )
            )
            assert selected == ("closing", 4, 0, None)
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                owner=owner,
                record=owner.record,
                slot=owner.record.status,
                route=route,
                body_cursor=owner.record.status.cursor,
                body_phase=owner.record.phase,
                signals=signals,
                consumed=consumed,
                call_id=call_id,
                removed_sources=removed,
                before=before,
                after=after,
                events=events,
                selected=selected,
            )
            capture_evidence["body_complete"] = True


@pytest.mark.parametrize("stage", ("never_started", "rolled_back_start"))
async def test_owned_no_cursor_orphan_receipt_rejects_empty_capture(
    database, route_clock, catalog, budget_evidence, monkeypatch, stage
):
    await _run_owned_no_cursor_orphan_receipt_rejects_empty_capture(
        database, route_clock, catalog, budget_evidence, monkeypatch, stage
    )


async def _run_owned_no_cursor_orphan_receipt_rejects_empty_capture(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
    *,
    capture_evidence=None,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        if capture_evidence is not None:
            capture_evidence["admitted"] = dict(
                owner=owner,
                record=owner.record,
                slot=owner.record.status,
                initial_attempt=owner.record.status.attempt,
                initial_start=owner.record.status.start,
                initial_settlement=owner.record.status.attempt.settlement,
                body_task=asyncio.current_task(),
                owner_originals=owner.originals,
            )
        handoff, record = owner.handoff, owner.record
        slot = record.status
        assert slot is not None
        async with database.factory() as original:
            await original.run_sync(owner.repository.install_legacy_index_in_uow)
            await original.commit()

        if stage == "rolled_back_start":
            start = handoff.status_start(record)
            original = database.factory()
            async with original:
                handoff.status_bind_transaction(record, start, original)

                def write_start(tx):
                    owner.repository.start_in_uow(
                        tx,
                        household_id=start._household_id,
                        operation_id=start._operation_id,
                        turn_id=start._turn_id,
                        context_session_id=start._context_session_id,
                        admitted_at=start._admitted_at,
                        ownership=start,
                    )

                await original.run_sync(write_start)
                await original.rollback()
            assert handoff.status_acknowledge(record, start) == "rolled_back"
            assert original.transaction_outcome.state == "rolled_back"
            assert original.transaction_outcome.exit_complete is True
            assert original.terminal_release_complete is True
            assert original._task_owner is None and original._sync is None
        assert _cursor(owner) is None

        receipt_key = f"search.receipt.{record.admission.turn_id}"

        def insert_orphan(tx):
            assert tx.exec_driver_sql("SELECT 1 FROM search_status_current").first() is None
            assert tx.exec_driver_sql("SELECT 1 FROM search_status_route_index").first() is None
            assert (
                tx.exec_driver_sql(
                    "SELECT 1 FROM runtime_settings WHERE key=?", (receipt_key,)
                ).first()
                is None
            )
            tx.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (receipt_key, "{}", utc_storage(route_clock.now())),
            )

        async with database.factory() as original:
            await original.run_sync(insert_orphan)
            await original.commit()
        before = await _snapshot(database)
        lifecycle = routes.SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=routes.SearchRouteRevocationEffects(
                routes.SearchRouteRevocationOutbox()
            ),
            clock=route_clock.now,
        )
        owned_close = lifecycle.close_owned_turn
        native_factory = handoff._uow_factory
        real_capture = owner.repository.capture_route_removal_in_uow
        real_ack = handoff._status_ack_route_original
        originals, attempts, factory_tasks, route_tasks = [], [], [], []
        capture_errors, capture_returns, capture_states = [], [], []
        route_errors, route_returns, acknowledgments, network_calls = [], [], [], []

        class NoNetwork:
            async def resolve(self, hostname, port):
                network_calls.append("resolve")
                raise AssertionError("orphan receipt cleanup must not resolve sources")

            async def head(self, *args, **kwargs):
                network_calls.append("head")
                raise AssertionError("orphan receipt cleanup must not contact sources")

        network = NoNetwork()
        handoff.citations = InMemoryCitationRegistryManager(
            source_gate=SourceGate(network), head_transport=network, clock=route_clock
        )
        handoff.routes = lifecycle

        def observe_factory():
            assert asyncio.current_task() is cleanup.owner
            attempt = slot.route_removal
            assert attempt is not None and attempt.original is None and attempt.cursor is None
            assert attempt.owner is cleanup.owner
            attempts.append(attempt)
            factory_tasks.append(asyncio.current_task())
            original = native_factory()
            assert type(original) is AsyncUnitOfWork
            originals.append(original)
            return original

        def observe_capture(db, *, preparation):
            attempt = slot.route_removal
            assert attempt is attempts[0] and attempt.token is preparation
            assert attempt.original is originals[0]
            assert attempt.entry_settled and attempt.bound and attempt.cursor is None
            outcome = db.transaction_outcome
            assert outcome is not None and outcome.state == "active"
            assert not outcome.exit_complete and not originals[0].terminal_release_complete
            assert outcome.transaction_id == attempt.transaction_id
            with _trace_sql(db) as statements:
                try:
                    result = real_capture(db, preparation=preparation)
                except BaseException as error:
                    capture_errors.append(error)
                    raise
                else:
                    capture_returns.append(result)
                    return result
                finally:
                    assert _writes(statements) == []
                    capture_states.append(
                        (
                            attempt.capture_started,
                            attempt.capture_stored,
                            attempt.sealed,
                            attempt.claimed,
                            attempt.candidate,
                        )
                    )

        def observe_ack(record, cleanup, token):
            assert asyncio.current_task() is cleanup.owner
            result = real_ack(record, cleanup, token)
            acknowledgments.append(result)
            return result

        async def observe_route(*, handoff, record, cleanup, reason):
            assert asyncio.current_task() is cleanup.owner
            route_tasks.append(asyncio.current_task())
            completion = _cleanup_completion_state(slot, cleanup)
            try:
                await owned_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
            except BaseException as error:
                route_errors.append(error)
                raise
            else:
                route_returns.append(None)
            finally:
                assert _cleanup_completion_state(slot, cleanup) == completion
                assert _cursor(owner) is None

        monkeypatch.setattr(handoff, "_uow_factory", observe_factory)
        monkeypatch.setattr(owner.repository, "capture_route_removal_in_uow", observe_capture)
        monkeypatch.setattr(handoff, "_status_ack_route_original", observe_ack)
        monkeypatch.setattr(lifecycle, "close_owned_turn", observe_route)
        if capture_evidence is not None:
            capture_evidence["setup"] = dict(
                stage=stage,
                owner=owner,
                record=record,
                slot=slot,
                before=before,
                receipt_key=receipt_key,
                cursor=slot.cursor,
                acknowledged=slot.acknowledged,
                acknowledgment=slot.acknowledgment,
                lease=record.lease,
                producer=record.producer_quiescent,
                lifecycle=lifecycle,
                citations=handoff.citations,
                native_factory=native_factory,
                owned_close=owned_close,
                real_capture=real_capture,
                real_ack=real_ack,
                originals=originals,
                attempts=attempts,
                factory_tasks=factory_tasks,
                route_tasks=route_tasks,
                capture_errors=capture_errors,
                capture_returns=capture_returns,
                capture_states=capture_states,
                route_errors=route_errors,
                route_returns=route_returns,
                acknowledgments=acknowledgments,
                network_calls=network_calls,
            )
        cleanup = handoff._request(record, "cancel")
        assert cleanup.owner is not None and cleanup.owner is not asyncio.current_task()
        primary = asyncio.CancelledError("orphan receipt producer cancellation")
        if capture_evidence is not None:
            capture_evidence["cleanup"] = dict(
                cleanup=cleanup,
                cleanup_owner=cleanup.owner,
                cleanup_settlement=cleanup.settlement,
                primary=primary,
            )
        with pytest.raises(asyncio.CancelledError) as caught:
            try:
                raise primary
            except asyncio.CancelledError as error:
                await handoff.failed(record, error)
                raise
        assert caught.value is primary
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done()
        assert len(originals) == len(attempts) == 1
        assert factory_tasks == route_tasks == [cleanup.owner]
        original = originals[0]
        outcome = original.transaction_outcome
        assert outcome is not None and type(outcome.transaction_id) is UUID
        assert outcome.transaction_id.int != 0
        assert outcome.transaction_id == attempts[0].transaction_id
        assert outcome.state == "rolled_back" and outcome.exit_complete is True
        assert original.terminal_release_complete is True
        assert original._task_owner is None and original._sync is None
        assert await _snapshot(database) == before

        # RED must expose the actual erroneous checked_empty acknowledgement,
        # after the real native transaction has already rolled back and exited.
        assert acknowledgments == ["rolled_back"], (
            f"orphan receipt was classified as empty: {acknowledgments!r}"
        )
        assert len(capture_errors) == 1 and capture_returns == []
        rejection = capture_errors[0]
        assert type(rejection) is SearchStatusSourceUnavailable
        assert rejection.reason == "coverage_mismatch"
        assert route_errors == [rejection] and route_returns == []
        assert capture_states == [(True, False, False, False, None)]
        result = cleanup.settlement.result()
        assert result is cleanup.owner.result() and result.error is rejection
        assert getattr(primary, "__notes__", ()) == [
            "additional search cleanup failure: SearchStatusSourceUnavailable"
        ]
        attempt = attempts[0]
        assert attempt.settlement.done() and attempt.original is None
        assert attempt.capture is None and attempt.candidate is None
        assert attempt.ownership is None and not attempt.sealed and not attempt.claimed
        assert slot.route_removal is None
        assert slot.route_removal_ack == (attempt.token, "rolled_back")
        assert _cursor(owner) is None
        assert slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
        assert cleanup.applied_scopes == set()
        assert slot.finish_permit is None and not slot.retired
        assert record.lease is None and record.cleanup is None
        assert network_calls == []
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                owner=owner,
                record=record,
                slot=slot,
                stage=stage,
                before=before,
                receipt_key=receipt_key,
                cursor=slot.cursor,
                phase=record.phase,
                acknowledged=slot.acknowledged,
                acknowledgment=slot.acknowledgment,
                original=original,
                outcome=outcome,
                attempt=attempt,
                result=result,
                rejection=rejection,
                owner_result=cleanup.owner.result(),
                settlement_result=cleanup.settlement.result(),
                primary_notes=tuple(getattr(primary, "__notes__", ())),
            )
            capture_evidence["body_complete"] = True


async def test_owned_orphan_route_capture_representative_never_started(tmp_path):
    run_orphan_capture_child(tmp_path, "orphan_never_started")
