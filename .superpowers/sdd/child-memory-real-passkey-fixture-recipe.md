# Child memory real-passkey integration fixture recipe

2026-09-20. This is a read-only construction note for the next child-memory decision slice. It makes no production, test, schema, dependency, runtime, credential, network, listener, service, or Git change. The only repository change for this task is this document.

## Outcome

The smallest honest integration test is a composition of two existing test patterns, not an extension of either one in isolation:

- `tests/integration/storage/test_owner_profile_mutations.py` supplies the real owner admin session, production `ProductionOwnerPasskeyAuthService`, ephemeral P-256 authenticator, persisted WebAuthn challenge, real `authentication_grants` row, and `MutationCoordinator.execute` path.
- `tests/integration/memory/test_child_memory_proposal_authority.py` supplies the production-signed provider response receipt, actual `AssistantProposalStager.stage`, K2/N1 memory proposal, and HMAC-verified frozen child authority capture.

The target success path must be:

```text
ephemeral P-256 fixture key
  -> seeded production WebAuthn credential + real owner admin session authority
  -> ProductionOwnerPasskeyAuthService.create_passkey_options
  -> fixture signs the returned challenge
  -> ProductionOwnerPasskeyAuthService.verify_passkey_assertion
  -> committed authentication_grants row (unconsumed, passkey/passkey_verified)
  -> MutationCoordinator.execute
  -> ActionMutationCoordinator.execute_in_uow
  -> LocalAuthenticationService.consume_in_uow
  -> ActionExecutor.prepare_in_uow
  -> MemoryLocalActionProvider.execute_in_uow
  -> LocalMemoryProposalService.decide_in_uow
  -> one outer UoW commit
```

Only the authenticator is simulated. The verifier, challenge snapshot/HMAC, credential lookup, grant insertion, grant consumption, coordinator, provider registry, local provider, memory decision, receipt, audit, and transaction are production implementations.

### Symbol status

The reusable helper and composition names in the tables below exist now. `MemoryLocalActionProvider`, `LocalMemoryProposalService.decide_in_uow`, `MemoryDecisionActionMapper`, `MemoryApproveIntent`, `PreparedMutation.prepared_review`, and `MemoryActionDraft.child_decision_evidence` are proposed source names from the accepted implementation design and are not present at inspection time. They are ordinary deliverables of the next source slice, not existing fixtures.

Beyond those planned writer/mapper/review APIs, one additional production-facing fixture seam is still undefined: there is no accepted issuer/result that returns the plaintext opaque `ApprovalHandle` for a staged proposal while persisting its resolvable server-side mapping. The final section isolates that seam. The immutable record-version-authority table name is likewise not yet defined, so the recipe does not invent one.

## Helpers that are safe to reuse

From `tests/integration/storage/test_production_owner_passkeys.py` (imported as `passkeys` by the owner mutation test):

| Helper | Use |
|---|---|
| `passkeys._seed_owner_and_passkey(engine, private_key)` | Seeds the owner subject, `current_owner_authority`, and a production-format WebAuthn credential containing the public half of the ephemeral P-256 key. It does not issue a step-up grant. |
| `passkeys._principal(household_id, owner_id)` | Builds the exact `AdminSessionPrincipal` expected by the owner boundary. |
| `passkeys._seed_admin_session(engine, principal)` | Persists the real admin-session row used by owner authority revalidation. |
| `passkeys._seed_webauthn_session_authority(engine, principal)` | Binds that admin session to the seeded current credential/version. |
| `passkeys._assertion(...)` | Simulates only the external authenticator response and signs server-returned challenge bytes with ECDSA P-256/SHA-256. Server verification remains real. |
| `passkeys._unb64url(...)` and `passkeys._user_handle(...)` | Decode the server challenge and reproduce the seeded credential's opaque user handle. |
| `passkeys._RP_ID` and `passkeys._ORIGIN` | Keep the seeded credential, relying party, and assertion on one exact origin/RP tuple. |

From `tests/integration/storage/test_owner_profile_mutations.py` and its existing imports:

