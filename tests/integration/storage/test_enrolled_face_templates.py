from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import cast
from uuid import UUID, uuid4

import pytest
from tuntun_core.adapters.identity.face_template_crypto import SqlCipherFaceTemplateCodec
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.crypto import RecordCipher
from tuntun_core.adapters.sqlcipher.identity_repositories import _receipt_ids_blob
from tuntun_core.bootstrap.container import (
    Task1IdentityContainer,
    build_task1_identity_container,
)
from tuntun_core.bootstrap.enrolled_face_templates import build_enrolled_face_template_reader
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
from tuntun_core.services.identity.consent import (
    ConsentDenied,
    _subject_consent_receipt_fields,
)
from tuntun_core.services.identity.enrolled_face_templates import (
    EnrolledFaceTemplateReader,
    EnrolledFaceTemplatesDenied,
    EnrolledFaceTemplateSnapshot,
)
from tuntun_core.services.identity.face_enrollment import FaceTemplateCiphertext
from tuntun_core.services.identity.runtime import HmacReceiptSigner, Task1IdentityKeyBundle
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork

from tests import owner_lockout_support as lockout_support
from tests.identity_support import (
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.integration.identity.test_enrollment_sql import (
    _enrollment_request,
    _owner_passkey_auth,
    _seed_child_face_consent,
)
from tests.integration.storage.conftest import MigratedDatabase

pytest_plugins = ("tests.owner_lockout_support",)

_MODEL_VERSION = "face-yunet-sface:synthetic-v1"


@dataclass(slots=True)
class EnrolledChild:
    database: MigratedDatabase
    clock: object
    keys: Task1IdentityKeyBundle
    household_id: UUID
    owner_id: UUID
    child_id: UUID
    consent: ConsentReceipt
    factory: AsyncUnitOfWorkFactory
    container: Task1IdentityContainer
    reader: EnrolledFaceTemplateReader
    codec: SqlCipherFaceTemplateCodec
    plaintext: bytearray
    enrollment_id: UUID
    template_id: UUID
    encrypted: FaceTemplateCiphertext
    snapshot: EnrolledFaceTemplateSnapshot


@asynccontextmanager
async def _enrolled_child(
    database: MigratedDatabase,
    clock: object,
) -> AsyncIterator[EnrolledChild]:
    keys = task1_test_identity_keys()
    now = clock.now()  # type: ignore[attr-defined]
    household_id, owner_id, child_id, consent = _seed_child_face_consent(
        database.engine,
        keys,
        now,
    )
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        database.engine, clock, keys
    )  # type: ignore[arg-type]
    container = build_task1_identity_container(
        factory, clock, keys, budget_guard=factory_budget_guard
    )  # type: ignore[arg-type]
    reader = build_enrolled_face_template_reader(
        async_uow_factory=factory,
        consents=container.identity_services.consents,
        clock=clock,  # type: ignore[arg-type]
    )
    codec = SqlCipherFaceTemplateCodec(RecordCipher(b"f" * 32, root_key_id="face-template-test-v1"))
    plaintext = bytearray(b"synthetic-face-template")
    try:
        command = _enrollment_request(keys, household_id, owner_id, child_id, consent.id)
        session = await container.identity_services.enrollments.request(
            command,
            _owner_passkey_auth(owner_id, command.action_binding, now),
        )
        template_id = session.synthetic_template_id
        assert template_id is not None
        encrypted = codec.encrypt_face_template(
            plaintext,
            household_id=household_id,
            template_id=template_id,
        )
        async with container.identity_services.enrollment_mutations.mutation_scope.open() as uow:
            await container.identity_services.enrollments.begin_capture_in_uow(uow, session.id)
            await container.identity_services.enrollments.mark_calibrating_in_uow(uow, session.id)
            await uow.biometric_templates.write_preallocated_face_template(
                template_id=template_id,
                enrollment_session_id=session.id,
                household_id=household_id,
                subject_id=child_id,
                model_version=_MODEL_VERSION,
                encrypted_template=encrypted,
                consent_receipt_id=consent.id,
                now=now,
            )
            await container.identity_services.enrollments.complete_in_uow(
                cast(IdentityUnitOfWork, uow),
                session.id,
                (template_id,),
                consent,
                now,
            )
            await uow.commit()
        snapshot = await reader.snapshot(
            household_id=household_id,
            model_version=_MODEL_VERSION,
        )
        yield EnrolledChild(
            database=database,
            clock=clock,
            keys=keys,
            household_id=household_id,
            owner_id=owner_id,
            child_id=child_id,
            consent=consent,
            factory=factory,
            container=container,
            reader=reader,
            codec=codec,
            plaintext=plaintext,
            enrollment_id=session.id,
            template_id=template_id,
            encrypted=encrypted,
            snapshot=snapshot,
        )
    finally:
        plaintext[:] = b"\x00" * len(plaintext)
        await factory.aclose()


