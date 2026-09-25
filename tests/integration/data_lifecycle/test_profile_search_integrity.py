from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace
from typing import Any, Literal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event
from tuntun_contracts.base import canonical_bytes
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlProfileDeletionSourceIntegrity
from tuntun_core.services.data_lifecycle.deletion import ManagedBackupReconciliationPending
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_receipts import _draft, _store
from tests.integration.search.test_search_status_budget_writes import database as search_database
from tests.integration.search.test_search_status_receipt_signing import (
    _assert_bound,
    _outcome,
    _prepare,
    _record,
)
from tests.integration.search.test_search_status_validation_transitions import (
    _accounting,
    _advance_accounting,
    _attempt,
    _enter_first,
    _lifetime,
    _route,
    _validation_sources,
)

__all__ = ["search_database"]


@pytest.fixture
def route_database(search_database):
    return search_database


@pytest.fixture
def async_uow_factory(route_database):
    return route_database.factory


pytest_plugins = ("tests.fixtures.provider_egress",)

UNRELATED_PROFILE_ID = UUID("00000000-0000-4000-8000-00000000d501")

Snapshot = dict[str, tuple[tuple[tuple[str, object], ...], ...]]

_READ_STATEMENT_VERBS = {"SELECT"}
_TRANSACTION_CONTROL_VERBS = {
    "BEGIN",
    "COMMIT",
    "END",
    "RELEASE",
    "ROLLBACK",
    "SAVEPOINT",
}


def _statement_class(statement: str) -> str:
    tokens = statement.lstrip().split(maxsplit=1)
    if not tokens:
        return "unknown"
    verb = tokens[0].upper()
    if verb in _READ_STATEMENT_VERBS:
        return "read"
    if verb in _TRANSACTION_CONTROL_VERBS:
        return "transaction_control"
    return "unknown"


@asynccontextmanager
async def _source_chain(
    *,
    database: Any,
    async_uow_factory: Any,
    route_clock: Any,
    catalog: Any,
    budget_evidence: Any,
    stage: Literal["unconsumed", "settled", "receipt"] = "receipt",
):
    """Bounded repository evidence, not policy/identity/provider permission proof."""
    assert stage in {"unconsumed", "settled", "receipt"}
    # This is the SAME native factory, not a facade or a second authority stack.
    # Enter and retain the real body in the calling test task through every write.
    assert database.factory is async_uow_factory
    async with _lifetime(database, route_clock, catalog, budget_evidence) as owner:
        route, claim = await _route(database, owner, consume=False)
        assert claim is None
        assert owner.record.phase == "ANSWERING" and owner.record.plan is None
        owner.handoff.check(owner.record)
        originals = []

        def original_factory():
            original = async_uow_factory()
            originals.append(original)
            owner.originals.append(original)
            return original

        store = _store(
            original_factory,
            route_clock,
            budget_evidence,
            status=owner.status,
            status_repository=owner.repository,
        )
        assert await store.load_for_turn(route.turn_id) is None
        ledger = receipt = None
        if stage == "unconsumed":
            proof = await _accounting(database, owner, route)
            assert proof.reservation_state == "reserved"
            assert proof.transport_phase == "not_claimed"
            assert proof.provider_call_id is None and proof.cost_ledger_id is None
        else:
            first = await _enter_first(database, owner)
            fence = _cursor(owner)[:2]
            assert fence == (first._key, first._expected_revision + 1)
            original = async_uow_factory()
            owner.originals.append(original)
            async with original:
                persisted, claim = await SqlSearchRouteAuthorizations().consume_for_adapter_in_uow(
                    original,
                    route.route_authorization_id,
                    route_clock.now(),
                )
                assert persisted == route
                await original.commit()
            assert original.transaction_outcome.state == "committed"
            assert original.transaction_outcome.exit_complete
            await _advance_accounting(database, owner, route, claim)
            sources = await _validation_sources(database, owner, route)
            proof = await _accounting(database, owner, route)
            assert proof.cost_ledger_id == sources.cost_ledger_id
            assert proof.provider_call_id == sources.provider_call_id
            assert proof.cost_ledger_id is not None
            # This presentation-only tuple member derives from authentic finance.
            ledger = SimpleNamespace(
                id=proof.cost_ledger_id,
                charged_micros_sgd=proof.charged_micros_sgd,
            )
            assert _cursor(owner)[:2] == fence
            if stage == "receipt":
                validation = owner.handoff.status_mutation(
                    owner.record,
                    event="validation_entered",
                    sources=sources,
                )
                assert (validation._key, validation._expected_revision) == fence
                await _attempt(
                    database,
                    owner,
                    validation,
                    phase="validating",
                    validation=True,
                )
                route_clock.advance(timedelta(seconds=1))
                draft = _draft(route)
                permit, prepared = await _prepare(owner, store, draft, sources, originals)
                receipt = await _record(store, owner, draft, permit)
                _outcome(owner, originals, permit, "committed")
                await _assert_bound(database, owner, permit, prepared, receipt)
                assert receipt.budget_settlement_ids == (ledger.id,)
                assert receipt.actual_cost_micro_sgd == ledger.charged_micros_sgd
            else:
                assert await store.load_for_turn(route.turn_id) is None
                assert _cursor(owner)[2:5] == ("first_pass", False, False)
        # Callers may now deliberately corrupt immutable sources. No further
        # positive status mutation is performed; exit only drains native/lifetime
        # resources. That is not D completion, retirement or a replacement permit.
        assert owner.record.cleanup is None and owner.record.status.attempt is None
        assert all(original.transaction_outcome.exit_complete for original in owner.originals)
        yield route, ledger, receipt, store


