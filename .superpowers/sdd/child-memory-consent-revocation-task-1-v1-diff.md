# child-memory-consent-revocation incremental review task-1-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index 495b22e..abbc21e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -193,21 +193,24 @@ from tuntun_core.services.identity.consent import (
     IdentityMutationCoordinator,
 )
 from tuntun_core.services.identity.enrollment import (
     EnrollmentMutationCoordinator,
     EnrollmentService,
 )
 from tuntun_core.services.identity.guest_cloud_consent import (
     GuestCloudConsentBootstrapService,
 )
 from tuntun_core.services.identity.profiles import ProfileService
-from tuntun_core.services.identity.revocation_handlers import BiometricConsentRevocationHandler
+from tuntun_core.services.identity.revocation_handlers import (
+    BiometricConsentRevocationHandler,
+    ChildMemoryConsentRevocationHandler,
+)
 from tuntun_core.services.identity.runtime import (
     HmacReceiptSigner,
     IdentityAuditLedger,
     IdentityUnitOfWorkContextFactory,
     PrivateCommitmentService,
     SqlIdentityMutationScope,
     Task1ConsentRevocationAuditMapper,
     Task1IdentityKeyBundle,
     Task1IdentityKeyProviderPort,
     Task1IdentityMutationServices,
@@ -3596,28 +3599,30 @@ def _build_task1_identity_services(
     binding_verifier = ActionBindingVerifier()
     audit_commitments = PrivateCommitmentService(keys.audit_payload)
     cloud_route_revocation = CloudRouteConsentRevocationHandler(
         _DiscardingCloudRouteRevocation(SqlProviderRouteAuthorityRevocation())
     )
     search_route_revocation = SearchRouteConsentRevocationHandler(
         SqlSearchRouteAuthorizations(),
         search_route_revocation_effects,
     )
     biometric_revocation = BiometricConsentRevocationHandler(identity_audit_ledger)
+    child_memory_revocation = ChildMemoryConsentRevocationHandler()
     consent_revocations = ConsentRevocationCascade(
         {
             ConsentPurpose.FACE: biometric_revocation,
             ConsentPurpose.VOICE: biometric_revocation,
             ConsentPurpose.CLOUD_STT: cloud_route_revocation,
             ConsentPurpose.CLOUD_REASONING: cloud_route_revocation,
             ConsentPurpose.CLOUD_TTS: cloud_route_revocation,
             ConsentPurpose.WEB_SEARCH: search_route_revocation,
+            ConsentPurpose.CHILD_DURABLE_MEMORY: child_memory_revocation,
         },
         Task1ConsentRevocationAuditMapper(audit_commitments),
         identity_audit_ledger,
     )
     consents = ConsentService(
         identity_uow_factory,
         mutation_scope,
         identity_audit_ledger,
         receipt_signer,
         parameter_verifier,

## apps/core/src/tuntun_core/services/identity/consent.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/apps/core/src/tuntun_core/services/identity/consent.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/identity/consent.py
index 92ac38e..19a0da5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/apps/core/src/tuntun_core/services/identity/consent.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/identity/consent.py
@@ -85,20 +85,22 @@ class ReceiptSignerPort(Protocol):
     ) -> bool: ...
 
 
 class ConsentRevocationHandlerPort(Protocol):
     async def apply_in_uow(
         self,
         uow: IdentityUnitOfWork,
         receipt: ConsentReceipt,
         auth: AuthContext,
         now: datetime,
+        *,
+        replaced_receipt_id: UUID,
     ) -> None: ...
 
 
 class ConsentRevocationAuditMapperPort(Protocol):
     def revoked(self, event: object, auth: AuthContext) -> AuditDraft: ...
 
 
 class RouteAuthorizationRevocationPort(Protocol):
     async def invalidate_subject_purpose_in_uow(
         self,
@@ -335,21 +337,27 @@ class ConsentService:
             now=now,
             expires_at=now,
             commitment_key_id=key_id,
             receipt_hmac=receipt_hmac,
         )
         await uow.consent_receipts.append_replacing_current(
             receipt,
             expected_latest_receipt_id=current.id,
             auth=auth,
         )
-        await self._revocations.apply_in_uow(uow, receipt, auth, now)
+        await self._revocations.apply_in_uow(
+            uow,
+            receipt,
+            auth,
+            now,
+            replaced_receipt_id=current.id,
+        )
         await self._audit.append(uow, uow.consent_receipts.audit_draft(receipt, auth))
         return receipt
 
     async def revoke_in_uow(
         self,
         uow: IdentityUnitOfWork,
         command: RevokeConsent,
         auth: AuthContext,
     ) -> ConsentReceipt:
         if self._scope.require_active_uow() is not uow:
@@ -554,22 +562,24 @@ class ConsentService:
 class CloudRouteConsentRevocationHandler:
     def __init__(self, route_authorizations: RouteAuthorizationRevocationPort) -> None:
         self._routes = route_authorizations
 
     async def apply_in_uow(
         self,
         uow: IdentityUnitOfWork,
         receipt: ConsentReceipt,
         auth: AuthContext,
         now: datetime,
+        *,
+        replaced_receipt_id: UUID,
     ) -> None:
-        del auth
+        del auth, replaced_receipt_id
         await self._routes.invalidate_subject_purpose_in_uow(
             uow,
             receipt.subject_id,
             receipt.purpose.value,
             now,
         )
 
 
 class ConsentRevocationCascade:
     def __init__(
@@ -581,24 +591,32 @@ class ConsentRevocationCascade:
         self._handlers = dict(handlers)
         self._audit_mapper = audit_mapper
         self._audit = audit_ledger
 
     async def apply_in_uow(
         self,
         uow: IdentityUnitOfWork,
         receipt: ConsentReceipt,
         auth: AuthContext,
         now: datetime,
+        *,
+        replaced_receipt_id: UUID,
     ) -> None:
         handler = self._handlers.get(receipt.purpose)
         if handler is not None:
-            await handler.apply_in_uow(uow, receipt, auth, now)
+            await handler.apply_in_uow(
+                uow,
+                receipt,
+                auth,
+                now,
+                replaced_receipt_id=replaced_receipt_id,
+            )
         event = uow.consent_receipts.identity_consent_revoked_event(receipt, now)
         await self._audit.append(uow, self._audit_mapper.revoked(event, auth))
 
 
 class GuestSessionConsentService:
     def __init__(
         self,
         uow_factory: IdentityUnitOfWorkFactory,
         audit_ledger: AuditLedgerPort,
         receipt_signer: ReceiptSignerPort,

## apps/core/src/tuntun_core/services/identity/revocation_handlers.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/apps/core/src/tuntun_core/services/identity/revocation_handlers.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/identity/revocation_handlers.py
index 0217713..e0fc2d1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/apps/core/src/tuntun_core/services/identity/revocation_handlers.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/identity/revocation_handlers.py
@@ -1,46 +1,157 @@
 from __future__ import annotations
 
 from datetime import datetime
 from typing import Protocol
+from uuid import UUID
 
 from tuntun_contracts.audit import AuditDraft
 from tuntun_contracts.policy import AuthContext
 from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
+from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
+from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
 
 _MANAGED_ERASURE_STORES = ("sqlcipher_wal", "managed_backup")
 
 
 class AuditLedgerPort(Protocol):
     async def append(self, uow: IdentityUnitOfWork, draft: AuditDraft) -> None: ...
 
 
+class ChildMemoryConsentRevocationHandler:
+    """Expire pending child-memory work captured under the replaced receipt."""
+
+    async def apply_in_uow(
+        self,
+        uow: IdentityUnitOfWork,
+        receipt: ConsentReceipt,
+        auth: AuthContext,
+        now: datetime,
+        *,
+        replaced_receipt_id: UUID,
+    ) -> None:
+        if (
+            receipt.purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY
+            or receipt.granted
+            or type(replaced_receipt_id) is not UUID
+            or receipt.id == replaced_receipt_id
+            or receipt.guardian_id is None
+            or receipt.actor_id != receipt.guardian_id
+            or auth.subject_id != receipt.actor_id
+        ):
+            raise RuntimeError("child_memory_consent_revocation_input_mismatch")
+
+        def expire_captured_work(tx: UnitOfWorkProtocol) -> None:
+            action_rows = tx.exec_driver_sql(
+                "SELECT DISTINCT action.id,action.admin_session_id,action.idempotency_key "
+                "FROM action_proposals AS action "
+                "JOIN memory_proposals AS memory ON memory.proposal_id=action.resource_id "
+                "JOIN memory_proposal_child_authorities AS authority "
+                "ON authority.proposal_id=memory.proposal_id "
+                "AND authority.proposal_version=memory.proposal_version "
+                "WHERE memory.status='pending' AND memory.household_id=? "
+                "AND memory.subject_id=? AND authority.household_id=? "
+                "AND authority.subject_id=? AND authority.child_consent_receipt_id=? "
+                "AND authority.guardian_id=? AND action.status='pending' "
+                "AND action.household_id=? AND action.subject_id=? "
+                "AND action.resource_type='memory' "
+                "AND action.action_name IN "
+                "('memory.approve','memory.edit_approve','memory.reject')",
+                (
+                    str(receipt.household_id),
+                    str(receipt.subject_id),
+                    str(receipt.household_id),
+                    str(receipt.subject_id),
+                    str(replaced_receipt_id),
+                    str(receipt.guardian_id),
+                    str(receipt.household_id),
+                    str(receipt.guardian_id),
+                ),
+            ).fetchall()
+            for action_id, admin_session_id, idempotency_key in action_rows:
+                if admin_session_id is not None:
+                    tx.exec_driver_sql(
+                        "UPDATE prepared_mutations SET state='expired' "
+                        "WHERE state='open' AND proposal_id=? AND admin_session_id=? "
+                        "AND idempotency_key=? AND grant_id IS NULL AND claim_id IS NULL "
+                        "AND provider_name IS NULL AND receipt_id IS NULL "
+                        "AND executed_at IS NULL "
+                        "AND NOT EXISTS(SELECT 1 FROM action_execution_claims AS claim "
+                        "WHERE claim.proposal_id=prepared_mutations.proposal_id) "
+                        "AND NOT EXISTS(SELECT 1 FROM action_receipts AS receipt_row "
+                        "WHERE receipt_row.proposal_id=prepared_mutations.proposal_id)",
+                        (action_id, admin_session_id, idempotency_key),
+                    )
+                tx.exec_driver_sql(
+                    "UPDATE action_proposals SET status='expired' "
+                    "WHERE id=? AND household_id=? AND subject_id=? AND status='pending' "
+                    "AND resource_type='memory' "
+                    "AND action_name IN "
+                    "('memory.approve','memory.edit_approve','memory.reject') "
+                    "AND execution_receipt_id IS NULL "
+                    "AND NOT EXISTS(SELECT 1 FROM action_execution_claims AS claim "
+                    "WHERE claim.proposal_id=action_proposals.id) "
+                    "AND NOT EXISTS(SELECT 1 FROM action_receipts AS receipt_row "
+                    "WHERE receipt_row.proposal_id=action_proposals.id)",
+                    (
+                        action_id,
+                        str(receipt.household_id),
+                        str(receipt.guardian_id),
+                    ),
+                )
+            tx.exec_driver_sql(
+                "UPDATE memory_proposals SET status='expired',decided_at=?,"
+                "decided_by_subject_id=?,decision_grant_id=NULL "
+                "WHERE status='pending' AND household_id=? AND subject_id=? "
+                "AND EXISTS(SELECT 1 FROM memory_proposal_child_authorities AS authority "
+                "WHERE authority.proposal_id=memory_proposals.proposal_id "
+                "AND authority.proposal_version=memory_proposals.proposal_version "
+                "AND authority.household_id=? AND authority.subject_id=? "
+                "AND authority.child_consent_receipt_id=? AND authority.guardian_id=?)",
+                (
+                    utc_storage(now),
+                    str(receipt.actor_id),
+                    str(receipt.household_id),
+                    str(receipt.subject_id),
+                    str(receipt.household_id),
+                    str(receipt.subject_id),
+                    str(replaced_receipt_id),
+                    str(receipt.guardian_id),
+                ),
+            )
+            return None
+
+        await uow.run_sync(expire_captured_work)
+
+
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
+        *,
+        replaced_receipt_id: UUID,
     ) -> None:
-        del auth
+        del auth, replaced_receipt_id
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

## apps/core/src/tuntun_core/services/search/route_authorization.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/apps/core/src/tuntun_core/services/search/route_authorization.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/search/route_authorization.py
index fe317c3..a1f14fe 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/apps/core/src/tuntun_core/services/search/route_authorization.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/search/route_authorization.py
@@ -1404,22 +1404,24 @@ class SearchRouteConsentRevocationHandler:
     ) -> None:
         self._routes = routes
         self._effects = effects
 
     async def apply_in_uow(
         self,
         uow: IdentityUnitOfWork,
         receipt: ConsentReceipt,
         auth: AuthContext,
         now: datetime,
+        *,
+        replaced_receipt_id: UUID,
     ) -> None:
-        del auth
+        del auth, replaced_receipt_id
         purpose = receipt.purpose.value
         revoked = await self._routes.invalidate_subject_purpose_in_uow(
             uow,
             receipt.subject_id,
             purpose,
             now,
         )
         await self._effects.schedule_after_commit(
             uow,
             event_id=receipt.id,

## tests/unit/identity/test_consent.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/tests/unit/identity/test_consent.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/identity/test_consent.py
index c742929..91933e1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/tests/unit/identity/test_consent.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/identity/test_consent.py
@@ -813,21 +813,27 @@ async def test_cloud_route_consent_revocation_handler_invalidates_only_revoked_s
             purpose,
             timestamp,
         ) -> None:
             self.calls.append((uow, subject_id, purpose, timestamp))
 
     routes = RecordingRouteAuthorizations()
     handler = CloudRouteConsentRevocationHandler(routes)
     uow = object()
     receipt = identity_env.install_consent(adult_a, adult_a.id, ConsentPurpose.CLOUD_REASONING)
 
-    await handler.apply_in_uow(uow, receipt, object(), now)
+    await handler.apply_in_uow(
+        uow,
+        receipt,
+        object(),
+        now,
+        replaced_receipt_id=uuid4(),
+    )
 
     assert routes.calls == [(uow, adult_a.id, ConsentPurpose.CLOUD_REASONING.value, now)]
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize(
     "forgery", ["cross_adult_actor", "guardian_actor", "legacy_restored_guardian"]
 )
 @pytest.mark.parametrize("profile_class", [ProfileClass.OWNER, ProfileClass.ADULT])
 async def test_web_search_use_rejects_hmac_valid_non_self_receipt(

## tests/integration/search/test_search_revocation.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/tests/integration/search/test_search_revocation.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_search_revocation.py
index 106e5cf..8121783 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/tests/integration/search/test_search_revocation.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_search_revocation.py
@@ -1,15 +1,15 @@
 from __future__ import annotations
 
 from datetime import UTC, datetime, timedelta
 from typing import cast
-from uuid import UUID
+from uuid import UUID, uuid4
 
 import pytest
 from tuntun_contracts.base import Commitment
 from tuntun_contracts.search import SearchRouteAuthorization
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.identity_repositories import SqlProviderCallsRevocationPort
 from tuntun_core.services.search.route_authorization import (
     SearchActiveTaskRegistry,
     SearchRouteConsentRevocationHandler,
     SearchRouteRevocationEffects,
@@ -250,20 +250,21 @@ async def test_revocation_invalidates_issued_unconsumed_route_before_next_egress
         await repo.persist_issued_in_uow(Uow(db), item)
     handler = SearchRouteConsentRevocationHandler(
         repo,
         SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
     )
     await handler.apply_in_uow(
         Uow(db),
         Receipt(target),
         object(),
         datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
+        replaced_receipt_id=uuid4(),
     )
     with pytest.raises(PermissionError, match="unknown_search_route_authorization"):
         await repo.require_issued_in_uow(Uow(db), revoked.route_authorization_id)
     assert await repo.require_issued_in_uow(Uow(db), other.route_authorization_id) == other
 
 
 @pytest.mark.asyncio
 async def test_revocation_first_cancels_active_task_after_commit_without_provider_recall() -> None:
     db = Db()
     repo = SqlSearchRouteAuthorizations()
@@ -282,20 +283,21 @@ async def test_revocation_first_cancels_active_task_after_commit_without_provide
     active_tasks = ActiveSearchTasks({subject_id})
     outbox = SearchRouteRevocationOutbox()
     effects = SearchRouteRevocationEffects(outbox)
     uow = Uow(db)
 
     await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
         uow,
         Receipt(subject_id),
         object(),
         datetime(2026, 8, 27, 12, 0, 1, tzinfo=UTC),
+        replaced_receipt_id=uuid4(),
     )
 
     assert uow.signals == ["search_route_revocation"]
     assert active_tasks.cancelled_subjects == []
     assert active_tasks.provider_recall_claimed is False
     assert await outbox.pending_count_in_uow(Uow(db)) == 1
     with pytest.raises(PermissionError, match="unknown_search_route_authorization"):
         await repo.consume_once_in_uow(
             Uow(db),
             revoked.route_authorization_id,
@@ -327,20 +329,21 @@ async def test_consume_first_revocation_cancels_and_conservatively_settles_activ
     active_tasks = ActiveSearchTasks({subject_id})
     outbox = SearchRouteRevocationOutbox()
     effects = SearchRouteRevocationEffects(outbox)
     uow = Uow(db)
 
     await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
         uow,
         Receipt(subject_id),
         object(),
         datetime(2026, 8, 27, 12, 0, 2, tzinfo=UTC),
+        replaced_receipt_id=uuid4(),
     )
 
     assert uow.signals == ["search_route_revocation"]
     assert active_tasks.cancelled_subjects == []
     assert active_tasks.provider_recall_claimed is False
     assert await outbox.pending_count_in_uow(Uow(db)) == 1
 
 
 @pytest.mark.asyncio
 async def test_revocation_rollback_does_not_cancel_active_search_or_enqueue_outbox(
@@ -377,20 +380,21 @@ async def test_revocation_rollback_does_not_cancel_active_search_or_enqueue_outb
     try:
         async with uow_factory() as uow:
             await repo.persist_issued_in_uow(uow, route_authorization)
             await uow.commit()
         async with uow_factory() as uow:
             await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
                 uow,
                 Receipt(subject_id),
                 object(),
                 clock.now(),
+                replaced_receipt_id=uuid4(),
             )
             await uow.rollback()
 
         assert await outbox.pending_count() == 0
         assert await worker.run_one_periodic_drain() == 0
         assert active.cancelled_subjects == []
         assert _budget_phase_row(engine, route_authorization.budget_reservation_id) == (
             "reserved",
             "not_claimed",
             None,
@@ -439,20 +443,21 @@ async def test_consent_revocation_releases_unconsumed_search_budget_in_same_tran
         async with uow_factory() as uow:
             await repo.persist_issued_in_uow(uow, route_authorization)
             await uow.commit()
 
         async with uow_factory() as uow:
             await SearchRouteConsentRevocationHandler(repo, effects).apply_in_uow(
                 uow,
                 Receipt(subject_id),
                 object(),
                 clock.now(),
+                replaced_receipt_id=uuid4(),
             )
             await uow.commit()
 
         assert signal.offer_count == 1
         assert _budget_phase_row(engine, route_authorization.budget_reservation_id)[0:3] == (
             "released",
             "finished",
             None,
         )
         async with uow_factory() as uow:

## tests/integration/memory/test_child_memory_consent_revocation.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/tests/integration/memory/test_child_memory_consent_revocation.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_consent_revocation.py
index e69de29..2f80191 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/tests/integration/memory/test_child_memory_consent_revocation.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/memory/test_child_memory_consent_revocation.py
@@ -0,0 +1,931 @@
+from __future__ import annotations
+
+# ruff: noqa: F811
+from datetime import timedelta
+from typing import cast
+from uuid import uuid4
+
+import pytest
+from sqlalchemy import event
+from tuntun_contracts.actions import ActionBinding
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_contracts.commitments import commit_private
+from tuntun_contracts.policy import AssuranceLevel, AuthContext
+from tuntun_core.domain.profile import ConsentPurpose, GrantConsent, RevokeConsent
+from tuntun_core.services.actions.parameter_binding import consent_parameters
+from tuntun_core.services.identity.consent import ConsentDenied
+from tuntun_core.services.identity.revocation_handlers import ChildMemoryConsentRevocationHandler
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.memory.test_child_memory_proposal_authority import (
+    _actual_provider_output,
+    _Harness,
+    child_runtime,  # noqa: F401
+)
+
+
+def _insert_household_and_adult(harness: _Harness, *, household_id, subject_id) -> None:
+    with harness.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+            "VALUES(?,?,?,?)",
+            (
+                str(household_id),
+                b"isolated-household",
+                "Asia/Singapore",
+                utc_storage(harness.clock.now()),
+            ),
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO subjects "
+            "(id,household_id,guardian_id,guardian_generation,profile_class,"
+            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
+            "active,authority_generation,version,next_reenrollment_reminder_at,"
+            "created_at,updated_at,revoked_at) "
+            "VALUES(?,?,NULL,0,'adult',?,NULL,?,1,1,1,NULL,?,?,NULL)",
+            (
+                str(subject_id),
+                str(household_id),
+                b"isolated-adult-label-000000000",
+                b"[]",
+                utc_storage(harness.clock.now()),
+                utc_storage(harness.clock.now()),
+            ),
+        )
+
+
+def _insert_admin_session(connection, harness: _Harness, *, household_id, subject_id, session_id):
+    now = harness.clock.now()
+    connection.exec_driver_sql(
+        "INSERT INTO admin_sessions "
+        "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
+        "session_version,access_mode,authenticated_at,idle_expires_at,"
+        "absolute_expires_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)",
+        (
+            str(session_id),
+            str(household_id),
+            str(subject_id),
+            None,
+            1,
+            1,
+            1,
+            "loopback",
+            utc_storage(now),
+            utc_storage(now + timedelta(hours=1)),
+            utc_storage(now + timedelta(hours=2)),
+        ),
+    )
+
+
+def _insert_consumed_grant(connection, harness: _Harness, *, household_id, subject_id):
+    challenge_id, grant_id = uuid4(), uuid4()
+    now = harness.clock.now()
+    connection.exec_driver_sql(
+        "INSERT INTO authentication_challenges "
+        "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
+        "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
+        "VALUES(?,?,?,NULL,?,?,?,?,?,?,?,?,?)",
+        (
+            str(challenge_id),
+            str(household_id),
+            str(subject_id),
+            b"{}",
+            "child-revoke-binding-v1",
+            b"b" * 32,
+            "passkey_verified",
+            "passkey",
+            "verified",
+            utc_storage(now),
+            utc_storage(now + timedelta(hours=1)),
+            utc_storage(now),
+        ),
+    )
+    connection.exec_driver_sql(
+        "INSERT INTO authentication_grants "
+        "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
+        "binding_hmac,assurance,assurance_source,subject_authority_generation,"
+        "issued_at,expires_at,consumed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
+        (
+            str(grant_id),
+            str(challenge_id),
+            str(household_id),
+            str(subject_id),
+            b"{}",
+            "child-revoke-binding-v1",
+            b"b" * 32,
+            "passkey_verified",
+            "passkey",
+            1,
+            utc_storage(now),
+            utc_storage(now + timedelta(hours=1)),
+            utc_storage(now),
+        ),
+    )
+    return grant_id
+
+
+def _seed_action_prepared(
+    harness: _Harness,
+    *,
+    memory_proposal_id,
+    action_name: str = "memory.approve",
+    resource_type: str = "memory",
+    resource_id=None,
+    household_id=None,
+    guardian_id=None,
+    action_status: str = "pending",
+    prepared_state: str | None = "open",
+    prepared_relation: str = "exact",
+):
+    household_id = household_id or harness.household_id
+    guardian_id = guardian_id or harness.guardian_id
+    resource_id = resource_id or memory_proposal_id
+    action_id, idempotency_key, admin_session_id = uuid4(), uuid4(), uuid4()
+    receipt_id = uuid4() if action_status == "executed" else None
+    now = harness.clock.now()
+    with harness.engine.begin() as connection:
+        _insert_admin_session(
+            connection,
+            harness,
+            household_id=household_id,
+            subject_id=guardian_id,
+            session_id=admin_session_id,
+        )
+        connection.exec_driver_sql(
+            "INSERT INTO action_proposals "
+            "(id,household_id,subject_id,subject_authority_generation,session_id,turn_id,"
+            "origin,schema_version,action_name,resource_type,resource_id,resource_scope,"
+            "draft_ciphertext,draft_nonce,wrapped_dek,root_key_id,"
+            "parameter_commitment_key_id,parameter_commitment_hmac,draft_commitment_key_id,"
+            "draft_commitment_hmac,provenance_receipt_id,provenance_commitment_key_id,"
+            "provenance_commitment_hmac,uncertainty_micros,idempotency_key,policy_version,"
+            "required_assurance,status,execution_receipt_id,created_at,expires_at,"
+            "admin_session_id) "
+            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(action_id),
+                str(household_id),
+                str(guardian_id),
+                1,
+                str(admin_session_id),
+                str(uuid4()),
+                "admin",
+                "1.0",
+                action_name,
+                resource_type,
+                str(resource_id),
+                f"{resource_type}:{resource_id}:{action_id}",
+                f"draft-{action_id}".encode(),
+                b"n" * 24,
+                b"w" * 48,
+                "child-revoke-action-root-v1",
+                "child-revoke-parameter-v1",
+                b"p" * 32,
+                "child-revoke-draft-v1",
+                b"d" * 32,
+                str(uuid4()),
+                "child-revoke-provenance-v1",
+                b"v" * 32,
+                0,
+                str(idempotency_key),
+                "phase1-v1",
+                "passkey_verified",
+                action_status,
+                None if receipt_id is None else str(receipt_id),
+                utc_storage(now),
+                utc_storage(now + timedelta(hours=1)),
+                str(admin_session_id),
+            ),
+        )
+        grant_id = None
+        claim_id = None
+        provider_name = None
+        executed_at = None
+        if prepared_state in {"external_pending", "executed"}:
+            grant_id = _insert_consumed_grant(
+                connection,
+                harness,
+                household_id=household_id,
+                subject_id=guardian_id,
+            )
+        if prepared_state == "external_pending":
+            claim_id, provider_name = uuid4(), "synthetic-memory-decision"
+            connection.exec_driver_sql(
+                "INSERT INTO action_execution_claims "
+                "(id,proposal_id,grant_id,provider_name,state,receipt_id,claim_hmac_key_id,"
+                "claim_hmac,created_at,sent_at,finished_at) "
+                "VALUES(?,?,?,?, 'pending',NULL,?,?,?,NULL,NULL)",
+                (
+                    str(claim_id),
+                    str(action_id),
+                    str(grant_id),
+                    provider_name,
+                    "child-revoke-claim-v1",
+                    b"c" * 32,
+                    utc_storage(now),
+                ),
+            )
+        if action_status == "executed":
+            connection.exec_driver_sql(
+                "INSERT INTO action_receipts "
+                "(id,proposal_id,household_id,action_name,resource_scope,resource_id,"
+                "idempotency_key,outcome,reason_code,receipt_hmac_key_id,receipt_hmac,"
+                "occurred_at) SELECT ?,id,household_id,action_name,resource_scope,"
+                "resource_id,idempotency_key,'executed','synthetic-fixture',?,?,? "
+                "FROM action_proposals WHERE id=?",
+                (
+                    str(receipt_id),
+                    "child-revoke-receipt-v1",
+                    b"r" * 32,
+                    utc_storage(now),
+                    str(action_id),
+                ),
+            )
+            executed_at = now
+        prepared_id = None
+        if prepared_state is not None:
+            prepared_id = uuid4()
+            prepared_session_id = admin_session_id
+            prepared_idempotency_key = idempotency_key
+            if prepared_relation == "session":
+                prepared_session_id = uuid4()
+                _insert_admin_session(
+                    connection,
+                    harness,
+                    household_id=household_id,
+                    subject_id=guardian_id,
+                    session_id=prepared_session_id,
+                )
+            elif prepared_relation == "idempotency":
+                prepared_idempotency_key = uuid4()
+            connection.exec_driver_sql(
+                "INSERT INTO prepared_mutations "
+                "(id,admin_session_id,proposal_id,idempotency_key,owner_generation,"
+                "profile_version,session_version,access_mode,lan_origin_generation,"
+                "intent_commitment_key_id,intent_commitment_hmac,display_ciphertext,"
+                "display_nonce,wrapped_dek,root_key_id,state,grant_id,claim_id,provider_name,"
+                "receipt_id,created_at,expires_at,executed_at) "
+                "VALUES(?,?,?,?,1,1,1,'loopback',NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+                (
+                    str(prepared_id),
+                    str(prepared_session_id),
+                    str(action_id),
+                    str(prepared_idempotency_key),
+                    "child-revoke-intent-v1",
+                    b"i" * 32,
+                    f"display-{action_id}".encode(),
+                    b"m" * 24,
+                    b"e" * 48,
+                    "child-revoke-display-root-v1",
+                    prepared_state,
+                    None if grant_id is None else str(grant_id),
+                    None if claim_id is None else str(claim_id),
+                    provider_name,
+                    None if receipt_id is None else str(receipt_id),
+                    utc_storage(now),
+                    utc_storage(now + timedelta(hours=1)),
+                    None if executed_at is None else utc_storage(executed_at),
+                ),
+            )
+    return action_id, prepared_id
+
+
+def _action_prepared_rows(harness: _Harness):
+    with harness.engine.connect() as connection:
+        actions = {
+            row[0]: tuple(row[1:])
+            for row in connection.exec_driver_sql(
+                "SELECT id,status,draft_ciphertext,draft_nonce,wrapped_dek,expires_at "
+                "FROM action_proposals ORDER BY id"
+            )
+        }
+        prepared = {
+            row[0]: tuple(row[1:])
+            for row in connection.exec_driver_sql(
+                "SELECT id,state,display_ciphertext,display_nonce,wrapped_dek,expires_at "
+                "FROM prepared_mutations ORDER BY id"
+            )
+        }
+    return actions, prepared
+
+
+def _insert_mapping(connection, table: str, values: dict[str, object]) -> None:
+    columns = tuple(values)
+    connection.exec_driver_sql(
+        f"INSERT INTO {table} ({','.join(columns)}) "  # noqa: S608 - fixed test table names
+        f"VALUES({','.join('?' for _ in columns)})",
+        tuple(values[column] for column in columns),
+    )
+
+
+def _clone_child_subject(harness: _Harness, subject_id) -> None:
+    with harness.engine.connect() as connection:
+        source = dict(
+            connection.exec_driver_sql(
+                "SELECT * FROM subjects WHERE id=?",
+                (str(harness.child_id),),
+            )
+            .one()
+            ._mapping
+        )
+    source.update(
+        id=str(subject_id),
+        current_consent_receipt_ids=b"[]",
+        encrypted_display_label=b"isolated-child-label-00000000",
+    )
+    with harness.engine.begin() as connection:
+        _insert_mapping(connection, "subjects", source)
+
+
+def _clone_consent_receipt(harness: _Harness, receipt_id) -> None:
+    with harness.engine.connect() as connection:
+        source = dict(
+            connection.exec_driver_sql(
+                "SELECT * FROM consent_receipts WHERE id=?",
+                (str(harness.current_consent_id),),
+            )
+            .one()
+            ._mapping
+        )
+    source.update(
+        id=str(receipt_id),
+        created_at=utc_storage(harness.clock.now() - timedelta(minutes=1)),
+    )
+    with harness.engine.begin() as connection:
+        _insert_mapping(connection, "consent_receipts", source)
+
+
+def _clone_memory_proposal(
+    harness: _Harness,
+    source_proposal_id,
+    *,
+    household_id=None,
+    subject_id=None,
+    guardian_id=None,
+    receipt_id=None,
+    status: str = "pending",
+    include_authority: bool = True,
+):
+    proposal_id = uuid4()
+    with harness.engine.connect() as connection:
+        proposal = dict(
+            connection.exec_driver_sql(
+                "SELECT * FROM memory_proposals WHERE proposal_id=?",
+                (str(source_proposal_id),),
+            )
+            .one()
+            ._mapping
+        )
+        authority = dict(
+            connection.exec_driver_sql(
+                "SELECT * FROM memory_proposal_child_authorities WHERE proposal_id=?",
+                (str(source_proposal_id),),
+            )
+            .one()
+            ._mapping
+        )
+    proposal.update(
+        proposal_id=str(proposal_id),
+        household_id=str(household_id or harness.household_id),
+        subject_id=str(subject_id or harness.child_id),
+        actor_subject_id=str(subject_id or harness.child_id),
+        session_id=str(uuid4()),
+        turn_id=str(uuid4()),
+        idempotency_key=str(uuid4()),
+        status=status,
+        decided_at=None if status == "pending" else utc_storage(harness.clock.now()),
+        decided_by_subject_id=(
+            None if status == "pending" else str(guardian_id or harness.guardian_id)
+        ),
+        decision_grant_id=None,
+    )
+    authority.update(
+        proposal_id=str(proposal_id),
+        household_id=str(household_id or harness.household_id),
+        subject_id=str(subject_id or harness.child_id),
+        guardian_id=str(guardian_id or harness.guardian_id),
+        child_consent_receipt_id=str(receipt_id or harness.current_consent_id),
+    )
+    with harness.engine.begin() as connection:
+        _insert_mapping(connection, "memory_proposals", proposal)
+        if include_authority:
+            _insert_mapping(connection, "memory_proposal_child_authorities", authority)
+    return proposal_id
+
+
+def _memory_rows(harness: _Harness):
+    with harness.engine.connect() as connection:
+        proposals = {
+            row[0]: tuple(row[1:])
+            for row in connection.exec_driver_sql(
+                "SELECT proposal_id,status,decided_at,decided_by_subject_id,decision_grant_id,"
+                "operation,household_id,subject_id,session_id,turn_id,actor_subject_id,"
+                "idempotency_key,target_memory_id,expected_memory_version,kind,audience,"
+                "sensitivity,content_json,confidence_micros,reason,claim_commitment_json,"
+                "source_receipt_ids_json,expires_at,created_at FROM memory_proposals "
+                "ORDER BY proposal_id"
+            )
+        }
+        authorities = {
+            row[0]: tuple(row[1:])
+            for row in connection.exec_driver_sql(
+                "SELECT proposal_id,* FROM memory_proposal_child_authorities ORDER BY proposal_id"
+            )
+        }
+        records = tuple(
+            tuple(row) for row in connection.exec_driver_sql("SELECT * FROM memory_records")
+        )
+    return proposals, authorities, records
+
+
+@pytest.mark.asyncio
+async def test_revoke_expires_only_exact_pending_memory_decision_actions_and_open_preparations(
+    child_runtime: _Harness,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+    staged = await child_runtime.runtime.proposal_stager.stage(output, context)
+    (memory_proposal_id,) = staged.memory_proposal_ids
+    other_household_id, other_guardian_id = uuid4(), uuid4()
+    _insert_household_and_adult(
+        child_runtime,
+        household_id=other_household_id,
+        subject_id=other_guardian_id,
+    )
+
+    exact = {
+        _seed_action_prepared(
+            child_runtime,
+            memory_proposal_id=memory_proposal_id,
+            action_name=action_name,
+        )
+        for action_name in (
+            "memory.approve",
+            "memory.edit_approve",
+            "memory.reject",
+        )
+    }
+    wrong = {
+        _seed_action_prepared(
+            child_runtime,
+            memory_proposal_id=memory_proposal_id,
+            action_name="timer.create",
+        ),
+        _seed_action_prepared(
+            child_runtime,
+            memory_proposal_id=memory_proposal_id,
+            resource_type="timer",
+        ),
+        _seed_action_prepared(
+            child_runtime,
+            memory_proposal_id=memory_proposal_id,
+            resource_id=uuid4(),
+        ),
+        _seed_action_prepared(
+            child_runtime,
+            memory_proposal_id=memory_proposal_id,
+            household_id=other_household_id,
+            guardian_id=other_guardian_id,
+        ),
+        _seed_action_prepared(
+            child_runtime,
+            memory_proposal_id=memory_proposal_id,
+            guardian_id=other_guardian_id,
+        ),
+    }
+    relationship_protected = {
+        _seed_action_prepared(
+            child_runtime,
+            memory_proposal_id=memory_proposal_id,
+            action_name="memory.approve",
+            prepared_relation="session",
+        ),
+        _seed_action_prepared(
+            child_runtime,
+            memory_proposal_id=memory_proposal_id,
+            action_name="memory.reject",
+            prepared_relation="idempotency",
+        ),
+    }
+    external_pending = _seed_action_prepared(
+        child_runtime,
+        memory_proposal_id=memory_proposal_id,
+        action_name="memory.edit_approve",
+        prepared_state="external_pending",
+    )
+    executed = _seed_action_prepared(
+        child_runtime,
+        memory_proposal_id=memory_proposal_id,
+        action_name="memory.approve",
+        action_status="executed",
+        prepared_state="executed",
+    )
+    terminal_action = _seed_action_prepared(
+        child_runtime,
+        memory_proposal_id=memory_proposal_id,
+        action_name="memory.reject",
+        action_status="expired",
+    )
+    terminal_prepared = _seed_action_prepared(
+        child_runtime,
+        memory_proposal_id=memory_proposal_id,
+        action_name="memory.approve",
+        prepared_state="expired",
+    )
+    before_actions, before_prepared = _action_prepared_rows(child_runtime)
+    child_runtime.clock.current += timedelta(minutes=1)
+
+    await _revoke_child_memory_consent(child_runtime)
+
+    after_actions, after_prepared = _action_prepared_rows(child_runtime)
+    for action_id, prepared_id in exact:
+        assert after_actions[str(action_id)][0] == "expired"
+        assert after_prepared[str(prepared_id)][0] == "expired"
+    for action_id, prepared_id in wrong:
+        assert after_actions[str(action_id)] == before_actions[str(action_id)]
+        assert after_prepared[str(prepared_id)] == before_prepared[str(prepared_id)]
+    for action_id, prepared_id in relationship_protected:
+        assert after_actions[str(action_id)][0] == "expired"
+        assert after_prepared[str(prepared_id)] == before_prepared[str(prepared_id)]
+    for action_id, prepared_id in (external_pending, executed, terminal_action):
+        assert after_actions[str(action_id)] == before_actions[str(action_id)]
+        assert after_prepared[str(prepared_id)] == before_prepared[str(prepared_id)]
+    terminal_action_id, terminal_prepared_id = terminal_prepared
+    assert after_actions[str(terminal_action_id)][0] == "expired"
+    assert after_prepared[str(terminal_prepared_id)] == before_prepared[str(terminal_prepared_id)]
+    for row_id, before in before_actions.items():
+        assert after_actions[row_id][1:] == before[1:]
+    for row_id, before in before_prepared.items():
+        assert after_prepared[row_id][1:] == before[1:]
+
+
+@pytest.mark.asyncio
+async def test_revoke_selects_exact_old_receipt_household_child_and_guardian_only(
+    child_runtime: _Harness,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+    staged = await child_runtime.runtime.proposal_stager.stage(output, context)
+    (target_id,) = staged.memory_proposal_ids
+    other_child_id = uuid4()
+    _clone_child_subject(child_runtime, other_child_id)
+    other_household_id, other_guardian_id = uuid4(), uuid4()
+    _insert_household_and_adult(
+        child_runtime,
+        household_id=other_household_id,
+        subject_id=other_guardian_id,
+    )
+    other_receipt_id = uuid4()
+    _clone_consent_receipt(child_runtime, other_receipt_id)
+    isolated_ids = {
+        _clone_memory_proposal(
+            child_runtime,
+            target_id,
+            subject_id=other_child_id,
+        ),
+        _clone_memory_proposal(
+            child_runtime,
+            target_id,
+            household_id=other_household_id,
+        ),
+        _clone_memory_proposal(
+            child_runtime,
+            target_id,
+            guardian_id=other_guardian_id,
+        ),
+        _clone_memory_proposal(
+            child_runtime,
+            target_id,
+            receipt_id=other_receipt_id,
+        ),
+        _clone_memory_proposal(
+            child_runtime,
+            target_id,
+            status="approved",
+        ),
+        _clone_memory_proposal(
+            child_runtime,
+            target_id,
+            status="expired",
+        ),
+        _clone_memory_proposal(
+            child_runtime,
+            target_id,
+            subject_id=child_runtime.guardian_id,
+            include_authority=False,
+        ),
+    }
+    before_proposals, before_authorities, before_records = _memory_rows(child_runtime)
+    child_runtime.clock.current += timedelta(minutes=1)
+
+    revoked = await _revoke_child_memory_consent(child_runtime)
+
+    after_proposals, after_authorities, after_records = _memory_rows(child_runtime)
+    target_key = str(target_id)
+    assert after_proposals[target_key][0] == "expired"
+    assert after_proposals[target_key][2] == str(child_runtime.guardian_id)
+    assert after_proposals[target_key][3] is None
+    assert after_proposals[target_key][4:] == before_proposals[target_key][4:]
+    for proposal_id in isolated_ids:
+        assert after_proposals[str(proposal_id)] == before_proposals[str(proposal_id)]
+    assert after_authorities == before_authorities
+    assert after_records == before_records
+    captured_receipt_ids = {row[8] for row in after_authorities.values()}
+    assert str(child_runtime.current_consent_id) in captured_receipt_ids
+    assert str(other_receipt_id) in captured_receipt_ids
+    assert str(revoked.id) not in captured_receipt_ids
+
+
+async def _revoke_child_memory_consent(harness: _Harness):
+    keys = task1_test_identity_keys()
+    command_without_binding = RevokeConsent(
+        subject_id=harness.child_id,
+        actor_id=harness.guardian_id,
+        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+        expected_latest_receipt_id=harness.current_consent_id,
+        guardian_generation=1,
+        policy_version="phase1-v1",
+        disclosure_version="phase1-disclosure-v1",
+        action_binding=ActionBinding(
+            household_id=harness.household_id,
+            proposal_id=uuid4(),
+            turn_id=harness.turn_id,
+            idempotency_key=uuid4(),
+            action_name="consent.revoke",
+            resource_type="consent",
+            resource_id=harness.child_id,
+            parameter_commitment=commit_private(
+                keys.action_parameters.root_key,
+                keys.action_parameters.key_id,
+                "action.parameters",
+                canonical_mapping_bytes({}),
+            ),
+            policy_version="phase1-v1",
+            session_id=harness.session_id,
+            subject_id=harness.guardian_id,
+        ),
+    )
+    binding = command_without_binding.action_binding.model_copy(
+        update={
+            "parameter_commitment": commit_private(
+                keys.action_parameters.root_key,
+                keys.action_parameters.key_id,
+                "action.parameters",
+                canonical_mapping_bytes(consent_parameters(command_without_binding)),
+            )
+        }
+    )
+    command = command_without_binding.model_copy(update={"action_binding": binding})
+    # Credential-boundary fixture only. The real service verifies the binding,
+    # receipt currentness and signatures; this does not prove memory approval.
+    auth = AuthContext(
+        grant_id=uuid4(),
+        subject_id=harness.guardian_id,
+        binding=binding,
+        assurance=AssuranceLevel.PASSKEY_VERIFIED,
+        assurance_source="passkey",
+        consumed_at=harness.clock.now(),
+    )
+    return await harness.consents.revoke(command, auth)
+
+
+async def _grant_child_memory_consent(harness: _Harness, expected_receipt_id):
+    keys = task1_test_identity_keys()
+    unbound = GrantConsent(
+        subject_id=harness.child_id,
+        actor_id=harness.guardian_id,
+        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
+        expected_latest_receipt_id=expected_receipt_id,
+        guardian_generation=1,
+        action_binding=ActionBinding(
+            household_id=harness.household_id,
+            proposal_id=uuid4(),
+            turn_id=harness.turn_id,
+            idempotency_key=uuid4(),
+            action_name="consent.grant",
+            resource_type="consent",
+            resource_id=harness.child_id,
+            parameter_commitment=commit_private(
+                keys.action_parameters.root_key,
+                keys.action_parameters.key_id,
+                "action.parameters",
+                canonical_mapping_bytes({}),
+            ),
+            policy_version="phase1-v1",
+            session_id=harness.session_id,
+            subject_id=harness.guardian_id,
+        ),
+    )
+    binding = unbound.action_binding.model_copy(
+        update={
+            "parameter_commitment": commit_private(
+                keys.action_parameters.root_key,
+                keys.action_parameters.key_id,
+                "action.parameters",
+                canonical_mapping_bytes(consent_parameters(unbound)),
+            )
+        }
+    )
+    command = unbound.model_copy(update={"action_binding": binding})
+    auth = AuthContext(
+        grant_id=uuid4(),
+        subject_id=harness.guardian_id,
+        binding=binding,
+        assurance=AssuranceLevel.PASSKEY_VERIFIED,
+        assurance_source="passkey",
+        consumed_at=harness.clock.now(),
+    )
+    return await harness.consents.grant(command, auth)
+
+
+@pytest.mark.asyncio
+async def test_real_child_consent_revoke_expires_proposal_captured_by_exact_old_receipt(
+    child_runtime: _Harness,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+    result = await child_runtime.runtime.proposal_stager.stage(output, context)
+    (proposal_id,) = result.memory_proposal_ids
+    child_runtime.clock.current += timedelta(minutes=1)
+
+    revoked = await _revoke_child_memory_consent(child_runtime)
+
+    assert revoked.id != child_runtime.current_consent_id
+    assert revoked.granted is False
+    with child_runtime.engine.connect() as connection:
+        proposal = connection.exec_driver_sql(
+            "SELECT status,decided_by_subject_id,decision_grant_id "
+            "FROM memory_proposals WHERE proposal_id=?",
+            (str(proposal_id),),
+        ).one()
+        authority_receipt_id = connection.exec_driver_sql(
+            "SELECT child_consent_receipt_id FROM memory_proposal_child_authorities "
+            "WHERE proposal_id=?",
+            (str(proposal_id),),
+        ).scalar_one()
+        memory_count = connection.exec_driver_sql(
+            "SELECT count(*) FROM memory_records"
+        ).scalar_one()
+    assert tuple(proposal) == ("expired", str(child_runtime.guardian_id), None)
+    assert authority_receipt_id == str(child_runtime.current_consent_id)
+    assert memory_count == 0
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "invalid_input",
+    ("purpose", "granted", "new_receipt", "not_uuid", "wrong_actor"),
+)
+async def test_child_memory_handler_rejects_invalid_input_before_any_mutation(
+    child_runtime: _Harness,
+    invalid_input: str,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+    await child_runtime.runtime.proposal_stager.stage(output, context)
+    current = await child_runtime.consents.require_current(
+        child_runtime.child_id,
+        ConsentPurpose.CHILD_DURABLE_MEMORY,
+        child_runtime.clock.now(),
+    )
+    receipt = current.model_copy(
+        update={
+            "id": uuid4(),
+            "granted": False,
+            "created_at": child_runtime.clock.now() + timedelta(minutes=1),
+            "expires_at": child_runtime.clock.now() + timedelta(minutes=1),
+        }
+    )
+    auth = AuthContext(
+        grant_id=uuid4(),
+        subject_id=child_runtime.guardian_id,
+        binding=ActionBinding(
+            household_id=child_runtime.household_id,
+            proposal_id=uuid4(),
+            turn_id=child_runtime.turn_id,
+            idempotency_key=uuid4(),
+            action_name="consent.revoke",
+            resource_type="consent",
+            resource_id=child_runtime.child_id,
+            parameter_commitment=commit_private(
+                task1_test_identity_keys().action_parameters.root_key,
+                task1_test_identity_keys().action_parameters.key_id,
+                "action.parameters",
+                canonical_mapping_bytes({}),
+            ),
+            policy_version="phase1-v1",
+            session_id=child_runtime.session_id,
+            subject_id=child_runtime.guardian_id,
+        ),
+        assurance=AssuranceLevel.PASSKEY_VERIFIED,
+        assurance_source="passkey",
+        consumed_at=child_runtime.clock.now(),
+    )
+    replaced_receipt_id = child_runtime.current_consent_id
+    if invalid_input == "purpose":
+        receipt = receipt.model_copy(update={"purpose": ConsentPurpose.CLOUD_TTS})
+    elif invalid_input == "granted":
+        receipt = receipt.model_copy(update={"granted": True})
+    elif invalid_input == "new_receipt":
+        replaced_receipt_id = receipt.id
+    elif invalid_input == "not_uuid":
+        replaced_receipt_id = cast(object, str(replaced_receipt_id))  # type: ignore[assignment]
+    else:
+        auth = auth.model_copy(update={"subject_id": uuid4()})
+    with child_runtime.engine.connect() as connection:
+        before = tuple(connection.exec_driver_sql("SELECT * FROM memory_proposals").one())
+
+    async with child_runtime.factory() as uow:
+        with pytest.raises(
+            RuntimeError,
+            match="^child_memory_consent_revocation_input_mismatch$",
+        ):
+            await ChildMemoryConsentRevocationHandler().apply_in_uow(
+                uow,
+                receipt,
+                auth,
+                child_runtime.clock.now(),
+                replaced_receipt_id=replaced_receipt_id,  # type: ignore[arg-type]
+            )
+        await uow.rollback()
+
+    with child_runtime.engine.connect() as connection:
+        after = tuple(connection.exec_driver_sql("SELECT * FROM memory_proposals").one())
+    assert after == before
+
+
+@pytest.mark.asyncio
+async def test_revoke_audit_failure_rolls_back_receipt_and_memory_cancellation(
+    child_runtime: _Harness,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+    staged = await child_runtime.runtime.proposal_stager.stage(output, context)
+    (memory_proposal_id,) = staged.memory_proposal_ids
+    action_id, prepared_id = _seed_action_prepared(
+        child_runtime,
+        memory_proposal_id=memory_proposal_id,
+        action_name="memory.approve",
+    )
+
+    def fail_audit(_conn, _cursor, statement, _parameters, _context, _executemany):
+        if statement.startswith("INSERT INTO audit_receipts"):
+            raise RuntimeError("injected_consent_audit_failure")
+
+    event.listen(child_runtime.engine, "before_cursor_execute", fail_audit)
+    child_runtime.clock.current += timedelta(minutes=1)
+    try:
+        with pytest.raises(RuntimeError, match="^injected_consent_audit_failure$"):
+            await _revoke_child_memory_consent(child_runtime)
+    finally:
+        event.remove(child_runtime.engine, "before_cursor_execute", fail_audit)
+
+    current = await child_runtime.consents.require_current(
+        child_runtime.child_id,
+        ConsentPurpose.CHILD_DURABLE_MEMORY,
+        child_runtime.clock.now(),
+    )
+    assert current.id == child_runtime.current_consent_id
+    with child_runtime.engine.connect() as connection:
+        statuses = tuple(
+            row[0]
+            for row in connection.exec_driver_sql(
+                "SELECT status FROM memory_proposals ORDER BY proposal_id"
+            )
+        )
+        action_status = connection.exec_driver_sql(
+            "SELECT status FROM action_proposals WHERE id=?",
+            (str(action_id),),
+        ).scalar_one()
+        prepared_state = connection.exec_driver_sql(
+            "SELECT state FROM prepared_mutations WHERE id=?",
+            (str(prepared_id),),
+        ).scalar_one()
+    assert statuses == ("pending",)
+    assert (action_status, prepared_state) == ("pending", "open")
+
+
+@pytest.mark.asyncio
+async def test_later_real_consent_grant_does_not_reactivate_cancelled_proposal(
+    child_runtime: _Harness,
+) -> None:
+    output, context = await _actual_provider_output(child_runtime)
+    await child_runtime.runtime.proposal_stager.stage(output, context)
+    child_runtime.clock.current += timedelta(minutes=1)
+    revoked = await _revoke_child_memory_consent(child_runtime)
+    with pytest.raises(ConsentDenied, match="^current_consent_required$"):
+        await child_runtime.consents.require_current(
+            child_runtime.child_id,
+            ConsentPurpose.CHILD_DURABLE_MEMORY,
+            child_runtime.clock.now(),
+        )
+
+    child_runtime.clock.current += timedelta(minutes=1)
+    granted = await _grant_child_memory_consent(child_runtime, revoked.id)
+    assert granted.id not in {child_runtime.current_consent_id, revoked.id}
+    assert (
+        await child_runtime.consents.require_current(
+            child_runtime.child_id,
+            ConsentPurpose.CHILD_DURABLE_MEMORY,
+            child_runtime.clock.now(),
+        )
+    ).id == granted.id
+    with child_runtime.engine.connect() as connection:
+        status = connection.exec_driver_sql("SELECT status FROM memory_proposals").scalar_one()
+    assert status == "expired"

## .superpowers/sdd/child-memory-consent-revocation-spec.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/.superpowers/sdd/child-memory-consent-revocation-spec.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-spec.md
index e69de29..8eefb4b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/.superpowers/sdd/child-memory-consent-revocation-spec.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-spec.md
@@ -0,0 +1,64 @@
+# Exact child-memory consent revocation
+
+## Bounded outcome
+
+When the real ConsentService replaces a current granted CHILD_DURABLE_MEMORY
+receipt with a revoked receipt, the same SQLCipher transaction cancels the pending
+claims and prepared guardian decisions captured under that exact old receipt.
+This is a prerequisite of the unfinished action-backed child writer, not a claim
+that guardian approval, record authority, recall/export or home setup is complete.
+Small implementation choices are authorized; no new disclosure/retention policy.
+
+## Contract and transaction
+
+- Add required keyword-only `replaced_receipt_id: UUID` to the revocation handler
+  protocol/cascade and all concrete handlers. ConsentService passes `current.id`,
+  never the newly generated revoked receipt ID or a later latest lookup.
+- Existing biometric/cloud/search behavior remains unchanged; these handlers
+  accept and ignore the old ID. Update every direct caller and typed test double.
+- Add ChildMemoryConsentRevocationHandler and register it in the actual production
+  identity builder for CHILD_DURABLE_MEMORY. It has no dependency on the later
+  action runtime. Require the correct purpose, revoked receipt and exact old ID;
+  invalid input fails before mutations. Current head0019 is required, not an
+  optional-table success fallback.
+- One existing in-UoW run_sync callback executes all SQL and returns None. No new
+  UoW, nested commit, SQL result/cursor escaping, external work or migration.
+- Select pending memory_proposals joined to memory_proposal_child_authorities by
+  exact proposal ID/version, with both household and child IDs equal to the
+  receipt and child_consent_receipt_id equal to replaced_receipt_id. Match the
+  captured guardian to the revoked receipt guardian as well.
+- Cancel associated pending action_proposals only for resource_type=memory,
+  action_name in memory.approve/memory.edit_approve/memory.reject, resource_id equal
+  to the selected memory proposal, and the same household/captured guardian.
+  The action subject is the guardian, NOT the child. Never broadly cancel by
+  guardian alone. Action status becomes expired.
+- For those exact pending actions, expire only open prepared_mutations with exact
+  proposal/admin-session/idempotency relationships and no execution/claim/receipt
+  fields. Preserve external_pending/executed rows. Update prepared/action state
+  before memory state so the pending-memory selector remains exact throughout.
+  Keep original expiry and ciphertext/DEKs unchanged: existing TTL cleanup still
+  owns shredding. Do not create a new early-retention/deletion policy.
+- Set selected memory status=expired, decided_at=now, decided_by_subject_id=the
+  revoking actor, decision_grant_id=NULL. This is cancellation, not approval.
+- Preserve immutable capture rows, all records, other children/households/receipts,
+  unrelated adult/purpose/actions, and terminal memory/action/prepared states.
+- Consent receipt replacement, cancellation and audits commit or roll back as one
+  transaction. A later new consent grant does not reactivate canceled proposals.
+
+## Evidence required
+
+TDD RED must demonstrate the real missing cancellation, not merely an import error.
+Use private current-head SQLCipher, the actual production identity composition,
+real ConsentService revoke/currentness and real staged child authority for at least
+one positive path (both K2/N1 through the existing parametrized fixture). Credential
+boundary fixture AuthContext is permitted for consent setup/revoke only, not proof
+of WebAuthn or successful memory approval. Synthetic prepared/action rows may test
+the future decision joins, explicitly labeled; do not invent successful approval.
+
+Cover exact old versus new receipt, multiple decisions, other child sharing the
+guardian, adult/unrelated/wrong-household/wrong-guardian/wrong-action/wrong-receipt
+rows, terminal statuses, prepared state/relationship protection, untouched bodies
+and commitments, rollback after cancellation/audit failure, and new grant with no
+reactivation. Verify existing consent/search/biometric behavior and prepared TTL
+cleanup still holds. Run focused regression/statics once code is frozen. Retain
+inherited diagnostics honestly. No real credentials/provider/robot/VPN operation.

## .superpowers/sdd/child-memory-consent-revocation-plan.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/.superpowers/sdd/child-memory-consent-revocation-plan.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-plan.md
index e69de29..d01a29f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-review-before/.superpowers/sdd/child-memory-consent-revocation-plan.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/child-memory-consent-revocation-plan.md
@@ -0,0 +1,36 @@
+# Exact child-memory consent revocation plan
+
+> Required workflow: subagent-driven-development, TDD, independent task review,
+> verification-before-completion. No Git writes/install/live systems permitted.
+
+Goal: implement the bounded spec in child-memory-consent-revocation-spec.md.
+Existing named linked worktree is the isolated checkout. Baseline is 213 dirty
+paths, HEAD f779ee813929fdcf142d4adc681d2704c83f3a09, empty index. Preserve all
+prior changes; use child-memory-consent-revocation artifact prefix.
+
+## Task 1: Exact transaction-local cancellation
+
+- [ ] Read task brief, write actual missing-behavior test, observe RED.
+- [ ] Add explicit old receipt contract, production handler/registration and
+  same-UoW exact memory/action/prepared cancellation.
+- [ ] Update existing concrete handlers/direct calls; add integration isolation,
+  rollback, terminal-state and TTL regression coverage; observe GREEN.
+- [ ] Self-review, report exact tests/statics and remaining limitations.
+- [ ] Independent task review returns both Spec Approved and Quality Approved.
+
+Owned source: services/identity/consent.py, identity/revocation_handlers.py,
+services/search/route_authorization.py, bootstrap/container.py. Owned tests:
+new integration/memory/test_child_memory_consent_revocation.py, existing direct
+handler callers and narrowly necessary production/TTL tests. Reuse the accepted
+child capture fixture by explicit import if feasible; avoid rewriting its tested
+production behavior or unnecessary fixture extraction.
+
+## Task 2: Integrated verification and handoff
+
+- [ ] Root verifies frozen selected tests/statics and baseline preservation.
+- [ ] Final integrated review of baseline-relative diff and exact report.
+- [ ] Update checkpoint, progress, delivery scope and recovery handoff; full goal
+  remains active. This is not full child-memory completion or live readiness.
+
+Independent parallel read-only work: real passkey fixture recipe for the next
+writer slice. Do not run competing broad SQL suites during final verification.
