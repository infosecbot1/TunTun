from __future__ import annotations

import inspect
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.provider import SanitizedProviderMessage
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.providers.attempts import AttemptTemplate
from tuntun_core.services.providers.evaluation_gate import (
    DerivedQwenFallbackGateStateStore,
    QwenActivationGate,
    QwenFallbackEligibility,
    QwenFallbackEvaluationGate,
    QwenFallbackGateState,
    QwenFallbackGateStateReceiptV1,
    SqlQwenFallbackEligibilityStore,
    SqlQwenFallbackGateStateStore,
)
from tuntun_core.services.providers.fallback import (
    ReasoningRequestDraft,
    SqlProviderRouteClaimStore,
)
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.reasoning_wire import (
    build_openai_reasoning_wire_request,
    build_qwen_reasoning_wire_request,
)
from tuntun_core.services.providers.redactor import Redactor
from tuntun_core.services.providers.router import ProviderRouter
from tuntun_testing.fake_clock import FakeClock

pytest_plugins = ("tests.fixtures.provider_routes",)

_NOW = datetime(2026, 9, 5, 4, 0, tzinfo=UTC)
_ROOT = b"r" * 32
_KEY_ID = "qwen-fallback-eligibility-v1"


class _NoopRunner:
    async def run(self, *_args, **_kwargs):  # pragma: no cover - should never be reached here
        raise AssertionError("router should fail before attempts")


class _GatewayClient:
    gateway_boundary = "ProviderGateway"

    async def complete(self, _request):  # pragma: no cover - should never be reached here
        raise AssertionError("router should fail before provider")


class _EligibilityStore:
    async def require_current_signed(self, _request_id):
        raise AssertionError("router should fail before eligibility lookup")


class _StateStore:
    async def require_current_signed(self, _request_id):
        raise AssertionError("router should fail before state lookup")


class _StaticEligibilityStore:
    def __init__(self, eligibility: QwenFallbackEligibility) -> None:
        self.eligibility = eligibility

    async def require_current_signed(self, request_id: UUID) -> QwenFallbackEligibility:
        if request_id != self.eligibility.request_id:
            raise PermissionError("qwen_fallback_eligibility_not_current")
        return self.eligibility


class _RouteClaims:
    async def begin_or_recover_primary(self, _request_id, _provider):
        raise AssertionError("router should fail before provider claim")

    async def claim_primary_once(self, _request_id, _provider):
        raise AssertionError("router should fail before provider claim")

    async def mark_primary_proven_unsent(self, _generation_id, _provider):
        raise AssertionError("router should fail before provider claim")

    async def mark_ambiguous(self, _generation_id, _provider):
        raise AssertionError("router should fail before provider claim")

    async def transition_proven_unsent(
        self,
        _generation_id,
        *,
        from_provider,
        to_provider,
        fallback_template,
        expires_at,
    ):
        del fallback_template, expires_at
        raise AssertionError("router should fail before provider claim")

    async def complete_if_current(self, _generation_id, _provider):
        raise AssertionError("router should fail before provider claim")


class _TemplateFactory:
    def __init__(self, template: AttemptTemplate) -> None:
        self.template = template

    def reasoning(self, _draft, *, provider, model):
        if provider == "qwen":
            return _qwen_template(self.template)
        return replace(self.template, provider=provider, model=model)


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
        "qwen.route-test.v1",
        canonical_mapping_bytes({"label": label}),
    )


def _gate_commitments() -> dict[str, Commitment]:
    return {
        "evaluation_report": _commitment_for("evaluation-report"),
        "endpoint_authority": _commitment_for("endpoint-authority"),
        "workspace_probe": _commitment_for("workspace-probe"),
        "pricing_schedule": _commitment_for("pricing-schedule"),
        "fx_record": _commitment_for("fx-record"),
    }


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


