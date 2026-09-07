from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass


class WorkQueueFullError(RuntimeError):
    """A non-safety item was rejected instead of blocking an unbounded producer."""


class QueueClosedError(RuntimeError):
    """The lane was closed and retained items were discarded."""


@dataclass(frozen=True, slots=True)
class PriorityLaneSnapshot:
    safety_depth: int
    work_depth: int
    evicted_safety_items: int
    closed: bool


class PriorityLane[Item]:
    """Two bounded lanes where safety always preempts ordinary work."""

    def __init__(self, *, safety_capacity: int, work_capacity: int) -> None:
        self._safety_capacity = _positive_exact_int(safety_capacity, "safety capacity")
        self._work_capacity = _positive_exact_int(work_capacity, "work capacity")
        self._safety: deque[Item] = deque()
        self._work: deque[Item] = deque()
        self._evicted_safety_items = 0
        self._closed = False
        self._condition = asyncio.Condition()

    @property
    def safety_capacity(self) -> int:
        return self._safety_capacity

    @property
    def work_capacity(self) -> int:
        return self._work_capacity

    def snapshot(self) -> PriorityLaneSnapshot:
        return PriorityLaneSnapshot(
            safety_depth=len(self._safety),
            work_depth=len(self._work),
            evicted_safety_items=self._evicted_safety_items,
            closed=self._closed,
        )

    async def put_safety(self, item: Item) -> None:
        async with self._condition:
            self._require_open()
            if len(self._safety) >= self._safety_capacity:
                self._safety.popleft()
                self._evicted_safety_items += 1
            self._safety.append(item)
            self._condition.notify(1)

    async def put_work(self, item: Item) -> None:
        async with self._condition:
            self._require_open()
            if len(self._work) >= self._work_capacity:
                raise WorkQueueFullError("work_queue_full")
            self._work.append(item)
            self._condition.notify(1)

    async def next(self) -> Item:
        async with self._condition:
            while not self._safety and not self._work:
                self._require_open()
                await self._condition.wait()
            if self._safety:
                return self._safety.popleft()
            return self._work.popleft()

    async def close(self) -> None:
        async with self._condition:
            if self._closed:
                return
            self._closed = True
            self._safety.clear()
            self._work.clear()
            self._condition.notify_all()

    def _require_open(self) -> None:
        if self._closed:
            raise QueueClosedError("priority_lane_closed")


def _positive_exact_int(value: int, label: str) -> int:
    if type(value) is not int:
        raise TypeError(f"{label} must be an exact integer")
    if value < 1:
        raise ValueError(f"{label} must be positive")
    return value
