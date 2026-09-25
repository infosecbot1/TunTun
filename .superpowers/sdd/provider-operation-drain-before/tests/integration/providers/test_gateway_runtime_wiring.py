from __future__ import annotations

import inspect
import shutil
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes
from tuntun_contracts.budget import BudgetReservationRequest, LlmUsageUnits
from tuntun_contracts.provider import (
    ProviderResponse,
    RedactionReceipt,
    RouteAuthorization,
    RouteAuthorizationRequest,
    RouteConsumption,
)
from tuntun_core.services.privacy.component_reconciliation import ACK_NAMES
from tuntun_core.services.privacy.route_receipts import (
    PrivacyReceiptBindingV1,
    PrivacyRouteReceiptDraft,
    PrivacyRouteReceiptRepository,
)
from tuntun_core.services.providers.gateway import ProviderNotSentError, ProviderUsageObservation
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.review import SqlcipherCurrentProviderReviews
from tuntun_core.services.providers.route_authorization import (
    QwenRouteActivationBindingV1,
    RouteAuthorizationEnvelopeV1,
    RouteAuthorizationService,
    SqlRoutePrerequisites,
    _consume_qwen_fallback_claim_in_transaction,
)
from tuntun_core.services.providers.route_verifier import authorization_from_request
from tuntun_core.services.storage_time import utc_storage
from tuntun_testing.fake_providers import RecordingBudget, RecordingRouteAuthorizer
from tuntun_testing.openai_runtime_identity import (
    install_test_openai_runtime_identity,
    installed_test_production_openai_runtime_identity,
)

from tests.fixtures.provider_routes import PrerequisitesFake
from tests.identity_support import StaticTask1IdentityKeyProvider, task1_test_identity_keys

pytest_plugins = ("tests.fixtures.provider_egress",)

PROJECT_ROOT = Path(__file__).parents[3]


def _application_paths(tmp_path: Path, name: str) -> object:
    from tuntun_core.config.paths import ApplicationPaths

    return ApplicationPaths.create(tmp_path / name)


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


class _CountingSecretProvider:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], bytes] = {}
        self.gets: list[tuple[str, str]] = []

    def get(self, service: str, account: str) -> bytes:
        self.gets.append((service, account))
        return self.values[(service, account)]

    def set(self, service: str, account: str, value: bytes) -> None:
        self.values[(service, account)] = value

    def delete(self, service: str, account: str) -> None:
        self.values.pop((service, account), None)

    def exists(self, service: str, account: str) -> bool:
        return (service, account) in self.values


class _UnusedTimerPromptPlayer:
    def require_prompt(self, prompt_id: str) -> None:
        if prompt_id != "timer_due":
            raise ValueError("offline prompt asset unknown")

    async def play(self, prompt_id: str, turn_id: object) -> object:
        raise AssertionError((prompt_id, turn_id))


class _UnusedPrivacyPort:
    """Synthetic lifecycle ports: these route-only tests never start the worker."""

    async def acknowledge_privacy_component(self, *_args, **_kwargs):
        raise AssertionError("privacy component work is outside route fixture")

    async def reconcile_open_once(self, *_args, **_kwargs):
        raise AssertionError("privacy reconciliation is outside route fixture")

    async def reconcile_all_open_once(self, *_args, **_kwargs):
        raise AssertionError("global reconciliation is outside route fixture")

    async def append_privacy_once(self, *_args, **_kwargs):
        raise AssertionError("privacy audit is outside route fixture")

    async def append_global_privacy_recovery_once(self, *_args, **_kwargs):
        raise AssertionError("global privacy audit is outside route fixture")


_GUEST_DISCLOSURE_VERSION = "phase1-disclosure-v1"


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


def _qwen_activation_binding(route_clock) -> QwenRouteActivationBindingV1:
    expires_at = route_clock.now() + timedelta(minutes=5)
    return QwenRouteActivationBindingV1(
        schema_version="tuntun.qwen-route-activation.v1",
        owner_activation_commitment=_commitment(),
        evaluation_report_commitment=_commitment(),
        endpoint_authority_commitment=_commitment(),
        pricing_schedule_commitment=_commitment(),
        workspace_probe_receipt_id=uuid4(),
        workspace_probe_generation=1,
        workspace_probe_commitment=_commitment(),
        workspace_probe_expires_at=expires_at,
        owner_passkey_receipt_id=uuid4(),
        workspace_id="llm-owner",
        region="ap-southeast-1",
        base_url="https://llm-owner.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
        resolved_model_snapshot="qwen3.7-plus-2026-05-26",
        endpoint_review_version=1,
        endpoint_source_sha256="a" * 64,
        terms_review_version=1,
        terms_reviewed_at=route_clock.now() - timedelta(hours=1),
        evaluation_prompt_version="qwen-eval-prompt-v1",
        evaluation_prompt_sha256="b" * 64,
        pricing_version="qwen3.7-plus-sg-2026-09-05",
        price_source_url="https://www.alibabacloud.com/help/en/model-studio/model-pricing",
        price_source_sha256="c" * 64,
        fx_version="owner-signed-current-fx-2026-09-05",
        fx_micros_sgd_per_usd=1_500_000,
        fx_source="owner_signed_bank_rate",
        fx_source_sha256="d" * 64,
        fx_record_commitment=_commitment(),
        terms_source_sha256="e" * 64,
        expires_at=expires_at,
    )


