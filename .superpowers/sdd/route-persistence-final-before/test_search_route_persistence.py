from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.status_writes import _SourceIds
from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.search_route_persistence_capture_probe import run_capture_child
from tests.fixtures.search_status_owned import _cursor
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
__all__ = ["database", "route_clock", "Db", "Uow", "route"]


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
        if sql.startswith(
            "SELECT id,operation,scope,idempotency_key,state,expires_at FROM idempotency_receipts"
        ):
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
                        marker[0],
                        marker[1],
                        marker[2],
                        "consumed",
                        utc_storage(route().expires_at),
                    )
                    for index, marker in enumerate(matches)
                ]
            )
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
        if sql.startswith(
            "DELETE FROM idempotency_receipts WHERE id=? AND operation=? "
            "AND scope=? AND idempotency_key=? AND state=? AND expires_at=?"
        ):
            marker_id, operation, scope, idempotency_key, state, expires_at = params
            marker = (str(operation), str(scope), str(idempotency_key))
            matches = sorted(
                item
                for item in self.idempotency
                if item[0] == "search.route.consume" and item[1] == str(scope)
            )
            expected_id = None
            for index, item in enumerate(matches):
                if item == marker:
                    expected_id = str(UUID(int=90_000 + index))
                    break
            if (
                marker not in self.idempotency
                or marker_id != expected_id
                or operation != "search.route.consume"
                or state != "consumed"
                or expires_at != utc_storage(route().expires_at)
            ):
                return Result(rowcount=0)
            self.idempotency.remove(marker)
            return Result()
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
async def test_route_attempt_survives_read_reopen_and_drives_real_consume(
    database, route_clock, catalog, budget_evidence
):
    # Full process restart/lifecycle recovery remains a separate required gate.
    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        authorized_route,
        adapter,
        signals,
    ):
        repo = SqlSearchRouteAuthorizations()
        restored = await adapter._resume_issued(handoff=owner.handoff, record=owner.record)
        assert restored == authorized_route
        async with database.factory() as original:
            persisted = await repo.require_issued_in_uow(
                original, authorized_route.route_authorization_id
            )
            assert persisted == authorized_route
            consumed = await repo.consume_once_in_uow(
                original, authorized_route.route_authorization_id, route_clock.now()
            )
            assert consumed.attempt_id == authorized_route.attempt_id
            await original.commit()
        async with database.factory() as original:
            assert (
                await repo.require_issued_in_uow(original, authorized_route.route_authorization_id)
                == authorized_route
            )
            with pytest.raises(PermissionError, match="search_route_authorization_consumed"):
                await repo.consume_once_in_uow(
                    original, authorized_route.route_authorization_id, route_clock.now()
                )

            def read(tx):
                assert tx.exec_driver_sql(
                    "SELECT version,updated_at FROM runtime_settings WHERE key=?",
                    (repo._key(authorized_route.route_authorization_id),),
                ).one() == (1, utc_storage(authorized_route.issued_at))
                assert (
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM provider_calls WHERE attempt_id=?",
                        (str(authorized_route.attempt_id),),
                    ).scalar_one()
                    == 1
                )

            await original.run_sync(read)


async def _lifecycle_baseline(database, owner, route):
    key, revision, phase, validation, complete, sources = _cursor(owner)
    assert (revision, phase, validation, complete) == (3, "reserved", False, False)
    assert sources == _SourceIds(
        reservation_id=route.budget_reservation_id,
        route_authorization_id=route.route_authorization_id,
    )

    def read(tx):
        current = (
            tx.exec_driver_sql(
                "SELECT * FROM search_status_current WHERE household_id=?",
                (route.household_id.bytes,),
            )
            .mappings()
            .one()
        )
        household = (
            tx.exec_driver_sql(
                "SELECT * FROM search_status_household WHERE household_id=?",
                (route.household_id.bytes,),
            )
            .mappings()
            .one()
        )
        selected = owner.repository.select_in_uow(tx, household_id=route.household_id)
        assert selected is not None
        assert selected.operation_key == key and selected.revision == 3
        assert selected.phase == "reserved" and selected.validation_entered is False
        assert selected.route_authorization_id == route.route_authorization_id
        assert selected.reservation_id == route.budget_reservation_id
        assert current["cleanup_complete"] == 0
        # Return only native-safe primitives, not SQLAlchemy row objects.
        return (
            tuple(current.items()),
            tuple(household.items()),
            None if selected.provider_call_id is None else selected.provider_call_id.bytes,
            None if selected.cost_ledger_id is None else selected.cost_ledger_id.bytes,
        )

    async with database.factory() as original:
        current, household, call_id, ledger_id = await original.run_sync(read)
    return key, dict(current), dict(household), call_id, ledger_id