def _draft(template: AttemptTemplate, *, allowed_tools=()) -> ReasoningRequestDraft:
    return ReasoningRequestDraft(
        request_id=template.request_id,
        household_id=template.household_id,
        subject_id=template.subject_id,
        session_id=template.session_id,
        turn_id=template.turn_id,
        messages=(("user", "Synthetic public fallback question."),),
        allowed_tools=allowed_tools,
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


def _qwen_template(template: AttemptTemplate) -> AttemptTemplate:
    return replace(
        template,
        provider="qwen",
        model="qwen3.7-plus",
        request_commitment=_commitment_for("qwen-wire"),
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


def _legacy_gate_state_receipt(
    request_id: UUID,
    state: QwenFallbackGateState,
) -> QwenFallbackGateStateReceiptV1:
    body = {
        "schema_version": "tuntun.qwen-fallback-gate-state.v1",
        "request_id": str(request_id),
        "enabled": state.enabled,
        "live_shadow_enabled": state.live_shadow_enabled,
        "owner_passkey_verified": state.owner_passkey_verified,
        "owner_activation_current": state.owner_activation_current,
        "evaluation_report_current": state.evaluation_report_current,
        "evaluation_case_count": state.evaluation_case_count,
        "evaluation_accepted": state.evaluation_accepted,
        "endpoint_authority_current": state.endpoint_authority_current,
        "workspace_probe_current": state.workspace_probe_current,
        "pricing_current": state.pricing_current,
        "fx_current": state.fx_current,
        "terms_current": state.terms_current,
        "health_current": state.health_current,
        "policy_version": state.policy_version,
        "runtime_model": state.runtime_model,
        "resolved_model_snapshot": state.resolved_model_snapshot,
        "expires_at": state.expires_at.isoformat().replace("+00:00", "Z"),
    }
    commitment = commit_private(
        _ROOT,
        _KEY_ID,
        "qwen.fallback-gate-state.v1",
        canonical_mapping_bytes(body),
    )
    return QwenFallbackGateStateReceiptV1.model_validate(
        body
        | {
            "request_id": request_id,
            "expires_at": state.expires_at,
            "state_commitment": commitment.model_dump(mode="json"),
        }
    )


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


def test_qwen_fallback_gate_uses_shared_sanitized_input_not_provider_wire_commitment() -> None:
    template = _template()
    draft = _draft(template)
    messages = tuple(
        SanitizedProviderMessage(role=role, content=content) for role, content in draft.messages
    )
    _, openai_body = build_openai_reasoning_wire_request(
        model="gpt-5.6-sol",
        messages=messages,
        allowed_tools=(),
        max_output_tokens=draft.max_output_tokens,
        store=draft.store,
        output_schema={"type": "object", "additionalProperties": False},
    )
    _, qwen_body = build_qwen_reasoning_wire_request(
        model="qwen3.7-plus",
        messages=messages,
        allowed_tools=(),
        max_output_tokens=draft.max_output_tokens,
        store=draft.store,
    )
    shared_sanitized = commit_private(
        _ROOT,
        _KEY_ID,
        "provider.sanitized-input.v1",
        canonical_mapping_bytes(
            {
                "allowed_tools": [],
                "messages": [message.model_dump(mode="json") for message in messages],
                "store": False,
            }
        ),
    )
    primary = replace(
        template,
        request_commitment=commit_private(
            _ROOT,
            _KEY_ID,
            "provider.request.cloud_reasoning",
            openai_body,
        ),
        input_bytes=len(openai_body),
        sanitized_input_commitment=shared_sanitized,
    )
    qwen = replace(
        template,
        provider="qwen",
        model="qwen3.7-plus",
        request_commitment=commit_private(
            _ROOT,
            _KEY_ID,
            "provider.request.cloud_reasoning",
            qwen_body,
        ),
        input_bytes=len(qwen_body),
        sanitized_input_commitment=shared_sanitized,
    )
    gate = QwenFallbackEvaluationGate(FakeClock(_NOW))

    decision = gate.require(
        draft=_draft(template),
        primary_template=primary,
        fallback_template=qwen,
        eligibility=_eligibility(template),
        state=_gate_state(),
    )

    assert decision.provider == "qwen"
    assert openai_body != qwen_body
    assert primary.request_commitment != qwen.request_commitment
    assert primary.sanitized_input_commitment == qwen.sanitized_input_commitment


def test_production_reasoning_template_factory_builds_provider_templates() -> None:
    from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory

    template = _template()
    draft = _draft(template)
    factory = ProductionReasoningTemplateFactory(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
    )

    primary = factory.reasoning(draft, provider="openai", model="gpt-5.6-sol")
    fallback = factory.reasoning(draft, provider="qwen", model="qwen3.7-plus")

    assert primary.provider == "openai"
    assert fallback.provider == "qwen"
    assert primary.request_id == fallback.request_id == draft.request_id
    assert primary.household_id == fallback.household_id == draft.household_id
    assert primary.consent_receipt_ids == fallback.consent_receipt_ids == draft.consent_receipt_ids
    assert primary.privacy_receipt_id == fallback.privacy_receipt_id == draft.redaction_receipt_id
    assert primary.maximum_sensitivity == fallback.maximum_sensitivity == Sensitivity.HOUSEHOLD
    assert (
        primary.usage_ceiling
        == fallback.usage_ceiling
        == LlmUsageUnits(
            category="llm",
            input_tokens=draft.max_input_units,
            output_tokens=draft.max_output_tokens,
        )
    )
    assert primary.sanitized_input_commitment == fallback.sanitized_input_commitment
    assert primary.request_commitment != fallback.request_commitment
    assert 0 < primary.input_bytes <= primary.max_input_bytes
    assert 0 < fallback.input_bytes <= fallback.max_input_bytes
    assert 0 < primary.input_units <= primary.max_input_units
    assert 0 < fallback.input_units <= fallback.max_input_units


def test_provider_independent_redaction_receipt_binds_both_production_templates() -> None:
    from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory

    receipt_id = uuid4()
    redactor = Redactor(
        root_key=_ROOT,
        key_id=_KEY_ID,
        receipt_id_factory=lambda: receipt_id,
    )
    redacted = redactor.sanitize(
        purpose="cloud_reasoning",
        session_label="session-1",
        system_text="Answer briefly",
        user_text="Synthetic public fallback question.",
        memory_texts=(),
    )
    _, openai_body = build_openai_reasoning_wire_request(
        model="gpt-5.6-sol",
        messages=redacted.provider_messages,
        allowed_tools=(),
        max_output_tokens=256,
        store=False,
        output_schema=AssistantTurn.model_json_schema(),
    )
    receipt = redactor.finalize(
        redacted,
        purpose="cloud_reasoning",
        canonical_provider_body=openai_body,
        policy_version="provider-redaction-v1",
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        output_binding="sanitized_reasoning_input",
    )
    request = ReasoningRequestDraft(
        request_id=uuid4(),
        household_id=uuid4(),
        subject_id=uuid4(),
        session_id=uuid4(),
        turn_id=uuid4(),
        messages=tuple((message.role, message.content) for message in redacted.provider_messages),
        allowed_tools=(),
        max_output_tokens=256,
        store=False,
        redaction_receipt_id=receipt.receipt_id,
        consent_receipt_ids=(uuid4(),),
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        month_key="2026-09",
        max_input_bytes=32_000,
        max_input_units=8_000,
        timeout_ms=10_000,
    )
    factory = ProductionReasoningTemplateFactory(
        commitment_root=_ROOT,
        key_id=_KEY_ID,
    )

    primary = factory.reasoning(request, provider="openai", model="gpt-5.6-sol")
    fallback = factory.reasoning(request, provider="qwen", model="qwen3.7-plus")

    assert receipt.output_commitment == primary.sanitized_input_commitment
    assert receipt.output_commitment == fallback.sanitized_input_commitment
    assert receipt.output_commitment != primary.request_commitment
    assert receipt.output_commitment != fallback.request_commitment


def test_provider_router_route_surface_omits_forgeable_gate_inputs() -> None:
    signature = inspect.signature(ProviderRouter.route)
    assert tuple(signature.parameters) == ("self", "draft")
    assert "eligibility" not in signature.parameters
    assert "gate_state" not in signature.parameters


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
            gate=QwenActivationGate(
                eligibility_store=_EligibilityStore(),
                state_store=_StateStore(),
                clock=clock,
            ),
            route_claims=_RouteClaims(),
            templates=_TemplateFactory(template),
            clock=clock,
        )

    router = ProviderRouter(
        attempt_runner=_NoopRunner(),
        primary_client=_GatewayClient(),
        fallback_client=_GatewayClient(),
        gate=QwenActivationGate(
            eligibility_store=_EligibilityStore(),
            state_store=_StateStore(),
            clock=clock,
        ),
        route_claims=_RouteClaims(),
        templates=_TemplateFactory(template),
        clock=clock,
    )
    with pytest.raises(TypeError, match="draft must be an exact ReasoningRequestDraft"):
        awaitable = router.route({"raw": "request"})  # type: ignore[arg-type]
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


@pytest.mark.asyncio
async def test_sql_fallback_eligibility_lookup_requires_signed_request_bound_receipt(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    template = _template()
    clock = FakeClock(_NOW)
    store = SqlQwenFallbackEligibilityStore(
        route_uow_factory,
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        clock=clock,
    )
    eligibility = _eligibility(template)

    await store.put_current_signed(eligibility)
    loaded = await store.require_current_signed(template.request_id)

    assert loaded == eligibility
    with pytest.raises(PermissionError, match="qwen_fallback_eligibility_not_current"):
        await store.require_current_signed(uuid4())

    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json=replace(value_json,?,?) WHERE key=?",
                    (
                        '"subject_profile":"adult"',
                        '"subject_profile":"guest"',
                        f"provider.qwen.fallback-eligibility.{template.request_id}",
                    ),
                ).rowcount
            )
        )
        await uow.commit()

    with pytest.raises(PermissionError, match="qwen_fallback_eligibility_not_current"):
        await store.require_current_signed(template.request_id)


