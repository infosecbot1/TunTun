"""Lazy Reachy SDK seam for the supervised A0.5 adapter."""

from __future__ import annotations

import asyncio
import hashlib
import importlib
import importlib.metadata
import math
import sys
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol, cast

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_contracts.speech import AudioFormat

from tuntun_edge.poc.ports import EdgeCaptureInputPort, EdgeStopInputPort, ReachyLocalMediaPort
from tuntun_edge.reachy.daemon_rest import (
    ReachyDaemonRestHttpTransport,
    ReachyDaemonRestMotion,
    ReachyDaemonRestPolicy,
)
from tuntun_edge.reachy.native_media import (
    REACHY_SDK_DECLARED_NATIVE_AUDIO_FORMAT,
    ReachySdkNativeMediaAdapter,
)

_PRODUCTION_REST_OPERATION_TIMEOUT_SECONDS = 0.2
_REACHY_PTT_APP_ID = "com.tuntun.edge"
_REACHY_MINI_DISTRIBUTION = "reachy-mini"
_WEBSOCKETS_DISTRIBUTION = "websockets"
_SELECTED_WHEEL_TAG = "py3-none-any"
_EXPECTED_RUNTIME_PACKAGE_NAMES = ("python", "reachy-mini", "websockets")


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


@dataclass(frozen=True, slots=True)
class ReachyLocalPttBinding:
    sdk_adapter: ReachyLocalSdkAdapter
    capture_input: EdgeCaptureInputPort
    stop_input: EdgeStopInputPort


@dataclass(frozen=True, slots=True)
class _ControllerObservationResult:
    state: Literal["owned"]


@dataclass(frozen=True, slots=True)
class _ObservedRuntimeProjection:
    python_executable: str
    python_version: str
    python_abi: str
    selected_wheel_tag: str
    target_tag_set_sha256: str
    sdk_version: str
    sdk_artifact_sha256: str
    daemon_version: str
    daemon_artifact_sha256: str
    runtime_inventory_sha256: str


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
    @property
    def state(self) -> object: ...


class ReachyLocalSdkBackend(Protocol):
    @property
    def connection_mode(self) -> object: ...

    @property
    def runtime(self) -> _RuntimeProjection: ...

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


class _ReachyMotionPort(Protocol):
    async def preflight(self) -> None: ...

    async def running_ids(self) -> Sequence[str]: ...

    async def stop(self, movement_id: str) -> None: ...

    async def stop_playback(self) -> None: ...


class ReachyAntennaPttInput:
    """Use Reachy's local antenna positions as the physically separate PTT input."""

    def __init__(
        self,
        source: object,
        *,
        poll_interval_seconds: float = 0.02,
        press_threshold_radians: float = 0.20,
        release_threshold_radians: float = 0.05,
    ) -> None:
        reader = getattr(source, "get_present_antenna_joint_positions", None)
        if not callable(reader):
            raise ReachyLocalSdkError
        if not _finite_positive_or_zero(poll_interval_seconds, max_value=1.0):
            raise ReachyLocalSdkError
        if not _finite_positive(press_threshold_radians, max_value=math.pi):
            raise ReachyLocalSdkError
        if not _finite_positive_or_zero(release_threshold_radians, max_value=math.pi):
            raise ReachyLocalSdkError
        if release_threshold_radians >= press_threshold_radians:
            raise ReachyLocalSdkError
        self._reader = cast(Callable[[], object], reader)
        self._poll_interval_seconds = float(poll_interval_seconds)
        self._press_threshold_radians = float(press_threshold_radians)
        self._release_threshold_radians = float(release_threshold_radians)

    async def wait_for_start(self) -> None:
        await self._wait_for(lambda right, _left: abs(right) >= self._press_threshold_radians)

    async def wait_for_submit(self) -> None:
        await self._wait_for(lambda right, _left: abs(right) <= self._release_threshold_radians)

    async def wait_for_stop(self) -> None:
        await self._wait_for(lambda _right, left: abs(left) >= self._press_threshold_radians)

    async def _wait_for(self, predicate: Callable[[float, float], bool]) -> None:
        while True:
            right, left = await self._read_positions()
            if predicate(right, left):
                return
            await asyncio.sleep(self._poll_interval_seconds)

    async def _read_positions(self) -> tuple[float, float]:
        try:
            raw_positions = await asyncio.to_thread(self._reader)
            return _coerce_antenna_positions(raw_positions)
        except asyncio.CancelledError:
            raise
        except BaseException:
            raise ReachyLocalSdkError from None


