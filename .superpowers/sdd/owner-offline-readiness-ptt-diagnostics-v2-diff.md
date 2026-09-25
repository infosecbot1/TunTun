# owner-offline-readiness incremental review ptt-diagnostics-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## tests/integration/test_installed_guest_ptt_offline.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_installed_guest_ptt_offline.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
index 0c0a155..eacb7c2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_installed_guest_ptt_offline.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
@@ -19,21 +19,24 @@ from uuid import uuid4
 
 import httpx
 import pytest
 from alembic import command
 from alembic.config import Config
 from alembic.script import ScriptDirectory
 from tuntun_contracts.base import canonical_bytes
 from tuntun_contracts.poc.framing import (
     ControlFrame,
     ControlKind,
+    ErrorPayload,
     PcmFrame,
+    PttControl,
+    PttErrorReason,
     PttInputMode,
     PttSessionOutcome,
 )
 from tuntun_core.adapters.keychain.provider import SECRET_IDS
 from tuntun_core.adapters.openai import client as openai_client
 from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
 from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime
 from tuntun_core.adapters.sqlcipher.connection import _registry_snapshot
 from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
 from tuntun_core.bootstrap import container as container_module
@@ -57,37 +60,64 @@ from tuntun_core.services.providers.tts_activation import (
 )
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_testing.openai_runtime_identity import (
     TestProductionMacOSKeychainSecretProvider as FixtureKeychain,
 )
 from tuntun_testing.openai_runtime_identity import (
     installed_test_production_openai_runtime_identity,
 )
 
 from tests.fixtures import reachy_a05_commissioning as commissioning
-from tests.fixtures.offline_reachy_ptt import install_offline_ptt_boundary
+from tests.fixtures.offline_reachy_ptt import (
+    InMemoryPttProcess,
+    _BoundaryEdgeTransport,
+    install_offline_ptt_boundary,
+)
 from tests.integration.providers.test_route_authorization_once import _openai_review
 from tests.integration.providers.test_sql_cloud_activation_evidence_store import (
     _cloud_stt_evidence,
     _cloud_tts_evidence,
 )
 from tests.integration.test_installed_live_cloud_context_sql import (
     DEVICE_ID,
     HOUSEHOLD_ID,
     _seed_installed_scope,
 )
 
 NOW = datetime(2026, 9, 20, 4, tzinfo=UTC)
 PURPOSES = ["cloud_stt", "cloud_reasoning", "cloud_tts"]
 DATABASE_KEY = bytes([1]) * 32
 
 
+def _control_summary(frame: ControlFrame) -> tuple[str, str | None]:
+    payload = frame.control.payload
+    reason = payload.reason_code.value if isinstance(payload, ErrorPayload) else None
+    return frame.control.kind.value, reason
+
+
+@pytest.mark.parametrize("kind", [ControlKind.ERROR, ControlKind.ABORT])
+def test_ptt_failure_diagnostics_preserve_the_payload_reason(kind: ControlKind) -> None:
+    control = (
+        PttControl.error(uuid4(), PttErrorReason.SESSION_TIMEOUT)
+        if kind is ControlKind.ERROR
+        else PttControl.abort(uuid4(), PttErrorReason.SESSION_TIMEOUT)
+    )
+    frame = ControlFrame(turn_id=control.turn_id, sequence=1, control=control)
+    assert _control_summary(frame) == (kind.value, "session_timeout")
+
+
+def test_ptt_failure_diagnostics_omit_non_error_payloads() -> None:
+    control = PttControl.session_open(uuid4(), PttInputMode.CORE_TERMINAL_TOGGLE)
+    frame = ControlFrame(turn_id=control.turn_id, sequence=1, control=control)
+    assert _control_summary(frame) == ("session_open", None)
+
+
 @pytest.fixture
 def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
     def deny_external(*args: object, **kwargs: object) -> Any:
         raise AssertionError("offline rehearsal attempted external I/O")
 
     for name in ("connect", "connect_ex", "bind", "listen"):
         monkeypatch.setattr(socket.socket, name, deny_external)
     monkeypatch.setattr(socket, "getaddrinfo", deny_external)
     monkeypatch.setattr(subprocess, "Popen", deny_external)
     monkeypatch.setattr(asyncio, "create_subprocess_exec", deny_external)
@@ -134,21 +164,54 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
         background_tasks=[],
         factories=[],
         transports=[],
         clients=[],
         events=[],
         requests=[],
         presentations=[],
         decisions=[],
         activations=[],
         consent_snapshots=[],
+        control_trace=[],
     )
+    trace_origin: float | None = None
+
+    def trace_controls(direction: str, frames: list[ControlFrame | PcmFrame]) -> None:
+        nonlocal trace_origin
+        now = asyncio.get_running_loop().time()
+        if trace_origin is None:
+            trace_origin = now
+        for frame in frames:
+            if isinstance(frame, ControlFrame):
+                state.control_trace.append(
+                    (
+                        round(now - trace_origin, 6),
+                        direction,
+                        *_control_summary(frame),
+                    )
+                )
+
+    original_write = InMemoryPttProcess.write
+    original_send = _BoundaryEdgeTransport.send
+
+    async def write(process: InMemoryPttProcess, data: bytes) -> None:
+        before = len(process.core_frames)
+        await original_write(process, data)
+        trace_controls("core", process.core_frames[before:])
+
+    async def send(transport: _BoundaryEdgeTransport, frame: bytes) -> None:
+        before = len(transport._edge_frames)
+        await original_send(transport, frame)
+        trace_controls("edge", transport._edge_frames[before:])
+
+    monkeypatch.setattr(InMemoryPttProcess, "write", write)
+    monkeypatch.setattr(_BoundaryEdgeTransport, "send", send)
     monkeypatch.setattr(installed._SystemClock, "now", lambda self: state.now)
     monkeypatch.setattr(installed, "_installed_application_root", lambda: paths.root)
     monkeypatch.setattr(installed, "MacOSKeychainSecretProvider", FixtureKeychain)
     monkeypatch.setattr(
         live_cloud_bundle, "_resource_materialization_parent", lambda: resource_parent
     )
     monkeypatch.setattr(
         installed,
         "sys",
         SimpleNamespace(
@@ -568,21 +631,25 @@ def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
                         *state.background_tasks,
                         *state.boundary.edge_tasks,
                         *(asyncio.all_tasks() - preexisting_tasks),
                     }
                     for task in owned:
                         if not task.done():
                             task.cancel()
                     await asyncio.gather(*owned, return_exceptions=True)
 
     outcomes = asyncio.run(rehearse())
-    assert outcomes == [PttSessionOutcome.COMPLETED]
+    assert outcomes == [PttSessionOutcome.COMPLETED], {
+        "control_trace": state.control_trace,
+        "edge_outcomes": state.boundary.edge_outcomes,
+        "provider_requests": state.requests,
+    }
     assert len(state.containers) == len(state.factories) == len(state.clients) == 1
     assert state.presentations == state.decisions == PURPOSES
     assert state.activations[-1].observed_at > state.activations[-2].observed_at
     assert state.events[:3] == ["credential", "transport", "client"]
     assert len(state.consent_snapshots) >= 6
     assert len(set(state.consent_snapshots)) == 1
     assert state.requests == [
         ("POST", "/v1/audio/transcriptions", "gpt-transcribe", None),
         ("POST", "/v1/responses", "gpt-5.6-sol", False),
         ("POST", "/v1/audio/speech", "tts-1", None),
