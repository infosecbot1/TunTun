# Search Workflow Shell Capture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. ROOT owns implementation dispatch and every runtime command.

**Goal:** Move the workflow-shell fixture onto qualified genuine subject capture, preserving original transaction and failure oracles, with exact normal-child containment for two UNKNOWN and two read-close failures and a rebased authority-negative public test.

**Architecture:** Prepare capture inline in the actual shell owner task before instrumentation; use its exact admission/context for begin and deferred decide. Preserve the exact cleanup objects and native owner tasks synchronously when `_request` returns, before any waiter can consume or clear them. Four sticky cases invoke their ordinary oracle bodies and the real case/database finalizers in individual child processes. Accepted public ordering permits an ordinary authority-negative case; two public write-failure cases remain undispatched until a real consent-capable existing-adult source is available.

**Tech Stack:** Existing Python/pytest/asyncio, SQLCipher SQLAlchemy original UoWs, real SessionManager/TurnCoordinator/PrivacyOperationTracker, existing capture and database fixtures. No dependencies.

## Global Constraints

- Source-only proposal: this change writes only this Markdown file. No Python changes, imports, tests, lint, format, dependency, Git, network, installed/native, robot, or VPN work occurred.
- Parent checkpoint is 464 PASS; this proposal adds no runtime evidence and makes no green claim.
- Keep `tests/fixtures/search_subject_capture.py` and the shared database finalizer unchanged.
- No manual tracker admission/retirement/reset; no fabricated completion, replacement owner, authority material, lookalike SafetyBlockedError, blanket cleanup-error option, or suppressed proof assertion.
- Exact child normal exit/reap proves process containment only. Timeout/kill is failure. Keep scratch evidence after refused finalization.
- All proposed Python paths below are relative to `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Resolved ordering contradiction; remaining real authority prerequisite

Source read: durable Step 6e lines 1580–1642; complete shell test; complete capture helper; complete capture-fault probe and integration test; relevant workflow/handoff/coordinator/tracker bodies.

Actual `apps/core/src/tuntun_core/services/search/workflow.py:938–989` order is:

1. `_handoff._admitted(turn_id)`.
2. `_subject_for_context(turn_id, context)`.
3. `_authority_provider.prepare(...)`.
4. Exact SearchTurnAuthorityContext type and admission/subject checks.
5. `_handoff.begin(..., provider_context=context)`.
6. `_start_status`, `_enter_decision`, then `_decide`.

The existing `test_public_decide_orders_real_shells_and_preserves_failed_close` requires `events == ["start_ack", "decision_ack"]` inside its authority hook, then raises `_AuthorityStop` after wrapped prepare. These cannot both hold. ROOT located the authoritative accepted design: `docs/superpowers/plans/2026-09-24-search-subject-binding-first.md` Step 7 lines 800–902 explicitly prepares authority before status ownership, and ROOT reports its ledger acceptance at 63 PASS. I read that full Step 7. Current production follows the accepted design; durable Step 6e's public-order description and the old public oracle are stale.

**Updated ROOT decision:** rebase the tests to accepted authority-before-begin without changing production or fabricating positive authority. The authority-negative branch now has a complete normal caller below. The remaining two public selectors are held solely on genuine successful-authority capability:

```text
tests/integration/search/test_search_status_workflow_shell.py::test_public_decide_orders_real_shells_and_preserves_failed_close[start]
tests/integration/search/test_search_status_workflow_shell.py::test_public_decide_orders_real_shells_and_preserves_failed_close[decision]
```

The current helper wires `_UnusedSourceConsent.require`, which raises AssertionError. Actual `_ProductionSearchTurnAuthorityProvider.prepare` (`bootstrap/container.py:2282`) must call `_cloud_reasoning_consent_receipts`, which must call genuine consent evidence for `(household, captured subject, context session, ("cloud_reasoning",), now)` and obtain the actual current receipt before the source constructs its own authority DTO. The helper's created adult has no real grant, and its tracker has no passed privacy authority. Returning a synthetic DTO or receipt cannot satisfy this prerequisite honestly.

`.superpowers/sdd/search-answer-capture-integration-proposal.md` supplies a source-only existing-adult entry concept: the already committed adult, actual profile projection and ConsentEvidenceService, genuine consent-grant/bootstrap transactions, and same open tracker PrivacyAuthorityStore feed `prepare_existing_search_subject_capture`. I read its proposed API/body. That entry is not implemented/qualified here and must not be claimed available or grafted onto the existing helper. Public start/decision cases need that independent capability and genuine consent-bearing seed first. Their eventual accepted ordering is `authority.prepare` before start, then start acknowledgment before decision; retain actual authority-preparation originals separately from shell originals so they do not corrupt the existing callback-None/count oracles. A per-authority observation scope must retain those actual originals in setup custody rather than fabricating or dropping them.

The accepted public authority failure creates no handoff/status/native shell work and therefore needs no failed-cleanup child. Thus the original proposed seven-negative count is obsolete: four implementable child negatives, one normal authority-negative case, and two held genuine-authority-dependent child cases. No implementation or selector is fabricated for the unavailable two.

## Task 1: Inline capture and retained native lifetime

**Files:** Modify `tests/integration/search/test_search_status_workflow_shell.py`. Keep unrelated oracle bodies and utility functions. Extend the contextlib import with `suppress`. Add:

```python
from tests.fixtures.search_subject_capture import (
    close_search_subject_capture,
    prepare_search_subject_capture,
)
```

**Interfaces:** Consumes the unchanged capture prepare/close API. Produces `_Case.capture`, `.cleanups`, `.primary`, `.lifetime_errors` and `_case(...)`; `_call(case, path)` continues to expose the same path interface. `_Case.originals` contains only observed shell originals; setup originals remain in `capture.setup_originals`.

- [ ] Replace `_Case` and add the observation-only authority port:

```python
@dataclass
class _Case:
    workflow: object
    bridge: object
    repository: object
    admission: object
    originals: list = field(default_factory=list)
    acknowledgments: list = field(default_factory=list)
    callback_results: list = field(default_factory=list)
    observing: bool = False
    capture: object | None = None
    cleanups: list = field(default_factory=list)
    primary: BaseException | None = None
    lifetime_errors: list = field(default_factory=list)

    @property
    def handoff(self):
        return self.workflow._handoff

    @property
    def record(self):
        assert self.handoff.current is not None
        return self.handoff.current

    @property
    def start(self):
        assert self.record.status.start is not None
        return self.record.status.start


class _CapturedAuthorityObservation:
    """Synthetic observation only; never a SearchTurnAuthorityContext."""

    def __init__(self):
        self.capture = None

    async def prepare(self, *, turn_id, provider_context):
        assert self.capture is not None
        assert turn_id == self.capture.admission.turn_id
        assert provider_context is self.capture.context
        return None
```

The port replaces only this shell's dependency on `ports._AuthorityProvider`. Direct start/decision/read callers do not exercise it. The new public authority-negative wrapper observes it, then raises `_AuthorityStop` before any positive authority result can be consumed. It cannot make the held public start/decision cases pass.

- [ ] Replace `_case` completely with this body:

```python
@asynccontextmanager
async def _case(database, route_clock, budget_evidence, monkeypatch, *, begin=True):
    owner_task = asyncio.current_task()
    admission = SessionAdmission(
        ports.HOUSEHOLD_ID,
        ports.TURN_ID,
        context_session_id=ports.SESSION_ID,
        one_turn_context=False,
    )
    operations = PrivacyOperationTracker(None)
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=route_clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    repository = SqlSearchStatusRepository(
        budget_evidence=budget_evidence, clock=route_clock, status=bridge._worker_facet()
    )
    resources, events = _UnavailableResources(), []
    authority = _CapturedAuthorityObservation()
    workflow = workflow_module.ControlledSearchWorkflow(
        operations=operations,
        resolve_admission=lambda turn: (
            authority.capture.sessions.active
            if authority.capture is not None and turn == authority.capture.admission.turn_id
            else None
        ),
        authority_provider=authority,
        intent_builder=ports._IntentBuilder(events, workflow_module),
        mode_policy=ports._ModePolicy(events),
        adapter_authorizer=ports._AdapterAuthorizer(events),
        orchestrator_factory=ports._OrchestratorFactory(events),
        citation_registries=resources,
        route_lifecycle=resources,
        first_pass_wire_body_builder=ports._first_pass_wire_body,
        commitment_root=ports.ROOT,
        request_commitment_key_id=ports.KEY_ID,
        uow_factory=database.factory,
        status=bridge,
        status_repository=repository,
    )
    case = _Case(workflow, bridge, repository, admission)
    # Await inline; this function and the oracle stay in the real owner task.
    capture = await prepare_search_subject_capture(
        database=database,
        clock=route_clock,
        bridge=bridge,
        tracker=operations,
        admission=admission,
        originals=case.originals,
    )
    case.capture = authority.capture = capture
    case.admission = admission = capture.admission
    primary = None
    first_cleanup_error = None

    def retain_error(error):
        nonlocal first_cleanup_error
        if first_cleanup_error is None:
            first_cleanup_error = error
        if not any(item is error for item in case.lifetime_errors):
            case.lifetime_errors.append(error)
        if not any(item is error for item in database.additional_cleanup_errors):
            database.additional_cleanup_errors.append(error)
        note_target = primary if primary is not None else case.primary
        if note_target is None and first_cleanup_error is not error:
            note_target = first_cleanup_error
        if note_target is not None and note_target is not error:
            with suppress(BaseException):
                BaseException.add_note(
                    note_target,
                    f"Search shell lifetime failure retained: {type(error).__name__}",
                )

    try:
        assert asyncio.current_task() is owner_task
        assert capture.context is not None and capture.admission == admission
        assert capture.sessions.active is capture.admission
        assert capture.sessions._coordinator.operations is operations
        assert workflow._uow_factory is database.factory
        assert workflow._status_repository is repository
        assert workflow._handoff.status is bridge
        # Actual installer; never include this setup transaction among the
        # shell originals whose counts/order/result quarantine are asserted.
        original = database.factory()
        capture.setup_originals.append(original)
        async with original:
            await original.run_sync(repository.install_legacy_index_in_uow)
            await original.commit()
        assert original.terminal_release_complete
        make, run, acknowledge, request = (
            AsyncUnitOfWorkFactory.__call__,
            AsyncUnitOfWork.run_sync,
            _OperationHandoff.status_acknowledge,
            _OperationHandoff._request,
        )

        def observe_make(factory):
            original = make(factory)
            if factory is database.factory and case.observing:
                assert asyncio.current_task() is owner_task
                assert type(original) is AsyncUnitOfWork
                case.originals.append(original)
            return original

        async def observe_run(original, callback):
            result = await run(original, callback)
            if original in case.originals:
                case.callback_results.append(result)
                assert result is None
            return result

        def observe_ack(handoff, record, token):
            result = acknowledge(handoff, record, token)
            if handoff is case.handoff:
                case.acknowledgments.append((token, result, _cursor(case)))
            return result

        def observe_request(handoff, record, reason):
            cleanup = request(handoff, record, reason)
            if handoff is case.handoff:
                if not any(item is cleanup for item in case.cleanups):
                    case.cleanups.append(cleanup)
                task = cleanup.owner
                if task is not None and not any(
                    item is task for item in database.additional_cleanup_tasks
                ):
                    database.additional_cleanup_tasks.append(task)
            return cleanup

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
            patch.setattr(AsyncUnitOfWork, "run_sync", observe_run)
            patch.setattr(_OperationHandoff, "status_acknowledge", observe_ack)
            patch.setattr(_OperationHandoff, "_request", observe_request)
            if begin:
                try:
                    case.handoff.begin(admission.turn_id, provider_context=capture.context)
                finally:
                    capture.record = case.handoff.current
            yield case
    except BaseException as error:
        primary = error
        raise
    finally:
        case.observing = False
        capture.record = case.handoff.current
        # Each operation below is real drainage. Retain errors and proceed to
        # the actual capture close, preserving the first escaping primary.
        try:
            assert asyncio.current_task() is owner_task
        except BaseException as error:
            retain_error(error)
        else:
            for original in case.originals:
                try:
                    await original.aclose()
                except BaseException as error:
                    retain_error(error)
            record = capture.record
            cleanup = None if record is None else record.cleanup
            if cleanup is not None:
                if not any(item is cleanup for item in case.cleanups):
                    case.cleanups.append(cleanup)
                if cleanup.owner is not None and not any(
                    task is cleanup.owner for task in database.additional_cleanup_tasks
                ):
                    database.additional_cleanup_tasks.append(cleanup.owner)
                try:
                    if record.lease is not None:
                        record.lease.suspend_body()
                        bridge._suspend(record.status)
                    signal = record.producer_quiescent
                    if signal is not None and not signal.done():
                        signal.set_result(None)
                except BaseException as error:
                    retain_error(error)
            for cleanup in case.cleanups:
                if cleanup.owner is None:
                    if cleanup.setup_error is not None:
                        retain_error(cleanup.setup_error)
                    continue
                try:
                    done, pending = await asyncio.wait(
                        (cleanup.owner,), timeout=WAIT_SECONDS
                    )
                    if done != {cleanup.owner} or pending:
                        raise RuntimeError("search_shell_cleanup_owner_pending")
                    result = cleanup.owner.result()
                    if result.error is not None:
                        retain_error(result.error)
                except BaseException as error:
                    retain_error(error)
        try:
            # No primary argument: actually observe a close refusal, then keep
            # its exact exception alongside any earlier native cleanup error.
            await close_search_subject_capture(capture, record=capture.record)
        except BaseException as error:
            retain_error(error)
        if primary is None and first_cleanup_error is not None:
            raise first_cleanup_error
