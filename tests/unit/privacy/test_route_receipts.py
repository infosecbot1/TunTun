from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
import pytest_asyncio
from tuntun_contracts.base import Commitment, canonical_bytes, parse_contract_json
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.services.privacy.route_receipts import (
    PrivacyReceiptBindingV1,
    PrivacyRouteReceiptConflict,
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptRepository,
)

from tests.unit.privacy.sqlcipher_support import (
    SqlcipherDatabase,
    migrated_sqlcipher_database,
)

NOW = datetime(2026, 8, 29, 1, 2, 3, 4, tzinfo=UTC)


class _Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self.value = now

    def now(self) -> datetime:
        return self.value


@pytest_asyncio.fixture
async def route_database(tmp_path: Path) -> AsyncIterator[SqlcipherDatabase]:
    async with migrated_sqlcipher_database(tmp_path, "route-receipts.db") as database:
        yield database


def _draft(index: int, *, turn_id: UUID | None = None) -> PrivacyRouteReceiptDraft:
    request_id = UUID(int=33_000 + index)
    return PrivacyRouteReceiptDraft(
        receipt_id=UUID(int=31_000 + index),
        request_id=request_id,
        attempt_id=UUID(int=37_000 + index),
        purpose="cloud_reasoning",
        budget_category="llm",
        household_id=UUID(int=38_000 + index),
        subject_id=UUID(int=39_000 + index),
        session_id=UUID(int=40_000 + index),
        turn_id=turn_id or UUID(int=32_000 + index),
        correlation_id=request_id,
        identity_mode="verified_subject",
        identity_confidence_band="high",
        language_mode="en",
        removed_categories=("child_name", "exact_location"),
        maximum_outbound_sensitivity="household",
        provider="openai",
        model="gpt-5.4-mini",
        request_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="route-hmac-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        max_input_bytes=32_000,
        max_input_units=8_000,
        prompt_bundle_sha256="a" * 64,
        policy_version="c11-production-privacy-v1",
        model_manifest_sha256="b" * 64,
        store=False,
        memory_item_count=0,
        memory_item_types=(),
        consent_receipt_ids=(UUID(int=34_000 + index),),
        redaction_receipt_id=UUID(int=35_000 + index),
        budget_reservation_id=UUID(int=36_000 + index),
        outcome="authorized",
        retention_actions=("provider_store_false", "local_commitments_only"),
        expires_at=NOW + timedelta(seconds=30),
    )


def _search_route(
    index: int,
    *,
    turn_id: UUID,
    subject_id: UUID | None = None,
) -> SearchRouteAuthorization:
    if subject_id is None:
        subject_id = UUID(int=55_000)
    return SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=UUID(int=50_000 + index),
        request_id=UUID(int=58_000 + index),
        attempt_id=UUID(int=51_000 + index),
        household_id=UUID(int=52_000 + index),
        subject_id=subject_id,
        subject_authority_generation=1,
        session_id=UUID(int=53_000 + index),
        turn_id=turn_id,
        experimental_parent_capability_id=None,
        pass_number=1,
        consent_receipt_id=UUID(int=54_000 + index),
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
        budget_reservation_id=UUID(int=56_000 + index),
        idempotency_key=UUID(int=57_000 + index),
        request_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="route-hmac-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        issued_at=NOW,
        expires_at=NOW + timedelta(seconds=30),
    )


def _insert_search_route(database: SqlcipherDatabase, route: SearchRouteAuthorization) -> None:
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (
                f"search.route.authorization.{route.route_authorization_id}",
                canonical_bytes(route).decode("utf-8"),
                route.issued_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            ),
        )


def _insert_search_budget(database: SqlcipherDatabase, route: SearchRouteAuthorization) -> None:
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO budget_reservations "
            "(id,request_id,attempt_id,month_key,category,provider,model,outcome,"
            "reserved_micros_sgd,charged_micros_sgd,usage_ceiling_json,price_snapshot_json,"
            "primary_accounting_basis,missing_evidence_policy,pricing_version,price_source_sha256,"
            "fx_version,fx_source_sha256,pricing_commitment_key_id,pricing_commitment_hmac_b64,"
            "estimate_overrun,state,gateway_ordering_version,transport_phase,created_at,expires_at,"
            "settled_at,reconciled_at) VALUES "
            "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
            (
                str(route.budget_reservation_id),
                str(route.request_id),
                str(route.attempt_id),
                "2026-09",
                "web_search",
                route.provider,
                route.model,
                "allow",
                100,
                None,
                '{"category":"web_search","input_tokens":1,"output_tokens":1,"web_search_calls":1}',
                "{}",
                "provider_reported_exact",
                "conservative_full_reservation",
                route.pricing_version,
                "a" * 64,
                "test-fx-v1",
                "b" * 64,
                "pricing-test-key",
                "A" * 43 + "=",
                0,
                "reserved",
                1,
                "not_claimed",
                route.issued_at.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                (route.issued_at + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            ),
        )