class _RuntimeActivationStore:
    def __init__(self, binding: QwenRouteActivationBindingV1, *, fail_after: int | None = None):
        self.binding = binding
        self.fail_after = fail_after
        self.binding_checks = 0
        self.owner_passkey_checks = 0

    def require_current_owner_passkey_activation_in_transaction(
        self,
        transaction,
        *,
        model: str,
        purpose: str,
        now,
    ):
        del transaction, now
        if model != "qwen3.7-plus" or purpose != "cloud_reasoning":
            raise PermissionError("qwen_owner_passkey_activation_not_current")
        self.owner_passkey_checks += 1
        return type("_OwnerPasskeyEvidence", (), {"expires_at": self.binding.expires_at})()

    def require_current_in_transaction(
        self,
        transaction,
        *,
        model: str,
        purpose: str,
        expected: QwenRouteActivationBindingV1 | None,
        now,
    ) -> QwenRouteActivationBindingV1:
        del transaction, now
        if model != "qwen3.7-plus" or purpose != "cloud_reasoning":
            raise PermissionError("qwen_activation_material_not_current")
        self.binding_checks += 1
        if self.fail_after is not None and self.binding_checks > self.fail_after:
            raise PermissionError("qwen_activation_material_not_current")
        if expected is not None and expected != self.binding:
            raise PermissionError("qwen_activation_material_not_current")
        return self.binding


class _NeverSentOpenAIClient:
    gateway_boundary = "ProviderGateway"

    def __init__(self, *_args, **_kwargs) -> None:
        self.requests = []

    async def complete(self, request):
        from tuntun_core.services.providers.attempts import TransientProviderError

        self.requests.append(request)
        raise TransientProviderError(503, "never_sent", "openai_synthetic_never_sent")


class _SuccessfulQwenClient:
    gateway_boundary = "ProviderGateway"

    def __init__(self, *_args, **_kwargs) -> None:
        self.requests = []

    async def complete(self, request):
        self.requests.append(request)
        return ProviderResponse(
            request_id=request.request_id,
            text=AssistantTurn(
                answer_text="Qwen fallback executed through the production router.",
                answer_language="en",
                memory_proposals=(),
                action_proposals=(),
                uncertainty_micros=0,
            ).model_dump_json(),
            language="en",
            provider_usage_receipt_id=uuid4(),
        )


class _RecordingBudget(RecordingBudget):
    def __init__(self, clock) -> None:
        super().__init__(clock)
        self.reservation_requests: list[BudgetReservationRequest] = []

    async def reserve(self, request: BudgetReservationRequest):
        self.reservation_requests.append(request)
        return await super().reserve(request)