```

`_request` observation is needed even for a cleanup already completed by public `failed()`: actual `_clean -> finish(CLEANUP_FAILED)` legitimately clears `record.cleanup` and `record.lease`. Saving the owner only in `_case`'s finalizer would lose that exact task/error. No new task is created by this observation.

Original `_case` already suspends the read-close producer and signals quiescence to allow actual cleanup to finish; preserve that lifetime action. Do not call `handoff.finish`, rewrite status, or clear native ownership. Normal record body finish belongs to unchanged capture close.

- [ ] Replace `_call` completely:

```python
async def _call(case, path):
    case.observing = True
    try:
        if path == "start":
            return await case.workflow._start_status(case.record, ownership=case.start)
        if path == "decision":
            return await case.workflow._enter_decision(case.record)
        if path == "read":
            return await case.workflow._read_committed_start(case.record, ownership=case.start)
        assert path == "decide"
        return await case.workflow.decide(case.admission.turn_id, case.capture.context)
    finally:
        case.capture.record = case.handoff.current
        case.observing = False
```

## Task 2: Exact UNKNOWN and read-close oracle bodies

**Files:** Modify `tests/integration/search/test_search_status_workflow_shell.py` only. Remove `"authority"` from the old public test's `failure_at` decorator, leaving `( "start", "decision" )` held and excluded from this finite gate. Do not execute its stale body until a separate genuine-authority rebase completes. Add this complete accepted-order authority-negative replacement. Other existing tests retain their oracles; the two later functions split body from normal caller so the same body can run in a child.

**Interfaces:** `_commit_fence_oracle(database, case, monkeypatch, *, path, fault)` returns `(original, token, prior)`; `_read_fault_oracle(database, case, monkeypatch, *, fault)` returns `(before, prior, closes)`. Neither consumes or expects fixture-close failure.

- [ ] Add the full normal public authority-negative caller:

```python
async def test_public_decide_authority_failure_precedes_status_ownership(
    database, route_clock, budget_evidence, monkeypatch
):
    async with _case(database, route_clock, budget_evidence, monkeypatch, begin=False) as case:
        before = await _snapshot(database)
        capture, primary, calls = case.capture, _AuthorityStop(), []
        prepare = case.workflow._authority_provider.prepare

        async def authority(*, turn_id, provider_context):
            assert turn_id == case.admission.turn_id
            assert provider_context is capture.context
            assert case.handoff.current is None
            assert case.originals == case.acknowledgments == case.callback_results == []
            calls.append((turn_id, provider_context))
            assert await prepare(turn_id=turn_id, provider_context=provider_context) is None
            raise primary

        with monkeypatch.context() as patch:
            patch.setattr(case.workflow._authority_provider, "prepare", authority)
            patch.setattr(_OperationHandoff, "begin", _forbidden)
            patch.setattr(workflow_module.ControlledSearchWorkflow, "_start_status", _forbidden)
            patch.setattr(workflow_module.ControlledSearchWorkflow, "_enter_decision", _forbidden)
            patch.setattr(_OperationHandoff, "failed", _forbidden)
            with pytest.raises(_AuthorityStop) as caught:
                await _call(case, "decide")
        assert caught.value is primary
        case.primary = primary
        assert calls == [(case.admission.turn_id, capture.context)]
        assert case.handoff.current is capture.record is None
        assert case.originals == case.acknowledgments == case.callback_results == []
        assert case.cleanups == []
        assert case.bridge._slot is None and case.bridge._subject_preparation is None
        assert await _snapshot(database) == before
    assert capture.session_finished and capture.body_released
    assert capture.sessions.active is None
    assert capture.sessions.inflight_operation_count == 0
    assert capture.finish_task is not None and capture.finish_task.done()
    assert capture.finish_task.result() is None
    assert capture.cleanup_errors == database.additional_cleanup_errors == []
    assert database.additional_cleanup_tasks == [capture.finish_task]