class _ReachyMiniNativeMediaBackend:
    def __init__(self, mini: object) -> None:
        media = getattr(mini, "media", None)
        if media is None:
            raise ReachyLocalSdkError
        self._mini = mini
        self._media = media
        self._start_recording = _sync_method(media, "start_recording")
        self._get_audio_sample = _sync_method(media, "get_audio_sample")
        self._stop_recording = _sync_method(media, "stop_recording")
        self._start_playing = _sync_method(media, "start_playing")
        self._push_audio_sample = _sync_method(media, "push_audio_sample")
        self._stop_playing = _sync_method(media, "stop_playing")

    async def open_capture(
        self,
        *,
        native_format: AudioFormat,
        max_source_frame_bytes: int,
    ) -> None:
        _require_reachy_native_audio(native_format)
        if type(max_source_frame_bytes) is not int or max_source_frame_bytes <= 0:
            raise ReachyLocalSdkError
        await _run_sync(self._start_recording)

    async def read_capture(self) -> object | None:
        return await _run_sync(self._get_audio_sample)

    async def close_capture(self) -> bool:
        await _run_sync(self._stop_recording)
        return True

    async def open_playback(self, *, native_format: AudioFormat) -> None:
        _require_reachy_native_audio(native_format)
        await _run_sync(self._start_playing)

    async def write_playback(self, frame: object) -> None:
        await _run_sync(self._push_audio_sample, frame)

    async def close_playback(self) -> bool:
        await _run_sync(self._stop_playing)
        return True

    async def stop_recording(self) -> bool:
        await _run_sync(self._stop_recording)
        return True

    async def stop_playback(self) -> bool:
        await _run_sync(self._stop_playing)
        return True

    async def stop_motion(self) -> bool:
        cancel_move = getattr(self._mini, "cancel_move", None)
        disable_motors = getattr(self._mini, "disable_motors", None)
        if not callable(cancel_move) or not callable(disable_motors):
            raise ReachyLocalSdkError
        await _run_sync(cast(Callable[[], object], cancel_move))
        await _run_sync(cast(Callable[[], object], disable_motors))
        return True

    async def disable_audio_reactive(self) -> bool:
        disable_wobbling = getattr(self._mini, "disable_wobbling", None)
        if not callable(disable_wobbling):
            raise ReachyLocalSdkError
        await _run_sync(cast(Callable[[], object], disable_wobbling))
        return True


