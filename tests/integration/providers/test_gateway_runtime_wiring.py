from __future__ import annotations

import inspect
import shutil
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes
from tuntun_contracts.budget import BudgetReservationRequest, LlmUsageUnits
from tuntun_contracts.provider import (
    RouteAuthorization,
    RouteAuthorizationRequest,
    RouteConsumption,
)
from tuntun_core.services.privacy.route_receipts import (
    PrivacyReceiptBindingV1,
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptRepository,
)
from tuntun_core.services.providers.gateway import ProviderNotSentError, ProviderUsageObservation
from tuntun_core.services.providers.review import SqlcipherCurrentProviderReviews
from tuntun_core.services.providers.route_authorization import (
    RouteAuthorizationEnvelopeV1,
    RouteAuthorizationService,
    SqlRoutePrerequisites,
)
from tuntun_core.services.providers.route_verifier import authorization_from_request
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.provider_routes import PrerequisitesFake
from tests.identity_support import StaticTask1IdentityKeyProvider, task1_test_identity_keys

pytest_plugins = ("tests.fixtures.provider_egress",)

PROJECT_ROOT = Path(__file__).parents[3]


class _UnusedRouteAuthorizer:
    async def authorize(self, request):
        raise AssertionError(f"unexpected authorization: {request!r}")

    async def consume(self, authorization_id, consumption) -> None:
        raise AssertionError((authorization_id, consumption))


class _TimerActionProviderRegistry:
    def __init__(self) -> None:
        self.providers: list[object] = []

    def register_local(self, provider: object) -> None:
        self.providers.append(provider)


class _UnusedActionReceipts:
    def executed(self, proposal, *, provider_name: str):
        raise AssertionError((proposal, provider_name))


class _UnusedTimerPromptPlayer:
    def require_prompt(self, prompt_id: str) -> None:
        if prompt_id != "timer_due":
            raise ValueError("offline prompt asset unknown")

    async def play(self, prompt_id: str, turn_id: object) -> object:
        raise AssertionError((prompt_id, turn_id))


_GUEST_DISCLOSURE_VERSION = "c11-route-disclosure-v1"


def _commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="route-hmac-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )


def _reasoning_template():
    from tuntun_core.services.providers.attempts import AttemptTemplate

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
        month_key="2026-08",
        category="llm",
        usage_ceiling=LlmUsageUnits(category="llm", input_tokens=8_000, output_tokens=1_024),
        sanitized_input_commitment=_commitment(),
    )


def _qwen_template(template):
    return replace(
        template,
        provider="qwen",
        model="qwen3.7-plus",
        qwen_fallback_claim_id=uuid4(),
    )


def _reasoning_draft(template):
    from tuntun_core.services.providers.fallback import ReasoningRequestDraft

    return ReasoningRequestDraft(
        request_id=template.request_id,
        messages=(("user", "Synthetic public fallback question."),),
        allowed_tools=(),
        max_output_tokens=256,
        store=False,
        redaction_receipt_id=uuid4(),
        timeout_ms=10_000,
    )


def _qwen_eligibility(template, route_clock):
    from tuntun_core.services.providers.evaluation_gate import QwenFallbackEligibility

    return QwenFallbackEligibility(
        request_id=template.request_id,
        household_id=template.household_id,
        subject_id=template.subject_id,
        subject_profile="adult",
        intent_kind="read_only",
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        contains_raw_household_history=False,
        contains_memory=False,
        contains_identity_or_biometrics=False,
        contains_live_mirrored_conversation=False,
        allowed_tool_names=(),
        policy_version="phase1-qwen-fallback-v1",
        expires_at=route_clock.now() + timedelta(minutes=5),
    )


async def _qwen_reservation_count(async_uow_factory) -> int:
    async with async_uow_factory() as uow:
        count = await uow.run_sync(
            lambda transaction: transaction.exec_driver_sql(
                "SELECT count(*) FROM budget_reservations WHERE provider='qwen'",
            ).scalar_one()
        )
        await uow.rollback()
    return int(count)


