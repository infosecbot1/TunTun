# Enrollment roundtrip singleton — complete source-only proposal

## Scope and acceptance boundary

Apply only to `tests/integration/identity/test_enrollment_sql.py`: two module imports, support-plugin declaration, one shared helper extraction with accepted wrapper, and the **first original roundtrip singleton**. No other test is selected or rewritten. ROOT alone applies Python and runs all verification; no Python/import/native execution was performed for this proposal.

The current module contains **16 top-level definitions: five helpers and eleven tests**. This proposal replaces only the original seed helper and first test, adds three helpers, and leaves **14 original definitions byte-identical** (four helpers plus ten tests). New total: 19 definitions. The factory-reopen test and ten outstanding full-builder expressions remain unchanged. Shared-helper behavior preservation is required because external callers still use its original interface.

This implements the explicitly reviewed design: actual existing recovery qualification, qualified owner/household remapping, original synthetic child rows and real signed FACE receipt, then the original direct synthetic AuthContext service call. It does not establish fresh grant consumption, action-coordinator enrollment, live biometrics or broader suite completion.

## 1. Exact imports and plugin

Insert immediately before the existing `from tests.identity_support import (`:

```python
from tests import owner_lockout_support as lockout_support
from tests.fixtures import owner_lockout_custody as custody_support
```

Insert after all imports, before `_POLICY_VERSION`:

```python
pytest_plugins = ("tests.owner_lockout_support",)
```

No eager family helper import is added. The single selected test resolves the module-qualified existing helper at runtime after fixture setup, avoiding any guessed import-cycle safety. All existing imports stay because unchanged legacy consumers need them. No guessed `case.keys`, `case.identity`, or `case.custody` attributes are used.

## 2. Replace the original seed helper with these four complete definitions

Exact replacement boundary: from `def _seed_child_face_consent(engine, keys: Task1IdentityKeyBundle, now):` through its original final `return household_id, owner_id, child_id, consent`, stopping before `def _enrollment_request(`. Insert the following definitions in this order.

The receipt preparer is the exact original deadline/signer/signing/ConsentReceipt construction body, plus its explicit return. The row helper is exactly the original child+receipt SQL body with one indentation level removed. The legacy wrapper keeps original four-UUID ordering, preparation before `engine.begin()`, exact first three household/owner/pointer writes, then the shared child/receipt writes in the same transaction. No signing or child SQL is duplicated.

