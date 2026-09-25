from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable
from dataclasses import FrozenInstanceError, dataclass, fields, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal, get_args
from uuid import UUID, uuid4, uuid5

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, event
from sqlalchemy.exc import DatabaseError, OperationalError
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.budget import (
    BudgetReservationRequest,
    BudgetSettlementRequest,
    WebSearchUsageUnits,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import (
    NormalizedSearchExcerpt,
    SearchAnswer,
    SearchReceipt,
    SearchRouteAuthorization,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.search_status_repository import (
    LegacySearchRouteKey,
    SearchStatusEvidence,
    SearchStatusSourceUnavailable,
    SqlSearchStatusRepository,
)
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.search.receipts import (
    SearchReceiptDraft,
    _build_search_receipt,
    _insert_receipt_in_uow,
    _require_controlled_result_shape,
    _require_terminal_settlement,
    parse_persisted_search_receipt,
)
from tuntun_core.services.search.route_authorization import (
    SqlSearchRouteAuthorizations,
    _require_issued_route_source_in_uow,
)
from tuntun_core.services.search.status_lifecycle import SearchOperationKey, SearchOperationPhase
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

pytest_plugins = ("tests.fixtures.budget",)

_PREDECESSOR_HEAD = "0022_owner_approval_evidence"
_RECEIPT_ROOT = b"s" * 32
_RECEIPT_KEY_ID = "search-receipt-v1"
_BASE_TIME = datetime(2026, 9, 23, 1, 2, 3, 4, tzinfo=UTC)

ReceiptOutcome = Literal[
    "answered_with_citations",
    "no_accepted_public_sources",
]
CallOutcome = Literal["succeeded", "failed", "cancelled", "ambiguous"]


@dataclass(slots=True)
class LegacyDatabase:
    path: Path
    key: bytes
    engine: Engine
    factory: AsyncUnitOfWorkFactory

    async def migrate_to_head(self) -> None:
        await self.factory.aclose()
        self.engine.dispose()
        config = _migration_config(self.path, self.key)
        command.upgrade(config, "head")
        self.engine = create_sqlcipher_engine(self.path, self.key)
        self.factory = AsyncUnitOfWorkFactory(self.engine)


@dataclass(frozen=True, slots=True)
class LegacyRouteSpec:
    household_id: UUID
    subject_id: UUID
    turn_id: UUID
    route_authorization_id: UUID
    issued_at: datetime
    receipt_outcome: ReceiptOutcome | None
    call_outcome: CallOutcome = "succeeded"
    settle: bool = True
    settlement_order: int = 0


@dataclass(frozen=True, slots=True)
class LegacyRouteChain:
    spec: LegacyRouteSpec
    route: SearchRouteAuthorization
    reservation_id: UUID
    reservation_created_at: datetime
    provider_call_id: UUID
    provider_call_finished_at: datetime
    cost_ledger_id: UUID | None = None
    settled_at: datetime | None = None
    receipt: SearchReceipt | None = None


@dataclass(frozen=True, slots=True)
class LegacyPageQuery:
    source: Literal["route", "receipt"]
    statement: str
    parameters: tuple[object, ...]


def _migration_config(path: Path, key: bytes) -> Config:
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = key
    return config


@pytest_asyncio.fixture
async def legacy_database(tmp_path: Path) -> AsyncIterator[LegacyDatabase]:
    private_dir = Path(os.path.realpath(tmp_path)) / "private"
    private_dir.mkdir(mode=0o700)
    database_path = private_dir / "search-status-legacy.db"
    key = bytes(range(32))
    command.upgrade(_migration_config(database_path, key), _PREDECESSOR_HEAD)
    engine = create_sqlcipher_engine(database_path, key)
    database = LegacyDatabase(
        path=database_path,
        key=key,
        engine=engine,
        factory=AsyncUnitOfWorkFactory(engine),
    )
    try:
        yield database
    finally:
        await database.factory.aclose()
        database.engine.dispose()
        for candidate in (
            database_path,
            Path(f"{database_path}-wal"),
            Path(f"{database_path}-shm"),
        ):
            candidate.unlink(missing_ok=True)


@pytest.fixture
def route_clock() -> FakeClock:
    return FakeClock(_BASE_TIME)


def _derived(route_id: UUID, purpose: str) -> UUID:
    return uuid5(route_id, f"tuntun.search-status-test.{purpose}")


def _spec(
    index: int,
    *,
    household_id: UUID,
    subject_id: UUID,
    issued_at: datetime,
    receipt_outcome: ReceiptOutcome | None = None,
    route_id: UUID | None = None,
    settlement_order: int | None = None,
) -> LegacyRouteSpec:
    return LegacyRouteSpec(
        household_id=household_id,
        subject_id=subject_id,
        turn_id=UUID(int=40_000 + index),
        route_authorization_id=route_id or UUID(int=50_000 + index),
        issued_at=issued_at,
        receipt_outcome=receipt_outcome,
        settlement_order=index if settlement_order is None else settlement_order,
    )


def _advance_to(clock: FakeClock, target: datetime) -> None:
    delay = target - clock.now()
    if delay < timedelta(0):
        raise AssertionError("legacy fixture issue times must be monotonic")
    clock.advance(delay)


def _guard(
    database: LegacyDatabase,
    route_clock: FakeClock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> BudgetGuard:
    return BudgetGuard(
        database.factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=10_000_000_000,
        soft_limit=9_000_000_000,
    )


async def _predecessor_receipt(
    database: LegacyDatabase,
    route_clock: FakeClock,
    budget_evidence,
    draft: SearchReceiptDraft,
) -> SearchReceipt:
    now = route_clock.now()

    def write(db):
        # This sole predecessor fixture creates history before ownership schema
        # exists. It must never become an installed-schema compatibility writer.
        assert db.exec_driver_sql("SELECT version_num FROM alembic_version").one() == (
            _PREDECESSOR_HEAD,
        )
        assert (
            db.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'search_status_%'"
            ).fetchall()
            == []
        )
        route = _require_issued_route_source_in_uow(db, draft.route.route_authorization_id)
        assert canonical_bytes(route) == canonical_bytes(draft.route)
        _require_controlled_result_shape(draft, now)
        settlement = _require_terminal_settlement(db, route, budget_evidence, now)
        receipt = _build_search_receipt(
            draft, settlement, commitment_root=_RECEIPT_ROOT, commitment_key_id=_RECEIPT_KEY_ID
        )
        _insert_receipt_in_uow(db, receipt=receipt)
        return canonical_bytes(receipt)

    async with database.factory() as original:
        encoded = await original.run_sync(write)
        await original.commit()
    return parse_persisted_search_receipt(encoded.decode())


def _receipt_draft(
    route: SearchRouteAuthorization,
    outcome: ReceiptOutcome,
) -> SearchReceiptDraft:
    if outcome == "answered_with_citations":
        citation_id = f"citation-{route.route_authorization_id.hex}"
        excerpts = (
            NormalizedSearchExcerpt(
                schema_version="1.0",
                citation_id=citation_id,
                source_commitment=commit_private(
                    b"u" * 32,
                    "search-source-v1",
                    "search.source.url",
                    f"https://public.invalid/{route.route_authorization_id}".encode(),
                ),
                domain_commitment=commit_private(
                    b"u" * 32,
                    "search-source-v1",
                    "search.source.domain",
                    b"public.invalid",
                ),
                normalized_text="synthetic public excerpt",
                observed_at=route.issued_at,
                valid_until=route.issued_at + timedelta(minutes=10),
            ),
        )
        answer = SearchAnswer(
            schema_version="1.0",
            answer_text="Synthetic answer.",
            citation_ids=(citation_id,),
        )
    else:
        excerpts = ()
        answer = SearchAnswer(
            schema_version="1.0",
            answer_text="No accepted public sources were available.",
            citation_ids=(),
        )
    return SearchReceiptDraft(
        route=route,
        excerpts=excerpts,
        answer=answer,
        decision_code=outcome,
        first_pass_response_commitment=commit_private(
            b"p" * 32,
            "search-response-v1",
            "provider.response.web_search",
            route.route_authorization_id.bytes,
        ),
    )


async def _prepare_route(
    *,
    database: LegacyDatabase,
    route_clock: FakeClock,
    guard: BudgetGuard,
    budget_evidence,
    spec: LegacyRouteSpec,
) -> LegacyRouteChain:
    _advance_to(route_clock, spec.issued_at)
    request_id = _derived(spec.route_authorization_id, "request")
    attempt_id = _derived(spec.route_authorization_id, "attempt")
    reservation_created_at = route_clock.now()
    prepared = guard._prepare_reservation(
        BudgetReservationRequest(
            household_id=spec.household_id,
            turn_id=spec.turn_id,
            request_id=request_id,
            attempt_id=attempt_id,
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling=WebSearchUsageUnits(
                category="web_search",
                input_tokens=2_000,
                output_tokens=1_000,
                web_search_calls=1,
            ),
            month_key=singapore_month_key(spec.issued_at),
        ),
        reservation_id=uuid4(),
    )
    async with database.factory() as original:
        reservation = await original.run_sync(
            lambda db: guard._reserve_prepared_in_uow(db, prepared=prepared)
        )
        await original.commit()
    assert reservation.outcome in {"allow", "allow_soft_warning"}
    assert reservation.pricing_version is not None
    route = SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=spec.route_authorization_id,
        request_id=request_id,
        attempt_id=attempt_id,
        household_id=spec.household_id,
        subject_id=spec.subject_id,
        subject_authority_generation=1,
        session_id=_derived(spec.route_authorization_id, "session"),
        turn_id=spec.turn_id,
        experimental_parent_capability_id=None,
        pass_number=1,
        consent_receipt_id=_derived(spec.route_authorization_id, "consent"),
        consent_generation=1,
        privacy_generation=1,
        purpose="web_search",
        provider="openai",
        model="gpt-5.6-sol",
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version=reservation.pricing_version,
        citation_review_version="citation-review-v1",
        source_cap=8,
        pass_cap=1,
        budget_reservation_id=reservation.reservation_id,
        idempotency_key=_derived(spec.route_authorization_id, "idempotency"),
        request_commitment=commit_private(
            b"r" * 32,
            "search-request-v1",
            "provider.request.web_search",
            canonical_mapping_bytes(
                {
                    "household_id": spec.household_id,
                    "turn_id": spec.turn_id,
                    "route_authorization_id": spec.route_authorization_id,
                }
            ),
        ),
        issued_at=spec.issued_at,
        expires_at=spec.issued_at + timedelta(seconds=30),
    )
    routes = SqlSearchRouteAuthorizations()
    async with database.factory() as uow:
        from tuntun_core.services.search.route_authorization import (
            _insert_issued_route_source_in_uow,
        )

        await uow.run_sync(lambda db: _insert_issued_route_source_in_uow(db, route))
        _, claim = await routes.consume_for_adapter_in_uow(
            uow,
            route.route_authorization_id,
            spec.issued_at,
        )
        await uow.commit()

    await guard.mark_sent(route.budget_reservation_id, route.attempt_id)
    calls = ProviderCallRepository(
        database.factory,
        route_clock,
        RedactionReceiptRepository(database.factory, route_clock),
        evidence=budget_evidence,
    )
    await calls.mark_network_invocation_starting(claim.provider_call_id)
    provider_call_finished_at = route_clock.now()
    usage_receipt = None
    if spec.call_outcome == "succeeded":
        usage_receipt = budget_evidence.attest_provider_usage(
            call_id=claim.provider_call_id,
            route=route,
            category="web_search",
            accounting_basis="provider_reported_exact",
            billable_usage=WebSearchUsageUnits(
                category="web_search",
                input_tokens=11,
                output_tokens=7,
                web_search_calls=1,
            ),
            provider_response_identifier=f"resp-{route.route_authorization_id}",
        )
    await calls.finish(
        claim.provider_call_id,
        spec.call_outcome,
        route,
        usage_receipt,
    )
    return LegacyRouteChain(
        spec=spec,
        route=route,
        reservation_id=reservation.reservation_id,
        reservation_created_at=reservation_created_at,
        provider_call_id=claim.provider_call_id,
        provider_call_finished_at=provider_call_finished_at,
    )


async def _ledger_id(database: LegacyDatabase, reservation_id: UUID) -> UUID:
    async with database.factory() as uow:
        value = await uow.run_sync(
            lambda db: db.exec_driver_sql(
                "SELECT id FROM cost_ledger WHERE reservation_id=?",
                (str(reservation_id),),
            ).scalar_one()
        )
        await uow.rollback()
    return UUID(str(value))


async def _create_legacy_sources(
    *,
    database: LegacyDatabase,
    route_clock: FakeClock,
    catalog,
    provider_reviews,
    budget_evidence,
    specs: tuple[LegacyRouteSpec, ...],
) -> tuple[LegacyRouteChain, ...]:
    guard = _guard(database, route_clock, catalog, provider_reviews, budget_evidence)
    prepared: list[LegacyRouteChain] = []
    for spec in sorted(specs, key=lambda item: (item.issued_at, item.route_authorization_id.bytes)):
        prepared.append(
            await _prepare_route(
                database=database,
                route_clock=route_clock,
                guard=guard,
                budget_evidence=budget_evidence,
                spec=spec,
            )
        )

    settled: dict[UUID, LegacyRouteChain] = {
        chain.route.route_authorization_id: chain for chain in prepared
    }
    for chain in sorted(prepared, key=lambda item: item.spec.settlement_order):
        if not chain.spec.settle:
            continue
        route_clock.advance(timedelta(microseconds=1))
        settled_at = route_clock.now()
        await guard.settle(
            BudgetSettlementRequest(
                reservation_id=chain.route.budget_reservation_id,
                attempt_id=chain.route.attempt_id,
            )
        )
        ledger_id = await _ledger_id(database, chain.route.budget_reservation_id)
        receipt = None
        if chain.spec.receipt_outcome is not None:
            receipt = await _predecessor_receipt(
                database,
                route_clock,
                budget_evidence,
                _receipt_draft(chain.route, chain.spec.receipt_outcome),
            )
        settled[chain.route.route_authorization_id] = replace(
            chain,
            cost_ledger_id=ledger_id,
            settled_at=settled_at,
            receipt=receipt,
        )
    return tuple(settled[spec.route_authorization_id] for spec in specs)


def _repository(budget_evidence, route_clock: FakeClock) -> SqlSearchStatusRepository:
    return SqlSearchStatusRepository(
        budget_evidence=budget_evidence,
        clock=route_clock,
        status=_SearchStatusBridge(process_epoch=uuid4(), clock=route_clock)._worker_facet(),
    )


async def _install(
    database: LegacyDatabase,
    repository: SqlSearchStatusRepository,
) -> None:
    async with database.factory() as uow:
        await uow.run_sync(repository.install_legacy_index_in_uow)
        await uow.commit()


async def _select(
    database: LegacyDatabase,
    repository: SqlSearchStatusRepository,
    household_id: UUID,
) -> SearchStatusEvidence | None:
    def select_in_worker(db):
        evidence = repository.select_in_uow(db, household_id=household_id)
        if evidence is None:
            return None
        assert type(evidence) is SearchStatusEvidence
        assert not hasattr(evidence, "__dict__")
        with pytest.raises(FrozenInstanceError):
            evidence.revision = -1
        values = []
        for field in fields(evidence):
            value = getattr(evidence, field.name)
            if field.name == "operation_key" and value is not None:
                assert type(value) is SearchOperationKey
                assert type(value.household_id) is UUID and value.household_id.int != 0
                assert type(value.operation_id) is UUID and value.operation_id.int != 0
                assert type(value.admission_sequence) is int
                assert 1 <= value.admission_sequence <= (1 << 63) - 1
                value = (value.household_id, value.operation_id, value.admission_sequence)
            elif field.name == "legacy_route_key" and value is not None:
                assert type(value) is LegacySearchRouteKey
                assert type(value.household_id) is UUID and value.household_id.int != 0
                assert type(value.route_authorization_id) is UUID
                assert value.route_authorization_id.int != 0
                with pytest.raises(FrozenInstanceError):
                    value.household_id = UUID(int=0)
                value = (value.household_id, value.route_authorization_id)
            elif value is not None:
                if field.name.endswith("_id"):
                    assert type(value) is UUID and value.int != 0
                elif field.name.endswith("_at"):
                    assert type(value) is datetime and value.tzinfo is UTC
                elif field.name in {"revision", "admission_sequence"}:
                    assert type(value) is int and 0 <= value <= (1 << 63) - 1
                elif field.name == "validation_entered":
                    assert type(value) is bool
                else:
                    assert type(value) is str
            values.append(value)
        assert evidence.ordering_kind in {"legacy_issue_time", "admission_sequence"}
        assert evidence.phase is None or evidence.phase in get_args(SearchOperationPhase)
        assert evidence.receipt_outcome is None or evidence.receipt_outcome in get_args(
            ReceiptOutcome
        )
        assert (evidence.search_receipt_id is None) == (evidence.receipt_outcome is None)
        assert (evidence.search_receipt_id is None) == (evidence.receipt_occurred_at is None)
        assert evidence.decision_audit_receipt_id is evidence.decision_audit_occurred_at is None
        if evidence.operation_key is None:
            assert evidence.ordering_kind == "legacy_issue_time"
            assert evidence.legacy_route_key is not None
            assert evidence.legacy_route_key.household_id == household_id
            assert (
                evidence.legacy_route_key.route_authorization_id == evidence.route_authorization_id
            )
            assert (
                evidence.admission_sequence is evidence.phase is evidence.validation_entered is None
            )
            assert evidence.admitted_at is evidence.transitioned_at is None
        else:
            assert evidence.ordering_kind == "admission_sequence"
            assert evidence.operation_key.household_id == household_id
            assert evidence.admission_sequence == evidence.operation_key.admission_sequence
            assert evidence.legacy_route_key is None
            assert evidence.phase is not None and type(evidence.validation_entered) is bool
        return tuple(values)

    async with database.factory() as uow:
        values = await uow.run_sync(select_in_worker)
        await uow.rollback()
    if values is None:
        return None
    # run_sync transports owned primitives, never the source dataclass identity.
    reconstructed = list(values)
    if reconstructed[1] is not None:
        reconstructed[1] = SearchOperationKey(*reconstructed[1])
    if reconstructed[2] is not None:
        reconstructed[2] = LegacySearchRouteKey(*reconstructed[2])
    return SearchStatusEvidence(*reconstructed)


async def _mutate(database: LegacyDatabase, operation: Callable[[object], object]) -> None:
    def mutate_in_worker(db: object) -> None:
        operation(db)

    async with database.factory() as uow:
        await uow.run_sync(mutate_in_worker)
        await uow.commit()


def _install_page_query_listener(
    queries: list[LegacyPageQuery],
) -> Callable[[object, object, str, object, object, bool], None]:
    def record(
        _connection: object,
        _cursor: object,
        statement: str,
        parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        normalized = " ".join(statement.split())
        source: Literal["route", "receipt"]
        if "search.route.authorization.*" in normalized:
            source = "route"
        elif "search.receipt.*" in normalized:
            source = "receipt"
        else:
            return
        if isinstance(parameters, dict):
            values = tuple(parameters.values())
        elif isinstance(parameters, (list, tuple)):
            values = tuple(parameters)
        else:
            values = (parameters,)
        queries.append(
            LegacyPageQuery(
                source=source,
                statement=normalized,
                parameters=values,
            )
        )

    return record


async def _install_with_page_query_trace(
    database: LegacyDatabase,
    repository: SqlSearchStatusRepository,
) -> tuple[LegacyPageQuery, ...]:
    queries: list[LegacyPageQuery] = []
    listener = _install_page_query_listener(queries)
    event.listen(database.engine, "before_cursor_execute", listener)
    try:
        await _install(database, repository)
    finally:
        event.remove(database.engine, "before_cursor_execute", listener)
    return tuple(queries)


def _assert_bounded_keyset_query(query: LegacyPageQuery) -> None:
    compact = query.statement.replace(" ", "")
    assert "ORDER BY key COLLATE BINARY" in query.statement
    assert "key>?" in compact
    assert "LIMIT256" in compact
    assert "OFFSET" not in query.statement.upper()


async def _coverage_and_index_count(database: LegacyDatabase) -> tuple[str | None, int]:
    async with database.factory() as uow:
        result = await uow.run_sync(
            lambda db: (
                db.exec_driver_sql(
                    "SELECT state FROM search_status_coverage WHERE singleton=1"
                ).scalar_one_or_none(),
                int(
                    db.exec_driver_sql(
                        "SELECT COUNT(*) FROM search_status_route_index"
                    ).scalar_one()
                ),
            )
        )
        await uow.rollback()
    return result


def _expected_evidence(chain: LegacyRouteChain) -> SearchStatusEvidence:
    if chain.settled_at is None or chain.cost_ledger_id is None:
        raise AssertionError("expected evidence requires a settled fixture")
    receipt = chain.receipt
    return SearchStatusEvidence(
        ordering_kind="legacy_issue_time",
        operation_key=None,
        legacy_route_key=LegacySearchRouteKey(
            household_id=chain.spec.household_id,
            route_authorization_id=chain.spec.route_authorization_id,
        ),
        admission_sequence=None,
        revision=0,
        phase=None,
        validation_entered=None,
        turn_id=chain.spec.turn_id,
        route_authorization_id=chain.spec.route_authorization_id,
        reservation_id=chain.reservation_id,
        provider_call_id=chain.provider_call_id,
        cost_ledger_id=chain.cost_ledger_id,
        search_receipt_id=None if receipt is None else receipt.receipt_id,
        decision_audit_receipt_id=None,
        receipt_outcome=None if receipt is None else receipt.decision_code,
        admitted_at=None,
        route_issued_at=chain.spec.issued_at,
        reservation_created_at=chain.reservation_created_at,
        provider_call_finished_at=chain.provider_call_finished_at,
        settled_at=chain.settled_at,
        receipt_occurred_at=None if receipt is None else receipt.occurred_at,
        decision_audit_occurred_at=None,
        transitioned_at=None,
    )


def _assert_reason(error: pytest.ExceptionInfo[SearchStatusSourceUnavailable], reason: str) -> None:
    assert error.value.args == (reason,)


@pytest.mark.asyncio
async def test_incomplete_coverage_becomes_complete_empty_without_history_claim(
    legacy_database,
    route_clock,
    budget_evidence,
) -> None:
    household_id = UUID(int=101)
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)

    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        await _select(legacy_database, repository, household_id)
    _assert_reason(unavailable, "coverage_incomplete")

    await _install(legacy_database, repository)

    assert await _select(legacy_database, repository, household_id) is None


@pytest.mark.asyncio
async def test_equal_issue_time_uses_route_uuid_bytes_as_legacy_tiebreaker(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    household_id = UUID(int=201)
    subject_id = UUID(int=202)
    smaller = _spec(
        1,
        household_id=household_id,
        subject_id=subject_id,
        issued_at=_BASE_TIME,
        route_id=UUID(int=301),
    )
    larger = _spec(
        2,
        household_id=household_id,
        subject_id=subject_id,
        issued_at=_BASE_TIME,
        route_id=UUID(int=302),
    )
    chains = await _create_legacy_sources(
        database=legacy_database,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        specs=(smaller, larger),
    )
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)

    assert await _select(legacy_database, repository, household_id) == _expected_evidence(chains[1])


@pytest.mark.asyncio
async def test_reversed_settlement_and_late_receipt_do_not_change_legacy_issue_order(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    household_id = UUID(int=401)
    subject_id = UUID(int=402)
    earlier = _spec(
        1,
        household_id=household_id,
        subject_id=subject_id,
        issued_at=_BASE_TIME,
        receipt_outcome="answered_with_citations",
        settlement_order=2,
    )
    later = _spec(
        2,
        household_id=household_id,
        subject_id=subject_id,
        issued_at=_BASE_TIME + timedelta(seconds=1),
        settlement_order=1,
    )
    earlier_chain, later_chain = await _create_legacy_sources(
        database=legacy_database,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        specs=(earlier, later),
    )
    assert earlier_chain.settled_at is not None
    assert later_chain.settled_at is not None
    assert earlier_chain.settled_at > later_chain.settled_at
    assert earlier_chain.receipt is not None
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)

    assert await _select(legacy_database, repository, household_id) == _expected_evidence(
        later_chain
    )


@pytest.mark.asyncio
async def test_latest_settled_route_without_receipt_does_not_splice_older_answer(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    household_id = UUID(int=501)
    subject_id = UUID(int=502)
    older = _spec(
        1,
        household_id=household_id,
        subject_id=subject_id,
        issued_at=_BASE_TIME,
        receipt_outcome="answered_with_citations",
    )
    latest = _spec(
        2,
        household_id=household_id,
        subject_id=subject_id,
        issued_at=_BASE_TIME + timedelta(seconds=1),
    )
    older_chain, latest_chain = await _create_legacy_sources(
        database=legacy_database,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        specs=(older, latest),
    )
    assert older_chain.receipt is not None
    assert latest_chain.receipt is None
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)

    evidence = await _select(legacy_database, repository, household_id)

    assert evidence == _expected_evidence(latest_chain)
    assert evidence is not None
    assert evidence.search_receipt_id is None
    assert evidence.receipt_outcome is None
    assert evidence.receipt_occurred_at is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "receipt_outcome",
    ("answered_with_citations", "no_accepted_public_sources"),
)
async def test_legacy_receipt_outcome_is_reopened_from_real_source_truth(
    receipt_outcome,
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    household_id = UUID(int=601)
    chain = (
        await _create_legacy_sources(
            database=legacy_database,
            route_clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            specs=(
                _spec(
                    1,
                    household_id=household_id,
                    subject_id=UUID(int=602),
                    issued_at=_BASE_TIME,
                    receipt_outcome=receipt_outcome,
                ),
            ),
        )
    )[0]
    assert chain.receipt is not None
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)

    assert await _select(legacy_database, repository, household_id) == _expected_evidence(chain)


