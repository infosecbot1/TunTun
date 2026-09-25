# Local console post-auth revalidation — Task 1 brief

ROOT plan self-review: all adopted-spec requirements map to Task 1. No placeholders or signature mismatches; no major authority change. Existing linked worktree HEAD f779ee813929fdcf142d4adc681d2704c83f3a09. Both task paths were Git-clean before dispatch; new test absent. Production baseline SHA256 52c4c93d6802d0588ee97a547d9018495b63a71598e8b986f847770337076b0d. Use the complete task and constraints below. Report .superpowers/sdd/local-console-post-auth-task-1-report.md; include exact commands, relevant raw outputs, counts, exit statuses, self-review, scope, final hashes and explicit all-runtime-terminal handback. Do not update progress or other documents.

# Local Console Post-Auth Revalidation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prevent successful macOS authentication from confirming a console snapshot that changed during its prompt.

**Architecture:** Extract the inspector's existing sampling into a private immutable snapshot and project that snapshot into the unchanged public observation. After successful authentication, sample again and confirm only equal snapshots; return the final snapshot's flags on drift and propagate post-sample errors.

**Tech Stack:** Existing Python 3.12 `.venv`, pytest, dataclasses, Ruff and mypy; existing injected native adapter seams only.

## Global Constraints

Adopted specification: `docs/superpowers/specs/2026-09-23-local-console-post-auth-revalidation-design.md`.

Verbatim specification constraints:

> Only services/auth/local_presence.py and a new focused unit test file change;
> existing native inspector tests provide covering verification. Python3.12,
> existing environment, one runtime owner, no Git writes or external effects.

> No snapshot helper is public. Preserve exact explicit native inputs and existing
> constructor injection; do not add new providers, receipts, storage, caches, trust
> rules, file formats or native dependencies.

Verbatim inherited execution holds:

> No Git writes, commits, pushes, PRs, cleanup, installs, downloads, dependency synchronization or uv run.
> No external service, browser/listener, SSH, VPN/Reachy/provider action, native capture, installed database, Keychain or real credentials.

The dispatched implementer owns all runtime until explicit all-terminal handback.
ROOT, plan author and reviewers remain source-only during that handoff. Execute only
the source-audited commands below. Use apply_patch for all edits, preserve unrelated
dirty work, retain inherited warnings and do not suppress validation errors.
Commits are explicitly omitted under the hold; skill commit defaults do not apply.

Do not extend Quartz schema handling, cancellation/context invalidation, TTL,
installed-account binding or credential insertion. This is one prerequisite repair,
not complete first-owner onboarding or Phase1. ROOT handles final self-review and
may broaden source-audited coverage if results require it.

---

### Task 1: Revalidate the concrete console inspector after authentication

**Files:**

- Create `tests/unit/auth/test_local_console_post_auth.py` (directory confirmed).
- Modify `apps/core/src/tuntun_core/services/auth/local_presence.py` only.
- Cover without editing `tests/security/test_local_presence.py -k macos_local`.

**Interfaces:**

- Consume the existing constructor's injected platform, user, console, login,
  Security, GUI, screen-sharing, environment and presence-verifier inputs.
- Preserve `MacOSLocalConsoleInspector.observe() -> LocalConsoleObservation` and
  every public constructor/type. New private `_sample()` returns `_LocalConsoleSnapshot`.
- Initial denial and authentication PermissionError/RuntimeError return the initial
  flags with confirmation false; successful authentication triggers exactly one
  second sample. Second-sample exceptions propagate, never becoming old success.
- No positive observation is valid across later awaits merely because this repair
  sampled again. Complete snapshot equality includes identities as well as flags.

- [ ] **Step 1: Implementer creates the complete focused regression file via apply_patch.**

Use this complete content for `tests/unit/auth/test_local_console_post_auth.py`:

```python
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from tuntun_core.services.auth.local_presence import (
    LocalConsoleObservation,
    MacOSGuiSession,
    MacOSLocalConsoleInspector,
    MacOSSecuritySession,
)

_SECURITY = MacOSSecuritySession("security-a", True, True, False)
_GUI = MacOSGuiSession(True, True, False)
_SAMPLE_ORDER = [
    "platform", "current", "console", "login", "security", "gui", "sharing",
]
_SESSION = "login-a:security-a"


class _Harness:
    def __init__(self) -> None:
        self.state: dict[str, Any] = {
            "platform": "Darwin",
            "current": "alice",
            "console": "alice",
            "login": "login-a",
            "security": _SECURITY,
            "gui": _GUI,
            "sharing": False,
        }
        self.environment: dict[str, str] = {}
        self.events: list[str] = []
        self.on_verify: Callable[[], None] = lambda: None
        self.inspector = MacOSLocalConsoleInspector(
            platform_name=lambda: self.load("platform"),
            environment=self.environment,
            current_user_loader=lambda: self.load("current"),
            console_user_loader=lambda: self.load("console"),
            login_session_loader=lambda: self.load("login"),
            security_session_loader=lambda: self.load("security"),
            gui_session_loader=lambda: self.load("gui"),
            screen_sharing_loader=lambda: self.load("sharing"),
            presence_verifier=self,
        )

    def load(self, name: str) -> Any:
        self.events.append(name)
        value = self.state[name]
        if isinstance(value, BaseException):
            raise value
        return value

    def verify(self) -> None:
        self.events.append("authenticate")
        self.on_verify()


def _observation(
    *,
    interactive: bool = True,
    remote: bool = False,
    ssh: bool = False,
    confirmed: bool = False,
    session: str = _SESSION,
) -> LocalConsoleObservation:
    return LocalConsoleObservation(interactive, remote, ssh, confirmed, session)


def test_stable_console_is_sampled_twice_and_authenticates_once() -> None:
    harness = _Harness()

    assert harness.inspector.observe() == _observation(confirmed=True)
    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + _SAMPLE_ORDER


def test_each_observe_call_requires_its_own_authentication_and_samples() -> None:
    harness = _Harness()

    assert harness.inspector.observe() == _observation(confirmed=True)
    assert harness.inspector.observe() == _observation(confirmed=True)
    assert harness.events == (_SAMPLE_ORDER + ["authenticate"] + _SAMPLE_ORDER) * 2


_DRIFTS = [
    pytest.param({"current": "bob"}, False, False, _SESSION, id="current-user"),
    pytest.param({"console": "bob"}, False, False, _SESSION, id="console-user"),
    pytest.param(
        {"current": "bob", "console": "bob"}, True, False, _SESSION,
        id="matching-new-account",
    ),
    pytest.param({"login": "login-b"}, True, False, "login-b:security-a", id="login"),
    pytest.param(
        {"security": replace(_SECURITY, session_id="security-b")},
        True, False, "login-a:security-b", id="security-session",
    ),
    pytest.param(
        {"security": replace(_SECURITY, initialized=False)},
        False, False, _SESSION, id="security-initialized",
    ),
    pytest.param(
        {"security": replace(_SECURITY, has_graphic_access=False)},
        False, False, _SESSION, id="security-graphics",
    ),
    pytest.param(
        {"security": replace(_SECURITY, remote=True)},
        True, True, _SESSION, id="security-remote",
    ),
    pytest.param(
        {"gui": replace(_GUI, on_console=False)},
        False, False, _SESSION, id="gui-console",
    ),
    pytest.param(
        {"gui": replace(_GUI, login_done=False)},
        False, False, _SESSION, id="gui-login",
    ),
    pytest.param(
        {"gui": replace(_GUI, screen_locked=True)},
        False, False, _SESSION, id="gui-lock",
    ),
    pytest.param({"sharing": True}, True, True, _SESSION, id="screen-sharing"),
]


@pytest.mark.parametrize("changes,interactive,remote,session", _DRIFTS)
def test_post_auth_drift_denies_and_returns_final_observation(
    changes: dict[str, Any], interactive: bool, remote: bool, session: str,
) -> None:
    harness = _Harness()
    harness.on_verify = lambda: harness.state.update(changes)

    assert harness.inspector.observe() == _observation(
        interactive=interactive, remote=remote, session=session,
    )
    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + _SAMPLE_ORDER


@pytest.mark.parametrize("key", ["SSH_CLIENT", "SSH_CONNECTION", "SSH_TTY", "REMOTEHOST"])
def test_remote_environment_appearing_during_auth_denies(key: str) -> None:
    harness = _Harness()
    harness.on_verify = lambda: harness.environment.update({key: "synthetic-remote"})

    assert harness.inspector.observe() == _observation(remote=True, ssh=True)
    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + _SAMPLE_ORDER


@pytest.mark.parametrize("name", _SAMPLE_ORDER)
def test_post_auth_loader_unavailable_propagates_without_old_success(name: str) -> None:
    harness = _Harness()
    error = RuntimeError("synthetic_loader_unavailable")
    harness.on_verify = lambda: harness.state.update({name: error})

    with pytest.raises(RuntimeError, match="^synthetic_loader_unavailable$") as caught:
        harness.inspector.observe()

    assert caught.value is error
    prefix = _SAMPLE_ORDER[:_SAMPLE_ORDER.index(name) + 1]
    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + prefix


_MALFORMED = [
    pytest.param("platform", None, id="platform-type"),
    pytest.param("platform", "Linux", id="platform-changed"),
    pytest.param("current", None, id="current-type"),
    pytest.param("current", "", id="current-empty"),
    pytest.param("console", None, id="console-type"),
    pytest.param("console", "", id="console-empty"),
    pytest.param("login", None, id="login-type"),
    pytest.param("login", "x" * 129, id="login-bound"),
    pytest.param("security", object(), id="security-type"),
    pytest.param("security", replace(_SECURITY, session_id=""), id="security-id"),
    pytest.param("security", replace(_SECURITY, initialized=1), id="initialized-type"),
    pytest.param(
        "security", replace(_SECURITY, has_graphic_access=1), id="graphics-type",
    ),
    pytest.param("security", replace(_SECURITY, remote=0), id="remote-type"),
    pytest.param("gui", object(), id="gui-type"),
    pytest.param("gui", replace(_GUI, on_console=1), id="console-flag-type"),
    pytest.param("gui", replace(_GUI, login_done=1), id="login-flag-type"),
    pytest.param("gui", replace(_GUI, screen_locked=0), id="locked-flag-type"),
    pytest.param("sharing", 0, id="sharing-type"),
]


@pytest.mark.parametrize("name,value", _MALFORMED)
def test_post_auth_malformed_sample_propagates_without_old_success(
    name: str, value: Any,
) -> None:
    harness = _Harness()
    harness.on_verify = lambda: harness.state.update({name: value})

    with pytest.raises(RuntimeError):
        harness.inspector.observe()

    prefix = _SAMPLE_ORDER[:_SAMPLE_ORDER.index(name) + 1]
    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + prefix


@pytest.mark.parametrize(
    "changes,interactive,remote",
    [
        pytest.param({"current": "bob"}, False, False, id="wrong-current"),
        pytest.param({"console": "bob"}, False, False, id="wrong-console"),
        pytest.param(
            {"security": replace(_SECURITY, initialized=False)}, False, False,
            id="not-initialized",
        ),
        pytest.param(
            {"security": replace(_SECURITY, has_graphic_access=False)}, False, False,
            id="no-graphics",
        ),
        pytest.param(
            {"security": replace(_SECURITY, remote=True)}, True, True, id="remote",
        ),
        pytest.param({"gui": replace(_GUI, on_console=False)}, False, False, id="off-console"),
        pytest.param({"gui": replace(_GUI, login_done=False)}, False, False, id="not-logged-in"),
        pytest.param({"gui": replace(_GUI, screen_locked=True)}, False, False, id="locked"),
        pytest.param({"sharing": True}, True, True, id="sharing"),
    ],
)
def test_initial_invalid_console_never_prompts(
    changes: dict[str, Any], interactive: bool, remote: bool,
) -> None:
    harness = _Harness()
    harness.state.update(changes)

    assert harness.inspector.observe() == _observation(interactive=interactive, remote=remote)
    assert harness.events == _SAMPLE_ORDER


@pytest.mark.parametrize("key", ["SSH_CLIENT", "SSH_CONNECTION", "SSH_TTY", "REMOTEHOST"])
def test_initial_remote_environment_never_prompts(key: str) -> None:
    harness = _Harness()
    harness.environment[key] = "synthetic-remote"

    assert harness.inspector.observe() == _observation(remote=True, ssh=True)
    assert harness.events == _SAMPLE_ORDER


@pytest.mark.parametrize("name,value", _MALFORMED)
def test_initial_malformed_sample_never_prompts(name: str, value: Any) -> None:
    harness = _Harness()
    harness.state[name] = value

    with pytest.raises(RuntimeError):
        harness.inspector.observe()

    assert harness.events == _SAMPLE_ORDER[:_SAMPLE_ORDER.index(name) + 1]


@pytest.mark.parametrize("error_type", [PermissionError, RuntimeError])
def test_denied_authentication_does_not_resample(error_type: type[Exception]) -> None:
    harness = _Harness()

    def deny() -> None:
        harness.state["platform"] = AssertionError("must_not_resample_denied_auth")
        raise error_type("synthetic_auth_denial")

    harness.on_verify = deny

    assert harness.inspector.observe() == _observation()
    assert harness.events == _SAMPLE_ORDER + ["authenticate"]
```

