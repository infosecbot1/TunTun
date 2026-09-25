from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator, Sequence
from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.provider import RouteAuthorization, RouteConsumption
from tuntun_contracts.speech import SpeechChunk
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

from tests.integration.providers.test_attempt_runner import _tts_template

WAIT_SECONDS = 1.0


class _CloseCheckedIterator:
    def __init__(
        self,
        actions: Sequence[object],
        budget: RecordingBudget,
        attempts: RecordingTurnAttempts,
        events: list[str],
        *,
        close_name: str = "iterator",
        sent_pair: tuple[UUID, UUID] | None = None,
    ) -> None:
        self._actions = iter(actions)
        self._budget = budget
        self._attempts = attempts
        self._events = events
        self._close_name = close_name
        self._sent_pair = sent_pair
        self._marked_sent = False
        self.close_count = 0

    def __aiter__(self) -> _CloseCheckedIterator:
        return self

    def bind_sent_pair(self, reservation_id: UUID, attempt_id: UUID) -> None:
        self._sent_pair = (reservation_id, attempt_id)

    async def __anext__(self) -> SpeechChunk:
        if self._sent_pair is not None and not self._marked_sent:
            await self._budget.mark_sent(*self._sent_pair)
            self._marked_sent = True
        try:
            action = next(self._actions)
        except StopIteration:
            raise StopAsyncIteration from None
        if isinstance(action, BaseException):
            raise action
        return cast(SpeechChunk, action)

    async def aclose(self) -> None:
        assert not self._budget.terminal_pairs
        assert not self._attempts.completed
        self.close_count += 1
        self._events.append(f"close:{self._close_name}")

    def __eq__(self, other: object) -> bool:
        del other
        raise AssertionError("stream cleanup must use identity, not equality")

    def __hash__(self) -> int:
        raise AssertionError("stream cleanup must not hash stream owners")


class _DistinctSource:
    def __init__(
        self,
        iterator: AsyncIterator[SpeechChunk],
        budget: RecordingBudget,
        attempts: RecordingTurnAttempts,
        events: list[str],
    ) -> None:
        self._iterator = iterator
        self._budget = budget
        self._attempts = attempts
        self._events = events
        self.close_count = 0

    def __aiter__(self) -> AsyncIterator[SpeechChunk]:
        return self._iterator

    async def aclose(self) -> None:
        assert not self._budget.terminal_pairs
        assert not self._attempts.completed
        self.close_count += 1
        self._events.append("close:source")

    def __eq__(self, other: object) -> bool:
        del other
        raise AssertionError("stream cleanup must use identity, not equality")

    def __hash__(self) -> int:
        raise AssertionError("stream cleanup must not hash stream owners")


class _FailingAiterSource:
    def __init__(
        self,
        budget: RecordingBudget,
        attempts: RecordingTurnAttempts,
        events: list[str],
    ) -> None:
        self._budget = budget
        self._attempts = attempts
        self._events = events
        self.close_count = 0

    def __aiter__(self) -> AsyncIterator[SpeechChunk]:
        raise RuntimeError("synthetic __aiter__ failure")

    async def aclose(self) -> None:
        assert not self._budget.terminal_pairs
        assert not self._attempts.completed
        self.close_count += 1
        self._events.append("close:source")


class _NoCloseIterator:
    def __init__(
        self,
        chunks: Sequence[SpeechChunk],
        budget: RecordingBudget,
    ) -> None:
        self._chunks = iter(chunks)
        self._budget = budget
        self._sent_pair: tuple[UUID, UUID] | None = None
        self._marked_sent = False

    def bind_sent_pair(self, reservation_id: UUID, attempt_id: UUID) -> None:
        self._sent_pair = (reservation_id, attempt_id)

    def __aiter__(self) -> _NoCloseIterator:
        return self

    async def __anext__(self) -> SpeechChunk:
        if self._sent_pair is not None and not self._marked_sent:
            await self._budget.mark_sent(*self._sent_pair)
            self._marked_sent = True
        try:
            return next(self._chunks)
        except StopIteration:
            raise StopAsyncIteration from None


def _runtime() -> tuple[RecordingBudget, RecordingTurnAttempts, AttemptRunner]:
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    attempts = RecordingTurnAttempts(budget)
    runner = AttemptRunner(RecordingRouteAuthorizer(clock), budget, attempts, clock)
    return budget, attempts, runner