@pytest.mark.asyncio
async def test_legacy_selection_is_isolated_between_households(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    household_a = UUID(int=701)
    household_b = UUID(int=702)
    specs = (
        _spec(
            1,
            household_id=household_a,
            subject_id=UUID(int=711),
            issued_at=_BASE_TIME,
            receipt_outcome="answered_with_citations",
        ),
        _spec(
            2,
            household_id=household_b,
            subject_id=UUID(int=712),
            issued_at=_BASE_TIME,
            receipt_outcome="no_accepted_public_sources",
        ),
        _spec(
            3,
            household_id=household_a,
            subject_id=UUID(int=711),
            issued_at=_BASE_TIME + timedelta(seconds=1),
        ),
        _spec(
            4,
            household_id=household_b,
            subject_id=UUID(int=712),
            issued_at=_BASE_TIME + timedelta(seconds=2),
            receipt_outcome="answered_with_citations",
        ),
    )
    chains = await _create_legacy_sources(
        database=legacy_database,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        specs=specs,
    )
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)

    assert await _select(legacy_database, repository, household_a) == _expected_evidence(chains[2])
    assert await _select(legacy_database, repository, household_b) == _expected_evidence(chains[3])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mutation", "reason"),
    (
        ("malformed_payload", "source_corrupt"),
        ("noncanonical_key", "source_binding"),
    ),
)
async def test_install_rejects_malformed_or_miskeyed_canonical_route(
    mutation,
    reason,
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    chain = (
        await _create_legacy_sources(
            database=legacy_database,
            route_clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            specs=(
                _spec(
                    1,
                    household_id=UUID(int=801),
                    subject_id=UUID(int=802),
                    issued_at=_BASE_TIME,
                ),
            ),
        )
    )[0]
    route_key = f"search.route.authorization.{chain.spec.route_authorization_id}"
    if mutation == "malformed_payload":
        await _mutate(
            legacy_database,
            lambda db: db.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                ("{}", route_key),
            ),
        )
    else:
        await _mutate(
            legacy_database,
            lambda db: db.exec_driver_sql(
                "UPDATE runtime_settings SET key=? WHERE key=?",
                ("search.route.authorization.not-a-canonical-uuid", route_key),
            ),
        )
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)

    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        await _install(legacy_database, repository)

    _assert_reason(unavailable, reason)
    assert await _coverage_and_index_count(legacy_database) == ("incomplete", 0)