class _ClaimConsumingRouteAuthorizer(RecordingRouteAuthorizer):
    def __init__(self, clock, uow_factory) -> None:
        super().__init__(clock)
        self._uow_factory = uow_factory

    async def authorize(self, request: RouteAuthorizationRequest) -> RouteAuthorization:
        route = await super().authorize(request)
        if route.provider != "qwen":
            return route
        async with self._uow_factory() as uow:
            await uow.run_sync(
                lambda transaction: _consume_qwen_fallback_claim_in_transaction(
                    transaction,
                    route,
                    self.clock.now(),
                )
            )
            await uow.commit()
        return route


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
    budget_evidence,
    tmp_path: Path,
    privacy_enabled: bool = False,
):
    from tuntun_core.bootstrap import container as container_module

    application_paths = _application_paths(tmp_path, f"production-state-{uuid4()}")
    defaults_path = tmp_path / f"provider-defaults-{uuid4()}.yaml"
    shutil.copyfile(PROJECT_ROOT / "config/providers/default.yaml", defaults_path)
    defaults_path.chmod(0o600)
    with installed_test_production_openai_runtime_identity(
        container_module,
        application_paths,
    ):
        return container_module.ProductionContainer.build(
            reachy=object(),
            sqlcipher_uow_factory=async_uow_factory,
            timer_prompt_player=_UnusedTimerPromptPlayer(),
            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
            clock=route_clock,
            price_catalog=catalog,
            budget_evidence=budget_evidence,
            provider_defaults_path=defaults_path,
            privacy_post_response_enabled=privacy_enabled,
            privacy_component_ports=(
                {name: _UnusedPrivacyPort() for name in ACK_NAMES} if privacy_enabled else None
            ),
            privacy_transport_reconciler=_UnusedPrivacyPort() if privacy_enabled else None,
            privacy_budget_reconciler=_UnusedPrivacyPort() if privacy_enabled else None,
            privacy_audit_appender=_UnusedPrivacyPort() if privacy_enabled else None,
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
            "signing_key_id,last_sequence,paired_at) VALUES(?,?,?,?,?,?,1,?)",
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


async def _native_privacy_guest_request(production, async_uow_factory, route_clock):
    from tests.integration.providers.test_route_authorization_once import _openai_review

    privacy = production.privacy_post_response
    assert privacy is not None
    authority = privacy.authority
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    request = await _guest_route_request(production, async_uow_factory, route_clock)
    review = _openai_review(route_clock.now())
    async with async_uow_factory() as uow:
        await uow.run_sync(
            lambda transaction: (
                transaction.exec_driver_sql(
                    "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
                    "VALUES('provider.review.openai',?,1,?)",
                    (canonical_bytes(review).decode("utf-8"), utc_storage(route_clock.now())),
                ).rowcount
            )
        )
        await uow.commit()
    reservation = await production.core.budget_guard.reserve(
        BudgetReservationRequest(
            household_id=request.household_id,
            turn_id=request.turn_id,
            request_id=request.request_id,
            attempt_id=request.attempt_id,
            provider=request.provider,
            model=request.model,
            category="llm",
            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=8, output_tokens=2),
            month_key="2026-08",
        )
    )
    assert reservation.outcome in {"allow", "allow_soft_warning"}
    request = request.model_copy(update={"budget_reservation_id": reservation.reservation_id})
    redaction = RedactionReceipt(
        receipt_id=uuid4(),
        purpose="cloud_reasoning",
        input_commitment=request.request_commitment,
        output_commitment=request.request_commitment,
        removed_categories=(),
        removed_count=0,
        policy_version="synthetic-native-privacy-v1",
        maximum_sensitivity=request.maximum_sensitivity,
    )
    await production.core.redaction_receipt_repository.record(redaction)
    await _production_privacy_route_receipts(production).record_once(
        replace(
            _privacy_route_draft(request, route_clock), redaction_receipt_id=redaction.receipt_id
        )
    )
    return request, redaction.receipt_id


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
    assert "provider_secret_provider" not in core_signature.parameters
    assert "allow_test_provider_secret_provider" not in core_signature.parameters
    assert "runtime_provider_identities" not in core_signature.parameters

    container_signature = inspect.signature(ProductionContainer)
    assert "provider_secret_provider" not in container_signature.parameters
    assert "runtime_provider_identities" not in container_signature.parameters
    assert "owner_provider_budget_read_sources" not in container_signature.parameters

    build_signature = inspect.signature(ProductionContainer.build)
    provider_defaults_path = build_signature.parameters["provider_defaults_path"]
    assert provider_defaults_path.default is inspect.Parameter.empty
    assert "hard_limit" not in build_signature.parameters
    assert "soft_limit" not in build_signature.parameters
    assert "route_authorizer" not in build_signature.parameters
    assert "configured_state_root" not in build_signature.parameters
    assert "application_paths" not in build_signature.parameters
    assert "provider_secret_provider" not in build_signature.parameters
    assert "allow_test_provider_secret_provider" not in build_signature.parameters
    assert "runtime_provider_identities" not in build_signature.parameters
    assert "owner_provider_budget_read_sources" not in build_signature.parameters
    assert "test_runtime_provider_identities" not in build_signature.parameters
    assert "allow_test_runtime_provider_identity_reader" not in build_signature.parameters
    assert "build_for_tests" not in vars(ProductionContainer)
    assert "_build_for_tests" not in vars(ProductionContainer)

    rejected_production_overrides = {
        "configured_state_root": object(),
        "application_paths": object(),
        "provider_secret_provider": object(),
        "runtime_provider_identities": object(),
        "test_runtime_provider_identities": object(),
        "allow_test_runtime_provider_identity_reader": True,
    }
    for name, value in rejected_production_overrides.items():
        with pytest.raises(TypeError, match=name):
            ProductionContainer.build(**{name: value})  # type: ignore[arg-type]


def test_owner_provider_budget_read_sources_are_unavailable_before_real_build() -> None:
    from tuntun_core.bootstrap.container import ProductionContainer

    unbuilt = object.__new__(ProductionContainer)
    unbuilt._owner_provider_budget_read_sources = None

    with pytest.raises(
        RuntimeError,
        match="production_owner_provider_budget_read_sources_not_configured",
    ):
        unbuilt.require_owner_provider_budget_read_sources()


