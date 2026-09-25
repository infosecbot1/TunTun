# ROOT connected test assembly before import sorting / formatting

Mechanical top-level import consolidation only; subsequent explicit endpoint custody correction is separate.

## tests/owner_lockout_support.py

```python
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4
import pytest_asyncio
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_contracts.actions import ActionBinding, DiagnosticActionDraft
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import AdminSessionPrincipal, AssuranceLevel, AuthenticationChallenge, AuthenticationRequest, AuthenticationResponse, AuthGrant
from tuntun_core.adapters.sqlcipher.action_claim_repositories import action_claim_repository_facades
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.action_repositories import action_receipt_repository_facades, action_repository_facades
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
    SqlWebAuthnCredentialRepository, owner_auth_repository_facades,
)
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    SqlOwnerLockoutRepository, OwnerLockoutFactorVerifier,
)
from tuntun_core.adapters.sqlcipher.ownership_reconciliation import InstallationOwnershipReconciler
from tuntun_core.adapters.sqlcipher.memory_approval_locators import SqlMemoryApprovalLocatorService
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import OwnerApprovalTokenCipher
from tuntun_core.adapters.sqlcipher.prepared_display_crypto import PreparedMutationDisplayCipher
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.memory_action_mapper import MemoryDecisionActionMapper, OwnerActionMapper
from tuntun_core.api.mutations import MutationCoordinator
from tuntun_core.api.auth_dtos import PasskeyOptionsRequest
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_action_mapper import ProfileExportIntent, ProfileLifecycleActionMapper
from tuntun_core.bootstrap.container import build_task1_identity_container
from tuntun_core.bootstrap.owner_mutations import _HouseholdOwnerAuthority
from tuntun_core.bootstrap.action_memory import (
    ActionActorPseudonymService, ActionProposalAuditMapper,
    ActionReceiptCommitmentService, ProductionActionReceiptFactory, UuidFactory,
)
from tuntun_core.deploy.owner_lockout_scope import ClosedEnrollmentAuthority
from tuntun_core.deploy.ownership_store import require_installation_fenced
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.actions.approval_evidence import ApprovalEvidenceCommitments
from tuntun_core.services.actions.approval_history import AcceptedActionApprovalHistory
from tuntun_core.services.actions.claim_audit import ActionClaimAuditMapper
from tuntun_core.services.actions.claims import ActionExecutionClaimAuthenticator, ActionExecutionClaimAuthorityService
from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
from tuntun_core.services.actions.executor import ActionExecutor, ActionMutationCoordinator, PreparedExternalExecution
from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier, ActionResourceScopeBuilder
from tuntun_core.services.actions.policy_requests import ActionPolicyRequestFactory
from tuntun_core.services.actions.proposals import ActionProposalService
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
from tuntun_core.services.actions.receipt_audit import ActionReceiptAuditMapper
from tuntun_core.services.actions.receipts import ActionReceiptAuthenticator, ActionReceiptValidator
from tuntun_core.services.actions.source_receipts import AuditActionSourceReceiptService
from tuntun_core.services.actions.validator import ActionValidator
from tuntun_core.services.auth.local import LocalCredentialBootstrapService
from tuntun_core.services.auth.local_presence import LocalConsoleObservation, LocalPresenceKeychainAuthority, LocalPresenceReceipt
from tuntun_core.services.auth.owner_lockout import OwnerLockoutReplacementCommitter
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_proof import (
    OwnerLockoutFinishProofVerifier, RecoveryRequestProof, finish_proof_payload,
)
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRecordAuthenticator, OwnerLockoutReservationV1, OwnerLockoutCandidateV1,
    OwnerLockoutFactorEvidenceV1, OwnerLockoutRun, RetirementCounts, RetirementIntent,
    replacement_parameters, run_columns, parse_run_columns, scope_from_authenticated_installation,
)
from tuntun_core.services.auth.owner_passkeys import (
    ProductionOwnerPasskeyAuthService, _challenge_snapshot_hmac,
    _insert_webauthn_session_authority,
)
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.auth.persistence import WebAuthnChallengeRecord
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
from tuntun_testing.fake_clock import FakeClock
from tests.identity_support import build_test_task1_accounting_factory, task1_test_identity_keys
from tests.integration.deploy.test_installation_ownership_lifecycle import (
    KEY, NOW, _prepare, _dispatch, issued_install,
)
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.integration.storage.test_owner_recovery_runtime import (
    HOUSEHOLD_ID, OWNER_ID, PIN, RECOVERY_CODE, binding as ordinary_binding,
)
from tests.integration.storage.test_webauthn_persistence import _credential
from tests.fixtures.owner_lockout_custody import (
    OWNER_LOCKOUT_CUSTODY, close_owner_custody, close_owner_original, new_owner_custody,
    observe_owner_engine, owner_cleanup_note, owner_custody_for, owner_original,
    owner_sync_connection,
    require_owner_observation, require_owner_originals_released,
)
from tuntun_core.api.auth_dtos import (
    LoopbackOrLanSessionView, PasskeyAssertionRequest, PasskeyOptionsRequest,
    PasskeyRegistrationOptionsRequest, PasskeyRegistrationRequest,
)
from tuntun_core.api.owner_auth import LoopbackProofRequest, OwnerRequestContext
from tuntun_core.services.auth.owner_passkeys import (
    ProductionOwnerPasskeyAuthService, _challenge_snapshot_hmac,
    _consume_credential_step_up_grant, _insert_webauthn_session_authority,
    _require_credential_step_up_grant,
)
from tuntun_core.services.auth.persistence import (
    WebAuthnChallengeRecord, WebAuthnCredentialRecord,
)
from tests.integration.storage.test_production_owner_passkeys import (
    _assertion, _proof_public_key_b64, _registration_attestation, _user_handle,
)
from tuntun_contracts.actions import ChildMemoryDecisionEvidence, MemoryActionDraft, ValidatedActionProposal
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.memory import (
    ApprovedMemory, MemoryAudience, MemoryProposalDraft, PreferenceContent,
)
from tuntun_contracts.policy import AuthContext
from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryProposalService
from tuntun_core.adapters.sqlcipher.memory_repository import (
    SqlMemoryRepository, _ChildMemoryWriteProof, _insert_memory_record,
)
from tuntun_core.domain.profile import ConsentPurpose, GrantConsent
from tuntun_core.services.actions.parameter_binding import (
    ActionParameterBindingVerifier, child_memory_decision_parameters, consent_parameters,
)
from tuntun_core.services.memory.child_authority import MemoryChildAuthorityCommitments
from tuntun_core.services.memory.direct_approval_history import DirectMemoryApprovalHistory
from tests.fixtures.owner_lockout_custody import owner_original
from types import SimpleNamespace
from tuntun_core.services.auth.owner_lockout_records import MAX_GENERATION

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
        owner_cleanup_note(primary, f"owner_lockout_worker_cleanup_unresolved:{type(cleanup).__name__}")


def _cleanup_note(primary, message):
    owner_cleanup_note(primary, message)


async def _close_fixture(custody, primary):
    pending = [worker for factory, worker in _FIXTURE_WORKERS
               if factory is custody["factory"]]
    if pending:
        custody["errors"].append(RuntimeError("owner_lockout_fixture_workers_still_retained"))
    await close_owner_custody(custody, primary)


def _public_jwk(private) -> bytes:
    numbers = private.public_key().public_numbers()
    def coordinate(value):
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode("ascii")
    return canonical_mapping_bytes({"kty": "EC", "crv": "P-256",
                                    "x": coordinate(numbers.x), "y": coordinate(numbers.y)})


def _cose_public(private) -> bytes:
    numbers = private.public_key().public_numbers()
    # Canonical five-field COSE EC2/ES256/P-256 public key, no private scalar.
    return (b"\xa5\x01\x02\x03\x26\x20\x01\x21\x58\x20"
            + numbers.x.to_bytes(32, "big") + b"\x22\x58\x20" + numbers.y.to_bytes(32, "big"))


def _sealed_run(run, authenticator):
    values = run_columns(run)
    values["integrity_key_id"], values["integrity_hmac"] = authenticator.seal("auth.owner-lockout.run.v1", values)
    assert parse_run_columns(values, authenticator) == run
    return values


def _fixture_insert(tx, table, values):
    assert table in {"owner_lockout_runs", "owner_lockout_retirement_snapshots"}
    columns = tuple(sorted(values))
    assert tx.exec_driver_sql(
        f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
        tuple(values[name] for name in columns),
    ).rowcount == 1


def _fixture_factor_update(tx, values):
    columns = tuple(sorted(name for name in values if name != "id"))
    assert tx.exec_driver_sql(
        "UPDATE owner_lockout_runs SET " + ",".join(f"{name}=?" for name in columns)
        + " WHERE id=? AND state='candidate_verified' AND revision=2",
        tuple(values[name] for name in columns) + (values["id"],),
    ).rowcount == 1


def _factor_projection(tx, pin_id, code_id, recovery_id):
    pin = tx.exec_driver_sql("SELECT credential_id FROM authentication_challenges WHERE id=(SELECT challenge_id FROM authentication_grants WHERE id=?)", (str(pin_id),)).scalar_one()
    code_version = tx.exec_driver_sql("SELECT version FROM auth_credentials WHERE id=?", (str(code_id),)).scalar_one()
    pin_version = tx.exec_driver_sql("SELECT version FROM auth_credentials WHERE id=?", (pin,)).scalar_one()
    recovery_challenge = tx.exec_driver_sql("SELECT challenge_id FROM authentication_grants WHERE id=?", (str(recovery_id),)).scalar_one()
    events = []
    for action, correlation in (("auth.recovery.code_consumed", code_id), ("auth.recovery.grant_issued", recovery_id)):
        events.append(tx.exec_driver_sql(
            "SELECT json_extract(canonical_body_json,'$.event_id') FROM audit_receipts "
            "WHERE json_extract(canonical_body_json,'$.action_code')=? "
            "AND json_extract(canonical_body_json,'$.correlation_id')=?",
            (action, str(correlation)),
        ).scalar_one())
    return pin, pin_version, code_version, recovery_challenge, tuple(events)


async def _legacy_session_surfaces(original, clock):
    now = clock.now()
    principals = tuple(AdminSessionPrincipal(
        admin_session_id=uuid4(), household_id=HOUSEHOLD_ID, subject_id=OWNER_ID,
        owner_generation=generation, profile_version=1, session_version=1, access_mode=mode,
        authenticated_at=now, idle_expires_at=now + timedelta(minutes=15),
        absolute_expires_at=now + timedelta(hours=8),
    ) for mode, generation in (("loopback", 1), ("loopback", 7), ("lan_https", 1)))
    for principal in principals:
        await original.admin_sessions.insert_in_uow(principal, None)
    # Synthetic SQL commissioning/history only; no LAN listener, certificate,
    # discovery, browser, installed configuration or network claim is involved.
    def seed(tx):
        timestamp = utc_storage(now)
        tx.exec_driver_sql(
            "INSERT INTO lan_origin_commissioning(singleton_id,generation,state,canonical_json,commissioning_sha256,committed_at,last_verified_at,last_failure_code) "
            "VALUES(1,1,'enabled','{}',?,?,?,NULL)", ("d" * 64, timestamp, timestamp),
        )
        tx.exec_driver_sql(
            "INSERT INTO loopback_session_proofs(token_sha256,admin_session_id,proof_public_key_p256_jwk_json,current_nonce_sha256,issued_at,nonce_issued_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,NULL)",
            (b"t" * 32, str(principals[0].admin_session_id), _public_jwk(ec.derive_private_key(83, ec.SECP256R1())), b"n" * 32, timestamp, timestamp),
        )
    await original.run_sync(seed)
    await original.lan_admin_sessions.create_in_uow(principals[2].admin_session_id, origin_generation=1, created_at=now)
    assert await original.admin_sessions.require_principal_in_uow(principals[0], now) == principals[0]
    assert (await original.lan_admin_sessions.require_current_in_uow(principals[2].admin_session_id, origin_generation=1, now=now)).revoked_at is None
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
        household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, factor="passkey",
        capability="owner_admin", secret="synthetic legacy passkey 0123456789 abcdefghijklmnopqrstuvwxyz",
    )
    challenges = []
    for assurance in (AssuranceLevel.PIN_VERIFIED, AssuranceLevel.PASSKEY_VERIFIED,
                      AssuranceLevel.PIN_VERIFIED, AssuranceLevel.PIN_VERIFIED):
        challenges.append(await services.authentication.start(AuthenticationRequest(
            subject_id=OWNER_ID, binding=ordinary_binding(keys), requested_assurance=assurance,
        )))
    grants = []
    for challenge in challenges[2:]:
        grants.append(await services.authentication.verify(AuthenticationResponse(
            challenge_id=challenge.challenge_id, response=PIN, occurred_at=clock.now(),
        )))
    async with owner_original(factory) as original:
        context = await services.authentication.consume_in_uow(original, grants[1].grant_id, grants[1].binding)
        assert context.consumed_at == clock.now()
        await original.commit()
    presence = await services.local_presence.issue(LocalConsoleObservation(
        interactive=True, remote=False, ssh_connection=False, os_user_confirmed=True,
        login_session_id="synthetic-old-lockout-console",
    ), ordinary_binding(keys))
    assert await services.local_presence.verify(presence, presence.binding) == presence
    return OldLocalSurfaces(passkey_id, challenges[0], challenges[1], grants[0], grants[1], presence, utc_storage(clock.now()))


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
        async with self.factory() as original:
            claim = await original.action_execution_claims.get_by_proposal(proposal.draft.proposal_id)
            assert claim is not None and claim.state == "sent"
            assert claim.grant_id == auth.grant_id and claim.provider_name == self.provider_name
            assert await original.action_receipts.get_optional_by_proposal(claim.proposal_id) is None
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
        chain_key_id=keys.audit_chain.key_id, chain_root=keys.audit_chain.root_key,
        payload_key_id=keys.audit_payload.key_id, payload_root=keys.audit_payload.root_key,
        clock=clock,
    )
    provenance = ActionProposalProvenance(keys.audit_payload.root_key, key_id=keys.audit_payload.key_id)
    bindings = ActionBindingVerifier()
    audit_parameters = PrivateCommitmentService(keys.audit_payload)
    proposals = ActionProposalService(
        approval_evidence=approval_evidence,
        approval_commitments=approval,
        validator=ActionValidator(ActionRegistry.default(), ActionResourceScopeBuilder(), clock),
        provenance=provenance, source_evidence=ActionSourceEvidenceService(_NoProviderSource(), sources),
        crypto=ActionProposalCrypto(keys.action_parameters.root_key, source_key_id=keys.action_parameters.key_id),
        binding_verifier=bindings, uow_factory=factory, audit=AsyncAuditLedger(audit_chain),
        audit_mapper=ActionProposalAuditMapper(
            UuidFactory(), ActionActorPseudonymService(audit_parameters),
            ActionReceiptCommitmentService(audit_parameters),
        ), clock=clock,
    )
    factory.register_repository_facades(action_repository_facades())
    factory.register_repository_facades(action_receipt_repository_facades(
        ActionReceiptAuthenticator(keys.receipt.root_key, key_id=keys.receipt.key_id),
    ))
    factory.register_repository_facades(action_claim_repository_facades(
        ActionExecutionClaimAuthenticator(keys.receipt.root_key, key_id=keys.receipt.key_id),
        ActionExecutionClaimAuthorityService(
            proposals=proposals, authentication=services.authentication,
            binding_verifier=bindings, receipt_validator=ActionReceiptValidator(),
        ),
    ))
    endpoint = _SyntheticActionEndpoint(factory, clock)
    providers = ActionProviderRegistry()
    providers.register_external(endpoint, replay_policy="deny")
    ids = UuidFactory()
    pseudonyms = ActionActorPseudonymService(audit_parameters)
    audit_commitments = ActionReceiptCommitmentService(audit_parameters)
    coordinator = ActionMutationCoordinator(
        history=AcceptedActionApprovalHistory(evidence=approval_evidence, commitments=approval),
        proposals=proposals, authentication=services.authentication,
        executor=ActionExecutor(
            policy=services.policy,
            policy_requests=ActionPolicyRequestFactory(ActionRegistry.default(), bindings),
            providers=providers, receipt_validator=ActionReceiptValidator(), clock=clock,
        ),
        receipt_audits=ActionReceiptAuditMapper(ids, pseudonyms, audit_commitments),
        claim_audits=ActionClaimAuditMapper(ids, pseudonyms, audit_commitments),
        audit=AsyncAuditLedger(audit_chain), mutation_scope=AtomicMutationScope(factory),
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
    context = ProposalContext(household_id=HOUSEHOLD_ID, subject_id=OWNER_ID,
        actor_subject_id=OWNER_ID, session_id=session_id, turn_id=uuid4())
    draft = DiagnosticActionDraft(
        proposal_id=uuid4(), schema_version="1.0", action_name="reachy.gesture_test",
        resource_type="reachy", resource_id=device_id,
        parameters_commitment=actions.parameters.commit_private("action.parameters",
            canonical_mapping_bytes({"registered_asset_id": "synthetic-lockout-wave-v1"})),
        uncertainty_micros=0, expires_at=clock.now() + timedelta(minutes=5),
        idempotency_key=uuid4(), registered_asset_id="synthetic-lockout-wave-v1",
    )
    def seed_session(tx):
        timestamp = utc_storage(clock.now())
        tx.exec_driver_sql(
            "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES(?,?,'reachy-mini',?,?,?,0,?,NULL)",
            (str(device_id), str(HOUSEHOLD_ID), f"synthetic-lockout-{device_id}", b"p" * 32,
             "synthetic-lockout-device-v1", timestamp),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,opened_at,last_activity_at,closed_at) "
            "VALUES(?,?,?,'active',?,?,?,NULL)",
            (str(session_id), str(HOUSEHOLD_ID), str(device_id), str(OWNER_ID), timestamp, timestamp),
        )
    async with owner_original(factory) as original:
        await original.run_sync(seed_session)
        source_id = await actions.sources.issue_in_uow(original, context, origin="local")
        await original.commit()
    actions.provenance.attach_local(draft, context, source_receipt_id=source_id, origin="local")
    proposal = await actions.proposals.stage(draft, context)
    challenge = await services.authentication.start(AuthenticationRequest(
        subject_id=OWNER_ID, binding=proposal.validated.binding,
        requested_assurance=AssuranceLevel.CONFIRMED,
    ))
    grant = await services.authentication.verify(AuthenticationResponse(
        challenge_id=challenge.challenge_id, response="CONFIRM", occurred_at=clock.now(),
    ))
    async with owner_original(factory) as original:
        prepared = await actions.coordinator.execute_in_uow(original, proposal.proposal_id, grant.grant_id)
        assert type(prepared) is PreparedExternalExecution and prepared.claim_created
        claim = await original.action_execution_claims.get_by_proposal(proposal.proposal_id)
        assert claim is not None and claim.state == "pending"
        assert claim.claim_id == prepared.claim_id and claim.grant_id == grant.grant_id
        consumed = await services.authentication.require_consumed_context_in_uow(original, grant.grant_id, grant.binding)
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
        uow_factory=factory, clock=clock,
        relying_party=WebAuthnRelyingParty(credential.rp_id, credential.origin, "Synthetic lockout"),
        local_authentication=services.authentication,
        binding_root=keys.action_parameters.root_key, binding_key_id=keys.action_parameters.key_id,
    )
    records = []
    for terminal in (False, True):
        options = await asyncio.wait_for(service.create_passkey_options(PasskeyOptionsRequest()), 10)
        decoded = json.loads(base64.b64decode(options.public_key_options_json_b64, validate=True))
        encoded = decoded["challenge"]
        challenge = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        digest = hashlib.sha256(challenge).digest()
        async with owner_original(factory) as original:
            record = await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "login", digest, now=clock.now(),
            )
            assert record.subject_id is None and record.capability == "owner_admin"
            assert record.household_id == HOUSEHOLD_ID and record.consumed_at is None
            assert service._require_challenge_integrity(record) is None
            if terminal:
                # Genuine canonical consumption for a HISTORY control only.
                # No assertion, session issuance or login qualification is claimed.
                record = await original.webauthn_challenges.consume_by_challenge_hash_in_uow(
                    "login", digest, now=clock.now(),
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


async def _old_prepared_surface(factory, services, actions, clock, keys, principal, credential, phase, monkeypatch):
    # Explicit synthetic canonical login HISTORY, not an assertion ceremony,
    # login producer, DPoP proof or recovery qualification. The actual current-
    # session consumer below still joins this admitted credential and version.
    profile_crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    label = "Synthetic lockout owner"
    encrypted_label = profile_crypto.seal_display_label(HOUSEHOLD_ID, OWNER_ID, 1, label)
    async with owner_original(factory) as original:
        await original.run_sync(lambda tx: _insert_webauthn_session_authority(
            tx, principal=principal, credential=credential, now=clock.now(),
        ))
        changed = await original.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=? AND household_id=? AND version=1",
            (encrypted_label, str(OWNER_ID), str(HOUSEHOLD_ID)),
        ).rowcount)
        assert changed == 1
        await original.commit()
    authority_service = ProductionOwnerPasskeyAuthService(
        uow_factory=factory, clock=clock,
        relying_party=WebAuthnRelyingParty(credential.rp_id, credential.origin, "Synthetic lockout"),
        local_authentication=services.authentication,
        binding_root=keys.action_parameters.root_key, binding_key_id=keys.action_parameters.key_id,
    )
    authority = _HouseholdOwnerAuthority(HOUSEHOLD_ID, authority_service)
    context = OwnerRequestContext(principal=principal, lan_origin_generation=None)
    async with owner_original(factory) as original:
        assert await authority_service.require_current_in_uow(original, context, clock.now()) == context
    profiles = ProfileLifecycleActionMapper(
        authority=authority, profile_crypto=profile_crypto, commitments=actions.parameters,
        provenance=actions.provenance, sources=actions.sources, clock=clock, ids=UuidFactory(),
    )
    # Compose the real closed dispatcher. Its unused memory branch is also a
    # real deny-by-authority implementation, never an allow-all test stub.
    locators = SqlMemoryApprovalLocatorService(
        factory=factory, authority=authority, consents=services.consents,
        commitments=actions.parameters,
        approval_tokens=OwnerApprovalTokenCipher(keys.action_parameters.root_key,
            source_key_id=keys.action_parameters.key_id, household_id=HOUSEHOLD_ID),
        clock=clock,
    )
    mapper = OwnerActionMapper(profiles=profiles, memory=MemoryDecisionActionMapper(
        locators=locators, commitments=actions.parameters, provenance=actions.provenance,
        sources=actions.sources, clock=clock, ids=UuidFactory(),
    ))
    coordinator = MutationCoordinator(
        proposals=actions.proposals,
        prepared_display=PreparedMutationDisplayCipher(keys.profile.root_key,
            source_key_id=keys.profile.key_id, household_id=HOUSEHOLD_ID),
        mapper=mapper, authority=authority, clock=clock, ids=UuidFactory(),
        uow_factory=AtomicMutationScope(factory), actions=actions.coordinator,
    )
    intent, idempotency = ProfileExportIntent(profile_id=OWNER_ID, exact_label=label), uuid4()
    prepared = await asyncio.wait_for(coordinator.prepare(context, intent, idempotency), 10)
    assert prepared.display_text == f"Export {label}. Exported copies cannot be remotely revoked."
    assert await asyncio.wait_for(coordinator.prepare(context, intent, idempotency), 10) == prepared
    challenge = await services.authentication.start(AuthenticationRequest(
        subject_id=OWNER_ID, binding=prepared.binding,
        requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
    ))
    grant = await services.authentication.verify(AuthenticationResponse(
        challenge_id=challenge.challenge_id,
        response="synthetic legacy passkey 0123456789 abcdefghijklmnopqrstuvwxyz", occurred_at=clock.now(),
    ))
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
                await asyncio.wait_for(coordinator.execute(context, intent, idempotency, grant.grant_id), 10)
            except RuntimeError as error:
                assert error is primary
            else:
                raise AssertionError("expected exact post-commit interruption")
        async with owner_original(factory) as original:
            pending = await original.prepared_mutations.lock_for_execution_by_scope(
                principal.admin_session_id, idempotency, now=clock.now(),
            )
            claim = await original.action_execution_claims.get_by_proposal(prepared.proposal.draft.proposal_id)
            assert pending.state == "external_pending" and pending.receipt_id is None
            assert claim.state == "pending" and claim.claim_id == pending.claim_id
            assert claim.grant_id == grant.grant_id and pending.grant_id == grant.grant_id
        if phase == "prepared_completed":
            # Complete through the actual claim/receipt pipeline, but deliberately
            # leave owner metadata external_pending. No export/archive is created:
            # this tests the coordinator against a no-I/O synthetic endpoint only.
            receipt = await asyncio.wait_for(actions.coordinator.complete_post_commit(claim.claim_id), 10)
            async with owner_original(factory) as original:
                await actions.coordinator.require_durable_acceptance_in_uow(
                    original, proposal_id=prepared.proposal.draft.proposal_id, grant_id=grant.grant_id,
                    claim_id=claim.claim_id, provider_name=claim.provider_name, receipt=receipt,
                )
    async with owner_original(factory) as original:
        record = await original.prepared_mutations.lock_for_execution_by_scope(
            principal.admin_session_id, idempotency, now=clock.now(),
        )
        assert record.state == ("open" if phase == "prepared_open" else "external_pending")
        assert record.authority_retired_at is None and record.receipt_id is None
        staged = await actions.proposals.reload_validated_in_uow(original, record.proposal_id)
        assert staged.origin == "admin" and staged.validated.binding.session_id == principal.admin_session_id
    return OldPreparedSurface(coordinator, authority_service, context, intent, idempotency, prepared, record, grant, receipt)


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
    payload = canonical_mapping_bytes({
        "ath": _canonical_b64url(hashlib.sha256(session.loopback_token.encode("ascii")).digest()),
        "body_sha256": _canonical_b64url(hashlib.sha256(body).digest()),
        "htm": "GET", "htu": url, "iat": int(clock.now().timestamp()),
        "jti": str(uuid4()), "nonce": session.proof_nonce, "v": 1,
    })
    signature = private.sign(payload, ec.ECDSA(hashes.SHA256()))
    return LoopbackProofRequest(
        token=session.loopback_token,
        proof=f"tuntun-dpop-v1.{_canonical_b64url(payload)}.{_canonical_b64url(signature)}",
        method="GET", canonical_url=url, body=body,
    )


def _canonical_add_binding(keys, context, *, ceremony_id, credential_id):
    return ActionBinding(
        household_id=HOUSEHOLD_ID, subject_id=OWNER_ID,
        proposal_id=uuid4(), turn_id=uuid4(), idempotency_key=uuid4(),
        session_id=context.principal.admin_session_id,
        action_name="credential.passkey.add", resource_type="credential",
        resource_id=credential_id, policy_version="phase1-owner-admin",
        parameter_commitment=PrivateCommitmentService(keys.action_parameters).commit_private(
            "action.parameters", canonical_mapping_bytes({
                "capability": "owner_admin", "ceremony_id": str(ceremony_id),
                "credential_id": str(credential_id),
            }),
        ),
    )


async def _canonical_local_passkey_grant(services, clock, binding):
    challenge = await services.authentication.start(AuthenticationRequest(
        subject_id=OWNER_ID, binding=binding,
        requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
    ))
    grant = await services.authentication.verify(AuthenticationResponse(
        challenge_id=challenge.challenge_id,
        response="synthetic legacy passkey 0123456789 abcdefghijklmnopqrstuvwxyz",
        occurred_at=clock.now(),
    ))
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
            grant_id=grant.grant_id, context=self.context,
            idempotency_key=grant.binding.idempotency_key,
            action_name="credential.passkey.add", resource_id=grant.binding.resource_id,
            binding_root=self.binding_root, binding_key_id=self.binding_key_id, now=now,
        )


async def _old_canonical_consumers(factory, services, clock, keys, canonical, credential, private):
    service = canonical.service
    service.require_uow_factory(factory)
    proof_private = ec.derive_private_key(101, ec.SECP256R1())
    login_options = await service.create_passkey_options(PasskeyOptionsRequest())
    session = await service.verify_passkey_assertion(PasskeyAssertionRequest(
        assertion=_assertion(
            private_key=private, challenge=_canonical_options_challenge(login_options),
            user_handle=credential.user_handle, sign_count=1,
        ),
        proof_public_key_p256_jwk_b64=_proof_public_key_b64(proof_private),
    ))
    assert type(session) is LoopbackOrLanSessionView and session.access_mode == "loopback"
    verified_proof = await service.verify_once(_canonical_old_dpop(proof_private, session, clock))
    next_session = session.model_copy(update={"proof_nonce": verified_proof.next_nonce})
    pending_loopback_proof = _canonical_old_dpop(proof_private, next_session, clock)
    context = OwnerRequestContext(principal=verified_proof.principal, lan_origin_generation=None)
    async with owner_original(factory) as original:
        assert await service.require_current_in_uow(original, context, clock.now()) == context
        current = await original.webauthn_credentials.find_active_by_credential_id_hash_in_uow(
            credential.credential_id_sha256, now=clock.now(),
        )
        login_link = await original.run_sync(lambda tx: tuple(tx.exec_driver_sql(
            "SELECT credential_id,credential_version FROM webauthn_session_authorities "
            "WHERE admin_session_id=?", (str(context.principal.admin_session_id),),
        ).one()))
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert login_link == (str(current.id), current.credential_version)
    assert current.sign_count == 1 and current.revoked_at is None
    assert context.principal.subject_id == OWNER_ID and context.principal.household_id == HOUSEHOLD_ID

    # This separate subject-null challenge predates the successful old login and
    # remains open. Its real signed response is valid against the now-current key.
    pending_login = PasskeyAssertionRequest(
        assertion=_assertion(
            private_key=private, challenge=canonical.open_login.challenge_bytes,
            user_handle=current.user_handle, sign_count=2,
        ),
        proof_public_key_p256_jwk_b64=_proof_public_key_b64(proof_private),
    )
    assert canonical.open_login.subject_id is None and canonical.open_login.consumed_at is None
    assert service._require_challenge_integrity(canonical.open_login) is None
    service._require_login_binding(canonical.open_login, current)
    assertion = service._verify_assertion(
        pending_login.assertion, canonical.open_login.challenge_bytes, current,
    )
    assert assertion.user_verified and assertion.new_sign_count == 2
    assert assertion.credential_id == current.credential_id_bytes

    ceremony_id, registration_id = uuid4(), uuid4()
    binding = _canonical_add_binding(keys, context, ceremony_id=ceremony_id, credential_id=registration_id)
    registration_grant = await _canonical_local_passkey_grant(services, clock, binding)
    options = await service.create_passkey_registration_options(PasskeyRegistrationOptionsRequest(
        idempotency_key=binding.idempotency_key, step_up_grant_id=registration_grant.grant_id,
        capability="owner_admin", ceremony_id=ceremony_id,
    ), context)
    registration_bytes = b"old pending owner registration"
    request = PasskeyRegistrationRequest(
        idempotency_key=binding.idempotency_key, step_up_grant_id=registration_grant.grant_id,
        attestation=_registration_attestation(
            private_key=ec.derive_private_key(103, ec.SECP256R1()),
            challenge=_canonical_options_challenge(options), credential_id=registration_bytes,
        ),
    )
    async with owner_original(factory) as original:
        registration = await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
            "registration", hashlib.sha256(_canonical_options_challenge(options)).digest(), now=clock.now(),
        )
        consumed = await services.authentication.require_consumed_context_in_uow(
            original, registration_grant.grant_id, binding,
        )
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert consumed.consumed_at == clock.now()
    assert service._require_challenge_integrity(registration) == binding
    assert service._require_registration_binding(registration, binding, context, request) == registration_id
    attestation = service._verifier.verify_registration(
        attestation=request.attestation, expected_challenge=registration.challenge_bytes,
        expected_user_handle=current.user_handle,
    )
    assert attestation.user_verified and attestation.credential_id == registration_bytes
    assert registration.subject_id == OWNER_ID and registration.consumed_at is None
    assert registration.admin_session_id == context.principal.admin_session_id

    grants = []
    for _ in range(2):
        grant_binding = _canonical_add_binding(keys, context, ceremony_id=uuid4(), credential_id=uuid4())
        grants.append(await _canonical_local_passkey_grant(services, clock, grant_binding))
    result = OldCanonicalConsumers(
        context, current, pending_login, request, registration, registration_grant,
        grants[0], grants[1], keys.action_parameters.root_key, keys.action_parameters.key_id,
        utc_storage(clock.now()),
        pending_loopback_proof, _public_jwk(proof_private), verified_proof.next_nonce,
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
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant.grant_id),),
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
        assert await services.authentication.require_consumed_context_in_uow(
            original, grant.grant_id, grant.binding,
        ) == auth
        await original.commit()
    assert original.transaction_outcome.state == "committed"
    return auth


def _old_child_write(tx, old, now):
    return _insert_memory_record(
        tx, old.memory, now_text=utc_storage(now),
        child_write_proof=_ChildMemoryWriteProof(
            transaction=tx, memory=old.memory, action=old.action,
            auth=old.auth, parameters=old.parameters,
        ),
    )


async def _old_child_memory_consumer(factory, services, actions, old_action, clock, keys):
    child_id, child_session = uuid4(), uuid4()
    child_context = ProposalContext(
        household_id=HOUSEHOLD_ID, subject_id=child_id, actor_subject_id=child_id,
        session_id=child_session, turn_id=uuid4(),
    )
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    label = crypto.seal_display_label(HOUSEHOLD_ID, child_id, 1, "Synthetic existing child")

    def existing_child(tx):
        now = utc_storage(clock.now())
        tx.exec_driver_sql(
            "INSERT INTO subjects (id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,active,"
            "authority_generation,version,next_reenrollment_reminder_at,created_at,updated_at,revoked_at) "
            "VALUES(?,?,?,1,'k2',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (str(child_id), str(HOUSEHOLD_ID), str(OWNER_ID), label, b"[]", now, now),
        )
        tx.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
            (str(child_session), str(HOUSEHOLD_ID), str(old_action.draft.resource_id),
             str(child_id), now, now),
        )
    await _canonical_sql(factory, existing_child, commit=True)

    # Produce real guardian consent with a real passkey grant and consumed AuthContext.
    binding = ActionBinding(
        household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, proposal_id=uuid4(),
        turn_id=uuid4(), idempotency_key=uuid4(), session_id=old_action.context.session_id,
        action_name="consent.grant", resource_type="consent", resource_id=child_id,
        policy_version="phase1-v1",
        parameter_commitment=actions.parameters.commit_private("action.parameters", b"{}"),
    )
    command = GrantConsent(
        subject_id=child_id, actor_id=OWNER_ID, purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
        guardian_generation=1, action_binding=binding,
    )
    binding = binding.model_copy(update={"parameter_commitment": actions.parameters.commit_private(
        "action.parameters", canonical_mapping_bytes(consent_parameters(command)),
    )})
    command = command.model_copy(update={"action_binding": binding})
    consent_grant = await _canonical_local_passkey_grant(services, clock, binding)
    consent = await services.mutations.grant_consent(command, consent_grant.grant_id)
    assert consent.granted and consent.actor_id == consent.guardian_id == OWNER_ID
    assert consent.subject_id == child_id and consent.guardian_generation == 1
    assert await services.consents.require_current(
        child_id, ConsentPurpose.CHILD_DURABLE_MEMORY, clock.now(),
    ) == consent

    approval = ApprovalEvidenceCommitments(actions.parameters)
    evidence = ApprovalEvidenceRepository(commitments=approval)
    parameters = ActionParameterBindingVerifier(
        keys.action_parameters.root_key, key_id=keys.action_parameters.key_id,
    )
    proposals = LocalMemoryProposalService(
        factory, SqlMemoryRepository(factory, clock), clock,
        approval_evidence=evidence, approval_commitments=approval,
        authentication=services.authentication,
        direct_history=DirectMemoryApprovalHistory(evidence=evidence, commitments=approval),
        decision_parameter_verifier=parameters, child_memory_consents=services.consents,
        child_authority_commitments=MemoryChildAuthorityCommitments(actions.parameters),
    )
    source = await _remaining_local_source(factory, actions, child_context)
    content = PreferenceContent(category="play", key="blocks", value="blue", strength_micros=800000)
    proposal = MemoryProposalDraft(
        proposal_id=uuid4(), schema_version="1.0", operation="create",
        household_id=HOUSEHOLD_ID, subject_id=child_id, session_id=child_session,
        turn_id=child_context.turn_id, idempotency_key=uuid4(), content=content,
        audience=MemoryAudience.GUARDIAN_CHILD, target_memory_id=None, expected_version=None,
        sensitivity=Sensitivity.PERSONAL, confidence_micros=900000,
        reason="synthetic local pending child preference",
        claim_commitment=actions.parameters.commit_private(
            "memory.claim", canonical_mapping_bytes(content.model_dump(mode="json")),
        ),
        source_receipt_ids=(source,), expires_at=clock.now() + timedelta(seconds=120),
    )
    staged_memory = await proposals.stage(proposal, child_context)
    assert staged_memory.draft == proposal and staged_memory.status == "pending"
    captured = await _canonical_sql(factory, lambda tx: tx.exec_driver_sql(
        "SELECT commitment_json FROM memory_proposal_child_authorities WHERE proposal_id=?",
        (str(proposal.proposal_id),),
    ).scalar_one())
    result_id = uuid4()
    draft = MemoryActionDraft(
        proposal_id=uuid4(), schema_version="1.0", resource_type="memory",
        resource_id=proposal.proposal_id, parameters_commitment=proposal.claim_commitment,
        uncertainty_micros=0, expires_at=clock.now() + timedelta(seconds=120),
        idempotency_key=uuid4(), action_name="memory.approve", subject_id=child_id,
        proposal_id_ref=proposal.proposal_id, expected_version=1, decision="approve",
        child_decision_evidence=ChildMemoryDecisionEvidence(
            original_kind="preference", subject_authority_generation=1,
            guardian_id=OWNER_ID, guardian_generation=1, child_consent_receipt_id=consent.id,
            proposal_authority_commitment=Commitment.model_validate_json(captured),
            result_memory_id=result_id, target_valid_until=None,
        ),
    )
    draft = MemoryActionDraft.model_validate({
        **draft.model_dump(mode="python"),
        "parameters_commitment": actions.parameters.commit_private(
            "action.parameters", canonical_mapping_bytes(child_memory_decision_parameters(
                draft=draft, memory_proposal=proposal, final_content=content,
            )),
        ),
    }, strict=True)
    action_context = ProposalContext(
        household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, actor_subject_id=OWNER_ID,
        session_id=old_action.context.session_id, turn_id=uuid4(),
    )
    action_source = await _remaining_local_source(factory, actions, action_context)
    actions.provenance.attach_local(draft, action_context, source_receipt_id=action_source, origin="local")
    staged_action = await actions.proposals.stage(draft, action_context)
    assert staged_action.validated.required_assurance == "passkey_verified"
    grant = await _canonical_local_passkey_grant(services, clock, staged_action.validated.binding)
    auth = await _remaining_consume(factory, services, grant)
    memory = ApprovedMemory(
        memory_id=result_id, household_id=HOUSEHOLD_ID, subject_id=child_id,
        content=content, audience=MemoryAudience.GUARDIAN_CHILD, sensitivity=Sensitivity.PERSONAL,
        approved_proposal_id=proposal.proposal_id, source_receipt_ids=(source,), valid_until=None,
    )
    old = OldChildMemoryConsumer(
        child_id, consent.id, memory, staged_action.validated, auth, parameters, utc_storage(clock.now()),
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
    row = dict(tx.exec_driver_sql(
        f"SELECT * FROM {table} WHERE {key}=?", (source,),
    ).mappings().one())
    assert set(changes) <= row.keys()
    row.update(changes)
    # action_proposals includes a virtual conversation_session_id: preserve its
    # computed value in observations but never attempt to INSERT that column.
    columns = tuple(r[1] for r in tx.exec_driver_sql(f"PRAGMA table_xinfo({table})") if r[6] == 0)
    assert tx.exec_driver_sql(
        f"INSERT INTO {table} (" + ",".join(columns) + ") VALUES ("
        + ",".join("?" for _ in columns) + ")", tuple(row[name] for name in columns),
    ).rowcount == 1
    return row[key]


def _seed_unrelated_relational_rows(tx, old, local, canonical, prepared, principals):
    assert prepared.record.state == "open"
    locators = {table: [] for table in _PRESERVATION_LOCATORS}
    owner = str(OWNER_ID)
    adult, child = uuid4(), uuid4()
    old_grant = str(prepared.grant.grant_id)
    verified_challenge = tx.exec_driver_sql(
        "SELECT challenge_id FROM authentication_grants WHERE id=?", (old_grant,),
    ).scalar_one()

    def copy(table, source, **changes):
        locator = _clone_relational_preservation_row(tx, table, source, **changes)
        locators[table].append(locator)
        return locator

    for subject, profile, guardian, generation in (
        (adult, "adult", None, 0), (child, "k2", owner, 1),
    ):
        subject_id = str(subject)
        copy("subjects", owner, id=subject_id, profile_class=profile,
             guardian_id=guardian, guardian_generation=generation)
        credential_bytes = b"relational-only-credential:" + subject.bytes
        copy("webauthn_credentials", str(old.id), id=str(uuid4()), subject_id=subject_id,
             credential_id_bytes=credential_bytes,
             credential_id_sha256=hashlib.sha256(credential_bytes).digest())
        local_id = copy("auth_credentials", str(local.passkey_id), id=str(uuid4()), subject_id=subject_id)
        copy("authentication_challenges", str(local.open_passkey.challenge_id),
             id=str(uuid4()), subject_id=subject_id, credential_id=local_id)
        verified_id = copy("authentication_challenges", verified_challenge,
                           id=str(uuid4()), subject_id=subject_id, credential_id=local_id)
        grant_id = copy("authentication_grants", old_grant,
                        id=str(uuid4()), subject_id=subject_id, challenge_id=verified_id)
        loopback = copy("admin_sessions", str(principals[0].admin_session_id),
                        id=str(uuid4()), subject_id=subject_id, auth_grant_id=grant_id)
        lan = copy("admin_sessions", str(principals[2].admin_session_id),
                   id=str(uuid4()), subject_id=subject_id, auth_grant_id=grant_id)
        copy("loopback_session_proofs", b"t" * 32,
             token_sha256=hashlib.sha256(b"relational-token:" + subject.bytes).digest(),
             admin_session_id=loopback)
        copy("lan_admin_sessions", str(principals[2].admin_session_id), admin_session_id=lan)
        proposal_id = copy("action_proposals", str(prepared.record.proposal_id),
                           id=str(uuid4()), subject_id=subject_id, session_id=loopback,
                           admin_session_id=loopback, idempotency_key=str(uuid4()), turn_id=str(uuid4()))
        prepared_id = copy("prepared_mutations", str(prepared.record.id),
                           id=str(uuid4()), admin_session_id=loopback,
                           proposal_id=proposal_id, idempotency_key=str(uuid4()))
        challenge_bytes = hashlib.sha256(b"relational-challenge:" + subject.bytes).digest()
        copy("webauthn_challenges", str(canonical.open_login.id),
             id=str(uuid4()), purpose="step_up", subject_id=subject_id,
             prepared_mutation_id=prepared_id, admin_session_id=loopback,
             idempotency_key=str(uuid4()), session_version=1,
             binding_json=b'{"schema_only":true}', binding_hmac_key_id="schema-only",
             binding_hmac=b"b" * 32, challenge_bytes=challenge_bytes,
             challenge_sha256=hashlib.sha256(challenge_bytes).digest(),
             public_key_options_json=canonical_mapping_bytes({
                 "challenge": base64.urlsafe_b64encode(challenge_bytes).rstrip(b"=").decode("ascii"),
             }))
        copy("local_presence_receipts", str(local.presence.receipt_id),
             id=str(uuid4()), subject_id=subject_id,
             nonce=hashlib.sha256(b"relational-presence:" + subject.bytes).digest())
    assert tx.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
    assert all(locators[table] for table in _PRESERVATION_LOCATORS)
    return adult, child, locators


async def _preservation_surfaces(factory, bootstrap, old, local, canonical, prepared, principals, retained_factors):
    # Seed the unrelated relational controls first, through the real original.
    adult, child, locators = await _canonical_sql(
        factory, lambda tx: _seed_unrelated_relational_rows(
            tx, old, local, canonical, prepared, principals,
        ), commit=True,
    )
    locators["auth_credentials"].extend(str(value) for value in retained_factors)
    for number, capability in enumerate(("adult_self_consent", "profile_persona"), 131):
        credential_bytes = b"preserved-owner-nonadmin:" + capability.encode("ascii")
        record = replace(
            old, id=uuid4(), capability=capability, credential_id_bytes=credential_bytes,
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
            household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, factor="passkey",
            capability=capability, secret="preserved nonadmin fixture passkey " + capability,
        )
        locators["auth_credentials"].append(str(credential_id))
    return PreservedRelationalRows(
        adult, child, tuple((table, tuple(values)) for table, values in sorted(locators.items())),
    )


def _preservation_rows_in_tx(tx, controls):
    result = []
    for table, locators in controls.locators:
        key = _PRESERVATION_LOCATORS[table]
        rows = tuple(tuple(row) for row in tx.exec_driver_sql(
            f"SELECT * FROM {table} WHERE {key} IN (" + ",".join("?" for _ in locators)
            + f") ORDER BY {key}", locators,
        ).fetchall())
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
        payload = finish_proof_payload(self.run.finish_proof_scope(), int(self.clock.now().timestamp()))
        signature = self.private.sign(b"tuntun.owner-lockout.finish-proof.v1\x00" + payload, ec.ECDSA(hashes.SHA256()))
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
                tx.exec_driver_sql("SELECT count(*) FROM webauthn_credentials WHERE id=?", (self.run.reservation.reserved_credential_id,)).scalar_one(),
                tx.exec_driver_sql("SELECT count(*) FROM owner_lockout_retirement_receipts WHERE run_id=?", (str(self.run_id),)).scalar_one(),
                tx.exec_driver_sql("SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs WHERE household_id=? AND owner_subject_id=?", (str(HOUSEHOLD_ID), str(OWNER_ID))).scalar_one(),
            )
        return await _canonical_sql(self.factory, read)


def _seed_lockout_owner(custody, now):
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
            (str(OWNER_ID), str(HOUSEHOLD_ID), b"recovery-runtime-owner", b"[]",
             utc_storage(now), utc_storage(now)),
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
        engine = create_sqlcipher_engine(path, KEY)
        observe_owner_engine(custody, engine)
        clock, keys = FakeClock(NOW), task1_test_identity_keys()
        phase = getattr(request, "param", "pending_action")
        if phase in {"snapshot_probe", "overflow_canonical", "overflow_session"}:
            phase = "pending_action"
        assert phase in {
            "pending_action", "completed_action", "prepared_open", "prepared_pending",
            "prepared_completed", "canonical_consumers", "child_memory_consumer", "preservation",
        }
        _seed_lockout_owner(custody, clock.now())
        factory, guard = build_test_task1_accounting_factory(engine, clock, keys)
        assert custody["factory"] is factory and custody["factory_initialized"]
        services = build_task1_identity_container(factory, clock, keys, budget_guard=guard).identity_services
        authenticator = OwnerLockoutRecordAuthenticator(PrivateCommitmentService(keys.action_parameters))
        audit_chain = AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)
        actions = _compose_action_surfaces(factory, services, clock, keys, audit_chain)
        factors = OwnerLockoutFactorVerifier(
            services.authentication,
            LocalPresenceKeychainAuthority(keys.receipt.root_key, key_id=keys.receipt.key_id),
            audit_chain, audit_root=keys.audit_payload.root_key, audit_key_id=keys.audit_payload.key_id,
        )
        factors.require_uow_factory(factory)
        facade = owner_auth_repository_facades(
            owner_lockout_authenticator=authenticator,
            owner_lockout_challenges=OwnerLockoutChallengeVerifier(
                binding_root=keys.action_parameters.root_key, binding_key_id=keys.action_parameters.key_id,
            ), owner_lockout_factors=factors,
        )["owner_lockout"]
        factory.register_repository_facades({"owner_lockout": facade})
        old = replace(_credential(HOUSEHOLD_ID, OWNER_ID), id=uuid4(), created_at=clock.now())
        record_probe = getattr(request, "param", "pending_action")
        if record_probe == "overflow_canonical":
            old = replace(old, credential_version=MAX_GENERATION)
        old_private = None
        if phase == "canonical_consumers":
            old_private = ec.derive_private_key(89, ec.SECP256R1())
            old = replace(old, public_key_cose=_cose_public(old_private),
                          user_handle=_user_handle(HOUSEHOLD_ID, OWNER_ID))
        second_id = b"second synthetic canonical credential"
        second = replace(old, id=uuid4(), credential_id_bytes=second_id,
                         credential_id_sha256=hashlib.sha256(second_id).digest(), rp_id="other.example",
                         origin="https://other.example")
        async with owner_original(factory) as original:
            await original.webauthn_credentials.insert_in_uow(old)
            await original.webauthn_credentials.insert_in_uow(second)
            legacy_principals = await _legacy_session_surfaces(original, clock)
            if record_probe == "overflow_session":
                changed = await original.run_sync(lambda tx: tx.exec_driver_sql(
                    "UPDATE admin_sessions SET session_version=? WHERE id=?",
                    (MAX_GENERATION, str(legacy_principals[1].admin_session_id)),
                ).rowcount)
                assert changed == 1
            await original.commit()
        await InstallationOwnershipReconciler(issued_install.layout.database, factory).reconcile()
        fence = require_installation_fenced(issued_install.layout.database)
        assert fence.reason == "enrolled" and fence.first_operation_id == str(old.id)
        bootstrap = LocalCredentialBootstrapService(services.authentication)
        credential_ids = []
        for factor, secret in (("pin", PIN), ("recovery", RECOVERY_CODE), ("recovery", "unused synthetic recovery code 864209")):
            credential_ids.append(await bootstrap.provision_credential(
                household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, factor=factor, capability="owner_admin", secret=secret,
            ))
        pin_id, code_id, unused_code_id = credential_ids
        old_local = await _old_local_surfaces(factory, services, bootstrap, clock, keys)
        old_canonical = await _old_canonical_challenges(factory, services, clock, keys, old)
        old_action = await _old_action_surface(factory, services, actions, clock)
        if phase == "completed_action":
            receipt = await asyncio.wait_for(actions.coordinator.complete_post_commit(old_action.claim.claim_id), 10)
            async with owner_original(factory) as original:
                completed = await original.action_execution_claims.get_by_proposal(old_action.proposal.proposal_id)
                assert completed.state == "succeeded" and completed.receipt_id == receipt.receipt_id
                await actions.coordinator.require_durable_acceptance_in_uow(
                    original, proposal_id=old_action.proposal.proposal_id, grant_id=old_action.grant.grant_id,
                    claim_id=completed.claim_id, provider_name=completed.provider_name, receipt=receipt,
                )
            old_action = replace(old_action, claim=completed, receipt=receipt)
        old_prepared = None
        prepared_phase = "prepared_open" if phase == "preservation" else phase
        if prepared_phase.startswith("prepared_"):
            old_prepared = await _old_prepared_surface(
                factory, services, actions, clock, keys, legacy_principals[0], old,
                prepared_phase, monkeypatch,
            )
        # Existing verified/consumed timestamps must differ from retirement time.
        # No sleep, real-time expiration or new normal-login claim is involved.
        canonical_consumers = None
        if phase == "canonical_consumers":
            assert old_private is not None
            canonical_consumers = await _canonical_await(factory, _old_canonical_consumers(
                factory, services, clock, keys, old_canonical, old, old_private,
            ))
        old_child_memory = None
        if phase == "child_memory_consumer":
            old_child_memory = await _canonical_await(factory, _old_child_memory_consumer(
                factory, services, actions, old_action, clock, keys,
            ))
        preserved_rows = None
        if phase == "preservation":
            assert old_prepared is not None
            preserved_rows = await _canonical_await(factory, _preservation_surfaces(
                factory, bootstrap, old, old_local, old_canonical,
                old_prepared, legacy_principals, (pin_id, code_id, unused_code_id),
            ))
        clock.advance(1)
        scope = scope_from_authenticated_installation(
            intent, enrollment_closure_id=str(old.id), household_id=str(HOUSEHOLD_ID), owner_subject_id=str(OWNER_ID),
            owner_generation=1, profile_version=1, subject_authority_generation=1, execution_provenance="offline_fixture",
        )
        if record_probe == "snapshot_probe":
            require_owner_observation(custody)
            yield SimpleNamespace(
                factory=factory, clock=clock, authenticator=authenticator,
                scope=scope, old_id=old.id,
            )
            return
        private, public_private = ec.derive_private_key(73, ec.SECP256R1()), ec.derive_private_key(79, ec.SECP256R1())
        jwk, public = _public_jwk(private), _cose_public(public_private)
        run_id, reserved, challenge_id, idempotency = uuid4(), uuid4(), uuid4(), uuid4()
        now, expires = clock.now(), clock.now() + timedelta(seconds=120)
        challenge_bytes = bytes(range(32))
        credential_bytes = b"replacement synthetic canonical credential"
        async with owner_original(factory) as original:
            snapshot = await original.owner_lockout.snapshot_prior_owner_authority_in_uow(scope, run_id=run_id, recovery_generation=1)
            reservation = OwnerLockoutReservationV1(
                **scope.model_dump(), schema_version="tuntun.owner-lockout.reservation.v1", run_id=str(run_id),
                idempotency_key=str(idempotency), recovery_generation_before=1, recovery_generation_after=2,
                browser_proof_public_key_p256_jwk_json=jwk.decode(), browser_proof_key_sha256=hashlib.sha256(jwk).hexdigest(),
                reserved_credential_id=str(reserved), registration_challenge_id=str(challenge_id),
                rp_id="localhost", origin="http://localhost:8787", capability="owner_admin",
                user_handle_b64=base64.b64encode(hashlib.sha256(f"{HOUSEHOLD_ID}:{OWNER_ID}:1:1".encode()).digest()).decode(),
                retirement_intent=RetirementIntent(snapshot_run_id=str(run_id),
                    snapshot_commitment=authenticator.commitment("auth.owner-lockout.retirement-snapshot.v1", snapshot.canonical()),
                    counts=RetirementCounts.from_members(snapshot.members)), created_at=utc_storage(now), expires_at=utc_storage(expires),
            )
            candidate = OwnerLockoutCandidateV1(
                schema_version="tuntun.owner-lockout.candidate.v1", run_id=str(run_id),
                reservation_commitment=authenticator.commitment("auth.owner-lockout.reservation.v1", reservation.canonical()),
                credential_id_bytes_b64=base64.b64encode(credential_bytes).decode(), credential_id_sha256=hashlib.sha256(credential_bytes).hexdigest(),
                public_key_cose_b64=base64.b64encode(public).decode(), public_key_sha256=hashlib.sha256(public).hexdigest(),
                user_handle_b64=reservation.user_handle_b64, initial_sign_count=0, transports=("internal",),
                aaguid=str(UUID(int=0)), attestation_format="none", device_type="single_device", backed_up=False,
                rp_id=reservation.rp_id, origin=reservation.origin, capability="owner_admin", credential_version=1,
                registration_challenge_id=str(challenge_id), registration_challenge_sha256=hashlib.sha256(challenge_bytes).hexdigest(),
                attestation_request_commitment=authenticator.commitment("auth.owner-lockout.fixture-attestation.v1", public),
                verified_at=utc_storage(now), expires_at=utc_storage(expires),
            )
            binding = ActionBinding(
                household_id=HOUSEHOLD_ID, subject_id=OWNER_ID, proposal_id=uuid4(), turn_id=uuid4(), session_id=uuid4(),
                idempotency_key=idempotency, action_name="credential.owner_lockout.replace", resource_type="credential", resource_id=reserved,
                parameter_commitment=authenticator.parameter_commitment(replacement_parameters(reservation, candidate)), policy_version="phase1-v1",
            )
            prepare = binding.model_copy(update={"action_name": "credential.owner_lockout.prepare",
                "parameter_commitment": authenticator.parameter_commitment(reservation.canonical())})
            binding_key, binding_mac = services.authentication.binding_hmac_material(prepare)
            challenge = WebAuthnChallengeRecord(
                id=challenge_id, purpose="owner_recovery", challenge_bytes=challenge_bytes, challenge_sha256=hashlib.sha256(challenge_bytes).digest(),
                public_key_options_json=canonical_mapping_bytes({"challenge": base64.urlsafe_b64encode(challenge_bytes).rstrip(b"=").decode()}),
                binding_json=canonical_bytes(prepare), binding_hmac_key_id=binding_key, binding_hmac=binding_mac,
                snapshot_hmac_key_id=binding_key, snapshot_hmac=bytes(32), household_id=HOUSEHOLD_ID, subject_id=OWNER_ID,
                credential_id=reserved, prepared_mutation_id=None, auth_grant_id=None, admin_session_id=None,
                idempotency_key=idempotency, access_mode="loopback", rp_id=reservation.rp_id, origin=reservation.origin,
                capability="owner_admin", owner_generation=1, profile_version=1, session_version=None,
                issued_at=now, expires_at=expires, consumed_at=None,
            )
            challenge = replace(challenge, snapshot_hmac=_challenge_snapshot_hmac(keys.action_parameters.root_key, challenge))
            await original.webauthn_challenges.insert_in_uow(challenge)
            run = OwnerLockoutRun(reservation=reservation, candidate=candidate, binding=binding, factors=None, replacement=None,
                state="candidate_verified", revision=2, updated_at=utc_storage(now), closed_at=None, close_reason=None)
            values = _sealed_run(run, authenticator)
            snapshot_values = {"run_id": str(run_id), "members_json": snapshot.canonical(), "member_count": len(snapshot.members)}
            snapshot_values["integrity_key_id"], snapshot_values["integrity_hmac"] = authenticator.seal("auth.owner-lockout.retirement-snapshot.v1", snapshot_values)
            await original.run_sync(lambda tx: _fixture_insert(tx, "owner_lockout_runs", values))
            await original.run_sync(lambda tx: _fixture_insert(tx, "owner_lockout_retirement_snapshots", snapshot_values))
            await original.commit()
        pin_challenge = await services.authentication.start(AuthenticationRequest(
            subject_id=OWNER_ID, binding=binding, requested_assurance=AssuranceLevel.PIN_VERIFIED,
        ))
        pin_grant = await services.authentication.verify(AuthenticationResponse(
            challenge_id=pin_challenge.challenge_id, response=PIN, occurred_at=clock.now(),
        ))
        presence = await services.local_presence.issue(LocalConsoleObservation(
            interactive=True, remote=False, ssh_connection=False, os_user_confirmed=True, login_session_id="synthetic-lockout-console",
        ), binding)
        recovery = await services.recovery.consume(pin_grant.grant_id, RECOVERY_CODE, presence, binding)
        async with owner_original(factory) as original:
            observed_pin, pin_version, code_version, recovery_challenge, events = await original.run_sync(
                lambda tx: _factor_projection(tx, pin_grant.grant_id, code_id, recovery.grant_id),
            )
            assert observed_pin == str(pin_id)
            evidence = OwnerLockoutFactorEvidenceV1(
                schema_version="tuntun.owner-lockout.factors.v1", run_id=str(run_id),
                binding_commitment=authenticator.commitment("auth.owner-lockout.binding.v1", canonical_bytes(binding)),
                pin_grant_id=str(pin_grant.grant_id), pin_credential_id=str(pin_id), pin_credential_version=pin_version,
                presence_receipt_id=str(presence.receipt_id), recovery_code_credential_id=str(code_id), recovery_code_credential_version=code_version,
                recovery_challenge_id=recovery_challenge, recovery_grant_id=str(recovery.grant_id),
                code_consumed_audit_event_id=events[0], grant_issued_audit_event_id=events[1],
                consumed_at=utc_storage(recovery.issued_at), recovery_grant_expires_at=utc_storage(recovery.expires_at),
            )
            run = OwnerLockoutRun.model_validate({**run.model_dump(), "factors": evidence,
                "state": "factors_consumed", "revision": 3, "updated_at": utc_storage(clock.now())}, strict=True)
            values = _sealed_run(run, authenticator)
            await original.run_sync(lambda tx: _fixture_factor_update(tx, values))
            assert await original.owner_lockout.load_in_uow(run_id) == run
            await original.commit()
        committer = OwnerLockoutReplacementCommitter(
            factory, clock, ClosedEnrollmentAuthority(issued_install.layout, factory, execution_provenance="offline_fixture"),
            services.authentication, OwnerLockoutFinishProofVerifier(), AsyncAuditLedger(audit_chain), PrivateCommitmentService(keys.audit_payload),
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
        monkeypatch.setattr(SqlOwnerLockoutRepository, "require_factors_and_challenge_in_uow", count_pending)
        monkeypatch.setattr(SqlWebAuthnCredentialRepository, "insert_in_uow", count_insert)
        require_owner_observation(custody)
        yield LockoutCase(factory, clock, authenticator, services, committer, run, private,
                         (old.id, second.id), pin_id, code_id, unused_code_id, legacy_principals,
                         old_local, old_canonical, actions, old_action, old_prepared, counters,
                         canonical_consumers=canonical_consumers, old_child_memory=old_child_memory,
                         preserved_rows=preserved_rows)
    except BaseException as error:
        primary = error
        raise
    finally:
        await _close_fixture(custody, primary)
```