| Helper/symbol | Use |
|---|---|
| `Clock` | Use one clock for passkey, identity, action, memory, consent, and owner mutation composition. It returns `passkeys._NOW` and provides `monotonic()`. |
| `build_task1_sqlcipher_uow_factory` | Builds the shared SQLCipher UoW factory. |
| `build_task1_identity_container(..., action_authorities_installed=True)` | Supplies the real `LocalAuthenticationService`, consent service, policy service, audit service, and identity repository facades. |
| `build_sqlcipher_action_memory_runtime` | Supplies the real proposal stager, action proposal service, action coordinator/executor, memory service, provider-response verifier, receipt factory, audit ledger, and shared provider registry. The next slice must register `MemoryLocalActionProvider` in this builder. |
| `build_owner_profile_mutation_runtime` | Today builds the real owner auth ports and one `MutationCoordinator`. Extend or compatibly rename it; the test must take `owner.auth.step_up` and `owner.mutations` from this returned production composition. |
| `build_sqlcipher_lifecycle_external_action_provider` plus `install_lifecycle_external_action_provider` | Required today because `build_owner_profile_mutation_runtime` checks the lifecycle provider set. It is composition scaffolding, not the child-memory execution provider. Use the same `_CompletingManagedBackupCatalog`, `_profile_export_verifier`, and `_profile_export_writer` fixtures as the existing test. |
| `BoundActionRequest`, `BoundPasskeyAssertionRequest`, `OwnerRequestContext`, `WebAuthnRelyingParty` | Exact request/context types used by the real ceremony. |

From `tests/integration/memory/test_child_memory_proposal_authority.py`:

| Helper/logic | Use |
|---|---|
| `_actual_provider_output` logic | Reuse the exact `RouteAuthorization`, `AssistantTurn`, `ValidatedAssistantOutput`, `OutputContext`, production receipt HMAC, and receipt-row shape, but parameterize it with the composed runtime's clock. Its current hard-coded `_NOW` cannot be imported unchanged. |
| `runtime.proposal_stager.stage(output, context)` | This is the required production staging call. It commits both `memory_proposals` and `memory_proposal_child_authorities`. |
| `_read_proposal_authority_rows` shape | Useful for checking the captured child, guardian, consent receipt, guardian generation, and child authority generation before preparation. |

From `tests/integration/storage/test_child_trial_consent.py`:

| Helper | Use |
|---|---|
| `_runtime_grant_command` | Builds a correctly parameter-committed `GrantConsent` command for `ConsentPurpose.CHILD_DURABLE_MEMORY`. |
| `_runtime_auth` | Permitted only as the explicit credential-boundary fixture for creating prerequisite consent. It must never be passed to memory decision code or used to create/stand in for the child-approval grant. |

### Helpers that must not appear in the success path

- `passkeys._seed_admin_session_and_grant`: directly inserts `authentication_grants` and bypasses the ceremony.
- `passkeys._seed_prepared_action`: directly inserts the action proposal and prepared mutation.
- `passkeys._prepared_action_binding`: constructs an unrelated backup binding.
- `passkeys._local_auth` or `passkeys._owner_service`: constructs a second isolated auth service instead of using the one shared by the production identity/action/owner composition.
- `tests/integration/memory/test_child_memory_proposal_authority.py::_auth`: hand-builds `AuthContext` and is intentionally only a negative/bypass fixture.
- `LocalCredentialBootstrapService.bootstrap_credential`, direct SQL grant insertion, direct `LocalMemoryProposalService.decide`, direct `SqlMemoryRepository.create`, or a fake provider/coordinator.

## Clock and guardian corrections

Do not import the existing `child_runtime` fixture wholesale. It is unsuitable for this test for two concrete reasons:

1. It creates an `adult` guardian, while the passkey fixture creates the real current `owner`. The child must point to the owner returned by `passkeys._seed_owner_and_passkey`.
2. It fixes `_NOW` at `2026-09-20T05:00Z`, while the passkey credential and principal helpers fix `passkeys._NOW` at `2026-09-05T12:00Z`. Mixing them makes the admin session expired and makes the provider receipt appear to come from the future.

Create every expiry, receipt timestamp, challenge, consent, proposal, and assertion from one `Clock()` instance. The existing `_insert_lifecycle_subject` helper is safe for the child row because its created time is earlier than `Clock.now()` and it encrypts the child profile with the same deterministic test keys.

## Prerequisite consent boundary

The integration assertion is guardian approval of a staged memory claim, not issuance of the prerequisite durable-memory consent. There is currently no owner mutation mapper/local provider that can run `consent.grant` through the owner WebAuthn coordinator. Requiring a second real consent ceremony would therefore expand the production slice.

Use this exact boundary:

```python
from tuntun_core.domain.profile import ConsentPurpose
from tests.integration.storage import test_child_trial_consent as consent_support

consent_command = consent_support._runtime_grant_command(
    keys,
    household_id=household_id,
    guardian_id=owner_id,
    child_id=child_id,
    purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
)
consent_receipt = await identity.identity_services.consents.grant(
    consent_command,
    consent_support._runtime_auth(consent_command, clock.now()),
)
assert (
    await identity.identity_services.consents.require_current(
        child_id,
        ConsentPurpose.CHILD_DURABLE_MEMORY,
        clock.now(),
    )
    == consent_receipt
)
```

This fixture simulates the credential boundary only. `ConsentService` still performs the real binding verification, current-guardian check, HMAC signing, append-only receipt persistence, and child current-pointer update. Assert that `authentication_grants` is still empty immediately after this setup. The later child-memory approval must create the first grant through the real WebAuthn ceremony.

If the source slice adds a production owner consent mapper/provider first, replace this setup with its own separate real ceremony. Do not silently present `_runtime_auth` as WebAuthn evidence.

## Precise setup sequence

1. Use the existing `migrated_database` fixture. It already creates a private disposable SQLCipher database and upgrades it to actual Alembic `head`; do not add another migration fixture.
2. Create `passkey_private_key = ec.generate_private_key(ec.SECP256R1())`.
3. Call `passkeys._seed_owner_and_passkey(...)`; build `principal = passkeys._principal(...)`, `context = OwnerRequestContext(principal=principal)`, then call `_seed_admin_session` and `_seed_webauthn_session_authority`.
4. Insert a K2 or N1 child with `guardian_id=owner_id`, `guardian_generation=1`, and `authority_generation=1`. Reuse `_insert_lifecycle_subject` with `profile_class` parameterized over `("k2", "n1")`.
5. Build one keys bundle, one `Clock`, one shared SQLCipher UoW factory, then one `Task1IdentityContainer` with `action_authorities_installed=True`.
6. Create the prerequisite `CHILD_DURABLE_MEMORY` receipt through the real consent service using the explicitly bounded synthetic credential context above.
7. Build one `ActionMemoryRuntime` against the same factory, keys, clock, and `identity.identity_services`. The production builder must have installed `MemoryLocalActionProvider` into its own `action_provider_registry` before returning.
8. Install the existing real lifecycle external provider because the current owner-runtime builder requires it.
9. Build the extended owner mutation runtime against the same factory, keys, clock, action-memory runtime, and exact `identity.identity_services.authentication` object. Assert `owner.auth.step_up is not None`; never instantiate a second auth service.
10. Create the provider output using the accepted child-authority helper logic, but use `clock.now()` for `RouteAuthorization.expires_at`, receipt `produced_at`, and proposal mapping. Persist the production-signed response receipt fixture, then call `actions.proposal_stager.stage(output, output_context)`.
11. Assert exactly one pending `memory_proposals` row and one matching `memory_proposal_child_authorities` row, and zero `memory_records` and `authentication_grants` rows.
12. Obtain the opaque `ApprovalHandle` from the production locator issuance seam described below, construct the exact accepted `MemoryApproveIntent`, and call `owner.mutations.prepare(context, intent, idempotency_key)`.
13. Assert the prepared action's ID, memory proposal reference, child target, guardian binding, review, and persisted prepared/action rows before starting WebAuthn.
14. Run the exact real passkey options/verify calls shown below; inspect the inserted grant before calling the coordinator.
15. Call `owner.mutations.execute(context, intent, idempotency_key, grant.step_up_grant_id)` once, inspect all terminal rows, then call it again with the same arguments and assert exact receipt equality and unchanged counts.

## Concrete ceremony and coordinator skeleton

All imports in the first block exist in the repository now. The second block contains accepted design names that are not implemented at inspection time; keep those names only if the source implementation lands them exactly.

Place this in a new adjacent file such as `tests/integration/storage/test_child_memory_owner_approval.py`. That makes the import of `Clock` from `test_owner_profile_mutations.py` valid and keeps the existing profile matrix focused. If appended to the existing file instead, reuse its local `Clock` class and omit that self-import.

