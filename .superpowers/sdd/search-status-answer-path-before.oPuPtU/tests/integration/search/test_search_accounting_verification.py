from __future__ import annotations

from dataclasses import FrozenInstanceError, fields, replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.budget import (
    BudgetReservationRequest,
    BudgetSettlementRequest,
    WebSearchUsageUnits,
)
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.services.budget.evidence import BudgetEvidenceQuarantined
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.search.receipts import (
    SearchSourceVerificationError,
    VerifiedSearchAccounting,
    VerifiedSearchReceipt,
    verify_persisted_search_receipt_in_uow,
    verify_search_accounting_in_uow,
)
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations

from tests.integration.search.test_search_receipts import (
    _accounting_snapshot,
    _draft,
    _settled_route,
    _store,
)
from tests.integration.search.test_search_route_persistence import route as route_fixture

pytest_plugins = ("tests.fixtures.provider_egress",)


@pytest.mark.asyncio
@pytest.mark.parametrize("record_receipt", [False, True])
async def test_real_success_reopens_in_caller_uow_without_writes(
    async_uow_factory, route_clock, catalog, provider_reviews, budget_evidence, record_receipt
):
    route, ledger = await _settled_route(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    receipt = None
    if record_receipt:
        receipt = await _store(async_uow_factory, route_clock, budget_evidence).record(
            _draft(route)
        )
    before = await _accounting_snapshot(async_uow_factory=async_uow_factory, route=route)
    async with async_uow_factory() as uow:

        def verify(db):
            accounting = verify_search_accounting_in_uow(
                db,
                reservation_id=route.budget_reservation_id,
                household_id=route.household_id,
                turn_id=route.turn_id,
                route=route,
                budget_evidence=budget_evidence,
                now=route_clock.now(),
            )
            assert type(accounting) is VerifiedSearchAccounting
            with pytest.raises(FrozenInstanceError):
                accounting.reservation_state = "released"
            return accounting

        accounting = await uow.run_sync(verify)

        def reopen(db):
            result = verify_persisted_search_receipt_in_uow(
                db,
                route=route,
                budget_evidence=budget_evidence,
                now=route_clock.now(),
            )
            if result is not None:
                assert type(result) is VerifiedSearchReceipt
                assert tuple(field.name for field in fields(result)) == (
                    "receipt_id",
                    "route_authorization_id",
                    "turn_id",
                    "reservation_id",
                    "provider_call_id",
                    "cost_ledger_id",
                    "outcome",
                    "occurred_at",
                )
                for field in fields(result)[:6]:
                    assert type(getattr(result, field.name)) is UUID
                    assert getattr(result, field.name).int != 0
                assert type(result.occurred_at) is datetime and result.occurred_at.tzinfo is UTC
                with pytest.raises(FrozenInstanceError):
                    result.outcome = "no_accepted_public_sources"
            return result

        reopened = await uow.run_sync(reopen)
        await uow.rollback()
    assert accounting.cost_ledger_id == ledger.id
    assert accounting.charged_micros_sgd == ledger.charged_micros_sgd
    assert accounting.reservation_state == "settled"
    assert accounting.provider_call_outcome == "succeeded"
    if receipt is None:
        assert reopened is None
    else:
        assert reopened.receipt_id == receipt.receipt_id
        assert reopened.outcome == "answered_with_citations"
        assert reopened.occurred_at == accounting.settled_at
    assert before == await _accounting_snapshot(async_uow_factory=async_uow_factory, route=route)


@pytest_asyncio.fixture
async def source_case(async_uow_factory, route_clock, catalog, provider_reviews, budget_evidence):
    async def create(stage="settled", outcome="succeeded", *, route_present=True, request_id=None):
        now = route_clock.now()
        active_catalog = catalog
        if stage == "deny_unknown_price":
            active_catalog = replace(
                catalog, prices=tuple(p for p in catalog.prices if p.category != "web_search")
            )
        guard = BudgetGuard(
            async_uow_factory,
            route_clock,
            active_catalog,
            provider_reviews,
            budget_evidence,
            hard_limit=0 if stage == "deny_hard_limit" else 150_000_000,
        )
        request = BudgetReservationRequest(
            household_id=uuid4(),
            turn_id=uuid4(),
            request_id=request_id or uuid4(),
            attempt_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling=WebSearchUsageUnits(
                category="web_search", input_tokens=2000, output_tokens=1000, web_search_calls=1
            ),
            month_key=singapore_month_key(now),
        )
        if stage == "deny_cloud_egress_frozen":
            async with async_uow_factory() as uow:
                await uow.run_sync(
                    lambda db: guard._record_freeze(
                        db,
                        month_key=request.month_key,
                        reason="synthetic_prior_quarantine",
                        total=None,
                        hard_limit=150_000_000,
                        reservation_id=uuid4(),
                        now=now,
                    )
                )
                await uow.commit()
        reservation = await guard.reserve(request)
        case = SimpleNamespace(
            request=request,
            reservation=reservation,
            route=None,
            guard=guard,
            call_id=None,
            factory=async_uow_factory,
            clock=route_clock,
            evidence=budget_evidence,
        )
        if stage.startswith("deny_"):
            assert reservation.outcome == stage
            return case
        assert reservation.outcome in {"allow", "allow_soft_warning"}
        values = route_fixture().model_dump(mode="python")
        values.update(
            route_authorization_id=uuid4(),
            request_id=request.request_id,
            attempt_id=request.attempt_id,
            household_id=request.household_id,
            turn_id=request.turn_id,
            budget_reservation_id=reservation.reservation_id,
            pricing_version=reservation.pricing_version,
            issued_at=now,
            expires_at=now + timedelta(seconds=30),
            idempotency_key=uuid4(),
        )
        route = SearchRouteAuthorization.model_validate(values)
        routes = SqlSearchRouteAuthorizations()
        if route_present:
            async with async_uow_factory() as uow:
                await routes.persist_issued_in_uow(uow, route)
                await uow.commit()
            case.route = route
        if stage == "not_claimed":
            return case
        if stage == "released_zero":
            await guard._release_proven_unsent(reservation.reservation_id, request.attempt_id)
            return case
        assert route_present
        async with async_uow_factory() as uow:
            _, claim = await routes.consume_for_adapter_in_uow(
                uow, route.route_authorization_id, now
            )
            await uow.commit()
        case.call_id = claim.provider_call_id
        if stage == "claim_begun":
            return case
        if stage == "released_one":
            await guard._release_proven_unsent(reservation.reservation_id, request.attempt_id)
            return case
        await guard.mark_sent(reservation.reservation_id, request.attempt_id)
        if stage == "marked_sent":
            return case
        calls = ProviderCallRepository(
            async_uow_factory,
            route_clock,
            RedactionReceiptRepository(async_uow_factory, route_clock),
            evidence=budget_evidence,
        )
        await calls.mark_network_invocation_starting(case.call_id)
        if stage == "network_invocation_starting":
            return case
        usage = None
        if outcome == "succeeded":
            usage = budget_evidence.attest_provider_usage(
                call_id=case.call_id,
                route=route,
                category="web_search",
                accounting_basis="provider_reported_exact",
                billable_usage=WebSearchUsageUnits(
                    category="web_search", input_tokens=11, output_tokens=7, web_search_calls=1
                ),
                provider_response_identifier="synthetic-source-verification",
            )
        await calls.finish(case.call_id, outcome, route, usage)
        if stage == "settled":
            await guard.settle(
                BudgetSettlementRequest(
                    reservation_id=reservation.reservation_id, attempt_id=request.attempt_id
                )
            )
        return case

    return create


def _verify(db, case, **overrides):
    arguments = dict(
        reservation_id=case.reservation.reservation_id,
        household_id=case.request.household_id,
        turn_id=case.request.turn_id,
        route=case.route,
        budget_evidence=case.evidence,
        now=case.clock.now(),
    )
    arguments.update(overrides)
    return verify_search_accounting_in_uow(db, **arguments)


def _snapshot(db):
    return tuple(
        tuple(
            tuple(row) for row in db.exec_driver_sql(f"SELECT * FROM {table} ORDER BY 1").fetchall()
        )
        for table in (
            "budget_reservations",
            "provider_calls",
            "cost_ledger",
            "runtime_settings",
            "idempotency_receipts",
        )
    )


def _corruptible_source_copy(db, table):
    # Copy genuine writer output in this same private synthetic SQLCipher UoW.
    # TEMP shadowing permits corruption that current CHECK/UNIQUE/FK constraints
    # would prevent, without inventing positive accounting evidence or touching
    # the main sources. The fixture disposes this connection after each test.
    db.exec_driver_sql(f"CREATE TEMP TABLE {table} AS SELECT * FROM main.{table}")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "stage,outcome,state,phase",
    [
        ("not_claimed", "started", "reserved", "not_claimed"),
        ("claim_begun", "started", "reserved", "claim_begun"),
        ("marked_sent", "started", "sent", "marked_sent"),
        ("network_invocation_starting", "started", "sent", "network_invocation_starting"),
        *[
            ("finished", outcome, "sent", "finished")
            for outcome in ("succeeded", "failed", "cancelled", "ambiguous")
        ],
        *[
            ("settled", outcome, "settled", "finished")
            for outcome in ("failed", "cancelled", "ambiguous")
        ],
        ("released_zero", "cancelled", "released", "finished"),
        ("released_one", "cancelled", "released", "finished"),
        *[
            (denial, "started", "denied", "not_claimed")
            for denial in ("deny_hard_limit", "deny_unknown_price", "deny_cloud_egress_frozen")
        ],
    ],
)
async def test_real_state_chains_stay_read_only(source_case, stage, outcome, state, phase):
    case = await source_case(stage, outcome)
    async with case.factory() as uow:

        def check(db):
            before = _snapshot(db)
            result = _verify(db, case)
            assert _snapshot(db) == before
            assert result.reservation_state == state
            assert result.transport_phase == phase
            assert result.provider_call_id == case.call_id
            assert result.provider_call_outcome == (outcome if case.call_id else None)
            if state == "settled":
                assert result.charged_micros_sgd == result.reserved_micros_sgd > 0
                assert result.cost_ledger_id is not None
            else:
                assert result.charged_micros_sgd is None
                assert result.cost_ledger_id is None
                assert result.settled_at is None
            if state == "denied":
                assert result.reserved_micros_sgd == 0
                if stage == "deny_hard_limit":
                    row = (
                        db.exec_driver_sql(
                            "SELECT * FROM budget_reservations WHERE id=?",
                            (str(case.reservation.reservation_id),),
                        )
                        .mappings()
                        .one()
                    )
                    # The normal allowed-reservation verifier must remain strict.
                    with pytest.raises(BudgetEvidenceQuarantined):
                        case.evidence.require_pricing_snapshot(row)
            else:
                assert result.reserved_micros_sgd > 0

        await uow.run_sync(check)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["not_claimed", "released_zero"])
