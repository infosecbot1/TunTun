from __future__ import annotations

import asyncio
import contextlib
import inspect
import os
import sys
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Final, Protocol, TextIO, cast

if TYPE_CHECKING:
    from tuntun_edge.bootstrap.ptt import ActiveReachyPttDeployment, ReachyWakePlaybackInvocation

GENERIC_WAKE_PLAYBACK_ERROR: Final = "wake-playback-runtime-rejected"
WAKE_PLAYBACK_LAUNCH_ACK_FD_ENV: Final = "TUNTUN_REACHY_PTT_LAUNCH_ACK_FD"
WAKE_PLAYBACK_LAUNCH_ACK_BYTE: Final = b"\x00"


class _WakePlaybackRuntimePort(Protocol):
    async def run_until_idle(self) -> None: ...


class _WakePlaybackRuntimeFactory(Protocol):
    def __call__(
        self,
        *,
        deployment: ActiveReachyPttDeployment,
        invocation: ReachyWakePlaybackInvocation,
    ) -> _WakePlaybackRuntimePort: ...


def main(
    argv: Sequence[str] | None = None,
    *,
    stderr: TextIO | None = None,
    state_reader: Callable[[], ActiveReachyPttDeployment] | None = None,
    runtime_factory: _WakePlaybackRuntimeFactory | None = None,
) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    error_stream = sys.stderr if stderr is None else stderr
    try:
        from tuntun_edge.bootstrap.ptt import (
            ActiveReachyPttStateReader,
            ReachyProductionPttError,
            build_production_wake_playback_runtime,
            parse_private_wake_playback_invocation,
            require_bound_wake_playback_deployment,
        )
        from tuntun_edge.config import load_edge_config

        invocation = parse_private_wake_playback_invocation(args)
        if state_reader is None and load_edge_config(os.environ).reachy.allow_hardware is not True:
            raise ReachyProductionPttError
        deployment = ActiveReachyPttStateReader().read() if state_reader is None else state_reader()
        require_bound_wake_playback_deployment(deployment, invocation)
        runtime = _require_runtime(
            build_production_wake_playback_runtime(
                deployment=deployment,
                invocation=invocation,
            )
            if runtime_factory is None
            else runtime_factory(deployment=deployment, invocation=invocation)
        )
        _acknowledge_private_dispatcher_launch()
        asyncio.run(runtime.run_until_idle())
    except KeyboardInterrupt:
        _emit_generic_error(error_stream)
        return 130
    except asyncio.CancelledError:
        _emit_generic_error(error_stream)
        return 70
    except Exception:
        _emit_generic_error(error_stream)
        return 70
    return 0


def wake_playback() -> None:
    """Run the private robot-local wake-playback runtime with no public parameters."""
    import typer

    raise typer.Exit(code=main(argv=[]))


def _require_runtime(runtime: object) -> _WakePlaybackRuntimePort:
    if not inspect.iscoroutinefunction(getattr(runtime, "run_until_idle", None)):
        raise RuntimeError("invalid wake playback runtime")
    return cast(_WakePlaybackRuntimePort, runtime)


def _emit_generic_error(error_stream: TextIO) -> None:
    error_stream.write(f"{GENERIC_WAKE_PLAYBACK_ERROR}\n")
    error_stream.flush()


def _acknowledge_private_dispatcher_launch() -> None:
    raw_fd = os.environ.pop(WAKE_PLAYBACK_LAUNCH_ACK_FD_ENV, None)
    if raw_fd is None:
        return
    if not raw_fd.isascii() or not raw_fd.isdecimal():
        raise SystemExit(70)
    ack_fd = int(raw_fd)
    if ack_fd <= 2:
        raise SystemExit(70)
    try:
        written = os.write(ack_fd, WAKE_PLAYBACK_LAUNCH_ACK_BYTE)
    except OSError:
        raise SystemExit(70) from None
    finally:
        with contextlib.suppress(OSError):
            os.close(ack_fd)
    if written != len(WAKE_PLAYBACK_LAUNCH_ACK_BYTE):
        raise SystemExit(70)


if __name__ == "__main__":
    raise SystemExit(main())
