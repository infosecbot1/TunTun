from __future__ import annotations

from collections.abc import Sequence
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
        remaining_movements: Sequence[ReachyMovement] | None = None,
    ) -> None:
        self.connection_mode = "localhost_only"
        self.runtime = valid_runtime()
        self.controller_state = controller_state
        self.local_capture = local_capture
        self.independent_stop = independent_stop
        self.new_capture_rejected = new_capture_rejected
        self.owned_buffers_cleared = owned_buffers_cleared
        self.remaining_movements = () if remaining_movements is None else tuple(remaining_movements)
        self.calls: list[str] = []
        self.movements = (
            ReachyMovement(uuid="arm-left", status="running"),
            ReachyMovement(uuid="head", status="running"),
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
        return True

    async def reinventory_movements(self) -> Sequence[ReachyMovement]:
        self.calls.append("reinventory_movements")
        return self.remaining_movements

    async def clear_owned_buffers(self) -> bool:
        self.calls.append("clear_owned_buffers")
        return self.owned_buffers_cleared

    async def motion_command(self) -> None:
        self.calls.append("motion_command")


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
async def test_cleanup_receipt_treats_unknown_remaining_movement_as_not_terminal_safe() -> None:
    sdk = _SdkDouble(remaining_movements=(ReachyMovement(uuid="mystery-servo", status="unknown"),))

    receipt = await ReachyLocalSdkAdapter(sdk, expected_runtime=valid_runtime()).cleanup_once()

    assert receipt.motion_stopped is False
    assert receipt.complete is False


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
