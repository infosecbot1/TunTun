from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.budget import WebSearchUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import (
    SanitizedSearchRequest,
    SearchRouteAuthorization,
    SearchRouteConsumptionClaim,
)
from tuntun_core.adapters.openai.search import build_openai_search_wire_request
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.gateway import ProviderGateway, ProviderUsageObservation
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.resilience import CircuitBreaker
from tuntun_core.services.search.consent_budget import SearchBudgetService
from tuntun_core.services.search.provider_execution import SearchProviderExecutionAuthority
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations

from tests.integration.search.test_search_route_persistence import route as route_fixture

pytest_plugins = ("tests.fixtures.provider_egress",)

_ROOT = b"s" * 32
_KEY_ID = "search-wire-v1"


class AllowDispatchPrerequisites:
    def __init__(self) -> None:
        self.checked: list[SearchRouteAuthorization] = []

    async def require_current_for_dispatch_in_uow(
        self,
        uow: Any,
        route: SearchRouteAuthorization,
        now: Any,
    ) -> None:
        del uow, now
        self.checked.append(route)


class RejectDispatchPrerequisites:
    async def require_current_for_dispatch_in_uow(
        self,
        uow: Any,
        route: SearchRouteAuthorization,
        now: Any,
    ) -> None:
        del uow, route, now
        raise PermissionError("search_route_privacy_generation_stale")


@dataclass(frozen=True, slots=True)
class PreparedSearch:
    authority: SearchProviderExecutionAuthority
    request: SanitizedSearchRequest
    route: SearchRouteAuthorization
    body: bytes
    calls: ProviderCallRepository
    guard: BudgetGuard
    uow_factory: Any
    prerequisites: Any


async def _prepare_search(
    *,
    async_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    prerequisites: Any | None = None,
) -> PreparedSearch:
    now = route_clock.now()
    request_id = uuid4()
    attempt_id = uuid4()
    household_id = uuid4()
    turn_id = uuid4()
    guard = BudgetGuard(
        async_uow_factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    reservation = await SearchBudgetService(guard).reserve_one_call(
        context=type(
            "SearchBudgetContext",
            (),
            {
                "household_id": household_id,
                "turn_id": turn_id,
                "request_id": request_id,
                "attempt_id": attempt_id,
                "month_key": singapore_month_key(now),
            },
        )(),
        input_token_ceiling=2_000,
        output_token_ceiling=1_000,
    )
    assert reservation.outcome in {"allow", "allow_soft_warning"}

    base = route_fixture().model_dump(mode="python")
    base.update(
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
                _ROOT,
                _KEY_ID,
                "provider.request.web_search",
                b"provisional",
            ),
            "issued_at": now,
            "expires_at": now + timedelta(seconds=30),
        }
    )
    provisional_route = SearchRouteAuthorization.model_validate(base)
    provisional_claim = SearchRouteConsumptionClaim(
        schema_version="1.0",
        route_authorization_id=provisional_route.route_authorization_id,
        consumption_receipt_id=uuid4(),
        provider_call_id=uuid4(),
        request_id=request_id,
        attempt_id=attempt_id,
        budget_reservation_id=reservation.reservation_id,
        mode="controlled",
        experimental_parent_capability_id=None,
        pass_number=1,
        consumed_at=now,
        expires_at=provisional_route.expires_at,
    )
    provisional_request = SanitizedSearchRequest(
        schema_version="1.0",
        turn_id=turn_id,
        query_fragment="current synthetic weather",
        locale="en",
        freshness_need="current",
        result_cap=8,
        mode="controlled",
        experimental_parent_capability_id=None,
        pass_number=1,
        route_authorization_id=provisional_route.route_authorization_id,
        route_consumption=provisional_claim,
    )
    _, body = build_openai_search_wire_request(provisional_request)
    base["request_commitment"] = commit_private(
        _ROOT,
        _KEY_ID,
        "provider.request.web_search",
        body,
    )
    route = SearchRouteAuthorization.model_validate(base)
    routes = SqlSearchRouteAuthorizations()
    async with async_uow_factory() as uow:
        await routes.persist_issued_in_uow(uow, route)
        _, claim = await routes.consume_for_adapter_in_uow(
            uow,
            route.route_authorization_id,
            now,
        )
        await uow.commit()
    request = provisional_request.model_copy(update={"route_consumption": claim})
    _, actual_body = build_openai_search_wire_request(request)
    assert actual_body == body

    calls = ProviderCallRepository(
        async_uow_factory,
        route_clock,
        RedactionReceiptRepository(async_uow_factory, route_clock),
        evidence=budget_evidence,
    )
    gateway = ProviderGateway(object(), guard, calls, budget_evidence, route_clock)
    dispatch_prerequisites = prerequisites or AllowDispatchPrerequisites()
    authority = SearchProviderExecutionAuthority(
        uow_factory=async_uow_factory,
        routes=routes,
        prerequisites=dispatch_prerequisites,
        budget=guard,
        gateway=gateway,
        budget_evidence=budget_evidence,
        clock=route_clock,
        commitment_root=_ROOT,
        provider_circuit_breaker=CircuitBreaker(
            clock=route_clock,
            transient_errors=(TimeoutError,),
            failure_threshold=2,
            recovery_timeout_seconds=30.0,
        ),
    )
    return PreparedSearch(
        authority=authority,
        request=request,
        route=route,
        body=body,
        calls=calls,
        guard=guard,
        uow_factory=async_uow_factory,
        prerequisites=dispatch_prerequisites,
    )


