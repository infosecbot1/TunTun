from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Literal
from uuid import uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import ProviderResponse, SanitizedProviderRequest
from tuntun_core.services.providers.attempts import (
    AttemptRunner,
    AttemptTemplate,
    TransientProviderError,
)
from tuntun_core.services.providers.evaluation_gate import (
    DerivedQwenFallbackGateStateStore,
    QwenActivationGate,
    QwenFallbackEligibility,
    QwenFallbackGateState,
)
from tuntun_core.services.providers.fallback import ReasoningRequestDraft
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.router import ProviderRouter
from tuntun_testing.fake_clock import FakeClock
from tuntun_testing.fake_providers import (
    RecordingBudget,
    RecordingRouteAuthorizer,
    RecordingTurnAttempts,
)

_NOW = datetime(2026, 9, 5, 4, 0, tzinfo=UTC)
_ROOT = b"f" * 32
_KEY_ID = "failover-route-v1"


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
        turn = AssistantTurn(
            answer_text=str(outcome),
            answer_language="en",
            memory_proposals=(),
            action_proposals=(),
            uncertainty_micros=100_000,
        )
        return ProviderResponse(
            request_id=request.request_id,
            text=turn.model_dump_json(),
            language="en",
            provider_usage_receipt_id=uuid4(),
        )


class _EligibilityStore:
    def __init__(self, eligibility: QwenFallbackEligibility) -> None:
        self.eligibility = eligibility
        self.lookups: list[object] = []

    async def require_current_signed(self, request_id):
        self.lookups.append(request_id)
        if request_id != self.eligibility.request_id:
            raise PermissionError("qwen_fallback_eligibility_not_current")
        return self.eligibility


class _GateStateSources:
    def __init__(self, state: QwenFallbackGateState) -> None:
        self.state = state
        self._lookups: list[object] = []
        self.commitments = {
            "evaluation_report": _commitment_for("evaluation-report"),
            "endpoint_authority": _commitment_for("endpoint-authority"),
            "workspace_probe": _commitment_for("workspace-probe"),
            "pricing_schedule": _commitment_for("pricing-schedule"),
            "fx_record": _commitment_for("fx-record"),
        }

    @property
    def lookups(self) -> list[object]:
        return list(dict.fromkeys(self._lookups))

    def _record(self, request_id, now) -> None:
        del now
        self._lookups.append(request_id)

    async def require_current_owner_passkey_activation(self, request_id, now):
        self._record(request_id, now)
        if not self.state.owner_passkey_verified:
            raise PermissionError("owner_passkey_not_current")
        return SimpleNamespace(expires_at=self.state.expires_at)

    async def require_current_owner_qwen_activation(self, request_id, now):
        self._record(request_id, now)
        if not self.state.owner_activation_current:
            raise PermissionError("owner_activation_not_current")
        return SimpleNamespace(
            evaluation_report_commitment=self.commitments["evaluation_report"],
            endpoint_authority_commitment=self.commitments["endpoint_authority"],
            workspace_probe_commitment=self.commitments["workspace_probe"],
            pricing_schedule_commitment=self.commitments["pricing_schedule"],
            fx_record_commitment=self.commitments["fx_record"],
            expires_at=self.state.expires_at,
        )

    async def require_current_evaluation_report(self, request_id, now):
        self._record(request_id, now)
        if not self.state.evaluation_report_current:
            raise PermissionError("evaluation_report_not_current")
        return SimpleNamespace(
            accepted=self.state.evaluation_accepted,
            case_count=self.state.evaluation_case_count,
            report_commitment=self.commitments["evaluation_report"],
            expires_at=self.state.expires_at,
        )

    async def require_current_endpoint_authority(self, request_id, now):
        self._record(request_id, now)
        if not self.state.endpoint_authority_current:
            raise PermissionError("endpoint_authority_not_current")
        return SimpleNamespace(
            runtime_model=self.state.runtime_model,
            resolved_model_snapshot=self.state.resolved_model_snapshot,
            authority_commitment=self.commitments["endpoint_authority"],
            expires_at=self.state.expires_at,
        )

    async def require_current_workspace_probe(self, request_id, now):
        self._record(request_id, now)
        if not self.state.workspace_probe_current:
            raise PermissionError("workspace_probe_not_current")
        return SimpleNamespace(
            receipt_commitment=self.commitments["workspace_probe"],
            expires_at=self.state.expires_at,
        )

    async def require_current_pricing(self, request_id, now):
        self._record(request_id, now)
        if not self.state.pricing_current:
            raise PermissionError("pricing_not_current")
        return SimpleNamespace(
            schedule_commitment=self.commitments["pricing_schedule"],
            expires_at=self.state.expires_at,
        )

    async def require_current_fx(self, request_id, now):
        self._record(request_id, now)
        if not self.state.fx_current:
            raise PermissionError("fx_not_current")
        return SimpleNamespace(
            record_commitment=self.commitments["fx_record"],
            expires_at=self.state.expires_at,
        )

    async def require_current_terms(self, request_id, now):
        self._record(request_id, now)
        if not self.state.terms_current:
            raise PermissionError("terms_not_current")
        return SimpleNamespace(expires_at=self.state.expires_at)

    async def require_current_primary_health(self, request_id, now):
        self._record(request_id, now)
        if not self.state.health_current:
            raise PermissionError("primary_health_not_current")
        return SimpleNamespace(primary_unavailable=True, expires_at=self.state.expires_at)


