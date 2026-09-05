from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import SimpleNamespace

import pytest
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_edge.adapters.reachy.local_sdk import (
    ReachyLocalSdkAdapter,
    ReachyLocalSdkError,
    ReachyMovement,
)
from tuntun_edge.poc.ports import ReachyLocalMediaPort

from tests.fixtures.reachy_a05_commissioning import valid_runtime


@dataclass(frozen=True, slots=True)
class _ControllerObservation:
    state: str


class _SdkDouble:
    def __init__(
        self,
        *,
        controller_state: str = "owned",
        local_capture: bool = True,
        independent_stop: bool = True,
        new_capture_rejected: bool = True,
        owned_buffers_cleared: bool = True,
        initial_movements: Sequence[ReachyMovement] | None = None,
        remaining_movements: Sequence[ReachyMovement] | None = None,
        stop_results: Mapping[str, bool] | None = None,
    ) -> None:
        self.connection_mode = "localhost_only"
        self.runtime = valid_runtime()
        self.controller_state = controller_state
        self.local_capture = local_capture
        self.independent_stop = independent_stop
        self.new_capture_rejected = new_capture_rejected
        self.owned_buffers_cleared = owned_buffers_cleared
        self.stop_results = {} if stop_results is None else dict(stop_results)
        self.remaining_movements = () if remaining_movements is None else tuple(remaining_movements)
        self.calls: list[str] = []
        self.movements = tuple(
            initial_movements
            if initial_movements is not None
            else (
                ReachyMovement(uuid="arm-left", status="running"),
                ReachyMovement(uuid="head", status="running"),
            )
        )

    async def observe_controller(self) -> _ControllerObservation:
        self.calls.append("observe_controller")
        return _ControllerObservation(self.controller_state)

    async def has_local_capture_input(self) -> bool:
        self.calls.append("has_local_capture_input")
        return self.local_capture

    async def has_independent_stop_input(self) -> bool:
        self.calls.append("has_independent_stop_input")
        return self.independent_stop

    async def reject_new_capture(self) -> bool:
        self.calls.append("reject_new_capture")
        return self.new_capture_rejected

    async def disable_audio_reactive(self) -> bool:
        self.calls.append("disable_audio_reactive")
        return True

    async def stop_recording(self) -> bool:
        self.calls.append("stop_recording")
        return True

    async def stop_playback(self) -> bool:
        self.calls.append("stop_playback")
        return True

    async def enumerate_movements(self) -> Sequence[ReachyMovement]:
        self.calls.append("enumerate_movements")
        return self.movements

    async def stop_movement(self, movement_uuid: str) -> bool:
        self.calls.append(f"stop_movement:{movement_uuid}")
        return self.stop_results.get(movement_uuid, True)

    async def reinventory_movements(self) -> Sequence[ReachyMovement]:
        self.calls.append("reinventory_movements")
        return self.remaining_movements

    async def clear_owned_buffers(self) -> bool:
        self.calls.append("clear_owned_buffers")
        return self.owned_buffers_cleared

    async def motion_command(self) -> None:
        self.calls.append("motion_command")


class _FaultingCleanupSdkDouble(_SdkDouble):
    def __init__(self, *, cleanup_failures: set[str]) -> None:
        super().__init__()
        self.cleanup_failures = cleanup_failures

    def _fail_if_requested(self, call: str) -> None:
        if call in self.cleanup_failures:
            raise RuntimeError(f"injected {call} failure")

    async def reject_new_capture(self) -> bool:
        result = await super().reject_new_capture()
        self._fail_if_requested("reject_new_capture")
        return result

    async def disable_audio_reactive(self) -> bool:
        result = await super().disable_audio_reactive()
        self._fail_if_requested("disable_audio_reactive")
        return result

    async def stop_recording(self) -> bool:
        result = await super().stop_recording()
        self._fail_if_requested("stop_recording")
        return result

    async def stop_playback(self) -> bool:
        result = await super().stop_playback()
        self._fail_if_requested("stop_playback")
        return result

    async def stop_movement(self, movement_uuid: str) -> bool:
        result = await super().stop_movement(movement_uuid)
        self._fail_if_requested(f"stop_movement:{movement_uuid}")
        return result

    async def reinventory_movements(self) -> Sequence[ReachyMovement]:
        result = await super().reinventory_movements()
        self._fail_if_requested("reinventory_movements")
        return result

    async def clear_owned_buffers(self) -> bool:
        result = await super().clear_owned_buffers()
        self._fail_if_requested("clear_owned_buffers")
        return result


