# Biometric and transactional revocation — exact accepted-custody proposal

ROOT alone applies Python or executes imports/tests/statics/native operations. This source-only proposal changes exactly two original singleton definitions in `tests/integration/identity/test_subject_revocation_handlers.py`; no production, fixture, shared helper, constructor-negative test, engine/factory lifetime or cleanup change is proposed.

Baseline module SHA-256: `fc0a6614b01a5563f51ea3b553f82800e326d0529bbfdfcb90d1e3415318ded7`. Read the complete relevant originals and `revocation-five-next-plan.md` (pin `f6c1cdf915df7bd4a0d9778aea9d13738b6c4d6ba6b6bcf53b5351ebea2a9ea4`).

## Imports and exact dependencies

Add the module alias and extend the existing custody import:

```python
from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
```

Retain the module's existing `pytest_plugins = ("tests.owner_lockout_support",)` declaration, all imports used by legacy tests, and the unchanged helpers. Do not add an eager import of canonical functions. `pytest`, `UUID`, `uuid4`, `timedelta`, `json`, `cast`, `rfc8785`, `Rfc8785Value`, `ActionBinding`, `Commitment`, `commit_private`, `AssuranceLevel`, `AuthContext`, `ConsentPurpose`, `RevokeConsent`, `_receipt_ids_blob`, `HmacReceiptSigner`, `_subject_consent_receipt_fields`, `consent_parameters`, `utc_storage`, `canonical_bytes`, `_route_envelope`, and `IdentityUnitOfWork` already exist in the module.

Both definitions locally select `lockout_case[identity_base]`. Aliases point to the fixture's actual composed objects; no service/factory/authority is reconstructed. All work occurs inside one `lockout_support._canonical_await` exercise per case. SQL callbacks use the actual original via `_canonical_sql`, consume every SQL result locally, and return only `None` or materialized builtin tuples/scalars. The original fixed additional adult household/subject IDs are retained and do not replace or mutate the accepted fixture owner/credential.