def _build_test_production_container(
    *,
    async_uow_factory,
    route_clock,
    catalog,
    runtime_provider_identities,
    budget_evidence,
    tmp_path: Path,
):
    from tuntun_core.bootstrap.container import ProductionContainer

    state_root = tmp_path / f"production-state-{uuid4()}"
    state_root.mkdir(mode=0o700)
    state_root.chmod(0o700)
    defaults_path = tmp_path / f"provider-defaults-{uuid4()}.yaml"
    shutil.copyfile(PROJECT_ROOT / "config/providers/default.yaml", defaults_path)
    defaults_path.chmod(0o600)
    return ProductionContainer.build(
        configured_state_root=state_root,
        reachy=object(),
        sqlcipher_uow_factory=async_uow_factory,
        timer_prompt_player=_UnusedTimerPromptPlayer(),
        task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
        clock=route_clock,
        price_catalog=catalog,
        runtime_provider_identities=runtime_provider_identities,
        budget_evidence=budget_evidence,
        provider_defaults_path=defaults_path,
    )


def _production_privacy_route_receipts(production) -> PrivacyRouteReceiptRepository:
    authorizer = production.core.route_authorizer
    assert type(authorizer) is RouteAuthorizationService
    prerequisites = authorizer._prerequisites
    assert type(prerequisites) is SqlRoutePrerequisites
    receipts = prerequisites._privacy_receipts
    assert type(receipts) is PrivacyRouteReceiptRepository
    return receipts


async def _issue_guest_consent(
    production,
    async_uow_factory,
    route_clock,
    *,
    household_id: UUID,
    session_id: UUID,
    purpose: str,
) -> UUID:
    task1_identity = production.task1_identity
    assert task1_identity is not None
    now = route_clock.now()
    device_id = uuid4()
    presentation_receipt_id = uuid4()
    timestamp = utc_storage(now)

    def seed_guest_scope(transaction) -> None:
        transaction.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"household", "Asia/Singapore", timestamp),
        )
        transaction.exec_driver_sql(
            "INSERT INTO devices("
            "id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at) VALUES(?,?,?,?,?,?,0,?)",
            (
                str(device_id),
                str(household_id),
                "reachy",
                f"fingerprint-{device_id}",
                b"public-key",
                "reachy-signing-v1",
                timestamp,
            ),
        )
        transaction.exec_driver_sql(
            "INSERT INTO sessions("
            "id,household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at) VALUES(?,?,?,?,?,?,?)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                None,
                timestamp,
                timestamp,
            ),
        )
        transaction.exec_driver_sql(
            "INSERT INTO event_receipts("
            "id,household_id,device_id,event_type,correlation_id,device_sequence,"
            "payload_hmac_key_id,payload_hmac_b64,decision,occurred_at"
            ") VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                str(presentation_receipt_id),
                str(household_id),
                str(device_id),
                f"guest_disclosure_presentation:{purpose}:{_GUEST_DISCLOSURE_VERSION}",
                str(session_id),
                1,
                "guest-disclosure-test-v1",
                "A" * 43 + "=",
                "accepted",
                timestamp,
            ),
        )

    async with async_uow_factory() as uow:
        await uow.run_sync(seed_guest_scope)
        await uow.commit()

    challenge = await task1_identity.identity_services.guest_consents.issue_challenge(
        household_id,
        session_id,
        purpose,
        _GUEST_DISCLOSURE_VERSION,
        presentation_receipt_id,
        now,
    )
    receipt = await task1_identity.identity_services.guest_consents.accept_challenge(
        challenge.id,
        "yes",
        now,
    )
    return receipt.id


async def _guest_route_request(
    production,
    async_uow_factory,
    route_clock,
) -> RouteAuthorizationRequest:
    household_id = uuid4()
    session_id = uuid4()
    turn_id = uuid4()
    receipt_id = await _issue_guest_consent(
        production,
        async_uow_factory,
        route_clock,
        household_id=household_id,
        session_id=session_id,
        purpose="cloud_reasoning",
    )
    return RouteAuthorizationRequest(
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=household_id,
        subject_id=None,
        session_id=session_id,
        turn_id=turn_id,
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=_commitment(),
        max_input_bytes=128,
        max_input_units=8,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(receipt_id,),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
    )


