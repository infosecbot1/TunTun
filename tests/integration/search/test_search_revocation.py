from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_contracts.base import Commitment
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.services.search.route_authorization import (
    SearchRouteConsentRevocationHandler,
    SearchRouteRevocationEffects,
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


class ActiveSearchTasks:
    def __init__(self, active_subjects: set[UUID]) -> None:
        self.active_subjects = set(active_subjects)
        self.cancelled_subjects: list[UUID] = []
        self.provider_recall_claimed = False

    def cancel_subject_after_commit(self, subject_id: UUID, purpose: str) -> bool:
        assert purpose == "web_search"
        if subject_id not in self.active_subjects:
            return False
        self.cancelled_subjects.append(subject_id)
        self.active_subjects.remove(subject_id)
        return True


class ConservativeSettlements:
    def __init__(self) -> None:
        self.subjects: list[UUID] = []

    def settle_subject_after_commit(self, subject_id: UUID, purpose: str) -> None:
        assert purpose == "web_search"
        self.subjects.append(subject_id)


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


@pytest.mark.asyncio
async def test_revocation_first_cancels_active_task_after_commit_without_provider_recall() -> None:
    db = Db()
    repo = SqlSearchRouteAuthorizations()
    subject_id = UUID(int=20)
    revoked = route(1200, subject_id)
    db.budgets[str(revoked.budget_reservation_id)] = (str(revoked.attempt_id), "reserved")
    await repo.persist_issued_in_uow(Uow(db), revoked)
    active_tasks = ActiveSearchTasks({subject_id})
    settlements = ConservativeSettlements()
    effects = SearchRouteRevocationEffects(active_tasks, settlements)
    uow = Uow(db)

    await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
        uow,
        Receipt(subject_id),
        object(),
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
    )

    assert uow.signals == ["search_route_revocation"]
    assert active_tasks.cancelled_subjects == [subject_id]
    assert active_tasks.provider_recall_claimed is False
    assert settlements.subjects == []
    with pytest.raises(PermissionError, match="unknown_search_route_authorization"):
        await repo.consume_once_in_uow(
            Uow(db),
            revoked.route_authorization_id,
            datetime(2026, 8, 27, 12, 0, 2, tzinfo=UTC),
        )


@pytest.mark.asyncio
async def test_consume_first_revocation_cancels_and_conservatively_settles_active_task() -> None:
    db = Db()
    repo = SqlSearchRouteAuthorizations()
    subject_id = UUID(int=21)
    consumed = route(1300, subject_id)
    db.budgets[str(consumed.budget_reservation_id)] = (str(consumed.attempt_id), "reserved")
    await repo.persist_issued_in_uow(Uow(db), consumed)
    await repo.consume_once_in_uow(
        Uow(db),
        consumed.route_authorization_id,
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
    )
    active_tasks = ActiveSearchTasks({subject_id})
    settlements = ConservativeSettlements()
    effects = SearchRouteRevocationEffects(active_tasks, settlements)
    uow = Uow(db)

    await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
        uow,
        Receipt(subject_id),
        object(),
        datetime(2026, 8, 27, 12, 0, 2, tzinfo=UTC),
    )

    assert uow.signals == ["search_route_revocation"]
    assert active_tasks.cancelled_subjects == [subject_id]
    assert active_tasks.provider_recall_claimed is False
    assert settlements.subjects == [subject_id]
