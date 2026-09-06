from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.base import Commitment
from tuntun_contracts.search import (
    SanitizedSearchRequest,
    SearchFirstPassResult,
    SearchRouteAuthorization,
    SearchRouteConsumptionClaim,
)
from tuntun_core.services.search.active_tasks import (
    ActiveTaskTrackedSearchAdapter,
    SearchFirstPassTaskCanceller,
)
from tuntun_core.services.search.route_authorization import (
    SearchActiveTaskRegistry,
    SearchRouteRevocationEventV1,
    SearchRouteRevocationWorker,
)

NOW = datetime(2026, 9, 6, 12, 0, tzinfo=UTC)
TURN_ID = UUID("00000000-0000-4000-8000-000000000601")
ROUTE_ID = UUID("00000000-0000-4000-8000-000000000602")
SUBJECT_ID = UUID("00000000-0000-4000-8000-000000000603")


def _commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="search-active-task-v1",
        value_b64="A" * 43 + "=",
    )


def _request() -> SanitizedSearchRequest:
    return SanitizedSearchRequest(
        schema_version="1.0",
        turn_id=TURN_ID,
        query_fragment="current public fact",
        locale="en",
        freshness_need="current",
        result_cap=4,
        mode="controlled",
        experimental_parent_capability_id=None,
        pass_number=1,
        route_authorization_id=ROUTE_ID,
        route_consumption=SearchRouteConsumptionClaim(
            schema_version="1.0",
            route_authorization_id=ROUTE_ID,
            consumption_receipt_id=UUID("00000000-0000-4000-8000-000000000604"),
            provider_call_id=UUID("00000000-0000-4000-8000-000000000605"),
            request_id=UUID("00000000-0000-4000-8000-000000000606"),
            attempt_id=UUID("00000000-0000-4000-8000-000000000607"),
            budget_reservation_id=UUID("00000000-0000-4000-8000-000000000608"),
            mode="controlled",
            experimental_parent_capability_id=None,
            pass_number=1,
            consumed_at=NOW,
            expires_at=NOW + timedelta(seconds=20),
        ),
    )


def _route(request: SanitizedSearchRequest) -> SearchRouteAuthorization:
    claim = request.route_consumption
    return SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=request.route_authorization_id,
        request_id=claim.request_id,
        attempt_id=claim.attempt_id,
        household_id=UUID("00000000-0000-4000-8000-000000000609"),
        subject_id=SUBJECT_ID,
        subject_authority_generation=3,
        session_id=UUID("00000000-0000-4000-8000-00000000060a"),
        turn_id=request.turn_id,
        experimental_parent_capability_id=None,
        pass_number=1,
        consent_receipt_id=UUID("00000000-0000-4000-8000-00000000060b"),
        consent_generation=4,
        privacy_generation=5,
        purpose="web_search",
        provider="openai",
        model="gpt-5.6-sol",
        provider_review_version="provider-review-v1",
        policy_version="search-policy-v1",
        pricing_version="pricing-v1",
        citation_review_version="citation-review-v1",
        source_cap=request.result_cap,
        pass_cap=1,
        budget_reservation_id=claim.budget_reservation_id,
        idempotency_key=UUID("00000000-0000-4000-8000-00000000060c"),
        request_commitment=_commitment(),
        issued_at=NOW,
        expires_at=NOW + timedelta(seconds=30),
    )


class _RouteLookup:
    def __init__(self, route: SearchRouteAuthorization) -> None:
        self._route = route
        self.requests: list[SanitizedSearchRequest] = []

    async def require_route_for_request(
        self,
        request: SanitizedSearchRequest,
    ) -> SearchRouteAuthorization:
        self.requests.append(request)
        return self._route


class _BlockingSearch:
    provider = "openai"
    model = "gpt-5.6-sol"

    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.requests: list[SanitizedSearchRequest] = []

    async def search(self, request: SanitizedSearchRequest) -> SearchFirstPassResult:
        self.requests.append(request)
        self.started.set()
        await asyncio.Future()
        raise AssertionError("unreachable")


class _FailingSearch:
    provider = "openai"
    model = "gpt-5.6-sol"

    async def search(self, request: SanitizedSearchRequest) -> SearchFirstPassResult:
        assert type(request) is SanitizedSearchRequest
        raise RuntimeError("synthetic-search-failed")


