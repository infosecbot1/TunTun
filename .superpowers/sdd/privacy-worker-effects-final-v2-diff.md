# privacy-worker-effects incremental review final-v2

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
index 574854f..6fdda87 100644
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
 
@@ -115,26 +200,448 @@ async def test_privacy_audit_adapter_appends_once_and_returns_effect_receipt(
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
+    ),
+)
+async def test_privacy_audit_legacy_v1_replay_rejects_changed_committed_fact(
+    audit_database: SqlcipherDatabase,
+    field: str,
+    replacement: object,
+) -> None:
+    historical = _claim().job
+    legacy_receipt = await _seed_legacy_v1(audit_database, historical)
+    with audit_database.engine.connect() as connection:
+        before = connection.exec_driver_sql(
+            "SELECT id,canonical_body_json FROM audit_receipts"
+        ).fetchall()
+    changed = replace(historical, **{field: replacement})
+
+    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
+        await _adapter(audit_database).append_privacy_once(
+            changed,
+            idempotency_key=privacy_effect_idempotency_key(changed.job_id, "audit"),
+        )
+
+    with audit_database.engine.connect() as connection:
+        after = connection.exec_driver_sql(
+            "SELECT id,canonical_body_json FROM audit_receipts"
+        ).fetchall()
+    assert after == before
+    assert after == [
+        (
+            str(legacy_receipt.receipt_id),
+            canonical_bytes(_legacy_v1_draft(historical)).decode("utf-8"),
+        )
+    ]
+
+
+@pytest.mark.asyncio
+async def test_privacy_audit_legacy_v1_replay_does_not_bind_created_at(
+    audit_database: SqlcipherDatabase,
+) -> None:
+    historical = _claim().job
+    legacy_receipt = await _seed_legacy_v1(audit_database, historical)
+    current = replace(historical, created_at=historical.created_at + timedelta(seconds=1))
+
+    replayed = await _adapter(audit_database).append_privacy_once(
+        current,
+        idempotency_key=privacy_effect_idempotency_key(current.job_id, "audit"),
+    )
+
+    assert replayed.downstream_receipt_id == legacy_receipt.receipt_id
+    with audit_database.engine.connect() as connection:
+        rows = connection.exec_driver_sql(
+            "SELECT id,canonical_body_json FROM audit_receipts"
+        ).fetchall()
+    assert rows == [
+        (
+            str(legacy_receipt.receipt_id),
+            canonical_bytes(_legacy_v1_draft(historical)).decode("utf-8"),
+        )
+    ]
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

