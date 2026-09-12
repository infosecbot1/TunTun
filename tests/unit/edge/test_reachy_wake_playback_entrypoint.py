from __future__ import annotations

import asyncio
import io
import os
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.poc.framing import PttInputMode, PttSessionOutcome

from tests.fixtures.reachy_a05_commissioning import valid_runtime

TURN_ID = UUID("65000000-0000-4000-8000-abcdef000001")
ACTIVE_BUNDLE_SHA256 = "b" * 64
EXECUTABLE_PATH = (
    f"/home/owner/.local/share/tuntun/reachy-a05/generations/{ACTIVE_BUNDLE_SHA256}/bin/python"
)
EXECUTABLE_SHA256 = "c" * 64
FUTURE_EXPIRY = datetime(2099, 1, 1, tzinfo=UTC)


def _private_args(
    *,
    turn_id: str = str(TURN_ID),
    state_generation: str = "3",
    active_bundle_sha256: str = ACTIVE_BUNDLE_SHA256,
    executable_path: str = EXECUTABLE_PATH,
    executable_sha256: str = EXECUTABLE_SHA256,
) -> list[str]:
    return [
        "--turn-id",
        turn_id,
        "--state-generation",
        state_generation,
        "--active-bundle-sha256",
        active_bundle_sha256,
        "--executable-path",
        executable_path,
        "--executable-sha256",
        executable_sha256,
    ]


def _active_deployment(
    *,
    state_generation: int = 3,
    input_mode: PttInputMode = PttInputMode.REACHY_LOCAL,
    active_bundle_sha256: str = ACTIVE_BUNDLE_SHA256,
    executable_path: str = EXECUTABLE_PATH,
    executable_sha256: str = EXECUTABLE_SHA256,
) -> Any:
    from tuntun_edge.bootstrap.ptt import ActiveReachyPttDeployment

    return ActiveReachyPttDeployment(
        state_generation=state_generation,
        active_bundle_sha256=active_bundle_sha256,
        input_mode=input_mode,
        runtime=valid_runtime(),
        expires_at=FUTURE_EXPIRY,
        remote_root="/home/owner/.local/share/tuntun/reachy-a05",
        executable_path=executable_path,
        executable_sha256=executable_sha256,
    )


@contextmanager
def _ack_pipe(monkeypatch: pytest.MonkeyPatch) -> Iterator[int]:
    read_fd, write_fd = os.pipe()
    os.set_blocking(read_fd, False)
    monkeypatch.setenv("TUNTUN_REACHY_PTT_LAUNCH_ACK_FD", str(write_fd))
    try:
        yield read_fd
    finally:
        for descriptor in (read_fd, write_fd):
            with suppress(OSError):
                os.close(descriptor)


class _Runtime:
    def __init__(self, events: list[str], *, fail: bool = False) -> None:
        self.events = events
        self.fail = fail

    async def run_until_idle(self) -> None:
        self.events.append("run")
        if self.fail:
            raise RuntimeError("secret runtime failure")


class _PlaybackMediaDouble:
    async def open_capture(self, *, output_format: object, max_frame_bytes: int) -> None:
        del output_format, max_frame_bytes
        raise AssertionError("wake playback production runtime must not open capture")

    async def read_capture(self) -> bytes | None:
        raise AssertionError("wake playback production runtime must not read capture")

    async def close_capture(self) -> bool:
        raise AssertionError("wake playback production runtime must not close capture")

    async def open_playback(self, *, input_format: object) -> None:
        del input_format

    async def write_playback(self, pcm: bytes) -> None:
        del pcm

    async def close_playback(self) -> bool:
        return True

    async def stop_recording(self) -> bool:
        return True

    async def stop_playback(self) -> bool:
        return True

    async def stop_motion(self) -> bool:
        return True

    async def disable_audio_reactive(self) -> bool:
        return True


