# ptt-operation-lifetime incremental review task-5-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/openai/poc_voice.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/adapters/openai/poc_voice.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/openai/poc_voice.py
index 3deaa31..8f6ad2b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/adapters/openai/poc_voice.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/openai/poc_voice.py
@@ -18,30 +18,36 @@ from tuntun_contracts.poc.framing import (
 from tuntun_core.adapters.openai.sol import OpenAISol
 from tuntun_core.adapters.openai.transcribe import OpenAITranscriber
 from tuntun_core.adapters.openai.tts import OPENAI_TTS_SOURCE_FORMAT, OpenAITTS
 from tuntun_core.adapters.poc.fake_voice import ScriptedPttInput, SimulatedEdgeBridge
 from tuntun_core.adapters.poc.pcm16_converter import Pcm16Converter
 from tuntun_core.adapters.reachy.production_ptt import (
     ReachyLivePttSafetyAuthority,
     ReachyLivePttSafetyBridge,
     ReachyLiveVoiceTurn,
     ReachyLiveVoiceTurnFactory,
+    _add_cleanup_note,
+    _close_live_voice_execution,
 )
 from tuntun_core.services.poc.live_voice_turn import LiveCloudVoiceTurnPipeline
 from tuntun_core.services.poc.ports import CorePttEvent, MonotonicClock
 from tuntun_core.services.poc.production_live_attempts import (
     LiveVoicePolicySnapshot,
     ProductionLiveVoiceAttemptFactory,
 )
 from tuntun_core.services.poc.production_tts import ProductionTtsSegmentFactory
+from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
 from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
-from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    PrivacyOperationTracker,
+)
 from tuntun_core.services.providers.attempts import AttemptRunner
 from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
 from tuntun_core.services.providers.output_pipeline import (
     BoundedSentenceSegmenter,
     OutputContext,
     OutputPipeline,
 )
 from tuntun_core.services.providers.redactor import Redactor
 from tuntun_core.services.resilience import ProductionResilienceRuntime, ProviderCircuitKey
 
@@ -105,64 +111,76 @@ class OpenAITurnTransport:
             result = await candidate
             if result is not None:
                 raise RuntimeError("openai_turn_client_close_invalid")
             self._closed = True
 
     def __repr__(self) -> str:
         return "OpenAITurnTransport()"
 
 
 class _OpenAITurnFinalizer:
-    __slots__ = ("_done", "_lock", "_sessions", "_transport", "_turn_id")
+    __slots__ = ("_done", "_execution", "_lock", "_sessions", "_transport", "_turn_id")
 
     def __init__(
         self,
         *,
         transport: OpenAITurnTransport,
         sessions: Any,
         turn_id: UUID,
+        execution: PttExecutionPhase | None = None,
     ) -> None:
         self._transport = transport
+        self._execution = execution
         self._sessions = sessions
         self._turn_id = turn_id
         self._lock = asyncio.Lock()
         self._done = False
 
     async def finalize(self, outcome: PttSessionOutcome | None) -> None:
         if outcome is not None and type(outcome) is not PttSessionOutcome:
             raise ValueError("openai_turn_outcome_invalid")
         async with self._lock:
             if self._done:
                 return
             primary: BaseException | None = None
-            try:
-                await self._transport.aclose()
-            except BaseException as error:
-                primary = error
-            successful = outcome is PttSessionOutcome.COMPLETED and primary is None
+            if self._execution is None:
+                try:
+                    await self._transport.aclose()
+                except BaseException as error:
+                    primary = error
+                successful = outcome is PttSessionOutcome.COMPLETED and primary is None
+            else:
+                report = self._execution.require_closed()
+                primary = report.cancellation if report.cancellation is not None else report.error
+                successful = (
+                    outcome is PttSessionOutcome.COMPLETED
+                    and report.complete
+                    and not report.seal_requested
+                    and primary is None
+                )
             try:
                 if successful:
                     finished = await self._sessions.finish(self._turn_id)
                     if finished is not True:
                         raise RuntimeError("openai_turn_finish_incomplete")
                 else:
                     cancelled = await self._sessions.cancel(
                         self._turn_id,
                         _LIVE_TURN_FAILED,
                     )
                     if cancelled is not None:
                         raise RuntimeError("openai_turn_cancel_invalid")
             except BaseException as error:
                 if primary is None:
                     primary = error
                 else:
-                    primary.add_note("additional live session finalization failure")
+                    _add_cleanup_note(primary, "additional live session finalization failure")
             if primary is not None:
                 raise primary from None
             self._done = True
 
 
 class OpenAILiveVoiceTurnFactory:
     """Compose one real, governed OpenAI voice pipeline after session admission."""
 
     def __init__(
         self,
@@ -327,23 +345,44 @@ class OpenAILiveVoiceTurnFactory:
             context_session_id=self._context_session_id,
         )
         if (
             getattr(admission, "household_id", None) != self._household_id
             or getattr(admission, "turn_id", None) != turn_id
             or getattr(admission, "context_session_id", None) != self._context_session_id
         ):
             await self._cancel_open(turn_id)
             raise PermissionError("openai_live_session_binding_invalid")
         transport: OpenAITurnTransport | None = None
+        execution: PttExecutionPhase | None = None
         try:
+            if self._operations is not None:
+                binding = self._operations.require_active_turn(
+                    household_id=self._household_id, turn_id=turn_id
+                )
+                execution = PttExecutionPhase(
+                    tracker=self._operations,
+                    binding=binding,
+                    register_cleanup=lambda request: self._sessions.register_ptt_cleanup(
+                        binding, request
+                    ),
+                )
             client = self._client_factory()