def _counts(database: MigratedDatabase) -> tuple[int, ...]:
    with database.engine.connect() as connection:
        return tuple(
            connection.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one()
            for table in (
                "subjects",
                "consent_receipts",
                "enrollment_sessions",
                "biometric_templates",
                "audit_receipts",
            )
        )


def _replace_consent_expiry(
    enrolled: EnrolledChild,
    *,
    expires_at,
) -> None:
    signer = HmacReceiptSigner(
        enrolled.keys.receipt.root_key,
        key_id=enrolled.keys.receipt.key_id,
    )
    key_id, receipt_hmac = signer.sign_fields(
        "subject_consent_receipt",
        _subject_consent_receipt_fields(
            household_id=enrolled.household_id,
            subject_id=enrolled.child_id,
            purpose=ConsentPurpose.FACE,
            actor_id=enrolled.owner_id,
            guardian_id=enrolled.owner_id,
            guardian_generation=1,
            granted=True,
            policy_version=enrolled.consent.policy_version,
            disclosure_version=enrolled.consent.disclosure_version,
            created_at=enrolled.consent.created_at,
            expires_at=expires_at,
        ),
    )
    with enrolled.database.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE consent_receipts SET commitment_key_id=?,receipt_hmac=?,expires_at=? "
            "WHERE id=?",
            (
                key_id,
                receipt_hmac,
                utc_storage(expires_at),
                str(enrolled.consent.id),
            ),
        )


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


