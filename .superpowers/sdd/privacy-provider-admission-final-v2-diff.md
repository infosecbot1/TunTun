# privacy-provider-admission incremental review final-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/providers/privacy_admission.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/apps/core/src/tuntun_core/services/providers/privacy_admission.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/privacy_admission.py
index e69de29..e4ad6bb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/apps/core/src/tuntun_core/services/providers/privacy_admission.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/privacy_admission.py
@@ -0,0 +1,92 @@
+from __future__ import annotations
+
+from dataclasses import dataclass
+from typing import Annotated, Self
+from uuid import UUID
+
+from pydantic import Field, field_validator, model_validator
+from tuntun_contracts.base import ContractModel
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_privacy_atomic import GENERATION_MAX
+
+
+class RoutePrivacyBindingV1(ContractModel):
+    process_epoch: UUID
+    # Native counters exceed JCS's safe integer range; persist exact decimal text.
+    generation: Annotated[str, Field(min_length=1, max_length=19, pattern=r"^[1-9][0-9]*$")]
+    raw_word: Annotated[str, Field(min_length=1, max_length=20, pattern=r"^(0|[1-9][0-9]*)$")]
+
+    @field_validator("generation", "raw_word", mode="before")
+    @classmethod
+    def exact_decimal_strings(cls, value: object) -> str:
+        if type(value) is not str:
+            raise ValueError("privacy binding requires exact decimal strings")
+        return value
+
+    @model_validator(mode="after")
+    def exact_types(self) -> Self:
+        if (
+            type(self.process_epoch) is not UUID
+            or type(self.generation) is not str
+            or type(self.raw_word) is not str
+        ):
+            raise TypeError("privacy binding requires exact field types")
+        if int(self.generation) > GENERATION_MAX or int(self.raw_word) > (1 << 64) - 1:
+            raise ValueError("privacy binding exceeds native integer range")
+        return self
+
+
+@dataclass(frozen=True, slots=True)
+class RoutePrivacyPermit:
+    authority: PrivacyAuthorityStore
+    binding: RoutePrivacyBindingV1
+
+    def __post_init__(self) -> None:
+        if type(self.authority) is not PrivacyAuthorityStore:
+            raise TypeError("privacy authority must be an exact PrivacyAuthorityStore")
+        if type(self.binding) is not RoutePrivacyBindingV1:
+            raise TypeError("privacy binding must be an exact RoutePrivacyBindingV1")
+        self.require_current()
+
+    def require_current(self) -> None:
+        snapshot = self.authority.state_snapshot()
+        if (
+            snapshot.closed
+            or snapshot.process_epoch != self.binding.process_epoch
+            or str(snapshot.generation) != self.binding.generation
+            or str(snapshot.raw_word) != self.binding.raw_word
+        ):
+            raise PermissionError("route_invalidated:privacy")
+
+
+def capture_privacy_permit(authority: PrivacyAuthorityStore | None) -> RoutePrivacyPermit | None:
+    if authority is None:
+        return None
+    if type(authority) is not PrivacyAuthorityStore:
+        raise TypeError("privacy authority must be an exact PrivacyAuthorityStore")
+    snapshot = authority.state_snapshot()
+    if snapshot.closed:
+        raise PermissionError("route_invalidated:privacy")
+    return RoutePrivacyPermit(
+        authority,
+        RoutePrivacyBindingV1(
+            process_epoch=snapshot.process_epoch,
+            generation=str(snapshot.generation),
+            raw_word=str(snapshot.raw_word),
+        ),
+    )
+
+
+def require_privacy_binding(
+    permit: RoutePrivacyPermit | None,
+    binding: RoutePrivacyBindingV1 | None,
+) -> None:
+    if permit is None and binding is None:
+        return
+    if (
+        type(permit) is not RoutePrivacyPermit
+        or type(binding) is not RoutePrivacyBindingV1
+        or permit.binding != binding
+    ):
+        raise PermissionError("route_invalidated:privacy")
+    permit.require_current()

## apps/core/src/tuntun_core/services/providers/route_authorization.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/apps/core/src/tuntun_core/services/providers/route_authorization.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/route_authorization.py
index 22c2e51..f8a0bd5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/apps/core/src/tuntun_core/services/providers/route_authorization.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/route_authorization.py
@@ -8,34 +8,42 @@ from functools import partial
 from types import TracebackType
 from typing import Annotated, Literal, Protocol, Self
 from uuid import UUID, uuid4
 
 from pydantic import AwareDatetime, Field, model_validator
 from tuntun_contracts.base import (
     Commitment,
     ContractModel,
     ContractParseError,
     canonical_bytes,
+    canonical_mapping_bytes,
     parse_contract_json,
 )
 from tuntun_contracts.budget import LlmUsageUnits, SttUsageUnits, TtsUsageUnits
 from tuntun_contracts.provider import (
     RouteAuthorization,
     RouteAuthorizationRequest,
     RouteConsumption,
 )
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
 from tuntun_core.services.privacy.route_receipts import PrivacyRouteReceiptVerifier
 from tuntun_core.services.transactions.protocols import (
     AsyncUnitOfWorkProtocol,
     UnitOfWorkProtocol,
 )
 
+from .privacy_admission import (
+    RoutePrivacyBindingV1,
+    RoutePrivacyPermit,
+    capture_privacy_permit,
+    require_privacy_binding,
+)
 from .review import ProviderReviewStore, RuntimeProviderIdentityReader
 from .route_verifier import authorization_from_request, verify_route_consumption
 
 _ROUTE_TTL = timedelta(seconds=30)
 _ROUTE_ENVELOPE_MAX_BYTES = 131_072
 _REVOCATION_SCAN_BATCH_SIZE = 128
 _ISSUE_OPERATION = "provider.route.authorize"
 _CONSUME_OPERATION = "provider.route.consume"
 
 
@@ -90,20 +98,21 @@ class QwenRouteActivationBindingV1(ContractModel):
         if not self.terms_reviewed_at < self.expires_at:
             raise ValueError("qwen_route_activation_expiry_mismatch")
         return self
 
 
 class RouteAuthorizationEnvelopeV1(ContractModel):
     schema_version: Literal["1.0"] = "1.0"
     route: RouteAuthorization
     subject_authority_generation: Annotated[int | None, Field(default=None, ge=1)]
     qwen_activation: QwenRouteActivationBindingV1 | None = None
+    privacy_binding: RoutePrivacyBindingV1 | None = None
 
     @model_validator(mode="after")
     def bindings_match_route(self) -> Self:
         if (self.route.subject_id is None) != (self.subject_authority_generation is None):
             raise ValueError("route_subject_authority_generation_mismatch")
         if (self.route.provider == "qwen") != (self.qwen_activation is not None):
             raise ValueError("route_qwen_activation_binding_mismatch")
         if self.qwen_activation is not None and self.route.model != "qwen3.7-plus":
             raise ValueError("route_qwen_activation_binding_mismatch")
         return self
@@ -264,26 +273,36 @@ def _utc_storage(value: datetime) -> str:
 def _runtime_key(authorization_id: UUID) -> str:
     if type(authorization_id) is not UUID:
         raise TypeError("authorization_id must be an exact UUID")
     return f"route.authorization.{authorization_id}"
 
 
 def _parse_persisted_route_envelope(raw: object) -> RouteAuthorizationEnvelopeV1:
     if type(raw) is not str:
         raise PermissionError("route_authorization_corrupt")
     try:
