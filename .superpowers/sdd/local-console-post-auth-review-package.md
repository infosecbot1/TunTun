# Local console post-auth revalidation review package

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09 (uncommitted work; no Git writes authorized).
Task targets were Git-clean/absent at dispatch. Baseline production SHA256: 52c4c93d6802d0588ee97a547d9018495b63a71598e8b986f847770337076b0d.
Only this task's two paths are included. No commits. Independent reviews use this diff plus brief/report; do not rerun Git or tests.

```diff
diff --git a/apps/core/src/tuntun_core/services/auth/local_presence.py b/apps/core/src/tuntun_core/services/auth/local_presence.py
index a24ea09..ea95784 100644
--- a/apps/core/src/tuntun_core/services/auth/local_presence.py
+++ b/apps/core/src/tuntun_core/services/auth/local_presence.py
@@ -65,60 +65,87 @@ class LocalUserPresenceVerifierPort(Protocol):
 
 
 class LocalConsoleInspectorPort(Protocol):
     def observe(self) -> LocalConsoleObservation: ...
 
 
 @dataclass(frozen=True, slots=True)
 class LocalConsoleObservation:
     interactive: bool
     remote: bool
     ssh_connection: bool
     os_user_confirmed: bool
     login_session_id: str
 
 
 @dataclass(frozen=True, slots=True)
 class MacOSSecuritySession:
     session_id: str
     initialized: bool
     has_graphic_access: bool
     remote: bool
 
 
 @dataclass(frozen=True, slots=True)
 class MacOSGuiSession:
     on_console: bool
     login_done: bool
     screen_locked: bool
 
 
+@dataclass(frozen=True, slots=True)
+class _LocalConsoleSnapshot:
+    current_user: str
+    console_user: str
+    login_session_id: str
+    security_session: MacOSSecuritySession
+    gui_session: MacOSGuiSession
+    screen_sharing: bool
+    ssh_connection: bool
+
+    def observation(self, *, confirmed: bool = False) -> LocalConsoleObservation:
+        return LocalConsoleObservation(
+            interactive=(
+                self.current_user == self.console_user
+                and self.security_session.initialized
+                and self.security_session.has_graphic_access
+                and self.gui_session.on_console
+                and self.gui_session.login_done
+                and not self.gui_session.screen_locked
+            ),
+            remote=(self.ssh_connection or self.security_session.remote or self.screen_sharing),
+            ssh_connection=self.ssh_connection,
+            os_user_confirmed=confirmed,
+            login_session_id=f"{self.login_session_id}:{self.security_session.session_id}",
+        )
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
         self._evaluator = evaluator or _evaluate_macos_local_authentication
 
     def verify(self) -> None:
         if not self._evaluator(self._localized_reason, self._timeout_seconds):
             raise PermissionError("macos_local_user_presence_denied")
 
 
 class MacOSLocalConsoleInspector:
     """Derive local-console evidence from macOS process and console state."""
 
     def __init__(
         self,
@@ -135,104 +162,102 @@ class MacOSLocalConsoleInspector:
     ) -> None:
         if not callable(platform_name):
             raise TypeError("platform name loader must be callable")
         if current_user_loader is not None and not callable(current_user_loader):
             raise TypeError("current user loader must be callable")
         if console_user_loader is not None and not callable(console_user_loader):
             raise TypeError("console user loader must be callable")
         if login_session_loader is not None and not callable(login_session_loader):
             raise TypeError("login session loader must be callable")
         if security_session_loader is not None and not callable(security_session_loader):
             raise TypeError("security session loader must be callable")
         if gui_session_loader is not None and not callable(gui_session_loader):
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
+        before = self._sample()
+        observation = before.observation()
+        if not observation.interactive or observation.remote:
+            return observation
+        try:
+            self._presence_verifier.verify()
+        except (PermissionError, RuntimeError):
+            return observation
+        after = self._sample()
+        return after.observation(confirmed=after == before)
+
+    def _sample(self) -> _LocalConsoleSnapshot:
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
         security_session = _require_macos_security_session(self._security_session_loader())
         gui_session = _require_macos_gui_session(self._gui_session_loader())
         screen_sharing = _require_bool(
             self._screen_sharing_loader(),
             "macos screen sharing state",
         )
         ssh_connection = any(bool(self._environment.get(key)) for key in _REMOTE_ENVIRONMENT_KEYS)
-        remote = ssh_connection or security_session.remote or screen_sharing
-        interactive = (
-            current_user == console_user
-            and security_session.initialized
-            and security_session.has_graphic_access
-            and gui_session.on_console
-            and gui_session.login_done
-            and not gui_session.screen_locked
-        )
-        os_user_confirmed = False
-        if interactive and not remote:
-            try:
-                self._presence_verifier.verify()
-                os_user_confirmed = True
-            except (PermissionError, RuntimeError):
-                os_user_confirmed = False
-        return LocalConsoleObservation(
-            interactive=interactive,
-            remote=remote,
+        return _LocalConsoleSnapshot(
+            current_user=current_user,
+            console_user=console_user,
+            login_session_id=login_session_id,
+            security_session=security_session,
+            gui_session=gui_session,
+            screen_sharing=screen_sharing,
             ssh_connection=ssh_connection,
-            os_user_confirmed=os_user_confirmed,
-            login_session_id=f"{login_session_id}:{security_session.session_id}",
         )
 
     @staticmethod
     def _current_user() -> str:
         try:
             return pwd.getpwuid(os.getuid()).pw_name
         except Exception:
             raise RuntimeError("macos_current_user_unavailable") from None
 
     @staticmethod
     def _console_user() -> str:
         try:
             completed = subprocess.run(
                 ("/usr/bin/stat", "-f", "%Su", "/dev/console"),
                 check=True,
                 capture_output=True,
                 text=True,
                 timeout=2,
             )
         except Exception:
             raise RuntimeError("macos_console_user_unavailable") from None
         return completed.stdout.strip()
 
     @staticmethod
     def _login_session_id() -> str:
         try:
             return f"console:{pwd.getpwuid(os.getuid()).pw_name}:{os.getsid(0)}"
         except Exception:
             raise RuntimeError("macos_login_session_unavailable") from None
 
diff --git a/tests/unit/auth/test_local_console_post_auth.py b/tests/unit/auth/test_local_console_post_auth.py
new file mode 100644
index 0000000..cd75f32
--- /dev/null
+++ b/tests/unit/auth/test_local_console_post_auth.py
@@ -0,0 +1,311 @@
+from __future__ import annotations
+
+from collections.abc import Callable
+from dataclasses import replace
+from typing import Any
+
+import pytest
+from tuntun_core.services.auth.local_presence import (
+    LocalConsoleObservation,
+    MacOSGuiSession,
+    MacOSLocalConsoleInspector,
+    MacOSSecuritySession,
+)
+
+_SECURITY = MacOSSecuritySession("security-a", True, True, False)
+_GUI = MacOSGuiSession(True, True, False)
+_SAMPLE_ORDER = [
+    "platform",
+    "current",
+    "console",
+    "login",
+    "security",
+    "gui",
+    "sharing",
+]
+_SESSION = "login-a:security-a"
+
+
+class _Harness:
+    def __init__(self) -> None:
+        self.state: dict[str, Any] = {
+            "platform": "Darwin",
+            "current": "alice",
+            "console": "alice",
+            "login": "login-a",
+            "security": _SECURITY,
+            "gui": _GUI,
+            "sharing": False,
+        }
+        self.environment: dict[str, str] = {}
+        self.events: list[str] = []
+        self.on_verify: Callable[[], None] = lambda: None
+        self.inspector = MacOSLocalConsoleInspector(
+            platform_name=lambda: self.load("platform"),
+            environment=self.environment,
+            current_user_loader=lambda: self.load("current"),
+            console_user_loader=lambda: self.load("console"),
+            login_session_loader=lambda: self.load("login"),
+            security_session_loader=lambda: self.load("security"),
+            gui_session_loader=lambda: self.load("gui"),
+            screen_sharing_loader=lambda: self.load("sharing"),
+            presence_verifier=self,
+        )
+
+    def load(self, name: str) -> Any:
+        self.events.append(name)
+        value = self.state[name]
+        if isinstance(value, BaseException):
+            raise value
+        return value
+
+    def verify(self) -> None:
+        self.events.append("authenticate")
+        self.on_verify()
+
+
+def _observation(
+    *,
+    interactive: bool = True,
+    remote: bool = False,
+    ssh: bool = False,
+    confirmed: bool = False,
+    session: str = _SESSION,
+) -> LocalConsoleObservation:
+    return LocalConsoleObservation(interactive, remote, ssh, confirmed, session)
+
+
+def test_stable_console_is_sampled_twice_and_authenticates_once() -> None:
+    harness = _Harness()
+
+    assert harness.inspector.observe() == _observation(confirmed=True)
+    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + _SAMPLE_ORDER
+
+
+def test_each_observe_call_requires_its_own_authentication_and_samples() -> None:
+    harness = _Harness()
+
+    assert harness.inspector.observe() == _observation(confirmed=True)
+    assert harness.inspector.observe() == _observation(confirmed=True)
+    assert harness.events == (_SAMPLE_ORDER + ["authenticate"] + _SAMPLE_ORDER) * 2
+
+
+_DRIFTS = [
+    pytest.param({"current": "bob"}, False, False, _SESSION, id="current-user"),
+    pytest.param({"console": "bob"}, False, False, _SESSION, id="console-user"),
+    pytest.param(
+        {"current": "bob", "console": "bob"},
+        True,
+        False,
+        _SESSION,
+        id="matching-new-account",
+    ),
+    pytest.param({"login": "login-b"}, True, False, "login-b:security-a", id="login"),
+    pytest.param(
+        {"security": replace(_SECURITY, session_id="security-b")},
+        True,
+        False,
+        "login-a:security-b",
+        id="security-session",
+    ),
+    pytest.param(
+        {"security": replace(_SECURITY, initialized=False)},
+        False,
+        False,
+        _SESSION,
+        id="security-initialized",
+    ),
+    pytest.param(
+        {"security": replace(_SECURITY, has_graphic_access=False)},
+        False,
+        False,
+        _SESSION,
+        id="security-graphics",
+    ),
+    pytest.param(
+        {"security": replace(_SECURITY, remote=True)},
+        True,
+        True,
+        _SESSION,
+        id="security-remote",
+    ),
+    pytest.param(
+        {"gui": replace(_GUI, on_console=False)},
+        False,
+        False,
+        _SESSION,
+        id="gui-console",
+    ),
+    pytest.param(
+        {"gui": replace(_GUI, login_done=False)},
+        False,
+        False,
+        _SESSION,
+        id="gui-login",
+    ),
+    pytest.param(
+        {"gui": replace(_GUI, screen_locked=True)},
+        False,
+        False,
+        _SESSION,
+        id="gui-lock",
+    ),
+    pytest.param({"sharing": True}, True, True, _SESSION, id="screen-sharing"),
+]
+
+
+@pytest.mark.parametrize("changes,interactive,remote,session", _DRIFTS)
+def test_post_auth_drift_denies_and_returns_final_observation(
+    changes: dict[str, Any],
+    interactive: bool,
+    remote: bool,
+    session: str,
+) -> None:
+    harness = _Harness()
+    harness.on_verify = lambda: harness.state.update(changes)
+
+    assert harness.inspector.observe() == _observation(
+        interactive=interactive,
+        remote=remote,
+        session=session,
+    )
+    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + _SAMPLE_ORDER
+
+
+@pytest.mark.parametrize("key", ["SSH_CLIENT", "SSH_CONNECTION", "SSH_TTY", "REMOTEHOST"])
+def test_remote_environment_appearing_during_auth_denies(key: str) -> None:
+    harness = _Harness()
+    harness.on_verify = lambda: harness.environment.update({key: "synthetic-remote"})
+
+    assert harness.inspector.observe() == _observation(remote=True, ssh=True)
+    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + _SAMPLE_ORDER
+
+
+@pytest.mark.parametrize("name", _SAMPLE_ORDER)
+def test_post_auth_loader_unavailable_propagates_without_old_success(name: str) -> None:
+    harness = _Harness()
+    error = RuntimeError("synthetic_loader_unavailable")
+    harness.on_verify = lambda: harness.state.update({name: error})
+
+    with pytest.raises(RuntimeError, match="^synthetic_loader_unavailable$") as caught:
+        harness.inspector.observe()
+
+    assert caught.value is error
+    prefix = _SAMPLE_ORDER[: _SAMPLE_ORDER.index(name) + 1]
+    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + prefix
+
+
+_MALFORMED = [
+    pytest.param("platform", None, id="platform-type"),
+    pytest.param("platform", "Linux", id="platform-changed"),
+    pytest.param("current", None, id="current-type"),
+    pytest.param("current", "", id="current-empty"),
+    pytest.param("console", None, id="console-type"),
+    pytest.param("console", "", id="console-empty"),
+    pytest.param("login", None, id="login-type"),
+    pytest.param("login", "x" * 129, id="login-bound"),
+    pytest.param("security", object(), id="security-type"),
+    pytest.param("security", replace(_SECURITY, session_id=""), id="security-id"),
+    pytest.param("security", replace(_SECURITY, initialized=1), id="initialized-type"),
+    pytest.param(
+        "security",
+        replace(_SECURITY, has_graphic_access=1),
+        id="graphics-type",
+    ),
+    pytest.param("security", replace(_SECURITY, remote=0), id="remote-type"),
+    pytest.param("gui", object(), id="gui-type"),
+    pytest.param("gui", replace(_GUI, on_console=1), id="console-flag-type"),
+    pytest.param("gui", replace(_GUI, login_done=1), id="login-flag-type"),
+    pytest.param("gui", replace(_GUI, screen_locked=0), id="locked-flag-type"),
+    pytest.param("sharing", 0, id="sharing-type"),
+]
+
+
+@pytest.mark.parametrize("name,value", _MALFORMED)
+def test_post_auth_malformed_sample_propagates_without_old_success(
+    name: str,
+    value: Any,
+) -> None:
+    harness = _Harness()
+    harness.on_verify = lambda: harness.state.update({name: value})
+
+    with pytest.raises(RuntimeError):
+        harness.inspector.observe()
+
+    prefix = _SAMPLE_ORDER[: _SAMPLE_ORDER.index(name) + 1]
+    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + prefix
+
+
+@pytest.mark.parametrize(
+    "changes,interactive,remote",
+    [
+        pytest.param({"current": "bob"}, False, False, id="wrong-current"),
+        pytest.param({"console": "bob"}, False, False, id="wrong-console"),
+        pytest.param(
+            {"security": replace(_SECURITY, initialized=False)},
+            False,
+            False,
+            id="not-initialized",
+        ),
+        pytest.param(
+            {"security": replace(_SECURITY, has_graphic_access=False)},
+            False,
+            False,
+            id="no-graphics",
+        ),
+        pytest.param(
+            {"security": replace(_SECURITY, remote=True)},
+            True,
+            True,
+            id="remote",
+        ),
+        pytest.param({"gui": replace(_GUI, on_console=False)}, False, False, id="off-console"),
+        pytest.param({"gui": replace(_GUI, login_done=False)}, False, False, id="not-logged-in"),
+        pytest.param({"gui": replace(_GUI, screen_locked=True)}, False, False, id="locked"),
+        pytest.param({"sharing": True}, True, True, id="sharing"),
+    ],
+)
+def test_initial_invalid_console_never_prompts(
+    changes: dict[str, Any],
+    interactive: bool,
+    remote: bool,
+) -> None:
+    harness = _Harness()
+    harness.state.update(changes)
+
+    assert harness.inspector.observe() == _observation(interactive=interactive, remote=remote)
+    assert harness.events == _SAMPLE_ORDER
+
+
+@pytest.mark.parametrize("key", ["SSH_CLIENT", "SSH_CONNECTION", "SSH_TTY", "REMOTEHOST"])
+def test_initial_remote_environment_never_prompts(key: str) -> None:
+    harness = _Harness()
+    harness.environment[key] = "synthetic-remote"
+
+    assert harness.inspector.observe() == _observation(remote=True, ssh=True)
+    assert harness.events == _SAMPLE_ORDER
+
+
+@pytest.mark.parametrize("name,value", _MALFORMED)
+def test_initial_malformed_sample_never_prompts(name: str, value: Any) -> None:
+    harness = _Harness()
+    harness.state[name] = value
+
+    with pytest.raises(RuntimeError):
+        harness.inspector.observe()
+
+    assert harness.events == _SAMPLE_ORDER[: _SAMPLE_ORDER.index(name) + 1]
+
+
+@pytest.mark.parametrize("error_type", [PermissionError, RuntimeError])
+def test_denied_authentication_does_not_resample(error_type: type[Exception]) -> None:
+    harness = _Harness()
+
+    def deny() -> None:
+        harness.state["platform"] = AssertionError("must_not_resample_denied_auth")
+        raise error_type("synthetic_auth_denial")
+
+    harness.on_verify = deny
+
+    assert harness.inspector.observe() == _observation()
+    assert harness.events == _SAMPLE_ORDER + ["authenticate"]

```
