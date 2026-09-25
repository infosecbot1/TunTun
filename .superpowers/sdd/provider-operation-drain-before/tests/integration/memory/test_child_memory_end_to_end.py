from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import event
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.memory import MemoryKind, MemoryQuery, MemoryReadContext
from tuntun_core.domain.profile import ConsentPurpose

from tests.integration.storage import test_child_trial_consent as consent_support
from tests.integration.storage.conftest import MigratedDatabase, migrated_database
from tests.integration.storage.test_owner_memory_mutations import (
    _owner_memory_runtime,
    _prepare,
    _verify,
)

__all__ = ["migrated_database"]


@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", ["k2", "n1"])
async def test_real_passkey_approved_memory_recall_keeps_original_consent_binding(
    migrated_database: MigratedDatabase,
    profile_class: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _owner_memory_runtime(migrated_database, profile_class) as harness:
        principal = harness.context.principal
        intent, idempotency_key, prepared = await _prepare(harness)
        grant = await _verify(harness, prepared, idempotency_key)
        receipt = await harness.owner.mutations.execute(
            harness.context, intent, idempotency_key, grant.step_up_grant_id
        )
        assert receipt.outcome == "executed"
        assert prepared.prepared_review is not None
        async with harness.factory() as uow:
            stored_action = await harness.actions.action_proposals.reload_validated_in_uow(
                uow, receipt.proposal_id
            )
            await uow.rollback()
        assert stored_action.status == "executed"
        assert stored_action.validated == prepared.proposal
        evidence = stored_action.validated.draft.child_decision_evidence
        assert evidence is not None
        assert getattr(evidence, "original_kind", None) == prepared.prepared_review.content.kind
        # The consumed factor's short lifetime must not become the durable
        # memory's lifetime; the stored approval remains historical evidence.
        recall_at = grant.expires_at + timedelta(seconds=1)
        monkeypatch.setattr(harness.clock, "now", lambda: recall_at)
        query = MemoryQuery(
            household_id=principal.household_id,
            subject_id=harness.child_id,
            kinds=(MemoryKind.PREFERENCE,),
            maximum_sensitivity=Sensitivity.RESTRICTED,
            limit=6,
        )
        context = MemoryReadContext(
            household_id=principal.household_id,
            actor_subject_id=principal.subject_id,
        )
        (record,) = await harness.actions.memory_queries.query(query, context)
        assert record.content == prepared.prepared_review.content
        assert record.subject_id == harness.child_id
        with migrated_database.engine.connect() as connection:
            original_authority = connection.exec_driver_sql(
                "SELECT * FROM memory_record_child_authorities WHERE memory_id=?",
                (str(record.memory_id),),
            ).fetchall()
            assert len(original_authority) == 1
            assert connection.exec_driver_sql(
                "SELECT approval_grant_id,child_consent_receipt_id "
                "FROM memory_record_child_authorities WHERE memory_id=?",
                (str(record.memory_id),),
            ).one() == (str(grant.step_up_grant_id), str(harness.consent.id))

        renewed_at = harness.clock.now() + timedelta(seconds=1)
        monkeypatch.setattr(harness.clock, "now", lambda: renewed_at)
        replacement_command = consent_support._runtime_grant_command(
            harness.keys,
            household_id=principal.household_id,
            guardian_id=principal.subject_id,
            child_id=harness.child_id,
            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
            expected_latest_receipt_id=harness.consent.id,
        )
        replacement = await harness.identity.identity_services.consents.grant(
            replacement_command,
            consent_support._runtime_auth(replacement_command, harness.clock.now()),
        )
        assert replacement.id != harness.consent.id
        assert (
            await harness.identity.identity_services.consents.require_current(
                harness.child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, harness.clock.now()
            )
            == replacement
        )
        body_selects: list[str] = []

        def observe(
            _connection: object,
            _cursor: object,
            statement: str,
            _parameters: object,
            _context: object,
            _executemany: bool,
        ) -> None:
            normalized = " ".join(statement.lower().split())
            if normalized.startswith("select") and "content_json" in normalized:
                body_selects.append(normalized)

        event.listen(migrated_database.engine, "before_cursor_execute", observe)
        try:
            records = await harness.actions.memory_queries.query(query, context)
        finally:
            event.remove(migrated_database.engine, "before_cursor_execute", observe)
        assert (records, body_selects) == ((), [])
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT * FROM memory_record_child_authorities WHERE memory_id=?",
                    (str(record.memory_id),),
                ).fetchall()
                == original_authority
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM memory_records WHERE memory_id=? AND deleted_at IS NULL",
                    (str(record.memory_id),),
                ).scalar_one()
                == 1
            )
