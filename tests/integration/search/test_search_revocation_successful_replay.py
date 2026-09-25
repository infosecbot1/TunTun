from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import event
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.budget import (
    BudgetSettlementRequest,
    ProviderUsageReceiptV1,
    WebSearchUsageUnits,
)
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository

from tests.integration.search.test_search_receipts import _settled_route
from tests.integration.search.test_search_revocation_accounting import (
    _started_revocation_case,
)

pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")

SnapshotRows = tuple[tuple[tuple[str, object], ...], ...]
Snapshot = dict[str, SnapshotRows]
SqlTrace = tuple[tuple[str, str], ...]

_READ_VERBS = {"SELECT"}
_TRANSACTION_VERBS = {
    "BEGIN",
    "COMMIT",
    "END",
    "RELEASE",
    "ROLLBACK",
    "SAVEPOINT",
}


def _statement_class(statement: str) -> str:
    tokens = statement.lstrip().split(maxsplit=1)
    if not tokens:
        return "unknown"
    verb = tokens[0].upper()
    if verb in _READ_VERBS:
        return "read"
    if verb in _TRANSACTION_VERBS:
        return "transaction_control"
    return "mutation_or_unknown"


async def _successful_case(
    *,
    factory: Any,
    clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    accounting_basis: str,
) -> Any:
    case = await _started_revocation_case(
        factory=factory,
        clock=clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        transport_phase="network_invocation_starting",
    )
    if accounting_basis == "conservative_full_reservation":
        usage = WebSearchUsageUnits(
            category="web_search",
            input_tokens=2_000,
            output_tokens=1_000,
            web_search_calls=1,
        )
    else:
        assert accounting_basis == "provider_reported_exact"
        usage = WebSearchUsageUnits(
            category="web_search",
            input_tokens=11,
            output_tokens=7,
            web_search_calls=1,
        )
    receipt = budget_evidence.attest_provider_usage(
        call_id=case.claim.provider_call_id,
        route=case.route,
        category="web_search",
        accounting_basis=accounting_basis,
        billable_usage=usage,
        provider_response_identifier=f"response-{accounting_basis}",
    )
    calls = ProviderCallRepository(
        case.factory,
        case.clock,
        RedactionReceiptRepository(case.factory, case.clock),
        evidence=budget_evidence,
    )
    await calls.finish(case.claim.provider_call_id, "succeeded", case.route, receipt)
    settlement = await case.guard.settle(
        BudgetSettlementRequest(
            reservation_id=case.route.budget_reservation_id,
            attempt_id=case.route.attempt_id,
        )
    )
    assert settlement.reservation_id == case.route.budget_reservation_id
    return case


async def _target_snapshot(case: Any) -> Snapshot:
    route_key = f"search.route.authorization.{case.route.route_authorization_id}"

    def read(db: Any) -> Snapshot:
        def rows(statement: str, parameters: tuple[object, ...]) -> SnapshotRows:
            return tuple(
                tuple((str(key), row[key]) for key in row)
                for row in db.exec_driver_sql(statement, parameters).mappings().all()
            )

        return {
            "route": rows(
                "SELECT * FROM runtime_settings WHERE key=?",
                (route_key,),
            ),
            "marker": rows(
                "SELECT * FROM idempotency_receipts "
                "WHERE operation='search.route.consume' AND scope=? "
                "ORDER BY id",
                (str(case.route.route_authorization_id),),
            ),
            "call": rows(
                "SELECT * FROM provider_calls WHERE id=?",
                (str(case.claim.provider_call_id),),
            ),
            "reservation": rows(
                "SELECT * FROM budget_reservations WHERE id=?",
                (str(case.route.budget_reservation_id),),
            ),
            "ledger": rows(
                "SELECT * FROM cost_ledger WHERE reservation_id=? ORDER BY id",
                (str(case.route.budget_reservation_id),),
            ),
        }

    async with case.factory() as uow:
        snapshot = await uow.run_sync(read)
        await uow.rollback()
    return snapshot


async def _quarantine_snapshot(case: Any) -> SnapshotRows:
    def read(db: Any) -> SnapshotRows:
        return tuple(
            tuple((str(key), row[key]) for key in row)
            for row in db.exec_driver_sql(
                "SELECT key,value_json FROM runtime_settings "
                "WHERE key LIKE 'budget.cloud_egress_freeze.%' "
                "OR key LIKE 'budget.owner_alert.%' ORDER BY key"
            )
            .mappings()
            .all()
        )

    async with case.factory() as uow:
        snapshot = await uow.run_sync(read)
        await uow.rollback()
    return snapshot


