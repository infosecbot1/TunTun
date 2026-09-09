"""Single-loop lifecycle boundary for the supervised live-cloud POC."""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from typing import Protocol, cast
from uuid import UUID

from tuntun_core.adapters.reachy.production_ptt import (
    ReachyLivePttSafetyBindingFactory,
    ReachyLivePttSafetyBridge,
    ReachyLiveVoiceTurn,
    ReachyLiveVoiceTurnFactory,
)
from tuntun_core.services.poc.ports import MonotonicClock


class _ReadinessDependency(Protocol):
    def require_ready(self) -> None: ...


class _ProductionRuntime(Protocol):
    @property
    def readiness_dependencies(self) -> tuple[_ReadinessDependency, ...]: ...

    async def start(self) -> None: ...

    async def stop(self) -> None: ...


class _LiveContextSessions(Protocol):
    async def close_context(self) -> bool: ...


@dataclass(frozen=True, repr=False, slots=True)
class LiveCloudAdmission:
    """Opaque evidence produced only after every pre-provider gate succeeds."""

    evidence: object
    sessions: _LiveContextSessions

    def __post_init__(self) -> None:
        if self.evidence is None:
            raise ValueError("live cloud admission evidence required")
        _require_context_sessions(self.sessions)

    def __repr__(self) -> str:
        return "LiveCloudAdmission()"


@dataclass(frozen=True, repr=False, slots=True)
class ManagedLiveCloudComposition:
    """Provider-bearing turn factory constructed only from an admission."""

    factory: ReachyLiveVoiceTurnFactory

    def __post_init__(self) -> None:
        if not isinstance(self.factory, ReachyLiveVoiceTurnFactory):
            raise TypeError("live cloud turn factory required")

    def __repr__(self) -> str:
        return "ManagedLiveCloudComposition()"


class _ReadinessCheckedLiveVoiceTurnFactory:
    def __init__(
        self,
        production: _ProductionRuntime,
        delegate: ReachyLiveVoiceTurnFactory,
    ) -> None:
        self._production = production
        self._delegate = delegate
        self._active = True

    def invalidate(self) -> None:
        self._active = False

    def _require_active_ready(self) -> None:
        if not self._active:
            raise RuntimeError("managed live cloud factory closed")
        _require_readiness(self._production)

    async def open(
        self,
        *,
        turn_id: UUID,
        clock: MonotonicClock,
    ) -> ReachyLiveVoiceTurn:
        self._require_active_ready()
        return await self._delegate.open(turn_id=turn_id, clock=clock)

    def bind_live_ptt_bridge(
        self,
        *,
        turn_id: UUID,
        bridge: ReachyLivePttSafetyBridge,
    ) -> AbstractAsyncContextManager[None]:
        self._require_active_ready()
        if not isinstance(self._delegate, ReachyLivePttSafetyBindingFactory):
            raise RuntimeError("managed live cloud ptt safety unavailable")
        return self._bind_live_ptt_bridge(turn_id=turn_id, bridge=bridge)

    @asynccontextmanager
    async def _bind_live_ptt_bridge(
        self,
        *,
        turn_id: UUID,
        bridge: ReachyLivePttSafetyBridge,
    ) -> AsyncIterator[None]:
        self._require_active_ready()
        delegate = self._delegate
        if not isinstance(delegate, ReachyLivePttSafetyBindingFactory):
            raise RuntimeError("managed live cloud ptt safety unavailable")
        async with delegate.bind_live_ptt_bridge(turn_id=turn_id, bridge=bridge):
            self._require_active_ready()
            yield


