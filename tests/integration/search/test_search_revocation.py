from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_contracts.base import Commitment
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.services.search.route_authorization import (
    SearchRouteConsentRevocationHandler,
    SqlSearchRouteAuthorizations,
)

from tests.integration.search.test_search_route_persistence import Db, Uow


def commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="fixture-v1",
        value_b64="A" * 43 + "=",
    )


def route(identifier: int, subject_id: UUID) -> SearchRouteAuthorization:
    issued_at = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    return SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=UUID(int=identifier),
        attempt_id=UUID(int=identifier + 100),
        household_id=UUID(int=1),
        subject_id=subject_id,
        subject_authority_generation=1,
        session_id=UUID(int=2),
        turn_id=UUID(int=3),
        experimental_parent_capability_id=None,
        pass_number=1,
        consent_receipt_id=UUID(int=4),
        consent_generation=1,
        privacy_generation=1,
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version="pricing-v1",
        citation_review_version="citation-review-v1",
        source_cap=8,
        pass_cap=1,
        budget_reservation_id=UUID(int=identifier + 200),
        idempotency_key=UUID(int=identifier + 300),
        request_commitment=commitment(),
        issued_at=issued_at,
        expires_at=issued_at + timedelta(seconds=30),
    )


class Receipt:
    def __init__(self, subject_id: UUID, purpose: str = "web_search") -> None:
        self.subject_id = subject_id
        self.purpose = type("Purpose", (), {"value": purpose})()


@pytest.mark.asyncio
async def test_revocation_invalidates_issued_unconsumed_route_before_next_egress() -> None:
    db = Db()
    repo = SqlSearchRouteAuthorizations()
    target = UUID(int=10)
    revoked = route(1000, target)
    other = route(1100, UUID(int=11))
    for item in (revoked, other):
        db.budgets[str(item.budget_reservation_id)] = (str(item.attempt_id), "reserved")
        await repo.persist_issued_in_uow(Uow(db), item)
    handler = SearchRouteConsentRevocationHandler(repo)
    await handler.apply_in_uow(
        Uow(db),
        Receipt(target),
        object(),
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
    )
    with pytest.raises(PermissionError, match="unknown_search_route_authorization"):
        await repo.require_issued_in_uow(Uow(db), revoked.route_authorization_id)
    assert await repo.require_issued_in_uow(Uow(db), other.route_authorization_id) == other
