from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from threading import get_ident
from types import SimpleNamespace
from typing import Literal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Connection
from tuntun_contracts.base import Commitment, canonical_bytes
from tuntun_core.adapters.sqlcipher import async_unit_of_work as async_uow_module
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.privacy.route_receipts import (
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptRepository,
)
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
    release_and_delete_proven_unsent_search_routes_in_transaction,
)
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.status_writes import _SourceIds
from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.search_route_entry_constructor_capture_probe import (
    run_capture_child as run_constructor_capture_child,
)
from tests.fixtures.search_route_entry_factory_capture_probe import run_capture_child
from tests.fixtures.search_route_entry_partial_capture_probe import (
    run_capture_child as run_partial_capture_child,
)
from tests.fixtures.search_route_entry_sql_capture_probe import (
    run_capture_child as run_sql_capture_child,
)
from tests.fixtures.search_route_entry_unknown_capture_probe import (
    run_capture_child as run_unknown_capture_child,
)
from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_route_persistence import _real_route
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]
_WAIT_SECONDS = 10


class _EntryFault(RuntimeError):
    def add_note(self, note):
        raise AssertionError("cleanup must bypass an overridden note hook")


async def _wait_event(event):
    async with asyncio.timeout(_WAIT_SECONDS):
        await event.wait()


async def _quiesce_producer_once(case):
    assert case.cleanup is not None
    assert not case.producer_handoff_started
    case.producer_handoff_started = True
    with pytest.raises(asyncio.CancelledError) as caught:
        try:
            raise case.body_primary
        except asyncio.CancelledError as primary:
            await case.owner.handoff.failed(case.owner.record, primary)
            raise
    assert caught.value is case.body_primary


def _request_cleanup(case):
    assert case.cleanup is None
    case.cleanup = case.owner.handoff._request(case.owner.record, "cancel")
    assert case.cleanup.owner is not None
    assert case.cleanup.owner is not asyncio.current_task()
    return case.cleanup


def _assert_cleanup_error(case, primary):
    cleanup = case.cleanup
    assert cleanup is not None and cleanup.owner is not None
    assert cleanup.owner.done() and not cleanup.owner.cancelled()
    assert cleanup.settlement.done()
    result = cleanup.settlement.result()
    assert result is cleanup.owner.result() and result.error is primary
    assert case.route_errors == [primary]
    assert case.route_tasks == [cleanup.owner]
    assert case.factory_tasks == [cleanup.owner]
    assert getattr(case.body_primary, "__notes__", ()) == [
        f"additional search cleanup failure: {type(primary).__name__}"
    ]
    assert case.owner.record.status is case.slot
    assert not case.slot.retired and case.slot.finish_permit is None
    assert case.slot.acknowledged_cause_generation == 0
    assert cleanup.acknowledged_cause_generation == 0
    assert cleanup.applied_scopes == set()
    assert _cursor(case.owner) == case.cursor
    assert case.network_calls == []


async def _probe_pending_in_actual_owner(case, cleanup):
    handoff, record, slot = case.owner.handoff, case.owner.record, case.slot
    assert asyncio.current_task() is cleanup.owner
    attempt = slot.route_removal
    assert attempt is not None and attempt.original is case.originals[0]
    assert attempt.owner is cleanup.owner
    retained = (record.lease, record.cleanup, record.producer_quiescent, record.phase)
    assert retained[0] is not None and retained[1] is cleanup
    assert not slot.finish_attempted and slot.finish_permit is None
    assert handoff.status._pending(slot) is attempt.settlement
    # These calls run in the authorized cleanup task. A foreign-owner rejection
    # cannot pass the pending-attempt/one-shot-finish assertions accidentally.
    assert handoff.finish(record, "CLEANUP_FAILED") is None
    assert not slot.finish_attempted and slot.finish_permit is None
    assert (record.lease, record.cleanup, record.producer_quiescent, record.phase) == retained
    count = len(case.factory_tasks)
    with pytest.raises(PermissionError):
        await case.owned_close(handoff=handoff, record=record, cleanup=cleanup, reason="cancel")
    assert len(case.factory_tasks) == count
    assert slot.route_removal is attempt and attempt.original is case.originals[0]
    assert (record.lease, record.cleanup, record.producer_quiescent, record.phase) == retained
    assert not slot.finish_attempted and not slot.retired
    case.pending_probes.append((attempt, asyncio.current_task()))


