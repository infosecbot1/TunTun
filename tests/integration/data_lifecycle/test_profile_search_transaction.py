from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.budget import (
    BudgetReservationRequest,
    BudgetSettlementRequest,
    WebSearchUsageUnits,
)
from tuntun_contracts.search import SearchAnswer, SearchRouteAuthorization
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    SqlProfileDataDestroyer,
    SqlProfileDeletionJobRepository,
)
from tuntun_core.bootstrap.container import build_task1_identity_container
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import build_test_task1_accounting_factory
from tests.integration.data_lifecycle.test_export_delete import (
    NOW,
    _insert_lifecycle_household,
    _insert_lifecycle_subject,
    _MutableClock,
    _profile_approval_closures,
    _profile_delete_command_for,
    _task1_test_keys,
)
from tests.integration.search.test_search_receipts import _draft, _store
from tests.integration.search.test_search_route_persistence import route as route_fixture
from tests.integration.storage.conftest import migrated_database as migrated_database


def _complete_rows(db: Any, statement: str, parameters: tuple[object, ...] = ()) -> tuple:
    return tuple(
        tuple((str(key), row[key]) for key in row)
        for row in db.exec_driver_sql(statement, parameters).mappings().all()
    )


async def _authentic_search_chain(
    *,
    factory: Any,
    clock: _MutableClock,
    guard: Any,
    budget_evidence: Any,
    household_id: UUID,
    subject_id: UUID,
    transport_phase: str,
    decision_code: str | None,
    turn_id: UUID | None = None,
    record_receipt: bool = True,
) -> SimpleNamespace:
    now = clock.now()
    request_id, attempt_id = uuid4(), uuid4()
    turn_id = turn_id or uuid4()
    reservation = await guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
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
            month_key=singapore_month_key(now),
        )
    )
    assert reservation.outcome in {"allow", "allow_soft_warning"}

    values = route_fixture().model_dump(mode="python")
    values.update(
        route_authorization_id=uuid4(),
        request_id=request_id,
        attempt_id=attempt_id,
        household_id=household_id,
        subject_id=subject_id,
        session_id=uuid4(),
        turn_id=turn_id,
        consent_receipt_id=uuid4(),
        budget_reservation_id=reservation.reservation_id,
        idempotency_key=uuid4(),
        pricing_version=reservation.pricing_version,
        issued_at=now,
        expires_at=now + timedelta(seconds=30),
    )
    route = SearchRouteAuthorization.model_validate(values)
    routes = SqlSearchRouteAuthorizations()
    async with factory() as uow:
        await routes.persist_issued_in_uow(uow, route)
        _, claim = await routes.consume_for_adapter_in_uow(
            uow,
            route.route_authorization_id,
            now,
        )
        await uow.commit()

    if transport_phase != "claim_begun":
        await guard.mark_sent(route.budget_reservation_id, route.attempt_id)
    calls = ProviderCallRepository(
        factory,
        clock,
        RedactionReceiptRepository(factory, clock),
        evidence=budget_evidence,
    )
    if transport_phase == "network_invocation_starting" or decision_code is not None:
        await calls.mark_network_invocation_starting(claim.provider_call_id)

    receipt = None
    store = _store(factory, clock, budget_evidence)
    if decision_code is not None:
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
            provider_response_identifier=f"profile-search-{claim.provider_call_id}",
        )
        await calls.finish(claim.provider_call_id, "succeeded", route, usage_receipt)
        await guard.settle(
            BudgetSettlementRequest(
                reservation_id=route.budget_reservation_id,
                attempt_id=route.attempt_id,
            )
        )
        draft = _draft(route)
        if decision_code == "no_accepted_public_sources":
            draft = replace(
                draft,
                excerpts=(),
                answer=SearchAnswer(
                    schema_version="1.0",
                    answer_text="No accepted public sources were available.",
                    citation_ids=(),
                ),
                decision_code=decision_code,
            )
        if record_receipt:
            receipt = await store.record(draft)

    return SimpleNamespace(
        route=route,
        claim=claim,
        receipt=receipt,
        receipt_key=store.key_for_turn(route.turn_id),
    )


