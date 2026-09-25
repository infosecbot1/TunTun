# owner-offline-readiness incremental review task-2-v3

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/offline/readiness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/offline/readiness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/offline/readiness.py
index e69de29..8892310 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/offline/readiness.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/offline/readiness.py
@@ -0,0 +1,337 @@
+from __future__ import annotations
+
+import asyncio
+import math
+import threading
+from dataclasses import dataclass, field
+from datetime import UTC, datetime
+from typing import Literal
+
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.offline.local_asr import LocalAsrRecognizer
+
+_REFRESH_SECONDS = 240.0
+_VALIDITY_SECONDS = 300.0
+
+type OfflineAsrInitializationState = Literal[
+    "not_configured",
+    "unverified",
+    "checking",
+    "ready",
+    "unavailable",
+    "stale",
+    "stopped",
+]
+
+_STATES = frozenset(
+    {
+        "not_configured",
+        "unverified",
+        "checking",
+        "ready",
+        "unavailable",
+        "stale",
+        "stopped",
+    }
+)
+_EXPIRING_STATES = frozenset({"unverified", "ready", "unavailable"})
+
+
+@dataclass(frozen=True, slots=True, eq=False)
+class OfflineAsrStatusSnapshot:
+    state: OfflineAsrInitializationState
+    asr_observed_at: datetime
+    _source: object = field(default=None, repr=False)
+    _generation: int = field(default=-1, repr=False)
+    _observation: object = field(default=None, repr=False)
+
+    def __post_init__(self) -> None:
+        if type(self.state) is not str or self.state not in _STATES:
+            raise ValueError("offline_asr_status_state_invalid")
+        _require_utc(self.asr_observed_at)
+        if type(self._generation) is not int:
+            raise TypeError("offline_asr_status_provenance_invalid")
+
+
+class OfflineAsrStatusLifecycle:
+    def __init__(self, clock: ClockPort) -> None:
+        self._clock = clock
+        self._lock = threading.RLock()
+        self._source_identity = object()
+        self._generation = 0
+        self._recognizer: object | None = None
+        self._stopped = False
+        self._loop: asyncio.AbstractEventLoop | None = None
+        self._owner_thread_id: int | None = None
+        self._signal: asyncio.Event | None = None
+        self._task: asyncio.Task[None] | None = None
+        self._probe_future: asyncio.Future[bool] | None = None
+        self._last_wall: datetime | None = None
+        self._last_monotonic: float | None = None
+        wall, monotonic = self._read_clock_locked()
+        self._state: OfflineAsrInitializationState = "not_configured"
+        self._asr_observed_at = wall
+        self._observation_monotonic = monotonic
+        self._observation_identity = object()
+        self._snapshot = self._make_snapshot_locked()
+
+    def bind(self, recognizer: object | None) -> None:
+        with self._lock:
+            if self._stopped:
+                raise RuntimeError("offline_asr_status_stopped")
+            self._require_owner_loop_locked()
+            wall, monotonic = self._read_clock_locked()
+            self._generation += 1
+            self._recognizer = recognizer
+            state: OfflineAsrInitializationState
+            state = "not_configured" if recognizer is None else "unverified"
+            self._publish_locked(state, wall=wall, monotonic=monotonic)
+            signal = self._signal
+            if signal is not None:
+                signal.set()
+
+    async def start(self) -> None:
+        loop = asyncio.get_running_loop()
+        with self._lock:
+            if self._stopped:
+                raise RuntimeError("offline_asr_status_stopped")
+            if self._task is not None:
+                raise RuntimeError("offline_asr_status_already_started")
+            self._read_clock_locked()
+            self._loop = loop
+            self._owner_thread_id = threading.get_ident()
+            self._signal = asyncio.Event()
+            self._task = loop.create_task(self._run(), name="offline-asr-status")
+
+    async def stop(self) -> None:
+        with self._lock:
+            if not self._stopped:
+                self._require_owner_loop_locked()
+                self._stopped = True
+                self._generation += 1
+                self._recognizer = None
+                self._publish_locked(
+                    "stopped",
+                    wall=self._asr_observed_at,
+                    monotonic=self._observation_monotonic,
+                )
+                if self._signal is not None:
+                    self._signal.set()
+            task = self._task
+
+        if task is None:
+            return
+        try:
+            await _drain_owned_task(task)
+        finally:
+            with self._lock:
+                if task.done() and self._task is task:
+                    self._task = None
+                    self._signal = None
+                    self._probe_future = None
+
+    def snapshot(self) -> OfflineAsrStatusSnapshot:
+        with self._lock:
+            return self._current_snapshot_locked()
+
+    def revalidate(self, snapshot: OfflineAsrStatusSnapshot) -> None:
+        if type(snapshot) is not OfflineAsrStatusSnapshot:
+            raise PermissionError("offline_asr_status_observation_invalid")
+        with self._lock:
+            current = self._current_snapshot_locked()
+            if (
+                snapshot is not current
+                or snapshot.state != self._state
+                or snapshot.asr_observed_at != self._asr_observed_at
+                or snapshot._source is not self._source_identity
+                or snapshot._generation != self._generation
+                or snapshot._observation is not self._observation_identity
+            ):
+                raise PermissionError("offline_asr_status_observation_invalid")
+
+    async def _run(self) -> None:
+        signal = self._signal
+        if signal is None:
+            raise RuntimeError("offline_asr_status_not_started")
+        while True:
+            with self._lock:
+                if self._stopped:
+                    return
+                signal.clear()
+                generation = self._generation
+                recognizer = self._recognizer
+
+            if recognizer is None:
+                await signal.wait()
+                continue
+
+            if type(recognizer) is not LocalAsrRecognizer:
+                self._publish_worker_state(generation, "unverified")
+                await _wait_for_signal_or_refresh(signal)
+                continue
+
+            if not self._publish_worker_state(generation, "checking"):
+                await _wait_for_signal_or_refresh(signal)
+                continue
+
+            loop = asyncio.get_running_loop()
+            try:
+                future = loop.run_in_executor(None, recognizer.inspect_readiness)
+            except BaseException:
+                self._publish_worker_state(generation, "unavailable")
+                await _wait_for_signal_or_refresh(signal)
+                continue
+
+            with self._lock:
+                self._probe_future = future
+            result: bool | None = None
+            failure = False
+            cancellation: asyncio.CancelledError | None = None
+            while not future.done():
+                try:
+                    result = await asyncio.shield(future)
+                except asyncio.CancelledError as error:
+                    if cancellation is None:
+                        cancellation = error
+                except BaseException:
+                    failure = True
+            if future.done():
+                try:
+                    result = future.result()
+                except BaseException:
+                    failure = True
+            with self._lock:
+                if self._probe_future is future:
+                    self._probe_future = None
+
+            if cancellation is not None:
+                failure = True
+            if failure or type(result) is not bool:
+                self._publish_worker_state(generation, "unavailable")
+            elif result:
+                self._publish_worker_state(generation, "ready")
+            else:
+                self._publish_worker_state(generation, "unverified")
+
+            if cancellation is not None:
+                raise cancellation
+            with self._lock:
+                if self._stopped:
+                    return
+                if generation != self._generation:
+                    continue
+            await _wait_for_signal_or_refresh(signal)
+
+    def _publish_worker_state(
+        self,
+        generation: int,
+        state: OfflineAsrInitializationState,
+    ) -> bool:
+        with self._lock:
+            if self._stopped or generation != self._generation:
+                return False
+            try:
+                wall, monotonic = self._read_clock_locked()
+            except RuntimeError:
+                return False
+            self._publish_locked(state, wall=wall, monotonic=monotonic)
+            return True
+
+    def _require_owner_loop_locked(self) -> None:
+        if self._loop is None:
+            return
+        try:
+            loop = asyncio.get_running_loop()
+        except RuntimeError as error:
+            raise RuntimeError("offline_asr_status_loop_mismatch") from error
+        if loop is not self._loop or threading.get_ident() != self._owner_thread_id:
+            raise RuntimeError("offline_asr_status_loop_mismatch")
+
+    def _read_clock_locked(self) -> tuple[datetime, float]:
+        wall = self._clock.now()
+        monotonic = self._clock.monotonic()
+        _require_utc(wall)
+        if type(monotonic) is not float or not math.isfinite(monotonic) or monotonic < 0:
+            raise RuntimeError("offline_asr_status_clock_invalid")
+        if self._last_wall is not None and wall < self._last_wall:
+            raise RuntimeError("offline_asr_status_clock_invalid")
+        if self._last_monotonic is not None and monotonic < self._last_monotonic:
+            raise RuntimeError("offline_asr_status_clock_invalid")
+        self._last_wall = wall
+        self._last_monotonic = monotonic
+        return wall, monotonic
+
+    def _publish_locked(
+        self,
+        state: OfflineAsrInitializationState,
+        *,
+        wall: datetime,
+        monotonic: float,
+        preserve_observation: bool = False,
+    ) -> None:
+        self._state = state
+        if not preserve_observation:
+            self._asr_observed_at = wall
+            self._observation_monotonic = monotonic
+        self._observation_identity = object()
+        self._snapshot = self._make_snapshot_locked()
+
+    def _make_snapshot_locked(self) -> OfflineAsrStatusSnapshot:
+        return OfflineAsrStatusSnapshot(
+            state=self._state,
+            asr_observed_at=self._asr_observed_at,
+            _source=self._source_identity,
+            _generation=self._generation,
+            _observation=self._observation_identity,
+        )
+
+    def _current_snapshot_locked(self) -> OfflineAsrStatusSnapshot:
+        if self._state == "stopped":
+            return self._snapshot
+        _wall, monotonic = self._read_clock_locked()
+        if (
+            self._state in _EXPIRING_STATES
+            and monotonic - self._observation_monotonic >= _VALIDITY_SECONDS
+        ):
+            self._publish_locked(
+                "stale",
+                wall=self._asr_observed_at,
+                monotonic=self._observation_monotonic,
+                preserve_observation=True,
+            )
+        return self._snapshot
+
+
+def _require_utc(value: object) -> datetime:
+    if type(value) is not datetime or value.tzinfo is not UTC:
+        raise RuntimeError("offline_asr_status_clock_invalid")
+    return value
+
+
+async def _wait_for_signal_or_refresh(signal: asyncio.Event) -> None:
+    try:
+        async with asyncio.timeout(_REFRESH_SECONDS):
+            await signal.wait()
+    except TimeoutError:
+        return
+
+
+async def _drain_owned_task(task: asyncio.Task[None]) -> None:
+    cancellation: asyncio.CancelledError | None = None
+    while not task.done():
+        try:
+            await asyncio.shield(task)
+        except asyncio.CancelledError as error:
+            if cancellation is None:
+                cancellation = error
+            if task.done():
+                break
+        except BaseException:
+            break
+    try:
+        task.result()
+    except asyncio.CancelledError:
+        if cancellation is None:
+            raise
+    if cancellation is not None:
+        raise cancellation

