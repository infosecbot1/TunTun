from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.base import Commitment
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.domain.profile import ConsentPurpose, ProfileClass
from tuntun_core.services.search.citation_compliance import (
    CitationPresentationComplianceRequired,
    CitationPresentationComplianceStore,
    CitationPresentationReviewRecord,
)
from tuntun_core.services.search.mode_policy import (
    CloudPreflight,
    SearchDenied,
    SearchModeContext,
    WebModePolicy,
)

NOW = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)


class ConsentRepo:
    def __init__(self, granted: bool = True) -> None:
        self.granted = granted
        self.lookup_calls = 0

    async def require_current(self, subject_id, purpose, now):
        assert purpose is ConsentPurpose.WEB_SEARCH
        assert now == NOW
        self.lookup_calls += 1
        if not self.granted:
            raise PermissionError("web_search_adult_self_consent_required")
        return UUID(int=701), 3


class Budget:
    def __init__(
        self,
        *,
        request_id: UUID | None = None,
        attempt_id: UUID | None = None,
        pricing_version: str = "openai-web-search-2026-08-27",
    ) -> None:
        self.live_reservations: set[UUID] = set()
        self.released: list[tuple[UUID, UUID]] = []
        self.request_id = request_id
        self.attempt_id = attempt_id
        self.pricing_version = pricing_version
        self.contexts: list[object] = []

    async def reserve_one_call(self, **kwargs):
        self.contexts.append(kwargs["context"])
        context = kwargs["context"]
        reservation_id = UUID(int=801)
        self.live_reservations.add(reservation_id)
        return SimpleNamespace(
            reservation_id=reservation_id,
            request_id=context.request_id if self.request_id is None else self.request_id,
            attempt_id=context.attempt_id if self.attempt_id is None else self.attempt_id,
            pricing_version=self.pricing_version,
        )

    async def release_unsent_one_call(
        self,
        reservation_id: UUID,
        attempt_id: UUID,
        *,
        now: datetime,
    ) -> None:
        assert now == NOW
        self.live_reservations.discard(reservation_id)
        self.released.append((reservation_id, attempt_id))


class Routes:
    def __init__(self) -> None:
        self.persisted: list[SearchRouteAuthorization] = []

    async def persist_issued(self, route: SearchRouteAuthorization) -> None:
        self.persisted.append(route)


class FailingRoutes:
    def __init__(self) -> None:
        self.attempted: list[SearchRouteAuthorization] = []

    async def persist_issued(self, route: SearchRouteAuthorization) -> None:
        self.attempted.append(route)
        raise RuntimeError("injected_route_persist_failure")


class ProviderReviews:
    def __init__(self, *, review_version: int = 17, current: bool = True) -> None:
        self.review_version = review_version
        self.current = current
        self.calls: list[tuple[str, str, str, datetime]] = []

    def require_current(
        self,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> object:
        self.calls.append((provider, model, purpose, now))
        if not self.current:
            raise PermissionError("provider_review_not_current")
        return SimpleNamespace(review_version=self.review_version)


class PolicyVersions:
    def __init__(self, version: str = "phase1-v1") -> None:
        self.version = version

    def current_policy_version(self) -> str:
        return self.version


def policy(
    *,
    budget: Budget | None = None,
    routes: Routes | FailingRoutes | None = None,
    consents: ConsentRepo | None = None,
    citation_compliance: CitationPresentationComplianceStore | None = None,
    provider_reviews: ProviderReviews | None = None,
    policy_versions: PolicyVersions | None = None,
    id_factory=None,
) -> WebModePolicy:
    values: dict[str, Any] = {
        "clock": lambda: NOW,
        "consents": consents or ConsentRepo(),
        "budget": budget or Budget(),
        "routes": routes or Routes(),
        "citation_compliance": citation_compliance or compliance_store(),
        "provider_reviews": provider_reviews or ProviderReviews(),
        "policy_versions": policy_versions or PolicyVersions(),
    }
    if id_factory is not None:
        values["id_factory"] = id_factory
    return WebModePolicy(**values)


def commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="fixture-v1",
        value_b64="A" * 43 + "=",
    )


def compliance_store(
    decision: str = "accepted_copy_only_compliant",
) -> CitationPresentationComplianceStore:
    store = CitationPresentationComplianceStore()
    store.replace(
        CitationPresentationReviewRecord(
            provider="openai",
            purpose="web_search",
            documentation_sha256="d" * 64,
            terms_sha256="e" * 64,
            behavior="visible_local_inspection_copy_only",
            decision=decision,
            accepted_at=NOW - timedelta(days=1),
            expires_at=NOW + timedelta(days=1),
            review_version="citation-review-v1",
        )
    )
    return store


