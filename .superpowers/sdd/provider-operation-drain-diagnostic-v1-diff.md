# provider-operation-drain incremental review diagnostic-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## tests/integration/test_installed_guest_ptt_offline.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/test_installed_guest_ptt_offline.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
index eacb7c2..2494f70 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/test_installed_guest_ptt_offline.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
@@ -165,23 +165,31 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
         factories=[],
         transports=[],
         clients=[],
         events=[],
         requests=[],
         presentations=[],
         decisions=[],
         activations=[],
         consent_snapshots=[],
         control_trace=[],
+        lifecycle_trace=[],
     )
     trace_origin: float | None = None
 
+    def trace_lifecycle(stage: str) -> None:
+        nonlocal trace_origin
+        now = asyncio.get_running_loop().time()
+        if trace_origin is None:
+            trace_origin = now
+        state.lifecycle_trace.append((round(now - trace_origin, 6), stage))
+
     def trace_controls(direction: str, frames: list[ControlFrame | PcmFrame]) -> None:
         nonlocal trace_origin
         now = asyncio.get_running_loop().time()
         if trace_origin is None:
             trace_origin = now
         for frame in frames:
             if isinstance(frame, ControlFrame):
                 state.control_trace.append(
                     (
                         round(now - trace_origin, 6),
@@ -249,32 +257,46 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
         activation = await original_activation(*args, **kwargs)
         state.activations.append(activation)
         return activation
 
     monkeypatch.setattr(installed, "_read_current_openai_speech_activation", read_activation)
     original_start = container_module.ProductionContainer.start
 
     async def start(container: Any) -> None:
         state.containers.append(container)
         before = asyncio.all_tasks()
+        trace_lifecycle("container_start")
         await original_start(container)
+        trace_lifecycle("container_started")
         state.background_tasks.extend(asyncio.all_tasks() - before)
 
     monkeypatch.setattr(container_module.ProductionContainer, "start", start)
     original_factory = installed._InstalledLiveCloudAssembly._build_live_factory
 
     def build_factory(*args: Any, **kwargs: Any) -> Any:
+        trace_lifecycle("factory_build")
         factory = original_factory(*args, **kwargs)
+        trace_lifecycle("factory_built")
         state.factories.append(factory)
         return factory
 
     monkeypatch.setattr(installed._InstalledLiveCloudAssembly, "_build_live_factory", build_factory)
+    original_open = installed.OpenAILiveVoiceTurnFactory.open
+
+    async def open_voice(factory: Any, **kwargs: Any) -> Any:
+        trace_lifecycle("voice_open")
+        try:
+            return await original_open(factory, **kwargs)
+        finally:
+            trace_lifecycle("voice_open_returned")
+
+    monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", open_voice)
 
     def require_committed_consent(event: str) -> None:
         assert state.decisions == PURPOSES
         with state.accesses[-1].engine.connect() as connection:
             rows = connection.exec_driver_sql(
                 "SELECT c.id,c.session_id,c.purpose,c.granted,e.device_sequence "
                 "FROM guest_session_consent_receipts c "
                 "JOIN event_receipts e ON e.id=c.presentation_receipt_id "
                 "ORDER BY e.device_sequence"
             ).all()
@@ -582,20 +604,48 @@ def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
             assert all(transport.closed for transport in state.transports)
             assert all(client.is_closed() for client in state.clients)
             for container in state.containers:
                 with pytest.raises(RuntimeError, match="core_process_lease_not_held"):
                     container.core_process_lease.require_held()
             assert _registry_snapshot(state.database) is None
             assert not (asyncio.all_tasks() - preexisting_tasks)
             return outcomes
         except BaseException as error:
             primary = error
+            # Closed codes/counts only, captured before failure-only fallback
+            # cleanup mutates owners. No transcript, PCM, keys or exception args.
+            snapshots = []
+            for container in state.containers:
+                coordinator = container.turn_coordinator
+                tracker = container.core.operations
+                record = coordinator.safety_blocked_record
+                snapshots.append(
+                    {
+                        "state": coordinator.state.value,
+                        "restart_required": coordinator.requires_process_restart,
+                        "safety_failures": None if record is None else record.failure_codes,
+                        "operation_fault": None if tracker._fault is None else tracker._fault.value,
+                        "operation_count": len(tracker._entries),
+                    }
+                )
+            primary.add_note(
+                repr(
+                    {
+                        "offline_ptt_lifecycle": state.lifecycle_trace,
+                        "offline_ptt_controls": state.control_trace,
+                        "offline_ptt_edge_outcomes": [
+                            outcome.value for outcome in state.boundary.edge_outcomes
+                        ],
+                        "offline_ptt_owner_states": snapshots,
+                    }
+                )
+            )
             raise
         finally:
             # Fallback cleanup is failure-only and follows the observations above.
             # Preserve the first failure if an additional cleanup operation fails.
             if primary is not None:
 
                 async def attempt_cleanup(operation: Any) -> None:
                     try:
                         await operation
                     except BaseException as cleanup_error:
@@ -632,25 +682,30 @@ def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
                         *state.boundary.edge_tasks,
                         *(asyncio.all_tasks() - preexisting_tasks),
                     }
                     for task in owned:
                         if not task.done():
                             task.cancel()
                     await asyncio.gather(*owned, return_exceptions=True)
 
     outcomes = asyncio.run(rehearse())
     assert outcomes == [PttSessionOutcome.COMPLETED], {
+        "lifecycle_trace": state.lifecycle_trace,
         "control_trace": state.control_trace,
         "edge_outcomes": state.boundary.edge_outcomes,
         "provider_requests": state.requests,
     }
     assert len(state.containers) == len(state.factories) == len(state.clients) == 1
+    tracker = state.containers[0].core.operations
+    assert tracker is not None
+    assert state.containers[0].turn_coordinator.operations is tracker
+    assert state.factories[0]._operations is tracker
     assert state.presentations == state.decisions == PURPOSES
     assert state.activations[-1].observed_at > state.activations[-2].observed_at
     assert state.events[:3] == ["credential", "transport", "client"]
     assert len(state.consent_snapshots) >= 6
     assert len(set(state.consent_snapshots)) == 1
     assert state.requests == [
         ("POST", "/v1/audio/transcriptions", "gpt-transcribe", None),
         ("POST", "/v1/responses", "gpt-5.6-sol", False),
         ("POST", "/v1/audio/speech", "tts-1", None),
     ]
