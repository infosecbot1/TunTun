from __future__ import annotations

import asyncio
import json
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol, cast
from uuid import UUID

from tuntun_contracts.base import ContractParseError, JSONValue, parse_bounded_json_value
from tuntun_contracts.reachy import ReachyState

from tuntun_edge.reachy.client import ReachyClient

_LOOPBACK_ORIGIN = "http://127.0.0.1:8000"
_API_PREFIX = "/api/"
_LOCK_STATUS_PATH = "/api/daemon/robot-app-lock-status"
_DAEMON_STATUS_PATH = "/api/daemon/status"
_RUNNING_MOVES_PATH = "/api/move/running"
_STOP_MOVE_PATH = "/api/move/stop"
_STOP_SOUND_PATH = "/api/media/stop_sound"
_CLEAR_INCOMING_AUDIO_PATH = "/api/media/clear_incoming_audio"
_DISABLE_MOTORS_PATH = "/api/motors/set_mode/disabled"
_MOTOR_STATUS_PATH = "/api/motors/status"
_MAX_DAEMON_JSON_BYTES = 8192
_MAX_DAEMON_JSON_DEPTH = 8
_MAX_DAEMON_JSON_CONTAINERS = 128
_MAX_DAEMON_JSON_STRUCTURE_TOKENS = 1024
_VALID_DAEMON_STATES = frozenset(
    {
        "starting",
        "running",
        "stopping",
        "stopped",
        "error",
        "unknown",
    }
)


class ReachyDaemonRestTransport(Protocol):
    async def get_json(self, path: str, *, timeout_seconds: float) -> object: ...

    async def post_json(
        self,
        path: str,
        payload: Mapping[str, object] | None,
        *,
        timeout_seconds: float,
    ) -> object: ...


class ReachyDaemonRestDenied(PermissionError):
    """The Reachy daemon REST adapter denied before robot I/O."""


@dataclass(frozen=True, slots=True)
class ReachyDaemonRestPolicy:
    require_loopback: bool = True
    require_app_lock_free: bool = True
    expected_app_holder: str | None = None
    operation_timeout_seconds: float = 0.050

    def __post_init__(self) -> None:
        if type(self.require_loopback) is not bool or type(self.require_app_lock_free) is not bool:
            raise TypeError("reachy REST policy flags must be exact bools")
        if self.expected_app_holder is not None and (
            type(self.expected_app_holder) is not str
            or not 1 <= len(self.expected_app_holder) <= 128
            or any(
                ord(character) < 0x20 or ord(character) == 0x7F
                for character in self.expected_app_holder
            )
        ):
            raise ValueError("reachy REST expected app holder invalid")
        if (
            type(self.operation_timeout_seconds) not in {int, float}
            or self.operation_timeout_seconds <= 0
            or self.operation_timeout_seconds > 1
        ):
            raise ValueError("reachy REST operation timeout invalid")


_DEFAULT_REST_POLICY = ReachyDaemonRestPolicy()


