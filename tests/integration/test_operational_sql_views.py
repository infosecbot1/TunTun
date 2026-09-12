from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_core.adapters.sqlcipher import operational_views as sql_operational_views
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.operational_views import (
    SqlAuditRetentionReader,
    SqlProviderUsageLedger,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap.operational_views import build_usage_view_service
from tuntun_core.services.audit.ledger import AuditLedger, compute_chain_values
from tuntun_core.services.audit.retention_view import (
    AuditRetentionViewQuery,
    AuditRetentionViewService,
)
from tuntun_core.services.audit.verifier import AuditVerifier
from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.usage import UsageQuery

pytest_plugins = ("tests.fixtures.provider_egress",)


def test_audit_retention_production_filtered_scan_policy_is_pinned() -> None:
    assert sql_operational_views._AUDIT_RETENTION_SCAN_CHUNK_ROWS == 512
    assert sql_operational_views._MAX_AUDIT_RETENTION_SCAN_ROWS == 50_000


@pytest.mark.asyncio
async def test_sql_provider_usage_ledger_reads_settled_cost_ledger_with_catalog_fx_date(
    production_provider_gateway_case: Any,
) -> None:
    case = await production_provider_gateway_case(valid_usage=True)
    gateway_result = await case.invoke()
    settlement = await case.settle()

    assert gateway_result.provider_usage_receipt_id is not None
    assert settlement.conservative_estimate_used is False

    ledger = SqlProviderUsageLedger(
        case.factory,
        usage_evidence=case.evidence,
        price_catalog=case.catalog,
        clock=case.clock,
    )
    service = build_usage_view_service(
        ledger=ledger,
        clock=case.clock,
        price_catalog=case.catalog,
        soft_cap_micros_sgd=case.soft_limit,
        hard_cap_micros_sgd=case.hard_limit,
    )

    view = await service.view(UsageQuery(month_key=singapore_month_key(case.clock.now())))

    assert view.status == "available"
    assert view.reason_codes == ()
    assert len(view.buckets) == 1
    bucket = view.buckets[0]
    assert bucket.provider == "openai"
    assert bucket.model == "gpt-5.6-sol"
    assert bucket.category == "llm"
    assert bucket.outcome == "settled"
    assert bucket.call_count == 1
    assert bucket.actual_micros_sgd == case.exact_snapshot_price
    assert bucket.reserved_micros_sgd == case.exact_snapshot_price
    assert bucket.projected_micros_sgd == case.exact_snapshot_price
    assert bucket.unit_count == 4
    assert bucket.price_version == "openai-2026-08-27"
    assert case.catalog.fx is not None
    assert bucket.fx_date == case.catalog.fx.effective_at.date()
    assert bucket.search_micros_sgd == 0
    assert bucket.tool_micros_sgd == 0
    assert bucket.unpriced_attempt_count == 0
    assert bucket.uncertain_attempt_count == 0
    assert view.totals.total_call_count == 1
    assert view.totals.actual_micros_sgd == case.exact_snapshot_price

    rendered = repr(view)
    assert str(case.route.request_id) not in rendered
    assert str(case.route.attempt_id) not in rendered
    assert str(case.route.authorization_id) not in rendered
    assert str(case.route.budget_reservation_id) not in rendered


@pytest.mark.asyncio
async def test_sql_provider_usage_ledger_uses_signed_fx_date_after_current_fx_rotation(
    production_provider_gateway_case: Any,
) -> None:
    case = await production_provider_gateway_case(valid_usage=True)
    await case.invoke()
    await case.settle()
    rotated_catalog = PriceCatalog(
        prices=case.catalog.prices,
        fx=FxRecord(
            micros_sgd_per_usd=1_600_000,
            fx_version="sgd-usd-rotated-2026-09-27",
            effective_at=datetime(2026, 9, 27, 0, 0, tzinfo=UTC),
            expires_at=datetime(2026, 10, 27, 0, 0, tzinfo=UTC),
            source="owner_policy",
            source_sha256="f" * 64,
        ),
    )
    ledger = SqlProviderUsageLedger(
        case.factory,
        usage_evidence=case.evidence,
        price_catalog=rotated_catalog,
        clock=case.clock,
    )
    service = build_usage_view_service(
        ledger=ledger,
        clock=case.clock,
        price_catalog=rotated_catalog,
        soft_cap_micros_sgd=case.soft_limit,
        hard_cap_micros_sgd=case.hard_limit,
    )

    view = await service.view(UsageQuery(month_key=singapore_month_key(case.clock.now())))

    assert view.status == "available"
    assert view.reason_codes == ()
    assert len(view.buckets) == 1
    assert case.catalog.fx is not None
    assert rotated_catalog.fx is not None
    assert view.buckets[0].fx_date == case.catalog.fx.effective_at.date()
    assert view.buckets[0].fx_date != rotated_catalog.fx.effective_at.date()


@pytest.mark.asyncio
async def test_sql_provider_usage_ledger_uses_signed_price_after_current_price_rotation(
    production_provider_gateway_case: Any,
) -> None:
    case = await production_provider_gateway_case(valid_usage=True)
    await case.invoke()
    await case.settle()
    rotated_catalog = PriceCatalog(
        prices=tuple(
            replace(
                record,
                pricing_version=f"{record.pricing_version}-rotated",
                source_sha256="1" * 64,
            )
            for record in case.catalog.prices
        ),
        fx=case.catalog.fx,
    )
    ledger = SqlProviderUsageLedger(
        case.factory,
        usage_evidence=case.evidence,
        price_catalog=rotated_catalog,
        clock=case.clock,
    )
    service = build_usage_view_service(
        ledger=ledger,
        clock=case.clock,
        price_catalog=rotated_catalog,
        soft_cap_micros_sgd=case.soft_limit,
        hard_cap_micros_sgd=case.hard_limit,
    )

    view = await service.view(UsageQuery(month_key=singapore_month_key(case.clock.now())))

    assert view.status == "available"
    assert view.reason_codes == ()
    assert len(view.buckets) == 1
    assert view.buckets[0].price_version == "openai-2026-08-27"
    assert all(
        record.pricing_version != view.buckets[0].price_version for record in rotated_catalog.prices
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutation",
    ("missing", "malformed", "future"),
)
async def test_sql_provider_usage_ledger_fails_closed_on_signed_fx_effective_date_tamper(
    production_provider_gateway_case: Any,
    mutation: str,
) -> None:
    case = await production_provider_gateway_case(valid_usage=True)
    await case.invoke()
    await case.settle()
    await _tamper_pricing_snapshot_fx_effective_date(case, mutation)
    ledger = SqlProviderUsageLedger(
        case.factory,
        usage_evidence=case.evidence,
        price_catalog=case.catalog,
        clock=case.clock,
    )
    service = build_usage_view_service(
        ledger=ledger,
        clock=case.clock,
        price_catalog=case.catalog,
        soft_cap_micros_sgd=case.soft_limit,
        hard_cap_micros_sgd=case.hard_limit,
    )

    view = await service.view(UsageQuery(month_key=singapore_month_key(case.clock.now())))

    assert view.status == "degraded"
    assert view.buckets == ()
    assert view.reason_codes == ("usage_ledger_unavailable",)
    rendered = repr(view)
    assert str(case.route.request_id) not in rendered
    assert str(case.route.attempt_id) not in rendered


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field",
    (
        "provider_usage_receipt_json",
        "provider_usage_receipt_key_id",
        "provider_usage_receipt_hmac_b64",
        "accounting_basis",
    ),
)
async def test_sql_provider_usage_ledger_fails_closed_on_tampered_cost_ledger_receipt_evidence(
    production_provider_gateway_case: Any,
    field: str,
) -> None:
    case = await production_provider_gateway_case(valid_usage=True)
    await case.invoke()
    await case.settle()
    await _tamper_cost_ledger_receipt_evidence(case, field)

    ledger = SqlProviderUsageLedger(
        case.factory,
        usage_evidence=case.evidence,
        price_catalog=case.catalog,
        clock=case.clock,
    )
    service = build_usage_view_service(
        ledger=ledger,
        clock=case.clock,
        price_catalog=case.catalog,
        soft_cap_micros_sgd=case.soft_limit,
        hard_cap_micros_sgd=case.hard_limit,
    )

    view = await service.view(UsageQuery(month_key=singapore_month_key(case.clock.now())))

    assert view.status == "degraded"
    assert view.buckets == ()
    assert view.reason_codes == ("usage_ledger_unavailable",)
    rendered = repr(view)
    assert "raw child private text" not in rendered
    assert "sk-live-provider-secret" not in rendered


