from __future__ import annotations

import asyncio
import contextlib
import os
import sys
from collections.abc import Callable
from typing import Final, Protocol, TextIO

GENERIC_WAKE_ERROR: Final = "wake-runtime-rejected"
WAKE_LAUNCH_ACK_FD_ENV: Final = "TUNTUN_REACHY_PTT_LAUNCH_ACK_FD"
WAKE_LAUNCH_ACK_BYTE: Final = b"\x00"


class _WakeRuntimePort(Protocol):
    async def run_until_idle(self) -> None: ...


def build_production_wake_runtime() -> _WakeRuntimePort:
    from tuntun_edge.bootstrap.wake import build_production_wake_runtime as factory

    return factory()


def main(
    *,
    stderr: TextIO | None = None,
    runtime_factory: Callable[[], _WakeRuntimePort] | None = None,
) -> int:
    error_stream = sys.stderr if stderr is None else stderr
    try:
        runtime = build_production_wake_runtime() if runtime_factory is None else runtime_factory()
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


def wake() -> None:
    """Run the production local wake/stop/VAD runtime with no public parameters."""
    import typer

    raise typer.Exit(code=main())


def _emit_generic_error(error_stream: TextIO) -> None:
    error_stream.write(f"{GENERIC_WAKE_ERROR}\n")
    error_stream.flush()


def _acknowledge_private_dispatcher_launch() -> None:
    raw_fd = os.environ.pop(WAKE_LAUNCH_ACK_FD_ENV, None)
    if raw_fd is None:
        return
    if not raw_fd.isascii() or not raw_fd.isdecimal():
        raise SystemExit(70)
    ack_fd = int(raw_fd)
    if ack_fd <= 2:
        raise SystemExit(70)
    try:
        written = os.write(ack_fd, WAKE_LAUNCH_ACK_BYTE)
    except OSError:
        raise SystemExit(70) from None
    finally:
        with contextlib.suppress(OSError):
            os.close(ack_fd)
    if written != len(WAKE_LAUNCH_ACK_BYTE):
        raise SystemExit(70)


if __name__ == "__main__":
    raise SystemExit(main())
