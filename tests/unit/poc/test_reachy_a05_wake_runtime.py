from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

import pytest
import tuntun_core.adapters.reachy.production_wake as production_wake
from tuntun_contracts.poc.framing import (
    TRANSPORT_AUDIO_FORMAT,
    PttInputMode,
    PttSessionOutcome,
)
from tuntun_core.adapters.reachy.production_ptt import ReachyLiveVoiceTurn
from tuntun_core.adapters.reachy.production_wake import (
    ReachyA05WakeRuntime,
    ReachyWakeError,
)
from tuntun_core.services.poc.ports import CapturedTurn, CapturedTurnError

from tests.fixtures.reachy_a05_commissioning import (
    deployment_for_status,
    private_repository,
    publish_state_with_status,
    state_for_repository,
    valid_expectation,
)

TURN_ID = UUID("6a000000-0000-4000-8000-abcdef000001")


class _FatalSignal(BaseException):
    pass


def _captured(generation: int) -> tuple[CapturedTurn, bytearray]:
    pcm = bytearray(b"\x01\x00" * 160)
    return (
        CapturedTurn.take_ownership(
            turn_id=TURN_ID,
            audio_format=TRANSPORT_AUDIO_FORMAT,
            pcm=pcm,
            handoff_generation=generation,
        ),
        pcm,
    )


class _PlaybackBridge:
    def __init__(
        self,
        events: list[str],
        *,
        close_error: BaseException | None = None,
    ) -> None:
        self._events = events
        self._close_error = close_error
        self.close_calls = 0

    async def close(self) -> None:
        self._events.append("playback.close")
        self.close_calls += 1
        if self._close_error is not None:
            raise self._close_error


class _Pipeline:
    def __init__(self, clock: object) -> None:
        self.clock = clock

    def run(self, _captured: CapturedTurn) -> AsyncIterator[object]:
        raise AssertionError("mock supervisor owns pipeline execution")

    async def observe_quarantine(self, *, deadline: float) -> bool:
        del deadline
        return True


class _Cancellation:
    async def close_active_transport(self, *, turn_id: UUID) -> None:
        del turn_id