@asynccontextmanager
async def _entry_case(
    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None
):
    async with _real_route(
        database, route_clock, catalog, budget_evidence, capture_evidence=capture_evidence
    ) as (
        owner,
        route,
        adapter,
        signals,
    ):
        slot = owner.record.status
        assert slot is not None
        lifecycle = SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
            clock=route_clock.now,
        )
        owned_close = getattr(lifecycle, "close_owned_turn", None)
        assert callable(owned_close), "mandatory owned route lifecycle is missing"
        assert hasattr(slot, "route_removal") and slot.route_removal is None
        case = SimpleNamespace(
            owner=owner,
            route=route,
            lifecycle=lifecycle,
            owned_close=owned_close,
            slot=slot,
            cursor=_cursor(owner),
            signals=signals,
            original_factory=owner.handoff._uow_factory,
            originals=[],
            factory_tasks=[],
            preparations=[],
            factory_fault=None,
            route_errors=[],
            route_tasks=[],
            route_finished=asyncio.Event(),
            cleanup=None,
            producer_handoff_started=False,
            body_primary=asyncio.CancelledError("original body cancellation"),
            probe_unknown=False,
            pending_probes=[],
            network_calls=[],
        )

        class NoNetwork:
            async def resolve(self, hostname, port):
                case.network_calls.append("resolve")
                raise AssertionError("entry-fault cleanup must not resolve a public source")

            async def head(self, *args, **kwargs):
                case.network_calls.append("head")
                raise AssertionError("entry-fault cleanup must not issue a request")

        network = NoNetwork()
        owner.handoff.citations = InMemoryCitationRegistryManager(
            source_gate=SourceGate(network), head_transport=network, clock=route_clock
        )
        owner.handoff.routes = lifecycle

        def observe_factory():
            cleanup = owner.record.cleanup
            assert cleanup is not None and asyncio.current_task() is cleanup.owner
            attempt = slot.route_removal
            assert attempt is not None and attempt.original is None
            case.factory_tasks.append(asyncio.current_task())
            case.preparations.append(attempt)
            if case.factory_fault is not None:
                raise case.factory_fault
            original = case.original_factory()
            assert type(original) is AsyncUnitOfWork
            assert original.transaction_outcome is None
            assert original.terminal_release_complete is False
            case.originals.append(original)
            return original

        async def observe_route(handoff, record, cleanup, *, reason):
            assert handoff is owner.handoff and record is owner.record
            assert cleanup is record.cleanup and asyncio.current_task() is cleanup.owner
            assert handoff.routes is lifecycle and reason == "cancel"
            case.route_tasks.append(asyncio.current_task())
            try:
                await owned_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
            except BaseException as error:
                case.route_errors.append(error)
                if case.probe_unknown:
                    await _probe_pending_in_actual_owner(case, cleanup)
                raise
            finally:
                case.route_finished.set()

        with monkeypatch.context() as patch:
            patch.setattr(owner.handoff, "_uow_factory", observe_factory)
            patch.setattr(lifecycle, "close_owned_turn", observe_route)
            if capture_evidence is not None:
                capture_evidence["entry"] = dict(
                    case=case,
                    owner=owner,
                    record=owner.record,
                    slot=slot,
                    route=route,
                    adapter=adapter,
                    signals=signals,
                    body_task=asyncio.current_task(),
                    cursor=slot.cursor,
                    acknowledged=slot.acknowledged,
                    acknowledgment=slot.acknowledgment,
                    lease=owner.record.lease,
                    producer=owner.record.producer_quiescent,
                    owner_items=tuple(owner.originals),
                    adapter_items=tuple(capture_evidence["route_fixture"]["adapter_originals"]),
                )
            try:
                yield case
            finally:
                # Test-specific native fault contexts and recovery gates unwind
                # before this harness. Never call failed() twice or adopt an UoW.
                if case.cleanup is not None and not case.producer_handoff_started:
                    await _quiesce_producer_once(case)
                if case.cleanup is not None:
                    assert case.cleanup.owner.done()
                # Fixture teardown cannot supply native recovery evidence.
                assert all(original.terminal_release_complete for original in case.originals)
                if capture_evidence is not None:
                    capture_evidence["harness"] = dict(
                        case=case,
                        task=asyncio.current_task(),
                        cleanup=case.cleanup,
                        originals=case.originals,
                    )
                    capture_evidence["harness_complete"] = True


async def test_owned_route_factory_failure_abandons_only_unnoted_attempt(tmp_path):
    run_capture_child(tmp_path, "factory_failure")


async def _run_owned_route_factory_failure_abandons_only_unnoted_attempt(
    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None
):
    async with _entry_case(
        database,
        route_clock,
        catalog,
        budget_evidence,
        monkeypatch,
        capture_evidence=capture_evidence,
    ) as case:
        before = await _snapshot(database)
        primary = _EntryFault("private factory failure")
        case.factory_fault = primary
        _request_cleanup(case)
        if capture_evidence is not None:
            capture_evidence["cleanup"] = dict(
                case=case,
                cleanup=case.cleanup,
                cleanup_owner=case.cleanup.owner,
                cleanup_settlement=case.cleanup.settlement,
                primary=primary,
                body_primary=case.body_primary,
            )
        await _wait_event(case.route_finished)
        await _quiesce_producer_once(case)
        _assert_cleanup_error(case, primary)
        assert case.originals == []
        assert len(case.preparations) == 1
        attempt = case.preparations[0]
        assert attempt.original is None and attempt.settlement.done()
        assert not attempt.bound and not attempt.claimed and attempt.candidate is None
        assert case.slot.route_removal is None
        assert case.slot.route_removal_ack == (attempt.token, "no_transaction")
        assert case.owner.record.lease is None and case.owner.record.cleanup is None
        assert case.signals == []
        assert await _snapshot(database) == before
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                case=case,
                before=before,
                primary=primary,
                attempt=attempt,
                cursor=case.slot.cursor,
                phase=case.owner.record.phase,
                owner_result=case.cleanup.owner.result(),
                settlement_result=case.cleanup.settlement.result(),
                primary_notes=tuple(getattr(case.body_primary, "__notes__", ())),
            )
            capture_evidence["body_complete"] = True


async def test_owned_route_constructor_failure_observes_native_no_transaction(tmp_path):
    run_constructor_capture_child(tmp_path, "constructor_failure")


