from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.provider import ProviderResponse, SanitizedProviderRequest
from tuntun_core.services.providers.attempts import (
    AttemptRunner,
    AttemptTemplate,
    TransientProviderError,
)
from tuntun_core.services.providers.evaluation_gate import (
    QwenFallbackEligibility,
    QwenFallbackEvaluationGate,
    QwenFallbackGateState,
)
from tuntun_core.services.providers.fallback import ReasoningRequestDraft
from tuntun_core.services.providers.router import ProviderRouter
from tuntun_testing.fake_clock import FakeClock
from tuntun_testing.fake_providers import (
    RecordingBudget,
    RecordingRouteAuthorizer,
    RecordingTurnAttempts,
)

_NOW = datetime(2026, 9, 5, 4, 0, tzinfo=UTC)


class _RecordingGatewayLlm:
    gateway_boundary = "ProviderGateway"

    def __init__(self, budget: RecordingBudget, outcomes: list[object]) -> None:
        self._budget = budget
        self._outcomes = outcomes
        self.requests: list[SanitizedProviderRequest] = []

    async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse:
        if type(request) is not SanitizedProviderRequest:
            raise TypeError("expected sanitized request")
        self.requests.append(request)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, TransientProviderError):
            if outcome.disposition == "sent":
                await self._budget.mark_sent(
                    request.route.budget_reservation_id,
                    request.route.attempt_id,
                )
            raise outcome
        await self._budget.mark_sent(
            request.route.budget_reservation_id,
            request.route.attempt_id,
        )
        self._budget.record_exact_usage(request.route.attempt_id)
        return ProviderResponse(
            request_id=request.request_id,
            text=str(outcome),
            language="en",
            provider_usage_receipt_id=uuid4(),
        )


def _commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="qwen-route-gate-v1",
        value_b64="A" * 43 + "=",
    )


def _template() -> AttemptTemplate:
    return AttemptTemplate(
        request_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=uuid4(),
        subject_id=uuid4(),
        session_id=uuid4(),
        turn_id=uuid4(),
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=_commitment(),
        max_input_bytes=32_000,
        max_input_units=8_000,
        input_bytes=128,
        input_units=32,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(uuid4(),),
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        month_key="2026-09",
        category="llm",
        usage_ceiling=LlmUsageUnits(category="llm", input_tokens=8_000, output_tokens=1_024),
    )


def _qwen_template(template: AttemptTemplate) -> AttemptTemplate:
    return replace(template, provider="qwen", model="qwen3.7-plus")


def _draft(template: AttemptTemplate) -> ReasoningRequestDraft:
    return ReasoningRequestDraft(
        request_id=template.request_id,
        messages=(("user", "Synthetic public fallback question."),),
        allowed_tools=(),
        max_output_tokens=256,
        store=False,
        redaction_receipt_id=uuid4(),
        timeout_ms=10_000,
    )


def _eligibility(template: AttemptTemplate, **changes) -> QwenFallbackEligibility:
    values = {
        "request_id": template.request_id,
        "household_id": template.household_id,
        "subject_id": template.subject_id,
        "subject_profile": "adult",
        "intent_kind": "read_only",
        "maximum_sensitivity": Sensitivity.HOUSEHOLD,
        "contains_raw_household_history": False,
        "contains_memory": False,
        "contains_identity_or_biometrics": False,
        "contains_live_mirrored_conversation": False,
        "allowed_tool_names": (),
        "policy_version": "phase1-qwen-fallback-v1",
        "expires_at": _NOW + timedelta(minutes=5),
    }
    values.update(changes)
    return QwenFallbackEligibility(**values)


def _gate_state(**changes) -> QwenFallbackGateState:
    values = {
        "enabled": True,
        "live_shadow_enabled": False,
        "owner_passkey_verified": True,
        "owner_activation_current": True,
        "evaluation_report_current": True,
        "evaluation_case_count": 240,
        "evaluation_accepted": True,
        "endpoint_authority_current": True,
        "workspace_probe_current": True,
        "pricing_current": True,
        "fx_current": True,
        "terms_current": True,
        "health_current": True,
        "policy_version": "phase1-qwen-fallback-v1",
        "runtime_model": "qwen3.7-plus",
        "resolved_model_snapshot": "qwen3.7-plus-2026-05-26",
        "expires_at": _NOW + timedelta(minutes=5),
    }
    values.update(changes)
    return QwenFallbackGateState(**values)


