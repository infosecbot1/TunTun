from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_core.services.search import route_authorization as routes
from tuntun_core.services.storage_time import utc_storage

from tests.integration.search.test_search_route_persistence import _real_route
from tests.integration.search.test_search_status_budget_writes import database, route_clock
from tests.integration.search.test_search_status_route_writes import _snapshot, _sql, _writes

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


@pytest.mark.parametrize("consumed", (False, True))
@pytest.mark.parametrize("released", (False, True))
async def test_native_unsent_proof_is_read_only(
    database, route_clock, catalog, budget_evidence, consumed, released
):
    prove = getattr(routes, "_prove_unsent_search_route_budget_in_transaction", None)
    assert callable(prove), "read-only unsent proof is missing"
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        expected_call = None
        if consumed:
            async with database.factory() as original:
                _, claim = await routes.SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                    original, route.route_authorization_id, route_clock.now()
                )
                expected_call = claim.provider_call_id
                await original.commit()
        if released:
            async with database.factory() as original:
                await original.run_sync(
                    lambda tx: routes._release_proven_unsent_search_route_budget_in_transaction(
                        tx, route, route_clock.now()
                    )
                )
                await original.commit()
        before = await _snapshot(database)
        async with database.factory() as original:

            def read(tx):
                classification, call_id, phase, already = prove(tx, route)
                return (
                    classification,
                    None if call_id is None else call_id.bytes,
                    phase,
                    already,
                )

            with _sql(database) as statements:
                result = await original.run_sync(read)
            assert not _writes(statements)
        assert result == (
            "consumed" if consumed else "unconsumed",
            None if expected_call is None else expected_call.bytes,
            "finished" if released else "claim_begun" if consumed else "not_claimed",
            released,
        )
        assert await _snapshot(database) == before
        assert signals == []


@pytest.mark.parametrize(
    ("corruption", "error"),
    (
        ("sent", "search_route_budget_not_proven_unsent"),
        ("missing_marker", "search_route_consumption_integrity"),
        ("crossed_call", "search_route_consumption_integrity"),
        ("crossed_budget", "search_route_budget_not_proven_unsent"),
        ("released_missing_marker", "search_route_consumption_integrity"),
    ),
)
async def test_native_unsent_proof_rejects_real_corruption_without_writes(
    database,
    route_clock,
    catalog,
    budget_evidence,
    corruption,
    error,
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        if corruption != "crossed_budget":
            async with database.factory() as original:
                await routes.SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                    original, route.route_authorization_id, route_clock.now()
                )
                await original.commit()
        if corruption == "sent":
            await owner.guard.mark_sent(route.budget_reservation_id, route.attempt_id)
        elif corruption == "released_missing_marker":
            async with database.factory() as original:
                await original.run_sync(
                    lambda tx: routes._release_proven_unsent_search_route_budget_in_transaction(
                        tx, route, route_clock.now()
                    )
                )
                await original.commit()
        if corruption in {"missing_marker", "released_missing_marker"}:
            async with database.factory() as original:
                deleted = await original.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "DELETE FROM idempotency_receipts "
                            "WHERE operation='search.route.consume' AND scope=?",
                            (str(route.route_authorization_id),),
                        ).rowcount
                    )
                )
                assert deleted == 1
                await original.commit()
        elif corruption == "crossed_call":
            async with database.factory() as original:
                changed = await original.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE provider_calls SET authorization_id=? WHERE attempt_id=?",
                            (str(uuid4()), str(route.attempt_id)),
                        ).rowcount
                    )
                )
                assert changed == 1
                await original.commit()
        elif corruption == "crossed_budget":
            async with database.factory() as original:
                changed = await original.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE budget_reservations SET request_id=? WHERE id=?",
                            (str(uuid4()), str(route.budget_reservation_id)),
                        ).rowcount
                    )
                )
                assert changed == 1
                await original.commit()

        before = await _snapshot(database)
        async with database.factory() as original:
            with _sql(database) as statements, pytest.raises(PermissionError, match=error):
                await original.run_sync(
                    lambda tx: routes._prove_unsent_search_route_budget_in_transaction(tx, route)
                )
            assert not _writes(statements)
            await original.rollback()
        assert await _snapshot(database) == before
        assert signals == []


