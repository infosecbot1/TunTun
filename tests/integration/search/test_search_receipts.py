from __future__ import annotations

import inspect
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import DBAPIError
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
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
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.search.receipts import (
    ControlledSearchReceiptStore,
    SearchReceiptDraft,
)
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_route_persistence import route as route_fixture
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)
from tests.integration.search.test_search_status_receipt_integrity import _observe_no_reentry
from tests.integration.search.test_search_status_receipt_signing import (
    _assert_bound,
    _lose_after_native_exit,
    _LostDelivery,
    _observe_boundaries,
    _outcome,
    _prepare,
    _record,
    _resume,
    _sql_failure_after_insert,
)
from tests.integration.search.test_search_status_route_writes import _sql, _writes
from tests.integration.search.test_search_status_validation_transitions import _advance_accounting

pytest_plugins = ("tests.fixtures.provider_egress",)
__all__ = ["database", "route_clock"]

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


def _store(
    async_uow_factory,
    route_clock,
    budget_evidence,
    *,
    status,
    status_repository,
) -> ControlledSearchReceiptStore:
    return ControlledSearchReceiptStore(
        uow_factory=async_uow_factory,
        routes=SqlSearchRouteAuthorizations(),
        clock=route_clock,
        budget_evidence=budget_evidence,
        commitment_root=_RECEIPT_ROOT,
        commitment_key_id=_RECEIPT_KEY,
        status=status,
        status_repository=status_repository,
    )