def _cleanup_completion_state(slot, cleanup):
    return (
        slot.causes,
        slot.cause_generation,
        slot.acknowledged_cause_generation,
        frozenset(cleanup.causes),
        cleanup.cause_generation,
        cleanup.acknowledged_cause_generation,
        tuple(cleanup.scopes.items()),
        frozenset(cleanup.applied_scopes),
        slot.retired,
        slot.finish_permit,
        slot.finish_attempted,
    )


async def _close_through_actual_cleanup(
    database,
    owner,
    route,
    route_clock,
    monkeypatch,
    *,
    removed_sources=None,
    wrong_owner=False,
    capture_evidence=None,
):
    handoff, record = owner.handoff, owner.record
    slot = record.status
    assert slot is not None and slot.cursor is not None
    before_cursor = _cursor(owner)
    lifecycle = SearchRouteTurnLifecycle(
        uow_factory=database.factory,
        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
        clock=route_clock.now,
    )
    owned_close = getattr(lifecycle, "close_owned_turn", None)
    assert callable(owned_close), "mandatory owned route lifecycle is missing"

    network_calls = []

    class NoNetwork:
        async def resolve(self, hostname, port):
            network_calls.append(("resolve", hostname, port))
            raise AssertionError("lifecycle cleanup must not resolve a public source")

        async def head(self, *args, **kwargs):
            network_calls.append(("head",))
            raise AssertionError("lifecycle cleanup must not issue a network request")

    network = NoNetwork()
    citations = InMemoryCitationRegistryManager(
        source_gate=SourceGate(network), head_transport=network, clock=route_clock
    )
    citations.registry_for(
        session_id=route.session_id,
        turn_id=route.turn_id,
        provider_review_version=route.provider_review_version,
        policy_version=route.policy_version,
    )
    handoff.routes = lifecycle
    handoff.citations = citations
    native_factory = handoff._uow_factory
    originals, allocation_tasks, returns = [], [], []

    def observe_original():
        assert asyncio.current_task() is cleanup.owner
        original = native_factory()
        assert type(original) is AsyncUnitOfWork
        assert original.transaction_outcome is None
        assert original.terminal_release_complete is False
        originals.append(original)
        allocation_tasks.append(asyncio.current_task())
        return original

    async def observe_owned(handoff, record, cleanup, *, reason):
        assert handoff is owner.handoff and record is owner.record
        assert cleanup is record.cleanup
        assert asyncio.current_task() is cleanup.owner
        assert handoff.routes is lifecycle and reason == "cancel"
        before = _cleanup_completion_state(slot, cleanup)
        await owned_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
        # No await occurs between method return and these observations. Outer
        # _clean may apply its scope later; route removal must not do that.
        assert _cleanup_completion_state(slot, cleanup) == before
        assert slot.acknowledged_cause_generation == 0
        assert cleanup.acknowledged_cause_generation == 0
        assert cleanup.applied_scopes == set()
        assert not slot.retired and slot.finish_permit is None
        assert not slot.finish_attempted
        assert len(originals) == 1
        returned_outcome = originals[0].transaction_outcome
        assert returned_outcome is not None and returned_outcome.state == "committed"
        assert returned_outcome.exit_complete is True
        assert originals[0].terminal_release_complete is True
        assert originals[0]._task_owner is None and originals[0]._sync is None
        expected = (
            (
                before_cursor[0],
                4,
                "closing",
                False,
                False,
                removed_sources,
            )
            if removed_sources is not None
            else before_cursor
        )
        assert _cursor(owner) == expected
        returns.append(_cursor(owner))

    monkeypatch.setattr(handoff, "_uow_factory", observe_original)
    monkeypatch.setattr(lifecycle, "close_owned_turn", observe_owned)
    cleanup = handoff._request(record, "cancel")
    assert cleanup.owner is not None and cleanup.owner is not asyncio.current_task()
    primary = asyncio.CancelledError("original search body cancellation")
    producer_handoff_started = False
    if capture_evidence is not None:
        capture_evidence["cleanup_evidence"] = dict(
            cleanup=cleanup,
            cleanup_owner=cleanup.owner,
            cleanup_settlement=cleanup.settlement,
            primary=primary,
            lifecycle=lifecycle,
            citations=citations,
            native_factory=native_factory,
            lifecycle_originals=originals,
            allocation_tasks=allocation_tasks,
            returns=returns,
            network_calls=network_calls,
            before_cursor=before_cursor,
            removed_sources=removed_sources,
            wrong_owner=wrong_owner,
        )
    try:
        if wrong_owner:
            with pytest.raises(PermissionError, match="^search_cleanup_owner$"):
                await owned_close(handoff=handoff, record=record, cleanup=cleanup, reason="cancel")
            assert originals == [] and returns == []
            assert _cursor(owner) == before_cursor
        with pytest.raises(asyncio.CancelledError) as raised:
            try:
                raise primary
            except asyncio.CancelledError as error:
                producer_handoff_started = True
                await handoff.failed(record, error)
                raise
        assert raised.value is primary
        assert getattr(primary, "__notes__", ()) == [
            "additional search cleanup failure: PermissionError"
        ]
        assert cleanup.owner.done() and not cleanup.owner.cancelled()
        assert cleanup.settlement.done()
        result = cleanup.settlement.result()
        assert result is cleanup.owner.result()
        assert type(result.error) is PermissionError
        assert str(result.error) == "search_status_pending_recovery"
        assert len(returns) == len(originals) == 1
        assert allocation_tasks == [cleanup.owner]
        outcome = originals[0].transaction_outcome
        assert outcome is not None and type(outcome.transaction_id) is UUID
        assert outcome.transaction_id.int != 0
        assert outcome.state == "committed" and outcome.exit_complete is True
        assert originals[0].terminal_release_complete is True
        assert originals[0]._task_owner is None and originals[0]._sync is None
        assert not originals[0]._owns_lock and not originals[0]._owner_claimed
        assert cleanup.cause_generation == slot.cause_generation == 1
        assert cleanup.acknowledged_cause_generation == slot.acknowledged_cause_generation == 0
        assert record.lease is None and record.cleanup is None
        assert record.closing and not slot.retired and slot.finish_permit is None
        assert slot.cursor is not None and slot.cursor.cleanup_complete is False
        assert handoff.finish(record, "CLOSED") is None
        assert network_calls == []
    finally:
        # Only an assertion before the first failed() invocation may hand the
        # producer off here. A prior failed() may retain unresolved ownership;
        # never suspend twice or manufacture another cleanup/recovery owner.
        if not producer_handoff_started and record.lease is not None:
            producer_handoff_started = True
            await handoff.failed(record, primary)
        assert cleanup.owner.done(), "actual cleanup owner must be joined before fixture exit"
    if capture_evidence is not None:
        capture_evidence["cleanup_evidence"].update(
            result=result,
            error=result.error,
            outcome=originals[0].transaction_outcome,
            primary_notes=tuple(getattr(primary, "__notes__", ())),
        )
        capture_evidence["cleanup_evidence"]["helper_complete"] = True


