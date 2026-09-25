from __future__ import annotations

import hashlib
from datetime import timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.budget import (
    BudgetReservationRequest,
    LlmUsageUnits,
    SttUsageUnits,
    TransportProof,
    WebSearchUsageUnits,
)
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.review import (
    RuntimeProviderIdentity,
    SqlcipherCurrentProviderReviews,
)
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.search_status_owned import _owner, start_deciding
from tests.integration.search.test_search_status_budget_writes import database as search_database

__all__ = ["search_database"]

pytest_plugins = ("tests.fixtures.provider_egress",)


class RuntimeIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        assert provider == "openai"
        return RuntimeProviderIdentity(
            project_id_commitment_sha256="a" * 64,
            credential_kind="project_service_account",
            admin_key_present=False,
        )


def _recommit_hard_limit(value: dict[str, object]) -> None:
    committed = {
        key: value[key]
        for key in (
            "project_id_commitment_sha256",
            "threshold_micros_usd",
            "currency",
            "interval",
            "enforcement_status",
            "dashboard_evidence_sha256",
        )
    }
    value["settings_commitment_sha256"] = hashlib.sha256(
        canonical_mapping_bytes(committed)
    ).hexdigest()


def _valid_openai_provider_review(now) -> dict[str, object]:
    hard_limit: dict[str, object] = {
        "project_id_commitment_sha256": "a" * 64,
        "threshold_micros_usd": 100_000_000,
        "currency": "USD",
        "interval": "provider_month",
        "enforcement_status": "enforcing",
        "dashboard_evidence_sha256": "b" * 64,
        "settings_commitment_sha256": "0" * 64,
        "runtime_credential_kind": "project_service_account",
        "runtime_admin_key_present": False,
    }
    _recommit_hard_limit(hard_limit)
    return {
        "schema_version": "tuntun.provider-review.v1",
        "provider": "openai",
        "accepted": True,
        "expires_at": utc_storage(now + timedelta(days=90)),
        "source_changed": False,
        "dashboard_changed": False,
        "purposes": ["cloud_stt", "cloud_reasoning", "cloud_tts", "web_search"],
        "models": ["gpt-5.6-sol"],
        "endpoint": "https://api.openai.com/v1",
        "workspace_id": None,
        "region": "global",
        "review_version": 1,
        "source_sha256": "c" * 64,
        "provider_hard_limit": hard_limit,
    }


async def _insert_openai_provider_review(async_uow_factory, route_clock, review) -> None:
    def insert_review(db) -> None:
        db.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (
                "provider.review.openai",
                canonical_mapping_bytes(review).decode("utf-8"),
                utc_storage(route_clock.now()),
            ),
        )

    async with async_uow_factory() as uow:
        await uow.run_sync(insert_review)
        await uow.commit()


@pytest.mark.asyncio
async def test_budget_guard_uses_configured_reservation_expiry_seconds(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    guard = BudgetGuard(
        async_uow_factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        reservation_expiry_seconds=45,
    )

    reservation = await guard.reserve(
        BudgetReservationRequest(
            household_id=uuid4(),
            turn_id=uuid4(),
            request_id=uuid4(),
            attempt_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            category="llm",
            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=0),
            month_key="2026-08",
        )
    )

    assert reservation.expires_at == route_clock.now() + timedelta(seconds=45)


@pytest.mark.parametrize("expiry_seconds", (0, 901, -1, True))
def test_budget_guard_rejects_unsafe_reservation_expiry_seconds(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    expiry_seconds,
) -> None:
    with pytest.raises(ValueError, match="reservation_expiry_seconds"):
        BudgetGuard(
            async_uow_factory,
            route_clock,
            catalog,
            provider_reviews,
            budget_evidence,
            hard_limit=150_000_000,
            reservation_expiry_seconds=expiry_seconds,
        )


