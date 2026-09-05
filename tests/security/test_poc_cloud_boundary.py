from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import (
    BudgetReservation,
    BudgetReservationRequest,
    BudgetSettlement,
    BudgetSettlementRequest,
    LlmUsageUnits,
    SttUsageUnits,
    TransportProof,
    TtsUsageUnits,
    UsageUnits,
)
from tuntun_contracts.provider import RouteAuthorization, RouteAuthorizationRequest
from tuntun_contracts.speech import SpeechChunk
from tuntun_core.cli.commands.talk import TalkModeError, exact_mode_matrix, validate_talk_mode
from tuntun_core.services.providers.attempts import AttemptRunner, AttemptTemplate, RetryPolicy


def test_live_cloud_mode_remains_unavailable_before_keychain_budget_network_or_ssh() -> None:
    assert exact_mode_matrix()[("live-cloud", "simulated")] == {
        "available": False,
        "input_mode": None,
        "status": "cloud_gate_deferred_to_task6",
    }

    effects: list[str] = []
    with pytest.raises(TalkModeError, match="^unsupported-talk-mode$"):
        validate_talk_mode(
            "live-cloud",
            "simulated",
            before_keychain=lambda: effects.append("keychain"),
            before_budget=lambda: effects.append("budget"),
            before_audio=lambda: effects.append("audio"),
            before_network=lambda: effects.append("network"),
            before_ssh=lambda: effects.append("ssh"),
        )

    assert effects == []


@pytest.mark.asyncio
@pytest.mark.parametrize("purpose", ("cloud_stt", "cloud_reasoning", "cloud_tts"))
async def test_each_cloud_attempt_gets_fresh_budget_and_route_evidence_before_network(
    purpose: Literal["cloud_stt", "cloud_reasoning", "cloud_tts"],
) -> None:
    clock = _Clock(datetime(2026, 9, 4, tzinfo=UTC))
    events: list[str] = []
    budget = _OrderedBudget(clock, events)
    authority = _OrderedRouteAuthorizer(clock, events)
    attempts = _OrderedTurnAttempts(budget, events)
    runner = AttemptRunner(authority, budget, attempts, clock)
    template = _template(purpose)

    if purpose == "cloud_tts":

        def invoke_tts(
            route: RouteAuthorization,
            _consumption: object,
        ) -> AsyncIterator[SpeechChunk]:
            async def source() -> AsyncIterator[SpeechChunk]:
                events.append("network")
                await budget.mark_sent(route.budget_reservation_id, route.attempt_id)
                yield SpeechChunk(
                    request_id=template.request_id,
                    sequence=0,
                    pcm=b"\x01\x00",
                    final=False,
                )
                yield SpeechChunk(
                    request_id=template.request_id,
                    sequence=1,
                    pcm=b"",
                    final=True,
                )

            return source()

        _ = [chunk async for chunk in runner.stream(template, RetryPolicy(1, 0), invoke_tts)]
    else:

        async def invoke_run(route: RouteAuthorization, _consumption: object) -> str:
            events.append("network")
            await budget.mark_sent(route.budget_reservation_id, route.attempt_id)
            budget.record_exact_usage(route.attempt_id)
            return "ok"

        assert await runner.run(template, RetryPolicy(1, 0), invoke_run) == "ok"

    assert events[:4] == ["budget.reserve", "attempt.track", "route.authorize", "network"]
    assert len(budget.reservation_ids) == 1
    assert len(authority.attempt_ids) == 1
    assert attempts.completed == attempts.tracked
    assert attempts.all_completions_after_budget_commit(budget)


class _Clock:
    def __init__(self, value: datetime) -> None:
        self._value = value

    def now(self) -> datetime:
        return self._value


