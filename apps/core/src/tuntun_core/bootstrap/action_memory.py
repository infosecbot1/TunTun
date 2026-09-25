from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.actions import ActionReceipt, ValidatedActionProposal
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment, canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.keychain.provider import SecretProvider
from tuntun_core.adapters.sqlcipher.action_claim_repositories import (
    action_claim_repository_facades,
)
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.action_repositories import (
    action_receipt_repository_facades,
    action_repository_facades,
)
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.child_memory_decisions import SqlChildMemoryDecisionService
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    SqlBackupRecipientRepository,
    SqlBackupRestoreSwitcher,
    SqlCipherBackupContentIndexer,
    SqlDatabaseMaintenance,
    SqlManagedBackupCatalog,
    SqlMemoryExportProjector,
    SqlOneTimeActionResultStore,
    SqlProfileDataDestroyer,
    SqlProfileDeletionJobRepository,
    SqlProfileDeletionSourceIntegrity,
    SqlProfileExportSource,
    SqlProfileSessionRevocations,
    action_result_repository_facades,
)
from tuntun_core.adapters.sqlcipher.local_memory import (
    ChildMemoryConsentVerifierPort,
    LocalMemoryProposalService,
    LocalMemoryQueryService,
)
from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.bootstrap.local_presence import build_local_presence_service
from tuntun_core.services.actions.approval_closures import ApprovalClosureHistory
from tuntun_core.services.actions.approval_evidence import ApprovalEvidenceCommitments
from tuntun_core.services.actions.approval_history import AcceptedActionApprovalHistory
from tuntun_core.services.actions.claim_audit import ActionClaimAuditMapper
from tuntun_core.services.actions.claims import (
    ActionExecutionClaimAuthenticator,
    ActionExecutionClaimAuthorityService,
)
from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
from tuntun_core.services.actions.executor import ActionExecutor, ActionMutationCoordinator
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
    ActionResourceScopeBuilder,
)
from tuntun_core.services.actions.policy_requests import ActionPolicyRequestFactory
from tuntun_core.services.actions.proposals import (
    ActionProposalService,
    ActionProposalUnitOfWorkFactory,
    StagedActionProposal,
)
from tuntun_core.services.actions.provenance import (
    ActionProposalProvenance,
)
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.actions.providers.identity import IdentityLocalActionProvider
from tuntun_core.services.actions.providers.memory import MemoryLocalActionProvider
from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort
from tuntun_core.services.actions.receipt_audit import ActionReceiptAuditMapper
from tuntun_core.services.actions.receipts import ActionReceiptAuthenticator, ActionReceiptValidator
from tuntun_core.services.actions.source_receipts import AuditActionSourceReceiptService
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.local_presence import (
    AsyncMacOSLocalConsoleInspector,
    LocalPresenceService,
)
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.data_lifecycle.backup import (
    BackupExternalActionProvider,
    BackupLifecycleActionCommandMapper,
    BackupLocalPresenceVerifier,
    BackupOperationsPort,
    BackupService,
    BackupSwitcherPort,
    PostDeletionBackupArchiveCreator,
    SecretProviderBackupKeyProvider,
    SecretProviderProfileExportIdentityProvider,
    SecretProviderProfileExportKeyProvider,
)
from tuntun_core.services.data_lifecycle.deletion import (
    ManagedBackupCatalogPort,
    ProfileDeletionService,
)
from tuntun_core.services.data_lifecycle.export import (
    LifecycleActionCommandMapper,
    LifecycleExternalActionProvider,
    MemoryExportService,
    ProfileExportArchiveVerifierPort,
    ProfileExportArchiveWriterPort,
    ProfileExportService,
    ProfileExportTtbkVerifier,
    ProfileExportTtbkWriter,
)
from tuntun_core.services.identity.runtime import (
    PrivateCommitmentService,
    Task1IdentityKeyBundle,
    Task1IdentityMutationServices,
)
from tuntun_core.services.identity.subject_revocation import SubjectAuthorityRevocationCascade
from tuntun_core.services.memory.approval_history import ActionBackedMemoryApprovalHistory
from tuntun_core.services.memory.child_authority import MemoryChildAuthorityCommitments
from tuntun_core.services.memory.direct_approval_history import DirectMemoryApprovalHistory
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.proposal_staging import (
    AssistantProposalMapperFactoryPort,
    AssistantProposalStager,
    CurrentTurnProposalMapperFactory,
    ProposalStagingPort,
    ProviderResponseReceiptVerifierPort,
)
from tuntun_core.services.providers.response_receipts import (
    ProviderResponseReceiptRepository,
    ProviderResponseReceiptService,
)
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory
from tuntun_core.services.transactions.installation_mutation_scope import (
    InstallationOwnedMutationScope,
)