class ReachyMiniLocalSdkBackend:
    def __init__(
        self,
        mini: object,
        *,
        runtime: _RuntimeProjection,
        motion: _ReachyMotionPort,
    ) -> None:
        self._mini = mini
        self._runtime = runtime
        self._motion = motion
        self._closed = False

    @property
    def connection_mode(self) -> object:
        return getattr(self._mini, "connection_mode", None)

    @property
    def runtime(self) -> _RuntimeProjection:
        return self._runtime

    async def observe_controller(self) -> _ControllerObservationResult:
        await self._motion.preflight()
        return _ControllerObservationResult("owned")

    async def has_local_capture_input(self) -> bool:
        await self._sample_antennas()
        return True

    async def has_independent_stop_input(self) -> bool:
        await self._sample_antennas()
        return True

    async def reject_new_capture(self) -> bool:
        await _run_sync(_sync_method(getattr(self._mini, "media", None), "stop_recording"))
        return True

    async def disable_audio_reactive(self) -> bool:
        disable_wobbling = getattr(self._mini, "disable_wobbling", None)
        if not callable(disable_wobbling):
            raise ReachyLocalSdkError
        await _run_sync(cast(Callable[[], object], disable_wobbling))
        return True

    async def stop_recording(self) -> bool:
        await _run_sync(_sync_method(getattr(self._mini, "media", None), "stop_recording"))
        return True

    async def stop_playback(self) -> bool:
        await self._motion.stop_playback()
        await _run_sync(_sync_method(getattr(self._mini, "media", None), "stop_playing"))
        return True

    async def enumerate_movements(self) -> Sequence[ReachyMovement]:
        return _movements_from_running_ids(await self._motion.running_ids())

    async def stop_movement(self, movement_uuid: str) -> bool:
        if type(movement_uuid) is not str or not movement_uuid:
            raise ReachyLocalSdkError
        await self._motion.stop(movement_uuid)
        return True

    async def reinventory_movements(self) -> Sequence[ReachyMovement]:
        return _movements_from_running_ids(await self._motion.running_ids())

    async def clear_owned_buffers(self) -> bool:
        if self._closed:
            return True
        closer = getattr(self._mini, "__exit__", None)
        if not callable(closer):
            raise ReachyLocalSdkError
        await _run_sync(cast(Callable[[object, object, object], object], closer), None, None, None)
        self._closed = True
        return True

    async def _sample_antennas(self) -> tuple[float, float]:
        reader = getattr(self._mini, "get_present_antenna_joint_positions", None)
        if not callable(reader):
            raise ReachyLocalSdkError
        raw_positions = await _run_sync(cast(Callable[[], object], reader))
        return _coerce_antenna_positions(raw_positions)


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

    async def qualify_for_wake_unsupervised(self) -> None:
        """Require the local-input and independent-stop gates needed by wake operation."""

        await self.qualify_for_ptt(input_mode=PttInputMode.REACHY_LOCAL)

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


@dataclass(frozen=True, slots=True)
class _ReachyLocalSdkComposition:
    mini: object
    sdk_adapter: ReachyLocalSdkAdapter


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


def build_production_reachy_local_sdk_adapter(
    *,
    expected_runtime: _RuntimeProjection,
    reachy_mini_class: Callable[..., object] | None = None,
    runtime_factory: Callable[[object, _ReachyMotionPort], _RuntimeProjection] | None = None,
    motion_factory: Callable[[object], _ReachyMotionPort] | None = None,
) -> ReachyLocalSdkAdapter:
    """Compose the real localhost-only Reachy SDK/media/control stack for private PTT."""

    return _build_production_reachy_local_sdk_composition(
        expected_runtime=expected_runtime,
        reachy_mini_class=reachy_mini_class,
        runtime_factory=runtime_factory,
        motion_factory=motion_factory,
    ).sdk_adapter


def build_production_reachy_local_ptt_binding(
    *,
    expected_runtime: _RuntimeProjection,
    reachy_mini_class: Callable[..., object] | None = None,
    runtime_factory: Callable[[object, _ReachyMotionPort], _RuntimeProjection] | None = None,
    motion_factory: Callable[[object], _ReachyMotionPort] | None = None,
    input_poll_interval_seconds: float = 0.02,
) -> ReachyLocalPttBinding:
    """Compose the real localhost-only Reachy SDK/media/input stack for private PTT."""

    try:
        composition = _build_production_reachy_local_sdk_composition(
            expected_runtime=expected_runtime,
            reachy_mini_class=reachy_mini_class,
            runtime_factory=runtime_factory,
            motion_factory=motion_factory,
        )
        input_port = ReachyAntennaPttInput(
            composition.mini,
            poll_interval_seconds=input_poll_interval_seconds,
        )
        return ReachyLocalPttBinding(
            sdk_adapter=composition.sdk_adapter,
            capture_input=input_port,
            stop_input=input_port,
        )
    except ReachyLocalSdkError:
        raise
    except Exception:
        raise ReachyLocalSdkError from None


