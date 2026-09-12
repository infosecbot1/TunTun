from __future__ import annotations

import io
import os
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from tuntun_contracts.poc.framing import PttInputMode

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
