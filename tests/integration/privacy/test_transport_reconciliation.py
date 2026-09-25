from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4, uuid5

import pytest
import pytest_asyncio
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseJobRow,
    privacy_effect_idempotency_key,
    privacy_global_effect_idempotency_key,
    require_effect_receipt_matches_job,
    require_global_effect_receipt_matches,
)
from tuntun_core.services.providers.defaults import load_provider_defaults
from tuntun_core.services.providers.privacy_admission import capture_privacy_permit
from tuntun_core.services.search import workflow as search_workflow
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, SafetyBlockedError
from tuntun_core.workers.privacy_post_response_worker import PrivacyRecoveryReceipt

from tests.integration.privacy.global_reconciliation_support import NativeCase, make_native_case
from tests.integration.search import test_controlled_search_workflow_composition as search_fixtures
from tests.integration.search import test_search_operation_handoff as search_handoff
from tests.integration.search.test_search_status_budget_writes import database as search_database

pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")
__all__ = ["search_database"]

NOW = datetime(2026, 9, 21, 1, 2, 3, 4, tzinfo=UTC)


class _Reachy:
    def __init__(self) -> None:
        self.stopped_turns: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stopped_turns.append(turn_id)
        return _safety_receipt(turn_id)


class _OldAttemptReachy(_Reachy):
    def __init__(self) -> None:
        super().__init__()
        self.first_entered = asyncio.Event()
        self.first_cancelled = asyncio.Event()
        self.release_first = asyncio.Event()
        self.first_task: asyncio.Task[Any] | None = None

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stopped_turns.append(turn_id)
        if len(self.stopped_turns) == 1:
            self.first_task = asyncio.current_task()
            self.first_entered.set()
            try:
                await self.release_first.wait()
            except asyncio.CancelledError:
                self.first_cancelled.set()
                await self.release_first.wait()
        return _safety_receipt(turn_id)


class _UnsafeReachy:
    def __init__(self) -> None:
        self.stopped_turns: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> object:
        self.stopped_turns.append(turn_id)
        return object()


def _safety_receipt(turn_id: UUID | None) -> SafetyReceipt:
    return SafetyReceipt(
        turn_id=turn_id,
        playback_stopped=True,
        motion_stopped=True,
        buffers_cleared=True,
    )


@pytest_asyncio.fixture
async def case_factory(
    route_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    provider_route_request: Any,
) -> Any:
    cases: list[NativeCase] = []

    def build(*, reachy: Any | None = None) -> NativeCase:
        native = make_native_case(
            factory=route_uow_factory,
            clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            provider_defaults=load_provider_defaults(Path("config/providers/default.yaml")),
            route_request=provider_route_request,
            reachy=_Reachy() if reachy is None else reachy,
        )
        cases.append(native)
        return native

    try:
        yield build
    finally:
        for native in reversed(cases):
            await native.aclose()


_SEARCH_NATIVE_CUSTODY: list[dict[str, Any]] = []


@pytest_asyncio.fixture
async def search_native_case(
    search_database, route_clock, catalog, provider_reviews, budget_evidence, provider_route_request
):
    native = make_native_case(
        factory=search_database.factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        provider_defaults=load_provider_defaults(Path("config/providers/default.yaml")),
        route_request=provider_route_request,
        reachy=_Reachy(),
        process_epoch=search_database.process_epoch,
    )
    custody: dict[str, Any] = {"native": native, "cleanup_task": None}
    _SEARCH_NATIVE_CUSTODY.append(custody)
    try:
        yield native
    finally:
        primary = sys.exception()
        try:
            coroutine = native.aclose()
            try:
                task = asyncio.create_task(coroutine, name="search-native-fixture-close")
            except BaseException as construction_error:
                search_database.additional_cleanup_errors.append(construction_error)
                with suppress(BaseException):
                    coroutine.close()
                raise
            custody["cleanup_task"] = task
            search_database.additional_cleanup_tasks.append(task)
            done, _ = await asyncio.wait({task}, timeout=10)
            if task not in done:
                raise AssertionError("search native cleanup remains pending")
            task.result()
        except BaseException as cleanup:
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(
                    primary, f"search native cleanup retained: {type(cleanup).__name__}"
                )
        else:
            _SEARCH_NATIVE_CUSTODY.remove(custody)


