from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import pytest
from tuntun_edge.audio.wakeword import WAKE_FRAME_BYTES
from tuntun_edge.runtime import safety_tick
from tuntun_edge.safety.state_machine import preempts
from tuntun_edge.safety.stop import StopSupervisionError, StopSupervisor
from tuntun_edge.safety.watchdog import CoreWatchdog


class _NonControlFlowBaseFailure(BaseException):
    pass


class _Playback:
    def __init__(self, *, playing: bool) -> None:
        self.is_playing = playing
        self.calls: list[str] = []

    async def stop(self) -> None:
        self.calls.append("stop")
        self.is_playing = False


class _StopInference:
    def __init__(self, *scores: int) -> None:
        self._scores = list(scores)
        self.frames: list[bytes] = []

    async def __call__(self, frame: bytes) -> int:
        self.frames.append(frame)
        return self._scores.pop(0)


class _ControllerGuard:
    def __init__(self, ready: bool = True) -> None:
        self.ready = ready
        self.calls = 0

    async def poll(self) -> bool:
        self.calls += 1
        return self.ready


class _WatchdogSafety:
    def __init__(
        self,
        *,
        failures: dict[str, BaseException] | None = None,
    ) -> None:
        self._failures = failures or {}
        self.calls: list[str] = []

    async def _call(self, name: str) -> None:
        self.calls.append(name)
        failure = self._failures.get(name)
        if failure is not None:
            raise failure

    async def close_media(self) -> None:
        await self._call("close_media")

    async def stop_playback(self) -> None:
        await self._call("stop_playback")

    async def stop_motion(self) -> None:
        await self._call("stop_motion")

    async def enter_offline_essential(self, reason: str) -> None:
        await self._call(f"offline:{reason}")


FRAME = b"\x00" * WAKE_FRAME_BYTES


def _supervisor(
    *,
    aec_available: bool,
    physical_stop_available: bool,
    playing: bool,
    infer_stop: Callable[[bytes], Awaitable[int]],
) -> tuple[StopSupervisor, _Playback]:
    playback = _Playback(playing=playing)
    return (
        StopSupervisor(
            aec_available=aec_available,
            physical_stop_available=physical_stop_available,
            playback=playback,
            infer_stop=infer_stop,
        ),
        playback,
    )


def test_no_aec_without_verified_physical_stop_fails_hardened_gate() -> None:
    with pytest.raises(RuntimeError, match="^physical_stop_required_without_aec$"):
        _supervisor(
            aec_available=False,
            physical_stop_available=False,
            playing=True,
            infer_stop=_StopInference(),
        )


@pytest.mark.asyncio
async def test_no_aec_never_scores_acoustic_stop_during_playback() -> None:
    inference = _StopInference(950_000)
    supervisor, playback = _supervisor(
        aec_available=False,
        physical_stop_available=True,
        playing=True,
        infer_stop=inference,
    )

    assert await supervisor.process_frame(FRAME, vad_active=True) is False
    assert inference.frames == []
    assert playback.calls == []


@pytest.mark.asyncio
async def test_measured_aec_allows_acoustic_stop_during_playback() -> None:
    inference = _StopInference(950_000)
    supervisor, playback = _supervisor(
        aec_available=True,
        physical_stop_available=True,
        playing=True,
        infer_stop=inference,
    )

    assert await supervisor.process_frame(FRAME, vad_active=True) is True
    assert inference.frames == [FRAME]
    assert playback.calls == ["stop"]


@pytest.mark.asyncio
async def test_no_aec_allows_acoustic_stop_when_playback_is_idle() -> None:
    inference = _StopInference(950_000)
    supervisor, playback = _supervisor(
        aec_available=False,
        physical_stop_available=True,
        playing=False,
        infer_stop=inference,
    )

    assert await supervisor.process_frame(FRAME, vad_active=True) is True
    assert inference.frames == [FRAME]
    assert playback.calls == ["stop"]


