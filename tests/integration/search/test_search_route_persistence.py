from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.storage_time import utc_storage


class Result:
    def __init__(self, rows=None, scalar=None, rowcount: int = 1) -> None:
        self._rows = rows
        self._scalar = scalar
        self.rowcount = rowcount

    def fetchone(self):
        if self._rows is None:
            return None
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows or [])

    def scalar_one(self):
        return self._scalar


class Db:
    def __init__(self) -> None:
        self.budgets: dict[str, tuple[str, str, str, str, str, str, str]] = {}
        self.settings: dict[str, tuple[str, int, str]] = {}
        self.idempotency: set[tuple[str, str, str]] = set()

    def exec_driver_sql(self, sql: str, params=()) -> Result:
        if sql.startswith(
            "SELECT request_id,attempt_id,provider,model,category,pricing_version,"
            "outcome,state,gateway_ordering_version,transport_phase "
            "FROM budget_reservations"
        ):
            budget = self.budgets.get(str(params[0]))
            if budget is None:
                return Result()
            request_id, attempt_id, provider, model, category, pricing_version, state = budget
            return Result(
                rows=[
                    (
                        request_id,
                        attempt_id,
                        provider,
                        model,
                        category,
                        pricing_version,
                        "allow",
                        state,
                        1,
                        "not_claimed",
                    )
                ]
            )
        if sql.startswith("INSERT INTO runtime_settings"):
            key, value, updated = params
            if key in self.settings:
                return Result(rowcount=0)
            self.settings[key] = (value, 1, updated)
            return Result()
        if sql.startswith(
            "SELECT value_json FROM runtime_settings "
            "WHERE key LIKE 'search.route.revocation.%'"
        ):
            return Result(
                rows=[
                    (value[0],)
                    for key, value in sorted(self.settings.items())
                    if key.startswith("search.route.revocation.")
                ]
            )
        if sql.startswith(
            "SELECT count(*) FROM runtime_settings "
            "WHERE key LIKE 'search.route.revocation.%'"
        ):
            return Result(
                rows=[
                    (
                        sum(
                            1
                            for key in self.settings
                            if key.startswith("search.route.revocation.")
                        ),
                    )
                ]
            )
        if sql.startswith("SELECT value_json FROM runtime_settings"):
            row = self.settings.get(str(params[0]))
            return Result(rows=[] if row is None else [(row[0],)])
        if sql.startswith("SELECT version,updated_at FROM runtime_settings"):
            row = self.settings.get(str(params[0]))
            return Result(rows=[] if row is None else [(row[1], row[2])])
        if sql.startswith("DELETE FROM runtime_settings"):
            return Result(rowcount=1 if self.settings.pop(str(params[0]), None) is not None else 0)
        if sql.startswith("INSERT INTO idempotency_receipts"):
            _, operation, scope, idempotency_key, *_ = params
            self.idempotency.add((operation, scope, idempotency_key))
            return Result()
        if sql.startswith("SELECT 1 FROM idempotency_receipts"):
            if len(params) == 3:
                operation, scope, idempotency_key = params
            else:
                operation = "search.route.consume"
                scope, idempotency_key = params
            return Result(
                rows=[(1,)] if (operation, scope, idempotency_key) in self.idempotency else []
            )
        if sql.startswith(
            "SELECT key,value_json FROM runtime_settings "
            "WHERE key LIKE 'search.route.authorization.%'"
        ):
            return Result(
                rows=[
                    (key, value[0])
                    for key, value in sorted(self.settings.items())
                    if key.startswith("search.route.authorization.")
                ]
            )
        raise AssertionError(sql)


class Uow:
    def __init__(self, db: Db) -> None:
        self.db = db
        self.signals: list[str] = []

    async def run_sync(self, fn):
        return fn(self.db)

    def signal_after_commit(self, name: str) -> None:
        self.signals.append(name)


def commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="fixture-v1",
        value_b64="A" * 43 + "=",
    )


def route(
    *, attempt_id: UUID | None = None, subject_id: UUID | None = None
) -> SearchRouteAuthorization:
    issued_at = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    return SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=UUID(int=1001),
        request_id=UUID(int=1010),
        attempt_id=attempt_id or UUID(int=1002),
        household_id=UUID(int=1003),
        subject_id=subject_id or UUID(int=1004),
        subject_authority_generation=1,
        session_id=UUID(int=1005),
        turn_id=UUID(int=1006),
        experimental_parent_capability_id=None,
        pass_number=1,
        consent_receipt_id=UUID(int=1007),
        consent_generation=1,
        privacy_generation=1,
        purpose="web_search",
        provider="openai",
        model="gpt-5.6-sol",
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version="pricing-v1",
        citation_review_version="citation-review-v1",
        source_cap=8,
        pass_cap=1,
        budget_reservation_id=UUID(int=1008),
        idempotency_key=UUID(int=1009),
        request_commitment=commitment(),
        issued_at=issued_at,
        expires_at=issued_at + timedelta(seconds=30),
    )