```

- [ ] Replace the unknown/incomplete test with this full body and normal caller:

```python
async def _commit_fence_oracle(database, case, monkeypatch, *, path, fault):
    await _prepare(case, path)
    prior = _cursor(case)
    commit, primary = Connection.commit, _Primary()
    count = len(case.originals)

    def ambiguous(connection):
        commit(connection)
        raise primary

    def incomplete(connection):
        raise _Secondary()

    with monkeypatch.context() as patch:
        patch.setattr(
            Connection,
            "commit" if fault == "unknown" else "close",
            ambiguous if fault == "unknown" else incomplete,
        )
        with pytest.raises(_Primary if fault == "unknown" else _Secondary) as caught:
            await _call(case, path)
        case.primary = caught.value
        if fault == "unknown":
            assert caught.value is primary
        original = case.originals[-1]
        assert len(case.originals) == count + 1
        assert original.transaction_outcome.state == (
            "unknown" if fault == "unknown" else "committed"
        )
        assert original.transaction_outcome.exit_complete == (fault == "unknown")
        token = case.record.status.attempt.permit
        assert case.handoff.status_acknowledge(case.record, token) == "unresolved"
        assert _cursor(case) == prior
        with pytest.raises(PermissionError):
            case.handoff.status_retry(case.record, token)
        with pytest.raises(PermissionError):
            case.handoff.status_mutation(
                case.record, event="decision_entered", sources=_SourceIds()
            )
        with pytest.raises(PermissionError):
            await _call(case, "read")
    if fault == "incomplete_commit":
        await original.aclose()
        assert case.handoff.status_acknowledge(case.record, token) == "committed"
    else:
        assert case.record.status.attempt.original is original
        assert original.terminal_release_complete
        assert len(case.originals) == count + 1
    return original, token, prior


