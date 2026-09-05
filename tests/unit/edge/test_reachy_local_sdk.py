from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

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
