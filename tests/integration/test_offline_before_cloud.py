from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.ports import TurnInput
from tuntun_core.bootstrap.container import build_workflow
from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch, TimerArguments
from tuntun_core.services.personalized_turn_context import TranscribedTurn
from tuntun_core.workflows.conversation import (
    SYNTHETIC_NO_PROVIDER_TRANSPORT,
    LinearConversationEngine,
    TurnRequest,
)

pytestmark = pytest.mark.asyncio


class _Recognizer:
    def __init__(self, match: OfflineMatch, events: list[str]) -> None:
        self.match = match
        self.events = events
        self.audio_payloads: list[bytes] = []
        self.consent_challenges: list[object | None] = []

    async def recognize(
        self,
        turn_id: UUID,
        audio: AsyncIterator[bytes],
        consent_challenge: object | None = None,
    ) -> OfflineMatch:
        assert type(turn_id) is UUID
        payload = bytearray()
        async for chunk in audio:
            payload.extend(chunk)
        self.audio_payloads.append(bytes(payload))
        self.consent_challenges.append(consent_challenge)
        self.events.append("offline.recognize")
        return self.match


class _OfflineActions:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.calls: list[tuple[OfflineMatch, object]] = []

    async def execute(self, match: OfflineMatch, context: object) -> object:
        self.calls.append((match, context))
        self.events.append(f"offline.execute.{match.intent}")
        return SimpleNamespace(kind="offline", intent=match.intent)


class _ProviderPorts:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def start(self, turn_id: UUID) -> None:
        assert type(turn_id) is UUID
        self.events.append("ports.start")

    async def transcribe(self, wav_bytes: bytes) -> TranscribedTurn:
        self.events.append("cloud_stt")
        return TranscribedTurn(text="hello", stt_language="en")

    async def guest_identity(self) -> str:
        raise AssertionError("legacy identity must not run")

    async def generate(self, context: object) -> str:
        del context
        self.events.append("cloud_reasoning")
        return "hello"

    async def synthesize(self, answer: str) -> bytes:
        assert answer == "hello"
        self.events.append("cloud_tts")
        return b"pcm"

    async def play(self, turn_id: UUID, pcm: bytes) -> None:
        assert type(turn_id) is UUID
        assert pcm == b"pcm"
        self.events.append("play")

    async def finish(self, turn_id: UUID) -> None:
        assert type(turn_id) is UUID
        self.events.append("finish")


class _ContextProvider:
    async def prepare(self, turn_id: UUID, transcript: object) -> object:
        assert type(turn_id) is UUID
        assert cast(Any, transcript).text == "hello"
        return SimpleNamespace(messages=(), transcript=transcript)


@dataclass(frozen=True, slots=True)
class _ActionContext:
    marker: str = "offline-action-context"


class _CompletedAudio:
    async def consume_once(self, turn: TurnInput) -> bytes:
        assert type(turn) is TurnInput
        return b"\x00\x01synthetic-local-audio"


class _WorkflowCoordinator:
    def __init__(self) -> None:
        self.tracked = 0
        self.untracked = 0
        self.finished: list[UUID] = []

    def track_task(self, turn_id: UUID, task: object) -> None:
        assert type(turn_id) is UUID
        del task
        self.tracked += 1

    def untrack_task(self, turn_id: UUID, task: object) -> None:
        assert type(turn_id) is UUID
        del task
        self.untracked += 1

    def accepts_results(self, turn_id: UUID) -> bool:
        assert type(turn_id) is UUID
        return True

    async def finish(self, turn_id: UUID) -> bool:
        self.finished.append(turn_id)
        return True

    async def cancel(self, turn_id: UUID, reason: str) -> None:
        raise AssertionError(f"unexpected cancel for {turn_id}: {reason}")


class _TurnRequestContextFactory:
    def __init__(
        self,
        action_context: object,
        events: list[str],
        *,
        consent_challenge: ConsentChallenge | None = None,
    ) -> None:
        self.action_context = action_context
        self.events = events
        self.consent_challenge = consent_challenge
        self.turns: list[TurnInput] = []

    async def build_for_turn(self, turn: TurnInput) -> object:
        self.turns.append(turn)
        self.events.append("request_context")
        return SimpleNamespace(
            action_context=self.action_context,
            consent_challenge=self.consent_challenge,
        )


async def test_matched_offline_timer_runs_before_cloud_stt_or_provider_authorization() -> None:
    events: list[str] = []
    match = OfflineMatch(
        intent="timer_create",
        confidence_micros=1_000_000,
        timer=TimerArguments(duration_seconds=120),
    )
    recognizer = _Recognizer(match, events)
    offline_actions = _OfflineActions(events)
    engine = LinearConversationEngine(
        _ProviderPorts(events),
        context_provider=_ContextProvider(),
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        offline_recognizer=recognizer,
        offline_actions=offline_actions,
    )
    action_context = _ActionContext()

    outcome = await engine.run(
        TurnRequest(uuid4(), b"\x00\x01synthetic-local-audio", action_context=action_context)
    )

    assert outcome.route == "offline"
    assert outcome.spoken is False
    assert cast(Any, outcome.local_outcome).intent == "timer_create"
    assert recognizer.audio_payloads == [b"\x00\x01synthetic-local-audio"]
    assert offline_actions.calls == [(match, action_context)]
    assert events == ["ports.start", "offline.recognize", "offline.execute.timer_create", "finish"]
    assert "cloud_stt" not in events
    assert "cloud_reasoning" not in events
    assert "cloud_tts" not in events


