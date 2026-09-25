from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.memory import MemoryAudience, MemoryReadContext, MemoryRecord
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlProfileExportSource
from tuntun_core.adapters.sqlcipher.identity_repositories import _consent_from_row
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
from tuntun_core.services.storage_time import utc_storage

from tests.integration.data_lifecycle import test_export_delete as lifecycle

lifecycle_database = lifecycle.lifecycle_database


class _ReceiptVerifier(lifecycle._DetachedChildMemoryConsentVerifier):
    def __init__(
        self,
        database: lifecycle._LifecycleDatabase,
        household_id: UUID,
        after_verified: Callable[[int], None],
    ) -> None:
        super().__init__(database, household_id)
        self._after_verified = after_verified

    async def require_current(
        self,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> ConsentReceipt:
        await super().require_current(subject_id, purpose, now)
        with self._database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT * FROM consent_receipts WHERE household_id=? AND subject_id=? "
                "AND purpose=? ORDER BY created_at DESC LIMIT 1",
                (str(self.household_id), str(subject_id), purpose.value),
            ).one()
        receipt = _consent_from_row(dict(row._mapping))
        self._after_verified(self.detached_calls)
        return receipt


async def _child_records(
    database: lifecycle._LifecycleDatabase,
    count: int = 1,
) -> tuple[UUID, UUID, UUID, tuple[MemoryRecord, ...]]:
    household_id, guardian_id, child_id = uuid4(), uuid4(), uuid4()
    with database.engine.begin() as connection:
        lifecycle._insert_lifecycle_household(connection, household_id=household_id)
        lifecycle._insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=guardian_id,
            profile_class="owner",
            version=3,
        )
        lifecycle._insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=child_id,
            profile_class="k2",
            guardian_id=guardian_id,
            guardian_generation=1,
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(guardian_id), utc_storage(lifecycle.NOW)),
        )
        lifecycle._insert_child_memory_consent(
            connection,
            household_id=household_id,
            child_id=child_id,
            guardian_id=guardian_id,
            guardian_generation=1,
        )
    records = tuple(
        [
            await lifecycle._create_lifecycle_memory(
                database,
                household_id=household_id,
                subject_id=child_id,
                audience=MemoryAudience.GUARDIAN_CHILD,
            )
            for _ in range(count)
        ]
    )
    return household_id, guardian_id, child_id, records


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["body_read", "authorization"])
@pytest.mark.parametrize("change", ["replacement", "expiry", "receipt_fields"])
async def test_child_memory_gate_revalidates_verified_receipt(
    lifecycle_database: lifecycle._LifecycleDatabase,
    operation: str,
    change: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    household_id, guardian_id, child_id, (record,) = await _child_records(lifecycle_database)
    clock = lifecycle._MutableClock(lifecycle.NOW)
    changed = False
    body_reads: list[object] = []

    def change_after_verification(calls: int) -> None:
        nonlocal changed
        if calls != (2 if operation == "body_read" else 1):
            return
        changed = True
        if change == "expiry":
            clock.advance(timedelta(days=31))
            return
        with lifecycle_database.engine.begin() as connection:
            if change == "replacement":
                connection.exec_driver_sql(
                    "INSERT INTO consent_receipts SELECT ?,household_id,subject_id,actor_id,"
                    "guardian_id,guardian_generation,purpose,granted,policy_version,"
                    "disclosure_version,commitment_key_id,receipt_hmac,?,expires_at "
                    "FROM consent_receipts WHERE subject_id=?",
                    (
                        str(uuid4()),
                        utc_storage(lifecycle.NOW + timedelta(seconds=1)),
                        str(child_id),
                    ),
                )
            else:
                connection.exec_driver_sql(
                    "UPDATE consent_receipts SET disclosure_version=? WHERE subject_id=?",
                    ("changed-disclosure", str(child_id)),
                )

    from tuntun_core.adapters.sqlcipher import local_memory

    original_read = local_memory._memory_row_to_record

    def read_body(row: Mapping[str, object]) -> MemoryRecord:
        body_reads.append(row["memory_id"])
        return original_read(row)

    monkeypatch.setattr(local_memory, "_memory_row_to_record", read_body)
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    try:
        queries = LocalMemoryQueryService(
            factory,
            clock,
            child_memory_consents=_ReceiptVerifier(
                lifecycle_database,
                household_id,
                change_after_verification,
            ),
        )
        if operation == "body_read":
            assert (
                await queries.query_for_profile_export(
                    household_id=household_id,
                    subject_id=child_id,
                    actor_subject_id=guardian_id,
                )
                == ()
            )
        else:
            assert not await queries.authorize_record_body(
                record,
                MemoryReadContext(household_id=household_id, actor_subject_id=guardian_id),
            )
    finally:
        await factory.aclose()
    assert changed
    assert body_reads == []


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["owner_generation", "profile_version", "earlier_record"])
async def test_profile_export_final_gate_revalidates_all_selected_authority(
    lifecycle_database: lifecycle._LifecycleDatabase,
    change: str,
) -> None:
    count = 2 if change == "earlier_record" else 1
    household_id, guardian_id, child_id, records = await _child_records(lifecycle_database, count)
    first_record = max(records, key=lambda record: str(record.memory_id))
    changed = False

    def change_after_final_verification(calls: int) -> None:
        nonlocal changed
        if calls != (7 if change == "earlier_record" else 4):
            return
        changed = True
        with lifecycle_database.engine.begin() as connection:
            if change == "owner_generation":
                connection.exec_driver_sql(
                    "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                    (str(household_id),),
                )
                connection.exec_driver_sql(
                    "UPDATE subjects SET authority_generation=2 WHERE id=?",
                    (str(guardian_id),),
                )
            elif change == "profile_version":
                connection.exec_driver_sql(
                    "UPDATE subjects SET version=4 WHERE id=?",
                    (str(child_id),),
                )
            else:
                connection.exec_driver_sql(
                    "UPDATE memory_records SET version=version+1 WHERE memory_id=?",
                    (str(first_record.memory_id),),
                )

    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    keys = lifecycle._task1_test_keys()
    proposal = lifecycle._profile_proposal(
        action_name="profile.export",
        profile_id=child_id,
        household_id=household_id,
        actor_id=guardian_id,
    )
    try:
        source = SqlProfileExportSource(
            factory,
            ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
            memory_queries=LocalMemoryQueryService(
                factory,
                lifecycle._Clock(),
                child_memory_consents=_ReceiptVerifier(
                    lifecycle_database,
                    household_id,
                    change_after_final_verification,
                ),
            ),
            clock=lifecycle._Clock(),
        )
        if change == "earlier_record":
            document = await source.export_profile(child_id, 3, lifecycle._auth(proposal.binding))
            assert str(first_record.memory_id) not in {
                row["memory_id"] for row in document["memories"]["records"]
            }
            assert document["memories"]["redacted_record_count"] == 1
        else:
            with pytest.raises(PermissionError, match="profile_export_not_authorized"):
                await source.export_profile(child_id, 3, lifecycle._auth(proposal.binding))
    finally:
        await factory.aclose()
    assert changed