class _OrderedBudget:
    def __init__(self, clock: _Clock, events: list[str]) -> None:
        self.clock = clock
        self._events = events
        self.reservation_ids: list[UUID] = []
        self.terminal_pairs: set[tuple[UUID, UUID]] = set()
        self.released_pairs: set[tuple[UUID, UUID]] = set()
        self.conservative_settlements: list[UUID] = []
        self._sent: set[tuple[UUID, UUID]] = set()
        self._exact_usage: set[UUID] = set()

    async def reserve(self, request: BudgetReservationRequest) -> BudgetReservation:
        self._events.append("budget.reserve")
        reservation_id = UUID(int=len(self.reservation_ids) + 10_001)
        self.reservation_ids.append(reservation_id)
        return BudgetReservation(
            reservation_id=reservation_id,
            request_id=request.request_id,
            attempt_id=request.attempt_id,
            outcome="allow",
            amount_micros_sgd=1,
            pricing_commitment=Commitment(
                algorithm="HMAC-SHA-256",
                key_id="pricing-v1",
                value_b64="A" * 43 + "=",
            ),
            pricing_version="pricing-v1",
            expires_at=self.clock.now() + timedelta(seconds=30),
        )

    async def mark_sent(self, reservation_id: UUID, attempt_id: UUID) -> None:
        self._sent.add((reservation_id, attempt_id))

    async def settle(self, request: BudgetSettlementRequest) -> BudgetSettlement:
        pair = (request.reservation_id, request.attempt_id)
        self.terminal_pairs.add(pair)
        conservative = request.attempt_id not in self._exact_usage
        if conservative:
            self.conservative_settlements.append(request.reservation_id)
        return BudgetSettlement(
            reservation_id=request.reservation_id,
            charged_micros_sgd=1,
            conservative_estimate_used=conservative,
            estimate_overrun=False,
            cloud_egress_frozen=False,
        )

    async def release_unsent(
        self,
        reservation_id: UUID,
        attempt_id: UUID,
        proof: TransportProof,
    ) -> None:
        if proof.disposition != "never_sent":
            raise PermissionError("reservation_not_releasable")
        pair = (reservation_id, attempt_id)
        self.released_pairs.add(pair)
        self.terminal_pairs.add(pair)

    def record_exact_usage(self, attempt_id: UUID) -> None:
        self._exact_usage.add(attempt_id)


class _OrderedRouteAuthorizer:
    def __init__(self, clock: _Clock, events: list[str]) -> None:
        self.clock = clock
        self._events = events
        self.attempt_ids: list[UUID] = []

    async def authorize(self, request: RouteAuthorizationRequest) -> RouteAuthorization:
        self._events.append("route.authorize")
        self.attempt_ids.append(request.attempt_id)
        return RouteAuthorization(
            authorization_id=UUID(int=len(self.attempt_ids) + 20_001),
            request_id=request.request_id,
            attempt_id=request.attempt_id,
            purpose=request.purpose,
            household_id=request.household_id,
            subject_id=request.subject_id,
            session_id=request.session_id,
            turn_id=request.turn_id,
            provider=request.provider,
            model=request.model,
            request_commitment=request.request_commitment,
            max_input_bytes=request.max_input_bytes,
            max_input_units=request.max_input_units,
            privacy_receipt_id=request.privacy_receipt_id,
            consent_receipt_ids=request.consent_receipt_ids,
            budget_reservation_id=request.budget_reservation_id,
            maximum_sensitivity=request.maximum_sensitivity,
            expires_at=self.clock.now() + timedelta(seconds=30),
        )


class _OrderedTurnAttempts:
    def __init__(self, budget: _OrderedBudget, events: list[str]) -> None:
        self.budget = budget
        self._events = events
        self.tracked: list[tuple[UUID, UUID, UUID]] = []
        self.completed: list[tuple[UUID, UUID, UUID]] = []

    def track_reservation(self, turn_id: UUID, reservation_id: UUID, attempt_id: UUID) -> None:
        self._events.append("attempt.track")
        self.tracked.append((turn_id, reservation_id, attempt_id))

    def complete_reservation(
        self,
        turn_id: UUID,
        reservation_id: UUID,
        attempt_id: UUID,
    ) -> None:
        self.completed.append((turn_id, reservation_id, attempt_id))

    def all_completions_after_budget_commit(self, budget: _OrderedBudget) -> bool:
        return all(
            (reservation_id, attempt_id) in budget.terminal_pairs
            for _, reservation_id, attempt_id in self.completed
        )


def _template(purpose: Literal["cloud_stt", "cloud_reasoning", "cloud_tts"]) -> AttemptTemplate:
    model = {
        "cloud_stt": "gpt-transcribe",
        "cloud_reasoning": "gpt-5.6-sol",
        "cloud_tts": "tts-1",
    }[purpose]
    category: Literal["stt", "llm", "tts"]
    usage_ceiling: UsageUnits
    if purpose == "cloud_stt":
        category = "stt"
        usage_ceiling = SttUsageUnits(category="stt", audio_millis=1_000)
        input_units = 1_000
    elif purpose == "cloud_reasoning":
        category = "llm"
        usage_ceiling = LlmUsageUnits(category="llm", input_tokens=8, output_tokens=8)
        input_units = 8
    else:
        category = "tts"
        usage_ceiling = TtsUsageUnits(category="tts", characters=32)
        input_units = 32
    return AttemptTemplate(
        request_id=uuid4(),
        purpose=purpose,
        household_id=uuid4(),
        subject_id=uuid4(),
        session_id=uuid4(),
        turn_id=uuid4(),
        provider="openai",
        model=model,
        request_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="route-hmac-v1",
            value_b64="A" * 43 + "=",
        ),
        max_input_bytes=32_000,
        max_input_units=input_units,
        input_bytes=32,
        input_units=input_units,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(uuid4(),),
        maximum_sensitivity=Sensitivity.PERSONAL,
        month_key="2026-09",
        category=category,
        usage_ceiling=usage_ceiling,
    )
