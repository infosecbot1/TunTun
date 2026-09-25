from __future__ import annotations

import asyncio
import base64
import hashlib
import inspect
import json
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from sqlalchemy import Engine, event
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    MemoryActionDraft,
    ProfileActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.identity import PersonaTraits
from tuntun_contracts.memory import (
    ApprovedMemory,
    MemoryAudience,
    MemoryKind,
    MemoryProposalDraft,
    MemoryReadContext,
    MemoryRecord,
    PolicyContent,
    PreferenceContent,
    ProposalContext,
)
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthContext,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_contracts.provider import RouteAuthorization
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.adapters.keychain.provider import SECRET_IDS, InMemorySecretProvider
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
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
    _post_deletion_backup_id,
    _profile_deletion_tombstone_id,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.identity_repositories import _consent_from_row
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.bootstrap.action_memory import (
    build_sqlcipher_action_memory_runtime,
    build_sqlcipher_lifecycle_external_action_provider,
    install_lifecycle_external_action_provider,
    require_lifecycle_external_action_provider_ready,
)
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.actions.approval_closures import ApprovalClosureHistory
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.approval_history import AcceptedActionApprovalHistory
from tuntun_core.services.actions.executor import (
    ExternalActionCompletion,
    PreparedExternalExecution,
)
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.actions.proposals import StagedActionProposal
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.actions.source_receipts import AuditActionSourceReceiptService
from tuntun_core.services.auth.local import LocalCredentialBootstrapService
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.data_lifecycle.backup import (
    PostDeletionBackupArchiveCreator,
    SecretProviderBackupKeyProvider,
)
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupFormatError,
    BackupIdentity,
    BackupKeyBundle,
    BackupManifest,
    BackupReader,
    BackupRecipient,
    BackupWriter,
)
from tuntun_core.services.data_lifecycle.deletion import (
    BackupReconciliationResult,
    ManagedBackupCatalog,
    ManagedBackupReconciliationPending,
    PostDeletionBackup,
    ProfileDeletionCommand,
    ProfileDeletionJob,
    ProfileDeletionOutcome,
    ProfileDeletionService,
    post_deletion_backup_id,
)
from tuntun_core.services.data_lifecycle.export import (
    ACTION_RESULT_MAX_PAYLOAD_BYTES,
    ActionResult,
    LifecycleActionCommandMapper,
    LifecycleExternalActionProvider,
    MemoryExportCommand,
    MemoryExportService,
    OneTimeActionResultStore,
    ProfileExportArchiveWriterPort,
    ProfileExportArtifact,
    ProfileExportService,
    ProfileExportTtbkVerifier,
    ProfileExportTtbkWriter,
    memory_export_parameters,
    profile_delete_parameters,
    profile_export_parameters,
)
from tuntun_core.services.identity.runtime import (
    PrivateCommitmentService,
    Task1IdentityKeyBundle,
    Task1IdentityKeyMaterial,
)
from tuntun_core.services.providers.route_authorization import RouteAuthorizationEnvelopeV1
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork

from tests.identity_support import build_test_budget_guard, build_test_task1_accounting_factory

NOW = datetime(2026, 9, 5, 9, 15, tzinfo=UTC)
PARAMETER_ROOT = b"P" * 32
PARAMETER_KEY_ID = "params-v1"
SQLCIPHER_KEY = bytes(range(32))
BACKUP_LOCAL_SLOT_KEY = b"L" * 32
BACKUP_AUDIT_KEY = b"A" * 32
BACKUP_RECORD_ROOT_KEY = b"R" * 32
OWNER_PASSKEY_SECRET = "owner-passkey-fixture-0123456789abcdef0123456789abcdef"


def test_export_services_do_not_receive_direct_result_publication_capability() -> None:
    assert "action_results" not in inspect.signature(MemoryExportService).parameters
    assert "action_results" not in inspect.signature(ProfileExportService).parameters


@dataclass(frozen=True, slots=True)
class _LifecycleDatabase:
    path: Path
    engine: Engine


class _Clock:
    def now(self) -> datetime:
        return NOW

    def monotonic(self) -> float:
        return NOW.timestamp()


class _MutableClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current

    def advance(self, delta: timedelta) -> None:
        self.current += delta

    def monotonic(self) -> float:
        return self.current.timestamp()


class _SqlChildMemoryConsentVerifier:
    def __init__(self, household_id: UUID) -> None:
        self.household_id = household_id
        self.calls = 0

    async def require_current_in_uow(
        self,
        uow: IdentityUnitOfWork,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        self.calls += 1
        if purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY:
            raise PermissionError("child durable memory consent required")

        def read_current(tx: object) -> dict[str, object] | None:
            row = tx.exec_driver_sql(  # type: ignore[attr-defined]
                "SELECT granted,expires_at FROM consent_receipts "
                "WHERE household_id=? AND subject_id=? AND purpose=? "
                "ORDER BY created_at DESC,id DESC LIMIT 1",
                (
                    str(self.household_id),
                    str(subject_id),
                    ConsentPurpose.CHILD_DURABLE_MEMORY.value,
                ),
            ).fetchone()
            return None if row is None else dict(row._mapping)

        current = await uow.run_sync(read_current)
        if (
            current is None
            or int(str(current["granted"])) != 1
            or current["expires_at"] is None
            or str(current["expires_at"]) <= utc_storage(now)
        ):
            raise PermissionError("child durable memory consent required")
        return current


class _DetachedChildMemoryConsentVerifier:
    def __init__(self, database: _LifecycleDatabase, household_id: UUID) -> None:
        self._database = database
        self.household_id = household_id
        self.calls = 0
        self.detached_calls = 0
        self.in_uow_calls = 0

    async def require_current(
        self,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        self.calls += 1
        self.detached_calls += 1
        if purpose is not ConsentPurpose.CHILD_DURABLE_MEMORY:
            raise PermissionError("child durable memory consent required")
        with self._database.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT * FROM consent_receipts "
                "WHERE household_id=? AND subject_id=? AND purpose=? "
                "ORDER BY created_at DESC,id DESC LIMIT 1",
                (
                    str(self.household_id),
                    str(subject_id),
                    ConsentPurpose.CHILD_DURABLE_MEMORY.value,
                ),
            ).fetchone()
        current = None if row is None else dict(row._mapping)
        if (
            current is None
            or int(str(current["granted"])) != 1
            or current["expires_at"] is None
            or str(current["expires_at"]) <= utc_storage(now)
        ):
            raise PermissionError("child durable memory consent required")
        return _consent_from_row(current)

    async def require_current_in_uow(
        self,
        uow: IdentityUnitOfWork,
        subject_id: UUID,
        purpose: ConsentPurpose,
        now: datetime,
    ) -> object:
        del uow, subject_id, purpose, now
        self.in_uow_calls += 1
        raise AssertionError("child consent awaited while memory SQL UOW is active")


def _lifecycle_config(path: Path) -> Config:
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = SQLCIPHER_KEY
    return config


def _private_path(tmp_path: Path, name: str) -> Path:
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    root.chmod(0o700)
    return root / name


@pytest.fixture
def lifecycle_database(tmp_path: Path) -> Iterator[_LifecycleDatabase]:
    path = _private_path(tmp_path, "lifecycle.db")
    command.upgrade(_lifecycle_config(path), "head")
    engine = create_sqlcipher_engine(path, SQLCIPHER_KEY)
    try:
        yield _LifecycleDatabase(path, engine)
    finally:
        engine.dispose()


class _ActionResults:
    def __init__(self) -> None:
        self._results: dict[UUID, ActionResult] = {}
        self._consumed: set[UUID] = set()
        self.publish_once_calls = 0

    async def publish_once(self, result: ActionResult) -> ActionResult:
        self.publish_once_calls += 1
        existing = self._results.get(result.proposal_id)
        if existing is not None:
            return existing
        self._results[result.proposal_id] = result
        return result

    async def consume_authenticated_once(
        self,
        receipt: ActionReceipt,
        auth: AuthContext,
    ) -> ActionResult:
        assert auth.binding.proposal_id == receipt.proposal_id
        if receipt.proposal_id in self._consumed:
            raise PermissionError("action_result_consumed")
        self._consumed.add(receipt.proposal_id)
        return self._results[receipt.proposal_id]


class _ReceiptFactory:
    def __init__(self) -> None:
        self.calls: list[tuple[UUID, str]] = []

    def executed(
        self,
        proposal: ValidatedActionProposal,
        *,
        provider_name: str,
    ) -> ActionReceipt:
        self.calls.append((proposal.draft.proposal_id, provider_name))
        return ActionReceipt(
            receipt_id=uuid4(),
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code=f"{provider_name}_executed",
            occurred_at=NOW,
        )


class _MemoryRepository:
    def __init__(self, record: MemoryRecord) -> None:
        self.record = record
        self.read_count = 0

    async def project_exact(
        self,
        command: MemoryExportCommand,
        auth: AuthContext,
    ) -> MemoryRecord:
        household_id, subject_id = command.household_id, command.subject_id
        memory_id, expected_version = command.memory_id, command.expected_version
        self.read_count += 1
        if (
            household_id,
            subject_id,
            memory_id,
            expected_version,
        ) != (
            self.record.household_id,
            self.record.subject_id,
            self.record.memory_id,
            self.record.version,
        ):
            raise PermissionError("memory_export_scope_mismatch")
        return self.record


class _ProfileBundleSource:
    def __init__(self) -> None:
        self.calls: list[tuple[UUID, int]] = []

    async def export_profile(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> Mapping[str, object]:
        assert auth.subject_id is not None
        self.calls.append((profile_id, expected_version))
        return _profile_export_source_document(
            profile_id,
            expected_version,
            household_id=auth.binding.household_id,
        )


def _profile_export_source_document(
    profile_id: UUID,
    expected_version: int,
    *,
    household_id: UUID | None = None,
) -> Mapping[str, object]:
    actual_household_id = (
        "00000000-0000-0000-0000-00000000cafe" if household_id is None else str(household_id)
    )
    return {
        "schema_version": "tuntun.profile-export.v1",
        "exported_at": utc_storage(NOW),
        "profile": {
            "account_state": {
                "active": True,
                "active_session_count": 0,
                "admin_sessions": (),
                "audit_summary": {"available": False, "count": 0},
                "authentication_challenges": (),
                "authority_generation": 7,
                "backup_summary": {"available": False, "count": 0},
                "biometric_templates": (),
                "biometric_template_count": 0,
                "challenge_count": 0,
                "credentials": (),
                "credential_count": 0,
                "enrollment_sessions": (),
                "enrollment_session_count": 0,
                "export_warnings": (
                    {
                        "code": "owner_export_copy_not_revocable",
                        "text": "Owner-exported profile copies cannot be remotely revoked.",
                    },
                ),
                "guardian_generation": 0,
                "lifecycle_summary": {"available": False, "count": 0},
                "next_reenrollment_reminder_at": None,
                "provider_summary": {"available": False, "count": 0},
                "timers": (),
                "timer_count": 0,
            },
            "created_at": utc_storage(NOW),
            "display_label": "Shalini",
            "guardian_id": None,
            "household_id": actual_household_id,
            "profile_class": "owner",
            "profile_id": str(profile_id),
            "profile_version": expected_version,
            "updated_at": utc_storage(NOW),
        },
        "persona": {
            "traits": {
                "context": "technical_security",
                "depth": "detailed",
                "learning_level": "none",
                "tone": "precise",
            }
        },
        "consents": {
            "active_receipt_count": 1,
            "receipts": (),
        },
        "memories": {
            "embedding_summary": {"available": False, "count": 0},
            "records": (),
            "proposals": (),
            "redacted_record_count": 0,
            "revision_summary": {"available": False, "count": 0},
        },
    }


class _UnsafeProfileBundleSource(_ProfileBundleSource):
    async def export_profile(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> Mapping[str, object]:
        safe = dict(await super().export_profile(profile_id, expected_version, auth))
        safe["raw_transcript"] = "PLAINTEXT-TRANSCRIPT-SENTINEL"
        safe["provider_credentials"] = None
        return safe


class _MismatchedProfileBundleSource(_ProfileBundleSource):
    def __init__(
        self,
        mismatch: Literal["profile_id", "household_id", "profile_version"],
    ) -> None:
        super().__init__()
        self._mismatch = mismatch

    async def export_profile(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> Mapping[str, object]:
        document = dict(await super().export_profile(profile_id, expected_version, auth))
        profile = dict(document["profile"])  # type: ignore[arg-type]
        if self._mismatch == "profile_id":
            profile["profile_id"] = str(uuid4())
        elif self._mismatch == "household_id":
            profile["household_id"] = str(uuid4())
        elif self._mismatch == "profile_version":
            profile["profile_version"] = expected_version + 1
        else:  # pragma: no cover - closed Literal set
            raise AssertionError(self._mismatch)
        document["profile"] = profile
        return document


class _DeletionService:
    def __init__(self, *, fails_once: bool = False) -> None:
        self.calls = 0
        self.fails_once = fails_once

    async def delete_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionOutcome:
        assert auth.binding.proposal_id == command.proposal_id
        self.calls += 1
        if self.fails_once and self.calls == 1:
            raise ManagedBackupReconciliationPending("managed_backup_reconciliation_pending")
        return ProfileDeletionOutcome(
            job_id=uuid4(),
            profile_id=command.profile_id,
            state="complete",
            post_deletion_backup_id=uuid4(),
        )

    async def reconcile_pending(self) -> tuple[ProfileDeletionOutcome, ...]:
        return ()


class _ReplayForbiddenLifecycleProvider:
    provider_name = "lifecycle"
    action_names = LifecycleExternalActionProvider.action_names

    async def execute(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt:
        del proposal, auth
        raise AssertionError("durable lifecycle replay must not call provider")


class _DeletionJobs:
    def __init__(self) -> None:
        self.job = ProfileDeletionJob(
            job_id=uuid4(),
            profile_id=uuid4(),
            idempotency_key=uuid4(),
            state="open",
        )

    async def begin_or_resume(
        self,
        command: ProfileDeletionCommand,
        auth: AuthContext,
    ) -> ProfileDeletionJob:
        del auth
        if self.job.profile_id != command.profile_id:
            self.job = replace(
                self.job,
                profile_id=command.profile_id,
                idempotency_key=command.idempotency_key,
            )
        return self.job

    async def require_completed_in_uow(
        self,
        uow: object,
        command: ProfileDeletionCommand,
    ) -> ProfileDeletionJob:
        del uow
        if (
            self.job.profile_id != command.profile_id
            or self.job.idempotency_key != command.idempotency_key
            or self.job.state != "complete"
        ):
            raise PermissionError("profile_deletion_completion_proof_required")
        return self.job

    async def mark_backup_reconciliation_pending(
        self,
        job_id: UUID,
        tombstone_receipt_id: UUID,
    ) -> ProfileDeletionJob:
        assert self.job.job_id == job_id
        self.job = replace(
            self.job,
            state="backup_reconciliation_pending",
            tombstone_receipt_id=tombstone_receipt_id,
        )
        return self.job

    async def complete_once(
        self,
        job_id: UUID,
        post_deletion_backup_id: UUID,
    ) -> ProfileDeletionJob:
        assert self.job.job_id == job_id
        self.job = replace(
            self.job,
            state="complete",
            post_deletion_backup_id=post_deletion_backup_id,
        )
        return self.job

    async def pending_backup_reconciliation_jobs(self) -> tuple[ProfileDeletionJob, ...]:
        if self.job.state == "backup_reconciliation_pending":
            return (self.job,)
        return ()


class _ProfileData:
    def __init__(self, profile_id: UUID) -> None:
        self.profile_rows = {profile_id}
        self.memory_rows = {profile_id}
        self.embeddings = {profile_id}
        self.pseudonym_mappings = {profile_id}

    async def destroy_profile_data(
        self,
        profile_id: UUID,
        expected_version: int,
        auth: AuthContext,
    ) -> UUID:
        assert auth.subject_id is not None
        assert expected_version == 3
        self.profile_rows.discard(profile_id)
        self.memory_rows.discard(profile_id)
        self.embeddings.discard(profile_id)
        self.pseudonym_mappings.discard(profile_id)
        return uuid4()


class _Sessions:
    def __init__(self, profile_id: UUID) -> None:
        self.active_by_profile: dict[UUID, tuple[UUID, ...]] = {profile_id: (uuid4(),)}

    async def revoke_subject(self, profile_id: UUID) -> None:
        self.active_by_profile[profile_id] = ()


class _DatabaseMaintenance:
    def __init__(self) -> None:
        self.checkpoints = 0

    async def checkpoint_truncate_wal(self) -> None:
        self.checkpoints += 1


class _CompletingManagedBackupCatalog:
    async def delete_all_containing(self, profile_id: UUID) -> BackupReconciliationResult:
        return BackupReconciliationResult(deleted_backup_ids=())

    async def create_verified_post_deletion_once(
        self,
        job_id: UUID,
        profile_id: UUID,
    ) -> PostDeletionBackup:
        return PostDeletionBackup(
            job_id=job_id,
            profile_id=profile_id,
            backup_id=_post_deletion_backup_id(job_id, profile_id),
        )


def _commit_with(
    parameters: Mapping[str, object],
    *,
    root: bytes,
    key_id: str,
) -> Any:
    return commit_private(
        root,
        key_id,
        "action.parameters",
        canonical_mapping_bytes(parameters),
    )


def _commit(parameters: Mapping[str, object]) -> Any:
    return _commit_with(parameters, root=PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)


def _binding(
    *,
    household_id: UUID,
    proposal_id: UUID,
    idempotency_key: UUID,
    action_name: str,
    resource_type: str,
    resource_id: UUID | None,
    actor_id: UUID | None,
    parameters: Mapping[str, object],
) -> ActionBinding:
    return ActionBinding(
        household_id=household_id,
        proposal_id=proposal_id,
        turn_id=uuid4(),
        idempotency_key=idempotency_key,
        action_name=action_name,
        resource_type=resource_type,
        resource_id=resource_id,
        parameter_commitment=_commit(parameters),
        policy_version="phase1-v1",
        session_id=uuid4(),
        subject_id=actor_id,
    )


def _auth(binding: ActionBinding) -> AuthContext:
    assert binding.subject_id is not None
    return AuthContext(
        grant_id=uuid4(),
        subject_id=binding.subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=NOW,
    )


def _auth_with(
    binding: ActionBinding,
    *,
    subject_id: UUID | None = None,
    grant_id: UUID | None = None,
) -> AuthContext:
    actor = subject_id if subject_id is not None else binding.subject_id
    return AuthContext(
        grant_id=grant_id or uuid4(),
        subject_id=actor,
        binding=binding.model_copy(update={"subject_id": actor}),
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=NOW,
    )


def _result_auth(
    *,
    proposal_id: UUID,
    subject_id: UUID,
    idempotency_key: UUID | None = None,
    grant_id: UUID | None = None,
    household_id: UUID | None = None,
    resource_id: UUID | None = None,
) -> AuthContext:
    target_profile_id = resource_id or subject_id
    binding = _binding(
        household_id=household_id or uuid4(),
        proposal_id=proposal_id,
        idempotency_key=idempotency_key or uuid4(),
        action_name="profile.export",
        resource_type="profile",
        resource_id=target_profile_id,
        actor_id=subject_id,
        parameters=profile_export_parameters(profile_id=target_profile_id, expected_version=3),
    )
    return AuthContext(
        grant_id=grant_id or uuid4(),
        subject_id=binding.subject_id,
        binding=binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=NOW,
    )


def _action_result(
    *,
    proposal_id: UUID | None = None,
    idempotency_key: UUID | None = None,
    subject_id: UUID | None = None,
    grant_id: UUID | None = None,
    receipt_id: UUID | None = None,
    expires_at: datetime | None = None,
    filename: str = "profile-export.json",
    document: Mapping[str, object] | None = None,
) -> ActionResult:
    identity_subject = subject_id or uuid4()
    return ActionResult(
        proposal_id=proposal_id or uuid4(),
        idempotency_key=idempotency_key or uuid4(),
        subject_id=identity_subject,
        grant_id=grant_id,
        receipt_id=receipt_id,
        media_type="application/json",
        cache_control="no-store",
        document=document or {"profile_id": "opaque-profile"},
        expires_at=expires_at or NOW + timedelta(minutes=10),
        profile_id=identity_subject,
        filename=filename,
    )


def _receipt_for_result(
    result: ActionResult,
    *,
    household_id: UUID | None = None,
) -> ActionReceipt:
    assert result.receipt_id is not None
    return ActionReceipt(
        receipt_id=result.receipt_id,
        proposal_id=result.proposal_id,
        household_id=household_id or uuid4(),
        action_name="profile.export",
        resource_scope=f"profile:{result.profile_id}",
        resource_id=result.profile_id,
        idempotency_key=result.idempotency_key,
        outcome="executed",
        reason_code="lifecycle_executed",
        occurred_at=NOW,
    )


def _memory_record() -> MemoryRecord:
    return MemoryRecord(
        memory_id=uuid4(),
        household_id=uuid4(),
        subject_id=uuid4(),
        version=2,
        content=PreferenceContent(
            category="food",
            key="breakfast",
            value="idli",
            strength_micros=875_000,
        ),
        audience=MemoryAudience.SUBJECT_PRIVATE,
        sensitivity=Sensitivity.PERSONAL,
        valid_until=None,
    )


def _memory_export_proposal(
    record: MemoryRecord,
    *,
    actor_id: UUID | None = None,
) -> ValidatedActionProposal:
    proposal_id = uuid4()
    idempotency_key = uuid4()
    actor = actor_id or record.subject_id
    parameters = memory_export_parameters(
        subject_id=record.subject_id,
        memory_id=record.memory_id,
        expected_version=record.version,
        export_format="json",
    )
    binding = _binding(
        household_id=record.household_id,
        proposal_id=proposal_id,
        idempotency_key=idempotency_key,
        action_name="memory.export",
        resource_type="memory",
        resource_id=record.memory_id,
        actor_id=actor,
        parameters=parameters,
    )
    draft = MemoryActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="memory.export",
        resource_type="memory",
        resource_id=record.memory_id,
        parameters_commitment=binding.parameter_commitment,
        uncertainty_micros=0,
        expires_at=NOW + timedelta(minutes=10),
        idempotency_key=idempotency_key,
        subject_id=record.subject_id,
        memory_id=record.memory_id,
        expected_version=record.version,
        export_format="json",
    )
    return ValidatedActionProposal(
        draft=draft,
        binding=binding,
        resource_scope=f"memory:{record.memory_id}",
        required_assurance="passkey_verified",
    )


def _task1_test_root(seed: int) -> bytes:
    return bytes(((seed + index) % 251) + 1 for index in range(32))


def _task1_test_keys() -> Task1IdentityKeyBundle:
    return Task1IdentityKeyBundle(
        profile=Task1IdentityKeyMaterial(_task1_test_root(1), "task1-profile-test-v1"),
        receipt=Task1IdentityKeyMaterial(_task1_test_root(33), "task1-receipt-test-v1"),
        action_parameters=Task1IdentityKeyMaterial(
            _task1_test_root(65),
            "task1-action-parameters-test-v1",
        ),
        audit_chain=Task1IdentityKeyMaterial(
            _task1_test_root(97),
            "task1-audit-chain-test-v1",
        ),
        audit_payload=Task1IdentityKeyMaterial(
            _task1_test_root(129),
            "task1-audit-payload-test-v1",
        ),
    )


def _insert_lifecycle_household(
    connection: object,
    *,
    household_id: UUID,
    device_id: UUID | None = None,
    session_id: UUID | None = None,
    speaker_subject_id: UUID | None = None,
) -> tuple[UUID, UUID]:
    now_text = utc_storage(NOW)
    actual_device_id = device_id or uuid4()
    actual_session_id = session_id or uuid4()
    connection.exec_driver_sql(  # type: ignore[attr-defined]
        "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) VALUES(?,?,?,?)",
        (str(household_id), b"lifecycle-household", "Asia/Singapore", now_text),
    )
    connection.exec_driver_sql(  # type: ignore[attr-defined]
        "INSERT INTO devices "
        "(id,household_id,kind,certificate_fingerprint,signing_public_key,signing_key_id,"
        "last_sequence,paired_at,revoked_at) VALUES (?,?,?,?,?,?,0,?,NULL)",
        (
            str(actual_device_id),
            str(household_id),
            "test-device",
            f"fingerprint-{actual_device_id}",
            b"public-key",
            "signing-key",
            now_text,
        ),
    )
    connection.exec_driver_sql(  # type: ignore[attr-defined]
        "INSERT INTO sessions "
        "(id,household_id,device_id,state,speaker_subject_id,opened_at,last_activity_at,closed_at) "
        "VALUES (?,?,?,?,?,?,?,NULL)",
        (
            str(actual_session_id),
            str(household_id),
            str(actual_device_id),
            "active",
            None if speaker_subject_id is None else str(speaker_subject_id),
            now_text,
            now_text,
        ),
    )
    return actual_device_id, actual_session_id


def _insert_lifecycle_subject(
    connection: object,
    *,
    household_id: UUID,
    subject_id: UUID,
    profile_class: str = "adult",
    guardian_id: UUID | None = None,
    guardian_generation: int = 0,
    authority_generation: int = 1,
    version: int = 3,
) -> None:
    profile_key = _task1_test_keys().profile
    profile_crypto = ProfileCrypto(profile_key.root_key, key_id=profile_key.key_id)
    encrypted_display_label = profile_crypto.seal_display_label(
        household_id,
        subject_id,
        version,
        "Shalini",
    )
    encrypted_persona_traits = profile_crypto.seal_traits(
        household_id,
        subject_id,
        version,
        PersonaTraits(
            context="technical_security",
            tone="precise",
            depth="detailed",
            learning_level="none",
        ),
    )
    connection.exec_driver_sql(  # type: ignore[attr-defined]
        "INSERT INTO subjects "
        "(id,household_id,guardian_id,guardian_generation,profile_class,"
        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
        "active,authority_generation,version,next_reenrollment_reminder_at,"
        "created_at,updated_at,revoked_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
        (
            str(subject_id),
            str(household_id),
            None if guardian_id is None else str(guardian_id),
            guardian_generation,
            profile_class,
            encrypted_display_label,
            encrypted_persona_traits,
            b"[]",
            1,
            authority_generation,
            version,
            None,
            utc_storage(NOW),
            utc_storage(NOW),
        ),
    )


def _seed_live_action_result_profile(
    database: _LifecycleDatabase,
    *,
    household_id: UUID,
    profile_id: UUID,
) -> None:
    with database.engine.begin() as connection:
        _insert_lifecycle_household(
            connection,
            household_id=household_id,
            speaker_subject_id=profile_id,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
        )


def _insert_child_memory_consent(
    connection: object,
    *,
    household_id: UUID,
    child_id: UUID,
    guardian_id: UUID,
    guardian_generation: int,
) -> UUID:
    receipt_id = uuid4()
    connection.exec_driver_sql(  # type: ignore[attr-defined]
        "INSERT INTO consent_receipts "
        "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
        "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
        "created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(receipt_id),
            str(household_id),
            str(child_id),
            str(guardian_id),
            str(guardian_id),
            guardian_generation,
            ConsentPurpose.CHILD_DURABLE_MEMORY.value,
            1,
            "phase1-v1",
            "phase1-disclosure-v1",
            "test-key",
            b"h" * 32,
            utc_storage(NOW),
            utc_storage(NOW + timedelta(days=30)),
        ),
    )
    return receipt_id


async def _create_lifecycle_memory(
    database: _LifecycleDatabase,
    *,
    household_id: UUID,
    subject_id: UUID,
    audience: MemoryAudience,
    content: PolicyContent | PreferenceContent | None = None,
) -> MemoryRecord:
    factory = AsyncUnitOfWorkFactory(database.engine)
    try:
        repository = SqlMemoryRepository(factory, _Clock())
        return await repository.create(
            ApprovedMemory(
                memory_id=uuid4(),
                household_id=household_id,
                subject_id=subject_id,
                content=content
                or PreferenceContent(
                    category="voice",
                    key="detail",
                    value="brief",
                    strength_micros=900_000,
                ),
                audience=audience,
                sensitivity=Sensitivity.PERSONAL,
                approved_proposal_id=uuid4(),
                source_receipt_ids=(uuid4(),),
                valid_until=None,
            )
        )
    finally:
        await factory.aclose()


def _insert_child_lifecycle_memory_fixture_sql(
    database: _LifecycleDatabase,
    *,
    household_id: UUID,
    subject_id: UUID,
    audience: MemoryAudience,
    content: PolicyContent | PreferenceContent | None = None,
) -> MemoryRecord:
    """Seed pre-boundary child data for export tests; not an approval path."""
    memory = ApprovedMemory(
        memory_id=uuid4(),
        household_id=household_id,
        subject_id=subject_id,
        content=content
        or PreferenceContent(
            category="voice",
            key="detail",
            value="brief",
            strength_micros=900_000,
        ),
        audience=audience,
        sensitivity=Sensitivity.PERSONAL,
        approved_proposal_id=uuid4(),
        source_receipt_ids=(uuid4(),),
        valid_until=None,
    )
    with database.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO memory_records "
            "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
            "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
            "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(memory.memory_id),
                str(memory.household_id),
                str(memory.subject_id),
                1,
                memory.content.kind,
                memory.audience.value,
                memory.sensitivity.value,
                memory.content.model_dump_json(),
                str(memory.approved_proposal_id),
                f'["{memory.source_receipt_ids[0]}"]',
                None,
                utc_storage(NOW),
                utc_storage(NOW),
                None,
                None,
                None,
            ),
        )
    return MemoryRecord(
        memory_id=memory.memory_id,
        household_id=memory.household_id,
        subject_id=memory.subject_id,
        version=1,
        content=memory.content,
        audience=memory.audience,
        sensitivity=memory.sensitivity,
        valid_until=None,
    )


def _sql_memory_export_service(
    database: _LifecycleDatabase,
    *,
    clock: _Clock | _MutableClock,
    child_memory_consents: _SqlChildMemoryConsentVerifier | None = None,
) -> tuple[AsyncUnitOfWorkFactory, MemoryExportService, OneTimeActionResultStore]:
    factory = AsyncUnitOfWorkFactory(database.engine)
    action_results = OneTimeActionResultStore(clock=clock, token_factory=lambda: uuid4().hex)
    service = MemoryExportService(
        projector=SqlMemoryExportProjector(
            LocalMemoryQueryService(
                factory,
                clock,
                child_memory_consents=child_memory_consents,
            )
        ),
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
        clock=clock,
    )
    return factory, service, action_results


async def _execute_memory_export(
    service: MemoryExportService,
    record: MemoryRecord,
    *,
    actor_id: UUID,
) -> ActionResult:
    proposal = _memory_export_proposal(record, actor_id=actor_id)
    command = LifecycleActionCommandMapper(
        ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    ).memory_export(proposal.draft, proposal.binding)
    return await service.create_one(command, _auth(proposal.binding), receipt_id=uuid4())


def _route_envelope(
    *,
    authorization_id: UUID,
    household_id: UUID,
    subject_id: UUID,
    session_id: UUID,
    consent_id: UUID,
) -> RouteAuthorizationEnvelopeV1:
    route = RouteAuthorization(
        authorization_id=authorization_id,
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose=ConsentPurpose.CLOUD_REASONING.value,
        household_id=household_id,
        subject_id=subject_id,
        session_id=session_id,
        turn_id=uuid4(),
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=_commit({"route": "test"}),
        max_input_bytes=8192,
        max_input_units=2048,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(consent_id,),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.HOUSEHOLD,
        expires_at=NOW + timedelta(minutes=5),
    )
    return RouteAuthorizationEnvelopeV1(route=route, subject_authority_generation=1)


def _search_route_authorization(
    *,
    route_authorization_id: UUID,
    household_id: UUID,
    subject_id: UUID,
    session_id: UUID,
    turn_id: UUID,
    consent_id: UUID,
) -> SearchRouteAuthorization:
    return SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=route_authorization_id,
        request_id=uuid4(),
        attempt_id=uuid4(),
        household_id=household_id,
        subject_id=subject_id,
        subject_authority_generation=1,
        session_id=session_id,
        turn_id=turn_id,
        experimental_parent_capability_id=None,
        pass_number=1,
        consent_receipt_id=consent_id,
        consent_generation=1,
        privacy_generation=1,
        purpose="web_search",
        provider="openai",
        model="gpt-5.6-sol",
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version="pricing-v1",
        citation_review_version="citation-review-v1",
        source_cap=8,
        pass_cap=1,
        budget_reservation_id=uuid4(),
        idempotency_key=uuid4(),
        request_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="route-hmac-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        issued_at=NOW,
        expires_at=NOW + timedelta(seconds=30),
    )


