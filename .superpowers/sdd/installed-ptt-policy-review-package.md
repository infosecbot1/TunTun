# Activation-policy boundary repair review package

Base/Head f779ee813929fdcf142d4adc681d2704c83f3a09; uncommitted exact two-file slice. Source was clean at baseline, test is new. No commits.

diff --git a/apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py b/apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py
index 25a3c1b..9fd1085 100644
--- a/apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py
+++ b/apps/core/src/tuntun_core/services/providers/openai_speech_activation_commissioning.py
@@ -305,165 +305,209 @@ class OpenAISpeechActivationCommissioningResult:
     policy: OpenAISpeechActivationPolicySnapshot
     stt_receipt_id: UUID
     tts_receipt_id: UUID
     stt_provider_request_id: str
     tts_provider_request_id: str
     measured_at: datetime
     expires_at: datetime
 
     def to_public_dict(self) -> dict[str, object]:
         measured_at = _trusted_now(self.measured_at)
         expires_at = _trusted_now(self.expires_at)
         return {
             "status": self.status,
             "provider": self.policy.provider,
             "endpoint": self.policy.endpoint,
             "region": self.policy.region,
             "provider_review_version": self.policy.review_version,
             "project_id_commitment_sha256": self.policy.project_id_commitment_sha256,
             "provider_review_canonical_sha256": self.policy.provider_review_canonical_sha256,
             "provider_review_source_sha256": self.policy.provider_review_source_sha256,
             "provider_review_expires_at": _utc_storage(self.policy.provider_review_expires_at),
             "hard_limit_settings_commitment_sha256": (
                 self.policy.hard_limit_settings_commitment_sha256
             ),
             "hard_limit_dashboard_evidence_sha256": (
                 self.policy.hard_limit_dashboard_evidence_sha256
             ),
             "hard_limit_threshold_micros_usd": self.policy.hard_limit_threshold_micros_usd,
             "hard_limit_currency": self.policy.hard_limit_currency,
             "hard_limit_interval": self.policy.hard_limit_interval,
             "hard_limit_enforcement_status": self.policy.hard_limit_enforcement_status,
             "runtime_credential_kind": self.policy.runtime_credential_kind,
             "runtime_admin_key_present": self.policy.runtime_admin_key_present,
             "policy_commitment_sha256": self.policy.commitment_sha256(),
             "stt_model": self.policy.stt_model,
             "tts_model": self.policy.tts_model,
             "stt_receipt_id": str(self.stt_receipt_id),
             "tts_receipt_id": str(self.tts_receipt_id),
             "stt_provider_request_id": self.stt_provider_request_id,
             "tts_provider_request_id": self.tts_provider_request_id,
             "measured_at": _utc_storage(measured_at),
             "expires_at": _utc_storage(expires_at),
         }
 
 
+type _PolicySnapshotFields = tuple[
+    Literal["openai"],
+    Literal["https://api.openai.com/v1"],
+    Literal["global"],
+    int,
+    str,
+    str,
+    str,
+    datetime,
+    str,
+    str,
+    int,
+    Literal["USD"],
+    Literal["provider_month"],
+    Literal["enforcing"],
+    Literal["project_service_account"],
+    Literal[False],
+    Literal["gpt-transcribe"],
+    Literal["tts-1"],
+]
+
+
 class SqlOpenAISpeechActivationPolicyGuard:
     def __init__(
         self,
         uow_factory: AsyncUnitOfWorkFactory,
         runtime_identities: RuntimeProviderIdentityReader,
         clock: Clock,
     ) -> None:
         if not callable(uow_factory):
             raise TypeError("openai speech activation uow factory required")
         if not callable(getattr(runtime_identities, "require_current", None)):
             raise TypeError("openai speech activation runtime identities required")
         if not callable(getattr(clock, "now", None)):
             raise TypeError("openai speech activation clock required")
         self._uow_factory = uow_factory
         self._runtime_identities = runtime_identities
         self._clock = clock
 
     async def require_current(self) -> OpenAISpeechActivationPolicySnapshot:
         now = _trusted_now(self._clock.now())
 