@pytest.mark.asyncio
async def test_authorized_child_face_template_round_trips_on_real_sqlcipher(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        assert len(enrolled.snapshot.templates) == 1
        selected = enrolled.snapshot.templates[0]
        assert selected.template_id == enrolled.template_id
        assert selected.encrypted == enrolled.encrypted
        assert not hasattr(selected, "plaintext")
        with enrolled.codec.decrypted_face_template(
            selected.encrypted,
            household_id=enrolled.household_id,
            template_id=enrolled.template_id,
        ) as managed:
            assert managed == enrolled.plaintext
            retained = managed
        assert retained == bytearray(len(enrolled.plaintext))
        assert await enrolled.reader.revalidate(enrolled.snapshot) == enrolled.snapshot


@pytest.mark.asyncio
async def test_reader_scope_filters_and_operations_do_not_write(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        before = _counts(migrated_database)
        with migrated_database.engine.connect() as connection:
            schema_version_before = connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()
        for household_id, subject_id, model_version in (
            (uuid4(), None, _MODEL_VERSION),
            (enrolled.household_id, uuid4(), _MODEL_VERSION),
            (enrolled.household_id, None, "face-yunet-sface:other-v1"),
        ):
            result = await enrolled.reader.snapshot(
                household_id=household_id,
                subject_id=subject_id,
                model_version=model_version,
            )
            assert result.templates == ()
        assert await enrolled.reader.revalidate(enrolled.snapshot) == enrolled.snapshot
        assert _counts(migrated_database) == before
        assert not any(
            hasattr(enrolled.reader, name) for name in ("insert", "update", "delete", "decrypt")
        )
        with migrated_database.engine.connect() as connection:
            assert (
                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
                == schema_version_before
            )


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ("calibrating", "revoked", "expired"))
async def test_unapproved_revoked_or_expired_template_is_not_eligible(
    migrated_database: MigratedDatabase,
    clock,
    state: str,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        with migrated_database.engine.begin() as connection:
            if state == "calibrating":
                connection.exec_driver_sql(
                    "UPDATE enrollment_sessions SET state='calibrating' WHERE id=?",
                    (str(enrolled.enrollment_id),),
                )
            elif state == "revoked":
                connection.exec_driver_sql(
                    "UPDATE biometric_templates SET revoked_at=? WHERE id=?",
                    (utc_storage(clock.now()), str(enrolled.template_id)),
                )
            else:
                connection.exec_driver_sql(
                    "UPDATE biometric_templates SET expires_at=? WHERE id=?",
                    (utc_storage(clock.now()), str(enrolled.template_id)),
                )
        result = await enrolled.reader.snapshot(
            household_id=enrolled.household_id,
            model_version=_MODEL_VERSION,
        )
        assert result.templates == ()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "authority_change",
    ("bad_hmac", "revoked_consent", "missing_membership", "inactive", "revoked", "guardian"),
)
async def test_current_consent_profile_and_guardian_changes_deny(
    migrated_database: MigratedDatabase,
    clock,
    authority_change: str,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        with migrated_database.engine.begin() as connection:
            if authority_change == "bad_hmac":
                connection.exec_driver_sql(
                    "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
                    (b"x" * 32, str(enrolled.consent.id)),
                )
            elif authority_change == "revoked_consent":
                connection.exec_driver_sql(
                    "UPDATE consent_receipts SET granted=0 WHERE id=?",
                    (str(enrolled.consent.id),),
                )
            elif authority_change == "missing_membership":
                connection.exec_driver_sql(
                    "UPDATE subjects SET current_consent_receipt_ids=? WHERE id=?",
                    (_receipt_ids_blob(()), str(enrolled.child_id)),
                )
            elif authority_change == "inactive":
                connection.exec_driver_sql(
                    "UPDATE subjects SET active=0 WHERE id=?",
                    (str(enrolled.child_id),),
                )
            elif authority_change == "revoked":
                connection.exec_driver_sql(
                    "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                    (utc_storage(clock.now()), str(enrolled.child_id)),
                )
            else:
                connection.exec_driver_sql(
                    "UPDATE subjects SET guardian_generation=2 WHERE id=?",
                    (str(enrolled.child_id),),
                )
        with pytest.raises(EnrolledFaceTemplatesDenied):
            await enrolled.reader.snapshot(
                household_id=enrolled.household_id,
                model_version=_MODEL_VERSION,
            )


@pytest.mark.asyncio
async def test_no_current_face_consent_visible_to_actual_service_denies(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE consent_receipts SET purpose='voice' WHERE id=?",
                (str(enrolled.consent.id),),
            )

        async with enrolled.factory() as uow:
            with pytest.raises(ConsentDenied, match="current_consent_required"):
                await enrolled.container.identity_services.consents.require_current_in_uow(
                    uow,
                    enrolled.child_id,
                    ConsentPurpose.FACE,
                    clock.now(),
                )
            await uow.rollback()

        with pytest.raises(
            EnrolledFaceTemplatesDenied,
            match="enrolled_face_templates_consent_invalid",
        ) as denial:
            await enrolled.reader.snapshot(
                household_id=enrolled.household_id,
                model_version=_MODEL_VERSION,
            )
        assert isinstance(denial.value.__cause__, ConsentDenied)
        assert str(denial.value.__cause__) == "current_consent_required"


@pytest.mark.asyncio
async def test_hmac_valid_replacement_consent_rejects_enrollment_linked_receipt(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        clock.advance(seconds=1)
        replacement_id = uuid4()
        created_at = clock.now()
        expires_at = created_at + timedelta(days=1)
        signer = HmacReceiptSigner(
            enrolled.keys.receipt.root_key,
            key_id=enrolled.keys.receipt.key_id,
        )
        key_id, receipt_hmac = signer.sign_fields(
            "subject_consent_receipt",
            _subject_consent_receipt_fields(
                household_id=enrolled.household_id,
                subject_id=enrolled.child_id,
                purpose=ConsentPurpose.FACE,
                actor_id=enrolled.owner_id,
                guardian_id=enrolled.owner_id,
                guardian_generation=1,
                granted=True,
                policy_version=enrolled.consent.policy_version,
                disclosure_version=enrolled.consent.disclosure_version,
                created_at=created_at,
                expires_at=expires_at,
            ),
        )
        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO consent_receipts "
                "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,"
                "purpose,granted,policy_version,disclosure_version,commitment_key_id,"
                "receipt_hmac,created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(replacement_id),
                    str(enrolled.household_id),
                    str(enrolled.child_id),
                    str(enrolled.owner_id),
                    str(enrolled.owner_id),
                    1,
                    ConsentPurpose.FACE.value,
                    1,
                    enrolled.consent.policy_version,
                    enrolled.consent.disclosure_version,
                    key_id,
                    receipt_hmac,
                    utc_storage(created_at),
                    utc_storage(expires_at),
                ),
            )
            connection.exec_driver_sql(
                "UPDATE subjects SET current_consent_receipt_ids=? WHERE id=?",
                (_receipt_ids_blob((replacement_id,)), str(enrolled.child_id)),
            )

        async with enrolled.factory() as uow:
            current = await enrolled.container.identity_services.consents.require_current_in_uow(
                uow,
                enrolled.child_id,
                ConsentPurpose.FACE,
                clock.now(),
            )
            await uow.rollback()
        assert current.id == replacement_id
        assert current.receipt_hmac == receipt_hmac

        with pytest.raises(
            EnrolledFaceTemplatesDenied,
            match="enrolled_face_templates_authority_changed",
        ):
            await enrolled.reader.snapshot(
                household_id=enrolled.household_id,
                model_version=_MODEL_VERSION,
            )


@pytest.mark.asyncio
@pytest.mark.parametrize("owner_change", ("inactive", "revoked", "authority_generation"))
async def test_current_owner_guardian_authority_changes_deny(
    migrated_database: MigratedDatabase,
    clock,
    owner_change: str,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        with migrated_database.engine.begin() as connection:
            if owner_change == "inactive":
                connection.exec_driver_sql(
                    "UPDATE subjects SET active=0 WHERE id=?",
                    (str(enrolled.owner_id),),
                )
            elif owner_change == "revoked":
                connection.exec_driver_sql(
                    "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                    (utc_storage(clock.now()), str(enrolled.owner_id)),
                )
            else:
                connection.exec_driver_sql(
                    "UPDATE subjects SET authority_generation=2 WHERE id=?",
                    (str(enrolled.owner_id),),
                )
        with pytest.raises(
            EnrolledFaceTemplatesDenied,
            match="enrolled_face_templates_guardian_changed",
        ):
            await enrolled.reader.snapshot(
                household_id=enrolled.household_id,
                model_version=_MODEL_VERSION,
            )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    (
        "ciphertext",
        "profile_version",
        "authority_generation",
        "removed",
        "guardian",
        "expiry",
        "added",
    ),
)
async def test_revalidation_denies_changed_entire_authorized_set(
    migrated_database: MigratedDatabase,
    clock,
    change: str,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        if change == "added":
            _seed_adult_enrolled_templates(
                migrated_database,
                enrolled.keys,
                enrolled.codec,
                household_id=enrolled.household_id,
                now=clock.now(),
                count=1,
                create_household=False,
            )
        else:
            with migrated_database.engine.begin() as connection:
                if change == "ciphertext":
                    raw = connection.exec_driver_sql(
                        "SELECT ciphertext FROM biometric_templates WHERE id=?",
                        (str(enrolled.template_id),),
                    ).scalar_one()
                    connection.exec_driver_sql(
                        "UPDATE biometric_templates SET ciphertext=? WHERE id=?",
                        (b"x" + raw[1:], str(enrolled.template_id)),
                    )
                elif change == "profile_version":
                    connection.exec_driver_sql(
                        "UPDATE subjects SET version=2 WHERE id=?",
                        (str(enrolled.child_id),),
                    )
                elif change == "authority_generation":
                    connection.exec_driver_sql(
                        "UPDATE subjects SET authority_generation=2 WHERE id=?",
                        (str(enrolled.child_id),),
                    )
                elif change == "removed":
                    connection.exec_driver_sql(
                        "UPDATE biometric_templates SET revoked_at=? WHERE id=?",
                        (utc_storage(clock.now()), str(enrolled.template_id)),
                    )
                elif change == "guardian":
                    connection.exec_driver_sql(
                        "UPDATE subjects SET guardian_generation=2 WHERE id=?",
                        (str(enrolled.child_id),),
                    )
                else:
                    connection.exec_driver_sql(
                        "UPDATE biometric_templates SET expires_at=? WHERE id=?",
                        (
                            utc_storage(clock.now() + timedelta(minutes=1)),
                            str(enrolled.template_id),
                        ),
                    )
        with pytest.raises(EnrolledFaceTemplatesDenied):
            await enrolled.reader.revalidate(enrolled.snapshot)


@pytest.mark.asyncio
async def test_revalidation_uses_original_shorter_consent_deadline(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        assert enrolled.snapshot.expires_at == enrolled.snapshot.observed_at + timedelta(seconds=10)
        consent_expiry = clock.now() + timedelta(seconds=3)
        _replace_consent_expiry(enrolled, expires_at=consent_expiry)
        snapshot = await enrolled.reader.snapshot(
            household_id=enrolled.household_id,
            model_version=_MODEL_VERSION,
        )
        assert snapshot.expires_at == consent_expiry

        clock.advance(seconds=2)
        revalidated = await enrolled.reader.revalidate(snapshot)
        assert revalidated == snapshot
        assert revalidated.observed_at == snapshot.observed_at
        assert revalidated.expires_at == consent_expiry

        clock.advance(seconds=1)
        with pytest.raises(
            EnrolledFaceTemplatesDenied,
            match="enrolled_face_templates_snapshot_expired",
        ):
            await enrolled.reader.revalidate(snapshot)


@pytest.mark.asyncio
async def test_revalidation_uses_original_shorter_template_deadline(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        template_expiry = clock.now() + timedelta(seconds=2)
        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE biometric_templates SET expires_at=? WHERE id=?",
                (utc_storage(template_expiry), str(enrolled.template_id)),
            )
        snapshot = await enrolled.reader.snapshot(
            household_id=enrolled.household_id,
            model_version=_MODEL_VERSION,
        )
        assert snapshot.expires_at == template_expiry

        clock.advance(seconds=1)
        revalidated = await enrolled.reader.revalidate(snapshot)
        assert revalidated == snapshot
        assert revalidated.observed_at == snapshot.observed_at
        assert revalidated.expires_at == template_expiry

        clock.advance(seconds=1)
        with pytest.raises(
            EnrolledFaceTemplatesDenied,
            match="enrolled_face_templates_snapshot_expired",
        ):
            await enrolled.reader.revalidate(snapshot)


@pytest.mark.asyncio
async def test_oversize_ciphertext_is_denied_without_plaintext_or_writes(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        before = _counts(migrated_database)
        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE biometric_templates SET ciphertext=? WHERE id=?",
                (b"x" * 65_553, str(enrolled.template_id)),
            )
        after_seed = _counts(migrated_database)
        assert after_seed == before
        with pytest.raises(EnrolledFaceTemplatesDenied, match="data_invalid"):
            await enrolled.reader.snapshot(
                household_id=enrolled.household_id,
                model_version=_MODEL_VERSION,
            )
        assert _counts(migrated_database) == after_seed


@pytest.mark.asyncio
async def test_builder_is_no_io_same_factory_and_denies_missing_duplicate_or_late_registration(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    keys = task1_test_identity_keys()
    factory, factory_budget_guard = build_test_task1_accounting_factory(
        migrated_database.engine, clock, keys
    )
    container = build_task1_identity_container(
        factory, clock, keys, budget_guard=factory_budget_guard
    )

    class NoIoClock:
        def now(self):
            raise AssertionError("builder invoked clock")

    reader = build_enrolled_face_template_reader(
        async_uow_factory=factory,
        consents=container.identity_services.consents,
        clock=NoIoClock(),
    )
    assert vars(reader)["_uow_factory"] is factory
    with pytest.raises(ValueError, match="invalid repository facade registration"):
        build_enrolled_face_template_reader(
            async_uow_factory=factory,
            consents=container.identity_services.consents,
            clock=NoIoClock(),
        )
    async with factory() as uow:
        await uow.rollback()
    with pytest.raises(RuntimeError, match="repository facade registration closed"):
        build_enrolled_face_template_reader(
            async_uow_factory=factory,
            consents=container.identity_services.consents,
            clock=NoIoClock(),
        )
    await factory.aclose()

    missing = AsyncUnitOfWorkFactory(migrated_database.engine)
    try:
        with pytest.raises(RuntimeError, match="identity repository facades"):
            build_enrolled_face_template_reader(
                async_uow_factory=missing,
                consents=container.identity_services.consents,
                clock=NoIoClock(),
            )
    finally:
        await missing.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_reader_allows_64_and_denies_instead_of_truncating_at_65(
    lockout_case,
) -> None:
    case = lockout_case

    async def exercise():
        factory, keys, clock = case.factory, case.keys, case.clock
        assert case.phase == "guest_identity_base"
        assert case.custody["factory"] is factory
        assert case.identity.identity_services is case.services
        assert case.custody["originals"] == []
        assert not factory._registration_closed
        reader = build_enrolled_face_template_reader(
            async_uow_factory=factory,
            consents=case.services.consents,
            clock=clock,
        )
        assert vars(reader)["_uow_factory"] is factory
        assert case.custody["originals"] == []
        assert not factory._registration_closed

        household_id = uuid4()
        codec = SqlCipherFaceTemplateCodec(RecordCipher(b"m" * 32, root_key_id="many-test-v1"))
        await _seed_adult_enrolled_templates_owned(
            factory,
            keys,
            codec,
            household_id=household_id,
            now=clock.now(),
            count=64,
            create_household=True,
        )
        snapshot = await reader.snapshot(
            household_id=household_id,
            model_version=_MODEL_VERSION,
        )
        assert len(snapshot.templates) == 64
        await _seed_adult_enrolled_templates_owned(
            factory,
            keys,
            codec,
            household_id=household_id,
            now=clock.now(),
            count=1,
            create_household=False,
        )
        with pytest.raises(
            EnrolledFaceTemplatesDenied,
            match="enrolled_face_templates_limit_exceeded",
        ):
            await reader.snapshot(household_id=household_id, model_version=_MODEL_VERSION)

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_approved_adult_template_survives_enrollment_ceremony_expiry(
    lockout_case,
) -> None:
    case = lockout_case

    async def exercise():
        factory, keys, clock = case.factory, case.keys, case.clock
        assert case.phase == "guest_identity_base"
        assert case.custody["factory"] is factory
        assert case.identity.identity_services is case.services
        assert case.custody["originals"] == []
        assert not factory._registration_closed
        reader = build_enrolled_face_template_reader(
            async_uow_factory=factory,
            consents=case.services.consents,
            clock=clock,
        )
        assert vars(reader)["_uow_factory"] is factory
        assert case.custody["originals"] == []
        assert not factory._registration_closed

        household_id = uuid4()
        codec = SqlCipherFaceTemplateCodec(RecordCipher(b"a" * 32, root_key_id="adult-test-v1"))
        await _seed_adult_enrolled_templates_owned(
            factory,
            keys,
            codec,
            household_id=household_id,
            now=clock.now(),
            count=1,
            create_household=True,
        )

        def expire_ceremony(connection):
            connection.exec_driver_sql(
                "UPDATE enrollment_sessions SET expires_at=?",
                (utc_storage(clock.now() - timedelta(seconds=1)),),
            )

        await lockout_support._canonical_sql(factory, expire_ceremony, commit=True)
        snapshot = await reader.snapshot(
            household_id=household_id,
            model_version=_MODEL_VERSION,
        )
        assert len(snapshot.templates) == 1
        assert snapshot.templates[0].template_expires_at is None

    await lockout_support._canonical_await(case.factory, exercise())


@pytest.mark.asyncio
async def test_revalidate_rejects_forged_snapshot_shape_before_refresh(
    migrated_database: MigratedDatabase,
    clock,
) -> None:
    async with _enrolled_child(migrated_database, clock) as enrolled:
        selected = enrolled.snapshot.templates[0]
        for forged in (
            replace(
                enrolled.snapshot,
                expires_at=enrolled.snapshot.expires_at + timedelta(seconds=1),
            ),
            replace(
                enrolled.snapshot,
                templates=(replace(selected, profile_version=True),),
            ),
        ):
            with pytest.raises(
                EnrolledFaceTemplatesDenied,
                match="enrolled_face_templates_snapshot_invalid",
            ):
                await enrolled.reader.revalidate(forged)
        missing_fields = object.__new__(EnrolledFaceTemplateSnapshot)
        with pytest.raises(
            EnrolledFaceTemplatesDenied,
            match="enrolled_face_templates_snapshot_invalid",
        ):
            await enrolled.reader.revalidate(missing_fields)
