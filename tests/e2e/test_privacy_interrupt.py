from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.ports import TurnInput
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
from tuntun_core.workflows.contract_workflow import ContractConversationWorkflow
from tuntun_core.workflows.conversation import (
    SYNTHETIC_NO_PROVIDER_TRANSPORT,
    LinearConversationEngine,
)
from tuntun_testing.fake_clock import FakeClock

_ACTIVE_STAGES = ("audio", "start", "stt", "identity", "llm", "tts", "playback")


class _StageGate:
    def __init__(self, target: str) -> None:
        self.target = target
        self.entered = asyncio.Event()
        self.cancelled = False
        self.events: list[str] = []

    async def pass_or_block(self, stage: str) -> None:
        self.events.append(stage)
        if stage != self.target:
            return
        self.entered.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise


class _Audio:
    def __init__(self, gate: _StageGate) -> None:
        self._gate = gate

    async def consume_once(self, turn: TurnInput) -> bytes:
        del turn
        await self._gate.pass_or_block("audio")
        return b"synthetic-wav"


class _Ports:
    def __init__(self, gate: _StageGate) -> None:
        self._gate = gate
        self.finished: list[UUID] = []

    async def start(self, turn_id: UUID) -> None:
        del turn_id
        await self._gate.pass_or_block("start")

    async def transcribe(self, wav_bytes: bytes) -> object:
        assert wav_bytes == b"synthetic-wav"
        await self._gate.pass_or_block("stt")
        return object()

    async def guest_identity(self) -> str:
        await self._gate.pass_or_block("identity")
        return "guest"

    async def generate(self, transcript: object, identity: str) -> str:
        del transcript
        assert identity == "guest"
        await self._gate.pass_or_block("llm")
        return "synthetic-answer"

    async def synthesize(self, answer: str) -> bytes:
        assert answer == "synthetic-answer"
        await self._gate.pass_or_block("tts")
        return b"synthetic-pcm"

    async def play(self, turn_id: UUID, pcm: bytes) -> None:
        del turn_id
        assert pcm == b"synthetic-pcm"
        await self._gate.pass_or_block("playback")

    async def finish(self, turn_id: UUID) -> None:
        self.finished.append(turn_id)


class _Reachy:
    def __init__(self) -> None:
        self.stopped: list[UUID | None] = []
        self.stop_latencies_ms: list[int] = []

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        started = time.monotonic_ns()
        self.stopped.append(turn_id)
        receipt = SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )
        self.stop_latencies_ms.append((time.monotonic_ns() - started + 999_999) // 1_000_000)
        return receipt


class _Budget:
    def __init__(self) -> None:
        self.reconciliations: list[BudgetReconciliationRequest] = []

    async def reconcile_turn(
        self,
        request: BudgetReconciliationRequest,
    ) -> tuple[()]:
        self.reconciliations.append(request)
        return ()


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", _ACTIVE_STAGES)
async def test_privacy_interrupts_every_active_pipeline_stage_once(stage: str) -> None:
    private_sentinel = "synthetic-private-privacy-interrupt"
    gate = _StageGate(stage)
    ports = _Ports(gate)
    reachy = _Reachy()
    budget = _Budget()
    coordinator = TurnCoordinator(
        budget=budget,
        reachy=reachy,
        clock=FakeClock(datetime(2026, 8, 27, tzinfo=UTC)),
    )
    engine = LinearConversationEngine(
        ports,
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        allow_legacy_guest_identity=True,
        accepts_results=coordinator.accepts_results,
    )
    workflow = ContractConversationWorkflow(_Audio(gate), engine, coordinator)
    turn = TurnInput(turn_id=uuid4(), household_id=uuid4(), device_id=uuid4())
    await coordinator.start(turn.turn_id)
    task = asyncio.create_task(workflow.run(turn))
    await asyncio.wait_for(gate.entered.wait(), timeout=1)

    await asyncio.wait_for(coordinator.cancel(turn.turn_id, "privacy"), timeout=0.250)
    output = await asyncio.wait_for(task, timeout=1)

    assert output.outcome == "cancelled"
    assert gate.cancelled is True
    assert reachy.stopped == [turn.turn_id]
    assert max(reachy.stop_latencies_ms) <= 250
    assert coordinator.state is CoordinatorState.IDLE
    assert coordinator.active_turn_id() is None
    visited = tuple(event for event in gate.events if event in _ACTIVE_STAGES)
    assert visited[-1] == stage
    assert not set(visited).intersection(_ACTIVE_STAGES[_ACTIVE_STAGES.index(stage) + 1 :])
    assert private_sentinel not in repr(
        (coordinator.health.safety_blocks, coordinator.health.detached_barrier_errors)
    )