async def test_genuine_route_less_states(source_case, stage):
    case = await source_case(stage, route_present=False)
    async with case.factory() as uow:
        result = await uow.run_sync(lambda db: _verify(db, case))
        assert result.provider_call_id is None
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["failed", "cancelled", "ambiguous"])
async def test_receipt_stays_success_only(source_case, outcome):
    case = await source_case("settled", outcome)
    with pytest.raises(PermissionError):
        await _store(case.factory, case.clock, case.evidence).record(_draft(case.route))
    async with case.factory() as uow:
        with pytest.raises(SearchSourceVerificationError, match="accounting_unavailable"):
            await uow.run_sync(
                lambda db: verify_persisted_search_receipt_in_uow(
                    db, route=case.route, budget_evidence=case.evidence, now=case.clock.now()
                )
            )
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "table,column,value",
    [
        ("budget_reservations", "request_id", str(uuid4())),
        ("budget_reservations", "attempt_id", str(uuid4())),
        ("budget_reservations", "created_at", "2026-08-27T01:02:03Z"),
        ("budget_reservations", "created_at", "2099-08-27T01:02:03.000000Z"),
        ("budget_reservations", "reconciled_at", "2026-08-27T01:02:04.000000Z"),
        ("budget_reservations", "usage_ceiling_json", '{ "category":"web_search" }'),
        ("budget_reservations", "pricing_commitment_key_id", None),
        ("budget_reservations", "pricing_commitment_hmac_b64", "A" * 43 + "="),
        ("budget_reservations", "reserved_micros_sgd", -1),
        ("budget_reservations", "charged_micros_sgd", 0),
        ("budget_reservations", "estimate_overrun", 2),
        ("provider_calls", "id", "00000000-0000-0000-0000-000000000000"),
        ("provider_calls", "attempt_id", str(uuid4())),
        ("provider_calls", "authorization_id", str(uuid4())),
        ("provider_calls", "budget_reservation_id", str(uuid4())),
        ("provider_calls", "redaction_receipt_id", str(uuid4())),
        ("provider_calls", "request_hmac_key_id", "wrong-key"),
        ("provider_calls", "provider_usage_receipt_key_id", None),
        ("provider_calls", "provider_usage_receipt_hmac_b64", "A" * 43 + "="),
        ("provider_calls", "response_hmac_key_id", "partial-key"),
        ("provider_calls", "started_at", "2099-08-27T01:02:03.000000Z"),
        ("provider_calls", "finished_at", "2026-08-27T01:02:03Z"),
        ("cost_ledger", "id", str(uuid4()).upper()),
        ("cost_ledger", "charged_micros_sgd", 0),
        ("cost_ledger", "reserved_micros_sgd", 0),
        ("cost_ledger", "month_key", "2026-09"),
        ("cost_ledger", "pricing_version", "wrong-version"),
        ("cost_ledger", "fx_source_sha256", "a" * 64),
        ("cost_ledger", "reservation_missing_evidence_policy", "freeze_unknown_overage"),
        ("cost_ledger", "hard_cap_exceeded", 2),
        ("cost_ledger", "provider_usage_receipt_key_id", None),
        ("cost_ledger", "settled_at", "2099-08-27T01:02:03.000000Z"),
    ],
)
async def test_corrupt_genuine_success_is_closed_and_does_not_write(
    source_case, table, column, value
):
    case = await source_case()
    async with case.factory() as uow:

        def check(db):
            _corruptible_source_copy(db, table)
            db.exec_driver_sql(f"UPDATE {table} SET {column}=?", (value,))
            before = _snapshot(db)
            with pytest.raises(SearchSourceVerificationError) as caught:
                _verify(db, case)
            assert str(caught.value) == caught.value.reason
            assert _snapshot(db) == before

        await uow.run_sync(check)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("table", ["provider_calls", "cost_ledger"])