def _privacy_route_draft(
    request: RouteAuthorizationRequest,
    route_clock,
    *,
    bound: RouteAuthorizationRequest | None = None,
) -> PrivacyRouteReceiptDraft:
    evidence = request if bound is None else bound
    return PrivacyRouteReceiptDraft(
        receipt_id=request.privacy_receipt_id,
        request_id=evidence.request_id,
        attempt_id=evidence.attempt_id,
        purpose=evidence.purpose,
        budget_category="llm",
        household_id=evidence.household_id,
        subject_id=evidence.subject_id,
        session_id=evidence.session_id,
        turn_id=evidence.turn_id,
        correlation_id=evidence.request_id,
        identity_mode="guest_session",
        identity_confidence_band="guest",
        language_mode="en",
        removed_categories=("session_label",),
        maximum_outbound_sensitivity=evidence.maximum_sensitivity.value,
        provider=evidence.provider,
        model=evidence.model,
        request_commitment=evidence.request_commitment,
        max_input_bytes=evidence.max_input_bytes,
        max_input_units=evidence.max_input_units,
        prompt_bundle_sha256="a" * 64,
        policy_version="c11-production-privacy-v1",
        model_manifest_sha256="b" * 64,
        store=False,
        memory_item_count=0,
        memory_item_types=(),
        consent_receipt_ids=evidence.consent_receipt_ids,
        redaction_receipt_id=None,
        budget_reservation_id=evidence.budget_reservation_id,
        outcome="authorized",
        retention_actions=("provider_store_false", "local_commitments_only"),
        expires_at=route_clock.now() + timedelta(minutes=5),
    )


async def _persist_route_authorization(
    async_uow_factory,
    route_clock,
    route: RouteAuthorization,
) -> None:
    envelope = RouteAuthorizationEnvelopeV1(
        route=route,
        subject_authority_generation=None,
    )
    now = utc_storage(route_clock.now())

    def seed_route(transaction) -> None:
        changed = transaction.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (
                f"route.authorization.{route.authorization_id}",
                canonical_bytes(envelope).decode("utf-8"),
                now,
            ),
        ).rowcount
        if changed != 1:
            raise AssertionError("route authorization fixture insert failed")

    async with async_uow_factory() as uow:
        await uow.run_sync(seed_route)
        await uow.commit()


async def _prepare_privacy_receipt_state(
    production,
    async_uow_factory,
    route_clock,
    request: RouteAuthorizationRequest,
    state: str,
) -> None:
    now = route_clock.now()
    if state == "missing":
        return
    if state == "legacy_only":
        legacy = PrivacyReceiptBindingV1(
            schema_version="tuntun.privacy-receipt-binding.v1",
            receipt_id=request.privacy_receipt_id,
            turn_id=request.turn_id,
            active=True,
            expires_at=now + timedelta(minutes=5),
        )

        def seed_legacy(transaction) -> None:
            transaction.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (
                    f"privacy.receipt.{request.privacy_receipt_id}",
                    canonical_bytes(legacy).decode("utf-8"),
                    utc_storage(now),
                ),
            )

        async with async_uow_factory() as uow:
            await uow.run_sync(seed_legacy)
            await uow.commit()
        return

    receipts = _production_privacy_route_receipts(production)
    if state == "cross_request":
        await receipts.record_once(
            _privacy_route_draft(
                request,
                route_clock,
                bound=request.model_copy(update={"request_id": uuid4(), "attempt_id": uuid4()}),
            )
        )
        return
    if state == "tampered_full":
        await receipts.record_once(_privacy_route_draft(request, route_clock))

        def tamper_full(transaction) -> None:
            changed = transaction.exec_driver_sql(
                "UPDATE runtime_settings SET value_json=replace(value_json,?,?) WHERE key=?",
                (
                    '"model":"gpt-5.6-sol"',
                    '"model":"gpt-5.4-mini"',
                    f"privacy.route_receipt.{request.privacy_receipt_id}",
                ),
            ).rowcount
            if changed != 1:
                raise AssertionError("privacy route receipt tamper failed")

        async with async_uow_factory() as uow:
            await uow.run_sync(tamper_full)
            await uow.commit()
        return
    raise AssertionError(f"unknown receipt state: {state}")


async def _provider_call_count(async_uow_factory, route: RouteAuthorization) -> int:
    async with async_uow_factory() as uow:
        count = await uow.run_sync(
            lambda transaction: transaction.exec_driver_sql(
                "SELECT count(*) FROM provider_calls WHERE attempt_id=?",
                (str(route.attempt_id),),
            ).scalar_one()
        )
        await uow.rollback()
    return int(count)