@pytest.mark.asyncio
async def test_exact_hard_cap_allowed_and_one_micro_above_denied(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    guard = BudgetGuard(
        async_uow_factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=30_000_000,
        soft_limit=20_000_000,
    )
    household_id, turn_id = uuid4(), uuid4()
    first = await guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=uuid4(),
            attempt_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            category="llm",
            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=4, output_tokens=999_999),
            month_key="2026-08",
        )
    )
    second = await guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=uuid4(),
            attempt_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            category="llm",
            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=0),
            month_key="2026-08",
        )
    )
    denied = await guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=uuid4(),
            attempt_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            category="llm",
            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=0),
            month_key="2026-08",
        )
    )
    assert (first.amount_micros_sgd, second.amount_micros_sgd) == (29_999_994, 6)
    assert (first.outcome, second.outcome, denied.outcome) == (
        "allow_soft_warning",
        "allow",
        "deny_hard_limit",
    )


@pytest.mark.parametrize("supplied", (0, 1, -1, 10**30))
def test_caller_cannot_supply_or_understate_reservation_amount(supplied) -> None:
    with pytest.raises(ValidationError, match="worst_case_micros_sgd"):
        BudgetReservationRequest(
            household_id=uuid4(),
            turn_id=uuid4(),
            request_id=uuid4(),
            attempt_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            category="llm",
            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=0),
            month_key="2026-08",
            worst_case_micros_sgd=supplied,
        )


@pytest.mark.parametrize(
    "usage",
    (
        {"category": "llm", "input_tokens": 0, "output_tokens": 0},
        {"category": "llm", "input_tokens": -1, "output_tokens": 0},
        {"category": "llm", "input_tokens": 10_000_001, "output_tokens": 0},
    ),
)
def test_zero_negative_or_overflowed_usage_ceiling_is_rejected(usage) -> None:
    with pytest.raises(ValidationError):
        BudgetReservationRequest(
            household_id=uuid4(),
            turn_id=uuid4(),
            request_id=uuid4(),
            attempt_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            category="llm",
            usage_ceiling=usage,
            month_key="2026-08",
        )


@pytest.mark.asyncio
async def test_missing_real_provider_review_denies_without_reservation_insert(
    async_uow_factory,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    guard = BudgetGuard(
        async_uow_factory,
        route_clock,
        catalog,
        SqlcipherCurrentProviderReviews(RuntimeIdentities()),
        budget_evidence,
        hard_limit=150_000_000,
    )
    request = BudgetReservationRequest(
        household_id=uuid4(),
        turn_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        provider="openai",
        model="gpt-5.6-sol",
        category="llm",
        usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=1),
        month_key="2026-08",
    )
    with pytest.raises(PermissionError, match="provider_review_not_current"):
        await guard.reserve(request)
    async with async_uow_factory() as uow:
        count = await uow.run_sync(
            lambda db: int(
                db.exec_driver_sql(
                    "SELECT count(*) FROM budget_reservations WHERE attempt_id=?",
                    (str(request.attempt_id),),
                ).scalar_one()
            )
        )
        await uow.rollback()
    assert count == 0