async def test_extra_wrong_attempt_call_or_ledger_is_not_filtered_away(source_case, table):
    case = await source_case()
    async with case.factory() as uow:

        def check(db):
            _corruptible_source_copy(db, table)
            row = dict(db.exec_driver_sql(f"SELECT * FROM {table}").mappings().one())
            row["id"] = str(uuid4())
            if table == "provider_calls":
                row["attempt_id"] = str(uuid4())
            names = ",".join(row)
            placeholders = ",".join("?" for _ in row)
            db.exec_driver_sql(
                f"INSERT INTO {table} ({names}) VALUES ({placeholders})", tuple(row.values())
            )
            before = _snapshot(db)
            with pytest.raises(SearchSourceVerificationError):
                _verify(db, case)
            assert _snapshot(db) == before

        await uow.run_sync(check)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    ["household", "turn", "route", "route_json", "turn_json", "route_missing", "turn_missing"],
)
async def test_canonical_full_route_and_turn_binding(source_case, change):
    case = await source_case()
    async with case.factory() as uow:

        def check(db):
            overrides = {}
            if change in {"household", "turn"}:
                overrides[f"{change}_id"] = uuid4()
            elif change == "route":
                overrides["route"] = case.route.model_copy(
                    update={"source_cap": case.route.source_cap + 1}
                )
            else:
                key = (
                    f"search.route.authorization.{case.route.route_authorization_id}"
                    if change.startswith("route")
                    else f"budget.turn.{case.reservation.reservation_id}"
                )
                if change.endswith("missing"):
                    db.exec_driver_sql("DELETE FROM runtime_settings WHERE key=?", (key,))
                else:
                    db.exec_driver_sql(
                        "UPDATE runtime_settings SET value_json=' ' || value_json WHERE key=?",
                        (key,),
                    )
            before = _snapshot(db)
            with pytest.raises(SearchSourceVerificationError):
                _verify(db, case, **overrides)
            assert _snapshot(db) == before

        await uow.run_sync(check)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("receipt_id", uuid4()),
        ("route_authorization_ids", (uuid4(),)),
        ("budget_reservation_ids", (uuid4(),)),
        ("budget_settlement_ids", (uuid4(),)),
        ("turn_id", uuid4()),
        ("provider_id", "qwen"),
        ("provider_review_version", "wrong-review"),
        ("actual_cost_micro_sgd", 0),
        ("decision_code", "invented-outcome"),
        ("citation_count", 0),
        ("source_count", 0),
        ("occurred_at", None),
    ],
)
async def test_receipt_reopening_checks_all_retained_bindings(source_case, field, value):
    case = await source_case()
    receipt = await _store(case.factory, case.clock, case.evidence).record(_draft(case.route))
    if field == "occurred_at":
        value = receipt.occurred_at + timedelta(seconds=1)
    changed = receipt.model_copy(update={field: value})
    async with case.factory() as uow:

        def check(db):
            db.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                (canonical_bytes(changed).decode(), f"search.receipt.{case.route.turn_id}"),
            )
            before = _snapshot(db)
            with pytest.raises(SearchSourceVerificationError):
                verify_persisted_search_receipt_in_uow(
                    db, route=case.route, budget_evidence=case.evidence, now=case.clock.now()
                )
            assert _snapshot(db) == before

        await uow.run_sync(check)
        await uow.rollback()


