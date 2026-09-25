# privacy-provider-admission incremental review task-1-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/providers/privacy_admission.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/apps/core/src/tuntun_core/services/providers/privacy_admission.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/privacy_admission.py
index e69de29..fc6f6ec 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/apps/core/src/tuntun_core/services/providers/privacy_admission.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/privacy_admission.py
@@ -0,0 +1,81 @@
+from __future__ import annotations
+
+from dataclasses import dataclass
+from typing import Annotated, Self
+from uuid import UUID
+
+from pydantic import Field, model_validator
+from tuntun_contracts.base import ContractModel
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+
+class RoutePrivacyBindingV1(ContractModel):
+    process_epoch: UUID
+    generation: Annotated[int, Field(ge=1)]
+    raw_word: Annotated[int, Field(ge=0, le=(1 << 64) - 1)]
+
+    @model_validator(mode="after")
+    def exact_types(self) -> Self:
+        if (
+            type(self.process_epoch) is not UUID
+            or type(self.generation) is not int
+            or type(self.raw_word) is not int
+        ):
+            raise TypeError("privacy binding requires exact field types")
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
+            or snapshot.generation != self.binding.generation
+            or snapshot.raw_word != self.binding.raw_word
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
+            generation=snapshot.generation,
+            raw_word=snapshot.raw_word,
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

## tests/integration/providers/test_native_privacy_routes.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/tests/integration/providers/test_native_privacy_routes.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_native_privacy_routes.py
index e69de29..1bde559 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/tests/integration/providers/test_native_privacy_routes.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_native_privacy_routes.py
@@ -0,0 +1,234 @@
+import json
+from uuid import uuid4
+
+import pytest
+from tuntun_contracts.base import canonical_mapping_bytes
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
+from tuntun_core.services.providers.route_authorization import RouteAuthorizationService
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
+def _open_authority():
+    authority = PrivacyAuthorityStore(uuid4())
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
+    assert envelope.privacy_binding.generation == snapshot.generation
+    assert envelope.privacy_binding.raw_word == snapshot.raw_word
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

## tests/unit/providers/test_native_privacy_gateway.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/tests/unit/providers/test_native_privacy_gateway.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/providers/test_native_privacy_gateway.py
index e69de29..fae377f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-provider-admission-review-before/tests/unit/providers/test_native_privacy_gateway.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/providers/test_native_privacy_gateway.py
@@ -0,0 +1,162 @@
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
+        ("generation", "1"),
+        ("raw_word", True),
+        ("raw_word", -1),
+        ("raw_word", 1 << 64),
+        ("process_epoch", "not-a-uuid"),
+    ),
+)
+def test_binding_rejects_invalid_types_and_ranges(field, value):
+    data = dict(process_epoch=uuid4(), generation=1, raw_word=4)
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
+        RoutePrivacyPermit(authority, permit.binding.model_copy(update={"raw_word": 0}))
+    authority.close_and_capture()
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        permit.require_current()
+    assert authority.database_calls == 0 and authority.filesystem_calls == 0