-        return parse_contract_json(
+        envelope = parse_contract_json(
             RouteAuthorizationEnvelopeV1,
             raw.encode("utf-8"),
             max_bytes=_ROUTE_ENVELOPE_MAX_BYTES,
-            require_canonical=True,
         )
+        encoded = raw.encode("utf-8")
+        if canonical_bytes(envelope) != encoded:
+            # Older canonical envelopes predate the optional native binding.
+            # Only that field may be absent; all other canonical checks remain.
+            legacy = envelope.model_dump(mode="json")
+            if envelope.privacy_binding is not None:
+                raise ContractParseError("route envelope is not canonical")
+            del legacy["privacy_binding"]
+            if canonical_mapping_bytes(legacy) != encoded:
+                raise ContractParseError("route envelope is not canonical")
+        return envelope
     except (ContractParseError, UnicodeError, ValueError):
         raise PermissionError("route_authorization_corrupt") from None
 
 
 async def attach_current_consent_receipts(
     draft: ConsentReceiptAttachable,
     consent_evidence: ConsentEvidenceReader,
     now: datetime,
 ) -> ConsentReceiptAttachable:
     evidence = await consent_evidence.require(
@@ -894,29 +913,35 @@ class SqlRoutePrerequisites:
 
 
 class RouteAuthorizationService:
     def __init__(
         self,
         uow_factory: AsyncUnitOfWorkFactory,
         prerequisites: RoutePrerequisites,
         clock: Clock,
         *,
         authorization_id_factory: Callable[[], UUID] = uuid4,
+        privacy_authority: PrivacyAuthorityStore | None = None,
     ) -> None:
+        if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
+            raise TypeError("privacy authority must be an exact PrivacyAuthorityStore")
+        self._privacy_authority = privacy_authority
         self._uow_factory = uow_factory
         self._prerequisites = prerequisites
         self._clock = clock
         self._authorization_id_factory = authorization_id_factory
 
     async def authorize(self, request: RouteAuthorizationRequest) -> RouteAuthorization:
         if type(request) is not RouteAuthorizationRequest:
             raise TypeError("request must be an exact RouteAuthorizationRequest")
+        permit = capture_privacy_permit(self._privacy_authority)
+        committed = False
         async with self._uow_factory() as uow:
             already_issued = await uow.run_sync(
                 lambda transaction: _idempotency_exists(
                     transaction,
                     _ISSUE_OPERATION,
                     request.household_id,
                     request.attempt_id,
                 )
             )
             if already_issued:
@@ -958,38 +983,40 @@ class RouteAuthorizationService:
                 raise RuntimeError("authorization id factory must return an exact UUID")
             route = authorization_from_request(
                 request,
                 authorization_id=authorization_id,
                 expires_at=now + _ROUTE_TTL,
             )
             envelope = RouteAuthorizationEnvelopeV1(
                 route=route,
                 subject_authority_generation=subject_generation,
                 qwen_activation=qwen_activation,
+                privacy_binding=None if permit is None else permit.binding,
             )
 
             def persist_authorization(transaction: UnitOfWorkProtocol) -> tuple[int, int]:
                 writer_now = _trusted_now(self._clock)
                 if writer_now < now:
                     raise RuntimeError("route authorization clock moved backwards")
                 if writer_now >= route.expires_at.astimezone(UTC):
                     raise PermissionError("route_authorization_expired")
                 self._prerequisites.require_authorizable_in_transaction(
                     transaction,
                     envelope,
                     writer_now,
                 )
                 persisted_at = _trusted_now(self._clock)
                 if persisted_at < writer_now:
                     raise RuntimeError("route authorization clock moved backwards")
                 if persisted_at >= route.expires_at.astimezone(UTC):
                     raise PermissionError("route_authorization_expired")
+                require_privacy_binding(permit, envelope.privacy_binding)
                 route_count = transaction.exec_driver_sql(
                     "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
                     "VALUES(?,?,1,?)",
                     (
                         _runtime_key(route.authorization_id),
                         canonical_bytes(envelope).decode("utf-8"),
                         _utc_storage(persisted_at),
                     ),
                 ).rowcount
                 receipt_count = transaction.exec_driver_sql(
@@ -1007,42 +1034,49 @@ class RouteAuthorizationService:
                         _utc_storage(persisted_at),
                         _utc_storage(route.expires_at),
                     ),
                 ).rowcount
                 return route_count, receipt_count
 
             persisted = await uow.run_sync(persist_authorization)
             if persisted != (1, 1):
                 raise RuntimeError("route authorization persistence lost ownership")
             await uow.commit()
-            return route
-        raise RuntimeError("route authorization transaction suppressed an exception")
+            require_privacy_binding(permit, envelope.privacy_binding)
+            committed = True
+        if not committed:
+            raise RuntimeError("route authorization transaction suppressed an exception")
+        require_privacy_binding(permit, envelope.privacy_binding)
+        return route
 
     async def consume(
         self,
         authorization_id: UUID,
         consumption: RouteConsumption,
-    ) -> None:
+    ) -> RoutePrivacyPermit | None:
         if type(authorization_id) is not UUID:
             raise TypeError("authorization_id must be an exact UUID")
         if type(consumption) is not RouteConsumption:
             raise TypeError("consumption must be an exact RouteConsumption")
+        permit = capture_privacy_permit(self._privacy_authority)
+        committed = False
         async with self._uow_factory() as uow:
             raw = await uow.run_sync(
                 lambda transaction: _select_text_setting(
                     transaction,
                     _runtime_key(authorization_id),
                 )
             )
             if raw is None:
                 raise PermissionError("route_authorization_unknown")
             envelope = _parse_persisted_route_envelope(raw)
+            require_privacy_binding(permit, envelope.privacy_binding)
             route = envelope.route
             if route.authorization_id != authorization_id:
                 raise PermissionError("route_authorization_corrupt")
             already_consumed = await uow.run_sync(
                 lambda transaction: _consumption_exists(
                     transaction,
                     route.household_id,
                     route.authorization_id,
                 )
             )
@@ -1077,20 +1111,21 @@ class RouteAuthorizationService:
                     transaction,
                     envelope,
                     consumption,
                     writer_now,
                 )
                 receipt_now = _trusted_now(self._clock)
                 if receipt_now < writer_now:
                     raise RuntimeError("route authorization clock moved backwards")
                 verify_route_consumption(route, consumption, now=receipt_now)
                 receipt_id = uuid4()
+                require_privacy_binding(permit, envelope.privacy_binding)
                 return transaction.exec_driver_sql(
                     "INSERT INTO idempotency_receipts("
                     "id,operation,scope,idempotency_key,state,"
                     "first_seen_at,last_seen_at,expires_at"
                     ") VALUES(?,?,?,?,?,?,?,?)",
                     (
                         str(receipt_id),
                         _CONSUME_OPERATION,
                         str(route.household_id),
                         str(route.authorization_id),
@@ -1098,20 +1133,26 @@ class RouteAuthorizationService:
                         _utc_storage(receipt_now),
                         _utc_storage(receipt_now),
                         _utc_storage(route.expires_at),
                     ),
                 ).rowcount
 
             persisted = await uow.run_sync(persist_consumption)
             if persisted != 1:
                 raise RuntimeError("route consumption persistence lost ownership")
             await uow.commit()
