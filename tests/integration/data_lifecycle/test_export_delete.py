from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    MemoryActionDraft,
    ProfileActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Sensitivity, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import MemoryAudience, MemoryRecord, PreferenceContent
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    SqlDatabaseMaintenance,
    SqlProfileDataDestroyer,
    SqlProfileDeletionJobRepository,
)
from tuntun_core.bootstrap.action_memory import (
    install_lifecycle_external_action_provider,
    require_lifecycle_external_action_provider_ready,
)
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
)
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.data_lifecycle.deletion import (
    ManagedBackupCatalog,
    ManagedBackupReconciliationPending,
    PostDeletionBackup,
    ProfileDeletionCommand,
    ProfileDeletionJob,
    ProfileDeletionOutcome,
    ProfileDeletionService,
)
from tuntun_core.services.data_lifecycle.export import (
    ActionResult,
    LifecycleActionCommandMapper,
    LifecycleExternalActionProvider,
    MemoryExportAuthorization,
    MemoryExportService,
    OneTimeActionResultStore,
    ProfileExportService,
    memory_export_parameters,
    profile_delete_parameters,
    profile_export_parameters,
)
from tuntun_core.services.storage_time import utc_storage

NOW = datetime(2026, 9, 5, 9, 15, tzinfo=UTC)
PARAMETER_ROOT = b"P" * 32
PARAMETER_KEY_ID = "params-v1"


class _Clock:
    def now(self) -> datetime:
        return NOW


class _MutableClock:
    def __init__(self, now: datetime) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current

    def advance(self, delta: timedelta) -> None:
        self.current += delta


class _ActionResults:
    def __init__(self) -> None:
        self._results: dict[UUID, ActionResult] = {}
        self._consumed: set[UUID] = set()

    async def publish_once(self, result: ActionResult) -> ActionResult:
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

    async def get_exact_scoped(
        self,
        *,
        household_id: UUID,
        subject_id: UUID,
        memory_id: UUID,
        expected_version: int,
    ) -> MemoryRecord:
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


class _ProjectionPolicy:
    def __init__(self, *, may_decrypt_body: bool = True) -> None:
        self.calls = 0
        self.may_decrypt_body = may_decrypt_body

    async def authorize_encrypted_metadata(
        self,
        encrypted: MemoryRecord,
        auth: AuthContext,
    ) -> MemoryExportAuthorization:
        assert encrypted.memory_id == auth.binding.resource_id
        self.calls += 1
        return MemoryExportAuthorization(may_decrypt_body=self.may_decrypt_body)


class _MemoryDecryptor:
    def __init__(self) -> None:
        self.calls: list[tuple[UUID, int]] = []

    async def decrypt_exact(
        self,
        encrypted: MemoryRecord,
        memory_id: UUID,
        expected_version: int,
    ) -> PreferenceContent:
        self.calls.append((memory_id, expected_version))
        content = encrypted.content
        assert type(content) is PreferenceContent
        return content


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
        return {
            "profile_id": str(profile_id),
            "profile_version": expected_version,
            "provider_credentials": None,
            "tls_private_keys": None,
        }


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