class _WakePlaybackSdkDouble:
    def __init__(
        self,
        events: list[str],
        *,
        qualify_error: BaseException | None = None,
        cleanup_complete: bool = True,
        cleanup_blocks: bool = False,
    ) -> None:
        self.events = events
        self.media = _PlaybackMediaDouble()
        self.qualify_error = qualify_error
        self.cleanup_complete = cleanup_complete
        self.cleanup_blocks = cleanup_blocks
        self.cleanup_started = asyncio.Event()

    async def qualify_for_wake_unsupervised(self) -> None:
        self.events.append("qualify")
        if self.qualify_error is not None:
            raise self.qualify_error

    async def cleanup_once(self) -> object:
        from tuntun_edge.adapters.reachy.local_sdk import ReachyLocalCleanupReceipt

        self.events.append("cleanup")
        self.cleanup_started.set()
        if self.cleanup_blocks:
            await asyncio.Event().wait()
        return ReachyLocalCleanupReceipt(
            new_capture_rejected=True,
            recording_stopped=True,
            playback_stopped=self.cleanup_complete,
            motion_stopped=True,
            audio_reactive_disabled=True,
            owned_buffers_cleared=True,
        )


class _WakePlaybackTransportDouble:
    async def receive(self, max_bytes: int) -> bytes:
        del max_bytes
        return b""

    async def send(self, frame: bytes) -> None:
        del frame

    async def close(self) -> None:
        return None


def _install_wake_playback_runtime_doubles(
    monkeypatch: pytest.MonkeyPatch,
    *,
    events: list[str],
    sdk: _WakePlaybackSdkDouble,
    outcome: PttSessionOutcome | BaseException = PttSessionOutcome.COMPLETED,
) -> None:
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap

    def sdk_factory(*, expected_runtime: object) -> _WakePlaybackSdkDouble:
        assert expected_runtime == valid_runtime()
        events.append("sdk_factory")
        return sdk

    class SessionDouble:
        def __init__(self, **kwargs: object) -> None:
            events.append("session_factory")
            assert set(kwargs) == {
                "turn_id",
                "media",
                "transport",
                "playback_buffer",
                "clock",
                "task_spawner",
            }
            assert kwargs["turn_id"] == TURN_ID
            assert kwargs["media"] is sdk.media
            assert isinstance(kwargs["transport"], _WakePlaybackTransportDouble)
            assert hasattr(kwargs["playback_buffer"], "clear")
            assert hasattr(kwargs["clock"], "sleep_until")
            assert hasattr(kwargs["task_spawner"], "start")

        async def run(self) -> PttSessionOutcome:
            events.append("session.run")
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome

    monkeypatch.setattr(
        ptt_bootstrap,
        "build_production_reachy_local_sdk_adapter",
        sdk_factory,
    )
    monkeypatch.setattr(
        ptt_bootstrap,
        "ProductionStdioPttTransport",
        _WakePlaybackTransportDouble,
    )
    monkeypatch.setattr(
        ptt_bootstrap,
        "ReachyWakePlaybackSession",
        SessionDouble,
        raising=False,
    )


def test_parse_private_wake_playback_invocation_accepts_exact_canonical_argv() -> None:
    from tuntun_edge.bootstrap.ptt import parse_private_wake_playback_invocation

    invocation = parse_private_wake_playback_invocation(_private_args())

    assert invocation.turn_id == TURN_ID
    assert invocation.state_generation == 3
    assert invocation.active_bundle_sha256 == ACTIVE_BUNDLE_SHA256
    assert invocation.executable_path == EXECUTABLE_PATH
    assert invocation.executable_sha256 == EXECUTABLE_SHA256