def _budget_state(database: SqlcipherDatabase, route: SearchRouteAuthorization) -> tuple[str, str]:
    with database.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
            (str(route.budget_reservation_id),),
        ).one()
    return tuple(row)


def _budget_row(
    database: SqlcipherDatabase,
    route: SearchRouteAuthorization,
) -> dict[str, object]:
    with database.engine.connect() as connection:
        return dict(
            connection.exec_driver_sql(
                "SELECT * FROM budget_reservations WHERE id=?",
                (str(route.budget_reservation_id),),
            )
            .mappings()
            .one()
        )


def _search_route_exists(database: SqlcipherDatabase, route: SearchRouteAuthorization) -> bool:
    with database.engine.connect() as connection:
        return (
            connection.exec_driver_sql(
                "SELECT 1 FROM runtime_settings WHERE key=?",
                (f"search.route.authorization.{route.route_authorization_id}",),
            ).fetchone()
            is not None
        )


@pytest.mark.asyncio
async def test_route_receipt_record_once_writes_full_and_legacy_bindings(
    route_database: SqlcipherDatabase,
) -> None:
    repository = PrivacyRouteReceiptRepository(
        route_database.factory,
        clock=_Clock(),
        receipt_hmac_root=bytes(range(32)),
        receipt_hmac_key_id="privacy-route-hmac-v1",
    )
    draft = _draft(1)

    receipt = await repository.record_once(draft)

    assert await repository.record_once(draft) == receipt
    assert await repository.load(draft.receipt_id) == receipt
    async with route_database.factory() as uow:
        active = await repository.require_active_in_uow(
            uow,
            draft.receipt_id,
            draft.turn_id,
        )
        await uow.rollback()
    assert active == receipt

    with route_database.engine.connect() as connection:
        rows: dict[str, str] = {
            str(row[0]): str(row[1])
            for row in connection.exec_driver_sql(
                "SELECT key,value_json FROM runtime_settings ORDER BY key"
            ).fetchall()
        }
    full_raw = rows[f"privacy.route_receipt.{draft.receipt_id}"]
    legacy = parse_contract_json(
        PrivacyReceiptBindingV1,
        rows[f"privacy.receipt.{draft.receipt_id}"].encode("utf-8"),
        max_bytes=8_192,
        require_canonical=True,
    )
    assert legacy.receipt_id == draft.receipt_id
    assert legacy.turn_id == draft.turn_id
    assert legacy.active is True
    assert '"store":false' in full_raw
    assert "memory_id_123" not in full_raw
    assert "raw child private text" not in full_raw


@pytest.mark.asyncio
async def test_route_receipt_record_once_does_not_reactivate_revoked_receipt(
    route_database: SqlcipherDatabase,
) -> None:
    repository = PrivacyRouteReceiptRepository(
        route_database.factory,
        clock=_Clock(),
        receipt_hmac_root=bytes(range(32)),
        receipt_hmac_key_id="privacy-route-hmac-v1",
    )
    draft = _draft(7)
    await repository.record_once(draft)
    assert await repository.revoke_turn(draft.turn_id) == (draft.receipt_id,)

    with pytest.raises(PrivacyRouteReceiptConflict, match="privacy_route_receipt_collision"):
        await repository.record_once(draft)
    async with route_database.factory() as uow:
        with pytest.raises(PermissionError, match="privacy_route_receipt_inactive"):
            await repository.require_active_in_uow(uow, draft.receipt_id, draft.turn_id)
        await uow.rollback()


@pytest.mark.asyncio
async def test_route_receipt_record_once_rejects_same_id_with_changed_evidence(
    route_database: SqlcipherDatabase,
) -> None:
    repository = PrivacyRouteReceiptRepository(
        route_database.factory,
        clock=_Clock(),
        receipt_hmac_root=bytes(range(32)),
        receipt_hmac_key_id="privacy-route-hmac-v1",
    )
    draft = _draft(2)
    await repository.record_once(draft)

    with pytest.raises(PrivacyRouteReceiptConflict, match="privacy_route_receipt_collision"):
        await repository.record_once(replace(draft, model="gpt-5.6-sol"))