All constructor inputs are explicit. `_Harness.verify` is an injected callback;
no system framework, subprocess, Keychain, clock, SQL or credential API is invoked.
Malformed typed dataclasses are intentional runtime validation probes, with no
type-ignore additions. Tests assert the public observation, not private snapshot
structure, and callback ordering proves the second sample occurs after auth.

- [ ] **Step 2: Implementer source-audits then records focused RED.**

From `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`:

```bash
.venv/bin/python -m pytest -q tests/unit/auth/test_local_console_post_auth.py --tb=short
```

Expected RED: post-auth drift returns old confirmed observations, loader-error cases
do not raise, and stable tests show missing second sample. Initial denial and
authentication refusal should already pass. Record actual counts and failures;
import/environment failures are not the intended regression proof.

- [ ] **Step 3: Implementer adds the complete minimal implementation via apply_patch.**

After `MacOSGuiSession` and before `MacOSLocalUserPresenceVerifier`, insert:

```python
@dataclass(frozen=True, slots=True)
class _LocalConsoleSnapshot:
    current_user: str
    console_user: str
    login_session_id: str
    security_session: MacOSSecuritySession
    gui_session: MacOSGuiSession
    screen_sharing: bool
    ssh_connection: bool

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
            remote=(
                self.ssh_connection or self.security_session.remote or self.screen_sharing
            ),
            ssh_connection=self.ssh_connection,
            os_user_confirmed=confirmed,
            login_session_id=f"{self.login_session_id}:{self.security_session.session_id}",
        )
```

