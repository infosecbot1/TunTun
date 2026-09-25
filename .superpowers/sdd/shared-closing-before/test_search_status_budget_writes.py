"""Genuine owned budget source writes and sealed-input retry regressions.

Exercises mandatory owner wiring, pure preparation codec, original transactions,
reservation binding and exact read-only reconstruction. Staged prerequisite
failures and subsequent behavioral evidence are recorded in the writer report.
Never construct positive accounting/status rows, candidates or simulated owners.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager, suppress
from copy import copy
from dataclasses import dataclass, field, replace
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
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.budget.guard import BudgetGuard, BudgetTurnBindingV1
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.budget.pricing import Pricing
from tuntun_core.services.providers.review import (
    SqlcipherCurrentProviderReviews,
)
from tuntun_core.services.search.operation_handoff import (
    _OperationHandoff,
    _SearchOperationClosed,
)
from tuntun_core.services.search.receipts import verify_search_accounting_in_uow
from tuntun_core.services.search.status_writes import _SourceIds, _WorkerFacet
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

from tests.fixtures.search_status_owned import (
    _commit_status,
    _cursor,
    _Owner,
    _owner,
    _review,
    _RuntimeIdentities,
    _setting,
    start_deciding,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
_NOW = datetime(2026, 9, 23, 1, 2, 3, 4, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class _Database:
    engine: Engine
    factory: AsyncUnitOfWorkFactory
    path: Path
    process_lease: CoreProcessLease
    process_epoch: UUID
    additional_factories: list[AsyncUnitOfWorkFactory] = field(default_factory=list)
    additional_cleanup_tasks: list[asyncio.Task[None]] = field(default_factory=list)
    additional_cleanup_errors: list[BaseException] = field(default_factory=list)


_DATABASE_CUSTODY: list[dict[str, Any]] = []


@asynccontextmanager
async def _database_at(tmp_path: Path) -> AsyncIterator[_Database]:
    private = Path(os.path.realpath(tmp_path)) / "owned-budget"
    private.mkdir(mode=0o700)
    path = private / "status-budget.db"
    key = bytes(range(32))
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = key
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(path, key)
    custody: dict[str, Any] = {
        "engine": engine,
        "factory": None,
        "lease": None,
        "additional_factories": [],
        "shutdowns": [],
        "additional_cleanup_tasks": [],
        "additional_cleanup_errors": [],
    }
    _DATABASE_CUSTODY.append(custody)
    try:
        factory = AsyncUnitOfWorkFactory(engine)
        custody["factory"] = factory
        lease = CoreProcessLease.acquire(private / "core-process.lock")
        custody["lease"] = lease
        yield _Database(
            engine,
            factory,
            path,
            lease,
            uuid4(),
            custody["additional_factories"],
            custody["additional_cleanup_tasks"],
            custody["additional_cleanup_errors"],
        )
    finally:
        primary = sys.exception()
        try:
            if custody["additional_cleanup_errors"]:
                raise custody["additional_cleanup_errors"][0]
            for cleanup_task in custody["additional_cleanup_tasks"]:
                if not cleanup_task.done():
                    raise RuntimeError("search_database_owner_cleanup_pending")
                cleanup_task.result()
            factories = list(reversed(custody["additional_factories"]))
            if custody["factory"] is not None:
                factories.append(custody["factory"])
            for owned_factory in factories:
                coroutine = owned_factory.aclose()
                try:
                    shutdown = asyncio.create_task(coroutine)
                except BaseException:
                    coroutine.close()
                    raise
                custody["shutdowns"].append(shutdown)
                done, _ = await asyncio.wait({shutdown}, timeout=10)
                if shutdown not in done:
                    raise RuntimeError("search_database_shutdown_pending")
                shutdown.result()
                assert not owned_factory.terminal_cleanup_quarantined
                assert owned_factory._active_owner is None
                assert not owned_factory._transaction_lock.locked()
            engine.dispose()
            # Scratch deletion is still under the original held process lease;
            # no supported competing acquisition can intervene before unlink.
            if custody["lease"] is not None:
                custody["lease"].require_held()
                for candidate in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
                    candidate.unlink(missing_ok=True)
                custody["lease"].release_after_shutdown()
        except BaseException as cleanup:
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(
                    primary, f"search database cleanup: {type(cleanup).__name__}"
                )
        else:
            _DATABASE_CUSTODY.remove(custody)


@pytest_asyncio.fixture
async def database(tmp_path: Path) -> AsyncIterator[_Database]:
    async with _database_at(tmp_path) as value:
        yield value


@pytest_asyncio.fixture
async def alternate_database(tmp_path: Path) -> AsyncIterator[_Database]:
    alternate = tmp_path / "alternate"
    alternate.mkdir(mode=0o700)
    async with _database_at(alternate) as value:
        yield value


@pytest.fixture
def route_clock() -> FakeClock:
    return FakeClock(_NOW)


async def _ready(database: _Database, owner: _Owner) -> None:
    await _setting(
        database, "provider.review.openai", _review(owner.clock.now()), owner.clock.now()
    )
    await start_deciding(database, owner)


def _request(owner: _Owner, *, category: str = "web_search", **changes: Any):
    usage = (
        WebSearchUsageUnits(
            category="web_search", input_tokens=1, output_tokens=1, web_search_calls=1
        )
        if category == "web_search"
        else LlmUsageUnits(category="llm", input_tokens=1, output_tokens=1)
    )
    values = {
        "household_id": owner.record.admission.household_id,
        "turn_id": owner.record.admission.turn_id,
        "request_id": uuid4(),
        "attempt_id": uuid4(),
        "provider": "openai",
        "model": "gpt-5.6-sol",
        "category": category,
        "usage_ceiling": usage,
        "month_key": singapore_month_key(owner.clock.now()),
    }
    values.update(changes)
    return BudgetReservationRequest(**values)


def _prepare(owner: _Owner, request):
    reservation_id = uuid4()
    prepared = owner.guard._prepare_reservation(request, reservation_id=reservation_id)
    permit = _seal(owner, prepared, reservation_id)
    return prepared, permit, reservation_id


def _seal(owner: _Owner, prepared, reservation_id):
    payload = owner.guard._prepared_reservation_input(prepared)
    assert type(payload) is bytes and 0 < len(payload) <= 1_048_576
    permit = owner.handoff.status_reservation(
        owner.record,
        reservation_id=reservation_id,
        prepared_input=payload,
    )
    assert permit._reservation_input == payload
    return permit


def _forbidden_new_preparation(*args, **kwargs):
    raise AssertionError(
        "continuation must decode retained input without preparing, pricing or signing"
    )


@contextmanager
def _no_new_preparation(monkeypatch, guard):
    # Negative tripwires only. Authentic decoding, finance verification, owner,
    # original UoW, claim, write and acknowledgment implementations stay real.
    decode = guard._prepared_reservation_from_input

    def decode_without_clock(*args, **kwargs):
        with monkeypatch.context() as pure:
            pure.setattr(FakeClock, "now", _forbidden_new_preparation)
            return decode(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(BudgetGuard, "_prepare_reservation", _forbidden_new_preparation)
        patch.setattr(Pricing, "quote", _forbidden_new_preparation)
        patch.setattr(BudgetEvidenceService, "issue_pricing_snapshot", _forbidden_new_preparation)
        patch.setattr("tuntun_core.services.budget.guard.uuid4", _forbidden_new_preparation)
        patch.setattr(
            "tuntun_core.services.search.consent_budget.uuid4", _forbidden_new_preparation
        )
        patch.setattr(guard, "_prepared_reservation_from_input", decode_without_clock)
        yield patch


async def _reserve(owner: _Owner, prepared, permit, **overrides):
    args = dict(
        handoff=owner.handoff,
        record=owner.record,
        ownership=permit,
        status=owner.status,
        status_repository=owner.repository,
    )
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
        assert (selected.revision, selected.phase, selected.validation_entered) == (
            revision,
            phase,
            False,
        )
        assert (selected.turn_id, selected.reservation_id) == (turn, reservation_id)
        assert (
            selected.route_authorization_id,
            selected.provider_call_id,
            selected.cost_ledger_id,
            selected.search_receipt_id,
            selected.decision_audit_receipt_id,
        ) == (None,) * 5
        current = tx.exec_driver_sql(
            "SELECT context_session_id,cleanup_complete FROM search_status_current "
            "WHERE household_id=?",
            (household.bytes,),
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
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (f"budget.turn.{reservation_id}",),
        ).scalar_one()
        parsed = parse_contract_json(
            BudgetTurnBindingV1, binding.encode(), max_bytes=1_024, require_canonical=True
        )
        assert parsed == BudgetTurnBindingV1(
            household_id=household,
            turn_id=turn,
            request_id=request.request_id,
            attempt_id=request.attempt_id,
        )
        assert binding == canonical_bytes(parsed).decode()
        if result.outcome in {"deny_unknown_price", "deny_cloud_egress_frozen"}:
            assert result.pricing_commitment is None
            assert all(
                row[name] is None
                for name in (
                    "price_snapshot_json",
                    "primary_accounting_basis",
                    "missing_evidence_policy",
                    "pricing_version",
                    "price_source_sha256",
                    "fx_version",
                    "fx_source_sha256",
                    "pricing_commitment_key_id",
                    "pricing_commitment_hmac_b64",
                )
            )
        elif result.outcome == "deny_hard_limit":
            evidence.require_denied_hard_limit_pricing_snapshot(row)
            assert result.pricing_commitment is not None
        else:
            evidence.require_pricing_snapshot(row)
            assert result.pricing_commitment is not None
        proof = verify_search_accounting_in_uow(
            tx,
            reservation_id=reservation_id,
            household_id=household,
            turn_id=turn,
            route=None,
            budget_evidence=evidence,
            now=now,
        )
        assert proof.reservation_id == reservation_id
        assert proof.reservation_outcome == result.outcome
        assert proof.reservation_state == row["state"]
        assert proof.reserved_micros_sgd == result.amount_micros_sgd
        assert proof.provider_call_id is None and proof.cost_ledger_id is None
        assert proof.charged_micros_sgd is None
        assert tx.exec_driver_sql("SELECT count(*) FROM provider_calls").scalar_one() == 0
        assert tx.exec_driver_sql("SELECT count(*) FROM cost_ledger").scalar_one() == 0
        assert (
            tx.exec_driver_sql("SELECT count(*) FROM search_status_route_index").scalar_one() == 0
        )
        assert (
            tx.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings "
                "WHERE key LIKE 'search.route.authorization.%' "
                "OR key LIKE 'search.receipt.%'"
            ).scalar_one()
            == 0
        )
        return dict(row)

    session_id = owner.record.admission.context_session_id
    before = await _snapshot(database)
    async with database.factory() as original:
        row = await original.run_sync(read)
    assert await _snapshot(database) == before
    assert _cursor(owner) == (
        key,
        revision,
        phase,
        False,
        False,
        _SourceIds(reservation_id=reservation_id),
    )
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
        assert (
            connection.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings WHERE key=?", (f"budget.turn.{row['id']}",)
            ).scalar_one()
            == 1
        )
        assert (
            connection.exec_driver_sql("SELECT revision FROM search_status_current").scalar_one()
            == 1
        )
        if row["outcome"] == "allow_soft_warning":
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM runtime_settings WHERE key=?",
                    (f"budget.soft_warning.{row['month_key']}",),
                ).scalar_one()
                == 1
            )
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
    create = (
        f"CREATE TRIGGER {name} BEFORE INSERT ON {table} WHEN {predicate} "
        "BEGIN SELECT RAISE(IGNORE); END"
    )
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


@pytest.mark.parametrize(
    "outcome",
    (
        "allow",
        "allow_soft_warning",
        "deny_hard_limit",
        "deny_unknown_price",
        "deny_cloud_egress_frozen",
    ),
)
async def test_public_service_binds_every_real_financial_outcome(
    database,
    route_clock,
    catalog,
    budget_evidence,
    outcome,
):
    if outcome == "deny_unknown_price":
        catalog = PriceCatalog(prices=(), fx=catalog.fx)
    async with _owner(
        database,
        route_clock,
        catalog,
        budget_evidence,
        hard=1 if outcome == "deny_hard_limit" else 150_000_000,
        soft=1 if outcome == "allow_soft_warning" else 100_000_000,
    ) as owner:
        await _ready(database, owner)
        if outcome == "deny_cloud_egress_frozen":
            await _setting(
                database, "budget.cloud_egress_freeze.2026-09", {"frozen": True}, route_clock.now()
            )
        request = _request(owner)
        result = await owner.service.reserve_one_call(
            context=request,
            input_token_ceiling=1,
            output_token_ceiling=1,
            handoff=owner.handoff,
            record=owner.record,
        )
        assert result.outcome == outcome
        assert result.amount_micros_sgd == (15_036 if outcome.startswith("allow") else 0)
        assert len(owner.originals) == 1
        assert owner.originals[0].transaction_outcome.state == "committed"
        assert owner.originals[0].transaction_outcome.exit_complete
        await _assert_bound(database, owner, request, result)
        rows = dict(await _snapshot(database))
        assert len(rows["budget_reservations"]) == 1
        warnings = [
            row for row in rows["runtime_settings"] if row[0] == "budget.soft_warning.2026-09"
        ]
        assert len(warnings) == int(outcome == "allow_soft_warning")


async def test_status_cas_failure_rolls_back_already_written_source_binding_and_warning(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _owner(database, route_clock, catalog, budget_evidence, soft=1) as owner:
        await _ready(database, owner)
        before, prior = await _snapshot(database), _cursor(owner)
        request = _request(owner)
        with _fail_after_source(database) as observed, pytest.raises(_InjectedCASFailure):
            await owner.service.reserve_one_call(
                context=request,
                input_token_ceiling=1,
                output_token_ceiling=1,
                handoff=owner.handoff,
                record=owner.record,
            )
        assert len(observed) == 1
        assert observed[0]["outcome"] == "allow_soft_warning"
        assert owner.originals[-1].transaction_outcome.state == "rolled_back"
        assert owner.originals[-1].transaction_outcome.exit_complete
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


async def test_financial_cursor_advances_only_after_actual_original_commit_exit_and_ack(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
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
                context=request,
                input_token_ceiling=1,
                output_token_ceiling=1,
                handoff=owner.handoff,
                record=owner.record,
            )
        assert boundaries == ["committed_before_exit", "exited_before_ack"]
        await _assert_bound(database, owner, request, result)


@pytest.mark.parametrize("target", ("reservation", "turn_binding", "soft_warning"))
async def test_real_source_rowcount_failure_rolls_back_whole_transaction(
    database,
    route_clock,
    catalog,
    budget_evidence,
    target,
):
    async with _owner(database, route_clock, catalog, budget_evidence, soft=1) as owner:
        await _ready(database, owner)
        before, prior = await _snapshot(database), _cursor(owner)
        prepared, permit, _ = _prepare(owner, _request(owner))
        async with _ignored_source_insert(database, target):
            with (
                _source_inserts(database) as inserts,
                pytest.raises(PermissionError, match=f"budget_{target}_insert_failed"),
            ):
                await _reserve(owner, prepared, permit)
            assert len(inserts) == 1
        assert owner.handoff.status_acknowledge(owner.record, permit) == "rolled_back"
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


async def _rolled_back(database, owner, request):
    prepared, permit, reservation_id = _prepare(owner, request)
    before, prior = await _snapshot(database), _cursor(owner)
    with _fail_after_source(database) as observed, pytest.raises(_InjectedCASFailure):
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
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _owner(database, route_clock, catalog, budget_evidence, soft=1) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id, original_row = await _rolled_back(
            database, owner, request
        )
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


@pytest.mark.parametrize(
    "alteration", ("request_id", "attempt_id", "reservation_id", "copied_permit")
)
async def test_rollback_retry_rejects_changed_input_or_token_before_source_insert(
    database,
    route_clock,
    catalog,
    budget_evidence,
    alteration,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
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
        with _source_inserts(database) as inserts, pytest.raises(PermissionError):
            await _reserve(owner, prepared, permit)
        assert inserts == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


@pytest.mark.parametrize(
    "constraint",
    (
        "expired_reservation",
        "changed_month",
        "missing_review",
        "expired_review",
        "wrong_review_purpose",
        "cloud_freeze",
        "current_commitments",
        "future_clock",
    ),
)
async def test_same_prepared_retry_rechecks_current_authorization_and_budget(
    database,
    route_clock,
    catalog,
    budget_evidence,
    constraint,
):
    if constraint == "changed_month":
        route_clock.advance(datetime(2026, 9, 30, 15, 59, 59, tzinfo=UTC) - route_clock.now())
        expires = datetime(2026, 11, 1, tzinfo=UTC)
        catalog = replace(
            catalog,
            prices=tuple(replace(row, expires_at=expires) for row in catalog.prices),
            fx=replace(catalog.fx, expires_at=expires),
        )
    async with _owner(database, route_clock, catalog, budget_evidence, hard=20_000) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id, original_row = await _rolled_back(
            database, owner, request
        )
        if constraint == "expired_reservation":
            route_clock.advance(901)
        elif constraint == "future_clock":
            owner.guard._clock = FakeClock(route_clock.now() - timedelta(seconds=1))
        elif constraint == "changed_month":
            route_clock.advance(2)  # Still inside the original 900-second expiry.
        elif constraint == "missing_review":
            async with database.factory() as original:
                await original.run_sync(
                    lambda tx: _execute(
                        tx, "DELETE FROM runtime_settings WHERE key='provider.review.openai'"
                    )
                )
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
            await _setting(
                database,
                f"budget.cloud_egress_freeze.{request.month_key}",
                {"frozen": True},
                route_clock.now(),
            )
        else:
            # Genuine ordinary reservation changes live commitments, not fake ledger SQL.
            other = _request(
                owner,
                category="llm",
                usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1_000, output_tokens=0),
            )
            ordinary = await owner.guard.reserve(other)
            assert ordinary.outcome == "allow" and ordinary.amount_micros_sgd == 6_000
        before, prior = await _snapshot(database), _cursor(owner)
        if constraint in {"cloud_freeze", "current_commitments"}:
            result = await owner.service._resume_reservation(
                handoff=owner.handoff, record=owner.record
            )
            assert result.reservation_id == reservation_id
            assert result.outcome == (
                "deny_cloud_egress_frozen" if constraint == "cloud_freeze" else "deny_hard_limit"
            )
            row = await _assert_bound(database, owner, request, result)
            assert row["created_at"] == original_row["created_at"]
            assert row["expires_at"] == original_row["expires_at"]
        else:
            with _source_inserts(database) as inserts, pytest.raises(PermissionError):
                await owner.service._resume_reservation(handoff=owner.handoff, record=owner.record)
            assert inserts == []
            assert await _snapshot(database) == before
            assert _cursor(owner) == prior


@pytest.mark.parametrize(
    "mismatch", ("copied_permit", "record", "handoff", "task", "reservation_id")
)
async def test_malformed_actual_ownership_rejects_before_any_source_insert(
    database,
    route_clock,
    catalog,
    budget_evidence,
    mismatch,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        async with _owner(database, route_clock, catalog, budget_evidence) as other:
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


async def test_rollback_retry_is_rejected_in_another_task(
    database, route_clock, catalog, budget_evidence
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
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


@pytest.mark.parametrize(
    "alteration",
    (
        "created_at",
        "expires_at",
        "signed_rate",
        "signed_provenance",
        "usage_ceiling",
    ),
)
async def test_sealed_retry_rejects_independently_valid_changed_preparation(
    database,
    alternate_database,
    route_clock,
    catalog,
    budget_evidence,
    alteration,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        baseline, permit, reservation_id, original = await _rolled_back(database, owner, request)
        changed_request, changed_catalog = request, catalog
        prepared_clock = FakeClock(route_clock.now())
        expiry_seconds = 900
        if alteration == "created_at":
            prepared_clock.advance(1)
            expiry_seconds = 899  # Isolate creation; absolute expiry stays identical.
            route_clock.advance(1)  # Both preparations are valid at the trusted live time.
        elif alteration == "expires_at":
            expiry_seconds = 899
        elif alteration in {"signed_rate", "signed_provenance"}:
            changes = (
                {"web_search_micro_usd_per_call": 11_000}
                if alteration == "signed_rate"
                else {"pricing_version": "alternate-reviewed-price", "source_sha256": "f" * 64}
            )
            changed_catalog = replace(
                catalog,
                prices=tuple(
                    replace(row, **changes) if row.category == "web_search" else row
                    for row in catalog.prices
                ),
            )
        else:
            changed_request = request.model_copy(
                update={
                    "usage_ceiling": WebSearchUsageUnits(
                        category="web_search",
                        input_tokens=2,
                        output_tokens=1,
                        web_search_calls=1,
                    )
                }
            )
        preparer = BudgetGuard(
            database.factory,
            prepared_clock,
            changed_catalog,
            SqlcipherCurrentProviderReviews(_RuntimeIdentities()),
            budget_evidence,
            hard_limit=150_000_000,
            reservation_expiry_seconds=expiry_seconds,
        )
        changed = preparer._prepare_reservation(changed_request, reservation_id=reservation_id)
        baseline_input = owner.guard._prepared_reservation_input(baseline)
        assert owner.guard._prepared_reservation_input(changed) != baseline_input
        before, prior = await _snapshot(database), _cursor(owner)
        # Independent isolated database, same real admission identities, actual
        # fresh tracker/body/bridge and mandatory wrapper: prove this exact
        # alternate input is financially valid without superseding the baseline.
        async with _owner(
            alternate_database,
            route_clock,
            changed_catalog,
            budget_evidence,
            admission=owner.record.admission,
        ) as alternate_owner:
            await _ready(alternate_database, alternate_owner)
            alternate_permit = _seal(alternate_owner, changed, reservation_id)
            alternate_result = await _reserve(alternate_owner, changed, alternate_permit)
            alternate = await _assert_bound(
                alternate_database,
                alternate_owner,
                changed_request,
                alternate_result,
            )
        budget_evidence.require_pricing_snapshot(original)
        budget_evidence.require_pricing_snapshot(alternate)
        assert await _snapshot(database) == before and _cursor(owner) == prior
        for field in ("id", "request_id", "attempt_id"):
            assert original[field] == alternate[field]
        if alteration in {"created_at", "expires_at"}:
            unchanged_time = "expires_at" if alteration == "created_at" else "created_at"
            assert original[alteration] != alternate[alteration]
            assert original[unchanged_time] == alternate[unchanged_time]
            assert original["price_snapshot_json"] == alternate["price_snapshot_json"]
            assert (
                original["pricing_commitment_hmac_b64"] == alternate["pricing_commitment_hmac_b64"]
            )
        else:
            assert original["created_at"] == alternate["created_at"]
            assert original["expires_at"] == alternate["expires_at"]
            assert original["price_snapshot_json"] != alternate["price_snapshot_json"]
            assert (
                original["pricing_commitment_hmac_b64"] != alternate["pricing_commitment_hmac_b64"]
            )
            if alteration == "signed_provenance":
                assert original["reserved_micros_sgd"] == alternate["reserved_micros_sgd"]
        owner.handoff.status_retry(owner.record, permit)
        original_count = len(owner.originals)
        with _source_inserts(database) as inserts, pytest.raises(PermissionError):
            await _reserve(owner, changed, permit)
        assert inserts == []
        assert len(owner.originals) == original_count  # Reject before opening a source-write UoW.
        assert permit._reservation_input == baseline_input
        assert await _snapshot(database) == before and _cursor(owner) == prior
        if alteration in {"signed_rate", "signed_provenance", "usage_ceiling"}:
            await _reserve(owner, baseline, permit)
            names = (
                "usage_ceiling_json",
                "reserved_micros_sgd",
                "price_snapshot_json",
                "primary_accounting_basis",
                "missing_evidence_policy",
                "pricing_version",
                "price_source_sha256",
                "fx_version",
                "fx_source_sha256",
                "pricing_commitment_key_id",
                "pricing_commitment_hmac_b64",
            )

            def substitute(tx):
                tx.exec_driver_sql(
                    "UPDATE budget_reservations SET "
                    + ",".join(name + "=?" for name in names)
                    + " WHERE id=?",
                    tuple(alternate[name] for name in names) + (str(reservation_id),),
                )
                row = (
                    tx.exec_driver_sql(
                        "SELECT * FROM budget_reservations WHERE id=?", (str(reservation_id),)
                    )
                    .mappings()
                    .one()
                )
                budget_evidence.require_pricing_snapshot(row)

            async with database.factory() as original:
                await original.run_sync(substitute)
                await original.commit()
            tampered = await _snapshot(database)
            with pytest.raises(PermissionError):
                await owner.service._resume_reservation(handoff=owner.handoff, record=owner.record)
            assert await _snapshot(database) == tampered


@pytest.mark.parametrize(
    "damage",
    (
        "version",
        "extra",
        "missing",
        "noncanonical",
        "duplicate",
        "nil_uuid",
        "request_type",
        "quote_bool",
        "quote_amount_bool",
        "tier_rate_bool",
        "quote_unknown_field",
        "no_quote_with_snapshot",
        "expiry",
        "nonbytes",
        "oversize",
    ),
)
async def test_prepared_codec_rejects_noncanonical_or_malformed_complete_input(
    database,
    route_clock,
    catalog,
    budget_evidence,
    damage,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        prepared = owner.guard._prepare_reservation(_request(owner), reservation_id=uuid4())
        encoded = owner.guard._prepared_reservation_input(prepared)
        value = json.loads(encoded)
        if damage == "version":
            value["version"] = "next"
        elif damage == "extra":
            value["authority"] = True
        elif damage == "missing":
            del value["created_at"]
        elif damage == "nil_uuid":
            value["reservation_id"] = str(UUID(int=0))
        elif damage == "request_type":
            value["request"] = {}
        elif damage == "quote_bool":
            value["quote_succeeded"] = 1
        elif damage in {"quote_amount_bool", "tier_rate_bool", "quote_unknown_field"}:
            snapshot = json.loads(value["pricing_snapshot"])
            if damage == "quote_amount_bool":
                snapshot["quote"]["amount_micros_sgd"] = True
            elif damage == "tier_rate_bool":
                snapshot["quote"]["tier_schedule"][0]["tier_min_input_tokens"] = False
            else:
                snapshot["quote"]["new_field"] = 1
            value["pricing_snapshot"] = canonical_mapping_bytes(snapshot).decode()
        elif damage == "no_quote_with_snapshot":
            value["quote_succeeded"] = False
        elif damage == "expiry":
            value["expires_at"] = value["created_at"]
        encoded = canonical_mapping_bytes(value)
        if damage == "noncanonical":
            encoded += b" "
        elif damage == "duplicate":
            encoded = encoded[:-1] + b',"version":"tuntun.budget-prepared.v1"}'
        elif damage == "nonbytes":
            encoded = bytearray(encoded)
        elif damage == "oversize":
            encoded = b"x" * 1_048_577
        with pytest.raises(PermissionError):
            owner.guard._prepared_reservation_from_input(encoded)


async def test_prepared_codec_round_trips_genuine_signed_schedule_above_32_tiers(
    database, route_clock, catalog, budget_evidence
):
    base = next(row for row in catalog.prices if row.provider == "openai" and row.category == "llm")
    tiered = replace(
        catalog,
        prices=tuple(
            replace(
                base,
                tier_basis="llm_input_tokens",
                tier_min_input_tokens=index * 100,
                tier_max_input_tokens=index * 100 + 99,
            )
            for index in range(33)
        ),
    )
    async with _owner(database, route_clock, tiered, budget_evidence) as owner:
        request = _request(owner).model_copy(
            update={
                "category": "llm",
                "usage_ceiling": LlmUsageUnits(category="llm", input_tokens=3201, output_tokens=1),
            }
        )
        prepared = owner.guard._prepare_reservation(request, reservation_id=uuid4())
        assert prepared.pricing_json is not None and prepared.commitment_json is not None
        encoded = owner.guard._prepared_reservation_input(prepared)
        decoded = owner.guard._prepared_reservation_from_input(encoded)
        assert decoded == prepared
        assert owner.guard._prepared_reservation_input(decoded) == encoded
        # Actual evidence verifier authenticates the complete signed snapshot;
        # real Pricing selected the last of 33 contiguous legal tiers.
        recovered_request, quote, signed = owner.guard._prepared_finance(decoded)
        assert recovered_request == request and quote is not None and signed is not None
        assert len(quote.tier_schedule) == 33
        assert quote.selected_tier_min_input_tokens == 3200
        assert signed.canonical_json.encode() == prepared.pricing_json


async def test_resume_rollback_decodes_sealed_input_and_reuses_authentic_attempt(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    async with _owner(database, route_clock, catalog, budget_evidence, soft=1) as owner:
        await _ready(database, owner)
        request = _request(owner)
        _, permit, reservation_id, original_row = await _rolled_back(database, owner, request)
        retained, outcome = owner.handoff._status_reservation_attempt(owner.record)
        assert retained is permit and outcome == "rolled_back"
        route_clock.advance(1)
        with _no_new_preparation(monkeypatch, owner.guard):
            # Pure round-trip cannot even read a clock. Live transaction checks
            # below still use the genuine clock and must not be disabled.
            with monkeypatch.context() as pure:
                pure.setattr(FakeClock, "now", _forbidden_new_preparation)
                decoded = owner.guard._prepared_reservation_from_input(permit._reservation_input)
                assert owner.guard._prepared_reservation_input(decoded) == permit._reservation_input
            result = await owner.service._resume_reservation(
                handoff=owner.handoff, record=owner.record
            )
        assert result.reservation_id == reservation_id
        assert len(owner.originals) == 2 and owner.originals[0] is not owner.originals[1]
        assert owner.originals[1].transaction_outcome.state == "committed"
        assert owner.originals[1].transaction_outcome.exit_complete
        retained, outcome = owner.handoff._status_reservation_attempt(owner.record)
        assert retained is permit and outcome == "committed"
        assert await _assert_bound(database, owner, request, result) == original_row


@pytest.mark.parametrize(
    "outcome",
    (
        "allow",
        "allow_soft_warning",
        "deny_hard_limit",
        "deny_unknown_price",
        "deny_cloud_egress_frozen",
    ),
)
async def test_resume_committed_rebuilds_exact_result_without_writes_or_claims(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    outcome,
):
    if outcome == "deny_unknown_price":
        catalog = PriceCatalog(prices=(), fx=catalog.fx)
    async with _owner(
        database,
        route_clock,
        catalog,
        budget_evidence,
        hard=1 if outcome == "deny_hard_limit" else 150_000_000,
        soft=1 if outcome == "allow_soft_warning" else 100_000_000,
    ) as owner:
        await _ready(database, owner)
        if outcome == "deny_cloud_egress_frozen":
            await _setting(
                database, "budget.cloud_egress_freeze.2026-09", {"frozen": True}, route_clock.now()
            )
        request = _request(owner)
        prepared, permit, _ = _prepare(owner, request)
        result = await _reserve(owner, prepared, permit)
        assert result.outcome == outcome
        source = await _assert_bound(database, owner, request, result)
        retained, outcome = owner.handoff._status_reservation_attempt(owner.record)
        assert retained is permit and outcome == "committed"
        # Current authorization changes cannot reclassify a known committed source.
        await _setting(
            database,
            "provider.review.openai",
            _review(_NOW - timedelta(days=100)),
            route_clock.now(),
        )
        await _setting(
            database, "budget.cloud_egress_freeze.2026-09", {"frozen": True}, route_clock.now()
        )
        before, prior = await _snapshot(database), _cursor(owner)
        original_count = len(owner.originals)
        lookup = _OperationHandoff._status_reservation_attempt
        lookups = []

        def observe_lookup(handoff, record):
            value = lookup(handoff, record)
            if handoff is owner.handoff:
                assert value[0] is permit and value[1] == "committed"
                lookups.append(
                    (len(owner.originals), owner.originals[-1].transaction_outcome.exit_complete)
                )
            return value

        with _no_new_preparation(monkeypatch, owner.guard) as patch:
            patch.setattr(_OperationHandoff, "_status_reservation_attempt", observe_lookup)
            patch.setattr(_OperationHandoff, "status_bind_transaction", _forbidden_new_preparation)
            patch.setattr(_OperationHandoff, "status_retry", _forbidden_new_preparation)
            patch.setattr(_OperationHandoff, "status_acknowledge", _forbidden_new_preparation)
            patch.setattr(_WorkerFacet, "claim", _forbidden_new_preparation)
            patch.setattr(AsyncUnitOfWork, "commit", _forbidden_new_preparation)
            patch.setattr(BudgetGuard, "_reserve_search", _forbidden_new_preparation)
            patch.setattr(BudgetGuard, "_reserve_prepared_in_uow", _forbidden_new_preparation)
            patch.setattr(
                SqlSearchStatusRepository, "bind_reservation_in_uow", _forbidden_new_preparation
            )
            with _source_inserts(database) as inserts:
                recovered = await owner.service._resume_reservation(
                    handoff=owner.handoff,
                    record=owner.record,
                )
        assert recovered == result
        assert inserts == []
        assert len(owner.originals) == original_count + 1
        assert owner.originals[-1].transaction_outcome.exit_complete
        assert lookups[0] == (original_count, True)
        assert lookups[-1] == (original_count + 1, True)
        assert await _snapshot(database) == before and _cursor(owner) == prior
        assert await _assert_bound(database, owner, request, recovered) == source


@pytest.mark.parametrize(
    "outcome,rejection",
    (
        ("rolled_back", "foreign_task"),
        ("committed", "foreign_task"),
        ("rolled_back", "copied_record"),
        ("committed", "copied_record"),
        ("committed", "superseded"),
        ("rolled_back", "closing"),
        ("committed", "closing"),
    ),
)
async def test_resume_requires_current_deciding_body_and_unsuperseded_ack(
    database,
    route_clock,
    catalog,
    budget_evidence,
    outcome,
    rejection,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        if outcome == "rolled_back":
            _, permit, reservation_id, _ = await _rolled_back(database, owner, request)
        else:
            prepared, permit, reservation_id = _prepare(owner, request)
            await _reserve(owner, prepared, permit)
        retained, actual_outcome = owner.handoff._status_reservation_attempt(owner.record)
        assert retained is permit and actual_outcome == outcome
        cleanup = None
        if rejection == "superseded":
            sources = (
                _SourceIds(reservation_id=reservation_id)
                if outcome == "committed"
                else _SourceIds()
            )
            refresh = owner.handoff.status_mutation(
                owner.record, event="active_phase_refresh", sources=sources
            )
            repository, phase = (
                owner.repository,
                "reserved" if outcome == "committed" else "deciding",
            )

            def write(tx):
                repository.transition_in_uow(
                    tx,
                    key=refresh._key,
                    expected_revision=refresh._expected_revision,
                    ownership=refresh,
                    event="active_phase_refresh",
                    phase=phase,
                    validation_entered=False,
                )

            await _commit_status(database, owner, refresh, write)
        elif rejection == "closing":
            cleanup = owner.handoff._request(owner.record, "error")
        try:
            before, prior = await _snapshot(database), _cursor(owner)
            original_count = len(owner.originals)
            with _source_inserts(database) as inserts:
                if rejection == "foreign_task":
                    task = asyncio.create_task(
                        owner.service._resume_reservation(
                            handoff=owner.handoff,
                            record=owner.record,
                        )
                    )
                    try:
                        with pytest.raises(PermissionError):
                            await task
                    finally:
                        if not task.done():
                            task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
                else:
                    record = copy(owner.record) if rejection == "copied_record" else owner.record
                    error = _SearchOperationClosed if rejection == "closing" else PermissionError
                    with pytest.raises(error):
                        await owner.service._resume_reservation(
                            handoff=owner.handoff, record=record
                        )
            assert inserts == []
            assert len(owner.originals) == original_count
            assert await _snapshot(database) == before and _cursor(owner) == prior
        finally:
            if cleanup is not None:
                # Drain genuine cleanup without claiming successful resources;
                # _NoResources intentionally reports failure, preserved as notes.
                await owner.handoff.failed(owner.record, RuntimeError("test close fence"))
                assert cleanup.owner is not None and cleanup.owner.done()


async def test_generic_bind_reservation_issuance_rejects_unsealed_input(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        before, prior = await _snapshot(database), _cursor(owner)
        with _source_inserts(database) as inserts, pytest.raises(PermissionError):
            owner.handoff.status_mutation(
                owner.record,
                event="bind_reservation",
                sources=_SourceIds(reservation_id=uuid4()),
            )
        assert inserts == [] and owner.originals == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize("fence", ("closing", "superseded"))
async def test_resume_rechecks_exact_committed_ack_after_read_exit(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    fence,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        result = await _reserve(owner, prepared, permit)
        source = await _assert_bound(database, owner, request, result)
        original_count, exited = len(owner.originals), AsyncUnitOfWork.__aexit__
        cleanup = None
        observed_exits = []

        async def fence_after_actual_exit(original, exc_type, exc_value, traceback):
            nonlocal cleanup
            value = await exited(original, exc_type, exc_value, traceback)
            if any(original is actual for actual in owner.originals[original_count:]):
                assert original.transaction_outcome.exit_complete
                observed_exits.append(original)
                if fence == "closing":
                    cleanup = owner.handoff._request(owner.record, "error")
                else:
                    refresh = owner.handoff.status_mutation(
                        owner.record,
                        event="active_phase_refresh",
                        sources=_SourceIds(reservation_id=reservation_id),
                    )
                    repository = owner.repository

                    def write(tx):
                        repository.transition_in_uow(
                            tx,
                            key=refresh._key,
                            expected_revision=refresh._expected_revision,
                            ownership=refresh,
                            event="active_phase_refresh",
                            phase="reserved",
                            validation_entered=False,
                        )

                    await _commit_status(database, owner, refresh, write)
            return value

        try:
            with monkeypatch.context() as patch:
                patch.setattr(AsyncUnitOfWork, "__aexit__", fence_after_actual_exit)
                with _source_inserts(database) as inserts:
                    error = _SearchOperationClosed if fence == "closing" else PermissionError
                    with pytest.raises(error):
                        await owner.service._resume_reservation(
                            handoff=owner.handoff, record=owner.record
                        )
            assert len(observed_exits) == 1 and inserts == []
            assert (
                await _assert_bound(
                    database,
                    owner,
                    request,
                    result,
                    revision=3 if fence == "superseded" else 2,
                )
                == source
            )
        finally:
            if cleanup is not None:
                await owner.handoff.failed(owner.record, RuntimeError("test read-exit close fence"))
                assert cleanup.owner is not None and cleanup.owner.done()


async def test_committed_resume_rejects_changed_expiry_despite_authentic_signed_source(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        result = await _reserve(owner, prepared, permit)
        source = await _assert_bound(database, owner, request, result)
        changed_expiry = utc_storage(parse_utc_storage(source["expires_at"]) - timedelta(seconds=1))

        def change(tx):
            _execute(
                tx,
                "UPDATE budget_reservations SET expires_at=? WHERE id=?",
                (changed_expiry, str(reservation_id)),
            )
            row = (
                tx.exec_driver_sql(
                    "SELECT * FROM budget_reservations WHERE id=?", (str(reservation_id),)
                )
                .mappings()
                .one()
            )
            # Signature validity alone cannot establish equality to sealed input.
            budget_evidence.require_pricing_snapshot(row)

        async with database.factory() as original:
            await original.run_sync(change)
            await original.commit()
        before, prior = await _snapshot(database), _cursor(owner)
        with _source_inserts(database) as inserts, pytest.raises(PermissionError):
            await owner.service._resume_reservation(handoff=owner.handoff, record=owner.record)
        assert inserts == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


async def test_generic_search_reserve_cannot_bypass_owned_status(
    database, route_clock, catalog, budget_evidence
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        before, prior = await _snapshot(database), _cursor(owner)
        with _source_inserts(database) as inserts, pytest.raises(PermissionError):
            await owner.guard.reserve(_request(owner))
        assert inserts == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


async def test_generic_non_search_reserve_preserves_authentic_finance_without_status_mutation(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _ready(database, owner)
        before, prior = dict(await _snapshot(database)), _cursor(owner)
        request = _request(owner, category="llm")
        result = await owner.guard.reserve(request)
        assert result.outcome == "allow" and result.amount_micros_sgd == 36
        assert result.pricing_commitment is not None
        evidence = owner.evidence

        def verify(tx):
            row = (
                tx.exec_driver_sql(
                    "SELECT * FROM budget_reservations WHERE id=?", (str(result.reservation_id),)
                )
                .mappings()
                .one()
            )
            evidence.require_pricing_snapshot(row)
            assert row["category"] == "llm" and row["state"] == "reserved"
            binding = tx.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (f"budget.turn.{result.reservation_id}",),
            ).scalar_one()
            assert (
                parse_contract_json(
                    BudgetTurnBindingV1, binding.encode(), max_bytes=1_024, require_canonical=True
                ).turn_id
                == request.turn_id
            )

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
            household_id=uuid4(),
            turn_id=uuid4(),
            request_id=uuid4(),
            attempt_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            month_key="2026-09",
            usage_ceiling=WebSearchUsageUnits(
                category="web_search", input_tokens=1, output_tokens=1, web_search_calls=calls
            ),
        )


@pytest.mark.parametrize("denied", (False, True))
async def test_same_phase_refresh_preserves_real_bound_reservation_and_advances_once(
    database,
    route_clock,
    catalog,
    budget_evidence,
    denied,
):
    async with _owner(
        database, route_clock, catalog, budget_evidence, hard=1 if denied else 150_000_000
    ) as owner:
        await _ready(database, owner)
        request = _request(owner)
        prepared, permit, reservation_id = _prepare(owner, request)
        result = await _reserve(owner, prepared, permit)
        before = await _assert_bound(database, owner, request, result)
        refresh = owner.handoff.status_mutation(
            owner.record,
            event="active_phase_refresh",
            sources=_SourceIds(reservation_id=reservation_id),
        )
        repository, phase = owner.repository, "deciding" if denied else "reserved"

        def write(tx):
            repository.transition_in_uow(
                tx,
                key=refresh._key,
                expected_revision=refresh._expected_revision,
                ownership=refresh,
                event="active_phase_refresh",
                phase=phase,
                validation_entered=False,
            )

        route_clock.advance(1)
        await _commit_status(database, owner, refresh, write)
        assert await _assert_bound(database, owner, request, result, revision=3) == before


@pytest.mark.parametrize("damage", ("none", "missing_source", "changed_binding"))
async def test_known_committed_exact_verifier_is_read_only_and_never_repairs_source(
    database,
    route_clock,
    catalog,
    budget_evidence,
    damage,
):
    async with _owner(database, route_clock, catalog, budget_evidence, soft=1) as owner:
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
                    _execute(
                        tx, "DELETE FROM budget_reservations WHERE id=?", (str(reservation_id),)
                    )
                else:
                    changed = BudgetTurnBindingV1(
                        household_id=request.household_id,
                        turn_id=uuid4(),
                        request_id=request.request_id,
                        attempt_id=request.attempt_id,
                    )
                    _execute(
                        tx,
                        "UPDATE runtime_settings SET value_json=? WHERE key=?",
                        (canonical_bytes(changed).decode(), f"budget.turn.{reservation_id}"),
                    )

            async with database.factory() as original:
                await original.run_sync(corrupt)
                await original.commit()
        before, prior = await _snapshot(database), _cursor(owner)

        def verify(tx):
            repository.verify_bound_reservation_in_uow(
                tx,
                key=permit._key,
                resulting_revision=permit._expected_revision + 1,
                reservation_id=reservation_id,
                recorded_at=recorded_at,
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
            if damage == "none":
                recovered = await owner.service._resume_reservation(
                    handoff=owner.handoff,
                    record=owner.record,
                )
                assert recovered == result
            else:
                with pytest.raises(PermissionError):
                    await owner.service._resume_reservation(
                        handoff=owner.handoff, record=owner.record
                    )
        assert inserts == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior


@pytest.mark.parametrize("denied", (False, True))
async def test_fresh_service_invocation_cannot_rebind_an_existing_reservation(
    database,
    route_clock,
    catalog,
    budget_evidence,
    denied,
):
    async with _owner(
        database, route_clock, catalog, budget_evidence, hard=1 if denied else 150_000_000
    ) as owner:
        await _ready(database, owner)
        request = _request(owner)
        result = await owner.service.reserve_one_call(
            context=request,
            input_token_ceiling=1,
            output_token_ceiling=1,
            handoff=owner.handoff,
            record=owner.record,
        )
        await _assert_bound(database, owner, request, result)
        before, prior = await _snapshot(database), _cursor(owner)
        with _source_inserts(database) as inserts, pytest.raises(PermissionError):
            await owner.service.reserve_one_call(
                context=request,
                input_token_ceiling=1,
                output_token_ceiling=1,
                handoff=owner.handoff,
                record=owner.record,
            )
        assert inserts == []
        assert await _snapshot(database) == before
        assert _cursor(owner) == prior
