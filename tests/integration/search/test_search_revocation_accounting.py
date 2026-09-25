from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from typing import cast
from uuid import uuid4

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.budget import BudgetReservationRequest, WebSearchUsageUnits
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.adapters.sqlcipher.identity_repositories import (
    SqlProviderCallsRevocationPort,
    SqlProviderCallsRevocationRepository,
)
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.identity.subject_revocation_handlers import (
    ProviderRevocationEvidenceQuarantined,
)
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory

from tests.integration.search.test_search_route_persistence import route as route_fixture

pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")


@pytest.mark.asyncio
@pytest.mark.parametrize("transport_phase", ("marked_sent", "network_invocation_starting"))
async def test_revoked_search_call_books_conservative_settlement_atomically(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    transport_phase: str,
) -> None:
    """A terminal reservation alone must not masquerade as booked accounting."""
    factory = route_uow_factory
    now = route_clock.now()
    guard = BudgetGuard(
        factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    request_id, attempt_id, household_id, turn_id = (uuid4() for _ in range(4))
    reservation = await guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=request_id,
            attempt_id=attempt_id,
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling=WebSearchUsageUnits(
                category="web_search",
                input_tokens=2_000,
                output_tokens=1_000,
                web_search_calls=1,
            ),
            month_key=singapore_month_key(now),
        )
    )
    assert reservation.outcome in {"allow", "allow_soft_warning"}
    values = route_fixture().model_dump(mode="python")
    values.update(
        route_authorization_id=uuid4(),
        request_id=request_id,
        attempt_id=attempt_id,
        household_id=household_id,
        subject_id=uuid4(),
        session_id=uuid4(),
        turn_id=turn_id,
        budget_reservation_id=reservation.reservation_id,
        idempotency_key=uuid4(),
        pricing_version=reservation.pricing_version,
        issued_at=now,
        expires_at=now + timedelta(seconds=30),
    )
    route = SearchRouteAuthorization.model_validate(values)
    routes = SqlSearchRouteAuthorizations()
    async with factory() as uow:
        await routes.persist_issued_in_uow(uow, route)
        _, claim = await routes.consume_for_adapter_in_uow(uow, route.route_authorization_id, now)
        await uow.commit()
    if transport_phase != "claim_begun":
        await guard.mark_sent(route.budget_reservation_id, route.attempt_id)
    if transport_phase == "network_invocation_starting":
        calls = ProviderCallRepository(
            factory,
            route_clock,
            RedactionReceiptRepository(factory, route_clock),
            evidence=budget_evidence,
        )
        await calls.mark_network_invocation_starting(claim.provider_call_id)

    revocations = SqlProviderCallsRevocationPort(
        cast(IdentityUnitOfWorkFactory, factory), route_clock.now, guard
    )
    result = await revocations.reconcile_revoked_subject_once(
        event_id=uuid4(),
        family="provider_routes",
        subject_id=route.subject_id,
        through_generation=route.subject_authority_generation,
        idempotency_key=uuid4(),
    )
    assert result.reservations_settled_atomically is True
    assert result.network_started_reservation_ids == (route.budget_reservation_id,)

    async with factory() as uow:
        snapshot = await uow.run_sync(
            lambda db: {
                "reservation": dict(
                    db.exec_driver_sql(
                        "SELECT * FROM budget_reservations WHERE id=?",
                        (str(route.budget_reservation_id),),
                    )
                    .mappings()
                    .one()
                ),
                "call": dict(
                    db.exec_driver_sql(
                        "SELECT * FROM provider_calls WHERE id=?",
                        (str(claim.provider_call_id),),
                    )
                    .mappings()
                    .one()
                ),
                "ledger": tuple(
                    dict(row)
                    for row in db.exec_driver_sql(
                        "SELECT * FROM cost_ledger WHERE reservation_id=?",
                        (str(route.budget_reservation_id),),
                    )
                    .mappings()
                    .all()
                ),
            }
        )
        await uow.rollback()

    booked = snapshot["reservation"]
    call = snapshot["call"]
    assert (booked["state"], booked["transport_phase"]) == ("settled", "finished")
    assert (call["outcome"], call["transport_phase"]) == ("ambiguous", "finished")
    assert len(snapshot["ledger"]) == 1, "atomic settlement must book its exact cost ledger row"
    ledger = snapshot["ledger"][0]
    assert ledger["reserved_micros_sgd"] == booked["reserved_micros_sgd"]
    assert ledger["charged_micros_sgd"] == booked["charged_micros_sgd"]
    assert ledger["charged_micros_sgd"] == ledger["reserved_micros_sgd"]
    assert ledger["conservative_estimate_used"] == 1
    assert ledger["usage_json"] == "null"
    assert ledger["provider_usage_receipt_json"] is None
    assert ledger["settled_at"] == booked["settled_at"]
    assert booked["reconciled_at"] is not None


