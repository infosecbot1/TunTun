# Metadata child-schedule accepted migration proposal

Source-only, complete replacement for one existing test definition / one case. No Python source was edited or executed for this proposal. ROOT owns application, static checks and native verification.

## Exact scope and reuse

Modify only `tests/integration/storage/test_owner_metadata_views.py::test_real_child_approvals_keep_independent_schedules_then_real_expiry`, currently lines 655–782, by replacing the entire definition with the decorated block below. The preceding persona test, following `test_wrong_household_and_exact_input_fail_before_source`, all legacy helpers and `runtime` remain byte-identical. No top-level import or plugin changes are required: the module already imports `_canonical_await` and already loads `tests.owner_lockout_support`; additional imports below are function-local.

The original file pin is `392eafb2b9b4c96588e8b5de117e27c51b3d6a26be4098f57fd82a84822e497e`. The reused helper source pin is `tests/integration/storage/test_owner_consent_views.py` at `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`.

Reuse `consent_support._profile(rt, "k2")` unchanged. Its existing accepted canonical operation writes the same original child fields: exact label `Asha 花 é 🌻`, real version-1 label encryption, guardian and guardian generation 1, active/authority/version 1, absent traits/reminder/revocation, and empty current consent IDs. It uses the same case factory and clock and owns no closer. It runs as its existing tracked setup operation before the test's tracked exercise, avoiding a duplicated child insertion helper or nested canonical worker. The receipt remains the original test's actual HMAC-signed thirty-day FACE consent with its original policy and disclosure, appended via the real receipt repository; do not substitute the enrollment module's differently labelled/policied seed helper.

The only new setup is local to this definition. It creates a separate explicitly synthetic persisted reader session for the exact same qualified owner and exact actual replacement credential. It reuses `ready.auth`, not an alternate authority or fabricated allow service. The existing real qualification session is read for a bounded unchanged-timestamps oracle and never rewritten. Historical refresh has `WHERE id=?`, checks exactly one row and targets only the separate reader session.

## Complete decorated replacement