@pytest.mark.asyncio
async def test_sql_audit_retention_reader_reads_verified_audit_receipts_with_pagination(
    audit_fixture: Any,
) -> None:
    _append_audit_draft(
        audit_fixture,
        1,
        actor_pseudonym="provider-output",
        action_code="provider.response.receipt.created",
        outcome="succeeded",
        reason_code="validated_assistant_turn",
    )
    _append_audit_draft(
        audit_fixture,
        2,
        actor_pseudonym="privacy-shield",
        action_code="privacy.post_response.reconciled",
        outcome="completed",
        reason_code="privacy_post_response:queued_job",
    )
    factory = AsyncUnitOfWorkFactory(audit_fixture.database.engine)
    try:
        service = AuditRetentionViewService(
            reader=SqlAuditRetentionReader(
                factory,
                verifier=AuditVerifier(audit_fixture.keys),
                clock=audit_fixture.clock,
            ),
            clock=audit_fixture.clock,
        )

        first = await service.view(AuditRetentionViewQuery(limit=1))
        second = await service.view(AuditRetentionViewQuery(after_ordinal=1, limit=5))
    finally:
        await factory.aclose()

    assert first.status == "available"
    assert first.reason_codes == ()
    assert first.chain_health.status == "healthy"
    assert first.chain_health.verified_through_ordinal == 2
    assert tuple(record.ordinal for record in first.records) == (1,)
    assert first.records[0].retention_class == "provider_usage"
    assert first.records[0].resource_pseudonym == "resource:unknown"
    assert first.records[0].assurance == "system_verified"
    assert first.records[0].policy_version == "phase1-policy-v1"
    assert first.records[0].config_version == "phase1-config-v1"

    assert second.status == "available"
    assert tuple(record.ordinal for record in second.records) == (2,)
    assert second.records[0].retention_class == "privacy_receipt"

    rendered = repr(second)
    assert "canonical_body_json" not in rendered
    assert "payload_commitment" not in rendered


