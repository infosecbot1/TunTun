from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from inspect import isawaitable
from types import SimpleNamespace
from typing import Literal, Protocol
from uuid import UUID, uuid4

from tuntun_contracts.base import Commitment
from tuntun_contracts.search import CloudEgressState, SearchRouteAuthorization, WebModeDecision
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.budget.month import singapore_month_key

from .citation_compliance import CitationPresentationComplianceRequired
from .consent_budget import SearchBudgetContext
from .route_authorization import SearchConsentAuthorizer, SearchConsentRepositoryPort


class SearchDenied(PermissionError):
    pass


@dataclass(frozen=True, slots=True)
class CloudPreflight:
    cloud_state: CloudEgressState
    reason_code: str
    reasoning_route_allowed: bool


@dataclass(frozen=True, slots=True)
class SearchModeContext:
    profile_class: ProfileClass
    identity_state: str
    subject_id: UUID | None
    household_id: UUID
    session_id: UUID
    turn_id: UUID
    subject_authority_generation: int
    privacy_generation: int
    provider: Literal["openai"]
    model: str
    request_commitment: Commitment
    no_web_requested: bool
    input_token_ceiling: int
    output_token_ceiling: int


class SearchBudgetPort(Protocol):
    async def reserve_one_call(
        self,
        *,
        context: SearchBudgetContext,
        input_token_ceiling: int,
        output_token_ceiling: int,
    ) -> object: ...

    async def release_unsent_one_call(
        self,
        reservation_id: UUID,
        attempt_id: UUID,
        *,
        now: datetime,
    ) -> None: ...


class RoutePersistencePort(Protocol):
    async def persist_issued(self, route: SearchRouteAuthorization) -> None: ...


class ProviderReviewRecordPort(Protocol):
    review_version: int | str


