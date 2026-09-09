from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import pytest
from tuntun_edge.safety.privacy import PrivacySupervisor


class _NonControlFlowBaseFailure(BaseException):
    pass


def _action(
    calls: list[str],
    name: str,
    *,
    failure: BaseException | None = None,
) -> Callable[[], Awaitable[None]]:
    async def invoke() -> None:
        calls.append(name)
        if failure is not None:
            raise failure

    return invoke


@pytest.mark.asyncio
async def test_privacy_attempts_every_safety_action_after_one_failure() -> None:
    calls: list[str] = []
    supervisor = PrivacySupervisor(
        close_media=_action(calls, "close_media", failure=RuntimeError("private detail")),
        clear_buffers=_action(calls, "clear_buffers"),
        stop_playback=_action(calls, "stop_playback"),
        stop_motion=_action(calls, "stop_motion"),
        publish_state=lambda state: _action(calls, f"state:{state}")(),
    )

    with pytest.raises(ExceptionGroup, match="^privacy_actions_degraded$") as captured:
        await supervisor.activate()

    assert calls == [
        "close_media",
        "clear_buffers",
        "stop_playback",
        "stop_motion",
        "state:privacy",
    ]
    assert len(captured.value.exceptions) == 1


@pytest.mark.asyncio
async def test_privacy_preserves_cancellation_after_completing_every_action() -> None:
    calls: list[str] = []
    cancellation = asyncio.CancelledError("owner cancellation")
    supervisor = PrivacySupervisor(
        close_media=_action(calls, "close_media", failure=cancellation),
        clear_buffers=_action(calls, "clear_buffers"),
        stop_playback=_action(calls, "stop_playback", failure=RuntimeError("stop failed")),
        stop_motion=_action(calls, "stop_motion"),
        publish_state=lambda state: _action(calls, f"state:{state}")(),
    )

    with pytest.raises(asyncio.CancelledError) as captured:
        await supervisor.activate()

    assert captured.value is cancellation
    assert calls == [
        "close_media",
        "clear_buffers",
        "stop_playback",
        "stop_motion",
        "state:privacy",
    ]
    assert captured.value.__notes__ == ["additional privacy safety action failure"]


@pytest.mark.asyncio
async def test_privacy_publish_failure_is_included_after_local_actions() -> None:
    calls: list[str] = []
    supervisor = PrivacySupervisor(
        close_media=_action(calls, "close_media"),
        clear_buffers=_action(calls, "clear_buffers"),
        stop_playback=_action(calls, "stop_playback"),
        stop_motion=_action(calls, "stop_motion"),
        publish_state=lambda state: _action(
            calls,
            f"state:{state}",
            failure=RuntimeError("publish failed"),
        )(),
    )

    with pytest.raises(ExceptionGroup, match="^privacy_actions_degraded$"):
        await supervisor.activate()

    assert calls[-1] == "state:privacy"


@pytest.mark.asyncio
async def test_privacy_attempts_full_barrier_after_non_control_flow_base_failure() -> None:
    calls: list[str] = []
    supervisor = PrivacySupervisor(
        close_media=_action(
            calls,
            "close_media",
            failure=_NonControlFlowBaseFailure("private detail"),
        ),
        clear_buffers=_action(calls, "clear_buffers"),
        stop_playback=_action(calls, "stop_playback"),
        stop_motion=_action(calls, "stop_motion"),
        publish_state=lambda state: _action(calls, f"state:{state}")(),
    )

    with pytest.raises(ExceptionGroup, match="^privacy_actions_degraded$") as captured:
        await supervisor.activate()

    assert calls == [
        "close_media",
        "clear_buffers",
        "stop_playback",
        "stop_motion",
        "state:privacy",
    ]
    assert [str(error) for error in captured.value.exceptions] == ["privacy_action_failed"]


@pytest.mark.asyncio
async def test_privacy_preserves_nested_cancellation_after_full_barrier() -> None:
    calls: list[str] = []
    cancellation = asyncio.CancelledError("owner cancellation")
    grouped = BaseExceptionGroup(
        "private grouped detail",
        [cancellation, RuntimeError("private action detail")],
    )
    supervisor = PrivacySupervisor(
        close_media=_action(calls, "close_media", failure=grouped),
        clear_buffers=_action(calls, "clear_buffers"),
        stop_playback=_action(calls, "stop_playback"),
        stop_motion=_action(calls, "stop_motion"),
        publish_state=lambda state: _action(calls, f"state:{state}")(),
    )

    with pytest.raises(asyncio.CancelledError) as captured:
        await supervisor.activate()

    assert captured.value is cancellation
    assert calls == [
        "close_media",
        "clear_buffers",
        "stop_playback",
        "stop_motion",
        "state:privacy",
    ]
    assert captured.value.__notes__ == ["additional privacy safety action failure"]
    assert "private grouped detail" not in repr(captured.value.__notes__)
    assert "private action detail" not in repr(captured.value.__notes__)


def test_privacy_rejects_noncallable_dependencies() -> None:
    action = _action([], "safe")

    with pytest.raises(TypeError, match="^privacy_action_invalid$"):
        PrivacySupervisor(
            close_media=action,
            clear_buffers=action,
            stop_playback=action,
            stop_motion=object(),  # type: ignore[arg-type]
            publish_state=lambda state: action(),
        )
