from __future__ import annotations

import asyncio
from collections.abc import Mapping
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.reachy import ReachyState
from tuntun_edge.reachy.daemon_rest import (
    ReachyDaemonRestDenied,
    ReachyDaemonRestHttpTransport,
    ReachyDaemonRestMotion,
    ReachyDaemonRestPolicy,
)


class _RestFailure(RuntimeError):
    pass


class _RecordingTransport:
    def __init__(
        self,
        *,
        get_responses: Mapping[str, object] | None = None,
        post_responses: Mapping[str, object] | None = None,
    ) -> None:
        self.get_responses = dict(get_responses or {})
        self.post_responses = dict(post_responses or {})
        self.calls: list[tuple[str, str, object | None]] = []

    async def get_json(self, path: str, *, timeout_seconds: float) -> object:
        self.calls.append(("GET", path, timeout_seconds))
        response = self.get_responses[path]
        if isinstance(response, Exception):
            raise response
        return response

    async def post_json(
        self,
        path: str,
        payload: Mapping[str, object] | None,
        *,
        timeout_seconds: float,
    ) -> object:
        self.calls.append(("POST", path, None if payload is None else dict(payload)))
        response = self.post_responses.get(path, {})
        if isinstance(response, Exception):
            raise response
        return response


def _motion(transport: _RecordingTransport) -> ReachyDaemonRestMotion:
    return ReachyDaemonRestMotion(transport)


@pytest.mark.asyncio
async def test_preflight_denies_when_robot_app_lock_is_not_free_before_motion_io() -> None:
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {
                "state": "held",
                "holder_name": "private-family-app",
            }
        }
    )

    with pytest.raises(ReachyDaemonRestDenied, match="reachy_rest_robot_app_lock_busy"):
        await _motion(transport).stop(str(uuid4()))

    assert transport.calls == [("GET", "/api/daemon/robot-app-lock-status", 0.05)]


@pytest.mark.asyncio
async def test_preflight_sanitizes_malformed_lock_status_without_response_body() -> None:
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {
                "state": "free",
                "holder_name": "bedroom-private-app",
            }
        }
    )

    with pytest.raises(ReachyDaemonRestDenied) as captured:
        await _motion(transport).preflight()

    assert str(captured.value) == "reachy_rest_robot_app_lock_unsafe"
    assert "bedroom-private-app" not in str(captured.value)


@pytest.mark.asyncio
async def test_preflight_allows_only_the_expected_managed_local_app_holder() -> None:
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {
                "state": "local_app",
                "holder_name": "tuntun-edge",
            }
        }
    )
    motion = ReachyDaemonRestMotion(
        transport,
        policy=ReachyDaemonRestPolicy(expected_app_holder="tuntun-edge"),
    )

    await motion.preflight()

    transport.get_responses["/api/daemon/robot-app-lock-status"] = {
        "state": "local_app",
        "holder_name": "another-app",
    }
    with pytest.raises(ReachyDaemonRestDenied, match="reachy_rest_robot_app_lock_busy"):
        await motion.preflight()


@pytest.mark.asyncio
async def test_connected_returns_false_for_transport_failure_without_private_body() -> None:
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/status": _RestFailure("daemon failed at /private/reachy/state.json")
        }
    )

    assert await _motion(transport).connected() is False


@pytest.mark.asyncio
async def test_running_ids_reads_move_running_and_returns_canonical_uuid_strings() -> None:
    first = uuid4()
    second = uuid4()
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {"state": "free", "holder_name": None},
            "/api/move/running": [{"uuid": str(first).upper()}, {"uuid": str(second)}],
        }
    )

    assert await _motion(transport).running_ids() == (str(first), str(second))
    assert transport.calls == [
        ("GET", "/api/daemon/robot-app-lock-status", 0.05),
        ("GET", "/api/move/running", 0.05),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    (
        [{"uuid": "not-a-uuid"}],
        [{"uuid": str(UUID(int=1))}, {"uuid": str(UUID(int=1))}],
        [{"uuid": str(uuid4())} for _ in range(33)],
    ),
)
async def test_running_ids_rejects_duplicate_invalid_or_oversized_inventory(
    payload: object,
) -> None:
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {"state": "free", "holder_name": None},
            "/api/move/running": payload,
        }
    )

    with pytest.raises(ReachyDaemonRestDenied, match="reachy_rest_running_moves_invalid"):
        await _motion(transport).running_ids()


@pytest.mark.asyncio
async def test_stop_posts_exact_move_uuid_payload() -> None:
    movement_id = str(uuid4())
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {"state": "free", "holder_name": None}
        }
    )

    await _motion(transport).stop(movement_id)

    assert transport.calls == [
        ("GET", "/api/daemon/robot-app-lock-status", 0.05),
        ("POST", "/api/move/stop", {"uuid": movement_id}),
    ]