class ProviderReviewPort(Protocol):
    def require_current(
        self,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> ProviderReviewRecordPort | Awaitable[ProviderReviewRecordPort]: ...


class PolicyVersionPort(Protocol):
    def current_policy_version(self) -> str: ...


class CitationReviewPort(Protocol):
    review_version: str


class CitationCompliancePort(Protocol):
    def require_current(
        self,
        provider: str,
        purpose: str,
        now: datetime,
    ) -> CitationReviewPort: ...


class WebModePolicy:
    def __init__(
        self,
        *,
        clock: Callable[[], datetime],
        consents: SearchConsentRepositoryPort,
        budget: SearchBudgetPort,
        routes: RoutePersistencePort,
        citation_compliance: CitationCompliancePort,
        provider_reviews: ProviderReviewPort,
        policy_versions: PolicyVersionPort,
        id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        self._clock = clock
        self._consents = consents
        self._budget = budget
        self._routes = routes
        self._citation_compliance = citation_compliance
        self._provider_reviews = provider_reviews
        self._policy_versions = policy_versions
        self._id_factory = id_factory

    async def decide(
        self,
        preflight: CloudPreflight,
        context: SearchModeContext,
    ) -> WebModeDecision:
        if preflight.cloud_state == "OFFLINE_ONLY" or not preflight.reasoning_route_allowed:
            return WebModeDecision(
                schema_version="1.0",
                cloud_state="OFFLINE_ONLY",
                web_mode="no_web",
                reason_code=preflight.reason_code,
                reasoning_route_allowed=False,
                search_authorization=None,
            )
        if context.profile_class in {
            ProfileClass.K2,
            ProfileClass.N1,
            ProfileClass.GUEST,
        }:
            return self._no_web("profile_ineligible_no_web")
        if context.no_web_requested:
            return self._no_web("profile_or_session_no_web")
        now = self._decision_time()
        try:
            consent_receipt_id, consent_generation = await SearchConsentAuthorizer(
                self._consents,
                clock=lambda: now,
            ).require_adult_web_search(
                profile_class=context.profile_class,
                identity_state=context.identity_state,
                subject_id=context.subject_id,
            )
        except PermissionError as exc:
            if str(exc) == "actor_ineligible":
                raise SearchDenied("actor_ineligible") from exc
            return self._no_web("web_search_adult_self_consent_required")
        try:
            provider_review_result = self._provider_reviews.require_current(
                context.provider,
                context.model,
                "web_search",
                now,
            )
            provider_review = (
                await provider_review_result
                if isawaitable(provider_review_result)
                else provider_review_result
            )
            provider_review_version = str(provider_review.review_version)
        except (PermissionError, TypeError, ValueError, AttributeError):
            return self._no_web("provider_review_required")
        policy_version = self._policy_versions.current_policy_version()
        if type(policy_version) is not str or not 1 <= len(policy_version) <= 128:
            raise PermissionError("search_policy_version_unavailable")
        try:
            citation_review = self._citation_compliance.require_current(
                context.provider,
                "web_search",
                now,
            )
        except CitationPresentationComplianceRequired:
            return self._no_web("citation_presentation_compliance_required")
        subject_id = context.subject_id
        if subject_id is None:
            raise SearchDenied("actor_ineligible")
        attempt_id = self._id_factory()
        request_id = self._id_factory()
        budget_reservation = await self._budget.reserve_one_call(
            context=SimpleNamespace(
                household_id=context.household_id,
                turn_id=context.turn_id,
                request_id=request_id,
                attempt_id=attempt_id,
                month_key=singapore_month_key(now),
            ),
            input_token_ceiling=context.input_token_ceiling,
            output_token_ceiling=context.output_token_ceiling,
        )
        budget_reservation_id = getattr(budget_reservation, "reservation_id", budget_reservation)
        if type(budget_reservation_id) is not UUID:
            raise TypeError("search budget reservation id must be an exact UUID")
        budget_attempt_id = getattr(budget_reservation, "attempt_id", None)
        budget_request_id = getattr(budget_reservation, "request_id", None)
        pricing_version = getattr(budget_reservation, "pricing_version", None)
        if (
            budget_attempt_id != attempt_id
            or budget_request_id != request_id
            or type(pricing_version) is not str
            or not 1 <= len(pricing_version) <= 128
        ):
            await self._budget.release_unsent_one_call(
                budget_reservation_id,
                attempt_id,
                now=now,
            )
            raise PermissionError("search_budget_reservation_binding_mismatch")
        route = SearchRouteAuthorization(
            schema_version="1.0",
            route_authorization_id=self._id_factory(),
            request_id=request_id,
            attempt_id=attempt_id,
            household_id=context.household_id,
            subject_id=subject_id,
            subject_authority_generation=context.subject_authority_generation,
            session_id=context.session_id,
            turn_id=context.turn_id,
            experimental_parent_capability_id=None,
            pass_number=1,
            consent_receipt_id=consent_receipt_id,
            consent_generation=consent_generation,
            privacy_generation=context.privacy_generation,
            purpose="web_search",
            provider=context.provider,
            model=context.model,
            provider_review_version=provider_review_version,
            policy_version=policy_version,
            pricing_version=pricing_version,
            citation_review_version=citation_review.review_version,
            source_cap=8,
            pass_cap=1,
            budget_reservation_id=budget_reservation_id,
            idempotency_key=self._id_factory(),
            request_commitment=context.request_commitment,
            issued_at=now,
            expires_at=now + timedelta(seconds=30),
        )
        try:
            await self._persist_route(route)
        except Exception:
            await self._budget.release_unsent_one_call(
                route.budget_reservation_id,
                route.attempt_id,
                now=now,
            )
            raise
        return WebModeDecision(
            schema_version="1.0",
            cloud_state="ONLINE_ALLOWED",
            web_mode="controlled",
            reason_code="search_authorized",
            reasoning_route_allowed=True,
            search_authorization=route,
        )

    def _no_web(self, reason_code: str) -> WebModeDecision:
        return WebModeDecision(
            schema_version="1.0",
            cloud_state="ONLINE_ALLOWED",
            web_mode="no_web",
            reason_code=reason_code,
            reasoning_route_allowed=True,
            search_authorization=None,
        )

    def _decision_time(self) -> datetime:
        now = self._clock()
        if not isinstance(now, datetime):
            raise PermissionError("search_clock_invalid")
        try:
            offset = now.utcoffset()
        except Exception as exc:
            raise PermissionError("search_clock_invalid") from exc
        if now.tzinfo is None or offset is None:
            raise PermissionError("search_clock_invalid")
        return now

    async def _persist_route(self, route: SearchRouteAuthorization) -> None:
        await self._routes.persist_issued(route)