## tests/integration/privacy/test_post_response_audit_replay.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/tests/integration/privacy/test_post_response_audit_replay.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/privacy/test_post_response_audit_replay.py
index e69de29..7df840b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/tests/integration/privacy/test_post_response_audit_replay.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/privacy/test_post_response_audit_replay.py
@@ -0,0 +1,273 @@
+from __future__ import annotations
+
+import asyncio
+from collections.abc import AsyncIterator
+from datetime import UTC, datetime, timedelta
+from pathlib import Path
+from uuid import UUID, uuid5
+
+import pytest
+import pytest_asyncio
+from tuntun_contracts.privacy import PrivacyActivation
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
+    PrivacyJobLeaseLost,
+    PrivacyPostResponseJobRepository,
+)
+from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
+from tuntun_core.services.audit.privacy_receipts import PrivacyAuditReceiptAdapter
+from tuntun_core.services.privacy.component_reconciliation import (
+    PrivacyComponentAckReceipt,
+    PrivacyComponentAckRequest,
+)
+from tuntun_core.services.privacy.post_response_jobs import (
+    PrivacyEffectName,
+    PrivacyPostResponseEffectReceipt,
+    PrivacyPostResponseJobClaim,
+    PrivacyPostResponseJobDraft,
+    PrivacyPostResponseJobRow,
+    privacy_effect_idempotency_key,
+)
+from tuntun_core.workers.privacy_post_response_worker import (
+    PrivacyEffectBatchError,
+    PrivacyPostResponseWorker,
+    PrivacyRecoveryReceiptFactory,
+)
+
+from tests.unit.privacy.sqlcipher_support import SqlcipherDatabase, migrated_sqlcipher_database
+
+NOW = datetime(2026, 9, 21, 1, 0, tzinfo=UTC)
+JOB_ID = UUID(int=771_001)
+TURN_ID = UUID(int=771_002)
+
+
+class _Clock:
+    def __init__(self) -> None:
+        self.current = NOW
+        self.sleep_release = asyncio.Event()
+
+    def now(self) -> datetime:
+        return self.current
+
+    def monotonic(self) -> float:
+        return 100.0 + (self.current - NOW).total_seconds()
+
+    async def sleep(self, seconds: float) -> None:
+        # Heartbeat is cancelable but does not advance the lease clock by itself.
+        await self.sleep_release.wait()
+
+
+class _NoComponents:
+    async def reconcile(self, request: PrivacyComponentAckRequest) -> PrivacyComponentAckReceipt:
+        raise AssertionError("fixture has no pending component acknowledgements")
+
+
+class _SyntheticOtherEffect:
+    """Only isolate other effects; this is not a production quiescence proof."""
+
+    def __init__(self, effect: PrivacyEffectName) -> None:
+        self.effect = effect
+
+    async def reconcile_open_once(
+        self, job: PrivacyPostResponseJobRow, *, idempotency_key: str
+    ) -> PrivacyPostResponseEffectReceipt:
+        assert idempotency_key == privacy_effect_idempotency_key(job.job_id, self.effect)
+        return PrivacyPostResponseEffectReceipt.for_job(
+            job.job_id,
+            self.effect,
+            authority_generation=job.authority_generation,
+            downstream_receipt_id=uuid5(job.job_id, self.effect),
+        )
+
+
+class _FailAuditMarkerOnce(PrivacyPostResponseJobRepository):
+    def __init__(self, factory: AsyncUnitOfWorkFactory) -> None:
+        super().__init__(factory)
+        self.fail_audit_marker = True
+        self.injected_failures = 0
+
+    async def mark_effect_once(
+        self,
+        claim: PrivacyPostResponseJobClaim,
+        receipt: PrivacyPostResponseEffectReceipt,
+        now: datetime,
+    ) -> PrivacyPostResponseJobRow:
+        if receipt.effect_name == "audit" and self.fail_audit_marker:
+            self.fail_audit_marker = False
+            self.injected_failures += 1
+            raise RuntimeError("injected_audit_marker_failure")
+        return await super().mark_effect_once(claim, receipt, now)
+
+
+@pytest_asyncio.fixture
+async def database(tmp_path: Path) -> AsyncIterator[SqlcipherDatabase]:
+    async with migrated_sqlcipher_database(tmp_path, "worker-audit-replay.db") as value:
+        yield value
+
+
+def _draft() -> PrivacyPostResponseJobDraft:
+    return PrivacyPostResponseJobDraft(
+        job_id=JOB_ID,
+        activation_receipt_id=UUID(int=771_003),
+        authority_generation=5,
+        activation=PrivacyActivation(source="owner_console", turn_id=TURN_ID),
+        receipt_state="active",
+        local_authority_closed=True,
+        edge_acknowledged=True,
+        missing_ack_codes=(),
+        recovery_state="queued_job",
+        created_at=NOW,
+    )
+
+
+def _audit(database: SqlcipherDatabase, clock: _Clock) -> PrivacyAuditReceiptAdapter:
+    return PrivacyAuditReceiptAdapter(
+        database.factory,
+        AsyncAuditLedger(AuditLedger("audit-chain-test-v1", bytes(range(32, 64)), clock)),
+        clock=clock,
+        audit_commitment_root=bytes(range(32)),
+        audit_commitment_key_id="audit-payload-test-v1",
+    )
+
+
+def _worker(
+    repository: PrivacyPostResponseJobRepository,
+    audit: PrivacyAuditReceiptAdapter,
+    clock: _Clock,
+) -> PrivacyPostResponseWorker:
+    return PrivacyPostResponseWorker(
+        repository=repository,
+        components=_NoComponents(),
+        transport=_SyntheticOtherEffect("transport"),
+        budget=_SyntheticOtherEffect("budget"),
+        audit=audit,
+        receipt_factory=PrivacyRecoveryReceiptFactory(),
+        clock=clock,
+    )
+
+
+def _audit_ids(database: SqlcipherDatabase) -> tuple[UUID, ...]:
+    with database.engine.connect() as connection:
+        rows = connection.exec_driver_sql(
+            "SELECT id FROM audit_receipts ORDER BY ordinal"
+        ).fetchall()
+    return tuple(UUID(row[0]) for row in rows)
+
+
+@pytest.mark.asyncio
+async def test_worker_replays_committed_audit_after_other_effects_advance(
+    database: SqlcipherDatabase,
+) -> None:
+    clock = _Clock()
+    repository = _FailAuditMarkerOnce(database.factory)
+    await repository.insert_once(_draft())
+    first_claim = await repository.claim_next(clock.now())
+    assert first_claim is not None
+    worker = _worker(repository, _audit(database, clock), clock)
+
+    with pytest.raises(PrivacyEffectBatchError, match="audit"):
+        await worker.process(first_claim)
+
+    pending = await repository.load(JOB_ID)
+    assert pending is not None and pending.state == "pending"
+    assert pending.transport_reconciled and pending.budget_reconciled
+    assert not pending.audit_appended and pending.audit_receipt_id is None
+    original_ids = _audit_ids(database)
+    assert len(original_ids) == 1
+    assert repository.injected_failures == 1
+
+    clock.current += timedelta(seconds=1)
+    next_claim = await repository.claim_next(clock.now())
+    assert next_claim is not None
+    assert next_claim.fence > first_claim.fence
+    assert next_claim.owner != first_claim.owner
+    await worker.process(next_claim)
+
+    completed = await repository.load(JOB_ID)
+    assert completed is not None and completed.state == "completed"
+    assert completed.audit_appended and completed.audit_receipt_id == original_ids[0]
+    assert _audit_ids(database) == original_ids
+    assert not await repository.has_outstanding_jobs(clock.now())
+
+
+@pytest.mark.asyncio
+async def test_recovered_lease_replays_audit_but_old_claim_cannot_mark(
+    database: SqlcipherDatabase,
+) -> None:
+    clock = _Clock()
+    repository = PrivacyPostResponseJobRepository(database.factory)
+    await repository.insert_once(_draft())
+    old = await repository.claim_next(clock.now())
+    assert old is not None
+    audit = _audit(database, clock)
+    committed = await audit.append_privacy_audit(old)
+    for effect in ("transport", "budget"):
+        receipt = PrivacyPostResponseEffectReceipt.for_job(
+            JOB_ID,
+            effect,
+            authority_generation=old.job.authority_generation,
+            downstream_receipt_id=uuid5(JOB_ID, effect),
+        )
+        await repository.mark_effect_once(old, receipt, clock.now())
+
+    clock.current = old.leased_until + timedelta(microseconds=1)
+    assert await repository.recover_stale(clock.now()) == 1
+    recovered = await repository.claim_next(clock.now())
+    assert recovered is not None and recovered.fence > old.fence
+    with pytest.raises(PrivacyJobLeaseLost, match="privacy_job_claim_lost"):
+        await repository.mark_effect_once(old, committed, clock.now())
+    await _worker(repository, audit, clock).process(recovered)
+
+    completed = await repository.load(JOB_ID)
+    assert completed is not None and completed.state == "completed"
+    assert completed.audit_receipt_id == committed.downstream_receipt_id
+    assert _audit_ids(database) == (committed.downstream_receipt_id,)
+
+
+@pytest.mark.asyncio
+async def test_changed_immutable_job_keeps_worker_audit_incomplete(
+    database: SqlcipherDatabase,
+) -> None:
+    clock = _Clock()
+    repository = PrivacyPostResponseJobRepository(database.factory)
+    await repository.insert_once(_draft())
+    original = await repository.claim_next(clock.now())
+    assert original is not None
+    audit = _audit(database, clock)
+    receipt = await audit.append_privacy_audit(original)
+    await repository.retry_pending(original, "test_reclaim", clock.now())
+    with database.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE privacy_post_response_jobs SET turn_id=? WHERE id=?",
+            (str(UUID(int=771_099)), str(JOB_ID)),
+        )
+    changed = await repository.claim_next(clock.now())
+    assert changed is not None
+
+    with pytest.raises(PermissionError, match="privacy_audit_receipt_binding"):
+        await audit.append_privacy_audit(changed)
+
+    with pytest.raises(PrivacyEffectBatchError, match="audit"):
+        await _worker(repository, audit, clock).process(changed)
+
+    pending = await repository.load(JOB_ID)
+    assert pending is not None and pending.state == "pending"
+    assert not pending.audit_appended and pending.audit_receipt_id is None
+    assert _audit_ids(database) == (receipt.downstream_receipt_id,)
+
+
+@pytest.mark.asyncio
+async def test_direct_row_replay_does_not_claim_or_mark_the_job(
+    database: SqlcipherDatabase,
+) -> None:
+    clock = _Clock()
+    repository = PrivacyPostResponseJobRepository(database.factory)
+    original = await repository.insert_once(_draft())
+    audit = _audit(database, clock)
+    key = privacy_effect_idempotency_key(JOB_ID, "audit")
+
+    receipt = await audit.append_privacy_once(original, idempotency_key=key)
+    assert await audit.append_privacy_once(original, idempotency_key=key) == receipt
+
+    assert await repository.load(JOB_ID) == original
+    assert _audit_ids(database) == (receipt.downstream_receipt_id,)

