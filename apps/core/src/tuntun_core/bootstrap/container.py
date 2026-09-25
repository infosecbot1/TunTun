from __future__ import annotations

import asyncio
import inspect
import json
from collections.abc import Awaitable, Callable, Coroutine, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Literal, Protocol, cast
from uuid import UUID, uuid4

from fastapi import FastAPI, Response
from fastapi.routing import APIRoute
from platformdirs import user_data_path
from sqlalchemy import Engine
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes, parse_contract_json
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.identity import IdentityDecision, IdentityStatus, PersonaProjection
from tuntun_contracts.ports import ClockPort
from tuntun_contracts.provider import ProviderResponse, SanitizedProviderRequest
from tuntun_contracts.qwen import QWEN_MODEL
from tuntun_contracts.search import (
    SanitizedSearchRequest,
    SearchAnswer,
    SearchFirstPassResult,
    SearchRouteAuthorization,
)
from tuntun_core.adapters.keychain.macos import MacOSKeychainSecretProvider
from tuntun_core.adapters.keychain.provider import SecretProvider
from tuntun_core.adapters.openai.client import build_openai_client_from_runtime_identity
from tuntun_core.adapters.openai.runtime_identity import (
    _FixedPathKeychainRuntimeProviderIdentityReader,
    production_openai_runtime_provider_identities,
)
from tuntun_core.adapters.openai.sol import OpenAISol
from tuntun_core.adapters.qwen.client import (
    KeychainQwenCredentialProvider,
    QwenClient,
    build_qwen_client,
)
from tuntun_core.adapters.reachy.authenticated_control import AuthenticatedControlClient
from tuntun_core.adapters.reachy.current_session import (
    CoreDisconnectSafetyFacade,
    CurrentReachySessionChannel,
)
from tuntun_core.adapters.reachy.gateway import ReachyGateway
from tuntun_core.adapters.reachy.production_ptt import ReachyLivePttSafetyAuthority
from tuntun_core.adapters.reachy.sequence_store import PersistentSequenceStore
from tuntun_core.adapters.reachy.session import CoreReachySession, ReachyTransportSupervisorState
from tuntun_core.adapters.reachy.signed_event_ingress import ProductionReachySignedEventIngress
from tuntun_core.adapters.reachy.stop_input import ReachySignedStopInputPort
from tuntun_core.adapters.reachy.wss_server import (
    DeviceRegistry as ReachyDeviceRegistry,
)
from tuntun_core.adapters.reachy.wss_server import (
    DuplexState as ReachyDuplexState,
)
from tuntun_core.adapters.reachy.wss_server import (
    Endpoint as ReachyEndpoint,
)
from tuntun_core.adapters.reachy.wss_server import (
    Handler as ReachyHandler,
)
from tuntun_core.adapters.reachy.wss_server import (
    PairingKeys as ReachyPairingKeys,
)
from tuntun_core.adapters.reachy.wss_server import (
    ReachyWssServer,
)
from tuntun_core.adapters.reachy.wss_server import (
    SessionFactory as ReachySessionFactory,
)
from tuntun_core.adapters.reachy.wss_server import (
    TimeIssuer as ReachyTimeIssuer,
)
from tuntun_core.adapters.sqlcipher.action_repositories import (
    SqlEnrollmentActionOwnershipBoundary,
)
from tuntun_core.adapters.sqlcipher.approval_action_history import (
    SqlActionApprovalClosureWriter,
)
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
    SqlCloudActivationEvidenceStore,
)
from tuntun_core.adapters.sqlcipher.fresh_mac_restore import SqlCipherFreshMacRestoreBoundary
from tuntun_core.adapters.sqlcipher.identity_repositories import (
    SqlProviderCallsRevocationPort,
    task1_identity_repository_facades,
    task1_revocation_accounting_repository_facades,
)
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
    owner_auth_repository_facades,
)
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    OwnerLockoutFactorVerifier,
)
from tuntun_core.adapters.sqlcipher.ownership_reconciliation import (
    InstallationOwnershipReconciler,
)
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.adapters.sqlcipher.search_subject_authority import require_current_search_subject
from tuntun_core.adapters.sqlcipher.subject_revocation_effect_repository import (
    SubjectRevocationEffectRepository,
)
from tuntun_core.adapters.sqlcipher.subject_revocation_outbox_repository import (
    SubjectRevocationOutboxRepository,
)
from tuntun_core.api.app import create_app
from tuntun_core.api.dependencies import (
    CitationInspectionPort,
    ReadinessDependency,
    SimulatedGuestAppDependencies,
)
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.bootstrap.action_memory import (
    ActionMemoryRuntime,
    build_backup_external_action_provider,
    build_sqlcipher_action_memory_runtime,
    build_sqlcipher_lifecycle_external_action_provider,
    install_backup_external_action_provider,
    install_lifecycle_external_action_provider,
    require_backup_external_action_provider_ready,
    require_lifecycle_external_action_provider_ready,
)
from tuntun_core.bootstrap.lifecycle import (
    BudgetReconciliationSupervisor,
    CoreProcessLease,
    PrivacyPostResponseLifecycle,
    ProductionReachyLifecycle,
    StartupTurnRecovery,
    start_identity_runtime,
)
from tuntun_core.bootstrap.local_presence import build_local_presence_service
from tuntun_core.bootstrap.operational_views import (
    OperationalViews,
    build_production_operational_views,
)
from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
from tuntun_core.bootstrap.owner_provider_budget_sources import (
    OwnerProviderBudgetReadSources,
)
from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.bootstrap.timers import (
    FixedPromptPlayerPort,
    TimerRuntime,
    TimerRuntimeSupervisor,
    build_sqlcipher_timer_runtime,
    install_timer_action_provider,
)
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.deploy.lifecycle import ReleaseLayout, owner_home
from tuntun_core.deploy.owner_lockout_scope import ClosedEnrollmentAuthority
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
from tuntun_core.offline.actions import (
    OfflineActionRouter,
    OfflineGuestConsentChallengeService,
    OfflineLocalActionProvenance,
    OfflinePreemptivePrivacyService,
    OfflineQueryService,
    OfflineTimerDraftMapper,
    OfflineTimerTargetService,
    OfflineTurnRequestContextFactory,
    SqlLiveConsentChallengeSource,
)
from tuntun_core.offline.confirmation import OfflineConfirmationAdapter
from tuntun_core.offline.local_asr import (
    LocalAsrDecoder,
    LocalAsrRecognizer,
    ModelRegistryPort,
    VoskZipLocalAsrDecoder,
)
from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
from tuntun_core.services.actions.approval_closures import ApprovalClosureHistory
from tuntun_core.services.actions.approval_evidence import ApprovalEvidenceCommitments
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.auth.local import (
    ActionAuthoritySubjectRevocationHandler,
    LocalAuthenticationService,
)
from tuntun_core.services.auth.local_presence import LocalPresenceKeychainAuthority
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_family import OwnerLockoutFamilyQualificationGuard
from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority as ClosedEnrollmentAuthorityPort,
)
from tuntun_core.services.auth.owner_lockout_ports import OwnerLockoutUnitOfWorkFactory
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutRecordAuthenticator
from tuntun_core.services.auth.prepared_expiry import (
    ExpiredPreparedMutationReconciler,
    PreparedExpiryUnitOfWorkFactoryPort,
)
from tuntun_core.services.auth.recovery import AuditPort as RecoveryAuditPort
from tuntun_core.services.auth.recovery import RecoveryService
from tuntun_core.services.budget.catalog import PriceCatalog
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.privacy_reconciliation import (
    PrivacyBudgetReconciliationAdapter,
)
from tuntun_core.services.budget.reconciler import ExpiredBudgetReconciler
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.data_lifecycle.recovery import (
    DataLifecycleStartupReconciler,
    KeychainRecoveryStager,
    KeychainRestoreSwitcher,
)
from tuntun_core.services.identity.capability_state import (
    CAPABILITY_FACADE_NAMES as _CAPABILITY_FACADE_NAMES,
)
from tuntun_core.services.identity.capability_state import (
    CAPABILITY_SCHEMA_NAMES as _CAPABILITY_SCHEMA_NAMES,
)
from tuntun_core.services.identity.capability_state import (
    PRECREATED_CAPABILITY_SCHEMA_FAMILIES as _PRECREATED_CAPABILITY_SCHEMA_FAMILIES,
)
from tuntun_core.services.identity.capability_state import (
    SEARCH_FEATURE_HEAD,
    SEARCH_VERSION_TABLE,
    require_capability_schema_and_facade_absent,
)
from tuntun_core.services.identity.consent import (
    CloudRouteConsentRevocationHandler,
    ConsentRevocationCascade,
    ConsentService,
    GuestSessionConsentService,
    IdentityMutationCoordinator,
)
from tuntun_core.services.identity.enrollment import (
    EnrollmentMutationCoordinator,
    EnrollmentService,
)
from tuntun_core.services.identity.guest_cloud_consent import (
    GuestCloudConsentBootstrapService,
)
from tuntun_core.services.identity.profiles import ProfileService
from tuntun_core.services.identity.revocation_handlers import (
    BiometricConsentRevocationHandler,
    ChildMemoryConsentRevocationHandler,
)
from tuntun_core.services.identity.runtime import (
    HmacReceiptSigner,
    IdentityAuditLedger,
    PrivateCommitmentService,
    Task1ConsentRevocationAuditMapper,
    Task1IdentityKeyBundle,
    Task1IdentityKeyProviderPort,
    Task1IdentityMutationServices,
)
from tuntun_core.services.identity.subject_revocation import (
    BiometricTemplateSubjectAuthorityRevocationHandler,
    CapabilityStagePort,
    ConsentSubjectAuthorityRevocationHandler,
    EnrollmentSubjectAuthorityRevocationHandler,
    MemorySubjectAuthorityRevocationHandler,
    ProviderRouteSubjectAuthorityRevocationHandler,
    SearchCapabilitySubjectAuthorityRevocationHandler,
    SessionSubjectAuthorityRevocationHandler,
    SqlProviderRouteAuthorityRevocation,
    SubjectAuthorityRevocationCascade,
    SubjectAuthorityRevocationHandler,
)
from tuntun_core.services.identity.subject_revocation_handlers import (
    ActionAuthorityRevocationHandler,
    LeaseHeartbeatRunner,
    MemoryAuthorityRevocationHandler,
    NotInstalledAuthorityRevocationHandler,
    ProviderCallsRevocationPort,
    ProviderRouteRevocationHandler,
    SearchAuthorityRevocationHandler,
    _OnceHandler,
)
from tuntun_core.services.identity.subject_revocation_handlers import (
    ClockPort as RevocationHandlerClockPort,
)
from tuntun_core.services.identity.subject_revocation_processor import SubjectRevocationProcessor
from tuntun_core.services.models.registry import ModelRegistry
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    _GUEST_PROJECTION,
    ActiveSessionContext,
    IdentityContextPort,
    PersonalizedTurnContextProvider,
    ProfileProjectionPort,
    ProviderTurnContext,
    SessionLanguageRegistry,
)
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.policy.engine import PolicyEngine
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyComponentReconciler,
)
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.privacy.reconciliation_boundary import PrivacyReconciliationBoundary
from tuntun_core.services.privacy.route_receipts import PrivacyRouteReceiptRepository
from tuntun_core.services.privacy.transport_reconciliation import (
    PrivacyTransportReconciliationAdapter,
)
from tuntun_core.services.providers.attempts import (
    AttemptRunner,
    AttemptTemplate,
    TransientProviderError,
)
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.consent_guard import ConsentEvidenceService, ConsentHmacVerifier
from tuntun_core.services.providers.defaults import (
    ProviderDefaultsDocumentV1,
    load_provider_defaults,
)
from tuntun_core.services.providers.evaluation_gate import (
    DerivedQwenFallbackGateStateStore,
    QwenActivationGate,
    SqlQwenFallbackEligibilityStore,
)
from tuntun_core.services.providers.fallback import (
    GatewayBackedReasoningClient,
    ProductionReasoningTemplateFactory,
    SqlProviderRouteClaimStore,
)
from tuntun_core.services.providers.gateway import ProviderGateway
from tuntun_core.services.providers.qwen_activation import (
    SqlQwenActivationStore,
    VerifiedQwenActivationMaterial,
)
from tuntun_core.services.providers.qwen_evaluation_evidence import (
    SqlQwenEvaluationEvidenceStore,
)
from tuntun_core.services.providers.redaction_repository import (
    RedactionReceiptRepository,
)
from tuntun_core.services.providers.review import (
    ProviderReviewV1,
    RuntimeProviderIdentityReader,
    SqlcipherCurrentProviderReviews,
)
from tuntun_core.services.providers.route_authorization import (
    QwenActivationStore as RouteQwenActivationStore,
)
from tuntun_core.services.providers.route_authorization import (
    QwenRouteActivationBindingV1,
    RouteAuthorizationService,
    SqlRoutePrerequisites,
)
from tuntun_core.services.providers.router import ProviderRouter
from tuntun_core.services.providers.search_capability_probe import SearchCapabilityProbeRecord
from tuntun_core.services.providers.search_output_validator import SearchOutputValidator
from tuntun_core.services.providers.tts_activation import (
    ProductionCloudSttActivationEvidenceVerifier,
    ProductionCloudTtsActivationEvidenceVerifier,
)
from tuntun_core.services.reachy.stop_loop import ReachyStopLoop
from tuntun_core.services.resilience import (
    CircuitBreaker,
    ProductionResilienceRuntime,
    ProviderCircuitKey,
    build_production_resilience_runtime,
)
from tuntun_core.services.search.mode_policy import CloudPreflight, ProviderReviewRecordPort
from tuntun_core.services.search.operation_handoff import _OperationHandoff, _Record
from tuntun_core.services.search.reasoning_execution import (
    SearchReasoningAttemptExecutionAuthority,
)
from tuntun_core.services.search.route_authorization import (
    SearchActiveTaskRegistry,
    SearchPrivacyAuthorityPort,
    SearchRouteAdapterAuthorizer,
    SearchRouteConsentRevocationHandler,
    SearchRouteRevocationAfterCommitPort,
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteRevocationWorker,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthoritativePrerequisites,
    SqlSearchRouteAuthorizations,
    StaticSearchPolicyVersion,
    _require_issued_route_source_in_uow,
    _require_route_input,
    parse_persisted_search_route_authorization,
)
from tuntun_core.services.search.status_lifecycle import SearchStatusLifecycle
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    _SearchStatusBridge,
    _WorkerFacet,
)
from tuntun_core.services.search.subject_binding import SearchSubjectCapture, SearchSubjectSnapshot
from tuntun_core.services.search.workflow import (
    AttemptBackedSearchOrchestratorFactory,
    ControlledSearchWorkflow,
    ExactBodySearchReasoningRedactionReceipts,
    InMemoryCitationRegistryManager,
    ProviderContextSearchIntentBuilder,
    SearchReasoningAuthorityMaterial,
    SearchRequestIntent,
    SearchTurnAuthorityContext,
)
from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
from tuntun_core.services.sessions.turn_coordinator import (
    OfflineActionRouterPort,
    OfflineRecognizerPort,
    TurnCoordinator,
)
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import (
    IdentityUnitOfWork,
    IdentityUnitOfWorkFactory,
)
from tuntun_core.services.transactions.installation_mutation_scope import (
    InstallationOwnedMutationScope,
)
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    UnitOfWorkProtocol,
)
from tuntun_core.workers.privacy_post_response_worker import (
    PrivacyPostResponseWorker,
    PrivacyRecoveryReceiptFactory,
)
from tuntun_core.workers.subject_revocation_worker import (
    ClockPort as RevocationWorkerClockPort,
)
from tuntun_core.workers.subject_revocation_worker import SubjectRevocationWorker
from tuntun_core.workflows.contract_workflow import (
    CompletedTurnAudioPort,
    ContractConversationWorkflow,
    ConversationEngine,
    TurnRequestContextFactory,
)
from tuntun_core.workflows.conversation import (
    ContextWorkflowPorts,
    ControlledSearchWorkflowPort,
    LinearConversationEngine,
    ProviderEgressAuthorizer,
    ProviderEgressBoundary,
    WorkflowPorts,
    _require_controlled_search,
)
from tuntun_core.workflows.langgraph_adapter import LangGraphConversationEngine

if TYPE_CHECKING:
    from tuntun_core.adapters.openai.search import SearchExecutionPort
    from tuntun_core.services.search.two_pass import SearchReasoningInput

    from .owner_privacy_sources import OwnerPrivacyReadSources

_SIMULATED_GUEST_ROUTE_NAMES = frozenset(
    {"health.ready", "session.simulated_end", "session.simulated_turn"}
)
_SIMULATED_GUEST_SEARCH_ROUTE_NAMES = frozenset(
    {*_SIMULATED_GUEST_ROUTE_NAMES, "citations.inspect_copy_only"}
)
_LOOPBACK_LISTENER_BINDINGS = frozenset({"loopback"})
_REPOSITORY_MODEL_MANIFEST = Path(__file__).parents[5] / "models" / "manifest.yaml"
_PACKAGED_MODEL_MANIFEST = Path(__file__).parents[1] / "resources" / "model-manifest.yaml"
_DEFAULT_MODEL_ROOT = Path(user_data_path("Tuntun", appauthor=False)) / "models"
_PRODUCTION_DATABASE_NAME = "tuntun.db"
_RECOVERY_STAGING_INVENTORY_NAME = "owner-recovery-staging.json"
TASK1_REQUIRED_IDENTITY_REPOSITORY_FACADES = frozenset(
    {
        "profiles",
        "consent_receipts",
        "guest_disclosure_challenges",
        "guest_session_consents",
        "enrollments",
        "biometric_templates",
        "admin_sessions",
        "prepared_mutations",
        "lan_admin_sessions",
        "sessions",
        "event_receipts",
        "subject_revocation_outbox",
        "subject_revocation_effects",
        "provider_calls",
    }
)


class OfflineConfirmationPromptPlayerPort(Protocol):
    async def play_exact(self, display_text: str) -> None: ...


class OfflineConfirmationResponseListenerPort(Protocol):
    async def explicit_confirmation_for(
        self,
        challenge_id: UUID,
        expires_at: datetime,
    ) -> str: ...


@dataclass(frozen=True, slots=True)
class _DefaultOfflineStack:
    recognizer: OfflineRecognizerPort
    actions: OfflineActionRouterPort
    turn_context_factory: TurnRequestContextFactory


class _FailClosedOfflineConfirmation:
    async def confirm_exact(self, binding: object, display_text: str) -> object:
        del binding, display_text
        raise RuntimeError("offline_confirmation_runtime_unavailable")


def _offline_model_manifest_path() -> Path:
    if _REPOSITORY_MODEL_MANIFEST.is_file():
        return _REPOSITORY_MODEL_MANIFEST
    if _PACKAGED_MODEL_MANIFEST.is_file():
        return _PACKAGED_MODEL_MANIFEST
    raise FileNotFoundError("governed model manifest is unavailable")


def _default_offline_model_registry() -> ModelRegistry:
    return ModelRegistry.load(_offline_model_manifest_path(), model_root=_DEFAULT_MODEL_ROOT)


