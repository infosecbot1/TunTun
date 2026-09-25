from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4, uuid5

import pytest
from sqlalchemy import event
from tuntun_contracts.base import canonical_bytes, parse_contract_json
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.services.budget.guard import BudgetTurnBindingV1
from tuntun_core.services.budget.privacy_reconciliation import (
    PrivacyBudgetReconciliationAdapter,
)
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobRow,
    privacy_effect_idempotency_key,
    privacy_global_effect_idempotency_key,
)
from tuntun_core.services.providers.defaults import load_provider_defaults
from tuntun_core.services.providers.gateway import ProviderUsageUnknownError
from tuntun_core.workers.privacy_post_response_worker import PrivacyRecoveryReceipt

from tests.integration.privacy.global_reconciliation_support import (
    NativeCase,
    make_native_case,
)

pytest_plugins = (
    "tests.fixtures.provider_routes",
    "tests.fixtures.budget",
    "tests.fixtures.provider_egress",
)


class _Reachy:
    async def stop_all(self, turn_id: object) -> object:
        del turn_id
        return object()


def _job(*, generation: int, turn_id: UUID | None = None) -> PrivacyPostResponseJobRow:
    now = datetime(2026, 9, 21, tzinfo=UTC)
    return PrivacyPostResponseJobRow(
        job_id=uuid4(),
        activation_receipt_id=uuid4(),
        authority_generation=generation,
        activation=PrivacyActivation(source="watchdog", turn_id=turn_id),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=("reachy",),
        state="processing",
        lease_owner=uuid4(),
        lease_fence=1,
        lease_heartbeat_at=now,
        leased_until=now + timedelta(seconds=30),
        attempt_count=1,
        transport_reconciled=False,
        transport_receipt_id=None,
        budget_reconciled=False,
        budget_receipt_id=None,
        audit_appended=False,
        audit_receipt_id=None,
        recovery_state="queued_job",
        created_at=now,
        completed_at=None,
        last_error=None,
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


async def _proof(native: NativeCase, target: object) -> Any:
    scope = native.boundary.issue_scope(
        target=target,
        observation=native.authority.state_snapshot(),
        deadline=asyncio.get_running_loop().time() + 5.0,
    )
    return await native.boundary.budget_proof(scope)


async def _ledger_counts(factory: Any) -> dict[str, int]:
    async with factory() as uow:

        def read(db: Any) -> dict[str, int]:
            rows = db.exec_driver_sql(
                "SELECT reservation_id,COUNT(*) FROM cost_ledger GROUP BY reservation_id"
            ).fetchall()
            return {str(row[0]): int(row[1]) for row in rows}

        result = await uow.run_sync(read)
        await uow.rollback()
    return result


async def _mapping_values(factory: Any) -> dict[str, object]:
    async with factory() as uow:

        def read(db: Any) -> dict[str, object]:
            rows = db.exec_driver_sql(
                "SELECT key,value_json FROM runtime_settings "
                "WHERE key LIKE 'budget.turn.%' ORDER BY key"
            ).fetchall()
            return {str(row[0]): row[1] for row in rows}

        result = await uow.run_sync(read)
        await uow.rollback()
    return result


async def _open_count(factory: Any) -> int:
    async with factory() as uow:
        result = await uow.run_sync(
            lambda db: db.exec_driver_sql(
                "SELECT COUNT(*) FROM budget_reservations WHERE state IN ('reserved','sent')"
            ).scalar_one()
        )
        await uow.rollback()
    return int(result)


async def _wait_for_transaction_lock_waiter(factory: Any) -> None:
    async with asyncio.timeout(1.0):
        while True:
            waiters = factory._transaction_lock._waiters or ()
            if any(not asyncio.Future.done(waiter) for waiter in waiters):
                return
            await asyncio.sleep(0)


@pytest.mark.asyncio
async def test_all_open_reconciles_three_unexpired_pages_and_repeats_empty(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    unclaimed = await production_provider_gateway_case()
    claimed = await production_provider_gateway_case()
    ambiguous = await production_provider_gateway_case()
    await claimed.begin_claim()
    await ambiguous.mark_network_invocation_starting()
    native = _native(unclaimed, provider_route_request)
    native.reconciler._batch_size = 1
    mappings_before = await _mapping_values(unclaimed.factory)
    try:
        proof = await _proof(
            native,
            _job(generation=native.authority.current_generation, turn_id=None),
        )
        result = await native.reconciler.reconcile_all_open(
            quiescence=proof,
            deadline=proof.scope.deadline,
        )

        assert result.quiescence is proof
        assert (
            result.selected,
            result.released,
            result.settled,
            result.remaining_open,
        ) == (3, 2, 1, 0)
        second = await native.reconciler.reconcile_all_open(
            quiescence=proof,
            deadline=proof.scope.deadline,
        )
        assert (second.selected, second.released, second.settled, second.remaining_open) == (
            0,
            0,
            0,
            0,
        )
        assert await _ledger_counts(unclaimed.factory) == {
            str(ambiguous.route.budget_reservation_id): 1
        }
        assert await _mapping_values(unclaimed.factory) == mappings_before
        assert (await unclaimed.proof_rows())[0][:2] == ("released", "finished")
        assert (await claimed.proof_rows())[0][:2] == ("released", "finished")
        assert (await ambiguous.proof_rows())[0][:2] == ("settled", "finished")
    finally:
        await native.aclose()


@pytest.mark.asyncio
async def test_all_open_settles_authenticated_success_from_real_gateway_evidence(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    provider = await production_provider_gateway_case(
        usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=0),
        reported_usage=LlmUsageUnits(category="llm", input_tokens=2, output_tokens=0),
    )
    assert (await provider.invoke()).value == "ok"
    native = _native(provider, provider_route_request)
    try:
        proof = await _proof(native, _job(generation=native.authority.current_generation))
        result = await native.reconciler.reconcile_all_open(
            quiescence=proof,
            deadline=proof.scope.deadline,
        )

        assert (result.selected, result.released, result.settled) == (1, 0, 1)
        ledger = await provider.ledger_row()
        assert ledger.charged_micros_sgd > provider.exact_snapshot_price
        assert ledger.conservative_estimate_used == 0
        assert ledger.estimate_overrun == 1
        assert await provider.ledger_count() == 1
    finally:
        await native.aclose()


@pytest.mark.asyncio
async def test_all_open_quarantines_unknown_overage_after_rollback(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    provider = await production_provider_gateway_case(valid_usage=False)
    with pytest.raises(ProviderUsageUnknownError, match="unknown_overage"):
        await provider.invoke()
    native = _native(provider, provider_route_request)
    before = await provider.proof_rows()
    try:
        proof = await _proof(native, _job(generation=native.authority.current_generation))
        with pytest.raises(RuntimeError, match="unknown_overage"):
            await native.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=proof.scope.deadline,
            )

        assert await provider.proof_rows() == before
        assert await provider.ledger_count() == 0
        assert await provider.budget_marker_counts() == (1, 1)
    finally:
        await native.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    ("missing", "non_text", "malformed", "oversized", "noncanonical", "mismatch"),
)
async def test_all_open_mapping_corruption_rolls_back_then_freezes_actual_month(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    fault: str,
) -> None:
    provider = await production_provider_gateway_case()
    key = f"budget.turn.{provider.route.budget_reservation_id}"
    async with provider.factory() as uow:

        def tamper(db: Any) -> None:
            original = db.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (key,),
            ).scalar_one()
            if fault == "missing":
                db.exec_driver_sql("DELETE FROM runtime_settings WHERE key=?", (key,))
                return
            if fault == "non_text":
                replacement: object = b"{}"
            elif fault == "malformed":
                replacement = "{}"
            elif fault == "oversized":
                replacement = json.dumps("x" * 1_025)
            elif fault == "noncanonical":
                replacement = f"{original} "
            else:
                binding = parse_contract_json(
                    BudgetTurnBindingV1,
                    original.encode("utf-8"),
                    max_bytes=1_024,
                    require_canonical=True,
                )
                replacement = canonical_bytes(
                    binding.model_copy(update={"request_id": uuid4()})
                ).decode("utf-8")
            db.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                (replacement, key),
            )

        await uow.run_sync(tamper)
        await uow.commit()

    native = _native(provider, provider_route_request)
    before = await provider.proof_rows()
    try:
        proof = await _proof(native, _job(generation=native.authority.current_generation))
        with pytest.raises(RuntimeError, match="reservation_turn_binding_corrupt"):
            await native.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=proof.scope.deadline,
            )

        assert await provider.proof_rows() == before
        assert await provider.budget_marker_counts() == (1, 1)
    finally:
        await native.aclose()


