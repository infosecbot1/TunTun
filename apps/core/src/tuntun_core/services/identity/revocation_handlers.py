from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.policy import AuthContext
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
from tuntun_core.services.actions.approval_closure_port import ApprovalClosureHistoryPort
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_MANAGED_ERASURE_STORES = ("sqlcipher_wal", "managed_backup")


class AuditLedgerPort(Protocol):
    async def append(self, uow: IdentityUnitOfWork, draft: AuditDraft) -> None: ...


class ChildMemoryConsentRevocationHandler:
    """Expire pending child-memory work captured under the replaced receipt."""

    def __init__(self, *, closures: ApprovalClosureHistoryPort) -> None:
        self._closures = closures

    async def apply_in_uow(
        self,
        uow: IdentityUnitOfWork,
        receipt: ConsentReceipt,
        auth: AuthContext,
        now: datetime,
        *,
        replaced_receipt_id: UUID,
    ) -> None:
        if (
            receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
            or receipt.granted
            or type(replaced_receipt_id) is not UUID
            or receipt.id == replaced_receipt_id
            or receipt.guardian_id is None
            or receipt.actor_id != receipt.guardian_id
            or auth.subject_id != receipt.actor_id
        ):
            raise RuntimeError("child_memory_consent_revocation_input_mismatch")

        def expire_captured_work(tx: UnitOfWorkProtocol) -> None:
            memory_rows = tx.exec_driver_sql(
                "SELECT proposal_id,proposal_version FROM memory_proposals "
                "WHERE status='pending' AND household_id=? AND subject_id=? "
                "AND EXISTS(SELECT 1 FROM memory_proposal_child_authorities AS authority "
                "WHERE authority.proposal_id=memory_proposals.proposal_id "
                "AND authority.proposal_version=memory_proposals.proposal_version "
                "AND authority.household_id=? AND authority.subject_id=? "
                "AND authority.child_consent_receipt_id=? AND authority.guardian_id=?)",
                (
                    str(receipt.household_id),
                    str(receipt.subject_id),
                    str(receipt.household_id),
                    str(receipt.subject_id),
                    str(replaced_receipt_id),
                    str(receipt.guardian_id),
                ),
            ).fetchall()
            action_rows = tx.exec_driver_sql(
                "SELECT DISTINCT action.id,action.admin_session_id,action.idempotency_key "
                "FROM action_proposals AS action "
                "JOIN memory_proposals AS memory ON memory.proposal_id=action.resource_id "
                "JOIN memory_proposal_child_authorities AS authority "
                "ON authority.proposal_id=memory.proposal_id "
                "AND authority.proposal_version=memory.proposal_version "
                "WHERE memory.status='pending' AND memory.household_id=? "
                "AND memory.subject_id=? AND authority.household_id=? "
                "AND authority.subject_id=? AND authority.child_consent_receipt_id=? "
                "AND authority.guardian_id=? AND action.status='pending' "
                "AND action.household_id=? AND action.subject_id=? "
                "AND action.resource_type='memory' "
                "AND action.action_name IN "
                "('memory.approve','memory.edit_approve','memory.reject')",
                (
                    str(receipt.household_id),
                    str(receipt.subject_id),
                    str(receipt.household_id),
                    str(receipt.subject_id),
                    str(replaced_receipt_id),
                    str(receipt.guardian_id),
                    str(receipt.household_id),
                    str(receipt.guardian_id),
                ),
            ).fetchall()
            for action_id, admin_session_id, idempotency_key in action_rows:
                if admin_session_id is not None:
                    tx.exec_driver_sql(
                        "UPDATE prepared_mutations SET state='expired' "
                        "WHERE state='open' AND proposal_id=? AND admin_session_id=? "
                        "AND idempotency_key=? AND grant_id IS NULL AND claim_id IS NULL "
                        "AND provider_name IS NULL AND receipt_id IS NULL "
                        "AND executed_at IS NULL "
                        "AND NOT EXISTS(SELECT 1 FROM action_execution_claims AS claim "
                        "WHERE claim.proposal_id=prepared_mutations.proposal_id) "
                        "AND NOT EXISTS(SELECT 1 FROM action_receipts AS receipt_row "
                        "WHERE receipt_row.proposal_id=prepared_mutations.proposal_id)",
                        (action_id, admin_session_id, idempotency_key),
                    )
                selected = tx.exec_driver_sql(
                    "SELECT id,1 FROM action_proposals "
                    "WHERE id=? AND household_id=? AND subject_id=? AND status='pending' "
                    "AND resource_type='memory' "
                    "AND action_name IN "
                    "('memory.approve','memory.edit_approve','memory.reject') "
                    "AND execution_receipt_id IS NULL "
                    "AND NOT EXISTS(SELECT 1 FROM action_execution_claims AS claim "
                    "WHERE claim.proposal_id=action_proposals.id) "
                    "AND NOT EXISTS(SELECT 1 FROM action_receipts AS receipt_row "
                    "WHERE receipt_row.proposal_id=action_proposals.id)",
                    (
                        action_id,
                        str(receipt.household_id),
                        str(receipt.guardian_id),
                    ),
                ).fetchone()
                tx.exec_driver_sql(
                    "UPDATE action_proposals SET status='expired' "
                    "WHERE id=? AND household_id=? AND subject_id=? AND status='pending' "
                    "AND resource_type='memory' "
                    "AND action_name IN "
                    "('memory.approve','memory.edit_approve','memory.reject') "
                    "AND execution_receipt_id IS NULL "
                    "AND NOT EXISTS(SELECT 1 FROM action_execution_claims AS claim "
                    "WHERE claim.proposal_id=action_proposals.id) "
                    "AND NOT EXISTS(SELECT 1 FROM action_receipts AS receipt_row "
                    "WHERE receipt_row.proposal_id=action_proposals.id)",
                    (
                        action_id,
                        str(receipt.household_id),
                        str(receipt.guardian_id),
                    ),
                )
                if selected is not None:
                    raw_id, raw_version = selected
                    if type(raw_id) is not str or type(raw_version) is not int or raw_version != 1:
                        raise ValueError("invalid closure source identity")
                    request_id = UUID(raw_id)
                    if str(request_id) != raw_id:
                        raise ValueError("invalid closure source identity")
                    self._closures.preserve_first_closure_in_tx(
                        tx,
                        namespace="action",
                        request_id=request_id,
                        request_version=raw_version,
                        household_id=receipt.household_id,
                        cause="consent_revoked",
                        actor_subject_id=receipt.actor_id,
                        closed_at=now,
                    )
            tx.exec_driver_sql(
                "UPDATE memory_proposals SET status='expired',decided_at=?,"
                "decided_by_subject_id=?,decision_grant_id=NULL "
                "WHERE status='pending' AND household_id=? AND subject_id=? "
                "AND EXISTS(SELECT 1 FROM memory_proposal_child_authorities AS authority "
                "WHERE authority.proposal_id=memory_proposals.proposal_id "
                "AND authority.proposal_version=memory_proposals.proposal_version "
                "AND authority.household_id=? AND authority.subject_id=? "
                "AND authority.child_consent_receipt_id=? AND authority.guardian_id=?)",
                (
                    utc_storage(now),
                    str(receipt.actor_id),
                    str(receipt.household_id),
                    str(receipt.subject_id),
                    str(receipt.household_id),
                    str(receipt.subject_id),
                    str(replaced_receipt_id),
                    str(receipt.guardian_id),
                ),
            )
            for raw_id, raw_version in memory_rows:
                if type(raw_id) is not str or type(raw_version) is not int or raw_version != 1:
                    raise ValueError("invalid closure source identity")
                request_id = UUID(raw_id)
                if str(request_id) != raw_id:
                    raise ValueError("invalid closure source identity")
                self._closures.preserve_first_closure_in_tx(
                    tx,
                    namespace="memory",
                    request_id=request_id,
                    request_version=raw_version,
                    household_id=receipt.household_id,
                    cause="consent_revoked",
                    actor_subject_id=receipt.actor_id,
                    closed_at=now,
                )
            return None

        await uow.run_sync(expire_captured_work)


