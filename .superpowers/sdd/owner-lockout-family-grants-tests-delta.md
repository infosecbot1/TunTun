# Complete genuine fresh-grant and family-writer test proposal

2026-09-25. Markdown source only; ROOT owns all Python edits/runs/native checks.
Apply the initial helper and profile module first. Enrollment follows below.

## Coordinated fixture edits

`family_activation_builder` owns early offline authority/required guard wiring,
real `IdentityLocalActionProvider` registration in `_compose_action_surfaces`, and
that coordinator's use of `services.enrollment_mutations.mutation_scope`.
This proposal owns the following additions to `tests/owner_lockout_support.py`.
`PreparedMutationDisplayCipher` is already imported there.

Immediately after the existing `_compose_action_surfaces(...)` call, before the
first `owner_original(factory)` allocation, add:

```python
        prepared_display = PreparedMutationDisplayCipher(
            keys.profile.root_key,
            source_key_id=keys.profile.key_id,
            household_id=HOUSEHOLD_ID,
        )
```

In the existing `record_probe == "reservation_inputs"` `SimpleNamespace` yield,
add these fields alongside `services=services`:

```python
                actions=actions,
                prepared_display=prepared_display,
```

In `tests/integration/storage/test_owner_lockout_dpop.py`, extend `_prove`'s
signature only with the optional test observation list:

```python
async def _prove(
    case, monkeypatch, finished, key, session, service, *, previous=None, verified_results=None
):
```

After its existing final `_only_proof_changes(...)` assertion and immediately
before its unchanged `return committed`, add:

```python
    if verified_results is not None:
        verified_results.append(result)
```

Every genuine `_prove` assertion remains; the optional list observes the actual
returned principal and nonce without creating a principal or authorization result.

## Complete initial helper module

New `tests/fixtures/owner_lockout_family.py`:

```python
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
from tuntun_contracts.policy import AssuranceLevel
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
from tests.owner_lockout_support import _canonical_await, _canonical_options_challenge, _canonical_sql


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
        row = tx.exec_driver_sql(
            "SELECT id,household_id,subject_id,binding_json,binding_hmac_key_id,binding_hmac,"
            "assurance,assurance_source,subject_authority_generation,issued_at,expires_at,"
            "consumed_at,revoked_at FROM authentication_grants WHERE id=?",
            (str(grant_id),),
        ).mappings().one()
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
    assert row["subject_authority_generation"] == ready.qualified.run.scope.subject_authority_generation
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
            assert len(qualifications) == 1 and auth is consumed[0][1]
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
        events=events, originals=originals, leases=leases, owners=owners,
        consumed=consumed, qualifications=qualifications, inserts=inserts, audits=audits,
    )


def require_writer_released(case, observed, start):
    assert len(observed.originals) == len(observed.leases) == 1
    original = observed.originals[0]
    assert len(observed.consumed) == len(observed.qualifications) == len(observed.inserts) == 1
    assert len(observed.audits) == 1
    assert observed.events == [
        "lease_acquired", "allocated", "bound", "native_entry", "entered",
        "grant_consumed", "qualified", "family_insert", "family_audit", "commit",
        "close", "positive_close", "lease_exit", "lease_released",
    ]
    custody = owner_custody_for(case.factory)
    assert custody["originals"][start:] == [(original, observed.owners[0])]
    assert observed.owners[0] is not None and observed.owners[0].done()
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    require_owner_observation(custody)
```

The helper's fixture-only producer does not claim a public family HTTP route.
The real proposal repository revalidates the current admin session and the real
prepared repository requires the exact admin proposal before insertion. The real
WebAuthn service produces the grant; its authentic local consumer checks the grant
binding/HMAC and current subject when the family writer consumes it.

## Complete initial profile positive module

New `tests/integration/storage/test_owner_lockout_family_profile.py`:

```python
from __future__ import annotations

import pytest
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.fixtures.owner_lockout_family import (
    fresh_passkey_grant,
    observe_family_writer,
    profile_command,
    profile_draft,
    qualified_family,
    read_grant,
    require_writer_released,
)
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def test_genuine_phase5_fresh_passkey_creates_profile_in_one_owned_writer(
    lockout_case, monkeypatch
):
    case = lockout_case
    ready = await qualified_family(case, monkeypatch)
    fields, draft = profile_draft(ready)
    prepared = await fresh_passkey_grant(ready, monkeypatch, draft, sign_count=2)
    command = profile_command(fields, prepared)
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])
    with monkeypatch.context() as patch:
        observed = observe_family_writer(ready, prepared, patch, kind="profile")
        profile = await _canonical_await(
            case.factory,
            case.services.mutations.create_profile(command, prepared.grant.step_up_grant_id),
        )
        require_writer_released(case, observed, start)
        assert observed.inserts[0][1] is profile
    assert profile.id == command.subject_id and profile.household_id == command.household_id
    assert profile.profile_class is command.profile_class
    assert profile.active and profile.version == profile.authority_generation == 1
    after_grant = await read_grant(case, prepared.grant.step_up_grant_id)
    assert after_grant == {**prepared.row, "consumed_at": utc_storage(case.clock.now())}

    async def read():
        async with owner_original(case.factory) as original:
            stored = await original.profiles.get_scoped(command.household_id, command.subject_id)
            qualified = await original.owner_lockout.require_current_qualification_in_uow(
                ready.qualified.run.scope, now=case.clock.now()
            )
            await original.rollback()
        assert original.terminal_release_complete and original.transaction_outcome.exit_complete
        return stored, qualified

    stored, qualification = await _canonical_await(case.factory, read())
    assert stored == profile and qualification == ready.qualified.receipt
    assert ready.qualified.run.scope.execution_provenance == "offline_fixture"
```