@pytest.mark.asyncio
async def test_selected_request_corruption_freezes_actual_month(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    malformed_request = await production_provider_gateway_case()
    async with malformed_request.factory() as uow:

        def corrupt_request(db: Any) -> None:
            db.exec_driver_sql(
                "UPDATE budget_reservations SET request_id='not-a-uuid' WHERE id=?",
                (str(malformed_request.route.budget_reservation_id),),
            )

        await uow.run_sync(corrupt_request)
        await uow.commit()
    native = _native(malformed_request, provider_route_request)
    try:
        proof = await _proof(native, _job(generation=native.authority.current_generation))
        with pytest.raises(RuntimeError, match="reservation_turn_binding_corrupt"):
            await native.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=proof.scope.deadline,
            )
        assert await malformed_request.budget_marker_counts() == (1, 1)
    finally:
        await native.aclose()


@pytest.mark.asyncio
async def test_unrepresentable_selected_attempt_rolls_back_without_surrogate_freeze(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    unrepresentable = await production_provider_gateway_case()
    async with unrepresentable.factory() as uow:

        def corrupt_attempt(db: Any) -> None:
            db.exec_driver_sql(
                "UPDATE budget_reservations SET attempt_id=UPPER(attempt_id) WHERE id=?",
                (str(unrepresentable.route.budget_reservation_id),),
            )

        await uow.run_sync(corrupt_attempt)
        await uow.commit()
    native = _native(unrepresentable, provider_route_request)
    try:
        proof = await _proof(native, _job(generation=native.authority.current_generation))
        with pytest.raises(PermissionError, match="budget_reservation_identity_corrupt"):
            await native.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=proof.scope.deadline,
            )
        assert await unrepresentable.budget_marker_counts() == (0, 0)
        assert await _open_count(unrepresentable.factory) == 1
    finally:
        await native.aclose()


