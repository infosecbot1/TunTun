from __future__ import annotations

import asyncio
import re
import sys
import threading
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, cast
from uuid import UUID, uuid4, uuid5

import pytest
from tuntun_contracts.budget import BudgetReconciliationRequest, BudgetReservationRequest
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
    PrivacyPostResponseJobRepository,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.budget.privacy_reconciliation import (
    PrivacyBudgetReconciliationAdapter,
)
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
)
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
)
from tuntun_core.services.privacy.reconciliation_boundary import PrivacyReconciliationBoundary
from tuntun_core.services.privacy.transport_reconciliation import (
    PrivacyTransportReconciliationAdapter,
)
from tuntun_core.services.providers.attempts import AttemptRunner, RetryPolicy
from tuntun_core.services.providers.defaults import load_provider_defaults
from tuntun_core.services.providers.privacy_admission import capture_privacy_permit
from tuntun_core.workers.privacy_post_response_worker import (
    PrivacyPostResponseWorker,
    PrivacyRecoveryReceipt,
    PrivacyRecoveryReceiptFactory,
)
from tuntun_testing.fake_providers import RecordingRouteAuthorizer

from tests.integration.privacy.global_reconciliation_support import NativeCase, make_native_case
from tests.integration.providers.test_attempt_runner import _reasoning_template

pytest_plugins = (
    "tests.fixtures.provider_routes",
    "tests.fixtures.budget",
    "tests.fixtures.provider_egress",
)

_NOW = datetime(2026, 9, 21, tzinfo=UTC)
_SQL_SPACE = re.compile(r"\s+")


class _Reachy:
    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


def _native(provider: Any, provider_route_request: Any) -> NativeCase:
    return make_native_case(
        factory=provider.factory,
        clock=provider.clock,
        catalog=provider.catalog,
        provider_reviews=provider.provider_reviews,
        budget_evidence=provider.evidence,
        provider_defaults=load_provider_defaults(Path("config/providers/default.yaml")),
        route_request=provider_route_request,
        reachy=_Reachy(),
    )


def _recovery(native: NativeCase) -> PrivacyRecoveryReceipt:
    observation = native.authority.state_snapshot()
    receipt_id = uuid4()
    return PrivacyRecoveryReceipt(
        receipt_id=receipt_id,
        idempotency_key=f"privacy-global:{receipt_id}",
        source="periodic_recovery",
        authority_generation=observation.generation,
        local_authority_closed=True,
        created_at=_NOW,
    )


def _adapter(native: NativeCase) -> PrivacyBudgetReconciliationAdapter:
    return PrivacyBudgetReconciliationAdapter(
        native.core.budget_guard,
        reconciliation_boundary=native.boundary,
        reconciler=native.reconciler,
    )


async def _reconcile(native: NativeCase) -> PrivacyPostResponseEffectReceipt:
    target = _recovery(native)
    scope = native.boundary.issue_scope(
        target=target,
        observation=native.authority.state_snapshot(),
        deadline=asyncio.get_running_loop().time() + 15.0,
    )
    return await _adapter(native).reconcile_all_open_once(
        authority_generation=target.authority_generation,
        idempotency_key=f"{target.idempotency_key}:effect:budget_reconcile",
        scope=scope,
    )


async def _wait(event: asyncio.Event) -> None:
    async with asyncio.timeout(5.0):
        await event.wait()


async def _states(factory: Any) -> tuple[tuple[str, str, str], ...]:
    async with factory() as uow:
        rows = await uow.run_sync(
            lambda db: tuple(
                tuple(map(str, row))
                for row in db.exec_driver_sql(
                    "SELECT id,state,transport_phase FROM budget_reservations ORDER BY id"
                ).fetchall()
            )
        )
        await uow.rollback()
    return cast(tuple[tuple[str, str, str], ...], rows)


async def _ledger_counts(factory: Any) -> dict[str, int]:
    async with factory() as uow:
        rows = await uow.run_sync(
            lambda db: tuple(
                tuple(row)
                for row in db.exec_driver_sql(
                    "SELECT reservation_id,COUNT(*) FROM cost_ledger GROUP BY reservation_id"
                ).fetchall()
            )
        )
        await uow.rollback()
    return {str(row[0]): int(row[1]) for row in rows}


