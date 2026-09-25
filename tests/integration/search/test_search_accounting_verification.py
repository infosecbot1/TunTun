from __future__ import annotations

from contextlib import asynccontextmanager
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
from tuntun_contracts.search import SearchRouteAuthorization, WebModeDecision
from tuntun_core.services.budget.evidence import BudgetEvidenceQuarantined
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
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch

from tests.fixtures.search_status_owned import _cursor, _owner
from tests.integration.search.test_search_receipts import (
    _accounting_snapshot,
    _draft,
    _store,
)
from tests.integration.search.test_search_route_persistence import route as route_fixture
from tests.integration.search.test_search_status_budget_writes import (
    _prepare as _prepare_reservation,
)
from tests.integration.search.test_search_status_budget_writes import (
    _ready,
    _reserve,
)
from tests.integration.search.test_search_status_budget_writes import database as search_database
from tests.integration.search.test_search_status_receipt_signing import (
    _assert_bound,
    _outcome,
    _record,
)
from tests.integration.search.test_search_status_receipt_signing import (
    _prepare as _prepare_receipt,
)
from tests.integration.search.test_search_status_route_writes import (
    _adapter,
    _persist,
)
from tests.integration.search.test_search_status_route_writes import (
    _seal as _seal_route,
)
from tests.integration.search.test_search_status_validation_transitions import (
    _attempt,
    _validation_sources,
)

__all__ = ["search_database"]

pytest_plugins = ("tests.fixtures.provider_egress",)


@pytest.mark.asyncio
@pytest.mark.parametrize("record_receipt", [False, True])
async def test_real_success_reopens_in_caller_uow_without_writes(source_case, record_receipt):
    case = await source_case(record_receipt=record_receipt)
    route, ledger, receipt = case.route, case.ledger, case.receipt
    async_uow_factory, route_clock, budget_evidence = case.factory, case.clock, case.evidence
    before = await _accounting_snapshot(async_uow_factory=async_uow_factory, route=route)
    sources_before = await _source_snapshot(case.factory)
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
    assert sources_before == await _source_snapshot(case.factory)


