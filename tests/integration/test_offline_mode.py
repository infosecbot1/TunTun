from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch
from tuntun_core.services.personalized_turn_context import TranscribedTurn
from tuntun_core.services.sessions.turn_coordinator import (
    CloudCandidate,
    OfflineCompleted,
    route_post_wake,
)
from tuntun_core.workflows.conversation import SYNTHETIC_NO_PROVIDER_TRANSPORT, TurnRequest
from tuntun_core.workflows.langgraph_adapter import LangGraphConversationEngine

pytestmark = pytest.mark.asyncio


class _Recognizer:
    def __init__(self, match: OfflineMatch, events: list[str]) -> None:
        self.match = match
        self.events = events
        self.consent_challenges: list[object | None] = []

    async def recognize(
        self,
        turn_id: UUID,
        audio: AsyncIterator[bytes],
        consent_challenge: object | None = None,
    ) -> OfflineMatch:
        assert type(turn_id) is UUID
        async for _chunk in audio:
            pass
        self.consent_challenges.append(consent_challenge)
        self.events.append("offline.recognize")
        return self.match


class _Actions:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.calls: list[tuple[OfflineMatch, object]] = []

    async def execute(self, match: OfflineMatch, context: object) -> object:
        self.calls.append((match, context))
        self.events.append(f"offline.execute.{match.intent}")
        return SimpleNamespace(intent=match.intent)


@dataclass(frozen=True, slots=True)
class _Context:
    name: str = "offline-action-context"


async def test_route_post_wake_returns_offline_completed_for_any_registered_match() -> None:
    events: list[str] = []
    match = OfflineMatch(intent="reachy_status", confidence_micros=1_000_000)
    actions = _Actions(events)
    context = _Context()
    turn_id = uuid4()

    result = await route_post_wake(
        TurnRequest(turn_id, b"\x00\x01", action_context=context),
        _Recognizer(match, events),
        actions,
    )

    assert isinstance(result, OfflineCompleted)
    assert result.turn_id == turn_id
    assert cast(Any, result.local_outcome).intent == "reachy_status"
    assert actions.calls == [(match, context)]
    assert events == ["offline.recognize", "offline.execute.reachy_status"]


async def test_route_post_wake_preserves_audio_for_cloud_candidate_on_no_match() -> None:
    events: list[str] = []
    turn_id = uuid4()

    result = await route_post_wake(
        TurnRequest(turn_id, b"\x00\x01", action_context=None),
        _Recognizer(OfflineMatch(intent="no_match", confidence_micros=0), events),
        _Actions(events),
    )

    assert result == CloudCandidate(turn_id=turn_id, wav_bytes=b"\x00\x01")
    assert events == ["offline.recognize"]


async def test_route_post_wake_passes_active_consent_challenge_to_recognizer() -> None:
    events: list[str] = []
    challenge = ConsentChallenge(
        purpose="cloud_stt",
        challenge_id=uuid4(),
        disclosure_version="phase1-v1",
    )
    recognizer = _Recognizer(
        OfflineMatch(
            intent="cloud_stt_consent_yes",
            confidence_micros=1_000_000,
            challenge_id=challenge.challenge_id,
        ),
        events,
    )
    actions = _Actions(events)
    context = _Context()

    result = await route_post_wake(
        TurnRequest(
            uuid4(),
            b"\x00\x01",
            action_context=context,
            consent_challenge=challenge,
        ),
        recognizer,
        actions,
    )

    assert isinstance(result, OfflineCompleted)
    assert recognizer.consent_challenges == [challenge]
    assert actions.calls == [(recognizer.match, context)]


async def test_route_post_wake_active_consent_challenge_requires_offline_stack() -> None:
    challenge = ConsentChallenge(
        purpose="cloud_stt",
        challenge_id=uuid4(),
        disclosure_version="phase1-v1",
    )

    with pytest.raises(PermissionError, match="active_consent_challenge_response_required"):
        await route_post_wake(
            TurnRequest(
                uuid4(),
                b"\x00\x01",
                action_context=_Context(),
                consent_challenge=challenge,
            ),
            None,
            None,
        )


