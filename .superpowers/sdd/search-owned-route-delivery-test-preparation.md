# Owned route delivery and acknowledgement tests — source-only preparation

2026-09-23. Exact proposed additional module:
`tests/integration/search/test_search_owned_route_delivery.py`.
Only this document is written. No source/test/fixture edits, Python, imports,
pytest, statics, Git or network/runtime action is authorized or performed.
The independently approved seven-case RED checkpoint remains untouched.

This packet uses the finished bridge signatures and fields from
`.superpowers/sdd/search-unsent-owned-bridge-code-plan.md`, and the actual shell
in `.superpowers/sdd/search-unsent-owned-shell-preparation.md`. It imports the
approved genuine-owner harness, not a new cleanup implementation. Concatenate
the Python blocks below in order for the proposed new module.

Nine proposed executions cover delivery loss (two), known committed cancellation
with/without a late cause (two), acknowledgement failure (one), incomplete native
exit/result-source release (two), and a retained preceding ordinary original
under normal/fallback cleanup (two). SQL-trigger/whole-set corruption and worker
token/capture authority attacks remain in the other agents' packets.

## Imports and common assertions

`_entry_case` and `_request_cleanup` create real `_request` cleanup ownership and
observe the existing factory without replacing the original. Their finalizer
does not call `failed` twice and requires native release before fixture exit.
`_quiesce_producer_once` preserves the original producer cancellation identity.
The assertions below do not use `_assert_cleanup_error`, whose unchanged-cursor
condition intentionally applies to the earlier entry-fault packet only.