@pytest.mark.asyncio
async def test_web_search_budget_requires_exact_current_provider_review_purpose(
    search_database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async_uow_factory = search_database.factory
    review = _valid_openai_provider_review(route_clock.now())
    review["purposes"] = ["cloud_stt", "cloud_reasoning", "cloud_tts"]
    await _insert_openai_provider_review(async_uow_factory, route_clock, review)
    request = BudgetReservationRequest(
        household_id=uuid4(),
        turn_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        provider="openai",
        model="gpt-5.6-sol",
        category="web_search",
        usage_ceiling=WebSearchUsageUnits(
            category="web_search",
            input_tokens=1,
            output_tokens=1,
            web_search_calls=1,
        ),
        month_key="2026-08",
    )
    database = search_database
    admission = SessionAdmission(
        request.household_id,
        request.turn_id,
        context_session_id=uuid4(),
        one_turn_context=False,
    )
    async with _owner(
        database, route_clock, catalog, budget_evidence, admission=admission
    ) as owner:
        await start_deciding(database, owner)
        with pytest.raises(PermissionError, match="provider_review_not_current"):
            await owner.service.reserve_one_call(
                context=request,
                input_token_ceiling=1,
                output_token_ceiling=1,
                handoff=owner.handoff,
                record=owner.record,
            )
    async with async_uow_factory() as uow:
        count = await uow.run_sync(
            lambda db: int(
                db.exec_driver_sql(
                    "SELECT count(*) FROM budget_reservations WHERE attempt_id=?",
                    (str(request.attempt_id),),
                ).scalar_one()
            )
        )
        await uow.rollback()
    assert count == 0


@pytest.mark.asyncio
async def test_web_search_budget_uses_real_provider_review_price_and_inserts_reservation(
    search_database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async_uow_factory = search_database.factory
    await _insert_openai_provider_review(
        async_uow_factory,
        route_clock,
        _valid_openai_provider_review(route_clock.now()),
    )
    request = BudgetReservationRequest(
        household_id=uuid4(),
        turn_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        provider="openai",
        model="gpt-5.6-sol",
        category="web_search",
        usage_ceiling=WebSearchUsageUnits(
            category="web_search",
            input_tokens=1,
            output_tokens=1,
            web_search_calls=1,
        ),
        month_key="2026-08",
    )

    database = search_database
    admission = SessionAdmission(
        request.household_id,
        request.turn_id,
        context_session_id=uuid4(),
        one_turn_context=False,
    )
    async with _owner(
        database, route_clock, catalog, budget_evidence, admission=admission
    ) as owner:
        await start_deciding(database, owner)
        reservation = await owner.service.reserve_one_call(
            context=request,
            input_token_ceiling=1,
            output_token_ceiling=1,
            handoff=owner.handoff,
            record=owner.record,
        )

    assert reservation.outcome == "allow"
    assert reservation.amount_micros_sgd > 0
    assert reservation.pricing_commitment is not None
    async with async_uow_factory() as uow:
        row = await uow.run_sync(
            lambda db: tuple(
                db.exec_driver_sql(
                    "SELECT category,state,primary_accounting_basis,missing_evidence_policy,"
                    "pricing_version FROM budget_reservations WHERE attempt_id=?",
                    (str(request.attempt_id),),
                ).one()
            )
        )
        await uow.rollback()
    assert row == (
        "web_search",
        "reserved",
        "provider_reported_exact",
        "conservative_full_reservation",
        "openai-web-search-2026-08-27",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("target", "error"),
    (
        ("reservation", "budget_reservation_insert_failed"),
        ("turn_binding", "budget_turn_binding_insert_failed"),
    ),
)
async def test_silent_ignored_budget_insert_rolls_back_reservation_and_binding(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    target,
    error,
) -> None:
    guard = BudgetGuard(
        async_uow_factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
    )
    request = BudgetReservationRequest(
        household_id=uuid4(),
        turn_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        provider="openai",
        model="gpt-5.6-sol",
        category="llm",
        usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=1),
        month_key="2026-08",
    )
    trigger_name = f"test_budget_{target}_ignore_{request.attempt_id.hex}"
    if target == "reservation":
        trigger_sql = (
            f"CREATE TRIGGER {trigger_name} BEFORE INSERT ON budget_reservations "
            f"WHEN NEW.attempt_id='{request.attempt_id}' "
            "BEGIN SELECT RAISE(IGNORE); END"
        )
    else:
        trigger_sql = (
            f"CREATE TRIGGER {trigger_name} BEFORE INSERT ON runtime_settings "
            "WHEN NEW.key LIKE 'budget.turn.%' "
            "BEGIN SELECT RAISE(IGNORE); END"
        )

    def install_trigger(db) -> None:
        db.exec_driver_sql(trigger_sql)

    async with async_uow_factory() as uow:
        await uow.run_sync(install_trigger)
        await uow.commit()
    try:
        with pytest.raises(PermissionError, match=error):
            await guard.reserve(request)
    finally:

        def drop_trigger(db) -> None:
            db.exec_driver_sql(f"DROP TRIGGER IF EXISTS {trigger_name}")

        async with async_uow_factory() as uow:
            await uow.run_sync(drop_trigger)
            await uow.commit()
    async with async_uow_factory() as uow:

        def counts(db) -> tuple[int, int]:
            reservations = db.exec_driver_sql(
                "SELECT count(*) FROM budget_reservations WHERE attempt_id=?",
                (str(request.attempt_id),),
            ).scalar_one()
            bindings = db.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings "
                "WHERE key LIKE 'budget.turn.%' "
                "AND json_extract(value_json,'$.attempt_id')=?",
                (str(request.attempt_id),),
            ).scalar_one()
            return int(reservations), int(bindings)

        persisted = await uow.run_sync(counts)
        await uow.rollback()
    assert persisted == (0, 0)