async def _started_revocation_case(
    *,
    factory,
    clock,
    catalog,
    provider_reviews,
    budget_evidence,
    transport_phase: str = "marked_sent",
):
    now = clock.now()
    guard = BudgetGuard(
        factory,
        clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    request_id, attempt_id, household_id, turn_id = (uuid4() for _ in range(4))
    reservation = await guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=request_id,
            attempt_id=attempt_id,
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling=WebSearchUsageUnits(
                category="web_search",
                input_tokens=2_000,
                output_tokens=1_000,
                web_search_calls=1,
            ),
            month_key=singapore_month_key(now),
        )
    )
    values = route_fixture().model_dump(mode="python")
    values.update(
        route_authorization_id=uuid4(),
        request_id=request_id,
        attempt_id=attempt_id,
        household_id=household_id,
        subject_id=uuid4(),
        session_id=uuid4(),
        turn_id=turn_id,
        budget_reservation_id=reservation.reservation_id,
        idempotency_key=uuid4(),
        pricing_version=reservation.pricing_version,
        issued_at=now,
        expires_at=now + timedelta(seconds=30),
    )
    route = SearchRouteAuthorization.model_validate(values)
    routes = SqlSearchRouteAuthorizations()
    async with factory() as uow:
        await routes.persist_issued_in_uow(uow, route)
        _, claim = await routes.consume_for_adapter_in_uow(
            uow,
            route.route_authorization_id,
            now,
        )
        await uow.commit()
    if transport_phase != "claim_begun":
        await guard.mark_sent(route.budget_reservation_id, route.attempt_id)
    if transport_phase == "network_invocation_starting":
        calls = ProviderCallRepository(
            factory,
            clock,
            RedactionReceiptRepository(factory, clock),
            evidence=budget_evidence,
        )
        await calls.mark_network_invocation_starting(claim.provider_call_id)
    return SimpleNamespace(
        factory=factory,
        clock=clock,
        guard=guard,
        route=route,
        claim=claim,
        port=SqlProviderCallsRevocationPort(
            cast(IdentityUnitOfWorkFactory, factory),
            clock.now,
            guard,
        ),
    )


async def _revoke(case):
    return await case.port.reconcile_revoked_subject_once(
        event_id=uuid4(),
        family="provider_routes",
        subject_id=case.route.subject_id,
        through_generation=case.route.subject_authority_generation,
        idempotency_key=uuid4(),
    )


async def _accounting_snapshot(case):
    route_key = f"search.route.authorization.{case.route.route_authorization_id}"

    def read(db):
        def complete_rows(statement, parameters):
            return tuple(
                tuple((str(key), row[key]) for key in row)
                for row in db.exec_driver_sql(statement, parameters).mappings().all()
            )

        return {
            "reservation": tuple(
                db.exec_driver_sql(
                    "SELECT state,transport_phase,charged_micros_sgd,settled_at "
                    "FROM budget_reservations WHERE id=?",
                    (str(case.route.budget_reservation_id),),
                ).one()
            ),
            "call": tuple(
                db.exec_driver_sql(
                    "SELECT outcome,transport_phase,finished_at FROM provider_calls WHERE id=?",
                    (str(case.claim.provider_call_id),),
                ).one()
            ),
            "ledger": tuple(
                tuple(row)
                for row in db.exec_driver_sql(
                    "SELECT charged_micros_sgd,conservative_estimate_used,usage_json "
                    "FROM cost_ledger WHERE reservation_id=? ORDER BY id",
                    (str(case.route.budget_reservation_id),),
                ).all()
            ),
            "complete_target_chain": {
                "route": complete_rows(
                    "SELECT * FROM runtime_settings WHERE key=?",
                    (route_key,),
                ),
                "marker": complete_rows(
                    "SELECT * FROM idempotency_receipts "
                    "WHERE operation='search.route.consume' AND scope=? ORDER BY id",
                    (str(case.route.route_authorization_id),),
                ),
                "call": complete_rows(
                    "SELECT * FROM provider_calls WHERE id=?",
                    (str(case.claim.provider_call_id),),
                ),
                "reservation": complete_rows(
                    "SELECT * FROM budget_reservations WHERE id=?",
                    (str(case.route.budget_reservation_id),),
                ),
                "ledger": complete_rows(
                    "SELECT * FROM cost_ledger WHERE reservation_id=? ORDER BY id",
                    (str(case.route.budget_reservation_id),),
                ),
            },
        }

    async with case.factory() as uow:
        snapshot = await uow.run_sync(read)
        await uow.rollback()
    return snapshot