class CurrentProviderReviews(Protocol):
    def require_current(
        self,
        uow: UnitOfWorkProtocol,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> object: ...


@dataclass(frozen=True, slots=True)
class ProductionQwenFallbackRuntime:
    enabled: bool
    activation_store: SqlQwenActivationStore
    evaluation_evidence_store: SqlQwenEvaluationEvidenceStore
    route_claims: SqlProviderRouteClaimStore
    eligibility_store: SqlQwenFallbackEligibilityStore
    gate_state_store: DerivedQwenFallbackGateStateStore
    gate: QwenActivationGate
    primary_client: GatewayBackedReasoningClient
    fallback_client: GatewayBackedReasoningClient
    router: ProviderRouter
    qwen_client_type: type[QwenClient]


class _UnavailableGatewayBackedReasoningClient:
    gateway_boundary: Literal["ProviderGateway"] = "ProviderGateway"

    def __init__(self, reason: str) -> None:
        self._reason = reason

    async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse:
        del request
        raise PermissionError(self._reason)


class _ManagedOpenAIReasoningClient:
    gateway_boundary: Literal["ProviderGateway"] = "ProviderGateway"

    def __init__(
        self,
        *,
        credentials: SecretProvider,
        runtime_identities: _FixedPathKeychainRuntimeProviderIdentityReader,
        gateway: ProviderGateway,
        commitment_root: bytes,
        clock: ClockPort,
    ) -> None:
        if type(runtime_identities) is not _FixedPathKeychainRuntimeProviderIdentityReader:
            raise TypeError("production runtime provider identity reader exact type required")
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("OpenAI route commitment root must be 32 bytes")
        self._credentials = credentials
        self._runtime_identities = runtime_identities
        self._gateway = gateway
        self._root = commitment_root
        self._clock = clock

    async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse:
        try:
            client = build_openai_client_from_runtime_identity(
                self._credentials,
                self._runtime_identities,
            )
        except PermissionError:
            raise TransientProviderError(
                0,
                "never_sent",
                "provider_credentials_unavailable",
            ) from None
        try:
            return await OpenAISol(
                client,
                self._gateway,
                self._root,
                self._clock,
            ).complete(request)
        finally:
            await _close_openai_client(client)


class _DeferredOpenAIResponses:
    def __init__(
        self,
        *,
        credentials: SecretProvider,
        runtime_identities: _FixedPathKeychainRuntimeProviderIdentityReader,
        options: Mapping[str, Any],
    ) -> None:
        self._credentials = credentials
        self._runtime_identities = runtime_identities
        self._options = dict(options)

    async def create(self, **kwargs: Any) -> Any:
        client = build_openai_client_from_runtime_identity(
            self._credentials,
            self._runtime_identities,
        )
        try:
            configured = client.with_options(**self._options)
            return await configured.responses.create(**kwargs)
        finally:
            await _close_openai_client(client)


class _DeferredOpenAIConfiguredClient:
    def __init__(
        self,
        *,
        credentials: SecretProvider,
        runtime_identities: _FixedPathKeychainRuntimeProviderIdentityReader,
        options: Mapping[str, Any],
    ) -> None:
        self.responses = _DeferredOpenAIResponses(
            credentials=credentials,
            runtime_identities=runtime_identities,
            options=options,
        )


class _DeferredOpenAIClient:
    def __init__(
        self,
        *,
        credentials: SecretProvider,
        runtime_identities: _FixedPathKeychainRuntimeProviderIdentityReader,
    ) -> None:
        if type(runtime_identities) is not _FixedPathKeychainRuntimeProviderIdentityReader:
            raise TypeError("production runtime provider identity reader exact type required")
        self._credentials = credentials
        self._runtime_identities = runtime_identities

    def with_options(self, **options: Any) -> _DeferredOpenAIConfiguredClient:
        return _DeferredOpenAIConfiguredClient(
            credentials=self._credentials,
            runtime_identities=self._runtime_identities,
            options=options,
        )


class _ManagedOpenAISearch:
    provider = "openai"
    model = "gpt-5.6-sol"

    def __init__(
        self,
        *,
        credentials: SecretProvider,
        runtime_identities: _FixedPathKeychainRuntimeProviderIdentityReader,
        execution: SearchExecutionPort,
        validator: SearchOutputValidator,
    ) -> None:
        if type(runtime_identities) is not _FixedPathKeychainRuntimeProviderIdentityReader:
            raise TypeError("production runtime provider identity reader exact type required")
        self._credentials = credentials
        self._runtime_identities = runtime_identities
        self._execution = execution
        self._validator = validator

    async def search(self, request: SanitizedSearchRequest) -> SearchFirstPassResult:
        from tuntun_core.adapters.openai.search import OpenAISearch

        return await OpenAISearch(
            client=_DeferredOpenAIClient(
                credentials=self._credentials,
                runtime_identities=self._runtime_identities,
            ),
            execution=self._execution,
            validator=self._validator,
        ).search(request)


class _ManagedOpenAISearchReasoner:
    provider = "openai"
    model = "gpt-5.6-sol"

    def __init__(
        self,
        *,
        credentials: SecretProvider,
        runtime_identities: _FixedPathKeychainRuntimeProviderIdentityReader,
        execution: SearchReasoningAttemptExecutionAuthority,
    ) -> None:
        if type(runtime_identities) is not _FixedPathKeychainRuntimeProviderIdentityReader:
            raise TypeError("production runtime provider identity reader exact type required")
        self._credentials = credentials
        self._runtime_identities = runtime_identities
        self._execution = execution

    async def answer(self, request: SearchReasoningInput) -> SearchAnswer:
        from tuntun_core.adapters.openai.search import OpenAISearchReasoner

        return await OpenAISearchReasoner(
            client=_DeferredOpenAIClient(
                credentials=self._credentials,
                runtime_identities=self._runtime_identities,
            ),
            execution=self._execution,
        ).answer(request)


async def _close_openai_client(client: object) -> None:
    close = getattr(client, "close", None)
    if callable(close):
        result = close()
        if inspect.isawaitable(result):
            await result


class _DetachedProviderTurnAttempts:
    def track_reservation(
        self,
        turn_id: UUID,
        reservation_id: UUID,
        attempt_id: UUID,
    ) -> None:
        del turn_id, reservation_id, attempt_id

    def complete_reservation(
        self,
        turn_id: UUID,
        reservation_id: UUID,
        attempt_id: UUID,
    ) -> None:
        del turn_id, reservation_id, attempt_id


class _ProductionQwenReasoningClient:
    gateway_boundary: Literal["ProviderGateway"] = "ProviderGateway"

    def __init__(
        self,
        *,
        credentials: KeychainQwenCredentialProvider,
        gateway: ProviderGateway,
        uow_factory: AsyncUnitOfWorkFactory,
        activation_store: SqlQwenActivationStore,
        commitment_root: bytes,
        clock: ClockPort,
    ) -> None:
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("Qwen route commitment root must be 32 bytes")
        self._credentials = credentials
        self._gateway = gateway
        self._uow_factory = uow_factory
        self._activation_store = activation_store
        self._root = commitment_root
        self._clock = clock

    async def complete(self, request: SanitizedProviderRequest) -> ProviderResponse:
        if type(request) is not SanitizedProviderRequest:
            raise TypeError("SanitizedProviderRequest required")
        material = await self._require_current_material(request)
        client = build_qwen_client(
            self._credentials,
            self._gateway,
            self._root,
            self._clock,
            material,
        )
        try:
            return await client.complete(request)
        finally:
            close = getattr(client, "aclose", None)
            if callable(close):
                result = close()
                if inspect.isawaitable(result):
                    await result

    async def _require_current_material(
        self,
        request: SanitizedProviderRequest,
    ) -> VerifiedQwenActivationMaterial:
        now = _production_now(self._clock)
        async with self._uow_factory() as uow:
            material = await uow.run_sync(
                lambda transaction: self._activation_store.require_current_material_in_transaction(
                    transaction,
                    model=request.route.model,
                    purpose=request.route.purpose,
                    now=now,
                )
            )
            await uow.rollback()
        return material


@dataclass(frozen=True, slots=True)
class _QwenRouteActivationBindingEvidence:
    evaluation_report_commitment: Commitment
    endpoint_authority_commitment: Commitment
    workspace_probe_commitment: Commitment
    pricing_schedule_commitment: Commitment
    fx_record_commitment: Commitment
    resolved_model_snapshot: str
    expires_at: datetime


def _qwen_route_activation_binding_evidence(
    binding: QwenRouteActivationBindingV1,
) -> _QwenRouteActivationBindingEvidence:
    if type(binding) is not QwenRouteActivationBindingV1:
        raise TypeError("binding must be an exact QwenRouteActivationBindingV1")
    return _QwenRouteActivationBindingEvidence(
        evaluation_report_commitment=binding.evaluation_report_commitment,
        endpoint_authority_commitment=binding.endpoint_authority_commitment,
        workspace_probe_commitment=binding.workspace_probe_commitment,
        pricing_schedule_commitment=binding.pricing_schedule_commitment,
        fx_record_commitment=binding.fx_record_commitment,
        resolved_model_snapshot=binding.resolved_model_snapshot,
        expires_at=binding.expires_at,
    )


class _ProductionQwenFallbackGateSources:
    def __init__(
        self,
        *,
        enabled: bool,
        uow_factory: AsyncUnitOfWorkFactory,
        activation_store: SqlQwenActivationStore,
        clock: ClockPort,
    ) -> None:
        self._enabled = enabled
        self._uow_factory = uow_factory
        self._activation_store = activation_store
        self._clock = clock

    def _require_enabled(self) -> None:
        if self._enabled is not True:
            raise PermissionError("qwen_fallback_disabled")

    async def _binding(self, now: datetime) -> _QwenRouteActivationBindingEvidence:
        self._require_enabled()
        async with self._uow_factory() as uow:
            binding = await uow.run_sync(
                lambda transaction: _qwen_route_activation_binding_evidence(
                    self._activation_store.require_current_in_transaction(
                        transaction,
                        model=QWEN_MODEL,
                        purpose="cloud_reasoning",
                        expected=None,
                        now=now,
                    )
                )
            )
            await uow.rollback()
        return binding

    async def require_current_owner_passkey_activation(
        self,
        request_id: UUID,
        now: datetime,
    ) -> object:
        del request_id
        self._require_enabled()

        def require_receipt_expires_at(transaction: UnitOfWorkProtocol) -> datetime:
            receipt = (
                self._activation_store.require_current_owner_passkey_activation_in_transaction(
                    transaction,
                    model=QWEN_MODEL,
                    purpose="cloud_reasoning",
                    now=now,
                )
            )
            return receipt.expires_at

        async with self._uow_factory() as uow:
            expires_at = await uow.run_sync(require_receipt_expires_at)
            await uow.rollback()
        return SimpleNamespace(expires_at=expires_at)

    async def require_current_owner_qwen_activation(
        self,
        request_id: UUID,
        now: datetime,
    ) -> object:
        del request_id
        binding = await self._binding(now)
        return SimpleNamespace(
            evaluation_report_commitment=binding.evaluation_report_commitment,
            endpoint_authority_commitment=binding.endpoint_authority_commitment,
            workspace_probe_commitment=binding.workspace_probe_commitment,
            pricing_schedule_commitment=binding.pricing_schedule_commitment,
            fx_record_commitment=binding.fx_record_commitment,
            expires_at=binding.expires_at,
        )

    async def require_current_evaluation_report(
        self,
        request_id: UUID,
        now: datetime,
    ) -> object:
        del request_id
        binding = await self._binding(now)
        return SimpleNamespace(
            accepted=True,
            case_count=240,
            report_commitment=binding.evaluation_report_commitment,
            expires_at=binding.expires_at,
        )

    async def require_current_endpoint_authority(
        self,
        request_id: UUID,
        now: datetime,
    ) -> object:
        del request_id
        binding = await self._binding(now)
        return SimpleNamespace(
            runtime_model=QWEN_MODEL,
            resolved_model_snapshot=binding.resolved_model_snapshot,
            authority_commitment=binding.endpoint_authority_commitment,
            expires_at=binding.expires_at,
        )

    async def require_current_workspace_probe(
        self,
        request_id: UUID,
        now: datetime,
    ) -> object:
        del request_id
        binding = await self._binding(now)
        return SimpleNamespace(
            receipt_commitment=binding.workspace_probe_commitment,
            expires_at=binding.expires_at,
        )

    async def require_current_pricing(
        self,
        request_id: UUID,
        now: datetime,
    ) -> object:
        del request_id
        binding = await self._binding(now)
        return SimpleNamespace(
            schedule_commitment=binding.pricing_schedule_commitment,
            expires_at=binding.expires_at,
        )

    async def require_current_fx(
        self,
        request_id: UUID,
        now: datetime,
    ) -> object:
        del request_id
        binding = await self._binding(now)
        return SimpleNamespace(
            record_commitment=binding.fx_record_commitment,
            expires_at=binding.expires_at,
        )

    async def require_current_terms(
        self,
        request_id: UUID,
        now: datetime,
    ) -> object:
        del request_id
        binding = await self._binding(now)
        return SimpleNamespace(expires_at=binding.expires_at)

    async def require_current_primary_health(
        self,
        request_id: UUID,
        now: datetime,
    ) -> object:
        self._require_enabled()
        async with self._uow_factory() as uow:
            raw = await uow.run_sync(
                lambda transaction: transaction.exec_driver_sql(
                    "SELECT value_json FROM runtime_settings WHERE key=?",
                    (f"provider.route-generation.{request_id}",),
                ).scalar_one_or_none()
            )
            await uow.rollback()
        if type(raw) is not str:
            raise PermissionError("qwen_primary_health_not_current")
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            raise PermissionError("qwen_primary_health_not_current") from None
        if (
            not isinstance(value, dict)
            or value.get("schema_version") != "tuntun.provider-route-generation.v1"
            or value.get("request_id") != str(request_id)
            or value.get("provider") != "openai"
            or value.get("state") != "openai:proven_unsent"
        ):
            raise PermissionError("qwen_primary_health_not_current")
        return SimpleNamespace(
            primary_unavailable=True,
            expires_at=_production_now_from_datetime(now) + timedelta(seconds=30),
        )


class _ProductionQwenPreReservationAuthorizer:
    def __init__(
        self,
        *,
        enabled: bool,
        uow_factory: AsyncUnitOfWorkFactory,
        activation_store: SqlQwenActivationStore,
        clock: ClockPort,
    ) -> None:
        self._enabled = enabled
        self._uow_factory = uow_factory
        self._activation_store = activation_store
        self._clock = clock

    async def __call__(self, template: AttemptTemplate) -> None:
        if type(template) is not AttemptTemplate:
            raise TypeError("template must be an exact AttemptTemplate")
        if template.provider != "qwen":
            return
        if self._enabled is not True:
            raise PermissionError("qwen_fallback_disabled")
        now = _production_now(self._clock)
        async with self._uow_factory() as uow:
            await uow.run_sync(
                lambda transaction: _discard_qwen_activation_binding(
                    self._activation_store.require_current_in_transaction(
                        transaction,
                        model=template.model,
                        purpose=template.purpose,
                        expected=None,
                        now=now,
                    )
                )
            )
            await uow.rollback()


def _discard_qwen_activation_binding(binding: QwenRouteActivationBindingV1) -> None:
    if type(binding) is not QwenRouteActivationBindingV1:
        raise TypeError("binding must be an exact QwenRouteActivationBindingV1")


def _production_now(clock: ClockPort) -> datetime:
    return _production_now_from_datetime(clock.now())


def _production_now_from_datetime(value: datetime) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise RuntimeError("production qwen clock must return an aware datetime")
    return value.astimezone(UTC)


def _qwen_runtime_enabled(provider_defaults: ProviderDefaultsDocumentV1) -> bool:
    qwen = provider_defaults.providers.qwen
    return qwen is not None and qwen.enabled is True


def _production_provider_secret_provider(
    provider_secret_provider: SecretProvider | None,
    *,
    enabled: bool,
    allow_test_provider_secret_provider: bool,
) -> SecretProvider | None:
    if provider_secret_provider is None:
        if enabled:
            return MacOSKeychainSecretProvider()
        return None
    if allow_test_provider_secret_provider:
        return provider_secret_provider
    if type(provider_secret_provider) is not MacOSKeychainSecretProvider:
        raise RuntimeError("production_provider_secret_backend_keychain")
    return provider_secret_provider


def _production_runtime_provider_identities() -> _FixedPathKeychainRuntimeProviderIdentityReader:
    reader = production_openai_runtime_provider_identities()
    if type(reader) is not _FixedPathKeychainRuntimeProviderIdentityReader:
        raise RuntimeError("production_runtime_provider_identity_reader_exact_type_required")
    return reader


def _build_production_qwen_fallback_runtime(
    *,
    sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    route_authorizer: RouteAuthorizationService,
    budget_guard: BudgetGuard,
    budget_evidence: BudgetEvidenceService,
    provider_gateway: ProviderGateway,
    provider_defaults: ProviderDefaultsDocumentV1,
    activation_store: SqlQwenActivationStore,
    provider_circuit_breakers: Mapping[ProviderCircuitKey, CircuitBreaker] | None = None,
    operations: PrivacyOperationTracker | None = None,
    provider_secret_provider: SecretProvider | None,
    commitment_root: bytes,
    commitment_key_id: str,
    runtime_provider_identities: RuntimeProviderIdentityReader | None = None,
    allow_test_provider_secret_provider: bool = False,
) -> ProductionQwenFallbackRuntime:
    enabled = _qwen_runtime_enabled(provider_defaults)
    provider_secret_provider = _production_provider_secret_provider(
        provider_secret_provider,
        enabled=enabled,
        allow_test_provider_secret_provider=allow_test_provider_secret_provider,
    )
    route_claims = SqlProviderRouteClaimStore(sqlcipher_uow_factory, clock)
    eligibility_store = SqlQwenFallbackEligibilityStore(
        sqlcipher_uow_factory,
        commitment_root=commitment_root,
        key_id=commitment_key_id,
        clock=clock,
    )
    evaluation_evidence_store = SqlQwenEvaluationEvidenceStore(
        sqlcipher_uow_factory,
        commitment_root=commitment_root,
        key_id=commitment_key_id,
        clock=clock,
        usage_evidence=budget_evidence,
    )
    gate_sources = _ProductionQwenFallbackGateSources(
        enabled=enabled,
        uow_factory=sqlcipher_uow_factory,
        activation_store=activation_store,
        clock=clock,
    )
    gate_state_store = DerivedQwenFallbackGateStateStore(gate_sources, clock=clock)
    gate = QwenActivationGate(
        eligibility_store=eligibility_store,
        state_store=gate_state_store,
        clock=clock,
    )
    if provider_secret_provider is None:
        primary_client: GatewayBackedReasoningClient = _UnavailableGatewayBackedReasoningClient(
            "provider_credentials_unavailable"
        )
        fallback_client: GatewayBackedReasoningClient = _UnavailableGatewayBackedReasoningClient(
            "qwen_fallback_disabled"
        )
    else:
        if runtime_provider_identities is None:
            raise RuntimeError("production_runtime_provider_identity_required")
        if type(runtime_provider_identities) is not _FixedPathKeychainRuntimeProviderIdentityReader:
            raise RuntimeError("production_runtime_provider_identity_reader_exact_type_required")
        primary_client = _ManagedOpenAIReasoningClient(
            credentials=provider_secret_provider,
            runtime_identities=runtime_provider_identities,
            gateway=provider_gateway,
            commitment_root=commitment_root,
            clock=clock,
        )
        fallback_client = (
            _ProductionQwenReasoningClient(
                credentials=KeychainQwenCredentialProvider(provider_secret_provider),
                gateway=provider_gateway,
                uow_factory=sqlcipher_uow_factory,
                activation_store=activation_store,
                commitment_root=commitment_root,
                clock=clock,
            )
            if enabled
            else _UnavailableGatewayBackedReasoningClient("qwen_fallback_disabled")
        )
    router = ProviderRouter(
        attempt_runner=AttemptRunner(
            route_authorizer,
            budget_guard,
            _DetachedProviderTurnAttempts(),
            clock,
            pre_reservation_authorizer=_ProductionQwenPreReservationAuthorizer(
                enabled=enabled,
                uow_factory=sqlcipher_uow_factory,
                activation_store=activation_store,
                clock=clock,
            ),
            provider_circuit_breakers=provider_circuit_breakers,
            operations=operations,
        ),
        primary_client=primary_client,
        fallback_client=fallback_client,
        gate=gate,
        route_claims=route_claims,
        templates=ProductionReasoningTemplateFactory(
            commitment_root=commitment_root,
            key_id=commitment_key_id,
        ),
        clock=clock,
    )
    return ProductionQwenFallbackRuntime(
        enabled=enabled,
        activation_store=activation_store,
        evaluation_evidence_store=evaluation_evidence_store,
        route_claims=route_claims,
        eligibility_store=eligibility_store,
        gate_state_store=gate_state_store,
        gate=gate,
        primary_client=primary_client,
        fallback_client=fallback_client,
        router=router,
        qwen_client_type=QwenClient,
    )


class CoreContainer:
    """Sole production provider stack after Task 05 activates live egress."""

    __slots__ = (
        "sqlcipher_uow_factory",
        "clock",
        "route_authorizer",
        "budget_evidence",
        "budget_guard",
        "redaction_receipt_repository",
        "privacy_route_receipt_repository",
        "provider_call_repository",
        "provider_gateway",
        "resilience",
        "qwen_fallback",
        "operations",
    )

    def require_sqlcipher_factory_binding(self, factory: object) -> None:
        """Require this production core's exact current transaction owner."""
        if (
            type(self) is not CoreContainer
            or type(factory) is not AsyncUnitOfWorkFactory
            or self.sqlcipher_uow_factory is not factory
        ):
            raise RuntimeError("privacy_reconciliation_composition_invalid")

    def __init__(
        self,
        *,
        sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        route_authorizer: RouteAuthorizationService,
        price_catalog: PriceCatalog,
        provider_reviews: CurrentProviderReviews,
        budget_evidence: BudgetEvidenceService,
        provider_defaults: ProviderDefaultsDocumentV1,
        budget_guard: BudgetGuard | None = None,
        qwen_activation_store: SqlQwenActivationStore | None = None,
        qwen_commitment_root: bytes | None = None,
        qwen_commitment_key_id: str | None = None,
        qwen_action_parameter_root: bytes | None = None,
        resilience: ProductionResilienceRuntime | None = None,
        privacy_route_receipt_repository: PrivacyRouteReceiptRepository | None = None,
        operations: PrivacyOperationTracker | None = None,
    ) -> None:
        if type(route_authorizer) is not RouteAuthorizationService:
            raise TypeError("production route authorization service required")
        if type(budget_evidence) is not BudgetEvidenceService:
            raise TypeError("production budget evidence service required")
        if type(provider_defaults) is not ProviderDefaultsDocumentV1:
            raise TypeError("validated provider defaults document required")
        if operations is not None and (
            type(operations) is not PrivacyOperationTracker
            or operations.authority is not route_authorizer._privacy_authority
        ):
            raise TypeError("production_operation_authority_mismatch")
        self.operations = operations
        if privacy_route_receipt_repository is not None:
            prerequisites = route_authorizer._prerequisites
            if (
                type(privacy_route_receipt_repository) is not PrivacyRouteReceiptRepository
                or type(prerequisites) is not SqlRoutePrerequisites
                or prerequisites._privacy_receipts is not privacy_route_receipt_repository
            ):
                raise TypeError("production privacy route receipt repository mismatch")
        self.sqlcipher_uow_factory = sqlcipher_uow_factory
        self.clock = clock
        self.route_authorizer = route_authorizer
        self.budget_evidence = budget_evidence
        self.resilience = (
            resilience
            if resilience is not None
            else build_production_resilience_runtime(
                clock=clock,
                transient_provider_errors=(TransientProviderError,),
            )
        )
        self.privacy_route_receipt_repository = privacy_route_receipt_repository
        self.redaction_receipt_repository = RedactionReceiptRepository(
            sqlcipher_uow_factory,
            clock,
        )
        if budget_guard is None:
            budget_guard = BudgetGuard(
                sqlcipher_uow_factory,
                clock,
                price_catalog,
                provider_reviews,
                budget_evidence,
                hard_limit=provider_defaults.budget.hard_limit_micros_sgd,
                soft_limit=provider_defaults.budget.soft_limit_micros_sgd,
                reservation_expiry_seconds=provider_defaults.budget.reservation_expiry_seconds,
            )
        elif (
            type(budget_guard) is not BudgetGuard
            or budget_guard._uow_factory is not sqlcipher_uow_factory
            or budget_guard._clock is not clock
            or budget_guard._pricing.catalog is not price_catalog
            or budget_guard._reviews is not provider_reviews
            or budget_guard._evidence is not budget_evidence
            or budget_guard._hard_limit != provider_defaults.budget.hard_limit_micros_sgd
            or budget_guard._soft_limit != provider_defaults.budget.soft_limit_micros_sgd
            or budget_guard._reservation_expiry.total_seconds()
            != provider_defaults.budget.reservation_expiry_seconds
        ):
            raise TypeError("production budget guard composition mismatch")
        self.budget_guard = budget_guard
        self.provider_call_repository = ProviderCallRepository(
            sqlcipher_uow_factory,
            clock,
            self.redaction_receipt_repository,
            budget_evidence,
        )
        self.provider_gateway = ProviderGateway(
            route_authorizer,
            self.budget_guard,
            self.provider_call_repository,
            budget_evidence,
            clock,
        )
        commitment_root = (
            qwen_commitment_root if qwen_commitment_root is not None else budget_evidence._root
        )
        commitment_key_id = (
            qwen_commitment_key_id
            if qwen_commitment_key_id is not None
            else budget_evidence._key_id
        )
        activation_store = (
            qwen_activation_store
            if qwen_activation_store is not None
            else SqlQwenActivationStore(
                commitment_root=commitment_root,
                key_id=commitment_key_id,
                catalog=price_catalog,
                action_parameter_root=qwen_action_parameter_root,
            )
        )
        runtime_provider_identities = (
            _production_runtime_provider_identities()
            if _qwen_runtime_enabled(provider_defaults)
            else None
        )
        self.qwen_fallback = _build_production_qwen_fallback_runtime(
            sqlcipher_uow_factory=sqlcipher_uow_factory,
            clock=clock,
            route_authorizer=route_authorizer,
            budget_guard=self.budget_guard,
            budget_evidence=budget_evidence,
            provider_gateway=self.provider_gateway,
            provider_defaults=provider_defaults,
            activation_store=activation_store,
            provider_circuit_breakers=self.resilience.provider_circuit_breakers,
            operations=operations,
            provider_secret_provider=None,
            runtime_provider_identities=runtime_provider_identities,
            commitment_root=commitment_root,
            commitment_key_id=commitment_key_id,
        )


@dataclass(frozen=True, slots=True)
class SimulatedGuestComposition:
    app: FastAPI
    workflow: ContractConversationWorkflow
    dependencies: SimulatedGuestAppDependencies
    linear_engine: LinearConversationEngine | None = None
    langgraph_engine: LangGraphConversationEngine | None = None
    context_provider: PersonalizedTurnContextProvider | None = None


@dataclass(frozen=True, slots=True)
class ControlledSearchProductionRuntime:
    workflow: ControlledSearchWorkflowPort
    citation_inspection: CitationInspectionPort

    def __post_init__(self) -> None:
        if _require_controlled_search(self.workflow) is not self.workflow:
            raise TypeError("controlled search production workflow required")
        if not callable(getattr(self.citation_inspection, "inspect", None)):
            raise TypeError("controlled search citation inspection required")


@dataclass(frozen=True, slots=True)
class InstalledSimulatedGuestApp:
    composition: SimulatedGuestComposition
    coordinator: TurnCoordinator
    session_manager: SessionManager
    household_id: UUID
    device_id: UUID
    loopback_host: str
    readiness_dependencies: tuple[ReadinessDependency, ...]
    route_ids: set[str]
    duplicate_route_ids: tuple[str, ...]
    listener_bindings: frozenset[str]


@dataclass(frozen=True, slots=True)
class PrivacyPostResponseProductionRuntime:
    authority: object
    finish_registry: object
    job_repository: object
    component_reconciler: object
    worker: PrivacyPostResponseWorker
    supervisor: object
    lifecycle: PrivacyPostResponseLifecycle


class _IdentityRuntimeTaskRegistry:
    def __init__(self, observe_done: Callable[[asyncio.Task[None]], None]) -> None:
        self._observe_done = observe_done
        self._tasks: set[asyncio.Task[None]] = set()

    def create_task(
        self,
        coroutine: Coroutine[object, object, None],
    ) -> asyncio.Task[None]:
        try:
            task = asyncio.create_task(coroutine, name="identity-maintenance-worker")
        except BaseException:
            coroutine.close()
            raise
        self._tasks.add(task)
        task.add_done_callback(self._discard_task)
        task.add_done_callback(self._observe_done)
        return task

    def _discard_task(self, task: asyncio.Task[None]) -> None:
        self._tasks.discard(task)

    @property
    def tasks(self) -> tuple[asyncio.Task[None], ...]:
        return tuple(self._tasks)


class _PreparedMutationReconcilerPort(Protocol):
    async def drain_before_ready(self) -> None: ...

    async def run_periodically(self, stop: asyncio.Event) -> None: ...


class Task1IdentityRuntimeSupervisor:
    """Own identity revocation and unexecuted owner-preparation expiry."""

    __slots__ = (
        "identity",
        "prepared_mutations",
        "_readiness",
        "_stop",
        "_tasks",
        "_started",
        "_failure_code",
        "_start_task",
        "_cleanup_tasks",
        "_prepared_task",
        "_close_factory_on_failed_start",
    )

    def __init__(
        self,
        identity: Task1IdentityContainer,
        *,
        prepared_mutations: _PreparedMutationReconcilerPort,
    ) -> None:
        self.identity = identity
        self.prepared_mutations = prepared_mutations
        self._readiness = asyncio.Event()
        self._stop = asyncio.Event()
        self._tasks = _IdentityRuntimeTaskRegistry(self._observe_worker_done)
        self._started = False
        self._failure_code: str | None = "not_started"
        self._start_task: asyncio.Task[Any] | None = None
        self._cleanup_tasks: set[asyncio.Task[Any]] = set()
        self._prepared_task: asyncio.Task[None] | None = None
        self._close_factory_on_failed_start = True

    async def start(self) -> None:
        if self._started or self._tasks.tasks or self._start_task or self._cleanup_tasks:
            raise RuntimeError("identity_revocation_runtime_already_started")
        self._start_task = asyncio.current_task()
        try:
            await self._start_owned()
        finally:
            self._start_task = None

    async def _start_owned(self) -> None:
        self._close_factory_on_failed_start = True
        self._stop = asyncio.Event()
        self._tasks = _IdentityRuntimeTaskRegistry(self._observe_worker_done)
        self._failure_code = "starting"
        try:
            await self.prepared_mutations.drain_before_ready()
            await start_identity_runtime(
                self.identity.post_commit_revocation_handlers,
                self.identity.revocation_worker,
                self._readiness,
                self._tasks,
                self._stop,
                search_route_revocation_worker=self.identity.search_route_revocation_worker,
            )
            self._prepared_task = self._tasks.create_task(
                self.prepared_mutations.run_periodically(self._stop)
            )
            await asyncio.sleep(0)
            if (
                not self._readiness.is_set()
                or not self._tasks.tasks
                or self._failure_code != "starting"
                or any(task.done() for task in self._tasks.tasks)
            ):
                raise RuntimeError("identity_revocation_runtime_unhealthy")
        except asyncio.CancelledError as error:
            await self._await_cleanup(self._cleanup_failed_start, cancellation=error)
            raise
        except RuntimeError:
            await self._await_cleanup(self._cleanup_failed_start)
            raise
        except BaseException as error:
            await self._await_cleanup(self._cleanup_failed_start)
            if not isinstance(error, Exception):
                raise
            raise RuntimeError("identity_revocation_runtime_unhealthy") from error
        self._started = True
        self._failure_code = None

    async def _cleanup_failed_start(self) -> None:
        self._readiness.clear()
        self._stop.set()
        self.identity.revocation_worker.offer_nowait()
        self.identity.search_route_revocation_worker.offer_nowait()
        try:
            await self._cancel_workers()
        finally:
            if self._close_factory_on_failed_start:
                await self.identity.uow_factory.aclose()

    async def _await_cleanup(
        self,
        operation: Callable[[], Coroutine[Any, Any, None]],
        *,
        cancellation: asyncio.CancelledError | None = None,
    ) -> None:
        cleanup = StartupTurnRecovery._spawn_owned(operation, "identity-maintenance-cleanup")
        self._cleanup_tasks.add(cleanup)
        failure: BaseException | None = None
        try:
            while not cleanup.done():
                try:
                    await asyncio.shield(cleanup)
                except asyncio.CancelledError as error:
                    if cancellation is None:
                        cancellation = error
                except BaseException:
                    break
            try:
                cleanup.result()
            except BaseException as error:
                failure = error
        finally:
            self._cleanup_tasks.discard(cleanup)
        if cancellation is not None:
            if failure is not None:
                cancellation.add_note("identity_cleanup_failed")
            raise cancellation from None
        if failure is not None:
            raise failure

    async def stop_prepared_mutations(self) -> None:
        """Quiesce expiry before lease release, retaining identity and shared storage."""
        if asyncio.current_task() is self._start_task:
            raise RuntimeError("identity_revocation_runtime_stop_from_start")
        self._readiness.clear()
        await self._await_cleanup(self._stop_prepared_mutations_owned)

    async def _stop_prepared_mutations_owned(self) -> None:
        starting = self._start_task
        if starting is not None:
            # Only identity startup is tracked here, never the later foundation
            # startup whose own failed-start cleanup invokes this gate.
            self._close_factory_on_failed_start = False
            starting.cancel()
            result = (await asyncio.gather(starting, return_exceptions=True))[0]
            if isinstance(result, BaseException) and not isinstance(result, asyncio.CancelledError):
                raise result
        task = self._prepared_task
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    def _observe_worker_done(self, task: asyncio.Task[None]) -> None:
        self._readiness.clear()
        if self._stop.is_set():
            return
        try:
            task.result()
        except asyncio.CancelledError:
            self._failure_code = "worker:unexpected_cancel"
        except BaseException as error:
            self._failure_code = f"worker:{type(error).__name__}"
        else:
            self._failure_code = "worker:unexpected_exit"

    def require_ready(self) -> None:
        if (
            not self._started
            or not self._readiness.is_set()
            or self._failure_code is not None
            or not self._tasks.tasks
        ):
            raise RuntimeError("identity_revocation_runtime_unhealthy")
        for task in self._tasks.tasks:
            if task.done():
                self._observe_worker_done(task)
                raise RuntimeError("identity_revocation_runtime_unhealthy")

    async def _cancel_workers(self) -> None:
        tasks = self._tasks.tasks
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def stop(self, *, close_factory: bool = True) -> None:
        self._readiness.clear()
        self._stop.set()
        caller = asyncio.current_task()
        if caller is self._start_task:
            raise RuntimeError("identity_revocation_runtime_stop_from_start")
        await self._await_cleanup(lambda: self._stop_owned(close_factory, caller))

    async def _stop_owned(self, close_factory: bool, caller: asyncio.Task[Any] | None) -> None:
        self.identity.revocation_worker.offer_nowait()
        self.identity.search_route_revocation_worker.offer_nowait()
        primary: BaseException | None = None
        starting = self._start_task
        if starting is not None and starting is not caller:
            starting.cancel()
            result = (await asyncio.gather(starting, return_exceptions=True))[0]
            if isinstance(result, BaseException) and not isinstance(result, asyncio.CancelledError):
                primary = result
        try:
            await self._cancel_workers()
        except BaseException as error:
            if primary is None:
                primary = error
        if close_factory:
            try:
                await self.identity.uow_factory.aclose()
            except BaseException as error:
                if primary is None:
                    primary = error
        self._started = False
        self._failure_code = "not_started"
        if primary is not None:
            raise primary


class _SqlCurrentOwnerGuardianRouteSubjectAuthority:
    def __init__(self, clock: ClockPort, *, profiles: ProfileService) -> None:
        if type(profiles) is not ProfileService:
            raise TypeError("route_subject_profile_service_required")
        self._clock = clock
        self._profiles = profiles

    async def require_current_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        household_id: UUID,
        subject_id: UUID,
        expected_generation: int | None,
    ) -> int:
        profile = await self._profiles.require_current_active_in_uow(
            cast(IdentityUnitOfWork, uow),
            household_id,
            subject_id,
        )
        if profile.profile_class not in {
            ProfileClass.OWNER,
            ProfileClass.ADULT,
            ProfileClass.K2,
            ProfileClass.N1,
        }:
            raise PermissionError("subject_authority_profile_class")
        generation = profile.authority_generation
        if type(generation) is not int or generation < 1:
            raise PermissionError("subject_authority_generation_mismatch")
        if profile.profile_class is ProfileClass.OWNER:
            owner_generation = await cast(
                IdentityUnitOfWork,
                uow,
            ).profiles.require_current_owner_guardian_generation(
                household_id,
                subject_id,
                self._clock.now(),
            )
            if type(owner_generation) is not int or owner_generation != generation:
                raise PermissionError("subject_authority_generation_mismatch")
        if expected_generation is not None and (
            type(expected_generation) is not int
            or expected_generation < 1
            or generation != expected_generation
        ):
            raise PermissionError("subject_authority_generation_mismatch")
        return generation