ROOT's initial finite command, under the existing native scratch/process-group
supervisor (new `scope_scratch` path as in custody tests):

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp="$scope_scratch/family-profile" tests/integration/storage/test_owner_lockout_family_profile.py
```

No helper/test code above has been imported, executed or formatted by this agent.

## Complete enrollment action-coordinator positive

This module deliberately targets the already-current owner profile for FACE
enrollment, minimizing unrelated setup while exercising the actual guarded
enrollment writer. Its consent is newly issued through the real consent service
using a separate genuine fresh passkey grant (counter 2). Enrollment then obtains
its own action-bound grant (counter 3). No consent or authorization row is seeded.

Requires `family_activation_builder`'s original-fixture registration of
`IdentityLocalActionProvider` and shared custody scope. It does not call the
direct enrollment entry with a staged binding, and does not mutate provider
registration/facades after fixture activation.

New `tests/integration/storage/test_owner_lockout_family_enrollment.py`:

```python
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.actions import ConsentActionDraft, IdentityActionDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.domain.profile import ConsentPurpose, GrantConsent
from tuntun_core.services.actions.parameter_binding import (
    consent_parameters,
    enrollment_request_parameters,
)
from tuntun_core.services.actions.providers.identity import IdentityLocalActionProvider
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.fixtures.owner_lockout_family import (
    fresh_passkey_grant,
    observe_family_writer,
    qualified_family,
    read_grant,
    require_writer_released,
)
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]


async def _current_owner_and_face(case, ready):
    principal = ready.context.principal

    async def read():
        async with owner_original(case.factory) as original:
            owner = await original.profiles.get_scoped(principal.household_id, principal.subject_id)
            latest = await original.consent_receipts.latest_for_update(owner.id, ConsentPurpose.FACE)
            await original.rollback()
        assert original.terminal_release_complete and original.transaction_outcome.exit_complete
        return owner, latest

    return await _canonical_await(case.factory, read())


async def _grant_current_owner_face(case, ready, monkeypatch):
    owner, latest = await _current_owner_and_face(case, ready)
    fields = SimpleNamespace(
        subject_id=owner.id,
        actor_id=ready.context.principal.subject_id,
        purpose=ConsentPurpose.FACE,
        expected_latest_receipt_id=None if latest is None else latest.id,
        guardian_generation=None,
        policy_version="phase1-v1",
        disclosure_version="phase1-disclosure-v1",
    )
    draft = ConsentActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="consent.grant",
        resource_type="consent",
        resource_id=owner.id,
        subject_id=owner.id,
        purpose=fields.purpose.value,
        expected_latest_receipt_id=fields.expected_latest_receipt_id,
        guardian_generation=None,
        policy_version=fields.policy_version,
        disclosure_version=fields.disclosure_version,
        parameters_commitment=case.actions.parameters.commit_private(
            "action.parameters", canonical_mapping_bytes(consent_parameters(fields))
        ),
        uncertainty_micros=0,
        expires_at=case.clock.now() + timedelta(seconds=120),
        idempotency_key=uuid4(),
    )
    prepared = await fresh_passkey_grant(ready, monkeypatch, draft, sign_count=2)
    command = GrantConsent(
        subject_id=fields.subject_id,
        actor_id=fields.actor_id,
        purpose=fields.purpose,
        expected_latest_receipt_id=fields.expected_latest_receipt_id,
        guardian_generation=None,
        policy_version=fields.policy_version,
        disclosure_version=fields.disclosure_version,
        action_binding=prepared.staged.validated.binding,
    )
    receipt = await _canonical_await(
        case.factory,
        case.services.mutations.grant_consent(command, prepared.grant.step_up_grant_id),
    )
    assert receipt.granted and receipt.subject_id == receipt.actor_id == owner.id
    assert receipt.purpose is ConsentPurpose.FACE
    consumed = await read_grant(case, prepared.grant.step_up_grant_id)
    assert consumed == {**prepared.row, "consumed_at": utc_storage(case.clock.now())}
    if receipt.created_at > case.clock.now():
        # The real consent service may order a replacement receipt one
        # microsecond after the previous receipt. Advance, never backdate it.
        case.clock.advance(receipt.created_at - case.clock.now())
    owner, latest = await _current_owner_and_face(case, ready)
    assert latest == receipt

    async def authenticate_consent():
        async with owner_original(case.factory) as original:
            actual = await case.services.consents.require_current_in_uow(
                original, owner.id, ConsentPurpose.FACE, case.clock.now()
            )
            await original.rollback()
        assert original.terminal_release_complete and original.transaction_outcome.exit_complete
        return actual

    assert await _canonical_await(case.factory, authenticate_consent()) == receipt
    return owner, receipt


