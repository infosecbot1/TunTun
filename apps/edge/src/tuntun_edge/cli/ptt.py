from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable, Sequence
from typing import TextIO

import typer
from tuntun_contracts.poc.framing import PttSessionOutcome

from tuntun_edge.bootstrap.ptt import (
    GENERIC_PTT_ERROR,
    ProductionReachyPttEntrypoint,
    parse_private_invocation,
)

EntrypointFactory = Callable[[], ProductionReachyPttEntrypoint]


def main(
    argv: Sequence[str] | None = None,
    *,
    stderr: TextIO | None = None,
    entrypoint_factory: EntrypointFactory | None = None,
) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    error_stream = sys.stderr if stderr is None else stderr
    try:
        invocation = parse_private_invocation(args)
        entrypoint = (
            ProductionReachyPttEntrypoint() if entrypoint_factory is None else entrypoint_factory()
        )
        outcome = asyncio.run(entrypoint.run(invocation))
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
    raise typer.Exit(code=main(argv=[]))


def _emit_generic_error(error_stream: TextIO) -> None:
    error_stream.write(f"{GENERIC_PTT_ERROR}\n")
    error_stream.flush()


if __name__ == "__main__":
    raise SystemExit(main())