@pytest.mark.parametrize(
    "argv",
    (
        _private_args()[:-2],
        [*_private_args(), "--extra", "1"],
        [
            "--turn-id",
            str(TURN_ID),
            "--turn-id",
            "3",
            "--active-bundle-sha256",
            ACTIVE_BUNDLE_SHA256,
            "--executable-path",
            EXECUTABLE_PATH,
            "--executable-sha256",
            EXECUTABLE_SHA256,
        ],
        [
            "--turn-id",
            str(TURN_ID),
            "--input-mode",
            "reachy_local",
            *_private_args()[2:],
        ],
        _private_args(turn_id=str(TURN_ID).upper()),
        _private_args(state_generation="0"),
        _private_args(state_generation="01"),
        _private_args(state_generation=str(2**53)),
    ),
)
def test_parse_private_wake_playback_invocation_rejects_invalid_argv(argv: list[str]) -> None:
    from tuntun_edge.bootstrap.ptt import (
        ReachyProductionPttError,
        parse_private_wake_playback_invocation,
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        parse_private_wake_playback_invocation(argv)


def test_wake_playback_main_validates_bound_deployment_before_runtime_construction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.cli import wake_playback

    events: list[str] = []

    def runtime_factory(**_kwargs: object) -> _Runtime:
        events.append("factory")
        return _Runtime(events)

    stderr = io.StringIO()
    code = wake_playback.main(
        argv=_private_args(),
        stderr=stderr,
        state_reader=lambda: _active_deployment(input_mode=PttInputMode.CORE_TERMINAL_TOGGLE),
        runtime_factory=runtime_factory,
    )

    assert code == 70
    assert stderr.getvalue() == "wake-playback-runtime-rejected\n"
    assert events == []


@pytest.mark.parametrize("opt_in", (None, "0", "true", " 1"))
def test_wake_playback_main_requires_exact_hardware_opt_in_before_state_or_binding_probe(
    monkeypatch: pytest.MonkeyPatch,
    opt_in: str | None,
) -> None:
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap
    from tuntun_edge.cli import wake_playback

    events: list[str] = []

    if opt_in is None:
        monkeypatch.delenv("TUNTUN_ALLOW_REACHY_HARDWARE", raising=False)
    else:
        monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", opt_in)

    class ForbiddenStateReader:
        def __init__(self) -> None:
            events.append("state-reader-init")

        def read(self) -> object:
            events.append("state-reader-read")
            return _active_deployment()

    def forbidden_binding_probe(*_args: object, **_kwargs: object) -> None:
        events.append("deployment-executable-binding")
        raise AssertionError("wake playback must not probe deployment binding without opt-in")

    def forbidden_runtime_factory(**_kwargs: object) -> object:
        events.append("runtime-factory")
        raise AssertionError("wake playback runtime must not be built without opt-in")

    monkeypatch.setattr(ptt_bootstrap, "ActiveReachyPttStateReader", ForbiddenStateReader)
    monkeypatch.setattr(
        ptt_bootstrap,
        "require_bound_wake_playback_deployment",
        forbidden_binding_probe,
    )
    monkeypatch.setattr(
        ptt_bootstrap,
        "build_production_wake_playback_runtime",
        forbidden_runtime_factory,
    )

    stderr = io.StringIO()
    code = wake_playback.main(argv=_private_args(), stderr=stderr)

    assert code == 70
    assert stderr.getvalue() == "wake-playback-runtime-rejected\n"
    assert events == []


@pytest.mark.parametrize(
    "deployment_overrides",
    (
        {"state_generation": 4},
        {"active_bundle_sha256": "d" * 64},
        {
            "executable_path": (
                f"/home/owner/.local/share/tuntun/reachy-a05/generations/{'d' * 64}/bin/python"
            )
        },
        {"executable_sha256": "e" * 64},
    ),
)
def test_wake_playback_main_rejects_deployment_drift_before_runtime_construction(
    deployment_overrides: dict[str, Any],
) -> None:
    from tuntun_edge.cli import wake_playback

    events: list[str] = []

    def runtime_factory(**_kwargs: object) -> _Runtime:
        events.append("factory")
        return _Runtime(events)

    stderr = io.StringIO()
    code = wake_playback.main(
        argv=_private_args(),
        stderr=stderr,
        state_reader=lambda: _active_deployment(**deployment_overrides),
        runtime_factory=runtime_factory,
    )

    assert code == 70
    assert stderr.getvalue() == "wake-playback-runtime-rejected\n"
    assert events == []


def test_wake_playback_main_acknowledges_after_runtime_construction_before_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.cli import wake_playback

    events: list[str] = []

    def runtime_factory(**kwargs: object) -> _Runtime:
        assert set(kwargs) == {"deployment", "invocation"}
        events.append("factory")
        return _Runtime(events)

    with _ack_pipe(monkeypatch) as read_fd:
        stderr = io.StringIO()
        code = wake_playback.main(
            argv=_private_args(),
            stderr=stderr,
            state_reader=lambda: _active_deployment(),
            runtime_factory=runtime_factory,
        )
        ack = os.read(read_fd, 1)

    assert code == 0
    assert stderr.getvalue() == ""
    assert ack == b"\x00"
    assert events == ["factory", "run"]


@pytest.mark.parametrize("failure", ("construct", "run"))
def test_wake_playback_main_reports_generic_stderr_on_construction_and_run_errors(
    failure: str,
) -> None:
    from tuntun_edge.cli import wake_playback

    events: list[str] = []

    def runtime_factory(**_kwargs: object) -> _Runtime:
        events.append("factory")
        if failure == "construct":
            raise RuntimeError("secret constructor failure")
        return _Runtime(events, fail=True)

    stderr = io.StringIO()
    code = wake_playback.main(
        argv=_private_args(),
        stderr=stderr,
        state_reader=lambda: _active_deployment(),
        runtime_factory=runtime_factory,
    )

    assert code == 70
    assert stderr.getvalue() == "wake-playback-runtime-rejected\n"
    expected_events = ["factory"] if failure == "construct" else ["factory", "run"]
    assert events == expected_events


def test_production_wake_playback_runtime_builds_trusted_playback_only_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap.ptt import (
        build_production_wake_playback_runtime,
        parse_private_wake_playback_invocation,
    )

    events: list[str] = []
    sdk = _WakePlaybackSdkDouble(events)
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    _install_wake_playback_runtime_doubles(monkeypatch, events=events, sdk=sdk)

    runtime = build_production_wake_playback_runtime(
        deployment=_active_deployment(),
        invocation=parse_private_wake_playback_invocation(_private_args()),
    )

    assert events == ["sdk_factory", "qualify", "session_factory"]
    asyncio.run(runtime.run_until_idle())
    assert events == ["sdk_factory", "qualify", "session_factory", "session.run", "cleanup"]


def test_production_wake_playback_runtime_requires_hardware_opt_in_before_sdk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap
    from tuntun_edge.bootstrap.ptt import (
        ReachyProductionPttError,
        build_production_wake_playback_runtime,
        parse_private_wake_playback_invocation,
    )

    events: list[str] = []

    def forbidden_sdk_factory(*, expected_runtime: object) -> object:
        del expected_runtime
        events.append("sdk_factory")
        raise AssertionError("SDK must not be constructed without hardware opt-in")

    monkeypatch.setattr(
        ptt_bootstrap,
        "build_production_reachy_local_sdk_adapter",
        forbidden_sdk_factory,
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        build_production_wake_playback_runtime(
            deployment=_active_deployment(),
            invocation=parse_private_wake_playback_invocation(_private_args()),
        )

    assert events == []


@pytest.mark.parametrize(
    "deployment_overrides",
    (
        {"state_generation": 4},
        {"active_bundle_sha256": "d" * 64},
        {
            "executable_path": (
                f"/home/owner/.local/share/tuntun/reachy-a05/generations/{'d' * 64}/bin/python"
            )
        },
        {"executable_sha256": "e" * 64},
        {"input_mode": PttInputMode.CORE_TERMINAL_TOGGLE},
    ),
)
def test_production_wake_playback_runtime_revalidates_exact_invocation_before_sdk(
    monkeypatch: pytest.MonkeyPatch,
    deployment_overrides: dict[str, Any],
) -> None:
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap
    from tuntun_edge.bootstrap.ptt import (
        ReachyProductionPttError,
        build_production_wake_playback_runtime,
        parse_private_wake_playback_invocation,
    )

    events: list[str] = []

    def forbidden_sdk_factory(*, expected_runtime: object) -> object:
        del expected_runtime
        events.append("sdk_factory")
        raise AssertionError("SDK must not be constructed for drifted deployment")

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(
        ptt_bootstrap,
        "build_production_reachy_local_sdk_adapter",
        forbidden_sdk_factory,
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        build_production_wake_playback_runtime(
            deployment=_active_deployment(**deployment_overrides),
            invocation=parse_private_wake_playback_invocation(_private_args()),
        )

    assert events == []


def test_production_wake_playback_runtime_sanitizes_sdk_qualification_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap.ptt import (
        ReachyProductionPttError,
        build_production_wake_playback_runtime,
        parse_private_wake_playback_invocation,
    )

    events: list[str] = []
    sdk = _WakePlaybackSdkDouble(events, qualify_error=RuntimeError("secret sdk detail"))
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    _install_wake_playback_runtime_doubles(monkeypatch, events=events, sdk=sdk)

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$") as raised:
        build_production_wake_playback_runtime(
            deployment=_active_deployment(),
            invocation=parse_private_wake_playback_invocation(_private_args()),
        )

    assert events == ["sdk_factory", "qualify", "cleanup"]
    rendered = f"{raised.value!s} {raised.value!r}"
    assert "secret" not in rendered
    assert raised.value.__cause__ is None


def test_production_wake_playback_runtime_rejects_non_completed_outcome_and_cleans_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap.ptt import (
        ReachyProductionPttError,
        build_production_wake_playback_runtime,
        parse_private_wake_playback_invocation,
    )

    events: list[str] = []
    sdk = _WakePlaybackSdkDouble(events)
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    _install_wake_playback_runtime_doubles(
        monkeypatch,
        events=events,
        sdk=sdk,
        outcome=PttSessionOutcome.PEER_CLOSED,
    )
    runtime = build_production_wake_playback_runtime(
        deployment=_active_deployment(),
        invocation=parse_private_wake_playback_invocation(_private_args()),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        asyncio.run(runtime.run_until_idle())

    assert events.count("session.run") == 1
    assert events.count("cleanup") == 1


def test_production_wake_playback_runtime_preserves_cancellation_after_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap.ptt import (
        build_production_wake_playback_runtime,
        parse_private_wake_playback_invocation,
    )

    events: list[str] = []
    sdk = _WakePlaybackSdkDouble(events)
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    _install_wake_playback_runtime_doubles(
        monkeypatch,
        events=events,
        sdk=sdk,
        outcome=asyncio.CancelledError(),
    )
    runtime = build_production_wake_playback_runtime(
        deployment=_active_deployment(),
        invocation=parse_private_wake_playback_invocation(_private_args()),
    )

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(runtime.run_until_idle())

    assert events.count("session.run") == 1
    assert events.count("cleanup") == 1


def test_production_wake_playback_runtime_sanitizes_session_failure_after_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap.ptt import (
        ReachyProductionPttError,
        build_production_wake_playback_runtime,
        parse_private_wake_playback_invocation,
    )

    events: list[str] = []
    sdk = _WakePlaybackSdkDouble(events)
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    _install_wake_playback_runtime_doubles(
        monkeypatch,
        events=events,
        sdk=sdk,
        outcome=RuntimeError("secret session detail"),
    )
    runtime = build_production_wake_playback_runtime(
        deployment=_active_deployment(),
        invocation=parse_private_wake_playback_invocation(_private_args()),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$") as raised:
        asyncio.run(runtime.run_until_idle())

    assert events.count("cleanup") == 1
    rendered = f"{raised.value!s} {raised.value!r}"
    assert "secret" not in rendered
    assert raised.value.__cause__ is None


def test_production_wake_playback_runtime_bounds_hanging_sdk_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap import ptt as ptt_bootstrap
    from tuntun_edge.bootstrap.ptt import (
        ReachyProductionPttError,
        build_production_wake_playback_runtime,
        parse_private_wake_playback_invocation,
    )

    events: list[str] = []
    sdk = _WakePlaybackSdkDouble(events, cleanup_blocks=True)
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(ptt_bootstrap, "ENTRYPOINT_CLEANUP_TIMEOUT_SECONDS", 0.01)
    _install_wake_playback_runtime_doubles(monkeypatch, events=events, sdk=sdk)
    runtime = build_production_wake_playback_runtime(
        deployment=_active_deployment(),
        invocation=parse_private_wake_playback_invocation(_private_args()),
    )

    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        asyncio.run(asyncio.wait_for(runtime.run_until_idle(), timeout=0.5))

    assert events.count("cleanup") == 1


def test_production_wake_playback_runtime_run_lifecycle_is_one_shot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_edge.bootstrap.ptt import (
        ReachyProductionPttError,
        build_production_wake_playback_runtime,
        parse_private_wake_playback_invocation,
    )

    events: list[str] = []
    sdk = _WakePlaybackSdkDouble(events)
    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    _install_wake_playback_runtime_doubles(monkeypatch, events=events, sdk=sdk)
    runtime = build_production_wake_playback_runtime(
        deployment=_active_deployment(),
        invocation=parse_private_wake_playback_invocation(_private_args()),
    )

    asyncio.run(runtime.run_until_idle())
    with pytest.raises(ReachyProductionPttError, match="^reachy-ptt-rejected$"):
        asyncio.run(runtime.run_until_idle())

    assert events.count("session.run") == 1
    assert events.count("cleanup") == 1
