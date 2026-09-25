# Passkey revocation exact source proposal

Source-only exact replacement proposal for the single passkey revocation case. ROOT alone may apply source/import changes and run verification.

## Pins

- Target `tests/integration/storage/test_production_owner_passkeys.py`: `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3`.
- Accepted design `.superpowers/sdd/approval-passkey-revocation-custody-design.md`: `213bab9e225186be70c8e2a4f2db67d29110d405593e7519f721bda5dae5c95d`.
- Producer / lockout support / custody: `7b3bc4fa730e7f0313a2bb136205eafa464b3cb6a331bef3a8337064a3617b36` / `17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc` / `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97`.
- Identity support / container / real handler: `be6b4a213ec350f1eda145967cbdc8630b51a4718dcba155dd5bbbd655bc1067` / `820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752` / `348083f217918871454fc8731c9da6921ba021e820e9a6eb26ca413558235868`.

## Imports and plugin

Add:

```python
from tuntun_core.adapters.sqlcipher.identity_repositories import (
    task1_revocation_accounting_repository_facades,
)
```

Add `owner_original` to the existing custody import:

```python
from tests.fixtures.owner_lockout_custody import (
    close_owner_custody,
    new_owner_custody,
    observe_owner_engine,
    owner_original,
    owner_sync_connection,
    require_owner_observation,
)
```

Add `build_test_budget_guard` to the existing identity-support import while retaining `build_test_task1_accounting_factory` for the other tests:

```python
from tests.identity_support import (
    build_test_budget_guard,
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
```

Immediately after `pytestmark = pytest.mark.asyncio`, add:

```python
pytest_plugins = ("tests.owner_lockout_support",)
```

Remove the existing top-level approval_support import and place it inside the target test as shown below. The producer itself imports owner_lockout_support, which imports passkey helpers; moving both imports below module initialization prevents target → producer → lockout support → partial target initialization. All approval_support uses in this module belong to the target test.

## Complete seed-helper replacement

Replace `_seed_admin_session_and_grant` completely with this backward-compatible version:

```python
def _seed_admin_session_and_grant(
    engine: sa.Engine,
    principal: AdminSessionPrincipal,
    binding: ActionBinding,
    *,
    grant_id: UUID,
    consumed: bool = False,
    expired: bool = False,
    challenge_id: UUID = _AUTH_CHALLENGE_ID,
    custody=None,
) -> None:
    now_text = utc_storage(_NOW)
    expires_at = _NOW - timedelta(seconds=1) if expired else _NOW + timedelta(seconds=120)
    with (
        engine.begin() if custody is None else owner_sync_connection(custody, commit=True)
    ) as connection:
        connection.exec_driver_sql(
            "INSERT OR IGNORE INTO authentication_challenges "
            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
            "VALUES (?,?,?,NULL,?,?,?,?,?,?,?,?,?)",
            (
                str(challenge_id),
                str(principal.household_id),
                str(principal.subject_id),
                canonical_bytes(binding),
                _BINDING_KEY_ID,
                _binding_hmac(binding),
                "passkey_verified",
                "passkey",
                "verified",
                now_text,
                utc_storage(expires_at),
                now_text,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO authentication_grants "
            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,assurance,assurance_source,subject_authority_generation,"
            "issued_at,expires_at,consumed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(grant_id),
                str(challenge_id),
                str(principal.household_id),
                str(principal.subject_id),
                canonical_bytes(binding),
                _BINDING_KEY_ID,
                _binding_hmac(binding),
                "passkey_verified",
                "passkey",
                1,
                now_text,
                utc_storage(expires_at),
                now_text if consumed else None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT OR IGNORE INTO admin_sessions "
            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
            "session_version,access_mode,authenticated_at,idle_expires_at,"
            "absolute_expires_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(principal.admin_session_id),
                str(principal.household_id),
                str(principal.subject_id),
                None,
                principal.owner_generation,
                principal.profile_version,
                principal.session_version,
                principal.access_mode,
                now_text,
                utc_storage(principal.idle_expires_at),
                utc_storage(principal.absolute_expires_at),
            ),
        )
```

All existing callers retain the original `engine.begin()` path. Only the target supplies custody.

## Accepted snapshot helper

Add immediately after `_revocation_state`:

```python
async def _accepted_revocation_state(factory):
    async with owner_original(factory) as uow:
        try:
            state = await uow.run_sync(_revocation_state)
        finally:
            await uow.rollback()
    outcome = uow.transaction_outcome
    assert outcome is not None and outcome.state == "rolled_back"
    assert outcome.exit_complete and uow.terminal_release_complete
    return state
```

