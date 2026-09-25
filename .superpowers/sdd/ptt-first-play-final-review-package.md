# Final first-play repairs integration review

Unstaged cumulative diff of nine Python files, all clean/nonexistent before this pass. Base/HEAD f779ee813929fdcf142d4adc681d2704c83f3a09. No commits permitted. Prior138 dirty files outside scope and preserved. Scope: three accepted task repairs plus 9-line root test-only fixture repair.

diff --git a/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py b/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
index e512aa2..fb034b6 100644
--- a/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
+++ b/apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
@@ -402,151 +402,256 @@ class ReachyA05TalkRuntime:
                     turn_id=turn_id,
                     bridge=bridge,
                 )
                 await safety_binding.__aenter__()
                 safety_binding_entered = True
                 candidate = await live_factory.open(turn_id=turn_id, clock=clock)
                 if type(candidate) is not ReachyLiveVoiceTurn:
                     raise ReachyTalkError
                 live_voice = candidate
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
-            if live_voice is not None:
-                try:
-                    await live_voice.finalize(outcome if failure is None else None)
-                except asyncio.CancelledError as error:
-                    if failure is None:
-                        failure = error
-                    else:
-                        failure.add_note("additional live provider cleanup cancellation")
-                except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
-                    if failure is None:
-                        failure = ReachyTalkError()
-                    else:
-                        failure.add_note("additional live provider cleanup failure")
-                except BaseException as error:
-                    if failure is None:
-                        failure = error
-                    else:
-                        failure.add_note("additional live provider cleanup failure")
-            if bridge is not None:
-                try:
-                    await bridge.close()
-                except asyncio.CancelledError as error:
-                    if failure is None:
-                        failure = error
-                    else:
-                        failure.add_note("additional Reachy SSH cleanup cancellation")
-                except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
-                    if failure is None:
-                        failure = ReachyTalkError()
-                    else:
-                        failure.add_note("additional Reachy SSH cleanup failure")
-                except BaseException as error:
-                    if failure is None:
-                        failure = error
-                    else:
-                        failure.add_note("additional Reachy SSH cleanup failure")
-            if safety_binding_entered and safety_binding is not None:
-                try:
-                    await safety_binding.__aexit__(None, None, None)
-                except asyncio.CancelledError as error:
-                    if failure is None:
-                        failure = error
-                    else:
-                        failure.add_note("additional live PTT safety release cancellation")
-                except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
-                    if failure is None:
-                        failure = ReachyTalkError()
-                    else:
-                        failure.add_note("additional live PTT safety release failure")
-                except BaseException as error:
-                    if failure is None:
-                        failure = error
-                    else:
-                        failure.add_note("additional live PTT safety release failure")
+            cleanup_error, cleanup_cancellation = await _run_turn_cleanup_uninterrupted(
+                live_voice=live_voice,
+                outcome=outcome if failure is None else None,
+                bridge=bridge,
+                safety_binding=safety_binding,
+                safety_binding_entered=safety_binding_entered,
+            )
+            if failure is not None:
+                _attach_turn_cleanup_failure(failure, cleanup_error)
+                if cleanup_cancellation is not None:
+                    failure.add_note("additional Reachy turn cleanup cancellation")
+            elif cleanup_cancellation is not None:
+                _attach_turn_cleanup_failure(cleanup_cancellation, cleanup_error)
+                failure = cleanup_cancellation
+            elif cleanup_error is not None:
+                failure = cleanup_error
         if failure is not None:
             raise failure from None
         if type(outcome) is not PttSessionOutcome:
             raise ReachyTalkError
         return outcome
 
 
