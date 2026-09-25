"""Deterministic diagnostic of delayed live-factory setup, not a repair claim."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from tuntun_contracts.poc.framing import ControlFrame, ControlKind, PttSessionOutcome
from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge
from tuntun_core.bootstrap import installed_live_cloud_production as installed

from tests.fixtures import offline_reachy_ptt as boundary_module
from tests.integration.test_installed_guest_ptt_offline import (
    installed_offline_ptt,
    test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities as _rehearse,
)
from tests.unit.edge.test_reachy_ptt import FakeClock


def test_delayed_factory_after_edge_handshake_deadline(
    installed_offline_ptt: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = installed_offline_ptt
    bridge_trace = []

    def observe(bridge: Any, stage: str) -> None:
        bridge_trace.append((
            stage,
            bridge._closed,
            bridge._cleanup_started,
            None if bridge.final_outcome is None else bridge.final_outcome.value,
            bridge.final_safety_receipt is not None,
        ))

    def traced(method: Any, name: str) -> Any:
        async def call(bridge: Any, *args: Any, **kwargs: Any) -> Any:
            observe(bridge, name + ":start")
            try:
                result = await method(bridge, *args, **kwargs)
            except BaseException as error:
                observe(bridge, name + ":" + type(error).__name__)
                raise
            observe(bridge, name + ":return")
            return result
        return call

    for name in ("send", "receive", "_cleanup_protocol", "_read_until_receipt", "_fail_closed"):
        monkeypatch.setattr(SshPttBridge, name, traced(getattr(SshPttBridge, name), name))

    class EventClock(FakeClock):
        def __init__(self) -> None:
            super().__init__(now=10.0)
            self.handshake_waiting = asyncio.Event()

        async def sleep_until(self, deadline: float) -> None:
            if deadline == 15.0:
                self.handshake_waiting.set()
            await super().sleep_until(deadline)

    clock = EventClock()
    monkeypatch.setattr(boundary_module, "_BoundaryClock", lambda: clock)
    original_open = installed.OpenAILiveVoiceTurnFactory.open
    gate_observed = False

    async def delayed_open(factory: Any, **kwargs: Any) -> Any:
        nonlocal gate_observed
        await asyncio.wait_for(clock.handshake_waiting.wait(), timeout=2)
        assert len(state.boundary.edge_tasks) == 1
        process = state.boundary.processes[0]
        assert not process.core_frames
        clock.advance_to(15.0)
        edge_outcome = await asyncio.wait_for(
            asyncio.shield(state.boundary.edge_tasks[0]), timeout=3
        )
        assert edge_outcome is PttSessionOutcome.SESSION_TIMEOUT
        kinds = [
            frame.control.kind for frame in process.edge_frames if isinstance(frame, ControlFrame)
        ]
        assert kinds == [ControlKind.ERROR, ControlKind.SAFETY_RECEIPT]
        gate_observed = True
        return await original_open(factory, **kwargs)

    monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", delayed_open)
    failure: BaseException | None = None
    try:
        _rehearse(state)
    except BaseException as error:
        failure = error
    assert gate_observed, type(failure).__name__
    assert failure is not None
    bridge = state.boundary.bridges[0]
    tracker = state.containers[0].core.operations
    receipt = bridge.final_safety_receipt
    snapshot = {
        "error_type": type(failure).__name__,
        "notes": tuple(getattr(failure, "__notes__", ())),
        "edge_outcomes": [outcome.value for outcome in state.boundary.edge_outcomes],
        "bridge_outcome": None if bridge.final_outcome is None else bridge.final_outcome.value,
        "receipt_present": receipt is not None,
        "receipt_complete": receipt is not None and receipt.is_complete(),
        "controls": state.control_trace,
        "coordinator_state": state.containers[0].turn_coordinator.state.value,
        "registry_fault": None if tracker._fault is None else tracker._fault.value,
        "remaining_operations": len(tracker._entries),
        "bridge_trace": bridge_trace,
    }
    print(snapshot)
    assert all(task.done() for task in state.boundary.edge_tasks)
    assert all(process.closed for process in state.boundary.processes)
    # The deliberate timeout cannot invoke STT/reasoning/TTS.
    assert state.requests == []
    assert type(failure).__name__ == "ReachyTalkError"
    assert "additional live PTT safety release failure" in getattr(failure, "__notes__", ())
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert receipt is not None and receipt.is_complete()
    assert tracker._fault is None and not tracker._entries