@asynccontextmanager
async def _owned_receipt_case(database, clock, catalog, evidence, *, path="preparation"):
    # Local import avoids cycles through the shared fixture's caller modules.
    from tests.integration.search.test_search_status_answer_shells import _case

    async with _case(database, clock, catalog, evidence, path, subject_mode="captured") as fixture:
        # Retain the actual native factory, graph, signer and validation sources;
        # only this module's original receipt signing configuration differs.
        fixture.receipts = _store(
            fixture.receipts._uow_factory,
            clock,
            evidence,
            status=fixture.bridge._worker_facet(),
            status_repository=fixture.repository,
        )
        fixture.orchestrator._receipts = fixture.receipts
        if path == "preparation":
            clock.advance(timedelta(seconds=1))
        yield fixture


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
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async with _owned_receipt_case(database, route_clock, catalog, budget_evidence) as f:
        route, store = f.route, f.receipts
        accounting = await _accounting_snapshot(async_uow_factory=database.factory, route=route)
        ledger = accounting["cost_ledger"]
        draft = _draft(route)
        permit, prepared = await _prepare(f, store, draft, f.sources, f.originals)
        receipt = await _record(store, f, draft, permit)
        _outcome(f, f.originals, permit, "committed")
        await _assert_bound(database, f, permit, prepared, receipt)

        assert receipt.route_authorization_ids == (route.route_authorization_id,)
        assert receipt.budget_reservation_ids == (route.budget_reservation_id,)
        assert receipt.budget_settlement_ids == (UUID(ledger["id"]),)
        assert receipt.actual_cost_micro_sgd == ledger["charged_micros_sgd"]
        assert receipt.request_commitment == route.request_commitment
        assert receipt.source_count == receipt.citation_count == receipt.pass_count == 1
        assert await store.load_for_turn(route.turn_id) == receipt

        async with database.factory() as uow:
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
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
) -> None:
    async with _owned_receipt_case(database, route_clock, catalog, budget_evidence) as f:
        route, store = f.route, f.receipts
        original = _draft(route)
        permit, prepared = await _prepare(f, store, original, f.sources, f.originals)
        sealed = permit._receipt_input
        before, prior = await _snapshot(database), _cursor(f)
        with (
            _sql_failure_after_insert(
                database, route.turn_id, prepared.expected_receipt
            ) as inserted,
            pytest.raises(DBAPIError),
        ):
            await _record(store, f, original, permit)
        assert inserted == [canonical_bytes(prepared.expected_receipt).decode()]
        _outcome(f, f.originals, permit, "rolled_back")
        assert await _snapshot(database) == before and _cursor(f) == prior

        # A genuine affirmative rollback, not source absence, permits this
        # same-owner continuation. Lose delivery only after real commit/exit.
        route_clock.advance(timedelta(minutes=11))
        with (
            _observe_boundaries(monkeypatch, f.originals) as calls,
            _observe_no_reentry(monkeypatch, f) as effects,
            _lose_after_native_exit(monkeypatch, f.originals) as lost,
            pytest.raises(_LostDelivery),
        ):
            await _resume(store, f)
        assert lost == [f.originals[-1]]
        _outcome(f, f.originals, permit, "committed")
        assert calls["prepare"] == calls["clock"] == []
        assert calls["ack"] == ["committed"]
        assert effects["provider"] == effects["reasoner"] == []
        assert len(effects["retry"]) == len(effects["receipt_bind"]) == 1
        first = await store.load_for_turn(route.turn_id)
        assert canonical_bytes(first) == canonical_bytes(prepared.expected_receipt)
        await _assert_bound(database, f, permit, prepared, first)

        before, prior = await _snapshot(database), _cursor(f)
        for _ in range(2):
            count = len(f.originals)
            with (
                _sql(database) as sql,
                _observe_boundaries(monkeypatch, f.originals) as calls,
                _observe_no_reentry(monkeypatch, f) as effects,
            ):
                assert await _resume(store, f) == first
            assert _writes(sql) == []
            assert calls["prepare"] == calls["clock"] == []
            assert calls["claim"] == calls["bind"] == calls["ack"] == []
            assert all(values == [] for values in effects.values())
            assert len(f.originals) == count + 1
            assert f.originals[-1].transaction_outcome.state == "rolled_back"
            assert f.originals[-1].transaction_outcome.exit_complete
            assert calls["lookup"][0] == ((permit, "committed"), count, True)
            assert calls["lookup"][-1] == ((permit, "committed"), count + 1, True)
            assert await _snapshot(database) == before and _cursor(f) == prior

        changed = replace(
            original,
            answer=original.answer.model_copy(update={"answer_text": "different transient answer"}),
        )
        changed_first_pass = replace(
            original,
            first_pass_response_commitment=commit_private(
                b"p" * 32,
                "search-response-v1",
                "provider.response.web_search",
                b"different bounded first pass",
            ),
        )
        for replacement in (changed, changed_first_pass):
            count = len(f.originals)
            with (
                _sql(database) as sql,
                pytest.raises(PermissionError, match="^search_receipt_draft_binding$"),
            ):
                await _record(store, f, replacement, permit)
            assert _writes(sql) == [] and len(f.originals) == count
            assert await _snapshot(database) == before and _cursor(f) == prior
        assert permit._receipt_input == sealed
        assert canonical_bytes(first) == canonical_bytes(prepared.expected_receipt)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "decision_code",
    ("answered_with_citations", "no_accepted_public_sources"),
)
async def test_completed_receipt_survives_ordinary_turn_close(
    decision_code,
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async with _owned_receipt_case(database, route_clock, catalog, budget_evidence) as f:
        route, store = f.route, f.receipts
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
        permit, prepared = await _prepare(f, store, draft, f.sources, f.originals)
        receipt = await _record(store, f, draft, permit)
        _outcome(f, f.originals, permit, "committed")
        await _assert_bound(database, f, permit, prepared, receipt)
        routes = f.routes
        async with database.factory() as uow:
            assert await routes.require_issued_in_uow(uow, route.route_authorization_id) == route
            await uow.rollback()
        accounting_before = await _accounting_snapshot(
            async_uow_factory=database.factory,
            route=route,
        )
        assert accounting_before["cost_ledger"]["id"] == str(
            prepared.expected_receipt.budget_settlement_ids[0]
        )
        assert (
            accounting_before["cost_ledger"]["charged_micros_sgd"] == receipt.actual_cost_micro_sgd
        )
        assert await store.load_for_turn(route.turn_id) == receipt

        identity = f.identity_container
        assert identity.uow_factory is database.factory
        assert identity.budget_guard is f.guard
        outbox = identity.search_route_revocation_outbox
        effects = SearchRouteRevocationEffects(outbox)
        worker = identity.search_route_revocation_worker
        assert database.factory._commit_signals["search_route_revocation"] is worker
        lifecycle = SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=effects,
            clock=route_clock.now,
            event_id_factory=lambda: UUID(int=8675309),
        )
        # Install actual resource cleanup on the EXISTING graph and owner.
        f.workflow._route_lifecycle = lifecycle
        f.handoff.routes = lifecycle
        assert f.record.phase == "ANSWERING" and f.record.plan is None
        assert f.record.status.attempt is None
        assert accounting_before["provider_call"]["outcome"] == "succeeded"
        assert accounting_before["provider_call"]["transport_phase"] == "finished"
        assert all(original.transaction_outcome.exit_complete for original in f.originals)
        assert await outbox.pending_count() == 0
        # All producer calls/worker originals above were awaited and exited.
        # Publish genuine body quiescence; this does not mint successful cleanup.
        assert f.record.lease is not None and f.record.producer_quiescent is not None
        f.record.lease.suspend_body()
        f.handoff.status._suspend(f.record.status)
        f.record.producer_quiescent.set_result(None)
        try:
            # Successful ordinary close is still required. Current missing D
            # completion may raise search_status_pending_recovery: do not hide it.
            await f.workflow.close_turn(route.turn_id, "cancel")
        finally:
            # Keep every original resource-preservation assertion visible even
            # if durable D completion fails; the close exception still propagates.
            assert await store.load_for_turn(route.turn_id) == receipt
            accounting_after = await _accounting_snapshot(
                async_uow_factory=database.factory,
                route=route,
            )
            assert accounting_after == accounting_before
            async with database.factory() as uow:
                assert (
                    await routes.require_issued_in_uow(uow, route.route_authorization_id) == route
                )
                await uow.rollback()
        # Historical source survives close, but a retired owner cannot write or
        # continue a receipt. Implicit post-close record/equality adoption is gone.
        with pytest.raises(PermissionError):
            await _resume(store, f)
        assert await store.load_for_turn(route.turn_id) == receipt
        assert f.record.phase == "CLOSED" and f.record.lease is None
        slot = f.record.status
        assert slot.retired and slot.finish_attempted
        assert slot.cursor is slot.start is slot.finish_permit is slot.finish_owner_ref is None
        assert slot.attempt is slot.body_task is slot.acknowledged is None
        assert slot.route_removal is slot.route_removal_ack is None
        assert slot.acknowledgment == "committed"

        async with database.factory() as original:
            rows = await original.run_sync(
                lambda tx: (
                    tuple(
                        tx.exec_driver_sql(
                            "SELECT phase,revision,validation_entered,cleanup_complete,"
                            "context_session_id,receipt_id FROM search_status_current "
                            "WHERE household_id=? AND turn_id=?",
                            (route.household_id.bytes, route.turn_id.bytes),
                        ).one()
                    ),
                    tuple(
                        tx.exec_driver_sql(
                            "SELECT phase,revision,validation_entered,receipt_id "
                            "FROM search_status_route_index WHERE household_id=? AND turn_id=?",
                            (route.household_id.bytes, route.turn_id.bytes),
                        ).one()
                    ),
                )
            )
            await original.rollback()
        assert original.terminal_release_complete
        assert original.transaction_outcome.exit_complete
        assert original.transaction_outcome.state == "rolled_back"
        expected_phase = "answered" if decision_code == "answered_with_citations" else "rejected"
        assert rows[0] == (expected_phase, 8, 1, 1, None, receipt.receipt_id.bytes)
        assert rows[1] == (expected_phase, 8, 1, receipt.receipt_id.bytes)


