# Owner-lockout canonical consumer acceptance appendix

Status: source-only proposed appendix; not executed or independently reviewed.
This closes one connected Task 2/Task 3 acceptance seam, not the complete lockout
matrix. Apply only after independent review with the main transaction plan's
indivisible migration, retirement guards, and replacement writer. No production
change is proposed here. ROOT alone owns application and runtime.

Source identities inspected (SHA-256): main transaction plan
`a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da`;
current `owner_passkeys.py`
`d0daa6a195113263e0821f3d091086d9f769c3eedc7646d32be42ea52cd18563`;
existing genuine-crypto helper test module
`edb00fbd067fb2583de665fd4ba4c6025ca0590f9e2686fe83757c2828d8f1bd`;
existing persistence fixture module
`1c4f55a615d5c2d8111273a3add7c537ca9fd44484f914cee49d2a9177260520`.

## Scope and source anchors

The four collected cases below exercise (1) a pre-reservation, subject-null
canonical owner-login challenge, (2) a pre-reservation pending canonical
registration, and (3–4) unused and already-consumed grants at **both independent
canonical credential-step-up consumers**. The latter means
`_require_credential_step_up_grant` and `_consume_credential_step_up_grant`, not a
prepared-action request stopped by an earlier retired-session check.

Relevant source as inspected:

- `docs/superpowers/plans/2026-09-24-owner-lockout-transaction.md:4720`:
  `OldCanonicalChallenges` already creates actual signed subject-null login
  records, including a consumed history control. Reuse it unchanged.
- The same plan at `:4880`, `:4935`, `:5121`, and `:5130`: `LockoutCase`,
  `lockout_case`, its yield, and the proposed integration module. Add only the
  opt-in fixture phase below; do not change other phases' exact three-session
  assertions or claim their synthetic history was a real login.
- `apps/core/src/tuntun_core/services/auth/owner_passkeys.py:213`, `:302`,
  `:722`, `:839`, `:1864`, `:1896`: genuine login, DPoP, registration-options,
  registration-finish, and independent step-up consumers. Task 2 adds the
  `auth_grant_revoked` check after integrity and before consumed/expiry checks.
- `tests/integration/storage/test_production_owner_passkeys.py:214`, `:232`,
  `:1320`, `:1355`: reusable pure user-handle, proof-key, signed assertion and
  valid `fmt=none` registration helpers. Do not import/use synthetic session or
  grant seed helpers. `_assertion` uses `bytes(range(1, 33))`, which is also the
  existing `_credential` fixture's credential ID.
- `apps/core/src/tuntun_core/services/auth/owner_passkeys.py:1358`:
  public authentication requests commit one admission-counter increment before
  challenge lookup. The public negative tests permit exactly that increment,
  not arbitrary rate-table changes or an inaccurate all-tables-unchanged claim.
- `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:130` and
  `services/transactions/protocols.py:15`: observe the actual original's outcome
  and full native release; never substitute a hand-built outcome.

The extra successful login and its DPoP are an **old credential login before the
recovery run exists**, solely to obtain a genuine context for registration.
They are not replacement login evidence. The assertions require lockout login
evidence and qualification tables to stay empty. Local step-up grants come from
the fixture's already-provisioned legacy passkey via real authentication service
verification; this appendix does not mislabel those grants as WebAuthn assertions.
The public login and pending registration use the existing real WebAuthn
cryptographic verifier, with no patched verifier, principal, grant, repository,
clock method, or owner guard.

## 1. Necessary support imports and helpers

In the main plan's proposed `tests/owner_lockout_support.py`, extend the existing
DTO import, owner-auth import, owner-passkey import, and persistence import with:

```python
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
```

All other imports below already exist in that support module. Insert the
following immediately after `_old_canonical_challenges`, before
`OldPreparedSurface`. The helpers use the original fixture factory; they do not
create another engine, factory, transaction wrapper, or connection.

```python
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
    async with factory() as original:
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
    context = OwnerRequestContext(principal=verified_proof.principal, lan_origin_generation=None)
    async with factory() as original:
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
    async with factory() as original:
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
```

The ten-second bound covers the entire opt-in setup coroutine, including actual
local factor verification and same-factory SQL, not just an outer nominal await.
`_tracked_worker` registers custody before waiting. `_settle_worker` allows a
bounded cancellation settlement and retains an unresolved worker; the existing
fixture refuses close/disposal/deletion while such a worker owns that factory.
Do not replace this with detached `wait_for` work or teardown that repairs rows.

## 2. Exact opt-in fixture changes