class ReachyDaemonRestHttpTransport:
    def __init__(
        self,
        *,
        origin: str = _LOOPBACK_ORIGIN,
        max_json_bytes: int = _MAX_DAEMON_JSON_BYTES,
    ) -> None:
        if origin != _LOOPBACK_ORIGIN:
            raise ReachyDaemonRestDenied("reachy_rest_loopback_required")
        if type(max_json_bytes) is not int or not 1 <= max_json_bytes <= _MAX_DAEMON_JSON_BYTES:
            raise ValueError("reachy REST response byte cap invalid")
        self._origin = origin
        self._max_json_bytes = max_json_bytes

    async def get_json(self, path: str, *, timeout_seconds: float) -> JSONValue:
        return await asyncio.to_thread(
            self._request_json,
            "GET",
            path,
            None,
            timeout_seconds,
        )

    async def post_json(
        self,
        path: str,
        payload: Mapping[str, object] | None,
        *,
        timeout_seconds: float,
    ) -> JSONValue:
        body = None if payload is None else _json_request_body(payload)
        return await asyncio.to_thread(
            self._request_json,
            "POST",
            path,
            body,
            timeout_seconds,
        )

    def _request_json(
        self,
        method: str,
        path: str,
        body: bytes | None,
        timeout_seconds: float,
    ) -> JSONValue:
        try:
            url = self._url(path)
            request = urllib.request.Request(
                url,
                data=body,
                method=method,
                headers={
                    "Accept": "application/json",
                    "Connection": "close",
                    **({} if body is None else {"Content-Type": "application/json"}),
                },
            )
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                raw = response.read(self._max_json_bytes + 1)
            if len(raw) > self._max_json_bytes:
                raise ReachyDaemonRestDenied("reachy_rest_response_invalid")
            return parse_bounded_json_value(
                raw,
                max_bytes=self._max_json_bytes,
                max_depth=_MAX_DAEMON_JSON_DEPTH,
                max_containers=_MAX_DAEMON_JSON_CONTAINERS,
                max_structure_tokens=_MAX_DAEMON_JSON_STRUCTURE_TOKENS,
            )
        except ReachyDaemonRestDenied:
            raise
        except ContractParseError:
            raise ReachyDaemonRestDenied("reachy_rest_response_invalid") from None
        except Exception:
            raise ReachyDaemonRestDenied("reachy_rest_transport_failed") from None

    def _url(self, path: str) -> str:
        if (
            type(path) is not str
            or not path.startswith(_API_PREFIX)
            or "?" in path
            or "#" in path
            or ".." in path
        ):
            raise ReachyDaemonRestDenied("reachy_rest_path_invalid")
        return f"{self._origin}{path}"


class ReachyDaemonRestMotion:
    def __init__(
        self,
        transport: ReachyDaemonRestTransport,
        *,
        policy: ReachyDaemonRestPolicy | None = None,
    ) -> None:
        policy = _DEFAULT_REST_POLICY if policy is None else policy
        if type(policy) is not ReachyDaemonRestPolicy:
            raise TypeError("reachy REST policy must be exact")
        self._transport = transport
        self._policy = policy

    async def preflight(self) -> None:
        if not self._policy.require_app_lock_free:
            return
        lock_status = await self._get(_LOCK_STATUS_PATH, denial="reachy_rest_robot_app_lock_unsafe")
        if not isinstance(lock_status, dict):
            raise ReachyDaemonRestDenied("reachy_rest_robot_app_lock_unsafe")
        state = lock_status.get("state")
        holder = lock_status.get("holder_name")
        if self._policy.expected_app_holder is not None:
            if state == "local_app" and holder == self._policy.expected_app_holder:
                return
            if state in {"free", "local_app", "remote_session"} and (
                holder is None or type(holder) is str
            ):
                raise ReachyDaemonRestDenied("reachy_rest_robot_app_lock_busy")
            raise ReachyDaemonRestDenied("reachy_rest_robot_app_lock_unsafe")
        if state != "free":
            raise ReachyDaemonRestDenied("reachy_rest_robot_app_lock_busy")
        if holder is not None:
            raise ReachyDaemonRestDenied("reachy_rest_robot_app_lock_unsafe")

    async def connected(self) -> bool:
        try:
            status = await self._get(
                _DAEMON_STATUS_PATH,
                denial="reachy_rest_daemon_status_invalid",
            )
            return _valid_daemon_status(status)
        except Exception:
            return False

    async def queue_depth(self) -> int:
        return len(await self.running_ids())

    async def running_ids(self) -> tuple[str, ...]:
        await self.preflight()
        inventory = await self._get(_RUNNING_MOVES_PATH, denial="reachy_rest_running_moves_invalid")
        try:
            return _running_move_ids(inventory)
        except (TypeError, ValueError):
            raise ReachyDaemonRestDenied("reachy_rest_running_moves_invalid") from None

    async def stop(self, movement_id: str) -> None:
        exact_id = _canonical_uuid_text(movement_id)
        await self.preflight()
        await self._post(
            _STOP_MOVE_PATH,
            {"uuid": exact_id},
            denial="reachy_rest_stop_move_failed",
        )

    async def stop_playback(self) -> None:
        await self.preflight()
        results = await asyncio.gather(
            self._post(
                _STOP_SOUND_PATH,
                None,
                denial="reachy_rest_stop_playback_failed",
            ),
            self._post(
                _CLEAR_INCOMING_AUDIO_PATH,
                None,
                denial="reachy_rest_stop_playback_failed",
            ),
            return_exceptions=True,
        )
        if any(isinstance(result, BaseException) for result in results):
            raise ReachyDaemonRestDenied("reachy_rest_stop_playback_failed")

    async def play_stream(self, stream_id: UUID) -> None:
        if type(stream_id) is not UUID:
            raise TypeError("reachy REST stream id must be an exact UUID")
        raise ReachyDaemonRestDenied("reachy_rest_play_stream_not_enabled")

    async def set_state(self, state: ReachyState) -> None:
        if type(state) is not ReachyState:
            raise TypeError("reachy REST state must be exact")
        if state is ReachyState.IDLE:
            return
        if state is not ReachyState.ERROR_SAFE:
            raise ReachyDaemonRestDenied("reachy_rest_state_not_enabled")
        await self.preflight()
        await self._post(
            _DISABLE_MOTORS_PATH,
            None,
            denial="reachy_rest_motor_disable_failed",
        )
        status = await self._get(
            _MOTOR_STATUS_PATH,
            denial="reachy_rest_motor_disable_unverified",
        )
        if not isinstance(status, dict) or status.get("mode") != "disabled":
            raise ReachyDaemonRestDenied("reachy_rest_motor_disable_unverified")

    async def gesture(self, gesture_id: str) -> None:
        if type(gesture_id) is not str or not gesture_id:
            raise TypeError("reachy REST gesture id must be non-empty text")
        raise ReachyDaemonRestDenied("reachy_rest_gesture_not_enabled")

    async def _get(self, path: str, *, denial: str) -> object:
        try:
            return await self._transport.get_json(
                path,
                timeout_seconds=self._policy.operation_timeout_seconds,
            )
        except ReachyDaemonRestDenied:
            raise
        except Exception:
            raise ReachyDaemonRestDenied(denial) from None

    async def _post(
        self,
        path: str,
        payload: Mapping[str, object] | None,
        *,
        denial: str,
    ) -> object:
        try:
            return await self._transport.post_json(
                path,
                payload,
                timeout_seconds=self._policy.operation_timeout_seconds,
            )
        except ReachyDaemonRestDenied:
            raise
        except Exception:
            raise ReachyDaemonRestDenied(denial) from None