class _MediaDouble:
    async def open_capture(self, *, output_format: object, max_frame_bytes: int) -> None:
        del output_format, max_frame_bytes

    async def read_capture(self) -> bytes | None:
        return None

    async def close_capture(self) -> bool:
        return True

    async def open_playback(self, *, input_format: object) -> None:
        del input_format

    async def write_playback(self, pcm: bytes) -> None:
        del pcm

    async def close_playback(self) -> bool:
        return True

    async def stop_recording(self) -> bool:
        return True

    async def stop_playback(self) -> bool:
        return True

    async def stop_motion(self) -> bool:
        return True

    async def disable_audio_reactive(self) -> bool:
        return True


def test_adapter_exposes_injected_media_port_for_ptt_session_composition() -> None:
    media = _MediaDouble()
    adapter = ReachyLocalSdkAdapter(_SdkDouble(), expected_runtime=valid_runtime(), media=media)

    assert adapter.media is media
    assert isinstance(adapter.media, ReachyLocalMediaPort)


@pytest.mark.asyncio
async def test_adapter_qualifies_localhost_only_and_cleans_up_exactly_once() -> None:
    sdk = _SdkDouble()
    adapter = ReachyLocalSdkAdapter(sdk, expected_runtime=valid_runtime())

    await adapter.qualify_for_ptt(input_mode=PttInputMode.REACHY_LOCAL)
    first = await adapter.cleanup_once()
    second = await adapter.cleanup_once()

    assert first.complete is True
    assert second is first
    assert sdk.calls == [
        "observe_controller",
        "has_local_capture_input",
        "has_independent_stop_input",
        "reject_new_capture",
        "disable_audio_reactive",
        "stop_recording",
        "stop_playback",
        "enumerate_movements",
        "stop_movement:arm-left",
        "stop_movement:head",
        "reinventory_movements",
        "clear_owned_buffers",
    ]
    assert "motion_command" not in sdk.calls


@pytest.mark.asyncio
async def test_cleanup_receipt_derives_capture_rejection_and_buffer_clear_facts() -> None:
    sdk = _SdkDouble(new_capture_rejected=False, owned_buffers_cleared=False)

    receipt = await ReachyLocalSdkAdapter(sdk, expected_runtime=valid_runtime()).cleanup_once()

    assert receipt.complete is False
    assert receipt.new_capture_rejected is False
    assert receipt.owned_buffers_cleared is False
    assert "reject_new_capture" in sdk.calls
    assert "clear_owned_buffers" in sdk.calls


@pytest.mark.asyncio
async def test_cleanup_attempts_every_independent_action_after_sdk_faults() -> None:
    sdk = _FaultingCleanupSdkDouble(
        cleanup_failures={
            "disable_audio_reactive",
            "stop_playback",
            "stop_movement:head",
            "reinventory_movements",
            "clear_owned_buffers",
        }
    )

    receipt = await ReachyLocalSdkAdapter(sdk, expected_runtime=valid_runtime()).cleanup_once()

    assert receipt.complete is False
    assert receipt.new_capture_rejected is True
    assert receipt.recording_stopped is True
    assert receipt.playback_stopped is False
    assert receipt.motion_stopped is False
    assert receipt.audio_reactive_disabled is False
    assert receipt.owned_buffers_cleared is False
    assert sdk.calls == [
        "reject_new_capture",
        "disable_audio_reactive",
        "stop_recording",
        "stop_playback",
        "enumerate_movements",
        "stop_movement:arm-left",
        "stop_movement:head",
        "reinventory_movements",
        "clear_owned_buffers",
    ]


@pytest.mark.asyncio
async def test_cleanup_receipt_treats_unknown_remaining_movement_as_not_terminal_safe() -> None:
    sdk = _SdkDouble(remaining_movements=(ReachyMovement(uuid="mystery-servo", status="unknown"),))

    receipt = await ReachyLocalSdkAdapter(sdk, expected_runtime=valid_runtime()).cleanup_once()

    assert receipt.motion_stopped is False
    assert receipt.complete is False