_ACTION_PROPOSAL_AUDIT_PURPOSE = "action.proposal.audit.v1"
_ACTION_RECEIPT_AUDIT_PURPOSE = "action.receipt.audit.v1"
_ACTOR_PSEUDONYM_PURPOSE = "audit.actor.subject"
_PROVIDER_NAME = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$", re.ASCII)


class UuidFactory:
    def uuid4(self) -> UUID:
        return uuid4()


class ActionActorPseudonymService:
    def __init__(self, commitments: PrivateCommitmentService) -> None:
        self._commitments = commitments

    def for_subject(self, household_id: UUID, subject_id: UUID | None) -> str:
        if type(household_id) is not UUID or (
            subject_id is not None and type(subject_id) is not UUID
        ):
            raise TypeError("action actor pseudonym scope requires exact UUID values")
        if subject_id is None:
            return "actor:guest"
        payload = rfc8785.dumps(
            cast(
                Rfc8785Value,
                {
                    "actor_subject_id": str(subject_id),
                    "household_id": str(household_id),
                },
            )
        )
        commitment = self._commitments.commit_private(_ACTOR_PSEUDONYM_PURPOSE, payload)
        return f"actor:pseudonym:v1:{commitment.value_b64}"


class ActionReceiptCommitmentService:
    def __init__(self, commitments: PrivateCommitmentService) -> None:
        self._commitments = commitments

    def commit_private(self, purpose: str, payload: bytes) -> Commitment:
        return self._commitments.commit_private(purpose, payload)

    def action_receipt(self, receipt: ActionReceipt) -> Commitment:
        if type(receipt) is not ActionReceipt:
            raise PermissionError("action_receipt_audit_binding_mismatch")
        return self._commitments.commit_private(
            _ACTION_RECEIPT_AUDIT_PURPOSE,
            canonical_bytes(receipt),
        )


class ActionProposalAuditMapper:
    def __init__(
        self,
        ids: UuidFactory,
        pseudonyms: ActionActorPseudonymService,
        commitments: ActionReceiptCommitmentService,
    ) -> None:
        self._ids = ids
        self._pseudonyms = pseudonyms
        self._commitments = commitments

    def staged(self, proposal: StagedActionProposal) -> AuditDraft:
        if type(proposal) is not StagedActionProposal:
            raise PermissionError("action_proposal_audit_binding_mismatch")
        binding = proposal.validated.binding
        return AuditDraft(
            event_id=self._ids.uuid4(),
            occurred_at=proposal.created_at,
            actor_pseudonym=self._pseudonyms.for_subject(
                binding.household_id,
                binding.subject_id,
            ),
            action_code=binding.action_name,
            outcome="staged",
            reason_code=f"{proposal.origin}_action_proposal_staged",
            correlation_id=proposal.proposal_id,
            payload_commitment=self._commitments.commit_private(
                _ACTION_PROPOSAL_AUDIT_PURPOSE,
                canonical_mapping_bytes(
                    {
                        "action_name": binding.action_name,
                        "origin": proposal.origin,
                        "proposal_id": str(proposal.proposal_id),
                        "provenance_receipt_id": str(proposal.provenance_receipt_id),
                        "resource_scope": proposal.validated.resource_scope,
                        "uncertainty_micros": proposal.validated.draft.uncertainty_micros,
                    }
                ),
            ),
        )


