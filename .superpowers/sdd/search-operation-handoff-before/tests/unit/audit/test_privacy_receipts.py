from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid5

import pytest
import pytest_asyncio
from tuntun_contracts.audit import AuditDraft, AuditReceipt
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.audit.privacy_receipts import PrivacyAuditReceiptAdapter
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
    PrivacyPostResponseJobRow,
    privacy_effect_idempotency_key,
)
from tuntun_core.services.storage_time import utc_storage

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


class _MutableClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current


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


def _adapter(
    database: SqlcipherDatabase,
    *,
    clock: _Clock | _MutableClock | None = None,
) -> PrivacyAuditReceiptAdapter:
    resolved_clock = clock or _Clock()
    audit = AsyncAuditLedger(
        AuditLedger("audit-hmac-v1", bytes(range(32, 64)), resolved_clock),
    )
    return PrivacyAuditReceiptAdapter(
        database.factory,
        audit,
        clock=resolved_clock,
        audit_commitment_root=bytes(range(32)),
        audit_commitment_key_id="privacy-audit-payload-v1",
    )


def _legacy_v1_draft(
    job: PrivacyPostResponseJobRow,
    *,
    occurred_at: datetime = NOW,
) -> AuditDraft:
    payload = {
        "schema_version": "tuntun.privacy-audit-payload.v1",
        "job_id": job.job_id,
        "activation_receipt_id": job.activation_receipt_id,
        "authority_generation": job.authority_generation,
        "source": job.activation.source,
        "turn_id": job.activation.turn_id,
        "receipt_state": job.receipt_state,
        "local_authority_closed": job.local_authority_closed,
        "edge_acknowledged": job.edge_acknowledged,
        "missing_ack_codes": job.missing_ack_codes,
        "transport_reconciled": job.transport_reconciled,
        "transport_receipt_id": job.transport_receipt_id,
        "budget_reconciled": job.budget_reconciled,
        "budget_receipt_id": job.budget_receipt_id,
        "recovery_state": job.recovery_state,
    }
    return AuditDraft(
        event_id=uuid5(
            job.job_id,
            f"privacy-audit:{job.authority_generation}:{job.activation_receipt_id}",
        ),
        occurred_at=occurred_at,
        actor_pseudonym="privacy-shield",
        action_code="privacy.post_response.reconciled",
        outcome=job.receipt_state,
        reason_code=f"privacy_post_response:{job.recovery_state}",
        correlation_id=job.job_id,
        payload_commitment=commit_private(
            bytes(range(32)),
            "privacy-audit-payload-v1",
            "privacy.audit.payload.v1",
            canonical_mapping_bytes(payload),
        ),
    )


async def _seed_legacy_v1(
    database: SqlcipherDatabase,
    job: PrivacyPostResponseJobRow,
) -> AuditReceipt:
    audit = AsyncAuditLedger(AuditLedger("audit-hmac-v1", bytes(range(32, 64)), _Clock()))
    draft = _legacy_v1_draft(job)
    async with database.factory() as uow:
        receipt = await audit.append(uow, draft)

        def insert_marker(transaction: object) -> None:
            transaction.exec_driver_sql(  # type: ignore[attr-defined]
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (
                    f"privacy.audit_effect.{job.job_id}",
                    canonical_bytes(receipt).decode("utf-8"),
                    utc_storage(NOW),
                ),
            )

        await uow.run_sync(insert_marker)
        await uow.commit()
    return receipt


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
    assert "privacy.post_response.request_recorded" in audit_rows[0][1]
    assert str(claim.job.job_id) in audit_rows[0][1]
    assert "raw child private text" not in audit_rows[0][1]
    assert "memory_id_123" not in audit_rows[0][1]


@pytest.mark.asyncio
async def test_privacy_audit_adapter_replays_after_effect_flags_advance(
    audit_database: SqlcipherDatabase,
) -> None:
    advanced_claim = _claim()
    initial_claim = replace(
        advanced_claim,
        job=replace(
            advanced_claim.job,
            transport_reconciled=False,
            transport_receipt_id=None,
            budget_reconciled=False,
            budget_receipt_id=None,
        ),
    )
    adapter = _adapter(audit_database)

    first = await adapter.append_privacy_audit(initial_claim)
    replayed = await adapter.append_privacy_audit(advanced_claim)

    assert replayed == first
    with audit_database.engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM audit_receipts").scalar_one() == 1


