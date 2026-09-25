# privacy-provider-admission incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
