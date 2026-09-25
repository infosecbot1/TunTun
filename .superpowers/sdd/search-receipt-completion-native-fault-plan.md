# Receipt Close and Completion Native Fault Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans only after ROOT's coherent plan review and release. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Prove real close/completion originals, finite cause processing, actual finishing ownership and retained unresolved custody without test-side repair hiding production failures.

**Architecture:** A new test module reuses the existing captured receipt fixture, real producer, native original factory and actual owned route lifecycle. Scoped forwarding injectors perturb only one selected close/completion original. Fault children exit normally with any intentional original/session/database hold still rooted; successful cause and owner tests use ordinary captured fixture finalization.

**Tech Stack:** Existing Python 3.12, asyncio, pytest, SQLAlchemy/SQLCipher, real captured subject/session fixtures; no new dependencies.

## Global Constraints

- Plan only. Own only this Markdown artifact; no Python edits or imports, runtime, collection, lint/format, Git, installs, network, installed DB/auth/robot/VPN, deletion or cleanup by this planning worker.
- ROOT alone executes the finite tests after release using its accepted scratch/native terminal launcher. UNKNOWN73 remains accepted historical evidence and unchanged.
- Preserve actual producer proof, claimed original, native transaction outcomes, full exit, actual resource calls, weak finishing task identity and process/subject authority. No fabricated permit, candidate, successful finish, cleanup result, source or outcome.
- Never interpret fixture finalization's `aclose` as proof the shell recovered. Assert shell terminal state inside the injector before patch restoration or fixture finalization. Intentional incomplete originals remain faulted through finalizer attempts.
- A(X)->B(X) complete subject capture and SQL replacement, interleaving/restart, receipt tamper and normal answer/ordinary-close outcome matrices are in ROOT's other coordinated plans. This file covers genuine B admission denial during pending completion before recovery, not successful B replacement.
- No arbitrary-native-error automatic retry. The one explicit completion rollback test invokes existing same-owner `status_retry` after affirmative real rollback/full-exit acknowledgment.

## Source identities and implementation ownership

Base: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

After release create only `tests/integration/search/test_search_status_completion_native.py`. No existing Python fixture changes are needed. Complete file content is the concatenation of the Python blocks below in order.

```text
cbe946378fbcd42c44dfa64831845f1ab27713f5f7f5957e14d1090d86a372f9  .superpowers/sdd/search-receipt-completion-native-shells-plan.md
f951a012bcddd37d1c65ccc0efcdfb261c476fd39190c83a7cb8466c20cbe75e  .superpowers/sdd/search-receipt-completion-fault-review-adjudication.md
748449499ee96562cb1491aae0f8bcf315c433c916c533f17132a6c15baf22ff  tests/integration/search/test_search_status_answer_shells.py
348d63e73fefdb5c5b98bf2a65df193577ab5257ed7fd327eed2597610915b25  tests/integration/search/test_search_receipts.py
580c9d9362f464237afaad104ac290655e95f8fb152f86d4f7c19a00f9784880  tests/fixtures/search_answer_capture_observation.py
ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759  tests/fixtures/search_subject_capture.py
6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
```

Anchors: actual `_case` in answer-shell tests lines 65–175; actual ordinary-close lifecycle/quiescence recipe in receipt tests lines 495–530; `_worker_loop_action` in budget-shell tests line 67; native original entry/run/commit/rollback/aclose/exit at async UoW lines 327–475; `SessionManager.open` line 174; `handoff.begin` pre-subject rejection lines 507–534.

Consumed production interfaces:

```text
async _OperationHandoff._write_receipt_close(record, cleanup) -> Literal['committed','superseded']
async _OperationHandoff._complete_receipt(record, permit) -> None
async _OperationHandoff._acknowledge_receipt_causes(record, cleanup) -> None
_StatusSlot.receipt_witness, .completed_predecessor
```

The old fault fragment was consulted only for fault categories/forwarding and the accepted adjudication. Its unprepared/stale authority setup, old completion method, test-side blanket recovery and claim that missing exception import is behavioral RED are not reused. This module avoids importing newly proposed production symbols, so RED must be behavioral rather than collection failure.

This source-only correction addresses both P2 oracle findings in the independent native review `5647d0086899c19f4fea0fc1523046c14b7c200cafb0e50dd9c303fddc3878f7`, against this plan's beforeimage `029965fe7c968d40665421b63d9a09d74249ed4b528cae874480e7e77546ea78`. It adds exact invocation/forwarding, acknowledgment-time native outcome, secondary identity and CAS-hit assertions; durable current/index rows are checked separately from live acknowledgment before teardown. The finite selectors and 58-case count are unchanged. These are planned assertions, not executed evidence or an execution release.

## Task 1: Genuine setup, observations and exact child runner

- [ ] Add this complete initial block to the new test file.

