# Qualified enrollment roundtrip Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development for independent source/code review. ROOT alone applies Python and runs any runtime/static tool.

**Goal:** Restore the complete original child enrollment roundtrip under accepted async custody using genuine existing recovery qualification.

**Architecture:** Existing reservation_inputs/qualified_family owns the real prerequisite; the exact verified owner/household replace only random parent IDs. One later canonical exercise seeds the original synthetic child/real signed FACE receipt, invokes the unchanged direct-service auth boundary and preserves requested→capture→calibrate→approve plus durable expiry checks.

**Tech Stack:** Existing pytest, Python, real SQLCipher repositories, installed-offline mutation scope, genuine recovery records/HMAC, existing canonical worker/original helpers.

## Constraints and decisions

Previous goal turn: PROGRESS (final88 terminal408820 and audit e6f886).
Existing linked worktree07b31f, no submodule bfb6ce, same feature branch. No Git writes.
Source target b54a1696/34805chars preserved exact in enrollment-roundtrip-original-source.md and /private/tmp/tuntun-enrollment-roundtrip.Ye5SeM/original.py.
Actual APIs/source read d93f7d/e9021b/9c2161/f28dce; design197118/0a0b7c.
ROOT alone edits/runs Python/native; agents source-only shell and Markdown.
180-second process-group supervisor,512MiB floor,max2groups,nativealone,
no bytecode/pytest cache; existing .venv; unique /private/tmp/tuntun-enrollment-roundtrip.Ye5SeM.
No new engine/factory/reopen/transfer/native owner/fake cleanup/quarantine clear.
No Git/install/network/listener/installedDB/credentials/nativeauth/VPN/robot.
Preserve all dirty work. Exact selectors only; never run whole legacy module.

Standing user approval covers small internal design changes: genuine qualification
and exact parent remapping. Reject raw qualification rows/allow mocks/earlier-denial
replacement; reject staged-grant coordinator substitution because original direct
service boundary must remain. This is not fresh grant-consumption/live biometric proof.
No visual or additional product question is needed.

## Finite work

- [x] Fully inspect original helper/test, actual existing genuine qualification and service APIs; preserve baseline source.
- [x] Baseline genuine phase5 coordinator enrollment: b834f6,1pass16.48s,exit0. Separate from selected original roundtrip; saved baseline.json.
- [x] Corrected helper review5312df/27748d accepted. ROOT caught missing extracted consent_id; corrected f5670c5c includes parameter and both forwarders; applied after test-first RED.
- [x] Test-first629314: exact roundtrip failed for missing _seed_qualified_child_face_consent after genuine qualification. Missing test-setup capability RED, not production behavioral/security finding.
- [x] Corrected shared helpers applied; same singleton GREEN113564,1pass13.84s. No unexpected behavioral failure.
- [x] Whole-file reconstruction34805→39055 f6f8e1;14unselected original definitions byte-identical; original signing/childSQL exact and legacy5SQL/fourUUID/transaction semantics retained.
- [x] Final Ruffda7185/format81a263/ASTca5666 pass; applied review667590 accepts. Formatter7eddc1 added exactly2blanklines.
- [x] Final90 terminal3d0e79;25pins match40fedd; inventory47outstanding/21files (48total/22files); independent final audit ROOT-read305201 ACCEPT; four checkpoints updated. Fullgoal ACTIVE.

No production code is being implemented. Existing roundtrip oracles are the
behavioral specification; no unsafe legacy execution is used to manufacture RED.

## Complete first test implementation (before helper availability)

Import only:
```python
from tests import owner_lockout_support as lockout_support
from tests.fixtures import owner_lockout_custody as custody_support
```

Plugin only:
```python
pytest_plugins = ("tests.owner_lockout_support",)
```

Replace only the original complete decorated first roundtrip definition:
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

## Shared helper implementation

ROOT read corrected section2; complete code follows, subject to independent review.
All14other original definitions, reopening case and external legacy consumers
remain unchanged/unexecuted. Search custody proposal remains a separate queued
slice and must not mutate the shared fixture during this verification.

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
