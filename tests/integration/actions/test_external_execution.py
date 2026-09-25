from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal, cast
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Engine
from tuntun_contracts.actions import (
    ActionReceipt,
    DiagnosticActionDraft,
    ProfileActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthContext,
    AuthenticationRequest,
    AuthenticationResponse,
)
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
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    SqlOneTimeActionResultStore,
    action_result_repository_facades,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
)
from tuntun_core.services.actions.approval_evidence import ApprovalEvidenceCommitments
from tuntun_core.services.actions.approval_history import AcceptedActionApprovalHistory
from tuntun_core.services.actions.claim_audit import ActionClaimAuditMapper
from tuntun_core.services.actions.claims import (
    ActionExecutionClaim,
    ActionExecutionClaimAuthenticator,
    ActionExecutionClaimAuthorityService,
)
from tuntun_core.services.actions.executor import (
    ActionExecutor,
    ActionMutationCoordinator,
    ExternalActionCompletion,
)
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionResourceScopeBuilder,
)
from tuntun_core.services.actions.policy_requests import ActionPolicyRequestFactory
from tuntun_core.services.actions.proposals import ActionProposalService, StagedActionProposal
from tuntun_core.services.actions.provenance import (
    ActionProposalProvenance,
    ActionProvenanceAttestation,
)
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.actions.receipts import (
    ActionReceiptAuthenticator,
    ActionReceiptValidator,
)
from tuntun_core.services.actions.source_receipts import AuditActionSourceReceiptService
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.auth.local import (
    LocalAuthenticationService,
    LocalCredentialBootstrapService,
)
from tuntun_core.services.data_lifecycle.backup_format import (
    BackupKeyBundle,
    BackupRecipient,
    BackupWriter,
)
from tuntun_core.services.data_lifecycle.export import ActionResult
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from tests.fixtures.owner_lockout_custody import owner_sync_connection
from tests.identity_support import (
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)

_NOW = datetime(2026, 9, 4, 21, 30, tzinfo=UTC)
_OWNER_GENERATION = 7
_SQLCIPHER_KEY = bytes(range(32))
_OWNER_PASSKEY_SECRET = "owner-passkey-fixture-0123456789abcdef0123456789abcdef"


class _Clock:
    def __init__(self, now: datetime = _NOW) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._now.timestamp()


class _LocalSourceEvidence:
    def __init__(self, receipts: AuditActionSourceReceiptService) -> None:
        self._receipts = receipts

    async def require_exact_source_in_uow(
        self,
        uow: object,
        attestation: ActionProvenanceAttestation,
        context: ProposalContext,
    ) -> None:
        assert context.household_id == attestation.household_id
        assert context.subject_id == attestation.subject_id
        assert context.session_id == attestation.session_id
        assert context.turn_id == attestation.turn_id
        await self._receipts.require_persisted_source_in_uow(
            uow,
            attestation.source_receipt_id,
            origin=cast(Literal["admin", "local"], attestation.origin),
            household_id=attestation.household_id,
            subject_id=attestation.subject_id,
            session_id=attestation.session_id,
            turn_id=attestation.turn_id,
        )


class _RecordingAudit:
    def __init__(self) -> None:
        self.drafts: list[object] = []

    async def append(self, uow: object, draft: object) -> None:
        del uow
        self.drafts.append(draft)


class _ProposalAuditMapper:
    def staged(self, proposal: StagedActionProposal) -> AuditDraft:
        return AuditDraft(
            event_id=uuid4(),
            occurred_at=proposal.created_at,
            actor_pseudonym="actor:pseudonym:v1:proposal-test",
            action_code=proposal.validated.draft.action_name,
            outcome="staged",
            reason_code="test_action_proposal_staged",
            correlation_id=proposal.proposal_id,
            payload_commitment=_commitment("audit-proposal-test-v1"),
        )


class _ReceiptAuditMapper:
    def to_audit_draft(self, receipt: ActionReceipt, auth: AuthContext) -> AuditDraft:
        return AuditDraft(
            event_id=uuid4(),
            occurred_at=receipt.occurred_at,
            actor_pseudonym=f"actor:pseudonym:v1:{auth.subject_id}",
            action_code=receipt.action_name,
            outcome=receipt.outcome,
            reason_code=receipt.reason_code,
            correlation_id=receipt.proposal_id,
            payload_commitment=_commitment("audit-receipt-test-v1"),
        )


class _Ids:
    def uuid4(self) -> UUID:
        return uuid4()


class _Pseudonyms:
    def for_subject(self, household_id: UUID, subject_id: UUID | None) -> str:
        del household_id, subject_id
        return "actor:pseudonym:v1:external-execution-test"


class _MutationScope:
    def __init__(self, factory: AsyncUnitOfWorkFactory) -> None:
        self._factory = factory

    def open(self) -> object:
        return self._factory()