class BiometricConsentRevocationHandler:
    """Cancel active ceremonies and revoke face/voice templates for a consent revoke."""

    _MODALITIES = {
        ConsentPurpose.FACE: "face",
        ConsentPurpose.VOICE: "voice",
    }

    def __init__(self, audit_ledger: AuditLedgerPort) -> None:
        self._audit = audit_ledger

    async def apply_in_uow(
        self,
        uow: IdentityUnitOfWork,
        receipt: ConsentReceipt,
        auth: AuthContext,
        now: datetime,
        *,
        replaced_receipt_id: UUID,
    ) -> None:
        del auth, replaced_receipt_id
        modality = self._MODALITIES.get(receipt.purpose)
        if modality is None:
            raise RuntimeError("biometric_consent_revocation_purpose_mismatch")
        await uow.enrollments.cancel_subject_modality(receipt.subject_id, modality, now)
        revoked = await uow.biometric_templates.revoke_subject_modality(
            receipt.subject_id,
            modality,
            now,
        )
        await uow.sessions.invalidate_identity_subject(
            receipt.subject_id,
            "biometric_consent_revoked",
            now,
        )
        for template in revoked:
            await self._audit.append(
                uow,
                uow.biometric_templates.managed_erasure_requested_audit(
                    template,
                    stores=_MANAGED_ERASURE_STORES,
                    requested_at=now,
                ),
            )