def _insert_lifecycle_search_budget_reservation(
    tx: Any,
    route: SearchRouteAuthorization,
) -> None:
    tx.exec_driver_sql(
        "INSERT INTO budget_reservations "
        "(id,request_id,attempt_id,month_key,category,provider,model,outcome,"
        "reserved_micros_sgd,charged_micros_sgd,usage_ceiling_json,price_snapshot_json,"
        "primary_accounting_basis,missing_evidence_policy,pricing_version,price_source_sha256,"
        "fx_version,fx_source_sha256,pricing_commitment_key_id,pricing_commitment_hmac_b64,"
        "estimate_overrun,state,gateway_ordering_version,transport_phase,created_at,expires_at,"
        "settled_at,reconciled_at) VALUES "
        "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
        (
            str(route.budget_reservation_id),
            str(route.request_id),
            str(route.attempt_id),
            "2026-09",
            "web_search",
            route.provider,
            route.model,
            "allow",
            100,
            None,
            '{"category":"web_search","input_tokens":1,"output_tokens":1,"web_search_calls":1}',
            "{}",
            "provider_reported_exact",
            "conservative_full_reservation",
            route.pricing_version,
            "a" * 64,
            "test-fx-v1",
            "b" * 64,
            "pricing-test-key",
            "A" * 43 + "=",
            0,
            "reserved",
            1,
            "not_claimed",
            utc_storage(route.issued_at),
            utc_storage(route.expires_at + timedelta(minutes=5)),
        ),
    )


def _search_budget_state(
    database: _LifecycleDatabase,
    reservation_id: UUID,
) -> tuple[str, str, int | None, str | None]:
    with database.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,transport_phase,charged_micros_sgd,reconciled_at "
            "FROM budget_reservations WHERE id=?",
            (str(reservation_id),),
        ).one()
    state, phase, charged, reconciled_at = tuple(row)
    return str(state), str(phase), charged, reconciled_at


def _seed_deletion_inventory(
    database: _LifecycleDatabase,
    *,
    household_id: UUID,
    profile_id: UUID,
    actor_id: UUID,
    session_id: UUID | None = None,
    profile_class: str = "adult",
    include_announcing_timer: bool = False,
) -> SearchRouteAuthorization:
    now_text = utc_storage(NOW)
    device_id = uuid4()
    actual_session_id = session_id or uuid4()
    consent_id = uuid4()
    enrollment_id = uuid4()
    action_proposal_id = uuid4()
    with database.engine.begin() as connection:
        _insert_lifecycle_household(
            connection,
            household_id=household_id,
            device_id=device_id,
            session_id=actual_session_id,
            speaker_subject_id=profile_id,
        )
        if actor_id != profile_id:
            _insert_lifecycle_subject(
                connection,
                household_id=household_id,
                subject_id=actor_id,
                profile_class="owner",
                version=1,
            )
            connection.exec_driver_sql(
                "INSERT INTO current_owner_authority "
                "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
                (str(household_id), str(actor_id), now_text),
            )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class=profile_class,
            guardian_id=actor_id
            if actor_id != profile_id and profile_class in {"k2", "n1"}
            else None,
            guardian_generation=1
            if actor_id != profile_id and profile_class in {"k2", "n1"}
            else 0,
            version=3,
        )
        if profile_class == "owner":
            connection.exec_driver_sql(
                "INSERT INTO current_owner_authority "
                "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
                (str(household_id), str(profile_id), now_text),
            )
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES (?,?,?,?,NULL,NULL,?,?,?,?,?,?,?,NULL)",
            (
                str(consent_id),
                str(household_id),
                str(profile_id),
                str(profile_id),
                ConsentPurpose.FACE.value,
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                "test-key",
                b"h" * 32,
                now_text,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO enrollment_sessions "
            "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
            "reenrollment_days,created_at,expires_at,closed_at,synthetic_template_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,NULL,NULL)",
            (
                str(enrollment_id),
                str(profile_id),
                "face",
                "capturing",
                str(uuid4()),
                str(consent_id),
                180,
                now_text,
                utc_storage(NOW + timedelta(days=30)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO biometric_templates "
            "(id,subject_id,modality,model_version,ciphertext,nonce,wrapped_dek,root_key_id,"
            "consent_receipt_id,created_at,expires_at,revoked_at,enrollment_session_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,NULL,NULL,?)",
            (
                str(uuid4()),
                str(profile_id),
                "face",
                "face-v1",
                b"ciphertext",
                b"nonce",
                b"wrapped",
                "root-v1",
                str(consent_id),
                now_text,
                str(enrollment_id),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO auth_credentials "
            "(id,household_id,subject_id,factor,capability,verifier_key_id,verifier_scheme,"
            "verifier_salt,verifier_hmac,active,authority_generation,version,created_at,"
            "revoked_at,failed_attempts,throttle_until,last_failed_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,1,1,1,?,NULL,0,NULL,NULL)",
            (
                str(uuid4()),
                str(household_id),
                str(profile_id),
                "recovery",
                "adult_self_consent",
                "verifier-v1",
                "scrypt-sha256-v1",
                b"s" * 16,
                b"v" * 32,
                now_text,
            ),
        )
        challenge_id = uuid4()
        connection.exec_driver_sql(
            "INSERT INTO authentication_challenges "
            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
            "VALUES (?,?,?,NULL,?,?,?,?,?,'open',?,?,NULL)",
            (
                str(challenge_id),
                str(household_id),
                str(profile_id),
                b"{}",
                "binding-v1",
                b"b" * 32,
                AssuranceLevel.PASSKEY_VERIFIED.value,
                "passkey",
                now_text,
                utc_storage(NOW + timedelta(minutes=5)),
            ),
        )
        grant_id = uuid4()
        connection.exec_driver_sql(
            "INSERT INTO authentication_grants "
            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,assurance,assurance_source,subject_authority_generation,"
            "issued_at,expires_at,consumed_at) VALUES (?,?,?,?,?,?,?,?,?,1,?,?,NULL)",
            (
                str(grant_id),
                str(challenge_id),
                str(household_id),
                str(profile_id),
                b"{}",
                "binding-v1",
                b"g" * 32,
                AssuranceLevel.PASSKEY_VERIFIED.value,
                "passkey",
                now_text,
                utc_storage(NOW + timedelta(minutes=5)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO admin_sessions "
            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
            "session_version,access_mode,authenticated_at,idle_expires_at,absolute_expires_at,"
            "revoked_at) VALUES (?,?,?,?,1,3,1,'loopback',?,?,?,NULL)",
            (
                str(uuid4()),
                str(household_id),
                str(profile_id),
                str(grant_id),
                now_text,
                utc_storage(NOW + timedelta(minutes=10)),
                utc_storage(NOW + timedelta(hours=1)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO action_proposals "
            "(id,household_id,subject_id,subject_authority_generation,session_id,turn_id,"
            "origin,schema_version,action_name,resource_type,resource_id,resource_scope,"
            "draft_ciphertext,draft_nonce,wrapped_dek,root_key_id,"
            "parameter_commitment_key_id,parameter_commitment_hmac,"
            "draft_commitment_key_id,draft_commitment_hmac,provenance_receipt_id,"
            "provenance_commitment_key_id,provenance_commitment_hmac,uncertainty_micros,"
            "idempotency_key,policy_version,required_assurance,status,execution_receipt_id,"
            "created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,"
            "?,?,?,?,?,?,?)",
            (
                str(action_proposal_id),
                str(household_id),
                str(profile_id),
                1,
                str(actual_session_id),
                str(uuid4()),
                "local",
                "1.0",
                "profile.export",
                "profile",
                str(profile_id),
                f"profile:{profile_id}",
                b"draft",
                b"nonce",
                b"wrapped",
                "root-v1",
                PARAMETER_KEY_ID,
                b"p" * 32,
                "draft-v1",
                b"d" * 32,
                str(uuid4()),
                "provenance-v1",
                b"r" * 32,
                0,
                str(uuid4()),
                "phase1-v1",
                AssuranceLevel.PASSKEY_VERIFIED.value,
                "pending",
                None,
                now_text,
                utc_storage(NOW + timedelta(minutes=5)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO memory_proposals "
            "(proposal_id,proposal_version,status,operation,household_id,subject_id,"
            "session_id,turn_id,actor_subject_id,idempotency_key,target_memory_id,"
            "expected_memory_version,kind,audience,sensitivity,content_json,"
            "confidence_micros,reason,claim_commitment_json,source_receipt_ids_json,"
            "expires_at,created_at,decided_at,decided_by_subject_id,decision_grant_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(uuid4()),
                1,
                "pending",
                "create",
                str(household_id),
                str(profile_id),
                str(actual_session_id),
                str(uuid4()),
                str(profile_id),
                str(uuid4()),
                None,
                None,
                MemoryKind.POLICY.value,
                MemoryAudience.SUBJECT_PRIVATE.value,
                Sensitivity.PERSONAL.value,
                PolicyContent(kind="policy", key="cloud", value=False).model_dump_json(),
                900_000,
                "pending test policy",
                _commit({"memory": "proposal"}).model_dump_json(),
                "[]",
                utc_storage(NOW + timedelta(minutes=5)),
                now_text,
                None,
                None,
                None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO timers "
            "(timer_id,household_id,session_id,subject_id,create_idempotency_key,"
            "duration_seconds,label_hmac_key_id,label_hmac_b64,created_at,due_at,state,"
            "version,claim_id,claimed_at,announcement_receipt_id,terminal_at,"
            "cancel_idempotency_key) "
            "VALUES (?,?,?,?,?,?,?, ?,?,?, 'scheduled',1,NULL,NULL,NULL,NULL,NULL)",
            (
                str(uuid4()),
                str(household_id),
                str(actual_session_id),
                str(profile_id),
                str(uuid4()),
                60,
                "label-v1",
                "A" * 44,
                now_text,
                utc_storage(NOW + timedelta(minutes=1)),
            ),
        )
        if include_announcing_timer:
            connection.exec_driver_sql(
                "INSERT INTO timers "
                "(timer_id,household_id,session_id,subject_id,create_idempotency_key,"
                "duration_seconds,label_hmac_key_id,label_hmac_b64,created_at,due_at,state,"
                "version,claim_id,claimed_at,announcement_receipt_id,terminal_at,"
                "cancel_idempotency_key) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,'announcing',2,?,?,NULL,NULL,NULL)",
                (
                    str(uuid4()),
                    str(household_id),
                    str(actual_session_id),
                    str(profile_id),
                    str(uuid4()),
                    90,
                    "label-v1",
                    "B" * 44,
                    now_text,
                    utc_storage(NOW - timedelta(seconds=10)),
                    str(uuid4()),
                    now_text,
                ),
            )
        route_id = uuid4()
        route_json = RouteAuthorizationEnvelopeV1.model_validate(
            _route_envelope(
                authorization_id=route_id,
                household_id=household_id,
                subject_id=profile_id,
                session_id=actual_session_id,
                consent_id=consent_id,
            ).model_dump(mode="python"),
            strict=True,
        ).model_dump_json()
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (f"route.authorization.{route_id}", route_json, now_text),
        )
        search_route = _search_route_authorization(
            route_authorization_id=uuid4(),
            household_id=household_id,
            subject_id=profile_id,
            session_id=actual_session_id,
            turn_id=uuid4(),
            consent_id=consent_id,
        )
        _insert_lifecycle_search_budget_reservation(connection, search_route)
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (
                f"search.route.authorization.{search_route.route_authorization_id}",
                canonical_bytes(search_route).decode("utf-8"),
                now_text,
            ),
        )
    return search_route


async def _seed_deleted_profile_memory(
    database: _LifecycleDatabase,
    *,
    household_id: UUID,
    profile_id: UUID,
) -> UUID:
    record = await _create_lifecycle_memory(
        database,
        household_id=household_id,
        subject_id=profile_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
    )
    return record.memory_id


def _usable_inventory_counts(
    database: _LifecycleDatabase,
    *,
    profile_id: UUID,
) -> dict[str, int]:
    now_text = utc_storage(NOW)
    with database.engine.connect() as connection:
        return {
            "sessions": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM sessions "
                    "WHERE speaker_subject_id=? AND closed_at IS NULL",
                    (str(profile_id),),
                ).scalar_one()
            ),
            "consents": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM consent_receipts "
                    "WHERE subject_id=? AND granted=1 AND (expires_at IS NULL OR expires_at>?)",
                    (str(profile_id), now_text),
                ).scalar_one()
            ),
            "enrollments": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM enrollment_sessions "
                    "WHERE subject_id=? AND closed_at IS NULL "
                    "AND state IN ('requested','capturing','calibrating')",
                    (str(profile_id),),
                ).scalar_one()
            ),
            "biometrics": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM biometric_templates "
                    "WHERE subject_id=? AND revoked_at IS NULL",
                    (str(profile_id),),
                ).scalar_one()
            ),
            "auth_credentials": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM auth_credentials "
                    "WHERE subject_id=? AND active=1 AND revoked_at IS NULL",
                    (str(profile_id),),
                ).scalar_one()
            ),
            "auth_challenges": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM authentication_challenges "
                    "WHERE subject_id=? AND state='open'",
                    (str(profile_id),),
                ).scalar_one()
            ),
            "auth_grants": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM authentication_grants "
                    "WHERE subject_id=? AND consumed_at IS NULL AND expires_at>?",
                    (str(profile_id), now_text),
                ).scalar_one()
            ),
            "admin_sessions": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM admin_sessions "
                    "WHERE subject_id=? AND revoked_at IS NULL "
                    "AND idle_expires_at>? AND absolute_expires_at>?",
                    (str(profile_id), now_text, now_text),
                ).scalar_one()
            ),
            "action_proposals": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM action_proposals WHERE subject_id=? AND status='pending'",
                    (str(profile_id),),
                ).scalar_one()
            ),
            "memory_records": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM memory_records WHERE subject_id=? AND deleted_at IS NULL",
                    (str(profile_id),),
                ).scalar_one()
            ),
            "memory_proposals": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM memory_proposals WHERE subject_id=? AND status='pending'",
                    (str(profile_id),),
                ).scalar_one()
            ),
            "timers": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM timers "
                    "WHERE subject_id=? AND state IN ('scheduled','announcing')",
                    (str(profile_id),),
                ).scalar_one()
            ),
            "provider_routes": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM runtime_settings "
                    "WHERE key GLOB 'route.authorization.*' "
                    "AND json_extract(value_json,'$.route.subject_id')=?",
                    (str(profile_id),),
                ).scalar_one()
            ),
            "search_routes": int(
                connection.exec_driver_sql(
                    "SELECT count(*) FROM runtime_settings "
                    "WHERE key GLOB 'search.route.authorization.*' "
                    "AND json_extract(value_json,'$.subject_id')=?",
                    (str(profile_id),),
                ).scalar_one()
            ),
        }


def _sql_profile_deletion_service(
    database: _LifecycleDatabase,
    *,
    clock: _Clock | _MutableClock,
    backups: object | None,
) -> tuple[AsyncUnitOfWorkFactory, ProfileDeletionService]:
    keys = _task1_test_keys()
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        database.engine, clock, keys
    )
    identity = build_task1_identity_container(
        factory, clock, keys, budget_guard=factory_budget_guard
    )
    backup_catalog = (
        SqlManagedBackupCatalog(factory, clock=clock.now) if backups is None else backups
    )
    post_deletion_backups = None
    if backups is None:
        secret_provider = InMemorySecretProvider()
        secret_provider.set(*SECRET_IDS["database"], SQLCIPHER_KEY)
        secret_provider.set(*SECRET_IDS["audit"], BACKUP_AUDIT_KEY)
        secret_provider.set(*SECRET_IDS["records"], BACKUP_RECORD_ROOT_KEY)
        secret_provider.set(*SECRET_IDS["backup"], BACKUP_LOCAL_SLOT_KEY)
        post_deletion_backups = PostDeletionBackupArchiveCreator(
            database=SqlDatabaseMaintenance(
                factory,
                snapshot_root=database.path.parent / "online-snapshots",
            ),
            keys=SecretProviderBackupKeyProvider(secret_provider, keys),
            catalog=backup_catalog,
            destination_resolver=lambda backup_id: (
                database.path.parent / "managed-backups" / f"{backup_id}.ttbk"
            ),
            content_indexer=SqlCipherBackupContentIndexer(),
            quarantine_dir=database.path.parent / "post-delete-quarantine",
        )
    service = ProfileDeletionService(
        source_integrity=SqlProfileDeletionSourceIntegrity(factory),
        sessions=SqlProfileSessionRevocations(factory, clock),
        profile_data=SqlProfileDataDestroyer(
            factory,
            clock,
            budget_guard=factory_budget_guard,
            closures=_profile_approval_closures(keys),
            subject_revocations=identity.subject_revocation_cascade,
        ),
        deletion_jobs=SqlProfileDeletionJobRepository(factory, clock),
        backups=backup_catalog,
        database=SqlDatabaseMaintenance(factory),
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
        post_deletion_backups=post_deletion_backups,
        action_results=SqlOneTimeActionResultStore(factory, clock=clock),
    )
    return factory, service


def _profile_delete_command_for(
    *,
    profile_id: UUID,
    household_id: UUID,
    actor_id: UUID,
    expected_version: int = 3,
) -> tuple[ProfileDeletionCommand, AuthContext]:
    proposal = _profile_proposal(
        action_name="profile.delete",
        profile_id=profile_id,
        household_id=household_id,
        actor_id=actor_id,
        expected_version=expected_version,
    )
    command = LifecycleActionCommandMapper(
        ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    ).profile_delete(proposal.draft, proposal.binding)
    return command, _auth(proposal.binding)


async def _stage_runtime_profile_delete(
    *,
    runtime: object,
    factory: AsyncUnitOfWorkFactory,
    keys: Task1IdentityKeyBundle,
    household_id: UUID,
    profile_id: UUID,
    session_id: UUID,
) -> StagedActionProposal:
    turn_id = uuid4()
    proposal_id = uuid4()
    idempotency_key = uuid4()
    parameters = profile_delete_parameters(profile_id=profile_id, expected_version=3)
    draft = ProfileActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="profile.delete",
        resource_type="profile",
        resource_id=profile_id,
        parameters_commitment=_commit_with(
            parameters,
            root=keys.action_parameters.root_key,
            key_id=keys.action_parameters.key_id,
        ),
        uncertainty_micros=0,
        expires_at=NOW + timedelta(minutes=10),
        idempotency_key=idempotency_key,
        subject_id=profile_id,
        expected_version=3,
    )
    context = ProposalContext(
        household_id=household_id,
        subject_id=profile_id,
        actor_subject_id=profile_id,
        session_id=session_id,
        turn_id=turn_id,
    )
    source_receipts = AuditActionSourceReceiptService(
        chain_key_id=keys.audit_chain.key_id,
        chain_root=keys.audit_chain.root_key,
        payload_key_id=keys.audit_payload.key_id,
        payload_root=keys.audit_payload.root_key,
        clock=_Clock(),
    )
    async with factory() as uow:
        source_receipt_id = await source_receipts.issue_in_uow(
            uow,
            context,
            origin="local",
        )
        await uow.commit()
    runtime.action_provenance.attach_local(  # type: ignore[attr-defined]
        draft,
        context,
        source_receipt_id=source_receipt_id,
        origin="local",
    )
    return await runtime.action_proposals.stage(draft, context)  # type: ignore[attr-defined]


async def _stage_runtime_profile_export(
    *,
    runtime: object,
    factory: AsyncUnitOfWorkFactory,
    keys: Task1IdentityKeyBundle,
    household_id: UUID,
    profile_id: UUID,
    session_id: UUID,
    expires_at: datetime = NOW + timedelta(minutes=10),
) -> StagedActionProposal:
    turn_id = uuid4()
    proposal_id = uuid4()
    idempotency_key = uuid4()
    parameters = profile_export_parameters(profile_id=profile_id, expected_version=3)
    draft = ProfileActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name="profile.export",
        resource_type="profile",
        resource_id=profile_id,
        parameters_commitment=_commit_with(
            parameters,
            root=keys.action_parameters.root_key,
            key_id=keys.action_parameters.key_id,
        ),
        uncertainty_micros=0,
        expires_at=expires_at,
        idempotency_key=idempotency_key,
        subject_id=profile_id,
        expected_version=3,
    )
    context = ProposalContext(
        household_id=household_id,
        subject_id=profile_id,
        actor_subject_id=profile_id,
        session_id=session_id,
        turn_id=turn_id,
    )
    source_receipts = AuditActionSourceReceiptService(
        chain_key_id=keys.audit_chain.key_id,
        chain_root=keys.audit_chain.root_key,
        payload_key_id=keys.audit_payload.key_id,
        payload_root=keys.audit_payload.root_key,
        clock=_Clock(),
    )
    async with factory() as uow:
        source_receipt_id = await source_receipts.issue_in_uow(
            uow,
            context,
            origin="local",
        )
        await uow.commit()
    runtime.action_provenance.attach_local(  # type: ignore[attr-defined]
        draft,
        context,
        source_receipt_id=source_receipt_id,
        origin="local",
    )
    return await runtime.action_proposals.stage(draft, context)  # type: ignore[attr-defined]


def _profile_approval_signer(keys: Task1IdentityKeyBundle) -> ApprovalEvidenceCommitments:
    return ApprovalEvidenceCommitments(PrivateCommitmentService(keys.action_parameters))


def _profile_approval_closures(keys: Task1IdentityKeyBundle) -> ApprovalClosureHistory:
    signer = _profile_approval_signer(keys)
    return ApprovalClosureHistory(
        evidence=ApprovalEvidenceRepository(commitments=signer),
        commitments=signer,
    )


def _profile_approval_request(
    database: _LifecycleDatabase,
    keys: Task1IdentityKeyBundle,
    namespace: str,
    request_id: UUID,
) -> ApprovalRequestEvidence:
    with database.engine.connect() as connection:
        payload, key_id, mac = connection.exec_driver_sql(
            f"SELECT payload,key_id,mac FROM {namespace}_approval_request_evidence "
            "WHERE request_id=? AND request_version=1",
            (str(request_id),),
        ).one()
    request = _profile_approval_signer(keys).open_request(
        SealedApprovalEvidence(
            payload,
            CommitmentValue("HMAC-SHA-256", key_id, mac),
        )
    )
    assert request.key == ApprovalRequestKey(namespace, request_id, 1)
    return request


def _profile_approval_event_rows(
    database: _LifecycleDatabase,
    namespace: str,
    request_id: UUID,
):
    with database.engine.connect() as connection:
        return tuple(
            tuple(row)
            for row in connection.exec_driver_sql(
                f"SELECT request_id,request_version,record_kind,payload,key_id,mac "
                f"FROM {namespace}_approval_event_evidence WHERE request_id=? "
                "ORDER BY record_kind",
                (str(request_id),),
            )
        )


def _open_profile_event(
    keys: Task1IdentityKeyBundle,
    namespace: str,
    request_id: UUID,
    row,
) -> ApprovalClosureEvidence | ApprovalDecisionEvidence:
    raw_id, version, kind, payload, key_id, mac = row
    assert raw_id == str(request_id) and version == 1
    sealed = SealedApprovalEvidence(
        payload,
        CommitmentValue("HMAC-SHA-256", key_id, mac),
    )
    signer = _profile_approval_signer(keys)
    value = signer.open_closure(sealed) if kind == "closure" else signer.open_decision(sealed)
    assert value.key == ApprovalRequestKey(namespace, request_id, 1)
    return value


async def _stage_runtime_profile_memory(
    *,
    runtime: object,
    keys: Task1IdentityKeyBundle,
    household_id: UUID,
    profile_id: UUID,
    session_id: UUID,
    expires_at: datetime = NOW + timedelta(minutes=10),
):
    draft = MemoryProposalDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        operation="create",
        household_id=household_id,
        subject_id=profile_id,
        session_id=session_id,
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        content=PreferenceContent(
            category="voice",
            key="detail",
            value="brief",
            strength_micros=900_000,
        ),
        audience=MemoryAudience.SUBJECT_PRIVATE,
        target_memory_id=None,
        expected_version=None,
        sensitivity=Sensitivity.PERSONAL,
        confidence_micros=900_000,
        reason="pending profile-deletion inventory",
        claim_commitment=_commit_with(
            {"profile_memory": str(profile_id)},
            root=keys.action_parameters.root_key,
            key_id=keys.action_parameters.key_id,
        ),
        source_receipt_ids=(uuid4(),),
        expires_at=expires_at,
    )
    context = ProposalContext(
        household_id=household_id,
        subject_id=profile_id,
        actor_subject_id=profile_id,
        session_id=session_id,
        turn_id=draft.turn_id,
    )
    return await runtime.memory_proposals.stage(draft, context)  # type: ignore[attr-defined]


