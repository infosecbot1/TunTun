# Owned route missing-candidate tests — source-only preparation

2026-09-23. Complete proposed supplemental module:
`tests/integration/search/test_search_owned_route_candidate_gap.py`.
Only this preparation document is written. No production/test source, Python,
test/static runtime, Git, install, network or external operation is performed.
The adopted design, bridge code plan and shell preparation are the contract;
the current implementation is being changed independently by its runtime owner.

## Cases and controlled fault boundary

The two parameterized executions use the existing signed-route `_entry_case`
harness, its real `_request` cleanup task, native original, and actual repository.
They replace only the selected repository facet's candidate-store call with a
fault that returns without storing its genuine repository-produced candidate.
Other facet instances delegate unchanged. They never construct a candidate,
permit or outcome, write attempt fields, or recover from the outer test task.

1. Missing candidate on an active original: the genuine effect accessor must
   reject before outbox scheduling or any native/async commit; normal native
   exit rolls back every real removal write. Compare the entire SQL snapshot.
2. Missing candidate after a genuine commit: the same fault seam invokes the
   actual `UnitOfWork.commit` on the exact worker transaction. After native exit
   and complete release, genuine acknowledgement must return `unresolved`, keep
   the original and attempt, preserve the old cursor and cleanup owner, and keep
   finish/replay fenced. Read the committed SQL independently to prove the
   real removal happened despite the absent outbox and unacknowledged cursor.

The second case requires one explicit controlled deviation: committing inside
the candidate-store worker callback bypasses normal shell commit sequencing.
This is necessary to reach the forbidden committed-without-candidate state;
normal shell execution is required to prevent it. The native operation executes
in the worker already called by the actual cleanup owner. It records its own
real committed outcome; no connection-only commit or synthetic observer is used.
The effect accessor in that variant can reject the now-terminal original before
its candidate check, so candidate-specific precommit rejection is established by
the first variant, while the second independently establishes the ack barrier.
It does not claim this state is reachable without the deliberately injected fault.

The repository packet places candidate recording last after real write/reopen
validation and claim verification. If the released implementation moves further
worker SQL after that call, reassess the seam before adopting this module.
`_assert_cleanup_error` from the existing harness is deliberately not used: it
hardcodes `_EntryFault`, whereas these cases preserve the actual gate's native
`PermissionError` object and class name.

## Exact complete proposed module