async def _run_owned_route_constructor_failure_observes_native_no_transaction(
    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None
):
    async with _entry_case(
        database,
        route_clock,
        catalog,
        budget_evidence,
        monkeypatch,
        capture_evidence=capture_evidence,
    ) as case:
        before = await _snapshot(database)
        primary = _EntryFault("private constructor failure")
        constructors = []

        def fail_constructor(engine):
            cleanup = case.owner.record.cleanup
            assert cleanup is not None and asyncio.current_task() is cleanup.owner
            assert engine is database.engine and len(case.originals) == 1
            original = case.originals[0]
            assert case.slot.route_removal.original is original
            assert database.factory._transaction_lock.locked()
            assert database.factory._active_owner is cleanup.owner
            assert original._owns_lock and original._owner_claimed and original._sync is None
            constructors.append(asyncio.current_task())
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(async_uow_module, "UnitOfWork", fail_constructor)
            cleanup = _request_cleanup(case)
            if capture_evidence is not None:
                capture_evidence["cleanup"] = dict(
                    case=case,
                    cleanup=cleanup,
                    cleanup_owner=cleanup.owner,
                    cleanup_settlement=cleanup.settlement,
                    primary=primary,
                    body_primary=case.body_primary,
                    constructors=constructors,
                )
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
            _assert_cleanup_error(case, primary)
            assert constructors == [cleanup.owner]
            assert len(case.originals) == 1
            original = case.originals[0]
            assert original.transaction_outcome is None
            assert original.terminal_release_complete is True
            assert original._task_owner is None and original._sync is None
            assert not original._owns_lock and not original._owner_claimed
            assert not database.factory._transaction_lock.locked()
            assert database.factory._active_owner is None
            attempt = case.preparations[0]
            assert attempt.entry_settled and not attempt.bound
            assert attempt.transaction_id is None and attempt.settlement.done()
            assert case.slot.route_removal is None
            assert case.slot.route_removal_ack == (attempt.token, "no_transaction")
        assert case.signals == []
        assert await _snapshot(database) == before
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                case=case,
                before=before,
                primary=primary,
                constructors=constructors,
                original=original,
                outcome=original.transaction_outcome,
                attempt=attempt,
                cursor=case.slot.cursor,
                phase=case.owner.record.phase,
                owner_result=cleanup.owner.result(),
                settlement_result=cleanup.settlement.result(),
                primary_notes=tuple(getattr(case.body_primary, "__notes__", ())),
                constructor=async_uow_module.UnitOfWork,
            )
            capture_evidence["body_complete"] = True


async def test_owned_route_partial_entry_recovers_before_owner_returns(tmp_path):
    run_partial_capture_child(tmp_path, "partial_entry")


async def _run_owned_route_partial_entry_recovers_before_owner_returns(
    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None
):
    async with _entry_case(
        database,
        route_clock,
        catalog,
        budget_evidence,
        monkeypatch,
        capture_evidence=capture_evidence,
    ) as case:
        before = await _snapshot(database)
        primary = _EntryFault("private failure after real BEGIN")
        secondary = RuntimeError("private first native exit failure")
        entered, exit_calls, recovered, probe_errors = [], [], [], []
        paused, resume = asyncio.Event(), asyncio.Event()
        native_enter, native_exit, native_aclose = (
            UnitOfWork.__enter__,
            UnitOfWork.__exit__,
            AsyncUnitOfWork.aclose,
        )
        if capture_evidence is not None:
            capture_evidence["partial_faults"] = dict(
                primary=primary,
                secondary=secondary,
                entered=entered,
                exit_calls=exit_calls,
                recovered=recovered,
                probe_errors=probe_errors,
                paused=paused,
                resume=resume,
                methods=(native_enter, native_exit, native_aclose),
            )

        def enter_then_fail(unit):
            native_enter(unit)
            assert unit.active and unit.connection is not None
            entered.append(unit)
            raise primary

        def fail_first_exit(unit, exc_type, exc, traceback):
            if entered and unit is entered[0]:
                exit_calls.append(unit)
                if len(exit_calls) == 1:
                    raise secondary
            return native_exit(unit, exc_type, exc, traceback)

        async def owned_recovery(original):
            if not any(original is item for item in case.originals):
                return await native_aclose(original)
            if original.terminal_release_complete:
                return await native_aclose(original)
            cleanup = case.owner.record.cleanup
            assert cleanup is not None and asyncio.current_task() is cleanup.owner
            assert original is case.originals[0] and original._sync is entered[0]
            active = original.transaction_outcome
            assert active is not None and active.state == "active" and not active.exit_complete
            attempt = case.slot.route_removal
            assert attempt is not None and attempt.original is original
            assert attempt.entry_settled and not attempt.bound
            assert attempt.transaction_id == active.transaction_id
            assert not attempt.claimed and attempt.candidate is None
            assert database.factory._transaction_lock.locked()
            try:
                await _probe_pending_in_actual_owner(case, cleanup)
            except BaseException as error:
                # Let the actual owner complete recovery even if a test-only
                # observation fails; the producer asserts this list is empty.
                probe_errors.append(error)
            if capture_evidence is not None:
                capture_evidence["partial_active"] = dict(
                    original=original,
                    native=original._sync,
                    task=asyncio.current_task(),
                    cleanup=cleanup,
                    attempt=attempt,
                    outcome=active,
                    transaction_id=attempt.transaction_id,
                    original_owner=original._task_owner,
                    factory_owner=database.factory._active_owner,
                    owns_lock=original._owns_lock,
                    owner_claimed=original._owner_claimed,
                    locked=database.factory._transaction_lock.locked(),
                    released=original.terminal_release_complete,
                    noted=attempt.original,
                    entry_settled=attempt.entry_settled,
                    bound=attempt.bound,
                    claimed=attempt.claimed,
                    candidate=attempt.candidate,
                    settlement=attempt.settlement,
                    settlement_done=attempt.settlement.done(),
                    pending=case.owner.handoff.status._pending(case.slot),
                    record=(
                        case.owner.record.lease,
                        case.owner.record.cleanup,
                        case.owner.record.producer_quiescent,
                        case.owner.record.phase,
                    ),
                    finish_attempted=case.slot.finish_attempted,
                    finish_permit=case.slot.finish_permit,
                    factory_tasks=tuple(case.factory_tasks),
                    probes=tuple(case.pending_probes),
                    paused=paused.is_set(),
                    resume=resume.is_set(),
                    recovered=tuple(recovered),
                )
            paused.set()
            await resume.wait()
            await native_aclose(original)
            recovered.append((original, asyncio.current_task(), active.transaction_id))

        with monkeypatch.context() as patch:
            patch.setattr(UnitOfWork, "__enter__", enter_then_fail)
            patch.setattr(UnitOfWork, "__exit__", fail_first_exit)
            patch.setattr(AsyncUnitOfWork, "aclose", owned_recovery)
            cleanup = _request_cleanup(case)
            if capture_evidence is not None:
                capture_evidence["cleanup"] = dict(
                    case=case,
                    cleanup=cleanup,
                    cleanup_owner=cleanup.owner,
                    cleanup_settlement=cleanup.settlement,
                    primary=primary,
                    body_primary=case.body_primary,
                )
            try:
                await _wait_event(paused)
                assert len(case.originals) == len(entered) == len(exit_calls) == 1
                assert case.slot.route_removal.original is case.originals[0]
                assert not case.originals[0].terminal_release_complete
                assert case.owner.record.cleanup is cleanup
                assert not case.slot.finish_attempted
                if capture_evidence is not None:
                    capture_evidence["partial_pause"] = dict(
                        task=asyncio.current_task(),
                        originals=tuple(case.originals),
                        entered=tuple(entered),
                        exit_calls=tuple(exit_calls),
                        attempt=case.slot.route_removal,
                        noted=case.slot.route_removal.original,
                        released=case.originals[0].terminal_release_complete,
                        record=(
                            case.owner.record.lease,
                            case.owner.record.cleanup,
                            case.owner.record.producer_quiescent,
                            case.owner.record.phase,
                        ),
                        finish_attempted=case.slot.finish_attempted,
                        paused=paused.is_set(),
                        resume=resume.is_set(),
                        recovered=tuple(recovered),
                    )
            finally:
                # Restoration/unblocking only; no native recovery or new task.
                patch.setattr(UnitOfWork, "__enter__", native_enter)
                patch.setattr(UnitOfWork, "__exit__", native_exit)
                resume.set()
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
            _assert_cleanup_error(case, primary)
            assert probe_errors == []
            assert len(recovered) == 1 and len(case.pending_probes) == 1
            original, recovery_task, identity = recovered[0]
            assert original is case.originals[0] and recovery_task is cleanup.owner
            assert type(identity) is UUID and identity.int != 0
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.transaction_id == identity
            assert outcome.state == "rolled_back" and outcome.exit_complete is True
            assert original.terminal_release_complete is True and original._sync is None
            assert original._task_owner is None and not database.factory._transaction_lock.locked()
            attempt = case.preparations[0]
            assert attempt.settlement.done() and case.slot.route_removal is None
            assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
            assert any("cleanup failure" in note for note in primary.__notes__)
            assert all(
                "private first native exit failure" not in note for note in primary.__notes__
            )
        assert case.signals == []
        assert await _snapshot(database) == before
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                case=case,
                before=before,
                primary=primary,
                original=original,
                outcome=original.transaction_outcome,
                attempt=attempt,
                cursor=case.slot.cursor,
                phase=case.owner.record.phase,
                owner_result=cleanup.owner.result(),
                settlement_result=cleanup.settlement.result(),
                primary_notes=tuple(getattr(case.body_primary, "__notes__", ())),
            )
            capture_evidence["partial_restored"] = (
                UnitOfWork.__enter__,
                UnitOfWork.__exit__,
                AsyncUnitOfWork.aclose,
            )
            capture_evidence["body_complete"] = True


