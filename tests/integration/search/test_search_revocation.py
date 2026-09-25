from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.base import Commitment, canonical_bytes
from tuntun_contracts.budget import BudgetReservationRequest, WebSearchUsageUnits
from tuntun_contracts.search import SanitizedSearchRequest, SearchRouteAuthorization
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.identity_repositories import SqlProviderCallsRevocationPort
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.resilience import CircuitBreaker
from tuntun_core.services.search.provider_execution import SearchProviderExecutionAuthority
from tuntun_core.services.search.route_authorization import (
    SearchActiveTaskRegistry,
    SearchRouteConsentRevocationHandler,
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteRevocationWorker,
    SqlSearchRouteAuthorizations,
    release_and_delete_proven_unsent_search_routes_in_transaction,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

from tests.integration.search.test_search_route_persistence import Db, Uow

pytest_plugins = ("tests.fixtures.budget",)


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
        request_id=UUID(int=identifier + 400),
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
        purpose="web_search",
        provider="openai",
        model="gpt-5.6-sol",
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version="openai-web-search-2026-08-27",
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
    def __init__(
        self,
        subject_id: UUID,
        purpose: str = "web_search",
        *,
        receipt_id: UUID | None = None,
    ) -> None:
        self.id = UUID(int=9999) if receipt_id is None else receipt_id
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

    def cancel_subject(self, subject_id: UUID, purpose: str) -> int:
        return 1 if self.cancel_subject_after_commit(subject_id, purpose) else 0


class CommitSignalProbe:
    def __init__(self) -> None:
        self.offer_count = 0

    def offer_nowait(self) -> None:
        self.offer_count += 1


class ConservativeSettlements:
    def __init__(self) -> None:
        self.subjects: list[UUID] = []

    def settle_subject_after_commit(self, subject_id: UUID, purpose: str) -> None:
        assert purpose == "web_search"
        self.subjects.append(subject_id)


def _insert_search_budget_reservation(
    tx: UnitOfWorkProtocol,
    *,
    reservation_id: UUID,
    request_id: UUID,
    attempt_id: UUID,
    transport_phase: str,
    now: datetime,
) -> None:
    tx.exec_driver_sql(
        "INSERT INTO budget_reservations "
        "(id,request_id,attempt_id,month_key,category,provider,model,outcome,"
        "reserved_micros_sgd,charged_micros_sgd,usage_ceiling_json,price_snapshot_json,"
        "primary_accounting_basis,missing_evidence_policy,pricing_version,price_source_sha256,"
        "fx_version,fx_source_sha256,pricing_commitment_key_id,pricing_commitment_hmac_b64,"
        "estimate_overrun,state,gateway_ordering_version,transport_phase,created_at,expires_at,"
        "settled_at,reconciled_at) VALUES "
        "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
        (
            str(reservation_id),
            str(request_id),
            str(attempt_id),
            "2026-09",
            "web_search",
            "openai",
            "gpt-5.6-sol",
            "allow",
            100,
            None,
            '{"category":"web_search","input_tokens":1,"output_tokens":1,"web_search_calls":1}',
            "{}",
            "provider_reported_exact",
            "conservative_full_reservation",
            "openai-web-search-2026-08-27",
            "a" * 64,
            "test-fx-v1",
            "b" * 64,
            "pricing-test-key",
            "A" * 43 + "=",
            0,
            "reserved" if transport_phase in {"not_claimed", "claim_begun"} else "sent",
            1,
            transport_phase,
            utc_storage(now),
            utc_storage(now + timedelta(minutes=5)),
        ),
    )


def _insert_started_search_provider_call(
    tx: UnitOfWorkProtocol,
    *,
    call_id: UUID,
    reservation_id: UUID,
    request_id: UUID,
    attempt_id: UUID,
    authorization_id: UUID,
    transport_phase: str,
    now: datetime,
) -> None:
    tx.exec_driver_sql(
        "INSERT INTO provider_calls "
        "(id,request_id,attempt_id,authorization_id,budget_reservation_id,purpose,"
        "provider,model,request_hmac_key_id,request_hmac_b64,category,outcome,"
        "gateway_ordering_version,transport_phase,started_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(call_id),
            str(request_id),
            str(attempt_id),
            str(authorization_id),
            str(reservation_id),
            "web_search",
            "openai",
            "gpt-5.6-sol",
            "provider-request-v1",
            "A" * 43 + "=",
            "web_search",
            "started",
            1,
            transport_phase,
            utc_storage(now),
        ),
    )


def _provider_revocation_rows(engine, call_id: UUID, reservation_id: UUID):
    with engine.connect() as connection:
        call = connection.exec_driver_sql(
            "SELECT outcome,transport_phase,finished_at FROM provider_calls WHERE id=?",
            (str(call_id),),
        ).one()
        reservation = connection.exec_driver_sql(
            "SELECT state,transport_phase,charged_micros_sgd,coalesce(settled_at,reconciled_at) "
            "FROM budget_reservations WHERE id=?",
            (str(reservation_id),),
        ).one()
    return tuple(call), tuple(reservation)


