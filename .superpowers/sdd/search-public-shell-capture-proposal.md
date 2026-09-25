# Public Search Shell Capture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. ROOT owns implementation release and runtime.

**Goal:** Rebase the two held public start/decision failure tests onto genuine accepted authority-before-start, and contain their actual failed cleanup in two exact normally exiting children.

**Architecture:** Add an explicit local existing-adult mode to the shell's one common case/lifetime implementation. The mode consumes the qualified existing-adult seed/admission before capture, binds its production source exactly once, and constructs the new shell workflow with that same source. A passive authority scope retains its actual originals separately from shell originals. True public decide performs real consent-backed authority preparation before the injected native write failure and actual cleanup.

**Tech Stack:** Existing pytest/asyncio, real SQLCipher native UoWs, qualified existing-adult capture and seed context, current production authority/consent source, existing exact-child shell probe.

## Global Constraints

- SOURCE-ONLY proposal. This turn writes only `.superpowers/sdd/search-public-shell-capture-proposal.md`; all frozen Python/source paths remain untouched.
- ROOT reports separate existing-adult APIs qualified by four normal and two setup-fault tests (52b091/f89ecf), with independent review finding no issues. These are prerequisite reports, not new evidence from this proposal.
- ROOT's combined 520 gate is separate and frozen. This proposal neither executes it nor adds passing counts to it.
- No helper, production, sidecar, migration, source-consent, profile/MAC, or source-binding changes. No fabricated successful authority DTO, consent, cleanup completion, native owner, or SafetyBlockedError.
- Normal authority-negative remains unchanged from the qualified 45-case shell slice. Public authority rejection happens before any handoff; only public start/decision require the two additional child cases.
- Exact normal child exit/reap is containment only. Timeout/kill fails the test. Sticky database evidence and exact ownership roots remain until that exit.
- Base directory for every source path below: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Prerequisite and source decision

Accepted `docs/superpowers/plans/2026-09-24-search-subject-binding-first.md` Step 7 and actual `ControlledSearchWorkflow.decide` require exact captured-context lookup and real authority preparation before handoff begin, then start and decision. The old public oracle's authority-after-two-acks assertion must be replaced by that accepted ordering.

The real authority prerequisite is now concretely available: `prepare_existing_search_subject_capture` plus the qualified `_existing_adult_case` / `_capture_inputs` in `tests/integration/search/test_search_existing_subject_capture_fixture.py`. The seed uses real answer-fixture encrypted-adult insertion, credential bootstrap and consent-grant transactions. It retires precisely the old *unused* tracker admission, then supplies an unbound bridge and a new admission. The existing helper opens its own real manager/session and binds its sole source. No captured source/session is replaced. The original answer workflow remains unused with `current is None`.

This consumes the answer fixture's preserved default unprepared mode through the existing qualified `_existing_adult_case`. It does not depend on ROOT's concurrently developed captured answer mode and does not activate answer callers.

The production source's `prepare` calls real ConsentEvidenceService and `require_current_hmac_valid`; the latter performs native read/rollback before returning the persisted receipt. The proposal observes these originals in `authority_originals` and also retains them in capture setup custody. It does not run the seed's synthetic `_Authority`. Its observation wrapper returns the exact object produced by the production method.

Source inspected for this proposal: both appended helper functions, qualified existing-adult fixture tests and setup probe, current shell case/held public tests, shell child probe/parent, answer fixture including its actual finalizer, ConsentEvidenceService and consent HMAC read path, operation tracker/coordinator finish path. There is no remaining source-order contradiction identified. This is a complete bounded proposal, not implementation qualification or a full-goal readiness claim.

## Task 1: Add a local existing-adult case mode

**File:** Modify `tests/integration/search/test_search_status_workflow_shell.py` only.

**Interfaces:** `_case(..., begin=True, existing_adult=None)` keeps its default behavior. For the two new children pass `begin=False, existing_adult=(seed, admission)`, where seed/admission are yielded by the unchanged qualified `_existing_adult_case`. `_Case.authority_originals` stores genuine authority transactions and `observing_authority` selects their custody. The existing `_call`, normal public authority-negative and other shell oracles remain unchanged.

- [ ] Add these imports, merging the existing capture import:
```python
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider

from tests.fixtures.search_subject_capture import (
    close_search_subject_capture,
    prepare_existing_search_subject_capture,
    prepare_search_subject_capture,
)
from tests.integration.search.test_search_existing_subject_capture_fixture import _capture_inputs
```

