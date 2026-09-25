# Real next-turn admission while receipt completion remains unresolved

2026-09-23. SOURCE-ONLY proposed supplement. No production/test edit, Python,
import, SQL, test or static execution is authorized by this document. Runtime
ownership remains with `receipt_wiring_implementation`. Root must read and
incorporate this supplement before releasing any of its proposed tests.

The durable receipt-authentication proposal remains unanswered. This supplement
does not adopt that design, make the completion writers implementation-ready,
or replace any existing signed-byte drift case.

## Source finding and exact ownership boundary

`OperationLease.finish_body` unbinds the actual body, marks it finished, releases
finished retained resources and releases its tracker entry. In these scenarios,
all earlier receipt originals were awaited and exited before actual
`handoff.finish`; no retained work remains. The completion original is created
after this successful real body finish. `AsyncUnitOfWork` has its own native
task owner and does not add an operation-tracker attachment.

Consequently, all five requested completion-original states permit the real
tracker sequence `seal_turn(A) -> require_drained() -> retire_turn(A) ->
admit_turn(B, real privacy permit)`. That tracker admission does not retire A's
search-status slot. `handoff.begin(B)` must still reject the distinct B binding
while `previous.status.retired` is false. Finish-owned bind/ack/retry uses the
captured slot/token/task witness, not the retired A admission resolver.

The proposed resolver below deliberately accepts only B. If an A completion
writer mistakenly re-enters the live-body resolver, the assertion exposes it.
No new graph, household, session, privacy authority, bridge, repository or
native database factory is created to avoid A.

A different state—`finish_body` raises before it releases the actual lease—does
not support this retirement sequence: `require_drained()` and `retire_turn()`
raise `operation_pending`. The final test proves that earlier gate, then does
resource-only release without another `handoff.finish` or any completion SQL.
It is not counted as a real-B process-fence case.

## Proposed module and complete code

Create `tests/integration/search/test_search_status_next_admission_faults.py`
with the following code only after the prerequisite test modules from the two
fragments are installed under a separate root release:

- `search-receipt-completion-test-plan-fragment.md` supplies
  `tests/integration/search/test_search_receipt_completion.py::_state` and
  `_assert_retired`. `_state` returns exact primitive current/household/index
  rows and receipt/route/reservation/budget-turn/call/ledger/consume snapshots.
- `search-receipt-completion-fault-plan-fragment.md` supplies
  `tests/integration/search/test_search_status_completion_shells.py::_case`,
  `_fault`, `_observe`, `_assert_terminal`, `_sources`, `DECISIONS`, `Primary`
  and `forbidden`. These are complete helpers in that fragment, not new stubs.
  `_case` produces the real signed receipt; `_fault` forwards native calls and
  raises at real delivery/close boundaries; `_observe` forwards actual
  finish/bind/ack and records their real task/original identities.

The helper below aligns the existing two observing factory references before
capturing graph identity. It uses the already-existing handoff observer, which
returns `database.factory()` originals directly; it introduces no new factory
or ownership wrapper.

