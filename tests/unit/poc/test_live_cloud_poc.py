from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast

import pytest
import tuntun_core.bootstrap.installed_live_cloud_production as installed_production
from tuntun_contracts.poc.framing import MAX_DIRECTION_BYTES, PttSessionOutcome
from tuntun_core.bootstrap.live_cloud_poc import (
    LiveCloudPocDependencies,
    LiveCloudPocInstalledEvidence,
    installed_live_cloud_evidence_probe,
    live_cloud_talk_gate_available,
    production_live_cloud_dependencies,
    run_live_cloud_reachy_managed,
    run_live_cloud_simulated_managed,
)
from tuntun_core.bootstrap.managed_live_cloud import (
    LiveCloudAdmission,
    ManagedLiveCloudComposition,
)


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


class _Runtime:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def run_live_cloud_turn(self, factory: Any) -> PttSessionOutcome:
        self._events.append(("reachy_turn", factory).__repr__())
        return PttSessionOutcome.COMPLETED


def _dependencies(
    events: list[str],
) -> LiveCloudPocDependencies:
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
        events.append("open_provider_credentials")
        return ManagedLiveCloudComposition(factory=_Factory())

    return LiveCloudPocDependencies(
        build_provider_free_container=build_provider_free_container,
        admit_before_provider=admit_before_provider,
        compose_after_admission=compose_after_admission,
    )


@pytest.mark.asyncio
async def test_simulated_operation_uses_managed_lifecycle_before_provider_credentials() -> None:
    events: list[str] = []

    async def run_turn(factory: Any) -> PttSessionOutcome:
        events.append(("simulated_turn", factory).__repr__())
        return PttSessionOutcome.COMPLETED

    outcomes = await run_live_cloud_simulated_managed(
        _dependencies(events),
        capture_pcm=b"\x00\x00",
        turns=2,
        run_turn=run_turn,
    )

    assert outcomes == [PttSessionOutcome.COMPLETED, PttSessionOutcome.COMPLETED]
    assert events[:6] == [
        "build_provider_free",
        "start",
        "ready",
        "admit",
        "ready",
        "open_provider_credentials",
    ]
    assert events[-2:] == ["close_context", "stop"]
    assert events.count("open_provider_credentials") == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "capture_pcm",
    (
        object(),
        b"",
        b"\x00",
        b"\x00\x00" * ((MAX_DIRECTION_BYTES // 2) + 1),
    ),
    ids=("wrong-type", "empty", "odd", "oversized"),
)
async def test_simulated_rejects_invalid_capture_before_managed_lifecycle(
    capture_pcm: object,
) -> None:
    events: list[str] = []

    with pytest.raises(ValueError, match="live cloud simulated capture invalid"):
        await run_live_cloud_simulated_managed(
            _dependencies(events),
            capture_pcm=cast(bytes, capture_pcm),
            turns=1,
        )

    assert events == []


@pytest.mark.asyncio
async def test_simulated_malformed_turn_outcome_closes_context_and_container() -> None:
    events: list[str] = []

    async def run_turn(_factory: Any) -> PttSessionOutcome:
        events.append("malformed_outcome")
        return cast(PttSessionOutcome, "completed")

    with pytest.raises(TypeError, match="live cloud turn outcome invalid"):
        await run_live_cloud_simulated_managed(
            _dependencies(events),
            capture_pcm=b"\x00\x00",
            turns=1,
            run_turn=run_turn,
        )

    assert "malformed_outcome" in events
    assert events[-2:] == ["close_context", "stop"]


@pytest.mark.asyncio
async def test_reachy_operation_uses_same_managed_lifecycle() -> None:
    events: list[str] = []

    outcomes = await run_live_cloud_reachy_managed(
        _dependencies(events),
        runtime=_Runtime(events),
        turns=1,
    )

    assert outcomes == [PttSessionOutcome.COMPLETED]
    assert events[:6] == [
        "build_provider_free",
        "start",
        "ready",
        "admit",
        "ready",
        "open_provider_credentials",
    ]
    assert events[-2:] == ["close_context", "stop"]


def test_default_production_hooks_fail_closed_without_installed_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unavailable() -> Any:
        raise PermissionError("installed state unavailable")

    monkeypatch.setattr(
        installed_production,
        "probe_installed_live_cloud_evidence",
        unavailable,
    )
    monkeypatch.setattr(
        installed_production,
        "build_production_live_cloud_dependencies",
        unavailable,
    )

    assert live_cloud_talk_gate_available() is False
    with pytest.raises(RuntimeError, match="live-cloud-installed-composer-unavailable"):
        production_live_cloud_dependencies()


def test_default_production_hooks_delegate_to_installed_composition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    evidence = LiveCloudPocInstalledEvidence(
        authority_id="installed:poc-live-cloud",
        generation=3,
        observed_at=datetime.now(UTC),
    )
    dependencies = _dependencies([])
    monkeypatch.setattr(
        installed_production,
        "probe_installed_live_cloud_evidence",
        lambda: evidence,
    )
    monkeypatch.setattr(
        installed_production,
        "build_production_live_cloud_dependencies",
        lambda: dependencies,
    )

    assert installed_live_cloud_evidence_probe() is evidence
    assert live_cloud_talk_gate_available() is True
    assert production_live_cloud_dependencies() is dependencies


def test_live_gate_requires_concrete_current_installed_evidence() -> None:
    assert (
        live_cloud_talk_gate_available(
            installed_evidence_probe=lambda: LiveCloudPocInstalledEvidence(
                authority_id="installed:poc-live-cloud",
                generation=1,
                observed_at=datetime.now(UTC),
            )
        )
        is True
    )

    assert live_cloud_talk_gate_available(installed_evidence_probe=lambda: object()) is False


def test_dependency_shape_rejects_non_callable_provider_hooks() -> None:
    async def admit(_candidate: object) -> LiveCloudAdmission:
        raise AssertionError

    async def compose(
        _candidate: object,
        _admission: LiveCloudAdmission,
    ) -> ManagedLiveCloudComposition:
        raise AssertionError

    with pytest.raises(TypeError, match="live cloud poc dependency required"):
        LiveCloudPocDependencies(
            build_provider_free_container=object(),  # type: ignore[arg-type]
            admit_before_provider=admit,
            compose_after_admission=compose,
        )