@pytest.mark.asyncio
async def test_sql_audit_retention_reader_pages_across_lowered_scan_chunks(
    audit_fixture: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sql_operational_views, "_AUDIT_RETENTION_SCAN_CHUNK_ROWS", 2)
    monkeypatch.setattr(sql_operational_views, "_MAX_AUDIT_RETENTION_SCAN_ROWS", 10)
    _append_audit_sequence(
        audit_fixture,
        (
            "provider.response.receipt.created",
            "provider.response.receipt.created",
            "provider.response.receipt.created",
        ),
    )
    factory = AsyncUnitOfWorkFactory(audit_fixture.database.engine)
    try:
        view = await AuditRetentionViewService(
            reader=SqlAuditRetentionReader(
                factory,
                verifier=AuditVerifier(audit_fixture.keys),
                clock=audit_fixture.clock,
            ),
            clock=audit_fixture.clock,
        ).view(
            AuditRetentionViewQuery(
                limit=3,
                retention_classes=("provider_usage",),
            )
        )
    finally:
        await factory.aclose()

    assert view.status == "available"
    assert view.reason_codes == ()
    assert view.chain_health.status == "healthy"
    assert view.chain_health.verified_through_ordinal == 3
    assert tuple(record.ordinal for record in view.records) == (1, 2, 3)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("actions", "expected_status", "expected_ordinals", "expected_reasons"),
    (
        (
            (
                "auth.local_presence.issued",
                "auth.local_presence.issued",
                "provider.response.receipt.created",
            ),
            "available",
            (3,),
            (),
        ),
        (
            (
                "auth.local_presence.issued",
                "auth.local_presence.issued",
                "auth.local_presence.issued",
                "provider.response.receipt.created",
            ),
            "degraded",
            (),
            ("audit_retention_unavailable",),
        ),
    ),
)
async def test_sql_audit_retention_reader_filtered_scan_cap_boundary(
    audit_fixture: Any,
    monkeypatch: pytest.MonkeyPatch,
    actions: tuple[str, ...],
    expected_status: str,
    expected_ordinals: tuple[int, ...],
    expected_reasons: tuple[str, ...],
) -> None:
    monkeypatch.setattr(sql_operational_views, "_AUDIT_RETENTION_SCAN_CHUNK_ROWS", 1)
    monkeypatch.setattr(sql_operational_views, "_MAX_AUDIT_RETENTION_SCAN_ROWS", 3)
    _append_audit_sequence(audit_fixture, actions)
    factory = AsyncUnitOfWorkFactory(audit_fixture.database.engine)
    try:
        view = await AuditRetentionViewService(
            reader=SqlAuditRetentionReader(
                factory,
                verifier=AuditVerifier(audit_fixture.keys),
                clock=audit_fixture.clock,
            ),
            clock=audit_fixture.clock,
        ).view(
            AuditRetentionViewQuery(
                limit=1,
                retention_classes=("provider_usage",),
            )
        )
    finally:
        await factory.aclose()

    assert view.status == expected_status
    assert view.reason_codes == expected_reasons
    assert tuple(record.ordinal for record in view.records) == expected_ordinals
    if expected_status == "available":
        assert view.chain_health.verified_through_ordinal == len(actions)
    else:
        assert view.chain_health.failure_reason == "reader_unavailable"
        assert view.chain_health.verified_through_ordinal == 0