class ProductionActionReceiptFactory(ActionReceiptFactoryPort):
    def __init__(self, ids: UuidFactory, clock: ClockPort) -> None:
        self._ids = ids
        self._clock = clock

    def executed(
        self,
        proposal: ValidatedActionProposal,
        *,
        provider_name: str,
    ) -> ActionReceipt:
        if type(proposal) is not ValidatedActionProposal:
            raise PermissionError("action_receipt_factory_binding_mismatch")
        if type(provider_name) is not str or _PROVIDER_NAME.fullmatch(provider_name) is None:
            raise ValueError("action receipt provider name is invalid")
        binding = proposal.binding
        return ActionReceipt(
            receipt_id=self._ids.uuid4(),
            proposal_id=proposal.draft.proposal_id,
            household_id=binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code=f"{provider_name}.executed",
            occurred_at=_require_utc_now(self._clock.now()),
        )


@dataclass(frozen=True, slots=True)
class ActionEvidenceRuntime:
    authentication: LocalAuthenticationService
    policy_registry: ActionRegistry
    ids: UuidFactory
    audit_commitments: PrivateCommitmentService
    action_parameter_commitments: PrivateCommitmentService
    approval_commitments: ApprovalEvidenceCommitments
    approval_evidence: ApprovalEvidenceRepository
    pseudonyms: ActionActorPseudonymService
    action_commitments: ActionReceiptCommitmentService
    action_audit: AsyncAuditLedger
    binding_verifier: ActionBindingVerifier
    parameter_verifier: ActionParameterBindingVerifier
    receipt_validator: ActionReceiptValidator
    provider_response_receipts: ProviderResponseReceiptService
    action_provenance: ActionProposalProvenance
    local_action_sources: AuditActionSourceReceiptService
    action_proposals: ActionProposalService
    action_receipts: ProductionActionReceiptFactory


@dataclass(frozen=True, slots=True)
class ActionMemoryRuntime:
    action_provider_registry: ActionProviderRegistry
    action_receipts: ProductionActionReceiptFactory
    action_results: SqlOneTimeActionResultStore
    action_provenance: ActionProposalProvenance
    local_action_sources: AuditActionSourceReceiptService
    action_proposals: ActionProposalService
    action_parameter_commitments: PrivateCommitmentService
    action_policy_requests: ActionPolicyRequestFactory
    action_mutations: ActionMutationCoordinator
    memory_proposals: LocalMemoryProposalService
    memory_queries: LocalMemoryQueryService
    child_memory_consents: ChildMemoryConsentVerifierPort
    provider_response_receipts: ProviderResponseReceiptService
    proposal_stager: AssistantProposalStager


def install_lifecycle_external_action_provider(
    registry: ActionProviderRegistry,
    provider: LifecycleExternalActionProvider,
) -> LifecycleExternalActionProvider:
    if type(registry) is not ActionProviderRegistry:
        raise TypeError("lifecycle action provider registry must be exact")
    if type(provider) is not LifecycleExternalActionProvider:
        raise TypeError("lifecycle external action provider must be exact")
    registry.register_external(provider, replay_policy="idempotent_resume")
    return provider


def require_lifecycle_external_action_provider_ready(
    registry: ActionProviderRegistry,
) -> None:
    if type(registry) is not ActionProviderRegistry:
        raise TypeError("lifecycle action provider registry must be exact")
    for action_name in LifecycleExternalActionProvider.action_names:
        try:
            registration = registry.get(action_name)
        except PermissionError as error:
            raise RuntimeError("lifecycle_external_provider_required") from error
        if (
            registration.effect_kind != "external_post_commit"
            or registration.replay_policy != "idempotent_resume"
            or registration.provider_name != LifecycleExternalActionProvider.provider_name
            or registration.provider is None
        ):
            raise RuntimeError("lifecycle_external_provider_required")


def install_backup_external_action_provider(
    registry: ActionProviderRegistry,
    provider: BackupExternalActionProvider,
) -> BackupExternalActionProvider:
    if type(registry) is not ActionProviderRegistry:
        raise TypeError("backup action provider registry must be exact")
    if type(provider) is not BackupExternalActionProvider:
        raise TypeError("backup external action provider must be exact")
    registry.register_external(provider, replay_policy="idempotent_resume")
    return provider