async def _revoke_with_trace(
    case: Any,
    *,
    expected_reason: str | None = None,
) -> tuple[Any | None, SqlTrace]:
    observed: list[tuple[str, str]] = []

    def observe(
        _connection: Any,
        _cursor: Any,
        statement: str,
        parameters: Any,
        _context: Any,
        _executemany: bool,
    ) -> None:
        observed.append((statement, repr(parameters)))

    engine = case.factory._engine
    event.listen(engine, "before_cursor_execute", observe)
    try:
        if expected_reason is None:
            result = await case.port.reconcile_revoked_subject_once(
                event_id=uuid4(),
                family="provider_routes",
                subject_id=case.route.subject_id,
                through_generation=case.route.subject_authority_generation,
                idempotency_key=uuid4(),
            )
        else:
            with pytest.raises(PermissionError, match=expected_reason):
                await case.port.reconcile_revoked_subject_once(
                    event_id=uuid4(),
                    family="provider_routes",
                    subject_id=case.route.subject_id,
                    through_generation=case.route.subject_authority_generation,
                    idempotency_key=uuid4(),
                )
            result = None
    finally:
        event.remove(engine, "before_cursor_execute", observe)
    assert observed, "revocation replay must execute observed SQL"
    return result, tuple(observed)


def _assert_read_only(trace: SqlTrace) -> None:
    unclassified = tuple(
        statement
        for statement, _parameters in trace
        if _statement_class(statement) not in {"read", "transaction_control"}
    )
    assert unclassified == ()


def _assert_only_outer_owner_quarantine_writes(trace: SqlTrace) -> None:
    writes = tuple(
        (statement, parameters)
        for statement, parameters in trace
        if _statement_class(statement) not in {"read", "transaction_control"}
    )
    assert len(writes) == 2
    assert all(
        statement.lstrip().upper().startswith("INSERT INTO RUNTIME_SETTINGS")
        for statement, _parameters in writes
    )
    parameters = "\n".join(bound for _statement, bound in writes)
    assert "budget.cloud_egress_freeze." in parameters
    assert "budget.owner_alert." in parameters


def _assert_complete_successful_chain(snapshot: Snapshot, accounting_basis: str) -> None:
    assert all(
        len(snapshot[name]) == 1 for name in ("route", "marker", "call", "reservation", "ledger")
    )
    marker = dict(snapshot["marker"][0])
    call = dict(snapshot["call"][0])
    reservation = dict(snapshot["reservation"][0])
    ledger = dict(snapshot["ledger"][0])
    assert (marker["operation"], marker["state"]) == ("search.route.consume", "consumed")
    assert (call["outcome"], call["transport_phase"]) == ("succeeded", "finished")
    assert (reservation["state"], reservation["transport_phase"]) == (
        "settled",
        "finished",
    )
    assert call["provider_usage_json"] == ledger["provider_usage_receipt_json"]
    assert ledger["accounting_basis"] == accounting_basis
    assert ledger["reservation_id"] == reservation["id"]
    assert ledger["charged_micros_sgd"] == reservation["charged_micros_sgd"]
    conservative = accounting_basis == "conservative_full_reservation"
    assert bool(ledger["conservative_estimate_used"]) is conservative
    if conservative:
        assert ledger["charged_micros_sgd"] == reservation["reserved_micros_sgd"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "accounting_basis",
    ("provider_reported_exact", "conservative_full_reservation"),
    ids=("exact-usage", "conservative-full-reservation-receipt"),
)
async def test_successful_terminal_replay_preserves_exact_persisted_chain(
    route_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    accounting_basis: str,
) -> None:
    case = await _successful_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        accounting_basis=accounting_basis,
    )
    terminal = await _target_snapshot(case)
    _assert_complete_successful_chain(terminal, accounting_basis)

    first, first_trace = await _revoke_with_trace(case)
    second, second_trace = await _revoke_with_trace(case)

    assert first is not None and second is not None
    assert first.network_started_reservation_ids == (case.route.budget_reservation_id,)
    assert second.network_started_reservation_ids == (case.route.budget_reservation_id,)
    _assert_read_only(first_trace)
    _assert_read_only(second_trace)
    assert await _target_snapshot(case) == terminal