@pytest.mark.asyncio
async def test_wake_runtime_composes_one_capture_into_bound_playback_and_provider(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_wake.ReachyA05StateStatus.ACTIVE)
    captured_turn, pcm = _captured(active.deployment.state_generation)
    events: list[str] = []
    observed: dict[str, object] = {}
    playback = _PlaybackBridge(events)

    def process_factory(*_args: object, **_kwargs: object) -> None:
        return None

    async def capture(*args: object, **kwargs: object) -> CapturedTurn:
        events.append("wake.capture")
        observed["capture_args"] = args
        observed["capture_kwargs"] = kwargs
        return captured_turn

    async def connect_playback(*args: object, **kwargs: object) -> _PlaybackBridge:
        events.append("playback.connect")
        observed["playback_args"] = args
        observed["playback_kwargs"] = kwargs
        return playback

    finalized: list[PttSessionOutcome | None] = []

    async def finalize(outcome: PttSessionOutcome | None) -> None:
        events.append("provider.finalize")
        finalized.append(outcome)

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(
            self,
            *,
            turn_id: UUID,
            bridge: object,
        ) -> AsyncIterator[None]:
            events.append("safety.bind")
            observed["safety_turn_id"] = turn_id
            observed["safety_bridge"] = bridge
            try:
                yield
            finally:
                events.append("safety.release")

        async def open(self, *, turn_id: UUID, clock: object) -> ReachyLiveVoiceTurn:
            events.append("provider.open")
            observed["provider_turn_id"] = turn_id
            observed["provider_clock"] = clock
            return ReachyLiveVoiceTurn(
                pipeline=_Pipeline(clock),  # type: ignore[arg-type]
                provider_cancellation=_Cancellation(),
                finalizer=finalize,
            )

    class Supervisor:
        def __init__(self, **kwargs: object) -> None:
            events.append("supervisor.init")
            observed["supervisor_kwargs"] = kwargs

        async def run(self, captured: CapturedTurn) -> PttSessionOutcome:
            events.append("supervisor.run")
            observed["supervisor_captured"] = captured
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(production_wake.SshWakeBridge, "capture", capture)
    monkeypatch.setattr(production_wake.SshWakePlaybackBridge, "connect", connect_playback)
    monkeypatch.setattr(production_wake, "CoreWakePlaybackSupervisor", Supervisor)

    result = await ReachyA05WakeRuntime(
        repository,
        process_factory=process_factory,  # type: ignore[arg-type]
    ).run_live_cloud_turn(Factory())

    assert result is PttSessionOutcome.COMPLETED
    assert observed["capture_args"] == (repository,)
    capture_kwargs = observed["capture_kwargs"]
    assert capture_kwargs["expectation"] == valid_expectation(active)
    assert capture_kwargs["process_factory"] is process_factory
    assert type(capture_kwargs["operation_id"]) is UUID
    assert observed["playback_args"] == (repository,)
    playback_kwargs = observed["playback_kwargs"]
    assert playback_kwargs["turn_id"] == TURN_ID
    assert playback_kwargs["expected_state_generation"] == active.deployment.state_generation
    assert playback_kwargs["expectation"] == valid_expectation(active)
    assert playback_kwargs["process_factory"] is process_factory
    assert type(playback_kwargs["operation_id"]) is UUID
    assert observed["provider_turn_id"] == TURN_ID
    assert observed["safety_turn_id"] == TURN_ID
    assert observed["safety_bridge"] is playback
    assert observed["supervisor_captured"] is captured_turn
    supervisor_kwargs = observed["supervisor_kwargs"]
    assert supervisor_kwargs["bridge"] is playback
    assert supervisor_kwargs["pipeline"].clock is observed["provider_clock"]
    assert supervisor_kwargs["clock"] is observed["provider_clock"]
    assert finalized == [PttSessionOutcome.COMPLETED]
    assert pcm == bytearray()
    assert playback.close_calls == 1
    assert events == [
        "wake.capture",
        "playback.connect",
        "safety.bind",
        "provider.open",
        "supervisor.init",
        "supervisor.run",
        "provider.finalize",
        "playback.close",
        "safety.release",
    ]