## docs/superpowers/specs/2026-09-21-privacy-worker-audit-replay-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/docs/superpowers/specs/2026-09-21-privacy-worker-audit-replay-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-privacy-worker-audit-replay-design.md
index e69de29..fedd0e1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/docs/superpowers/specs/2026-09-21-privacy-worker-audit-replay-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-privacy-worker-audit-replay-design.md
@@ -0,0 +1,109 @@
+# Privacy worker audit replay
+
+2026-09-21. Internal prerequisite to complete Phase 1 privacy runtime integration,
+under the owner's preapproved small-change authority. This does not replace the
+remaining real budget/transport quiescence and global reconciliation work.
+
+## Evidence and outcome
+
+The worker calls `append_privacy_once(job, idempotency_key=...)`, but the genuine
+adapter only exposes `append_privacy_audit(claim)`. Its audit payload also commits
+mutable transport/budget flags and receipt IDs. Root diagnostic79664 reproduced
+`PermissionError: privacy_audit_receipt_binding` after a real SQLCipher audit commit
+followed by advancing those flags. Baseline40807 passed63 existing tests: the
+existing replay test uses the same claim twice and misses the changed-row case.
+
+Provide the actual worker row API and make new audit records describe immutable
+accepted activation facts. Retrying after downstream commit but before the
+worker marker must recover the same audit receipt, even after other effects and
+lease metadata advance. Only the worker/repository owns claims and job marking.
+
+## Alternatives
+
+1. Remove body checks: rejected; accepts collisions or altered immutable facts.
+2. Run audit last: insufficient; a worker marker can still fail after audit commit,
+   and ordering alone does not establish a stable input or truthful event meaning.
+3. Immutable versioned request event plus exact legacy snapshot verification:
+   selected. No schema migration, stored history rewrite or new dependency.
+
+## Canonical new behavior
+
+- Add `append_privacy_once(job: PrivacyPostResponseJobRow, *, idempotency_key: str)
+  -> PrivacyPostResponseEffectReceipt`. Require exact row type and exact derived
+  `privacy_effect_idempotency_key(job.job_id, "audit")` before opening a UoW.
+- Preserve `append_privacy_audit(exact_claim)` as a compatibility delegate to the
+  row API. It must not construct/claim/renew a lease or mark/complete a job.
+- New payload purpose is `privacy.audit.payload.v2`; schema is
+  `tuntun.privacy-audit-payload.v2`; action is
+  `privacy.post_response.request_recorded`. Retain deterministic event ID,
+  privacy-shield actor, job correlation, response receipt outcome and recovery
+  reason. Payload includes job/activation receipt IDs, canonical decimal string
+  authority generation, source/turn, response state/local-close/edge facts,
+  original missing acknowledgements, original recovery state and job.created_at.
+  It excludes transport/budget/audit progress, effect IDs, lease/fence/attempt,
+  state/completed_at/last_error. A request record is not a cleanup-success claim.
+- Continue using the stored receipt's original occurred_at for replay. Marker
+  and ledger append remain one transaction; exact marker parsing and full stored
+  receipt/body equality remain. No success cache or arbitrary-body acceptance.
+- Retention view recognizes the new action alongside the old one, without
+  projecting either to a broader claim or exposing private payload content.
+
+## Existing v1 records
+
+Do not rewrite/delete the v1 marker or ledger entry, or create a second event.
+Verify the old canonical body against its original exact v1 contract/purpose and
+the current immutable activation facts. Each old transport/budget effect snapshot
+can only have been `(False, None)` or the current `(True, exact_current_UUID)`.
+Enumerate the Cartesian product of those choices: at most four full expected
+canonical bodies. Accept only byte-exact equality with one candidate, using the
+stored receipt's occurred_at. A current false effect cannot admit a historical
+true effect; a current true receipt cannot admit any other UUID. Validate exact
+boolean and UUID/None flag pairs before deriving legacy candidates. V1 cannot
+encode generations outside RFC8785's safe integer domain; skip impossible v1
+candidates, not the new full-range path. Unknown formats, changed immutable facts,
+foreign job/body/marker, regressed flags, changed receipt IDs or corrupted ledger
+bindings still reject. This is bounded reconstruction of monotonic snapshots,
+not ignoring the old mutable commitment.
+
+V1 validation binds only fields present in the original v1 payload. It never
+committed job.created_at, so replay cannot retroactively authenticate that field;
+v2 adds that binding for new records. This limitation does not relax any prior
+committed field or grant authority to the audit record.
+
+## Verification
+
+Unit tests use real private SQLCipher and AsyncAuditLedger. Reproduce changed-row
+retry before repair; test the row API and exact-key rejection before I/O; new
+immutable replay across clock/lease/effect changes; all four independently seeded
+v1 combinations with forward progress; rejection of reverse progress, different
+true-effect UUIDs, immutable mutation, malformed pairs and corrupt/missing rows.
+Seed legacy records with a test-only frozen v1 payload builder, not the new
+production generator. Exercise high native generation values in v2.
+
+An integration test connects the genuine adapter to the real worker and SQLCipher
+job repository. Inject a one-shot audit worker-marker failure after the audit
+commits; actual transport/budget markers advance; reclaim with a new fence; retry
+must complete with one ledger row and stable audit receipt. A separate stale-lease
+case proves old claims cannot mark and recovered claims replay successfully.
+Transport/budget/component ports in this fixture are explicitly synthetic: no
+quiescence, physical stop or production budget completion claim follows.
+
+## Scope and constraints
+
+No production runtime enablement/default changes, budget adapter modification,
+global recovery API, response-path persistence, owner-read acceptance or installed
+commissioning in this prerequisite. Follow-up must implement actual scoped
+operation drains and all-open budget reconciliation; unsupported production scope
+is not deemed finished. See privacy-quiescence-owner-trace.md for the concrete gaps.
+
+No Git writes, installs/downloads/new dependencies, network/listeners/browser/SSH/
+VPN/Reachy/providers/recording/installed DB/Keychain/credentials. Existing tools,
+private synthetic fixtures and apply_patch only. Preserve366prior dirty paths via
+privacy-worker-effects baseline. No changes outside assigned files without root
+coordination. All work uncommitted; full Phase1 remains active.
+
+## Acceptance
+
+- [ ] Actual row API and immutable/legacy replay independently reviewed.
+- [ ] Real worker/repository commit-before-marker and lease-recovery tests pass.
+- [ ] Combined covering/static gates and preservation accepted; remaining scope recorded.