## Replacement 1 — real biometric consent cascade

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_biometric_consent_revocation_handler_revokes_live_face_authority_rows(
    lockout_case,
) -> None:
    case = lockout_case

    async def exercise():
        container, services = case.identity, case.services
        uow_factory, budget_guard = case.factory, case.budget_guard
        keys, clock = case.keys, case.clock
        assert case.phase == "identity_base"
        assert case.custody["factory"] is uow_factory
        assert container.identity_services is services
        assert container.budget_guard is budget_guard
        household_id = UUID("00000000-0000-4000-8000-00000000b001")
        subject_id = UUID("00000000-0000-4000-8000-00000000b002")
        device_id = UUID("00000000-0000-4000-8000-00000000b003")
        session_id = UUID("00000000-0000-4000-8000-00000000b004")
        face_consent_id = UUID("00000000-0000-4000-8000-00000000b005")
        face_enrollment_id = UUID("00000000-0000-4000-8000-00000000b006")
        face_template_id = UUID("00000000-0000-4000-8000-00000000b007")
        voice_template_id = UUID("00000000-0000-4000-8000-00000000b008")
        now = clock.now()
        later = now + timedelta(days=30)
        receipt_signer = HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)
        receipt_key_id, receipt_hmac = receipt_signer.sign_fields(
            "subject_consent_receipt",
            _subject_consent_receipt_fields(
                household_id=household_id,
                subject_id=subject_id,
                purpose=ConsentPurpose.FACE,
                actor_id=subject_id,
                guardian_id=None,
                guardian_generation=None,
                granted=True,
                policy_version="phase1-v1",
                disclosure_version="phase1-disclosure-v1",
                created_at=now,
                expires_at=None,
            ),
        )

        def seed(connection):
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES (?,?,?,?)",
                (str(household_id), b"household-label", "Asia/Singapore", utc_storage(now)),
            )
            connection.exec_driver_sql(
                "INSERT INTO devices "
                "(id,household_id,kind,certificate_fingerprint,signing_public_key,signing_key_id,"
                "last_sequence,paired_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,NULL)",
                (
                    str(device_id),
                    str(household_id),
                    "reachy",
                    "fixture-face-voice-handler",
                    b"public-key",
                    "fixture-signing-key",
                    1,
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(household_id),
                    None,
                    0,
                    "adult",
                    b"profile-label-ciphertext-has-enough-bytes",
                    None,
                    _receipt_ids_blob((face_consent_id,)),
                    1,
                    1,
                    1,
                    None,
                    utc_storage(now),
                    utc_storage(now),
                    None,
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO sessions "
                "(id,household_id,device_id,state,speaker_subject_id,opened_at,last_activity_at,"
                "closed_at) VALUES (?,?,?,?,?,?,?,NULL)",
                (
                    str(session_id),
                    str(household_id),
                    str(device_id),
                    "active",
                    str(subject_id),
                    utc_storage(now),
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO consent_receipts "
                "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
                "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
                "created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(face_consent_id),
                    str(household_id),
                    str(subject_id),
                    str(subject_id),
                    None,
                    None,
                    "face",
                    1,
                    "phase1-v1",
                    "phase1-disclosure-v1",
                    receipt_key_id,
                    receipt_hmac,
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO enrollment_sessions "
                "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
                "reenrollment_days,created_at,expires_at,closed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(face_enrollment_id),
                    str(subject_id),
                    "face",
                    "capturing",
                    str(uuid4()),
                    str(face_consent_id),
                    180,
                    utc_storage(now),
                    utc_storage(later),
                ),
            )
            for template_id, modality in (
                (face_template_id, "face"),
                (voice_template_id, "voice"),
            ):
                connection.exec_driver_sql(
                    "INSERT INTO biometric_templates "
                    "(id,enrollment_session_id,subject_id,modality,model_version,ciphertext,"
                    "nonce,wrapped_dek,root_key_id,consent_receipt_id,created_at,"
                    "expires_at,revoked_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                    (
                        str(template_id),
                        str(face_enrollment_id) if modality == "face" else None,
                        str(subject_id),
                        modality,
                        f"{modality}-model-v1",
                        b"template-ciphertext",
                        b"n" * 12,
                        b"wrapped-dek",
                        keys.profile.key_id,
                        str(face_consent_id),
                        utc_storage(now),
                        utc_storage(later),
                    ),
                )

        await lockout_support._canonical_sql(uow_factory, seed, commit=True)
        binding = ActionBinding(
            household_id=household_id,
            proposal_id=uuid4(),
            turn_id=uuid4(),
            idempotency_key=uuid4(),
            action_name="consent.revoke",
            resource_type="consent",
            resource_id=subject_id,
            parameter_commitment=Commitment(
                algorithm="HMAC-SHA-256",
                key_id=keys.action_parameters.key_id,
                value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            ),
            policy_version="phase1-v1",
            session_id=session_id,
            subject_id=subject_id,
        )
        command = RevokeConsent(
            subject_id=subject_id,
            actor_id=subject_id,
            purpose=ConsentPurpose.FACE,
            expected_latest_receipt_id=face_consent_id,
            guardian_generation=None,
            policy_version="phase1-v1",
            disclosure_version="phase1-disclosure-v1",
            action_binding=binding,
        )
        bound_command = command.model_copy(
            update={
                "action_binding": binding.model_copy(
                    update={
                        "parameter_commitment": commit_private(
                            keys.action_parameters.root_key,
                            keys.action_parameters.key_id,
                            "action.parameters",
                            rfc8785.dumps(cast(Rfc8785Value, consent_parameters(command))),
                        )
                    }
                )
            }
        )
        # Original nonfamily service input, not an issued grant or family qualification.
        auth = AuthContext(
            grant_id=uuid4(),
            subject_id=subject_id,
            binding=bound_command.action_binding,
            assurance=AssuranceLevel.PASSKEY_VERIFIED,
            assurance_source="passkey",
            consumed_at=now,
        )

        revoked = await services.consents.revoke(bound_command, auth)
        revocation_time = revoked.created_at

        def read_state(connection):
            speaker_subject_id, last_activity_at = connection.exec_driver_sql(
                "SELECT speaker_subject_id,last_activity_at FROM sessions WHERE id=?",
                (str(session_id),),
            ).one()
            face_state, face_closed_at = connection.exec_driver_sql(
                "SELECT state,closed_at FROM enrollment_sessions WHERE id=?",
                (str(face_enrollment_id),),
            ).one()
            face_template = tuple(
                connection.exec_driver_sql(
                    "SELECT revoked_at,expires_at FROM biometric_templates WHERE id=?",
                    (str(face_template_id),),
                ).one()
            )
            voice_template = tuple(
                connection.exec_driver_sql(
                    "SELECT revoked_at,expires_at FROM biometric_templates WHERE id=?",
                    (str(voice_template_id),),
                ).one()
            )
            erasure_audit_count = sum(
                json.loads(str(body))["action_code"]
                == "identity.biometric_template.erasure_requested"
                for (body,) in connection.exec_driver_sql(
                    "SELECT canonical_body_json FROM audit_receipts",
                ).all()
            )
            return (
                speaker_subject_id,
                last_activity_at,
                face_state,
                face_closed_at,
                face_template,
                voice_template,
                erasure_audit_count,
            )

        (
            speaker_subject_id,
            last_activity_at,
            face_state,
            face_closed_at,
            face_template,
            voice_template,
            erasure_audit_count,
        ) = await lockout_support._canonical_sql(uow_factory, read_state)
        assert speaker_subject_id is None
        assert last_activity_at == utc_storage(revocation_time)
        assert (face_state, face_closed_at) == ("cancelled", utc_storage(revocation_time))
        assert face_template == (utc_storage(revocation_time), utc_storage(revocation_time))
        assert voice_template == (None, utc_storage(later))
        assert erasure_audit_count == 1

    await lockout_support._canonical_await(case.factory, exercise())