@pytest.mark.asyncio
async def test_revocation_ledger_insert_failure_rolls_back_call_and_reservation(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    before = await _accounting_snapshot(case)
    trigger = f"test_revocation_ledger_ignore_{case.route.attempt_id.hex}"
    async with case.factory() as uow:
        await uow.run_sync(
            lambda db: (
                db.exec_driver_sql(
                    f"CREATE TRIGGER {trigger} BEFORE INSERT ON cost_ledger "
                    "BEGIN SELECT RAISE(IGNORE); END"
                ).rowcount
            )
        )
        await uow.commit()
    try:
        with pytest.raises(PermissionError, match="budget_ledger_insert_failed"):
            await _revoke(case)
    finally:
        async with case.factory() as uow:
            await uow.run_sync(lambda db: db.exec_driver_sql(f"DROP TRIGGER {trigger}").rowcount)
            await uow.commit()
    assert await _accounting_snapshot(case) == before


@pytest.mark.asyncio
async def test_revocation_pricing_quarantine_rolls_back_before_freeze(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    async with case.factory() as uow:
        await uow.run_sync(
            lambda db: (
                db.exec_driver_sql(
                    "UPDATE budget_reservations SET price_source_sha256=? WHERE id=?",
                    ("f" * 64, str(case.route.budget_reservation_id)),
                ).rowcount
            )
        )
        await uow.commit()
    before = await _accounting_snapshot(case)

    with pytest.raises(PermissionError, match="budget_pricing_snapshot_invalid"):
        await _revoke(case)

    assert await _accounting_snapshot(case) == before
    async with case.factory() as uow:
        freeze_count = await uow.run_sync(
            lambda db: db.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings "
                "WHERE key LIKE 'budget.cloud_egress_freeze.%'"
            ).scalar_one()
        )
        await uow.rollback()
    assert freeze_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("transport_phase", ("marked_sent", "claim_begun"))
async def test_bound_facade_surfaces_quarantine_to_outer_transaction_owner(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    transport_phase,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        transport_phase=transport_phase,
    )
    async with case.factory() as uow:
        await uow.run_sync(
            lambda db: (
                db.exec_driver_sql(
                    "UPDATE budget_reservations SET price_source_sha256=? WHERE id=?",
                    ("f" * 64, str(case.route.budget_reservation_id)),
                ).rowcount
            )
        )
        await uow.commit()
    before = await _accounting_snapshot(case)

    quarantine = None
    async with case.factory() as uow:
        repository = SqlProviderCallsRevocationRepository(uow, route_clock.now, case.guard)
        try:
            await repository.reconcile_revoked_subject_once(
                event_id=uuid4(),
                family="provider_routes",
                subject_id=case.route.subject_id,
                through_generation=case.route.subject_authority_generation,
                idempotency_key=uuid4(),
            )
        except ProviderRevocationEvidenceQuarantined as error:
            await uow.rollback()
            quarantine = error
        else:  # pragma: no cover - the authentic corrupt snapshot must quarantine
            pytest.fail("bound facade accepted corrupt pricing evidence")
    assert quarantine is not None
    await case.guard.freeze_evidence_quarantine(
        quarantine.request,
        route_clock.now(),
        quarantine.reason_code,
    )

    assert await _accounting_snapshot(case) == before
    async with case.factory() as uow:
        freeze_count = await uow.run_sync(
            lambda db: db.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings "
                "WHERE key LIKE 'budget.cloud_egress_freeze.%'"
            ).scalar_one()
        )
        await uow.rollback()
    assert freeze_count == 1


@pytest.mark.asyncio
async def test_repeat_revocation_verifies_terminal_accounting_without_rebooking(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        transport_phase="network_invocation_starting",
    )
    first = await _revoke(case)
    booked = await _accounting_snapshot(case)
    second = await _revoke(case)
    assert first.network_started_reservation_ids == (case.route.budget_reservation_id,)
    assert second.network_started_reservation_ids == (case.route.budget_reservation_id,)
    assert await _accounting_snapshot(case) == booked
    assert len(booked["ledger"]) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("corruption", ("missing", "tampered"))
