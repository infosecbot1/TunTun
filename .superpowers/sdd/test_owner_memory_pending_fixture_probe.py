from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.actions import MemoryActionDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.memory import ProposalContext

from tests.integration.storage.conftest import MigratedDatabase, migrated_database
from tests.integration.storage.test_owner_memory_mutations import (
    _owner_memory_runtime,
    _prepare,
    _verify,
)

__all__ = ["migrated_database"]


@pytest.mark.asyncio
async def test_pending_delete_fixture_uses_actual_authenticated_staging(
    migrated_database: MigratedDatabase,
) -> None:
    async with _owner_memory_runtime(migrated_database) as harness:
        intent, idempotency_key, prepared = await _prepare(harness)
        grant = await _verify(harness, prepared, idempotency_key)
        receipt = await harness.owner.mutations.execute(
            harness.context, intent, idempotency_key, grant.step_up_grant_id
        )
        assert receipt.outcome == "executed"
        evidence = prepared.proposal.draft.child_decision_evidence
        assert evidence is not None and evidence.result_memory_id is not None
        principal = harness.context.principal
        context = ProposalContext(
            household_id=principal.household_id,
            subject_id=principal.subject_id,
            actor_subject_id=principal.subject_id,
            session_id=principal.admin_session_id,
            turn_id=uuid4(),
        )
        parameters = {
            "subject_id": harness.child_id,
            "memory_id": evidence.result_memory_id,
            "expected_version": 1,
        }
        draft = MemoryActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            action_name="memory.delete",
            resource_type="memory",
            resource_id=evidence.result_memory_id,
            parameters_commitment=harness.actions.action_parameter_commitments.commit_private(
                "action.parameters", canonical_mapping_bytes(parameters)
            ),
            uncertainty_micros=0,
            expires_at=harness.clock.now() + timedelta(minutes=2),
            idempotency_key=uuid4(),
            subject_id=harness.child_id,
            memory_id=evidence.result_memory_id,
            expected_version=1,
        )
        async with harness.factory() as uow:
            source_id = await harness.actions.local_action_sources.issue_in_uow(
                uow, context, origin="admin"
            )
            await uow.commit()
        harness.actions.action_provenance.attach_local(
            draft, context, source_receipt_id=source_id, origin="admin"
        )
        staged = await harness.actions.action_proposals.stage(draft, context)
        async with harness.factory() as uow:
            loaded = await harness.actions.action_proposals.reload_validated_in_uow(
                uow, staged.proposal_id
            )
            await uow.rollback()
        assert loaded == staged
        assert loaded.status == "pending"
        assert loaded.validated.binding.subject_id == principal.subject_id
        assert loaded.validated.draft.subject_id == harness.child_id
        assert loaded.validated.binding.subject_id != loaded.validated.draft.subject_id
        assert loaded.validated.draft.expected_version == 1
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT deleted_at FROM memory_records WHERE memory_id=?",
                    (str(evidence.result_memory_id),),
                ).scalar_one()
                is None
            )
