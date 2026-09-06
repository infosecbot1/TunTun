from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.search import SanitizedSearchRequest, SearchRouteAuthorization
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.search.route_authorization import (
    SearchRouteAdapterAuthorizer,
    SearchRouteAuthoritativePrerequisitesPort,
    SqlSearchRouteAuthoritativePrerequisites,
    SqlSearchRouteAuthorizations,
    StaticSearchPolicyVersion,
)
from tuntun_core.services.storage_time import utc_storage

from tests.integration.search.test_search_revocation import _insert_search_budget_reservation
from tests.integration.search.test_search_route_persistence import Db, Uow, route

NOW = datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC)


class TxUow(Uow):
    def __init__(self, db: Db) -> None:
        super().__init__(db)
        self.committed = False
        self.rolled_back = False

    async def __aenter__(self) -> TxUow:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: Any,
    ) -> None:
        del exc_type, exc, tb
        if not self.committed:
            await self.rollback()

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.rolled_back = True


class UowFactory:
    def __init__(self, db: Db) -> None:
        self.uow = TxUow(db)

    def __call__(self) -> TxUow:
        return self.uow


class Prerequisites(SearchRouteAuthoritativePrerequisitesPort):
    def __init__(self, fail_reason: str | None = None) -> None:
        self.fail_reason = fail_reason
        self.checked: list[SearchRouteAuthorization] = []

    async def require_current_in_uow(
        self,
        uow: Uow,
        route_authorization: SearchRouteAuthorization,
        now: datetime,
    ) -> None:
        del uow
        assert now == NOW
        self.checked.append(route_authorization)
        if self.fail_reason is not None:
            raise PermissionError(self.fail_reason)

    async def require_current_for_dispatch_in_uow(
        self,
        uow: Uow,
        route_authorization: SearchRouteAuthorization,
        now: datetime,
    ) -> None:
        await self.require_current_in_uow(uow, route_authorization, now)


class ProviderReviews:
    def __init__(self, version: str = "provider-review-v1") -> None:
        self.version = version

    def require_current(
        self,
        uow: Any,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> object:
        del uow, provider, model, purpose, now
        return SimpleNamespace(review_version=self.version)


class CitationCompliance:
    def __init__(self, version: str = "citation-review-v1") -> None:
        self.version = version

    def require_current(self, provider: str, purpose: str, now: datetime) -> object:
        del provider, purpose, now
        return SimpleNamespace(review_version=self.version)


class PrivacyAuthority:
    def __init__(self, generation: int = 1, closed: bool = False) -> None:
        self.current_generation = generation
        self.closed = closed

    def require_open(self) -> None:
        if self.closed:
            raise PermissionError("privacy_authority_closed")


def _bound_route(now: datetime) -> SearchRouteAuthorization:
    subject_id = UUID("00000000-0000-4000-8000-000000000701")
    household_id = UUID("00000000-0000-4000-8000-000000000702")
    consent_id = UUID("00000000-0000-4000-8000-000000000703")
    return route(subject_id=subject_id).model_copy(
        update={
            "request_id": UUID("00000000-0000-4000-8000-000000000704"),
            "household_id": household_id,
            "consent_receipt_id": consent_id,
            "pricing_version": "openai-web-search-2026-08-27",
            "issued_at": now,
            "expires_at": now + timedelta(seconds=29),
        }
    )


def _insert_household_subject_and_consent(
    db: Any,
    route_authorization: SearchRouteAuthorization,
    now: datetime,
) -> None:
    db.exec_driver_sql(
        "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) VALUES(?,?,?,?)",
        (
            str(route_authorization.household_id),
            b"household",
            "Asia/Singapore",
            utc_storage(now),
        ),
    )
    db.exec_driver_sql(
        "INSERT INTO subjects "
        "(id,household_id,guardian_id,guardian_generation,profile_class,"
        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
        "active,authority_generation,version,next_reenrollment_reminder_at,"
        "created_at,updated_at,revoked_at) VALUES "
        "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(route_authorization.subject_id),
            str(route_authorization.household_id),
            None,
            0,
            "adult",
            b"adult",
            None,
            json.dumps([str(route_authorization.consent_receipt_id)]).encode("ascii"),
            1,
            route_authorization.subject_authority_generation,
            1,
            None,
            utc_storage(now),
            utc_storage(now),
            None,
        ),
    )
    db.exec_driver_sql(
        "INSERT INTO consent_receipts "
        "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,"
        "purpose,granted,policy_version,disclosure_version,commitment_key_id,"
        "receipt_hmac,created_at,expires_at) VALUES "
        "(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(route_authorization.consent_receipt_id),
            str(route_authorization.household_id),
            str(route_authorization.subject_id),
            str(route_authorization.subject_id),
            None,
            None,
            "web_search",
            1,
            "phase1-v1",
            "web-search-disclosure-v1",
            "consent-test-key",
            b"c" * 32,
            utc_storage(now),
            None,
        ),
    )


