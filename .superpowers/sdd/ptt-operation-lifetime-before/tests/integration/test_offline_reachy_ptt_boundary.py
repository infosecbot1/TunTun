from __future__ import annotations

import asyncio
from collections import Counter
from pathlib import Path

import pytest
from tuntun_contracts.poc.framing import (
    ControlFrame,
    ControlKind,
    PttInputMode,
    PttSessionOutcome,
)
from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05StateStatus,
)
from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime

import tests.fixtures.reachy_a05_commissioning as commissioning_fixture
from tests.fixtures.offline_reachy_ptt import _BytePipe, install_offline_ptt_boundary
from tests.fixtures.reachy_a05_commissioning import (
    private_repository,
    publish_state_with_status,
)


def _publish_terminal_toggle_active(
    repository: ReachyA05CommissioningRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_deployment_for_status = commissioning_fixture.deployment_for_status
    original_valid_deployment = commissioning_fixture.valid_deployment

    def terminal_valid_deployment(**updates: object) -> object:
        updates.setdefault("ptt_input_mode", PttInputMode.CORE_TERMINAL_TOGGLE)
        return original_valid_deployment(**updates)

    def terminal_deployment_for_status(**kwargs: object) -> object:
        return original_deployment_for_status(
            **kwargs,
            ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
        )

    monkeypatch.setattr(
        commissioning_fixture,
        "valid_deployment",
        terminal_valid_deployment,
    )
    monkeypatch.setattr(
        commissioning_fixture,
        "deployment_for_status",
        terminal_deployment_for_status,
    )
    publish_state_with_status(repository, ReachyA05StateStatus.ACTIVE)


def _control_counts(frames: list[object]) -> Counter[ControlKind]:
    return Counter(frame.control.kind for frame in frames if isinstance(frame, ControlFrame))


@pytest.mark.asyncio
async def test_offline_pipe_retains_eof_after_draining_queued_bytes() -> None:
    pipe = _BytePipe()
    await pipe.write(b"abcd")
    await pipe.write(b"ef")
    await pipe.close_writer()

    assert await pipe.read(2) == b"ab"
    assert await pipe.read(2) == b"cd"
    assert await pipe.read(2) == b"ef"
    assert await pipe.read(2) == b""
    assert await asyncio.wait_for(pipe.read(2), timeout=0.25) == b""
    with pytest.raises(RuntimeError, match="closed"):
        await pipe.write(b"late")


@pytest.mark.asyncio
async def test_real_core_edge_protocol_crosses_offline_physical_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    boundary = install_offline_ptt_boundary(monkeypatch)
    repository = private_repository(tmp_path)
    _publish_terminal_toggle_active(repository, monkeypatch)

    outcome = await ReachyA05TalkRuntime(repository).run_fake_turn()

    assert outcome is PttSessionOutcome.COMPLETED
    assert boundary.edge_outcomes == [PttSessionOutcome.COMPLETED]
    assert len(boundary.bridges) == 1
    assert boundary.bridges[0].final_safety_receipt is not None
    assert boundary.bridges[0].final_safety_receipt.is_complete()
    assert boundary.bridges[0].final_outcome is PttSessionOutcome.COMPLETED
    assert all(task.done() for task in boundary.edge_tasks)
    assert all(item.closed for item in boundary.inputs)
    assert all(item.closed and item.close_calls == 1 for item in boundary.processes)
    assert b"".join(boundary.media[0].playback)
    core_controls = _control_counts(boundary.processes[0].core_frames)
    edge_controls = _control_counts(boundary.processes[0].edge_frames)
    assert core_controls[ControlKind.SESSION_OPEN] == 1
    assert core_controls[ControlKind.PTT_START] == 1
    assert core_controls[ControlKind.PTT_SUBMIT] == 1
    assert core_controls[ControlKind.PLAYBACK_START] == 1
    assert core_controls[ControlKind.PLAYBACK_END] == 1
    assert core_controls[ControlKind.SAFETY_ACK] == 1
    assert edge_controls[ControlKind.SESSION_READY] == 1
    assert edge_controls[ControlKind.CAPTURE_START] == 1
    assert edge_controls[ControlKind.CAPTURE_END] == 1
    assert edge_controls[ControlKind.SAFETY_RECEIPT] == 1
    assert edge_controls[ControlKind.SAFETY_ACK] == 0


@pytest.mark.asyncio
async def test_caller_cancellation_closes_all_offline_boundary_owners(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    boundary = install_offline_ptt_boundary(monkeypatch)
    repository = private_repository(tmp_path)
    _publish_terminal_toggle_active(repository, monkeypatch)
    turn = asyncio.create_task(ReachyA05TalkRuntime(repository).run_fake_turn())

    await asyncio.wait_for(boundary.input_created.wait(), timeout=1.0)
    turn.cancel()

    with pytest.raises(asyncio.CancelledError):
        await turn
    assert all(task.done() for task in boundary.edge_tasks)
    assert all(item.closed for item in boundary.inputs)
    assert all(item.closed and item.close_calls == 1 for item in boundary.processes)