def test_production_controlled_search_owns_openai_runtime_identity_and_client() -> None:
    from tuntun_core.bootstrap.container import ProductionContainer

    parameters = inspect.signature(ProductionContainer.compose_controlled_search).parameters

    assert "runtime_provider_identities" not in parameters
    assert "openai_client" not in parameters


def test_production_live_voice_client_uses_container_owned_runtime_identity(
    async_uow_factory,
    route_clock,
    catalog,
    budget_evidence,
    tmp_path,
    monkeypatch,
) -> None:
    from tuntun_core.bootstrap import container as container_module

    production = _build_test_production_container(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
        tmp_path=tmp_path,
    )
    expected_client = object()
    calls: list[tuple[object, object]] = []

    def build_client(secrets: object, runtime_identities: object) -> object:
        calls.append((secrets, runtime_identities))
        return expected_client

    monkeypatch.setattr(
        container_module,
        "build_openai_client_from_runtime_identity",
        build_client,
    )

    assert production.build_openai_live_voice_client() is expected_client
    assert calls == [
        (
            production._provider_secret_provider,
            production._runtime_provider_identities,
        )
    ]


def test_enabled_runtime_requires_identity_before_openai_api_secret_read(
    route_uow_factory,
    route_clock,
    budget_evidence,
) -> None:
    from tuntun_core.adapters.keychain.provider import SECRET_IDS
    from tuntun_core.bootstrap import container as container_module

    secrets = _CountingSecretProvider()
    for name, value in {"openai": b"sk-proj-a", "qwen": b"sk-qwen-fixture"}.items():
        service, account = SECRET_IDS[name]
        secrets.set(service, account, value)

    with pytest.raises(RuntimeError, match="production_runtime_provider_identity_required"):
        container_module._build_production_qwen_fallback_runtime(
            sqlcipher_uow_factory=route_uow_factory,
            clock=route_clock,
            route_authorizer=_ClaimConsumingRouteAuthorizer(route_clock, route_uow_factory),
            budget_guard=_RecordingBudget(route_clock),
            budget_evidence=budget_evidence,
            provider_gateway=object(),
            provider_defaults=_provider_defaults_document(
                soft_limit=5,
                hard_limit=10,
                expiry_seconds=45,
                qwen_enabled=True,
            ),
            activation_store=_RuntimeActivationStore(_qwen_activation_binding(route_clock)),
            provider_secret_provider=secrets,
            commitment_root=b"r" * 32,
            commitment_key_id="route-hmac-v1",
            allow_test_provider_secret_provider=True,
        )

    assert secrets.gets == []


def test_enabled_runtime_rejects_test_identity_reader_without_attestation_before_secret_read(
    route_uow_factory,
    route_clock,
    runtime_provider_identities,
    budget_evidence,
) -> None:
    from tuntun_core.adapters.keychain.provider import SECRET_IDS
    from tuntun_core.bootstrap import container as container_module

    secrets = _CountingSecretProvider()
    for name, value in {"openai": b"sk-proj-a", "qwen": b"sk-qwen-fixture"}.items():
        service, account = SECRET_IDS[name]
        secrets.set(service, account, value)

    with pytest.raises(
        RuntimeError,
        match="production_runtime_provider_identity_reader_exact_type",
    ):
        container_module._build_production_qwen_fallback_runtime(
            sqlcipher_uow_factory=route_uow_factory,
            clock=route_clock,
            route_authorizer=_ClaimConsumingRouteAuthorizer(route_clock, route_uow_factory),
            budget_guard=_RecordingBudget(route_clock),
            budget_evidence=budget_evidence,
            provider_gateway=object(),
            provider_defaults=_provider_defaults_document(
                soft_limit=5,
                hard_limit=10,
                expiry_seconds=45,
                qwen_enabled=True,
            ),
            activation_store=_RuntimeActivationStore(_qwen_activation_binding(route_clock)),
            provider_secret_provider=secrets,
            runtime_provider_identities=runtime_provider_identities,
            commitment_root=b"r" * 32,
            commitment_key_id="route-hmac-v1",
            allow_test_provider_secret_provider=True,
        )

    assert secrets.gets == []