async def test_owned_route_unknown_commit_retains_original_without_finish_or_replay(tmp_path):
    run_unknown_capture_child(tmp_path, "unknown_commit")


async def _run_owned_route_unknown_commit_retains_original_without_finish_or_replay(
    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None
):
    async with _entry_case(
        database,
        route_clock,
        catalog,
        budget_evidence,
        monkeypatch,
        capture_evidence=capture_evidence,
    ) as case:
        primary = _EntryFault("private original commit delivery failure")
        native_commit = Connection.commit
        committed = []
        case.probe_unknown = True
        lease = case.owner.record.lease
        producer_signal = case.owner.record.producer_quiescent

        def commit_then_fail(connection):
            if case.originals:
                original = case.originals[0]
                if original._sync is not None and connection is original._sync.connection:
                    native_commit(connection)
                    committed.append(connection)
                    raise primary
            return native_commit(connection)

        with monkeypatch.context() as patch:
            patch.setattr(Connection, "commit", commit_then_fail)
            cleanup = _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
            _assert_cleanup_error(case, primary)
        assert len(committed) == len(case.originals) == len(case.pending_probes) == 1
        original = case.originals[0]
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.state == "unknown" and outcome.exit_complete
        assert original.terminal_release_complete is True
        assert original._sync is None and original._task_owner is None
        assert not database.factory._transaction_lock.locked()
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0]
        assert attempt.original is original and attempt.owner is cleanup.owner
        assert attempt.transaction_id == outcome.transaction_id
        assert attempt.entry_settled and attempt.bound and attempt.claimed
        assert attempt.candidate is not None and attempt.settlement.done()
        assert case.slot.route_removal_ack is None
        assert case.owner.handoff.status._pending(case.slot) is attempt.settlement
        assert case.owner.record.lease is lease and case.owner.record.cleanup is cleanup
        assert case.owner.record.producer_quiescent is producer_signal and producer_signal.done()
        assert not case.slot.finish_attempted and case.slot.finish_permit is None
        assert not case.slot.retired and _cursor(case.owner) == case.cursor

        async with database.factory() as read_original:
            events = await SearchRouteRevocationOutbox().pending_in_uow(read_original)
            assert len(events) == 1
            assert events[0].revoked_route_authorization_ids == (case.route.route_authorization_id,)

            def read(tx):
                assert (
                    tx.exec_driver_sql(
                        "SELECT 1 FROM runtime_settings WHERE key=?",
                        (SqlSearchRouteAuthorizations._key(case.route.route_authorization_id),),
                    ).fetchone()
                    is None
                )
                assert tx.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(case.route.budget_reservation_id),),
                ).one() == ("released", "finished")
                selected = case.owner.repository.select_in_uow(
                    tx, household_id=case.route.household_id
                )
                assert selected is not None and selected.operation_key == case.cursor[0]
                assert selected.revision == 4 and selected.phase == "closing"
                assert selected.route_authorization_id is None

            await read_original.run_sync(read)
        # SQL verification cannot acknowledge, replace or repair the original.
        assert case.slot.route_removal is attempt and attempt.original is original
        assert original.transaction_outcome == outcome and outcome.state == "unknown"
        assert _cursor(case.owner) == case.cursor
        assert len(case.factory_tasks) == 1
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                case=case,
                task=asyncio.current_task(),
                primary=primary,
                cancellation=case.body_primary,
                cancellation_notes=tuple(getattr(case.body_primary, "__notes__", ())),
                cleanup=cleanup,
                cleanup_owner=cleanup.owner,
                cleanup_settlement=cleanup.settlement,
                owner_result=cleanup.owner.result(),
                settlement_result=cleanup.settlement.result(),
                original=original,
                outcome=outcome,
                committed=tuple(committed),
                native_commit=native_commit,
                restored_commit=Connection.commit,
                read_original=read_original,
                read_outcome=read_original.transaction_outcome,
                events=tuple(events),
                attempt=attempt,
                candidate=attempt.candidate,
                proof=(
                    attempt.token,
                    attempt.start,
                    attempt.cursor,
                    attempt.scope,
                    attempt.capture,
                    attempt.ownership,
                    attempt.source_fence,
                    attempt.expected_sources,
                    attempt.settlement,
                ),
                attempt_flags=(
                    attempt.entry_settled,
                    attempt.bound,
                    attempt.capture_started,
                    attempt.capture_stored,
                    attempt.sealed,
                    attempt.claimed,
                ),
                record=(
                    case.owner.record.lease,
                    case.owner.record.cleanup,
                    case.owner.record.producer_quiescent,
                    case.owner.record.phase,
                    case.owner.record.closing,
                    case.owner.record.plan,
                ),
                slot=(
                    case.slot.body_task,
                    case.slot.attempt,
                    case.slot.route_removal,
                    case.slot.route_removal_ack,
                    case.slot.cursor,
                    case.slot.acknowledged,
                    case.slot.acknowledgment,
                    case.slot.finish_attempted,
                    case.slot.finish_permit,
                    case.slot.retired,
                ),
                owner_items=tuple(case.owner.originals),
                owner_outcomes=tuple(item.transaction_outcome for item in case.owner.originals),
                factory_tasks=tuple(case.factory_tasks),
                route_tasks=tuple(case.route_tasks),
                route_errors=tuple(case.route_errors),
                pending_probes=tuple(case.pending_probes),
                signals=tuple(case.signals),
                network_calls=tuple(case.network_calls),
            )
            capture_evidence["body_complete"] = True