@pytest.mark.asyncio
@pytest.mark.parametrize("consumed", (False, True))
async def test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(
    database, route_clock, catalog, budget_evidence, consumed, monkeypatch
):
    await _run_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(
        database, route_clock, catalog, budget_evidence, consumed, monkeypatch
    )


async def _run_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(
    database,
    route_clock,
    catalog,
    budget_evidence,
    consumed,
    monkeypatch,
    *,
    capture_evidence=None,
):
    async with _real_route(
        database, route_clock, catalog, budget_evidence, capture_evidence=capture_evidence
    ) as (
        owner,
        authorized_route,
        adapter,
        signals,
    ):
        repo = SqlSearchRouteAuthorizations()
        unrelated = ("unrelated.fixture", str(uuid4()), str(uuid4()))
        async with database.factory() as original:
            if consumed:
                await repo.consume_once_in_uow(
                    original, authorized_route.route_authorization_id, route_clock.now()
                )

            def unrelated_marker(tx):
                now = utc_storage(route_clock.now())
                tx.exec_driver_sql(
                    "INSERT INTO idempotency_receipts(id,operation,scope,idempotency_key,state,"
                    "first_seen_at,last_seen_at,expires_at) VALUES(?,?,?,?,'consumed',?,?,?)",
                    (str(uuid4()), *unrelated, now, now, utc_storage(authorized_route.expires_at)),
                )

            await original.run_sync(unrelated_marker)
            await original.commit()
        key, before_current, before_household, call_id, ledger_id = await _lifecycle_baseline(
            database, owner, authorized_route
        )
        assert (call_id is not None) is consumed
        assert ledger_id is None
        removed_sources = _SourceIds(
            reservation_id=authorized_route.budget_reservation_id,
            provider_call_id=None if call_id is None else UUID(bytes=call_id),
            cost_ledger_id=None if ledger_id is None else UUID(bytes=ledger_id),
        )
        await _close_through_actual_cleanup(
            database,
            owner,
            authorized_route,
            route_clock,
            monkeypatch,
            removed_sources=removed_sources,
            wrong_owner=not consumed,
            capture_evidence=capture_evidence,
        )
        assert signals == ["search_route_revocation"]
        async with database.factory() as original:
            events = await SearchRouteRevocationOutbox().pending_in_uow(original)
            assert len(events) == 1 and events[0].subject_id == authorized_route.subject_id
            assert events[0].purpose == "web_search"
            assert events[0].revoked_route_authorization_ids == (
                authorized_route.route_authorization_id,
            )

            def read(tx):
                assert (
                    tx.exec_driver_sql(
                        "SELECT 1 FROM runtime_settings WHERE key=?",
                        (repo._key(authorized_route.route_authorization_id),),
                    ).fetchone()
                    is None
                )
                assert tx.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(authorized_route.budget_reservation_id),),
                ).one() == ("released", "finished")
                assert (
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM idempotency_receipts "
                        "WHERE operation='search.route.consume' AND scope=? AND idempotency_key=?",
                        (
                            str(authorized_route.route_authorization_id),
                            str(authorized_route.attempt_id),
                        ),
                    ).scalar_one()
                    == 0
                )
                assert (
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM idempotency_receipts "
                        "WHERE operation=? AND scope=? AND idempotency_key=?",
                        unrelated,
                    ).scalar_one()
                    == 1
                )
                if consumed:
                    assert tx.exec_driver_sql(
                        "SELECT outcome,transport_phase FROM provider_calls WHERE attempt_id=?",
                        (str(authorized_route.attempt_id),),
                    ).one() == ("cancelled", "finished")
                else:
                    assert (
                        tx.exec_driver_sql(
                            "SELECT count(*) FROM provider_calls WHERE attempt_id=?",
                            (str(authorized_route.attempt_id),),
                        ).scalar_one()
                        == 0
                    )
                assert (
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM search_status_route_index "
                        "WHERE route_authorization_id=?",
                        (authorized_route.route_authorization_id.bytes,),
                    ).scalar_one()
                    == 0
                )
                current = dict(
                    tx.exec_driver_sql(
                        "SELECT * FROM search_status_current WHERE household_id=?",
                        (authorized_route.household_id.bytes,),
                    )
                    .mappings()
                    .one()
                )
                expected = dict(before_current)
                expected.update(
                    revision=4,
                    phase="closing",
                    route_authorization_id=None,
                    transitioned_at=utc_storage(route_clock.now()),
                )
                assert current == expected
                assert current["reservation_id"] == authorized_route.budget_reservation_id.bytes
                assert current["context_session_id"] == authorized_route.session_id.bytes
                assert current["validation_entered"] == current["cleanup_complete"] == 0
                assert (
                    dict(
                        tx.exec_driver_sql(
                            "SELECT * FROM search_status_household WHERE household_id=?",
                            (authorized_route.household_id.bytes,),
                        )
                        .mappings()
                        .one()
                    )
                    == before_household
                )
                # Exercise the strict surviving-current/accounting proof; do
                # not substitute raw row reads or catch a source-proof failure.
                selected = owner.repository.select_in_uow(
                    tx, household_id=authorized_route.household_id
                )
                assert selected is not None
                assert selected.operation_key == key and selected.revision == 4
                assert selected.phase == "closing" and selected.validation_entered is False
                assert selected.route_authorization_id is None
                assert selected.reservation_id == authorized_route.budget_reservation_id
                assert selected.provider_call_id == removed_sources.provider_call_id
                assert selected.cost_ledger_id == removed_sources.cost_ledger_id
                assert selected.turn_id == authorized_route.turn_id
                assert selected.search_receipt_id is None

            await original.run_sync(read)
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                owner=owner,
                record=owner.record,
                slot=owner.record.status,
                route=authorized_route,
                body_cursor=owner.record.status.cursor,
                body_phase=owner.record.phase,
                key=key,
                before_current=before_current,
                before_household=before_household,
                call_id=call_id,
                ledger_id=ledger_id,
                events=events,
                signals=signals,
                consumed=consumed,
                unrelated=unrelated,
                removed_sources=removed_sources,
            )
            capture_evidence["body_complete"] = True


