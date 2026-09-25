from __future__ import annotations

import asyncio
import math
from contextlib import AbstractAsyncContextManager, suppress
from datetime import datetime
from typing import Protocol


class PreparedExpiryRepositoryPort(Protocol):
    async def expire_stale_in_uow(self, *, now: datetime, limit: int) -> int: ...


class PreparedExpiryUnitOfWorkPort(Protocol):
    prepared_mutations: PreparedExpiryRepositoryPort

    async def commit(self) -> None: ...


class PreparedExpiryUnitOfWorkFactoryPort(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[PreparedExpiryUnitOfWorkPort]: ...


class PreparedExpiryClockPort(Protocol):
    def now(self) -> datetime: ...


class ExpiredPreparedMutationReconciler:
    def __init__(
        self,
        uow_factory: PreparedExpiryUnitOfWorkFactoryPort,
        clock: PreparedExpiryClockPort,
        *,
        batch_size: int = 100,
        interval_seconds: float = 1.0,
    ) -> None:
        if type(batch_size) is not int or not 1 <= batch_size <= 1000:
            raise ValueError("prepared_expiry_batch_size_invalid")
        if (
            type(interval_seconds) not in {int, float}
            or not math.isfinite(interval_seconds)
            or not 0.001 <= interval_seconds <= 60.0
        ):
            raise ValueError("prepared_expiry_interval_invalid")
        self._uow_factory = uow_factory
        self._clock = clock
        self._batch_size = batch_size
        self._interval_seconds = float(interval_seconds)

    async def reconcile_batch(self) -> int:
        async with self._uow_factory() as uow:
            now = self._clock.now()
            changed = await uow.prepared_mutations.expire_stale_in_uow(
                now=now,
                limit=self._batch_size,
            )
            await uow.commit()
            return changed

    async def drain_before_ready(self) -> None:
        while await self.reconcile_batch() == self._batch_size:
            pass

    async def run_periodically(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            await self.reconcile_batch()
            if stop.is_set():
                return
            with suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=self._interval_seconds)


__all__ = [
    "ExpiredPreparedMutationReconciler",
    "PreparedExpiryClockPort",
    "PreparedExpiryRepositoryPort",
    "PreparedExpiryUnitOfWorkFactoryPort",
    "PreparedExpiryUnitOfWorkPort",
]