@pytest.mark.asyncio
async def test_inactive_vad_never_invokes_stop_inference() -> None:
    inference = _StopInference(950_000)
    supervisor, playback = _supervisor(
        aec_available=True,
        physical_stop_available=True,
        playing=True,
        infer_stop=inference,
    )

    assert await supervisor.process_frame(FRAME, vad_active=False) is False
    assert inference.frames == []
    assert playback.calls == []


@pytest.mark.asyncio
async def test_stop_inference_cancellation_is_preserved() -> None:
    cancellation = asyncio.CancelledError("owner cancellation")

    async def cancel(_frame: bytes) -> int:
        raise cancellation

    supervisor, playback = _supervisor(
        aec_available=True,
        physical_stop_available=True,
        playing=True,
        infer_stop=cancel,
    )

    with pytest.raises(asyncio.CancelledError) as captured:
        await supervisor.process_frame(FRAME, vad_active=True)

    assert captured.value is cancellation
    assert playback.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_stage", ("property", "inference", "playback"))
async def test_stop_preserves_nested_cancellation_without_private_group_details(
    failure_stage: str,
) -> None:
    cancellation = asyncio.CancelledError("owner cancellation")
    grouped = BaseExceptionGroup(
        "private grouped detail",
        [cancellation, RuntimeError("private action detail")],
    )

    async def infer(_frame: bytes) -> int:
        if failure_stage == "inference":
            raise grouped
        return 950_000

    class GroupFailingPlayback:
        def __init__(self) -> None:
            self._playing = True
            self.calls: list[str] = []

        @property
        def is_playing(self) -> bool:
            if failure_stage == "property":
                raise grouped
            return self._playing

        async def stop(self) -> None:
            if failure_stage == "playback":
                raise grouped
            self.calls.append("stop")
            self._playing = False

    playback = GroupFailingPlayback()
    supervisor = StopSupervisor(
        aec_available=True,
        physical_stop_available=True,
        playback=playback,
        infer_stop=infer,
    )

    with pytest.raises(asyncio.CancelledError) as captured:
        await supervisor.process_frame(FRAME, vad_active=True)

    assert captured.value is cancellation
    assert captured.value.__notes__ == ["additional stop supervision failure"]
    assert "private grouped detail" not in repr(captured.value.__notes__)
    assert "private action detail" not in repr(captured.value.__notes__)


@pytest.mark.asyncio
async def test_stop_inference_runtime_failure_is_content_free() -> None:
    async def fail(_frame: bytes) -> int:
        raise RuntimeError("private model detail")

    supervisor, playback = _supervisor(
        aec_available=True,
        physical_stop_available=True,
        playing=True,
        infer_stop=fail,
    )

    with pytest.raises(StopSupervisionError) as captured:
        await supervisor.process_frame(FRAME, vad_active=True)

    assert str(captured.value) == "stop_supervision_rejected"
    assert captured.value.__cause__ is None
    assert playback.calls == []


@pytest.mark.asyncio
async def test_playback_stop_runtime_failure_is_content_free() -> None:
    class FailingPlayback(_Playback):
        async def stop(self) -> None:
            raise RuntimeError("private playback detail")

    playback = FailingPlayback(playing=True)
    supervisor = StopSupervisor(
        aec_available=True,
        physical_stop_available=True,
        playback=playback,
        infer_stop=_StopInference(950_000),
    )

    with pytest.raises(StopSupervisionError) as captured:
        await supervisor.process_frame(FRAME, vad_active=True)

    assert str(captured.value) == "stop_supervision_rejected"
    assert captured.value.__cause__ is None