class _RouteClaims:
    def __init__(self) -> None:
        self.generation_id = uuid4()
        self.claimed = False
        self.state: str | None = None
        self.events: list[str] = []

    async def begin_or_recover_primary(self, request_id, provider):
        return await self.claim_primary_once(request_id, provider)

    async def claim_primary_once(self, request_id, provider):
        assert provider == "openai"
        if self.claimed:
            return None
        self.claimed = True
        self.state = "openai:claimed"
        self.events.append(self.state)
        return SimpleNamespace(
            id=self.generation_id,
            request_id=request_id,
            provider=provider,
            state=self.state,
        )

    async def mark_primary_proven_unsent(self, generation_id, provider):
        assert generation_id == self.generation_id and provider == "openai"
        if self.state != "openai:claimed":
            return False
        self.state = "openai:proven_unsent"
        self.events.append(self.state)
        return True

    async def mark_ambiguous(self, generation_id, provider):
        assert generation_id == self.generation_id and provider == "openai"
        self.state = "openai:ambiguous"
        self.events.append(self.state)

    async def transition_proven_unsent(
        self,
        generation_id,
        *,
        from_provider,
        to_provider,
        fallback_template,
        expires_at,
    ):
        del from_provider, to_provider, fallback_template, expires_at
        assert generation_id == self.generation_id
        if self.state != "openai:proven_unsent":
            return None
        self.state = "qwen:claimed"
        self.events.append(self.state)
        self.state = "qwen:authorized"
        self.events.append(self.state)
        return SimpleNamespace(
            id=self.generation_id,
            provider="qwen",
            state="qwen:claimed",
            qwen_fallback_claim_id=uuid4(),
        )

    async def complete_if_current(self, generation_id, provider):
        assert generation_id == self.generation_id
        expected = "openai:claimed" if provider == "openai" else "qwen:authorized"
        if self.state != expected:
            return False
        self.state = f"{provider}:succeeded"
        self.events.append(self.state)
        return True


class _TemplateFactory:
    def __init__(self, primary_template: AttemptTemplate) -> None:
        self.primary_template = primary_template

    def reasoning(
        self,
        draft: ReasoningRequestDraft,
        *,
        provider: Literal["openai", "qwen"],
        model: str,
    ) -> AttemptTemplate:
        if draft.request_id != self.primary_template.request_id:
            raise PermissionError("request_template_mismatch")
        if provider == "qwen":
            return _qwen_template(self.primary_template)
        return replace(self.primary_template, provider=provider, model=model)


def _commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="qwen-route-gate-v1",
        value_b64="A" * 43 + "=",
    )


def _commitment_for(label: str) -> Commitment:
    return commit_private(
        _ROOT,
        _KEY_ID,
        "provider.request.cloud_reasoning",
        canonical_mapping_bytes({"label": label}),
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
        request_commitment=_commitment_for("openai-wire"),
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
        sanitized_input_commitment=_commitment_for("shared-sanitized-input"),
    )


def _qwen_template(template: AttemptTemplate) -> AttemptTemplate:
    return replace(
        template,
        provider="qwen",
        model="qwen3.7-plus",
        request_commitment=_commitment_for("qwen-wire"),
    )


def _draft(template: AttemptTemplate) -> ReasoningRequestDraft:
    return ReasoningRequestDraft(
        request_id=template.request_id,
        household_id=template.household_id,
        subject_id=template.subject_id,
        session_id=template.session_id,
        turn_id=template.turn_id,
        messages=(("user", "Synthetic public fallback question."),),
        allowed_tools=(),
        max_output_tokens=256,
        store=False,
        redaction_receipt_id=uuid4(),
        consent_receipt_ids=template.consent_receipt_ids,
        maximum_sensitivity=template.maximum_sensitivity,
        month_key=template.month_key,
        max_input_bytes=template.max_input_bytes,
        max_input_units=template.max_input_units,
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
) -> tuple[ProviderRouter, _RouteClaims, _EligibilityStore, _GateStateSources]:
    authority = RecordingRouteAuthorizer(clock)
    attempts = RecordingTurnAttempts(budget)
    runner = AttemptRunner(authority, budget, attempts, clock)
    template = _template()
    eligibilities = _EligibilityStore(_eligibility(template))
    states = _GateStateSources(_gate_state())
    claims = _RouteClaims()
    router = ProviderRouter(
        attempt_runner=runner,
        primary_client=primary,
        fallback_client=qwen,
        gate=QwenActivationGate(
            eligibility_store=eligibilities,
            state_store=DerivedQwenFallbackGateStateStore(states, clock=clock),
            clock=clock,
        ),
        route_claims=claims,
        templates=_TemplateFactory(template),
        clock=clock,
    )
    router._test_authority = authority  # type: ignore[attr-defined]
    router._test_attempts = attempts  # type: ignore[attr-defined]
    return router, claims, eligibilities, states