## tests/integration/storage/test_owner_lockout_transaction.py

```python
from __future__ import annotations

import asyncio
import hashlib
from dataclasses import replace
from uuid import UUID, uuid4
import pytest
from tuntun_contracts.policy import AssuranceLevel, AuthenticationRequest, AuthenticationResponse
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import SqlWebAuthnCredentialRepository
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.storage_time import utc_storage
from tests.integration.storage.test_owner_recovery_runtime import HOUSEHOLD_ID, OWNER_ID, PIN
from tests.owner_lockout_support import _sealed_run, _settle_worker, _tracked_worker
from tuntun_core.services.actions.executor import PreparedExternalExecution
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutRun
from tuntun_core.services.auth.owner_passkeys import (
    _consume_credential_step_up_grant, _require_credential_step_up_grant,
)
from tests.owner_lockout_support import (
    _canonical_await, _canonical_snapshot, _canonical_sql,
)
from tuntun_core.services.auth.dpop import LoopbackDpopVerifier
from tests.owner_lockout_support import _old_child_write
from tuntun_core.adapters.sqlcipher import owner_lockout_repositories as lockout_sql
from tests.fixtures.owner_lockout_custody import (
    owner_custody_for, owner_original, require_owner_observation,
)
from tests.owner_lockout_support import (
    _canonical_await, _canonical_sql, _preservation_rows_in_tx,
)
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


async def _finish(case):
    return await asyncio.wait_for(case.committer.finish(case.run_id, case.proof), timeout=10)


async def _retained_factors(case):
    async with owner_original(case.factory) as original:
        return await original.run_sync(lambda tx: tuple(tuple(row) for row in tx.exec_driver_sql(
            "SELECT * FROM auth_credentials WHERE id IN (?,?,?) ORDER BY id",
            tuple(str(value) for value in (case.pin_id, case.code_id, case.unused_code_id)),
        ).fetchall()))


async def test_internal_finish_retires_actual_old_authority_and_preserves_owner_factors(lockout_case):
    case = lockout_case
    before = dict(await case.snapshot())
    retained = await _retained_factors(case)
    assert len(retained) == 3
    result = await _finish(case)
    assert result.state == "replacement_committed" and result.revision == 4
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    assert await case.canonical_counts() == (1, 1, 2)
    after = dict(await case.snapshot())
    for table in ("households", "subjects", "current_owner_authority", "installation_ownership"):
        assert after[table] == before[table]
    assert await _retained_factors(case) == retained
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await original.admin_sessions.require_principal_in_uow(case.legacy_principals[0], case.clock.now())
        with pytest.raises(PermissionError, match="^lan_session_authority_required$"):
            await original.lan_admin_sessions.require_current_in_uow(
                case.legacy_principals[2].admin_session_id, origin_generation=1, now=case.clock.now(),
            )
        sessions = await original.run_sync(lambda tx: tuple(tuple(row) for row in tx.exec_driver_sql(
            "SELECT auth_grant_id,session_version,revoked_at FROM admin_sessions ORDER BY id",
        ).fetchall()))
        assert sessions == ((None, 2, utc_storage(case.clock.now())),) * 3
        proof = await original.run_sync(lambda tx: tuple(tx.exec_driver_sql(
            "SELECT token_sha256,current_nonce_sha256,revoked_at FROM loopback_session_proofs",
        ).one()))
        assert proof == (b"t" * 32, b"n" * 32, utc_storage(case.clock.now()))
        old_rows = await original.run_sync(lambda tx: tuple(tuple(row) for row in tx.exec_driver_sql(
            "SELECT id,credential_id_sha256,credential_version,revoked_at FROM webauthn_credentials "
            "WHERE id IN (?,?) ORDER BY id", tuple(str(value) for value in case.old_ids),
        ).fetchall()))
        assert len(old_rows) == 2
        for _, digest, version, retired_at in old_rows:
            assert version == 2 and retired_at == utc_storage(case.clock.now())
            with pytest.raises(PermissionError, match="^webauthn_credential_not_active$"):
                await original.webauthn_credentials.find_active_by_credential_id_hash_in_uow(digest, now=case.clock.now())
        for grant in (case.run.factors.pin_grant_id, case.run.factors.recovery_grant_id):
            with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
                await case.services.authentication.require_consumed_context_in_uow(original, UUID(grant), case.run.binding)
        with pytest.raises(PermissionError, match="^webauthn_challenge_not_open$"):
            await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "owner_recovery", bytes.fromhex(case.run.candidate.registration_challenge_sha256), now=case.clock.now(),
            )
        await original.rollback()
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1


async def test_old_local_surfaces_deny_and_preserve_original_terminal_history(lockout_case):
    case, old = lockout_case, lockout_case.old_local
    assert old.created_at < utc_storage(case.clock.now())
    await _finish(case)
    before = await case.snapshot()
    # These are the actual service entry points. The open PIN challenge had a
    # valid retained credential; denial must come from its retired challenge.
    with pytest.raises(PermissionError, match="^authentication_challenge_not_open$"):
        await case.services.authentication.verify(AuthenticationResponse(
            challenge_id=old.open_pin.challenge_id, response=PIN, occurred_at=case.clock.now(),
        ))
    with pytest.raises(PermissionError, match="^local_credential_required$"):
        await case.services.authentication.start(AuthenticationRequest(
            subject_id=OWNER_ID, binding=old.open_passkey.binding,
            requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        ))
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.consume_in_uow(original, old.unused_pin.grant_id, old.unused_pin.binding)
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(original, old.consumed_pin.grant_id, old.consumed_pin.binding)
        with pytest.raises(PermissionError, match="^local_presence_receipt_consumed$"):
            await case.services.local_presence.consume_verified_in_uow(original, old.presence)
        def history(tx):
            open_rows = tuple(tuple(tx.exec_driver_sql(
                "SELECT state,verified_at FROM authentication_challenges WHERE id=?", (str(challenge.challenge_id),),
            ).one()) for challenge in (old.open_pin, old.open_passkey))
            terminal = tuple(tuple(tx.exec_driver_sql(
                "SELECT c.state,c.verified_at,g.consumed_at,g.revoked_at FROM authentication_grants g "
                "JOIN authentication_challenges c ON c.id=g.challenge_id WHERE g.id=?", (str(grant.grant_id),),
            ).one()) for grant in (old.unused_pin, old.consumed_pin))
            passkey = tuple(tx.exec_driver_sql(
                "SELECT active,version,revoked_at FROM auth_credentials WHERE id=?", (str(old.passkey_id),),
            ).one())
            presence = tx.exec_driver_sql("SELECT consumed_at FROM local_presence_receipts WHERE id=?", (str(old.presence.receipt_id),)).scalar_one()
            return open_rows, terminal, passkey, presence
        open_rows, terminal, passkey, presence = await original.run_sync(history)
        retired_at = utc_storage(case.clock.now())
        assert open_rows == (("denied", retired_at),) * 2
        assert terminal == (("verified", old.created_at, None, retired_at),
                            ("verified", old.created_at, old.created_at, retired_at))
        assert passkey == (0, 1, retired_at)
        assert presence == retired_at
        await original.rollback()
    assert await case.snapshot() == before


@pytest.mark.parametrize("boundary", ["retirement", "credential", "epoch", "audit"])
async def test_internal_finish_failure_rolls_back_every_replacement_effect(lockout_case, monkeypatch, boundary):
    case = lockout_case
    before = await case.snapshot()
    primary = RuntimeError(f"synthetic_failure_after_{boundary}")
    if boundary == "retirement":
        target, name = SqlOwnerLockoutRepository, "retire_prior_owner_authority_in_uow"
    elif boundary == "credential":
        target, name = SqlWebAuthnCredentialRepository, "insert_in_uow"
    elif boundary == "epoch":
        target, name = SqlOwnerLockoutRepository, "advance_recovery_generation_in_uow"
    else:
        target, name = AsyncAuditLedger, "append"
    real = getattr(target, name)
    async def fail_after_actual_effect(instance, *args, **kwargs):
        await real(instance, *args, **kwargs)
        raise primary
    with monkeypatch.context() as injection:
        injection.setattr(target, name, fail_after_actual_effect)
        with pytest.raises(RuntimeError) as caught:
            await _finish(case)
        assert caught.value is primary
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    # Same original run/code-consumption record remains usable; the final grant's
    # attempted consume was rolled back, no new reservation or code is created.
    result = await _finish(case)
    assert result.state == "replacement_committed"
    assert await case.canonical_counts() == (1, 1, 2)


async def test_deadline_crossing_after_real_grant_consume_rolls_back(lockout_case, monkeypatch):
    case = lockout_case
    before = await case.snapshot()
    consume = LocalAuthenticationService.consume_in_uow
    async def consume_then_cross_deadline(service, original, grant_id, binding):
        result = await consume(service, original, grant_id, binding)
        if grant_id == case.run.recovery_grant_id:
            case.clock.advance(121)
        return result
    with monkeypatch.context() as injection:
        injection.setattr(LocalAuthenticationService, "consume_in_uow", consume_then_cross_deadline)
        with pytest.raises(PermissionError, match="^owner_lockout_original_deadline_elapsed$"):
            await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.replacement_insert_calls == 0


async def test_later_grant_consumption_time_is_not_predated_by_retirement(lockout_case, monkeypatch):
    case = lockout_case
    consume = LocalAuthenticationService.consume_in_uow
    async def advance_then_consume(service, original, grant_id, binding):
        if grant_id == case.run.recovery_grant_id:
            case.clock.advance(1)
        return await consume(service, original, grant_id, binding)
    with monkeypatch.context() as injection:
        injection.setattr(LocalAuthenticationService, "consume_in_uow", advance_then_consume)
        await _finish(case)
    async with owner_original(case.factory) as original:
        observed = await original.run_sync(lambda tx: tuple(tx.exec_driver_sql(
            "SELECT g.consumed_at,g.revoked_at,r.retired_at FROM authentication_grants g "
            "JOIN owner_lockout_retirement_receipts r ON r.run_id=? WHERE g.id=?",
            (str(case.run_id), case.run.factors.recovery_grant_id),
        ).one()))
    assert observed == (utc_storage(case.clock.now()),) * 3


async def test_historical_replay_after_expiry_and_normal_authority_movement_has_no_writes(lockout_case):
    case = lockout_case
    first = await _finish(case)
    case.clock.advance(121)
    async with owner_original(case.factory) as original:
        await original.webauthn_credentials.update_sign_count_in_uow(
            first.replacement_credential_id, current_sign_count=0, new_sign_count=1, now=case.clock.now(),
        )
        await original.commit()
    # Real new PIN grant is unrelated later authority, not a fabricated login or
    # qualification; historical replay must not apply immediate global selectors.
    challenge = await case.services.authentication.start(AuthenticationRequest(
        subject_id=OWNER_ID, binding=case.run.binding, requested_assurance=AssuranceLevel.PIN_VERIFIED,
    ))
    new_grant = await case.services.authentication.verify(AuthenticationResponse(
        challenge_id=challenge.challenge_id, response=PIN, occurred_at=case.clock.now(),
    ))
    assert str(new_grant.grant_id) != case.run.factors.pin_grant_id
    before = await case.snapshot()
    assert await _finish(case) == first
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (1, 1, 2)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1


async def test_exact_frozen_prior_member_change_denies_without_writes(lockout_case):
    case = lockout_case
    async with owner_original(case.factory) as original:
        await original.webauthn_credentials.revoke_in_uow(case.old_ids[0], HOUSEHOLD_ID, revoked_at=case.clock.now())
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_prior_authority_changed$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)


async def test_run_mac_change_denies_without_consuming_final_grant(lockout_case):
    case = lockout_case
    async with owner_original(case.factory) as original:
        await original.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE owner_lockout_runs SET integrity_hmac=? WHERE id=?", (bytes(32), str(case.run_id)),
        ).rowcount)
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_record_authentication_failed$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)


async def test_two_finishers_busy_then_exact_same_run_retry_converges(lockout_case, monkeypatch):
    case = lockout_case
    entered, release = asyncio.Event(), asyncio.Event()
    real = SqlOwnerLockoutRepository.require_no_inflight_owner_claims_in_uow
    async def pause_in_original(repository, scope):
        await real(repository, scope)
        entered.set()
        await asyncio.wait_for(release.wait(), timeout=10)
    with monkeypatch.context() as injection:
        injection.setattr(SqlOwnerLockoutRepository, "require_no_inflight_owner_claims_in_uow", pause_in_original)
        first = asyncio.create_task(_finish(case))
        primary = None
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            with pytest.raises(PermissionError, match="^ownership_busy$"):
                await _finish(case)
        except BaseException as error:
            primary = error
            raise
        finally:
            release.set()
            try:
                result = await asyncio.wait_for(first, timeout=10)
            except BaseException as cleanup:
                if primary is None:
                    raise
                primary.add_note(f"lockout_finisher_cleanup:{type(cleanup).__name__}")
    before = await case.snapshot()
    assert await _finish(case) == result
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (1, 1, 2)
    assert case.replacement_insert_calls == 1


async def test_cancellation_after_epoch_write_rolls_back_original_before_observer(lockout_case, monkeypatch):
    case = lockout_case
    before = await case.snapshot()
    entered, release = asyncio.Event(), asyncio.Event()
    real = SqlOwnerLockoutRepository.advance_recovery_generation_in_uow
    async def pause_after_epoch(repository, *args, **kwargs):
        await real(repository, *args, **kwargs)
        entered.set()
        await asyncio.wait_for(release.wait(), timeout=10)
    with monkeypatch.context() as injection:
        injection.setattr(SqlOwnerLockoutRepository, "advance_recovery_generation_in_uow", pause_after_epoch)
        pending = asyncio.create_task(case.committer.finish(case.run_id, case.proof))
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(pending, timeout=10)
        finally:
            release.set()
            if not pending.done():
                pending.cancel()
                try:
                    await asyncio.wait_for(pending, timeout=10)
                except asyncio.CancelledError:
                    pass
    # Opening this real observer would fail/hang if original writer custody had
    # escaped; additionally compare every durable row to the pre-finish image.
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)


async def test_qualified_terminal_state_without_real_qualification_denies_as_history(lockout_case):
    case = lockout_case
    await _finish(case)
    async with owner_original(case.factory) as original:
        committed = await original.owner_lockout.load_in_uow(case.run_id)
        # Negative storage seed only: no qualification or login-evidence writer
        # is invoked, and this state must never be accepted as a completed drill.
        invalid = OwnerLockoutRun.model_validate({**committed.model_dump(),
            "state": "replacement_login_verified", "revision": 5}, strict=True)
        values = _sealed_run(invalid, case.authenticator)
        await original.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE owner_lockout_runs SET state=?,revision=?,integrity_key_id=?,integrity_hmac=? WHERE id=?",
            (values["state"], values["revision"], values["integrity_key_id"], values["integrity_hmac"], str(case.run_id)),
        ).rowcount)
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_qualification_missing$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1


@pytest.mark.parametrize("collision", ["credential_id", "public_key"])
async def test_existing_credential_material_collision_denies_before_retirement(lockout_case, collision):
    case = lockout_case
    copied = replace(case.run.candidate.canonical_record(case.run.reservation, case.clock.now()), id=uuid4())
    if collision == "public_key":
        other_id = b"separate credential id with reused candidate public key"
        copied = replace(copied, credential_id_bytes=other_id, credential_id_sha256=hashlib.sha256(other_id).digest())
    async with owner_original(case.factory) as original:
        await original.webauthn_credentials.insert_in_uow(copied)
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_replacement_credential_collision$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.replacement_insert_calls == 0


async def test_retirement_wins_denies_real_pending_claim_and_proposal_consumers(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    await _finish(case)
    before = await case.snapshot()
    async with owner_original(case.factory) as original:
        # Authentication is genuine: this loader verifies the immutable claim
        # MAC. Retirement does not invent a subject-revoked claim disposition.
        assert await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id) == old.claim
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await case.actions.proposals.require_pending_current_in_uow(
                original, old.proposal.proposal_id, old.grant.binding,
            )
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await original.action_execution_claims.mark_sent(old.claim.claim_id, case.clock.now())
        with pytest.raises(PermissionError, match="^action_execution_claim_authority_mismatch$"):
            await original.action_execution_claims.claim(
                proposal_id=old.proposal.proposal_id, grant_id=old.grant.grant_id,
                provider_name=old.claim.provider_name, now=case.clock.now(),
            )
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(
                original, old.grant.grant_id, old.grant.binding,
            )
        projection = await original.run_sync(lambda tx: tuple(tx.exec_driver_sql(
            "SELECT status,execution_receipt_id,authority_retired_at FROM action_proposals WHERE id=?",
            (str(old.proposal.proposal_id),),
        ).one()))
        assert projection == ("pending", None, utc_storage(case.clock.now()))
        await original.rollback()
    # The same authentic encrypted draft/source idempotency path also denies.
    with pytest.raises(PermissionError, match="^owner_authority_retired$"):
        await case.actions.proposals.stage(old.draft, old.context)
    assert await case.snapshot() == before


@pytest.mark.parametrize("state", ["sent", "ambiguous"])
async def test_authenticated_prior_sent_or_ambiguous_claim_blocks_finish_without_writes(lockout_case, state):
    case, old = lockout_case, lockout_case.old_action
    async with owner_original(case.factory) as original:
        # This positive transition traverses the real proposal, exact binding,
        # consumed local grant, expiry and assurance checks in this same writer.
        transitioned = await original.action_execution_claims.mark_sent(old.claim.claim_id, case.clock.now())
        assert transitioned.state == "sent" and transitioned.sent_at == case.clock.now()
        if state == "ambiguous":
            transitioned, changed = await original.action_execution_claims.mark_ambiguous_once(
                old.claim.claim_id, case.clock.now(),
            )
            assert changed and transitioned.state == "ambiguous"
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_external_effect_unresolved$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.replacement_insert_calls == 0
    async with owner_original(case.factory) as original:
        assert await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id) == transitioned
        assert await original.owner_lockout.load_in_uow(case.run_id) == case.run


async def test_rolled_back_sent_transition_preserves_pending_claim_then_retirement_wins(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    before = await case.snapshot()
    async with owner_original(case.factory) as original:
        sent = await original.action_execution_claims.mark_sent(old.claim.claim_id, case.clock.now())
        assert sent.state == "sent"
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert await case.snapshot() == before
    await _finish(case)
    async with owner_original(case.factory) as original:
        assert await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id) == old.claim
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await original.action_execution_claims.mark_sent(old.claim.claim_id, case.clock.now())
        await original.rollback()


async def test_coordinator_pending_retry_rechecks_real_retired_authority(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    before = await case.snapshot()
    async with owner_original(case.factory) as original:
        retry = await case.actions.coordinator.execute_in_uow(
            original, old.proposal.proposal_id, old.grant.grant_id,
        )
        assert type(retry) is PreparedExternalExecution and not retry.claim_created
        assert retry.claim_id == old.claim.claim_id
        await original.rollback()
    assert await case.snapshot() == before
    await _finish(case)
    before = await case.snapshot()
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.actions.coordinator.execute_in_uow(
                original, old.proposal.proposal_id, old.grant.grant_id,
            )
        await original.rollback()
    with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
        await asyncio.wait_for(case.actions.coordinator.complete_post_commit(old.claim.claim_id), 10)
    assert case.actions.endpoint.calls == []
    assert await case.snapshot() == before


@pytest.mark.parametrize("lockout_case", ["completed_action"], indirect=True)
async def test_completed_exact_action_replays_after_retirement_without_live_grant_or_writes(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    assert old.receipt is not None and old.claim.state == "succeeded"
    assert len(case.actions.endpoint.calls) == 1
    history = dict(await case.snapshot())
    await _finish(case)
    retired = dict(await case.snapshot())
    for table in ("action_execution_claims", "action_receipts", "action_proposals"):
        assert retired[table] == history[table]
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(original, old.grant.grant_id, old.grant.binding)
        assert await case.actions.coordinator.execute_in_uow(
            original, old.proposal.proposal_id, old.grant.grant_id,
        ) == old.receipt
        await case.actions.coordinator.require_durable_acceptance_in_uow(
            original, proposal_id=old.proposal.proposal_id, grant_id=old.grant.grant_id,
            claim_id=old.claim.claim_id, provider_name=old.claim.provider_name, receipt=old.receipt,
        )
        await original.rollback()
    assert await asyncio.wait_for(case.actions.coordinator.complete_post_commit(old.claim.claim_id), 10) == old.receipt
    assert await case.snapshot() == tuple(retired.items())
    assert len(case.actions.endpoint.calls) == 1


@pytest.mark.parametrize("lockout_case", ["completed_action"], indirect=True)
async def test_retired_completed_replay_still_requires_authentic_receipt(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    await _finish(case)
    async with owner_original(case.factory) as original:
        assert await original.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE action_receipts SET receipt_hmac=? WHERE id=?",
            (bytes(32), str(old.receipt.receipt_id)),
        ).rowcount) == 1
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^action_receipt_authentication_failed$"):
        await asyncio.wait_for(case.actions.coordinator.execute(old.proposal.proposal_id, old.grant.grant_id), 10)
    assert await case.snapshot() == before
    assert len(case.actions.endpoint.calls) == 1


@pytest.mark.parametrize("lost_response", [False, True])
async def test_durable_sent_wins_before_finish_and_ambiguous_remains_blocking(lockout_case, lost_response):
    case, old = lockout_case, lockout_case.old_action
    endpoint = case.actions.endpoint
    endpoint.pause, endpoint.fail_after_send = True, lost_response
    worker = _tracked_worker(case.factory, case.actions.coordinator.complete_post_commit(old.claim.claim_id))
    primary = None
    try:
        await asyncio.wait_for(endpoint.entered.wait(), 10)
        assert len(endpoint.observed) == 1 and endpoint.observed[0].state == "sent"
        before = await case.snapshot()
        with pytest.raises(PermissionError, match="^owner_lockout_external_effect_unresolved$"):
            await _finish(case)
        assert await case.snapshot() == before
        assert await case.canonical_counts() == (0, 0, 1)
        endpoint.release.set()
        if lost_response:
            with pytest.raises(PermissionError, match="^execution_ambiguous_requires_reconciliation$"):
                await asyncio.wait_for(asyncio.shield(worker), 10)
            async with owner_original(case.factory) as original:
                ambiguous = await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id)
                assert ambiguous.state == "ambiguous" and ambiguous.receipt_id is None
            before = await case.snapshot()
            with pytest.raises(PermissionError, match="^owner_lockout_external_effect_unresolved$"):
                await _finish(case)
            assert await case.snapshot() == before
        else:
            receipt = await asyncio.wait_for(asyncio.shield(worker), 10)
            async with owner_original(case.factory) as original:
                succeeded = await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id)
                assert succeeded.state == "succeeded" and succeeded.receipt_id == receipt.receipt_id
        assert len(endpoint.calls) == 1 and case.replacement_insert_calls == 0
    except BaseException as error:
        primary = error
        raise
    finally:
        await _settle_worker(case.factory, worker, endpoint.release, primary)


async def test_retirement_commits_before_waiting_completion_opens_its_writer(lockout_case, monkeypatch):
    from contextlib import asynccontextmanager
    from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope

    case, old = lockout_case, lockout_case.old_action
    coordinator_scope = case.actions.coordinator._scope
    entered, release = asyncio.Event(), asyncio.Event()
    real_open = AtomicMutationScope.open
    opened = []

    @asynccontextmanager
    async def pause_before_original(scope):
        if scope is coordinator_scope:
            entered.set()
            await asyncio.wait_for(release.wait(), 10)
        async with real_open(scope) as original:
            if scope is coordinator_scope:
                opened.append(original)
            yield original

    primary = None
    with monkeypatch.context() as injection:
        injection.setattr(AtomicMutationScope, "open", pause_before_original)
        worker = _tracked_worker(case.factory, case.actions.coordinator.complete_post_commit(old.claim.claim_id))
        try:
            await asyncio.wait_for(entered.wait(), 10)
            assert opened == []  # No competing SQL original yet: retirement wins.
            await _finish(case)
            before = await case.snapshot()
            release.set()
            with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
                await asyncio.wait_for(asyncio.shield(worker), 10)
            assert len(opened) == 1 and opened[0].terminal_release_complete
            assert opened[0].transaction_outcome.state == "rolled_back"
            assert await case.snapshot() == before
            assert case.actions.endpoint.calls == []
        except BaseException as error:
            primary = error
            raise
        finally:
            await _settle_worker(case.factory, worker, release, primary)


async def _prepared_history(case):
    old = case.old_prepared
    assert old is not None
    async with owner_original(case.factory) as original:
        return await original.prepared_mutations._lock_by_scope_raw(
            old.context.principal.admin_session_id, old.idempotency_key,
        )


@pytest.mark.parametrize("lockout_case", ["prepared_open", "prepared_pending"], indirect=True)
async def test_genuine_prepared_work_is_fenced_without_restoring_retired_authority(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is None
    assert old.record.state in {"open", "external_pending"}
    assert await _prepared_history(case) == old.record
    await _finish(case)
    retired = replace(old.record, authority_retired_at=case.clock.now())
    assert await _prepared_history(case) == retired
    before = await case.snapshot()
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await old.authority.require_current_in_uow(original, old.context, case.clock.now())
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await original.prepared_mutations.require_for_session(
                old.prepared.id, old.context.principal.admin_session_id, old.idempotency_key,
                now=case.clock.now(),
            )
    for idempotency in (old.idempotency_key, uuid4()):
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await asyncio.wait_for(old.coordinator.prepare(old.context, old.intent, idempotency), 10)
    # Open records are denied by the real prepared repository first. Existing
    # external_pending records remain readable, but cannot start a new send.
    reason = "owner_authority_retired" if old.record.state == "open" else "current_owner_authority_required"
    with pytest.raises(PermissionError, match=f"^{reason}$"):
        await asyncio.wait_for(old.coordinator.execute(
            old.context, old.intent, old.idempotency_key, old.grant.grant_id,
        ), 10)
    if old.record.state == "external_pending":
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await asyncio.wait_for(case.actions.coordinator.complete_post_commit(old.record.claim_id), 10)
    assert case.actions.endpoint.calls == []
    assert await case.snapshot() == before
    assert await _prepared_history(case) == retired


@pytest.mark.parametrize("lockout_case", ["prepared_completed"], indirect=True)
async def test_completed_external_pending_reconciles_only_metadata_after_retirement(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is not None
    assert old.record.state == "external_pending" and old.record.receipt_id is None
    assert len(case.actions.endpoint.calls) == 1
    completed = dict(await case.snapshot())
    replacement = await _finish(case)
    retired = replace(old.record, authority_retired_at=case.clock.now())
    assert await _prepared_history(case) == retired
    before = dict(await case.snapshot())
    for table in ("action_execution_claims", "action_receipts", "webauthn_session_authorities"):
        assert before[table] == completed[table]
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await old.authority.require_current_in_uow(original, old.context, case.clock.now())
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(original, old.grant.grant_id, old.grant.binding)
    case.clock.advance(301)
    assert case.clock.now() > old.record.expires_at
    assert await asyncio.wait_for(old.coordinator.execute(
        old.context, old.intent, old.idempotency_key, old.grant.grant_id,
    ), 10) == old.receipt
    executed = replace(retired, state="executed", receipt_id=old.receipt.receipt_id,
                       executed_at=old.receipt.occurred_at)
    assert await _prepared_history(case) == executed
    after = dict(await case.snapshot())
    assert after["prepared_mutations"] != before["prepared_mutations"]
    assert {key: value for key, value in after.items() if key != "prepared_mutations"} == {
        key: value for key, value in before.items() if key != "prepared_mutations"
    }
    # Both exact owner history and the authenticated lockout effect loader allow
    # only this completed-before-retirement metadata movement. Neither can send.
    assert await asyncio.wait_for(old.coordinator.execute(
        old.context, old.intent, old.idempotency_key, old.grant.grant_id,
    ), 10) == old.receipt
    assert await _finish(case) == replacement
    assert dict(await case.snapshot()) == after
    assert len(case.actions.endpoint.calls) == 1
    assert await case.canonical_counts() == (1, 1, 2)


@pytest.mark.parametrize("lockout_case", ["prepared_completed"], indirect=True)
async def test_retired_prepared_reconciliation_rejects_receipt_mac_without_metadata_write(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is not None
    await _finish(case)
    retired = await _prepared_history(case)
    async with owner_original(case.factory) as original:
        assert await original.run_sync(lambda tx: tx.exec_driver_sql(
            "UPDATE action_receipts SET receipt_hmac=? WHERE id=?",
            (bytes(32), str(old.receipt.receipt_id)),
        ).rowcount) == 1
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^action_receipt_authentication_failed$"):
        await asyncio.wait_for(old.coordinator.execute(
            old.context, old.intent, old.idempotency_key, old.grant.grant_id,
        ), 10)
    assert await _prepared_history(case) == retired
    assert retired.state == "external_pending" and retired.receipt_id is None
    assert await case.snapshot() == before
    assert len(case.actions.endpoint.calls) == 1


@pytest.mark.parametrize("lockout_case", ["prepared_completed"], indirect=True)
async def test_retired_prepared_history_rejects_different_grant_without_writes(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is not None
    await _finish(case)
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^prepared_mutation_external_mismatch$"):
        await asyncio.wait_for(old.coordinator.execute(
            old.context, old.intent, old.idempotency_key, uuid4(),
        ), 10)
    assert await case.snapshot() == before
    assert len(case.actions.endpoint.calls) == 1


async def test_successful_commit_with_lost_response_reconciles_after_ceremony_expiry(
    lockout_case, monkeypatch,
):
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork

    original_commit = UnitOfWork.commit
    crossed = False
    def commit_then_lose_response(tx):
        nonlocal crossed
        original_commit(tx)
        if not crossed:
            crossed = True
            lockout_case.clock.advance(121)
            raise RuntimeError("synthetic_lost_commit_response")
    monkeypatch.setattr(UnitOfWork, "commit", commit_then_lose_response)
    result = await asyncio.wait_for(
        lockout_case.committer.finish(lockout_case.run_id, lockout_case.proof), timeout=10,
    )
    assert crossed
    assert result.state == "replacement_committed"
    assert await lockout_case.canonical_counts() == (1, 1, 2)
    # Readback accepts authenticated committed effects, despite expired original
    # factors/challenge. It must not call the pending-factor validator again.
    assert lockout_case.factor_validation_calls == 2  # initial check and exact-selection recheck; never readback
    assert lockout_case.replacement_insert_calls == 1


@pytest.mark.parametrize("failure_boundary", ["factory", "bind"])
async def test_readback_setup_failure_preserves_original_commit_error(
    lockout_case, monkeypatch, failure_boundary,
):
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease

    from tests.fixtures.owner_lockout_custody import (
        close_owner_original, owner_custody_for, require_owner_originals_released,
    )
    from tests.owner_lockout_support import _canonical_await

    primary = RuntimeError("synthetic_original_commit_response_lost")
    original_commit = UnitOfWork.commit
    factory_call = AsyncUnitOfWorkFactory.__call__
    bind = _ClosedEnrollmentLease.bind_original
    committed = False
    issued = []

    def commit_then_raise(tx):
        nonlocal committed
        original_commit(tx)
        if not committed:
            committed = True
            raise primary

    def allocate(factory):
        if factory is lockout_case.factory and committed and failure_boundary == "factory":
            raise RuntimeError("synthetic_readback_factory_denied")
        original = factory_call(factory)
        if factory is lockout_case.factory:
            issued.append(original)
        return original

    def bind_original(lease, original):
        if committed and failure_boundary == "bind":
            raise RuntimeError("synthetic_readback_bind_denied")
        return bind(lease, original)

    async def invoke_and_close_allocations():
        operation_primary = None
        try:
            return await lockout_case.committer.finish(
                lockout_case.run_id, lockout_case.proof
            )
        except BaseException as error:
            operation_primary = error
            raise
        finally:
            for original in reversed(issued):
                await close_owner_original(lockout_case.factory, original, operation_primary)

    monkeypatch.setattr(UnitOfWork, "commit", commit_then_raise)
    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", allocate)
    monkeypatch.setattr(_ClosedEnrollmentLease, "bind_original", bind_original)
    with pytest.raises(RuntimeError) as error:
        await _canonical_await(lockout_case.factory, invoke_and_close_allocations())
    assert error.value is primary
    assert any("readback_setup_unresolved" in note for note in primary.__notes__)
    assert issued[0].terminal_release_complete
    assert issued[0].transaction_outcome.state == "committed"
    assert issued[0].transaction_outcome.exit_complete
    if failure_boundary == "factory":
        assert len(issued) == 1
    else:
        assert len(issued) == 2
        # Genuine aclose ran on the allocating finish task; no native outcome
        # is manufactured for an original that never entered.
        assert issued[1].terminal_release_complete
        assert issued[1].transaction_outcome is None
    require_owner_originals_released(owner_custody_for(lockout_case.factory))
    monkeypatch.undo()
    assert await lockout_case.canonical_counts() == (1, 1, 2)


async def _canonical_row(case, table, identifier):
    assert table in {"webauthn_challenges", "authentication_grants", "webauthn_credentials"}
    return await _canonical_await(case.factory, _canonical_sql(
        case.factory, lambda tx: dict(tx.exec_driver_sql(
            f"SELECT * FROM {table} WHERE id=?", (str(identifier),),
        ).mappings().one()),
    ))


async def _canonical_test_snapshot(case):
    return dict(await _canonical_await(case.factory, _canonical_snapshot(case.factory)))


async def _canonical_test_finish(case):
    assert case.canonical_consumers is not None
    assert case.canonical_consumers.created_at < utc_storage(case.clock.now())
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    assert result.state == "replacement_committed" and result.revision == 4
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1
    after = await _canonical_test_snapshot(case)
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    return after


def _assert_only_canonical_rate_admission(before, after, now):
    assert set(before) == set(after)
    rows = before["webauthn_rate_limits"]
    assert len(rows) == 1
    source, window, last_request, count = rows[0]
    # Exact current fixture budget: two original options, genuine old-login
    # options + assertion, and pending-registration options. DPoP has no admission.
    assert count == 5 and window == last_request and window < utc_storage(now)
    expected = dict(before)
    expected["webauthn_rate_limits"] = ((source, window, utc_storage(now), count + 1),)
    assert after == expected


@pytest.mark.parametrize("lockout_case", ["canonical_consumers"], indirect=True)
async def test_retirement_consumes_subject_null_login_and_denies_real_assertion(lockout_case):
    case, old = lockout_case, lockout_case.canonical_consumers
    assert old is not None
    pending = case.old_canonical.open_login
    history = case.old_canonical.consumed_login
    assert pending.subject_id is None and pending.household_id == HOUSEHOLD_ID
    assert pending.capability == "owner_admin" and pending.consumed_at is None
    assert old.credential.sign_count == 1
    # Real cryptographic positive control, with the still-current old credential.
    verified = case.old_canonical.service._verify_assertion(
        old.login_request.assertion, pending.challenge_bytes, old.credential,
    )
    assert verified.user_verified and verified.new_sign_count == 2
    pending_before = await _canonical_row(case, "webauthn_challenges", pending.id)
    history_before = await _canonical_row(case, "webauthn_challenges", history.id)
    assert pending_before["consumed_at"] is None
    assert history_before["consumed_at"] == old.created_at
    await _canonical_test_finish(case)
    assert await _canonical_row(case, "webauthn_challenges", pending.id) == {
        **pending_before, "consumed_at": utc_storage(case.clock.now()),
    }
    assert await _canonical_row(case, "webauthn_challenges", history.id) == history_before
    before = await _canonical_test_snapshot(case)
    with pytest.raises(PermissionError, match="^webauthn_challenge_not_open$"):
        await _canonical_await(case.factory, case.old_canonical.service.verify_passkey_assertion(
            old.login_request,
        ))
    after = await _canonical_test_snapshot(case)
    _assert_only_canonical_rate_admission(before, after, case.clock.now())
    # This also proves no new session/proof, sign-count change, login evidence,
    # qualification, action/finance effect, second replacement or retirement write.
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1


@pytest.mark.parametrize("lockout_case", ["canonical_consumers"], indirect=True)
async def test_retirement_consumes_pending_registration_without_new_credential(lockout_case):
    case, old = lockout_case, lockout_case.canonical_consumers
    assert old is not None
    pending = old.registration_challenge
    assert pending.subject_id == OWNER_ID and pending.consumed_at is None
    assert pending.credential_id is not None
    assert str(pending.credential_id) != case.run.reservation.reserved_credential_id
    verified = case.old_canonical.service._verifier.verify_registration(
        attestation=old.registration_request.attestation,
        expected_challenge=pending.challenge_bytes, expected_user_handle=old.credential.user_handle,
    )
    assert verified.user_verified and verified.credential_id == b"old pending owner registration"
    pending_before = await _canonical_row(case, "webauthn_challenges", pending.id)
    grant_before = await _canonical_row(case, "authentication_grants", old.registration_grant.grant_id)
    assert pending_before["consumed_at"] is None
    assert grant_before["consumed_at"] == old.created_at and grant_before["revoked_at"] is None
    await _canonical_test_finish(case)
    assert await _canonical_row(case, "webauthn_challenges", pending.id) == {
        **pending_before, "consumed_at": utc_storage(case.clock.now()),
    }
    assert await _canonical_row(case, "authentication_grants", old.registration_grant.grant_id) == {
        **grant_before, "revoked_at": utc_storage(case.clock.now()),
    }
    before = await _canonical_test_snapshot(case)
    with pytest.raises(PermissionError, match="^webauthn_challenge_not_open$"):
        await _canonical_await(case.factory, case.old_canonical.service.verify_passkey_registration(
            old.registration_request, old.context,
        ))
    after = await _canonical_test_snapshot(case)
    _assert_only_canonical_rate_admission(before, after, case.clock.now())
    pending_count = await _canonical_await(case.factory, _canonical_sql(
        case.factory, lambda tx: tx.exec_driver_sql(
            "SELECT count(*) FROM webauthn_credentials WHERE id=? OR credential_id_sha256=?",
            (str(pending.credential_id), hashlib.sha256(verified.credential_id).digest()),
        ).scalar_one(),
    ))
    assert pending_count == 0
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1


@pytest.mark.parametrize("lockout_case", ["canonical_consumers"], indirect=True)
@pytest.mark.parametrize("grant_state", ["unused", "consumed"])
async def test_retired_grant_rejected_by_independent_canonical_step_up_consumers(lockout_case, grant_state):
    case, old = lockout_case, lockout_case.canonical_consumers
    assert old is not None
    grant = old.unused_grant if grant_state == "unused" else old.consumed_grant
    row_before = await _canonical_row(case, "authentication_grants", grant.grant_id)
    assert row_before["consumed_at"] == (None if grant_state == "unused" else old.created_at)
    assert row_before["revoked_at"] is None and grant.expires_at > case.clock.now()
    await _canonical_test_finish(case)
    assert await _canonical_row(case, "authentication_grants", grant.grant_id) == {
        **row_before, "revoked_at": utc_storage(case.clock.now()),
    }
    before = await _canonical_test_snapshot(case)

    def deny_both(tx):
        arguments = old.grant_arguments(grant, case.clock.now())
        # Deliberately enter the independent canonical grant checks directly:
        # no earlier session/challenge check may mask a missing revoked guard.
        for consumer in (_require_credential_step_up_grant, _consume_credential_step_up_grant):
            with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
                consumer(tx, **arguments)

    await _canonical_await(case.factory, _canonical_sql(case.factory, deny_both))
    assert await _canonical_test_snapshot(case) == before
    assert before["owner_lockout_login_evidence"] == before["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1


@pytest.mark.parametrize("lockout_case", ["canonical_consumers"], indirect=True)
async def test_retired_old_loopback_proof_denies_without_nonce_or_replay_write(lockout_case):
    case, old = lockout_case, lockout_case.canonical_consumers
    assert old is not None
    request = old.pending_loopback_proof
    verified = LoopbackDpopVerifier(
        proof_public_key_p256_jwk_json=old.proof_public_jwk,
    ).verify(request, expected_nonce=old.pending_nonce, now=case.clock.now())
    token_hash = hashlib.sha256(request.token.encode("ascii")).digest()
    assert verified.token_sha256 == token_hash

    def read_old(tx):
        proof = dict(tx.exec_driver_sql(
            "SELECT * FROM loopback_session_proofs WHERE token_sha256=?", (token_hash,),
        ).mappings().one())
        session = dict(tx.exec_driver_sql(
            "SELECT * FROM admin_sessions WHERE id=?",
            (str(old.context.principal.admin_session_id),),
        ).mappings().one())
        replay_count = tx.exec_driver_sql(
            "SELECT count(*) FROM loopback_dpop_replays WHERE jti_sha256=?",
            (verified.jti_sha256,),
        ).scalar_one()
        return proof, session, replay_count

    proof_before, session_before, replay_count = await _canonical_await(
        case.factory, _canonical_sql(case.factory, read_old),
    )
    assert proof_before["admin_session_id"] == session_before["id"]
    assert proof_before["proof_public_key_p256_jwk_json"] == old.proof_public_jwk
    assert proof_before["current_nonce_sha256"] == hashlib.sha256(old.pending_nonce.encode()).digest()
    assert proof_before["revoked_at"] is None and session_before["revoked_at"] is None
    assert replay_count == 0
    assert old.context.principal.idle_expires_at > case.clock.now()
    assert old.context.principal.absolute_expires_at > case.clock.now()
    await _canonical_test_finish(case)
    proof_after, session_after, replay_count = await _canonical_await(
        case.factory, _canonical_sql(case.factory, read_old),
    )
    assert proof_after == {**proof_before, "revoked_at": utc_storage(case.clock.now())}
    assert session_after == {
        **session_before, "revoked_at": utc_storage(case.clock.now()),
        "session_version": session_before["session_version"] + 1,
    }
    assert replay_count == 0
    before = await _canonical_test_snapshot(case)
    with pytest.raises(PermissionError, match="^loopback_token_required$"):
        await _canonical_await(case.factory, case.old_canonical.service.verify_once(request))
    assert await _canonical_test_snapshot(case) == before
    assert before["owner_lockout_login_evidence"] == before["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1


@pytest.mark.parametrize("lockout_case", ["child_memory_consumer"], indirect=True)
async def test_direct_child_memory_writer_denies_retired_old_owner_proof(lockout_case):
    case, old = lockout_case, lockout_case.old_child_memory
    assert old is not None and old.created_at < utc_storage(case.clock.now())
    assert old.auth.subject_id == OWNER_ID and old.auth.binding == old.action.binding
    assert old.auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
    assert old.auth.assurance_source == "passkey"
    before = await _canonical_test_snapshot(case)

    def read_authority(tx):
        grant = dict(tx.exec_driver_sql(
            "SELECT * FROM authentication_grants WHERE id=?", (str(old.auth.grant_id),),
        ).mappings().one())
        action = dict(tx.exec_driver_sql(
            "SELECT * FROM action_proposals WHERE id=?", (str(old.action.binding.proposal_id),),
        ).mappings().one())
        return grant, action

    grant_before, action_before = await _canonical_await(
        case.factory, _canonical_sql(case.factory, read_authority),
    )
    assert grant_before["consumed_at"] == old.created_at and grant_before["revoked_at"] is None
    assert action_before["status"] == "pending" and action_before["authority_retired_at"] is None
    assert old.action.draft.expires_at > case.clock.now()
    # Same valid lower proof remains accepted immediately before actual retirement.
    result = await _canonical_await(case.factory, _canonical_sql(
        case.factory, lambda tx: _old_child_write(tx, old, case.clock.now()),
    ))
    assert result.memory_id == old.memory.memory_id
    assert await _canonical_test_snapshot(case) == before
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    assert result.state == "replacement_committed" and result.revision == 4
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1
    grant_after, action_after = await _canonical_await(
        case.factory, _canonical_sql(case.factory, read_authority),
    )
    now_text = utc_storage(case.clock.now())
    assert grant_after == {**grant_before, "revoked_at": now_text}
    assert action_after == {**action_before, "authority_retired_at": now_text}
    after_finish = await _canonical_test_snapshot(case)
    for table in (
        "subjects", "current_owner_authority", "consent_receipts", "memory_proposals",
        "memory_records", "memory_proposal_child_authorities", "memory_record_child_authorities",
        "memory_approval_request_evidence", "memory_approval_event_evidence",
    ):
        assert after_finish[table] == before[table]

    def denied(tx):
        # Deliberately call the lower writer with the authentic old action/auth
        # and a proof bound to this exact transaction. No earlier live loader
        # can mask a missing direct SQL retirement guard.
        with pytest.raises(PermissionError, match="^child memory mutation requires action-backed approval$"):
            _old_child_write(tx, old, case.clock.now())

    await _canonical_await(case.factory, _canonical_sql(case.factory, denied))
    assert await _canonical_test_snapshot(case) == after_finish
    assert after_finish["owner_lockout_login_evidence"] == after_finish["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1


_RETIREMENT_FAMILIES = (
    "action_proposals", "admin_sessions", "auth_credentials",
    "authentication_challenges", "authentication_grants", "lan_admin_sessions",
    "local_presence_receipts", "loopback_session_proofs", "prepared_mutations",
    "webauthn_challenges", "webauthn_credentials",
)


async def _preservation_observation(case):
    assert case.preserved_rows is not None
    return await _canonical_await(case.factory, _canonical_sql(
        case.factory, lambda tx: _preservation_rows_in_tx(tx, case.preserved_rows),
    ))


def _require_one_finish_original(custody, start, state):
    require_owner_observation(custody)
    issued = custody["originals"][start:]
    assert len(issued) == 1
    original, worker = issued[0]
    assert worker is not None and worker.done()
    assert original.terminal_release_complete
    assert original.transaction_outcome is not None
    assert original.transaction_outcome.state == state
    assert original.transaction_outcome.exit_complete
    return original


async def _require_committed_preservation(case, expected_controls, before):
    async with owner_original(case.factory) as original:
        run = await original.owner_lockout.load_in_uow(case.run_id)
        view = await original.owner_lockout.require_committed_effects_in_uow(run)
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert run.state == "replacement_committed" and view.state == "replacement_committed"
    assert await _preservation_observation(case) == expected_controls
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    for table in ("households", "subjects", "current_owner_authority", "installation_ownership"):
        assert after[table] == before[table]
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1
    assert case.actions.endpoint.calls == []


@pytest.mark.parametrize("lockout_case", ["preservation"], indirect=True)
async def test_finish_preserves_unrelated_relational_rows_and_owner_nonadmin_credentials(lockout_case):
    case = lockout_case
    assert case.preserved_rows is not None and case.old_prepared is not None
    assert set(case.run.reservation.retirement_intent.counts.model_dump()) == set(_RETIREMENT_FAMILIES)
    assert all(case.run.reservation.retirement_intent.counts.model_dump().values())
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    controls = await _preservation_observation(case)
    assert set(dict(controls)) == {"subjects", *_RETIREMENT_FAMILIES}
    custody = owner_custody_for(case.factory)
    require_owner_observation(custody)
    start = len(custody["originals"])
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    _require_one_finish_original(custody, start, "committed")
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    await _canonical_await(case.factory, _require_committed_preservation(case, controls, before))
    assert case.factor_validation_calls == 2


@pytest.mark.parametrize("lockout_case", ["preservation"], indirect=True)
@pytest.mark.parametrize("boundary", (*_RETIREMENT_FAMILIES, "receipt_insert"))
async def test_each_retirement_family_and_receipt_failure_rolls_back_before_same_run_retry(
    lockout_case, monkeypatch, boundary,
):
    case = lockout_case
    assert case.preserved_rows is not None and case.old_prepared is not None
    before = await _canonical_await(case.factory, case.snapshot())
    controls = await _preservation_observation(case)
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    primary = RuntimeError("synthetic_after_real_retirement_" + boundary)
    expected = {}
    seen = dict.fromkeys(_RETIREMENT_FAMILIES, 0)
    writes = dict.fromkeys(_RETIREMENT_FAMILIES, 0)
    checkpoint = {}
    real_retire = SqlOwnerLockoutRepository.retire_prior_owner_authority_in_uow
    real_replace = lockout_sql._replace_member_in_tx
    real_insert = lockout_sql._insert_evidence_in_tx

    async def observe_actual_selection(repository, run, selection, **kwargs):
        assert run == case.run and expected == {}
        expected.update(dict.fromkeys(_RETIREMENT_FAMILIES, 0))
        for member in selection.before:
            assert member.kind in expected
            expected[member.kind] += 1
        assert all(expected.values())
        return await real_retire(repository, run, selection, **kwargs)

    def capture_after_actual_write(tx):
        assert checkpoint == {}
        checkpoint["snapshot"] = _snapshot_in_uow(tx)
        checkpoint["final_grant"] = tuple(tx.exec_driver_sql(
            "SELECT consumed_at,revoked_at FROM authentication_grants WHERE id=?",
            (str(case.run.recovery_grant_id),),
        ).one())
        checkpoint["epoch"] = tx.exec_driver_sql(
            "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
            "WHERE household_id=? AND owner_subject_id=?",
            (case.run.scope.household_id, case.run.scope.owner_subject_id),
        ).scalar_one()
        checkpoint["replacement_count"] = tx.exec_driver_sql(
            "SELECT count(*) FROM webauthn_credentials WHERE id=?",
            (case.run.reservation.reserved_credential_id,),
        ).scalar_one()
        checkpoint["receipt_count"] = tx.exec_driver_sql(
            "SELECT count(*) FROM owner_lockout_retirement_receipts WHERE run_id=?",
            (str(case.run_id),),
        ).scalar_one()
        checkpoint["recovery_challenge"] = tx.exec_driver_sql(
            "SELECT consumed_at FROM webauthn_challenges WHERE id=?",
            (case.run.reservation.registration_challenge_id,),
        ).scalar_one()
        raise primary

    def replace_then_fail(tx, kind, original, updates):
        # Always forward real full-row CAS and readback before any injection.
        result = real_replace(tx, kind, original, updates)
        assert dict(result) == {**original, **updates}
        seen[kind] += 1
        writes[kind] += int(bool(updates))
        assert seen[kind] <= expected[kind]
        if boundary == kind and seen[kind] == expected[kind]:
            assert writes[kind] > 0
            capture_after_actual_write(tx)
        return result

    def insert_then_fail(tx, table, values):
        result = real_insert(tx, table, values)
        assert table == "owner_lockout_retirement_receipts"
        if boundary == "receipt_insert":
            assert seen == expected and all(writes.values())
            capture_after_actual_write(tx)
        return result

    custody = owner_custody_for(case.factory)
    require_owner_observation(custody)
    start = len(custody["originals"])
    with monkeypatch.context() as injection:
        injection.setattr(SqlOwnerLockoutRepository, "retire_prior_owner_authority_in_uow", observe_actual_selection)
        injection.setattr(lockout_sql, "_replace_member_in_tx", replace_then_fail)
        injection.setattr(lockout_sql, "_insert_evidence_in_tx", insert_then_fail)
        with pytest.raises(RuntimeError) as caught:
            await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
        assert caught.value is primary
    failed_original = _require_one_finish_original(custody, start, "rolled_back")
    assert checkpoint and checkpoint["snapshot"] != before
    assert checkpoint["final_grant"][0] == utc_storage(case.clock.now())
    assert checkpoint["recovery_challenge"] == utc_storage(case.clock.now())
    assert checkpoint["epoch"] == 1 and checkpoint["replacement_count"] == 0
    assert checkpoint["receipt_count"] == int(boundary == "receipt_insert")
    if boundary != "receipt_insert":
        assert seen[boundary] == expected[boundary] and writes[boundary] > 0
    assert case.replacement_insert_calls == 0 and case.factor_validation_calls == 2
    # No observer opens until the failed exact original is fully released.
    assert await _canonical_await(case.factory, case.snapshot()) == before
    assert await _preservation_observation(case) == controls
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    final_grant = await _canonical_await(case.factory, _canonical_sql(
        case.factory, lambda tx: tuple(tx.exec_driver_sql(
            "SELECT consumed_at,revoked_at FROM authentication_grants WHERE id=?",
            (str(case.run.recovery_grant_id),),
        ).one()),
    ))
    assert final_grant == (None, None)
    # Same durable run/factors/candidate; no new reservation, factor verification
    # producer, recovery code, presence receipt, fake receipt or compensating SQL.
    start = len(custody["originals"])
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    retried_original = _require_one_finish_original(custody, start, "committed")
    assert retried_original is not failed_original
    assert result.state == "replacement_committed" and result.revision == 4
    await _canonical_await(case.factory, _require_committed_preservation(case, controls, dict(before)))
    assert case.factor_validation_calls == 4 and case.replacement_insert_calls == 1
```