def _build_production_route_authorizer(
    *,
    sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    task1_identity: Task1IdentityContainer,
    runtime_provider_identities: _FixedPathKeychainRuntimeProviderIdentityReader,
    privacy_receipts: PrivacyRouteReceiptRepository,
    qwen_activation_store: RouteQwenActivationStore | None = None,
    privacy_authority: PrivacyAuthorityStore | None = None,
) -> RouteAuthorizationService:
    if type(privacy_receipts) is not PrivacyRouteReceiptRepository:
        raise TypeError("production privacy route receipt repository required")
    if type(runtime_provider_identities) is not _FixedPathKeychainRuntimeProviderIdentityReader:
        raise TypeError("production runtime provider identity reader exact type required")
    prerequisites = SqlRoutePrerequisites(
        clock,
        _SqlCurrentOwnerGuardianRouteSubjectAuthority(
            clock,
            profiles=task1_identity.identity_services.profiles,
        ),
        task1_identity.identity_services.consent_hmac_verifier,
        runtime_provider_identities,
        privacy_receipts=privacy_receipts,
        qwen_activation_store=qwen_activation_store,
    )
    return RouteAuthorizationService(
        sqlcipher_uow_factory,
        prerequisites,
        clock,
        privacy_authority=privacy_authority,
    )


class _SqlSearchRoutePersistence:
    def __init__(
        self,
        *,
        uow_factory: AsyncUnitOfWorkFactory,
        routes: SqlSearchRouteAuthorizations,
        status: _WorkerFacet,
        status_repository: SqlSearchStatusRepository,
    ) -> None:
        if type(routes) is not SqlSearchRouteAuthorizations:
            raise TypeError("exact search route repository required")
        self._uow_factory = uow_factory
        self._routes = routes
        self._status = status
        self._repository = status_repository

    async def persist_issued(
        self,
        route: SearchRouteAuthorization,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        ownership: SearchStatusMutationPermit,
    ) -> None:
        if type(route) is not SearchRouteAuthorization:
            raise TypeError("exact search route authorization required")
        handoff.check(record)
        if type(ownership) is not SearchStatusMutationPermit or ownership._key is None:
            raise PermissionError("search_route_ownership_mismatch")
        _require_route_input(
            route,
            key=ownership._key,
            expected_revision=ownership._expected_revision,
            ownership=ownership,
        )
        original = self._uow_factory()
        primary: BaseException | None = None
        entered = bound = False
        acknowledgment = "unclaimed"
        try:
            await original.__aenter__()
            entered = True
            handoff.status_bind_transaction(record, ownership, original)
            bound = True
            await self._routes.persist_issued_in_uow(
                original,
                route,
                key=ownership._key,
                expected_revision=ownership._expected_revision,
                ownership=ownership,
                status=self._status,
                status_repository=self._repository,
            )
            await original.commit()
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        BaseException.add_note(primary, "search route original exit also failed")
            outcome = original.transaction_outcome
            if outcome is None or not outcome.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        BaseException.add_note(primary, "search route original close also failed")
            if bound:
                try:
                    acknowledgment = handoff.status_acknowledge(record, ownership)
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        BaseException.add_note(primary, "search route acknowledgment also failed")
        if primary is not None:
            raise primary
        if acknowledgment != "committed":
            raise PermissionError("search_route_pending_recovery")

    async def _resume_issued(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
    ) -> SearchRouteAuthorization:
        permit, outcome = handoff._status_route_attempt(record)
        assert permit._route_input is not None
        route = parse_persisted_search_route_authorization(permit._route_input.decode("utf-8"))
        if outcome == "committed":
            return await self._read_committed_issued(
                handoff=handoff,
                record=record,
                ownership=permit,
            )
        handoff.status_retry(record, permit)
        await self.persist_issued(route, handoff=handoff, record=record, ownership=permit)
        return route

    async def _read_committed_issued(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        ownership: SearchStatusMutationPermit,
    ) -> SearchRouteAuthorization:
        retained, outcome = handoff._status_route_attempt(record)
        if (
            retained is not ownership
            or outcome != "committed"
            or ownership._key is None
            or ownership._route_input is None
        ):
            raise PermissionError("search_route_ownership_mismatch")
        route = parse_persisted_search_route_authorization(ownership._route_input.decode("utf-8"))

        def read(db: UnitOfWorkProtocol) -> SearchRouteAuthorization:
            source = _require_issued_route_source_in_uow(db, route.route_authorization_id)
            if canonical_bytes(source) != ownership._route_input:
                raise PermissionError("search_route_input_mismatch")
            assert ownership._key is not None
            self._repository.verify_bound_route_in_uow(
                db,
                key=ownership._key,
                resulting_revision=ownership._expected_revision + 1,
                route_authorization_id=route.route_authorization_id,
                budget_reservation_id=route.budget_reservation_id,
                issued_at=route.issued_at.astimezone(UTC),
            )
            return source

        original = self._uow_factory()
        primary: BaseException | None = None
        entered = False
        result: SearchRouteAuthorization | None = None
        try:
            await original.__aenter__()
            entered = True
            result = await original.run_sync(read)
        except BaseException as error:
            primary = error
        finally:
            if entered:
                try:
                    await original.__aexit__(
                        None if primary is None else type(primary),
                        primary,
                        None if primary is None else primary.__traceback__,
                    )
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        BaseException.add_note(primary, "search route read exit also failed")
            observed = original.transaction_outcome
            if observed is None or not observed.exit_complete:
                try:
                    await original.aclose()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        BaseException.add_note(primary, "search route read close also failed")
        if primary is not None:
            raise primary
        observed = original.transaction_outcome
        if observed is None or not observed.exit_complete or result is None:
            raise PermissionError("search_route_read_incomplete")
        retained, outcome = handoff._status_route_attempt(record)
        if retained is not ownership or outcome != "committed":
            raise PermissionError("search_route_ownership_mismatch")
        return result


class _SqlSearchRouteLookup:
    def __init__(
        self,
        *,
        uow_factory: AsyncUnitOfWorkFactory,
        routes: SqlSearchRouteAuthorizations,
    ) -> None:
        if type(routes) is not SqlSearchRouteAuthorizations:
            raise TypeError("exact search route repository required")
        self._uow_factory = uow_factory
        self._routes = routes

    async def require_route_for_request(
        self,
        request: SanitizedSearchRequest,
    ) -> SearchRouteAuthorization:
        if type(request) is not SanitizedSearchRequest:
            raise TypeError("exact sanitized search request required")
        async with self._uow_factory() as uow:
            route = await self._routes.require_issued_in_uow(
                uow,
                request.route_authorization_id,
            )
            await uow.rollback()
        return route