```python
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from threading import Event

import pytest
from sqlalchemy.engine import Connection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_owned_route_entry_faults import (
    _EntryFault,
    _entry_case,
    _probe_pending_in_actual_owner,
    _quiesce_producer_once,
    _request_cleanup,
    _wait_event,
)
from tests.integration.search.test_search_route_persistence import (
    _cleanup_completion_state,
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
_WAIT_SECONDS = 10


def _is_route_original(case, original):
    return bool(case.originals) and original is case.originals[0]


def _assert_native_terminal(case, state):
    assert len(case.originals) == 1
    original = case.originals[0]
    outcome = original.transaction_outcome
    assert outcome is not None and outcome.state == state and outcome.exit_complete
    assert original.terminal_release_complete is True
    assert original._task_owner is None and original._sync is None
    assert not original._owns_lock and not original._owner_claimed
    return original, outcome


def _assert_error_settlement(case, primary):
    cleanup = case.cleanup
    assert cleanup is not None and cleanup.owner is not None
    assert cleanup.owner.done() and not cleanup.owner.cancelled()
    assert cleanup.settlement.done()
    result = cleanup.settlement.result()
    assert result is cleanup.owner.result() and result.error is primary
    assert case.route_errors == [primary]
    assert case.route_tasks == case.factory_tasks == [cleanup.owner]
    assert getattr(case.body_primary, "__notes__", ()) == [
        f"additional search cleanup failure: {type(primary).__name__}"
    ]
    assert case.slot.acknowledged_cause_generation == 0
    assert cleanup.acknowledged_cause_generation == 0
    assert cleanup.applied_scopes == set()
    assert not case.slot.retired and case.slot.finish_permit is None
    assert case.network_calls == []


def _observe_committed_ack(case, patch):
    handoff = case.owner.handoff
    native_ack = handoff._status_ack_route_original
    observations = []

    def acknowledge(record, cleanup, token):
        assert record is case.owner.record and cleanup is case.cleanup
        assert asyncio.current_task() is cleanup.owner
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0] and attempt.token is token
        original, outcome = _assert_native_terminal(case, "committed")
        assert attempt.original is original and attempt.transaction_id == outcome.transaction_id
        assert attempt.bound and attempt.sealed and attempt.claimed
        candidate = attempt.candidate
        assert candidate is not None and candidate.revision == 4
        assert _cursor(case.owner) == case.cursor
        before = _cleanup_completion_state(case.slot, cleanup)
        result = native_ack(record, cleanup, token)
        assert result == "committed"
        assert _cleanup_completion_state(case.slot, cleanup) == before
        after = _cursor(case.owner)
        assert after == (
            candidate.key, candidate.revision, candidate.phase,
            candidate.validation_entered, candidate.cleanup_complete, candidate.sources,
        )
        assert after[0] == case.cursor[0] and after[1:5] == (4, "closing", False, False)
        assert after[5].reservation_id == case.route.budget_reservation_id
        assert after[5].route_authorization_id is None
        assert after[5].receipt_id is None
        assert after[5].provider_call_id is None and after[5].cost_ledger_id is None
        assert case.slot.route_removal is None
        assert case.slot.route_removal_ack == (token, "committed")
        observations.append((original, asyncio.current_task(), before, after))
        return result

    patch.setattr(handoff, "_status_ack_route_original", acknowledge)
    return observations


async def _assert_committed_removal_sql(database, case):
    async with database.factory() as original:
        events = await SearchRouteRevocationOutbox().pending_in_uow(original)
        assert len(events) == 1
        assert events[0].subject_id == case.route.subject_id
        assert events[0].purpose == "web_search"
        assert events[0].revoked_route_authorization_ids == (
            case.route.route_authorization_id,
        )

        def read(tx):
            assert tx.exec_driver_sql(
                "SELECT 1 FROM runtime_settings WHERE key=?",
                (SqlSearchRouteAuthorizations._key(case.route.route_authorization_id),),
            ).fetchone() is None
            assert tx.exec_driver_sql(
                "SELECT count(*) FROM search_status_route_index WHERE route_authorization_id=?",
                (case.route.route_authorization_id.bytes,),
            ).scalar_one() == 0
            assert tx.exec_driver_sql(
                "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                (str(case.route.budget_reservation_id),),
            ).one() == ("released", "finished")
            selected = case.owner.repository.select_in_uow(
                tx, household_id=case.route.household_id
            )
            assert selected is not None
            assert selected.operation_key == case.cursor[0]
            assert selected.revision == 4 and selected.phase == "closing"
            assert selected.validation_entered is False
            assert selected.route_authorization_id is None
            assert selected.reservation_id == case.route.budget_reservation_id
            assert selected.provider_call_id is None and selected.cost_ledger_id is None
            assert selected.search_receipt_id is None

        await original.run_sync(read)
```

## Lost capture delivery: actual worker storage, no seal or mutation

The repository callback first stores its genuine capture using the real facet.
The native worker then waits while the producer either cancels the actual cleanup
task or permits the original worker error. Native `run_sync` delivers the exact
exception; the observer only records and rethrows it. No capture tuple, permit,
cursor or outcome is manufactured. Every worker gate is unblocked in `finally`.

Selectors:
`test_owned_route_lost_capture_delivery_rolls_back_without_seal[cancel]` and
`test_owned_route_lost_capture_delivery_rolls_back_without_seal[error]`.