## tests/integration/storage/test_owner_lockout_record_boundaries.py

```python
from __future__ import annotations

import hashlib
from uuid import UUID
import pytest
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import SqlWebAuthnChallengeRepository
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import (
    SqlOwnerLockoutRepository, _member_from_row, _select_prior_in_tx,
)
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.owner_lockout_records import MAX_GENERATION, RetirementSnapshot
from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


async def _snapshot(case):
    return await _canonical_await(case.factory, _canonical_sql(case.factory, _snapshot_in_uow))


async def _finish(case):
    return await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))


@pytest.mark.parametrize("damage", ["mac", "key", "projection"])
async def test_real_run_loader_rejects_tamper_before_finish_effects(lockout_case, damage):
    case = lockout_case
    async def confirm():
        async with owner_original(case.factory) as original:
            assert await original.owner_lockout.load_in_uow(case.run_id) == case.run
            await original.rollback()
    await _canonical_await(case.factory, confirm())
    def damage_row(tx):
        row = dict(tx.exec_driver_sql(
            "SELECT * FROM owner_lockout_runs WHERE id=?", (str(case.run_id),),
        ).mappings().one())
        if damage == "mac":
            column, value = "integrity_hmac", bytes([row["integrity_hmac"][0] ^ 1]) + row["integrity_hmac"][1:]
        elif damage == "key":
            column, value = "integrity_key_id", "wrong-record-key"
        else:
            row["owner_generation"] += 1
            values = {key: value for key, value in row.items()
                      if key not in {"integrity_key_id", "integrity_hmac"}}
            key, digest = case.authenticator.seal("auth.owner-lockout.run.v1", values)
            assert tx.exec_driver_sql(
                "UPDATE owner_lockout_runs SET owner_generation=?,integrity_key_id=?,integrity_hmac=? WHERE id=?",
                (row["owner_generation"], key, digest, str(case.run_id)),
            ).rowcount == 1
            return
        assert column in {"integrity_hmac", "integrity_key_id"}
        assert tx.exec_driver_sql(
            f"UPDATE owner_lockout_runs SET {column}=? WHERE id=?", (value, str(case.run_id)),
        ).rowcount == 1
    await _canonical_await(case.factory, _canonical_sql(case.factory, damage_row, commit=True))
    before = await _snapshot(case)
    expected = "owner_lockout_run_projection_mismatch" if damage == "projection" else "owner_lockout_record_authentication_failed"
    with pytest.raises(PermissionError, match=f"^{expected}$"):
        await _finish(case)
    assert await _snapshot(case) == before
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    assert case.factor_validation_calls == 0 and case.replacement_insert_calls == 0


def _seed_total_members(tx, case, total):
    packed = _select_prior_in_tx(tx, case.scope)
    assert 0 < len(packed) < total
    template = dict(tx.exec_driver_sql(
        "SELECT * FROM webauthn_credentials WHERE id=?", (str(case.old_id),),
    ).mappings().one())
    columns = tuple(sorted(template))
    statement = "INSERT INTO webauthn_credentials (" + ",".join(columns) + ") VALUES (" + ",".join("?" for _ in columns) + ")"
    for index in range(total - len(packed)):
        credential = b"capacity-only-public-id-" + str(index).encode()
        row = {**template, "id": str(UUID(int=200000 + index)),
               "credential_id_bytes": credential, "credential_id_sha256": hashlib.sha256(credential).digest()}
        assert tx.exec_driver_sql(statement, tuple(row[name] for name in columns)).rowcount == 1
    return len(packed)


async def _snapshot_probe(case, *, expected, prepare, recovery_generation=1, inspect=None):
    durable_before = await _snapshot(case)
    assert dict(durable_before)["owner_lockout_runs"] == ()
    assert dict(durable_before)["owner_lockout_retirement_snapshots"] == ()
    probe_id = UUID(int=190000)
    async def invoke():
        async with owner_original(case.factory) as original:
            positive = await original.owner_lockout.snapshot_prior_owner_authority_in_uow(
                case.scope, run_id=probe_id, recovery_generation=1,
            )
            assert positive.members
            await original.run_sync(prepare)
            if inspect is not None:
                await original.run_sync(inspect)
            staged = await original.run_sync(_snapshot_in_uow)
            with pytest.raises(PermissionError, match=f"^{expected}$"):
                await original.owner_lockout.snapshot_prior_owner_authority_in_uow(
                    case.scope, run_id=probe_id, recovery_generation=recovery_generation,
                )
            assert await original.run_sync(_snapshot_in_uow) == staged
            await original.rollback()
        outcome = original.transaction_outcome
        assert outcome is not None and outcome.state == "rolled_back"
        assert outcome.exit_complete and original.terminal_release_complete
    await _canonical_await(case.factory, invoke())
    assert await _snapshot(case) == durable_before


@pytest.mark.parametrize("lockout_case", ["snapshot_probe"], indirect=True)
@pytest.mark.parametrize("total,expected", [
    (4097, "owner_lockout_member_limit_exceeded"),
    (4091, "owner_lockout_retirement_capacity_exceeded"),
    (2048, "owner_lockout_retirement_capacity_exceeded"),
], ids=["sql-member-limit", "six-artifact-slots", "receipt-byte-capacity"])
async def test_sql_snapshot_capacity_rejects_without_run_or_factor_effects(lockout_case, total, expected):
    case = lockout_case
    def inspect(tx):
        if total == 4097:
            # The actual selector itself is the truncation oracle below.
            return
        packed = _select_prior_in_tx(tx, case.scope)
        assert len(packed) == total
        if total == 2048:
            members = tuple(sorted(
                (_member_from_row(kind, dict(row), case.authenticator) for kind, row in packed),
                key=lambda member: (member.kind, member.locator),
            ))
            probe = RetirementSnapshot(
                schema_version="tuntun.owner-lockout.retirement-snapshot.v1",
                run_id=str(UUID(int=190000)), scope=case.scope, recovery_generation=1,
                members=members, preserved_owner_state_commitment="a" * 64,
            )
            assert total + 6 <= 4096 and len(probe.canonical()) <= 1048576
    await _snapshot_probe(case, expected=expected,
                          prepare=lambda tx: _seed_total_members(tx, case, total), inspect=inspect)


@pytest.mark.parametrize("lockout_case", ["snapshot_probe"], indirect=True)
@pytest.mark.parametrize("generation", [9007199254740991, 9223372036854775807], ids=["canonical-max", "sql-int64-max"])
async def test_sql_epoch_boundary_rejects_before_snapshot_or_effects(lockout_case, generation):
    case = lockout_case
    def prepare(tx):
        assert tx.exec_driver_sql(
            "UPDATE owner_admin_recovery_epochs SET owner_admin_recovery_generation=? WHERE household_id=? AND owner_subject_id=?",
            (generation, case.scope.household_id, case.scope.owner_subject_id),
        ).rowcount == 1
    await _snapshot_probe(case, expected="owner_lockout_recovery_generation_overflow",
                          prepare=prepare, recovery_generation=generation)


@pytest.mark.parametrize("lockout_case", ["snapshot_probe"], indirect=True)
async def test_sql_selected_credential_cannot_cross_household_scope(lockout_case):
    case = lockout_case
    def prepare(tx):
        household = dict(tx.exec_driver_sql(
            "SELECT * FROM households WHERE id=?", (case.scope.household_id,),
        ).mappings().one())
        household["id"] = str(UUID(int=190001))
        columns = tuple(sorted(household))
        assert tx.exec_driver_sql(
            "INSERT INTO households (" + ",".join(columns) + ") VALUES (" + ",".join("?" for _ in columns) + ")",
            tuple(household[name] for name in columns),
        ).rowcount == 1
        assert tx.exec_driver_sql(
            "UPDATE webauthn_credentials SET household_id=? WHERE id=?", (household["id"], str(case.old_id)),
        ).rowcount == 1
        assert tx.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
    await _snapshot_probe(case, expected="owner_lockout_authority_cross_scope", prepare=prepare)


@pytest.mark.parametrize("lockout_case", ["overflow_canonical", "overflow_session"], indirect=True)
async def test_sql_version_overflow_denies_before_any_final_replacement_effect(lockout_case, monkeypatch):
    case = lockout_case
    calls = []
    consume = LocalAuthenticationService.consume_in_uow
    challenge = SqlWebAuthnChallengeRepository.consume_by_challenge_hash_in_uow
    retire = SqlOwnerLockoutRepository.retire_prior_owner_authority_in_uow
    async def observe_consume(service, original, *args, **kwargs):
        if service is case.services.authentication:
            calls.append("grant")
        return await consume(service, original, *args, **kwargs)
    async def observe_challenge(repository, *args, **kwargs):
        if any(original is repository._uow for original, _ in owner_custody_for(case.factory)["originals"]):
            calls.append("challenge")
        return await challenge(repository, *args, **kwargs)
    async def observe_retire(repository, *args, **kwargs):
        if any(original is repository._uow for original, _ in owner_custody_for(case.factory)["originals"]):
            calls.append("retire")
        return await retire(repository, *args, **kwargs)
    monkeypatch.setattr(LocalAuthenticationService, "consume_in_uow", observe_consume)
    monkeypatch.setattr(SqlWebAuthnChallengeRepository, "consume_by_challenge_hash_in_uow", observe_challenge)
    monkeypatch.setattr(SqlOwnerLockoutRepository, "retire_prior_owner_authority_in_uow", observe_retire)
    before = await _snapshot(case)
    with pytest.raises(PermissionError, match="^owner_lockout_authority_version_overflow$"):
        await _finish(case)
    assert await _snapshot(case) == before
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    assert calls == []
    assert case.replacement_insert_calls == 0
```

