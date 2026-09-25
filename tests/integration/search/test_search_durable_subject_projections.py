from __future__ import annotations

from contextlib import contextmanager
from uuid import uuid4

import pytest
from sqlalchemy import event
from tuntun_core.adapters.sqlcipher.search_status_repository import _status_row

from tests.fixtures.search_status_owned import _cursor, _owner, start_deciding
from tests.integration.search.test_search_route_persistence import _real_route
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@contextmanager
def _sql_reads(database):
    statements = []

    def observe(connection, cursor, statement, parameters, context, executemany):
        statements.append(" ".join(statement.upper().split()))

    event.listen(database.engine, "before_cursor_execute", observe)
    try:
        yield statements
    finally:
        event.remove(database.engine, "before_cursor_execute", observe)


def _read_only_statements(statements):
    assert statements
    assert all(statement.startswith("SELECT ") for statement in statements)


async def _read(database, owner, callback):
    before = await _snapshot(database)
    original = database.factory()
    owner.originals.append(original)  # Retain before native entry/first await.
    async with original:
        with _sql_reads(database) as statements:
            result = await original.run_sync(callback)
            assert result is None
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete
    _read_only_statements(statements)
    assert await _snapshot(database) == before
    return None


async def _negative_mutation(database, owner, callback):
    # Only corruption/setup writes use this helper. It supplies no admission,
    # capture, MAC, status permit, completion or rollback evidence to production.
    original = database.factory()
    owner.originals.append(original)
    async with original:
        await original.run_sync(callback)
        await original.commit()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete


def _damage_link(tx, operation, damage):
    row = tx.exec_driver_sql(
        "SELECT integrity_hmac FROM search_operation_subject_bindings WHERE operation_id=?",
        (operation.bytes,),
    ).one()
    digest = row[0]
    assert type(digest) is bytes and len(digest) == 32
    if damage == "missing":
        tx.exec_driver_sql("DROP TRIGGER search_operation_subject_owned_no_delete")
        assert (
            tx.exec_driver_sql(
                "DELETE FROM search_operation_subject_bindings WHERE operation_id=?",
                (operation.bytes,),
            ).rowcount
            == 1
        )
    else:
        assert damage == "mac"
        tx.exec_driver_sql("DROP TRIGGER search_operation_subject_no_update")
        changed = bytes([digest[0] ^ 1]) + digest[1:]
        assert changed != digest
        assert (
            tx.exec_driver_sql(
                "UPDATE search_operation_subject_bindings SET integrity_hmac=? "
                "WHERE operation_id=?",
                (changed, operation.bytes),
            ).rowcount
            == 1
        )


async def _deny_read_unchanged(database, owner, callback):
    before, cursor = await _snapshot(database), _cursor(owner)
    record, slot = owner.record, owner.record.status
    lease = record.lease
    assert lease is not None and record.cleanup is None
    assert slot.route_removal is None and owner.handoff.operations._fault is None
    original = database.factory()
    owner.originals.append(original)
    async with original:
        with (
            _sql_reads(database) as statements,
            pytest.raises(
                PermissionError, match="^search_operation_subject_unavailable$"
            ) as denied,
        ):
            await original.run_sync(callback)
        await original.rollback()
    assert type(denied.value) is PermissionError
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete
    assert original._sync is None and original._task_owner is None
    _read_only_statements(statements)
    assert any("FROM SEARCH_OPERATION_SUBJECT_BINDINGS " in sql for sql in statements)
    assert await _snapshot(database) == before
    assert _cursor(owner) == cursor
    assert record.lease is lease and record.cleanup is None
    assert slot.route_removal is None and owner.handoff.operations._fault is None
    database.process_lease.require_held()
    return statements


@pytest.mark.parametrize("damage", ["missing", "mac"])
async def test_nonselected_current_authenticates_before_newer_untrusted_index(
    database, route_clock, catalog, budget_evidence, damage
):
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await start_deciding(database, owner)
        key = _cursor(owner)[0]

        def current_control(tx):
            control = owner.repository.select_in_uow(tx, household_id=key.household_id)
            assert control.operation_key == key and control.route_authorization_id is None

        await _read(database, owner, current_control)
        current_before = dict(await _snapshot(database))["search_status_current"]
        competing_operation, competing_route, competing_reservation = (uuid4(), uuid4(), uuid4())

        def corrupt(tx):
            # Schema-shape-only conflict, not an authenticated second operation.
            # No terminal phase/receipt is fabricated and no positive MAC is made.
            assert (
                tx.exec_driver_sql(
                    "UPDATE search_status_household SET last_sequence=? WHERE household_id=?",
                    (key.admission_sequence + 1, key.household_id.bytes),
                ).rowcount
                == 1
            )
            assert (
                tx.exec_driver_sql(
                    "INSERT INTO search_status_route_index "
                    "(route_authorization_id,household_id,turn_id,reservation_id,issued_at,"
                    "receipt_id,ordering_kind,operation_id,admission_sequence,revision,"
                    "phase,validation_entered) "
                    "SELECT ?,household_id,turn_id,?,admitted_at,NULL,'admission_sequence',"
                    "?,?,0,'reserved',0 FROM search_status_current WHERE operation_id=?",
                    (
                        competing_route.bytes,
                        competing_reservation.bytes,
                        competing_operation.bytes,
                        key.admission_sequence + 1,
                        key.operation_id.bytes,
                    ),
                ).rowcount
                == 1
            )
            _damage_link(tx, key.operation_id, damage)

        await _negative_mutation(database, owner, corrupt)
        assert dict(await _snapshot(database))["search_status_current"] == current_before

        def select_for_denial(tx):
            owner.repository.select_in_uow(tx, household_id=key.household_id)

        statements = await _deny_read_unchanged(database, owner, select_for_denial)
        assert any("FROM SEARCH_STATUS_CURRENT WHERE HOUSEHOLD_ID=" in sql for sql in statements)
        assert not any("FROM SEARCH_STATUS_ROUTE_INDEX" in sql for sql in statements)


