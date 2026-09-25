"""Genuine scratch route integration, activated after exact root handoff.

Actual same-task owners, signed reservation sources and original transactions
provide bounded route evidence. Missing prerequisites and fixture corrections
are reported separately from behavioral RED. These cases do not commission
live consent, provider activation, public retry or complete lifecycle cleanup.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager
from copy import copy
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import event
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes, parse_contract_json
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import SearchRouteAuthorization, WebModeDecision
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.bootstrap.container import _SqlSearchRoutePersistence
from tuntun_core.services.search.consent_budget import SearchBudgetService
from tuntun_core.services.search.mode_policy import WebModePolicy
from tuntun_core.services.search.operation_handoff import _OperationHandoff, _SearchOperationClosed
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.search.status_writes import _SourceIds, _WorkerFacet
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch

from tests.fixtures.search_status_owned import _commit_status, _cursor, _owner
from tests.integration.search.test_search_status_bridge_transactions import WAIT_SECONDS
from tests.integration.search.test_search_status_budget_writes import (
    _no_new_preparation,
    _prepare,
    _ready,
    _request,
    _reserve,
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@pytest.mark.parametrize(
    "bad",
    (
        "text",
        "mutable",
        "empty",
        "oversize",
        "malformed",
        "noncanonical",
        "route_id",
        "reservation_id",
        "household_id",
        "turn_id",
        "session_id",
    ),
)
async def test_handoff_rejects_invalid_sealed_route_before_consuming_slot(
    database,
    route_clock,
    catalog,
    budget_evidence,
    bad,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        raw = canonical_bytes(route)
        if bad == "text":
            raw = raw.decode()
        elif bad == "mutable":
            raw = bytearray(raw)
        elif bad == "empty":
            raw = b""
        elif bad == "oversize":
            raw = b"x" * 65_537
        elif bad == "malformed":
            raw = b"{}"
        elif bad == "noncanonical":
            raw += b" "
        else:
            field = {
                "route_id": "route_authorization_id",
                "reservation_id": "budget_reservation_id",
            }.get(bad, bad)
            raw = canonical_bytes(_changed(route, **{field: uuid4()}))
        before, prior = await _snapshot(database), _cursor(owner)
        with _sql(database) as statements, pytest.raises((PermissionError, TypeError, ValueError)):
            owner.handoff.status_route(
                owner.record,
                route_authorization_id=route.route_authorization_id,
                budget_reservation_id=route.budget_reservation_id,
                route_input=raw,
            )
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior
        # A rejected input never consumes authentic issuance authority.
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        await _persist(adapter, owner, route, permit)
        assert len(originals) == 1
        await _assert_bound(database, owner, route, permit)


@pytest.mark.parametrize("barrier", ("before_reservation", "future", "expired"))
async def test_initial_route_bind_enforces_genuine_source_time_and_live_expiry(
    database,
    route_clock,
    catalog,
    budget_evidence,
    barrier,
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        if barrier != "expired":
            delta = timedelta(seconds=-1 if barrier == "before_reservation" else 1)
            route = _changed(
                route, issued_at=route.issued_at + delta, expires_at=route.expires_at + delta
            )
        else:
            owner.clock.advance(timedelta(seconds=30))
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        before, prior = await _snapshot(database), _cursor(owner)
        with pytest.raises(PermissionError):
            await _persist(adapter, owner, route, permit)
        assert len(originals) == 1
        assert originals[0].transaction_outcome.state == "rolled_back"
        assert originals[0].transaction_outcome.exit_complete
        assert owner.handoff._status_route_attempt(owner.record) == (permit, "rolled_back")
        assert await _snapshot(database) == before and _cursor(owner) == prior


async def _drain_foreign_task(task):
    if not task.done():
        task.cancel()
    done, pending = await asyncio.wait((task,), timeout=WAIT_SECONDS)
    assert done == {task} and not pending, "foreign rejection task did not drain"
    if not task.cancelled():
        task.exception()  # Retrieve a genuine terminal error even on earlier assertion failure.


async def _close_originals_and_drain_cleanup(owner, permit, originals, cleanup):
    # Run in the actual test owner after monkeypatch/driver fault restoration.
    # No wrapper task can take ownership of these original UoWs or cleanup.
    try:
        for original in originals:
            await original.aclose()
    finally:
        if cleanup is not None:
            try:
                if originals:
                    owner.handoff.status_acknowledge(owner.record, permit)
            finally:
                try:
                    assert owner.record.lease is not None and owner.record.status is not None
                    owner.record.lease.suspend_body()
                    owner.handoff.status._suspend(owner.record.status)
                finally:
                    signal = owner.record.producer_quiescent
                    assert signal is not None
                    if not signal.done():
                        signal.set_result(None)
                    assert cleanup.owner is not None
                    # handoff.failed/_join_terminal absorbs timeout cancellation;
                    # await only the EXISTING cleanup owner with a genuine bound.
                    done, pending = await asyncio.wait((cleanup.owner,), timeout=WAIT_SECONDS)
                    assert done == {cleanup.owner} and not pending, "genuine cleanup did not drain"
                    assert cleanup.owner.result().error is not None
                    # _NoResources deliberately fails; this is no cleanup-success proof.


def _commitment(label):
    return commit_private(
        b"r" * 32,
        "search-request-v1",
        "provider.request.web_search",
        canonical_mapping_bytes({"fixture_request": label}),
    )


async def _reserved_route(database, owner):
    await _ready(database, owner)
    request = _request(owner)
    prepared, budget_permit, reservation_id = _prepare(owner, request)
    reservation = await _reserve(owner, prepared, budget_permit)
    assert reservation.outcome in {"allow", "allow_soft_warning"}
    assert reservation.pricing_commitment is not None
    assert reservation.reservation_id == reservation_id
    assert _cursor(owner)[1:] == (
        2,
        "reserved",
        False,
        False,
        _SourceIds(reservation_id=reservation_id),
    )
    issued_at = owner.clock.now()
    route = SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=uuid4(),
        request_id=request.request_id,
        attempt_id=request.attempt_id,
        household_id=request.household_id,
        subject_id=owner.subject.subject_id,
        subject_authority_generation=owner.subject.subject_authority_generation,
        session_id=owner.record.admission.context_session_id,
        turn_id=request.turn_id,
        pass_number=1,
        consent_receipt_id=uuid4(),
        consent_generation=1,
        privacy_generation=1,
        purpose="web_search",
        provider=request.provider,
        model=request.model,
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version=reservation.pricing_version,
        citation_review_version="citation-review-v1",
        source_cap=8,
        pass_cap=1,
        budget_reservation_id=reservation_id,
        idempotency_key=uuid4(),
        request_commitment=_commitment("original"),
        issued_at=issued_at,
        expires_at=issued_at + timedelta(seconds=30),
    )
    _canonical_route(route)
    return route


def _canonical_route(route):
    raw = canonical_bytes(route)
    assert (
        parse_contract_json(SearchRouteAuthorization, raw, max_bytes=65_536, require_canonical=True)
        == route
    )
    return raw


def _changed(route, **changes):
    # Revalidate before any expected writer rejection; model_copy skips validation.
    values = route.model_dump()
    values.update(changes)
    result = SearchRouteAuthorization.model_validate(values)
    assert _canonical_route(result) != _canonical_route(route)
    return result


def _seal(owner, route):
    permit = owner.handoff.status_route(
        owner.record,
        route_authorization_id=route.route_authorization_id,
        budget_reservation_id=route.budget_reservation_id,
        route_input=_canonical_route(route),
    )
    assert permit._route_input == canonical_bytes(route)
    assert permit._expected_revision == 2
    return permit


def _adapter(database, owner):
    originals = []

    def original_factory():
        original = database.factory()
        originals.append(original)
        return original

    adapter = _SqlSearchRoutePersistence(
        uow_factory=original_factory,
        routes=SqlSearchRouteAuthorizations(),
        status=owner.status,
        status_repository=owner.repository,
    )
    return adapter, originals


async def _persist(adapter, owner, route, permit, *, record=None):
    await adapter.persist_issued(
        route,
        handoff=owner.handoff,
        record=owner.record if record is None else record,
        ownership=permit,
    )


@contextmanager
def _sql(database):
    statements = []

    def observe(connection, cursor, statement, parameters, context, executemany):
        statements.append((" ".join(statement.upper().split()), parameters))

    event.listen(database.engine, "before_cursor_execute", observe)
    try:
        yield statements
    finally:
        event.remove(database.engine, "before_cursor_execute", observe)


def _writes(statements):
    return [sql for sql, _ in statements if sql.startswith(("INSERT", "UPDATE", "DELETE"))]


class _AfterSourceFault(RuntimeError):
    pass


@contextmanager
def _fail_after_source(database, route):
    observed = []

    def fail(connection, cursor, statement, parameters, context, executemany):
        if not " ".join(statement.upper().split()).startswith("UPDATE SEARCH_STATUS_CURRENT"):
            return
        raw = connection.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (SqlSearchRouteAuthorizations._key(route.route_authorization_id),),
        ).scalar_one()
        assert raw.encode() == canonical_bytes(route)
        assert (
            connection.exec_driver_sql("SELECT revision FROM search_status_current").scalar_one()
            == 2
        )
        observed.append(raw)
        raise _AfterSourceFault("real route INSERT precedes status CAS")

    event.listen(database.engine, "before_cursor_execute", fail)
    try:
        yield observed
    finally:
        event.remove(database.engine, "before_cursor_execute", fail)


async def _rolled_back(database, owner, adapter, originals, route, permit):
    before, prior = await _snapshot(database), _cursor(owner)
    with _fail_after_source(database, route) as observed, pytest.raises(_AfterSourceFault):
        await _persist(adapter, owner, route, permit)
    assert observed == [canonical_bytes(route).decode()]
    assert owner.handoff._status_route_attempt(owner.record) == (permit, "rolled_back")
    assert originals[-1].transaction_outcome.state == "rolled_back"
    assert originals[-1].transaction_outcome.exit_complete
    assert await _snapshot(database) == before
    assert _cursor(owner) == prior


async def _assert_bound(database, owner, route, permit):
    assert _cursor(owner) == (
        permit._key,
        3,
        "reserved",
        False,
        False,
        _SourceIds(
            reservation_id=route.budget_reservation_id,
            route_authorization_id=route.route_authorization_id,
        ),
    )
    repository, key = owner.repository, permit._key

    def read(tx):
        repository.verify_bound_route_in_uow(
            tx,
            key=key,
            resulting_revision=3,
            route_authorization_id=route.route_authorization_id,
            budget_reservation_id=route.budget_reservation_id,
            issued_at=route.issued_at,
        )
        source = tx.exec_driver_sql(
            "SELECT value_json,version,updated_at FROM runtime_settings WHERE key=?",
            (SqlSearchRouteAuthorizations._key(route.route_authorization_id),),
        ).one()
        assert tuple(source) == (canonical_bytes(route).decode(), 1, utc_storage(route.issued_at))
        current = tx.exec_driver_sql("SELECT * FROM search_status_current").mappings().one()
        index = tx.exec_driver_sql("SELECT * FROM search_status_route_index").mappings().one()
        for column in (
            "household_id",
            "operation_id",
            "admission_sequence",
            "turn_id",
            "revision",
            "phase",
            "validation_entered",
            "reservation_id",
            "route_authorization_id",
        ):
            assert current[column] == index[column]
        assert current["household_id"] == route.household_id.bytes
        assert current["turn_id"] == route.turn_id.bytes
        assert current["context_session_id"] == route.session_id.bytes
        assert current["reservation_id"] == route.budget_reservation_id.bytes
        assert current["route_authorization_id"] == route.route_authorization_id.bytes
        assert (
            current["revision"],
            current["phase"],
            current["validation_entered"],
            current["cleanup_complete"],
        ) == (3, "reserved", 0, 0)
        assert index["ordering_kind"] == "admission_sequence"
        assert index["issued_at"] == utc_storage(route.issued_at)
        selected = repository.select_in_uow(tx, household_id=route.household_id)
        assert selected.operation_key == key and selected.revision == 3

    async with database.factory() as original:
        await original.run_sync(read)


def _forbidden(*args, **kwargs):
    raise AssertionError("continuation may not prepare, issue, mutate or acknowledge again")


@contextmanager
def _no_preparation(monkeypatch, owner):
    with _no_new_preparation(monkeypatch, owner.guard), monkeypatch.context() as patch:
        patch.setattr(SearchBudgetService, "reserve_one_call", _forbidden)
        patch.setattr(WebModePolicy, "decide", _forbidden)
        patch.setattr(WebModePolicy, "_decision_time", _forbidden)
        patch.setattr("tuntun_core.services.search.mode_policy.uuid4", _forbidden)
        patch.setattr(_OperationHandoff, "status_route", _forbidden)
        yield patch


async def test_route_source_index_current_commit_and_exit_before_delivery(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    """genuine source bytes and r2->r3 require original commit AND exit."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        prior = _cursor(owner)
        commit, exit_uow = AsyncUnitOfWork.commit, AsyncUnitOfWork.__aexit__
        boundaries = []

        async def committed(original):
            await commit(original)
            if any(original is value for value in originals):
                assert original.transaction_outcome.state == "committed"
                assert not original.transaction_outcome.exit_complete
                assert _cursor(owner) == prior
                boundaries.append("commit")

        async def exited(original, *args):
            result = await exit_uow(original, *args)
            if any(original is value for value in originals):
                assert original.transaction_outcome.exit_complete
                assert _cursor(owner) == prior
                boundaries.append("exit")
            return result

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, "commit", committed)
            patch.setattr(AsyncUnitOfWork, "__aexit__", exited)
            await _persist(adapter, owner, route, permit)
        assert boundaries == ["commit", "exit"]
        assert len(originals) == 1
        assert owner.handoff._status_route_attempt(owner.record) == (permit, "committed")
        await _assert_bound(database, owner, route, permit)