@pytest.mark.asyncio
async def test_receipt_rejects_forged_unknown_and_unsettled_routes(
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async with _owned_receipt_case(
        database,
        route_clock,
        catalog,
        budget_evidence,
        path="first_pass",
    ) as f:
        route, store = f.route, f.receipts
        f.fence = await f.workflow._enter_first_pass(f.record, route=route)
        await _advance_accounting(
            database,
            f,
            route,
            f.request.route_consumption,
            stage="finished_unsettled",
        )
        async with database.factory() as uow:
            count = await uow.run_sync(
                lambda db: db.exec_driver_sql(
                    "SELECT COUNT(*) FROM cost_ledger WHERE reservation_id=?",
                    (str(route.budget_reservation_id),),
                ).scalar_one()
            )
            await uow.rollback()
        assert count == 0
        before, prior = await _snapshot(database), _cursor(f)
        with pytest.raises(PermissionError, match="^accounting_unavailable$"):
            await store._prepare_input(_draft(route), validation_sources=prior[5])
        assert await _snapshot(database) == before and _cursor(f) == prior

        # Settle and validate this same graph through genuine producers, rather
        # than create an unrelated replacement owner to test the route negatives.
        await f.guard.settle(
            BudgetSettlementRequest(
                reservation_id=route.budget_reservation_id,
                attempt_id=route.attempt_id,
            )
        )
        f.sources = await f.orchestrator._validation_sources(route)
        await f.orchestrator._enter_validation(
            handoff=f.handoff,
            record=f.record,
            route=route,
            first_pass_key=f.fence[0],
            first_pass_revision=f.fence[1],
            validation_sources=f.sources,
        )
        forged = route.model_copy(update={"provider_review_version": "forged-review-v9"})
        forged_mode = route.model_copy(update={"experimental_parent_capability_id": uuid4()})
        missing = route.model_copy(
            update={
                "route_authorization_id": uuid4(),
                "budget_reservation_id": uuid4(),
                "idempotency_key": uuid4(),
            }
        )
        before, prior = await _snapshot(database), _cursor(f)
        for invalid, reason in (
            (forged, "search_receipt_route_binding"),
            (forged_mode, "search_receipt_route_binding"),
            (missing, "unknown_search_route_authorization"),
        ):
            with pytest.raises(PermissionError, match=reason):
                await _prepare(f, store, _draft(invalid), f.sources, f.originals)
            assert await _snapshot(database) == before and _cursor(f) == prior


@pytest.mark.asyncio
async def test_receipt_rejects_expired_transient_excerpts(
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async with _owned_receipt_case(database, route_clock, catalog, budget_evidence) as f:
        route_clock.advance(timedelta(minutes=11))
        before, prior = await _snapshot(database), _cursor(f)
        with pytest.raises(PermissionError, match="search_receipt_excerpt_expired"):
            await _prepare(f, f.receipts, _draft(f.route), f.sources, f.originals)
        assert await _snapshot(database) == before and _cursor(f) == prior


@pytest.mark.asyncio
async def test_receipt_enforces_decision_source_and_usage_evidence_bindings(
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async with _owned_receipt_case(database, route_clock, catalog, budget_evidence) as f:
        route, store = f.route, f.receipts
        draft = _draft(route)
        with pytest.raises(PermissionError, match="search_receipt_decision_binding"):
            await _prepare(
                f,
                store,
                replace(draft, decision_code="no_accepted_public_sources"),
                f.sources,
                f.originals,
            )
        duplicate_source = _excerpt(route).model_copy(update={"citation_id": "citation-token-0002"})
        with pytest.raises(PermissionError, match="search_receipt_duplicate_source"):
            await _prepare(
                f,
                store,
                replace(draft, excerpts=(_excerpt(route), duplicate_source)),
                f.sources,
                f.originals,
            )
        # Seal genuine finance first, then ensure the actual final write reopens
        # it and rejects the original missing-usage fault before any INSERT.
        permit, _ = await _prepare(f, store, draft, f.sources, f.originals)
        async with database.factory() as uow:
            rowcount = await uow.run_sync(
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
        assert rowcount == 1
        before, prior = await _snapshot(database), _cursor(f)
        with (
            _sql(database) as sql,
            pytest.raises(PermissionError, match="search_receipt_terminal_settlement"),
        ):
            await _record(store, f, draft, permit)
        _outcome(f, f.originals, permit, "rolled_back")
        assert _writes(sql) == []
        assert await _snapshot(database) == before and _cursor(f) == prior


@pytest.mark.asyncio
async def test_receipt_rejects_matching_forged_terminal_usage_evidence(
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async with _owned_receipt_case(database, route_clock, catalog, budget_evidence) as f:
        route, store = f.route, f.receipts
        draft = _draft(route)
        permit, _ = await _prepare(f, store, draft, f.sources, f.originals)
        bogus_receipt = ("{}", "bogus-key", "bogus-hmac")
        async with database.factory() as uow:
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
        before, prior = await _snapshot(database), _cursor(f)
        with (
            _sql(database) as sql,
            pytest.raises(PermissionError, match="search_receipt_terminal_settlement"),
        ):
            await _record(store, f, draft, permit)
        _outcome(f, f.originals, permit, "rolled_back")
        assert _writes(sql) == []
        assert await _snapshot(database) == before and _cursor(f) == prior


@pytest.mark.asyncio
async def test_receipt_records_zero_source_limitation_without_private_bodies(
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async with _owned_receipt_case(database, route_clock, catalog, budget_evidence) as f:
        draft = replace(
            _draft(f.route),
            excerpts=(),
            answer=SearchAnswer(
                schema_version="1.0",
                answer_text="No accepted public sources were available.",
                citation_ids=(),
            ),
            decision_code="no_accepted_public_sources",
        )
        permit, prepared = await _prepare(f, f.receipts, draft, f.sources, f.originals)
        receipt = await _record(f.receipts, f, draft, permit)
        _outcome(f, f.originals, permit, "committed")
        raw = await _assert_bound(database, f, permit, prepared, receipt)
        assert receipt.source_count == receipt.citation_count == 0
        assert receipt.decision_code == "no_accepted_public_sources"
        assert _EXCERPT_SENTINEL not in raw and _ANSWER_SENTINEL not in raw
        assert "normalized_text" not in raw and "answer_text" not in raw


def test_receipt_writer_has_no_caller_supplied_settlement_or_cost_seam() -> None:
    parameters = inspect.signature(ControlledSearchReceiptStore.record).parameters
    assert tuple(parameters) == ("self", "draft", "handoff", "record", "ownership")
    for name in ("handoff", "record", "ownership"):
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert parameters[name].default is inspect.Parameter.empty
    assert parameters["draft"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert parameters["draft"].default is inspect.Parameter.empty
    assert {
        "budget_settlement_ids",
        "actual_cost_micro_sgd",
        "source_set_commitment",
        "result_commitment",
    }.isdisjoint(SearchReceiptDraft.__dataclass_fields__)