def _router(
    clock: FakeClock,
    budget: RecordingBudget,
    primary: _RecordingGatewayLlm,
    qwen: _RecordingGatewayLlm,
) -> ProviderRouter:
    authority = RecordingRouteAuthorizer(clock)
    attempts = RecordingTurnAttempts(budget)
    runner = AttemptRunner(authority, budget, attempts, clock)
    router = ProviderRouter(
        attempt_runner=runner,
        primary_client=primary,
        fallback_client=qwen,
        gate=QwenFallbackEvaluationGate(clock),
        clock=clock,
    )
    router._test_authority = authority  # type: ignore[attr-defined]
    router._test_attempts = attempts  # type: ignore[attr-defined]
    return router


@pytest.mark.asyncio
async def test_qwen_fallback_runs_once_after_openai_retries_are_proven_unsent() -> None:
    clock = FakeClock(_NOW)
    budget = RecordingBudget(clock)
    template = _template()
    primary = _RecordingGatewayLlm(
        budget,
        [
            TransientProviderError(503, "never_sent", "connect_failed"),
            TransientProviderError(503, "never_sent", "connect_failed"),
        ],
    )
    qwen = _RecordingGatewayLlm(budget, ["qwen ok"])
    router = _router(clock, budget, primary, qwen)

    response = await router.complete_reasoning(
        draft=_draft(template),
        primary_template=template,
        fallback_template=_qwen_template(template),
        eligibility=_eligibility(template),
        gate_state=_gate_state(),
    )

    assert response.text == "qwen ok"
    assert [request.provider.value for request in primary.requests] == ["openai", "openai"]
    assert [request.provider.value for request in qwen.requests] == ["qwen"]
    assert qwen.requests[0].allowed_tools == ()
    assert len(set(router._test_authority.attempt_ids)) == 3  # type: ignore[attr-defined]
    assert len(set(budget.reservation_ids)) == 3
    assert len(budget.released_pairs) == 2
    assert len(router._test_attempts.completed) == 3  # type: ignore[attr-defined]
    assert router._test_attempts.all_completions_after_budget_commit(budget)  # type: ignore[attr-defined]


@pytest.mark.asyncio
@pytest.mark.parametrize("disposition", ("sent", "unknown"))
async def test_qwen_fallback_never_runs_after_ambiguous_or_sent_primary_failure(
    disposition: str,
) -> None:
    clock = FakeClock(_NOW)
    budget = RecordingBudget(clock)
    template = _template()
    primary = _RecordingGatewayLlm(
        budget,
        [TransientProviderError(503, disposition, f"{disposition}_failure")],
    )
    qwen = _RecordingGatewayLlm(budget, ["unreachable"])
    router = _router(clock, budget, primary, qwen)

    with pytest.raises(TransientProviderError, match=f"{disposition}_failure"):
        await router.complete_reasoning(
            draft=_draft(template),
            primary_template=template,
            fallback_template=_qwen_template(template),
            eligibility=_eligibility(template),
            gate_state=_gate_state(),
        )

    assert len(primary.requests) == 1
    assert qwen.requests == []
    assert len(budget.reservation_ids) == 1
    assert len(budget.released_pairs) == 0


@pytest.mark.asyncio
async def test_qwen_fallback_denial_happens_after_primary_release_and_before_qwen_reservation() -> (
    None
):
    clock = FakeClock(_NOW)
    budget = RecordingBudget(clock)
    template = _template()
    primary = _RecordingGatewayLlm(
        budget,
        [
            TransientProviderError(503, "never_sent", "connect_failed"),
            TransientProviderError(503, "never_sent", "connect_failed"),
        ],
    )
    qwen = _RecordingGatewayLlm(budget, ["unreachable"])
    router = _router(clock, budget, primary, qwen)

    with pytest.raises(PermissionError, match="qwen_fallback_ineligible"):
        await router.complete_reasoning(
            draft=_draft(template),
            primary_template=template,
            fallback_template=_qwen_template(template),
            eligibility=_eligibility(template),
            gate_state=_gate_state(evaluation_report_current=False),
        )

    assert len(primary.requests) == 2
    assert qwen.requests == []
    assert len(budget.reservation_ids) == 2
    assert len(budget.released_pairs) == 2