def _provider_defaults_document(
    *,
    soft_limit: int,
    hard_limit: int,
    expiry_seconds: int,
    qwen_enabled: bool = False,
):
    from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1

    return ProviderDefaultsDocumentV1.model_validate(
        {
            "schema_version": "tuntun.provider-defaults.v1",
            "budget": {
                "timezone": "Asia/Singapore",
                "soft_limit_micros_sgd": soft_limit,
                "hard_limit_micros_sgd": hard_limit,
                "reservation_expiry_seconds": expiry_seconds,
            },
            "providers": {
                "openai": {
                    "sdk_retries": 0,
                    "telemetry_enabled": False,
                    "dedicated_project_required": True,
                    "provider_hard_limit": {
                        "currency": "USD",
                        "interval": "provider_month",
                        "maximum_threshold_micros_usd": 100_000_000,
                        "enforcement_status": "enforcing",
                        "runtime_admin_key_forbidden": True,
                    },
                },
                "qwen": {
                    "enabled": qwen_enabled,
                    "live_shadow": False,
                    "region": "ap-southeast-1",
                    "endpoint_authority_receipt_id": None,
                    "sdk_retries": 0,
                    "runtime_models": ["qwen3.7-plus"],
                    "benchmark_only_models": ["qwen3.7-max"],
                    "maximum_sensitivity": "household",
                },
            },
        },
        strict=True,
    )


def test_production_composition_requires_explicit_provider_defaults_contract() -> None:
    from tuntun_core.bootstrap.container import CoreContainer, ProductionContainer

    core_signature = inspect.signature(CoreContainer)
    assert "provider_defaults" in core_signature.parameters
    assert "hard_limit" not in core_signature.parameters
    assert "soft_limit" not in core_signature.parameters

    build_signature = inspect.signature(ProductionContainer.build)
    provider_defaults_path = build_signature.parameters["provider_defaults_path"]
    assert provider_defaults_path.default is inspect.Parameter.empty
    assert "hard_limit" not in build_signature.parameters
    assert "soft_limit" not in build_signature.parameters
    assert "route_authorizer" not in build_signature.parameters


