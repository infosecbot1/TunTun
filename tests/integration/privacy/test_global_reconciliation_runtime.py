from __future__ import annotations

import asyncio
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4, uuid5

import pytest
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
    PrivacyPostResponseJobRepository,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.audit.privacy_receipts import PrivacyAuditReceiptAdapter
from tuntun_core.services.budget.privacy_reconciliation import (
    PrivacyBudgetReconciliationAdapter,
)
from tuntun_core.services.poc.operation_tasks import _create_attached_task
from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    PrivacyComponentReconciler,
    ReachyPrivacyAckAdapter,
)
from tuntun_core.services.privacy.operation_lifetime import ClosedOperationDrain, CoverageFaultCode
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobDraft,
    privacy_global_effect_idempotency_key,
)
from tuntun_core.services.privacy.transport_reconciliation import (
    PrivacyTransportReconciliationAdapter,
)
from tuntun_core.services.providers.attempts import RetryPolicy
from tuntun_core.services.providers.defaults import load_provider_defaults
from tuntun_core.services.search import workflow as search_workflow
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState
from tuntun_core.workers.privacy_post_response_worker import (
    PrivacyEffectBatchError,
    PrivacyPostResponseWorker,
    PrivacyRecoveryReceipt,
    PrivacyRecoveryReceiptFactory,
)

from tests.integration.identity.test_production_container_wiring import _reasoning_template
from tests.integration.privacy.global_reconciliation_support import NativeCase, make_native_case
from tests.integration.search import test_controlled_search_workflow_composition as search_case
from tests.integration.search import test_search_operation_budget_drain as search_budget
from tests.integration.search.test_search_status_budget_writes import database as search_database

__all__ = ["search_database"]

pytest_plugins = (
    "tests.fixtures.provider_routes",
    "tests.fixtures.budget",
    "tests.fixtures.provider_egress",
)


class _WorkerClock:
    """Keep SQL lease time deterministic without advancing it from heartbeats."""

    def __init__(self, clock: Any) -> None:
        self._clock = clock
        self._sleep_release = asyncio.Event()

    def now(self) -> datetime:
        return self._clock.now()

    def monotonic(self) -> float:
        return asyncio.get_running_loop().time()

    async def sleep(self, seconds: float) -> None:
        del seconds
        await self._sleep_release.wait()


class _SafeReachy:
    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


class _UnsafeReachy:
    def __init__(self) -> None:
        self.calls: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> object:
        self.calls.append(turn_id)
        return object()


class _OldAttemptReachy(_SafeReachy):
    def __init__(self) -> None:
        self.entered = asyncio.Event()
        self.cancelled = asyncio.Event()
        self.release = asyncio.Event()
        self.task: asyncio.Task[Any] | None = None
        self.calls = 0

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.calls += 1
        if self.calls == 1:
            self.task = asyncio.current_task()
            self.entered.set()
            try:
                await self.release.wait()
            except asyncio.CancelledError:
                self.cancelled.set()
                await self.release.wait()
        return await super().stop_all(turn_id)


class _ImmediateAckPort:
    def __init__(self, component: str) -> None:
        self.component = component

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        assert request.component_code == self.component
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=uuid5(request.job_id, request.idempotency_key),
        )


class _GatedAckPort:
    """Hold an actual delegated component result at its return boundary."""

    def __init__(self, delegate: _ImmediateAckPort, *, expected: int = 1) -> None:
        self.delegate = delegate
        self.expected = expected
        self.calls = 0
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        receipt = await self.delegate.acknowledge_privacy_component(request)
        self.calls += 1
        if self.calls == self.expected:
            self.entered.set()
        await self.release.wait()
        return receipt