def _budget_phase_row(engine, reservation_id: UUID) -> tuple[str, str, int | None, str | None]:
    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,transport_phase,charged_micros_sgd,reconciled_at "
            "FROM budget_reservations WHERE id=?",
            (str(reservation_id),),
        ).one()
    state, phase, charged, reconciled_at = tuple(row)
    return str(state), str(phase), charged, reconciled_at


def _budget_row(engine, reservation_id: UUID) -> dict[str, object]:
    with engine.connect() as connection:
        return dict(
            connection.exec_driver_sql(
                "SELECT * FROM budget_reservations WHERE id=?",
                (str(reservation_id),),
            )
            .mappings()
            .one()
        )


def _consume_markers(engine, route_authorization_id: UUID) -> tuple[tuple[object, ...], ...]:
    with engine.connect() as connection:
        rows = connection.exec_driver_sql(
            "SELECT operation,scope,idempotency_key,state FROM idempotency_receipts "
            "WHERE operation='search.route.consume' AND scope=? ORDER BY idempotency_key",
            (str(route_authorization_id),),
        ).fetchall()
    return tuple(tuple(row) for row in rows)


def _insert_consumption_marker(
    tx: UnitOfWorkProtocol,
    *,
    receipt_id: UUID,
    route_authorization_id: UUID,
    attempt_id: UUID,
    now: datetime,
    expires_at: datetime,
) -> None:
    tx.exec_driver_sql(
        "INSERT INTO idempotency_receipts"
        "(id,operation,scope,idempotency_key,state,first_seen_at,last_seen_at,expires_at) "
        "VALUES(?, 'search.route.consume', ?, ?, 'consumed', ?, ?, ?)",
        (
            str(receipt_id),
            str(route_authorization_id),
            str(attempt_id),
            utc_storage(now),
            utc_storage(now),
            utc_storage(expires_at),
        ),
    )


class _UnreachedSearchExecutionDependencies:
    async def require_current_for_dispatch_in_uow(self, *args, **kwargs) -> None:
        raise AssertionError("deleted route replay reached prerequisites")

    async def release_unsent(self, *args, **kwargs) -> None:
        raise AssertionError("deleted route replay reached budget release")

    async def settle(self, *args, **kwargs) -> None:
        raise AssertionError("deleted route replay reached settlement")

    async def send_preclaimed(self, *args, **kwargs) -> None:
        raise AssertionError("deleted route replay reached gateway")

    def require_pricing_snapshot(self, *args, **kwargs) -> None:
        raise AssertionError("deleted route replay reached pricing evidence")


def test_consent_revocation_requires_explicit_search_effect_path() -> None:
    with pytest.raises(TypeError):
        SearchRouteConsentRevocationHandler(SqlSearchRouteAuthorizations())


@pytest.mark.asyncio
async def test_revocation_invalidates_issued_unconsumed_route_before_next_egress() -> None:
    db = Db()
    repo = SqlSearchRouteAuthorizations()
    target = UUID(int=10)
    revoked = route(1000, target)
    other = route(1100, UUID(int=11))
    for item in (revoked, other):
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
    handler = SearchRouteConsentRevocationHandler(
        repo,
        SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
    )
    await handler.apply_in_uow(
        Uow(db),
        Receipt(target),
        object(),
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
        replaced_receipt_id=uuid4(),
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
    db.budgets[str(revoked.budget_reservation_id)] = (
        str(revoked.request_id),
        str(revoked.attempt_id),
        revoked.provider,
        revoked.model,
        revoked.purpose,
        revoked.pricing_version,
        "reserved",
    )
    await repo.persist_issued_in_uow(Uow(db), revoked)
    active_tasks = ActiveSearchTasks({subject_id})
    outbox = SearchRouteRevocationOutbox()
    effects = SearchRouteRevocationEffects(outbox)
    uow = Uow(db)

    await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
        uow,
        Receipt(subject_id),
        object(),
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
        replaced_receipt_id=uuid4(),
    )

    assert uow.signals == ["search_route_revocation"]
    assert active_tasks.cancelled_subjects == []
    assert active_tasks.provider_recall_claimed is False
    assert await outbox.pending_count_in_uow(Uow(db)) == 1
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
    db.budgets[str(consumed.budget_reservation_id)] = (
        str(consumed.request_id),
        str(consumed.attempt_id),
        consumed.provider,
        consumed.model,
        consumed.purpose,
        consumed.pricing_version,
        "reserved",
    )
    await repo.persist_issued_in_uow(Uow(db), consumed)
    await repo.consume_once_in_uow(
        Uow(db),
        consumed.route_authorization_id,
        datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
    )
    active_tasks = ActiveSearchTasks({subject_id})
    outbox = SearchRouteRevocationOutbox()
    effects = SearchRouteRevocationEffects(outbox)
    uow = Uow(db)

    await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
        uow,
        Receipt(subject_id),
        object(),
        datetime(2026, 8, 27, 12, 0, 2, tzinfo=UTC),
        replaced_receipt_id=uuid4(),
    )

    assert uow.signals == ["search_route_revocation"]
    assert active_tasks.cancelled_subjects == []
    assert active_tasks.provider_recall_claimed is False
    assert await outbox.pending_count_in_uow(Uow(db)) == 1