@pytest.mark.asyncio
async def test_install_rejects_orphan_real_receipt_and_rolls_back_index(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    chain = (
        await _create_legacy_sources(
            database=legacy_database,
            route_clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            specs=(
                _spec(
                    1,
                    household_id=UUID(int=901),
                    subject_id=UUID(int=902),
                    issued_at=_BASE_TIME,
                    receipt_outcome="answered_with_citations",
                ),
            ),
        )
    )[0]
    assert chain.receipt is not None
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql(
            "DELETE FROM runtime_settings WHERE key=?",
            (f"search.route.authorization.{chain.spec.route_authorization_id}",),
        ),
    )
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)

    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        await _install(legacy_database, repository)

    _assert_reason(unavailable, "source_binding")
    assert await _coverage_and_index_count(legacy_database) == ("incomplete", 0)


@pytest.mark.asyncio
async def test_install_rejects_missing_real_accounting_instead_of_falling_back(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    chain = (
        await _create_legacy_sources(
            database=legacy_database,
            route_clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            specs=(
                _spec(
                    1,
                    household_id=UUID(int=1001),
                    subject_id=UUID(int=1002),
                    issued_at=_BASE_TIME,
                ),
            ),
        )
    )[0]
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql(
            "DELETE FROM cost_ledger WHERE id=? AND reservation_id=?",
            (str(chain.cost_ledger_id), str(chain.reservation_id)),
        ),
    )
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)

    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        await _install(legacy_database, repository)

    _assert_reason(unavailable, "accounting_unavailable")
    assert await _coverage_and_index_count(legacy_database) == ("incomplete", 0)


