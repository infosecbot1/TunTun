from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from dataclasses import dataclass, replace
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest_asyncio
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_contracts.actions import (
    ActionBinding,
    ChildMemoryDecisionEvidence,
    DiagnosticActionDraft,
    MemoryActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment, Sensitivity, canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.memory import (
    ApprovedMemory,
    MemoryAudience,
    MemoryProposalDraft,
    PreferenceContent,
    ProposalContext,
)
from tuntun_contracts.policy import (
    AdminSessionPrincipal,
    AssuranceLevel,
    AuthContext,
    AuthenticationChallenge,
    AuthenticationRequest,
    AuthenticationResponse,
    AuthGrant,
)
from tuntun_core.adapters.sqlcipher.action_claim_repositories import action_claim_repository_facades
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.action_repositories import (
    action_receipt_repository_facades,
    action_repository_facades,
)
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryProposalService
from tuntun_core.adapters.sqlcipher.memory_approval_locators import SqlMemoryApprovalLocatorService
from tuntun_core.adapters.sqlcipher.memory_repository import (
    SqlMemoryRepository,
    _ChildMemoryWriteProof,
    _insert_memory_record,
)
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import OwnerApprovalTokenCipher
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
    SqlWebAuthnCredentialRepository,
)
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    SqlOwnerLockoutRepository,
)
from tuntun_core.adapters.sqlcipher.ownership_reconciliation import InstallationOwnershipReconciler
from tuntun_core.adapters.sqlcipher.prepared_display_crypto import PreparedMutationDisplayCipher
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.auth_dtos import (
    LoopbackOrLanSessionView,
    PasskeyAssertionRequest,
    PasskeyOptionsRequest,
    PasskeyRegistrationOptionsRequest,
    PasskeyRegistrationRequest,
)
from tuntun_core.api.memory_action_mapper import MemoryDecisionActionMapper, OwnerActionMapper
from tuntun_core.api.mutations import MutationCoordinator
from tuntun_core.api.owner_auth import LoopbackProofRequest, OwnerRequestContext
from tuntun_core.api.profile_action_mapper import ProfileExportIntent, ProfileLifecycleActionMapper
from tuntun_core.bootstrap.action_memory import (
    ActionActorPseudonymService,
    ActionProposalAuditMapper,
    ActionReceiptCommitmentService,
    ProductionActionReceiptFactory,
    UuidFactory,
    build_sqlcipher_action_evidence_authentication,
    build_sqlcipher_action_evidence_runtime,
)
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
    build_task1_sqlcipher_uow_factory,
)
from tuntun_core.bootstrap.owner_mutations import _HouseholdOwnerAuthority
from tuntun_core.deploy.owner_lockout_scope import ClosedEnrollmentAuthority
from tuntun_core.deploy.ownership_store import require_installation_fenced
from tuntun_core.domain.profile import ConsentPurpose, GrantConsent
from tuntun_core.services.actions.approval_evidence import ApprovalEvidenceCommitments
from tuntun_core.services.actions.approval_history import AcceptedActionApprovalHistory
from tuntun_core.services.actions.claim_audit import ActionClaimAuditMapper
from tuntun_core.services.actions.claims import (
    ActionExecutionClaimAuthenticator,
    ActionExecutionClaimAuthorityService,
)
from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
from tuntun_core.services.actions.executor import (
    ActionExecutor,
    ActionMutationCoordinator,
    PreparedExternalExecution,
)
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
    ActionResourceScopeBuilder,
    child_memory_decision_parameters,
    consent_parameters,
)
from tuntun_core.services.actions.policy_requests import ActionPolicyRequestFactory
from tuntun_core.services.actions.proposals import ActionProposalService
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.actions.providers.identity import IdentityLocalActionProvider
from tuntun_core.services.actions.receipt_audit import ActionReceiptAuditMapper
from tuntun_core.services.actions.receipts import ActionReceiptAuthenticator, ActionReceiptValidator
from tuntun_core.services.actions.source_receipts import AuditActionSourceReceiptService
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.auth.local import LocalCredentialBootstrapService
from tuntun_core.services.auth.local_presence import (
    LocalConsoleObservation,
    LocalPresenceReceipt,
)
from tuntun_core.services.auth.owner_lockout import OwnerLockoutReplacementCommitter
from tuntun_core.services.auth.owner_lockout_proof import (
    OwnerLockoutFinishProofVerifier,
    RecoveryRequestProof,
    finish_proof_payload,
)
from tuntun_core.services.auth.owner_lockout_records import (
    MAX_GENERATION,
    OwnerLockoutCandidateV1,
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutReservationV1,
    OwnerLockoutRun,
    RetirementCounts,
    RetirementIntent,
    parse_run_columns,
    replacement_parameters,
    run_columns,
    scope_from_authenticated_installation,
)
from tuntun_core.services.auth.owner_passkeys import (
    ProductionOwnerPasskeyAuthService,
    _challenge_snapshot_hmac,
    _consume_credential_step_up_grant,
    _insert_webauthn_session_authority,
    _require_credential_step_up_grant,
)
from tuntun_core.services.auth.persistence import (
    WebAuthnChallengeRecord,
    WebAuthnCredentialRecord,
)
from tuntun_core.services.auth.recovery import RecoveryService
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.memory.child_authority import MemoryChildAuthorityCommitments
from tuntun_core.services.memory.direct_approval_history import DirectMemoryApprovalHistory
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
from tuntun_testing.fake_clock import FakeClock

from tests.fixtures.owner_lockout_custody import (
    OWNER_LOCKOUT_CUSTODY,
    acquire_owner_search_inputs,
    bind_owner_search_inputs,
    close_owner_custody,
    new_owner_custody,
    observe_owner_engine,
    owner_cleanup_note,
    owner_custody_for,
    owner_original,
    owner_sync_connection,
    require_owner_observation,
    require_owner_originals_released,
)
from tests.identity_support import build_test_task1_accounting_factory, task1_test_identity_keys
from tests.integration.deploy.test_installation_ownership_lifecycle import (
    KEY,
    NOW,
    _dispatch,
    _prepare,
    issued_install,
)
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.integration.storage.test_owner_recovery_runtime import (
    HOUSEHOLD_ID,
    OWNER_ID,
    PIN,
    RECOVERY_CODE,
)
from tests.integration.storage.test_owner_recovery_runtime import (
    binding as ordinary_binding,
)
from tests.integration.storage.test_production_owner_passkeys import (
    _assertion,
    _proof_public_key_b64,
    _registration_attestation,
    _user_handle,
)
from tests.integration.storage.test_webauthn_persistence import _credential

__all__ = ["issued_install", "lockout_case"]


_FIXTURE_CUSTODY = OWNER_LOCKOUT_CUSTODY
_FIXTURE_WORKERS = []


def _tracked_worker(factory, coroutine):
    worker = asyncio.create_task(coroutine)
    _FIXTURE_WORKERS.append((factory, worker))
    return worker


async def _settle_worker(factory, worker, release, primary):
    release.set()
    custody = owner_custody_for(factory)
    try:
        if not worker.done():
            worker.cancel()
        done, _ = await asyncio.wait((worker,), timeout=10)
        if worker not in done:
            raise RuntimeError("owner_lockout_fixture_worker_unresolved")
        if not worker.cancelled():
            worker.exception()
        require_owner_originals_released(custody, worker=worker)
        _FIXTURE_WORKERS.remove((factory, worker))
    except BaseException as cleanup:
        custody["errors"].append(cleanup)
        if primary is None:
            raise
        owner_cleanup_note(
            primary, f"owner_lockout_worker_cleanup_unresolved:{type(cleanup).__name__}"
        )


def _cleanup_note(primary, message):
    owner_cleanup_note(primary, message)


async def _close_fixture(custody, primary):
    pending = [worker for factory, worker in _FIXTURE_WORKERS if factory is custody["factory"]]
    if pending:
        custody["errors"].append(RuntimeError("owner_lockout_fixture_workers_still_retained"))
    await close_owner_custody(custody, primary)


def _public_jwk(private) -> bytes:
    numbers = private.public_key().public_numbers()

    def coordinate(value):
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode("ascii")

    return canonical_mapping_bytes(
        {"kty": "EC", "crv": "P-256", "x": coordinate(numbers.x), "y": coordinate(numbers.y)}
    )


def _cose_public(private) -> bytes:
    numbers = private.public_key().public_numbers()
    # Canonical five-field COSE EC2/ES256/P-256 public key, no private scalar.
    return (
        b"\xa5\x01\x02\x03\x26\x20\x01\x21\x58\x20"
        + numbers.x.to_bytes(32, "big")
        + b"\x22\x58\x20"
        + numbers.y.to_bytes(32, "big")
    )


def _sealed_run(run, authenticator):
    values = run_columns(run)
    values["integrity_key_id"], values["integrity_hmac"] = authenticator.seal(
        "auth.owner-lockout.run.v1", values
    )
    assert parse_run_columns(values, authenticator) == run
    return values


def _fixture_insert(tx, table, values):
    assert table in {"owner_lockout_runs", "owner_lockout_retirement_snapshots"}
    columns = tuple(sorted(values))
    assert (
        tx.exec_driver_sql(
            f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
            tuple(values[name] for name in columns),
        ).rowcount
        == 1
    )


async def _legacy_session_surfaces(original, clock):
    now = clock.now()
    principals = tuple(
        AdminSessionPrincipal(
            admin_session_id=uuid4(),
            household_id=HOUSEHOLD_ID,
            subject_id=OWNER_ID,
            owner_generation=generation,
            profile_version=1,
            session_version=1,
            access_mode=mode,
            authenticated_at=now,
            idle_expires_at=now + timedelta(minutes=15),
            absolute_expires_at=now + timedelta(hours=8),
        )
        for mode, generation in (("loopback", 1), ("loopback", 7), ("lan_https", 1))
    )
    for principal in principals:
        await original.admin_sessions.insert_in_uow(principal, None)

    # Synthetic SQL commissioning/history only; no LAN listener, certificate,
    # discovery, browser, installed configuration or network claim is involved.
    def seed(tx):
        timestamp = utc_storage(now)
        tx.exec_driver_sql(
            "INSERT INTO lan_origin_commissioning(singleton_id,generation,stat"
            "e,canonical_json,commissioning_sha256,committed_at,last_verified_"
            "at,last_failure_code) "
            "VALUES(1,1,'enabled','{}',?,?,?,NULL)",
            ("d" * 64, timestamp, timestamp),
        )
        tx.exec_driver_sql(
            "INSERT INTO loopback_session_proofs(token_sha256,admin_session_id"
            ",proof_public_key_p256_jwk_json,current_nonce_sha256,issued_at,no"
            "nce_issued_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,NULL)",
            (
                b"t" * 32,
                str(principals[0].admin_session_id),
                _public_jwk(ec.derive_private_key(83, ec.SECP256R1())),
                b"n" * 32,
                timestamp,
                timestamp,
            ),
        )

    await original.run_sync(seed)
    await original.lan_admin_sessions.create_in_uow(
        principals[2].admin_session_id, origin_generation=1, created_at=now
    )
    assert (
        await original.admin_sessions.require_principal_in_uow(principals[0], now) == principals[0]
    )
    assert (
        await original.lan_admin_sessions.require_current_in_uow(
            principals[2].admin_session_id, origin_generation=1, now=now
        )
    ).revoked_at is None
    return principals