def _seed_owner_profile(engine: Any, household_id: UUID, profile_id: UUID) -> None:
    with engine.begin() as connection:
        _insert_lifecycle_household(
            connection,
            household_id=household_id,
            speaker_subject_id=profile_id,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="owner",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(profile_id), utc_storage(NOW)),
        )


async def _profile_case(
    *,
    migrated_database: Any,
    decision_code: str | None,
    transport_phase: str,
) -> SimpleNamespace:
    clock = _MutableClock(NOW)
    keys = _task1_test_keys()
    factory, guard = build_test_task1_accounting_factory(
        migrated_database.engine,
        clock,
        keys,
    )
    try:
        budget_evidence = BudgetEvidenceService(
            keys.receipt.root_key,
            keys.receipt.key_id,
            clock,
        )
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=guard,
            action_authorities_installed=True,
        )
        profile_id, household_id = uuid4(), uuid4()
        target = await _authentic_search_chain(
            factory=factory,
            clock=clock,
            guard=guard,
            budget_evidence=budget_evidence,
            household_id=household_id,
            subject_id=profile_id,
            transport_phase=transport_phase,
            decision_code=decision_code,
        )
        unrelated = await _authentic_search_chain(
            factory=factory,
            clock=clock,
            guard=guard,
            budget_evidence=budget_evidence,
            household_id=uuid4(),
            subject_id=uuid4(),
            transport_phase="network_invocation_starting",
            decision_code="answered_with_citations",
        )
        _seed_owner_profile(migrated_database.engine, household_id, profile_id)
        command, auth = _profile_delete_command_for(
            profile_id=profile_id,
            household_id=household_id,
            actor_id=profile_id,
        )
        await SqlProfileDeletionJobRepository(factory, clock).begin_or_resume(command, auth)
        destroyer = SqlProfileDataDestroyer(
            factory,
            clock,
            closures=_profile_approval_closures(keys),
            subject_revocations=identity.subject_revocation_cascade,
            budget_guard=guard,
        )
        return SimpleNamespace(
            factory=factory,
            guard=guard,
            identity=identity,
            profile_id=profile_id,
            household_id=household_id,
            command=command,
            auth=auth,
            destroyer=destroyer,
            target=target,
            unrelated=unrelated,
        )
    except BaseException:
        await factory.aclose()
        raise


async def _chain_snapshot(factory: Any, chain: SimpleNamespace) -> dict[str, tuple]:
    route = chain.route
    route_key = f"search.route.authorization.{route.route_authorization_id}"

    def read(db: Any) -> dict[str, tuple]:
        return {
            "route": _complete_rows(
                db,
                "SELECT * FROM runtime_settings WHERE key=?",
                (route_key,),
            ),
            "receipt": _complete_rows(
                db,
                "SELECT * FROM runtime_settings WHERE key=?",
                (chain.receipt_key,),
            ),
            "marker": _complete_rows(
                db,
                "SELECT * FROM idempotency_receipts "
                "WHERE operation='search.route.consume' AND scope=? ORDER BY id",
                (str(route.route_authorization_id),),
            ),
            "call": _complete_rows(
                db,
                "SELECT * FROM provider_calls WHERE id=?",
                (str(chain.claim.provider_call_id),),
            ),
            "reservation": _complete_rows(
                db,
                "SELECT * FROM budget_reservations WHERE id=?",
                (str(route.budget_reservation_id),),
            ),
            "ledger": _complete_rows(
                db,
                "SELECT * FROM cost_ledger WHERE reservation_id=? ORDER BY id",
                (str(route.budget_reservation_id),),
            ),
        }

    async with factory() as uow:
        snapshot = await uow.run_sync(read)
        await uow.rollback()
    return snapshot


async def _full_snapshot(factory: Any) -> dict[str, tuple]:
    statements = {
        "households": "SELECT * FROM households ORDER BY id",
        "sessions": "SELECT * FROM sessions ORDER BY id",
        "subjects": "SELECT * FROM subjects ORDER BY id",
        "owners": "SELECT * FROM current_owner_authority ORDER BY household_id",
        "settings": "SELECT * FROM runtime_settings ORDER BY key",
        "idempotency": "SELECT * FROM idempotency_receipts ORDER BY operation,scope,id",
        "calls": "SELECT * FROM provider_calls ORDER BY id",
        "reservations": "SELECT * FROM budget_reservations ORDER BY id",
        "ledger": "SELECT * FROM cost_ledger ORDER BY id",
        "revocations": "SELECT * FROM subject_revocation_outbox ORDER BY id",
        "effects": "SELECT * FROM subject_revocation_effects ORDER BY id",
    }

    def read(db: Any) -> dict[str, tuple]:
        return {name: _complete_rows(db, statement) for name, statement in statements.items()}

    async with factory() as uow:
        snapshot = await uow.run_sync(read)
        await uow.rollback()
    return snapshot