@pytest.mark.asyncio
async def test_missing_and_incomplete_coverage_markers_are_distinct_closed_failures(
    legacy_database,
    route_clock,
    budget_evidence,
) -> None:
    household_id = UUID(int=1101)
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)

    with pytest.raises(SearchStatusSourceUnavailable) as incomplete:
        await _select(legacy_database, repository, household_id)
    _assert_reason(incomplete, "coverage_incomplete")

    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql("DELETE FROM search_status_coverage WHERE singleton=1"),
    )
    with pytest.raises(SearchStatusSourceUnavailable) as missing:
        await _select(legacy_database, repository, household_id)
    _assert_reason(missing, "coverage_missing")
    with pytest.raises(SearchStatusSourceUnavailable) as install_missing:
        await _install(legacy_database, repository)
    _assert_reason(install_missing, "coverage_missing")
    assert await _coverage_and_index_count(legacy_database) == (None, 0)


@pytest.mark.asyncio
async def test_install_rolls_back_after_page_one_then_exhausts_257_genuine_routes(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    household_id = UUID(int=1201)
    subject_id = UUID(int=1202)
    specs = tuple(
        _spec(
            index,
            household_id=household_id,
            subject_id=subject_id,
            issued_at=_BASE_TIME,
            route_id=UUID(int=100_000 + index),
        )
        for index in range(257)
    )
    chains = await _create_legacy_sources(
        database=legacy_database,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        specs=specs,
    )
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql(
            "CREATE TRIGGER search_status_test_abort_page_two "
            "BEFORE INSERT ON search_status_route_index "
            "WHEN (SELECT COUNT(*) FROM search_status_route_index)>=256 "
            "BEGIN SELECT RAISE(ABORT,'test interruption after page one'); END"
        ),
    )

    with pytest.raises(DatabaseError, match="test interruption after page one"):
        await _install(legacy_database, repository)

    assert await _coverage_and_index_count(legacy_database) == ("incomplete", 0)
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql("DROP TRIGGER search_status_test_abort_page_two"),
    )
    page_queries = await _install_with_page_query_trace(legacy_database, repository)
    route_queries = tuple(query for query in page_queries if query.source == "route")
    receipt_queries = tuple(query for query in page_queries if query.source == "receipt")
    assert len(route_queries) >= 2
    assert receipt_queries
    for query in page_queries:
        _assert_bounded_keyset_query(query)
    expected_page_one_cursor = sorted(
        f"search.route.authorization.{spec.route_authorization_id}" for spec in specs
    )[255]
    assert any("" in query.parameters for query in route_queries)
    assert any(expected_page_one_cursor in query.parameters for query in route_queries)
    assert any("" in query.parameters for query in receipt_queries)
    assert await _coverage_and_index_count(legacy_database) == ("complete", 257)
    assert await _select(legacy_database, repository, household_id) == _expected_evidence(
        chains[-1]
    )


