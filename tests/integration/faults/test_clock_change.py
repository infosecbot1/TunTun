from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from tuntun_core.services.resilience.circuit_breaker import (
    CircuitBreaker,
    CircuitClockError,
    CircuitOpenError,
    CircuitState,
)


class TransientProviderError(RuntimeError):
    pass


class DualClock:
    def __init__(self) -> None:
        self.monotonic_value = 100.0
        self.wall_value = datetime(2026, 9, 7, tzinfo=UTC)

    def monotonic(self) -> float:
        return self.monotonic_value

    def now(self) -> datetime:
        return self.wall_value


@pytest.mark.asyncio
async def test_wall_clock_jump_cannot_reopen_provider_early() -> None:
    clock = DualClock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=10.0,
    )

    async def fail() -> None:
        raise TransientProviderError

    with pytest.raises(TransientProviderError):
        await breaker.call(fail)
    clock.wall_value += timedelta(days=3650)

    with pytest.raises(CircuitOpenError, match="circuit_open"):
        await breaker.call(_succeed)

    clock.monotonic_value += 10.0
    assert await breaker.call(_succeed) == "ok"


@pytest.mark.asyncio
async def test_monotonic_regression_fails_closed_before_transport() -> None:
    clock = DualClock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=2,
        recovery_timeout_seconds=10.0,
    )
    assert await breaker.call(_succeed) == "ok"
    clock.monotonic_value -= 0.1
    called = False

    async def operation() -> str:
        nonlocal called
        called = True
        return "unsafe"

    with pytest.raises(CircuitClockError, match="monotonic_clock_regressed"):
        await breaker.call(operation)
    assert called is False


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", (True, -1.0, float("nan"), float("inf")))
async def test_invalid_monotonic_values_fail_before_transport(invalid: object) -> None:
    clock = DualClock()
    clock.monotonic_value = invalid  # type: ignore[assignment]
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=1.0,
    )
    called = False

    async def operation() -> str:
        nonlocal called
        called = True
        return "unsafe"

    with pytest.raises(CircuitClockError, match="monotonic_clock_invalid"):
        await breaker.call(operation)
    assert called is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "recorder_name",
    (
        "record_success",
        "record_transient_failure",
        "record_non_transient",
        "record_aborted",
    ),
)
@pytest.mark.parametrize("invalid", (True, -1.0, float("nan"), float("inf")))
async def test_invalid_clock_while_recording_half_open_outcome_recovers_fail_closed(
    recorder_name: str,
    invalid: object,
) -> None:
    clock = DualClock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=10.0,
    )

    async def fail() -> None:
        raise TransientProviderError

    with pytest.raises(TransientProviderError):
        await breaker.call(fail)
    clock.monotonic_value += 10.0
    permit = await breaker.admit()

    clock.monotonic_value = invalid  # type: ignore[assignment]
    with pytest.raises(CircuitClockError, match="monotonic_clock_invalid"):
        await getattr(permit, recorder_name)()

    snapshot = breaker.snapshot()
    assert snapshot.state is CircuitState.OPEN
    assert snapshot.half_open_probe_in_flight is False

    clock.monotonic_value = 119.999
    with pytest.raises(CircuitOpenError, match="circuit_open"):
        await breaker.admit()
    clock.monotonic_value = 120.0
    assert await breaker.call(_succeed) == "ok"
    assert breaker.snapshot().state is CircuitState.CLOSED


async def _succeed() -> str:
    return "ok"
