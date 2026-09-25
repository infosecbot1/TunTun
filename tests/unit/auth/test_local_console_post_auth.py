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
    "platform",
    "current",
    "console",
    "login",
    "security",
    "gui",
    "sharing",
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
        {"current": "bob", "console": "bob"},
        True,
        False,
        _SESSION,
        id="matching-new-account",
    ),
    pytest.param({"login": "login-b"}, True, False, "login-b:security-a", id="login"),
    pytest.param(
        {"security": replace(_SECURITY, session_id="security-b")},
        True,
        False,
        "login-a:security-b",
        id="security-session",
    ),
    pytest.param(
        {"security": replace(_SECURITY, initialized=False)},
        False,
        False,
        _SESSION,
        id="security-initialized",
    ),
    pytest.param(
        {"security": replace(_SECURITY, has_graphic_access=False)},
        False,
        False,
        _SESSION,
        id="security-graphics",
    ),
    pytest.param(
        {"security": replace(_SECURITY, remote=True)},
        True,
        True,
        _SESSION,
        id="security-remote",
    ),
    pytest.param(
        {"gui": replace(_GUI, on_console=False)},
        False,
        False,
        _SESSION,
        id="gui-console",
    ),
    pytest.param(
        {"gui": replace(_GUI, login_done=False)},
        False,
        False,
        _SESSION,
        id="gui-login",
    ),
    pytest.param(
        {"gui": replace(_GUI, screen_locked=True)},
        False,
        False,
        _SESSION,
        id="gui-lock",
    ),
    pytest.param({"sharing": True}, True, True, _SESSION, id="screen-sharing"),
]


@pytest.mark.parametrize("changes,interactive,remote,session", _DRIFTS)
def test_post_auth_drift_denies_and_returns_final_observation(
    changes: dict[str, Any],
    interactive: bool,
    remote: bool,
    session: str,
) -> None:
    harness = _Harness()
    harness.on_verify = lambda: harness.state.update(changes)

    assert harness.inspector.observe() == _observation(
        interactive=interactive,
        remote=remote,
        session=session,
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
    prefix = _SAMPLE_ORDER[: _SAMPLE_ORDER.index(name) + 1]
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
        "security",
        replace(_SECURITY, has_graphic_access=1),
        id="graphics-type",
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
    name: str,
    value: Any,
) -> None:
    harness = _Harness()
    harness.on_verify = lambda: harness.state.update({name: value})

    with pytest.raises(RuntimeError):
        harness.inspector.observe()

    prefix = _SAMPLE_ORDER[: _SAMPLE_ORDER.index(name) + 1]
    assert harness.events == _SAMPLE_ORDER + ["authenticate"] + prefix


@pytest.mark.parametrize(
    "changes,interactive,remote",
    [
        pytest.param({"current": "bob"}, False, False, id="wrong-current"),
        pytest.param({"console": "bob"}, False, False, id="wrong-console"),
        pytest.param(
            {"security": replace(_SECURITY, initialized=False)},
            False,
            False,
            id="not-initialized",
        ),
        pytest.param(
            {"security": replace(_SECURITY, has_graphic_access=False)},
            False,
            False,
            id="no-graphics",
        ),
        pytest.param(
            {"security": replace(_SECURITY, remote=True)},
            True,
            True,
            id="remote",
        ),
        pytest.param({"gui": replace(_GUI, on_console=False)}, False, False, id="off-console"),
        pytest.param({"gui": replace(_GUI, login_done=False)}, False, False, id="not-logged-in"),
        pytest.param({"gui": replace(_GUI, screen_locked=True)}, False, False, id="locked"),
        pytest.param({"sharing": True}, True, True, id="sharing"),
    ],
)
def test_initial_invalid_console_never_prompts(
    changes: dict[str, Any],
    interactive: bool,
    remote: bool,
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

    assert harness.events == _SAMPLE_ORDER[: _SAMPLE_ORDER.index(name) + 1]


@pytest.mark.parametrize("error_type", [PermissionError, RuntimeError])
def test_denied_authentication_does_not_resample(error_type: type[Exception]) -> None:
    harness = _Harness()

    def deny() -> None:
        harness.state["platform"] = AssertionError("must_not_resample_denied_auth")
        raise error_type("synthetic_auth_denial")

    harness.on_verify = deny

    assert harness.inspector.observe() == _observation()
    assert harness.events == _SAMPLE_ORDER + ["authenticate"]