`_revocation_state` already returns a detached dictionary of row tuples; no SQL object escapes.

## Complete test replacement

Replace the full target definition with:

```python
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_subject_revocation_closes_webauthn_credentials_challenges_and_proofs(
    lockout_case: Any,
) -> None:
    from tests import owner_lockout_support as lockout_support
    from tests.integration.storage import test_owner_approval_evidence_producers as approval_support

    case = lockout_case

    async def exercise() -> None:
        assert case.phase == "guest_identity_services_only_inputs"
        assert case.custody["factory"] is case.factory
        assert case.custody["factory_initialized"]
        assert case.custody["originals"] == []
        assert not case.factory._registration_closed
        assert case.factory._commit_signals == {}
        assert case.clock.now() == _NOW
        case.scope_authority.require_uow_factory(case.factory)
        private_key = ec.generate_private_key(ec.SECP256R1())
        household_id, subject_id = _seed_owner_and_passkey(
            case.custody["engine"],
            private_key,
            custody=case.custody,
        )
        principal = _principal(household_id, subject_id)
        grant_id = _uuid(9691)
        binding = _credential_binding(
            principal,
            idempotency_key=_uuid(9692),
            action_name="credential.passkey.revoke",
            resource_id=_uuid(9403),
        )
        _seed_admin_session_and_grant(
            case.custody["engine"],
            principal,
            binding,
            grant_id=grant_id,
            custody=case.custody,
        )
        challenge_id = _uuid(9693)
        login_challenge_id = _uuid(9694)
        local_credential_id = _uuid(9695)
        open_challenge_id = _uuid(9696)
        session_id = _uuid(9697)
        device_id = _uuid(9698)
        token_sha256 = b"t" * 32
        with owner_sync_connection(case.custody, commit=True) as connection:
            connection.exec_driver_sql(
                "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                (b"service-passkey-owner".ljust(28, b"."), str(subject_id)),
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
                    "passkey-revocation-device",
                    b"p" * 32,
                    "passkey-revocation-signing-v1",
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
                "INSERT INTO auth_credentials "
                "(id,household_id,subject_id,factor,capability,verifier_key_id,verifier_scheme,"
                "verifier_salt,verifier_hmac,active,authority_generation,version,created_at,"
                "revoked_at,failed_attempts,throttle_until,last_failed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,1,1,1,?,NULL,0,NULL,NULL)",
                (
                    str(local_credential_id),
                    str(household_id),
                    str(subject_id),
                    "passkey",
                    "owner_admin",
                    "passkey-revocation-auth-v1",
                    "hmac-sha256",
                    b"",
                    b"a" * 32,
                    utc_storage(_NOW),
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
                    str(subject_id),
                    str(local_credential_id),
                    canonical_bytes(binding),
                    _BINDING_KEY_ID,
                    _binding_hmac(binding),
                    "passkey_verified",
                    "passkey",
                    utc_storage(_NOW),
                    utc_storage(_NOW + timedelta(seconds=120)),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO webauthn_challenges "
                "(id,purpose,challenge_bytes,challenge_sha256,public_key_options_json,"
                "binding_json,binding_hmac_key_id,binding_hmac,snapshot_hmac_key_id,snapshot_hmac,"
                "household_id,subject_id,"
                "credential_id,prepared_mutation_id,auth_grant_id,admin_session_id,"
                "idempotency_key,access_mode,rp_id,origin,capability,owner_generation,"
                "profile_version,session_version,issued_at,expires_at,consumed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(challenge_id),
                    "registration",
                    b"h" * 32,
                    hashlib.sha256(b"h" * 32).digest(),
                    b"{}",
                    canonical_bytes(binding),
                    _BINDING_KEY_ID,
                    _binding_hmac(binding),
                    _BINDING_KEY_ID,
                    b"s" * 32,
                    str(household_id),
                    str(subject_id),
                    str(_uuid(9403)),
                    str(grant_id),
                    str(principal.admin_session_id),
                    str(binding.idempotency_key),
                    "loopback",
                    _RP_ID,
                    _ORIGIN,
                    "owner_admin",
                    1,
                    1,
                    1,
                    utc_storage(_NOW),
                    utc_storage(_NOW + timedelta(seconds=120)),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO webauthn_session_authorities "
                "(admin_session_id,credential_id,credential_version,created_at) VALUES (?,?,?,?)",
                (str(principal.admin_session_id), str(_uuid(9403)), 1, utc_storage(_NOW)),
            )
            connection.exec_driver_sql(
                "INSERT INTO webauthn_challenges "
                "(id,purpose,challenge_bytes,challenge_sha256,public_key_options_json,"
                "binding_json,binding_hmac_key_id,binding_hmac,snapshot_hmac_key_id,snapshot_hmac,"
                "household_id,subject_id,"
                "credential_id,prepared_mutation_id,auth_grant_id,admin_session_id,"
                "idempotency_key,access_mode,rp_id,origin,capability,owner_generation,"
                "profile_version,session_version,issued_at,expires_at,consumed_at) "
                "VALUES (?,?,?,?,?,NULL,NULL,NULL,?,?,?,NULL,NULL,NULL,NULL,NULL,NULL,"
                "?,?,?,?,?,?,NULL,?,?,NULL)",
                (
                    str(login_challenge_id),
                    "login",
                    b"l" * 32,
                    hashlib.sha256(b"l" * 32).digest(),
                    b"{}",
                    _BINDING_KEY_ID,
                    b"s" * 32,
                    str(household_id),
                    "loopback",
                    _RP_ID,
                    _ORIGIN,
                    "owner_admin",
                    1,
                    1,
                    utc_storage(_NOW),
                    utc_storage(_NOW + timedelta(seconds=120)),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO loopback_session_proofs "
                "(token_sha256,admin_session_id,proof_public_key_p256_jwk_json,"
                "current_nonce_sha256,issued_at,nonce_issued_at,revoked_at) "
                "VALUES (?,?,?,?,?,?,NULL)",
                (
                    token_sha256,
                    str(principal.admin_session_id),
                    b'{"crv":"P-256","kty":"EC","x":"x","y":"y"}',
                    b"n" * 32,
                    utc_storage(_NOW),
                    utc_storage(_NOW),
                ),
            )

        assert case.custody["originals"] == []
        assert not case.factory._registration_closed
        guard = build_test_budget_guard(case.factory, case.clock, case.keys)
        assert guard._uow_factory is case.factory
        case.factory.register_repository_facades(
            task1_revocation_accounting_repository_facades(case.clock.now, guard)
        )
        identity = build_task1_identity_container(
            case.factory,
            case.clock,
            case.keys,
            owner_lockout_authority=case.scope_authority,
            budget_guard=guard,
            action_authorities_installed=True,
        )
        assert identity.uow_factory is case.factory
        assert identity.budget_guard is guard
        case.scope_authority.require_uow_factory(case.factory)
        identity.identity_services.authentication.require_uow_factory(case.factory)
        identity.identity_services.enrollment_mutations.mutation_scope.require_uow_factory(
            case.factory
        )
        runtime = build_sqlcipher_action_memory_runtime(
            case.factory,
            case.clock,
            case.keys,
            identity_services=identity.identity_services,
            budget_evidence=BudgetEvidenceService(
                bytes(range(32)), "budget-evidence-v1", case.clock
            ),
        )
        assert runtime.action_proposals._uow_factory is case.factory
        assert (
            runtime.memory_proposals._authentication
            is identity.identity_services.authentication
        )
        harness = SimpleNamespace(
            factory=case.factory,
            runtime=runtime,
            clock=case.clock,
            household=household_id,
            actor=subject_id,
            session=session_id,
        )
        draft = approval_support._action(harness, "budget")
        context = approval_support._context_for(harness)
        await approval_support._accepted_action_attach(harness, draft, context)
        staged = await runtime.action_proposals.stage(draft, context)
        request_data = await approval_support._accepted_action_sealed(
            harness, "action", staged.proposal_id
        )
        request = approval_support._open(request_data)
        assert request.actor_authority_generation == 1
        handler = ActionAuthoritySubjectRevocationHandler(closures=_action_closure_writer())
        baseline = await _accepted_revocation_state(case.factory)

        async with owner_original(case.factory) as uow:
            try:

                def remove_selected_request(tx: Any) -> None:
                    tx.exec_driver_sql(
                        "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                        (str(staged.proposal_id),),
                    )

                await uow.run_sync(remove_selected_request)
                damaged = await uow.run_sync(_revocation_state)
                with pytest.raises(ValueError, match="invalid approval request storage"):
                    await handler.revoke_in_uow(
                        cast(Any, uow),
                        household_id=household_id,
                        subject_id=subject_id,
                        through_generation=1,
                        reason="owner_replaced",
                        now=_NOW,
                    )
                revoked_before_rollback = await uow.run_sync(_revocation_state)
                for table in (
                    "webauthn_credentials",
                    "webauthn_challenges",
                    "loopback_session_proofs",
                    "auth_credentials",
                    "authentication_challenges",
                    "authentication_grants",
                    "admin_sessions",
                ):
                    assert revoked_before_rollback[table] != damaged[table]
                assert (
                    revoked_before_rollback["webauthn_session_authorities"]
                    == damaged["webauthn_session_authorities"]
                )
                assert revoked_before_rollback["action_proposals"] == damaged["action_proposals"]
                assert (
                    revoked_before_rollback["action_approval_request_evidence"]
                    == damaged["action_approval_request_evidence"]
                )
                assert (
                    revoked_before_rollback["action_approval_event_evidence"]
                    == damaged["action_approval_event_evidence"]
                )
            finally:
                await uow.rollback()

        assert await _accepted_revocation_state(case.factory) == baseline

        async with owner_original(case.factory) as uow:
            await handler.revoke_in_uow(
                cast(Any, uow),
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="owner_replaced",
                now=_NOW,
            )
            await uow.commit()

        def final_rows(tx):
            credential = tuple(
                tx.exec_driver_sql(
                    "SELECT credential_version,revoked_at FROM webauthn_credentials WHERE id=?",
                    (str(_uuid(9403)),),
                ).one()
            )
            challenge = tuple(
                tx.exec_driver_sql(
                    "SELECT consumed_at FROM webauthn_challenges WHERE id=?",
                    (str(challenge_id),),
                ).one()
            )
            login_challenge = tuple(
                tx.exec_driver_sql(
                    "SELECT consumed_at FROM webauthn_challenges WHERE id=?",
                    (str(login_challenge_id),),
                ).one()
            )
            session = tuple(
                tx.exec_driver_sql(
                    "SELECT session_version,revoked_at FROM admin_sessions WHERE id=?",
                    (str(principal.admin_session_id),),
                ).one()
            )
            proof = tuple(
                tx.exec_driver_sql(
                    "SELECT revoked_at FROM loopback_session_proofs WHERE token_sha256=?",
                    (token_sha256,),
                ).one()
            )
            local_credential = tuple(
                tx.exec_driver_sql(
                    "SELECT active,revoked_at FROM auth_credentials WHERE id=?",
                    (str(local_credential_id),),
                ).one()
            )
            open_challenge = tuple(
                tx.exec_driver_sql(
                    "SELECT state,verified_at FROM authentication_challenges WHERE id=?",
                    (str(open_challenge_id),),
                ).one()
            )
            grant = tuple(
                tx.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant_id),),
                ).one()
            )
            action = tuple(
                tx.exec_driver_sql(
                    "SELECT status FROM action_proposals WHERE id=?",
                    (str(staged.proposal_id),),
                ).one()
            )
            closure_count = tx.exec_driver_sql(
                "SELECT count(*) FROM action_approval_event_evidence "
                "WHERE request_id=? AND record_kind='closure'",
                (str(staged.proposal_id),),
            ).scalar_one()
            return (
                credential,
                challenge,
                login_challenge,
                session,
                proof,
                local_credential,
                open_challenge,
                grant,
                action,
                closure_count,
            )

        async with owner_original(case.factory) as uow:
            try:
                (
                    credential,
                    challenge,
                    login_challenge,
                    session,
                    proof,
                    local_credential,
                    open_challenge,
                    grant,
                    action,
                    closure_count,
                ) = await uow.run_sync(final_rows)
            finally:
                await uow.rollback()

        assert tuple(credential) == (2, utc_storage(_NOW))
        assert challenge[0] == utc_storage(_NOW)
        assert login_challenge[0] == utc_storage(_NOW)
        assert tuple(session) == (2, utc_storage(_NOW))
        assert proof[0] == utc_storage(_NOW)
        assert tuple(local_credential) == (0, utc_storage(_NOW))
        assert tuple(open_challenge) == ("expired", utc_storage(_NOW))
        assert grant[0] == utc_storage(_NOW)
        assert action[0] == "pending"
        assert closure_count == 1

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
```

## Boundary

Apply only the imports/plugin addition, complete seed-helper replacement, accepted snapshot helper, and complete test replacement above. Do not alter other passkey tests or helpers. The fixture owns the sole factory/engine teardown; the test must not call `aclose`, construct another factory, reopen registration, replace the real authentication/owner scope/handler, or add manual cleanup. This document makes no source-edit, execution, static, native, installed, network, or Git claim.