def _adapter(case: NativeCase) -> Any:
    try:
        from tuntun_core.services.privacy.transport_reconciliation import (
            PrivacyTransportReconciliationAdapter,
        )
    except ModuleNotFoundError:
        pytest.fail("PrivacyTransportReconciliationAdapter is not implemented")
    return PrivacyTransportReconciliationAdapter(case.boundary)


def _job(*, generation: int, job_id: UUID | None = None) -> PrivacyPostResponseJobRow:
    return PrivacyPostResponseJobRow(
        job_id=uuid4() if job_id is None else job_id,
        activation_receipt_id=uuid4(),
        authority_generation=generation,
        activation=PrivacyActivation(source="watchdog", turn_id=uuid4()),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=("reachy",),
        state="processing",
        lease_owner=uuid4(),
        lease_fence=1,
        lease_heartbeat_at=NOW,
        leased_until=NOW,
        attempt_count=1,
        transport_reconciled=False,
        transport_receipt_id=None,
        budget_reconciled=False,
        budget_receipt_id=None,
        audit_appended=False,
        audit_receipt_id=None,
        recovery_state="queued_job",
        created_at=NOW,
        completed_at=None,
        last_error=None,
    )


def _recovery(
    generation: int,
    *,
    local_authority_closed: bool = True,
) -> PrivacyRecoveryReceipt:
    receipt_id = uuid4()
    return PrivacyRecoveryReceipt(
        receipt_id=receipt_id,
        idempotency_key=f"privacy-global:{receipt_id}",
        source="periodic_recovery",
        authority_generation=generation,
        local_authority_closed=local_authority_closed,
        created_at=NOW,
    )


def _scope(case: NativeCase, target: Any, *, seconds: float = 5.0) -> Any:
    observation = case.authority.state_snapshot()
    return case.boundary.issue_scope(
        target=target,
        observation=observation,
        deadline=asyncio.get_running_loop().time() + seconds,
    )


def _open_native(case: NativeCase) -> None:
    case.authority.reopen_after_verified_owner(case.authority.state_snapshot())


async def _wait_until(predicate: Callable[[], bool], *, timeout: float = 2.0) -> None:
    async with asyncio.timeout(timeout):
        while not predicate():
            await asyncio.sleep(0)


@pytest.mark.asyncio
async def test_job_receipt_uses_exact_scope_target_and_uuid5(case_factory: Any) -> None:
    case = case_factory()
    observation = case.authority.state_snapshot()
    job = _job(generation=observation.generation)
    scope = _scope(case, job)
    key = privacy_effect_idempotency_key(job.job_id, "transport")

    receipt = await _adapter(case).reconcile_open_once(job, idempotency_key=key, scope=scope)

    require_effect_receipt_matches_job(job, receipt, "transport")
    assert receipt.downstream_receipt_id == uuid5(job.job_id, key)


@pytest.mark.asyncio
async def test_global_receipt_carries_scoped_recovery_target_and_uuid5(case_factory: Any) -> None:
    case = case_factory()
    observation = case.authority.state_snapshot()
    target = _recovery(observation.generation)
    scope = _scope(case, target)
    key = privacy_global_effect_idempotency_key(target.idempotency_key, "transport")

    receipt = await _adapter(case).reconcile_all_open_once(
        authority_generation=target.authority_generation,
        idempotency_key=key,
        scope=scope,
    )

    require_global_effect_receipt_matches(
        receipt,
        effect_name="transport",
        authority_generation=target.authority_generation,
        idempotency_key=key,
    )
    assert receipt.job_id == target.receipt_id
    assert receipt.downstream_receipt_id == uuid5(target.receipt_id, key)