@pytest.mark.asyncio
async def test_sql_audit_retention_reader_degrades_content_free_on_corrupt_receipt(
    audit_fixture: Any,
) -> None:
    _append_audit_draft(
        audit_fixture,
        1,
        actor_pseudonym="provider-output",
        action_code="provider.response.receipt.created",
        outcome="succeeded",
        reason_code="validated_assistant_turn",
    )
    audit_fixture.replace_canonical_body_offline("noncanonical_whitespace")
    factory = AsyncUnitOfWorkFactory(audit_fixture.database.engine)
    try:
        view = await AuditRetentionViewService(
            reader=SqlAuditRetentionReader(
                factory,
                verifier=AuditVerifier(audit_fixture.keys),
                clock=audit_fixture.clock,
            ),
            clock=audit_fixture.clock,
        ).view(AuditRetentionViewQuery(limit=5))
    finally:
        await factory.aclose()

    assert view.status == "degraded"
    assert view.records == ()
    assert view.chain_health.status == "degraded"
    assert view.chain_health.failure_reason == "chain_health_invalid"
    rendered = repr(view)
    assert "canonical_body_json" not in rendered
    assert "noncanonical_whitespace" not in rendered


def _append_audit_draft(
    audit_fixture: Any,
    index: int,
    *,
    actor_pseudonym: str,
    action_code: str,
    outcome: str,
    reason_code: str,
) -> None:
    draft = AuditDraft(
        event_id=UUID(int=1_000 + index),
        occurred_at=datetime(2026, 8, 27, 1, 0, tzinfo=UTC) + timedelta(microseconds=index),
        actor_pseudonym=actor_pseudonym,
        action_code=action_code,
        outcome=outcome,
        reason_code=reason_code,
        correlation_id=UUID(int=2_000 + index),
        payload_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="audit-v1",
            value_b64="A" * 43 + "=",
        ),
    )
    with UnitOfWork(audit_fixture.database.engine) as uow:
        AuditLedger("audit-v1", b"K" * 32, audit_fixture.clock).append(uow, draft)
        uow.commit()


def _append_audit_sequence(
    audit_fixture: Any,
    action_codes: tuple[str, ...],
) -> None:
    base_time = datetime(2026, 8, 27, 1, 0, tzinfo=UTC)
    previous_hash: str | None = None
    rows: list[dict[str, object]] = []
    key_id = "audit-v1"
    key = b"K" * 32
    for index, action_code in enumerate(action_codes, start=1):
        draft = AuditDraft(
            event_id=UUID(int=10_000 + index),
            occurred_at=base_time + timedelta(microseconds=index),
            actor_pseudonym=_actor_for_action(action_code),
            action_code=action_code,
            outcome=_outcome_for_action(action_code),
            reason_code=_reason_for_action(action_code),
            correlation_id=UUID(int=20_000 + index),
            payload_commitment=Commitment(
                algorithm="HMAC-SHA-256",
                key_id="audit-v1",
                value_b64="A" * 43 + "=",
            ),
        )
        values = compute_chain_values(previous_hash, draft, key_id, key)
        rows.append(
            {
                "id": str(UUID(int=30_000 + index)),
                "ordinal": index,
                "previous": previous_hash,
                "public": values.public_hash_hex,
                "key_id": key_id,
                "mac": values.hmac_b64,
                "body": values.canonical_body_json,
                "occurred": utc_storage(draft.occurred_at),
            }
        )
        previous_hash = values.public_hash_hex
    with UnitOfWork(audit_fixture.database.engine) as uow:
        insert = text(
            "INSERT INTO audit_receipts"
            "(id, ordinal, previous_public_hash_hex, public_hash_hex, hmac_key_id, "
            "hmac_b64, canonical_body_json, occurred_at) "
            "VALUES(:id, :ordinal, :previous, :public, :key_id, :mac, :body, :occurred)"
        )
        for row in rows:
            uow.execute(insert, row)
        uow.commit()