```python
@pytest.mark.parametrize("delivery", ["cancel", "error"])
async def test_owned_route_lost_capture_delivery_rolls_back_without_seal(
    database, route_clock, catalog, budget_evidence, monkeypatch, delivery
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        loop = asyncio.get_running_loop()
        stored, release = asyncio.Event(), Event()
        primary = _EntryFault("private capture delivery failure")
        delivered, captures, seal_calls, writes = [], [], [], []
        repository_type = type(case.owner.repository)
        native_capture = repository_type.capture_route_removal_in_uow
        native_remove = repository_type.remove_route_source_in_uow
        native_run = AsyncUnitOfWork.run_sync
        native_seal = case.owner.handoff._status_seal_route_removal

        def capture(repository, tx, *, preparation):
            result = native_capture(repository, tx, preparation=preparation)
            if repository is not case.owner.repository:
                return result
            attempt = case.slot.route_removal
            assert attempt is case.preparations[0] and attempt.token is preparation
            assert result is None and attempt.capture_started and attempt.capture_stored
            assert type(attempt.capture) is tuple and attempt.capture[0] == "unsent"
            assert not attempt.sealed and not attempt.claimed and attempt.candidate is None
            captures.append(attempt.capture)
            loop.call_soon_threadsafe(stored.set)
            assert release.wait(_WAIT_SECONDS), "capture delivery gate was not released"
            if delivery == "error":
                raise primary
            return result

        async def run(original, operation):
            try:
                return await native_run(original, operation)
            except BaseException as error:
                if _is_route_original(case, original):
                    delivered.append(error)
                raise

        def seal(record, cleanup, token):
            seal_calls.append(token)
            return native_seal(record, cleanup, token)

        def remove(repository, tx, *, ownership):
            if repository is case.owner.repository:
                writes.append(ownership)
            return native_remove(repository, tx, ownership=ownership)

        with monkeypatch.context() as patch:
            patch.setattr(repository_type, "capture_route_removal_in_uow", capture)
            patch.setattr(repository_type, "remove_route_source_in_uow", remove)
            patch.setattr(AsyncUnitOfWork, "run_sync", run)
            patch.setattr(case.owner.handoff, "_status_seal_route_removal", seal)
            cleanup = _request_cleanup(case)
            try:
                await _wait_event(stored)
                assert case.slot.route_removal.capture_stored
                assert _cursor(case.owner) == case.cursor
                if delivery == "cancel":
                    cleanup.owner.cancel("lost native capture delivery")
            finally:
                release.set()
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        assert len(delivered) == len(captures) == 1
        error = delivered[0]
        if delivery == "cancel":
            assert type(error) is asyncio.CancelledError
            assert error.args == ("lost native capture delivery",)
        else:
            assert error is primary
        _assert_error_settlement(case, error)
        _assert_native_terminal(case, "rolled_back")
        attempt = case.preparations[0]
        assert attempt.capture_started and attempt.capture_stored
        assert not attempt.sealed and not attempt.claimed
        assert attempt.candidate is None and attempt.ownership is None
        assert attempt.capture is None and attempt.original is None
        assert attempt.settlement.done() and case.slot.route_removal is None
        assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
        assert seal_calls == writes == []
        assert case.signals == [] and _cursor(case.owner) == case.cursor
        assert case.owner.record.lease is None and case.owner.record.cleanup is None
        assert await _snapshot(database) == before
```

## Known committed cancellation and late cause before acknowledgment

The synchronous native `UnitOfWork.commit` finishes the real commit before its
worker gate. Cancellation targets the existing cleanup owner, not a replacement
coroutine. The async native commit observer records the actual cancellation that
its await delivers. Native exit is paused in the same task; the r3 cursor and
pending finish guards must hold until full release. In the late variant the
real `_request` adds `privacy_shield` while exit is paused. The delegated ack
asserts that causes, generations, scopes and finish state remain unchanged.

Selectors:
`test_owned_route_known_commit_cancellation_installs_after_release[False]` and
`test_owned_route_known_commit_cancellation_installs_after_release[True]`.