@pytest.mark.asyncio
async def test_foreign_scope_wrong_exact_job_and_key_precede_cancellation(
    case_factory: Any,
) -> None:
    reachy = _Reachy()
    case = case_factory(reachy=reachy)
    foreign = case_factory()
    _open_native(case)
    admission = await case.sessions.open(uuid4(), uuid4())
    case.authority.close_and_capture()
    job = _job(generation=case.authority.current_generation)
    scope = _scope(case, job)
    key = privacy_effect_idempotency_key(job.job_id, "transport")
    foreign_scope = foreign.boundary.issue_scope(
        target=job,
        observation=foreign.authority.state_snapshot(),
        deadline=asyncio.get_running_loop().time() + 5.0,
    )

    invalid_calls = (
        (job, key, foreign_scope),
        (replace(job), key, scope),
        (job, f"{key}:wrong", scope),
    )
    for supplied_job, supplied_key, supplied_scope in invalid_calls:
        with pytest.raises((TypeError, ValueError, RuntimeError, PermissionError)):
            await _adapter(case).reconcile_open_once(
                supplied_job,
                idempotency_key=supplied_key,
                scope=supplied_scope,
            )
        assert not case.coordinator.cancel_started.is_set()
        assert reachy.stopped_turns == []
        assert case.sessions.active is admission


@pytest.mark.asyncio
async def test_malformed_job_generation_precedes_cancellation(case_factory: Any) -> None:
    reachy = _Reachy()
    case = case_factory(reachy=reachy)
    _open_native(case)
    admission = await case.sessions.open(uuid4(), uuid4())
    case.authority.close_and_capture()
    job = replace(_job(generation=case.authority.current_generation), authority_generation=True)
    scope = _scope(case, job)

    with pytest.raises((TypeError, ValueError, RuntimeError)):
        await _adapter(case).reconcile_open_once(
            job,
            idempotency_key=privacy_effect_idempotency_key(job.job_id, "transport"),
            scope=scope,
        )
    assert not case.coordinator.cancel_started.is_set()
    assert reachy.stopped_turns == []
    assert case.sessions.active is admission


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", ("generation", "key", "target"))
async def test_wrong_global_target_generation_and_key_precede_cancellation(
    case_factory: Any,
    invalid: str,
) -> None:
    reachy = _Reachy()
    case = case_factory(reachy=reachy)
    _open_native(case)
    admission = await case.sessions.open(uuid4(), uuid4())
    case.authority.close_and_capture()
    target = _recovery(
        case.authority.current_generation,
        local_authority_closed=invalid != "target",
    )
    scope = _scope(case, target)
    generation = target.authority_generation + (1 if invalid == "generation" else 0)
    key = privacy_global_effect_idempotency_key(target.idempotency_key, "transport")
    if invalid == "key":
        key = f"{key}:wrong"

    with pytest.raises((TypeError, ValueError, RuntimeError, PermissionError)):
        await _adapter(case).reconcile_all_open_once(
            authority_generation=generation,
            idempotency_key=key,
            scope=scope,
        )
    assert not case.coordinator.cancel_started.is_set()
    assert reachy.stopped_turns == []
    assert case.sessions.active is admission


@pytest.mark.asyncio
async def test_no_active_session_still_waits_for_unregistered_lexical_body(
    case_factory: Any,
) -> None:
    case = case_factory()
    _open_native(case)
    household_id, turn_id = uuid4(), uuid4()
    binding = case.tracker.admit_turn(
        household_id=household_id,
        turn_id=turn_id,
        permit=capture_privacy_permit(case.authority),
    )
    entered, release = asyncio.Event(), asyncio.Event()

    async def lexical_body() -> None:
        lease = case.tracker.enter(binding)
        try:
            entered.set()
            await release.wait()
        finally:
            lease.finish_body()

    body = asyncio.create_task(lexical_body())
    waiter: asyncio.Task[Any] | None = None
    try:
        await entered.wait()
        case.authority.close_and_capture()
        job = _job(generation=case.authority.current_generation)
        scope = _scope(case, job)
        key = privacy_effect_idempotency_key(job.job_id, "transport")
        waiter = asyncio.create_task(
            _adapter(case).reconcile_open_once(job, idempotency_key=key, scope=scope)
        )
        await _wait_until(lambda: bool(case.tracker._waiters))
        assert case.sessions.active is None
        assert not waiter.done()
        release.set()
        receipt = await waiter
        require_effect_receipt_matches_job(job, receipt, "transport")
        drain = case.tracker.seal_turn(binding)
        drain.require_drained()
        case.tracker.retire_turn(binding)
    finally:
        release.set()
        await asyncio.gather(body, *(() if waiter is None else (waiter,)), return_exceptions=True)