_OwnedSqlStage = Literal[
    "provider_call_close",
    "reservation_release",
    "marker_delete",
    "index_delete",
    "canonical_delete",
    "current_cas",
    "outbox_insert",
]


async def _install_owned_sql_fault(database, case, stage: _OwnedSqlStage, *, capture_evidence=None):
    route = case.route
    trigger = f"owned_route_fault_{stage}"
    tag = f"injected owned route {stage}"

    def install(tx):
        marker = tx.exec_driver_sql(
            "SELECT id FROM idempotency_receipts "
            "WHERE operation='search.route.consume' AND scope=? "
            "AND idempotency_key=? AND state='consumed'",
            (str(route.route_authorization_id), str(route.attempt_id)),
        ).one()
        marker_id = str(marker[0])
        if stage == "provider_call_close":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE UPDATE OF outcome,transport_phase,finished_at "
                "ON provider_calls "
                f"WHEN OLD.authorization_id='{route.route_authorization_id}' "
                "AND NEW.outcome='cancelled' AND NEW.transport_phase='finished' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "UPDATE provider_calls SET outcome='cancelled'"
        elif stage == "reservation_release":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE UPDATE OF state,transport_phase,reconciled_at "
                "ON budget_reservations "
                f"WHEN OLD.id='{route.budget_reservation_id}' "
                "AND NEW.state='released' AND NEW.transport_phase='finished' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "UPDATE budget_reservations SET state='released'"
        elif stage == "marker_delete":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE DELETE ON idempotency_receipts "
                f"WHEN OLD.id='{marker_id}' "
                "AND OLD.operation='search.route.consume' "
                f"AND OLD.scope='{route.route_authorization_id}' "
                f"AND OLD.idempotency_key='{route.attempt_id}' AND OLD.state='consumed' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "DELETE FROM idempotency_receipts WHERE id=?"
        elif stage == "index_delete":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE DELETE ON search_status_route_index "
                f"WHEN OLD.route_authorization_id=X'{route.route_authorization_id.bytes.hex()}' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "DELETE FROM search_status_route_index"
        elif stage == "canonical_delete":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE DELETE ON runtime_settings "
                "WHEN OLD.key="
                f"'search.route.authorization.{route.route_authorization_id}' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "DELETE FROM runtime_settings WHERE key=?"
        elif stage == "current_cas":
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE UPDATE OF "
                "route_authorization_id,phase,revision,transitioned_at "
                "ON search_status_current "
                f"WHEN OLD.household_id=X'{route.household_id.bytes.hex()}' "
                "AND NEW.route_authorization_id IS NULL AND NEW.phase='closing' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "UPDATE search_status_current SET route_authorization_id=NULL"
        else:
            assert stage == "outbox_insert"
            sql = (
                f"CREATE TRIGGER {trigger} BEFORE INSERT ON runtime_settings "
                "WHEN NEW.key LIKE 'search.route.revocation.%' "
                f"BEGIN SELECT RAISE(ABORT,'{tag}'); END"
            )
            fragment = "INSERT INTO runtime_settings"
        tx.exec_driver_sql(sql)
        return trigger, tag, fragment

    async with database.factory() as original:
        result = await original.run_sync(install)
        await original.commit()
    if capture_evidence is not None:
        capture_evidence["sql_transactions"].append(
            dict(
                role="install",
                original=original,
                outcome=original.transaction_outcome,
                task=asyncio.current_task(),
            )
        )
    return result


