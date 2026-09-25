from __future__ import annotations

import asyncio
import gc
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import cast
from uuid import UUID, uuid4
from weakref import ref

import pytest
import tuntun_core.adapters.openai.poc_voice as poc_voice
import tuntun_core.adapters.reachy.production_ptt as production_ptt
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.poc.framing import PttErrorReason, PttSafetyReceipt, PttSessionOutcome
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.openai.poc_voice import (
    LiveCloudSimulatedTurnError,
    OpenAILiveVoiceTurnFactory,
    OpenAITurnTransport,
    run_live_cloud_simulated_turn,
)
from tuntun_core.adapters.openai.sol import OpenAISol
from tuntun_core.adapters.openai.transcribe import OpenAITranscriber
from tuntun_core.adapters.openai.tts import OpenAITTS
from tuntun_core.adapters.reachy.production_ptt import ReachyLiveVoiceTurn
from tuntun_core.services.poc.live_voice_turn import LiveCloudVoiceTurnPipeline
from tuntun_core.services.poc.operation_tasks import _create_attached_task
from tuntun_core.services.poc.production_live_attempts import LiveVoicePolicySnapshot
from tuntun_core.services.poc.production_tts import ProductionTtsSegmentFactory
from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    PrivacyOperationTracker,
)
from tuntun_core.services.providers.attempts import AttemptRunner, TransientProviderError
from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
from tuntun_core.services.providers.output_pipeline import (
    BoundedSentenceSegmenter,
    OutputPipeline,
)
from tuntun_core.services.providers.redactor import Redactor
from tuntun_core.services.resilience import (
    ProductionResilienceRuntime,
    ProviderCircuitKey,
    build_production_resilience_runtime,
)
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import (
    CoordinatorState,
    SafetyBlockedError,
    TurnCoordinator,
)

from tests.fixtures.reachy_a05_commissioning import private_repository, publish_state_with_status
from tests.integration.test_native_session_admission import _authority
from tests.integration.test_turn_cancellation import _BudgetFake, _ReachyFake

HOUSEHOLD_ID = UUID(int=401)
SUBJECT_ID = UUID(int=402)
SESSION_ID = UUID(int=403)
TURN_ID = UUID(int=404)
NOW = datetime(2026, 9, 9, 9, tzinfo=UTC)
ROOT = b"v" * 32
KEY_ID = "phase1-openai-live-v1"


class _MonotonicClock:
    def now(self) -> float:
        return 1.0

    async def sleep_until(self, deadline: float) -> None:
        del deadline


class _WallClock:
    def now(self) -> datetime:
        return NOW


class _CircuitClock:
    def monotonic(self) -> float:
        return 1.0


class _Sessions:
    def __init__(self, events: list[str], *, fail_open: bool = False) -> None:
        self.events = events
        self.fail_open = fail_open
        self.finished: list[UUID] = []
        self.cancelled: list[tuple[UUID, str]] = []

    async def open(
        self,
        household_id: UUID,
        turn_id: UUID,
        *,
        context_session_id: UUID,
    ) -> object:
        self.events.append("session.open")
        if self.fail_open:
            raise PermissionError("session-unavailable")
        return SimpleNamespace(
            household_id=household_id,
            turn_id=turn_id,
            context_session_id=context_session_id,
        )

    async def finish(self, turn_id: UUID) -> bool:
        self.events.append("session.finish")
        self.finished.append(turn_id)
        return True

    async def cancel(self, turn_id: UUID, reason: str) -> None:
        self.events.append("session.cancel")
        self.cancelled.append((turn_id, reason))


class _Client:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.close_calls = 0

    async def close(self) -> None:
        self.events.append("client.close")
        self.close_calls += 1


class _TrackedSessions(SessionManager):
    def __init__(self, coordinator: TurnCoordinator, events: list[str]) -> None:
        super().__init__(coordinator)
        self.events = events
        self.finished: list[UUID] = []
        self.cancelled: list[tuple[UUID, str]] = []

    async def open(self, *args: object, **kwargs: object) -> object:
        self.events.append("session.open")
        return await super().open(*args, **kwargs)

    async def finish(self, turn_id: UUID) -> bool:
        self.events.append("session.finish")
        self.finished.append(turn_id)
        return await super().finish(turn_id)

    async def cancel(self, turn_id: UUID, reason: str) -> None:
        self.events.append("session.cancel")
        self.cancelled.append((turn_id, reason))
        await super().cancel(turn_id, reason)


def _tracked_sessions(events: list[str], *, native: bool = False):
    authority = _authority() if native else None
    tracker = PrivacyOperationTracker(authority)
    budget, reachy = _BudgetFake(), _ReachyFake()
    coordinator = TurnCoordinator(
        budget,
        reachy,
        _CoordinatorClock(),
        privacy_authority=authority,
        operations=tracker,
        tracked_join_timeout=0.05,
    )
    return tracker, _TrackedSessions(coordinator, events), coordinator, budget, reachy