def _build_production_reachy_local_sdk_composition(
    *,
    expected_runtime: _RuntimeProjection,
    reachy_mini_class: Callable[..., object] | None,
    runtime_factory: Callable[[object, _ReachyMotionPort], _RuntimeProjection] | None,
    motion_factory: Callable[[object], _ReachyMotionPort] | None,
) -> _ReachyLocalSdkComposition:
    try:
        _require_runtime_projection(expected_runtime)
        mini_class = _load_reachy_mini_class() if reachy_mini_class is None else reachy_mini_class
        mini = mini_class(connection_mode="localhost_only", media_backend="local")
        if getattr(mini, "connection_mode", None) != "localhost_only":
            raise ReachyLocalSdkError
        native_media = _ReachyMiniNativeMediaBackend(mini)
        motion = _default_motion() if motion_factory is None else motion_factory(mini)
        runtime = (
            _observed_runtime_projection(mini, expected_runtime=expected_runtime)
            if runtime_factory is None
            else runtime_factory(mini, motion)
        )
        _require_runtime_projection(runtime)
        runtime_projection = cast(_RuntimeProjection, runtime)
        sdk_backend = ReachyMiniLocalSdkBackend(
            mini,
            runtime=runtime_projection,
            motion=motion,
        )
        return _ReachyLocalSdkComposition(
            mini=mini,
            sdk_adapter=ReachyLocalSdkAdapter(
                sdk_backend,
                expected_runtime=expected_runtime,
                media=ReachySdkNativeMediaAdapter(native_media),
            ),
        )
    except ReachyLocalSdkError:
        raise
    except Exception:
        raise ReachyLocalSdkError from None


def _load_reachy_mini_class() -> Callable[..., object]:
    try:
        module: Any = importlib.import_module("reachy_mini")
        reachy_mini = getattr(module, "ReachyMini", None)
        if not callable(reachy_mini):
            raise ReachyLocalSdkError
        return cast(Callable[..., object], reachy_mini)
    except ReachyLocalSdkError:
        raise
    except Exception:
        raise ReachyLocalSdkError from None


def _default_motion() -> _ReachyMotionPort:
    return ReachyDaemonRestMotion(
        ReachyDaemonRestHttpTransport(),
        policy=ReachyDaemonRestPolicy(
            expected_app_holder=_REACHY_PTT_APP_ID,
            operation_timeout_seconds=_PRODUCTION_REST_OPERATION_TIMEOUT_SECONDS,
        ),
    )


def _observed_runtime_projection(
    mini: object,
    *,
    expected_runtime: _RuntimeProjection,
) -> _ObservedRuntimeProjection:
    sdk_version = _metadata_version(_REACHY_MINI_DISTRIBUTION)
    websockets_version = _metadata_version(_WEBSOCKETS_DISTRIBUTION)
    python_package_version = (
        f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    )
    return _ObservedRuntimeProjection(
        python_executable=sys.executable,
        python_version=python_package_version,
        python_abi=_python_abi(),
        selected_wheel_tag=_SELECTED_WHEEL_TAG,
        target_tag_set_sha256=_require_runtime_text(expected_runtime, "target_tag_set_sha256"),
        sdk_version=sdk_version,
        sdk_artifact_sha256=_require_runtime_text(expected_runtime, "sdk_artifact_sha256"),
        daemon_version=_observed_daemon_version(mini),
        daemon_artifact_sha256=_require_runtime_text(expected_runtime, "daemon_artifact_sha256"),
        runtime_inventory_sha256=_required_runtime_inventory_sha256(
            python_package_version=python_package_version,
            sdk=sdk_version,
            websockets=websockets_version,
        ),
    )


def _required_runtime_inventory_sha256(
    *,
    python_package_version: str,
    sdk: str,
    websockets: str,
) -> str:
    packages = (
        {"name": "python", "version": python_package_version},
        {"name": "reachy-mini", "version": sdk},
        {"name": "websockets", "version": websockets},
    )
    if tuple(package["name"] for package in packages) != _EXPECTED_RUNTIME_PACKAGE_NAMES:
        raise ReachyLocalSdkError
    return hashlib.sha256(canonical_mapping_bytes({"runtime_packages": packages})).hexdigest()