```

`services.consents` is asserted to be the original composed container's service. Its real `revoke` still opens/commits its own installation mutation scope inside the tracked task; it is not wrapped in a new outer original or replaced with a direct handler. The returned `revoked.created_at` remains the time oracle. The full audit scan still filters only the exact erasure action code; no accepted fixture rows are deleted to force an empty store.

## Replacement 2 — implicit rollback, then explicit committed handler effects

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_transactional_revocation_handlers_mutate_real_authority_rows_and_rollback(
    lockout_case,
) -> None:
    case = lockout_case

    async def exercise():
        container, services = case.identity, case.services
        uow_factory, budget_guard = case.factory, case.budget_guard
        clock = case.clock
        assert case.phase == "identity_base"
        assert case.custody["factory"] is uow_factory
        assert container.identity_services is services
        assert container.budget_guard is budget_guard
        subject_id = UUID("00000000-0000-4000-8000-000000000111")
        household_id = UUID("00000000-0000-4000-8000-000000000112")
        consent_id = UUID("00000000-0000-4000-8000-000000000113")
        authorization_id = UUID("00000000-0000-4000-8000-000000000117")
        now = clock.now()
        expires = now + timedelta(days=90)
        route_key = f"route.authorization.{authorization_id}"
        route_json = canonical_bytes(
            _route_envelope(
                authorization_id=authorization_id,
                household_id=household_id,
                subject_id=subject_id,
                consent_id=consent_id,
                expires_at=now + timedelta(seconds=30),
            )
        ).decode("utf-8")

        def seed(connection):
            connection.exec_driver_sql(
                "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                "VALUES (?,?,?,?)",
                (str(household_id), b"label", "Asia/Singapore", utc_storage(now)),
            )
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(household_id),
                    None,
                    0,
                    "adult",
                    b"profile-label-ciphertext-has-enough-bytes",
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    utc_storage(now),
                    utc_storage(now),
                    None,
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO consent_receipts "
                "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
                "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
                "created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(consent_id),
                    str(household_id),
                    str(subject_id),
                    str(subject_id),
                    None,
                    None,
                    "face",
                    1,
                    "phase1-v1",
                    "phase1-disclosure-v1",
                    "test",
                    b"h" * 32,
                    utc_storage(now),
                    None,
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO enrollment_sessions "
                "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
                "reenrollment_days,created_at,expires_at,closed_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(UUID("00000000-0000-4000-8000-000000000114")),
                    str(subject_id),
                    "face",
                    "capturing",
                    str(UUID("00000000-0000-4000-8000-000000000115")),
                    str(consent_id),
                    180,
                    utc_storage(now),
                    utc_storage(expires),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO biometric_templates "
                "(id,enrollment_session_id,subject_id,modality,model_version,ciphertext,nonce,"
                "wrapped_dek,root_key_id,consent_receipt_id,created_at,expires_at,revoked_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
                (
                    str(UUID("00000000-0000-4000-8000-000000000116")),
                    str(UUID("00000000-0000-4000-8000-000000000114")),
                    str(subject_id),
                    "face",
                    "face-v1",
                    b"ciphertext",
                    b"nonce",
                    b"wrapped",
                    "root-v1",
                    str(consent_id),
                    utc_storage(now),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO runtime_settings(key,value_json,version,updated_at) VALUES(?,?,1,?)",
                (route_key, route_json, utc_storage(now)),
            )

        await lockout_support._canonical_sql(uow_factory, seed, commit=True)

        async with owner_original(uow_factory) as uow:
            identity_uow = cast(IdentityUnitOfWork, uow)
            await container.transactional_subject_revocation_handlers["enrollments"].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            await container.transactional_subject_revocation_handlers[
                "biometric_templates"
            ].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            await container.transactional_subject_revocation_handlers[
                "provider_routes"
            ].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            # Deliberately no commit or explicit rollback: test the original exit behavior.

        def read_rolled_back(connection):
            enrollment = tuple(
                connection.exec_driver_sql(
                    "SELECT state,closed_at FROM enrollment_sessions WHERE subject_id=?",
                    (str(subject_id),),
                ).one()
            )
            template = tuple(
                connection.exec_driver_sql(
                    "SELECT revoked_at,expires_at FROM biometric_templates WHERE subject_id=?",
                    (str(subject_id),),
                ).one()
            )
            stored_route = connection.exec_driver_sql(
                "SELECT value_json FROM runtime_settings WHERE key=?",
                (route_key,),
            ).scalar_one()
            return enrollment, template, stored_route

        enrollment, template, stored_route = await lockout_support._canonical_sql(
            uow_factory, read_rolled_back
        )
        assert enrollment == ("capturing", None)
        assert template == (None, None)
        assert stored_route == route_json

        async with owner_original(uow_factory) as uow:
            identity_uow = cast(IdentityUnitOfWork, uow)
            await container.transactional_subject_revocation_handlers["enrollments"].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            await container.transactional_subject_revocation_handlers[
                "biometric_templates"
            ].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            await container.transactional_subject_revocation_handlers[
                "provider_routes"
            ].revoke_in_uow(
                identity_uow,
                household_id=household_id,
                subject_id=subject_id,
                through_generation=1,
                reason="test",
                now=now,
            )
            await uow.commit()

        def read_committed(connection):
            enrollment = tuple(
                connection.exec_driver_sql(
                    "SELECT state,closed_at FROM enrollment_sessions WHERE subject_id=?",
                    (str(subject_id),),
                ).one()
            )
            template = tuple(
                connection.exec_driver_sql(
                    "SELECT revoked_at,expires_at FROM biometric_templates WHERE subject_id=?",
                    (str(subject_id),),
                ).one()
            )
            route_count = connection.exec_driver_sql(
                "SELECT count(*) FROM runtime_settings WHERE key=?",
                (route_key,),
            ).scalar_one()
            return enrollment, template, route_count

        enrollment, template, route_count = await lockout_support._canonical_sql(
            uow_factory, read_committed
        )
        assert enrollment == ("cancelled", utc_storage(now))
        assert template == (utc_storage(now), utc_storage(now))
        assert route_count == 0

    await lockout_support._canonical_await(case.factory, exercise())
```