async def _coverage_integrity_snapshot(database: LegacyDatabase) -> tuple[object, ...]:
    """Capture persisted coverage and source rows to detect silent repair."""
    async with database.factory() as uow:
        snapshot = await uow.run_sync(
            lambda db: tuple(
                tuple(tuple(row) for row in db.exec_driver_sql(statement).fetchall())
                for statement in (
                    "SELECT * FROM search_status_coverage ORDER BY singleton",
                    "SELECT * FROM search_status_household ORDER BY household_id",
                    "SELECT * FROM search_status_current ORDER BY household_id",
                    "SELECT * FROM search_status_route_index ORDER BY route_authorization_id",
                    "SELECT * FROM runtime_settings ORDER BY key COLLATE BINARY",
                )
            )
        )
        await uow.rollback()
    return snapshot


def _assert_closed_unavailable(
    error: pytest.ExceptionInfo[SearchStatusSourceUnavailable],
) -> None:
    assert len(error.value.args) == 1
    assert error.value.args[0] in {
        "coverage_missing",
        "coverage_incomplete",
        "coverage_version",
        "coverage_mismatch",
        "source_missing",
        "source_corrupt",
        "source_binding",
        "accounting_unavailable",
        "unsupported_source_contract",
        "pending_recovery",
    }


@pytest.mark.asyncio
async def test_complete_marker_startup_revalidates_without_changing_persisted_state(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    household_id = UUID(int=1301)
    chains = await _create_legacy_sources(
        database=legacy_database,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        specs=tuple(
            _spec(
                index,
                household_id=household_id,
                subject_id=UUID(int=1302),
                issued_at=_BASE_TIME,
                receipt_outcome="answered_with_citations" if index == 2 else None,
            )
            for index in (1, 2)
        ),
    )
    await legacy_database.migrate_to_head()
    await _install(legacy_database, _repository(budget_evidence, route_clock))
    before = await _coverage_integrity_snapshot(legacy_database)

    await legacy_database.factory.aclose()
    legacy_database.engine.dispose()
    legacy_database.engine = create_sqlcipher_engine(legacy_database.path, legacy_database.key)
    legacy_database.factory = AsyncUnitOfWorkFactory(legacy_database.engine)
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)

    assert await _coverage_integrity_snapshot(legacy_database) == before
    assert await _coverage_and_index_count(legacy_database) == ("complete", 2)
    selected = await _select(legacy_database, repository, household_id)
    assert selected is not None
    assert selected.ordering_kind == "legacy_issue_time"
    assert selected.route_authorization_id == chains[-1].spec.route_authorization_id
    assert chains[-1].receipt is not None
    assert selected.search_receipt_id == chains[-1].receipt.receipt_id
    assert selected.route_issued_at == chains[-1].spec.issued_at


@pytest.mark.asyncio
async def test_complete_marker_missing_route_source_cannot_silently_remove_its_index(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    chain = (
        await _create_legacy_sources(
            database=legacy_database,
            route_clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            specs=(
                _spec(
                    1,
                    household_id=UUID(int=1401),
                    subject_id=UUID(int=1402),
                    issued_at=_BASE_TIME,
                ),
            ),
        )
    )[0]
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql(
            "DELETE FROM runtime_settings WHERE key=?",
            (f"search.route.authorization.{chain.spec.route_authorization_id}",),
        ),
    )
    damaged = await _coverage_integrity_snapshot(legacy_database)

    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        await _install(legacy_database, repository)

    _assert_closed_unavailable(unavailable)
    assert await _coverage_integrity_snapshot(legacy_database) == damaged
    assert await _coverage_and_index_count(legacy_database) == ("complete", 1)


@pytest.mark.asyncio
async def test_complete_marker_rejects_equal_count_wrong_index_source_mapping(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    chains = await _create_legacy_sources(
        database=legacy_database,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        specs=tuple(
            _spec(
                index,
                household_id=UUID(int=1501),
                subject_id=UUID(int=1502),
                issued_at=_BASE_TIME,
            )
            for index in (1, 2)
        ),
    )
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql(
            "UPDATE search_status_route_index SET turn_id=CASE "
            "WHEN route_authorization_id=? THEN ? ELSE ? END",
            (
                chains[0].spec.route_authorization_id.bytes,
                chains[1].spec.turn_id.bytes,
                chains[0].spec.turn_id.bytes,
            ),
        ),
    )
    damaged = await _coverage_integrity_snapshot(legacy_database)
    assert await _coverage_and_index_count(legacy_database) == ("complete", 2)

    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        await _install(legacy_database, repository)

    _assert_closed_unavailable(unavailable)
    assert await _coverage_integrity_snapshot(legacy_database) == damaged


@pytest.mark.asyncio
async def test_incomplete_marker_rejects_committed_partial_index_without_clearing_it(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    chains = await _create_legacy_sources(
        database=legacy_database,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        specs=tuple(
            _spec(
                index,
                household_id=UUID(int=1601),
                subject_id=UUID(int=1602),
                issued_at=_BASE_TIME,
            )
            for index in (1, 2)
        ),
    )
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)

    def leave_committed_partial_index(db) -> None:
        db.exec_driver_sql(
            "UPDATE search_status_coverage SET state='incomplete', "
            "installed_route_count=NULL, installed_receipt_count=NULL WHERE singleton=1"
        )
        db.exec_driver_sql(
            "DELETE FROM search_status_route_index WHERE route_authorization_id=?",
            (chains[1].spec.route_authorization_id.bytes,),
        )

    await _mutate(legacy_database, leave_committed_partial_index)
    damaged = await _coverage_integrity_snapshot(legacy_database)
    assert await _coverage_and_index_count(legacy_database) == ("incomplete", 1)

    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        await _install(legacy_database, repository)

    _assert_closed_unavailable(unavailable)
    assert await _coverage_integrity_snapshot(legacy_database) == damaged
    assert await _coverage_and_index_count(legacy_database) == ("incomplete", 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ("malformed_payload", "noncanonical_key"))