@dataclass(frozen=True)
class OldLocalSurfaces:
    passkey_id: UUID
    open_pin: AuthenticationChallenge
    open_passkey: AuthenticationChallenge
    unused_pin: AuthGrant
    consumed_pin: AuthGrant
    presence: LocalPresenceReceipt
    created_at: str


async def _old_local_surfaces(factory, services, bootstrap, clock, keys):
    passkey_id = await bootstrap.provision_credential(
        household_id=HOUSEHOLD_ID,
        subject_id=OWNER_ID,
        factor="passkey",
        capability="owner_admin",
        secret="synthetic legacy passkey 0123456789 abcdefghijklmnopqrstuvwxyz",
    )
    challenges = []
    for assurance in (
        AssuranceLevel.PIN_VERIFIED,
        AssuranceLevel.PASSKEY_VERIFIED,
        AssuranceLevel.PIN_VERIFIED,
        AssuranceLevel.PIN_VERIFIED,
    ):
        challenges.append(
            await services.authentication.start(
                AuthenticationRequest(
                    subject_id=OWNER_ID,
                    binding=ordinary_binding(keys),
                    requested_assurance=assurance,
                )
            )
        )
    grants = []
    for challenge in challenges[2:]:
        grants.append(
            await services.authentication.verify(
                AuthenticationResponse(
                    challenge_id=challenge.challenge_id,
                    response=PIN,
                    occurred_at=clock.now(),
                )
            )
        )
    async with owner_original(factory) as original:
        context = await services.authentication.consume_in_uow(
            original, grants[1].grant_id, grants[1].binding
        )
        assert context.consumed_at == clock.now()
        await original.commit()
    presence = await services.local_presence.issue(
        LocalConsoleObservation(
            interactive=True,
            remote=False,
            ssh_connection=False,
            os_user_confirmed=True,
            login_session_id="synthetic-old-lockout-console",
        ),
        ordinary_binding(keys),
    )
    assert await services.local_presence.verify(presence, presence.binding) == presence
    return OldLocalSurfaces(
        passkey_id,
        challenges[0],
        challenges[1],
        grants[0],
        grants[1],
        presence,
        utc_storage(clock.now()),
    )


class _NoProviderSource:
    async def require_persisted_scope_in_uow(self, *args, **kwargs):
        # This fixture admits only actual local source receipts. Never fabricate
        # a provider response receipt or make a provider/network call.
        raise AssertionError("provider source is outside the lockout fixture")


class _SyntheticActionEndpoint:
    provider_name = "synthetic_lockout"
    action_names = frozenset({"reachy.gesture_test", "profile.export"})

    def __init__(self, factory, clock):
        self.factory = factory
        self.receipts = ProductionActionReceiptFactory(UuidFactory(), clock)
        self.calls = []
        self.observed = []
        self.pause = False
        self.fail_after_send = False
        self.entered, self.release = asyncio.Event(), asyncio.Event()

    async def execute(self, proposal, auth):
        self.calls.append((proposal, auth))
        # No robot/network/native endpoint exists. This genuine independent
        # observer only proves the coordinator released its committed writer.
        async with owner_original(self.factory) as original:
            claim = await original.action_execution_claims.get_by_proposal(
                proposal.draft.proposal_id
            )
            assert claim is not None and claim.state == "sent"
            assert claim.grant_id == auth.grant_id and claim.provider_name == self.provider_name
            assert (
                await original.action_receipts.get_optional_by_proposal(claim.proposal_id) is None
            )
            self.observed.append(claim)
        assert original.terminal_release_complete
        self.entered.set()
        if self.pause:
            await asyncio.wait_for(self.release.wait(), 10)
        if self.fail_after_send:
            raise RuntimeError("synthetic_external_response_lost")
        return self.receipts.executed(proposal, provider_name=self.provider_name)


@dataclass(frozen=True)
class ActionSurfaces:
    proposals: ActionProposalService
    provenance: ActionProposalProvenance
    sources: AuditActionSourceReceiptService
    parameters: PrivateCommitmentService
    coordinator: ActionMutationCoordinator
    endpoint: _SyntheticActionEndpoint


def _compose_action_surfaces(factory, services, clock, keys, audit_chain):
    parameters = PrivateCommitmentService(keys.action_parameters)
    approval = ApprovalEvidenceCommitments(parameters)
    approval_evidence = ApprovalEvidenceRepository(commitments=approval)
    sources = AuditActionSourceReceiptService(
        chain_key_id=keys.audit_chain.key_id,
        chain_root=keys.audit_chain.root_key,
        payload_key_id=keys.audit_payload.key_id,
        payload_root=keys.audit_payload.root_key,
        clock=clock,
    )
    provenance = ActionProposalProvenance(
        keys.audit_payload.root_key, key_id=keys.audit_payload.key_id
    )
    bindings = ActionBindingVerifier()
    audit_parameters = PrivateCommitmentService(keys.audit_payload)
    proposals = ActionProposalService(
        approval_evidence=approval_evidence,
        approval_commitments=approval,
        validator=ActionValidator(ActionRegistry.default(), ActionResourceScopeBuilder(), clock),
        provenance=provenance,
        source_evidence=ActionSourceEvidenceService(_NoProviderSource(), sources),
        crypto=ActionProposalCrypto(
            keys.action_parameters.root_key, source_key_id=keys.action_parameters.key_id
        ),
        binding_verifier=bindings,
        uow_factory=factory,
        audit=AsyncAuditLedger(audit_chain),
        audit_mapper=ActionProposalAuditMapper(
            UuidFactory(),
            ActionActorPseudonymService(audit_parameters),
            ActionReceiptCommitmentService(audit_parameters),
        ),
        clock=clock,
    )
    factory.register_repository_facades(action_repository_facades())
    factory.register_repository_facades(
        action_receipt_repository_facades(
            ActionReceiptAuthenticator(keys.receipt.root_key, key_id=keys.receipt.key_id),
        )
    )
    factory.register_repository_facades(
        action_claim_repository_facades(
            ActionExecutionClaimAuthenticator(keys.receipt.root_key, key_id=keys.receipt.key_id),
            ActionExecutionClaimAuthorityService(
                proposals=proposals,
                authentication=services.authentication,
                binding_verifier=bindings,
                receipt_validator=ActionReceiptValidator(),
            ),
        )
    )
    endpoint = _SyntheticActionEndpoint(factory, clock)
    providers = ActionProviderRegistry()
    providers.register_external(endpoint, replay_policy="deny")
    ids = UuidFactory()
    providers.register_local(
        IdentityLocalActionProvider(
            services.enrollments, ProductionActionReceiptFactory(ids, clock)
        )
    )
    mutation_scope = services.enrollment_mutations.mutation_scope
    mutation_scope.require_uow_factory(factory)
    pseudonyms = ActionActorPseudonymService(audit_parameters)
    audit_commitments = ActionReceiptCommitmentService(audit_parameters)
    coordinator = ActionMutationCoordinator(
        history=AcceptedActionApprovalHistory(evidence=approval_evidence, commitments=approval),
        proposals=proposals,
        authentication=services.authentication,
        executor=ActionExecutor(
            policy=services.policy,
            policy_requests=ActionPolicyRequestFactory(ActionRegistry.default(), bindings),
            providers=providers,
            receipt_validator=ActionReceiptValidator(),
            clock=clock,
        ),
        receipt_audits=ActionReceiptAuditMapper(ids, pseudonyms, audit_commitments),
        claim_audits=ActionClaimAuditMapper(ids, pseudonyms, audit_commitments),
        audit=AsyncAuditLedger(audit_chain),
        mutation_scope=mutation_scope,
    )
    return ActionSurfaces(proposals, provenance, sources, parameters, coordinator, endpoint)


@dataclass(frozen=True)
class OldActionSurface:
    draft: DiagnosticActionDraft
    context: ProposalContext
    proposal: object
    grant: AuthGrant
    claim: object
    receipt: object | None = None


async def _old_action_surface(factory, services, actions, clock):
    device_id, session_id = uuid4(), uuid4()
    context = ProposalContext(
        household_id=HOUSEHOLD_ID,
        subject_id=OWNER_ID,
        actor_subject_id=OWNER_ID,
        session_id=session_id,
        turn_id=uuid4(),
    )
    draft = DiagnosticActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="reachy.gesture_test",
        resource_type="reachy",
        resource_id=device_id,
        parameters_commitment=actions.parameters.commit_private(
            "action.parameters",
            canonical_mapping_bytes({"registered_asset_id": "synthetic-lockout-wave-v1"}),
        ),
        uncertainty_micros=0,
        expires_at=clock.now() + timedelta(minutes=5),
        idempotency_key=uuid4(),
        registered_asset_id="synthetic-lockout-wave-v1",
    )

    def seed_session(tx):
        timestamp = utc_storage(clock.now())
        tx.exec_driver_sql(
            "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
            "signing_public_key,signing_key_id,last_sequence,paired_at,revoked"
            "_at) "
            "VALUES(?,?,'reachy-mini',?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(HOUSEHOLD_ID),
                f"synthetic-lockout-{device_id}",
                b"p" * 32,
                "synthetic-lockout-device-v1",
                timestamp,
            ),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subj"
            "ect_id,opened_at,last_activity_at,closed_at) "
            "VALUES(?,?,?,'active',?,?,?,NULL)",
            (
                str(session_id),
                str(HOUSEHOLD_ID),
                str(device_id),
                str(OWNER_ID),
                timestamp,
                timestamp,
            ),
        )

    async with owner_original(factory) as original:
        await original.run_sync(seed_session)
        source_id = await actions.sources.issue_in_uow(original, context, origin="local")
        await original.commit()
    actions.provenance.attach_local(draft, context, source_receipt_id=source_id, origin="local")
    proposal = await actions.proposals.stage(draft, context)
    challenge = await services.authentication.start(
        AuthenticationRequest(
            subject_id=OWNER_ID,
            binding=proposal.validated.binding,
            requested_assurance=AssuranceLevel.CONFIRMED,
        )
    )
    grant = await services.authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response="CONFIRM",
            occurred_at=clock.now(),
        )
    )
    async with owner_original(factory) as original:
        prepared = await actions.coordinator.execute_in_uow(
            original, proposal.proposal_id, grant.grant_id
        )
        assert type(prepared) is PreparedExternalExecution and prepared.claim_created
        claim = await original.action_execution_claims.get_by_proposal(proposal.proposal_id)
        assert claim is not None and claim.state == "pending"
        assert claim.claim_id == prepared.claim_id and claim.grant_id == grant.grant_id
        consumed = await services.authentication.require_consumed_context_in_uow(
            original, grant.grant_id, grant.binding
        )
        assert consumed.consumed_at == clock.now()
        assert await original.action_execution_claims.get_by_proposal(proposal.proposal_id) == claim
        await original.commit()
    return OldActionSurface(draft, context, proposal, grant, claim)