def _real_prerequisites() -> SqlSearchRouteAuthoritativePrerequisites:
    return SqlSearchRouteAuthoritativePrerequisites(
        provider_reviews=ProviderReviews(),
        citation_compliance=CitationCompliance(),
        privacy_authority=PrivacyAuthority(),
        policy_versions=StaticSearchPolicyVersion("policy-v1"),
    )


@pytest.mark.asyncio
async def test_adapter_authorizer_revalidates_route_and_returns_consumed_claim_before_io() -> None:
    db = Db()
    uow_factory = UowFactory(db)
    repo = SqlSearchRouteAuthorizations()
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
    await repo.persist_issued_in_uow(Uow(db), authorized_route)
    prerequisites = Prerequisites()

    request = await SearchRouteAdapterAuthorizer(
        uow_factory=uow_factory,
        routes=repo,
        prerequisites=prerequisites,
        clock=lambda: NOW,
    ).authorize(
        route_authorization_id=authorized_route.route_authorization_id,
        turn_id=authorized_route.turn_id,
        query_fragment="current weather",
        locale="en",
        freshness_need="current",
        result_cap=8,
        pass_number=1,
    )

    assert isinstance(request, SanitizedSearchRequest)
    assert prerequisites.checked == [authorized_route]
    assert uow_factory.uow.committed is True
    assert request.route_authorization_id == authorized_route.route_authorization_id
    assert (
        request.route_consumption.route_authorization_id == authorized_route.route_authorization_id
    )
    assert request.route_consumption.request_id == authorized_route.request_id
    assert request.route_consumption.attempt_id == authorized_route.attempt_id
    assert request.route_consumption.budget_reservation_id == authorized_route.budget_reservation_id
    assert request.route_consumption.mode == "controlled"
    assert request.route_consumption.experimental_parent_capability_id is None
    assert request.route_consumption.pass_number == 1
    assert request.mode == "controlled"
    assert request.experimental_parent_capability_id is None
    assert request.route_consumption.expires_at == authorized_route.expires_at
    assert (
        "search.route.consume",
        str(authorized_route.route_authorization_id),
        str(authorized_route.attempt_id),
    ) in db.idempotency


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure",
    [
        "search_route_subject_authority_stale",
        "search_route_consent_stale",
        "search_route_privacy_generation_stale",
        "search_route_provider_review_stale",
        "search_route_citation_review_stale",
        "search_route_budget_binding_mismatch",
    ],
)
async def test_adapter_authorizer_rejects_stale_prerequisites_before_consumption(
    failure: str,
) -> None:
    db = Db()
    uow_factory = UowFactory(db)
    repo = SqlSearchRouteAuthorizations()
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
    await repo.persist_issued_in_uow(Uow(db), authorized_route)

    with pytest.raises(PermissionError, match=failure):
        await SearchRouteAdapterAuthorizer(
            uow_factory=uow_factory,
            routes=repo,
            prerequisites=Prerequisites(failure),
            clock=lambda: NOW,
        ).authorize(
            route_authorization_id=authorized_route.route_authorization_id,
            turn_id=authorized_route.turn_id,
            query_fragment="current weather",
            locale="en",
            freshness_need="current",
            result_cap=8,
            pass_number=1,
        )

    assert uow_factory.uow.committed is False
    assert uow_factory.uow.rolled_back is True
    assert db.idempotency == set()