```python
def _child_face_consent_receipt(
    keys: Task1IdentityKeyBundle,
    *,
    household_id: UUID,
    owner_id: UUID,
    child_id: UUID,
    consent_id: UUID,
    now,
) -> ConsentReceipt:
    consent_expires_at = now + timedelta(days=30)
    signer = HmacReceiptSigner(
        keys.receipt.root_key,
        key_id=keys.receipt.key_id,
    )
    key_id, receipt_hmac = signer.sign_fields(
        "subject_consent_receipt",
        _subject_consent_receipt_fields(
            household_id=household_id,
            subject_id=child_id,
            purpose=ConsentPurpose.FACE,
            actor_id=owner_id,
            guardian_id=owner_id,
            guardian_generation=1,
            granted=True,
            policy_version=_POLICY_VERSION,
            disclosure_version=_DISCLOSURE_VERSION,
            created_at=now,
            expires_at=consent_expires_at,
        ),
    )
    consent = ConsentReceipt(
        id=consent_id,
        household_id=household_id,
        subject_id=child_id,
        actor_id=owner_id,
        guardian_id=owner_id,
        guardian_generation=1,
        purpose=ConsentPurpose.FACE,
        granted=True,
        policy_version=_POLICY_VERSION,
        disclosure_version=_DISCLOSURE_VERSION,
        commitment_key_id=key_id,
        receipt_hmac=receipt_hmac,
        created_at=now,
        expires_at=consent_expires_at,
    )
    return consent


def _insert_child_face_consent_rows(
    connection,
    *,
    household_id: UUID,
    owner_id: UUID,
    child_id: UUID,
    consent_id: UUID,
    consent: ConsentReceipt,
    now,
) -> None:
    connection.exec_driver_sql(
        "INSERT INTO subjects "
        "(id,household_id,guardian_id,guardian_generation,profile_class,"
        "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
        "active,authority_generation,version,next_reenrollment_reminder_at,"
        "created_at,updated_at,revoked_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
        (
            str(child_id),
            str(household_id),
            str(owner_id),
            1,
            "k2",
            b"child-label".ljust(28, b"."),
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
            str(consent.id),
            str(consent.household_id),
            str(consent.subject_id),
            str(consent.actor_id),
            str(consent.guardian_id),
            consent.guardian_generation,
            consent.purpose.value,
            int(consent.granted),
            consent.policy_version,
            consent.disclosure_version,
            consent.commitment_key_id,
            consent.receipt_hmac,
            utc_storage(consent.created_at),
            utc_storage(consent.expires_at),
        ),
    )


def _seed_child_face_consent(engine, keys: Task1IdentityKeyBundle, now):
    household_id = uuid4()
    owner_id = uuid4()
    child_id = uuid4()
    consent_id = uuid4()
    consent = _child_face_consent_receipt(
        keys,
        household_id=household_id,
        owner_id=owner_id,
        child_id=child_id,
        consent_id=consent_id,
        now=now,
    )
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"household-label", "Asia/Singapore", utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(owner_id),
                str(household_id),
                None,
                0,
                "owner",
                b"owner-label".ljust(28, b"."),
                None,
                _receipt_ids_blob(()),
                1,
                1,
                1,
                None,
                utc_storage(now),
                utc_storage(now),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,?,?)",
            (str(household_id), str(owner_id), 1, utc_storage(now)),
        )
        _insert_child_face_consent_rows(
            connection,
            household_id=household_id,
            owner_id=owner_id,
            child_id=child_id,
            consent_id=consent_id,
            consent=consent,
            now=now,
        )
    return household_id, owner_id, child_id, consent


async def _seed_qualified_child_face_consent(case, ready, keys: Task1IdentityKeyBundle):
    assert ready.case is case
    principal = ready.context.principal
    qualified_scope = ready.qualified.run.scope
    household_id, owner_id = principal.household_id, principal.subject_id
    assert household_id == UUID(qualified_scope.household_id)
    assert owner_id == UUID(qualified_scope.owner_subject_id)
    assert keys.action_parameters.root_key == case.binding_root
    assert keys.action_parameters.key_id == case.binding_key_id

    async with custody_support.owner_original(case.factory) as original:
        owner = await original.profiles.get_scoped(household_id, owner_id)
        generation = await original.profiles.require_current_owner_guardian_generation(
            household_id, owner_id, case.clock.now()
        )
        assert owner.id == owner_id and owner.household_id == household_id
        assert owner.profile_class.value == "owner"
        assert owner.active and owner.revoked_at is None
        assert owner.version == principal.profile_version == qualified_scope.profile_version
        assert owner.authority_generation == qualified_scope.subject_authority_generation == 1
        assert generation == principal.owner_generation == qualified_scope.owner_generation == 1
        qualification = await original.owner_lockout.require_current_qualification_in_uow(
            qualified_scope, now=case.clock.now()
        )
        assert qualification == ready.qualified.receipt
        await original.rollback()

    child_id, consent_id = uuid4(), uuid4()
    now = case.clock.now()
    consent = _child_face_consent_receipt(
        keys,
        household_id=household_id,
        owner_id=owner_id,
        child_id=child_id,
        consent_id=consent_id,
        now=now,
    )

    def seed(connection):
        _insert_child_face_consent_rows(
            connection,
            household_id=household_id,
            owner_id=owner_id,
            child_id=child_id,
            consent_id=consent_id,
            consent=consent,
            now=now,
        )

    await lockout_support._canonical_sql(case.factory, seed, commit=True)
    async with custody_support.owner_original(case.factory) as original:
        current = await case.services.consents.require_current_in_uow(
            original, child_id, ConsentPurpose.FACE, case.clock.now()
        )
        assert current == consent
        qualification = await original.owner_lockout.require_current_qualification_in_uow(
            qualified_scope, now=case.clock.now()
        )
        assert qualification == ready.qualified.receipt
        await original.rollback()
    return household_id, owner_id, child_id, consent
```