async def _drop_owned_sql_fault(database, trigger, *, capture_evidence=None):
    def drop(tx):
        tx.exec_driver_sql(f"DROP TRIGGER IF EXISTS {trigger}")

    async with database.factory() as original:
        await original.run_sync(drop)
        await original.commit()
    if capture_evidence is not None:
        capture_evidence["sql_transactions"].append(
            dict(
                role="drop",
                original=original,
                outcome=original.transaction_outcome,
                task=asyncio.current_task(),
            )
        )
        capture_evidence["sql_drop"] = dict(
            trigger=trigger,
            original=original,
            outcome=original.transaction_outcome,
            task=asyncio.current_task(),
        )


@pytest.mark.parametrize(
    "stage",
    (
        "provider_call_close",
        "reservation_release",
        "marker_delete",
        "index_delete",
        "canonical_delete",
        "current_cas",
        "outbox_insert",
    ),
)
async def test_owned_route_sql_fault_rolls_back_every_destructive_stage(tmp_path, stage):
    run_sql_capture_child(tmp_path, stage)


async def _run_owned_route_sql_fault_rolls_back_every_destructive_stage(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    stage,
    *,
    capture_evidence=None,
):
    async with _entry_case(
        database,
        route_clock,
        catalog,
        budget_evidence,
        monkeypatch,
        capture_evidence=capture_evidence,
    ) as case:
        if capture_evidence is not None:
            capture_evidence["sql_stage"] = stage
            capture_evidence["sql_transactions"] = []
        async with database.factory() as original:
            route, claim = await SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                original,
                case.route.route_authorization_id,
                route_clock.now(),
            )
            assert route == case.route
            assert claim.route_authorization_id == case.route.route_authorization_id
            await original.commit()
        if capture_evidence is not None:
            capture_evidence["sql_transactions"].append(
                dict(
                    role="consume",
                    original=original,
                    outcome=original.transaction_outcome,
                    task=asyncio.current_task(),
                )
            )

        before = await _snapshot(database)
        trigger, tag, fragment = await _install_owned_sql_fault(
            database, case, stage, capture_evidence=capture_evidence
        )
        handled = []

        def observe_handle_error(context):
            if tag in str(context.original_exception):
                handled.append(
                    (
                        context.statement,
                        context.original_exception,
                        get_ident(),
                    )
                )

        event.listen(database.engine, "handle_error", observe_handle_error)
        if capture_evidence is not None:
            capture_evidence["sql_fault"] = dict(
                stage=stage,
                trigger=trigger,
                tag=tag,
                fragment=fragment,
                handled=handled,
                listener=observe_handle_error,
                engine=database.engine,
                body_thread=get_ident(),
                installed=event.contains(database.engine, "handle_error", observe_handle_error),
            )
        try:
            cleanup = _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        finally:
            event.remove(database.engine, "handle_error", observe_handle_error)
            if capture_evidence is not None:
                capture_evidence["sql_listener_after_remove"] = dict(
                    listener=observe_handle_error,
                    engine=database.engine,
                    present=event.contains(database.engine, "handle_error", observe_handle_error),
                    task=asyncio.current_task(),
                )

        assert len(case.route_errors) == 1
        primary = case.route_errors[0]
        if capture_evidence is not None:
            capture_evidence["cleanup"] = dict(
                case=case,
                cleanup=cleanup,
                cleanup_owner=cleanup.owner,
                cleanup_settlement=cleanup.settlement,
                primary=primary,
                body_primary=case.body_primary,
            )
        _assert_cleanup_error(case, primary)
        assert len(handled) == 1
        statement, original_error, worker_thread = handled[0]
        assert type(statement) is str and fragment in statement
        assert tag in str(original_error)
        assert worker_thread != get_ident()
        assert case.route_tasks == [cleanup.owner]

        assert len(case.originals) == 1
        faulted = case.originals[0]
        outcome = faulted.transaction_outcome
        assert outcome is not None
        assert outcome.state == "rolled_back" and outcome.exit_complete is True
        assert faulted.terminal_release_complete is True
        assert faulted._sync is None and faulted._task_owner is None
        assert not faulted._owns_lock and not faulted._owner_claimed
        assert not database.factory._transaction_lock.locked()
        assert database.factory._active_owner is None

        attempt = case.preparations[0]
        assert attempt.original is None and attempt.capture is None
        assert attempt.candidate is None and attempt.ownership is None
        assert attempt.transaction_id == outcome.transaction_id
        assert attempt.entry_settled and attempt.bound and attempt.claimed
        assert attempt.settlement.done()
        assert case.slot.route_removal is None
        assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
        assert _cursor(case.owner) == case.cursor
        assert case.signals == []
        assert await _snapshot(database) == before

        await _drop_owned_sql_fault(database, trigger, capture_evidence=capture_evidence)
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                case=case,
                before=before,
                primary=primary,
                original=faulted,
                outcome=faulted.transaction_outcome,
                attempt=attempt,
                cursor=case.slot.cursor,
                phase=case.owner.record.phase,
                owner_result=cleanup.owner.result(),
                settlement_result=cleanup.settlement.result(),
                primary_notes=tuple(getattr(case.body_primary, "__notes__", ())),
            )
            capture_evidence["body_complete"] = True