def context(**overrides) -> SearchModeContext:
    values = {
        "profile_class": ProfileClass.ADULT,
        "identity_state": "identified",
        "subject_id": UUID(int=10),
        "household_id": UUID(int=11),
        "session_id": UUID(int=12),
        "turn_id": UUID(int=13),
        "subject_authority_generation": 2,
        "privacy_generation": 4,
        "provider": "openai",
        "model": "gpt-5.6-sol",
        "request_commitment": commitment(),
        "no_web_requested": False,
        "input_token_ceiling": 2_000,
        "output_token_ceiling": 1_000,
    }
    values.update(overrides)
    return SearchModeContext(**values)


def test_search_mode_context_excludes_caller_supplied_authoritative_versions() -> None:
    assert "provider_review_version" not in SearchModeContext.__dataclass_fields__
    assert "policy_version" not in SearchModeContext.__dataclass_fields__
    assert "pricing_version" not in SearchModeContext.__dataclass_fields__


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("profile_class", "identity_state"),
    [
        (ProfileClass.K2, "identified"),
        (ProfileClass.N1, "identified"),
        (ProfileClass.GUEST, "guest"),
        (ProfileClass.GUEST, "anonymous_restricted"),
        (ProfileClass.GUEST, "uncertain"),
        (ProfileClass.GUEST, "conflicting"),
        (ProfileClass.GUEST, "stale_profile"),
    ],
)
async def test_child_and_guest_deny_precedes_consent_lookup(profile_class, identity_state) -> None:
    consents = ConsentRepo()
    web_policy = policy(consents=consents)
    with pytest.raises(SearchDenied, match="actor_ineligible"):
        await web_policy.decide(
            CloudPreflight(
                cloud_state="ONLINE_ALLOWED",
                reason_code="online",
                reasoning_route_allowed=True,
            ),
            context(profile_class=profile_class, identity_state=identity_state),
        )
    assert consents.lookup_calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("identity_state", ["forged", None, object()])
async def test_mode_policy_rejects_unknown_identity_state_before_consent_lookup(
    identity_state: Any,
) -> None:
    consents = ConsentRepo()
    web_policy = policy(consents=consents)

    with pytest.raises(SearchDenied, match="actor_ineligible"):
        await web_policy.decide(
            CloudPreflight(
                cloud_state="ONLINE_ALLOWED",
                reason_code="online",
                reasoning_route_allowed=True,
            ),
            context(identity_state=identity_state),
        )

    assert consents.lookup_calls == 0


@pytest.mark.asyncio
async def test_no_web_does_not_disable_separately_consented_reasoning() -> None:
    decision = await policy(consents=ConsentRepo(granted=False)).decide(
        CloudPreflight(
            cloud_state="ONLINE_ALLOWED",
            reason_code="online",
            reasoning_route_allowed=True,
        ),
        context(),
    )
    assert decision.web_mode == "no_web"
    assert decision.reasoning_route_allowed is True
    assert decision.search_authorization is None


@pytest.mark.asyncio
async def test_offline_only_preflight_blocks_complete_cloud_route_without_consent_lookup() -> None:
    consents = ConsentRepo()
    decision = await policy(consents=consents).decide(
        CloudPreflight(
            cloud_state="OFFLINE_ONLY",
            reason_code="wan_unavailable",
            reasoning_route_allowed=False,
        ),
        context(),
    )
    assert decision.cloud_state == "OFFLINE_ONLY"
    assert decision.web_mode == "no_web"
    assert decision.reasoning_route_allowed is False
    assert decision.search_authorization is None
    assert consents.lookup_calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "decision", [None, "unclear", "expired", "changed", "direct_navigation_required"]
)
async def test_controlled_search_requires_copy_only_provider_compliance(decision) -> None:
    store = CitationPresentationComplianceStore()
    if decision is not None:
        store.replace(
            CitationPresentationReviewRecord(
                provider="openai",
                purpose="web_search",
                documentation_sha256="d" * 64,
                terms_sha256="e" * 64,
                behavior="visible_local_inspection_copy_only",
                decision=decision,
                accepted_at=NOW - timedelta(days=1),
                expires_at=NOW + timedelta(days=1),
                review_version="citation-review-v1",
            )
        )
    result = await policy(citation_compliance=store).decide(
        CloudPreflight(
            cloud_state="ONLINE_ALLOWED",
            reason_code="online",
            reasoning_route_allowed=True,
        ),
        context(),
    )
    assert result.search_authorization is None
    assert result.reason_code == "citation_presentation_compliance_required"