async def test_terminal_revocation_fails_closed_on_missing_or_tampered_ledger(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    corruption,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    await _revoke(case)
    async with case.factory() as uow:
        if corruption == "missing":
            await uow.run_sync(
                lambda db: (
                    db.exec_driver_sql(
                        "DELETE FROM cost_ledger WHERE reservation_id=?",
                        (str(case.route.budget_reservation_id),),
                    ).rowcount
                )
            )
        else:
            await uow.run_sync(
                lambda db: (
                    db.exec_driver_sql(
                        "UPDATE cost_ledger SET usage_json='{}' WHERE reservation_id=?",
                        (str(case.route.budget_reservation_id),),
                    ).rowcount
                )
            )
        await uow.commit()
    corrupted = await _accounting_snapshot(case)

    with pytest.raises(PermissionError, match="budget_terminal_settlement_unproven"):
        await _revoke(case)

    assert await _accounting_snapshot(case) == corrupted


@pytest.mark.asyncio
async def test_repeat_revocation_accepts_authentic_released_unsent_replay(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        transport_phase="claim_begun",
    )

    first = await _revoke(case)
    assert first.network_started_reservation_ids == ()
    released = await _accounting_snapshot(case)
    second = await _revoke(case)

    assert second.network_started_reservation_ids == ()
    assert released["call"][:2] == ("cancelled", "finished")
    assert released["reservation"][:2] == ("released", "finished")
    assert released["ledger"] == ()
    assert await _accounting_snapshot(case) == released


@pytest.mark.asyncio
async def test_initial_unsent_release_rejects_preexisting_reservation_charge(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        transport_phase="claim_begun",
    )

    def corrupt_charge(db) -> None:
        db.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        db.exec_driver_sql(
            "UPDATE budget_reservations SET charged_micros_sgd=1 WHERE id=?",
            (str(case.route.budget_reservation_id),),
        )
        db.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")

    async with case.factory() as uow:
        await uow.run_sync(corrupt_charge)
        await uow.commit()
    before = await _accounting_snapshot(case)

    with pytest.raises(RuntimeError, match="provider_budget_reservation_release_unproven"):
        await _revoke(case)

    assert await _accounting_snapshot(case) == before


@pytest.mark.asyncio
async def test_initial_unsent_release_rejects_corrupt_reservation_request_binding(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        transport_phase="claim_begun",
    )
    engine = case.factory._engine
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.exec_driver_sql(
            "UPDATE budget_reservations SET request_id=? WHERE id=?",
            (str(uuid4()), str(case.route.budget_reservation_id)),
        )
        connection.commit()
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
    before = await _accounting_snapshot(case)

    with pytest.raises(RuntimeError, match="provider_budget_reservation_release_unproven"):
        await _revoke(case)

    assert await _accounting_snapshot(case) == before


@pytest.mark.asyncio
async def test_initial_conservative_settlement_rejects_call_reservation_binding_corruption(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    corrupted_request_id = uuid4()
    corrupted_route = case.route.model_copy(update={"request_id": corrupted_request_id})
    engine = case.factory._engine
    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        try:
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.exec_driver_sql(
                "UPDATE provider_calls SET request_id=? WHERE id=?",
                (str(corrupted_request_id), str(case.claim.provider_call_id)),
            )
            connection.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                (
                    canonical_bytes(corrupted_route).decode("utf-8"),
                    f"search.route.authorization.{case.route.route_authorization_id}",
                ),
            )
            connection.commit()
        finally:
            connection.rollback()
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
    before = await _accounting_snapshot(case)

    with pytest.raises(PermissionError, match="budget_transport_proof_quarantined"):
        await _revoke(case)

    assert await _accounting_snapshot(case) == before


@pytest.mark.asyncio
async def test_initial_unsent_release_pricing_quarantine_rolls_back_before_freeze(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        transport_phase="claim_begun",
    )
    async with case.factory() as uow:
        await uow.run_sync(
            lambda db: (
                db.exec_driver_sql(
                    "UPDATE budget_reservations SET price_source_sha256=? WHERE id=?",
                    ("f" * 64, str(case.route.budget_reservation_id)),
                ).rowcount
            )
        )
        await uow.commit()
    before = await _accounting_snapshot(case)

    with pytest.raises(PermissionError, match="budget_pricing_snapshot_invalid"):
        await _revoke(case)

    assert await _accounting_snapshot(case) == before
    async with case.factory() as uow:
        freeze_count = await uow.run_sync(
            lambda db: db.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings "
                "WHERE key LIKE 'budget.cloud_egress_freeze.%'"
            ).scalar_one()
        )
        await uow.rollback()
    assert freeze_count == 1


@pytest.mark.asyncio
async def test_revocation_settles_finished_provider_work_without_historical_backfill(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _started_revocation_case(
        factory=route_uow_factory,
        clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        transport_phase="network_invocation_starting",
    )
    calls = ProviderCallRepository(
        case.factory,
        case.clock,
        RedactionReceiptRepository(case.factory, case.clock),
        evidence=budget_evidence,
    )
    await calls.finish(case.claim.provider_call_id, "ambiguous", case.route)
    before = await _accounting_snapshot(case)
    assert before["call"][:2] == ("ambiguous", "finished")
    assert before["reservation"][:2] == ("sent", "finished")
    assert before["ledger"] == ()

    result = await _revoke(case)

    booked = await _accounting_snapshot(case)
    assert result.network_started_reservation_ids == (case.route.budget_reservation_id,)
    assert booked["reservation"][:2] == ("settled", "finished")
    assert len(booked["ledger"]) == 1
