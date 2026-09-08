from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.search import SanitizedSearchRequest, SearchRouteConsumptionClaim
from tuntun_core.services.resilience.circuit_breaker import (
    CircuitBreaker,
    CircuitClockError,
    CircuitOpenError,
    CircuitState,
)
from tuntun_core.services.search.provider_execution import SearchProviderExecutionAuthority
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations


class TransientProviderError(RuntimeError):
    pass


class PermanentProviderError(RuntimeError):
    pass


class ProcessAbort(BaseException):
    pass


class Clock:
    def __init__(self) -> None:
        self.value = 10.0
        self._now = datetime(2026, 9, 7, 12, 0, tzinfo=UTC)

    def monotonic(self) -> float:
        return self.value

    def now(self) -> datetime:
        return self._now


@pytest.mark.asyncio
async def test_transient_threshold_opens_and_blocks_transport_until_one_probe() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=2,
        recovery_timeout_seconds=5.0,
    )
    calls = 0

    async def fail() -> None:
        nonlocal calls
        calls += 1
        raise TransientProviderError

    for _ in range(2):
        with pytest.raises(TransientProviderError):
            await breaker.call(fail)

    assert breaker.snapshot().state is CircuitState.OPEN
    with pytest.raises(CircuitOpenError, match="circuit_open"):
        await breaker.call(fail)
    assert calls == 2

    clock.value += 5.0
    assert await breaker.call(_return("recovered")) == "recovered"
    assert breaker.snapshot().state is CircuitState.CLOSED
    assert breaker.snapshot().consecutive_failures == 0


@pytest.mark.asyncio
async def test_half_open_allows_exactly_one_concurrent_probe() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=1.0,
    )
    with pytest.raises(TransientProviderError):
        await breaker.call(_raise(TransientProviderError()))
    clock.value += 1.0

    entered = asyncio.Event()
    release = asyncio.Event()

    async def probe() -> str:
        entered.set()
        await release.wait()
        return "ok"

    first = asyncio.create_task(breaker.call(probe))
    await entered.wait()
    with pytest.raises(CircuitOpenError, match="circuit_half_open"):
        await breaker.call(_return("must-not-run"))
    release.set()
    assert await first == "ok"
    assert breaker.snapshot().state is CircuitState.CLOSED


@pytest.mark.asyncio
async def test_older_inflight_success_cannot_close_later_open_circuit() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=30.0,
    )
    entered = asyncio.Event()
    release = asyncio.Event()
    stale_success_calls = 0

    async def stale_success() -> str:
        nonlocal stale_success_calls
        stale_success_calls += 1
        entered.set()
        await release.wait()
        return "stale-success"

    first = asyncio.create_task(breaker.call(stale_success))
    await entered.wait()

    with pytest.raises(TransientProviderError):
        await breaker.call(_raise(TransientProviderError()))

    assert breaker.snapshot().state is CircuitState.OPEN
    release.set()
    assert await first == "stale-success"
    assert stale_success_calls == 1
    assert breaker.snapshot().state is CircuitState.OPEN
    with pytest.raises(CircuitOpenError, match="circuit_open"):
        await breaker.call(_return("must-not-run"))


@pytest.mark.asyncio
async def test_permanent_errors_and_cancellation_do_not_poison_transient_breaker() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=1.0,
    )

    with pytest.raises(PermanentProviderError):
        await breaker.call(_raise(PermanentProviderError()))
    with pytest.raises(asyncio.CancelledError):
        await breaker.call(_raise(asyncio.CancelledError()))

    assert breaker.snapshot().state is CircuitState.CLOSED
    assert breaker.snapshot().consecutive_failures == 0


@pytest.mark.asyncio
async def test_non_transient_closed_failure_resets_prior_transient_count() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=2,
        recovery_timeout_seconds=1.0,
    )

    with pytest.raises(TransientProviderError):
        await breaker.call(_raise(TransientProviderError()))
    with pytest.raises(PermanentProviderError):
        await breaker.call(_raise(PermanentProviderError()))
    with pytest.raises(TransientProviderError):
        await breaker.call(_raise(TransientProviderError()))

    assert breaker.snapshot().state is CircuitState.CLOSED
    assert breaker.snapshot().consecutive_failures == 1


@pytest.mark.asyncio
async def test_search_first_pass_open_circuit_blocks_before_scope_binding_or_gateway() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=30.0,
    )
    with pytest.raises(TransientProviderError):
        await breaker.call(_raise(TransientProviderError()))

    gateway = _ForbiddenSearchGateway()
    authority = SearchProviderExecutionAuthority(
        uow_factory=_ForbiddenUnitOfWorkFactory(),
        routes=SqlSearchRouteAuthorizations(),
        prerequisites=_ForbiddenSearchPrerequisites(),
        budget=_ForbiddenSearchBudget(),
        gateway=gateway,
        budget_evidence=_ForbiddenSearchBudgetEvidence(),
        clock=clock,
        commitment_root=b"s" * 32,
        provider_circuit_breaker=breaker,
    )

    with pytest.raises(CircuitOpenError, match="circuit_open"):
        await authority.execute(
            _search_request(clock),
            request_body=b'{"query":"synthetic"}',
            invoke=_forbidden_search_invoke,
            observe=_forbidden_search_observe,
        )

    assert gateway.calls == 0


@pytest.mark.asyncio
async def test_half_open_failure_or_abort_reopens_for_a_full_interval() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=3.0,
    )
    with pytest.raises(TransientProviderError):
        await breaker.call(_raise(TransientProviderError()))

    clock.value += 3.0
    with pytest.raises(TransientProviderError):
        await breaker.call(_raise(TransientProviderError()))
    with pytest.raises(CircuitOpenError, match="circuit_open"):
        await breaker.call(_return("blocked"))

    clock.value += 3.0
    with pytest.raises(ProcessAbort):
        await breaker.call(_raise(ProcessAbort()))
    with pytest.raises(CircuitOpenError, match="circuit_open"):
        await breaker.call(_return("blocked"))


@pytest.mark.asyncio
async def test_non_transient_half_open_response_closes_transport_breaker() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=1.0,
    )
    with pytest.raises(TransientProviderError):
        await breaker.call(_raise(TransientProviderError()))
    clock.value += 1.0

    with pytest.raises(PermanentProviderError):
        await breaker.call(_raise(PermanentProviderError()))

    assert breaker.snapshot().state is CircuitState.CLOSED
    assert await breaker.call(_return("available")) == "available"


@pytest.mark.asyncio
async def test_half_open_cancellation_releases_probe_and_reopens() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=1.0,
    )
    with pytest.raises(TransientProviderError):
        await breaker.call(_raise(TransientProviderError()))
    clock.value += 1.0

    with pytest.raises(asyncio.CancelledError):
        await breaker.call(_raise(asyncio.CancelledError()))

    assert breaker.snapshot().state is CircuitState.OPEN
    assert breaker.snapshot().half_open_probe_in_flight is False


@pytest.mark.asyncio
async def test_initial_invalid_monotonic_read_latches_open_until_controlled_reset() -> None:
    clock = Clock()
    clock.value = float("nan")
    breaker = CircuitBreaker(
        clock=clock,
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=1.0,
    )
    calls = 0

    async def operation() -> str:
        nonlocal calls
        calls += 1
        return "must-not-run"

    with pytest.raises(CircuitClockError, match="monotonic_clock_invalid"):
        await breaker.call(operation)

    assert calls == 0
    assert breaker.snapshot().state is CircuitState.OPEN

    clock.value = 10.0
    with pytest.raises(CircuitOpenError, match="circuit_open"):
        await breaker.call(operation)

    assert calls == 0
    assert breaker.snapshot().state is CircuitState.OPEN


@pytest.mark.asyncio
async def test_breaker_rejects_non_callable_operation_before_admission() -> None:
    breaker = CircuitBreaker(
        clock=Clock(),
        transient_errors=(TransientProviderError,),
        failure_threshold=1,
        recovery_timeout_seconds=1.0,
    )
    with pytest.raises(TypeError, match="operation"):
        await breaker.call(None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("threshold", "timeout"),
    ((0, 1.0), (True, 1.0), (1, 0.0), (1, float("inf"))),
)
def test_breaker_rejects_unbounded_or_ambiguous_configuration(
    threshold: int,
    timeout: float,
) -> None:
    with pytest.raises((TypeError, ValueError)):
        CircuitBreaker(
            clock=Clock(),
            transient_errors=(TransientProviderError,),
            failure_threshold=threshold,
            recovery_timeout_seconds=timeout,
        )


def test_breaker_rejects_missing_clock_and_invalid_error_classes() -> None:
    with pytest.raises(TypeError, match="monotonic clock"):
        CircuitBreaker(
            clock=object(),  # type: ignore[arg-type]
            transient_errors=(TransientProviderError,),
            failure_threshold=1,
            recovery_timeout_seconds=1.0,
        )
    for invalid in ((), (BaseException,)):
        with pytest.raises(TypeError, match="transient error"):
            CircuitBreaker(
                clock=Clock(),
                transient_errors=invalid,  # type: ignore[arg-type]
                failure_threshold=1,
                recovery_timeout_seconds=1.0,
            )
    with pytest.raises(TypeError, match="recovery timeout"):
        CircuitBreaker(
            clock=Clock(),
            transient_errors=(TransientProviderError,),
            failure_threshold=1,
            recovery_timeout_seconds="1",  # type: ignore[arg-type]
        )


def _return(value: str):  # type: ignore[no-untyped-def]
    async def operation() -> str:
        return value

    return operation


def _raise(error: BaseException):  # type: ignore[no-untyped-def]
    async def operation() -> None:
        raise error

    return operation


class _ForbiddenUnitOfWorkFactory:
    def __call__(self):  # type: ignore[no-untyped-def]
        raise AssertionError("open circuit must block before search scope binding")


class _ForbiddenSearchPrerequisites:
    async def require_current_for_dispatch_in_uow(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        raise AssertionError("open circuit must block before search prerequisites")


class _ForbiddenSearchBudget:
    async def release_unsent(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        raise AssertionError("open circuit must block before search budget release")

    async def settle(self, *args, **kwargs) -> object:  # type: ignore[no-untyped-def]
        raise AssertionError("open circuit must block before search budget settle")


class _ForbiddenSearchGateway:
    def __init__(self) -> None:
        self.calls = 0

    async def send_preclaimed(self, *args, **kwargs) -> object:  # type: ignore[no-untyped-def]
        self.calls += 1
        raise AssertionError("open circuit must block before search provider gateway")


class _ForbiddenSearchBudgetEvidence:
    def require_pricing_snapshot(self, *args, **kwargs) -> object:  # type: ignore[no-untyped-def]
        raise AssertionError("open circuit must block before search pricing")


async def _forbidden_search_invoke() -> object:
    raise AssertionError("open circuit must block before search network invoke")


def _forbidden_search_observe(_value: object) -> object:
    raise AssertionError("open circuit must block before search observation")


def _search_request(clock: Clock) -> SanitizedSearchRequest:
    route_authorization_id = uuid4()
    request_id = uuid4()
    attempt_id = uuid4()
    budget_reservation_id = uuid4()
    expires_at = clock.now() + timedelta(seconds=30)
    return SanitizedSearchRequest(
        schema_version="1.0",
        turn_id=uuid4(),
        query_fragment="synthetic public query",
        locale="en",
        freshness_need="current",
        result_cap=3,
        mode="controlled",
        pass_number=1,
        route_authorization_id=route_authorization_id,
        route_consumption=SearchRouteConsumptionClaim(
            schema_version="1.0",
            route_authorization_id=route_authorization_id,
            consumption_receipt_id=uuid4(),
            provider_call_id=uuid4(),
            request_id=request_id,
            attempt_id=attempt_id,
            budget_reservation_id=budget_reservation_id,
            mode="controlled",
            pass_number=1,
            consumed_at=clock.now(),
            expires_at=expires_at,
        ),
    )