@pytest.mark.asyncio
async def test_privacy_audit_row_api_writes_immutable_v2_request_record(
    audit_database: SqlcipherDatabase,
) -> None:
    job = _claim().job
    adapter = _adapter(audit_database)

    receipt = await adapter.append_privacy_once(
        job,
        idempotency_key=privacy_effect_idempotency_key(job.job_id, "audit"),
    )

    with audit_database.engine.connect() as connection:
        body = connection.exec_driver_sql(
            "SELECT canonical_body_json FROM audit_receipts WHERE id=?",
            (str(receipt.downstream_receipt_id),),
        ).scalar_one()
    assert "privacy.post_response.request_recorded" in body
    expected_payload = {
        "schema_version": "tuntun.privacy-audit-payload.v2",
        "job_id": job.job_id,
        "activation_receipt_id": job.activation_receipt_id,
        "authority_generation": str(job.authority_generation),
        "source": job.activation.source,
        "turn_id": job.activation.turn_id,
        "receipt_state": job.receipt_state,
        "local_authority_closed": job.local_authority_closed,
        "edge_acknowledged": job.edge_acknowledged,
        "missing_ack_codes": job.missing_ack_codes,
        "recovery_state": job.recovery_state,
        "created_at": job.created_at,
    }
    expected_commitment = commit_private(
        bytes(range(32)),
        "privacy-audit-payload-v1",
        "privacy.audit.payload.v2",
        canonical_mapping_bytes(expected_payload),
    )
    assert expected_commitment.value_b64 in body
    assert str(job.transport_receipt_id) not in body
    assert str(job.budget_receipt_id) not in body
    assert "transport_reconciled" not in body
    assert "budget_reconciled" not in body


class _ForbiddenUnitOfWorkFactory:
    def __call__(self) -> None:
        raise AssertionError("unit of work must not open")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("job", "key", "error", "message"),
    (
        (object(), "invalid", TypeError, "privacy post-response job row must be exact"),
        (_claim().job, object(), ValueError, "privacy_audit_idempotency_key"),
        (_claim().job, "invalid", ValueError, "privacy_audit_idempotency_key"),
    ),
)
async def test_privacy_audit_row_api_rejects_invalid_boundary_before_uow(
    job: object,
    key: object,
    error: type[Exception],
    message: str,
) -> None:
    adapter = PrivacyAuditReceiptAdapter(
        _ForbiddenUnitOfWorkFactory(),  # type: ignore[arg-type]
        AsyncAuditLedger(AuditLedger("audit-hmac-v1", bytes(range(32, 64)), _Clock())),
        clock=_Clock(),
        audit_commitment_root=bytes(range(32)),
        audit_commitment_key_id="privacy-audit-payload-v1",
    )

    with pytest.raises(error, match=message):
        await adapter.append_privacy_once(job, idempotency_key=key)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_privacy_audit_v2_supports_native_generation_above_jcs_safe_integer(
    audit_database: SqlcipherDatabase,
) -> None:
    job = replace(_claim().job, authority_generation=2**63 + 17)
    adapter = _adapter(audit_database)
    key = privacy_effect_idempotency_key(job.job_id, "audit")

    first = await adapter.append_privacy_once(job, idempotency_key=key)
    replayed = await adapter.append_privacy_once(job, idempotency_key=key)

    assert replayed == first
    with audit_database.engine.connect() as connection:
        body = connection.exec_driver_sql(
            "SELECT canonical_body_json FROM audit_receipts"
        ).scalar_one()
    expected_payload = {
        "schema_version": "tuntun.privacy-audit-payload.v2",
        "job_id": job.job_id,
        "activation_receipt_id": job.activation_receipt_id,
        "authority_generation": str(job.authority_generation),
        "source": job.activation.source,
        "turn_id": job.activation.turn_id,
        "receipt_state": job.receipt_state,
        "local_authority_closed": job.local_authority_closed,
        "edge_acknowledged": job.edge_acknowledged,
        "missing_ack_codes": job.missing_ack_codes,
        "recovery_state": job.recovery_state,
        "created_at": job.created_at,
    }
    expected_commitment = commit_private(
        bytes(range(32)),
        "privacy-audit-payload-v1",
        "privacy.audit.payload.v2",
        canonical_mapping_bytes(expected_payload),
    )
    assert expected_commitment.value_b64 in body
    assert str(job.authority_generation) not in body


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "replacement"),
    (
        ("activation_receipt_id", UUID(int=192_000)),
        ("authority_generation", 6),
        ("activation", PrivacyActivation(source="owner_console", turn_id=TURN_ID)),
        ("activation", PrivacyActivation(source="watchdog", turn_id=UUID(int=193_000))),
        ("receipt_state", "active"),
        ("local_authority_closed", False),
        ("edge_acknowledged", True),
        ("missing_ack_codes", ("camera",)),
        ("recovery_state", "global_sweep_required"),
        ("created_at", NOW + timedelta(seconds=1)),
    ),
)
async def test_privacy_audit_v2_replay_rejects_changed_immutable_fact(
    audit_database: SqlcipherDatabase,
    field: str,
    replacement: object,
) -> None:
    job = _claim().job
    adapter = _adapter(audit_database)
    key = privacy_effect_idempotency_key(job.job_id, "audit")
    await adapter.append_privacy_once(job, idempotency_key=key)
    changed = replace(job, **{field: replacement})

    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
        await adapter.append_privacy_once(changed, idempotency_key=key)