@pytest.mark.asyncio
async def test_sql_qwen_gate_state_store_rejects_caller_built_state(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    template = _template()
    store = SqlQwenFallbackGateStateStore(
        route_uow_factory,
        commitment_root=_ROOT,
        key_id=_KEY_ID,
        clock=FakeClock(_NOW),
    )

    with pytest.raises(PermissionError, match="qwen_fallback_gate_state_not_derived"):
        await store.put_current_signed(template.request_id, _gate_state())


@pytest.mark.asyncio
async def test_legacy_signed_gate_state_receipt_cannot_enable_qwen(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    template = _template()
    clock = FakeClock(_NOW)
    state = _gate_state()
    legacy_receipt = _legacy_gate_state_receipt(template.request_id, state)
    timestamp = _NOW.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: (
                transaction.exec_driver_sql(
                    "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
                    "VALUES(?,?,1,?)",
                    (
                        f"provider.qwen.fallback-gate-state.{template.request_id}",
                        canonical_bytes(legacy_receipt).decode("utf-8"),
                        timestamp,
                    ),
                ).rowcount
            )
        )
        await uow.commit()
    gate = QwenActivationGate(
        eligibility_store=_StaticEligibilityStore(_eligibility(template)),
        state_store=SqlQwenFallbackGateStateStore(
            route_uow_factory,
            commitment_root=_ROOT,
            key_id=_KEY_ID,
            clock=clock,
        ),
        clock=clock,
    )

    with pytest.raises(PermissionError, match="qwen_fallback_gate_state_not_current"):
        await gate.require(
            draft=_draft(template),
            primary_template=template,
            fallback_template=_qwen_template(template),
        )


@pytest.mark.asyncio
async def test_sql_provider_route_claim_store_enforces_atomic_lifecycle(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    store = SqlProviderRouteClaimStore(route_uow_factory, FakeClock(_NOW))
    request_id = uuid4()
    fallback_template = _qwen_template(replace(_template(), request_id=request_id))

    primary = await store.claim_primary_once(request_id, "openai")
    assert primary is not None
    assert primary.provider == "openai"
    assert primary.state == "openai:claimed"
    assert await store.claim_primary_once(request_id, "openai") is None
    assert await store.complete_if_current(primary.id, "qwen") is False

    assert await store.mark_primary_proven_unsent(primary.id, "openai") is True
    assert await store.mark_primary_proven_unsent(primary.id, "openai") is False
    fallback = await store.transition_proven_unsent(
        primary.id,
        from_provider="openai",
        to_provider="qwen",
        fallback_template=fallback_template,
        expires_at=_NOW + timedelta(seconds=30),
    )
    assert fallback is not None
    assert fallback.id == primary.id
    assert fallback.provider == "qwen"
    assert fallback.state == "qwen:claimed"
    assert (
        await store.transition_proven_unsent(
            primary.id,
            from_provider="openai",
            to_provider="qwen",
            fallback_template=fallback_template,
            expires_at=_NOW + timedelta(seconds=30),
        )
        is None
    )
    assert await store.complete_if_current(primary.id, "openai") is False
    assert await store.complete_if_current(fallback.id, "qwen") is False
    async with route_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: (
                transaction.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json=json_set(value_json,'$.state',?),"
                    "version=version+1 WHERE json_extract(value_json,'$.generation_id')=?",
                    ("qwen:authorized", str(fallback.id)),
                ).rowcount
            )
        )
        await uow.commit()
    assert await store.complete_if_current(fallback.id, "qwen") is True
    assert await store.complete_if_current(fallback.id, "qwen") is False

    ambiguous = await store.claim_primary_once(uuid4(), "openai")
    assert ambiguous is not None
    await store.mark_ambiguous(ambiguous.id, "openai")
    assert await store.mark_primary_proven_unsent(ambiguous.id, "openai") is False
    assert (
        await store.transition_proven_unsent(
            ambiguous.id,
            from_provider="openai",
            to_provider="qwen",
            fallback_template=_qwen_template(_template()),
            expires_at=_NOW + timedelta(seconds=30),
        )
        is None
    )