class _CommitFailingMutationScope:
    def __init__(self, factory: AsyncUnitOfWorkFactory, *, fail_commit_number: int) -> None:
        self._factory = factory
        self._fail_commit_number = fail_commit_number
        self.commits = 0
        self.failed_commit_number: int | None = None

    def open(self) -> object:
        return _CommitFailingOpenedUow(self)


class _CommitFailingOpenedUow:
    def __init__(self, scope: _CommitFailingMutationScope) -> None:
        self._scope = scope
        self._manager: object | None = None

    async def __aenter__(self) -> object:
        manager = self._scope._factory()
        self._manager = manager
        inner = await manager.__aenter__()
        return _CommitFailingUow(self._scope, inner)

    async def __aexit__(self, *args: object) -> bool:
        manager = self._manager
        if manager is None:
            return False
        return bool(await manager.__aexit__(*args))


class _CommitFailingUow:
    def __init__(self, scope: _CommitFailingMutationScope, inner: object) -> None:
        self._scope = scope
        self._inner = inner

    async def commit(self) -> None:
        self._scope.commits += 1
        if self._scope.commits == self._scope._fail_commit_number:
            self._scope.failed_commit_number = self._scope.commits
            raise RuntimeError("injected_final_commit_failure")
        await self._inner.commit()

    def __getattr__(self, name: str) -> object:
        return getattr(self._inner, name)


@dataclass
class _ObservedProviderIo:
    proposal_status: str
    claim_state: str
    receipt_count: int
    consumed_grant_generation: int


class _SqlObservingReachyProvider:
    provider_name = "reachy_fake"
    action_names = frozenset({"reachy.gesture_test"})

    def __init__(
        self,
        engine: Engine,
        clock: _Clock,
        *,
        include_result: bool = False,
        custody: Any | None = None,
        expected_owner_generation: int | None = None,
    ) -> None:
        self._engine = engine
        self._clock = clock
        self._include_result = include_result
        self._custody = custody
        self._expected_owner_generation = expected_owner_generation
        self.calls: list[tuple[ValidatedActionProposal, AuthContext]] = []
        self.observed: list[_ObservedProviderIo] = []
        self._receipt_id = uuid4()

    async def execute(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ActionReceipt | ExternalActionCompletion:
        self.calls.append((proposal, auth))
        assert auth.grant_id is not None
        observed = _assert_sent_claim_is_durable_before_provider_io(
            self._engine,
            proposal=proposal,
            auth=auth,
            provider_name=self.provider_name,
            custody=self._custody,
            expected_owner_generation=self._expected_owner_generation,
        )
        self.observed.append(observed)
        receipt = ActionReceipt(
            receipt_id=self._receipt_id,
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=proposal.draft.resource_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code="reachy_gesture_test_executed",
            occurred_at=self._clock.now(),
        )
        if not self._include_result:
            return receipt
        return ExternalActionCompletion(
            receipt=receipt,
            result=ActionResult(
                proposal_id=proposal.draft.proposal_id,
                idempotency_key=proposal.draft.idempotency_key,
                subject_id=auth.subject_id,
                grant_id=auth.grant_id,
                receipt_id=receipt.receipt_id,
                receipt=receipt,
                media_type="application/json",
                cache_control="no-store",
                document=MappingProxyType({"observed": "reachy-ok"}),
                expires_at=receipt.occurred_at + timedelta(minutes=10),
                filename="reachy-result.json",
            ),
        )


class _SqlDeletingProfileExportProvider:
    provider_name = "profile_export_fake"
    action_names = frozenset({"profile.export"})

    def __init__(
        self,
        engine: Engine,
        clock: _Clock,
    ) -> None:
        self._engine = engine
        self._clock = clock
        self.calls: list[tuple[ValidatedActionProposal, AuthContext]] = []
        self.observed: list[_ObservedProviderIo] = []
        self._receipt_id = uuid4()
        self.private_marker = "profile-export-result-must-not-leak-after-delete"

    async def execute(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> ExternalActionCompletion:
        assert auth.grant_id is not None
        assert type(proposal.draft) is ProfileActionDraft
        self.calls.append((proposal, auth))
        observed = _assert_sent_claim_is_durable_before_provider_io(
            self._engine,
            proposal=proposal,
            auth=auth,
            provider_name=self.provider_name,
        )
        self.observed.append(observed)
        target_profile_id = proposal.draft.resource_id
        now_text = utc_storage(self._clock.now())
        with self._engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET active=0,revoked_at=?,updated_at=? "
                "WHERE household_id=? AND id=?",
                (
                    now_text,
                    now_text,
                    str(proposal.binding.household_id),
                    str(target_profile_id),
                ),
            )
        receipt = ActionReceipt(
            receipt_id=self._receipt_id,
            proposal_id=proposal.draft.proposal_id,
            household_id=proposal.binding.household_id,
            action_name=proposal.draft.action_name,
            resource_scope=proposal.resource_scope,
            resource_id=target_profile_id,
            idempotency_key=proposal.draft.idempotency_key,
            outcome="executed",
            reason_code="profile_export_raced_with_delete",
            occurred_at=self._clock.now(),
        )
        manifest, encrypted_payload = BackupWriter(
            Path("profile-export-test-unused.ttbk")
        ).write_payload_bytes(
            json.dumps({"private_profile_payload": self.private_marker}).encode("utf-8"),
            (BackupRecipient.local_slot("local-slot", "local-slot-v1"),),
            BackupKeyBundle(local_slot_key=b"L" * 32, archive_key=b"E" * 32),
            max_plaintext_bytes=1_048_576,
        )
        assert self.private_marker.encode() not in encrypted_payload
        return ExternalActionCompletion(
            receipt=receipt,
            result=ActionResult(
                proposal_id=proposal.draft.proposal_id,
                idempotency_key=proposal.draft.idempotency_key,
                subject_id=auth.subject_id,
                grant_id=auth.grant_id,
                receipt_id=receipt.receipt_id,
                receipt=receipt,
                media_type="application/octet-stream",
                cache_control="no-store",
                payload=encrypted_payload,
                document=MappingProxyType(
                    {
                        "archive_id": manifest.archive_id,
                        "format": "TTBK1",
                        "manifest_sha256": manifest.manifest_sha256,
                        # Deliberate test poison keeps the no-document-leak probe meaningful.
                        "private_profile_payload": self.private_marker,
                    }
                ),
                expires_at=receipt.occurred_at + timedelta(minutes=10),
                profile_id=target_profile_id,
                filename="profile-export.ttbk",
            ),
        )


_SqlActionProvider = _SqlObservingReachyProvider | _SqlDeletingProfileExportProvider


@dataclass
class _ActionExecutionEnvironment:
    factory: AsyncUnitOfWorkFactory
    authentication: LocalAuthenticationService
    proposals: ActionProposalService
    provenance: ActionProposalProvenance
    source_receipts: AuditActionSourceReceiptService
    action_results: SqlOneTimeActionResultStore
    provider: _SqlActionProvider
    coordinator: ActionMutationCoordinator
    audit: _RecordingAudit
    mutation_scope: object


@pytest.fixture
def head_sqlcipher_engine(tmp_path: Path) -> Iterator[Engine]:
    db_root = tmp_path / "private"
    db_root.mkdir(mode=0o700)
    db_root.chmod(0o700)
    db_path = db_root / "external-execution.db"
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = db_path
    config.attributes["sqlcipher_key"] = _SQLCIPHER_KEY
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(db_path, _SQLCIPHER_KEY)
    try:
        yield engine
    finally:
        engine.dispose()


def _commitment(key_id: str = "action-parameters-test-v1") -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id=key_id,
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )


def _seed_owner_authority(engine: Engine) -> tuple[UUID, UUID, UUID]:
    household_id = uuid4()
    subject_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (
                str(household_id),
                b"encrypted-household",
                "Asia/Singapore",
                utc_storage(_NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO devices "
            "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(household_id),
                "reachy-mini",
                f"fixture-{device_id}",
                b"p" * 32,
                "reachy-signing-test-v1",
                utc_storage(_NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO sessions "
            "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                str(subject_id),
                utc_storage(_NOW),
                utc_storage(_NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,?,1,NULL,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                b"encrypted-owner-label-fixture-v1",
                b"[]",
                _OWNER_GENERATION,
                utc_storage(_NOW),
                utc_storage(_NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,?,?)",
            (
                str(household_id),
                str(subject_id),
                _OWNER_GENERATION,
                utc_storage(_NOW),
            ),
        )
    return household_id, subject_id, session_id


def _build_environment(
    engine: Engine,
    *,
    include_result: bool = False,
    provider_kind: Literal["reachy", "profile_export_delete_target"] = "reachy",
    mutation_scope_factory: Callable[[AsyncUnitOfWorkFactory], object] | None = None,
    action_authorities_installed: bool = False,
    replay_policy: Literal["deny", "idempotent_resume"] = "deny",
) -> _ActionExecutionEnvironment:
    clock = _Clock()
    keys = task1_test_identity_keys()
    factory, factory_budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    identity = build_task1_identity_container(
        factory,
        clock,
        keys,
        budget_guard=factory_budget_guard,
        action_authorities_installed=action_authorities_installed,
    )

    def make_provider() -> _SqlActionProvider:
        if provider_kind == "profile_export_delete_target":
            return _SqlDeletingProfileExportProvider(engine, clock)
        return _SqlObservingReachyProvider(engine, clock, include_result=include_result)

    return _compose_environment(
        factory=factory,
        clock=clock,
        keys=keys,
        identity_services=identity.identity_services,
        provider_factory=make_provider,
        install_repository_facades=factory.register_repository_facades,
        mutation_scope_factory=mutation_scope_factory,
        replay_policy=replay_policy,
    )


def _compose_environment(
    *,
    factory: AsyncUnitOfWorkFactory,
    clock: Any,
    keys: Any,
    identity_services: Any,
    provider_factory: Callable[[], _SqlActionProvider],
    install_repository_facades: Callable[[Mapping[str, Any]], None],
    mutation_scope_factory: Callable[[AsyncUnitOfWorkFactory], object] | None = None,
    replay_policy: Literal["deny", "idempotent_resume"] = "deny",
) -> _ActionExecutionEnvironment:
    source_receipts = AuditActionSourceReceiptService(
        chain_key_id=keys.audit_chain.key_id,
        chain_root=keys.audit_chain.root_key,
        payload_key_id=keys.audit_payload.key_id,
        payload_root=keys.audit_payload.root_key,
        clock=clock,
    )
    provenance = ActionProposalProvenance(
        b"p" * 32,
        key_id="action-provenance-test-v1",
    )
    binding_verifier = ActionBindingVerifier()
    registry = ActionRegistry.default()
    audit = _RecordingAudit()
    approval_commitments = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    approval_evidence = ApprovalEvidenceRepository(commitments=approval_commitments)
    proposals = ActionProposalService(
        approval_evidence=approval_evidence,
        approval_commitments=approval_commitments,
        validator=ActionValidator(registry, ActionResourceScopeBuilder(), clock),
        provenance=provenance,
        source_evidence=_LocalSourceEvidence(source_receipts),
        crypto=ActionProposalCrypto(
            bytes(range(32)),
            source_key_id="action-parameters-root-test-v1",
        ),
        binding_verifier=binding_verifier,
        uow_factory=factory,
        audit=audit,
        audit_mapper=_ProposalAuditMapper(),
        clock=clock,
    )
    receipt_validator = ActionReceiptValidator()
    install_repository_facades(action_repository_facades())
    install_repository_facades(action_receipt_repository_facades(_receipt_authenticator()))
    install_repository_facades(
        action_claim_repository_facades(
            _claim_authenticator(),
            ActionExecutionClaimAuthorityService(
                proposals=proposals,
                authentication=identity_services.authentication,
                binding_verifier=binding_verifier,
                receipt_validator=receipt_validator,
            ),
        )
    )
    action_results = SqlOneTimeActionResultStore(
        factory,
        clock=clock,
        token_factory=lambda: "reachy-result-token-000000000000",
    )
    install_repository_facades(action_result_repository_facades(action_results))
    provider = provider_factory()
    providers = ActionProviderRegistry()
    providers.register_external(provider, replay_policy=replay_policy)
    executor = ActionExecutor(
        policy=identity_services.policy,
        policy_requests=ActionPolicyRequestFactory(registry, binding_verifier),
        providers=providers,
        receipt_validator=receipt_validator,
        clock=clock,
    )
    mutation_scope = (
        _MutationScope(factory)
        if mutation_scope_factory is None
        else mutation_scope_factory(factory)
    )
    coordinator = ActionMutationCoordinator(
        history=AcceptedActionApprovalHistory(
            evidence=approval_evidence,
            commitments=approval_commitments,
        ),
        proposals=proposals,
        authentication=identity_services.authentication,
        executor=executor,
        receipt_audits=_ReceiptAuditMapper(),
        claim_audits=ActionClaimAuditMapper(
            _Ids(),
            _Pseudonyms(),
            PrivateCommitmentService(keys.audit_payload),
        ),
        audit=audit,
        mutation_scope=mutation_scope,
    )
    return _ActionExecutionEnvironment(
        factory=factory,
        authentication=identity_services.authentication,
        proposals=proposals,
        provenance=provenance,
        source_receipts=source_receipts,
        action_results=action_results,
        provider=provider,
        coordinator=coordinator,
        audit=audit,
        mutation_scope=mutation_scope,
    )


def _receipt_authenticator() -> ActionReceiptAuthenticator:
    return ActionReceiptAuthenticator(
        bytes((index + 29) % 251 for index in range(32)),
        key_id="action-receipt-integration-v1",
    )


def _claim_authenticator() -> ActionExecutionClaimAuthenticator:
    return ActionExecutionClaimAuthenticator(
        bytes((index + 83) % 251 for index in range(32)),
        key_id="action-claim-integration-v1",
    )


async def _stage_reachy_gesture_test(
    environment: _ActionExecutionEnvironment,
    *,
    household_id: UUID,
    subject_id: UUID,
    session_id: UUID,
) -> StagedActionProposal:
    resource_id = uuid4()
    idempotency_key = uuid4()
    turn_id = uuid4()
    context = ProposalContext(
        household_id=household_id,
        subject_id=subject_id,
        actor_subject_id=subject_id,
        session_id=session_id,
        turn_id=turn_id,
    )
    draft = DiagnosticActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="reachy.gesture_test",
        resource_type="reachy",
        resource_id=resource_id,
        parameters_commitment=_commitment(),
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=idempotency_key,
        registered_asset_id="fixture-wave-v1",
    )
    async with environment.factory() as uow:
        source_receipt_id = await environment.source_receipts.issue_in_uow(
            uow,
            context,
            origin="local",
        )
        await uow.commit()
    environment.provenance.attach_local(
        draft,
        context,
        source_receipt_id=source_receipt_id,
        origin="local",
    )
    return await environment.proposals.stage(draft, context)


async def _stage_profile_export(
    environment: _ActionExecutionEnvironment,
    *,
    household_id: UUID,
    profile_id: UUID,
    session_id: UUID,
) -> StagedActionProposal:
    idempotency_key = uuid4()
    turn_id = uuid4()
    context = ProposalContext(
        household_id=household_id,
        subject_id=profile_id,
        actor_subject_id=profile_id,
        session_id=session_id,
        turn_id=turn_id,
    )
    draft = ProfileActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="profile.export",
        resource_type="profile",
        resource_id=profile_id,
        parameters_commitment=_commitment("profile-export-parameters-test-v1"),
        uncertainty_micros=0,
        expires_at=_NOW + timedelta(minutes=5),
        idempotency_key=idempotency_key,
        subject_id=profile_id,
        expected_version=1,
    )
    async with environment.factory() as uow:
        source_receipt_id = await environment.source_receipts.issue_in_uow(
            uow,
            context,
            origin="local",
        )
        await uow.commit()
    environment.provenance.attach_local(
        draft,
        context,
        source_receipt_id=source_receipt_id,
        origin="local",
    )
    return await environment.proposals.stage(draft, context)


async def _confirmed_grant(
    authentication: LocalAuthenticationService,
    proposal: StagedActionProposal,
) -> UUID:
    subject_id = proposal.validated.binding.subject_id
    if subject_id is None:
        raise AssertionError("reachy execution integration requires a subject-bound proposal")
    challenge = await authentication.start(
        AuthenticationRequest(
            subject_id=subject_id,
            binding=proposal.validated.binding,
            requested_assurance=AssuranceLevel.CONFIRMED,
        )
    )
    grant = await authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response="CONFIRM",
            occurred_at=_NOW,
        )
    )
    return grant.grant_id