async def test_independent_receipt_scan_rejects_damaged_actual_receipt_and_rolls_back(
    mutation,
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    chain = (
        await _create_legacy_sources(
            database=legacy_database,
            route_clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            specs=(
                _spec(
                    1,
                    household_id=UUID(int=1701),
                    subject_id=UUID(int=1702),
                    issued_at=_BASE_TIME,
                    receipt_outcome="answered_with_citations",
                ),
            ),
        )
    )[0]
    assert chain.receipt is not None
    receipt_key = f"search.receipt.{chain.spec.turn_id}"
    # Move the genuine receipt out of the route's exact-turn lookup so the
    # independent receipt-prefix scan must catch it, even with intact accounting.
    if mutation == "malformed_payload":
        await _mutate(
            legacy_database,
            lambda db: db.exec_driver_sql(
                "UPDATE runtime_settings SET key=?, value_json=? WHERE key=?",
                (f"search.receipt.{UUID(int=1703)}", "{}", receipt_key),
            ),
        )
    else:
        await _mutate(
            legacy_database,
            lambda db: db.exec_driver_sql(
                "UPDATE runtime_settings SET key=? WHERE key=?",
                ("search.receipt.not-a-canonical-uuid", receipt_key),
            ),
        )
    await legacy_database.migrate_to_head()
    before = await _coverage_integrity_snapshot(legacy_database)
    repository = _repository(budget_evidence, route_clock)

    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        await _install(legacy_database, repository)

    _assert_closed_unavailable(unavailable)
    assert await _coverage_integrity_snapshot(legacy_database) == before
    assert await _coverage_and_index_count(legacy_database) == ("incomplete", 0)


@pytest.mark.asyncio
async def test_selected_unbound_actual_receipt_fails_read_without_repair(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    household_id = UUID(int=1801)
    chain = (
        await _create_legacy_sources(
            database=legacy_database,
            route_clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            specs=(
                _spec(
                    1,
                    household_id=household_id,
                    subject_id=UUID(int=1802),
                    issued_at=_BASE_TIME,
                    receipt_outcome="no_accepted_public_sources",
                ),
            ),
        )
    )[0]
    assert chain.receipt is not None
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql(
            "UPDATE search_status_route_index SET receipt_id=NULL WHERE route_authorization_id=?",
            (chain.spec.route_authorization_id.bytes,),
        ),
    )
    damaged = await _coverage_integrity_snapshot(legacy_database)

    writes: list[str] = []

    def record_read_writes(_connection, _cursor, statement, _parameters, _context, _many):
        if statement.lstrip().split(None, 1)[0].upper() in {
            "INSERT",
            "UPDATE",
            "DELETE",
            "REPLACE",
        }:
            writes.append(statement)

    event.listen(legacy_database.engine, "before_cursor_execute", record_read_writes)
    try:
        with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
            await _select(legacy_database, repository, household_id)
    finally:
        event.remove(legacy_database.engine, "before_cursor_execute", record_read_writes)

    _assert_closed_unavailable(unavailable)
    assert writes == []
    assert await _coverage_integrity_snapshot(legacy_database) == damaged


@pytest.mark.asyncio
async def test_install_rolls_back_receipt_page_one_then_exhausts_257_genuine_receipts(
    legacy_database,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    household_id = UUID(int=1901)
    specs = tuple(
        _spec(
            index,
            household_id=household_id,
            subject_id=UUID(int=1902),
            issued_at=_BASE_TIME,
            route_id=UUID(int=200_000 + index),
            receipt_outcome="answered_with_citations",
        )
        for index in range(257)
    )
    chains = await _create_legacy_sources(
        database=legacy_database,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        specs=specs,
    )
    assert all(chain.receipt is not None for chain in chains)
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql(
            "CREATE TRIGGER search_status_test_abort_receipt_page_two "
            "BEFORE UPDATE OF receipt_id ON search_status_route_index "
            "WHEN OLD.receipt_id IS NULL AND NEW.receipt_id IS NOT NULL "
            "AND (SELECT COUNT(*) FROM search_status_route_index "
            "WHERE receipt_id IS NOT NULL)>=256 "
            "BEGIN SELECT RAISE(ABORT,'test interruption after receipt page one'); END"
        ),
    )
    before = await _coverage_integrity_snapshot(legacy_database)

    with pytest.raises(DatabaseError, match="test interruption after receipt page one"):
        await _install(legacy_database, repository)

    assert await _coverage_integrity_snapshot(legacy_database) == before
    assert await _coverage_and_index_count(legacy_database) == ("incomplete", 0)
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql("DROP TRIGGER search_status_test_abort_receipt_page_two"),
    )
    page_queries = await _install_with_page_query_trace(legacy_database, repository)
    route_queries = tuple(query for query in page_queries if query.source == "route")
    receipt_queries = tuple(query for query in page_queries if query.source == "receipt")
    assert len(route_queries) >= 2
    assert len(receipt_queries) >= 2
    for query in page_queries:
        _assert_bounded_keyset_query(query)
    expected_route_cursor = sorted(
        f"search.route.authorization.{spec.route_authorization_id}" for spec in specs
    )[255]
    expected_receipt_cursor = sorted(f"search.receipt.{spec.turn_id}" for spec in specs)[255]
    assert any("" in query.parameters for query in route_queries)
    assert any(expected_route_cursor in query.parameters for query in route_queries)
    assert any("" in query.parameters for query in receipt_queries)
    assert any(expected_receipt_cursor in query.parameters for query in receipt_queries)
    assert await _coverage_and_index_count(legacy_database) == ("complete", 257)
    async with legacy_database.factory() as uow:
        counts, receipt_links = await uow.run_sync(
            lambda db: (
                tuple(
                    db.exec_driver_sql(
                        "SELECT installed_route_count, installed_receipt_count "
                        "FROM search_status_coverage WHERE singleton=1"
                    ).one()
                ),
                tuple(
                    tuple(row)
                    for row in db.exec_driver_sql(
                        "SELECT route_authorization_id, receipt_id FROM search_status_route_index"
                    ).fetchall()
                ),
            )
        )
        await uow.rollback()
    assert counts == (257, 257)
    assert set(receipt_links) == {
        (chain.spec.route_authorization_id.bytes, chain.receipt.receipt_id.bytes)
        for chain in chains
        if chain.receipt is not None
    }
    selected = await _select(legacy_database, repository, household_id)
    assert selected is not None
    assert selected.ordering_kind == "legacy_issue_time"
    assert selected.route_authorization_id == chains[-1].spec.route_authorization_id
    assert chains[-1].receipt is not None
    assert selected.search_receipt_id == chains[-1].receipt.receipt_id
    assert selected.receipt_occurred_at == chains[-1].receipt.occurred_at


@pytest_asyncio.fixture
async def installed_source(
    legacy_database, route_clock, catalog, provider_reviews, budget_evidence, request
):
    chain = (
        await _create_legacy_sources(
            database=legacy_database,
            route_clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            specs=(
                _spec(
                    1,
                    household_id=UUID(int=2101),
                    subject_id=UUID(int=2102),
                    issued_at=_BASE_TIME,
                    receipt_outcome=getattr(request, "param", "answered_with_citations"),
                ),
            ),
        )
    )[0]
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)
    return chain, repository


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "household_id", [None, True, 1, "00000000-0000-0000-0000-000000000001", UUID(int=0)]
)
async def test_read_rejects_nonexact_or_nil_household(
    legacy_database, route_clock, budget_evidence, household_id
):
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)
    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        await _select(legacy_database, repository, household_id)
    _assert_reason(unavailable, "source_corrupt")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("turn_id", bytes(16)),
        ("turn_id", "not-a-blob"),
        ("revision", 0.5),
        ("revision", -1),
        ("issued_at", "2026-09-23T01:02:03.000004+00:00"),
        ("issued_at", "2026-02-30T01:02:03.000004Z"),
        ("issued_at", "2027-09-23T01:02:03.000004Z"),
        ("phase", "answered"),
        ("validation_entered", 0),
    ],
)
async def test_read_validates_persisted_primitives_inside_source_boundary(
    installed_source, legacy_database, column, value
):
    chain, repository = installed_source
    before = await _coverage_integrity_snapshot(legacy_database)

    def corrupt_and_read(db):
        db.exec_driver_sql(
            "CREATE TEMP TABLE search_status_route_index "
            "AS SELECT * FROM main.search_status_route_index"
        )
        db.exec_driver_sql(f"UPDATE search_status_route_index SET {column}=?", (value,))
        with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
            repository.select_in_uow(db, household_id=chain.spec.household_id)
        _assert_closed_unavailable(unavailable)

    async with legacy_database.factory() as uow:
        await uow.run_sync(corrupt_and_read)
        await uow.rollback()
    assert await _coverage_integrity_snapshot(legacy_database) == before


@pytest.mark.asyncio
async def test_startup_reverse_inventory_includes_malformed_blob_keys(
    installed_source, legacy_database
):
    _, repository = installed_source

    def corrupt_and_validate(db):
        db.exec_driver_sql(
            "CREATE TEMP TABLE search_status_route_index "
            "AS SELECT * FROM main.search_status_route_index"
        )
        db.exec_driver_sql(
            "INSERT INTO search_status_route_index SELECT * FROM main.search_status_route_index"
        )
        db.exec_driver_sql(
            "UPDATE search_status_route_index SET route_authorization_id='malformed-orphan' "
            "WHERE rowid=2"
        )
        with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
            repository.install_legacy_index_in_uow(db)
        _assert_closed_unavailable(unavailable)

    async with legacy_database.factory() as uow:
        await uow.run_sync(corrupt_and_validate)
        await uow.rollback()


