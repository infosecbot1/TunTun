from __future__ import annotations

import asyncio
import gc
from datetime import UTC, datetime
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
from tuntun_core.services.poc.production_live_attempts import LiveVoicePolicySnapshot
from tuntun_core.services.poc.production_tts import ProductionTtsSegmentFactory
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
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
    sessions = _Sessions(events)
    client = _Client(events)

    def build_client() -> _Client:
        events.append("client.open")
        return client

    resilience = _resilience()
    operations = PrivacyOperationTracker(None)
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