def _assert_one_terminal_pair(
    budget: RecordingBudget,
    attempts: RecordingTurnAttempts,
) -> None:
    assert len(budget.terminal_pairs) == 1
    assert attempts.completed == attempts.tracked
    assert len(attempts.completed) == 1
    assert attempts.all_completions_after_budget_commit(budget)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("case", "expected_type", "expected_message"),
    (
        ("malformed", TypeError, "invalid speech chunk"),
        ("request_mismatch", ValueError, "speech chunk sequence mismatch"),
        ("sequence_mismatch", ValueError, "speech chunk sequence mismatch"),
        ("empty_nonfinal", ValueError, "empty nonterminal speech chunk"),
        ("final_with_bytes", ValueError, "invalid terminal speech chunk"),
        ("final_without_payload", ValueError, "invalid terminal speech chunk"),
        ("missing_terminal", RuntimeError, "provider_stream_missing_terminal_chunk"),
        ("extra_after_final", RuntimeError, "provider_stream_extra_after_terminal"),
    ),
)
async def test_protocol_exit_closes_before_terminalization_without_retry(
    case: str,
    expected_type: type[BaseException],
    expected_message: str,
) -> None:
    budget, attempts, runner = _runtime()
    template = _tts_template()
    payload = SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"pcm", final=False)
    final = SpeechChunk(request_id=template.request_id, sequence=1, pcm=b"", final=True)
    actions_by_case: dict[str, Sequence[object]] = {
        "malformed": (object(),),
        "request_mismatch": (SpeechChunk(request_id=uuid4(), sequence=0, pcm=b"pcm", final=False),),
        "sequence_mismatch": (
            SpeechChunk(request_id=template.request_id, sequence=1, pcm=b"pcm", final=False),
        ),
        "empty_nonfinal": (
            SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"", final=False),
        ),
        "final_with_bytes": (
            SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"pcm", final=True),
        ),
        "final_without_payload": (
            SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"", final=True),
        ),
        "missing_terminal": (payload,),
        "extra_after_final": (payload, final, object()),
    }
    events: list[str] = []
    source = _CloseCheckedIterator(actions_by_case[case], budget, attempts, events)
    calls = 0

    def invoke(
        route: RouteAuthorization,
        _consumption: RouteConsumption,
    ) -> AsyncIterator[SpeechChunk]:
        nonlocal calls
        calls += 1
        source.bind_sent_pair(route.budget_reservation_id, route.attempt_id)
        return source

    stream = cast(
        AsyncGenerator[SpeechChunk, None],
        runner.stream(template, RetryPolicy(max_attempts=2, base_delay_ms=0), invoke),
    )
    try:
        with pytest.raises(expected_type, match=expected_message):
            await asyncio.wait_for(_collect(stream), WAIT_SECONDS)
    finally:
        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)

    assert calls == 1
    assert source.close_count == 1
    assert events == ["close:iterator"]
    _assert_one_terminal_pair(budget, attempts)


async def _collect(stream: AsyncIterator[SpeechChunk]) -> list[SpeechChunk]:
    return [chunk async for chunk in stream]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ("ordinary", "typed", "transient", "cancellation"))
async def test_terminal_lookahead_error_closes_before_terminalization_without_retry(
    kind: str,
) -> None:
    budget, attempts, runner = _runtime()
    template = _tts_template()
    events: list[str] = []
    owners: list[_CloseCheckedIterator] = []
    calls = 0

    def invoke(
        route: RouteAuthorization,
        _consumption: RouteConsumption,
    ) -> AsyncIterator[SpeechChunk]:
        nonlocal calls
        calls += 1
        errors: dict[str, BaseException] = {
            "ordinary": RuntimeError("ordinary lookahead failure"),
            "typed": ProviderNotSentError(
                route.budget_reservation_id,
                route.attempt_id,
                "typed_lookahead_failure",
                RuntimeError("typed lookahead cause"),
            ),
            "transient": TransientProviderError(503, "never_sent", "transient lookahead"),
            "cancellation": asyncio.CancelledError("lookahead cancellation"),
        }
        owner = _CloseCheckedIterator(
            (
                SpeechChunk(
                    request_id=template.request_id,
                    sequence=0,
                    pcm=b"pcm",
                    final=False,
                ),
                SpeechChunk(
                    request_id=template.request_id,
                    sequence=1,
                    pcm=b"",
                    final=True,
                ),
                errors[kind],
            ),
            budget,
            attempts,
            events,
            sent_pair=(route.budget_reservation_id, route.attempt_id),
        )
        owners.append(owner)
        return owner

    expected: dict[str, tuple[type[BaseException], str]] = {
        "ordinary": (RuntimeError, "ordinary lookahead failure"),
        "typed": (RuntimeError, "typed lookahead cause"),
        "transient": (TransientProviderError, "transient lookahead"),
        "cancellation": (asyncio.CancelledError, "lookahead cancellation"),
    }
    stream = cast(
        AsyncGenerator[SpeechChunk, None],
        runner.stream(template, RetryPolicy(max_attempts=2, base_delay_ms=0), invoke),
    )
    try:
        with pytest.raises(expected[kind][0], match=expected[kind][1]):
            await asyncio.wait_for(_collect(stream), WAIT_SECONDS)
    finally:
        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)

    assert calls == 1
    assert len(owners) == 1 and owners[0].close_count == 1
    assert events == ["close:iterator"]
    _assert_one_terminal_pair(budget, attempts)


