"""Genuine offline family acceptance helpers; no synthetic authorization results."""

from __future__ import annotations

import base64
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_contracts.actions import ProfileActionDraft
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.identity_repositories import (
    SqlEnrollmentRepository,
    SqlProfileRepository,
)
from tuntun_core.api.auth_dtos import (
    BoundActionRequest,
    BoundPasskeyAssertionRequest,
    PasskeyAssertionApi,
)
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.domain.profile import CreateProfile, ProfileClass
from tuntun_core.services.actions.parameter_binding import profile_create_parameters
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.owner_lockout_family import OwnerLockoutFamilyQualificationGuard
from tuntun_core.services.auth.persistence import PreparedMutationRecord
from tuntun_core.services.auth.webauthn import WebAuthnCeremonyVerifier
from tuntun_core.services.transactions.installation_mutation_scope import (
    InstallationOwnedMutationScope,
)

from tests.fixtures.owner_lockout_custody import (
    owner_custody_for,
    owner_original,
    require_owner_observation,
)
from tests.integration.storage.test_installation_mutation_scope import _observe_lifecycle
from tests.integration.storage.test_owner_lockout_dpop import _prepared_login, _prove
from tests.integration.storage.test_production_owner_passkeys import _assertion
from tests.owner_lockout_support import (
    _canonical_await,
    _canonical_options_challenge,
    _canonical_sql,
)


async def qualified_family(case, monkeypatch):
    finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
    owner_auth = case.make_owner_login(qualify=True)
    verified = []
    qualified = await _prove(
        case, monkeypatch, finished, key, session, owner_auth, verified_results=verified
    )
    assert len(verified) == 1
    assert qualified.run.state == "replacement_login_verified" and qualified.run.revision == 5
    assert qualified.run.scope.execution_provenance == "offline_fixture"
    assert qualified.run.candidate is not None
    context = OwnerRequestContext(principal=verified[0].principal)
    assert context.principal.admin_session_id == UUID(qualified.receipt.login_admin_session_id)
    assert str(context.principal.subject_id) == qualified.run.scope.owner_subject_id
    scope = case.services.enrollment_mutations.mutation_scope
    assert type(scope) is InstallationOwnedMutationScope
    guard = case.services.profiles._lockout_family
    assert type(guard) is OwnerLockoutFamilyQualificationGuard
    assert case.services.enrollments._lockout_family is guard
    scope.require_uow_factory(case.factory)
    guard.require_uow_factory(case.factory)
    return SimpleNamespace(case=case, auth=owner_auth, context=context, qualified=qualified)


async def read_grant(case, grant_id):
    def read(tx):
        row = (
            tx.exec_driver_sql(
                "SELECT id,household_id,subject_id,binding_json,binding_hmac_key_id,binding_hmac,"
                "assurance,assurance_source,subject_authority_generation,issued_at,expires_at,"
                "consumed_at,revoked_at FROM authentication_grants WHERE id=?",
                (str(grant_id),),
            )
            .mappings()
            .one()
        )
        return tuple(sorted(dict(row).items()))

    return dict(await _canonical_await(case.factory, _canonical_sql(case.factory, read)))