+            require_privacy_binding(permit, envelope.privacy_binding)
+            committed = True
+        if not committed:
+            raise RuntimeError("route consumption transaction suppressed an exception")
+        require_privacy_binding(permit, envelope.privacy_binding)
+        return permit
 
     async def count_consumptions(self, authorization_id: UUID) -> int:
         if type(authorization_id) is not UUID:
             raise TypeError("authorization_id must be an exact UUID")
         async with self._uow_factory() as uow:
             value = await uow.run_sync(
                 lambda transaction: transaction.exec_driver_sql(
                     "SELECT count(*) FROM idempotency_receipts "
                     "WHERE operation = ? AND idempotency_key = ?",
                     (_CONSUME_OPERATION, str(authorization_id)),

## apps/core/src/tuntun_core/services/providers/gateway.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/apps/core/src/tuntun_core/services/providers/gateway.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/gateway.py
index 5e52efb..c66441c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/apps/core/src/tuntun_core/services/providers/gateway.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/gateway.py
@@ -3,20 +3,22 @@ from __future__ import annotations
 import asyncio
 import unicodedata
 from collections.abc import AsyncIterator, Awaitable, Callable
 from contextlib import AbstractAsyncContextManager, asynccontextmanager
 from dataclasses import dataclass, field
 from typing import Any, Literal, cast
 from uuid import UUID
 
 from tuntun_contracts.budget import ProviderUsageReceiptV1, UsageUnits
 
+from .privacy_admission import RoutePrivacyPermit
+
 
 class ProviderNotSentError(Exception):
     def __init__(
         self,
         reservation_id: UUID,
         attempt_id: UUID,
         evidence_code: str,
         cause: Exception,
     ) -> None:
         super().__init__("provider_network_not_started")
@@ -123,24 +125,26 @@ class ProviderGateway:
 
     @property
     def supported_purposes(self) -> frozenset[str]:
         return self._SUPPORTED_PURPOSES
 
     async def _claim(
         self,
         route: Any,
         consumption: Any,
         redaction_receipt_id: UUID | None,
-    ) -> tuple[UUID, Any]:
+    ) -> tuple[UUID, Any, RoutePrivacyPermit | None]:
         stage = "consume"
         try:
-            await self._authorizations.consume(route.authorization_id, consumption)
+            permit = await self._authorizations.consume(route.authorization_id, consumption)
+            if permit is not None and type(permit) is not RoutePrivacyPermit:
+                raise TypeError("route privacy permit must be an exact RoutePrivacyPermit")
             stage = "claim"
             call_id = await self._calls.begin(route, consumption, redaction_receipt_id)
             stage = "mark_sent"
             await self._budget.mark_sent(route.budget_reservation_id, route.attempt_id)
         except asyncio.CancelledError as error:
             raise ProviderNotSentCancellation(
                 route.budget_reservation_id,
                 route.attempt_id,
                 f"{stage}_cancelled_before_network",
                 error,
@@ -150,21 +154,21 @@ class ProviderGateway:
                 route.budget_reservation_id,
                 route.attempt_id,
                 f"{stage}_failed_before_network",
                 error,
             ) from error
         try:
             accounting = await self._budget.require_accounting_context(route, consumption)
         except BaseException:
             await self._finish_durably(_TerminalState(), call_id, "failed", route, None)
             raise
-        return call_id, accounting
+        return call_id, accounting, permit
 
     @staticmethod
     def _resolve_billable(
         accounting: Any,
         observation: ProviderUsageObservation,
     ) -> tuple[str, UsageUnits]:
         if observation.evidence_state == "invalid_or_over_ceiling":
             raise ValueError("provider accounting evidence invalid")
         if accounting.primary_accounting_basis == "request_bound_exact":
             if observation.evidence_state != "exact" or observation.reported_usage is not None:
@@ -247,22 +251,22 @@ class ProviderGateway:
         return cast(ProviderUsageReceiptV1, receipt)
 
     async def send[T](
         self,
         route: Any,
         consumption: Any,
         redaction_receipt_id: UUID | None,
         invoke: Callable[[], Awaitable[T]],
         observe: Callable[[T], Awaitable[ProviderUsageObservation]],
     ) -> GatewayResult[T]:
-        call_id, accounting = await self._claim(route, consumption, redaction_receipt_id)
-        return await self._send_claimed(route, call_id, accounting, invoke, observe)
+        call_id, accounting, permit = await self._claim(route, consumption, redaction_receipt_id)
+        return await self._send_claimed(route, call_id, accounting, invoke, observe, permit)
 
     async def send_preclaimed[T](
         self,
         route: Any,
         call_id: UUID,
         accounting: Any,
         invoke: Callable[[], Awaitable[T]],
         observe: Callable[[T], Awaitable[ProviderUsageObservation]],
     ) -> GatewayResult[T]:
         if getattr(route, "purpose", None) != "web_search":
@@ -273,24 +277,29 @@ class ProviderGateway:
             raise PermissionError("preclaimed_search_accounting_required")
         return await self._send_claimed(route, call_id, accounting, invoke, observe)
 
     async def _send_claimed[T](
         self,
         route: Any,
         call_id: UUID,
         accounting: Any,
         invoke: Callable[[], Awaitable[T]],
         observe: Callable[[T], Awaitable[ProviderUsageObservation]],
+        permit: RoutePrivacyPermit | None = None,
     ) -> GatewayResult[T]:
         terminal = _TerminalState()
         try:
+            if permit is not None:
+                permit.require_current()
             await self._calls.mark_network_invocation_starting(call_id)
+            if permit is not None:
+                permit.require_current()
             value = await invoke()
             try:
                 observation = await observe(value)
             except asyncio.CancelledError:
                 await self._finish_durably(terminal, call_id, "succeeded", route, None)
                 raise
             except BaseException as error:
                 await self._finish_durably(terminal, call_id, "succeeded", route, None)
                 raise ProviderUsageUnknownError("provider_usage_invalid_unknown_overage") from error
             receipt = await self._finish_success(terminal, call_id, route, accounting, observation)
@@ -306,24 +315,28 @@ class ProviderGateway:
 
     @asynccontextmanager
     async def open_stream[T](
         self,
         route: Any,
         consumption: Any,
         redaction_receipt_id: UUID | None,
         open_response: Callable[[], AbstractAsyncContextManager[T]],
         observe: Callable[[T], Awaitable[ProviderUsageObservation]],
     ) -> AsyncIterator[GatewayStreamLease[T]]:
-        call_id, accounting = await self._claim(route, consumption, redaction_receipt_id)
+        call_id, accounting, permit = await self._claim(route, consumption, redaction_receipt_id)
         terminal = _TerminalState()
         try:
+            if permit is not None:
+                permit.require_current()
             await self._calls.mark_network_invocation_starting(call_id)
+            if permit is not None:
+                permit.require_current()
             async with open_response() as response:
 
                 async def finalize() -> UUID:
                     nonlocal terminal
                     if terminal.outcome is not None:
                         raise RuntimeError("provider stream already terminal")
                     try:
                         observation = await observe(response)
                     except asyncio.CancelledError:
                         await self._finish_durably(terminal, call_id, "succeeded", route, None)

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index 30b791d..af52e3e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -1618,37 +1618,39 @@ class _SqlCurrentOwnerGuardianRouteSubjectAuthority:
 
 
 def _build_production_route_authorizer(
     *,
     sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     task1_identity: Task1IdentityContainer,
     runtime_provider_identities: _FixedPathKeychainRuntimeProviderIdentityReader,
     privacy_receipts: PrivacyRouteReceiptRepository,
     qwen_activation_store: RouteQwenActivationStore | None = None,
+    privacy_authority: PrivacyAuthorityStore | None = None,
 ) -> RouteAuthorizationService:
     if type(privacy_receipts) is not PrivacyRouteReceiptRepository:
         raise TypeError("production privacy route receipt repository required")
     if type(runtime_provider_identities) is not _FixedPathKeychainRuntimeProviderIdentityReader:
         raise TypeError("production runtime provider identity reader exact type required")
     prerequisites = SqlRoutePrerequisites(
         clock,
         _SqlCurrentOwnerGuardianRouteSubjectAuthority(clock),
         task1_identity.identity_services.consent_hmac_verifier,
         runtime_provider_identities,
         privacy_receipts=privacy_receipts,
         qwen_activation_store=qwen_activation_store,
     )
     return RouteAuthorizationService(
         sqlcipher_uow_factory,
         prerequisites,
         clock,
+        privacy_authority=privacy_authority,
     )
 
 
 class _SqlSearchRoutePersistence:
     def __init__(
         self,
         *,
         uow_factory: AsyncUnitOfWorkFactory,
         routes: SqlSearchRouteAuthorizations,
     ) -> None:
@@ -2375,20 +2377,21 @@ class ProductionContainer:
                 receipt_hmac_root=task1_keys.receipt.root_key,
                 receipt_hmac_key_id=task1_keys.receipt.key_id,
             )
             route_authorizer = _build_production_route_authorizer(
                 sqlcipher_uow_factory=sqlcipher_uow_factory,
                 clock=clock,
                 task1_identity=task1_identity,
                 runtime_provider_identities=runtime_provider_identities,
                 privacy_receipts=privacy_route_receipts,
                 qwen_activation_store=qwen_activation_store,
+                privacy_authority=privacy_authority,
             )
             core = CoreContainer(
                 sqlcipher_uow_factory=sqlcipher_uow_factory,
                 clock=clock,
                 route_authorizer=route_authorizer,
                 price_catalog=price_catalog,
                 provider_reviews=provider_reviews,
                 budget_evidence=budget_evidence,
                 provider_defaults=provider_defaults,
                 qwen_activation_store=qwen_activation_store,

## tests/integration/providers/test_native_privacy_routes.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/tests/integration/providers/test_native_privacy_routes.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_native_privacy_routes.py
index e69de29..97756e4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/tests/integration/providers/test_native_privacy_routes.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_native_privacy_routes.py
@@ -0,0 +1,290 @@
+import json
+from uuid import uuid4
+
+import pytest
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
+from tuntun_core.services.providers.route_authorization import RouteAuthorizationService
+from tuntun_privacy_atomic import GENERATION_MAX
+
+from tests.integration.providers.test_route_authorization_once import (
+    _authorization_artifact_counts,
+    _seed_sql_route_prerequisites,
+    _sql_route_service,
+    _stored_envelope,
+)
+
+pytest_plugins = ("tests.fixtures.provider_routes",)
+
+
+def _open_authority(initial_generation=1):
+    authority = PrivacyAuthorityStore(uuid4(), initial_generation=initial_generation)
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    return authority
+
+
+def _service(factory, request, clock, authority):
+    prerequisites = _sql_route_service(factory, request, clock)._prerequisites
+    return RouteAuthorizationService(factory, prerequisites, clock, privacy_authority=authority)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("closed", (False, True))
+async def test_native_state_overrides_valid_sql_receipt(
+    route_uow_factory, provider_route_request, route_clock, closed
+):
+    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
+    authority = PrivacyAuthorityStore(uuid4())
+    if not closed:
+        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    service = _service(route_uow_factory, provider_route_request, route_clock, authority)
+    if closed:
+        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+            await service.authorize(provider_route_request)
+    else:
+        route = await service.authorize(provider_route_request)
+        assert route.privacy_receipt_id == provider_route_request.privacy_receipt_id
+
+
+@pytest.mark.asyncio
+async def test_binding_persisted_and_consumed_once(
+    route_uow_factory, provider_route_request, provider_route_consumption, route_clock, monkeypatch
+):
+    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
+    authority = _open_authority()
+    service = _service(route_uow_factory, provider_route_request, route_clock, authority)
+    route = await service.authorize(provider_route_request)
+    _, envelope = await _stored_envelope(route_uow_factory, route.authorization_id)
+    snapshot = authority.state_snapshot()
+    assert envelope.privacy_binding.process_epoch == snapshot.process_epoch
+    assert envelope.privacy_binding.generation == str(snapshot.generation)
+    assert envelope.privacy_binding.raw_word == str(snapshot.raw_word)
+    from tuntun_core.services.providers import route_authorization
+
+    original = route_authorization.capture_privacy_permit
+    retained = []
+
+    def capture(store):
+        permit = original(store)
+        retained.append(permit)
+        return permit
+
+    monkeypatch.setattr(route_authorization, "capture_privacy_permit", capture)
+    permit = await service.consume(route.authorization_id, provider_route_consumption)
+    assert type(permit) is RoutePrivacyPermit
+    assert retained == [permit] and retained[0] is permit
+    assert permit.authority is authority and permit.binding == envelope.privacy_binding
+    with pytest.raises(PermissionError, match="route_authorization_consumed"):
+        await service.consume(route.authorization_id, provider_route_consumption)
+    assert await service.count_consumptions(route.authorization_id) == 1
+
+
+class _HookUow:
+    def __init__(self, inner, hook, stage):
+        self.inner, self.hook, self.stage = inner, hook, stage
+
+    def __getattr__(self, name):
+        return getattr(self.inner, name)
+
+    async def __aenter__(self):
+        await self.inner.__aenter__()
+        return self
+
+    async def __aexit__(self, *args):
+        result = await self.inner.__aexit__(*args)
+        if self.stage == "exit":
+            self.hook()
+        return result
+
+    async def commit(self):
+        await self.inner.commit()
+        if self.stage == "commit":
+            self.hook()
+
+
+class _HookPrerequisites:
+    def __init__(self, inner, hook, stage):
+        self.inner, self.hook, self.stage = inner, hook, stage
+
+    def __getattr__(self, name):
+        return getattr(self.inner, name)
+
+    async def require_current_subject_authority(self, *args):
+        result = await self.inner.require_current_subject_authority(*args)
+        if self.stage == "subject":
+            self.hook()
+        return result
+
+    async def require_current_consent(self, *args):
+        await self.inner.require_current_consent(*args)
+        if self.stage == "consent":
+            self.hook()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", ("authorize", "consume"))
+@pytest.mark.parametrize("stage", ("subject", "consent", "commit", "exit"))
+@pytest.mark.parametrize("reopen", (False, True))
+async def test_closure_across_awaits_fences_retained_binding(
+    route_uow_factory,
+    provider_route_request,
+    provider_route_consumption,
+    route_clock,
+    operation,
+    stage,
+    reopen,
+):
+    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
+    authority = _open_authority()
+    service = _service(route_uow_factory, provider_route_request, route_clock, authority)
+    route = None
+    if operation == "consume":
+        route = await service.authorize(provider_route_request)
+
+    def close():
+        authority.close_and_capture()
+        if reopen:
+            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+
+    service._uow_factory = lambda: _HookUow(route_uow_factory(), close, stage)
+    service._prerequisites = _HookPrerequisites(service._prerequisites, close, stage)
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        if operation == "authorize":
+            await service.authorize(provider_route_request)
+        else:
+            await service.consume(route.authorization_id, provider_route_consumption)
+    durable = int(stage in {"commit", "exit"})
+    if operation == "authorize":
+        assert await _authorization_artifact_counts(route_uow_factory) == (durable, durable)
+    else:
+        service._uow_factory = route_uow_factory
+        assert await service.count_consumptions(route.authorization_id) == durable
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("mode", ("epoch", "generation", "bound_to_unbound", "unbound_to_bound"))
+async def test_mismatched_persisted_binding_cannot_be_consumed(
+    route_uow_factory, provider_route_request, provider_route_consumption, route_clock, mode
+):
+    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
+    authority = _open_authority()
+    issuer = _service(
+        route_uow_factory,
+        provider_route_request,
+        route_clock,
+        None if mode == "unbound_to_bound" else authority,
+    )
+    route = await issuer.authorize(provider_route_request)
+    if mode == "generation":
+        authority.close_and_capture()
+        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    consumer_authority = _open_authority() if mode == "epoch" else authority
+    consumer = _service(
+        route_uow_factory,
+        provider_route_request,
+        route_clock,
+        None if mode == "bound_to_unbound" else consumer_authority,
+    )
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        await consumer.consume(route.authorization_id, provider_route_consumption)
+    assert await consumer.count_consumptions(route.authorization_id) == 0
+
+
+@pytest.mark.asyncio
+async def test_explicit_unbound_mode_returns_none(
+    route_uow_factory, provider_route_request, provider_route_consumption, route_clock
+):
+    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
+    service = _service(route_uow_factory, provider_route_request, route_clock, None)
+    route = await service.authorize(provider_route_request)
+    assert await service.consume(route.authorization_id, provider_route_consumption) is None
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("bound", (False, True))
+async def test_legacy_envelope_without_binding_preserves_explicit_unbound_mode(
+    route_uow_factory, provider_route_request, provider_route_consumption, route_clock, bound
+):
+    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
+    service = _service(route_uow_factory, provider_route_request, route_clock, None)
+    route = await service.authorize(provider_route_request)
+    raw, _ = await _stored_envelope(route_uow_factory, route.authorization_id)
+    legacy = json.loads(raw)
+    del legacy["privacy_binding"]
+    async with route_uow_factory() as uow:
+        await uow.run_sync(
+            lambda tx: (
+                tx.exec_driver_sql(
+                    "UPDATE runtime_settings SET value_json = ? WHERE key = ?",
+                    (
+                        canonical_mapping_bytes(legacy).decode(),
+                        f"route.authorization.{route.authorization_id}",
+                    ),
+                ).rowcount
+            )
+        )
+        await uow.commit()
+    if bound:
+        service = _service(
+            route_uow_factory, provider_route_request, route_clock, _open_authority()
+        )
+        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+            await service.consume(route.authorization_id, provider_route_consumption)
+    else:
+        assert await service.consume(route.authorization_id, provider_route_consumption) is None
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("generation", ((1 << 53) + 1, GENERATION_MAX - 1))
+async def test_full_range_native_sql_roundtrip(
+    route_uow_factory, provider_route_request, provider_route_consumption, route_clock, generation
+):
+    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
+    authority = _open_authority(generation)
+    service = _service(route_uow_factory, provider_route_request, route_clock, authority)
+    route = await service.authorize(provider_route_request)
+    _, envelope = await _stored_envelope(route_uow_factory, route.authorization_id)
+    permit = await service.consume(route.authorization_id, provider_route_consumption)
+    assert permit.binding == envelope.privacy_binding
+    assert permit.binding.generation == str(authority.state_snapshot().generation)
+    assert permit.binding.raw_word == str(authority.state_snapshot().raw_word)
+    assert await service.count_consumptions(route.authorization_id) == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "field,value",
+    (
+        ("generation", "01"),
+        ("generation", str(GENERATION_MAX + 1)),
+        ("raw_word", str(1 << 64)),
+        ("raw_word", "١"),
+        ("raw_word", 4),
+    ),
+)
+async def test_malformed_persisted_decimal_binding_rejects(
+    route_uow_factory, provider_route_request, provider_route_consumption, route_clock, field, value
+):
+    await _seed_sql_route_prerequisites(route_uow_factory, provider_route_request, route_clock)
+    service = _service(route_uow_factory, provider_route_request, route_clock, _open_authority())
+    route = await service.authorize(provider_route_request)
+    raw, _ = await _stored_envelope(route_uow_factory, route.authorization_id)
+    invalid = json.loads(raw)
+    invalid["privacy_binding"][field] = value
+    async with route_uow_factory() as uow:
+        await uow.run_sync(
+            lambda tx: (
+                tx.exec_driver_sql(
+                    "UPDATE runtime_settings SET value_json = ? WHERE key = ?",
+                    (
+                        canonical_mapping_bytes(invalid).decode(),
+                        f"route.authorization.{route.authorization_id}",
+                    ),
+                ).rowcount
+            )
+        )
+        await uow.commit()
+    with pytest.raises(PermissionError, match="route_authorization_corrupt"):
+        await service.consume(route.authorization_id, provider_route_consumption)
+    assert await service.count_consumptions(route.authorization_id) == 0

