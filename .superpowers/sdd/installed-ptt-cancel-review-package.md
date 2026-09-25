# Cancel-only successful cleanup acknowledgment review package

Exact incremental source diff to baseline beforecopy preserving prior dirty edits; new regression complete. No commits.

diff --git a/.superpowers/sdd/installed-ptt-live-voice-before.py b/apps/core/src/tuntun_core/bootstrap/live_voice.py
index 86942fa..a8d91fc 100644
--- a/.superpowers/sdd/installed-ptt-live-voice-before.py
+++ b/apps/core/src/tuntun_core/bootstrap/live_voice.py
@@ -5,116 +5,118 @@ from __future__ import annotations
 import asyncio
 from collections.abc import Awaitable
 from dataclasses import dataclass
 from datetime import datetime
 from typing import Any, cast
 from uuid import UUID
 
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
 
 _OPEN_FAILURE_REASON = "workflow_cancelled"
 _TURN_FAILURE_REASON = "workflow_cancelled"
 _MAX_CONTEXT_TURNS = 50
 
 
 @dataclass(frozen=True, slots=True)
 class GuestVoiceContextAdmission:
     """An owned durable guest context, without physical turn authority."""
 
     household_id: UUID
     device_id: UUID
     context_session_id: UUID
 
     def __post_init__(self) -> None:
         for value in (self.household_id, self.device_id, self.context_session_id):
             _require_uuid(value, "live_voice_context_admission_invalid")
 
 
 class SqlGuestVoiceSessions:
     """Bind in-memory turn ownership to one durable, guest-only SQL session."""
 
     __slots__ = (
         "_active_turn_id",
+        "_cancel_cleanup_pending",
         "_clock",
         "_context_session_id",
         "_device_id",
         "_durable_active",
         "_household_id",
         "_lock",
         "_manager",
         "_manager_context_opened",
         "_opened_once",
         "_pending_insert_timestamp",
         "_terminal",
         "_turn_ids",
         "_uow_factory",
     )
 
     def __init__(
         self,
         *,
         manager: SessionManager,
         uow_factory: AsyncUnitOfWorkFactory,
         clock: Any,
         household_id: UUID,
         device_id: UUID,
         context_session_id: UUID,
     ) -> None:
         if type(manager) is not SessionManager:
             raise TypeError("live_voice_session_manager_required")
         if type(uow_factory) is not AsyncUnitOfWorkFactory:
             raise TypeError("live_voice_uow_factory_required")
         if not callable(getattr(clock, "now", None)):
             raise TypeError("live_voice_clock_required")
         for value, message in (
             (household_id, "live_voice_household_invalid"),
             (device_id, "live_voice_device_invalid"),
             (context_session_id, "live_voice_context_invalid"),
         ):
             if type(value) is not UUID or value.int == 0:
                 raise ValueError(message)
         self._manager = manager
         self._uow_factory = uow_factory
         self._clock = clock
         self._household_id = household_id
         self._device_id = device_id
         self._context_session_id = context_session_id
         self._lock = asyncio.Lock()
         self._active_turn_id: UUID | None = None