class _PrivacyReceiptAuthorityPort(SearchPrivacyAuthorityPort, Protocol):
    def receipt_id_for(self, generation: int) -> UUID: ...


class _SearchConsentEvidencePort(Protocol):
    async def require(
        self,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        purposes: tuple[str, ...],
        now: datetime,
    ) -> tuple[object, ...]: ...


class _SearchConsentRepository:
    """Web-search consent view that exposes the durable receipt generation."""

    def __init__(
        self,
        *,
        uow_factory: IdentityUnitOfWorkFactory,
        consents: object,
    ) -> None:
        self._uow_factory = uow_factory
        self._consents = consents

    async def require_current(
        self,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> tuple[UUID, int]:
        require_current_in_uow = getattr(self._consents, "require_current_in_uow", None)
        if not callable(require_current_in_uow):
            raise PermissionError("search_consent_repository_unavailable")
        async with self._uow_factory() as uow:
            receipt = await require_current_in_uow(uow, subject_id, purpose, now)
            if (
                type(receipt) is not ConsentReceipt
                or receipt.subject_id != subject_id
                or receipt.purpose is not purpose
                or not receipt.granted
            ):
                raise PermissionError("search_consent_repository_unavailable")
            generation = await uow.run_sync(lambda db: self._consent_generation(db, receipt))
            await uow.rollback()
        return receipt.id, generation

    @staticmethod
    def _consent_generation(db: UnitOfWorkProtocol, receipt: ConsentReceipt) -> int:
        row = db.exec_driver_sql(
            "SELECT count(*) FROM consent_receipts WHERE household_id=? AND subject_id=? "
            "AND purpose=? AND created_at<=?",
            (
                str(receipt.household_id),
                str(receipt.subject_id),
                receipt.purpose.value,
                utc_storage(receipt.created_at),
            ),
        ).fetchone()
        if row is None:
            raise PermissionError("search_consent_generation_unavailable")
        try:
            generation = int(row[0])
        except (TypeError, ValueError):
            raise PermissionError("search_consent_generation_unavailable") from None
        if generation < 1:
            raise PermissionError("search_consent_generation_unavailable")
        return generation


@dataclass(frozen=True, slots=True)
class _SearchAdapterProviderReviewSnapshot:
    review_version: str


class _ProbeBoundSearchAdapterProviderReviews:
    """Synchronous registry gate bound to the attested capability-probe snapshot.

    The durable SQL provider review remains authoritative on the turn-decision and
    immediate-before-I/O paths, where asynchronous unit-of-work checks are legal.
    """

    def __init__(self, probe: SearchCapabilityProbeRecord | None) -> None:
        self._probe = probe

    def require_current(
        self,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> object:
        probe = self._probe
        if (
            probe is None
            or provider != probe.provider
            or model != probe.model
            or purpose != "web_search"
            or not probe.measured_at <= now < probe.valid_until
        ):
            raise PermissionError("search_capability_review_not_current")
        return _SearchAdapterProviderReviewSnapshot(probe.provider_review_version)


class _AsyncSqlcipherProviderReviewsForSearchPolicy:
    def __init__(
        self,
        *,
        uow_factory: AsyncUnitOfWorkFactory,
        provider_reviews: SqlcipherCurrentProviderReviews,
    ) -> None:
        if type(provider_reviews) is not SqlcipherCurrentProviderReviews:
            raise TypeError("exact sqlcipher provider reviews required")
        self._uow_factory = uow_factory
        self._provider_reviews = provider_reviews

    async def require_current(
        self,
        provider: str,
        model: str,
        purpose: str,
        now: datetime,
    ) -> ProviderReviewRecordPort:
        def read(transaction: UnitOfWorkProtocol) -> bytes:
            review = self._provider_reviews.require_current(
                transaction, provider, model, purpose, now
            )
            if type(review) is not ProviderReviewV1:
                raise PermissionError("provider_review_not_current")
            return canonical_bytes(review)

        async with self._uow_factory() as uow:
            payload = await uow.run_sync(read)
            await uow.rollback()
        review = parse_contract_json(
            ProviderReviewV1, payload, max_bytes=32_768, require_canonical=True
        )
        return cast(ProviderReviewRecordPort, review)


class _ProductionSearchTurnAuthorityProvider:
    def __init__(
        self,
        *,
        sessions: SessionManager,
        identity: IdentityContextPort,
        profiles: ProfileProjectionPort,
        uow_factory: AsyncUnitOfWorkFactory,
        privacy_authority: _PrivacyReceiptAuthorityPort,
        consent_evidence: _SearchConsentEvidencePort,
        clock: ClockPort,
        status: _SearchStatusBridge | None = None,
    ) -> None:
        if type(sessions) is not SessionManager:
            raise TypeError("production session manager required")
        if not callable(getattr(identity, "require_current_for_turn", None)):
            raise TypeError("production identity context required")
        if not callable(getattr(profiles, "get_persona_projection", None)):
            raise TypeError("production profile projection required")
        if not callable(uow_factory):
            raise TypeError("production search authority uow factory required")
        if not callable(getattr(privacy_authority, "require_open", None)) or not callable(
            getattr(privacy_authority, "receipt_id_for", None)
        ):
            raise TypeError("production privacy authority required")
        if not callable(getattr(consent_evidence, "require", None)):
            raise TypeError("production consent evidence required")
        self._sessions = sessions
        self._identity = identity
        self._profiles = profiles
        self._uow_factory = uow_factory
        self._privacy_authority = privacy_authority
        self._consent_evidence = consent_evidence
        self._clock = clock
        self._status = status
        self._context_producer: PersonalizedTurnContextProvider | None = None

    def _binding_status(self) -> _SearchStatusBridge:
        status = self._status
        if type(status) is not _SearchStatusBridge:
            raise PermissionError("search_subject_binding_required")
        status._require_subject_source(self)
        return status

    def bind_producer(self, producer: PersonalizedTurnContextProvider) -> None:
        self._binding_status()
        if (
            type(producer) is not PersonalizedTurnContextProvider
            or self._context_producer is not None
            or producer._sessions is not self._sessions
            or producer._identity is not self._identity
            or producer._profiles is not self._profiles
            or producer._clock is not self._clock
            or producer._search_subjects is not self
        ):
            raise PermissionError("search_context_producer_mismatch")
        self._context_producer = producer

    def require_producer(self, producer: PersonalizedTurnContextProvider) -> None:
        self._binding_status()
        if (
            type(producer) is not PersonalizedTurnContextProvider
            or producer is not self._context_producer
        ):
            raise PermissionError("search_context_producer_mismatch")

    def _release_unstarted_producer(self, producer: PersonalizedTurnContextProvider) -> None:
        self.require_producer(producer)
        status = self._binding_status()
        # Installation is synchronous. Never reset an issued capture or original
        # in order to make a failed installation retryable.
        with status._lock:
            if status._subject_preparation is not None or status._slot is not None:
                raise RuntimeError("search_context_producer_already_used")
            self._context_producer = None

    async def prepare_subject(
        self,
        producer: PersonalizedTurnContextProvider,
        session: ActiveSessionContext,
        turn_id: UUID,
    ) -> tuple[PersonaProjection, SearchSubjectCapture]:
        self.require_producer(producer)
        status = self._binding_status()
        capture = status._prepare_subject(self, session.household_id, turn_id, session.id)
        try:
            decision = await self._identity.require_current_for_turn(turn_id)
            now = self._clock.now()
            if (
                type(decision) is not IdentityDecision
                or type(decision.status) is not IdentityStatus
                or type(decision.expires_at) is not datetime
                or decision.expires_at.tzinfo is None
                or decision.expires_at.utcoffset() is None
                or decision.expires_at <= now
            ):
                raise PermissionError("search_identity_unavailable")
            subject_id = decision.subject_id
            if decision.status is IdentityStatus.VERIFIED:
                if type(subject_id) is not UUID or subject_id.int == 0:
                    raise PermissionError("search_identity_unavailable")

                def read(tx: UnitOfWorkProtocol) -> tuple[str, int]:
                    assert subject_id is not None
                    return require_current_search_subject(
                        tx, household_id=session.household_id, subject_id=subject_id
                    )

                async with self._uow_factory() as uow:
                    class_value, generation = await uow.run_sync(read)
                    await uow.rollback()
                subject = SearchSubjectSnapshot(
                    session.household_id,
                    turn_id,
                    session.id,
                    "verified",
                    subject_id,
                    generation,
                    ProfileClass(class_value),
                    decision.expires_at,
                )
            else:
                if subject_id is not None:
                    raise PermissionError("search_identity_unavailable")
                subject = SearchSubjectSnapshot(
                    session.household_id,
                    turn_id,
                    session.id,
                    "guest",
                    None,
                    None,
                    ProfileClass.GUEST,
                    decision.expires_at,
                )
            if subject.expires_at <= self._clock.now():
                raise PermissionError("search_identity_unavailable")
            status._set_subject(self, capture, subject)
            projection = (
                _GUEST_PROJECTION
                if subject.subject_id is None
                else await self._profiles.get_persona_projection(
                    subject.household_id, subject.subject_id, now
                )
            )
            if (
                type(projection) is not PersonaProjection
                or projection.role != subject.profile_class.value
            ):
                raise PermissionError("search_profile_projection_stale")
            return projection, capture
        except BaseException:
            status._release_subject_capture(self, capture)
            raise

    def bind_context(
        self,
        producer: PersonalizedTurnContextProvider,
        capture: SearchSubjectCapture,
        context: ProviderTurnContext,
    ) -> None:
        self.require_producer(producer)
        self._binding_status()._bind_subject_context(self, capture, context)

    def release_turn(self, producer: PersonalizedTurnContextProvider, turn_id: UUID) -> None:
        self.require_producer(producer)
        self._binding_status()._release_subject_preparation(self, turn=turn_id)

    def release_capture(
        self, producer: PersonalizedTurnContextProvider, capture: SearchSubjectCapture
    ) -> None:
        self.require_producer(producer)
        self._binding_status()._release_subject_capture(self, capture)

    def release_session(self, producer: PersonalizedTurnContextProvider, session_id: UUID) -> None:
        self.require_producer(producer)
        self._binding_status()._release_subject_preparation(self, session=session_id)

    async def prepare(
        self,
        *,
        turn_id: UUID,
        provider_context: ProviderTurnContext,
    ) -> SearchTurnAuthorityContext:
        if type(turn_id) is not UUID:
            raise TypeError("search authority turn id must be an exact UUID")
        if type(provider_context) is not ProviderTurnContext:
            raise TypeError("exact provider turn context required")
        async with self._sessions.active_context_lease(turn_id) as session:
            now = self._clock.now()
            subject = self._binding_status()._subject_for_context(turn_id, provider_context)
            if (
                subject is None
                or subject.household_id != session.household_id
                or subject.context_session_id != session.id
                or subject.expires_at <= now
            ):
                raise PermissionError("search_subject_binding_required")
            subject_id = subject.subject_id
            profile_class = subject.profile_class
            identity_state = "guest" if subject.kind == "guest" else "identified"
            subject_generation = (
                1
                if subject.subject_authority_generation is None
                else subject.subject_authority_generation
            )
            self._privacy_authority.require_open()
            privacy_generation = getattr(self._privacy_authority, "current_generation", None)
            if type(privacy_generation) is not int or privacy_generation < 1:
                raise PermissionError("search_privacy_generation_unavailable")
            privacy_receipt_id = self._privacy_authority.receipt_id_for(privacy_generation)
            if type(privacy_receipt_id) is not UUID or privacy_receipt_id.int == 0:
                raise PermissionError("search_privacy_receipt_unavailable")
            consent_receipt_ids = await self._cloud_reasoning_consent_receipts(
                session,
                subject_id,
                now,
            )
            from tuntun_core.services.budget.month import singapore_month_key

            return SearchTurnAuthorityContext(
                profile_class=profile_class,
                identity_state=identity_state,
                household_id=session.household_id,
                subject_id=subject_id,
                session_id=session.id,
                turn_id=turn_id,
                subject_authority_generation=subject_generation,
                privacy_generation=privacy_generation,
                provider="openai",
                model="gpt-5.6-sol",
                no_web_requested=False,
                cloud_preflight=CloudPreflight(
                    cloud_state="ONLINE_ALLOWED",
                    reason_code="online_allowed",
                    reasoning_route_allowed=True,
                ),
                first_pass_input_token_ceiling=2_048,
                first_pass_output_token_ceiling=2_048,
                reasoning=SearchReasoningAuthorityMaterial(
                    household_id=session.household_id,
                    subject_id=subject_id,
                    session_id=session.id,
                    turn_id=turn_id,
                    max_input_bytes=8_388_608,
                    max_input_units=8_000,
                    privacy_receipt_id=privacy_receipt_id,
                    consent_receipt_ids=consent_receipt_ids,
                    redaction_receipt_id=privacy_receipt_id,
                    maximum_sensitivity=Sensitivity.HOUSEHOLD,
                    month_key=singapore_month_key(now),
                    usage_ceiling=LlmUsageUnits(
                        category="llm",
                        input_tokens=8_000,
                        output_tokens=4_096,
                    ),
                ),
            )

    async def _subject_authority(
        self,
        session: ActiveSessionContext,
        subject_id: UUID,
        now: datetime,
    ) -> tuple[ProfileClass, int]:
        if (
            type(session) is not ActiveSessionContext
            or type(session.household_id) is not UUID
            or session.household_id.int == 0
            or type(subject_id) is not UUID
            or subject_id.int == 0
        ):
            raise PermissionError("search_subject_authority_unavailable")
        projection = await self._profiles.get_persona_projection(
            session.household_id,
            subject_id,
            now,
        )
        if type(projection) is not PersonaProjection:
            raise TypeError("profile projection must be exact")
        try:
            projected_profile = ProfileClass(projection.role)
        except ValueError:
            raise PermissionError("search_profile_projection_stale") from None

        def require_subject(transaction: UnitOfWorkProtocol) -> tuple[str, int]:
            return require_current_search_subject(
                transaction, household_id=session.household_id, subject_id=subject_id
            )

        async with self._uow_factory() as uow:
            profile_value, authority_generation = await uow.run_sync(require_subject)
            await uow.rollback()
        profile_class = ProfileClass(profile_value)
        if profile_class is not projected_profile:
            raise PermissionError("search_profile_projection_stale")
        return profile_class, authority_generation

    async def _cloud_reasoning_consent_receipts(
        self,
        session: ActiveSessionContext,
        subject_id: UUID | None,
        now: datetime,
    ) -> tuple[UUID, ...]:
        records = await self._consent_evidence.require(
            session.household_id,
            subject_id,
            session.id,
            ("cloud_reasoning",),
            now,
        )
        receipt_ids = tuple(getattr(record, "receipt_id", None) for record in records)
        if (
            type(receipt_ids) is not tuple
            or len(receipt_ids) != 1
            or type(receipt_ids[0]) is not UUID
            or receipt_ids[0].int == 0
        ):
            raise PermissionError("search_reasoning_consent_required")
        return cast(tuple[UUID, ...], receipt_ids)


def _verified_subject_id(decision: object, observed_at: datetime) -> UUID | None:
    if type(decision) is not IdentityDecision:
        return None
    if decision.status is not IdentityStatus.VERIFIED:
        return None
    if decision.expires_at <= observed_at:
        return None
    if type(decision.subject_id) is not UUID:
        return None
    return decision.subject_id


class ProductionContainer:
    """Process-lifetime composition root; exactly one supervised reconciler."""

    __slots__ = (
        "core",
        "turn_coordinator",
        "session_manager",
        "core_process_lease",
        "budget_reconciler",
        "startup_turn_recovery",
        "budget_lifecycle",
        "reachy_transport_supervisor",
        "disconnect_safety",
        "current_reachy_session",
        "authenticated_reachy_control",
        "reachy_gateway",
        "reachy_stop_input",
        "reachy_stop_loop",
        "reachy_wss_server",
        "reachy_transport_lifecycle",
        "task1_identity",
        "identity_lifecycle",
        "privacy_post_response",
        "controlled_search",
        "action_memory",
        "timer_runtime",
        "timer_lifecycle",
        "offline_asr_lifecycle",
        "operational_views",
        "resilience",
        "readiness_dependencies",
        "simulated_guest_app",
        "_provider_secret_provider",
        "_runtime_provider_identities",
        "_owner_provider_budget_read_sources",
        "_start_claimed",
        "_stop_requested",
        "_search_status_lifecycle",
        "_search_status_bridge",
        "_search_status_repository",
    )

    def __init__(
        self,
        *,
        core: CoreContainer,
        core_process_lease: CoreProcessLease,
        budget_reconciler: ExpiredBudgetReconciler,
        startup_turn_recovery: StartupTurnRecovery,
        budget_lifecycle: BudgetReconciliationSupervisor,
        turn_coordinator: TurnCoordinator | None = None,
        session_manager: SessionManager | None = None,
        reachy_transport_supervisor: ReachyTransportSupervisorState | None = None,
        disconnect_safety: CoreDisconnectSafetyFacade | None = None,
        current_reachy_session: CurrentReachySessionChannel | None = None,
        authenticated_reachy_control: AuthenticatedControlClient | None = None,
        reachy_gateway: ReachyGateway | None = None,
        reachy_stop_input: ReachySignedStopInputPort | None = None,
        reachy_stop_loop: ReachyStopLoop | None = None,
        reachy_wss_server: ReachyWssServer | None = None,
        reachy_transport_lifecycle: ProductionReachyLifecycle | None = None,
        task1_identity: Task1IdentityContainer | None = None,
        identity_lifecycle: Task1IdentityRuntimeSupervisor | None = None,
        privacy_post_response: PrivacyPostResponseProductionRuntime | None = None,
        controlled_search: ControlledSearchProductionRuntime | None = None,
        action_memory: ActionMemoryRuntime | None = None,
        timer_runtime: TimerRuntime | None = None,
        timer_lifecycle: TimerRuntimeSupervisor | None = None,
        operational_views: OperationalViews | None = None,
        resilience: ProductionResilienceRuntime | None = None,
        search_status_lifecycle: SearchStatusLifecycle | None = None,
        search_status_bridge: _SearchStatusBridge | None = None,
        search_status_repository: SqlSearchStatusRepository | None = None,
    ) -> None:
        if budget_lifecycle.reconciler is not budget_reconciler:
            raise TypeError("production reconciler identity mismatch")
        if budget_lifecycle.startup_recovery is not startup_turn_recovery:
            raise TypeError("production startup recovery identity mismatch")
        if startup_turn_recovery.process_lease is not core_process_lease:
            raise TypeError("production process lease identity mismatch")
        self.core = core
        self.turn_coordinator = turn_coordinator
        self.session_manager = session_manager
        self.core_process_lease = core_process_lease
        self.budget_reconciler = budget_reconciler
        self.startup_turn_recovery = startup_turn_recovery
        self.budget_lifecycle = budget_lifecycle
        self.reachy_transport_supervisor = reachy_transport_supervisor
        self.disconnect_safety = disconnect_safety
        self.current_reachy_session = current_reachy_session
        self.authenticated_reachy_control = authenticated_reachy_control
        self.reachy_gateway = reachy_gateway
        self.reachy_stop_input = reachy_stop_input
        self.reachy_stop_loop = reachy_stop_loop
        self.reachy_wss_server = reachy_wss_server
        self.reachy_transport_lifecycle = reachy_transport_lifecycle
        self.task1_identity = task1_identity
        self.identity_lifecycle = identity_lifecycle
        self.privacy_post_response = privacy_post_response
        self.controlled_search = controlled_search
        self._search_status_lifecycle = search_status_lifecycle
        self._search_status_bridge = search_status_bridge
        self._search_status_repository = search_status_repository
        self.action_memory = action_memory
        self.timer_runtime = timer_runtime
        self.timer_lifecycle = timer_lifecycle
        self.offline_asr_lifecycle = OfflineAsrStatusLifecycle(core.clock)
        self.operational_views = operational_views
        self._provider_secret_provider: SecretProvider | None = None
        self._runtime_provider_identities: RuntimeProviderIdentityReader | None = None
        self._owner_provider_budget_read_sources: OwnerProviderBudgetReadSources | None = None
        self._start_claimed = False
        self._stop_requested = False
        core_resilience = getattr(core, "resilience", None)
        if (
            resilience is not None
            and core_resilience is not None
            and core_resilience is not resilience
        ):
            raise TypeError("production resilience composition mismatch")
        self.resilience = resilience if resilience is not None else core_resilience
        if (task1_identity is None) != (identity_lifecycle is None):
            raise TypeError("production identity composition incomplete")
        if identity_lifecycle is not None and identity_lifecycle.identity is not task1_identity:
            raise TypeError("production identity lifecycle mismatch")
        if (timer_runtime is None) != (timer_lifecycle is None):
            raise TypeError("production timer composition incomplete")
        if timer_lifecycle is not None and timer_lifecycle.runtime is not timer_runtime:
            raise TypeError("production timer lifecycle mismatch")
        reachy_components = (
            reachy_transport_supervisor,
            disconnect_safety,
            current_reachy_session,
            authenticated_reachy_control,
            reachy_gateway,
            reachy_stop_input,
            reachy_stop_loop,
            reachy_wss_server,
            reachy_transport_lifecycle,
        )
        if any(component is not None for component in reachy_components):
            if not all(component is not None for component in reachy_components):
                raise TypeError("production reachy transport composition incomplete")
            if reachy_transport_supervisor is None or current_reachy_session is None:
                raise TypeError("production reachy readiness composition incomplete")
            readiness_dependencies: tuple[ReadinessDependency, ...] = (
                reachy_transport_supervisor,
                current_reachy_session,
                budget_lifecycle,
            )
        else:
            readiness_dependencies = (budget_lifecycle,)
        if identity_lifecycle is not None:
            readiness_dependencies = (identity_lifecycle, *readiness_dependencies)
        if privacy_post_response is not None:
            readiness_dependencies = (
                *readiness_dependencies,
                privacy_post_response.lifecycle,
            )
        if timer_lifecycle is not None:
            readiness_dependencies = (*readiness_dependencies, timer_lifecycle)
        self.readiness_dependencies = readiness_dependencies
        self.simulated_guest_app: InstalledSimulatedGuestApp | None = None

    def require_operational_views(self) -> OperationalViews:
        if self.operational_views is None:
            raise RuntimeError("production_operational_views_not_configured")
        return self.operational_views

    def require_owner_provider_budget_read_sources(self) -> OwnerProviderBudgetReadSources:
        sources = self._owner_provider_budget_read_sources
        if type(sources) is not OwnerProviderBudgetReadSources:
            raise RuntimeError("production_owner_provider_budget_read_sources_not_configured")
        return sources

    def owner_reachy_access_read_sources(
        self, boundary: OwnerApiBoundaryConfig
    ) -> OwnerReachyAccessReadSources:
        privacy_authority = (
            None if self.privacy_post_response is None else self.privacy_post_response.authority
        )
        if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
            raise TypeError("production owner privacy authority must be exact")
        return OwnerReachyAccessReadSources(
            boundary=boundary,
            supervisor=self.reachy_transport_supervisor,
            current_session=self.current_reachy_session,
            privacy_authority=privacy_authority,
        )

    def owner_offline_read_sources(
        self, boundary: OwnerApiBoundaryConfig
    ) -> OwnerOfflineReadSources:
        privacy_authority = (
            None if self.privacy_post_response is None else self.privacy_post_response.authority
        )
        if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
            raise TypeError("production owner privacy authority must be exact")
        return OwnerOfflineReadSources(
            boundary=boundary,
            lifecycle=self.offline_asr_lifecycle,
            privacy_authority=privacy_authority,
        )

    def owner_privacy_read_sources(
        self, boundary: OwnerApiBoundaryConfig
    ) -> OwnerPrivacyReadSources:
        from .owner_privacy_sources import OwnerPrivacyReadSources

        return OwnerPrivacyReadSources.from_production(self, boundary)

    @classmethod
    def build(
        cls,
        *,
        reachy: Any,
        sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
        timer_prompt_player: FixedPromptPlayerPort,
        task1_identity_key_provider: Task1IdentityKeyProviderPort,
        clock: ClockPort,
        price_catalog: PriceCatalog,
        budget_evidence: BudgetEvidenceService,
        provider_defaults_path: Path,
        task1_capability_stage: CapabilityStagePort | None = None,
        task1_search_feature_state: Literal["absent", "present"] = "absent",
        reachy_endpoint: Any | None = None,
        reachy_tls_context: object | None = None,
        reachy_device_registry: Any | None = None,
        reachy_pairing_keys: Any | None = None,
        reachy_duplex_state: Any | None = None,
        reachy_handler: Any | None = None,
        reachy_time_issuer: Any | None = None,
        reachy_serve_factory: Any | None = None,
        reachy_client_certificate_verifier: Any | None = None,
        reachy_session_ready_timeout: float = 2.0,
        timer_tick_seconds: float = 1.0,
        privacy_post_response_enabled: bool = False,
        privacy_process_epoch: UUID | None = None,
        privacy_component_ports: Mapping[str, object] | None = None,
        privacy_audit_appender: object | None = None,
    ) -> ProductionContainer:
        if timer_prompt_player is None:
            raise TypeError("timer_prompt_player_required")
        return cls._build_shared(
            reachy=reachy,
            sqlcipher_uow_factory=sqlcipher_uow_factory,
            timer_prompt_player=timer_prompt_player,
            task1_identity_key_provider=task1_identity_key_provider,
            clock=clock,
            price_catalog=price_catalog,
            budget_evidence=budget_evidence,
            provider_defaults_path=provider_defaults_path,
            task1_capability_stage=task1_capability_stage,
            task1_search_feature_state=task1_search_feature_state,
            reachy_endpoint=reachy_endpoint,
            reachy_tls_context=reachy_tls_context,
            reachy_device_registry=reachy_device_registry,
            reachy_pairing_keys=reachy_pairing_keys,
            reachy_duplex_state=reachy_duplex_state,
            reachy_handler=reachy_handler,
            reachy_time_issuer=reachy_time_issuer,
            reachy_serve_factory=reachy_serve_factory,
            reachy_client_certificate_verifier=reachy_client_certificate_verifier,
            reachy_session_ready_timeout=reachy_session_ready_timeout,
            timer_tick_seconds=timer_tick_seconds,
            privacy_post_response_enabled=privacy_post_response_enabled,
            privacy_process_epoch=privacy_process_epoch,
            privacy_component_ports=privacy_component_ports,
            privacy_audit_appender=privacy_audit_appender,
        )

    @classmethod
    def build_guest_ptt(
        cls,
        *,
        reachy: ReachyLivePttSafetyAuthority,
        sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
        task1_identity_key_provider: Task1IdentityKeyProviderPort,
        clock: ClockPort,
        price_catalog: PriceCatalog,
        budget_evidence: BudgetEvidenceService,
        provider_defaults_path: Path,
    ) -> ProductionContainer:
        """Build the tool-free installed Guest/PTT lifetime without a timer owner."""
        if type(reachy) is not ReachyLivePttSafetyAuthority:
            raise TypeError("production_guest_ptt_safety_authority_required")
        return cls._build_shared(
            reachy=reachy,
            sqlcipher_uow_factory=sqlcipher_uow_factory,
            timer_prompt_player=None,
            task1_identity_key_provider=task1_identity_key_provider,
            clock=clock,
            price_catalog=price_catalog,
            budget_evidence=budget_evidence,
            provider_defaults_path=provider_defaults_path,
        )

    @classmethod
    def _build_shared(
        cls,
        *,
        reachy: Any,
        sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
        timer_prompt_player: FixedPromptPlayerPort | None,
        task1_identity_key_provider: Task1IdentityKeyProviderPort,
        clock: ClockPort,
        price_catalog: PriceCatalog,
        budget_evidence: BudgetEvidenceService,
        provider_defaults_path: Path,
        task1_capability_stage: CapabilityStagePort | None = None,
        task1_search_feature_state: Literal["absent", "present"] = "absent",
        reachy_endpoint: Any | None = None,
        reachy_tls_context: object | None = None,
        reachy_device_registry: Any | None = None,
        reachy_pairing_keys: Any | None = None,
        reachy_duplex_state: Any | None = None,
        reachy_handler: Any | None = None,
        reachy_time_issuer: Any | None = None,
        reachy_serve_factory: Any | None = None,
        reachy_client_certificate_verifier: Any | None = None,
        reachy_session_ready_timeout: float = 2.0,
        timer_tick_seconds: float = 1.0,
        privacy_post_response_enabled: bool = False,
        privacy_process_epoch: UUID | None = None,
        privacy_component_ports: Mapping[str, object] | None = None,
        privacy_audit_appender: object | None = None,
    ) -> ProductionContainer:
        if timer_prompt_player is None and type(reachy) is not ReachyLivePttSafetyAuthority:
            raise TypeError("production_guest_ptt_safety_authority_required")
        application_paths = ApplicationPaths.create()
        configured_state_root = application_paths.data
        if type(application_paths) is not ApplicationPaths:
            raise TypeError("production_application_paths_required")
        application_paths.revalidate()
        if not configured_state_root.is_absolute():
            raise ValueError("production_state_root_requires_absolute_path")
        if configured_state_root != application_paths.data:
            raise ValueError("production_state_root_application_paths_mismatch")
        installation_layout = ReleaseLayout.for_home(owner_home())
        if (
            installation_layout.root != application_paths.root
            or installation_layout.data != application_paths.data
            or installation_layout.database != configured_state_root / _PRODUCTION_DATABASE_NAME
        ):
            raise ValueError("production_owner_lockout_layout_mismatch")
        owner_lockout_authority = ClosedEnrollmentAuthority(
            installation_layout,
            sqlcipher_uow_factory,
            execution_provenance="installed_intact",
        )
        provider_defaults = load_provider_defaults(provider_defaults_path)
        lease = CoreProcessLease.acquire(
            configured_state_root / "core-process.lock",
        )
        try:
            required_reachy_transport_parts = (
                reachy_endpoint,
                reachy_tls_context,
                reachy_device_registry,
                reachy_pairing_keys,
                reachy_duplex_state,
                reachy_handler,
                reachy_time_issuer,
            )
            owns_reachy_transport = all(
                component is not None for component in required_reachy_transport_parts
            )
            if any(component is not None for component in required_reachy_transport_parts) and (
                not owns_reachy_transport
            ):
                raise TypeError("production reachy transport composition incomplete")
            secrets = MacOSKeychainSecretProvider()
            controlled_search_provider_secret_provider = _production_provider_secret_provider(
                None,
                enabled=True,
                allow_test_provider_secret_provider=False,
            )
            privacy_authority: Any | None = None
            if privacy_post_response_enabled:
                from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore

                privacy_authority = PrivacyAuthorityStore(
                    process_epoch=uuid4()
                    if privacy_process_epoch is None
                    else privacy_process_epoch,
                    initial_generation=1,
                    observation_clock=clock,
                )
            operations = PrivacyOperationTracker(privacy_authority)
            search_status_lifecycle = None
            search_status_bridge = None
            search_status_repository = None
            if privacy_authority is not None:
                process_epoch = privacy_authority.state_snapshot().process_epoch
                search_status_lifecycle = SearchStatusLifecycle(process_epoch)
                search_status_bridge = _SearchStatusBridge(process_epoch=process_epoch, clock=clock)
                search_status_bridge._configure_process_binding(
                    _SearchProcessBinding(
                        lease=lease,
                        factory=sqlcipher_uow_factory,
                        database=configured_state_root / _PRODUCTION_DATABASE_NAME,
                        epoch=process_epoch,
                    )
                )
                search_status_repository = SqlSearchStatusRepository(
                    budget_evidence=budget_evidence,
                    clock=clock,
                    status=search_status_bridge._worker_facet(),
                )
            task1_keys = task1_identity_key_provider.current_keys()
            runtime_provider_identities = _production_runtime_provider_identities()
            provider_reviews = SqlcipherCurrentProviderReviews(
                runtime_provider_identities,
            )
            budget_guard = BudgetGuard(
                sqlcipher_uow_factory,
                clock,
                price_catalog,
                provider_reviews,
                budget_evidence,
                hard_limit=provider_defaults.budget.hard_limit_micros_sgd,
                soft_limit=provider_defaults.budget.soft_limit_micros_sgd,
                reservation_expiry_seconds=provider_defaults.budget.reservation_expiry_seconds,
            )
            install_task1_sqlcipher_repository_facades(
                sqlcipher_uow_factory,
                clock,
                task1_keys,
                budget_guard,
            )
            task1_identity = build_task1_identity_container(
                sqlcipher_uow_factory,
                clock,
                task1_keys,
                owner_lockout_authority=owner_lockout_authority,
                budget_guard=budget_guard,
                capability_stage=task1_capability_stage,
                search_feature_state=task1_search_feature_state,
                action_authorities_installed=True,
                privacy_authority=privacy_authority,
            )
            action_memory = build_sqlcipher_action_memory_runtime(
                sqlcipher_uow_factory,
                clock,
                task1_keys,
                identity_services=task1_identity.identity_services,
                budget_evidence=budget_evidence,
                privacy_authority=privacy_authority,
            )
            identity_lifecycle = Task1IdentityRuntimeSupervisor(
                task1_identity,
                prepared_mutations=ExpiredPreparedMutationReconciler(
                    cast(PreparedExpiryUnitOfWorkFactoryPort, sqlcipher_uow_factory), clock
                ),
            )
            timer_runtime: TimerRuntime | None = None
            timer_lifecycle: TimerRuntimeSupervisor | None = None
            if timer_prompt_player is not None:
                timer_runtime = build_sqlcipher_timer_runtime(
                    sqlcipher_uow_factory,
                    clock,
                    task1_keys,
                )
                timer_lifecycle = TimerRuntimeSupervisor(
                    timer_runtime,
                    clock,
                    timer_prompt_player,
                    tick_seconds=timer_tick_seconds,
                )
            owner_provider_budget_read_sources = OwnerProviderBudgetReadSources(
                provider_defaults=provider_defaults,
                price_catalog=price_catalog,
                runtime_identities=runtime_provider_identities,
                activation_evidence=SqlCloudActivationEvidenceStore(
                    sqlcipher_uow_factory,
                    stt_verifier=ProductionCloudSttActivationEvidenceVerifier(
                        commitment_root=task1_keys.receipt.root_key,
                        key_id=task1_keys.receipt.key_id,
                    ),
                    tts_verifier=ProductionCloudTtsActivationEvidenceVerifier(
                        commitment_root=task1_keys.receipt.root_key,
                        key_id=task1_keys.receipt.key_id,
                    ),
                    clock=clock,
                ),
            )
            resilience = build_production_resilience_runtime(
                clock=clock,
                transient_provider_errors=(TransientProviderError,),
            )
            qwen_activation_store = SqlQwenActivationStore(
                commitment_root=task1_keys.receipt.root_key,
                key_id=task1_keys.receipt.key_id,
                catalog=price_catalog,
                action_parameter_root=task1_keys.action_parameters.root_key,
            )
            privacy_route_receipts = PrivacyRouteReceiptRepository(
                sqlcipher_uow_factory,
                clock=clock,
                receipt_hmac_root=task1_keys.receipt.root_key,
                receipt_hmac_key_id=task1_keys.receipt.key_id,
            )
            route_authorizer = _build_production_route_authorizer(
                sqlcipher_uow_factory=sqlcipher_uow_factory,
                clock=clock,
                task1_identity=task1_identity,
                runtime_provider_identities=runtime_provider_identities,
                privacy_receipts=privacy_route_receipts,
                qwen_activation_store=qwen_activation_store,
                privacy_authority=privacy_authority,
            )
            core = CoreContainer(
                sqlcipher_uow_factory=sqlcipher_uow_factory,
                clock=clock,
                route_authorizer=route_authorizer,
                price_catalog=price_catalog,
                provider_reviews=provider_reviews,
                budget_evidence=budget_evidence,
                provider_defaults=provider_defaults,
                budget_guard=budget_guard,
                qwen_activation_store=qwen_activation_store,
                qwen_commitment_root=task1_keys.receipt.root_key,
                qwen_commitment_key_id=task1_keys.receipt.key_id,
                qwen_action_parameter_root=task1_keys.action_parameters.root_key,
                resilience=resilience,
                privacy_route_receipt_repository=privacy_route_receipts,
                operations=operations,
            )
            turn_coordinator: TurnCoordinator | None = None
            reachy_stop_input: ReachySignedStopInputPort | None = None
            reachy_stop_loop: ReachyStopLoop | None = None
            if owns_reachy_transport:

                def active_turn_id() -> UUID | None:
                    if turn_coordinator is None:
                        return None
                    return turn_coordinator.active_turn_id()

                async def cancel_turn(turn_id: UUID, reason: str) -> None:
                    if turn_coordinator is None:
                        raise RuntimeError("production turn coordinator unavailable")
                    await turn_coordinator.cancel(turn_id, reason)

                reachy_transport_supervisor = ReachyTransportSupervisorState()
                disconnect_safety = CoreDisconnectSafetyFacade(
                    active_turn_id=active_turn_id,
                    cancel_turn=cancel_turn,
                )
                current_reachy_session = CurrentReachySessionChannel(safety=disconnect_safety)
                authenticated_reachy_control = AuthenticatedControlClient(current_reachy_session)
                reachy_gateway = ReachyGateway(authenticated_reachy_control, clock)
                reachy_runtime = reachy_gateway
            else:
                reachy_transport_supervisor = None
                disconnect_safety = None
                current_reachy_session = None
                authenticated_reachy_control = None
                reachy_gateway = None
                reachy_runtime = reachy
            reconciler = ExpiredBudgetReconciler(
                sqlcipher_uow_factory,
                clock,
                core.budget_guard,
            )
            lifecycle_provider = build_sqlcipher_lifecycle_external_action_provider(
                sqlcipher_uow_factory,
                clock,
                task1_keys,
                receipts=action_memory.action_receipts,
                budget_guard=core.budget_guard,
                action_results=action_memory.action_results,
                memory_queries=action_memory.memory_queries,
                subject_revocations=task1_identity.subject_revocation_cascade,
                destination_root=configured_state_root / "backups",
                secret_provider=secrets,
                privacy_authority=privacy_authority,
            )
            data_lifecycle_reconciler = DataLifecycleStartupReconciler(
                restore_switcher=KeychainRestoreSwitcher(
                    restore_boundary=SqlCipherFreshMacRestoreBoundary(),
                    secret_provider=secrets,
                    database_path=configured_state_root / _PRODUCTION_DATABASE_NAME,
                ),
                restore_stager=KeychainRecoveryStager(
                    secret_provider=secrets,
                    staging_inventory_path=configured_state_root / _RECOVERY_STAGING_INVENTORY_NAME,
                ),
                ownership_reconcile=InstallationOwnershipReconciler(
                    configured_state_root / _PRODUCTION_DATABASE_NAME,
                    sqlcipher_uow_factory,
                ).reconcile,
                profile_deletions=lifecycle_provider.profile_deletions,
                action_results=action_memory.action_results,
            )
            startup_recovery = StartupTurnRecovery(
                reachy_runtime,
                reconciler,
                sqlcipher_uow_factory,
                clock,
                lease,
                data_lifecycle_reconciler=data_lifecycle_reconciler,
            )
            resilience = replace(
                resilience,
                restart_recovery=startup_recovery.restart_recovery,
            )
            core.resilience = resilience
            lifecycle = BudgetReconciliationSupervisor(
                reconciler,
                startup_recovery,
                before_lease_release=identity_lifecycle.stop_prepared_mutations,
            )
            turn_coordinator = TurnCoordinator(
                core.budget_guard,
                reachy_runtime,
                clock,
                privacy_authority=privacy_authority,
                operations=operations,
            )
            if owns_reachy_transport:
                if (
                    reachy_endpoint is None
                    or reachy_tls_context is None
                    or reachy_device_registry is None
                    or reachy_pairing_keys is None
                    or reachy_duplex_state is None
                    or reachy_handler is None
                    or reachy_time_issuer is None
                    or reachy_transport_supervisor is None
                    or current_reachy_session is None
                    or disconnect_safety is None
                    or reachy_gateway is None
                ):
                    raise TypeError("production reachy transport composition incomplete")
                reachy_stop_input = ReachySignedStopInputPort()
                reachy_stop_loop = ReachyStopLoop(
                    stop_input=reachy_stop_input,
                    coordinator=turn_coordinator,
                    reachy=reachy_gateway,
                )
                reachy_wss_server = ReachyWssServer(
                    cast(ReachyEndpoint, reachy_endpoint),
                    tls_context=reachy_tls_context,
                    device_registry=cast(ReachyDeviceRegistry, reachy_device_registry),
                    pairing_keys=cast(ReachyPairingKeys, reachy_pairing_keys),
                    state=cast(ReachyDuplexState, reachy_duplex_state),
                    handler=cast(ReachyHandler, reachy_handler),
                    event_ingress=ProductionReachySignedEventIngress(
                        PersistentSequenceStore(sqlcipher_uow_factory),
                        stop_input=reachy_stop_input,
                    ),
                    sessions=current_reachy_session,
                    readiness=reachy_transport_supervisor,
                    time_issuer=cast(ReachyTimeIssuer, reachy_time_issuer),
                    clock=clock,
                    session_factory=cast(ReachySessionFactory, CoreReachySession),
                    serve_factory=reachy_serve_factory,
                    client_certificate_verifier=reachy_client_certificate_verifier,
                )
                reachy_transport_lifecycle = ProductionReachyLifecycle(
                    wss_server=reachy_wss_server,
                    current_session=current_reachy_session,
                    disconnect_safety=disconnect_safety,
                    budget_lifecycle=lifecycle,
                    process_lease=lease,
                    session_ready_timeout=reachy_session_ready_timeout,
                    stop_loop=reachy_stop_loop,
                )
            else:
                reachy_wss_server = None
                reachy_transport_lifecycle = None
            session_manager = SessionManager(turn_coordinator)
            privacy_post_response = cls._build_privacy_post_response_runtime(
                enabled=privacy_post_response_enabled,
                core=core,
                sessions=session_manager,
                coordinator=turn_coordinator,
                reconciler=reconciler,
                clock=clock,
                component_ports=privacy_component_ports,
                audit_appender=privacy_audit_appender,
            )
            if timer_runtime is not None:
                install_timer_action_provider(
                    action_memory.action_provider_registry,
                    timer_runtime,
                    action_memory.action_receipts,
                )
            install_lifecycle_external_action_provider(
                action_memory.action_provider_registry,
                lifecycle_provider,
            )
            require_lifecycle_external_action_provider_ready(
                action_memory.action_provider_registry,
            )
            backup_provider = build_backup_external_action_provider(
                task1_keys,
                receipts=action_memory.action_receipts,
                destination_root=configured_state_root / "backups",
                database_path=configured_state_root / _PRODUCTION_DATABASE_NAME,
                async_uow_factory=sqlcipher_uow_factory,
                clock=clock,
                secret_provider=secrets,
            )
            install_backup_external_action_provider(
                action_memory.action_provider_registry,
                backup_provider,
            )
            require_backup_external_action_provider_ready(
                action_memory.action_provider_registry,
            )
            container = cls(
                core=core,
                turn_coordinator=turn_coordinator,
                session_manager=session_manager,
                core_process_lease=lease,
                budget_reconciler=reconciler,
                startup_turn_recovery=startup_recovery,
                budget_lifecycle=lifecycle,
                reachy_transport_supervisor=reachy_transport_supervisor,
                disconnect_safety=disconnect_safety,
                current_reachy_session=current_reachy_session,
                authenticated_reachy_control=authenticated_reachy_control,
                reachy_gateway=reachy_gateway,
                reachy_stop_input=reachy_stop_input,
                reachy_stop_loop=reachy_stop_loop,
                reachy_wss_server=reachy_wss_server,
                reachy_transport_lifecycle=reachy_transport_lifecycle,
                task1_identity=task1_identity,
                identity_lifecycle=identity_lifecycle,
                privacy_post_response=privacy_post_response,
                search_status_lifecycle=search_status_lifecycle,
                search_status_bridge=search_status_bridge,
                search_status_repository=search_status_repository,
                action_memory=action_memory,
                timer_runtime=timer_runtime,
                timer_lifecycle=timer_lifecycle,
                resilience=resilience,
            )
            container._provider_secret_provider = controlled_search_provider_secret_provider
            container._runtime_provider_identities = runtime_provider_identities
            container._owner_provider_budget_read_sources = owner_provider_budget_read_sources
            container.operational_views = build_production_operational_views(
                sqlcipher_uow_factory=sqlcipher_uow_factory,
                clock=clock,
                budget_evidence=budget_evidence,
                price_catalog=price_catalog,
                soft_cap_micros_sgd=provider_defaults.budget.soft_limit_micros_sgd,
                hard_cap_micros_sgd=provider_defaults.budget.hard_limit_micros_sgd,
                audit_chain_keys={
                    task1_keys.audit_chain.key_id: task1_keys.audit_chain.root_key,
                },
                identity_lifecycle=identity_lifecycle,
                budget_lifecycle=lifecycle,
                timer_lifecycle=timer_lifecycle,
                action_provider_registry=action_memory.action_provider_registry,
                state_root=configured_state_root,
                reachy_readiness_dependencies=tuple(
                    dependency
                    for dependency in (reachy_transport_supervisor, current_reachy_session)
                    if dependency is not None
                ),
                privacy_worker=None
                if privacy_post_response is None
                else privacy_post_response.worker,
            )
            return container
        except BaseException:
            lease.release_after_shutdown()
            raise

    def build_openai_live_voice_client(self) -> object:
        """Build one turn-owned OpenAI client from production-held authorities."""

        runtime_provider_identities = self._runtime_provider_identities
        provider_secret_provider = self._provider_secret_provider
        if (
            provider_secret_provider is None
            or type(runtime_provider_identities)
            is not _FixedPathKeychainRuntimeProviderIdentityReader
        ):
            raise RuntimeError("live_voice_provider_runtime_required")
        return build_openai_client_from_runtime_identity(
            provider_secret_provider,
            runtime_provider_identities,
        )

    def compose_controlled_search(
        self,
        *,
        identity: IdentityContextPort,
        profiles: ProfileProjectionPort,
        citation_head_transport: Any | None = None,
        source_resolver: object | None = None,
        citation_compliance: object | None = None,
        search_capability_probe: SearchCapabilityProbeRecord | None = None,
        commitment_root: bytes,
        commitment_key_id: str,
        redaction_policy_version: str = "cw02-search-redaction-v1",
    ) -> ControlledSearchProductionRuntime:
        """Compose the production-owned CW02 controlled-search workflow for this app."""

        if self.controlled_search is not None:
            raise RuntimeError("controlled_search_already_composed")
        if self.task1_identity is None or self.identity_lifecycle is None:
            raise RuntimeError("controlled_search_identity_runtime_required")
        if self.privacy_post_response is None:
            raise RuntimeError("controlled_search_privacy_runtime_required")
        status = self._search_status_bridge
        status_repository = self._search_status_repository
        if status is None or status_repository is None or self._search_status_lifecycle is None:
            raise RuntimeError("controlled_search_status_graph_required")
        process = status._process_binding
        if (
            type(process) is not _SearchProcessBinding
            or process._lease is not self.core_process_lease
            or process._factory is not self.core.sqlcipher_uow_factory
            or process._epoch != status.process_epoch
        ):
            raise TypeError("production_search_process_binding_required")
        process._lease.require_held()
        if self.turn_coordinator is None or self.session_manager is None:
            raise RuntimeError("controlled_search_turn_runtime_required")
        sessions = self.session_manager

        def resolve_search_admission(turn_id: UUID) -> SessionAdmission:
            admission = sessions.active
            if admission is None or admission.turn_id != turn_id:
                raise PermissionError("search_admission_unavailable")
            return admission

        runtime_provider_identities = self._runtime_provider_identities
        provider_secret_provider = self._provider_secret_provider
        if (
            runtime_provider_identities is None
            or provider_secret_provider is None
            or type(runtime_provider_identities)
            is not _FixedPathKeychainRuntimeProviderIdentityReader
        ):
            raise RuntimeError("controlled_search_provider_runtime_required")
        if type(commitment_root) is not bytes or len(commitment_root) != 32:
            raise ValueError("controlled search commitment root must be exactly 32 bytes")
        if type(commitment_key_id) is not str or not commitment_key_id.strip():
            raise ValueError("controlled search commitment key id required")
        privacy_authority = cast(
            _PrivacyReceiptAuthorityPort,
            self.privacy_post_response.authority,
        )
        if not callable(getattr(privacy_authority, "require_open", None)) or not callable(
            getattr(privacy_authority, "receipt_id_for", None)
        ):
            raise TypeError("controlled search privacy authority required")
        from tuntun_core.adapters.network.bodyless_link_preflight import (
            PinnedBodylessHeadTransport,
        )
        from tuntun_core.adapters.network.public_resolver import SystemPublicResolver
        from tuntun_core.adapters.openai.search import (
            OpenAISearchWireIntent,
            build_openai_search_reasoning_wire_request,
            build_openai_search_wire_body_for_intent,
        )
        from tuntun_core.services.providers.attempts import AttemptRunner
        from tuntun_core.services.providers.search_capability_probe import SearchAdapterRegistry
        from tuntun_core.services.search.active_tasks import (
            ActiveTaskTrackedSearchAdapter,
            SearchFirstPassTaskCanceller,
        )
        from tuntun_core.services.search.citation_compliance import (
            CitationPresentationComplianceStore,
        )
        from tuntun_core.services.search.consent_budget import SearchBudgetService
        from tuntun_core.services.search.mode_policy import WebModePolicy
        from tuntun_core.services.search.normalizer import SourceNormalizer
        from tuntun_core.services.search.provider_execution import SearchProviderExecutionAuthority
        from tuntun_core.services.search.receipts import ControlledSearchReceiptStore
        from tuntun_core.services.search.source_gate import PublicResolverPort, SourceGate

        if citation_compliance is None:
            citation_compliance = CitationPresentationComplianceStore()
        if type(citation_compliance) is not CitationPresentationComplianceStore:
            raise TypeError("controlled search citation compliance store required")
        head_transport = (
            PinnedBodylessHeadTransport()
            if citation_head_transport is None
            else citation_head_transport
        )
        if not callable(getattr(head_transport, "head", None)):
            raise TypeError("controlled search citation head transport required")
        resolver = SystemPublicResolver() if source_resolver is None else source_resolver
        source_gate = SourceGate(cast(PublicResolverPort, resolver))

        def build_first_pass_wire_body(intent: SearchRequestIntent) -> bytes:
            return build_openai_search_wire_body_for_intent(
                OpenAISearchWireIntent(
                    query_fragment=intent.query_fragment,
                    locale=intent.locale,
                    freshness_need=intent.freshness_need,
                    result_cap=intent.result_cap,
                )
            )

        def build_search_reasoner(
            execution: SearchReasoningAttemptExecutionAuthority,
        ) -> _ManagedOpenAISearchReasoner:
            return _ManagedOpenAISearchReasoner(
                credentials=provider_secret_provider,
                runtime_identities=runtime_provider_identities,
                execution=execution,
            )

        clock = self.core.clock
        uow_factory = self.core.sqlcipher_uow_factory
        identity_uow_factory = cast(IdentityUnitOfWorkFactory, self.task1_identity.uow_factory)
        routes = SqlSearchRouteAuthorizations()
        provider_reviews = SqlcipherCurrentProviderReviews(runtime_provider_identities)
        policy_versions = StaticSearchPolicyVersion("search-policy-v1")
        prerequisites = SqlSearchRouteAuthoritativePrerequisites(
            provider_reviews=provider_reviews,
            citation_compliance=citation_compliance,
            privacy_authority=privacy_authority,
            policy_versions=policy_versions,
        )
        if self.resilience is None:
            raise RuntimeError("controlled_search_resilience_runtime_required")
        web_search_circuit_breaker = self.resilience.provider_circuit_breakers[
            ProviderCircuitKey(provider="openai", purpose="web_search")
        ]
        search_execution = SearchProviderExecutionAuthority(
            uow_factory=uow_factory,
            routes=routes,
            prerequisites=prerequisites,
            budget=self.core.budget_guard,
            gateway=self.core.provider_gateway,
            budget_evidence=self.core.budget_evidence,
            clock=clock,
            commitment_root=commitment_root,
            provider_circuit_breaker=web_search_circuit_breaker,
        )
        openai_search = _ManagedOpenAISearch(
            credentials=provider_secret_provider,
            runtime_identities=runtime_provider_identities,
            execution=search_execution,
            validator=SearchOutputValidator(
                clock=clock,
                commitment_root=commitment_root,
                commitment_key_id=commitment_key_id,
            ),
        )
        active_canceller_name = "controlled-openai-search"
        active_search_tasks = SearchFirstPassTaskCanceller()
        self.task1_identity.search_active_tasks.register(
            active_canceller_name,
            active_search_tasks,
        )
        try:
            tracked_openai_search = ActiveTaskTrackedSearchAdapter(
                adapter=openai_search,
                routes=_SqlSearchRouteLookup(
                    uow_factory=uow_factory,
                    routes=routes,
                ),
                active_tasks=active_search_tasks,
            )
            search_adapters = SearchAdapterRegistry(
                runtime_identities=runtime_provider_identities,
                provider_reviews=_ProbeBoundSearchAdapterProviderReviews(search_capability_probe),
                citation_reviews=citation_compliance,
                clock=clock,
                attestation_root=commitment_root,
                attestation_key_id=commitment_key_id,
            )
            if search_capability_probe is not None:
                search_adapters.register_openai(search_capability_probe, tracked_openai_search)
            citation_registries = InMemoryCitationRegistryManager(
                source_gate=source_gate,
                head_transport=head_transport,
                clock=clock,
            )
            subject_contexts = _ProductionSearchTurnAuthorityProvider(
                sessions=sessions,
                identity=identity,
                profiles=profiles,
                uow_factory=uow_factory,
                privacy_authority=privacy_authority,
                consent_evidence=cast(
                    _SearchConsentEvidencePort,
                    self.task1_identity.identity_services.consent_evidence,
                ),
                clock=clock,
                status=status,
            )
            workflow = ControlledSearchWorkflow(
                operations=cast(PrivacyOperationTracker, self.core.operations),
                resolve_admission=resolve_search_admission,
                authority_provider=subject_contexts,
                intent_builder=ProviderContextSearchIntentBuilder(),
                mode_policy=WebModePolicy(
                    clock=clock.now,
                    consents=_SearchConsentRepository(
                        uow_factory=identity_uow_factory,
                        consents=self.task1_identity.identity_services.consents,
                    ),
                    budget=SearchBudgetService(
                        self.core.budget_guard,
                        status=status._worker_facet(),
                        status_repository=status_repository,
                    ),
                    routes=_SqlSearchRoutePersistence(
                        uow_factory=uow_factory,
                        routes=routes,
                        status=status._worker_facet(),
                        status_repository=status_repository,
                    ),
                    citation_compliance=citation_compliance,
                    provider_reviews=_AsyncSqlcipherProviderReviewsForSearchPolicy(
                        uow_factory=uow_factory,
                        provider_reviews=provider_reviews,
                    ),
                    policy_versions=policy_versions,
                ),
                adapter_authorizer=SearchRouteAdapterAuthorizer(
                    uow_factory=uow_factory,
                    routes=routes,
                    prerequisites=prerequisites,
                    clock=clock.now,
                ),
                orchestrator_factory=AttemptBackedSearchOrchestratorFactory(
                    uow_factory=uow_factory,
                    budget_evidence=self.core.budget_evidence,
                    clock=clock,
                    status_repository=status_repository,
                    search=search_adapters,
                    source_gate=source_gate,
                    normalizer=SourceNormalizer(
                        commitment_root=commitment_root,
                        key_id=commitment_key_id,
                    ),
                    receipts=ControlledSearchReceiptStore(
                        status=status._worker_facet(),
                        status_repository=status_repository,
                        uow_factory=uow_factory,
                        routes=routes,
                        clock=clock,
                        budget_evidence=self.core.budget_evidence,
                        commitment_root=commitment_root,
                        commitment_key_id=commitment_key_id,
                    ),
                    wire_request_builder=build_openai_search_reasoning_wire_request,
                    reasoner_builder=build_search_reasoner,
                    attempt_runner=AttemptRunner(
                        self.core.route_authorizer,
                        self.core.budget_guard,
                        self.turn_coordinator,
                        clock,
                        operations=self.core.operations,
                        provider_circuit_breakers=(
                            self.resilience.provider_circuit_breakers
                            if self.resilience is not None
                            else None
                        ),
                    ),
                    gateway=self.core.provider_gateway,
                    commitment_root=commitment_root,
                    request_commitment_key_id=commitment_key_id,
                    redaction_receipts=ExactBodySearchReasoningRedactionReceipts(
                        repository=self.core.redaction_receipt_repository,
                        commitment_root=commitment_root,
                        commitment_key_id=commitment_key_id,
                        policy_version=redaction_policy_version,
                        maximum_sensitivity=Sensitivity.HOUSEHOLD,
                    ),
                ),
                citation_registries=citation_registries,
                route_lifecycle=SearchRouteTurnLifecycle(
                    uow_factory=cast(Any, uow_factory),
                    revocation_effects=SearchRouteRevocationEffects(
                        self.task1_identity.search_route_revocation_outbox,
                    ),
                    clock=clock.now,
                ),
                first_pass_wire_body_builder=build_first_pass_wire_body,
                commitment_root=commitment_root,
                request_commitment_key_id=commitment_key_id,
                uow_factory=uow_factory,
                status=status,
                status_repository=status_repository,
            )
            runtime = ControlledSearchProductionRuntime(
                workflow=workflow,
                citation_inspection=citation_registries,
            )
            status._configure_subject_source(subject_contexts)
            self.controlled_search = runtime
            return runtime
        except BaseException:
            self.task1_identity.search_active_tasks.unregister(active_canceller_name)
            raise

    @staticmethod
    def _build_privacy_post_response_runtime(
        *,
        enabled: bool,
        core: CoreContainer,
        sessions: SessionManager,
        coordinator: TurnCoordinator,
        reconciler: ExpiredBudgetReconciler,
        clock: ClockPort,
        component_ports: Mapping[str, object] | None,
        audit_appender: object | None,
    ) -> PrivacyPostResponseProductionRuntime | None:
        if not enabled:
            return None
        missing: list[str] = []
        if component_ports is None:
            missing.append("privacy_component_ports")
        if audit_appender is None:
            missing.append("privacy_audit_appender")
        if missing:
            raise RuntimeError(
                "privacy_post_response_production_adapters_missing:" + ",".join(missing)
            )
        if component_ports is None:
            raise AssertionError("unreachable")
        provided = frozenset(component_ports)
        required = frozenset(ACK_NAMES)
        if provided != required:
            raise RuntimeError("privacy_post_response_ack_adapters_incomplete")
        for name in ACK_NAMES:
            method = getattr(component_ports[name], "acknowledge_privacy_component", None)
            if not callable(method) or not inspect.iscoroutinefunction(method):
                raise TypeError("privacy_ack_port_must_be_async")
        from tuntun_core.adapters.sqlcipher.privacy_post_response_job_repository import (
            PrivacyPostResponseJobRepository,
        )
        from tuntun_core.services.privacy.finish_registry import PrivacyFinishRegistry
        from tuntun_core.services.privacy.supervisor import (
            CancellationSafePrivacyActivationLock,
            PrivacySupervisor,
        )

        boundary = PrivacyReconciliationBoundary.from_production_core(
            core=core,
            sessions=sessions,
            coordinator=coordinator,
            reconciler=reconciler,
        )
        authority = boundary.authority
        transport = PrivacyTransportReconciliationAdapter(boundary)
        budget = PrivacyBudgetReconciliationAdapter(
            core.budget_guard,
            reconciliation_boundary=boundary,
            reconciler=reconciler,
        )
        finish_registry = PrivacyFinishRegistry()
        job_repository = PrivacyPostResponseJobRepository(core.sqlcipher_uow_factory)
        observations = authority.observations
        component_reconciler = PrivacyComponentReconciler(
            cast(Mapping[Any, Any], component_ports),
            observations=observations,
        )
        worker = PrivacyPostResponseWorker(
            repository=job_repository,
            components=component_reconciler,
            transport=transport,
            budget=budget,
            audit=audit_appender,
            receipt_factory=PrivacyRecoveryReceiptFactory(),
            clock=_PrivacyRuntimeClock(clock),
            reconciliation_boundary=boundary,
            authority=authority,
            observation_store=observations,
        )
        supervisor = PrivacySupervisor(
            authority=authority,
            finish_registry=finish_registry,
            post_response=worker,
            components=component_reconciler,
            activation_lock=CancellationSafePrivacyActivationLock(),
            observation_store=observations,
        )
        lifecycle = PrivacyPostResponseLifecycle(worker=worker)
        return PrivacyPostResponseProductionRuntime(
            authority=authority,
            finish_registry=finish_registry,
            job_repository=job_repository,
            component_reconciler=component_reconciler,
            worker=worker,
            supervisor=supervisor,
            lifecycle=lifecycle,
        )

    async def start(self) -> None:
        # The process lease and shared storage belong to one lifetime startup.
        # Reject duplicate/concurrent calls before they can enter owned cleanup.
        if self._start_claimed or self._stop_requested:
            raise RuntimeError("production_container_already_started")
        self._start_claimed = True
        identity_started = False
        privacy_started = False
        timer_started = False
        offline_asr_start_attempted = False
        foundation_started = False
        if self.identity_lifecycle is not None:
            try:
                await self.identity_lifecycle.start()
            except BaseException:
                # No later runtime has started or accepted traffic. A concurrent
                # stop owns lease release and deferred shared-storage finalization.
                if not self._stop_requested:
                    self.core_process_lease.release_after_shutdown()
                raise
            identity_started = True
        try:
            if self.reachy_transport_lifecycle is not None:
                await self.reachy_transport_lifecycle.start()
                foundation_started = True
            else:
                await self.budget_lifecycle.start()
                foundation_started = True
            if self.privacy_post_response is not None:
                await self.privacy_post_response.lifecycle.start()
                privacy_started = True
            if self.timer_lifecycle is not None:
                await self.timer_lifecycle.start()
                timer_started = True
            offline_asr_start_attempted = True
            await self.offline_asr_lifecycle.start()
        except BaseException as error:
            if offline_asr_start_attempted:
                try:
                    await self.offline_asr_lifecycle.stop()
                except BaseException as cleanup_error:
                    error.add_note(
                        "offline ASR cleanup after production start failure raised "
                        f"{type(cleanup_error).__name__}: {cleanup_error}"
                    )
            if timer_started and self.timer_lifecycle is not None:
                try:
                    await self.timer_lifecycle.stop()
                except BaseException as cleanup_error:
                    error.add_note(
                        "timer runtime cleanup after production start failure raised "
                        f"{type(cleanup_error).__name__}: {cleanup_error}"
                    )
            if privacy_started and self.privacy_post_response is not None:
                try:
                    await self.privacy_post_response.lifecycle.stop()
                except BaseException as cleanup_error:
                    error.add_note(
                        "privacy cleanup after production start failure raised "
                        f"{type(cleanup_error).__name__}: {cleanup_error}"
                    )
            if foundation_started:
                if self.reachy_transport_lifecycle is not None:
                    try:
                        await self.reachy_transport_lifecycle.stop()
                    except BaseException as cleanup_error:
                        error.add_note(
                            "reachy cleanup after timer start failure raised "
                            f"{type(cleanup_error).__name__}: {cleanup_error}"
                        )
                else:
                    try:
                        await self.budget_lifecycle.stop()
                    except BaseException as cleanup_error:
                        error.add_note(
                            "budget cleanup after timer start failure raised "
                            f"{type(cleanup_error).__name__}: {cleanup_error}"
                        )
            if identity_started and self.identity_lifecycle is not None:
                try:
                    await self.identity_lifecycle.stop(close_factory=False)
                except BaseException as cleanup_error:
                    error.add_note(
                        "identity cleanup after production start failure raised "
                        f"{type(cleanup_error).__name__}: {cleanup_error}"
                    )
            raise

    async def stop(self) -> None:
        # A concurrent start must leave the lease to the foundation stop gate.
        self._stop_requested = True
        primary: BaseException | None = None
        try:
            await self.offline_asr_lifecycle.stop()
        except BaseException as error:
            primary = error
        if self.timer_lifecycle is not None:
            try:
                await self.timer_lifecycle.stop()
            except BaseException as error:
                if primary is None:
                    primary = error
        if self.privacy_post_response is not None:
            try:
                await self.privacy_post_response.lifecycle.stop()
            except BaseException as error:
                if primary is None:
                    primary = error
        if self.reachy_transport_lifecycle is not None:
            try:
                await self.reachy_transport_lifecycle.stop()
            except BaseException as error:
                if primary is None:
                    primary = error
        else:
            try:
                await self.budget_lifecycle.stop()
            except BaseException as error:
                if primary is None:
                    primary = error
        if self.identity_lifecycle is not None:
            try:
                await self.identity_lifecycle.stop()
            except BaseException as error:
                if primary is None:
                    primary = error
        if primary is not None:
            raise primary

    def _can_build_default_offline_stack(self) -> bool:
        parts = (self.action_memory, self.timer_runtime, self.task1_identity)
        if all(part is not None for part in parts):
            return True
        if any(part is not None for part in parts):
            raise RuntimeError("offline_stack_runtime_unavailable")
        return False

    def _default_consent_challenge_source(self) -> SqlLiveConsentChallengeSource | None:
        if self.task1_identity is None:
            return None
        uow_factory = getattr(self.task1_identity, "uow_factory", None)
        if not callable(uow_factory):
            raise RuntimeError("offline_consent_challenge_source_unavailable")
        return SqlLiveConsentChallengeSource(cast(Any, uow_factory), self.core.clock)

    def _build_default_offline_stack(
        self,
        *,
        identity: IdentityContextPort,
        model_registry: ModelRegistryPort | None,
        asr_decoder: LocalAsrDecoder | None,
        confirmation_prompt_player: OfflineConfirmationPromptPlayerPort | None,
        confirmation_responses: OfflineConfirmationResponseListenerPort | None,
    ) -> _DefaultOfflineStack:
        if self.action_memory is None or self.timer_runtime is None or self.task1_identity is None:
            raise RuntimeError("offline_stack_runtime_unavailable")
        if (confirmation_prompt_player is None) != (confirmation_responses is None):
            raise TypeError("offline_confirmation_runtime_incomplete")
        identity_services = self.task1_identity.identity_services
        confirmation: object
        if confirmation_prompt_player is None or confirmation_responses is None:
            confirmation = _FailClosedOfflineConfirmation()
        else:
            confirmation = OfflineConfirmationAdapter(
                cast(Any, identity_services.authentication),
                confirmation_prompt_player,
                confirmation_responses,
                self.core.clock,
            )
        timer_targets = OfflineTimerTargetService(self.timer_runtime.service)
        draft_mapper = OfflineTimerDraftMapper(
            commitments=self.action_memory.action_parameter_commitments,
            clock=self.core.clock,
            timer_targets=timer_targets,
        )
        local_provenance = OfflineLocalActionProvenance(
            uow_factory=self.task1_identity.uow_factory,
            source_receipts=cast(Any, self.action_memory.local_action_sources),
            provenance=self.action_memory.action_provenance,
        )
        recognizer = LocalAsrRecognizer(
            cast(ModelRegistryPort, model_registry or _default_offline_model_registry()),
            asr_decoder or VoskZipLocalAsrDecoder(),
        )
        actions = OfflineActionRouter(
            proposals=self.action_memory.action_proposals,
            draft_mapper=draft_mapper,
            executor=self.action_memory.action_mutations,
            policy=cast(Any, identity_services.policy),
            policy_requests=self.action_memory.action_policy_requests,
            confirmation=cast(Any, confirmation),
            queries=OfflineQueryService(timers=self.timer_runtime.service),
            preemptive=OfflinePreemptivePrivacyService(
                privacy_supervisor=(
                    None
                    if self.privacy_post_response is None
                    else cast(Any, self.privacy_post_response.supervisor)
                ),
            ),
            consents=OfflineGuestConsentChallengeService(
                guest_consents=identity_services.guest_consents,
                clock=self.core.clock,
            ),
            local_provenance=local_provenance,
        )
        if self.session_manager is None:
            raise RuntimeError("simulated_guest_roots_unavailable")
        return _DefaultOfflineStack(
            recognizer=recognizer,
            actions=actions,
            turn_context_factory=OfflineTurnRequestContextFactory(
                sessions=self.session_manager,
                identity=identity,
                clock=self.core.clock,
                consent_challenges=self._default_consent_challenge_source(),
            ),
        )

    def install_simulated_guest_app(
        self,
        *,
        ports: WorkflowPorts | ContextWorkflowPorts,
        completed_audio: CompletedTurnAudioPort,
        household_id: UUID,
        device_id: UUID,
        loopback_host: str,
        identity: IdentityContextPort | None = None,
        profiles: ProfileProjectionPort | None = None,
        prompt_root: Path = Path("prompts"),
        context_provider: PersonalizedTurnContextProvider | None = None,
        provider_egress: ProviderEgressBoundary | None = None,
        controlled_search: ControlledSearchWorkflowPort | None = None,
        offline_recognizer: OfflineRecognizerPort | None = None,
        offline_actions: OfflineActionRouterPort | None = None,
        turn_context_factory: TurnRequestContextFactory | None = None,
        offline_model_registry: ModelRegistryPort | None = None,
        offline_asr_decoder: LocalAsrDecoder | None = None,
        offline_confirmation_prompt_player: OfflineConfirmationPromptPlayerPort | None = None,
        offline_confirmation_responses: OfflineConfirmationResponseListenerPort | None = None,
        workflow_name: Literal["linear", "langgraph"] = "linear",
    ) -> InstalledSimulatedGuestApp:
        if type(workflow_name) is not str or workflow_name not in {"linear", "langgraph"}:
            raise ValueError("unknown workflow")
        if self.simulated_guest_app is not None:
            raise RuntimeError("simulated_guest_app_already_installed")
        if self.turn_coordinator is None or self.session_manager is None:
            raise RuntimeError("simulated_guest_roots_unavailable")
        if type(provider_egress) is not ProviderEgressAuthorizer:
            raise TypeError("production provider egress authorizer required")
        subject_contexts: _ProductionSearchTurnAuthorityProvider | None = None
        if self.controlled_search is not None:
            search_workflow = self.controlled_search.workflow
            if type(search_workflow) is not ControlledSearchWorkflow:
                raise TypeError("production search subject binding required")
            authority = search_workflow._authority_provider
            if type(authority) is not _ProductionSearchTurnAuthorityProvider:
                raise TypeError("production search subject binding required")
            if (
                self.task1_identity is None
                or self.privacy_post_response is None
                or self._search_status_bridge is None
                or authority._sessions is not self.session_manager
                or authority._clock is not self.core.clock
                or authority._uow_factory is not self.core.sqlcipher_uow_factory
                or authority._status is not self._search_status_bridge
                or authority._privacy_authority is not self.privacy_post_response.authority
                or authority._consent_evidence
                is not self.task1_identity.identity_services.consent_evidence
                or search_workflow._uow_factory is not self.core.sqlcipher_uow_factory
                or search_workflow._status_repository is not self._search_status_repository
                or search_workflow._operations is not self.core.operations
                or search_workflow._handoff.status is not self._search_status_bridge
                or search_workflow._handoff._uow_factory is not self.core.sqlcipher_uow_factory
                or search_workflow._handoff._status_repository is not self._search_status_repository
                or search_workflow._handoff.operations is not self.core.operations
            ):
                raise TypeError("production search receiving root mismatch")
            process = self._search_status_bridge._process_binding
            if (
                type(process) is not _SearchProcessBinding
                or process._lease is not self.core_process_lease
                or process._factory is not self.core.sqlcipher_uow_factory
                or process._epoch != self._search_status_bridge.process_epoch
            ):
                raise TypeError("production_search_process_binding_required")
            process._lease.require_held()
            authority._binding_status()
            subject_contexts = authority
            if identity is not None and identity is not authority._identity:
                raise TypeError("production search identity context mismatch")
            if profiles is not None and profiles is not authority._profiles:
                raise TypeError("production search profile projection mismatch")
            identity = authority._identity
            profiles = authority._profiles
        elif controlled_search is not None:
            raise TypeError("production search subject binding required")
        created_context_provider: PersonalizedTurnContextProvider | None = None
        try:
            if context_provider is None:
                if identity is None or profiles is None:
                    raise TypeError("personalized identity and profile ports required")
                context_builder = ContextBuilder(PersonaBuilder.from_directory(prompt_root))
                context_provider = PersonalizedTurnContextProvider(
                    self.session_manager,
                    identity,
                    profiles,
                    SessionLanguageRegistry(),
                    context_builder,
                    self.core.clock,
                    search_subjects=subject_contexts,
                )
                created_context_provider = context_provider
            if subject_contexts is not None:
                subject_contexts.require_producer(context_provider)
            effective_controlled_search = controlled_search
            citation_inspection: CitationInspectionPort | None = None
            if self.controlled_search is not None:
                citation_inspection = self.controlled_search.citation_inspection
                if effective_controlled_search is None:
                    effective_controlled_search = self.controlled_search.workflow
                elif effective_controlled_search is not self.controlled_search.workflow:
                    raise TypeError("simulated guest controlled search must use production runtime")
            if (
                offline_recognizer is None
                and offline_actions is None
                and turn_context_factory is None
                and self._can_build_default_offline_stack()
            ):
                if identity is None:
                    raise TypeError("offline identity context port required")
                stack = self._build_default_offline_stack(
                    identity=identity,
                    model_registry=offline_model_registry,
                    asr_decoder=offline_asr_decoder,
                    confirmation_prompt_player=offline_confirmation_prompt_player,
                    confirmation_responses=offline_confirmation_responses,
                )
                offline_recognizer = stack.recognizer
                offline_actions = stack.actions
                turn_context_factory = stack.turn_context_factory
            if turn_context_factory is None and (
                offline_recognizer is not None or offline_actions is not None
            ):
                if identity is None:
                    raise TypeError("offline identity context port required")
                consent_challenges = self._default_consent_challenge_source()
                turn_context_factory = OfflineTurnRequestContextFactory(
                    sessions=self.session_manager,
                    identity=identity,
                    clock=self.core.clock,
                    consent_challenges=consent_challenges,
                )
            linear_engine: LinearConversationEngine | None = None
            langgraph_engine: LangGraphConversationEngine | None = None
            if workflow_name == "linear":
                linear_engine = LinearConversationEngine(
                    ports,
                    context_provider=context_provider,
                    provider_egress=provider_egress,
                    controlled_search=effective_controlled_search,
                    offline_recognizer=offline_recognizer,
                    offline_actions=offline_actions,
                    accepts_results=self.session_manager.accepts_results,
                )
                engine: ConversationEngine = linear_engine
            elif workflow_name == "langgraph":
                langgraph_engine = LangGraphConversationEngine(
                    cast(WorkflowPorts, ports),
                    context_provider=context_provider,
                    provider_egress=provider_egress,
                    controlled_search=effective_controlled_search,
                    offline_recognizer=offline_recognizer,
                    offline_actions=offline_actions,
                    accepts_results=self.session_manager.accepts_results,
                )
                engine = langgraph_engine
            else:
                raise ValueError("unknown workflow")
            workflow = build_workflow(
                ports,
                completed_audio,
                self.turn_coordinator,
                context_provider=context_provider,
                provider_egress=provider_egress,
                controlled_search=effective_controlled_search,
                offline_recognizer=offline_recognizer,
                offline_actions=offline_actions,
                turn_context_factory=turn_context_factory,
                engine=engine,
                session_manager=self.session_manager,
                workflow_name=workflow_name,
            )
            dependencies = SimulatedGuestAppDependencies(
                session_manager=self.session_manager,
                workflow=workflow,
                household_id=household_id,
                device_id=device_id,
                loopback_host=loopback_host,
                readiness_dependencies=self.readiness_dependencies,
                citation_inspection=citation_inspection,
            )
            app = create_app(dependencies)
            route_id_sequence = tuple(
                route.name for route in app.router.routes if isinstance(route, APIRoute)
            )
            duplicate_route_ids = _duplicate_route_ids(route_id_sequence)
            route_ids = set(route_id_sequence)
            expected_route_names = (
                _SIMULATED_GUEST_SEARCH_ROUTE_NAMES
                if citation_inspection is not None
                else _SIMULATED_GUEST_ROUTE_NAMES
            )
            if frozenset(route_ids) != expected_route_names or duplicate_route_ids:
                raise RuntimeError("simulated_guest_route_inventory_mismatch")
            installed = InstalledSimulatedGuestApp(
                composition=SimulatedGuestComposition(
                    app=app,
                    workflow=workflow,
                    dependencies=dependencies,
                    linear_engine=linear_engine,
                    langgraph_engine=langgraph_engine,
                    context_provider=context_provider,
                ),
                coordinator=self.turn_coordinator,
                session_manager=self.session_manager,
                household_id=household_id,
                device_id=device_id,
                loopback_host=loopback_host,
                readiness_dependencies=self.readiness_dependencies,
                route_ids=route_ids,
                duplicate_route_ids=duplicate_route_ids,
                listener_bindings=_LOOPBACK_LISTENER_BINDINGS,
            )
            self.offline_asr_lifecycle.bind(offline_recognizer)
            self.session_manager.register_session_ended_handler(context_provider.on_session_ended)
            self.simulated_guest_app = installed
            return installed
        except BaseException as primary:
            if subject_contexts is not None and created_context_provider is not None:
                try:
                    subject_contexts._release_unstarted_producer(created_context_provider)
                except BaseException:
                    primary.add_note("unstarted search context producer rollback was denied")
            raise


def production_installed_phase1_application(
    layout: object,
    settings: object,
    status: object,
) -> FastAPI:
    """Build the installed Phase 1 ASGI application used by the macOS runtime."""
    _ = (layout, settings)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    async def ready(response: Response) -> dict[str, str]:
        response.headers["Cache-Control"] = "no-store"
        probes = getattr(status, "probes", {})
        if not isinstance(probes, Mapping) or any(value is not True for value in probes.values()):
            response.status_code = 503
            return {"status": "unavailable"}
        return {"status": "ok"}

    app.add_api_route("/health/ready", ready, methods=["GET"], name="health.ready")
    return app


def build_workflow(
    ports: WorkflowPorts | ContextWorkflowPorts,
    completed_audio: CompletedTurnAudioPort,
    coordinator: TurnCoordinator,
    *,
    context_provider: PersonalizedTurnContextProvider | None = None,
    provider_egress: ProviderEgressBoundary | None = None,
    controlled_search: ControlledSearchWorkflowPort | None = None,
    offline_recognizer: OfflineRecognizerPort | None = None,
    offline_actions: OfflineActionRouterPort | None = None,
    turn_context_factory: TurnRequestContextFactory | None = None,
    engine: ConversationEngine | None = None,
    session_manager: SessionManager | None = None,
    workflow_name: Literal["linear", "langgraph"] = "linear",
) -> ContractConversationWorkflow:
    if type(workflow_name) is not str or workflow_name not in {"linear", "langgraph"}:
        raise ValueError("unknown workflow")
    cleanup = coordinator if session_manager is None else session_manager
    if engine is None:
        if workflow_name == "linear":
            engine = LinearConversationEngine(
                ports,
                context_provider=context_provider,
                provider_egress=provider_egress,
                controlled_search=controlled_search,
                offline_recognizer=offline_recognizer,
                offline_actions=offline_actions,
                accepts_results=cleanup.accepts_results,
            )
        elif workflow_name == "langgraph":
            engine = LangGraphConversationEngine(
                cast(WorkflowPorts, ports),
                context_provider=context_provider,
                provider_egress=provider_egress,
                controlled_search=controlled_search,
                offline_recognizer=offline_recognizer,
                offline_actions=offline_actions,
                accepts_results=cleanup.accepts_results,
            )
        else:
            raise ValueError("unknown workflow")
    elif (workflow_name == "linear" and type(engine) is not LinearConversationEngine) or (
        workflow_name == "langgraph" and type(engine) is not LangGraphConversationEngine
    ):
        raise TypeError("workflow engine kind mismatch")
    if getattr(engine, "context_provider", None) is not context_provider:
        raise TypeError("workflow engine context provider mismatch")
    return ContractConversationWorkflow(
        completed_audio,
        engine,
        cleanup,
        turn_context_factory=turn_context_factory,
    )


def _duplicate_route_ids(route_ids: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for route_id in route_ids:
        if route_id in seen:
            duplicates.add(route_id)
        seen.add(route_id)
    return tuple(sorted(duplicates))


class Task1CapabilityStage:
    def __init__(
        self,
        installed_revisions: frozenset[str] = frozenset(),
        *,
        installed_facades: frozenset[str] = frozenset(),
        installed_schema_names: frozenset[str] = frozenset(),
    ) -> None:
        self._installed_revisions = installed_revisions
        self._installed_facades = installed_facades
        self._installed_schema_names = installed_schema_names

    @classmethod
    def from_uow_factory(cls, async_uow_factory: AsyncUnitOfWorkFactory) -> Task1CapabilityStage:
        engine = getattr(async_uow_factory, "_engine", None)
        installed_revisions: set[str] = set()
        installed_schema_names: set[str] = set()
        if isinstance(engine, Engine):
            installed_schema_names.update(_sqlite_schema_names(engine))
            installed_revisions.update(_sqlite_revision_rows(engine, "alembic_version"))
            installed_revisions.update(_sqlite_revision_rows(engine, SEARCH_VERSION_TABLE))
        return cls(
            frozenset(installed_revisions),
            installed_facades=_repository_facade_names(async_uow_factory),
            installed_schema_names=frozenset(installed_schema_names),
        )

    def require_schema_and_facade_absent(self, family: str, owning_revision: str) -> None:
        require_capability_schema_and_facade_absent(
            family,
            owning_revision,
            installed_revisions=self._installed_revisions,
            installed_facades=self._installed_facades,
            installed_schema_names=self._installed_schema_names,
        )

    async def require_schema_and_facade_absent_in_uow(
        self,
        uow: IdentityUnitOfWork,
        family: str,
        owning_revision: str,
    ) -> None:
        self.require_schema_and_facade_absent(family, owning_revision)
        for facade_name in _CAPABILITY_FACADE_NAMES[family]:
            if hasattr(uow, facade_name):
                raise RuntimeError("not_installed_authority_handler_stale")
        if family not in _PRECREATED_CAPABILITY_SCHEMA_FAMILIES:
            schema_names = _CAPABILITY_SCHEMA_NAMES[family]
            placeholders = ",".join("?" for _ in schema_names)
            discovered = await uow.run_sync(
                lambda tx: tuple(
                    row[0]
                    for row in tx.exec_driver_sql(
                        "SELECT name FROM sqlite_master "
                        f"WHERE type IN ('table','view') AND name IN ({placeholders})",
                        schema_names,
                    ).fetchall()
                )
            )
            if discovered:
                raise RuntimeError("not_installed_authority_handler_stale")


def _repository_facade_names(async_uow_factory: AsyncUnitOfWorkFactory) -> frozenset[str]:
    facades = getattr(async_uow_factory, "_repository_facades", None)
    if not isinstance(facades, dict):
        return frozenset()
    return frozenset(str(name) for name in facades)


def _sqlite_schema_names(engine: Engine) -> frozenset[str]:
    with engine.connect() as connection:
        return frozenset(
            str(row[0])
            for row in connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view')"
            ).fetchall()
        )


def _sqlite_revision_rows(engine: Engine, table_name: str) -> frozenset[str]:
    if table_name not in _sqlite_schema_names(engine):
        return frozenset()
    with engine.connect() as connection:
        return frozenset(
            str(row[0])
            for row in connection.exec_driver_sql(
                f"SELECT version_num FROM {table_name}"
            ).fetchall()
        )


def _require_task1_identity_facades(
    async_uow_factory: AsyncUnitOfWorkFactory,
    budget_guard: BudgetGuard,
) -> None:
    missing = TASK1_REQUIRED_IDENTITY_REPOSITORY_FACADES - _repository_facade_names(
        async_uow_factory
    )
    if missing:
        raise RuntimeError("task1_identity_repository_facades_required")
    registered = async_uow_factory._repository_facades
    for name in ("provider_calls",):
        exact = getattr(registered[name], "requires_settlement_authority", None)
        if not callable(exact) or exact(budget_guard) is not True:
            raise RuntimeError("task1_revocation_accounting_authority_mismatch")


def _sqlcipher_engine_from_factory(async_uow_factory: AsyncUnitOfWorkFactory) -> Engine:
    engine = getattr(async_uow_factory, "_engine", None)
    if not isinstance(engine, Engine):
        raise TypeError("sqlcipher_uow_factory_engine_required")
    return engine


def _require_task1_clock(clock: ClockPort) -> ClockPort:
    if not callable(getattr(clock, "now", None)) or not callable(getattr(clock, "monotonic", None)):
        raise TypeError("task1_identity_application_clock_required")
    return clock


class _Task1RuntimeClock:
    def __init__(self, clock: ClockPort) -> None:
        self._clock = _require_task1_clock(clock)
        sleep_until = getattr(clock, "sleep_until", None)
        self._sleep_until = (
            cast(Callable[[datetime], Awaitable[None]], sleep_until)
            if callable(sleep_until)
            else None
        )

    def now(self) -> datetime:
        return self._clock.now()

    def monotonic(self) -> float:
        return self._clock.monotonic()

    async def sleep_until(self, deadline: datetime) -> None:
        if self._sleep_until is not None:
            await self._sleep_until(deadline)
            return
        delay = (deadline - self.now()).total_seconds()
        if delay > 0:
            await asyncio.sleep(delay)


class _PrivacyRuntimeClock:
    def __init__(self, clock: ClockPort) -> None:
        self._clock = _require_task1_clock(clock)
        sleep = getattr(clock, "sleep", None)
        self._sleep = cast(Callable[[float], Awaitable[None]], sleep) if callable(sleep) else None

    def now(self) -> datetime:
        return self._clock.now()

    def monotonic(self) -> float:
        return self._clock.monotonic()

    async def sleep(self, seconds: float) -> None:
        if self._sleep is not None:
            await self._sleep(seconds)
            return
        if seconds > 0:
            await asyncio.sleep(seconds)


class _DiscardingCloudRouteRevocation:
    def __init__(self, delegate: SqlProviderRouteAuthorityRevocation) -> None:
        self._delegate = delegate

    async def invalidate_subject_purpose_in_uow(
        self,
        uow: IdentityUnitOfWork,
        subject_id: UUID,
        purpose: str,
        now: datetime,
    ) -> None:
        await self._delegate.invalidate_subject_purpose_in_uow(uow, subject_id, purpose, now)


def build_task1_sqlcipher_uow_factory(
    engine: Engine,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
) -> AsyncUnitOfWorkFactory:
    """Build the base identity repository factory without provider accounting."""
    factory = AsyncUnitOfWorkFactory(engine)
    _require_task1_clock(clock)
    audit_commitments = PrivateCommitmentService(keys.audit_payload)
    factory.register_repository_facades(
        task1_identity_repository_facades(clock.now, audit_commitments)
    )
    factory.register_repository_facades(owner_auth_repository_facades())
    return factory


def install_task1_sqlcipher_repository_facades(
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    budget_guard: BudgetGuard,
) -> None:
    _require_task1_clock(clock)
    audit_commitments = PrivateCommitmentService(keys.audit_payload)
    async_uow_factory.register_repository_facades(
        task1_identity_repository_facades(clock.now, audit_commitments)
    )
    async_uow_factory.register_repository_facades(
        task1_revocation_accounting_repository_facades(clock.now, budget_guard)
    )
    async_uow_factory.register_repository_facades(owner_auth_repository_facades())


def _build_task1_identity_services(
    async_uow_factory: AsyncUnitOfWorkFactory,
    identity_uow_factory: IdentityUnitOfWorkFactory,
    subject_revocations: SubjectAuthorityRevocationCascade,
    search_route_revocation_effects: SearchRouteRevocationAfterCommitPort,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    *,
    owner_lockout_authority: ClosedEnrollmentAuthority,
    privacy_authority: Any | None = None,
) -> Task1IdentityMutationServices:
    owner_lockout_factory = cast(OwnerLockoutUnitOfWorkFactory, async_uow_factory)
    mutation_scope = InstallationOwnedMutationScope(
        owner_lockout_factory,
        cast(ClosedEnrollmentAuthorityPort, owner_lockout_authority),
    )
    lockout_family = OwnerLockoutFamilyQualificationGuard(
        owner_lockout_factory, mutation_scope, clock
    )
    audit_ledger = AsyncAuditLedger(
        AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)
    )
    identity_audit_ledger = IdentityAuditLedger(audit_ledger)
    receipt_signer = HmacReceiptSigner(
        keys.receipt.root_key,
        key_id=keys.receipt.key_id,
    )
    parameter_verifier = ActionParameterBindingVerifier(
        keys.action_parameters.root_key,
        key_id=keys.action_parameters.key_id,
    )
    binding_verifier = ActionBindingVerifier()
    audit_commitments = PrivateCommitmentService(keys.audit_payload)
    cloud_route_revocation = CloudRouteConsentRevocationHandler(
        _DiscardingCloudRouteRevocation(SqlProviderRouteAuthorityRevocation())
    )
    search_route_revocation = SearchRouteConsentRevocationHandler(
        SqlSearchRouteAuthorizations(),
        search_route_revocation_effects,
    )
    biometric_revocation = BiometricConsentRevocationHandler(identity_audit_ledger)
    child_memory_closure_commitments = ApprovalEvidenceCommitments(
        PrivateCommitmentService(keys.action_parameters)
    )
    child_memory_revocation = ChildMemoryConsentRevocationHandler(
        closures=ApprovalClosureHistory(
            evidence=ApprovalEvidenceRepository(commitments=child_memory_closure_commitments),
            commitments=child_memory_closure_commitments,
        )
    )
    consent_revocations = ConsentRevocationCascade(
        {
            ConsentPurpose.FACE: biometric_revocation,
            ConsentPurpose.VOICE: biometric_revocation,
            ConsentPurpose.CLOUD_STT: cloud_route_revocation,
            ConsentPurpose.CLOUD_REASONING: cloud_route_revocation,
            ConsentPurpose.CLOUD_TTS: cloud_route_revocation,
            ConsentPurpose.WEB_SEARCH: search_route_revocation,
            ConsentPurpose.CHILD_DURABLE_MEMORY: child_memory_revocation,
        },
        Task1ConsentRevocationAuditMapper(audit_commitments),
        identity_audit_ledger,
    )
    consents = ConsentService(
        identity_uow_factory,
        mutation_scope,
        identity_audit_ledger,
        receipt_signer,
        parameter_verifier,
        binding_verifier,
        consent_revocations,
        clock,
    )
    enrollments = EnrollmentService(
        identity_uow_factory,
        mutation_scope,
        consents,
        parameter_verifier,
        binding_verifier,
        identity_audit_ledger,
        clock,
        SqlEnrollmentActionOwnershipBoundary(),
        lockout_family=lockout_family,
        privacy_authority=privacy_authority,
    )
    profiles = ProfileService(
        identity_uow_factory,
        mutation_scope,
        identity_audit_ledger,
        consents,
        subject_revocations,
        ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
        parameter_verifier,
        binding_verifier,
        clock,
        lockout_family=lockout_family,
    )
    authentication = LocalAuthenticationService(
        identity_uow_factory,
        clock,
        binding_verifier,
        parameter_verifier,
        secret_root=keys.receipt.root_key,
        secret_key_id=keys.receipt.key_id,
        binding_root=keys.action_parameters.root_key,
        binding_key_id=keys.action_parameters.key_id,
    )
    owner_lockout_factors = OwnerLockoutFactorVerifier(
        authentication,
        LocalPresenceKeychainAuthority(keys.receipt.root_key, key_id=keys.receipt.key_id),
        AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock),
        audit_root=keys.audit_payload.root_key,
        audit_key_id=keys.audit_payload.key_id,
    )
    owner_lockout_factors.require_uow_factory(async_uow_factory)
    owner_lockout_facade = owner_auth_repository_facades(
        owner_lockout_authenticator=OwnerLockoutRecordAuthenticator(
            PrivateCommitmentService(keys.action_parameters)
        ),
        owner_lockout_challenges=OwnerLockoutChallengeVerifier(
            binding_root=keys.action_parameters.root_key,
            binding_key_id=keys.action_parameters.key_id,
        ),
        owner_lockout_factors=owner_lockout_factors,
    )["owner_lockout"]
    async_uow_factory.register_repository_facades({"owner_lockout": owner_lockout_facade})
    local_presence = build_local_presence_service(
        async_uow_factory=async_uow_factory,
        clock=clock,
        keys=keys,
        audit=audit_ledger,
    )
    recovery = RecoveryService(
        identity_uow_factory,
        clock,
        authentication,
        local_presence,
        cast(RecoveryAuditPort, audit_ledger),
        audit_root=keys.audit_payload.root_key,
        audit_key_id=keys.audit_payload.key_id,
    )
    mutations = IdentityMutationCoordinator(
        mutation_scope,
        authentication,
        profiles,
        consents,
    )
    enrollment_mutations = EnrollmentMutationCoordinator(
        mutation_scope,
        authentication,
        enrollments,
    )
    guest_consents = GuestSessionConsentService(
        identity_uow_factory,
        identity_audit_ledger,
        receipt_signer,
    )
    guest_cloud_consents = GuestCloudConsentBootstrapService(
        guest_consents=guest_consents,
        clock=clock,
    )
    consent_evidence = ConsentEvidenceService(consents, guest_consents)
    consent_hmac_verifier = ConsentHmacVerifier(receipt_signer, consents, clock)
    policy = PolicyEngine(ActionRegistry.default(), profiles, clock)
    return Task1IdentityMutationServices(
        profiles=profiles,
        consents=consents,
        guest_consents=guest_consents,
        guest_cloud_consents=guest_cloud_consents,
        enrollments=enrollments,
        mutations=mutations,
        enrollment_mutations=enrollment_mutations,
        consent_evidence=consent_evidence,
        consent_hmac_verifier=consent_hmac_verifier,
        authentication=authentication,
        local_presence=local_presence,
        recovery=recovery,
        policy=policy,
        audit_ledger=identity_audit_ledger,
    )