```python
"""Real receipt close/completion native boundaries and genuine cause generations."""

from __future__ import annotations

import asyncio
import gc
import json
import os
import subprocess
import sys
import weakref
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.engine import Connection, Engine
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.search_status_repository import SearchStatusWriteConflict
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteTurnLifecycle,
)
from tuntun_core.services.search.status_writes import _WorkerFacet
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_status_answer_shells import _case
from tests.integration.search.test_search_status_budget_shell import _worker_loop_action
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]
_ROOTS = []
_MODULE = "tests.integration.search.test_search_status_completion_native"
_PATHS = ("close", "completion")
_FAULTS = (
    "factory", "connect", "entry_after", "bind_before", "worker_before", "cancel_before_claim",
    "worker_after", "cas_current", "cas_index", "commit_before", "commit_after",
    "cancel_after_commit", "exit_after", "exit_recovered", "ack_before", "ack_after",
    "unknown", "rollback_unknown", "incomplete", "secondary_exit",
    "secondary_recovery", "secondary_ack",
)
_PENDING = {"ack_before", "unknown", "rollback_unknown", "incomplete", "secondary_ack"}
_COMMITTED = {"commit_after", "cancel_after_commit", "exit_after", "exit_recovered", "ack_after"}
_FAULT_CASES = tuple((path, fault) for path in _PATHS for fault in _FAULTS) + (
    ("close", "factory_newcause"), ("close", "entry_after_newcause"),
    ("close", "ack_before_newcause"),
)


class _Primary(RuntimeError):
    def add_note(self, note):
        raise AssertionError("primary override must not run")


class _Secondary(RuntimeError):
    pass


@asynccontextmanager
async def _genuine(database, clock, pricing, evidence):
    async with _case(database, clock, pricing, evidence, "receipt", subject_mode="captured") as f:
        f.receipt = await f.receipts.record(
            f.draft, handoff=f.handoff, record=f.record, ownership=f.permit
        )
        assert _cursor(f)[1:5] == (6, "answered", True, False)
        assert f.record.status.receipt_witness is not None
        lifecycle = SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=SearchRouteRevocationEffects(
                f.identity_container.search_route_revocation_outbox
            ),
            clock=clock.now,
        )
        f.workflow._route_lifecycle = f.handoff.routes = lifecycle
        f.lifecycle = lifecycle
        assert f.handoff.citations is f.workflow._citation_registries
        yield f


def _quiesce(f):
    assert f.record.lease is not None and f.record.producer_quiescent is not None
    assert all(original.terminal_release_complete for original in f.originals)
    f.record.lease.suspend_body()
    f.handoff.status._suspend(f.record.status)
    f.record.producer_quiescent.set_result(None)


async def _rows(f):
    async with f.database.factory() as original:
        rows = await original.run_sync(lambda tx: (
            tuple(tx.exec_driver_sql(
                "SELECT revision,phase,validation_entered,cleanup_complete,"
                "context_session_id,receipt_id FROM search_status_current "
                "WHERE household_id=? AND operation_id=?",
                (f.admission.household_id.bytes, f.permit._key.operation_id.bytes),
            ).one()),
            tuple(tx.exec_driver_sql(
                "SELECT revision,phase,validation_entered,receipt_id "
                "FROM search_status_route_index WHERE route_authorization_id=?",
                (f.route.route_authorization_id.bytes,),
            ).one()),
        ))
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete
    return rows


def _sources(snapshot):
    return tuple(row for row in snapshot if row[0] not in {
        "search_status_current", "search_status_route_index",
    })


async def _terminal(f, revision):
    current, index = await _rows(f)
    assert current == (revision, "answered", 1, 1, None, f.receipt.receipt_id.bytes)
    assert index == (revision, "answered", 1, f.receipt.receipt_id.bytes)
    slot = f.record.status
    assert slot.retired and slot.finish_attempted
    assert slot.cursor is slot.start is slot.finish_permit is slot.finish_owner_ref is None
    assert slot.attempt is slot.body_task is slot.acknowledged is None
    assert slot.completed_predecessor.cursor.revision == revision
    assert canonical_bytes(await f.receipts.load_for_turn(f.route.turn_id)) == canonical_bytes(f.receipt)


async def _assert_real_b_denied(f):
    record, slot = f.record, f.record.status
    attempt = slot.attempt
    assert record.lease is None and slot.finish_attempted and not slot.retired
    assert attempt is not None and attempt.original is not None
    original = attempt.original
    graph = (f.handoff, f.bridge, f.repository, f.database.factory)
    count = len(f.capture_originals)
    assert await f.sessions.finish(f.admission.turn_id)
    if not f.admission.one_turn_context:
        assert await f.sessions.end_context_session(f.admission.context_session_id)
    admission = await f.sessions.open(
        f.admission.household_id, uuid4(), context_session_id=uuid4()
    )
    assert f.sessions.active is admission
    binding = f.tracker.require_active_turn(
        household_id=admission.household_id, turn_id=admission.turn_id
    )
    assert binding is not record.binding
    assert f.handoff.resolve_admission(admission.turn_id) is admission
    with pytest.raises(PermissionError) as caught:
        f.handoff.begin(admission.turn_id)
    assert caught.value.args == ("search_operation_already_used",)
    assert graph == (f.handoff, f.bridge, f.repository, f.database.factory)
    assert f.handoff.current is record and f.bridge._slot is slot
    assert slot.attempt is attempt and attempt.original is original
    assert len(f.capture_originals) == count and f.bridge._subject_preparation is None
    # B is genuinely admitted, but has no subject preparation or search owner.
    # Never pretend the A capture fixture now owns B or is session-finished.
    _ROOTS.append((admission, binding, graph, record, slot, attempt, original))


@pytest.mark.parametrize("path,fault", _FAULT_CASES)
async def test_native_shell_fault_child(tmp_path, path, fault):
    with subprocess.Popen(
        [sys.executable, "-m", _MODULE, path, fault, str(tmp_path.resolve())],
        cwd=Path(__file__).resolve().parents[3], env=os.environ.copy(),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate()
            pytest.fail(f"native shell child timeout\n{stdout}\n{stderr}")
        assert child.returncode == 0, f"{stdout}\n{stderr}"
    lines = [line for line in stdout.splitlines() if line.startswith("{")]
    assert len(lines) == 1
    assert json.loads(lines[0]) == {"path": path, "fault": fault, "checked": True}
```