async def _passkey_grant(
    authentication: LocalAuthenticationService,
    proposal: StagedActionProposal,
) -> UUID:
    subject_id = proposal.validated.binding.subject_id
    if subject_id is None:
        raise AssertionError("passkey action integration requires a subject-bound proposal")
    challenge = await authentication.start(
        AuthenticationRequest(
            subject_id=subject_id,
            binding=proposal.validated.binding,
            requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        )
    )
    grant = await authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response=_OWNER_PASSKEY_SECRET,
            occurred_at=_NOW,
        )
    )
    return grant.grant_id


def _assert_sent_claim_is_durable_before_provider_io(
    engine: Engine,
    *,
    proposal: ValidatedActionProposal,
    auth: AuthContext,
    provider_name: str,
    custody: Any | None = None,
    expected_owner_generation: int | None = None,
) -> _ObservedProviderIo:
    assert auth.grant_id is not None
    if custody is not None:
        if engine is not custody["engine"]:
            raise AssertionError("provider observation requires the exact owned engine")
        if type(expected_owner_generation) is not int or expected_owner_generation < 1:
            raise AssertionError("provider observation requires an explicit owner generation")
    manager = engine.connect() if custody is None else owner_sync_connection(custody)
    with manager as connection:
        claim = (
            connection.exec_driver_sql(
                "SELECT proposal_id,grant_id,provider_name,state,receipt_id,sent_at,finished_at "
                "FROM action_execution_claims WHERE proposal_id=?",
                (str(proposal.draft.proposal_id),),
            )
            .mappings()
            .one()
        )
        stored_proposal = (
            connection.exec_driver_sql(
                "SELECT status,execution_receipt_id FROM action_proposals WHERE id=?",
                (str(proposal.draft.proposal_id),),
            )
            .mappings()
            .one()
        )
        receipt_count = connection.exec_driver_sql(
            "SELECT count(*) FROM action_receipts WHERE proposal_id=?",
            (str(proposal.draft.proposal_id),),
        ).scalar_one()
        grant = (
            connection.exec_driver_sql(
                "SELECT consumed_at,subject_authority_generation "
                "FROM authentication_grants WHERE id=?",
                (str(auth.grant_id),),
            )
            .mappings()
            .one()
        )

    assert _text(claim, "proposal_id") == str(proposal.draft.proposal_id)
    assert _text(claim, "grant_id") == str(auth.grant_id)
    assert _text(claim, "provider_name") == provider_name
    assert _text(claim, "state") == "sent"
    assert claim["receipt_id"] is None
    assert _text(claim, "sent_at")
    assert claim["finished_at"] is None
    assert _text(stored_proposal, "status") == "pending"
    assert stored_proposal["execution_receipt_id"] is None
    assert receipt_count == 0
    assert _text(grant, "consumed_at")
    assert _integer(grant, "subject_authority_generation") == (
        _OWNER_GENERATION if expected_owner_generation is None else expected_owner_generation
    )
    return _ObservedProviderIo(
        proposal_status=_text(stored_proposal, "status"),
        claim_state=_text(claim, "state"),
        receipt_count=cast(int, receipt_count),
        consumed_grant_generation=_integer(grant, "subject_authority_generation"),
    )