```python
from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import Engine, event
from tuntun_contracts.actions import MemoryActionDraft
from tuntun_contracts.base import Sensitivity, canonical_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel
from tuntun_contracts.provider import RouteAuthorization
from tuntun_core.api.auth_dtos import BoundActionRequest, BoundPasskeyAssertionRequest
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.action_memory import (
    ActionMemoryRuntime,
    build_sqlcipher_action_memory_runtime,
    build_sqlcipher_lifecycle_external_action_provider,
    install_lifecycle_external_action_provider,
)
from tuntun_core.bootstrap.container import (
    build_task1_identity_container,
    build_task1_sqlcipher_uow_factory,
)
from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
from tuntun_core.domain.profile import ConsentPurpose
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
from tuntun_core.services.providers.output_validator import AssistantTurn
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys
from tests.integration.data_lifecycle.test_export_delete import (
    _CompletingManagedBackupCatalog,
    _insert_lifecycle_subject,
    _profile_export_verifier,
    _profile_export_writer,
)
from tests.integration.storage import test_child_trial_consent as consent_support
from tests.integration.storage import test_production_owner_passkeys as passkeys
from tests.integration.storage.conftest import MigratedDatabase
from tests.integration.storage.test_owner_profile_mutations import Clock

# Accepted design names, currently absent:
# from tuntun_core.api.memory_action_mapper import MemoryApproveIntent
# PreparedMutation.prepared_review
# MemoryActionDraft.child_decision_evidence
```

Use this clock-parameterized copy of the accepted provider-output fixture logic. It constructs exact production contract objects and a production-HMAC-signed receipt; it does not substitute a fake receipt verifier or stager:

```python
async def _actual_provider_output_at(
    *,
    runtime: ActionMemoryRuntime,
    engine: Engine,
    keys: Task1IdentityKeyBundle,
    household_id: UUID,
    child_id: UUID,
    consent_receipt_id: UUID,
    session_id: UUID,
    turn_id: UUID,
    now: datetime,
) -> tuple[ValidatedAssistantOutput, OutputContext]:
    route = RouteAuthorization(
        authorization_id=uuid4(),
        request_id=uuid4(),
        attempt_id=uuid4(),
        purpose="cloud_reasoning",
        household_id=household_id,
        subject_id=child_id,
        session_id=session_id,
        turn_id=turn_id,
        provider="openai",
        model="gpt-5.6-sol",
        request_commitment=commit_private(
            keys.action_parameters.root_key,
            keys.action_parameters.key_id,
            "test.request",
            b"request",
        ),
        max_input_bytes=32_000,
        max_input_units=8_000,
        privacy_receipt_id=uuid4(),
        consent_receipt_ids=(consent_receipt_id,),
        budget_reservation_id=uuid4(),
        maximum_sensitivity=Sensitivity.PERSONAL,
        expires_at=now + timedelta(minutes=5),
    )
    turn = AssistantTurn.model_validate(
        {
            "answer_text": "Okay",
            "answer_language": "en",
            "memory_proposals": (
                {
                    "kind": "remember_preference",
                    "subject_ref": "subject:current",
                    "category": "voice",
                    "key": "detail",
                    "value": "brief",
                    "confidence_micros": 900_000,
                    "reason": "asked",
                },
            ),
            "action_proposals": (),
            "uncertainty_micros": 100_000,
        }
    )
    response_commitment = commit_private(
        keys.receipt.root_key,
        keys.receipt.key_id,
        "provider.response.assistant-turn.v1",
        canonical_bytes(turn),
    )
    receipt = runtime.provider_response_receipts._build_receipt(  # type: ignore[attr-defined]
        route,
        response_commitment,
        now,
    )
    raw = engine.raw_connection()
    try:
        raw.execute("PRAGMA foreign_keys=OFF")
        raw.execute(
            "INSERT INTO provider_response_receipts "
            "(id,request_id,attempt_id,authorization_id,household_id,subject_id,session_id,"
            "turn_id,provider,model,output_schema_version,response_hmac_key_id,"
            "response_hmac_b64,receipt_hmac_key_id,receipt_hmac_b64,produced_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(receipt.receipt_id),
                str(receipt.request_id),
                str(receipt.attempt_id),
                str(receipt.authorization_id),
                str(receipt.household_id),
                str(receipt.subject_id),
                str(receipt.session_id),
                str(receipt.turn_id),
                receipt.provider,
                receipt.model,
                receipt.output_schema_version,
                receipt.response_commitment.key_id,
                receipt.response_commitment.value_b64,
                receipt.receipt_hmac_key_id,
                receipt.receipt_hmac_b64,
                utc_storage(receipt.produced_at),
            ),
        )
        raw.commit()
    finally:
        raw.close()
    return (
        ValidatedAssistantOutput(
            turn=turn,
            route=route,
            response_receipt=VerifiedProviderResponseReceipt(receipt),
        ),
        OutputContext(
            household_id=household_id,
            subject_id=child_id,
            session_id=session_id,
            turn_id=turn_id,
        ),
    )
```