@pytest.mark.asyncio
async def test_cleanup_stops_initial_unknown_before_accepting_empty_reinventory() -> None:
    sdk = _SdkDouble(
        initial_movements=(ReachyMovement(uuid="mystery-servo", status="unknown"),),
        remaining_movements=(),
    )

    receipt = await ReachyLocalSdkAdapter(sdk, expected_runtime=valid_runtime()).cleanup_once()

    assert receipt.motion_stopped is True
    assert receipt.complete is True
    assert "stop_movement:mystery-servo" in sdk.calls


@pytest.mark.asyncio
async def test_cleanup_stops_running_and_unknown_but_not_idle_movements() -> None:
    sdk = _SdkDouble(
        initial_movements=(
            ReachyMovement(uuid="arm-left", status="running"),
            ReachyMovement(uuid="torso", status="idle"),
            ReachyMovement(uuid="head", status="unknown"),
        ),
        remaining_movements=(),
    )

    receipt = await ReachyLocalSdkAdapter(sdk, expected_runtime=valid_runtime()).cleanup_once()

    assert receipt.motion_stopped is True
    assert receipt.complete is True
    assert "stop_movement:arm-left" in sdk.calls
    assert "stop_movement:head" in sdk.calls
    assert "stop_movement:torso" not in sdk.calls


@pytest.mark.asyncio
async def test_cleanup_keeps_receipt_incomplete_when_unknown_stop_fails() -> None:
    sdk = _SdkDouble(
        initial_movements=(ReachyMovement(uuid="mystery-servo", status="unknown"),),
        remaining_movements=(),
        stop_results={"mystery-servo": False},
    )

    receipt = await ReachyLocalSdkAdapter(sdk, expected_runtime=valid_runtime()).cleanup_once()

    assert receipt.motion_stopped is False
    assert receipt.complete is False
    assert "stop_movement:mystery-servo" in sdk.calls


@pytest.mark.asyncio
async def test_reachy_local_mode_requires_proved_local_inputs_before_media() -> None:
    sdk = _SdkDouble(local_capture=False)

    with pytest.raises(ReachyLocalSdkError, match="^reachy-local-sdk-rejected$"):
        await ReachyLocalSdkAdapter(sdk, expected_runtime=valid_runtime()).qualify_for_ptt(
            input_mode=PttInputMode.REACHY_LOCAL
        )

    assert sdk.calls == ["observe_controller", "has_local_capture_input"]


@pytest.mark.asyncio
async def test_controller_collision_rejects_without_cleanup_or_media_calls() -> None:
    sdk = _SdkDouble(controller_state="collision")

    with pytest.raises(ReachyLocalSdkError, match="^reachy-local-sdk-rejected$"):
        await ReachyLocalSdkAdapter(sdk, expected_runtime=valid_runtime()).qualify_for_ptt(
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE
        )

    assert sdk.calls == ["observe_controller"]


class _ProductionMedia:
    def __init__(self, calls: list[object]) -> None:
        self.calls = calls

    def start_recording(self) -> None:
        self.calls.append("media.start_recording")

    def get_audio_sample(self) -> object | None:
        self.calls.append("media.get_audio_sample")
        return None

    def stop_recording(self) -> None:
        self.calls.append("media.stop_recording")

    def start_playing(self) -> None:
        self.calls.append("media.start_playing")

    def push_audio_sample(self, frame: object) -> None:
        self.calls.append(("media.push_audio_sample", frame))

    def stop_playing(self) -> None:
        self.calls.append("media.stop_playing")


class _ProductionMini:
    def __init__(
        self,
        *,
        connection_mode: str,
        media_backend: str,
    ) -> None:
        self.calls: list[object] = [("ReachyMini", connection_mode, media_backend)]
        self.connection_mode = connection_mode
        self.media = _ProductionMedia(self.calls)
        self.client = SimpleNamespace(get_status=lambda: SimpleNamespace(version="4.5.6"))
        self._antenna_positions: list[list[float]] = [[0.0, 0.0]]

    def get_present_antenna_joint_positions(self) -> list[float]:
        self.calls.append("get_present_antenna_joint_positions")
        if len(self._antenna_positions) > 1:
            return self._antenna_positions.pop(0)
        return list(self._antenna_positions[0])

    def cancel_move(self) -> None:
        self.calls.append("cancel_move")

    def disable_wobbling(self) -> None:
        self.calls.append("disable_wobbling")

    def disable_motors(self) -> None:
        self.calls.append("disable_motors")

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        del exc_type, exc_value, traceback
        self.calls.append("__exit__")