async def _source_snapshot(async_uow_factory: Any) -> Snapshot:
    def read(db: Any) -> Snapshot:
        queries = {
            "runtime_settings": (
                "SELECT * FROM runtime_settings "
                "WHERE key GLOB 'search.route.authorization.*' "
                "OR key GLOB 'search.receipt.*' ORDER BY key"
            ),
            "consume_markers": (
                "SELECT * FROM idempotency_receipts "
                "WHERE operation='search.route.consume' "
                "ORDER BY operation,scope,idempotency_key,id"
            ),
            "provider_calls": "SELECT * FROM provider_calls ORDER BY id",
            "budget_reservations": "SELECT * FROM budget_reservations ORDER BY id",
            "cost_ledger": "SELECT * FROM cost_ledger ORDER BY id",
            "search_status_coverage": "SELECT * FROM search_status_coverage ORDER BY singleton",
            "search_status_household": (
                "SELECT * FROM search_status_household ORDER BY household_id"
            ),
            "search_status_current": "SELECT * FROM search_status_current ORDER BY household_id",
            "search_status_route_index": (
                "SELECT * FROM search_status_route_index ORDER BY route_authorization_id"
            ),
        }
        snapshot: Snapshot = {}
        for name, statement in queries.items():
            rows = db.exec_driver_sql(statement).mappings().all()
            snapshot[name] = tuple(tuple((str(key), row[key]) for key in row) for row in rows)
        return snapshot

    async with async_uow_factory() as uow:
        snapshot = await uow.run_sync(read)
        await uow.rollback()
    return snapshot


async def _mutate_one(
    async_uow_factory: Any,
    statement: str,
    parameters: tuple[object, ...],
) -> None:
    def mutate(db: Any) -> None:
        result = db.exec_driver_sql(statement, parameters)
        assert result.rowcount == 1
        result.close()
        return None

    async with async_uow_factory() as uow:
        outcome = await uow.run_sync(mutate)
        assert outcome is None
        await uow.commit()


def _route_key(route: Any) -> str:
    return f"search.route.authorization.{route.route_authorization_id}"


async def _delete_route(async_uow_factory: Any, route: Any) -> None:
    await _mutate_one(
        async_uow_factory,
        "DELETE FROM runtime_settings WHERE key=?",
        (_route_key(route),),
    )


async def _delete_marker(async_uow_factory: Any, route: Any) -> None:
    await _mutate_one(
        async_uow_factory,
        "DELETE FROM idempotency_receipts "
        "WHERE operation='search.route.consume' AND scope=? AND idempotency_key=?",
        (str(route.route_authorization_id), str(route.attempt_id)),
    )


async def _delete_receipt(async_uow_factory: Any, store: Any, route: Any) -> None:
    await _mutate_one(
        async_uow_factory,
        "DELETE FROM runtime_settings WHERE key=?",
        (store.key_for_turn(route.turn_id),),
    )