-        def require(transaction: UnitOfWorkProtocol) -> OpenAISpeechActivationPolicySnapshot:
+        def require(transaction: UnitOfWorkProtocol) -> _PolicySnapshotFields:
             store = ProviderReviewStore(transaction, self._runtime_identities)
             stt = store.require_current(_PROVIDER, _STT_MODEL, _STT_PURPOSE, now)
             tts = store.require_current(_PROVIDER, _TTS_MODEL, _TTS_PURPOSE, now)
             stt_review_canonical_sha256 = hashlib.sha256(canonical_bytes(stt)).hexdigest()
             tts_review_canonical_sha256 = hashlib.sha256(canonical_bytes(tts)).hexdigest()
             if not hmac.compare_digest(
                 stt.provider_hard_limit.project_id_commitment_sha256,
                 tts.provider_hard_limit.project_id_commitment_sha256,
             ):
                 raise PermissionError(_ERROR)
             if (
                 stt.review_version != tts.review_version
                 or stt.endpoint != tts.endpoint
                 or stt.region != tts.region
                 or stt.source_sha256 != tts.source_sha256
                 or stt.expires_at.astimezone(UTC) != tts.expires_at.astimezone(UTC)
                 or not hmac.compare_digest(
                     stt_review_canonical_sha256,
                     tts_review_canonical_sha256,
                 )
                 or stt.provider_hard_limit != tts.provider_hard_limit
             ):
                 raise PermissionError(_ERROR)
             hard_limit = stt.provider_hard_limit
