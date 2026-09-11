from __future__ import annotations

import asyncio
import contextlib
import os
import sys
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Final, TextIO, TypeAlias

if TYPE_CHECKING:
    from tuntun_edge.bootstrap.ptt import ProductionReachyPttEntrypoint

GENERIC_PTT_ERROR: Final = "reachy-ptt-rejected"
PTT_LAUNCH_ACK_FD_ENV: Final = "TUNTUN_REACHY_PTT_LAUNCH_ACK_FD"
PTT_LAUNCH_ACK_BYTE: Final = b"\x00"

EntrypointFactory: TypeAlias = Callable[  # noqa: UP040 -- edge supports Python 3.11.
    [], "ProductionReachyPttEntrypoint"
]


def _acknowledge_private_dispatcher_launch() -> None:
    raw_fd = os.environ.pop(PTT_LAUNCH_ACK_FD_ENV, None)
    if raw_fd is None:
        return
    if not raw_fd.isascii() or not raw_fd.isdecimal():
        raise SystemExit(70)
    ack_fd = int(raw_fd)
    if ack_fd <= 2:
        raise SystemExit(70)
    try:
        written = os.write(ack_fd, PTT_LAUNCH_ACK_BYTE)
    except OSError:
        raise SystemExit(70) from None
    finally:
        with contextlib.suppress(OSError):
            os.close(ack_fd)
    if written != len(PTT_LAUNCH_ACK_BYTE):
        raise SystemExit(70)


def main(
    argv: Sequence[str] | None = None,
    *,
    stderr: TextIO | None = None,
    entrypoint_factory: EntrypointFactory | None = None,
) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    error_stream = sys.stderr if stderr is None else stderr
    try:
        from tuntun_contracts.poc.framing import PttSessionOutcome

        from tuntun_edge.bootstrap.ptt import (
            ProductionReachyPttEntrypoint,
            parse_private_invocation,
        )

        invocation = parse_private_invocation(args)
        entrypoint = (
            ProductionReachyPttEntrypoint() if entrypoint_factory is None else entrypoint_factory()
        )
        outcome = asyncio.run(
            entrypoint.run(
                invocation,
                ready_callback=_acknowledge_private_dispatcher_launch,
            )
        )
    except KeyboardInterrupt:
        _emit_generic_error(error_stream)
        return 130
    except asyncio.CancelledError:
        _emit_generic_error(error_stream)
        return 70
    except Exception:
        _emit_generic_error(error_stream)
        return 70
    return 0 if outcome is PttSessionOutcome.COMPLETED else 1


def ptt() -> None:
    """Run the private robot-local PTT entrypoint with no public parameters."""
    import typer

    raise typer.Exit(code=main(argv=[]))


def _emit_generic_error(error_stream: TextIO) -> None:
    error_stream.write(f"{GENERIC_PTT_ERROR}\n")
    error_stream.flush()


if __name__ == "__main__":
    raise SystemExit(main())