@pytest.mark.asyncio
async def test_final_absence_check_rejects_row_inserted_above_snapshot(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    provider = await production_provider_gateway_case()
    native = _native(provider, provider_route_request)
    original = native.reconciler._checked_all_open_transaction
    calls = 0

    async def inject_after_page(*, quiescence: Any, operation: Any) -> Any:
        nonlocal calls
        result = await original(quiescence=quiescence, operation=operation)
        calls += 1
        if calls == 2:
            await production_provider_gateway_case()
        return result

    native.reconciler._checked_all_open_transaction = inject_after_page
    try:
        proof = await _proof(native, _job(generation=native.authority.current_generation))
        with pytest.raises(RuntimeError, match="privacy_budget_open_reservations_remain"):
            await native.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=proof.scope.deadline,
            )
        assert await _open_count(provider.factory) == 1
    finally:
        await native.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("reopen_point", ("before_page", "after_dispatch"))
async def test_native_reopen_inside_checked_page_denies_completion_and_rolls_back(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
    reopen_point: str,
) -> None:
    provider = await production_provider_gateway_case()
    native = _native(provider, provider_route_request)
    before = await provider.proof_rows()
    if reopen_point == "before_page":
        original_transaction = native.reconciler._checked_all_open_transaction
        calls = 0

        async def reopen_before_page(*, quiescence: Any, operation: Any) -> Any:
            nonlocal calls
            calls += 1
            if calls == 2:
                native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
            return await original_transaction(quiescence=quiescence, operation=operation)

        native.reconciler._checked_all_open_transaction = reopen_before_page
    else:
        original_dispatch = native.reconciler._reconcile_rows_locked

        def reopen_after_dispatch(db: Any, rows: Any, now: datetime) -> tuple[int, int]:
            result = original_dispatch(db, rows, now)
            native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
            return result

        native.reconciler._reconcile_rows_locked = reopen_after_dispatch
    try:
        proof = await _proof(native, _job(generation=native.authority.current_generation))
        with pytest.raises(PermissionError, match="operation_closed_observation_stale"):
            await native.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=proof.scope.deadline,
            )
        assert await provider.proof_rows() == before
        assert await provider.ledger_count() == 0
    finally:
        await native.aclose()


