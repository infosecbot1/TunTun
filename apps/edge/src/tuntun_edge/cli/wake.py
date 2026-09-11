from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable
from typing import Protocol, TextIO

GENERIC_WAKE_ERROR = "wake-runtime-rejected"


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


if __name__ == "__main__":
    raise SystemExit(main())