@dataclass(frozen=True, slots=True)
class Task1IdentityServicesContainer:
    uow_factory: AsyncUnitOfWorkFactory
    identity_services: Task1IdentityMutationServices
    search_route_revocation_outbox: SearchRouteRevocationOutbox
    revocation_outbox: SubjectRevocationOutboxRepository
    revocation_effects: SubjectRevocationEffectRepository
    revocation_heartbeats: LeaseHeartbeatRunner
    transactional_subject_revocation_handlers: Mapping[str, SubjectAuthorityRevocationHandler]
    subject_revocation_cascade: SubjectAuthorityRevocationCascade
    capability_stage: CapabilityStagePort
    runtime_clock: _Task1RuntimeClock


def build_task1_identity_services_container(
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    *,
    owner_lockout_authority: ClosedEnrollmentAuthority,
    capability_stage: CapabilityStagePort | None = None,
    search_feature_state: Literal["absent", "present"] = "absent",
    privacy_authority: Any | None = None,
) -> Task1IdentityServicesContainer:
    if type(owner_lockout_authority) is not ClosedEnrollmentAuthority:
        raise TypeError("task1_owner_lockout_authority_required")
    owner_lockout_authority.require_uow_factory(async_uow_factory)
    base_required = TASK1_REQUIRED_IDENTITY_REPOSITORY_FACADES - {"provider_calls"}
    if base_required - _repository_facade_names(async_uow_factory):
        raise RuntimeError("task1_identity_repository_facades_required")
    stage = (
        Task1CapabilityStage.from_uow_factory(async_uow_factory)
        if capability_stage is None
        else capability_stage
    )
    runtime_clock = _Task1RuntimeClock(clock)
    identity_uow_factory = cast(IdentityUnitOfWorkFactory, async_uow_factory)
    revocation_clock = cast(RevocationHandlerClockPort, runtime_clock)
    revocation_outbox = SubjectRevocationOutboxRepository(identity_uow_factory)
    revocation_effects = SubjectRevocationEffectRepository(identity_uow_factory)
    revocation_heartbeats = LeaseHeartbeatRunner(revocation_clock)
    search_route_revocation_outbox = SearchRouteRevocationOutbox(identity_uow_factory)
    action_approval_commitments = ApprovalEvidenceCommitments(
        PrivateCommitmentService(keys.action_parameters)
    )
    action_approval_closures = SqlActionApprovalClosureWriter(
        evidence=ApprovalEvidenceRepository(commitments=action_approval_commitments),
        commitments=action_approval_commitments,
    )
    memory_closure_commitments = ApprovalEvidenceCommitments(
        PrivateCommitmentService(keys.action_parameters)
    )
    memory_approval_closures = ApprovalClosureHistory(
        evidence=ApprovalEvidenceRepository(commitments=memory_closure_commitments),
        commitments=memory_closure_commitments,
    )
    transactional_handlers: dict[str, SubjectAuthorityRevocationHandler] = {
        "sessions": SessionSubjectAuthorityRevocationHandler(),
        "consents": ConsentSubjectAuthorityRevocationHandler(),
        "enrollments": EnrollmentSubjectAuthorityRevocationHandler(),
        "biometric_templates": BiometricTemplateSubjectAuthorityRevocationHandler(),
        "provider_routes": ProviderRouteSubjectAuthorityRevocationHandler(
            search_route_authorizations=SqlSearchRouteAuthorizations(),
        ),
        "search_capabilities": SearchCapabilitySubjectAuthorityRevocationHandler(
            stage,
            feature_state=search_feature_state,
        ),
        "action_authorities": ActionAuthoritySubjectRevocationHandler(
            closures=action_approval_closures
        ),
        "memory_authorities": MemorySubjectAuthorityRevocationHandler(
            closures=memory_approval_closures
        ),
    }
    cascade = SubjectAuthorityRevocationCascade(transactional_handlers, revocation_outbox)
    identity_services = _build_task1_identity_services(
        async_uow_factory,
        identity_uow_factory,
        cascade,
        SearchRouteRevocationEffects(search_route_revocation_outbox),
        runtime_clock,
        keys,
        owner_lockout_authority=owner_lockout_authority,
        privacy_authority=privacy_authority,
    )
    return Task1IdentityServicesContainer(
        uow_factory=async_uow_factory,
        identity_services=identity_services,
        search_route_revocation_outbox=search_route_revocation_outbox,
        revocation_outbox=revocation_outbox,
        revocation_effects=revocation_effects,
        revocation_heartbeats=revocation_heartbeats,
        transactional_subject_revocation_handlers=transactional_handlers,
        subject_revocation_cascade=cascade,
        capability_stage=stage,
        runtime_clock=runtime_clock,
    )


