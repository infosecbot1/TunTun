"""One-shot authority boundary for the installed supervised live-cloud POC."""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import Awaitable, Callable
from datetime import datetime
from threading import Lock
from typing import Protocol, cast

from tuntun_core.adapters.reachy.production_ptt import (
    ReachyLivePttSafetyAuthority,
    ReachyLiveVoiceTurnFactory,
)
from tuntun_core.bootstrap.live_cloud_poc import (
    LiveCloudPocDependencies,
    ProviderFreeLiveCloudRuntime,
)
from tuntun_core.bootstrap.managed_live_cloud import (
    LiveCloudAdmission,
    ManagedLiveCloudComposition,
)

_UNAVAILABLE = "installed_live_cloud_composer_unavailable"
_ACTIVE_PHASES = frozenset(("building", "admitting", "composing"))


class _CurrentResources(Protocol):
    def require_current(self, now: datetime) -> object: ...


class _Clock(Protocol):
    def now(self) -> datetime: ...


BuildProviderFree = Callable[
    [ReachyLivePttSafetyAuthority],
    ProviderFreeLiveCloudRuntime,
]
AdmitBeforeProvider = Callable[
    [ProviderFreeLiveCloudRuntime],
    Awaitable[LiveCloudAdmission],
]
ComposeAfterAdmission = Callable[
    [
        ProviderFreeLiveCloudRuntime,
        LiveCloudAdmission,
        ReachyLivePttSafetyAuthority,
    ],
    Awaitable[ReachyLiveVoiceTurnFactory],
]


class InstalledLiveCloudComposer:
    """Issue exactly one resource-current, admission-bound dependency set.

    This class deliberately owns the sole PTT safety authority for the run.  A
    failed or mismatched transition terminalizes the instance so a stale
    runtime, admission, or resource snapshot cannot be replayed.
    """

    __slots__ = (
        "_admission",
        "_admit_before_provider",
        "_build_provider_free",
        "_clock",
        "_compose_after_admission",
        "_lock",
        "_phase",
        "_ptt_safety_authority",
        "_resources",
        "_runtime",
    )

    def __init__(
        self,
        *,
        resources: object,
        clock: object,
        build_provider_free: object,
        admit_before_provider: object,
        compose_after_admission: object,
    ) -> None:
        if (
            not _has_sync_method(resources, "require_current")
            or not _has_sync_method(clock, "now")
            or not callable(build_provider_free)
            or _is_async_callable(build_provider_free)
            or not _is_async_callable(admit_before_provider)
            or not _is_async_callable(compose_after_admission)
        ):
            raise TypeError("installed live cloud composer dependency required")
        self._resources = cast(_CurrentResources, resources)
        self._clock = cast(_Clock, clock)
        self._build_provider_free = cast(BuildProviderFree, build_provider_free)
        self._admit_before_provider = cast(AdmitBeforeProvider, admit_before_provider)
        self._compose_after_admission = cast(
            ComposeAfterAdmission,
            compose_after_admission,
        )
        self._ptt_safety_authority = ReachyLivePttSafetyAuthority()
        self._lock = Lock()
        self._phase = "fresh"
        self._runtime: ProviderFreeLiveCloudRuntime | None = None
        self._admission: LiveCloudAdmission | None = None

    @property
    def ptt_safety_authority(self) -> ReachyLivePttSafetyAuthority:
        return self._ptt_safety_authority

    def dependencies(self) -> LiveCloudPocDependencies:
        return LiveCloudPocDependencies(
            build_provider_free_container=self._build,
            admit_before_provider=self._admit,
            compose_after_admission=self._compose,
        )

    def _build(self) -> ProviderFreeLiveCloudRuntime:
        self._begin("fresh", "building")
        try:
            self._require_current_resources()
            runtime = self._build_provider_free(self._ptt_safety_authority)
            _require_runtime(runtime)
        except BaseException as error:
            self._terminalize()
            _raise_transition_failure(error)
        with self._lock:
            if self._phase != "building" or self._runtime is not None:
                self._phase = "terminal"
                raise PermissionError(_UNAVAILABLE)
            self._runtime = runtime
            self._phase = "built"
        return runtime

    async def _admit(
        self,
        runtime: ProviderFreeLiveCloudRuntime,
    ) -> LiveCloudAdmission:
        self._begin_bound_runtime(runtime, expected="built", active="admitting")
        try:
            self._require_current_resources()
            admission = await self._admit_before_provider(runtime)
            if type(admission) is not LiveCloudAdmission:
                raise TypeError(_UNAVAILABLE)
        except BaseException as error:
            self._terminalize()
            _raise_transition_failure(error)
        with self._lock:
            if self._phase != "admitting" or self._admission is not None:
                self._phase = "terminal"
                raise PermissionError(_UNAVAILABLE)
            self._admission = admission
            self._phase = "admitted"
        return admission

    async def _compose(
        self,
        runtime: ProviderFreeLiveCloudRuntime,
        admission: LiveCloudAdmission,
    ) -> ManagedLiveCloudComposition:
        self._begin_bound_admission(
            runtime,
            admission,
            expected="admitted",
            active="composing",
        )
        try:
            self._require_current_resources()
            factory = await self._compose_after_admission(
                runtime,
                admission,
                self._ptt_safety_authority,
            )
            if not isinstance(factory, ReachyLiveVoiceTurnFactory):
                raise TypeError(_UNAVAILABLE)
            composition = ManagedLiveCloudComposition(factory=factory)
        except BaseException as error:
            self._terminalize()
            _raise_transition_failure(error)
        with self._lock:
            if self._phase != "composing":
                self._phase = "terminal"
                raise PermissionError(_UNAVAILABLE)
            self._phase = "composed"
        return composition

    def _require_current_resources(self) -> None:
        now = self._clock.now()
        if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
            raise PermissionError(_UNAVAILABLE)
        result = self._resources.require_current(now)
        _require_sync_none(result)

    def _begin(self, expected: str, active: str) -> None:
        with self._lock:
            if self._phase != expected:
                self._terminalize_mismatch_unless_in_flight()
                raise PermissionError(_UNAVAILABLE)
            self._phase = active

    def _begin_bound_runtime(
        self,
        runtime: object,
        *,
        expected: str,
        active: str,
    ) -> None:
        with self._lock:
            if self._phase != expected or runtime is not self._runtime:
                self._terminalize_mismatch_unless_in_flight()
                raise PermissionError(_UNAVAILABLE)
            self._phase = active

    def _begin_bound_admission(
        self,
        runtime: object,
        admission: object,
        *,
        expected: str,
        active: str,
    ) -> None:
        with self._lock:
            if (
                self._phase != expected
                or runtime is not self._runtime
                or admission is not self._admission
            ):
                self._terminalize_mismatch_unless_in_flight()
                raise PermissionError(_UNAVAILABLE)
            self._phase = active

    def _terminalize_mismatch_unless_in_flight(self) -> None:
        # An overlapping caller has not acquired transition authority.  Reject it
        # without invalidating the legitimate in-flight delegate, which may already
        # own a runtime or durable admission that only its managed caller can clean.
        if self._phase not in _ACTIVE_PHASES:
            self._phase = "terminal"

    def _terminalize(self) -> None:
        with self._lock:
            self._phase = "terminal"

    def __repr__(self) -> str:
        return "InstalledLiveCloudComposer()"


