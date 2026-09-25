# Local presence async task review package

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09 (no commits).
Task-scoped beforeimages, not whole dirty branch. Four authorized paths only.
Existing before/after console security preserved. Tests use synthetic native/account/console seams only. No native or installed qualification.


## apps/core/src/tuntun_core/services/auth/local_presence.py

```diff
diff --git a/.superpowers/sdd/local-presence-async-local_presence.before.py b/apps/core/src/tuntun_core/services/auth/local_presence.py
index ea95784..e074cd0 100644
--- a/.superpowers/sdd/local-presence-async-local_presence.before.py
+++ b/apps/core/src/tuntun_core/services/auth/local_presence.py
@@ -1,20 +1,21 @@
 from __future__ import annotations
 
+import asyncio
 import hmac
 import os
 import platform
 import pwd
 import secrets
 import subprocess
 import threading
 from collections.abc import Callable, Mapping
 from dataclasses import dataclass
 from datetime import datetime, timedelta
 from typing import Protocol, cast
 from uuid import UUID, uuid4
 
 from tuntun_contracts.actions import ActionBinding
 from tuntun_contracts.audit import AuditDraft
 from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
 from tuntun_contracts.commitments import commit_private
 from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier
@@ -104,58 +105,184 @@ class _LocalConsoleSnapshot:
 
     def observation(self, *, confirmed: bool = False) -> LocalConsoleObservation:
         return LocalConsoleObservation(
             interactive=(
                 self.current_user == self.console_user
                 and self.security_session.initialized
                 and self.security_session.has_graphic_access
                 and self.gui_session.on_console
                 and self.gui_session.login_done
                 and not self.gui_session.screen_locked
             ),
             remote=(self.ssh_connection or self.security_session.remote or self.screen_sharing),
             ssh_connection=self.ssh_connection,
             os_user_confirmed=confirmed,
             login_session_id=f"{self.login_session_id}:{self.security_session.session_id}",
         )
 
 
+class _PresenceAttempt:
+    def __init__(self) -> None:
+        self.lock = threading.Lock()
+        self.wake = threading.Event()
+        self.cancelled = False
+        self.closed = False
+        self.success = False
+
+    def cancel(self) -> None:
+        with self.lock:
+            self.cancelled = True
+            self.closed = True
+            self.success = False
+            self.wake.set()
+
+    def check(self) -> None:
+        with self.lock:
+            if self.cancelled:
+                raise RuntimeError("macos_local_authentication_cancelled")
+
+    def deny(self) -> None:
+        with self.lock:
+            self.closed = True
+            self.success = False
+            self.wake.set()
+
+    def reply(self, success: object, error: object) -> None:
+        del error
+        with self.lock:
+            if not self.closed:
+                self.success = success is True
+                self.closed = True
+                self.wake.set()
+
+    def result(self) -> bool:
+        with self.lock:
+            return self.closed and not self.cancelled and self.success
+
+
+class AsyncMacOSLocalConsoleInspector:
+    def __init__(
+        self,
+        inspector: MacOSLocalConsoleInspector | None = None,
+        *,
+        cleanup_seconds: float = 0.25,
+    ) -> None:
+        if type(cleanup_seconds) not in {int, float} or not 0 <= cleanup_seconds <= 1:
+            raise ValueError("local presence cleanup must be bounded")
+        self._inspector = inspector or MacOSLocalConsoleInspector()
+        self._cleanup_seconds = float(cleanup_seconds)
+        self._worker: asyncio.Task[LocalConsoleObservation] | None = None
+        self._worker_terminal: threading.Event | None = None
+        self._loop: asyncio.AbstractEventLoop | None = None
+
+    def _finished(self, worker: asyncio.Task[LocalConsoleObservation]) -> None:
+        if not worker.cancelled():
+            worker.exception()
+        if (
+            self._worker is worker
+            and self._worker_terminal is not None
+            and self._worker_terminal.is_set()
+        ):
+            self._worker = None
+            self._worker_terminal = None
+
+    async def observe(self) -> LocalConsoleObservation:
+        loop = asyncio.get_running_loop()
+        if self._loop is not None and self._loop is not loop:
+            raise RuntimeError("macos_local_presence_loop_changed")
+        self._loop = loop
+        if self._worker is not None:
+            if self._worker_terminal is None or not self._worker_terminal.is_set():
+                raise RuntimeError("macos_local_presence_busy")
+            if self._worker.done():
+                self._finished(self._worker)
+            else:
+                raise RuntimeError("macos_local_presence_busy")
+        attempt = _PresenceAttempt()
+        terminal = threading.Event()
+
+        def run() -> LocalConsoleObservation:
+            try:
+                attempt.check()
+                return self._inspector._observe(attempt)
+            finally:
+                terminal.set()
+
+        worker = asyncio.create_task(asyncio.to_thread(run))
+        self._worker = worker
+        self._worker_terminal = terminal
+        worker.add_done_callback(self._finished)
+        try:
+            observation = await asyncio.shield(worker)
+            attempt.check()
+            return observation
+        except asyncio.CancelledError as cancelled:
+            attempt.cancel()
+            try:
+                await asyncio.wait_for(asyncio.shield(worker), self._cleanup_seconds)
+            except TimeoutError:
+                cancelled.add_note("local presence worker drain deadline reached")
+            except asyncio.CancelledError:
+                cancelled.add_note("local presence worker drain interrupted")
+            except RuntimeError as cleanup_error:
+                if str(cleanup_error) == "macos_local_authentication_cancelled":
+                    cancelled.add_note("local presence worker acknowledged cancellation")
+                else:
+                    cancelled.add_note("local presence worker ended with a cleanup failure")
+            except Exception:
+                cancelled.add_note("local presence worker ended with a cleanup failure")
+            raise
+
+
 class MacOSLocalUserPresenceVerifier:
     """Bounded adapter for fresh macOS user-presence confirmation."""
 
     def __init__(
         self,
         *,
         localized_reason: str = "Authorize Tuntun recovery",
         timeout_seconds: float = 30.0,
         evaluator: Callable[[str, float], bool] | None = None,
     ) -> None:
         if type(localized_reason) is not str or not 1 <= len(localized_reason) <= 128:
             raise ValueError("local authentication reason required")
         if type(timeout_seconds) not in {float, int} or not 0 < float(timeout_seconds) <= 55:
             raise ValueError("local authentication timeout must be bounded")
         if evaluator is not None and not callable(evaluator):
             raise TypeError("local authentication evaluator must be callable")
         self._localized_reason = localized_reason
         self._timeout_seconds = float(timeout_seconds)
-        self._evaluator = evaluator or _evaluate_macos_local_authentication
+        self._evaluator = evaluator
 
     def verify(self) -> None:
-        if not self._evaluator(self._localized_reason, self._timeout_seconds):
+        self._verify(None)
+
+    def _verify(self, attempt: _PresenceAttempt | None) -> None:
+        if attempt is not None:
+            attempt.check()
+        if self._evaluator is None:
+            accepted = _evaluate_macos_local_authentication(
+                self._localized_reason, self._timeout_seconds, attempt=attempt
+            )
+        else:
+            accepted = self._evaluator(self._localized_reason, self._timeout_seconds)
+        if attempt is not None:
+            attempt.check()
+        if not accepted:
             raise PermissionError("macos_local_user_presence_denied")
 
 
 class MacOSLocalConsoleInspector:
     """Derive local-console evidence from macOS process and console state."""
 
     def __init__(
         self,
         *,
         platform_name: Callable[[], str] = platform.system,
         environment: Mapping[str, str] | None = None,
         current_user_loader: Callable[[], str] | None = None,
         console_user_loader: Callable[[], str] | None = None,
         login_session_loader: Callable[[], str] | None = None,
         security_session_loader: Callable[[], MacOSSecuritySession] | None = None,
         gui_session_loader: Callable[[], MacOSGuiSession] | None = None,
         screen_sharing_loader: Callable[[], bool] | None = None,
         presence_verifier: LocalUserPresenceVerifierPort | None = None,
@@ -174,45 +301,64 @@ class MacOSLocalConsoleInspector:
             raise TypeError("GUI session loader must be callable")
         if screen_sharing_loader is not None and not callable(screen_sharing_loader):
             raise TypeError("screen sharing loader must be callable")
         if presence_verifier is not None and not callable(
             getattr(presence_verifier, "verify", None)
         ):
             raise TypeError("local user presence verifier must provide verify")
         self._platform_name = platform_name
         self._environment = os.environ if environment is None else environment
         self._current_user_loader = current_user_loader or self._current_user
         self._console_user_loader = console_user_loader or self._console_user
         self._login_session_loader = login_session_loader or self._login_session_id
         self._security_session_loader = security_session_loader or self._security_session
         self._gui_session_loader = gui_session_loader or self._gui_session
         self._screen_sharing_loader = screen_sharing_loader or self._screen_sharing_active
         self._presence_verifier = presence_verifier or MacOSLocalUserPresenceVerifier()
 
     def observe(self) -> LocalConsoleObservation:
+        return self._observe(None)
+
+    def _observe(self, attempt: _PresenceAttempt | None) -> LocalConsoleObservation:
+        if attempt is not None:
+            attempt.check()
         before = self._sample()
+        if attempt is not None:
+            attempt.check()
         observation = before.observation()
         if not observation.interactive or observation.remote:
             return observation
         try:
-            self._presence_verifier.verify()
+            if (
+                attempt is not None
+                and type(self._presence_verifier) is MacOSLocalUserPresenceVerifier
+            ):
+                self._presence_verifier._verify(attempt)
+            else:
+                self._presence_verifier.verify()
         except (PermissionError, RuntimeError):
+            if attempt is not None:
+                attempt.check()
             return observation
+        if attempt is not None:
+            attempt.check()
         after = self._sample()
+        if attempt is not None:
+            attempt.check()
         return after.observation(confirmed=after == before)
 
     def _sample(self) -> _LocalConsoleSnapshot:
         system_name = self._platform_name()
         if type(system_name) is not str or system_name != "Darwin":
             raise RuntimeError("macos_local_console_required")
         current_user = _bounded_observation_text(
             self._current_user_loader(),
             "current local user",
         )
         console_user = _bounded_observation_text(
             self._console_user_loader(),
             "macos console user",
         )
         login_session_id = _bounded_observation_text(
             self._login_session_loader(),
             "macos login session id",
         )
@@ -713,65 +859,76 @@ def _require_macos_gui_session(value: object) -> MacOSGuiSession:
 
 
 def _require_bool(value: object, label: str) -> bool:
     if type(value) is not bool:
         raise RuntimeError(f"{label} unavailable")
     return value
 
 
 def _macos_security_flag(security_module: object, name: str, bits: int) -> bool:
     value = getattr(security_module, name, None)
     if type(value) is not int:
         raise RuntimeError("macos security session unavailable")
     return bool(bits & value)
 
 
 def _evaluate_macos_local_authentication(
     localized_reason: str,
     timeout_seconds: float,
+    *,
+    attempt: _PresenceAttempt | None = None,
 ) -> bool:
+    state = attempt or _PresenceAttempt()
+    state.check()
     try:
         import LocalAuthentication
     except Exception:
         raise RuntimeError("macos_local_authentication_unavailable") from None
+    context = None
     try:
+        state.check()
         context = LocalAuthentication.LAContext.alloc().init()
         policy = LocalAuthentication.LAPolicyDeviceOwnerAuthentication
         can_evaluate = context.canEvaluatePolicy_error_(policy, None)
         if isinstance(can_evaluate, tuple):
             can_evaluate = can_evaluate[0]
         if can_evaluate is not True:
             raise RuntimeError("macos_local_authentication_unavailable")
-        completed = threading.Event()
-        result: dict[str, bool] = {}
-
-        def reply(success: object, error: object) -> None:
-            del error
-            result["success"] = success is True
-            completed.set()
-
-        context.evaluatePolicy_localizedReason_reply_(policy, localized_reason, reply)
-        if not completed.wait(timeout_seconds):
+        state.check()
+        context.evaluatePolicy_localizedReason_reply_(policy, localized_reason, state.reply)
+        if not state.wake.wait(timeout_seconds):
+            state.deny()
             raise RuntimeError("macos_local_authentication_timeout")
-        return result.get("success") is True
+        state.check()
+        return state.result()
     except RuntimeError:
         raise
     except Exception:
         raise RuntimeError("macos_local_authentication_unavailable") from None
+    finally:
+        # Preserve a successful result, but seal exceptional/no-reply paths.
+        with state.lock:
+            state.closed = True
+        if context is not None:
+            try:
+                context.invalidate()
+            except Exception:
+                state.deny()
+                raise RuntimeError("macos_local_authentication_unavailable") from None
 
 
 def _console_denial_payload(console: object) -> Mapping[str, object]:
     if type(console) is not LocalConsoleObservation:
         return {"console_observation": "invalid"}
     return {
         "interactive": console.interactive,
         "login_session_id": console.login_session_id,
         "os_user_confirmed": console.os_user_confirmed,
         "remote": console.remote,
         "ssh_connection": console.ssh_connection,
     }
 
 
 def _require_presence_binding(binding: ActionBinding) -> ActionBinding:
     if type(binding) is not ActionBinding:
         raise TypeError("action binding required")
     if binding.subject_id is None:

```