@pytest.mark.asyncio
async def test_old_cancellation_resistant_reachy_owner_denies_no_active_success(
    case_factory: Any,
) -> None:
    reachy = _OldAttemptReachy()
    case = case_factory(reachy=reachy)
    _open_native(case)
    admission = await case.sessions.open(uuid4(), uuid4())
    case.authority.close_and_capture()
    job = _job(generation=case.authority.current_generation)
    scope = _scope(case, job)
    key = privacy_effect_idempotency_key(job.job_id, "transport")

    with pytest.raises(RuntimeError, match="privacy_transport_cleanup_pending"):
        await _adapter(case).reconcile_open_once(job, idempotency_key=key, scope=scope)

    await reachy.first_cancelled.wait()
    old_attempt = reachy.first_task
    assert old_attempt is not None
    proof = await case.boundary.drain(scope)
    proof.require_current(tracker=case.tracker)
    assert case.sessions.active is None
    assert not asyncio.Future.done(old_attempt)
    with pytest.raises(RuntimeError, match="privacy_transport_cleanup_pending"):
        case.sessions.require_closed_cleanup_idle(scope.observation)
    reachy.release_first.set()
    await old_attempt
    case.sessions.require_closed_cleanup_idle(scope.observation)

    receipt = await _adapter(case).reconcile_open_once(job, idempotency_key=key, scope=scope)
    require_effect_receipt_matches_job(job, receipt, "transport")
    assert reachy.stopped_turns[:2] == [admission.turn_id, admission.turn_id]


@pytest.mark.asyncio
async def test_manager_finish_finalizer_and_context_lease_deny_quiescence(
    case_factory: Any,
) -> None:
    case = case_factory()
    _open_native(case)
    admission = await case.sessions.open(uuid4(), uuid4())
    context = case.sessions.active_context_lease(admission.turn_id)
    await context.__aenter__()
    finishing = asyncio.create_task(case.sessions.finish(admission.turn_id))
    try:
        await _wait_until(lambda: case.coordinator.state is CoordinatorState.IDLE)
        case.authority.close_and_capture()
        observed = case.authority.state_snapshot()
        assert not finishing.done()
        assert case.sessions._context_leases[admission.turn_id] == 1
        with pytest.raises(RuntimeError, match="privacy_transport_cleanup_pending"):
            case.sessions.require_closed_cleanup_idle(observed)
    finally:
        await context.__aexit__(None, None, None)
        await finishing
    case.sessions.require_closed_cleanup_idle(case.authority.state_snapshot())


@pytest.mark.asyncio
async def test_safety_blocked_state_denies_transport_success(case_factory: Any) -> None:
    case = case_factory(reachy=_UnsafeReachy())
    _open_native(case)
    await case.sessions.open(uuid4(), uuid4())
    case.authority.close_and_capture()
    job = _job(generation=case.authority.current_generation)
    scope = _scope(case, job)

    with pytest.raises(SafetyBlockedError):
        await _adapter(case).reconcile_open_once(
            job,
            idempotency_key=privacy_effect_idempotency_key(job.job_id, "transport"),
            scope=scope,
        )
    assert case.coordinator.state is CoordinatorState.SAFETY_BLOCKED
    with pytest.raises(RuntimeError, match="privacy_transport_cleanup_pending"):
        case.sessions.require_closed_cleanup_idle(scope.observation)


@pytest.mark.asyncio
async def test_live_reconciliation_owner_denies_but_terminal_retained_entries_do_not(
    case_factory: Any,
) -> None:
    case = case_factory()
    observed = case.authority.state_snapshot()
    release = asyncio.Event()
    owner = asyncio.create_task(release.wait())
    turn_id = uuid4()
    case.coordinator._retain_reconciliation(turn_id, owner)
    try:
        with pytest.raises(RuntimeError, match="privacy_transport_cleanup_pending"):
            case.sessions.require_closed_cleanup_idle(observed)
    finally:
        release.set()
        await owner

    terminal = asyncio.create_task(asyncio.sleep(0))
    await terminal
    case.sessions._operations[(turn_id, "cancel")] = terminal
    case.sessions._context_leases[turn_id] = 0
    case.coordinator._background.add(terminal)
    case.coordinator._tasks[turn_id].add(terminal)
    case.coordinator._cancelling[turn_id] = terminal
    case.coordinator._reconciliation_tasks[turn_id].add(terminal)
    try:
        case.sessions.require_closed_cleanup_idle(observed)
    finally:
        case.sessions._operations.clear()
        case.sessions._context_leases.clear()
        case.coordinator._background.clear()
        case.coordinator._tasks.clear()
        case.coordinator._cancelling.clear()
        case.coordinator._reconciliation_tasks.clear()


