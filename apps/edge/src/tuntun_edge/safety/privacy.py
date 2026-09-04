from __future__ import annotations

from collections.abc import Awaitable, Callable


class PrivacySupervisor:
    def __init__(
        self,
        *,
        close_media: Callable[[], Awaitable[None]],
        clear_buffers: Callable[[], Awaitable[None]],
        stop_playback: Callable[[], Awaitable[None]],
        stop_motion: Callable[[], Awaitable[None]],
        publish_state: Callable[[str], Awaitable[None]],
    ) -> None:
        self._close_media = close_media
        self._clear_buffers = clear_buffers
        self._stop_playback = stop_playback
        self._stop_motion = stop_motion
        self._publish_state = publish_state

    async def activate(self) -> None:
        failures: list[Exception] = []
        for action in (
            self._close_media,
            self._clear_buffers,
            self._stop_playback,
            self._stop_motion,
        ):
            try:
                await action()
            except Exception as error:
                failures.append(error)
        if failures:
            raise ExceptionGroup("privacy actions degraded", failures)
        await self._publish_state("privacy")


__all__ = ["PrivacySupervisor"]