@pytest.mark.asyncio
async def test_privacy_audit_v2_replay_ignores_mutable_worker_fields(
    audit_database: SqlcipherDatabase,
) -> None:
    initial = replace(
        _claim().job,
        state="pending",
        lease_owner=None,
        lease_fence=0,
        lease_heartbeat_at=None,
        leased_until=None,
        attempt_count=0,
        transport_reconciled=False,
        transport_receipt_id=None,
        budget_reconciled=False,
        budget_receipt_id=None,
        audit_appended=False,
        audit_receipt_id=None,
        completed_at=None,
        last_error=None,
    )
    key = privacy_effect_idempotency_key(initial.job_id, "audit")
    clock = _MutableClock(NOW)
    adapter = _adapter(audit_database, clock=clock)
    first = await adapter.append_privacy_once(initial, idempotency_key=key)
    clock.current = NOW + timedelta(days=1)
    advanced = replace(
        _claim().job,
        state="completed",
        lease_owner=UUID(int=194_000),
        lease_fence=99,
        lease_heartbeat_at=NOW + timedelta(minutes=1),
        leased_until=NOW + timedelta(minutes=2),
        attempt_count=8,
        audit_appended=True,
        audit_receipt_id=first.downstream_receipt_id,
        completed_at=NOW + timedelta(minutes=3),
        last_error="prior retry",
    )

    replayed = await adapter.append_privacy_once(advanced, idempotency_key=key)

    assert replayed == first


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("transport_at_write", "budget_at_write"),
    ((False, False), (False, True), (True, False), (True, True)),
)
async def test_privacy_audit_accepts_each_exact_legacy_v1_monotonic_snapshot(
    audit_database: SqlcipherDatabase,
    transport_at_write: bool,
    budget_at_write: bool,
) -> None:
    current = _claim().job
    historical = replace(
        current,
        transport_reconciled=transport_at_write,
        transport_receipt_id=current.transport_receipt_id if transport_at_write else None,
        budget_reconciled=budget_at_write,
        budget_receipt_id=current.budget_receipt_id if budget_at_write else None,
    )
    legacy_receipt = await _seed_legacy_v1(audit_database, historical)
    adapter = _adapter(audit_database)

    replayed = await adapter.append_privacy_once(
        current,
        idempotency_key=privacy_effect_idempotency_key(current.job_id, "audit"),
    )

    assert replayed.downstream_receipt_id == legacy_receipt.receipt_id
    with audit_database.engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM audit_receipts").scalar_one() == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "replacement"),
    (
        ("activation_receipt_id", UUID(int=192_000)),
        ("authority_generation", 6),
        ("activation", PrivacyActivation(source="owner_console", turn_id=TURN_ID)),
        ("activation", PrivacyActivation(source="watchdog", turn_id=UUID(int=193_000))),
        ("receipt_state", "active"),
        ("local_authority_closed", False),
        ("edge_acknowledged", True),
        ("missing_ack_codes", ("camera",)),
        ("recovery_state", "global_sweep_required"),
    ),
)
async def test_privacy_audit_legacy_v1_replay_rejects_changed_committed_fact(
    audit_database: SqlcipherDatabase,
    field: str,
    replacement: object,
) -> None:
    historical = _claim().job
    legacy_receipt = await _seed_legacy_v1(audit_database, historical)
    with audit_database.engine.connect() as connection:
        before = connection.exec_driver_sql(
            "SELECT id,canonical_body_json FROM audit_receipts"
        ).fetchall()
    changed = replace(historical, **{field: replacement})

    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
        await _adapter(audit_database).append_privacy_once(
            changed,
            idempotency_key=privacy_effect_idempotency_key(changed.job_id, "audit"),
        )

    with audit_database.engine.connect() as connection:
        after = connection.exec_driver_sql(
            "SELECT id,canonical_body_json FROM audit_receipts"
        ).fetchall()
    assert after == before
    assert after == [
        (
            str(legacy_receipt.receipt_id),
            canonical_bytes(_legacy_v1_draft(historical)).decode("utf-8"),
        )
    ]


