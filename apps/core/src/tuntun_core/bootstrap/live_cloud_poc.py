"""Fail-closed composition seam for the supervised live-cloud POC."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, cast

from tuntun_contracts.poc.framing import MAX_DIRECTION_BYTES, PttSessionOutcome
from tuntun_core.adapters.openai.poc_voice import run_live_cloud_simulated_turn
from tuntun_core.adapters.reachy.production_ptt import ReachyLiveVoiceTurnFactory
from tuntun_core.bootstrap.managed_live_cloud import (
    LiveCloudAdmission,
    ManagedLiveCloudComposition,
    run_managed_live_cloud,
)


class LiveCloudPocCompositionUnavailable(RuntimeError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)


class ReadinessDependency(Protocol):
    def require_ready(self) -> None: ...


class ProviderFreeLiveCloudRuntime(Protocol):
    @property
    def readiness_dependencies(self) -> tuple[ReadinessDependency, ...]: ...

    async def start(self) -> None: ...

    async def stop(self) -> None: ...


class ReachyLiveCloudRuntime(Protocol):
    async def run_live_cloud_turn(
        self,
        factory: ReachyLiveVoiceTurnFactory,
    ) -> PttSessionOutcome: ...


@dataclass(frozen=True, repr=False, slots=True)
class LiveCloudPocInstalledEvidence:
    """Typed placeholder for a future installed live-cloud authority probe."""

    authority_id: str
    generation: int
    observed_at: datetime

    def __post_init__(self) -> None:
        if (
            type(self.authority_id) is not str
            or self.authority_id != self.authority_id.strip()
            or not 1 <= len(self.authority_id.encode("utf-8")) <= 128
            or type(self.generation) is not int
            or self.generation < 1
            or type(self.observed_at) is not datetime
            or self.observed_at.tzinfo is None
            or self.observed_at.utcoffset() is None
        ):
            raise ValueError("live cloud installed evidence invalid")

    def __repr__(self) -> str:
        return "LiveCloudPocInstalledEvidence()"


@dataclass(frozen=True, repr=False, slots=True)
class LiveCloudPocDependencies:
    """Provider-free and provider-bearing hooks for one managed live-cloud run."""

    build_provider_free_container: Callable[[], ProviderFreeLiveCloudRuntime]
    admit_before_provider: Callable[[ProviderFreeLiveCloudRuntime], Awaitable[LiveCloudAdmission]]
    compose_after_admission: Callable[
        [ProviderFreeLiveCloudRuntime, LiveCloudAdmission],
        Awaitable[ManagedLiveCloudComposition],
    ]

    def __post_init__(self) -> None:
        if (
            not callable(self.build_provider_free_container)
            or not callable(self.admit_before_provider)
            or not callable(self.compose_after_admission)
        ):
            raise TypeError("live cloud poc dependency required")

    def __repr__(self) -> str:
        return "LiveCloudPocDependencies()"


RunLiveCloudTurn = Callable[[ReachyLiveVoiceTurnFactory], Awaitable[PttSessionOutcome]]


def installed_live_cloud_evidence_probe() -> LiveCloudPocInstalledEvidence:
    try:
        from tuntun_core.bootstrap.installed_live_cloud_production import (
            probe_installed_live_cloud_evidence,
        )

        return probe_installed_live_cloud_evidence()
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        raise LiveCloudPocCompositionUnavailable(
            "live-cloud-installed-evidence-unavailable"
        ) from None


def live_cloud_talk_gate_available(
    *,
    installed_evidence_probe: Callable[[], object] | None = None,
) -> bool:
    probe: Callable[[], object] = installed_live_cloud_evidence_probe
    if installed_evidence_probe is not None:
        probe = installed_evidence_probe
    try:
        evidence = probe()
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        return False
    return type(evidence) is LiveCloudPocInstalledEvidence


def production_live_cloud_dependencies() -> LiveCloudPocDependencies:
    try:
        from tuntun_core.bootstrap.installed_live_cloud_production import (
            build_production_live_cloud_dependencies,
        )

        return build_production_live_cloud_dependencies()
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        raise LiveCloudPocCompositionUnavailable(
            "live-cloud-installed-composer-unavailable"
        ) from None


async def run_live_cloud_simulated_managed(
    dependencies: LiveCloudPocDependencies,
    *,
    capture_pcm: bytes,
    turns: int,
    run_turn: RunLiveCloudTurn | None = None,
) -> list[PttSessionOutcome]:
    safe_capture_pcm = _require_simulated_capture(capture_pcm)
    _require_dependencies(dependencies)
    _require_turns(turns)
    turn_runner = run_turn
    if turn_runner is None:

        async def default_run_turn(factory: ReachyLiveVoiceTurnFactory) -> PttSessionOutcome:
            return await run_live_cloud_simulated_turn(factory, capture_pcm=safe_capture_pcm)

        turn_runner = default_run_turn

    async def operation(factory: ReachyLiveVoiceTurnFactory) -> list[PttSessionOutcome]:
        return [await _run_one_turn(turn_runner, factory) for _index in range(turns)]

    return await run_managed_live_cloud(
        build_provider_free_container=dependencies.build_provider_free_container,
        admit_before_provider=dependencies.admit_before_provider,
        compose_after_admission=dependencies.compose_after_admission,
        operation=operation,
    )


async def run_live_cloud_reachy_managed(
    dependencies: LiveCloudPocDependencies,
    *,
    runtime: ReachyLiveCloudRuntime,
    turns: int,
) -> list[PttSessionOutcome]:
    _require_dependencies(dependencies)
    _require_reachy_runtime(runtime)
    _require_turns(turns)

    async def operation(factory: ReachyLiveVoiceTurnFactory) -> list[PttSessionOutcome]:
        outcomes: list[PttSessionOutcome] = []
        for _index in range(turns):
            outcome = await runtime.run_live_cloud_turn(factory)
            outcomes.append(_require_outcome(outcome))
        return outcomes

    return await run_managed_live_cloud(
        build_provider_free_container=dependencies.build_provider_free_container,
        admit_before_provider=dependencies.admit_before_provider,
        compose_after_admission=dependencies.compose_after_admission,
        operation=operation,
    )


async def _run_one_turn(
    run_turn: RunLiveCloudTurn,
    factory: ReachyLiveVoiceTurnFactory,
) -> PttSessionOutcome:
    return _require_outcome(await run_turn(factory))


def _require_dependencies(candidate: object) -> LiveCloudPocDependencies:
    if type(candidate) is not LiveCloudPocDependencies:
        raise TypeError("live cloud poc dependencies required")
    return candidate


def _require_simulated_capture(candidate: object) -> bytes:
    if (
        type(candidate) is not bytes
        or not 2 <= len(candidate) <= MAX_DIRECTION_BYTES
        or len(candidate) % 2 != 0
    ):
        raise ValueError("live cloud simulated capture invalid")
    return candidate


def _require_reachy_runtime(candidate: object) -> ReachyLiveCloudRuntime:
    if not callable(getattr(candidate, "run_live_cloud_turn", None)):
        raise TypeError("live cloud reachy runtime required")
    return cast(ReachyLiveCloudRuntime, candidate)


def _require_turns(turns: object) -> int:
    if type(turns) is not int or not 1 <= turns <= 50:
        raise ValueError("live cloud turns invalid")
    return turns


def _require_outcome(candidate: object) -> PttSessionOutcome:
    if type(candidate) is not PttSessionOutcome:
        raise TypeError("live cloud turn outcome invalid")
    return candidate


__all__ = [
    "LiveCloudPocCompositionUnavailable",
    "LiveCloudPocDependencies",
    "LiveCloudPocInstalledEvidence",
    "ProviderFreeLiveCloudRuntime",
    "ReachyLiveCloudRuntime",
    "ReadinessDependency",
    "live_cloud_talk_gate_available",
    "production_live_cloud_dependencies",
    "run_live_cloud_reachy_managed",
    "run_live_cloud_simulated_managed",
]