## tests/unit/offline/test_readiness.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/offline/test_readiness.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/offline/test_readiness.py
index e69de29..5dc75aa 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/offline/test_readiness.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/offline/test_readiness.py
@@ -0,0 +1,608 @@
+from __future__ import annotations
+
+import asyncio
+import math
+import threading
+from collections import deque
+from dataclasses import FrozenInstanceError, fields, replace
+from datetime import UTC, datetime, timedelta
+from typing import cast
+
+import pytest
+from tuntun_core.offline import readiness as readiness_module
+from tuntun_core.offline.local_asr import LocalAsrHypothesis, LocalAsrRecognizer
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle, OfflineAsrStatusSnapshot
+
+NOW = datetime(2026, 9, 21, 8, 0, tzinfo=UTC)
+WAIT_SECONDS = 1.0
+
+
+class _Clock:
+    def __init__(self) -> None:
+        self.wall: object = NOW
+        self.tick: object = 0.0
+        self._lock = threading.Lock()
+
+    def now(self) -> datetime:
+        with self._lock:
+            return cast(datetime, self.wall)
+
+    def monotonic(self) -> float:
+        with self._lock:
+            return cast(float, self.tick)
+
+    def advance(self, seconds: float) -> None:
+        with self._lock:
+            assert type(self.wall) is datetime
+            assert type(self.tick) in {float, int}
+            self.wall += timedelta(seconds=seconds)
+            self.tick = float(self.tick) + seconds
+
+    def set_wall(self, value: object) -> None:
+        with self._lock:
+            self.wall = value
+
+    def set_monotonic(self, value: object) -> None:
+        with self._lock:
+            self.tick = value
+
+
+class _Registry:
+    def __init__(self, probe: _ProbeScript) -> None:
+        self.probe = probe
+
+    def require_activated(self, model_id: str, purpose: str) -> object:
+        del model_id, purpose
+        raise AssertionError("readiness tests replace inspect_readiness before activation")
+
+
+def _decoder(model: object, audio: memoryview) -> LocalAsrHypothesis:
+    del model, audio
+    raise AssertionError("readiness must not decode")
+
+
+class _Invocation:
+    def __init__(self, loop: asyncio.AbstractEventLoop, result: bool | BaseException) -> None:
+        self._loop = loop
+        self.result = result
+        self.entered = asyncio.Event()
+        self.returned = asyncio.Event()
+        self.release = threading.Event()
+
+    def signal_entered(self) -> None:
+        self._loop.call_soon_threadsafe(self.entered.set)
+
+    def signal_returned(self) -> None:
+        self._loop.call_soon_threadsafe(self.returned.set)
+
+
+class _ProbeScript:
+    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
+        self._loop = loop
+        self._pending: deque[_Invocation] = deque()
+        self._lock = threading.Lock()
+        self.calls = 0
+        self.active = 0
+        self.max_active = 0
+        self.thread_ids: list[int] = []
+
+    def queue(self, result: bool | BaseException = True) -> _Invocation:
+        invocation = _Invocation(self._loop, result)
+        with self._lock:
+            self._pending.append(invocation)
+        return invocation
+
+    def inspect(self) -> bool:
+        with pytest.raises(RuntimeError):
+            asyncio.get_running_loop()
+        with self._lock:
+            if not self._pending:
+                raise AssertionError("unexpected readiness inspection")
+            invocation = self._pending.popleft()
+            self.calls += 1
+            self.active += 1
+            self.max_active = max(self.max_active, self.active)
+            self.thread_ids.append(threading.get_ident())
+        invocation.signal_entered()
+        try:
+            if not invocation.release.wait(WAIT_SECONDS):
+                raise AssertionError("readiness inspection was not released")
+            if isinstance(invocation.result, BaseException):
+                raise invocation.result
+            return invocation.result
+        finally:
+            with self._lock:
+                self.active -= 1
+            invocation.signal_returned()
+
+
+def _recognizer(probe: _ProbeScript) -> LocalAsrRecognizer:
+    return LocalAsrRecognizer(_Registry(probe), _decoder)
+
+
+@pytest.fixture
+def inspect_from_registry(monkeypatch: pytest.MonkeyPatch) -> None:
+    def inspect(recognizer: LocalAsrRecognizer) -> bool:
+        registry = cast(_Registry, recognizer._registry)
+        return registry.probe.inspect()
+
+    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", inspect, raising=False)
+
+
+async def _wait(event: asyncio.Event) -> None:
+    await asyncio.wait_for(event.wait(), timeout=WAIT_SECONDS)
+
+
+async def _wait_for_state(
+    source: OfflineAsrStatusLifecycle,
+    expected: str,
+) -> OfflineAsrStatusSnapshot:
+    async with asyncio.timeout(WAIT_SECONDS):
+        while True:
+            snapshot = source.snapshot()
+            if snapshot.state == expected:
+                return snapshot
+            await asyncio.sleep(0)
+
+
+def _release(*invocations: _Invocation) -> None:
+    for invocation in invocations:
+        invocation.release.set()
+
+
+def test_unbound_and_unsupported_observations_are_current_negative_tokens() -> None:
+    clock = _Clock()
+    source = OfflineAsrStatusLifecycle(clock)
+
+    unbound = source.snapshot()
+    assert unbound.state == "not_configured"
+    assert unbound.asr_observed_at == NOW
+    assert repr(unbound) == (
+        "OfflineAsrStatusSnapshot(state='not_configured', "
+        "asr_observed_at=datetime.datetime(2026, 9, 21, 8, 0, tzinfo=datetime.timezone.utc))"
+    )
+    assert tuple(item.name for item in fields(unbound) if not item.name.startswith("_")) == (
+        "state",
+        "asr_observed_at",
+    )
+    source.revalidate(unbound)
+
+    source.bind(object())
+
+    with pytest.raises((PermissionError, RuntimeError)):
+        source.revalidate(unbound)
+    unsupported = source.snapshot()
+    assert unsupported.state == "unverified"
+    assert unsupported.asr_observed_at == NOW
+    source.revalidate(unsupported)
+
+
+@pytest.mark.asyncio
+async def test_started_unsupported_binding_stays_unverified_without_calling_it() -> None:
+    class Unsupported:
+        def inspect_readiness(self) -> bool:
+            raise AssertionError("arbitrary recognizer inspection must not be called")
+
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(Unsupported())
+    await source.start()
+    try:
+        await asyncio.sleep(0)
+        unsupported = source.snapshot()
+        assert unsupported.state == "unverified"
+        source.revalidate(unsupported)
+    finally:
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_exact_recognizer_false_result_publishes_unverified(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue(False)
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(_recognizer(probe))
+    await source.start()
+    try:
+        await _wait(invocation.entered)
+        invocation.release.set()
+        await _wait(invocation.returned)
+        await asyncio.sleep(0)
+        unsupported = await _wait_for_state(source, "unverified")
+        source.revalidate(unsupported)
+    finally:
+        invocation.release.set()
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_prestart_binding_runs_one_owned_thread_and_publishes_ready(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(_recognizer(probe))
+
+    assert source.snapshot().state == "unverified"
+    await source.start()
+    try:
+        await _wait(invocation.entered)
+        assert source.snapshot().state == "checking"
+        assert probe.thread_ids[0] != threading.get_ident()
+        invocation.release.set()
+        await _wait(invocation.returned)
+        ready = await _wait_for_state(source, "ready")
+        source.revalidate(ready)
+        assert probe.calls == 1
+        assert probe.max_active == 1
+        assert probe.thread_ids[0] != threading.get_ident()
+    finally:
+        invocation.release.set()
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_late_binding_signals_existing_worker_without_starting_from_bind(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(_Clock())
+    await source.start()
+    try:
+        assert source.snapshot().state == "not_configured"
+        source.bind(_recognizer(probe))
+        assert source.snapshot().state == "unverified"
+        assert not invocation.entered.is_set()
+        await _wait(invocation.entered)
+        assert source.snapshot().state == "checking"
+        invocation.release.set()
+        await _wait_for_state(source, "ready")
+    finally:
+        invocation.release.set()
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_refresh_publishes_checking_then_failure_and_never_runs_concurrently(
+    monkeypatch: pytest.MonkeyPatch,
+    inspect_from_registry: None,
+) -> None:
+    assert readiness_module._REFRESH_SECONDS == 240.0
+    monkeypatch.setattr(readiness_module, "_REFRESH_SECONDS", 0.01)
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    first = probe.queue()
+    refresh = probe.queue(RuntimeError("private native failure"))
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(_recognizer(probe))
+    await source.start()
+    try:
+        await _wait(first.entered)
+        first.release.set()
+        await _wait_for_state(source, "ready")
+        await _wait(refresh.entered)
+        assert source.snapshot().state == "checking"
+        assert probe.max_active == 1
+        refresh.release.set()
+        failed = await _wait_for_state(source, "unavailable")
+        source.revalidate(failed)
+        assert probe.calls == 2
+    finally:
+        _release(first, refresh)
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_every_completed_failure_retries_at_the_same_240_second_interval(
+    monkeypatch: pytest.MonkeyPatch,
+    inspect_from_registry: None,
+) -> None:
+    monkeypatch.setattr(readiness_module, "_REFRESH_SECONDS", 0.01)
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    first = probe.queue(RuntimeError("first"))
+    retry = probe.queue()
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(_recognizer(probe))
+    await source.start()
+    try:
+        await _wait(first.entered)
+        first.release.set()
+        await _wait_for_state(source, "unavailable")
+        await _wait(retry.entered)
+        assert source.snapshot().state == "checking"
+        retry.release.set()
+        await _wait_for_state(source, "ready")
+    finally:
+        _release(first, retry)
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_rebind_during_probe_suppresses_late_result_and_checks_new_generation(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    old_probe = _ProbeScript(loop)
+    new_probe = _ProbeScript(loop)
+    old = old_probe.queue()
+    new = new_probe.queue()
+    source = OfflineAsrStatusLifecycle(_Clock())
+    old_recognizer = _recognizer(old_probe)
+    new_recognizer = _recognizer(new_probe)
+    source.bind(old_recognizer)
+    await source.start()
+    try:
+        await _wait(old.entered)
+        old_checking = source.snapshot()
+
+        source.bind(new_recognizer)
+        rebound = source.snapshot()
+        assert rebound.state == "unverified"
+        with pytest.raises((PermissionError, RuntimeError)):
+            source.revalidate(old_checking)
+        assert not new.entered.is_set()
+
+        old.release.set()
+        await _wait(old.returned)
+        await _wait(new.entered)
+        assert source.snapshot().state == "checking"
+        assert old_probe.active == 0
+        new.release.set()
+        await _wait_for_state(source, "ready")
+        assert old_probe.calls == new_probe.calls == 1
+    finally:
+        _release(old, new)
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_ready_expires_at_300_seconds_and_current_stale_token_revalidates(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    clock = _Clock()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(clock)
+    source.bind(_recognizer(probe))
+    await source.start()
+    try:
+        await _wait(invocation.entered)
+        invocation.release.set()
+        ready = await _wait_for_state(source, "ready")
+        assert ready.asr_observed_at == NOW
+
+        clock.advance(299.999)
+        source.revalidate(ready)
+        assert source.snapshot().state == "ready"
+
+        clock.advance(0.001)
+        with pytest.raises((PermissionError, RuntimeError)):
+            source.revalidate(ready)
+        stale = source.snapshot()
+        assert stale.state == "stale"
+        assert stale.asr_observed_at == ready.asr_observed_at
+        source.revalidate(stale)
+    finally:
+        invocation.release.set()
+        await source.stop()
+
+
+def test_foreign_equal_looking_tampered_and_replaced_tokens_are_rejected() -> None:
+    first = OfflineAsrStatusLifecycle(_Clock())
+    second = OfflineAsrStatusLifecycle(_Clock())
+    token = first.snapshot()
+
+    with pytest.raises((PermissionError, RuntimeError)):
+        second.revalidate(token)
+
+    equal_looking = replace(token)
+    assert equal_looking.state == token.state
+    assert equal_looking.asr_observed_at == token.asr_observed_at
+    with pytest.raises((PermissionError, RuntimeError)):
+        first.revalidate(equal_looking)
+
+    tampered = replace(token, state="ready")
+    with pytest.raises((PermissionError, RuntimeError)):
+        first.revalidate(tampered)
+
+    with pytest.raises(FrozenInstanceError):
+        token.state = "ready"  # type: ignore[misc]
+
+    first.bind(object())
+    with pytest.raises((PermissionError, RuntimeError)):
+        first.revalidate(token)
+
+
+@pytest.mark.asyncio
+async def test_duplicate_start_fails_and_stop_before_start_is_idempotent() -> None:
+    running = OfflineAsrStatusLifecycle(_Clock())
+    await running.start()
+    try:
+        with pytest.raises(RuntimeError, match="offline_asr_status_already_started"):
+            await running.start()
+    finally:
+        await running.stop()
+
+    source = OfflineAsrStatusLifecycle(_Clock())
+    await source.stop()
+    stopped = source.snapshot()
+    assert stopped.state == "stopped"
+    source.revalidate(stopped)
+    await source.stop()
+    source.revalidate(stopped)
+    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
+        source.bind(None)
+    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
+        await source.start()
+
+
+@pytest.mark.asyncio
+async def test_stop_publishes_stopped_then_drains_probe_through_repeated_cancellation(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(_Clock())
+    source.bind(_recognizer(probe))
+    await source.start()
+    await _wait(invocation.entered)
+
+    stop_task = asyncio.create_task(source.stop())
+    try:
+        stopped = await _wait_for_state(source, "stopped")
+        source.revalidate(stopped)
+        assert not stop_task.done()
+        stop_task.cancel()
+        stop_task.cancel()
+        await asyncio.sleep(0)
+        assert not stop_task.done()
+        assert probe.active == 1
+    finally:
+        invocation.release.set()
+
+    with pytest.raises(asyncio.CancelledError):
+        await asyncio.wait_for(stop_task, timeout=WAIT_SECONDS)
+    assert probe.active == 0
+    stopped = source.snapshot()
+    assert stopped.state == "stopped"
+    source.revalidate(stopped)
+    await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_drain_propagates_caller_cancellation_at_owned_completion_boundary() -> None:
+    release = asyncio.Event()
+
+    async def owned() -> None:
+        await release.wait()
+
+    owned_task = asyncio.create_task(owned())
+    drain_task: asyncio.Task[None] | None = None
+
+    def cancel_drain_when_owned_completes(_task: asyncio.Task[None]) -> None:
+        assert drain_task is not None
+        drain_task.cancel()
+
+    owned_task.add_done_callback(cancel_drain_when_owned_completes)
+    drain_task = asyncio.create_task(readiness_module._drain_owned_task(owned_task))
+    await asyncio.sleep(0)
+    release.set()
+
+    with pytest.raises(asyncio.CancelledError):
+        await asyncio.wait_for(drain_task, timeout=WAIT_SECONDS)
+    assert owned_task.done()
+    assert not owned_task.cancelled()
+    assert owned_task.exception() is None
+
+
+@pytest.mark.asyncio
+async def test_stop_does_not_sample_invalid_clock_before_draining_owned_probe(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    clock = _Clock()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(clock)
+    source.bind(_recognizer(probe))
+    await source.start()
+    await _wait(invocation.entered)
+
+    clock.set_monotonic(float("nan"))
+    stop_task = asyncio.create_task(source.stop())
+    try:
+        await asyncio.sleep(0)
+        assert not stop_task.done()
+        assert probe.active == 1
+    finally:
+        invocation.release.set()
+
+    await asyncio.wait_for(stop_task, timeout=WAIT_SECONDS)
+    assert probe.active == 0
+    clock.set_monotonic(0.0)
+    stopped = source.snapshot()
+    assert stopped.state == "stopped"
+    source.revalidate(stopped)
+
+
+@pytest.mark.asyncio
+async def test_started_source_rejects_cross_thread_and_cross_loop_bind() -> None:
+    source = OfflineAsrStatusLifecycle(_Clock())
+    await source.start()
+    errors: list[BaseException] = []
+
+    def other_loop() -> None:
+        async def invoke() -> None:
+            try:
+                source.bind(object())
+            except BaseException as error:
+                errors.append(error)
+
+        asyncio.run(invoke())
+
+    thread = threading.Thread(target=other_loop, name="foreign-offline-status-loop")
+    thread.start()
+    thread.join(WAIT_SECONDS)
+    try:
+        assert not thread.is_alive()
+        assert len(errors) == 1
+        assert isinstance(errors[0], RuntimeError)
+        assert "offline_asr_status_loop_mismatch" in str(errors[0])
+        assert source.snapshot().state == "not_configured"
+    finally:
+        await source.stop()
+
+
+@pytest.mark.asyncio
+async def test_clock_rollback_and_nonfinite_values_fail_closed(
+    inspect_from_registry: None,
+) -> None:
+    loop = asyncio.get_running_loop()
+    clock = _Clock()
+    probe = _ProbeScript(loop)
+    invocation = probe.queue()
+    source = OfflineAsrStatusLifecycle(clock)
+    source.bind(_recognizer(probe))
+    await source.start()
+    try:
+        await _wait(invocation.entered)
+        invocation.release.set()
+        ready = await _wait_for_state(source, "ready")
+
+        clock.set_wall(NOW - timedelta(seconds=1))
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.revalidate(ready)
+        clock.set_wall(NOW)
+
+        clock.set_monotonic(-1.0)
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.snapshot()
+        clock.set_monotonic(float("nan"))
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.snapshot()
+        clock.set_monotonic(float("inf"))
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.snapshot()
+        assert math.isinf(cast(float, clock.tick))
+
+        clock.set_monotonic(0.0)
+        clock.set_wall(datetime(2026, 9, 21, 8, 0))
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.snapshot()
+        clock.set_wall("not-a-time")
+        with pytest.raises(RuntimeError, match="offline_asr_status_clock_invalid"):
+            source.snapshot()
+    finally:
+        clock.set_wall(NOW)
+        clock.set_monotonic(0.0)
+        invocation.release.set()
+        await source.stop()