async def _record_accepted_profile_action(
    *,
    factory: AsyncUnitOfWorkFactory,
    authentication: object,
    keys: Task1IdentityKeyBundle,
    staged: StagedActionProposal,
) -> UUID:
    grant_id = await _passkey_grant_for_action(
        authentication=authentication,
        staged=staged,
        subject_id=staged.validated.binding.subject_id,
    )
    signer = _profile_approval_signer(keys)
    history = AcceptedActionApprovalHistory(
        evidence=ApprovalEvidenceRepository(commitments=signer),
        commitments=signer,
    )
    async with factory() as uow:
        auth = await authentication.consume_in_uow(
            uow,
            grant_id,
            staged.validated.binding,
        )
        claim, created = await uow.action_execution_claims.claim(
            proposal_id=staged.proposal_id,
            grant_id=grant_id,
            provider_name="lifecycle",
            now=auth.consumed_at,
        )
        assert created
        await history.record_accepted_action_in_uow(
            uow,
            proposal=staged,
            auth=auth,
            claim_id=claim.claim_id,
            receipt_id=None,
            enrollment_id=None,
        )
        await uow.commit()
    return claim.claim_id


_PROFILE_CLOSURE_ROLLBACK_TABLES = (
    "subjects",
    "current_owner_authority",
    "sessions",
    "consent_receipts",
    "enrollment_sessions",
    "biometric_templates",
    "auth_credentials",
    "authentication_challenges",
    "authentication_grants",
    "admin_sessions",
    "idempotency_receipts",
    "action_proposals",
    "action_execution_claims",
    "action_receipts",
    "action_approval_request_evidence",
    "action_approval_event_evidence",
    "memory_records",
    "memory_proposals",
    "memory_approval_request_evidence",
    "memory_approval_event_evidence",
    "timers",
    "runtime_settings",
    "budget_reservations",
    "audit_receipts",
    "audit_segments",
)


def _profile_closure_snapshot(database: _LifecycleDatabase):
    with database.engine.connect() as connection:
        return {
            table: tuple(
                sorted(
                    (tuple(row) for row in connection.exec_driver_sql(f"SELECT * FROM {table}")),
                    key=repr,
                )
            )
            for table in _PROFILE_CLOSURE_ROLLBACK_TABLES
        }


async def _profile_closure_scenario(database: _LifecycleDatabase):
    household_id, profile_id, session_id = uuid4(), uuid4(), uuid4()
    _seed_deletion_inventory(
        database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
        session_id=session_id,
        profile_class="owner",
        include_announcing_timer=True,
    )
    keys = _task1_test_keys()
    clock = _MutableClock(NOW)
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        database.engine, clock, keys
    )
    try:
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            action_authorities_installed=True,
        )
        runtime = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)),
                "budget-evidence-v1",
                clock,
            ),
        )
        deletion = await _stage_runtime_profile_delete(
            runtime=runtime,
            factory=factory,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
        )
        action = await _stage_runtime_profile_export(
            runtime=runtime,
            factory=factory,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
        )
        memory = await _stage_runtime_profile_memory(
            runtime=runtime,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
        )
        command = LifecycleActionCommandMapper(
            ActionParameterBindingVerifier(
                keys.action_parameters.root_key,
                key_id=keys.action_parameters.key_id,
            )
        ).profile_delete(deletion.validated.draft, deletion.validated.binding)
        auth = _auth(deletion.validated.binding)
        await SqlProfileDeletionJobRepository(factory, clock).begin_or_resume(command, auth)
        return (
            factory,
            clock,
            profile_id,
            deletion,
            action,
            memory,
            auth,
            identity,
            factory_budget_guard,
        )
    except BaseException as error:
        try:
            await factory.aclose()
        except BaseException as cleanup_error:
            error.add_note(
                "additional profile closure scenario cleanup failure: "
                f"{type(cleanup_error).__name__}: {cleanup_error}"
            )
        raise


async def _passkey_grant_for_action(
    *,
    authentication: object,
    staged: StagedActionProposal,
    subject_id: UUID,
) -> UUID:
    challenge = await authentication.start(
        AuthenticationRequest(
            subject_id=subject_id,
            binding=staged.validated.binding,
            requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        )
    )
    grant = await authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response=OWNER_PASSKEY_SECRET,
            occurred_at=NOW,
        )
    )
    return grant.grant_id


async def _consumed_auth_for_action(
    *,
    factory: AsyncUnitOfWorkFactory,
    authentication: object,
    staged: StagedActionProposal,
    grant_id: UUID,
) -> AuthContext:
    async with factory() as uow:
        auth = await authentication.require_consumed_context_in_uow(  # type: ignore[attr-defined]
            uow,
            grant_id,
            staged.validated.binding,
        )
        await uow.rollback()
    assert type(auth) is AuthContext
    return auth


def _profile_proposal(
    *,
    action_name: Literal["profile.export", "profile.delete"],
    profile_id: UUID,
    household_id: UUID,
    actor_id: UUID,
    expected_version: int = 3,
) -> ValidatedActionProposal:
    proposal_id = uuid4()
    idempotency_key = uuid4()
    parameters = (
        profile_delete_parameters(profile_id=profile_id, expected_version=expected_version)
        if action_name == "profile.delete"
        else profile_export_parameters(profile_id=profile_id, expected_version=expected_version)
    )
    binding = _binding(
        household_id=household_id,
        proposal_id=proposal_id,
        idempotency_key=idempotency_key,
        action_name=action_name,
        resource_type="profile",
        resource_id=profile_id,
        actor_id=actor_id,
        parameters=parameters,
    )
    draft = ProfileActionDraft(
        proposal_id=proposal_id,
        schema_version="1.0",
        action_name=action_name,
        resource_type="profile",
        resource_id=profile_id,
        parameters_commitment=binding.parameter_commitment,
        uncertainty_micros=0,
        expires_at=NOW + timedelta(minutes=10),
        idempotency_key=idempotency_key,
        subject_id=profile_id,
        expected_version=expected_version,
    )
    return ValidatedActionProposal(
        draft=draft,
        binding=binding,
        resource_scope=f"profile:{profile_id}",
        required_assurance="passkey_verified",
    )


def _provider(
    *,
    memory_repository: _MemoryRepository | None = None,
    deletion_service: _DeletionService | ProfileDeletionService | None = None,
    receipts: _ReceiptFactory | None = None,
    profile_source: _ProfileBundleSource | None = None,
    profile_export_writer: ProfileExportArchiveWriterPort | None = None,
    profile_export_verifier: object | None = None,
) -> LifecycleExternalActionProvider:
    parameter_verifier = ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    record = memory_repository or _MemoryRepository(_memory_record())
    memory_exports = MemoryExportService(
        projector=record,
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=parameter_verifier,
        clock=_Clock(),
    )
    profile_exports = ProfileExportService(
        profiles=profile_source or _ProfileBundleSource(),
        archive_writer=profile_export_writer or _SyntheticProfileExportWriter(),
        archive_verifier=profile_export_verifier or _profile_export_verifier(),
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=parameter_verifier,
        clock=_Clock(),
    )
    return LifecycleExternalActionProvider(
        memory_exports=memory_exports,
        profile_exports=profile_exports,
        profile_deletions=deletion_service or _DeletionService(),
        command_mapper=LifecycleActionCommandMapper(parameter_verifier),
        receipts=receipts or _ReceiptFactory(),
    )


class _ProfileExportKeys:
    async def required_profile_export_data_key_bundle(
        self,
    ) -> BackupKeyBundle:
        return BackupKeyBundle(
            local_slot_key=BACKUP_LOCAL_SLOT_KEY,
            archive_key=b"E" * 32,
        )


class _NoRecoveryRecipients:
    async def active_recipients(self) -> tuple[BackupRecipient, ...]:
        return ()


class _UnsupportedRecoveryRecipients:
    async def active_recipients(self) -> tuple[BackupRecipient, ...]:
        private = b"R" * 32
        public = bytes(
            x25519.X25519PrivateKey.from_private_bytes(private)
            .public_key()
            .public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
        )
        return (BackupRecipient.x25519("owner-recovery", "recovery-v1", public),)


class _ProfileExportVerifierIdentityProvider:
    def __init__(self, key: bytes = BACKUP_LOCAL_SLOT_KEY) -> None:
        self._key = key
        self.calls = 0

    async def local_profile_export_identity(self) -> BackupIdentity:
        self.calls += 1
        return BackupIdentity.local_slot("local-slot", "local-slot-v1", self._key)


def _profile_export_verifier(
    key: bytes = BACKUP_LOCAL_SLOT_KEY,
) -> ProfileExportTtbkVerifier:
    return ProfileExportTtbkVerifier(_ProfileExportVerifierIdentityProvider(key))


class _SyntheticProfileExportWriter:
    def __init__(self) -> None:
        self.calls: list[Mapping[str, object]] = []

    async def write_profile_export(
        self,
        *,
        proposal_id: UUID,
        profile_id: UUID,
        profile_version: int,
        document: Mapping[str, object],
    ) -> ProfileExportArtifact:
        self.calls.append(document)
        return _valid_profile_export_artifact(document)


class _MemoryOnlyBackupWriter:
    calls: list[bytes] = []

    def __init__(self, destination: Path) -> None:
        self._destination = destination

    def write_payload_bytes(
        self,
        plaintext: bytes,
        recipients: Sequence[BackupRecipient],
        key_bundle: BackupKeyBundle,
        *,
        max_plaintext_bytes: int,
    ) -> tuple[BackupManifest, bytes]:
        assert recipients
        assert type(key_bundle) is BackupKeyBundle
        assert len(plaintext) <= max_plaintext_bytes
        assert self._destination.name == "profile-export-payload-only.ttbk"
        self.calls.append(plaintext)
        return BackupWriter(Path("memory-only-unused.ttbk")).write_payload_bytes(
            plaintext,
            (BackupRecipient.local_slot("local-slot", "local-slot-v1"),),
            BackupKeyBundle(local_slot_key=BACKUP_LOCAL_SLOT_KEY, archive_key=b"E" * 32),
            max_plaintext_bytes=1_048_576,
        )


class _MaliciousProfileExportWriter:
    def __init__(self, artifact_factory: Callable[[Mapping[str, object]], object]) -> None:
        self._artifact_factory = artifact_factory
        self.calls = 0

    async def write_profile_export(
        self,
        *,
        proposal_id: UUID,
        profile_id: UUID,
        profile_version: int,
        document: Mapping[str, object],
    ) -> object:
        del proposal_id, profile_id, profile_version
        self.calls += 1
        return self._artifact_factory(document)


class _CountingProfileExportVerifier:
    def __init__(self) -> None:
        self.calls = 0

    async def verify_profile_export(
        self,
        *,
        payload: bytes,
        expected_plaintext: bytes,
        manifest: BackupManifest,
    ) -> BackupManifest:
        del payload, expected_plaintext, manifest
        self.calls += 1
        raise AssertionError("profile export verifier must not be reached")


def _valid_profile_export_artifact(document: Mapping[str, object]) -> ProfileExportArtifact:
    payload = json.dumps(
        document,
        allow_nan=False,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    manifest, archive = BackupWriter(Path("profile-export-test-unused.ttbk")).write_payload_bytes(
        payload,
        (BackupRecipient.local_slot("local-slot", "local-slot-v1"),),
        BackupKeyBundle(local_slot_key=BACKUP_LOCAL_SLOT_KEY, archive_key=b"E" * 32),
        max_plaintext_bytes=1_048_576,
    )
    return ProfileExportArtifact(payload=archive, manifest=manifest)


def _profile_export_first_chunk_ciphertext_bounds(payload: bytes) -> tuple[int, int]:
    assert payload[:5] == b"TTBK1"
    header_length = int.from_bytes(payload[5:9], "big")
    offset = 9 + header_length
    chunk_length = int.from_bytes(payload[offset : offset + 4], "big")
    start = offset + 4
    return start, start + chunk_length


def _flip_profile_export_first_chunk_ciphertext(payload: bytes) -> bytes:
    start, _end = _profile_export_first_chunk_ciphertext_bounds(payload)
    mutated = bytearray(payload)
    mutated[start] ^= 0x01
    return bytes(mutated)


def _flip_profile_export_first_chunk_tag(payload: bytes) -> bytes:
    _start, end = _profile_export_first_chunk_ciphertext_bounds(payload)
    mutated = bytearray(payload)
    mutated[end - 1] ^= 0x01
    return bytes(mutated)


def _tamper_profile_export_header_authentication(payload: bytes) -> bytes:
    assert payload[:5] == b"TTBK1"
    header_length = int.from_bytes(payload[5:9], "big")
    header_end = 9 + header_length
    parsed = json.loads(payload[9:header_end])
    assert type(parsed) is dict
    authentication = parsed["header_authentication"]
    assert type(authentication) is dict
    tag_b64 = authentication["tag_b64"]
    assert type(tag_b64) is str
    tag = bytearray(base64.b64decode(tag_b64))
    tag[-1] ^= 0x01
    authentication["tag_b64"] = base64.b64encode(tag).decode("ascii")
    changed_header = canonical_mapping_bytes(parsed)
    return b"TTBK1" + len(changed_header).to_bytes(4, "big") + changed_header + payload[header_end:]


def _profile_export_artifact_with_mutated_payload(
    document: Mapping[str, object],
    mutate: Callable[[bytes], bytes],
) -> ProfileExportArtifact:
    artifact = _valid_profile_export_artifact(document)
    return replace(artifact, payload=mutate(artifact.payload))


def _profile_export_writer(root: Path) -> ProfileExportTtbkWriter:
    return ProfileExportTtbkWriter(
        root=root,
        keys=_ProfileExportKeys(),
        recipients=_NoRecoveryRecipients(),
        writer_factory=BackupWriter,
    )


def test_action_memory_lifecycle_readiness_fails_closed_without_injected_provider() -> None:
    registry = ActionProviderRegistry()

    with pytest.raises(RuntimeError, match="lifecycle_external_provider_required"):
        require_lifecycle_external_action_provider_ready(registry)

    for name in ("memory.export", "profile.export", "profile.delete"):
        with pytest.raises(PermissionError, match="action_provider_not_registered"):
            registry.get(name)


def test_action_memory_installs_injected_lifecycle_provider_with_resume_policy() -> None:
    registry = ActionProviderRegistry()
    provider = _provider()

    installed = install_lifecycle_external_action_provider(registry, provider)
    require_lifecycle_external_action_provider_ready(registry)

    assert installed is provider
    for name in ("memory.export", "profile.export", "profile.delete"):
        registration = registry.get(name)
        assert registration.effect_kind == "external_post_commit"
        assert registration.replay_policy == "idempotent_resume"
        assert registration.provider_name == "lifecycle"


@pytest.mark.asyncio
async def test_one_time_action_result_store_uses_opaque_exactly_once_tokens() -> None:
    clock = _MutableClock(NOW)
    store = OneTimeActionResultStore(clock=clock, token_factory=lambda: "opaque-token")
    result = _action_result()
    auth = _result_auth(
        proposal_id=result.proposal_id,
        subject_id=result.subject_id,
        idempotency_key=result.idempotency_key,
    )

    published = await store.publish_once(result)

    assert published.token == "opaque-token"
    assert str(published.proposal_id) not in published.token
    assert str(published.result_id) not in published.token
    assert published.cache_control == "no-store"
    first = await store.consume_authenticated_once(published.token, auth)
    assert first.result_id == published.result_id
    with pytest.raises(PermissionError, match="action_result_consumed"):
        await store.consume_authenticated_once(published.token, auth)


@pytest.mark.asyncio
async def test_one_time_action_result_store_allows_only_one_concurrent_consumer() -> None:
    clock = _MutableClock(NOW)
    store = OneTimeActionResultStore(clock=clock, token_factory=lambda: "concurrent-token")
    result = await store.publish_once(_action_result())
    auth = _result_auth(
        proposal_id=result.proposal_id,
        subject_id=result.subject_id,
        idempotency_key=result.idempotency_key,
    )

    outcomes = await asyncio.gather(
        store.consume_authenticated_once(result.token, auth),
        store.consume_authenticated_once(result.token, auth),
        return_exceptions=True,
    )

    assert sum(type(outcome) is ActionResult for outcome in outcomes) == 1
    assert sum(isinstance(outcome, PermissionError) for outcome in outcomes) == 1


@pytest.mark.asyncio
async def test_action_result_duplicate_idempotency_returns_original_handle() -> None:
    store = OneTimeActionResultStore(clock=_MutableClock(NOW), token_factory=lambda: "idem-token")
    proposal_id = uuid4()
    idempotency_key = uuid4()
    subject_id = uuid4()
    first = await store.publish_once(
        _action_result(
            proposal_id=proposal_id,
            idempotency_key=idempotency_key,
            subject_id=subject_id,
        )
    )

    duplicate = await store.publish_once(
        _action_result(
            proposal_id=proposal_id,
            idempotency_key=idempotency_key,
            subject_id=subject_id,
            filename="changed.json",
        )
    )

    assert duplicate.token == first.token
    assert duplicate.result_id == first.result_id
    assert duplicate.filename == first.filename
    assert duplicate.document == first.document


@pytest.mark.asyncio
async def test_action_result_store_sanitizes_filename_and_content_disposition() -> None:
    store = OneTimeActionResultStore(clock=_MutableClock(NOW), token_factory=lambda: "name-token")
    published = await store.publish_once(
        _action_result(filename='../../evil\r\nSet-Cookie: session=leak";x.json')
    )

    assert "\r" not in published.filename
    assert "\n" not in published.filename
    assert "/" not in published.filename
    assert "\\" not in published.filename
    assert '"' not in published.filename
    assert published.filename.endswith(".json")
    assert published.content_disposition.startswith("attachment; filename=")
    assert "\r" not in published.content_disposition
    assert "\n" not in published.content_disposition
    assert "Set-Cookie" not in published.content_disposition


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method_name",
    ("cancel_for_logout", "cancel_for_privacy_activation", "cancel_for_disconnect"),
)
async def test_action_result_store_cancels_for_logout_privacy_and_disconnect(
    method_name: str,
) -> None:
    store = OneTimeActionResultStore(clock=_MutableClock(NOW), token_factory=lambda: method_name)
    result = await store.publish_once(_action_result())
    auth = _result_auth(
        proposal_id=result.proposal_id,
        subject_id=result.subject_id,
        idempotency_key=result.idempotency_key,
    )

    cancelled = await getattr(store, method_name)(result.subject_id)

    assert cancelled == (result.token,)
    with pytest.raises(PermissionError, match="action_result_cancelled"):
        await store.consume_authenticated_once(result.token, auth)


@pytest.mark.asyncio
async def test_action_result_store_cleans_expired_orphaned_results() -> None:
    clock = _MutableClock(NOW)
    store = OneTimeActionResultStore(clock=clock, token_factory=lambda: "expired-token")
    result = await store.publish_once(_action_result(expires_at=NOW + timedelta(seconds=1)))
    auth = _result_auth(
        proposal_id=result.proposal_id,
        subject_id=result.subject_id,
        idempotency_key=result.idempotency_key,
    )
    clock.advance(timedelta(seconds=2))

    expired = await store.cleanup_orphaned_results(limit=10)

    assert expired == (result.token,)
    with pytest.raises(PermissionError, match="action_result_expired"):
        await store.consume_authenticated_once(result.token, auth)


@pytest.mark.asyncio
async def test_action_result_store_drops_private_payload_and_proposal_link_after_consume() -> None:
    grant_id = uuid4()
    receipt_id = uuid4()
    store = OneTimeActionResultStore(
        clock=_MutableClock(NOW),
        token_factory=lambda: "terminal-token",
        tombstone_limit=8,
    )
    result = await store.publish_once(
        _action_result(
            grant_id=grant_id,
            receipt_id=receipt_id,
            document={"private_profile_payload": "super-private-profile-bytes"},
        )
    )
    assert result.token is not None
    auth = _result_auth(
        proposal_id=result.proposal_id,
        subject_id=result.subject_id,
        idempotency_key=result.idempotency_key,
        grant_id=grant_id,
    )

    consumed = await store.consume_authenticated_once(
        result.token,
        auth,
        receipt=_receipt_for_result(result),
    )

    assert consumed.document["private_profile_payload"] == "super-private-profile-bytes"
    assert result.proposal_id not in store._tokens_by_proposal
    assert store._entries_by_token[result.token].result is None
    tombstone = store._proposal_tombstones[result.proposal_id]
    assert tombstone.state == "consumed"
    assert tombstone.result_id == result.result_id
    assert "super-private-profile-bytes" not in repr(store._entries_by_token[result.token])
    with pytest.raises(PermissionError, match="action_result_consumed"):
        await store.publish_once(
            _action_result(
                proposal_id=result.proposal_id,
                idempotency_key=result.idempotency_key,
                subject_id=result.subject_id,
                document={"private_profile_payload": "duplicate-private-bytes"},
            )
        )


@pytest.mark.asyncio
async def test_action_result_store_bounds_terminal_tombstones_without_private_payloads() -> None:
    tokens = iter(("tombstone-1", "tombstone-2", "tombstone-3"))
    store = OneTimeActionResultStore(
        clock=_MutableClock(NOW),
        token_factory=lambda: next(tokens),
        tombstone_limit=2,
    )

    for index in range(3):
        result = await store.publish_once(
            _action_result(document={"private_profile_payload": f"private-payload-{index}"})
        )
        await store.cancel_for_logout(result.subject_id)

    assert store._tokens_by_proposal == {}
    assert len(store._entries_by_token) == 2
    assert len(store._proposal_tombstones) == 2
    retained_metadata = repr((store._entries_by_token, store._proposal_tombstones))
    assert "private-payload-0" not in retained_metadata
    assert "private-payload-1" not in retained_metadata
    assert "private-payload-2" not in retained_metadata


@pytest.mark.asyncio
async def test_sql_action_result_store_replays_publish_before_finalize_after_restart(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    proposal_id = uuid4()
    idempotency_key = uuid4()
    actor_id = uuid4()
    grant_id = uuid4()
    household_id = uuid4()
    receipt_id = uuid4()
    first_clock = _MutableClock(NOW)
    first_factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    first_store = SqlOneTimeActionResultStore(
        first_factory,
        clock=first_clock,
        token_factory=lambda: "first-token-00000000000000000000",
    )
    result_without_receipt = _action_result(
        proposal_id=proposal_id,
        idempotency_key=idempotency_key,
        subject_id=actor_id,
        grant_id=grant_id,
        receipt_id=receipt_id,
        document={"private_profile_payload": "recoverable-until-consume"},
    )
    receipt = _receipt_for_result(result_without_receipt, household_id=household_id)
    result = replace(result_without_receipt, receipt=receipt)
    auth = _result_auth(
        proposal_id=proposal_id,
        subject_id=actor_id,
        idempotency_key=idempotency_key,
        grant_id=grant_id,
        household_id=household_id,
    )
    _seed_live_action_result_profile(
        lifecycle_database,
        household_id=household_id,
        profile_id=actor_id,
    )
    try:
        published = await first_store.publish_once(result)
    finally:
        await first_factory.aclose()

    restarted_factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    restarted_store = SqlOneTimeActionResultStore(
        restarted_factory,
        clock=_MutableClock(NOW),
        token_factory=lambda: "recovered-token-0000000000000000",
    )
    try:
        duplicate_candidate = _action_result(
            proposal_id=proposal_id,
            idempotency_key=idempotency_key,
            subject_id=actor_id,
            grant_id=grant_id,
            receipt_id=uuid4(),
            document={"private_profile_payload": "new-duplicate-body-must-not-win"},
        )
        duplicate = await restarted_store.publish_once(
            replace(
                duplicate_candidate,
                receipt=_receipt_for_result(duplicate_candidate, household_id=household_id),
            )
        )
        recovered = await restarted_store.recover_token_for_receipt(receipt, auth)
        consumed = await restarted_store.consume_authenticated_once(
            recovered.token,
            auth,
            receipt=receipt,
        )
    finally:
        await restarted_factory.aclose()

    assert published.token == "first-token-00000000000000000000"
    assert duplicate.receipt == receipt
    assert duplicate.receipt_id == receipt.receipt_id
    assert duplicate.result_id == published.result_id
    assert duplicate.token == "first-token-00000000000000000000"
    assert recovered.receipt == receipt
    assert recovered.token == "first-token-00000000000000000000"
    assert recovered.content_disposition == 'attachment; filename="profile-export.json"'
    assert consumed.document["private_profile_payload"] == "recoverable-until-consume"


@pytest.mark.asyncio
async def test_sql_action_result_store_enforces_auth_expiry_single_use_and_payload_cleanup(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    clock = _MutableClock(NOW)
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    store = SqlOneTimeActionResultStore(
        factory,
        clock=clock,
        token_factory=lambda: "auth-token-000000000000000000000",
    )
    proposal_id = uuid4()
    idempotency_key = uuid4()
    actor_id = uuid4()
    grant_id = uuid4()
    household_id = uuid4()
    result_without_receipt = _action_result(
        proposal_id=proposal_id,
        idempotency_key=idempotency_key,
        subject_id=actor_id,
        grant_id=grant_id,
        receipt_id=uuid4(),
        document={"private_profile_payload": "delete-me-after-consume"},
        expires_at=NOW + timedelta(seconds=5),
    )
    receipt = _receipt_for_result(result_without_receipt, household_id=household_id)
    result = replace(result_without_receipt, receipt=receipt)
    auth = _result_auth(
        proposal_id=proposal_id,
        subject_id=actor_id,
        idempotency_key=idempotency_key,
        grant_id=grant_id,
        household_id=household_id,
    )
    wrong_actor_auth = _result_auth(
        proposal_id=proposal_id,
        subject_id=uuid4(),
        idempotency_key=idempotency_key,
        grant_id=grant_id,
        household_id=household_id,
    )
    _seed_live_action_result_profile(
        lifecycle_database,
        household_id=household_id,
        profile_id=actor_id,
    )
    try:
        published = await store.publish_once(result)
        with pytest.raises(PermissionError, match="action_result_auth_mismatch"):
            await store.consume_authenticated_once(
                published.token, wrong_actor_auth, receipt=receipt
            )
        with pytest.raises(PermissionError, match="action_result_receipt_mismatch"):
            await store.consume_authenticated_once(
                published.token,
                auth,
                receipt=receipt.model_copy(update={"action_name": "profile.delete"}),
            )

        consumed = await store.consume_authenticated_once(published.token, auth, receipt=receipt)
        with pytest.raises(PermissionError, match="action_result_consumed"):
            await store.consume_authenticated_once(published.token, auth, receipt=receipt)
        with lifecycle_database.engine.connect() as connection:
            terminal_row = (
                connection.exec_driver_sql(
                    "SELECT state,document_json,token,token_sha256 FROM lifecycle_action_results "
                    "WHERE proposal_id=?",
                    (str(proposal_id),),
                )
                .mappings()
                .one()
            )

        expiring = replace(
            result,
            proposal_id=uuid4(),
            idempotency_key=uuid4(),
            result_id=uuid4(),
            token=None,
            receipt_id=uuid4(),
            receipt=None,
            expires_at=NOW + timedelta(seconds=1),
        )
        expiring_receipt = _receipt_for_result(expiring, household_id=household_id)
        expiring = replace(expiring, receipt=expiring_receipt)
        expired = await store.publish_once(expiring)
        clock.advance(timedelta(seconds=2))
        cleaned = await store.cleanup_orphaned_results(limit=10)
        with pytest.raises(PermissionError, match="action_result_expired"):
            await store.consume_authenticated_once(expired.token, auth, receipt=expiring_receipt)
        with lifecycle_database.engine.connect() as connection:
            retained = (
                connection.exec_driver_sql(
                    "SELECT state,document_json,token,token_sha256 FROM lifecycle_action_results "
                    "ORDER BY created_at,proposal_id",
                )
                .mappings()
                .all()
            )
    finally:
        await factory.aclose()

    assert consumed.document["private_profile_payload"] == "delete-me-after-consume"
    assert terminal_row["state"] == "consumed"
    assert terminal_row["document_json"] is None
    assert terminal_row["token"] is None
    assert terminal_row["token_sha256"] is None
    assert cleaned == (expired.token,)
    assert "delete-me-after-consume" not in repr(retained)
    assert all(row["document_json"] is None for row in retained)
    assert all(row["token"] is None for row in retained)
    assert all(row["token_sha256"] is None for row in retained)


@pytest.mark.asyncio
async def test_profile_export_coordinator_replay_recovers_sql_result_after_restart(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    session_id = uuid4()
    keys = _task1_test_keys()
    clock = _MutableClock(NOW)
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(
            connection,
            household_id=household_id,
            session_id=session_id,
            speaker_subject_id=profile_id,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="owner",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(profile_id), utc_storage(NOW)),
        )

    factory, factory_budget_guard = build_test_task1_accounting_factory(
        lifecycle_database.engine, clock, keys
    )
    try:
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            action_authorities_installed=True,
        )
        runtime = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)),
                "budget-evidence-v1",
                clock,
            ),
        )
        provider = build_sqlcipher_lifecycle_external_action_provider(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            receipts=runtime.action_receipts,
            action_results=runtime.action_results,
            memory_queries=runtime.memory_queries,
            subject_revocations=identity.subject_revocation_cascade,
            backups=_CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(lifecycle_database.path.parent),
        )
        install_lifecycle_external_action_provider(
            runtime.action_provider_registry,
            provider,
        )
        await LocalCredentialBootstrapService(
            identity.identity_services.authentication
        ).provision_credential(
            household_id=household_id,
            subject_id=profile_id,
            factor="passkey",
            capability="owner_admin",
            secret=OWNER_PASSKEY_SECRET,
        )
        staged = await _stage_runtime_profile_export(
            runtime=runtime,
            factory=factory,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
        )
        grant_id = await _passkey_grant_for_action(
            authentication=identity.identity_services.authentication,
            staged=staged,
            subject_id=profile_id,
        )

        receipt = await runtime.action_mutations.execute(staged.proposal_id, grant_id)
        auth = await _consumed_auth_for_action(
            factory=factory,
            authentication=identity.identity_services.authentication,
            staged=staged,
            grant_id=grant_id,
        )
        first_result = await runtime.action_results.recover_token_for_receipt(receipt, auth)
    finally:
        await factory.aclose()

    assert first_result.token is not None
    assert first_result.receipt == receipt
    assert first_result.profile_id == profile_id

    restarted_factory, restarted_factory_budget_guard = build_test_task1_accounting_factory(
        lifecycle_database.engine,
        clock,
        keys,
    )
    try:
        restarted_identity = build_task1_identity_container(
            restarted_factory,
            clock,
            keys,
            budget_guard=restarted_factory_budget_guard,
            action_authorities_installed=True,
        )
        restarted_runtime = build_sqlcipher_action_memory_runtime(
            restarted_factory,
            clock,
            keys,
            identity_services=restarted_identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)),
                "budget-evidence-v1",
                clock,
            ),
        )
        restarted_runtime.action_provider_registry.register_external(
            _ReplayForbiddenLifecycleProvider(),
            replay_policy="idempotent_resume",
        )

        replay = await restarted_runtime.action_mutations.execute(staged.proposal_id, grant_id)
        replay_auth = await _consumed_auth_for_action(
            factory=restarted_factory,
            authentication=restarted_identity.identity_services.authentication,
            staged=staged,
            grant_id=grant_id,
        )
        recovered = await restarted_runtime.action_results.recover_token_for_receipt(
            replay,
            replay_auth,
        )
        consumed = await restarted_runtime.action_results.consume_authenticated_once(
            recovered.token,
            replay_auth,
            receipt=replay,
        )
    finally:
        await restarted_factory.aclose()

    assert replay == receipt
    assert recovered.token == first_result.token
    assert consumed.result_id == first_result.result_id
    assert consumed.document["profile_id"] == str(profile_id)
    with lifecycle_database.engine.connect() as connection:
        terminal = (
            connection.exec_driver_sql(
                "SELECT state,document_json,token,token_sha256 FROM lifecycle_action_results "
                "WHERE proposal_id=?",
                (str(staged.proposal_id),),
            )
            .mappings()
            .one()
        )
    assert terminal == {
        "state": "consumed",
        "document_json": None,
        "token": None,
        "token_sha256": None,
    }


