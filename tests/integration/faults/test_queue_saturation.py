from __future__ import annotations

import asyncio

import pytest
from tuntun_core.services.resilience.backpressure import (
    PriorityLane,
    QueueClosedError,
    WorkQueueFullError,
)


@pytest.mark.asyncio
async def test_safety_preempts_a_full_work_queue() -> None:
    lane = PriorityLane[str](safety_capacity=2, work_capacity=3)
    for index in range(lane.work_capacity):
        await lane.put_work(f"stale-{index}")

    await lane.put_safety("privacy")

    assert await lane.next() == "privacy"
    assert [await lane.next() for _ in range(3)] == ["stale-0", "stale-1", "stale-2"]


@pytest.mark.asyncio
async def test_saturated_work_fails_fast_and_newest_safety_replaces_oldest() -> None:
    lane = PriorityLane[str](safety_capacity=2, work_capacity=1)
    await lane.put_work("work")
    with pytest.raises(WorkQueueFullError, match="work_queue_full"):
        await lane.put_work("overflow")

    await lane.put_safety("old-stop")
    await lane.put_safety("new-stop")
    await lane.put_safety("privacy")

    snapshot = lane.snapshot()
    assert snapshot.safety_depth == 2
    assert snapshot.work_depth == 1
    assert snapshot.evicted_safety_items == 1
    assert await lane.next() == "new-stop"
    assert await lane.next() == "privacy"


@pytest.mark.asyncio
async def test_next_waits_without_polling_and_close_discards_retained_work() -> None:
    lane = PriorityLane[object](safety_capacity=1, work_capacity=1)
    assert lane.safety_capacity == 1
    waiter: asyncio.Task[object] = asyncio.create_task(lane.next())
    await asyncio.sleep(0)
    assert not waiter.done()

    await lane.put_work("ready")
    assert await waiter == "ready"

    retained = object()
    await lane.put_work(retained)
    await lane.close()
    await lane.close()
    assert lane.snapshot().closed is True
    assert lane.snapshot().work_depth == 0
    with pytest.raises(QueueClosedError, match="priority_lane_closed"):
        await lane.next()
    with pytest.raises(QueueClosedError, match="priority_lane_closed"):
        await lane.put_safety("stop")


@pytest.mark.parametrize("safety,work", ((0, 1), (1, 0), (True, 1), (1, True)))
def test_priority_lane_requires_exact_positive_bounds(safety: int, work: int) -> None:
    with pytest.raises((TypeError, ValueError)):
        PriorityLane[bytes](safety_capacity=safety, work_capacity=work)