@pytest.mark.asyncio
async def test_current_and_retained_equal_sequence_different_keys_are_damage(
    installed_source, legacy_database, route_clock
):
    chain, repository = installed_source
    household = chain.spec.household_id.bytes
    now = route_clock.now().strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    def corrupt_and_read(db):
        # Negative metadata forgery only. No positive new-operation producer proof.
        db.exec_driver_sql(
            "INSERT INTO search_status_household VALUES(?,1,?,1)", (household, UUID(int=2201).bytes)
        )
        db.exec_driver_sql(
            "INSERT INTO search_status_current (household_id,operation_id,admission_sequence,"
            "turn_id,context_session_id,revision,phase,validation_entered,cleanup_complete,"
            "admitted_at,transitioned_at) "
            "VALUES(?,?,1,?,?,0,'starting',0,0,?,?)",
            (household, UUID(int=2201).bytes, UUID(int=2202).bytes, UUID(int=2203).bytes, now, now),
        )
        db.exec_driver_sql(
            "UPDATE search_status_route_index SET ordering_kind='admission_sequence',"
            "operation_id=?,"
            "admission_sequence=1,phase='answered',validation_entered=1",
            (UUID(int=2204).bytes,),
        )
        with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
            repository.select_in_uow(db, household_id=chain.spec.household_id)
        _assert_closed_unavailable(unavailable)

    async with legacy_database.factory() as uow:
        await uow.run_sync(corrupt_and_read)
        await uow.rollback()


@pytest.mark.asyncio
async def test_missing_pointer_target_fails_even_with_valid_legacy_winner(
    installed_source, legacy_database
):
    chain, repository = installed_source
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql(
            "INSERT INTO search_status_household VALUES(?,1,?,1)",
            (chain.spec.household_id.bytes, UUID(int=2301).bytes),
        ),
    )
    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        await _select(legacy_database, repository, chain.spec.household_id)
    _assert_reason(unavailable, "coverage_mismatch")


@pytest.mark.asyncio
async def test_successful_read_samples_clock_once_and_never_writes(
    installed_source, legacy_database, route_clock, budget_evidence
):
    chain, _ = installed_source

    class CountingClock:
        calls = 0

        def now(self):
            self.calls += 1
            return route_clock.now()

    clock = CountingClock()
    repository = SqlSearchStatusRepository(
        budget_evidence=budget_evidence,
        clock=clock,
        status=_SearchStatusBridge(process_epoch=uuid4(), clock=clock)._worker_facet(),
    )
    before = await _coverage_integrity_snapshot(legacy_database)
    statements = []

    def record(_connection, _cursor, statement, _parameters, _context, _many):
        statements.append(statement)

    event.listen(legacy_database.engine, "before_cursor_execute", record)
    try:
        assert await _select(
            legacy_database, repository, chain.spec.household_id
        ) == _expected_evidence(chain)
    finally:
        event.remove(legacy_database.engine, "before_cursor_execute", record)
    assert clock.calls == 1
    assert not any(
        statement.lstrip().split(None, 1)[0].upper() in {"INSERT", "UPDATE", "DELETE", "REPLACE"}
        for statement in statements
    )
    assert not any(" GLOB " in statement for statement in statements)
    assert await _coverage_integrity_snapshot(legacy_database) == before


@pytest.mark.asyncio
async def test_complete_marker_counts_are_historical_not_current_totals(
    installed_source, legacy_database
):
    chain, repository = installed_source
    # Historical installation may have contained sources subsequently removed
    # by a real owner. This tests marker semantics, not that future owner writer.
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql(
            "UPDATE search_status_coverage SET installed_route_count=17, installed_receipt_count=9"
        ),
    )
    before = await _coverage_integrity_snapshot(legacy_database)
    await _install(legacy_database, repository)
    assert await _select(
        legacy_database, repository, chain.spec.household_id
    ) == _expected_evidence(chain)
    assert await _coverage_integrity_snapshot(legacy_database) == before


@pytest.mark.asyncio
async def test_retained_empty_watermark_is_preserved(legacy_database, route_clock, budget_evidence):
    household = UUID(int=2501)
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)
    await _mutate(
        legacy_database,
        lambda db: db.exec_driver_sql(
            "INSERT INTO search_status_household VALUES(?,9,NULL,NULL)",
            (household.bytes,),
        ),
    )
    before = await _coverage_integrity_snapshot(legacy_database)
    await _install(legacy_database, repository)
    assert await _select(legacy_database, repository, household) is None
    assert await _coverage_integrity_snapshot(legacy_database) == before


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("column", "value", "reason"),
    [
        ("projection_version", 2, "coverage_version"),
        ("writer_protocol_version", 2, "coverage_version"),
        ("admission_baseline", 1, "coverage_version"),
        ("installed_route_count", None, "source_corrupt"),
    ],
)
async def test_complete_marker_requires_exact_protocol_and_counts(
    installed_source, legacy_database, column, value, reason
):
    chain, repository = installed_source

    def corrupt_and_read(db):
        db.exec_driver_sql(
            "CREATE TEMP TABLE search_status_coverage AS SELECT * FROM main.search_status_coverage"
        )
        db.exec_driver_sql(f"UPDATE search_status_coverage SET {column}=?", (value,))
        with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
            repository.select_in_uow(db, household_id=chain.spec.household_id)
        _assert_reason(unavailable, reason)

    async with legacy_database.factory() as uow:
        await uow.run_sync(corrupt_and_read)
        await uow.rollback()


@pytest.mark.asyncio
async def test_read_sql_failure_is_content_free_unavailable(installed_source, legacy_database):
    chain, repository = installed_source

    def corrupt_and_read(db):
        db.exec_driver_sql(
            "ALTER TABLE search_status_coverage RENAME TO inaccessible_status_coverage"
        )
        with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
            repository.select_in_uow(db, household_id=chain.spec.household_id)
        _assert_reason(unavailable, "accounting_unavailable")

    async with legacy_database.factory() as uow:
        await uow.run_sync(corrupt_and_read)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("settle", "outcome"),
    [(False, "succeeded"), (True, "failed"), (True, "cancelled"), (True, "ambiguous")],
)
async def test_legacy_outstanding_and_conservative_sources_do_not_require_success_receipt(
    legacy_database, route_clock, catalog, provider_reviews, budget_evidence, settle, outcome
):
    spec = replace(
        _spec(1, household_id=UUID(int=2401), subject_id=UUID(int=2402), issued_at=_BASE_TIME),
        settle=settle,
        call_outcome=outcome,
    )
    chain = (
        await _create_legacy_sources(
            database=legacy_database,
            route_clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            specs=(spec,),
        )
    )[0]
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)
    result = await _select(legacy_database, repository, spec.household_id)
    assert result is not None
    assert result.reservation_id == chain.reservation_id
    assert result.provider_call_id == chain.provider_call_id
    assert result.cost_ledger_id == chain.cost_ledger_id
    assert result.settled_at == chain.settled_at
    assert result.search_receipt_id is result.receipt_outcome is result.phase is None


@pytest.mark.asyncio
@pytest.mark.parametrize("installed_source", [None], indirect=True)
@pytest.mark.parametrize("phase", ["reserved", "first_pass", "validating", "closing"])
async def test_retained_active_new_annotation_cannot_lose_current_owner(
    installed_source, legacy_database, phase
):
    chain, repository = installed_source

    def corrupt_and_read(db):
        db.exec_driver_sql(
            "INSERT INTO search_status_household VALUES(?,1,NULL,NULL)",
            (chain.spec.household_id.bytes,),
        )
        db.exec_driver_sql(
            "UPDATE search_status_route_index SET ordering_kind='admission_sequence',"
            "operation_id=?,admission_sequence=1,phase=?,validation_entered=?",
            (UUID(int=2601).bytes, phase, int(phase == "validating")),
        )
        with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
            repository.select_in_uow(db, household_id=chain.spec.household_id)
        _assert_closed_unavailable(unavailable)

    async with legacy_database.factory() as uow:
        await uow.run_sync(corrupt_and_read)
        await uow.rollback()


