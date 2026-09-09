from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from tuntun_core.adapters.reachy.production_ptt import ReachyLivePttSafetyAuthority
from tuntun_core.bootstrap.installed_live_cloud_composer import (
    InstalledLiveCloudComposer,
)
from tuntun_core.bootstrap.managed_live_cloud import (
    LiveCloudAdmission,
    ManagedLiveCloudComposition,
)

NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return NOW


class _Resources:
    def __init__(self, events: list[str], *, failure: BaseException | None = None) -> None:
        self.events = events
        self.failure = failure

    def require_current(self, now: datetime) -> None:
        assert now == NOW
        self.events.append("resources_current")
        if self.failure is not None:
            raise self.failure


class _Ready:
    def require_ready(self) -> None:
        return None


class _Runtime:
    readiness_dependencies = (_Ready(),)

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None


class _Sessions:
    async def close_context(self) -> bool:
        return True


class _Factory:
    async def open(self, *, turn_id: UUID, clock: Any) -> Any:
        raise AssertionError((turn_id, clock))


def _composer(
    events: list[str],
    *,
    resources: _Resources | None = None,
) -> tuple[InstalledLiveCloudComposer, _Runtime, LiveCloudAdmission]:
    runtime = _Runtime()
    admission = LiveCloudAdmission(evidence=object(), sessions=_Sessions())

    def build(authority: ReachyLivePttSafetyAuthority) -> _Runtime:
        assert type(authority) is ReachyLivePttSafetyAuthority
        events.append("build")
        return runtime

    async def admit(candidate: object) -> LiveCloudAdmission:
        assert candidate is runtime
        events.append("admit")
        return admission

    async def compose(
        candidate: object,
        admitted: LiveCloudAdmission,
        authority: ReachyLivePttSafetyAuthority,
    ) -> _Factory:
        assert candidate is runtime
        assert admitted is admission
        assert type(authority) is ReachyLivePttSafetyAuthority
        events.append("compose")
        return _Factory()

    return (
        InstalledLiveCloudComposer(
            resources=resources or _Resources(events),
            clock=_Clock(),
            build_provider_free=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
        ),
        runtime,
        admission,
    )


@pytest.mark.asyncio
async def test_composer_is_one_shot_and_rechecks_resources_at_each_boundary() -> None:
    events: list[str] = []
    composer, runtime, admission = _composer(events)
    dependencies = composer.dependencies()

    built = dependencies.build_provider_free_container()
    admitted = await dependencies.admit_before_provider(built)
    composition = await dependencies.compose_after_admission(built, admitted)

    assert built is runtime
    assert admitted is admission
    assert type(composition) is ManagedLiveCloudComposition
    assert events == [
        "resources_current",
        "build",
        "resources_current",
        "admit",
        "resources_current",
        "compose",
    ]
    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        dependencies.build_provider_free_container()
    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        await dependencies.admit_before_provider(runtime)
    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        await dependencies.compose_after_admission(runtime, admission)


@pytest.mark.asyncio
async def test_composer_rejects_cross_runtime_and_cross_admission_without_delegate_call() -> None:
    events: list[str] = []
    composer, runtime, admission = _composer(events)
    dependencies = composer.dependencies()
    assert dependencies.build_provider_free_container() is runtime

    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        await dependencies.admit_before_provider(_Runtime())
    assert events == ["resources_current", "build"]

    # A failed authority transition terminalizes the one-shot composer.
    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        await dependencies.admit_before_provider(runtime)

    second_events: list[str] = []
    second, second_runtime, _second_admission = _composer(second_events)
    second_dependencies = second.dependencies()
    second_dependencies.build_provider_free_container()
    accepted = await second_dependencies.admit_before_provider(second_runtime)
    assert accepted is not admission
    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        await second_dependencies.compose_after_admission(second_runtime, admission)
    assert second_events == [
        "resources_current",
        "build",
        "resources_current",
        "admit",
    ]