@pytest.mark.asyncio
async def test_route_receipt_reader_fails_closed_when_full_receipt_is_tampered(
    route_database: SqlcipherDatabase,
) -> None:
    repository = PrivacyRouteReceiptRepository(
        route_database.factory,
        clock=_Clock(),
        receipt_hmac_root=bytes(range(32)),
        receipt_hmac_key_id="privacy-route-hmac-v1",
    )
    draft = _draft(3)
    await repository.record_once(draft)
    with route_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE runtime_settings SET value_json=replace(value_json,?,?) WHERE key=?",
            (
                '"model":"gpt-5.4-mini"',
                '"model":"gpt-5.6-sol"',
                f"privacy.route_receipt.{draft.receipt_id}",
            ),
        )

    async with route_database.factory() as uow:
        with pytest.raises(PermissionError, match="privacy_route_receipt_binding"):
            await repository.require_active_in_uow(uow, draft.receipt_id, draft.turn_id)
        await uow.rollback()


@pytest.mark.asyncio
async def test_route_receipt_revokes_active_bindings_for_one_turn_only(
    route_database: SqlcipherDatabase,
) -> None:
    repository = PrivacyRouteReceiptRepository(
        route_database.factory,
        clock=_Clock(),
        receipt_hmac_root=bytes(range(32)),
        receipt_hmac_key_id="privacy-route-hmac-v1",
    )
    turn_id = UUID(int=42_000)
    first = await repository.record_once(_draft(4, turn_id=turn_id))
    second = await repository.record_once(_draft(5, turn_id=turn_id))
    other = await repository.record_once(_draft(6, turn_id=UUID(int=43_000)))

    assert await repository.revoke_turn(turn_id) == (
        first.receipt_id,
        second.receipt_id,
    )
    assert await repository.revoke_turn(turn_id) == ()
    assert await repository.load(first.receipt_id) == first
    async with route_database.factory() as uow:
        with pytest.raises(PermissionError, match="privacy_route_receipt_inactive"):
            await repository.require_active_in_uow(uow, first.receipt_id, turn_id)
        assert (
            await repository.require_active_in_uow(
                uow,
                other.receipt_id,
                other.turn_id,
            )
            == other
        )
        await uow.rollback()


@pytest.mark.asyncio
async def test_privacy_turn_revocation_removes_matching_search_route_authorizations(
    route_database: SqlcipherDatabase,
) -> None:
    repository = PrivacyRouteReceiptRepository(
        route_database.factory,
        clock=_Clock(),
        receipt_hmac_root=bytes(range(32)),
        receipt_hmac_key_id="privacy-route-hmac-v1",
    )
    turn_id = UUID(int=44_000)
    first = await repository.record_once(_draft(8, turn_id=turn_id))
    target_route = _search_route(8, turn_id=turn_id)
    other_route = _search_route(9, turn_id=UUID(int=44_001))
    _insert_search_budget(route_database, target_route)
    _insert_search_budget(route_database, other_route)
    _insert_search_route(route_database, target_route)
    _insert_search_route(route_database, other_route)

    assert await repository.revoke_turn(turn_id) == (first.receipt_id,)

    assert _search_route_exists(route_database, target_route) is False
    assert _search_route_exists(route_database, other_route) is True
    assert _budget_state(route_database, target_route) == ("released", "finished")
    assert _budget_state(route_database, other_route) == ("reserved", "not_claimed")


@pytest.mark.asyncio
async def test_privacy_turn_revocation_retains_settled_search_route_and_budget(
    route_database: SqlcipherDatabase,
) -> None:
    repository = PrivacyRouteReceiptRepository(
        route_database.factory,
        clock=_Clock(),
        receipt_hmac_root=bytes(range(32)),
        receipt_hmac_key_id="privacy-route-hmac-v1",
    )
    turn_id = UUID(int=44_100)
    receipt = await repository.record_once(_draft(10, turn_id=turn_id))
    target_route = _search_route(10, turn_id=turn_id)
    _insert_search_budget(route_database, target_route)
    _insert_search_route(route_database, target_route)
    with route_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE budget_reservations SET state='settled',transport_phase='finished',"
            "charged_micros_sgd=100,settled_at=? WHERE id=?",
            (
                NOW.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                str(target_route.budget_reservation_id),
            ),
        )
    budget_before = _budget_row(route_database, target_route)

    assert await repository.revoke_turn(turn_id) == (receipt.receipt_id,)

    assert _search_route_exists(route_database, target_route) is True
    assert _budget_row(route_database, target_route) == budget_before
    async with route_database.factory() as uow:
        with pytest.raises(PermissionError, match="privacy_route_receipt_inactive"):
            await repository.require_active_in_uow(uow, receipt.receipt_id, turn_id)
        await uow.rollback()