async def _load_finished_state(
    factory: AsyncUnitOfWorkFactory,
    proposals: ActionProposalService,
    proposal_id: UUID,
) -> tuple[StagedActionProposal, ActionExecutionClaim, ActionReceipt]:
    async with factory() as uow:
        staged = await proposals.reload_validated_in_uow(uow, proposal_id)
        claim = await uow.action_execution_claims.get_by_proposal(proposal_id)
        receipt = await uow.action_receipts.get_by_proposal(proposal_id)
        await uow.rollback()
    if claim is None:
        raise AssertionError("expected durable action execution claim")
    return staged, claim, receipt


async def _load_finished_state_allowing_missing_receipt(
    factory: AsyncUnitOfWorkFactory,
    proposals: ActionProposalService,
    proposal_id: UUID,
) -> tuple[StagedActionProposal, ActionExecutionClaim, ActionReceipt | None]:
    async with factory() as uow:
        staged = await proposals.reload_validated_in_uow(uow, proposal_id)
        claim = await uow.action_execution_claims.get_by_proposal(proposal_id)
        receipt = await uow.action_receipts.get_optional_by_proposal(proposal_id)
        await uow.rollback()
    if claim is None:
        raise AssertionError("expected durable action execution claim")
    return staged, claim, receipt


def _grant_rows(engine: Engine, grant_ids: tuple[UUID, UUID]) -> list[Mapping[str, Any]]:
    with engine.connect() as connection:
        rows = (
            connection.exec_driver_sql(
                "SELECT id,consumed_at,subject_authority_generation "
                "FROM authentication_grants WHERE id IN (?,?) ORDER BY id",
                tuple(str(grant_id) for grant_id in grant_ids),
            )
            .mappings()
            .all()
        )
    return list(rows)