```python
@pytest.mark.parametrize("late_cause", [False, True])
async def test_owned_route_known_commit_cancellation_installs_after_release(
    database, route_clock, catalog, budget_evidence, monkeypatch, late_cause
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        loop = asyncio.get_running_loop()
        committed, exiting = asyncio.Event(), asyncio.Event()
        release_commit, release_exit = Event(), asyncio.Event()
        native_commit = UnitOfWork.commit
        native_async_commit = AsyncUnitOfWork.commit
        native_exit = AsyncUnitOfWork.__aexit__
        delivered, exits, probe_errors = [], [], []

        def commit(unit):
            result = native_commit(unit)
            if case.originals and unit is case.originals[0]._sync:
                assert unit.transaction_outcome.state == "committed"
                loop.call_soon_threadsafe(committed.set)
                assert release_commit.wait(_WAIT_SECONDS), "commit gate was not released"
            return result

        async def async_commit(original):
            try:
                return await native_async_commit(original)
            except asyncio.CancelledError as error:
                if _is_route_original(case, original):
                    delivered.append(error)
                raise

        async def exit_original(original, exc_type, exc, traceback):
            if not _is_route_original(case, original):
                return await native_exit(original, exc_type, exc, traceback)
            assert asyncio.current_task() is case.cleanup.owner
            assert delivered == [exc] and exc_type is asyncio.CancelledError
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "committed"
            assert not outcome.exit_complete and not original.terminal_release_complete
            assert _cursor(case.owner) == case.cursor
            assert case.slot.route_removal.candidate is not None
            try:
                await _probe_pending_in_actual_owner(case, case.cleanup)
            except BaseException as error:
                probe_errors.append(error)
            exiting.set()
            await release_exit.wait()
            result = await native_exit(original, exc_type, exc, traceback)
            assert original.terminal_release_complete is True
            exits.append((original, asyncio.current_task()))
            return result

        with monkeypatch.context() as patch:
            acknowledgments = _observe_committed_ack(case, patch)
            patch.setattr(UnitOfWork, "commit", commit)
            patch.setattr(AsyncUnitOfWork, "commit", async_commit)
            patch.setattr(AsyncUnitOfWork, "__aexit__", exit_original)
            cleanup = _request_cleanup(case)
            try:
                await _wait_event(committed)
                cleanup.owner.cancel("known committed route cancellation")
                release_commit.set()
                await _wait_event(exiting)
                assert acknowledgments == [] and _cursor(case.owner) == case.cursor
                assert case.slot.route_removal.original is case.originals[0]
                assert not case.originals[0].terminal_release_complete
                assert case.slot.finish_attempted is False
                if late_cause:
                    assert case.owner.handoff._request(
                        case.owner.record, "privacy_shield"
                    ) is cleanup
                generation = 2 if late_cause else 1
                assert cleanup.cause_generation == case.slot.cause_generation == generation
                assert cleanup.acknowledged_cause_generation == 0
                assert case.slot.acknowledged_cause_generation == 0
                assert cleanup.applied_scopes == set()
            finally:
                release_commit.set()
                release_exit.set()
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        assert len(delivered) == len(acknowledgments) == len(exits) == 1
        assert delivered[0].args == ("known committed route cancellation",)
        _assert_error_settlement(case, delivered[0])
        assert probe_errors == [] and len(case.pending_probes) == 1
        assert exits == [(case.originals[0], cleanup.owner)]
        assert acknowledgments[0][0:2] == exits[0]
        assert case.signals == ["search_route_revocation"]
        assert cleanup.cause_generation == case.slot.cause_generation == (2 if late_cause else 1)
        assert cleanup.causes == ({"cancel", "privacy_shield"} if late_cause else {"cancel"})
        assert set(cleanup.scopes) == ({False, True} if late_cause else {False})
        assert case.owner.record.lease is None and case.owner.record.cleanup is None
        await _assert_committed_removal_sql(database, case)
```

## Ack failure after genuine known commit and full release

The fault is before the real ack, after native resources have fully exited. It
does not replace an outcome or acknowledge on behalf of the owner. The shell
must publish its done failure signal while retaining the attempt, original,
candidate and actual cleanup owner. The harness's in-owner pending probe also
rejects replay before a second factory and checks finish's one-shot flag.

Selector: `test_owned_route_ack_failure_retains_known_committed_original`.