def _require_runtime(candidate: object) -> None:
    start = getattr(candidate, "start", None)
    stop = getattr(candidate, "stop", None)
    readiness = getattr(candidate, "readiness_dependencies", None)
    if (
        not callable(start)
        or not inspect.iscoroutinefunction(start)
        or not callable(stop)
        or not inspect.iscoroutinefunction(stop)
        or type(readiness) is not tuple
        or not readiness
    ):
        raise TypeError(_UNAVAILABLE)
    for dependency in readiness:
        if not _has_sync_method(dependency, "require_ready"):
            raise TypeError(_UNAVAILABLE)


def _has_sync_method(candidate: object, name: str) -> bool:
    method = getattr(candidate, name, None)
    return callable(method) and not _is_async_callable(method)


def _is_async_callable(candidate: object) -> bool:
    if not callable(candidate):
        return False
    call_method = inspect.getattr_static(type(candidate), "__call__", None)
    return inspect.iscoroutinefunction(candidate) or inspect.iscoroutinefunction(call_method)


def _raise_transition_failure(error: BaseException) -> None:
    if isinstance(error, asyncio.CancelledError):
        raise error
    if not isinstance(error, Exception):
        raise error
    raise PermissionError(_UNAVAILABLE) from None


def _require_sync_none(candidate: object) -> None:
    if candidate is None:
        return
    if inspect.iscoroutine(candidate):
        candidate.close()
    elif isinstance(candidate, asyncio.Future):
        candidate.cancel()
    raise PermissionError(_UNAVAILABLE)


__all__ = ["InstalledLiveCloudComposer"]