class _Gateway:
    async def send(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError

    def open_stream(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError


class _Authority:
    async def authorize(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError


class _Budget:
    async def reserve(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError


class _TurnAttempts:
    def track_reservation(self, *_args: object) -> None:
        raise AssertionError

    def complete_reservation(self, *_args: object) -> None:
        raise AssertionError


class _Consent:
    async def require(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError


class _Contexts:
    async def prepare(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError


class _RedactionReceipts:
    async def record(self, *_args: object, **_kwargs: object) -> None:
        raise AssertionError


class _PrivacyReceipts:
    async def record_once(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError


class _ResponseReceipts:
    async def record(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError

    async def require_exact(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError


class _ProposalHandler:
    async def stage(self, *_args: object, **_kwargs: object) -> object:
        raise AssertionError


class _SttActivation:
    async def require_cloud_transcription(self, *_args: object, **_kwargs: object) -> str:
        raise AssertionError


class _TtsActivation:
    async def require_family_voice(self) -> str:
        raise AssertionError


class _CoordinatorClock:
    def now(self) -> datetime:
        return NOW

    def monotonic(self) -> float:
        return 1.0


class _ReconcileBudget:
    async def reconcile_turn(self, request: object) -> tuple[object, ...]:
        del request
        return ()


class _SafetyBridge:
    def __init__(
        self,
        *,
        receipt: PttSafetyReceipt | None,
        outcome: PttSessionOutcome | None,
        close_error: BaseException | None = None,
    ) -> None:
        self._receipt = receipt
        self._outcome = outcome
        self._close_error = close_error
        self.close_reasons: list[PttErrorReason] = []

    @property
    def final_safety_receipt(self) -> PttSafetyReceipt | None:
        return self._receipt

    @property
    def final_outcome(self) -> PttSessionOutcome | None:
        return self._outcome

    async def close(
        self,
        *,
        reason: PttErrorReason = PttErrorReason.TURN_CANCELLED,
    ) -> None:
        self.close_reasons.append(reason)
        if self._close_error is not None:
            raise self._close_error


class _SlowSafetyBridge(_SafetyBridge):
    def __init__(
        self,
        *,
        receipt: PttSafetyReceipt | None,
        outcome: PttSessionOutcome | None,
    ) -> None:
        super().__init__(receipt=receipt, outcome=outcome)
        self.close_started = asyncio.Event()
        self.close_released = asyncio.Event()
        self.close_cancelled = 0

    async def close(
        self,
        *,
        reason: PttErrorReason = PttErrorReason.TURN_CANCELLED,
    ) -> None:
        self.close_reasons.append(reason)
        self.close_started.set()
        try:
            await self.close_released.wait()
        except asyncio.CancelledError:
            self.close_cancelled += 1
            raise


def _policy() -> LiveVoicePolicySnapshot:
    return LiveVoicePolicySnapshot(
        identity_mode="verified_subject",
        identity_confidence_band="high",
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        prompt_bundle_sha256="a" * 64,
        policy_version="phase1-live-voice-v1",
        model_manifest_sha256="b" * 64,
        reasoning_max_input_bytes=65_536,
        reasoning_max_input_units=8_000,
        reasoning_max_output_tokens=1_024,
    )


def _resilience() -> ProductionResilienceRuntime:
    return build_production_resilience_runtime(
        clock=_CircuitClock(),
        transient_provider_errors=(TransientProviderError,),
    )


def _live_factory(
    *,
    sessions: object,
    client_factory: object,
    resilience: ProductionResilienceRuntime | None = None,
    ptt_safety_authority: production_ptt.ReachyLivePttSafetyAuthority | None = None,
    operations: PrivacyOperationTracker | None = None,
) -> OpenAILiveVoiceTurnFactory:
    return OpenAILiveVoiceTurnFactory(
        household_id=HOUSEHOLD_ID,
        subject_id=SUBJECT_ID,
        context_session_id=SESSION_ID,
        sessions=sessions,
        client_factory=client_factory,  # type: ignore[arg-type]
        gateway=_Gateway(),
        authority=_Authority(),
        budget=_Budget(),
        turn_attempts=_TurnAttempts(),
        wall_clock=_WallClock(),
        consent=_Consent(),
        contexts=_Contexts(),
        redactor=Redactor(ROOT, KEY_ID),
        redaction_receipts=_RedactionReceipts(),
        privacy_receipts=_PrivacyReceipts(),
        response_receipts=_ResponseReceipts(),
        proposal_handler=_ProposalHandler(),
        templates=ProductionReasoningTemplateFactory(
            commitment_root=ROOT,
            key_id=KEY_ID,
        ),
        stt_activation_gate=_SttActivation(),
        tts_activation_gate=_TtsActivation(),
        commitment_root=ROOT,
        commitment_key_id=KEY_ID,
        policy=_policy(),
        resilience=_resilience() if resilience is None else resilience,
        ptt_safety_authority=ptt_safety_authority,
        operations=operations,
    )


def _complete_ptt_receipt(
    turn_id: UUID = TURN_ID,
    *,
    motion_stopped: bool = True,
) -> PttSafetyReceipt:
    return PttSafetyReceipt(
        turn_id=turn_id,
        new_capture_rejected=True,
        recording_stopped=True,
        playback_stopped=True,
        motion_stopped=motion_stopped,
        audio_reactive_disabled=True,
        owned_buffers_cleared=True,
    )


def _expected_safety_receipt(turn_id: UUID = TURN_ID) -> SafetyReceipt:
    return SafetyReceipt(
        turn_id=turn_id,
        playback_stopped=True,
        motion_stopped=True,
        buffers_cleared=True,
    )


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_returns_exact_complete_receipt() -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )

    async with authority.bind(turn_id=TURN_ID, bridge=bridge):
        receipt = await authority.stop_all(TURN_ID)

    assert receipt == _expected_safety_receipt()
    assert type(receipt) is SafetyReceipt
    assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_allows_same_turn_retry_and_rejects_stale() -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )

    async with authority.bind(turn_id=TURN_ID, bridge=bridge):
        with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
            await authority.stop_all(uuid4())
        assert bridge.close_reasons == []
        assert await authority.stop_all(TURN_ID) == _expected_safety_receipt()
        assert await authority.stop_all(TURN_ID) == _expected_safety_receipt()
        assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]
        with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
            async with authority.bind(
                turn_id=uuid4(),
                bridge=_SafetyBridge(
                    receipt=_complete_ptt_receipt(uuid4()),
                    outcome=PttSessionOutcome.CANCELLED,
                ),
            ):
                pass

    with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
        await authority.stop_all(TURN_ID)
    with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
        async with authority.bind(turn_id=uuid4(), bridge=bridge):
            pass


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_rejects_global_stop_but_keeps_turn_binding() -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )

    async with authority.bind(turn_id=TURN_ID, bridge=bridge):
        with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
            await authority.stop_all(None)
        assert await authority.stop_all(TURN_ID) == _expected_safety_receipt()


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_retired_bridges_are_weakly_tracked() -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )
    bridge_ref = ref(bridge)

    async with authority.bind(turn_id=TURN_ID, bridge=bridge):
        assert await authority.stop_all(TURN_ID) == _expected_safety_receipt()

    with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
        async with authority.bind(turn_id=uuid4(), bridge=bridge):
            pass

    del bridge
    for _ in range(3):
        gc.collect()
    assert bridge_ref() is None

    next_turn = uuid4()
    next_bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(next_turn),
        outcome=PttSessionOutcome.CANCELLED,
    )
    async with authority.bind(turn_id=next_turn, bridge=next_bridge):
        assert await authority.stop_all(next_turn) == _expected_safety_receipt(next_turn)


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_cancelled_stop_retry_does_not_close_twice() -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    coordinator = TurnCoordinator(
        _ReconcileBudget(),  # type: ignore[arg-type]
        authority,
        _CoordinatorClock(),
        safety_retry_limit=3,
    )
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
        close_error=asyncio.CancelledError(),
    )

    await coordinator.start(TURN_ID)
    binding = authority.bind(turn_id=TURN_ID, bridge=bridge)
    await binding.__aenter__()
    try:
        with pytest.raises(SafetyBlockedError, match="owner_recovery_required"):
            await coordinator.finish(TURN_ID)
    finally:
        with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
            await binding.__aexit__(None, None, None)

    assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
    assert coordinator.safety_blocked_record is not None
    assert coordinator.safety_blocked_record.failure_codes == (
        "reachy:error:CancelledError:1",
        "reachy:error:CancelledError:2",
        "reachy:error:CancelledError:3",
    )


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_retry_joins_slow_close_after_coordinator_timeout() -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    coordinator = TurnCoordinator(
        _ReconcileBudget(),  # type: ignore[arg-type]
        authority,
        _CoordinatorClock(),
        safety_retry_limit=3,
        safety_attempt_timeout=0.05,
    )
    bridge = _SlowSafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )

    await coordinator.start(TURN_ID)
    async with authority.bind(turn_id=TURN_ID, bridge=bridge):
        finish = asyncio.create_task(coordinator.finish(TURN_ID))
        await asyncio.wait_for(bridge.close_started.wait(), timeout=1)
        await asyncio.sleep(0.06)
        bridge.close_released.set()
        assert await finish is True

    assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]
    assert bridge.close_cancelled == 0
    assert coordinator.state is CoordinatorState.IDLE


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_cancelled_caller_retry_joins_owned_close() -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    bridge = _SlowSafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )

    async with authority.bind(turn_id=TURN_ID, bridge=bridge):
        first_stop = asyncio.create_task(authority.stop_all(TURN_ID))
        await asyncio.wait_for(bridge.close_started.wait(), timeout=1)
        first_stop.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first_stop
        bridge.close_released.set()
        assert await authority.stop_all(TURN_ID) == _expected_safety_receipt()

    assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]
    assert bridge.close_cancelled == 0


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_release_observes_pending_owned_close() -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    bridge = _SlowSafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )
    binding = authority.bind(turn_id=TURN_ID, bridge=bridge)
    await binding.__aenter__()
    try:
        first_stop = asyncio.create_task(authority.stop_all(TURN_ID))
        await asyncio.wait_for(bridge.close_started.wait(), timeout=1)
        first_stop.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first_stop

        release = asyncio.create_task(binding.__aexit__(None, None, None))
        await asyncio.sleep(0)
        assert not release.done()
        bridge.close_released.set()
        await release
    finally:
        if bridge.close_released.is_set() is False:
            bridge.close_released.set()

    assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]
    assert bridge.close_cancelled == 0
    with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
        await authority.stop_all(TURN_ID)


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_release_rejects_incomplete_owned_cleanup() -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(motion_stopped=False),
        outcome=PttSessionOutcome.CLEANUP_INCOMPLETE,
    )
    binding = authority.bind(turn_id=TURN_ID, bridge=bridge)
    await binding.__aenter__()
    with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
        await authority.stop_all(TURN_ID)
    with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
        await binding.__aexit__(None, None, None)

    with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
        await authority.stop_all(TURN_ID)
    assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]