def _result_count(engine: Engine, proposal_id: UUID) -> int:
    with engine.connect() as connection:
        return cast(
            int,
            connection.exec_driver_sql(
                "SELECT count(*) FROM lifecycle_action_results WHERE proposal_id=?",
                (str(proposal_id),),
            ).scalar_one(),
        )


def _receipt_count(engine: Engine, proposal_id: UUID) -> int:
    with engine.connect() as connection:
        return cast(
            int,
            connection.exec_driver_sql(
                "SELECT count(*) FROM action_receipts WHERE proposal_id=?",
                (str(proposal_id),),
            ).scalar_one(),
        )


def _result_row(engine: Engine, proposal_id: UUID) -> Mapping[str, Any]:
    with engine.connect() as connection:
        return cast(
            Mapping[str, Any],
            connection.exec_driver_sql(
                "SELECT action_name,resource_scope,resource_id,subject_id,grant_id,receipt_id,"
                "media_type,cache_control,filename,document_json,token,state "
                "FROM lifecycle_action_results WHERE proposal_id=?",
                (str(proposal_id),),
            )
            .mappings()
            .one(),
        )


def _text(row: Mapping[str, Any], key: str) -> str:
    value = row[key]
    if type(value) is not str:
        raise AssertionError(f"{key} is not stored as text")
    return value


def _integer(row: Mapping[str, Any], key: str) -> int:
    value = row[key]
    if type(value) is not int:
        raise AssertionError(f"{key} is not stored as integer")
    return value