@dataclass(frozen=True)
class OldCanonicalChallenges:
    service: ProductionOwnerPasskeyAuthService
    open_login: WebAuthnChallengeRecord
    consumed_login: WebAuthnChallengeRecord


async def _old_canonical_challenges(factory, services, clock, keys, credential):
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=clock,
        relying_party=WebAuthnRelyingParty(
            credential.rp_id, credential.origin, "Synthetic lockout"
        ),
        local_authentication=services.authentication,
        binding_root=keys.action_parameters.root_key,
        binding_key_id=keys.action_parameters.key_id,
    )
    records = []
    for terminal in (False, True):
        options = await asyncio.wait_for(
            service.create_passkey_options(PasskeyOptionsRequest()), 10
        )
        decoded = json.loads(base64.b64decode(options.public_key_options_json_b64, validate=True))
        encoded = decoded["challenge"]
        challenge = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        digest = hashlib.sha256(challenge).digest()
        async with owner_original(factory) as original:
            record = await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "login",
                digest,
                now=clock.now(),
            )
            assert record.subject_id is None and record.capability == "owner_admin"
            assert record.household_id == HOUSEHOLD_ID and record.consumed_at is None
            assert service._require_challenge_integrity(record) is None
            if terminal:
                # Genuine canonical consumption for a HISTORY control only.
                # No assertion, session issuance or login qualification is claimed.
                record = await original.webauthn_challenges.consume_by_challenge_hash_in_uow(
                    "login",
                    digest,
                    now=clock.now(),
                )
                assert record.consumed_at == clock.now()
                await original.commit()
            records.append(record)
    return OldCanonicalChallenges(service, records[0], records[1])


@dataclass(frozen=True)
class OldPreparedSurface:
    coordinator: MutationCoordinator
    authority: ProductionOwnerPasskeyAuthService
    context: OwnerRequestContext
    intent: ProfileExportIntent
    idempotency_key: UUID
    prepared: object
    record: object
    grant: AuthGrant
    receipt: object | None


async def _old_prepared_surface(
    factory, services, actions, clock, keys, principal, credential, phase, monkeypatch
):
    # Explicit synthetic canonical login HISTORY, not an assertion ceremony,
    # login producer, DPoP proof or recovery qualification. The actual current-
    # session consumer below still joins this admitted credential and version.
    profile_crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    label = "Synthetic lockout owner"
    encrypted_label = profile_crypto.seal_display_label(HOUSEHOLD_ID, OWNER_ID, 1, label)
    async with owner_original(factory) as original:
        await original.run_sync(
            lambda tx: _insert_webauthn_session_authority(
                tx,
                principal=principal,
                credential=credential,
                now=clock.now(),
            )
        )
        changed = await original.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    (
                        "UPDATE subjects SET encrypted_display_label=? WHERE id=? AND "
                        "household_id=? AND version=1"
                    ),
                    (encrypted_label, str(OWNER_ID), str(HOUSEHOLD_ID)),
                ).rowcount
            )
        )
        assert changed == 1
        await original.commit()
    authority_service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory,
        clock=clock,
        relying_party=WebAuthnRelyingParty(
            credential.rp_id, credential.origin, "Synthetic lockout"
        ),
        local_authentication=services.authentication,
        binding_root=keys.action_parameters.root_key,
        binding_key_id=keys.action_parameters.key_id,
    )
    authority = _HouseholdOwnerAuthority(HOUSEHOLD_ID, authority_service)
    context = OwnerRequestContext(principal=principal, lan_origin_generation=None)
    async with owner_original(factory) as original:
        assert (
            await authority_service.require_current_in_uow(original, context, clock.now())
            == context
        )
    profiles = ProfileLifecycleActionMapper(
        authority=authority,
        profile_crypto=profile_crypto,
        commitments=actions.parameters,
        provenance=actions.provenance,
        sources=actions.sources,
        clock=clock,
        ids=UuidFactory(),
    )
    # Compose the real closed dispatcher. Its unused memory branch is also a
    # real deny-by-authority implementation, never an allow-all test stub.
    locators = SqlMemoryApprovalLocatorService(
        factory=factory,
        authority=authority,
        consents=services.consents,
        commitments=actions.parameters,
        approval_tokens=OwnerApprovalTokenCipher(
            keys.action_parameters.root_key,
            source_key_id=keys.action_parameters.key_id,
            household_id=HOUSEHOLD_ID,
        ),
        clock=clock,
    )
    mapper = OwnerActionMapper(
        profiles=profiles,
        memory=MemoryDecisionActionMapper(
            locators=locators,
            commitments=actions.parameters,
            provenance=actions.provenance,
            sources=actions.sources,
            clock=clock,
            ids=UuidFactory(),
        ),
    )
    coordinator = MutationCoordinator(
        proposals=actions.proposals,
        prepared_display=PreparedMutationDisplayCipher(
            keys.profile.root_key, source_key_id=keys.profile.key_id, household_id=HOUSEHOLD_ID
        ),
        mapper=mapper,
        authority=authority,
        clock=clock,
        ids=UuidFactory(),
        uow_factory=AtomicMutationScope(factory),
        actions=actions.coordinator,
    )
    intent, idempotency = ProfileExportIntent(profile_id=OWNER_ID, exact_label=label), uuid4()
    prepared = await asyncio.wait_for(coordinator.prepare(context, intent, idempotency), 10)
    assert prepared.display_text == f"Export {label}. Exported copies cannot be remotely revoked."
    assert await asyncio.wait_for(coordinator.prepare(context, intent, idempotency), 10) == prepared
    challenge = await services.authentication.start(
        AuthenticationRequest(
            subject_id=OWNER_ID,
            binding=prepared.binding,
            requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        )
    )
    grant = await services.authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response="synthetic legacy passkey 0123456789 abcdefghijklmnopqrstuvwxyz",
            occurred_at=clock.now(),
        )
    )
    receipt = None
    if phase != "prepared_open":
        # Inject only at the real post-commit boundary. Genuine preparation,
        # approval audit, grant consumption and authenticated claim persist first.
        primary = RuntimeError("synthetic_pause_before_prepared_external_send")

        async def pause_before_send(claim_id):
            raise primary

        with monkeypatch.context() as injection:
            injection.setattr(actions.coordinator, "complete_post_commit", pause_before_send)
            try:
                await asyncio.wait_for(
                    coordinator.execute(context, intent, idempotency, grant.grant_id), 10
                )
            except RuntimeError as error:
                assert error is primary
            else:
                raise AssertionError("expected exact post-commit interruption")
        async with owner_original(factory) as original:
            pending = await original.prepared_mutations.lock_for_execution_by_scope(
                principal.admin_session_id,
                idempotency,
                now=clock.now(),
            )
            claim = await original.action_execution_claims.get_by_proposal(
                prepared.proposal.draft.proposal_id
            )
            assert pending.state == "external_pending" and pending.receipt_id is None
            assert claim.state == "pending" and claim.claim_id == pending.claim_id
            assert claim.grant_id == grant.grant_id and pending.grant_id == grant.grant_id
        if phase == "prepared_completed":
            # Complete through the actual claim/receipt pipeline, but deliberately
            # leave owner metadata external_pending. No export/archive is created:
            # this tests the coordinator against a no-I/O synthetic endpoint only.
            receipt = await asyncio.wait_for(
                actions.coordinator.complete_post_commit(claim.claim_id), 10
            )
            async with owner_original(factory) as original:
                await actions.coordinator.require_durable_acceptance_in_uow(
                    original,
                    proposal_id=prepared.proposal.draft.proposal_id,
                    grant_id=grant.grant_id,
                    claim_id=claim.claim_id,
                    provider_name=claim.provider_name,
                    receipt=receipt,
                )
    async with owner_original(factory) as original:
        record = await original.prepared_mutations.lock_for_execution_by_scope(
            principal.admin_session_id,
            idempotency,
            now=clock.now(),
        )
        assert record.state == ("open" if phase == "prepared_open" else "external_pending")
        assert record.authority_retired_at is None and record.receipt_id is None
        staged = await actions.proposals.reload_validated_in_uow(original, record.proposal_id)
        assert (
            staged.origin == "admin"
            and staged.validated.binding.session_id == principal.admin_session_id
        )
    return OldPreparedSurface(
        coordinator,
        authority_service,
        context,
        intent,
        idempotency,
        prepared,
        record,
        grant,
        receipt,
    )


async def _canonical_await(factory, coroutine):
    worker = _tracked_worker(factory, coroutine)
    primary = None
    try:
        done, _ = await asyncio.wait((worker,), timeout=10)
        if worker not in done:
            raise RuntimeError("owner_lockout_canonical_wait_timeout")
        return worker.result()
    except BaseException as error:
        primary = error
        raise
    finally:
        await _settle_worker(factory, worker, asyncio.Event(), primary)


async def _canonical_sql(factory, operation, *, commit=False):
    async with owner_original(factory) as original:
        result = await original.run_sync(operation)
        if commit:
            await original.commit()
        else:
            await original.rollback()
    outcome = original.transaction_outcome
    assert outcome is not None
    assert outcome.state == ("committed" if commit else "rolled_back")
    assert outcome.exit_complete and original.terminal_release_complete
    return result


async def _canonical_snapshot(factory):
    return await _canonical_sql(factory, _snapshot_in_uow)


def _canonical_b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _canonical_options_challenge(options):
    payload = json.loads(base64.b64decode(options.public_key_options_json_b64, validate=True))
    encoded = payload["challenge"]
    return base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))


def _canonical_old_dpop(private, session, clock):
    assert session.loopback_token is not None and session.proof_nonce is not None
    url, body = "http://127.0.0.1:8787/api/v1/overview", b""
    payload = canonical_mapping_bytes(
        {
            "ath": _canonical_b64url(
                hashlib.sha256(session.loopback_token.encode("ascii")).digest()
            ),
            "body_sha256": _canonical_b64url(hashlib.sha256(body).digest()),
            "htm": "GET",
            "htu": url,
            "iat": int(clock.now().timestamp()),
            "jti": str(uuid4()),
            "nonce": session.proof_nonce,
            "v": 1,
        }
    )
    signature = private.sign(payload, ec.ECDSA(hashes.SHA256()))
    return LoopbackProofRequest(
        token=session.loopback_token,
        proof=f"tuntun-dpop-v1.{_canonical_b64url(payload)}.{_canonical_b64url(signature)}",
        method="GET",
        canonical_url=url,
        body=body,
    )


def _canonical_add_binding(keys, context, *, ceremony_id, credential_id):
    return ActionBinding(
        household_id=HOUSEHOLD_ID,
        subject_id=OWNER_ID,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        session_id=context.principal.admin_session_id,
        action_name="credential.passkey.add",
        resource_type="credential",
        resource_id=credential_id,
        policy_version="phase1-owner-admin",
        parameter_commitment=PrivateCommitmentService(keys.action_parameters).commit_private(
            "action.parameters",
            canonical_mapping_bytes(
                {
                    "capability": "owner_admin",
                    "ceremony_id": str(ceremony_id),
                    "credential_id": str(credential_id),
                }
            ),
        ),
    )