@pytest.mark.asyncio
async def test_live_ptt_safety_authority_latches_close_task_factory_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )
    create_calls = 0

    def fail_create_task(
        coroutine: object,
        *,
        name: str | None = None,
    ) -> asyncio.Task[None]:
        nonlocal create_calls
        del coroutine, name
        create_calls += 1
        raise RuntimeError("task factory unavailable")

    monkeypatch.setattr(production_ptt.asyncio, "create_task", fail_create_task)
    binding = authority.bind(turn_id=TURN_ID, bridge=bridge)
    await binding.__aenter__()
    try:
        with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
            await authority.stop_all(TURN_ID)
        with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
            await authority.stop_all(TURN_ID)
    finally:
        with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
            await binding.__aexit__(None, None, None)

    assert create_calls == 1
    assert bridge.close_reasons == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("receipt", "outcome", "close_error"),
    (
        pytest.param(None, PttSessionOutcome.CANCELLED, None, id="missing-receipt"),
        pytest.param(
            _complete_ptt_receipt(uuid4()),
            PttSessionOutcome.CANCELLED,
            None,
            id="wrong-turn",
        ),
        pytest.param(
            _complete_ptt_receipt(motion_stopped=False),
            PttSessionOutcome.CLEANUP_INCOMPLETE,
            None,
            id="incomplete-receipt",
        ),
        pytest.param(
            _complete_ptt_receipt(),
            PttSessionOutcome.CLEANUP_INCOMPLETE,
            None,
            id="cleanup-incomplete-outcome",
        ),
        pytest.param(
            cast(PttSafetyReceipt | None, object()),
            PttSessionOutcome.CANCELLED,
            None,
            id="malformed-receipt",
        ),
        pytest.param(
            _complete_ptt_receipt(),
            PttSessionOutcome.CANCELLED,
            TimeoutError("close timeout"),
            id="close-timeout",
        ),
        pytest.param(
            _complete_ptt_receipt(),
            PttSessionOutcome.CANCELLED,
            RuntimeError("private close detail"),
            id="close-error",
        ),
        pytest.param(
            _complete_ptt_receipt(),
            PttSessionOutcome.CANCELLED,
            asyncio.CancelledError(),
            id="close-cancellation",
        ),
    ),
)
async def test_live_ptt_safety_authority_failures_block_turn_coordinator(
    receipt: PttSafetyReceipt | None,
    outcome: PttSessionOutcome | None,
    close_error: BaseException | None,
) -> None:
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    coordinator = TurnCoordinator(
        _ReconcileBudget(),  # type: ignore[arg-type]
        authority,
        _CoordinatorClock(),
        safety_retry_limit=1,
    )
    bridge = _SafetyBridge(receipt=receipt, outcome=outcome, close_error=close_error)

    await coordinator.start(TURN_ID)
    binding = authority.bind(turn_id=TURN_ID, bridge=bridge)
    await binding.__aenter__()
    try:
        with pytest.raises(SafetyBlockedError, match="owner_recovery_required"):
            await coordinator.finish(TURN_ID)
    finally:
        with pytest.raises(PermissionError, match="^reachy-live-ptt-safety-rejected$"):
            await binding.__aexit__(None, None, None)

    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED


@pytest.mark.asyncio
async def test_live_factory_finish_uses_bound_ptt_authority_from_session_coordinator() -> None:
    events: list[str] = []
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    manager = SessionManager(
        TurnCoordinator(
            _ReconcileBudget(),  # type: ignore[arg-type]
            authority,
            _CoordinatorClock(),
        )
    )
    client = _Client(events)
    factory = _live_factory(
        sessions=manager,
        client_factory=lambda: client,
        ptt_safety_authority=authority,
    )
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )

    async with factory.bind_live_ptt_bridge(turn_id=TURN_ID, bridge=bridge):
        lease = await factory.open(turn_id=TURN_ID, clock=_MonotonicClock())
        await lease.finalize(PttSessionOutcome.COMPLETED)

    assert events == ["client.close"]
    assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]
    assert manager.active is None


@pytest.mark.asyncio
async def test_live_factory_cancel_uses_bound_ptt_authority_from_session_coordinator() -> None:
    events: list[str] = []
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    manager = SessionManager(
        TurnCoordinator(
            _ReconcileBudget(),  # type: ignore[arg-type]
            authority,
            _CoordinatorClock(),
        )
    )
    client = _Client(events)
    factory = _live_factory(
        sessions=manager,
        client_factory=lambda: client,
        ptt_safety_authority=authority,
    )
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )

    async with factory.bind_live_ptt_bridge(turn_id=TURN_ID, bridge=bridge):
        lease = await factory.open(turn_id=TURN_ID, clock=_MonotonicClock())
        await lease.finalize(PttSessionOutcome.PROVIDER_FAILED)

    assert events == ["client.close"]
    assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]
    assert manager.active is None


@pytest.mark.asyncio
async def test_live_factory_open_failure_uses_bound_ptt_authority_before_cleanup() -> None:
    events: list[str] = []
    authority = production_ptt.ReachyLivePttSafetyAuthority()
    manager = SessionManager(
        TurnCoordinator(
            _ReconcileBudget(),  # type: ignore[arg-type]
            authority,
            _CoordinatorClock(),
        )
    )

    def build_client() -> object:
        events.append("client.open")
        raise PermissionError("credential-unavailable")

    factory = _live_factory(
        sessions=manager,
        client_factory=build_client,
        ptt_safety_authority=authority,
    )
    bridge = _SafetyBridge(
        receipt=_complete_ptt_receipt(),
        outcome=PttSessionOutcome.CANCELLED,
    )

    async with factory.bind_live_ptt_bridge(turn_id=TURN_ID, bridge=bridge):
        with pytest.raises(PermissionError, match="credential-unavailable"):
            await factory.open(turn_id=TURN_ID, clock=_MonotonicClock())

    assert events == ["client.open"]
    assert bridge.close_reasons == [PttErrorReason.TURN_CANCELLED]
    assert manager.active is None


@pytest.mark.asyncio
async def test_turn_transport_closes_exact_bound_client_once() -> None:
    turn_id = uuid4()

    class Client:
        def __init__(self) -> None:
            self.close_calls = 0

        async def close(self) -> None:
            self.close_calls += 1

    client = Client()
    transport = OpenAITurnTransport(client, turn_id=turn_id)

    await transport.close_active_transport(turn_id=turn_id)
    await transport.aclose()

    assert client.close_calls == 1


@pytest.mark.asyncio
async def test_turn_transport_rejects_cross_turn_close_without_touching_client() -> None:
    turn_id = uuid4()

    class Client:
        def __init__(self) -> None:
            self.close_calls = 0

        async def close(self) -> None:
            self.close_calls += 1

    client = Client()
    transport = OpenAITurnTransport(client, turn_id=turn_id)

    with pytest.raises(PermissionError, match="^openai_turn_transport_mismatch$"):
        await transport.close_active_transport(turn_id=uuid4())

    assert client.close_calls == 0