@pytest.mark.asyncio
async def test_adapter_authorizer_enforces_single_use_claim() -> None:
    db = Db()
    repo = SqlSearchRouteAuthorizations()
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
    await repo.persist_issued_in_uow(Uow(db), authorized_route)

    async def authorize_once() -> SanitizedSearchRequest:
        return await SearchRouteAdapterAuthorizer(
            uow_factory=UowFactory(db),
            routes=repo,
            prerequisites=Prerequisites(),
            clock=lambda: NOW,
        ).authorize(
            route_authorization_id=authorized_route.route_authorization_id,
            turn_id=authorized_route.turn_id,
            query_fragment="current weather",
            locale="en",
            freshness_need="current",
            result_cap=8,
            pass_number=1,
        )

    await authorize_once()
    with pytest.raises(PermissionError, match="search_route_authorization_consumed"):
        await authorize_once()


@pytest.mark.asyncio
async def test_sql_authorizer_denies_unknown_subject_state_before_consumption(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    now = clock.now()
    authorized_route = _bound_route(now)
    try:
        with engine.begin() as connection:
            _insert_search_budget_reservation(
                connection,
                reservation_id=authorized_route.budget_reservation_id,
                request_id=authorized_route.request_id,
                attempt_id=authorized_route.attempt_id,
                transport_phase="not_claimed",
                now=now,
            )
        async with uow_factory() as uow:
            await SqlSearchRouteAuthorizations().persist_issued_in_uow(uow, authorized_route)
            await uow.commit()

        with pytest.raises(PermissionError, match="search_route_subject_authority_stale"):
            await SearchRouteAdapterAuthorizer(
                uow_factory=uow_factory,
                routes=SqlSearchRouteAuthorizations(),
                prerequisites=_real_prerequisites(),
                clock=clock.now,
            ).authorize(
                route_authorization_id=authorized_route.route_authorization_id,
                turn_id=authorized_route.turn_id,
                query_fragment="current weather",
                locale="en",
                freshness_need="current",
                result_cap=8,
                pass_number=1,
            )

        with engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM idempotency_receipts "
                    "WHERE operation='search.route.consume'"
                ).scalar_one()
                == 0
            )
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_sql_authorizer_revalidates_current_subject_consent_budget_reviews_and_consumes(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    now = clock.now()
    authorized_route = _bound_route(now)
    try:
        with engine.begin() as connection:
            _insert_household_subject_and_consent(connection, authorized_route, now)
            _insert_search_budget_reservation(
                connection,
                reservation_id=authorized_route.budget_reservation_id,
                request_id=authorized_route.request_id,
                attempt_id=authorized_route.attempt_id,
                transport_phase="not_claimed",
                now=now,
            )
        async with uow_factory() as uow:
            await SqlSearchRouteAuthorizations().persist_issued_in_uow(uow, authorized_route)
            await uow.commit()

        request = await SearchRouteAdapterAuthorizer(
            uow_factory=uow_factory,
            routes=SqlSearchRouteAuthorizations(),
            prerequisites=_real_prerequisites(),
            clock=clock.now,
        ).authorize(
            route_authorization_id=authorized_route.route_authorization_id,
            turn_id=authorized_route.turn_id,
            query_fragment="current weather",
            locale="en",
            freshness_need="current",
            result_cap=8,
            pass_number=1,
        )

        assert request.route_consumption.request_id == authorized_route.request_id
        assert request.mode == "controlled"
        assert request.route_consumption.mode == "controlled"
        async with uow_factory() as uow:
            await _real_prerequisites().require_current_for_dispatch_in_uow(
                uow,
                authorized_route,
                now,
            )
            await uow.rollback()
        with engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM idempotency_receipts "
                    "WHERE operation='search.route.consume'"
                ).scalar_one()
                == 1
            )
            budget = connection.exec_driver_sql(
                "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                (str(authorized_route.budget_reservation_id),),
            ).one()
            call = connection.exec_driver_sql(
                "SELECT id,request_id,attempt_id,authorization_id,budget_reservation_id,"
                "purpose,provider,model,category,outcome,transport_phase,"
                "request_hmac_key_id,request_hmac_b64 "
                "FROM provider_calls WHERE budget_reservation_id=?",
                (str(authorized_route.budget_reservation_id),),
            ).one()
        assert tuple(budget) == ("reserved", "claim_begun")
        assert tuple(call) == (
            str(request.route_consumption.provider_call_id),
            str(authorized_route.request_id),
            str(authorized_route.attempt_id),
            str(authorized_route.route_authorization_id),
            str(authorized_route.budget_reservation_id),
            "web_search",
            "openai",
            "gpt-5.6-sol",
            "web_search",
            "started",
            "claim_begun",
            authorized_route.request_commitment.key_id,
            authorized_route.request_commitment.value_b64,
        )
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_sql_authorizer_provider_call_failure_rolls_back_consumption_and_budget_claim(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    now = clock.now()
    authorized_route = _bound_route(now)
    try:
        with engine.begin() as connection:
            _insert_household_subject_and_consent(connection, authorized_route, now)
            _insert_search_budget_reservation(
                connection,
                reservation_id=authorized_route.budget_reservation_id,
                request_id=authorized_route.request_id,
                attempt_id=authorized_route.attempt_id,
                transport_phase="not_claimed",
                now=now,
            )
            connection.exec_driver_sql(
                "CREATE TRIGGER fail_search_provider_call_insert "
                "BEFORE INSERT ON provider_calls "
                "WHEN NEW.purpose='web_search' "
                "BEGIN SELECT RAISE(ABORT,'synthetic search provider call failure'); END"
            )
        async with uow_factory() as uow:
            await SqlSearchRouteAuthorizations().persist_issued_in_uow(uow, authorized_route)
            await uow.commit()

        with pytest.raises(PermissionError, match="search_provider_call_claim_conflict"):
            await SearchRouteAdapterAuthorizer(
                uow_factory=uow_factory,
                routes=SqlSearchRouteAuthorizations(),
                prerequisites=_real_prerequisites(),
                clock=clock.now,
            ).authorize(
                route_authorization_id=authorized_route.route_authorization_id,
                turn_id=authorized_route.turn_id,
                query_fragment="current weather",
                locale="en",
                freshness_need="current",
                result_cap=8,
                pass_number=1,
            )

        with engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM idempotency_receipts "
                    "WHERE operation='search.route.consume'"
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM provider_calls").scalar_one() == 0
            )
            assert tuple(
                connection.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(authorized_route.budget_reservation_id),),
                ).one()
            ) == ("reserved", "not_claimed")
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_sql_authorizer_concurrent_consumers_create_exactly_one_claim(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    now = clock.now()
    authorized_route = _bound_route(now)
    try:
        with engine.begin() as connection:
            _insert_household_subject_and_consent(connection, authorized_route, now)
            _insert_search_budget_reservation(
                connection,
                reservation_id=authorized_route.budget_reservation_id,
                request_id=authorized_route.request_id,
                attempt_id=authorized_route.attempt_id,
                transport_phase="not_claimed",
                now=now,
            )
        async with uow_factory() as uow:
            await SqlSearchRouteAuthorizations().persist_issued_in_uow(uow, authorized_route)
            await uow.commit()

        async def consume() -> SanitizedSearchRequest | str:
            try:
                return await SearchRouteAdapterAuthorizer(
                    uow_factory=uow_factory,
                    routes=SqlSearchRouteAuthorizations(),
                    prerequisites=_real_prerequisites(),
                    clock=clock.now,
                ).authorize(
                    route_authorization_id=authorized_route.route_authorization_id,
                    turn_id=authorized_route.turn_id,
                    query_fragment="current weather",
                    locale="en",
                    freshness_need="current",
                    result_cap=8,
                    pass_number=1,
                )
            except PermissionError as error:
                return str(error)

        first, second = await asyncio.gather(consume(), consume())
        successes = [item for item in (first, second) if isinstance(item, SanitizedSearchRequest)]
        failures = [item for item in (first, second) if isinstance(item, str)]

        assert len(successes) == 1
        assert failures == ["search_route_authorization_consumed"]
        with engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM idempotency_receipts "
                    "WHERE operation='search.route.consume'"
                ).scalar_one()
                == 1
            )
            assert (
                connection.exec_driver_sql("SELECT count(*) FROM provider_calls").scalar_one() == 1
            )
            assert tuple(
                connection.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(authorized_route.budget_reservation_id),),
                ).one()
            ) == ("reserved", "claim_begun")
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_adapter_authorizer_derives_experimental_parent_and_child_modes() -> None:
    db = Db()
    repo = SqlSearchRouteAuthorizations()
    parent_capability = UUID(int=2999)
    parent = route().model_copy(
        update={"experimental_parent_capability_id": parent_capability, "pass_cap": 2}
    )
    child = route(attempt_id=UUID(int=2002)).model_copy(
        update={
            "route_authorization_id": UUID(int=2001),
            "request_id": UUID(int=2010),
            "budget_reservation_id": UUID(int=2008),
            "idempotency_key": UUID(int=2009),
            "experimental_parent_capability_id": parent_capability,
            "pass_number": 2,
            "pass_cap": 2,
        }
    )
    for item in (parent, child):
        db.budgets[str(item.budget_reservation_id)] = (
            str(item.request_id),
            str(item.attempt_id),
            item.provider,
            item.model,
            item.purpose,
            item.pricing_version,
            "reserved",
        )
        await repo.persist_issued_in_uow(Uow(db), item)

    parent_request = await SearchRouteAdapterAuthorizer(
        uow_factory=UowFactory(db),
        routes=repo,
        prerequisites=Prerequisites(),
        clock=lambda: NOW,
    ).authorize(
        route_authorization_id=parent.route_authorization_id,
        turn_id=parent.turn_id,
        query_fragment="current weather",
        locale="en",
        freshness_need="current",
        result_cap=8,
        pass_number=1,
    )
    child_request = await SearchRouteAdapterAuthorizer(
        uow_factory=UowFactory(db),
        routes=repo,
        prerequisites=Prerequisites(),
        clock=lambda: NOW,
    ).authorize(
        route_authorization_id=child.route_authorization_id,
        turn_id=child.turn_id,
        query_fragment="current weather",
        locale="en",
        freshness_need="current",
        result_cap=8,
        pass_number=2,
    )

    assert parent_request.mode == "experimental_multi_pass"
    assert parent_request.experimental_parent_capability_id == parent_capability
    assert parent_request.route_consumption.mode == "experimental_multi_pass"
    assert child_request.mode == "experimental_multi_pass"
    assert child_request.experimental_parent_capability_id == parent_capability
    assert child_request.route_consumption.experimental_parent_capability_id == (parent_capability)