-            transport = OpenAITurnTransport(client, turn_id=turn_id)
+            try:
+                transport = OpenAITurnTransport(client, turn_id=turn_id)
+            except BaseException:
+                if execution is not None:
+                    execution.attachments.coverage_failed(
+                        code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+                    )
+                raise
+            if execution is not None:
+                execution.install_transport(transport.aclose)
             context = OutputContext(
                 household_id=self._household_id,
                 subject_id=self._subject_id,
                 session_id=self._context_session_id,
                 turn_id=turn_id,
             )
             attempt_runner = AttemptRunner(
                 self._authority,
                 self._budget,
                 self._turn_attempts,
@@ -405,41 +444,53 @@ class OpenAILiveVoiceTurnFactory:
             pipeline = LiveCloudVoiceTurnPipeline(
                 stt=stt,
                 llm=llm,
                 attempt_factory=attempts,
                 attempt_runner=attempt_runner,
                 output_pipeline=output,
                 output_context=context,
                 converter=Pcm16Converter(),
                 tts_source_format=OPENAI_TTS_SOURCE_FORMAT,
                 clock=clock,
+                operation_attachments=execution.attachments if execution is not None else None,
             )
             finalizer = _OpenAITurnFinalizer(
                 transport=transport,
                 sessions=self._sessions,
                 turn_id=turn_id,
+                execution=execution,
             )
+            if execution is not None:
+                execution.ready()
             return ReachyLiveVoiceTurn(
                 pipeline=pipeline,
                 provider_cancellation=transport,
                 finalizer=finalizer.finalize,
+                execution=execution,
             )
         except BaseException as error:
-            if transport is not None:
+            if execution is not None:
+                try:
+                    report = await execution.close_execution()
+                    if report.error is not None or report.cancellation is not None:
+                        _add_cleanup_note(error, "additional live client cleanup failure")
+                except BaseException:
+                    _add_cleanup_note(error, "additional live client cleanup failure")
+            elif transport is not None:
                 try:
                     await transport.aclose()
                 except BaseException:
-                    error.add_note("additional live client cleanup failure")
+                    _add_cleanup_note(error, "additional live client cleanup failure")
             try:
                 await self._cancel_open(turn_id)
             except BaseException:
-                error.add_note("additional live session cleanup failure")
+                _add_cleanup_note(error, "additional live session cleanup failure")
             raise
 
     async def _cancel_open(self, turn_id: UUID) -> None:
         result = await self._sessions.cancel(turn_id, _LIVE_OPEN_FAILED)
         if result is not None:
             raise RuntimeError("openai_live_open_cancel_invalid")
 
 
 async def run_live_cloud_simulated_turn(
     factory: ReachyLiveVoiceTurnFactory,
@@ -468,82 +519,88 @@ async def run_live_cloud_simulated_turn(
     clock = _LoopMonotonicClock()
     lease: ReachyLiveVoiceTurn | None = None
     bridge: SimulatedEdgeBridge | None = None
     outcome: PttSessionOutcome | None = None
     failure: BaseException | None = None
     try:
         candidate = await factory.open(turn_id=turn_id, clock=clock)
         if type(candidate) is not ReachyLiveVoiceTurn:
             raise LiveCloudSimulatedTurnError
         lease = candidate
+        if lease.execution is not None:
+            lease.execution.begin_execution()
         if lease.pipeline.clock is not clock:
             raise LiveCloudSimulatedTurnError
         bridge = await SimulatedEdgeBridge.spawn(
             turn_id=turn_id,
             input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
             capture_pcm=capture_pcm,
             edge_command=edge_command,
         )
         supervisor = CorePttSessionSupervisor(
             input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
             input_port=ScriptedPttInput(input_events),
             bridge=bridge,
             pipeline=lease.pipeline,
             provider_cancellation=lease.provider_cancellation,
             clock=clock,
+            execution=lease.execution,
         )
         outcome = await supervisor.run(turn_id)
     except asyncio.CancelledError as error:
         failure = error
     except LiveCloudSimulatedTurnError as error:
         failure = error
     except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
         failure = LiveCloudSimulatedTurnError()
     except BaseException as error:
         failure = error
     finally:
+        outcome, failure = await _close_live_voice_execution(lease, outcome, failure)
         if lease is not None:
             try:
                 await lease.finalize(outcome if failure is None else None)
             except asyncio.CancelledError as error:
                 if failure is None:
                     failure = error
                 else:
-                    failure.add_note("additional live simulated finalization cancellation")
+                    _add_cleanup_note(
+                        failure, "additional live simulated finalization cancellation"
+                    )
             except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
                 if failure is None:
                     failure = LiveCloudSimulatedTurnError()
                 else:
-                    failure.add_note("additional live simulated finalization failure")
+                    _add_cleanup_note(failure, "additional live simulated finalization failure")
             except BaseException as error:
                 if failure is None:
                     failure = error
                 else:
-                    failure.add_note("additional live simulated finalization failure")
+                    _add_cleanup_note(failure, "additional live simulated finalization failure")
         if bridge is not None:
             try:
                 await bridge.close()
             except asyncio.CancelledError as error:
                 if failure is None:
                     failure = error
                 else:
-                    failure.add_note("additional live simulated bridge cancellation")
+                    _add_cleanup_note(failure, "additional live simulated bridge cancellation")
             except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
                 if failure is None:
                     failure = LiveCloudSimulatedTurnError()
                 else:
-                    failure.add_note("additional live simulated bridge failure")
+                    _add_cleanup_note(failure, "additional live simulated bridge failure")
             except BaseException as error:
                 if failure is None:
                     failure = error
                 else:
-                    failure.add_note("additional live simulated bridge failure")
+                    _add_cleanup_note(failure, "additional live simulated bridge failure")
     if failure is not None:
         raise failure from None
     if type(outcome) is not PttSessionOutcome:
         raise LiveCloudSimulatedTurnError
     return outcome
 
 
 __all__ = [
     "LiveCloudSimulatedTurnError",
     "OpenAILiveVoiceTurnFactory",

## apps/core/src/tuntun_core/adapters/reachy/production_ptt.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
index fb034b6..c3366a4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
@@ -1,17 +1,17 @@
 """Production Reachy SSH composition for the supervised fake-provider PTT diagnostic."""
 
 from __future__ import annotations
 
 import asyncio
 from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
-from contextlib import AbstractAsyncContextManager, asynccontextmanager
+from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
 from dataclasses import dataclass
 from typing import Any, Protocol, runtime_checkable
 from uuid import UUID, uuid4, uuid5
 from weakref import WeakSet, ref
 
 from tuntun_contracts.poc.framing import (
     PttErrorReason,
     PttInputMode,
     PttSafetyReceipt,
     PttSessionOutcome,
@@ -25,20 +25,21 @@ from tuntun_core.adapters.reachy.commissioning import (
     ReachyA05StateStatus,
     state_expectation,
 )
 from tuntun_core.adapters.reachy.ssh_forced import ProcessFactory, SshBridgeError
 from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge, SshPttBridgeError
 from tuntun_core.services.poc.ports import (
     MonotonicClock,
     ProviderCancellationPort,
     VoiceTurnPort,
 )
+from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
 from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
 
 _RUN_OPERATION_NAMESPACE = UUID("b949d21b-e00e-5197-bb3f-2d0ca30a5b7c")
 
 
 class ReachyTalkError(PermissionError):
     def __init__(self) -> None:
         super().__init__("reachy-talk-rejected")
 
     def __repr__(self) -> str:
@@ -57,26 +58,28 @@ class ReachyTalkReadiness:
             raise ValueError("invalid Reachy talk readiness")
 
 
 @dataclass(frozen=True, repr=False, slots=True)
 class ReachyLiveVoiceTurn:
     """One turn-scoped live pipeline and the transport cleanup that owns it."""
 
     pipeline: VoiceTurnPort
     provider_cancellation: ProviderCancellationPort
     finalizer: Callable[[PttSessionOutcome | None], Awaitable[None]]
+    execution: PttExecutionPhase | None = None
 
     def __post_init__(self) -> None:
         if (
             not isinstance(self.pipeline, VoiceTurnPort)
             or not isinstance(self.provider_cancellation, ProviderCancellationPort)
             or not callable(self.finalizer)
+            or (self.execution is not None and type(self.execution) is not PttExecutionPhase)
         ):
             raise ValueError("invalid Reachy live voice turn")
 
     async def finalize(self, outcome: PttSessionOutcome | None) -> None:
         if outcome is not None and type(outcome) is not PttSessionOutcome:
             raise ValueError("invalid Reachy live voice outcome")
         await self.finalizer(outcome)
 
 
 class ReachyLivePttSafetyError(PermissionError):
@@ -401,79 +404,113 @@ class ReachyA05TalkRuntime:
                 safety_binding = live_factory.bind_live_ptt_bridge(
                     turn_id=turn_id,
                     bridge=bridge,
                 )
                 await safety_binding.__aenter__()
                 safety_binding_entered = True
                 candidate = await live_factory.open(turn_id=turn_id, clock=clock)
                 if type(candidate) is not ReachyLiveVoiceTurn:
                     raise ReachyTalkError
                 live_voice = candidate
+                if live_voice.execution is not None:
+                    live_voice.execution.begin_execution()
                 if live_voice.pipeline.clock is not clock:
                     raise ReachyTalkError
                 pipeline = live_voice.pipeline
                 provider_cancellation = live_voice.provider_cancellation
             input_port = (
                 TerminalPttInput()
                 if deployment.ptt_input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
                 else None
             )
             supervisor = CorePttSessionSupervisor(
                 input_mode=deployment.ptt_input_mode,
                 input_port=input_port,
                 bridge=bridge,
                 pipeline=pipeline,
                 provider_cancellation=provider_cancellation,
                 clock=clock,
+                execution=live_voice.execution if live_voice is not None else None,
             )
             outcome = await supervisor.run(turn_id)
         except asyncio.CancelledError as error:
             failure = error
         except ReachyTalkError as error:
             failure = error
         except (
             OSError,
             PermissionError,
             ReachyA05RepositoryError,
             RuntimeError,
             SshBridgeError,
             SshPttBridgeError,
             TypeError,
             ValueError,
         ):
             failure = ReachyTalkError()
         except BaseException as error:
             failure = error
         finally:
+            outcome, failure = await _close_live_voice_execution(live_voice, outcome, failure)
             cleanup_error, cleanup_cancellation = await _run_turn_cleanup_uninterrupted(
                 live_voice=live_voice,
                 outcome=outcome if failure is None else None,
                 bridge=bridge,
                 safety_binding=safety_binding,
                 safety_binding_entered=safety_binding_entered,
             )
             if failure is not None:
                 _attach_turn_cleanup_failure(failure, cleanup_error)
                 if cleanup_cancellation is not None:
-                    failure.add_note("additional Reachy turn cleanup cancellation")
+                    _add_cleanup_note(failure, "additional Reachy turn cleanup cancellation")
             elif cleanup_cancellation is not None:
                 _attach_turn_cleanup_failure(cleanup_cancellation, cleanup_error)
                 failure = cleanup_cancellation
             elif cleanup_error is not None:
                 failure = cleanup_error
         if failure is not None:
             raise failure from None
         if type(outcome) is not PttSessionOutcome:
             raise ReachyTalkError
         return outcome
 
 
+def _add_cleanup_note(error: BaseException, note: str) -> None:
+    """Diagnostics must never replace a failure or interrupt remaining cleanup."""
+    with suppress(BaseException):
+        BaseException.add_note(error, note)
+
+
+async def _close_live_voice_execution(
+    live_voice: ReachyLiveVoiceTurn | None,
+    outcome: PttSessionOutcome | None,
+    failure: BaseException | None,
+) -> tuple[PttSessionOutcome | None, BaseException | None]:
+    if live_voice is None or live_voice.execution is None:
+        return outcome, failure
+    close_failure: BaseException | None
+    try:
+        report = await live_voice.execution.close_execution()
+    except BaseException as error:
+        close_failure = error
+    else:
+        if report.seal_requested and outcome is PttSessionOutcome.COMPLETED:
+            outcome = PttSessionOutcome.CANCELLED
+        close_failure = report.cancellation if report.cancellation is not None else report.error
+    if close_failure is not None:
+        if failure is None:
+            failure = close_failure
+        else:
+            _add_cleanup_note(failure, "additional PTT execution close failure")
+    return outcome, failure
+
+
 async def _run_turn_cleanup_uninterrupted(
     *,
     live_voice: ReachyLiveVoiceTurn | None,
     outcome: PttSessionOutcome | None,
     bridge: SshPttBridge | None,
     safety_binding: AbstractAsyncContextManager[None] | None,
     safety_binding_entered: bool,
 ) -> tuple[BaseException | None, asyncio.CancelledError | None]:
     coroutine = _cleanup_turn(
         live_voice=live_voice,
@@ -482,21 +519,21 @@ async def _run_turn_cleanup_uninterrupted(
         safety_binding=safety_binding,
         safety_binding_entered=safety_binding_entered,
     )
     creation_error: BaseException | None = None
     try:
         cleanup = asyncio.create_task(coroutine, name="reachy-ptt-turn-cleanup")
     except BaseException as error:
         coroutine.close()
         if isinstance(error, Exception):
             creation_error = ReachyTalkError()
-            creation_error.add_note("Reachy turn cleanup task creation failure")
+            _add_cleanup_note(creation_error, "Reachy turn cleanup task creation failure")
         else:
             creation_error = error
         fallback = _cleanup_turn(
             live_voice=live_voice,
             outcome=outcome,
             bridge=bridge,
             safety_binding=safety_binding,
             safety_binding_entered=safety_binding_entered,
         )
         try:
@@ -506,21 +543,21 @@ async def _run_turn_cleanup_uninterrupted(
                 name="reachy-ptt-turn-cleanup",
             )
         except BaseException as fallback_error:
             fallback.close()
             if isinstance(creation_error, Exception) and not isinstance(
                 fallback_error,
                 Exception,
             ):
                 return fallback_error, None
             if isinstance(creation_error, Exception):
-                creation_error.add_note("additional Reachy cleanup owner failure")
+                _add_cleanup_note(creation_error, "additional Reachy cleanup owner failure")
             return creation_error, None
 
     cancellation: asyncio.CancelledError | None = None
     while not cleanup.done():
         try:
             await asyncio.shield(cleanup)
         except asyncio.CancelledError as error:
             if cancellation is None:
                 cancellation = error
         except BaseException:
@@ -544,77 +581,77 @@ async def _cleanup_turn(
     safety_binding_entered: bool,
 ) -> BaseException | None:
     primary: BaseException | None = None
     if live_voice is not None:
         try:
             await live_voice.finalize(outcome)
         except asyncio.CancelledError as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional live provider cleanup cancellation")
+                _add_cleanup_note(primary, "additional live provider cleanup cancellation")
         except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
             if primary is None:
                 primary = ReachyTalkError()
             else:
-                primary.add_note("additional live provider cleanup failure")
+                _add_cleanup_note(primary, "additional live provider cleanup failure")
         except BaseException as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional live provider cleanup failure")
+                _add_cleanup_note(primary, "additional live provider cleanup failure")
     if bridge is not None:
         try:
             await bridge.close()
         except asyncio.CancelledError as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional Reachy SSH cleanup cancellation")
+                _add_cleanup_note(primary, "additional Reachy SSH cleanup cancellation")
         except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
             if primary is None:
                 primary = ReachyTalkError()
             else:
-                primary.add_note("additional Reachy SSH cleanup failure")
+                _add_cleanup_note(primary, "additional Reachy SSH cleanup failure")
         except BaseException as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional Reachy SSH cleanup failure")
+                _add_cleanup_note(primary, "additional Reachy SSH cleanup failure")
     if safety_binding_entered and safety_binding is not None:
         try:
             await safety_binding.__aexit__(None, None, None)
         except asyncio.CancelledError as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional live PTT safety release cancellation")
+                _add_cleanup_note(primary, "additional live PTT safety release cancellation")
         except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
             if primary is None:
                 primary = ReachyTalkError()
             else:
-                primary.add_note("additional live PTT safety release failure")
+                _add_cleanup_note(primary, "additional live PTT safety release failure")
         except BaseException as error:
             if primary is None:
                 primary = error
             else:
-                primary.add_note("additional live PTT safety release failure")
+                _add_cleanup_note(primary, "additional live PTT safety release failure")
     return primary
 
 
 def _attach_turn_cleanup_failure(
     primary: BaseException,
     cleanup_error: BaseException | None,
 ) -> None:
     if cleanup_error is None:
         return
-    primary.add_note("additional Reachy turn cleanup failure")
+    _add_cleanup_note(primary, "additional Reachy turn cleanup failure")
 
 
 def _run_operation_id(
     commissioning_id: UUID,
     state_generation: int,
     turn_id: UUID,
 ) -> UUID:
     return uuid5(
         _RUN_OPERATION_NAMESPACE,
         (f"tuntun.reachy-a05.run-ptt.v1:{commissioning_id}:{state_generation}:{turn_id}"),

## apps/core/src/tuntun_core/services/poc/live_voice_turn.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/live_voice_turn.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/live_voice_turn.py
index ebfe9e7..cbd62d7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/live_voice_turn.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/live_voice_turn.py
@@ -22,20 +22,21 @@ from tuntun_contracts.provider import (
     RouteAuthorization,
     RouteConsumption,
     SanitizedProviderRequest,
 )
 from tuntun_contracts.speech import (
     AudioFormat,
     AuthorizedTranscriptionRequest,
     SpeechChunk,
     TranscriptResult,
 )
+from tuntun_core.services.privacy.operation_lifetime import OperationAttachments
 from tuntun_core.services.providers.attempts import RetryPolicy
 from tuntun_core.services.providers.output_pipeline import (
     OutputContext,
     OutputPipeline,
     ValidatedAssistantOutput,
 )
 
 from .deadlines import (
     DeadlineCleanupIncomplete,
     DeadlineGuard,
@@ -151,20 +152,21 @@ class LiveCloudVoiceTurnPipeline:
         *,
         stt: SpeechToTextPort,
         llm: LanguageModelPort,
         attempt_factory: LiveVoiceAttemptFactory,
         attempt_runner: LiveAttemptExecutor,
         output_pipeline: OutputPipeline,
         output_context: OutputContext,
         converter: AudioConverterPort,
         tts_source_format: AudioFormat,
         clock: MonotonicClock,
+        operation_attachments: OperationAttachments | None = None,
     ) -> None:
         if (
             not isinstance(stt, SpeechToTextPort)
             or not isinstance(llm, LanguageModelPort)
             or not isinstance(attempt_factory, LiveVoiceAttemptFactory)
             or not isinstance(attempt_runner, LiveAttemptExecutor)
             or type(output_pipeline) is not OutputPipeline
             or type(output_context) is not OutputContext
             or not isinstance(converter, AudioConverterPort)
             or not _is_canonical_audio_format(tts_source_format)
@@ -172,21 +174,21 @@ class LiveCloudVoiceTurnPipeline:
         ):
             raise ValueError("invalid-live-cloud-voice-turn-pipeline")
         self._stt = stt
         self._llm = llm
         self._attempt_factory = attempt_factory
         self._attempt_runner = attempt_runner
         self._output_pipeline = output_pipeline
         self._output_context = output_context
         self._converter = converter
         self._tts_source_format = tts_source_format
-        self._deadlines = DeadlineGuard(clock)
+        self._deadlines = DeadlineGuard(clock, operation_attachments=operation_attachments)
 
     @property
     def clock(self) -> MonotonicClock:
         return self._deadlines.clock
 
     async def observe_quarantine(self, *, deadline: float) -> bool:
         try:
             return await self._deadlines.observe_quarantine(deadline=deadline)
         except BaseException as error:
             self = cast(LiveCloudVoiceTurnPipeline, None)

## apps/core/src/tuntun_core/bootstrap/live_voice.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/bootstrap/live_voice.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/live_voice.py
index a8d91fc..324b458 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/bootstrap/live_voice.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/live_voice.py
@@ -1,23 +1,25 @@
 """Fail-closed production composition helpers for supervised live voice."""
 
 from __future__ import annotations
 
 import asyncio
-from collections.abc import Awaitable
+from collections.abc import Awaitable, Callable
 from dataclasses import dataclass
 from datetime import datetime
 from typing import Any, cast
 from uuid import UUID
 
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.services.privacy.operation_lifetime import TurnBinding
 from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
+from tuntun_core.services.sessions.turn_coordinator import PttCleanupRegistration
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
 
 _OPEN_FAILURE_REASON = "workflow_cancelled"
 _TURN_FAILURE_REASON = "workflow_cancelled"
 _MAX_CONTEXT_TURNS = 50
 
 
 @dataclass(frozen=True, slots=True)
 class GuestVoiceContextAdmission:
@@ -159,20 +161,37 @@ class SqlGuestVoiceSessions:
                 await self._cleanup_failed_open(turn_id, owns_durable=self._durable_active)
                 raise error
             except Exception:
                 await self._cleanup_failed_open(turn_id, owns_durable=self._durable_active)
                 raise PermissionError("live_voice_session_persistence_required") from None
             self._opened_once = True
             self._pending_insert_timestamp = None
             self._durable_active = True
             return admission
 
+    def register_ptt_cleanup(
+        self, binding: TurnBinding, request: Callable[[float], None]
+    ) -> PttCleanupRegistration:
+        active = self._manager.active
+        if (
+            self._terminal
+            or not self._opened_once
+            or not self._durable_active
+            or self._lock.locked()
+            or active is None
+            or active.turn_id != self._active_turn_id
+            or active.household_id != self._household_id
+            or active.context_session_id != self._context_session_id
+        ):
+            raise PermissionError("live_voice_ptt_cleanup_scope")
+        return self._manager.register_ptt_cleanup(binding, request)
+
     async def finish(self, turn_id: UUID) -> bool:
         _require_uuid(turn_id, "live_voice_turn_invalid")
         async with self._lock:
             if self._terminal or not self._durable_active:
                 return False
             if not self._owns_active_turn(turn_id):
                 return False
             try:
                 result = await _observe_to_completion(self._manager.finish(turn_id))
             except BaseException as error:

## tests/unit/poc/test_openai_poc_voice.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_openai_poc_voice.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_openai_poc_voice.py
index 3c4b690..4936ed0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/unit/poc/test_openai_poc_voice.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_openai_poc_voice.py
@@ -1,15 +1,17 @@
 from __future__ import annotations
 
 import asyncio
 import gc
+from contextlib import asynccontextmanager, suppress
 from datetime import UTC, datetime
+from pathlib import Path
 from types import SimpleNamespace
 from typing import cast
 from uuid import UUID, uuid4
 from weakref import ref
 
 import pytest
 import tuntun_core.adapters.openai.poc_voice as poc_voice
 import tuntun_core.adapters.reachy.production_ptt as production_ptt
 from tuntun_contracts.base import Sensitivity
 from tuntun_contracts.poc.framing import PttErrorReason, PttSafetyReceipt, PttSessionOutcome
@@ -20,40 +22,48 @@ from tuntun_core.adapters.openai.poc_voice import (
     OpenAITurnTransport,
     run_live_cloud_simulated_turn,
 )
 from tuntun_core.adapters.openai.sol import OpenAISol
 from tuntun_core.adapters.openai.transcribe import OpenAITranscriber
 from tuntun_core.adapters.openai.tts import OpenAITTS
 from tuntun_core.adapters.reachy.production_ptt import ReachyLiveVoiceTurn
 from tuntun_core.services.poc.live_voice_turn import LiveCloudVoiceTurnPipeline
 from tuntun_core.services.poc.production_live_attempts import LiveVoicePolicySnapshot
 from tuntun_core.services.poc.production_tts import ProductionTtsSegmentFactory
-from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
+from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    PrivacyOperationTracker,
+)
 from tuntun_core.services.providers.attempts import AttemptRunner, TransientProviderError
 from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
 from tuntun_core.services.providers.output_pipeline import (
     BoundedSentenceSegmenter,
     OutputPipeline,
 )
 from tuntun_core.services.providers.redactor import Redactor
 from tuntun_core.services.resilience import (
     ProductionResilienceRuntime,
     ProviderCircuitKey,
     build_production_resilience_runtime,
 )
 from tuntun_core.services.sessions.manager import SessionManager
 from tuntun_core.services.sessions.turn_coordinator import (
     CoordinatorState,
     SafetyBlockedError,
     TurnCoordinator,
 )
 
+from tests.fixtures.reachy_a05_commissioning import private_repository, publish_state_with_status
+from tests.integration.test_native_session_admission import _authority
+from tests.integration.test_turn_cancellation import _BudgetFake, _ReachyFake
+
 HOUSEHOLD_ID = UUID(int=401)
 SUBJECT_ID = UUID(int=402)
 SESSION_ID = UUID(int=403)
 TURN_ID = UUID(int=404)
 NOW = datetime(2026, 9, 9, 9, tzinfo=UTC)
 ROOT = b"v" * 32
 KEY_ID = "phase1-openai-live-v1"
 
 
 class _MonotonicClock:
@@ -110,20 +120,57 @@ class _Sessions:
 class _Client:
     def __init__(self, events: list[str]) -> None:
         self.events = events
         self.close_calls = 0
 
     async def close(self) -> None:
         self.events.append("client.close")
         self.close_calls += 1
 
 
+class _TrackedSessions(SessionManager):
+    def __init__(self, coordinator: TurnCoordinator, events: list[str]) -> None:
+        super().__init__(coordinator)
+        self.events = events
+        self.finished: list[UUID] = []
+        self.cancelled: list[tuple[UUID, str]] = []
+
+    async def open(self, *args: object, **kwargs: object) -> object:
+        self.events.append("session.open")
+        return await super().open(*args, **kwargs)
+
+    async def finish(self, turn_id: UUID) -> bool:
+        self.events.append("session.finish")
+        self.finished.append(turn_id)
+        return await super().finish(turn_id)
+
+    async def cancel(self, turn_id: UUID, reason: str) -> None:
+        self.events.append("session.cancel")
+        self.cancelled.append((turn_id, reason))
+        await super().cancel(turn_id, reason)
+
+
+def _tracked_sessions(events: list[str], *, native: bool = False):
+    authority = _authority() if native else None
+    tracker = PrivacyOperationTracker(authority)
+    budget, reachy = _BudgetFake(), _ReachyFake()
+    coordinator = TurnCoordinator(
+        budget,
+        reachy,
+        _CoordinatorClock(),
+        privacy_authority=authority,
+        operations=tracker,
+        tracked_join_timeout=0.05,
+    )
+    return tracker, _TrackedSessions(coordinator, events), coordinator, budget, reachy
+
+
 class _Gateway:
     async def send(self, *_args: object, **_kwargs: object) -> object:
         raise AssertionError
 
     def open_stream(self, *_args: object, **_kwargs: object) -> object:
         raise AssertionError
 
 
 class _Authority:
     async def authorize(self, *_args: object, **_kwargs: object) -> object:
@@ -856,29 +903,28 @@ def test_live_factory_requires_exact_resilience_runtime() -> None:
         _live_factory(
             sessions=_Sessions([]),
             client_factory=lambda: _Client([]),
             resilience=object(),  # type: ignore[arg-type]
         )
 
 
 @pytest.mark.asyncio
 async def test_live_factory_composes_exact_production_pipeline_after_session_admission() -> None:
     events: list[str] = []
-    sessions = _Sessions(events)
+    operations, sessions, _, _, _ = _tracked_sessions(events)
     client = _Client(events)
 
     def build_client() -> _Client:
         events.append("client.open")
         return client
 
     resilience = _resilience()
-    operations = PrivacyOperationTracker(None)
     lease = await _live_factory(
         sessions=sessions,
         client_factory=build_client,
         resilience=resilience,
         operations=operations,
     ).open(turn_id=TURN_ID, clock=_MonotonicClock())
 
     assert events == ["session.open", "client.open"]
     assert type(lease.pipeline) is LiveCloudVoiceTurnPipeline
     assert type(lease.pipeline._stt) is OpenAITranscriber
@@ -897,33 +943,738 @@ async def test_live_factory_composes_exact_production_pipeline_after_session_adm
     assert (
         lease.pipeline._stt._provider_circuit_breaker
         is resilience.provider_circuit_breakers[stt_key]
     )
     assert lease.pipeline._attempt_runner._provider_circuit_breakers == {
         reasoning_key: resilience.provider_circuit_breakers[reasoning_key],
         tts_key: resilience.provider_circuit_breakers[tts_key],
     }
     assert stt_key not in lease.pipeline._attempt_runner._provider_circuit_breakers
 
+    assert lease.execution is not None
+    assert lease.pipeline._deadlines._operation_attachments is lease.execution.attachments
+    await lease.execution.close_execution()
     await lease.finalize(PttSessionOutcome.COMPLETED)
 
     assert events == [
         "session.open",
         "client.open",
         "client.close",
         "session.finish",
     ]
     assert client.close_calls == 1
     assert sessions.finished == [TURN_ID]
     assert sessions.cancelled == []
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("native", (False, True))
+async def test_tracked_factory_owns_allocation_and_final_transport_close(native: bool) -> None:
+    events: list[str] = []
+    tracker, sessions, coordinator, budget, _ = _tracked_sessions(events, native=native)
+    started, release = asyncio.Event(), asyncio.Event()
+    opened = asyncio.Event()
+    close_reports = []
+    turns = []
+
+    class Client(_Client):
+        async def close(self) -> None:
+            started.set()
+            await release.wait()
+            await super().close()
+
+    client = Client(events)
+
+    def build_client() -> Client:
+        binding = tracker.require_active_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID)
+        with pytest.raises(RuntimeError, match="operation_self_join"):
+            tracker.require_not_joining(binding, asyncio.current_task())
+        return client
+
+    async def owner() -> None:
+        turn = await _live_factory(
+            sessions=sessions,
+            client_factory=build_client,
+            operations=tracker,
+        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+        turns.append(turn)
+        assert turn.execution is not None
+        assert turn.pipeline._deadlines._operation_attachments is turn.execution.attachments
+        turn.execution.begin_execution()
+        opened.set()
+        close_reports.append(await turn.execution.close_execution())
+
+    work = asyncio.create_task(owner())
+    opened_wait = asyncio.create_task(opened.wait())
+    completion = None
+    try:
+        async with asyncio.timeout(2):
+            await asyncio.wait({work, opened_wait}, return_when=asyncio.FIRST_COMPLETED)
+            if work.done():
+                await work
+            await started.wait()
+        completion = asyncio.create_task(sessions.cancel(TURN_ID, "privacy"))
+        for _ in range(100):
+            if coordinator.state is CoordinatorState.CANCELLING:
+                break
+            await asyncio.sleep(0)
+        assert coordinator.state is CoordinatorState.CANCELLING
+        assert not completion.done() and not work.done()
+        assert not budget.reconciliations
+        release.set()
+        await work
+        await completion
+        report = close_reports[0]
+        assert report.complete and report.seal_requested
+        assert report.error is None and report.cancellation is None
+        await asyncio.create_task(turns[0].finalize(PttSessionOutcome.COMPLETED))
+        assert client.close_calls == 1
+        assert sessions.finished == []
+        assert coordinator.state is CoordinatorState.IDLE
+    finally:
+        release.set()
+        opened_wait.cancel()
+        await asyncio.gather(
+            work,
+            opened_wait,
+            *(() if completion is None else (completion,)),
+            return_exceptions=True,
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("stage", ("client", "wrap", "pipeline"))
+async def test_tracked_factory_failure_exits_body_before_session_cleanup(
+    stage: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    client = _Client(events)
+
+    def build_client() -> object:
+        binding = tracker.require_active_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID)
+        with pytest.raises(RuntimeError, match="operation_self_join"):
+            tracker.require_not_joining(binding, asyncio.current_task())
+        if stage == "client":
+            raise LookupError("construction")
+        return object() if stage == "wrap" else client
+
+    if stage == "pipeline":
+
+        def reject_pipeline(**kwargs: object) -> object:
+            raise LookupError("composition")
+
+        monkeypatch.setattr(poc_voice, "LiveCloudVoiceTurnPipeline", reject_pipeline)
+    with pytest.raises((LookupError, TypeError)):
+        await _live_factory(
+            sessions=sessions, client_factory=build_client, operations=tracker
+        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+    assert not tracker._entries
+    assert sessions.cancelled == [(TURN_ID, "live_cloud_open_failed")]
+    if stage == "wrap":
+        assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    else:
+        assert tracker._fault is None
+        assert coordinator.state is CoordinatorState.IDLE
+    assert client.close_calls == (1 if stage == "pipeline" else 0)
+
+
+@pytest.mark.asyncio
+async def test_tracked_factory_return_cannot_lose_its_execution_owner(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    tracker, sessions, coordinator, _, _ = _tracked_sessions([])
+    faulted = asyncio.Event()
+    original_fault = tracker.coverage_failed
+
+    def observe_fault(*, code: CoverageFaultCode) -> None:
+        original_fault(code=code)
+        faulted.set()
+
+    monkeypatch.setattr(tracker, "coverage_failed", observe_fault)
+    client = _Client([])
+
+    async def abandon() -> ReachyLiveVoiceTurn:
+        return await _live_factory(
+            sessions=sessions, client_factory=lambda: client, operations=tracker
+        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+
+    task = asyncio.create_task(abandon())
+    turn = await task
+    assert turn.execution is not None
+    async with asyncio.timeout(2):
+        await faulted.wait()
+    assert tracker._fault is CoverageFaultCode.OWNER_EXIT_WITH_OPEN_BODY
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(TURN_ID, "abandoned")
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    await turn.provider_cancellation.close_active_transport(turn_id=TURN_ID)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("runner", ("production", "simulated"))
+@pytest.mark.parametrize(
+    "stage", ("success", "clock", "constructor", "phase_close", "sealed", "provider_failed")
+)
+async def test_actual_callers_own_phase_and_always_finish_remaining_cleanup(
+    runner: str,
+    stage: str,
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    client = _Client(events)
+    actual_factory = _live_factory(
+        sessions=sessions, client_factory=lambda: client, operations=tracker
+    )
+    turns = []
+    cancellations = []
+    owner = asyncio.current_task()
+    original_begin = PttExecutionPhase.begin_execution
+    original_close = PttExecutionPhase.close_execution
+
+    def begin(phase: PttExecutionPhase) -> None:
+        assert asyncio.current_task() is owner
+        events.append("phase.begin")
+        original_begin(phase)
+
+    async def close(phase: PttExecutionPhase):
+        assert asyncio.current_task() is owner
+        assert "phase.begin" in events
+        report = await original_close(phase)
+        events.append("phase.closed")
+        if stage == "phase_close":
+            raise RuntimeError("phase-close-failed")
+        return report
+
+    monkeypatch.setattr(PttExecutionPhase, "begin_execution", begin)
+    monkeypatch.setattr(PttExecutionPhase, "close_execution", close)
+
+    class Factory:
+        @asynccontextmanager
+        async def bind_live_ptt_bridge(self, **kwargs: object):
+            try:
+                yield
+            finally:
+                events.append("safety.release")
+
+        async def open(self, *, turn_id: UUID, clock: object) -> ReachyLiveVoiceTurn:
+            turn = await actual_factory.open(turn_id=turn_id, clock=clock)
+            turns.append(turn)
+            if stage == "clock":
+                turn.pipeline._deadlines._clock = _MonotonicClock()
+            return turn
+
+    class Bridge:
+        async def send(self, message: object) -> None:
+            raise AssertionError("stub run must not use bridge")
+
+        async def receive(self) -> object:
+            raise AssertionError("stub run must not use bridge")
+
+        async def close(self) -> None:
+            events.append("bridge.close")
+
+    async def connect(*args: object, **kwargs: object) -> Bridge:
+        return Bridge()
+
+    supervisor_class = poc_voice.CorePttSessionSupervisor
+
+    class Supervisor(supervisor_class):
+        def __init__(self, **kwargs: object) -> None:
+            assert "phase.begin" in events
+            execution = kwargs.get("execution")
+            assert execution is turns[0].execution
+            super().__init__(**kwargs)
+            assert self._deadlines._operation_attachments is execution.attachments
+            assert turns[0].pipeline._deadlines._operation_attachments is execution.attachments
+            if stage == "constructor":
+                raise RuntimeError("constructor-failed")
+
+        async def run(self, turn_id: UUID) -> PttSessionOutcome:
+            if stage == "sealed":
+                cancellation = asyncio.create_task(sessions.cancel(turn_id, "privacy"))
+                cancellations.append(cancellation)
+                while coordinator.state is not CoordinatorState.CANCELLING:
+                    await asyncio.sleep(0)
+            return (
+                PttSessionOutcome.PROVIDER_FAILED
+                if stage == "provider_failed"
+                else PttSessionOutcome.COMPLETED
+            )
+
+    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
+    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
+    if runner == "production":
+        repository = private_repository(tmp_path)
+        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
+        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
+    else:
+        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
+    try:
+        if stage in ("success", "sealed", "provider_failed"):
+            result = await operation
+            expected = {
+                "success": PttSessionOutcome.COMPLETED,
+                "sealed": PttSessionOutcome.CANCELLED,
+                "provider_failed": PttSessionOutcome.PROVIDER_FAILED,
+            }
+            assert result is expected[stage]
+        else:
+            with pytest.raises(
+                (production_ptt.ReachyTalkError, LiveCloudSimulatedTurnError, RuntimeError)
+            ):
+                await operation
+        assert client.close_calls == 1
+        assert "phase.closed" in events
+        assert events.index("client.close") < events.index("phase.closed")
+        assert (
+            events.index("phase.closed")
+            < events.index("session.finish" if stage == "success" else "session.cancel")
+            or stage == "sealed"
+        )
+        if not (runner == "simulated" and stage == "clock"):
+            assert "bridge.close" in events
+        if runner == "production":
+            assert events[-1] == "safety.release"
+        assert coordinator.state is CoordinatorState.IDLE
+        assert tracker._fault is None
+    finally:
+        if turns and turns[0].execution is not None:
+            await original_close(turns[0].execution)
+        await asyncio.gather(*cancellations, return_exceptions=True)
+        if sessions.active is not None:
+            await sessions.cancel(sessions.active.turn_id, "test_cleanup")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("entry", ("factory_failure", "production", "simulated"))
+async def test_actual_execution_close_survives_repeated_caller_cancellation(
+    entry: str,
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    entered, release = asyncio.Event(), asyncio.Event()
+    reports = []
+    original_close = PttExecutionPhase.close_execution
+
+    async def observe_close(phase: PttExecutionPhase):
+        report = await original_close(phase)
+        reports.append(report)
+        return report
+
+    monkeypatch.setattr(PttExecutionPhase, "close_execution", observe_close)
+
+    class Client(_Client):
+        async def close(self) -> None:
+            entered.set()
+            await release.wait()
+            await super().close()
+
+    client = Client(events)
+    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
+
+    class Factory:
+        @asynccontextmanager
+        async def bind_live_ptt_bridge(self, **kwargs: object):
+            try:
+                yield
+            finally:
+                events.append("safety.release")
+
+        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
+            return await actual.open(**kwargs)
+
+    class Bridge:
+        async def close(self) -> None:
+            events.append("bridge.close")
+
+    async def connect(*args: object, **kwargs: object) -> Bridge:
+        return Bridge()
+
+    class Supervisor:
+        def __init__(self, **kwargs: object) -> None:
+            assert kwargs["execution"] is not None
+
+        async def run(self, turn_id: UUID) -> PttSessionOutcome:
+            return PttSessionOutcome.COMPLETED
+
+    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
+    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
+    original_failure = LookupError("factory-composition-failed")
+    if entry == "factory_failure":
+
+        def reject_pipeline(**kwargs: object) -> object:
+            raise original_failure
+
+        monkeypatch.setattr(poc_voice, "LiveCloudVoiceTurnPipeline", reject_pipeline)
+        operation = actual.open(turn_id=TURN_ID, clock=_MonotonicClock())
+    elif entry == "production":
+        repository = private_repository(tmp_path)
+        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
+        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
+    else:
+        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
+    task = asyncio.create_task(operation)
+    try:
+        async with asyncio.timeout(2):
+            await entered.wait()
+        task.cancel("first-close-cancellation")
+        await asyncio.sleep(0)
+        task.cancel("second-close-cancellation")
+        await asyncio.sleep(0)
+        assert not task.done()
+        assert sessions.active is not None
+        assert client.close_calls == 0
+        release.set()
+        if entry == "factory_failure":
+            with pytest.raises(LookupError) as caught:
+                await task
+            assert caught.value is original_failure
+        else:
+            with pytest.raises(asyncio.CancelledError) as caught_cancel:
+                await task
+            assert caught_cancel.value is reports[0].cancellation
+            assert caught_cancel.value.args == ("first-close-cancellation",)
+        assert reports[0].complete
+        assert client.close_calls == 1
+        assert sessions.active is None
+        assert coordinator.state is CoordinatorState.IDLE
+        assert tracker._fault is None
+        if entry != "factory_failure":
+            assert "bridge.close" in events
+        if entry == "production":
+            assert events[-1] == "safety.release"
+    finally:
+        release.set()
+        await asyncio.gather(task, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+async def test_live_simulated_bridge_spawn_failure_closes_started_execution(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    client = _Client(events)
+    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
+    turns = []
+
+    class Factory:
+        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
+            turn = await actual.open(**kwargs)
+            turns.append(turn)
+            return turn
+
+    async def reject_spawn(**kwargs: object) -> object:
+        assert turns[0].execution._state.value == "running"
+        raise OSError("synthetic-spawn-failed")
+
+    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", reject_spawn)
+    with pytest.raises(LiveCloudSimulatedTurnError):
+        await run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
+    assert turns[0].execution.require_closed().complete
+    assert client.close_calls == 1
+    assert coordinator.state is CoordinatorState.IDLE
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("runner", ("production", "simulated"))
+@pytest.mark.parametrize("close_kind", ("report", "raised"))
+async def test_caller_note_hook_failure_never_skips_remaining_cleanup(
+    runner: str,
+    close_kind: str,
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    class NoteRejectingFailure(BaseException):
+        def add_note(self, note: str) -> None:
+            raise AssertionError("diagnostic-hook-must-not-control-cleanup")
+
+    primary = NoteRejectingFailure("operation-primary")
+    secondary = NoteRejectingFailure("close-secondary")
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    original_close = PttExecutionPhase.close_execution
+    owner = asyncio.current_task()
+
+    class Client(_Client):
+        async def close(self) -> None:
+            await super().close()
+            if close_kind == "report":
+                raise secondary
+
+    async def close(phase: PttExecutionPhase):
+        assert asyncio.current_task() is owner
+        report = await original_close(phase)
+        events.append("phase.closed")
+        if close_kind == "raised":
+            raise secondary
+        return report
+
+    monkeypatch.setattr(PttExecutionPhase, "close_execution", close)
+    client = Client(events)
+    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
+    turns = []
+
+    class SafetyBinding:
+        async def __aenter__(self) -> None:
+            pass
+
+        async def __aexit__(self, *args: object) -> None:
+            events.append("safety.release")
+            raise RuntimeError("safety-release-secondary")
+
+    class Factory:
+        def bind_live_ptt_bridge(self, **kwargs: object) -> SafetyBinding:
+            return SafetyBinding()
+
+        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
+            turn = await actual.open(**kwargs)
+            turns.append(turn)
+            return turn
+
+    class Bridge:
+        async def close(self) -> None:
+            events.append("bridge.close")
+            raise RuntimeError("bridge-close-secondary")
+
+    async def connect(*args: object, **kwargs: object) -> Bridge:
+        return Bridge()
+
+    class Supervisor:
+        def __init__(self, **kwargs: object) -> None:
+            assert kwargs["execution"] is turns[0].execution
+
+        async def run(self, turn_id: UUID) -> PttSessionOutcome:
+            raise primary
+
+    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
+    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
+    if runner == "production":
+        repository = private_repository(tmp_path)
+        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
+        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
+    else:
+        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
+    try:
+        with pytest.raises(NoteRejectingFailure) as caught:
+            await operation
+        assert caught.value is primary
+        assert events.index("phase.closed") < events.index("session.cancel")
+        assert events.index("session.cancel") < events.index("bridge.close")
+        if runner == "production":
+            assert events[-1] == "safety.release"
+        assert client.close_calls == 1
+        assert coordinator.state is (
+            CoordinatorState.SAFETY_BLOCKED if close_kind == "report" else CoordinatorState.IDLE
+        )
+    finally:
+        if turns:
+            await original_close(turns[0].execution)
+        if coordinator.state is CoordinatorState.ACTIVE:
+            with suppress(SafetyBlockedError):
+                await sessions.cancel(sessions.active.turn_id, "test_cleanup")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("close_kind", ("report", "raised", "legacy"))
+async def test_factory_note_hook_failure_never_skips_session_cleanup(
+    close_kind: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    class NoteRejectingFailure(BaseException):
+        def add_note(self, note: str) -> None:
+            raise AssertionError("diagnostic-hook-must-not-control-cleanup")
+
+    primary = NoteRejectingFailure("factory-primary")
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    original_close = PttExecutionPhase.close_execution
+
+    class Client(_Client):
+        async def close(self) -> None:
+            await super().close()
+            if close_kind != "raised":
+                raise RuntimeError("transport-close-secondary")
+
+    async def close(phase: PttExecutionPhase):
+        report = await original_close(phase)
+        if close_kind == "raised":
+            raise RuntimeError("phase-close-secondary")
+        return report
+
+    def reject_pipeline(**kwargs: object) -> object:
+        raise primary
+
+    monkeypatch.setattr(PttExecutionPhase, "close_execution", close)
+    monkeypatch.setattr(poc_voice, "LiveCloudVoiceTurnPipeline", reject_pipeline)
+    client = Client(events)
+    try:
+        with pytest.raises(NoteRejectingFailure) as caught:
+            await _live_factory(
+                sessions=sessions,
+                client_factory=lambda: client,
+                operations=None if close_kind == "legacy" else tracker,
+            ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+        assert caught.value is primary
+        assert events == ["session.open", "client.close", "session.cancel"]
+        assert client.close_calls == 1
+        assert not tracker._entries
+    finally:
+        if coordinator.state is CoordinatorState.ACTIVE:
+            with suppress(SafetyBlockedError):
+                await sessions.cancel(TURN_ID, "test_cleanup")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("runner", ("production", "simulated"))
+@pytest.mark.parametrize("raises_bool", (False, True))
+async def test_actual_caller_never_truth_tests_close_cancellation(
+    runner: str,
+    raises_bool: bool,
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    bool_calls: list[bool] = []
+
+    class UntrustedCancellation(asyncio.CancelledError):
+        def __bool__(self) -> bool:
+            bool_calls.append(True)
+            if raises_bool:
+                raise AssertionError("cancellation-truthiness-must-not-run")
+            return False
+
+    cancellation = UntrustedCancellation("close-task-creation-cancelled")
+    events: list[str] = []
+    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
+    client = _Client(events)
+    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+    rejected_coroutines = []
+    turns = []
+
+    def reject_close_owner(loop: object, coroutine: object, **kwargs: object):
+        asyncio.get_running_loop().set_task_factory(original_factory)
+        rejected_coroutines.append(coroutine)
+        raise cancellation
+
+    class Factory:
+        @asynccontextmanager
+        async def bind_live_ptt_bridge(self, **kwargs: object):
+            try:
+                yield
+            finally:
+                events.append("safety.release")
+
+        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
+            turn = await actual.open(**kwargs)
+            turns.append(turn)
+            return turn
+
+    class Bridge:
+        async def close(self) -> None:
+            events.append("bridge.close")
+
+    async def connect(*args: object, **kwargs: object) -> Bridge:
+        return Bridge()
+
+    class Supervisor:
+        def __init__(self, **kwargs: object) -> None:
+            assert kwargs["execution"] is turns[0].execution
+
+        async def run(self, turn_id: UUID) -> PttSessionOutcome:
+            loop.set_task_factory(reject_close_owner)
+            return PttSessionOutcome.COMPLETED
+
+    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
+    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
+    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
+    if runner == "production":
+        repository = private_repository(tmp_path)
+        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
+        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
+    else:
+        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
+    try:
+        with pytest.raises(UntrustedCancellation) as caught:
+            await operation
+        assert caught.value is cancellation
+        assert bool_calls == []
+        assert len(rejected_coroutines) == 1
+        assert rejected_coroutines[0].cr_frame is None
+        assert client.close_calls == 1
+        assert sessions.active is None and coordinator.state is CoordinatorState.IDLE
+        assert events[-1] == ("safety.release" if runner == "production" else "bridge.close")
+    finally:
+        loop.set_task_factory(original_factory)
+        if turns:
+            await turns[0].execution.close_execution()
+        if sessions.active is not None:
+            await sessions.cancel(sessions.active.turn_id, "test_cleanup")
+
+
+@pytest.mark.asyncio
+async def test_tracked_finalizer_requires_closed_and_retries_session_without_reclosing_transport(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    tracker, sessions, coordinator, _, _ = _tracked_sessions([])
+    client = _Client([])
+    turn = await _live_factory(
+        sessions=sessions,
+        client_factory=lambda: client,
+        operations=tracker,
+    ).open(turn_id=TURN_ID, clock=_MonotonicClock())
+    assert turn.execution is not None
+    try:
+        with pytest.raises(RuntimeError, match="ptt_execution_not_closed"):
+            await asyncio.create_task(turn.finalize(PttSessionOutcome.COMPLETED))
+        assert client.close_calls == 0
+        assert coordinator.state is CoordinatorState.ACTIVE
+        await turn.execution.close_execution()
+        original_finish = sessions.finish
+        calls = 0
+
+        async def fail_first_finish(turn_id: UUID) -> bool:
+            nonlocal calls
+            calls += 1
+            if calls == 1:
+                raise RuntimeError("retry-session-finalization")
+            return await original_finish(turn_id)
+
+        monkeypatch.setattr(sessions, "finish", fail_first_finish)
+        with pytest.raises(RuntimeError, match="retry-session-finalization"):
+            await asyncio.create_task(turn.finalize(PttSessionOutcome.COMPLETED))
+        await asyncio.create_task(turn.finalize(PttSessionOutcome.COMPLETED))
+        assert calls == 2
+        assert client.close_calls == 1
+        assert coordinator.state is CoordinatorState.IDLE
+        assert tracker._fault is None
+    finally:
+        await turn.execution.close_execution()
+        if sessions.active is not None:
+            await sessions.cancel(TURN_ID, "test_cleanup")
+
+
 @pytest.mark.asyncio
 async def test_live_factory_cancels_session_for_noncompleted_turn_after_transport_close() -> None:
     events: list[str] = []
     sessions = _Sessions(events)
     client = _Client(events)
     lease = await _live_factory(
         sessions=sessions,
         client_factory=lambda: client,
     ).open(turn_id=TURN_ID, clock=_MonotonicClock())
 

## tests/integration/test_live_voice_sql_sessions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_live_voice_sql_sessions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_live_voice_sql_sessions.py
index 449069a..a52a2c4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_live_voice_sql_sessions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_live_voice_sql_sessions.py
@@ -6,20 +6,21 @@ from typing import Any, Protocol, cast
 from uuid import UUID, uuid4
 
 import pytest
 from sqlalchemy import Engine
 from tuntun_contracts.budget import BudgetReconciliationRequest
 from tuntun_contracts.ports import BudgetPort, ReachyPort
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.bootstrap.live_voice import SqlGuestVoiceSessions
 from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
 from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
 from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
 from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]
 
 HOUSEHOLD_ID = UUID(int=501)
 DEVICE_ID = UUID(int=502)
 OTHER_DEVICE_ID = UUID(int=503)
 CONTEXT_SESSION_ID = UUID(int=504)
@@ -111,20 +112,72 @@ def _sessions(
 def _session_row(engine: Engine) -> tuple[object, ...] | None:
     with engine.connect() as connection:
         row = connection.exec_driver_sql(
             "SELECT household_id,device_id,state,speaker_subject_id,"
             "opened_at,last_activity_at,closed_at FROM sessions WHERE id=?",
             (str(CONTEXT_SESSION_ID),),
         ).fetchone()
     return None if row is None else tuple(row)
 
 
+@pytest.mark.asyncio
+async def test_guest_voice_forwards_only_owned_active_ptt_cleanup_registration(
+    migrated_sqlcipher_engine: _EngineFixture,
+) -> None:
+    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
+    clock = FakeClock(NOW)
+    tracker = PrivacyOperationTracker(None)
+    coordinator = TurnCoordinator(
+        budget=cast(BudgetPort, _Budget()),
+        reachy=cast(ReachyPort, _Reachy()),
+        clock=clock,
+        operations=tracker,
+    )
+    manager = SessionManager(coordinator)
+    kwargs = dict(
+        manager=manager,
+        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
+        clock=clock,
+        household_id=HOUSEHOLD_ID,
+        device_id=DEVICE_ID,
+        context_session_id=CONTEXT_SESSION_ID,
+    )
+    sessions = SqlGuestVoiceSessions(**kwargs)
+    unowned = SqlGuestVoiceSessions(**kwargs)
+    await sessions.open(HOUSEHOLD_ID, TURN_ID, context_session_id=CONTEXT_SESSION_ID)
+    binding = tracker.require_active_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID)
+    foreign = PrivacyOperationTracker(None).admit_turn(
+        household_id=HOUSEHOLD_ID,
+        turn_id=TURN_ID,
+        permit=None,
+    )
+    requests: list[float] = []
+    try:
+        with pytest.raises(PermissionError, match="live_voice_ptt_cleanup_scope"):
+            unowned.register_ptt_cleanup(binding, requests.append)
+        with pytest.raises(RuntimeError, match="ptt_cleanup_binding"):
+            sessions.register_ptt_cleanup(foreign, requests.append)
+        registration = sessions.register_ptt_cleanup(binding, requests.append)
+        assert registration.binding is binding and registration.turn_id == TURN_ID
+        with pytest.raises(RuntimeError, match="ptt_cleanup_registered"):
+            sessions.register_ptt_cleanup(binding, requests.append)
+        await sessions.cancel(TURN_ID, "privacy")
+        assert len(requests) == 1
+        assert registration.dispose() is True
+        with pytest.raises(PermissionError, match="live_voice_ptt_cleanup_scope"):
+            sessions.register_ptt_cleanup(binding, requests.append)
+        row = _session_row(migrated_sqlcipher_engine.engine)
+        assert row is not None and row[2] == "cancelled"
+    finally:
+        await sessions.cancel(TURN_ID, "test_cleanup")
+
+
 @pytest.mark.asyncio
 @pytest.mark.parametrize("preopened_context", (False, True))
 @pytest.mark.parametrize("invalidation_timing", ("before", "after_start"))
 async def test_guest_native_privacy_denial_leaves_no_durable_active_session(
     migrated_sqlcipher_engine: _EngineFixture,
     preopened_context: bool,
     invalidation_timing: str,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     _seed_household_and_devices(migrated_sqlcipher_engine.engine)

## tests/integration/test_installed_guest_ptt_offline.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_installed_guest_ptt_offline.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
index 3d941fc..fb3265b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_installed_guest_ptt_offline.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
@@ -43,20 +43,21 @@ from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
 from tuntun_core.bootstrap import container as container_module
 from tuntun_core.bootstrap import installed_live_cloud_production as installed
 from tuntun_core.bootstrap.live_cloud_poc import (
     live_cloud_talk_gate_available,
     production_live_cloud_dependencies,
     run_live_cloud_reachy_managed,
 )
 from tuntun_core.config.paths import ApplicationPaths
 from tuntun_core.resources import live_cloud_bundle
 from tuntun_core.services.identity.runtime import _TASK1_SECRET_MATERIAL_SLOTS
+from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
 from tuntun_core.services.providers.openai_speech_activation_commissioning import (
     openai_speech_activation_snapshot_uuid,
 )
 from tuntun_core.services.providers.tts_activation import (
     bind_cloud_stt_activation_evidence,
     bind_cloud_tts_activation_evidence,
     encode_cloud_stt_activation_evidence,
     encode_cloud_tts_activation_evidence,
 )
 from tuntun_core.services.storage_time import utc_storage
@@ -280,25 +281,39 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
         trace_lifecycle("factory_built")
         state.factories.append(factory)
         return factory
 
     monkeypatch.setattr(installed._InstalledLiveCloudAssembly, "_build_live_factory", build_factory)
     original_open = installed.OpenAILiveVoiceTurnFactory.open
 
     async def open_voice(factory: Any, **kwargs: Any) -> Any:
         trace_lifecycle("voice_open")
         try:
-            return await original_open(factory, **kwargs)
+            turn = await original_open(factory, **kwargs)
+            assert turn.execution is not None
+            assert turn.pipeline._deadlines._operation_attachments is turn.execution.attachments
+            state.executions.append(turn.execution)
+            return turn
         finally:
             trace_lifecycle("voice_open_returned")
 
     monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", open_voice)
+    state.executions = []
+    original_supervisor_init = CorePttSessionSupervisor.__init__
+
+    def init_supervisor(supervisor: Any, **kwargs: Any) -> None:
+        original_supervisor_init(supervisor, **kwargs)
+        execution = kwargs["execution"]
+        assert execution is state.executions[-1]
+        assert supervisor._deadlines._operation_attachments is execution.attachments
+
+    monkeypatch.setattr(CorePttSessionSupervisor, "__init__", init_supervisor)
 
     def require_committed_consent(event: str) -> None:
         assert state.decisions == PURPOSES
         with state.accesses[-1].engine.connect() as connection:
             rows = connection.exec_driver_sql(
                 "SELECT c.id,c.session_id,c.purpose,c.granted,e.device_sequence "
                 "FROM guest_session_consent_receipts c "
                 "JOIN event_receipts e ON e.id=c.presentation_receipt_id "
                 "ORDER BY e.device_sequence"
             ).all()
@@ -674,20 +689,22 @@ def _rehearse_installed_guest_turn(state: Any) -> list[PttSessionOutcome]:
             assert state.background_tasks and all(task.done() for task in state.background_tasks)
             assert all(
                 task.cancelled() or task.exception() is None for task in state.background_tasks
             )
             assert all(task.done() for task in state.boundary.edge_tasks)
             assert all(process.closed for process in state.boundary.processes)
             assert all(source.closed for source in state.boundary.inputs)
             assert all(access.uow_factory._closed for access in state.accesses)
             assert all(transport.closed for transport in state.transports)
             assert all(client.is_closed() for client in state.clients)
+            assert state.executions
+            assert all(execution.require_closed().complete for execution in state.executions)
             for container in state.containers:
                 with pytest.raises(RuntimeError, match="core_process_lease_not_held"):
                     container.core_process_lease.require_held()
             assert _registry_snapshot(state.database) is None
             assert not (asyncio.all_tasks() - preexisting_tasks)
             return outcomes
         except BaseException as error:
             primary = error
             # Closed codes/counts only, captured before failure-only fallback
             # cleanup mutates owners. No transcript, PCM, keys or exception args.