@pytest.mark.asyncio
async def test_resource_withdrawal_blocks_next_boundary_and_terminalizes_composer() -> None:
    events: list[str] = []
    resources = _Resources(events)
    composer, runtime, _admission = _composer(events, resources=resources)
    dependencies = composer.dependencies()
    dependencies.build_provider_free_container()
    resources.failure = PermissionError("stale")

    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        await dependencies.admit_before_provider(runtime)

    assert events == ["resources_current", "build", "resources_current"]
    resources.failure = None
    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        await dependencies.admit_before_provider(runtime)


def test_build_failure_is_content_free_and_terminal() -> None:
    events: list[str] = []
    resources = _Resources(events, failure=RuntimeError("sensitive-resource-detail"))
    composer, _runtime, _admission = _composer(events, resources=resources)
    dependencies = composer.dependencies()

    with pytest.raises(PermissionError) as captured:
        dependencies.build_provider_free_container()

    assert str(captured.value) == "installed_live_cloud_composer_unavailable"
    assert captured.value.__cause__ is None
    resources.failure = None
    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        dependencies.build_provider_free_container()


def test_composer_rejects_invalid_ports_before_any_resource_probe() -> None:
    events: list[str] = []
    resources = _Resources(events)

    with pytest.raises(TypeError, match="installed live cloud composer dependency required"):
        InstalledLiveCloudComposer(
            resources=resources,
            clock=_Clock(),
            build_provider_free=object(),
            admit_before_provider=object(),
            compose_after_admission=object(),
        )

    assert events == []


@pytest.mark.asyncio
async def test_cancelled_admission_is_preserved_and_terminalizes_composer() -> None:
    events: list[str] = []
    runtime = _Runtime()
    entered = asyncio.Event()

    def build(authority: ReachyLivePttSafetyAuthority) -> _Runtime:
        assert type(authority) is ReachyLivePttSafetyAuthority
        return runtime

    async def admit(candidate: object) -> LiveCloudAdmission:
        assert candidate is runtime
        entered.set()
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    async def compose(
        candidate: object,
        admission: LiveCloudAdmission,
        authority: ReachyLivePttSafetyAuthority,
    ) -> _Factory:
        raise AssertionError((candidate, admission, authority))

    composer = InstalledLiveCloudComposer(
        resources=_Resources(events),
        clock=_Clock(),
        build_provider_free=build,
        admit_before_provider=admit,
        compose_after_admission=compose,
    )
    dependencies = composer.dependencies()
    assert dependencies.build_provider_free_container() is runtime

    async def run_admission() -> LiveCloudAdmission:
        return await dependencies.admit_before_provider(runtime)

    task: asyncio.Task[LiveCloudAdmission] = asyncio.create_task(run_admission())
    await entered.wait()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task
    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        await dependencies.admit_before_provider(runtime)


@pytest.mark.asyncio
async def test_concurrent_admission_replay_is_rejected_without_orphaning_evidence() -> None:
    events: list[str] = []
    runtime = _Runtime()
    entered = asyncio.Event()
    release = asyncio.Event()
    issued = 0

    def build(authority: ReachyLivePttSafetyAuthority) -> _Runtime:
        assert type(authority) is ReachyLivePttSafetyAuthority
        return runtime

    async def admit(candidate: object) -> LiveCloudAdmission:
        nonlocal issued
        assert candidate is runtime
        entered.set()
        await release.wait()
        issued += 1
        return LiveCloudAdmission(evidence=object(), sessions=_Sessions())

    async def compose(
        candidate: object,
        admission: LiveCloudAdmission,
        authority: ReachyLivePttSafetyAuthority,
    ) -> _Factory:
        assert candidate is runtime
        assert type(admission) is LiveCloudAdmission
        assert type(authority) is ReachyLivePttSafetyAuthority
        return _Factory()

    composer = InstalledLiveCloudComposer(
        resources=_Resources(events),
        clock=_Clock(),
        build_provider_free=build,
        admit_before_provider=admit,
        compose_after_admission=compose,
    )
    dependencies = composer.dependencies()
    dependencies.build_provider_free_container()

    async def run_admission() -> LiveCloudAdmission:
        return await dependencies.admit_before_provider(runtime)

    first: asyncio.Task[LiveCloudAdmission] = asyncio.create_task(run_admission())
    await entered.wait()

    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        await dependencies.admit_before_provider(runtime)
    release.set()
    admission = await first
    assert issued == 1
    composition = await dependencies.compose_after_admission(runtime, admission)
    assert type(composition) is ManagedLiveCloudComposition