## tests/unit/providers/test_native_privacy_gateway.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/tests/unit/providers/test_native_privacy_gateway.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/providers/test_native_privacy_gateway.py
index e69de29..ec000a5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/tests/unit/providers/test_native_privacy_gateway.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/providers/test_native_privacy_gateway.py
@@ -0,0 +1,224 @@
+from contextlib import asynccontextmanager
+from types import SimpleNamespace
+from uuid import uuid4
+
+import pytest
+from tuntun_contracts.budget import LlmUsageUnits
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.providers.gateway import (
+    ProviderGateway,
+    ProviderNotSentError,
+    ProviderUsageObservation,
+)
+from tuntun_core.services.providers.privacy_admission import (
+    RoutePrivacyBindingV1,
+    RoutePrivacyPermit,
+    capture_privacy_permit,
+    require_privacy_binding,
+)
+from tuntun_privacy_atomic import GENERATION_MAX
+
+pytest_plugins = ("tests.fixtures.provider_egress",)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("stream", (False, True))
+@pytest.mark.parametrize("stage", ("accounting", "network_start", "open", "unbound", "invalid"))
+@pytest.mark.parametrize("reopen", (False, True))
+async def test_gateway_fences_native_permit_and_terminalizes(
+    route, consumption, redaction_receipt_id, route_clock, stream, stage, reopen
+):
+    authority = PrivacyAuthorityStore(uuid4())
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    permit = None if stage == "unbound" else capture_privacy_permit(authority)
+    if stage == "invalid":
+        permit = SimpleNamespace(require_current=lambda: None)
+    events = []
+
+    def mutate(where):
+        if stage == where:
+            authority.close_and_capture()
+            if reopen:
+                authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+
+    class Authorizer:
+        async def consume(self, *_args):
+            return permit
+
+    class Budget:
+        async def mark_sent(self, *_args):
+            events.append("mark_sent")
+
+        async def require_accounting_context(self, *_args):
+            mutate("accounting")
+            return SimpleNamespace(
+                category="llm",
+                primary_accounting_basis="provider_reported_exact",
+                usage_ceiling=LlmUsageUnits(category="llm", input_tokens=2, output_tokens=2),
+                missing_evidence_policy="freeze_unknown_overage",
+            )
+
+    class Calls:
+        async def begin(self, *_args):
+            events.append("claim")
+            return uuid4()
+
+        async def mark_network_invocation_starting(self, *_args):
+            events.append("network_start")
+            mutate("network_start")
+
+        async def finish(self, _id, outcome, _route, receipt):
+            events.append((outcome, receipt is not None))
+
+    class Evidence:
+        def attest_provider_usage(self, **_kwargs):
+            return SimpleNamespace(receipt_id=uuid4())
+
+    async def invoke():
+        events.append("network")
+        return "ok"
+
+    @asynccontextmanager
+    async def open_response():
+        events.append("network")
+        yield "ok"
+
+    async def observe(_response):
+        return ProviderUsageObservation(
+            LlmUsageUnits(category="llm", input_tokens=1, output_tokens=1), "response_1"
+        )
+
+    gateway = ProviderGateway(Authorizer(), Budget(), Calls(), Evidence(), route_clock)
+
+    async def dispatch():
+        if stream:
+            async with gateway.open_stream(
+                route, consumption, redaction_receipt_id, open_response, observe
+            ) as lease:
+                await lease.finalize()
+        else:
+            await gateway.send(route, consumption, redaction_receipt_id, invoke, observe)
+
+    if stage == "invalid":
+        with pytest.raises(ProviderNotSentError) as caught:
+            await dispatch()
+        assert type(caught.value.cause) is TypeError
+        assert events == []
+    elif stage in {"accounting", "network_start"}:
+        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+            await dispatch()
+        assert "network" not in events
+        assert events[-1] == ("ambiguous", False)
+        assert ("network_start" in events) == (stage == "network_start")
+    else:
+        await dispatch()
+        assert events.count("network") == 1
+        assert events[-1] == ("succeeded", True)
+
+
+@pytest.mark.parametrize(
+    "field,value",
+    (
+        ("generation", True),
+        ("generation", 0),
+        ("generation", "0"),
+        ("generation", str(GENERATION_MAX + 1)),
+        ("raw_word", True),
+        ("raw_word", -1),
+        ("raw_word", 1 << 64),
+        ("process_epoch", "not-a-uuid"),
+    ),
+)
+def test_binding_rejects_invalid_types_and_ranges(field, value):
+    data = dict(process_epoch=uuid4(), generation="1", raw_word="4")
+    data[field] = value
+    with pytest.raises((TypeError, ValueError)):
+        RoutePrivacyBindingV1(**data)
+
+
+def test_permit_capture_exact_types_and_freshness():
+    authority = PrivacyAuthorityStore(uuid4())
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        capture_privacy_permit(authority)
+    with pytest.raises(TypeError):
+        capture_privacy_permit(SimpleNamespace(state_snapshot=authority.state_snapshot))
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    permit = capture_privacy_permit(authority)
+    assert permit is not None
+    permit.require_current()
+    require_privacy_binding(permit, permit.binding)
+    require_privacy_binding(None, None)
+    for left, right in ((None, permit.binding), (permit, None)):
+        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+            require_privacy_binding(left, right)
+    with pytest.raises(TypeError):
+        RoutePrivacyPermit(object(), permit.binding)
+    with pytest.raises(TypeError):
+        RoutePrivacyPermit(authority, object())
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        RoutePrivacyPermit(authority, permit.binding.model_copy(update={"raw_word": "0"}))
+    authority.close_and_capture()
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        permit.require_current()
+    assert authority.database_calls == 0 and authority.filesystem_calls == 0
+
+
+@pytest.mark.parametrize("generation", ((1 << 53) + 1, GENERATION_MAX - 1))
+def test_full_range_native_capture(generation):
+    authority = PrivacyAuthorityStore(uuid4(), initial_generation=generation)
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    permit = capture_privacy_permit(authority)
+    assert permit.binding.generation == str(generation)
+    assert permit.binding.raw_word == str(authority.state_snapshot().raw_word)
+    permit.require_current()
+    authority.close_and_capture()
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        permit.require_current()
+
+
+@pytest.mark.parametrize("field", ("generation", "raw_word"))
+@pytest.mark.parametrize(
+    "value",
+    (
+        1,
+        True,
+        None,
+        1.0,
+        "",
+        "+1",
+        "-1",
+        " 1",
+        "1 ",
+        "01",
+        "00",
+        "1\n",
+        "١",
+        "１",
+        "1e2",
+        "1.0",
+        "9" * 21,
+    ),
+)
+def test_binding_requires_canonical_ascii_decimal_strings(field, value):
+    values = dict(process_epoch=uuid4(), generation="1", raw_word="0")
+    values[field] = value
+    with pytest.raises((TypeError, ValueError)):
+        RoutePrivacyBindingV1(**values)
+
+
+@pytest.mark.parametrize(
+    "generation,raw_word",
+    (
+        ("1", "0"),
+        (str(GENERATION_MAX), str((1 << 64) - 1)),
+    ),
+)
+def test_binding_accepts_full_canonical_decimal_ranges(generation, raw_word):
+    binding = RoutePrivacyBindingV1(process_epoch=uuid4(), generation=generation, raw_word=raw_word)
+    assert binding.generation == generation and binding.raw_word == raw_word
+
+
+def test_binding_rejects_raw_word_string_overflow():
+    with pytest.raises(ValueError):
+        RoutePrivacyBindingV1(process_epoch=uuid4(), generation="1", raw_word=str(1 << 64))

