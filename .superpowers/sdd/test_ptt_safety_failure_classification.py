"""Offline classifier only: injected causes do not establish the v1 initiating cause."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from uuid import UUID

import pytest

from tuntun_contracts.poc.framing import PttSessionOutcome
from tuntun_core.adapters.openai.poc_voice import OpenAITurnTransport, _OpenAITurnFinalizer
from tuntun_core.adapters.poc.fake_voice import FakeVoiceScript, fake_voice_pipeline
from tuntun_core.adapters.reachy.production_ptt import (
    ReachyLivePttSafetyAuthority,
    ReachyLiveVoiceTurn,
    ReachyTalkError,
    _SystemMonotonicClock,
    _cleanup_turn,
)
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    PrivacyOperationTracker,
)
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
from tuntun_testing.fake_clock import FakeClock

from tests.integration.test_turn_cancellation import _BudgetFake
from tests.unit.reachy.test_live_ptt_safety_authority import _SafetyBridge, _complete_ptt_receipt


class _Client:
    def __init__(self) -> None:
        self.close_calls = 0

    async def close(self) -> None:
        self.close_calls += 1


@pytest.mark.parametrize(
    "scenario,outcome,registry_fault,release_note,expected_state",
    [
        ("registry_fault_valid_receipt", PttSessionOutcome.COMPLETED, True, False,
         CoordinatorState.SAFETY_BLOCKED),
        ("healthy_registry_incomplete_proof", PttSessionOutcome.CLEANUP_INCOMPLETE,
         False, True, CoordinatorState.SAFETY_BLOCKED),
        ("session_timeout_complete_receipt", PttSessionOutcome.SESSION_TIMEOUT,
         False, False, CoordinatorState.IDLE),
    ],
)
def test_actual_cleanup_failure_classification(
    scenario: str,
    outcome: PttSessionOutcome,
    registry_fault: bool,
    release_note: bool,
    expected_state: CoordinatorState,
) -> None:
    async def exercise() -> None:
        baseline = asyncio.all_tasks()
        turn_id = UUID(int=404)
        tracker = PrivacyOperationTracker(None)
        authority = ReachyLivePttSafetyAuthority()
        budget = _BudgetFake()
        coordinator = TurnCoordinator(
            budget, authority, FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
            operations=tracker,
            safety_retry_limit=1,
            safety_attempt_timeout=0.25,
            tracked_join_timeout=0.25,
            reconciliation_timeout=0.25,
        )
        sessions = SessionManager(coordinator)
        bridge = _SafetyBridge(receipt=_complete_ptt_receipt(turn_id), outcome=outcome)
        binding = authority.bind(turn_id=turn_id, bridge=bridge)
        client = _Client()
        transport = OpenAITurnTransport(client, turn_id=turn_id)
        finalizer = _OpenAITurnFinalizer(
            transport=transport, sessions=sessions, turn_id=turn_id,
        )
        pipeline, _ = fake_voice_pipeline(FakeVoiceScript(), clock=_SystemMonotonicClock())
        voice = ReachyLiveVoiceTurn(
            pipeline=pipeline, provider_cancellation=transport, finalizer=finalizer.finalize,
        )
        try:
            async with asyncio.timeout(3):
                await binding.__aenter__()
                admitted = await sessions.open(UUID(int=405), turn_id)
                assert admitted.turn_id == turn_id
                # Actual supported fault latch; no substitute drain/cleanup implementation.
                if registry_fault:
                    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
                error = await _cleanup_turn(
                    live_voice=voice,
                    outcome=outcome,
                    bridge=bridge,
                    safety_binding=binding,
                    safety_binding_entered=True,
                )
                notes = tuple(getattr(error, "__notes__", ()))
                expected_notes = ("additional live PTT safety release failure",) if release_note else ()
                assert notes == expected_notes
                assert coordinator.state is expected_state
                assert sessions.inflight_operation_count == 0
                assert client.close_calls == 1
                assert len(bridge.close_reasons) == 2  # authority stop + adapter direct close
                assert authority._active_bridge is None
                assert authority._active_turn_id is None
                assert authority._close_task is None
                assert not tracker._entries
                assert not tracker._waiters
                record = coordinator.safety_blocked_record
                if expected_state is CoordinatorState.SAFETY_BLOCKED:
                    assert type(error) is ReachyTalkError
                    assert sessions.active is not None
                    assert sessions.active.turn_id == turn_id
                    assert coordinator.active_turn_id() == turn_id
                    assert len(tracker._turns) == 1
                    assert record is not None
                    if registry_fault:
                        assert record.failure_codes == ("provider_operations:unproven",)
                        assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
                        assert budget.reconciliations == []
                    else:
                        assert record.failure_codes == ("reachy:error:ReachyLivePttSafetyError:1",)
                        assert tracker._fault is None
                else:
                    assert error is None
                    assert sessions.active is None
                    assert coordinator.active_turn_id() is None
                    assert record is None
                    assert not tracker._turns
                    assert len(budget.reconciliations) == 1
                    assert tracker._fault is None
                print({
                    "scenario": scenario,
                    "state": coordinator.state.value,
                    "notes": notes,
                    "safety_failures": None if record is None else record.failure_codes,
                    "operation_fault": None if tracker._fault is None else tracker._fault.value,
                    "operation_count": len(tracker._entries),
                    "turn_count": len(tracker._turns),
                    "reconciliation_count": len(budget.reconciliations),
                })
                # Observe real owned work before asyncio.run's implicit cancellation.
                owned = asyncio.all_tasks() - baseline
                if owned:
                    done, pending = await asyncio.wait(owned, timeout=0.5)
                    assert not pending
                    for task in done:
                        assert not task.cancelled()
                        assert task.exception() is None
                assert not (asyncio.all_tasks() - baseline)
        finally:
            # Failure-only bounded cleanup, never used to make success assertions pass.
            leftovers = asyncio.all_tasks() - baseline
            for task in leftovers:
                task.cancel()
            if leftovers:
                _, pending = await asyncio.wait(leftovers, timeout=0.5)
                assert not pending, "scratch diagnostic left cancellation-resistant work"

    asyncio.run(exercise())
