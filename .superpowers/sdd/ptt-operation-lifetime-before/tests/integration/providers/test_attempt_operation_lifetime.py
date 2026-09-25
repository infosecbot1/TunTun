from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.providers.attempts import (
    AttemptRunner,
    RetryPolicy,
    TransientProviderError,
)
from tuntun_testing.fake_clock import FakeClock
from tuntun_testing.fake_providers import (
    RecordingBudget,
    RecordingRouteAuthorizer,
    RecordingTurnAttempts,
)

from tests.integration.providers.test_attempt_runner import (
    _BlockingSettlementBudget,
    _reasoning_template,
    _tts_template,
)
from tests.integration.providers.test_attempt_stream_cleanup import _ReadFailureSource
from tests.integration.providers.test_output_pipeline import output_pipeline_case
from tests.integration.providers.test_output_stream_cleanup import _retain_actual_streams


@pytest.mark.asyncio
async def test_drain_covers_preauthorization_and_ends_before_caller() -> None:
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = RecordingBudget(clock)
    tracker = PrivacyOperationTracker(None)
    template = _reasoning_template()
    binding = tracker.admit_turn(
        household_id=template.household_id, turn_id=template.turn_id, permit=None
    )
    entered, release, returned, caller_release = (asyncio.Event() for _ in range(4))

    async def preauthorize(_template):
        entered.set()
        await release.wait()

    async def invoke(_route, _consumption):
        return "ok"

    runner = AttemptRunner(
        RecordingRouteAuthorizer(clock),
        budget,
        RecordingTurnAttempts(budget),
        clock,
        pre_reservation_authorizer=preauthorize,
        operations=tracker,
    )

    async def caller():
        assert await runner.run(template, RetryPolicy(1, 0), invoke) == "ok"
        returned.set()
        await caller_release.wait()

    task = asyncio.create_task(caller())
    try:
        await asyncio.wait_for(entered.wait(), 1)
        drain = tracker.seal_turn(binding)
        assert budget.reservation_ids == []
        with pytest.raises(RuntimeError, match="operation_pending"):
            drain.require_drained()
        release.set()
        await asyncio.wait_for(returned.wait(), 1)
        drain.require_drained()
        assert not task.done()
    finally:
        release.set()
        caller_release.set()
        await task


def _setup(template, budget_type=RecordingBudget):
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    budget = budget_type(clock)
    tracker = PrivacyOperationTracker(None)
    binding = tracker.admit_turn(
        household_id=template.household_id, turn_id=template.turn_id, permit=None
    )
    runner = AttemptRunner(
        RecordingRouteAuthorizer(clock),
        budget,
        RecordingTurnAttempts(budget),
        clock,
        operations=tracker,
    )
    return runner, budget, tracker, binding


@pytest.mark.asyncio
async def test_repeated_cancellation_holds_terminal_settlement() -> None:
    template = _reasoning_template()
    runner, budget, tracker, binding = _setup(template, _BlockingSettlementBudget)

    async def invoke(_route, _consumption):
        return "ok"

    task = asyncio.create_task(runner.run(template, RetryPolicy(1, 0), invoke))
    await asyncio.wait_for(budget.settle_started.wait(), 1)
    drain = tracker.seal_turn(binding)
    for _ in range(2):
        task.cancel()
        await asyncio.sleep(0)
        with pytest.raises(RuntimeError, match="operation_pending"):
            drain.require_drained()
    budget.allow_settle.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    drain.require_drained()


@pytest.mark.asyncio
async def test_retry_delay_is_covered_and_seal_denies_second_attempt(monkeypatch) -> None:
    template = _reasoning_template()
    runner, budget, tracker, binding = _setup(template)
    entered, release = asyncio.Event(), asyncio.Event()

    async def delay(_policy, _index):
        entered.set()
        await release.wait()

    monkeypatch.setattr(runner, "_delay", delay)

    async def invoke(_route, _consumption):
        raise TransientProviderError(503, "never_sent", "retry")

    task = asyncio.create_task(runner.run(template, RetryPolicy(2, 0), invoke))
    await asyncio.wait_for(entered.wait(), 1)
    drain = tracker.seal_turn(binding)
    with pytest.raises(RuntimeError, match="operation_pending"):
        drain.require_drained()
    release.set()
    with pytest.raises(RuntimeError, match="operation_turn_sealed"):
        await task
    assert len(budget.reservation_ids) == 1
    drain.require_drained()