@pytest.mark.asyncio
async def test_turn_transport_propagates_provider_close_cancellation() -> None:
    turn_id = uuid4()
    cancellation = asyncio.CancelledError()

    class Client:
        async def close(self) -> None:
            raise cancellation

    transport = OpenAITurnTransport(Client(), turn_id=turn_id)

    with pytest.raises(asyncio.CancelledError) as captured:
        await transport.aclose()

    assert captured.value is cancellation


def test_turn_transport_repr_does_not_expose_client() -> None:
    class Client:
        async def close(self) -> None:
            return None

        def __repr__(self) -> str:
            return "PRIVATE_CLIENT_DETAIL"

    transport = OpenAITurnTransport(Client(), turn_id=uuid4())

    assert repr(transport) == "OpenAITurnTransport()"
    assert "PRIVATE_CLIENT_DETAIL" not in repr(transport)


def test_live_factory_requires_exact_resilience_runtime() -> None:
    with pytest.raises(TypeError, match="openai_live_resilience_required"):
        _live_factory(
            sessions=_Sessions([]),
            client_factory=lambda: _Client([]),
            resilience=object(),  # type: ignore[arg-type]
        )


@pytest.mark.asyncio
async def test_live_factory_composes_exact_production_pipeline_after_session_admission() -> None:
    events: list[str] = []
    operations, sessions, _, _, _ = _tracked_sessions(events)
    client = _Client(events)

    def build_client() -> _Client:
        events.append("client.open")
        return client

    resilience = _resilience()
    lease = await _live_factory(
        sessions=sessions,
        client_factory=build_client,
        resilience=resilience,
        operations=operations,
    ).open(turn_id=TURN_ID, clock=_MonotonicClock())

    assert events == ["session.open", "client.open"]
    assert type(lease.pipeline) is LiveCloudVoiceTurnPipeline
    assert type(lease.pipeline._stt) is OpenAITranscriber
    assert type(lease.pipeline._llm) is OpenAISol
    assert type(lease.pipeline._attempt_runner) is AttemptRunner
    assert lease.pipeline._attempt_runner._operations is operations
    assert lease.pipeline._output_pipeline._attempt_runner is lease.pipeline._attempt_runner
    assert type(lease.pipeline._output_pipeline) is OutputPipeline
    assert type(lease.pipeline._output_pipeline._tts) is OpenAITTS
    assert type(lease.pipeline._output_pipeline._segmenter) is BoundedSentenceSegmenter
    assert type(lease.pipeline._output_pipeline._template_factory) is ProductionTtsSegmentFactory
    assert lease.provider_cancellation is not None
    stt_key = ProviderCircuitKey(provider="openai", purpose="cloud_stt")
    reasoning_key = ProviderCircuitKey(provider="openai", purpose="cloud_reasoning")
    tts_key = ProviderCircuitKey(provider="openai", purpose="cloud_tts")
    assert (
        lease.pipeline._stt._provider_circuit_breaker
        is resilience.provider_circuit_breakers[stt_key]
    )
    assert lease.pipeline._attempt_runner._provider_circuit_breakers == {
        reasoning_key: resilience.provider_circuit_breakers[reasoning_key],
        tts_key: resilience.provider_circuit_breakers[tts_key],
    }
    assert stt_key not in lease.pipeline._attempt_runner._provider_circuit_breakers

    assert lease.execution is not None
    assert lease.pipeline._deadlines._operation_attachments is lease.execution.attachments
    await lease.execution.close_execution()
    await lease.finalize(PttSessionOutcome.COMPLETED)

    assert events == [
        "session.open",
        "client.open",
        "client.close",
        "session.finish",
    ]
    assert client.close_calls == 1
    assert sessions.finished == [TURN_ID]
    assert sessions.cancelled == []