@pytest.mark.asyncio
async def test_memory_export_is_one_exact_projected_record_and_no_store() -> None:
    record = _memory_record()
    action_results = _ActionResults()
    memory_repository = _MemoryRepository(record)
    parameter_verifier = ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    memory_exports = MemoryExportService(
        projector=memory_repository,
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=parameter_verifier,
        clock=_Clock(),
    )
    provider = LifecycleExternalActionProvider(
        memory_exports=memory_exports,
        profile_exports=ProfileExportService(
            profiles=_ProfileBundleSource(),
            archive_writer=_SyntheticProfileExportWriter(),
            archive_verifier=_profile_export_verifier(),
            binding_verifier=ActionBindingVerifier(),
            parameter_verifier=parameter_verifier,
            clock=_Clock(),
        ),
        profile_deletions=_DeletionService(),
        command_mapper=LifecycleActionCommandMapper(parameter_verifier),
        receipts=_ReceiptFactory(),
    )
    proposal = _memory_export_proposal(record)
    completion = await provider.execute(proposal, _auth(proposal.binding))

    assert type(completion) is ExternalActionCompletion
    receipt = completion.receipt
    result = completion.result
    assert result is not None
    assert result.token is None
    assert result.content_disposition is None
    assert result.receipt == receipt
    assert result.receipt_id == receipt.receipt_id
    assert action_results.publish_once_calls == 0
    published = await action_results.publish_once(result)
    view = await action_results.consume_authenticated_once(receipt, _auth(proposal.binding))

    draft = proposal.draft
    assert type(draft) is MemoryActionDraft
    assert published is view
    assert view.cache_control == "no-store"
    assert view.media_type == "application/json"
    assert view.memory_id == draft.memory_id
    assert view.memory_version == draft.expected_version
    assert view.profile_id == draft.subject_id
    assert view.document["memories"] == (
        {
            "memory_id": str(record.memory_id),
            "version": record.version,
            "kind": "preference",
            "audience": "subject_private",
            "sensitivity": "personal",
            "content": record.content.model_dump(mode="json"),
        },
    )
    assert memory_repository.read_count == 1
    with pytest.raises(PermissionError, match="action_result_consumed"):
        await action_results.consume_authenticated_once(receipt, _auth(proposal.binding))


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["memory_id", "expected_version", "subject_id"])
async def test_memory_export_substitution_denies_before_memory_read(field: str) -> None:
    record = _memory_record()
    proposal = _memory_export_proposal(record)
    draft_updates: dict[str, object] = {}
    if field == "memory_id":
        replacement_id = uuid4()
        draft_updates = {"memory_id": replacement_id, "resource_id": replacement_id}
    elif field == "expected_version":
        draft_updates = {"expected_version": record.version + 1}
    elif field == "subject_id":
        draft_updates = {"subject_id": uuid4()}
    forged = proposal.model_copy(
        update={
            "draft": proposal.draft.model_copy(update=draft_updates),
            "binding": proposal.binding.model_copy(
                update={"resource_id": draft_updates.get("resource_id", record.memory_id)}
            ),
            "resource_scope": f"memory:{draft_updates.get('resource_id', record.memory_id)}",
        }
    )
    memory_repository = _MemoryRepository(record)

    with pytest.raises(PermissionError, match="action_parameter_commitment_mismatch"):
        await _provider(memory_repository=memory_repository).execute(
            forged,
            _auth(forged.binding),
        )

    assert memory_repository.read_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["subject_id", "expected_version", "resource_id"])
async def test_profile_export_substitution_denies_before_source_read(field: str) -> None:
    profile_id = uuid4()
    replacement_id = uuid4()
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=uuid4(),
        actor_id=uuid4(),
    )
    draft_updates: dict[str, object] = {}
    binding_updates: dict[str, object] = {}
    resource_scope = proposal.resource_scope
    if field == "subject_id":
        draft_updates = {"subject_id": replacement_id, "resource_id": replacement_id}
        binding_updates = {"resource_id": replacement_id}
        resource_scope = f"profile:{replacement_id}"
    elif field == "resource_id":
        draft_updates = {"resource_id": replacement_id}
        binding_updates = {"resource_id": replacement_id}
        resource_scope = f"profile:{replacement_id}"
    elif field == "expected_version":
        draft_updates = {"expected_version": 4}
    forged = proposal.model_copy(
        update={
            "draft": proposal.draft.model_copy(update=draft_updates),
            "binding": proposal.binding.model_copy(update=binding_updates),
            "resource_scope": resource_scope,
        }
    )
    source = _ProfileBundleSource()

    with pytest.raises(PermissionError):
        await _provider(profile_source=source).execute(forged, _auth(forged.binding))

    assert source.calls == []


@pytest.mark.asyncio
async def test_sql_memory_export_enforces_canonical_adult_projection_policy(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    subject_id = uuid4()
    other_adult_id = uuid4()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=subject_id,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=other_adult_id,
        )
    private_memory = await _create_lifecycle_memory(
        lifecycle_database,
        household_id=household_id,
        subject_id=subject_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
    )
    adult_memory = await _create_lifecycle_memory(
        lifecycle_database,
        household_id=household_id,
        subject_id=subject_id,
        audience=MemoryAudience.HOUSEHOLD_ADULTS,
    )
    factory, service, _store = _sql_memory_export_service(
        lifecycle_database,
        clock=_Clock(),
    )
    try:
        with pytest.raises(PermissionError, match="memory_export_not_authorized"):
            await _execute_memory_export(
                service,
                private_memory,
                actor_id=other_adult_id,
            )

        self_result = await _execute_memory_export(
            service,
            private_memory,
            actor_id=subject_id,
        )
        adult_result = await _execute_memory_export(
            service,
            adult_memory,
            actor_id=other_adult_id,
        )
    finally:
        await factory.aclose()

    assert self_result.memory_id == private_memory.memory_id
    assert adult_result.memory_id == adult_memory.memory_id


@pytest.mark.asyncio
async def test_sql_memory_export_requires_guardian_and_child_durable_consent(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    guardian_id = uuid4()
    unrelated_adult_id = uuid4()
    child_id = uuid4()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=guardian_id,
            profile_class="adult",
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=unrelated_adult_id,
            profile_class="adult",
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=child_id,
            profile_class="k2",
            guardian_id=guardian_id,
            guardian_generation=7,
        )
    child_memory = _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.GUARDIAN_CHILD,
    )
    consent_verifier = _DetachedChildMemoryConsentVerifier(lifecycle_database, household_id)
    factory, service, _store = _sql_memory_export_service(
        lifecycle_database,
        clock=_Clock(),
        child_memory_consents=consent_verifier,
    )
    try:
        with pytest.raises(PermissionError, match="memory_export_not_authorized"):
            await _execute_memory_export(
                service,
                child_memory,
                actor_id=unrelated_adult_id,
            )
        with pytest.raises(PermissionError, match="memory_export_not_authorized"):
            await _execute_memory_export(service, child_memory, actor_id=guardian_id)

        with lifecycle_database.engine.begin() as connection:
            _insert_child_memory_consent(
                connection,
                household_id=household_id,
                child_id=child_id,
                guardian_id=guardian_id,
                guardian_generation=7,
            )
        # Consent alone cannot authorize a legacy row without approved record evidence.
        with pytest.raises(PermissionError, match="memory_export_not_authorized"):
            await _execute_memory_export(service, child_memory, actor_id=guardian_id)
    finally:
        await factory.aclose()

    assert consent_verifier.calls == 0


@pytest.mark.asyncio
async def test_lifecycle_export_completion_replay_candidate_is_not_published_by_provider() -> None:
    record = _memory_record()
    store = OneTimeActionResultStore(
        clock=_MutableClock(NOW),
        token_factory=lambda: "replay-token",
    )
    proposal = _memory_export_proposal(record)
    provider = _provider(memory_repository=_MemoryRepository(record))
    auth = _auth(proposal.binding)

    first = await provider.execute(proposal, auth)
    second = await provider.execute(proposal, auth)

    assert type(first) is ExternalActionCompletion
    assert type(second) is ExternalActionCompletion
    assert first.result is not None
    assert second.result is not None
    assert first.result.token is None
    assert second.result.token is None
    assert first.result.receipt == first.receipt
    assert second.result.receipt == second.receipt
    assert store._entries_by_token == {}


@pytest.mark.asyncio
async def test_profile_export_rejects_unapproved_fields_before_archive_write() -> None:
    profile_id = uuid4()
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=uuid4(),
        actor_id=uuid4(),
    )
    writer = _SyntheticProfileExportWriter()

    with pytest.raises(PermissionError, match="profile_export_document_unapproved_field"):
        await _provider(
            profile_source=_UnsafeProfileBundleSource(),
            profile_export_writer=writer,
        ).execute(proposal, _auth(proposal.binding))

    assert writer.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("mismatch", ("profile_id", "household_id", "profile_version"))
async def test_profile_export_rejects_source_binding_mismatch_before_archive_write(
    mismatch: Literal["profile_id", "household_id", "profile_version"],
) -> None:
    profile_id = uuid4()
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=uuid4(),
        actor_id=uuid4(),
    )
    writer = _SyntheticProfileExportWriter()
    verifier = _CountingProfileExportVerifier()

    with pytest.raises(PermissionError, match="profile_export_source_binding_mismatch"):
        await _provider(
            profile_source=_MismatchedProfileBundleSource(mismatch),
            profile_export_writer=writer,
            profile_export_verifier=verifier,
        ).execute(proposal, _auth(proposal.binding))

    assert writer.calls == []
    assert verifier.calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "artifact_factory",
    (
        lambda document: ProfileExportArtifact(
            payload=b"TTBK1",
            manifest=_valid_profile_export_artifact(document).manifest,
        ),
        lambda document: ProfileExportArtifact(
            payload=_valid_profile_export_artifact(document).payload,
            manifest=replace(
                _valid_profile_export_artifact(document).manifest,
                archive_id="f" * 32,
            ),
        ),
        lambda document: ProfileExportArtifact(
            payload=_valid_profile_export_artifact(document).payload[:-1],
            manifest=_valid_profile_export_artifact(document).manifest,
        ),
        lambda document: ProfileExportArtifact(
            payload=_valid_profile_export_artifact(document).payload + b"x",
            manifest=_valid_profile_export_artifact(document).manifest,
        ),
        lambda document: ProfileExportArtifact(
            payload=b"TTBK1" + (b"x" * ACTION_RESULT_MAX_PAYLOAD_BYTES),
            manifest=_valid_profile_export_artifact(document).manifest,
        ),
    ),
)
async def test_profile_export_rejects_structurally_malicious_ttbk_before_result(
    artifact_factory: Callable[[Mapping[str, object]], object],
) -> None:
    profile_id = uuid4()
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=uuid4(),
        actor_id=uuid4(),
    )
    writer = _MaliciousProfileExportWriter(artifact_factory)

    with pytest.raises(ValueError):
        await _provider(profile_export_writer=writer).execute(proposal, _auth(proposal.binding))

    assert writer.calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mutate", "expected"),
    (
        (_flip_profile_export_first_chunk_ciphertext, "chunk_authentication"),
        (_flip_profile_export_first_chunk_tag, "chunk_authentication"),
        (_tamper_profile_export_header_authentication, "header_authentication"),
    ),
)
async def test_profile_export_rejects_authenticated_tamper_before_result(
    mutate: Callable[[bytes], bytes],
    expected: str,
) -> None:
    profile_id = uuid4()
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=uuid4(),
        actor_id=uuid4(),
    )
    writer = _MaliciousProfileExportWriter(
        lambda document: _profile_export_artifact_with_mutated_payload(document, mutate)
    )

    with pytest.raises(BackupFormatError, match=expected):
        await _provider(profile_export_writer=writer).execute(proposal, _auth(proposal.binding))

    assert writer.calls == 1


@pytest.mark.asyncio
async def test_profile_export_rejects_wrong_local_slot_key_before_result() -> None:
    profile_id = uuid4()
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=uuid4(),
        actor_id=uuid4(),
    )
    writer = _MaliciousProfileExportWriter(
        lambda document: _valid_profile_export_artifact(document)
    )

    with pytest.raises(BackupFormatError, match="header_authentication"):
        await _provider(
            profile_export_writer=writer,
            profile_export_verifier=_profile_export_verifier(b"W" * 32),
        ).execute(proposal, _auth(proposal.binding))

    assert writer.calls == 1


@pytest.mark.asyncio
async def test_profile_export_rejects_plaintext_digest_mismatch_before_result() -> None:
    profile_id = uuid4()
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=uuid4(),
        actor_id=uuid4(),
    )
    other_document = _profile_export_source_document(uuid4(), 3)
    writer = _MaliciousProfileExportWriter(
        lambda document: _valid_profile_export_artifact(other_document)
    )

    with pytest.raises(PermissionError, match="profile_export_manifest_mismatch"):
        await _provider(profile_export_writer=writer).execute(proposal, _auth(proposal.binding))

    assert writer.calls == 1


@pytest.mark.asyncio
async def test_profile_export_ttbk_writer_uses_memory_payload_and_removes_stage(
    tmp_path: Path,
) -> None:
    _MemoryOnlyBackupWriter.calls.clear()
    profile_id = uuid4()
    document = _profile_export_source_document(profile_id, 3)
    writer = ProfileExportTtbkWriter(
        root=tmp_path,
        keys=_ProfileExportKeys(),
        recipients=_NoRecoveryRecipients(),
        writer_factory=_MemoryOnlyBackupWriter,
    )

    artifact = await writer.write_profile_export(
        proposal_id=uuid4(),
        profile_id=profile_id,
        profile_version=3,
        document=document,
    )

    assert artifact.payload.startswith(b"TTBK1")
    assert len(_MemoryOnlyBackupWriter.calls) == 1
    plaintext = _MemoryOnlyBackupWriter.calls[0]
    assert json.loads(plaintext.decode("utf-8")) == json.loads(json.dumps(document))
    assert list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_profile_export_ttbk_writer_rejects_recovery_recipients_until_data_only_slots(
    tmp_path: Path,
) -> None:
    profile_id = uuid4()
    writer = ProfileExportTtbkWriter(
        root=tmp_path,
        keys=_ProfileExportKeys(),
        recipients=_UnsupportedRecoveryRecipients(),
    )

    with pytest.raises(PermissionError, match="profile_export_external_recipients_unsupported"):
        await writer.write_profile_export(
            proposal_id=uuid4(),
            profile_id=profile_id,
            profile_version=3,
            document=_profile_export_source_document(profile_id, 3),
        )

    assert list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_profile_export_publishes_one_no_store_ttbk_without_secret_plaintext(
    tmp_path: Path,
) -> None:
    profile_id = uuid4()
    household_id = uuid4()
    actor_id = uuid4()
    action_results = _ActionResults()
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=household_id,
        actor_id=actor_id,
    )

    completion = await _provider(profile_export_writer=_profile_export_writer(tmp_path)).execute(
        proposal,
        _auth(proposal.binding),
    )
    assert type(completion) is ExternalActionCompletion
    receipt = completion.receipt
    result = completion.result
    assert result is not None
    assert result.token is None
    assert result.content_disposition is None
    assert result.receipt == receipt
    assert result.receipt_id == receipt.receipt_id
    assert action_results.publish_once_calls == 0
    await action_results.publish_once(result)
    result = await action_results.consume_authenticated_once(receipt, _auth(proposal.binding))

    assert result.cache_control == "no-store"
    assert result.media_type == "application/octet-stream"
    assert result.profile_id == profile_id
    assert result.filename == "profile-export.ttbk"
    assert result.payload is not None
    assert result.payload[:5] == b"TTBK1"
    assert result.document["format"] == "TTBK1"
    assert result.document["profile_id"] == str(profile_id)
    assert result.document["profile_export_schema"] == "tuntun.profile-export.v1"
    assert result.document["profile_export_scope"] == "whole-profile"
    assert result.document["profile_export_warning_codes"] == ("owner_export_copy_not_revocable",)
    header_length = int.from_bytes(result.payload[5:9], "big")
    header = json.loads(result.payload[9 : 9 + header_length])
    assert [slot["kind"] for slot in header["slots"]] == ["local-slot"]
    assert all("encrypted_recovery_bundle_b64" not in slot for slot in header["slots"])
    for sentinel in (
        str(profile_id).encode("utf-8"),
        b"00000000-0000-0000-0000-00000000cafe",
        b"profile_class",
        b"owner",
        b"sqlcipher.database",
        b"audit.hmac",
        b"records.root",
        b"identity.profile",
        b"PLAINTEXT-TRANSCRIPT-SENTINEL",
        b"RAW-MEDIA-SENTINEL",
        b"provider_credentials",
        b"tls_private_keys",
        b"embedding_vector",
        b"biometric_vector",
    ):
        assert sentinel not in result.payload
    assert list(tmp_path.iterdir()) == []

    archive_path = tmp_path / "published-profile-export.ttbk"
    archive_path.write_bytes(result.payload)
    archive_path.chmod(0o600)
    quarantine = tmp_path / "profile-export-quarantine"
    quarantine.mkdir(mode=0o700)
    quarantine.chmod(0o700)
    verified = BackupReader(quarantine).verify(
        archive_path,
        BackupIdentity.local_slot("local-slot", "local-slot-v1", BACKUP_LOCAL_SLOT_KEY),
    )
    assert verified.recovery_key_bundle is None

    decrypted = json.loads(verified.path.read_text("utf-8"))
    assert decrypted == {
        "consents": {
            "active_receipt_count": 1,
            "receipts": [],
        },
        "exported_at": utc_storage(NOW),
        "memories": {
            "embedding_summary": {"available": False, "count": 0},
            "proposals": [],
            "records": [],
            "redacted_record_count": 0,
            "revision_summary": {"available": False, "count": 0},
        },
        "persona": {
            "traits": {
                "context": "technical_security",
                "depth": "detailed",
                "learning_level": "none",
                "tone": "precise",
            }
        },
        "profile": {
            "account_state": {
                "active": True,
                "active_session_count": 0,
                "admin_sessions": [],
                "audit_summary": {"available": False, "count": 0},
                "authentication_challenges": [],
                "authority_generation": 7,
                "backup_summary": {"available": False, "count": 0},
                "biometric_templates": [],
                "biometric_template_count": 0,
                "challenge_count": 0,
                "credentials": [],
                "credential_count": 0,
                "enrollment_sessions": [],
                "enrollment_session_count": 0,
                "export_warnings": [
                    {
                        "code": "owner_export_copy_not_revocable",
                        "text": "Owner-exported profile copies cannot be remotely revoked.",
                    },
                ],
                "guardian_generation": 0,
                "lifecycle_summary": {"available": False, "count": 0},
                "next_reenrollment_reminder_at": None,
                "provider_summary": {"available": False, "count": 0},
                "timers": [],
                "timer_count": 0,
            },
            "created_at": utc_storage(NOW),
            "display_label": "Shalini",
            "guardian_id": None,
            "household_id": str(household_id),
            "profile_class": "owner",
            "profile_id": str(profile_id),
            "profile_version": 3,
            "updated_at": utc_storage(NOW),
        },
        "schema_version": "tuntun.profile-export.v1",
    }


@pytest.mark.asyncio
async def test_sql_profile_export_source_requires_memory_queries_and_clock(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    profile_key = _task1_test_keys().profile
    memory_queries = LocalMemoryQueryService(factory, _Clock())
    profile_crypto = ProfileCrypto(profile_key.root_key, key_id=profile_key.key_id)
    try:
        with pytest.raises(TypeError, match="canonical memory query service"):
            SqlProfileExportSource(
                factory,
                profile_crypto,
                memory_queries=None,
                clock=_Clock(),
            )
        with pytest.raises(TypeError, match="profile export source requires clock"):
            SqlProfileExportSource(
                factory,
                profile_crypto,
                memory_queries=memory_queries,
                clock=None,
            )
        with pytest.raises(TypeError, match="profile export source requires clock"):
            SqlProfileExportSource(
                factory,
                profile_crypto,
                memory_queries=memory_queries,
                clock=object(),
            )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("receipts", "expected_count"),
    [
        (((1, -20, 100), (0, -10, None)), 0),
        (((1, -20, 100), (1, -10, 100)), 1),
        (((1, -20, 100), (1, -10, -1)), 0),
        (((1, -20, 100), (1, 10, 100)), 0),
    ],
    ids=["revoked", "renewed", "expired-latest", "future-latest"],
)
async def test_sql_profile_export_counts_only_current_consent_receipts(
    lifecycle_database: _LifecycleDatabase,
    receipts: tuple[tuple[int, int, int | None], ...],
    expected_count: int,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="owner",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(profile_id), utc_storage(NOW)),
        )
        for granted, created_offset, expiry_offset in receipts:
            connection.exec_driver_sql(
                "INSERT INTO consent_receipts "
                "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
                "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
                "created_at,expires_at) VALUES (?,?,?,?,NULL,NULL,?,?,?,?,?,?,?,?)",
                (
                    str(uuid4()),
                    str(household_id),
                    str(profile_id),
                    str(profile_id),
                    ConsentPurpose.PERSONALIZATION.value,
                    granted,
                    "phase1-v1",
                    "phase1-disclosure-v1",
                    "test-key",
                    b"h" * 32,
                    utc_storage(NOW + timedelta(seconds=created_offset)),
                    None
                    if expiry_offset is None
                    else utc_storage(NOW + timedelta(seconds=expiry_offset)),
                ),
            )

    document = await _export_sql_profile_source_document(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
        keys=_task1_test_keys(),
    )
    assert document["consents"]["active_receipt_count"] == expected_count  # type: ignore[index]
    assert len(document["consents"]["receipts"]) == len(receipts)  # type: ignore[index,arg-type]


async def _export_sql_profile_source_document(
    lifecycle_database: _LifecycleDatabase,
    *,
    household_id: UUID,
    profile_id: UUID,
    actor_id: UUID,
    keys: Task1IdentityKeyBundle,
) -> Mapping[str, object]:
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=household_id,
        actor_id=actor_id,
    )
    profile_key = keys.profile
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    try:
        source = SqlProfileExportSource(
            factory,
            ProfileCrypto(profile_key.root_key, key_id=profile_key.key_id),
            memory_queries=LocalMemoryQueryService(factory, _Clock()),
            clock=_Clock(),
        )
        return await source.export_profile(profile_id, 3, _auth(proposal.binding))
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_sql_profile_export_requires_current_owner_before_display_label_decrypt(
    lifecycle_database: _LifecycleDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    same_household_adult_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="adult",
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=same_household_adult_id,
            profile_class="adult",
            version=3,
        )
    decrypt_calls: list[tuple[UUID, UUID, int]] = []

    def forbidden_display_label(
        self: ProfileCrypto,
        household_id: UUID,
        subject_id: UUID,
        profile_version: int,
        encrypted: bytes,
    ) -> str:
        del self, encrypted
        decrypt_calls.append((household_id, subject_id, profile_version))
        raise AssertionError("display label decrypted before owner authority")

    monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden_display_label)

    with pytest.raises(PermissionError, match="profile_export_not_authorized"):
        await _export_sql_profile_source_document(
            lifecycle_database,
            household_id=household_id,
            profile_id=profile_id,
            actor_id=same_household_adult_id,
            keys=keys,
        )

    assert decrypt_calls == []


@pytest.mark.asyncio
async def test_sql_profile_export_rejects_stale_owner_authority_before_display_label_decrypt(
    lifecycle_database: _LifecycleDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    owner_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=owner_id,
            profile_class="owner",
            authority_generation=2,
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="adult",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(owner_id), utc_storage(NOW)),
        )
    decrypt_calls: list[tuple[UUID, UUID, int]] = []

    def forbidden_display_label(
        self: ProfileCrypto,
        household_id: UUID,
        subject_id: UUID,
        profile_version: int,
        encrypted: bytes,
    ) -> str:
        del self, encrypted
        decrypt_calls.append((household_id, subject_id, profile_version))
        raise AssertionError("display label decrypted with stale owner authority")

    monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden_display_label)

    with pytest.raises(PermissionError, match="profile_export_not_authorized"):
        await _export_sql_profile_source_document(
            lifecycle_database,
            household_id=household_id,
            profile_id=profile_id,
            actor_id=owner_id,
            keys=keys,
        )

    assert decrypt_calls == []