@pytest.mark.asyncio
async def test_misleading_task_done_override_cannot_hide_live_owner(case_factory: Any) -> None:
    case = case_factory()
    observed = case.authority.state_snapshot()
    release = asyncio.Event()

    class MisleadingTask(asyncio.Task[Any]):
        def done(self) -> bool:
            return True

    owner = MisleadingTask(release.wait(), loop=asyncio.get_running_loop())
    case.coordinator._background.add(owner)
    try:
        assert owner.done()
        assert not asyncio.Future.done(owner)
        with pytest.raises(RuntimeError, match="privacy_transport_cleanup_pending"):
            case.sessions.require_closed_cleanup_idle(observed)
        release.set()
        await _wait_until(lambda: asyncio.Future.done(owner))
        asyncio.Future.result(owner)
        case.sessions.require_closed_cleanup_idle(observed)
    finally:
        release.set()
        await _wait_until(lambda: asyncio.Future.done(owner))
        with suppress(BaseException):
            asyncio.Future.result(owner)
        case.coordinator._background.discard(owner)


@pytest.mark.asyncio
async def test_cancelled_adapter_waiter_leaves_real_manager_cancel_owner_live(
    case_factory: Any,
) -> None:
    case = case_factory()
    _open_native(case)
    household_id, turn_id = uuid4(), uuid4()
    await case.sessions.open(household_id, turn_id)
    binding = case.tracker.require_active_turn(household_id=household_id, turn_id=turn_id)
    entered, release = asyncio.Event(), asyncio.Event()

    async def lexical_body() -> None:
        lease = case.tracker.enter(binding)
        try:
            entered.set()
            await release.wait()
        finally:
            lease.finish_body()

    body = asyncio.create_task(lexical_body())
    waiter: asyncio.Task[Any] | None = None
    owned: tuple[asyncio.Task[Any], ...] = ()
    try:
        await entered.wait()
        case.authority.close_and_capture()
        job = _job(generation=case.authority.current_generation)
        scope = _scope(case, job)
        key = privacy_effect_idempotency_key(job.job_id, "transport")
        waiter = asyncio.create_task(
            _adapter(case).reconcile_open_once(job, idempotency_key=key, scope=scope)
        )
        await _wait_until(lambda: bool(case.sessions._operations))
        owned = tuple(case.sessions._operations.values())
        assert len(owned) == 1 and not asyncio.Future.done(owned[0])
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiter
        assert not asyncio.Future.done(owned[0])
        with pytest.raises(RuntimeError, match="privacy_transport_cleanup_pending"):
            case.sessions.require_closed_cleanup_idle(scope.observation)
        release.set()
        await asyncio.gather(body, *owned)
        receipt = await _adapter(case).reconcile_open_once(
            job,
            idempotency_key=key,
            scope=scope,
        )
        require_effect_receipt_matches_job(job, receipt, "transport")
    finally:
        release.set()
        await asyncio.gather(
            body,
            *owned,
            *(() if waiter is None else (waiter,)),
            return_exceptions=True,
        )