@pytest.mark.asyncio
async def test_external_execute_commits_claim_before_provider_io_and_retries_from_receipt(
    head_sqlcipher_engine: Engine,
) -> None:
    engine = head_sqlcipher_engine
    household_id, subject_id, session_id = _seed_owner_authority(engine)
    environment = _build_environment(engine)
    try:
        proposal = await _stage_reachy_gesture_test(
            environment,
            household_id=household_id,
            subject_id=subject_id,
            session_id=session_id,
        )
        first_grant_id = await _confirmed_grant(environment.authentication, proposal)

        receipt = await environment.coordinator.execute(proposal.proposal_id, first_grant_id)

        assert len(environment.provider.calls) == 1
        assert environment.provider.calls[0][0] == proposal.validated
        assert environment.provider.calls[0][1].grant_id == first_grant_id
        assert environment.provider.observed == [
            _ObservedProviderIo(
                proposal_status="pending",
                claim_state="sent",
                receipt_count=0,
                consumed_grant_generation=_OWNER_GENERATION,
            )
        ]
        staged, claim, stored_receipt = await _load_finished_state(
            environment.factory,
            environment.proposals,
            proposal.proposal_id,
        )
        assert receipt == stored_receipt
        assert staged.status == "executed"
        assert staged.execution_receipt_id == receipt.receipt_id
        assert claim.state == "succeeded"
        assert claim.receipt_id == receipt.receipt_id
        assert claim.proposal_id == staged.proposal_id
        assert claim.grant_id == first_grant_id
        assert receipt.proposal_id == staged.proposal_id
        assert receipt.household_id == staged.validated.binding.household_id
        assert receipt.action_name == staged.validated.binding.action_name
        assert receipt.resource_scope == staged.validated.resource_scope
        assert receipt.resource_id == staged.validated.binding.resource_id
        assert receipt.idempotency_key == staged.validated.binding.idempotency_key
        assert claim.sent_at is not None
        assert claim.finished_at is not None
        assert claim.created_at <= claim.sent_at <= claim.finished_at
        assert claim.sent_at <= receipt.occurred_at <= claim.finished_at

        retry_grant_id = await _confirmed_grant(environment.authentication, staged)
        retry_receipt = await environment.coordinator.execute(
            proposal.proposal_id,
            retry_grant_id,
        )

        assert retry_receipt == receipt
        assert len(environment.provider.calls) == 1
        retry_staged, retry_claim, retry_stored_receipt = await _load_finished_state(
            environment.factory,
            environment.proposals,
            proposal.proposal_id,
        )
        assert retry_staged == staged
        assert retry_claim == claim
        assert retry_stored_receipt == receipt
        grant_rows = _grant_rows(engine, (first_grant_id, retry_grant_id))
        assert len(grant_rows) == 2
        assert {UUID(_text(row, "id")) for row in grant_rows} == {
            first_grant_id,
            retry_grant_id,
        }
        assert all(_text(row, "consumed_at") for row in grant_rows)
        assert {parse_utc_storage(_text(row, "consumed_at")).tzinfo for row in grant_rows} == {UTC}
        assert {_integer(row, "subject_authority_generation") for row in grant_rows} == {
            _OWNER_GENERATION
        }
    finally:
        await environment.factory.aclose()


@pytest.mark.asyncio
async def test_external_result_document_commits_atomically_and_replays_existing_token(
    head_sqlcipher_engine: Engine,
) -> None:
    engine = head_sqlcipher_engine
    household_id, subject_id, session_id = _seed_owner_authority(engine)
    environment = _build_environment(engine, include_result=True)
    try:
        proposal = await _stage_reachy_gesture_test(
            environment,
            household_id=household_id,
            subject_id=subject_id,
            session_id=session_id,
        )
        first_grant_id = await _confirmed_grant(environment.authentication, proposal)

        receipt = await environment.coordinator.execute(proposal.proposal_id, first_grant_id)

        assert len(environment.provider.calls) == 1
        provider_auth = environment.provider.calls[0][1]
        result = await environment.action_results.recover_token_for_receipt(receipt, provider_auth)
        assert result.token == "reachy-result-token-000000000000"
        assert result.receipt == receipt
        assert result.grant_id == first_grant_id
        assert result.subject_id == subject_id
        assert result.media_type == "application/json"
        assert result.cache_control == "no-store"
        assert result.filename == "reachy-result.json"
        assert result.expires_at == receipt.occurred_at + timedelta(minutes=10)
        assert result.document == {"observed": "reachy-ok"}
        assert _result_count(engine, proposal.proposal_id) == 1
        row = _result_row(engine, proposal.proposal_id)
        assert _text(row, "action_name") == "reachy.gesture_test"
        assert _text(row, "resource_scope") == proposal.validated.resource_scope
        assert _text(row, "resource_id") == str(proposal.validated.draft.resource_id)
        assert _text(row, "subject_id") == str(subject_id)
        assert _text(row, "grant_id") == str(first_grant_id)
        assert _text(row, "receipt_id") == str(receipt.receipt_id)
        assert _text(row, "state") == "available"
        assert json.loads(_text(row, "document_json")) == {"observed": "reachy-ok"}

        retry_grant_id = await _confirmed_grant(environment.authentication, proposal)
        retry_receipt = await environment.coordinator.execute(
            proposal.proposal_id,
            retry_grant_id,
        )
        recovered = await environment.action_results.recover_token_for_receipt(
            retry_receipt,
            provider_auth,
        )

        assert retry_receipt == receipt
        assert recovered.token == result.token
        assert len(environment.provider.calls) == 1
        assert _result_count(engine, proposal.proposal_id) == 1
    finally:
        await environment.factory.aclose()