@pytest.mark.asyncio
async def test_successful_terminal_replay_uses_historical_proof_after_unrelated_commitment(
    route_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    case = await _successful_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        accounting_basis="provider_reported_exact",
    )
    first, first_trace = await _revoke_with_trace(case)
    assert first is not None
    _assert_read_only(first_trace)
    target = await _target_snapshot(case)

    unrelated_route, unrelated_ledger = await _settled_route(
        async_uow_factory=case.factory,
        route_clock=case.clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        budget_guard=case.guard,
    )
    assert unrelated_route.budget_reservation_id != case.route.budget_reservation_id
    assert unrelated_ledger is not None

    replay, replay_trace = await _revoke_with_trace(case)

    assert replay is not None
    assert replay.network_started_reservation_ids == (case.route.budget_reservation_id,)
    _assert_read_only(replay_trace)
    assert await _target_snapshot(case) == target


@pytest.mark.asyncio
async def test_successful_terminal_replay_quarantines_tampered_signed_receipt_without_rewrite(
    route_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    case = await _successful_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        accounting_basis="provider_reported_exact",
    )
    valid, valid_trace = await _revoke_with_trace(case)
    assert valid is not None
    _assert_read_only(valid_trace)
    tampered_receipt_id = uuid4()

    def tamper_receipt(db: Any) -> tuple[int, int]:
        raw = db.exec_driver_sql(
            "SELECT provider_usage_json FROM provider_calls WHERE id=?",
            (str(case.claim.provider_call_id),),
        ).scalar_one()
        receipt = ProviderUsageReceiptV1.model_validate_json(str(raw))
        tampered = canonical_bytes(
            receipt.model_copy(update={"receipt_id": tampered_receipt_id})
        ).decode("utf-8")
        call_count = db.exec_driver_sql(
            "UPDATE provider_calls SET provider_usage_json=? WHERE id=?",
            (tampered, str(case.claim.provider_call_id)),
        ).rowcount
        ledger_count = db.exec_driver_sql(
            "UPDATE cost_ledger SET provider_usage_receipt_json=? WHERE reservation_id=?",
            (tampered, str(case.route.budget_reservation_id)),
        ).rowcount
        return int(call_count), int(ledger_count)

    async with case.factory() as uow:
        assert await uow.run_sync(tamper_receipt) == (1, 1)
        await uow.commit()
    corrupted = await _target_snapshot(case)

    _result, trace = await _revoke_with_trace(
        case,
        expected_reason="budget_usage_receipt_invalid_unknown_overage",
    )

    assert await _target_snapshot(case) == corrupted
    _assert_only_outer_owner_quarantine_writes(trace)
    quarantine = await _quarantine_snapshot(case)
    assert len(quarantine) == 2
    for row in quarantine:
        persisted = dict(row)
        payload = json.loads(str(persisted["value_json"]))
        assert payload["reason_code"] == "budget_usage_receipt_invalid_unknown_overage"
        assert payload["reservation_id"] == str(case.route.budget_reservation_id)


@pytest.mark.asyncio
async def test_successful_terminal_replay_rejects_coherent_route_call_binding_without_rewrite(
    route_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    case = await _successful_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        accounting_basis="provider_reported_exact",
    )
    valid, valid_trace = await _revoke_with_trace(case)
    assert valid is not None
    _assert_read_only(valid_trace)
    contradictory_request_id = uuid4()
    contradictory_route = case.route.model_copy(update={"request_id": contradictory_request_id})
    route_key = f"search.route.authorization.{case.route.route_authorization_id}"
    engine = case.factory._engine
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        try:
            call_count = connection.exec_driver_sql(
                "UPDATE provider_calls SET request_id=? WHERE id=?",
                (str(contradictory_request_id), str(case.claim.provider_call_id)),
            ).rowcount
            route_count = connection.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=?,version=version+1 WHERE key=?",
                (canonical_bytes(contradictory_route).decode("utf-8"), route_key),
            ).rowcount
            assert (call_count, route_count) == (1, 1)
            connection.commit()
        finally:
            if connection.in_transaction():
                connection.rollback()
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            if connection.in_transaction():
                connection.rollback()
    corrupted = await _target_snapshot(case)

    _result, trace = await _revoke_with_trace(
        case,
        expected_reason="budget_terminal_settlement_unproven",
    )

    _assert_read_only(trace)
    assert await _target_snapshot(case) == corrupted
    assert await _quarantine_snapshot(case) == ()