def test_production_build_rejects_bypass_route_authorizer(
    async_uow_factory,
    route_clock,
    catalog,
    runtime_provider_identities,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.bootstrap.container import ProductionContainer

    state_root = tmp_path / "production-state"
    state_root.mkdir(mode=0o700)
    state_root.chmod(0o700)
    defaults_path = tmp_path / "provider-defaults.yaml"
    shutil.copyfile(PROJECT_ROOT / "config/providers/default.yaml", defaults_path)
    defaults_path.chmod(0o600)

    with pytest.raises(TypeError, match="route_authorizer"):
        ProductionContainer.build(
            configured_state_root=state_root,
            reachy=object(),
            sqlcipher_uow_factory=async_uow_factory,
            timer_prompt_player=_UnusedTimerPromptPlayer(),
            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
            clock=route_clock,
            route_authorizer=_UnusedRouteAuthorizer(),
            price_catalog=catalog,
            runtime_provider_identities=runtime_provider_identities,
            budget_evidence=budget_evidence,
            provider_defaults_path=defaults_path,
        )


def test_runtime_gateway_uses_exact_budget_evidence_services(
    production_core_container,
) -> None:
    core_container = production_core_container
    assert not hasattr(core_container, "build_provider_gateway")
    assert core_container.provider_gateway.calls is core_container.provider_call_repository
    assert core_container.provider_gateway._evidence is core_container.budget_evidence
    assert core_container.provider_call_repository._evidence is core_container.budget_evidence
    assert core_container.provider_gateway._budget is core_container.budget_guard


def test_core_container_rejects_bypass_route_authorizer(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    from tuntun_core.bootstrap.container import CoreContainer

    with pytest.raises(TypeError, match="production route authorization service required"):
        CoreContainer(
            sqlcipher_uow_factory=async_uow_factory,
            clock=route_clock,
            route_authorizer=_UnusedRouteAuthorizer(),
            price_catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            provider_defaults=_provider_defaults_document(
                soft_limit=5,
                hard_limit=10,
                expiry_seconds=45,
            ),
        )


def test_production_container_constructs_sqlcipher_provider_review_gate(
    production_container,
) -> None:
    assert type(production_container.core.budget_guard._reviews) is SqlcipherCurrentProviderReviews


def test_production_container_constructs_exact_sql_route_receipt_gate(
    production_container,
) -> None:
    keys = task1_test_identity_keys()
    authorizer = production_container.core.route_authorizer
    assert type(authorizer) is RouteAuthorizationService
    assert production_container.core.provider_gateway._authorizations is authorizer
    prerequisites = authorizer._prerequisites
    assert type(prerequisites) is SqlRoutePrerequisites
    privacy_receipts = prerequisites._privacy_receipts
    assert type(privacy_receipts) is PrivacyRouteReceiptRepository
    assert privacy_receipts._receipt_hmac_root == keys.receipt.root_key
    assert privacy_receipts._receipt_hmac_key_id == keys.receipt.key_id


def test_provider_defaults_accept_explicit_enabled_qwen_runtime_config() -> None:
    defaults = _provider_defaults_document(
        soft_limit=5,
        hard_limit=10,
        expiry_seconds=45,
        qwen_enabled=True,
    )

    assert defaults.providers.qwen is not None
    assert defaults.providers.qwen.enabled is True


@pytest.mark.asyncio
async def test_default_production_composes_qwen_runtime_but_denies_before_qwen_reservation(
    async_uow_factory,
    route_clock,
    catalog,
    runtime_provider_identities,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.services.providers.evaluation_gate import (
        DerivedQwenFallbackGateStateStore,
        QwenActivationGate,
    )
    from tuntun_core.services.providers.fallback import SqlProviderRouteClaimStore
    from tuntun_core.services.providers.qwen_activation import SqlQwenActivationStore
    from tuntun_core.services.providers.qwen_evaluation_evidence import (
        SqlQwenEvaluationEvidenceStore,
    )
    from tuntun_core.services.providers.router import ProviderRouter

    production = _build_test_production_container(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        runtime_provider_identities=runtime_provider_identities,
        budget_evidence=budget_evidence,
        tmp_path=tmp_path,
    )
    try:
        runtime = production.core.qwen_fallback
        template = _reasoning_template()
        await runtime.eligibility_store.put_current_signed(
            _qwen_eligibility(template, route_clock),
        )

        with pytest.raises(PermissionError, match="qwen_fallback_gate_state_not_current"):
            await runtime.gate.require(
                draft=_reasoning_draft(template),
                primary_template=template,
                fallback_template=_qwen_template(template),
            )

        assert runtime.enabled is False
        assert type(runtime.route_claims) is SqlProviderRouteClaimStore
        assert type(runtime.activation_store) is SqlQwenActivationStore
        assert type(runtime.evaluation_evidence_store) is SqlQwenEvaluationEvidenceStore
        assert type(runtime.gate_state_store) is DerivedQwenFallbackGateStateStore
        assert type(runtime.gate) is QwenActivationGate
        assert type(runtime.router) is ProviderRouter
        prerequisites = production.core.route_authorizer._prerequisites
        assert prerequisites._qwen_activation_store is runtime.activation_store
        assert await _qwen_reservation_count(async_uow_factory) == 0
    finally:
        production.core_process_lease.release_after_shutdown()


def test_enabled_production_composes_executable_gateway_backed_qwen_router(
    monkeypatch: pytest.MonkeyPatch,
    async_uow_factory,
    route_clock,
    catalog,
    runtime_provider_identities,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
    from tuntun_core.adapters.qwen.client import QwenClient
    from tuntun_core.bootstrap import container as container_module
    from tuntun_core.services.providers.evaluation_gate import (
        DerivedQwenFallbackGateStateStore,
        QwenActivationGate,
    )
    from tuntun_core.services.providers.fallback import SqlProviderRouteClaimStore
    from tuntun_core.services.providers.qwen_activation import SqlQwenActivationStore
    from tuntun_core.services.providers.qwen_evaluation_evidence import (
        SqlQwenEvaluationEvidenceStore,
    )
    from tuntun_core.services.providers.router import ProviderRouter

    defaults_path = tmp_path / "provider-defaults.yaml"
    enabled_defaults = _provider_defaults_document(
        soft_limit=5,
        hard_limit=10,
        expiry_seconds=45,
        qwen_enabled=True,
    )
    secrets = InMemorySecretProvider()
    service, account = SECRET_IDS["openai"]
    secrets.set(service, account, b"sk-proj-a")
    service, account = SECRET_IDS["qwen"]
    secrets.set(service, account, b"sk-qwen-fixture")

    monkeypatch.setattr(
        container_module,
        "load_provider_defaults",
        lambda path: enabled_defaults,
    )
    state_root = tmp_path / "production-state-enabled"
    state_root.mkdir(mode=0o700)
    state_root.chmod(0o700)

    production = container_module.ProductionContainer.build(
        configured_state_root=state_root,
        reachy=object(),
        sqlcipher_uow_factory=async_uow_factory,
        timer_prompt_player=_UnusedTimerPromptPlayer(),
        task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
        clock=route_clock,
        price_catalog=catalog,
        runtime_provider_identities=runtime_provider_identities,
        budget_evidence=budget_evidence,
        provider_defaults_path=defaults_path,
        provider_secret_provider=secrets,
    )
    try:
        runtime = production.core.qwen_fallback
        assert runtime.enabled is True
        assert type(runtime.route_claims) is SqlProviderRouteClaimStore
        assert type(runtime.activation_store) is SqlQwenActivationStore
        assert type(runtime.evaluation_evidence_store) is SqlQwenEvaluationEvidenceStore
        assert type(runtime.gate_state_store) is DerivedQwenFallbackGateStateStore
        assert type(runtime.gate) is QwenActivationGate
        assert type(runtime.router) is ProviderRouter
        assert runtime.primary_client.gateway_boundary == "ProviderGateway"
        assert runtime.fallback_client.gateway_boundary == "ProviderGateway"
        assert runtime.qwen_client_type is QwenClient
        prerequisites = production.core.route_authorizer._prerequisites
        assert prerequisites._qwen_activation_store is runtime.activation_store
    finally:
        production.core_process_lease.release_after_shutdown()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "receipt_state",
    ("missing", "legacy_only", "tampered_full", "cross_request"),
)
async def test_production_provider_gateway_rejects_invalid_privacy_route_receipts_before_network(
    async_uow_factory,
    route_clock,
    catalog,
    runtime_provider_identities,
    budget_evidence,
    tmp_path,
    receipt_state: str,
) -> None:
    production = _build_test_production_container(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        runtime_provider_identities=runtime_provider_identities,
        budget_evidence=budget_evidence,
        tmp_path=tmp_path,
    )
    try:
        request = await _guest_route_request(production, async_uow_factory, route_clock)
        route = authorization_from_request(
            request,
            authorization_id=uuid4(),
            expires_at=route_clock.now() + timedelta(seconds=30),
        )
        consumption = RouteConsumption(
            request_id=route.request_id,
            attempt_id=route.attempt_id,
            purpose=route.purpose,
            household_id=route.household_id,
            subject_id=route.subject_id,
            session_id=route.session_id,
            turn_id=route.turn_id,
            provider=route.provider,
            model=route.model,
            request_commitment=route.request_commitment,
            input_bytes=route.max_input_bytes,
            input_units=route.max_input_units,
            consumed_at=route_clock.now(),
        )
        await _persist_route_authorization(async_uow_factory, route_clock, route)
        await _prepare_privacy_receipt_state(
            production,
            async_uow_factory,
            route_clock,
            request,
            receipt_state,
        )
        network_calls: list[str] = []

        async def invoke_network() -> str:
            network_calls.append("called")
            return "ok"

        async def observe_usage(_result: str) -> ProviderUsageObservation:
            raise AssertionError("provider usage observation must not run")

        with pytest.raises(ProviderNotSentError) as failure:
            await production.core.provider_gateway.send(
                route,
                consumption,
                None,
                invoke_network,
                observe_usage,
            )

        assert failure.value.evidence_code == "consume_failed_before_network"
        assert type(failure.value.cause) is PermissionError
        assert str(failure.value.cause) == "route_invalidated:privacy"
        assert network_calls == []
        assert await _provider_call_count(async_uow_factory, route) == 0
    finally:
        production.core_process_lease.release_after_shutdown()


@pytest.mark.asyncio
async def test_core_container_uses_provider_defaults_for_budget_limits_and_expiry(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    provider_route_request,
) -> None:
    from tuntun_core.bootstrap.container import CoreContainer

    provider_defaults = _provider_defaults_document(
        soft_limit=5,
        hard_limit=10,
        expiry_seconds=45,
    )
    container = CoreContainer(
        sqlcipher_uow_factory=async_uow_factory,
        clock=route_clock,
        route_authorizer=RouteAuthorizationService(
            async_uow_factory,
            PrerequisitesFake(provider_route_request),
            route_clock,
        ),
        price_catalog=catalog,
        provider_reviews=provider_reviews,
        budget_evidence=budget_evidence,
        provider_defaults=provider_defaults,
    )
    household_id, turn_id = uuid4(), uuid4()

    first = await container.budget_guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=uuid4(),
            attempt_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            category="llm",
            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=0),
            month_key="2026-08",
        )
    )
    second = await container.budget_guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=uuid4(),
            attempt_id=uuid4(),
            provider="openai",
            model="gpt-5.6-sol",
            category="llm",
            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=0),
            month_key="2026-08",
        )
    )

    assert first.expires_at == route_clock.now() + timedelta(seconds=45)
    assert (first.amount_micros_sgd, first.outcome, second.outcome) == (
        6,
        "allow_soft_warning",
        "deny_hard_limit",
    )