@pytest.mark.asyncio
async def test_silent_ignored_soft_warning_marker_rolls_back_reservation_and_binding(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    guard = BudgetGuard(
        async_uow_factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=1,
    )
    request = BudgetReservationRequest(
        household_id=uuid4(),
        turn_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        provider="openai",
        model="gpt-5.6-sol",
        category="llm",
        usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=0),
        month_key="2026-08",
    )
    warning_key = f"budget.soft_warning.{request.month_key}"
    trigger_name = f"test_budget_soft_warning_ignore_{request.attempt_id.hex}"
    trigger_sql = (
        f"CREATE TRIGGER {trigger_name} BEFORE INSERT ON runtime_settings "
        f"WHEN NEW.key='{warning_key}' "
        "BEGIN SELECT RAISE(IGNORE); END"
    )

    async with async_uow_factory() as uow:

        def install_trigger(db) -> None:
            db.exec_driver_sql(trigger_sql)

        await uow.run_sync(install_trigger)
        await uow.commit()
    try:
        with pytest.raises(PermissionError, match="budget_soft_warning_insert_failed"):
            await guard.reserve(request)
    finally:
        async with async_uow_factory() as uow:

            def drop_trigger(db) -> None:
                db.exec_driver_sql(f"DROP TRIGGER IF EXISTS {trigger_name}")

            await uow.run_sync(drop_trigger)
            await uow.commit()

    async with async_uow_factory() as uow:

        def counts(db) -> tuple[int, int, int]:
            reservations = db.exec_driver_sql(
                "SELECT count(*) FROM budget_reservations WHERE attempt_id=?",
                (str(request.attempt_id),),
            ).scalar_one()
            bindings = db.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings "
                "WHERE key LIKE 'budget.turn.%' "
                "AND json_extract(value_json,'$.attempt_id')=?",
                (str(request.attempt_id),),
            ).scalar_one()
            warnings = db.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings WHERE key=?",
                (warning_key,),
            ).scalar_one()
            return int(reservations), int(bindings), int(warnings)

        persisted = await uow.run_sync(counts)
        await uow.rollback()
    assert persisted == (0, 0, 0)


@pytest.mark.asyncio
async def test_sent_attempt_cannot_be_released(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    redaction_receipt_repository,
    route,
    consumption,
) -> None:
    guard = BudgetGuard(
        async_uow_factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
    )
    reservation_request = BudgetReservationRequest(
        household_id=uuid4(),
        turn_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        provider="openai",
        model="gpt-transcribe",
        category="stt",
        usage_ceiling=SttUsageUnits(category="stt", audio_millis=60_000),
        month_key="2026-08",
    )
    reservation = await guard.reserve(reservation_request)
    claimed_route = route.model_copy(
        update={
            "request_id": reservation.request_id,
            "attempt_id": reservation.attempt_id,
            "budget_reservation_id": reservation.reservation_id,
            "purpose": "cloud_stt",
            "provider": "openai",
            "model": "gpt-transcribe",
        }
    )
    claimed_consumption = consumption.model_copy(
        update={
            "request_id": reservation.request_id,
            "attempt_id": reservation.attempt_id,
            "purpose": "cloud_stt",
            "provider": "openai",
            "model": "gpt-transcribe",
            "request_commitment": claimed_route.request_commitment,
        }
    )
    await ProviderCallRepository(
        async_uow_factory,
        route_clock,
        redaction_receipt_repository,
    ).begin(claimed_route, claimed_consumption, None)
    await guard.mark_sent(reservation.reservation_id, reservation.attempt_id)
    proof = TransportProof(
        reservation_id=reservation.reservation_id,
        attempt_id=reservation.attempt_id,
        disposition="never_sent",
        observed_at=route_clock.now(),
        evidence_code="socket_connect_failed",
    )
    with pytest.raises(PermissionError, match="sent_reservation_requires_settlement"):
        await guard.release_unsent(reservation.reservation_id, reservation.attempt_id, proof)