@pytest.mark.asyncio
async def test_route_attempt_survives_restart_and_drives_consume_provider_and_settlement() -> None:
    db = Db()
    authorized_route = route()
    db.budgets[str(authorized_route.budget_reservation_id)] = (
        str(authorized_route.request_id),
        str(authorized_route.attempt_id),
        authorized_route.provider,
        authorized_route.model,
        authorized_route.purpose,
        authorized_route.pricing_version,
        "reserved",
    )
    repo = SqlSearchRouteAuthorizations()
    await repo.persist_issued_in_uow(Uow(db), authorized_route)
    await repo.persist_issued_in_uow(Uow(db), authorized_route)
    restored = await repo.require_issued_in_uow(
        Uow(db),
        authorized_route.route_authorization_id,
    )
    assert restored == authorized_route
    assert db.exec_driver_sql(
        "SELECT version,updated_at FROM runtime_settings WHERE key=?",
        (repo._key(authorized_route.route_authorization_id),),
    ).fetchone() == (1, utc_storage(authorized_route.issued_at))
    consumed = await repo.consume_once_in_uow(
        Uow(db),
        authorized_route.route_authorization_id,
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
    )
    assert consumed.attempt_id == authorized_route.attempt_id
    assert (
        "search.route.consume",
        str(authorized_route.route_authorization_id),
        str(authorized_route.attempt_id),
    ) in db.idempotency
    assert await repo.require_issued_in_uow(Uow(db), authorized_route.route_authorization_id) == (
        authorized_route
    )
    with pytest.raises(PermissionError, match="search_route_authorization_consumed"):
        await repo.consume_once_in_uow(
            Uow(db),
            authorized_route.route_authorization_id,
            datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
        )


@pytest.mark.asyncio
async def test_persist_rejects_route_budget_attempt_mismatch() -> None:
    db = Db()
    authorized_route = route()
    db.budgets[str(authorized_route.budget_reservation_id)] = (
        str(authorized_route.request_id),
        str(uuid4()),
        authorized_route.provider,
        authorized_route.model,
        authorized_route.purpose,
        authorized_route.pricing_version,
        "reserved",
    )
    with pytest.raises(PermissionError, match="search_route_budget_attempt_mismatch"):
        await SqlSearchRouteAuthorizations().persist_issued_in_uow(Uow(db), authorized_route)


@pytest.mark.asyncio
async def test_consume_rejects_naive_now_before_mutation() -> None:
    db = Db()
    authorized_route = route()
    db.budgets[str(authorized_route.budget_reservation_id)] = (
        str(authorized_route.request_id),
        str(authorized_route.attempt_id),
        authorized_route.provider,
        authorized_route.model,
        authorized_route.purpose,
        authorized_route.pricing_version,
        "reserved",
    )
    repo = SqlSearchRouteAuthorizations()
    await repo.persist_issued_in_uow(Uow(db), authorized_route)

    with pytest.raises(TypeError, match="timezone-aware"):
        await repo.consume_once_in_uow(
            Uow(db),
            authorized_route.route_authorization_id,
            datetime(2026, 8, 27, 12, 0, 1),
        )

    assert repo._key(authorized_route.route_authorization_id) in db.settings
    assert db.idempotency == set()


@pytest.mark.asyncio
async def test_consume_rejects_expired_route_before_mutation() -> None:
    db = Db()
    authorized_route = route()
    db.budgets[str(authorized_route.budget_reservation_id)] = (
        str(authorized_route.request_id),
        str(authorized_route.attempt_id),
        authorized_route.provider,
        authorized_route.model,
        authorized_route.purpose,
        authorized_route.pricing_version,
        "reserved",
    )
    repo = SqlSearchRouteAuthorizations()
    await repo.persist_issued_in_uow(Uow(db), authorized_route)

    with pytest.raises(PermissionError, match="expired_search_route_authorization"):
        await repo.consume_once_in_uow(
            Uow(db),
            authorized_route.route_authorization_id,
            authorized_route.expires_at,
        )

    assert repo._key(authorized_route.route_authorization_id) in db.settings
    assert db.idempotency == set()