+        self._cancel_cleanup_pending = False
         self._opened_once = False
         self._manager_context_opened = False
         self._pending_insert_timestamp: str | None = None
         self._durable_active = False
         self._terminal = False
         self._turn_ids: set[UUID] = set()
 
     async def open_context(
         self, household_id: UUID, *, context_session_id: UUID
     ) -> GuestVoiceContextAdmission:
         self._require_scope(household_id, context_session_id)
         async with self._lock:
             if self._terminal:
                 raise PermissionError("live_voice_context_closed")
             if self._opened_once:
                 raise PermissionError("live_voice_context_already_open")
             if self._manager.active is not None:
                 raise RuntimeError("live_voice_turn_active")
             try:
                 await self._open_or_touch_durable(allow_existing=False)
             except BaseException as error:
                 await self._cleanup_failed_context_open(error)
                 raise
             self._opened_once = True
             self._pending_insert_timestamp = None
             self._durable_active = True
             return GuestVoiceContextAdmission(
                 self._household_id, self._device_id, self._context_session_id
             )
 
     async def open(
         self,
         household_id: UUID,
         turn_id: UUID,
         *,
@@ -171,82 +173,90 @@ class SqlGuestVoiceSessions:
                 return False
             if not self._owns_active_turn(turn_id):
                 return False
             try:
                 result = await _observe_to_completion(self._manager.finish(turn_id))
             except BaseException as error:
                 await self._fail_closed_after_turn(turn_id, error)
                 raise
             if type(result) is not bool:
                 await self._fail_closed_after_turn(
                     turn_id, RuntimeError("live_voice_session_finish_invalid")
                 )
                 raise RuntimeError("live_voice_session_finish_invalid")
             if not result:
                 await self._terminalize_after_manager(None, state="cancelled")
                 return False
             try:
                 await self._touch_durable()
             except asyncio.CancelledError as error:
                 await self._fail_closed_after_turn(turn_id, error)
                 raise
             except Exception as error:
                 await self._fail_closed_after_turn(turn_id, error)
                 raise PermissionError("live_voice_session_persistence_required") from None
             self._active_turn_id = None
             return True
 
     async def cancel(self, turn_id: UUID, reason: str) -> None:
         _require_uuid(turn_id, "live_voice_turn_invalid")
         del reason
         async with self._lock:
             if self._terminal:
                 return
             if not self._owns_active_turn(turn_id):
                 return
+            owns_durable = self._opened_once and self._durable_active
             primary: BaseException | None = None
             try:
                 await _observe_to_completion(self._manager.cancel(turn_id, _TURN_FAILURE_REASON))
             except BaseException as error:
                 primary = error
             await self._terminalize_after_manager(primary, state="cancelled")
             if primary is not None:
                 raise primary
+            # A terminal flag also covers failed cleanup. Acknowledge only an
+            # owned cancellation whose durable and manager cleanup succeeded.
+            self._cancel_cleanup_pending = owns_durable and not self._has_active_context_turn()
 
     async def close_context(self) -> bool:
         async with self._lock:
-            if self._terminal or not self._opened_once:
+            if self._terminal:
+                acknowledged = self._cancel_cleanup_pending
+                self._cancel_cleanup_pending = False
+                return acknowledged
+            if not self._opened_once:
                 return False
             if self._has_active_context_turn():
                 raise RuntimeError("live_voice_turn_active")
             await _observe_to_completion(self._terminalize_after_manager(None, state="closed"))
             return True
 
     async def abort_context(self) -> None:
         async with self._lock:
             if self._terminal:
                 return
             if self._has_active_context_turn():
                 raise RuntimeError("live_voice_turn_active")
             await _observe_to_completion(self._terminalize_after_manager(None, state="cancelled"))
 
     async def _cleanup_failed_context_open(self, primary: BaseException) -> None:
         # Insertion can commit before open publishes _opened_once. Ownership of
         # that possible row lives in _durable_active, not the returned admission.
         try:
             await _observe_to_completion(self._terminalize_after_manager(None, state="cancelled"))
         except BaseException:
             primary.add_note("additional live voice context cleanup failure")
 
     def _require_scope(self, household_id: UUID, context_session_id: UUID) -> None:
         _require_uuid(household_id, "live_voice_household_invalid")
         _require_uuid(context_session_id, "live_voice_context_invalid")
         if household_id != self._household_id or context_session_id != self._context_session_id:
             raise PermissionError("live_voice_session_scope_mismatch")
 
     def _owns_active_turn(self, turn_id: UUID) -> bool:
         if self._active_turn_id != turn_id:
             return False
         active = self._manager.active
         return active is not None and active.turn_id == turn_id
 
     def _has_active_context_turn(self) -> bool:


diff --git a/tests/integration/test_guest_cancelled_context_cleanup.py b/tests/integration/test_guest_cancelled_context_cleanup.py
new file mode 100644
index 0000000..6e9a68a
--- /dev/null
+++ b/tests/integration/test_guest_cancelled_context_cleanup.py
@@ -0,0 +1,244 @@
+"""Real cancelled guest contexts satisfy managed cleanup exactly once."""
+
+from __future__ import annotations
+
+import asyncio
+from collections.abc import AsyncIterator
+from contextlib import asynccontextmanager
+from uuid import UUID
+
+import pytest
+from tuntun_contracts.poc.framing import PttInputMode, PttSessionOutcome
+from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+from tuntun_core.bootstrap.managed_live_cloud import LiveCloudAdmission, _cleanup
+from tuntun_core.services.sessions.manager import SessionManager
+from tuntun_core.services.sessions.turn_coordinator import CoordinatorState
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.fixtures.offline_reachy_ptt import BoundaryMedia, install_offline_ptt_boundary
+from tests.fixtures.reachy_a05_commissioning import valid_commissioning_state, valid_expectation
+from tests.integration.test_installed_guest_context_lifecycle import (
+    CONTEXT,
+    DEVICE,
+    HOUSEHOLD,
+    NOW,
+    TURN,
+    _Runtime,
+)
+from tests.integration.test_installed_guest_context_lifecycle import (
+    guest_sqlcipher_engine as guest_sqlcipher_engine,
+)
+from tests.integration.test_installed_guest_context_lifecycle import runtime as runtime
+
+
+class _Production:
+    readiness_dependencies: tuple[()] = ()
+
+    def __init__(self) -> None:
+        self.stops = 0
+
+    async def start(self) -> None:
+        raise AssertionError("cleanup must not restart production")
+
+    async def stop(self) -> None:
+        self.stops += 1
+
+
+@asynccontextmanager
+async def _owned_turn(
+    runtime: _Runtime, monkeypatch: pytest.MonkeyPatch
+) -> AsyncIterator[SshPttBridge]:
+    boundary = install_offline_ptt_boundary(monkeypatch)
+    bridge = await SshPttBridge.connect(
+        None,  # type: ignore[arg-type]
+        turn_id=TURN,
+        input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
+        operation_id=UUID(int=900),
+        expectation=valid_expectation(valid_commissioning_state()),
+    )
+    try:
+        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+        async with runtime.authority.bind(turn_id=TURN, bridge=bridge):
+            await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
+            yield bridge
+    finally:
+        await bridge.close()
+        await asyncio.gather(*boundary.edge_tasks)
+        assert all(task.done() for task in boundary.edge_tasks)
+        assert all(process.closed for process in boundary.processes)
+
+
+@pytest.mark.asyncio
+async def test_successful_cancel_satisfies_managed_cleanup_once_without_more_sql(
+    runtime: _Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    async with _owned_turn(runtime, monkeypatch) as bridge:
+        await runtime.sessions.cancel(TURN, "workflow_cancelled")
+        assert bridge.final_outcome is PttSessionOutcome.CANCELLED
+        assert bridge.final_safety_receipt is not None
+        assert bridge.final_safety_receipt.is_complete()
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "cancelled", utc_storage(NOW))
+    assert runtime.manager.active is None
+    assert runtime.coordinator.state is CoordinatorState.IDLE
+    assert runtime.ended == [CONTEXT]
+    before = runtime.row()
+
+    async def unexpected_commit(uow: AsyncUnitOfWork) -> None:
+        raise AssertionError("acknowledgment must not write SQL")
+
+    async def unexpected_end(manager: SessionManager, context_id: UUID) -> bool:
+        raise AssertionError("acknowledgment must not end the context again")
+
+    monkeypatch.setattr(AsyncUnitOfWork, "commit", unexpected_commit)
+    monkeypatch.setattr(SessionManager, "end_context_session", unexpected_end)
+    production = _Production()
+    assert await _cleanup(production, LiveCloudAdmission(object(), runtime.sessions)) is None
+    assert production.stops == 1
+    assert await runtime.sessions.close_context() is False
+    assert await runtime.sessions.close_context() is False
+    assert runtime.row() == before
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "failure_stage",
+    ("commit", "manager_end", "internal_cancel", "system_exit", "keyboard_interrupt"),
+)
+async def test_failed_cancel_never_acknowledges_context_cleanup(
+    runtime: _Runtime, monkeypatch: pytest.MonkeyPatch, failure_stage: str
+) -> None:
+    async with _owned_turn(runtime, monkeypatch):
+        if failure_stage == "manager_end":
+
+            async def fail_end(context_id: UUID) -> None:
+                raise OSError("synthetic context end failure")
+
+            runtime.manager.register_session_ended_handler(fail_end)
+        else:
+
+            async def fail_commit(uow: AsyncUnitOfWork) -> None:
+                if failure_stage == "internal_cancel":
+                    raise asyncio.CancelledError("synthetic internal cancellation")
+                if failure_stage == "system_exit":
+                    raise SystemExit("synthetic control exit")
+                if failure_stage == "keyboard_interrupt":
+                    raise KeyboardInterrupt("synthetic control interrupt")
+                raise OSError("synthetic commit failure")
+
+            monkeypatch.setattr(AsyncUnitOfWork, "commit", fail_commit)
+        expected = {
+            "internal_cancel": asyncio.CancelledError,
+            "system_exit": SystemExit,
+            "keyboard_interrupt": KeyboardInterrupt,
+        }.get(failure_stage, PermissionError)
+        with pytest.raises(expected):
+            await runtime.sessions.cancel(TURN, "workflow_cancelled")
+    assert await runtime.sessions.close_context() is False
+    error = await _cleanup(_Production(), LiveCloudAdmission(object(), runtime.sessions))
+    assert isinstance(error, RuntimeError)
+    assert str(error) == "managed live cloud context cleanup incomplete"
+    assert runtime.manager.active is None
+    expected_state = "cancelled" if failure_stage == "manager_end" else "active"
+    row = runtime.row()
+    assert row is not None and row[2] == expected_state
+
+
+@pytest.mark.asyncio
+async def test_unfinished_safety_never_acknowledges_context_cleanup(runtime: _Runtime) -> None:
+    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
+    with pytest.raises(PermissionError, match="live_voice_session_persistence_required"):
+        await runtime.sessions.cancel(TURN, "workflow_cancelled")
+    assert runtime.coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert runtime.manager.active is not None
+    assert runtime.ended == []
+    assert await runtime.sessions.close_context() is False
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("row_change", ("foreign", "missing", "terminal"))
+async def test_cancel_does_not_acknowledge_unowned_or_missing_row(
+    runtime: _Runtime, monkeypatch: pytest.MonkeyPatch, row_change: str
+) -> None:
+    async with _owned_turn(runtime, monkeypatch):
+        with runtime.engine.begin() as connection:
+            if row_change == "missing":
+                connection.exec_driver_sql("DELETE FROM sessions WHERE id=?", (str(CONTEXT),))
+            elif row_change == "terminal":
+                connection.exec_driver_sql(
+                    "UPDATE sessions SET state='closed',closed_at=? WHERE id=?",
+                    (utc_storage(NOW), str(CONTEXT)),
+                )
+            else:
+                connection.exec_driver_sql(
+                    "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
+                    "signing_public_key,signing_key_id,last_sequence,paired_at) "
+                    "VALUES(?,?,'reachy','foreign',?,'foreign-key',0,?)",
+                    (str(UUID(int=901)), str(HOUSEHOLD), b"foreign", utc_storage(NOW)),
+                )
+                connection.exec_driver_sql(
+                    "UPDATE sessions SET device_id=? WHERE id=?",
+                    (str(UUID(int=901)), str(CONTEXT)),
+                )
+        before = runtime.row()
+        with pytest.raises(PermissionError, match="live_voice_session_persistence_required"):
+            await runtime.sessions.cancel(TURN, "workflow_cancelled")
+    assert runtime.row() == before
+    assert await runtime.sessions.close_context() is False
+
+
+@pytest.mark.asyncio
+async def test_stale_cancel_preserves_active_context_and_has_no_acknowledgment(
+    runtime: _Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    assert await runtime.sessions.close_context() is False
+    async with _owned_turn(runtime, monkeypatch):
+        await runtime.sessions.cancel(UUID(int=999), "workflow_cancelled")
+        assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
+        with pytest.raises(RuntimeError, match="live_voice_turn_active"):
+            await runtime.sessions.close_context()
+        await runtime.sessions.cancel(TURN, "workflow_cancelled")
+
+
+@pytest.mark.asyncio
+async def test_abort_does_not_grant_cancel_acknowledgment(runtime: _Runtime) -> None:
+    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    await runtime.sessions.abort_context()
+    assert await runtime.sessions.close_context() is False
+
+
+@pytest.mark.asyncio
+async def test_repeated_caller_cancellation_is_preserved_without_cleanup_acknowledgment(
+    runtime: _Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    entered, release = asyncio.Event(), asyncio.Event()
+    original_stop = BoundaryMedia.stop_motion
+
+    async def gated_stop(media: BoundaryMedia) -> bool:
+        entered.set()
+        await release.wait()
+        return await original_stop(media)
+
+    monkeypatch.setattr(BoundaryMedia, "stop_motion", gated_stop)
+    async with _owned_turn(runtime, monkeypatch) as bridge:
+        task = asyncio.create_task(runtime.sessions.cancel(TURN, "workflow_cancelled"))
+        try:
+            await asyncio.wait_for(entered.wait(), 2)
+            task.cancel("first caller cancellation")
+            await asyncio.sleep(0)
+            task.cancel("second caller cancellation")
+            await asyncio.sleep(0)
+            assert not task.done()
+            release.set()
+            with pytest.raises(asyncio.CancelledError, match="first caller cancellation"):
+                await task
+        finally:
+            release.set()
+            await asyncio.gather(task, return_exceptions=True)
+        assert bridge.final_safety_receipt is not None
+        assert bridge.final_safety_receipt.is_complete()
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "cancelled", utc_storage(NOW))
+    assert runtime.manager.active is None
+    assert runtime.ended == [CONTEXT]
+    assert await runtime.sessions.close_context() is False