@pytest.mark.asyncio
async def test_adapter_cancellation_closes_real_controlled_search_owner(
    search_native_case: Any,
    search_database: Any,
) -> None:
    case = search_native_case
    _open_native(case)
    turn_id = search_fixtures.TURN_ID
    await case.sessions.open(
        search_fixtures.HOUSEHOLD_ID,
        turn_id,
        context_session_id=search_fixtures.SESSION_ID,
    )
    assert case.core.sqlcipher_uow_factory is search_database.factory
    assert case.authority.state_snapshot().process_epoch == search_database.process_epoch
    graph = search_fixtures._status_graph(
        search_database, case.core.clock, case.core.budget_evidence
    )
    async with case.core.sqlcipher_uow_factory() as original:
        await original.run_sync(graph["status_repository"].install_legacy_index_in_uow)
        await original.commit()
    dependencies = search_handoff._dependencies(graph)
    dependencies["operations"] = case.tracker

    def resolve(candidate: UUID) -> Any:
        admission = case.sessions.active
        if admission is None or admission.turn_id != candidate:
            raise PermissionError("search_admission_unavailable")
        return admission

    dependencies["resolve_admission"] = resolve
    entered = asyncio.Event()
    original_decide = dependencies["mode_policy"].decide

    async def held_decide(*args: Any, **kwargs: Any) -> Any:
        entered.set()
        await asyncio.Event().wait()
        return await original_decide(*args, **kwargs)

    dependencies["mode_policy"].decide = held_decide
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)

    async def search_owner() -> None:
        try:
            await facade.decide(turn_id, search_fixtures._provider_context())
        finally:
            await facade.close_turn(turn_id, "cancel")

    owner = asyncio.create_task(search_owner())
    case.sessions.track_task(turn_id, owner)
    try:
        async with asyncio.timeout(5):
            while not entered.is_set():
                if owner.done():
                    await owner
                    raise AssertionError("search owner finished before policy")
                await asyncio.sleep(0)
        case.authority.close_and_capture()
        job = _job(generation=case.authority.current_generation)
        scope = _scope(case, job)
        receipt = await _adapter(case).reconcile_open_once(
            job,
            idempotency_key=privacy_effect_idempotency_key(job.job_id, "transport"),
            scope=scope,
        )
        require_effect_receipt_matches_job(job, receipt, "transport")
        assert asyncio.Future.done(owner)
        assert case.tracker._entries == {}
        assert case.sessions.active is None
    finally:
        if not asyncio.Future.done(owner):
            owner.cancel()
        await asyncio.gather(owner, return_exceptions=True)
        await facade.close_turn(turn_id, "cancel")


@pytest.mark.asyncio
async def test_adapter_cancellation_drives_real_ptt_cleanup_edge(case_factory: Any) -> None:
    case = case_factory()
    _open_native(case)
    household_id, turn_id = uuid4(), uuid4()
    await case.sessions.open(household_id, turn_id)
    binding = case.tracker.require_active_turn(household_id=household_id, turn_id=turn_id)
    ready, requested, close_entered, release_close = (
        asyncio.Event(),
        asyncio.Event(),
        asyncio.Event(),
        asyncio.Event(),
    )

    class Supervisor:
        def request_operation_cleanup(self, *, turn_id: UUID, triggered_at: float) -> None:
            assert turn_id == binding._turn
            assert triggered_at <= asyncio.get_running_loop().time()
            requested.set()

    async def ptt_owner() -> None:
        phase = PttExecutionPhase(
            tracker=case.tracker,
            binding=binding,
            register_cleanup=lambda request: case.sessions.register_ptt_cleanup(binding, request),
        )

        async def close_transport() -> None:
            close_entered.set()
            await release_close.wait()

        phase.install_transport(close_transport)
        phase.ready()
        phase.begin_execution()
        phase.bind_supervisor(turn_id=turn_id, supervisor=Supervisor())
        ready.set()
        await requested.wait()
        report = await phase.close_execution()
        assert report.complete

    owner = asyncio.create_task(ptt_owner())
    waiter: asyncio.Task[Any] | None = None
    try:
        await ready.wait()
        case.authority.close_and_capture()
        job = _job(generation=case.authority.current_generation)
        scope = _scope(case, job)
        waiter = asyncio.create_task(
            _adapter(case).reconcile_open_once(
                job,
                idempotency_key=privacy_effect_idempotency_key(job.job_id, "transport"),
                scope=scope,
            )
        )
        await close_entered.wait()
        assert not waiter.done()
        release_close.set()
        receipt = await waiter
        await owner
        require_effect_receipt_matches_job(job, receipt, "transport")
        assert case.tracker._entries == {}
        assert case.sessions.active is None
    finally:
        release_close.set()
        if waiter is not None and not asyncio.Future.done(waiter):
            waiter.cancel()
        if not asyncio.Future.done(owner):
            owner.cancel()
        await asyncio.gather(owner, *(() if waiter is None else (waiter,)), return_exceptions=True)