def _forge_current_for_negative_test(db, chain, *, phase, validation, transitioned_at):
    """Corrupt genuine legacy metadata; never a positive producer fixture."""
    operation_id = UUID(int=2701).bytes
    db.exec_driver_sql(
        "INSERT INTO search_status_household VALUES(?,1,?,1)",
        (chain.spec.household_id.bytes, operation_id),
    )
    receipt_id = None if chain.receipt is None else chain.receipt.receipt_id.bytes
    db.exec_driver_sql(
        "UPDATE search_status_route_index SET ordering_kind='admission_sequence',"
        "operation_id=?,admission_sequence=1,revision=1,phase=?,validation_entered=?",
        (operation_id, phase, int(validation)),
    )
    db.exec_driver_sql(
        "INSERT INTO search_status_current (household_id,operation_id,admission_sequence,"
        "turn_id,context_session_id,revision,phase,validation_entered,cleanup_complete,"
        "admitted_at,transitioned_at,reservation_id,route_authorization_id,receipt_id) "
        "VALUES(?,?,1,?,?,1,?,?,0,?,?,?,?,?)",
        (
            chain.spec.household_id.bytes,
            operation_id,
            chain.spec.turn_id.bytes,
            None if phase in {"answered", "rejected"} else chain.route.session_id.bytes,
            phase,
            int(validation),
            chain.spec.issued_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            transitioned_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            chain.reservation_id.bytes,
            chain.spec.route_authorization_id.bytes,
            receipt_id,
        ),
    )


@pytest.mark.asyncio
async def test_current_copy_reopens_index_issue_time(
    installed_source, legacy_database, route_clock
):
    chain, repository = installed_source

    def corrupt_and_read(db):
        _forge_current_for_negative_test(
            db, chain, phase="answered", validation=True, transitioned_at=route_clock.now()
        )
        db.exec_driver_sql(
            "UPDATE search_status_route_index SET issued_at=?",
            (route_clock.now().strftime("%Y-%m-%dT%H:%M:%S.%fZ"),),
        )
        with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
            repository.select_in_uow(db, household_id=chain.spec.household_id)
        _assert_reason(unavailable, "source_binding")

    async with legacy_database.factory() as uow:
        await uow.run_sync(corrupt_and_read)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("installed_source", [None], indirect=True)
async def test_validation_transition_cannot_precede_real_successful_settlement(
    installed_source, legacy_database
):
    chain, repository = installed_source
    assert chain.settled_at > chain.spec.issued_at

    def corrupt_and_read(db):
        _forge_current_for_negative_test(
            db, chain, phase="validating", validation=True, transitioned_at=chain.spec.issued_at
        )
        with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
            repository.select_in_uow(db, household_id=chain.spec.household_id)
        _assert_reason(unavailable, "source_binding")

    async with legacy_database.factory() as uow:
        await uow.run_sync(corrupt_and_read)
        await uow.rollback()


@pytest.mark.asyncio
@pytest.mark.parametrize("absent_accounting", [False, True])
async def test_closing_validation_bit_requires_real_successful_accounting(
    legacy_database, route_clock, catalog, provider_reviews, budget_evidence, absent_accounting
):
    spec = replace(
        _spec(1, household_id=UUID(int=2801), subject_id=UUID(int=2802), issued_at=_BASE_TIME),
        call_outcome="failed",
    )
    chain = (
        await _create_legacy_sources(
            database=legacy_database,
            route_clock=route_clock,
            catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            specs=(spec,),
        )
    )[0]
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    await _install(legacy_database, repository)

    def corrupt_and_read(db):
        _forge_current_for_negative_test(
            db, chain, phase="closing", validation=True, transitioned_at=route_clock.now()
        )
        if absent_accounting:
            db.exec_driver_sql("DELETE FROM search_status_route_index")
            db.exec_driver_sql(
                "UPDATE search_status_current SET route_authorization_id=NULL,reservation_id=NULL"
            )
        with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
            repository.select_in_uow(db, household_id=chain.spec.household_id)
        _assert_reason(unavailable, "accounting_unavailable")

    async with legacy_database.factory() as uow:
        await uow.run_sync(corrupt_and_read)
        await uow.rollback()


class _DeferredReadFailure:
    """Test-only fault after the original result has executed and been consumed."""

    def __init__(self, result, events):
        self.result = result
        self.events = events

    def mappings(self):
        return _DeferredReadFailure(self.result.mappings(), self.events)

    def _fail(self, method):
        self.events.append(method)
        raise OperationalError(
            "synthetic private read statement",
            ("synthetic private parameter",),
            RuntimeError("synthetic deferred fetch failure"),
        )

    def all(self):
        assert self.result.all()
        self._fail("all")

    def first(self):
        assert self.result.first() is not None
        self._fail("first")

    def fetchone(self):
        assert self.result.fetchone() is not None
        self._fail("fetchone")

    def fetchall(self):
        assert self.result.fetchall()
        self._fail("fetchall")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("target", "method"),
    [("coverage", "all"), ("route", "fetchone"), ("index", "first")],
)
async def test_deferred_read_failure_is_closed_after_successful_execute(
    installed_source, legacy_database, monkeypatch, target, method
):
    chain, repository = installed_source
    before = await _coverage_integrity_snapshot(legacy_database)
    events = []

    def read_with_fault(db):
        original_execute = db.exec_driver_sql

        def execute(statement, parameters=()):
            result = original_execute(statement, parameters)
            matched = (
                (
                    target == "coverage"
                    and statement == "SELECT * FROM search_status_coverage LIMIT 2"
                )
                or (
                    target == "route"
                    and statement == "SELECT value_json FROM runtime_settings WHERE key=?"
                    and parameters
                    == (f"search.route.authorization.{chain.spec.route_authorization_id}",)
                )
                or (
                    target == "index"
                    and "ordering_kind='legacy_issue_time'" in statement
                    and statement.startswith("SELECT * FROM search_status_route_index")
                )
            )
            if matched:
                events.append("executed")
                return _DeferredReadFailure(result, events)
            return result

        # Keep the actual original UoW and connection; only one real result's
        # consumption is faulted, after the original execute has succeeded.
        with monkeypatch.context() as patch:
            patch.setattr(db, "exec_driver_sql", execute)
            repository.select_in_uow(db, household_id=chain.spec.household_id)

    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        async with legacy_database.factory() as uow:
            await uow.run_sync(read_with_fault)
    _assert_reason(unavailable, "accounting_unavailable")
    assert str(unavailable.value) == "accounting_unavailable"
    assert unavailable.value.__cause__ is None
    assert events == ["executed", method]
    assert await _coverage_integrity_snapshot(legacy_database) == before


@pytest.mark.asyncio
async def test_deferred_installer_page_failure_rolls_back_tentative_route_index(
    legacy_database, route_clock, catalog, provider_reviews, budget_evidence, monkeypatch
):
    await _create_legacy_sources(
        database=legacy_database,
        route_clock=route_clock,
        catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        specs=(
            _spec(
                1,
                household_id=UUID(int=2901),
                subject_id=UUID(int=2902),
                issued_at=_BASE_TIME,
                receipt_outcome="answered_with_citations",
            ),
        ),
    )
    await legacy_database.migrate_to_head()
    repository = _repository(budget_evidence, route_clock)
    before = await _coverage_integrity_snapshot(legacy_database)
    events = []

    def install_with_fault(db):
        original_execute = db.exec_driver_sql

        def execute(statement, parameters=()):
            result = original_execute(statement, parameters)
            if "key GLOB 'search.receipt.*'" in statement:
                _assert_bounded_keyset_query(LegacyPageQuery("receipt", statement, parameters))
                assert parameters == ("",)
                assert (
                    original_execute("SELECT COUNT(*) FROM search_status_route_index").scalar_one()
                    == 1
                )
                assert (
                    original_execute("SELECT state FROM search_status_coverage").scalar_one()
                    == "incomplete"
                )
                events.append("executed_after_tentative_index")
                return _DeferredReadFailure(result, events)
            return result

        with monkeypatch.context() as patch:
            patch.setattr(db, "exec_driver_sql", execute)
            repository.install_legacy_index_in_uow(db)

    with pytest.raises(SearchStatusSourceUnavailable) as unavailable:
        async with legacy_database.factory() as uow:
            await uow.run_sync(install_with_fault)
            await uow.commit()
    _assert_reason(unavailable, "accounting_unavailable")
    assert str(unavailable.value) == "accounting_unavailable"
    assert unavailable.value.__cause__ is None
    assert events == ["executed_after_tentative_index", "fetchall"]
    assert await _coverage_integrity_snapshot(legacy_database) == before
    assert await _coverage_and_index_count(legacy_database) == ("incomplete", 0)