class _Outbox:
    def __init__(self, event: SearchRouteRevocationEventV1) -> None:
        self._event = event
        self.completed: list[tuple[SearchRouteRevocationEventV1, datetime]] = []

    async def pending(self) -> tuple[SearchRouteRevocationEventV1, ...]:
        if self.completed:
            return ()
        return (self._event,)

    async def pending_count(self) -> int:
        return 0 if self.completed else 1

    async def complete(
        self,
        event: SearchRouteRevocationEventV1,
        now: datetime,
    ) -> None:
        self.completed.append((event, now))


class _ProviderCalls:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def reconcile_revoked_subject_once(self, **kwargs: Any) -> Any:
        self.calls.append(dict(kwargs))
        return SimpleNamespace(downstream_effect_receipt=SimpleNamespace(disposition="settled"))


class _Clock:
    def now(self) -> datetime:
        return NOW + timedelta(seconds=1)


@pytest.mark.asyncio
async def test_revocation_cancels_in_flight_controlled_first_pass_and_cleans_registry() -> None:
    request = _request()
    route = _route(request)
    lookup = _RouteLookup(route)
    active_tasks = SearchFirstPassTaskCanceller()
    registry = SearchActiveTaskRegistry()
    registry.register("controlled-openai-search", active_tasks)
    search = _BlockingSearch()
    tracked = ActiveTaskTrackedSearchAdapter(
        adapter=search,
        routes=lookup,
        active_tasks=active_tasks,
    )

    running = asyncio.create_task(tracked.search(request))
    await asyncio.wait_for(search.started.wait(), timeout=1)

    assert registry.cancel_subject_after_commit(SUBJECT_ID, "web_search") == 1
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(running, timeout=1)

    assert lookup.requests == [request]
    assert search.requests == [request]
    assert registry.cancel_subject_after_commit(SUBJECT_ID, "web_search") == 0


@pytest.mark.asyncio
async def test_search_task_tracking_cleans_registry_after_adapter_exception() -> None:
    request = _request()
    active_tasks = SearchFirstPassTaskCanceller()
    registry = SearchActiveTaskRegistry()
    registry.register("controlled-openai-search", active_tasks)
    tracked = ActiveTaskTrackedSearchAdapter(
        adapter=_FailingSearch(),
        routes=_RouteLookup(_route(request)),
        active_tasks=active_tasks,
    )

    with pytest.raises(RuntimeError, match="synthetic-search-failed"):
        await tracked.search(request)

    assert registry.cancel_subject_after_commit(SUBJECT_ID, "web_search") == 0


@pytest.mark.asyncio
async def test_revocation_worker_cancels_tracked_first_pass_and_reconciles_provider_routes() -> (
    None
):
    request = _request()
    active_tasks = SearchFirstPassTaskCanceller()
    registry = SearchActiveTaskRegistry()
    registry.register("controlled-openai-search", active_tasks)
    search = _BlockingSearch()
    tracked = ActiveTaskTrackedSearchAdapter(
        adapter=search,
        routes=_RouteLookup(_route(request)),
        active_tasks=active_tasks,
    )
    event_id = UUID("00000000-0000-4000-8000-00000000060d")
    event = SearchRouteRevocationEventV1(
        schema_version="tuntun.search-route-revocation.v1",
        event_id=event_id,
        subject_id=SUBJECT_ID,
        purpose="web_search",
        revoked_route_authorization_ids=(ROUTE_ID,),
        occurred_at=NOW,
    )
    outbox = _Outbox(event)
    provider_calls = _ProviderCalls()
    worker = SearchRouteRevocationWorker(
        outbox,  # type: ignore[arg-type]
        registry,
        provider_calls,  # type: ignore[arg-type]
        _Clock(),
    )

    running = asyncio.create_task(tracked.search(request))
    await asyncio.wait_for(search.started.wait(), timeout=1)

    assert await worker.run_one_periodic_drain() == 1
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(running, timeout=1)

    assert provider_calls.calls == [
        {
            "event_id": event_id,
            "family": "provider_routes",
            "subject_id": SUBJECT_ID,
            "through_generation": 0,
            "idempotency_key": event_id,
        }
    ]
    assert outbox.completed == [(event, NOW + timedelta(seconds=1))]
    assert worker.completed_event_ids == (event_id,)
    assert registry.cancel_subject_after_commit(SUBJECT_ID, "web_search") == 0