def require_backup_external_action_provider_ready(
    registry: ActionProviderRegistry,
) -> None:
    if type(registry) is not ActionProviderRegistry:
        raise TypeError("backup action provider registry must be exact")
    for action_name in BackupExternalActionProvider.action_names:
        try:
            registration = registry.get(action_name)
        except PermissionError as error:
            raise RuntimeError("backup_external_provider_required") from error
        if (
            registration.effect_kind != "external_post_commit"
            or registration.replay_policy != "idempotent_resume"
            or registration.provider_name != BackupExternalActionProvider.provider_name
            or registration.provider is None
        ):
            raise RuntimeError("backup_external_provider_required")


def _build_local_presence_service(
    *,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
) -> LocalPresenceService:
    return build_local_presence_service(
        async_uow_factory=async_uow_factory,
        clock=clock,
        keys=keys,
        audit=AsyncAuditLedger(
            AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)
        ),
    )


def _backup_local_presence_receipt_source(
    local_presence: LocalPresenceService,
) -> Any:
    console = AsyncMacOSLocalConsoleInspector()

    async def issue(
        proposal: ValidatedActionProposal,
        auth: Any,
    ) -> object:
        if proposal.binding != auth.binding:
            raise PermissionError("backup_owner_presence_receipt_mismatch")
        observation = await console.observe()
        return await local_presence.issue(observation, auth.binding)

    return issue


def build_backup_external_action_provider(
    keys: Task1IdentityKeyBundle,
    *,
    receipts: ProductionActionReceiptFactory,
    destination_root: Path,
    database_path: Path | None = None,
    async_uow_factory: AsyncUnitOfWorkFactory | None = None,
    clock: ClockPort | None = None,
    secret_provider: SecretProvider | None = None,
    switcher: BackupSwitcherPort | None = None,
    backups: BackupOperationsPort | None = None,
) -> BackupExternalActionProvider:
    if (
        type(keys) is not Task1IdentityKeyBundle
        or type(receipts) is not ProductionActionReceiptFactory
    ):
        raise TypeError("backup provider production composition incomplete")
    if not isinstance(destination_root, Path) or not destination_root.is_absolute():
        raise TypeError("backup destination root must be an absolute path")

    def destination_resolver(backup_id: UUID) -> Path:
        if type(backup_id) is not UUID:
            raise TypeError("backup destination id must be exact UUID")
        return destination_root / f"{backup_id}.ttbk"

    if backups is None:
        if (
            type(async_uow_factory) is not AsyncUnitOfWorkFactory
            or clock is None
            or secret_provider is None
        ):
            raise TypeError("backup provider production composition incomplete")
        if switcher is None:
            if not isinstance(database_path, Path) or not database_path.is_absolute():
                raise TypeError("backup restore database path must be absolute")
            switcher = SqlBackupRestoreSwitcher(async_uow_factory, database_path=database_path)
        local_presence = _build_local_presence_service(
            async_uow_factory=async_uow_factory,
            clock=clock,
            keys=keys,
        )
        backups = BackupService(
            database=SqlDatabaseMaintenance(
                async_uow_factory,
                snapshot_root=destination_root / ".online-snapshots",
            ),
            keys=SecretProviderBackupKeyProvider(secret_provider, keys),
            recipients=SqlBackupRecipientRepository(async_uow_factory, clock=clock.now),
            catalog=SqlManagedBackupCatalog(async_uow_factory, clock=clock.now),
            presence=BackupLocalPresenceVerifier(
                local_presence=local_presence,
                clock=clock.now,
            ),
            binding_verifier=ActionBindingVerifier(),
            parameter_verifier=ActionParameterBindingVerifier(
                keys.action_parameters.root_key,
                key_id=keys.action_parameters.key_id,
            ),
            switcher=switcher,
            content_indexer=SqlCipherBackupContentIndexer(),
            quarantine_dir=destination_root / ".restore-quarantine",
        )
        presence_receipt_source = _backup_local_presence_receipt_source(local_presence)
    else:
        presence_receipt_source = None

    return BackupExternalActionProvider(
        backups=backups,
        command_mapper=BackupLifecycleActionCommandMapper(
            destination_resolver=destination_resolver
        ),
        receipts=receipts,
        presence_receipt_source=presence_receipt_source,
    )


class _NoProfileExportRecoveryRecipients:
    async def active_recipients(self) -> tuple[Any, ...]:
        return ()


