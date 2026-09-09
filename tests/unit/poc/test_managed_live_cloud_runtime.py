from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.poc.framing import (
    PttErrorReason,
    PttSafetyReceipt,
    PttSessionOutcome,
)
from tuntun_core.adapters.reachy.production_ptt import (
    ReachyLivePttSafetyAuthority,
    ReachyLivePttSafetyBindingFactory,
)
from tuntun_core.bootstrap.installed_live_cloud_composer import (
    InstalledLiveCloudComposer,
)
from tuntun_core.bootstrap.managed_live_cloud import (
    LiveCloudAdmission,
    ManagedLiveCloudComposition,
    run_managed_live_cloud,
)


class _Ready:
    def __init__(self, events: list[str], *, failure: BaseException | None = None) -> None:
        self._events = events
        self._failure = failure

    def require_ready(self) -> None:
        self._events.append("ready")
        if self._failure is not None:
            raise self._failure


class _FailOnSecondReady(_Ready):
    def __init__(self, events: list[str]) -> None:
        super().__init__(events)
        self._calls = 0

    def require_ready(self) -> None:
        self._calls += 1
        self._events.append("ready")
        if self._calls == 2:
            raise RuntimeError("readiness withdrawn")


class _FailOnReadyCall(_Ready):
    def __init__(self, events: list[str], fail_on: int) -> None:
        super().__init__(events)
        self._calls = 0
        self._fail_on = fail_on

    def require_ready(self) -> None:
        self._calls += 1
        self._events.append("ready")
        if self._calls == self._fail_on:
            raise RuntimeError("readiness withdrawn")


class _Production:
    def __init__(
        self,
        events: list[str],
        *,
        ready_failure: BaseException | None = None,
        start_failure: BaseException | None = None,
        stop_failure: BaseException | None = None,
    ) -> None:
        self._events = events
        self._start_failure = start_failure
        self._stop_failure = stop_failure
        self.readiness_dependencies: tuple[_Ready, ...] = (_Ready(events, failure=ready_failure),)

    async def start(self) -> None:
        self._events.append("start")
        if self._start_failure is not None:
            raise self._start_failure

    async def stop(self) -> None:
        self._events.append("stop")
        if self._stop_failure is not None:
            raise self._stop_failure


class _Sessions:
    def __init__(
        self,
        events: list[str],
        *,
        close_failure: BaseException | None = None,
        close_release: asyncio.Event | None = None,
        close_result: bool = True,
    ) -> None:
        self._events = events
        self._close_failure = close_failure
        self._close_release = close_release
        self._close_result = close_result
        self.close_entered = asyncio.Event()

    async def close_context(self) -> bool:
        self._events.append("close_context")
        self.close_entered.set()
        if self._close_release is not None:
            await self._close_release.wait()
        if self._close_failure is not None:
            raise self._close_failure
        return self._close_result


class _Factory:
    def __init__(self, events: list[str] | None = None) -> None:
        self._events = events

    async def open(self, *, turn_id: Any, clock: Any) -> Any:
        if self._events is not None:
            self._events.append("delegate_open")
        raise AssertionError((turn_id, clock))


class _SafetyFactory(_Factory):
    @asynccontextmanager
    async def bind_live_ptt_bridge(
        self,
        *,
        turn_id: UUID,
        bridge: Any,
    ) -> Any:
        if self._events is not None:
            self._events.append("delegate_bind_enter")
        try:
            yield
        finally:
            if self._events is not None:
                self._events.append("delegate_bind_exit")


class _SafetyBridge:
    @property
    def final_outcome(self) -> PttSessionOutcome | None:
        return None

    @property
    def final_safety_receipt(self) -> PttSafetyReceipt | None:
        return None

    async def close(
        self,
        *,
        reason: PttErrorReason = PttErrorReason.TURN_CANCELLED,
    ) -> None:
        del reason