```python
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationOutbox,
    SqlSearchRouteAuthorizations,
)

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_owned_route_entry_faults import (
    _entry_case,
    _quiesce_producer_once,
    _request_cleanup,
    _wait_event,
)
from tests.integration.search.test_search_route_persistence import (
    _cleanup_completion_state,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


def _install_candidate_gap(case, patch, *, commit_at_store):
    handoff = case.owner.handoff
    facet = case.owner.repository._status
    facet_type = type(facet)
    native_store = facet_type._record_route_removal_candidate
    native_effect = handoff._status_route_effect
    native_ack = handoff._status_ack_route_original
    native_commit = UnitOfWork.commit
    native_async_commit = AsyncUnitOfWork.commit
    effects = case.lifecycle._revocation_effects
    native_schedule = effects.schedule_after_commit
    seen = SimpleNamespace(
        stores=[], commits=[], async_commits=[], schedules=[],
        effect_errors=[], acknowledgements=[],
    )

    def observe_commit(transaction):
        if case.originals and transaction is case.originals[0]._sync:
            seen.commits.append(transaction.transaction_outcome.transaction_id)
        return native_commit(transaction)

    async def observe_async_commit(original):
        if case.originals and original is case.originals[0]:
            assert asyncio.current_task() is case.cleanup.owner
            seen.async_commits.append(original)
        return await native_async_commit(original)

    async def observe_schedule(original, **kwargs):
        assert original is case.originals[0]
        assert asyncio.current_task() is case.cleanup.owner
        seen.schedules.append(original)
        return await native_schedule(original, **kwargs)

    def suppress_candidate(worker, ownership, transaction, *, candidate):
        if worker is not facet:
            return native_store(worker, ownership, transaction, candidate=candidate)
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0]
        original = case.originals[0]
        assert type(transaction) is UnitOfWork and transaction is original._sync
        assert original._task_owner is case.cleanup.owner
        assert attempt.owner is case.cleanup.owner and attempt.original is original
        assert attempt.entry_settled and attempt.bound and attempt.sealed
        assert attempt.capture_started and attempt.capture_stored and attempt.claimed
        assert attempt.capture is not None and attempt.capture[0] == "unsent"
        assert ownership is attempt.ownership and attempt.candidate is None
        active = transaction.transaction_outcome
        assert active.state == "active" and not active.exit_complete
        assert active.transaction_id == attempt.transaction_id
        assert original.terminal_release_complete is False
        # Observe the genuine candidate that the repository has just produced;
        # do not replace, store, or edit it or the attempt.
        assert candidate.key == case.cursor[0]
        assert candidate.revision == case.cursor[1] + 1
        assert candidate.phase == "closing"
        assert candidate.sources.route_authorization_id is None
        assert seen.stores == []
        seen.stores.append(active.transaction_id)
        if commit_at_store:
            # The sole extra fault: a real commit, in this same native worker.
            transaction.commit()
            committed = transaction.transaction_outcome
            assert committed.transaction_id == active.transaction_id
            assert committed.state == "committed" and not committed.exit_complete
            assert original.terminal_release_complete is False
        assert attempt.candidate is None
        return None

    def observe_effect(record, cleanup, token):
        assert record is case.owner.record and cleanup is case.cleanup
        assert asyncio.current_task() is cleanup.owner
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0] and attempt.token is token
        assert attempt.bound and attempt.sealed and attempt.claimed
        assert attempt.candidate is None
        outcome = case.originals[0].transaction_outcome
        assert outcome is not None
        assert outcome.state == ("committed" if commit_at_store else "active")
        assert not outcome.exit_complete
        assert case.originals[0].terminal_release_complete is False
        try:
            return native_effect(record, cleanup, token)
        except BaseException as error:
            seen.effect_errors.append(error)
            raise

    def observe_ack(record, cleanup, token):
        assert record is case.owner.record and cleanup is case.cleanup
        assert asyncio.current_task() is cleanup.owner
        attempt = case.slot.route_removal
        assert attempt is case.preparations[0] and attempt.token is token
        original = case.originals[0]
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.exit_complete is True
        assert outcome.state == ("committed" if commit_at_store else "rolled_back")
        assert outcome.transaction_id == attempt.transaction_id == seen.stores[0]
        assert original.terminal_release_complete is True
        assert original._sync is None and original._task_owner is None
        assert not original._owns_lock and not original._owner_claimed
        assert attempt.original is original and attempt.owner is cleanup.owner
        assert attempt.bound and attempt.sealed and attempt.claimed
        assert attempt.capture is not None and attempt.capture[0] == "unsent"
        assert attempt.candidate is None
        before = _cleanup_completion_state(case.slot, cleanup)
        result = native_ack(record, cleanup, token)
        assert result == ("unresolved" if commit_at_store else "rolled_back")
        assert _cleanup_completion_state(case.slot, cleanup) == before
        assert _cursor(case.owner) == case.cursor
        if commit_at_store:
            assert case.slot.route_removal is attempt and attempt.original is original
            assert case.slot.route_removal_ack is None
        else:
            assert case.slot.route_removal is None and attempt.original is None
            assert case.slot.route_removal_ack == (token, "rolled_back")
        seen.acknowledgements.append((result, outcome.transaction_id, asyncio.current_task()))
        return result

    patch.setattr(UnitOfWork, "commit", observe_commit)
    patch.setattr(AsyncUnitOfWork, "commit", observe_async_commit)
    patch.setattr(effects, "schedule_after_commit", observe_schedule)
    patch.setattr(facet_type, "_record_route_removal_candidate", suppress_candidate)
    patch.setattr(handoff, "_status_route_effect", observe_effect)
    patch.setattr(handoff, "_status_ack_route_original", observe_ack)
    return seen


@pytest.mark.parametrize(
    "commit_at_store",
    [False, True],
    ids=["candidate-gap-blocks-outbox-and-commit", "committed-gap-remains-unresolved"],
)
async def test_owned_route_missing_candidate_safety_gates(
    database, route_clock, catalog, budget_evidence, monkeypatch, commit_at_store
):
    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
        before = await _snapshot(database)
        lease = case.owner.record.lease
        producer_signal = case.owner.record.producer_quiescent
        case.probe_unknown = commit_at_store
        with monkeypatch.context() as patch:
            seen = _install_candidate_gap(case, patch, commit_at_store=commit_at_store)
            cleanup = _request_cleanup(case)
            await _wait_event(case.route_finished)
            await _quiesce_producer_once(case)

        assert len(seen.stores) == len(case.originals) == len(case.preparations) == 1
        assert seen.commits == (seen.stores if commit_at_store else [])
        assert seen.async_commits == [] and seen.schedules == []
        assert len(seen.effect_errors) == 1
        primary = seen.effect_errors[0]
        assert isinstance(primary, PermissionError)
        assert case.route_errors == [primary]
        assert case.route_tasks == case.factory_tasks == [cleanup.owner]
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done()
        result = cleanup.settlement.result()
        assert result is cleanup.owner.result() and result.error is primary
        assert getattr(case.body_primary, "__notes__", ()) == [
            f"additional search cleanup failure: {type(primary).__name__}"
        ]
        assert case.slot.acknowledged_cause_generation == 0
        assert cleanup.acknowledged_cause_generation == 0
        assert cleanup.applied_scopes == set()
        assert case.owner.record.status is case.slot
        assert not case.slot.retired and case.slot.finish_permit is None
        assert _cursor(case.owner) == case.cursor
        assert case.signals == [] and case.network_calls == []
        original = case.originals[0]
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.exit_complete is True
        expected_state = "committed" if commit_at_store else "rolled_back"
        assert outcome.state == expected_state
        assert outcome.transaction_id == seen.stores[0]
        assert original.terminal_release_complete is True
        assert original._sync is None and original._task_owner is None
        assert not original._owns_lock and not original._owner_claimed
        assert not database.factory._transaction_lock.locked()
        assert database.factory._active_owner is None
        disposition = "unresolved" if commit_at_store else "rolled_back"
        assert seen.acknowledgements == [(disposition, outcome.transaction_id, cleanup.owner)]
        attempt = case.preparations[0]
        assert attempt.settlement.done() and attempt.candidate is None

        if not commit_at_store:
            assert case.pending_probes == []
            assert case.slot.route_removal is None
            assert case.slot.route_removal_ack == (attempt.token, "rolled_back")
            assert attempt.original is None
            assert case.owner.record.lease is None and case.owner.record.cleanup is None
            assert await _snapshot(database) == before
            return

        # The harness already probed finish/replay in the actual cleanup task,
        # after native release and the real unresolved acknowledgement.
        assert len(case.pending_probes) == 1
        assert case.pending_probes[0][0] is attempt
        assert case.pending_probes[0][1] is cleanup.owner
        assert case.slot.route_removal is attempt and attempt.original is original
        assert attempt.owner is cleanup.owner and attempt.transaction_id == outcome.transaction_id
        assert attempt.bound and attempt.sealed and attempt.claimed
        assert attempt.capture is not None and attempt.ownership is not None
        assert case.slot.route_removal_ack is None
        assert case.owner.handoff.status._pending(case.slot) is attempt.settlement
        assert case.owner.record.lease is lease and case.owner.record.cleanup is cleanup
        assert case.owner.record.producer_quiescent is producer_signal
        assert producer_signal.done() and not case.slot.finish_attempted

        async with database.factory() as read_original:
            events = await SearchRouteRevocationOutbox().pending_in_uow(read_original)
            assert len(events) == 0

            def read(transaction):
                assert transaction.exec_driver_sql(
                    "SELECT 1 FROM runtime_settings WHERE key=?",
                    (SqlSearchRouteAuthorizations._key(case.route.route_authorization_id),),
                ).fetchone() is None
                assert transaction.exec_driver_sql(
                    "SELECT 1 FROM search_status_route_index WHERE route_authorization_id=?",
                    (case.route.route_authorization_id.bytes,),
                ).fetchone() is None
                assert tuple(transaction.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(case.route.budget_reservation_id),),
                ).one()) == ("released", "finished")
                selected = case.owner.repository.select_in_uow(
                    transaction, household_id=case.route.household_id
                )
                assert selected is not None and selected.operation_key == case.cursor[0]
                assert selected.revision == case.cursor[1] + 1
                assert selected.phase == "closing"
                assert selected.route_authorization_id is None
                assert selected.reservation_id == case.route.budget_reservation_id

            await read_original.run_sync(read)

        # Independent SQL inspection grants neither recovery nor acknowledgement.
        assert original.transaction_outcome == outcome
        assert case.slot.route_removal is attempt and attempt.original is original
        assert attempt.candidate is None and case.slot.route_removal_ack is None
        assert _cursor(case.owner) == case.cursor and not case.slot.finish_attempted
        assert case.owner.record.cleanup is cleanup and case.owner.record.lease is lease
        assert len(case.factory_tasks) == 1
```

## Release limitations

This is source inspection and proposed code only; nothing was executed or
validated by Python, pytest or static tooling. Root must inspect and release the
module against the final adopted interfaces. No production change is proposed.
The existing fixture teardown is reused unchanged; the test verifies native
release and retained ownership before leaving `_entry_case`, and neither test
adds native recovery or acknowledgement from its producer task. The committed
variant intentionally leaves the logical attempt unresolved even though every
native resource is released. This packet covers the ordinary unsent candidate
gap only; it does not expand preservation, historical or terminal-completion work.