def _commit(parameters: Mapping[str, object]) -> Any:
    return commit_private(
        PARAMETER_ROOT,
        PARAMETER_KEY_ID,
        "action.parameters",
        canonical_mapping_bytes(parameters),
    )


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
    grant_id: UUID | None = None,
) -> AuthContext:
    binding = _binding(
        household_id=uuid4(),
        proposal_id=proposal_id,
        idempotency_key=uuid4(),
        action_name="profile.export",
        resource_type="profile",
        resource_id=subject_id,
        actor_id=subject_id,
        parameters=profile_export_parameters(profile_id=subject_id, expected_version=3),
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


def _receipt_for_result(result: ActionResult) -> ActionReceipt:
    assert result.receipt_id is not None
    return ActionReceipt(
        receipt_id=result.receipt_id,
        proposal_id=result.proposal_id,
        household_id=uuid4(),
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
    action_results: Any | None = None,
    deletion_service: _DeletionService | ProfileDeletionService | None = None,
    receipts: _ReceiptFactory | None = None,
    profile_source: _ProfileBundleSource | None = None,
) -> LifecycleExternalActionProvider:
    results = action_results or _ActionResults()
    parameter_verifier = ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    record = memory_repository or _MemoryRepository(_memory_record())
    memory_exports = MemoryExportService(
        memories=record,
        projection_policy=_ProjectionPolicy(),
        decryptor=_MemoryDecryptor(),
        action_results=results,
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=parameter_verifier,
        clock=_Clock(),
    )
    profile_exports = ProfileExportService(
        profiles=profile_source or _ProfileBundleSource(),
        action_results=results,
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
    auth = _result_auth(proposal_id=result.proposal_id, subject_id=result.subject_id)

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
    auth = _result_auth(proposal_id=result.proposal_id, subject_id=result.subject_id)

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
    auth = _result_auth(proposal_id=result.proposal_id, subject_id=result.subject_id)

    cancelled = await getattr(store, method_name)(result.subject_id)

    assert cancelled == (result.token,)
    with pytest.raises(PermissionError, match="action_result_cancelled"):
        await store.consume_authenticated_once(result.token, auth)


@pytest.mark.asyncio
async def test_action_result_store_cleans_expired_orphaned_results() -> None:
    clock = _MutableClock(NOW)
    store = OneTimeActionResultStore(clock=clock, token_factory=lambda: "expired-token")
    result = await store.publish_once(_action_result(expires_at=NOW + timedelta(seconds=1)))
    auth = _result_auth(proposal_id=result.proposal_id, subject_id=result.subject_id)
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
async def test_memory_export_is_one_exact_projected_record_and_no_store() -> None:
    record = _memory_record()
    action_results = _ActionResults()
    memory_repository = _MemoryRepository(record)
    decryptor = _MemoryDecryptor()
    parameter_verifier = ActionParameterBindingVerifier(PARAMETER_ROOT, key_id=PARAMETER_KEY_ID)
    memory_exports = MemoryExportService(
        memories=memory_repository,
        projection_policy=_ProjectionPolicy(),
        decryptor=decryptor,
        action_results=action_results,
        binding_verifier=ActionBindingVerifier(),
        parameter_verifier=parameter_verifier,
        clock=_Clock(),
    )
    provider = LifecycleExternalActionProvider(
        memory_exports=memory_exports,
        profile_exports=ProfileExportService(
            profiles=_ProfileBundleSource(),
            action_results=action_results,
            binding_verifier=ActionBindingVerifier(),
            parameter_verifier=parameter_verifier,
            clock=_Clock(),
        ),
        profile_deletions=_DeletionService(),
        command_mapper=LifecycleActionCommandMapper(parameter_verifier),
        receipts=_ReceiptFactory(),
    )
    proposal = _memory_export_proposal(record)
    receipt = await provider.execute(proposal, _auth(proposal.binding))

    view = await action_results.consume_authenticated_once(receipt, _auth(proposal.binding))

    assert view.cache_control == "no-store"
    assert view.media_type == "application/json"
    assert view.memory_id == proposal.draft.memory_id
    assert view.memory_version == proposal.draft.expected_version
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
    assert decryptor.calls == [(record.memory_id, record.version)]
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
async def test_profile_export_publishes_one_no_store_result_without_secret_keys() -> None:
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

    receipt = await _provider(action_results=action_results).execute(
        proposal,
        _auth(proposal.binding),
    )
    result = await action_results.consume_authenticated_once(receipt, _auth(proposal.binding))

    assert result.cache_control == "no-store"
    assert result.media_type == "application/json"
    assert result.profile_id == profile_id
    assert result.document["profile_id"] == str(profile_id)
    assert result.document["provider_credentials"] is None
    assert result.document["tls_private_keys"] is None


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

    receipt = await _provider(action_results=action_results).execute(proposal, auth)
    result = action_results._entries_by_token["actor-bound-token"].result

    assert result is not None
    assert result.subject_id == actor_id
    assert result.grant_id == auth.grant_id
    assert result.receipt_id == receipt.receipt_id
    assert result.profile_id == target_profile_id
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

    assert consumed.result_id == result.result_id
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
        destroyer = SqlProfileDataDestroyer(async_uow_factory, clock)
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