@pytest.mark.asyncio
async def test_revocation_rollback_does_not_cancel_active_search_or_enqueue_outbox(
    migrated_sqlcipher_engine,
    clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    subject_id = UUID("00000000-0000-4000-8000-000000000621")
    now = clock.now()
    route_authorization = route(1600, subject_id)
    with engine.begin() as connection:
        _insert_search_budget_reservation(
            connection,
            reservation_id=route_authorization.budget_reservation_id,
            request_id=route_authorization.request_id,
            attempt_id=route_authorization.attempt_id,
            transport_phase="not_claimed",
            now=now,
        )
    repo = SqlSearchRouteAuthorizations()
    outbox = SearchRouteRevocationOutbox(cast(IdentityUnitOfWorkFactory, uow_factory))
    effects = SearchRouteRevocationEffects(outbox)
    registry = SearchActiveTaskRegistry()
    active = ActiveSearchTasks({subject_id})
    registry.register("fixture", active)
    budget_guard = BudgetGuard(
        uow_factory,
        clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    worker = SearchRouteRevocationWorker(
        outbox,
        registry,
        SqlProviderCallsRevocationPort(
            cast(IdentityUnitOfWorkFactory, uow_factory),
            clock.now,
            budget_guard,
        ),
        clock,
    )
    uow_factory.register_commit_signal("search_route_revocation", worker)
    try:
        async with uow_factory() as uow:
            await repo.persist_issued_in_uow(uow, route_authorization)
            await uow.commit()
        async with uow_factory() as uow:
            await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
                uow,
                Receipt(subject_id),
                object(),
                clock.now(),
                replaced_receipt_id=uuid4(),
            )
            await uow.rollback()

        assert await outbox.pending_count() == 0
        assert await worker.run_one_periodic_drain() == 0
        assert active.cancelled_subjects == []
        assert _budget_phase_row(engine, route_authorization.budget_reservation_id) == (
            "reserved",
            "not_claimed",
            None,
            None,
        )
        async with uow_factory() as uow:
            assert (
                await repo.require_issued_in_uow(
                    uow,
                    route_authorization.route_authorization_id,
                )
                == route_authorization
            )
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_consent_revocation_releases_unconsumed_search_budget_in_same_transaction(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    subject_id = UUID("00000000-0000-4000-8000-000000000641")
    now = clock.now()
    route_authorization = route(1800, subject_id).model_copy(
        update={"issued_at": now, "expires_at": now + timedelta(seconds=30)}
    )
    repo = SqlSearchRouteAuthorizations()
    outbox = SearchRouteRevocationOutbox(cast(IdentityUnitOfWorkFactory, uow_factory))
    effects = SearchRouteRevocationEffects(outbox)
    signal = CommitSignalProbe()
    uow_factory.register_commit_signal("search_route_revocation", signal)
    try:
        with engine.begin() as connection:
            _insert_search_budget_reservation(
                connection,
                reservation_id=route_authorization.budget_reservation_id,
                request_id=route_authorization.request_id,
                attempt_id=route_authorization.attempt_id,
                transport_phase="not_claimed",
                now=now,
            )
        async with uow_factory() as uow:
            await repo.persist_issued_in_uow(uow, route_authorization)
            await uow.commit()

        async with uow_factory() as uow:
            await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
                uow,
                Receipt(subject_id),
                object(),
                clock.now(),
                replaced_receipt_id=uuid4(),
            )
            await uow.commit()

        assert signal.offer_count == 1
        assert _budget_phase_row(engine, route_authorization.budget_reservation_id)[0:3] == (
            "released",
            "finished",
            None,
        )
        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="unknown_search_route_authorization"):
                await repo.require_issued_in_uow(
                    uow,
                    route_authorization.route_authorization_id,
                )
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_consent_revocation_retains_settled_search_route_and_budget(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    subject_id = UUID("00000000-0000-4000-8000-000000000661")
    other_subject_id = UUID("00000000-0000-4000-8000-000000000662")
    now = clock.now()
    target = route(2000, subject_id).model_copy(
        update={"issued_at": now, "expires_at": now + timedelta(seconds=30)}
    )
    other = route(2100, other_subject_id).model_copy(
        update={"issued_at": now, "expires_at": now + timedelta(seconds=30)}
    )
    repo = SqlSearchRouteAuthorizations()
    outbox = SearchRouteRevocationOutbox(cast(IdentityUnitOfWorkFactory, uow_factory))
    effects = SearchRouteRevocationEffects(outbox)
    signal = CommitSignalProbe()
    uow_factory.register_commit_signal("search_route_revocation", signal)
    try:
        with engine.begin() as connection:
            for candidate in (target, other):
                _insert_search_budget_reservation(
                    connection,
                    reservation_id=candidate.budget_reservation_id,
                    request_id=candidate.request_id,
                    attempt_id=candidate.attempt_id,
                    transport_phase="not_claimed",
                    now=now,
                )
            connection.exec_driver_sql(
                "UPDATE budget_reservations SET state='settled',"
                "transport_phase='finished',charged_micros_sgd=100,settled_at=? WHERE id=?",
                (utc_storage(now), str(target.budget_reservation_id)),
            )
        async with uow_factory() as uow:
            await repo.persist_issued_in_uow(uow, other)
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (
                    repo._key(target.route_authorization_id),
                    canonical_bytes(target).decode("utf-8"),
                    utc_storage(target.issued_at),
                ),
            )
        budget_before = _budget_row(engine, target.budget_reservation_id)

        async with uow_factory() as uow:
            await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
                uow,
                Receipt(subject_id),
                object(),
                clock.now(),
                replaced_receipt_id=uuid4(),
            )
            await uow.commit()

        assert signal.offer_count == 1
        assert await outbox.pending_count() == 1
        assert _budget_row(engine, target.budget_reservation_id) == budget_before
        async with uow_factory() as uow:
            assert await repo.require_issued_in_uow(uow, target.route_authorization_id) == target
            assert await repo.require_issued_in_uow(uow, other.route_authorization_id) == other
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_consumed_unsent_cleanup_removes_exact_marker_and_rejects_replay(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    subject_id = UUID("00000000-0000-4000-8000-000000000671")
    now = clock.now()
    route_authorization = route(2200, subject_id).model_copy(
        update={"issued_at": now, "expires_at": now + timedelta(seconds=30)}
    )
    repo = SqlSearchRouteAuthorizations()
    outbox = SearchRouteRevocationOutbox(cast(IdentityUnitOfWorkFactory, uow_factory))
    effects = SearchRouteRevocationEffects(outbox)
    signal = CommitSignalProbe()
    uow_factory.register_commit_signal("search_route_revocation", signal)
    unrelated_route_id = UUID("00000000-0000-4000-8000-000000000672")
    unrelated_attempt_id = UUID("00000000-0000-4000-8000-000000000673")
    try:
        with engine.begin() as connection:
            _insert_search_budget_reservation(
                connection,
                reservation_id=route_authorization.budget_reservation_id,
                request_id=route_authorization.request_id,
                attempt_id=route_authorization.attempt_id,
                transport_phase="not_claimed",
                now=now,
            )
            _insert_consumption_marker(
                connection,
                receipt_id=UUID("00000000-0000-4000-8000-000000000674"),
                route_authorization_id=unrelated_route_id,
                attempt_id=unrelated_attempt_id,
                now=now,
                expires_at=now + timedelta(minutes=1),
            )
        async with uow_factory() as uow:
            await repo.persist_issued_in_uow(uow, route_authorization)
            await uow.commit()
        async with uow_factory() as uow:
            _, claim = await repo.consume_for_adapter_in_uow(
                uow,
                route_authorization.route_authorization_id,
                clock.now(),
            )
            await uow.commit()
        request = SanitizedSearchRequest(
            schema_version="1.0",
            turn_id=route_authorization.turn_id,
            query_fragment="old authorized request",
            locale="en",
            freshness_need="current",
            result_cap=8,
            mode="controlled",
            experimental_parent_capability_id=None,
            pass_number=1,
            route_authorization_id=route_authorization.route_authorization_id,
            route_consumption=claim,
        )

        async with uow_factory() as uow:
            await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
                uow,
                Receipt(subject_id),
                object(),
                clock.now(),
                replaced_receipt_id=uuid4(),
            )
            await uow.commit()

        assert signal.offer_count == 1
        assert _consume_markers(engine, route_authorization.route_authorization_id) == ()
        assert _consume_markers(engine, unrelated_route_id) == (
            (
                "search.route.consume",
                str(unrelated_route_id),
                str(unrelated_attempt_id),
                "consumed",
            ),
        )
        assert _provider_revocation_rows(
            engine,
            claim.provider_call_id,
            route_authorization.budget_reservation_id,
        ) == (
            ("cancelled", "finished", utc_storage(clock.now())),
            ("released", "finished", None, utc_storage(clock.now())),
        )
        dependencies = _UnreachedSearchExecutionDependencies()
        authority = SearchProviderExecutionAuthority(
            uow_factory=uow_factory,
            routes=repo,
            prerequisites=dependencies,
            budget=dependencies,
            gateway=dependencies,
            budget_evidence=dependencies,
            clock=clock,
            commitment_root=b"r" * 32,
            provider_circuit_breaker=CircuitBreaker(
                clock=clock,
                transient_errors=(TimeoutError,),
                failure_threshold=2,
                recovery_timeout_seconds=30,
            ),
        )
        with pytest.raises(PermissionError, match="unknown_search_route_authorization"):
            await authority.execute(
                request,
                request_body=b"must not send",
                invoke=lambda: None,
                observe=lambda _: None,
            )
        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="search_route_budget_attempt_mismatch"):
                await repo.persist_issued_in_uow(uow, route_authorization)
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "anomaly",
    ("missing_marker", "stray_unconsumed_marker", "stray_attempt_marker", "crossed_call"),
)
async def test_proven_unsent_cleanup_fails_closed_on_claim_integrity_anomaly(
    migrated_sqlcipher_engine,
    clock,
    anomaly: str,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    subject_id = UUID("00000000-0000-4000-8000-000000000681")
    now = clock.now()
    route_authorization = route(2300, subject_id).model_copy(
        update={"issued_at": now, "expires_at": now + timedelta(seconds=30)}
    )
    repo = SqlSearchRouteAuthorizations()
    try:
        with engine.begin() as connection:
            _insert_search_budget_reservation(
                connection,
                reservation_id=route_authorization.budget_reservation_id,
                request_id=route_authorization.request_id,
                attempt_id=route_authorization.attempt_id,
                transport_phase="not_claimed",
                now=now,
            )
        async with uow_factory() as uow:
            await repo.persist_issued_in_uow(uow, route_authorization)
            await uow.commit()
        claim = None
        if anomaly != "stray_unconsumed_marker":
            async with uow_factory() as uow:
                _, claim = await repo.consume_for_adapter_in_uow(
                    uow,
                    route_authorization.route_authorization_id,
                    clock.now(),
                )
                await uow.commit()
        with engine.begin() as connection:
            if anomaly == "missing_marker":
                connection.exec_driver_sql(
                    "DELETE FROM idempotency_receipts WHERE operation='search.route.consume' "
                    "AND scope=? AND idempotency_key=?",
                    (
                        str(route_authorization.route_authorization_id),
                        str(route_authorization.attempt_id),
                    ),
                )
            elif anomaly in {"stray_unconsumed_marker", "stray_attempt_marker"}:
                _insert_consumption_marker(
                    connection,
                    receipt_id=UUID("00000000-0000-4000-8000-000000000682"),
                    route_authorization_id=route_authorization.route_authorization_id,
                    attempt_id=(
                        route_authorization.attempt_id
                        if anomaly == "stray_unconsumed_marker"
                        else UUID("00000000-0000-4000-8000-000000000683")
                    ),
                    now=now,
                    expires_at=route_authorization.expires_at,
                )
            elif anomaly == "crossed_call":
                assert claim is not None
                connection.exec_driver_sql(
                    "UPDATE provider_calls SET authorization_id=? WHERE id=?",
                    (
                        str(UUID("00000000-0000-4000-8000-000000000684")),
                        str(claim.provider_call_id),
                    ),
                )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="search_route_consumption_integrity"):
                await uow.run_sync(
                    lambda db: release_and_delete_proven_unsent_search_routes_in_transaction(
                        db,
                        now=clock.now(),
                        subject_id=subject_id,
                        purpose="web_search",
                    )
                )
            await uow.rollback()
        async with uow_factory() as uow:
            assert (
                await repo.require_issued_in_uow(
                    uow,
                    route_authorization.route_authorization_id,
                )
                == route_authorization
            )
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_consumed_unsent_cleanup_rolls_back_marker_and_replays_atomically(
    migrated_sqlcipher_engine,
    clock,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    subject_id = UUID("00000000-0000-4000-8000-000000000691")
    now = clock.now()
    route_authorization = route(2400, subject_id).model_copy(
        update={"issued_at": now, "expires_at": now + timedelta(seconds=30)}
    )
    repo = SqlSearchRouteAuthorizations()
    try:
        with engine.begin() as connection:
            _insert_search_budget_reservation(
                connection,
                reservation_id=route_authorization.budget_reservation_id,
                request_id=route_authorization.request_id,
                attempt_id=route_authorization.attempt_id,
                transport_phase="not_claimed",
                now=now,
            )
        async with uow_factory() as uow:
            await repo.persist_issued_in_uow(uow, route_authorization)
            await uow.commit()
        async with uow_factory() as uow:
            _, claim = await repo.consume_for_adapter_in_uow(
                uow,
                route_authorization.route_authorization_id,
                clock.now(),
            )
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TRIGGER fail_search_route_delete BEFORE DELETE ON runtime_settings "
                f"WHEN OLD.key='{repo._key(route_authorization.route_authorization_id)}' "
                "BEGIN SELECT RAISE(ABORT,'injected search route deletion failure'); END"
            )

        async with uow_factory() as uow:
            with pytest.raises(IntegrityError, match="injected search route deletion failure"):
                await uow.run_sync(
                    lambda db: release_and_delete_proven_unsent_search_routes_in_transaction(
                        db,
                        now=clock.now(),
                        subject_id=subject_id,
                        purpose="web_search",
                    )
                )
            await uow.rollback()
        assert _consume_markers(engine, route_authorization.route_authorization_id) == (
            (
                "search.route.consume",
                str(route_authorization.route_authorization_id),
                str(route_authorization.attempt_id),
                "consumed",
            ),
        )
        assert _provider_revocation_rows(
            engine,
            claim.provider_call_id,
            route_authorization.budget_reservation_id,
        ) == (
            ("started", "claim_begun", None),
            ("reserved", "claim_begun", None, None),
        )
        async with uow_factory() as uow:
            assert (
                await repo.require_issued_in_uow(uow, route_authorization.route_authorization_id)
                == route_authorization
            )
            await uow.rollback()

        with engine.begin() as connection:
            connection.exec_driver_sql("DROP TRIGGER fail_search_route_delete")
        async with uow_factory() as uow:
            deleted = await uow.run_sync(
                lambda db: release_and_delete_proven_unsent_search_routes_in_transaction(
                    db,
                    now=clock.now(),
                    subject_id=subject_id,
                    purpose="web_search",
                )
            )
            await uow.commit()
        assert deleted == (route_authorization.route_authorization_id,)
        assert _consume_markers(engine, route_authorization.route_authorization_id) == ()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("lost_update", ("call_close", "budget_release"))