```python
async def test_owned_route_ack_failure_retains_known_committed_original(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        primary = _EntryFault("private committed route acknowledgement failure")
        case.probe_unknown = True  # Reuses the actual-owner pending probe, not a fake outcome.
        lease = case.owner.record.lease
        signal = case.owner.record.producer_quiescent
        acknowledgments = []

        def fail_ack(record, cleanup, token):
            assert record is case.owner.record and cleanup is case.cleanup
            assert asyncio.current_task() is cleanup.owner
            original, outcome = _assert_native_terminal(case, "committed")
            attempt = case.slot.route_removal
            assert attempt.original is original and attempt.token is token
            assert attempt.transaction_id == outcome.transaction_id
            assert attempt.bound and attempt.sealed and attempt.claimed
            assert attempt.candidate is not None and attempt.candidate.revision == 4
            assert _cursor(case.owner) == case.cursor
            acknowledgments.append((token, original, asyncio.current_task()))
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(case.owner.handoff, "_status_ack_route_original", fail_ack)
            cleanup = _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        _assert_error_settlement(case, primary)
        assert len(acknowledgments) == len(case.pending_probes) == 1
        original, outcome = _assert_native_terminal(case, "committed")
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0] and attempt.original is original
        assert attempt.owner is cleanup.owner and attempt.settlement.done()
        assert attempt.transaction_id == outcome.transaction_id
        assert attempt.capture is not None and attempt.candidate is not None
        assert case.slot.route_removal_ack is None
        assert case.owner.handoff.status._pending(case.slot) is attempt.settlement
        assert case.owner.record.lease is lease and case.owner.record.cleanup is cleanup
        assert case.owner.record.producer_quiescent is signal and signal.done()
        assert not case.slot.finish_attempted and case.slot.finish_permit is None
        assert _cursor(case.owner) == case.cursor
        assert case.signals == ["search_route_revocation"]
        await _assert_committed_removal_sql(database, case)
        # A strict SQL read cannot convert retained ack ambiguity into completion.
        assert case.slot.route_removal is attempt and attempt.original is original
        assert _cursor(case.owner) == case.cursor and len(case.factory_tasks) == 1
```

## Incomplete exit and result-source release: same-task recovery

The result-source case retains a real native record whose value is selected from
the genuine reservation row. `_ReservationRead` is only a native result-lifetime
probe, not a source descriptor/candidate/permit. The repository capture and write
remain the real callbacks and still return `None`. The native fault fires before
first close or before dropping native result sources; the actual shell's `aclose`
is parked in its own cleanup task. The producer only restores the hook and opens
the gate, and never calls `aclose` or ack itself.

Selectors:
`test_owned_route_incomplete_native_release_recovers_in_original_task[native_exit]`
and `test_owned_route_incomplete_native_release_recovers_in_original_task[result_sources]`.