@pytest.mark.asyncio
async def test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(
    database, route_clock, catalog, budget_evidence, monkeypatch
):
    await _run_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(
        database, route_clock, catalog, budget_evidence, monkeypatch
    )


async def _run_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(
    database,
    route_clock,
    catalog,
    budget_evidence,
    monkeypatch,
    *,
    capture_evidence=None,
):
    async with _real_route(
        database, route_clock, catalog, budget_evidence, capture_evidence=capture_evidence
    ) as (
        owner,
        authorized_route,
        adapter,
        signals,
    ):
        repo = SqlSearchRouteAuthorizations()
        async with database.factory() as original:
            await repo.consume_once_in_uow(
                original, authorized_route.route_authorization_id, route_clock.now()
            )
            await original.commit()
        await owner.guard.mark_sent(
            authorized_route.budget_reservation_id, authorized_route.attempt_id
        )
        key, before_current, before_household, call_id, ledger_id = await _lifecycle_baseline(
            database, owner, authorized_route
        )
        assert call_id is not None and ledger_id is None
        before = dict(await _snapshot(database))
        await _close_through_actual_cleanup(
            database,
            owner,
            authorized_route,
            route_clock,
            monkeypatch,
            capture_evidence=capture_evidence,
        )
        assert signals == ["search_route_revocation"]
        async with database.factory() as original:
            events = await SearchRouteRevocationOutbox().pending_in_uow(original)
            assert len(events) == 1 and events[0].subject_id == authorized_route.subject_id
            assert events[0].purpose == "web_search"
            assert events[0].revoked_route_authorization_ids == ()
            assert (
                await repo.require_issued_in_uow(original, authorized_route.route_authorization_id)
                == authorized_route
            )

            def read(tx):
                assert tx.exec_driver_sql(
                    "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
                    (str(authorized_route.budget_reservation_id),),
                ).one() == ("sent", "marked_sent")
                assert (
                    tx.exec_driver_sql(
                        "SELECT count(*) FROM search_status_route_index "
                        "WHERE route_authorization_id=?",
                        (authorized_route.route_authorization_id.bytes,),
                    ).scalar_one()
                    == 1
                )
                assert (
                    dict(
                        tx.exec_driver_sql(
                            "SELECT * FROM search_status_current WHERE household_id=?",
                            (authorized_route.household_id.bytes,),
                        )
                        .mappings()
                        .one()
                    )
                    == before_current
                )
                assert (
                    dict(
                        tx.exec_driver_sql(
                            "SELECT * FROM search_status_household WHERE household_id=?",
                            (authorized_route.household_id.bytes,),
                        )
                        .mappings()
                        .one()
                    )
                    == before_household
                )
                selected = owner.repository.select_in_uow(
                    tx, household_id=authorized_route.household_id
                )
                assert selected is not None
                assert selected.operation_key == key and selected.revision == 3
                assert selected.phase == "reserved" and selected.validation_entered is False
                assert selected.route_authorization_id == authorized_route.route_authorization_id
                assert selected.reservation_id == authorized_route.budget_reservation_id
                assert selected.provider_call_id == UUID(bytes=call_id)
                assert selected.cost_ledger_id is None
                assert selected.search_receipt_id is None

            await original.run_sync(read)
        after = dict(await _snapshot(database))
        outbox_key = SearchRouteRevocationOutbox._key(events[0].event_id)
        added = tuple(row for row in after["runtime_settings"] if row[0] == outbox_key)
        assert len(added) == 1
        after["runtime_settings"] = tuple(
            row for row in after["runtime_settings"] if row[0] != outbox_key
        )
        assert after == before
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                owner=owner,
                record=owner.record,
                slot=owner.record.status,
                route=authorized_route,
                body_cursor=owner.record.status.cursor,
                body_phase=owner.record.phase,
                key=key,
                before_current=before_current,
                before_household=before_household,
                call_id=call_id,
                ledger_id=ledger_id,
                events=events,
                signals=signals,
                before=before,
                after=after,
            )
            capture_evidence["body_complete"] = True