async def _require_integrity_with_read_only_trace(
    *,
    async_uow_factory: Any,
    route_database: Any,
    profile_id: UUID,
) -> tuple[str, ...]:
    statements: list[str] = []

    def observe(
        _connection: Any,
        _cursor: Any,
        statement: str,
        _parameters: Any,
        _context: Any,
        _executemany: bool,
    ) -> None:
        statements.append(statement)

    event.listen(route_database.engine, "before_cursor_execute", observe)
    try:
        await SqlProfileDeletionSourceIntegrity(
            async_uow_factory
        ).require_profile_search_cleanup_complete(profile_id)
    finally:
        event.remove(route_database.engine, "before_cursor_execute", observe)
        assert statements, "integrity validation must execute observed SQL"
        unknown = tuple(
            statement for statement in statements if _statement_class(statement) == "unknown"
        )
        assert unknown == ()
    return tuple(statements)


async def _assert_pending_without_mutation(
    *,
    async_uow_factory: Any,
    route_database: Any,
    profile_id: UUID,
    reason: str,
) -> None:
    before = await _source_snapshot(async_uow_factory)

    with pytest.raises(ManagedBackupReconciliationPending) as caught:
        await _require_integrity_with_read_only_trace(
            async_uow_factory=async_uow_factory,
            route_database=route_database,
            profile_id=profile_id,
        )

    assert caught.value.args == (reason,)
    assert await _source_snapshot(async_uow_factory) == before


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM runtime_settings",
        "/* hidden write */ UPDATE runtime_settings SET value_json='x'",
        "WITH doomed AS (SELECT 1) DELETE FROM runtime_settings",
    ],
)
def test_statement_classifier_rejects_unclassified_write_prefixes(statement: str) -> None:
    assert _statement_class(statement) == "unknown"


@pytest.mark.asyncio
async def test_empty_search_graph_passes_without_changes(
    async_uow_factory: Any,
    route_database: Any,
) -> None:
    before = await _source_snapshot(async_uow_factory)
    assert all(
        before[name] == ()
        for name in (
            "runtime_settings",
            "consume_markers",
            "provider_calls",
            "budget_reservations",
            "cost_ledger",
            "search_status_household",
            "search_status_current",
            "search_status_route_index",
        )
    )
    # Schema creation supplies this real incomplete singleton, not a source graph
    # or successful installation. Preserve it exactly across the read-only check.
    assert len(before["search_status_coverage"]) == 1
    assert dict(before["search_status_coverage"][0]) == {
        "singleton": 1,
        "projection_version": 1,
        "writer_protocol_version": 1,
        "state": "incomplete",
        "admission_baseline": 0,
        "installed_route_count": None,
        "installed_receipt_count": None,
    }

    await _require_integrity_with_read_only_trace(
        async_uow_factory=async_uow_factory,
        route_database=route_database,
        profile_id=UNRELATED_PROFILE_ID,
    )

    assert await _source_snapshot(async_uow_factory) == before


