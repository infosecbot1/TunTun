# privacy-session-fence incremental review task-2-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index af52e3e..d8240e2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -2486,20 +2486,21 @@ class ProductionContainer:
                 clock=clock,
                 component_ports=privacy_component_ports,
                 transport_reconciler=privacy_transport_reconciler,
                 budget_reconciler=privacy_budget_reconciler,
                 audit_appender=privacy_audit_appender,
             )
             turn_coordinator = TurnCoordinator(
                 core.budget_guard,
                 reachy_runtime,
                 clock,
+                privacy_authority=privacy_authority,
             )
             if owns_reachy_transport:
                 if (
                     reachy_endpoint is None
                     or reachy_tls_context is None
                     or reachy_device_registry is None
                     or reachy_pairing_keys is None
                     or reachy_duplex_state is None
                     or reachy_handler is None
                     or reachy_time_issuer is None

## tests/integration/identity/test_production_container_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/identity/test_production_container_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
index 9c5203e..6c88bc4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/identity/test_production_container_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
@@ -96,20 +96,21 @@ from tuntun_core.services.resilience import (
     FaultPolicy,
     PriorityLane,
     ProductionResilienceRuntime,
     RestartRecovery,
 )
 from tuntun_core.services.search.route_authorization import (
     SearchActiveTaskRegistry,
     SearchRouteRevocationOutbox,
     SearchRouteRevocationWorker,
 )
+from tuntun_core.services.sessions.manager import SessionRejected
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.timers.service import TimerService
 from tuntun_core.workflows.conversation import ProviderEgressAuthorizer
 from tuntun_testing.openai_runtime_identity import (
     installed_test_production_openai_runtime_identity,
 )
 
 from tests.identity_support import StaticTask1IdentityKeyProvider, task1_test_identity_keys
 from tests.integration.storage.test_migrations import (
     PROVIDER_CALL_SQL,
@@ -154,20 +155,31 @@ class _ReachyStartupSafety:
     async def stop_all(self, turn_id):
         self.stopped.append(turn_id)
         return SafetyReceipt(
             turn_id=None,
             playback_stopped=True,
             motion_stopped=True,
             buffers_cleared=True,
         )
 
 
+class _ReachyTurnSafety(_ReachyStartupSafety):
+    async def stop_all(self, turn_id):
+        self.stopped.append(turn_id)
+        return SafetyReceipt(
+            turn_id=turn_id,
+            playback_stopped=True,
+            motion_stopped=True,
+            buffers_cleared=True,
+        )
+
+
 class _RuntimeProviderIdentities:
     def require_current(self, provider: str) -> RuntimeProviderIdentity:
         if provider != "openai":
             raise RuntimeError("provider_review_not_current")
         return RuntimeProviderIdentity(
             project_id_commitment_sha256="a" * 64,
             credential_kind="project_service_account",
             admin_key_present=False,
         )
 
@@ -456,25 +468,27 @@ def _build_production_container(
             privacy_budget_reconciler=privacy_budget_reconciler,
             privacy_audit_appender=privacy_audit_appender,
         )
 
 
 def _build_privacy_enabled_production_container(
     *,
     tmp_path: Path,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock,
+    reachy: _ReachyStartupSafety | None = None,
 ) -> ProductionContainer:
     return _build_production_container(
         tmp_path=tmp_path,
         async_uow_factory=async_uow_factory,
         clock=clock,
+        reachy=reachy,
         privacy_post_response_enabled=True,
         privacy_component_ports=_privacy_component_ports(),
         privacy_transport_reconciler=_PrivacyEffectReconciler("transport"),
         privacy_budget_reconciler=_PrivacyEffectReconciler("budget"),
         privacy_audit_appender=_PrivacyAuditAppender(),
     )
 
 
 def _closed_authority_action_result(now: datetime) -> ActionResult:
     proposal_id = uuid4()
@@ -634,20 +648,101 @@ async def test_production_container_wires_privacy_authority_into_enrollment_serv
         with pytest.raises(PermissionError, match="privacy_authority_closed"):
             await enrollments.request(
                 cast(RequestEnrollment, object()),
                 cast(AuthContext, object()),
             )
     finally:
         production.core_process_lease.release_after_shutdown()
         await async_uow_factory.aclose()
 
 
+@pytest.mark.asyncio
+async def test_production_native_privacy_denies_actual_session_admission(
+    migrated_sqlcipher_engine,
+    clock,
+    tmp_path: Path,
+) -> None:
+    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
+    production = _build_privacy_enabled_production_container(
+        tmp_path=tmp_path,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        reachy=_ReachyTurnSafety(),
+    )
+    turn_id = uuid4()
+    try:
+        assert production.privacy_post_response is not None
+        assert production.session_manager is not None
+        assert production.turn_coordinator is not None
+        authority = production.privacy_post_response.authority
+        authority.close_and_capture()
+
+        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked") as denied:
+            await production.session_manager.open(uuid4(), turn_id)
+
+        assert denied.value.retry_after_ms is None
+        assert production.turn_coordinator.privacy_authority is authority
+        assert production.session_manager.active is None
+        assert production.turn_coordinator.active_turn_id() is None
+    finally:
+        if production.turn_coordinator is not None and production.turn_coordinator.is_current(
+            turn_id
+        ):
+            await production.turn_coordinator.cancel(turn_id, "privacy")
+        production.core_process_lease.release_after_shutdown()
+        await async_uow_factory.aclose()
+
+
+@pytest.mark.asyncio
+async def test_production_session_admits_fresh_requests_after_native_reopen(
+    migrated_sqlcipher_engine,
+    clock,
+    tmp_path: Path,
+) -> None:
+    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
+    reachy = _ReachyTurnSafety()
+    production = _build_privacy_enabled_production_container(
+        tmp_path=tmp_path,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        reachy=reachy,
+    )
+    household_id = uuid4()
+    try:
+        assert production.privacy_post_response is not None
+        assert production.turn_coordinator is not None
+        assert production.session_manager is not None
+        authority = production.privacy_post_response.authority
+        assert production.turn_coordinator.privacy_authority is authority
+        for _ in range(2):
+            authority.close_and_capture()
+            with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+                await production.session_manager.open(household_id, uuid4())
+            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+            turn_id = uuid4()
+            admission = await production.session_manager.open(household_id, turn_id)
+            assert admission.household_id == household_id
+            assert admission.turn_id == turn_id
+            assert production.turn_coordinator.active_turn_id() == turn_id
+            assert await production.session_manager.finish(turn_id) is True
+            assert production.session_manager.active is None
+            assert production.turn_coordinator.active_turn_id() is None
+            assert turn_id in reachy.stopped
+    finally:
+        if production.turn_coordinator is not None:
+            active = production.turn_coordinator.active_turn_id()
+            if active is not None:
+                await production.turn_coordinator.cancel(active, "privacy")
+        production.core_process_lease.release_after_shutdown()
+        await async_uow_factory.aclose()
+
+
 @pytest.mark.asyncio
 async def test_production_container_builds_against_head_migrated_sqlcipher_database(
     clock,
     tmp_path: Path,
 ) -> None:
     db_root = tmp_path / "private"
     db_root.mkdir(mode=0o700)
     db_root.chmod(0o700)
     db_path = db_root / "head.db"
     key = bytes(range(32))

## tests/integration/test_live_voice_sql_sessions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/test_live_voice_sql_sessions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_live_voice_sql_sessions.py
index 6361fac..449069a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/test_live_voice_sql_sessions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_live_voice_sql_sessions.py
@@ -5,21 +5,23 @@ from datetime import UTC, datetime, timedelta
 from typing import Any, Protocol, cast
 from uuid import UUID, uuid4
 
 import pytest
 from sqlalchemy import Engine
 from tuntun_contracts.budget import BudgetReconciliationRequest
 from tuntun_contracts.ports import BudgetPort, ReachyPort
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.bootstrap.live_voice import SqlGuestVoiceSessions
-from tuntun_core.services.sessions.manager import SessionManager
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
+from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
 from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]
 
 HOUSEHOLD_ID = UUID(int=501)
 DEVICE_ID = UUID(int=502)
 OTHER_DEVICE_ID = UUID(int=503)
 CONTEXT_SESSION_ID = UUID(int=504)
 TURN_ID = UUID(int=505)
 NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)