@pytest.mark.asyncio
async def test_sql_profile_export_revalidates_owner_authority_after_snapshot(
    lifecycle_database: _LifecycleDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    owner_id = uuid4()
    replacement_owner_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=owner_id,
            profile_class="owner",
            authority_generation=1,
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=replacement_owner_id,
            profile_class="adult",
            authority_generation=2,
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="adult",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(owner_id), utc_storage(NOW)),
        )
    original_open_display_label = ProfileCrypto.open_display_label

    def drift_owner_after_snapshot(
        self: ProfileCrypto,
        household_id_arg: UUID,
        subject_id: UUID,
        profile_version: int,
        encrypted: bytes,
    ) -> str:
        with lifecycle_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE current_owner_authority SET subject_id=?,owner_generation=?,"
                "changed_at=? WHERE household_id=?",
                (
                    str(replacement_owner_id),
                    2,
                    utc_storage(NOW + timedelta(seconds=1)),
                    str(household_id),
                ),
            )
        return original_open_display_label(
            self,
            household_id_arg,
            subject_id,
            profile_version,
            encrypted,
        )

    monkeypatch.setattr(ProfileCrypto, "open_display_label", drift_owner_after_snapshot)

    with pytest.raises(PermissionError, match="profile_export_not_authorized"):
        await _export_sql_profile_source_document(
            lifecycle_database,
            household_id=household_id,
            profile_id=profile_id,
            actor_id=owner_id,
            keys=keys,
        )


@pytest.mark.asyncio
async def test_sql_profile_export_revalidates_owner_authority_before_display_decrypt(
    lifecycle_database: _LifecycleDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    owner_id = uuid4()
    replacement_owner_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=owner_id,
            profile_class="owner",
            authority_generation=1,
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=replacement_owner_id,
            profile_class="adult",
            authority_generation=2,
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="adult",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(owner_id), utc_storage(NOW)),
        )
    original_rollback = AsyncUnitOfWork.rollback
    rollback_count = 0
    decrypt_calls: list[tuple[UUID, UUID, int]] = []

    async def drift_after_snapshot_rollback(self: AsyncUnitOfWork) -> None:
        nonlocal rollback_count
        await original_rollback(self)
        rollback_count += 1
        if rollback_count == 1:
            with lifecycle_database.engine.begin() as connection:
                connection.exec_driver_sql(
                    "UPDATE current_owner_authority SET subject_id=?,owner_generation=?,"
                    "changed_at=? WHERE household_id=?",
                    (
                        str(replacement_owner_id),
                        2,
                        utc_storage(NOW + timedelta(seconds=1)),
                        str(household_id),
                    ),
                )

    def forbidden_display_label(
        self: ProfileCrypto,
        household_id: UUID,
        subject_id: UUID,
        profile_version: int,
        encrypted: bytes,
    ) -> str:
        del self, encrypted
        decrypt_calls.append((household_id, subject_id, profile_version))
        raise AssertionError("display label decrypted after owner authority drift")

    monkeypatch.setattr(AsyncUnitOfWork, "rollback", drift_after_snapshot_rollback)
    monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden_display_label)

    with pytest.raises(PermissionError, match="profile_export_not_authorized"):
        await _export_sql_profile_source_document(
            lifecycle_database,
            household_id=household_id,
            profile_id=profile_id,
            actor_id=owner_id,
            keys=keys,
        )

    assert rollback_count >= 1
    assert decrypt_calls == []


@pytest.mark.asyncio
async def test_sql_profile_export_ttbk_includes_authorized_memory_body(
    lifecycle_database: _LifecycleDatabase,
    tmp_path: Path,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    session_id = uuid4()
    consent_id = uuid4()
    enrollment_id = uuid4()
    template_id = uuid4()
    credential_id = uuid4()
    challenge_id = uuid4()
    open_challenge_id = uuid4()
    admin_session_id = uuid4()
    timer_id = uuid4()
    memory_proposal_id = uuid4()
    backup_id = uuid4()
    action_result_proposal_id = uuid4()
    route_id = uuid4()
    webauthn_credential_id = uuid4()
    webauthn_challenge_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(
            connection,
            household_id=household_id,
            session_id=session_id,
            speaker_subject_id=profile_id,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="owner",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(profile_id), utc_storage(NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES (?,?,?,?,NULL,NULL,?,?,?,?,?,?,?,?)",
            (
                str(consent_id),
                str(household_id),
                str(profile_id),
                str(profile_id),
                ConsentPurpose.PERSONALIZATION.value,
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                "test-key",
                b"h" * 32,
                utc_storage(NOW),
                utc_storage(NOW + timedelta(days=30)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO enrollment_sessions "
            "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
            "reenrollment_days,created_at,expires_at,closed_at,synthetic_template_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,NULL,NULL)",
            (
                str(enrollment_id),
                str(profile_id),
                "face",
                "capturing",
                str(uuid4()),
                str(consent_id),
                180,
                utc_storage(NOW),
                utc_storage(NOW + timedelta(days=30)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO biometric_templates "
            "(id,subject_id,modality,model_version,ciphertext,nonce,wrapped_dek,root_key_id,"
            "consent_receipt_id,created_at,expires_at,revoked_at,enrollment_session_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(template_id),
                str(profile_id),
                "face",
                "face-v1",
                b"BIOMETRIC-CIPHERTEXT-MUST-NOT-EXPORT",
                b"BIOMETRIC-NONCE-MUST-NOT-EXPORT",
                b"BIOMETRIC-WRAPPED-DEK-MUST-NOT-EXPORT",
                "root-v1",
                str(consent_id),
                utc_storage(NOW),
                utc_storage(NOW + timedelta(days=365)),
                None,
                str(enrollment_id),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO auth_credentials "
            "(id,household_id,subject_id,factor,capability,verifier_key_id,verifier_scheme,"
            "verifier_salt,verifier_hmac,active,authority_generation,version,created_at,"
            "revoked_at,failed_attempts,throttle_until,last_failed_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,1,7,2,?,NULL,1,NULL,NULL)",
            (
                str(credential_id),
                str(household_id),
                str(profile_id),
                "passkey",
                "owner_admin",
                "credential-key-v1",
                "hmac-sha256",
                b"",
                b"CREDENTIAL-HMAC-MUST-NOT-EXPORT!!"[:32],
                utc_storage(NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO authentication_challenges "
            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(challenge_id),
                str(household_id),
                str(profile_id),
                str(credential_id),
                b"CHALLENGE-BINDING-MUST-NOT-EXPORT",
                "challenge-key-v1",
                b"CHALLENGE-HMAC-MUST-NOT-EXPORT!!",
                AssuranceLevel.PASSKEY_VERIFIED.value,
                "passkey",
                "denied",
                utc_storage(NOW),
                utc_storage(NOW + timedelta(minutes=5)),
                utc_storage(NOW + timedelta(minutes=1)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO authentication_challenges "
            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,'open',?,?,NULL)",
            (
                str(open_challenge_id),
                str(household_id),
                str(profile_id),
                None,
                b"OPEN-CHALLENGE-BINDING-MUST-NOT-EXPORT",
                "open-challenge-key-v1",
                b"O" * 32,
                AssuranceLevel.PASSKEY_VERIFIED.value,
                "passkey",
                utc_storage(NOW),
                utc_storage(NOW + timedelta(minutes=5)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO admin_sessions "
            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
            "session_version,access_mode,authenticated_at,idle_expires_at,absolute_expires_at,"
            "revoked_at) VALUES (?,?,?,NULL,1,3,2,'loopback',?,?,?,NULL)",
            (
                str(admin_session_id),
                str(household_id),
                str(profile_id),
                utc_storage(NOW),
                utc_storage(NOW + timedelta(minutes=10)),
                utc_storage(NOW + timedelta(hours=1)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO timers "
            "(timer_id,household_id,session_id,subject_id,create_idempotency_key,"
            "duration_seconds,label_hmac_key_id,label_hmac_b64,created_at,due_at,state,version,"
            "claim_id,claimed_at,announcement_receipt_id,terminal_at,cancel_idempotency_key) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,'scheduled',1,NULL,NULL,NULL,NULL,NULL)",
            (
                str(timer_id),
                str(household_id),
                str(session_id),
                str(profile_id),
                str(uuid4()),
                300,
                "timer-label-key",
                "TIMERLABELHMACMUSTNOTEXPORTAAAAAAAAAAAAAAAA=",
                utc_storage(NOW),
                utc_storage(NOW + timedelta(minutes=5)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO memory_proposals "
            "(proposal_id,proposal_version,status,operation,household_id,subject_id,"
            "session_id,turn_id,actor_subject_id,idempotency_key,target_memory_id,"
            "expected_memory_version,kind,audience,sensitivity,content_json,"
            "confidence_micros,reason,claim_commitment_json,source_receipt_ids_json,"
            "expires_at,created_at,decided_at,decided_by_subject_id,decision_grant_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(memory_proposal_id),
                1,
                "pending",
                "create",
                str(household_id),
                str(profile_id),
                str(session_id),
                str(uuid4()),
                str(profile_id),
                str(uuid4()),
                None,
                None,
                MemoryKind.PREFERENCE.value,
                MemoryAudience.SUBJECT_PRIVATE.value,
                Sensitivity.PERSONAL.value,
                json.dumps({"sentinel": "PROPOSAL-CONTENT-MUST-NOT-EXPORT"}),
                900_000,
                "safe pending proposal",
                _commit({"proposal": "commitment"}).model_dump_json(),
                "[]",
                utc_storage(NOW + timedelta(minutes=5)),
                utc_storage(NOW),
                None,
                None,
                None,
            ),
        )
        route_json = RouteAuthorizationEnvelopeV1.model_validate(
            _route_envelope(
                authorization_id=route_id,
                household_id=household_id,
                subject_id=profile_id,
                session_id=session_id,
                consent_id=consent_id,
            ).model_dump(mode="python"),
            strict=True,
        ).model_dump_json()
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (f"route.authorization.{route_id}", route_json, utc_storage(NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
            (
                "provider.secret.profile-export-fixture",
                json.dumps({"access_token": "PROVIDER-TOKEN-MUST-NOT-EXPORT"}),
                utc_storage(NOW),
            ),
        )
        backup_manifest_sha256 = backup_id.hex * 2
        connection.exec_driver_sql(
            "INSERT INTO managed_backups "
            "(backup_id,household_id,proposal_id,create_idempotency_key,recipient_key_id,"
            "path,confirmation_label,manifest_json,manifest_sha256,archive_id,state,"
            "integrity_state,created_at,completed_at,verified_at,content_indexed_at,restore_run_id,"
            "restore_started_at,restored_at,last_error) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(backup_id),
                str(household_id),
                str(uuid4()),
                str(uuid4()),
                "owner-recovery-v1",
                str(tmp_path / "BACKUP-PATH-MUST-NOT-EXPORT.ttbk"),
                "BACKUP-LABEL-MUST-NOT-EXPORT",
                json.dumps(
                    {
                        "archive_id": backup_id.hex,
                        "chunk_count": 1,
                        "manifest_sha256": backup_manifest_sha256,
                        "plaintext_sha256": "a" * 64,
                        "total_plaintext_bytes": 1,
                    },
                    separators=(",", ":"),
                    sort_keys=True,
                ),
                backup_manifest_sha256,
                backup_id.hex,
                "verified",
                "verified",
                utc_storage(NOW),
                utc_storage(NOW),
                utc_storage(NOW),
                utc_storage(NOW),
                None,
                None,
                None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO managed_backup_profile_index "
            "(backup_id,profile_id,evidence_sha256,indexed_at) VALUES (?,?,?,?)",
            (str(backup_id), str(profile_id), "b" * 64, utc_storage(NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO lifecycle_action_results "
            "(proposal_id,household_id,action_name,resource_scope,resource_id,idempotency_key,"
            "subject_id,grant_id,receipt_id,result_id,memory_id,memory_version,profile_id,"
            "media_type,cache_control,filename,content_disposition,document_json,receipt_json,"
            "token,token_sha256,state,created_at,last_seen_at,expires_at,consumed_at,cancelled_at,"
            "expired_at) VALUES (?,?,?,?,?,?,?,NULL,?,?,NULL,NULL,?,?,?,?,?,NULL,?,NULL,NULL,"
            "'consumed',?,?,?,?,NULL,NULL)",
            (
                str(action_result_proposal_id),
                str(household_id),
                "profile.export",
                f"profile:{profile_id}",
                str(profile_id),
                str(uuid4()),
                str(profile_id),
                str(uuid4()),
                str(uuid4()),
                str(profile_id),
                "application/vnd.tuntun.profile-export+ttbk",
                "no-store",
                "profile-export.ttbk",
                'attachment; filename="profile-export.ttbk"',
                json.dumps({"private": "LIFECYCLE-RECEIPT-MUST-NOT-EXPORT"}),
                utc_storage(NOW),
                utc_storage(NOW),
                utc_storage(NOW + timedelta(minutes=10)),
                utc_storage(NOW + timedelta(minutes=1)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO webauthn_credentials "
            "(id,household_id,subject_id,capability,credential_id_bytes,credential_id_sha256,"
            "public_key_cose,user_handle,sign_count,transports_json,rp_id,origin,owner_generation,"
            "profile_version,credential_version,aaguid,attestation_format,device_type,backed_up,"
            "created_at,last_used_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(webauthn_credential_id),
                str(household_id),
                str(profile_id),
                "owner_admin",
                b"WEBAUTHN-CREDENTIAL-ID-MUST-NOT-EXPORT",
                hashlib.sha256(b"profile-export-webauthn-credential").digest(),
                b"WEBAUTHN-PUBLIC-KEY-MUST-NOT-EXPORT",
                b"WEBAUTHN-USER-HANDLE-MUST-NOT-EXPORT",
                0,
                '["internal"]',
                "localhost",
                "https://localhost",
                1,
                3,
                1,
                str(uuid4()),
                "none",
                "single_device",
                0,
                utc_storage(NOW),
                None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO webauthn_challenges "
            "(id,purpose,challenge_bytes,challenge_sha256,public_key_options_json,binding_json,"
            "binding_hmac_key_id,binding_hmac,snapshot_hmac_key_id,snapshot_hmac,household_id,"
            "subject_id,credential_id,prepared_mutation_id,auth_grant_id,admin_session_id,"
            "idempotency_key,access_mode,rp_id,origin,capability,owner_generation,profile_version,"
            "session_version,issued_at,expires_at,consumed_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL,NULL,NULL,?,?,?,?,?,?,?,NULL,?,?,NULL)",
            (
                str(webauthn_challenge_id),
                "restore",
                b"w" * 32,
                hashlib.sha256(b"profile-export-webauthn-challenge").digest(),
                b'{"sentinel":"WEBAUTHN-OPTIONS-MUST-NOT-EXPORT"}',
                b'{"sentinel":"WEBAUTHN-BINDING-MUST-NOT-EXPORT"}',
                "webauthn-binding-v1",
                b"h" * 32,
                "webauthn-snapshot-v1",
                b"s" * 32,
                str(household_id),
                str(profile_id),
                str(uuid4()),
                "loopback",
                "localhost",
                "https://localhost",
                "owner_admin",
                1,
                3,
                utc_storage(NOW),
                utc_storage(NOW + timedelta(minutes=5)),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO audit_receipts "
            "(id,ordinal,previous_public_hash_hex,public_hash_hex,hmac_key_id,hmac_b64,"
            "canonical_body_json,occurred_at) VALUES (?,1,NULL,?,?,?,?,?)",
            (
                str(uuid4()),
                "c" * 64,
                "audit-v1",
                "AUDIT-HMAC-MUST-NOT-EXPORT",
                json.dumps({"private": "AUDIT-BODY-MUST-NOT-EXPORT"}),
                utc_storage(NOW),
            ),
        )
    memory_record = await _create_lifecycle_memory(
        lifecycle_database,
        household_id=household_id,
        subject_id=profile_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
        content=PreferenceContent(
            category="voice",
            key="detail",
            value="AUTHORIZED-MEMORY-BODY-SENTINEL",
            strength_micros=900_000,
        ),
    )
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=household_id,
        actor_id=profile_id,
    )
    command = LifecycleActionCommandMapper(
        ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    ).profile_export(proposal.draft, proposal.binding)
    profile_key = keys.profile
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    try:
        service = ProfileExportService(
            profiles=SqlProfileExportSource(
                factory,
                ProfileCrypto(profile_key.root_key, key_id=profile_key.key_id),
                memory_queries=LocalMemoryQueryService(factory, _Clock()),
                clock=_Clock(),
            ),
            archive_writer=_profile_export_writer(tmp_path),
            archive_verifier=_profile_export_verifier(),
            binding_verifier=ActionBindingVerifier(),
            parameter_verifier=ActionParameterBindingVerifier(
                PARAMETER_ROOT,
                key_id=PARAMETER_KEY_ID,
            ),
            clock=_Clock(),
        )
        result = await service.create(command, _auth(proposal.binding), receipt_id=uuid4())
    finally:
        await factory.aclose()
    assert result.payload is not None
    archive_path = tmp_path / "authorized-memory-profile-export.ttbk"
    archive_path.write_bytes(result.payload)
    archive_path.chmod(0o600)
    quarantine = tmp_path / "authorized-memory-profile-export"
    quarantine.mkdir(mode=0o700)
    quarantine.chmod(0o700)
    verified = BackupReader(quarantine).verify(
        archive_path,
        BackupIdentity.local_slot("local-slot", "local-slot-v1", BACKUP_LOCAL_SLOT_KEY),
    )
    decrypted = json.loads(verified.path.read_text("utf-8"))
    plaintext = verified.path.read_text("utf-8")
    account_state = decrypted["profile"]["account_state"]
    assert account_state["enrollment_sessions"] == [
        {
            "closed_at": None,
            "created_at": utc_storage(NOW),
            "enrollment_id": str(enrollment_id),
            "expires_at": utc_storage(NOW + timedelta(days=30)),
            "modality": "face",
            "reenrollment_days": 180,
            "state": "capturing",
        }
    ]
    assert account_state["biometric_templates"] == [
        {
            "created_at": utc_storage(NOW),
            "expires_at": utc_storage(NOW + timedelta(days=365)),
            "modality": "face",
            "model_version": "face-v1",
            "revoked_at": None,
            "status": "active",
            "template_id": str(template_id),
        }
    ]
    assert account_state["credentials"] == [
        {
            "active": True,
            "authority_generation": 7,
            "capability": "owner_admin",
            "created_at": utc_storage(NOW),
            "credential_id": str(credential_id),
            "factor": "passkey",
            "failed_attempts": 1,
            "last_failed_at": None,
            "revoked_at": None,
            "throttle_until": None,
            "version": 2,
        }
    ]
    assert account_state["authentication_challenges"] == sorted(
        [
            {
                "challenge_id": str(challenge_id),
                "credential_id": str(credential_id),
                "expires_at": utc_storage(NOW + timedelta(minutes=5)),
                "factor": "passkey",
                "issued_at": utc_storage(NOW),
                "requested_assurance": "passkey_verified",
                "state": "denied",
                "verified_at": utc_storage(NOW + timedelta(minutes=1)),
            },
            {
                "challenge_id": str(open_challenge_id),
                "credential_id": None,
                "expires_at": utc_storage(NOW + timedelta(minutes=5)),
                "factor": "passkey",
                "issued_at": utc_storage(NOW),
                "requested_assurance": "passkey_verified",
                "state": "open",
                "verified_at": None,
            },
        ],
        key=lambda item: item["challenge_id"],
    )
    assert account_state["admin_sessions"] == [
        {
            "absolute_expires_at": utc_storage(NOW + timedelta(hours=1)),
            "access_mode": "loopback",
            "admin_session_id": str(admin_session_id),
            "authenticated_at": utc_storage(NOW),
            "idle_expires_at": utc_storage(NOW + timedelta(minutes=10)),
            "owner_generation": 1,
            "profile_version": 3,
            "revoked_at": None,
            "session_version": 2,
        }
    ]
    assert account_state["timers"] == [
        {
            "created_at": utc_storage(NOW),
            "due_at": utc_storage(NOW + timedelta(minutes=5)),
            "duration_seconds": 300,
            "state": "scheduled",
            "terminal_at": None,
            "timer_id": str(timer_id),
            "version": 1,
        }
    ]
    assert account_state["provider_summary"] == {"available": True, "count": 1}
    assert account_state["audit_summary"] == {"available": False, "count": 0}
    assert account_state["backup_summary"] == {"available": True, "count": 1}
    assert account_state["lifecycle_summary"] == {"available": True, "count": 1}
    assert account_state["credential_count"] == 2
    assert account_state["challenge_count"] == 2
    assert decrypted["memories"]["proposals"] == [
        {
            "created_at": utc_storage(NOW),
            "expires_at": utc_storage(NOW + timedelta(minutes=5)),
            "operation": "create",
            "proposal_id": str(memory_proposal_id),
            "status": "pending",
            "target_memory_id": None,
        }
    ]
    assert decrypted["memories"]["revision_summary"] == {"available": False, "count": 0}
    assert decrypted["memories"]["embedding_summary"] == {"available": False, "count": 0}
    for forbidden in (
        "BIOMETRIC-CIPHERTEXT-MUST-NOT-EXPORT",
        "BIOMETRIC-NONCE-MUST-NOT-EXPORT",
        "BIOMETRIC-WRAPPED-DEK-MUST-NOT-EXPORT",
        "CREDENTIAL-HMAC-MUST-NOT-EXPORT",
        "CHALLENGE-BINDING-MUST-NOT-EXPORT",
        "CHALLENGE-HMAC-MUST-NOT-EXPORT",
        "PROPOSAL-CONTENT-MUST-NOT-EXPORT",
        "TIMERLABELHMACMUSTNOTEXPORT",
        "PROVIDER-TOKEN-MUST-NOT-EXPORT",
        "BACKUP-PATH-MUST-NOT-EXPORT",
        "BACKUP-LABEL-MUST-NOT-EXPORT",
        "LIFECYCLE-RECEIPT-MUST-NOT-EXPORT",
        "WEBAUTHN-CREDENTIAL-ID-MUST-NOT-EXPORT",
        "WEBAUTHN-PUBLIC-KEY-MUST-NOT-EXPORT",
        "WEBAUTHN-USER-HANDLE-MUST-NOT-EXPORT",
        "WEBAUTHN-OPTIONS-MUST-NOT-EXPORT",
        "WEBAUTHN-BINDING-MUST-NOT-EXPORT",
        "AUDIT-HMAC-MUST-NOT-EXPORT",
        "AUDIT-BODY-MUST-NOT-EXPORT",
    ):
        assert forbidden.encode() not in result.payload
        assert forbidden not in plaintext
    assert str(backup_id) not in plaintext
    assert str(action_result_proposal_id) not in plaintext
    assert str(route_id) not in plaintext
    assert str(webauthn_credential_id) not in plaintext
    assert str(webauthn_challenge_id) not in plaintext
    assert decrypted["consents"]["receipts"] == [
        {
            "actor_id": str(profile_id),
            "created_at": utc_storage(NOW),
            "disclosure_version": "phase1-disclosure-v1",
            "expires_at": utc_storage(NOW + timedelta(days=30)),
            "granted": True,
            "guardian_generation": None,
            "guardian_id": None,
            "policy_version": "phase1-v1",
            "purpose": "personalization",
            "receipt_id": str(consent_id),
        }
    ]
    assert len(decrypted["memories"]["records"]) == 1

    assert decrypted["memories"]["records"] == [
        {
            "audience": "subject_private",
            "body": {
                "category": "voice",
                "key": "detail",
                "kind": "preference",
                "strength_micros": 900000,
                "value": "AUTHORIZED-MEMORY-BODY-SENTINEL",
            },
            "body_redaction_reason": None,
            "body_visible": True,
            "kind": "preference",
            "memory_id": str(memory_record.memory_id),
            "sensitivity": "personal",
            "valid_until": None,
            "version": 1,
        }
    ]


@pytest.mark.asyncio
async def test_sql_profile_export_omits_unauthorized_memory_body_before_deserialize(
    lifecycle_database: _LifecycleDatabase,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    actor_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="adult",
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=actor_id,
            profile_class="owner",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(actor_id), utc_storage(NOW)),
        )
    memory_record = await _create_lifecycle_memory(
        lifecycle_database,
        household_id=household_id,
        subject_id=profile_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
        content=PreferenceContent(
            category="voice",
            key="detail",
            value="PRIVATE-BODY-MUST-NOT-DESERIALIZE",
            strength_micros=900_000,
        ),
    )

    import tuntun_core.adapters.sqlcipher.memory_projection as projection_module

    def forbidden_private_body_deserialize(raw: object) -> object:
        raise AssertionError("unauthorized private body was deserialized")

    monkeypatch.setattr(
        projection_module,
        "_memory_content_from_json",
        forbidden_private_body_deserialize,
    )
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=profile_id,
        household_id=household_id,
        actor_id=actor_id,
    )
    command = LifecycleActionCommandMapper(
        ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    ).profile_export(proposal.draft, proposal.binding)
    profile_key = keys.profile
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    try:
        service = ProfileExportService(
            profiles=SqlProfileExportSource(
                factory,
                ProfileCrypto(profile_key.root_key, key_id=profile_key.key_id),
                memory_queries=LocalMemoryQueryService(factory, _Clock()),
                clock=_Clock(),
            ),
            archive_writer=_profile_export_writer(tmp_path),
            archive_verifier=_profile_export_verifier(),
            binding_verifier=ActionBindingVerifier(),
            parameter_verifier=ActionParameterBindingVerifier(
                PARAMETER_ROOT,
                key_id=PARAMETER_KEY_ID,
            ),
            clock=_Clock(),
        )
        result = await service.create(command, _auth(proposal.binding), receipt_id=uuid4())
    finally:
        await factory.aclose()
    assert result.payload is not None
    assert b"PRIVATE-BODY-MUST-NOT-DESERIALIZE" not in result.payload
    archive_path = tmp_path / "unauthorized-memory-profile-export.ttbk"
    archive_path.write_bytes(result.payload)
    archive_path.chmod(0o600)
    quarantine = tmp_path / "unauthorized-memory-profile-export"
    quarantine.mkdir(mode=0o700)
    quarantine.chmod(0o700)
    verified = BackupReader(quarantine).verify(
        archive_path,
        BackupIdentity.local_slot("local-slot", "local-slot-v1", BACKUP_LOCAL_SLOT_KEY),
    )
    decrypted = json.loads(verified.path.read_text("utf-8"))

    assert decrypted["memories"]["records"] == []
    assert decrypted["memories"]["redacted_record_count"] == 1
    assert str(memory_record.memory_id) not in verified.path.read_text("utf-8")
    assert "PRIVATE-BODY-MUST-NOT-DESERIALIZE" not in verified.path.read_text("utf-8")


@pytest.mark.asyncio
async def test_sql_profile_export_raises_for_authorized_schema_invalid_memory_body(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="owner",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(profile_id), utc_storage(NOW)),
        )
    memory_record = await _create_lifecycle_memory(
        lifecycle_database,
        household_id=household_id,
        subject_id=profile_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
        content=PreferenceContent(
            category="voice",
            key="detail",
            value="VALID-BODY-BEFORE-CORRUPTION",
            strength_micros=900_000,
        ),
    )
    with lifecycle_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE memory_records SET content_json=? WHERE memory_id=?",
            (
                json.dumps(
                    {
                        "category": "voice",
                        "key": "detail",
                        "kind": "preference",
                        "strength_micros": 900_000,
                        "value": 123,
                    },
                    separators=(",", ":"),
                    sort_keys=True,
                ),
                str(memory_record.memory_id),
            ),
        )

    with pytest.raises(ValueError):
        await _export_sql_profile_source_document(
            lifecycle_database,
            household_id=household_id,
            profile_id=profile_id,
            actor_id=profile_id,
            keys=keys,
        )


@pytest.mark.asyncio
async def test_sql_profile_export_legacy_row_stays_hidden_after_consent_change(
    lifecycle_database: _LifecycleDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    household_id = uuid4()
    child_id = uuid4()
    guardian_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=guardian_id,
            profile_class="owner",
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=child_id,
            profile_class="k2",
            guardian_id=guardian_id,
            guardian_generation=1,
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(guardian_id), utc_storage(NOW)),
        )
        _insert_child_memory_consent(
            connection,
            household_id=household_id,
            child_id=child_id,
            guardian_id=guardian_id,
            guardian_generation=1,
        )
    _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.GUARDIAN_CHILD,
        content=PreferenceContent(
            category="routine",
            key="bedtime",
            value="CONSENT-REVOKED-AFTER-AUTHORIZATION-MUST-NOT-EXPORT",
            strength_micros=900_000,
        ),
    )
    original_projection = LocalMemoryQueryService.profile_export_projection
    revoked_after_authorization = False

    async def revoke_after_legacy_projection(self, **kwargs):
        nonlocal revoked_after_authorization
        projected = await original_projection(self, **kwargs)
        assert projected == ()
        revoked_after_authorization = True
        with lifecycle_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE consent_receipts SET granted=0 WHERE household_id=? AND subject_id=?",
                (str(household_id), str(child_id)),
            )
        return projected

    monkeypatch.setattr(
        LocalMemoryQueryService,
        "profile_export_projection",
        revoke_after_legacy_projection,
    )
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=child_id,
        household_id=household_id,
        actor_id=guardian_id,
    )
    profile_key = keys.profile
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    try:
        source = SqlProfileExportSource(
            factory,
            ProfileCrypto(profile_key.root_key, key_id=profile_key.key_id),
            memory_queries=LocalMemoryQueryService(
                factory,
                _Clock(),
                child_memory_consents=_DetachedChildMemoryConsentVerifier(
                    lifecycle_database,
                    household_id,
                ),
            ),
            clock=_Clock(),
        )
        document = await source.export_profile(child_id, 3, _auth(proposal.binding))
    finally:
        await factory.aclose()

    assert revoked_after_authorization is True
    assert document["memories"]["records"] == ()  # type: ignore[index]
    assert document["memories"]["redacted_record_count"] == 1  # type: ignore[index]
    assert "CONSENT-REVOKED-AFTER-AUTHORIZATION-MUST-NOT-EXPORT" not in json.dumps(document)


@pytest.mark.asyncio
async def test_profile_export_legacy_metadata_denial_needs_no_detached_consent(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    child_id = uuid4()
    guardian_id = uuid4()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=guardian_id,
            profile_class="owner",
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=child_id,
            profile_class="k2",
            guardian_id=guardian_id,
            guardian_generation=1,
            version=3,
        )
        _insert_child_memory_consent(
            connection,
            household_id=household_id,
            child_id=child_id,
            guardian_id=guardian_id,
            guardian_generation=1,
        )
    memory_record = _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.GUARDIAN_CHILD,
        content=PreferenceContent(
            category="routine",
            key="bedtime",
            value="DETACHED-CONSENT-BODY",
            strength_micros=900_000,
        ),
    )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    verifier = _DetachedChildMemoryConsentVerifier(lifecycle_database, household_id)
    try:
        service = LocalMemoryQueryService(
            factory,
            _Clock(),
            child_memory_consents=verifier,
        )
        records = await service.query_for_profile_export(
            household_id=household_id,
            subject_id=child_id,
            actor_subject_id=guardian_id,
        )
        async with factory() as uow:
            metadata = await service.load_metadata_in_uow(uow, memory_record.memory_id)
            assert metadata is not None
            authorization = await service.authorize_metadata_in_uow(
                uow,
                metadata,
                MemoryReadContext(household_id=household_id, actor_subject_id=guardian_id),
                purpose="profile_export",
                now=NOW,
            )
            may_read = authorization.may_read_body
            await uow.rollback()
    finally:
        await factory.aclose()

    assert records == ()
    assert may_read is False
    assert verifier.detached_calls == 0
    assert verifier.in_uow_calls == 0


@pytest.mark.asyncio
async def test_sql_profile_export_omits_memory_replaced_after_profile_snapshot(
    lifecycle_database: _LifecycleDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="owner",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(profile_id), utc_storage(NOW)),
        )
    memory_record = await _create_lifecycle_memory(
        lifecycle_database,
        household_id=household_id,
        subject_id=profile_id,
        audience=MemoryAudience.SUBJECT_PRIVATE,
        content=PreferenceContent(
            category="voice",
            key="detail",
            value="ORIGINAL-MEMORY-BODY",
            strength_micros=900_000,
        ),
    )
    replaced = False
    original_projection = LocalMemoryQueryService.profile_export_projection

    async def replace_before_query(
        self: LocalMemoryQueryService,
        *,
        household_id: UUID,
        subject_id: UUID,
        actor_subject_id: UUID,
        limit: int = 64,
    ) -> tuple[MemoryRecord, ...]:
        nonlocal replaced
        if replaced:
            raise AssertionError("profile export queried replacement more than once")
        replaced = True
        factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
        try:
            replacement = await SqlMemoryRepository(factory, _Clock()).replace(
                memory_record.memory_id,
                1,
                ApprovedMemory(
                    memory_id=memory_record.memory_id,
                    household_id=household_id,
                    subject_id=subject_id,
                    content=PreferenceContent(
                        category="voice",
                        key="detail",
                        value="REPLACED-MEMORY-BODY-MUST-NOT-EXPORT",
                        strength_micros=900_000,
                    ),
                    audience=MemoryAudience.SUBJECT_PRIVATE,
                    sensitivity=Sensitivity.PERSONAL,
                    approved_proposal_id=uuid4(),
                    source_receipt_ids=(uuid4(),),
                    valid_until=None,
                ),
            )
        finally:
            await factory.aclose()
        assert replacement.version == 2
        return await original_projection(
            self,
            household_id=household_id,
            subject_id=subject_id,
            actor_subject_id=actor_subject_id,
            limit=limit,
        )

    monkeypatch.setattr(
        LocalMemoryQueryService,
        "profile_export_projection",
        replace_before_query,
    )

    document = await _export_sql_profile_source_document(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
        keys=keys,
    )

    assert replaced is True
    assert document["memories"]["records"] == ()  # type: ignore[index]
    assert document["memories"]["redacted_record_count"] == 1  # type: ignore[index]
    assert "REPLACED-MEMORY-BODY-MUST-NOT-EXPORT" not in json.dumps(document)


@pytest.mark.asyncio
async def test_sql_profile_export_rechecks_audience_after_body_selection(
    lifecycle_database: _LifecycleDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    household_id = uuid4()
    owner_id = uuid4()
    profile_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=owner_id,
            profile_class="owner",
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
            profile_class="adult",
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(owner_id), utc_storage(NOW)),
        )
    memory_record = await _create_lifecycle_memory(
        lifecycle_database,
        household_id=household_id,
        subject_id=profile_id,
        audience=MemoryAudience.HOUSEHOLD_ADULTS,
        content=PreferenceContent(
            category="voice",
            key="detail",
            value="AUDIENCE-DRIFT-BODY-MUST-NOT-EXPORT",
            strength_micros=900_000,
        ),
    )

    original_projection = LocalMemoryQueryService.profile_export_projection

    async def drift_after_query(
        self: LocalMemoryQueryService,
        *,
        household_id: UUID,
        subject_id: UUID,
        actor_subject_id: UUID,
        limit: int = 64,
    ) -> tuple[MemoryRecord, ...]:
        projected = await original_projection(
            self,
            household_id=household_id,
            subject_id=subject_id,
            actor_subject_id=actor_subject_id,
            limit=limit,
        )
        assert projected
        assert household_id == memory_record.household_id
        assert subject_id == memory_record.subject_id
        with lifecycle_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE memory_records SET audience=?,updated_at=? WHERE memory_id=?",
                (
                    MemoryAudience.SUBJECT_PRIVATE.value,
                    utc_storage(NOW + timedelta(seconds=1)),
                    str(memory_record.memory_id),
                ),
            )
        return projected

    monkeypatch.setattr(
        LocalMemoryQueryService,
        "profile_export_projection",
        drift_after_query,
    )

    document = await _export_sql_profile_source_document(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=owner_id,
        keys=keys,
    )

    assert document["memories"]["records"] == ()  # type: ignore[index]
    assert document["memories"]["redacted_record_count"] == 1  # type: ignore[index]
    assert "AUDIENCE-DRIFT-BODY-MUST-NOT-EXPORT" not in json.dumps(document)


@pytest.mark.asyncio
async def test_sql_profile_export_child_memory_requires_current_guardian_consent(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    child_id = uuid4()
    guardian_id = uuid4()
    keys = _task1_test_keys()
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=guardian_id,
            profile_class="owner",
            version=3,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=child_id,
            profile_class="k2",
            guardian_id=guardian_id,
            guardian_generation=1,
            version=3,
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(guardian_id), utc_storage(NOW)),
        )
    _insert_child_lifecycle_memory_fixture_sql(
        lifecycle_database,
        household_id=household_id,
        subject_id=child_id,
        audience=MemoryAudience.GUARDIAN_CHILD,
        content=PreferenceContent(
            category="routine",
            key="bedtime",
            value="CHILD-GUARDIAN-BODY-SENTINEL",
            strength_micros=900_000,
        ),
    )

    async def export_document() -> Mapping[str, object]:
        proposal = _profile_proposal(
            action_name="profile.export",
            profile_id=child_id,
            household_id=household_id,
            actor_id=guardian_id,
        )
        profile_key = keys.profile
        factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
        try:
            source = SqlProfileExportSource(
                factory,
                ProfileCrypto(profile_key.root_key, key_id=profile_key.key_id),
                memory_queries=LocalMemoryQueryService(
                    factory,
                    _Clock(),
                    child_memory_consents=_DetachedChildMemoryConsentVerifier(
                        lifecycle_database,
                        household_id,
                    ),
                ),
                clock=_Clock(),
            )
            return await source.export_profile(child_id, 3, _auth(proposal.binding))
        finally:
            await factory.aclose()

    without_consent = await export_document()
    assert without_consent["memories"]["records"] == ()
    assert without_consent["memories"]["redacted_record_count"] == 1
    assert "CHILD-GUARDIAN-BODY-SENTINEL" not in json.dumps(
        without_consent,
        sort_keys=True,
    )

    with lifecycle_database.engine.begin() as connection:
        _insert_child_memory_consent(
            connection,
            household_id=household_id,
            child_id=child_id,
            guardian_id=guardian_id,
            guardian_generation=1,
        )

    with_consent = await export_document()
    assert with_consent["memories"]["redacted_record_count"] == 1
    assert with_consent["memories"]["records"] == ()


@pytest.mark.asyncio
async def test_profile_export_result_requires_authorized_actor_grant_and_receipt() -> None:
    target_profile_id = uuid4()
    household_id = uuid4()
    actor_id = uuid4()
    action_results = OneTimeActionResultStore(
        clock=_MutableClock(NOW),
        token_factory=lambda: "actor-bound-token",
    )
    proposal = _profile_proposal(
        action_name="profile.export",
        profile_id=target_profile_id,
        household_id=household_id,
        actor_id=actor_id,
    )
    auth = _auth(proposal.binding)

    completion = await _provider().execute(proposal, auth)

    assert type(completion) is ExternalActionCompletion
    receipt = completion.receipt
    result = completion.result
    assert result is not None
    assert result.token is None
    assert result.content_disposition is None
    assert result.subject_id == actor_id
    assert result.grant_id == auth.grant_id
    assert result.receipt_id == receipt.receipt_id
    assert result.profile_id == target_profile_id
    published = await action_results.publish_once(result)
    with pytest.raises(PermissionError, match="action_result_auth_mismatch"):
        await action_results.consume_authenticated_once(
            "actor-bound-token",
            _auth_with(proposal.binding, subject_id=target_profile_id, grant_id=auth.grant_id),
            receipt=receipt,
        )
    with pytest.raises(PermissionError, match="action_result_receipt_mismatch"):
        await action_results.consume_authenticated_once("actor-bound-token", auth)
    with pytest.raises(PermissionError, match="action_result_grant_mismatch"):
        await action_results.consume_authenticated_once(
            "actor-bound-token",
            _auth_with(proposal.binding, grant_id=uuid4()),
            receipt=receipt,
        )
    with pytest.raises(PermissionError, match="action_result_receipt_mismatch"):
        await action_results.consume_authenticated_once(
            "actor-bound-token",
            auth,
            receipt=receipt.model_copy(update={"action_name": "profile.delete"}),
        )

    consumed = await action_results.consume_authenticated_once(
        "actor-bound-token",
        auth,
        receipt=receipt,
    )

    assert consumed.result_id == published.result_id
    assert consumed.document["profile_id"] == str(target_profile_id)
    with pytest.raises(PermissionError, match="action_result_consumed"):
        await action_results.consume_authenticated_once("actor-bound-token", auth, receipt=receipt)


def test_lifecycle_actions_are_external_not_database_local() -> None:
    registry = ActionProviderRegistry()
    provider = _provider()

    registry.register_external(provider, replay_policy="idempotent_resume")

    for name in ("memory.export", "profile.export", "profile.delete"):
        registration = registry.get(name)
        assert registration.effect_kind == "external_post_commit"
        assert registration.replay_policy == "idempotent_resume"
        assert registration.provider_name == "lifecycle"


@pytest.mark.asyncio
async def test_profile_delete_provider_receipts_only_after_reconciliation() -> None:
    profile_id = uuid4()
    proposal = _profile_proposal(
        action_name="profile.delete",
        profile_id=profile_id,
        household_id=uuid4(),
        actor_id=uuid4(),
    )
    receipts = _ReceiptFactory()
    deletion = _DeletionService(fails_once=True)
    provider = _provider(deletion_service=deletion, receipts=receipts)

    with pytest.raises(ManagedBackupReconciliationPending):
        await provider.execute(proposal, _auth(proposal.binding))

    assert receipts.calls == []

    receipt = await provider.execute(proposal, _auth(proposal.binding))

    assert type(receipt) is ActionReceipt
    assert receipt.outcome == "executed"
    assert receipts.calls == [(proposal.draft.proposal_id, "lifecycle")]
    assert deletion.calls == 2


@pytest.mark.asyncio
async def test_real_profile_delete_service_completes_backup_reconciled_job() -> None:
    profile_id = uuid4()
    command, auth = _profile_delete_command(profile_id)
    sessions = _Sessions(profile_id)
    data = _ProfileData(profile_id)
    jobs = _DeletionJobs()
    backups = ManagedBackupCatalog(profile_backup_ids={profile_id: (uuid4(), uuid4())})
    database = _DatabaseMaintenance()
    service = ProfileDeletionService(
        source_integrity=_CleanProfileSearchIntegrity(),
        sessions=sessions,
        profile_data=data,
        deletion_jobs=jobs,
        backups=backups,
        database=database,
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
    )

    outcome = await service.delete_or_resume(command, auth)

    assert outcome.state == "complete"
    assert sessions.active_by_profile[profile_id] == ()
    assert data.profile_rows == set()
    assert data.memory_rows == set()
    assert data.embeddings == set()
    assert data.pseudonym_mappings == set()
    assert backups.contains_profile(profile_id) is False
    assert database.checkpoints == 1
    assert jobs.job.post_deletion_backup_id == outcome.post_deletion_backup_id


@pytest.mark.asyncio
async def test_sql_profile_deletion_cascade_closes_seeded_inventory_without_resurrection(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    search_route = _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
    )
    await _seed_deleted_profile_memory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
    )
    before = _usable_inventory_counts(lifecycle_database, profile_id=profile_id)
    assert all(count == 1 for count in before.values()), before
    assert _search_budget_state(
        lifecycle_database,
        search_route.budget_reservation_id,
    ) == ("reserved", "not_claimed", None, None)

    command, auth = _profile_delete_command_for(
        profile_id=profile_id,
        household_id=household_id,
        actor_id=profile_id,
    )
    factory, service = _sql_profile_deletion_service(
        lifecycle_database,
        clock=_MutableClock(NOW),
        backups=_CompletingManagedBackupCatalog(),
    )
    try:
        outcome = await service.delete_or_resume(command, auth)
        after = _usable_inventory_counts(lifecycle_database, profile_id=profile_id)
        budget_after = _search_budget_state(
            lifecycle_database,
            search_route.budget_reservation_id,
        )
        replay = await service.delete_or_resume(command, auth)
        replay_after = _usable_inventory_counts(lifecycle_database, profile_id=profile_id)
        replay_budget_after = _search_budget_state(
            lifecycle_database,
            search_route.budget_reservation_id,
        )
    finally:
        await factory.aclose()

    assert outcome.state == "complete"
    assert all(count == 0 for count in after.values()), after
    assert budget_after[0:3] == ("released", "finished", None)
    assert budget_after[3] is not None
    assert replay_budget_after == budget_after
    assert replay == outcome
    assert replay_after == after


@pytest.mark.asyncio
@pytest.mark.parametrize("closure_offset", (-1, 0, 1))
async def test_profile_destroyer_closes_real_pending_requests_at_every_deadline_boundary(
    lifecycle_database: _LifecycleDatabase,
    closure_offset: int,
) -> None:
    household_id, profile_id, session_id = uuid4(), uuid4(), uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
        session_id=session_id,
        profile_class="owner",
    )
    keys = _task1_test_keys()
    clock = _MutableClock(NOW)
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        lifecycle_database.engine, clock, keys
    )
    try:
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            action_authorities_installed=True,
        )
        runtime = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)),
                "budget-evidence-v1",
                clock,
            ),
        )
        await LocalCredentialBootstrapService(
            identity.identity_services.authentication
        ).provision_credential(
            household_id=household_id,
            subject_id=profile_id,
            factor="passkey",
            capability="owner_admin",
            secret=OWNER_PASSKEY_SECRET,
        )
        deadline = NOW + timedelta(minutes=5)
        deletion = await _stage_runtime_profile_delete(
            runtime=runtime,
            factory=factory,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
        )
        inventory_action = await _stage_runtime_profile_export(
            runtime=runtime,
            factory=factory,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
            expires_at=deadline,
        )
        memory = await _stage_runtime_profile_memory(
            runtime=runtime,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
            expires_at=deadline,
        )
        await _record_accepted_profile_action(
            factory=factory,
            authentication=identity.identity_services.authentication,
            keys=keys,
            staged=inventory_action,
        )
        decision_rows = _profile_approval_event_rows(
            lifecycle_database,
            "action",
            inventory_action.proposal_id,
        )
        assert len(decision_rows) == 1
        decision = _open_profile_event(
            keys,
            "action",
            inventory_action.proposal_id,
            decision_rows[0],
        )
        assert type(decision) is ApprovalDecisionEvidence
        assert decision.cause == "accepted_action"
        clock.current = deadline + timedelta(seconds=closure_offset)
        command = LifecycleActionCommandMapper(
            ActionParameterBindingVerifier(
                keys.action_parameters.root_key,
                key_id=keys.action_parameters.key_id,
            )
        ).profile_delete(deletion.validated.draft, deletion.validated.binding)
        auth = _auth(deletion.validated.binding)
        await SqlProfileDeletionJobRepository(factory, clock).begin_or_resume(command, auth)
        destroyer = SqlProfileDataDestroyer(
            factory,
            clock,
            budget_guard=factory_budget_guard,
            closures=_profile_approval_closures(keys),
        )

        first = await destroyer.destroy_profile_data(profile_id, 3, auth)
        action_rows = _profile_approval_event_rows(
            lifecycle_database,
            "action",
            inventory_action.proposal_id,
        )
        memory_rows = _profile_approval_event_rows(
            lifecycle_database,
            "memory",
            memory.draft.proposal_id,
        )
        replay = await destroyer.destroy_profile_data(profile_id, 3, auth)
    finally:
        await factory.aclose()

    assert replay == first
    assert (
        _profile_approval_event_rows(
            lifecycle_database,
            "action",
            inventory_action.proposal_id,
        )
        == action_rows
    )
    assert (
        _profile_approval_event_rows(
            lifecycle_database,
            "memory",
            memory.draft.proposal_id,
        )
        == memory_rows
    )
    assert (
        _profile_approval_event_rows(
            lifecycle_database,
            "action",
            deletion.proposal_id,
        )
        == ()
    )
    assert len(action_rows) == 2
    opened_action = tuple(
        _open_profile_event(keys, "action", inventory_action.proposal_id, row)
        for row in action_rows
    )
    retained_decision = next(row for row in opened_action if type(row) is ApprovalDecisionEvidence)
    action_closure = next(row for row in opened_action if type(row) is ApprovalClosureEvidence)
    assert retained_decision == decision
    assert len(memory_rows) == 1
    memory_closure = _open_profile_event(
        keys,
        "memory",
        memory.draft.proposal_id,
        memory_rows[0],
    )
    assert type(memory_closure) is ApprovalClosureEvidence
    for request_id, namespace, closure in (
        (inventory_action.proposal_id, "action", action_closure),
        (memory.draft.proposal_id, "memory", memory_closure),
    ):
        request = _profile_approval_request(lifecycle_database, keys, namespace, request_id)
        assert (
            closure.request_commitment
            == _profile_approval_signer(keys).seal_request(request).commitment
        )
        assert closure.cause == "profile_deleted"
        assert closure.actor_subject_id == profile_id
        assert closure.closed_at == clock.now()
    with lifecycle_database.engine.connect() as connection:
        statuses = (
            connection.exec_driver_sql(
                "SELECT status FROM action_proposals WHERE id=?",
                (str(inventory_action.proposal_id),),
            ).scalar_one(),
            connection.exec_driver_sql(
                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                (str(memory.draft.proposal_id),),
            ).scalar_one(),
        )
        legacy_events = connection.exec_driver_sql(
            "SELECT count(*) FROM action_approval_event_evidence AS event "
            "JOIN action_proposals AS proposal ON proposal.id=event.request_id "
            "WHERE proposal.approval_evidence_format=0"
        ).scalar_one()
    assert statuses == ("expired", "expired")
    assert legacy_events == 0