```python
@dataclass(frozen=True, slots=True)
class _ReservationRead:
    reservation_id: str


@pytest.mark.parametrize("stage", ["native_exit", "result_sources"])
async def test_owned_route_incomplete_native_release_recovers_in_original_task(
    database, route_clock, catalog, budget_evidence, monkeypatch, stage
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        primary = _EntryFault("private incomplete native route release")
        native_exit, native_release = (
            UnitOfWork.__exit__, AsyncUnitOfWork._release_result_sources_after_unlock
        )
        native_close, native_run = AsyncUnitOfWork.aclose, AsyncUnitOfWork.run_sync
        paused, resume = asyncio.Event(), asyncio.Event()
        failures, reads, recovered, probe_errors = [], [], [], []

        async def retain_real_read(original, operation):
            result = await native_run(original, operation)
            if (
                stage == "result_sources" and _is_route_original(case, original)
                and not reads and case.slot.route_removal.capture_stored
                and not case.slot.route_removal.sealed
            ):
                def read(tx):
                    return _ReservationRead(tx.exec_driver_sql(
                        "SELECT id FROM budget_reservations WHERE id=?",
                        (str(case.route.budget_reservation_id),),
                    ).scalar_one())

                selected = await native_run(original, read)
                assert selected.reservation_id == str(case.route.budget_reservation_id)
                assert original._result_sources_until_unlock
                reads.append(selected.reservation_id)
            return result

        def fail_exit(unit, exc_type, exc, traceback):
            if case.originals and unit is case.originals[0]._sync and not failures:
                failures.append(unit)
                assert unit.transaction_outcome.state == "committed"
                raise primary
            return native_exit(unit, exc_type, exc, traceback)

        def fail_sources(original):
            if _is_route_original(case, original) and not failures:
                assert original._result_sources_until_unlock
                assert original._sync is None and not original._owns_lock
                assert original._task_owner is case.cleanup.owner
                failures.append(original)
                raise primary
            return native_release(original)

        async def recover(original):
            if not _is_route_original(case, original) or original.terminal_release_complete:
                return await native_close(original)
            cleanup = case.cleanup
            assert asyncio.current_task() is cleanup.owner
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "committed"
            assert not outcome.exit_complete and not original.terminal_release_complete
            assert case.slot.route_removal.original is original
            assert case.slot.route_removal.candidate is not None
            assert _cursor(case.owner) == case.cursor
            if stage == "native_exit":
                assert original._sync is failures[0] and not original._sync.closed
                assert database.factory._transaction_lock.locked()
            else:
                assert original._sync is None and original._result_sources_until_unlock
                assert not database.factory._transaction_lock.locked()
            try:
                await _probe_pending_in_actual_owner(case, cleanup)
            except BaseException as error:
                probe_errors.append(error)
            paused.set()
            await resume.wait()
            await native_close(original)
            assert original.terminal_release_complete is True
            assert original._result_sources_until_unlock == []
            recovered.append((original, asyncio.current_task(), outcome.transaction_id))

        with monkeypatch.context() as patch:
            acknowledgments = _observe_committed_ack(case, patch)
            patch.setattr(AsyncUnitOfWork, "run_sync", retain_real_read)
            patch.setattr(AsyncUnitOfWork, "aclose", recover)
            if stage == "native_exit":
                patch.setattr(UnitOfWork, "__exit__", fail_exit)
            else:
                patch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", fail_sources)
            cleanup = _request_cleanup(case)
            try:
                await _wait_event(paused)
                assert len(failures) == 1 and acknowledgments == []
                assert not case.slot.finish_attempted
                assert case.owner.record.cleanup is cleanup
                assert _cursor(case.owner) == case.cursor
            finally:
                patch.setattr(UnitOfWork, "__exit__", native_exit)
                patch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", native_release)
                resume.set()
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)
        _assert_error_settlement(case, primary)
        original, outcome = _assert_native_terminal(case, "committed")
        assert recovered == [(original, cleanup.owner, outcome.transaction_id)]
        assert len(acknowledgments) == len(case.pending_probes) == 1
        assert probe_errors == []
        assert reads == ([str(case.route.budget_reservation_id)] if stage == "result_sources" else [])
        assert case.owner.record.lease is None and case.owner.record.cleanup is None
        assert case.signals == ["search_route_revocation"]
        await _assert_committed_removal_sql(database, case)
```

## A preceding ordinary original also blocks finish and fallback clearing

This case intentionally never reaches route removal. It uses the original
producer task's real `active_phase_refresh` permit, real repository transition,
real candidate and real commit-then-raise. Normal body acknowledgment observes
the actual fully released `unknown` outcome and retains the ordinary attempt.
This is not fixture teardown recovery. Only then is cleanup requested. No
positive native outcome, candidate, cursor or settlement is manually created.

The fallback parameter faults only the actual cleanup task creation call. Its
coroutine remains owned/closed by `_request`; native worker tasks are unaffected.
`failed` drives the actual fallback in the same producer task. A delegated finish
observer asserts pending retention before and after the real finish call. The
fallback driver must remain set after `_wait` returns with unresolved state.

Selectors:
`test_pending_ordinary_original_preserves_finish_and_cleanup_ownership[False]`
and `test_pending_ordinary_original_preserves_finish_and_cleanup_ownership[True]`.