def _metadata_version(distribution: str) -> str:
    try:
        version = importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        raise ReachyLocalSdkError from None
    if type(version) is not str or not version:
        raise ReachyLocalSdkError
    return version


def _observed_daemon_version(mini: object) -> str:
    try:
        client = getattr(mini, "client", None)
        get_status = getattr(client, "get_status", None)
        if not callable(get_status):
            raise ReachyLocalSdkError
        status = get_status()
        version = getattr(status, "version", None)
        if type(version) is not str or not version:
            raise ReachyLocalSdkError
        return version
    except ReachyLocalSdkError:
        raise
    except Exception:
        raise ReachyLocalSdkError from None


def _python_abi() -> str:
    values = {"cpython-311": "cp311", "cpython-312": "cp312"}
    try:
        return values[sys.implementation.cache_tag or ""]
    except KeyError:
        raise ReachyLocalSdkError from None


def _require_runtime_projection(value: object) -> None:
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
    if any(not hasattr(value, field) for field in fields):
        raise ReachyLocalSdkError


def _require_runtime_text(runtime: _RuntimeProjection, field: str) -> str:
    value = getattr(runtime, field, None)
    if type(value) is not str or not value:
        raise ReachyLocalSdkError
    return value


def _sync_method(source: object, name: str) -> Callable[..., object]:
    method = getattr(source, name, None)
    if not callable(method):
        raise ReachyLocalSdkError
    return cast(Callable[..., object], method)


async def _run_sync(operation: Callable[..., object], *args: object) -> object:
    try:
        return await asyncio.to_thread(operation, *args)
    except asyncio.CancelledError:
        raise
    except BaseException:
        raise ReachyLocalSdkError from None


def _coerce_antenna_positions(value: object) -> tuple[float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ReachyLocalSdkError
    positions = cast(Sequence[object], value)
    return _coerce_finite_float(positions[0]), _coerce_finite_float(positions[1])


def _coerce_finite_float(value: object) -> float:
    if type(value) not in {int, float}:
        raise ReachyLocalSdkError
    if type(value) is bool:
        raise ReachyLocalSdkError
    result = float(cast(int | float, value))
    if not math.isfinite(result):
        raise ReachyLocalSdkError
    return result


def _finite_positive(value: object, *, max_value: float) -> bool:
    if type(value) not in {int, float} or type(value) is bool:
        return False
    number = float(cast(int | float, value))
    return math.isfinite(number) and 0.0 < number <= max_value


def _finite_positive_or_zero(value: object, *, max_value: float) -> bool:
    if type(value) not in {int, float} or type(value) is bool:
        return False
    number = float(cast(int | float, value))
    return math.isfinite(number) and 0.0 <= number <= max_value


def _require_reachy_native_audio(value: AudioFormat) -> None:
    if value != REACHY_SDK_DECLARED_NATIVE_AUDIO_FORMAT:
        raise ReachyLocalSdkError


def _movements_from_running_ids(values: Sequence[str]) -> tuple[ReachyMovement, ...]:
    result: list[ReachyMovement] = []
    for value in values:
        if type(value) is not str or not value:
            raise ReachyLocalSdkError
        result.append(ReachyMovement(uuid=value, status="running"))
    return tuple(result)


__all__ = [
    "ReachyAntennaPttInput",
    "ReachyLocalCleanupReceipt",
    "ReachyLocalMediaPort",
    "ReachyLocalPttBinding",
    "ReachyLocalSdkAdapter",
    "ReachyLocalSdkBackend",
    "ReachyLocalSdkError",
    "ReachyMovement",
    "ReachyMiniLocalSdkBackend",
    "build_production_reachy_local_sdk_adapter",
    "build_production_reachy_local_ptt_binding",
]