def build_sqlcipher_lifecycle_external_action_provider(
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    *,
    receipts: ProductionActionReceiptFactory,
    budget_guard: BudgetGuard,
    action_results: SqlOneTimeActionResultStore,
    memory_queries: LocalMemoryQueryService,
    subject_revocations: SubjectAuthorityRevocationCascade,
    destination_root: Path | None = None,
    secret_provider: SecretProvider | None = None,
    backups: ManagedBackupCatalogPort | None = None,
    profile_export_verifier: ProfileExportArchiveVerifierPort | None = None,
    profile_export_writer: ProfileExportArchiveWriterPort | None = None,
    privacy_authority: Any | None = None,
) -> LifecycleExternalActionProvider:
    if type(async_uow_factory) is not AsyncUnitOfWorkFactory:
        raise TypeError("lifecycle provider requires exact SQLCipher unit-of-work factory")
    if (
        type(keys) is not Task1IdentityKeyBundle
        or type(receipts) is not ProductionActionReceiptFactory
        or type(action_results) is not SqlOneTimeActionResultStore
        or type(memory_queries) is not LocalMemoryQueryService
        or type(subject_revocations) is not SubjectAuthorityRevocationCascade
    ):
        raise TypeError("lifecycle provider production composition incomplete")
    binding_verifier = ActionBindingVerifier()
    parameter_verifier = ActionParameterBindingVerifier(
        keys.action_parameters.root_key,
        key_id=keys.action_parameters.key_id,
    )
    memory_exports = MemoryExportService(
        projector=SqlMemoryExportProjector(memory_queries),
        binding_verifier=binding_verifier,
        parameter_verifier=parameter_verifier,
        clock=clock,
    )
    if profile_export_writer is None:
        if secret_provider is None:
            raise TypeError("lifecycle provider profile export composition incomplete")
        profile_export_writer = ProfileExportTtbkWriter(
            keys=SecretProviderProfileExportKeyProvider(secret_provider),
            recipients=_NoProfileExportRecoveryRecipients(),
        )
    if profile_export_verifier is None:
        if secret_provider is None:
            raise TypeError("lifecycle provider profile export verifier composition incomplete")
        profile_export_verifier = ProfileExportTtbkVerifier(
            SecretProviderProfileExportIdentityProvider(secret_provider)
        )
    profile_exports = ProfileExportService(
        profiles=SqlProfileExportSource(
            async_uow_factory,
            ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
            memory_queries=memory_queries,
            clock=clock,
        ),
        archive_writer=profile_export_writer,
        archive_verifier=profile_export_verifier,
        binding_verifier=binding_verifier,
        parameter_verifier=parameter_verifier,
        clock=clock,
    )
    backup_catalog: ManagedBackupCatalogPort
    if backups is None:
        if destination_root is None or secret_provider is None:
            raise TypeError("lifecycle provider backup reconciliation composition incomplete")
        if not isinstance(destination_root, Path) or not destination_root.is_absolute():
            raise TypeError("lifecycle provider backup destination root must be absolute")
        sql_backup_catalog = SqlManagedBackupCatalog(async_uow_factory, clock=clock.now)

        def post_deletion_destination(backup_id: UUID) -> Path:
            return destination_root / f"{backup_id}.ttbk"

        post_deletion_backups = PostDeletionBackupArchiveCreator(
            database=SqlDatabaseMaintenance(
                async_uow_factory,
                snapshot_root=destination_root / ".online-snapshots",
            ),
            keys=SecretProviderBackupKeyProvider(secret_provider, keys),
            catalog=sql_backup_catalog,
            destination_resolver=post_deletion_destination,
            content_indexer=SqlCipherBackupContentIndexer(),
            quarantine_dir=destination_root / ".post-deletion-quarantine",
        )
        backup_catalog = sql_backup_catalog
    else:
        backup_catalog = backups
        post_deletion_backups = None

    profile_closure_commitments = ApprovalEvidenceCommitments(
        PrivateCommitmentService(keys.action_parameters)
    )
    profile_deletions = ProfileDeletionService(
        source_integrity=SqlProfileDeletionSourceIntegrity(async_uow_factory),
        sessions=SqlProfileSessionRevocations(async_uow_factory, clock),
        profile_data=SqlProfileDataDestroyer(
            async_uow_factory,
            clock,
            budget_guard=budget_guard,
            closures=ApprovalClosureHistory(
                evidence=ApprovalEvidenceRepository(commitments=profile_closure_commitments),
                commitments=profile_closure_commitments,
            ),
            subject_revocations=subject_revocations,
        ),
        deletion_jobs=SqlProfileDeletionJobRepository(async_uow_factory, clock),
        backups=backup_catalog,
        database=SqlDatabaseMaintenance(async_uow_factory),
        binding_verifier=binding_verifier,
        parameter_verifier=parameter_verifier,
        post_deletion_backups=post_deletion_backups,
        action_results=action_results,
        privacy_authority=privacy_authority,
    )
    return LifecycleExternalActionProvider(
        memory_exports=memory_exports,
        profile_exports=profile_exports,
        profile_deletions=profile_deletions,
        command_mapper=LifecycleActionCommandMapper(parameter_verifier),
        receipts=receipts,
        privacy_authority=privacy_authority,
    )