async def run_managed_live_cloud[ContainerT: _ProductionRuntime, ResultT](
    *,
    build_provider_free_container: Callable[[], ContainerT],
    admit_before_provider: Callable[[ContainerT], Awaitable[LiveCloudAdmission]],
    compose_after_admission: Callable[
        [ContainerT, LiveCloudAdmission],
        Awaitable[ManagedLiveCloudComposition],
    ],
    operation: Callable[[ReachyLiveVoiceTurnFactory], Awaitable[ResultT]],
) -> ResultT:
    """Run one supervised process lifetime without crossing event-loop ownership.

    The container builder must not read provider credentials or construct a provider client.
    Every readiness dependency and the admission ceremony complete before the provider-bearing
    composition callback can run. Context and process cleanup are then observed to completion on
    success, failure, or cancellation.
    """

    for callback in (
        build_provider_free_container,
        admit_before_provider,
        compose_after_admission,
        operation,
    ):
        if not callable(callback):
            raise TypeError("managed live cloud callback required")

    production: ContainerT | None = None
    admission: LiveCloudAdmission | None = None
    composition: ManagedLiveCloudComposition | None = None
    guarded_factory: _ReadinessCheckedLiveVoiceTurnFactory | None = None
    result: ResultT | object = _MISSING
    primary: BaseException | None = None
    try:
        production = build_provider_free_container()
        _require_production_runtime(production)
        await production.start()
        _require_readiness(production)
        candidate_admission = await admit_before_provider(production)
        if type(candidate_admission) is not LiveCloudAdmission:
            raise RuntimeError("live cloud admission unavailable")
        admission = candidate_admission
        _require_readiness(production)
        candidate = await compose_after_admission(production, admission)
        if type(candidate) is not ManagedLiveCloudComposition:
            raise RuntimeError("live cloud composition unavailable")
        composition = candidate
        _require_readiness(production)
        guarded_factory = _ReadinessCheckedLiveVoiceTurnFactory(
            production,
            composition.factory,
        )
        result = await operation(guarded_factory)
    except BaseException as error:
        primary = error

    if guarded_factory is not None:
        guarded_factory.invalidate()

    cleanup_error: BaseException | None = None
    cleanup_cancellation: asyncio.CancelledError | None = None
    if production is not None:
        cleanup_error, cleanup_cancellation = await _cleanup_uninterrupted(
            production,
            admission,
        )

    if primary is not None:
        _attach_cleanup_failure(primary, cleanup_error)
        if cleanup_cancellation is not None:
            primary.add_note("additional managed live cloud cleanup cancellation")
        raise primary
    if cleanup_cancellation is not None:
        _attach_cleanup_failure(cleanup_cancellation, cleanup_error)
        raise cleanup_cancellation
    if cleanup_error is not None:
        raise cleanup_error
    if result is _MISSING:
        raise RuntimeError("managed live cloud result unavailable")
    return cast(ResultT, result)


async def _cleanup_uninterrupted(
    production: _ProductionRuntime,
    admission: LiveCloudAdmission | None,
) -> tuple[BaseException | None, asyncio.CancelledError | None]:
    cleanup = asyncio.create_task(
        _cleanup(production, admission),
        name="managed-live-cloud-cleanup",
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


async def _cleanup(
    production: _ProductionRuntime,
    admission: LiveCloudAdmission | None,
) -> BaseException | None:
    primary: BaseException | None = None
    if admission is not None:
        try:
            closed = await admission.sessions.close_context()
            if closed is not True:
                raise RuntimeError("managed live cloud context cleanup incomplete")
        except BaseException as error:
            primary = error
    try:
        await production.stop()
    except BaseException as error:
        if primary is None:
            primary = error
        else:
            primary.add_note(
                f"additional managed live cloud cleanup failure: {type(error).__name__}"
            )
    return primary


def _require_production_runtime(candidate: object) -> None:
    start = getattr(candidate, "start", None)
    stop = getattr(candidate, "stop", None)
    if (
        not callable(start)
        or not inspect.iscoroutinefunction(start)
        or not callable(stop)
        or not inspect.iscoroutinefunction(stop)
    ):
        raise TypeError("managed live cloud production runtime required")


def _require_context_sessions(candidate: object) -> None:
    close_context = getattr(candidate, "close_context", None)
    if not callable(close_context) or not inspect.iscoroutinefunction(close_context):
        raise TypeError("live cloud context sessions required")


def _require_readiness(production: _ProductionRuntime) -> None:
    dependencies = getattr(production, "readiness_dependencies", None)
    if type(dependencies) is not tuple or not dependencies:
        raise RuntimeError("managed live cloud readiness inventory unavailable")
    for dependency in dependencies:
        require_ready = getattr(dependency, "require_ready", None)
        if not callable(require_ready) or _is_async_callable(require_ready):
            raise RuntimeError("managed live cloud readiness dependency invalid")
        result = require_ready()
        if result is not None:
            if inspect.iscoroutine(result):
                result.close()
            elif isinstance(result, asyncio.Future):
                result.cancel()
            raise RuntimeError("managed live cloud readiness dependency invalid")


def _is_async_callable(candidate: object) -> bool:
    call_method = inspect.getattr_static(type(candidate), "__call__", None)
    return inspect.iscoroutinefunction(candidate) or inspect.iscoroutinefunction(call_method)


def _attach_cleanup_failure(
    primary: BaseException,
    cleanup_error: BaseException | None,
) -> None:
    if cleanup_error is None:
        return
    primary.add_note(f"managed live cloud cleanup failed: {type(cleanup_error).__name__}")
    for note in getattr(cleanup_error, "__notes__", ()):
        primary.add_note(note)


_MISSING = object()

__all__ = [
    "LiveCloudAdmission",
    "ManagedLiveCloudComposition",
    "run_managed_live_cloud",
]