- [ ] Replace the `_Case` declaration with this complete declaration:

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
    authority_originals: list = field(default_factory=list)
    observing_authority: bool = False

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
```

- [ ] Replace `_case` with the following complete body. There remains one observer and lifetime implementation. The default mode still creates/installs its own source roots; existing-adult mode reuses the seed's actual repository/installed coverage. Both create the shell workflow only after capture, inside the guarded lifetime region.

```python
@asynccontextmanager
async def _case(
    database, route_clock, budget_evidence, monkeypatch, *, begin=True, existing_adult=None
):
    owner_task = asyncio.current_task()
    if existing_adult is None:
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
    else:
        seed, admission = existing_adult
        assert seed.database is database and seed.clock is route_clock
        assert seed.evidence is budget_evidence
        assert seed.workflow._handoff.current is None
        bridge, operations, repository = seed.bridge, seed.tracker, seed.repository
        assert bridge._slot is None and bridge._subject_preparation is None
        assert bridge._subject_source is None
        assert operations.authority is seed.privacy
        seed.privacy.require_open()
    case = _Case(None, bridge, repository, admission)
    # Choose the capture source before preparing any context or binding a source.
    if existing_adult is None:
        capture = await prepare_search_subject_capture(
            database=database,
            clock=route_clock,
            bridge=bridge,
            tracker=operations,
            admission=admission,
            originals=case.originals,
        )
    else:
        capture = await prepare_existing_search_subject_capture(
            **_capture_inputs(seed, admission, case.originals)
        )
    case.capture = capture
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
        resources, events = _UnavailableResources(), []
        if existing_adult is None:
            authority = _CapturedAuthorityObservation()
            authority.capture = capture
        else:
            authority = capture.source
            assert type(authority) is _ProductionSearchTurnAuthorityProvider
        workflow = workflow_module.ControlledSearchWorkflow(
            operations=operations,
            resolve_admission=lambda turn: (
                capture.sessions.active if turn == capture.admission.turn_id else None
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
        case.workflow = workflow
        assert asyncio.current_task() is owner_task
        assert capture.context is not None and capture.admission == admission
        assert capture.sessions.active is capture.admission
        assert capture.sessions._coordinator.operations is operations
        assert workflow._uow_factory is database.factory
        assert workflow._status_repository is repository
        assert workflow._handoff.status is bridge
        if existing_adult is None:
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
            if factory is database.factory and (
                case.observing_authority or case.observing
            ):
                assert asyncio.current_task() is owner_task
                assert type(original) is AsyncUnitOfWork
                if case.observing_authority:
                    case.authority_originals.append(original)
                    capture.setup_originals.append(original)
                else:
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
        case.observing = case.observing_authority = False
        capture.record = None if case.workflow is None else case.handoff.current
        # Each operation below is real drainage. Retain errors and proceed to
        # the actual capture close, preserving the first escaping primary.
        try:
            assert asyncio.current_task() is owner_task
        except BaseException as error:
            retain_error(error)
        else:
            for original in (*case.authority_originals, *case.originals):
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
                    done, pending = await asyncio.wait((cleanup.owner,), timeout=WAIT_SECONDS)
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

The guarded `workflow=None` initialization ensures capture close still runs if workflow construction fails. Existing-adult mode never constructs a new bridge or manually re-admits/resets the captured tracker. The genuine seeded index was already installed by answer_fixture, so it is not reinstalled here. Actual authority originals are closed in their true owner task before capture's terminal checks, and cannot contaminate shell counts or callback-None assertions.

## Task 2: Rebase the public write-failure oracle

**File:** Modify `tests/integration/search/test_search_status_workflow_shell.py`.

**Interfaces:** `_public_write_failure_oracle(database, case, monkeypatch, *, seed, cloud, failure_at)` consumes the real existing-adult case and already HMAC-verified persisted cloud receipt. It invokes actual public `decide` and returns the exact production authority, cleanup object, and resource-cleanup error. The caller handles lifetime/finalizer refusal separately.

- [ ] Remove the old held comment, `failure_at` parametrization and entire stale `test_public_decide_orders_real_shells_and_preserves_failed_close` function. Replace them with this non-test oracle. The two cases are collected by the exact-child parent in Task 3; do not leave duplicate in-process executions.

```python
async def _public_write_failure_oracle(database, case, monkeypatch, *, seed, cloud, failure_at):
    assert failure_at in {"start", "decision"}
    capture, source = case.capture, case.capture.source
    assert type(source) is _ProductionSearchTurnAuthorityProvider
    assert case.workflow._authority_provider is source is case.bridge._subject_source
    assert source._sessions is capture.sessions
    assert source._uow_factory is database.factory
    assert source._profiles is seed.identity_services.profiles
    assert source._consent_evidence is seed.identity_services.consent_evidence
    assert source._privacy_authority is seed.privacy is capture.source_privacy
    assert capture.tracker is seed.tracker
    assert capture.tracker.authority is seed.privacy
    assert source._context_producer is capture.provider
    assert capture.record is case.handoff.current is None
    assert case.originals == case.authority_originals == []
    assert cloud.subject_id == capture.adult.id
    assert cloud.household_id == capture.admission.household_id
    assert cloud.id in capture.adult.current_consent_receipt_ids
    before = await _snapshot(database)
    primary, events, authorities, authority_calls = _Primary(), [], [], []
    case.primary = primary
    start = workflow_module.ControlledSearchWorkflow._start_status
    decision = workflow_module.ControlledSearchWorkflow._enter_decision
    run = AsyncUnitOfWork.run_sync
    prepare_authority = source.prepare
    fail = False

    async def authority(*, turn_id, provider_context):
        assert turn_id == case.admission.turn_id
        assert provider_context is capture.context
        assert case.handoff.current is None and case.bridge._slot is None
        assert case.originals == case.acknowledgments == case.callback_results == []
        assert events == []
        authority_calls.append((turn_id, provider_context))
        assert not case.observing_authority
        case.observing_authority = True
        try:
            result = await prepare_authority(
                turn_id=turn_id, provider_context=provider_context
            )
        finally:
            case.observing_authority = False
        assert type(result) is workflow_module.SearchTurnAuthorityContext
        assert result.subject_id == capture.subject.subject_id == cloud.subject_id
        assert result.household_id == cloud.household_id == case.admission.household_id
        assert result.turn_id == case.admission.turn_id
        assert result.session_id == case.admission.context_session_id
        assert result.profile_class is capture.adult.profile_class
        assert result.subject_authority_generation == capture.adult.authority_generation
        assert result.reasoning.consent_receipt_ids == (cloud.id,)
        assert result.reasoning.privacy_receipt_id == seed.privacy.receipt_id_for(
            result.privacy_generation
        )
        assert case.authority_originals
        assert all(item.terminal_release_complete for item in case.authority_originals)
        assert all(
            item.transaction_outcome.state == "rolled_back"
            for item in case.authority_originals
        )
        assert all(
            any(item is retained for retained in capture.setup_originals)
            for item in case.authority_originals
        )
        assert case.originals == case.acknowledgments == case.callback_results == []
        authorities.append(result)
        events.append("authority")
        return result

    async def starting(workflow, record, *, ownership):
        nonlocal fail
        assert workflow is case.workflow and record is case.record
        assert ownership is case.start and ownership._subject is capture.subject
        assert events == ["authority"] and len(authorities) == 1
        fail = failure_at == "start"
        result = await start(workflow, record, ownership=ownership)
        _resolved(case, case.originals[-1], "committed")
        events.append("start_ack")
        return result

    async def deciding(workflow, record):
        nonlocal fail
        assert workflow is case.workflow and record is case.record
        assert events == ["authority", "start_ack"]
        fail = failure_at == "decision"
        result = await decision(workflow, record)
        _resolved(case, case.originals[-1], "committed")
        events.append("decision_ack")
        return result

    async def before_worker(original, callback):
        if fail and any(item is original for item in case.originals):
            assert original is case.originals[-1]
            raise primary
        return await run(original, callback)

    with monkeypatch.context() as patch:
        patch.setattr(source, "prepare", authority)
        patch.setattr(workflow_module.ControlledSearchWorkflow, "_start_status", starting)
        patch.setattr(workflow_module.ControlledSearchWorkflow, "_enter_decision", deciding)
        patch.setattr(workflow_module.ControlledSearchWorkflow, "_decide", _forbidden)
        patch.setattr(AsyncUnitOfWork, "run_sync", before_worker)
        with pytest.raises(_Primary) as caught:
            await _call(case, "decide")
    assert caught.value is primary
    assert authority_calls == [(case.admission.turn_id, capture.context)]
    assert len(authorities) == 1
    assert events == (["authority"] if failure_at == "start" else ["authority", "start_ack"])
    assert len(case.originals) == (1 if failure_at == "start" else 2)
    assert case.callback_results == ([] if failure_at == "start" else [None])
    assert [item[1] for item in case.acknowledgments] == (
        ["rolled_back"] if failure_at == "start" else ["committed", "rolled_back"]
    )
    assert all(item.terminal_release_complete for item in case.originals)
    assert not any(
        shell_original is authority_original
        for shell_original in case.originals
        for authority_original in case.authority_originals
    )
    assert not database.factory._transaction_lock.locked()
    _resolved(case, case.originals[-1], "rolled_back")
    record = case.record
    assert capture.record is record
    assert record.closing and record.phase == "CLEANUP_FAILED"
    assert not record.status.retired
    assert record.status.cursor is None or not record.status.cursor.cleanup_complete
    assert record.status.acknowledgment == "rolled_back"
    assert len(case.cleanups) == 1
    cleanup = case.cleanups[0]
    assert cleanup.owner is not None and cleanup.owner.done()
    assert not cleanup.owner.cancelled()
    error = cleanup.owner.result().error
    assert type(error) is PermissionError
    assert str(error) == "full_lifecycle_prerequisite_missing"
    assert any(task is cleanup.owner for task in database.additional_cleanup_tasks)
    assert getattr(primary, "__notes__", ())
    with pytest.raises(RuntimeError, match="^operation_coverage_unproven$"):
        case.handoff.begin(case.admission.turn_id, provider_context=capture.context)
    if failure_at == "start":
        assert await _snapshot(database) == before
        assert _cursor(case) is None
    else:
        await _assert_rows(database, case, "starting", 0)
        assert case.originals[0].transaction_outcome.state == "committed"
        assert case.originals[0] is not case.originals[1]
        assert (
            case.originals[0].transaction_outcome.transaction_id
            != case.originals[1].transaction_outcome.transaction_id
        )
    return authorities[0], cleanup, error
```

The injected fault is the existing before-worker write fault on the real shell original. The authority call is permitted to finish first. Its callbacks retain their authentic results; only shell callbacks retain the original None quarantine oracle. Start failure has one rolled-back shell original and no status row; decision failure has one committed start plus one rolled-back decision original and preserves the actual starting row/revision. Genuine `workflow.failed`, handoff cleanup, and unavailable-resource ports remain active. The original opaque primary survives, with base exception notes and its exact identity checked outside the expected-exception boundary.

## Task 3: Add two exact child cases to the current harness

**Files:** Modify `tests/fixtures/search_workflow_shell_capture_probe.py` and `tests/integration/search/test_search_workflow_shell_capture_faults.py`. Keep the current four-scenario `SCENARIOS`, `_probe` body, `_PROBE_ROOTS`, and their oracles unchanged.

**Interfaces:** The child accepts new selectors `public_start` and `public_decision` and dispatches those to `_public_probe`. Every process owns its database/seed/shell contexts and uses the existing real finalizers. The parent continues using the exact Popen PID, inherited group, bounded communicate, normal exit and retained database-file checks.

- [ ] Add these imports to the child probe:

```python
from tuntun_core.domain.profile import ConsentPurpose

from tests.fixtures.budget import catalog
from tests.integration.search.test_search_existing_subject_capture_fixture import _existing_adult_case
```

- [ ] Add the complete public probe body:

```python
PUBLIC_SCENARIOS = ("public_start", "public_decision")


async def _public_probe(scenario, root):
    assert scenario in PUBLIC_SCENARIOS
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
    seed_context = _existing_adult_case(database, clock, catalog.__wrapped__(), evidence)
    seed, admission = await seed_context.__aenter__()
    _PROBE_ROOTS.append((seed_context, seed, admission))
    assert seed.workflow._handoff.current is None
    assert seed.bridge._slot is seed.bridge._subject_source is None
    assert seed.bridge._subject_preparation is None
    cloud = await seed.identity_services.consents.require_current_hmac_valid(
        seed.adult.household_id, seed.adult.id, ConsentPurpose.CLOUD_REASONING, clock.now()
    )
    assert cloud.granted and cloud.purpose is ConsentPurpose.CLOUD_REASONING
    monkeypatch = pytest.MonkeyPatch()
    case_context = shell._case(
        database, clock, evidence, monkeypatch, begin=False,
        existing_adult=(seed, admission),
    )
    case = await case_context.__aenter__()
    capture = case.capture
    context, subject, source = capture.context, capture.subject, capture.source
    sessions, tracker = capture.sessions, capture.tracker
    _PROBE_ROOTS.append((case_context, case, capture, context, subject, source, sessions, tracker))
    assert capture.record is case.handoff.current is None
    assert case.workflow is not seed.workflow
    assert case.workflow._authority_provider is source is seed.bridge._subject_source
    assert case.handoff.operations is tracker is seed.tracker
    assert capture.source_privacy is seed.privacy is tracker.authority
    assert capture.sessions._coordinator.privacy_authority is seed.privacy
    assert capture.sessions._coordinator.operations is tracker
    assert capture.originals is case.originals
    authority, cleanup, cleanup_error = await shell._public_write_failure_oracle(
        database, case, monkeypatch, seed=seed, cloud=cloud,
        failure_at=scenario.removeprefix("public_"),
    )
    record, owner = case.record, cleanup.owner
    assert owner is not None and owner.done() and not owner.cancelled()
    assert owner.result().error is cleanup_error
    assert database.additional_cleanup_tasks == [owner]
    # The oracle already observed the real resource failure; case lifetime now
    # persists that exact error and tries the genuine manager finish.
    _PROBE_ROOTS.append((
        authority, cloud, record, cleanup, owner, cleanup_error,
        tuple(case.originals), tuple(case.authority_originals),
    ))
    rows, prior = await shell._snapshot(database), shell._cursor(case)
    with pytest.raises(PermissionError, match="^full_lifecycle_prerequisite_missing$") as caught:
        await case_context.__aexit__(None, None, None)
    assert caught.value is cleanup_error
    assert cleanup.owner is owner and owner.result().error is cleanup_error
    assert tracker._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
    assert record.closing and record.phase == "CLEANUP_FAILED"
    assert not record.status.retired
    assert record.status.attempt is None
    assert record.status.acknowledgment == "rolled_back"
    assert shell._cursor(case) == prior
    assert await shell._snapshot(database) == rows
    finish = capture.finish_task
    assert finish is not None and finish is not owner
    assert finish.done() and not finish.cancelled()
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
    assert capture.body_released and not capture.session_finished
    assert capture in support._CAPTURE_FIXTURE_CUSTODY
    assert capture.context is context and capture.subject is subject
    assert capture.source is source and capture.sessions is sessions
    assert capture.tracker is tracker and capture.record is record
    assert capture.sessions.active is capture.admission
    assert case.primary is not None and getattr(case.primary, "__notes__", ())
    assert case.authority_originals
    assert all(item.terminal_release_complete for item in case.authority_originals)
    assert all(item.terminal_release_complete for item in case.originals)
    _PROBE_ROOTS.append((finish, finish_error, rows, prior))
    _database_roots(database, custody, engine, pool, factory, lease)
    # This is the real seed context's finalizer. Its untouched answer workflow
    # never owned the new capture session or the public shell record.
    assert await seed_context.__aexit__(None, None, None) is False
    assert seed.workflow._handoff.current is None
    assert capture in support._CAPTURE_FIXTURE_CUSTODY
    assert not capture.session_finished
    assert database.additional_cleanup_errors == [cleanup_error, finish_error]
    assert database.additional_cleanup_tasks == [owner, finish]
    assert await shell._snapshot(database) == rows
    registration_closed = factory._registration_closed
    with pytest.raises(PermissionError) as finalizer_caught:
        await database_context.__aexit__(None, None, None)
    assert finalizer_caught.value is cleanup_error
    assert database.additional_cleanup_errors[0] is cleanup_error
    assert factory._registration_closed is registration_closed
    _database_roots(database, custody, engine, pool, factory, lease)
    assert await shell._snapshot(database) == rows
    assert capture in support._CAPTURE_FIXTURE_CUSTODY
    assert not capture.session_finished
    assert record.status.acknowledgment == "rolled_back" and not record.status.retired
    assert shell._cursor(case) == prior
    monkeypatch.undo()
```

All substantive proof assertions are outside expected-exception boundaries. The case finalizer first retains the actual cleanup owner's PermissionError, then the actual capture finish task raises provider_operations_unproven; neither is fabricated. The seed context's real finalizer is explicitly driven and shown not to own or repair the new session. Finally the real database context refuses the same first retained resource error; `_database_roots` verifies original custody, engine/pool, factory, lease, zero shutdowns, no closing/closed/shutdown task, existing file, and held lease.

- [ ] Replace only the child's `main` body:

```python
def main():
    scenario, raw_root = sys.argv[1:]
    root = Path(raw_root)
    assert root.is_absolute() and root.is_dir()
    if scenario in PUBLIC_SCENARIOS:
        asyncio.run(_public_probe(scenario, root))
    else:
        assert scenario in SCENARIOS
        asyncio.run(_probe(scenario, root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}), flush=True)
```

Keep its existing `if __name__ == "__main__": main()` unchanged.

- [ ] Extend the parent parametrization to six cases. Complete parent file (only the scenario list differs from current source):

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
    "scenario",
    (
        "unknown_start", "unknown_decision", "close_in_read", "close_after_exit",
        "public_start", "public_decision",
    )
)
def test_shell_fault_retains_database_until_exact_child_exits(tmp_path, scenario):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve()) for path in sys.path)
    with subprocess.Popen(
        [
            sys.executable,
            "-B",
            "-m",
            "tests.fixtures.search_workflow_shell_capture_probe",
            scenario,
            str(tmp_path),
        ],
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
        assert json.loads(stdout) == {"scenario": scenario, "pid": child.pid, "pgid": os.getpgrp()}
    assert child.returncode == 0
    assert (tmp_path / "owned-budget" / "status-budget.db").is_file()
    print(f"shell fault {scenario}: exact child exited normally; database hold retained")
    if stderr:
        print(stderr, file=sys.stderr, end="")
```

## Task 4: ROOT-only finite integration gate

- [ ] Before any implementation release, ROOT source-reviews this proposal and checks that the qualified seven frozen source paths were untouched by this source-only turn. Following a separate release, only the same three shell/probe/parent Python files above change.
- [ ] After those edits are source-reviewed, ROOT runs the exact two new cases first, under the existing 180-second process-group wrapper. Their timeout/kill must remain failure, and refused-finalizer scratch must remain. Then run the existing 45-case slice once because the common case constructor changed. Do not run dependencies/install/native/robot/VPN or widen the gate to unrelated work.

```sh
df -k /private/tmp .
bounded .venv/bin/pytest -p no:cacheprovider -q -x \
  'tests/integration/search/test_search_workflow_shell_capture_faults.py::test_shell_fault_retains_database_until_exact_child_exits[public_start]' \
  'tests/integration/search/test_search_workflow_shell_capture_faults.py::test_shell_fault_retains_database_until_exact_child_exits[public_decision]'
bounded .venv/bin/pytest -p no:cacheprovider -q -x \
  tests/integration/search/test_search_status_workflow_shell.py
bounded .venv/bin/pytest -p no:cacheprovider -q -x \
  tests/integration/search/test_search_workflow_shell_capture_faults.py \
  -k 'not public_start and not public_decision'
```

Proposed expected counts if qualified: 2 new child PASS, then 41 shell PASS, then 4 existing child PASS (2 new cases deselected). This replaces the two held tests with two contained cases and preserves the previously qualified 45; it does not claim any of those outcomes have occurred. Stop below 512 MiB available or on ENOSPC, failed proof assertion, unexpected source/owner identity, timeout or signal termination; preserve the original evidence rather than retrying to erase it.

The existing finite wrapper, included to make execution concrete if not already defined:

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

- [ ] ROOT records actual selectors/results, exact child normal exits, retained scratch paths and first-error identity evidence before claiming integration success. No Git or full-goal closure step is part of this bounded proposal.

## Source self-review

- Existing-adult source selected before context capture; workflow constructed with that exact source. No configured source, session, tracker admission or production authority gets replaced.
- Real SQL consent and production authority prepare complete before begin/start; the authority wrapper only observes and returns the actual DTO.
- Authority originals are retained separately and in setup custody, while native shell result/count/ack assertions remain exact.
- True public failure retains the first opaque primary, authentic native rollback acknowledgment, real failed cleanup owner/error, coverage fault, and unretired status.
- Child calls actual case, seed, and database finalizers. Actual finish-task exception and database first-error identity are independently asserted. Normal child exit is containment only.
- Normal authority-negative and four existing child oracles remain unchanged; only the common constructor gains an explicit mode. Finite regression gate covers that common change.
- Source-only result contains all changed/new bodies and callers, exact selectors and a finite gate; no unresolved positive-authority prerequisite remains in the inspected source. Runtime integration is still unperformed and belongs to ROOT.