async def _profile_state(case: SimpleNamespace) -> tuple[tuple, tuple]:
    async with case.factory() as uow:
        state = await uow.run_sync(
            lambda db: (
                tuple(
                    db.exec_driver_sql(
                        "SELECT active,authority_generation,version,revoked_at "
                        "FROM subjects WHERE id=?",
                        (str(case.profile_id),),
                    ).one()
                ),
                tuple(
                    db.exec_driver_sql(
                        "SELECT state FROM idempotency_receipts "
                        "WHERE operation='profile.delete' AND scope=? AND idempotency_key=?",
                        (f"profile:{case.profile_id}", str(case.command.idempotency_key)),
                    ).one()
                ),
            )
        )
        await uow.rollback()
    return state


def _one(rows: tuple) -> dict[str, object]:
    assert len(rows) == 1
    return dict(rows[0])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "decision_code",
    ("answered_with_citations", "no_accepted_public_sources"),
)
async def test_profile_delete_removes_settled_search_source_atomically_and_replays(
    migrated_database,
    decision_code: str,
) -> None:
    case = await _profile_case(
        migrated_database=migrated_database,
        decision_code=decision_code,
        transport_phase="network_invocation_starting",
    )
    try:
        target_before = await _chain_snapshot(case.factory, case.target)
        unrelated_before = await _chain_snapshot(case.factory, case.unrelated)
        assert target_before["route"]
        assert target_before["receipt"]
        assert target_before["marker"]
        assert len(target_before["ledger"]) == 1

        tombstone = await case.destroyer.destroy_profile_data(
            case.profile_id,
            3,
            case.auth,
        )

        target_after = await _chain_snapshot(case.factory, case.target)
        assert target_after["route"] == ()
        assert target_after["receipt"] == ()
        assert target_after["marker"] == ()
        assert target_after["call"] == target_before["call"]
        assert target_after["reservation"] == target_before["reservation"]
        assert target_after["ledger"] == target_before["ledger"]
        assert await _chain_snapshot(case.factory, case.unrelated) == unrelated_before
        profile, job = await _profile_state(case)
        assert profile[:3] == (0, 2, 4)
        assert profile[3] == utc_storage(NOW)
        assert job == ("backup_reconciliation_pending",)

        committed = await _full_snapshot(case.factory)
        replay = await case.destroyer.destroy_profile_data(
            case.profile_id,
            3,
            case.auth,
        )
        assert replay == tombstone
        assert await _full_snapshot(case.factory) == committed
    finally:
        await case.factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("transport_phase", ("marked_sent", "network_invocation_starting"))
async def test_profile_delete_finalizes_inflight_search_before_source_removal_and_worker_drain(
    migrated_database,
    transport_phase: str,
) -> None:
    case = await _profile_case(
        migrated_database=migrated_database,
        decision_code=None,
        transport_phase=transport_phase,
    )
    try:
        target_before = await _chain_snapshot(case.factory, case.target)
        unrelated_before = await _chain_snapshot(case.factory, case.unrelated)
        assert target_before["route"]
        assert target_before["receipt"] == ()
        assert target_before["marker"]
        assert target_before["ledger"] == ()

        await case.destroyer.destroy_profile_data(case.profile_id, 3, case.auth)

        target_after = await _chain_snapshot(case.factory, case.target)
        reservation = _one(target_after["reservation"])
        call = _one(target_after["call"])
        ledger = _one(target_after["ledger"])
        assert target_after["route"] == ()
        assert target_after["receipt"] == ()
        assert target_after["marker"] == ()
        assert (call["outcome"], call["transport_phase"]) == ("ambiguous", "finished")
        assert (reservation["state"], reservation["transport_phase"]) == (
            "settled",
            "finished",
        )
        assert ledger["reserved_micros_sgd"] == reservation["reserved_micros_sgd"]
        assert ledger["charged_micros_sgd"] == reservation["charged_micros_sgd"]
        assert ledger["charged_micros_sgd"] == ledger["reserved_micros_sgd"]
        assert ledger["conservative_estimate_used"] == 1
        assert ledger["usage_json"] == "null"
        assert ledger["provider_usage_receipt_json"] is None
        assert await _chain_snapshot(case.factory, case.unrelated) == unrelated_before

        assert await case.identity.revocation_worker.run_one_periodic_drain() == 1
        assert await case.identity.revocation_worker.run_one_periodic_drain() == 0
        assert await _chain_snapshot(case.factory, case.target) == target_after
        assert await _chain_snapshot(case.factory, case.unrelated) == unrelated_before
    finally:
        await case.factory.aclose()