The transaction fixture's `b"h" * 32` receipt and already-capturing enrollment remain direct relational handler inputs, not signed-consent or enrollment issuance claims. No key bundle is needed for that direct handler test; the original route envelope and exact IDs/data remain. In particular, do not replace its first mutation block with `_canonical_sql(..., commit=False)` or insert `await uow.rollback()` there: the original test specifically observes implicit rollback on context exit. The later canonical read's own rollback does not supply rollback for that prior, already-exited mutation original.

## ROOT-only acceptance handoff

- Two definitions / two original singleton cases; all six biometric final assertions and all three-before/three-after transactional assertions are retained.
- All original seed/read SQL statements, values, IDs, receipt-pointer blob, HMAC field inputs, parameter commitment, route envelope, service/handler call order and time derivations are retained. One long biometric column string is split at a different adjacent-literal boundary with the identical concatenated SQL.
- Setup callbacks return `None`. Biometric read returns only seven primitive/tuple values; transactional reads return two exact tuples plus a string/count. SQLAlchemy rows do not cross `run_sync`.
- No raw engine, factory construction, local factory close, nested canonical task, fake qualification, family-policy change or whole-module marker is introduced. Preserve neighboring definitions/helpers byte-for-byte, apart from ROOT's shared import delta.
- ROOT must review/apply the exact decorated blocks, perform its genuine scoped runtime/static checks, and retain actual results. This artifact makes no runtime, broad-suite, installed/home or full-goal acceptance claim.
