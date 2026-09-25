# Owned route entry and ambiguous-commit fault tests

2026-09-23. Source-only exact test preparation. This document is the only file
written; no Python, tests, statics, Git writes, network or external runtime ran.
The adopted contract is
`docs/superpowers/specs/2026-09-23-search-owned-route-removal-design.md`.
Field/method names follow the current bridge map: `slot.route_removal`,
`slot.route_removal_ack`, and the actual mandatory `close_owned_turn` method.
The adopted tuple-capture spec takes precedence over older bytes-codec text.

This packet covers four failures only. It is candidate code for a dedicated
integration module named by the implementation plan; it is not collected here.
It imports the unchanged `_real_route` signed native producer and real migrated
fixtures. No positive outcome, claim, candidate, cursor or cleanup owner is
constructed by the test.

## Imports and common genuine-owner harness

These cases deliberately let the actual `_request` task enter the early owned
route branch while the producer remains active. After the route failure/recovery
returns, the real producer calls `failed` once. One factory attempt then proves
that early failure is not retried by the later scope loop.

```python
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy.engine import Connection
from tuntun_core.adapters.sqlcipher import async_unit_of_work as async_uow_module
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager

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
        "additional search cleanup failure: _EntryFault"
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
        await case.owned_close(
            handoff=handoff, record=record, cleanup=cleanup, reason="cancel"
        )
    assert len(case.factory_tasks) == count
    assert slot.route_removal is attempt and attempt.original is case.originals[0]
    assert (record.lease, record.cleanup, record.producer_quiescent, record.phase) == retained
    assert not slot.finish_attempted and not slot.retired
    case.pending_probes.append((attempt, asyncio.current_task()))


@asynccontextmanager
async def _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, route, adapter, signals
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
            owner=owner, route=route, lifecycle=lifecycle, owned_close=owned_close,
            slot=slot, cursor=_cursor(owner), signals=signals,
            original_factory=owner.handoff._uow_factory,
            originals=[], factory_tasks=[], preparations=[], factory_fault=None,
            route_errors=[], route_tasks=[], route_finished=asyncio.Event(),
            cleanup=None, producer_handoff_started=False,
            body_primary=asyncio.CancelledError("original body cancellation"),
            probe_unknown=False, pending_probes=[], network_calls=[],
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
```

## 1. Factory failure before any original

```python
async def test_owned_route_factory_failure_abandons_only_unnoted_attempt(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        primary = _EntryFault("private factory failure")
        case.factory_fault = primary
        _request_cleanup(case)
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
```

## 2. Native constructor failure before sync allocation

This replaces only the native construction call with an exception. It returns
no fake sync UoW or outcome. The real async original acquires/releases the real
factory lock and invokes its actual owner callbacks.

```python
async def test_owned_route_constructor_failure_observes_native_no_transaction(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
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
```

## 3. Real partial BEGIN, failed native exit, original-task recovery

`UnitOfWork.__enter__` first performs its real BEGIN, then raises. Its first
native exit is faulted before rollback/close, leaving a real active transaction
and lock. The lifecycle's own `aclose` call is observed and paused in its actual
cleanup task. The producer only restores the injected hooks and opens the gate;
the same cleanup task invokes native `aclose`, native rollback/close and the
lifecycle acknowledgement. No outer task calls original `aclose` or ack.

```python
async def test_owned_route_partial_entry_recovers_before_owner_returns(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        primary = _EntryFault("private failure after real BEGIN")
        secondary = RuntimeError("private first native exit failure")
        entered, exit_calls, recovered, probe_errors = [], [], [], []
        paused, resume = asyncio.Event(), asyncio.Event()
        native_enter, native_exit, native_aclose = (
            UnitOfWork.__enter__, UnitOfWork.__exit__, AsyncUnitOfWork.aclose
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
            paused.set()
            await resume.wait()
            await native_aclose(original)
            recovered.append((original, asyncio.current_task(), active.transaction_id))

        with monkeypatch.context() as patch:
            patch.setattr(UnitOfWork, "__enter__", enter_then_fail)
            patch.setattr(UnitOfWork, "__exit__", fail_first_exit)
            patch.setattr(AsyncUnitOfWork, "aclose", owned_recovery)
            cleanup = _request_cleanup(case)
            try:
                await _wait_event(paused)
                assert len(case.originals) == len(entered) == len(exit_calls) == 1
                assert case.slot.route_removal.original is case.originals[0]
                assert not case.originals[0].terminal_release_complete
                assert case.owner.record.cleanup is cleanup
                assert not case.slot.finish_attempted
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
            assert all("private first native exit failure" not in note for note in primary.__notes__)
        assert case.signals == []
        assert await _snapshot(database) == before
```

## 4. Real driver commit followed by failure retains unknown ownership

The real driver commits the genuine removal/outbox and then raises. Native
outcome logic therefore records `unknown`, including after its own full close.
Strict SQL evidence may establish that writes landed, but it must not replace
the original's unknown outcome or advance its in-memory cursor.

```python
async def test_owned_route_unknown_commit_retains_original_without_finish_or_replay(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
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
                assert tx.exec_driver_sql(
                    "SELECT 1 FROM runtime_settings WHERE key=?",
                    (SqlSearchRouteAuthorizations._key(case.route.route_authorization_id),),
                ).fetchone() is None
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
```

## Source adaptation and limits

- Native constructor fault is adapted from
  `test_transaction_outcomes.py::test_preallocation_failure_releases_only_authority_it_claimed`.
- The real BEGIN/failed-exit hook is adapted from
  `test_async_transactions.py::test_entry_failure_retains_live_writer_when_cleanup_cannot_close`.
  Its recovery moves into the actual route cleanup task's own `aclose` call.
- Commit-then-raise uses the real driver seam already exercised in
  `test_search_status_route_shell.py::test_route_unknown_commit_and_incomplete_exit_remain_fenced`.
  This packet does not perform that older test's test-task recovery/ack pattern.
- Pending probes run in the actual cleanup task and compare record, signal,
  attempt and original identities. Recursive owned invocation is a negative
  pending guard probe; it cannot call the factory a second time.
- No helper calls native `aclose` from the producer or fixture task. All four
  cases establish complete native release before `_real_route` teardown can
  idempotently close retained references. Unknown remains semantically retained
  even though its native resources are fully released. `_owner` may release its
  test lifetime lease after the already-done task; it supplies no SQL/outcome/
  status acknowledgement or finish proof.
- No assertion is relaxed into a positive fake to satisfy this preparation.
  Future runtime owners must report fixture/implementation differences and
  preserve exact original-error, native-release and retained-owner evidence.
