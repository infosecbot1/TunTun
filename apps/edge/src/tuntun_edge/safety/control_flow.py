from __future__ import annotations

import asyncio

_CONTROL_FLOW_TYPES: tuple[type[BaseException], ...] = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)


def partition_control_flow(
    error: BaseException,
) -> tuple[tuple[BaseException, ...], bool]:
    """Return ordered control-flow leaves and whether any other leaf exists."""

    control_flow: list[BaseException] = []
    has_failure = False

    def visit(candidate: BaseException) -> None:
        nonlocal has_failure
        if isinstance(candidate, BaseExceptionGroup):
            for nested in candidate.exceptions:
                visit(nested)
            return
        if isinstance(candidate, _CONTROL_FLOW_TYPES):
            control_flow.append(candidate)
            return
        has_failure = True

    visit(error)
    return tuple(control_flow), has_failure


__all__ = ["partition_control_flow"]