async def fresh_passkey_grant(ready, monkeypatch, draft, *, sign_count):
    case, context = ready.case, ready.context
    principal = context.principal
    candidate = ready.qualified.run.candidate
    assert candidate is not None
    assert type(sign_count) is int and sign_count >= 2

    async def prepare():
        now = case.clock.now()
        proposal_context = ProposalContext(
            household_id=principal.household_id,
            subject_id=principal.subject_id,
            actor_subject_id=principal.subject_id,
            session_id=principal.admin_session_id,
            turn_id=uuid4(),
        )
        async with owner_original(case.factory) as original:
            assert await ready.auth.require_current_in_uow(original, context, now) == context
            source = await case.actions.sources.issue_in_uow(
                original, proposal_context, origin="admin"
            )
            case.actions.provenance.attach_local(
                draft, proposal_context, source_receipt_id=source, origin="admin"
            )
            staged = await case.actions.proposals.stage_in_uow(original, draft, proposal_context)
            binding = staged.validated.binding
            assert binding.subject_id == principal.subject_id
            assert binding.session_id == principal.admin_session_id
            assert staged.validated.required_assurance == "passkey_verified"
            prepared_id = uuid4()
            record = PreparedMutationRecord(
                id=prepared_id,
                admin_session_id=principal.admin_session_id,
                proposal_id=binding.proposal_id,
                idempotency_key=binding.idempotency_key,
                owner_generation=principal.owner_generation,
                profile_version=principal.profile_version,
                session_version=principal.session_version,
                access_mode=principal.access_mode,
                lan_origin_generation=None,
                intent_commitment=case.actions.parameters.commit_private(
                    "test.owner-lockout.family-prepared.v1", canonical_bytes(draft)
                ),
                encrypted_display=case.prepared_display.seal(
                    "Isolated family writer acceptance",
                    prepared_mutation_id=prepared_id,
                    proposal_id=binding.proposal_id,
                    admin_session_id=principal.admin_session_id,
                ),
                state="open",
                grant_id=None,
                claim_id=None,
                provider_name=None,
                receipt_id=None,
                created_at=now,
                expires_at=min(staged.expires_at, now + timedelta(seconds=120)),
                executed_at=None,
            )
            assert await original.prepared_mutations.insert_once_in_uow(record, now=now) == record
            current_count = await original.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "SELECT sign_count FROM webauthn_credentials WHERE id=? AND revoked_at IS NULL",
                    (ready.qualified.receipt.replacement_credential_id,),
                ).scalar_one()
            )
            assert current_count == sign_count - 1
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.terminal_release_complete and original.transaction_outcome.exit_complete
        return staged, record

    staged, prepared = await _canonical_await(case.factory, prepare())
    options = await _canonical_await(
        case.factory,
        ready.auth.create_passkey_options(
            BoundActionRequest(
                prepared_mutation_id=prepared.id, idempotency_key=prepared.idempotency_key
            ),
            context,
        ),
    )
    signed = _assertion(
        private_key=ec.derive_private_key(79, ec.SECP256R1()),
        challenge=_canonical_options_challenge(options),
        user_handle=base64.b64decode(candidate.user_handle_b64),
        sign_count=sign_count,
        rp_id=case.relying_party.rp_id,
        origin=case.relying_party.origin,
    )
    assertion = PasskeyAssertionApi.model_validate_json(
        canonical_bytes(
            signed.model_copy(update={"credential_id_b64": candidate.credential_id_bytes_b64})
        ),
        strict=True,
    )
    assert assertion.signature_b64 == signed.signature_b64
    assert assertion.authenticator_data_b64 == signed.authenticator_data_b64
    assert assertion.client_data_json_b64 == signed.client_data_json_b64
    real_verify = WebAuthnCeremonyVerifier.verify_assertion
    verified = []

    def observe_verify(verifier, **kwargs):
        result = real_verify(verifier, **kwargs)
        assert result.user_verified
        assert result.credential_id == base64.b64decode(candidate.credential_id_bytes_b64)
        assert result.new_sign_count == sign_count
        verified.append(result)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "verify_assertion", observe_verify)
        grant = await _canonical_await(
            case.factory,
            ready.auth.verify_passkey_assertion(
                BoundPasskeyAssertionRequest(
                    prepared_mutation_id=prepared.id,
                    idempotency_key=prepared.idempotency_key,
                    assertion=assertion,
                ),
                context,
            ),
        )
    assert len(verified) == 1 and grant.expires_at > case.clock.now()
    row = await read_grant(case, grant.step_up_grant_id)
    assert row["consumed_at"] is row["revoked_at"] is None
    assert row["subject_id"] == str(principal.subject_id)
    assert row["household_id"] == str(principal.household_id)
    assert row["binding_json"] == canonical_bytes(staged.validated.binding)
    assert row["binding_hmac_key_id"] == case.binding_key_id
    assert len(row["binding_hmac"]) == 32
    assert row["assurance"] == "passkey_verified" and row["assurance_source"] == "passkey"
    assert (
        row["subject_authority_generation"]
        == ready.qualified.run.scope.subject_authority_generation
    )
    require_owner_observation(owner_custody_for(case.factory))
    return SimpleNamespace(staged=staged, prepared=prepared, grant=grant, row=row)


def profile_draft(ready):
    principal = ready.context.principal
    fields = SimpleNamespace(
        household_id=principal.household_id,
        subject_id=uuid4(),
        profile_class=ProfileClass.ADULT,
        guardian_id=None,
        display_label="Recovered owner family adult",
    )
    draft = ProfileActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="profile.create",
        resource_type="profile",
        resource_id=fields.subject_id,
        subject_id=fields.subject_id,
        profile_class=fields.profile_class.value,
        guardian_id=None,
        display_label=fields.display_label,
        parameters_commitment=ready.case.actions.parameters.commit_private(
            "action.parameters", canonical_mapping_bytes(profile_create_parameters(fields))
        ),
        uncertainty_micros=0,
        expires_at=ready.case.clock.now() + timedelta(seconds=120),
        idempotency_key=uuid4(),
    )
    return fields, draft


def profile_command(fields, prepared_grant):
    return CreateProfile(
        household_id=fields.household_id,
        subject_id=fields.subject_id,
        profile_class=fields.profile_class,
        guardian_id=fields.guardian_id,
        display_label=fields.display_label,
        action_binding=prepared_grant.staged.validated.binding,
    )


