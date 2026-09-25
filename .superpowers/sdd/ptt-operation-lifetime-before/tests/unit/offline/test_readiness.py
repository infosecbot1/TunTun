from __future__ import annotations

import asyncio
import math
import threading
from collections import deque
from dataclasses import FrozenInstanceError, fields, replace
from datetime import UTC, datetime, timedelta
from typing import cast

import pytest
from tuntun_core.offline import readiness as readiness_module
from tuntun_core.offline.local_asr import LocalAsrHypothesis, LocalAsrRecognizer
from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle, OfflineAsrStatusSnapshot

NOW = datetime(2026, 9, 21, 8, 0, tzinfo=UTC)
WAIT_SECONDS = 1.0


class _Clock:
    def __init__(self) -> None:
        self.wall: object = NOW
        self.tick: object = 0.0
        self._lock = threading.Lock()

    def now(self) -> datetime:
        with self._lock:
            return cast(datetime, self.wall)

    def monotonic(self) -> float:
        with self._lock:
            return cast(float, self.tick)

    def advance(self, seconds: float) -> None:
        with self._lock:
            assert type(self.wall) is datetime
            assert type(self.tick) in {float, int}
            self.wall += timedelta(seconds=seconds)
            self.tick = float(self.tick) + seconds

    def set_wall(self, value: object) -> None:
        with self._lock:
            self.wall = value

    def set_monotonic(self, value: object) -> None:
        with self._lock:
            self.tick = value


class _Registry:
    def __init__(self, probe: _ProbeScript) -> None:
        self.probe = probe

    def require_activated(self, model_id: str, purpose: str) -> object:
        del model_id, purpose
        raise AssertionError("readiness tests replace inspect_readiness before activation")


def _decoder(model: object, audio: memoryview) -> LocalAsrHypothesis:
    del model, audio
    raise AssertionError("readiness must not decode")


class _Invocation:
    def __init__(self, loop: asyncio.AbstractEventLoop, result: bool | BaseException) -> None:
        self._loop = loop
        self.result = result
        self.entered = asyncio.Event()
        self.returned = asyncio.Event()
        self.release = threading.Event()

    def signal_entered(self) -> None:
        self._loop.call_soon_threadsafe(self.entered.set)

    def signal_returned(self) -> None:
        self._loop.call_soon_threadsafe(self.returned.set)


class _ProbeScript:
    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop
        self._pending: deque[_Invocation] = deque()
        self._lock = threading.Lock()
        self.calls = 0
        self.active = 0
        self.max_active = 0
        self.thread_ids: list[int] = []

    def queue(self, result: bool | BaseException = True) -> _Invocation:
        invocation = _Invocation(self._loop, result)
        with self._lock:
            self._pending.append(invocation)
        return invocation

    def inspect(self) -> bool:
        with pytest.raises(RuntimeError):
            asyncio.get_running_loop()
        with self._lock:
            if not self._pending:
                raise AssertionError("unexpected readiness inspection")
            invocation = self._pending.popleft()
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.thread_ids.append(threading.get_ident())
        invocation.signal_entered()
        try:
            if not invocation.release.wait(WAIT_SECONDS):
                raise AssertionError("readiness inspection was not released")
            if isinstance(invocation.result, BaseException):
                raise invocation.result
            return invocation.result
        finally:
            with self._lock:
                self.active -= 1
            invocation.signal_returned()


def _recognizer(probe: _ProbeScript) -> LocalAsrRecognizer:
    return LocalAsrRecognizer(_Registry(probe), _decoder)


@pytest.fixture
def inspect_from_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    def inspect(recognizer: LocalAsrRecognizer) -> bool:
        registry = cast(_Registry, recognizer._registry)
        return registry.probe.inspect()

    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", inspect, raising=False)


async def _wait(event: asyncio.Event) -> None:
    await asyncio.wait_for(event.wait(), timeout=WAIT_SECONDS)


async def _wait_for_state(
    source: OfflineAsrStatusLifecycle,
    expected: str,
) -> OfflineAsrStatusSnapshot:
    async with asyncio.timeout(WAIT_SECONDS):
        while True:
            snapshot = source.snapshot()
            if snapshot.state == expected:
                return snapshot
            await asyncio.sleep(0)


def _release(*invocations: _Invocation) -> None:
    for invocation in invocations:
        invocation.release.set()