The fixture setup is:

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("profile_class", ("k2", "n1"))
async def test_child_memory_approval_uses_real_owner_passkey_and_coordinator(
    migrated_database: MigratedDatabase,
    profile_class: str,
) -> None:
    passkey_private_key = ec.generate_private_key(ec.SECP256R1())
    household_id, owner_id = passkeys._seed_owner_and_passkey(
        migrated_database.engine,
        passkey_private_key,
    )
    principal = passkeys._principal(household_id, owner_id)
    context = OwnerRequestContext(principal=principal)
    passkeys._seed_admin_session(migrated_database.engine, principal)
    passkeys._seed_webauthn_session_authority(migrated_database.engine, principal)

    child_id = uuid4()
    with migrated_database.engine.begin() as connection:
        _insert_lifecycle_subject(
            connection,
            household_id=household_id,
            subject_id=child_id,
            profile_class=profile_class,
            guardian_id=owner_id,
            guardian_generation=1,
            authority_generation=1,
            version=1,
        )

    keys = task1_test_identity_keys()
    clock = Clock()
    factory = build_task1_sqlcipher_uow_factory(migrated_database.engine, clock, keys)
    try:
        identity = build_task1_identity_container(
            factory,
            clock,
            keys,
            action_authorities_installed=True,
        )

        consent_command = consent_support._runtime_grant_command(
            keys,
            household_id=household_id,
            guardian_id=owner_id,
            child_id=child_id,
            purpose=ConsentPurpose.CHILD_DURABLE_MEMORY,
        )
        consent_receipt = await identity.identity_services.consents.grant(
            consent_command,
            consent_support._runtime_auth(consent_command, clock.now()),
        )
        assert (
            await identity.identity_services.consents.require_current(
                child_id,
                ConsentPurpose.CHILD_DURABLE_MEMORY,
                clock.now(),
            )
            == consent_receipt
        )
        with migrated_database.engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT count(*) FROM authentication_grants"
            ).scalar_one() == 0

        actions = build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)), "budget-evidence-v1", clock
            ),
        )
        lifecycle = build_sqlcipher_lifecycle_external_action_provider(
            factory,
            clock,
            keys,
            receipts=actions.action_receipts,
            action_results=actions.action_results,
            memory_queries=actions.memory_queries,
            subject_revocations=identity.subject_revocation_cascade,
            backups=_CompletingManagedBackupCatalog(),
            profile_export_verifier=_profile_export_verifier(),
            profile_export_writer=_profile_export_writer(migrated_database.path.parent),
        )
        install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
        owner = build_owner_profile_mutation_runtime(
            household_id=household_id,
            async_uow_factory=factory,
            clock=clock,
            keys=keys,
            action_memory=actions,
            authentication=identity.identity_services.authentication,
            relying_party=WebAuthnRelyingParty(
                rp_id=passkeys._RP_ID,
                origin=passkeys._ORIGIN,
                rp_name="Tuntun",
            ),
        )
        authentication = owner.auth.step_up
        assert authentication is not None

        output, output_context = await _actual_provider_output_at(
            runtime=actions,
            engine=migrated_database.engine,
            keys=keys,
            household_id=household_id,
            child_id=child_id,
            consent_receipt_id=consent_receipt.id,
            session_id=uuid4(),
            turn_id=uuid4(),
            now=clock.now(),
        )
        staged = await actions.proposal_stager.stage(output, output_context)
        (memory_proposal_id,) = staged.memory_proposal_ids
        with migrated_database.engine.connect() as connection:
            authority = connection.exec_driver_sql(
                "SELECT subject_id,child_consent_receipt_id,guardian_id,"
                "guardian_generation,subject_authority_generation "
                "FROM memory_proposal_child_authorities WHERE proposal_id=?",
                (str(memory_proposal_id),),
            ).one()
            assert tuple(authority) == (
                str(child_id),
                str(consent_receipt.id),
                str(owner_id),
                1,
                1,
            )
            assert connection.exec_driver_sql(
                "SELECT count(*) FROM memory_records"
            ).scalar_one() == 0
            assert connection.exec_driver_sql(
                "SELECT count(*) FROM authentication_grants"
            ).scalar_one() == 0

        # The next line must come from the real opaque locator issuer. It is the
        # one unresolved seam; do not derive it from memory_proposal_id:
        # approval_id = issued_locator.approval_id
        # intent = MemoryApproveIntent(
        #     approval_id=approval_id,
        #     confirmed=True,
        # )
        # idempotency_key = uuid4()
        # prepared = await owner.mutations.prepare(context, intent, idempotency_key)
        # await _assert_and_execute_real_ceremony(...)
    finally:
        await factory.aclose()