@pytest.mark.parametrize("consumed", (False, True))
async def test_native_unsent_writer_still_releases_real_budget(
    database, route_clock, catalog, budget_evidence, consumed
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        expected_call = None
        if consumed:
            async with database.factory() as original:
                _, claim = await routes.SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                    original, route.route_authorization_id, route_clock.now()
                )
                expected_call = claim.provider_call_id
                await original.commit()
        boundary = route_clock.now() + timedelta(microseconds=19)
        async with database.factory() as original:
            classification = await original.run_sync(
                lambda tx: routes._release_proven_unsent_search_route_budget_in_transaction(
                    tx, route, boundary
                )
            )
            await original.commit()
        assert classification == ("consumed" if consumed else "unconsumed")

        async with database.factory() as original:

            def read(tx):
                budget = tuple(
                    tx.exec_driver_sql(
                        "SELECT state,transport_phase,reconciled_at "
                        "FROM budget_reservations WHERE id=?",
                        (str(route.budget_reservation_id),),
                    ).one()
                )
                call = tx.exec_driver_sql(
                    "SELECT id,outcome,transport_phase,finished_at "
                    "FROM provider_calls WHERE attempt_id=?",
                    (str(route.attempt_id),),
                ).fetchone()
                route_json = tx.exec_driver_sql(
                    "SELECT value_json FROM runtime_settings WHERE key=?",
                    (routes.SqlSearchRouteAuthorizations._key(route.route_authorization_id),),
                ).scalar_one()
                index_count = tx.exec_driver_sql(
                    "SELECT count(*) FROM search_status_route_index WHERE route_authorization_id=?",
                    (route.route_authorization_id.bytes,),
                ).scalar_one()
                marker_count = tx.exec_driver_sql(
                    "SELECT count(*) FROM idempotency_receipts "
                    "WHERE operation='search.route.consume' AND scope=?",
                    (str(route.route_authorization_id),),
                ).scalar_one()
                return (
                    budget,
                    None if call is None else tuple(call),
                    route_json,
                    index_count,
                    marker_count,
                )

            budget, call, route_json, index_count, marker_count = await original.run_sync(read)
            await original.rollback()
        stamp = utc_storage(boundary)
        assert budget == ("released", "finished", stamp)
        assert call == (
            None if expected_call is None else (str(expected_call), "cancelled", "finished", stamp)
        )
        assert route_json.encode() == canonical_bytes(route)
        assert index_count == 1
        assert marker_count == int(consumed)
        assert signals == []


@pytest.mark.parametrize(
    "trigger",
    (
        "CREATE TRIGGER fail_proof_call BEFORE UPDATE OF outcome ON provider_calls "
        "BEGIN SELECT RAISE(IGNORE); END",
        "CREATE TRIGGER fail_proof_budget BEFORE UPDATE OF state ON budget_reservations "
        "BEGIN SELECT RAISE(IGNORE); END",
    ),
)
async def test_native_unsent_writer_rolls_back_real_zero_row_fault(
    database, route_clock, catalog, budget_evidence, trigger
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        async with database.factory() as original:
            await routes.SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                original, route.route_authorization_id, route_clock.now()
            )
            await original.commit()
        async with database.factory() as original:

            def install(tx):
                tx.exec_driver_sql(trigger)

            await original.run_sync(install)
            await original.commit()
        before = await _snapshot(database)
        async with database.factory() as original:
            with pytest.raises(PermissionError, match="search_route_cleanup_integrity"):
                await original.run_sync(
                    lambda tx: routes._release_proven_unsent_search_route_budget_in_transaction(
                        tx, route, route_clock.now()
                    )
                )
            await original.rollback()
        assert await _snapshot(database) == before
        assert signals == []


async def test_native_unsent_writer_rejects_naive_time_before_sql(
    database, route_clock, catalog, budget_evidence
):
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        route,
        adapter,
        signals,
    ):
        before = await _snapshot(database)
        async with database.factory() as original:
            with _sql(database) as statements, pytest.raises(TypeError, match="timezone-aware"):
                await original.run_sync(
                    lambda tx: routes._release_proven_unsent_search_route_budget_in_transaction(
                        tx, route, datetime(2026, 9, 23)
                    )
                )
            assert statements == []
            await original.rollback()
        assert await _snapshot(database) == before
        assert signals == []