async def test_offline_miss_falls_through_to_existing_cloud_turn_order() -> None:
    events: list[str] = []
    recognizer = _Recognizer(OfflineMatch(intent="no_match", confidence_micros=0), events)
    offline_actions = _OfflineActions(events)
    engine = LinearConversationEngine(
        _ProviderPorts(events),
        context_provider=_ContextProvider(),
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        offline_recognizer=recognizer,
        offline_actions=offline_actions,
    )

    outcome = await engine.run(TurnRequest(uuid4(), b"\x00\x01synthetic-local-audio"))

    assert outcome.route == "cloud"
    assert outcome.spoken is True
    assert offline_actions.calls == []
    assert events == [
        "ports.start",
        "offline.recognize",
        "cloud_stt",
        "cloud_reasoning",
        "cloud_tts",
        "play",
        "finish",
    ]


async def test_linear_active_consent_challenge_no_match_fails_before_cloud_stt() -> None:
    events: list[str] = []
    challenge = ConsentChallenge(
        purpose="cloud_stt",
        challenge_id=uuid4(),
        disclosure_version="phase1-v1",
    )
    engine = LinearConversationEngine(
        _ProviderPorts(events),
        context_provider=_ContextProvider(),
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        offline_recognizer=_Recognizer(
            OfflineMatch(intent="no_match", confidence_micros=0), events
        ),
        offline_actions=_OfflineActions(events),
    )

    with pytest.raises(PermissionError, match="active_consent_challenge_response_required"):
        await engine.run(
            TurnRequest(
                uuid4(),
                b"\x00\x01synthetic-local-audio",
                action_context=_ActionContext(),
                consent_challenge=challenge,
            )
        )

    assert events == ["ports.start", "offline.recognize", "finish"]
    assert "cloud_stt" not in events
    assert "cloud_reasoning" not in events
    assert "cloud_tts" not in events


async def test_offline_match_requires_action_context_before_cloud_stt() -> None:
    events: list[str] = []
    engine = LinearConversationEngine(
        _ProviderPorts(events),
        context_provider=_ContextProvider(),
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        offline_recognizer=_Recognizer(
            OfflineMatch(intent="system_status", confidence_micros=1_000_000),
            events,
        ),
        offline_actions=_OfflineActions(events),
    )

    with pytest.raises(RuntimeError, match="offline_action_context_required"):
        await engine.run(TurnRequest(uuid4(), b"\x00\x01synthetic-local-audio"))

    assert events == ["ports.start", "offline.recognize", "finish"]
    assert "cloud_stt" not in events


async def test_build_workflow_passes_offline_ports_and_action_context_before_cloud() -> None:
    events: list[str] = []
    action_context = _ActionContext()
    challenge = ConsentChallenge(
        purpose="cloud_stt",
        challenge_id=uuid4(),
        disclosure_version="phase1-v1",
    )
    context_factory = _TurnRequestContextFactory(
        action_context,
        events,
        consent_challenge=challenge,
    )
    match = OfflineMatch(
        intent="cloud_stt_consent_yes",
        confidence_micros=1_000_000,
        challenge_id=challenge.challenge_id,
    )
    recognizer = _Recognizer(match, events)
    offline_actions = _OfflineActions(events)
    workflow = build_workflow(
        _ProviderPorts(events),
        _CompletedAudio(),
        _WorkflowCoordinator(),
        context_provider=_ContextProvider(),
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        offline_recognizer=recognizer,
        offline_actions=offline_actions,
        turn_context_factory=context_factory,
    )
    turn = TurnInput(turn_id=uuid4(), household_id=uuid4(), device_id=uuid4())

    output = await workflow.run(turn)

    assert output.outcome == "denied"
    assert context_factory.turns == [turn]
    assert recognizer.consent_challenges == [challenge]
    assert offline_actions.calls == [(match, action_context)]
    assert events == [
        "request_context",
        "ports.start",
        "offline.recognize",
        "offline.execute.cloud_stt_consent_yes",
        "finish",
    ]
    assert "cloud_stt" not in events


async def test_build_workflow_preserves_cloud_fallback_after_offline_no_match() -> None:
    events: list[str] = []
    action_context = _ActionContext()
    context_factory = _TurnRequestContextFactory(action_context, events)
    offline_actions = _OfflineActions(events)
    workflow = build_workflow(
        _ProviderPorts(events),
        _CompletedAudio(),
        _WorkflowCoordinator(),
        context_provider=_ContextProvider(),
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        offline_recognizer=_Recognizer(
            OfflineMatch(intent="no_match", confidence_micros=0),
            events,
        ),
        offline_actions=offline_actions,
        turn_context_factory=context_factory,
    )

    output = await workflow.run(TurnInput(turn_id=uuid4(), household_id=uuid4(), device_id=uuid4()))

    assert output.outcome == "completed"
    assert offline_actions.calls == []
    assert events == [
        "request_context",
        "ports.start",
        "offline.recognize",
        "cloud_stt",
        "cloud_reasoning",
        "cloud_tts",
        "play",
        "finish",
    ]