def test_compliance_store_requires_accepted_copy_only_review() -> None:
    with pytest.raises(CitationPresentationComplianceRequired):
        compliance_store("direct_navigation_required").require_current("openai", "web_search", NOW)


@pytest.mark.asyncio
async def test_adult_controlled_mode_mints_one_parentless_short_lived_route() -> None:
    routes = Routes()
    budget = Budget()
    decision = await policy(
        budget=budget,
        routes=routes,
        id_factory=iter(
            (
                UUID(int=101),
                UUID(int=102),
                UUID(int=103),
                UUID(int=104),
            )
        ).__next__,
    ).decide(
        CloudPreflight(
            cloud_state="ONLINE_ALLOWED",
            reason_code="online",
            reasoning_route_allowed=True,
        ),
        context(),
    )
    route = decision.search_authorization
    assert route is not None
    assert route.experimental_parent_capability_id is None
    assert route.pass_number == route.pass_cap == 1
    assert route.source_cap == 8
    assert route.expires_at - route.issued_at == timedelta(seconds=30)
    assert route.request_id == budget.contexts[0].request_id
    assert routes.persisted == [route]


@pytest.mark.asyncio
async def test_route_versions_are_derived_from_authoritative_server_ports() -> None:
    routes = Routes()
    budget = Budget(pricing_version="server-pricing-v1")
    decision = await policy(
        budget=budget,
        routes=routes,
        provider_reviews=ProviderReviews(review_version=23),
        policy_versions=PolicyVersions("phase1-v7"),
        id_factory=iter(
            (
                UUID(int=101),
                UUID(int=102),
                UUID(int=103),
                UUID(int=104),
            )
        ).__next__,
    ).decide(
        CloudPreflight(
            cloud_state="ONLINE_ALLOWED",
            reason_code="online",
            reasoning_route_allowed=True,
        ),
        context(),
    )

    route = decision.search_authorization
    assert route is not None
    assert route.provider_review_version == "23"
    assert route.policy_version == "phase1-v7"
    assert route.pricing_version == "server-pricing-v1"
    assert route.provider == "openai"
    assert route.model == "gpt-5.6-sol"
    assert route.purpose == "web_search"


@pytest.mark.asyncio
async def test_route_rejects_substituted_budget_binding_and_releases_reservation() -> None:
    budget = Budget(request_id=UUID(int=999))
    routes = Routes()
    with pytest.raises(PermissionError, match="search_budget_reservation_binding_mismatch"):
        await policy(
            budget=budget,
            routes=routes,
            id_factory=iter(
                (
                    UUID(int=101),
                    UUID(int=102),
                    UUID(int=103),
                    UUID(int=104),
                )
            ).__next__,
        ).decide(
            CloudPreflight(
                cloud_state="ONLINE_ALLOWED",
                reason_code="online",
                reasoning_route_allowed=True,
            ),
            context(),
        )

    assert routes.persisted == []
    assert budget.live_reservations == set()
    assert budget.released == [(UUID(int=801), UUID(int=101))]


@pytest.mark.asyncio
async def test_provider_review_failure_denies_search_before_budget_reservation() -> None:
    budget = Budget()
    decision = await policy(
        budget=budget,
        provider_reviews=ProviderReviews(current=False),
    ).decide(
        CloudPreflight(
            cloud_state="ONLINE_ALLOWED",
            reason_code="online",
            reasoning_route_allowed=True,
        ),
        context(),
    )

    assert decision.search_authorization is None
    assert decision.reason_code == "provider_review_required"
    assert budget.contexts == []


@pytest.mark.asyncio
async def test_route_persistence_failure_releases_unsent_search_budget_reservation() -> None:
    budget = Budget()
    routes = FailingRoutes()
    with pytest.raises(RuntimeError, match="injected_route_persist_failure"):
        await policy(
            budget=budget,
            routes=routes,
            id_factory=iter(
                (
                    UUID(int=101),
                    UUID(int=102),
                    UUID(int=103),
                    UUID(int=104),
                )
            ).__next__,
        ).decide(
            CloudPreflight(
                cloud_state="ONLINE_ALLOWED",
                reason_code="online",
                reasoning_route_allowed=True,
            ),
            context(),
        )

    assert routes.attempted
    failed_route = routes.attempted[0]
    assert budget.live_reservations == set()
    assert budget.released == [(failed_route.budget_reservation_id, failed_route.attempt_id)]