```

The helper deliberately does not call `ProviderResponseReceiptService.record`, because that would require the unrelated live route-authorization, provider-call, usage-receipt, and budget graph. It uses the same accepted boundary as `test_child_memory_proposal_authority.py`: build the receipt with the composed production signer, persist the exact row, and require the real stager to reload and verify its HMAC, complete scope, and turn commitment.

Once the production locator seam supplies the real `MemoryApproveIntent`, the exact ceremony/coordinator suffix is:

```python
draft = prepared.proposal.draft
assert type(draft) is MemoryActionDraft
assert prepared.binding.proposal_id == draft.proposal_id
assert draft.proposal_id != memory_proposal_id
assert draft.proposal_id_ref == memory_proposal_id
assert draft.resource_id == memory_proposal_id
assert draft.subject_id == child_id
assert prepared.binding.subject_id == owner_id
assert prepared.binding.session_id == principal.admin_session_id
assert prepared.binding.resource_id == memory_proposal_id
# This child decision contract requires a fresh passkey. The generic registry's
# current PIN floor is an observation about today's incomplete composition, not
# the desired prepared child-action contract.
assert prepared.proposal.required_assurance == AssuranceLevel.PASSKEY_VERIFIED.value
assert prepared.prepared_review.child_profile_id == child_id
assert prepared.prepared_review.content.value == "brief"
assert prepared.prepared_review.approval_id == approval_id
review_json = prepared.prepared_review.model_dump_json()
assert str(consent_receipt.id) not in review_json
assert str(owner_id) not in review_json
assert str(memory_proposal_id) not in review_json
assert str(draft.proposal_id) not in review_json

options = await authentication.create_passkey_options(
    BoundActionRequest(
        prepared_mutation_id=prepared.id,
        idempotency_key=idempotency_key,
    ),
    context,
)
payload = json.loads(base64.b64decode(options.public_key_options_json_b64))
challenge = passkeys._unb64url(str(payload["challenge"]))
grant = await authentication.verify_passkey_assertion(
    BoundPasskeyAssertionRequest(
        prepared_mutation_id=prepared.id,
        idempotency_key=idempotency_key,
        assertion=passkeys._assertion(
            private_key=passkey_private_key,
            challenge=challenge,
            user_handle=passkeys._user_handle(household_id, owner_id),
        ),
    ),
    context,
)

with migrated_database.engine.connect() as connection:
    row = connection.exec_driver_sql(
        "SELECT household_id,subject_id,binding_json,assurance,assurance_source,"
        "subject_authority_generation,consumed_at FROM authentication_grants WHERE id=?",
        (str(grant.step_up_grant_id),),
    ).mappings().one()
assert row["household_id"] == str(household_id)
assert row["subject_id"] == str(owner_id)
assert row["binding_json"] == canonical_bytes(prepared.binding)
assert row["assurance"] == AssuranceLevel.PASSKEY_VERIFIED.value
assert row["assurance_source"] == "passkey"
assert row["subject_authority_generation"] == 1
assert row["consumed_at"] is None

with migrated_database.engine.connect() as connection:
    pre_execute_counts = tuple(connection.exec_driver_sql(
        "SELECT "
        "(SELECT count(*) FROM memory_records),"
        "(SELECT count(*) FROM action_receipts)"
    ).one())
    pre_execute_audit_ids = {
        str(row[0])
        for row in connection.exec_driver_sql("SELECT id FROM audit_receipts").all()
    }

receipt = await owner.mutations.execute(
    context,
    intent,
    idempotency_key,
    grant.step_up_grant_id,
)
assert receipt.proposal_id == draft.proposal_id
assert receipt.action_name == "memory.approve"
assert receipt.resource_id == memory_proposal_id
assert receipt.outcome == "executed"