@dataclass(slots=True)
class _SqlTrace:
    kinds: dict[UnitOfWork, str]
    statements: list[tuple[UnitOfWork, str]]

    @classmethod
    def install(cls, monkeypatch: pytest.MonkeyPatch) -> _SqlTrace:
        trace = cls({}, [])
        original = UnitOfWork.exec_driver_sql

        def observed(
            uow: UnitOfWork,
            statement: str,
            parameters: tuple[object, ...] | dict[str, object] = (),
        ) -> Any:
            normalized = _SQL_SPACE.sub(" ", statement.strip()).upper()
            kind = ""
            if normalized.startswith("INSERT INTO BUDGET_RESERVATIONS"):
                kind = "reserve"
            elif normalized.startswith("SELECT COUNT(*),MAX(ID) FROM BUDGET_RESERVATIONS"):
                kind = "snapshot"
            elif normalized.startswith("SELECT ID,REQUEST_ID,ATTEMPT_ID,STATE,OUTCOME,"):
                kind = "page"
            elif normalized == (
                "SELECT COUNT(*) FROM BUDGET_RESERVATIONS WHERE STATE IN ('RESERVED','SENT')"
            ):
                kind = "final"
            if kind:
                trace.kinds[uow] = kind
                trace.statements.append((uow, kind))
            return original(uow, statement, parameters)

        monkeypatch.setattr(UnitOfWork, "exec_driver_sql", observed)
        return trace

    def count(self, kind: str) -> int:
        return sum(item_kind == kind for _, item_kind in self.statements)


def _reservation_request(template: Any) -> BudgetReservationRequest:
    return BudgetReservationRequest(
        household_id=template.household_id,
        turn_id=template.turn_id,
        request_id=template.request_id,
        attempt_id=uuid4(),
        provider=template.provider,
        model=template.model,
        category=template.category,
        usage_ceiling=template.usage_ceiling,
        month_key=template.month_key,
    )


async def _tracked_reserve(
    native: NativeCase,
    request: BudgetReservationRequest,
    committed: asyncio.Event,
    release: asyncio.Event,
) -> UUID:
    binding = native.tracker.admit_turn(
        household_id=request.household_id,
        turn_id=request.turn_id,
        permit=capture_privacy_permit(native.authority),
    )
    lease = native.tracker.enter(binding)
    try:
        reservation = await native.core.budget_guard.reserve(request)
        committed.set()
        await release.wait()
        return reservation.reservation_id
    finally:
        lease.finish_body()
        drain = native.tracker.seal_turn(binding)
        drain.require_drained()
        native.tracker.retire_turn(binding)


class _Cleanup:
    def __init__(self, primary: BaseException | None) -> None:
        self.primary = primary
        self.failures: list[BaseException] = []
        self._failure_ids: set[int] = set()

    def retain(self, error: BaseException) -> None:
        if error is self.primary or id(error) in self._failure_ids:
            return
        self._failure_ids.add(id(error))
        self.failures.append(error)

    async def join(
        self,
        *tasks: asyncio.Task[Any] | None,
        allowed: tuple[type[BaseException], ...] = (),
    ) -> None:
        exact = tuple(dict.fromkeys(task for task in tasks if task is not None))
        if not exact:
            return
        try:
            async with asyncio.timeout(10.0):
                await asyncio.gather(*exact, return_exceptions=True)
        except BaseException as error:
            self.retain(error)
        try:
            results = await asyncio.gather(*exact, return_exceptions=True)
        except BaseException as error:
            self.retain(error)
            return
        for result in results:
            if isinstance(result, BaseException) and not isinstance(result, allowed):
                self.retain(result)

    async def close_native(self, native: NativeCase | None) -> None:
        if native is None:
            return
        try:
            await native.aclose()
        except BaseException as error:
            self.retain(error)

    def finish(self) -> None:
        if not self.failures:
            return
        if self.primary is not None:
            for failure in self.failures:
                self.primary.add_note(
                    f"additional SQL witness cleanup failure: {type(failure).__name__}: {failure}"
                )
            return
        first, *additional = self.failures
        for failure in additional:
            first.add_note(
                f"additional SQL witness cleanup failure: {type(failure).__name__}: {failure}"
            )
        raise first