def build_sqlcipher_action_evidence_authentication(
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
) -> LocalAuthenticationService:
    """Compose real local authentication without an identity mutation runtime."""
    return LocalAuthenticationService(
        cast(IdentityUnitOfWorkFactory, async_uow_factory),
        clock,
        ActionBindingVerifier(),
        ActionParameterBindingVerifier(
            keys.action_parameters.root_key,
            key_id=keys.action_parameters.key_id,
        ),
        secret_root=keys.receipt.root_key,
        secret_key_id=keys.receipt.key_id,
        binding_root=keys.action_parameters.root_key,
        binding_key_id=keys.action_parameters.key_id,
    )


def build_sqlcipher_action_evidence_runtime(
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    *,
    authentication: LocalAuthenticationService,
    budget_evidence: BudgetEvidenceService,
) -> ActionEvidenceRuntime:
    """Compose authenticated action evidence, without family/memory execution."""
    authentication.require_uow_factory(async_uow_factory)
    policy_registry = ActionRegistry.default()
    ids = UuidFactory()
    audit_commitments = PrivateCommitmentService(keys.audit_payload)
    action_parameter_commitments = PrivateCommitmentService(keys.action_parameters)
    approval_commitments = ApprovalEvidenceCommitments(action_parameter_commitments)
    approval_evidence = ApprovalEvidenceRepository(commitments=approval_commitments)
    pseudonyms = ActionActorPseudonymService(audit_commitments)
    action_commitments = ActionReceiptCommitmentService(audit_commitments)
    action_audit = AsyncAuditLedger(
        AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)
    )
    binding_verifier = ActionBindingVerifier()
    parameter_verifier = ActionParameterBindingVerifier(
        keys.action_parameters.root_key,
        key_id=keys.action_parameters.key_id,
    )
    receipt_validator = ActionReceiptValidator()
    provider_response_receipts = ProviderResponseReceiptService(
        uow_factory=async_uow_factory,
        repository=ProviderResponseReceiptRepository(async_uow_factory),
        commitment_root=keys.receipt.root_key,
        key_id=keys.receipt.key_id,
        clock=clock,
        audit=cast(Any, action_audit),
        usage_evidence=budget_evidence,
        assistant_turn_adapter=AssistantTurn,
    )
    action_provenance = ActionProposalProvenance(
        keys.audit_payload.root_key,
        key_id=keys.audit_payload.key_id,
    )
    local_sources = AuditActionSourceReceiptService(
        chain_key_id=keys.audit_chain.key_id,
        chain_root=keys.audit_chain.root_key,
        payload_key_id=keys.audit_payload.key_id,
        payload_root=keys.audit_payload.root_key,
        clock=clock,
    )
    action_proposals = ActionProposalService(
        approval_evidence=approval_evidence,
        approval_commitments=approval_commitments,
        validator=ActionValidator(policy_registry, ActionResourceScopeBuilder(), clock),
        provenance=action_provenance,
        source_evidence=ActionSourceEvidenceService(
            provider_response_receipts,
            local_sources,
        ),
        crypto=ActionProposalCrypto(
            keys.action_parameters.root_key,
            source_key_id=keys.action_parameters.key_id,
        ),
        binding_verifier=binding_verifier,
        uow_factory=cast(ActionProposalUnitOfWorkFactory, async_uow_factory),
        audit=cast(Any, action_audit),
        audit_mapper=ActionProposalAuditMapper(ids, pseudonyms, action_commitments),
        clock=clock,
    )
    async_uow_factory.register_repository_facades(action_repository_facades())
    action_receipts = ProductionActionReceiptFactory(ids, clock)
    async_uow_factory.register_repository_facades(
        action_receipt_repository_facades(
            ActionReceiptAuthenticator(keys.receipt.root_key, key_id=keys.receipt.key_id)
        )
    )
    async_uow_factory.register_repository_facades(
        action_claim_repository_facades(
            ActionExecutionClaimAuthenticator(keys.receipt.root_key, key_id=keys.receipt.key_id),
            ActionExecutionClaimAuthorityService(
                proposals=action_proposals,
                authentication=cast(Any, authentication),
                binding_verifier=binding_verifier,
                receipt_validator=receipt_validator,
            ),
        )
    )
    return ActionEvidenceRuntime(
        authentication=authentication,
        policy_registry=policy_registry,
        ids=ids,
        audit_commitments=audit_commitments,
        action_parameter_commitments=action_parameter_commitments,
        approval_commitments=approval_commitments,
        approval_evidence=approval_evidence,
        pseudonyms=pseudonyms,
        action_commitments=action_commitments,
        action_audit=action_audit,
        binding_verifier=binding_verifier,
        parameter_verifier=parameter_verifier,
        receipt_validator=receipt_validator,
        provider_response_receipts=provider_response_receipts,
        action_provenance=action_provenance,
        local_action_sources=local_sources,
        action_proposals=action_proposals,
        action_receipts=action_receipts,
    )


