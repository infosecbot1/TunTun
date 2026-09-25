"""UNEXECUTED source-only preparation for genuine owned budget source writes.

Prerequisites: adopted mandatory SearchBudgetService wiring/owner keywords,
BudgetGuard._prepare_reservation/_reserve_search, reservation bind and exact
read-only verifier. Missing callable prerequisites are NOT behavioral RED.
Never construct positive accounting/status rows, candidates or simulated owners.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from copy import copy
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from pydantic import ValidationError
from sqlalchemy import Engine, event
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes, parse_contract_json
from tuntun_contracts.budget import BudgetReservationRequest, LlmUsageUnits, WebSearchUsageUnits
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.budget.guard import BudgetGuard, BudgetTurnBindingV1
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.providers.review import RuntimeProviderIdentity, SqlcipherCurrentProviderReviews
from tuntun_core.services.search.consent_budget import SearchBudgetService
from tuntun_core.services.search.operation_handoff import _OperationHandoff, _Record
from tuntun_core.services.search.receipts import verify_search_accounting_in_uow
from tuntun_core.services.search.status_writes import _SearchStatusBridge, _SourceIds, _WorkerFacet
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
_NOW = datetime(2026, 9, 23, 1, 2, 3, 4, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class _Database:
    engine: Engine
    factory: AsyncUnitOfWorkFactory


@pytest_asyncio.fixture
async def database(tmp_path: Path) -> AsyncIterator[_Database]:
    private = Path(os.path.realpath(tmp_path)) / "owned-budget"
    private.mkdir(mode=0o700)
    path = private / "status-budget.db"
    key = bytes(range(32))
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = key
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(path, key)
    factory = AsyncUnitOfWorkFactory(engine)
    try:
        yield _Database(engine, factory)
    finally:
        await factory.aclose()
        engine.dispose()
        for candidate in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
            candidate.unlink(missing_ok=True)


@pytest.fixture
def route_clock() -> FakeClock:
    return FakeClock(_NOW)


class _RuntimeIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        assert provider == "openai"
        return RuntimeProviderIdentity(
            project_id_commitment_sha256="a" * 64,
            credential_kind="project_service_account",
            admin_key_present=False,
        )


def _review(now: datetime) -> dict[str, Any]:
    # Same canonical reviewed fixture recipe as unit/budget/test_boundaries.py.
    hard: dict[str, Any] = {
        "project_id_commitment_sha256": "a" * 64,
        "threshold_micros_usd": 100_000_000,
        "currency": "USD",
        "interval": "provider_month",
        "enforcement_status": "enforcing",
        "dashboard_evidence_sha256": "b" * 64,
        "runtime_credential_kind": "project_service_account",
        "runtime_admin_key_present": False,
    }
    committed = {name: hard[name] for name in (
        "project_id_commitment_sha256", "threshold_micros_usd", "currency",
        "interval", "enforcement_status", "dashboard_evidence_sha256",
    )}
    hard["settings_commitment_sha256"] = hashlib.sha256(
        canonical_mapping_bytes(committed)
    ).hexdigest()
    return {
        "schema_version": "tuntun.provider-review.v1", "provider": "openai",
        "accepted": True, "expires_at": utc_storage(now + timedelta(days=90)),
        "source_changed": False, "dashboard_changed": False,
        "purposes": ["cloud_stt", "cloud_reasoning", "cloud_tts", "web_search"],
        "models": ["gpt-5.6-sol"], "endpoint": "https://api.openai.com/v1",
        "workspace_id": None, "region": "global", "review_version": 1,
        "source_sha256": "c" * 64, "provider_hard_limit": hard,
    }


async def _setting(database: _Database, key: str, value: dict[str, Any], now: datetime) -> None:
    encoded, updated_at = canonical_mapping_bytes(value).decode(), utc_storage(now)

    def write(tx: UnitOfWorkProtocol) -> None:
        tx.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,"
            "updated_at=excluded.updated_at,version=runtime_settings.version+1",
            (key, encoded, updated_at),
        )

    async with database.factory() as original:
        await original.run_sync(write)
        await original.commit()


class _NoResources:
    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        raise AssertionError("these fixtures never claim resource cleanup")


@dataclass(frozen=True, slots=True)
class _Owner:
    handoff: _OperationHandoff
    record: _Record
    status: _WorkerFacet
    repository: SqlSearchStatusRepository
    guard: BudgetGuard
    service: SearchBudgetService
    clock: FakeClock
    evidence: BudgetEvidenceService
    originals: list[AsyncUnitOfWork]


@contextmanager
def _owner(database, clock, catalog, evidence, *, hard=150_000_000, soft=100_000_000):
    # Invoked inside each TEST TASK; no body is entered by an async fixture task.
    admission = SessionAdmission(uuid4(), uuid4(), context_session_id=uuid4())
    tracker = PrivacyOperationTracker(None, max_turns=2)
    tracker.admit_turn(household_id=admission.household_id, turn_id=admission.turn_id, permit=None)
    bridge = _SearchStatusBridge(process_epoch=uuid4(), clock=clock)
    status = bridge._worker_facet()
    handoff = _OperationHandoff(
        tracker, lambda _: admission, _NoResources(), _NoResources(), status=bridge
    )
    repository = SqlSearchStatusRepository(budget_evidence=evidence, clock=clock, status=status)
    originals: list[AsyncUnitOfWork] = []

    def original_factory() -> AsyncUnitOfWork:
        # Observe identity only; return the actual original, never an ownership wrapper.
        original = database.factory()
        originals.append(original)
        return original

    guard = BudgetGuard(
        original_factory, clock, catalog, SqlcipherCurrentProviderReviews(_RuntimeIdentities()),
        evidence, hard_limit=hard, soft_limit=soft,
    )
    service = SearchBudgetService(guard, status=status, status_repository=repository)
    record = handoff.begin(admission.turn_id)
    try:
        yield _Owner(handoff, record, status, repository, guard, service, clock, evidence, originals)
    finally:
        # Lifetime release only, never durable cleanup completion or handoff.finish.
        if record.lease is not None:
            record.lease.finish_body()


def _cursor(owner: _Owner) -> tuple[Any, ...] | None:
    assert owner.record.status is not None
    value = owner.record.status.cursor
    if value is None:
        return None
    return (value.key, value.revision, value.phase, value.validation_entered,
            value.cleanup_complete, value.sources)


async def _commit_status(database, owner, permit, write) -> None:
    previous = _cursor(owner)
    original = database.factory()
    try:
        async with original:
            owner.handoff.status_bind_transaction(owner.record, permit, original)
            await original.run_sync(write)
            assert _cursor(owner) == previous
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
            await original.commit()
            assert _cursor(owner) == previous
            assert owner.handoff.status_acknowledge(owner.record, permit) == "unresolved"
    finally:
        acknowledgment = owner.handoff.status_acknowledge(owner.record, permit)
    assert acknowledgment == "committed"
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete


async def _ready(database: _Database, owner: _Owner) -> None:
    await _setting(database, "provider.review.openai", _review(owner.clock.now()), owner.clock.now())
    repository = owner.repository
    async with database.factory() as original:
        await original.run_sync(repository.install_legacy_index_in_uow)
        await original.commit()
    start = owner.handoff.status_start(owner.record)

    def begin(tx: UnitOfWorkProtocol) -> None:
        repository.start_in_uow(
            tx, household_id=start._household_id, operation_id=start._operation_id,
            turn_id=start._turn_id, context_session_id=start._context_session_id,
            admitted_at=start._admitted_at, ownership=start,
        )

    await _commit_status(database, owner, start, begin)
    permit = owner.handoff.status_mutation(owner.record, event="decision_entered", sources=_SourceIds())

    def decide(tx: UnitOfWorkProtocol) -> None:
        repository.transition_in_uow(
            tx, key=permit._key, expected_revision=permit._expected_revision,
            ownership=permit, event="decision_entered", phase="deciding", validation_entered=False,
        )

    await _commit_status(database, owner, permit, decide)
    assert _cursor(owner)[1:] == (1, "deciding", False, False, _SourceIds())


def _request(owner: _Owner, *, category: str = "web_search", **changes: Any):
    usage = (WebSearchUsageUnits(category="web_search", input_tokens=1, output_tokens=1,
                                web_search_calls=1) if category == "web_search" else
             LlmUsageUnits(category="llm", input_tokens=1, output_tokens=1))
    values = {
        "household_id": owner.record.admission.household_id,
        "turn_id": owner.record.admission.turn_id, "request_id": uuid4(), "attempt_id": uuid4(),
        "provider": "openai", "model": "gpt-5.6-sol", "category": category,
        "usage_ceiling": usage, "month_key": singapore_month_key(owner.clock.now()),
    }
    values.update(changes)
    return BudgetReservationRequest(**values)


def _prepare(owner: _Owner, request):
    reservation_id = uuid4()
    prepared = owner.guard._prepare_reservation(request, reservation_id=reservation_id)
    permit = owner.handoff.status_mutation(
        owner.record, event="bind_reservation", sources=_SourceIds(reservation_id=reservation_id)
    )
    return prepared, permit, reservation_id


async def _reserve(owner: _Owner, prepared, permit, **overrides):
    args = dict(handoff=owner.handoff, record=owner.record, ownership=permit,
                status=owner.status, status_repository=owner.repository)
    args.update(overrides)
    return await owner.guard._reserve_search(prepared, **args)


def _snapshot_in_uow(tx: UnitOfWorkProtocol) -> tuple[Any, ...]:
    names = tx.exec_driver_sql(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    result = []
    for (name,) in names:
        quoted = '"' + name.replace('"', '""') + '"'
        columns = tx.exec_driver_sql(f"SELECT * FROM {quoted} LIMIT 0").keys()
        order = ",".join(str(index + 1) for index in range(len(columns)))
        rows = tx.exec_driver_sql(f"SELECT * FROM {quoted} ORDER BY {order}").fetchall()
        result.append((name, tuple(tuple(row) for row in rows)))
    return tuple(result)


async def _snapshot(database: _Database):
    async with database.factory() as original:
        return await original.run_sync(_snapshot_in_uow)


async def _assert_bound(database, owner, request, result, *, revision=2):
    repository, evidence = owner.repository, owner.evidence
    key = _cursor(owner)[0]
    now = owner.clock.now()
    household, turn = request.household_id, request.turn_id
    reservation_id = result.reservation_id
    allowed = result.outcome in {"allow", "allow_soft_warning"}
    phase = "reserved" if allowed else "deciding"

    def read(tx: UnitOfWorkProtocol):
        selected = repository.select_in_uow(tx, household_id=household)
        assert selected.operation_key == key
        assert (selected.revision, selected.phase, selected.validation_entered) == (revision, phase, False)
        assert (selected.turn_id, selected.reservation_id) == (turn, reservation_id)
        assert (selected.route_authorization_id, selected.provider_call_id,
                selected.cost_ledger_id, selected.search_receipt_id,
                selected.decision_audit_receipt_id) == (None,) * 5
        current = tx.exec_driver_sql(
            "SELECT context_session_id,cleanup_complete FROM search_status_current "
            "WHERE household_id=?", (household.bytes,),
        ).one()
        assert current[0] == session_id.bytes
        assert current[1] == 0
        rows = tx.exec_driver_sql("SELECT * FROM budget_reservations").mappings().all()
        row = next(row for row in rows if row["id"] == str(reservation_id))
        assert row["request_id"] == str(request.request_id)
        assert row["attempt_id"] == str(request.attempt_id)
        assert row["category"] == "web_search"
        assert row["state"] == ("reserved" if allowed else "denied")
        assert row["outcome"] == result.outcome
        assert row["transport_phase"] == "not_claimed"
        assert row["reserved_micros_sgd"] == result.amount_micros_sgd
        assert row["charged_micros_sgd"] is None
        assert row["usage_ceiling_json"] == canonical_bytes(request.usage_ceiling).decode()
        binding = tx.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?", (f"budget.turn.{reservation_id}",)
        ).scalar_one()
        parsed = parse_contract_json(
            BudgetTurnBindingV1, binding.encode(), max_bytes=1_024, require_canonical=True
        )
        assert parsed == BudgetTurnBindingV1(household_id=household, turn_id=turn,
                                            request_id=request.request_id, attempt_id=request.attempt_id)
        assert binding == canonical_bytes(parsed).decode()
        if result.outcome in {"deny_unknown_price", "deny_cloud_egress_frozen"}:
            assert result.pricing_commitment is None
            assert all(row[name] is None for name in (
                "price_snapshot_json", "primary_accounting_basis", "missing_evidence_policy",
                "pricing_version", "price_source_sha256", "fx_version", "fx_source_sha256",
                "pricing_commitment_key_id", "pricing_commitment_hmac_b64",
            ))
        else:
            evidence.require_pricing_snapshot(row)
            assert result.pricing_commitment is not None
        proof = verify_search_accounting_in_uow(
            tx, reservation_id=reservation_id, household_id=household, turn_id=turn,
            route=None, budget_evidence=evidence, now=now,
        )
        assert proof.reservation_id == reservation_id
        assert proof.reservation_outcome == result.outcome
        assert proof.reservation_state == row["state"]
        assert proof.reserved_micros_sgd == result.amount_micros_sgd
        assert proof.provider_call_id is None and proof.cost_ledger_id is None
        assert proof.charged_micros_sgd is None
        assert tx.exec_driver_sql("SELECT count(*) FROM provider_calls").scalar_one() == 0
        assert tx.exec_driver_sql("SELECT count(*) FROM cost_ledger").scalar_one() == 0
        assert tx.exec_driver_sql("SELECT count(*) FROM search_status_route_index").scalar_one() == 0
        assert tx.exec_driver_sql(
            "SELECT count(*) FROM runtime_settings WHERE key LIKE 'search.route.authorization.%' "
            "OR key LIKE 'search.receipt.%'"
        ).scalar_one() == 0
        return dict(row)

    session_id = owner.record.admission.context_session_id
    before = await _snapshot(database)
    async with database.factory() as original:
        row = await original.run_sync(read)
    assert await _snapshot(database) == before
    assert _cursor(owner) == (key, revision, phase, False, False, _SourceIds(reservation_id=reservation_id))
    return row


class _InjectedCASFailure(RuntimeError):
    pass


@contextmanager
def _fail_after_source(database: _Database) -> Iterator[list[dict[str, Any]]]:
    observed: list[dict[str, Any]] = []

    def fail(connection, cursor, statement, parameters, context, executemany):
        if not " ".join(statement.upper().split()).startswith("UPDATE SEARCH_STATUS_CURRENT"):
            return
        # Transparent driver fault at the real status CAS, after actual INSERTs.
        rows = connection.exec_driver_sql("SELECT * FROM budget_reservations").mappings().all()
        assert len(rows) == 1
        row = dict(rows[0])
        assert connection.exec_driver_sql(
            "SELECT count(*) FROM runtime_settings WHERE key=?", (f"budget.turn.{row['id']}",)
        ).scalar_one() == 1
        assert connection.exec_driver_sql(
            "SELECT revision FROM search_status_current"
        ).scalar_one() == 1
        if row["outcome"] == "allow_soft_warning":
            assert connection.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings WHERE key=?",
                (f"budget.soft_warning.{row['month_key']}",),
            ).scalar_one() == 1
        observed.append(row)
        raise _InjectedCASFailure("after genuine financial writes, at exact status CAS")

    event.listen(database.engine, "before_cursor_execute", fail)
    try:
        yield observed
    finally:
        event.remove(database.engine, "before_cursor_execute", fail)


@contextmanager
def _source_inserts(database: _Database) -> Iterator[list[str]]:
    statements: list[str] = []

    def observe(connection, cursor, statement, parameters, context, executemany):
        sql = " ".join(statement.upper().split())
        if sql.startswith("INSERT INTO BUDGET_RESERVATIONS"):
            statements.append(sql)

    event.listen(database.engine, "before_cursor_execute", observe)
    try:
        yield statements
    finally:
        event.remove(database.engine, "before_cursor_execute", observe)


@asynccontextmanager
async def _ignored_source_insert(database: _Database, target: str):
    predicates = {
        "reservation": ("budget_reservations", "NEW.category='web_search'"),
        "turn_binding": ("runtime_settings", "NEW.key LIKE 'budget.turn.%'"),
        "soft_warning": ("runtime_settings", "NEW.key LIKE 'budget.soft_warning.%'"),
    }
    table, predicate = predicates[target]
    name = f"test_owned_budget_ignore_{target}"
    create = f"CREATE TRIGGER {name} BEFORE INSERT ON {table} WHEN {predicate} BEGIN SELECT RAISE(IGNORE); END"
    async with database.factory() as original:
        await original.run_sync(lambda tx: _execute(tx, create))
        await original.commit()
    try:
        yield
    finally:
        async with database.factory() as original:
            await original.run_sync(lambda tx: _execute(tx, f"DROP TRIGGER {name}"))
            await original.commit()


def _execute(tx: UnitOfWorkProtocol, sql: str, parameters=()) -> None:
    tx.exec_driver_sql(sql, parameters)


@pytest.mark.parametrize("outcome", (
    "allow", "allow_soft_warning", "deny_hard_limit", "deny_unknown_price", "deny_cloud_egress_frozen",
))
async def test_public_service_binds_every_real_financial_outcome(
    database, route_clock, catalog, budget_evidence, outcome,
):
    if outcome == "deny_unknown_price":
        catalog = PriceCatalog(prices=(), fx=catalog.fx)
    with _owner(database, route_clock, catalog, budget_evidence,
                hard=1 if outcome == "deny_hard_limit" else 150_000_000,
                soft=1 if outcome == "allow_soft_warning" else 100_000_000) as owner:
        await _ready(database, owner)
        if outcome == "deny_cloud_egress_frozen":
            await _setting(database, "budget.cloud_egress_freeze.2026-09", {"frozen": True}, route_clock.now())
        request = _request(owner)
        result = await owner.service.reserve_one_call(
            context=request, input_token_ceiling=1, output_token_ceiling=1,
            handoff=owner.handoff, record=owner.record,
        )
        assert result.outcome == outcome
        assert result.amount_micros_sgd == (15_036 if outcome.startswith("allow") else 0)
        assert len(owner.originals) == 1
        assert owner.originals[0].transaction_outcome.state == "committed"
        assert owner.originals[0].transaction_outcome.exit_complete
        await _assert_bound(database, owner, request, result)
        rows = dict(await _snapshot(database))
        assert len(rows["budget_reservations"]) == 1
        warnings = [row for row in rows["runtime_settings"] if row[0] == "budget.soft_warning.2026-09"]
        assert len(warnings) == int(outcome == "allow_soft_warning")


async def test_status_cas_failure_rolls_back_already_written_source_binding_and_warning(
    database, route_clock, catalog, budget_evidence,
):
    with _owner(database, route_clock, catalog, budget_evidence, soft=1) as owner:
        await _ready(database, owner)
        before, prior = await _snapshot(database), _cursor(owner)
        request = _request(owner)
        with _fail_after_source(database) as observed:
            with pytest.raises(_InjectedCASFailure):
                await owner.service.reserve_one_call(
                    context=request, input_token_ceiling=1, output_token_ceiling=1,
                    handoff=owner.handoff, record=owner.record,
                )
        assert len(observed) == 1
        assert observed[0]["outcome"] == "allow_soft_warning"
        assert owner.originals[-1].transaction_outcome.state == "rolled_back"
        assert owner.originals[-1].transaction_outcome.exit_complete
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


async def test_financial_cursor_advances_only_after_actual_original_commit_exit_and_ack(
    database, route_clock, catalog, budget_evidence, monkeypatch,
):
    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        prior = _cursor(owner)
        committed, exited = AsyncUnitOfWork.commit, AsyncUnitOfWork.__aexit__
        boundaries = []

        async def observe_commit(original):
            await committed(original)
            if any(original is actual for actual in owner.originals):
                assert original.transaction_outcome.state == "committed"
                assert not original.transaction_outcome.exit_complete
                assert _cursor(owner) == prior
                boundaries.append("committed_before_exit")

        async def observe_exit(original, exc_type, exc_value, traceback):
            result = await exited(original, exc_type, exc_value, traceback)
            if any(original is actual for actual in owner.originals):
                assert original.transaction_outcome.state == "committed"
                assert original.transaction_outcome.exit_complete
                assert _cursor(owner) == prior
                boundaries.append("exited_before_ack")
            return result

        request = _request(owner)
        # Transparent loop-side observation of the original class's real methods;
        # no UoW/owner wrapper, synthetic outcome, or replacement worker callback.
        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "commit", observe_commit)
            patch.setattr(AsyncUnitOfWork, "__aexit__", observe_exit)
            result = await owner.service.reserve_one_call(
                context=request, input_token_ceiling=1, output_token_ceiling=1,
                handoff=owner.handoff, record=owner.record,
            )
        assert boundaries == ["committed_before_exit", "exited_before_ack"]
        await _assert_bound(database, owner, request, result)


@pytest.mark.parametrize("target", ("reservation", "turn_binding", "soft_warning"))
async def test_real_source_rowcount_failure_rolls_back_whole_transaction(
    database, route_clock, catalog, budget_evidence, target,
):
    with _owner(database, route_clock, catalog, budget_evidence, soft=1) as owner:
        await _ready(database, owner)
        before, prior = await _snapshot(database), _cursor(owner)
        prepared, permit, _ = _prepare(owner, _request(owner))
        async with _ignored_source_insert(database, target):
            with _source_inserts(database) as inserts:
                with pytest.raises(PermissionError, match=f"budget_{target}_insert_failed"):
                    await _reserve(owner, prepared, permit)
            assert len(inserts) == 1
        assert owner.handoff.status_acknowledge(owner.record, permit) == "rolled_back"
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


async def _rolled_back(database, owner, request):
    prepared, permit, reservation_id = _prepare(owner, request)
    before, prior = await _snapshot(database), _cursor(owner)
    with _fail_after_source(database) as observed:
        with pytest.raises(_InjectedCASFailure):
            await _reserve(owner, prepared, permit)
    assert len(observed) == 1
    assert observed[0]["id"] == str(reservation_id)
    assert owner.handoff.status_acknowledge(owner.record, permit) == "rolled_back"
    assert owner.originals[-1].transaction_outcome.state == "rolled_back"
    assert owner.originals[-1].transaction_outcome.exit_complete
    assert await _snapshot(database) == before
    assert _cursor(owner) == prior
    return prepared, permit, reservation_id, observed[0]


async def test_immutable_same_owner_retry_preserves_signed_source_uuid_and_times(
    database, route_clock, catalog, budget_evidence,
):
    with _owner(database, route_clock, catalog, budget_evidence, soft=1) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id, original_row = await _rolled_back(database, owner, request)
        route_clock.advance(1)
        owner.handoff.status_retry(owner.record, permit)
        result = await _reserve(owner, prepared, permit)
        assert result.reservation_id == reservation_id
        assert len(owner.originals) == 2 and owner.originals[0] is not owner.originals[1]
        assert owner.originals[1].transaction_outcome.state == "committed"
        assert owner.originals[1].transaction_outcome.exit_complete
        assert owner.handoff.status_acknowledge(owner.record, permit) == "committed"
        row = await _assert_bound(database, owner, request, result)
        # Full real source equality includes created/expiry, usage and signed pricing.
        assert row == original_row
        assert result.expires_at == parse_utc_storage(original_row["expires_at"])
        assert result.pricing_commitment.value_b64 == original_row["pricing_commitment_hmac_b64"]


@pytest.mark.parametrize("alteration", ("request_id", "attempt_id", "reservation_id", "copied_permit"))
async def test_rollback_retry_rejects_changed_input_or_token_before_source_insert(
    database, route_clock, catalog, budget_evidence, alteration,
):
    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id, _ = await _rolled_back(database, owner, request)
        owner.handoff.status_retry(owner.record, permit)
        if alteration in {"request_id", "attempt_id"}:
            changed = request.model_copy(update={alteration: uuid4()})
            prepared = owner.guard._prepare_reservation(changed, reservation_id=reservation_id)
        elif alteration == "reservation_id":
            prepared = owner.guard._prepare_reservation(request, reservation_id=uuid4())
        else:
            permit = copy(permit)
        before, prior = await _snapshot(database), _cursor(owner)
        with _source_inserts(database) as inserts:
            with pytest.raises(PermissionError):
                await _reserve(owner, prepared, permit)
        assert inserts == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


@pytest.mark.parametrize("constraint", (
    "expired_reservation", "changed_month", "missing_review", "expired_review",
    "wrong_review_purpose", "cloud_freeze", "current_commitments",
))
async def test_same_prepared_retry_rechecks_current_authorization_and_budget(
    database, route_clock, catalog, budget_evidence, constraint,
):
    if constraint == "changed_month":
        route_clock.advance(datetime(2026, 9, 30, 15, 59, 59, tzinfo=UTC) - route_clock.now())
        expires = datetime(2026, 11, 1, tzinfo=UTC)
        catalog = replace(catalog, prices=tuple(replace(row, expires_at=expires) for row in catalog.prices),
                          fx=replace(catalog.fx, expires_at=expires))
    with _owner(database, route_clock, catalog, budget_evidence, hard=20_000) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id, original_row = await _rolled_back(database, owner, request)
        if constraint == "expired_reservation":
            route_clock.advance(901)
        elif constraint == "changed_month":
            route_clock.advance(2)  # Still inside the original 900-second expiry.
        elif constraint == "missing_review":
            async with database.factory() as original:
                await original.run_sync(lambda tx: _execute(
                    tx, "DELETE FROM runtime_settings WHERE key='provider.review.openai'"))
                await original.commit()
        elif constraint in {"expired_review", "wrong_review_purpose"}:
            review = _review(route_clock.now())
            if constraint == "expired_review":
                review["expires_at"] = utc_storage(route_clock.now() + timedelta(seconds=1))
            else:
                review["purposes"] = ["cloud_reasoning"]
            await _setting(database, "provider.review.openai", review, route_clock.now())
            route_clock.advance(2)
        elif constraint == "cloud_freeze":
            await _setting(database, f"budget.cloud_egress_freeze.{request.month_key}",
                           {"frozen": True}, route_clock.now())
        else:
            # Genuine ordinary reservation changes live commitments, not fake ledger SQL.
            other = _request(owner, category="llm", usage_ceiling=LlmUsageUnits(
                category="llm", input_tokens=1_000, output_tokens=0))
            ordinary = await owner.guard.reserve(other)
            assert ordinary.outcome == "allow" and ordinary.amount_micros_sgd == 6_000
        owner.handoff.status_retry(owner.record, permit)
        before, prior = await _snapshot(database), _cursor(owner)
        if constraint in {"cloud_freeze", "current_commitments"}:
            result = await _reserve(owner, prepared, permit)
            assert result.reservation_id == reservation_id
            assert result.outcome == ("deny_cloud_egress_frozen" if constraint == "cloud_freeze" else "deny_hard_limit")
            row = await _assert_bound(database, owner, request, result)
            assert row["created_at"] == original_row["created_at"]
            assert row["expires_at"] == original_row["expires_at"]
        else:
            with _source_inserts(database) as inserts:
                with pytest.raises(PermissionError):
                    await _reserve(owner, prepared, permit)
            assert inserts == []
            assert await _snapshot(database) == before
            assert _cursor(owner) == prior


@pytest.mark.parametrize("mismatch", ("copied_permit", "record", "handoff", "task", "reservation_id"))
async def test_malformed_actual_ownership_rejects_before_any_source_insert(
    database, route_clock, catalog, budget_evidence, mismatch,
):
    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        with _owner(database, route_clock, catalog, budget_evidence) as other:
            request = _request(owner)
            prepared, permit, _ = _prepare(owner, request)
            before, prior = await _snapshot(database), _cursor(owner)
            overrides = {}
            if mismatch == "copied_permit":
                permit = copy(permit)
            elif mismatch == "record":
                overrides["record"] = other.record
            elif mismatch == "handoff":
                overrides["handoff"] = other.handoff
            elif mismatch == "reservation_id":
                prepared = owner.guard._prepare_reservation(request, reservation_id=uuid4())
            with _source_inserts(database) as inserts:
                if mismatch == "task":
                    task = asyncio.create_task(_reserve(owner, prepared, permit))
                    try:
                        with pytest.raises(PermissionError):
                            await task
                    finally:
                        if not task.done():
                            task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
                else:
                    with pytest.raises(PermissionError):
                        await _reserve(owner, prepared, permit, **overrides)
            assert inserts == []
            assert await _snapshot(database) == before
            assert _cursor(owner) == prior


async def test_rollback_retry_is_rejected_in_another_task(database, route_clock, catalog, budget_evidence):
    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        prepared, permit, _, _ = await _rolled_back(database, owner, _request(owner))
        before, prior = await _snapshot(database), _cursor(owner)

        async def foreign_retry():
            owner.handoff.status_retry(owner.record, permit)
            await _reserve(owner, prepared, permit)

        with _source_inserts(database) as inserts:
            task = asyncio.create_task(foreign_retry())
            try:
                with pytest.raises(PermissionError):
                    await task
            finally:
                if not task.done():
                    task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        assert inserts == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


async def test_generic_search_reserve_cannot_bypass_owned_status(database, route_clock, catalog, budget_evidence):
    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        before, prior = await _snapshot(database), _cursor(owner)
        with _source_inserts(database) as inserts:
            with pytest.raises(PermissionError):
                await owner.guard.reserve(_request(owner))
        assert inserts == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


async def test_generic_non_search_reserve_preserves_authentic_finance_without_status_mutation(
    database, route_clock, catalog, budget_evidence,
):
    with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        before, prior = dict(await _snapshot(database)), _cursor(owner)
        request = _request(owner, category="llm")
        result = await owner.guard.reserve(request)
        assert result.outcome == "allow" and result.amount_micros_sgd == 36
        assert result.pricing_commitment is not None
        evidence = owner.evidence

        def verify(tx):
            row = tx.exec_driver_sql("SELECT * FROM budget_reservations WHERE id=?",
                                     (str(result.reservation_id),)).mappings().one()
            evidence.require_pricing_snapshot(row)
            assert row["category"] == "llm" and row["state"] == "reserved"
            binding = tx.exec_driver_sql("SELECT value_json FROM runtime_settings WHERE key=?",
                                         (f"budget.turn.{result.reservation_id}",)).scalar_one()
            assert parse_contract_json(
                BudgetTurnBindingV1, binding.encode(), max_bytes=1_024, require_canonical=True
            ).turn_id == request.turn_id

        async with database.factory() as original:
            await original.run_sync(verify)
        after = dict(await _snapshot(database))
        assert len(after["budget_reservations"]) == 1
        for table in before:
            if table.startswith("search_status_"):
                assert after[table] == before[table]
        assert _cursor(owner) == prior


@pytest.mark.parametrize("calls", (0, 2, 16))
async def test_one_call_ceiling_cannot_be_changed_by_request(calls):
    with pytest.raises(ValidationError, match="web_search_reservation_must_price_exactly_one_call"):
        BudgetReservationRequest(
            household_id=uuid4(), turn_id=uuid4(), request_id=uuid4(), attempt_id=uuid4(),
            provider="openai", model="gpt-5.6-sol", category="web_search", month_key="2026-09",
            usage_ceiling=WebSearchUsageUnits(category="web_search", input_tokens=1,
                                             output_tokens=1, web_search_calls=calls),
        )


@pytest.mark.parametrize("denied", (False, True))
async def test_same_phase_refresh_preserves_real_bound_reservation_and_advances_once(
    database, route_clock, catalog, budget_evidence, denied,
):
    with _owner(database, route_clock, catalog, budget_evidence, hard=1 if denied else 150_000_000) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        result = await _reserve(owner, prepared, permit)
        before = await _assert_bound(database, owner, request, result)
        refresh = owner.handoff.status_mutation(
            owner.record, event="active_phase_refresh", sources=_SourceIds(reservation_id=reservation_id)
        )
        repository, phase = owner.repository, "deciding" if denied else "reserved"

        def write(tx):
            repository.transition_in_uow(
                tx, key=refresh._key, expected_revision=refresh._expected_revision,
                ownership=refresh, event="active_phase_refresh", phase=phase, validation_entered=False,
            )

        route_clock.advance(1)
        await _commit_status(database, owner, refresh, write)
        assert await _assert_bound(database, owner, request, result, revision=3) == before


@pytest.mark.parametrize("damage", ("none", "missing_source", "changed_binding"))
async def test_known_committed_exact_verifier_is_read_only_and_never_repairs_source(
    database, route_clock, catalog, budget_evidence, damage,
):
    with _owner(database, route_clock, catalog, budget_evidence, soft=1) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        result = await _reserve(owner, prepared, permit)
        row = await _assert_bound(database, owner, request, result)
        assert owner.handoff.status_acknowledge(owner.record, permit) == "committed"
        repository, recorded_at = owner.repository, parse_utc_storage(row["created_at"])
        if damage != "none":
            def corrupt(tx):
                if damage == "missing_source":
                    _execute(tx, "DELETE FROM budget_reservations WHERE id=?", (str(reservation_id),))
                else:
                    changed = BudgetTurnBindingV1(household_id=request.household_id, turn_id=uuid4(),
                                                  request_id=request.request_id, attempt_id=request.attempt_id)
                    _execute(tx, "UPDATE runtime_settings SET value_json=? WHERE key=?",
                             (canonical_bytes(changed).decode(), f"budget.turn.{reservation_id}"))

            async with database.factory() as original:
                await original.run_sync(corrupt)
                await original.commit()
        before, prior = await _snapshot(database), _cursor(owner)

        def verify(tx):
            repository.verify_bound_reservation_in_uow(
                tx, key=permit._key, resulting_revision=permit._expected_revision + 1,
                reservation_id=reservation_id, recorded_at=recorded_at,
            )

        with _source_inserts(database) as inserts:
            async with database.factory() as original:
                # No rebind, claim or first-write callback in the read-only UoW.
                if damage == "none":
                    await original.run_sync(verify)
                else:
                    with pytest.raises(PermissionError):
                        await original.run_sync(verify)
            owner.handoff.check(owner.record)
        assert inserts == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


@pytest.mark.parametrize("denied", (False, True))
async def test_fresh_service_invocation_cannot_rebind_an_existing_reservation(
    database, route_clock, catalog, budget_evidence, denied,
):
    with _owner(database, route_clock, catalog, budget_evidence, hard=1 if denied else 150_000_000) as owner:
        await _ready(database, owner)
        request = _request(owner)
        result = await owner.service.reserve_one_call(
            context=request, input_token_ceiling=1, output_token_ceiling=1,
            handoff=owner.handoff, record=owner.record,
        )
        await _assert_bound(database, owner, request, result)
        before, prior = await _snapshot(database), _cursor(owner)
        with _source_inserts(database) as inserts:
            with pytest.raises(PermissionError):
                await owner.service.reserve_one_call(
                    context=request, input_token_ceiling=1, output_token_ceiling=1,
                    handoff=owner.handoff, record=owner.record,
                )
        assert inserts == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior
