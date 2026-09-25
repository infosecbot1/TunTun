from __future__ import annotations

import asyncio
import inspect
from collections.abc import AsyncGenerator, AsyncIterator
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from tuntun_contracts.speech import SpeechChunk
from tuntun_core.services.providers._stream_cleanup import close_streams, join_cleanup
from tuntun_core.services.providers.attempts import (
    AttemptRunner,
    RetryPolicy,
    TransientProviderError,
)
from tuntun_core.services.providers.gateway import ProviderNotSentError
from tuntun_testing.fake_clock import FakeClock
from tuntun_testing.fake_providers import (
    RecordingBudget,
    RecordingRouteAuthorizer,
    RecordingTurnAttempts,
)

from tests.integration.providers.test_attempt_runner import _BlockingSettlementBudget, _tts_template

WAIT_SECONDS = 1.0


class _ReadFailureSource(AsyncIterator[SpeechChunk]):
    def __init__(self, request_id, budget: RecordingBudget) -> None:
        self._request_id = request_id
        self._budget = budget
        self._route = None
        self._reads = 0
        self.closed = False

    def bind(self, route) -> None:
        self._route = route

    def __aiter__(self) -> _ReadFailureSource:
        return self

    async def __anext__(self) -> SpeechChunk:
        self._reads += 1
        if self._reads == 1:
            assert self._route is not None
            await self._budget.mark_sent(
                self._route.budget_reservation_id,
                self._route.attempt_id,
            )
            return SpeechChunk(
                request_id=self._request_id,
                sequence=0,
                pcm=b"pcm",
                final=False,
            )
        raise ValueError("source read failed")

    async def aclose(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_attempt_stream_closes_source_before_failed_read_accounting() -> None:
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    template = _tts_template()
    source = _ReadFailureSource(template.request_id, budget)
    runner = AttemptRunner(
        RecordingRouteAuthorizer(clock),
        budget,
        attempts,
        clock,
    )

    def invoke(route, _consumption) -> AsyncIterator[SpeechChunk]:
        source.bind(route)
        return source

    stream = runner.stream(
        template,
        RetryPolicy(max_attempts=1, base_delay_ms=0),
        invoke,
    )
    try:
        first = await anext(stream)
        assert first.pcm == b"pcm"
        with pytest.raises(ValueError, match="source read failed"):
            await anext(stream)
        assert source.closed
        assert attempts.all_completions_after_budget_commit(budget)
    finally:
        await source.aclose()
        await stream.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("typed", "transient"))
async def test_injected_typed_failure_is_not_swallowed_after_payload(kind: str) -> None:
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    template = _tts_template()
    source = _ReadFailureSource(template.request_id, budget)
    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)

    def invoke(route, _consumption) -> AsyncIterator[SpeechChunk]:
        source.bind(route)
        return source

    stream = cast(
        AsyncGenerator[SpeechChunk, None],
        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
    )
    assert (await anext(stream)).pcm == b"pcm"
    if kind == "typed":
        assert source._route is not None
        error: BaseException = ProviderNotSentError(
            source._route.budget_reservation_id,
            source._route.attempt_id,
            "injected_not_sent",
            RuntimeError("injected typed cause"),
        )
        expected = RuntimeError
        match = "injected typed cause"
    else:
        error = TransientProviderError(503, "never_sent", "injected transient")
        expected = TransientProviderError
        match = "injected transient"

    with pytest.raises(expected, match=match):
        await stream.athrow(error)
    assert source.closed
    assert len(budget.terminal_pairs) == len(attempts.completed) == 1


class _GatedCloseSource(AsyncIterator[SpeechChunk]):
    def __init__(self, request_id, budget: RecordingBudget) -> None:
        self._request_id = request_id
        self._budget = budget
        self._route = None
        self._read = False
        self.read_started = asyncio.Event()
        self.close_started = asyncio.Event()
        self.allow_close = asyncio.Event()
        self.close_count = 0

    def bind(self, route) -> None:
        self._route = route

    def __aiter__(self) -> _GatedCloseSource:
        return self

    async def __anext__(self) -> SpeechChunk:
        if self._read:
            self.read_started.set()
            await asyncio.Event().wait()
            raise AssertionError("unreachable")
        self._read = True
        assert self._route is not None
        await self._budget.mark_sent(
            self._route.budget_reservation_id,
            self._route.attempt_id,
        )
        return SpeechChunk(
            request_id=self._request_id,
            sequence=0,
            pcm=b"pcm",
            final=False,
        )

    async def aclose(self) -> None:
        self.close_count += 1
        self.close_started.set()
        await self.allow_close.wait()


@pytest.mark.asyncio
async def test_repeated_cancellation_joins_close_then_settlement() -> None:
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = _BlockingSettlementBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    template = _tts_template()
    source = _GatedCloseSource(template.request_id, budget)
    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)

    def invoke(route, _consumption) -> AsyncIterator[SpeechChunk]:
        source.bind(route)
        return source

    stream = cast(
        AsyncGenerator[SpeechChunk, None],
        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
    )
    assert (await anext(stream)).pcm == b"pcm"
    stop = asyncio.create_task(anext(stream))
    try:
        await asyncio.wait_for(source.read_started.wait(), WAIT_SECONDS)
        stop.cancel()
        await asyncio.wait_for(source.close_started.wait(), WAIT_SECONDS)
        stop.cancel()
        stop.cancel()
        await asyncio.sleep(0)
        assert not stop.done()

        source.allow_close.set()
        await asyncio.wait_for(budget.settle_started.wait(), WAIT_SECONDS)
        stop.cancel()
        stop.cancel()
        await asyncio.sleep(0)
        assert not stop.done()

        budget.allow_settle.set()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(stop, WAIT_SECONDS)
        assert source.close_count == 1
        assert len(budget.terminal_pairs) == len(attempts.completed) == 1
        assert attempts.all_completions_after_budget_commit(budget)
    finally:
        source.allow_close.set()
        budget.allow_settle.set()
        if not stop.done():
            await asyncio.gather(stop, return_exceptions=True)


class _BodyAndCloseFailureSource(AsyncIterator[SpeechChunk]):
    def __init__(self, request_id, budget: RecordingBudget) -> None:
        self._request_id = request_id
        self._budget = budget
        self._route = None
        self._reads = 0
        self.close_attempted = False

    def bind(self, route) -> None:
        self._route = route

    def __aiter__(self) -> _BodyAndCloseFailureSource:
        return self

    async def __anext__(self) -> SpeechChunk:
        self._reads += 1
        if self._reads == 1:
            assert self._route is not None
            await self._budget.mark_sent(
                self._route.budget_reservation_id,
                self._route.attempt_id,
            )
            return SpeechChunk(
                request_id=self._request_id,
                sequence=0,
                pcm=b"pcm",
                final=False,
            )
        raise ValueError("body failed")

    async def aclose(self) -> None:
        self.close_attempted = True
        raise RuntimeError("close failed")


@pytest.mark.asyncio
async def test_close_failure_wins_and_leaves_attempt_unresolved_with_body_as_cause() -> None:
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    template = _tts_template()
    source = _BodyAndCloseFailureSource(template.request_id, budget)
    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)

    def invoke(route, _consumption) -> AsyncIterator[SpeechChunk]:
        source.bind(route)
        return source

    stream = runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke)
    assert (await anext(stream)).pcm == b"pcm"
    with pytest.raises(RuntimeError, match="close failed") as caught:
        await anext(stream)
    assert source.close_attempted
    assert isinstance(caught.value.__context__, ValueError)
    assert budget.terminal_pairs == set()
    assert attempts.completed == []


class _DistinctFailingSource:
    def __init__(self, request_id, budget: RecordingBudget) -> None:
        self.request_id = request_id
        self.budget = budget
        self.route = None
        self.source_close_attempted = False
        self.iterator = _DistinctFailingIterator(self)

    def bind(self, route) -> None:
        self.route = route

    def __aiter__(self) -> _DistinctFailingIterator:
        return self.iterator

    async def aclose(self) -> None:
        self.source_close_attempted = True
        raise RuntimeError("source close failed")


