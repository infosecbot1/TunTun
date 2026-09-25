# Genuine fresh family-action grants after recovery

2026-09-25. Source-only inventory/proposal. No Python/runtime/native/Git/network
execution or production edits. This prepares later actual-writer tests; it does
not duplicate standalone family-guard qualification tests.

## Finding and smallest honest test composition

The existing genuine passkey step-up producer can issue the needed fresh grants.
It requires a persisted prepared action. The current HTTP `OwnerActionMapper`
cannot prepare `profile.create` or `identity.enroll`; it accepts only profile
export/delete and memory intents (`api/memory_action_mapper.py:276`). Therefore
use a **fixture-only prepared-action producer** built from the real source
receipt, provenance, typed proposal staging, encrypted display, and prepared-record
repository APIs. Then use unchanged production WebAuthn options/assertion APIs
to mint the grant. This proves genuine cryptographic grant production and the
actual family writer, but makes no claim of a publicly reachable family HTTP
prepare route. Do not expand the HTTP mapper as part of this fixture work.

`tests/owner_lockout_support.py:_canonical_local_passkey_grant` is explicitly a
legacy local-secret helper. Its string response is backed by a credential retired
by replacement. It must not be reused or repaired by provisioning another local
secret, reactivating an old row, or copying an old authentication grant.

## Existing reusable surfaces

All production paths below are relative to `apps/core/src/tuntun_core/`.

| Surface | Exact use |
| --- | --- |
| `tests/integration/storage/test_owner_lockout_dpop.py:_prepared_login`, `_prove` | Genuine reserve → candidate attestation → factors → replacement → old authority denial → ordinary login → verified DPoP/phase 5. Preserve `offline_fixture`. |
| `tests/owner_lockout_support.py:make_owner_login` in `reservation_inputs` | Real `ProductionOwnerPasskeyAuthService` with the exact factory, replacement RP, actual local grant consumer, and the same action-binding HMAC key as that consumer. |
| `services/auth/owner_passkeys.py:629,723` | `create_passkey_options(BoundActionRequest, context)` and `verify_passkey_assertion(BoundPasskeyAssertionRequest, context)` create/consume real WebAuthn challenges and insert fresh grants. |
| `tests/integration/storage/test_production_owner_passkeys.py:1833` | Existing actual-signature step-up→`LocalAuthenticationService.consume_in_uow` compatibility proof. Reuse its API shape and `_assertion`, **not** its raw-SQL `_seed_prepared_action` helper/new factory. |
| `tests/owner_lockout_support.py:_compose_action_surfaces` | Already constructs real `ActionProposalService`, audit source receipts, provenance, private parameter commitments, crypto, and approval evidence before first allocation. Expose these existing objects; do not recreate it after recovery. |
| `services/auth/persistence.py:PreparedMutationRecord`, `adapters/sqlcipher/prepared_display_crypto.py:PreparedMutationDisplayCipher` | Produce actual encrypted prepared metadata, with current principal fields, real proposal ID and deadline. Persist with `original.prepared_mutations.insert_once_in_uow`. |
| `tests/fixtures/owner_lockout_custody.py:owner_original`, `tests/owner_lockout_support.py:_canonical_await` | All fixture preparation, challenge observations, and verification stay on tracked originals/tasks. No raw engine or second factory. |

The real producer inserts a new `authentication_challenges` row with verified
passkey factor and a new `authentication_grants` row whose binding/HMAC, assurance,
subject authority generation, and expiry come from current production state
(`services/auth/owner_passkeys.py:_insert_passkey_grant`, `:2386`). Never call that
private inserter directly: reach it through successful real assertion verification.

## Minimal fixture extension, before first allocation

In the `reservation_inputs` yielded namespace, expose `actions=actions` and a
`prepared_display` constructed once from the same test installation's existing
`keys.profile` material:

```python
prepared_display = PreparedMutationDisplayCipher(
    keys.profile.root_key,
    source_key_id=keys.profile.key_id,
    household_id=HOUSEHOLD_ID,
)
```