## apps/core/src/tuntun_core/bootstrap/action_memory.py

```diff
diff --git a/.superpowers/sdd/local-presence-async-action_memory.before.py b/apps/core/src/tuntun_core/bootstrap/action_memory.py
index b9f06db..b06cd6b 100644
--- a/.superpowers/sdd/local-presence-async-action_memory.before.py
+++ b/apps/core/src/tuntun_core/bootstrap/action_memory.py
@@ -68,38 +68,38 @@ from tuntun_core.services.actions.proposals import (
     ActionProposalService,
     ActionProposalUnitOfWorkFactory,
     StagedActionProposal,
 )
 from tuntun_core.services.actions.provenance import (
     ActionProposalProvenance,
 )
 from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
 from tuntun_core.services.actions.providers.identity import IdentityLocalActionProvider
 from tuntun_core.services.actions.providers.memory import MemoryLocalActionProvider
 from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort
 from tuntun_core.services.actions.receipt_audit import ActionReceiptAuditMapper
 from tuntun_core.services.actions.receipts import ActionReceiptAuthenticator, ActionReceiptValidator
 from tuntun_core.services.actions.source_receipts import AuditActionSourceReceiptService
 from tuntun_core.services.actions.validator import ActionValidator
 from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.local_presence import (
+    AsyncMacOSLocalConsoleInspector,
     LocalPresenceService,
-    MacOSLocalConsoleInspector,
 )
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 from tuntun_core.services.budget.guard import BudgetGuard
 from tuntun_core.services.data_lifecycle.backup import (
     BackupExternalActionProvider,
     BackupLifecycleActionCommandMapper,
     BackupLocalPresenceVerifier,
     BackupOperationsPort,
     BackupService,
     BackupSwitcherPort,
     PostDeletionBackupArchiveCreator,
     SecretProviderBackupKeyProvider,
     SecretProviderProfileExportIdentityProvider,
     SecretProviderProfileExportKeyProvider,
 )
 from tuntun_core.services.data_lifecycle.deletion import (
     ManagedBackupCatalogPort,
     ProfileDeletionService,
@@ -345,45 +345,46 @@ def _build_local_presence_service(
     *,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
 ) -> LocalPresenceService:
     return build_local_presence_service(
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         audit=AsyncAuditLedger(
             AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)
         ),
     )
 
 
 def _backup_local_presence_receipt_source(
     local_presence: LocalPresenceService,
 ) -> Any:
-    console = MacOSLocalConsoleInspector()
+    console = AsyncMacOSLocalConsoleInspector()
 
     async def issue(
         proposal: ValidatedActionProposal,
         auth: Any,
     ) -> object:
         if proposal.binding != auth.binding:
             raise PermissionError("backup_owner_presence_receipt_mismatch")
-        return await local_presence.issue(console.observe(), auth.binding)
+        observation = await console.observe()
+        return await local_presence.issue(observation, auth.binding)
 
     return issue
 
 
 def build_backup_external_action_provider(
     keys: Task1IdentityKeyBundle,
     *,
     receipts: ProductionActionReceiptFactory,
     destination_root: Path,
     async_uow_factory: AsyncUnitOfWorkFactory | None = None,
     clock: ClockPort | None = None,
     secret_provider: SecretProvider | None = None,
     switcher: BackupSwitcherPort | None = None,
     backups: BackupOperationsPort | None = None,
 ) -> BackupExternalActionProvider:
     if (
         type(keys) is not Task1IdentityKeyBundle
         or type(receipts) is not ProductionActionReceiptFactory

```