def _callbacks(
    events: list[str],
    production: _Production,
    sessions: _Sessions,
) -> tuple[
    Callable[[], _Production],
    Callable[[_Production], Awaitable[LiveCloudAdmission]],
    Callable[[_Production, LiveCloudAdmission], Awaitable[ManagedLiveCloudComposition]],
]:
    def build() -> _Production:
        events.append("build_provider_free")
        return production

    async def admit(candidate: _Production) -> LiveCloudAdmission:
        assert candidate is production
        events.append("admit")
        return LiveCloudAdmission(evidence=object(), sessions=sessions)

    async def compose(
        candidate: _Production,
        admission: LiveCloudAdmission,
    ) -> ManagedLiveCloudComposition:
        assert candidate is production
        assert type(admission) is LiveCloudAdmission
        events.append("compose_provider")
        return ManagedLiveCloudComposition(factory=_Factory(events))

    return build, admit, compose


@pytest.mark.asyncio
async def test_managed_runtime_orders_readiness_and_admission_before_provider_composition() -> None:
    events: list[str] = []
    production = _Production(events)
    sessions = _Sessions(events)
    build, admit, compose = _callbacks(events, production, sessions)

    async def operation(factory: Any) -> str:
        assert callable(getattr(factory, "open", None))
        events.append("turns")
        return "complete"

    assert (
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=operation,
        )
        == "complete"
    )
    assert events == [
        "build_provider_free",
        "start",
        "ready",
        "admit",
        "ready",
        "compose_provider",
        "ready",
        "turns",
        "close_context",
        "stop",
    ]


@pytest.mark.asyncio
async def test_managed_runtime_stops_provider_free_container_when_start_fails() -> None:
    events: list[str] = []
    production = _Production(events, start_failure=RuntimeError("start failed"))
    sessions = _Sessions(events)
    build, admit, compose = _callbacks(events, production, sessions)

    with pytest.raises(RuntimeError, match="start failed"):
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=lambda _factory: _value("unused"),
        )

    assert events == ["build_provider_free", "start", "stop"]


@pytest.mark.asyncio
async def test_managed_runtime_blocks_provider_composition_when_readiness_fails() -> None:
    events: list[str] = []
    production = _Production(events, ready_failure=RuntimeError("not ready"))
    sessions = _Sessions(events)
    build, admit, compose = _callbacks(events, production, sessions)

    with pytest.raises(RuntimeError, match="not ready"):
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=lambda _factory: _value("unused"),
        )

    assert events == ["build_provider_free", "start", "ready", "stop"]


@pytest.mark.asyncio
async def test_managed_runtime_closes_context_then_container_and_preserves_primary() -> None:
    events: list[str] = []
    production = _Production(events, stop_failure=RuntimeError("stop failed"))
    sessions = _Sessions(events, close_failure=RuntimeError("context failed"))
    build, admit, compose = _callbacks(events, production, sessions)
    primary = ValueError("turn failed")

    async def operation(_factory: Any) -> None:
        events.append("turns")
        raise primary

    with pytest.raises(ValueError, match="turn failed") as captured:
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=operation,
        )

    assert captured.value is primary
    assert events[-2:] == ["close_context", "stop"]
    notes = getattr(captured.value, "__notes__", ())
    assert "managed live cloud cleanup failed: RuntimeError" in notes
    assert "additional managed live cloud cleanup failure: RuntimeError" in notes


@pytest.mark.asyncio
async def test_managed_runtime_closes_admitted_context_when_provider_composition_fails() -> None:
    events: list[str] = []
    production = _Production(events)
    sessions = _Sessions(events)
    build, admit, _compose = _callbacks(events, production, sessions)

    async def reject_composition(
        candidate: _Production,
        admission: LiveCloudAdmission,
    ) -> ManagedLiveCloudComposition:
        assert candidate is production
        assert admission.sessions is sessions
        events.append("compose_provider")
        raise RuntimeError("provider construction failed")

    with pytest.raises(RuntimeError, match="provider construction failed"):
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=reject_composition,
            operation=lambda _factory: _value("unused"),
        )

    assert events == [
        "build_provider_free",
        "start",
        "ready",
        "admit",
        "ready",
        "compose_provider",
        "close_context",
        "stop",
    ]


@pytest.mark.asyncio
async def test_managed_runtime_closes_context_if_readiness_withdraws_after_admission() -> None:
    events: list[str] = []
    production = _Production(events)
    production.readiness_dependencies = (_FailOnSecondReady(events),)
    sessions = _Sessions(events)
    build, admit, compose = _callbacks(events, production, sessions)

    with pytest.raises(RuntimeError, match="readiness withdrawn"):
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=lambda _factory: _value("unused"),
        )

    assert events == [
        "build_provider_free",
        "start",
        "ready",
        "admit",
        "ready",
        "close_context",
        "stop",
    ]