def build_sqlcipher_action_memory_runtime(
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    *,
    identity_services: Task1IdentityMutationServices,
    budget_evidence: BudgetEvidenceService,
    privacy_authority: Any | None = None,
) -> ActionMemoryRuntime:
    mutation_scope = identity_services.enrollment_mutations.mutation_scope
    if type(mutation_scope) is not InstallationOwnedMutationScope:
        raise TypeError("action_memory_installation_mutation_scope_required")
    mutation_scope.require_uow_factory(async_uow_factory)
    evidence = build_sqlcipher_action_evidence_runtime(
        async_uow_factory,
        clock,
        keys,
        authentication=cast(LocalAuthenticationService, identity_services.authentication),
        budget_evidence=budget_evidence,
    )
    policy_registry = evidence.policy_registry
    ids = evidence.ids
    audit_commitments = evidence.audit_commitments
    action_parameter_commitments = evidence.action_parameter_commitments
    approval_commitments = evidence.approval_commitments
    approval_evidence = evidence.approval_evidence
    pseudonyms = evidence.pseudonyms
    action_commitments = evidence.action_commitments
    action_audit = evidence.action_audit
    binding_verifier = evidence.binding_verifier
    parameter_verifier = evidence.parameter_verifier
    receipt_validator = evidence.receipt_validator
    provider_response_receipts = evidence.provider_response_receipts
    action_provenance = evidence.action_provenance
    local_sources = evidence.local_action_sources
    action_proposals = evidence.action_proposals
    action_receipts = evidence.action_receipts
    action_provider_registry = ActionProviderRegistry()
    action_policy_requests = ActionPolicyRequestFactory(policy_registry, binding_verifier)
    action_results = SqlOneTimeActionResultStore(
        async_uow_factory,
        clock=clock,
        privacy_authority=privacy_authority,
    )
    async_uow_factory.register_repository_facades(action_result_repository_facades(action_results))
    action_executor = ActionExecutor(
        policy=cast(Any, identity_services.policy),
        policy_requests=action_policy_requests,
        providers=action_provider_registry,
        receipt_validator=receipt_validator,
        clock=clock,
    )
    action_mutations = ActionMutationCoordinator(
        history=AcceptedActionApprovalHistory(
            evidence=approval_evidence, commitments=approval_commitments
        ),
        proposals=cast(Any, action_proposals),
        authentication=cast(Any, identity_services.authentication),
        executor=action_executor,
        receipt_audits=ActionReceiptAuditMapper(ids, pseudonyms, action_commitments),
        claim_audits=ActionClaimAuditMapper(ids, pseudonyms, action_commitments),
        audit=cast(Any, action_audit),
        mutation_scope=cast(Any, mutation_scope),
    )
    memory_repository = SqlMemoryRepository(async_uow_factory, clock)
    memory_proposals = LocalMemoryProposalService(
        async_uow_factory,
        memory_repository,
        clock,
        approval_evidence=approval_evidence,
        approval_commitments=approval_commitments,
        authentication=cast(LocalAuthenticationService, identity_services.authentication),
        direct_history=DirectMemoryApprovalHistory(
            evidence=approval_evidence,
            commitments=approval_commitments,
        ),
        decision_parameter_verifier=parameter_verifier,
        child_memory_consents=identity_services.consents,
        child_authority_commitments=MemoryChildAuthorityCommitments(action_parameter_commitments),
        child_decisions=SqlChildMemoryDecisionService(
            authentication=cast(LocalAuthenticationService, identity_services.authentication),
            proposals=action_proposals,
            consents=identity_services.consents,
            commitments=MemoryChildAuthorityCommitments(action_parameter_commitments),
            history=ActionBackedMemoryApprovalHistory(
                evidence=approval_evidence,
                commitments=approval_commitments,
            ),
            parameters=parameter_verifier,
            clock=clock,
            audit=action_audit,
            audit_commitments=audit_commitments,
            pseudonyms=pseudonyms,
        ),
    )
    action_provider_registry.register_local(
        IdentityLocalActionProvider(identity_services.enrollments, action_receipts)
    )
    action_provider_registry.register_local(
        MemoryLocalActionProvider(memory_proposals, action_receipts)
    )
    memory_queries = LocalMemoryQueryService(
        async_uow_factory,
        clock,
        child_memory_consents=identity_services.consents,
        child_authority_commitments=MemoryChildAuthorityCommitments(action_parameter_commitments),
    )
    proposal_stager = AssistantProposalStager(
        uow_factory=async_uow_factory,
        provider_receipts=cast(
            ProviderResponseReceiptVerifierPort,
            provider_response_receipts,
        ),
        mapper_factory=cast(
            AssistantProposalMapperFactoryPort,
            CurrentTurnProposalMapperFactory(
                provenance=action_provenance,
                commitment_root=keys.action_parameters.root_key,
                key_id=keys.action_parameters.key_id,
                clock=clock,
            ),
        ),
        memory_proposals=cast(ProposalStagingPort, memory_proposals),
        action_proposals=cast(ProposalStagingPort, action_proposals),
    )
    return ActionMemoryRuntime(
        action_provider_registry=action_provider_registry,
        action_receipts=action_receipts,
        action_results=action_results,
        action_provenance=action_provenance,
        local_action_sources=local_sources,
        action_proposals=action_proposals,
        action_parameter_commitments=action_parameter_commitments,
        action_policy_requests=action_policy_requests,
        action_mutations=action_mutations,
        memory_proposals=memory_proposals,
        memory_queries=memory_queries,
        child_memory_consents=identity_services.consents,
        provider_response_receipts=provider_response_receipts,
        proposal_stager=proposal_stager,
    )


def _require_utc_now(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise RuntimeError("action receipt clock invalid")
    if value.utcoffset() != timedelta(0):
        raise RuntimeError("action receipt clock invalid")
    return value


__all__ = [
    "ActionActorPseudonymService",
    "ActionEvidenceRuntime",
    "ActionMemoryRuntime",
    "ActionProposalAuditMapper",
    "ActionReceiptCommitmentService",
    "ProductionActionReceiptFactory",
    "UuidFactory",
    "build_backup_external_action_provider",
    "build_sqlcipher_action_evidence_authentication",
    "build_sqlcipher_action_evidence_runtime",
    "build_sqlcipher_action_memory_runtime",
    "build_sqlcipher_lifecycle_external_action_provider",
    "install_backup_external_action_provider",
    "install_lifecycle_external_action_provider",
    "require_backup_external_action_provider_ready",
    "require_lifecycle_external_action_provider_ready",
]