async def test_genuine_phase5_fresh_passkey_enrolls_through_actual_local_action_coordinator(
    lockout_case, monkeypatch
):
    case = lockout_case
    ready = await qualified_family(case, monkeypatch)
    owner, consent = await _grant_current_owner_face(case, ready, monkeypatch)
    fields = SimpleNamespace(
        subject_id=owner.id,
        modality="face",
        expected_profile_version=owner.version,
        expected_consent_receipt_id=consent.id,
        reenrollment_days=180,
    )
    draft = IdentityActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="identity.enroll",
        resource_type="identity",
        resource_id=owner.id,
        subject_id=owner.id,
        modality=fields.modality,
        expected_profile_version=fields.expected_profile_version,
        expected_consent_receipt_id=fields.expected_consent_receipt_id,
        reenrollment_days=fields.reenrollment_days,
        parameters_commitment=case.actions.parameters.commit_private(
            "action.parameters", canonical_mapping_bytes(enrollment_request_parameters(fields))
        ),
        uncertainty_micros=0,
        expires_at=case.clock.now() + timedelta(seconds=120),
        idempotency_key=uuid4(),
    )
    prepared = await fresh_passkey_grant(ready, monkeypatch, draft, sign_count=3)
    custody = owner_custody_for(case.factory)
    start = len(custody["originals"])
    providers = []
    external_calls = list(case.actions.endpoint.calls)
    provider_execute = IdentityLocalActionProvider.execute_in_uow
    with monkeypatch.context() as patch:
        observed = observe_family_writer(ready, prepared, patch, kind="enrollment")

        async def observe_provider(provider, original, proposal, auth):
            assert provider._enrollments is case.services.enrollments
            assert original is observed.originals[0]
            assert proposal == prepared.staged.validated
            assert auth is observed.consumed[0][1]
            result = await provider_execute(provider, original, proposal, auth)
            providers.append((original, result))
            return result

        patch.setattr(IdentityLocalActionProvider, "execute_in_uow", observe_provider)
        receipt = await _canonical_await(
            case.factory,
            case.actions.coordinator.execute(
                prepared.staged.proposal_id, prepared.grant.step_up_grant_id
            ),
        )
        require_writer_released(case, observed, start)
        assert len(providers) == 1 and providers[0][0] is observed.originals[0]
        session = observed.inserts[0][1]
        assert providers[0][1].enrollment_id == session.id
        assert providers[0][1].receipt == receipt
    assert receipt.outcome == "executed"
    assert session.state == "requested" and session.subject_id == owner.id
    assert session.consent_receipt_id == consent.id
    assert case.actions.endpoint.calls == external_calls
    after_grant = await read_grant(case, prepared.grant.step_up_grant_id)
    assert after_grant == {**prepared.row, "consumed_at": utc_storage(case.clock.now())}

    async def read_durable():
        async with owner_original(case.factory) as original:
            await case.actions.coordinator.require_durable_acceptance_in_uow(
                original,
                proposal_id=prepared.staged.proposal_id,
                grant_id=prepared.grant.step_up_grant_id,
                claim_id=None,
                provider_name=None,
                receipt=receipt,
            )
            row = await original.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT id,subject_id,auth_receipt_id,consent_receipt_id,state "
                        "FROM enrollment_sessions WHERE id=?",
                        (str(session.id),),
                    ).one()
                )
            )
            qualification = await original.owner_lockout.require_current_qualification_in_uow(
                ready.qualified.run.scope, now=case.clock.now()
            )
            await original.rollback()
        assert original.terminal_release_complete and original.transaction_outcome.exit_complete
        return row, qualification

    row, qualification = await _canonical_await(case.factory, read_durable())
    assert row == (
        str(session.id), str(owner.id), str(prepared.grant.step_up_grant_id),
        str(consent.id), "requested",
    )
    assert qualification == ready.qualified.receipt
    assert ready.qualified.run.scope.execution_provenance == "offline_fixture"
```

ROOT's second finite command under the same existing native supervisor:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp="$scope_scratch/family-enrollment" tests/integration/storage/test_owner_lockout_family_enrollment.py
```

Both modules count originals only after their genuine grant preparation is
complete. The family operation itself gets one raw factory call, one exact owned
original, one live lease, one actual grant consumption, one real qualification
guard result, one family insert/audit, and one explicit coordinator commit before
positive native close and lease exit. Later readback is test observation outside
that operation. There is no inserted qualification, unsigned consent, retired
grant reuse, synthetic passkey factor, allow guard, invented principal or public
HTTP family mapper claim.