@pytest.mark.asyncio
async def test_profile_destroyer_cascade_retry_preserves_first_closure_bytes(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    (
        factory,
        clock,
        profile_id,
        deletion,
        action,
        memory,
        auth,
        identity,
        factory_budget_guard,
    ) = await _profile_closure_scenario(lifecycle_database)
    try:
        keys = _task1_test_keys()
        destroyer = SqlProfileDataDestroyer(
            factory,
            clock,
            budget_guard=factory_budget_guard,
            closures=_profile_approval_closures(keys),
            subject_revocations=identity.subject_revocation_cascade,
        )

        first_receipt = await destroyer.destroy_profile_data(profile_id, 3, auth)
        first_rows = {
            ("action", action.proposal_id): _profile_approval_event_rows(
                lifecycle_database,
                "action",
                action.proposal_id,
            ),
            ("memory", memory.draft.proposal_id): _profile_approval_event_rows(
                lifecycle_database,
                "memory",
                memory.draft.proposal_id,
            ),
            ("action", deletion.proposal_id): _profile_approval_event_rows(
                lifecycle_database,
                "action",
                deletion.proposal_id,
            ),
        }
        with lifecycle_database.engine.connect() as connection:
            revoked_state = connection.exec_driver_sql(
                "SELECT active,version,revoked_at FROM subjects WHERE id=?",
                (str(profile_id),),
            ).one()
        assert revoked_state == (0, 4, utc_storage(clock.now()))

        for (namespace, request_id), rows in first_rows.items():
            assert len(rows) == 1
            closure = _open_profile_event(keys, namespace, request_id, rows[0])
            assert type(closure) is ApprovalClosureEvidence
            assert closure.cause == "subject_revoked"
            assert closure.actor_subject_id is None
            assert closure.closed_at == clock.now()

        replay_receipt = await destroyer.destroy_profile_data(profile_id, 3, auth)
        replay_rows = {
            key: _profile_approval_event_rows(
                lifecycle_database,
                key[0],
                key[1],
            )
            for key in first_rows
        }
    finally:
        await factory.aclose()

    assert replay_receipt == first_receipt
    assert replay_rows == first_rows


@pytest.mark.asyncio
async def test_profile_destroyer_damaged_selected_request_rolls_back_every_inventory_effect(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    (
        factory,
        clock,
        profile_id,
        _deletion,
        action,
        memory,
        auth,
        _identity,
        factory_budget_guard,
    ) = await _profile_closure_scenario(lifecycle_database)
    try:
        with lifecycle_database.engine.begin() as connection:
            payload, key_id, _mac = connection.exec_driver_sql(
                "SELECT payload,key_id,mac FROM memory_approval_request_evidence "
                "WHERE request_id=? AND request_version=1",
                (str(memory.draft.proposal_id),),
            ).one()
            connection.exec_driver_sql(
                "DELETE FROM memory_approval_request_evidence "
                "WHERE request_id=? AND request_version=1",
                (str(memory.draft.proposal_id),),
            )
            connection.exec_driver_sql(
                "INSERT INTO memory_approval_request_evidence "
                "(request_id,request_version,payload,key_id,mac) VALUES (?,1,?,?,?)",
                (str(memory.draft.proposal_id), payload, key_id, "A" * 43 + "="),
            )
        baseline = _profile_closure_snapshot(lifecycle_database)
        with lifecycle_database.engine.connect() as connection:
            timer_state_before = connection.exec_driver_sql(
                "SELECT state FROM timers WHERE subject_id=? ORDER BY timer_id LIMIT 1",
                (str(profile_id),),
            ).scalar_one()
        witnessed: list[tuple[str, str, int, str]] = []

        def witness_inventory_update(
            connection,
            _cursor,
            statement,
            _parameters,
            _context,
            _executemany,
        ) -> None:
            if not statement.startswith("UPDATE memory_proposals SET status='expired'"):
                return
            witnessed.append(
                (
                    connection.exec_driver_sql(
                        "SELECT status FROM action_proposals WHERE id=?",
                        (str(action.proposal_id),),
                    ).scalar_one(),
                    connection.exec_driver_sql(
                        "SELECT status FROM memory_proposals WHERE proposal_id=?",
                        (str(memory.draft.proposal_id),),
                    ).scalar_one(),
                    connection.exec_driver_sql(
                        "SELECT active FROM subjects WHERE id=?",
                        (str(profile_id),),
                    ).scalar_one(),
                    connection.exec_driver_sql(
                        "SELECT state FROM timers WHERE subject_id=? ORDER BY timer_id LIMIT 1",
                        (str(profile_id),),
                    ).scalar_one(),
                )
            )

        event.listen(lifecycle_database.engine, "after_cursor_execute", witness_inventory_update)
        try:
            with pytest.raises(ValueError, match="^invalid approval evidence$"):
                await SqlProfileDataDestroyer(
                    factory,
                    clock,
                    budget_guard=factory_budget_guard,
                    closures=_profile_approval_closures(_task1_test_keys()),
                ).destroy_profile_data(
                    profile_id,
                    3,
                    auth,
                )
        finally:
            event.remove(
                lifecycle_database.engine,
                "after_cursor_execute",
                witness_inventory_update,
            )

        assert witnessed == [("expired", "expired", 1, timer_state_before)]
        assert _profile_closure_snapshot(lifecycle_database) == baseline
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_profile_destroyer_cancellation_after_closure_callback_commits_nothing(
    lifecycle_database: _LifecycleDatabase,
    monkeypatch,
) -> None:
    (
        factory,
        clock,
        profile_id,
        _deletion,
        action,
        memory,
        auth,
        _identity,
        factory_budget_guard,
    ) = await _profile_closure_scenario(lifecycle_database)
    task: asyncio.Task[object] | None = None
    waiter: asyncio.Task[bool] | None = None
    release: asyncio.Event | None = None
    try:
        baseline = _profile_closure_snapshot(lifecycle_database)
        callback_returned = asyncio.Event()
        release = asyncio.Event()
        observed: list[tuple[int, str, str, int, int]] = []
        original_run_sync = AsyncUnitOfWork.run_sync

        async def pause_after_destroy_callback(self, operation):
            result = await original_run_sync(self, operation)
            if operation.__name__ == "destroy_in_tx":
                observed.append(
                    await original_run_sync(
                        self,
                        lambda tx: (
                            tx.exec_driver_sql(
                                "SELECT active FROM subjects WHERE id=?",
                                (str(profile_id),),
                            ).scalar_one(),
                            tx.exec_driver_sql(
                                "SELECT status FROM action_proposals WHERE id=?",
                                (str(action.proposal_id),),
                            ).scalar_one(),
                            tx.exec_driver_sql(
                                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                                (str(memory.draft.proposal_id),),
                            ).scalar_one(),
                            tx.exec_driver_sql(
                                "SELECT count(*) FROM action_approval_event_evidence "
                                "WHERE request_id=? AND record_kind='closure'",
                                (str(action.proposal_id),),
                            ).scalar_one(),
                            tx.exec_driver_sql(
                                "SELECT count(*) FROM memory_approval_event_evidence "
                                "WHERE request_id=? AND record_kind='closure'",
                                (str(memory.draft.proposal_id),),
                            ).scalar_one(),
                        ),
                    )
                )
                callback_returned.set()
                await release.wait()
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", pause_after_destroy_callback)
        task = asyncio.create_task(
            SqlProfileDataDestroyer(
                factory,
                clock,
                budget_guard=factory_budget_guard,
                closures=_profile_approval_closures(_task1_test_keys()),
            ).destroy_profile_data(
                profile_id,
                3,
                auth,
            )
        )
        waiter = asyncio.create_task(callback_returned.wait())
        done, _pending = await asyncio.wait(
            {task, waiter},
            timeout=5,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if not done:
            pytest.fail("profile closure callback gate timed out")
        if task in done:
            result = task.result()
            pytest.fail(f"profile destroy completed before closure gate: {result!r}")
        assert waiter in done and waiter.result() is True
        assert observed == [(0, "expired", "expired", 1, 1)]
        task.cancel()
    finally:
        primary_error = sys.exception()
        cleanup_errors: list[BaseException] = []
        if release is not None:
            release.set()
        for owned in (waiter, task):
            if owned is not None and not owned.done():
                owned.cancel()
        for owned in (waiter, task):
            if owned is not None:
                try:
                    await owned
                except asyncio.CancelledError:
                    pass
                except BaseException as cleanup_error:
                    if cleanup_error is not primary_error:
                        cleanup_errors.append(cleanup_error)
        try:
            await factory.aclose()
        except BaseException as cleanup_error:
            cleanup_errors.append(cleanup_error)
        if cleanup_errors:
            if primary_error is not None:
                for cleanup_error in cleanup_errors:
                    primary_error.add_note(
                        "additional profile cancellation cleanup failure: "
                        f"{type(cleanup_error).__name__}: {cleanup_error}"
                    )
            else:
                cleanup_error = cleanup_errors[0]
                for additional_error in cleanup_errors[1:]:
                    cleanup_error.add_note(
                        "additional profile cancellation cleanup failure: "
                        f"{type(additional_error).__name__}: {additional_error}"
                    )
                raise cleanup_error

    assert task is not None
    if not task.cancelled():
        result = task.result()
        pytest.fail(f"profile destroy escaped cancellation: {result!r}")
    assert task.cancelled()
    assert _profile_closure_snapshot(lifecycle_database) == baseline


@pytest.mark.asyncio
async def test_self_profile_delete_finalizes_and_cancels_announcing_timer(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    session_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
        session_id=session_id,
        profile_class="owner",
        include_announcing_timer=True,
    )
    before = _usable_inventory_counts(lifecycle_database, profile_id=profile_id)
    assert before["timers"] == 2
    assert before["action_proposals"] == 1

    keys = _task1_test_keys()
    clock = _MutableClock(NOW)
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        lifecycle_database.engine,
        clock,
        keys,
    )
    try:
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            action_authorities_installed=True,
        )
        runtime = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)),
                "budget-evidence-v1",
                clock,
            ),
        )
        provider = build_sqlcipher_lifecycle_external_action_provider(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            receipts=runtime.action_receipts,
            action_results=runtime.action_results,
            memory_queries=runtime.memory_queries,
            subject_revocations=identity.subject_revocation_cascade,
            backups=_CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(lifecycle_database.path.parent),
        )
        install_lifecycle_external_action_provider(
            runtime.action_provider_registry,
            provider,
        )
        await LocalCredentialBootstrapService(
            identity.identity_services.authentication
        ).provision_credential(
            household_id=household_id,
            subject_id=profile_id,
            factor="passkey",
            capability="owner_admin",
            secret=OWNER_PASSKEY_SECRET,
        )
        staged = await _stage_runtime_profile_delete(
            runtime=runtime,
            factory=factory,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
        )
        inventory_action = await _stage_runtime_profile_export(
            runtime=runtime,
            factory=factory,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
        )
        inventory_memory = await _stage_runtime_profile_memory(
            runtime=runtime,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
        )
        await _record_accepted_profile_action(
            factory=factory,
            authentication=identity.identity_services.authentication,
            keys=keys,
            staged=inventory_action,
        )
        grant_id = await _passkey_grant_for_action(
            authentication=identity.identity_services.authentication,
            staged=staged,
            subject_id=profile_id,
        )

        receipt = await runtime.action_mutations.execute(staged.proposal_id, grant_id)

        async with factory() as uow:
            reloaded = await runtime.action_proposals.reload_validated_in_uow(
                uow,
                staged.proposal_id,
            )
            claim = await uow.action_execution_claims.get_by_proposal(staged.proposal_id)
            await uow.rollback()
    finally:
        await factory.aclose()

    assert receipt.action_name == "profile.delete"
    assert receipt.proposal_id == staged.proposal_id
    assert reloaded.status == "executed"
    assert reloaded.execution_receipt_id == receipt.receipt_id
    assert claim is not None
    assert claim.state == "succeeded"
    assert claim.receipt_id == receipt.receipt_id
    after = _usable_inventory_counts(lifecycle_database, profile_id=profile_id)
    assert all(count == 0 for count in after.values()), after
    with lifecycle_database.engine.connect() as connection:
        timers = (
            connection.exec_driver_sql(
                "SELECT state,claim_id,claimed_at,terminal_at,cancel_idempotency_key "
                "FROM timers WHERE subject_id=? ORDER BY due_at,timer_id",
                (str(profile_id),),
            )
            .mappings()
            .all()
        )
        unrelated_proposals = connection.exec_driver_sql(
            "SELECT count(*) FROM action_proposals "
            "WHERE subject_id=? AND id<>? AND status='pending'",
            (str(profile_id), str(staged.proposal_id)),
        ).scalar_one()
    assert len(timers) == 2
    assert unrelated_proposals == 0
    assert all(row["state"] == "cancelled" for row in timers)
    assert all(row["claim_id"] is None and row["claimed_at"] is None for row in timers)
    assert all(row["terminal_at"] is not None for row in timers)
    assert all(row["cancel_idempotency_key"] is not None for row in timers)
    action_events = _profile_approval_event_rows(
        lifecycle_database,
        "action",
        inventory_action.proposal_id,
    )
    memory_events = _profile_approval_event_rows(
        lifecycle_database,
        "memory",
        inventory_memory.draft.proposal_id,
    )
    deletion_events = _profile_approval_event_rows(
        lifecycle_database,
        "action",
        staged.proposal_id,
    )
    assert len(action_events) == 2
    assert len(memory_events) == 1
    assert len(deletion_events) == 2
    for namespace, request_id, rows in (
        ("action", inventory_action.proposal_id, action_events),
        ("memory", inventory_memory.draft.proposal_id, memory_events),
        ("action", staged.proposal_id, deletion_events),
    ):
        closure = next(
            _open_profile_event(keys, namespace, request_id, row)
            for row in rows
            if row[2] == "closure"
        )
        assert type(closure) is ApprovalClosureEvidence
        assert closure.cause == "subject_revoked"
        assert closure.actor_subject_id is None
        assert closure.closed_at == NOW
    # The deletion proposal is excluded by the profile inventory selector; its
    # closure comes only from the earlier subject-authority cascade.
    assert next(row for row in deletion_events if row[2] == "closure")