async def test_consumed_unsent_cleanup_rolls_back_on_post_proof_cas_loss(
    migrated_sqlcipher_engine,
    clock,
    lost_update: str,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    subject_id = UUID("00000000-0000-4000-8000-000000000695")
    now = clock.now()
    route_authorization = route(2450, subject_id).model_copy(
        update={"issued_at": now, "expires_at": now + timedelta(seconds=30)}
    )
    repo = SqlSearchRouteAuthorizations()
    try:
        with engine.begin() as connection:
            _insert_search_budget_reservation(
                connection,
                reservation_id=route_authorization.budget_reservation_id,
                request_id=route_authorization.request_id,
                attempt_id=route_authorization.attempt_id,
                transport_phase="not_claimed",
                now=now,
            )
        async with uow_factory() as uow:
            await repo.persist_issued_in_uow(uow, route_authorization)
            await uow.commit()
        async with uow_factory() as uow:
            _, claim = await repo.consume_for_adapter_in_uow(
                uow,
                route_authorization.route_authorization_id,
                clock.now(),
            )
            await uow.commit()
        with engine.begin() as connection:
            if lost_update == "call_close":
                connection.exec_driver_sql(
                    "CREATE TRIGGER lose_search_call_close BEFORE UPDATE OF outcome "
                    "ON provider_calls "
                    f"WHEN OLD.id='{claim.provider_call_id}' "
                    "BEGIN SELECT RAISE(IGNORE); END"
                )
            else:
                connection.exec_driver_sql(
                    "CREATE TRIGGER lose_search_budget_release BEFORE UPDATE OF state "
                    "ON budget_reservations "
                    f"WHEN OLD.id='{route_authorization.budget_reservation_id}' "
                    "BEGIN SELECT RAISE(IGNORE); END"
                )

        async with uow_factory() as uow:
            with pytest.raises(PermissionError, match="search_route_cleanup_integrity"):
                await uow.run_sync(
                    lambda db: release_and_delete_proven_unsent_search_routes_in_transaction(
                        db,
                        now=clock.now(),
                        subject_id=subject_id,
                        purpose="web_search",
                    )
                )
            await uow.rollback()
        assert _provider_revocation_rows(
            engine,
            claim.provider_call_id,
            route_authorization.budget_reservation_id,
        ) == (
            ("started", "claim_begun", None),
            ("reserved", "claim_begun", None, None),
        )
        assert _consume_markers(engine, route_authorization.route_authorization_id) == (
            (
                "search.route.consume",
                str(route_authorization.route_authorization_id),
                str(route_authorization.attempt_id),
                "consumed",
            ),
        )
        async with uow_factory() as uow:
            assert (
                await repo.require_issued_in_uow(uow, route_authorization.route_authorization_id)
                == route_authorization
            )
            await uow.rollback()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("anomaly", (None, "missing_marker", "crossed_call"))
async def test_already_released_consumed_route_replay_validates_claim_and_removes_marker(
    migrated_sqlcipher_engine,
    clock,
    anomaly: str | None,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    subject_id = UUID("00000000-0000-4000-8000-000000000701")
    now = clock.now()
    route_authorization = route(2500, subject_id).model_copy(
        update={"issued_at": now, "expires_at": now + timedelta(seconds=30)}
    )
    repo = SqlSearchRouteAuthorizations()
    try:
        with engine.begin() as connection:
            _insert_search_budget_reservation(
                connection,
                reservation_id=route_authorization.budget_reservation_id,
                request_id=route_authorization.request_id,
                attempt_id=route_authorization.attempt_id,
                transport_phase="not_claimed",
                now=now,
            )
        async with uow_factory() as uow:
            await repo.persist_issued_in_uow(uow, route_authorization)
            await uow.commit()
        async with uow_factory() as uow:
            _, claim = await repo.consume_for_adapter_in_uow(
                uow,
                route_authorization.route_authorization_id,
                clock.now(),
            )
            await uow.commit()
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE provider_calls SET outcome='cancelled',transport_phase='finished',"
                "finished_at=? WHERE id=?",
                (utc_storage(clock.now()), str(claim.provider_call_id)),
            )
            connection.exec_driver_sql(
                "UPDATE budget_reservations SET state='released',transport_phase='finished',"
                "reconciled_at=? WHERE id=?",
                (utc_storage(clock.now()), str(route_authorization.budget_reservation_id)),
            )
            if anomaly == "missing_marker":
                connection.exec_driver_sql(
                    "DELETE FROM idempotency_receipts WHERE operation='search.route.consume' "
                    "AND scope=? AND idempotency_key=?",
                    (
                        str(route_authorization.route_authorization_id),
                        str(route_authorization.attempt_id),
                    ),
                )
            elif anomaly == "crossed_call":
                connection.exec_driver_sql(
                    "UPDATE provider_calls SET authorization_id=? WHERE id=?",
                    (
                        str(UUID("00000000-0000-4000-8000-000000000702")),
                        str(claim.provider_call_id),
                    ),
                )

        async with uow_factory() as uow:
            if anomaly is None:
                deleted = await uow.run_sync(
                    lambda db: release_and_delete_proven_unsent_search_routes_in_transaction(
                        db,
                        now=clock.now(),
                        subject_id=subject_id,
                        purpose="web_search",
                    )
                )
                await uow.commit()
            else:
                with pytest.raises(PermissionError, match="search_route_consumption_integrity"):
                    await uow.run_sync(
                        lambda db: release_and_delete_proven_unsent_search_routes_in_transaction(
                            db,
                            now=clock.now(),
                            subject_id=subject_id,
                            purpose="web_search",
                        )
                    )
                await uow.rollback()
                deleted = ()
        if anomaly is not None:
            async with uow_factory() as uow:
                assert (
                    await repo.require_issued_in_uow(
                        uow, route_authorization.route_authorization_id
                    )
                    == route_authorization
                )
                await uow.rollback()
            return
        assert deleted == (route_authorization.route_authorization_id,)
        assert _consume_markers(engine, route_authorization.route_authorization_id) == ()
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_revocation_worker_restart_replay_cancels_and_settles_consumed_search_call_once(
    migrated_sqlcipher_engine,
    clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    subject_id = UUID("00000000-0000-4000-8000-000000000631")
    request_id = UUID("00000000-0000-4000-8000-000000000633")
    authorization_id = UUID("00000000-0000-4000-8000-000000000634")
    attempt_id = UUID("00000000-0000-4000-8000-000000000636")
    event_id = UUID("00000000-0000-4000-8000-000000000637")
    now = clock.now()
    route_authorization = route(1700, subject_id)
    budget_guard = BudgetGuard(
        uow_factory,
        clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    reservation = await budget_guard.reserve(
        BudgetReservationRequest(
            household_id=route_authorization.household_id,
            turn_id=route_authorization.turn_id,
            request_id=request_id,
            attempt_id=attempt_id,
            provider=route_authorization.provider,
            model=route_authorization.model,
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
    reservation_id = reservation.reservation_id
    route_authorization = route_authorization.model_copy(
        update={
            "route_authorization_id": authorization_id,
            "request_id": request_id,
            "attempt_id": attempt_id,
            "budget_reservation_id": reservation_id,
            "pricing_version": reservation.pricing_version,
            "issued_at": now,
            "expires_at": now + timedelta(seconds=30),
        }
    )
    repo = SqlSearchRouteAuthorizations()
    outbox = SearchRouteRevocationOutbox(cast(IdentityUnitOfWorkFactory, uow_factory))
    try:
        async with uow_factory() as uow:
            await repo.persist_issued_in_uow(uow, route_authorization)
            await uow.commit()
        clock.advance(seconds=1)
        async with uow_factory() as uow:
            consumed_route, claim = await repo.consume_for_adapter_in_uow(
                uow,
                authorization_id,
                clock.now(),
            )
            assert consumed_route == route_authorization
            await uow.commit()
        call_id = claim.provider_call_id
        await budget_guard.mark_sent(reservation_id, attempt_id)
        async with uow_factory() as uow:
            await outbox.enqueue_in_uow(
                uow,
                event_id=event_id,
                subject_id=subject_id,
                purpose="web_search",
                revoked_route_authorization_ids=(),
                now=clock.now(),
            )
            await uow.commit()

        registry = SearchActiveTaskRegistry()
        active = ActiveSearchTasks({subject_id})
        registry.register("fixture", active)
        restarted_worker = SearchRouteRevocationWorker(
            outbox,
            registry,
            SqlProviderCallsRevocationPort(
                cast(IdentityUnitOfWorkFactory, uow_factory),
                clock.now,
                budget_guard,
            ),
            clock,
        )

        assert await restarted_worker.run_one_periodic_drain() == 1
        assert active.cancelled_subjects == [subject_id]
        assert _provider_revocation_rows(engine, call_id, reservation_id) == (
            ("ambiguous", "finished", utc_storage(clock.now())),
            (
                "settled",
                "finished",
                reservation.amount_micros_sgd,
                utc_storage(clock.now()),
            ),
        )
        with engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT COUNT(*) FROM cost_ledger WHERE reservation_id=?",
                    (str(reservation_id),),
                ).scalar_one()
                == 1
            )

        assert await restarted_worker.run_one_periodic_drain() == 0
        assert active.cancelled_subjects == [subject_id]
        assert await outbox.pending_count() == 0
    finally:
        await uow_factory.aclose()


@pytest.mark.asyncio
async def test_revocation_worker_restart_replay_releases_consumed_unsent_search_call_once(
    migrated_sqlcipher_engine,
    clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    uow_factory = AsyncUnitOfWorkFactory(engine)
    subject_id = UUID("00000000-0000-4000-8000-000000000651")
    event_id = UUID("00000000-0000-4000-8000-000000000652")
    now = clock.now()
    route_authorization = route(1900, subject_id)
    budget_guard = BudgetGuard(
        uow_factory,
        clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    reservation = await budget_guard.reserve(
        BudgetReservationRequest(
            household_id=route_authorization.household_id,
            turn_id=route_authorization.turn_id,
            request_id=route_authorization.request_id,
            attempt_id=route_authorization.attempt_id,
            provider=route_authorization.provider,
            model=route_authorization.model,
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
    route_authorization = route_authorization.model_copy(
        update={
            "budget_reservation_id": reservation.reservation_id,
            "pricing_version": reservation.pricing_version,
            "issued_at": now,
            "expires_at": now + timedelta(seconds=30),
        }
    )
    repo = SqlSearchRouteAuthorizations()
    outbox = SearchRouteRevocationOutbox(cast(IdentityUnitOfWorkFactory, uow_factory))
    try:
        async with uow_factory() as uow:
            await repo.persist_issued_in_uow(uow, route_authorization)
            await uow.commit()
        clock.advance(seconds=1)
        async with uow_factory() as uow:
            _, claim = await repo.consume_for_adapter_in_uow(
                uow,
                route_authorization.route_authorization_id,
                clock.now(),
            )
            await uow.commit()
        async with uow_factory() as uow:
            await outbox.enqueue_in_uow(
                uow,
                event_id=event_id,
                subject_id=subject_id,
                purpose="web_search",
                revoked_route_authorization_ids=(),
                now=clock.now(),
            )
            await uow.commit()

        registry = SearchActiveTaskRegistry()
        active = ActiveSearchTasks({subject_id})
        registry.register("fixture", active)
        restarted_worker = SearchRouteRevocationWorker(
            outbox,
            registry,
            SqlProviderCallsRevocationPort(
                cast(IdentityUnitOfWorkFactory, uow_factory),
                clock.now,
                budget_guard,
            ),
            clock,
        )

        assert await restarted_worker.run_one_periodic_drain() == 1
        assert active.cancelled_subjects == [subject_id]
        assert _provider_revocation_rows(
            engine,
            claim.provider_call_id,
            route_authorization.budget_reservation_id,
        ) == (
            ("cancelled", "finished", utc_storage(clock.now())),
            ("released", "finished", None, utc_storage(clock.now())),
        )
        assert await restarted_worker.run_one_periodic_drain() == 0
    finally:
        await uow_factory.aclose()
