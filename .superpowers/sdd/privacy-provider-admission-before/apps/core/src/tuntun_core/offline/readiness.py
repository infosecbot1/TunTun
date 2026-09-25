from __future__ import annotations

import asyncio
import math
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

from tuntun_contracts.ports import ClockPort
from tuntun_core.offline.local_asr import LocalAsrRecognizer

_REFRESH_SECONDS = 240.0
_VALIDITY_SECONDS = 300.0

type OfflineAsrInitializationState = Literal[
    "not_configured",
    "unverified",
    "checking",
    "ready",
    "unavailable",
    "stale",
    "stopped",
]

_STATES = frozenset(
    {
        "not_configured",
        "unverified",
        "checking",
        "ready",
        "unavailable",
        "stale",
        "stopped",
    }
)
_EXPIRING_STATES = frozenset({"unverified", "ready", "unavailable"})


@dataclass(frozen=True, slots=True, eq=False)
class OfflineAsrStatusSnapshot:
    state: OfflineAsrInitializationState
    asr_observed_at: datetime
    _source: object = field(default=None, repr=False)
    _generation: int = field(default=-1, repr=False)
    _observation: object = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if type(self.state) is not str or self.state not in _STATES:
            raise ValueError("offline_asr_status_state_invalid")
        _require_utc(self.asr_observed_at)
        if type(self._generation) is not int:
            raise TypeError("offline_asr_status_provenance_invalid")