@pytest.mark.asyncio
async def test_full_proof_drift_during_actual_uow_entry_prevents_reservation_select(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    provider = await production_provider_gateway_case()
    native = _native(provider, provider_route_request)
    proof = await _proof(native, _job(generation=native.authority.current_generation))
    observed = native.authority.state_snapshot()
    reservation_selects: list[str] = []

    def record_reservation_select(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if "FROM budget_reservations" in statement:
            reservation_selects.append(statement)

    event.listen(provider.factory._engine, "before_cursor_execute", record_reservation_select)
    blocker = provider.factory()
    await blocker.__aenter__()
    blocker_exited = False
    task = asyncio.create_task(
        native.reconciler.reconcile_all_open(
            quiescence=proof,
            deadline=proof.scope.deadline,
        )
    )
    original_guard = native.reconciler._guard
    try:
        await _wait_for_transaction_lock_waiter(provider.factory)
        native.reconciler._guard = object()
        await blocker.rollback()
        await blocker.__aexit__(None, None, None)
        blocker_exited = True

        with pytest.raises(RuntimeError, match="privacy_reconciliation_composition_invalid"):
            await task

        assert native.authority.state_snapshot() == observed
        assert reservation_selects == []
        assert await provider.budget_marker_counts() == (0, 0)
        assert await _open_count(provider.factory) == 1
    finally:
        native.reconciler._guard = original_guard
        if not blocker_exited:
            await blocker.__aexit__(None, None, None)
        event.remove(provider.factory._engine, "before_cursor_execute", record_reservation_select)
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await native.aclose()


@pytest.mark.asyncio
async def test_concurrent_expiry_and_all_open_terminalize_once(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    provider = await production_provider_gateway_case()
    await provider.mark_network_invocation_starting()
    await provider.expire()
    native = _native(provider, provider_route_request)
    try:
        proof = await _proof(native, _job(generation=native.authority.current_generation))
        completion, expiry_changed = await asyncio.gather(
            native.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=proof.scope.deadline,
            ),
            provider.reconcile_expired(),
        )
        assert completion.remaining_open == 0
        assert completion.selected + expiry_changed == 1
        assert await provider.ledger_count() == 1
        assert (await provider.proof_rows())[0][0] == "settled"
    finally:
        await native.aclose()


@pytest.mark.asyncio
async def test_adapter_uses_current_closure_for_old_null_turn_job_and_stable_identity(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    provider = await production_provider_gateway_case()
    native = _native(provider, provider_route_request)
    old_generation = native.authority.current_generation
    native.authority.reopen_after_verified_owner(native.authority.state_snapshot())
    native.authority.close_and_capture()
    job = _job(generation=old_generation, turn_id=None)
    adapter = PrivacyBudgetReconciliationAdapter(
        native.core.budget_guard,
        reconciliation_boundary=native.boundary,
        reconciler=native.reconciler,
    )
    key = privacy_effect_idempotency_key(job.job_id, "budget")
    try:
        proof = await _proof(native, job)
        malformed_job = replace(job, authority_generation=True)
        malformed_job_proof = await _proof(native, malformed_job)
        with pytest.raises(RuntimeError, match="privacy_budget_reconciliation_scope_mismatch"):
            await adapter.reconcile_open_once(
                malformed_job,
                idempotency_key=privacy_effect_idempotency_key(
                    malformed_job.job_id,
                    "budget",
                ),
                scope=malformed_job_proof.scope,
            )
        with pytest.raises(RuntimeError, match="privacy_budget_reconciliation_scope_mismatch"):
            await adapter.reconcile_open_once(
                job,
                idempotency_key="wrong-key",
                scope=proof.scope,
            )
        assert await _open_count(provider.factory) == 1

        malformed_recovery = PrivacyRecoveryReceipt(
            receipt_id=uuid4(),
            idempotency_key=f"privacy-global:{uuid4()}",
            source="periodic_recovery",
            authority_generation=True,
            local_authority_closed=True,
            created_at=datetime(2026, 9, 21, tzinfo=UTC),
        )
        malformed_recovery_proof = await _proof(native, malformed_recovery)
        with pytest.raises(RuntimeError, match="privacy_budget_reconciliation_scope_mismatch"):
            await adapter.reconcile_all_open_once(
                authority_generation=True,
                idempotency_key=privacy_global_effect_idempotency_key(
                    malformed_recovery.idempotency_key,
                    "budget",
                ),
                scope=malformed_recovery_proof.scope,
            )
        assert await _open_count(provider.factory) == 1

        first = await adapter.reconcile_open_once(
            job,
            idempotency_key=key,
            scope=proof.scope,
        )
        retry_proof = await _proof(native, job)
        second = await adapter.reconcile_open_once(
            job,
            idempotency_key=key,
            scope=retry_proof.scope,
        )

        assert (
            first
            == second
            == PrivacyPostResponseEffectReceipt.for_job(
                job.job_id,
                "budget",
                authority_generation=old_generation,
                downstream_receipt_id=uuid5(job.job_id, key),
            )
        )
        assert (await provider.proof_rows())[0][0] == "released"

        observation = native.authority.state_snapshot()
        recovery = PrivacyRecoveryReceipt(
            receipt_id=uuid4(),
            idempotency_key=f"privacy-global:{uuid4()}",
            source="periodic_recovery",
            authority_generation=observation.generation,
            local_authority_closed=True,
            created_at=datetime(2026, 9, 21, tzinfo=UTC),
        )
        global_key = privacy_global_effect_idempotency_key(
            recovery.idempotency_key,
            "budget",
        )
        global_proof = await _proof(native, recovery)
        global_result = await adapter.reconcile_all_open_once(
            authority_generation=recovery.authority_generation,
            idempotency_key=global_key,
            scope=global_proof.scope,
        )
        assert global_result == PrivacyPostResponseEffectReceipt(
            job_id=recovery.receipt_id,
            effect_name="budget",
            authority_generation=recovery.authority_generation,
            idempotency_key=global_key,
            downstream_receipt_id=uuid5(recovery.receipt_id, global_key),
        )
    finally:
        await native.aclose()


@pytest.mark.asyncio
async def test_proof_deadline_batch_and_composition_mismatches_fail_before_completion(
    production_provider_gateway_case: Any,
    provider_route_request: Any,
) -> None:
    provider = await production_provider_gateway_case()
    native = _native(provider, provider_route_request)
    foreign = _native(provider, provider_route_request)
    try:
        job = _job(generation=native.authority.current_generation)
        proof = await _proof(native, job)
        with pytest.raises(ValueError, match="privacy_effect_deadline_invalid"):
            await native.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=proof.scope.deadline - 0.25,
            )
        with pytest.raises(RuntimeError, match="privacy_global_proof_invalid"):
            await foreign.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=proof.scope.deadline,
            )
        native.reconciler._batch_size = True
        with pytest.raises(ValueError, match="budget_reconciliation_batch_size_invalid"):
            await native.reconciler.reconcile_all_open(
                quiescence=proof,
                deadline=proof.scope.deadline,
            )
        with pytest.raises(RuntimeError, match="privacy_budget_global_configuration_invalid"):
            PrivacyBudgetReconciliationAdapter(
                provider.budget_guard,
                reconciliation_boundary=native.boundary,
                reconciler=native.reconciler,
            )
    finally:
        await foreign.aclose()
        await native.aclose()
