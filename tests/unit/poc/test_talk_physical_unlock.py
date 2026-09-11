from __future__ import annotations

from typing import Any

import pytest
import tuntun_core.cli.commands.talk as talk_commands
from tuntun_contracts.poc.framing import PttInputMode, PttSessionOutcome
from tuntun_core.adapters.reachy.production_ptt import ReachyTalkReadiness
from tuntun_core.bootstrap.live_cloud_poc import LiveCloudPocDependencies
from tuntun_core.bootstrap.managed_live_cloud import (
    LiveCloudAdmission,
    ManagedLiveCloudComposition,
)
from tuntun_core.cli.main import app
from typer.testing import CliRunner


class _Ready:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    def require_ready(self) -> None:
        self._events.append("ready")


class _ProviderFreeContainer:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.readiness_dependencies: tuple[_Ready, ...] = (_Ready(events),)

    async def start(self) -> None:
        self._events.append("start")

    async def stop(self) -> None:
        self._events.append("stop")


class _Sessions:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def close_context(self) -> bool:
        self._events.append("close_context")
        return True


class _Factory:
    async def open(self, *, turn_id: Any, clock: Any) -> Any:
        raise AssertionError((turn_id, clock))


class _InactiveRuntime:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    def readiness(self) -> ReachyTalkReadiness:
        self._events.append("readiness")
        return ReachyTalkReadiness(deployment_active=False, input_mode=None)

    async def run_live_cloud_turn(self, factory: Any) -> PttSessionOutcome:
        self._events.append(f"turn:{type(factory).__name__}")
        return PttSessionOutcome.COMPLETED


class _ActiveRuntime:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    def readiness(self) -> ReachyTalkReadiness:
        self._events.append("readiness")
        return ReachyTalkReadiness(
            deployment_active=True,
            input_mode=PttInputMode.REACHY_LOCAL,
        )

    async def run_live_cloud_turn(self, factory: Any) -> PttSessionOutcome:
        self._events.append(f"turn:{type(factory).__name__}")
        return PttSessionOutcome.COMPLETED


def _dependencies(events: list[str]) -> LiveCloudPocDependencies:
    container = _ProviderFreeContainer(events)
    sessions = _Sessions(events)

    def build_provider_free_container() -> _ProviderFreeContainer:
        events.append("build_provider_free")
        return container

    async def admit_before_provider(candidate: object) -> LiveCloudAdmission:
        assert candidate is container
        events.append("admit")
        return LiveCloudAdmission(evidence=object(), sessions=sessions)

    async def compose_after_admission(
        candidate: object,
        admission: LiveCloudAdmission,
    ) -> ManagedLiveCloudComposition:
        assert candidate is container
        assert admission.sessions is sessions
        events.append("compose")
        return ManagedLiveCloudComposition(factory=_Factory())

    return LiveCloudPocDependencies(
        build_provider_free_container=build_provider_free_container,
        admit_before_provider=admit_before_provider,
        compose_after_admission=compose_after_admission,
    )


def _record_live_gate(
    monkeypatch: pytest.MonkeyPatch,
    events: list[str],
    *,
    available: bool,
) -> None:
    def live_gate_available() -> bool:
        events.append("live_gate")
        return available

    monkeypatch.setattr(talk_commands, "live_cloud_talk_gate_available", live_gate_available)


def _confirmation(events: list[str]) -> bool:
    events.append("confirm")
    return True


def _active_runtime(events: list[str]) -> _ActiveRuntime:
    events.append("runtime")
    return _ActiveRuntime(events)


def _inactive_runtime(events: list[str]) -> _InactiveRuntime:
    events.append("runtime")
    return _InactiveRuntime(events)


def _recorded_dependencies(events: list[str]) -> LiveCloudPocDependencies:
    events.append("dependencies")
    return _dependencies(events)


def test_live_cloud_ssh_does_not_probe_live_gate_without_hardware_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    _record_live_gate(monkeypatch, events, available=True)
    monkeypatch.setattr(
        talk_commands,
        "confirm_live_cloud_disclosure",
        lambda: _confirmation(events),
    )
    monkeypatch.setattr(
        talk_commands,
        "build_reachy_talk_runtime",
        lambda: _active_runtime(events),
    )

    result = CliRunner().invoke(
        app,
        ["talk", "--mode", "live-cloud", "--transport", "ssh"],
        env={"TUNTUN_ALLOW_LIVE_CLOUD": "1"},
    )

    assert result.exit_code == 70
    assert result.stderr == "reachy-a05-physical-supervision-required\n"
    assert events == []