@pytest.mark.asyncio
async def test_managed_runtime_rechecks_readiness_before_every_turn_open() -> None:
    events: list[str] = []
    production = _Production(events)
    production.readiness_dependencies = (_FailOnReadyCall(events, fail_on=4),)
    sessions = _Sessions(events)
    build, admit, compose = _callbacks(events, production, sessions)

    async def operation(factory: Any) -> None:
        events.append("turns")
        await factory.open(turn_id=object(), clock=object())

    with pytest.raises(RuntimeError, match="readiness withdrawn"):
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=operation,
        )

    assert "delegate_open" not in events
    assert events == [
        "build_provider_free",
        "start",
        "ready",
        "admit",
        "ready",
        "compose_provider",
        "ready",
        "turns",
        "ready",
        "close_context",
        "stop",
    ]


@pytest.mark.asyncio
async def test_managed_runtime_preserves_reachy_ptt_safety_binding_interface() -> None:
    events: list[str] = []
    production = _Production(events)
    sessions = _Sessions(events)
    build, admit, _compose = _callbacks(events, production, sessions)

    async def compose(
        candidate: _Production,
        admission: LiveCloudAdmission,
    ) -> ManagedLiveCloudComposition:
        assert candidate is production
        assert admission.sessions is sessions
        events.append("compose_provider")
        return ManagedLiveCloudComposition(factory=_SafetyFactory(events))

    async def operation(factory: Any) -> str:
        assert isinstance(factory, ReachyLivePttSafetyBindingFactory)
        events.append("turns")
        async with factory.bind_live_ptt_bridge(
            turn_id=UUID(int=1),
            bridge=_SafetyBridge(),
        ):
            events.append("bound")
        return "complete"

    assert (
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=operation,
        )
        == "complete"
    )
    assert events == [
        "build_provider_free",
        "start",
        "ready",
        "admit",
        "ready",
        "compose_provider",
        "ready",
        "turns",
        "ready",
        "ready",
        "delegate_bind_enter",
        "ready",
        "bound",
        "delegate_bind_exit",
        "close_context",
        "stop",
    ]


@pytest.mark.asyncio
async def test_managed_runtime_rejects_missing_delegate_ptt_safety_interface() -> None:
    events: list[str] = []
    production = _Production(events)
    sessions = _Sessions(events)
    build, admit, compose = _callbacks(events, production, sessions)

    async def operation(factory: Any) -> None:
        assert isinstance(factory, ReachyLivePttSafetyBindingFactory)
        with pytest.raises(RuntimeError, match="ptt safety unavailable"):
            factory.bind_live_ptt_bridge(
                turn_id=UUID(int=1),
                bridge=_SafetyBridge(),
            )

    await run_managed_live_cloud(
        build_provider_free_container=build,
        admit_before_provider=admit,
        compose_after_admission=compose,
        operation=operation,
    )
    assert "delegate_bind_enter" not in events


@pytest.mark.asyncio
async def test_managed_runtime_invalidates_unentered_ptt_binding_before_cleanup() -> None:
    events: list[str] = []
    release_cleanup = asyncio.Event()
    production = _Production(events)
    sessions = _Sessions(events, close_release=release_cleanup)
    build, admit, _compose = _callbacks(events, production, sessions)
    escaped: list[Any] = []

    async def compose(
        candidate: _Production,
        admission: LiveCloudAdmission,
    ) -> ManagedLiveCloudComposition:
        assert candidate is production
        assert admission.sessions is sessions
        events.append("compose_provider")
        return ManagedLiveCloudComposition(factory=_SafetyFactory(events))

    async def operation(factory: Any) -> str:
        escaped.append(
            factory.bind_live_ptt_bridge(
                turn_id=UUID(int=1),
                bridge=_SafetyBridge(),
            )
        )
        return "complete"

    task = asyncio.create_task(
        run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=operation,
        )
    )
    await sessions.close_entered.wait()
    try:
        with pytest.raises(RuntimeError, match="factory closed"):
            await escaped[0].__aenter__()
    finally:
        release_cleanup.set()
    assert await task == "complete"
    assert "delegate_bind_enter" not in events