class _ProductionMiniWithoutAntenna:
    def __init__(
        self,
        *,
        connection_mode: str,
        media_backend: str,
    ) -> None:
        self.calls: list[object] = [("ReachyMini", connection_mode, media_backend)]
        self.connection_mode = connection_mode
        self.media = _ProductionMedia(self.calls)
        self.client = SimpleNamespace(get_status=lambda: SimpleNamespace(version="4.5.6"))

    def cancel_move(self) -> None:
        self.calls.append("cancel_move")

    def disable_wobbling(self) -> None:
        self.calls.append("disable_wobbling")

    def disable_motors(self) -> None:
        self.calls.append("disable_motors")

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        del exc_type, exc_value, traceback
        self.calls.append("__exit__")


class _ProductionMotion:
    def __init__(self, calls: list[object]) -> None:
        self.calls = calls
        self.remaining = ("11111111-1111-4111-8111-111111111111",)

    async def preflight(self) -> None:
        self.calls.append("motion.preflight")

    async def running_ids(self) -> tuple[str, ...]:
        self.calls.append("motion.running_ids")
        ids = self.remaining
        self.remaining = ()
        return ids

    async def stop(self, movement_id: str) -> None:
        self.calls.append(("motion.stop", movement_id))

    async def stop_playback(self) -> None:
        self.calls.append("motion.stop_playback")


def test_production_factory_composes_localhost_reachy_mini_sdk_media_and_inputs() -> None:
    from tuntun_edge.adapters.reachy.local_sdk import (
        ReachyAntennaPttInput,
        build_production_reachy_local_ptt_binding,
    )
    from tuntun_edge.reachy.native_media import ReachySdkNativeMediaAdapter

    constructed: list[_ProductionMini] = []

    def mini_class(**kwargs: object) -> _ProductionMini:
        assert kwargs == {"connection_mode": "localhost_only", "media_backend": "local"}
        mini = _ProductionMini(
            connection_mode=str(kwargs["connection_mode"]),
            media_backend=str(kwargs["media_backend"]),
        )
        constructed.append(mini)
        return mini

    binding = build_production_reachy_local_ptt_binding(
        expected_runtime=valid_runtime(),
        reachy_mini_class=mini_class,
        runtime_factory=lambda _mini, _motion: valid_runtime(),
        motion_factory=lambda _mini: _ProductionMotion(constructed[0].calls),
        input_poll_interval_seconds=0.0,
    )

    assert len(constructed) == 1
    assert isinstance(binding.sdk_adapter, ReachyLocalSdkAdapter)
    assert isinstance(binding.sdk_adapter.media, ReachySdkNativeMediaAdapter)
    assert isinstance(binding.capture_input, ReachyAntennaPttInput)
    assert binding.capture_input is binding.stop_input
    assert constructed[0].calls == [("ReachyMini", "localhost_only", "local")]


@pytest.mark.asyncio
async def test_production_sdk_factory_composes_without_antenna_input_for_terminal_toggle() -> None:
    from tuntun_edge.adapters.reachy.local_sdk import (
        ReachyLocalSdkAdapter,
        build_production_reachy_local_sdk_adapter,
    )
    from tuntun_edge.reachy.native_media import ReachySdkNativeMediaAdapter

    constructed: list[_ProductionMiniWithoutAntenna] = []

    def mini_class(**kwargs: object) -> _ProductionMiniWithoutAntenna:
        assert kwargs == {"connection_mode": "localhost_only", "media_backend": "local"}
        mini = _ProductionMiniWithoutAntenna(
            connection_mode=str(kwargs["connection_mode"]),
            media_backend=str(kwargs["media_backend"]),
        )
        constructed.append(mini)
        return mini

    sdk_adapter = build_production_reachy_local_sdk_adapter(
        expected_runtime=valid_runtime(),
        reachy_mini_class=mini_class,
        runtime_factory=lambda _mini, _motion: valid_runtime(),
        motion_factory=lambda _mini: _ProductionMotion(constructed[0].calls),
    )

    assert isinstance(sdk_adapter, ReachyLocalSdkAdapter)
    assert isinstance(sdk_adapter.media, ReachySdkNativeMediaAdapter)

    await sdk_adapter.qualify_for_ptt(input_mode=PttInputMode.CORE_TERMINAL_TOGGLE)

    assert constructed[0].calls == [
        ("ReachyMini", "localhost_only", "local"),
        "motion.preflight",
    ]