async def _provider_rows(case: PreparedSearch) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
    def load(db: Any) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
        reservation = db.exec_driver_sql(
            "SELECT state,transport_phase,reserved_micros_sgd,charged_micros_sgd "
            "FROM budget_reservations WHERE id=?",
            (str(case.route.budget_reservation_id),),
        ).fetchone()
        call = db.exec_driver_sql(
            "SELECT outcome,transport_phase,provider_usage_json FROM provider_calls WHERE id=?",
            (str(case.request.route_consumption.provider_call_id),),
        ).fetchone()
        if reservation is None or call is None:
            raise AssertionError("provider execution rows missing")
        return tuple(reservation), tuple(call)

    async with case.uow_factory() as uow:
        rows = await uow.run_sync(load)
        await uow.rollback()
    return rows


def _observe(_: dict[str, object]) -> ProviderUsageObservation:
    return ProviderUsageObservation(
        reported_usage=WebSearchUsageUnits(
            category="web_search",
            input_tokens=11,
            output_tokens=7,
            web_search_calls=1,
        ),
        provider_response_identifier="resp_search_authority_1",
    )


@pytest.mark.asyncio
async def test_execution_authority_binds_marks_sends_and_settles_exact_search(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _prepare_search(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    invoked = False

    async def invoke() -> dict[str, object]:
        nonlocal invoked
        invoked = True
        return {"id": "resp_search_authority_1"}

    result = await case.authority.execute(
        case.request,
        request_body=case.body,
        invoke=invoke,
        observe=_observe,
    )

    assert invoked is True
    assert result.value == {"id": "resp_search_authority_1"}
    assert type(result.provider_usage_receipt_id) is UUID
    assert case.prerequisites.checked == [case.route]
    reservation, call = await _provider_rows(case)
    assert reservation[0:2] == ("settled", "finished")
    assert reservation[3] is not None
    assert call[0:2] == ("succeeded", "finished")
    assert call[2] is not None


@pytest.mark.asyncio
async def test_execution_authority_releases_exact_claim_on_wire_commitment_mismatch(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _prepare_search(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )

    async def invoke() -> dict[str, object]:
        raise AssertionError("network invoked after commitment mismatch")

    with pytest.raises(PermissionError, match="search_wire_commitment_mismatch"):
        await case.authority.execute(
            case.request,
            request_body=canonical_mapping_bytes({"tampered": True}),
            invoke=invoke,
            observe=_observe,
        )

    reservation, call = await _provider_rows(case)
    assert reservation[0:2] == ("released", "finished")
    assert reservation[3] is None
    assert call[0:2] == ("cancelled", "finished")
    assert call[2] is None


@pytest.mark.asyncio
async def test_execution_authority_cancellation_after_send_settles_conservatively(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _prepare_search(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    started = asyncio.Event()

    async def invoke() -> dict[str, object]:
        started.set()
        await asyncio.Future()
        raise AssertionError("unreachable")

    task = asyncio.create_task(
        case.authority.execute(
            case.request,
            request_body=case.body,
            invoke=invoke,
            observe=_observe,
        )
    )
    await asyncio.wait_for(started.wait(), timeout=20)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    reservation, call = await _provider_rows(case)
    assert reservation[0:2] == ("settled", "finished")
    assert reservation[3] == reservation[2]
    assert call[0:2] == ("cancelled", "finished")
    assert call[2] is None


@pytest.mark.asyncio
async def test_execution_authority_releases_when_privacy_drifts_before_network(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _prepare_search(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        prerequisites=RejectDispatchPrerequisites(),
    )

    async def invoke() -> dict[str, object]:
        raise AssertionError("network invoked after privacy drift")

    with pytest.raises(PermissionError, match="search_route_privacy_generation_stale"):
        await case.authority.execute(
            case.request,
            request_body=case.body,
            invoke=invoke,
            observe=_observe,
        )

    reservation, call = await _provider_rows(case)
    assert reservation[0:2] == ("released", "finished")
    assert call[0:2] == ("cancelled", "finished")


@pytest.mark.asyncio
async def test_execution_authority_rechecks_expiry_and_releases_before_network(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    case = await _prepare_search(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    route_clock.advance(31)

    async def invoke() -> dict[str, object]:
        raise AssertionError("network invoked after route expiry")

    with pytest.raises(
        PermissionError,
        match="search_dispatch_request_route_binding_mismatch",
    ):
        await case.authority.execute(
            case.request,
            request_body=case.body,
            invoke=invoke,
            observe=_observe,
        )

    reservation, call = await _provider_rows(case)
    assert reservation[0:2] == ("released", "finished")
    assert call[0:2] == ("cancelled", "finished")


@pytest.mark.asyncio
async def test_execution_authority_cancellation_during_scope_binding_still_reconciles(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    monkeypatch,
) -> None:
    case = await _prepare_search(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
    )
    entered = asyncio.Event()
    continue_binding = asyncio.Event()
    original = SqlSearchRouteAuthorizations.require_issued_in_uow

    async def delayed_require(self, uow, route_authorization_id):
        entered.set()
        await continue_binding.wait()
        return await original(self, uow, route_authorization_id)

    monkeypatch.setattr(
        SqlSearchRouteAuthorizations,
        "require_issued_in_uow",
        delayed_require,
    )

    async def invoke() -> dict[str, object]:
        raise AssertionError("network invoked after binding cancellation")

    task = asyncio.create_task(
        case.authority.execute(
            case.request,
            request_body=case.body,
            invoke=invoke,
            observe=_observe,
        )
    )
    await asyncio.wait_for(entered.wait(), timeout=20)
    task.cancel()
    continue_binding.set()
    with pytest.raises(asyncio.CancelledError):
        await task

    reservation, call = await _provider_rows(case)
    assert reservation[0:2] == ("released", "finished")
    assert call[0:2] == ("cancelled", "finished")