async def _canonical_local_passkey_grant(services, clock, binding):
    challenge = await services.authentication.start(
        AuthenticationRequest(
            subject_id=OWNER_ID,
            binding=binding,
            requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        )
    )
    grant = await services.authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response="synthetic legacy passkey 0123456789 abcdefghijklmnopqrstuvwxyz",
            occurred_at=clock.now(),
        )
    )
    assert grant.binding == binding
    assert grant.assurance == AssuranceLevel.PASSKEY_VERIFIED
    assert grant.expires_at > clock.now()
    return grant


@dataclass(frozen=True)
class OldCanonicalConsumers:
    context: OwnerRequestContext
    credential: WebAuthnCredentialRecord
    login_request: PasskeyAssertionRequest
    registration_request: PasskeyRegistrationRequest
    registration_challenge: WebAuthnChallengeRecord
    registration_grant: AuthGrant
    unused_grant: AuthGrant
    consumed_grant: AuthGrant
    binding_root: bytes
    binding_key_id: str
    created_at: str
    pending_loopback_proof: LoopbackProofRequest
    proof_public_jwk: bytes
    pending_nonce: str

    def grant_arguments(self, grant, now):
        return dict(
            grant_id=grant.grant_id,
            context=self.context,
            idempotency_key=grant.binding.idempotency_key,
            action_name="credential.passkey.add",
            resource_id=grant.binding.resource_id,
            binding_root=self.binding_root,
            binding_key_id=self.binding_key_id,
            now=now,
        )


async def _old_canonical_consumers(factory, services, clock, keys, canonical, credential, private):
    service = canonical.service
    service.require_uow_factory(factory)
    proof_private = ec.derive_private_key(101, ec.SECP256R1())
    login_options = await service.create_passkey_options(PasskeyOptionsRequest())
    session = await service.verify_passkey_assertion(
        PasskeyAssertionRequest(
            assertion=_assertion(
                private_key=private,
                challenge=_canonical_options_challenge(login_options),
                user_handle=credential.user_handle,
                sign_count=1,
            ),
            proof_public_key_p256_jwk_b64=_proof_public_key_b64(proof_private),
        )
    )
    assert type(session) is LoopbackOrLanSessionView and session.access_mode == "loopback"
    verified_proof = await service.verify_once(_canonical_old_dpop(proof_private, session, clock))
    next_session = session.model_copy(update={"proof_nonce": verified_proof.next_nonce})
    pending_loopback_proof = _canonical_old_dpop(proof_private, next_session, clock)
    context = OwnerRequestContext(principal=verified_proof.principal, lan_origin_generation=None)
    async with owner_original(factory) as original:
        assert await service.require_current_in_uow(original, context, clock.now()) == context
        current = await original.webauthn_credentials.find_active_by_credential_id_hash_in_uow(
            credential.credential_id_sha256,
            now=clock.now(),
        )
        login_link = await original.run_sync(
            lambda tx: tuple(
                tx.exec_driver_sql(
                    "SELECT credential_id,credential_version FROM webauthn_session_authorities "
                    "WHERE admin_session_id=?",
                    (str(context.principal.admin_session_id),),
                ).one()
            )
        )
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert login_link == (str(current.id), current.credential_version)
    assert current.sign_count == 1 and current.revoked_at is None
    assert (
        context.principal.subject_id == OWNER_ID and context.principal.household_id == HOUSEHOLD_ID
    )

    # This separate subject-null challenge predates the successful old login and
    # remains open. Its real signed response is valid against the now-current key.
    pending_login = PasskeyAssertionRequest(
        assertion=_assertion(
            private_key=private,
            challenge=canonical.open_login.challenge_bytes,
            user_handle=current.user_handle,
            sign_count=2,
        ),
        proof_public_key_p256_jwk_b64=_proof_public_key_b64(proof_private),
    )
    assert canonical.open_login.subject_id is None and canonical.open_login.consumed_at is None
    assert service._require_challenge_integrity(canonical.open_login) is None
    service._require_login_binding(canonical.open_login, current)
    assertion = service._verify_assertion(
        pending_login.assertion,
        canonical.open_login.challenge_bytes,
        current,
    )
    assert assertion.user_verified and assertion.new_sign_count == 2
    assert assertion.credential_id == current.credential_id_bytes

    ceremony_id, registration_id = uuid4(), uuid4()
    binding = _canonical_add_binding(
        keys, context, ceremony_id=ceremony_id, credential_id=registration_id
    )
    registration_grant = await _canonical_local_passkey_grant(services, clock, binding)
    options = await service.create_passkey_registration_options(
        PasskeyRegistrationOptionsRequest(
            idempotency_key=binding.idempotency_key,
            step_up_grant_id=registration_grant.grant_id,
            capability="owner_admin",
            ceremony_id=ceremony_id,
        ),
        context,
    )
    registration_bytes = b"old pending owner registration"
    request = PasskeyRegistrationRequest(
        idempotency_key=binding.idempotency_key,
        step_up_grant_id=registration_grant.grant_id,
        attestation=_registration_attestation(
            private_key=ec.derive_private_key(103, ec.SECP256R1()),
            challenge=_canonical_options_challenge(options),
            credential_id=registration_bytes,
        ),
    )
    async with owner_original(factory) as original:
        registration = await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
            "registration",
            hashlib.sha256(_canonical_options_challenge(options)).digest(),
            now=clock.now(),
        )
        consumed = await services.authentication.require_consumed_context_in_uow(
            original,
            registration_grant.grant_id,
            binding,
        )
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert consumed.consumed_at == clock.now()
    assert service._require_challenge_integrity(registration) == binding
    assert (
        service._require_registration_binding(registration, binding, context, request)
        == registration_id
    )
    attestation = service._verifier.verify_registration(
        attestation=request.attestation,
        expected_challenge=registration.challenge_bytes,
        expected_user_handle=current.user_handle,
    )
    assert attestation.user_verified and attestation.credential_id == registration_bytes
    assert registration.subject_id == OWNER_ID and registration.consumed_at is None
    assert registration.admin_session_id == context.principal.admin_session_id

    grants = []
    for _ in range(2):
        grant_binding = _canonical_add_binding(
            keys, context, ceremony_id=uuid4(), credential_id=uuid4()
        )
        grants.append(await _canonical_local_passkey_grant(services, clock, grant_binding))
    result = OldCanonicalConsumers(
        context,
        current,
        pending_login,
        request,
        registration,
        registration_grant,
        grants[0],
        grants[1],
        keys.action_parameters.root_key,
        keys.action_parameters.key_id,
        utc_storage(clock.now()),
        pending_loopback_proof,
        _public_jwk(proof_private),
        verified_proof.next_nonce,
    )
    # Positive controls use the exact independent consumers, not a replacement
    # implementation. The unused grant's consume is deliberately rolled back.
    for grant, commit in ((result.unused_grant, False), (result.consumed_grant, True)):

        def control(tx, grant=grant):
            arguments = result.grant_arguments(grant, clock.now())
            checked = _require_credential_step_up_grant(tx, **arguments)
            assert checked.grant_id == grant.grant_id and checked.consumed_at is None
            _consume_credential_step_up_grant(tx, **arguments)
            assert tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.grant_id),),
            ).scalar_one() == utc_storage(clock.now())

        await _canonical_sql(factory, control, commit=commit)
    return result


@dataclass(frozen=True)
class OldChildMemoryConsumer:
    child_id: UUID
    consent_id: UUID
    memory: ApprovedMemory
    action: ValidatedActionProposal
    auth: AuthContext
    parameters: ActionParameterBindingVerifier
    created_at: str


async def _remaining_local_source(factory, actions, context):
    async with owner_original(factory) as original:
        result = await actions.sources.issue_in_uow(original, context, origin="local")
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    return result


async def _remaining_consume(factory, services, grant):
    async with owner_original(factory) as original:
        auth = await services.authentication.consume_in_uow(original, grant.grant_id, grant.binding)
        assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
        assert auth.assurance_source == "passkey" and auth.grant_id == grant.grant_id
        assert (
            await services.authentication.require_consumed_context_in_uow(
                original,
                grant.grant_id,
                grant.binding,
            )
            == auth
        )
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    return auth


def _old_child_write(tx, old, now):
    return _insert_memory_record(
        tx,
        old.memory,
        now_text=utc_storage(now),
        child_write_proof=_ChildMemoryWriteProof(
            transaction=tx,
            memory=old.memory,
            action=old.action,
            auth=old.auth,
            parameters=old.parameters,
        ),
    )