def observe_family_writer(ready, prepared_grant, patch, *, kind):
    assert kind in {"profile", "enrollment"}
    case = ready.case
    scope = case.services.enrollment_mutations.mutation_scope
    guard = case.services.profiles._lockout_family
    assert type(guard) is OwnerLockoutFamilyQualificationGuard
    assert case.services.enrollments._lockout_family is guard
    events, originals, leases, owners = _observe_lifecycle(case, scope, patch)
    consumed, qualifications, inserts, audits = [], [], [], []
    consume = LocalAuthenticationService.consume_in_uow
    qualify = OwnerLockoutFamilyQualificationGuard.require_lockout_recovery_qualified_in_uow
    profile_insert = SqlProfileRepository.insert
    enrollment_insert = SqlEnrollmentRepository.create
    append = AsyncAuditLedger.append
    commit = AsyncUnitOfWork.commit
    target_grant = prepared_grant.grant.step_up_grant_id

    def require_original(original):
        assert len(originals) == 1 and original is originals[0]
        assert scope.require_lease_in_uow(original) is leases[0]

    async def observe_consume(service, original, grant_id, binding):
        result = await consume(service, original, grant_id, binding)
        if service is case.services.authentication and grant_id == target_grant:
            require_original(original)
            assert binding == prepared_grant.staged.validated.binding
            assert result.grant_id == target_grant and result.binding == binding
            assert result.assurance is AssuranceLevel.PASSKEY_VERIFIED
            assert result.assurance_source == "passkey"
            consumed.append((original, result))
            events.append("grant_consumed")
        return result

    async def observe_qualify(service, original, **kwargs):
        result = await qualify(service, original, **kwargs)
        if service is guard:
            require_original(original)
            assert len(consumed) == 1 and consumed[0][0] is original
            assert kwargs["household_id"] == ready.context.principal.household_id
            assert kwargs["owner_subject_id"] == ready.context.principal.subject_id
            assert result == ready.qualified.receipt
            qualifications.append((original, result))
            events.append("qualified")
        return result

    async def observe_profile_insert(repository, profile):
        if kind == "profile":
            require_original(repository._uow)
            assert len(qualifications) == 1
        result = await profile_insert(repository, profile)
        if kind == "profile":
            inserts.append((repository._uow, profile))
            events.append("family_insert")
        return result

    async def observe_enrollment_insert(repository, command, auth, **kwargs):
        if kind == "enrollment":
            require_original(repository._uow)
            assert len(qualifications) == 1
            assert type(auth) is AuthContext and auth == consumed[0][1]
        result = await enrollment_insert(repository, command, auth, **kwargs)
        if kind == "enrollment":
            inserts.append((repository._uow, result))
            events.append("family_insert")
        return result

    async def observe_audit(ledger, original, draft, **kwargs):
        result = await append(ledger, original, draft, **kwargs)
        expected = "profile.created" if kind == "profile" else "identity.enrollment.requested"
        if draft.action_code == expected:
            require_original(original)
            assert len(inserts) == 1
            audits.append((original, draft, result))
            events.append("family_audit")
        return result

    async def observe_commit(original):
        if any(item is original for item in originals):
            require_original(original)
            assert len(audits) == 1
            events.append("commit")
        return await commit(original)

    patch.setattr(LocalAuthenticationService, "consume_in_uow", observe_consume)
    patch.setattr(
        OwnerLockoutFamilyQualificationGuard,
        "require_lockout_recovery_qualified_in_uow",
        observe_qualify,
    )
    patch.setattr(SqlProfileRepository, "insert", observe_profile_insert)
    patch.setattr(SqlEnrollmentRepository, "create", observe_enrollment_insert)
    patch.setattr(AsyncAuditLedger, "append", observe_audit)
    patch.setattr(AsyncUnitOfWork, "commit", observe_commit)
    return SimpleNamespace(
        events=events,
        originals=originals,
        leases=leases,
        owners=owners,
        consumed=consumed,
        qualifications=qualifications,
        inserts=inserts,
        audits=audits,
    )


def require_writer_released(case, observed, start):
    assert len(observed.originals) == len(observed.leases) == 1
    original = observed.originals[0]
    assert len(observed.consumed) == len(observed.qualifications) == len(observed.inserts) == 1
    assert len(observed.audits) == 1
    assert observed.events == [
        "lease_acquired",
        "allocated",
        "bound",
        "native_entry",
        "entered",
        "grant_consumed",
        "qualified",
        "family_insert",
        "family_audit",
        "commit",
        "close",
        "positive_close",
        "lease_exit",
        "lease_released",
    ]
    custody = owner_custody_for(case.factory)
    assert custody["originals"][start:] == [(original, observed.owners[0])]
    assert observed.owners[0] is not None and observed.owners[0].done()
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    require_owner_observation(custody)
