from __future__ import annotations

import asyncio
import inspect
from types import SimpleNamespace
from typing import Any

import pytest
from tuntun_core.bootstrap.container import Task1IdentityRuntimeSupervisor
from tuntun_core.services.identity.subject_revocation_processor import POST_COMMIT_FAMILIES


class Worker:
    available = True

    def __init__(self, events: list[str], name: str) -> None:
        self.events, self.name = events, name
        self.running = asyncio.Event()
        self.finished = asyncio.Event()

    async def recover_and_drain_before_ready(self) -> None:
        self.events.append(f"{self.name}:drain")

    async def run_periodically(self, stop: asyncio.Event, on_error: Any) -> None:
        self.running.set()
        try:
            await stop.wait()
        finally:
            self.events.append(f"{self.name}:stop")
            self.finished.set()

    async def wait_running(self) -> None:
        await self.running.wait()

    def offer_nowait(self) -> None:
        pass


class Expiry:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.drain_entered = asyncio.Event()
        self.drain_release = asyncio.Event()
        self.drain_release.set()
        self.running = asyncio.Event()
        self.finished = asyncio.Event()
        self.fail = asyncio.Event()
        self.drain_error: BaseException | None = None
        self.exit_immediately = False

    async def drain_before_ready(self) -> None:
        self.events.append("expiry:drain")
        self.drain_entered.set()
        await self.drain_release.wait()
        if self.drain_error is not None:
            raise self.drain_error

    async def run_periodically(self, stop: asyncio.Event) -> None:
        self.running.set()
        try:
            if not self.exit_immediately:
                await self.fail.wait()
                raise RuntimeError("cleanup unavailable")
        finally:
            self.events.append("expiry:stop")
            self.finished.set()


class Factory:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.closed = False
        self.close_entered = asyncio.Event()
        self.close_release = asyncio.Event()
        self.close_release.set()
        self.close_error: BaseException | None = None

    async def aclose(self) -> None:
        self.close_entered.set()
        await self.close_release.wait()
        if not self.closed:
            self.events.append("storage:close")
            self.closed = True
        if self.close_error is not None:
            raise self.close_error


def runtime() -> tuple[Task1IdentityRuntimeSupervisor, Expiry, Any, list[str]]:
    events: list[str] = []
    identity = SimpleNamespace(
        uow_factory=Factory(events),
        revocation_worker=Worker(events, "subject"),
        search_route_revocation_worker=Worker(events, "search"),
        post_commit_revocation_handlers=dict.fromkeys(POST_COMMIT_FAMILIES, object()),
    )
    expiry = Expiry(events)
    supervisor = Task1IdentityRuntimeSupervisor(identity, prepared_mutations=expiry)
    return supervisor, expiry, identity, events


@pytest.mark.asyncio
async def test_expiry_drains_before_readiness_and_stops_before_storage_closes() -> None:
    supervisor, expiry, identity, events = runtime()
    expiry.drain_release.clear()
    starting = asyncio.create_task(supervisor.start())
    await expiry.drain_entered.wait()
    with pytest.raises(RuntimeError, match="runtime_unhealthy"):
        supervisor.require_ready()
    assert not identity.revocation_worker.running.is_set()
    expiry.drain_release.set()
    await starting
    supervisor.require_ready()
    assert expiry.running.is_set()
    assert events[:3] == ["expiry:drain", "subject:drain", "search:drain"]
    await supervisor.stop()
    assert expiry.finished.is_set()
    assert identity.revocation_worker.finished.is_set()
    assert identity.search_route_revocation_worker.finished.is_set()
    assert events[-1] == "storage:close"
    with pytest.raises(RuntimeError, match="runtime_unhealthy"):
        supervisor.require_ready()


@pytest.mark.asyncio
async def test_expiry_failure_withdraws_runtime_readiness() -> None:
    supervisor, expiry, _identity, _events = runtime()
    await supervisor.start()
    expiry.fail.set()
    await expiry.finished.wait()
    with pytest.raises(RuntimeError, match="runtime_unhealthy"):
        supervisor.require_ready()
    await supervisor.stop()


@pytest.mark.asyncio
async def test_expiry_drain_failure_never_starts_workers() -> None:
    supervisor, expiry, identity, events = runtime()
    expiry.drain_error = RuntimeError("prepared_mutation_expiry_conflict")
    with pytest.raises(RuntimeError, match="prepared_mutation_expiry_conflict"):
        await supervisor.start()
    assert not identity.revocation_worker.running.is_set()
    assert not expiry.running.is_set()
    assert events == ["expiry:drain", "storage:close"]


@pytest.mark.asyncio
async def test_expiry_immediate_exit_fails_start_and_awaits_all_workers() -> None:
    supervisor, expiry, identity, events = runtime()
    expiry.exit_immediately = True
    with pytest.raises(RuntimeError, match="runtime_unhealthy"):
        await supervisor.start()
    assert expiry.finished.is_set()
    assert identity.revocation_worker.finished.is_set()
    assert identity.search_route_revocation_worker.finished.is_set()
    assert events[-1] == "storage:close"


@pytest.mark.asyncio
async def test_cancel_during_expiry_drain_preserves_cancellation_and_closes_storage() -> None:
    supervisor, expiry, identity, _events = runtime()
    expiry.drain_release.clear()
    starting = asyncio.create_task(supervisor.start())
    await expiry.drain_entered.wait()
    starting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await starting
    assert identity.uow_factory.closed