@pytest.mark.parametrize(
    "match",
    (
        OfflineMatch(intent="no_match", confidence_micros=0),
        OfflineMatch(intent="privacy_on", confidence_micros=1_000_000),
        OfflineMatch(
            intent="cloud_stt_consent_yes",
            confidence_micros=1_000_000,
            challenge_id=uuid4(),
        ),
        OfflineMatch(
            intent="cloud_tts_consent_yes",
            confidence_micros=1_000_000,
            challenge_id=uuid4(),
        ),
    ),
)
async def test_route_post_wake_active_consent_challenge_fails_closed_for_nonmatching_match(
    match: OfflineMatch,
) -> None:
    events: list[str] = []
    challenge = ConsentChallenge(
        purpose="cloud_stt",
        challenge_id=uuid4(),
        disclosure_version="phase1-v1",
    )
    actions = _Actions(events)

    with pytest.raises(PermissionError, match="active_consent_challenge_response_required"):
        await route_post_wake(
            TurnRequest(
                uuid4(),
                b"\x00\x01",
                action_context=_Context(),
                consent_challenge=challenge,
            ),
            _Recognizer(match, events),
            actions,
        )

    assert actions.calls == []
    assert events == ["offline.recognize"]


async def test_route_post_wake_active_consent_match_requires_action_context() -> None:
    events: list[str] = []
    challenge = ConsentChallenge(
        purpose="cloud_stt",
        challenge_id=uuid4(),
        disclosure_version="phase1-v1",
    )

    with pytest.raises(RuntimeError, match="offline_action_context_required"):
        await route_post_wake(
            TurnRequest(
                uuid4(),
                b"\x00\x01",
                consent_challenge=challenge,
            ),
            _Recognizer(
                OfflineMatch(
                    intent="cloud_stt_consent_no",
                    confidence_micros=1_000_000,
                    challenge_id=challenge.challenge_id,
                ),
                events,
            ),
            _Actions(events),
        )

    assert events == ["offline.recognize"]


class _Ports:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def start(self, turn_id: UUID) -> None:
        del turn_id
        self.events.append("start")

    async def transcribe(self, wav_bytes: bytes) -> TranscribedTurn:
        del wav_bytes
        self.events.append("cloud_stt")
        return TranscribedTurn(text="hello", stt_language="en")

    async def generate(self, context: object) -> str:
        del context
        self.events.append("cloud_reasoning")
        return "hello"

    async def synthesize(self, answer: str) -> bytes:
        del answer
        self.events.append("cloud_tts")
        return b"pcm"

    async def play(self, turn_id: UUID, pcm: bytes) -> None:
        del turn_id, pcm
        self.events.append("play")

    async def finish(self, turn_id: UUID) -> None:
        del turn_id
        self.events.append("finish")


class _ContextProvider:
    async def prepare(self, turn_id: UUID, transcript: object) -> object:
        del turn_id, transcript
        return SimpleNamespace(messages=())


async def test_langgraph_offline_match_never_enters_cloud_nodes() -> None:
    events: list[str] = []
    engine = LangGraphConversationEngine(
        _Ports(events),
        _ContextProvider(),
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        offline_recognizer=_Recognizer(
            OfflineMatch(intent="privacy_on", confidence_micros=1_000_000),
            events,
        ),
        offline_actions=_Actions(events),
    )

    outcome = await engine.run(TurnRequest(uuid4(), b"\x00\x01", action_context=_Context()))

    assert outcome.route == "offline"
    assert outcome.spoken is False
    assert events == ["start", "offline.recognize", "offline.execute.privacy_on", "finish"]
    assert "cloud_stt" not in events
    assert "cloud_reasoning" not in events
    assert "cloud_tts" not in events


async def test_langgraph_active_consent_challenge_no_match_fails_before_cloud_stt() -> None:
    events: list[str] = []
    challenge = ConsentChallenge(
        purpose="cloud_stt",
        challenge_id=uuid4(),
        disclosure_version="phase1-v1",
    )
    engine = LangGraphConversationEngine(
        _Ports(events),
        _ContextProvider(),
        provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT,
        offline_recognizer=_Recognizer(
            OfflineMatch(intent="no_match", confidence_micros=0), events
        ),
        offline_actions=_Actions(events),
    )

    with pytest.raises(PermissionError, match="active_consent_challenge_response_required"):
        await engine.run(
            TurnRequest(
                uuid4(),
                b"\x00\x01",
                action_context=_Context(),
                consent_challenge=challenge,
            )
        )

    assert events == ["start", "offline.recognize", "finish"]
    assert "cloud_stt" not in events
    assert "cloud_reasoning" not in events
    assert "cloud_tts" not in events