with migrated_database.engine.connect() as connection:
    assert connection.exec_driver_sql(
        "SELECT consumed_at IS NOT NULL FROM authentication_grants WHERE id=?",
        (str(grant.step_up_grant_id),),
    ).scalar_one() == 1
    assert tuple(connection.exec_driver_sql(
        "SELECT status,decided_by_subject_id,decision_grant_id "
        "FROM memory_proposals WHERE proposal_id=?",
        (str(memory_proposal_id),),
    ).one()) == ("approved", str(owner_id), str(grant.step_up_grant_id))
    assert tuple(connection.exec_driver_sql(
        "SELECT status,execution_receipt_id FROM action_proposals WHERE id=?",
        (str(draft.proposal_id),),
    ).one()) == ("executed", str(receipt.receipt_id))
    assert tuple(connection.exec_driver_sql(
        "SELECT state,grant_id,receipt_id FROM prepared_mutations WHERE id=?",
        (str(prepared.id),),
    ).one()) == ("executed", str(grant.step_up_grant_id), str(receipt.receipt_id))
    assert connection.exec_driver_sql(
        "SELECT count(*) FROM memory_records WHERE memory_id=?",
        (str(draft.child_decision_evidence.result_memory_id),),
    ).scalar_one() == 1
    assert connection.exec_driver_sql(
        "SELECT count(*) FROM action_receipts WHERE proposal_id=?",
        (str(draft.proposal_id),),
    ).scalar_one() == 1
    # Add the exact immutable record-version-authority table chosen by the source
    # implementation here; its table name is not defined in the current repository.
    committed_counts = tuple(connection.exec_driver_sql(
        "SELECT "
        "(SELECT count(*) FROM memory_records),"
        "(SELECT count(*) FROM action_receipts)"
    ).one())
    new_audit_bodies = [
        json.loads(str(row[1]))
        for row in connection.exec_driver_sql(
            "SELECT id,canonical_body_json FROM audit_receipts ORDER BY ordinal"
        ).all()
        if str(row[0]) not in pre_execute_audit_ids
    ]

assert committed_counts[0] == pre_execute_counts[0] + 1
assert committed_counts[1] == pre_execute_counts[1] + 1
# The writer owns the durable memory-decision event; the coordinator owns the
# action-receipt event. Assert both by their semantic names/bindings, without
# assuming they are the only audit writes in this transaction.
assert any(
    body["action_code"] == "memory.approve"
    and body["outcome"] == "approved"
    and body["correlation_id"] == str(memory_proposal_id)
    for body in new_audit_bodies
)
assert any(
    body["action_code"] == "memory.approve"
    and body["outcome"] == "executed"
    and body["reason_code"] == "memory.executed"
    and body["correlation_id"] == str(draft.proposal_id)
    for body in new_audit_bodies
)

assert await owner.mutations.execute(
    context,
    intent,
    idempotency_key,
    grant.step_up_grant_id,
) == receipt
with migrated_database.engine.connect() as connection:
    replay_counts = tuple(connection.exec_driver_sql(
        "SELECT "
        "(SELECT count(*) FROM memory_records),"
        "(SELECT count(*) FROM action_receipts)"
    ).one())
    replay_audit_ids = {
        str(row[0])
        for row in connection.exec_driver_sql("SELECT id FROM audit_receipts").all()
    }
assert replay_counts == committed_counts
assert replay_audit_ids == pre_execute_audit_ids | {
    str(body["event_id"]) for body in new_audit_bodies
}
```

The current generic registry floor for adult memory decisions is `pin_verified`; record that separately if useful when proving why the new child mapper/policy composition is needed. It must not become the prepared child-action expectation. The accepted child contract advertises and requires `passkey_verified`, and `LocalMemoryProposalService.decide_in_uow` must independently reject PIN and recovery sources even if a caller bypasses preparation. The implementation may add the child-specific requirement in the mapper or its accepted policy hook without changing unrelated adult policy.

Do not assert an audit delta of exactly one. The accepted writer design includes a durable memory-decision audit and the coordinator adds the action-receipt audit; later composition may add other legitimate events. Snapshot audit IDs immediately before execute, require the expected named memory-decision and action-execution events among the new rows, and assert replay adds no rows. If the writer lands a more specific reason code for its decision event, add that exact reason to the first predicate rather than replacing it with a count assertion.

## Rollback evidence after real grant consumption

Use SQLAlchemy engine events, not a fake provider or fake authentication service. Install the fault only after the real grant has been issued and inspected. Observe the exact `UPDATE authentication_grants SET consumed_at=...` in `LocalAuthenticationService.consume_in_uow`, then raise on the first subsequent memory-proposal read. That proves the update ran inside the same outer transaction and that failure before the memory decision completes rolls it back.

Run this as a separate test with a freshly staged proposal, prepared mutation, and newly verified WebAuthn grant. Do not reuse the already consumed grant from the positive/replay test.

```python
consumption_sql_ran = False
fault_raised = False