@pytest.mark.asyncio
async def test_self_profile_delete_replay_finalizes_after_post_provider_crash(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    session_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
        session_id=session_id,
        profile_class="owner",
    )

    keys = _task1_test_keys()
    clock = _MutableClock(NOW)
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        lifecycle_database.engine,
        clock,
        keys,
    )
    try:
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            action_authorities_installed=True,
        )
        runtime = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)),
                "budget-evidence-v1",
                clock,
            ),
        )
        provider = build_sqlcipher_lifecycle_external_action_provider(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            receipts=runtime.action_receipts,
            action_results=runtime.action_results,
            memory_queries=runtime.memory_queries,
            subject_revocations=identity.subject_revocation_cascade,
            backups=_CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(lifecycle_database.path.parent),
        )
        install_lifecycle_external_action_provider(
            runtime.action_provider_registry,
            provider,
        )
        await LocalCredentialBootstrapService(
            identity.identity_services.authentication
        ).provision_credential(
            household_id=household_id,
            subject_id=profile_id,
            factor="passkey",
            capability="owner_admin",
            secret=OWNER_PASSKEY_SECRET,
        )
        staged = await _stage_runtime_profile_delete(
            runtime=runtime,
            factory=factory,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
        )
        grant_id = await _passkey_grant_for_action(
            authentication=identity.identity_services.authentication,
            staged=staged,
            subject_id=profile_id,
        )
        async with factory() as uow:
            prepared = await runtime.action_mutations.execute_in_uow(
                uow,
                staged.proposal_id,
                grant_id,
            )
            await uow.commit()
        assert type(prepared) is PreparedExternalExecution
        auth = await _consumed_auth_for_action(
            factory=factory,
            authentication=identity.identity_services.authentication,
            staged=staged,
            grant_id=grant_id,
        )
        async with factory() as uow:
            sent = await uow.action_execution_claims.mark_sent(prepared.claim_id, clock.now())
            await uow.commit()
        assert sent.state == "sent"

        first_receipt = await provider.execute(staged.validated, auth)
        assert type(first_receipt) is ActionReceipt
        assert first_receipt.action_name == "profile.delete"
        first_evidence_rows = _profile_approval_event_rows(
            lifecycle_database,
            "action",
            staged.proposal_id,
        )
        assert len(first_evidence_rows) == 2
        first_closure = next(
            _open_profile_event(keys, "action", staged.proposal_id, row)
            for row in first_evidence_rows
            if row[2] == "closure"
        )
        assert type(first_closure) is ApprovalClosureEvidence
        assert first_closure.cause == "subject_revoked"
        assert first_closure.actor_subject_id is None
    finally:
        await factory.aclose()

    with lifecycle_database.engine.connect() as connection:
        crash_window = (
            connection.exec_driver_sql(
                "SELECT proposal.status AS proposal_status,claim.state AS claim_state,"
                "subjects.active AS active,subjects.revoked_at AS revoked_at,"
                "job.state AS deletion_state,"
                "(SELECT count(*) FROM action_receipts WHERE proposal_id=proposal.id) "
                "AS receipt_count "
                "FROM action_proposals AS proposal "
                "JOIN action_execution_claims AS claim ON claim.proposal_id=proposal.id "
                "JOIN subjects ON subjects.id=proposal.subject_id "
                "JOIN idempotency_receipts AS job ON job.operation='profile.delete' "
                "AND job.scope=proposal.resource_scope "
                "AND job.idempotency_key=proposal.idempotency_key "
                "WHERE proposal.id=?",
                (str(staged.proposal_id),),
            )
            .mappings()
            .one()
        )
    assert crash_window == {
        "proposal_status": "pending",
        "claim_state": "sent",
        "active": 0,
        "revoked_at": utc_storage(NOW),
        "deletion_state": "complete",
        "receipt_count": 0,
    }

    clock.current = staged.expires_at + timedelta(seconds=1)
    assert clock.now() > staged.expires_at

    restarted_factory, restarted_factory_budget_guard = build_test_task1_accounting_factory(
        lifecycle_database.engine,
        clock,
        keys,
    )
    try:
        restarted_identity = build_task1_identity_container(
            restarted_factory,
            clock,
            keys,
            budget_guard=restarted_factory_budget_guard,
            action_authorities_installed=True,
        )
        restarted_runtime = build_sqlcipher_action_memory_runtime(
            restarted_factory,
            clock,
            keys,
            identity_services=restarted_identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)),
                "budget-evidence-v1",
                clock,
            ),
        )
        restarted_provider = build_sqlcipher_lifecycle_external_action_provider(
            restarted_factory,
            clock,
            keys,
            budget_guard=restarted_factory_budget_guard,
            receipts=restarted_runtime.action_receipts,
            action_results=restarted_runtime.action_results,
            memory_queries=restarted_runtime.memory_queries,
            subject_revocations=restarted_identity.subject_revocation_cascade,
            backups=_CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(lifecycle_database.path.parent),
        )
        install_lifecycle_external_action_provider(
            restarted_runtime.action_provider_registry,
            restarted_provider,
        )

        replay_receipt = await restarted_runtime.action_mutations.complete_post_commit(
            prepared.claim_id
        )
        async with restarted_factory() as uow:
            reloaded = await restarted_runtime.action_proposals.reload_validated_in_uow(
                uow,
                staged.proposal_id,
            )
            claim = await uow.action_execution_claims.get_by_proposal(staged.proposal_id)
            await uow.rollback()
    finally:
        await restarted_factory.aclose()

    assert replay_receipt.receipt_id == first_receipt.receipt_id
    assert replay_receipt.proposal_id == first_receipt.proposal_id
    assert replay_receipt.household_id == first_receipt.household_id
    assert replay_receipt.action_name == first_receipt.action_name
    assert replay_receipt.resource_scope == first_receipt.resource_scope
    assert replay_receipt.resource_id == first_receipt.resource_id
    assert replay_receipt.idempotency_key == first_receipt.idempotency_key
    assert replay_receipt.outcome == first_receipt.outcome
    assert replay_receipt.reason_code == first_receipt.reason_code
    assert replay_receipt.occurred_at == clock.current
    assert replay_receipt.occurred_at > staged.expires_at
    assert reloaded.status == "executed"
    assert reloaded.execution_receipt_id == replay_receipt.receipt_id
    assert claim is not None
    assert claim.state == "succeeded"
    assert claim.receipt_id == replay_receipt.receipt_id
    assert (
        _profile_approval_event_rows(
            lifecycle_database,
            "action",
            staged.proposal_id,
        )
        == first_evidence_rows
    )


@pytest.mark.asyncio
async def test_expired_self_profile_delete_replay_without_completed_outcome_fails_closed(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    session_id = uuid4()
    _seed_deletion_inventory(
        lifecycle_database,
        household_id=household_id,
        profile_id=profile_id,
        actor_id=profile_id,
        session_id=session_id,
        profile_class="owner",
    )

    keys = _task1_test_keys()
    clock = _MutableClock(NOW)
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        lifecycle_database.engine,
        clock,
        keys,
    )
    try:
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            action_authorities_installed=True,
        )
        runtime = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)),
                "budget-evidence-v1",
                clock,
            ),
        )
        provider = build_sqlcipher_lifecycle_external_action_provider(
            factory,
            clock,
            keys,
            budget_guard=factory_budget_guard,
            receipts=runtime.action_receipts,
            action_results=runtime.action_results,
            memory_queries=runtime.memory_queries,
            subject_revocations=identity.subject_revocation_cascade,
            backups=_CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(lifecycle_database.path.parent),
        )
        install_lifecycle_external_action_provider(
            runtime.action_provider_registry,
            provider,
        )
        await LocalCredentialBootstrapService(
            identity.identity_services.authentication
        ).provision_credential(
            household_id=household_id,
            subject_id=profile_id,
            factor="passkey",
            capability="owner_admin",
            secret=OWNER_PASSKEY_SECRET,
        )
        staged = await _stage_runtime_profile_delete(
            runtime=runtime,
            factory=factory,
            keys=keys,
            household_id=household_id,
            profile_id=profile_id,
            session_id=session_id,
        )
        grant_id = await _passkey_grant_for_action(
            authentication=identity.identity_services.authentication,
            staged=staged,
            subject_id=profile_id,
        )
        async with factory() as uow:
            prepared = await runtime.action_mutations.execute_in_uow(
                uow,
                staged.proposal_id,
                grant_id,
            )
            await uow.commit()
        assert type(prepared) is PreparedExternalExecution
        async with factory() as uow:
            sent = await uow.action_execution_claims.mark_sent(prepared.claim_id, clock.now())
            await uow.commit()
        assert sent.state == "sent"
    finally:
        await factory.aclose()

    with lifecycle_database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE subjects SET active=0,authority_generation=2,version=4,"
            "revoked_at=?,updated_at=? WHERE id=?",
            (utc_storage(NOW), utc_storage(NOW), str(profile_id)),
        )
        crash_window = (
            connection.exec_driver_sql(
                "SELECT proposal.status AS proposal_status,claim.state AS claim_state,"
                "subjects.active AS active,subjects.authority_generation AS generation,"
                "(SELECT count(*) FROM action_receipts WHERE proposal_id=proposal.id) "
                "AS receipt_count,"
                "(SELECT count(*) FROM idempotency_receipts "
                "WHERE operation='profile.delete' "
                "AND scope=proposal.resource_scope "
                "AND idempotency_key=proposal.idempotency_key) AS deletion_job_count "
                "FROM action_proposals AS proposal "
                "JOIN action_execution_claims AS claim ON claim.proposal_id=proposal.id "
                "JOIN subjects ON subjects.id=proposal.subject_id "
                "WHERE proposal.id=?",
                (str(staged.proposal_id),),
            )
            .mappings()
            .one()
        )
    assert crash_window == {
        "proposal_status": "pending",
        "claim_state": "sent",
        "active": 0,
        "generation": 2,
        "receipt_count": 0,
        "deletion_job_count": 0,
    }

    clock.current = staged.expires_at + timedelta(seconds=1)
    assert clock.now() > staged.expires_at

    restarted_factory, restarted_factory_budget_guard = build_test_task1_accounting_factory(
        lifecycle_database.engine,
        clock,
        keys,
    )
    try:
        restarted_identity = build_task1_identity_container(
            restarted_factory,
            clock,
            keys,
            budget_guard=restarted_factory_budget_guard,
            action_authorities_installed=True,
        )
        restarted_runtime = build_sqlcipher_action_memory_runtime(
            restarted_factory,
            clock,
            keys,
            identity_services=restarted_identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)),
                "budget-evidence-v1",
                clock,
            ),
        )
        restarted_provider = build_sqlcipher_lifecycle_external_action_provider(
            restarted_factory,
            clock,
            keys,
            budget_guard=restarted_factory_budget_guard,
            receipts=restarted_runtime.action_receipts,
            action_results=restarted_runtime.action_results,
            memory_queries=restarted_runtime.memory_queries,
            subject_revocations=restarted_identity.subject_revocation_cascade,
            backups=_CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(lifecycle_database.path.parent),
        )
        install_lifecycle_external_action_provider(
            restarted_runtime.action_provider_registry,
            restarted_provider,
        )

        with pytest.raises(PermissionError, match="current_subject_authority_required"):
            await restarted_runtime.action_mutations.complete_post_commit(prepared.claim_id)
    finally:
        await restarted_factory.aclose()

    with lifecycle_database.engine.connect() as connection:
        settled = (
            connection.exec_driver_sql(
                "SELECT proposal.status AS proposal_status,claim.state AS claim_state,"
                "(SELECT count(*) FROM action_receipts WHERE proposal_id=proposal.id) "
                "AS receipt_count,"
                "(SELECT count(*) FROM idempotency_receipts "
                "WHERE operation='profile.delete' "
                "AND scope=proposal.resource_scope "
                "AND idempotency_key=proposal.idempotency_key) AS deletion_job_count "
                "FROM action_proposals AS proposal "
                "JOIN action_execution_claims AS claim ON claim.proposal_id=proposal.id "
                "WHERE proposal.id=?",
                (str(staged.proposal_id),),
            )
            .mappings()
            .one()
        )
    assert settled == {
        "proposal_status": "pending",
        "claim_state": "settled_subject_revoked",
        "receipt_count": 0,
        "deletion_job_count": 0,
    }


@pytest.mark.asyncio
async def test_sql_managed_backup_catalog_deletes_existing_snapshots_and_replay_does_not_resurrect(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    survivor_profile_id = uuid4()
    old_backup_id = uuid4()
    survivor_backup_id = uuid4()
    now_text = utc_storage(NOW)
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(
            connection,
            household_id=household_id,
            speaker_subject_id=profile_id,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
        )
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=survivor_profile_id,
        )
        for backup_id, indexed_profile_id in (
            (old_backup_id, profile_id),
            (survivor_backup_id, survivor_profile_id),
        ):
            manifest_sha256 = (backup_id.hex * 2)[:64]
            connection.exec_driver_sql(
                "INSERT INTO managed_backups "
                "(backup_id,household_id,proposal_id,create_idempotency_key,recipient_key_id,"
                "path,confirmation_label,manifest_json,manifest_sha256,archive_id,state,"
                "integrity_state,created_at,completed_at,verified_at,content_indexed_at,restore_run_id,"
                "restore_started_at,restored_at,last_error) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(backup_id),
                    str(household_id),
                    str(uuid4()),
                    str(uuid4()),
                    "owner-recovery-v1",
                    str(lifecycle_database.path.parent / f"{backup_id}.ttbk"),
                    f"backup-{backup_id.hex[:12]}",
                    json.dumps(
                        {
                            "archive_id": backup_id.hex,
                            "chunk_count": 1,
                            "manifest_sha256": manifest_sha256,
                            "plaintext_sha256": "a" * 64,
                            "total_plaintext_bytes": 1,
                        },
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    ),
                    manifest_sha256,
                    backup_id.hex,
                    "verified",
                    "verified",
                    now_text,
                    now_text,
                    now_text,
                    now_text,
                    None,
                    None,
                    None,
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO managed_backup_profile_index "
                "(backup_id,profile_id,evidence_sha256,indexed_at) VALUES (?,?,?,?)",
                (
                    str(backup_id),
                    str(indexed_profile_id),
                    hashlib.sha256(
                        f"test-index:{backup_id}:{indexed_profile_id}".encode("ascii")
                    ).hexdigest(),
                    now_text,
                ),
            )
    command, auth = _profile_delete_command_for(
        profile_id=profile_id,
        household_id=household_id,
        actor_id=profile_id,
    )
    factory, service = _sql_profile_deletion_service(
        lifecycle_database,
        clock=_MutableClock(NOW),
        backups=None,
    )
    try:
        outcome = await service.delete_or_resume(command, auth)
        replay = await service.delete_or_resume(command, auth)
    finally:
        await factory.aclose()

    assert replay == outcome
    assert outcome.post_deletion_backup_id == _post_deletion_backup_id(
        outcome.job_id,
        profile_id,
    )
    assert outcome.post_deletion_backup_id == post_deletion_backup_id(
        outcome.job_id,
        profile_id,
    )

    with lifecycle_database.engine.connect() as connection:
        job_state = connection.exec_driver_sql(
            "SELECT state FROM idempotency_receipts "
            "WHERE operation='profile.delete' AND scope=? AND idempotency_key=?",
            (f"profile:{profile_id}", str(command.idempotency_key)),
        ).scalar_one()
        backup_rows = (
            connection.exec_driver_sql(
                "SELECT backup_id,path,state,integrity_state,restore_run_id,manifest_sha256 "
                "FROM managed_backups ORDER BY backup_id"
            )
            .mappings()
            .all()
        )
        post_index_count = int(
            connection.exec_driver_sql(
                "SELECT count(*) FROM managed_backup_profile_index "
                "WHERE backup_id=? AND profile_id=?",
                (str(outcome.post_deletion_backup_id), str(profile_id)),
            ).scalar_one()
        )
    assert job_state == "complete"
    assert [row["backup_id"] for row in backup_rows] == sorted(
        [str(survivor_backup_id), str(outcome.post_deletion_backup_id)]
    )
    post_row = next(
        row for row in backup_rows if row["backup_id"] == str(outcome.post_deletion_backup_id)
    )
    post_path = Path(str(post_row["path"]))
    assert post_path.suffix == ".ttbk"
    assert post_path.exists()
    assert "post-deletion://" not in str(post_path)
    assert post_row["state"] == "verified"
    assert post_row["integrity_state"] == "verified"
    assert post_row["restore_run_id"] is None
    assert post_index_count == 0

    verify_dir = lifecycle_database.path.parent / "post-delete-verify"
    verify_dir.mkdir(mode=0o700)
    verify_dir.chmod(0o700)
    verified = BackupReader(verify_dir).verify(
        post_path,
        BackupIdentity.local_slot("local-slot", "local-slot-v1", BACKUP_LOCAL_SLOT_KEY),
    )
    assert verified.manifest.manifest_sha256 == post_row["manifest_sha256"]
    restored = open_sqlcipher(verified.path, SQLCIPHER_KEY)
    try:
        row = restored.execute(
            "SELECT active,revoked_at FROM subjects WHERE id=?",
            (str(profile_id),),
        ).fetchone()
    finally:
        restored.close()
    assert row is not None
    assert row[0] == 0
    assert row[1] is not None


@pytest.mark.asyncio
async def test_sql_managed_backup_catalog_blocks_deletion_during_containing_restore(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    backup_id = uuid4()
    restore_run_id = uuid4()
    now_text = utc_storage(NOW)
    manifest_sha256 = (backup_id.hex * 2)[:64]
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
        )
        connection.exec_driver_sql(
            "INSERT INTO managed_backups "
            "(backup_id,household_id,proposal_id,create_idempotency_key,recipient_key_id,"
            "path,confirmation_label,manifest_json,manifest_sha256,archive_id,state,"
            "integrity_state,created_at,completed_at,verified_at,content_indexed_at,restore_run_id,"
            "restore_started_at,restored_at,last_error) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(backup_id),
                str(household_id),
                str(uuid4()),
                str(uuid4()),
                "owner-recovery-v1",
                str(lifecycle_database.path.parent / f"{backup_id}.ttbk"),
                f"backup-{backup_id.hex[:12]}",
                json.dumps(
                    {
                        "archive_id": backup_id.hex,
                        "chunk_count": 1,
                        "manifest_sha256": manifest_sha256,
                        "plaintext_sha256": "a" * 64,
                        "total_plaintext_bytes": 1,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ),
                manifest_sha256,
                backup_id.hex,
                "restore_running",
                "verified",
                now_text,
                now_text,
                now_text,
                now_text,
                str(restore_run_id),
                now_text,
                None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO managed_backup_profile_index "
            "(backup_id,profile_id,evidence_sha256,indexed_at) VALUES (?,?,?,?)",
            (
                str(backup_id),
                str(profile_id),
                hashlib.sha256(f"test-index:{backup_id}:{profile_id}".encode("ascii")).hexdigest(),
                now_text,
            ),
        )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    try:
        with pytest.raises(
            ManagedBackupReconciliationPending,
            match="managed_backup_restore_in_progress",
        ):
            await SqlManagedBackupCatalog(factory, clock=lambda: NOW).delete_all_containing(
                profile_id
            )
    finally:
        await factory.aclose()

    with lifecycle_database.engine.connect() as connection:
        state = connection.exec_driver_sql(
            "SELECT state FROM managed_backups WHERE backup_id=?",
            (str(backup_id),),
        ).scalar_one()
    assert state == "restore_running"


@pytest.mark.asyncio
async def test_sql_managed_backup_catalog_blocks_deletion_when_backup_content_is_unindexed(
    lifecycle_database: _LifecycleDatabase,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    backup_id = uuid4()
    now_text = utc_storage(NOW)
    manifest_sha256 = (backup_id.hex * 2)[:64]
    with lifecycle_database.engine.begin() as connection:
        _insert_lifecycle_household(connection, household_id=household_id)
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=profile_id,
        )
        connection.exec_driver_sql(
            "INSERT INTO managed_backups "
            "(backup_id,household_id,proposal_id,create_idempotency_key,recipient_key_id,"
            "path,confirmation_label,manifest_json,manifest_sha256,archive_id,state,"
            "integrity_state,created_at,completed_at,verified_at,restore_run_id,"
            "restore_started_at,restored_at,last_error) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(backup_id),
                str(household_id),
                str(uuid4()),
                str(uuid4()),
                "owner-recovery-v1",
                str(lifecycle_database.path.parent / f"{backup_id}.ttbk"),
                f"backup-{backup_id.hex[:12]}",
                json.dumps(
                    {
                        "archive_id": backup_id.hex,
                        "chunk_count": 1,
                        "manifest_sha256": manifest_sha256,
                        "plaintext_sha256": "a" * 64,
                        "total_plaintext_bytes": 1,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ),
                manifest_sha256,
                backup_id.hex,
                "verified",
                "verified",
                now_text,
                now_text,
                now_text,
                None,
                None,
                None,
            ),
        )
    factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    try:
        with pytest.raises(
            ManagedBackupReconciliationPending,
            match="managed_backup_content_index_required",
        ):
            await SqlManagedBackupCatalog(factory, clock=lambda: NOW).delete_all_containing(
                profile_id
            )
    finally:
        await factory.aclose()

    with lifecycle_database.engine.connect() as connection:
        state = connection.exec_driver_sql(
            "SELECT state FROM managed_backups WHERE backup_id=?",
            (str(backup_id),),
        ).scalar_one()
    assert state == "verified"


@pytest.mark.asyncio
async def test_sql_profile_delete_completion_proof_requires_complete_job(
    migrated_sqlcipher_engine,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    now_text = utc_storage(NOW)
    command, auth = _profile_delete_command_for(
        profile_id=profile_id,
        household_id=household_id,
        actor_id=profile_id,
    )
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    deletion_jobs = SqlProfileDeletionJobRepository(async_uow_factory, _MutableClock(NOW))
    try:
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES(?,?,?,?)",
                (str(household_id), b"household", "Asia/Singapore", now_text),
            )
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) "
                "VALUES(?,?,NULL,0,'owner',?,NULL,?,1,1,3,NULL,?,?,NULL)",
                (
                    str(profile_id),
                    str(household_id),
                    b"profile-label-ciphertext",
                    b"[]",
                    now_text,
                    now_text,
                ),
            )
        job = await deletion_jobs.begin_or_resume(command, auth)

        async with async_uow_factory() as uow:
            with pytest.raises(
                PermissionError,
                match="profile_deletion_completion_proof_required",
            ):
                await deletion_jobs.require_completed_in_uow(uow, command)
            await uow.rollback()

        await deletion_jobs.mark_backup_reconciliation_pending(
            job.job_id,
            _profile_deletion_tombstone_id(profile_id, command.idempotency_key),
        )
        complete = await deletion_jobs.complete_once(
            job.job_id,
            _post_deletion_backup_id(job.job_id, profile_id),
        )
        tampered = replace(command, idempotency_key=uuid4())
        async with async_uow_factory() as uow:
            proof = await deletion_jobs.require_completed_in_uow(uow, command)
            with pytest.raises(
                PermissionError,
                match="profile_deletion_completion_proof_required",
            ):
                await deletion_jobs.require_completed_in_uow(uow, tampered)
            await uow.rollback()
        assert proof == complete
    finally:
        await async_uow_factory.aclose()