```python
"""Real same-household B remains fenced until A's real completion is acknowledged."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.engine import Connection
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.services.privacy.operation_lifetime import OperationLease
from tuntun_core.services.providers.privacy_admission import capture_privacy_permit
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_core.services.search.status_writes import SearchStatusMutationPermit
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch

from tests.fixtures.search_answer_path import _provider_context
from tests.integration.search.test_search_receipt_completion import _assert_retired, _state
from tests.integration.search.test_search_status_answer_path import _ReceiptFactory
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_completion_shells import (
    DECISIONS,
    Primary,
    _assert_terminal,
    _case,
    _fault,
    _observe,
    _sources,
    forbidden,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


def _graph(f):
    return (
        f.workflow,
        f.handoff,
        f.bridge,
        f.repository,
        f.database.factory,
        f.handoff._uow_factory,
        f.workflow._uow_factory,
        f.tracker,
        f.privacy,
    )


def _finish_a_and_admit_real_b(f):
    # _case's existing native observer is shared by both lexical writers.
    f.workflow._uow_factory = f.handoff._uow_factory
    graph = _graph(f)
    a_record, a_admission = f.record, f.admission
    assert f.handoff.current is a_record
    assert a_record.status.cursor.revision == 6
    assert a_record.status.attempt is None
    permit = f.handoff.finish(a_record, "SUCCEEDED")
    assert type(permit) is SearchStatusMutationPermit
    assert permit._owner_kind == "finish" and permit._event == "mark_cleanup_complete"
    assert permit._expected_revision == 6
    assert a_record.lease is None and a_record.cleanup is None
    assert not a_record.status.retired
    assert a_record.status.finish_permit is permit
    assert a_record.status.finish_owner_ref() is asyncio.current_task()
    assert f.tracker.require_active_turn(
        household_id=a_admission.household_id, turn_id=a_admission.turn_id
    ) is a_record.binding

    drain = f.tracker.seal_turn(a_record.binding)
    drain.require_drained()
    f.tracker.retire_turn(a_record.binding)
    with pytest.raises(RuntimeError, match="^operation_unknown_turn$"):
        f.tracker.require_active_turn(
            household_id=a_admission.household_id, turn_id=a_admission.turn_id
        )
    b_admission = SessionAdmission(
        a_admission.household_id,
        uuid4(),
        context_session_id=a_admission.context_session_id,
    )
    b_binding = f.tracker.admit_turn(
        household_id=b_admission.household_id,
        turn_id=b_admission.turn_id,
        permit=capture_privacy_permit(f.privacy),
    )
    assert b_binding is not a_record.binding
    assert b_admission.household_id == a_admission.household_id
    assert b_admission.turn_id != a_admission.turn_id
    assert b_admission.context_session_id == a_admission.context_session_id
    f.admission = b_admission

    def resolve(turn_id):
        assert turn_id == b_admission.turn_id, "A finisher re-entered a retired body resolver"
        return b_admission

    f.workflow._resolve_admission = resolve
    f.handoff.resolve_admission = resolve
    assert f.tracker.require_active_turn(
        household_id=b_admission.household_id, turn_id=b_admission.turn_id
    ) is b_binding
    assert f.handoff.current is a_record and not a_record.status.retired
    return permit, SimpleNamespace(
        admission=b_admission,
        binding=b_binding,
        a_record=a_record,
        a_admission=a_admission,
        a_route=f.route,
        a_store=f.receipts,
        a_receipt=f.receipt,
        graph=graph,
        resolver=resolve,
    )


async def _deny_real_b_without_work(f, b, monkeypatch):
    assert f.admission is b.admission
    assert f.handoff.current is b.a_record
    assert f.workflow._resolve_admission is f.handoff.resolve_admission is b.resolver
    assert f.tracker.require_active_turn(
        household_id=b.admission.household_id, turn_id=b.admission.turn_id
    ) is b.binding
    counts = dict(factory=0, sql=0, repository=0, start=0, authority=0, adapter=0, provider=0)
    original_count, ack_count, finish_count = (
        len(f.mutation_originals), len(f.acks), len(f.finishes)
    )
    assert finish_count == 1

    def factory(*args, **kwargs):
        counts["factory"] += 1
        raise AssertionError("denied B attempted a native original")

    def sql(*args, **kwargs):
        counts["sql"] += 1
        raise AssertionError("denied B attempted SQL")

    def repository(*args, **kwargs):
        counts["repository"] += 1
        raise AssertionError("denied B attempted a status/source write")

    async def start(*args, **kwargs):
        counts["start"] += 1
        raise AssertionError("denied B entered its start writer")

    async def authority(*args, **kwargs):
        counts["authority"] += 1
        raise AssertionError("denied B prepared authority")

    async def adapter(*args, **kwargs):
        counts["adapter"] += 1
        raise AssertionError("denied B entered provider execution")

    async def provider(*args, **kwargs):
        counts["provider"] += 1
        raise AssertionError("denied B dispatched a provider request")

    with monkeypatch.context() as patch:
        patch.setattr(AsyncUnitOfWorkFactory, "__call__", factory)
        patch.setattr(Connection, "exec_driver_sql", sql)
        patch.setattr(SqlSearchStatusRepository, "start_in_uow", repository)
        patch.setattr(f.workflow, "_start_status", start)
        patch.setattr(f.workflow._authority_provider, "prepare", authority)
        patch.setattr(f.adapter, "search", adapter)
        patch.setattr(f.adapter._client.responses, "create", provider)
        with pytest.raises(PermissionError, match="^search_operation_already_used$"):
            await f.workflow.decide(b.admission.turn_id, _provider_context())

    assert counts == dict(
        factory=0, sql=0, repository=0, start=0, authority=0, adapter=0, provider=0
    )
    assert (len(f.mutation_originals), len(f.acks), len(f.finishes)) == (
        original_count, ack_count, finish_count
    )
    assert f.handoff.current is b.a_record and not b.a_record.status.retired
    assert f.tracker._entries == {}
    assert all(actual is expected for actual, expected in zip(_graph(f), b.graph, strict=True))


async def _assert_no_b_storage(f, b):
    # Call only after the original has fully exited or recovered in its real owner.
    def read(tx):
        return (
            tx.exec_driver_sql(
                "SELECT COUNT(*) FROM search_status_current WHERE household_id=? AND turn_id=?",
                (b.admission.household_id.bytes, b.admission.turn_id.bytes),
            ).scalar_one(),
            tx.exec_driver_sql(
                "SELECT COUNT(*) FROM search_status_route_index WHERE household_id=? AND turn_id=?",
                (b.admission.household_id.bytes, b.admission.turn_id.bytes),
            ).scalar_one(),
            tx.exec_driver_sql(
                "SELECT COUNT(*) FROM runtime_settings WHERE key=?",
                (f"search.receipt.{b.admission.turn_id}",),
            ).scalar_one(),
            tx.exec_driver_sql(
                "SELECT COUNT(*) FROM runtime_settings "
                "WHERE key LIKE 'search.route.authorization.%' "
                "AND json_extract(value_json,'$.turn_id')=?",
                (str(b.admission.turn_id),),
            ).scalar_one(),
            tx.exec_driver_sql(
                "SELECT COUNT(*) FROM runtime_settings WHERE key LIKE 'budget.turn.%' "
                "AND json_extract(value_json,'$.turn_id')=?",
                (str(b.admission.turn_id),),
            ).scalar_one(),
        )

    async with f.database.factory() as original:
        counts = await original.run_sync(read)
        await original.rollback()
    assert counts == (0, 0, 0, 0, 0)
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete


def _a_originals_and_acks(f, permit, expected_states):
    task = asyncio.current_task()
    bound = [entry for entry in f.bound if entry[0] is permit]
    acknowledgments = [entry for entry in f.acks if entry[0] is permit]
    assert bound and all(entry[2] is task for entry in bound)
    assert [entry[3] for entry in acknowledgments] == expected_states
    assert all(entry[4] is task for entry in acknowledgments)
    assert all(any(entry[1] is item[1] for item in bound) for entry in acknowledgments)
    assert len([entry for entry in f.finishes if entry[0] is permit]) == 1
    return [entry[1] for entry in bound]


async def _run_real_b_after_completion(f, b, permit, before):
    # Durable rows are evidence checked after process retirement; their bit alone
    # is never used to admit B or bypass the still-current A status slot.
    await _assert_terminal(f, 7)
    assert f.record is b.a_record and f.handoff.current is b.a_record
    assert f.record.status.retired
    assert len(f.finishes) == 1 and f.finishes[0][0] is permit
    assert _sources(await _snapshot(f.database)) == _sources(before)
    await _assert_no_b_storage(f, b)
    a_done = await _state(f.database, b.a_route)
    assert a_done["current"]["cleanup_complete"] == 1
    assert a_done["current"]["revision"] == a_done["index"]["revision"] == 7
    assert await b.a_store.load_for_turn(b.a_admission.turn_id) == b.a_receipt
    assert all(actual is expected for actual, expected in zip(_graph(f), b.graph, strict=True))

    b_branch = "no_sources" if b.a_receipt.decision_code == DECISIONS[0] else "answer"
    b_decision = DECISIONS[1] if b_branch == "no_sources" else DECISIONS[0]
    f.workflow._orchestrator_factory = _ReceiptFactory(f, b_branch)
    plan = await f.workflow.decide(b.admission.turn_id, _provider_context())
    assert type(plan) is ControlledSearchPlannedBranch
    b_record = f.handoff.current
    assert b_record is not b.a_record and b_record.binding is b.binding
    assert b_record.admission == b.admission
    admitted = await _state(f.database, b.a_route)
    assert admitted["index"] == a_done["index"]
    assert admitted["sources"] == a_done["sources"]
    assert admitted["current"]["household_id"] == b.admission.household_id.bytes
    assert admitted["current"]["turn_id"] == b.admission.turn_id.bytes
    assert admitted["current"]["admission_sequence"] == a_done["current"]["admission_sequence"] + 1
    assert await f.workflow.answer(b.admission.turn_id, plan) is not None
    _assert_retired(b_record)
    b_receipt = await f.receipts.load_for_turn(b.admission.turn_id)
    assert b_receipt.decision_code == b_decision
    b_done = await _state(f.database, plan.route)
    assert b_done["current"]["cleanup_complete"] == 1
    assert b_done["current"]["revision"] == b_done["index"]["revision"] == 7
    retained = await _state(f.database, b.a_route)
    assert retained["index"] == a_done["index"]
    assert retained["sources"] == a_done["sources"]
    assert await b.a_store.load_for_turn(b.a_admission.turn_id) == b.a_receipt
    assert len([entry for entry in f.finishes if entry[0] is permit]) == 1
    assert len(f.finishes) == 2 and f.finishes[1][0] is not permit
    assert all(actual is expected for actual, expected in zip(_graph(f), b.graph, strict=True))


@pytest.mark.parametrize("decision", DECISIONS)
@pytest.mark.parametrize("boundary", ("committed_not_exited", "exited_not_acknowledged"))
async def test_real_b_is_denied_at_each_native_completion_delivery_boundary(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision, boundary,
):
    async with _case(database, route_clock, catalog, budget_evidence, decision) as f:
        before = await _snapshot(database)
        native_commit, native_exit = AsyncUnitOfWork.commit, AsyncUnitOfWork.__aexit__
        seen = []
        with _observe(f, monkeypatch):
            permit, b = _finish_a_and_admit_real_b(f)
            task = asyncio.current_task()

            async def check_boundary(original):
                assert asyncio.current_task() is task
                assert f.record.status.attempt.permit is permit
                assert f.record.status.attempt.original is original
                assert f.record.status.finish_owner_ref() is task
                outcome = original.transaction_outcome
                assert outcome.state == "committed"
                assert outcome.exit_complete == (boundary == "exited_not_acknowledged")
                assert not any(entry[0] is permit for entry in f.acks)
                seen.append((original, outcome, task))
                # No second factory read while the first boundary owns its lock.
                await _deny_real_b_without_work(f, b, monkeypatch)

            async def committed(original):
                result = await native_commit(original)
                if original in f.mutation_originals:
                    await check_boundary(original)
                return result

            async def exited(original, *args):
                result = await native_exit(original, *args)
                if original in f.mutation_originals:
                    await check_boundary(original)
                return result

            with monkeypatch.context() as patch:
                patch.setattr(_OperationHandoff, "finish", forbidden)
                if boundary == "committed_not_exited":
                    patch.setattr(AsyncUnitOfWork, "commit", committed)
                else:
                    patch.setattr(AsyncUnitOfWork, "__aexit__", exited)
                await f.handoff._write_receipt_completion(f.record, ownership=permit)
            assert len(seen) == 1
            originals = _a_originals_and_acks(f, permit, ["committed"])
            assert originals == [seen[0][0]]
            assert originals[0].transaction_outcome.exit_complete
            await _run_real_b_after_completion(f, b, permit, before)


@pytest.mark.parametrize("decision", DECISIONS)
async def test_real_b_stays_denied_after_completion_rollback_until_exact_finisher_retry(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision,
):
    async with _case(database, route_clock, catalog, budget_evidence, decision) as f:
        before = await _snapshot(database)
        primary = Primary("completion worker result delivery failed")
        with _observe(f, monkeypatch):
            permit, b = _finish_a_and_admit_real_b(f)
            with _fault(f, monkeypatch, "worker_delivery", primary):
                with pytest.raises(Primary) as caught:
                    await f.handoff._write_receipt_completion(f.record, ownership=permit)
                assert caught.value is primary
            originals = _a_originals_and_acks(f, permit, ["rolled_back"])
            assert len(originals) == 1
            assert originals[0].transaction_outcome.state == "rolled_back"
            assert originals[0].transaction_outcome.exit_complete
            assert f.record.status.acknowledged is permit
            assert f.record.status.acknowledgment == "rolled_back"
            assert await _snapshot(database) == before
            await _deny_real_b_without_work(f, b, monkeypatch)
            assert await _snapshot(database) == before
            await _assert_no_b_storage(f, b)

            f.handoff.status_retry(f.record, permit)
            with monkeypatch.context() as patch:
                patch.setattr(_OperationHandoff, "finish", forbidden)
                await f.handoff._write_receipt_completion(f.record, ownership=permit)
            originals = _a_originals_and_acks(f, permit, ["rolled_back", "committed"])
            assert len(originals) == 2 and originals[0] is not originals[1]
            assert originals[1].transaction_outcome.state == "committed"
            assert originals[1].transaction_outcome.exit_complete
            await _run_real_b_after_completion(f, b, permit, before)


@pytest.mark.parametrize("decision", DECISIONS)
@pytest.mark.parametrize("fault", ("unknown", "rollback_unknown"))
async def test_real_b_remains_denied_for_native_unknown_outcome_even_after_full_exit(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision, fault,
):
    async with _case(database, route_clock, catalog, budget_evidence, decision) as f:
        before = await _snapshot(database)
        primary = Primary("native terminal delivery is unknown")
        with _observe(f, monkeypatch):
            permit, b = _finish_a_and_admit_real_b(f)
            with _fault(f, monkeypatch, fault, primary):
                with pytest.raises(Primary) as caught:
                    await f.handoff._write_receipt_completion(f.record, ownership=permit)
                assert caught.value is primary
                originals = _a_originals_and_acks(f, permit, ["unresolved"])
                assert len(originals) == 1
                original = originals[0]
                assert original.transaction_outcome.state == "unknown"
                assert original.transaction_outcome.exit_complete
                # Assert the genuine B fence inside the fault scenario, before
                # any additional ack, retry, recovery or source observation.
                await _deny_real_b_without_work(f, b, monkeypatch)
            originals = _a_originals_and_acks(f, permit, ["unresolved"])
            assert len(originals) == 1
            original = originals[0]
            assert original.transaction_outcome.state == "unknown"
            assert original.transaction_outcome.exit_complete and original._sync is None
            assert f.record.status.attempt.permit is permit
            assert f.record.status.attempt.original is original
            assert f.record.status.finish_owner_ref() is asyncio.current_task()
            after = await _snapshot(database)
            assert _sources(after) == _sources(before)
            raw = await _state(database, b.a_route)
            expected_revision = 7 if fault == "unknown" else 6
            assert raw["current"]["revision"] == raw["index"]["revision"] == expected_revision
            assert raw["current"]["cleanup_complete"] == int(fault == "unknown")
            await _deny_real_b_without_work(f, b, monkeypatch)
            assert await _snapshot(database) == after
            await _assert_no_b_storage(f, b)
            assert f.handoff.status_acknowledge(f.record, permit) == "unresolved"
            with pytest.raises(PermissionError):
                f.handoff.status_retry(f.record, permit)
            assert f.handoff.current is b.a_record and not b.a_record.status.retired
            assert len(f.mutation_originals) == 1
            assert len(f.finishes) == 1
            # No positive B is possible: full exit did not resolve native outcome.
            # Release only B's empty test admission, preserving A's fenced slot.
            f.tracker.seal_turn(b.binding).require_drained()
            f.tracker.retire_turn(b.binding)
            assert f.handoff.current is b.a_record and not b.a_record.status.retired


@pytest.mark.parametrize("decision", DECISIONS)
@pytest.mark.parametrize("fault", ("incomplete_exit", "secondary_recovery", "secondary_ack"))
async def test_real_b_is_denied_before_any_secondary_failure_recovery_or_ack(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision, fault,
):
    async with _case(database, route_clock, catalog, budget_evidence, decision) as f:
        before = await _snapshot(database)
        primary = Primary("native connection close incomplete")
        with _observe(f, monkeypatch):
            permit, b = _finish_a_and_admit_real_b(f)
            task = asyncio.current_task()
            native_exit, native_aclose = AsyncUnitOfWork.__aexit__, AsyncUnitOfWork.aclose
            lexical_exits = []

            async def observed_exit(original, *args):
                try:
                    return await native_exit(original, *args)
                finally:
                    if original in f.mutation_originals:
                        lexical_exits.append(
                            ("exit", original, asyncio.current_task(),
                             original.transaction_outcome.exit_complete)
                        )

            async def observed_aclose(original):
                try:
                    return await native_aclose(original)
                finally:
                    if original in f.mutation_originals:
                        lexical_exits.append(
                            ("aclose", original, asyncio.current_task(),
                             original.transaction_outcome.exit_complete)
                        )

            expected_state = "committed" if fault == "incomplete_exit" else "rolled_back"
            expected_acks = [] if fault == "secondary_ack" else ["unresolved"]
            with monkeypatch.context() as observed:
                observed.setattr(AsyncUnitOfWork, "__aexit__", observed_exit)
                observed.setattr(AsyncUnitOfWork, "aclose", observed_aclose)
                with _fault(f, monkeypatch, fault, primary):
                    with pytest.raises(Primary) as caught:
                        await f.handoff._write_receipt_completion(f.record, ownership=permit)
                    assert caught.value is primary
                    originals = _a_originals_and_acks(f, permit, expected_acks)
                    assert len(originals) == 1
                    original = originals[0]
                    assert original.transaction_outcome.state == expected_state
                    assert f.record.status.attempt.original is original
                    if fault == "secondary_ack":
                        assert original.transaction_outcome.exit_complete
                        assert original._sync is None
                        assert lexical_exits == [("exit", original, task, True)]
                    else:
                        assert not original.transaction_outcome.exit_complete
                        assert original._sync is not None
                        assert database.factory._transaction_lock.locked()
                        # The lexical shell genuinely attempted both operations;
                        # later recovery cannot conceal a missing shell cleanup.
                        assert lexical_exits == [
                            ("exit", original, task, False),
                            ("aclose", original, task, False),
                        ]
                    if fault.startswith("secondary_"):
                        assert primary.__notes__
                        assert all("PRIVATE" not in note for note in primary.__notes__)
                    # Mandatory denial before restoring faults or repairing the
                    # exact original. Locked variants do no snapshot read here.
                    await _deny_real_b_without_work(f, b, monkeypatch)

            assert asyncio.current_task() is task
            with monkeypatch.context() as patch:
                patch.setattr(_OperationHandoff, "finish", forbidden)
                if fault != "secondary_ack":
                    # Explicit single-original recovery by its actual finisher,
                    # after the unrecovered state and B denial were asserted.
                    await original.aclose()
                assert original.transaction_outcome.state == expected_state
                assert original.transaction_outcome.exit_complete
                assert original._sync is None
                assert f.record.status.attempt.original is original
                # Full exit alone is still insufficient: the actual ack is next.
                await _deny_real_b_without_work(f, b, monkeypatch)
                assert f.handoff.status_acknowledge(f.record, permit) == expected_state
                if expected_state == "rolled_back":
                    assert await _snapshot(database) == before
                    await _deny_real_b_without_work(f, b, monkeypatch)
                    f.handoff.status_retry(f.record, permit)
                    await f.handoff._write_receipt_completion(f.record, ownership=permit)
            expected_acks.append(expected_state)
            if expected_state == "rolled_back":
                expected_acks.append("committed")
            originals = _a_originals_and_acks(f, permit, expected_acks)
            assert originals[0] is original
            if expected_state == "committed":
                assert originals == [original]
            else:
                assert len(originals) == 2 and originals[1] is not original
                assert originals[1].transaction_outcome.state == "committed"
                assert originals[1].transaction_outcome.exit_complete
            await _run_real_b_after_completion(f, b, permit, before)


@pytest.mark.parametrize("decision", DECISIONS)
async def test_pre_release_finish_failure_cannot_retire_a_to_admit_a_replacement(
    database, route_clock, catalog, budget_evidence, monkeypatch, decision,
):
    async with _case(database, route_clock, catalog, budget_evidence, decision) as f:
        before = await _snapshot(database)
        lease, native_finish = f.record.lease, OperationLease.finish_body
        primary, calls = Primary("finish failed before native body release"), []

        def fail_before_release(body):
            if body is lease:
                calls.append(body)
                raise primary
            return native_finish(body)

        with monkeypatch.context() as patch:
            patch.setattr(OperationLease, "finish_body", fail_before_release)
            with pytest.raises(Primary) as caught:
                f.handoff.finish(f.record, "SUCCEEDED")
            assert caught.value is primary
        assert calls == [lease]
        assert f.record.lease is lease and not lease._finished
        assert f.record.status.finish_permit is None and not f.record.status.retired
        drain = f.tracker.seal_turn(f.record.binding)
        with pytest.raises(RuntimeError, match="^operation_pending$"):
            drain.require_drained()
        with pytest.raises(RuntimeError, match="^operation_pending$"):
            f.tracker.retire_turn(f.record.binding)
        assert f.admission.turn_id == f.route.turn_id
        assert f.mutation_originals == []
        assert await _snapshot(database) == before
        # Same-task resource release only; finish is not called a second time.
        lease.finish_body()
        drain.require_drained()
        assert f.record.status.finish_permit is None and not f.record.status.retired
        assert await _snapshot(database) == before
```