Replace only `MacOSLocalConsoleInspector.observe` with these two complete methods;
retain its constructor and every existing native loader verbatim:

```python
    def observe(self) -> LocalConsoleObservation:
        before = self._sample()
        observation = before.observation()
        if not observation.interactive or observation.remote:
            return observation
        try:
            self._presence_verifier.verify()
        except (PermissionError, RuntimeError):
            return observation
        after = self._sample()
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
        security_session = _require_macos_security_session(self._security_session_loader())
        gui_session = _require_macos_gui_session(self._gui_session_loader())
        screen_sharing = _require_bool(
            self._screen_sharing_loader(),
            "macos screen sharing state",
        )
        ssh_connection = any(bool(self._environment.get(key)) for key in _REMOTE_ENVIRONMENT_KEYS)
        return _LocalConsoleSnapshot(
            current_user=current_user,
            console_user=console_user,
            login_session_id=login_session_id,
            security_session=security_session,
            gui_session=gui_session,
            screen_sharing=screen_sharing,
            ssh_connection=ssh_connection,
        )
```

The second `_sample()` must remain outside the authentication `try` block, so its
RuntimeError is not converted into an old observation. Equality is between frozen
snapshots containing frozen Security/GUI values. Never add this type to `__all__`.

- [ ] **Step 4: Implementer records focused GREEN and existing covering verification.**

```bash
.venv/bin/python -m pytest -q tests/unit/auth/test_local_console_post_auth.py --tb=short
.venv/bin/python -m pytest -q tests/security/test_local_presence.py -k macos_local --tb=short
```

Expected: all selected cases pass. Source-audit covering selection before execution:
explicit inspector cases inject all loaders; default-adapter cases call
`_install_default_macos_adapter_stubs`, which replaces Security/Quartz/LA modules,
subprocess execution and OS identity loaders; the verifier test injects its evaluator.
No selected case requests `auth_database`. Inspect collection/conftest fixtures for
new autouse behavior before authorizing the selection. Do not run unmocked native
inspection, actual OS authentication or the entire file by assumption.

- [ ] **Step 5: Implementer checks only changed-file quality and reviews the narrow scope.**

```bash
.venv/bin/ruff check apps/core/src/tuntun_core/services/auth/local_presence.py tests/unit/auth/test_local_console_post_auth.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/auth/local_presence.py tests/unit/auth/test_local_console_post_auth.py
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/services/auth/local_presence.py
```

Expected: changed production code passes its existing static requirements; record
inherited/environment issues separately. Formatting adjustment of the two changed
files is allowed if required; no suppression/config relaxation or dependency changes.
Implementer self-reviews exact spec coverage and confirms unchanged public constructor,
observations, native inputs, initial-denial behavior and exports. No claim extends
past the return of `observe()`. Record commands, terminal status and counts; commits
are omitted and all external holds remain active. ROOT owns final self-review.