## docs/superpowers/plans/2026-09-21-privacy-worker-audit-replay.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/docs/superpowers/plans/2026-09-21-privacy-worker-audit-replay.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-privacy-worker-audit-replay.md
index e69de29..0821d78 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-worker-effects-review-before/docs/superpowers/plans/2026-09-21-privacy-worker-audit-replay.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-privacy-worker-audit-replay.md
@@ -0,0 +1,112 @@
+# Privacy Worker Audit Replay Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. User preapproves small internal changes and prohibits Git writes.
+
+**Goal:** Make the real privacy worker audit effect replay safely after its durable
+audit commit and before the worker's independently fenced effect marker.
+
+**Architecture:** The genuine adapter consumes the worker's job-row/key interface.
+New events commit immutable activation facts; bounded full-body verification
+preserves existing v1 records. The repository remains the only lease/marker owner.
+
+**Tech Stack:** Existing Python/SQLCipher/AsyncAuditLedger/pytest/Ruff/mypy only.
+
+## Global Constraints
+
+- Follow `../specs/2026-09-21-privacy-worker-audit-replay-design.md` exactly.
+- Preserve exact receipt/body validation, atomic audit+marker writes and old history.
+- No forged claims, new lease owner, success cache or cleanup-success assertion.
+- No production enablement, budget/quiescence/global or response-path changes.
+- Real worker integration uses synthetic other effects and proves audit only.
+- No Git writes, installs/downloads/new dependencies or live-system operations.
+- Apply_patch only; preserve366prior dirty paths using privacy-worker-effects baseline.
+
+### Task 1: Genuine row API, immutable events and legacy replay
+
+**Owner:** fresh implementer. Root owns Task2; do not edit its file.
+
+**Files:**
+- Modify `apps/core/src/tuntun_core/services/audit/privacy_receipts.py`.
+- Modify `apps/core/src/tuntun_core/services/audit/retention_view.py`.
+- Modify `tests/unit/audit/test_privacy_receipts.py`.
+- Modify `tests/integration/test_usage_view.py` only for new action retention coverage.
+
+**Interfaces:** Produce
+`PrivacyAuditReceiptAdapter.append_privacy_once(job: PrivacyPostResponseJobRow,
+*, idempotency_key: str) -> PrivacyPostResponseEffectReceipt`.
+Compatibility `append_privacy_audit(exact_claim)` delegates to it with the derived
+key. New payload/domain/action and strict legacy acceptance follow the spec.
+No worker module changes are necessary for its existing job callback.
+
+- [ ] Add changed-row RED regression before production edits:
+
+```python
+first = await adapter.append_privacy_audit(initial_claim)
+replayed = await adapter.append_privacy_audit(advanced_claim)
+assert replayed == first
+```
+
+  Use dataclasses.replace for one job's transport/budget flags+IDs, not changed
+  immutable facts; assert one ledger row. Run the focused test and record the
+  expected existing `privacy_audit_receipt_binding` failure.
+- [ ] Add exact job/key boundary tests, immutable-field denial tests, high-generation
+  v2 tests and independently seeded v1 snapshot matrix. Invalid key/type must
+  reject before UoW. Include absent/corrupt marker row/body and flag/ID regression.
+- [ ] Implement row entry and new immutable draft; reuse existing UoW marker path:
+
+```python
+if type(job) is not PrivacyPostResponseJobRow:
+    raise TypeError("privacy post-response job row must be exact")
+expected_key = privacy_effect_idempotency_key(job.job_id, "audit")
+if type(idempotency_key) is not str or idempotency_key != expected_key:
+    raise ValueError("privacy_audit_idempotency_key")
+```
+
+  New private payload generation uses string generation and excludes mutable
+  effect/lease fields. On replay verify exact v2 body first, then at most4 exact
+  legacy bodies from current-or-not-yet-complete flag/ID pairs. Do not mutate the
+  job or construct a claim. Use existing constant-time body comparison and retain
+  original receipt timestamp. Keep old payload purpose/schema/action only in a
+  narrowly named legacy builder; skip legacy if generation was unrepresentable.
+- [ ] Add new action to retention allowlist and a regression that it remains
+  available/unmodified while private payload content stays excluded.
+- [ ] Run `.venv/bin/pytest tests/unit/audit/test_privacy_receipts.py tests/integration/test_usage_view.py -q --tb=short`;
+  run Ruff check/format on4 files and strict mypy on2source files. Report inherited
+  warnings rather than suppressing them.
+- [ ] Write `.superpowers/sdd/privacy-worker-effects-task-1-report.md` with exact
+  RED/GREEN commands/output, hashes, self-review and limits; freeze edits for review.
+
+### Task 2: Real worker/repository replay integration and acceptance
+
+**Owner:** root, test preparation parallel with Task1. No Task1 file edits.
+
+**Files:** Create `tests/integration/privacy/test_post_response_audit_replay.py`.
+Consume existing real PrivacyPostResponseJobRepository, AsyncAuditLedger,
+PrivacyPostResponseWorker and Task1 adapter. Use private migrated SQLCipher.
+
+- [ ] Write actual worker integration before Task1 implementation; capture failure
+  of the missing row API separately from the known replay RED. Persist/claim real
+  job; synthetic other effect ports return exact job-scoped receipts. Repository
+  subclass delegates all actual operations and injects one audit marker failure:
+
+```python
+if receipt.effect_name == "audit" and self.fail_audit_marker:
+    self.fail_audit_marker = False
+    raise RuntimeError("injected_audit_marker_failure")
+return await super().mark_effect_once(claim, receipt, now)
+```
+
+  First worker processing must leave the real job pending with transport/budget
+  marked and audit unmarked, but1ledger row. Real claim_next then advances fence;
+  second processing completes; audit marker points to original ledger receipt.
+- [ ] Add real stale-lease recovery: commit downstream audit for an actual claim,
+  advance the test clock past deadline, recover/claim through repository, reject
+  old marking, process new claim and prove one stable audit row. Use event-gated
+  clock sleeps for worker heartbeat; no arbitrary wait to induce the race.
+- [ ] Verify immutable mismatch keeps audit incomplete and no duplicate ledger
+  append. Verify no adapter-owned lease operation is needed for direct row replay.
+- [ ] Run new integration plus unit audit, job repository, worker supervisor,
+  SQL audit/view and security privacy suites; Ruff/format newfile and allTask1files,
+  strict mypy source. Independent component/final reviews, unique diff packets.
+- [ ] Preserve baseline/HEAD/index and freeze hashes; record source/offline
+  acceptance without claiming global budget/quiescence, privacy GET or home ready.