The accepted wrapper is called only from the selected test's tracked exercise. It validates actual owner/scope/generation 1, reads the genuine current qualification before and after child insertion, and authenticates the actual signed current FACE receipt. It never updates household/owner/current-owner rows. Original random child/receipt IDs, generation/version, policy/disclosure, labels/pointer and 30-day consent expiry remain.

Its two read originals are real owned rollback originals. The seed callback only returns None; domain objects remain in the async exercise. `task1_test_identity_keys()` is the same deterministic test-material constructor used by `lockout_case`; action root/key ID are explicitly matched to exposed fixture bindings, and the real consent reader checks receipt-key interoperability. Two key bundles are not claimed object-identical.

## 3. Replace only the complete first decorated definition

Boundary: the original `@pytest.mark.asyncio` and `test_sql_enrollment_request_capture_calibrate_approval_roundtrip` body, ending immediately before the next test's `@pytest.mark.asyncio`/`@pytest.mark.parametrize("state", ...)` decorators.

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True)
async def test_sql_enrollment_request_capture_calibrate_approval_roundtrip(
    lockout_case,
    monkeypatch,
) -> None:
    # Resolve the existing genuine qualification helper after fixture setup.
    from tests.fixtures import owner_lockout_family as family_support

    case = lockout_case
    ready = await family_support.qualified_family(case, monkeypatch)

    async def exercise():
        keys = task1_test_identity_keys()
        clock = case.clock
        services = case.services
        custody = custody_support.owner_custody_for(case.factory)
        assert custody["factory"] is case.factory
        services.authentication.require_uow_factory(case.factory)
        services.enrollment_mutations.mutation_scope.require_uow_factory(case.factory)
        household_id, owner_id, child_id, consent = await _seed_qualified_child_face_consent(
            case, ready, keys
        )
        command = _enrollment_request(keys, household_id, owner_id, child_id, consent.id)
        # Preserve the original explicit synthetic direct-service auth input.
        # Genuine recovery qualification comes from qualified_family, not this
        # AuthContext; no freshly issued or consumed grant is claimed here.
        session = await services.enrollments.request(
            command,
            _owner_passkey_auth(owner_id, command.action_binding, clock.now()),
        )
        template_id = session.synthetic_template_id
        assert template_id is not None

        async with services.enrollment_mutations.mutation_scope.open() as uow:
            capturing = await services.enrollments.begin_capture_in_uow(
                uow,
                session.id,
            )
            calibrating = await services.enrollments.mark_calibrating_in_uow(
                uow,
                session.id,
            )
            await _insert_staged_template(
                uow,
                template_id=template_id,
                enrollment_session_id=session.id,
                subject_id=child_id,
                consent_id=consent.id,
                created_at=clock.now(),
            )
            approved = await services.enrollments.complete_in_uow(
                uow,
                session.id,
                (template_id,),
                consent,
                clock.now(),
            )
            await uow.commit()

        assert capturing.state == "capturing"
        assert calibrating.state == "calibrating"
        assert approved.state == "approved"
        assert approved.next_reenrollment_reminder_at == clock.now() + timedelta(days=180)
        assert approved.biometric_hard_expires_at == clock.now() + timedelta(days=365)

        def read_roundtrip(connection):
            enrollment_state = connection.exec_driver_sql(
                "SELECT state FROM enrollment_sessions WHERE id=?",
                (str(session.id),),
            ).scalar_one()
            template_expiry = connection.exec_driver_sql(
                "SELECT expires_at FROM biometric_templates WHERE id=?",
                (str(template_id),),
            ).scalar_one()
            return enrollment_state, template_expiry

        enrollment_state, template_expiry = await lockout_support._canonical_sql(
            case.factory, read_roundtrip
        )
        assert enrollment_state == "approved"
        assert template_expiry == utc_storage(clock.now() + timedelta(days=365))

    await lockout_support._canonical_await(case.factory, exercise())