class _GlobalAudit:
    """Synthetic only for scope-free global audit; job audit stays concrete."""

    def __init__(self, concrete: PrivacyAuditReceiptAdapter) -> None:
        self._concrete = concrete

    async def append_privacy_once(
        self,
        job: Any,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        return await self._concrete.append_privacy_once(job, idempotency_key=idempotency_key)

    async def append_global_privacy_recovery_once(
        self,
        receipt: PrivacyRecoveryReceipt,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        return PrivacyPostResponseEffectReceipt(
            job_id=receipt.receipt_id,
            effect_name="audit",
            authority_generation=receipt.authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=uuid5(receipt.receipt_id, idempotency_key),
        )


class _RecordingEffect:
    def __init__(self, delegate: Any) -> None:
        self.delegate = delegate
        self.calls: list[tuple[Any, PrivacyPostResponseEffectReceipt]] = []
        self.completed = asyncio.Event()
        self._changed = asyncio.Event()

    def _record(self, scope: Any, result: PrivacyPostResponseEffectReceipt) -> None:
        self.calls.append((scope, result))
        self.completed.set()
        self._changed.set()

    async def wait_calls(self, count: int) -> None:
        while len(self.calls) < count:
            self._changed.clear()
            if len(self.calls) < count:
                await self._changed.wait()

    async def reconcile_open_once(self, job: Any, **kwargs: Any) -> Any:
        result = await self.delegate.reconcile_open_once(job, **kwargs)
        self._record(kwargs["scope"], result)
        return result

    async def reconcile_all_open_once(self, **kwargs: Any) -> Any:
        result = await self.delegate.reconcile_all_open_once(**kwargs)
        self._record(kwargs["scope"], result)
        return result


@dataclass(slots=True)
class _Runtime:
    native: NativeCase
    repository: PrivacyPostResponseJobRepository
    worker: PrivacyPostResponseWorker
    transport: _RecordingEffect
    budget: _RecordingEffect


def _native(
    provider: Any,
    provider_route_request: Any,
    reachy: Any,
    *,
    process_epoch: UUID | None = None,
) -> NativeCase:
    return make_native_case(
        factory=provider.factory,
        clock=provider.clock,
        catalog=provider.catalog,
        provider_reviews=provider.provider_reviews,
        budget_evidence=provider.evidence,
        provider_defaults=load_provider_defaults(Path("config/providers/default.yaml")),
        route_request=provider_route_request,
        reachy=reachy,
        process_epoch=process_epoch,
    )


def _audit(factory: Any, clock: Any) -> PrivacyAuditReceiptAdapter:
    return PrivacyAuditReceiptAdapter(
        factory,
        AsyncAuditLedger(AuditLedger("runtime-privacy-v1", bytes(range(32, 64)), clock)),
        clock=clock,
        audit_commitment_root=bytes(range(32)),
        audit_commitment_key_id="runtime-privacy-payload-v1",
    )


def _components(reachy: Any) -> PrivacyComponentReconciler:
    ports: dict[str, Any] = {
        name: _ImmediateAckPort(name) for name in ACK_NAMES if name != "reachy"
    }
    ports["reachy"] = ReachyPrivacyAckAdapter(reachy)
    return PrivacyComponentReconciler(ports)


def _runtime(
    provider: Any,
    provider_route_request: Any,
    *,
    reachy: Any,
    repository: PrivacyPostResponseJobRepository | None = None,
    components: PrivacyComponentReconciler | None = None,
    process_epoch: UUID | None = None,
) -> _Runtime:
    native = _native(provider, provider_route_request, reachy, process_epoch=process_epoch)
    jobs = repository or PrivacyPostResponseJobRepository(provider.factory)
    transport = _RecordingEffect(PrivacyTransportReconciliationAdapter(native.boundary))
    budget = _RecordingEffect(
        PrivacyBudgetReconciliationAdapter(
            native.core.budget_guard,
            reconciliation_boundary=native.boundary,
            reconciler=native.reconciler,
        )
    )
    worker = PrivacyPostResponseWorker(
        repository=jobs,
        components=_components(reachy) if components is None else components,
        transport=transport,
        budget=budget,
        audit=_GlobalAudit(_audit(provider.factory, provider.clock)),
        receipt_factory=PrivacyRecoveryReceiptFactory(),
        clock=_WorkerClock(provider.clock),
        reconciliation_boundary=native.boundary,
        authority=native.authority,
    )
    return _Runtime(native, jobs, worker, transport, budget)


def _draft(
    runtime: _Runtime,
    *,
    turn_id: UUID | None,
    missing: tuple[str, ...] = (),
) -> PrivacyPostResponseJobDraft:
    return PrivacyPostResponseJobDraft(
        job_id=uuid4(),
        activation_receipt_id=uuid4(),
        authority_generation=runtime.native.authority.current_generation,
        activation=PrivacyActivation(source="watchdog", turn_id=turn_id),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=missing,
        recovery_state="queued_job",
        created_at=runtime.worker.clock.now(),
    )


async def _claim(runtime: _Runtime, draft: PrivacyPostResponseJobDraft) -> Any:
    await runtime.repository.insert_once(draft)
    claim = await runtime.repository.claim_next(runtime.worker.clock.now())
    assert claim is not None and claim.job.job_id == draft.job_id
    return claim


async def _component_states(factory: Any, job_id: UUID) -> dict[str, str]:
    async with factory() as uow:
        rows = await uow.run_sync(
            lambda db: tuple(
                (str(row[0]), str(row[1]))
                for row in db.exec_driver_sql(
                    "SELECT component_code,state FROM privacy_post_response_component_jobs "
                    "WHERE privacy_job_id=? ORDER BY component_code",
                    (str(job_id),),
                ).fetchall()
            )
        )
        await uow.rollback()
    return {str(code): str(state) for code, state in rows}


async def _audit_ids(factory: Any) -> tuple[UUID, ...]:
    async with factory() as uow:
        values = await uow.run_sync(
            lambda db: tuple(
                str(value)
                for value in db.exec_driver_sql("SELECT id FROM audit_receipts ORDER BY ordinal")
                .scalars()
                .all()
            )
        )
        await uow.rollback()
    return tuple(UUID(value) for value in values)


async def _event(event: asyncio.Event) -> None:
    async with asyncio.timeout(5.0):
        await event.wait()


async def _wait_all(*waiters: Any) -> None:
    async with asyncio.timeout(5.0):
        async with asyncio.TaskGroup() as tasks:
            for waiter in waiters:
                tasks.create_task(waiter)


async def _join_tasks(
    *tasks: asyncio.Task[Any] | None,
    expected: tuple[tuple[type[BaseException], str], ...] = (),
) -> None:
    exact = tuple(task for task in tasks if task is not None)
    if not exact:
        return
    async with asyncio.timeout(5.0):
        outcomes = await asyncio.gather(*exact, return_exceptions=True)
    unexpected = [
        outcome
        for outcome in outcomes
        if isinstance(outcome, BaseException)
        and not isinstance(outcome, asyncio.CancelledError)
        and not any(
            type(outcome) is error_type and str(outcome) == message
            for error_type, message in expected
        )
    ]
    if unexpected:
        raise BaseExceptionGroup("unexpected retained task cleanup failures", unexpected)


async def _cleanup_native(
    native: NativeCase,
    *actions: Callable[[], Awaitable[Any]],
) -> None:
    primary = sys.exception()
    failures: list[BaseException] = []
    for action in actions:
        try:
            await action()
        except BaseException as error:
            failures.append(error)
    try:
        await native.aclose()
    except BaseException as error:
        failures.append(error)
    if not failures:
        return
    if primary is not None:
        for failure in failures:
            primary.add_note(
                f"runtime witness cleanup failure: {type(failure).__name__}: {failure}"
            )
        return
    raise BaseExceptionGroup("runtime witness cleanup failures", failures)


async def _cancel_active(native: NativeCase, turn_id: UUID) -> None:
    if native.sessions.active is not None:
        await native.sessions.cancel(turn_id, "cleanup")


async def _close_search(facade: Any | None, turn_id: UUID) -> None:
    if facade is not None:
        await facade.close_turn(turn_id, "cancel")


def _start_budget_probe(
    runtime: _Runtime,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[asyncio.Task[Any], asyncio.Event, list[str]]:
    entered = asyncio.Event()
    selects: list[str] = []
    original_wait = ClosedOperationDrain.wait
    original_exec = UnitOfWork.exec_driver_sql

    async def observed_wait(drain: ClosedOperationDrain, *, deadline: float) -> Any:
        entered.set()
        return await original_wait(drain, deadline=deadline)

    def trace(uow: UnitOfWork, statement: str, parameters: Any = ()) -> Any:
        normalized = " ".join(statement.split())
        if normalized.startswith("SELECT") and "budget_reservations" in normalized:
            selects.append(normalized)
        return original_exec(uow, statement, parameters)

    monkeypatch.setattr(ClosedOperationDrain, "wait", observed_wait)
    monkeypatch.setattr(UnitOfWork, "exec_driver_sql", trace)
    observation = runtime.native.authority.state_snapshot()
    target = PrivacyRecoveryReceiptFactory().new_global_sweep(
        observation, "periodic_recovery", runtime.worker.clock.now()
    )
    scope = runtime.native.boundary.issue_scope(
        target=target,
        observation=observation,
        deadline=asyncio.get_running_loop().time() + 5.0,
    )
    task = asyncio.create_task(
        runtime.budget.delegate.reconcile_all_open_once(
            authority_generation=target.authority_generation,
            idempotency_key=privacy_global_effect_idempotency_key(target.idempotency_key, "budget"),
            scope=scope,
        )
    )
    return task, entered, selects


@pytest.mark.asyncio
async def test_job_effects_progress_independently_when_reachy_safety_blocks(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    historical = await production_provider_gateway_case()
    reachy = _UnsafeReachy()
    runtime = _runtime(historical, provider_route_request, reachy=reachy)
    native = runtime.native
    try:
        native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
        admission = await native.sessions.open(uuid4(), uuid4())
        assert historical.route.turn_id != admission.turn_id
        native.authority.close_and_capture()
        claim = await _claim(
            runtime,
            _draft(runtime, turn_id=admission.turn_id, missing=tuple(ACK_NAMES)),
        )
        with pytest.raises(PrivacyEffectBatchError, match="component:reachy|transport"):
            await runtime.worker.process(claim)

        pending = await runtime.repository.load(claim.job.job_id)
        assert pending is not None and pending.state == "pending"
        assert pending.budget_reconciled and pending.audit_appended
        assert not pending.transport_reconciled
        states = await _component_states(historical.factory, claim.job.job_id)
        assert states["reachy"] == "pending"
        assert all(state == "completed" for name, state in states.items() if name != "reachy")
        assert (await historical.proof_rows())[0][:2] == ("released", "finished")
        assert native.coordinator.state is CoordinatorState.SAFETY_BLOCKED
        assert reachy.calls and all(turn == admission.turn_id for turn in reachy.calls)
    finally:
        await _cleanup_native(native)


@pytest.mark.asyncio
async def test_sticky_operation_coverage_fault_blocks_budget_sql_but_not_other_effects(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = await production_provider_gateway_case()
    runtime = _runtime(provider, provider_route_request, reachy=_SafeReachy())
    try:
        runtime.native.tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
        assert runtime.native.tracker._entries == {}
        claim = await _claim(runtime, _draft(runtime, turn_id=None, missing=tuple(ACK_NAMES)))
        reservation_sql: list[str] = []
        original = UnitOfWork.exec_driver_sql

        def trace(uow: UnitOfWork, statement: str, parameters: Any = ()) -> Any:
            normalized = " ".join(statement.split())
            if "budget_reservations" in normalized:
                reservation_sql.append(normalized)
            return original(uow, statement, parameters)

        monkeypatch.setattr(UnitOfWork, "exec_driver_sql", trace)
        with pytest.raises(PrivacyEffectBatchError, match="budget|transport"):
            await runtime.worker.process(claim)
        pending = await runtime.repository.load(claim.job.job_id)
        assert pending is not None and pending.audit_appended and not pending.budget_reconciled
        states = await _component_states(provider.factory, claim.job.job_id)
        assert states and set(states.values()) == {"completed"}
        assert reservation_sql == []
    finally:
        await _cleanup_native(runtime.native)


@pytest.mark.asyncio
async def test_budget_marker_commit_failure_reclaims_original_job_without_duplicate_ledger(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = await production_provider_gateway_case()
    await provider.mark_network_invocation_starting()
    repository = PrivacyPostResponseJobRepository(provider.factory)
    runtime = _runtime(
        provider,
        provider_route_request,
        reachy=_SafeReachy(),
        repository=repository,
    )
    original_exec = UnitOfWork.exec_driver_sql
    original_commit = UnitOfWork.commit
    failure_pending = True
    failures = 0
    reservation_selects: list[str] = []

    def tag(uow: UnitOfWork, statement: str, parameters: Any = ()) -> Any:
        result = original_exec(uow, statement, parameters)
        normalized = " ".join(statement.split())
        if normalized.startswith("SELECT") and "budget_reservations" in normalized:
            reservation_selects.append(normalized)
        if normalized.startswith(
            "UPDATE privacy_post_response_jobs SET budget_reconciled=1,budget_receipt_id=?"
        ):
            uow._runtime_budget_marker = True
        return result

    def fail_exact_commit(uow: UnitOfWork) -> None:
        nonlocal failure_pending, failures
        if failure_pending and getattr(uow, "_runtime_budget_marker", False):
            failure_pending = False
            failures += 1
            raise RuntimeError("injected_budget_marker_commit_failure")
        original_commit(uow)

    monkeypatch.setattr(UnitOfWork, "exec_driver_sql", tag)
    monkeypatch.setattr(UnitOfWork, "commit", fail_exact_commit)
    try:
        claim = await _claim(runtime, _draft(runtime, turn_id=None))
        with pytest.raises(PrivacyEffectBatchError, match="budget"):
            await runtime.worker.process(claim)
        first = await repository.load(claim.job.job_id)
        assert first is not None and first.state == "pending"
        assert not first.budget_reconciled and first.budget_receipt_id is None
        assert failures == 1 and await provider.ledger_count() == 1
        original_audit = await _audit_ids(provider.factory)
        assert len(original_audit) == 1
        assert len(runtime.budget.calls) == 1
        first_scope, first_receipt = runtime.budget.calls[0]

        replay = await repository.claim_next(runtime.worker.clock.now())
        assert replay is not None and replay.job.job_id == claim.job.job_id
        assert replay.fence > claim.fence and replay.owner != claim.owner
        await runtime.worker.process(replay)

        completed = await repository.load(claim.job.job_id)
        assert completed is not None and completed.state == "completed"
        assert completed.budget_receipt_id == first_receipt.downstream_receipt_id
        assert len(runtime.budget.calls) == 2
        replay_scope, replay_receipt = runtime.budget.calls[1]
        assert replay_scope is not first_scope
        assert replay_receipt.downstream_receipt_id == first_receipt.downstream_receipt_id
        assert await provider.ledger_count() == 1
        assert await _audit_ids(provider.factory) == original_audit
        assert sum("COUNT(*),MAX(id)" in sql for sql in reservation_selects) >= 2
        assert sum("WHERE state IN ('reserved','sent')" in sql for sql in reservation_selects) >= 2
    finally:
        await _cleanup_native(runtime.native)


def _gated_components(reachy: Any, gate: _GatedAckPort) -> PrivacyComponentReconciler:
    ports: dict[str, Any] = {
        name: _ImmediateAckPort(name) for name in ACK_NAMES if name != "reachy"
    }
    ports["reachy"] = ReachyPrivacyAckAdapter(reachy)
    ports["graph"] = gate
    return PrivacyComponentReconciler(ports)


@pytest.mark.asyncio
async def test_final_stale_scope_keeps_global_attempt_retryable(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    provider = await production_provider_gateway_case()
    reachy = _SafeReachy()
    gate = _GatedAckPort(_ImmediateAckPort("graph"))
    runtime = _runtime(
        provider,
        provider_route_request,
        reachy=reachy,
        components=_gated_components(reachy, gate),
    )
    task: asyncio.Task[Any] | None = None
    try:
        task = asyncio.create_task(
            runtime.worker.global_reconcile_once(runtime.native.authority, "periodic_recovery")
        )
        await _wait_all(
            _event(gate.entered),
            _event(runtime.transport.completed),
            _event(runtime.budget.completed),
        )
        assert len(runtime.worker._global_attempts) == 1
        original_key, original_attempt = next(iter(runtime.worker._global_attempts.items()))
        assert len(runtime.transport.calls) == len(runtime.budget.calls) == 1
        transport_scope = runtime.transport.calls[0][0]
        budget_scope = runtime.budget.calls[0][0]
        assert transport_scope.target is budget_scope.target is original_attempt.receipt
        observed = runtime.native.authority.state_snapshot()
        runtime.native.authority.reopen_after_verified_owner(observed)
        runtime.native.authority.close_and_capture()
        gate.release.set()
        with pytest.raises(PrivacyEffectBatchError, match="scope"):
            await task
        assert runtime.worker.global_sweep_count == 0
        assert runtime.worker._global_attempts.get(original_key) is original_attempt

        receipt = await runtime.worker.global_reconcile_once(
            runtime.native.authority,
            "periodic_recovery",
        )
        assert receipt is not original_attempt.receipt
        assert receipt.authority_generation == runtime.native.authority.current_generation
        assert runtime.worker.global_sweep_count == 1
        assert runtime.worker._global_attempts == {}
    finally:
        gate.release.set()
        await _cleanup_native(
            runtime.native,
            lambda: _join_tasks(
                task,
                expected=((PrivacyEffectBatchError, "privacy_global_sweep_partial:scope"),),
            ),
        )


@pytest.mark.asyncio
async def test_concurrent_same_global_attempt_credits_once_with_distinct_scopes(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    provider = await production_provider_gateway_case()
    reachy = _SafeReachy()
    gate = _GatedAckPort(_ImmediateAckPort("graph"), expected=2)
    runtime = _runtime(
        provider,
        provider_route_request,
        reachy=reachy,
        components=_gated_components(reachy, gate),
    )
    first: asyncio.Task[Any] | None = None
    second: asyncio.Task[Any] | None = None
    try:
        first = asyncio.create_task(
            runtime.worker.global_reconcile_once(runtime.native.authority, "periodic_recovery")
        )
        second = asyncio.create_task(
            runtime.worker.global_reconcile_once(runtime.native.authority, "periodic_recovery")
        )
        await _wait_all(
            _event(gate.entered),
            runtime.transport.wait_calls(2),
            runtime.budget.wait_calls(2),
        )
        first_scope, second_scope = (call[0] for call in runtime.budget.calls)
        assert first_scope is not second_scope
        assert first_scope.target is second_scope.target
        assert first_scope.target.idempotency_key == second_scope.target.idempotency_key
        gate.release.set()
        outcomes = await asyncio.gather(first, second, return_exceptions=True)
        assert sum(type(item) is PrivacyRecoveryReceipt for item in outcomes) == 1
        losing = [item for item in outcomes if type(item) is PrivacyEffectBatchError]
        assert len(losing) == 1
        assert str(losing[0]) == "privacy_global_sweep_partial:scope"
        assert runtime.worker.global_sweep_count == 1
        assert runtime.worker._global_attempts == {}
    finally:
        gate.release.set()
        await _cleanup_native(
            runtime.native,
            lambda: _join_tasks(
                first,
                second,
                expected=((PrivacyEffectBatchError, "privacy_global_sweep_partial:scope"),),
            ),
        )


@pytest.mark.asyncio
async def test_physical_reachy_orphan_allows_producer_proof_but_denies_transport(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    provider = await production_provider_gateway_case()
    reachy = _OldAttemptReachy()
    runtime = _runtime(provider, provider_route_request, reachy=reachy)
    native = runtime.native
    try:
        native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
        admission = await native.sessions.open(uuid4(), uuid4())
        native.authority.close_and_capture()
        observation = native.authority.state_snapshot()
        target = PrivacyRecoveryReceiptFactory().new_global_sweep(
            observation,
            "periodic_recovery",
            runtime.worker.clock.now(),
        )
        scope = native.boundary.issue_scope(
            target=target,
            observation=observation,
            deadline=asyncio.get_running_loop().time() + 5.0,
        )
        key = privacy_global_effect_idempotency_key(target.idempotency_key, "transport")
        with pytest.raises(RuntimeError, match="privacy_transport_cleanup_pending"):
            await runtime.transport.delegate.reconcile_all_open_once(
                authority_generation=target.authority_generation,
                idempotency_key=key,
                scope=scope,
            )
        await _event(reachy.cancelled)
        proof = await native.boundary.budget_proof(scope)
        proof.require_current(reconciler=native.reconciler)
        assert admission.turn_id not in native.coordinator._tasks
        assert native.sessions.active is None
        assert reachy.task is not None and not asyncio.Future.done(reachy.task)
    finally:
        reachy.release.set()
        await _cleanup_native(native, lambda: _join_tasks(reachy.task))


@pytest.mark.asyncio
async def test_qwen_attempt_runner_is_covered_before_reservation_sql(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = await production_provider_gateway_case()
    runtime = _runtime(provider, provider_route_request, reachy=_SafeReachy())
    native = runtime.native
    household_id, turn_id = uuid4(), uuid4()
    entered, release = asyncio.Event(), asyncio.Event()
    owner: asyncio.Task[Any] | None = None
    budget_task: asyncio.Task[Any] | None = None
    try:
        native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
        await native.sessions.open(household_id, turn_id)
        runner = native.core.qwen_fallback.router._attempt_runner
        assert runner._operations is native.tracker
        original = runner._pre_reservation_authorizer
        assert original is not None

        async def held(template: Any) -> None:
            entered.set()
            await release.wait()
            await original(template)

        monkeypatch.setattr(runner, "_pre_reservation_authorizer", held)
        provider_calls: list[tuple[Any, ...]] = []

        async def forbidden(*args: Any) -> None:
            provider_calls.append(args)
            raise AssertionError("Qwen provider invocation escaped pre-reservation denial")

        template = replace(_reasoning_template(), household_id=household_id, turn_id=turn_id)
        owner = asyncio.create_task(runner.run(template, RetryPolicy(1, 0), forbidden))
        await _event(entered)
        native.authority.close_and_capture()
        budget_task, drain_entered, selects = _start_budget_probe(runtime, monkeypatch)
        await _event(drain_entered)
        assert not owner.done() and not budget_task.done()
        assert native.tracker._entries and selects == []
        release.set()
        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
            await owner
        assert provider_calls == []
        await budget_task
        assert native.tracker._entries == {}
    finally:
        release.set()
        await _cleanup_native(
            native,
            lambda: _join_tasks(
                owner,
                expected=((PermissionError, "route_invalidated:privacy"),),
            ),
            lambda: _join_tasks(budget_task),
            lambda: _cancel_active(native, turn_id),
        )


@pytest.mark.asyncio
async def test_controlled_search_pending_handoff_is_covered_before_budget_scan(
    search_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    route_uow_factory = search_database.factory
    route_uow_factory.register_commit_signal(
        "search_route_revocation",
        search_budget.CommitSignalProbe(),
    )
    provider = SimpleNamespace(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        evidence=budget_evidence,
    )
    runtime = _runtime(
        provider,
        provider_route_request,
        reachy=_SafeReachy(),
        process_epoch=search_database.process_epoch,
    )
    native = runtime.native
    search: Any | None = None
    facade: Any | None = None
    owner: asyncio.Task[Any] | None = None
    budget_task: asyncio.Task[Any] | None = None
    try:
        native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
        await native.sessions.open(
            search_case.HOUSEHOLD_ID,
            search_case.TURN_ID,
            context_session_id=search_case.SESSION_ID,
        )
        search = search_budget._ObservedBudget(native.core.budget_guard)
        assert native.authority.state_snapshot().process_epoch == search_database.process_epoch
        graph = search_case._status_graph(search_database, provider.clock, provider.evidence)
        async with provider.factory() as original:
            await original.run_sync(graph["status_repository"].install_legacy_index_in_uow)
            await original.commit()

        def resolve(candidate: UUID) -> Any:
            admission = native.sessions.active
            if admission is None or admission.turn_id != candidate:
                raise PermissionError("search_admission_unavailable")
            return admission

        policy = search_budget.WebModePolicy(
            clock=provider.clock.now,
            consents=search_budget.ConsentRepo(expected_now=provider.clock.now()),
            budget=search_budget.SearchBudgetService(
                search,
                status=graph["status"]._worker_facet(),
                status_repository=graph["status_repository"],
            ),
            routes=search_budget._SqlSearchRoutePersistence(
                uow_factory=provider.factory,
                routes=search_budget.SqlSearchRouteAuthorizations(),
                status=graph["status"]._worker_facet(),
                status_repository=graph["status_repository"],
            ),
            citation_compliance=search_budget.compliance_store(now=provider.clock.now()),
            provider_reviews=search_budget.ProviderReviews(),
            policy_versions=search_budget.PolicyVersions(),
        )
        lifecycle = search_budget.SearchRouteTurnLifecycle(
            uow_factory=provider.factory,
            revocation_effects=search_budget.SearchRouteRevocationEffects(
                search_budget.SearchRouteRevocationOutbox()
            ),
            clock=provider.clock.now,
        )
        forbidden = search_budget._ForbiddenProvider()
        events: list[str] = []
        facade = search_workflow.ControlledSearchWorkflow(
            **graph,
            operations=native.tracker,
            resolve_admission=resolve,
            authority_provider=search_case._AuthorityProvider(events, search_workflow),
            intent_builder=search_case._IntentBuilder(events, search_workflow),
            mode_policy=policy,
            adapter_authorizer=forbidden,
            orchestrator_factory=forbidden,
            citation_registries=search_workflow.InMemoryCitationRegistryManager(
                source_gate=search_budget.SourceGate(search_budget.Resolver()),
                head_transport=search_budget.HeadTransport(),
                clock=provider.clock,
            ),
            route_lifecycle=lifecycle,
            first_pass_wire_body_builder=search_case._first_pass_wire_body,
            commitment_root=search_case.ROOT,
            request_commitment_key_id=search_case.KEY_ID,
        )
        search.allow_reserve.set()
        owner = asyncio.create_task(
            facade.decide(search_case.TURN_ID, search_case._provider_context())
        )
        await _event(search.entered)
        plan = await owner
        assert facade._handoff.current.plan is plan
        assert search.reservations and native.tracker._entries
        native.authority.close_and_capture()
        budget_task, drain_entered, selects = _start_budget_probe(runtime, monkeypatch)
        await _event(drain_entered)
        assert owner.done() and not budget_task.done() and selects == []
        assert search.guard is native.core.budget_guard
        assert native.core.sqlcipher_uow_factory is provider.factory
        assert native.tracker._entries
        await facade.close_turn(search_case.TURN_ID, "cancel")
        await budget_task
        assert native.tracker._entries == {}
        assert forbidden.invocations == []
    finally:
        if search is not None:
            search.allow_reserve.set()
        await _cleanup_native(
            native,
            lambda: _join_tasks(owner),
            lambda: _close_search(facade, search_case.TURN_ID),
            lambda: _join_tasks(budget_task),
            lambda: _cancel_active(native, search_case.TURN_ID),
        )


@pytest.mark.asyncio
async def test_ptt_retained_close_child_is_covered_before_budget_scan(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = await production_provider_gateway_case()
    runtime = _runtime(provider, provider_route_request, reachy=_SafeReachy())
    native = runtime.native
    household_id, turn_id = uuid4(), uuid4()
    child_entered, release_child, body_closed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    children: list[asyncio.Task[Any]] = []
    owner: asyncio.Task[Any] | None = None
    budget_task: asyncio.Task[Any] | None = None
    try:
        native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
        await native.sessions.open(household_id, turn_id)
        binding = native.tracker.require_active_turn(
            household_id=household_id,
            turn_id=turn_id,
        )

        async def ptt_owner() -> None:
            phase = PttExecutionPhase(
                tracker=native.tracker,
                binding=binding,
                register_cleanup=lambda request: native.sessions.register_ptt_cleanup(
                    binding, request
                ),
            )

            async def child() -> None:
                child_entered.set()
                await release_child.wait()

            async def close() -> None:
                return None

            phase.install_transport(close)
            phase.ready()
            phase.begin_execution()
            children.append(_create_attached_task(child(), operation_attachments=phase.attachments))
            await _event(child_entered)
            assert (await phase.close_execution()).complete
            body_closed.set()

        owner = asyncio.create_task(ptt_owner())
        await _event(body_closed)
        await owner
        assert native.tracker._entries and not children[0].done()
        native.authority.close_and_capture()
        budget_task, drain_entered, selects = _start_budget_probe(runtime, monkeypatch)
        await _event(drain_entered)
        assert not budget_task.done() and selects == []
        release_child.set()
        await asyncio.gather(*children)
        await budget_task
        assert native.tracker._entries == {}
    finally:
        release_child.set()
        await _cleanup_native(
            native,
            lambda: _join_tasks(owner, *children),
            lambda: _join_tasks(budget_task),
            lambda: _cancel_active(native, turn_id),
        )