## Task 2: Scoped native faults and retained child custody

- [ ] Append this complete injector and child body. Every hook forwards native operations except the named boundary intentionally failing. It never assigns transaction outcome/state/candidate or calls a fake successful finisher.

```python
@contextmanager
def _inject(f, fault):
    concurrent_cause = fault.endswith("_newcause")
    fault = fault.removesuffix("_newcause")
    state = SimpleNamespace(
        active=False, original=None, connection=None, permit=None, factories=0,
        enters=0, binds=0, workers=0, commits=0, exits=0, recoveries=0, acks=[],
        bind_attempts=0, bound_transaction_id=None, bound_task=None,
        forwards={name: 0 for name in ("enter", "bind", "worker", "commit", "exit", "recovery", "ack")},
        driver_commits=0, driver_rollbacks=0, secondary_hits=[], cas=[],
        primary=_Primary("selected shell native failure"),
        secondary=_Secondary("synthetic-secondary-message-must-stay-opaque"),
    )
    factory = f.handoff._uow_factory
    enter, run, commit = AsyncUnitOfWork.__aenter__, AsyncUnitOfWork.run_sync, AsyncUnitOfWork.commit
    exit_original, recover = AsyncUnitOfWork.__aexit__, AsyncUnitOfWork.aclose
    connect = Engine.connect
    driver_commit, driver_rollback, driver_close = Connection.commit, Connection.rollback, Connection.close
    execute = Connection.exec_driver_sql
    bind, ack = _OperationHandoff.status_bind_transaction, _OperationHandoff.status_acknowledge

    def make():
        if not state.active:
            return factory()
        state.factories += 1
        assert state.factories == 1
        if fault == "factory":
            if concurrent_cause:
                f.handoff._request(f.record, "cancel")
            raise state.primary
        original = factory()
        state.original = original
        return original

    def connecting(engine, *args, **kwargs):
        if state.active and fault == "connect":
            raise state.primary
        return connect(engine, *args, **kwargs)

    async def entering(original):
        if original is state.original:
            state.forwards["enter"] += 1
        result = await enter(original)
        if original is state.original:
            state.enters += 1
            state.connection = original._sync.connection
            if fault == "entry_after":
                if concurrent_cause:
                    f.handoff._request(f.record, "cancel")
                raise state.primary
        return result

    def binding(handoff, record, permit, original):
        if handoff is f.handoff and original is state.original:
            state.permit = permit
            state.bind_attempts += 1
            if fault == "bind_before":
                raise state.primary
            state.forwards["bind"] += 1
            result = bind(handoff, record, permit, original)
            state.binds += 1
            state.bound_transaction_id = original.transaction_outcome.transaction_id
            state.bound_task = asyncio.current_task()
            return result
        return bind(handoff, record, permit, original)

    async def running(original, callback):
        if original is state.original:
            state.workers += 1
            if fault == "worker_before":
                raise state.primary
            if fault == "cancel_before_claim":
                asyncio.current_task().cancel("actual cancellation before worker claim")
                try:
                    await asyncio.sleep(0)
                except asyncio.CancelledError as error:
                    state.primary = error
                    raise
        if original is state.original:
            state.forwards["worker"] += 1
        result = await run(original, callback)
        if original is state.original and fault in {
            "worker_after", "rollback_unknown", "secondary_exit", "secondary_recovery", "secondary_ack",
        }:
            raise state.primary
        return result

    def executing(connection, statement, *args, **kwargs):
        selected_table = None
        if connection is state.connection and fault in {"cas_current", "cas_index"}:
            selected_table = next((table for table in (
                "search_status_current", "search_status_route_index"
            ) if statement.startswith(f"UPDATE {table} SET")), None)
        target = {"cas_current": "search_status_current", "cas_index": "search_status_route_index"}.get(fault)
        if selected_table is not None and selected_table == target:
            statement += " AND 0=1"
        result = execute(connection, statement, *args, **kwargs)
        if selected_table is not None:
            state.cas.append((selected_table, result, result.rowcount))
        return result

    async def committing(original):
        if original is state.original:
            state.commits += 1
            if fault == "commit_before":
                raise state.primary
        if original is state.original:
            state.forwards["commit"] += 1
        result = await commit(original)
        if original is state.original:
            if fault == "commit_after":
                raise state.primary
            if fault == "cancel_after_commit":
                asyncio.current_task().cancel("actual cancellation after native commit")
                try:
                    await asyncio.sleep(0)
                except asyncio.CancelledError as error:
                    state.primary = error
                    raise
        return result

    def driver_committing(connection):
        if connection is state.connection:
            state.driver_commits += 1
        result = driver_commit(connection)
        if connection is state.connection and fault == "unknown":
            raise state.primary
        return result

    def driver_rolling_back(connection):
        if connection is state.connection:
            state.driver_rollbacks += 1
        result = driver_rollback(connection)
        if connection is state.connection and fault == "rollback_unknown":
            state.secondary_hits.append(("driver_rollback", state.secondary))
            raise state.secondary
        return result

    def driver_closing(connection):
        if connection is state.connection and fault == "incomplete":
            raise state.primary
        return driver_close(connection)

    async def exiting(original, *args):
        if original is state.original:
            state.exits += 1
            if fault == "exit_recovered":
                raise state.primary
            if fault == "secondary_recovery":
                state.secondary_hits.append(("exit", state.secondary))
                raise state.secondary
        if original is state.original:
            state.forwards["exit"] += 1
        result = await exit_original(original, *args)
        if original is state.original:
            if fault == "exit_after":
                raise state.primary
            if fault == "secondary_exit":
                state.secondary_hits.append(("exit", state.secondary))
                raise state.secondary
        return result

    async def recovering(original):
        if original is state.original:
            state.recoveries += 1
            state.forwards["recovery"] += 1
        result = await recover(original)
        if original is state.original and fault == "secondary_recovery":
            state.secondary_hits.append(("recovery", state.secondary))
            raise state.secondary
        return result

    def acknowledging(handoff, record, permit):
        if handoff is f.handoff and permit is state.permit:
            original = state.original
            observed = original.transaction_outcome
            state.acks.append((
                original, observed, None if observed is None else observed.transaction_id,
                original.terminal_release_complete, asyncio.current_task(),
            ))
            if fault == "ack_before":
                if concurrent_cause:
                    f.handoff._request(f.record, "cancel")
                raise state.primary
            if fault == "secondary_ack":
                state.secondary_hits.append(("ack", state.secondary))
                raise state.secondary
            state.forwards["ack"] += 1
            result = ack(handoff, record, permit)
            if fault == "ack_after":
                raise state.primary
            return result
        return ack(handoff, record, permit)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(f.handoff, "_uow_factory", make)
        patch.setattr(Engine, "connect", connecting)
        patch.setattr(AsyncUnitOfWork, "__aenter__", entering)
        patch.setattr(_OperationHandoff, "status_bind_transaction", binding)
        patch.setattr(AsyncUnitOfWork, "run_sync", running)
        patch.setattr(Connection, "exec_driver_sql", executing)
        patch.setattr(AsyncUnitOfWork, "commit", committing)
        patch.setattr(Connection, "commit", driver_committing)
        patch.setattr(Connection, "rollback", driver_rolling_back)
        patch.setattr(Connection, "close", driver_closing)
        patch.setattr(AsyncUnitOfWork, "__aexit__", exiting)
        patch.setattr(AsyncUnitOfWork, "aclose", recovering)
        patch.setattr(_OperationHandoff, "status_acknowledge", acknowledging)
        yield state


_NATIVE_EXPECTED = {
    # Successful entry, successful bind, worker, commit, lexical exit, recovery, ack.
    "factory":             (0, 0, 0, 0, 0, 0, 0),
    "connect":             (0, 0, 0, 0, 0, 0, 0),
    "entry_after":         (1, 0, 0, 0, 0, 1, 0),
    "bind_before":         (1, 0, 0, 0, 1, 0, 0),
    "worker_before":       (1, 1, 1, 0, 1, 0, 1),
    "cancel_before_claim": (1, 1, 1, 0, 1, 0, 1),
    "worker_after":        (1, 1, 1, 0, 1, 0, 1),
    "cas_current":         (1, 1, 1, 0, 1, 0, 1),
    "cas_index":           (1, 1, 1, 0, 1, 0, 1),
    "commit_before":       (1, 1, 1, 1, 1, 0, 1),
    "commit_after":        (1, 1, 1, 1, 1, 0, 1),
    "cancel_after_commit": (1, 1, 1, 1, 1, 0, 1),
    "exit_after":          (1, 1, 1, 1, 1, 0, 1),
    "exit_recovered":      (1, 1, 1, 1, 1, 1, 1),
    "ack_before":          (1, 1, 1, 1, 1, 0, 1),
    "ack_after":           (1, 1, 1, 1, 1, 0, 1),
    "unknown":             (1, 1, 1, 1, 1, 0, 1),
    "rollback_unknown":    (1, 1, 1, 0, 1, 0, 1),
    "incomplete":          (1, 1, 1, 1, 1, 1, 1),
    "secondary_exit":      (1, 1, 1, 0, 1, 0, 1),
    "secondary_recovery":  (1, 1, 1, 0, 1, 1, 1),
    "secondary_ack":       (1, 1, 1, 0, 1, 0, 1),
}


def _assert_native_boundary(f, state, fault, owner):
    expected = _NATIVE_EXPECTED[fault]
    assert set(_NATIVE_EXPECTED) == set(_FAULTS)
    assert state.factories == 1
    assert (
        state.enters, state.binds, state.workers, state.commits,
        state.exits, state.recoveries, len(state.acks),
    ) == expected
    _, binds, workers, commits, exits, recoveries, acks = expected
    assert state.bind_attempts == int(fault not in {"factory", "connect", "entry_after"})
    assert state.forwards == {
        "enter": int(fault != "factory"),
        "bind": binds,
        "worker": 0 if fault in {"worker_before", "cancel_before_claim"} else workers,
        "commit": 0 if fault == "commit_before" else commits,
        "exit": 0 if fault in {"exit_recovered", "secondary_recovery"} else exits,
        "recovery": recoveries,
        "ack": 0 if fault in {"ack_before", "secondary_ack"} else acks,
    }
    assert state.driver_commits == state.forwards["commit"]
    if fault == "rollback_unknown":
        assert state.driver_rollbacks == 1
    secondary_sites = {
        "secondary_exit": ["exit"],
        "secondary_recovery": ["exit", "recovery"],
        "secondary_ack": ["ack"],
        "rollback_unknown": ["driver_rollback"],
    }.get(fault, [])
    assert [site for site, error in state.secondary_hits] == secondary_sites
    assert all(error is state.secondary for site, error in state.secondary_hits)
    expected_cas = {
        "cas_current": [("search_status_current", 0)],
        "cas_index": [("search_status_current", 1), ("search_status_route_index", 0)],
    }.get(fault, [])
    assert [(table, rowcount) for table, result, rowcount in state.cas] == expected_cas
    assert all(result is not None for table, result, rowcount in state.cas)
    original = state.original
    assert (original is None) == (fault == "factory")
    if original is None:
        assert state.bound_transaction_id is state.bound_task is None
        return
    assert sum(item is original for item in f.capture_originals) == 1
    assert sum(item is original for item in f.capture_entries) == 1
    outcome = original.transaction_outcome
    assert outcome is not None
    expected_state = (
        "not_started" if fault == "connect"
        else "unknown" if fault in {"unknown", "rollback_unknown"}
        else "committed" if fault in _COMMITTED | {"ack_before", "incomplete"}
        else "rolled_back"
    )
    released = fault != "incomplete"
    assert outcome.state == expected_state
    assert outcome.exit_complete is released
    assert original.terminal_release_complete is released
    if released:
        assert original._sync is None
        assert not f.database.factory._transaction_lock.locked()
        assert f.database.factory._active_owner is None
    else:
        assert original._sync is not None
        assert f.database.factory._transaction_lock.locked()
    if binds:
        assert state.bound_task is owner
        assert state.bound_transaction_id == outcome.transaction_id
    else:
        assert state.bound_transaction_id is state.bound_task is None
    for observed_original, observed, transaction_id, release, task in state.acks:
        assert observed_original is original and task is owner
        assert observed is not None and observed == outcome
        assert observed.state == expected_state and observed.exit_complete is released
        assert transaction_id == state.bound_transaction_id == observed.transaction_id
        assert release is released


async def _fault_child(path, fault, root):
    from tests.fixtures.budget import budget_evidence, catalog

    selected_fault = fault
    fault = fault.removesuffix("_newcause")
    database_context = _database_at(root)
    database = await database_context.__aenter__()
    custody, = [value for value in _DATABASE_CUSTODY if value["factory"] is database.factory]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _ROOTS.append((database_context, database, custody, engine, pool, factory, lease))
    clock = FakeClock(_NOW)
    fixture_context = _genuine(database, clock, catalog.__wrapped__(), budget_evidence.__wrapped__(clock))
    f = await fixture_context.__aenter__()
    _ROOTS.append((fixture_context, f))
    before, cursor = await _snapshot(database), _cursor(f)
    witness = f.record.status.receipt_witness
    calls, finishing = [], []
    complete = _OperationHandoff._complete_receipt
    close = _OperationHandoff._write_receipt_close
    finish = _OperationHandoff.finish
    fixture_error = None

    with _inject(f, selected_fault) as state, pytest.MonkeyPatch.context() as patch:
        def finishing_once(handoff, record, disposition):
            result = finish(handoff, record, disposition)
            if handoff is f.handoff:
                finishing.append((result, asyncio.current_task(), disposition))
            return result

        async def selected_close(handoff, record, cleanup):
            calls.append(asyncio.current_task())
            assert calls == [cleanup.owner] and handoff is f.handoff
            state.active = True
            try:
                return await close(handoff, record, cleanup)
            finally:
                state.active = False

        patch.setattr(_OperationHandoff, "finish", finishing_once)
        patch.setattr(_OperationHandoff, "_write_receipt_close", selected_close)
        if path == "completion":
            permit = f.handoff.finish(f.record, "SUCCEEDED")
            assert permit is not None and f.record.lease is None
            assert f.record.status.finish_owner_ref() is asyncio.current_task()
            state.active = True
            try:
                with pytest.raises(BaseException) as caught:
                    await complete(f.handoff, f.record, permit)
            finally:
                state.active = False
        else:
            _quiesce(f)
            with pytest.raises(BaseException) as caught:
                await f.workflow.close_turn(f.route.turn_id, "error")
            assert len(calls) == 1

        if fault.startswith("cas_"):
            assert type(caught.value) is SearchStatusWriteConflict
            assert caught.value.args == ("write_predicate_mismatch",)
        else:
            assert caught.value is state.primary
        if fault.startswith("secondary_") or fault == "rollback_unknown":
            assert caught.value.__notes__
            assert all(state.secondary.args[0] not in note for note in caught.value.__notes__)
        _assert_native_boundary(
            f, state, fault, asyncio.current_task() if path == "completion" else calls[0]
        )
        if selected_fault.endswith("_newcause"):
            assert path == "close" and f.record.status.cause_generation == 2
            assert f.record.status.acknowledged_cause_generation == 0
            assert calls == [f.capture_cleanups[0].owner]
        original = state.original
        slot = f.record.status
        if fault in _COMMITTED:
            if path == "completion":
                assert slot.retired and slot.completed_predecessor.receipt is witness
            else:
                assert _cursor(f)[1] == cursor[1] + 1 and slot.receipt_witness is witness
        else:
            assert _cursor(f) == cursor and not slot.retired and slot.receipt_witness is witness
        # Independent durable SQL checks precede B session changes and teardown.
        # Never acquire another original while incomplete still owns the factory.
        if fault != "incomplete":
            current, index = await _rows(f)
            durable_commit = fault in _COMMITTED | {"ack_before", "unknown"}
            revision = 7 if durable_commit else 6
            cleanup = int(durable_commit and path == "completion")
            assert current == (revision, "answered", 1, cleanup, None, f.receipt.receipt_id.bytes)
            assert index == (revision, "answered", 1, f.receipt.receipt_id.bytes)
            after = await _snapshot(database)
            assert _sources(after) == _sources(before)
            if not durable_commit:
                assert after == before
        if fault in _PENDING:
            assert slot.attempt.original is original
            held_attempt = slot.attempt
            held_candidate = held_attempt.candidate
            assert held_candidate is not None
            if path == "completion":
                await _assert_real_b_denied(f)
            else:
                # Failed actual cleanup leaves coverage blocked or a live lease.
                # Do not manufacture B by bypassing that earlier real boundary.
                assert f.capture.sessions.active is f.admission
                with pytest.raises(RuntimeError):
                    f.tracker.require_active_turn(
                        household_id=f.admission.household_id, turn_id=f.admission.turn_id
                    )
            assert slot.attempt is held_attempt and held_attempt.original is original
            assert held_attempt.candidate is held_candidate
        assert len(finishing) == 1
        if path == "completion":
            assert finishing[0][0] is permit and finishing[0][1] is asyncio.current_task()
        # All terminal assertions above precede any fixture aclose or restoration.
        # Keep incomplete native-close injection armed during fixture finalization.
        try:
            await fixture_context.__aexit__(None, None, None)
        except BaseException as error:
            fixture_error = error
            _ROOTS.append(error)
        held = path == "close" or fault in _PENDING
        if held:
            assert fixture_error is not None and database.additional_cleanup_errors
            if fault == "incomplete":
                assert not original.transaction_outcome.exit_complete
                assert not original.terminal_release_complete
                assert slot.attempt.original is original
                assert slot.attempt is held_attempt and held_attempt.candidate is held_candidate
            with pytest.raises(BaseException) as finalizer:
                await database_context.__aexit__(None, None, None)
            assert any(error is finalizer.value for error in database.additional_cleanup_errors)
            _database_roots(database, custody, engine, pool, factory, lease)
            _ROOTS.append((state, slot, original, caught.value, fixture_error, finalizer.value))
        else:
            assert fixture_error is None and database.additional_cleanup_errors == []
            await database_context.__aexit__(None, None, None)
```

