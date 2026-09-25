from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)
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
        self.budget_phases: dict[str, str] = {}
        self.budget_states: dict[str, str] = {}
        self.settings: dict[str, tuple[str, int, str]] = {}
        self.idempotency: set[tuple[str, str, str]] = set()
        self.provider_calls: dict[str, dict[str, str | None]] = {}

    def _budget_state(self, reservation_id: str) -> str:
        budget = self.budgets[reservation_id]
        return self.budget_states.get(reservation_id, budget[6])

    def _budget_phase(self, reservation_id: str) -> str:
        return self.budget_phases.get(reservation_id, "not_claimed")

    def exec_driver_sql(self, sql: str, params=()) -> Result:
        if sql.startswith(
            "SELECT request_id,attempt_id,provider,model,category,pricing_version,"
            "outcome,state,gateway_ordering_version,transport_phase,"
            "charged_micros_sgd,settled_at,reconciled_at "
            "FROM budget_reservations"
        ):
            budget = self.budgets.get(str(params[0]))
            if budget is None:
                return Result()
            request_id, attempt_id, provider, model, category, pricing_version, _ = budget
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
                        self._budget_state(str(params[0])),
                        1,
                        self._budget_phase(str(params[0])),
                        None,
                        None,
                        "2026-08-27 12:00:01.000000+00:00"
                        if self._budget_state(str(params[0])) == "released"
                        else None,
                    )
                ]
            )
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
                        self.budget_states.get(str(params[0]), state),
                        1,
                        self._budget_phase(str(params[0])),
                    )
                ]
            )
        if sql.startswith("UPDATE budget_reservations SET transport_phase='claim_begun'"):
            (
                reservation_id,
                request_id,
                attempt_id,
                provider,
                model,
                category,
                pricing_version,
                _expires_at,
            ) = params
            budget = self.budgets.get(str(reservation_id))
            if budget is None:
                return Result(rowcount=0)
            expected = (
                request_id,
                attempt_id,
                provider,
                model,
                category,
                pricing_version,
                "reserved",
            )
            if budget != expected or self._budget_phase(str(reservation_id)) != "not_claimed":
                return Result(rowcount=0)
            self.budget_phases[str(reservation_id)] = "claim_begun"
            return Result()
        if sql.startswith("INSERT INTO provider_calls"):
            (
                call_id,
                request_id,
                attempt_id,
                authorization_id,
                budget_reservation_id,
                purpose,
                provider,
                model,
                redaction_receipt_id,
                request_hmac_key_id,
                request_hmac_b64,
                category,
                outcome,
                started_at,
            ) = params
            if (
                call_id in self.provider_calls
                or any(call["attempt_id"] == attempt_id for call in self.provider_calls.values())
                or any(
                    call["authorization_id"] == authorization_id
                    for call in self.provider_calls.values()
                )
                or any(
                    call["budget_reservation_id"] == budget_reservation_id
                    for call in self.provider_calls.values()
                )
            ):
                return Result(rowcount=0)
            self.provider_calls[str(call_id)] = {
                "request_id": str(request_id),
                "attempt_id": str(attempt_id),
                "authorization_id": str(authorization_id),
                "budget_reservation_id": str(budget_reservation_id),
                "purpose": str(purpose),
                "provider": str(provider),
                "model": str(model),
                "redaction_receipt_id": None
                if redaction_receipt_id is None
                else str(redaction_receipt_id),
                "request_hmac_key_id": str(request_hmac_key_id),
                "request_hmac_b64": str(request_hmac_b64),
                "category": str(category),
                "outcome": str(outcome),
                "gateway_ordering_version": "1",
                "transport_phase": "claim_begun",
                "started_at": str(started_at),
                "finished_at": None,
                "provider_usage_json": None,
                "provider_usage_receipt_key_id": None,
                "provider_usage_receipt_hmac_b64": None,
            }
            return Result()
        if sql.startswith(
            "SELECT id,gateway_ordering_version,transport_phase,outcome,"
            "provider_usage_json,provider_usage_receipt_key_id,"
            "provider_usage_receipt_hmac_b64 "
            "FROM provider_calls"
        ):
            reservation_id, attempt_id = params
            rows = []
            for call_id, call in self.provider_calls.items():
                if call["budget_reservation_id"] == str(reservation_id) and call[
                    "attempt_id"
                ] == str(attempt_id):
                    rows.append(
                        (
                            call_id,
                            1,
                            call["transport_phase"],
                            call["outcome"],
                            call["provider_usage_json"],
                            call["provider_usage_receipt_key_id"],
                            call["provider_usage_receipt_hmac_b64"],
                        )
                    )
            return Result(rows=rows)
        if sql.startswith(
            "SELECT id,request_id,attempt_id,authorization_id,budget_reservation_id,purpose,"
            "provider,model,redaction_receipt_id,request_hmac_key_id,request_hmac_b64,"
            "category,outcome,gateway_ordering_version,transport_phase,finished_at,"
            "provider_usage_json,provider_usage_receipt_key_id,provider_usage_receipt_hmac_b64 "
            "FROM provider_calls"
        ):
            authorization_id, reservation_id, attempt_id = params
            rows = []
            for call_id, call in self.provider_calls.items():
                if (
                    call["authorization_id"] == str(authorization_id)
                    or call["budget_reservation_id"] == str(reservation_id)
                    or call["attempt_id"] == str(attempt_id)
                ):
                    rows.append(
                        (
                            call_id,
                            call["request_id"],
                            call["attempt_id"],
                            call["authorization_id"],
                            call["budget_reservation_id"],
                            call["purpose"],
                            call["provider"],
                            call["model"],
                            call["redaction_receipt_id"],
                            call["request_hmac_key_id"],
                            call["request_hmac_b64"],
                            call["category"],
                            call["outcome"],
                            1,
                            call["transport_phase"],
                            call["finished_at"],
                            call["provider_usage_json"],
                            call["provider_usage_receipt_key_id"],
                            call["provider_usage_receipt_hmac_b64"],
                        )
                    )
            return Result(rows=rows)
        if sql.startswith("UPDATE provider_calls SET outcome='cancelled'"):
            _finished_at, call_id = params
            call_record = self.provider_calls.get(str(call_id))
            if call_record is None or call_record["outcome"] != "started":
                return Result(rowcount=0)
            if call_record["transport_phase"] != "claim_begun":
                return Result(rowcount=0)
            call_record["outcome"] = "cancelled"
            call_record["transport_phase"] = "finished"
            call_record["finished_at"] = str(_finished_at)
            return Result()
        if sql.startswith("UPDATE budget_reservations SET state='released'"):
            _reconciled_at, reservation_id, attempt_id, phase = params
            budget = self.budgets.get(str(reservation_id))
            if (
                budget is None
                or budget[1] != str(attempt_id)
                or self._budget_state(str(reservation_id)) != "reserved"
                or self._budget_phase(str(reservation_id)) != str(phase)
            ):
                return Result(rowcount=0)
            self.budget_states[str(reservation_id)] = "released"
            self.budget_phases[str(reservation_id)] = "finished"
            return Result()
        if sql.startswith("INSERT INTO runtime_settings"):
            key, value, updated = params
            if key in self.settings:
                return Result(rowcount=0)
            self.settings[key] = (value, 1, updated)
            return Result()
        if sql.startswith(
            "SELECT value_json FROM runtime_settings WHERE key LIKE 'search.route.revocation.%'"
        ):
            return Result(
                rows=[
                    (value[0],)
                    for key, value in sorted(self.settings.items())
                    if key.startswith("search.route.revocation.")
                ]
            )
        if sql.startswith(
            "SELECT count(*) FROM runtime_settings WHERE key LIKE 'search.route.revocation.%'"
        ):
            return Result(
                rows=[
                    (sum(1 for key in self.settings if key.startswith("search.route.revocation.")),)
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
        if sql.startswith("SELECT id,idempotency_key,state,expires_at FROM idempotency_receipts"):
            scope = str(params[0])
            matches = sorted(
                marker
                for marker in self.idempotency
                if marker[0] == "search.route.consume" and marker[1] == scope
            )
            return Result(
                rows=[
                    (
                        str(UUID(int=90_000 + index)),
                        marker[2],
                        "consumed",
                        utc_storage(route().expires_at),
                    )
                    for index, marker in enumerate(matches)
                ]
            )
        if sql.startswith("DELETE FROM idempotency_receipts"):
            scope, idempotency_key = (str(value) for value in params)
            marker = ("search.route.consume", scope, idempotency_key)
            if marker not in self.idempotency:
                return Result(rowcount=0)
            self.idempotency.remove(marker)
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


class AsyncUow(Uow):
    def __init__(self, db: Db) -> None:
        super().__init__(db)
        self.committed = False
        self.rolled_back = False

    async def __aenter__(self) -> AsyncUow:
        return self

    async def __aexit__(self, *args) -> bool:
        return False

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.rolled_back = True


class AsyncUowFactory:
    def __init__(self, db: Db) -> None:
        self.db = db
        self.opened: list[AsyncUow] = []

    def __call__(self) -> AsyncUow:
        uow = AsyncUow(self.db)
        self.opened.append(uow)
        return uow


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
async def test_turn_lifecycle_releases_unsent_route_and_enqueues_revocation() -> None:
    db = Db()
    factory = AsyncUowFactory(db)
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
    routes = SqlSearchRouteAuthorizations()
    await routes.persist_issued_in_uow(Uow(db), authorized_route)
    lifecycle = SearchRouteTurnLifecycle(
        uow_factory=factory,
        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
        clock=lambda: datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
        event_id_factory=lambda: UUID(int=2222),
    )

    await lifecycle.close_turn(turn_id=authorized_route.turn_id, reason="cancel")

    assert routes._key(authorized_route.route_authorization_id) not in db.settings
    assert db.budget_states[str(authorized_route.budget_reservation_id)] == "released"
    assert db.budget_phases[str(authorized_route.budget_reservation_id)] == "finished"
    event = await SearchRouteRevocationOutbox().pending_in_uow(Uow(db))
    assert len(event) == 1
    assert event[0].subject_id == authorized_route.subject_id
    assert event[0].purpose == "web_search"
    assert event[0].revoked_route_authorization_ids == (authorized_route.route_authorization_id,)
    assert factory.opened[0].signals == ["search_route_revocation"]
    assert factory.opened[0].committed is True


@pytest.mark.asyncio
async def test_turn_lifecycle_releases_consumed_unsent_route_and_exact_marker() -> None:
    db = Db()
    factory = AsyncUowFactory(db)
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
    routes = SqlSearchRouteAuthorizations()
    await routes.persist_issued_in_uow(Uow(db), authorized_route)
    await routes.consume_once_in_uow(
        Uow(db),
        authorized_route.route_authorization_id,
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
    )
    exact_marker = (
        "search.route.consume",
        str(authorized_route.route_authorization_id),
        str(authorized_route.attempt_id),
    )
    unrelated_marker = (
        "search.route.consume",
        str(UUID(int=3331)),
        str(UUID(int=3332)),
    )
    db.idempotency.add(unrelated_marker)
    lifecycle = SearchRouteTurnLifecycle(
        uow_factory=factory,
        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
        clock=lambda: datetime(2026, 8, 27, 12, 0, 2, tzinfo=UTC),
        event_id_factory=lambda: UUID(int=3333),
    )

    await lifecycle.close_turn(turn_id=authorized_route.turn_id, reason="cancel")

    assert routes._key(authorized_route.route_authorization_id) not in db.settings
    assert exact_marker not in db.idempotency
    assert unrelated_marker in db.idempotency
    assert db.budget_states[str(authorized_route.budget_reservation_id)] == "released"
    assert db.budget_phases[str(authorized_route.budget_reservation_id)] == "finished"
    provider_call = next(iter(db.provider_calls.values()))
    assert provider_call["outcome"] == "cancelled"
    assert provider_call["transport_phase"] == "finished"


@pytest.mark.asyncio
async def test_turn_lifecycle_reconciles_in_flight_route_without_unsent_release() -> None:
    db = Db()
    factory = AsyncUowFactory(db)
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
    routes = SqlSearchRouteAuthorizations()
    await routes.persist_issued_in_uow(Uow(db), authorized_route)
    await routes.consume_once_in_uow(
        Uow(db),
        authorized_route.route_authorization_id,
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
    )
    provider_call = next(iter(db.provider_calls.values()))
    provider_call["provider_usage_json"] = '{"category":"web_search"}'
    provider_call["provider_usage_receipt_key_id"] = "usage-receipt-v1"
    provider_call["provider_usage_receipt_hmac_b64"] = "A" * 43 + "="
    lifecycle = SearchRouteTurnLifecycle(
        uow_factory=factory,
        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
        clock=lambda: datetime(2026, 8, 27, 12, 0, 2, tzinfo=UTC),
        event_id_factory=lambda: UUID(int=2223),
    )

    await lifecycle.close_turn(turn_id=authorized_route.turn_id, reason="cancel")

    assert routes._key(authorized_route.route_authorization_id) in db.settings
    assert db.budget_states.get(str(authorized_route.budget_reservation_id)) is None
    assert db.budget_phases[str(authorized_route.budget_reservation_id)] == "claim_begun"
    event = await SearchRouteRevocationOutbox().pending_in_uow(Uow(db))
    assert len(event) == 1
    assert event[0].subject_id == authorized_route.subject_id
    assert event[0].purpose == "web_search"
    assert event[0].revoked_route_authorization_ids == ()
    assert factory.opened[0].signals == ["search_route_revocation"]
    assert factory.opened[0].committed is True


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