@pytest.mark.asyncio
async def test_route_persistence_capture_representative_unsent(tmp_path):
    run_capture_child(tmp_path, "unsent_unconsumed")


@pytest.mark.asyncio
async def test_persist_rejects_route_budget_attempt_mismatch(
    database, route_clock, catalog, budget_evidence
):
    from tests.fixtures.search_status_owned import _owner
    from tests.integration.search.test_search_status_route_writes import (
        _adapter,
        _changed,
        _persist,
        _reserved_route,
        _seal,
        _snapshot,
    )

    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        original_route = await _reserved_route(database, owner)
        authorized_route = _changed(original_route, attempt_id=uuid4())
        permit = _seal(owner, authorized_route)
        adapter, originals = _adapter(database, owner)
        before = await _snapshot(database)
        with pytest.raises(PermissionError, match="search_route_budget_attempt_mismatch"):
            await _persist(adapter, owner, authorized_route, permit)
        assert originals[0].transaction_outcome.state == "rolled_back"
        assert originals[0].transaction_outcome.exit_complete
        assert await _snapshot(database) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", ("naive", "expired"))
async def test_consume_rejects_invalid_time_before_real_mutation(
    database, route_clock, catalog, budget_evidence, invalid
):
    from tests.integration.search.test_search_status_route_writes import _snapshot

    async with _real_route(database, route_clock, catalog, budget_evidence) as (
        owner,
        authorized_route,
        adapter,
        signals,
    ):
        before = await _snapshot(database)
        now = (
            authorized_route.issued_at.replace(tzinfo=None)
            if invalid == "naive"
            else authorized_route.expires_at
        )
        error, reason = (
            (TypeError, "timezone-aware")
            if invalid == "naive"
            else (PermissionError, "expired_search_route_authorization")
        )
        async with database.factory() as original:
            with pytest.raises(error, match=reason):
                await SqlSearchRouteAuthorizations().consume_once_in_uow(
                    original, authorized_route.route_authorization_id, now
                )
        assert await _snapshot(database) == before


@asynccontextmanager
async def _real_route(database, route_clock, catalog, budget_evidence, *, capture_evidence=None):
    from tests.fixtures.search_status_owned import _owner
    from tests.integration.search.test_search_status_route_writes import (
        _adapter,
        _assert_bound,
        _persist,
        _reserved_route,
        _seal,
    )

    signals = []

    class SignalSink:
        def offer_nowait(self):
            signals.append("search_route_revocation")

    database.factory.register_commit_signal("search_route_revocation", SignalSink())
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        authorized_route = await _reserved_route(database, owner)
        permit = _seal(owner, authorized_route)
        adapter, originals = _adapter(database, owner)
        try:
            await _persist(adapter, owner, authorized_route, permit)
            await _assert_bound(database, owner, authorized_route, permit)
            if capture_evidence is not None:
                capture_evidence["route_fixture"] = dict(
                    owner=owner,
                    route=authorized_route,
                    adapter=adapter,
                    signals=signals,
                    adapter_originals=originals,
                    owner_originals=owner.originals,
                )
            yield owner, authorized_route, adapter, signals
        finally:
            for original in (*originals, *owner.originals):
                await original.aclose()