The fixture already creates `actions` and registers its SQL facades before its
first original. Do not invoke `_compose_action_surfaces` again after qualification.
No new root key, trust root, grant repository override, family-guard double or
qualification substitute is required.

Retain the **actual result** of `ProductionOwnerPasskeyAuthService.verify_once`
when `_prove` runs. Minimal test-helper change: append optional keyword
`verified_results=None` to `_prove`; after its existing checks on `result.principal`
and `result.next_nonce`, append `result` when a list is supplied. Keep its existing
return value and every cryptographic check unchanged. A future writer test uses:

```python
finished, key, session, _, _ = await _prepared_login(case, monkeypatch)
owner_auth = case.make_owner_login(qualify=True)
verified_results = []
qualified = await _prove(
    case, monkeypatch, finished, key, session, owner_auth,
    verified_results=verified_results,
)
assert len(verified_results) == 1
context = OwnerRequestContext(principal=verified_results[0].principal)
assert context.principal.admin_session_id == UUID(qualified.receipt.login_admin_session_id)
assert qualified.run.scope.execution_provenance == "offline_fixture"
```

This optional argument observes a completed genuine test operation; it is not an
optional production authorization dependency. Do not construct an `AuthContext`
or principal by guessing SQL/session fields. The DPoP transition's returned
principal is the authenticated source.

## Exact prepared fixture producer

Implement a test helper with signature
`_prepare_family_step_up(case, owner_auth, context, draft)`. The caller supplies
an exact `ProfileActionDraft`, `ConsentActionDraft` or `IdentityActionDraft` with
its real `action.parameters` commitment and fresh UUIDs. Its entire SQL portion
is one `owner_original(case.factory)` inside `_canonical_await`:

```python
async def prepare():
    now = case.clock.now()
    principal = context.principal
    proposal_context = ProposalContext(
        household_id=principal.household_id,
        subject_id=principal.subject_id,
        actor_subject_id=principal.subject_id,
        session_id=principal.admin_session_id,
        turn_id=uuid4(),
    )
    async with owner_original(case.factory) as original:
        await owner_auth.require_current_in_uow(original, context, now)
        source_id = await case.actions.sources.issue_in_uow(
            original, proposal_context, origin="admin"
        )
        case.actions.provenance.attach_local(
            draft, proposal_context, source_receipt_id=source_id, origin="admin"
        )
        staged = await case.actions.proposals.stage_in_uow(original, draft, proposal_context)
        binding = staged.validated.binding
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
        stored = await original.prepared_mutations.insert_once_in_uow(record, now=now)
        assert stored == record
        await owner_auth.require_current_in_uow(original, context, case.clock.now())
        await original.commit()
    assert original.terminal_release_complete and original.transaction_outcome.exit_complete
    return staged, record

staged, prepared = await _canonical_await(case.factory, prepare())
```

The `test.*` intent commitment deliberately identifies fixture preparation; it is
not a newly invented production family intent contract. Actual proposal staging
still verifies the exact typed draft, parameter binding/policy, current subject,
current admin session, authenticated audit source/provenance, and expiry. It also
creates genuine approval request evidence. No dummy draft ciphertext, prepared
row HMAC, authentication challenge, authentication grant, or consent row is seeded.

## Exact fresh passkey grant producer

Given that prepared record, use these production calls under `_canonical_await`:

```python
options = await _canonical_await(
    case.factory,
    owner_auth.create_passkey_options(
        BoundActionRequest(
            prepared_mutation_id=prepared.id,
            idempotency_key=prepared.idempotency_key,
        ),
        context,
    ),
)
signed = _assertion(
    private_key=ec.derive_private_key(79, ec.SECP256R1()),
    challenge=_canonical_options_challenge(options),
    user_handle=base64.b64decode(qualified.run.candidate.user_handle_b64),
    sign_count=next_sign_count,
    rp_id=case.relying_party.rp_id,
    origin=case.relying_party.origin,
)
# Existing signer fixes an old test ID. As in _normal_login_request, replace
# only the unsigned selector; keep all authenticator/client/signature bytes.
assertion = PasskeyAssertionApi.model_validate_json(
    canonical_bytes(signed.model_copy(update={
        "credential_id_b64": qualified.run.candidate.credential_id_bytes_b64,
    })),
    strict=True,
)
assert assertion.signature_b64 == signed.signature_b64
assert assertion.authenticator_data_b64 == signed.authenticator_data_b64
assert assertion.client_data_json_b64 == signed.client_data_json_b64
grant = await _canonical_await(
    case.factory,
    owner_auth.verify_passkey_assertion(
        BoundPasskeyAssertionRequest(
            prepared_mutation_id=prepared.id,
            idempotency_key=prepared.idempotency_key,
            assertion=assertion,
        ),
        context,
    ),
)
```

After `_prepared_login` the real replacement credential counter is 1; phase-5
DPoP does not change it. Use 2 for the first step-up, then increase once per fresh
step-up on that credential. The helper should observe real
`WebAuthnCeremonyVerifier.verify_assertion` and delegate unchanged, recording the
actual replacement credential ID, user-verification flag and accepted counter
as `_normal_login` already does. Check the fresh persisted grant has
`consumed_at=revoked_at=NULL`, the exact staged binding/HMAC, and current subject
generation before handing its `step_up_grant_id` to a writer. Do not consume it
in the setup helper.

## Writer use and one existing boundary that must remain enforced

For `ProfileService.create`, generate a `ProfileActionDraft(action_name="profile.create")`
for a new adult subject, no guardian, with `profile_create_parameters` over the
intended command fields. Use `staged.validated.binding` unchanged in `CreateProfile`.
Call the real `IdentityMutationCoordinator.create_profile(command, grant_id)`
after its composition adopts the required real guard/custody. Alternatively the
focused exact-UoW test consumes the grant inside that scope and calls
`profiles.create_in_uow(original, command, auth)` before its one commit. Never
build `AuthContext` directly or consume the grant in a previous setup transaction.

For `EnrollmentService._request_in_active_uow`, the smallest independent target
is the current owner profile, with a real current FACE consent. Produce a separate
fresh passkey grant for a real `ConsentActionDraft(action_name="consent.grant")`,
then call `services.mutations.grant_consent` to obtain its actual signed receipt.
Build the `IdentityActionDraft(action_name="identity.enroll")` from the actual
profile version and returned consent receipt ID, and produce another fresh
passkey grant. Use `enrollment_request_parameters` for the parameter commitment.

**Do not pass that staged enrollment grant to the direct enrollment coordinator.**
`SqlEnrollmentActionOwnershipBoundary.require_unstaged_in_uow` deliberately raises
`staged_action_requires_action_coordinator` whenever its proposal exists. The
supported complete consumer is the real `ActionMutationCoordinator` with
`IdentityLocalActionProvider`, which calls `EnrollmentService.request_in_uow`
and reaches `_request_in_active_uow` on its exact scope/original. The fixture's
current `_compose_action_surfaces` registers only its unrelated synthetic external
endpoint; future writer-test composition must additionally register the real
`IdentityLocalActionProvider(services.enrollments, ProductionActionReceiptFactory(...))`
and choose `services.enrollment_mutations.mutation_scope` for that coordinator.
Do this at original fixture construction, without re-registering SQL facades later.

A focused internal `request_in_uow` test can consume the genuine grant and invoke
the actual service on the same owned original, but label it precisely as service
integration. It is not proof that a staged proposal is accepted by the direct
entry point or that the local action coordinator has run. Keep the complete
provider/coordinator positive as a separate later acceptance obligation.

For both writers observe the exact grant consumer, required real guard, insert,
audit and commit original; assert the new grant is consumed exactly once in that
writer, and an injected writer failure leaves it unconsumed with no partial
family row. Assert qualification/current scope remain `offline_fixture`. Separate
grant-setup commits from the family writer's one factory call in allocation
accounting. No current guard timing/negative matrix is proposed here.
