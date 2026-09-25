# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

import asyncio
import importlib
import inspect
import shutil
import sys
import threading
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import cast
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
import tuntun_core.bootstrap.container as container_module
from alembic import command
from alembic.config import Config
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from tuntun_contracts.actions import ActionBinding, ActionReceipt
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_contracts.provider import RouteAuthorization
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.reachy.production_ptt import ReachyLivePttSafetyAuthority
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    SqlBackupRecipientRepository,
    SqlManagedBackupCatalog,
    SqlOneTimeActionResultStore,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.ownership_reconciliation import (
    InstallationOwnershipReconciler,
)
from tuntun_core.adapters.sqlcipher.timer_repository import SqlTimerRepository
from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime, ProductionActionReceiptFactory
from tuntun_core.bootstrap.container import (
    PrivacyPostResponseProductionRuntime,
    ProductionContainer,
)
from tuntun_core.bootstrap.timers import (
    TimerRuntime,
    TimerRuntimeSupervisor,
)
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.domain.profile import RequestEnrollment
from tuntun_core.offline.actions import (
    OfflineActionRouter,
    OfflineTurnRequestContextFactory,
    SqlLiveConsentChallengeSource,
)
from tuntun_core.offline.local_asr import LocalAsrRecognizer
from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.actions.providers.identity import IdentityLocalActionProvider
from tuntun_core.services.actions.providers.memory import MemoryLocalActionProvider
from tuntun_core.services.actions.providers.timer import TimerLocalActionProvider
from tuntun_core.services.auth.local import ActionAuthoritySubjectRevocationHandler
from tuntun_core.services.auth.local_presence import LocalPresenceService
from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.budget.privacy_reconciliation import (
    PrivacyBudgetReconciliationAdapter,
)
from tuntun_core.services.budget.reconciler import ExpiredBudgetReconciler
from tuntun_core.services.data_lifecycle.backup import BackupExternalActionProvider, BackupService
from tuntun_core.services.data_lifecycle.export import (
    ActionResult,
    LifecycleExternalActionProvider,
)
from tuntun_core.services.data_lifecycle.recovery import (
    DataLifecycleStartupReconciler,
    KeychainRecoveryStager,
    KeychainRestoreSwitcher,
)
from tuntun_core.services.identity.subject_revocation import (
    MemorySubjectAuthorityRevocationHandler,
)
from tuntun_core.services.identity.subject_revocation_handlers import (
    ActionAuthorityRevocationHandler,
    MemoryAuthorityRevocationHandler,
)
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.component_reconciliation import (
    ACK_NAMES,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
)
from tuntun_core.services.privacy.post_response_jobs import PrivacyPostResponseEffectReceipt
from tuntun_core.services.privacy.reconciliation_boundary import PrivacyReconciliationBoundary
from tuntun_core.services.privacy.transport_reconciliation import (
    PrivacyTransportReconciliationAdapter,
)
from tuntun_core.services.providers.attempts import RetryPolicy
from tuntun_core.services.providers.output_pipeline import (
    OutputContext,
    ValidatedAssistantOutput,
)
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_core.services.providers.review import RuntimeProviderIdentity
from tuntun_core.services.resilience import (
    CircuitBreaker,
    FaultPolicy,
    PriorityLane,
    ProductionResilienceRuntime,
    RestartRecovery,
)
from tuntun_core.services.search.route_authorization import (
    SearchActiveTaskRegistry,
    SearchRouteRevocationOutbox,
    SearchRouteRevocationWorker,
)
from tuntun_core.services.sessions.manager import SessionRejected
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.timers.service import TimerService
from tuntun_core.workflows.conversation import ProviderEgressAuthorizer
from tuntun_testing.openai_runtime_identity import (
    installed_test_production_openai_runtime_identity,
)

from tests.identity_support import StaticTask1IdentityKeyProvider, task1_test_identity_keys
from tests.integration.api.test_guest_bootstrap import _HeadTransport, _Identity, _Profiles
from tests.integration.providers.test_attempt_runner import _reasoning_template
from tests.integration.storage.test_migrations import (
    PROVIDER_CALL_SQL,
    RESERVATION_SQL,
    _valid_call,
    _valid_reservation,
)

PROJECT_ROOT = Path(__file__).parents[3]
PRODUCTION_ACTION_PROVIDER_NAMES = frozenset(
    {
        "backup.create",
        "backup.recovery_key.create",
        "backup.restore",
        "backup.verify",
        "identity.enroll",
        "identity.enrollment.cancel",
        "memory.approve",
        "memory.edit_approve",
        "memory.export",
        "memory.reject",
        "profile.delete",
        "profile.export",
        "timer.cancel",
        "timer.create",
    }
)
MEMORY_ACTION_NAMES = frozenset({"memory.approve", "memory.edit_approve", "memory.reject"})
BACKUP_ACTION_NAMES = frozenset(
    {
        "backup.create",
        "backup.recovery_key.create",
        "backup.restore",
        "backup.verify",
    }
)
LIFECYCLE_ACTION_NAMES = frozenset({"memory.export", "profile.delete", "profile.export"})


class _ReachyStartupSafety:
    def __init__(self) -> None:
        self.stopped: list[object] = []

    async def stop_all(self, turn_id):
        self.stopped.append(turn_id)
        return SafetyReceipt(
            turn_id=None,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


class _ReachyTurnSafety(_ReachyStartupSafety):
    async def stop_all(self, turn_id):
        self.stopped.append(turn_id)
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


class _RuntimeProviderIdentities:
    def require_current(self, provider: str) -> RuntimeProviderIdentity:
        if provider != "openai":
            raise RuntimeError("provider_review_not_current")
        return RuntimeProviderIdentity(
            project_id_commitment_sha256="a" * 64,
            credential_kind="project_service_account",
            admin_key_present=False,
        )


class _PrivacyAckPort:
    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        safety = None
        if request.component_code == "reachy":
            safety = SafetyReceipt(
                turn_id=request.turn_id,
                playback_stopped=True,
                motion_stopped=True,
                buffers_cleared=True,
            )
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=uuid4(),
            reachy_safety_receipt=safety,
        )