```python
@pytest.mark.parametrize("fallback", [False, True])
async def test_pending_ordinary_original_preserves_finish_and_cleanup_ownership(
    database, route_clock, catalog, budget_evidence, monkeypatch, fallback
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner, route, adapter, signals
    ):
        handoff, record = owner.handoff, owner.record
        slot = record.status
        assert slot is not None
        lifecycle = SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
            clock=route_clock.now,
        )
        owned_close = getattr(lifecycle, "close_owned_turn", None)
        assert callable(owned_close), "mandatory owned route lifecycle is missing"
        handoff.routes = lifecycle
        prior = _cursor(owner)
        assert prior is not None and prior[1:5] == (3, "reserved", False, False)
        permit = handoff.status_mutation(
            record, event="active_phase_refresh", sources=prior[5]
        )
        original = handoff._uow_factory()
        primary = _EntryFault("private preceding ordinary commit delivery failure")
        native_commit = Connection.commit
        native_finish = handoff.finish
        commits, route_calls, finish_calls = [], [], []
        producer = asyncio.current_task()
        lease, signal = record.lease, record.producer_quiescent
        cleanup = None
        producer_handoff_started = False

        def commit_then_fail(connection):
            if original._sync is not None and connection is original._sync.connection:
                native_commit(connection)
                commits.append(connection)
                raise primary
            return native_commit(connection)

        async def observe_route(*, handoff, record, cleanup, reason):
            route_calls.append(asyncio.current_task())
            return await owned_close(
                handoff=handoff, record=record, cleanup=cleanup, reason=reason
            )

        def observe_finish(finished_record, disposition):
            assert finished_record is record and record.cleanup is cleanup
            handoff._cleanup_owner(record, cleanup)
            assert slot.attempt is attempt and attempt.original is original
            assert handoff.status._pending(slot) is attempt.settlement
            assert attempt.settlement.done()
            before = (record.lease, record.cleanup, record.producer_quiescent, record.phase)
            driver = cleanup.fallback_driver
            assert not slot.finish_attempted and slot.finish_permit is None
            result = native_finish(record, disposition)
            assert result is None
            assert (record.lease, record.cleanup, record.producer_quiescent, record.phase) == before
            assert cleanup.fallback_driver is driver
            assert not slot.finish_attempted and slot.finish_permit is None
            finish_calls.append(asyncio.current_task())
            return result

        def reject_cleanup_task(*args, **kwargs):
            raise setup_error

        with monkeypatch.context() as patch:
            patch.setattr(Connection, "commit", commit_then_fail)
            with pytest.raises(_EntryFault) as caught:
                async with original:
                    handoff.status_bind_transaction(record, permit, original)
                    revision = await original.run_sync(
                        lambda tx: owner.repository.transition_in_uow(
                            tx, key=prior[0], expected_revision=3, phase="reserved",
                            validation_entered=False, event="active_phase_refresh",
                            ownership=permit,
                        )
                    )
                    assert revision == 4
                    await original.commit()
            assert caught.value is primary
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.state == "unknown" and outcome.exit_complete
        assert original.terminal_release_complete is True
        assert original._sync is None and original._task_owner is None
        assert not database.factory._transaction_lock.locked()
        assert handoff.status_acknowledge(record, permit) == "unresolved"
        attempt = slot.attempt
        assert attempt is not None and attempt.original is original
        assert attempt.claimed and attempt.candidate is not None
        assert attempt.candidate.revision == 4 and attempt.settlement.done()
        assert slot.route_removal is None and _cursor(owner) == prior
        setup_error = _EntryFault("private cleanup task creation failure")
        with monkeypatch.context() as patch:
            patch.setattr(lifecycle, "close_owned_turn", observe_route)
            patch.setattr(handoff, "finish", observe_finish)
            try:
                if fallback:
                    with monkeypatch.context() as task_patch:
                        task_patch.setattr(asyncio, "create_task", reject_cleanup_task)
                        cleanup = handoff._request(record, "error")
                    assert cleanup.owner is None and cleanup.setup_error is setup_error
                else:
                    cleanup = handoff._request(record, "error")
                    assert cleanup.owner is not None and cleanup.owner is not producer
                with pytest.raises(_EntryFault) as propagated:
                    try:
                        raise primary
                    except _EntryFault as error:
                        producer_handoff_started = True
                        await handoff.failed(record, error)
                        raise
                assert propagated.value is primary
            finally:
                # No native rescue or a second suspension; only an unhanded
                # producer may perform its first real failed() handoff here.
                if cleanup is not None and not producer_handoff_started:
                    producer_handoff_started = True
                    await handoff.failed(record, primary)
        assert len(commits) == 1 and route_calls == []
        assert cleanup is not None and cleanup.settlement.done()
        if fallback:
            assert cleanup.fallback_started and cleanup.fallback_driver is producer
            assert finish_calls == [producer]
            assert cleanup.settlement.result().error is setup_error
        else:
            assert cleanup.owner.done() and not cleanup.owner.cancelled()
            assert cleanup.fallback_driver is None
            assert finish_calls == [cleanup.owner]
            assert cleanup.settlement.result() is cleanup.owner.result()
            error = cleanup.settlement.result().error
            assert type(error) is PermissionError and str(error) == "search_status_pending_recovery"
        assert slot.attempt is attempt and attempt.original is original
        assert record.lease is lease and record.cleanup is cleanup
        assert record.producer_quiescent is signal and signal.done()
        assert not slot.finish_attempted and slot.finish_permit is None and not slot.retired
        assert slot.route_removal is None and slot.route_removal_ack is None
        assert _cursor(owner) == prior and cleanup.applied_scopes == set()
        assert slot.acknowledged_cause_generation == cleanup.acknowledged_cause_generation == 0
        assert signals == []
        async with database.factory() as read_original:
            def read(tx):
                selected = owner.repository.select_in_uow(tx, household_id=route.household_id)
                assert selected is not None and selected.operation_key == prior[0]
                assert selected.revision == 4 and selected.phase == "reserved"
                assert selected.route_authorization_id == route.route_authorization_id

            await read_original.run_sync(read)
        # SQL landed, but an unknown ordinary outcome is never upgraded by SQL.
        assert slot.attempt is attempt and original.transaction_outcome == outcome
        assert _cursor(owner) == prior and record.cleanup is cleanup
```

