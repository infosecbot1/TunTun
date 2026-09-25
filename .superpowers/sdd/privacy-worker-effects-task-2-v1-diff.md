# privacy-worker-effects incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