async def _old_child_memory_consumer(factory, services, actions, old_action, clock, keys):
    child_id, child_session = uuid4(), uuid4()
    child_context = ProposalContext(
        household_id=HOUSEHOLD_ID,
        subject_id=child_id,
        actor_subject_id=child_id,
        session_id=child_session,
        turn_id=uuid4(),
    )
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    label = crypto.seal_display_label(HOUSEHOLD_ID, child_id, 1, "Synthetic existing child")

    def existing_child(tx):
        now = utc_storage(clock.now())
        # The owner conversation is historical; keep its identity and speaker.
        # Release its unique active-household slot before the child's live row.
        owner_session_key = (str(old_action.context.session_id), str(HOUSEHOLD_ID))
        owner_session_before = dict(
            tx.exec_driver_sql(
                "SELECT * FROM sessions WHERE id=? AND household_id=?",
                owner_session_key,
            )
            .mappings()
            .one()
        )
        assert owner_session_before["device_id"] == str(old_action.draft.resource_id)
        assert owner_session_before["speaker_subject_id"] == str(OWNER_ID)
        assert owner_session_before["state"] == "active"
        assert owner_session_before["closed_at"] is None
        changed = tx.exec_driver_sql(
            "UPDATE sessions SET state='closed',last_activity_at=?,closed_at=? "
            "WHERE id=? AND household_id=? AND device_id=? "
            "AND state='active' AND speaker_subject_id=? AND closed_at IS NULL "
            "AND opened_at=? AND last_activity_at=?",
            (
                now,
                now,
                *owner_session_key,
                str(old_action.draft.resource_id),
                str(OWNER_ID),
                owner_session_before["opened_at"],
                owner_session_before["last_activity_at"],
            ),
        ).rowcount
        assert changed == 1
        owner_session_after = dict(
            tx.exec_driver_sql(
                "SELECT * FROM sessions WHERE id=? AND household_id=?",
                owner_session_key,
            )
            .mappings()
            .one()
        )
        assert owner_session_after == {
            **owner_session_before,
            "state": "closed",
            "last_activity_at": now,
            "closed_at": now,
        }
        tx.exec_driver_sql(
            "INSERT INTO subjects (id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,active,"
            "authority_generation,version,next_reenrollment_reminder_at,create"
            "d_at,updated_at,revoked_at) "
            "VALUES(?,?,?,1,'k2',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (str(child_id), str(HOUSEHOLD_ID), str(OWNER_ID), label, b"[]", now, now),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
            (
                str(child_session),
                str(HOUSEHOLD_ID),
                str(old_action.draft.resource_id),
                str(child_id),
                now,
                now,
            ),
        )

        active_sessions = (
            tx.exec_driver_sql(
                "SELECT * FROM sessions WHERE household_id=? AND closed_at IS NULL",
                (str(HOUSEHOLD_ID),),
            )
            .mappings()
            .all()
        )
        assert [dict(row) for row in active_sessions] == [
            {
                "id": str(child_session),
                "household_id": str(HOUSEHOLD_ID),
                "device_id": str(old_action.draft.resource_id),
                "state": "active",
                "speaker_subject_id": str(child_id),
                "opened_at": now,
                "last_activity_at": now,
                "closed_at": None,
            }
        ]

    await _canonical_sql(factory, existing_child, commit=True)

    # Produce real guardian consent with a real passkey grant and consumed AuthContext.
    binding = ActionBinding(
        household_id=HOUSEHOLD_ID,
        subject_id=OWNER_ID,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=uuid4(),
        session_id=old_action.context.session_id,
        action_name="consent.grant",
        resource_type="consent",
        resource_id=child_id,
        policy_version="phase1-v1",
        parameter_commitment=actions.parameters.commit_private("action.parameters", b"{}"),
    )
    command = GrantConsent(
        subject_id=child_id,
        actor_id=OWNER_ID,
        purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
        guardian_generation=1,
        action_binding=binding,
    )
    binding = binding.model_copy(
        update={
            "parameter_commitment": actions.parameters.commit_private(
                "action.parameters",
                canonical_mapping_bytes(consent_parameters(command)),
            )
        }
    )
    command = command.model_copy(update={"action_binding": binding})
    consent_grant = await _canonical_local_passkey_grant(services, clock, binding)
    consent = await services.mutations.grant_consent(command, consent_grant.grant_id)
    assert consent.granted and consent.actor_id == consent.guardian_id == OWNER_ID
    assert consent.subject_id == child_id and consent.guardian_generation == 1
    assert (
        await services.consents.require_current(
            child_id,
            ConsentPurpose.CHILD_DURABLE_MEMORY,
            clock.now(),
        )
        == consent
    )

    approval = ApprovalEvidenceCommitments(actions.parameters)
    evidence = ApprovalEvidenceRepository(commitments=approval)
    parameters = ActionParameterBindingVerifier(
        keys.action_parameters.root_key,
        key_id=keys.action_parameters.key_id,
    )
    proposals = LocalMemoryProposalService(
        factory,
        SqlMemoryRepository(factory, clock),
        clock,
        approval_evidence=evidence,
        approval_commitments=approval,
        authentication=services.authentication,
        direct_history=DirectMemoryApprovalHistory(evidence=evidence, commitments=approval),
        decision_parameter_verifier=parameters,
        child_memory_consents=services.consents,
        child_authority_commitments=MemoryChildAuthorityCommitments(actions.parameters),
    )
    source = await _remaining_local_source(factory, actions, child_context)
    content = PreferenceContent(category="play", key="blocks", value="blue", strength_micros=800000)
    proposal = MemoryProposalDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        operation="create",
        household_id=HOUSEHOLD_ID,
        subject_id=child_id,
        session_id=child_session,
        turn_id=child_context.turn_id,
        idempotency_key=uuid4(),
        content=content,
        audience=MemoryAudience.GUARDIAN_CHILD,
        target_memory_id=None,
        expected_version=None,
        sensitivity=Sensitivity.PERSONAL,
        confidence_micros=900000,
        reason="synthetic local pending child preference",
        claim_commitment=actions.parameters.commit_private(
            "memory.claim",
            canonical_mapping_bytes(content.model_dump(mode="json")),
        ),
        source_receipt_ids=(source,),
        expires_at=clock.now() + timedelta(seconds=120),
    )
    staged_memory = await proposals.stage(proposal, child_context)
    assert staged_memory.draft == proposal and staged_memory.status == "pending"
    captured = await _canonical_sql(
        factory,
        lambda tx: tx.exec_driver_sql(
            "SELECT commitment_json FROM memory_proposal_child_authorities WHERE proposal_id=?",
            (str(proposal.proposal_id),),
        ).scalar_one(),
    )
    result_id = uuid4()
    draft = MemoryActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        resource_type="memory",
        resource_id=proposal.proposal_id,
        parameters_commitment=proposal.claim_commitment,
        uncertainty_micros=0,
        expires_at=clock.now() + timedelta(seconds=120),
        idempotency_key=uuid4(),
        action_name="memory.approve",
        subject_id=child_id,
        proposal_id_ref=proposal.proposal_id,
        expected_version=1,
        decision="approve",
        child_decision_evidence=ChildMemoryDecisionEvidence(
            original_kind="preference",
            subject_authority_generation=1,
            guardian_id=OWNER_ID,
            guardian_generation=1,
            child_consent_receipt_id=consent.id,
            proposal_authority_commitment=Commitment.model_validate_json(captured),
            result_memory_id=result_id,
            target_valid_until=None,
        ),
    )
    draft = MemoryActionDraft.model_validate(
        {
            **draft.model_dump(mode="python"),
            "parameters_commitment": actions.parameters.commit_private(
                "action.parameters",
                canonical_mapping_bytes(
                    child_memory_decision_parameters(
                        draft=draft,
                        memory_proposal=proposal,
                        final_content=content,
                    )
                ),
            ),
        },
        strict=True,
    )
    action_context = ProposalContext(
        household_id=HOUSEHOLD_ID,
        subject_id=OWNER_ID,
        actor_subject_id=OWNER_ID,
        session_id=old_action.context.session_id,
        turn_id=uuid4(),
    )
    action_source = await _remaining_local_source(factory, actions, action_context)
    actions.provenance.attach_local(
        draft, action_context, source_receipt_id=action_source, origin="local"
    )
    staged_action = await actions.proposals.stage(draft, action_context)
    assert staged_action.validated.required_assurance == "passkey_verified"
    grant = await _canonical_local_passkey_grant(services, clock, staged_action.validated.binding)
    auth = await _remaining_consume(factory, services, grant)
    memory = ApprovedMemory(
        memory_id=result_id,
        household_id=HOUSEHOLD_ID,
        subject_id=child_id,
        content=content,
        audience=MemoryAudience.GUARDIAN_CHILD,
        sensitivity=Sensitivity.PERSONAL,
        approved_proposal_id=proposal.proposal_id,
        source_receipt_ids=(source,),
        valid_until=None,
    )
    old = OldChildMemoryConsumer(
        child_id,
        consent.id,
        memory,
        staged_action.validated,
        auth,
        parameters,
        utc_storage(clock.now()),
    )
    # Prove this exact lower-write input is accepted while authority is live.
    # Rollback prevents any durable record/history/outcome from this control.
    before = await _canonical_snapshot(factory)
    record = await _canonical_sql(factory, lambda tx: _old_child_write(tx, old, clock.now()))
    assert record.memory_id == result_id and record.subject_id == child_id
    assert await _canonical_snapshot(factory) == before
    return old


_PRESERVATION_LOCATORS = {
    "subjects": "id",
    "webauthn_credentials": "id",
    "auth_credentials": "id",
    "admin_sessions": "id",
    "loopback_session_proofs": "token_sha256",
    "lan_admin_sessions": "admin_session_id",
    "webauthn_challenges": "id",
    "authentication_challenges": "id",
    "authentication_grants": "id",
    "local_presence_receipts": "id",
    "prepared_mutations": "id",
    "action_proposals": "id",
}


@dataclass(frozen=True)
class PreservedRelationalRows:
    adult_id: UUID
    child_id: UUID
    # Exact fixture-authored locators; not the production retirement selector.
    locators: tuple[tuple[str, tuple[object, ...]], ...]


def _clone_relational_preservation_row(tx, table, source, **changes):
    assert table in _PRESERVATION_LOCATORS
    key = _PRESERVATION_LOCATORS[table]
    row = dict(
        tx.exec_driver_sql(
            f"SELECT * FROM {table} WHERE {key}=?",
            (source,),
        )
        .mappings()
        .one()
    )
    assert set(changes) <= row.keys()
    row.update(changes)
    # action_proposals includes a virtual conversation_session_id: preserve its
    # computed value in observations but never attempt to INSERT that column.
    columns = tuple(r[1] for r in tx.exec_driver_sql(f"PRAGMA table_xinfo({table})") if r[6] == 0)
    assert (
        tx.exec_driver_sql(
            f"INSERT INTO {table} ("
            + ",".join(columns)
            + ") VALUES ("
            + ",".join("?" for _ in columns)
            + ")",
            tuple(row[name] for name in columns),
        ).rowcount
        == 1
    )
    return row[key]


def _seed_unrelated_relational_rows(tx, old, local, canonical, prepared, principals):
    assert prepared.record.state == "open"
    locators = {table: [] for table in _PRESERVATION_LOCATORS}
    owner = str(OWNER_ID)
    adult, child = uuid4(), uuid4()
    old_grant = str(prepared.grant.grant_id)
    verified_challenge = tx.exec_driver_sql(
        "SELECT challenge_id FROM authentication_grants WHERE id=?",
        (old_grant,),
    ).scalar_one()

    def copy(table, source, **changes):
        locator = _clone_relational_preservation_row(tx, table, source, **changes)
        locators[table].append(locator)
        return locator

    for subject, profile, guardian, generation in (
        (adult, "adult", None, 0),
        (child, "k2", owner, 1),
    ):
        subject_id = str(subject)
        copy(
            "subjects",
            owner,
            id=subject_id,
            profile_class=profile,
            guardian_id=guardian,
            guardian_generation=generation,
        )
        credential_bytes = b"relational-only-credential:" + subject.bytes
        copy(
            "webauthn_credentials",
            str(old.id),
            id=str(uuid4()),
            subject_id=subject_id,
            credential_id_bytes=credential_bytes,
            credential_id_sha256=hashlib.sha256(credential_bytes).digest(),
        )
        local_id = copy(
            "auth_credentials", str(local.passkey_id), id=str(uuid4()), subject_id=subject_id
        )
        copy(
            "authentication_challenges",
            str(local.open_passkey.challenge_id),
            id=str(uuid4()),
            subject_id=subject_id,
            credential_id=local_id,
        )
        verified_id = copy(
            "authentication_challenges",
            verified_challenge,
            id=str(uuid4()),
            subject_id=subject_id,
            credential_id=local_id,
        )
        grant_id = copy(
            "authentication_grants",
            old_grant,
            id=str(uuid4()),
            subject_id=subject_id,
            challenge_id=verified_id,
        )
        loopback = copy(
            "admin_sessions",
            str(principals[0].admin_session_id),
            id=str(uuid4()),
            subject_id=subject_id,
            auth_grant_id=grant_id,
        )
        lan = copy(
            "admin_sessions",
            str(principals[2].admin_session_id),
            id=str(uuid4()),
            subject_id=subject_id,
            auth_grant_id=grant_id,
        )
        copy(
            "loopback_session_proofs",
            b"t" * 32,
            token_sha256=hashlib.sha256(b"relational-token:" + subject.bytes).digest(),
            admin_session_id=loopback,
        )
        copy("lan_admin_sessions", str(principals[2].admin_session_id), admin_session_id=lan)
        proposal_id = copy(
            "action_proposals",
            str(prepared.record.proposal_id),
            id=str(uuid4()),
            subject_id=subject_id,
            session_id=loopback,
            admin_session_id=loopback,
            idempotency_key=str(uuid4()),
            turn_id=str(uuid4()),
        )
        prepared_id = copy(
            "prepared_mutations",
            str(prepared.record.id),
            id=str(uuid4()),
            admin_session_id=loopback,
            proposal_id=proposal_id,
            idempotency_key=str(uuid4()),
        )
        challenge_bytes = hashlib.sha256(b"relational-challenge:" + subject.bytes).digest()
        copy(
            "webauthn_challenges",
            str(canonical.open_login.id),
            id=str(uuid4()),
            purpose="step_up",
            subject_id=subject_id,
            prepared_mutation_id=prepared_id,
            admin_session_id=loopback,
            idempotency_key=str(uuid4()),
            session_version=1,
            binding_json=b'{"schema_only":true}',
            binding_hmac_key_id="schema-only",
            binding_hmac=b"b" * 32,
            challenge_bytes=challenge_bytes,
            challenge_sha256=hashlib.sha256(challenge_bytes).digest(),
            public_key_options_json=canonical_mapping_bytes(
                {
                    "challenge": base64.urlsafe_b64encode(challenge_bytes)
                    .rstrip(b"=")
                    .decode("ascii"),
                }
            ),
        )
        copy(
            "local_presence_receipts",
            str(local.presence.receipt_id),
            id=str(uuid4()),
            subject_id=subject_id,
            nonce=hashlib.sha256(b"relational-presence:" + subject.bytes).digest(),
        )
    assert tx.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
    assert all(locators[table] for table in _PRESERVATION_LOCATORS)
    return adult, child, locators