@pytest.mark.asyncio
async def test_adapter_authorizer_rejects_invalid_parent_pass_shape_before_consumption() -> None:
    db = Db()
    repo = SqlSearchRouteAuthorizations()
    malformed = route().model_copy(
        update={
            "experimental_parent_capability_id": UUID(int=999),
            "pass_number": 1,
            "pass_cap": 1,
        }
    )
    db.budgets[str(malformed.budget_reservation_id)] = (
        str(malformed.request_id),
        str(malformed.attempt_id),
        malformed.provider,
        malformed.model,
        malformed.purpose,
        malformed.pricing_version,
        "reserved",
    )
    await repo.persist_issued_in_uow(Uow(db), malformed)

    with pytest.raises(PermissionError, match="search_route_mode_shape_mismatch"):
        await SearchRouteAdapterAuthorizer(
            uow_factory=UowFactory(db),
            routes=repo,
            prerequisites=Prerequisites(),
            clock=lambda: NOW,
        ).authorize(
            route_authorization_id=malformed.route_authorization_id,
            turn_id=malformed.turn_id,
            query_fragment="current weather",
            locale="en",
            freshness_need="current",
            result_cap=8,
            pass_number=1,
        )

    assert db.idempotency == set()


@pytest.mark.asyncio
async def test_adapter_authorizer_rejects_caller_supplied_mode_substitution() -> None:
    db = Db()
    repo = SqlSearchRouteAuthorizations()
    controlled_route = route()
    db.budgets[str(controlled_route.budget_reservation_id)] = (
        str(controlled_route.request_id),
        str(controlled_route.attempt_id),
        controlled_route.provider,
        controlled_route.model,
        controlled_route.purpose,
        controlled_route.pricing_version,
        "reserved",
    )
    await repo.persist_issued_in_uow(Uow(db), controlled_route)

    with pytest.raises(TypeError, match="unexpected keyword argument"):
        await SearchRouteAdapterAuthorizer(
            uow_factory=UowFactory(db),
            routes=repo,
            prerequisites=Prerequisites(),
            clock=lambda: NOW,
        ).authorize(
            route_authorization_id=controlled_route.route_authorization_id,
            turn_id=controlled_route.turn_id,
            query_fragment="current weather",
            locale="en",
            freshness_need="current",
            result_cap=8,
            mode="experimental_multi_pass",  # type: ignore[call-arg]
            pass_number=1,
        )

    assert db.idempotency == set()