@pytest.mark.asyncio
async def test_privacy_audit_legacy_v1_replay_does_not_bind_created_at(
    audit_database: SqlcipherDatabase,
) -> None:
    historical = _claim().job
    legacy_receipt = await _seed_legacy_v1(audit_database, historical)
    current = replace(historical, created_at=historical.created_at + timedelta(seconds=1))

    replayed = await _adapter(audit_database).append_privacy_once(
        current,
        idempotency_key=privacy_effect_idempotency_key(current.job_id, "audit"),
    )

    assert replayed.downstream_receipt_id == legacy_receipt.receipt_id
    with audit_database.engine.connect() as connection:
        rows = connection.exec_driver_sql(
            "SELECT id,canonical_body_json FROM audit_receipts"
        ).fetchall()
    assert rows == [
        (
            str(legacy_receipt.receipt_id),
            canonical_bytes(_legacy_v1_draft(historical)).decode("utf-8"),
        )
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("effect", ("transport", "budget"))
async def test_privacy_audit_rejects_legacy_v1_effect_flag_regression(
    audit_database: SqlcipherDatabase,
    effect: str,
) -> None:
    historical = _claim().job
    await _seed_legacy_v1(audit_database, historical)
    current = replace(
        historical,
        **{
            f"{effect}_reconciled": False,
            f"{effect}_receipt_id": None,
        },
    )

    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
        await _adapter(audit_database).append_privacy_once(
            current,
            idempotency_key=privacy_effect_idempotency_key(current.job_id, "audit"),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("effect", ("transport", "budget"))
async def test_privacy_audit_rejects_legacy_v1_changed_effect_receipt_id(
    audit_database: SqlcipherDatabase,
    effect: str,
) -> None:
    historical = _claim().job
    await _seed_legacy_v1(audit_database, historical)
    current = replace(historical, **{f"{effect}_receipt_id": UUID(int=296_000)})

    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
        await _adapter(audit_database).append_privacy_once(
            current,
            idempotency_key=privacy_effect_idempotency_key(current.job_id, "audit"),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("effect", "flag", "receipt_id"),
    (
        ("transport", True, None),
        ("transport", False, UUID(int=395_000)),
        ("budget", True, None),
        ("budget", False, UUID(int=396_000)),
    ),
)
async def test_privacy_audit_rejects_malformed_legacy_v1_effect_pair(
    audit_database: SqlcipherDatabase,
    effect: str,
    flag: bool,
    receipt_id: UUID | None,
) -> None:
    historical = _claim().job
    await _seed_legacy_v1(audit_database, historical)
    malformed = replace(
        historical,
        **{
            f"{effect}_reconciled": flag,
            f"{effect}_receipt_id": receipt_id,
        },
    )

    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
        await _adapter(audit_database).append_privacy_once(
            malformed,
            idempotency_key=privacy_effect_idempotency_key(malformed.job_id, "audit"),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("corruption", ("missing_receipt", "corrupt_body"))
async def test_privacy_audit_rejects_missing_or_corrupt_bound_ledger_body(
    audit_database: SqlcipherDatabase,
    corruption: str,
) -> None:
    claim = _claim()
    adapter = _adapter(audit_database)
    receipt = await adapter.append_privacy_audit(claim)
    with audit_database.engine.begin() as connection:
        if corruption == "missing_receipt":
            connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_receipts_no_delete")
            connection.exec_driver_sql(
                "DELETE FROM audit_receipts WHERE id=?",
                (str(receipt.downstream_receipt_id),),
            )
        else:
            connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_receipts_no_update")
            connection.exec_driver_sql(
                "UPDATE audit_receipts SET canonical_body_json=? WHERE id=?",
                ("{}", str(receipt.downstream_receipt_id)),
            )

    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
        await adapter.append_privacy_audit(claim)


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