def test_live_cloud_ssh_rejects_unavailable_live_gate_after_hardware_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    _record_live_gate(monkeypatch, events, available=False)
    monkeypatch.setattr(
        talk_commands,
        "confirm_live_cloud_disclosure",
        lambda: _confirmation(events),
    )
    monkeypatch.setattr(
        talk_commands,
        "build_reachy_talk_runtime",
        lambda: _active_runtime(events),
    )
    monkeypatch.setattr(
        talk_commands,
        "build_live_cloud_dependencies",
        lambda: _recorded_dependencies(events),
    )

    result = CliRunner().invoke(
        app,
        ["talk", "--mode", "live-cloud", "--transport", "ssh"],
        env={
            "TUNTUN_ALLOW_REACHY_HARDWARE": "1",
            "TUNTUN_ALLOW_LIVE_CLOUD": "1",
        },
    )

    assert result.exit_code == 65
    assert result.stderr == "unsupported-talk-mode\n"
    assert events == ["live_gate"]


def test_live_cloud_ssh_requires_active_deployment_before_live_cloud_approval(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    _record_live_gate(monkeypatch, events, available=True)
    monkeypatch.setattr(
        talk_commands,
        "confirm_live_cloud_disclosure",
        lambda: _confirmation(events),
    )
    monkeypatch.setattr(
        talk_commands,
        "build_reachy_talk_runtime",
        lambda: _inactive_runtime(events),
    )
    monkeypatch.setattr(
        talk_commands,
        "build_live_cloud_dependencies",
        lambda: _recorded_dependencies(events),
    )

    result = CliRunner().invoke(
        app,
        ["talk", "--mode", "live-cloud", "--transport", "ssh"],
        env={
            "TUNTUN_ALLOW_REACHY_HARDWARE": "1",
            "TUNTUN_ALLOW_LIVE_CLOUD": "1",
        },
    )

    assert result.exit_code == 65
    assert result.stderr == "unsupported-talk-mode\n"
    assert events == ["live_gate", "runtime", "readiness"]


def test_live_cloud_ssh_runs_reachy_turn_after_deployment_and_admission_gates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    _record_live_gate(monkeypatch, events, available=True)
    monkeypatch.setattr(
        talk_commands,
        "confirm_live_cloud_disclosure",
        lambda: _confirmation(events),
    )
    monkeypatch.setattr(
        talk_commands,
        "build_reachy_talk_runtime",
        lambda: _active_runtime(events),
    )
    monkeypatch.setattr(
        talk_commands,
        "build_live_cloud_dependencies",
        lambda: _recorded_dependencies(events),
    )

    result = CliRunner().invoke(
        app,
        ["talk", "--mode", "live-cloud", "--transport", "ssh"],
        env={
            "TUNTUN_ALLOW_REACHY_HARDWARE": "1",
            "TUNTUN_ALLOW_LIVE_CLOUD": "1",
        },
    )

    assert result.exit_code == 0
    assert result.stdout == "turns=1\noutcome=completed\n"
    assert result.stderr == ""
    assert events == [
        "live_gate",
        "runtime",
        "readiness",
        "confirm",
        "dependencies",
        "build_provider_free",
        "start",
        "ready",
        "admit",
        "ready",
        "compose",
        "ready",
        "turn:_ReadinessCheckedLiveVoiceTurnFactory",
        "close_context",
        "stop",
    ]


def test_live_cloud_simulated_preserves_live_gate_before_owner_approval(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    _record_live_gate(monkeypatch, events, available=True)
    monkeypatch.setattr(
        talk_commands,
        "confirm_live_cloud_disclosure",
        lambda: _confirmation(events) and False,
    )
    monkeypatch.setattr(
        talk_commands,
        "build_live_cloud_dependencies",
        lambda: _recorded_dependencies(events),
    )

    result = CliRunner().invoke(
        app,
        ["talk", "--mode", "live-cloud", "--transport", "simulated"],
        env={"TUNTUN_ALLOW_LIVE_CLOUD": "1"},
    )

    assert result.exit_code == 70
    assert result.stderr == "live-cloud-owner-approval-required\n"
    assert events == ["live_gate", "confirm"]