```python
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_real_child_approvals_keep_independent_schedules_then_real_expiry(
    lockout_case: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from tuntun_core.adapters.identity.face_template_crypto import SqlCipherFaceTemplateCodec
    from tuntun_core.adapters.sqlcipher.crypto import RecordCipher
    from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
    from tuntun_core.services.identity.runtime import HmacReceiptSigner

    from tests.fixtures import owner_lockout_family as family_support
    from tests.fixtures.owner_lockout_custody import owner_original
    from tests.integration.identity import test_enrollment_sql as enrollment_support
    from tests.owner_lockout_support import _canonical_sql

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)
    keys = task1_test_identity_keys()
    assert keys.action_parameters.root_key == case.binding_root
    assert keys.action_parameters.key_id == case.binding_key_id
    assert ready.context.principal.owner_generation == 1
    assert ready.context.principal.profile_version == 1
    now = case.clock.now()
    # Synthetic persisted read authority, not a second WebAuthn ceremony.
    # Never change the genuine qualification session or its receipt linkage.
    principal = ready.context.principal.model_copy(
        update={
            "admin_session_id": uuid4(),
            "authenticated_at": now,
            "idle_expires_at": now + timedelta(minutes=15),
            "absolute_expires_at": now + timedelta(hours=8),
        }
    )
    assert principal.admin_session_id != ready.context.principal.admin_session_id
    rt = SimpleNamespace(
        factory=case.factory,
        clock=case.clock,
        keys=keys,
        household=principal.household_id,
        owner=principal.subject_id,
        crypto=case.services.profiles._profile_crypto,
        context=OwnerRequestContext(principal=principal),
        service=ready.auth,
    )
    case.services.authentication.require_uow_factory(rt.factory)
    case.services.enrollment_mutations.mutation_scope.require_uow_factory(rt.factory)
    rt.service.require_uow_factory(rt.factory)
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    rt.reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    # Reuse the already accepted canonical seed, including the exact original label.
    child = await consent_support._profile(rt, "k2")

    async def exercise() -> None:
        def read_qualification_session(tx: Any) -> tuple[Any, ...]:
            return tuple(
                tx.exec_driver_sql(
                    "SELECT authenticated_at,idle_expires_at,absolute_expires_at,revoked_at "
                    "FROM admin_sessions WHERE id=?",
                    (str(ready.context.principal.admin_session_id),),
                ).one()
            )

        qualification_session_before = await _canonical_sql(
            rt.factory, read_qualification_session
        )
        async with owner_original(rt.factory) as original:
            receipt = ready.qualified.receipt
            credential = (
                await original.webauthn_credentials.find_active_by_credential_id_hash_in_uow(
                    bytes.fromhex(receipt.replacement_credential_id_sha256), now=now
                )
            )
            assert credential.id == UUID(receipt.replacement_credential_id)
            assert credential.credential_version == receipt.replacement_credential_version
            assert credential.household_id == rt.household
            assert credential.subject_id == rt.owner
            assert credential.capability == "owner_admin"
            assert credential.owner_generation == principal.owner_generation
            assert credential.profile_version == principal.profile_version
            assert credential.rp_id == receipt.rp_id
            assert credential.origin == receipt.origin
            await original.admin_sessions.insert_in_uow(principal, None)

            def link_reader_session(tx: Any) -> None:
                changed = tx.exec_driver_sql(
                    "INSERT INTO webauthn_session_authorities "
                    "(admin_session_id,credential_id,credential_version,created_at) "
                    "VALUES (?,?,?,?)",
                    (
                        str(principal.admin_session_id),
                        str(credential.id),
                        credential.credential_version,
                        utc_storage(now),
                    ),
                ).rowcount
                assert changed == 1

            await original.run_sync(link_reader_session)
            assert await rt.service.require_current_in_uow(original, rt.context, now) is rt.context
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

        signer = HmacReceiptSigner(rt.keys.receipt.root_key, key_id=rt.keys.receipt.key_id)
        fields = (
            rt.household,
            child,
            ConsentPurpose.FACE,
            rt.owner,
            rt.owner,
            1,
            True,
            "phase1-v1",
            "phase1-disclosure-v1",
            now,
            now + timedelta(days=30),
        )
        key_id, receipt_hmac = signer.sign_fields("subject_consent_receipt", fields)
        consent = ConsentReceipt(
            id=uuid4(),
            household_id=rt.household,
            subject_id=child,
            actor_id=rt.owner,
            guardian_id=rt.owner,
            guardian_generation=1,
            purpose=ConsentPurpose.FACE,
            granted=True,
            policy_version="phase1-v1",
            disclosure_version="phase1-disclosure-v1",
            commitment_key_id=key_id,
            receipt_hmac=receipt_hmac,
            created_at=now,
            expires_at=now + timedelta(days=30),
        )
        async with owner_original(rt.factory) as uow:
            await uow.consent_receipts.append_replacing_current(
                consent, expected_latest_receipt_id=None, auth=object()
            )
            await uow.commit()
        codec = SqlCipherFaceTemplateCodec(RecordCipher(b"f" * 32, root_key_id="synthetic-face"))
        approved = []
        for index in range(2):
            rt.clock.advance(timedelta(minutes=1))
            command = enrollment_support._enrollment_request(
                rt.keys, rt.household, rt.owner, child, consent.id
            )
            # Preserve the original explicit synthetic direct-service auth input.
            # Genuine recovery qualification comes from qualified_family; no fresh
            # issued or consumed action grant is claimed for this AuthContext.
            session = await case.services.enrollments.request(
                command,
                enrollment_support._owner_passkey_auth(
                    rt.owner, command.action_binding, rt.clock.now()
                ),
            )
            encrypted = codec.encrypt_face_template(
                bytearray(b"synthetic-template"),
                household_id=rt.household,
                template_id=session.synthetic_template_id,
            )
            async with case.services.enrollment_mutations.mutation_scope.open() as uow:
                await case.services.enrollments.begin_capture_in_uow(uow, session.id)
                await case.services.enrollments.mark_calibrating_in_uow(uow, session.id)
                await uow.biometric_templates.write_preallocated_face_template(
                    template_id=session.synthetic_template_id,
                    enrollment_session_id=session.id,
                    household_id=rt.household,
                    subject_id=child,
                    model_version=f"synthetic-{index}",
                    encrypted_template=encrypted,
                    consent_receipt_id=consent.id,
                    now=rt.clock.now(),
                )
                await case.services.enrollments.complete_in_uow(
                    uow, session.id, (session.synthetic_template_id,), consent, rt.clock.now()
                )
                await uow.commit()
            approved.append((session, await rt.reader.enrollment(rt.context, session.id)))
        first, second = approved[0][1], approved[1][1]
        assert first.next_reenrollment_reminder_at != second.next_reenrollment_reminder_at
        assert await rt.reader.enrollment(rt.context, first.enrollment_id) == first

        def read_reminder(tx: Any) -> Any:
            return tx.exec_driver_sql(
                "SELECT next_reenrollment_reminder_at FROM subjects WHERE id=?", (str(child),)
            ).scalar_one()

        assert await _canonical_sql(rt.factory, read_reminder) == utc_storage(
            second.next_reenrollment_reminder_at
        )
        # Refresh only this synthetic reader session for the historical metadata read.
        rt.clock.advance(second.biometric_hard_expires_at + timedelta(seconds=1) - rt.clock.now())
        refreshed_principal = rt.context.principal.model_copy(
            update={
                "authenticated_at": rt.clock.now(),
                "idle_expires_at": rt.clock.now() + timedelta(minutes=15),
                "absolute_expires_at": rt.clock.now() + timedelta(hours=8),
            }
        )
        rt.context = OwnerRequestContext(principal=refreshed_principal)

        def refresh_reader_session(tx: Any) -> int:
            return tx.exec_driver_sql(
                "UPDATE admin_sessions SET authenticated_at=?,idle_expires_at=?,absolute_expires_at=? "
                "WHERE id=?",
                (
                    utc_storage(refreshed_principal.authenticated_at),
                    utc_storage(refreshed_principal.idle_expires_at),
                    utc_storage(refreshed_principal.absolute_expires_at),
                    str(refreshed_principal.admin_session_id),
                ),
            ).rowcount

        assert await _canonical_sql(rt.factory, refresh_reader_session, commit=True) == 1
        assert await rt.reader.enrollment(rt.context, first.enrollment_id) == first
        assert await rt.reader.enrollment(rt.context, second.enrollment_id) == second
        async with owner_original(rt.factory) as uow:
            await uow.biometric_templates.expire_template(
                approved[0][0].synthetic_template_id, rt.clock.now()
            )
            await uow.commit()
        revoked = await rt.reader.enrollment(rt.context, first.enrollment_id)
        assert revoked.state == "approved" and revoked.closed_at == first.closed_at
        assert revoked.next_reenrollment_reminder_at is revoked.biometric_hard_expires_at is None
        assert await rt.reader.enrollment(rt.context, second.enrollment_id) == second
        assert (
            await _canonical_sql(rt.factory, read_qualification_session)
            == qualification_session_before
        )

    await _canonical_await(rt.factory, exercise())
```