@asynccontextmanager
async def _another_real_route(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    from tests.fixtures.search_status_owned import _owner
    from tests.integration.search.test_search_status_route_writes import (
        _adapter,
        _persist,
        _reserved_route,
        _seal,
    )

    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        try:
            await _persist(adapter, owner, route, permit)
            await _assert_second_bound(database, owner, route, permit)
            yield owner, route
        finally:
            for original in (*originals, *owner.originals):
                await original.aclose()


@asynccontextmanager
async def _route_mutation_observer(database):
    statements = []

    def observe(connection, cursor, statement, parameters, context, executemany):
        normalized = " ".join(statement.upper().split())
        destructive = (
            normalized.startswith("UPDATE PROVIDER_CALLS"),
            normalized.startswith("UPDATE BUDGET_RESERVATIONS"),
            normalized.startswith("DELETE FROM IDEMPOTENCY_RECEIPTS"),
            normalized.startswith("DELETE FROM SEARCH_STATUS_ROUTE_INDEX"),
            normalized.startswith("UPDATE SEARCH_STATUS_CURRENT"),
            normalized.startswith("DELETE FROM RUNTIME_SETTINGS")
            and "SEARCH.ROUTE.AUTHORIZATION." in repr(parameters).upper(),
            normalized.startswith("INSERT INTO RUNTIME_SETTINGS")
            and "SEARCH.ROUTE.REVOCATION." in repr(parameters).upper(),
        )
        if any(destructive):
            statements.append((normalized, parameters))

    event.listen(database.engine, "before_cursor_execute", observe)
    try:
        yield statements
    finally:
        event.remove(database.engine, "before_cursor_execute", observe)


@pytest.mark.parametrize(
    "caller",
    ("direct_helper", "turn_lifecycle", "subject_purpose"),
)
async def test_unowned_indexed_route_callers_fail_closed_without_mutation(
    database,
    route_clock,
    catalog,
    budget_evidence,
    caller,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        before = await _snapshot(database)
        cursor = _cursor(owner)

        async with _route_mutation_observer(database) as writes:
            if caller == "turn_lifecycle":
                lifecycle = SearchRouteTurnLifecycle(
                    uow_factory=database.factory,
                    revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
                    clock=route_clock.now,
                )
                with pytest.raises(
                    PermissionError,
                    match="^search_route_removal_owner_required$",
                ):
                    await lifecycle.close_turn(turn_id=route.turn_id, reason="cancel")
            else:
                async with database.factory() as original:
                    with pytest.raises(
                        PermissionError,
                        match="^search_route_removal_owner_required$",
                    ):
                        if caller == "direct_helper":
                            await original.run_sync(
                                lambda tx: (
                                    release_and_delete_proven_unsent_search_routes_in_transaction(
                                        tx,
                                        now=route_clock.now(),
                                        turn_id=route.turn_id,
                                    )
                                )
                            )
                        else:
                            assert caller == "subject_purpose"
                            await SqlSearchRouteAuthorizations().invalidate_subject_purpose_in_uow(
                                original,
                                route.subject_id,
                                "web_search",
                                route_clock.now(),
                            )
                    await original.rollback()

        assert writes == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == cursor
        assert signals == []


async def test_unowned_mixed_selected_set_rejects_before_first_financial_mutation(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with (
        _real_route(database, route_clock, catalog, budget_evidence) as (
            first_owner,
            first_route,
            adapter,
            signals,
        ),
        _another_real_route(
            database,
            route_clock,
            catalog,
            budget_evidence,
        ) as (second_owner, second_route),
    ):
        assert first_route.subject_id != second_route.subject_id
        assert first_route.household_id != second_route.household_id
        consumed = min(
            (first_route, second_route),
            key=lambda route: str(route.route_authorization_id),
        )
        async with database.factory() as original:
            route, claim = await SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                original,
                consumed.route_authorization_id,
                route_clock.now(),
            )
            assert route == consumed
            assert claim.route_authorization_id == consumed.route_authorization_id
            await original.commit()

        before = await _snapshot(database)
        cursors = (_cursor(first_owner), _cursor(second_owner))
        async with _route_mutation_observer(database) as writes, database.factory() as original:
            with pytest.raises(
                PermissionError,
                match="^search_route_removal_owner_required$",
            ):
                await original.run_sync(
                    lambda tx: release_and_delete_proven_unsent_search_routes_in_transaction(
                        tx,
                        now=route_clock.now(),
                        subject_id=None,
                        purpose="web_search",
                    )
                )
            await original.rollback()

        assert writes == []
        assert await _snapshot(database) == before
        assert (_cursor(first_owner), _cursor(second_owner)) == cursors
        assert signals == []


@pytest.mark.parametrize("corruption", ("missing_index", "incomplete_coverage"))
async def test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation(
    database,
    route_clock,
    catalog,
    budget_evidence,
    corruption,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        async with database.factory() as original:
            if corruption == "missing_index":
                result = await original.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "DELETE FROM search_status_route_index WHERE route_authorization_id=?",
                            (route.route_authorization_id.bytes,),
                        ).rowcount
                    )
                )
                assert result == 1
            else:
                result = await original.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE search_status_coverage SET state='incomplete',"
                            "installed_route_count=NULL,installed_receipt_count=NULL "
                            "WHERE singleton=1 AND state='complete'"
                        ).rowcount
                    )
                )
                assert result == 1
            await original.commit()

        before = await _snapshot(database)
        cursor = _cursor(owner)
        async with _route_mutation_observer(database) as writes, database.factory() as original:
            with pytest.raises(
                PermissionError,
                match="^search_route_cleanup_integrity$",
            ):
                await original.run_sync(
                    lambda tx: release_and_delete_proven_unsent_search_routes_in_transaction(
                        tx,
                        now=route_clock.now(),
                        turn_id=route.turn_id,
                    )
                )
            await original.rollback()

        assert writes == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == cursor
        assert signals == []