@pytest.mark.asyncio
async def test_wake_runtime_rejects_state_drift_before_playback_or_provider_open(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_wake.ReachyA05StateStatus.ACTIVE)
    drifted = state_for_repository(
        repository,
        deployment=deployment_for_status(
            generation=active.deployment.state_generation + 1,
            status=production_wake.ReachyA05StateStatus.ACTIVE,
        ),
    )
    states = iter((active, drifted))
    monkeypatch.setattr(repository, "observe_current_bound_state", lambda: next(states))
    captured_turn, pcm = _captured(active.deployment.state_generation)

    async def capture(*_args: object, **_kwargs: object) -> CapturedTurn:
        return captured_turn

    async def forbidden_playback(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("playback must not open after authority drift")

    class Factory:
        def bind_live_ptt_bridge(self, **_kwargs: object) -> object:
            raise AssertionError("provider safety binding must not open")

        async def open(self, **_kwargs: object) -> object:
            raise AssertionError("provider must not open")

    monkeypatch.setattr(production_wake.SshWakeBridge, "capture", capture)
    monkeypatch.setattr(
        production_wake.SshWakePlaybackBridge,
        "connect",
        forbidden_playback,
    )

    with pytest.raises(ReachyWakeError, match="^reachy-wake-rejected$"):
        await ReachyA05WakeRuntime(repository).run_live_cloud_turn(Factory())

    assert pcm == bytearray()


@pytest.mark.asyncio
async def test_wake_runtime_rechecks_authority_after_playback_ready_before_provider(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_wake.ReachyA05StateStatus.ACTIVE)
    drifted = state_for_repository(
        repository,
        deployment=deployment_for_status(
            generation=active.deployment.state_generation + 1,
            status=production_wake.ReachyA05StateStatus.ACTIVE,
        ),
    )
    states = iter((active, active, drifted))
    monkeypatch.setattr(repository, "observe_current_bound_state", lambda: next(states))
    captured_turn, pcm = _captured(active.deployment.state_generation)
    events: list[str] = []
    playback = _PlaybackBridge(events)

    async def capture(*_args: object, **_kwargs: object) -> CapturedTurn:
        return captured_turn

    async def connect_playback(*_args: object, **_kwargs: object) -> _PlaybackBridge:
        events.append("playback.connect")
        return playback

    class Factory:
        def bind_live_ptt_bridge(self, **_kwargs: object) -> object:
            raise AssertionError("provider safety binding must not open after authority drift")

        async def open(self, **_kwargs: object) -> object:
            raise AssertionError("provider must not open after authority drift")

    monkeypatch.setattr(production_wake.SshWakeBridge, "capture", capture)
    monkeypatch.setattr(production_wake.SshWakePlaybackBridge, "connect", connect_playback)

    with pytest.raises(ReachyWakeError, match="^reachy-wake-rejected$"):
        await ReachyA05WakeRuntime(repository).run_live_cloud_turn(Factory())

    assert playback.close_calls == 1
    assert pcm == bytearray()
    assert events == ["playback.connect", "playback.close"]


@pytest.mark.asyncio
async def test_wake_runtime_rejects_nonlocal_deployment_before_capture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_wake.ReachyA05StateStatus.ACTIVE)
    nonlocal_state = active.model_copy(
        update={
            "deployment": active.deployment.model_copy(
                update={"ptt_input_mode": PttInputMode.CORE_TERMINAL_TOGGLE}
            )
        }
    )
    monkeypatch.setattr(repository, "observe_current_bound_state", lambda: nonlocal_state)

    async def forbidden_capture(*_args: object, **_kwargs: object) -> CapturedTurn:
        raise AssertionError("capture must not start for a nonlocal deployment")

    monkeypatch.setattr(production_wake.SshWakeBridge, "capture", forbidden_capture)

    with pytest.raises(ReachyWakeError, match="^reachy-wake-rejected$"):
        await ReachyA05WakeRuntime(repository).run_fake_turn()


@pytest.mark.asyncio
async def test_wake_runtime_preserves_cancellation_and_completes_owned_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_wake.ReachyA05StateStatus.ACTIVE)
    captured_turn, pcm = _captured(active.deployment.state_generation)
    events: list[str] = []
    playback = _PlaybackBridge(events)
    cancellation = asyncio.CancelledError()
    finalized: list[PttSessionOutcome | None] = []

    async def capture(*_args: object, **_kwargs: object) -> CapturedTurn:
        return captured_turn

    async def connect_playback(*_args: object, **_kwargs: object) -> _PlaybackBridge:
        return playback

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(self, **_kwargs: object) -> AsyncIterator[None]:
            events.append("safety.bind")
            try:
                yield
            finally:
                events.append("safety.release")

        async def open(self, *, turn_id: UUID, clock: object) -> ReachyLiveVoiceTurn:
            del turn_id

            async def finalize(outcome: PttSessionOutcome | None) -> None:
                events.append("provider.finalize")
                finalized.append(outcome)

            return ReachyLiveVoiceTurn(
                pipeline=_Pipeline(clock),  # type: ignore[arg-type]
                provider_cancellation=_Cancellation(),
                finalizer=finalize,
            )

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def run(self, _captured: CapturedTurn) -> PttSessionOutcome:
            raise cancellation

    monkeypatch.setattr(production_wake.SshWakeBridge, "capture", capture)
    monkeypatch.setattr(production_wake.SshWakePlaybackBridge, "connect", connect_playback)
    monkeypatch.setattr(production_wake, "CoreWakePlaybackSupervisor", Supervisor)

    with pytest.raises(asyncio.CancelledError) as raised:
        await ReachyA05WakeRuntime(repository).run_live_cloud_turn(Factory())

    assert raised.value is cancellation
    assert finalized == [None]
    assert playback.close_calls == 1
    assert pcm == bytearray()
    assert events == [
        "safety.bind",
        "provider.finalize",
        "playback.close",
        "safety.release",
    ]