-            return OpenAISpeechActivationPolicySnapshot(
+            policy = OpenAISpeechActivationPolicySnapshot(
                 provider=_PROVIDER,
                 endpoint=_ENDPOINT,
                 region=_REGION,
                 review_version=stt.review_version,
                 project_id_commitment_sha256=hard_limit.project_id_commitment_sha256,
                 provider_review_canonical_sha256=stt_review_canonical_sha256,
                 provider_review_source_sha256=stt.source_sha256,
                 provider_review_expires_at=stt.expires_at.astimezone(UTC),
                 hard_limit_settings_commitment_sha256=hard_limit.settings_commitment_sha256,
                 hard_limit_dashboard_evidence_sha256=hard_limit.dashboard_evidence_sha256,
                 hard_limit_threshold_micros_usd=hard_limit.threshold_micros_usd,
                 hard_limit_currency=hard_limit.currency,
                 hard_limit_interval=hard_limit.interval,
                 hard_limit_enforcement_status=hard_limit.enforcement_status,
                 runtime_credential_kind=hard_limit.runtime_credential_kind,
                 runtime_admin_key_present=hard_limit.runtime_admin_key_present,
                 stt_model=_STT_MODEL,
                 tts_model=_TTS_MODEL,
             )
+            # Validate on the worker, but only transfer immutable data: the public
+            # snapshot has methods and cannot cross the strict result boundary.
+            return (
+                policy.provider,
+                policy.endpoint,
+                policy.region,
+                policy.review_version,
+                policy.project_id_commitment_sha256,
+                policy.provider_review_canonical_sha256,
+                policy.provider_review_source_sha256,
+                policy.provider_review_expires_at,
+                policy.hard_limit_settings_commitment_sha256,
+                policy.hard_limit_dashboard_evidence_sha256,
+                policy.hard_limit_threshold_micros_usd,
+                policy.hard_limit_currency,
+                policy.hard_limit_interval,
+                policy.hard_limit_enforcement_status,
+                policy.runtime_credential_kind,
+                policy.runtime_admin_key_present,
+                policy.stt_model,
+                policy.tts_model,
+            )
 
         try:
             async with self._uow_factory() as uow:
                 result = await uow.run_sync(require)
                 await uow.rollback()
+            return OpenAISpeechActivationPolicySnapshot(*result)
         except asyncio.CancelledError:
             raise
         except Exception:
             raise PermissionError(_ERROR) from None
-        return result
 
 
 class SqlOpenAISpeechActivationCommissioningGateway:
     """Durable owner-commissioning governance before a billable OpenAI probe."""
 
     def __init__(
         self,
         uow_factory: AsyncUnitOfWorkFactory,
         *,
         policy_guard: OpenAISpeechActivationPolicyGuard,
         clock: Clock,
         receipt_id_factory: Callable[[], UUID] = uuid4,
     ) -> None:
         if not callable(uow_factory):
             raise TypeError("openai speech activation uow factory required")
         if not callable(getattr(policy_guard, "require_current", None)):
             raise TypeError("openai speech activation policy guard required")
         if not callable(getattr(clock, "now", None)):
             raise TypeError("openai speech activation clock required")
         if not callable(receipt_id_factory):
             raise TypeError("openai speech activation receipt id factory required")
         self._uow_factory = uow_factory
         self._policy_guard = policy_guard
         self._clock = clock
         self._receipt_id_factory = receipt_id_factory
 
     async def run_probe(
         self,
         *,
         policy: OpenAISpeechActivationPolicySnapshot,
         purpose: Literal["cloud_stt", "cloud_tts"],
         model: Literal["gpt-transcribe", "tts-1"],
         request_capture: bytes,
         input_bytes: int,
         input_units: int,
         usage_ceiling_units: int,
         invoke: Callable[[], Awaitable[OpenAISpeechActivationProviderResponse]],
     ) -> OpenAIProviderProbeCapture:
         policy = _require_policy_snapshot(policy)
         _require_purpose_model(purpose, model)
         request_capture = _bounded_bytes(request_capture, label="request")
         input_bytes = _bounded_units(input_bytes, label="input bytes")
         input_units = _bounded_units(input_units, label="input units")
         usage_ceiling_units = _bounded_units(usage_ceiling_units, label="usage ceiling")
         if len(request_capture) != input_bytes or usage_ceiling_units < input_units:


diff --git a/tests/integration/storage/test_openai_speech_policy_worker_boundary.py b/tests/integration/storage/test_openai_speech_policy_worker_boundary.py
new file mode 100644
index 0000000..b8bfcef
--- /dev/null
+++ b/tests/integration/storage/test_openai_speech_policy_worker_boundary.py
@@ -0,0 +1,197 @@
+from __future__ import annotations
+
+import asyncio
+import hashlib
+from dataclasses import replace
+from datetime import UTC, datetime, timedelta
+
+import pytest
+from sqlalchemy import event
+from tuntun_contracts.base import canonical_bytes
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
+    AsyncUnitOfWork,
+    AsyncUnitOfWorkFactory,
+)
+from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
+from tuntun_core.services.providers.openai_speech_activation_commissioning import (
+    OpenAISpeechActivationPolicySnapshot,
+    SqlOpenAISpeechActivationPolicyGuard,
+)
+from tuntun_core.services.providers.review import (
+    ProviderReviewV1,
+    RuntimeProviderIdentity,
+    commission_openai_provider_review_for_owner_attended_ceremony,
+)
+
+from tests.integration.storage.conftest import MigratedDatabase
+
+NOW = datetime(2026, 9, 9, 9, tzinfo=UTC)
+PROJECT_ID = "proj_synthetic_policy_boundary"
+ERROR = "^openai_speech_activation_commissioning_unavailable$"
+
+
+class FixedClock:
+    def __init__(self, now: datetime = NOW) -> None:
+        self.value = now
+
+    def now(self) -> datetime:
+        return self.value
+
+
+class RuntimeIdentities:
+    def __init__(self) -> None:
+        self.identity = RuntimeProviderIdentity(
+            hashlib.sha256(PROJECT_ID.encode("ascii")).hexdigest(),
+            "project_service_account",
+            False,
+        )
+        self.cancel = False
+        self.calls = 0
+
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        assert provider == "openai"
+        self.calls += 1
+        if self.cancel:
+            raise asyncio.CancelledError("synthetic policy cancellation")
+        return self.identity
+
+
+def _seed(database: MigratedDatabase, identities: RuntimeIdentities) -> ProviderReviewV1:
+    with UnitOfWork(database.engine) as transaction:
+        review = commission_openai_provider_review_for_owner_attended_ceremony(
+            transaction,
+            identities,
+            source_capture=b"synthetic reviewed policy",
+            hard_limit_response=(
+                b'{"object":"project.spend_limit","threshold_amount":10000,'
+                b'"currency":"USD","interval":"month",'
+                b'"enforcement":{"status":"enforcing"}}'
+            ),
+            observed_project_id=PROJECT_ID,
+            expected_provider_version=1,
+            expires_at=NOW + timedelta(days=1),
+            allow_attended_commissioning=True,
+            now=NOW,
+        )
+        transaction.commit()
+    identities.calls = 0
+    return review
+
+
+class TrackedFactory:
+    def __init__(self, database: MigratedDatabase) -> None:
+        self.factory = AsyncUnitOfWorkFactory(database.engine)
+        self.units: list[AsyncUnitOfWork] = []
+        self.connections: set[int] = set()
+        event.listen(database.engine, "connect", self._connected)
+        event.listen(database.engine, "close", self._closed)
+
+    def _connected(self, connection: object, record: object) -> None:
+        self.connections.add(id(connection))
+
+    def _closed(self, connection: object, record: object) -> None:
+        self.connections.remove(id(connection))
+
+    def __call__(self) -> AsyncUnitOfWork:
+        unit = self.factory()
+        self.units.append(unit)
+        return unit
+
+    def assert_released(self) -> None:
+        assert self.units
+        assert all(unit._sync is None and not unit._owns_lock for unit in self.units)
+        assert self.factory._active_owner is None
+        assert not self.factory._transaction_lock.locked()
+        assert not self.connections
+
+
+@pytest.mark.asyncio
+async def test_current_policy_crosses_real_worker_boundary_with_exact_values(
+    migrated_database: MigratedDatabase,
+) -> None:
+    identities = RuntimeIdentities()
+    review = _seed(migrated_database, identities)
+    factory = TrackedFactory(migrated_database)
+    hard_limit = review.provider_hard_limit
+    expected = OpenAISpeechActivationPolicySnapshot(
+        provider="openai",
+        endpoint="https://api.openai.com/v1",
+        region="global",
+        review_version=review.review_version,
+        project_id_commitment_sha256=hard_limit.project_id_commitment_sha256,
+        provider_review_canonical_sha256=hashlib.sha256(canonical_bytes(review)).hexdigest(),
+        provider_review_source_sha256=review.source_sha256,
+        provider_review_expires_at=review.expires_at,
+        hard_limit_settings_commitment_sha256=hard_limit.settings_commitment_sha256,
+        hard_limit_dashboard_evidence_sha256=hard_limit.dashboard_evidence_sha256,
+        hard_limit_threshold_micros_usd=hard_limit.threshold_micros_usd,
+        hard_limit_currency="USD",
+        hard_limit_interval="provider_month",
+        hard_limit_enforcement_status="enforcing",
+        runtime_credential_kind="project_service_account",
+        runtime_admin_key_present=False,
+        stt_model="gpt-transcribe",
+        tts_model="tts-1",
+    )
+    try:
+        result = await SqlOpenAISpeechActivationPolicyGuard(
+            factory, identities, FixedClock()
+        ).require_current()
+        assert type(result) is OpenAISpeechActivationPolicySnapshot
+        assert result == expected
+        assert result.commitment_sha256() == expected.commitment_sha256()
+        assert identities.calls == 2
+        assert factory.factory._quarantined_result_total == 0
+        factory.assert_released()
+    finally:
+        await factory.factory.aclose()
+        factory.assert_released()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("invalid", ["expired", "malformed", "runtime_identity"])
+async def test_invalid_policy_fails_closed_and_releases_real_worker(
+    migrated_database: MigratedDatabase,
+    invalid: str,
+) -> None:
+    identities = RuntimeIdentities()
+    _seed(migrated_database, identities)
+    clock = FixedClock()
+    if invalid == "expired":
+        clock.value += timedelta(days=1)
+    elif invalid == "malformed":
+        with UnitOfWork(migrated_database.engine) as transaction:
+            transaction.exec_driver_sql(
+                "UPDATE runtime_settings SET value_json='{}' WHERE key='provider.review.openai'"
+            )
+            transaction.commit()
+    else:
+        identities.identity = replace(identities.identity, project_id_commitment_sha256="a" * 64)
+    factory = TrackedFactory(migrated_database)
+    try:
+        with pytest.raises(PermissionError, match=ERROR) as captured:
+            await SqlOpenAISpeechActivationPolicyGuard(factory, identities, clock).require_current()
+        assert captured.value.__cause__ is None
+        factory.assert_released()
+    finally:
+        await factory.factory.aclose()
+        factory.assert_released()
+
+
+@pytest.mark.asyncio
+async def test_policy_cancellation_is_preserved_and_releases_real_worker(
+    migrated_database: MigratedDatabase,
+) -> None:
+    identities = RuntimeIdentities()
+    _seed(migrated_database, identities)
+    identities.cancel = True
+    factory = TrackedFactory(migrated_database)
+    try:
+        with pytest.raises(asyncio.CancelledError, match="synthetic policy cancellation"):
+            await SqlOpenAISpeechActivationPolicyGuard(
+                factory, identities, FixedClock()
+            ).require_current()
+        factory.assert_released()
+    finally:
+        await factory.factory.aclose()
+        factory.assert_released()


