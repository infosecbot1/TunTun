from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import TracebackType

import pytest
from tuntun_core.services.auth.prepared_expiry import ExpiredPreparedMutationReconciler

NOW = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)


class Repository:
    def __init__(self, results: list[int], events: list[str]) -> None:
        self._results = results
        self.events = events
        self.calls: list[tuple[datetime, int]] = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.release.set()

    async def expire_stale_in_uow(self, *, now: datetime, limit: int) -> int:
        self.events.append("repository")
        self.calls.append((now, limit))
        self.entered.set()
        await self.release.wait()
        return self._results.pop(0)


class UnitOfWork:
    def __init__(self, repository: Repository, events: list[str]) -> None:
        self.prepared_mutations = repository
        self.events = events
        self.commits = 0

    async def commit(self) -> None:
        self.events.append("commit")
        self.commits += 1


class Context:
    def __init__(self, uow: UnitOfWork, events: list[str]) -> None:
        self._uow = uow
        self._events = events

    async def __aenter__(self) -> UnitOfWork:
        self._events.append("enter")
        return self._uow

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        self._events.append("exit")
        return False


class Factory:
    def __init__(self, repository: Repository, events: list[str]) -> None:
        self.uow = UnitOfWork(repository, events)
        self._events = events
        self.calls = 0
        self.closed = False

    def __call__(self) -> Context:
        self.calls += 1
        return Context(self.uow, self._events)

    async def aclose(self) -> None:
        self.closed = True


class Clock:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    def now(self) -> datetime:
        self._events.append("clock")
        return NOW


def _reconciler(
    results: list[int],
    *,
    batch_size: int = 2,
    interval_seconds: float = 0.001,
) -> tuple[ExpiredPreparedMutationReconciler, Repository, Factory, list[str]]:
    events: list[str] = []
    repository = Repository(results, events)
    factory = Factory(repository, events)
    return (
        ExpiredPreparedMutationReconciler(
            factory,
            Clock(events),
            batch_size=batch_size,
            interval_seconds=interval_seconds,
        ),
        repository,
        factory,
        events,
    )


@pytest.mark.asyncio
async def test_reconcile_samples_trusted_time_after_uow_acquisition_and_commits() -> None:
    service, repository, factory, events = _reconciler([1])

    assert await service.reconcile_batch() == 1

    assert events == ["enter", "clock", "repository", "commit", "exit"]
    assert repository.calls == [(NOW, 2)]
    assert factory.uow.commits == 1
    assert not factory.closed


@pytest.mark.asyncio
async def test_drain_reconciles_full_batches_until_first_partial_batch() -> None:
    service, repository, factory, _events = _reconciler([2, 2, 1])

    await service.drain_before_ready()

    assert repository.calls == [(NOW, 2), (NOW, 2), (NOW, 2)]
    assert factory.uow.commits == 3


@pytest.mark.asyncio
async def test_periodic_stop_interrupts_interval_wait() -> None:
    service, repository, _factory, _events = _reconciler([0], interval_seconds=60.0)
    stop = asyncio.Event()
    running = asyncio.create_task(service.run_periodically(stop))
    await repository.entered.wait()

    stop.set()
    await asyncio.wait_for(running, timeout=0.2)

    assert repository.calls == [(NOW, 2)]


@pytest.mark.asyncio
async def test_periodic_cancellation_propagates_from_reconciliation() -> None:
    service, repository, _factory, _events = _reconciler([0])
    repository.release.clear()
    running = asyncio.create_task(service.run_periodically(asyncio.Event()))
    await repository.entered.wait()

    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running


@pytest.mark.parametrize("batch_size", (True, 0, 1001, 1.0, "1"))
def test_constructor_rejects_invalid_batch_bounds(batch_size: object) -> None:
    with pytest.raises(ValueError, match="prepared_expiry_batch_size_invalid"):
        ExpiredPreparedMutationReconciler(object(), object(), batch_size=batch_size)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "interval_seconds",
    (True, 0.0, 0.0009, 60.001, float("nan"), float("inf"), "1"),
)
def test_constructor_rejects_invalid_interval_bounds(interval_seconds: object) -> None:
    with pytest.raises(ValueError, match="prepared_expiry_interval_invalid"):
        ExpiredPreparedMutationReconciler(  # type: ignore[arg-type]
            object(), object(), interval_seconds=interval_seconds
        )