def _router_for_template(
    clock: FakeClock,
    budget: RecordingBudget,
    primary: _RecordingGatewayLlm,
    qwen: _RecordingGatewayLlm,
    template: AttemptTemplate,
    *,
    eligibility: QwenFallbackEligibility | None = None,
    state: QwenFallbackGateState | None = None,
) -> tuple[ProviderRouter, _RouteClaims, _EligibilityStore, _GateStateSources]:
    authority = RecordingRouteAuthorizer(clock)
    attempts = RecordingTurnAttempts(budget)
    runner = AttemptRunner(authority, budget, attempts, clock)
    eligibilities = _EligibilityStore(eligibility or _eligibility(template))
    states = _GateStateSources(state or _gate_state())
    claims = _RouteClaims()
    router = ProviderRouter(
        attempt_runner=runner,
        primary_client=primary,
        fallback_client=qwen,
        gate=QwenActivationGate(
            eligibility_store=eligibilities,
            state_store=DerivedQwenFallbackGateStateStore(states, clock=clock),
            clock=clock,
        ),
        route_claims=claims,
        templates=_TemplateFactory(template),
        clock=clock,
    )
    router._test_authority = authority  # type: ignore[attr-defined]
    router._test_attempts = attempts  # type: ignore[attr-defined]
    return router, claims, eligibilities, states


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
    router, claims, eligibilities, states = _router_for_template(
        clock, budget, primary, qwen, template
    )

    response = await router.route(_draft(template))

    assert response.answer_text == "qwen ok"
    assert [request.provider.value for request in primary.requests] == ["openai", "openai"]
    assert [request.provider.value for request in qwen.requests] == ["qwen"]
    assert qwen.requests[0].allowed_tools == ()
    assert claims.events == [
        "openai:claimed",
        "openai:proven_unsent",
        "qwen:claimed",
        "qwen:authorized",
        "qwen:succeeded",
    ]
    assert eligibilities.lookups == [template.request_id]
    assert states.lookups == [template.request_id]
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
    router, claims, _, _ = _router_for_template(clock, budget, primary, qwen, template)

    with pytest.raises(TransientProviderError, match=f"{disposition}_failure"):
        await router.route(_draft(template))

    assert len(primary.requests) == 1
    assert qwen.requests == []
    assert claims.events == ["openai:claimed", "openai:ambiguous"]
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
    router, claims, _, _ = _router_for_template(
        clock,
        budget,
        primary,
        qwen,
        template,
        state=_gate_state(evaluation_report_current=False),
    )

    with pytest.raises(PermissionError, match="qwen_fallback_gate_state_not_current"):
        await router.route(_draft(template))

    assert len(primary.requests) == 2
    assert qwen.requests == []
    assert claims.events == ["openai:claimed", "openai:proven_unsent"]
    assert len(budget.reservation_ids) == 2
    assert len(budget.released_pairs) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("subject_profile", ("k2", "n1", "guest"))
async def test_k2_n1_and_guest_turns_never_create_qwen_reservations(
    subject_profile: Literal["k2", "n1", "guest"],
) -> None:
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
    router, _, eligibilities, _ = _router_for_template(
        clock,
        budget,
        primary,
        qwen,
        template,
        eligibility=_eligibility(template, subject_profile=subject_profile),
    )

    with pytest.raises(PermissionError, match="qwen_fallback_ineligible"):
        await router.route(_draft(template))

    assert eligibilities.lookups == [template.request_id]
    assert qwen.requests == []
    assert len(budget.reservation_ids) == 2


@pytest.mark.asyncio
async def test_router_rejects_invalid_provider_text_before_speech_projection() -> None:
    clock = FakeClock(_NOW)
    budget = RecordingBudget(clock)
    template = _template()
    primary = _RecordingGatewayLlm(budget, ["ignored"])
    qwen = _RecordingGatewayLlm(budget, ["unreachable"])
    router, claims, _, _ = _router_for_template(clock, budget, primary, qwen, template)

    async def malformed_complete(request: SanitizedProviderRequest) -> ProviderResponse:
        primary.requests.append(request)
        await budget.mark_sent(request.route.budget_reservation_id, request.route.attempt_id)
        budget.record_exact_usage(request.route.attempt_id)
        return ProviderResponse(
            request_id=request.request_id,
            text=json.dumps({"answer_text": "missing required fields"}),
            language="en",
            provider_usage_receipt_id=uuid4(),
        )

    primary.complete = malformed_complete  # type: ignore[method-assign]

    with pytest.raises(PermissionError, match="provider_response_schema_invalid"):
        await router.route(_draft(template))

    assert qwen.requests == []
    assert claims.events == ["openai:claimed", "openai:succeeded"]