The child's captured fixture may attempt finalization only after assertions establish the writer's actual terminal state. Intentional incomplete-close injection stays armed, so restoration cannot masquerade as recovery. No test-side explicit original `aclose`, fabricated settled outcome or discarded cleanup error appears. The child reports success only after retained-root checks or actual ordinary fixture shutdown.

## Task 3: Genuine cause races and unchanged resource scopes

- [ ] Append these complete tests. Cause changes use actual `_request` and preserve actual route/citation calls. The worker barrier marshals cause signals to the real event loop; it creates no owning task.

```python
_CAUSES = (
    "prebind", "bound_preclaim", "postclaim", "route_same", "citation_same",
    "route_wide", "citation_wide", "duplicate",
)


@pytest.mark.parametrize("ordering", _CAUSES)
async def test_actual_close_generations_and_resource_scopes(
    database, route_clock, catalog, budget_evidence, monkeypatch, ordering,
):
    async with _genuine(database, route_clock, catalog, budget_evidence) as f:
        before = await _snapshot(database)
        closes, resource_calls, completions = [], [], []
        actual_close = _OperationHandoff._write_receipt_close
        actual_complete = _OperationHandoff._complete_receipt
        actual_claim = _WorkerFacet.claim
        actual_enter = AsyncUnitOfWork.__aenter__
        actual_route = SearchRouteTurnLifecycle.close_owned_turn
        citations_type = type(f.handoff.citations)
        actual_citations = citations_type.close_turn
        state = SimpleNamespace(changed=False, close_active=False, originals=[])
        make = f.handoff._uow_factory

        def change():
            assert not state.changed
            state.changed = True
            reason = (
                "error" if ordering == "duplicate"
                else "privacy_shield" if ordering.endswith("wide") else "cancel"
            )
            f.handoff._request(f.record, reason)

        def factory():
            original = make()
            if state.close_active:
                state.originals.append(original)
            return original

        async def enter(original):
            result = await actual_enter(original)
            if original in state.originals and ordering == "prebind" and not state.changed:
                change()
            return result

        async def closing(handoff, record, cleanup):
            generation = record.status.cause_generation
            state.close_active = True
            try:
                result = await actual_close(handoff, record, cleanup)
                closes.append((generation, result, record.status.acknowledged_cause_generation))
                return result
            finally:
                state.close_active = False

        async def completing(handoff, record, permit):
            completions.append((permit, asyncio.current_task()))
            return await actual_complete(handoff, record, permit)

        async def route(lifecycle, **kwargs):
            resource_calls.append(("route", kwargs["reason"]))
            result = await actual_route(lifecycle, **kwargs)
            if ordering in {"route_same", "route_wide", "duplicate"} and not state.changed:
                change()
            return result

        async def citations(manager, **kwargs):
            resource_calls.append(("citations", kwargs["reason"]))
            result = await actual_citations(manager, **kwargs)
            if ordering in {"citation_same", "citation_wide"} and not state.changed:
                change()
            return result

        with _worker_loop_action(change) as cause_signal:
            def claiming(facet, permit, tx):
                selected = permit._event == "close_requested" and not state.changed
                if selected and ordering == "bound_preclaim":
                    cause_signal()
                result = actual_claim(facet, permit, tx)
                if selected and ordering == "postclaim":
                    cause_signal()
                return result

            with monkeypatch.context() as patch:
                patch.setattr(f.handoff, "_uow_factory", factory)
                patch.setattr(AsyncUnitOfWork, "__aenter__", enter)
                patch.setattr(_WorkerFacet, "claim", claiming)
                patch.setattr(_OperationHandoff, "_write_receipt_close", closing)
                patch.setattr(_OperationHandoff, "_complete_receipt", completing)
                patch.setattr(SearchRouteTurnLifecycle, "close_owned_turn", route)
                patch.setattr(citations_type, "close_turn", citations)
                _quiesce(f)
                await f.workflow.close_turn(f.route.turn_id, "error")
        assert state.changed and len(completions) == 1
        assert completions[0][1] is f.capture_cleanups[0].owner
        if ordering in {"prebind", "bound_preclaim"}:
            assert closes == [(1, "superseded", 0), (2, "committed", 2)]
            assert [original.transaction_outcome.state for original in state.originals] == ["rolled_back", "committed"]
            revision = 8
        elif ordering == "duplicate":
            assert closes == [(1, "committed", 1)]
            revision = 8
        else:
            assert closes == [(1, "committed", 1), (2, "committed", 2)]
            revision = 9
        assert all(original.transaction_outcome.exit_complete for original in state.originals)
        expected_resources = [("route", "error"), ("citations", "error")]
        if ordering.endswith("wide"):
            expected_resources += [("route", "privacy_shield"), ("citations", "privacy_shield")]
        assert resource_calls == expected_resources
        await _terminal(f, revision)
        assert _sources(await _snapshot(database)) == _sources(before)
```