@pytest.mark.asyncio
async def test_production_backend_qualifies_and_cleans_real_local_sdk_surfaces() -> None:
    from tuntun_edge.adapters.reachy.local_sdk import (
        build_production_reachy_local_ptt_binding,
    )

    mini = _ProductionMini(connection_mode="localhost_only", media_backend="local")
    motion = _ProductionMotion(mini.calls)
    binding = build_production_reachy_local_ptt_binding(
        expected_runtime=valid_runtime(),
        reachy_mini_class=lambda **_kwargs: mini,
        runtime_factory=lambda _mini, _motion: valid_runtime(),
        motion_factory=lambda _mini: motion,
        input_poll_interval_seconds=0.0,
    )

    await binding.sdk_adapter.qualify_for_ptt(input_mode=PttInputMode.REACHY_LOCAL)
    receipt = await binding.sdk_adapter.cleanup_once()

    assert receipt.complete is True
    assert mini.calls == [
        ("ReachyMini", "localhost_only", "local"),
        "motion.preflight",
        "get_present_antenna_joint_positions",
        "get_present_antenna_joint_positions",
        "media.stop_recording",
        "disable_wobbling",
        "media.stop_recording",
        "motion.stop_playback",
        "media.stop_playing",
        "motion.running_ids",
        ("motion.stop", "11111111-1111-4111-8111-111111111111"),
        "motion.running_ids",
        "__exit__",
    ]


@pytest.mark.asyncio
async def test_antenna_input_maps_right_press_release_to_capture_and_left_press_to_stop() -> None:
    from tuntun_edge.adapters.reachy.local_sdk import ReachyAntennaPttInput

    class Antennas:
        def __init__(self) -> None:
            self.samples = [
                [0.0, 0.0],
                [-0.24, 0.0],
                [-0.28, 0.0],
                [0.0, 0.0],
                [0.0, 0.24],
            ]

        def get_present_antenna_joint_positions(self) -> list[float]:
            if len(self.samples) > 1:
                return self.samples.pop(0)
            return self.samples[0]

    input_port = ReachyAntennaPttInput(Antennas(), poll_interval_seconds=0.0)

    await asyncio.wait_for(input_port.wait_for_start(), timeout=0.1)
    await asyncio.wait_for(input_port.wait_for_submit(), timeout=0.1)
    await asyncio.wait_for(input_port.wait_for_stop(), timeout=0.1)


@pytest.mark.parametrize(
    "mini",
    (
        SimpleNamespace(connection_mode="network"),
        SimpleNamespace(connection_mode="localhost_only", media=SimpleNamespace()),
        SimpleNamespace(
            connection_mode="localhost_only",
            media=SimpleNamespace(
                start_recording=lambda: None,
                get_audio_sample=lambda: None,
                stop_recording=lambda: None,
                start_playing=lambda: None,
                push_audio_sample=lambda _frame: None,
                stop_playing=lambda: None,
            ),
        ),
    ),
)
def test_production_factory_rejects_unavailable_sdk_media_or_input(mini: object) -> None:
    from tuntun_edge.adapters.reachy.local_sdk import build_production_reachy_local_ptt_binding

    with pytest.raises(ReachyLocalSdkError, match="^reachy-local-sdk-rejected$"):
        build_production_reachy_local_ptt_binding(
            expected_runtime=valid_runtime(),
            reachy_mini_class=lambda **_kwargs: mini,
            runtime_factory=lambda _mini, _motion: valid_runtime(),
            motion_factory=lambda _mini: _ProductionMotion([]),
        )