## Adoption checks and boundaries

- No production method returns a fabricated positive value: interception delegates
  to the original native/repository operation, observes it, or injects an explicit
  exception at the intended failure seam. The real bridge constructs all permits,
  captures and candidates; no test writes slot/attempt state or settlement Futures.
- The cancellation cases call `cancel` on the existing genuine cleanup owner and
  capture the actual exception delivered by its native await. Identity is checked
  against the route observer and cleanup settlement, not inferred from text.
- `_observe_committed_ack` asserts both real complete indicators before delegated
  acknowledgement and compares the whole cause/scope/finish snapshot across it.
  Known SQL commit alone cannot install the in-memory cursor.
- Result-source recovery retains the native task owner even after SQL close and
  lock release. Its `aclose` delegate runs only in the existing cleanup task.
- Preceding ordinary unknown ownership is retained after full native release;
  that test's regular producer acknowledgement is not fixture-task rescue.
  Normal and fallback finish paths must preserve its exact ownership references.
- All gates are released in `finally`; none of this code creates a cross-task
  recovery service, transfers an original, or calls `aclose`/ack from teardown.
  The existing `_real_route` teardown may idempotently close references already
  proved fully released; it supplies no evidence or new acknowledgment.
- These are source-only drafts. Root must reconcile the complete assembled plan,
  then explicitly release source edits/runtime and run these named selectors.
  Initial missing-method RED is not evidence for these deeper assertions. Do not
  alter the already-approved checkpoint or claim this packet passed.