def test_unbound_and_unsupported_observations_are_current_negative_tokens() -> None:
    clock = _Clock()
    source = OfflineAsrStatusLifecycle(clock)

    unbound = source.snapshot()
    assert unbound.state == "not_configured"
    assert unbound.asr_observed_at == NOW
    assert repr(unbound) == (
        "OfflineAsrStatusSnapshot(state='not_configured', "
        "asr_observed_at=datetime.datetime(2026, 9, 21, 8, 0, tzinfo=datetime.timezone.utc))"
    )
    assert tuple(item.name for item in fields(unbound) if not item.name.startswith("_")) == (
        "state",
        "asr_observed_at",
    )
    source.revalidate(unbound)

    source.bind(object())

    with pytest.raises((PermissionError, RuntimeError)):
        source.revalidate(unbound)
    unsupported = source.snapshot()
    assert unsupported.state == "unverified"
    assert unsupported.asr_observed_at == NOW
    source.revalidate(unsupported)


@pytest.mark.asyncio
async def test_started_unsupported_binding_stays_unverified_without_calling_it() -> None:
    class Unsupported:
        def inspect_readiness(self) -> bool:
            raise AssertionError("arbitrary recognizer inspection must not be called")

    source = OfflineAsrStatusLifecycle(_Clock())
    source.bind(Unsupported())
    await source.start()
    try:
        await asyncio.sleep(0)
        unsupported = source.snapshot()
        assert unsupported.state == "unverified"
        source.revalidate(unsupported)
    finally:
        await source.stop()


@pytest.mark.asyncio
async def test_exact_recognizer_false_result_publishes_unverified(
    inspect_from_registry: None,
) -> None:
    loop = asyncio.get_running_loop()
    probe = _ProbeScript(loop)
    invocation = probe.queue(False)
    source = OfflineAsrStatusLifecycle(_Clock())
    source.bind(_recognizer(probe))
    await source.start()
    try:
        await _wait(invocation.entered)
        invocation.release.set()
        await _wait(invocation.returned)
        await asyncio.sleep(0)
        unsupported = await _wait_for_state(source, "unverified")
        source.revalidate(unsupported)
    finally:
        invocation.release.set()
        await source.stop()


@pytest.mark.asyncio
async def test_prestart_binding_runs_one_owned_thread_and_publishes_ready(
    inspect_from_registry: None,
) -> None:
    loop = asyncio.get_running_loop()
    probe = _ProbeScript(loop)
    invocation = probe.queue()
    source = OfflineAsrStatusLifecycle(_Clock())
    source.bind(_recognizer(probe))

    assert source.snapshot().state == "unverified"
    await source.start()
    try:
        await _wait(invocation.entered)
        assert source.snapshot().state == "checking"
        assert probe.thread_ids[0] != threading.get_ident()
        invocation.release.set()
        await _wait(invocation.returned)
        ready = await _wait_for_state(source, "ready")
        source.revalidate(ready)
        assert probe.calls == 1
        assert probe.max_active == 1
        assert probe.thread_ids[0] != threading.get_ident()
    finally:
        invocation.release.set()
        await source.stop()


@pytest.mark.asyncio
async def test_late_binding_signals_existing_worker_without_starting_from_bind(
    inspect_from_registry: None,
) -> None:
    loop = asyncio.get_running_loop()
    probe = _ProbeScript(loop)
    invocation = probe.queue()
    source = OfflineAsrStatusLifecycle(_Clock())
    await source.start()
    try:
        assert source.snapshot().state == "not_configured"
        source.bind(_recognizer(probe))
        assert source.snapshot().state == "unverified"
        assert not invocation.entered.is_set()
        await _wait(invocation.entered)
        assert source.snapshot().state == "checking"
        invocation.release.set()
        await _wait_for_state(source, "ready")
    finally:
        invocation.release.set()
        await source.stop()


@pytest.mark.asyncio
async def test_refresh_publishes_checking_then_failure_and_never_runs_concurrently(
    monkeypatch: pytest.MonkeyPatch,
    inspect_from_registry: None,
) -> None:
    assert readiness_module._REFRESH_SECONDS == 240.0
    monkeypatch.setattr(readiness_module, "_REFRESH_SECONDS", 0.01)
    loop = asyncio.get_running_loop()
    probe = _ProbeScript(loop)
    first = probe.queue()
    refresh = probe.queue(RuntimeError("private native failure"))
    source = OfflineAsrStatusLifecycle(_Clock())
    source.bind(_recognizer(probe))
    await source.start()
    try:
        await _wait(first.entered)
        first.release.set()
        await _wait_for_state(source, "ready")
        await _wait(refresh.entered)
        assert source.snapshot().state == "checking"
        assert probe.max_active == 1
        refresh.release.set()
        failed = await _wait_for_state(source, "unavailable")
        source.revalidate(failed)
        assert probe.calls == 2
    finally:
        _release(first, refresh)
        await source.stop()


