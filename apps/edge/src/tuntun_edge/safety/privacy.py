from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable

from tuntun_edge.safety.control_flow import partition_control_flow

SafetyAction = Callable[[], Awaitable[None]]
PublishState = Callable[[str], Awaitable[None]]


class PrivacySupervisor:
    """Complete the full local privacy barrier before reporting any failure."""

    __slots__ = ("_actions", "_publish_state")

    def __init__(
        self,
        *,
        close_media: SafetyAction,
        clear_buffers: SafetyAction,
        stop_playback: SafetyAction,
        stop_motion: SafetyAction,
        publish_state: PublishState,
    ) -> None:
        actions = (close_media, clear_buffers, stop_playback, stop_motion)
        if not all(callable(action) for action in actions) or not callable(publish_state):
            raise TypeError("privacy_action_invalid")
        self._actions = actions
        self._publish_state = publish_state

    async def activate(self) -> None:
        failures: list[Exception] = []
        primary: BaseException | None = None
        operations: tuple[SafetyAction, ...] = (
            *self._actions,
            lambda: self._publish_state("privacy"),
        )
        for operation in operations:
            try:
                result = operation()
                if not inspect.isawaitable(result):
                    raise TypeError("privacy_action_invalid")
                await result
            except BaseException as error:
                control_flow, has_failure = partition_control_flow(error)
                for control_error in control_flow:
                    if primary is None:
                        primary = control_error
                    else:
                        primary.add_note("additional privacy safety control-flow failure")
                if has_failure:
                    failures.append(RuntimeError("privacy_action_failed"))
        if primary is not None:
            for _failure in failures:
                primary.add_note("additional privacy safety action failure")
            raise primary
        if failures:
            raise ExceptionGroup("privacy_actions_degraded", failures)


__all__ = ["PrivacySupervisor", "PublishState", "SafetyAction"]