@pytest_asyncio.fixture
async def source_case(search_database, route_clock, catalog, budget_evidence):
    async_uow_factory = search_database.factory
    # This namespace observes the actual native factory; it does not wrap a UoW.
    database = search_database

    async def build(owner, stage, outcome, *, route_present, request_id):
        now = route_clock.now()
        guard = owner.guard
        await _ready(database, owner)
        request = BudgetReservationRequest(
            household_id=owner.record.admission.household_id,
            turn_id=owner.record.admission.turn_id,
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
        prepared, permit, _ = _prepare_reservation(owner, request)
        reservation = await _reserve(owner, prepared, permit)
        assert owner.originals[-1].transaction_outcome.state == "committed"
        assert owner.originals[-1].transaction_outcome.exit_complete
        assert _cursor(owner)[1] == 2
        case = SimpleNamespace(
            request=request,
            reservation=reservation,
            route=None,
            guard=guard,
            call_id=None,
            factory=async_uow_factory,
            clock=route_clock,
            evidence=budget_evidence,
            owner=owner,
            database=database,
            receipt=None,
            ledger=None,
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
            subject_id=owner.subject.subject_id,
            subject_authority_generation=owner.subject.subject_authority_generation,
            turn_id=request.turn_id,
            session_id=owner.record.admission.context_session_id,
            budget_reservation_id=reservation.reservation_id,
            pricing_version=reservation.pricing_version,
            issued_at=now,
            expires_at=now + timedelta(seconds=30),
            idempotency_key=uuid4(),
        )
        route = SearchRouteAuthorization.model_validate(values)
        routes = SqlSearchRouteAuthorizations()
        if route_present:
            route_permit = _seal_route(owner, route)
            adapter, originals = _adapter(database, owner)
            try:
                await _persist(adapter, owner, route, route_permit)
            finally:
                owner.originals.extend(originals)
            assert originals[-1].transaction_outcome.state == "committed"
            assert originals[-1].transaction_outcome.exit_complete
            assert _cursor(owner)[1] == 3
            case.route = route
            plan = ControlledSearchPlannedBranch(
                decision=WebModeDecision(
                    schema_version="1.0",
                    cloud_state="ONLINE_ALLOWED",
                    web_mode="controlled",
                    reason_code="accounting_repository_fixture",
                    reasoning_route_allowed=True,
                    search_authorization=route,
                ),
                route=route,
                request_intent="synthetic bounded accounting verification",
            )
            owner.handoff.publish_plan(owner.record, plan)
            assert owner.handoff.answer(route.turn_id, plan) is owner.record
            first = owner.handoff.status_mutation(
                owner.record, event="first_pass_entered", sources=_cursor(owner)[5]
            )
            await _attempt(database, owner, first, phase="first_pass", validation=False)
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
            async with async_uow_factory() as uow:
                row = await uow.run_sync(
                    lambda db: tuple(
                        db.exec_driver_sql(
                            "SELECT id,charged_micros_sgd FROM cost_ledger WHERE reservation_id=?",
                            (str(reservation.reservation_id),),
                        ).one()
                    )
                )
                await uow.rollback()
            case.ledger = SimpleNamespace(id=UUID(row[0]), charged_micros_sgd=row[1])
        return case

    @asynccontextmanager
    async def owned(stage="settled", outcome="succeeded", *, route_present=True, request_id=None):
        active_catalog = catalog
        if stage == "deny_unknown_price":
            active_catalog = replace(
                catalog, prices=tuple(p for p in catalog.prices if p.category != "web_search")
            )
        # Entered by the calling TEST TASK, never by this async fixture task.
        # Repository-level setup proves owned finance, not speaker/route policy.
        async with _owner(
            database,
            route_clock,
            active_catalog,
            budget_evidence,
            hard=0 if stage == "deny_hard_limit" else 150_000_000,
            soft=0 if stage == "deny_hard_limit" else 100_000_000,
        ) as owner:
            try:
                yield await build(
                    owner, stage, outcome, route_present=route_present, request_id=request_id
                )
            finally:
                # Native-resource/lifetime drainage only: no D completion,
                # current-slot deletion, fake cleanup or handoff.finish.
                for original in owner.originals:
                    await original.aclose()

    async def create(
        stage="settled",
        outcome="succeeded",
        *,
        route_present=True,
        request_id=None,
        record_receipt=False,
    ):
        async with owned(
            stage, outcome, route_present=route_present, request_id=request_id
        ) as case:
            if record_receipt:
                assert stage == "settled" and outcome == "succeeded" and route_present
                case.receipt = await _record_owned_receipt(case, _draft(case.route))
            # Only read evidence escapes the live owner; no store/permit/handoff.
            return SimpleNamespace(
                request=case.request,
                reservation=case.reservation,
                route=case.route,
                call_id=case.call_id,
                factory=case.factory,
                clock=case.clock,
                evidence=case.evidence,
                receipt=case.receipt,
                ledger=case.ledger,
            )

    create.owned = owned
    return create


def _owned_store(case):
    originals = []

    def factory():
        original = case.factory()
        originals.append(original)
        case.owner.originals.append(original)
        return original

    store = _store(
        factory,
        case.clock,
        case.evidence,
        status=case.owner.status,
        status_repository=case.owner.repository,
    )
    return store, originals


async def _record_owned_receipt(case, draft):
    owner = case.owner
    sources = await _validation_sources(case.database, owner, case.route)
    validation = owner.handoff.status_mutation(
        owner.record, event="validation_entered", sources=sources
    )
    await _attempt(case.database, owner, validation, phase="validating", validation=True)
    case.clock.advance(timedelta(seconds=1))
    store, originals = _owned_store(case)
    permit, prepared = await _prepare_receipt(owner, store, draft, sources, originals)
    receipt = await _record(store, owner, draft, permit)
    _outcome(owner, originals, permit, "committed")
    await _assert_bound(case.database, owner, permit, prepared, receipt)
    return receipt


async def _source_snapshot(factory):
    async with factory() as uow:
        result = await uow.run_sync(_snapshot)
        await uow.rollback()
    return result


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
            "search_status_coverage",
            "search_status_household",
            "search_status_current",
            "search_status_route_index",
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
    async with source_case.owned("settled", outcome) as case:
        owner = case.owner
        owner.handoff.check(owner.record)
        store, originals = _owned_store(case)
        async with case.factory() as uow:
            accounting = await uow.run_sync(lambda db: _verify(db, case))
            await uow.rollback()
        sources = replace(
            _cursor(owner)[5],
            provider_call_id=accounting.provider_call_id,
            cost_ledger_id=accounting.cost_ledger_id,
        )
        assert accounting.reservation_state == "settled"
        assert accounting.provider_call_outcome == outcome
        assert sources.provider_call_id is not None and sources.cost_ledger_id is not None
        before = await _source_snapshot(case.factory)
        fence = _cursor(owner)
        # Unsuccessful sources cannot reach a validation/receipt permit.
        # The real preparer rejects source proof, not a missing constructor/owner.
        with pytest.raises(PermissionError, match="accounting_unavailable") as caught:
            await store._prepare_input(_draft(case.route), validation_sources=sources)
        assert type(caught.value) is SearchSourceVerificationError
        assert originals[-1].transaction_outcome.state == "rolled_back"
        assert originals[-1].transaction_outcome.exit_complete
        assert _cursor(owner) == fence
        assert before == await _source_snapshot(case.factory)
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
    case = await source_case(record_receipt=True)
    receipt = case.receipt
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
    case = await source_case(record_receipt=True)
    receipt = case.receipt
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
    async with source_case.owned() as case:
        draft = _draft(case.route)
        draft = replace(
            draft,
            excerpts=(),
            answer=draft.answer.model_copy(update={"citation_ids": ()}),
            decision_code="no_accepted_public_sources",
        )
        receipt = await _record_owned_receipt(case, draft)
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
    case = await source_case(record_receipt=True)
    receipt = case.receipt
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