## Coverage, execution prerequisites and limitations

The module defines eighteen parameterized cases: four forwarding delivery
boundaries, two affirmative-rollback/retry cases, four actual unknown terminal
outcomes, six incomplete-exit/secondary-recovery/secondary-ack cases and two
pre-release tracker-gate cases. The first sixteen attempt distinct B after genuine tracker admission.
The last two deliberately cannot reach B because real drain proof is absent.

For the first boundary and incomplete exit, the exact A original still holds
the native factory lock. The denial helper only invokes the real `workflow.decide`
with B's admission; fail-if-called counters cover original creation, SQL,
repository start, authority preparation, adapter execution and actual provider
client dispatch. It performs no snapshot read. Exact whole-database/source
snapshots and B-source absence queries occur only after same-owner exit or
recovery. The positive B path follows committed/full-exit/ack retirement and
preserves A's signed-source/accounting/index bytes through B admission and answer.

The secondary-failure test does not use a generic drain-all-originals loop.
It first observes the real lexical exit and required native `aclose` recovery
attempts in A's finishing task, proves they remain incomplete where injected,
and attempts B before restoring faults. Later explicit recovery names only that
captured original, remains in its finisher, and cannot satisfy or replace the
earlier lexical-cleanup or unrecovered-denial assertions. The secondary-ack case
does not call `aclose` because native exit already completed; it proves B denial
before actual acknowledgment and again after affirmative rollback ack before
the explicit same-permit retry.

Unknown outcomes intentionally never produce positive B. A real driver commit
followed by delivery failure can leave SQL cleanup=true while native outcome is
unknown; the test requires B rejection despite that bit. The rollback-unknown
variant covers cleanup=false with the same unresolved process fence. Neither
case assigns an outcome, takes over the finisher, retries an unresolved token,
calls finish again or invents restart ownership.

Root must first settle the outstanding durable receipt-authentication design,
install the complete prerequisite helpers, and implement/release the adopted
phase-specific writer and completed-predecessor replacement under the sole
runtime owner. These tests depend on authentic writer behavior and real retained
receipt validation; constructor-only success cannot satisfy them. Their expected
RED/GREEN and full affected-suite results must be recorded by that owner later.

Source-only self-review checked the actual `OperationLease.finish_body`,
`TurnDrain.require_drained`, tracker `seal_turn`/`retire_turn`/`admit_turn`,
handoff `begin`/finish-owned `_status_owner`, bridge `_finish_owner`/`_retry`,
and native commit/rollback/exit/aclose signatures. No runtime validation was
performed; the unresolved authentication dependency remains explicit.
