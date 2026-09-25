# Adult reader shared-seed amendment

Standing minor internal design authority; no product or ownership changes. ROOT preflight found verbatim SQL seed duplication in the earlier proposal; that proposal's duplicate-helper design and unchanged-wrapper claim are superseded here. Shared pure row body is exact original engine context body with one indentation level removed. Both wrappers retain signer and consent-deadline construction before their transaction. The legacy wrapper retains its original full signature and same engine.begin; the accepted wrapper uses only existing canonical_sql(commit=True). Neither calls the other or substitutes an engine-shaped object.

This amendment authorizes exactly the original seed-wrapper body plus the new pure helper and owned wrapper; all other original helpers/tests stay unchanged apart from the original two selected reader replacements/import/plugin. No live legacy runtime is introduced. ROOT will verify original seed-body AST identity and both actual reader cases.

## Shared pure row body
```python
def _seed_adult_enrolled_template_rows(
    connection,
    signer: HmacReceiptSigner,
    codec: SqlCipherFaceTemplateCodec,
    *,
    household_id: UUID,
    now,
    consent_expires_at,
    count: int,
    create_household: bool,
) -> None:
    if create_household:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"household-label", "Asia/Singapore", utc_storage(now)),
        )
    for _index in range(count):
        subject_id, consent_id, enrollment_id, template_id = (
            uuid4(),
            uuid4(),
            uuid4(),
            uuid4(),
        )
        key_id, receipt_hmac = signer.sign_fields(
            "subject_consent_receipt",
            _subject_consent_receipt_fields(
                household_id=household_id,
                subject_id=subject_id,
                purpose=ConsentPurpose.FACE,
                actor_id=subject_id,
                guardian_id=None,
                guardian_generation=None,
                granted=True,
                policy_version="phase1-identity-test-v1",
                disclosure_version="phase1-biometric-disclosure-v1",
                created_at=now,
                expires_at=consent_expires_at,
            ),
        )
        encrypted = codec.encrypt_face_template(
            bytearray(b"small-synthetic-template"),
            household_id=household_id,
            template_id=template_id,
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                None,
                0,
                "adult",
                b"adult-label".ljust(28, b"."),
                None,
                _receipt_ids_blob((consent_id,)),
                1,
                1,
                1,
                None,
                utc_storage(now),
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,"
            "purpose,granted,policy_version,disclosure_version,commitment_key_id,"
            "receipt_hmac,created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(consent_id),
                str(household_id),
                str(subject_id),
                str(subject_id),
                None,
                None,
                "face",
                1,
                "phase1-identity-test-v1",
                "phase1-biometric-disclosure-v1",
                key_id,
                receipt_hmac,
                utc_storage(now),
                utc_storage(consent_expires_at),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO enrollment_sessions "
            "(id,subject_id,modality,state,auth_receipt_id,consent_receipt_id,"
            "reenrollment_days,created_at,expires_at,closed_at,synthetic_template_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(enrollment_id),
                str(subject_id),
                "face",
                "approved",
                str(uuid4()),
                str(consent_id),
                180,
                utc_storage(now),
                utc_storage(now + timedelta(minutes=5)),
                utc_storage(now),
                str(template_id),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO biometric_templates "
            "(id,enrollment_session_id,subject_id,modality,model_version,ciphertext,nonce,"
            "wrapped_dek,root_key_id,consent_receipt_id,created_at,expires_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(template_id),
                str(enrollment_id),
                str(subject_id),
                "face",
                _MODEL_VERSION,
                encrypted.ciphertext,
                encrypted.nonce_envelope,
                encrypted.wrapped_dek,
                encrypted.root_key_id,
                str(consent_id),
                utc_storage(now),
                None,
            ),
        )
```

## Existing legacy wrapper replacement
```python
def _seed_adult_enrolled_templates(
    database: MigratedDatabase,
    keys: Task1IdentityKeyBundle,
    codec: SqlCipherFaceTemplateCodec,
    *,
    household_id: UUID,
    now,
    count: int,
    create_household: bool,
) -> None:
    signer = HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)
    consent_expires_at = now + timedelta(days=1)
    with database.engine.begin() as connection:
        _seed_adult_enrolled_template_rows(
            connection,
            signer,
            codec,
            household_id=household_id,
            now=now,
            consent_expires_at=consent_expires_at,
            count=count,
            create_household=create_household,
        )
```

## Accepted wrapper
```python
async def _seed_adult_enrolled_templates_owned(
    factory: AsyncUnitOfWorkFactory,
    keys: Task1IdentityKeyBundle,
    codec: SqlCipherFaceTemplateCodec,
    *,
    household_id: UUID,
    now,
    count: int,
    create_household: bool,
) -> None:
    signer = HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)
    consent_expires_at = now + timedelta(days=1)

    def seed(connection):
        _seed_adult_enrolled_template_rows(
            connection,
            signer,
            codec,
            household_id=household_id,
            now=now,
            consent_expires_at=consent_expires_at,
            count=count,
            create_household=create_household,
        )

    await lockout_support._canonical_sql(factory, seed, commit=True)
```

The two full test replacements and import/plugin additions remain exactly adult-reader-plan.md Tasks1,3,4. No legacy helper retirement: the child revalidation caller keeps the same function signature and transaction behavior. No production, fixture, factory, native lifetime, auth/qualification, network or installed-state change.

- [ ] Independent source re-review before ROOT applies.
- [ ] Exact old With body versus shared function AST equality, legacy wrapper same signature/signer/deadline/acquisition, all unselected neighbors preserved.
- [ ] ROOT expiry/64→65 and final88 runtime plus statics/pins; retain failures if any.