@pytest.mark.asyncio
async def test_wake_runtime_maps_provider_open_failure_after_closing_playback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_wake.ReachyA05StateStatus.ACTIVE)
    captured_turn, pcm = _captured(active.deployment.state_generation)
    events: list[str] = []
    playback = _PlaybackBridge(events)

    async def capture(*_args: object, **_kwargs: object) -> CapturedTurn:
        return captured_turn

    async def connect_playback(*_args: object, **_kwargs: object) -> _PlaybackBridge:
        return playback

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(self, **_kwargs: object) -> AsyncIterator[None]:
            events.append("safety.bind")
            try:
                yield
            finally:
                events.append("safety.release")

        async def open(self, **_kwargs: object) -> ReachyLiveVoiceTurn:
            events.append("provider.open")
            raise RuntimeError("private provider detail")

    monkeypatch.setattr(production_wake.SshWakeBridge, "capture", capture)
    monkeypatch.setattr(production_wake.SshWakePlaybackBridge, "connect", connect_playback)

    with pytest.raises(ReachyWakeError, match="^reachy-wake-rejected$") as raised:
        await ReachyA05WakeRuntime(repository).run_live_cloud_turn(Factory())

    assert "private provider detail" not in repr(raised.value)
    assert playback.close_calls == 1
    assert pcm == bytearray()
    assert events == [
        "safety.bind",
        "provider.open",
        "playback.close",
        "safety.release",
    ]


@pytest.mark.asyncio
async def test_wake_runtime_clears_capture_when_playback_connect_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_wake.ReachyA05StateStatus.ACTIVE)
    captured_turn, pcm = _captured(active.deployment.state_generation)

    async def capture(*_args: object, **_kwargs: object) -> CapturedTurn:
        return captured_turn

    async def connect_playback(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError("private playback connection detail")

    monkeypatch.setattr(production_wake.SshWakeBridge, "capture", capture)
    monkeypatch.setattr(production_wake.SshWakePlaybackBridge, "connect", connect_playback)

    with pytest.raises(ReachyWakeError, match="^reachy-wake-rejected$") as raised:
        await ReachyA05WakeRuntime(repository).run_fake_turn()

    assert "private playback connection detail" not in repr(raised.value)
    assert pcm == bytearray()


@pytest.mark.asyncio
async def test_wake_runtime_never_reports_success_when_playback_close_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_wake.ReachyA05StateStatus.ACTIVE)
    captured_turn, pcm = _captured(active.deployment.state_generation)
    events: list[str] = []
    playback = _PlaybackBridge(events, close_error=RuntimeError("private close detail"))

    async def capture(*_args: object, **_kwargs: object) -> CapturedTurn:
        return captured_turn

    async def connect_playback(*_args: object, **_kwargs: object) -> _PlaybackBridge:
        return playback

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def run(self, _captured: CapturedTurn) -> PttSessionOutcome:
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(production_wake.SshWakeBridge, "capture", capture)
    monkeypatch.setattr(production_wake.SshWakePlaybackBridge, "connect", connect_playback)
    monkeypatch.setattr(production_wake, "CoreWakePlaybackSupervisor", Supervisor)

    with pytest.raises(ReachyWakeError, match="^reachy-wake-rejected$") as raised:
        await ReachyA05WakeRuntime(repository).run_fake_turn()

    assert "private close detail" not in repr(raised.value)
    assert playback.close_calls == 1
    assert pcm == bytearray()


