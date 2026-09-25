from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
import pytest_asyncio
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.audit.privacy_receipts import PrivacyAuditReceiptAdapter
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
    PrivacyPostResponseJobRow,
)

from tests.unit.privacy.sqlcipher_support import (
    SqlcipherDatabase,
    migrated_sqlcipher_database,
)

NOW = datetime(2026, 8, 29, 1, 2, 3, 4, tzinfo=UTC)
JOB_ID = UUID(int=91_000)
ACTIVATION_RECEIPT_ID = UUID(int=92_000)
TURN_ID = UUID(int=93_000)


class _Clock:
    def now(self) -> datetime:
        return NOW

    def monotonic(self) -> float:
        return 1.0


@pytest_asyncio.fixture
async def audit_database(tmp_path: Path) -> AsyncIterator[SqlcipherDatabase]:
    async with migrated_sqlcipher_database(tmp_path, "privacy-audit.db") as database:
        yield database


def _claim(
    *,
    job_id: UUID = JOB_ID,
    activation_receipt_id: UUID = ACTIVATION_RECEIPT_ID,
    turn_id: UUID = TURN_ID,
) -> PrivacyPostResponseJobClaim:
    job = PrivacyPostResponseJobRow(
        job_id=job_id,
        activation_receipt_id=activation_receipt_id,
        authority_generation=5,
        activation=PrivacyActivation(source="watchdog", turn_id=turn_id),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=("reachy", "tts"),
        state="processing",
        lease_owner=UUID(int=94_000),
        lease_fence=2,
        lease_heartbeat_at=NOW,
        leased_until=NOW + timedelta(seconds=30),
        attempt_count=1,
        transport_reconciled=True,
        transport_receipt_id=UUID(int=95_000),
        budget_reconciled=True,
        budget_receipt_id=UUID(int=96_000),
        audit_appended=False,
        audit_receipt_id=None,
        recovery_state="queued_job",
        created_at=NOW,
        completed_at=None,
        last_error=None,
    )
    return PrivacyPostResponseJobClaim(
        job=job,
        owner=UUID(int=94_000),
        fence=2,
        leased_until=NOW + timedelta(seconds=30),
    )


def _adapter(database: SqlcipherDatabase) -> PrivacyAuditReceiptAdapter:
    audit = AsyncAuditLedger(
        AuditLedger("audit-hmac-v1", bytes(range(32, 64)), _Clock()),
    )
    return PrivacyAuditReceiptAdapter(
        database.factory,
        audit,
        clock=_Clock(),
        audit_commitment_root=bytes(range(32)),
        audit_commitment_key_id="privacy-audit-payload-v1",
    )


@pytest.mark.asyncio
async def test_privacy_audit_adapter_appends_once_and_returns_effect_receipt(
    audit_database: SqlcipherDatabase,
) -> None:
    claim = _claim()
    adapter = _adapter(audit_database)

    receipt = await adapter.append_privacy_audit(claim)
    duplicate = await adapter.append_privacy_audit(claim)

    assert duplicate == receipt
    assert receipt == PrivacyPostResponseEffectReceipt.for_job(
        claim.job.job_id,
        "audit",
        authority_generation=claim.job.authority_generation,
        downstream_receipt_id=receipt.downstream_receipt_id,
    )
    with audit_database.engine.connect() as connection:
        audit_rows = connection.exec_driver_sql(
            "SELECT id,canonical_body_json FROM audit_receipts"
        ).fetchall()
        marker_count = connection.exec_driver_sql(
            "SELECT COUNT(*) FROM runtime_settings WHERE key=?",
            (f"privacy.audit_effect.{claim.job.job_id}",),
        ).scalar_one()
    assert len(audit_rows) == 1
    assert marker_count == 1
    assert audit_rows[0][0] == str(receipt.downstream_receipt_id)
    assert "privacy.post_response.reconciled" in audit_rows[0][1]
    assert str(claim.job.job_id) in audit_rows[0][1]
    assert "raw child private text" not in audit_rows[0][1]
    assert "memory_id_123" not in audit_rows[0][1]


@pytest.mark.asyncio
async def test_privacy_audit_adapter_rejects_corrupt_idempotency_marker(
    audit_database: SqlcipherDatabase,
) -> None:
    claim = _claim()
    adapter = _adapter(audit_database)
    await adapter.append_privacy_audit(claim)
    with audit_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE runtime_settings SET value_json=? WHERE key=?",
            ('{"bad":true}', f"privacy.audit_effect.{claim.job.job_id}"),
        )

    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
        await adapter.append_privacy_audit(claim)


@pytest.mark.asyncio
async def test_privacy_audit_adapter_rejects_marker_for_different_job(
    audit_database: SqlcipherDatabase,
) -> None:
    claim = _claim()
    other = _claim(
        job_id=UUID(int=91_001),
        activation_receipt_id=UUID(int=92_001),
        turn_id=UUID(int=93_001),
    )
    adapter = _adapter(audit_database)
    await adapter.append_privacy_audit(other)
    with audit_database.engine.begin() as connection:
        foreign_marker = connection.exec_driver_sql(
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (f"privacy.audit_effect.{other.job.job_id}",),
        ).scalar_one()
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (
                f"privacy.audit_effect.{claim.job.job_id}",
                foreign_marker,
                "2026-08-29T01:02:03.000004Z",
            ),
        )

    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
        await adapter.append_privacy_audit(claim)