class _DistinctFailingIterator(AsyncIterator[SpeechChunk]):
    def __init__(self, source: _DistinctFailingSource) -> None:
        self.source = source
        self.reads = 0
        self.iterator_close_attempted = False

    def __aiter__(self) -> _DistinctFailingIterator:
        return self

    async def __anext__(self) -> SpeechChunk:
        self.reads += 1
        if self.reads == 1:
            assert self.source.route is not None
            await self.source.budget.mark_sent(
                self.source.route.budget_reservation_id,
                self.source.route.attempt_id,
            )
            return SpeechChunk(
                request_id=self.source.request_id,
                sequence=0,
                pcm=b"pcm",
                final=False,
            )
        raise OSError("body read failed")

    async def aclose(self) -> None:
        self.iterator_close_attempted = True
        raise ValueError("iterator close failed")


@pytest.mark.asyncio
async def test_distinct_close_failures_and_body_error_remain_chained() -> None:
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    template = _tts_template()
    source = _DistinctFailingSource(template.request_id, budget)
    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)

    def invoke(route, _consumption) -> AsyncIterator[SpeechChunk]:
        source.bind(route)
        return source

    stream = runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke)
    assert (await anext(stream)).pcm == b"pcm"
    with pytest.raises(ValueError, match="iterator close failed") as caught:
        await anext(stream)

    assert source.iterator.iterator_close_attempted
    assert source.source_close_attempted
    second_close = caught.value.__cause__
    assert isinstance(second_close, RuntimeError)
    assert isinstance(second_close.__context__, OSError)
    assert budget.terminal_pairs == set()
    assert attempts.completed == []


class _CloseProbe:
    def __init__(
        self,
        name: str,
        events: list[str],
        *,
        failure: BaseException | None = None,
        invalid_result: bool = False,
    ) -> None:
        self.name = name
        self.events = events
        self.failure = failure
        self.invalid_result = invalid_result

    def aclose(self):
        self.events.append(self.name)
        if self.failure is not None:
            raise self.failure
        if self.invalid_result:
            return None

        async def complete() -> None:
            return None

        return complete()


class _BrokenCloseLookup:
    @property
    def aclose(self):
        raise LookupError("close lookup failed")


class _NonCallableClose:
    aclose = object()


@pytest.mark.asyncio
async def test_close_streams_attempts_distinct_handles_in_order_after_first_failure() -> None:
    events: list[str] = []
    first = _CloseProbe("iterator", events, failure=ValueError("first close"))
    second = _CloseProbe("source", events, failure=RuntimeError("later close"))

    with pytest.raises(ValueError, match="first close") as caught:
        await close_streams(first, first, second)

    assert events == ["iterator", "source"]
    assert isinstance(caught.value.__cause__, RuntimeError)


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ("invalid", "missing"))
async def test_close_streams_accepts_missing_hook_but_rejects_invalid_result(mode: str) -> None:
    events: list[str] = []
    source: object = (
        object()
        if mode == "missing"
        else _CloseProbe(
            "invalid",
            events,
            invalid_result=True,
        )
    )
    if mode == "missing":
        await close_streams(source)
    else:
        with pytest.raises(TypeError, match="invalid async close"):
            await close_streams(source)
        assert events == ["invalid"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("broken", "expected", "message"),
    (
        (_BrokenCloseLookup(), LookupError, "close lookup failed"),
        (_NonCallableClose(), TypeError, "not callable"),
    ),
)
async def test_close_streams_continues_after_hook_lookup_or_call_failure(
    broken: object,
    expected: type[BaseException],
    message: str,
) -> None:
    events: list[str] = []
    following = _CloseProbe("following", events)

    with pytest.raises(expected, match=message):
        await close_streams(broken, following)

    assert events == ["following"]


@pytest.mark.asyncio
async def test_join_cleanup_closes_coroutine_when_task_factory_rejects(
    monkeypatch: pytest.MonkeyPatch,
    recwarn: pytest.WarningsRecorder,
) -> None:
    async def operation() -> None:
        raise AssertionError("must not start")

    coroutine = operation()

    def reject(candidate: Any) -> asyncio.Task[Any]:
        assert candidate is coroutine
        raise RuntimeError("task factory rejected")

    monkeypatch.setattr(asyncio, "create_task", reject)
    with pytest.raises(RuntimeError, match="task factory rejected"):
        await join_cleanup(coroutine)

    assert inspect.getcoroutinestate(coroutine) == inspect.CORO_CLOSED
    assert not [warning for warning in recwarn if "was never awaited" in str(warning.message)]
