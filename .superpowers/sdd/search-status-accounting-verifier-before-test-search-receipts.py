from __future__ import annotations

import inspect
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.budget import (
    BudgetReservationRequest,
    BudgetSettlementRequest,
    WebSearchUsageUnits,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import (
    NormalizedSearchExcerpt,
    SearchAnswer,
    SearchRouteAuthorization,
)
from tuntun_core.adapters.sqlcipher.identity_repositories import SqlProviderCallsRevocationPort
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.search.receipts import (
    ControlledSearchReceiptStore,
    SearchReceiptConflict,
    SearchReceiptDraft,
)
from tuntun_core.services.search.route_authorization import (
    SearchActiveTaskRegistry,
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteRevocationWorker,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)

from tests.integration.search.test_search_route_persistence import route as route_fixture

pytest_plugins = ("tests.fixtures.provider_egress",)

_RECEIPT_ROOT = b"s" * 32
_RECEIPT_KEY = "search-receipt-v1"
_EXCERPT_SENTINEL = "PRIVATE EXCERPT SENTINEL"
_ANSWER_SENTINEL = "PRIVATE ANSWER SENTINEL"


def _excerpt(route: SearchRouteAuthorization) -> NormalizedSearchExcerpt:
    observed_at = route.issued_at
    return NormalizedSearchExcerpt(
        schema_version="1.0",
        citation_id="citation-token-0001",
        source_commitment=commit_private(
            b"u" * 32,
            "search-source-v1",
            "search.source.url",
            b"https://public.invalid/source",
        ),
        domain_commitment=commit_private(
            b"u" * 32,
            "search-source-v1",
            "search.source.domain",
            b"public.invalid",
        ),
        normalized_text=_EXCERPT_SENTINEL,
        observed_at=observed_at,
        valid_until=observed_at + timedelta(minutes=10),
    )


def _draft(route: SearchRouteAuthorization) -> SearchReceiptDraft:
    return SearchReceiptDraft(
        route=route,
        excerpts=(_excerpt(route),),
        answer=SearchAnswer(
            schema_version="1.0",
            answer_text=_ANSWER_SENTINEL,
            citation_ids=("citation-token-0001",),
        ),
        decision_code="answered_with_citations",
        first_pass_response_commitment=commit_private(
            b"p" * 32,
            "search-response-v1",
            "provider.response.web_search",
            b"bounded synthetic first pass",
        ),
    )


async def _settled_route(
    *,
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    settle: bool = True,
    budget_guard: BudgetGuard | None = None,
) -> tuple[SearchRouteAuthorization, SimpleNamespace | None]:
    now = route_clock.now()
    request_id = uuid4()
    attempt_id = uuid4()
    household_id = uuid4()
    turn_id = uuid4()
    guard = (
        BudgetGuard(
            async_uow_factory,
            route_clock,
            catalog,
            provider_reviews,
            budget_evidence,
            hard_limit=150_000_000,
            soft_limit=100_000_000,
        )
        if budget_guard is None
        else budget_guard
    )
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
        {
            "route_authorization_id": uuid4(),
            "request_id": request_id,
            "attempt_id": attempt_id,
            "household_id": household_id,
            "subject_id": uuid4(),
            "session_id": uuid4(),
            "turn_id": turn_id,
            "consent_receipt_id": uuid4(),
            "budget_reservation_id": reservation.reservation_id,
            "idempotency_key": uuid4(),
            "pricing_version": reservation.pricing_version,
            "request_commitment": commit_private(
                b"r" * 32,
                "search-request-v1",
                "provider.request.web_search",
                canonical_mapping_bytes({"synthetic": "bounded"}),
            ),
            "issued_at": now,
            "expires_at": now + timedelta(seconds=30),
        }
    )
    route = SearchRouteAuthorization.model_validate(values)
    routes = SqlSearchRouteAuthorizations()
    async with async_uow_factory() as uow:
        await routes.persist_issued_in_uow(uow, route)
        _, claim = await routes.consume_for_adapter_in_uow(
            uow,
            route.route_authorization_id,
            now,
        )
        await uow.commit()

    await guard.mark_sent(route.budget_reservation_id, route.attempt_id)
    calls = ProviderCallRepository(
        async_uow_factory,
        route_clock,
        RedactionReceiptRepository(async_uow_factory, route_clock),
        evidence=budget_evidence,
    )
    await calls.mark_network_invocation_starting(claim.provider_call_id)
    usage_receipt = budget_evidence.attest_provider_usage(
        call_id=claim.provider_call_id,
        route=route,
        category="web_search",
        accounting_basis="provider_reported_exact",
        billable_usage=WebSearchUsageUnits(
            category="web_search",
            input_tokens=11,
            output_tokens=7,
            web_search_calls=1,
        ),
        provider_response_identifier="resp_search_receipt_1",
    )
    await calls.finish(claim.provider_call_id, "succeeded", route, usage_receipt)
    if settle:
        await guard.settle(
            BudgetSettlementRequest(
                reservation_id=route.budget_reservation_id,
                attempt_id=route.attempt_id,
            )
        )

    async with async_uow_factory() as uow:
        row = await uow.run_sync(
            lambda db: tuple(
                db.exec_driver_sql(
                    "SELECT id,charged_micros_sgd FROM cost_ledger WHERE reservation_id=?",
                    (str(route.budget_reservation_id),),
                ).fetchone()
                or ()
            )
        )
        await uow.rollback()
    if not settle:
        assert row == ()
        return route, None
    assert row
    return route, SimpleNamespace(id=UUID(str(row[0])), charged_micros_sgd=int(row[1]))