@pytest.mark.asyncio
async def test_historical_success_ignores_current_policy_month_and_expiry(source_case):
    case = await source_case()
    receipt = await _store(case.factory, case.clock, case.evidence).record(_draft(case.route))
    case.clock.advance(timedelta(days=120))
    async with case.factory() as uow:

        def check(db):
            # Prior consent/review need not survive for historical source verification.
            db.exec_driver_sql(
                "DELETE FROM runtime_settings WHERE key NOT LIKE 'search.route.authorization.%' "
                "AND key NOT LIKE 'search.receipt.%' AND key NOT LIKE 'budget.turn.%'"
            )
            before = _snapshot(db)
            result = verify_persisted_search_receipt_in_uow(
                db, route=case.route, budget_evidence=case.evidence, now=case.clock.now()
            )
            assert result.receipt_id == receipt.receipt_id
            assert _snapshot(db) == before

        await uow.run_sync(check)
        await uow.rollback()


@pytest.mark.asyncio
async def test_no_accepted_sources_receipt_is_verified(source_case):
    case = await source_case()
    draft = _draft(case.route)
    draft = replace(
        draft,
        excerpts=(),
        answer=draft.answer.model_copy(update={"citation_ids": ()}),
        decision_code="no_accepted_public_sources",
    )
    receipt = await _store(case.factory, case.clock, case.evidence).record(draft)
    async with case.factory() as uow:
        result = await uow.run_sync(
            lambda db: verify_persisted_search_receipt_in_uow(
                db, route=case.route, budget_evidence=case.evidence, now=case.clock.now()
            )
        )
        assert result.receipt_id == receipt.receipt_id
        assert result.outcome == "no_accepted_public_sources"
        await uow.rollback()