## Task 4: Explicit completion rollback and finishing task identity

- [ ] Append these complete tests, followed by the child entry point. Actual `finish` is performed once by the genuine owner, and a foreign or dead task cannot create a new native original.

```python
async def test_completion_explicit_same_owner_rollback_retry(
    database, route_clock, catalog, budget_evidence, monkeypatch,
):
    async with _genuine(database, route_clock, catalog, budget_evidence) as f:
        before, cursor = await _snapshot(database), _cursor(f)
        permit = f.handoff.finish(f.record, "SUCCEEDED")
        witness = f.record.status.receipt_witness
        assert permit is not None and f.record.lease is None
        with _inject(f, "worker_after") as state:
            state.active = True
            try:
                with pytest.raises(_Primary) as caught:
                    await f.handoff._complete_receipt(f.record, permit)
            finally:
                state.active = False
            assert caught.value is state.primary
            _assert_native_boundary(f, state, "worker_after", asyncio.current_task())
            assert state.original.transaction_outcome.state == "rolled_back"
            assert state.original.transaction_outcome.exit_complete
            assert state.original.terminal_release_complete
            assert f.record.status.acknowledgment == "rolled_back"
        assert f.record.status.attempt is None and _cursor(f) == cursor
        assert f.record.status.receipt_witness is witness
        assert await _snapshot(database) == before
        f.handoff.status_retry(f.record, permit)
        assert f.record.status.finish_permit is permit
        await f.handoff._complete_receipt(f.record, permit)
        await _terminal(f, 7)
        assert f.record.status.completed_predecessor.receipt is witness


async def test_wrong_finishing_task_rejects_before_original(
    database, route_clock, catalog, budget_evidence,
):
    async with _genuine(database, route_clock, catalog, budget_evidence) as f:
        permit = f.handoff.finish(f.record, "SUCCEEDED")
        before = await _snapshot(database)
        count = len(f.capture_originals)
        with pytest.raises(PermissionError):
            await asyncio.create_task(f.handoff._complete_receipt(f.record, permit))
        assert len(f.capture_originals) == count
        assert await _snapshot(database) == before
        await f.handoff._complete_receipt(f.record, permit)
        await _terminal(f, 7)


async def test_dead_finishing_task_cannot_be_adopted(
    database, route_clock, catalog, budget_evidence,
):
    saved = {}

    async def producer():
        async with _genuine(database, route_clock, catalog, budget_evidence) as f:
            permit = f.handoff.finish(f.record, "SUCCEEDED")
            assert permit is not None and f.record.lease is None
            saved.update(fixture=f, permit=permit, witness=f.record.status.receipt_witness)

    task = asyncio.create_task(producer())
    await task
    dead = weakref.ref(task)
    del task
    await asyncio.sleep(0)
    gc.collect()
    assert dead() is None
    f, permit = saved["fixture"], saved["permit"]
    assert f.record.status.finish_owner_ref() is None
    count = len(f.capture_originals)
    with pytest.raises(PermissionError):
        await f.handoff._complete_receipt(f.record, permit)
    with pytest.raises(PermissionError):
        f.handoff.status_retry(f.record, permit)
    with pytest.raises(PermissionError):
        f.handoff.status_acknowledge(f.record, permit)
    assert len(f.capture_originals) == count
    assert not f.record.status.retired
    assert f.record.status.receipt_witness is saved["witness"]
    assert f.record.status.attempt.original is None


if __name__ == "__main__":
    path, fault, directory = sys.argv[1:]
    assert (path, fault) in _FAULT_CASES
    root = Path(directory)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_fault_child(path, fault, root))
    print(json.dumps({"path": path, "fault": fault, "checked": True}))
```