def _actor_for_action(action_code: str) -> str:
    if action_code.startswith("provider."):
        return "provider-output"
    if action_code.startswith("auth."):
        return "local-presence"
    return "system"


def _outcome_for_action(action_code: str) -> str:
    if action_code.startswith("provider."):
        return "succeeded"
    if action_code.startswith("auth."):
        return "completed"
    return "completed"


def _reason_for_action(action_code: str) -> str:
    if action_code.startswith("provider."):
        return "validated_assistant_turn"
    if action_code == "auth.local_presence.issued":
        return "local_presence_issued"
    return "system_event"


async def _tamper_cost_ledger_receipt_evidence(case: Any, field: str) -> None:
    if field == "provider_usage_receipt_json":
        assignments = "provider_usage_receipt_json=?"
        values = (
            '{"schema_version":"tuntun.provider-usage-receipt.v1",'
            '"private":"raw child private text"}',
        )
        ignore_checks = False
    elif field == "provider_usage_receipt_key_id":
        assignments = "provider_usage_receipt_key_id=?"
        values = ("sk-live-provider-secret",)
        ignore_checks = False
    elif field == "provider_usage_receipt_hmac_b64":
        assignments = "provider_usage_receipt_hmac_b64=?"
        values = ("raw child private text",)
        ignore_checks = False
    elif field == "accounting_basis":
        assignments = "accounting_basis=?"
        values = ("request_bound_exact",)
        ignore_checks = True
    else:
        raise AssertionError(field)

    async with case.factory() as uow:

        def update(transaction: Any) -> None:
            if ignore_checks:
                transaction.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
            try:
                transaction.exec_driver_sql(
                    f"UPDATE cost_ledger SET {assignments} WHERE reservation_id=?",
                    (*values, str(case.route.budget_reservation_id)),
                )
            finally:
                if ignore_checks:
                    transaction.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")

        await uow.run_sync(update)
        await uow.commit()


async def _tamper_pricing_snapshot_fx_effective_date(case: Any, mutation: str) -> None:
    async with case.factory() as uow:

        def update(transaction: Any) -> None:
            row = (
                transaction.exec_driver_sql(
                    "SELECT price_snapshot_json,pricing_commitment_key_id "
                    "FROM budget_reservations WHERE id=?",
                    (str(case.route.budget_reservation_id),),
                )
                .mappings()
                .one()
            )
            payload = json.loads(row["price_snapshot_json"])
            assert isinstance(payload, dict)
            quote = payload["quote"]
            assert isinstance(quote, dict)
            if mutation == "missing":
                quote.pop("fx_effective_date", None)
            elif mutation == "malformed":
                quote["fx_effective_date"] = "2026/08/01"
            elif mutation == "future":
                quote["fx_effective_date"] = "2999-01-01"
            else:
                raise AssertionError(mutation)
            canonical = canonical_mapping_bytes(payload)
            commitment = commit_private(
                b"e" * 32,
                row["pricing_commitment_key_id"],
                "budget.pricing-snapshot.v1",
                canonical,
            )
            transaction.exec_driver_sql(
                "UPDATE budget_reservations "
                "SET price_snapshot_json=?, pricing_commitment_hmac_b64=? WHERE id=?",
                (
                    canonical.decode("utf-8"),
                    commitment.value_b64,
                    str(case.route.budget_reservation_id),
                ),
            )

        await uow.run_sync(update)
        await uow.commit()