@pytest.mark.asyncio
async def test_every_completed_failure_retries_at_the_same_240_second_interval(
    monkeypatch: pytest.MonkeyPatch,
    inspect_from_registry: None,
) -> None:
    monkeypatch.setattr(readiness_module, "_REFRESH_SECONDS", 0.01)
    loop = asyncio.get_running_loop()
    probe = _ProbeScript(loop)
    first = probe.queue(RuntimeError("first"))
    retry = probe.queue()
    source = OfflineAsrStatusLifecycle(_Clock())
    source.bind(_recognizer(probe))
    await source.start()
    try:
        await _wait(first.entered)
        first.release.set()
        await _wait_for_state(source, "unavailable")
        await _wait(retry.entered)
        assert source.snapshot().state == "checking"
        retry.release.set()
        await _wait_for_state(source, "ready")
    finally:
        _release(first, retry)
        await source.stop()


@pytest.mark.asyncio
async def test_rebind_during_probe_suppresses_late_result_and_checks_new_generation(
    inspect_from_registry: None,
) -> None:
    loop = asyncio.get_running_loop()
    old_probe = _ProbeScript(loop)
    new_probe = _ProbeScript(loop)
    old = old_probe.queue()
    new = new_probe.queue()
    source = OfflineAsrStatusLifecycle(_Clock())
    old_recognizer = _recognizer(old_probe)
    new_recognizer = _recognizer(new_probe)
    source.bind(old_recognizer)
    await source.start()
    try:
        await _wait(old.entered)
        old_checking = source.snapshot()

        source.bind(new_recognizer)
        rebound = source.snapshot()
        assert rebound.state == "unverified"
        with pytest.raises((PermissionError, RuntimeError)):
            source.revalidate(old_checking)
        assert not new.entered.is_set()

        old.release.set()
        await _wait(old.returned)
        await _wait(new.entered)
        assert source.snapshot().state == "checking"
        assert old_probe.active == 0
        new.release.set()
        await _wait_for_state(source, "ready")
        assert old_probe.calls == new_probe.calls == 1
    finally:
        _release(old, new)
        await source.stop()


@pytest.mark.asyncio
async def test_ready_expires_at_300_seconds_and_current_stale_token_revalidates(
    inspect_from_registry: None,
) -> None:
    loop = asyncio.get_running_loop()
    clock = _Clock()
    probe = _ProbeScript(loop)
    invocation = probe.queue()
    source = OfflineAsrStatusLifecycle(clock)
    source.bind(_recognizer(probe))
    await source.start()
    try:
        await _wait(invocation.entered)
        invocation.release.set()
        ready = await _wait_for_state(source, "ready")
        assert ready.asr_observed_at == NOW

        clock.advance(299.999)
        source.revalidate(ready)
        assert source.snapshot().state == "ready"

        clock.advance(0.001)
        with pytest.raises((PermissionError, RuntimeError)):
            source.revalidate(ready)
        stale = source.snapshot()
        assert stale.state == "stale"
        assert stale.asr_observed_at == ready.asr_observed_at
        source.revalidate(stale)
    finally:
        invocation.release.set()
        await source.stop()


def test_foreign_equal_looking_tampered_and_replaced_tokens_are_rejected() -> None:
    first = OfflineAsrStatusLifecycle(_Clock())
    second = OfflineAsrStatusLifecycle(_Clock())
    token = first.snapshot()

    with pytest.raises((PermissionError, RuntimeError)):
        second.revalidate(token)

    equal_looking = replace(token)
    assert equal_looking.state == token.state
    assert equal_looking.asr_observed_at == token.asr_observed_at
    with pytest.raises((PermissionError, RuntimeError)):
        first.revalidate(equal_looking)

    tampered = replace(token, state="ready")
    with pytest.raises((PermissionError, RuntimeError)):
        first.revalidate(tampered)

    with pytest.raises(FrozenInstanceError):
        token.state = "ready"  # type: ignore[misc]

    first.bind(object())
    with pytest.raises((PermissionError, RuntimeError)):
        first.revalidate(token)


@pytest.mark.asyncio
async def test_duplicate_start_fails_and_stop_before_start_is_idempotent() -> None:
    running = OfflineAsrStatusLifecycle(_Clock())
    await running.start()
    try:
        with pytest.raises(RuntimeError, match="offline_asr_status_already_started"):
            await running.start()
    finally:
        await running.stop()

    source = OfflineAsrStatusLifecycle(_Clock())
    await source.stop()
    stopped = source.snapshot()
    assert stopped.state == "stopped"
    source.revalidate(stopped)
    await source.stop()
    source.revalidate(stopped)
    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
        source.bind(None)
    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
        await source.start()


