# ptt-retained-receipt incremental review task-2-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## tests/fixtures/offline_reachy_ptt.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/fixtures/offline_reachy_ptt.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/fixtures/offline_reachy_ptt.py
index 04b7e16..5888764 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/fixtures/offline_reachy_ptt.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/fixtures/offline_reachy_ptt.py
@@ -24,32 +24,36 @@ from tuntun_core.services.poc.ports import CorePttEvent
 from tuntun_edge.poc.reachy_ptt import ReachyPttSession
 
 _CAPTURE_20MS_PCM16 = b"\x01\x00" * 320
 
 
 class _BytePipe:
     def __init__(self) -> None:
         self._queue: asyncio.Queue[bytes] = asyncio.Queue()
         self._pending = b""
         self._eof_sent = False
+        self._eof_received = False
 
     async def write(self, data: bytes) -> None:
         if type(data) is not bytes or not data or self._eof_sent:
             raise RuntimeError("offline PTT pipe is closed")
         await self._queue.put(data)
 
     async def read(self, max_bytes: int) -> bytes:
         if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_FEED_BYTES:
             raise RuntimeError("invalid offline PTT read size")
+        if self._eof_received:
+            return b""
         if not self._pending:
             self._pending = await self._queue.get()
         if not self._pending:
+            self._eof_received = True
             return b""
         result = self._pending[:max_bytes]
         self._pending = self._pending[max_bytes:]
         return result
 
     async def close_writer(self) -> None:
         if self._eof_sent:
             return
         self._eof_sent = True
         await self._queue.put(b"")

## tests/integration/test_offline_reachy_ptt_boundary.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/integration/test_offline_reachy_ptt_boundary.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_offline_reachy_ptt_boundary.py
index 20fc87b..22281df 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/integration/test_offline_reachy_ptt_boundary.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_offline_reachy_ptt_boundary.py
@@ -11,21 +11,21 @@ from tuntun_contracts.poc.framing import (
     PttInputMode,
     PttSessionOutcome,
 )
 from tuntun_core.adapters.reachy.commissioning import (
     ReachyA05CommissioningRepository,
     ReachyA05StateStatus,
 )
 from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime
 
 import tests.fixtures.reachy_a05_commissioning as commissioning_fixture