@pytest.mark.asyncio
async def test_profile_delete_ledger_insert_failure_rolls_back_every_source_and_profile_row(
    migrated_database,
) -> None:
    case = await _profile_case(
        migrated_database=migrated_database,
        decision_code=None,
        transport_phase="marked_sent",
    )
    trigger = f"test_profile_delete_ledger_ignore_{case.target.route.attempt_id.hex}"
    installed = False
    try:
        before = await _full_snapshot(case.factory)
        target_before = await _chain_snapshot(case.factory, case.target)
        unrelated_before = await _chain_snapshot(case.factory, case.unrelated)
        try:
            async with case.factory() as uow:
                created = await uow.run_sync(
                    lambda db: int(
                        db.exec_driver_sql(
                            f"CREATE TRIGGER {trigger} BEFORE INSERT ON cost_ledger "
                            "BEGIN SELECT RAISE(IGNORE); END"
                        ).rowcount
                    )
                )
                assert isinstance(created, int)
                await uow.commit()
            installed = True

            with pytest.raises(PermissionError, match="budget_ledger_insert_failed"):
                await case.destroyer.destroy_profile_data(case.profile_id, 3, case.auth)
        finally:
            if installed:
                async with case.factory() as uow:
                    removed = await uow.run_sync(
                        lambda db: int(db.exec_driver_sql(f"DROP TRIGGER {trigger}").rowcount)
                    )
                    assert isinstance(removed, int)
                    await uow.commit()

        assert await _full_snapshot(case.factory) == before
        assert await _chain_snapshot(case.factory, case.target) == target_before
        assert await _chain_snapshot(case.factory, case.unrelated) == unrelated_before
        profile, job = await _profile_state(case)
        assert profile[:3] == (1, 1, 3)
        assert profile[3] is None
        assert job == ("open",)
    finally:
        await case.factory.aclose()


@pytest.mark.asyncio
async def test_profile_delete_terminal_ledger_contradiction_rolls_back_every_source_and_profile_row(
    migrated_database,
) -> None:
    case = await _profile_case(
        migrated_database=migrated_database,
        decision_code="answered_with_citations",
        transport_phase="network_invocation_starting",
    )
    try:
        async with case.factory() as uow:
            changed = await uow.run_sync(
                lambda db: int(
                    db.exec_driver_sql(
                        "UPDATE cost_ledger SET usage_json='{}' WHERE reservation_id=?",
                        (str(case.target.route.budget_reservation_id),),
                    ).rowcount
                )
            )
            assert changed == 1
            await uow.commit()
        before = await _full_snapshot(case.factory)
        target_before = await _chain_snapshot(case.factory, case.target)
        unrelated_before = await _chain_snapshot(case.factory, case.unrelated)

        with pytest.raises(PermissionError, match="budget_terminal_settlement_unproven"):
            await case.destroyer.destroy_profile_data(case.profile_id, 3, case.auth)

        assert await _full_snapshot(case.factory) == before
        assert await _chain_snapshot(case.factory, case.target) == target_before
        assert await _chain_snapshot(case.factory, case.unrelated) == unrelated_before
        profile, job = await _profile_state(case)
        assert profile[:3] == (1, 1, 3)
        assert profile[3] is None
        assert job == ("open",)
    finally:
        await case.factory.aclose()