def _store(async_uow_factory, route_clock, budget_evidence) -> ControlledSearchReceiptStore:
    return ControlledSearchReceiptStore(
        uow_factory=async_uow_factory,
        routes=SqlSearchRouteAuthorizations(),
        clock=route_clock,
        budget_evidence=budget_evidence,
        commitment_root=_RECEIPT_ROOT,
        commitment_key_id=_RECEIPT_KEY,
    )


async def _accounting_snapshot(
    *,
    async_uow_factory,
    route: SearchRouteAuthorization,
) -> dict[str, dict[str, object]]:
    async with async_uow_factory() as uow:
        snapshot = await uow.run_sync(
            lambda db: {
                "budget_reservation": dict(
                    db.exec_driver_sql(
                        "SELECT * FROM budget_reservations WHERE id=? AND attempt_id=?",
                        (str(route.budget_reservation_id), str(route.attempt_id)),
                    )
                    .mappings()
                    .one()
                ),
                "provider_call": dict(
                    db.exec_driver_sql(
                        "SELECT * FROM provider_calls "
                        "WHERE budget_reservation_id=? AND attempt_id=?",
                        (str(route.budget_reservation_id), str(route.attempt_id)),
                    )
                    .mappings()
                    .one()
                ),
                "cost_ledger": dict(
                    db.exec_driver_sql(
                        "SELECT * FROM cost_ledger WHERE reservation_id=?",
                        (str(route.budget_reservation_id),),
                    )
                    .mappings()
                    .one()
                ),
            }
        )
        await uow.rollback()
    return snapshot