@pytest.mark.asyncio
async def test_second_start_cannot_replace_registry_during_expiry_drain() -> None:
    supervisor, expiry, _identity, _events = runtime()
    expiry.drain_release.clear()
    starting = asyncio.create_task(supervisor.start())
    await expiry.drain_entered.wait()
    try:
        with pytest.raises(RuntimeError, match="already_started"):
            await asyncio.wait_for(supervisor.start(), timeout=0.1)
    finally:
        starting.cancel()
        await asyncio.gather(starting, return_exceptions=True)


@pytest.mark.asyncio
async def test_stop_cancels_inflight_expiry_drain_before_storage_close() -> None:
    supervisor, expiry, identity, _events = runtime()
    expiry.drain_release.clear()
    starting = asyncio.create_task(supervisor.start())
    await expiry.drain_entered.wait()
    try:
        await supervisor.stop()
        assert starting.done()
        with pytest.raises(asyncio.CancelledError):
            await starting
        assert identity.uow_factory.closed
        assert not expiry.running.is_set()
    finally:
        starting.cancel()
        await asyncio.gather(starting, return_exceptions=True)


@pytest.mark.asyncio
async def test_repeated_start_cancellation_cannot_abandon_storage_cleanup() -> None:
    supervisor, expiry, identity, _events = runtime()
    expiry.drain_release.clear()
    identity.uow_factory.close_release.clear()
    starting = asyncio.create_task(supervisor.start())
    await expiry.drain_entered.wait()
    starting.cancel()
    await identity.uow_factory.close_entered.wait()
    starting.cancel()
    await asyncio.sleep(0)
    identity.uow_factory.close_release.set()
    with pytest.raises(asyncio.CancelledError):
        await starting
    assert identity.uow_factory.closed
    assert not expiry.running.is_set()


@pytest.mark.asyncio
async def test_task_creation_failure_closes_unowned_expiry_coroutine(monkeypatch) -> None:
    supervisor, expiry, identity, _events = runtime()
    original = asyncio.create_task
    rejected: list[Any] = []

    def create(coroutine, *args, **kwargs):
        if getattr(coroutine, "cr_code", None) is Expiry.run_periodically.__code__:
            rejected.append(coroutine)
            raise RuntimeError("cannot start expiry worker")
        return original(coroutine, *args, **kwargs)

    monkeypatch.setattr(asyncio, "create_task", create)
    with pytest.raises(RuntimeError, match="cannot start expiry worker"):
        await supervisor.start()
    assert len(rejected) == 1
    assert inspect.getcoroutinestate(rejected[0]) == inspect.CORO_CLOSED
    assert not expiry.running.is_set()
    assert identity.revocation_worker.finished.is_set()
    assert identity.uow_factory.closed


@pytest.mark.asyncio
@pytest.mark.parametrize("repeat_cancel", [False, True])
async def test_start_cancellation_remains_primary_when_storage_cleanup_fails(
    repeat_cancel: bool,
) -> None:
    supervisor, expiry, identity, _events = runtime()
    expiry.drain_release.clear()
    identity.uow_factory.close_release.clear()
    identity.uow_factory.close_error = RuntimeError("private cleanup detail")
    starting = asyncio.create_task(supervisor.start())
    await expiry.drain_entered.wait()
    starting.cancel()
    await identity.uow_factory.close_entered.wait()
    if repeat_cancel:
        starting.cancel()
        await asyncio.sleep(0)
    identity.uow_factory.close_release.set()
    with pytest.raises(asyncio.CancelledError) as caught:
        await starting
    assert identity.uow_factory.closed
    assert caught.value.__notes__ == ["identity_cleanup_failed"]
    assert "private cleanup detail" not in str(caught.value.__notes__)


@pytest.mark.asyncio
async def test_stop_cancellation_remains_primary_when_storage_cleanup_fails() -> None:
    supervisor, expiry, identity, _events = runtime()
    await supervisor.start()
    identity.uow_factory.close_release.clear()
    identity.uow_factory.close_error = RuntimeError("private cleanup detail")
    stopping = asyncio.create_task(supervisor.stop())
    await identity.uow_factory.close_entered.wait()
    stopping.cancel()
    await asyncio.sleep(0)
    stopping.cancel()
    await asyncio.sleep(0)
    identity.uow_factory.close_release.set()
    with pytest.raises(asyncio.CancelledError) as caught:
        await stopping
    assert expiry.finished.is_set()
    assert identity.uow_factory.closed
    assert caught.value.__notes__ == ["identity_cleanup_failed"]


@pytest.mark.asyncio
async def test_staged_expiry_stop_awaits_worker_and_preserves_identity_and_storage() -> None:
    supervisor, expiry, identity, events = runtime()
    await supervisor.start()
    try:
        await supervisor.stop_prepared_mutations()
        assert expiry.finished.is_set()
        assert not identity.revocation_worker.finished.is_set()
        assert not identity.search_route_revocation_worker.finished.is_set()
        assert not identity.uow_factory.closed
        with pytest.raises(RuntimeError, match="runtime_unhealthy"):
            supervisor.require_ready()
    finally:
        await supervisor.stop()
    assert events[-1] == "storage:close"