@pytest.mark.parametrize("damage", ["missing", "mac"])
@pytest.mark.parametrize("boundary", ["index", "index_owner"])
async def test_admission_index_reader_and_owner_check_authenticate_original_link(
    database, route_clock, catalog, budget_evidence, damage, boundary
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        _adapter,
        signals,
    ):
        key = _cursor(owner)[0]

        def index_read(tx):
            indexed = owner.repository._index(
                tx,
                route.route_authorization_id,
                route_clock.now(),
            )
            assert indexed.key == key and indexed.ordering_kind == "admission_sequence"

        def index_owner_read(tx):
            # Same actual parser as the reverse inventory, inside the worker.
            # Do not first use _index: that would hide a missing owner check.
            raw = (
                tx.exec_driver_sql(
                    "SELECT * FROM search_status_route_index WHERE route_authorization_id=?",
                    (route.route_authorization_id.bytes,),
                )
                .mappings()
                .one()
            )
            indexed = _status_row(raw, route_clock.now(), current=False)
            assert indexed.key == key and indexed.ordering_kind == "admission_sequence"
            owner.repository._validate_index_owner(tx, indexed, route_clock.now())

        await _read(database, owner, index_read)
        await _read(database, owner, index_owner_read)
        await _negative_mutation(
            database,
            owner,
            lambda tx: _damage_link(tx, key.operation_id, damage),
        )
        callback = index_read if boundary == "index" else index_owner_read
        statements = await _deny_read_unchanged(database, owner, callback)
        if boundary == "index":
            assert any(
                "FROM SEARCH_STATUS_ROUTE_INDEX WHERE ROUTE_AUTHORIZATION_ID=" in sql
                for sql in statements
            )
        assert signals == []


@pytest.mark.parametrize("damage", ["missing", "mac"])
async def test_reverse_inventory_authenticates_orphaned_admitted_index_before_source_lookup(
    database, route_clock, catalog, budget_evidence, damage
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        _adapter,
        signals,
    ):
        assert (
            await _read(
                database,
                owner,
                owner.repository.install_legacy_index_in_uow,
            )
            is None
        )
        key = _cursor(owner)[0]
        index_before = dict(await _snapshot(database))["search_status_route_index"]

        def corrupt(tx):
            assert (
                tx.exec_driver_sql(
                    "DELETE FROM runtime_settings WHERE key=?",
                    (f"search.route.authorization.{route.route_authorization_id}",),
                ).rowcount
                == 1
            )
            _damage_link(tx, key.operation_id, damage)

        await _negative_mutation(database, owner, corrupt)
        assert dict(await _snapshot(database))["search_status_route_index"] == index_before
        statements = await _deny_read_unchanged(
            database,
            owner,
            owner.repository.install_legacy_index_in_uow,
        )
        assert any(
            "SELECT * FROM SEARCH_STATUS_ROUTE_INDEX ORDER BY ROUTE_AUTHORIZATION_ID LIMIT 256"
            in sql
            for sql in statements
        )
        # Forward source traversal is empty; the real reverse scan reached the
        # admitted row and its linkage check, rather than a test-raised error.
        assert not any(
            "SELECT VALUE_JSON FROM RUNTIME_SETTINGS WHERE KEY=" in sql for sql in statements
        )
        assert signals == []


@pytest.mark.parametrize("damage", ["missing", "mac"])
@pytest.mark.parametrize("boundary", ["current_snapshot", "index_inventory"])
async def test_route_removal_sql_readers_authenticate_without_acquiring_cleanup_owner(
    database, route_clock, catalog, budget_evidence, damage, boundary
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        _adapter,
        signals,
    ):
        key = _cursor(owner)[0]

        def current_read(tx):
            control = owner.repository._route_current_snapshot(
                tx,
                key.household_id,
                route_clock.now(),
            )
            assert control[1] == key.operation_id.bytes

        def index_read(tx):
            control = owner.repository._route_index_inventory(
                tx,
                route.turn_id,
                route_clock.now(),
            )
            assert len(control) == 1 and control[0][7] == key.operation_id.bytes

        callback = current_read if boundary == "current_snapshot" else index_read
        await _read(database, owner, callback)
        await _negative_mutation(
            database,
            owner,
            lambda tx: _damage_link(tx, key.operation_id, damage),
        )
        statements = await _deny_read_unchanged(database, owner, callback)
        expected = (
            "FROM SEARCH_STATUS_CURRENT WHERE HOUSEHOLD_ID="
            if boundary == "current_snapshot"
            else "FROM SEARCH_STATUS_ROUTE_INDEX WHERE TURN_ID="
        )
        assert any(expected in sql for sql in statements)
        assert signals == []