async def _preservation_surfaces(
    factory, bootstrap, old, local, canonical, prepared, principals, retained_factors
):
    # Seed the unrelated relational controls first, through the real original.
    adult, child, locators = await _canonical_sql(
        factory,
        lambda tx: _seed_unrelated_relational_rows(
            tx,
            old,
            local,
            canonical,
            prepared,
            principals,
        ),
        commit=True,
    )
    locators["auth_credentials"].extend(str(value) for value in retained_factors)
    for number, capability in enumerate(("adult_self_consent", "profile_persona"), 131):
        credential_bytes = b"preserved-owner-nonadmin:" + capability.encode("ascii")
        record = replace(
            old,
            id=uuid4(),
            capability=capability,
            credential_id_bytes=credential_bytes,
            credential_id_sha256=hashlib.sha256(credential_bytes).digest(),
            public_key_cose=_cose_public(ec.derive_private_key(number, ec.SECP256R1())),
            user_handle=hashlib.sha256(f"{HOUSEHOLD_ID}:{OWNER_ID}:1:1".encode("ascii")).digest(),
        )
        async with owner_original(factory) as original:
            await original.webauthn_credentials.insert_in_uow(record)
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        locators["webauthn_credentials"].append(str(record.id))
        credential_id = await bootstrap.provision_credential(
            household_id=HOUSEHOLD_ID,
            subject_id=OWNER_ID,
            factor="passkey",
            capability=capability,
            secret="preserved nonadmin fixture passkey " + capability,
        )
        locators["auth_credentials"].append(str(credential_id))
    return PreservedRelationalRows(
        adult,
        child,
        tuple((table, tuple(values)) for table, values in sorted(locators.items())),
    )


def _preservation_rows_in_tx(tx, controls):
    result = []
    for table, locators in controls.locators:
        key = _PRESERVATION_LOCATORS[table]
        rows = tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                f"SELECT * FROM {table} WHERE {key} IN ("
                + ",".join("?" for _ in locators)
                + f") ORDER BY {key}",
                locators,
            ).fetchall()
        )
        assert len(rows) == len(locators)
        result.append((table, rows))
    return tuple(result)


@dataclass
class LockoutCase:
    factory: object
    clock: FakeClock
    authenticator: OwnerLockoutRecordAuthenticator
    services: object
    committer: OwnerLockoutReplacementCommitter
    run: OwnerLockoutRun
    private: object
    old_ids: tuple[UUID, ...]
    pin_id: UUID
    code_id: UUID
    unused_code_id: UUID
    legacy_principals: tuple[AdminSessionPrincipal, ...]
    old_local: OldLocalSurfaces
    old_canonical: OldCanonicalChallenges
    actions: ActionSurfaces
    old_action: OldActionSurface
    old_prepared: OldPreparedSurface | None
    counters: dict[str, int]
    canonical_consumers: OldCanonicalConsumers | None = None
    old_child_memory: OldChildMemoryConsumer | None = None
    preserved_rows: PreservedRelationalRows | None = None

    @property
    def run_id(self):
        return self.run.run_id

    @property
    def proof(self):
        payload = finish_proof_payload(
            self.run.finish_proof_scope(), int(self.clock.now().timestamp())
        )
        signature = self.private.sign(
            b"tuntun.owner-lockout.finish-proof.v1\x00" + payload, ec.ECDSA(hashes.SHA256())
        )
        r, s = decode_dss_signature(signature)
        return RecoveryRequestProof(payload, r.to_bytes(32, "big") + s.to_bytes(32, "big"))

    @property
    def factor_validation_calls(self):
        return self.counters["factors"]

    @property
    def replacement_insert_calls(self):
        return self.counters["replacement"]

    async def snapshot(self):
        return await _canonical_sql(self.factory, _snapshot_in_uow)

    async def canonical_counts(self):
        def read(tx):
            return (
                tx.exec_driver_sql(
                    "SELECT count(*) FROM webauthn_credentials WHERE id=?",
                    (self.run.reservation.reserved_credential_id,),
                ).scalar_one(),
                tx.exec_driver_sql(
                    "SELECT count(*) FROM owner_lockout_retirement_receipts WHERE run_id=?",
                    (str(self.run_id),),
                ).scalar_one(),
                tx.exec_driver_sql(
                    (
                        "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
                        "WHERE household_id=? AND owner_subject_id=?"
                    ),
                    (str(HOUSEHOLD_ID), str(OWNER_ID)),
                ).scalar_one(),
            )

        return await _canonical_sql(self.factory, read)


def _seed_lockout_owner(custody, now, keys):
    encrypted_label = ProfileCrypto(
        keys.profile.root_key, key_id=keys.profile.key_id
    ).seal_display_label(HOUSEHOLD_ID, OWNER_ID, 1, "Synthetic recovery owner")
    with owner_sync_connection(custody, commit=True) as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(HOUSEHOLD_ID), b"recovery-runtime-household", "Asia/Singapore", utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (
                str(OWNER_ID),
                str(HOUSEHOLD_ID),
                encrypted_label,
                b"[]",
                utc_storage(now),
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority"
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(HOUSEHOLD_ID), str(OWNER_ID), utc_storage(now)),
        )