@pytest.mark.asyncio
async def test_stop_publishes_stopped_then_drains_probe_through_repeated_cancellation(
    inspect_from_registry: None,
) -> None:
    loop = asyncio.get_running_loop()
    probe = _ProbeScript(loop)
    invocation = probe.queue()
    source = OfflineAsrStatusLifecycle(_Clock())
    source.bind(_recognizer(probe))
    await source.start()
    await _wait(invocation.entered)

    stop_task = asyncio.create_task(source.stop())
    try:
        stopped = await _wait_for_state(source, "stopped")
        source.revalidate(stopped)
        assert not stop_task.done()
        stop_task.cancel()
        stop_task.cancel()
        await asyncio.sleep(0)
        assert not stop_task.done()
        assert probe.active == 1
    finally:
        invocation.release.set()

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(stop_task, timeout=WAIT_SECONDS)
    assert probe.active == 0
    stopped = source.snapshot()
    assert stopped.state == "stopped"
    source.revalidate(stopped)
    await source.stop()


@pytest.mark.asyncio
async def test_drain_propagates_caller_cancellation_at_owned_completion_boundary() -> None:
    release = asyncio.Event()

    async def owned() -> None:
        await release.wait()

    owned_task = asyncio.create_task(owned())
    drain_task: asyncio.Task[None] | None = None

    def cancel_drain_when_owned_completes(_task: asyncio.Task[None]) -> None:
        assert drain_task is not None
        drain_task.cancel()

    owned_task.add_done_callback(cancel_drain_when_owned_completes)
    drain_task = asyncio.create_task(readiness_module._drain_owned_task(owned_task))
    await asyncio.sleep(0)
    release.set()

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(drain_task, timeout=WAIT_SECONDS)
    assert owned_task.done()
    assert not owned_task.cancelled()
    assert owned_task.exception() is None


@pytest.mark.asyncio
async def test_stop_does_not_sample_invalid_clock_before_draining_owned_probe(
    inspect_from_registry: None,
) -> None:
    loop = asyncio.get_running_loop()
    clock = _Clock()
    probe = _ProbeScript(loop)
    invocation = probe.queue()
    source = OfflineAsrStatusLifecycle(clock)
    source.bind(_recognizer(probe))
    await source.start()
    await _wait(invocation.entered)

    clock.set_monotonic(float("nan"))
    stop_task = asyncio.create_task(source.stop())
    try:
        await asyncio.sleep(0)
        assert not stop_task.done()
        assert probe.active == 1
    finally:
        invocation.release.set()

    await asyncio.wait_for(stop_task, timeout=WAIT_SECONDS)
    assert probe.active == 0
    clock.set_monotonic(0.0)
    stopped = source.snapshot()
    assert stopped.state == "stopped"
    source.revalidate(stopped)


@pytest.mark.asyncio
async def test_started_source_rejects_cross_thread_and_cross_loop_bind() -> None:
    source = OfflineAsrStatusLifecycle(_Clock())
    await source.start()
    errors: list[BaseException] = []

    def other_loop() -> None:
        async def invoke() -> None:
            try:
                source.bind(object())
            except BaseException as error:
                errors.append(error)

        asyncio.run(invoke())

    thread = threading.Thread(target=other_loop, name="foreign-offline-status-loop")
    thread.start()
    thread.join(WAIT_SECONDS)
    try:
        assert not thread.is_alive()
        assert len(errors) == 1
        assert isinstance(errors[0], RuntimeError)
        assert "offline_asr_status_loop_mismatch" in str(errors[0])
        assert source.snapshot().state == "not_configured"
    finally:
        await source.stop()


@pytest.mark.asyncio
async def test_clock_rollback_and_nonfinite_values_fail_closed(
    inspect_from_registry: None,
) -> None:
    loop = asyncio.get_running_loop()
    clock = _Clock()
    probe = _ProbeScript(loop)
    invocation = probe.queue()
    source = OfflineAsrStatusLifecycle(clock)
    source.bind(_recognizer(probe))
    await source.start()
    try:
        await _wait(invocation.entered)
        invocation.release.set()
        ready = await _wait_for_state(source, "ready")

        clock.set_wall(NOW - timedelta(seconds=1))
        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
            source.revalidate(ready)
        clock.set_wall(NOW)

        clock.set_monotonic(-1.0)
        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
            source.snapshot()
        clock.set_monotonic(float("nan"))
        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
            source.snapshot()
        clock.set_monotonic(float("inf"))
        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
            source.snapshot()
        assert math.isinf(cast(float, clock.tick))

        clock.set_monotonic(0.0)
        clock.set_wall(datetime(2026, 9, 21, 8, 0))
        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
            source.snapshot()
        clock.set_wall("not-a-time")
        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
            source.snapshot()
    finally:
        clock.set_wall(NOW)
        clock.set_monotonic(0.0)
        invocation.release.set()
        await source.stop()
