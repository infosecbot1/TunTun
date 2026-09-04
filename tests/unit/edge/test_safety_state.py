from __future__ import annotations

import pytest
from tuntun_edge.safety.state_machine import preempts
from tuntun_edge.safety.stop import StopSupervisor
from tuntun_edge.safety.watchdog import CoreWatchdog


class _Playback:
    def __init__(self, *, playing: bool) -> None:
        self.is_playing = playing
        self.calls: list[str] = []

    async def stop(self) -> None:
        self.calls.append("stop")
        self.is_playing = False


class _StopAll:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[str] = []

    async def stop_all(self) -> None:
        self.calls.append("stop_all")
        if self.fail:
            raise RuntimeError("stop_all_failed")


class _StopModel:
    def __init__(self, scores: tuple[int, ...]) -> None:
        self._scores = list(scores)
        self.calls: list[bytes] = []

    async def infer(self, frame: bytes) -> int:
        self.calls.append(frame)
        if not self._scores:
            return 0
        return self._scores.pop(0)


def test_no_aec_without_verified_physical_stop_fails_hardened_gate() -> None:
    playback = _Playback(playing=True)

    with pytest.raises(RuntimeError, match="physical_stop_required_without_aec"):
        StopSupervisor(
            aec_available=False,
            physical_stop_available=False,
            playback=playback,
            infer_stop=_StopModel(()).infer,
            stop_all=_StopAll().stop_all,
        )


@pytest.mark.asyncio
async def test_no_aec_never_scores_acoustic_stop_during_playback() -> None:
    playback = _Playback(playing=True)
    model = _StopModel((950_000,))
    supervisor = StopSupervisor(
        aec_available=False,
        physical_stop_available=True,
        playback=playback,
        infer_stop=model.infer,
        stop_all=_StopAll().stop_all,
    )

    assert await supervisor.process_frame(b"synthetic-speech", vad_active=True) is False
    assert model.calls == []
    assert playback.calls == []


@pytest.mark.asyncio
async def test_measured_aec_allows_acoustic_stop_during_playback() -> None:
    playback = _Playback(playing=True)
    model = _StopModel((950_000,))
    stop_all = _StopAll()
    supervisor = StopSupervisor(
        aec_available=True,
        physical_stop_available=True,
        playback=playback,
        infer_stop=model.infer,
        stop_all=stop_all.stop_all,
    )

    assert await supervisor.process_frame(b"aec-clean-speech", vad_active=True) is True
    assert model.calls == [b"aec-clean-speech"]
    assert playback.calls == []
    assert stop_all.calls == ["stop_all"]


@pytest.mark.asyncio
async def test_inactive_vad_does_not_run_stop_model() -> None:
    playback = _Playback(playing=False)
    model = _StopModel((950_000,))
    supervisor = StopSupervisor(
        aec_available=True,
        physical_stop_available=True,
        playback=playback,
        infer_stop=model.infer,
        stop_all=_StopAll().stop_all,
    )

    assert await supervisor.process_frame(b"silence", vad_active=False) is False
    assert model.calls == []
    assert playback.calls == []


def test_priority_state_machine_only_allows_higher_safety_states_to_preempt() -> None:
    assert preempts("privacy", "speech") is True
    assert preempts("stop", "mute") is True
    assert preempts("speech", "stop") is False
    assert preempts("idle", "speech") is False


def test_priority_state_machine_rejects_unknown_state_names() -> None:
    with pytest.raises(ValueError, match="unknown safety state"):
        preempts("privacy", "unknown")
    with pytest.raises(ValueError, match="unknown safety state"):
        preempts("unknown", "speech")


def test_core_watchdog_expires_only_after_bounded_heartbeat_window() -> None:
    watchdog = CoreWatchdog(timeout_seconds=2.0)

    watchdog.heartbeat(10.0)

    assert watchdog.expired(11.9) is False
    assert watchdog.expired(12.1) is True


def test_core_watchdog_expires_if_monotonic_time_moves_backwards() -> None:
    watchdog = CoreWatchdog(timeout_seconds=2.0)

    watchdog.heartbeat(10.0)

    assert watchdog.expired(9.9) is True