## tests/security/test_local_presence.py

```diff
diff --git a/.superpowers/sdd/local-presence-async-security-test.before.py b/tests/security/test_local_presence.py
index 132df73..c032ef3 100644
--- a/.superpowers/sdd/local-presence-async-security-test.before.py
+++ b/tests/security/test_local_presence.py
@@ -119,36 +119,39 @@ def _install_default_macos_adapter_stubs(
         @classmethod
         def init(cls) -> _LAContext:
             calls.append(("LocalAuthentication.LAContext.init", None))
             return cls()
 
         def canEvaluatePolicy_error_(self, policy: int, error: object) -> bool:
             calls.append(("LocalAuthentication.canEvaluatePolicy", policy))
             return True
 
         def evaluatePolicy_localizedReason_reply_(
             self,
             policy: int,
             localized_reason: str,
             reply: object,
         ) -> None:
             calls.append(("LocalAuthentication.evaluatePolicy", (policy, localized_reason)))
             reply(local_auth_accepts, None)
 
+        def invalidate(self) -> None:
+            calls.append(("LocalAuthentication.invalidate", None))
+
     local_auth = SimpleNamespace(
         LAContext=_LAContext,
         LAPolicyDeviceOwnerAuthentication=7,
     )
     monkeypatch.setitem(sys.modules, "Security", security)
     monkeypatch.setitem(sys.modules, "Quartz", quartz)
     monkeypatch.setitem(sys.modules, "LocalAuthentication", local_auth)
     monkeypatch.setattr(local_presence_module.platform, "system", lambda: "Darwin")
     monkeypatch.setattr(local_presence_module.os, "getuid", lambda: 501)
     monkeypatch.setattr(local_presence_module.os, "getsid", lambda _pid: 4242)
     monkeypatch.setattr(
         local_presence_module.pwd,
         "getpwuid",
         lambda _uid: SimpleNamespace(pw_name="alice"),
     )
 
     def subprocess_run(args: tuple[str, ...], **_kwargs: object) -> object:
         calls.append(("subprocess.run", args))

```