@pytest.mark.asyncio
async def test_genuine_target_settled_graph_is_retained_evidence(
    async_uow_factory: Any,
    route_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    async with _source_chain(
        database=route_database,
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
    ) as (route, _ledger, _receipt, _store_instance):
        await _assert_pending_without_mutation(
            async_uow_factory=async_uow_factory,
            route_database=route_database,
            profile_id=route.subject_id,
            reason="profile_search_evidence_retained",
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("remove_marker", [False, True])
async def test_target_route_without_receipt_is_found_independently(
    remove_marker: bool,
    async_uow_factory: Any,
    route_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    async with _source_chain(
        database=route_database,
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
        stage="settled",
    ) as (route, ledger, receipt, store):
        assert ledger is not None
        assert receipt is None
        assert await store.load_for_turn(route.turn_id) is None
        if remove_marker:
            await _delete_marker(async_uow_factory, route)

        await _assert_pending_without_mutation(
            async_uow_factory=async_uow_factory,
            route_database=route_database,
            profile_id=route.subject_id,
            reason=(
                "profile_search_receipt_integrity"
                if remove_marker
                else "profile_search_evidence_retained"
            ),
        )


@pytest.mark.asyncio
async def test_valid_receipt_without_route_or_marker_is_orphan_unassignable(
    async_uow_factory: Any,
    route_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    async with _source_chain(
        database=route_database,
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
    ) as (route, _ledger, _receipt, _store_instance):
        await _delete_route(async_uow_factory, route)
        await _delete_marker(async_uow_factory, route)
        assert route.subject_id != UNRELATED_PROFILE_ID

        await _assert_pending_without_mutation(
            async_uow_factory=async_uow_factory,
            route_database=route_database,
            profile_id=UNRELATED_PROFILE_ID,
            reason="profile_search_receipt_orphan_unassignable",
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("corruption", ["malformed", "wrong_key"])
async def test_malformed_or_wrong_key_receipt_is_integrity_failure(
    corruption: str,
    async_uow_factory: Any,
    route_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    async with _source_chain(
        database=route_database,
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
    ) as (route, _ledger, _receipt, store):
        receipt_key = store.key_for_turn(route.turn_id)
        if corruption == "malformed":
            await _mutate_one(
                async_uow_factory,
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                ("{}", receipt_key),
            )
        else:
            await _mutate_one(
                async_uow_factory,
                "UPDATE runtime_settings SET key=? WHERE key=?",
                (store.key_for_turn(uuid4()), receipt_key),
            )
        assert route.subject_id != UNRELATED_PROFILE_ID

        await _assert_pending_without_mutation(
            async_uow_factory=async_uow_factory,
            route_database=route_database,
            profile_id=UNRELATED_PROFILE_ID,
            reason="profile_search_receipt_integrity",
        )


@pytest.mark.asyncio
async def test_valid_shaped_receipt_with_mixed_genuine_routes_is_integrity_failure(
    async_uow_factory: Any,
    route_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    async with (
        _source_chain(
            database=route_database,
            async_uow_factory=async_uow_factory,
            route_clock=route_clock,
            catalog=catalog,
            budget_evidence=budget_evidence,
        ) as (first, first_ledger, first_receipt, first_store),
        _source_chain(
            database=route_database,
            async_uow_factory=async_uow_factory,
            route_clock=route_clock,
            catalog=catalog,
            budget_evidence=budget_evidence,
        ) as (second, second_ledger, _second_receipt, _second_store),
    ):
        assert first.subject_id != second.subject_id
        assert first.household_id != second.household_id
        assert first.turn_id != second.turn_id
        mixed_values = first_receipt.model_dump(mode="python")
        mixed_values.update(
            {
                "route_authorization_ids": (
                    first.route_authorization_id,
                    second.route_authorization_id,
                ),
                "budget_reservation_ids": (
                    first.budget_reservation_id,
                    second.budget_reservation_id,
                ),
                "budget_settlement_ids": (first_ledger.id, second_ledger.id),
                "mode": "experimental_multi_pass",
                "pass_count": 2,
            }
        )
        mixed_receipt = type(first_receipt).model_validate(mixed_values)
        await _mutate_one(
            async_uow_factory,
            "UPDATE runtime_settings SET value_json=? WHERE key=?",
            (
                canonical_bytes(mixed_receipt).decode("utf-8"),
                first_store.key_for_turn(first.turn_id),
            ),
        )
        assert UNRELATED_PROFILE_ID not in {first.subject_id, second.subject_id}

        await _assert_pending_without_mutation(
            async_uow_factory=async_uow_factory,
            route_database=route_database,
            profile_id=UNRELATED_PROFILE_ID,
            reason="profile_search_receipt_integrity",
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("marker_corruption", ["missing", "wrong_expiry"])
async def test_receipt_referenced_route_requires_exact_marker(
    marker_corruption: str,
    async_uow_factory: Any,
    route_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    async with _source_chain(
        database=route_database,
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
    ) as (route, _ledger, _receipt, _store_instance):
        if marker_corruption == "missing":
            await _delete_marker(async_uow_factory, route)
        else:
            await _mutate_one(
                async_uow_factory,
                "UPDATE idempotency_receipts SET expires_at=? "
                "WHERE operation='search.route.consume' AND scope=? AND idempotency_key=?",
                (
                    utc_storage(route.expires_at + timedelta(seconds=1)),
                    str(route.route_authorization_id),
                    str(route.attempt_id),
                ),
            )
        assert route.subject_id != UNRELATED_PROFILE_ID

        await _assert_pending_without_mutation(
            async_uow_factory=async_uow_factory,
            route_database=route_database,
            profile_id=UNRELATED_PROFILE_ID,
            reason="profile_search_receipt_integrity",
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("expired", [False, True])
async def test_orphan_consume_marker_is_unassignable_regardless_of_expiry(
    expired: bool,
    async_uow_factory: Any,
    route_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    async with _source_chain(
        database=route_database,
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
    ) as (route, _ledger, _receipt, store):
        await _delete_route(async_uow_factory, route)
        await _delete_receipt(async_uow_factory, store, route)
        if expired:
            await _mutate_one(
                async_uow_factory,
                "UPDATE idempotency_receipts SET expires_at=? "
                "WHERE operation='search.route.consume' AND scope=? AND idempotency_key=?",
                (
                    utc_storage(route_clock.now() - timedelta(seconds=1)),
                    str(route.route_authorization_id),
                    str(route.attempt_id),
                ),
            )
        assert route.subject_id != UNRELATED_PROFILE_ID

        await _assert_pending_without_mutation(
            async_uow_factory=async_uow_factory,
            route_database=route_database,
            profile_id=UNRELATED_PROFILE_ID,
            reason="profile_search_consumption_orphan_unassignable",
        )


@pytest.mark.asyncio
async def test_complete_unrelated_graph_passes_and_preserves_exact_source_bytes(
    async_uow_factory: Any,
    route_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
) -> None:
    async with _source_chain(
        database=route_database,
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
    ) as (route, _ledger, _receipt, _store_instance):
        assert route.subject_id != UNRELATED_PROFILE_ID
        before = await _source_snapshot(async_uow_factory)
        assert all(before[name] for name in before)

        await _require_integrity_with_read_only_trace(
            async_uow_factory=async_uow_factory,
            route_database=route_database,
            profile_id=UNRELATED_PROFILE_ID,
        )

        assert await _source_snapshot(async_uow_factory) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("call_mismatch", (False, True))
async def test_bound_search_call_without_marker_or_receipt_still_requires_integrity(
    async_uow_factory: Any,
    route_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    call_mismatch: bool,
) -> None:
    async with _source_chain(
        database=route_database,
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
    ) as (route, _ledger, _receipt, store):
        await _delete_marker(async_uow_factory, route)
        await _delete_receipt(async_uow_factory, store, route)
        if call_mismatch:
            values = route.model_dump(mode="python")
            values["request_id"] = uuid4()
            mismatched_route = type(route).model_validate(values)
            await _mutate_one(
                async_uow_factory,
                "UPDATE runtime_settings SET value_json=? WHERE key=?",
                (canonical_bytes(mismatched_route).decode(), _route_key(route)),
            )
        await _assert_pending_without_mutation(
            async_uow_factory=async_uow_factory,
            route_database=route_database,
            profile_id=UNRELATED_PROFILE_ID,
            reason="profile_search_receipt_integrity",
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("target_profile", (True, False))
async def test_genuine_unconsumed_route_is_retained_only_for_its_target(
    async_uow_factory: Any,
    route_database: Any,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
    target_profile: bool,
) -> None:
    async with _source_chain(
        database=route_database,
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
        stage="unconsumed",
    ) as (route, ledger, receipt, store):
        assert ledger is None and receipt is None
        assert await store.load_for_turn(route.turn_id) is None
        before = await _source_snapshot(async_uow_factory)
        assert len(before["runtime_settings"]) == 1
        assert len(before["budget_reservations"]) == 1
        assert dict(before["budget_reservations"][0])["state"] == "reserved"
        assert before["consume_markers"] == ()
        assert before["provider_calls"] == ()
        assert before["cost_ledger"] == ()
        assert route.subject_id != UNRELATED_PROFILE_ID
        if target_profile:
            await _assert_pending_without_mutation(
                async_uow_factory=async_uow_factory,
                route_database=route_database,
                profile_id=route.subject_id,
                reason="profile_search_evidence_retained",
            )
        else:
            await _require_integrity_with_read_only_trace(
                async_uow_factory=async_uow_factory,
                route_database=route_database,
                profile_id=UNRELATED_PROFILE_ID,
            )
        assert await _source_snapshot(async_uow_factory) == before