@pytest.mark.asyncio
async def test_unsupported_multipass_receipt_is_explicit(source_case):
    case = await source_case()
    receipt = await _store(case.factory, case.clock, case.evidence).record(_draft(case.route))
    changed = receipt.model_copy(
        update={
            "mode": "experimental_multi_pass",
            "pass_count": 2,
            "route_authorization_ids": receipt.route_authorization_ids + (uuid4(),),
            "budget_reservation_ids": receipt.budget_reservation_ids + (uuid4(),),
            "budget_settlement_ids": receipt.budget_settlement_ids + (uuid4(),),
        }
    )
    async with case.factory() as uow:

        def check(db):
            db.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                (canonical_bytes(changed).decode(), f"search.receipt.{case.route.turn_id}"),
            )
            with pytest.raises(SearchSourceVerificationError, match="unsupported_source_contract"):
                verify_persisted_search_receipt_in_uow(
                    db, route=case.route, budget_evidence=case.evidence, now=case.clock.now()
                )

        await uow.run_sync(check)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("reservation_id", UUID(int=0)),
        ("reservation_id", "not-a-uuid"),
        ("household_id", UUID(int=0)),
        ("household_id", True),
        ("turn_id", UUID(int=0)),
        ("turn_id", 1),
        ("now", "not-a-time"),
        ("now", None),
        ("now", True),
    ],
)
async def test_evidence_values_reject_non_exact_primitives(source_case, field, value):
    case = await source_case()
    async with case.factory() as uow:

        def check(db):
            with pytest.raises(SearchSourceVerificationError):
                _verify(db, case, **{field: value})

        await uow.run_sync(check)
        await uow.rollback()


