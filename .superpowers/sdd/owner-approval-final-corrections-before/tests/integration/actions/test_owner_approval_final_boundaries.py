"""Connected regressions for final-review approval producer/replay boundaries."""

from __future__ import annotations

import pytest
from tuntun_core.domain.profile import Modality, RequestEnrollment

from tests.integration.actions.test_owner_approval_identity_history import (
    _coordinator,
    _decision,
    _events,
    _prepare,
    _rollback_state,
)
from tests.integration.storage.conftest import migrated_database as migrated_database
from tests.integration.storage.test_owner_memory_mutations import _owner_memory_runtime


@pytest.mark.asyncio
async def test_direct_enrollment_cannot_leave_a_real_staged_approval_pending(migrated_database):
    async with _owner_memory_runtime(migrated_database) as h:
        coordinator = _coordinator(h)
        intent, key, prepared, grant = await _prepare(h, coordinator)
        draft = prepared.proposal.draft
        command = RequestEnrollment(
            subject_id=draft.subject_id,
            modality=Modality(draft.modality),
            expected_profile_version=draft.expected_profile_version,
            expected_consent_receipt_id=draft.expected_consent_receipt_id,
            action_binding=prepared.binding,
            reenrollment_days=draft.reenrollment_days,
        )
        proposal_id = prepared.binding.proposal_id
        with h.database.engine.connect() as tx:
            before = _rollback_state(tx, proposal_id, grant, h.child_id)
        try:
            session = await h.identity.identity_services.enrollment_mutations.request(
                command, grant
            )
        except PermissionError:
            # Rejecting the alternate entry must not spend the grant or mutate
            # enrollment/history; the real prepared-action path must still work.
            with h.database.engine.connect() as tx:
                assert _rollback_state(tx, proposal_id, grant, h.child_id) == before
            receipt = await coordinator.execute(h.context, intent, key, grant)
            with h.database.engine.connect() as tx:
                decision = _decision(tx, proposal_id)
                assert decision.receipt_id == receipt.receipt_id
        else:
            # A successful alternative must supply the same authentic decision
            # and durable action result, not silently leave the request pending.
            with h.database.engine.connect() as tx:
                assert _events(tx, proposal_id), "enrollment committed without approval evidence"
                decision = _decision(tx, proposal_id)
                assert decision.enrollment_id == session.id
                assert tx.exec_driver_sql(
                    "SELECT status FROM action_proposals WHERE id=?", (str(proposal_id),)
                ).scalar_one() == "executed"
        assert decision.grant_id == grant
        assert decision.decision_action_id == proposal_id


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ("missing", "bad"))
async def test_real_prepared_replay_rejects_missing_or_bad_original_decision(
    migrated_database, damage
):
    async with _owner_memory_runtime(migrated_database) as h:
        coordinator = _coordinator(h)
        intent, key, prepared, grant = await _prepare(h, coordinator)
        receipt = await coordinator.execute(h.context, intent, key, grant)
        assert await coordinator.execute(h.context, intent, key, grant) == receipt
        proposal_id = prepared.binding.proposal_id
        with h.database.engine.begin() as tx:
            original = _events(tx, proposal_id)
            assert len(original) == 1 and original[0][0] == "decision"
            tx.exec_driver_sql(
                "DELETE FROM action_approval_event_evidence WHERE request_id=?",
                (str(proposal_id),),
            )
            if damage == "bad":
                kind, payload, key_id, _ = original[0]
                tx.exec_driver_sql(
                    "INSERT INTO action_approval_event_evidence "
                    "(request_id,request_version,record_kind,payload,key_id,mac) "
                    "VALUES (?,1,?,?,?,?)",
                    (str(proposal_id), kind, payload, key_id, "A" * 43 + "="),
                )
            damaged = _rollback_state(tx, proposal_id, grant, h.child_id)
        with pytest.raises((ValueError, PermissionError)):
            await coordinator.execute(h.context, intent, key, grant)
        with h.database.engine.connect() as tx:
            assert _rollback_state(tx, proposal_id, grant, h.child_id) == damaged