@pytest.mark.asyncio
async def test_stop_playback_stops_sound_then_clears_incoming_audio() -> None:
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {"state": "free", "holder_name": None}
        }
    )

    await _motion(transport).stop_playback()

    assert transport.calls == [
        ("GET", "/api/daemon/robot-app-lock-status", 0.05),
        ("POST", "/api/media/stop_sound", None),
        ("POST", "/api/media/clear_incoming_audio", None),
    ]


@pytest.mark.asyncio
async def test_stop_playback_still_clears_incoming_audio_after_stop_sound_failure() -> None:
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {"state": "free", "holder_name": None}
        },
        post_responses={
            "/api/media/stop_sound": _RestFailure("private traceback"),
        },
    )

    with pytest.raises(ReachyDaemonRestDenied, match="reachy_rest_stop_playback_failed"):
        await _motion(transport).stop_playback()

    assert transport.calls == [
        ("GET", "/api/daemon/robot-app-lock-status", 0.05),
        ("POST", "/api/media/stop_sound", None),
        ("POST", "/api/media/clear_incoming_audio", None),
    ]


@pytest.mark.asyncio
async def test_stop_playback_starts_both_independent_cleanup_calls_before_waiting() -> None:
    clear_started = asyncio.Event()

    class _InterlockedTransport(_RecordingTransport):
        async def post_json(
            self,
            path: str,
            payload: Mapping[str, object] | None,
            *,
            timeout_seconds: float,
        ) -> object:
            self.calls.append(("POST", path, None if payload is None else dict(payload)))
            if path == "/api/media/stop_sound":
                await asyncio.wait_for(clear_started.wait(), timeout=0.1)
            elif path == "/api/media/clear_incoming_audio":
                clear_started.set()
            return {}

    transport = _InterlockedTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {"state": "free", "holder_name": None}
        }
    )

    await _motion(transport).stop_playback()

    assert clear_started.is_set()
    assert set(transport.calls[1:]) == {
        ("POST", "/api/media/stop_sound", None),
        ("POST", "/api/media/clear_incoming_audio", None),
    }


@pytest.mark.asyncio
async def test_http_transport_rejects_invalid_paths_without_opening_network() -> None:
    transport = ReachyDaemonRestHttpTransport()

    with pytest.raises(ReachyDaemonRestDenied, match="reachy_rest_path_invalid"):
        await transport.get_json("/api/../private", timeout_seconds=0.05)


def test_http_transport_rejects_non_loopback_origin() -> None:
    with pytest.raises(ReachyDaemonRestDenied, match="reachy_rest_loopback_required"):
        ReachyDaemonRestHttpTransport(origin="http://192.168.1.10:8000")


@pytest.mark.asyncio
async def test_error_safe_state_disables_motors_and_verifies_disabled_status() -> None:
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {"state": "free", "holder_name": None},
            "/api/motors/status": {"mode": "disabled"},
        }
    )

    await _motion(transport).set_state(ReachyState.ERROR_SAFE)

    assert transport.calls == [
        ("GET", "/api/daemon/robot-app-lock-status", 0.05),
        ("POST", "/api/motors/set_mode/disabled", None),
        ("GET", "/api/motors/status", 0.05),
    ]


@pytest.mark.asyncio
async def test_error_safe_state_fails_closed_when_motor_disable_is_not_confirmed() -> None:
    transport = _RecordingTransport(
        get_responses={
            "/api/daemon/robot-app-lock-status": {"state": "free", "holder_name": None},
            "/api/motors/status": {"mode": "gravity_compensation"},
        }
    )

    with pytest.raises(ReachyDaemonRestDenied, match="reachy_rest_motor_disable_unverified"):
        await _motion(transport).set_state(ReachyState.ERROR_SAFE)


@pytest.mark.asyncio
async def test_idle_state_is_local_bookkeeping_without_daemon_io() -> None:
    transport = _RecordingTransport()

    await _motion(transport).set_state(ReachyState.IDLE)

    assert transport.calls == []


@pytest.mark.asyncio
async def test_streams_and_gestures_are_not_enabled_for_first_rest_slice() -> None:
    transport = _RecordingTransport()
    motion = _motion(transport)

    with pytest.raises(ReachyDaemonRestDenied, match="reachy_rest_play_stream_not_enabled"):
        await motion.play_stream(uuid4())
    with pytest.raises(ReachyDaemonRestDenied, match="reachy_rest_gesture_not_enabled"):
        await motion.gesture("hello")

    assert transport.calls == []