def observe_consumption(
    _connection: object,
    _cursor: object,
    statement: str,
    _parameters: object,
    _context: object,
    _executemany: bool,
) -> None:
    nonlocal consumption_sql_ran
    normalized = " ".join(statement.split())
    if normalized.startswith("UPDATE authentication_grants SET consumed_at="):
        consumption_sql_ran = True

def fail_before_memory_decision(
    _connection: object,
    _cursor: object,
    statement: str,
    _parameters: object,
    _context: object,
    _executemany: bool,
) -> None:
    nonlocal fault_raised
    if consumption_sql_ran and "FROM memory_proposals" in statement:
        fault_raised = True
        raise RuntimeError("synthetic_post_grant_consumption_failure")

with migrated_database.engine.connect() as connection:
    before = tuple(connection.exec_driver_sql(
        "SELECT "
        "(SELECT count(*) FROM memory_records),"
        "(SELECT count(*) FROM action_receipts),"
        "(SELECT count(*) FROM audit_receipts)"
    ).one())

event.listen(migrated_database.engine, "after_cursor_execute", observe_consumption)
event.listen(migrated_database.engine, "before_cursor_execute", fail_before_memory_decision)
try:
    with pytest.raises(RuntimeError, match="^synthetic_post_grant_consumption_failure$"):
        await owner.mutations.execute(
            context,
            intent,
            idempotency_key,
            grant.step_up_grant_id,
        )
finally:
    event.remove(migrated_database.engine, "after_cursor_execute", observe_consumption)
    event.remove(migrated_database.engine, "before_cursor_execute", fail_before_memory_decision)

assert consumption_sql_ran is True
assert fault_raised is True
with migrated_database.engine.connect() as connection:
    assert connection.exec_driver_sql(
        "SELECT consumed_at FROM authentication_grants WHERE id=?",
        (str(grant.step_up_grant_id),),
    ).scalar_one() is None
    assert connection.exec_driver_sql(
        "SELECT status FROM memory_proposals WHERE proposal_id=?",
        (str(memory_proposal_id),),
    ).scalar_one() == "pending"
    assert tuple(connection.exec_driver_sql(
        "SELECT status,execution_receipt_id FROM action_proposals WHERE id=?",
        (str(draft.proposal_id),),
    ).one()) == ("pending", None)
    assert tuple(connection.exec_driver_sql(
        "SELECT state,grant_id,receipt_id FROM prepared_mutations WHERE id=?",
        (str(prepared.id),),
    ).one()) == ("open", None, None)
    after = tuple(connection.exec_driver_sql(
        "SELECT "
        "(SELECT count(*) FROM memory_records),"
        "(SELECT count(*) FROM action_receipts),"
        "(SELECT count(*) FROM audit_receipts)"
    ).one())
assert after == before
```

The WebAuthn challenge remains verified/consumed because assertion verification committed it before coordinator execution began. The action grant must be unconsumed after rollback. Those are intentionally different transaction boundaries.

Once the source migration chooses the immutable record-version-authority table name, add its count to both snapshots and assert zero/no delta. Do not guess that name in the test.

## Additional concrete fixture seam after the planned source slice

The proposed `MemoryLocalActionProvider`, `decide_in_uow`, decision mapper/intent, prepared review, evidence, writer audit, and child-specific passkey preparation behavior are current production gaps and must land first. After those planned source APIs exist, one additional fixture-facing production seam remains: no current service mints/persists/resolves an opaque `ApprovalHandle` for a staged memory proposal, and `AssistantProposalStageResult` currently returns only `response_receipt_id`, `memory_proposal_ids`, and `action_proposal_ids`.

The test must obtain the plaintext opaque handle from the production issuer at staging/issuance time, while storage may retain only a keyed digest. It must then pass that handle through `MemoryApproveIntent` to `MemoryDecisionActionMapper`. It must not:

- use `str(memory_proposal_id)` as `approval_id`;
- insert a made-up locator row whose token was never returned by production;
- call the mapper with a resolved target object that bypasses the locator;
- read a stored digest and treat it as the public token.

The source architecture may return the handle from an extended staging result or from a separate internal production issuance result. Whichever interface is accepted becomes the single missing line between `AssistantProposalStager.stage` and `MutationCoordinator.prepare`. The rest of the fixture and ceremony above can remain unchanged.

The current accepted child helper also lacks a clock-parameterized production-receipt constructor. That is a test-helper ergonomics gap, not an authorization seam: either extract its existing body into a helper taking `runtime`, IDs, consent ID, and `now`, or copy the bounded body into the new integration test. Do not import it unchanged because of the clock mismatch described above.