These are the only fixture edits required, in addition to section 1:

1. Append the defaulted field to `LockoutCase`, after `counters`:

   ```python
   canonical_consumers: OldCanonicalConsumers | None = None
   ```

2. Immediately after `clock, keys = FakeClock(NOW), task1_test_identity_keys()`,
   put phase validation here, and remove the original identical phase-extraction
   and five-value assertion after `_old_action_surface`:

   ```python
   phase = getattr(request, "param", "pending_action")
   assert phase in {
       "pending_action", "completed_action", "prepared_open", "prepared_pending",
       "prepared_completed", "canonical_consumers",
   }
   ```

3. Immediately after `old = replace(_credential(...), ...)`, before `second_id`,
   insert:

   ```python
   old_private = None
   if phase == "canonical_consumers":
       old_private = ec.derive_private_key(89, ec.SECP256R1())
       old = replace(old, public_key_cose=_cose_public(old_private),
                     user_handle=_user_handle(HOUSEHOLD_ID, OWNER_ID))
   ```

   This is necessary: `_credential`'s ordinary persistence-only COSE bytes and
   user handle are not a real authenticator key. Preserve its credential ID,
   UUID selection, capability, owner, RP, versions, sign count and all other
   existing phases. Both canonical fixture credentials remain valid row shapes;
   only the localhost credential is used to log in.

4. After the optional `_old_prepared_surface(...)` call, **before**
   `clock.advance(1)` and before `snapshot_prior_owner_authority_in_uow`, insert:

   ```python
   canonical_consumers = None
   if phase == "canonical_consumers":
       assert old_private is not None
       canonical_consumers = await _canonical_await(factory, _old_canonical_consumers(
           factory, services, clock, keys, old_canonical, old, old_private,
       ))
   ```

5. Preserve the current positional yield arguments through `counters`, and append
   `canonical_consumers=canonical_consumers`. Every added old challenge, grant,
   session and proof is created before the actual retirement snapshot and factor
   freeze. Nothing inserts old authority after reservation. The original
   RecoveryService, run-factor persistence, replacement writer, audit writers,
   same-factory registration, and forwarding counters remain untouched.

## 3. Complete connected tests

Append this code to the proposed
`tests/integration/storage/test_owner_lockout_transaction.py`. Add to its imports:

```python
from tuntun_core.services.auth.owner_passkeys import (
    _consume_credential_step_up_grant, _require_credential_step_up_grant,
)
from tests.owner_lockout_support import (
    _canonical_await, _canonical_snapshot, _canonical_sql,
)
```

The module already imports `pytest`, `UUID`, `utc_storage`, `HOUSEHOLD_ID` and
`OWNER_ID`, and already has its async marker and fixture plugin. Do not add an
autouse fixture or monkeypatch any consumer. These helpers and all tests are
complete bodies; they do not use placeholders or a permissive auth substitute.

```python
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
```

## 4. Finite verification contract and limitations

ROOT's separately bounded runner should collect exactly four nodes from these
three selectors, after the prerequisite main-plan code exists:

```text
tests/integration/storage/test_owner_lockout_transaction.py::test_retirement_consumes_subject_null_login_and_denies_real_assertion
tests/integration/storage/test_owner_lockout_transaction.py::test_retirement_consumes_pending_registration_without_new_credential
tests/integration/storage/test_owner_lockout_transaction.py::test_retired_grant_rejected_by_independent_canonical_step_up_consumers
```

Use the project's already-approved bounded child runner, with one finite group
and a 180-second parent budget, recording actual expanded nodes, terminal child
exit, timeout/cancellation and complete raw results. Do not infer a runtime
result from this source appendix. Setup/consumer/finish/read workers added here
have ten-second waits plus bounded settlement. Existing fixture preparation and
final cleanup remain under the parent runtime budget and retained-custody rules.

Required oracles are the exact failures above, actual pre-retirement positive
controls, exact terminal field changes, old consumed history unchanged, actual
same-factory rollback/full exit for explicit UoWs, and whole-database negative
snapshots before teardown. Do not relax to a generic `PermissionError`, ignore
rate tables wholesale, manually manufacture revoked rows, reset them in a
finalizer, or fabricate replacement-login evidence to make the tests pass.

This does not establish public recovery-entry wiring, producer races, grant-CAS
race injection, candidate attestation provenance, new-passkey normal-login/first
DPoP qualification, browser recovery, family writer gates, native presence,
installed operation, or full project readiness. Those remain with their adopted
plans and independent review. The appendix author previously authored the
persistence design and cannot supply its independent acceptance review.