@pytest.mark.parametrize("score", (-1, 1_000_001, True, 0.95, "950000"))
@pytest.mark.asyncio
async def test_stop_inference_rejects_noncanonical_scores(score: object) -> None:
    async def invalid(_frame: bytes) -> int:
        return score  # type: ignore[return-value]

    supervisor, playback = _supervisor(
        aec_available=True,
        physical_stop_available=True,
        playing=True,
        infer_stop=invalid,
    )

    with pytest.raises((TypeError, ValueError), match="^stop_score_invalid$"):
        await supervisor.process_frame(FRAME, vad_active=True)

    assert playback.calls == []


@pytest.mark.parametrize(
    ("candidate", "current", "expected"),
    (
        ("privacy", "stop", True),
        ("stop", "mute", True),
        ("error_safe", "speech", True),
        ("speech", "privacy", False),
        ("stop", "stop", False),
    ),
)
def test_safety_state_priority_is_strict(
    candidate: str,
    current: str,
    expected: bool,
) -> None:
    assert preempts(candidate, current) is expected


def test_safety_state_rejects_unknown_state() -> None:
    with pytest.raises(ValueError, match="^safety_state_invalid$"):
        preempts("unknown", "speech")


def test_watchdog_is_expired_until_first_heartbeat() -> None:
    watchdog = CoreWatchdog(timeout_seconds=2.0)

    assert watchdog.expired(0.0) is True


def test_watchdog_expires_at_the_exact_deadline_and_rejects_time_rollback() -> None:
    watchdog = CoreWatchdog(timeout_seconds=2.0)
    watchdog.heartbeat(10.0)

    assert watchdog.expired(11.999) is False
    assert watchdog.expired(12.0) is True
    with pytest.raises(ValueError, match="^watchdog_time_invalid$"):
        watchdog.expired(9.0)


@pytest.mark.parametrize("timestamp", (-1.0, float("inf"), float("nan"), True, 1))
def test_watchdog_rejects_noncanonical_monotonic_time(timestamp: object) -> None:
    watchdog = CoreWatchdog(timeout_seconds=2.0)

    with pytest.raises((TypeError, ValueError), match="^watchdog_time_invalid$"):
        watchdog.heartbeat(timestamp)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_safety_tick_returns_ready_for_live_controller_and_heartbeat() -> None:
    guard = _ControllerGuard()
    safety = _WatchdogSafety()
    watchdog = CoreWatchdog(timeout_seconds=2.0)
    watchdog.heartbeat(10.0)

    assert await safety_tick(guard, watchdog, safety, 11.0) == "ready"
    assert guard.calls == 1
    assert safety.calls == []


@pytest.mark.asyncio
async def test_safety_tick_honors_controller_error_safe_before_watchdog_actions() -> None:
    guard = _ControllerGuard(ready=False)
    safety = _WatchdogSafety()
    watchdog = CoreWatchdog(timeout_seconds=2.0)

    assert await safety_tick(guard, watchdog, safety, 10.0) == "error_safe"
    assert safety.calls == []


@pytest.mark.asyncio
async def test_safety_tick_preserves_nested_controller_cancellation() -> None:
    cancellation = asyncio.CancelledError("owner cancellation")
    grouped = BaseExceptionGroup(
        "private grouped detail",
        [cancellation, RuntimeError("private controller detail")],
    )

    class GroupFailingGuard:
        async def poll(self) -> bool:
            raise grouped

    safety = _WatchdogSafety()
    watchdog = CoreWatchdog(timeout_seconds=2.0)

    with pytest.raises(asyncio.CancelledError) as captured:
        await safety_tick(GroupFailingGuard(), watchdog, safety, 0.0)

    assert captured.value is cancellation
    assert captured.value.__notes__ == ["additional controller failure"]
    assert safety.calls == []
    assert "private grouped detail" not in repr(captured.value.__notes__)
    assert "private controller detail" not in repr(captured.value.__notes__)


@pytest.mark.asyncio
async def test_expired_watchdog_completes_full_offline_safety_barrier() -> None:
    guard = _ControllerGuard()
    safety = _WatchdogSafety()
    watchdog = CoreWatchdog(timeout_seconds=2.0)
    watchdog.heartbeat(10.0)

    assert await safety_tick(guard, watchdog, safety, 12.0) == "offline_essential"
    assert safety.calls == [
        "close_media",
        "stop_playback",
        "stop_motion",
        "offline:core_watchdog_expired",
    ]