@pytest.mark.asyncio
async def test_sql_provider_route_claim_store_resumes_only_proven_unsent_after_restart(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    request_id = uuid4()
    fallback_template = _qwen_template(replace(_template(), request_id=request_id))
    first = SqlProviderRouteClaimStore(route_uow_factory, FakeClock(_NOW))
    primary = await first.claim_primary_once(request_id, "openai")
    assert primary is not None
    assert await first.mark_primary_proven_unsent(primary.id, "openai") is True

    restarted = SqlProviderRouteClaimStore(route_uow_factory, FakeClock(_NOW))
    recovered = await restarted.begin_or_recover_primary(request_id, "openai")

    assert recovered is not None
    assert recovered.id == primary.id
    assert recovered.state == "openai:proven_unsent"
    fallback = await restarted.transition_proven_unsent(
        recovered.id,
        from_provider="openai",
        to_provider="qwen",
        fallback_template=fallback_template,
        expires_at=_NOW + timedelta(seconds=30),
    )
    assert fallback is not None
    assert fallback.state == "qwen:claimed"
    assert await restarted.complete_if_current(fallback.id, "qwen") is False


@pytest.mark.asyncio
async def test_sql_provider_route_claim_store_terminalizes_uncertain_restart_states(
    route_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    first = SqlProviderRouteClaimStore(route_uow_factory, FakeClock(_NOW))
    openai_request_id = uuid4()
    openai_claim = await first.claim_primary_once(openai_request_id, "openai")
    assert openai_claim is not None

    restarted = SqlProviderRouteClaimStore(route_uow_factory, FakeClock(_NOW))
    assert await restarted.begin_or_recover_primary(openai_request_id, "openai") is None
    assert await restarted.mark_primary_proven_unsent(openai_claim.id, "openai") is False

    qwen_request_id = uuid4()
    fallback_template = _qwen_template(replace(_template(), request_id=qwen_request_id))
    qwen_primary = await first.claim_primary_once(qwen_request_id, "openai")
    assert qwen_primary is not None
    assert await first.mark_primary_proven_unsent(qwen_primary.id, "openai") is True
    qwen_claim = await first.transition_proven_unsent(
        qwen_primary.id,
        from_provider="openai",
        to_provider="qwen",
        fallback_template=fallback_template,
        expires_at=_NOW + timedelta(seconds=30),
    )
    assert qwen_claim is not None

    restarted_again = SqlProviderRouteClaimStore(route_uow_factory, FakeClock(_NOW))
    assert await restarted_again.begin_or_recover_primary(qwen_request_id, "openai") is None
    assert await restarted_again.complete_if_current(qwen_claim.id, "qwen") is False


_CROSS_COMMITMENT_FIELDS = {
    "evaluation_report": (
        ("owner_activation", "evaluation_report_commitment"),
        ("evaluation", "report_commitment"),
    ),
    "endpoint_authority": (
        ("owner_activation", "endpoint_authority_commitment"),
        ("endpoint_authority", "authority_commitment"),
    ),
    "workspace_probe": (
        ("owner_activation", "workspace_probe_commitment"),
        ("workspace_probe", "receipt_commitment"),
    ),
    "pricing_schedule": (
        ("owner_activation", "pricing_schedule_commitment"),
        ("pricing", "schedule_commitment"),
    ),
    "fx_record": (
        ("owner_activation", "fx_record_commitment"),
        ("fx", "record_commitment"),
    ),
}


class _AuthoritativeGateSources:
    def __init__(
        self,
        expires_at: datetime,
        *,
        omit_cross_commitment: str | None = None,
    ) -> None:
        self.calls: list[tuple[str, UUID, datetime]] = []
        self.expires_at = expires_at
        self.commitments = _gate_commitments()
        self.omit_cross_commitment = omit_cross_commitment

    def _evidence(self, source: str, **attrs: object) -> SimpleNamespace:
        fields = _CROSS_COMMITMENT_FIELDS.get(self.omit_cross_commitment or "", ())
        for field_source, field_name in fields:
            if field_source == source:
                attrs.pop(field_name, None)
        return SimpleNamespace(**attrs)

    async def require_current_owner_passkey_activation(self, request_id: UUID, now: datetime):
        self.calls.append(("owner_passkey", request_id, now))
        return self._evidence("owner_passkey", expires_at=self.expires_at)

    async def require_current_owner_qwen_activation(self, request_id: UUID, now: datetime):
        self.calls.append(("owner_activation", request_id, now))
        return self._evidence(
            "owner_activation",
            expires_at=self.expires_at,
            evaluation_report_commitment=self.commitments["evaluation_report"],
            endpoint_authority_commitment=self.commitments["endpoint_authority"],
            workspace_probe_commitment=self.commitments["workspace_probe"],
            pricing_schedule_commitment=self.commitments["pricing_schedule"],
            fx_record_commitment=self.commitments["fx_record"],
        )

    async def require_current_evaluation_report(self, request_id: UUID, now: datetime):
        self.calls.append(("evaluation", request_id, now))
        return self._evidence(
            "evaluation",
            accepted=True,
            case_count=240,
            report_commitment=self.commitments["evaluation_report"],
            expires_at=self.expires_at,
        )

    async def require_current_endpoint_authority(self, request_id: UUID, now: datetime):
        self.calls.append(("endpoint_authority", request_id, now))
        return self._evidence(
            "endpoint_authority",
            runtime_model="qwen3.7-plus",
            resolved_model_snapshot="qwen3.7-plus-2026-05-26",
            authority_commitment=self.commitments["endpoint_authority"],
            expires_at=self.expires_at,
        )

    async def require_current_workspace_probe(self, request_id: UUID, now: datetime):
        self.calls.append(("workspace_probe", request_id, now))
        return self._evidence(
            "workspace_probe",
            receipt_commitment=self.commitments["workspace_probe"],
            expires_at=self.expires_at,
        )

    async def require_current_pricing(self, request_id: UUID, now: datetime):
        self.calls.append(("pricing", request_id, now))
        return self._evidence(
            "pricing",
            schedule_commitment=self.commitments["pricing_schedule"],
            expires_at=self.expires_at,
        )

    async def require_current_fx(self, request_id: UUID, now: datetime):
        self.calls.append(("fx", request_id, now))
        return self._evidence(
            "fx",
            record_commitment=self.commitments["fx_record"],
            expires_at=self.expires_at,
        )

    async def require_current_terms(self, request_id: UUID, now: datetime):
        self.calls.append(("terms", request_id, now))
        return SimpleNamespace(expires_at=self.expires_at)

    async def require_current_primary_health(self, request_id: UUID, now: datetime):
        self.calls.append(("health", request_id, now))
        return SimpleNamespace(primary_unavailable=True, expires_at=self.expires_at)


@pytest.mark.asyncio
async def test_derived_qwen_gate_state_store_reads_authoritative_sources_not_booleans() -> None:
    template = _template()
    sources = _AuthoritativeGateSources(_NOW + timedelta(minutes=5))
    store = DerivedQwenFallbackGateStateStore(sources, clock=FakeClock(_NOW))

    state = await store.require_current_signed(template.request_id)

    assert not hasattr(store, "put_current_signed")
    assert state == _gate_state(expires_at=_NOW + timedelta(minutes=5))
    assert sources.calls == [
        ("owner_passkey", template.request_id, _NOW),
        ("owner_activation", template.request_id, _NOW),
        ("evaluation", template.request_id, _NOW),
        ("endpoint_authority", template.request_id, _NOW),
        ("workspace_probe", template.request_id, _NOW),
        ("pricing", template.request_id, _NOW),
        ("fx", template.request_id, _NOW),
        ("terms", template.request_id, _NOW),
        ("health", template.request_id, _NOW),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("missing_pair", tuple(_CROSS_COMMITMENT_FIELDS))
async def test_derived_qwen_gate_state_store_rejects_missing_mandatory_cross_commitments(
    missing_pair: str,
) -> None:
    template = _template()
    sources = _AuthoritativeGateSources(
        _NOW + timedelta(minutes=5),
        omit_cross_commitment=missing_pair,
    )
    store = DerivedQwenFallbackGateStateStore(sources, clock=FakeClock(_NOW))

    with pytest.raises(PermissionError, match="qwen_fallback_gate_state_not_current"):
        await store.require_current_signed(template.request_id)