-from tests.fixtures.offline_reachy_ptt import install_offline_ptt_boundary
+from tests.fixtures.offline_reachy_ptt import _BytePipe, install_offline_ptt_boundary
 from tests.fixtures.reachy_a05_commissioning import (
     private_repository,
     publish_state_with_status,
 )
 
 
 def _publish_terminal_toggle_active(
     repository: ReachyA05CommissioningRepository,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
@@ -52,20 +52,36 @@ def _publish_terminal_toggle_active(
         "deployment_for_status",
         terminal_deployment_for_status,
     )
     publish_state_with_status(repository, ReachyA05StateStatus.ACTIVE)
 
 
 def _control_counts(frames: list[object]) -> Counter[ControlKind]:
     return Counter(frame.control.kind for frame in frames if isinstance(frame, ControlFrame))
 
 
+@pytest.mark.asyncio
+async def test_offline_pipe_retains_eof_after_draining_queued_bytes() -> None:
+    pipe = _BytePipe()
+    await pipe.write(b"abcd")
+    await pipe.write(b"ef")
+    await pipe.close_writer()
+
+    assert await pipe.read(2) == b"ab"
+    assert await pipe.read(2) == b"cd"
+    assert await pipe.read(2) == b"ef"
+    assert await pipe.read(2) == b""
+    assert await asyncio.wait_for(pipe.read(2), timeout=0.25) == b""
+    with pytest.raises(RuntimeError, match="closed"):
+        await pipe.write(b"late")
+
+
 @pytest.mark.asyncio
 async def test_real_core_edge_protocol_crosses_offline_physical_boundary(
     tmp_path: Path,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     boundary = install_offline_ptt_boundary(monkeypatch)
     repository = private_repository(tmp_path)
     _publish_terminal_toggle_active(repository, monkeypatch)
 
     outcome = await ReachyA05TalkRuntime(repository).run_fake_turn()

## tests/integration/test_installed_guest_ptt_offline.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/integration/test_installed_guest_ptt_offline.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
index 2494f70..3d941fc 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/integration/test_installed_guest_ptt_offline.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
@@ -17,20 +17,21 @@ from types import SimpleNamespace
 from typing import Any
 from uuid import uuid4
 
 import httpx
 import pytest
 from alembic import command
 from alembic.config import Config
 from alembic.script import ScriptDirectory
 from tuntun_contracts.base import canonical_bytes
 from tuntun_contracts.poc.framing import (
+    AckPayload,
     ControlFrame,
     ControlKind,
     ErrorPayload,
     PcmFrame,
     PttControl,
     PttErrorReason,
     PttInputMode,
     PttSessionOutcome,
 )
 from tuntun_core.adapters.keychain.provider import SECRET_IDS
@@ -59,20 +60,21 @@ from tuntun_core.services.providers.tts_activation import (
     encode_cloud_tts_activation_evidence,
 )
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_testing.openai_runtime_identity import (
     TestProductionMacOSKeychainSecretProvider as FixtureKeychain,
 )
 from tuntun_testing.openai_runtime_identity import (
     installed_test_production_openai_runtime_identity,
 )
 
+from tests.fixtures import offline_reachy_ptt as boundary_module
 from tests.fixtures import reachy_a05_commissioning as commissioning
 from tests.fixtures.offline_reachy_ptt import (
     InMemoryPttProcess,
     _BoundaryEdgeTransport,
     install_offline_ptt_boundary,
 )
 from tests.integration.providers.test_route_authorization_once import _openai_review
 from tests.integration.providers.test_sql_cloud_activation_evidence_store import (
     _cloud_stt_evidence,
     _cloud_tts_evidence,
@@ -568,24 +570,100 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
             )
             previous = current
         state.repository = repository
         try:
             yield state
         finally:
             for access in state.accesses:
                 access.engine.dispose()
 
 
-def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
+def test_installed_startup_timeout_preserves_received_safety_proof(
     installed_offline_ptt: Any,
+    monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     state = installed_offline_ptt
+
+    class HandshakeClock:
+        def __init__(self) -> None:
+            self.current = 10.0
+            self.handshake_waiting = asyncio.Event()
+            self.waiters: list[tuple[float, asyncio.Event]] = []
+
+        def now(self) -> float:
+            return self.current
+
+        async def sleep_until(self, deadline: float) -> None:
+            if deadline == 15.0:
+                self.handshake_waiting.set()
+            if self.current >= deadline:
+                return
+            event = asyncio.Event()
+            self.waiters.append((deadline, event))
+            try:
+                await event.wait()
+            finally:
+                self.waiters.remove((deadline, event))
+
+        def expire_handshake(self) -> None:
+            self.current = 15.0
+            for deadline, event in self.waiters:
+                if self.current >= deadline:
+                    event.set()
+
+    clock = HandshakeClock()
+    monkeypatch.setattr(boundary_module, "_BoundaryClock", lambda: clock)
+    original_open = installed.OpenAILiveVoiceTurnFactory.open
+
+    async def delayed_open(factory: Any, **kwargs: Any) -> Any:
+        # Wait for the actual Edge watchdog registration, not elapsed wall time.
+        await asyncio.wait_for(clock.handshake_waiting.wait(), timeout=2)
+        assert len(state.boundary.edge_tasks) == 1
+        assert not state.boundary.processes[0].core_frames
+        clock.expire_handshake()
+        edge_outcome = await asyncio.wait_for(
+            asyncio.shield(state.boundary.edge_tasks[0]), timeout=3
+        )
+        assert edge_outcome is PttSessionOutcome.SESSION_TIMEOUT
+        return await original_open(factory, **kwargs)
+
+    monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", delayed_open)
+    outcomes = _rehearse_installed_guest_turn(state)
+
+    # The peer closed before Core could open its session. The supervisor keeps
+    # its conservative transport-unusable outcome; physical proof must still
+    # be acknowledged and the actual session owners released below.
+    assert outcomes == [PttSessionOutcome.CLEANUP_INCOMPLETE]
+    assert state.boundary.edge_outcomes == [PttSessionOutcome.SESSION_TIMEOUT]
+    assert state.requests == []
+    bridge = state.boundary.bridges[0]
+    assert bridge.final_outcome not in (None, PttSessionOutcome.CLEANUP_INCOMPLETE)
+    receipt = bridge.final_safety_receipt
+    assert receipt is not None and receipt.is_complete()
+    assert receipt.turn_id == bridge._turn_id
+    acknowledgements = [
+        frame.control.payload
+        for frame in state.boundary.processes[0].core_frames
+        if isinstance(frame, ControlFrame) and frame.control.kind is ControlKind.SAFETY_ACK
+    ]
+    assert len(acknowledgements) == 1
+    assert isinstance(acknowledgements[0], AckPayload) and acknowledgements[0].accepted
+    coordinator = state.containers[0].turn_coordinator
+    tracker = state.containers[0].core.operations
+    assert coordinator.state.value == "idle"
+    assert coordinator.safety_blocked_record is None
+    assert tracker._fault is None
+    assert not tracker._entries and not tracker._turns and not tracker._waiters
+    assert not clock.waiters
+
+
+def _rehearse_installed_guest_turn(state: Any) -> list[PttSessionOutcome]:
     assert live_cloud_talk_gate_available() is True
     dependencies = production_live_cloud_dependencies()
 
     async def rehearse() -> list[PttSessionOutcome]:
         primary: BaseException | None = None
         preexisting_tasks = asyncio.all_tasks()
         try:
             outcomes = await run_live_cloud_reachy_managed(
                 dependencies,
                 runtime=ReachyA05TalkRuntime(state.repository),
@@ -680,21 +758,28 @@ def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
                     owned = {
                         *state.background_tasks,
                         *state.boundary.edge_tasks,
                         *(asyncio.all_tasks() - preexisting_tasks),
                     }
                     for task in owned:
                         if not task.done():
                             task.cancel()
                     await asyncio.gather(*owned, return_exceptions=True)
 
-    outcomes = asyncio.run(rehearse())
+    return asyncio.run(rehearse())
+
+
+def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
+    installed_offline_ptt: Any,
+) -> None:
+    state = installed_offline_ptt
+    outcomes = _rehearse_installed_guest_turn(state)
     assert outcomes == [PttSessionOutcome.COMPLETED], {
         "lifecycle_trace": state.lifecycle_trace,
         "control_trace": state.control_trace,
         "edge_outcomes": state.boundary.edge_outcomes,
         "provider_requests": state.requests,
     }
     assert len(state.containers) == len(state.factories) == len(state.clients) == 1
     tracker = state.containers[0].core.operations
     assert tracker is not None
     assert state.containers[0].turn_coordinator.operations is tracker