## ROOT's finite RED/GREEN gate

- [ ] Read this artifact with the production/witness/repository/migration/reuse plans before release; reconcile any exact fixture or interface discrepancy rather than weakening assertions.
- [ ] After staging this new test module, ROOT uses its already accepted isolated native launcher around this exact payload:

```sh
.venv/bin/python -m pytest tests/integration/search/test_search_status_completion_native.py -q
```

- [ ] Expected behavioral RED: missing real close/completion APIs or missing witness-aware close/completion durable behavior. Missing existing dependencies or collection failure is a setup issue, not the target RED.
- [ ] Expected GREEN: 44 native-fault children plus three close failures concurrent with a genuine new cause; eight genuine cause cases, one explicit completion rollback retry, one wrong finisher and one dead finisher: 58 tests. Child timeout/kill is failure, never passing custody evidence. Every fault child's asserted original state precedes finalizer recovery attempts; every successful cause case retains the actual route/receipt/finance sources.
- [ ] Independently inspect native terminal evidence and source identities. Keep UNKNOWN73's accepted original record unchanged. This new matrix is not evidence for no-receipt terminal adoption, persisted authentication or unrestricted multi-household/restart replacement.

## Source-review concerns and bounded handoff

This plan's completion pending cases admit a real B through the same session/tracker without subject capture, then prove `handoff.begin` rejects at its existing pre-subject gate before SQL. Close failures instead prove the real A tracker has been made unhealthy by actual failed cleanup; they do not fabricate a B binding after that earlier gate.

The native `_case` helper contains a teardown `aclose` loop. This plan deliberately does not modify it: all production recovery assertions happen before finalization, and intentional incomplete injection remains armed. If runtime reveals that an asserted native outcome differs from the documented native boundary, inspect the native original and adjust the fault injection to the intended boundary; never clear a hold, synthesize completion or use fixture cleanup as a passing writer oracle.

Two follow-on integration qualifications remain owned by ROOT: genuine same-graph A/B source/SQL replacement, including before-recovery holds across new admissions; and normal answer/ordinary-close behavior for both receipt outcomes. The source/result commitment tamper/missing-witness checks are in the witness/repository plans. The three `_newcause` child cases above explicitly prove factory failure, lost entry delivery and failed acknowledgment remain the exact primary even after a newer genuine cause; they allow exactly one factory selection and never convert those independent faults into supersession or retry.