@pytest.mark.asyncio
@pytest.mark.parametrize("close_kind", ["normal", "failure", "factory_rejection"])
async def test_suspended_stream_migrates_driver_and_closes_after_seal(close_kind) -> None:
    template = _tts_template()
    runner, budget, tracker, binding = _setup(template)
    source = _ReadFailureSource(template.request_id, budget)

    def invoke(route, _consumption):
        source.bind(route)
        return source

    stream = runner.stream(template, RetryPolicy(1, 0), invoke)

    async def first_driver():
        return await anext(stream)

    chunk = await asyncio.create_task(first_driver())
    assert chunk.pcm == b"pcm"
    await asyncio.sleep(0)
    drain = tracker.seal_turn(binding)
    with pytest.raises(RuntimeError, match="operation_pending"):
        drain.require_drained()
    loop = asyncio.get_running_loop()
    original_factory = loop.get_task_factory()
    failure = RuntimeError("close rejected")

    async def failing_close():
        raise failure

    def rejecting_factory(_loop, coroutine, **kwargs):
        raise failure

    try:
        if close_kind == "failure":
            source.aclose = failing_close
        elif close_kind == "factory_rejection":
            loop.set_task_factory(rejecting_factory)
        if close_kind == "normal":
            await stream.aclose()
            assert source.closed
            drain.require_drained()
        else:
            with pytest.raises(RuntimeError) as caught:
                await stream.aclose()
            assert caught.value is failure
            with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
                drain.require_drained()
    finally:
        loop.set_task_factory(original_factory)


@pytest.mark.asyncio
async def test_never_started_stream_enters_nothing() -> None:
    template = _tts_template()
    runner, budget, tracker, binding = _setup(template)

    def invoke(_route, _consumption):
        raise AssertionError("must not invoke")

    stream = runner.stream(template, RetryPolicy(1, 0), invoke)
    tracker.seal_turn(binding).require_drained()
    await stream.aclose()
    assert budget.reservation_ids == []


@pytest.mark.asyncio
@pytest.mark.parametrize("exit_point", ["payload", "final", "injected_error"])
async def test_actual_output_pipeline_preserves_original_streams_across_drivers(
    monkeypatch, exit_point
) -> None:
    pipeline, _, response, route, context, budget, attempts = output_pipeline_case.__wrapped__()
    tracker = PrivacyOperationTracker(None)
    binding = tracker.admit_turn(
        household_id=context.household_id, turn_id=context.turn_id, permit=None
    )
    pipeline._attempt_runner._operations = tracker
    runners, sources = _retain_actual_streams(pipeline, monkeypatch)
    outer = pipeline.synthesize(await pipeline.validate(response, route), context)

    async def drive():
        return await anext(outer)

    try:
        assert (await asyncio.create_task(drive())).pcm
        if exit_point == "final":
            assert (await asyncio.create_task(drive())).final
        await asyncio.sleep(0)
        drain = tracker.seal_turn(binding)
        with pytest.raises(RuntimeError, match="operation_pending"):
            drain.require_drained()
        if exit_point == "injected_error":
            error = RuntimeError("consumer failed")
            with pytest.raises(RuntimeError) as caught:
                await outer.athrow(error)
            assert caught.value is error
        else:
            await outer.aclose()
        drain.require_drained()
        assert len(runners) == len(sources) == 1
        assert runners[0].ag_frame is sources[0].ag_frame is None
        assert len(budget.terminal_pairs) == len(attempts.completed) == 1
    finally:
        await outer.aclose()


@pytest.mark.asyncio
async def test_completion_failure_after_proven_source_close_does_not_poison_tracker() -> None:
    template = _tts_template()
    runner, budget, tracker, binding = _setup(template)
    source = _ReadFailureSource(template.request_id, budget)
    failure = RuntimeError("completion failed")

    def complete(*_args):
        raise failure

    runner._turn_attempts.complete_reservation = complete

    def invoke(route, _consumption):
        source.bind(route)
        return source

    stream = runner.stream(template, RetryPolicy(1, 0), invoke)
    await anext(stream)
    drain = tracker.seal_turn(binding)
    with pytest.raises(RuntimeError) as caught:
        await stream.aclose()
    assert caught.value is failure
    assert source.closed
    drain.require_drained()
