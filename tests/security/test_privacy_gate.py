from __future__ import annotations

import pytest
from tuntun_edge.safety.privacy import PrivacySupervisor


@pytest.mark.asyncio
async def test_privacy_attempts_every_safety_action_after_one_failure() -> None:
    calls: list[str] = []

    async def action(name: str, *, fail: bool = False) -> None:
        calls.append(name)
        if fail:
            raise RuntimeError(name)

    supervisor = PrivacySupervisor(
        close_media=lambda: action("close_media", fail=True),
        clear_buffers=lambda: action("clear_buffers"),
        stop_playback=lambda: action("stop_playback"),
        stop_motion=lambda: action("stop_motion"),
        publish_state=lambda state: action(f"state:{state}"),
    )

    with pytest.raises(ExceptionGroup, match="privacy actions degraded"):
        await supervisor.activate()

    assert calls == [
        "close_media",
        "clear_buffers",
        "stop_playback",
        "stop_motion",
    ]


@pytest.mark.asyncio
async def test_privacy_publishes_state_after_successful_safety_actions() -> None:
    calls: list[str] = []

    async def action(name: str) -> None:
        calls.append(name)

    supervisor = PrivacySupervisor(
        close_media=lambda: action("close_media"),
        clear_buffers=lambda: action("clear_buffers"),
        stop_playback=lambda: action("stop_playback"),
        stop_motion=lambda: action("stop_motion"),
        publish_state=lambda state: action(f"state:{state}"),
    )

    await supervisor.activate()

    assert calls == [
        "close_media",
        "clear_buffers",
        "stop_playback",
        "stop_motion",
        "state:privacy",
    ]