@pytest.mark.asyncio
async def test_managed_runtime_exits_ptt_binding_if_readiness_withdraws_after_enter() -> None:
    events: list[str] = []
    production = _Production(events)
    production.readiness_dependencies = (_FailOnReadyCall(events, fail_on=6),)
    sessions = _Sessions(events)
    build, admit, _compose = _callbacks(events, production, sessions)

    async def compose(
        candidate: _Production,
        admission: LiveCloudAdmission,
    ) -> ManagedLiveCloudComposition:
        assert candidate is production
        assert admission.sessions is sessions
        events.append("compose_provider")
        return ManagedLiveCloudComposition(factory=_SafetyFactory(events))

    async def operation(factory: Any) -> None:
        async with factory.bind_live_ptt_bridge(
            turn_id=UUID(int=1),
            bridge=_SafetyBridge(),
        ):
            raise AssertionError("withdrawn readiness must prevent bound operation")

    with pytest.raises(RuntimeError, match="readiness withdrawn"):
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=operation,
        )
    assert "delegate_bind_enter" in events
    assert "delegate_bind_exit" in events
    assert "bound" not in events


@pytest.mark.asyncio
async def test_managed_runtime_surfaces_cleanup_failure_after_success() -> None:
    events: list[str] = []
    cleanup = RuntimeError("context failed")
    production = _Production(events)
    sessions = _Sessions(events, close_failure=cleanup)
    build, admit, compose = _callbacks(events, production, sessions)

    with pytest.raises(RuntimeError, match="context failed") as captured:
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=lambda _factory: _value("complete"),
        )

    assert captured.value is cleanup
    assert events[-2:] == ["close_context", "stop"]


@pytest.mark.asyncio
async def test_managed_runtime_rejects_incomplete_context_cleanup() -> None:
    events: list[str] = []
    production = _Production(events)
    sessions = _Sessions(events, close_result=False)
    build, admit, compose = _callbacks(events, production, sessions)

    with pytest.raises(RuntimeError, match="context cleanup incomplete"):
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=lambda _factory: _value("complete"),
        )

    assert events[-2:] == ["close_context", "stop"]


@pytest.mark.asyncio
async def test_managed_runtime_invalidates_factory_before_cleanup() -> None:
    events: list[str] = []
    release_cleanup = asyncio.Event()
    production = _Production(events)
    sessions = _Sessions(events, close_release=release_cleanup)
    build, admit, compose = _callbacks(events, production, sessions)
    escaped: list[Any] = []

    async def operation(factory: Any) -> str:
        escaped.append(factory)
        return "complete"

    task = asyncio.create_task(
        run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=operation,
        )
    )
    await sessions.close_entered.wait()
    try:
        with pytest.raises(RuntimeError, match="factory closed"):
            await escaped[0].open(turn_id=object(), clock=object())
    finally:
        release_cleanup.set()
    assert await task == "complete"
    assert "delegate_open" not in events


@pytest.mark.asyncio
async def test_managed_runtime_finishes_cleanup_before_propagating_cancellation() -> None:
    events: list[str] = []
    release_operation = asyncio.Event()
    release_cleanup = asyncio.Event()
    production = _Production(events)
    sessions = _Sessions(events, close_release=release_cleanup)
    build, admit, compose = _callbacks(events, production, sessions)

    async def operation(_factory: Any) -> None:
        events.append("turns")
        await release_operation.wait()

    task = asyncio.create_task(
        run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=operation,
        )
    )
    while "turns" not in events:
        await asyncio.sleep(0)
    task.cancel()
    await sessions.close_entered.wait()
    assert not task.done()
    release_cleanup.set()

    with pytest.raises(asyncio.CancelledError):
        await task
    assert events[-2:] == ["close_context", "stop"]