def test_sql_database_maintenance_rejects_busy_or_incomplete_wal_checkpoint() -> None:
    class _WalCheckpointResult:
        def fetchall(self) -> list[tuple[int, int, int]]:
            return [(1, 3, 2)]

    class _WalCheckpointConnection:
        def __enter__(self) -> _WalCheckpointConnection:
            return self

        def __exit__(self, *args: object) -> bool:
            return False

        def execution_options(self, **kwargs: object) -> _WalCheckpointConnection:
            return self

        def exec_driver_sql(self, sql: str) -> _WalCheckpointResult:
            assert sql == "PRAGMA wal_checkpoint(TRUNCATE)"
            return _WalCheckpointResult()

    class _WalCheckpointEngine:
        def connect(self) -> _WalCheckpointConnection:
            return _WalCheckpointConnection()

    maintenance = SqlDatabaseMaintenance.__new__(SqlDatabaseMaintenance)
    maintenance._engine = _WalCheckpointEngine()

    with pytest.raises(ManagedBackupReconciliationPending, match="wal_checkpoint_incomplete"):
        maintenance._checkpoint_truncate_wal_sync()


@pytest.mark.asyncio
async def test_sql_database_maintenance_checkpoints_wal_without_nested_write_transaction(
    migrated_sqlcipher_engine,
) -> None:
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    try:
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA journal_mode=WAL")
            connection.exec_driver_sql(
                "CREATE TABLE IF NOT EXISTS lifecycle_checkpoint_probe(id INTEGER PRIMARY KEY)"
            )
            connection.exec_driver_sql("INSERT INTO lifecycle_checkpoint_probe DEFAULT VALUES")

        await SqlDatabaseMaintenance(async_uow_factory).checkpoint_truncate_wal()
    finally:
        await async_uow_factory.aclose()


@pytest.mark.asyncio
async def test_sql_profile_data_destroyer_resumes_after_profile_tombstone_crash_window(
    migrated_sqlcipher_engine,
) -> None:
    household_id = uuid4()
    profile_id = uuid4()
    now_text = utc_storage(NOW)
    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    proposal = _profile_proposal(
        action_name="profile.delete",
        profile_id=profile_id,
        household_id=household_id,
        actor_id=profile_id,
        expected_version=3,
    )
    command = LifecycleActionCommandMapper(
        ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    ).profile_delete(proposal.draft, proposal.binding)
    auth = _auth(proposal.binding)
    try:
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES(?,?,?,?)",
                (str(household_id), b"household", "Asia/Singapore", now_text),
            )
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) "
                "VALUES(?,?,NULL,0,'owner',?,NULL,?,1,1,3,NULL,?,?,NULL)",
                (
                    str(profile_id),
                    str(household_id),
                    b"profile-label-ciphertext",
                    b"[]",
                    now_text,
                    now_text,
                ),
            )

        clock = _MutableClock(NOW)
        deletion_jobs = SqlProfileDeletionJobRepository(async_uow_factory, clock)
        factory_budget_guard = build_test_budget_guard(async_uow_factory, clock, _task1_test_keys())
        destroyer = SqlProfileDataDestroyer(
            async_uow_factory,
            clock,
            budget_guard=factory_budget_guard,
            closures=_profile_approval_closures(_task1_test_keys()),
        )
        await deletion_jobs.begin_or_resume(command, auth)
        first = await destroyer.destroy_profile_data(
            profile_id,
            command.expected_version,
            auth,
        )
        with migrated_sqlcipher_engine.engine.connect() as connection:
            state = connection.exec_driver_sql(
                "SELECT state FROM idempotency_receipts "
                "WHERE operation='profile.delete' AND scope=? AND idempotency_key=?",
                (f"profile:{profile_id}", str(command.idempotency_key)),
            ).scalar_one()
        assert state == "backup_reconciliation_pending"
        resumed = await destroyer.destroy_profile_data(
            profile_id,
            command.expected_version,
            auth,
        )

        assert resumed == first
        with migrated_sqlcipher_engine.engine.connect() as connection:
            row = connection.exec_driver_sql(
                "SELECT active,version,revoked_at FROM subjects WHERE id=?",
                (str(profile_id),),
            ).fetchone()
        assert row is not None
        assert row.active == 0
        assert row.version == 4
        assert row.revoked_at == now_text
    finally:
        await async_uow_factory.aclose()


def _profile_delete_command(profile_id: UUID) -> tuple[ProfileDeletionCommand, AuthContext]:
    proposal = _profile_proposal(
        action_name="profile.delete",
        profile_id=profile_id,
        household_id=uuid4(),
        actor_id=uuid4(),
    )
    command = LifecycleActionCommandMapper(
        ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    ).profile_delete(proposal.draft, proposal.binding)
    return command, _auth(proposal.binding)


async def _unused_post_deletion_backup(job_id: UUID, profile_id: UUID) -> PostDeletionBackup:
    return PostDeletionBackup(job_id=job_id, profile_id=profile_id, backup_id=uuid4())


class _CleanProfileSearchIntegrity:
    async def require_profile_search_cleanup_complete(self, profile_id: UUID) -> None:
        assert type(profile_id) is UUID


def _search_case_deletion_service(case: Any) -> ProfileDeletionService:
    clock = case.guard._clock
    return ProfileDeletionService(
        sessions=SqlProfileSessionRevocations(case.factory, clock),
        source_integrity=SqlProfileDeletionSourceIntegrity(case.factory),
        profile_data=case.destroyer,
        deletion_jobs=SqlProfileDeletionJobRepository(case.factory, clock),
        backups=_CompletingManagedBackupCatalog(),
        database=SqlDatabaseMaintenance(case.factory),
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID),
        action_results=SqlOneTimeActionResultStore(case.factory, clock=clock),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("decision_code", ("answered_with_citations", "no_accepted_public_sources"))
@pytest.mark.parametrize("cascade", (True, False))
async def test_authentic_search_profile_service_completes_and_replays_preserving_audit(
    lifecycle_database,
    decision_code,
    cascade,
):
    from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger

    from tests.integration.data_lifecycle.test_profile_search_transaction import (
        _chain_snapshot,
        _complete_rows,
        _full_snapshot,
        _profile_case,
        _profile_state,
    )

    case = await _profile_case(
        migrated_database=lifecycle_database,
        decision_code=decision_code,
        transport_phase="network_invocation_starting",
    )
    try:
        if not cascade:
            case.destroyer = SqlProfileDataDestroyer(
                case.factory,
                case.guard._clock,
                budget_guard=case.guard,
                closures=_profile_approval_closures(_task1_test_keys()),
            )
        keys = _task1_test_keys()
        audit = AsyncAuditLedger(
            AuditLedger(
                keys.audit_chain.key_id,
                keys.audit_chain.root_key,
                case.guard._clock,
            )
        )
        async with case.factory() as uow:
            profile = await uow.profiles.get(case.profile_id)
            await audit.append(uow, uow.profiles.created_audit(profile, case.auth))
            await audit.seal(uow, 1, 1)
            await uow.commit()
        async with case.factory() as uow:
            audit_before = await uow.run_sync(
                lambda db: (
                    _complete_rows(db, "SELECT * FROM audit_receipts ORDER BY ordinal"),
                    _complete_rows(db, "SELECT * FROM audit_segments ORDER BY first_ordinal"),
                )
            )
            await uow.rollback()
        assert all(audit_before)
        target_before = await _chain_snapshot(case.factory, case.target)
        unrelated_before = await _chain_snapshot(case.factory, case.unrelated)
        service = _search_case_deletion_service(case)
        outcome = await service.delete_or_resume(case.command, case.auth)
        assert outcome.state == "complete"
        assert (await _profile_state(case))[1] == ("complete",)
        after = await _chain_snapshot(case.factory, case.target)
        assert after["route"] == after["receipt"] == after["marker"] == ()
        for name in ("call", "reservation", "ledger"):
            assert after[name] == target_before[name]
        assert await _chain_snapshot(case.factory, case.unrelated) == unrelated_before
        async with case.factory() as uow:
            audit_after = await uow.run_sync(
                lambda db: (
                    _complete_rows(db, "SELECT * FROM audit_receipts ORDER BY ordinal"),
                    _complete_rows(db, "SELECT * FROM audit_segments ORDER BY first_ordinal"),
                )
            )
            await uow.rollback()
        assert audit_after == audit_before
        committed = await _full_snapshot(case.factory)
        assert await service.delete_or_resume(case.command, case.auth) == outcome
        assert await _full_snapshot(case.factory) == committed
    finally:
        await case.factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("cascade", (True, False))
async def test_profile_search_consumed_proven_unsent_finalizes_before_route_loss(
    lifecycle_database,
    cascade,
):
    from tests.integration.data_lifecycle.test_profile_search_transaction import (
        _chain_snapshot,
        _one,
        _profile_case,
    )

    case = await _profile_case(
        migrated_database=lifecycle_database,
        decision_code=None,
        transport_phase="claim_begun",
    )
    try:
        if not cascade:
            case.destroyer = SqlProfileDataDestroyer(
                case.factory,
                case.guard._clock,
                budget_guard=case.guard,
                closures=_profile_approval_closures(_task1_test_keys()),
            )
        before = await _chain_snapshot(case.factory, case.target)
        assert _one(before["call"])["transport_phase"] == "claim_begun"
        assert _one(before["reservation"])["state"] == "reserved"
        assert (
            await _search_case_deletion_service(case).delete(case.command, case.auth)
        ).state == "complete"
        after = await _chain_snapshot(case.factory, case.target)
        assert after["route"] == after["receipt"] == after["marker"] == after["ledger"] == ()
        assert _one(after["call"])["outcome"] == "cancelled"
        assert _one(after["reservation"])["state"] == "released"
        if cascade:
            assert await case.identity.revocation_worker.run_one_periodic_drain() == 1
        assert await _chain_snapshot(case.factory, case.target) == after
    finally:
        await case.factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("record", ("route", "receipt", "marker"))
async def test_profile_search_exact_delete_row_count_failure_rolls_back_service(
    lifecycle_database,
    record,
):
    from tests.integration.data_lifecycle.test_profile_search_transaction import (
        _full_snapshot,
        _profile_case,
        _profile_state,
    )

    case = await _profile_case(
        migrated_database=lifecycle_database,
        decision_code="answered_with_citations",
        transport_phase="network_invocation_starting",
    )
    table = "idempotency_receipts" if record == "marker" else "runtime_settings"
    when = (
        "OLD.operation='search.route.consume'"
        if record == "marker"
        else "OLD.key="
        + "'"
        + (
            case.target.receipt_key
            if record == "receipt"
            else f"search.route.authorization.{case.target.route.route_authorization_id}"
        )
        + "'"
    )
    try:
        with lifecycle_database.engine.begin() as db:
            db.exec_driver_sql(
                f"CREATE TRIGGER test_profile_search_delete_fence BEFORE DELETE ON {table} "
                f"WHEN {when} BEGIN SELECT RAISE(IGNORE); END"
            )
        before = await _full_snapshot(case.factory)
        with pytest.raises(PermissionError, match="search_route_(cleanup|consumption)_integrity"):
            await _search_case_deletion_service(case).delete(case.command, case.auth)
        after = await _full_snapshot(case.factory)
        # Session revocation is intentionally committed before the destroy UoW.
        assert all(dict(row)["speaker_subject_id"] is None for row in after["sessions"])
        assert {key: value for key, value in after.items() if key != "sessions"} == {
            key: value for key, value in before.items() if key != "sessions"
        }
        assert (await _profile_state(case))[1] == ("open",)
    finally:
        with lifecycle_database.engine.begin() as db:
            db.exec_driver_sql("DROP TRIGGER IF EXISTS test_profile_search_delete_fence")
        await case.factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ("ledger_insert", "terminal_verification", "settlement"))
async def test_profile_search_failed_accounting_never_completes_service(
    lifecycle_database,
    monkeypatch,
    failure,
):
    from tests.integration.data_lifecycle.test_profile_search_transaction import (
        _chain_snapshot,
        _full_snapshot,
        _profile_case,
        _profile_state,
    )

    case = await _profile_case(
        migrated_database=lifecycle_database,
        decision_code="answered_with_citations" if failure == "terminal_verification" else None,
        transport_phase="marked_sent",
    )
    try:
        if failure == "ledger_insert":
            with lifecycle_database.engine.begin() as db:
                db.exec_driver_sql(
                    "CREATE TRIGGER test_profile_search_ledger_fence BEFORE INSERT ON cost_ledger "
                    "BEGIN SELECT RAISE(IGNORE); END"
                )
            reason = "budget_ledger_insert_failed"
        elif failure == "terminal_verification":
            with lifecycle_database.engine.begin() as db:
                db.exec_driver_sql(
                    "DELETE FROM cost_ledger WHERE reservation_id=?",
                    (str(case.target.route.budget_reservation_id),),
                )
            reason = "budget_terminal_settlement_unproven"
        else:

            def fail(*args, **kwargs):
                raise PermissionError("injected_settlement_failure")

            monkeypatch.setattr(case.guard, "settle_in_transaction", fail)
            reason = "injected_settlement_failure"
        before = await _full_snapshot(case.factory)
        target_before = await _chain_snapshot(case.factory, case.target)
        with pytest.raises(PermissionError, match=reason):
            await _search_case_deletion_service(case).delete(case.command, case.auth)
        after = await _full_snapshot(case.factory)
        # Session revocation is intentionally committed before the destroy UoW.
        assert all(dict(row)["speaker_subject_id"] is None for row in after["sessions"])
        assert {key: value for key, value in after.items() if key != "sessions"} == {
            key: value for key, value in before.items() if key != "sessions"
        }
        assert await _chain_snapshot(case.factory, case.target) == target_before
        assert (await _profile_state(case))[1] == ("open",)
    finally:
        if failure == "ledger_insert":
            with lifecycle_database.engine.begin() as db:
                db.exec_driver_sql("DROP TRIGGER IF EXISTS test_profile_search_ledger_fence")
        await case.factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("transport_phase", ("marked_sent", "network_invocation_starting"))
async def test_profile_search_inflight_service_completes_then_worker_drains(
    lifecycle_database,
    transport_phase,
):
    from tests.integration.data_lifecycle.test_profile_search_transaction import (
        _chain_snapshot,
        _one,
        _profile_case,
        _profile_state,
    )

    case = await _profile_case(
        migrated_database=lifecycle_database,
        decision_code=None,
        transport_phase=transport_phase,
    )
    try:
        service = _search_case_deletion_service(case)
        outcome = await service.delete(case.command, case.auth)
        assert outcome.state == "complete"
        assert (await _profile_state(case))[1] == ("complete",)
        after = await _chain_snapshot(case.factory, case.target)
        assert after["route"] == after["receipt"] == after["marker"] == ()
        ledger = _one(after["ledger"])
        assert ledger["conservative_estimate_used"] == 1
        assert ledger["charged_micros_sgd"] == ledger["reserved_micros_sgd"]
        assert _one(after["call"])["outcome"] == "ambiguous"
        assert _one(after["reservation"])["state"] == "settled"
        assert await case.identity.revocation_worker.run_one_periodic_drain() == 1
        assert await case.identity.revocation_worker.run_one_periodic_drain() == 0
        assert await _chain_snapshot(case.factory, case.target) == after
        assert await service.delete(case.command, case.auth) == outcome
    finally:
        await case.factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "corruption", ("missing_receipt_route", "malformed_receipt", "orphan_current", "orphan_expired")
)
async def test_profile_search_unassignable_graph_rolls_back_active_service(
    lifecycle_database,
    corruption,
):
    from tests.integration.data_lifecycle.test_profile_search_transaction import (
        _full_snapshot,
        _profile_case,
        _profile_state,
    )

    case = await _profile_case(
        migrated_database=lifecycle_database,
        decision_code="answered_with_citations",
        transport_phase="network_invocation_starting",
    )
    try:
        with lifecycle_database.engine.begin() as db:
            if corruption == "missing_receipt_route":
                values = case.target.receipt.model_dump(mode="python")
                values["route_authorization_ids"] = (uuid4(),)
                receipt = type(case.target.receipt).model_validate(values)
                db.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json=? WHERE key=?",
                    (canonical_bytes(receipt).decode(), case.target.receipt_key),
                )
                reason = "profile_search_receipt_orphan_unassignable"
            elif corruption == "malformed_receipt":
                db.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json='{}' WHERE key=?",
                    (case.target.receipt_key,),
                )
                reason = "profile_search_receipt_integrity"
            else:
                expiry = NOW + timedelta(days=-1 if corruption == "orphan_expired" else 1)
                db.exec_driver_sql(
                    "INSERT INTO idempotency_receipts "
                    "(id,operation,scope,idempotency_key,state,first_seen_at,"
                    "last_seen_at,expires_at) "
                    "VALUES (?,'search.route.consume',?,?,'consumed',?,?,?)",
                    (
                        str(uuid4()),
                        str(uuid4()),
                        str(uuid4()),
                        utc_storage(NOW),
                        utc_storage(NOW),
                        utc_storage(expiry),
                    ),
                )
                reason = "profile_search_consumption_orphan_unassignable"
        before = await _full_snapshot(case.factory)
        with pytest.raises(ManagedBackupReconciliationPending, match=reason):
            await _search_case_deletion_service(case).delete(case.command, case.auth)
        after = await _full_snapshot(case.factory)
        assert {key: value for key, value in after.items() if key != "sessions"} == {
            key: value for key, value in before.items() if key != "sessions"
        }
        assert (await _profile_state(case))[1] == ("open",)
    finally:
        await case.factory.aclose()


@pytest.mark.asyncio
async def test_profile_search_destroyer_requires_same_factory_and_clock(lifecycle_database):
    from tests.integration.data_lifecycle.test_profile_search_transaction import _profile_case

    case = await _profile_case(
        migrated_database=lifecycle_database,
        decision_code=None,
        transport_phase="claim_begun",
    )
    other_factory = AsyncUnitOfWorkFactory(lifecycle_database.engine)
    try:
        for factory, clock in (
            (case.factory, _MutableClock(NOW)),
            (other_factory, case.guard._clock),
        ):
            with pytest.raises(TypeError, match="budget guard factory/clock mismatch"):
                SqlProfileDataDestroyer(
                    factory,
                    clock,
                    budget_guard=case.guard,
                    closures=_profile_approval_closures(_task1_test_keys()),
                )
    finally:
        await other_factory.aclose()
        await case.factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("cascade", (True, False))
@pytest.mark.parametrize("owner", ("target", "unrelated"))
@pytest.mark.parametrize(
    ("corruption", "sources"),
    (
        ("malformed_route", "complete"),
        ("malformed_route", "no_marker_or_receipt"),
        ("call_mismatch", "complete"),
        ("call_mismatch", "no_marker"),
        ("call_mismatch", "no_marker_or_receipt"),
        ("missing_marker", "no_marker_or_receipt"),
    ),
)
async def test_profile_search_metadata_failure_uses_pending_contract(
    lifecycle_database,
    cascade,
    owner,
    corruption,
    sources,
):
    from tests.integration.data_lifecycle.test_profile_search_transaction import (
        _full_snapshot,
        _profile_case,
        _profile_state,
    )

    case = await _profile_case(
        migrated_database=lifecycle_database,
        decision_code="answered_with_citations",
        transport_phase="network_invocation_starting",
    )
    try:
        if not cascade:
            case.destroyer = SqlProfileDataDestroyer(
                case.factory,
                case.guard._clock,
                budget_guard=case.guard,
                closures=_profile_approval_closures(_task1_test_keys()),
            )
        chain = case.target if owner == "target" else case.unrelated
        with lifecycle_database.engine.begin() as db:
            if sources != "complete":
                assert (
                    db.exec_driver_sql(
                        "DELETE FROM idempotency_receipts WHERE operation='search.route.consume' "
                        "AND scope=? AND idempotency_key=?",
                        (str(chain.route.route_authorization_id), str(chain.route.attempt_id)),
                    ).rowcount
                    == 1
                )
            if sources == "no_marker_or_receipt":
                assert (
                    db.exec_driver_sql(
                        "DELETE FROM runtime_settings WHERE key=?",
                        (chain.receipt_key,),
                    ).rowcount
                    == 1
                )
            if corruption == "malformed_route":
                assert (
                    db.exec_driver_sql(
                        "UPDATE runtime_settings SET value_json='{}' WHERE key=?",
                        (f"search.route.authorization.{chain.route.route_authorization_id}",),
                    ).rowcount
                    == 1
                )
            elif corruption == "call_mismatch":
                values = chain.route.model_dump(mode="python")
                values["request_id"] = uuid4()
                mismatched_route = type(chain.route).model_validate(values)
                assert (
                    db.exec_driver_sql(
                        "UPDATE runtime_settings SET value_json=? WHERE key=?",
                        (
                            canonical_bytes(mismatched_route).decode(),
                            f"search.route.authorization.{chain.route.route_authorization_id}",
                        ),
                    ).rowcount
                    == 1
                )
        before = await _full_snapshot(case.factory)
        with pytest.raises(ManagedBackupReconciliationPending) as caught:
            await _search_case_deletion_service(case).delete(case.command, case.auth)
        assert type(caught.value) is ManagedBackupReconciliationPending
        assert caught.value.args == ("profile_search_receipt_integrity",)
        after = await _full_snapshot(case.factory)
        assert all(dict(row)["speaker_subject_id"] is None for row in after["sessions"])
        assert {name: rows for name, rows in after.items() if name != "sessions"} == {
            name: rows for name, rows in before.items() if name != "sessions"
        }
        assert (await _profile_state(case))[1] == ("open",)
    finally:
        await case.factory.aclose()


async def _genuine_non_search_call_for_profile_case(case):
    from tuntun_contracts.budget import BudgetReservationRequest, LlmUsageUnits
    from tuntun_contracts.provider import RouteConsumption
    from tuntun_core.services.budget.month import singapore_month_key
    from tuntun_core.services.providers.call_repository import ProviderCallRepository
    from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository

    from tests.fixtures.provider_egress import _artifact
    from tests.integration.identity.test_subject_revocation_handlers import _route_envelope

    clock = case.guard._clock
    receipt, body, units = _artifact("cloud_reasoning")
    assert receipt is not None
    redactions = RedactionReceiptRepository(case.factory, clock)
    await redactions.record(receipt)
    request_id, attempt_id, turn_id = uuid4(), uuid4(), uuid4()
    reservation = await case.guard.reserve(
        BudgetReservationRequest(
            household_id=case.household_id,
            turn_id=turn_id,
            request_id=request_id,
            attempt_id=attempt_id,
            provider="openai",
            model="gpt-5.6-sol",
            category="llm",
            usage_ceiling=LlmUsageUnits(category="llm", input_tokens=2_000, output_tokens=1_000),
            month_key=singapore_month_key(clock.now()),
        )
    )
    assert reservation.outcome in {"allow", "allow_soft_warning"}
    envelope = _route_envelope(
        authorization_id=uuid4(),
        household_id=case.household_id,
        subject_id=case.profile_id,
        consent_id=uuid4(),
        expires_at=clock.now() + timedelta(seconds=30),
        request_id=request_id,
        attempt_id=attempt_id,
        reservation_id=reservation.reservation_id,
    )
    values = envelope.route.model_dump(mode="python")
    values.update(
        turn_id=turn_id,
        request_commitment=receipt.output_commitment,
        maximum_sensitivity=receipt.maximum_sensitivity,
    )
    route = type(envelope.route).model_validate(values)
    envelope = type(envelope)(route=route, subject_authority_generation=1)
    consumption = RouteConsumption(
        request_id=request_id,
        attempt_id=attempt_id,
        purpose=route.purpose,
        household_id=route.household_id,
        subject_id=route.subject_id,
        session_id=route.session_id,
        turn_id=turn_id,
        provider=route.provider,
        model=route.model,
        request_commitment=route.request_commitment,
        input_bytes=len(body),
        input_units=units,
        consumed_at=clock.now(),
    )
    async with case.factory() as uow:
        changed = await uow.run_sync(
            lambda db: int(
                db.exec_driver_sql(
                    "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
                    "VALUES(?,?,1,?)",
                    (
                        f"route.authorization.{route.authorization_id}",
                        canonical_bytes(envelope).decode(),
                        utc_storage(clock.now()),
                    ),
                ).rowcount
            )
        )
        assert changed == 1
        await uow.commit()
    calls = ProviderCallRepository(case.factory, clock, redactions, evidence=case.guard._evidence)
    call_id = await calls.begin(route, consumption, receipt.receipt_id)
    return route, call_id


@pytest.mark.asyncio
@pytest.mark.parametrize("cascade", (True, False))
async def test_profile_search_diagnosis_preserves_real_non_search_metadata_failure(
    lifecycle_database,
    cascade,
):
    from tests.integration.data_lifecycle.test_profile_search_transaction import (
        _full_snapshot,
        _profile_case,
        _profile_state,
    )

    case = await _profile_case(
        migrated_database=lifecycle_database,
        decision_code="answered_with_citations",
        transport_phase="network_invocation_starting",
    )
    try:
        if not cascade:
            case.destroyer = SqlProfileDataDestroyer(
                case.factory,
                case.guard._clock,
                budget_guard=case.guard,
                closures=_profile_approval_closures(_task1_test_keys()),
            )
        route, call_id = await _genuine_non_search_call_for_profile_case(case)
        with lifecycle_database.engine.begin() as db:
            assert (
                db.exec_driver_sql(
                    "UPDATE runtime_settings SET value_json='{}' WHERE key=?",
                    (f"route.authorization.{route.authorization_id}",),
                ).rowcount
                == 1
            )
            assert (
                db.exec_driver_sql(
                    "SELECT purpose FROM provider_calls WHERE id=?",
                    (str(call_id),),
                ).scalar_one()
                == "cloud_reasoning"
            )
        before = await _full_snapshot(case.factory)
        with pytest.raises(RuntimeError) as caught:
            await _search_case_deletion_service(case).delete(case.command, case.auth)
        assert type(caught.value) is RuntimeError
        assert caught.value.args == ("provider_route_authority_metadata_corrupt",)
        after = await _full_snapshot(case.factory)
        assert all(dict(row)["speaker_subject_id"] is None for row in after["sessions"])
        assert {name: rows for name, rows in after.items() if name != "sessions"} == {
            name: rows for name, rows in before.items() if name != "sessions"
        }
        assert (await _profile_state(case))[1] == ("open",)
    finally:
        await case.factory.aclose()
