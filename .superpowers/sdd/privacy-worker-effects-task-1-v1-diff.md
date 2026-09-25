# privacy-worker-effects incremental review task-1-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/audit/privacy_receipts.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/apps/core/src/tuntun_core/services/audit/privacy_receipts.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/audit/privacy_receipts.py
index 1728347..64db918 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/apps/core/src/tuntun_core/services/audit/privacy_receipts.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/audit/privacy_receipts.py
@@ -2,38 +2,42 @@ from __future__ import annotations
 
 import hmac
 from dataclasses import dataclass
 from datetime import UTC, datetime
 from types import TracebackType
 from typing import Protocol, Self
 from uuid import UUID, uuid5
 
 from tuntun_contracts.audit import AuditDraft, AuditReceipt
 from tuntun_contracts.base import (
+    JCS_MAX_SAFE_INTEGER,
     ContractParseError,
     canonical_bytes,
     canonical_mapping_bytes,
     parse_contract_json,
 )
 from tuntun_contracts.commitments import commit_private
 from tuntun_core.services.privacy.post_response_jobs import (
     PrivacyPostResponseEffectReceipt,
     PrivacyPostResponseJobClaim,
+    PrivacyPostResponseJobRow,
+    privacy_effect_idempotency_key,
 )
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.protocols import (
     AsyncUnitOfWorkProtocol,
     UnitOfWorkProtocol,
 )
 
 _AUDIT_EFFECT_MARKER_MAX_BYTES = 8_192
-_AUDIT_PAYLOAD_PURPOSE = "privacy.audit.payload.v1"
+_AUDIT_PAYLOAD_PURPOSE_V2 = "privacy.audit.payload.v2"
+_LEGACY_AUDIT_PAYLOAD_PURPOSE_V1 = "privacy.audit.payload.v1"
 
 
 class AsyncUnitOfWorkContext(AsyncUnitOfWorkProtocol, Protocol):
     async def __aenter__(self) -> Self: ...
 
     async def __aexit__(
         self,
         exc_type: type[BaseException] | None,
         exc: BaseException | None,
         traceback: TracebackType | None,
@@ -68,131 +72,241 @@ class PrivacyAuditReceiptAdapter:
         uow_factory: AsyncUnitOfWorkFactory,
         audit: AsyncAuditAppender,
         *,
         clock: Clock,
         audit_commitment_root: bytes,
         audit_commitment_key_id: str,
     ) -> None:
         commit_private(
             audit_commitment_root,
             audit_commitment_key_id,
-            _AUDIT_PAYLOAD_PURPOSE,
+            _AUDIT_PAYLOAD_PURPOSE_V2,
             b"{}",
         )
         self._uow_factory = uow_factory
         self._audit = audit
         self._clock = clock
         self._audit_commitment_root = audit_commitment_root
         self._audit_commitment_key_id = audit_commitment_key_id
 
     async def append_privacy_audit(
         self,
         claim: PrivacyPostResponseJobClaim,
     ) -> PrivacyPostResponseEffectReceipt:
         if type(claim) is not PrivacyPostResponseJobClaim:
             raise TypeError("privacy post-response job claim must be exact")
-        marker_key = _marker_key(claim.job.job_id)
+        return await self.append_privacy_once(
+            claim.job,
+            idempotency_key=privacy_effect_idempotency_key(claim.job.job_id, "audit"),
+        )
+
+    async def append_privacy_once(
+        self,
+        job: PrivacyPostResponseJobRow,
+        *,
+        idempotency_key: str,
+    ) -> PrivacyPostResponseEffectReceipt:
+        if type(job) is not PrivacyPostResponseJobRow:
+            raise TypeError("privacy post-response job row must be exact")
+        expected_key = privacy_effect_idempotency_key(job.job_id, "audit")
+        if type(idempotency_key) is not str or idempotency_key != expected_key:
+            raise ValueError("privacy_audit_idempotency_key")
+        marker_key = _marker_key(job.job_id)
         async with self._uow_factory() as uow:
             existing = await uow.run_sync(
                 lambda transaction: _load_bound_audit_marker(transaction, marker_key)
             )
             if existing is not None:
-                self._require_audit_body_matches_claim(
-                    claim,
+                self._require_audit_body_matches_job(
+                    job,
                     existing.receipt,
                     existing.canonical_body_json,
                 )
                 await uow.rollback()
-                return _effect_receipt(claim, existing.receipt.receipt_id)
-            draft = self._audit_draft(claim, occurred_at=_trusted_now(self._clock))
+                return _effect_receipt(job, existing.receipt.receipt_id)
+            draft = self._audit_draft(job, occurred_at=_trusted_now(self._clock))
             receipt = await self._audit.append(uow, draft)
             if type(receipt) is not AuditReceipt:
                 raise RuntimeError("privacy_audit_receipt_contract")
             await uow.run_sync(
                 lambda transaction: _insert_bound_audit_marker(
                     transaction,
                     marker_key,
                     receipt,
                     canonical_bytes(draft).decode("utf-8"),
                     _trusted_now(self._clock),
                 )
             )
             await uow.commit()
-            return _effect_receipt(claim, receipt.receipt_id)
+            return _effect_receipt(job, receipt.receipt_id)
         raise AssertionError("unreachable privacy audit receipt path")
 
     def _audit_draft(
         self,
-        claim: PrivacyPostResponseJobClaim,
+        job: PrivacyPostResponseJobRow,
+        *,
+        occurred_at: datetime,
+    ) -> AuditDraft:
+        payload = {
+            "schema_version": "tuntun.privacy-audit-payload.v2",
+            "job_id": job.job_id,
+            "activation_receipt_id": job.activation_receipt_id,
+            "authority_generation": _authority_generation_text(job.authority_generation),
+            "source": job.activation.source,
+            "turn_id": job.activation.turn_id,
+            "receipt_state": job.receipt_state,
+            "local_authority_closed": job.local_authority_closed,
+            "edge_acknowledged": job.edge_acknowledged,
+            "missing_ack_codes": job.missing_ack_codes,
+            "recovery_state": job.recovery_state,
+            "created_at": job.created_at,
+        }
+        return AuditDraft(
+            event_id=_event_id(job),
+            occurred_at=occurred_at,
+            actor_pseudonym="privacy-shield",
+            action_code="privacy.post_response.request_recorded",
+            outcome=job.receipt_state,
+            reason_code=f"privacy_post_response:{job.recovery_state}",
+            correlation_id=job.job_id,
+            payload_commitment=commit_private(
+                self._audit_commitment_root,
+                self._audit_commitment_key_id,
+                _AUDIT_PAYLOAD_PURPOSE_V2,
+                canonical_mapping_bytes(payload),
+            ),
+        )
+
+    def _legacy_v1_audit_draft(
+        self,
+        job: PrivacyPostResponseJobRow,
         *,
         occurred_at: datetime,
+        transport_reconciled: bool,
+        transport_receipt_id: UUID | None,
+        budget_reconciled: bool,
+        budget_receipt_id: UUID | None,
     ) -> AuditDraft:
-        job = claim.job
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
-            "transport_reconciled": job.transport_reconciled,
-            "transport_receipt_id": job.transport_receipt_id,
-            "budget_reconciled": job.budget_reconciled,
-            "budget_receipt_id": job.budget_receipt_id,
+            "transport_reconciled": transport_reconciled,
+            "transport_receipt_id": transport_receipt_id,
+            "budget_reconciled": budget_reconciled,
+            "budget_receipt_id": budget_receipt_id,
             "recovery_state": job.recovery_state,
         }
         return AuditDraft(
-            event_id=uuid5(
-                job.job_id,
-                f"privacy-audit:{job.authority_generation}:{job.activation_receipt_id}",
-            ),
+            event_id=_event_id(job),
             occurred_at=occurred_at,
             actor_pseudonym="privacy-shield",
             action_code="privacy.post_response.reconciled",
             outcome=job.receipt_state,
             reason_code=f"privacy_post_response:{job.recovery_state}",
             correlation_id=job.job_id,
             payload_commitment=commit_private(
                 self._audit_commitment_root,
                 self._audit_commitment_key_id,
-                _AUDIT_PAYLOAD_PURPOSE,
+                _LEGACY_AUDIT_PAYLOAD_PURPOSE_V1,
                 canonical_mapping_bytes(payload),
             ),
         )
 