+async def _run_turn_cleanup_uninterrupted(
+    *,
+    live_voice: ReachyLiveVoiceTurn | None,
+    outcome: PttSessionOutcome | None,
+    bridge: SshPttBridge | None,
+    safety_binding: AbstractAsyncContextManager[None] | None,
+    safety_binding_entered: bool,
+) -> tuple[BaseException | None, asyncio.CancelledError | None]:
+    coroutine = _cleanup_turn(
+        live_voice=live_voice,
+        outcome=outcome,
+        bridge=bridge,
+        safety_binding=safety_binding,
+        safety_binding_entered=safety_binding_entered,
+    )
+    creation_error: BaseException | None = None
+    try:
+        cleanup = asyncio.create_task(coroutine, name="reachy-ptt-turn-cleanup")
+    except BaseException as error:
+        coroutine.close()
+        if isinstance(error, Exception):
+            creation_error = ReachyTalkError()
+            creation_error.add_note("Reachy turn cleanup task creation failure")
+        else:
+            creation_error = error
+        fallback = _cleanup_turn(
+            live_voice=live_voice,
+            outcome=outcome,
+            bridge=bridge,
+            safety_binding=safety_binding,
+            safety_binding_entered=safety_binding_entered,
+        )
+        try:
+            cleanup = asyncio.Task(
+                fallback,
+                loop=asyncio.get_running_loop(),
+                name="reachy-ptt-turn-cleanup",
+            )
+        except BaseException as fallback_error:
+            fallback.close()
+            if isinstance(creation_error, Exception) and not isinstance(
+                fallback_error,
+                Exception,
+            ):
+                return fallback_error, None
+            if isinstance(creation_error, Exception):
+                creation_error.add_note("additional Reachy cleanup owner failure")
+            return creation_error, None
+
+    cancellation: asyncio.CancelledError | None = None
+    while not cleanup.done():
+        try:
+            await asyncio.shield(cleanup)
+        except asyncio.CancelledError as error:
+            if cancellation is None:
+                cancellation = error
+        except BaseException:
+            pass
+    try:
+        cleanup_error = cleanup.result()
+    except BaseException as error:
+        cleanup_error = error
+    if creation_error is not None:
+        _attach_turn_cleanup_failure(creation_error, cleanup_error)
+        cleanup_error = creation_error
+    return cleanup_error, cancellation
+
+
+async def _cleanup_turn(
+    *,
+    live_voice: ReachyLiveVoiceTurn | None,
+    outcome: PttSessionOutcome | None,
+    bridge: SshPttBridge | None,
+    safety_binding: AbstractAsyncContextManager[None] | None,
+    safety_binding_entered: bool,
+) -> BaseException | None:
+    primary: BaseException | None = None
+    if live_voice is not None:
+        try:
+            await live_voice.finalize(outcome)
+        except asyncio.CancelledError as error:
+            if primary is None:
+                primary = error
+            else:
+                primary.add_note("additional live provider cleanup cancellation")
+        except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
+            if primary is None:
+                primary = ReachyTalkError()
+            else:
+                primary.add_note("additional live provider cleanup failure")
+        except BaseException as error:
+            if primary is None:
+                primary = error
+            else:
+                primary.add_note("additional live provider cleanup failure")
+    if bridge is not None:
+        try:
+            await bridge.close()
+        except asyncio.CancelledError as error:
+            if primary is None:
+                primary = error
+            else:
+                primary.add_note("additional Reachy SSH cleanup cancellation")
+        except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
+            if primary is None:
+                primary = ReachyTalkError()
+            else:
+                primary.add_note("additional Reachy SSH cleanup failure")
+        except BaseException as error:
+            if primary is None:
+                primary = error
+            else:
+                primary.add_note("additional Reachy SSH cleanup failure")
+    if safety_binding_entered and safety_binding is not None:
+        try:
+            await safety_binding.__aexit__(None, None, None)
+        except asyncio.CancelledError as error:
+            if primary is None:
+                primary = error
+            else:
+                primary.add_note("additional live PTT safety release cancellation")
+        except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
+            if primary is None:
+                primary = ReachyTalkError()
+            else:
+                primary.add_note("additional live PTT safety release failure")
+        except BaseException as error:
+            if primary is None:
+                primary = error
+            else:
+                primary.add_note("additional live PTT safety release failure")
+    return primary
+
+
+def _attach_turn_cleanup_failure(
+    primary: BaseException,
+    cleanup_error: BaseException | None,
+) -> None:
+    if cleanup_error is None:
+        return
+    primary.add_note("additional Reachy turn cleanup failure")
+
+
 def _run_operation_id(
     commissioning_id: UUID,
     state_generation: int,
     turn_id: UUID,
 ) -> UUID:
     return uuid5(
         _RUN_OPERATION_NAMESPACE,
         (f"tuntun.reachy-a05.run-ptt.v1:{commissioning_id}:{state_generation}:{turn_id}"),
     )
 
 
 def _safety_receipt_from_ptt(
     *,
     turn_id: UUID,
     bridge: ReachyLivePttSafetyBridge,
 ) -> SafetyReceipt:
     outcome = bridge.final_outcome
     receipt = bridge.final_safety_receipt
     if (
         type(outcome) is not PttSessionOutcome
         or outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
         or type(receipt) is not PttSafetyReceipt
         or receipt.turn_id != turn_id
         or not receipt.is_complete()
     ):
         raise ReachyLivePttSafetyError
     return SafetyReceipt(
         turn_id=turn_id,
         playback_stopped=receipt.playback_stopped,
         motion_stopped=receipt.motion_stopped,
         buffers_cleared=receipt.owned_buffers_cleared,
     )
 
 
 def _observe_live_ptt_close_task(task: asyncio.Task[None]) -> None:
     try:
         task.result()
     except asyncio.CancelledError:
         pass
     except BaseException:
         pass
 
 
 __all__ = [
     "ReachyA05TalkRuntime",
diff --git a/apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py b/apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py
index dc6fdc2..7c50750 100644
--- a/apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py
+++ b/apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py
@@ -1,83 +1,88 @@
 """Database-owned context discovery for the installed live-cloud runner."""
 
 from __future__ import annotations
 
 import asyncio
 import inspect
 from collections.abc import Callable
 from contextlib import AbstractAsyncContextManager
 from dataclasses import dataclass
 from datetime import datetime
 from typing import Any, Protocol, cast
 from uuid import UUID, uuid4
 
+from tuntun_core.bootstrap.live_voice import GuestVoiceContextAdmission
 from tuntun_core.bootstrap.managed_live_cloud import LiveCloudAdmission
 from tuntun_core.domain.profile import GuestConsentPurpose
 from tuntun_core.services.identity.guest_cloud_consent import (
     GuestCloudChallengeResponderPort,
     GuestCloudConsentBootstrapResult,
     GuestCloudDisclosurePresenterPort,
 )
 
 _UNAVAILABLE = "installed_live_cloud_context_unavailable"
 _ADMISSION_UNAVAILABLE = "installed_guest_cloud_admission_unavailable"
 _MAX_GENERATION = 9_000_000_000_000_000
 _DISCLOSURE_VERSION = "phase1-disclosure-v1"
 _DISCLOSURE_PURPOSES: tuple[GuestConsentPurpose, ...] = (
     "cloud_stt",
     "cloud_reasoning",
     "cloud_tts",
 )
 _ADMISSION_TIMEOUT_SECONDS = 120.0
 
 
 class _InstalledContextResolver(Protocol):
     async def resolve(self) -> InstalledGuestLiveContext: ...
 
 
 class _InstalledGuestSessions(Protocol):
+    async def open_context(self, household_id: UUID, *, context_session_id: UUID) -> object: ...
+
+    async def abort_context(self) -> object: ...
+
     async def open(
         self,
         household_id: UUID,
         turn_id: UUID,
         *,
         context_session_id: UUID,
     ) -> object: ...
 
     async def finish(self, turn_id: UUID) -> object: ...
 
     async def cancel(self, turn_id: UUID, reason: str) -> object: ...
 
     async def close_context(self) -> bool: ...
 
 
 class _GuestDisclosureCollector(Protocol):
     async def collect(
         self,
         *,
         household_id: UUID,
         device_id: UUID,
         context_session_id: UUID,
         disclosure_version: str,
     ) -> object: ...
 
 
 class _ReachyGuestDisclosurePresentationCollector(Protocol):
     async def collect_presentation(
         self,
         *,
         household_id: UUID,
         device_id: UUID,
         context_session_id: UUID,
         purpose: GuestConsentPurpose,
         disclosure_version: str,
     ) -> object: ...
 
 
 class _ReachyGuestConsentResponseCollector(Protocol):
     async def collect_response(
         self,
         *,
         household_id: UUID,
         device_id: UUID,
         context_session_id: UUID,
@@ -400,350 +405,318 @@ class ReachyGuestDisclosureCeremonyAdapter:
 
 @dataclass(frozen=True, repr=False, slots=True)
 class InstalledGuestLiveAdmissionEvidence:
     """Opaque proof that the installed guest context passed provider-free gates."""
 
     household_id: UUID
     device_id: UUID
     context_session_id: UUID
     owner_generation: int
     disclosure_version: str
     consent_receipt_ids: tuple[UUID, UUID, UUID]
 
     def __post_init__(self) -> None:
         for value in (self.household_id, self.device_id, self.context_session_id):
             if type(value) is not UUID or value.int == 0:
                 raise ValueError(_ADMISSION_UNAVAILABLE)
         if (
             type(self.owner_generation) is not int
             or not 1 <= self.owner_generation <= _MAX_GENERATION
             or self.disclosure_version != _DISCLOSURE_VERSION
             or type(self.consent_receipt_ids) is not tuple
             or len(self.consent_receipt_ids) != len(_DISCLOSURE_PURPOSES)
         ):
             raise ValueError(_ADMISSION_UNAVAILABLE)
         seen: set[UUID] = set()
         for receipt_id in self.consent_receipt_ids:
             if type(receipt_id) is not UUID or receipt_id.int == 0 or receipt_id in seen:
                 raise ValueError(_ADMISSION_UNAVAILABLE)
             seen.add(receipt_id)
 
     def __repr__(self) -> str:
         return "InstalledGuestLiveAdmissionEvidence()"
 
 
 class InstalledGuestLiveAdmissionService:
     """Open the installed guest context and prove disclosure consent before AI use."""
 
     def __init__(
         self,
         *,
         context_resolver: object,
         session_factory: object,
         disclosure_collector: object,
         guest_cloud_consents: object,
         clock: object,
-        ceremony_turn_id_factory: object = uuid4,
     ) -> None:
         if (
             not _has_async_method(context_resolver, "resolve")
             or not callable(session_factory)
             or _is_async_callable(session_factory)
             or not _has_async_method(disclosure_collector, "collect")
             or not _has_async_method(guest_cloud_consents, "accept_session_cloud")
             or not _has_sync_method(clock, "now")
-            or not callable(ceremony_turn_id_factory)
-            or _is_async_callable(ceremony_turn_id_factory)
         ):
             raise TypeError("installed guest cloud admission dependency required")
         self._context_resolver = cast(_InstalledContextResolver, context_resolver)
         self._session_factory = cast(
             Callable[[InstalledGuestLiveContext], object],
             session_factory,
         )
         self._disclosure_collector = cast(
             _GuestDisclosureCollector,
             disclosure_collector,
         )
         self._guest_cloud_consents = cast(_GuestCloudConsents, guest_cloud_consents)
         self._clock = cast(_AdmissionClock, clock)
-        self._ceremony_turn_id_factory = cast(Callable[[], object], ceremony_turn_id_factory)
 
     async def admit(self) -> LiveCloudAdmission:
         sessions: _InstalledGuestSessions | None = None
-        ceremony_turn_id: UUID | None = None
         opened = False
-        finished = False
         admission: LiveCloudAdmission | None = None
         primary: BaseException | None = None
         try:
             async with asyncio.timeout(_ADMISSION_TIMEOUT_SECONDS):
                 context = await self._context_resolver.resolve()
                 if type(context) is not InstalledGuestLiveContext:
                     raise TypeError(_ADMISSION_UNAVAILABLE)
                 sessions = _require_guest_sessions(self._session_factory(context))
-                ceremony_turn_id = _require_generated_uuid(self._ceremony_turn_id_factory())
-                session_admission = await sessions.open(
+                context_admission = await sessions.open_context(
                     context.household_id,
-                    ceremony_turn_id,
                     context_session_id=context.context_session_id,
                 )
                 opened = True
-                _require_session_admission(
-                    session_admission,
+                _require_context_admission(
+                    context_admission,
                     context=context,
-                    turn_id=ceremony_turn_id,
                 )
                 ceremony = await self._disclosure_collector.collect(
                     household_id=context.household_id,
                     device_id=context.device_id,
                     context_session_id=context.context_session_id,
                     disclosure_version=_DISCLOSURE_VERSION,
                 )
                 if type(ceremony) is not GuestCloudDisclosureCeremony:
                     raise TypeError(_ADMISSION_UNAVAILABLE)
                 result = await self._guest_cloud_consents.accept_session_cloud(
                     context.household_id,
                     context.context_session_id,
                     disclosure_version=_DISCLOSURE_VERSION,
                     presenter=ceremony.presenter,
                     responder=ceremony.responder,
                     now=_trusted_datetime(self._clock.now()),
                 )
                 consent_receipt_ids = _require_consent_result(
                     result,
                     context=context,
                     now=_trusted_datetime(self._clock.now()),
                 )
-                if await sessions.finish(ceremony_turn_id) is not True:
-                    raise RuntimeError(_ADMISSION_UNAVAILABLE)
-                finished = True
                 evidence = InstalledGuestLiveAdmissionEvidence(
                     household_id=context.household_id,
                     device_id=context.device_id,
                     context_session_id=context.context_session_id,
                     owner_generation=context.owner_generation,
                     disclosure_version=_DISCLOSURE_VERSION,
                     consent_receipt_ids=consent_receipt_ids,
                 )
                 admission = LiveCloudAdmission(evidence=evidence, sessions=sessions)
         except BaseException as error:
             primary = error
 
         cleanup_error: BaseException | None = None
         cleanup_cancellation: asyncio.CancelledError | None = None
-        if primary is not None and opened and sessions is not None and ceremony_turn_id is not None:
+        if primary is not None and opened and sessions is not None:
             cleanup_error, cleanup_cancellation = await _cleanup_failed_admission(
                 sessions,
-                ceremony_turn_id,
-                finished=finished,
             )
 
         if primary is not None:
             if cleanup_error is not None:
                 primary.add_note("installed guest cloud admission cleanup failed")
             if isinstance(primary, asyncio.CancelledError):
                 if cleanup_cancellation is not None:
                     primary.add_note("additional admission cleanup cancellation")
                 raise primary
             if not isinstance(primary, Exception):
                 raise primary
             if cleanup_cancellation is not None:
                 if cleanup_error is not None:
                     cleanup_cancellation.add_note("installed guest cloud admission cleanup failed")
                 raise cleanup_cancellation
             raise PermissionError(_ADMISSION_UNAVAILABLE) from None
         if admission is None:
             raise PermissionError(_ADMISSION_UNAVAILABLE)
         return admission
 
 
 def _has_async_method(candidate: object, name: str) -> bool:
     method = getattr(candidate, name, None)
     return callable(method) and inspect.iscoroutinefunction(method)
 
 
 def _is_async_callable(candidate: object) -> bool:
     call_method = inspect.getattr_static(type(candidate), "__call__", None)
     return inspect.iscoroutinefunction(candidate) or inspect.iscoroutinefunction(call_method)
 
 
 def _has_sync_method(candidate: object, name: str) -> bool:
     method = getattr(candidate, name, None)
     return callable(method) and not inspect.iscoroutinefunction(method)
 
 
 def _require_guest_sessions(candidate: object) -> _InstalledGuestSessions:
     if not all(
         _has_async_method(candidate, method)
-        for method in ("open", "finish", "cancel", "close_context")
+        for method in ("open_context", "abort_context", "open", "finish", "cancel", "close_context")
     ):
         raise TypeError(_ADMISSION_UNAVAILABLE)
     return cast(_InstalledGuestSessions, candidate)
 
 
-def _require_session_admission(
+def _require_context_admission(
     candidate: object,
     *,
     context: InstalledGuestLiveContext,
-    turn_id: UUID,
 ) -> None:
     if (
-        getattr(candidate, "household_id", None) != context.household_id
-        or getattr(candidate, "turn_id", None) != turn_id
-        or getattr(candidate, "context_session_id", None) != context.context_session_id
-        or getattr(candidate, "one_turn_context", None) is not False
+        type(candidate) is not GuestVoiceContextAdmission
+        or candidate.household_id != context.household_id
+        or candidate.device_id != context.device_id
+        or candidate.context_session_id != context.context_session_id
     ):
         raise PermissionError(_ADMISSION_UNAVAILABLE)
 
 
 def _require_consent_result(
     candidate: object,
     *,
     context: InstalledGuestLiveContext,
     now: datetime,
 ) -> tuple[UUID, UUID, UUID]:
     if type(candidate) is not GuestCloudConsentBootstrapResult:
         raise TypeError(_ADMISSION_UNAVAILABLE)
     receipt_ids: list[UUID] = []
     seen_presentations: set[UUID] = set()
     for purpose, challenge, receipt in zip(
         _DISCLOSURE_PURPOSES,
         candidate.challenges,
         candidate.receipts,
         strict=True,
     ):
         presentation_id = challenge.presentation_receipt_id
         if (
             challenge.household_id != context.household_id
             or challenge.session_id != context.context_session_id
             or challenge.purpose != purpose
             or challenge.disclosure_version != _DISCLOSURE_VERSION
             or type(presentation_id) is not UUID
             or presentation_id.int == 0
             or presentation_id in seen_presentations
             or challenge.id.int == 0
             or challenge.issued_at > now
             or challenge.expires_at <= now
             or receipt.household_id != context.household_id
             or receipt.session_id != context.context_session_id
             or receipt.challenge_id != challenge.id
             or receipt.presentation_receipt_id != presentation_id
             or receipt.purpose != purpose
             or receipt.disclosure_version != _DISCLOSURE_VERSION
             or receipt.granted is not True
             or receipt.revoked_at is not None
             or receipt.id.int == 0
             or receipt.issued_at > now
             or receipt.expires_at <= now
         ):
             raise PermissionError(_ADMISSION_UNAVAILABLE)
         seen_presentations.add(presentation_id)
         receipt_ids.append(receipt.id)
     if len(set(receipt_ids)) != len(_DISCLOSURE_PURPOSES):
         raise PermissionError(_ADMISSION_UNAVAILABLE)
     return cast(tuple[UUID, UUID, UUID], tuple(receipt_ids))
 
 
 def _require_generated_uuid(candidate: object) -> UUID:
     if type(candidate) is not UUID or candidate.int == 0:
         raise ValueError(_ADMISSION_UNAVAILABLE)
     return candidate
 
 
 def _trusted_datetime(candidate: object) -> datetime:
     if type(candidate) is not datetime or candidate.tzinfo is None or candidate.utcoffset() is None:
         raise ValueError(_ADMISSION_UNAVAILABLE)
     return candidate
 
 
 async def _cleanup_failed_admission(
     sessions: _InstalledGuestSessions,
-    ceremony_turn_id: UUID,
-    *,
-    finished: bool,
 ) -> tuple[BaseException | None, asyncio.CancelledError | None]:
     cleanup = asyncio.create_task(
         _run_failed_admission_cleanup(
             sessions,
-            ceremony_turn_id,
-            finished=finished,
         ),
         name="installed-guest-cloud-admission-cleanup",
     )
     cancellation: asyncio.CancelledError | None = None
     while not cleanup.done():
         try:
             await asyncio.shield(cleanup)
         except asyncio.CancelledError as error:
             if cancellation is None:
                 cancellation = error
         except BaseException:
             pass
     try:
         return cleanup.result(), cancellation
     except BaseException as error:
         return error, cancellation
 
 
 async def _run_failed_admission_cleanup(
     sessions: _InstalledGuestSessions,
-    ceremony_turn_id: UUID,
-    *,
-    finished: bool,
 ) -> BaseException | None:
     try:
-        if finished:
-            if await sessions.close_context() is not True:
-                raise RuntimeError(_ADMISSION_UNAVAILABLE)
-        elif (
-            await sessions.cancel(
-                ceremony_turn_id,
-                "installed_guest_cloud_admission_failed",
-            )
-            is not None
-        ):
+        if await sessions.abort_context() is not None:
             raise RuntimeError(_ADMISSION_UNAVAILABLE)
     except BaseException as error:
         return error
     return None
 
 
 def _load_installed_scope(transaction: Any) -> tuple[UUID, UUID, int]:
     owner_rows = transaction.exec_driver_sql(
         "SELECT owner.household_id,owner.subject_id,owner.owner_generation "
         "FROM current_owner_authority AS owner "
         "JOIN households AS household ON household.id=owner.household_id "
         "JOIN subjects AS subject ON subject.household_id=owner.household_id "
         "AND subject.id=owner.subject_id AND subject.profile_class='owner' "
         "AND subject.active=1 AND subject.revoked_at IS NULL "
         "ORDER BY owner.household_id,owner.subject_id LIMIT 2"
     ).fetchall()
     if len(owner_rows) != 1:
         raise PermissionError(_UNAVAILABLE)
     owner_row = tuple(owner_rows[0])
     if len(owner_row) != 3:
         raise PermissionError(_UNAVAILABLE)
     household_id = _canonical_uuid(owner_row[0])
     _canonical_uuid(owner_row[1])
     owner_generation = owner_row[2]
     if type(owner_generation) is not int or not 1 <= owner_generation <= _MAX_GENERATION:
         raise PermissionError(_UNAVAILABLE)
 
     device_rows = transaction.exec_driver_sql(
         "SELECT device.id FROM devices AS device "
         "JOIN households AS household ON household.id=device.household_id "
         "WHERE device.household_id=? AND device.kind='reachy' "
         "AND device.revoked_at IS NULL ORDER BY device.id LIMIT 2",
         (str(household_id),),
     ).fetchall()
     if len(device_rows) != 1:
         raise PermissionError(_UNAVAILABLE)
     device_row = tuple(device_rows[0])
     if len(device_row) != 1:
         raise PermissionError(_UNAVAILABLE)
     return household_id, _canonical_uuid(device_row[0]), owner_generation
 
 
 def _canonical_uuid(value: object) -> UUID:
     if type(value) is not str:
         raise PermissionError(_UNAVAILABLE)
diff --git a/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py b/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
index a11dcf2..8a87761 100644
--- a/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
+++ b/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
@@ -422,91 +422,95 @@ def _current_openai_speech_activation(
                 "stt_receipt_id": str(stt_receipt_id),
                 "tts_receipt_id": str(tts_receipt_id),
             }
         )
         return _CurrentOpenAISpeechActivation(
             policy=policy,
             stt=stt,
             tts=tts,
             authority_id=f"openai-speech:{hashlib.sha256(authority_body).hexdigest()}",
             generation=policy.review_version,
             observed_at=observed,
         )
     except PermissionError:
         raise PermissionError(_EVIDENCE_UNAVAILABLE) from None
     except (AttributeError, TypeError, ValueError):
         raise PermissionError(_EVIDENCE_UNAVAILABLE) from None
 
 
 def _required_matching_time(left: object, right: object) -> datetime:
     left_time = _trusted_time(left)
     right_time = _trusted_time(right)
     if left_time != right_time:
         raise PermissionError(_EVIDENCE_UNAVAILABLE)
     return left_time
 
 
 def _trusted_time(value: object) -> datetime:
     if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
         raise PermissionError(_EVIDENCE_UNAVAILABLE)
     return value.astimezone(UTC)
 
 
 def _required_uuid(value: object) -> UUID:
     if type(value) is not UUID or value.int == 0:
         raise PermissionError(_EVIDENCE_UNAVAILABLE)
     return value
 
 
 def _same_activation(
     expected: _CurrentOpenAISpeechActivation,
     actual: _CurrentOpenAISpeechActivation,
 ) -> bool:
     return (
         type(expected) is type(actual) is _CurrentOpenAISpeechActivation
         and hmac.compare_digest(expected.authority_id, actual.authority_id)
-        and expected == actual
+        and expected.generation == actual.generation
+        and expected.policy == actual.policy
+        and expected.stt == actual.stt
+        and expected.tts == actual.tts
+        and actual.observed_at >= expected.observed_at
     )
 
 
 class _FixedTask1IdentityKeyProvider:
     def __init__(self, keys: Task1IdentityKeyBundle) -> None:
         if type(keys) is not Task1IdentityKeyBundle:
             raise TypeError(_COMPOSITION_UNAVAILABLE)
         self._keys = keys
 
     def current_keys(self) -> Task1IdentityKeyBundle:
         return self._keys
 
 
 class _UnavailableFixedPromptSink:
     async def play_fixed_asset(
         self,
         turn_id: UUID,
         prompt_id: str,
         audio: bytes,
         sha256: str,
     ) -> PlaybackReceipt:
         del turn_id, prompt_id, audio, sha256
         raise RuntimeError("installed_timer_prompt_sink_unavailable")
 
 
 class _GuestOnlyIdentity:
     async def require_current_for_turn(self, turn_id: UUID) -> object:
         if type(turn_id) is not UUID or turn_id.int == 0:
             raise PermissionError(_COMPOSITION_UNAVAILABLE)
         return None
 
 
 class _UnavailableOfflineTtsEvidenceProbe:
     async def current_receipt(self) -> object:
         return None
 
 
 class _ActivationReadiness:
     __slots__ = ("stt_mode", "tts_mode", "withdrawn_reason")
 
     def __init__(self) -> None:
         self.stt_mode: str | None = None
         self.tts_mode: str | None = None
         self.withdrawn_reason: str | None = None
 
diff --git a/apps/core/src/tuntun_core/bootstrap/live_voice.py b/apps/core/src/tuntun_core/bootstrap/live_voice.py
index e85d04b..86942fa 100644
--- a/apps/core/src/tuntun_core/bootstrap/live_voice.py
+++ b/apps/core/src/tuntun_core/bootstrap/live_voice.py
@@ -1,421 +1,496 @@
 """Fail-closed production composition helpers for supervised live voice."""
 
 from __future__ import annotations
 
 import asyncio
 from collections.abc import Awaitable
+from dataclasses import dataclass
 from datetime import datetime
-from typing import Any
+from typing import Any, cast
 from uuid import UUID
 
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
 
 _OPEN_FAILURE_REASON = "workflow_cancelled"
 _TURN_FAILURE_REASON = "workflow_cancelled"
 _MAX_CONTEXT_TURNS = 50
 
 
+@dataclass(frozen=True, slots=True)
+class GuestVoiceContextAdmission:
+    """An owned durable guest context, without physical turn authority."""
+
+    household_id: UUID
+    device_id: UUID
+    context_session_id: UUID
+
+    def __post_init__(self) -> None:
+        for value in (self.household_id, self.device_id, self.context_session_id):
+            _require_uuid(value, "live_voice_context_admission_invalid")
+
+
 class SqlGuestVoiceSessions:
     """Bind in-memory turn ownership to one durable, guest-only SQL session."""
 
     __slots__ = (
         "_active_turn_id",
         "_clock",
         "_context_session_id",
         "_device_id",
         "_durable_active",
         "_household_id",
         "_lock",
         "_manager",
+        "_manager_context_opened",
         "_opened_once",
+        "_pending_insert_timestamp",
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
         self._opened_once = False
+        self._manager_context_opened = False
+        self._pending_insert_timestamp: str | None = None
         self._durable_active = False
         self._terminal = False
         self._turn_ids: set[UUID] = set()
 
+    async def open_context(
+        self, household_id: UUID, *, context_session_id: UUID
+    ) -> GuestVoiceContextAdmission:
+        self._require_scope(household_id, context_session_id)
+        async with self._lock:
+            if self._terminal:
+                raise PermissionError("live_voice_context_closed")
+            if self._opened_once:
+                raise PermissionError("live_voice_context_already_open")
+            if self._manager.active is not None:
+                raise RuntimeError("live_voice_turn_active")
+            try:
+                await self._open_or_touch_durable(allow_existing=False)
+            except BaseException as error:
+                await self._cleanup_failed_context_open(error)
+                raise
+            self._opened_once = True
+            self._pending_insert_timestamp = None
+            self._durable_active = True
+            return GuestVoiceContextAdmission(
+                self._household_id, self._device_id, self._context_session_id
+            )
+
     async def open(
         self,
         household_id: UUID,
         turn_id: UUID,
         *,
         context_session_id: UUID,
     ) -> SessionAdmission:
         self._require_scope(household_id, context_session_id)
         _require_uuid(turn_id, "live_voice_turn_invalid")
         async with self._lock:
             if self._terminal:
                 raise PermissionError("live_voice_context_closed")
             if turn_id in self._turn_ids:
                 raise PermissionError("live_voice_turn_replayed")
             if len(self._turn_ids) >= _MAX_CONTEXT_TURNS:
                 raise PermissionError("live_voice_context_turn_limit")
-            admission = await self._manager.open(
-                household_id,
-                turn_id,
-                context_session_id=context_session_id,
-            )
+            try:
+                admission = await self._manager.open(
+                    household_id,
+                    turn_id,
+                    context_session_id=context_session_id,
+                )
+            except BaseException as error:
+                if self._durable_active and not self._has_active_context_turn():
+                    await self._cleanup_failed_context_open(error)
+                raise
+            self._manager_context_opened = True
             if (
                 type(admission) is not SessionAdmission
                 or admission.household_id != self._household_id
                 or admission.turn_id != turn_id
                 or admission.context_session_id != self._context_session_id
                 or admission.one_turn_context
             ):
-                await self._cleanup_failed_open(turn_id, owns_durable=False)
+                await self._cleanup_failed_open(turn_id, owns_durable=self._durable_active)
                 raise PermissionError("live_voice_session_admission_invalid")
             self._turn_ids.add(turn_id)
             self._active_turn_id = turn_id
             try:
                 await self._open_or_touch_durable(allow_existing=self._opened_once)
             except asyncio.CancelledError as error:
                 await self._cleanup_failed_open(turn_id, owns_durable=self._durable_active)
                 raise error
             except Exception:
                 await self._cleanup_failed_open(turn_id, owns_durable=self._durable_active)
                 raise PermissionError("live_voice_session_persistence_required") from None
             self._opened_once = True
+            self._pending_insert_timestamp = None
             self._durable_active = True
             return admission
 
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
             primary: BaseException | None = None
             try:
                 await _observe_to_completion(self._manager.cancel(turn_id, _TURN_FAILURE_REASON))
             except BaseException as error:
                 primary = error
             await self._terminalize_after_manager(primary, state="cancelled")
             if primary is not None:
                 raise primary
 
     async def close_context(self) -> bool:
         async with self._lock:
             if self._terminal or not self._opened_once:
                 return False
-            if self._manager.active is not None:
+            if self._has_active_context_turn():
                 raise RuntimeError("live_voice_turn_active")
-            primary: BaseException | None = None
-            try:
-                await self._close_durable("closed")
-            except BaseException as error:
-                primary = error
-            self._terminal = True
-            self._active_turn_id = None
-            self._durable_active = False
-            try:
-                ended = await _observe_to_completion(
-                    self._manager.end_context_session(self._context_session_id)
-                )
-                if type(ended) is not bool or not ended:
-                    raise RuntimeError("live_voice_context_end_invalid")
-            except BaseException as error:
-                if primary is None:
-                    primary = error
-                else:
-                    primary.add_note("additional live voice context cleanup failure")
-            if primary is not None:
-                if isinstance(primary, asyncio.CancelledError):
-                    raise primary
-                raise PermissionError("live_voice_session_persistence_required") from None
+            await _observe_to_completion(self._terminalize_after_manager(None, state="closed"))
             return True
 
+    async def abort_context(self) -> None:
+        async with self._lock:
+            if self._terminal:
+                return
+            if self._has_active_context_turn():
+                raise RuntimeError("live_voice_turn_active")
+            await _observe_to_completion(self._terminalize_after_manager(None, state="cancelled"))
+
+    async def _cleanup_failed_context_open(self, primary: BaseException) -> None:
+        # Insertion can commit before open publishes _opened_once. Ownership of
+        # that possible row lives in _durable_active, not the returned admission.
+        try:
+            await _observe_to_completion(self._terminalize_after_manager(None, state="cancelled"))
+        except BaseException:
+            primary.add_note("additional live voice context cleanup failure")
+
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
 
+    def _has_active_context_turn(self) -> bool:
+        active = self._manager.active
+        return active is not None and (
+            active.turn_id == self._active_turn_id
+            or active.context_session_id == self._context_session_id
+        )
+
     async def _open_or_touch_durable(self, *, allow_existing: bool) -> None:
         now = _trusted_now(self._clock)
         timestamp = utc_storage(now)
 
         def persist(transaction: UnitOfWorkProtocol) -> None:
             device = transaction.exec_driver_sql(
                 "SELECT 1 FROM devices WHERE id=? AND household_id=? "
                 "AND revoked_at IS NULL AND kind='reachy'",
                 (str(self._device_id), str(self._household_id)),
             ).fetchone()
             if device is None:
                 raise PermissionError("live_voice_device_unavailable")
             row = transaction.exec_driver_sql(
                 "SELECT household_id,device_id,state,speaker_subject_id,closed_at "
                 "FROM sessions WHERE id=?",
                 (str(self._context_session_id),),
             ).fetchone()
             if row is None:
                 if allow_existing:
                     raise PermissionError("live_voice_session_missing")
                 changed = transaction.exec_driver_sql(
                     "INSERT INTO sessions("
                     "id,household_id,device_id,state,speaker_subject_id,"
                     "opened_at,last_activity_at,closed_at) VALUES(?,?,?,?,?,?,?,NULL)",
                     (
                         str(self._context_session_id),
                         str(self._household_id),
                         str(self._device_id),
                         "active",
                         None,
                         timestamp,
                         timestamp,
                     ),
                 ).rowcount
             else:
                 if not allow_existing or tuple(row) != (
                     str(self._household_id),
                     str(self._device_id),
                     "active",
                     None,
                     None,
                 ):
                     raise PermissionError("live_voice_session_binding_mismatch")
                 changed = transaction.exec_driver_sql(
                     "UPDATE sessions SET last_activity_at=? WHERE id=? "
                     "AND household_id=? AND device_id=? AND state='active' "
                     "AND speaker_subject_id IS NULL AND closed_at IS NULL",
                     (
                         timestamp,
                         str(self._context_session_id),
                         str(self._household_id),
                         str(self._device_id),
                     ),
                 ).rowcount
             if changed != 1:
                 raise PermissionError("live_voice_session_write_lost")
 
         async with self._uow_factory() as uow:
             await uow.run_sync(persist)
             if not allow_existing:
                 # From this point a cancellation can race with a successful commit.
                 # Treat the row as owned so cleanup always attempts a terminal write.
                 self._durable_active = True
+                self._pending_insert_timestamp = timestamp
             await uow.commit()
 
     async def _touch_durable(self) -> None:
         if not self._durable_active:
             raise PermissionError("live_voice_session_not_active")
         await self._open_or_touch_durable(allow_existing=True)
 
     async def _close_durable(self, state: str) -> None:
         if state not in {"closed", "cancelled"}:
             raise ValueError("live_voice_terminal_state_invalid")
         if not self._durable_active:
             return
         timestamp = utc_storage(_trusted_now(self._clock))
+        pending_insert_timestamp = self._pending_insert_timestamp
 
         def close(transaction: UnitOfWorkProtocol) -> None:
+            # Before admission is published, a failed commit may have rolled back
+            # our insert. Never terminalize a differently stamped replacement.
+            witness_clause = (
+                " AND opened_at=? AND last_activity_at=?"
+                if pending_insert_timestamp is not None
+                else ""
+            )
+            witness_parameters = (
+                (pending_insert_timestamp, pending_insert_timestamp)
+                if pending_insert_timestamp is not None
+                else ()
+            )
             changed = transaction.exec_driver_sql(
                 "UPDATE sessions SET state=?,last_activity_at=?,closed_at=? "
                 "WHERE id=? AND household_id=? AND device_id=? "
-                "AND state='active' AND speaker_subject_id IS NULL AND closed_at IS NULL",
+                "AND state='active' AND speaker_subject_id IS NULL AND closed_at IS NULL"
+                + witness_clause,
                 (
                     state,
                     timestamp,
                     timestamp,
                     str(self._context_session_id),
                     str(self._household_id),
                     str(self._device_id),
-                ),
+                )
+                + witness_parameters,
             ).rowcount
             if changed != 1:
                 raise PermissionError("live_voice_session_close_lost")
 
         async with self._uow_factory() as uow:
             await uow.run_sync(close)
             await uow.commit()
 
     async def _cleanup_failed_open(self, turn_id: UUID, *, owns_durable: bool) -> None:
         primary: BaseException | None = None
         try:
             await _observe_to_completion(self._manager.cancel(turn_id, _OPEN_FAILURE_REASON))
         except BaseException as error:
             primary = error
         if owns_durable:
             try:
                 await self._close_durable("cancelled")
             except BaseException as error:
                 if primary is None:
                     primary = error
                 else:
                     primary.add_note("additional durable session cleanup failure")
         self._terminal = True
         self._active_turn_id = None
         self._durable_active = False
-        if self._manager.active is None:
+        if self._manager_context_opened and not self._has_active_context_turn():
             try:
                 await _observe_to_completion(
                     self._manager.end_context_session(self._context_session_id)
                 )
             except BaseException as error:
                 if primary is None:
                     primary = error
                 else:
                     primary.add_note("additional live voice context cleanup failure")
         if primary is not None:
             primary.add_note("live voice open cleanup did not fully complete")
 
     async def _fail_closed_after_turn(
         self,
         turn_id: UUID,
         primary: BaseException,
     ) -> None:
         active = self._manager.active
         if active is not None and active.turn_id == turn_id:
             try:
                 await _observe_to_completion(self._manager.cancel(turn_id, _TURN_FAILURE_REASON))
             except BaseException as error:
                 primary.add_note(
                     f"additional live voice safety cancellation failure: {type(error).__name__}"
                 )
         await self._terminalize_after_manager(primary, state="cancelled")
 
     async def _terminalize_after_manager(
         self,
         primary: BaseException | None,
         *,
         state: str,
     ) -> None:
         try:
             await self._close_durable(state)
         except BaseException as error:
             if primary is None:
                 primary = error
             else:
                 primary.add_note("additional durable session cleanup failure")
         self._terminal = True
         self._active_turn_id = None
         self._durable_active = False
-        if self._opened_once and self._manager.active is None:
+        if self._manager_context_opened and not self._has_active_context_turn():
             try:
-                await _observe_to_completion(
+                ended = await _observe_to_completion(
                     self._manager.end_context_session(self._context_session_id)
                 )
+                if type(ended) is not bool or not ended:
+                    raise RuntimeError("live_voice_context_end_invalid")
             except BaseException as error:
                 if primary is None:
                     primary = error
                 else:
                     primary.add_note("additional live voice context cleanup failure")
-        if primary is not None and not isinstance(primary, asyncio.CancelledError):
+        if primary is not None:
+            if not isinstance(primary, Exception):
+                raise primary
             raise PermissionError("live_voice_session_persistence_required") from None
 
     def __repr__(self) -> str:
         return "SqlGuestVoiceSessions()"
 
 
 async def _observe_to_completion[ResultT](awaitable: Awaitable[ResultT]) -> ResultT:
-    task = asyncio.ensure_future(awaitable)
+    async def capture_outcome() -> tuple[ResultT | None, BaseException | None]:
+        try:
+            return await awaitable, None
+        except BaseException as error:
+            # Process control must reach the observing caller, not escape an
+            # owned task and stop the event loop before cleanup is observed.
+            return None, error
+
+    task = asyncio.create_task(capture_outcome())
     cancellation: asyncio.CancelledError | None = None
     while not task.done():
         try:
             await asyncio.shield(task)
         except asyncio.CancelledError as error:
             if cancellation is None:
                 cancellation = error
         except BaseException:
             pass
-    try:
-        result = task.result()
-    except BaseException as error:
-        if cancellation is not None:
-            cancellation.add_note(f"live voice owned cleanup failed: {type(error).__name__}")
-            raise cancellation from None
-        raise
+    result, owned_error = task.result()
     if cancellation is not None:
+        if owned_error is not None:
+            cancellation.add_note(f"live voice owned cleanup failed: {type(owned_error).__name__}")
         raise cancellation
-    return result
+    if owned_error is not None:
+        raise owned_error
+    return cast(ResultT, result)
 
 
 def _trusted_now(clock: Any) -> datetime:
     now = clock.now()
     if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
         raise PermissionError("live_voice_clock_invalid")
     return now
 
 
 def _require_uuid(value: object, message: str) -> None:
     if type(value) is not UUID or value.int == 0:
         raise ValueError(message)
 
 
 __all__ = ["SqlGuestVoiceSessions"]
diff --git a/tests/unit/poc/test_installed_live_cloud_admission.py b/tests/unit/poc/test_installed_live_cloud_admission.py
index 884e5d8..055aea0 100644
--- a/tests/unit/poc/test_installed_live_cloud_admission.py
+++ b/tests/unit/poc/test_installed_live_cloud_admission.py
@@ -1,140 +1,143 @@
 from __future__ import annotations
 
 import asyncio
 from datetime import UTC, datetime, timedelta
-from types import SimpleNamespace
 from typing import Any
 from uuid import UUID, uuid4
 
 import pytest
 import tuntun_core.bootstrap.installed_live_cloud as installed_live_cloud
 from tuntun_core.bootstrap.installed_live_cloud import (
     GuestCloudDisclosureCeremony,
     InstalledGuestLiveAdmissionEvidence,
     InstalledGuestLiveAdmissionService,
     InstalledGuestLiveContext,
     ReachyGuestDisclosureCeremonyAdapter,
 )
+from tuntun_core.bootstrap.live_voice import GuestVoiceContextAdmission
 from tuntun_core.domain.profile import (
     GuestConsentPurpose,
     GuestDisclosureChallenge,
     GuestSessionConsentReceipt,
 )
 from tuntun_core.services.identity.guest_cloud_consent import (
     GuestCloudConsentBootstrapResult,
 )
 
 HOUSEHOLD_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
 DEVICE_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
 CONTEXT_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
-CEREMONY_TURN_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
 NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)
 PURPOSES: tuple[GuestConsentPurpose, ...] = (
     "cloud_stt",
     "cloud_reasoning",
     "cloud_tts",
 )
 
 
 class _Resolver:
     def __init__(self, events: list[str]) -> None:
         self.events = events
 
     async def resolve(self) -> InstalledGuestLiveContext:
         self.events.append("resolve")
         return InstalledGuestLiveContext(
             household_id=HOUSEHOLD_ID,
             device_id=DEVICE_ID,
             context_session_id=CONTEXT_ID,
             owner_generation=7,
         )
 
 
 class _Sessions:
     def __init__(
         self,
         events: list[str],
         *,
-        finish_result: object = True,
+        context_result: object = None,
+        abort_result: object = None,
         cleanup_error: BaseException | None = None,
     ) -> None:
         self.events = events
-        self.finish_result = finish_result
+        self.context_result = context_result
+        self.abort_result = abort_result
         self.cleanup_error = cleanup_error
 
-    async def open(
+    async def open_context(
         self,
         household_id: UUID,
-        turn_id: UUID,
         *,
         context_session_id: UUID,
     ) -> object:
-        assert (household_id, turn_id, context_session_id) == (
+        assert (household_id, context_session_id) == (
             HOUSEHOLD_ID,
-            CEREMONY_TURN_ID,
             CONTEXT_ID,
         )
-        self.events.append("open")
-        return SimpleNamespace(
+        self.events.append("open_context")
+        if self.context_result is not None:
+            return self.context_result
+        return GuestVoiceContextAdmission(
             household_id=household_id,
-            turn_id=turn_id,
+            device_id=DEVICE_ID,
             context_session_id=context_session_id,
-            one_turn_context=False,
         )
 
+    async def open(self, *args: object, **kwargs: object) -> object:
+        raise AssertionError("local admission must not open a physical turn")
+
     async def finish(self, turn_id: UUID) -> object:
-        assert turn_id == CEREMONY_TURN_ID
-        self.events.append("finish")
-        return self.finish_result
+        raise AssertionError("local admission must not finish a physical turn")
 
     async def cancel(self, turn_id: UUID, reason: str) -> None:
-        assert turn_id == CEREMONY_TURN_ID
-        assert reason == "installed_guest_cloud_admission_failed"
-        self.events.append("cancel")
+        raise AssertionError("local admission must not cancel a physical turn")
+
+    async def abort_context(self) -> object:
+        self.events.append("abort_context")
         if self.cleanup_error is not None:
             raise self.cleanup_error
+        return self.abort_result
 
     async def close_context(self) -> bool:
         self.events.append("close")
         if self.cleanup_error is not None:
             raise self.cleanup_error
         return True
 
 
 class _SessionFactory:
     def __init__(self, events: list[str], sessions: _Sessions) -> None:
         self.events = events
         self.sessions = sessions
 
     def __call__(self, context: InstalledGuestLiveContext) -> _Sessions:
         assert context.household_id == HOUSEHOLD_ID
         assert context.device_id == DEVICE_ID
         assert context.context_session_id == CONTEXT_ID
         self.events.append("session_factory")
         return self.sessions
 
 
 class _Responder:
     async def respond_to_challenge(self, challenge: GuestDisclosureChallenge) -> str:
         del challenge
         return "haan"
 
 
 class _PresentationSource:
     def __init__(
         self,
         presentations: tuple[tuple[GuestConsentPurpose, UUID], ...],
     ) -> None:
         self._presentations = presentations
 
     async def present_disclosure(
         self,
         *,
         household_id: UUID,
         session_id: UUID,
         purpose: GuestConsentPurpose,
         disclosure_version: str,
     ) -> UUID:
         assert household_id == HOUSEHOLD_ID
         assert session_id == CONTEXT_ID
         assert disclosure_version == "phase1-disclosure-v1"
@@ -730,269 +733,347 @@ def _consent_result(
         )
         challenges.append(challenge)
         receipts.append(
             GuestSessionConsentReceipt(
                 id=uuid4(),
                 household_id=HOUSEHOLD_ID,
                 session_id=CONTEXT_ID,
                 challenge_id=challenge_id,
                 presentation_receipt_id=presentation_id,
                 purpose=purpose,
                 disclosure_version="phase1-disclosure-v1",
                 granted=True,
                 issued_at=NOW,
                 expires_at=NOW + timedelta(minutes=5),
                 revoked_at=None,
                 commitment_key_id="receipt-v1",
                 receipt_hmac=b"r" * 32,
             )
         )
     return GuestCloudConsentBootstrapResult(tuple(challenges), tuple(receipts))
 
 
 def _service(
     *,
     events: list[str],
     sessions: _Sessions,
     collector_failure: BaseException | None = None,
     consent_failure: BaseException | None = None,
     consent_result: GuestCloudConsentBootstrapResult | None = None,
 ) -> InstalledGuestLiveAdmissionService:
     presentations = _presentations()
     return InstalledGuestLiveAdmissionService(
         context_resolver=_Resolver(events),
         session_factory=_SessionFactory(events, sessions),
         disclosure_collector=_Collector(
             events,
             presentations,
             failure=collector_failure,
         ),
         guest_cloud_consents=_Consents(
             events,
             consent_result or _consent_result(presentations),
             failure=consent_failure,
         ),
         clock=_Clock(),
-        ceremony_turn_id_factory=lambda: CEREMONY_TURN_ID,
     )
 
 
 @pytest.mark.asyncio
-async def test_admission_finishes_provider_free_ceremony_before_returning() -> None:
+async def test_admission_uses_only_provider_free_context_before_returning() -> None:
     events: list[str] = []
     sessions = _Sessions(events)
     admission = await _service(events=events, sessions=sessions).admit()
 
-    assert events == ["resolve", "session_factory", "open", "collect", "consent", "finish"]
+    assert events == ["resolve", "session_factory", "open_context", "collect", "consent"]
     assert admission.sessions is sessions
     assert type(admission.evidence) is InstalledGuestLiveAdmissionEvidence
     evidence = admission.evidence
     assert evidence.household_id == HOUSEHOLD_ID
     assert evidence.device_id == DEVICE_ID
     assert evidence.context_session_id == CONTEXT_ID
     assert evidence.owner_generation == 7
     assert evidence.disclosure_version == "phase1-disclosure-v1"
     assert len(evidence.consent_receipt_ids) == 3
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("failure_at", ("collector", "consent"))
 async def test_admission_failure_cancels_ceremony_and_is_content_free(
     failure_at: str,
 ) -> None:
     events: list[str] = []
     sessions = _Sessions(events)
     service = _service(
         events=events,
         sessions=sessions,
         collector_failure=(OSError("private-edge-address") if failure_at == "collector" else None),
         consent_failure=(OSError("private-database-path") if failure_at == "consent" else None),
     )
 
     with pytest.raises(PermissionError) as captured:
         await service.admit()
 
     assert str(captured.value) == "installed_guest_cloud_admission_unavailable"
     assert "private" not in repr(captured.value)
-    assert events[-1] == "cancel"
+    assert events[-1] == "abort_context"
     assert "finish" not in events
 
 
 @pytest.mark.asyncio
 async def test_admission_preserves_cancellation_while_observing_session_cleanup() -> None:
     events: list[str] = []
     sessions = _Sessions(events)
     service = _service(
         events=events,
         sessions=sessions,
         collector_failure=asyncio.CancelledError(),
     )
 
     with pytest.raises(asyncio.CancelledError):
         await service.admit()
 
-    assert events[-1] == "cancel"
+    assert events[-1] == "abort_context"
 
 
 @pytest.mark.asyncio
 async def test_admission_preserves_process_control_exceptions_after_cleanup() -> None:
     events: list[str] = []
     sessions = _Sessions(events)
     service = _service(
         events=events,
         sessions=sessions,
         collector_failure=SystemExit(9),
     )
 
     with pytest.raises(SystemExit, match="9"):
         await service.admit()
 
-    assert events[-1] == "cancel"
+    assert events[-1] == "abort_context"
 
 
 @pytest.mark.asyncio
-async def test_admission_rejects_incomplete_finish_and_attempts_terminal_cleanup() -> None:
+@pytest.mark.parametrize(
+    "context_result",
+    (
+        object(),
+        GuestVoiceContextAdmission(UUID(int=99), DEVICE_ID, CONTEXT_ID),
+        GuestVoiceContextAdmission(HOUSEHOLD_ID, UUID(int=99), CONTEXT_ID),
+        GuestVoiceContextAdmission(HOUSEHOLD_ID, DEVICE_ID, UUID(int=99)),
+    ),
+)
+async def test_admission_rejects_malformed_context_and_attempts_abort(
+    context_result: object,
+) -> None:
     events: list[str] = []
-    sessions = _Sessions(events, finish_result=False)
+    sessions = _Sessions(events, context_result=context_result)
 
     with pytest.raises(
         PermissionError,
         match="^installed_guest_cloud_admission_unavailable$",
     ):
         await _service(events=events, sessions=sessions).admit()
 
-    assert events[-2:] == ["finish", "cancel"]
+    assert events == ["resolve", "session_factory", "open_context", "abort_context"]
 
 
 @pytest.mark.asyncio
 async def test_admission_cleanup_failure_never_replaces_or_leaks_primary_failure() -> None:
     events: list[str] = []
     sessions = _Sessions(
         events,
         cleanup_error=OSError("private-cleanup-path"),
     )
     service = _service(
         events=events,
         sessions=sessions,
         collector_failure=ValueError("private-input"),
     )
 
     with pytest.raises(PermissionError) as captured:
         await service.admit()
 
     assert str(captured.value) == "installed_guest_cloud_admission_unavailable"
     assert "private" not in repr(captured.value)
-    assert events[-1] == "cancel"
+    assert events[-1] == "abort_context"
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("abort_result", (False, True, object()))
+async def test_admission_rejects_invalid_abort_result_and_preserves_primary(
+    abort_result: object,
+) -> None:
+    events: list[str] = []
+    sessions = _Sessions(events, abort_result=abort_result)
+    failure = asyncio.CancelledError("caller cancelled")
+    with pytest.raises(asyncio.CancelledError) as captured:
+        await _service(events=events, sessions=sessions, collector_failure=failure).admit()
+    assert captured.value is failure
+    assert "installed guest cloud admission cleanup failed" in failure.__notes__
+    assert events[-1] == "abort_context"
+
+
+@pytest.mark.asyncio
+async def test_admission_observes_abort_to_completion_under_repeated_cancellation() -> None:
+    started, release = asyncio.Event(), asyncio.Event()
+    events: list[str] = []
+
+    class GatedSessions(_Sessions):
+        async def abort_context(self) -> None:
+            self.events.append("abort_started")
+            started.set()
+            await release.wait()
+            self.events.append("abort_finished")
+
+    failure = asyncio.CancelledError("primary cancellation")
+    service = _service(events=events, sessions=GatedSessions(events), collector_failure=failure)
+    task = asyncio.create_task(service.admit())
+    try:
+        await asyncio.wait_for(started.wait(), 2)
+        task.cancel("second cancellation")
+        await asyncio.sleep(0)
+        assert not task.done()
+        release.set()
+        with pytest.raises(asyncio.CancelledError) as captured:
+            await task
+        assert captured.value is failure
+        assert events[-1] == "abort_finished"
+    finally:
+        release.set()
+        if not task.done():
+            task.cancel()
+        await asyncio.gather(task, return_exceptions=True)
+
+
+@pytest.mark.parametrize("field", ("household_id", "device_id", "context_session_id"))
+@pytest.mark.parametrize("value", (UUID(int=0), "00000000-0000-0000-0000-000000000001", 1))
+def test_context_admission_requires_exact_nonzero_uuid(field: str, value: object) -> None:
+    fields: dict[str, Any] = {
+        "household_id": HOUSEHOLD_ID,
+        "device_id": DEVICE_ID,
+        "context_session_id": CONTEXT_ID,
+    }
+    fields[field] = value
+    with pytest.raises(ValueError, match="live_voice_context_admission_invalid"):
+        GuestVoiceContextAdmission(**fields)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "method", ("open_context", "abort_context", "open", "finish", "cancel", "close_context")
+)
+async def test_admission_requires_both_context_and_turn_session_ports(method: str) -> None:
+    events: list[str] = []
+    sessions = _Sessions(events)
+    setattr(sessions, method, None)
+    with pytest.raises(PermissionError, match="installed_guest_cloud_admission_unavailable"):
+        await _service(events=events, sessions=sessions).admit()
+    assert events == ["resolve", "session_factory"]
 
 
 @pytest.mark.asyncio
 async def test_admission_rejects_revoked_consent_evidence_and_cancels_context() -> None:
     events: list[str] = []
     sessions = _Sessions(events)
     presentations = _presentations()
     valid = _consent_result(presentations)
     revoked = valid.receipts[0].model_copy(update={"revoked_at": NOW})
     result = GuestCloudConsentBootstrapResult(
         valid.challenges,
         (revoked, valid.receipts[1], valid.receipts[2]),
     )
     service = InstalledGuestLiveAdmissionService(
         context_resolver=_Resolver(events),
         session_factory=_SessionFactory(events, sessions),
         disclosure_collector=_Collector(events, presentations),
         guest_cloud_consents=_Consents(events, result),
         clock=_Clock(),
-        ceremony_turn_id_factory=lambda: CEREMONY_TURN_ID,
     )
 
     with pytest.raises(
         PermissionError,
         match="^installed_guest_cloud_admission_unavailable$",
     ):
         await service.admit()
 
-    assert events[-1] == "cancel"
+    assert events[-1] == "abort_context"
     assert "finish" not in events
 
 
 @pytest.mark.asyncio
 async def test_admission_timeout_is_content_free_and_cancels_open_session(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     class BlockingCollector(_Collector):
         async def collect(self, **kwargs: object) -> GuestCloudDisclosureCeremony:
             del kwargs
             self.events.append("collect")
             await asyncio.Event().wait()
             raise AssertionError("unreachable")
 
     events: list[str] = []
     sessions = _Sessions(events)
     presentations = _presentations()
     monkeypatch.setattr(installed_live_cloud, "_ADMISSION_TIMEOUT_SECONDS", 0.01)
     service = InstalledGuestLiveAdmissionService(
         context_resolver=_Resolver(events),
         session_factory=_SessionFactory(events, sessions),
         disclosure_collector=BlockingCollector(events, presentations),
         guest_cloud_consents=_Consents(events, _consent_result(presentations)),
         clock=_Clock(),
-        ceremony_turn_id_factory=lambda: CEREMONY_TURN_ID,
     )
 
     with pytest.raises(PermissionError) as captured:
         await service.admit()
 
     assert str(captured.value) == "installed_guest_cloud_admission_unavailable"
-    assert events[-1] == "cancel"
+    assert events[-1] == "abort_context"
 
 
 @pytest.mark.parametrize(
     "dependency",
     (
         "context_resolver",
         "session_factory",
         "disclosure_collector",
         "guest_cloud_consents",
         "clock",
-        "ceremony_turn_id_factory",
     ),
 )
 def test_admission_rejects_missing_dependencies(dependency: str) -> None:
     events: list[str] = []
     sessions = _Sessions(events)
     values: dict[str, Any] = {
         "context_resolver": _Resolver(events),
         "session_factory": _SessionFactory(events, sessions),
         "disclosure_collector": _Collector(events, _presentations()),
         "guest_cloud_consents": _Consents(events, _consent_result(_presentations())),
         "clock": _Clock(),
-        "ceremony_turn_id_factory": lambda: CEREMONY_TURN_ID,
     }
     values[dependency] = object()
 
     with pytest.raises(TypeError, match="^installed guest cloud admission dependency required$"):
         InstalledGuestLiveAdmissionService(**values)
 
 
-def test_admission_rejects_async_id_and_session_factories() -> None:
+def test_admission_rejects_async_session_factories() -> None:
     class AsyncFactory:
         async def __call__(self, *_args: object) -> object:
             return object()
 
     events: list[str] = []
     sessions = _Sessions(events)
     values: dict[str, Any] = {
         "context_resolver": _Resolver(events),
         "session_factory": _SessionFactory(events, sessions),
         "disclosure_collector": _Collector(events, _presentations()),
         "guest_cloud_consents": _Consents(events, _consent_result(_presentations())),
         "clock": _Clock(),
-        "ceremony_turn_id_factory": lambda: CEREMONY_TURN_ID,
     }
-    for dependency in ("session_factory", "ceremony_turn_id_factory"):
+    for dependency in ("session_factory",):
         rejected = dict(values)
         rejected[dependency] = AsyncFactory()
         with pytest.raises(
             TypeError,
             match="^installed guest cloud admission dependency required$",
         ):
             InstalledGuestLiveAdmissionService(**rejected)
diff --git a/tests/unit/poc/test_installed_live_cloud_production.py b/tests/unit/poc/test_installed_live_cloud_production.py
index b561cad..c2772bd 100644
--- a/tests/unit/poc/test_installed_live_cloud_production.py
+++ b/tests/unit/poc/test_installed_live_cloud_production.py
@@ -259,90 +259,246 @@ def _source_access(guard: _Guard, store: _Store) -> _InstalledAccess:
             models=Path("/private/tmp/Tuntun/models"),
         ),
         engine=cast(Any, object()),
         uow_factory=cast(Any, object()),
         clock=cast(Any, object()),
         task1_keys=cast(Any, object()),
         runtime_identities=cast(Any, object()),
         policy_guard=cast(Any, guard),
         evidence_store=cast(Any, store),
     )
 
 
 def _pair_access(guard: _Guard, store: object) -> _InstalledAccess:
     return _InstalledAccess(
         paths=cast(Any, object()),
         engine=cast(Any, object()),
         uow_factory=cast(Any, object()),
         clock=cast(Any, _NowClock()),
         task1_keys=cast(Any, object()),
         runtime_identities=cast(Any, object()),
         policy_guard=cast(Any, guard),
         evidence_store=cast(Any, store),
     )
 
 
 @pytest.mark.asyncio
 async def test_current_activation_read_binds_one_atomic_pair_between_policy_reads() -> None:
     policy = _policy()
     stt, tts = _speech_pair(policy)
     store = _PairStore(
         (
             encode_cloud_stt_activation_evidence(stt),
             encode_cloud_tts_activation_evidence(tts),
         )
     )
 
     current = await _read_current_openai_speech_activation(
         _pair_access(_Guard(policy, policy), store)
     )
 
     assert current.stt == stt
     assert current.tts == tts
     assert store.reads == 1
 
 
+@pytest.mark.asyncio
+async def test_current_activation_recheck_accepts_same_authority_with_advancing_clock() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    store = _PairStore(
+        (
+            encode_cloud_stt_activation_evidence(stt),
+            encode_cloud_tts_activation_evidence(tts),
+        )
+    )
+    access = _pair_access(_Guard(policy, policy, policy, policy), store)
+    expected = await _read_current_openai_speech_activation(access)
+
+    class LaterClock:
+        def now(self) -> datetime:
+            return NOW + timedelta(seconds=1)
+
+    access = replace(access, clock=cast(Any, LaterClock()))
+    actual = await _read_current_openai_speech_activation(access, expected=expected)
+
+    assert actual.observed_at == NOW + timedelta(seconds=1)
+    assert actual.authority_id == expected.authority_id
+    assert actual.stt == expected.stt
+    assert actual.tts == expected.tts
+    assert store.reads == 2
+
+
+@pytest.mark.asyncio
+async def test_current_activation_recheck_accepts_equal_time() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    store = _PairStore(
+        (
+            encode_cloud_stt_activation_evidence(stt),
+            encode_cloud_tts_activation_evidence(tts),
+        )
+    )
+    access = _pair_access(_Guard(policy, policy, policy, policy), store)
+    expected = await _read_current_openai_speech_activation(access)
+
+    actual = await _read_current_openai_speech_activation(access, expected=expected)
+
+    assert actual == expected
+    assert store.reads == 2
+
+
+@pytest.mark.asyncio
+async def test_current_activation_recheck_rejects_backwards_time() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    store = _PairStore(
+        (
+            encode_cloud_stt_activation_evidence(stt),
+            encode_cloud_tts_activation_evidence(tts),
+        )
+    )
+    access = _pair_access(_Guard(policy, policy, policy, policy), store)
+
+    class AdmissionClock:
+        def now(self) -> datetime:
+            return NOW + timedelta(seconds=2)
+
+    access = replace(access, clock=cast(Any, AdmissionClock()))
+    expected = await _read_current_openai_speech_activation(access)
+
+    class EarlierClock:
+        def now(self) -> datetime:
+            return NOW + timedelta(seconds=1)
+
+    access = replace(access, clock=cast(Any, EarlierClock()))
+    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
+        await _read_current_openai_speech_activation(access, expected=expected)
+
+    assert store.reads == 2
+
+
+@pytest.mark.asyncio
+async def test_current_activation_recheck_rejects_receipt_expiry() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    store = _PairStore(
+        (
+            encode_cloud_stt_activation_evidence(stt),
+            encode_cloud_tts_activation_evidence(tts),
+        )
+    )
+    access = _pair_access(_Guard(policy, policy, policy, policy), store)
+    expected = await _read_current_openai_speech_activation(access)
+
+    class ExpiryClock:
+        def now(self) -> datetime:
+            return NOW + timedelta(minutes=5)
+
+    access = replace(access, clock=cast(Any, ExpiryClock()))
+    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
+        await _read_current_openai_speech_activation(access, expected=expected)
+
+    assert store.reads == 2
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("replacement", ("pair", "policy"), ids=("pair", "policy"))
+async def test_current_activation_recheck_rejects_valid_replacement(
+    replacement: str,
+) -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    expected = await _read_current_openai_speech_activation(
+        _pair_access(
+            _Guard(policy, policy),
+            _PairStore(
+                (
+                    encode_cloud_stt_activation_evidence(stt),
+                    encode_cloud_tts_activation_evidence(tts),
+                )
+            ),
+        )
+    )
+    if replacement == "pair":
+        current_policy = policy
+        current_stt = replace(stt, receipt_id=UUID(int=201))
+        current_tts = replace(tts, receipt_id=UUID(int=202))
+    else:
+        current_policy = _policy(review_version=policy.review_version + 1)
+        current_stt, current_tts = _speech_pair(current_policy)
+    store = _PairStore(
+        (
+            encode_cloud_stt_activation_evidence(current_stt),
+            encode_cloud_tts_activation_evidence(current_tts),
+        )
+    )
+
+    with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
+        await _read_current_openai_speech_activation(
+            _pair_access(_Guard(current_policy, current_policy), store),
+            expected=expected,
+        )
+
+    assert store.reads == 1
+
+
+def test_same_activation_rejects_each_changed_authority_field() -> None:
+    policy = _policy()
+    stt, tts = _speech_pair(policy)
+    current = _current_openai_speech_activation(policy, stt, tts, observed_at=NOW)
+
+    for changed in (
+        replace(current, authority_id="openai-speech:" + "0" * 64),
+        replace(current, generation=current.generation + 1),
+        replace(current, policy=replace(current.policy, review_version=8)),
+        replace(current, stt=replace(current.stt, request_capture_sha256_b64=_sha(7))),
+        replace(current, tts=replace(current.tts, pcm_capture_sha256_b64=_sha(8))),
+    ):
+        assert not installed_production._same_activation(current, changed)
+
+
 @pytest.mark.asyncio
 async def test_current_activation_read_rejects_policy_drift_after_atomic_pair() -> None:
     policy = _policy()
     stt, tts = _speech_pair(policy)
     store = _PairStore(
         (
             encode_cloud_stt_activation_evidence(stt),
             encode_cloud_tts_activation_evidence(tts),
         )
     )
 
     with pytest.raises(PermissionError, match="installed_live_cloud_evidence_unavailable"):
         await _read_current_openai_speech_activation(
             _pair_access(
                 _Guard(policy, _policy(review_version=policy.review_version + 1)),
                 store,
             )
         )
 
 
 @pytest.mark.asyncio
 async def test_current_activation_read_preserves_cancellation() -> None:
     policy = _policy()
 
     with pytest.raises(asyncio.CancelledError):
         await _read_current_openai_speech_activation(
             _pair_access(_Guard(policy), _CancellingPairStore())
         )
 
 
 @pytest.mark.asyncio
 async def test_policy_bound_source_rereads_policy_around_exact_evidence() -> None:
     policy = _policy()
     stt, tts = _speech_pair(policy)
     expected = _current_openai_speech_activation(policy, stt, tts, observed_at=NOW)
     raw = encode_cloud_stt_activation_evidence(stt)
     store = _Store(raw)
     source = _PolicyBoundActivationEvidenceSource(
         _source_access(_Guard(policy, policy), store),
         expected,
     )
 
     assert await source.read_current("provider.openai.cloud_stt.activation.current") == raw
     assert store.keys == ["provider.openai.cloud_stt.activation.current"]
 
diff --git a/tests/unit/poc/test_reachy_a05_cli.py b/tests/unit/poc/test_reachy_a05_cli.py
index 63cd2a1..54493df 100644
--- a/tests/unit/poc/test_reachy_a05_cli.py
+++ b/tests/unit/poc/test_reachy_a05_cli.py
@@ -2,106 +2,115 @@ from __future__ import annotations
 
 import hashlib
 import json
 import zipfile
 from io import BytesIO
 from pathlib import Path
 
 import pytest
 import tuntun_core.cli.commands.reachy as reachy_commands
 from tuntun_contracts.base import JCS_MAX_SAFE_INTEGER, canonical_mapping_bytes
 from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
 from tuntun_core.adapters.reachy.deploy_a05 import (
     ReachyA05BundleDescriptor,
     ReachyA05DeploymentError,
     ReachyA05DeploymentResult,
 )
 from tuntun_core.cli.main import app
 from typer.testing import CliRunner
 
 from scripts.build_reachy_a05_bundle import build_reachy_a05_bundle
 
 RUNTIME_PACKAGES = (
     {"name": "python", "version": "3.12.8"},
     {"name": "reachy-mini", "version": "1.2.3"},
     {"name": "websockets", "version": "15.0.1"},
 )
 RUNTIME_INVENTORY_SHA256 = hashlib.sha256(
     canonical_mapping_bytes({"runtime_packages": RUNTIME_PACKAGES})
 ).hexdigest()
 EDGE_PTT_MODULE = (
     b"def main():\n"
     b"    return 0\n\n"
     b"def ptt():\n"
     b"    raise SystemExit(main())\n\n"
     b'if __name__ == "__main__":\n'
     b"    raise SystemExit(main())\n"
 )
 EDGE_WAKE_MODULE = (
     b"def main():\n"
     b"    return 0\n\n"
     b"def wake():\n"
     b"    raise SystemExit(main())\n\n"
     b'if __name__ == "__main__":\n'
     b"    raise SystemExit(main())\n"
 )
+EDGE_WAKE_PLAYBACK_MODULE = (
+    b"def main():\n"
+    b"    return 0\n\n"
+    b"def wake_playback():\n"
+    b"    raise SystemExit(main())\n\n"
+    b'if __name__ == "__main__":\n'
+    b"    raise SystemExit(main())\n"
+)
 
 
 def _wheel_bytes(
     distribution: str,
 ) -> bytes:
     output = BytesIO()
     wheel_metadata = (
         b"Wheel-Version: 1.0\nGenerator: tuntun-test\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
     )
     with zipfile.ZipFile(output, "w") as archive:
         archive.writestr(f"{distribution}-0.1.0.dev0.dist-info/WHEEL", wheel_metadata)
         archive.writestr(f"{distribution}/__init__.py", b"")
         if distribution == "tuntun_edge":
             archive.writestr("tuntun_edge/cli/__init__.py", b"")
             archive.writestr("tuntun_edge/cli/ptt.py", EDGE_PTT_MODULE)
             archive.writestr("tuntun_edge/cli/wake.py", EDGE_WAKE_MODULE)
+            archive.writestr("tuntun_edge/cli/wake_playback.py", EDGE_WAKE_PLAYBACK_MODULE)
     return output.getvalue()
 
 
 def _write_project_wheels(tmp_path: Path) -> tuple[Path, Path]:
     contracts = tmp_path / "tuntun_contracts-0.1.0.dev0-py3-none-any.whl"
     edge = tmp_path / "tuntun_edge-0.1.0.dev0-py3-none-any.whl"
     contracts.write_bytes(_wheel_bytes("tuntun_contracts"))
     edge.write_bytes(_wheel_bytes("tuntun_edge"))
     return contracts, edge
 
 
 def _write_bundle(tmp_path: Path) -> tuple[Path, str]:
     contracts, edge = _write_project_wheels(tmp_path)
     built = build_reachy_a05_bundle(
         wheel_paths=(contracts, edge),
         runtime_python_executable="/venvs/apps_venv/bin/python3",
         source_commit="a" * 40,
         capability_report_sha256="c" * 64,
         commissioning_state_sha256="d" * 64,
         runtime_inventory_sha256=RUNTIME_INVENTORY_SHA256,
         runtime_packages=RUNTIME_PACKAGES,
         dispatcher_sha256="f" * 64,
     )
     bundle = tmp_path / "reachy-a05-bundle.zip"
     bundle.write_bytes(built.archive_bytes)
     Path(str(bundle) + ".json").write_text(
         json.dumps(built.descriptor.model_dump(mode="python"), sort_keys=True),
         encoding="utf-8",
     )
     return bundle, built.bundle_sha256
 
 
 def _write_decommission_proof(tmp_path: Path) -> tuple[Path, bytes]:
     raw = b'{"fixture":"signed-proof-boundary"}'
     path = tmp_path / "reachy-a05-decommission-proof.json"
     path.write_bytes(raw)
     path.chmod(0o600)
     return path, raw
 
 
 def _write_decommission_verifier_key(tmp_path: Path) -> tuple[Path, bytes]:
     raw = b"K" * 32
     path = tmp_path / "reachy-a05-decommission-verifier.pub"
     path.write_bytes(raw)
     path.chmod(0o600)

diff --git a/tests/integration/test_managed_reachy_ptt_cleanup.py b/tests/integration/test_managed_reachy_ptt_cleanup.py
new file mode 100644
index 0000000..44b24d3
--- /dev/null
+++ b/tests/integration/test_managed_reachy_ptt_cleanup.py
@@ -0,0 +1,724 @@
+from __future__ import annotations
+
+import asyncio
+import traceback
+from collections.abc import AsyncIterator
+from contextlib import asynccontextmanager
+from dataclasses import dataclass
+from pathlib import Path
+from typing import Any
+from uuid import UUID
+
+import pytest
+import tuntun_core.adapters.reachy.production_ptt as production_ptt
+from tuntun_contracts.poc.framing import (
+    PttErrorReason,
+    PttSafetyReceipt,
+    PttSessionOutcome,
+)
+from tuntun_core.adapters.openai.poc_voice import (
+    OpenAITurnTransport,
+    _OpenAITurnFinalizer,
+)
+from tuntun_core.adapters.reachy.production_ptt import (
+    ReachyA05TalkRuntime,
+    ReachyLivePttSafetyAuthority,
+    ReachyLiveVoiceTurn,
+)
+from tuntun_core.bootstrap.live_cloud_poc import (
+    LiveCloudPocDependencies,
+    run_live_cloud_reachy_managed,
+)
+from tuntun_core.bootstrap.managed_live_cloud import (
+    LiveCloudAdmission,
+    ManagedLiveCloudComposition,
+)
+
+from tests.fixtures.reachy_a05_commissioning import (
+    private_repository,
+    publish_state_with_status,
+)
+
+
+class _Ready:
+    def require_ready(self) -> None:
+        return None
+
+
+class _Production:
+    def __init__(self, events: list[str]) -> None:
+        self.events = events
+        self.readiness_dependencies = (_Ready(),)
+        self.stopped = False
+
+    async def start(self) -> None:
+        self.events.append("production.start")
+
+    async def stop(self) -> None:
+        self.events.append("production.stop")
+        self.stopped = True
+
+
+class _ContextSessions:
+    def __init__(self, events: list[str]) -> None:
+        self.events = events
+        self.closed = False
+
+    async def close_context(self) -> bool:
+        self.events.append("context.close")
+        self.closed = True
+        return True
+
+
+class _ProviderClient:
+    def __init__(
+        self,
+        events: list[str],
+        *,
+        close_error: BaseException | None = None,
+    ) -> None:
+        self.events = events
+        self.close_error = close_error
+        self.close_entered = asyncio.Event()
+        self.close_release = asyncio.Event()
+        self.closed = False
+        self.close_calls = 0
+
+    async def close(self) -> None:
+        self.close_calls += 1
+        self.events.append("provider.close.enter")
+        self.close_entered.set()
+        await self.close_release.wait()
+        if self.close_error is not None:
+            raise self.close_error
+        self.closed = True
+        self.events.append("provider.close.complete")
+
+
+class _Bridge:
+    def __init__(
+        self,
+        events: list[str],
+        *,
+        close_error: BaseException | None = None,
+    ) -> None:
+        self.events = events
+        self.close_error = close_error
+        self._turn_id: UUID | None = None
+        self._outcome: PttSessionOutcome | None = None
+        self._receipt: PttSafetyReceipt | None = None
+        self.close_calls = 0
+        self.close_entered = asyncio.Event()
+        self.close_release = asyncio.Event()
+        self.close_release.set()
+
+    @property
+    def final_outcome(self) -> PttSessionOutcome | None:
+        return self._outcome
+
+    @property
+    def final_safety_receipt(self) -> PttSafetyReceipt | None:
+        return self._receipt
+
+    async def close(
+        self,
+        *,
+        reason: PttErrorReason = PttErrorReason.TURN_CANCELLED,
+    ) -> None:
+        del reason
+        self.close_calls += 1
+        if self._receipt is None:
+            assert self._turn_id is not None
+            self.events.append("bridge.safety.close")
+            self._outcome = PttSessionOutcome.CANCELLED
+            self._receipt = PttSafetyReceipt(
+                turn_id=self._turn_id,
+                new_capture_rejected=True,
+                recording_stopped=True,
+                playback_stopped=True,
+                motion_stopped=True,
+                audio_reactive_disabled=True,
+                owned_buffers_cleared=True,
+            )
+        else:
+            self.events.append("bridge.close.enter")
+            self.close_entered.set()
+            await self.close_release.wait()
+            if self.close_error is not None:
+                raise self.close_error
+            self.events.append("bridge.close")
+
+
+class _Pipeline:
+    def __init__(self, clock: Any) -> None:
+        self.clock = clock
+
+    def run(self, _captured: object) -> AsyncIterator[object]:
+        raise AssertionError("completed supervisor must not run the provider pipeline")
+
+    async def observe_quarantine(self, *, deadline: float) -> bool:
+        del deadline
+        return True
+
+
+class _TurnSessions:
+    def __init__(
+        self,
+        events: list[str],
+        authority: ReachyLivePttSafetyAuthority,
+    ) -> None:
+        self.events = events
+        self.authority = authority
+        self.terminal = False
+
+    async def finish(self, turn_id: UUID) -> bool:
+        await self.authority.stop_all(turn_id)
+        self.events.append("session.finish")
+        self.terminal = True
+        return True
+
+    async def cancel(self, turn_id: UUID, reason: str) -> None:
+        del reason
+        await self.authority.stop_all(turn_id)
+        self.events.append("session.cancel")
+        self.terminal = True
+
+
+class _Factory:
+    def __init__(
+        self,
+        events: list[str],
+        authority: ReachyLivePttSafetyAuthority,
+        client: _ProviderClient,
+        sessions: _TurnSessions,
+    ) -> None:
+        self.events = events
+        self.authority = authority
+        self.client = client
+        self.sessions = sessions
+        self.binding_released = False
+        self.release_entered = asyncio.Event()
+        self.release_release = asyncio.Event()
+        self.release_release.set()
+        self.release_error: BaseException | None = None
+
+    @asynccontextmanager
+    async def bind_live_ptt_bridge(
+        self,
+        *,
+        turn_id: UUID,
+        bridge: _Bridge,
+    ) -> AsyncIterator[None]:
+        bridge._turn_id = turn_id
+        binding = self.authority.bind(turn_id=turn_id, bridge=bridge)
+        await binding.__aenter__()
+        try:
+            yield
+        finally:
+            self.events.append("binding.release.enter")
+            self.release_entered.set()
+            await self.release_release.wait()
+            try:
+                await binding.__aexit__(None, None, None)
+            finally:
+                self.events.append("binding.release")
+                self.binding_released = True
+            if self.release_error is not None:
+                raise self.release_error
+
+    async def open(self, *, turn_id: UUID, clock: Any) -> ReachyLiveVoiceTurn:
+        transport = OpenAITurnTransport(self.client, turn_id=turn_id)
+        finalizer = _OpenAITurnFinalizer(
+            transport=transport,
+            sessions=self.sessions,
+            turn_id=turn_id,
+        )
+        return ReachyLiveVoiceTurn(
+            pipeline=_Pipeline(clock),  # type: ignore[arg-type]
+            provider_cancellation=transport,
+            finalizer=finalizer.finalize,
+        )
+
+
+async def _event_loop_barrier() -> None:
+    loop = asyncio.get_running_loop()
+    reached = loop.create_future()
+    loop.call_soon(reached.set_result, None)
+    await reached
+
+
+@dataclass(slots=True)
+class _Case:
+    authority: ReachyLivePttSafetyAuthority
+    bridge: _Bridge
+    client: _ProviderClient
+    context_sessions: _ContextSessions
+    events: list[str]
+    factory: _Factory
+    production: _Production
+    task: asyncio.Task[list[PttSessionOutcome]]
+    turn_sessions: _TurnSessions
+
+
+def _start_case(
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+    *,
+    client_error: BaseException | None = None,
+    bridge_error: BaseException | None = None,
+    operation_error: BaseException | None = None,
+    release_error: BaseException | None = None,
+) -> _Case:
+    events: list[str] = []
+    repository = private_repository(tmp_path)
+    publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
+    authority = ReachyLivePttSafetyAuthority()
+    client = _ProviderClient(events, close_error=client_error)
+    client.close_release.set()
+    turn_sessions = _TurnSessions(events, authority)
+    factory = _Factory(events, authority, client, turn_sessions)
+    factory.release_error = release_error
+    bridge = _Bridge(events, close_error=bridge_error)
+    production = _Production(events)
+    context_sessions = _ContextSessions(events)
+
+    async def connect(*_args: object, **_kwargs: object) -> _Bridge:
+        return bridge
+
+    class Supervisor:
+        def __init__(self, **_kwargs: object) -> None:
+            pass
+
+        async def run(self, _turn_id: UUID) -> PttSessionOutcome:
+            if operation_error is not None:
+                raise operation_error
+            return PttSessionOutcome.COMPLETED
+
+    def build() -> _Production:
+        return production
+
+    async def admit(candidate: _Production) -> LiveCloudAdmission:
+        assert candidate is production
+        return LiveCloudAdmission(evidence=object(), sessions=context_sessions)
+
+    async def compose(
+        candidate: _Production,
+        admission: LiveCloudAdmission,
+    ) -> ManagedLiveCloudComposition:
+        assert candidate is production
+        assert admission.sessions is context_sessions
+        return ManagedLiveCloudComposition(factory=factory)
+
+    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
+    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
+    dependencies = LiveCloudPocDependencies(
+        build_provider_free_container=build,
+        admit_before_provider=admit,
+        compose_after_admission=compose,
+    )
+    task = asyncio.create_task(
+        run_live_cloud_reachy_managed(
+            dependencies,
+            runtime=ReachyA05TalkRuntime(repository),
+            turns=1,
+        ),
+        name="test-managed-reachy-cleanup",
+    )
+    return _Case(
+        authority=authority,
+        bridge=bridge,
+        client=client,
+        context_sessions=context_sessions,
+        events=events,
+        factory=factory,
+        production=production,
+        task=task,
+        turn_sessions=turn_sessions,
+    )
+
+
+async def _drain_case(case: _Case) -> None:
+    case.client.close_release.set()
+    case.bridge.close_release.set()
+    case.factory.release_release.set()
+    if not case.task.done():
+        await asyncio.gather(case.task, return_exceptions=True)
+
+
+def _assert_no_live_cleanup_task() -> None:
+    current = asyncio.current_task()
+    assert not [
+        task
+        for task in asyncio.all_tasks()
+        if task is not current
+        and not task.done()
+        and (
+            task.get_name() == "reachy-ptt-turn-cleanup"
+            or task.get_name().startswith("reachy_live_ptt_close:")
+        )
+    ]
+
+
+@pytest.mark.asyncio
+async def test_managed_reachy_cancellation_waits_for_owned_provider_cleanup(
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    case = _start_case(tmp_path, monkeypatch)
+    case.client.close_release.clear()
+    await case.client.close_entered.wait()
+    case.task.cancel()
+    try:
+        await _event_loop_barrier()
+        assert not case.task.done()
+        assert case.client.closed is False
+        assert case.turn_sessions.terminal is False
+        assert case.bridge.final_safety_receipt is None
+        assert case.factory.binding_released is False
+        assert case.context_sessions.closed is False
+        assert case.production.stopped is False
+
+        case.client.close_release.set()
+        with pytest.raises(asyncio.CancelledError):
+            await case.task
+
+        assert case.client.closed is True
+        assert case.client.close_calls == 1
+        assert case.turn_sessions.terminal is True
+        assert case.bridge.final_safety_receipt is not None
+        assert case.factory.binding_released is True
+        assert case.context_sessions.closed is True
+        assert case.production.stopped is True
+        assert case.events.index("provider.close.complete") < case.events.index("session.finish")
+        assert case.events.index("session.finish") < case.events.index("bridge.close")
+        assert case.events.index("bridge.close") < case.events.index("binding.release")
+        assert case.events.index("binding.release") < case.events.index("context.close")
+        assert case.events.index("context.close") < case.events.index("production.stop")
+        assert await case.authority.stop_all(None) == production_ptt.SafetyReceipt(
+            turn_id=None,
+            playback_stopped=True,
+            motion_stopped=True,
+            buffers_cleared=True,
+        )
+    finally:
+        await _drain_case(case)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("stage", "cancellations"),
+    (("provider", 3), ("bridge", 2), ("safety_release", 4)),
+)
+async def test_repeated_cancellation_does_not_interrupt_any_cleanup_stage(
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+    stage: str,
+    cancellations: int,
+) -> None:
+    case = _start_case(tmp_path, monkeypatch)
+    if stage == "provider":
+        case.client.close_release.clear()
+        entered = case.client.close_entered
+    elif stage == "bridge":
+        case.bridge.close_release.clear()
+        entered = case.bridge.close_entered
+    else:
+        case.factory.release_release.clear()
+        entered = case.factory.release_entered
+
+    await entered.wait()
+    try:
+        for _index in range(cancellations):
+            case.task.cancel()
+            await _event_loop_barrier()
+        assert not case.task.done()
+        if stage == "provider":
+            assert case.client.closed is False
+            assert case.turn_sessions.terminal is False
+            assert case.factory.binding_released is False
+        elif stage == "bridge":
+            assert case.client.closed is True
+            assert case.turn_sessions.terminal is True
+            assert case.factory.binding_released is False
+        else:
+            assert case.client.closed is True
+            assert case.turn_sessions.terminal is True
+            assert case.factory.binding_released is False
+            with pytest.raises(production_ptt.ReachyLivePttSafetyError):
+                await case.authority.stop_all(None)
+
+        case.client.close_release.set()
+        case.bridge.close_release.set()
+        case.factory.release_release.set()
+        with pytest.raises(asyncio.CancelledError):
+            await case.task
+
+        assert case.client.close_calls == 1
+        assert case.turn_sessions.terminal is True
+        assert case.bridge.final_safety_receipt is not None
+        assert case.factory.binding_released is True
+        assert case.context_sessions.closed is True
+        assert case.production.stopped is True
+        await case.authority.stop_all(None)
+        _assert_no_live_cleanup_task()
+    finally:
+        await _drain_case(case)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "provider_error",
+    (
+        RuntimeError("private provider close failure"),
+        asyncio.CancelledError("private provider close cancellation"),
+    ),
+    ids=("failure", "internal-cancellation"),
+)
+async def test_provider_internal_close_error_is_not_success(
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+    provider_error: BaseException,
+) -> None:
+    case = _start_case(tmp_path, monkeypatch, client_error=provider_error)
+    try:
+        if isinstance(provider_error, asyncio.CancelledError):
+            with pytest.raises(asyncio.CancelledError) as captured:
+                await case.task
+            assert captured.value is provider_error
+        else:
+            with pytest.raises(production_ptt.ReachyTalkError) as captured:
+                await case.task
+            assert "private provider close failure" not in repr(captured.value)
+
+        assert case.client.closed is False
+        assert case.client.close_calls == 1
+        assert case.turn_sessions.terminal is True
+        assert case.bridge.final_safety_receipt is not None
+        assert case.factory.binding_released is True
+        assert case.context_sessions.closed is True
+        assert case.production.stopped is True
+        await case.authority.stop_all(None)
+        _assert_no_live_cleanup_task()
+    finally:
+        await _drain_case(case)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "cleanup_error",
+    (
+        RuntimeError("private provider cleanup failure"),
+        asyncio.CancelledError("private provider cleanup cancellation"),
+    ),
+    ids=("failure", "internal-cancellation"),
+)
+async def test_operation_failure_stays_primary_when_provider_cleanup_fails(
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+    cleanup_error: BaseException,
+) -> None:
+    operation_error = LookupError("operation-primary")
+    case = _start_case(
+        tmp_path,
+        monkeypatch,
+        client_error=cleanup_error,
+        operation_error=operation_error,
+    )
+    try:
+        with pytest.raises(LookupError, match="operation-primary") as captured:
+            await case.task
+
+        assert captured.value is operation_error
+        assert "private provider cleanup" not in repr(captured.value)
+        notes = getattr(captured.value, "__notes__", ())
+        assert notes == ["additional Reachy turn cleanup failure"]
+        assert case.turn_sessions.terminal is True
+        assert case.bridge.final_safety_receipt is not None
+        assert case.factory.binding_released is True
+        assert case.context_sessions.closed is True
+        assert case.production.stopped is True
+        _assert_no_live_cleanup_task()
+    finally:
+        await _drain_case(case)
+
+
+class _ProviderBaseControl(BaseException):
+    pass
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "cleanup_error",
+    (
+        asyncio.CancelledError("provider cleanup cancelled"),
+        _ProviderBaseControl("provider cleanup control"),
+    ),
+    ids=("cancelled-error", "arbitrary-base-exception"),
+)
+async def test_operation_primary_never_copies_provider_owned_exception_notes(
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+    cleanup_error: BaseException,
+) -> None:
+    marker = "synthetic provider-only detail from formatted traceback"
+    cleanup_error.add_note(marker)
+    operation_error = LookupError("operation-primary")
+    case = _start_case(
+        tmp_path,
+        monkeypatch,
+        client_error=cleanup_error,
+        operation_error=operation_error,
+    )
+    try:
+        with pytest.raises(LookupError, match="operation-primary") as captured:
+            await case.task
+
+        assert captured.value is operation_error
+        notes = getattr(captured.value, "__notes__", ())
+        formatted = "".join(
+            traceback.format_exception(
+                type(captured.value),
+                captured.value,
+                captured.value.__traceback__,
+            )
+        )
+        assert notes == ["additional Reachy turn cleanup failure"]
+        assert marker not in notes
+        assert marker not in formatted
+        assert case.turn_sessions.terminal is True
+        assert case.factory.binding_released is True
+        assert case.context_sessions.closed is True
+        assert case.production.stopped is True
+        _assert_no_live_cleanup_task()
+    finally:
+        await _drain_case(case)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "cleanup_stage",
+    ("bridge", "safety_release"),
+)
+async def test_later_cleanup_failure_runs_every_remaining_stage(
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+    cleanup_stage: str,
+) -> None:
+    error = RuntimeError(f"private {cleanup_stage} failure")
+    case = _start_case(
+        tmp_path,
+        monkeypatch,
+        bridge_error=error if cleanup_stage == "bridge" else None,
+        release_error=error if cleanup_stage == "safety_release" else None,
+    )
+    try:
+        with pytest.raises(production_ptt.ReachyTalkError) as captured:
+            await case.task
+
+        assert f"private {cleanup_stage} failure" not in repr(captured.value)
+        assert case.client.closed is True
+        assert case.turn_sessions.terminal is True
+        assert case.factory.binding_released is True
+        assert case.context_sessions.closed is True
+        assert case.production.stopped is True
+        await case.authority.stop_all(None)
+        _assert_no_live_cleanup_task()
+    finally:
+        await _drain_case(case)
+
+
+@pytest.mark.asyncio
+async def test_cleanup_task_factory_rejection_uses_joined_direct_task_and_fails_closed(
+    tmp_path: Path,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    original_create_task = asyncio.create_task
+    rejected = False
+
+    def reject_cleanup_owner_once(
+        coroutine: Any,
+        *,
+        name: str | None = None,
+        context: object | None = None,
+    ) -> asyncio.Task[Any]:
+        nonlocal rejected
+        del context
+        if name == "reachy-ptt-turn-cleanup" and not rejected:
+            rejected = True
+            raise RuntimeError("private task factory rejection")
+        return original_create_task(coroutine, name=name)
+
+    monkeypatch.setattr(production_ptt.asyncio, "create_task", reject_cleanup_owner_once)
+    case = _start_case(tmp_path, monkeypatch)
+    try:
+        with pytest.raises(production_ptt.ReachyTalkError) as captured:
+            await case.task
+
+        assert rejected is True
+        assert "private task factory rejection" not in repr(captured.value)
+        assert case.client.closed is True
+        assert case.client.close_calls == 1
+        assert case.turn_sessions.terminal is True
+        assert case.bridge.final_safety_receipt is not None
+        assert case.factory.binding_released is True
+        assert case.context_sessions.closed is True
+        assert case.production.stopped is True
+        await case.authority.stop_all(None)
+        _assert_no_live_cleanup_task()
+    finally:
+        await _drain_case(case)
+
+
+class _CleanupProbe:
+    def __init__(self) -> None:
+        self.close_calls = 0
+        self.completed = False
+
+    async def close(self) -> None:
+        self.close_calls += 1
+        self.completed = True
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "creation_error",
+    (
+        asyncio.CancelledError("cleanup owner cancellation"),
+        KeyboardInterrupt("cleanup owner interrupt"),
+        SystemExit("cleanup owner exit"),
+    ),
+    ids=("cancelled-error", "keyboard-interrupt", "system-exit"),
+)
+async def test_cleanup_task_factory_control_rejection_preserves_exact_identity_after_drain(
+    monkeypatch: pytest.MonkeyPatch,
+    creation_error: BaseException,
+) -> None:
+    original_create_task = asyncio.create_task
+    probe = _CleanupProbe()
+
+    def reject_cleanup_owner(
+        coroutine: Any,
+        *,
+        name: str | None = None,
+        context: object | None = None,
+    ) -> asyncio.Task[Any]:
+        del context
+        if name == "reachy-ptt-turn-cleanup":
+            raise creation_error
+        return original_create_task(coroutine, name=name)
+
+    monkeypatch.setattr(production_ptt.asyncio, "create_task", reject_cleanup_owner)
+
+    cleanup_error, cancellation = await production_ptt._run_turn_cleanup_uninterrupted(
+        live_voice=None,
+        outcome=None,
+        bridge=probe,  # type: ignore[arg-type]
+        safety_binding=None,
+        safety_binding_entered=False,
+    )
+
+    assert cleanup_error is creation_error
+    assert cancellation is None
+    assert probe.close_calls == 1
+    assert probe.completed is True
+    _assert_no_live_cleanup_task()

diff --git a/tests/integration/test_installed_guest_context_lifecycle.py b/tests/integration/test_installed_guest_context_lifecycle.py
new file mode 100644
index 0000000..12e577a
--- /dev/null
+++ b/tests/integration/test_installed_guest_context_lifecycle.py
@@ -0,0 +1,684 @@
+from __future__ import annotations
+
+import asyncio
+from collections.abc import AsyncIterator, Iterator
+from contextlib import suppress
+from dataclasses import dataclass
+from datetime import UTC, datetime, timedelta
+from pathlib import Path
+from typing import cast
+from uuid import UUID
+
+import pytest
+import pytest_asyncio
+from alembic import command
+from alembic.config import Config
+from alembic.script import ScriptDirectory
+from sqlalchemy import Engine
+from tuntun_contracts.budget import BudgetReconciliationRequest
+from tuntun_contracts.poc.framing import PttErrorReason, PttSafetyReceipt, PttSessionOutcome
+from tuntun_core.adapters.poc.local_guest_disclosure import LocalGuestDisclosureCollector
+from tuntun_core.adapters.reachy.production_ptt import ReachyLivePttSafetyAuthority
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
+    AsyncUnitOfWork,
+    AsyncUnitOfWorkFactory,
+)
+from tuntun_core.adapters.sqlcipher.connection import (
+    QualifiedSQLCipherConnection,
+    _registry_snapshot,
+)
+from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
+from tuntun_core.adapters.sqlcipher.local_guest_disclosure import (
+    SqlLocalGuestDisclosurePresentationWriter,
+)
+from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
+from tuntun_core.bootstrap.installed_live_cloud import (
+    InstalledGuestLiveAdmissionService,
+    InstalledGuestLiveContext,
+)
+from tuntun_core.bootstrap.live_voice import SqlGuestVoiceSessions
+from tuntun_core.domain.profile import GuestConsentPurpose
+from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
+from tuntun_core.services.identity.consent import GuestSessionConsentService
+from tuntun_core.services.identity.guest_cloud_consent import GuestCloudConsentBootstrapService
+from tuntun_core.services.identity.runtime import (
+    HmacReceiptSigner,
+    IdentityAuditLedger,
+    PrivateCommitmentService,
+)
+from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
+from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
+from tuntun_core.services.storage_time import utc_storage
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory
+from tuntun_testing.fake_clock import FakeClock
+
+from tests.identity_support import task1_test_identity_keys
+
+NOW = datetime(2026, 9, 20, 12, tzinfo=UTC)
+HOUSEHOLD = UUID(int=501)
+DEVICE = UUID(int=502)
+CONTEXT = UUID(int=504)
+TURN = UUID(int=505)
+PURPOSES = ("cloud_stt", "cloud_reasoning", "cloud_tts")
+
+
+class _Budget:
+    def __init__(self) -> None:
+        self.requests: list[BudgetReconciliationRequest] = []
+
+    async def reconcile_turn(self, request: BudgetReconciliationRequest) -> tuple[()]:
+        self.requests.append(request)
+        return ()
+
+
+class _Resolver:
+    async def resolve(self) -> InstalledGuestLiveContext:
+        return InstalledGuestLiveContext(HOUSEHOLD, DEVICE, CONTEXT, 1)
+
+
+class _HumanInput:
+    def __init__(self, response: str = "yes") -> None:
+        self.response = response
+        self.presented: list[GuestConsentPurpose] = []
+        self.decided: list[GuestConsentPurpose] = []
+
+    async def present(self, *, purpose: GuestConsentPurpose, text: str) -> None:
+        assert text
+        self.presented.append(purpose)
+
+    async def decide(self, *, purpose: GuestConsentPurpose, text: str) -> str:
+        assert text
+        self.decided.append(purpose)
+        return self.response
+
+
+@pytest.fixture
+def guest_sqlcipher_engine(tmp_path: Path) -> Iterator[Engine]:
+    private = tmp_path / "private"
+    private.mkdir(mode=0o700)
+    path = private / "guest-context.db"
+    config = Config(str(Path(__file__).resolve().parents[2] / "apps/core/alembic.ini"))
+    config.attributes["sqlcipher_path"] = path
+    config.attributes["sqlcipher_key"] = bytes(range(32))
+    command.upgrade(config, "head")
+    engine = create_sqlcipher_engine(path, bytes(range(32)))
+    try:
+        with engine.begin() as connection:
+            assert isinstance(connection.connection.driver_connection, QualifiedSQLCipherConnection)
+            assert connection.exec_driver_sql("PRAGMA cipher_version").scalar_one()
+            assert sorted(
+                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalars()
+            ) == sorted(ScriptDirectory.from_config(config).get_heads())
+            connection.exec_driver_sql(
+                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+                "VALUES(?,?,?,?)",
+                (str(HOUSEHOLD), b"synthetic-household", "Asia/Singapore", utc_storage(NOW)),
+            )
+            connection.exec_driver_sql(
+                "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
+                "signing_public_key,signing_key_id,last_sequence,paired_at) "
+                "VALUES(?,?,?,?,?,?,0,?)",
+                (
+                    str(DEVICE),
+                    str(HOUSEHOLD),
+                    "reachy",
+                    "synthetic-fingerprint",
+                    b"synthetic-public-key",
+                    "synthetic-key-v1",
+                    utc_storage(NOW),
+                ),
+            )
+        yield engine
+    finally:
+        engine.dispose()
+        assert _registry_snapshot(path) is None
+
+
+@dataclass
+class _Runtime:
+    engine: Engine
+    uow: AsyncUnitOfWorkFactory
+    clock: FakeClock
+    budget: _Budget
+    authority: ReachyLivePttSafetyAuthority
+    coordinator: TurnCoordinator
+    manager: SessionManager
+    sessions: SqlGuestVoiceSessions
+    ended: list[UUID]
+
+    def service(self, human: _HumanInput) -> InstalledGuestLiveAdmissionService:
+        keys = task1_test_identity_keys()
+        writer = SqlLocalGuestDisclosurePresentationWriter(
+            self.uow, self.clock, PrivateCommitmentService(keys.audit_payload)
+        )
+        consents = GuestSessionConsentService(
+            cast(IdentityUnitOfWorkFactory, self.uow),
+            IdentityAuditLedger(
+                AsyncAuditLedger(
+                    AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, self.clock)
+                )
+            ),
+            HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id),
+        )
+        return InstalledGuestLiveAdmissionService(
+            context_resolver=_Resolver(),
+            session_factory=lambda _: self.sessions,
+            disclosure_collector=LocalGuestDisclosureCollector(human, writer),
+            guest_cloud_consents=GuestCloudConsentBootstrapService(
+                guest_consents=consents, clock=self.clock
+            ),
+            clock=self.clock,
+        )
+
+    def row(self) -> tuple[object, ...] | None:
+        with self.engine.connect() as connection:
+            row = connection.exec_driver_sql(
+                "SELECT household_id,device_id,state,closed_at FROM sessions WHERE id=?",
+                (str(CONTEXT),),
+            ).fetchone()
+        return None if row is None else tuple(row)
+
+
+@pytest_asyncio.fixture
+async def runtime(guest_sqlcipher_engine: Engine) -> AsyncIterator[_Runtime]:
+    clock = FakeClock(NOW)
+    budget = _Budget()
+    authority = ReachyLivePttSafetyAuthority()
+    coordinator = TurnCoordinator(budget=budget, reachy=authority, clock=clock)
+    manager = SessionManager(coordinator)
+    uow = build_task1_sqlcipher_uow_factory(
+        guest_sqlcipher_engine, clock, task1_test_identity_keys()
+    )
+    ended: list[UUID] = []
+
+    async def on_end(context_id: UUID) -> None:
+        ended.append(context_id)
+
+    manager.register_session_ended_handler(on_end)
+    sessions = SqlGuestVoiceSessions(
+        manager=manager,
+        uow_factory=uow,
+        clock=clock,
+        household_id=HOUSEHOLD,
+        device_id=DEVICE,
+        context_session_id=CONTEXT,
+    )
+    try:
+        yield _Runtime(
+            guest_sqlcipher_engine,
+            uow,
+            clock,
+            budget,
+            authority,
+            coordinator,
+            manager,
+            sessions,
+            ended,
+        )
+    finally:
+        await uow.aclose()
+        assert manager.inflight_operation_count == 0
+
+
+@pytest.mark.asyncio
+async def test_real_installed_consent_keeps_context_without_physical_turn(
+    runtime: _Runtime,
+) -> None:
+    human = _HumanInput()
+    admission = await runtime.service(human).admit()
+
+    assert admission.sessions is runtime.sessions
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
+    assert runtime.coordinator.state is CoordinatorState.IDLE
+    assert runtime.manager.active is None
+    assert runtime.budget.requests == []
+    assert runtime.ended == []
+    assert tuple(human.presented) == PURPOSES
+    assert tuple(human.decided) == PURPOSES
+    with runtime.engine.connect() as connection:
+        rows = connection.exec_driver_sql(
+            "SELECT id,purpose,granted FROM guest_session_consent_receipts "
+            "WHERE household_id=? AND session_id=?",
+            (str(HOUSEHOLD), str(CONTEXT)),
+        ).fetchall()
+    assert {row[0] for row in rows} == {
+        str(value) for value in admission.evidence.consent_receipt_ids
+    }
+    assert {row[1] for row in rows} == set(PURPOSES)
+    assert all(row[2] == 1 for row in rows)
+
+
+@pytest.mark.asyncio
+async def test_declined_local_consent_aborts_without_physical_turn(runtime: _Runtime) -> None:
+    human = _HumanInput("no")
+    with pytest.raises(PermissionError, match="^installed_guest_cloud_admission_unavailable$"):
+        await runtime.service(human).admit()
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "cancelled", utc_storage(NOW))
+    assert runtime.coordinator.state is CoordinatorState.IDLE
+    assert runtime.manager.active is None
+    assert runtime.budget.requests == []
+    assert runtime.ended == []
+    assert human.decided == ["cloud_stt"]
+
+
+@pytest.mark.asyncio
+async def test_context_close_before_first_voice_is_durable_and_idempotent(
+    runtime: _Runtime,
+) -> None:
+    await runtime.service(_HumanInput()).admit()
+    assert await runtime.sessions.close_context() is True
+    assert await runtime.sessions.close_context() is False
+    await runtime.sessions.abort_context()
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "closed", utc_storage(NOW))
+    assert runtime.coordinator.state is CoordinatorState.IDLE
+    assert runtime.ended == []
+
+
+@pytest.mark.asyncio
+async def test_open_context_scope_and_existing_row_are_not_adopted(runtime: _Runtime) -> None:
+    with pytest.raises(PermissionError, match="scope_mismatch"):
+        await runtime.sessions.open_context(UUID(int=99), context_session_id=CONTEXT)
+    with pytest.raises(PermissionError, match="scope_mismatch"):
+        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=UUID(int=99))
+    assert runtime.row() is None
+    with runtime.engine.begin() as connection:
+        connection.exec_driver_sql(
+            "INSERT INTO sessions(id,household_id,device_id,state,opened_at,last_activity_at) "
+            "VALUES(?,?,?,'active',?,?)",
+            (str(CONTEXT), str(HOUSEHOLD), str(DEVICE), utc_storage(NOW), utc_storage(NOW)),
+        )
+    before = runtime.row()
+    with pytest.raises(PermissionError, match="binding_mismatch"):
+        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    await runtime.sessions.abort_context()
+    assert await runtime.sessions.close_context() is False
+    assert runtime.row() == before
+    assert runtime.manager.active is None
+    assert runtime.coordinator.state is CoordinatorState.IDLE
+
+
+@pytest.mark.asyncio
+async def test_context_cancel_after_real_commit_joins_abort_despite_repeated_cancel(
+    runtime: _Runtime,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    committed = asyncio.Event()
+    cleanup_committed = asyncio.Event()
+    release_cleanup = asyncio.Event()
+    original_commit = AsyncUnitOfWork.commit
+    commits = 0
+
+    async def gated_commit(uow: AsyncUnitOfWork) -> None:
+        nonlocal commits
+        await original_commit(uow)
+        commits += 1
+        if commits == 1:
+            committed.set()
+            await asyncio.Event().wait()
+        elif commits == 2:
+            cleanup_committed.set()
+            await release_cleanup.wait()
+
+    monkeypatch.setattr(AsyncUnitOfWork, "commit", gated_commit)
+    task = asyncio.create_task(runtime.service(_HumanInput()).admit())
+    try:
+        await asyncio.wait_for(committed.wait(), 2)
+        assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
+        task.cancel("first cancellation")
+        await asyncio.wait_for(cleanup_committed.wait(), 2)
+        task.cancel("second cancellation")
+        await asyncio.sleep(0)
+        assert not task.done()
+        release_cleanup.set()
+        with pytest.raises(asyncio.CancelledError, match="first cancellation"):
+            await task
+    finally:
+        release_cleanup.set()
+        if not task.done():
+            task.cancel()
+        await asyncio.gather(task, return_exceptions=True)
+    assert commits == 2
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "cancelled", utc_storage(NOW))
+    assert runtime.coordinator.state is CoordinatorState.IDLE
+    assert runtime.manager.active is None
+    assert runtime.ended == []
+    with pytest.raises(PermissionError, match="context_closed"):
+        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+
+
+@pytest.mark.asyncio
+async def test_failed_commit_preserves_differently_stamped_replacement(
+    runtime: _Runtime,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    original_commit = AsyncUnitOfWork.commit
+    failure = OSError("synthetic commit failure")
+    first = True
+    replacement_timestamp = utc_storage(NOW + timedelta(seconds=1))
+
+    async def failed_commit(uow: AsyncUnitOfWork) -> None:
+        nonlocal first
+        if first:
+            first = False
+            await uow.rollback()
+            with runtime.engine.begin() as connection:
+                connection.exec_driver_sql(
+                    "INSERT INTO sessions(id,household_id,device_id,state,"
+                    "opened_at,last_activity_at) "
+                    "VALUES(?,?,?,'active',?,?)",
+                    (
+                        str(CONTEXT),
+                        str(HOUSEHOLD),
+                        str(DEVICE),
+                        replacement_timestamp,
+                        replacement_timestamp,
+                    ),
+                )
+            raise failure
+        await original_commit(uow)
+
+    monkeypatch.setattr(AsyncUnitOfWork, "commit", failed_commit)
+    with pytest.raises(OSError) as captured:
+        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    assert captured.value is failure
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
+    assert "additional live voice context cleanup failure" in failure.__notes__
+    assert runtime.coordinator.state is CoordinatorState.IDLE
+
+
+class _BoundBridge:
+    """Synthetic external transport boundary, used only for actual voice turns."""
+
+    def __init__(self, turn_id: UUID) -> None:
+        self.turn_id = turn_id
+        self.closes = 0
+        self.final_outcome: PttSessionOutcome | None = None
+        self.final_safety_receipt: PttSafetyReceipt | None = None
+
+    async def close(self, *, reason: PttErrorReason = PttErrorReason.TURN_CANCELLED) -> None:
+        self.closes += 1
+        self.final_outcome = PttSessionOutcome.CANCELLED
+        self.final_safety_receipt = PttSafetyReceipt(
+            turn_id=self.turn_id,
+            new_capture_rejected=True,
+            recording_stopped=True,
+            playback_stopped=True,
+            motion_stopped=True,
+            audio_reactive_disabled=True,
+            owned_buffers_cleared=True,
+        )
+
+
+@pytest.mark.asyncio
+async def test_first_real_voice_reuses_context_and_keeps_bound_safety(runtime: _Runtime) -> None:
+    await runtime.service(_HumanInput()).admit()
+    bridge = _BoundBridge(TURN)
+    async with runtime.authority.bind(turn_id=TURN, bridge=bridge):
+        admission = await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
+        assert admission.context_session_id == CONTEXT
+        for terminalize in (runtime.sessions.close_context, runtime.sessions.abort_context):
+            with pytest.raises(RuntimeError, match="live_voice_turn_active"):
+                await terminalize()
+        assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
+        assert await runtime.sessions.finish(TURN) is True
+        assert bridge.closes == 1
+    assert runtime.coordinator.state is CoordinatorState.IDLE
+    assert runtime.ended == []
+    assert await runtime.sessions.close_context() is True
+    assert await runtime.sessions.close_context() is False
+    assert runtime.ended == [CONTEXT]
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "closed", utc_storage(NOW))
+
+
+@pytest.mark.asyncio
+async def test_actual_unbound_voice_finish_still_fails_closed(runtime: _Runtime) -> None:
+    await runtime.service(_HumanInput()).admit()
+    await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
+    with pytest.raises(PermissionError, match="live_voice_session_persistence_required"):
+        await runtime.sessions.finish(TURN)
+    assert runtime.coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert runtime.manager.active is not None
+    assert runtime.manager.active.turn_id == TURN
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "cancelled", utc_storage(NOW))
+    assert runtime.ended == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", ("close", "abort", "rejected_open"))
+@pytest.mark.parametrize("had_voice", (False, True))
+async def test_unrelated_physical_turn_does_not_strand_owned_context(
+    runtime: _Runtime,
+    operation: str,
+    had_voice: bool,
+) -> None:
+    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    if had_voice:
+        previous = _BoundBridge(TURN)
+        async with runtime.authority.bind(turn_id=TURN, bridge=previous):
+            await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
+            assert await runtime.sessions.finish(TURN) is True
+    foreign_turn, foreign_context = UUID(int=601), UUID(int=602)
+    bridge = _BoundBridge(foreign_turn)
+    async with runtime.authority.bind(turn_id=foreign_turn, bridge=bridge):
+        await runtime.manager.open(HOUSEHOLD, foreign_turn, context_session_id=foreign_context)
+        try:
+            if operation == "close":
+                assert await runtime.sessions.close_context() is True
+            elif operation == "abort":
+                await runtime.sessions.abort_context()
+            else:
+                with pytest.raises(SessionRejected, match="busy"):
+                    await runtime.sessions.open(
+                        HOUSEHOLD, UUID(int=777), context_session_id=CONTEXT
+                    )
+            assert runtime.manager.active is not None
+            assert runtime.manager.active.turn_id == foreign_turn
+            assert bridge.closes == 0
+            state = "closed" if operation == "close" else "cancelled"
+            assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), state, utc_storage(NOW))
+            assert runtime.ended == ([CONTEXT] if had_voice else [])
+        finally:
+            await runtime.manager.finish(foreign_turn)
+            await runtime.manager.end_context_session(foreign_context)
+
+
+@pytest.mark.asyncio
+async def test_busy_manager_rejects_new_context_before_sql_insert(runtime: _Runtime) -> None:
+    bridge = _BoundBridge(TURN)
+    async with runtime.authority.bind(turn_id=TURN, bridge=bridge):
+        await runtime.manager.open(HOUSEHOLD, TURN)
+        try:
+            with pytest.raises(RuntimeError, match="live_voice_turn_active"):
+                await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+            assert runtime.row() is None
+        finally:
+            await runtime.manager.finish(TURN)
+
+
+@pytest.mark.asyncio
+async def test_context_cannot_reopen_or_open_after_abort(runtime: _Runtime) -> None:
+    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    with pytest.raises(PermissionError, match="already_open"):
+        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    await runtime.sessions.abort_context()
+    with pytest.raises(PermissionError, match="context_closed"):
+        await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    with pytest.raises(PermissionError, match="context_closed"):
+        await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
+
+
+@pytest.mark.asyncio
+async def test_rejected_second_voice_preserves_current_physical_and_sql_ownership(
+    runtime: _Runtime,
+) -> None:
+    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    bridge = _BoundBridge(TURN)
+    async with runtime.authority.bind(turn_id=TURN, bridge=bridge):
+        await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
+        try:
+            with pytest.raises(SessionRejected, match="busy"):
+                await runtime.sessions.open(HOUSEHOLD, UUID(int=999), context_session_id=CONTEXT)
+            assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "active", None)
+            assert runtime.manager.active is not None
+            assert runtime.manager.active.turn_id == TURN
+            assert bridge.closes == 0
+            assert await runtime.sessions.finish(TURN) is True
+        finally:
+            if runtime.manager.active is not None:
+                await runtime.manager.cancel(TURN, "workflow_cancelled")
+    assert await runtime.sessions.close_context() is True
+    assert runtime.ended == [CONTEXT]
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", ("close_context", "abort_context"))
+async def test_context_terminalization_preserves_internal_commit_cancellation(
+    runtime: _Runtime,
+    monkeypatch: pytest.MonkeyPatch,
+    operation: str,
+) -> None:
+    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    original_commit = AsyncUnitOfWork.commit
+    cancellation = asyncio.CancelledError("synthetic internal commit cancellation")
+
+    async def cancelling_commit(uow: AsyncUnitOfWork) -> None:
+        await original_commit(uow)
+        raise cancellation
+
+    monkeypatch.setattr(AsyncUnitOfWork, "commit", cancelling_commit)
+    with pytest.raises(asyncio.CancelledError) as captured:
+        await getattr(runtime.sessions, operation)()
+    assert captured.value is cancellation
+    state = "closed" if operation == "close_context" else "cancelled"
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), state, utc_storage(NOW))
+    assert runtime.manager.active is None
+    assert await runtime.sessions.close_context() is False
+
+
+@pytest.mark.asyncio
+async def test_first_voice_commit_failure_cleans_both_existing_sql_and_physical_owners(
+    runtime: _Runtime,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    await runtime.service(_HumanInput()).admit()
+    original_commit = AsyncUnitOfWork.commit
+    first = True
+
+    async def failing_commit(uow: AsyncUnitOfWork) -> None:
+        nonlocal first
+        if first:
+            first = False
+            raise OSError("synthetic first voice commit failure")
+        await original_commit(uow)
+
+    monkeypatch.setattr(AsyncUnitOfWork, "commit", failing_commit)
+    bridge = _BoundBridge(TURN)
+    async with runtime.authority.bind(turn_id=TURN, bridge=bridge):
+        with pytest.raises(PermissionError, match="live_voice_session_persistence_required"):
+            await runtime.sessions.open(HOUSEHOLD, TURN, context_session_id=CONTEXT)
+    assert bridge.closes == 1
+    assert runtime.manager.active is None
+    assert runtime.coordinator.state is CoordinatorState.IDLE
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "cancelled", utc_storage(NOW))
+    assert runtime.ended == [CONTEXT]
+    assert await runtime.sessions.close_context() is False
+
+
+@pytest.mark.parametrize("control_type", (SystemExit, KeyboardInterrupt))
+def test_context_open_preserves_primary_when_owned_cleanup_raises_process_control(
+    guest_sqlcipher_engine: Engine,
+    monkeypatch: pytest.MonkeyPatch,
+    control_type: type[BaseException],
+) -> None:
+    # Isolate the event loop so a regression cannot interrupt pytest's own loop.
+    primary = OSError("synthetic primary commit failure")
+    cleanup_error = control_type("synthetic owned cleanup control flow")
+    original_commit = AsyncUnitOfWork.commit
+    commits = 0
+    completed: list[str] = []
+
+    async def failing_commit(uow: AsyncUnitOfWork) -> None:
+        nonlocal commits
+        await original_commit(uow)
+        commits += 1
+        raise primary if commits == 1 else cleanup_error
+
+    monkeypatch.setattr(AsyncUnitOfWork, "commit", failing_commit)
+
+    async def exercise() -> None:
+        clock = FakeClock(NOW)
+        coordinator = TurnCoordinator(
+            budget=_Budget(), reachy=ReachyLivePttSafetyAuthority(), clock=clock
+        )
+        manager = SessionManager(coordinator)
+        uow = AsyncUnitOfWorkFactory(guest_sqlcipher_engine)
+        sessions = SqlGuestVoiceSessions(
+            manager=manager,
+            uow_factory=uow,
+            clock=clock,
+            household_id=HOUSEHOLD,
+            device_id=DEVICE,
+            context_session_id=CONTEXT,
+        )
+        try:
+            with pytest.raises(OSError) as captured:
+                await sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+            assert captured.value is primary
+            assert "additional live voice context cleanup failure" in primary.__notes__
+            assert commits == 2
+            assert await sessions.close_context() is False
+            assert coordinator.state is CoordinatorState.IDLE
+            with guest_sqlcipher_engine.connect() as connection:
+                assert (
+                    connection.exec_driver_sql(
+                        "SELECT state FROM sessions WHERE id=?", (str(CONTEXT),)
+                    ).scalar_one()
+                    == "cancelled"
+                )
+            assert not [
+                task
+                for task in asyncio.all_tasks()
+                if task is not asyncio.current_task() and not task.done()
+            ]
+            completed.append("caller_observed_cleanup")
+        finally:
+            await uow.aclose()
+            completed.append("uow_closed")
+
+    escaped: BaseException | None = None
+    try:
+        asyncio.run(exercise())
+    except (SystemExit, KeyboardInterrupt) as error:
+        escaped = error
+    assert escaped is None, "owned cleanup process control escaped its observing caller"
+    assert completed == ["caller_observed_cleanup", "uow_closed"]
+
+
+@pytest.mark.asyncio
+async def test_context_internal_cancellation_identity_after_handled_caller_cancellation(
+    runtime: _Runtime,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    await runtime.sessions.open_context(HOUSEHOLD, context_session_id=CONTEXT)
+    original_commit = AsyncUnitOfWork.commit
+    cancellation = asyncio.CancelledError("internal cancellation after handled caller cancel")
+
+    async def cancelling_commit(uow: AsyncUnitOfWork) -> None:
+        await original_commit(uow)
+        raise cancellation
+
+    monkeypatch.setattr(AsyncUnitOfWork, "commit", cancelling_commit)
+
+    async def caller() -> None:
+        task = asyncio.current_task()
+        assert task is not None
+        task.cancel("previous caller cancellation")
+        with suppress(asyncio.CancelledError):
+            await asyncio.sleep(0)
+        assert task.cancelling() == 1
+        with pytest.raises(asyncio.CancelledError) as captured:
+            await runtime.sessions.close_context()
+        assert captured.value is cancellation
+
+    await asyncio.create_task(caller())
+    assert runtime.row() == (str(HOUSEHOLD), str(DEVICE), "closed", utc_storage(NOW))