@pytest.mark.asyncio
async def test_expired_watchdog_attempts_full_barrier_after_action_failure() -> None:
    guard = _ControllerGuard()
    safety = _WatchdogSafety(failures={"close_media": RuntimeError("private detail")})
    watchdog = CoreWatchdog(timeout_seconds=2.0)

    with pytest.raises(ExceptionGroup, match="^watchdog_safety_degraded$") as captured:
        await safety_tick(guard, watchdog, safety, 0.0)

    assert safety.calls == [
        "close_media",
        "stop_playback",
        "stop_motion",
        "offline:core_watchdog_expired",
    ]
    assert [str(error) for error in captured.value.exceptions] == ["watchdog_safety_action_failed"]


@pytest.mark.asyncio
async def test_expired_watchdog_preserves_cancellation_after_full_barrier() -> None:
    cancellation = asyncio.CancelledError("owner cancellation")
    guard = _ControllerGuard()
    safety = _WatchdogSafety(failures={"stop_playback": cancellation})
    watchdog = CoreWatchdog(timeout_seconds=2.0)

    with pytest.raises(asyncio.CancelledError) as captured:
        await safety_tick(guard, watchdog, safety, 0.0)

    assert captured.value is cancellation
    assert safety.calls == [
        "close_media",
        "stop_playback",
        "stop_motion",
        "offline:core_watchdog_expired",
    ]


@pytest.mark.asyncio
async def test_expired_watchdog_attempts_full_barrier_after_base_failure() -> None:
    guard = _ControllerGuard()
    safety = _WatchdogSafety(failures={"close_media": _NonControlFlowBaseFailure("private detail")})
    watchdog = CoreWatchdog(timeout_seconds=2.0)

    with pytest.raises(ExceptionGroup, match="^watchdog_safety_degraded$") as captured:
        await safety_tick(guard, watchdog, safety, 0.0)

    assert safety.calls == [
        "close_media",
        "stop_playback",
        "stop_motion",
        "offline:core_watchdog_expired",
    ]
    assert [str(error) for error in captured.value.exceptions] == ["watchdog_safety_action_failed"]


@pytest.mark.asyncio
async def test_expired_watchdog_preserves_nested_cancellation_after_full_barrier() -> None:
    cancellation = asyncio.CancelledError("owner cancellation")
    grouped = BaseExceptionGroup(
        "private grouped detail",
        [cancellation, RuntimeError("private action detail")],
    )
    guard = _ControllerGuard()
    safety = _WatchdogSafety(failures={"close_media": grouped})
    watchdog = CoreWatchdog(timeout_seconds=2.0)

    with pytest.raises(asyncio.CancelledError) as captured:
        await safety_tick(guard, watchdog, safety, 0.0)

    assert captured.value is cancellation
    assert safety.calls == [
        "close_media",
        "stop_playback",
        "stop_motion",
        "offline:core_watchdog_expired",
    ]
    assert captured.value.__notes__ == ["additional watchdog safety action failure"]
    assert "private grouped detail" not in repr(captured.value.__notes__)
    assert "private action detail" not in repr(captured.value.__notes__)


@pytest.mark.asyncio
async def test_watchdog_time_rollback_completes_invalid_state_safety_barrier() -> None:
    guard = _ControllerGuard()
    safety = _WatchdogSafety()
    watchdog = CoreWatchdog(timeout_seconds=2.0)
    watchdog.heartbeat(10.0)

    assert await safety_tick(guard, watchdog, safety, 9.0) == "offline_essential"
    assert safety.calls == [
        "close_media",
        "stop_playback",
        "stop_motion",
        "offline:core_watchdog_invalid",
    ]