@pytest.mark.asyncio
async def test_profile_export_result_cancelled_after_target_delete_commits_without_document_leak(
    head_sqlcipher_engine: Engine,
) -> None:
    engine = head_sqlcipher_engine
    household_id, subject_id, session_id = _seed_owner_authority(engine)
    environment = _build_environment(
        engine,
        provider_kind="profile_export_delete_target",
        action_authorities_installed=True,
        replay_policy="idempotent_resume",
    )
    provider = cast(_SqlDeletingProfileExportProvider, environment.provider)
    try:
        await LocalCredentialBootstrapService(environment.authentication).provision_credential(
            household_id=household_id,
            subject_id=subject_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        proposal = await _stage_profile_export(
            environment,
            household_id=household_id,
            profile_id=subject_id,
            session_id=session_id,
        )
        grant_id = await _passkey_grant(environment.authentication, proposal)

        with pytest.raises(PermissionError, match="action_result_cancelled"):
            await environment.coordinator.execute(proposal.proposal_id, grant_id)

        assert len(provider.calls) == 1
        assert provider.observed == [
            _ObservedProviderIo(
                proposal_status="pending",
                claim_state="sent",
                receipt_count=0,
                consumed_grant_generation=_OWNER_GENERATION,
            )
        ]
        staged, claim, stored_receipt = await _load_finished_state(
            environment.factory,
            environment.proposals,
            proposal.proposal_id,
        )
        assert stored_receipt.reason_code == "profile_export_raced_with_delete"
        assert staged.status == "executed"
        assert staged.execution_receipt_id == stored_receipt.receipt_id
        assert claim.state == "succeeded"
        assert claim.receipt_id == stored_receipt.receipt_id
        assert _result_count(engine, proposal.proposal_id) == 0
        with engine.connect() as connection:
            leaked_rows = connection.exec_driver_sql(
                "SELECT COUNT(*) FROM lifecycle_action_results WHERE document_json LIKE ?",
                (f"%{provider.private_marker}%",),
            ).scalar_one()
        assert leaked_rows == 0

        retry_receipt = await environment.coordinator.complete_post_commit(claim.claim_id)

        assert retry_receipt == stored_receipt
        assert len(provider.calls) == 1
        assert _result_count(engine, proposal.proposal_id) == 0
    finally:
        await environment.factory.aclose()


@pytest.mark.asyncio
async def test_external_result_final_commit_failure_rolls_back_receipt_and_result(
    head_sqlcipher_engine: Engine,
) -> None:
    engine = head_sqlcipher_engine
    household_id, subject_id, session_id = _seed_owner_authority(engine)
    failing_scope: _CommitFailingMutationScope | None = None

    def mutation_scope_factory(factory: AsyncUnitOfWorkFactory) -> _CommitFailingMutationScope:
        nonlocal failing_scope
        failing_scope = _CommitFailingMutationScope(factory, fail_commit_number=3)
        return failing_scope

    environment = _build_environment(
        engine,
        include_result=True,
        mutation_scope_factory=mutation_scope_factory,
    )
    try:
        proposal = await _stage_reachy_gesture_test(
            environment,
            household_id=household_id,
            subject_id=subject_id,
            session_id=session_id,
        )
        grant_id = await _confirmed_grant(environment.authentication, proposal)

        with pytest.raises(
            PermissionError,
            match="execution_ambiguous_requires_reconciliation",
        ):
            await environment.coordinator.execute(proposal.proposal_id, grant_id)

        assert failing_scope is not None
        assert failing_scope.failed_commit_number == 3
        assert len(environment.provider.calls) == 1
        assert _receipt_count(engine, proposal.proposal_id) == 0
        assert _result_count(engine, proposal.proposal_id) == 0
        staged, claim, _unused_receipt = await _load_finished_state_allowing_missing_receipt(
            environment.factory,
            environment.proposals,
            proposal.proposal_id,
        )
        assert staged.status == "pending"
        assert staged.execution_receipt_id is None
        assert claim.state == "ambiguous"
        assert claim.receipt_id is None
    finally:
        await environment.factory.aclose()
