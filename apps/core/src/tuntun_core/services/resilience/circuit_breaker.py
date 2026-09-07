from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, TypeVar

_Result = TypeVar("_Result")


class MonotonicClock(Protocol):
    def monotonic(self) -> float: ...


class CircuitState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitOpenError(RuntimeError):
    """The operation was rejected before transport admission."""


class CircuitClockError(RuntimeError):
    """The trusted monotonic clock regressed or returned an invalid value."""


@dataclass(frozen=True, slots=True)
class CircuitBreakerSnapshot:
    state: CircuitState
    consecutive_failures: int
    half_open_probe_in_flight: bool


class CircuitBreaker:
    """A monotonic, single-probe circuit breaker for one provider boundary."""

    def __init__(
        self,
        *,
        clock: MonotonicClock,
        transient_errors: tuple[type[Exception], ...],
        failure_threshold: int,
        recovery_timeout_seconds: float,
    ) -> None:
        if not callable(getattr(clock, "monotonic", None)):
            raise TypeError("circuit breaker requires a monotonic clock")
        if type(transient_errors) is not tuple or not transient_errors:
            raise TypeError("transient error classes must be a non-empty exact tuple")
        if any(
            type(error_type) is not type or not issubclass(error_type, Exception)
            for error_type in transient_errors
        ):
            raise TypeError("transient error classes must derive from Exception")
        if type(failure_threshold) is not int:
            raise TypeError("failure threshold must be an exact integer")
        if failure_threshold < 1:
            raise ValueError("failure threshold must be positive")
        if type(recovery_timeout_seconds) not in {int, float}:
            raise TypeError("recovery timeout must be a number")
        timeout = float(recovery_timeout_seconds)
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("recovery timeout must be finite and positive")

        self._clock = clock
        self._transient_errors = transient_errors
        self._failure_threshold = failure_threshold
        self._recovery_timeout_seconds = timeout
        self._state = CircuitState.CLOSED
        self._consecutive_failures = 0
        self._open_until: float | None = None
        self._half_open_probe_in_flight = False
        self._last_monotonic: float | None = None
        self._lock = asyncio.Lock()

    def snapshot(self) -> CircuitBreakerSnapshot:
        return CircuitBreakerSnapshot(
            state=self._state,
            consecutive_failures=self._consecutive_failures,
            half_open_probe_in_flight=self._half_open_probe_in_flight,
        )

    async def call(self, operation: Callable[[], Awaitable[_Result]]) -> _Result:
        if not callable(operation):
            raise TypeError("circuit operation must be callable")
        admitted_state = await self._admit()
        try:
            result = await operation()
        except asyncio.CancelledError:
            await self._record_aborted(admitted_state)
            raise
        except Exception as error:
            if isinstance(error, self._transient_errors):
                await self._record_transient_failure(admitted_state)
            else:
                await self._record_non_transient(admitted_state)
            raise
        except BaseException:
            await self._record_aborted(admitted_state)
            raise
        await self._record_success()
        return result

    async def _admit(self) -> CircuitState:
        async with self._lock:
            now = self._read_monotonic_locked()
            if self._state is CircuitState.OPEN:
                if self._open_until is None:
                    raise RuntimeError("circuit state is inconsistent")
                if now < self._open_until:
                    raise CircuitOpenError("circuit_open")
                self._state = CircuitState.HALF_OPEN
                self._half_open_probe_in_flight = True
                return CircuitState.HALF_OPEN
            if self._state is CircuitState.HALF_OPEN:
                raise CircuitOpenError("circuit_half_open")
            return CircuitState.CLOSED

    async def _record_success(self) -> None:
        async with self._lock:
            self._read_monotonic_locked()
            self._state = CircuitState.CLOSED
            self._consecutive_failures = 0
            self._open_until = None
            self._half_open_probe_in_flight = False

    async def _record_transient_failure(self, admitted_state: CircuitState) -> None:
        async with self._lock:
            now = self._read_monotonic_locked()
            if admitted_state is CircuitState.HALF_OPEN:
                self._consecutive_failures = max(
                    self._failure_threshold,
                    self._consecutive_failures + 1,
                )
            else:
                self._consecutive_failures += 1
            if (
                admitted_state is CircuitState.HALF_OPEN
                or self._consecutive_failures >= self._failure_threshold
            ):
                self._state = CircuitState.OPEN
                self._open_until = now + self._recovery_timeout_seconds
            self._half_open_probe_in_flight = False

    async def _record_non_transient(self, admitted_state: CircuitState) -> None:
        async with self._lock:
            self._read_monotonic_locked()
            if admitted_state is CircuitState.HALF_OPEN:
                self._state = CircuitState.CLOSED
                self._consecutive_failures = 0
                self._open_until = None
            self._half_open_probe_in_flight = False

    async def _record_aborted(self, admitted_state: CircuitState) -> None:
        async with self._lock:
            now = self._read_monotonic_locked()
            if admitted_state is CircuitState.HALF_OPEN:
                self._state = CircuitState.OPEN
                self._open_until = now + self._recovery_timeout_seconds
            self._half_open_probe_in_flight = False

    def _read_monotonic_locked(self) -> float:
        raw = self._clock.monotonic()
        if type(raw) not in {int, float}:
            raise CircuitClockError("monotonic_clock_invalid")
        now = float(raw)
        if not math.isfinite(now) or now < 0:
            raise CircuitClockError("monotonic_clock_invalid")
        if self._last_monotonic is not None and now < self._last_monotonic:
            self._state = CircuitState.OPEN
            self._open_until = self._last_monotonic + self._recovery_timeout_seconds
            self._half_open_probe_in_flight = False
            raise CircuitClockError("monotonic_clock_regressed")
        self._last_monotonic = now
        return now