async def test_source_insert_then_cas_fault_is_complete_rollback_and_same_token_resume(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    """original rollback then actual adapter continuation, unchanged input."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        await _rolled_back(database, owner, adapter, originals, route, permit)
        write, issued = _SqlSearchRoutePersistence.persist_issued, []

        async def observe(adapter_self, value, **kwargs):
            assert kwargs["ownership"] is permit
            assert kwargs["handoff"] is owner.handoff and kwargs["record"] is owner.record
            assert canonical_bytes(value) == permit._route_input == canonical_bytes(route)
            issued.append(value)
            return await write(adapter_self, value, **kwargs)

        with _no_preparation(monkeypatch, owner) as patch:
            patch.setattr(_SqlSearchRoutePersistence, "persist_issued", observe)
            result = await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
        assert canonical_bytes(result) == canonical_bytes(route)
        assert len(issued) == 1 and len(originals) == 2 and originals[0] is not originals[1]
        assert originals[1].transaction_outcome.state == "committed"
        assert originals[1].transaction_outcome.exit_complete
        await _assert_bound(database, owner, route, permit)


@asynccontextmanager
async def _ignore_write(database, target):
    action, table, predicate = {
        "source": ("INSERT", "runtime_settings", "NEW.key LIKE 'search.route.authorization.%'"),
        "index": ("INSERT", "search_status_route_index", "1"),
        "current": ("UPDATE", "search_status_current", "OLD.revision=2"),
    }[target]
    name = "test_route_ignore_" + target

    def create(tx):
        tx.exec_driver_sql(
            f"CREATE TRIGGER {name} BEFORE {action} ON {table} WHEN {predicate} "
            "BEGIN SELECT RAISE(IGNORE); END"
        )

    def drop(tx):
        tx.exec_driver_sql(f"DROP TRIGGER {name}")

    async with database.factory() as original:
        await original.run_sync(create)
        await original.commit()
    try:
        yield
    finally:
        async with database.factory() as original:
            await original.run_sync(drop)
            await original.commit()


@pytest.mark.parametrize("target", ("source", "index", "current"))
async def test_exact_real_driver_rowcount_zero_rolls_back_all_route_writes(
    database,
    route_clock,
    catalog,
    budget_evidence,
    target,
):
    """actual SQLCipher trigger produces zero, never a fake Result/Db."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        before, prior = await _snapshot(database), _cursor(owner)
        observed = []
        prefix = {
            "source": "INSERT INTO RUNTIME_SETTINGS",
            "index": "INSERT INTO SEARCH_STATUS_ROUTE_INDEX",
            "current": "UPDATE SEARCH_STATUS_CURRENT",
        }[target]

        def rowcount(connection, cursor, statement, parameters, context, executemany):
            if " ".join(statement.upper().split()).startswith(prefix):
                observed.append(cursor.rowcount)

        event.listen(database.engine, "after_cursor_execute", rowcount)
        try:
            async with _ignore_write(database, target):
                with pytest.raises((PermissionError, RuntimeError)):
                    await _persist(adapter, owner, route, permit)
        finally:
            event.remove(database.engine, "after_cursor_execute", rowcount)
        assert observed == [0]
        assert owner.handoff._status_route_attempt(owner.record) == (permit, "rolled_back")
        assert originals[-1].transaction_outcome.exit_complete
        assert originals[-1].transaction_outcome.state == "rolled_back"
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize(
    "field",
    (
        "times",
        "idempotency_key",
        "policy_version",
        "provider_review_version",
        "citation_review_version",
        "source_cap",
        "request_commitment",
        "household_id",
        "turn_id",
        "session_id",
        "subject_id",
        "subject_authority_generation",
        "consent_receipt_id",
        "consent_generation",
        "privacy_generation",
        "route_authorization_id",
        "budget_reservation_id",
        "request_id",
        "attempt_id",
    ),
)
async def test_independently_valid_changed_canonical_input_rejects_before_open_or_insert(
    database,
    route_clock,
    catalog,
    budget_evidence,
    field,
):
    """valid full contracts cannot replace the rollback's sealed input."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        await _rolled_back(database, owner, adapter, originals, route, permit)
        if field == "times":
            changes = {
                "issued_at": route.issued_at - timedelta(seconds=1),
                "expires_at": route.expires_at - timedelta(seconds=1),
            }
        elif field == "request_commitment":
            changes = {field: _commitment("independently-valid-alternative")}
        elif field.endswith("_version"):
            changes = {field: "independently-valid-v2"}
        elif field == "source_cap":
            changes = {field: 7}
        elif field.endswith("generation"):
            changes = {field: 2}
        else:
            changes = {field: uuid4()}
        changed = _changed(route, **changes)  # Outside the expected failure block.
        owner.handoff.status_retry(owner.record, permit)
        before, prior, count = await _snapshot(database), _cursor(owner), len(originals)
        with _sql(database) as statements, pytest.raises(PermissionError):
            await _persist(adapter, owner, changed, permit)
        assert _writes(statements) == [] and len(originals) == count
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize("bad", ("copy", "revision", "foreign_token", "record", "task", "facet"))
async def test_wrong_authentic_owner_or_forged_capability_rejects_without_source_write(
    database,
    route_clock,
    catalog,
    budget_evidence,
    bad,
):
    """copied/changed capabilities and genuine foreign owners confer no route right."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, _ = _adapter(database, owner)
        async with _owner(database, route_clock, catalog, budget_evidence) as other:
            argument, record = permit, owner.record
            if bad in {"copy", "revision"}:
                argument = copy(permit)
                if bad == "revision":
                    object.__setattr__(argument, "_expected_revision", 3)
            elif bad == "foreign_token":
                argument = other.handoff.status_start(other.record)
            elif bad == "record":
                record = copy(owner.record)
            elif bad == "facet":
                adapter = _SqlSearchRoutePersistence(
                    uow_factory=database.factory,
                    routes=SqlSearchRouteAuthorizations(),
                    status=other.status,
                    status_repository=owner.repository,
                )
            before, prior = await _snapshot(database), _cursor(owner)
            with _sql(database) as statements:
                if bad == "task":
                    task = asyncio.create_task(_persist(adapter, owner, route, argument))
                    try:
                        done, pending = await asyncio.wait((task,), timeout=WAIT_SECONDS)
                        assert done == {task} and not pending, "foreign rejection did not terminate"
                        with pytest.raises((PermissionError, TypeError)):
                            task.result()
                    finally:
                        await _drain_foreign_task(task)
                else:
                    with pytest.raises((PermissionError, TypeError)):
                        await _persist(adapter, owner, route, argument, record=record)
            assert _writes(statements) == []
            assert await _snapshot(database) == before and _cursor(owner) == prior


async def test_actual_source_entry_rechecks_sealed_bytes_before_insert(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    """the actual inner source entry independently rejects valid substitution."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        changed = _changed(route, policy_version="independently-valid-source-v2")
        before, prior = await _snapshot(database), _cursor(owner)
        original = database.factory()
        with _sql(database) as statements:
            try:
                with pytest.raises(PermissionError):
                    async with original:
                        owner.handoff.status_bind_transaction(owner.record, permit, original)
                        await SqlSearchRouteAuthorizations().persist_issued_in_uow(
                            original,
                            changed,
                            key=permit._key,
                            expected_revision=permit._expected_revision,
                            ownership=permit,
                            status=owner.status,
                            status_repository=owner.repository,
                        )
                        await original.commit()
            finally:
                acknowledgment = owner.handoff.status_acknowledge(owner.record, permit)
        # Argument checking may precede claim, but cannot create rollback authority
        # for an unclaimed callback. This case asserts rejection, not retry permission.
        assert acknowledgment in {"unclaimed", "rolled_back"}
        assert original.transaction_outcome.exit_complete
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


async def test_committed_adapter_continuation_reads_only_exact_source_and_revision(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
):
    """committed continuation never claims/binds/acks or first-writes again."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        await _persist(adapter, owner, route, permit)
        before, prior = await _snapshot(database), _cursor(owner)
        reader, reads = _SqlSearchRoutePersistence._read_committed_issued, []

        async def observe_read(self, **kwargs):
            assert kwargs["ownership"] is permit
            value = await reader(self, **kwargs)
            reads.append(value)
            return value

        with _no_preparation(monkeypatch, owner) as patch:
            patch.setattr(_WorkerFacet, "claim", _forbidden)
            patch.setattr(_OperationHandoff, "status_bind_transaction", _forbidden)
            patch.setattr(_OperationHandoff, "status_acknowledge", _forbidden)
            patch.setattr(_OperationHandoff, "status_retry", _forbidden)
            patch.setattr(_SqlSearchRoutePersistence, "persist_issued", _forbidden)
            patch.setattr(type(owner.repository), "bind_route_in_uow", _forbidden)
            patch.setattr(_SqlSearchRoutePersistence, "_read_committed_issued", observe_read)
            with _sql(database) as statements:
                result = await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
        assert len(reads) == 1 and canonical_bytes(result) == canonical_bytes(route)
        assert len(originals) == 2 and originals[0] is not originals[1]
        assert originals[-1].transaction_outcome.exit_complete
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior
        await _assert_bound(database, owner, route, permit)


async def _negative_sql(database, sql, parameters):
    """Explicit corruption/rejection fixture; NEVER positive source provenance."""

    def damage(tx):
        assert tx.exec_driver_sql(sql, parameters).rowcount == 1

    async with database.factory() as original:
        await original.run_sync(damage)
        await original.commit()


@pytest.mark.parametrize(
    "damage", ("missing_source", "changed_source", "missing_index", "changed_index")
)
async def test_committed_resume_rejects_source_or_index_damage_without_repair(
    database,
    route_clock,
    catalog,
    budget_evidence,
    damage,
):
    """damage follows an authentic commit, and replay cannot recreate it."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, _ = _adapter(database, owner)
        await _persist(adapter, owner, route, permit)
        key = SqlSearchRouteAuthorizations._key(route.route_authorization_id)
        if damage == "missing_source":
            sql, args = "DELETE FROM runtime_settings WHERE key=?", (key,)
        elif damage == "changed_source":
            changed = _changed(route, policy_version="valid-v2")
            sql, args = (
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                (
                    canonical_bytes(changed).decode(),
                    key,
                ),
            )
        elif damage == "missing_index":
            sql, args = (
                "DELETE FROM search_status_route_index WHERE route_authorization_id=?",
                (route.route_authorization_id.bytes,),
            )
        else:
            sql, args = (
                "UPDATE search_status_route_index SET revision=revision+1 "
                "WHERE route_authorization_id=?",
                (route.route_authorization_id.bytes,),
            )
        await _negative_sql(database, sql, args)
        before, prior = await _snapshot(database), _cursor(owner)
        with _sql(database) as statements, pytest.raises(PermissionError):
            await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize("existing", ("unindexed", "intact_committed"))
async def test_equal_preexisting_source_is_not_adopted_by_first_write(
    database,
    route_clock,
    catalog,
    budget_evidence,
    existing,
):
    """equal bytes, with or without an index, cannot authorize first-write adoption."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        if existing == "unindexed":
            await _rolled_back(database, owner, adapter, originals, route, permit)
            await _negative_sql(
                database,
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (
                    SqlSearchRouteAuthorizations._key(route.route_authorization_id),
                    canonical_bytes(route).decode(),
                    utc_storage(route.issued_at),
                ),
            )
            owner.handoff.status_retry(owner.record, permit)
        else:
            await _persist(adapter, owner, route, permit)
        before, prior = await _snapshot(database), _cursor(owner)
        with _sql(database) as statements, pytest.raises(PermissionError):
            await _persist(adapter, owner, route, permit)
        assert _writes(statements) == []
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize("fence", ("superseded", "closing"))
async def test_committed_read_exit_rechecks_exact_retained_route_attempt(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    fence,
):
    """valid historical read cannot deliver after its owner/ack changes at exit."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        await _persist(adapter, owner, route, permit)
        count, exit_uow = len(originals), AsyncUnitOfWork.__aexit__
        cleanup, read_exits = None, []

        async def fence_at_exit(original, *args):
            nonlocal cleanup
            result = await exit_uow(original, *args)
            if any(original is value for value in originals[count:]):
                assert original.transaction_outcome.exit_complete
                read_exits.append(original)
                if fence == "closing":
                    cleanup = owner.handoff._request(owner.record, "error")
                else:
                    refresh = owner.handoff.status_mutation(
                        owner.record,
                        event="active_phase_refresh",
                        sources=_cursor(owner)[5],
                    )
                    repository = owner.repository
                    await _commit_status(
                        database,
                        owner,
                        refresh,
                        lambda tx: repository.transition_in_uow(
                            tx,
                            key=refresh._key,
                            expected_revision=refresh._expected_revision,
                            ownership=refresh,
                            event="active_phase_refresh",
                            phase="reserved",
                            validation_entered=False,
                        ),
                    )
            return result

        try:
            with monkeypatch.context() as patch:
                patch.setattr(AsyncUnitOfWork, "__aexit__", fence_at_exit)
                with pytest.raises((PermissionError, _SearchOperationClosed)):
                    await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
            assert len(read_exits) == 1
            assert _cursor(owner)[1] == (4 if fence == "superseded" else 3)

            def source(tx):
                assert (
                    tx.exec_driver_sql(
                        "SELECT value_json FROM runtime_settings WHERE key=?",
                        (SqlSearchRouteAuthorizations._key(route.route_authorization_id),),
                    ).scalar_one()
                    == canonical_bytes(route).decode()
                )

            async with database.factory() as original:
                await original.run_sync(source)
        finally:
            await _close_originals_and_drain_cleanup(owner, permit, originals, cleanup)


async def test_generic_route_issuance_cannot_bypass_sealed_input(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    """generic status_mutation must reject the bind_route event."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        before, prior = await _snapshot(database), _cursor(owner)
        with pytest.raises((PermissionError, TypeError)):
            owner.handoff.status_mutation(
                owner.record,
                event="bind_route",
                sources=_SourceIds(
                    reservation_id=route.budget_reservation_id,
                    route_authorization_id=route.route_authorization_id,
                ),
            )
        assert await _snapshot(database) == before and _cursor(owner) == prior


@pytest.mark.parametrize(
    "outcome,fence",
    (
        ("rolled_back", "superseded"),
        ("rolled_back", "closing"),
        ("rolled_back", "foreign_task"),
        ("committed", "superseded"),
        ("committed", "closing"),
        ("committed", "post_plan"),
        ("committed", "answering"),
        ("committed", "foreign_task"),
    ),
)
async def test_route_lookup_requires_current_unsuperseded_deciding_body(
    database,
    route_clock,
    catalog,
    budget_evidence,
    outcome,
    fence,
):
    """no post-plan, answer-body, close or superseded continuation."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        if outcome == "rolled_back":
            await _rolled_back(database, owner, adapter, originals, route, permit)
        else:
            await _persist(adapter, owner, route, permit)
        cleanup = None
        if fence == "superseded" and outcome == "rolled_back":
            before, prior = await _snapshot(database), _cursor(owner)
            with _sql(database) as statements, pytest.raises(PermissionError):
                owner.handoff.status_mutation(
                    owner.record,
                    event="active_phase_refresh",
                    sources=prior[5],
                )
            assert _writes(statements) == []
            assert await _snapshot(database) == before and _cursor(owner) == prior
            assert owner.handoff._status_route_attempt(owner.record) == (permit, "rolled_back")
            cleanup = owner.handoff._request(owner.record, "error")
        elif fence == "superseded":
            sources = _cursor(owner)[5]
            refresh = owner.handoff.status_mutation(
                owner.record,
                event="active_phase_refresh",
                sources=sources,
            )
            assert owner.record.status.acknowledged is not permit
            repository = owner.repository
            await _commit_status(
                database,
                owner,
                refresh,
                lambda tx: repository.transition_in_uow(
                    tx,
                    key=refresh._key,
                    expected_revision=refresh._expected_revision,
                    ownership=refresh,
                    event="active_phase_refresh",
                    phase="reserved",
                    validation_entered=False,
                ),
            )
        elif fence == "closing":
            cleanup = owner.handoff._request(owner.record, "error")
        elif fence in {"post_plan", "answering"}:
            plan = ControlledSearchPlannedBranch(
                decision=WebModeDecision(
                    schema_version="1.0",
                    cloud_state="ONLINE_ALLOWED",
                    web_mode="controlled",
                    reason_code="source_writer_fixture",
                    reasoning_route_allowed=True,
                    search_authorization=route,
                ),
                route=route,
                request_intent="source-writer fixture; no provider execution",
            )
            owner.handoff.publish_plan(owner.record, plan)
            if fence == "answering":
                assert owner.handoff.answer(route.turn_id, plan) is owner.record
        try:
            before, prior, count = await _snapshot(database), _cursor(owner), len(originals)
            with _sql(database) as statements:
                if fence == "foreign_task":
                    task = asyncio.create_task(
                        adapter._resume_issued(
                            handoff=owner.handoff,
                            record=owner.record,
                        )
                    )
                    try:
                        done, pending = await asyncio.wait((task,), timeout=WAIT_SECONDS)
                        assert done == {task} and not pending, "foreign rejection did not terminate"
                        with pytest.raises(PermissionError):
                            task.result()
                    finally:
                        await _drain_foreign_task(task)
                else:
                    with pytest.raises((PermissionError, _SearchOperationClosed)):
                        await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
            assert _writes(statements) == [] and len(originals) == count
            assert await _snapshot(database) == before and _cursor(owner) == prior
        finally:
            if fence == "post_plan":
                # Re-enter the exact genuine plan only after suspended-owner rejection.
                assert owner.handoff.answer(route.turn_id, plan) is owner.record
            await _close_originals_and_drain_cleanup(owner, permit, originals, cleanup)


async def test_rolled_back_route_attempt_blocks_plan_publication(
    database,
    route_clock,
    catalog,
    budget_evidence,
):
    """rollback cannot reach PENDING_PLAN/ANSWERING by publishing a plan."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        await _rolled_back(database, owner, adapter, originals, route, permit)
        plan = ControlledSearchPlannedBranch(
            decision=WebModeDecision(
                schema_version="1.0",
                cloud_state="ONLINE_ALLOWED",
                web_mode="controlled",
                reason_code="source_writer_fixture",
                reasoning_route_allowed=True,
                search_authorization=route,
            ),
            route=route,
            request_intent="source-writer fixture; no provider execution",
        )
        try:
            before, prior, count = await _snapshot(database), _cursor(owner), len(originals)
            with pytest.raises(PermissionError):
                owner.handoff.publish_plan(owner.record, plan)
            assert owner.record.phase == "DECIDING" and owner.record.plan is None
            assert owner.handoff._status_route_attempt(owner.record) == (permit, "rolled_back")
            assert len(originals) == count
            assert await _snapshot(database) == before and _cursor(owner) == prior
            # No fabricated plan/answer-body state and no continuation in such a state.
        finally:
            await _close_originals_and_drain_cleanup(owner, permit, originals, None)


@pytest.mark.parametrize("barrier", ("expired", "abandoned"))
async def test_unchanged_rollback_input_cannot_insert_after_expiry_or_real_budget_release(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    barrier,
):
    """sealed replay cannot bypass live source validity or proven-unsent release."""
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        route = await _reserved_route(database, owner)
        permit = _seal(owner, route)
        adapter, originals = _adapter(database, owner)
        await _rolled_back(database, owner, adapter, originals, route, permit)
        if barrier == "expired":
            owner.clock.advance(timedelta(seconds=31))
        else:
            await owner.service.release_unsent_one_call(
                route.budget_reservation_id,
                route.attempt_id,
                now=owner.clock.now(),
            )

            def released(tx):
                row = tx.exec_driver_sql(
                    "SELECT state,transport_phase,reconciled_at,charged_micros_sgd "
                    "FROM budget_reservations WHERE id=?",
                    (str(route.budget_reservation_id),),
                ).one()
                assert row[0:2] == ("released", "finished")
                assert row[2] is not None and row[3] is None

            async with database.factory() as original:
                await original.run_sync(released)
        before, prior = await _snapshot(database), _cursor(owner)
        with (
            _no_preparation(monkeypatch, owner),
            _sql(database) as statements,
            pytest.raises(PermissionError),
        ):
            await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
        assert permit._route_input == canonical_bytes(route)
        if barrier == "abandoned":
            # Genuine released-budget validation rejects before source INSERT.
            assert _writes(statements) == []
        # Expiry may be checked at repository bind after a tentative source
        # INSERT. The clock-free source kernel need not reject before all SQL;
        # the original transaction must roll back source/index/current together.
        assert len(originals) == 2 and originals[0] is not originals[1]
        assert originals[-1].transaction_outcome.state == "rolled_back"
        assert originals[-1].transaction_outcome.exit_complete
        assert owner.handoff._status_route_attempt(owner.record) == (permit, "rolled_back")
        assert await _snapshot(database) == before and _cursor(owner) == prior