## tests/integration/providers/test_gateway_runtime_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/tests/integration/providers/test_gateway_runtime_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_gateway_runtime_wiring.py
index ee71521..1082546 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/tests/integration/providers/test_gateway_runtime_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_gateway_runtime_wiring.py
@@ -1,28 +1,31 @@
 from __future__ import annotations
 
 import inspect
 import shutil
+from contextlib import asynccontextmanager
 from dataclasses import replace
 from datetime import timedelta
 from pathlib import Path
 from uuid import UUID, uuid4
 
 import pytest
 from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes
 from tuntun_contracts.budget import BudgetReservationRequest, LlmUsageUnits
 from tuntun_contracts.provider import (
     ProviderResponse,
+    RedactionReceipt,
     RouteAuthorization,
     RouteAuthorizationRequest,
     RouteConsumption,
 )
+from tuntun_core.services.privacy.component_reconciliation import ACK_NAMES
 from tuntun_core.services.privacy.route_receipts import (
     PrivacyReceiptBindingV1,
     PrivacyRouteReceiptDraft,
     PrivacyRouteReceiptRepository,
 )
 from tuntun_core.services.providers.gateway import ProviderNotSentError, ProviderUsageObservation
 from tuntun_core.services.providers.output_validator import AssistantTurn
 from tuntun_core.services.providers.review import SqlcipherCurrentProviderReviews
 from tuntun_core.services.providers.route_authorization import (
     QwenRouteActivationBindingV1,
@@ -95,20 +98,39 @@ class _CountingSecretProvider:
 
 class _UnusedTimerPromptPlayer:
     def require_prompt(self, prompt_id: str) -> None:
         if prompt_id != "timer_due":
             raise ValueError("offline prompt asset unknown")
 
     async def play(self, prompt_id: str, turn_id: object) -> object:
         raise AssertionError((prompt_id, turn_id))
 
 
+class _UnusedPrivacyPort:
+    """Synthetic lifecycle ports: these route-only tests never start the worker."""
+
+    async def acknowledge_privacy_component(self, *_args, **_kwargs):
+        raise AssertionError("privacy component work is outside route fixture")
+
+    async def reconcile_open_once(self, *_args, **_kwargs):
+        raise AssertionError("privacy reconciliation is outside route fixture")
+
+    async def reconcile_all_open_once(self, *_args, **_kwargs):
+        raise AssertionError("global reconciliation is outside route fixture")
+
+    async def append_privacy_once(self, *_args, **_kwargs):
+        raise AssertionError("privacy audit is outside route fixture")
+
+    async def append_global_privacy_recovery_once(self, *_args, **_kwargs):
+        raise AssertionError("global privacy audit is outside route fixture")
+
+
 _GUEST_DISCLOSURE_VERSION = "phase1-disclosure-v1"
 
 
 def _commitment() -> Commitment:
     return Commitment(
         algorithm="HMAC-SHA-256",
         key_id="route-hmac-v1",
         value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
     )
 
@@ -346,40 +368,48 @@ async def _qwen_reservation_count(async_uow_factory) -> int:
     return int(count)
 
 
 def _build_test_production_container(
     *,
     async_uow_factory,
     route_clock,
     catalog,
     budget_evidence,
     tmp_path: Path,
+    privacy_enabled: bool = False,
 ):
     from tuntun_core.bootstrap import container as container_module
 
     application_paths = _application_paths(tmp_path, f"production-state-{uuid4()}")
     defaults_path = tmp_path / f"provider-defaults-{uuid4()}.yaml"
     shutil.copyfile(PROJECT_ROOT / "config/providers/default.yaml", defaults_path)
     defaults_path.chmod(0o600)
     with installed_test_production_openai_runtime_identity(
         container_module,
         application_paths,
     ):
         return container_module.ProductionContainer.build(
             reachy=object(),
             sqlcipher_uow_factory=async_uow_factory,
             timer_prompt_player=_UnusedTimerPromptPlayer(),
             task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
             clock=route_clock,
             price_catalog=catalog,
             budget_evidence=budget_evidence,
             provider_defaults_path=defaults_path,
+            privacy_post_response_enabled=privacy_enabled,
+            privacy_component_ports=(
+                {name: _UnusedPrivacyPort() for name in ACK_NAMES} if privacy_enabled else None
+            ),
+            privacy_transport_reconciler=_UnusedPrivacyPort() if privacy_enabled else None,
+            privacy_budget_reconciler=_UnusedPrivacyPort() if privacy_enabled else None,
+            privacy_audit_appender=_UnusedPrivacyPort() if privacy_enabled else None,
         )
 
 
 def _production_privacy_route_receipts(production) -> PrivacyRouteReceiptRepository:
     authorizer = production.core.route_authorizer
     assert type(authorizer) is RouteAuthorizationService
     prerequisites = authorizer._prerequisites
     assert type(prerequisites) is SqlRoutePrerequisites
     receipts = prerequisites._privacy_receipts
     assert type(receipts) is PrivacyRouteReceiptRepository
@@ -653,20 +683,74 @@ async def _provider_call_count(async_uow_factory, route: RouteAuthorization) ->
         count = await uow.run_sync(
             lambda transaction: transaction.exec_driver_sql(
                 "SELECT count(*) FROM provider_calls WHERE attempt_id=?",
                 (str(route.attempt_id),),
             ).scalar_one()
         )
         await uow.rollback()
     return int(count)
 
 
+async def _native_privacy_guest_request(production, async_uow_factory, route_clock):
+    from tests.integration.providers.test_route_authorization_once import _openai_review
+
+    privacy = production.privacy_post_response
+    assert privacy is not None
+    authority = privacy.authority
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    request = await _guest_route_request(production, async_uow_factory, route_clock)
+    review = _openai_review(route_clock.now())
+    async with async_uow_factory() as uow:
+        await uow.run_sync(
+            lambda transaction: (
+                transaction.exec_driver_sql(
+                    "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
+                    "VALUES('provider.review.openai',?,1,?)",
+                    (canonical_bytes(review).decode("utf-8"), utc_storage(route_clock.now())),
+                ).rowcount
+            )
+        )
+        await uow.commit()
+    reservation = await production.core.budget_guard.reserve(
+        BudgetReservationRequest(
+            household_id=request.household_id,
+            turn_id=request.turn_id,
+            request_id=request.request_id,
+            attempt_id=request.attempt_id,
+            provider=request.provider,
+            model=request.model,
+            category="llm",
+            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=8, output_tokens=2),
+            month_key="2026-08",
+        )
+    )
+    assert reservation.outcome in {"allow", "allow_soft_warning"}
+    request = request.model_copy(update={"budget_reservation_id": reservation.reservation_id})
+    redaction = RedactionReceipt(
+        receipt_id=uuid4(),
+        purpose="cloud_reasoning",
+        input_commitment=request.request_commitment,
+        output_commitment=request.request_commitment,
+        removed_categories=(),
+        removed_count=0,
+        policy_version="synthetic-native-privacy-v1",
+        maximum_sensitivity=request.maximum_sensitivity,
+    )
+    await production.core.redaction_receipt_repository.record(redaction)
+    await _production_privacy_route_receipts(production).record_once(
+        replace(
+            _privacy_route_draft(request, route_clock), redaction_receipt_id=redaction.receipt_id
+        )
+    )
+    return request, redaction.receipt_id
+
+
 def _provider_defaults_document(
     *,
     soft_limit: int,
     hard_limit: int,
     expiry_seconds: int,
     qwen_enabled: bool = False,
 ):
     from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
 
     return ProviderDefaultsDocumentV1.model_validate(
@@ -1007,20 +1091,22 @@ def test_production_container_constructs_sqlcipher_provider_review_gate(
 ) -> None:
     assert type(production_container.core.budget_guard._reviews) is SqlcipherCurrentProviderReviews
 
 
 def test_production_container_constructs_exact_sql_route_receipt_gate(
     production_container,
 ) -> None:
     keys = task1_test_identity_keys()
     authorizer = production_container.core.route_authorizer
     assert type(authorizer) is RouteAuthorizationService
+    assert production_container.privacy_post_response is None
+    assert authorizer._privacy_authority is None
     assert production_container.core.provider_gateway._authorizations is authorizer
     prerequisites = authorizer._prerequisites
     assert type(prerequisites) is SqlRoutePrerequisites
     privacy_receipts = prerequisites._privacy_receipts
     assert type(privacy_receipts) is PrivacyRouteReceiptRepository
     assert production_container.core.privacy_route_receipt_repository is privacy_receipts
     assert privacy_receipts._receipt_hmac_root == keys.receipt.root_key
     assert privacy_receipts._receipt_hmac_key_id == keys.receipt.key_id
 
 
@@ -1441,20 +1527,210 @@ async def test_production_provider_gateway_rejects_invalid_privacy_route_receipt
 
         assert failure.value.evidence_code == "consume_failed_before_network"
         assert type(failure.value.cause) is PermissionError
         assert str(failure.value.cause) == "route_invalidated:privacy"
         assert network_calls == []
         assert await _provider_call_count(async_uow_factory, route) == 0
     finally:
         production.core_process_lease.release_after_shutdown()
 
 
+@pytest.mark.asyncio
+async def test_native_privacy_closure_blocks_production_route_issuance(
+    async_uow_factory, route_clock, catalog, budget_evidence, tmp_path
+) -> None:
+    production = _build_test_production_container(
+        async_uow_factory=async_uow_factory,
+        route_clock=route_clock,
+        catalog=catalog,
+        budget_evidence=budget_evidence,
+        tmp_path=tmp_path,
+        privacy_enabled=True,
+    )
+    try:
+        request, _redaction_id = await _native_privacy_guest_request(
+            production, async_uow_factory, route_clock
+        )
+        production.privacy_post_response.authority.close_and_capture()
+        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+            await production.core.route_authorizer.authorize(request)
+        assert (
+            production.core.route_authorizer._privacy_authority
+            is production.privacy_post_response.authority
+        )
+        async with async_uow_factory() as uow:
+            issued = await uow.run_sync(
+                lambda transaction: transaction.exec_driver_sql(
+                    "SELECT count(*) FROM idempotency_receipts "
+                    "WHERE operation='provider.route.authorize' AND idempotency_key=?",
+                    (str(request.attempt_id),),
+                ).scalar_one()
+            )
+            await uow.rollback()
+        assert issued == 0
+    finally:
+        production.core_process_lease.release_after_shutdown()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("streaming", (False, True))
+@pytest.mark.parametrize(
+    ("close_at", "reopen"),
+    [("open", False)]
+    + [
+        (point, reopen)
+        for point in ("before_consume", "accounting", "network_start")
+        for reopen in (False, True)
+    ],
+)
+async def test_native_privacy_production_gateway_fences_dispatch(
+    async_uow_factory,
+    route_clock,
+    catalog,
+    budget_evidence,
+    tmp_path,
+    monkeypatch,
+    streaming,
+    close_at,
+    reopen,
+) -> None:
+    production = _build_test_production_container(
+        async_uow_factory=async_uow_factory,
+        route_clock=route_clock,
+        catalog=catalog,
+        budget_evidence=budget_evidence,
+        tmp_path=tmp_path,
+        privacy_enabled=True,
+    )
+    try:
+        request, redaction_id = await _native_privacy_guest_request(
+            production, async_uow_factory, route_clock
+        )
+        route = await production.core.route_authorizer.authorize(request)
+        consumption = RouteConsumption(
+            request_id=route.request_id,
+            attempt_id=route.attempt_id,
+            purpose=route.purpose,
+            household_id=route.household_id,
+            subject_id=route.subject_id,
+            session_id=route.session_id,
+            turn_id=route.turn_id,
+            provider=route.provider,
+            model=route.model,
+            request_commitment=route.request_commitment,
+            input_bytes=route.max_input_bytes,
+            input_units=route.max_input_units,
+            consumed_at=route_clock.now(),
+        )
+        authority = production.privacy_post_response.authority
+        transition_count = 0
+
+        def close_privacy():
+            nonlocal transition_count
+            transition_count += 1
+            authority.close_and_capture()
+            if reopen:
+                authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+
+        gateway = production.core.provider_gateway
+        if close_at == "before_consume":
+            close_privacy()
+        elif close_at == "accounting":
+            original = production.core.budget_guard.require_accounting_context
+
+            async def accounting_then_close(*args):
+                result = await original(*args)
+                close_privacy()
+                return result
+
+            monkeypatch.setattr(
+                production.core.budget_guard, "require_accounting_context", accounting_then_close
+            )
+        elif close_at == "network_start":
+            original = gateway.calls.mark_network_invocation_starting
+
+            async def mark_then_close(*args):
+                result = await original(*args)
+                close_privacy()
+                return result
+
+            monkeypatch.setattr(gateway.calls, "mark_network_invocation_starting", mark_then_close)
+
+        network_calls = []
+        observations = []
+
+        async def invoke():
+            network_calls.append("send")
+            return "ok"
+
+        @asynccontextmanager
+        async def open_response():
+            network_calls.append("stream")
+            yield "ok"
+
+        async def observe(result):
+            observations.append(result)
+            return ProviderUsageObservation(
+                LlmUsageUnits(category="llm", input_tokens=1, output_tokens=1),
+                "synthetic-native-privacy-response",
+            )
+
+        async def dispatch():
+            if streaming:
+                async with gateway.open_stream(
+                    route, consumption, redaction_id, open_response, observe
+                ) as lease:
+                    assert lease.response == "ok"
+                    return await lease.finalize()
+            result = await gateway.send(route, consumption, redaction_id, invoke, observe)
+            assert result.value == "ok"
+            return result.provider_usage_receipt_id
+
+        if close_at == "open":
+            assert await dispatch() is not None
+            assert network_calls == ["stream" if streaming else "send"]
+            assert observations == ["ok"]
+            assert transition_count == 0
+        else:
+            exception = ProviderNotSentError if close_at == "before_consume" else PermissionError
+            with pytest.raises(exception) as failure:
+                await dispatch()
+            cause = (
+                failure.value.cause
+                if isinstance(failure.value, ProviderNotSentError)
+                else failure.value
+            )
+            assert str(cause) == "route_invalidated:privacy"
+            assert network_calls == []
+            assert observations == []
+            assert transition_count == 1
+        async with async_uow_factory() as uow:
+            rows = await uow.run_sync(
+                lambda transaction: tuple(
+                    tuple(row)
+                    for row in transaction.exec_driver_sql(
+                        "SELECT outcome,transport_phase FROM provider_calls WHERE attempt_id=?",
+                        (str(route.attempt_id),),
+                    ).fetchall()
+                )
+            )
+            await uow.rollback()
+        expected = (
+            ()
+            if close_at == "before_consume"
+            else (("succeeded" if close_at == "open" else "ambiguous", "finished"),)
+        )
+        assert rows == expected
+    finally:
+        production.core_process_lease.release_after_shutdown()
+
+
 @pytest.mark.asyncio
 async def test_core_container_uses_provider_defaults_for_budget_limits_and_expiry(
     async_uow_factory,
     route_clock,
     catalog,
     provider_reviews,
     budget_evidence,
     provider_route_request,
 ) -> None:
     from tuntun_core.bootstrap.container import CoreContainer

## docs/superpowers/specs/2026-09-21-provider-native-privacy-admission-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/docs/superpowers/specs/2026-09-21-provider-native-privacy-admission-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-provider-native-privacy-admission-design.md
index e69de29..6be5048 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/docs/superpowers/specs/2026-09-21-provider-native-privacy-admission-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-provider-native-privacy-admission-design.md
@@ -0,0 +1,99 @@
+# Provider native privacy admission
+
+2026-09-21. Internal Phase 1 integration under the owner's preapproved small-change
+authority. Full Phase 1 and the privacy-status projection remain unfinished.
+
+## Evidence and intended outcome
+
+The Phase 1 anchor section 13 requires synchronous native closure before the first
+await, preventing new cloud authorizations independently of durable reconciliation.
+`ProductionContainer.build` creates that authority when the privacy runtime is
+enabled, but does not pass it to the generic route authorizer. The authorizer
+checks SQL privacy receipts only. `ProviderGateway` also awaits claim/accounting
+and network-start bookkeeping without rechecking native authority. Source trace:
+`.superpowers/sdd/privacy-provider-dispatch-trace.md`.
+
+This increment binds the generic cloud STT/reasoning/TTS route lifecycle to the
+same exact native store already owned by the production privacy runtime. It does
+not switch on a currently disabled runtime, commission any device, or claim that
+all media admission, active transport cancellation or physical stop is integrated.
+
+## Alternatives
+
+1. Add a SQL privacy flag: rejected because persistence is asynchronous and cannot
+   provide the required immediate closure or process epoch fencing.
+2. Check only `require_open()` at route entry: rejected because awaits can cross
+   closure and close/reopen can revive old work.
+3. Bind epoch/generation/raw word at issuance, retain the binding durably, check it
+   at consumption, and carry its process-local permit to gateway invocation:
+   selected. This reuses existing authority and preserves the current SQL gates.
+
+## Contract
+
+- The public route DTO and HTTP API do not change. The private persisted route
+  envelope gains optional `privacy_binding: RoutePrivacyBindingV1 | None`.
+- `RoutePrivacyBindingV1` contains exact `process_epoch: UUID` and canonical ASCII
+  decimal strings `generation` and `raw_word`. The generation is in
+  `1..GENERATION_MAX` and the raw word in `0..2**64-1`; reject signs, whitespace,
+  leading zeroes (except raw word "0"), exponents, non-ASCII digits and overflow.
+  Native values are integers, but RFC 8785 safe JSON integers cannot represent
+  the full native range. Decimal strings preserve that range without weakening
+  the shared contract normalizer. The binding is immutable/strict; only an open
+  exact native snapshot may mint a usable permit. Compare exact canonical strings
+  with `str(snapshot.generation)` and `str(snapshot.raw_word)`.
+- `RoutePrivacyPermit` is an immutable in-process pair of the exact
+  `PrivacyAuthorityStore` and that binding. `require_current()` performs a fresh
+  synchronous load and rejects closed state or any epoch/generation/raw-word
+  mismatch with `PermissionError("route_invalidated:privacy")`. It performs no
+  database/filesystem/network operation and never reopens authority.
+- `RouteAuthorizationService(..., privacy_authority=None)` preserves the existing
+  explicitly unbound composition. A non-None argument must be an exact native
+  store. Production passes the actual store when privacy is enabled. No new store,
+  inferred feature absence, success cache, or fallback authority is introduced.
+- A bound authorizer rejects legacy/unbound persisted routes. An unbound authorizer
+  rejects bound routes. A different process epoch or generation cannot consume a
+  prior route even if the store is currently open.
+- Authorization captures its permit before the first await, checks it in the
+  final SQL writer before issuance, and after commit AND async context exit before
+  returning the route. A closure during commit may leave a durable stale route,
+  but no usable authorization is returned and consumption remains fenced.
+- Consumption captures current authority before its first await, compares the
+  stored binding, rechecks in the final SQL writer, and after commit AND context
+  exit. It returns `RoutePrivacyPermit | None`; bound consumers receive the exact
+  retained permit, not a fresh lease that could revive stale work.
+- Gateway carries this return value through claim/accounting awaits and checks
+  it immediately before and after `mark_network_invocation_starting`, before
+  invoking the supplied send callback or entering the supplied stream context.
+  Non-None values must be exact permits. No extra await lies between the final
+  check and callback invocation. Preclaimed controlled-search behavior is preserved.
+- If dispatch fencing fails after the provider call was claimed, existing durable
+  conservative terminalization still runs. Do not invent never-sent proof, refund
+  evidence or successful cleanup receipts from the privacy check.
+
+This establishes the generic gateway invocation boundary, not atomicity with an
+arbitrary callback's later socket write. Active transport registration/closure and
+transport-internal awaits remain required subsequent privacy integration. No
+claim of seven-domain coverage, complete Privacy Shield or home readiness follows.
+
+## Verification and preservation
+
+Use real native stores and private SQLCipher route fixtures; external providers,
+keys and devices remain synthetic. Test open, closed, closure during awaited work,
+close/reopen, cross-epoch, missing binding, final UoW exit, and both gateway send
+and stream paths. Assert zero transport callbacks when fencing rejects, durable
+one-use semantics, unchanged SQL receipt/consent/budget checks, and unchanged
+explicitly unbound behavior. Prove actual production-store identity with a
+container composition test. Observe RED before production edits, independently
+review source and run covering integration/static gates before acceptance.
+
+No Git writes, installation, downloads, new dependencies, live network/listeners,
+browser, SSH, VPN, Reachy/provider operations, recording, installed DB, Keychain,
+credentials or commissioning. Preserve all 359 pre-existing dirty paths except
+scoped overlaps. Use `apply_patch`; use the unique privacy-provider-admission
+baseline for review. All work remains uncommitted.
+
+## Acceptance
+
+- [ ] Native route binding and gateway fencing independently reviewed.
+- [ ] Exact production store wired and authenticated production fixture verified.
+- [ ] Covering tests/statics and preservation audit accepted.

## docs/superpowers/plans/2026-09-21-provider-native-privacy-admission.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/docs/superpowers/plans/2026-09-21-provider-native-privacy-admission.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-provider-native-privacy-admission.md
index e69de29..bf1a007 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/docs/superpowers/plans/2026-09-21-provider-native-privacy-admission.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-provider-native-privacy-admission.md
@@ -0,0 +1,121 @@
+# Provider Native Privacy Admission Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax. User prohibits commits and preapproves small internal design changes.
+
+**Goal:** Fence generic cloud route issuance, consumption and gateway invocation
+with the actual production native privacy epoch/generation.
+
+**Architecture:** An immutable internal binding travels in the persisted route
+envelope and an exact in-process permit travels from consumption to dispatch.
+The production factory injects its existing native authority; SQL checks remain.
+
+**Tech Stack:** Existing Python, strict Pydantic contracts, native atomic privacy
+store, private SQLCipher, pytest, Ruff and mypy. No new dependency.
+
+## Global Constraints
+
+- Follow `../specs/2026-09-21-provider-native-privacy-admission-design.md` exactly.
+- No public route/HTTP DTO change; no activation of disabled privacy runtimes.
+- Bind the same exact native store; reject closed/stale/missing/cross-epoch bindings.
+- Preserve SQL consent/privacy/provider/budget gates, one-use semantics, durable
+  cleanup, conservative accounting and preclaimed controlled-search behavior.
+- Check after final asynchronous UoW exit, not merely before commit.
+- Gateway invocation fencing is not a physical stop or first-socket-write proof.
+- No Git writes, installs, new dependencies or live-system operations. Apply-patch
+  edits only; preserve unrelated dirty work using captured 359-path baseline.
+
+### Task 1: Native binding through route lifecycle and gateway
+
+**Owner:** fresh implementer. Root owns Task 2; do not edit its files.
+
+**Files:**
+- Create `apps/core/src/tuntun_core/services/providers/privacy_admission.py`.
+- Modify `apps/core/src/tuntun_core/services/providers/route_authorization.py`.
+- Modify `apps/core/src/tuntun_core/services/providers/gateway.py`.
+- Create `tests/integration/providers/test_native_privacy_routes.py` using existing
+  `tests.fixtures.provider_routes` and real SQL route helpers where useful.
+- Create `tests/unit/providers/test_native_privacy_gateway.py`.
+
+**Interfaces:**
+`RoutePrivacyBindingV1(process_epoch, generation, raw_word)` and immutable
+`RoutePrivacyPermit(authority, binding)` in the new module; expose
+`capture_privacy_permit(authority: PrivacyAuthorityStore | None) -> RoutePrivacyPermit | None`
+and `require_privacy_binding(permit, binding) -> None`. The latter requires both
+absent or exact equality plus `permit.require_current()`; mismatches use the
+stable privacy PermissionError. Optional constructor keyword on route service is
+`privacy_authority: PrivacyAuthorityStore | None = None`; consume returns the permit.
+Generation and raw word use canonical bounded ASCII decimal strings in the private
+binding, preserving full native integers outside RFC8785's safe numeric domain.
+
+- [ ] Write a failing native-closed route case before production edits. Start with
+  the existing successful SQL route fixture and assert the authority exception:
+
+```python
+with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+    await service.authorize(request)
+```
+
+  Exercise the same real service with an opened store for its positive control.
+  Add deterministic hooks in test prerequisites/UoW wrappers for closure or
+  close/reopen during subject/consent/commit/context-exit awaits. Check persisted
+  envelope binding and deny cross-epoch/unbound consumption.
+- [ ] Run `.venv/bin/pytest tests/integration/providers/test_native_privacy_routes.py -q --tb=short`;
+  distinguish initial missing-interface errors from behavioral RED proof.
+- [ ] Implement strict native binding/permit. Its freshness rule is:
+
+```python
+snapshot = self.authority.state_snapshot()
+if (snapshot.closed or snapshot.process_epoch != self.binding.process_epoch
+        or str(snapshot.generation) != self.binding.generation
+        or str(snapshot.raw_word) != self.binding.raw_word):
+    raise PermissionError("route_invalidated:privacy")
+```
+
+  Validate exact types at construction; mint only from an open store. Capture at
+  service entry; put `permit.binding` or None in the envelope. Recheck before SQL
+  insert and after commit/context exit; return outside the async-with statement.
+  Consumption additionally compares the stored binding and returns that permit.
+- [ ] Add behavioral RED tests for gateway send/stream with a real native permit:
+  mutate it during accounting or network-start await, parameterizing close-only
+  and close/reopen; assert the network/context is never entered and terminal
+  cleanup remains recorded. Include open-positive and None-compatible paths.
+- [ ] Carry permit in `_claim`'s result and into send/open_stream. Require exact
+  type for non-None results. Before and after the network-start await invoke
+  `permit.require_current()` if present; use existing error terminalization.
+  Leave `send_preclaimed` controlled-search call independent/unmodified in policy.
+- [ ] Run both new suites plus route-once/gateway-ordering/attempt-runner suites;
+  Ruff check/format all five paths, strict mypy all three production paths.
+- [ ] Write `.superpowers/sdd/privacy-provider-admission-task-1-report.md` with
+  RED/GREEN commands/results, exact files and limitations. Freeze edits for review.
+
+### Task 2: Actual production composition and regression
+
+**Owner:** root. Test preparation can run alongside Task 1; production edits only
+after its interface is implemented and reviewed.
+
+**Files:** `apps/core/src/tuntun_core/bootstrap/container.py` and
+`tests/integration/providers/test_gateway_runtime_wiring.py`.
+
+- [ ] Add optional exact `privacy_authority` parameter to the private route builder;
+  pass through to `RouteAuthorizationService`. At its ProductionContainer call:
+
+```python
+privacy_authority=privacy_authority,
+```
+
+  Reuse the store created before identity/action-memory composition. Do not change
+  default enablement, worker ports, feature registration or installed entrypoints.
+- [ ] First add production-container RED coverage using enabled synthetic privacy
+  component/reconciliation ports. Assert the route authorizer holds the same
+  store as `production.privacy_post_response.authority`, and prove valid SQL
+  receipt state cannot permit authorization while that store is closed. Reopen
+  only through the native verified-owner test method and exercise successful
+  issuance, closure-before-consume rejection, and zero network callback.
+- [ ] Run the production-gateway wiring suite and existing production-container,
+  privacy post-response, installed guest PTT and route/gateway suites. Capture
+  exact results; no physical provider/device calls are permitted.
+- [ ] Independent task review, integrated source review, fresh combined covering
+  run and changed-source statics. Reuse artifact helper with
+  `TUNTUN_ARTIFACT_PREFIX=privacy-provider-admission`, unique review labels.
+- [ ] Verify preservation, unchanged HEAD and empty index. Update progress/recovery
+  with actual results; leave full Phase 1 and privacy GET acceptance open.