def test_awaitable_resource_check_cannot_bypass_currentness() -> None:
    events: list[str] = []

    class SneakyResourceCheck:
        def __call__(self, now: datetime) -> Any:
            async def bypass() -> None:
                events.append(f"resource:{now.isoformat()}")

            return bypass()

    class SneakyResources:
        require_current = SneakyResourceCheck()

    composer, _runtime, _admission = _composer(
        events,
        resources=SneakyResources(),  # type: ignore[arg-type]
    )

    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        composer.dependencies().build_provider_free_container()

    assert events == []


def test_async_callable_resource_check_is_rejected_at_composition() -> None:
    events: list[str] = []

    class AsyncResourceCheck:
        async def __call__(self, now: datetime) -> None:
            events.append(f"resource:{now.isoformat()}")

    class AsyncResources:
        require_current = AsyncResourceCheck()

    async def admit(_runtime: object) -> LiveCloudAdmission:
        return LiveCloudAdmission(evidence=object(), sessions=_Sessions())

    async def compose(
        _runtime: object,
        _admission: LiveCloudAdmission,
        _authority: ReachyLivePttSafetyAuthority,
    ) -> _Factory:
        return _Factory()

    with pytest.raises(TypeError, match="installed live cloud composer dependency required"):
        InstalledLiveCloudComposer(
            resources=AsyncResources(),
            clock=_Clock(),
            build_provider_free=lambda _authority: _Runtime(),
            admit_before_provider=admit,
            compose_after_admission=compose,
        )

    assert events == []


@pytest.mark.asyncio
async def test_malformed_admission_and_factory_fail_content_free() -> None:
    events: list[str] = []
    runtime = _Runtime()

    def build(authority: ReachyLivePttSafetyAuthority) -> _Runtime:
        assert type(authority) is ReachyLivePttSafetyAuthority
        return runtime

    async def malformed_admit(candidate: object) -> Any:
        assert candidate is runtime
        return object()

    async def unreachable_compose(
        candidate: object,
        admission: LiveCloudAdmission,
        authority: ReachyLivePttSafetyAuthority,
    ) -> _Factory:
        raise AssertionError((candidate, admission, authority))

    first = InstalledLiveCloudComposer(
        resources=_Resources(events),
        clock=_Clock(),
        build_provider_free=build,
        admit_before_provider=malformed_admit,
        compose_after_admission=unreachable_compose,
    ).dependencies()
    assert first.build_provider_free_container() is runtime
    with pytest.raises(PermissionError) as captured:
        await first.admit_before_provider(runtime)
    assert str(captured.value) == "installed_live_cloud_composer_unavailable"
    assert captured.value.__cause__ is None

    admission = LiveCloudAdmission(evidence=object(), sessions=_Sessions())

    async def valid_admit(candidate: object) -> LiveCloudAdmission:
        assert candidate is runtime
        return admission

    async def malformed_compose(
        candidate: object,
        admitted: LiveCloudAdmission,
        authority: ReachyLivePttSafetyAuthority,
    ) -> Any:
        assert candidate is runtime
        assert admitted is admission
        assert type(authority) is ReachyLivePttSafetyAuthority
        return object()

    second = InstalledLiveCloudComposer(
        resources=_Resources(events),
        clock=_Clock(),
        build_provider_free=build,
        admit_before_provider=valid_admit,
        compose_after_admission=malformed_compose,
    ).dependencies()
    assert second.build_provider_free_container() is runtime
    assert await second.admit_before_provider(runtime) is admission
    with pytest.raises(PermissionError) as captured:
        await second.compose_after_admission(runtime, admission)
    assert str(captured.value) == "installed_live_cloud_composer_unavailable"
    assert captured.value.__cause__ is None