@pytest.mark.asyncio
async def test_fresh_native_producer_commits_before_scan_lock_and_stale_scan_selects_nothing(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scan_before_lock = asyncio.Event()
    release_scan = asyncio.Event()
    reserve_committed = asyncio.Event()
    release_producer = asyncio.Event()
    original_enter = AsyncUnitOfWork.__aenter__
    native: NativeCase | None = None
    trace: _SqlTrace | None = None
    scan_task: asyncio.Task[Any] | None = None
    producer_task: asyncio.Task[UUID] | None = None

    async def gated_enter(uow: AsyncUnitOfWork) -> AsyncUnitOfWork:
        if asyncio.current_task() is scan_task:
            scan_before_lock.set()
            await release_scan.wait()
        return await original_enter(uow)

    try:
        historical = await production_provider_gateway_case()
        native = _native(historical, provider_route_request)
        trace = _SqlTrace.install(monkeypatch)
        monkeypatch.setattr(AsyncUnitOfWork, "__aenter__", gated_enter)
        scan_task = asyncio.create_task(_reconcile(native), name="stale-prelock-scan")
        await _wait(scan_before_lock)
        assert trace.count("snapshot") == trace.count("page") == trace.count("final") == 0

        native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
        template = replace(
            _reasoning_template(),
            month_key=singapore_month_key(historical.clock.now()),
        )
        producer_task = asyncio.create_task(
            _tracked_reserve(
                native,
                _reservation_request(template),
                reserve_committed,
                release_producer,
            ),
            name="fresh-native-reserve",
        )
        await _wait(reserve_committed)
        assert trace.count("reserve") == 1
        assert not producer_task.done()

        release_scan.set()
        with pytest.raises(PermissionError, match="operation_closed_observation_stale"):
            await scan_task
        assert trace.count("snapshot") == trace.count("page") == trace.count("final") == 0
        states = await _states(historical.factory)
        assert [state for _, state, _ in states] == ["reserved", "reserved"]
        assert await _ledger_counts(historical.factory) == {}
    finally:
        cleanup = _Cleanup(sys.exception())
        release_scan.set()
        release_producer.set()
        await cleanup.join(scan_task, allowed=(PermissionError,))
        await cleanup.join(producer_task)
        await cleanup.close_native(native)
        await cleanup.join(scan_task, allowed=(PermissionError,))
        await cleanup.join(producer_task)
        cleanup.finish()


@pytest.mark.asyncio
async def test_reopen_during_page_commit_keeps_fresh_native_writer_waiting(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loop = asyncio.get_running_loop()
    page_commit_entered = asyncio.Event()
    release_page_commit = threading.Event()
    fresh_enter_requested = asyncio.Event()
    reserve_committed = asyncio.Event()
    release_producer = asyncio.Event()
    original_commit = UnitOfWork.commit
    original_enter = AsyncUnitOfWork.__aenter__
    gated = False
    historical: Any | None = None
    native: NativeCase | None = None
    trace: _SqlTrace | None = None
    fresh_task: asyncio.Task[UUID] | None = None
    budget_task: asyncio.Task[PrivacyPostResponseEffectReceipt] | None = None

    def gated_commit(uow: UnitOfWork) -> None:
        nonlocal gated
        if trace is not None and trace.kinds.get(uow) == "page" and not gated:
            gated = True
            loop.call_soon_threadsafe(page_commit_entered.set)
            if not release_page_commit.wait(5.0):
                raise TimeoutError("page commit gate was not released")
        original_commit(uow)

    async def observed_enter(uow: AsyncUnitOfWork) -> AsyncUnitOfWork:
        if asyncio.current_task() is fresh_task:
            fresh_enter_requested.set()
        return await original_enter(uow)

    try:
        historical = await production_provider_gateway_case()
        native = _native(historical, provider_route_request)
        trace = _SqlTrace.install(monkeypatch)
        monkeypatch.setattr(UnitOfWork, "commit", gated_commit)
        monkeypatch.setattr(AsyncUnitOfWork, "__aenter__", observed_enter)
        budget_task = asyncio.create_task(_reconcile(native), name="page-commit-budget")
        await _wait(page_commit_entered)
        native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
        template = replace(
            _reasoning_template(), month_key=singapore_month_key(historical.clock.now())
        )
        fresh_task = asyncio.create_task(
            _tracked_reserve(
                native,
                _reservation_request(template),
                reserve_committed,
                release_producer,
            ),
            name="waiting-fresh-native-writer",
        )
        await _wait(fresh_enter_requested)
        assert not fresh_task.done()
        assert trace.count("reserve") == 0

        release_page_commit.set()
        with pytest.raises(PermissionError, match="operation_closed_observation_stale"):
            await budget_task
        await _wait(reserve_committed)
        assert trace.count("page") == 1 and trace.count("reserve") == 1
        states = await _states(historical.factory)
        assert sorted(state for _, state, _ in states) == ["released", "reserved"]
        assert await _ledger_counts(historical.factory) == {}
        assert historical.factory._active_owner is None
    finally:
        cleanup = _Cleanup(sys.exception())
        release_page_commit.set()
        release_producer.set()
        await cleanup.join(budget_task, allowed=(PermissionError,))
        await cleanup.join(fresh_task)
        await cleanup.close_native(native)
        await cleanup.join(budget_task, allowed=(PermissionError,))
        await cleanup.join(fresh_task)
        try:
            if historical is not None and historical.factory._active_owner is not None:
                raise AssertionError("fresh writer retained factory ownership")
        except BaseException as error:
            cleanup.retain(error)
        cleanup.finish()


@pytest.mark.asyncio
async def test_reopen_reclose_between_pages_denies_second_page_and_final_absence(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page_one_committed = asyncio.Event()
    continue_after_transition = asyncio.Event()
    native: NativeCase | None = None
    trace: _SqlTrace | None = None
    original: Any | None = None
    page_calls = 0
    task: asyncio.Task[PrivacyPostResponseEffectReceipt] | None = None

    async def pause_after_page(*, quiescence: Any, operation: Any) -> Any:
        nonlocal page_calls
        assert original is not None
        result = await original(quiescence=quiescence, operation=operation)
        if operation.__name__ == "page_locked":
            page_calls += 1
            if page_calls == 1:
                page_one_committed.set()
                await continue_after_transition.wait()
        return result

    try:
        first = await production_provider_gateway_case()
        await production_provider_gateway_case()
        native = _native(first, provider_route_request)
        native.reconciler._batch_size = 1
        trace = _SqlTrace.install(monkeypatch)
        original = native.reconciler._checked_all_open_transaction
        native.reconciler._checked_all_open_transaction = pause_after_page
        task = asyncio.create_task(_reconcile(native), name="between-pages-budget")
        await _wait(page_one_committed)
        assert trace.count("snapshot") == 1
        assert trace.count("page") == 1
        assert trace.count("final") == 0
        states = await _states(first.factory)
        assert sorted(state for _, state, _ in states) == ["released", "reserved"]

        old = native.authority.state_snapshot()
        native.authority.reopen_after_verified_owner(old)
        native.authority.close_and_capture()
        continue_after_transition.set()
        with pytest.raises(PermissionError, match="operation_closed_observation_stale"):
            await task

        assert trace.count("snapshot") == 1
        assert trace.count("page") == 1
        assert trace.count("final") == 0
        assert await _ledger_counts(first.factory) == {}
    finally:
        cleanup = _Cleanup(sys.exception())
        continue_after_transition.set()
        await cleanup.join(task, allowed=(PermissionError,))
        await cleanup.close_native(native)
        await cleanup.join(task, allowed=(PermissionError,))
        cleanup.finish()


@pytest.mark.asyncio
async def test_cancelled_attempt_reserve_commit_remains_owned_until_global_drain_finishes(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loop = asyncio.get_running_loop()
    reserve_commit_entered = asyncio.Event()
    proof_wait_entered = asyncio.Event()
    proof_completed = asyncio.Event()
    scan_enter_attempted = asyncio.Event()
    release_commit = threading.Event()
    original_commit = UnitOfWork.commit
    original_enter = AsyncUnitOfWork.__aenter__
    original_budget_proof = PrivacyReconciliationBoundary.budget_proof
    held = False
    lifecycle: list[str] = []
    historical: Any | None = None
    native: NativeCase | None = None
    trace: _SqlTrace | None = None
    cancellation_owners: list[asyncio.Task[Any]] = []
    original_spawn: Any | None = None

    def retain_cancel_owner(
        turn_id: UUID,
        kind: Literal["finish", "cancel"],
        factory: Callable[[], Coroutine[Any, Any, Any]],
        *,
        name: str,
    ) -> asyncio.Task[Any]:
        assert original_spawn is not None
        owner = original_spawn(turn_id, kind, factory, name=name)
        if kind == "cancel":
            cancellation_owners.append(owner)
        return owner

    def gated_commit(uow: UnitOfWork) -> None:
        nonlocal held
        if trace is not None and trace.kinds.get(uow) == "reserve" and not held:
            held = True
            loop.call_soon_threadsafe(reserve_commit_entered.set)
            if not release_commit.wait(5.0):
                raise TimeoutError("reserve commit gate was not released")
        original_commit(uow)

    async def observed_budget_proof(
        boundary: PrivacyReconciliationBoundary,
        scope: Any,
    ) -> Any:
        if boundary is native.boundary:
            proof_wait_entered.set()
        proof = await original_budget_proof(boundary, scope)
        if boundary is native.boundary:
            lifecycle.append("proof_completed")
            proof_completed.set()
        return proof

    async def observed_enter(uow: AsyncUnitOfWork) -> AsyncUnitOfWork:
        if asyncio.current_task() is budget:
            lifecycle.append("scan_enter_attempted")
            scan_enter_attempted.set()
        return await original_enter(uow)

    attempt: asyncio.Task[str] | None = None
    budget: asyncio.Task[PrivacyPostResponseEffectReceipt] | None = None
    session_cleanup: asyncio.Task[None] | None = None

    async def unreachable(_route: Any, _consumption: Any) -> str:
        raise AssertionError("cancelled reserve reached provider transport")

    try:
        historical = await production_provider_gateway_case()
        native = _native(historical, provider_route_request)
        trace = _SqlTrace.install(monkeypatch)
        original_spawn = native.sessions._spawn_operation
        monkeypatch.setattr(native.sessions, "_spawn_operation", retain_cancel_owner)
        monkeypatch.setattr(UnitOfWork, "commit", gated_commit)
        monkeypatch.setattr(
            PrivacyReconciliationBoundary,
            "budget_proof",
            observed_budget_proof,
        )
        monkeypatch.setattr(AsyncUnitOfWork, "__aenter__", observed_enter)
        template = replace(
            _reasoning_template(), month_key=singapore_month_key(historical.clock.now())
        )
        runner = AttemptRunner(
            RecordingRouteAuthorizer(historical.clock),
            native.core.budget_guard,
            native.coordinator,
            historical.clock,
            operations=native.tracker,
        )
        native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
        await native.sessions.open(template.household_id, template.turn_id)
        attempt = asyncio.create_task(
            runner.run(template, RetryPolicy(1, 0), unreachable),
            name="cancelled-native-attempt",
        )
        await _wait(reserve_commit_entered)
        native.authority.close_and_capture()
        assert attempt.cancel()
        budget = asyncio.create_task(_reconcile(native), name="late-reserve-global-budget")
        await _wait(proof_wait_entered)
        assert not attempt.done() and not budget.done()
        assert any(entry.task is attempt for entry in native.tracker._entries.values())
        assert not proof_completed.is_set()
        assert not scan_enter_attempted.is_set()
        assert trace.count("snapshot") == trace.count("page") == trace.count("final") == 0

        release_commit.set()
        with pytest.raises(asyncio.CancelledError):
            await attempt
        await _wait(proof_completed)
        await _wait(scan_enter_attempted)
        assert lifecycle == ["proof_completed", "scan_enter_attempted"]
        receipt = await budget
        assert receipt.effect_name == "budget"
        assert trace.count("snapshot") == 1 and trace.count("final") == 1
        assert all(
            state not in {"reserved", "sent"} for _, state, _ in await _states(historical.factory)
        )
        assert all(count == 1 for count in (await _ledger_counts(historical.factory)).values())
    finally:
        cleanup = _Cleanup(sys.exception())
        release_commit.set()
        if attempt is not None and not attempt.done():
            attempt.cancel()
        await cleanup.join(attempt, allowed=(asyncio.CancelledError,))
        await cleanup.join(budget)
        try:
            active = None if native is None else native.sessions.active
            if active is not None:
                session_cleanup = asyncio.create_task(
                    native.sessions.cancel(active.turn_id, "test_cleanup"),
                    name="late-reserve-session-cleanup",
                )
        except BaseException as error:
            cleanup.retain(error)
        await cleanup.join(session_cleanup)
        await cleanup.join(*cancellation_owners)
        await cleanup.close_native(native)
        await cleanup.join(attempt, allowed=(asyncio.CancelledError,))
        await cleanup.join(budget, session_cleanup, *cancellation_owners)
        cleanup.finish()


class _Components:
    async def reconcile(self, request: PrivacyComponentAckRequest) -> PrivacyComponentAckReceipt:
        safety = None
        if request.component_code == "reachy":
            safety = SafetyReceipt(
                turn_id=request.turn_id,
                playback_stopped=True,
                motion_stopped=True,
                buffers_cleared=True,
            )
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=UUID(int=60_000 + ACK_NAMES.index(request.component_code)),
            reachy_safety_receipt=safety,
        )


def _audit_effect(
    target: PrivacyRecoveryReceipt,
    idempotency_key: str,
) -> PrivacyPostResponseEffectReceipt:
    return PrivacyPostResponseEffectReceipt(
        job_id=target.receipt_id,
        effect_name="audit",
        authority_generation=target.authority_generation,
        idempotency_key=idempotency_key,
        downstream_receipt_id=uuid5(target.receipt_id, idempotency_key),
    )


class _Audit:
    async def append_global_privacy_recovery_once(
        self,
        receipt: PrivacyRecoveryReceipt,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        return _audit_effect(receipt, idempotency_key)


class _CapturingBudget:
    def __init__(self, delegate: PrivacyBudgetReconciliationAdapter) -> None:
        self.delegate = delegate
        self.scopes: list[Any] = []

    async def reconcile_all_open_once(
        self,
        *,
        authority_generation: int,
        idempotency_key: str,
        scope: Any,
    ) -> PrivacyPostResponseEffectReceipt:
        self.scopes.append(scope)
        return await self.delegate.reconcile_all_open_once(
            authority_generation=authority_generation,
            idempotency_key=idempotency_key,
            scope=scope,
        )


@pytest.mark.asyncio
async def test_cancelled_global_worker_retains_page_commit_owner_and_old_scope(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loop = asyncio.get_running_loop()
    commit_entered = asyncio.Event()
    release_commit = threading.Event()
    original_commit = UnitOfWork.commit
    held = False
    historical: Any | None = None
    native: NativeCase | None = None
    trace: _SqlTrace | None = None
    worker: PrivacyPostResponseWorker | None = None

    def gated_commit(uow: UnitOfWork) -> None:
        nonlocal held
        if trace is not None and trace.kinds.get(uow) == "page" and not held:
            held = True
            loop.call_soon_threadsafe(commit_entered.set)
            if not release_commit.wait(5.0):
                raise TimeoutError("worker page commit gate was not released")
        original_commit(uow)

    budget: _CapturingBudget | None = None
    global_task: asyncio.Task[PrivacyRecoveryReceipt] | None = None
    budget_task: asyncio.Task[Any] | None = None
    owned_snapshot: tuple[asyncio.Task[Any], ...] = ()
    try:
        historical = await production_provider_gateway_case()
        native = _native(historical, provider_route_request)
        trace = _SqlTrace.install(monkeypatch)
        monkeypatch.setattr(UnitOfWork, "commit", gated_commit)
        budget = _CapturingBudget(_adapter(native))
        worker = PrivacyPostResponseWorker(
            repository=PrivacyPostResponseJobRepository(historical.factory),
            components=_Components(),
            transport=PrivacyTransportReconciliationAdapter(native.boundary),
            budget=budget,
            audit=_Audit(),
            receipt_factory=PrivacyRecoveryReceiptFactory(),
            clock=historical.clock,
            reconciliation_boundary=native.boundary,
            authority=native.authority,
        )
        global_task = asyncio.create_task(
            worker.global_reconcile_once(native.authority, "periodic_recovery"),
            name="cancelled-global-worker",
        )
        await _wait(commit_entered)
        budget_task = next(
            task for task in worker._owned_tasks if task.get_name() == "privacy-effect:budget"
        )
        owned_snapshot = tuple(worker._owned_tasks)
        assert len(budget.scopes) == 1
        old_scope = budget.scopes[0]
        old_observation = old_scope.observation

        global_task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await global_task
        assert budget_task in worker._owned_tasks
        assert asyncio.Future.done(budget_task) is False
        assert budget.scopes == [old_scope]
        assert old_scope.observation == old_observation
        assert len(worker._global_attempts) == 1
        assert worker.global_sweep_count == worker.startup_global_sweep_count == 0

        native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
        native.authority.close_and_capture()
        assert old_scope.observation == old_observation
        release_commit.set()
        with pytest.raises(asyncio.CancelledError):
            await budget_task
        assert budget_task.done()
        assert worker.global_sweep_count == worker.startup_global_sweep_count == 0
        assert len(worker._global_attempts) == 1
        assert [state for _, state, _ in await _states(historical.factory)] == ["released"]
    finally:
        cleanup = _Cleanup(sys.exception())
        release_commit.set()
        if global_task is not None and not global_task.done():
            global_task.cancel()
        current_owned = () if worker is None else tuple(worker._owned_tasks)
        other_owned = tuple(
            task for task in (*owned_snapshot, *current_owned) if task is not budget_task
        )
        await cleanup.join(global_task, allowed=(asyncio.CancelledError,))
        await cleanup.join(
            budget_task,
            allowed=(asyncio.CancelledError, PermissionError),
        )
        await cleanup.join(*other_owned)
        await cleanup.close_native(native)
        await cleanup.join(global_task, allowed=(asyncio.CancelledError,))
        await cleanup.join(
            budget_task,
            allowed=(asyncio.CancelledError, PermissionError),
        )
        await cleanup.join(*other_owned)
        try:
            if worker is not None and any(
                not asyncio.Future.done(task) for task in worker._owned_tasks
            ):
                raise AssertionError("worker retained a live effect task")
        except BaseException as error:
            cleanup.retain(error)
        cleanup.finish()


@pytest.mark.asyncio
async def test_concurrent_global_expiry_and_turn_identity_terminalize_once(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    native: NativeCase | None = None
    all_open_task: asyncio.Task[Any] | None = None
    expiry_task: asyncio.Task[Any] | None = None
    identity_task: asyncio.Task[Any] | None = None
    try:
        provider = await production_provider_gateway_case()
        await provider.mark_network_invocation_starting()
        await provider.expire()
        native = _native(provider, provider_route_request)
        trace = _SqlTrace.install(monkeypatch)
        target = _recovery(native)
        scope = native.boundary.issue_scope(
            target=target,
            observation=native.authority.state_snapshot(),
            deadline=asyncio.get_running_loop().time() + 15.0,
        )
        proof = await native.boundary.budget_proof(scope)
        all_open_task = asyncio.create_task(
            native.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=scope.deadline,
            ),
            name="concurrent-global-terminalizer",
        )
        expiry_task = asyncio.create_task(
            native.reconciler.reconcile_batch(),
            name="concurrent-expiry-terminalizer",
        )
        identity_task = asyncio.create_task(
            native.core.budget_guard.reconcile_turn(
                BudgetReconciliationRequest(
                    turn_id=provider.route.turn_id,
                    proofs=(),
                )
            ),
            name="concurrent-identity-terminalizer",
        )
        completion, expiry_changed, identity_settlements = await asyncio.gather(
            all_open_task,
            expiry_task,
            identity_task,
        )
        assert completion.remaining_open == 0
        assert trace.count("final") == 1
        assert completion.selected + expiry_changed + len(identity_settlements) == 1
        assert await _ledger_counts(provider.factory) == {
            str(provider.route.budget_reservation_id): 1
        }
        assert all(
            state not in {"reserved", "sent"} for _, state, _ in await _states(provider.factory)
        )
    finally:
        cleanup = _Cleanup(sys.exception())
        await cleanup.join(all_open_task, expiry_task, identity_task)
        await cleanup.close_native(native)
        await cleanup.join(all_open_task, expiry_task, identity_task)
        cleanup.finish()