@pytest.mark.parametrize("path", ("start", "decision"))
@pytest.mark.parametrize("fault", ("incomplete_commit",))
async def test_unknown_or_incomplete_commit_stays_fenced(
    database, route_clock, budget_evidence, monkeypatch, path, fault
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _commit_fence_oracle(database, case, monkeypatch, path=path, fault=fault)
```

UNKNOWN logical rows are compared **after the actual commit/delivery failure versus after denied operations and teardown**. `Connection.commit` actually succeeded; claiming unchanged pre-fault SQL would be false. The unresolved status/cursor is not inferred from those rows.

- [ ] Replace the read-fault test with this full body and normal caller:

```python
async def _read_fault_oracle(database, case, monkeypatch, *, fault):
    await _call(case, "start")
    before, prior = await _snapshot(database), _cursor(case)
    verify, exit_uow, execute = (
        SqlSearchStatusRepository.verify_started_in_uow,
        AsyncUnitOfWork.__aexit__,
        Connection.exec_driver_sql,
    )
    task, reads, closes, cancellations = asyncio.current_task(), [], [], []
    run = AsyncUnitOfWork.run_sync

    async def observe_cancellation(original, callback):
        try:
            return await run(original, callback)
        except asyncio.CancelledError as error:
            cancellations.append(error)
            raise

    def close_owner():
        closes.append(case.handoff._request(case.record, "cancel"))

    def action():
        if fault in {"cancel", "cancel_exit"}:
            task.cancel("read cancellation")
        else:
            close_owner()

    with _worker_action(action) as pause:

        def verified(repository, tx, **kwargs):
            result = verify(repository, tx, **kwargs)
            reads.append(True)
            if fault in {"cancel", "cancel_exit", "close_in_read"}:
                pause()
            return result

        def read_failure(connection, statement, *args, **kwargs):
            if statement.startswith("SELECT") and "search_status_current" in statement:
                statement = statement.replace(
                    "search_status_current", "absent_status_shell_table"
                )
            return execute(connection, statement, *args, **kwargs)

        async def exiting(original, *args):
            result = await exit_uow(original, *args)
            close_owner()
            return result

        close_connection, attempts = Connection.close, []

        def close_once(connection):
            attempts.append(connection)
            if len(attempts) == 1:
                raise _Secondary()
            return close_connection(connection)

        with _read_only(monkeypatch) as patch, _sql(database) as statements:
            patch.setattr(SqlSearchStatusRepository, "verify_started_in_uow", verified)
            patch.setattr(AsyncUnitOfWork, "run_sync", observe_cancellation)
            if fault == "sql_read":
                patch.setattr(Connection, "exec_driver_sql", read_failure)
            elif fault in {"partial_exit", "cancel_exit"}:
                patch.setattr(Connection, "close", close_once)
            elif fault == "close_after_exit":
                patch.setattr(AsyncUnitOfWork, "__aexit__", exiting)
            expected = (
                SearchStatusSourceUnavailable
                if fault == "sql_read"
                else asyncio.CancelledError
                if fault in {"cancel", "cancel_exit"}
                else _Secondary
                if fault == "partial_exit"
                else _SearchOperationClosed
            )
            with pytest.raises(expected) as caught:
                await _call(case, "read")
            case.primary = caught.value
            if fault in {"cancel", "cancel_exit"}:
                assert cancellations == [caught.value]
            assert case.originals[-1].transaction_outcome.exit_complete
            assert not database.factory._transaction_lock.locked()
            assert _writes(statements) == []
    assert await _snapshot(database) == before and _cursor(case) == prior
    if fault.startswith("close_"):
        assert closes and case.record.closing
        assert not case.record.status.retired
    if fault in {"partial_exit", "cancel_exit"}:
        assert len(attempts) == 2
    return before, prior, closes


@pytest.mark.parametrize("fault", ("sql_read", "cancel", "cancel_exit", "partial_exit"))
async def test_read_faults_and_owner_closure_never_repair_or_mutate(
    database, route_clock, budget_evidence, monkeypatch, fault
):
    async with _case(database, route_clock, budget_evidence, monkeypatch) as case:
        await _read_fault_oracle(database, case, monkeypatch, fault=fault)
```

## Task 3: Four exact child probes and refused database finalizers

**Files:** Create `tests/fixtures/search_workflow_shell_capture_probe.py` and `tests/integration/search/test_search_workflow_shell_capture_faults.py`.

**Interfaces:** Child accepts exactly one of four fixed scenario strings and an existing absolute scratch directory. It reuses the actual shell context/oracles and database context. Diagnostic JSON is not a proof substitute; the parent reaps the exact PID and checks normal exit.

- [ ] Create the complete probe module:

```python
"""Exact shell roots survive failed cleanup until normal child termination."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode
from tuntun_core.services.sessions.turn_coordinator import SafetyBlockedError
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures import search_subject_capture as support
from tests.fixtures.search_capture_fault_probe import _database_roots
from tests.integration.search import test_search_status_workflow_shell as shell
from tests.integration.search.test_search_status_budget_writes import (
    _DATABASE_CUSTODY,
    _NOW,
    _database_at,
)

SCENARIOS = (
    "unknown_start",
    "unknown_decision",
    "close_in_read",
    "close_after_exit",
)
_PROBE_ROOTS: list[object] = []


async def _probe(scenario, root):
    assert scenario in SCENARIOS
    database_context = _database_at(root)
    database = await database_context.__aenter__()
    matching = [item for item in _DATABASE_CUSTODY if item["factory"] is database.factory]
    assert len(matching) == 1
    custody = matching[0]
    engine, pool = database.engine, database.engine.pool
    factory, lease = database.factory, database.process_lease
    _PROBE_ROOTS.append((database_context, database, custody, engine, pool, factory, lease))
    _database_roots(database, custody, engine, pool, factory, lease)
    clock = FakeClock(_NOW)
    evidence = BudgetEvidenceService(b"e" * 32, "budget-evidence-v1", clock)
    monkeypatch = pytest.MonkeyPatch()
    case_context = shell._case(database, clock, evidence, monkeypatch)
    case = await case_context.__aenter__()
    capture = case.capture
    context, record, subject = capture.context, case.record, capture.subject
    sessions, tracker, source = capture.sessions, capture.tracker, capture.source
    _PROBE_ROOTS.append((case_context, case, capture, context, record, subject, sessions, tracker))
    assert capture.record is record
    assert case.admission == capture.admission is sessions.active
    assert capture.originals is case.originals
    assert case.handoff.operations is tracker is sessions._coordinator.operations
    assert case.bridge._subject_source is source
    assert case.start._subject is subject
    assert all(item.terminal_release_complete for item in capture.setup_originals)
    assert not any(item is setup for item in case.originals for setup in capture.setup_originals)
    if scenario.startswith("unknown_"):
        original, token, prior = await shell._commit_fence_oracle(
            database, case, monkeypatch,
            path=scenario.removeprefix("unknown_"), fault="unknown",
        )
        attempt = record.status.attempt
        count = len(case.originals)
        # Physical COMMIT has happened. Freeze this post-fault logical state.
        rows = await shell._snapshot(database)
        assert attempt is not None and attempt.original is original
        assert attempt.permit is token
        acknowledged_before = (record.status.acknowledged, record.status.acknowledgment)
        assert case.handoff.status_acknowledge(record, token) == "unresolved"
        with pytest.raises(
            RuntimeError, match="^search_capture_fixture_status_original_pending$"
        ) as caught:
            await case_context.__aexit__(None, None, None)
        cleanup_error = caught.value
        assert capture.cleanup_errors == [cleanup_error]
        assert database.additional_cleanup_errors == [cleanup_error]
        assert case.lifetime_errors == [cleanup_error]
        assert capture.finish_task is None and not capture.body_released
        assert database.additional_cleanup_tasks == []
        assert record.status.attempt is attempt and attempt.original is original
        assert original.transaction_outcome.state == "unknown"
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
        assert case.handoff.status_acknowledge(record, token) == "unresolved"
        assert (record.status.acknowledged, record.status.acknowledgment) == acknowledged_before
        assert shell._cursor(case) == prior
        with pytest.raises(PermissionError):
            case.handoff.status_retry(record, token)
        with pytest.raises(PermissionError):
            case.handoff.status_mutation(
                record, event="decision_entered", sources=shell._SourceIds()
            )
        with monkeypatch.context() as patch:
            patch.setattr(shell.AsyncUnitOfWorkFactory, "__call__", shell._forbidden)
            with pytest.raises(PermissionError):
                await shell._call(case, "read")
        assert len(case.originals) == count
        assert record.status.attempt is attempt and attempt.permit is token
        assert shell._cursor(case) == prior
        assert await shell._snapshot(database) == rows
        assert not record.status.retired
        _PROBE_ROOTS.append((original, attempt, token, rows, cleanup_error))
    else:
        rows, prior, closes = await shell._read_fault_oracle(
            database, case, monkeypatch, fault=scenario
        )
        assert len(closes) == 1 and case.cleanups == closes
        cleanup = closes[0]
        owner = cleanup.owner
        assert owner is not None
        assert any(task is owner for task in database.additional_cleanup_tasks)
        _PROBE_ROOTS.append((cleanup, owner))
        with pytest.raises(PermissionError, match="^full_lifecycle_prerequisite_missing$") as caught:
            await case_context.__aexit__(None, None, None)
        cleanup_error = caught.value
        assert owner.done() and not owner.cancelled()
        assert owner.result().error is cleanup_error
        assert case.cleanups[0] is cleanup and cleanup.owner is owner
        assert tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
        assert record.closing and record.phase == "CLEANUP_FAILED"
        assert not record.status.retired
        assert shell._cursor(case) == prior
        assert await shell._snapshot(database) == rows
        finish = capture.finish_task
        assert finish is not None and finish is not owner
        assert finish.done() and not finish.cancelled()
        # This is the actual finish coroutine's exception, not a helper-raised
        # error with matching text. Capture close recorded this exact object.
        finish_error = finish.exception()
        assert type(finish_error) is SafetyBlockedError
        assert str(finish_error) == "turn_safety_blocked:provider_operations_unproven"
        with pytest.raises(SafetyBlockedError) as finish_caught:
            finish.result()
        assert finish_caught.value is finish_error
        assert capture.cleanup_errors == [finish_error]
        assert database.additional_cleanup_errors == [cleanup_error, finish_error]
        assert case.lifetime_errors == [cleanup_error, finish_error]
        assert database.additional_cleanup_tasks == [owner, finish]
        assert capture.body_released
        _PROBE_ROOTS.append((finish, finish_error, cleanup_error, rows))
    assert capture in support._CAPTURE_FIXTURE_CUSTODY
    assert not capture.session_finished
    assert capture.record is record and capture.context is context
    assert capture.subject is subject and capture.source is source
    assert capture.sessions is sessions and capture.tracker is tracker
    assert sessions.active is capture.admission
    assert case.primary is not None
    assert getattr(case.primary, "__notes__", ())
    _database_roots(database, custody, engine, pool, factory, lease)
    registration_closed = factory._registration_closed
    # Expected-exception scope contains ONLY the actual finalizer call.
    with pytest.raises(type(cleanup_error)) as finalizer_caught:
        await database_context.__aexit__(None, None, None)
    assert finalizer_caught.value is cleanup_error
    assert database.additional_cleanup_errors[0] is cleanup_error
    assert factory._registration_closed is registration_closed
    _database_roots(database, custody, engine, pool, factory, lease)
    assert await shell._snapshot(database) == rows
    # The refusing database finalizer ran no shutdown/dispose/unlink/release.
    assert capture in support._CAPTURE_FIXTURE_CUSTODY
    assert not capture.session_finished
    monkeypatch.undo()


def main():
    scenario, raw_root = sys.argv[1:]
    root = Path(raw_root)
    assert root.is_absolute() and root.is_dir()
    asyncio.run(_probe(scenario, root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)


if __name__ == "__main__":
    main()
```

The reused `_database_roots` is the already inspected source helper from the qualified fault probe. It checks retained custody identity, original engine/pool/factory/lease, shared task/error lists, zero shutdown tasks, no factory closing/closed/shutdown task, database presence, and held lease. This probe explicitly invokes the real `_database_at.__aexit__` and identity-checks its refusal afterward.

- [ ] Create the complete parent test module:

```python
"""Sticky shell failures are contained by exact normal child-process exit."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    "scenario", ("unknown_start", "unknown_decision", "close_in_read", "close_after_exit")
)
def test_shell_fault_retains_database_until_exact_child_exits(tmp_path, scenario):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [sys.executable, "-B", "-m", "tests.fixtures.search_workflow_shell_capture_probe",
         scenario, str(tmp_path)],
        cwd=_ROOT,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=False,
    ) as child:
        try:
            stdout, stderr = child.communicate(timeout=40)
        except subprocess.TimeoutExpired:
            child.kill()
            stdout, stderr = child.communicate(timeout=5)
            pytest.fail(
                f"shell capture probe timed out: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
            )
        assert child.poll() == child.returncode == 0, (
            f"shell capture probe failed: {scenario}\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
        assert json.loads(stdout) == {
            "scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()
        }
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    print(f"shell fault {scenario}: exact child exited normally; database hold retained")
    if stderr:
        print(stderr, file=sys.stderr, end="")
```

## Task 4: ROOT-only finite gate and honest handoff

- [ ] Review all three proposed Python files as source before dispatch; confirm unchanged shared helper/database and exclusion of the two public cases needing genuine positive authority. Check exact branch mapping:

| Existing branch | Proposed caller | Qualification |
| --- | --- | --- |
| unknown/start | child `unknown_start` | actual close refuses status original |
| unknown/decision | child `unknown_decision` | actual close refuses status original |
| incomplete_commit/start, decision | original normal caller | explicit native close and committed acknowledgment |
| read close_in_read | child `close_in_read` | real owner cleanup error + actual finish SafetyBlockedError |
| read close_after_exit | child `close_after_exit` | real owner cleanup error + actual finish SafetyBlockedError |
| public authority | new normal caller `test_public_decide_authority_failure_precedes_status_ownership` | accepted authority-before-begin; no record or failed cleanup |
| public start/decision | original selectors held, excluded | real consent-capable existing-adult source prerequisite; no fabricated child qualification |

- [ ] Run only after ROOT authorizes implementation and the existing finite process-group wrapper is in scope. This is a proposed finite gate, not executed here. Check storage first; stop below 512 MiB or on ENOSPC without deleting evidence.

```sh
df -k /private/tmp .
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_status_workflow_shell.py \
  -k 'not test_public_decide_orders_real_shells_and_preserves_failed_close'
bounded .venv/bin/pytest -p no:cacheprovider -q \
  'tests/integration/search/test_search_workflow_shell_capture_faults.py::test_shell_fault_retains_database_until_exact_child_exits[unknown_start]' \
  'tests/integration/search/test_search_workflow_shell_capture_faults.py::test_shell_fault_retains_database_until_exact_child_exits[unknown_decision]'
bounded .venv/bin/pytest -p no:cacheprovider -q \
  'tests/integration/search/test_search_workflow_shell_capture_faults.py::test_shell_fault_retains_database_until_exact_child_exits[close_in_read]' \
  'tests/integration/search/test_search_workflow_shell_capture_faults.py::test_shell_fault_retains_database_until_exact_child_exits[close_after_exit]'
```

Expected **only if implementation qualifies:** first command 41 PASS and 2 deselected; second 2 PASS; third 2 PASS. Four child cases replace four old in-process cases; the rebased authority-negative replaces the old authority case; no count is added for the held public two. Stop on the first failure and inspect its preserved exact scratch roots/output. No retries can manufacture a clean finalizer.

The existing durable-plan wrapper is included here to make the command concrete; ROOT must run this definition before those commands if the shell does not already have it:

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp", PYTHONDONTWRITEBYTECODE="1")
child = subprocess.Popen(sys.argv[1:], start_new_session=True, env=child_env)
try:
    result = child.wait(timeout=180)
except BaseException:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=10)
    raise
raise SystemExit(result)
' "$@"
}
```

- [ ] Record actual counts, exact-child normal exits, error identity checks, retained database evidence paths, and any unchanged unresolved original/status/native owner. Keep the public two explicitly open until the consent-capable existing-adult capture source is separately available and qualified. No Git operation belongs to this bounded proposal or its current authorization.

## Source self-review

- Exact capture occurs inline before all shell observers; admission explicitly sets `one_turn_context=False`; setup originals and shell originals remain separate.
- Begin and deferred decide use one retained context; `_call` assigns actual `handoff.current` in `finally` on success and failure.
- Native originals drain in the original owner task; actual cleanup owners are retained before waits; record cleanup clearing never loses the retained owner/error.
- First escaping primary wins; cleanup exceptions persist in the real database list; notes use `BaseException.add_note` under suppression without hostile string/repr/override hooks.
- UNKNOWN asserts retained original/outcome/unresolved permit/cursor/no new original, and post-fault rows remain unchanged through close/finalizer. SQL success is explicitly not committed acknowledgment.
- Read-close preserves original read/no-write/unchanged-row oracles, failed cleanup object/error, coverage fault, unretired slot, and genuine finish-task failure.
- Meaningful proof assertions are outside expected-exception blocks. Exact real database finalizer refusal precedes normal child return. No expected-exception block surrounds the whole oracle.
- Remaining gap is explicit and source-proven: two public write-failure cases cannot cross the exact authority DTO gate with the existing helper's deliberately unavailable consent service. The accepted authority-first contract is resolved; the negative authority branch now has a complete normal replacement. Real existing-adult/consent preparation is the only remaining prerequisite identified here.