@pytest_asyncio.fixture
async def lockout_case(issued_install, monkeypatch, request):
    path = issued_install.layout.database
    custody = new_owner_custody(path)
    custody["install"] = issued_install
    factory, primary = None, None
    try:
        _, _, intent = _prepare(issued_install)
        dispatch = _dispatch(issued_install)
        custody["dispatch"] = dispatch
        assert dispatch.exit_code == 0, dispatch.output
        if getattr(request, "param", "pending_action") in {
            "search_identity_inputs",
            "search_capture_inputs",
        }:
            acquire_owner_search_inputs(custody)
            if request.param == "search_capture_inputs":
                from tests.fixtures.owner_search_capture import register_owner_search_capture

                register_owner_search_capture(custody)
        engine = create_sqlcipher_engine(path, KEY)
        observe_owner_engine(custody, engine)
        clock, keys = FakeClock(NOW), task1_test_identity_keys()
        phase = getattr(request, "param", "pending_action")
        if phase in {
            "action_evidence",
            "guest_identity_base",
            "identity_base",
            "search_identity_inputs",
            "search_capture_inputs",
            "identity_services_only_inputs",
            "guest_identity_services_only_inputs",
            "snapshot_probe",
            "reservation_inputs",
            "overflow_canonical",
            "overflow_session",
            "factor_inputs",
            "factor_inputs_late",
        }:
            phase = "pending_action"
        assert phase in {
            "pending_action",
            "completed_action",
            "prepared_open",
            "prepared_pending",
            "prepared_completed",
            "canonical_consumers",
            "child_memory_consumer",
            "preservation",
        }
        if getattr(request, "param", "pending_action") not in {
            "guest_identity_base",
            "guest_identity_services_only_inputs",
        }:
            _seed_lockout_owner(custody, clock.now(), keys)
        if getattr(request, "param", "pending_action") in {
            "identity_services_only_inputs",
            "guest_identity_services_only_inputs",
        }:
            # Choose the sole factory's base construction before any accounting
            # facade, worker composition, or original allocation.
            factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
            assert custody["factory"] is factory and custody["factory_initialized"]
            assert custody["originals"] == [] and not factory._registration_closed
            assert "provider_calls" not in factory._repository_facades
            assert "owner_lockout" not in factory._repository_facades
            assert factory._commit_signals == {}
            scope_authority = ClosedEnrollmentAuthority(
                issued_install.layout, factory, execution_provenance="offline_fixture"
            )
            scope_authority.require_uow_factory(factory)
            require_owner_observation(custody)
            yield SimpleNamespace(
                phase=request.param,
                factory=factory,
                clock=clock,
                keys=keys,
                scope_authority=scope_authority,
                custody=custody,
            )
            return
        factory, guard = build_test_task1_accounting_factory(engine, clock, keys)
        assert custody["factory"] is factory and custody["factory_initialized"]
        if getattr(request, "param", "pending_action") == "action_evidence":
            assert custody["originals"] == []
            assert not factory._registration_closed
            before_facades = set(factory._repository_facades)
            authentication = build_sqlcipher_action_evidence_authentication(factory, clock, keys)
            evidence = build_sqlcipher_action_evidence_runtime(
                factory,
                clock,
                keys,
                authentication=authentication,
                budget_evidence=BudgetEvidenceService(
                    keys.receipt.root_key, keys.receipt.key_id, clock
                ),
            )
            authentication.require_uow_factory(factory)
            assert evidence.authentication is authentication
            assert set(factory._repository_facades) - before_facades == {
                "action_proposals",
                "action_receipts",
                "action_execution_claims",
            }
            assert "owner_lockout" not in factory._repository_facades
            assert "action_results" not in factory._repository_facades
            assert custody["originals"] == []
            assert not factory._registration_closed
            require_owner_observation(custody)
            yield SimpleNamespace(
                phase="action_evidence",
                evidence=evidence,
                authentication=authentication,
                keys=keys,
                clock=clock,
                factory=factory,
                custody=custody,
                household_id=HOUSEHOLD_ID,
                owner_subject_id=OWNER_ID,
                snapshot=lambda: _canonical_snapshot(factory),
            )
            return
        scope_authority = ClosedEnrollmentAuthority(
            issued_install.layout, factory, execution_provenance="offline_fixture"
        )
        assert not factory._registration_closed
        assert "owner_lockout" not in factory._repository_facades
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            owner_lockout_authority=scope_authority,
            budget_guard=guard,
        )
        services = identity.identity_services
        assert not factory._registration_closed
        assert "owner_lockout" in factory._repository_facades
        if getattr(request, "param", "pending_action") == "guest_identity_base":
            # Preserve empty identity tables for the existing guest-only tests.
            # Composition binds real authority but never enters family custody.
            assert custody["originals"] == []
            assert identity.uow_factory is factory
            assert identity.identity_services is services
            scope_authority.require_uow_factory(factory)
            services.authentication.require_uow_factory(factory)
            services.enrollment_mutations.mutation_scope.require_uow_factory(factory)
            require_owner_observation(custody)
            yield SimpleNamespace(
                phase="guest_identity_base",
                identity=identity,
                services=services,
                keys=keys,
                clock=clock,
                factory=factory,
                custody=custody,
                layout=issued_install.layout,
                snapshot=lambda: _canonical_snapshot(factory),
            )
            return
        if getattr(request, "param", "pending_action") in {
            "identity_base",
            "search_identity_inputs",
            "search_capture_inputs",
        }:
            # Select this explicit view before the first original. Reuse the
            # accepted issued-install owner lifetime and exact bound factory.
            assert custody["originals"] == []
            base_credential = replace(
                _credential(HOUSEHOLD_ID, OWNER_ID), id=uuid4(), created_at=clock.now()
            )
            async with owner_original(factory) as original:
                await original.webauthn_credentials.insert_in_uow(base_credential)
                counts = await original.run_sync(
                    lambda tx: tuple(
                        tx.exec_driver_sql(
                            "SELECT (SELECT count(*) FROM owner_lockout_runs),"
                            "(SELECT count(*) FROM owner_lockout_qualifications)"
                        ).one()
                    )
                )
                assert counts == (0, 0)
                await original.commit()
            assert original.transaction_outcome.state == "committed"
            assert original.transaction_outcome.exit_complete
            assert original.terminal_release_complete
            await InstallationOwnershipReconciler(
                issued_install.layout.database, factory
            ).reconcile()
            base_fence = require_installation_fenced(issued_install.layout.database)
            assert base_fence.reason == "enrolled"
            assert base_fence.first_operation_id == str(base_credential.id)
            scope_authority.require_uow_factory(factory)
            assert identity.identity_services is services
            require_owner_observation(custody)
            base = SimpleNamespace(
                phase="identity_base",
                identity=identity,
                services=services,
                keys=keys,
                clock=clock,
                budget_guard=guard,
                scope_authority=scope_authority,
                issued_install=issued_install,
                layout=issued_install.layout,
                factory=factory,
                custody=custody,
                household_id=HOUSEHOLD_ID,
                owner_subject_id=OWNER_ID,
                closed_enrollment_fence=base_fence,
                snapshot=lambda: _canonical_snapshot(factory),
            )
            if getattr(request, "param", "pending_action") in {
                "search_identity_inputs",
                "search_capture_inputs",
            }:
                base.phase = request.param
                base.search = bind_owner_search_inputs(custody, factory)
                if request.param == "search_capture_inputs":
                    from tests.fixtures.owner_search_capture import bind_owner_search_capture

                    base.search_capture = bind_owner_search_capture(custody, base)
            yield base
            return
        authenticator = OwnerLockoutRecordAuthenticator(
            PrivateCommitmentService(keys.action_parameters)
        )
        audit_chain = AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)
        actions = _compose_action_surfaces(factory, services, clock, keys, audit_chain)
        prepared_display = PreparedMutationDisplayCipher(
            keys.profile.root_key,
            source_key_id=keys.profile.key_id,
            household_id=HOUSEHOLD_ID,
        )
        old = replace(_credential(HOUSEHOLD_ID, OWNER_ID), id=uuid4(), created_at=clock.now())
        record_probe = getattr(request, "param", "pending_action")
        if record_probe == "overflow_canonical":
            old = replace(old, credential_version=MAX_GENERATION)
        old_private = None
        if phase == "canonical_consumers":
            old_private = ec.derive_private_key(89, ec.SECP256R1())
            old = replace(
                old,
                public_key_cose=_cose_public(old_private),
                user_handle=_user_handle(HOUSEHOLD_ID, OWNER_ID),
            )
        second_id = b"second synthetic canonical credential"
        second = replace(
            old,
            id=uuid4(),
            credential_id_bytes=second_id,
            credential_id_sha256=hashlib.sha256(second_id).digest(),
            rp_id="other.example",
            origin="https://other.example",
        )
        async with owner_original(factory) as original:
            await original.webauthn_credentials.insert_in_uow(old)
            await original.webauthn_credentials.insert_in_uow(second)
            legacy_principals = await _legacy_session_surfaces(original, clock)
            if record_probe == "overflow_session":
                changed = await original.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE admin_sessions SET session_version=? WHERE id=?",
                            (MAX_GENERATION, str(legacy_principals[1].admin_session_id)),
                        ).rowcount
                    )
                )
                assert changed == 1
            await original.commit()
        await InstallationOwnershipReconciler(issued_install.layout.database, factory).reconcile()
        fence = require_installation_fenced(issued_install.layout.database)
        assert fence.reason == "enrolled" and fence.first_operation_id == str(old.id)
        services = replace(
            services,
            recovery=RecoveryService(
                factory,
                clock,
                services.authentication,
                services.local_presence,
                services.recovery._audit,
                audit_root=keys.audit_payload.root_key,
                audit_key_id=keys.audit_payload.key_id,
                owner_lockout_authority=scope_authority,
            ),
        )
        bootstrap = LocalCredentialBootstrapService(services.authentication)
        credential_ids = []
        for factor, secret in (
            ("pin", PIN),
            ("recovery", RECOVERY_CODE),
            ("recovery", "unused synthetic recovery code 864209"),
        ):
            credential_ids.append(
                await bootstrap.provision_credential(
                    household_id=HOUSEHOLD_ID,
                    subject_id=OWNER_ID,
                    factor=factor,
                    capability="owner_admin",
                    secret=secret,
                )
            )
        pin_id, code_id, unused_code_id = credential_ids
        old_local = await _old_local_surfaces(factory, services, bootstrap, clock, keys)
        old_canonical = await _old_canonical_challenges(factory, services, clock, keys, old)
        old_action = await _old_action_surface(factory, services, actions, clock)
        if phase == "completed_action":
            receipt = await asyncio.wait_for(
                actions.coordinator.complete_post_commit(old_action.claim.claim_id), 10
            )
            async with owner_original(factory) as original:
                completed = await original.action_execution_claims.get_by_proposal(
                    old_action.proposal.proposal_id
                )
                assert completed.state == "succeeded" and completed.receipt_id == receipt.receipt_id
                await actions.coordinator.require_durable_acceptance_in_uow(
                    original,
                    proposal_id=old_action.proposal.proposal_id,
                    grant_id=old_action.grant.grant_id,
                    claim_id=completed.claim_id,
                    provider_name=completed.provider_name,
                    receipt=receipt,
                )
            old_action = replace(old_action, claim=completed, receipt=receipt)
        old_prepared = None
        prepared_phase = "prepared_open" if phase == "preservation" else phase
        if prepared_phase.startswith("prepared_"):
            old_prepared = await _old_prepared_surface(
                factory,
                services,
                actions,
                clock,
                keys,
                legacy_principals[0],
                old,
                prepared_phase,
                monkeypatch,
            )
        # Existing verified/consumed timestamps must differ from retirement time.
        # No sleep, real-time expiration or new normal-login claim is involved.
        canonical_consumers = None
        if phase == "canonical_consumers":
            assert old_private is not None
            canonical_consumers = await _canonical_await(
                factory,
                _old_canonical_consumers(
                    factory,
                    services,
                    clock,
                    keys,
                    old_canonical,
                    old,
                    old_private,
                ),
            )
        old_child_memory = None
        if phase == "child_memory_consumer":
            old_child_memory = await _canonical_await(
                factory,
                _old_child_memory_consumer(
                    factory,
                    services,
                    actions,
                    old_action,
                    clock,
                    keys,
                ),
            )
        preserved_rows = None
        if phase == "preservation":
            assert old_prepared is not None
            preserved_rows = await _canonical_await(
                factory,
                _preservation_surfaces(
                    factory,
                    bootstrap,
                    old,
                    old_local,
                    old_canonical,
                    old_prepared,
                    legacy_principals,
                    (pin_id, code_id, unused_code_id),
                ),
            )
        clock.advance(1)
        scope = scope_from_authenticated_installation(
            intent,
            enrollment_closure_id=str(old.id),
            household_id=str(HOUSEHOLD_ID),
            owner_subject_id=str(OWNER_ID),
            owner_generation=1,
            profile_version=1,
            subject_authority_generation=1,
            execution_provenance="offline_fixture",
        )
        if record_probe == "snapshot_probe":
            require_owner_observation(custody)
            yield SimpleNamespace(
                factory=factory,
                clock=clock,
                authenticator=authenticator,
                scope=scope,
                old_id=old.id,
            )
            return
        if record_probe == "reservation_inputs":
            from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty

            relying_party = WebAuthnRelyingParty(
                rp_id="localhost",
                origin="http://localhost:8787",
                rp_name="Tuntun",
            )
            recovery_key = ec.derive_private_key(73, ec.SECP256R1())

            def make_owner_login(qualify=False):
                from tuntun_core.services.auth.owner_lockout_login import (
                    OwnerLockoutLoginRecorder,
                )

                qualification = {}
                if qualify:
                    from tuntun_core.services.auth.owner_lockout_qualification import (
                        OwnerLockoutQualificationService,
                    )

                    qualification["owner_lockout_qualification"] = OwnerLockoutQualificationService(
                        factory,
                        scope_authority,
                        AsyncAuditLedger(audit_chain),
                        PrivateCommitmentService(keys.audit_payload),
                    )
                return ProductionOwnerPasskeyAuthService(
                    uow_factory=factory,
                    clock=clock,
                    relying_party=relying_party,
                    local_authentication=services.authentication,
                    binding_root=keys.action_parameters.root_key,
                    binding_key_id=keys.action_parameters.key_id,
                    owner_lockout_login=OwnerLockoutLoginRecorder(
                        factory, clock, scope_authority, authenticator
                    ),
                    **qualification,
                )

            require_owner_observation(custody)
            yield SimpleNamespace(
                make_owner_login=make_owner_login,
                factory=factory,
                clock=clock,
                authenticator=authenticator,
                scope=scope,
                scope_authority=scope_authority,
                relying_party=relying_party,
                recovery_private_key=recovery_key,
                recovery_public_jwk=_public_jwk(recovery_key),
                committer=OwnerLockoutReplacementCommitter(
                    factory,
                    clock,
                    scope_authority,
                    services.authentication,
                    OwnerLockoutFinishProofVerifier(),
                    AsyncAuditLedger(audit_chain),
                    PrivateCommitmentService(keys.audit_payload),
                ),
                services=services,
                actions=actions,
                prepared_display=prepared_display,
                old_canonical=old_canonical,
                old_id=old.id,
                binding_root=keys.action_parameters.root_key,
                binding_key_id=keys.action_parameters.key_id,
                snapshot=lambda: _canonical_snapshot(factory),
            )
            return
        private, public_private = (
            ec.derive_private_key(73, ec.SECP256R1()),
            ec.derive_private_key(79, ec.SECP256R1()),
        )
        jwk, public = _public_jwk(private), _cose_public(public_private)
        run_id, reserved, challenge_id, idempotency = uuid4(), uuid4(), uuid4(), uuid4()
        now, expires = clock.now(), clock.now() + timedelta(seconds=120)
        challenge_bytes = bytes(range(32))
        credential_bytes = b"replacement synthetic canonical credential"
        async with owner_original(factory) as original:
            snapshot = await original.owner_lockout.snapshot_prior_owner_authority_in_uow(
                scope, run_id=run_id, recovery_generation=1
            )
            reservation = OwnerLockoutReservationV1(
                **scope.model_dump(),
                schema_version="tuntun.owner-lockout.reservation.v1",
                run_id=str(run_id),
                idempotency_key=str(idempotency),
                recovery_generation_before=1,
                recovery_generation_after=2,
                browser_proof_public_key_p256_jwk_json=jwk.decode(),
                browser_proof_key_sha256=hashlib.sha256(jwk).hexdigest(),
                reserved_credential_id=str(reserved),
                registration_challenge_id=str(challenge_id),
                rp_id="localhost",
                origin="http://localhost:8787",
                capability="owner_admin",
                user_handle_b64=base64.b64encode(
                    hashlib.sha256(f"{HOUSEHOLD_ID}:{OWNER_ID}:1:1".encode()).digest()
                ).decode(),
                retirement_intent=RetirementIntent(
                    snapshot_run_id=str(run_id),
                    snapshot_commitment=authenticator.commitment(
                        "auth.owner-lockout.retirement-snapshot.v1", snapshot.canonical()
                    ),
                    counts=RetirementCounts.from_members(snapshot.members),
                ),
                created_at=utc_storage(now),
                expires_at=utc_storage(expires),
            )
            candidate = OwnerLockoutCandidateV1(
                schema_version="tuntun.owner-lockout.candidate.v1",
                run_id=str(run_id),
                reservation_commitment=authenticator.commitment(
                    "auth.owner-lockout.reservation.v1", reservation.canonical()
                ),
                credential_id_bytes_b64=base64.b64encode(credential_bytes).decode(),
                credential_id_sha256=hashlib.sha256(credential_bytes).hexdigest(),
                public_key_cose_b64=base64.b64encode(public).decode(),
                public_key_sha256=hashlib.sha256(public).hexdigest(),
                user_handle_b64=reservation.user_handle_b64,
                initial_sign_count=0,
                transports=("internal",),
                aaguid=str(UUID(int=0)),
                attestation_format="none",
                device_type="single_device",
                backed_up=False,
                rp_id=reservation.rp_id,
                origin=reservation.origin,
                capability="owner_admin",
                credential_version=1,
                registration_challenge_id=str(challenge_id),
                registration_challenge_sha256=hashlib.sha256(challenge_bytes).hexdigest(),
                attestation_request_commitment=authenticator.commitment(
                    "auth.owner-lockout.fixture-attestation.v1", public
                ),
                verified_at=utc_storage(now),
                expires_at=utc_storage(expires),
            )
            binding = ActionBinding(
                household_id=HOUSEHOLD_ID,
                subject_id=OWNER_ID,
                proposal_id=uuid4(),
                turn_id=uuid4(),
                session_id=uuid4(),
                idempotency_key=idempotency,
                action_name="credential.owner_lockout.replace",
                resource_type="credential",
                resource_id=reserved,
                parameter_commitment=authenticator.parameter_commitment(
                    replacement_parameters(reservation, candidate)
                ),
                policy_version="phase1-v1",
            )
            prepare = binding.model_copy(
                update={
                    "action_name": "credential.owner_lockout.prepare",
                    "parameter_commitment": authenticator.parameter_commitment(
                        reservation.canonical()
                    ),
                }
            )
            binding_key, binding_mac = services.authentication.binding_hmac_material(prepare)
            challenge = WebAuthnChallengeRecord(
                id=challenge_id,
                purpose="owner_recovery",
                challenge_bytes=challenge_bytes,
                challenge_sha256=hashlib.sha256(challenge_bytes).digest(),
                public_key_options_json=canonical_mapping_bytes(
                    {"challenge": base64.urlsafe_b64encode(challenge_bytes).rstrip(b"=").decode()}
                ),
                binding_json=canonical_bytes(prepare),
                binding_hmac_key_id=binding_key,
                binding_hmac=binding_mac,
                snapshot_hmac_key_id=binding_key,
                snapshot_hmac=bytes(32),
                household_id=HOUSEHOLD_ID,
                subject_id=OWNER_ID,
                credential_id=reserved,
                prepared_mutation_id=None,
                auth_grant_id=None,
                admin_session_id=None,
                idempotency_key=idempotency,
                access_mode="loopback",
                rp_id=reservation.rp_id,
                origin=reservation.origin,
                capability="owner_admin",
                owner_generation=1,
                profile_version=1,
                session_version=None,
                issued_at=now,
                expires_at=expires,
                consumed_at=None,
            )
            challenge = replace(
                challenge,
                snapshot_hmac=_challenge_snapshot_hmac(keys.action_parameters.root_key, challenge),
            )
            await original.webauthn_challenges.insert_in_uow(challenge)
            run = OwnerLockoutRun(
                reservation=reservation,
                candidate=candidate,
                binding=binding,
                factors=None,
                replacement=None,
                state="candidate_verified",
                revision=2,
                updated_at=utc_storage(now),
                closed_at=None,
                close_reason=None,
            )
            values = _sealed_run(run, authenticator)
            snapshot_values = {
                "run_id": str(run_id),
                "members_json": snapshot.canonical(),
                "member_count": len(snapshot.members),
            }
            snapshot_values["integrity_key_id"], snapshot_values["integrity_hmac"] = (
                authenticator.seal("auth.owner-lockout.retirement-snapshot.v1", snapshot_values)
            )
            await original.run_sync(lambda tx: _fixture_insert(tx, "owner_lockout_runs", values))
            await original.run_sync(
                lambda tx: _fixture_insert(
                    tx, "owner_lockout_retirement_snapshots", snapshot_values
                )
            )
            await original.commit()
        if record_probe == "factor_inputs_late":
            clock.advance(90)
        pin_challenge = await services.authentication.start(
            AuthenticationRequest(
                subject_id=OWNER_ID,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )
        pin_grant = await services.authentication.verify(
            AuthenticationResponse(
                challenge_id=pin_challenge.challenge_id,
                response=PIN,
                occurred_at=clock.now(),
            )
        )
        presence = await services.local_presence.issue(
            LocalConsoleObservation(
                interactive=True,
                remote=False,
                ssh_connection=False,
                os_user_confirmed=True,
                login_session_id="synthetic-lockout-console",
            ),
            binding,
        )
        if record_probe in {"factor_inputs", "factor_inputs_late"}:
            require_owner_observation(custody)
            yield SimpleNamespace(
                factory=factory,
                clock=clock,
                authenticator=authenticator,
                services=services,
                run=run,
                scope=scope,
                pin_id=pin_id,
                code_id=code_id,
                pin_grant=pin_grant,
                presence=presence,
                snapshot=lambda: _canonical_snapshot(factory),
            )
            return
        recovery = await _canonical_await(
            factory,
            services.recovery.consume(
                pin_grant.grant_id,
                RECOVERY_CODE,
                presence,
                binding,
                owner_lockout_run_id=run_id,
            ),
        )

        async def read_recorded_factors():
            async with owner_original(factory) as original:
                recorded = await original.owner_lockout.load_in_uow(run_id)
                assert recorded.state == "factors_consumed" and recorded.revision == 3
                assert recorded.reservation == run.reservation
                assert recorded.candidate == run.candidate
                assert recorded.binding == binding
                assert recorded.replacement is None
                assert recorded.factors is not None
                assert recorded.factors.pin_grant_id == str(pin_grant.grant_id)
                assert recorded.factors.pin_credential_id == str(pin_id)
                assert recorded.factors.presence_receipt_id == str(presence.receipt_id)
                assert recorded.factors.recovery_code_credential_id == str(code_id)
                assert recorded.factors.recovery_grant_id == str(recovery.grant_id)
                assert recorded.factors.consumed_at == utc_storage(recovery.issued_at)
                assert recorded.factors.recovery_grant_expires_at == utc_storage(
                    recovery.expires_at
                )
                # This existing reader authenticates the actual factor rows,
                # canonical challenge and both real recovery audit receipts.
                await original.owner_lockout.require_factors_and_challenge_in_uow(
                    recorded, now=clock.now()
                )
                await original.rollback()
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert outcome.exit_complete and original.terminal_release_complete
            return recorded

        run = await _canonical_await(factory, read_recorded_factors())
        committer = OwnerLockoutReplacementCommitter(
            factory,
            clock,
            scope_authority,
            services.authentication,
            OwnerLockoutFinishProofVerifier(),
            AsyncAuditLedger(audit_chain),
            PrivateCommitmentService(keys.audit_payload),
        )
        counters = {"factors": 0, "replacement": 0}
        pending = SqlOwnerLockoutRepository.require_factors_and_challenge_in_uow
        insert = SqlWebAuthnCredentialRepository.insert_in_uow

        async def count_pending(repository, *args, **kwargs):
            counters["factors"] += 1
            return await pending(repository, *args, **kwargs)

        async def count_insert(repository, record):
            if record.id == reserved:
                counters["replacement"] += 1
            return await insert(repository, record)

        monkeypatch.setattr(
            SqlOwnerLockoutRepository, "require_factors_and_challenge_in_uow", count_pending
        )
        monkeypatch.setattr(SqlWebAuthnCredentialRepository, "insert_in_uow", count_insert)
        require_owner_observation(custody)
        yield LockoutCase(
            factory,
            clock,
            authenticator,
            services,
            committer,
            run,
            private,
            (old.id, second.id),
            pin_id,
            code_id,
            unused_code_id,
            legacy_principals,
            old_local,
            old_canonical,
            actions,
            old_action,
            old_prepared,
            counters,
            canonical_consumers=canonical_consumers,
            old_child_memory=old_child_memory,
            preserved_rows=preserved_rows,
        )
    except BaseException as error:
        primary = error
        raise
    finally:
        await _close_fixture(custody, primary)