@@ -109,20 +111,115 @@ def _sessions(
 def _session_row(engine: Engine) -> tuple[object, ...] | None:
     with engine.connect() as connection:
         row = connection.exec_driver_sql(
             "SELECT household_id,device_id,state,speaker_subject_id,"
             "opened_at,last_activity_at,closed_at FROM sessions WHERE id=?",
             (str(CONTEXT_SESSION_ID),),
         ).fetchone()
     return None if row is None else tuple(row)
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("preopened_context", (False, True))
+@pytest.mark.parametrize("invalidation_timing", ("before", "after_start"))
+async def test_guest_native_privacy_denial_leaves_no_durable_active_session(
+    migrated_sqlcipher_engine: _EngineFixture,
+    preopened_context: bool,
+    invalidation_timing: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
+    clock = FakeClock(NOW)
+    authority = PrivacyAuthorityStore(uuid4())
+    if authority.is_closed:
+        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    assert not authority.is_closed
+    coordinator = TurnCoordinator(
+        budget=cast(BudgetPort, _Budget()),
+        reachy=cast(ReachyPort, _Reachy()),
+        clock=clock,
+        privacy_authority=authority,
+    )
+    manager = SessionManager(coordinator)
+    completed_starts: list[UUID] = []
+    if invalidation_timing == "after_start":
+        original_start = coordinator.start
+
+        async def close_after_start(
+            turn_id: UUID, *, privacy_permit: RoutePrivacyPermit | None = None
+        ) -> None:
+            await original_start(turn_id, privacy_permit=privacy_permit)
+            completed_starts.append(turn_id)
+            if turn_id == TURN_ID:
+                authority.close_and_capture()
+
+        monkeypatch.setattr(coordinator, "start", close_after_start)
+    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
+    sessions = SqlGuestVoiceSessions(
+        manager=manager,
+        uow_factory=factory,
+        clock=clock,
+        household_id=HOUSEHOLD_ID,
+        device_id=DEVICE_ID,
+        context_session_id=CONTEXT_SESSION_ID,
+    )
+    try:
+        if preopened_context:
+            await sessions.open_context(HOUSEHOLD_ID, context_session_id=CONTEXT_SESSION_ID)
+            before = _session_row(migrated_sqlcipher_engine.engine)
+            assert before is not None and before[2] == "active"
+        if invalidation_timing == "before":
+            authority.close_and_capture()
+
+        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+            await sessions.open(HOUSEHOLD_ID, TURN_ID, context_session_id=CONTEXT_SESSION_ID)
+
+        cleanup = tuple(manager._operations.values())
+        if cleanup:
+            await asyncio.wait_for(asyncio.gather(*cleanup), timeout=2.0)
+        assert completed_starts == ([TURN_ID] if invalidation_timing == "after_start" else [])
+        assert manager.active is None
+        assert coordinator.active_turn_id() is None
+        assert TURN_ID not in manager._turn_context_sessions
+        assert TURN_ID not in manager._one_turn_context_turns
+        assert CONTEXT_SESSION_ID not in manager._known_context_sessions
+        assert CONTEXT_SESSION_ID not in manager._context_session_households
+        row = _session_row(migrated_sqlcipher_engine.engine)
+        if preopened_context:
+            assert row is not None
+            assert row[2] == "cancelled"
+            assert row[6] == utc_storage(NOW)
+        else:
+            assert row is None
+            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+            fresh_turn = uuid4()
+            admission = await sessions.open(
+                HOUSEHOLD_ID, fresh_turn, context_session_id=CONTEXT_SESSION_ID
+            )
+            assert admission.turn_id == fresh_turn
+            fresh_row = _session_row(migrated_sqlcipher_engine.engine)
+            assert fresh_row is not None
+            assert fresh_row[2] == "active"
+            assert await sessions.finish(fresh_turn) is True
+            assert await sessions.close_context() is True
+            closed_row = _session_row(migrated_sqlcipher_engine.engine)
+            assert closed_row is not None
+            assert closed_row[2] == "closed"
+    finally:
+        active = coordinator.active_turn_id()
+        if active is not None:
+            await sessions.cancel(active, "privacy")
+            if coordinator.is_current(active):
+                await coordinator.cancel(active, "privacy")
+        await factory.aclose()
+
+
 @pytest.mark.asyncio
 async def test_guest_voice_open_creates_exact_durable_active_session(
     migrated_sqlcipher_engine: _EngineFixture,
 ) -> None:
     _seed_household_and_devices(migrated_sqlcipher_engine.engine)
     clock = FakeClock(NOW)
     sessions = _sessions(migrated_sqlcipher_engine, clock)
 
     admission = await sessions.open(
         HOUSEHOLD_ID,