def test_production_container_build_loads_explicit_provider_defaults_path(
    monkeypatch: pytest.MonkeyPatch,
    async_uow_factory,
    route_clock,
    catalog,
    runtime_provider_identities,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.bootstrap import container as container_module

    defaults_path = tmp_path / "provider-defaults.yaml"
    loaded_defaults = _provider_defaults_document(
        soft_limit=5,
        hard_limit=10,
        expiry_seconds=45,
    )
    calls: list[Path] = []

    def fake_load_provider_defaults(path: Path):
        calls.append(path)
        return loaded_defaults

    monkeypatch.setattr(
        container_module,
        "load_provider_defaults",
        fake_load_provider_defaults,
    )
    state_root = tmp_path / "production-state"
    state_root.mkdir(mode=0o700)
    state_root.chmod(0o700)

    production = container_module.ProductionContainer.build(
        configured_state_root=state_root,
        reachy=object(),
        sqlcipher_uow_factory=async_uow_factory,
        timer_prompt_player=_UnusedTimerPromptPlayer(),
        task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
        clock=route_clock,
        price_catalog=catalog,
        runtime_provider_identities=runtime_provider_identities,
        budget_evidence=budget_evidence,
        provider_defaults_path=defaults_path,
    )
    try:
        assert calls == [defaults_path]
        assert production.core.budget_guard._hard_limit == 10
        assert production.core.budget_guard._soft_limit == 5
        assert production.core.budget_guard._reservation_expiry == timedelta(seconds=45)
    finally:
        production.core_process_lease.release_after_shutdown()


@pytest.mark.asyncio
async def test_static_provider_defaults_do_not_satisfy_missing_provider_review(
    async_uow_factory,
    route_clock,
    catalog,
    runtime_provider_identities,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.bootstrap.container import ProductionContainer

    state_root = tmp_path / "production-state"
    state_root.mkdir(mode=0o700)
    state_root.chmod(0o700)
    defaults_path = tmp_path / "provider-defaults.yaml"
    shutil.copyfile(PROJECT_ROOT / "config/providers/default.yaml", defaults_path)
    defaults_path.chmod(0o600)
    production = ProductionContainer.build(
        configured_state_root=state_root,
        reachy=object(),
        sqlcipher_uow_factory=async_uow_factory,
        timer_prompt_player=_UnusedTimerPromptPlayer(),
        task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
        clock=route_clock,
        price_catalog=catalog,
        runtime_provider_identities=runtime_provider_identities,
        budget_evidence=budget_evidence,
        provider_defaults_path=defaults_path,
    )
    try:
        with pytest.raises(PermissionError, match="provider_review_not_current"):
            await production.core.budget_guard.reserve(
                BudgetReservationRequest(
                    household_id=uuid4(),
                    turn_id=uuid4(),
                    request_id=uuid4(),
                    attempt_id=uuid4(),
                    provider="openai",
                    model="gpt-5.6-sol",
                    category="llm",
                    usage_ceiling=LlmUsageUnits(category="llm", input_tokens=1, output_tokens=0),
                    month_key="2026-08",
                )
            )
    finally:
        production.core_process_lease.release_after_shutdown()