def _json_request_body(payload: Mapping[str, object]) -> bytes:
    if not isinstance(payload, Mapping):
        raise TypeError("reachy REST JSON request must be a mapping")
    return json.dumps(
        dict(payload),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("ascii")


def _valid_daemon_status(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    required = {
        "robot_name": str,
        "state": str,
        "wireless_version": bool,
        "desktop_app_daemon": bool,
    }
    for key, expected_type in required.items():
        field = value.get(key)
        if type(field) is not expected_type:
            return False
    state = cast(str, value["state"]).lower()
    if state not in _VALID_DAEMON_STATES:
        return False
    backend = value.get("backend_status")
    return backend is None or isinstance(backend, dict)


def _running_move_ids(value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) > ReachyClient.MAX_RUNNING_MOVEMENTS:
        raise ValueError("reachy REST running move inventory invalid")
    result: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict):
            raise ValueError("reachy REST running move inventory invalid")
        canonical = _canonical_uuid_text(item.get("uuid"))
        if canonical in seen:
            raise ValueError("reachy REST running move inventory invalid")
        seen.add(canonical)
        result.append(canonical)
    return tuple(result)


def _canonical_uuid_text(value: object) -> str:
    if type(value) is not str:
        raise ValueError("reachy REST UUID value invalid")
    try:
        parsed = UUID(value)
    except ValueError:
        raise ValueError("reachy REST UUID value invalid") from None
    return str(parsed)


__all__ = [
    "ReachyDaemonRestDenied",
    "ReachyDaemonRestHttpTransport",
    "ReachyDaemonRestMotion",
    "ReachyDaemonRestPolicy",
    "ReachyDaemonRestTransport",
]