@pytest.mark.asyncio
async def test_wake_runtime_rejects_overlapping_turn_before_second_capture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_wake.ReachyA05StateStatus.ACTIVE)
    captured_turn, pcm = _captured(active.deployment.state_generation)
    capture_started = asyncio.Event()
    release_capture = asyncio.Event()
    capture_calls = 0
    playback = _PlaybackBridge([])

    async def capture(*_args: object, **_kwargs: object) -> CapturedTurn:
        nonlocal capture_calls
        capture_calls += 1
        if capture_calls > 1:
            raise RuntimeError("second capture started")
        capture_started.set()
        await release_capture.wait()
        return captured_turn

    async def connect_playback(*_args: object, **_kwargs: object) -> _PlaybackBridge:
        return playback

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def run(self, _captured: CapturedTurn) -> PttSessionOutcome:
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(production_wake.SshWakeBridge, "capture", capture)
    monkeypatch.setattr(production_wake.SshWakePlaybackBridge, "connect", connect_playback)
    monkeypatch.setattr(production_wake, "CoreWakePlaybackSupervisor", Supervisor)
    runtime = ReachyA05WakeRuntime(repository)
    first = asyncio.create_task(runtime.run_fake_turn())
    await capture_started.wait()

    with pytest.raises(ReachyWakeError, match="^reachy-wake-rejected$"):
        await runtime.run_fake_turn()

    release_capture.set()
    assert await first is PttSessionOutcome.COMPLETED
    assert capture_calls == 1
    assert playback.close_calls == 1
    assert pcm == bytearray()


@pytest.mark.asyncio
async def test_wake_runtime_preserves_cleanup_scalar_fatal_after_safe_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_wake.ReachyA05StateStatus.ACTIVE)
    captured_turn, pcm = _captured(active.deployment.state_generation)
    events: list[str] = []
    playback = _PlaybackBridge(events)
    fatal = _FatalSignal()

    async def capture(*_args: object, **_kwargs: object) -> CapturedTurn:
        return captured_turn

    async def connect_playback(*_args: object, **_kwargs: object) -> _PlaybackBridge:
        return playback

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(self, **_kwargs: object) -> AsyncIterator[None]:
            events.append("safety.bind")
            try:
                yield
            finally:
                events.append("safety.release")

        async def open(self, *, turn_id: UUID, clock: object) -> ReachyLiveVoiceTurn:
            del turn_id

            async def finalize(_outcome: PttSessionOutcome | None) -> None:
                events.append("provider.finalize")
                raise fatal

            return ReachyLiveVoiceTurn(
                pipeline=_Pipeline(clock),  # type: ignore[arg-type]
                provider_cancellation=_Cancellation(),
                finalizer=finalize,
            )

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def run(self, _captured: CapturedTurn) -> PttSessionOutcome:
            raise RuntimeError("private supervisor detail")

    monkeypatch.setattr(production_wake.SshWakeBridge, "capture", capture)
    monkeypatch.setattr(production_wake.SshWakePlaybackBridge, "connect", connect_playback)
    monkeypatch.setattr(production_wake, "CoreWakePlaybackSupervisor", Supervisor)

    with pytest.raises(_FatalSignal) as raised:
        await ReachyA05WakeRuntime(repository).run_live_cloud_turn(Factory())

    assert raised.value is fatal
    assert playback.close_calls == 1
    assert pcm == bytearray()
    assert events == [
        "safety.bind",
        "provider.finalize",
        "playback.close",
        "safety.release",
    ]


def test_wake_error_and_consumed_capture_are_content_free() -> None:
    error = ReachyWakeError()

    assert str(error) == "reachy-wake-rejected"
    assert repr(error) == "ReachyWakeError()"
    captured, _pcm = _captured(3)
    captured.clear()
    with pytest.raises(CapturedTurnError, match="^captured-turn-unavailable$"):
        captured.claim_pcm()