def test_enabled_runtime_defers_openai_credential_read_until_route_admission(
    route_uow_factory,
    route_clock,
    catalog,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.bootstrap import container as container_module
    from tuntun_core.services.providers.qwen_activation import SqlQwenActivationStore

    secrets = _CountingSecretProvider()
    identity = install_test_openai_runtime_identity(
        _application_paths(tmp_path, "deferred-openai-runtime"),
        secret_provider=secrets,
    )
    secrets.gets.clear()

    runtime = container_module._build_production_qwen_fallback_runtime(
        sqlcipher_uow_factory=route_uow_factory,
        clock=route_clock,
        route_authorizer=_ClaimConsumingRouteAuthorizer(route_clock, route_uow_factory),
        budget_guard=_RecordingBudget(route_clock),
        budget_evidence=budget_evidence,
        provider_gateway=object(),
        provider_defaults=_provider_defaults_document(
            soft_limit=5,
            hard_limit=10,
            expiry_seconds=45,
            qwen_enabled=True,
        ),
        activation_store=SqlQwenActivationStore(
            commitment_root=b"r" * 32,
            key_id="route-hmac-v1",
            catalog=catalog,
        ),
        provider_secret_provider=secrets,
        runtime_provider_identities=identity.reader,
        commitment_root=b"r" * 32,
        commitment_key_id="route-hmac-v1",
        allow_test_provider_secret_provider=True,
    )

    assert runtime.primary_client.gateway_boundary == "ProviderGateway"
    assert secrets.gets == []


def test_production_build_rejects_bypass_route_authorizer(
    async_uow_factory,
    route_clock,
    catalog,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.bootstrap.container import ProductionContainer

    defaults_path = tmp_path / "provider-defaults.yaml"
    shutil.copyfile(PROJECT_ROOT / "config/providers/default.yaml", defaults_path)
    defaults_path.chmod(0o600)

    with pytest.raises(TypeError, match="route_authorizer"):
        ProductionContainer.build(
            reachy=object(),
            sqlcipher_uow_factory=async_uow_factory,
            timer_prompt_player=_UnusedTimerPromptPlayer(),
            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
            clock=route_clock,
            route_authorizer=_UnusedRouteAuthorizer(),
            price_catalog=catalog,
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
    assert production_container.privacy_post_response is None
    assert authorizer._privacy_authority is None
    assert production_container.core.provider_gateway._authorizations is authorizer
    prerequisites = authorizer._prerequisites
    assert type(prerequisites) is SqlRoutePrerequisites
    privacy_receipts = prerequisites._privacy_receipts
    assert type(privacy_receipts) is PrivacyRouteReceiptRepository
    assert production_container.core.privacy_route_receipt_repository is privacy_receipts
    assert privacy_receipts._receipt_hmac_root == keys.receipt.root_key
    assert privacy_receipts._receipt_hmac_key_id == keys.receipt.key_id


def test_core_container_rejects_distinct_privacy_route_receipt_repository(
    production_container,
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    from tuntun_core.bootstrap.container import CoreContainer

    keys = task1_test_identity_keys()
    distinct = PrivacyRouteReceiptRepository(
        async_uow_factory,
        clock=route_clock,
        receipt_hmac_root=keys.receipt.root_key,
        receipt_hmac_key_id=keys.receipt.key_id,
    )

    with pytest.raises(
        TypeError,
        match="production privacy route receipt repository mismatch",
    ):
        CoreContainer(
            sqlcipher_uow_factory=async_uow_factory,
            clock=route_clock,
            route_authorizer=production_container.core.route_authorizer,
            price_catalog=catalog,
            provider_reviews=provider_reviews,
            budget_evidence=budget_evidence,
            provider_defaults=_provider_defaults_document(
                soft_limit=5,
                hard_limit=10,
                expiry_seconds=45,
            ),
            privacy_route_receipt_repository=distinct,
        )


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
    application_paths = _application_paths(tmp_path, "production-state-enabled")

    with installed_test_production_openai_runtime_identity(
        container_module,
        application_paths,
    ):
        production = container_module.ProductionContainer.build(
            reachy=object(),
            sqlcipher_uow_factory=async_uow_factory,
            timer_prompt_player=_UnusedTimerPromptPlayer(),
            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
            clock=route_clock,
            price_catalog=catalog,
            budget_evidence=budget_evidence,
            provider_defaults_path=defaults_path,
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


def test_enabled_production_rejects_in_memory_secret_provider_without_test_attestation(
    monkeypatch: pytest.MonkeyPatch,
    async_uow_factory,
    route_clock,
    catalog,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
    from tuntun_core.bootstrap import container as container_module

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
    monkeypatch.setattr(container_module, "load_provider_defaults", lambda path: enabled_defaults)
    production = None
    try:
        with pytest.raises(TypeError, match="provider_secret_provider"):
            production = container_module.ProductionContainer.build(
                reachy=object(),
                sqlcipher_uow_factory=async_uow_factory,
                timer_prompt_player=_UnusedTimerPromptPlayer(),
                task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
                clock=route_clock,
                price_catalog=catalog,
                budget_evidence=budget_evidence,
                provider_defaults_path=tmp_path / "provider-defaults.yaml",
                provider_secret_provider=secrets,
            )
    finally:
        if production is not None:
            production.core_process_lease.release_after_shutdown()


@pytest.mark.asyncio
async def test_enabled_runtime_router_executes_qwen_fallback_after_primary_never_sent(
    monkeypatch: pytest.MonkeyPatch,
    route_uow_factory,
    route_clock,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
    from tuntun_core.bootstrap import container as container_module

    primary = _NeverSentOpenAIClient()
    fallback = _SuccessfulQwenClient()
    monkeypatch.setattr(container_module, "OpenAISol", lambda *_args, **_kwargs: primary)
    monkeypatch.setattr(
        container_module,
        "_ProductionQwenReasoningClient",
        lambda *_args, **_kwargs: fallback,
    )
    secrets = InMemorySecretProvider()
    for name, value in {"openai": b"sk-proj-a", "qwen": b"sk-qwen-fixture"}.items():
        service, account = SECRET_IDS[name]
        secrets.set(service, account, value)
    identity = install_test_openai_runtime_identity(
        _application_paths(tmp_path, "qwen-runtime"),
        secret_provider=secrets,
    )
    template = _reasoning_template()
    draft = _reasoning_draft(template)
    activation_store = _RuntimeActivationStore(_qwen_activation_binding(route_clock))
    budget = _RecordingBudget(route_clock)
    runtime = container_module._build_production_qwen_fallback_runtime(
        sqlcipher_uow_factory=route_uow_factory,
        clock=route_clock,
        route_authorizer=_ClaimConsumingRouteAuthorizer(route_clock, route_uow_factory),
        budget_guard=budget,
        budget_evidence=budget_evidence,
        provider_gateway=object(),
        provider_defaults=_provider_defaults_document(
            soft_limit=5,
            hard_limit=10,
            expiry_seconds=45,
            qwen_enabled=True,
        ),
        activation_store=activation_store,
        provider_secret_provider=secrets,
        runtime_provider_identities=identity.reader,
        commitment_root=b"r" * 32,
        commitment_key_id="route-hmac-v1",
        allow_test_provider_secret_provider=True,
    )
    await runtime.eligibility_store.put_current_signed(_qwen_eligibility(template, route_clock))

    turn = await runtime.router.route(draft)

    assert turn.answer_text == "Qwen fallback executed through the production router."
    assert [request.provider for request in budget.reservation_requests] == [
        "openai",
        "openai",
        "qwen",
    ]
    assert len(primary.requests) == 2
    assert len(fallback.requests) == 1
    assert fallback.requests[0].provider.value == "qwen"
    assert activation_store.owner_passkey_checks == 1
    assert activation_store.binding_checks >= 8


@pytest.mark.asyncio
async def test_enabled_runtime_router_rechecks_qwen_activation_before_reservation(
    monkeypatch: pytest.MonkeyPatch,
    route_uow_factory,
    route_clock,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
    from tuntun_core.bootstrap import container as container_module

    primary = _NeverSentOpenAIClient()
    fallback = _SuccessfulQwenClient()
    monkeypatch.setattr(container_module, "OpenAISol", lambda *_args, **_kwargs: primary)
    monkeypatch.setattr(
        container_module,
        "_ProductionQwenReasoningClient",
        lambda *_args, **_kwargs: fallback,
    )
    secrets = InMemorySecretProvider()
    for name, value in {"openai": b"sk-proj-a", "qwen": b"sk-qwen-fixture"}.items():
        service, account = SECRET_IDS[name]
        secrets.set(service, account, value)
    identity = install_test_openai_runtime_identity(
        _application_paths(tmp_path, "qwen-runtime-recheck"),
        secret_provider=secrets,
    )
    template = _reasoning_template()
    activation_store = _RuntimeActivationStore(_qwen_activation_binding(route_clock), fail_after=7)
    budget = _RecordingBudget(route_clock)
    runtime = container_module._build_production_qwen_fallback_runtime(
        sqlcipher_uow_factory=route_uow_factory,
        clock=route_clock,
        route_authorizer=_ClaimConsumingRouteAuthorizer(route_clock, route_uow_factory),
        budget_guard=budget,
        budget_evidence=budget_evidence,
        provider_gateway=object(),
        provider_defaults=_provider_defaults_document(
            soft_limit=5,
            hard_limit=10,
            expiry_seconds=45,
            qwen_enabled=True,
        ),
        activation_store=activation_store,
        provider_secret_provider=secrets,
        runtime_provider_identities=identity.reader,
        commitment_root=b"r" * 32,
        commitment_key_id="route-hmac-v1",
        allow_test_provider_secret_provider=True,
    )
    await runtime.eligibility_store.put_current_signed(_qwen_eligibility(template, route_clock))

    with pytest.raises(PermissionError, match="qwen_activation_material_not_current"):
        await runtime.router.route(_reasoning_draft(template))

    assert [request.provider for request in budget.reservation_requests] == ["openai", "openai"]
    assert len(fallback.requests) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "receipt_state",
    ("missing", "legacy_only", "tampered_full", "cross_request"),
)
async def test_production_provider_gateway_rejects_invalid_privacy_route_receipts_before_network(
    async_uow_factory,
    route_clock,
    catalog,
    budget_evidence,
    tmp_path,
    receipt_state: str,
) -> None:
    production = _build_test_production_container(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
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
async def test_native_privacy_closure_blocks_production_route_issuance(
    async_uow_factory, route_clock, catalog, budget_evidence, tmp_path
) -> None:
    production = _build_test_production_container(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
        tmp_path=tmp_path,
        privacy_enabled=True,
    )
    try:
        request, _redaction_id = await _native_privacy_guest_request(
            production, async_uow_factory, route_clock
        )
        production.privacy_post_response.authority.close_and_capture()
        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
            await production.core.route_authorizer.authorize(request)
        assert (
            production.core.route_authorizer._privacy_authority
            is production.privacy_post_response.authority
        )
        async with async_uow_factory() as uow:
            issued = await uow.run_sync(
                lambda transaction: transaction.exec_driver_sql(
                    "SELECT count(*) FROM idempotency_receipts "
                    "WHERE operation='provider.route.authorize' AND idempotency_key=?",
                    (str(request.attempt_id),),
                ).scalar_one()
            )
            await uow.rollback()
        assert issued == 0
    finally:
        production.core_process_lease.release_after_shutdown()


@pytest.mark.asyncio
@pytest.mark.parametrize("streaming", (False, True))
@pytest.mark.parametrize(
    ("close_at", "reopen"),
    [("open", False)]
    + [
        (point, reopen)
        for point in ("before_consume", "accounting", "network_start")
        for reopen in (False, True)
    ],
)
async def test_native_privacy_production_gateway_fences_dispatch(
    async_uow_factory,
    route_clock,
    catalog,
    budget_evidence,
    tmp_path,
    monkeypatch,
    streaming,
    close_at,
    reopen,
) -> None:
    production = _build_test_production_container(
        async_uow_factory=async_uow_factory,
        route_clock=route_clock,
        catalog=catalog,
        budget_evidence=budget_evidence,
        tmp_path=tmp_path,
        privacy_enabled=True,
    )
    try:
        request, redaction_id = await _native_privacy_guest_request(
            production, async_uow_factory, route_clock
        )
        route = await production.core.route_authorizer.authorize(request)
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
        authority = production.privacy_post_response.authority
        transition_count = 0

        def close_privacy():
            nonlocal transition_count
            transition_count += 1
            authority.close_and_capture()
            if reopen:
                authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())

        gateway = production.core.provider_gateway
        if close_at == "before_consume":
            close_privacy()
        elif close_at == "accounting":
            original = production.core.budget_guard.require_accounting_context

            async def accounting_then_close(*args):
                result = await original(*args)
                close_privacy()
                return result

            monkeypatch.setattr(
                production.core.budget_guard, "require_accounting_context", accounting_then_close
            )
        elif close_at == "network_start":
            original = gateway.calls.mark_network_invocation_starting

            async def mark_then_close(*args):
                result = await original(*args)
                close_privacy()
                return result

            monkeypatch.setattr(gateway.calls, "mark_network_invocation_starting", mark_then_close)

        network_calls = []
        observations = []

        async def invoke():
            network_calls.append("send")
            return "ok"

        @asynccontextmanager
        async def open_response():
            network_calls.append("stream")
            yield "ok"

        async def observe(result):
            observations.append(result)
            return ProviderUsageObservation(
                LlmUsageUnits(category="llm", input_tokens=1, output_tokens=1),
                "synthetic-native-privacy-response",
            )

        async def dispatch():
            if streaming:
                async with gateway.open_stream(
                    route, consumption, redaction_id, open_response, observe
                ) as lease:
                    assert lease.response == "ok"
                    return await lease.finalize()
            result = await gateway.send(route, consumption, redaction_id, invoke, observe)
            assert result.value == "ok"
            return result.provider_usage_receipt_id

        if close_at == "open":
            assert await dispatch() is not None
            assert network_calls == ["stream" if streaming else "send"]
            assert observations == ["ok"]
            assert transition_count == 0
        else:
            exception = ProviderNotSentError if close_at == "before_consume" else PermissionError
            with pytest.raises(exception) as failure:
                await dispatch()
            cause = (
                failure.value.cause
                if isinstance(failure.value, ProviderNotSentError)
                else failure.value
            )
            assert str(cause) == "route_invalidated:privacy"
            assert network_calls == []
            assert observations == []
            assert transition_count == 1
        async with async_uow_factory() as uow:
            rows = await uow.run_sync(
                lambda transaction: tuple(
                    tuple(row)
                    for row in transaction.exec_driver_sql(
                        "SELECT outcome,transport_phase FROM provider_calls WHERE attempt_id=?",
                        (str(route.attempt_id),),
                    ).fetchall()
                )
            )
            await uow.rollback()
        expected = (
            ()
            if close_at == "before_consume"
            else (("succeeded" if close_at == "open" else "ambiguous", "finished"),)
        )
        assert rows == expected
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
    application_paths = _application_paths(tmp_path, "production-state")

    with installed_test_production_openai_runtime_identity(
        container_module,
        application_paths,
    ):
        production = container_module.ProductionContainer.build(
            reachy=object(),
            sqlcipher_uow_factory=async_uow_factory,
            timer_prompt_player=_UnusedTimerPromptPlayer(),
            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
            clock=route_clock,
            price_catalog=catalog,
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


def test_production_container_owns_exact_provider_budget_read_sources(
    monkeypatch: pytest.MonkeyPatch,
    async_uow_factory,
    route_clock,
    catalog,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.adapters.openai.runtime_identity import (
        _FixedPathKeychainRuntimeProviderIdentityReader,
    )
    from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
        SqlCloudActivationEvidenceStore,
    )
    from tuntun_core.bootstrap import container as container_module
    from tuntun_core.services.providers.tts_activation import (
        ProductionCloudSttActivationEvidenceVerifier,
        ProductionCloudTtsActivationEvidenceVerifier,
    )

    defaults_path = tmp_path / "provider-defaults.yaml"
    loaded_defaults = _provider_defaults_document(
        soft_limit=5,
        hard_limit=10,
        expiry_seconds=45,
    )
    monkeypatch.setattr(
        container_module,
        "load_provider_defaults",
        lambda path: loaded_defaults if path == defaults_path else None,
    )
    application_paths = _application_paths(tmp_path, "production-owner-read-state")

    with installed_test_production_openai_runtime_identity(
        container_module,
        application_paths,
    ):
        production = container_module.ProductionContainer.build(
            reachy=object(),
            sqlcipher_uow_factory=async_uow_factory,
            timer_prompt_player=_UnusedTimerPromptPlayer(),
            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
            clock=route_clock,
            price_catalog=catalog,
            budget_evidence=budget_evidence,
            provider_defaults_path=defaults_path,
        )
    try:
        sources = production.require_owner_provider_budget_read_sources()
        activation = sources.activation_evidence
        task1_keys = task1_test_identity_keys()

        assert sources.provider_defaults is loaded_defaults
        assert sources.price_catalog is catalog
        assert sources.runtime_identities is production._runtime_provider_identities
        assert type(sources.runtime_identities) is _FixedPathKeychainRuntimeProviderIdentityReader
        assert type(activation) is SqlCloudActivationEvidenceStore
        assert type(activation._stt_verifier) is ProductionCloudSttActivationEvidenceVerifier
        assert type(activation._tts_verifier) is ProductionCloudTtsActivationEvidenceVerifier
        assert activation._stt_verifier._root == task1_keys.receipt.root_key
        assert activation._stt_verifier._key_id == task1_keys.receipt.key_id
        assert activation._tts_verifier._root == task1_keys.receipt.root_key
        assert activation._tts_verifier._key_id == task1_keys.receipt.key_id
    finally:
        production.core_process_lease.release_after_shutdown()


@pytest.mark.asyncio
async def test_static_provider_defaults_do_not_satisfy_missing_provider_review(
    async_uow_factory,
    route_clock,
    catalog,
    budget_evidence,
    tmp_path,
) -> None:
    from tuntun_core.bootstrap.container import ProductionContainer

    application_paths = _application_paths(tmp_path, "production-state")
    defaults_path = tmp_path / "provider-defaults.yaml"
    shutil.copyfile(PROJECT_ROOT / "config/providers/default.yaml", defaults_path)
    defaults_path.chmod(0o600)
    from tuntun_core.bootstrap import container as container_module

    with installed_test_production_openai_runtime_identity(
        container_module,
        application_paths,
    ):
        production = ProductionContainer.build(
            reachy=object(),
            sqlcipher_uow_factory=async_uow_factory,
            timer_prompt_player=_UnusedTimerPromptPlayer(),
            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
            clock=route_clock,
            price_catalog=catalog,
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