class OfflineAsrStatusLifecycle:
    def __init__(self, clock: ClockPort) -> None:
        self._clock = clock
        self._lock = threading.RLock()
        self._source_identity = object()
        self._generation = 0
        self._recognizer: object | None = None
        self._stopped = False
        self._loop: asyncio.AbstractEventLoop | None = None
        self._owner_thread_id: int | None = None
        self._signal: asyncio.Event | None = None
        self._task: asyncio.Task[None] | None = None
        self._probe_future: asyncio.Future[bool] | None = None
        self._last_wall: datetime | None = None
        self._last_monotonic: float | None = None
        wall, monotonic = self._read_clock_locked()
        self._state: OfflineAsrInitializationState = "not_configured"
        self._asr_observed_at = wall
        self._observation_monotonic = monotonic
        self._observation_identity = object()
        self._snapshot = self._make_snapshot_locked()

    def bind(self, recognizer: object | None) -> None:
        with self._lock:
            if self._stopped:
                raise RuntimeError("offline_asr_status_stopped")
            self._require_owner_loop_locked()
            wall, monotonic = self._read_clock_locked()
            self._generation += 1
            self._recognizer = recognizer
            state: OfflineAsrInitializationState
            state = "not_configured" if recognizer is None else "unverified"
            self._publish_locked(state, wall=wall, monotonic=monotonic)
            signal = self._signal
            if signal is not None:
                signal.set()

    async def start(self) -> None:
        loop = asyncio.get_running_loop()
        with self._lock:
            if self._stopped:
                raise RuntimeError("offline_asr_status_stopped")
            if self._task is not None:
                raise RuntimeError("offline_asr_status_already_started")
            self._read_clock_locked()
            self._loop = loop
            self._owner_thread_id = threading.get_ident()
            self._signal = asyncio.Event()
            self._task = loop.create_task(self._run(), name="offline-asr-status")

    async def stop(self) -> None:
        with self._lock:
            if not self._stopped:
                self._require_owner_loop_locked()
                self._stopped = True
                self._generation += 1
                self._recognizer = None
                self._publish_locked(
                    "stopped",
                    wall=self._asr_observed_at,
                    monotonic=self._observation_monotonic,
                )
                if self._signal is not None:
                    self._signal.set()
            task = self._task

        if task is None:
            return
        try:
            await _drain_owned_task(task)
        finally:
            with self._lock:
                if task.done() and self._task is task:
                    self._task = None
                    self._signal = None
                    self._probe_future = None

    def snapshot(self) -> OfflineAsrStatusSnapshot:
        with self._lock:
            return self._current_snapshot_locked()

    def revalidate(self, snapshot: OfflineAsrStatusSnapshot) -> None:
        if type(snapshot) is not OfflineAsrStatusSnapshot:
            raise PermissionError("offline_asr_status_observation_invalid")
        with self._lock:
            current = self._current_snapshot_locked()
            if (
                snapshot is not current
                or snapshot.state != self._state
                or snapshot.asr_observed_at != self._asr_observed_at
                or snapshot._source is not self._source_identity
                or snapshot._generation != self._generation
                or snapshot._observation is not self._observation_identity
            ):
                raise PermissionError("offline_asr_status_observation_invalid")

    async def _run(self) -> None:
        signal = self._signal
        if signal is None:
            raise RuntimeError("offline_asr_status_not_started")
        while True:
            with self._lock:
                if self._stopped:
                    return
                signal.clear()
                generation = self._generation
                recognizer = self._recognizer

            if recognizer is None:
                await signal.wait()
                continue

            if type(recognizer) is not LocalAsrRecognizer:
                self._publish_worker_state(generation, "unverified")
                await _wait_for_signal_or_refresh(signal)
                continue

            if not self._publish_worker_state(generation, "checking"):
                await _wait_for_signal_or_refresh(signal)
                continue

            loop = asyncio.get_running_loop()
            try:
                future = loop.run_in_executor(None, recognizer.inspect_readiness)
            except BaseException:
                self._publish_worker_state(generation, "unavailable")
                await _wait_for_signal_or_refresh(signal)
                continue

            with self._lock:
                self._probe_future = future
            result: bool | None = None
            failure = False
            cancellation: asyncio.CancelledError | None = None
            while not future.done():
                try:
                    result = await asyncio.shield(future)
                except asyncio.CancelledError as error:
                    if cancellation is None:
                        cancellation = error
                except BaseException:
                    failure = True
            if future.done():
                try:
                    result = future.result()
                except BaseException:
                    failure = True
            with self._lock:
                if self._probe_future is future:
                    self._probe_future = None

            if cancellation is not None:
                failure = True
            if failure or type(result) is not bool:
                self._publish_worker_state(generation, "unavailable")
            elif result:
                self._publish_worker_state(generation, "ready")
            else:
                self._publish_worker_state(generation, "unverified")

            if cancellation is not None:
                raise cancellation
            with self._lock:
                if self._stopped:
                    return
                if generation != self._generation:
                    continue
            await _wait_for_signal_or_refresh(signal)

    def _publish_worker_state(
        self,
        generation: int,
        state: OfflineAsrInitializationState,
    ) -> bool:
        with self._lock:
            if self._stopped or generation != self._generation:
                return False
            try:
                wall, monotonic = self._read_clock_locked()
            except RuntimeError:
                return False
            self._publish_locked(state, wall=wall, monotonic=monotonic)
            return True

    def _require_owner_loop_locked(self) -> None:
        if self._loop is None:
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError as error:
            raise RuntimeError("offline_asr_status_loop_mismatch") from error
        if loop is not self._loop or threading.get_ident() != self._owner_thread_id:
            raise RuntimeError("offline_asr_status_loop_mismatch")

    def _read_clock_locked(self) -> tuple[datetime, float]:
        wall = self._clock.now()
        monotonic = self._clock.monotonic()
        _require_utc(wall)
        if type(monotonic) is not float or not math.isfinite(monotonic) or monotonic < 0:
            raise RuntimeError("offline_asr_status_clock_invalid")
        if self._last_wall is not None and wall < self._last_wall:
            raise RuntimeError("offline_asr_status_clock_invalid")
        if self._last_monotonic is not None and monotonic < self._last_monotonic:
            raise RuntimeError("offline_asr_status_clock_invalid")
        self._last_wall = wall
        self._last_monotonic = monotonic
        return wall, monotonic

    def _publish_locked(
        self,
        state: OfflineAsrInitializationState,
        *,
        wall: datetime,
        monotonic: float,
        preserve_observation: bool = False,
    ) -> None:
        self._state = state
        if not preserve_observation:
            self._asr_observed_at = wall
            self._observation_monotonic = monotonic
        self._observation_identity = object()
        self._snapshot = self._make_snapshot_locked()

    def _make_snapshot_locked(self) -> OfflineAsrStatusSnapshot:
        return OfflineAsrStatusSnapshot(
            state=self._state,
            asr_observed_at=self._asr_observed_at,
            _source=self._source_identity,
            _generation=self._generation,
            _observation=self._observation_identity,
        )

    def _current_snapshot_locked(self) -> OfflineAsrStatusSnapshot:
        if self._state == "stopped":
            return self._snapshot
        _wall, monotonic = self._read_clock_locked()
        if (
            self._state in _EXPIRING_STATES
            and monotonic - self._observation_monotonic >= _VALIDITY_SECONDS
        ):
            self._publish_locked(
                "stale",
                wall=self._asr_observed_at,
                monotonic=self._observation_monotonic,
                preserve_observation=True,
            )
        return self._snapshot


def _require_utc(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is not UTC:
        raise RuntimeError("offline_asr_status_clock_invalid")
    return value


async def _wait_for_signal_or_refresh(signal: asyncio.Event) -> None:
    try:
        async with asyncio.timeout(_REFRESH_SECONDS):
            await signal.wait()
    except TimeoutError:
        return


async def _drain_owned_task(task: asyncio.Task[None]) -> None:
    cancellation: asyncio.CancelledError | None = None
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError as error:
            if cancellation is None:
                cancellation = error
            if task.done():
                break
        except BaseException:
            break
    try:
        task.result()
    except asyncio.CancelledError:
        if cancellation is None:
            raise
    if cancellation is not None:
        raise cancellation