class _PrivacyAuditAppender:
    async def append_privacy_once(
        self,
        job,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        return PrivacyPostResponseEffectReceipt.for_job(
            job.job_id,
            "audit",
            authority_generation=job.authority_generation,
            downstream_receipt_id=uuid4(),
        )

    async def append_global_privacy_recovery_once(
        self,
        receipt,
        *,
        idempotency_key: str,
    ) -> PrivacyPostResponseEffectReceipt:
        return PrivacyPostResponseEffectReceipt(
            job_id=receipt.receipt_id,
            effect_name="audit",
            authority_generation=receipt.authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=uuid4(),
        )


def _privacy_component_ports() -> dict[str, _PrivacyAckPort]:
    return {name: _PrivacyAckPort() for name in ACK_NAMES}


class _UnusedTimerPromptPlayer:
    def require_prompt(self, prompt_id: str) -> None:
        if prompt_id != "timer_due":
            raise ValueError("offline prompt asset unknown")

    async def play(self, prompt_id: str, turn_id):
        raise AssertionError((prompt_id, turn_id))


class _OfflinePromptPlayer:
    async def play_exact(self, display_text: str) -> None:
        raise AssertionError(f"unexpected offline confirmation prompt: {display_text}")


class _OfflineResponseListener:
    async def explicit_confirmation_for(self, challenge_id, expires_at) -> str:
        raise AssertionError((challenge_id, expires_at))


class _OfflineIdentityContext:
    async def require_current_for_turn(self, turn_id):
        raise AssertionError(turn_id)


class _SearchActiveTasks:
    def __init__(self, subject_id: UUID) -> None:
        self._subject_id = subject_id
        self.cancelled: list[UUID] = []

    def cancel_subject(self, subject_id: UUID, purpose: str) -> int:
        assert purpose == "web_search"
        if subject_id != self._subject_id or subject_id in self.cancelled:
            return 0
        self.cancelled.append(subject_id)
        return 1


class _OfflineProfileProjection:
    async def get_persona_projection(self, household_id, subject_id, observed_at):
        raise AssertionError((household_id, subject_id, observed_at))


class _MissingTimerPromptPlayer(_UnusedTimerPromptPlayer):
    def require_prompt(self, prompt_id: str) -> None:
        raise ValueError("offline prompt asset unknown")


def _price_catalog() -> PriceCatalog:
    start = datetime(2026, 8, 1, tzinfo=UTC)
    end = datetime(2026, 9, 26, tzinfo=UTC)
    return PriceCatalog(
        prices=(
            PriceRecord(
                provider="openai",
                model="gpt-5.6-sol",
                category="llm",
                native_currency="USD",
                input_micro_usd_per_million=4_000_000,
                output_micro_usd_per_million=20_000_000,
                audio_micro_usd_per_minute=0,
                web_search_micro_usd_per_call=0,
                primary_accounting_basis="provider_reported_exact",
                missing_evidence_policy="freeze_unknown_overage",
                pricing_version="openai-2026-08-27",
                effective_at=start,
                expires_at=end,
                source_url="https://developers.openai.com/api/docs/models/gpt-5.6-sol",
                source_sha256="d" * 64,
            ),
        ),
        fx=FxRecord(
            micros_sgd_per_usd=1_500_000,
            fx_version="bootstrap-2026-08-27",
            effective_at=start,
            expires_at=end,
            source="owner_policy",
            source_sha256="e" * 64,
        ),
    )


def _budget_evidence(clock) -> BudgetEvidenceService:
    return BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", clock)


def _provider_defaults_path(tmp_path: Path) -> Path:
    path = tmp_path / f"provider-defaults-{uuid4()}.yaml"
    shutil.copyfile(PROJECT_ROOT / "config/providers/default.yaml", path)
    path.chmod(0o600)
    return path


def _state_root(tmp_path: Path) -> Path:
    path = tmp_path / f"production-state-{uuid4()}"
    path.mkdir(mode=0o700)
    path.chmod(0o700)
    return path


def _application_paths(tmp_path: Path) -> ApplicationPaths:
    return ApplicationPaths.create(tmp_path / f"production-app-{uuid4()}")


@pytest.fixture
def migrated_sqlcipher_engine(tmp_path: Path):
    database_root = tmp_path / "production-wiring-database"
    database_root.mkdir(mode=0o700)
    database_root.chmod(0o700)
    database_path = database_root / "core.db"
    synthetic_key = bytes(range(32))
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = database_path
    config.attributes["sqlcipher_key"] = synthetic_key
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(database_path, synthetic_key)
    try:
        yield SimpleNamespace(engine=engine)
    finally:
        engine.dispose()


def _ensure_timer_schema(async_uow_factory: AsyncUnitOfWorkFactory) -> None:
    engine = async_uow_factory._engine
    with engine.begin() as connection:
        if sa.inspect(connection).has_table("timers"):
            return
        migration = importlib.import_module("apps.core.migrations.versions.0006_timers")
        context = MigrationContext.configure(connection)
        migration.op = Operations(context)  # type: ignore[attr-defined]
        migration.upgrade()


def _ensure_lifecycle_action_result_schema(
    async_uow_factory: AsyncUnitOfWorkFactory,
) -> None:
    engine = async_uow_factory._engine
    with engine.begin() as connection:
        inspector = sa.inspect(connection)
        if inspector.has_table("managed_backups"):
            return
        if not inspector.has_table("privacy_post_response_jobs"):
            migration_0007 = importlib.import_module(
                "apps.core.migrations.versions.0007_privacy_post_response_jobs"
            )
            context = MigrationContext.configure(connection)
            migration_0007.op = Operations(context)  # type: ignore[attr-defined]
            migration_0007.upgrade()
        context = MigrationContext.configure(connection)
        if not inspector.has_table("lifecycle_action_results"):
            migration_0009 = importlib.import_module(
                "apps.core.migrations.versions.0009_lifecycle_action_results"
            )
            migration_0009.op = Operations(context)  # type: ignore[attr-defined]
            migration_0009.upgrade()
        migration_0011 = importlib.import_module(
            "apps.core.migrations.versions.0012_managed_backups"
        )
        migration_0011.op = Operations(context)  # type: ignore[attr-defined]
        migration_0011.upgrade()


def _build_production_container(
    *,
    tmp_path: Path,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock,
    reachy: _ReachyStartupSafety | None = None,
    timer_prompt_player: _UnusedTimerPromptPlayer | None = None,
    privacy_post_response_enabled: bool = False,
    privacy_component_ports: dict[str, object] | None = None,
    privacy_audit_appender: object | None = None,
) -> ProductionContainer:
    _ensure_timer_schema(async_uow_factory)
    _ensure_lifecycle_action_result_schema(async_uow_factory)
    application_paths = _application_paths(tmp_path)
    with installed_test_production_openai_runtime_identity(
        container_module,
        application_paths,
    ):
        return ProductionContainer.build(
            reachy=_ReachyStartupSafety() if reachy is None else reachy,
            sqlcipher_uow_factory=async_uow_factory,
            timer_prompt_player=(
                _UnusedTimerPromptPlayer() if timer_prompt_player is None else timer_prompt_player
            ),
            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
            clock=clock,
            price_catalog=_price_catalog(),
            budget_evidence=_budget_evidence(clock),
            provider_defaults_path=_provider_defaults_path(tmp_path),
            privacy_post_response_enabled=privacy_post_response_enabled,
            privacy_component_ports=privacy_component_ports,
            privacy_audit_appender=privacy_audit_appender,
        )


def _build_privacy_enabled_production_container(
    *,
    tmp_path: Path,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock,
    reachy: _ReachyStartupSafety | None = None,
) -> ProductionContainer:
    return _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
        reachy=reachy,
        privacy_post_response_enabled=True,
        privacy_component_ports=_privacy_component_ports(),
        privacy_audit_appender=_PrivacyAuditAppender(),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("native_privacy", (False, True))
async def test_production_provider_operation_tracker_is_shared_before_reservation(
    tmp_path, migrated_sqlcipher_engine, clock, native_privacy: bool, monkeypatch
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    builder = (
        _build_privacy_enabled_production_container
        if native_privacy
        else _build_production_container
    )
    production = None
    try:
        production = builder(
            tmp_path=tmp_path,
            async_uow_factory=factory,
            clock=clock,
            reachy=_ReachyTurnSafety(),
        )
        tracker = getattr(production.core, "operations", None)
        assert tracker is not None, "ordinary and native production both require operation coverage"
        coordinator = production.turn_coordinator
        assert coordinator is not None
        assert coordinator.operations is tracker
        assert tracker.authority is coordinator.privacy_authority
        assert (tracker.authority is not None) is native_privacy
        qwen_runner = production.core.qwen_fallback.router._attempt_runner
        assert qwen_runner._operations is tracker
        if tracker.authority is not None:
            authority = tracker.authority
            assert authority.is_closed
            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
            search = production.compose_controlled_search(
                identity=_Identity(uuid4()),
                profiles=_Profiles(),
                citation_head_transport=_HeadTransport(),
                commitment_root=b"s" * 32,
                commitment_key_id="search-wire-v1",
            )
            assert search.workflow._orchestrator_factory._attempt_runner._operations is tracker
        sessions = production.session_manager
        assert sessions is not None
        household, turn = uuid4(), uuid4()
        template = replace(_reasoning_template(), household_id=household, turn_id=turn)
        preauthorization: list[object] = []

        class BoundaryReached(Exception):
            pass

        async def before_reserve(actual_template):
            preauthorization.append(actual_template)
            with pytest.raises(RuntimeError, match="operation_self_join"):
                coordinator.require_operation_join_allowed(turn)
            raise BoundaryReached

        async def invoke(*_args):
            raise AssertionError("composition test must not invoke a provider")

        monkeypatch.setattr(qwen_runner, "_pre_reservation_authorizer", before_reserve)
        with pytest.raises(RuntimeError, match="operation_unknown_turn"):
            await qwen_runner.run(template, RetryPolicy(1, 0), invoke)
        assert not preauthorization
        await sessions.open(household, turn)
        with pytest.raises(RuntimeError, match="operation_unknown_turn"):
            await qwen_runner.run(
                replace(template, household_id=uuid4()), RetryPolicy(1, 0), invoke
            )
        assert not preauthorization
        with pytest.raises(BoundaryReached):
            await qwen_runner.run(template, RetryPolicy(1, 0), invoke)
        assert preauthorization == [template]
        binding = tracker.require_active_turn(household_id=household, turn_id=turn)
        lease = tracker.enter(binding)
        lease.finish_body()
        assert await sessions.finish(turn)
        with pytest.raises(RuntimeError, match="operation_unknown_turn"):
            await qwen_runner.run(template, RetryPolicy(1, 0), invoke)
        assert preauthorization == [template]
    finally:
        if production is not None:
            if production.turn_coordinator is not None:
                active = production.turn_coordinator.active_turn_id()
                if active is not None:
                    await production.turn_coordinator.cancel(active, "privacy")
            production.core_process_lease.release_after_shutdown()
        await factory.aclose()


def _closed_authority_action_result(now: datetime) -> ActionResult:
    proposal_id = uuid4()
    idempotency_key = uuid4()
    subject_id = uuid4()
    receipt_id = uuid4()
    receipt = ActionReceipt(
        receipt_id=receipt_id,
        proposal_id=proposal_id,
        household_id=uuid4(),
        action_name="profile.export",
        resource_scope=f"profile:{subject_id}",
        resource_id=subject_id,
        idempotency_key=idempotency_key,
        outcome="executed",
        reason_code="lifecycle_executed",
        occurred_at=now,
    )
    return ActionResult(
        proposal_id=proposal_id,
        idempotency_key=idempotency_key,
        subject_id=subject_id,
        receipt_id=receipt_id,
        receipt=receipt,
        media_type="application/json",
        cache_control="no-store",
        document={"profile_id": "opaque-profile"},
        expires_at=now + timedelta(minutes=10),
        profile_id=subject_id,
        filename="profile-export.json",
    )


def _closed_authority_action_auth(result: ActionResult, now: datetime) -> AuthContext:
    binding = ActionBinding(
        household_id=uuid4(),
        proposal_id=result.proposal_id,
        turn_id=uuid4(),
        idempotency_key=result.idempotency_key,
        action_name="profile.export",
        resource_type="profile",
        resource_id=result.profile_id,
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="test-key",
            value_b64="A" * 43 + "=",
        ),
        policy_version="phase1-container-test-v1",
        session_id=uuid4(),
        subject_id=result.subject_id,
    )
    return AuthContext(
        grant_id=uuid4(),
        subject_id=result.subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=now,
    )


def test_production_container_build_requires_explicit_task1_key_provider() -> None:
    parameter = inspect.signature(ProductionContainer.build).parameters[
        "task1_identity_key_provider"
    ]

    assert parameter.default is inspect.Parameter.empty


def test_production_container_build_requires_action_registry_boundary() -> None:
    parameters = inspect.signature(ProductionContainer.build).parameters

    assert "action_provider_registry" not in parameters
    assert "action_receipts" not in parameters
    assert parameters["timer_prompt_player"].default is inspect.Parameter.empty


@pytest.mark.asyncio
async def test_production_container_privacy_enabled_fails_closed_without_required_adapters(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    parameters = inspect.signature(ProductionContainer.build).parameters
    assert "privacy_transport_reconciler" not in parameters
    assert "privacy_budget_reconciler" not in parameters
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    with pytest.raises(
        RuntimeError,
        match=(
            "privacy_post_response_production_adapters_missing:"
            "privacy_component_ports,privacy_audit_appender"
        ),
    ):
        _build_production_container(
            tmp_path=tmp_path,
            async_uow_factory=async_uow_factory,
            clock=clock,
            privacy_post_response_enabled=True,
        )
    await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_native_privacy_disabled_cannot_issue_proof(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    try:
        assert production.privacy_post_response is None
        assert production.core.operations.authority is None
        assert production.session_manager is not None
        assert production.turn_coordinator is not None
        with pytest.raises(
            TypeError,
            match="privacy_reconciliation_native_authority_required",
        ):
            PrivacyReconciliationBoundary.from_production_core(
                core=production.core,
                sessions=production.session_manager,
                coordinator=production.turn_coordinator,
                reconciler=production.budget_reconciler,
            )
    finally:
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_builds_one_native_privacy_reconciliation_graph(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    statements: list[str] = []

    def record_statement(_connection, _cursor, statement, _parameters, _context, _many) -> None:
        statements.append(statement)

    sa.event.listen(
        migrated_sqlcipher_engine.engine,
        "before_cursor_execute",
        record_statement,
    )
    production: ProductionContainer | None = None
    try:
        production = _build_privacy_enabled_production_container(
            tmp_path=tmp_path,
            async_uow_factory=async_uow_factory,
            clock=clock,
        )
        container = production
        assert container.privacy_post_response is not None
        worker = container.privacy_post_response.worker
        boundary = worker._reconciliation_boundary
        assert type(boundary) is PrivacyReconciliationBoundary
        assert type(worker._transport) is PrivacyTransportReconciliationAdapter
        assert type(worker._budget) is PrivacyBudgetReconciliationAdapter
        assert worker._transport._boundary is boundary
        assert worker._budget._reconciliation_boundary is boundary
        assert boundary._tracker is container.core.operations
        assert boundary._guard is container.core.budget_guard
        assert boundary._uow_factory is container.core.sqlcipher_uow_factory
        assert boundary._reconciler is worker._budget._reconciler
        assert boundary._sessions._coordinator is boundary._coordinator

        authority = container.privacy_post_response.authority
        authority.close_and_capture()
        receipt = await worker.global_reconcile_once(authority, "periodic_recovery")
        assert receipt.authority_generation == authority.current_generation
        assert any(
            "SELECT COUNT(*),MAX(id) FROM budget_reservations" in statement
            for statement in statements
        )
        assert any(
            "SELECT COUNT(*) FROM budget_reservations" in statement for statement in statements
        )

        foreign_reconciler = ExpiredBudgetReconciler(
            async_uow_factory,
            clock,
            container.core.budget_guard,
        )
        with pytest.raises(
            RuntimeError,
            match="privacy_budget_global_configuration_invalid",
        ):
            PrivacyBudgetReconciliationAdapter(
                container.core.budget_guard,
                reconciliation_boundary=boundary,
                reconciler=foreign_reconciler,
            )
    finally:
        sa.event.remove(
            migrated_sqlcipher_engine.engine,
            "before_cursor_execute",
            record_statement,
        )
        if production is not None:
            production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("publish", "recover", "consume"))
async def test_production_container_wires_privacy_authority_into_action_result_store(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
    operation: str,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_privacy_enabled_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    try:
        assert production.privacy_post_response is not None
        authority = production.privacy_post_response.authority
        assert type(authority) is PrivacyAuthorityStore
        store = production.action_memory.action_results
        assert store._privacy_authority is authority

        authority.close_and_capture()
        result = _closed_authority_action_result(clock.now())
        auth = _closed_authority_action_auth(result, clock.now())

        with pytest.raises(PermissionError, match="privacy_authority_closed"):
            if operation == "publish":
                await store.publish_once(result)
            elif operation == "recover":
                assert result.receipt is not None
                await store.recover_token_for_receipt(result.receipt, auth)
            else:
                await store.consume_authenticated_once("closed-authority-token", auth)
    finally:
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_wires_privacy_authority_into_enrollment_service(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_privacy_enabled_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    try:
        assert production.privacy_post_response is not None
        authority = production.privacy_post_response.authority
        assert type(authority) is PrivacyAuthorityStore
        enrollments = production.task1_identity.identity_services.enrollments
        assert enrollments._privacy_authority is authority

        authority.close_and_capture()

        with pytest.raises(PermissionError, match="privacy_authority_closed"):
            await enrollments.request(
                cast(RequestEnrollment, object()),
                cast(AuthContext, object()),
            )
    finally:
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_native_privacy_denies_actual_session_admission(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_privacy_enabled_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
        reachy=_ReachyTurnSafety(),
    )
    turn_id = uuid4()
    try:
        assert production.privacy_post_response is not None
        assert production.session_manager is not None
        assert production.turn_coordinator is not None
        authority = production.privacy_post_response.authority
        authority.close_and_capture()

        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked") as denied:
            await production.session_manager.open(uuid4(), turn_id)

        assert denied.value.retry_after_ms is None
        assert production.turn_coordinator.privacy_authority is authority
        assert production.session_manager.active is None
        assert production.turn_coordinator.active_turn_id() is None
    finally:
        if production.turn_coordinator is not None and production.turn_coordinator.is_current(
            turn_id
        ):
            await production.turn_coordinator.cancel(turn_id, "privacy")
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_session_admits_fresh_requests_after_native_reopen(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    reachy = _ReachyTurnSafety()
    production = _build_privacy_enabled_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
        reachy=reachy,
    )
    household_id = uuid4()
    try:
        assert production.privacy_post_response is not None
        assert production.turn_coordinator is not None
        assert production.session_manager is not None
        authority = production.privacy_post_response.authority
        assert production.turn_coordinator.privacy_authority is authority
        for _ in range(2):
            authority.close_and_capture()
            with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
                await production.session_manager.open(household_id, uuid4())
            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
            turn_id = uuid4()
            admission = await production.session_manager.open(household_id, turn_id)
            assert admission.household_id == household_id
            assert admission.turn_id == turn_id
            assert production.turn_coordinator.active_turn_id() == turn_id
            assert await production.session_manager.finish(turn_id) is True
            assert production.session_manager.active is None
            assert production.turn_coordinator.active_turn_id() is None
            assert turn_id in reachy.stopped
    finally:
        if production.turn_coordinator is not None:
            active = production.turn_coordinator.active_turn_id()
            if active is not None:
                await production.turn_coordinator.cancel(active, "privacy")
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_builds_against_head_migrated_sqlcipher_database(
    clock,
    tmp_path: Path,
) -> None:
    db_root = tmp_path / "private"
    db_root.mkdir(mode=0o700)
    db_root.chmod(0o700)
    db_path = db_root / "head.db"
    key = bytes(range(32))
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = db_path
    config.attributes["sqlcipher_key"] = key
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(db_path, key)
    async_uow_factory = AsyncUnitOfWorkFactory(engine)
    production: ProductionContainer | None = None
    try:
        production = _build_production_container(
            tmp_path=tmp_path,
            async_uow_factory=async_uow_factory,
            clock=clock,
        )
        assert production.task1_identity is not None
    finally:
        if production is not None:
            production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_production_expiry_start_failure_releases_lease_and_remains_unready(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path, async_uow_factory=factory, clock=clock
    )

    class FailedExpiry:
        async def drain_before_ready(self) -> None:
            raise RuntimeError("prepared_mutation_expiry_conflict")

        async def run_periodically(self, stop) -> None:
            pytest.fail("failed startup must not run expiry worker")

    try:
        assert production.identity_lifecycle is not None
        production.identity_lifecycle.prepared_mutations = FailedExpiry()
        with pytest.raises(RuntimeError, match="prepared_mutation_expiry_conflict"):
            await production.start()
        with pytest.raises(RuntimeError, match="core_process_lease_not_held"):
            production.core_process_lease.require_held()
        with pytest.raises(RuntimeError, match="identity_revocation_runtime_unhealthy"):
            production.identity_lifecycle.require_ready()
    finally:
        production.core_process_lease.release_after_shutdown()
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("during_start", [False, True])
async def test_rejected_production_start_preserves_existing_lease(
    migrated_sqlcipher_engine, clock, tmp_path: Path, during_start: bool
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path, async_uow_factory=factory, clock=clock
    )
    assert production.identity_lifecycle is not None
    expiry = production.identity_lifecycle.prepared_mutations
    entered = asyncio.Event()
    release = asyncio.Event()

    class PausedExpiry:
        async def drain_before_ready(self) -> None:
            entered.set()
            await release.wait()
            await expiry.drain_before_ready()

        async def run_periodically(self, stop) -> None:
            await expiry.run_periodically(stop)

    production.identity_lifecycle.prepared_mutations = PausedExpiry()
    if not during_start:
        release.set()
    starting = asyncio.create_task(production.start())
    try:
        await entered.wait()
        if not during_start:
            await starting
        with pytest.raises(RuntimeError, match="already_started|start_in_progress"):
            await production.start()
        production.core_process_lease.require_held()
        release.set()
        await starting
        for dependency in production.readiness_dependencies:
            dependency.require_ready()
    finally:
        release.set()
        await asyncio.gather(starting, return_exceptions=True)
        await production.stop()
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_foundation_start", [False, True])
async def test_production_expiry_worker_stops_before_foundation_releases_lease(
    migrated_sqlcipher_engine, clock, tmp_path: Path, monkeypatch, fail_foundation_start: bool
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path, async_uow_factory=factory, clock=clock
    )
    assert production.identity_lifecycle is not None
    expiry = production.identity_lifecycle.prepared_mutations
    events: list[str] = []
    finished = asyncio.Event()

    class ObservedExpiry:
        async def drain_before_ready(self) -> None:
            await expiry.drain_before_ready()

        async def run_periodically(self, stop) -> None:
            try:
                await expiry.run_periodically(stop)
            finally:
                events.append("expiry:stop")
                finished.set()

    lease_type = type(production.core_process_lease)
    original_release = lease_type.release_after_shutdown

    def release_lease(lease) -> None:
        if lease is production.core_process_lease:
            assert finished.is_set(), "expiry still active at lease release"
            assert not factory._closed, "foundation must retain shared storage"
            events.append("lease:release")
        original_release(lease)

    production.identity_lifecycle.prepared_mutations = ObservedExpiry()
    monkeypatch.setattr(lease_type, "release_after_shutdown", release_lease)
    if fail_foundation_start:

        async def fail_recovery() -> None:
            raise RuntimeError("synthetic foundation startup failure")

        monkeypatch.setattr(production.startup_turn_recovery, "recover_before_ready", fail_recovery)
    try:
        if fail_foundation_start:
            with pytest.raises(RuntimeError, match="synthetic foundation startup failure"):
                await production.start()
        else:
            await production.start()
            await production.stop()
        assert events == ["expiry:stop", "lease:release"]
        if not fail_foundation_start:
            assert factory._closed
    finally:
        original_release(production.core_process_lease)
        await factory.aclose()


@pytest.mark.asyncio
async def test_production_stop_joins_inflight_expiry_drain_before_lease_release(
    migrated_sqlcipher_engine, clock, tmp_path: Path, monkeypatch
) -> None:
    import sys
    import traceback

    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path, async_uow_factory=factory, clock=clock
    )
    assert production.identity_lifecycle is not None
    expiry = production.identity_lifecycle.prepared_mutations
    entered = asyncio.Event()
    cancelled = asyncio.Event()
    allow_finish = asyncio.Event()
    finished = asyncio.Event()
    releases: list[tuple[bool, bool, bool]] = []
    loop = asyncio.get_running_loop()
    began = loop.time()
    stages: list[tuple[str, float]] = []
    primary: BaseException | None = None

    def stage(name: str) -> None:
        stages.append((name, round(loop.time() - began, 6)))

    def describe_task(task) -> str:
        if task.cancelled():
            return "cancelled"
        if task.done():
            error = task.exception()
            return "completed" if error is None else "".join(traceback.format_exception(error))
        frames: list[str] = []
        awaited = task.get_coro()
        while awaited is not None:
            frame = getattr(awaited, "cr_frame", None) or getattr(awaited, "gi_frame", None)
            if frame is not None:
                frames.append(f"{frame.f_code.co_filename}:{frame.f_lineno}:{frame.f_code.co_name}")
            awaited = getattr(awaited, "cr_await", None) or getattr(awaited, "gi_yieldfrom", None)
        return "pending: " + " -> ".join(frames)

    def diagnostic() -> str:
        worker_frames = sys._current_frames()
        workers = [
            "".join(traceback.format_stack(worker_frames[thread.ident]))
            for thread in factory._executor._threads
            if thread.ident in worker_frames
        ]
        return (
            f"lifecycle stages={stages}; elapsed={loop.time() - began:.6f}; "
            f"entered={entered.is_set()}; cancelled={cancelled.is_set()}; "
            f"finished={finished.is_set()}; factory_closed={factory._closed}; "
            f"transaction_locked={factory._transaction_lock.locked()}; "
            f"stop_requested={production._stop_requested}; releases={releases}; "
            f"starting={describe_task(starting)}; "
            f"stopping={None if stopping is None else describe_task(stopping)}; "
            f"owned SQL worker stacks={workers}"
        )

    class BlockedExpiry:
        async def drain_before_ready(self) -> None:
            stage("initial_drain_enter")
            await expiry.drain_before_ready()
            stage("initial_drain_returned")
            try:
                stage("second_factory_enter_requested")
                async with factory():
                    stage("second_factory_entered")
                    entered.set()
                    try:
                        await asyncio.Event().wait()
                    finally:
                        stage("blocked_drain_cancelled")
                        cancelled.set()
                        await allow_finish.wait()
            finally:
                stage("blocked_drain_finished")
                finished.set()

        async def run_periodically(self, stop) -> None:
            pytest.fail("stopped startup must not run expiry worker")

    production.identity_lifecycle.prepared_mutations = BlockedExpiry()
    lease_type = type(production.core_process_lease)
    original_release = lease_type.release_after_shutdown
    starting = asyncio.create_task(production.start())
    stage("starting_created")

    def release_lease(lease) -> None:
        if lease is production.core_process_lease:
            stage("lease_release")
            releases.append((starting.done(), finished.is_set(), factory._closed))
        original_release(lease)

    monkeypatch.setattr(lease_type, "release_after_shutdown", release_lease)
    stopping = None
    try:
        async with asyncio.timeout(2):
            await entered.wait()
            stage("stop_requested")
            stopping = asyncio.create_task(production.stop())
            await cancelled.wait()
            production.core_process_lease.require_held()
            assert not factory._closed
            assert not stopping.done()
            allow_finish.set()
            await stopping
            with pytest.raises(asyncio.CancelledError):
                await starting
        assert releases == [(True, True, False)]
        assert factory._closed
    except BaseException as error:
        primary = error
        error.add_note(diagnostic())
        raise
    finally:
        allow_finish.set()
        outcomes = []
        if stopping is not None:
            outcomes.extend(await asyncio.gather(stopping, return_exceptions=True))
        starting.cancel()
        outcomes.extend(await asyncio.gather(starting, return_exceptions=True))
        original_release(production.core_process_lease)
        await factory.aclose()
        stage("cleanup_complete")
        print(f"lifecycle diagnostic stages={stages}; releases={releases}")
        failures = [
            result
            for result in outcomes
            if isinstance(result, BaseException) and not isinstance(result, asyncio.CancelledError)
        ]
        if failures:
            if primary is not None:
                for error in failures:
                    primary.add_note(
                        "observed task failure: " + "".join(traceback.format_exception(error))
                    )
            else:
                raise BaseExceptionGroup("lifecycle task failures during cleanup", failures)


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_foundation_start", [False, True])
async def test_production_retains_lease_when_expiry_shutdown_gate_fails(
    migrated_sqlcipher_engine, clock, tmp_path: Path, monkeypatch, fail_foundation_start: bool
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path, async_uow_factory=factory, clock=clock
    )
    assert production.identity_lifecycle is not None

    async def fail_expiry_stop(supervisor) -> None:
        assert not factory._closed
        raise RuntimeError("synthetic expiry shutdown failure")

    async def fail_recovery() -> None:
        raise RuntimeError("synthetic foundation startup failure")

    monkeypatch.setattr(
        type(production.identity_lifecycle), "_stop_prepared_mutations_owned", fail_expiry_stop
    )
    if fail_foundation_start:
        monkeypatch.setattr(production.startup_turn_recovery, "recover_before_ready", fail_recovery)
    try:
        if not fail_foundation_start:
            await production.start()
        with pytest.raises(RuntimeError, match="synthetic expiry shutdown failure"):
            if fail_foundation_start:
                await production.start()
            else:
                await production.stop()
        production.core_process_lease.require_held()
        with pytest.raises(RuntimeError, match="runtime_unhealthy"):
            production.identity_lifecycle.require_ready()
    finally:
        await production.identity_lifecycle.stop()
        production.core_process_lease.release_after_shutdown()
        await factory.aclose()


@pytest.mark.asyncio
async def test_production_container_starts_task1_runtime_and_drains_revocation_before_readiness(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    event_id = uuid4()
    subject_id = uuid4()
    household_id = uuid4()
    reachy = _ReachyStartupSafety()
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (
                str(household_id),
                b"household-label",
                "Asia/Singapore",
                utc_storage(clock.now()),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(subject_id),
                str(household_id),
                None,
                0,
                "adult",
                b"profile-label-ciphertext-has-enough-bytes",
                None,
                b"[]",
                0,
                3,
                1,
                None,
                utc_storage(clock.now()),
                utc_storage(clock.now()),
                utc_storage(clock.now()),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subject_revocation_outbox "
            "(id,event_key,subject_id,new_authority_generation,state,occurred_at,"
            "attempt_count,fencing_token) VALUES (?,?,?,?, 'pending', ?,0,0)",
            (
                str(event_id),
                f"test.revocation.{event_id}",
                str(subject_id),
                4,
                utc_storage(clock.now()),
            ),
        )

    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
        reachy=reachy,
    )
    started = False
    try:
        assert production.task1_identity is not None
        assert production.identity_lifecycle is not None
        assert production.readiness_dependencies[0] is production.identity_lifecycle
        with pytest.raises(RuntimeError, match="identity_revocation_runtime_unhealthy"):
            production.identity_lifecycle.require_ready()

        await production.start()
        started = True

        for dependency in production.readiness_dependencies:
            dependency.require_ready()
        with migrated_sqlcipher_engine.engine.connect() as connection:
            state, receipt_id = connection.exec_driver_sql(
                "SELECT state,reconciliation_receipt_id FROM subject_revocation_outbox WHERE id=?",
                (str(event_id),),
            ).one()
        assert state == "completed"
        assert receipt_id is not None
        assert production.task1_identity.revocation_worker.completed_event_ids == (event_id,)
        assert reachy.stopped == [None]
    finally:
        if started:
            await production.stop()
        else:
            production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_installs_task1_facades_on_foundation_uow_factory(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    try:
        assert production.task1_identity is not None
        assert production.task1_identity.uow_factory is async_uow_factory
        assert production.core.sqlcipher_uow_factory is async_uow_factory
        assert production.task1_identity.budget_guard is production.core.budget_guard
        accounting_facade = async_uow_factory._repository_facades["provider_calls"]
        assert accounting_facade.requires_settlement_authority(production.core.budget_guard) is True
        identity_services = production.task1_identity.identity_services
        assert identity_services.enrollments is not None
        assert identity_services.enrollment_mutations is not None
        assert identity_services.consent_evidence is not None
        assert identity_services.consent_hmac_verifier is not None
        assert identity_services.policy is not None
        async with async_uow_factory() as uow:
            for facade_name in (
                "profiles",
                "consent_receipts",
                "guest_disclosure_challenges",
                "guest_session_consents",
                "sessions",
                "event_receipts",
                "subject_revocation_outbox",
                "subject_revocation_effects",
                "provider_calls",
                "enrollments",
                "biometric_templates",
                "admin_sessions",
                "prepared_mutations",
                "lan_admin_sessions",
            ):
                assert hasattr(uow, facade_name), facade_name
            await uow.rollback()

        class LateFacadeFactory:
            def bind(self, uow):
                return uow

        with pytest.raises(RuntimeError, match="registration"):
            async_uow_factory.register_repository_facades({"late_identity": LateFacadeFactory()})
        with pytest.raises(RuntimeError, match="registration"):
            async_uow_factory.register_commit_signal(
                "late_subject_revocation",
                production.task1_identity.revocation_worker,
            )
    finally:
        production.core_process_lease.release_after_shutdown()
        if production.task1_identity is not None and production.task1_identity.uow_factory is not (
            async_uow_factory
        ):
            await production.task1_identity.uow_factory.aclose()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_exposes_timer_runtime_and_startup_readiness(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    started = False
    try:
        assert type(production.timer_runtime) is TimerRuntime
        assert type(production.timer_runtime.service) is TimerService
        assert type(production.timer_runtime.repository) is SqlTimerRepository
        assert type(production.timer_lifecycle) is TimerRuntimeSupervisor
        assert production.timer_lifecycle.runtime is production.timer_runtime
        scheduler_probes = [
            probe
            for probe in production.require_operational_views().health._probes
            if getattr(probe, "component", None) == "scheduler"
        ]
        assert len(scheduler_probes) == 1
        assert scheduler_probes[0].dependencies == (production.timer_lifecycle,)
        assert not hasattr(production.timer_runtime, "action_provider")

        assert production.readiness_dependencies == (
            production.identity_lifecycle,
            production.budget_lifecycle,
            production.timer_lifecycle,
        )
        with pytest.raises(RuntimeError, match="timer_runtime_unhealthy"):
            production.timer_lifecycle.require_ready()

        await production.start()
        started = True

        production.timer_lifecycle.require_ready()
        assert (await scheduler_probes[0].snapshot()).status == "healthy"
        for dependency in production.readiness_dependencies:
            dependency.require_ready()
    finally:
        if started:
            await production.stop()
        else:
            production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_wires_c22_resilience_boundaries_without_claiming_c21(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    try:
        resilience = production.resilience

        assert type(resilience) is ProductionResilienceRuntime
        assert type(resilience.fault_policy) is FaultPolicy
        assert resilience.c21_data_lifecycle_complete is False
        assert set(resilience.safety_lanes) == {"reachy", "timer", "privacy", "restart"}
        assert all(type(lane) is PriorityLane for lane in resilience.safety_lanes.values())
        assert all(
            lane.safety_capacity <= 64 and lane.work_capacity <= 256
            for lane in resilience.safety_lanes.values()
        )
        assert {(key.provider, key.purpose) for key in resilience.provider_circuit_breakers} == {
            ("openai", "cloud_stt"),
            ("openai", "cloud_reasoning"),
            ("openai", "cloud_tts"),
            ("openai", "web_search"),
            ("qwen", "cloud_reasoning"),
        }
        assert all(
            type(breaker) is CircuitBreaker
            for breaker in resilience.provider_circuit_breakers.values()
        )
        assert type(resilience.restart_recovery) is RestartRecovery
        assert resilience.restart_recovery is production.startup_turn_recovery.restart_recovery
        assert production.core.resilience is resilience
        assert (
            production.core.qwen_fallback.router._attempt_runner._provider_circuit_breakers
            is resilience.provider_circuit_breakers
        )
    finally:
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_wires_fresh_restore_boundary(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.adapters.sqlcipher import fresh_mac_restore
    from tuntun_core.adapters.sqlcipher.fresh_mac_restore import SqlCipherFreshMacRestoreBoundary

    def forbidden(*args, **kwargs):
        raise AssertionError("construction must not open a restore SQL scope")

    monkeypatch.setattr(fresh_mac_restore, "create_sqlcipher_engine", forbidden)
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = None
    try:
        production = _build_production_container(
            tmp_path=tmp_path,
            async_uow_factory=factory,
            clock=clock,
        )
        reconciler = production.startup_turn_recovery._data_lifecycle_reconciler
        assert type(reconciler) is DataLifecycleStartupReconciler
        switcher = reconciler._restore_switcher
        assert type(switcher) is KeychainRestoreSwitcher
        boundary = switcher._restore_boundary
        assert type(boundary) is SqlCipherFreshMacRestoreBoundary
        assert vars(boundary) == {}
        inventory = reconciler._restore_stager._staging_inventory_path
        assert switcher._database_path == inventory.parent / "tuntun.db"
        assert switcher._database_path.is_relative_to(tmp_path)
        assert production.core.sqlcipher_uow_factory is factory
        assert not factory._closed
    finally:
        if production is not None:
            production.core_process_lease.release_after_shutdown()
        await factory.aclose()


@pytest.mark.asyncio
async def test_production_container_wires_startup_ownership_reconciler(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    paths = _application_paths(tmp_path)
    monkeypatch.setattr(sys.modules[__name__], "_application_paths", lambda ignored: paths)
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = None
    try:
        production = _build_production_container(
            tmp_path=tmp_path,
            async_uow_factory=async_uow_factory,
            clock=clock,
        )
        lifecycle = production.startup_turn_recovery._data_lifecycle_reconciler
        callback = lifecycle._ownership_reconcile
        reconciler = callback.__self__
        assert type(reconciler) is InstallationOwnershipReconciler
        assert reconciler._factory is async_uow_factory
        assert reconciler._database == paths.data / "tuntun.db"
        assert reconciler._database == lifecycle._restore_switcher._database_path
        assert not async_uow_factory._registration_closed
        assert not async_uow_factory._closed
    finally:
        if production is not None:
            production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_exposes_action_memory_runtime_and_facades(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    try:
        keys = task1_test_identity_keys()
        assert type(production.action_memory) is ActionMemoryRuntime
        assert type(production.action_memory.action_results) is SqlOneTimeActionResultStore
        startup_lifecycle = production.startup_turn_recovery._data_lifecycle_reconciler
        assert type(startup_lifecycle) is DataLifecycleStartupReconciler
        assert startup_lifecycle._action_results is production.action_memory.action_results
        assert type(startup_lifecycle._restore_switcher) is KeychainRestoreSwitcher
        assert type(startup_lifecycle._restore_stager) is KeychainRecoveryStager
        assert (
            type(production.action_memory.action_proposals._source_evidence)
            is ActionSourceEvidenceService
        )
        expected_crypto = ActionProposalCrypto(
            keys.action_parameters.root_key,
            source_key_id=keys.action_parameters.key_id,
        )
        assert (
            production.action_memory.action_proposals._crypto._aead_key_id
            == expected_crypto._aead_key_id
        )
        mapper_factory = production.action_memory.proposal_stager._mapper_factory
        assert mapper_factory._root == keys.action_parameters.root_key
        assert mapper_factory._key_id == keys.action_parameters.key_id
        assert (
            production.action_memory.action_provider_registry.action_names()
            == PRODUCTION_ACTION_PROVIDER_NAMES
        )
        assert (
            production.action_memory.memory_queries._child_memory_consents
            is production.task1_identity.identity_services.consents
        )
        assert (
            production.action_memory.memory_proposals._child_memory_consents
            is production.task1_identity.identity_services.consents
        )
        assert (
            production.action_memory.memory_proposals._child_authority_commitments._commitments.key_id
            == keys.action_parameters.key_id
        )
        for action_name in MEMORY_ACTION_NAMES:
            provider = production.action_memory.action_provider_registry.get(action_name).provider
            assert type(provider) is MemoryLocalActionProvider
            assert provider._decisions is production.action_memory.memory_proposals
            assert provider._receipts is production.action_memory.action_receipts
        for action_name in ("identity.enroll", "identity.enrollment.cancel"):
            registration = production.action_memory.action_provider_registry.get(action_name)
            assert registration.effect_kind == "database_local"
            assert registration.replay_policy == "not_applicable"
            assert type(registration.provider) is IdentityLocalActionProvider
            assert (
                registration.provider._enrollments
                is production.task1_identity.identity_services.enrollments
            )
            assert registration.provider._receipts is production.action_memory.action_receipts
        for action_name in LIFECYCLE_ACTION_NAMES:
            provider = production.action_memory.action_provider_registry.get(action_name).provider
            assert type(provider) is LifecycleExternalActionProvider
            assert not hasattr(provider._memory_exports, "_action_results")
            assert not hasattr(provider._profile_exports, "_action_results")
            assert startup_lifecycle._profile_deletions is provider.profile_deletions
            destroyer = provider.profile_deletions._profile_data
            assert destroyer._budget_guard is production.core.budget_guard
            assert destroyer._uow_factory is async_uow_factory
            assert destroyer._clock is clock
            assert provider.profile_deletions._source_integrity._uow_factory is async_uow_factory
        for action_name in BACKUP_ACTION_NAMES:
            provider = production.action_memory.action_provider_registry.get(action_name).provider
            assert type(provider) is BackupExternalActionProvider
        async with async_uow_factory() as uow:
            for facade_name in (
                "action_proposals",
                "action_execution_claims",
                "action_receipts",
                "action_results",
            ):
                assert hasattr(uow, facade_name), facade_name
            await uow.rollback()
    finally:
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_installs_real_action_authority_revocation_handler(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    try:
        assert production.task1_identity is not None
        handler = production.task1_identity.post_commit_revocation_handlers["action_authorities"]
        assert type(handler) is ActionAuthorityRevocationHandler
        assert (
            production.task1_identity.revocation_processor.handlers["action_authorities"] is handler
        )
    finally:
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_build_registers_timer_provider_once_on_action_registry(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    _ensure_timer_schema(async_uow_factory)
    application_paths = _application_paths(tmp_path)
    with installed_test_production_openai_runtime_identity(
        container_module,
        application_paths,
    ):
        production = ProductionContainer.build(
            reachy=_ReachyStartupSafety(),
            sqlcipher_uow_factory=async_uow_factory,
            timer_prompt_player=_UnusedTimerPromptPlayer(),
            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
            clock=clock,
            price_catalog=_price_catalog(),
            budget_evidence=_budget_evidence(clock),
            provider_defaults_path=_provider_defaults_path(tmp_path),
        )
    try:
        assert type(production.action_memory) is ActionMemoryRuntime
        registry = production.action_memory.action_provider_registry
        assert type(registry) is ActionProviderRegistry
        assert registry.action_names() == PRODUCTION_ACTION_PROVIDER_NAMES
        assert type(production.action_memory.action_receipts) is ProductionActionReceiptFactory
        provider = registry.get("timer.create").provider
        assert type(provider) is TimerLocalActionProvider
        assert provider.provider_name == "timer"
        assert provider.action_names == frozenset({"timer.create", "timer.cancel"})
        assert provider._timers is production.timer_runtime.service
        assert production.timer_runtime.service._uow_factory is async_uow_factory
        for action_name in LIFECYCLE_ACTION_NAMES:
            registration = registry.get(action_name)
            assert registration.effect_kind == "external_post_commit"
            assert registration.replay_policy == "idempotent_resume"
            assert registration.provider_name == "lifecycle"
            assert type(registration.provider) is LifecycleExternalActionProvider
        for action_name in BACKUP_ACTION_NAMES:
            registration = registry.get(action_name)
            assert registration.effect_kind == "external_post_commit"
            assert registration.replay_policy == "idempotent_resume"
            assert registration.provider_name == "backup"
            assert type(registration.provider) is BackupExternalActionProvider
            backup_provider = registration.provider
            assert type(backup_provider._backups) is BackupService
            assert type(backup_provider._backups._catalog) is SqlManagedBackupCatalog
            assert type(backup_provider._backups._recipients) is SqlBackupRecipientRepository
            assert backup_provider._backups._switcher._database_path == (
                application_paths.data / container_module._PRODUCTION_DATABASE_NAME
            )
            binding = ActionBinding(
                household_id=uuid4(),
                proposal_id=uuid4(),
                turn_id=uuid4(),
                idempotency_key=uuid4(),
                action_name="backup.recovery_key.create",
                resource_type="backup",
                resource_id=None,
                parameter_commitment=Commitment(
                    algorithm="HMAC-SHA-256",
                    key_id="backup-presence-test-v1",
                    value_b64="A" * 43 + "=",
                ),
                policy_version="phase1-v1",
                session_id=uuid4(),
                subject_id=uuid4(),
            )
            auth = AuthContext(
                grant_id=uuid4(),
                subject_id=binding.subject_id,
                binding=binding,
                assurance=AssuranceLevel.PASSKEY_VERIFIED,
                assurance_source="passkey",
                consumed_at=clock.now(),
            )
            source = backup_provider._presence_receipt_source
            assert inspect.iscoroutinefunction(source)
            closure_vars = inspect.getclosurevars(source)
            assert type(closure_vars.nonlocals["local_presence"]) is LocalPresenceService
            mismatched_binding = ActionBinding(
                household_id=binding.household_id,
                proposal_id=binding.proposal_id,
                turn_id=binding.turn_id,
                idempotency_key=uuid4(),
                action_name=binding.action_name,
                resource_type=binding.resource_type,
                resource_id=binding.resource_id,
                parameter_commitment=binding.parameter_commitment,
                policy_version=binding.policy_version,
                session_id=binding.session_id,
                subject_id=binding.subject_id,
            )
            mismatched_auth = AuthContext(
                grant_id=auth.grant_id,
                subject_id=auth.subject_id,
                binding=mismatched_binding,
                assurance=auth.assurance,
                assurance_source=auth.assurance_source,
                consumed_at=auth.consumed_at,
            )
            with pytest.raises(
                PermissionError,
                match="backup_owner_presence_receipt_mismatch",
            ):
                await source(
                    SimpleNamespace(binding=binding),
                    mismatched_auth,
                )
    finally:
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_default_simulated_guest_app_installs_concrete_offline_stack(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    try:
        assert production.action_memory is not None
        assert production.timer_runtime is not None
        installed = production.install_simulated_guest_app(
            ports=object(),  # type: ignore[arg-type]
            completed_audio=object(),  # type: ignore[arg-type]
            household_id=uuid4(),
            device_id=uuid4(),
            loopback_host="127.0.0.1",
            identity=_OfflineIdentityContext(),
            profiles=_OfflineProfileProjection(),
            provider_egress=ProviderEgressAuthorizer(
                route_drafts=object(),  # type: ignore[arg-type]
                consent_evidence=object(),  # type: ignore[arg-type]
                route_authorizer=object(),  # type: ignore[arg-type]
                binder=object(),  # type: ignore[arg-type]
                clock=clock,
            ),
            offline_confirmation_prompt_player=_OfflinePromptPlayer(),
            offline_confirmation_responses=_OfflineResponseListener(),
        )

        engine = installed.composition.linear_engine
        assert engine is not None
        assert type(engine._offline_recognizer) is LocalAsrRecognizer
        assert production.offline_asr_lifecycle._recognizer is engine._offline_recognizer
        assert installed.composition.workflow._engine is engine
        assert type(engine._offline_actions) is OfflineActionRouter
        context_factory = installed.composition.workflow._turn_context_factory
        assert type(context_factory) is OfflineTurnRequestContextFactory
        assert type(context_factory._consent_challenges) is SqlLiveConsentChallengeSource
    finally:
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_build_fails_closed_without_lifecycle_provider(
    monkeypatch: pytest.MonkeyPatch,
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)

    def _skip_lifecycle_install(registry, provider):
        del registry, provider

    monkeypatch.setattr(
        container_module,
        "install_lifecycle_external_action_provider",
        _skip_lifecycle_install,
        raising=False,
    )

    with pytest.raises(RuntimeError, match="lifecycle_external_provider_required"):
        _build_production_container(
            tmp_path=tmp_path,
            async_uow_factory=async_uow_factory,
            clock=clock,
        )
    await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_model_timer_proposal_executes_with_shared_parameter_key(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    household_id, device_id, subject_id, session_id, turn_id = (
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
    )
    now = clock.now()
    try:
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES(?,?,?,?)",
                (str(household_id), b"household", "Asia/Singapore", utc_storage(now)),
            )
            connection.exec_driver_sql(
                "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
                "signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,0,?,NULL)",
                (
                    str(device_id),
                    str(household_id),
                    "reachy-mini",
                    f"test-{device_id}",
                    b"signing-key",
                    "test-device-key-v1",
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) "
                "VALUES(?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
                (
                    str(subject_id),
                    str(household_id),
                    b"profile-label-ciphertext-has-enough-bytes",
                    b"[]",
                    utc_storage(now),
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
                "opened_at,last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
                (
                    str(session_id),
                    str(household_id),
                    str(device_id),
                    str(subject_id),
                    utc_storage(now),
                    utc_storage(now),
                ),
            )

        request_commitment = Commitment(
            algorithm="HMAC-SHA-256",
            key_id="request-test-v1",
            value_b64="A" * 43 + "=",
        )
        route = RouteAuthorization(
            authorization_id=uuid4(),
            request_id=uuid4(),
            attempt_id=uuid4(),
            purpose="cloud_reasoning",
            household_id=household_id,
            subject_id=subject_id,
            session_id=session_id,
            turn_id=turn_id,
            provider="openai",
            model="gpt-5.6-sol",
            request_commitment=request_commitment,
            max_input_bytes=32_000,
            max_input_units=8_000,
            privacy_receipt_id=uuid4(),
            consent_receipt_ids=(uuid4(),),
            budget_reservation_id=uuid4(),
            maximum_sensitivity=Sensitivity.PUBLIC,
            expires_at=now + timedelta(minutes=5),
        )
        turn = AssistantTurn.model_validate(
            {
                "answer_text": "Okay, I prepared a tea timer.",
                "answer_language": "en",
                "memory_proposals": (),
                "action_proposals": (
                    {
                        "kind": "timer_create",
                        "duration_seconds": 60,
                        "label": "tea",
                        "confidence_micros": 900_000,
                        "reason": "speaker requested it",
                    },
                ),
                "uncertainty_micros": 100_000,
            }
        )
        keys = task1_test_identity_keys()
        response_commitment = commit_private(
            keys.receipt.root_key,
            keys.receipt.key_id,
            "provider.response.assistant-turn.v1",
            canonical_bytes(turn),
        )
        receipt_service = production.action_memory.provider_response_receipts
        receipt = receipt_service._build_receipt(route, response_commitment, now)
        reservation = _valid_reservation(str(route.budget_reservation_id), str(route.attempt_id))
        reservation["request_id"] = str(route.request_id)
        provider_call = _valid_call(
            reservation, identifier=str(uuid4()), authorization_id=str(route.authorization_id)
        )
        provider_call.update(
            response_key=response_commitment.key_id,
            response_hmac=response_commitment.value_b64,
            outcome="succeeded",
            phase="finished",
            finished_at=utc_storage(now),
        )
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(RESERVATION_SQL, reservation)
            connection.exec_driver_sql(PROVIDER_CALL_SQL, provider_call)
        async with async_uow_factory() as uow:
            inserted = await uow.run_sync(
                lambda transaction: receipt_service._repository.insert_in_transaction(
                    transaction,
                    receipt,
                )
            )
            await uow.commit()
        assert inserted is True

        output = ValidatedAssistantOutput(
            turn=turn,
            route=route,
            response_receipt=VerifiedProviderResponseReceipt(receipt),
        )
        context = OutputContext(
            household_id=household_id,
            subject_id=subject_id,
            session_id=session_id,
            turn_id=turn_id,
        )
        staged_result = await production.action_memory.proposal_stager.stage(output, context)
        assert len(staged_result.action_proposal_ids) == 1

        proposal_id = staged_result.action_proposal_ids[0]
        async with async_uow_factory() as uow:
            staged = await production.action_memory.action_proposals.reload_validated_in_uow(
                uow,
                proposal_id,
            )
            auth = AuthContext(
                grant_id=uuid4(),
                subject_id=subject_id,
                binding=staged.validated.binding,
                assurance=AssuranceLevel.CONFIRMED,
                assurance_source="explicit_confirmation",
                consumed_at=now,
            )
            provider = production.action_memory.action_provider_registry.get(
                "timer.create"
            ).provider
            execution_receipt = await provider.execute_in_uow(
                uow,
                staged.validated,
                auth,
            )
            await uow.commit()

        timers = await production.timer_runtime.service.status(household_id, subject_id)
        assert len(timers) == 1
        assert timers[0].timer_id == staged.validated.draft.resource_id
        assert timers[0].duration_seconds == 60
        assert execution_receipt.proposal_id == proposal_id
        assert execution_receipt.action_name == "timer.create"
    finally:
        production.core_process_lease.release_after_shutdown()
        await async_uow_factory.aclose()


def test_guest_ptt_builder_has_closed_signature() -> None:
    parameters = inspect.signature(ProductionContainer.build_guest_ptt).parameters
    assert set(parameters) == {
        "reachy",
        "sqlcipher_uow_factory",
        "task1_identity_key_provider",
        "clock",
        "price_catalog",
        "budget_evidence",
        "provider_defaults_path",
    }
    assert all(
        parameter.kind is inspect.Parameter.KEYWORD_ONLY for parameter in parameters.values()
    )
    assert all(parameter.default is inspect.Parameter.empty for parameter in parameters.values())
    ordinary = inspect.signature(ProductionContainer.build).parameters
    assert ordinary["timer_prompt_player"].default is inspect.Parameter.empty


@pytest.mark.asyncio
@pytest.mark.parametrize("authority_kind", ("exact", "duck", "subclass"))
async def test_guest_ptt_builder_requires_exact_authority(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
    authority_kind: str,
) -> None:
    class DerivedAuthority(ReachyLivePttSafetyAuthority):
        pass

    authority = {
        "exact": ReachyLivePttSafetyAuthority,
        "duck": _ReachyStartupSafety,
        "subclass": DerivedAuthority,
    }[authority_kind]()
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    application_paths = _application_paths(tmp_path)
    production = None
    try:
        with installed_test_production_openai_runtime_identity(container_module, application_paths):
            kwargs = dict(
                reachy=authority,
                sqlcipher_uow_factory=factory,
                task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
                clock=clock,
                price_catalog=_price_catalog(),
                budget_evidence=_budget_evidence(clock),
                provider_defaults_path=_provider_defaults_path(tmp_path),
            )
            if authority_kind != "exact":
                with pytest.raises(TypeError):
                    ProductionContainer.build_guest_ptt(**kwargs)
                return
            production = ProductionContainer.build_guest_ptt(**kwargs)
        assert production.timer_runtime is None and production.timer_lifecycle is None
        assert production.task1_identity.uow_factory is factory
        assert production.startup_turn_recovery.process_lease is production.core_process_lease
        assert production.readiness_dependencies == (
            production.identity_lifecycle,
            production.budget_lifecycle,
        )
        assert production.action_memory.action_provider_registry.action_names() == (
            PRODUCTION_ACTION_PROVIDER_NAMES - {"timer.create", "timer.cancel"}
        )
        assert not any(
            getattr(probe, "component", None) == "scheduler"
            for probe in production.require_operational_views().health._probes
        )
    finally:
        if production is not None:
            await production.stop()
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("player", (None, object()), ids=("null", "wrong-object"))
async def test_production_build_fails_closed_before_timer_provider_without_prompt_player(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
    player,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    _ensure_timer_schema(async_uow_factory)
    try:
        application_paths = _application_paths(tmp_path)
        with (
            installed_test_production_openai_runtime_identity(
                container_module,
                application_paths,
            ),
            pytest.raises(TypeError, match="timer_prompt_player_required"),
        ):
            ProductionContainer.build(
                reachy=_ReachyStartupSafety(),
                sqlcipher_uow_factory=async_uow_factory,
                timer_prompt_player=player,
                task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
                clock=clock,
                price_catalog=_price_catalog(),
                budget_evidence=_budget_evidence(clock),
                provider_defaults_path=_provider_defaults_path(tmp_path),
            )
    finally:
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_build_fails_closed_before_registration_when_timer_prompt_missing(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    _ensure_timer_schema(async_uow_factory)
    try:
        application_paths = _application_paths(tmp_path)
        with (
            installed_test_production_openai_runtime_identity(
                container_module,
                application_paths,
            ),
            pytest.raises(ValueError, match="offline prompt asset unknown"),
        ):
            ProductionContainer.build(
                reachy=_ReachyStartupSafety(),
                sqlcipher_uow_factory=async_uow_factory,
                timer_prompt_player=_MissingTimerPromptPlayer(),
                task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
                clock=clock,
                price_catalog=_price_catalog(),
                budget_evidence=_budget_evidence(clock),
                provider_defaults_path=_provider_defaults_path(tmp_path),
            )
    finally:
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_starts_foundation_before_timer_and_stops_in_reverse(
    monkeypatch: pytest.MonkeyPatch,
    clock,
) -> None:
    events: list[str] = []
    lease = object()
    reconciler = object()

    class _StartupRecovery:
        def __init__(self, process_lease) -> None:
            self.process_lease = process_lease

    startup_turn_recovery = _StartupRecovery(lease)

    class _BudgetLifecycle:
        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
            self.reconciler = reconciler_
            self.startup_recovery = startup_turn_recovery_

        async def start(self) -> None:
            events.append("budget.start")

        async def stop(self) -> None:
            events.append("budget.stop")

        def require_ready(self) -> None:
            events.append("budget.ready")

    class _IdentityLifecycle:
        identity = object()

        async def start(self) -> None:
            events.append("identity.start")

        async def stop(self, *, close_factory: bool = True) -> None:
            events.append(f"identity.stop:{close_factory}")

        def require_ready(self) -> None:
            events.append("identity.ready")

    class _TimerLifecycle:
        runtime = object()

        async def start(self) -> None:
            events.append("timer.start")

        async def stop(self) -> None:
            events.append("timer.stop")

        def require_ready(self) -> None:
            events.append("timer.ready")

    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
    identity_lifecycle = _IdentityLifecycle()
    timer_lifecycle = _TimerLifecycle()

    async def offline_start(self) -> None:
        events.append("offline.start")

    async def offline_stop(self) -> None:
        events.append("offline.stop")

    monkeypatch.setattr(OfflineAsrStatusLifecycle, "start", offline_start)
    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
    production = ProductionContainer(
        core=SimpleNamespace(clock=clock),
        turn_coordinator=None,
        session_manager=None,
        core_process_lease=lease,
        budget_reconciler=reconciler,
        startup_turn_recovery=startup_turn_recovery,
        budget_lifecycle=budget_lifecycle,
        task1_identity=identity_lifecycle.identity,
        identity_lifecycle=identity_lifecycle,
        timer_runtime=timer_lifecycle.runtime,
        timer_lifecycle=timer_lifecycle,
    )

    assert production.readiness_dependencies == (
        identity_lifecycle,
        budget_lifecycle,
        timer_lifecycle,
    )

    await production.start()
    await production.stop()

    assert events == [
        "identity.start",
        "budget.start",
        "timer.start",
        "offline.start",
        "offline.stop",
        "timer.stop",
        "budget.stop",
        "identity.stop:True",
    ]


@pytest.mark.asyncio
async def test_production_container_cleans_up_when_offline_asr_start_fails(
    monkeypatch: pytest.MonkeyPatch,
    clock,
) -> None:
    events: list[str] = []
    lease = object()
    reconciler = object()

    class _StartupRecovery:
        def __init__(self, process_lease) -> None:
            self.process_lease = process_lease

    startup_turn_recovery = _StartupRecovery(lease)

    class _BudgetLifecycle:
        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
            self.reconciler = reconciler_
            self.startup_recovery = startup_turn_recovery_

        async def start(self) -> None:
            events.append("budget.start")

        async def stop(self) -> None:
            events.append("budget.stop")

        def require_ready(self) -> None:
            events.append("budget.ready")

    async def offline_start(self) -> None:
        events.append("offline.start")
        raise RuntimeError("offline_start_failed")

    async def offline_stop(self) -> None:
        events.append("offline.stop")

    monkeypatch.setattr(OfflineAsrStatusLifecycle, "start", offline_start)
    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
    production = ProductionContainer(
        core=SimpleNamespace(clock=clock),
        turn_coordinator=None,
        session_manager=None,
        core_process_lease=lease,
        budget_reconciler=reconciler,
        startup_turn_recovery=startup_turn_recovery,
        budget_lifecycle=budget_lifecycle,
    )

    with pytest.raises(RuntimeError, match="offline_start_failed"):
        await production.start()

    assert events == [
        "budget.start",
        "offline.start",
        "offline.stop",
        "budget.stop",
    ]


@pytest.mark.asyncio
async def test_concurrent_container_stops_drain_offline_probe_before_foundation(
    monkeypatch: pytest.MonkeyPatch,
    clock,
) -> None:
    entered = threading.Event()
    release = threading.Event()
    returned = threading.Event()
    lease = object()
    reconciler = object()

    class _StartupRecovery:
        def __init__(self, process_lease) -> None:
            self.process_lease = process_lease

    startup_turn_recovery = _StartupRecovery(lease)

    class _BudgetLifecycle:
        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
            self.reconciler = reconciler_
            self.startup_recovery = startup_turn_recovery_
            self.stop_calls = 0

        async def start(self) -> None:
            return None

        async def stop(self) -> None:
            assert returned.is_set(), "foundation stopped before offline probe drained"
            self.stop_calls += 1

        def require_ready(self) -> None:
            return None

    def inspect_readiness(self) -> bool:
        entered.set()
        assert release.wait(1.0), "synthetic offline probe was not released"
        returned.set()
        return True

    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", inspect_readiness)
    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
    production = ProductionContainer(
        core=SimpleNamespace(clock=clock),
        turn_coordinator=None,
        session_manager=None,
        core_process_lease=lease,
        budget_reconciler=reconciler,
        startup_turn_recovery=startup_turn_recovery,
        budget_lifecycle=budget_lifecycle,
    )
    production.offline_asr_lifecycle.bind(object.__new__(LocalAsrRecognizer))
    await production.start()
    async with asyncio.timeout(1.0):
        while not entered.is_set():
            await asyncio.sleep(0)

    first_stop = asyncio.create_task(production.stop())
    second_stop = asyncio.create_task(production.stop())
    await asyncio.sleep(0)
    assert not first_stop.done()
    assert not second_stop.done()
    assert budget_lifecycle.stop_calls == 0
    release.set()
    await asyncio.wait_for(asyncio.gather(first_stop, second_stop), timeout=1.0)
    assert returned.is_set()
    assert budget_lifecycle.stop_calls == 2
    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
        production.offline_asr_lifecycle.bind(None)


@pytest.mark.asyncio
async def test_container_stop_preserves_offline_cancellation_over_later_timer_failure(
    monkeypatch: pytest.MonkeyPatch,
    clock,
) -> None:
    lease = object()
    reconciler = object()

    class _StartupRecovery:
        def __init__(self, process_lease) -> None:
            self.process_lease = process_lease

    startup_turn_recovery = _StartupRecovery(lease)

    class _BudgetLifecycle:
        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
            self.reconciler = reconciler_
            self.startup_recovery = startup_turn_recovery_

        async def stop(self) -> None:
            return None

        def require_ready(self) -> None:
            return None

    class _TimerLifecycle:
        runtime = object()

        async def stop(self) -> None:
            raise RuntimeError("timer_stop_failed")

        def require_ready(self) -> None:
            return None

    async def offline_stop(self) -> None:
        raise asyncio.CancelledError

    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
    timer_lifecycle = _TimerLifecycle()
    production = ProductionContainer(
        core=SimpleNamespace(clock=clock),
        turn_coordinator=None,
        session_manager=None,
        core_process_lease=lease,
        budget_reconciler=reconciler,
        startup_turn_recovery=startup_turn_recovery,
        budget_lifecycle=budget_lifecycle,
        timer_runtime=timer_lifecycle.runtime,
        timer_lifecycle=timer_lifecycle,
    )

    with pytest.raises(asyncio.CancelledError):
        await production.stop()


@pytest.mark.asyncio
async def test_production_container_orders_privacy_after_foundation_and_before_timer(
    monkeypatch: pytest.MonkeyPatch,
    clock,
) -> None:
    events: list[str] = []
    lease = object()
    reconciler = object()

    class _StartupRecovery:
        def __init__(self, process_lease) -> None:
            self.process_lease = process_lease

    startup_turn_recovery = _StartupRecovery(lease)

    class _BudgetLifecycle:
        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
            self.reconciler = reconciler_
            self.startup_recovery = startup_turn_recovery_

        async def start(self) -> None:
            events.append("budget.start")

        async def stop(self) -> None:
            events.append("budget.stop")

        def require_ready(self) -> None:
            events.append("budget.ready")

    class _IdentityLifecycle:
        identity = object()

        async def start(self) -> None:
            events.append("identity.start")

        async def stop(self, *, close_factory: bool = True) -> None:
            events.append(f"identity.stop:{close_factory}")

        def require_ready(self) -> None:
            events.append("identity.ready")

    class _PrivacyLifecycle:
        async def start(self) -> None:
            events.append("privacy.start")

        async def stop(self) -> None:
            events.append("privacy.stop")

        def require_ready(self) -> None:
            events.append("privacy.ready")

    class _TimerLifecycle:
        runtime = object()

        async def start(self) -> None:
            events.append("timer.start")

        async def stop(self) -> None:
            events.append("timer.stop")

        def require_ready(self) -> None:
            events.append("timer.ready")

    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
    identity_lifecycle = _IdentityLifecycle()
    privacy_lifecycle = _PrivacyLifecycle()
    timer_lifecycle = _TimerLifecycle()
    privacy_runtime = PrivacyPostResponseProductionRuntime(
        authority=object(),
        finish_registry=object(),
        job_repository=object(),
        component_reconciler=object(),
        worker=object(),
        supervisor=object(),
        lifecycle=privacy_lifecycle,
    )

    async def offline_start(self) -> None:
        events.append("offline.start")

    async def offline_stop(self) -> None:
        events.append("offline.stop")

    monkeypatch.setattr(OfflineAsrStatusLifecycle, "start", offline_start)
    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
    production = ProductionContainer(
        core=SimpleNamespace(clock=clock),
        turn_coordinator=None,
        session_manager=None,
        core_process_lease=lease,
        budget_reconciler=reconciler,
        startup_turn_recovery=startup_turn_recovery,
        budget_lifecycle=budget_lifecycle,
        task1_identity=identity_lifecycle.identity,
        identity_lifecycle=identity_lifecycle,
        privacy_post_response=privacy_runtime,
        timer_runtime=timer_lifecycle.runtime,
        timer_lifecycle=timer_lifecycle,
    )

    assert production.readiness_dependencies == (
        identity_lifecycle,
        budget_lifecycle,
        privacy_lifecycle,
        timer_lifecycle,
    )

    await production.start()
    await production.stop()

    assert events == [
        "identity.start",
        "budget.start",
        "privacy.start",
        "timer.start",
        "offline.start",
        "offline.stop",
        "timer.stop",
        "privacy.stop",
        "budget.stop",
        "identity.stop:True",
    ]


@pytest.mark.asyncio
async def test_production_container_cleans_up_privacy_if_timer_start_fails(clock) -> None:
    events: list[str] = []
    lease = object()
    reconciler = object()

    class _StartupRecovery:
        def __init__(self, process_lease) -> None:
            self.process_lease = process_lease

    startup_turn_recovery = _StartupRecovery(lease)

    class _BudgetLifecycle:
        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
            self.reconciler = reconciler_
            self.startup_recovery = startup_turn_recovery_

        async def start(self) -> None:
            events.append("budget.start")

        async def stop(self) -> None:
            events.append("budget.stop")

        def require_ready(self) -> None:
            events.append("budget.ready")

    class _IdentityLifecycle:
        identity = object()

        async def start(self) -> None:
            events.append("identity.start")

        async def stop(self, *, close_factory: bool = True) -> None:
            events.append(f"identity.stop:{close_factory}")

        def require_ready(self) -> None:
            events.append("identity.ready")

    class _PrivacyLifecycle:
        async def start(self) -> None:
            events.append("privacy.start")

        async def stop(self) -> None:
            events.append("privacy.stop")

        def require_ready(self) -> None:
            events.append("privacy.ready")

    class _TimerLifecycle:
        runtime = object()

        async def start(self) -> None:
            events.append("timer.start")
            raise RuntimeError("timer_start_failed")

        async def stop(self) -> None:
            events.append("timer.stop")

        def require_ready(self) -> None:
            events.append("timer.ready")

    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
    identity_lifecycle = _IdentityLifecycle()
    privacy_lifecycle = _PrivacyLifecycle()
    timer_lifecycle = _TimerLifecycle()
    privacy_runtime = PrivacyPostResponseProductionRuntime(
        authority=object(),
        finish_registry=object(),
        job_repository=object(),
        component_reconciler=object(),
        worker=object(),
        supervisor=object(),
        lifecycle=privacy_lifecycle,
    )
    production = ProductionContainer(
        core=SimpleNamespace(clock=clock),
        turn_coordinator=None,
        session_manager=None,
        core_process_lease=lease,
        budget_reconciler=reconciler,
        startup_turn_recovery=startup_turn_recovery,
        budget_lifecycle=budget_lifecycle,
        task1_identity=identity_lifecycle.identity,
        identity_lifecycle=identity_lifecycle,
        privacy_post_response=privacy_runtime,
        timer_runtime=timer_lifecycle.runtime,
        timer_lifecycle=timer_lifecycle,
    )

    with pytest.raises(RuntimeError, match="timer_start_failed"):
        await production.start()

    assert events == [
        "identity.start",
        "budget.start",
        "privacy.start",
        "timer.start",
        "privacy.stop",
        "budget.stop",
        "identity.stop:False",
    ]


@pytest.mark.asyncio
async def test_production_container_cleans_up_foundation_if_timer_start_fails(clock) -> None:
    events: list[str] = []
    lease = object()
    reconciler = object()

    class _StartupRecovery:
        def __init__(self, process_lease) -> None:
            self.process_lease = process_lease

    startup_turn_recovery = _StartupRecovery(lease)

    class _BudgetLifecycle:
        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
            self.reconciler = reconciler_
            self.startup_recovery = startup_turn_recovery_

        async def start(self) -> None:
            events.append("budget.start")

        async def stop(self) -> None:
            events.append("budget.stop")

        def require_ready(self) -> None:
            events.append("budget.ready")

    class _IdentityLifecycle:
        identity = object()

        async def start(self) -> None:
            events.append("identity.start")

        async def stop(self, *, close_factory: bool = True) -> None:
            events.append(f"identity.stop:{close_factory}")

        def require_ready(self) -> None:
            events.append("identity.ready")

    class _TimerLifecycle:
        runtime = object()

        async def start(self) -> None:
            events.append("timer.start")
            raise RuntimeError("timer_start_failed")

        async def stop(self) -> None:
            events.append("timer.stop")

        def require_ready(self) -> None:
            events.append("timer.ready")

    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
    identity_lifecycle = _IdentityLifecycle()
    timer_lifecycle = _TimerLifecycle()
    production = ProductionContainer(
        core=SimpleNamespace(clock=clock),
        turn_coordinator=None,
        session_manager=None,
        core_process_lease=lease,
        budget_reconciler=reconciler,
        startup_turn_recovery=startup_turn_recovery,
        budget_lifecycle=budget_lifecycle,
        task1_identity=identity_lifecycle.identity,
        identity_lifecycle=identity_lifecycle,
        timer_runtime=timer_lifecycle.runtime,
        timer_lifecycle=timer_lifecycle,
    )

    with pytest.raises(RuntimeError, match="timer_start_failed"):
        await production.start()

    assert events == [
        "identity.start",
        "budget.start",
        "timer.start",
        "budget.stop",
        "identity.stop:False",
    ]


@pytest.mark.asyncio
async def test_production_authentication_port_does_not_expose_credential_provisioning(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    try:
        assert production.task1_identity is not None
        auth = production.task1_identity.identity_services.authentication
        assert not hasattr(auth, "provision_credential")
    finally:
        production.core_process_lease.release_after_shutdown()
        if production.task1_identity is not None and production.task1_identity.uow_factory is not (
            async_uow_factory
        ):
            await production.task1_identity.uow_factory.aclose()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_wires_search_revocation_outbox_registry_and_worker(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    reachy = _ReachyStartupSafety()
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
        reachy=reachy,
    )
    started = False
    try:
        assert production.task1_identity is not None
        assert type(production.task1_identity.search_route_revocation_outbox) is (
            SearchRouteRevocationOutbox
        )
        assert type(production.task1_identity.search_active_tasks) is SearchActiveTaskRegistry
        assert type(production.task1_identity.search_route_revocation_worker) is (
            SearchRouteRevocationWorker
        )
        subject_id = UUID("00000000-0000-4000-8000-000000000741")
        event_id = UUID("00000000-0000-4000-8000-000000000742")
        active = _SearchActiveTasks(subject_id)
        production.task1_identity.search_active_tasks.register("fixture", active)
        async with async_uow_factory() as uow:
            await production.task1_identity.search_route_revocation_outbox.enqueue_in_uow(
                uow,
                event_id=event_id,
                subject_id=subject_id,
                purpose="web_search",
                revoked_route_authorization_ids=(),
                now=clock.now(),
            )
            await uow.commit()
        assert await production.task1_identity.search_route_revocation_outbox.pending_count() == 1

        await production.start()
        started = True

        production.identity_lifecycle.require_ready()
        assert active.cancelled == [subject_id]
        assert await production.task1_identity.search_route_revocation_outbox.pending_count() == 0
        assert production.task1_identity.search_route_revocation_worker.completed_event_ids == (
            event_id,
        )
        assert async_uow_factory.failed_commit_signal_count("search_route_revocation") == 0
    finally:
        if started:
            await production.stop()
        else:
            production.core_process_lease.release_after_shutdown()
        if production.task1_identity is not None and production.task1_identity.uow_factory is not (
            async_uow_factory
        ):
            await production.task1_identity.uow_factory.aclose()
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_production_container_installs_action_and_memory_authority_handlers(
    migrated_sqlcipher_engine,
    clock,
    tmp_path: Path,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    production = _build_production_container(
        tmp_path=tmp_path,
        async_uow_factory=async_uow_factory,
        clock=clock,
    )
    try:
        assert production.task1_identity is not None
        transactional_handlers = production.task1_identity.transactional_subject_revocation_handlers
        assert (
            type(transactional_handlers["action_authorities"])
            is ActionAuthoritySubjectRevocationHandler
        )
        assert (
            type(transactional_handlers["memory_authorities"])
            is MemorySubjectAuthorityRevocationHandler
        )
        post_commit_handlers = production.task1_identity.post_commit_revocation_handlers
        action_handler = post_commit_handlers["action_authorities"]
        assert type(action_handler) is ActionAuthorityRevocationHandler
        assert type(post_commit_handlers["memory_authorities"]) is MemoryAuthorityRevocationHandler
    finally:
        production.core_process_lease.release_after_shutdown()
        if production.task1_identity is not None and production.task1_identity.uow_factory is not (
            async_uow_factory
        ):
            await production.task1_identity.uow_factory.aclose()
        await async_uow_factory.aclose()