-    def _require_audit_body_matches_claim(
+    def _require_audit_body_matches_job(
         self,
-        claim: PrivacyPostResponseJobClaim,
+        job: PrivacyPostResponseJobRow,
         receipt: AuditReceipt,
         canonical_body_json: str,
     ) -> None:
-        expected = self._audit_draft(claim, occurred_at=receipt.occurred_at)
-        if not hmac.compare_digest(canonical_body_json, canonical_bytes(expected).decode("utf-8")):
-            raise PermissionError("privacy_audit_receipt_binding")
+        expected_v2 = self._audit_draft(job, occurred_at=receipt.occurred_at)
+        if hmac.compare_digest(
+            canonical_body_json,
+            canonical_bytes(expected_v2).decode("utf-8"),
+        ):
+            return
+        if _legacy_generation_is_representable(job.authority_generation):
+            for transport_pair in _legacy_effect_pairs(
+                job.transport_reconciled,
+                job.transport_receipt_id,
+            ):
+                for budget_pair in _legacy_effect_pairs(
+                    job.budget_reconciled,
+                    job.budget_receipt_id,
+                ):
+                    expected_v1 = self._legacy_v1_audit_draft(
+                        job,
+                        occurred_at=receipt.occurred_at,
+                        transport_reconciled=transport_pair[0],
+                        transport_receipt_id=transport_pair[1],
+                        budget_reconciled=budget_pair[0],
+                        budget_receipt_id=budget_pair[1],
+                    )
+                    if hmac.compare_digest(
+                        canonical_body_json,
+                        canonical_bytes(expected_v1).decode("utf-8"),
+                    ):
+                        return
+        raise PermissionError("privacy_audit_receipt_binding")
 
 
 def _effect_receipt(
-    claim: PrivacyPostResponseJobClaim,
+    job: PrivacyPostResponseJobRow,
     downstream_receipt_id: UUID,
 ) -> PrivacyPostResponseEffectReceipt:
     return PrivacyPostResponseEffectReceipt.for_job(
-        claim.job.job_id,
+        job.job_id,
         "audit",
-        authority_generation=claim.job.authority_generation,
+        authority_generation=job.authority_generation,
         downstream_receipt_id=downstream_receipt_id,
     )
 
 
+def _authority_generation_text(value: object) -> str:
+    if type(value) is not int or value < 1:
+        raise ValueError("privacy authority generation must be positive")
+    return str(value)
+
+
+def _legacy_generation_is_representable(value: object) -> bool:
+    return type(value) is int and 1 <= value <= JCS_MAX_SAFE_INTEGER
+
+
+def _legacy_effect_pairs(
+    reconciled: object,
+    receipt_id: object,
+) -> tuple[tuple[bool, UUID | None], ...]:
+    if type(reconciled) is not bool:
+        raise PermissionError("privacy_audit_receipt_binding")
+    if reconciled:
+        if type(receipt_id) is not UUID:
+            raise PermissionError("privacy_audit_receipt_binding")
+        return ((False, None), (True, receipt_id))
+    if receipt_id is not None:
+        raise PermissionError("privacy_audit_receipt_binding")
+    return ((False, None),)
+
+
+def _event_id(job: PrivacyPostResponseJobRow) -> UUID:
+    return uuid5(
+        job.job_id,
+        f"privacy-audit:{job.authority_generation}:{job.activation_receipt_id}",
+    )
+
+
 def _load_bound_audit_marker(
     transaction: UnitOfWorkProtocol,
     key: str,
 ) -> _AuditMarkerBinding | None:
     raw = _select_text_setting(transaction, key)
     if raw is None:
         return None
     receipt = _parse_audit_marker(raw)
     canonical_body_json = _require_matching_audit_receipt(transaction, receipt)
     return _AuditMarkerBinding(receipt=receipt, canonical_body_json=canonical_body_json)

## apps/core/src/tuntun_core/services/audit/retention_view.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/apps/core/src/tuntun_core/services/audit/retention_view.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/audit/retention_view.py
index 0d7d013..59baa97 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/apps/core/src/tuntun_core/services/audit/retention_view.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/audit/retention_view.py
@@ -30,20 +30,21 @@ _RETENTION_CLASSES = frozenset(
         "retention_action",
         "security_event",
     }
 )
 _ACTION_CODES = frozenset(
     (
         "action.source",
         "auth.local_presence",
         "identity",
         "privacy.post_response.reconciled",
+        "privacy.post_response.request_recorded",
         "profile.export",
         "provider.response.receipt.created",
         "timer",
         "unknown",
     )
 )
 _OUTCOMES = frozenset(
     (
         "active",
         "allow",

## tests/unit/audit/test_privacy_receipts.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/tests/unit/audit/test_privacy_receipts.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/audit/test_privacy_receipts.py
index 574854f..096b02f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/tests/unit/audit/test_privacy_receipts.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/audit/test_privacy_receipts.py
@@ -1,47 +1,61 @@
 from __future__ import annotations
 
 from collections.abc import AsyncIterator
+from dataclasses import replace
 from datetime import UTC, datetime, timedelta
 from pathlib import Path
-from uuid import UUID
+from uuid import UUID, uuid5
 
 import pytest
 import pytest_asyncio
+from tuntun_contracts.audit import AuditDraft, AuditReceipt
+from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
+from tuntun_contracts.commitments import commit_private
 from tuntun_contracts.privacy import PrivacyActivation
 from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
 from tuntun_core.services.audit.privacy_receipts import PrivacyAuditReceiptAdapter
 from tuntun_core.services.privacy.post_response_jobs import (
     PrivacyPostResponseEffectReceipt,
     PrivacyPostResponseJobClaim,
     PrivacyPostResponseJobRow,
+    privacy_effect_idempotency_key,
 )
+from tuntun_core.services.storage_time import utc_storage
 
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
 
 
+class _MutableClock:
+    def __init__(self, now: datetime) -> None:
+        self.current = now
+
+    def now(self) -> datetime:
+        return self.current
+
+
 @pytest_asyncio.fixture
 async def audit_database(tmp_path: Path) -> AsyncIterator[SqlcipherDatabase]:
     async with migrated_sqlcipher_database(tmp_path, "privacy-audit.db") as database:
         yield database
 
 
 def _claim(
     *,
     job_id: UUID = JOB_ID,
     activation_receipt_id: UUID = ACTIVATION_RECEIPT_ID,
@@ -74,33 +88,104 @@ def _claim(
         last_error=None,
     )
     return PrivacyPostResponseJobClaim(
         job=job,
         owner=UUID(int=94_000),
         fence=2,
         leased_until=NOW + timedelta(seconds=30),
     )
 
 
-def _adapter(database: SqlcipherDatabase) -> PrivacyAuditReceiptAdapter:
+def _adapter(
+    database: SqlcipherDatabase,
+    *,
+    clock: _Clock | _MutableClock | None = None,
+) -> PrivacyAuditReceiptAdapter:
+    resolved_clock = clock or _Clock()
     audit = AsyncAuditLedger(
-        AuditLedger("audit-hmac-v1", bytes(range(32, 64)), _Clock()),
+        AuditLedger("audit-hmac-v1", bytes(range(32, 64)), resolved_clock),
     )
     return PrivacyAuditReceiptAdapter(
         database.factory,
         audit,
-        clock=_Clock(),
+        clock=resolved_clock,
         audit_commitment_root=bytes(range(32)),
         audit_commitment_key_id="privacy-audit-payload-v1",
     )
 
 
+def _legacy_v1_draft(
+    job: PrivacyPostResponseJobRow,
+    *,
+    occurred_at: datetime = NOW,
+) -> AuditDraft:
+    payload = {
+        "schema_version": "tuntun.privacy-audit-payload.v1",
+        "job_id": job.job_id,
+        "activation_receipt_id": job.activation_receipt_id,
+        "authority_generation": job.authority_generation,
+        "source": job.activation.source,
+        "turn_id": job.activation.turn_id,
+        "receipt_state": job.receipt_state,
+        "local_authority_closed": job.local_authority_closed,
+        "edge_acknowledged": job.edge_acknowledged,
+        "missing_ack_codes": job.missing_ack_codes,
+        "transport_reconciled": job.transport_reconciled,
+        "transport_receipt_id": job.transport_receipt_id,
+        "budget_reconciled": job.budget_reconciled,
+        "budget_receipt_id": job.budget_receipt_id,
+        "recovery_state": job.recovery_state,
+    }
+    return AuditDraft(
+        event_id=uuid5(
+            job.job_id,
+            f"privacy-audit:{job.authority_generation}:{job.activation_receipt_id}",
+        ),
+        occurred_at=occurred_at,
+        actor_pseudonym="privacy-shield",
+        action_code="privacy.post_response.reconciled",
+        outcome=job.receipt_state,
+        reason_code=f"privacy_post_response:{job.recovery_state}",
+        correlation_id=job.job_id,
+        payload_commitment=commit_private(
+            bytes(range(32)),
+            "privacy-audit-payload-v1",
+            "privacy.audit.payload.v1",
+            canonical_mapping_bytes(payload),
+        ),
+    )
+
+
+async def _seed_legacy_v1(
+    database: SqlcipherDatabase,
+    job: PrivacyPostResponseJobRow,
+) -> AuditReceipt:
+    audit = AsyncAuditLedger(AuditLedger("audit-hmac-v1", bytes(range(32, 64)), _Clock()))
+    draft = _legacy_v1_draft(job)
+    async with database.factory() as uow:
+        receipt = await audit.append(uow, draft)
+
+        def insert_marker(transaction: object) -> None:
+            transaction.exec_driver_sql(  # type: ignore[attr-defined]
+                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
+                (
+                    f"privacy.audit_effect.{job.job_id}",
+                    canonical_bytes(receipt).decode("utf-8"),
+                    utc_storage(NOW),
+                ),
+            )
+
+        await uow.run_sync(insert_marker)
+        await uow.commit()
+    return receipt
+
+
 @pytest.mark.asyncio
 async def test_privacy_audit_adapter_appends_once_and_returns_effect_receipt(
     audit_database: SqlcipherDatabase,
 ) -> None:
     claim = _claim()
     adapter = _adapter(audit_database)
 
     receipt = await adapter.append_privacy_audit(claim)
     duplicate = await adapter.append_privacy_audit(claim)
 
@@ -115,26 +200,375 @@ async def test_privacy_audit_adapter_appends_once_and_returns_effect_receipt(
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
-    assert "privacy.post_response.reconciled" in audit_rows[0][1]
+    assert "privacy.post_response.request_recorded" in audit_rows[0][1]
     assert str(claim.job.job_id) in audit_rows[0][1]
     assert "raw child private text" not in audit_rows[0][1]
     assert "memory_id_123" not in audit_rows[0][1]
 
 
+@pytest.mark.asyncio
+async def test_privacy_audit_adapter_replays_after_effect_flags_advance(
+    audit_database: SqlcipherDatabase,
+) -> None:
+    advanced_claim = _claim()
+    initial_claim = replace(
+        advanced_claim,
+        job=replace(
+            advanced_claim.job,
+            transport_reconciled=False,
+            transport_receipt_id=None,
+            budget_reconciled=False,
+            budget_receipt_id=None,
+        ),
+    )
+    adapter = _adapter(audit_database)
+
+    first = await adapter.append_privacy_audit(initial_claim)
+    replayed = await adapter.append_privacy_audit(advanced_claim)
+
+    assert replayed == first
+    with audit_database.engine.connect() as connection:
+        assert connection.exec_driver_sql("SELECT COUNT(*) FROM audit_receipts").scalar_one() == 1
+
+
+@pytest.mark.asyncio
+async def test_privacy_audit_row_api_writes_immutable_v2_request_record(
+    audit_database: SqlcipherDatabase,
+) -> None:
+    job = _claim().job
+    adapter = _adapter(audit_database)
+
+    receipt = await adapter.append_privacy_once(
+        job,
+        idempotency_key=privacy_effect_idempotency_key(job.job_id, "audit"),
+    )
+
+    with audit_database.engine.connect() as connection:
+        body = connection.exec_driver_sql(
+            "SELECT canonical_body_json FROM audit_receipts WHERE id=?",
+            (str(receipt.downstream_receipt_id),),
+        ).scalar_one()
+    assert "privacy.post_response.request_recorded" in body
+    expected_payload = {
+        "schema_version": "tuntun.privacy-audit-payload.v2",
+        "job_id": job.job_id,
+        "activation_receipt_id": job.activation_receipt_id,
+        "authority_generation": str(job.authority_generation),
+        "source": job.activation.source,
+        "turn_id": job.activation.turn_id,
+        "receipt_state": job.receipt_state,
+        "local_authority_closed": job.local_authority_closed,
+        "edge_acknowledged": job.edge_acknowledged,
+        "missing_ack_codes": job.missing_ack_codes,
+        "recovery_state": job.recovery_state,
+        "created_at": job.created_at,
+    }
+    expected_commitment = commit_private(
+        bytes(range(32)),
+        "privacy-audit-payload-v1",
+        "privacy.audit.payload.v2",
+        canonical_mapping_bytes(expected_payload),
+    )
+    assert expected_commitment.value_b64 in body
+    assert str(job.transport_receipt_id) not in body
+    assert str(job.budget_receipt_id) not in body
+    assert "transport_reconciled" not in body
+    assert "budget_reconciled" not in body
+
+
+class _ForbiddenUnitOfWorkFactory:
+    def __call__(self) -> None:
+        raise AssertionError("unit of work must not open")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("job", "key", "error", "message"),
+    (
+        (object(), "invalid", TypeError, "privacy post-response job row must be exact"),
+        (_claim().job, object(), ValueError, "privacy_audit_idempotency_key"),
+        (_claim().job, "invalid", ValueError, "privacy_audit_idempotency_key"),
+    ),
+)
+async def test_privacy_audit_row_api_rejects_invalid_boundary_before_uow(
+    job: object,
+    key: object,
+    error: type[Exception],
+    message: str,
+) -> None:
+    adapter = PrivacyAuditReceiptAdapter(
+        _ForbiddenUnitOfWorkFactory(),  # type: ignore[arg-type]
+        AsyncAuditLedger(AuditLedger("audit-hmac-v1", bytes(range(32, 64)), _Clock())),
+        clock=_Clock(),
+        audit_commitment_root=bytes(range(32)),
+        audit_commitment_key_id="privacy-audit-payload-v1",
+    )
+
+    with pytest.raises(error, match=message):
+        await adapter.append_privacy_once(job, idempotency_key=key)  # type: ignore[arg-type]
+
+
+@pytest.mark.asyncio
+async def test_privacy_audit_v2_supports_native_generation_above_jcs_safe_integer(
+    audit_database: SqlcipherDatabase,
+) -> None:
+    job = replace(_claim().job, authority_generation=2**63 + 17)
+    adapter = _adapter(audit_database)
+    key = privacy_effect_idempotency_key(job.job_id, "audit")
+
+    first = await adapter.append_privacy_once(job, idempotency_key=key)
+    replayed = await adapter.append_privacy_once(job, idempotency_key=key)
+
+    assert replayed == first
+    with audit_database.engine.connect() as connection:
+        body = connection.exec_driver_sql(
+            "SELECT canonical_body_json FROM audit_receipts"
+        ).scalar_one()
+    expected_payload = {
+        "schema_version": "tuntun.privacy-audit-payload.v2",
+        "job_id": job.job_id,
+        "activation_receipt_id": job.activation_receipt_id,
+        "authority_generation": str(job.authority_generation),
+        "source": job.activation.source,
+        "turn_id": job.activation.turn_id,
+        "receipt_state": job.receipt_state,
+        "local_authority_closed": job.local_authority_closed,
+        "edge_acknowledged": job.edge_acknowledged,
+        "missing_ack_codes": job.missing_ack_codes,
+        "recovery_state": job.recovery_state,
+        "created_at": job.created_at,
+    }
+    expected_commitment = commit_private(
+        bytes(range(32)),
+        "privacy-audit-payload-v1",
+        "privacy.audit.payload.v2",
+        canonical_mapping_bytes(expected_payload),
+    )
+    assert expected_commitment.value_b64 in body
+    assert str(job.authority_generation) not in body
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("field", "replacement"),
+    (
+        ("activation_receipt_id", UUID(int=192_000)),
+        ("authority_generation", 6),
+        ("activation", PrivacyActivation(source="owner_console", turn_id=TURN_ID)),
+        ("activation", PrivacyActivation(source="watchdog", turn_id=UUID(int=193_000))),
+        ("receipt_state", "active"),
+        ("local_authority_closed", False),
+        ("edge_acknowledged", True),
+        ("missing_ack_codes", ("camera",)),
+        ("recovery_state", "global_sweep_required"),
+        ("created_at", NOW + timedelta(seconds=1)),
+    ),
+)
+async def test_privacy_audit_v2_replay_rejects_changed_immutable_fact(
+    audit_database: SqlcipherDatabase,
+    field: str,
+    replacement: object,
+) -> None:
+    job = _claim().job
+    adapter = _adapter(audit_database)
+    key = privacy_effect_idempotency_key(job.job_id, "audit")
+    await adapter.append_privacy_once(job, idempotency_key=key)
+    changed = replace(job, **{field: replacement})
+
+    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
+        await adapter.append_privacy_once(changed, idempotency_key=key)
+
+
+@pytest.mark.asyncio
+async def test_privacy_audit_v2_replay_ignores_mutable_worker_fields(
+    audit_database: SqlcipherDatabase,
+) -> None:
+    initial = replace(
+        _claim().job,
+        state="pending",
+        lease_owner=None,
+        lease_fence=0,
+        lease_heartbeat_at=None,
+        leased_until=None,
+        attempt_count=0,
+        transport_reconciled=False,
+        transport_receipt_id=None,
+        budget_reconciled=False,
+        budget_receipt_id=None,
+        audit_appended=False,
+        audit_receipt_id=None,
+        completed_at=None,
+        last_error=None,
+    )
+    key = privacy_effect_idempotency_key(initial.job_id, "audit")
+    clock = _MutableClock(NOW)
+    adapter = _adapter(audit_database, clock=clock)
+    first = await adapter.append_privacy_once(initial, idempotency_key=key)
+    clock.current = NOW + timedelta(days=1)
+    advanced = replace(
+        _claim().job,
+        state="completed",
+        lease_owner=UUID(int=194_000),
+        lease_fence=99,
+        lease_heartbeat_at=NOW + timedelta(minutes=1),
+        leased_until=NOW + timedelta(minutes=2),
+        attempt_count=8,
+        audit_appended=True,
+        audit_receipt_id=first.downstream_receipt_id,
+        completed_at=NOW + timedelta(minutes=3),
+        last_error="prior retry",
+    )
+
+    replayed = await adapter.append_privacy_once(advanced, idempotency_key=key)
+
+    assert replayed == first
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("transport_at_write", "budget_at_write"),
+    ((False, False), (False, True), (True, False), (True, True)),
+)
+async def test_privacy_audit_accepts_each_exact_legacy_v1_monotonic_snapshot(
+    audit_database: SqlcipherDatabase,
+    transport_at_write: bool,
+    budget_at_write: bool,
+) -> None:
+    current = _claim().job
+    historical = replace(
+        current,
+        transport_reconciled=transport_at_write,
+        transport_receipt_id=current.transport_receipt_id if transport_at_write else None,
+        budget_reconciled=budget_at_write,
+        budget_receipt_id=current.budget_receipt_id if budget_at_write else None,
+    )
+    legacy_receipt = await _seed_legacy_v1(audit_database, historical)
+    adapter = _adapter(audit_database)
+
+    replayed = await adapter.append_privacy_once(
+        current,
+        idempotency_key=privacy_effect_idempotency_key(current.job_id, "audit"),
+    )
+
+    assert replayed.downstream_receipt_id == legacy_receipt.receipt_id
+    with audit_database.engine.connect() as connection:
+        assert connection.exec_driver_sql("SELECT COUNT(*) FROM audit_receipts").scalar_one() == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("effect", ("transport", "budget"))
+async def test_privacy_audit_rejects_legacy_v1_effect_flag_regression(
+    audit_database: SqlcipherDatabase,
+    effect: str,
+) -> None:
+    historical = _claim().job
+    await _seed_legacy_v1(audit_database, historical)
+    current = replace(
+        historical,
+        **{
+            f"{effect}_reconciled": False,
+            f"{effect}_receipt_id": None,
+        },
+    )
+
+    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
+        await _adapter(audit_database).append_privacy_once(
+            current,
+            idempotency_key=privacy_effect_idempotency_key(current.job_id, "audit"),
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("effect", ("transport", "budget"))
+async def test_privacy_audit_rejects_legacy_v1_changed_effect_receipt_id(
+    audit_database: SqlcipherDatabase,
+    effect: str,
+) -> None:
+    historical = _claim().job
+    await _seed_legacy_v1(audit_database, historical)
+    current = replace(historical, **{f"{effect}_receipt_id": UUID(int=296_000)})
+
+    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
+        await _adapter(audit_database).append_privacy_once(
+            current,
+            idempotency_key=privacy_effect_idempotency_key(current.job_id, "audit"),
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("effect", "flag", "receipt_id"),
+    (
+        ("transport", True, None),
+        ("transport", False, UUID(int=395_000)),
+        ("budget", True, None),
+        ("budget", False, UUID(int=396_000)),
+    ),
+)
+async def test_privacy_audit_rejects_malformed_legacy_v1_effect_pair(
+    audit_database: SqlcipherDatabase,
+    effect: str,
+    flag: bool,
+    receipt_id: UUID | None,
+) -> None:
+    historical = _claim().job
+    await _seed_legacy_v1(audit_database, historical)
+    malformed = replace(
+        historical,
+        **{
+            f"{effect}_reconciled": flag,
+            f"{effect}_receipt_id": receipt_id,
+        },
+    )
+
+    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
+        await _adapter(audit_database).append_privacy_once(
+            malformed,
+            idempotency_key=privacy_effect_idempotency_key(malformed.job_id, "audit"),
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("corruption", ("missing_receipt", "corrupt_body"))
+async def test_privacy_audit_rejects_missing_or_corrupt_bound_ledger_body(
+    audit_database: SqlcipherDatabase,
+    corruption: str,
+) -> None:
+    claim = _claim()
+    adapter = _adapter(audit_database)
+    receipt = await adapter.append_privacy_audit(claim)
+    with audit_database.engine.begin() as connection:
+        if corruption == "missing_receipt":
+            connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_receipts_no_delete")
+            connection.exec_driver_sql(
+                "DELETE FROM audit_receipts WHERE id=?",
+                (str(receipt.downstream_receipt_id),),
+            )
+        else:
+            connection.exec_driver_sql("DROP TRIGGER IF EXISTS audit_receipts_no_update")
+            connection.exec_driver_sql(
+                "UPDATE audit_receipts SET canonical_body_json=? WHERE id=?",
+                ("{}", str(receipt.downstream_receipt_id)),
+            )
+
+    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
+        await adapter.append_privacy_audit(claim)
+
+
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

## tests/integration/test_usage_view.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/tests/integration/test_usage_view.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_usage_view.py
index 96f90b9..e618db7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/tests/integration/test_usage_view.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_usage_view.py
@@ -447,20 +447,40 @@ class _ProductionLabelAuditReader:
                 _record(
                     ordinal=3,
                     actor_pseudonym=f"actor:pseudonym:v1:{SAFE_ACTOR_TOKEN}",
                     resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
                 ),
             ),
             chain_health=_chain(),
         )
 
 
+class _PrivacyRequestRecordAuditReader:
+    async def list_records(
+        self,
+        query: AuditRetentionViewQuery,
+    ) -> AuditRetentionResult:
+        del query
+        return AuditRetentionResult(
+            records=(
+                _record(
+                    actor_pseudonym="privacy-shield",
+                    resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
+                    action_code="privacy.post_response.request_recorded",
+                    reason_code="privacy_post_response:queued_job",
+                    retention_class="privacy_receipt",
+                ),
+            ),
+            chain_health=_chain(),
+        )
+
+
 class _MixedProductionAuditReader:
     async def list_records(
         self,
         query: AuditRetentionViewQuery,
     ) -> AuditRetentionResult:
         del query
         return AuditRetentionResult(
             records=(
                 _record(
                     ordinal=1,
@@ -853,20 +873,36 @@ async def test_audit_retention_accepts_real_writer_labels_and_safe_pseudonym_for
     assert [record.reason_code for record in view.records] == [
         "privacy_post_response:global_sweep_required",
         "validated_assistant_turn",
         "privacy_post_response:queued_job",
     ]
     rendered = _render(view)
     for sentinel in SENTINELS:
         assert sentinel not in rendered
 
 
+@pytest.mark.asyncio
+async def test_audit_retention_preserves_privacy_request_record_without_private_payload() -> None:
+    view = await AuditRetentionViewService(
+        reader=_PrivacyRequestRecordAuditReader(),
+        clock=_Clock(),
+    ).view(AuditRetentionViewQuery(limit=25))
+
+    assert view.status == "available"
+    assert view.records[0].action_code == "privacy.post_response.request_recorded"
+    rendered = _render(view)
+    assert "payload" not in rendered
+    assert "canonical_body_json" not in rendered
+    for sentinel in SENTINELS:
+        assert sentinel not in rendered
+
+
 @pytest.mark.asyncio
 async def test_audit_retention_projects_mixed_production_history_without_emptying_page() -> None:
     view = await AuditRetentionViewService(
         reader=_MixedProductionAuditReader(),
         clock=_Clock(),
     ).view(AuditRetentionViewQuery(limit=25))
 
     assert view.status == "degraded"
     assert [record.ordinal for record in view.records] == [1, 2, 3, 4, 5]
     assert view.reason_codes == ("audit_retention_record_sanitized",)