```

## 4. Current API and ownership checks

- `family_support.qualified_family(case, monkeypatch)` accepts exactly those arguments and supports existing `reservation_inputs`. It returns `ready.case/context/qualified`, checks genuine revision-5 qualification and exact shared guard/scope, and owns its existing sequence of canonical workers. Call it **once outside** the later enrollment exercise; do not wrap it in another canonical worker.
- The selected exercise uses the same factory, real services and clock. Qualification completes before child/consent timestamps and auth `consumed_at` are sampled. No test clock replacement, backdating, sleep, generation mutation or timeout extension is proposed.
- `profiles.get_scoped(household_id, owner_id)`, `require_current_owner_guardian_generation(household_id, owner_id, now)`, `owner_lockout.require_current_qualification_in_uow(scope, now=...)` and `consents.require_current_in_uow(uow, child_id, FACE, now)` match current signatures.
- Original `EnrollmentService.request(command, auth)` opens its own actual installation mutation scope and checks current owner/profile/consent and real recovery qualification before creating/auditing. Its unstaged original binding is preserved. Do not substitute `fresh_passkey_grant`: it stages a proposal and would require the coordinator, changing this direct-service boundary.
- Service capture/calibrate/completion remain under the existing `services.enrollment_mutations.mutation_scope.open()`, with the original explicit commit. Staged template metadata helper is unchanged; its bytes remain synthetic metadata, not encrypted capture evidence.
- The final callback performs the same two exact original SQL queries and returns only the tuple of their scalar results. The original non-null ID, three state checks, reminder/hard-expiry checks and two durable-state checks all remain: **eight original explicit assertions**, plus added custody checks. The unchanged `_enrollment_request` helper's parameter-map assertion also remains.
- No new factory/engine, manual close, lease construction, native owner, qualification row, fake verifier or cleanup path is added. Existing fixture finalizer remains sole factory closer. Existing genuine prerequisite operations and service scopes retain their own real custody.

## 5. ROOT-only verification and remaining risk

Independently review the complete blocks before application. Preserve the full original module and compare: receipt preparer's original body; child/receipt row body after dedent; legacy four UUID calls, signer/deadline timing, first three SQL writes and original signature; all 14 other original definition spans; exact whole-file reconstruction with only documented edits. The shared extraction changes the legacy wrapper implementation intentionally, not its API or transaction semantics. Do not run its unsafe legacy consumers to manufacture a RED.

First run only the complete original roundtrip selector with its new local `reservation_inputs` parameter under existing accepted supervision. Preserve actual failures if present; no source proof establishes runtime success or timing. In particular confirm the qualified scope remains current after the new child insertion and both actual service scopes release cleanly. No new acceptance count beyond this one original singleton follows. Remaining ten enrollment definitions and the reopened-factory boundary are separate work.

Original source SHA-256: `b54a1696412bb38653291f74a5693e878d88843d34cce736ee106fa21f90beb5`.

## Pre-application correction record

ROOT caught an extraction dependency before application: the shared row body uses `consent_id` for `_receipt_ids_blob((consent_id,))`, but the initial helper signature omitted it. The corrected helper explicitly accepts `consent_id: UUID`, and both legacy and accepted wrappers pass their exact existing `consent_id`. The original child SQL body remains unchanged; no substitution with another ID or synthetic authorization was made. Initial source-equality checks missed this free-variable interface error. No Python source/runtime was affected by the proposal bug; independent approval must refer to these corrected bytes.