@dataclass(frozen=True, slots=True)
class Task1IdentityContainer:
    uow_factory: AsyncUnitOfWorkFactory
    budget_guard: BudgetGuard
    identity_services: Task1IdentityMutationServices
    search_route_revocation_outbox: SearchRouteRevocationOutbox
    search_active_tasks: SearchActiveTaskRegistry
    search_route_revocation_worker: SearchRouteRevocationWorker
    revocation_outbox: SubjectRevocationOutboxRepository
    revocation_effects: SubjectRevocationEffectRepository
    revocation_heartbeats: LeaseHeartbeatRunner
    transactional_subject_revocation_handlers: Mapping[str, SubjectAuthorityRevocationHandler]
    subject_revocation_cascade: SubjectAuthorityRevocationCascade
    post_commit_revocation_handlers: Mapping[str, _OnceHandler]
    revocation_processor: SubjectRevocationProcessor
    revocation_worker: SubjectRevocationWorker


def build_task1_identity_container(
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    *,
    owner_lockout_authority: ClosedEnrollmentAuthority,
    budget_guard: BudgetGuard,
    capability_stage: CapabilityStagePort | None = None,
    search_feature_state: Literal["absent", "present"] = "absent",
    action_authorities_installed: bool = False,
    privacy_authority: Any | None = None,
) -> Task1IdentityContainer:
    if type(action_authorities_installed) is not bool:
        raise TypeError("action authority install state must be boolean")
    if type(budget_guard) is not BudgetGuard or budget_guard._uow_factory is not async_uow_factory:
        raise TypeError("task1_revocation_accounting_authority_required")
    _require_task1_identity_facades(async_uow_factory, budget_guard)
    services = build_task1_identity_services_container(
        async_uow_factory,
        clock,
        keys,
        owner_lockout_authority=owner_lockout_authority,
        capability_stage=capability_stage,
        search_feature_state=search_feature_state,
        privacy_authority=privacy_authority,
    )
    stage = services.capability_stage
    runtime_clock = services.runtime_clock
    identity_uow_factory = cast(IdentityUnitOfWorkFactory, async_uow_factory)
    worker_clock = cast(RevocationWorkerClockPort, runtime_clock)
    revocation_outbox = services.revocation_outbox
    revocation_effects = services.revocation_effects
    revocation_heartbeats = services.revocation_heartbeats
    search_route_revocation_outbox = services.search_route_revocation_outbox
    search_active_tasks = SearchActiveTaskRegistry()
    search_provider_calls = SqlProviderCallsRevocationPort(
        identity_uow_factory,
        clock.now,
        budget_guard,
    )
    search_route_revocation_worker = SearchRouteRevocationWorker(
        search_route_revocation_outbox,
        search_active_tasks,
        cast(ProviderCallsRevocationPort, search_provider_calls),
        runtime_clock,
    )
    action_authority_handler: _OnceHandler
    if action_authorities_installed:
        action_authority_handler = ActionAuthorityRevocationHandler(
            revocation_effects,
            revocation_heartbeats,
            identity_uow_factory,
        )
    else:
        action_authority_handler = NotInstalledAuthorityRevocationHandler(
            revocation_effects,
            revocation_heartbeats,
            stage,
            family="action_authorities",
            owning_revision="0004_authentication",
        )
    post_commit_revocation_handlers: dict[str, _OnceHandler] = {
        "provider_routes": ProviderRouteRevocationHandler(
            revocation_effects,
            revocation_heartbeats,
            identity_uow_factory,
            provider_calls=cast(
                ProviderCallsRevocationPort,
                SqlProviderCallsRevocationPort(
                    identity_uow_factory,
                    clock.now,
                    budget_guard,
                ),
            ),
            search_active_tasks=search_active_tasks,
        ),
        "search_capabilities": SearchAuthorityRevocationHandler(
            revocation_effects,
            revocation_heartbeats,
            identity_uow_factory,
            feature_state=search_feature_state,
            capability_stage=stage,
            owning_revision=SEARCH_FEATURE_HEAD,
        ),
        "action_authorities": action_authority_handler,
        "memory_authorities": MemoryAuthorityRevocationHandler(
            revocation_effects,
            revocation_heartbeats,
        ),
    }
    revocation_processor = SubjectRevocationProcessor(post_commit_revocation_handlers)
    if not revocation_processor.available:
        raise RuntimeError("subject revocation processor unavailable")
    revocation_worker = SubjectRevocationWorker(
        revocation_outbox,
        revocation_processor,
        revocation_heartbeats,
        worker_clock,
    )
    async_uow_factory.register_commit_signal("subject_revocation", revocation_worker)
    async_uow_factory.register_commit_signal(
        "search_route_revocation",
        search_route_revocation_worker,
    )
    return Task1IdentityContainer(
        uow_factory=async_uow_factory,
        budget_guard=budget_guard,
        identity_services=services.identity_services,
        search_route_revocation_outbox=search_route_revocation_outbox,
        search_active_tasks=search_active_tasks,
        search_route_revocation_worker=search_route_revocation_worker,
        revocation_outbox=revocation_outbox,
        revocation_effects=revocation_effects,
        revocation_heartbeats=revocation_heartbeats,
        transactional_subject_revocation_handlers=services.transactional_subject_revocation_handlers,
        subject_revocation_cascade=services.subject_revocation_cascade,
        post_commit_revocation_handlers=post_commit_revocation_handlers,
        revocation_processor=revocation_processor,
        revocation_worker=revocation_worker,
    )