@pytest.mark.asyncio
@pytest.mark.parametrize("native", (False, True))
async def test_tracked_factory_owns_allocation_and_final_transport_close(native: bool) -> None:
    events: list[str] = []
    tracker, sessions, coordinator, budget, _ = _tracked_sessions(events, native=native)
    started, release = asyncio.Event(), asyncio.Event()
    opened = asyncio.Event()
    close_reports = []
    turns = []

    class Client(_Client):
        async def close(self) -> None:
            started.set()
            await release.wait()
            await super().close()

    client = Client(events)

    def build_client() -> Client:
        binding = tracker.require_active_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID)
        with pytest.raises(RuntimeError, match="operation_self_join"):
            tracker.require_not_joining(binding, asyncio.current_task())
        return client

    async def owner() -> None:
        turn = await _live_factory(
            sessions=sessions,
            client_factory=build_client,
            operations=tracker,
        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
        turns.append(turn)
        assert turn.execution is not None
        assert turn.pipeline._deadlines._operation_attachments is turn.execution.attachments
        turn.execution.begin_execution()
        opened.set()
        close_reports.append(await turn.execution.close_execution())

    work = asyncio.create_task(owner())
    opened_wait = asyncio.create_task(opened.wait())
    completion = None
    try:
        async with asyncio.timeout(2):
            await asyncio.wait({work, opened_wait}, return_when=asyncio.FIRST_COMPLETED)
            if work.done():
                await work
            await started.wait()
        completion = asyncio.create_task(sessions.cancel(TURN_ID, "privacy"))
        for _ in range(100):
            if coordinator.state is CoordinatorState.CANCELLING:
                break
            await asyncio.sleep(0)
        assert coordinator.state is CoordinatorState.CANCELLING
        assert not completion.done() and not work.done()
        assert not budget.reconciliations
        release.set()
        await work
        await completion
        report = close_reports[0]
        assert report.complete and report.seal_requested
        assert report.error is None and report.cancellation is None
        await asyncio.create_task(turns[0].finalize(PttSessionOutcome.COMPLETED))
        assert client.close_calls == 1
        assert sessions.finished == []
        assert coordinator.state is CoordinatorState.IDLE
    finally:
        release.set()
        opened_wait.cancel()
        await asyncio.gather(
            work,
            opened_wait,
            *(() if completion is None else (completion,)),
            return_exceptions=True,
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("native", (False, True))
@pytest.mark.parametrize("early_return", (False, True))
@pytest.mark.parametrize("terminal", ("success", "error", "cancel"))
async def test_factory_transport_retains_original_close_future_until_real_terminal(
    native: bool, early_return: bool, terminal: str
) -> None:
    tracker, sessions, coordinator, budget, _ = _tracked_sessions([], native=native)
    started = asyncio.Event()
    turns = []
    reports = []
    failure = RuntimeError("synthetic-client-close")

    class EarlyFuture(asyncio.Future[None]):
        def __await__(self):
            if False:
                yield
            return None

        def done(self):
            raise AssertionError("subclass done must not prove terminal completion")

        def result(self):
            raise AssertionError("subclass result must not prove successful close")

    original = EarlyFuture() if early_return else asyncio.get_running_loop().create_future()

    class Client(_Client):
        def close(self):
            self.close_calls += 1
            started.set()
            return original

    client = Client([])

    async def owner():
        turn = await _live_factory(
            sessions=sessions, client_factory=lambda: client, operations=tracker
        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
        turns.append(turn)
        assert turn.execution is not None
        reports.append(await turn.execution.close_execution())
        try:
            await turn.finalize(PttSessionOutcome.COMPLETED)
        except BaseException as error:
            return error
        return None

    work = asyncio.create_task(owner())
    try:
        async with asyncio.timeout(2):
            await started.wait()
            assert not asyncio.Future.done(original)
            assert not work.done()
            assert not reports
            assert not budget.reconciliations
            assert sessions.finished == [] and sessions.cancelled == []
            transport = turns[0].provider_cancellation
            assert not transport._closed
            retained = [
                record.future
                for entry in tracker._entries.values()
                for record in entry.retained.values()
            ]
            assert any(future is original for future in retained)
            assert transport._operation_attachments is turns[0].execution.attachments
            if terminal == "success":
                asyncio.Future.set_result(original, None)
            elif terminal == "error":
                asyncio.Future.set_exception(original, failure)
            else:
                asyncio.Future.cancel(original)
            observed = await work
        report = reports[0]
        assert client.close_calls == 1
        if terminal == "success":
            assert observed is None and report.complete and report.error is None
            assert tracker._fault is None
            assert coordinator.state is CoordinatorState.IDLE
            assert len(budget.reconciliations) == 1
            assert transport._closed
            await transport.aclose()
            assert client.close_calls == 1
        else:
            assert not report.complete
            assert observed is report.error
            if terminal == "error":
                assert observed is failure
            else:
                assert isinstance(observed, asyncio.CancelledError)
            assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
            assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
            assert not budget.reconciliations
            assert not transport._closed
    finally:
        if not asyncio.Future.done(original):
            asyncio.Future.set_result(original, None)
        await asyncio.gather(work, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("native", (False, True))
async def test_factory_transport_cancelled_borrower_preserves_original_and_single_close(
    native: bool,
) -> None:
    tracker, sessions, coordinator, budget, _ = _tracked_sessions([], native=native)
    original = asyncio.get_running_loop().create_future()
    started = asyncio.Event()

    class Client(_Client):
        def close(self):
            self.close_calls += 1
            started.set()
            return original

    client = Client([])
    turn = await _live_factory(
        sessions=sessions, client_factory=lambda: client, operations=tracker
    ).open(turn_id=TURN_ID, clock=_MonotonicClock())
    assert turn.execution is not None
    transport = turn.provider_cancellation
    borrower = _create_attached_task(
        transport.close_active_transport(turn_id=TURN_ID),
        operation_attachments=turn.execution.attachments,
    )
    try:
        await started.wait()
        borrower.cancel("synthetic-borrower-cancel")
        with pytest.raises(asyncio.CancelledError):
            await borrower
        assert not asyncio.Future.done(original)
        assert not transport._closed
        assert not budget.reconciliations
        assert any(
            record.future is original
            for entry in tracker._entries.values()
            for record in entry.retained.values()
        )
    finally:
        if not asyncio.Future.done(original):
            asyncio.Future.set_result(original, None)
        report = await turn.execution.close_execution()
        with suppress(BaseException):
            await turn.finalize(PttSessionOutcome.COMPLETED)
    assert report.complete and report.error is None
    assert client.close_calls == 1
    assert coordinator.state is CoordinatorState.IDLE
    assert len(budget.reconciliations) == 1


@pytest.mark.asyncio
async def test_factory_transport_attachment_failure_still_observes_original(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker, sessions, coordinator, budget, _ = _tracked_sessions([])
    original = asyncio.get_running_loop().create_future()
    registered = asyncio.Event()
    register = tracker._install_retained_callback

    def reject_original(future, callback):
        if future is original:
            registered.set()
            raise RuntimeError("synthetic-retain-callback")
        register(future, callback)

    monkeypatch.setattr(tracker, "_install_retained_callback", reject_original)

    class Client:
        def close(self):
            return original

    reports = []

    async def owner():
        turn = await _live_factory(
            sessions=sessions, client_factory=Client, operations=tracker
        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
        reports.append(await turn.execution.close_execution())
        with pytest.raises(SafetyBlockedError):
            await turn.finalize(PttSessionOutcome.COMPLETED)

    work = asyncio.create_task(owner())
    try:
        async with asyncio.timeout(2):
            await registered.wait()
            assert not work.done() and not asyncio.Future.done(original)
            assert not reports and not budget.reconciliations
            assert tracker._fault is CoverageFaultCode.CALLBACK_REGISTRATION
            asyncio.Future.set_result(original, None)
            await work
        assert reports[0].complete
        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
        assert not budget.reconciliations
    finally:
        if not asyncio.Future.done(original):
            asyncio.Future.set_result(original, None)
        await asyncio.gather(work, return_exceptions=True)


@pytest.mark.asyncio
async def test_turn_transport_explicit_legacy_none_preserves_direct_await() -> None:
    class EarlyFuture(asyncio.Future[None]):
        def __await__(self):
            if False:
                yield
            return None

    original = EarlyFuture()

    class Client(_Client):
        def close(self):
            self.close_calls += 1
            return original

    client = Client([])
    try:
        transport = OpenAITurnTransport(client, turn_id=TURN_ID, operation_attachments=None)
        await transport.aclose()
        await transport.aclose()
        assert transport._closed
        assert not asyncio.Future.done(original)
        assert client.close_calls == 1
    finally:
        asyncio.Future.set_result(original, None)


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ("client", "wrap", "pipeline"))
async def test_tracked_factory_failure_exits_body_before_session_cleanup(
    stage: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
    client = _Client(events)

    def build_client() -> object:
        binding = tracker.require_active_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID)
        with pytest.raises(RuntimeError, match="operation_self_join"):
            tracker.require_not_joining(binding, asyncio.current_task())
        if stage == "client":
            raise LookupError("construction")
        return object() if stage == "wrap" else client

    if stage == "pipeline":

        def reject_pipeline(**kwargs: object) -> object:
            raise LookupError("composition")

        monkeypatch.setattr(poc_voice, "LiveCloudVoiceTurnPipeline", reject_pipeline)
    with pytest.raises((LookupError, TypeError)):
        await _live_factory(
            sessions=sessions, client_factory=build_client, operations=tracker
        ).open(turn_id=TURN_ID, clock=_MonotonicClock())
    assert not tracker._entries
    assert sessions.cancelled == [(TURN_ID, "live_cloud_open_failed")]
    if stage == "wrap":
        assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
    else:
        assert tracker._fault is None
        assert coordinator.state is CoordinatorState.IDLE
    assert client.close_calls == (1 if stage == "pipeline" else 0)


@pytest.mark.asyncio
async def test_tracked_factory_return_cannot_lose_its_execution_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker, sessions, coordinator, _, _ = _tracked_sessions([])
    faulted = asyncio.Event()
    original_fault = tracker.coverage_failed

    def observe_fault(*, code: CoverageFaultCode) -> None:
        original_fault(code=code)
        faulted.set()

    monkeypatch.setattr(tracker, "coverage_failed", observe_fault)
    client = _Client([])

    async def abandon() -> ReachyLiveVoiceTurn:
        return await _live_factory(
            sessions=sessions, client_factory=lambda: client, operations=tracker
        ).open(turn_id=TURN_ID, clock=_MonotonicClock())

    task = asyncio.create_task(abandon())
    turn = await task
    assert turn.execution is not None
    async with asyncio.timeout(2):
        await faulted.wait()
    assert tracker._fault is CoverageFaultCode.OWNER_EXIT_WITH_OPEN_BODY
    with pytest.raises(SafetyBlockedError):
        await sessions.cancel(TURN_ID, "abandoned")
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
    await turn.provider_cancellation.close_active_transport(turn_id=TURN_ID)


@pytest.mark.asyncio
@pytest.mark.parametrize("runner", ("production", "simulated"))
@pytest.mark.parametrize(
    "stage", ("success", "clock", "constructor", "phase_close", "sealed", "provider_failed")
)
async def test_actual_callers_own_phase_and_always_finish_remaining_cleanup(
    runner: str,
    stage: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
    client = _Client(events)
    actual_factory = _live_factory(
        sessions=sessions, client_factory=lambda: client, operations=tracker
    )
    turns = []
    cancellations = []
    owner = asyncio.current_task()
    original_begin = PttExecutionPhase.begin_execution
    original_close = PttExecutionPhase.close_execution

    def begin(phase: PttExecutionPhase) -> None:
        assert asyncio.current_task() is owner
        events.append("phase.begin")
        original_begin(phase)

    async def close(phase: PttExecutionPhase):
        assert asyncio.current_task() is owner
        assert "phase.begin" in events
        report = await original_close(phase)
        events.append("phase.closed")
        if stage == "phase_close":
            raise RuntimeError("phase-close-failed")
        return report

    monkeypatch.setattr(PttExecutionPhase, "begin_execution", begin)
    monkeypatch.setattr(PttExecutionPhase, "close_execution", close)

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(self, **kwargs: object):
            try:
                yield
            finally:
                events.append("safety.release")

        async def open(self, *, turn_id: UUID, clock: object) -> ReachyLiveVoiceTurn:
            turn = await actual_factory.open(turn_id=turn_id, clock=clock)
            turns.append(turn)
            if stage == "clock":
                turn.pipeline._deadlines._clock = _MonotonicClock()
            return turn

    class Bridge:
        async def send(self, message: object) -> None:
            raise AssertionError("stub run must not use bridge")

        async def receive(self) -> object:
            raise AssertionError("stub run must not use bridge")

        async def close(self) -> None:
            events.append("bridge.close")

    async def connect(*args: object, **kwargs: object) -> Bridge:
        return Bridge()

    supervisor_class = poc_voice.CorePttSessionSupervisor

    class Supervisor(supervisor_class):
        def __init__(self, **kwargs: object) -> None:
            assert "phase.begin" in events
            execution = kwargs.get("execution")
            assert execution is turns[0].execution
            super().__init__(**kwargs)
            assert self._deadlines._operation_attachments is execution.attachments
            assert turns[0].pipeline._deadlines._operation_attachments is execution.attachments
            if stage == "constructor":
                raise RuntimeError("constructor-failed")

        async def run(self, turn_id: UUID) -> PttSessionOutcome:
            if stage == "sealed":
                cancellation = asyncio.create_task(sessions.cancel(turn_id, "privacy"))
                cancellations.append(cancellation)
                while coordinator.state is not CoordinatorState.CANCELLING:
                    await asyncio.sleep(0)
            return (
                PttSessionOutcome.PROVIDER_FAILED
                if stage == "provider_failed"
                else PttSessionOutcome.COMPLETED
            )

    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
    if runner == "production":
        repository = private_repository(tmp_path)
        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
    else:
        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
    try:
        if stage in ("success", "sealed", "provider_failed"):
            result = await operation
            expected = {
                "success": PttSessionOutcome.COMPLETED,
                "sealed": PttSessionOutcome.CANCELLED,
                "provider_failed": PttSessionOutcome.PROVIDER_FAILED,
            }
            assert result is expected[stage]
        else:
            with pytest.raises(
                (production_ptt.ReachyTalkError, LiveCloudSimulatedTurnError, RuntimeError)
            ):
                await operation
        assert client.close_calls == 1
        assert "phase.closed" in events
        assert events.index("client.close") < events.index("phase.closed")
        assert (
            events.index("phase.closed")
            < events.index("session.finish" if stage == "success" else "session.cancel")
            or stage == "sealed"
        )
        if not (runner == "simulated" and stage == "clock"):
            assert "bridge.close" in events
        if runner == "production":
            assert events[-1] == "safety.release"
        assert coordinator.state is CoordinatorState.IDLE
        assert tracker._fault is None
    finally:
        if turns and turns[0].execution is not None:
            await original_close(turns[0].execution)
        await asyncio.gather(*cancellations, return_exceptions=True)
        if sessions.active is not None:
            await sessions.cancel(sessions.active.turn_id, "test_cleanup")


@pytest.mark.asyncio
@pytest.mark.parametrize("entry", ("factory_failure", "production", "simulated"))
async def test_actual_execution_close_survives_repeated_caller_cancellation(
    entry: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
    entered, release = asyncio.Event(), asyncio.Event()
    reports = []
    original_close = PttExecutionPhase.close_execution

    async def observe_close(phase: PttExecutionPhase):
        report = await original_close(phase)
        reports.append(report)
        return report

    monkeypatch.setattr(PttExecutionPhase, "close_execution", observe_close)

    class Client(_Client):
        async def close(self) -> None:
            entered.set()
            await release.wait()
            await super().close()

    client = Client(events)
    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(self, **kwargs: object):
            try:
                yield
            finally:
                events.append("safety.release")

        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
            return await actual.open(**kwargs)

    class Bridge:
        async def close(self) -> None:
            events.append("bridge.close")

    async def connect(*args: object, **kwargs: object) -> Bridge:
        return Bridge()

    class Supervisor:
        def __init__(self, **kwargs: object) -> None:
            assert kwargs["execution"] is not None

        async def run(self, turn_id: UUID) -> PttSessionOutcome:
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
    original_failure = LookupError("factory-composition-failed")
    if entry == "factory_failure":

        def reject_pipeline(**kwargs: object) -> object:
            raise original_failure

        monkeypatch.setattr(poc_voice, "LiveCloudVoiceTurnPipeline", reject_pipeline)
        operation = actual.open(turn_id=TURN_ID, clock=_MonotonicClock())
    elif entry == "production":
        repository = private_repository(tmp_path)
        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
    else:
        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
    task = asyncio.create_task(operation)
    try:
        async with asyncio.timeout(2):
            await entered.wait()
        task.cancel("first-close-cancellation")
        await asyncio.sleep(0)
        task.cancel("second-close-cancellation")
        await asyncio.sleep(0)
        assert not task.done()
        assert sessions.active is not None
        assert client.close_calls == 0
        release.set()
        if entry == "factory_failure":
            with pytest.raises(LookupError) as caught:
                await task
            assert caught.value is original_failure
        else:
            with pytest.raises(asyncio.CancelledError) as caught_cancel:
                await task
            assert caught_cancel.value is reports[0].cancellation
            assert caught_cancel.value.args == ("first-close-cancellation",)
        assert reports[0].complete
        assert client.close_calls == 1
        assert sessions.active is None
        assert coordinator.state is CoordinatorState.IDLE
        assert tracker._fault is None
        if entry != "factory_failure":
            assert "bridge.close" in events
        if entry == "production":
            assert events[-1] == "safety.release"
    finally:
        release.set()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.asyncio
async def test_live_simulated_bridge_spawn_failure_closes_started_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
    client = _Client(events)
    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
    turns = []

    class Factory:
        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
            turn = await actual.open(**kwargs)
            turns.append(turn)
            return turn

    async def reject_spawn(**kwargs: object) -> object:
        assert turns[0].execution._state.value == "running"
        raise OSError("synthetic-spawn-failed")

    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", reject_spawn)
    with pytest.raises(LiveCloudSimulatedTurnError):
        await run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
    assert turns[0].execution.require_closed().complete
    assert client.close_calls == 1
    assert coordinator.state is CoordinatorState.IDLE


@pytest.mark.asyncio
@pytest.mark.parametrize("runner", ("production", "simulated"))
@pytest.mark.parametrize("close_kind", ("report", "raised"))
async def test_caller_note_hook_failure_never_skips_remaining_cleanup(
    runner: str,
    close_kind: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class NoteRejectingFailure(BaseException):
        def add_note(self, note: str) -> None:
            raise AssertionError("diagnostic-hook-must-not-control-cleanup")

    primary = NoteRejectingFailure("operation-primary")
    secondary = NoteRejectingFailure("close-secondary")
    events: list[str] = []
    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
    original_close = PttExecutionPhase.close_execution
    owner = asyncio.current_task()

    class Client(_Client):
        async def close(self) -> None:
            await super().close()
            if close_kind == "report":
                raise secondary

    async def close(phase: PttExecutionPhase):
        assert asyncio.current_task() is owner
        report = await original_close(phase)
        events.append("phase.closed")
        if close_kind == "raised":
            raise secondary
        return report

    monkeypatch.setattr(PttExecutionPhase, "close_execution", close)
    client = Client(events)
    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
    turns = []

    class SafetyBinding:
        async def __aenter__(self) -> None:
            pass

        async def __aexit__(self, *args: object) -> None:
            events.append("safety.release")
            raise RuntimeError("safety-release-secondary")

    class Factory:
        def bind_live_ptt_bridge(self, **kwargs: object) -> SafetyBinding:
            return SafetyBinding()

        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
            turn = await actual.open(**kwargs)
            turns.append(turn)
            return turn

    class Bridge:
        async def close(self) -> None:
            events.append("bridge.close")
            raise RuntimeError("bridge-close-secondary")

    async def connect(*args: object, **kwargs: object) -> Bridge:
        return Bridge()

    class Supervisor:
        def __init__(self, **kwargs: object) -> None:
            assert kwargs["execution"] is turns[0].execution

        async def run(self, turn_id: UUID) -> PttSessionOutcome:
            raise primary

    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
    if runner == "production":
        repository = private_repository(tmp_path)
        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
    else:
        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
    try:
        with pytest.raises(NoteRejectingFailure) as caught:
            await operation
        assert caught.value is primary
        assert events.index("phase.closed") < events.index("session.cancel")
        assert events.index("session.cancel") < events.index("bridge.close")
        if runner == "production":
            assert events[-1] == "safety.release"
        assert client.close_calls == 1
        assert coordinator.state is (
            CoordinatorState.SAFETY_BLOCKED if close_kind == "report" else CoordinatorState.IDLE
        )
    finally:
        if turns:
            await original_close(turns[0].execution)
        if coordinator.state is CoordinatorState.ACTIVE:
            with suppress(SafetyBlockedError):
                await sessions.cancel(sessions.active.turn_id, "test_cleanup")


@pytest.mark.asyncio
@pytest.mark.parametrize("close_kind", ("report", "raised", "legacy"))
async def test_factory_note_hook_failure_never_skips_session_cleanup(
    close_kind: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class NoteRejectingFailure(BaseException):
        def add_note(self, note: str) -> None:
            raise AssertionError("diagnostic-hook-must-not-control-cleanup")

    primary = NoteRejectingFailure("factory-primary")
    events: list[str] = []
    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
    original_close = PttExecutionPhase.close_execution

    class Client(_Client):
        async def close(self) -> None:
            await super().close()
            if close_kind != "raised":
                raise RuntimeError("transport-close-secondary")

    async def close(phase: PttExecutionPhase):
        report = await original_close(phase)
        if close_kind == "raised":
            raise RuntimeError("phase-close-secondary")
        return report

    def reject_pipeline(**kwargs: object) -> object:
        raise primary

    monkeypatch.setattr(PttExecutionPhase, "close_execution", close)
    monkeypatch.setattr(poc_voice, "LiveCloudVoiceTurnPipeline", reject_pipeline)
    client = Client(events)
    try:
        with pytest.raises(NoteRejectingFailure) as caught:
            await _live_factory(
                sessions=sessions,
                client_factory=lambda: client,
                operations=None if close_kind == "legacy" else tracker,
            ).open(turn_id=TURN_ID, clock=_MonotonicClock())
        assert caught.value is primary
        assert events == ["session.open", "client.close", "session.cancel"]
        assert client.close_calls == 1
        assert not tracker._entries
    finally:
        if coordinator.state is CoordinatorState.ACTIVE:
            with suppress(SafetyBlockedError):
                await sessions.cancel(TURN_ID, "test_cleanup")


@pytest.mark.asyncio
@pytest.mark.parametrize("runner", ("production", "simulated"))
@pytest.mark.parametrize("raises_bool", (False, True))
async def test_actual_caller_never_truth_tests_close_cancellation(
    runner: str,
    raises_bool: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bool_calls: list[bool] = []

    class UntrustedCancellation(asyncio.CancelledError):
        def __bool__(self) -> bool:
            bool_calls.append(True)
            if raises_bool:
                raise AssertionError("cancellation-truthiness-must-not-run")
            return False

    cancellation = UntrustedCancellation("close-task-creation-cancelled")
    events: list[str] = []
    tracker, sessions, coordinator, _, _ = _tracked_sessions(events)
    client = _Client(events)
    actual = _live_factory(sessions=sessions, client_factory=lambda: client, operations=tracker)
    loop = asyncio.get_running_loop()
    original_factory = loop.get_task_factory()
    rejected_coroutines = []
    turns = []

    def reject_close_owner(loop: object, coroutine: object, **kwargs: object):
        asyncio.get_running_loop().set_task_factory(original_factory)
        rejected_coroutines.append(coroutine)
        raise cancellation

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(self, **kwargs: object):
            try:
                yield
            finally:
                events.append("safety.release")

        async def open(self, **kwargs: object) -> ReachyLiveVoiceTurn:
            turn = await actual.open(**kwargs)
            turns.append(turn)
            return turn

    class Bridge:
        async def close(self) -> None:
            events.append("bridge.close")

    async def connect(*args: object, **kwargs: object) -> Bridge:
        return Bridge()

    class Supervisor:
        def __init__(self, **kwargs: object) -> None:
            assert kwargs["execution"] is turns[0].execution

        async def run(self, turn_id: UUID) -> PttSessionOutcome:
            loop.set_task_factory(reject_close_owner)
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(poc_voice.SimulatedEdgeBridge, "spawn", connect)
    if runner == "production":
        repository = private_repository(tmp_path)
        publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
        operation = production_ptt.ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())
    else:
        operation = run_live_cloud_simulated_turn(Factory(), capture_pcm=b"\0\0" * 160)
    try:
        with pytest.raises(UntrustedCancellation) as caught:
            await operation
        assert caught.value is cancellation
        assert bool_calls == []
        assert len(rejected_coroutines) == 1
        assert rejected_coroutines[0].cr_frame is None
        assert client.close_calls == 1
        assert sessions.active is None and coordinator.state is CoordinatorState.IDLE
        assert events[-1] == ("safety.release" if runner == "production" else "bridge.close")
    finally:
        loop.set_task_factory(original_factory)
        if turns:
            await turns[0].execution.close_execution()
        if sessions.active is not None:
            await sessions.cancel(sessions.active.turn_id, "test_cleanup")


@pytest.mark.asyncio
async def test_tracked_finalizer_requires_closed_and_retries_session_without_reclosing_transport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker, sessions, coordinator, _, _ = _tracked_sessions([])
    client = _Client([])
    turn = await _live_factory(
        sessions=sessions,
        client_factory=lambda: client,
        operations=tracker,
    ).open(turn_id=TURN_ID, clock=_MonotonicClock())
    assert turn.execution is not None
    try:
        with pytest.raises(RuntimeError, match="ptt_execution_not_closed"):
            await asyncio.create_task(turn.finalize(PttSessionOutcome.COMPLETED))
        assert client.close_calls == 0
        assert coordinator.state is CoordinatorState.ACTIVE
        await turn.execution.close_execution()
        original_finish = sessions.finish
        calls = 0

        async def fail_first_finish(turn_id: UUID) -> bool:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RuntimeError("retry-session-finalization")
            return await original_finish(turn_id)

        monkeypatch.setattr(sessions, "finish", fail_first_finish)
        with pytest.raises(RuntimeError, match="retry-session-finalization"):
            await asyncio.create_task(turn.finalize(PttSessionOutcome.COMPLETED))
        await asyncio.create_task(turn.finalize(PttSessionOutcome.COMPLETED))
        assert calls == 2
        assert client.close_calls == 1
        assert coordinator.state is CoordinatorState.IDLE
        assert tracker._fault is None
    finally:
        await turn.execution.close_execution()
        if sessions.active is not None:
            await sessions.cancel(TURN_ID, "test_cleanup")


@pytest.mark.asyncio
async def test_live_factory_cancels_session_for_noncompleted_turn_after_transport_close() -> None:
    events: list[str] = []
    sessions = _Sessions(events)
    client = _Client(events)
    lease = await _live_factory(
        sessions=sessions,
        client_factory=lambda: client,
    ).open(turn_id=TURN_ID, clock=_MonotonicClock())

    await lease.finalize(PttSessionOutcome.PROVIDER_FAILED)

    assert events == ["session.open", "client.close", "session.cancel"]
    assert sessions.finished == []
    assert sessions.cancelled == [(TURN_ID, "live_cloud_turn_failed")]


@pytest.mark.asyncio
async def test_live_factory_rejects_before_client_when_session_admission_fails() -> None:
    events: list[str] = []
    sessions = _Sessions(events, fail_open=True)

    def build_client() -> _Client:
        events.append("client.open")
        return _Client(events)

    with pytest.raises(PermissionError, match="session-unavailable"):
        await _live_factory(
            sessions=sessions,
            client_factory=build_client,
        ).open(turn_id=TURN_ID, clock=_MonotonicClock())

    assert events == ["session.open"]


@pytest.mark.asyncio
async def test_live_factory_cancels_admitted_session_when_client_construction_fails() -> None:
    events: list[str] = []
    sessions = _Sessions(events)

    def build_client() -> object:
        events.append("client.open")
        raise PermissionError("credential-unavailable")

    with pytest.raises(PermissionError, match="credential-unavailable"):
        await _live_factory(
            sessions=sessions,
            client_factory=build_client,
        ).open(turn_id=TURN_ID, clock=_MonotonicClock())

    assert events == ["session.open", "client.open", "session.cancel"]
    assert sessions.cancelled == [(TURN_ID, "live_cloud_open_failed")]


@pytest.mark.asyncio
async def test_live_simulated_runner_binds_one_turn_and_finalizes_exact_outcome(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}
    finalized: list[PttSessionOutcome | None] = []

    class Pipeline:
        def __init__(self, clock: object) -> None:
            self.clock = clock

        def run(self, _captured: object) -> object:
            raise AssertionError

        async def observe_quarantine(self, *, deadline: float) -> bool:
            del deadline
            return True

    class Cancellation:
        async def close_active_transport(self, *, turn_id: UUID) -> None:
            captured["cancelled_turn"] = turn_id

    class Factory:
        async def open(self, *, turn_id: UUID, clock: object) -> ReachyLiveVoiceTurn:
            captured["turn_id"] = turn_id
            captured["clock"] = clock

            async def finalize(outcome: PttSessionOutcome | None) -> None:
                finalized.append(outcome)

            return ReachyLiveVoiceTurn(
                pipeline=Pipeline(clock),  # type: ignore[arg-type]
                provider_cancellation=Cancellation(),
                finalizer=finalize,
            )

    class Bridge:
        close_calls = 0

        async def close(self) -> None:
            self.close_calls += 1

    bridge = Bridge()

    async def spawn(**kwargs: object) -> Bridge:
        captured["spawn"] = kwargs
        return bridge

    class Supervisor:
        def __init__(self, **kwargs: object) -> None:
            captured["supervisor"] = kwargs

        async def run(self, turn_id: UUID) -> PttSessionOutcome:
            captured["supervisor_turn"] = turn_id
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(
        poc_voice.SimulatedEdgeBridge,  # type: ignore[attr-defined]
        "spawn",
        spawn,
    )
    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)

    result = await run_live_cloud_simulated_turn(
        Factory(),
        capture_pcm=b"\x00\x00" * 160,
    )

    assert result is PttSessionOutcome.COMPLETED
    assert captured["turn_id"] == captured["supervisor_turn"]
    assert captured["spawn"]["turn_id"] == captured["turn_id"]  # type: ignore[index]
    assert captured["supervisor"]["clock"] is captured["clock"]  # type: ignore[index]
    assert finalized == [PttSessionOutcome.COMPLETED]
    assert bridge.close_calls == 1


@pytest.mark.asyncio
async def test_live_simulated_runner_cancels_live_lease_and_sanitizes_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    finalized: list[PttSessionOutcome | None] = []

    class Pipeline:
        def __init__(self, clock: object) -> None:
            self.clock = clock

        def run(self, _captured: object) -> object:
            raise AssertionError

        async def observe_quarantine(self, *, deadline: float) -> bool:
            del deadline
            return True

    class Cancellation:
        async def close_active_transport(self, *, turn_id: UUID) -> None:
            del turn_id

    class Factory:
        async def open(self, *, turn_id: UUID, clock: object) -> ReachyLiveVoiceTurn:
            del turn_id

            async def finalize(outcome: PttSessionOutcome | None) -> None:
                finalized.append(outcome)

            return ReachyLiveVoiceTurn(
                pipeline=Pipeline(clock),  # type: ignore[arg-type]
                provider_cancellation=Cancellation(),
                finalizer=finalize,
            )

    class Bridge:
        async def close(self) -> None:
            return None

    async def spawn(**_kwargs: object) -> Bridge:
        return Bridge()

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def run(self, _turn_id: UUID) -> PttSessionOutcome:
            raise RuntimeError("PRIVATE_AUDIO_DETAIL")

    monkeypatch.setattr(
        poc_voice.SimulatedEdgeBridge,  # type: ignore[attr-defined]
        "spawn",
        spawn,
    )
    monkeypatch.setattr(poc_voice, "CorePttSessionSupervisor", Supervisor)

    with pytest.raises(LiveCloudSimulatedTurnError) as captured:
        await run_live_cloud_simulated_turn(
            Factory(),
            capture_pcm=b"\x00\x00" * 160,
        )

    assert finalized == [None]
    assert "PRIVATE_AUDIO_DETAIL" not in repr(captured.value)


@pytest.mark.asyncio
async def test_live_simulated_runner_finalizes_exact_lease_when_clock_validation_fails() -> None:
    finalized: list[PttSessionOutcome | None] = []

    class Pipeline:
        def __init__(self) -> None:
            self.clock = object()

        def run(self, _captured: object) -> object:
            raise AssertionError

        async def observe_quarantine(self, *, deadline: float) -> bool:
            del deadline
            return True

    class Cancellation:
        async def close_active_transport(self, *, turn_id: UUID) -> None:
            del turn_id

    class Factory:
        async def open(self, *, turn_id: UUID, clock: object) -> ReachyLiveVoiceTurn:
            del turn_id, clock

            async def finalize(outcome: PttSessionOutcome | None) -> None:
                finalized.append(outcome)

            return ReachyLiveVoiceTurn(
                pipeline=Pipeline(),  # type: ignore[arg-type]
                provider_cancellation=Cancellation(),
                finalizer=finalize,
            )

    with pytest.raises(LiveCloudSimulatedTurnError):
        await run_live_cloud_simulated_turn(
            Factory(),
            capture_pcm=b"\x00\x00" * 160,
        )

    assert finalized == [None]