@pytest.mark.asyncio
async def test_error_injected_at_payload_yield_closes_before_terminalization() -> None:
    budget, attempts, runner = _runtime()
    template = _tts_template()
    events: list[str] = []
    source = _CloseCheckedIterator(
        (SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"pcm", final=False),),
        budget,
        attempts,
        events,
    )

    def invoke(
        route: RouteAuthorization,
        _consumption: RouteConsumption,
    ) -> AsyncIterator[SpeechChunk]:
        source.bind_sent_pair(route.budget_reservation_id, route.attempt_id)
        return source

    stream = cast(
        AsyncGenerator[SpeechChunk, None],
        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
    )
    try:
        first = await asyncio.wait_for(anext(stream), WAIT_SECONDS)
        assert first.pcm == b"pcm"
        with pytest.raises(RuntimeError, match="consumer injected failure"):
            await asyncio.wait_for(
                stream.athrow(RuntimeError("consumer injected failure")),
                WAIT_SECONDS,
            )
    finally:
        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)

    assert source.close_count == 1
    assert events == ["close:iterator"]
    _assert_one_terminal_pair(budget, attempts)


@pytest.mark.asyncio
async def test_aiter_failure_closes_acquired_source_before_terminalization() -> None:
    budget, attempts, runner = _runtime()
    template = _tts_template()
    events: list[str] = []
    source = _FailingAiterSource(budget, attempts, events)

    def invoke(
        route: RouteAuthorization,
        _consumption: RouteConsumption,
    ) -> AsyncIterator[SpeechChunk]:
        del route
        return cast(AsyncIterator[SpeechChunk], source)

    stream = cast(
        AsyncGenerator[SpeechChunk, None],
        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
    )
    try:
        with pytest.raises(RuntimeError, match="synthetic __aiter__ failure"):
            await asyncio.wait_for(anext(stream), WAIT_SECONDS)
    finally:
        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)

    assert source.close_count == 1
    assert events == ["close:source"]
    _assert_one_terminal_pair(budget, attempts)


@pytest.mark.asyncio
async def test_distinct_iterator_and_source_close_in_owner_order_before_final_exposure() -> None:
    budget, attempts, runner = _runtime()
    template = _tts_template()
    events: list[str] = []
    iterator = _CloseCheckedIterator(
        (
            SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"pcm", final=False),
            SpeechChunk(request_id=template.request_id, sequence=1, pcm=b"", final=True),
        ),
        budget,
        attempts,
        events,
    )
    source = _DistinctSource(iterator, budget, attempts, events)

    def invoke(
        route: RouteAuthorization,
        _consumption: RouteConsumption,
    ) -> AsyncIterator[SpeechChunk]:
        iterator.bind_sent_pair(route.budget_reservation_id, route.attempt_id)
        return cast(AsyncIterator[SpeechChunk], source)

    stream = cast(
        AsyncGenerator[SpeechChunk, None],
        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
    )
    try:
        payload = await asyncio.wait_for(anext(stream), WAIT_SECONDS)
        assert payload.pcm == b"pcm" and events == []
        final = await asyncio.wait_for(anext(stream), WAIT_SECONDS)
        assert final.final and final.pcm == b""
        assert events == ["close:iterator", "close:source"]
        _assert_one_terminal_pair(budget, attempts)
        with pytest.raises(StopAsyncIteration):
            await asyncio.wait_for(anext(stream), WAIT_SECONDS)
    finally:
        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)

    assert iterator.close_count == 1
    assert source.close_count == 1


@pytest.mark.asyncio
async def test_iterator_without_aclose_is_legal_and_preserves_accounting() -> None:
    budget, attempts, runner = _runtime()
    template = _tts_template()
    source = _NoCloseIterator(
        (
            SpeechChunk(request_id=template.request_id, sequence=0, pcm=b"pcm", final=False),
            SpeechChunk(request_id=template.request_id, sequence=1, pcm=b"", final=True),
        ),
        budget,
    )

    def invoke(
        route: RouteAuthorization,
        _consumption: RouteConsumption,
    ) -> AsyncIterator[SpeechChunk]:
        source.bind_sent_pair(route.budget_reservation_id, route.attempt_id)
        return source

    stream = cast(
        AsyncGenerator[SpeechChunk, None],
        runner.stream(template, RetryPolicy(max_attempts=1, base_delay_ms=0), invoke),
    )
    try:
        chunks = await asyncio.wait_for(_collect(stream), WAIT_SECONDS)
    finally:
        await asyncio.wait_for(stream.aclose(), WAIT_SECONDS)

    assert [chunk.pcm for chunk in chunks] == [b"pcm", b""]
    assert chunks[-1].final
    _assert_one_terminal_pair(budget, attempts)