def _privacy_route_draft(route, index):
    request_id = uuid4()
    return PrivacyRouteReceiptDraft(
        receipt_id=uuid4(),
        request_id=request_id,
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        budget_category="llm",
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=route.turn_id,
        correlation_id=request_id,
        identity_mode="verified_subject",
        identity_confidence_band="high",
        language_mode="en",
        removed_categories=(f"route_test_{index}",),
        maximum_outbound_sensitivity="household",
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="privacy-route-request-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        max_input_bytes=32_000,
        max_input_units=8_000,
        prompt_bundle_sha256="a" * 64,
        policy_version="policy-v1",
        model_manifest_sha256="b" * 64,
        store=False,
        memory_item_count=0,
        memory_item_types=(),
        consent_receipt_ids=(uuid4(),),
        redaction_receipt_id=uuid4(),
        budget_reservation_id=route.budget_reservation_id,
        outcome="authorized",
        retention_actions=("provider_store_false", "local_commitments_only"),
        expires_at=route.expires_at,
    )


async def test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        repository = PrivacyRouteReceiptRepository(
            database.factory,
            clock=route_clock,
            receipt_hmac_root=bytes(range(32)),
            receipt_hmac_key_id="privacy-route-hmac-v1",
        )
        recorded = []
        for index in range(2):
            recorded.append(await repository.record_once(_privacy_route_draft(route, index)))
        receipts = tuple(recorded)
        legacy_keys = {f"privacy.receipt.{receipt.receipt_id}" for receipt in receipts}
        before = await _snapshot(database)
        cursor = _cursor(owner)
        observed_deletes = []

        def observe(connection, cursor, statement, parameters, context, executemany):
            normalized = " ".join(statement.upper().split())
            if normalized == "DELETE FROM RUNTIME_SETTINGS WHERE KEY=?":
                key = parameters[0]
                if key in legacy_keys:
                    observed_deletes.append(key)

        event.listen(database.engine, "before_cursor_execute", observe)
        try:
            with pytest.raises(
                PermissionError,
                match="^search_route_removal_owner_required$",
            ):
                await repository.revoke_turn(route.turn_id)
        finally:
            event.remove(database.engine, "before_cursor_execute", observe)

        assert observed_deletes == sorted(legacy_keys)
        assert await _snapshot(database) == before
        assert _cursor(owner) == cursor
        assert signals == []
        for receipt in receipts:
            assert await repository.load(receipt.receipt_id) == receipt
            async with database.factory() as original:
                assert (
                    await repository.require_active_in_uow(
                        original,
                        receipt.receipt_id,
                        route.turn_id,
                    )
                    == receipt
                )
                await original.rollback()


async def _assert_second_bound(database, owner, route, permit):
    assert _cursor(owner) == (
        permit._key,
        3,
        "reserved",
        False,
        False,
        _SourceIds(
            reservation_id=route.budget_reservation_id,
            route_authorization_id=route.route_authorization_id,
        ),
    )
    repository, key = owner.repository, permit._key

    def read(tx):
        repository.verify_bound_route_in_uow(
            tx,
            key=key,
            resulting_revision=3,
            route_authorization_id=route.route_authorization_id,
            budget_reservation_id=route.budget_reservation_id,
            issued_at=route.issued_at,
        )
        source = tx.exec_driver_sql(
            "SELECT value_json,version,updated_at FROM runtime_settings WHERE key=?",
            (SqlSearchRouteAuthorizations._key(route.route_authorization_id),),
        ).one()
        assert tuple(source) == (canonical_bytes(route).decode(), 1, utc_storage(route.issued_at))
        current = (
            tx.exec_driver_sql(
                "SELECT * FROM search_status_current WHERE household_id=?",
                (route.household_id.bytes,),
            )
            .mappings()
            .one()
        )
        index = (
            tx.exec_driver_sql(
                "SELECT * FROM search_status_route_index WHERE route_authorization_id=?",
                (route.route_authorization_id.bytes,),
            )
            .mappings()
            .one()
        )
        for column in (
            "household_id",
            "operation_id",
            "admission_sequence",
            "turn_id",
            "revision",
            "phase",
            "validation_entered",
            "reservation_id",
            "route_authorization_id",
        ):
            assert current[column] == index[column]
        assert current["household_id"] == route.household_id.bytes
        assert current["turn_id"] == route.turn_id.bytes
        assert current["context_session_id"] == route.session_id.bytes
        assert current["reservation_id"] == route.budget_reservation_id.bytes
        assert current["route_authorization_id"] == route.route_authorization_id.bytes
        assert (
            current["revision"],
            current["phase"],
            current["validation_entered"],
            current["cleanup_complete"],
        ) == (3, "reserved", 0, 0)
        assert index["ordering_kind"] == "admission_sequence"
        assert index["issued_at"] == utc_storage(route.issued_at)
        selected = repository.select_in_uow(tx, household_id=route.household_id)
        assert selected.operation_key == key and selected.revision == 3

    async with database.factory() as original:
        await original.run_sync(read)