## tests/unit/auth/test_local_presence_async.py

```diff
diff --git a/tests/unit/auth/test_local_presence_async.py b/tests/unit/auth/test_local_presence_async.py
new file mode 100644
index 0000000..647f3fa
--- /dev/null
+++ b/tests/unit/auth/test_local_presence_async.py
@@ -0,0 +1,338 @@
+from __future__ import annotations
+
+import asyncio
+import sys
+import threading
+from types import SimpleNamespace
+from typing import Any
+
+import pytest
+from tuntun_core.bootstrap import action_memory
+from tuntun_core.services.auth import local_presence as lp
+
+
+class Native:
+    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
+        self.loop = loop
+        self.started = asyncio.Event()
+        self.invalidated = asyncio.Event()
+        self.reply: Any = None
+        self.invalidations = 0
+        self.block: threading.Event | None = None
+        self.capable = True
+        self.start_error = False
+        self.invalidate_error = False
+        self.force_timeout = False
+        self.immediate: list[bool] | None = None
+        self.contexts = [self]
+
+    def canEvaluatePolicy_error_(self, policy: object, error: object) -> tuple[bool, None]:
+        return self.capable, None
+
+    def evaluatePolicy_localizedReason_reply_(
+        self, policy: object, reason: str, reply: Any
+    ) -> None:
+        self.reply = reply
+        if self.force_timeout:
+            # Only this attempt's Event is changed; no elapsed sleep or global patch.
+            reply.__self__.wake.wait = lambda timeout: False
+        self.loop.call_soon_threadsafe(self.started.set)
+        if self.start_error:
+            raise ValueError("synthetic start failure")
+        if self.immediate is not None:
+            for accepted in self.immediate:
+                reply(accepted, None)
+        if self.block is not None:
+            self.block.wait()
+
+    def invalidate(self) -> None:
+        self.invalidations += 1
+        # A reentrant callback proves invalidate is outside the token lock.
+        if self.reply is not None:
+            self.reply(False, object())
+        self.loop.call_soon_threadsafe(self.invalidated.set)
+        if self.invalidate_error:
+            raise ValueError("synthetic invalidation failure")
+
+
+class Issuances(list[tuple[lp.LocalConsoleObservation, object, int]]):
+    def __init__(self) -> None:
+        super().__init__()
+        self.attempted: list[lp.LocalConsoleObservation] = []
+
+
+def compose(
+    monkeypatch: pytest.MonkeyPatch,
+) -> tuple[Native, lp.AsyncMacOSLocalConsoleInspector, Any, Any, Any, Issuances]:
+    loop = asyncio.get_running_loop()
+    native = Native(loop)
+    allocated = 0
+
+    def allocate() -> SimpleNamespace:
+        nonlocal allocated
+        context = native if allocated == 0 else Native(loop)
+        if allocated:
+            native.contexts.append(context)
+        allocated += 1
+        return SimpleNamespace(init=lambda: context)
+
+    monkeypatch.setitem(
+        sys.modules,
+        "LocalAuthentication",
+        SimpleNamespace(
+            LAContext=SimpleNamespace(alloc=allocate),
+            LAPolicyDeviceOwnerAuthentication=7,
+        ),
+    )
+    inspector = lp.MacOSLocalConsoleInspector(
+        platform_name=lambda: "Darwin",
+        environment={},
+        current_user_loader=lambda: "alice",
+        console_user_loader=lambda: "alice",
+        login_session_loader=lambda: "login",
+        security_session_loader=lambda: lp.MacOSSecuritySession("security", True, True, False),
+        gui_session_loader=lambda: lp.MacOSGuiSession(True, True, False),
+        screen_sharing_loader=lambda: False,
+    )
+    adapter = lp.AsyncMacOSLocalConsoleInspector(inspector, cleanup_seconds=0.0)
+    monkeypatch.setattr(action_memory, "AsyncMacOSLocalConsoleInspector", lambda: adapter)
+    issued = Issuances()
+
+    async def issue(observation: lp.LocalConsoleObservation, binding: object) -> str:
+        issued.attempted.append(observation)
+        lp._require_local_console(observation)
+        issued.append((observation, binding, threading.get_ident()))
+        return "receipt"
+
+    source = action_memory._backup_local_presence_receipt_source(SimpleNamespace(issue=issue))
+    binding = object()
+    proposal = SimpleNamespace(binding=binding)
+    auth = SimpleNamespace(binding=binding)
+    return native, adapter, source, proposal, auth, issued
+
+
+async def started(native: Native) -> None:
+    await asyncio.wait_for(native.started.wait(), 2)
+
+
+async def drained(adapter: lp.AsyncMacOSLocalConsoleInspector) -> None:
+    worker = adapter._worker
+    if worker is not None:
+        try:
+            await asyncio.wait_for(asyncio.shield(worker), 2)
+        except RuntimeError as exc:
+            assert str(exc) == "macos_local_authentication_cancelled"
+
+
+@pytest.mark.asyncio
+async def test_backup_source_is_nonblocking_and_issues_on_event_loop(monkeypatch):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    task = asyncio.create_task(source(proposal, auth))
+    await started(native)
+    assert not task.done() and issued == []
+    native.reply(True, None)
+    assert await asyncio.wait_for(task, 2) == "receipt"
+    assert len(issued) == 1
+    assert issued[0][0].os_user_confirmed is True
+    assert issued[0][2] == threading.get_ident()
+    assert issued.attempted == [issued[0][0]]
+    assert native.invalidations == 1
+
+
+@pytest.mark.asyncio
+async def test_mismatch_starts_no_worker(monkeypatch):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    auth.binding = object()
+    with pytest.raises(PermissionError, match="mismatch"):
+        await source(proposal, auth)
+    assert adapter._worker is None
+    assert native.reply is None and issued == []
+    assert issued.attempted == []
+
+
+@pytest.mark.asyncio
+async def test_cancel_pending_native_invalidates_and_ignores_late_success(monkeypatch):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    task = asyncio.create_task(source(proposal, auth))
+    await started(native)
+    task.cancel()
+    with pytest.raises(asyncio.CancelledError):
+        await task
+    await drained(adapter)
+    await asyncio.wait_for(native.invalidated.wait(), 2)
+    native.reply(True, None)
+    assert issued == [] and native.invalidations == 1
+    assert issued.attempted == []
+
+
+@pytest.mark.asyncio
+async def test_cancel_before_delivery_does_not_issue(monkeypatch):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    task = asyncio.create_task(source(proposal, auth))
+    await started(native)
+    # No yield between success and cancellation: event-loop delivery is not accepted.
+    native.reply(True, None)
+    task.cancel()
+    with pytest.raises(asyncio.CancelledError):
+        await task
+    await drained(adapter)
+    assert issued == []
+    assert issued.attempted == []
+
+
+@pytest.mark.asyncio
+async def test_cancel_before_task_start_does_not_authenticate(monkeypatch):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    task = asyncio.create_task(source(proposal, auth))
+    task.cancel()
+    with pytest.raises(asyncio.CancelledError):
+        await task
+    assert native.reply is None and adapter._worker is None and issued == []
+    assert issued.attempted == []
+
+
+@pytest.mark.asyncio
+async def test_uninterruptible_native_call_retains_busy_slot(monkeypatch):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    native.block = threading.Event()
+    task = asyncio.create_task(source(proposal, auth))
+    try:
+        await started(native)
+        task.cancel()
+        with pytest.raises(asyncio.CancelledError):
+            await task
+        with pytest.raises(RuntimeError, match="busy"):
+            await source(proposal, auth)
+        assert issued == []
+    finally:
+        native.block.set()
+        await drained(adapter)
+    native.reply(True, None)
+    assert issued == [] and native.invalidations == 1
+    assert issued.attempted == []
+
+
+@pytest.mark.asyncio
+async def test_native_timeout_invalidates_and_closes_late_reply(monkeypatch):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    # Zero deadline on the private evaluator is deterministic; public validation stays > 0.
+    with pytest.raises(RuntimeError, match="timeout"):
+        lp._evaluate_macos_local_authentication("test", 0.0)
+    native.reply(True, None)
+    assert native.invalidations == 1 and issued == []
+    assert issued.attempted == []
+
+
+@pytest.mark.asyncio
+async def test_cancelled_wrapper_does_not_release_running_worker(monkeypatch):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    native.block = threading.Event()
+    task = asyncio.create_task(source(proposal, auth))
+    terminal = None
+    try:
+        await started(native)
+        terminal = adapter._worker_terminal
+        adapter._worker.cancel()
+        with pytest.raises(asyncio.CancelledError):
+            await task
+        with pytest.raises(RuntimeError, match="busy"):
+            await source(proposal, auth)
+        assert issued == []
+    finally:
+        native.block.set()
+        if terminal is not None:
+            assert await asyncio.to_thread(terminal.wait, 2)
+    assert native.invalidations == 1 and issued == []
+    assert issued.attempted == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("failure", ["capability", "start", "invalidate", "timeout"])
+async def test_native_failure_invalidates_without_backup_issue(monkeypatch, failure):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    native.capable = failure != "capability"
+    native.start_error = failure == "start"
+    native.invalidate_error = failure == "invalidate"
+    native.force_timeout = failure == "timeout"
+    native.immediate = None if native.force_timeout else [True]
+    with pytest.raises(PermissionError, match="^interactive_local_console_required$"):
+        await source(proposal, auth)
+    assert native.invalidations == 1 and issued == []
+    assert len(issued.attempted) == 1
+    assert issued.attempted[0].os_user_confirmed is False
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("replies", [[True, False], [False, True]])
+async def test_native_first_terminal_callback_wins(monkeypatch, replies):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    native.immediate = replies
+    if replies[0]:
+        assert await source(proposal, auth) == "receipt"
+        assert len(issued) == 1
+    else:
+        with pytest.raises(PermissionError, match="^interactive_local_console_required$"):
+            await source(proposal, auth)
+        assert issued == []
+        assert len(issued.attempted) == 1
+        assert issued.attempted[0].os_user_confirmed is False
+    assert native.invalidations == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("cancel_wrapper", [False, True])
+async def test_fresh_attempt_after_actual_worker_exit(monkeypatch, cancel_wrapper):
+    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
+    native.block = threading.Event()
+    first = asyncio.create_task(source(proposal, auth))
+    terminal = None
+    try:
+        await started(native)
+        terminal = adapter._worker_terminal
+        if cancel_wrapper:
+            adapter._worker.cancel()
+        else:
+            first.cancel()
+        with pytest.raises(asyncio.CancelledError):
+            await first
+    finally:
+        native.block.set()
+        if terminal is not None:
+            assert await asyncio.to_thread(terminal.wait, 2)
+        if not cancel_wrapper:
+            await drained(adapter)
+    assert issued.attempted == []
+    # A barrier scheduled by allocation publishes the new context without polling.
+    allocated = asyncio.Event()
+    original = sys.modules["LocalAuthentication"].LAContext.alloc
+
+    loop = asyncio.get_running_loop()
+
+    def notify_allocate() -> Any:
+        result = original()
+        loop.call_soon_threadsafe(allocated.set)
+        return result
+
+    monkeypatch.setattr(sys.modules["LocalAuthentication"].LAContext, "alloc", notify_allocate)
+    second = asyncio.create_task(source(proposal, auth))
+    await asyncio.wait_for(allocated.wait(), 2)
+    fresh = native.contexts[1]
+    await started(fresh)
+    assert fresh is not native and native.invalidations == 1
+    fresh.reply(True, None)
+    assert await asyncio.wait_for(second, 2) == "receipt"
+    assert len(issued) == 1 and fresh.invalidations == 1
+    assert issued.attempted == [issued[0][0]]
+
+
+def test_injected_two_argument_evaluator_remains_compatible() -> None:
+    calls: list[tuple[str, float]] = []
+
+    def evaluate(reason: str, timeout: float) -> bool:
+        calls.append((reason, timeout))
+        return True
+
+    lp.MacOSLocalUserPresenceVerifier(
+        localized_reason="test", timeout_seconds=1.0, evaluator=evaluate
+    ).verify()
+    assert calls == [("test", 1.0)]

```