## Source checks and limitations

- The active credential method is the actual `SqlWebAuthnCredentialRepository.find_active_by_credential_id_hash_in_uow` (`owner_auth_repositories.py:581`), which reads the exact digest, requires no revocation and checks creation time before decoding the real record. The digest field is canonical hexadecimal in `OwnerLockoutQualificationV1`, so `bytes.fromhex` is the correct existing representation conversion. ID/version/household/owner/capability/generation/RP/origin are checked explicitly before linking the new session. No “first active credential” assumption is introduced.
- `AdminSessionPrincipal.model_copy` changes only the synthetic session ID and original time fields; all owner/version/access fields remain the genuine current values and actual `insert_in_uow` plus `require_current_in_uow` validate persisted authority. The session is deliberately synthetic test input, just as the original `runtime` is, not genuine passkey issuance. The actual credential, genuine qualification, real reader and real writer guard remain unchanged.
- The original child seed, consent creation and original synthetic reader session all used `auth._NOW`. The accepted version consistently anchors these values at the post-qualification accepted clock observation `now`; one-minute increments, thirty-day receipt lifetime, +15-minute/+8-hour reader expiry, and second hard deadline plus one second are preserved. The actual FakeClock supports `advance(timedelta)`; it is neither replaced nor rewound.
- Every original post-approval assertion remains, including both pre-expiry exact snapshot reads, the durable subject reminder, both post-deadline reads, actual committed first-template expiry, unchanged approved state/closed time, both suppressed first-template schedule fields, and final unchanged second snapshot. Only the durable read moves its SQL scalar into `_canonical_sql`. Additional assertions prove setup identity/session isolation, not a new behavioral matrix.
- The original `SqlOwnerMetadataReader` is built with the same accepted factory, keys, clock and real owner authority. Its constructor adds no facades or originals. Its own originals execute within the tracked exercise. Explicit reads return a materialized tuple/scalar; fixture writes return `None` or integer rowcount. No SQLAlchemy result crosses the callback boundary. The existing accepted child helper separately tracks and settles its owned setup original.
- The real enrollment scope continues to retain installation custody through its commits. Consent append and final template expiry preserve their original explicit same-factory transactions under `owner_original`. There is no second engine/factory, native acquisition, raw engine access, local `aclose`, observer mutation, shared fixture change, or registration-order change.
- The whole reader/write exercise retains the existing ten-second `_canonical_await` bound; genuine qualification runs before it through its existing bounded helpers. This source proposal does not claim native duration, success, installed/attended provenance or a fresh enrollment action grant. It preserves the original direct-service auth boundary rather than silently upgrading its evidence claim.

## ROOT-only finite application/verification handoff

1. Preserve the current complete file, independently review this exact block and the unchanged accepted `_profile` helper, then replace only this one definition. The intended full-builder expression reduction is one; unrelated legacy callers remain.
2. Apply formatter/import-lint changes only if required and inspect any resulting delta. No helper extraction, fixture changes or neighboring-test migration is part of this slice.
3. Run only `tests/integration/storage/test_owner_metadata_views.py::test_real_child_approvals_keep_independent_schedules_then_real_expiry` under the accepted selector/lifetime discipline. Any genuine setup or service failure must be retained and diagnosed rather than converted to denial or bypassed. No standalone legacy `runtime` execution is requested.
4. Independently compare all original oracles, policy/label/template fields and untouched file spans; include this single case in ROOT's later bounded regression partition only after the focused case and sole fixture cleanup are terminal. Prior totals overlap and are not additive.

This is a proposed test migration, not an implementation or a claim that the broader delivery goal is complete.
