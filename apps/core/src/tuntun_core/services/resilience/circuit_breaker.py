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


@dataclass(frozen=True, slots=True)
class _CircuitAdmission:
    state: CircuitState
    generation: int


class CircuitBreakerPermit:
    """A single admission that records one terminal provider outcome."""

    def __init__(self, breaker: CircuitBreaker, admission: _CircuitAdmission) -> None:
        self._breaker = breaker
        self._admission = admission
        self._recorded = False

    async def record_success(self) -> None:
        await self._record_once(self._breaker._record_success)

    async def record_transient_failure(self) -> None:
        await self._record_once(self._breaker._record_transient_failure)

    async def record_non_transient(self) -> None:
        await self._record_once(self._breaker._record_non_transient)

    async def record_aborted(self) -> None:
        await self._record_once(self._breaker._record_aborted)

    async def _record_once(
        self,
        recorder: Callable[[_CircuitAdmission], Awaitable[None]],
    ) -> None:
        if self._recorded:
            return
        self._recorded = True
        await recorder(self._admission)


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
        self._generation = 0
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
        permit = await self.admit()
        try:
            result = await operation()
        except asyncio.CancelledError:
            await permit.record_aborted()
            raise
        except Exception as error:
            if isinstance(error, self._transient_errors):
                await permit.record_transient_failure()
            else:
                await permit.record_non_transient()
            raise
        except BaseException:
            await permit.record_aborted()
            raise
        await permit.record_success()
        return result

    async def admit(self) -> CircuitBreakerPermit:
        return CircuitBreakerPermit(self, await self._admit())

    async def _admit(self) -> _CircuitAdmission:
        async with self._lock:
            now = self._read_monotonic_locked()
            if self._state is CircuitState.OPEN:
                if self._open_until is None:
                    raise RuntimeError("circuit state is inconsistent")
                if now < self._open_until:
                    raise CircuitOpenError("circuit_open")
                self._state = CircuitState.HALF_OPEN
                self._half_open_probe_in_flight = True
                self._generation += 1
                return _CircuitAdmission(CircuitState.HALF_OPEN, self._generation)
            if self._state is CircuitState.HALF_OPEN:
                raise CircuitOpenError("circuit_half_open")
            return _CircuitAdmission(CircuitState.CLOSED, self._generation)

    async def _record_success(self, admission: _CircuitAdmission) -> None:
        async with self._lock:
            self._read_monotonic_locked()
            if admission.generation != self._generation:
                return
            if admission.state is CircuitState.CLOSED:
                if self._state is CircuitState.CLOSED:
                    self._consecutive_failures = 0
                return
            if self._state is not CircuitState.HALF_OPEN:
                return
            self._state = CircuitState.CLOSED
            self._consecutive_failures = 0
            self._open_until = None
            self._half_open_probe_in_flight = False
            self._generation += 1

    async def _record_transient_failure(self, admission: _CircuitAdmission) -> None:
        async with self._lock:
            now = self._read_monotonic_locked()
            if admission.generation != self._generation:
                return
            if admission.state is CircuitState.HALF_OPEN:
                if self._state is not CircuitState.HALF_OPEN:
                    return
                self._consecutive_failures = max(
                    self._failure_threshold,
                    self._consecutive_failures + 1,
                )
                self._state = CircuitState.OPEN
                self._open_until = now + self._recovery_timeout_seconds
                self._half_open_probe_in_flight = False
                self._generation += 1
                return
            if self._state is not CircuitState.CLOSED:
                return
            self._consecutive_failures += 1
            if self._consecutive_failures >= self._failure_threshold:
                self._state = CircuitState.OPEN
                self._open_until = now + self._recovery_timeout_seconds
                self._half_open_probe_in_flight = False
                self._generation += 1
            else:
                self._half_open_probe_in_flight = False

    async def _record_non_transient(self, admission: _CircuitAdmission) -> None:
        async with self._lock:
            self._read_monotonic_locked()
            if admission.generation != self._generation:
                return
            if admission.state is CircuitState.CLOSED:
                if self._state is CircuitState.CLOSED:
                    self._consecutive_failures = 0
                    self._half_open_probe_in_flight = False
                return
            if admission.state is CircuitState.HALF_OPEN and self._state is CircuitState.HALF_OPEN:
                self._state = CircuitState.CLOSED
                self._consecutive_failures = 0
                self._open_until = None
                self._half_open_probe_in_flight = False
                self._generation += 1

    async def _record_aborted(self, admission: _CircuitAdmission) -> None:
        async with self._lock:
            now = self._read_monotonic_locked()
            if (
                admission.state is CircuitState.HALF_OPEN
                and admission.generation == self._generation
                and self._state is CircuitState.HALF_OPEN
            ):
                self._state = CircuitState.OPEN
                self._open_until = now + self._recovery_timeout_seconds
                self._half_open_probe_in_flight = False
                self._generation += 1

    def _read_monotonic_locked(self) -> float:
        raw = self._clock.monotonic()
        if type(raw) not in {int, float}:
            self._open_after_clock_failure_locked()
            raise CircuitClockError("monotonic_clock_invalid")
        now = float(raw)
        if not math.isfinite(now) or now < 0:
            self._open_after_clock_failure_locked()
            raise CircuitClockError("monotonic_clock_invalid")
        if self._last_monotonic is not None and now < self._last_monotonic:
            self._open_after_clock_failure_locked()
            raise CircuitClockError("monotonic_clock_regressed")
        self._last_monotonic = now
        return now

    def _open_after_clock_failure_locked(self) -> None:
        self._state = CircuitState.OPEN
        self._open_until = (
            math.inf
            if self._last_monotonic is None
            else self._last_monotonic + self._recovery_timeout_seconds
        )
        self._half_open_probe_in_flight = False
        self._generation += 1
