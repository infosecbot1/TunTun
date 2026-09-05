"""Lazy Reachy SDK seam for the supervised A0.5 adapter."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from tuntun_contracts.poc.framing import PttInputMode

from tuntun_edge.poc.ports import ReachyLocalMediaPort


class ReachyLocalSdkError(PermissionError):
    """Content-free Reachy SDK rejection."""

    def __init__(self) -> None:
        super().__init__("reachy-local-sdk-rejected")

    def __repr__(self) -> str:
        return "ReachyLocalSdkError()"


@dataclass(frozen=True, slots=True)
class ReachyMovement:
    uuid: str
    status: Literal["running", "idle", "unknown"]


@dataclass(frozen=True, slots=True)
class ReachyLocalCleanupReceipt:
    new_capture_rejected: bool
    recording_stopped: bool
    playback_stopped: bool
    motion_stopped: bool
    audio_reactive_disabled: bool
    owned_buffers_cleared: bool

    @property
    def complete(self) -> bool:
        return all(
            (
                self.new_capture_rejected,
                self.recording_stopped,
                self.playback_stopped,
                self.motion_stopped,
                self.audio_reactive_disabled,
                self.owned_buffers_cleared,
            )
        )


class _RuntimeProjection(Protocol):
    python_executable: object
    python_version: object
    python_abi: object
    selected_wheel_tag: object
    target_tag_set_sha256: object
    sdk_version: object
    sdk_artifact_sha256: object
    daemon_version: object
    daemon_artifact_sha256: object
    runtime_inventory_sha256: object


class _ControllerObservation(Protocol):
    state: object


class ReachyLocalSdkBackend(Protocol):
    connection_mode: object
    runtime: _RuntimeProjection

    async def observe_controller(self) -> _ControllerObservation: ...

    async def has_local_capture_input(self) -> bool: ...

    async def has_independent_stop_input(self) -> bool: ...

    async def reject_new_capture(self) -> bool: ...

    async def disable_audio_reactive(self) -> bool: ...

    async def stop_recording(self) -> bool: ...

    async def stop_playback(self) -> bool: ...

    async def enumerate_movements(self) -> Sequence[ReachyMovement]: ...

    async def stop_movement(self, movement_uuid: str) -> bool: ...

    async def reinventory_movements(self) -> Sequence[ReachyMovement]: ...

    async def clear_owned_buffers(self) -> bool: ...


class ReachyLocalSdkAdapter:
    def __init__(
        self,
        sdk: ReachyLocalSdkBackend,
        *,
        expected_runtime: _RuntimeProjection,
        media: ReachyLocalMediaPort | None = None,
    ) -> None:
        if media is not None and not isinstance(media, ReachyLocalMediaPort):
            raise ReachyLocalSdkError
        self._sdk = sdk
        self._expected_runtime = expected_runtime
        self._media = media
        self._cleanup_receipt: ReachyLocalCleanupReceipt | None = None

    @property
    def media(self) -> ReachyLocalMediaPort:
        if self._media is None:
            raise ReachyLocalSdkError
        return self._media

    async def qualify_for_ptt(self, *, input_mode: PttInputMode) -> None:
        if type(input_mode) is not PttInputMode:
            raise ReachyLocalSdkError
        try:
            if self._sdk.connection_mode != "localhost_only":
                raise ReachyLocalSdkError
            if not _runtime_matches(self._sdk.runtime, self._expected_runtime):
                raise ReachyLocalSdkError
            controller = await self._sdk.observe_controller()
            if getattr(controller, "state", None) not in {"owned", "idle"}:
                raise ReachyLocalSdkError
            if input_mode is PttInputMode.REACHY_LOCAL:
                if await self._sdk.has_local_capture_input() is not True:
                    raise ReachyLocalSdkError
                if await self._sdk.has_independent_stop_input() is not True:
                    raise ReachyLocalSdkError
        except ReachyLocalSdkError:
            raise
        except BaseException:
            raise ReachyLocalSdkError from None

    async def cleanup_once(self) -> ReachyLocalCleanupReceipt:
        if self._cleanup_receipt is not None:
            return self._cleanup_receipt
        new_capture_rejected = await self._attempt_bool(self._sdk.reject_new_capture)
        audio_reactive_disabled = await self._attempt_bool(self._sdk.disable_audio_reactive)
        recording_stopped = await self._attempt_bool(self._sdk.stop_recording)
        playback_stopped = await self._attempt_bool(self._sdk.stop_playback)
        motion_stopped = await self._attempt_motion_cleanup()
        owned_buffers_cleared = await self._attempt_bool(self._sdk.clear_owned_buffers)
        self._cleanup_receipt = ReachyLocalCleanupReceipt(
            new_capture_rejected=new_capture_rejected,
            recording_stopped=recording_stopped,
            playback_stopped=playback_stopped,
            motion_stopped=motion_stopped,
            audio_reactive_disabled=audio_reactive_disabled,
            owned_buffers_cleared=owned_buffers_cleared,
        )
        return self._cleanup_receipt

    async def _attempt_bool(self, operation: Callable[[], Awaitable[bool]]) -> bool:
        try:
            result = await operation()
        except BaseException:
            return False
        return result is True

    async def _attempt_motion_cleanup(self) -> bool:
        motion_safe = True
        try:
            movements = tuple(await self._sdk.enumerate_movements())
        except BaseException:
            movements = ()
            motion_safe = False
        movement_stops: list[bool] = []
        for movement in movements:
            if movement.status == "idle":
                continue
            try:
                movement_stops.append(await self._sdk.stop_movement(movement.uuid))
            except BaseException:
                movement_stops.append(False)
        try:
            remaining = tuple(await self._sdk.reinventory_movements())
        except BaseException:
            remaining = ()
            motion_safe = False
        return (
            motion_safe
            and all(result is True for result in movement_stops)
            and all(movement.status == "idle" for movement in remaining)
        )


def _runtime_matches(actual: _RuntimeProjection, expected: _RuntimeProjection) -> bool:
    fields = (
        "python_executable",
        "python_version",
        "python_abi",
        "selected_wheel_tag",
        "target_tag_set_sha256",
        "sdk_version",
        "sdk_artifact_sha256",
        "daemon_version",
        "daemon_artifact_sha256",
        "runtime_inventory_sha256",
    )
    return all(
        getattr(actual, field, object()) == getattr(expected, field, object()) for field in fields
    )


__all__ = [
    "ReachyLocalCleanupReceipt",
    "ReachyLocalMediaPort",
    "ReachyLocalSdkAdapter",
    "ReachyLocalSdkBackend",
    "ReachyLocalSdkError",
    "ReachyMovement",
]
