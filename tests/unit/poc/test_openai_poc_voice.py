from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
import tuntun_core.adapters.openai.poc_voice as poc_voice
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.poc.framing import PttSessionOutcome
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
    sessions: _Sessions,
    client_factory: object,
    resilience: ProductionResilienceRuntime | None = None,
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
    )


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
    lease = await _live_factory(
        sessions=sessions,
        client_factory=build_client,
        resilience=resilience,
    ).open(turn_id=TURN_ID, clock=_MonotonicClock())

    assert events == ["session.open", "client.open"]
    assert type(lease.pipeline) is LiveCloudVoiceTurnPipeline
    assert type(lease.pipeline._stt) is OpenAITranscriber
    assert type(lease.pipeline._llm) is OpenAISol
    assert type(lease.pipeline._attempt_runner) is AttemptRunner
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