@pytest.mark.asyncio
async def test_receipt_reopens_real_settlement_and_persists_only_commitments(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    route, ledger = await _settled_route(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    assert ledger is not None
    store = _store(async_uow_factory, route_clock, budget_evidence)

    receipt = await store.record(_draft(route))

    assert receipt.route_authorization_ids == (route.route_authorization_id,)
    assert receipt.budget_reservation_ids == (route.budget_reservation_id,)
    assert receipt.budget_settlement_ids == (ledger.id,)
    assert receipt.actual_cost_micro_sgd == ledger.charged_micros_sgd
    assert receipt.request_commitment == route.request_commitment
    assert receipt.source_count == receipt.citation_count == receipt.pass_count == 1
    assert await store.load_for_turn(route.turn_id) == receipt

    async with async_uow_factory() as uow:
        persisted = await uow.run_sync(
            lambda db: db.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (store.key_for_turn(route.turn_id),),
            ).scalar_one()
        )
        await uow.rollback()
    assert _EXCERPT_SENTINEL not in persisted
    assert _ANSWER_SENTINEL not in persisted
    assert "https://public.invalid/source" not in persisted
    assert "query_fragment" not in persisted
    assert "normalized_text" not in persisted
    assert "answer_text" not in persisted


@pytest.mark.asyncio
async def test_receipt_retry_is_idempotent_but_changed_result_conflicts(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    route, _ = await _settled_route(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    store = _store(async_uow_factory, route_clock, budget_evidence)
    original = _draft(route)

    first = await store.record(original)
    assert await store.record(original) == first

    changed = replace(
        original,
        answer=original.answer.model_copy(update={"answer_text": "different transient answer"}),
    )
    with pytest.raises(SearchReceiptConflict, match="search_receipt_conflict"):
        await store.record(changed)

    changed_first_pass = replace(
        original,
        first_pass_response_commitment=commit_private(
            b"p" * 32,
            "search-response-v1",
            "provider.response.web_search",
            b"different bounded first pass",
        ),
    )
    with pytest.raises(SearchReceiptConflict, match="search_receipt_conflict"):
        await store.record(changed_first_pass)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "decision_code",
    ("answered_with_citations", "no_accepted_public_sources"),
)
async def test_completed_receipt_survives_ordinary_turn_close(
    decision_code,
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    guard = BudgetGuard(
        async_uow_factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    outbox = SearchRouteRevocationOutbox(async_uow_factory)
    effects = SearchRouteRevocationEffects(outbox)
    worker = SearchRouteRevocationWorker(
        outbox,
        SearchActiveTaskRegistry(),
        SqlProviderCallsRevocationPort(async_uow_factory, route_clock.now, guard),
        route_clock,
    )
    async_uow_factory.register_commit_signal("search_route_revocation", worker)
    route, ledger = await _settled_route(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        budget_guard=guard,
    )
    assert ledger is not None
    draft = _draft(route)
    if decision_code == "no_accepted_public_sources":
        draft = replace(
            draft,
            excerpts=(),
            answer=SearchAnswer(
                schema_version="1.0",
                answer_text="No accepted public sources were available.",
                citation_ids=(),
            ),
            decision_code=decision_code,
        )
    routes = SqlSearchRouteAuthorizations()
    store = _store(async_uow_factory, route_clock, budget_evidence)
    receipt = await store.record(draft)

    async with async_uow_factory() as uow:
        assert await routes.require_issued_in_uow(uow, route.route_authorization_id) == route
        await uow.rollback()
    accounting_before = await _accounting_snapshot(
        async_uow_factory=async_uow_factory,
        route=route,
    )
    assert accounting_before["cost_ledger"]["id"] == str(ledger.id)
    assert accounting_before["cost_ledger"]["charged_micros_sgd"] == ledger.charged_micros_sgd
    assert await store.load_for_turn(route.turn_id) == receipt

    lifecycle = SearchRouteTurnLifecycle(
        uow_factory=async_uow_factory,
        revocation_effects=effects,
        clock=route_clock.now,
        event_id_factory=lambda: UUID(int=8675309),
    )
    await lifecycle.close_turn(turn_id=route.turn_id, reason="cancel")

    assert await store.load_for_turn(route.turn_id) == receipt
    accounting_after = await _accounting_snapshot(
        async_uow_factory=async_uow_factory,
        route=route,
    )
    assert accounting_after == accounting_before
    async with async_uow_factory() as uow:
        assert await routes.require_issued_in_uow(uow, route.route_authorization_id) == route
        await uow.rollback()
    assert await store.record(draft) == receipt


@pytest.mark.asyncio
async def test_receipt_rejects_forged_unknown_and_unsettled_routes(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    route, _ = await _settled_route(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    store = _store(async_uow_factory, route_clock, budget_evidence)
    forged = route.model_copy(update={"provider_review_version": "forged-review-v9"})
    with pytest.raises(PermissionError, match="search_receipt_route_binding"):
        await store.record(_draft(forged))

    forged_mode = route.model_copy(update={"experimental_parent_capability_id": uuid4()})
    with pytest.raises(PermissionError, match="search_receipt_route_binding"):
        await store.record(_draft(forged_mode))

    missing = route.model_copy(
        update={
            "route_authorization_id": uuid4(),
            "budget_reservation_id": uuid4(),
            "idempotency_key": uuid4(),
        }
    )
    with pytest.raises(PermissionError, match="unknown_search_route_authorization"):
        await store.record(_draft(missing))

    unsettled, ledger = await _settled_route(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        settle=False,
    )
    assert ledger is None
    with pytest.raises(PermissionError, match="search_receipt_terminal_settlement"):
        await store.record(_draft(unsettled))


@pytest.mark.asyncio
async def test_receipt_rejects_expired_transient_excerpts(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    route, _ = await _settled_route(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    route_clock.advance(timedelta(minutes=11))

    with pytest.raises(PermissionError, match="search_receipt_excerpt_expired"):
        await _store(async_uow_factory, route_clock, budget_evidence).record(_draft(route))


@pytest.mark.asyncio
async def test_receipt_enforces_decision_source_and_usage_evidence_bindings(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    route, _ = await _settled_route(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    store = _store(async_uow_factory, route_clock, budget_evidence)
    draft = _draft(route)

    with pytest.raises(PermissionError, match="search_receipt_decision_binding"):
        await store.record(replace(draft, decision_code="no_accepted_public_sources"))

    duplicate_source = _excerpt(route).model_copy(update={"citation_id": "citation-token-0002"})
    with pytest.raises(PermissionError, match="search_receipt_duplicate_source"):
        await store.record(replace(draft, excerpts=(_excerpt(route), duplicate_source)))

    async with async_uow_factory() as uow:
        await uow.run_sync(
            lambda db: (
                db.exec_driver_sql(
                    "UPDATE provider_calls SET provider_usage_json=NULL,"
                    "provider_usage_receipt_key_id=NULL,provider_usage_receipt_hmac_b64=NULL "
                    "WHERE budget_reservation_id=?",
                    (str(route.budget_reservation_id),),
                ).rowcount
            )
        )
        await uow.commit()
    with pytest.raises(PermissionError, match="search_receipt_terminal_settlement"):
        await store.record(draft)


@pytest.mark.asyncio
async def test_receipt_rejects_matching_forged_terminal_usage_evidence(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    route, _ = await _settled_route(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    store = _store(async_uow_factory, route_clock, budget_evidence)
    bogus_receipt = ("{}", "bogus-key", "bogus-hmac")

    async with async_uow_factory() as uow:
        rowcounts = await uow.run_sync(
            lambda db: (
                db.exec_driver_sql(
                    "UPDATE provider_calls SET provider_usage_json=?,"
                    "provider_usage_receipt_key_id=?,provider_usage_receipt_hmac_b64=? "
                    "WHERE budget_reservation_id=?",
                    (*bogus_receipt, str(route.budget_reservation_id)),
                ).rowcount,
                db.exec_driver_sql(
                    "UPDATE cost_ledger SET provider_usage_receipt_json=?,"
                    "provider_usage_receipt_key_id=?,provider_usage_receipt_hmac_b64=? "
                    "WHERE reservation_id=?",
                    (*bogus_receipt, str(route.budget_reservation_id)),
                ).rowcount,
            )
        )
        await uow.commit()
    assert rowcounts == (1, 1)

    with pytest.raises(PermissionError, match="search_receipt_terminal_settlement"):
        await store.record(_draft(route))


@pytest.mark.asyncio
async def test_receipt_records_zero_source_limitation_without_private_bodies(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    route, _ = await _settled_route(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    draft = replace(
        _draft(route),
        excerpts=(),
        answer=SearchAnswer(
            schema_version="1.0",
            answer_text="No accepted public sources were available.",
            citation_ids=(),
        ),
        decision_code="no_accepted_public_sources",
    )

    receipt = await _store(async_uow_factory, route_clock, budget_evidence).record(draft)

    assert receipt.source_count == receipt.citation_count == 0
    assert receipt.decision_code == "no_accepted_public_sources"


def test_receipt_writer_has_no_caller_supplied_settlement_or_cost_seam() -> None:
    assert tuple(inspect.signature(ControlledSearchReceiptStore.record).parameters) == (
        "self",
        "draft",
    )
    assert {
        "budget_settlement_ids",
        "actual_cost_micro_sgd",
        "source_set_commitment",
        "result_commitment",
    }.isdisjoint(SearchReceiptDraft.__dataclass_fields__)
