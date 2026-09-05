from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_core.services.providers.attempts import AttemptTemplate
from tuntun_core.services.providers.evaluation_gate import (
    QwenFallbackEligibility,
    QwenFallbackEvaluationGate,
    QwenFallbackGateState,
)
from tuntun_core.services.providers.fallback import ReasoningRequestDraft
from tuntun_core.services.providers.router import ProviderRouter
from tuntun_testing.fake_clock import FakeClock

_NOW = datetime(2026, 9, 5, 4, 0, tzinfo=UTC)


class _NoopRunner:
    async def run(self, *_args, **_kwargs):  # pragma: no cover - should never be reached here
        raise AssertionError("router should fail before attempts")


class _GatewayClient:
    gateway_boundary = "ProviderGateway"

    async def complete(self, _request):  # pragma: no cover - should never be reached here
        raise AssertionError("router should fail before provider")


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


def _draft(template: AttemptTemplate, *, allowed_tools=()) -> ReasoningRequestDraft:
    return ReasoningRequestDraft(
        request_id=template.request_id,
        messages=(("user", "Synthetic public fallback question."),),
        allowed_tools=allowed_tools,
        max_output_tokens=256,
        store=False,
        redaction_receipt_id=uuid4(),
        timeout_ms=10_000,
    )


def _qwen_template(template: AttemptTemplate) -> AttemptTemplate:
    return replace(
        template,
        provider="qwen",
        model="qwen3.7-plus",
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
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


def test_qwen_fallback_gate_accepts_only_current_low_sensitivity_one_shot() -> None:
    template = _template()
    gate = QwenFallbackEvaluationGate(FakeClock(_NOW))

    decision = gate.require(
        draft=_draft(template),
        primary_template=template,
        fallback_template=_qwen_template(template),
        eligibility=_eligibility(template),
        state=_gate_state(),
    )

    assert decision.provider == "qwen"
    assert decision.model == "qwen3.7-plus"
    assert decision.resolved_model_snapshot == "qwen3.7-plus-2026-05-26"
    assert decision.max_attempts == 1
    assert decision.allow_shadow_calls is False


@pytest.mark.parametrize(
    ("target", "field", "value"),
    (
        ("state", "enabled", False),
        ("state", "live_shadow_enabled", True),
        ("state", "owner_passkey_verified", False),
        ("state", "owner_activation_current", False),
        ("state", "evaluation_report_current", False),
        ("state", "evaluation_case_count", 239),
        ("state", "evaluation_accepted", False),
        ("state", "endpoint_authority_current", False),
        ("state", "workspace_probe_current", False),
        ("state", "pricing_current", False),
        ("state", "fx_current", False),
        ("state", "terms_current", False),
        ("state", "health_current", False),
        ("state", "policy_version", "old-policy"),
        ("state", "runtime_model", "qwen3.7-max"),
        ("state", "resolved_model_snapshot", "qwen3.7-plus-2026-01-01"),
        ("state", "expires_at", _NOW),
        ("eligibility", "subject_profile", "k2"),
        ("eligibility", "subject_profile", "guest"),
        ("eligibility", "intent_kind", "state_changing"),
        ("eligibility", "maximum_sensitivity", Sensitivity.PERSONAL),
        ("eligibility", "contains_raw_household_history", True),
        ("eligibility", "contains_memory", True),
        ("eligibility", "contains_identity_or_biometrics", True),
        ("eligibility", "contains_live_mirrored_conversation", True),
        ("eligibility", "allowed_tool_names", ("calendar.create",)),
        ("eligibility", "policy_version", "old-policy"),
        ("eligibility", "expires_at", _NOW),
    ),
)
def test_qwen_fallback_gate_fails_closed_on_any_drift(
    target: str,
    field: str,
    value: object,
) -> None:
    template = _template()
    gate = QwenFallbackEvaluationGate(FakeClock(_NOW))
    state = _gate_state(**({field: value} if target == "state" else {}))
    eligibility = _eligibility(template, **({field: value} if target == "eligibility" else {}))

    with pytest.raises(PermissionError, match="qwen_fallback_ineligible"):
        gate.require(
            draft=_draft(template),
            primary_template=template,
            fallback_template=_qwen_template(template),
            eligibility=eligibility,
            state=state,
        )


def test_provider_router_rejects_direct_network_clients_and_raw_requests() -> None:
    clock = FakeClock(_NOW)
    template = _template()

    with pytest.raises(TypeError, match="gateway-backed provider client"):
        ProviderRouter(
            attempt_runner=_NoopRunner(),
            primary_client=_GatewayClient(),
            fallback_client=object(),
            gate=QwenFallbackEvaluationGate(clock),
            clock=clock,
        )

    router = ProviderRouter(
        attempt_runner=_NoopRunner(),
        primary_client=_GatewayClient(),
        fallback_client=_GatewayClient(),
        gate=QwenFallbackEvaluationGate(clock),
        clock=clock,
    )
    with pytest.raises(TypeError, match="draft must be an exact ReasoningRequestDraft"):
        awaitable = router.complete_reasoning(
            draft={"raw": "request"},  # type: ignore[arg-type]
            primary_template=template,
            fallback_template=_qwen_template(template),
            eligibility=_eligibility(template),
            gate_state=_gate_state(),
        )
        import asyncio

        asyncio.run(awaitable)


def test_qwen_fallback_templates_must_match_request_identity() -> None:
    template = _template()
    gate = QwenFallbackEvaluationGate(FakeClock(_NOW))
    mismatched = replace(_qwen_template(template), household_id=uuid4())

    with pytest.raises(PermissionError, match="qwen_fallback_ineligible"):
        gate.require(
            draft=_draft(template),
            primary_template=template,
            fallback_template=mismatched,
            eligibility=_eligibility(template),
            state=_gate_state(),
        )


def test_qwen_fallback_requires_exact_uuid_identity_for_subject() -> None:
    template = _template()
    eligibility = _eligibility(template)

    assert isinstance(eligibility.subject_id, UUID)