@pytest.mark.asyncio
async def test_managed_runtime_observes_cleanup_when_cancelled_after_operation() -> None:
    events: list[str] = []
    release_cleanup = asyncio.Event()
    production = _Production(events)
    sessions = _Sessions(events, close_release=release_cleanup)
    build, admit, compose = _callbacks(events, production, sessions)

    task = asyncio.create_task(
        run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=lambda _factory: _value("complete"),
        )
    )
    await sessions.close_entered.wait()
    task.cancel()
    await asyncio.sleep(0)
    assert not task.done()
    release_cleanup.set()

    with pytest.raises(asyncio.CancelledError):
        await task
    assert events[-2:] == ["close_context", "stop"]


@pytest.mark.asyncio
async def test_managed_runtime_rejects_missing_readiness_inventory_before_admission() -> None:
    events: list[str] = []
    production = _Production(events)
    production.readiness_dependencies = ()
    sessions = _Sessions(events)
    build, admit, compose = _callbacks(events, production, sessions)

    with pytest.raises(RuntimeError, match="readiness inventory unavailable"):
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=lambda _factory: _value("unused"),
        )

    assert events == ["build_provider_free", "start", "stop"]


@pytest.mark.asyncio
async def test_managed_runtime_rejects_awaitable_readiness_without_bypassing_gate() -> None:
    events: list[str] = []

    class SneakyReadiness:
        def require_ready(self) -> Any:
            async def bypass() -> None:
                events.append("ready_bypass")

            return bypass()

    production = _Production(events)
    production.readiness_dependencies = (SneakyReadiness(),)  # type: ignore[assignment]
    sessions = _Sessions(events)
    build, admit, compose = _callbacks(events, production, sessions)

    with pytest.raises(RuntimeError, match="readiness dependency invalid"):
        await run_managed_live_cloud(
            build_provider_free_container=build,
            admit_before_provider=admit,
            compose_after_admission=compose,
            operation=lambda _factory: _value("unused"),
        )

    assert events == ["build_provider_free", "start", "stop"]


@pytest.mark.asyncio
async def test_concurrent_admission_replay_does_not_orphan_managed_context() -> None:
    events: list[str] = []
    production = _Production(events)
    sessions = _Sessions(events)
    entered = asyncio.Event()
    release = asyncio.Event()

    class Resources:
        def require_current(self, now: datetime) -> None:
            assert now == datetime(2026, 9, 9, 12, tzinfo=UTC)

    class Clock:
        def now(self) -> datetime:
            return datetime(2026, 9, 9, 12, tzinfo=UTC)

    def build(authority: ReachyLivePttSafetyAuthority) -> _Production:
        assert type(authority) is ReachyLivePttSafetyAuthority
        events.append("build_provider_free")
        return production

    async def admit(candidate: object) -> LiveCloudAdmission:
        assert candidate is production
        events.append("admit_enter")
        entered.set()
        await release.wait()
        events.append("admit_return")
        return LiveCloudAdmission(evidence=object(), sessions=sessions)

    async def compose(
        candidate: object,
        admission: LiveCloudAdmission,
        authority: ReachyLivePttSafetyAuthority,
    ) -> _Factory:
        assert candidate is production
        assert admission.sessions is sessions
        assert type(authority) is ReachyLivePttSafetyAuthority
        events.append("compose_provider")
        return _Factory(events)

    composer = InstalledLiveCloudComposer(
        resources=Resources(),
        clock=Clock(),
        build_provider_free=build,
        admit_before_provider=admit,
        compose_after_admission=compose,
    )
    dependencies = composer.dependencies()

    async def operation(_factory: Any) -> str:
        events.append("operation")
        return "complete"

    managed = asyncio.create_task(
        run_managed_live_cloud(
            build_provider_free_container=dependencies.build_provider_free_container,
            admit_before_provider=dependencies.admit_before_provider,
            compose_after_admission=dependencies.compose_after_admission,
            operation=operation,
        )
    )
    await entered.wait()

    with pytest.raises(PermissionError, match="installed_live_cloud_composer_unavailable"):
        await dependencies.admit_before_provider(production)

    release.set()
    assert await managed == "complete"
    assert events == [
        "build_provider_free",
        "start",
        "ready",
        "admit_enter",
        "admit_return",
        "ready",
        "compose_provider",
        "ready",
        "operation",
        "close_context",
        "stop",
    ]


async def _value(value: str) -> str:
    return value