def test_source_error_reason_is_closed():
    with pytest.raises(ValueError):
        SearchSourceVerificationError("private raw SQL or source content")


@pytest.mark.asyncio
async def test_another_attempt_for_same_request_is_not_this_reservations_call(source_case):
    first = await source_case()
    await source_case(request_id=first.request.request_id)
    async with first.factory() as uow:
        result = await uow.run_sync(lambda db: _verify(db, first))
        assert result.provider_call_id == first.call_id
        await uow.rollback()


@pytest.mark.asyncio
async def test_normal_pricing_missing_reserved_field_stays_quarantined(source_case):
    case = await source_case()
    async with case.factory() as uow:

        def check(db):
            row = dict(db.exec_driver_sql("SELECT * FROM budget_reservations").mappings().one())
            del row["reserved_micros_sgd"]
            with pytest.raises(BudgetEvidenceQuarantined):
                case.evidence.require_pricing_snapshot(row)

        await uow.run_sync(check)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "stage,outcome,table,column,value",
    [
        ("not_claimed", "started", "budget_reservations", "transport_phase", "claim_begun"),
        ("claim_begun", "started", "provider_calls", "outcome", "succeeded"),
        ("marked_sent", "started", "budget_reservations", "state", "reserved"),
        ("finished", "succeeded", "provider_calls", "provider_usage_json", None),
        ("released_zero", "cancelled", "budget_reservations", "reconciled_at", None),
        ("released_one", "cancelled", "provider_calls", "outcome", "ambiguous"),
        ("deny_hard_limit", "started", "budget_reservations", "pricing_commitment_hmac_b64", None),
        (
            "deny_unknown_price",
            "started",
            "budget_reservations",
            "pricing_commitment_key_id",
            "partial-key",
        ),
        (
            "deny_cloud_egress_frozen",
            "started",
            "budget_reservations",
            "reconciled_at",
            "2026-08-27T01:02:03.000004Z",
        ),
        ("settled", "failed", "cost_ledger", "usage_json", "{}"),
        ("settled", "cancelled", "cost_ledger", "conservative_estimate_used", 0),
        ("settled", "ambiguous", "cost_ledger", "provider_usage_receipt_key_id", "fabricated-key"),
    ],
)
async def test_other_state_contradictions_are_closed(
    source_case, stage, outcome, table, column, value
):
    case = await source_case(stage, outcome)
    async with case.factory() as uow:

        def check(db):
            _corruptible_source_copy(db, table)
            db.exec_driver_sql(f"UPDATE {table} SET {column}=?", (value,))
            before = _snapshot(db)
            with pytest.raises(SearchSourceVerificationError):
                _verify(db, case)
            assert _snapshot(db) == before

        await uow.run_sync(check)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("amount", [0, -1, 1_000_000_000_001, True, 57_001])
async def test_denied_quote_recomputes_signed_amount_and_bounds(source_case, amount):
    case = await source_case("deny_hard_limit")
    async with case.factory() as uow:

        def check(db):
            _corruptible_source_copy(db, "budget_reservations")
            row = db.exec_driver_sql("SELECT * FROM budget_reservations").mappings().one()
            quote = case.evidence.require_denied_hard_limit_pricing_snapshot(row)
            signed = case.evidence.issue_pricing_snapshot(
                case.request, replace(quote, amount_micros_sgd=amount)
            )
            db.exec_driver_sql(
                "UPDATE budget_reservations SET price_snapshot_json=?, "
                "pricing_commitment_key_id=?, pricing_commitment_hmac_b64=?",
                (signed.canonical_json, signed.commitment.key_id, signed.commitment.value_b64),
            )
            before = _snapshot(db)
            with pytest.raises(SearchSourceVerificationError):
                _verify(db, case)
            assert _snapshot(db) == before

        await uow.run_sync(check)
        await uow.rollback()


@pytest.mark.asyncio
async def test_recorded_hard_cap_flag_is_not_recomputed(source_case):
    case = await source_case()
    async with case.factory() as uow:

        def check(db):
            _corruptible_source_copy(db, "cost_ledger")
            db.exec_driver_sql("UPDATE cost_ledger SET hard_cap_exceeded=1")
            before = _snapshot(db)
            result = _verify(db, case)
            assert result.reservation_state == "settled"
            assert _snapshot(db) == before

        await uow.run_sync(check)
        await uow.rollback()
