from __future__ import annotations

import importlib
import importlib.util
from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
import sqlalchemy as sa
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_consent_dtos import ProfileFilter
from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import task1_test_identity_keys
from tests.integration.storage import test_production_owner_passkeys as auth

pytestmark = pytest.mark.asyncio
MODULE = "tuntun_core.adapters.sqlcipher.owner_metadata_views"
LABEL = "Asha 花 é 🌻"


class Clock(auth._MutableClock):
    def monotonic(self) -> float:
        return self.now().timestamp()


@dataclass
class Runtime:
    engine: Any
    factory: Any
    clock: Clock
    keys: Any
    context: OwnerRequestContext
    service: Any
    reader: Any
    crypto: ProfileCrypto
    statements: list[str]

    @property
    def household(self) -> UUID:
        return self.context.principal.household_id

    @property
    def owner(self) -> UUID:
        return self.context.principal.subject_id


@pytest_asyncio.fixture
async def runtime(migrated_database: Any) -> AsyncIterator[Runtime]:
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader_type = importlib.import_module(MODULE).SqlOwnerMetadataReader
    engine = migrated_database.engine
    household, owner = auth._seed_owner_and_passkey(engine, ec.generate_private_key(ec.SECP256R1()))
    context = OwnerRequestContext(principal=auth._principal(household, owner))
    # Synthetic persisted authority seeds exercise production validation, not a user ceremony.
    auth._seed_admin_session(engine, context.principal)
    auth._seed_webauthn_session_authority(engine, context.principal)
    keys, clock = task1_test_identity_keys(), Clock()
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    with engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                crypto.seal_display_label(household, owner, 1, LABEL),
                str(owner),
            ),
        )
    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
    service = auth._owner_service(factory, None, clock)
    reader = reader_type(
        household_id=household, async_uow_factory=factory, clock=clock, keys=keys, authority=service
    )
    statements: list[str] = []

    def observe(conn: Any, cursor: Any, statement: str, params: Any, ctx: Any, many: Any) -> None:
        statements.append(statement)

    sa.event.listen(engine, "before_cursor_execute", observe)
    try:
        yield Runtime(engine, factory, clock, keys, context, service, reader, crypto, statements)
    finally:
        sa.event.remove(engine, "before_cursor_execute", observe)
        await factory.aclose()


def _profile(
    rt: Runtime,
    profile_class: str = "adult",
    *,
    label: str = LABEL,
    household: UUID | None = None,
    subject: UUID | None = None,
    active: int = 1,
    revoked: datetime | None = None,
) -> UUID:
    subject, household = subject or uuid4(), household or rt.household
    child = profile_class in {"k2", "n1"}
    with rt.engine.begin() as tx:
        tx.exec_driver_sql(
            "INSERT INTO subjects (id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,active,"
            "authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,NULL,?, ?,1,1,NULL,?,?,?)",
            (
                str(subject),
                str(household),
                str(rt.owner) if child else None,
                1 if child else 0,
                profile_class,
                rt.crypto.seal_display_label(household, subject, 1, label),
                b"[]",
                active,
                utc_storage(auth._NOW),
                utc_storage(auth._NOW),
                None if revoked is None else utc_storage(revoked),
            ),
        )
    return subject


def _enrollment(
    rt: Runtime,
    subject: UUID,
    *,
    state: str = "approved",
    modality: str = "face",
    child: bool = True,
    days: int = 180,
    offset: int = 0,
    linked: bool = True,
) -> tuple[UUID, UUID, UUID]:
    enrollment, template, consent = uuid4(), uuid4(), uuid4()
    created = auth._NOW + timedelta(seconds=offset)
    expiry = created + timedelta(minutes=10)
    closed = expiry if state == "expired" else created + timedelta(minutes=1)
    with rt.engine.begin() as tx:
        tx.exec_driver_sql(
            "INSERT INTO consent_receipts (id,household_id,subject_id,actor_id,guardian_id,"
            "guardian_generation,purpose,granted,policy_version,disclosure_version,commitment_key_id,"
            "receipt_hmac,created_at,expires_at) "
            "VALUES(?,?,?,?,NULL,NULL,?,1,'p','d','k',?,?,NULL)",
            (
                str(consent),
                str(rt.household),
                str(subject),
                str(rt.owner),
                modality,
                b"c" * 32,
                utc_storage(created),
            ),
        )
        tx.exec_driver_sql(
            "INSERT INTO enrollment_sessions (id,subject_id,modality,state,auth_receipt_id,"
            "consent_receipt_id,reenrollment_days,created_at,expires_at,closed_at,"
            "synthetic_template_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(enrollment),
                str(subject),
                modality,
                state,
                str(uuid4()),
                str(consent),
                days,
                utc_storage(created),
                utc_storage(expiry),
                utc_storage(closed) if state in {"approved", "cancelled", "expired"} else None,
                str(template) if linked else None,
            ),
        )
        if linked:
            tx.exec_driver_sql(
                "INSERT INTO biometric_templates (id,subject_id,modality,model_version,ciphertext,"
                "nonce,wrapped_dek,root_key_id,consent_receipt_id,created_at,expires_at,revoked_at,"
                "enrollment_session_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL,?)",
                (
                    str(template),
                    str(subject),
                    modality,
                    str(template),
                    b"not-read",
                    b"not-read",
                    b"not-read",
                    "not-read",
                    str(consent),
                    utc_storage(created),
                    utc_storage(closed + timedelta(days=365))
                    if child and state == "approved"
                    else None,
                    str(enrollment),
                ),
            )
    return enrollment, template, consent


def _metadata_sql(rt: Runtime) -> list[str]:
    return [
        s
        for s in rt.statements
        if "encrypted_display_label" in s or "FROM enrollment_sessions AS e" in s
    ]


async def test_reader_feature_exists() -> None:
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"


async def test_detail_exact_unicode_times_and_no_writes(runtime: Runtime) -> None:
    rt = runtime
    rt.statements.clear()
    value = await rt.reader.profile(rt.context, rt.owner)
    assert value.display_label == LABEL
    assert value.created_at == value.updated_at == auth._NOW
    assert value.consent_health == "unavailable"
    assert value.profile_id == rt.owner and value.active is True
    assert not any(
        s.lstrip().upper().startswith(("UPDATE", "INSERT", "DELETE", "COMMIT"))
        for s in rt.statements
    )
    sql = _metadata_sql(rt)
    assert len(sql) == 1
    assert "WHERE household_id=? AND id=?" in sql[0]
    assert "persona" not in sql[0] and "consent" not in sql[0]


@pytest.mark.parametrize("profile_class", ["owner", "adult", "k2", "n1"])
async def test_every_stored_class(runtime: Runtime, profile_class: str) -> None:
    subject = runtime.owner if profile_class == "owner" else _profile(runtime, profile_class)
    result = await runtime.reader.profile(runtime.context, subject)
    assert result.profile_class.value == profile_class


@pytest.mark.parametrize("mutation", ["label", "version", "control", "time", "missing"])
async def test_unreadable_detail_is_unavailable(runtime: Runtime, mutation: str) -> None:
    rt = runtime
    subject = _profile(rt)
    with rt.engine.begin() as tx:
        if mutation == "label":
            tx.exec_driver_sql(
                "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                (b"x" * 28, str(subject)),
            )
        elif mutation == "version":
            tx.exec_driver_sql("UPDATE subjects SET version=2 WHERE id=?", (str(subject),))
        elif mutation == "control":
            tx.exec_driver_sql(
                "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                (
                    rt.crypto.seal_display_label(rt.household, subject, 1, "bad\nlabel"),
                    str(subject),
                ),
            )
        elif mutation == "time":
            tx.exec_driver_sql(
                "UPDATE subjects SET created_at='2026-02-31T12:00:00.000000Z' WHERE id=?",
                (str(subject),),
            )
        else:
            subject = uuid4()
    with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
        await rt.reader.profile(rt.context, subject)


@pytest.mark.parametrize("revoked", [False, True])
async def test_inactive_detail_and_page_lookahead_fail_before_decode(
    runtime: Runtime, monkeypatch: Any, revoked: bool
) -> None:
    rt = runtime
    subject = _profile(
        rt, subject=UUID(int=(1 << 128) - 1), active=0, revoked=auth._NOW if revoked else None
    )
    calls: list[object] = []
    monkeypatch.setattr(ProfileCrypto, "open_display_label", lambda *args: calls.append(args))
    for run in (
        lambda: rt.reader.profile(rt.context, subject),
        lambda: rt.reader.profiles(rt.context, ProfileFilter(limit=1)),
        lambda: rt.reader.profiles(rt.context, ProfileFilter(active=False)),
    ):
        with pytest.raises(PermissionError, match="owner_metadata_policy_unavailable"):
            await run()
    assert calls == []


@pytest.mark.parametrize("limit", [1, 100])
@pytest.mark.parametrize("active", [None, True])
async def test_equal_time_keyset_traversal_and_no_lookahead_decode(
    runtime: Runtime, monkeypatch: Any, limit: int, active: bool | None
) -> None:
    rt = runtime
    count = 101 if limit == 100 else 3
    subjects = [_profile(rt, subject=UUID(int=i + 1)) for i in range(count)]
    calls: list[UUID] = []
    original = ProfileCrypto.open_display_label

    def observe(self: Any, household: UUID, subject: UUID, version: int, blob: bytes) -> str:
        calls.append(subject)
        return original(self, household, subject, version, blob)

    monkeypatch.setattr(ProfileCrypto, "open_display_label", observe)
    cursor, found = None, []
    while True:
        page = await rt.reader.profiles(
            rt.context,
            ProfileFilter(
                profile_class=ProfileClass.ADULT, active=active, limit=limit, cursor=cursor
            ),
        )
        found.extend(p.profile_id for p in page.profiles)
        with rt.engine.begin() as tx:
            tx.exec_driver_sql(
                "UPDATE subjects SET updated_at=?,encrypted_display_label=? WHERE id=?",
                (
                    utc_storage(auth._NOW + timedelta(days=1)),
                    rt.crypto.seal_display_label(rt.household, subjects[0], 1, "Changed 花"),
                    str(subjects[0]),
                ),
            )
        cursor = page.next_cursor
        if cursor is None:
            break
    assert found == subjects == calls
    empty = await rt.reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.GUEST))
    assert empty.profiles == () and empty.next_cursor is None


@pytest.mark.parametrize(
    "mutation",
    [
        "owner_epoch",
        "profile_epoch",
        "session_epoch",
        "credential_revoked",
        "credential_rp",
        "credential_origin",
        "session_revoked",
        "expiry",
    ],
)
async def test_current_authority_before_metadata(runtime: Runtime, mutation: str) -> None:
    rt = runtime
    statements = {
        "owner_epoch": ("UPDATE current_owner_authority SET owner_generation=2", ()),
        "profile_epoch": ("UPDATE subjects SET version=2 WHERE id=?", (str(rt.owner),)),
        "session_epoch": ("UPDATE admin_sessions SET session_version=2", ()),
        "credential_revoked": (
            "UPDATE webauthn_credentials SET revoked_at=?",
            (utc_storage(auth._NOW),),
        ),
        "credential_rp": ("UPDATE webauthn_credentials SET rp_id='other.invalid'", ()),
        "credential_origin": ("UPDATE webauthn_credentials SET origin='https://other.invalid'", ()),
        "session_revoked": ("UPDATE admin_sessions SET revoked_at=?", (utc_storage(auth._NOW),)),
    }
    if mutation == "expiry":
        rt.clock.current = rt.context.principal.idle_expires_at
    else:
        with rt.engine.begin() as tx:
            tx.exec_driver_sql(*statements[mutation])
    rt.statements.clear()
    with pytest.raises(PermissionError):
        await rt.reader.profile(rt.context, rt.owner)
    assert _metadata_sql(rt) == []


async def test_invalid_cursor_precedes_profile_query(runtime: Runtime, monkeypatch: Any) -> None:
    rt = runtime
    _profile(rt)
    first = await rt.reader.profiles(rt.context, ProfileFilter(limit=1))
    assert first.next_cursor is not None

    def forbidden(*args: Any) -> None:
        pytest.fail("invalid cursor reached label decryption")

    monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
    rt.statements.clear()
    tampered = ("A" if first.next_cursor[0] != "A" else "B") + first.next_cursor[1:]
    for filters in (
        ProfileFilter(limit=2, cursor=first.next_cursor),
        ProfileFilter(cursor="x" * 96),
        ProfileFilter(limit=1, cursor=tampered),
    ):
        with pytest.raises(PermissionError, match="owner_profile_cursor_invalid"):
            await rt.reader.profiles(rt.context, filters)
    assert _metadata_sql(rt) == []
    for profile_key in (
        replace(rt.keys.profile, root_key=bytes(reversed(range(32)))),
        replace(rt.keys.profile, key_id="another-profile-key"),
    ):
        reader = type(rt.reader)(
            household_id=rt.household,
            async_uow_factory=rt.factory,
            clock=rt.clock,
            keys=replace(rt.keys, profile=profile_key),
            authority=rt.service,
        )
        with pytest.raises(PermissionError, match="owner_profile_cursor_invalid"):
            await reader.profiles(rt.context, ProfileFilter(limit=1, cursor=first.next_cursor))
    assert _metadata_sql(rt) == []
    alternate = OwnerRequestContext(
        principal=rt.context.principal.model_copy(update={"admin_session_id": uuid4()})
    )
    auth._seed_admin_session(rt.engine, alternate.principal)
    auth._seed_webauthn_session_authority(rt.engine, alternate.principal)
    rt.statements.clear()
    with pytest.raises(PermissionError, match="owner_profile_cursor_invalid"):
        await rt.reader.profiles(alternate, ProfileFilter(limit=1, cursor=first.next_cursor))
    assert _metadata_sql(rt) == []


@pytest.mark.parametrize(
    "state", ["requested", "capturing", "calibrating", "approved", "cancelled", "expired"]
)
@pytest.mark.parametrize("child", [False, True])
@pytest.mark.parametrize("modality", ["face", "voice"])
async def test_enrollment_states_and_historical_schedule(
    runtime: Runtime, state: str, child: bool, modality: str
) -> None:
    rt = runtime
    subject = _profile(rt, "k2" if child else "adult")
    enrollment, _, _ = _enrollment(
        rt, subject, state=state, child=child, modality=modality, linked=state == "approved"
    )
    with rt.engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE subjects SET next_reenrollment_reminder_at=? WHERE id=?",
            (utc_storage(auth._NOW + timedelta(days=50)), str(subject)),
        )
    rt.statements.clear()
    result = await rt.reader.enrollment(rt.context, enrollment)
    assert result.enrollment_id == enrollment and result.profile_id == subject
    assert result.state == state and result.modality == modality
    assert result.created_at == auth._NOW and result.expires_at == auth._NOW + timedelta(minutes=10)
    if child and state == "approved":
        assert result.next_reenrollment_reminder_at == result.closed_at + timedelta(days=180)
        assert result.biometric_hard_expires_at == result.closed_at + timedelta(days=365)
    else:
        assert result.next_reenrollment_reminder_at is result.biometric_hard_expires_at is None
    sql = _metadata_sql(rt)
    assert len(sql) == 1
    for forbidden in (
        "ciphertext",
        "wrapped_dek",
        "nonce",
        "encrypted_",
        "next_reenrollment_reminder_at",
        "MIN(",
        "e.*",
        "s.*",
        "t.*",
    ):
        assert forbidden not in sql[0]
    assert not any(
        s.lstrip().upper().startswith(("UPDATE", "INSERT", "DELETE", "COMMIT"))
        for s in rt.statements
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "missing",
        "legacy",
        "subject",
        "modality",
        "consent",
        "enrollment",
        "expected",
        "expiry",
        "days365",
        "closed",
        "inactive",
        "revoked",
    ],
)
async def test_corrupt_approved_enrollment_unavailable(runtime: Runtime, mutation: str) -> None:
    rt = runtime
    subject = _profile(rt, "n1")
    enrollment, template, _ = _enrollment(rt, subject)
    other = _profile(rt)
    other_enrollment, _, other_consent = _enrollment(rt, other, child=False)
    with rt.engine.begin() as tx:
        statements = {
            "missing": ("DELETE FROM biometric_templates WHERE id=?", (str(template),)),
            "legacy": (
                "UPDATE enrollment_sessions SET synthetic_template_id=NULL WHERE id=?",
                (str(enrollment),),
            ),
            "subject": (
                "UPDATE biometric_templates SET subject_id=? WHERE id=?",
                (str(other), str(template)),
            ),
            "modality": (
                "UPDATE biometric_templates SET modality='voice' WHERE id=?",
                (str(template),),
            ),
            "consent": (
                "UPDATE biometric_templates SET consent_receipt_id=? WHERE id=?",
                (str(other_consent), str(template)),
            ),
            "enrollment": (
                "UPDATE biometric_templates SET enrollment_session_id=? WHERE id=?",
                (str(other_enrollment), str(template)),
            ),
            "expected": (
                "UPDATE enrollment_sessions SET synthetic_template_id=? WHERE id=?",
                (str(uuid4()), str(enrollment)),
            ),
            "expiry": (
                "UPDATE biometric_templates SET expires_at=NULL WHERE id=?",
                (str(template),),
            ),
            "days365": (
                "UPDATE enrollment_sessions SET reenrollment_days=365 WHERE id=?",
                (str(enrollment),),
            ),
            "closed": (
                "UPDATE enrollment_sessions SET closed_at=NULL WHERE id=?",
                (str(enrollment),),
            ),
            "inactive": ("UPDATE subjects SET active=0 WHERE id=?", (str(subject),)),
            "revoked": (
                "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                (utc_storage(auth._NOW), str(subject)),
            ),
        }
        tx.exec_driver_sql(*statements[mutation])
    reason = (
        "owner_metadata_policy_unavailable"
        if mutation in {"inactive", "revoked"}
        else "owner_metadata_unavailable"
    )
    with pytest.raises(PermissionError, match=reason):
        await rt.reader.enrollment(rt.context, enrollment)


async def test_revoked_template_suppresses_both_schedule_fields(runtime: Runtime) -> None:
    rt = runtime
    subject = _profile(rt, "k2")
    enrollment, _, _ = _enrollment(rt, subject)
    before = await rt.reader.enrollment(rt.context, enrollment)
    async with rt.factory() as uow:
        revoked = await uow.biometric_templates.revoke_subject_modality(
            subject, "face", auth._NOW + timedelta(minutes=2)
        )
        assert len(revoked) == 1
        await uow.commit()
    after = await rt.reader.enrollment(rt.context, enrollment)
    assert after.state == before.state == "approved"
    assert after.closed_at == before.closed_at
    assert after.next_reenrollment_reminder_at is after.biometric_hard_expires_at is None


async def test_exact_decomposed_unicode_label_is_preserved(runtime: Runtime) -> None:
    rt = runtime
    label = "Asha 花 e\u0301 🌻"
    subject = _profile(rt, label=label)
    assert (await rt.reader.profile(rt.context, subject)).display_label == label
    page = await rt.reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.ADULT))
    assert page.profiles[0].display_label == label


async def test_genuine_persona_replace_and_clear_preserve_current_version_label(
    runtime: Runtime,
) -> None:
    from tuntun_contracts.identity import PersonaTraits
    from tuntun_core.bootstrap.container import build_task1_identity_container

    from tests.integration.storage import test_profile_persona_version_coherence as persona

    rt = runtime
    subject = _profile(rt)
    identity = build_task1_identity_container(rt.factory, rt.clock, rt.keys)
    service = identity.identity_services.profiles
    support = persona.Runtime(
        rt.factory,
        service,
        identity.identity_services.consents,
        service._scope,
        rt.crypto,
        rt.keys,
        rt.clock,
    )
    async with rt.factory() as uow:
        original = await uow.profiles.get(subject)
        await uow.rollback()
    await persona._grant_personalization(support, original)
    traits = PersonaTraits(
        context="technical_security", tone="precise", depth="detailed", learning_level="none"
    )
    for expected_version, replacement in ((2, traits), (3, None)):
        async with rt.factory() as uow:
            before = await uow.profiles.get(subject)
            await uow.rollback()
        command, mutation_auth = persona._command(support, before, replacement)
        async with support.scope.open() as uow:
            changed = await service.update_persona_traits_in_uow(uow, command, mutation_auth)
            await uow.commit()
        assert changed.version == expected_version
        # Read authority remains the actual production owner service, never mutation_auth.
        assert (await rt.reader.profile(rt.context, subject)).display_label == LABEL
        assert (
            await rt.reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.ADULT))
        ).profiles[0].display_label == LABEL


async def test_real_child_approvals_keep_independent_schedules_then_real_expiry(
    runtime: Runtime,
) -> None:
    from tuntun_core.adapters.identity.face_template_crypto import SqlCipherFaceTemplateCodec
    from tuntun_core.adapters.sqlcipher.crypto import RecordCipher
    from tuntun_core.bootstrap.container import build_task1_identity_container
    from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
    from tuntun_core.services.identity.runtime import HmacReceiptSigner

    from tests.integration.identity import test_enrollment_sql as enrollment_support

    rt = runtime
    child = _profile(rt, "k2")
    identity = build_task1_identity_container(rt.factory, rt.clock, rt.keys)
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
        auth._NOW,
        auth._NOW + timedelta(days=30),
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
        created_at=auth._NOW,
        expires_at=auth._NOW + timedelta(days=30),
    )
    async with rt.factory() as uow:
        await uow.consent_receipts.append_replacing_current(
            consent, expected_latest_receipt_id=None, auth=object()
        )
        await uow.commit()
    codec = SqlCipherFaceTemplateCodec(RecordCipher(b"f" * 32, root_key_id="synthetic-face"))
    approved = []
    for index in range(2):
        rt.clock.current += timedelta(minutes=1)
        command = enrollment_support._enrollment_request(
            rt.keys, rt.household, rt.owner, child, consent.id
        )
        session = await identity.identity_services.enrollments.request(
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
        async with identity.identity_services.enrollment_mutations.mutation_scope.open() as uow:
            await identity.identity_services.enrollments.begin_capture_in_uow(uow, session.id)
            await identity.identity_services.enrollments.mark_calibrating_in_uow(uow, session.id)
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
            await identity.identity_services.enrollments.complete_in_uow(
                uow, session.id, (session.synthetic_template_id,), consent, rt.clock.now()
            )
            await uow.commit()
        approved.append((session, await rt.reader.enrollment(rt.context, session.id)))
    first, second = approved[0][1], approved[1][1]
    assert first.next_reenrollment_reminder_at != second.next_reenrollment_reminder_at
    assert await rt.reader.enrollment(rt.context, first.enrollment_id) == first
    with rt.engine.connect() as tx:
        assert tx.exec_driver_sql(
            "SELECT next_reenrollment_reminder_at FROM subjects WHERE id=?", (str(child),)
        ).scalar_one() == utc_storage(second.next_reenrollment_reminder_at)
    # A fresh persisted owner session permits historical metadata after both hard deadlines.
    rt.clock.current = second.biometric_hard_expires_at + timedelta(seconds=1)
    principal = rt.context.principal.model_copy(
        update={
            "authenticated_at": rt.clock.now(),
            "idle_expires_at": rt.clock.now() + timedelta(minutes=15),
            "absolute_expires_at": rt.clock.now() + timedelta(hours=8),
        }
    )
    rt.context = OwnerRequestContext(principal=principal)
    with rt.engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE admin_sessions SET authenticated_at=?,idle_expires_at=?,absolute_expires_at=?",
            (
                utc_storage(principal.authenticated_at),
                utc_storage(principal.idle_expires_at),
                utc_storage(principal.absolute_expires_at),
            ),
        )
    assert await rt.reader.enrollment(rt.context, first.enrollment_id) == first
    assert await rt.reader.enrollment(rt.context, second.enrollment_id) == second
    async with rt.factory() as uow:
        await uow.biometric_templates.expire_template(
            approved[0][0].synthetic_template_id, rt.clock.now()
        )
        await uow.commit()
    revoked = await rt.reader.enrollment(rt.context, first.enrollment_id)
    assert revoked.state == "approved" and revoked.closed_at == first.closed_at
    assert revoked.next_reenrollment_reminder_at is revoked.biometric_hard_expires_at is None
    assert await rt.reader.enrollment(rt.context, second.enrollment_id) == second


async def test_wrong_household_and_exact_input_fail_before_source(runtime: Runtime) -> None:
    rt = runtime
    wrong = OwnerRequestContext(
        principal=rt.context.principal.model_copy(update={"household_id": uuid4()})
    )
    rt.statements.clear()
    for context, identifier in (
        (wrong, rt.owner),
        (rt.context, str(rt.owner)),
        (object(), rt.owner),
    ):
        with pytest.raises((PermissionError, TypeError)):
            await rt.reader.profile(context, identifier)
    for filters in (
        object(),
        ProfileFilter.model_construct(limit=True),
        ProfileFilter.model_construct(active=1),
    ):
        with pytest.raises((TypeError, ValueError)):
            await rt.reader.profiles(rt.context, filters)
    assert rt.statements == []


async def test_scoped_cross_household_rows_are_unavailable(runtime: Runtime) -> None:
    rt = runtime
    foreign = uuid4()
    with rt.engine.begin() as tx:
        tx.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,'Asia/Singapore',?)",
            (str(foreign), b"synthetic", utc_storage(auth._NOW)),
        )
    subject = _profile(rt, household=foreign)
    enrollment, _, _ = _enrollment(rt, subject, state="requested", child=False, linked=False)
    for run in (
        lambda: rt.reader.profile(rt.context, subject),
        lambda: rt.reader.enrollment(rt.context, enrollment),
        lambda: rt.reader.enrollment(rt.context, uuid4()),
    ):
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await run()
    page = await rt.reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.ADULT))
    assert page.profiles == ()


async def test_clock_after_entry_exact_authority_and_exception_rollback(runtime: Runtime) -> None:
    rt = runtime
    entered, rollbacks = [], []

    def begin(conn: Any) -> None:
        entered.append(True)

    def rollback(conn: Any) -> None:
        rollbacks.append(True)

    class CheckedClock:
        def now(self) -> datetime:
            assert entered
            return rt.clock.now()

        def monotonic(self) -> float:
            return 0.0

    class DriftingAuthority:
        async def require_current_in_uow(self, uow: Any, context: Any, now: datetime) -> Any:
            await rt.service.require_current_in_uow(uow, context, now)
            return OwnerRequestContext(
                principal=context.principal.model_copy(update={"session_version": 2})
            )

    reader = type(rt.reader)(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=CheckedClock(),
        keys=rt.keys,
        authority=DriftingAuthority(),
    )
    sa.event.listen(rt.engine, "begin", begin)
    sa.event.listen(rt.engine, "rollback", rollback)
    rt.statements.clear()
    try:
        with pytest.raises(PermissionError, match="owner_read_authority_mismatch"):
            await reader.profile(rt.context, rt.owner)
    finally:
        sa.event.remove(rt.engine, "begin", begin)
        sa.event.remove(rt.engine, "rollback", rollback)
    assert len(rollbacks) == 1 and _metadata_sql(rt) == []


@pytest.mark.parametrize(
    "state,field,value",
    [
        ("requested", "closed_at", "2026-09-05T12:01:00.000000Z"),
        ("cancelled", "closed_at", None),
        ("approved", "closed_at", "2026-09-05T12:11:00.000000Z"),
        ("cancelled", "closed_at", "2026-09-05T12:11:00.000000Z"),
        ("expired", "closed_at", "2026-09-05T12:09:00.000000Z"),
        ("requested", "expires_at", "2026-09-05T11:59:00.000000Z"),
        ("requested", "created_at", "2026-02-31T12:00:00.000000Z"),
        ("requested", "synthetic_template_id", "zzzzzzzz-zzzz-zzzz-zzzz-zzzzzzzzzzzz"),
    ],
)
async def test_enrollment_invalid_stored_times_and_uuid(
    runtime: Runtime, state: str, field: str, value: str | None
) -> None:
    rt = runtime
    subject = _profile(rt)
    enrollment, _, _ = _enrollment(
        rt, subject, state=state, child=False, linked=state == "approved"
    )
    with rt.engine.begin() as tx:
        tx.exec_driver_sql(
            f"UPDATE enrollment_sessions SET {field}=? WHERE id=?", (value, str(enrollment))
        )
    with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
        await rt.reader.enrollment(rt.context, enrollment)


async def test_enrollment_extra_backlink_and_bad_revocation_fail(runtime: Runtime) -> None:
    rt = runtime
    subject = _profile(rt, "k2")
    enrollment, template, _ = _enrollment(rt, subject)
    _, extra, _ = _enrollment(rt, subject, offset=1)
    with rt.engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE biometric_templates SET enrollment_session_id=? WHERE id=?",
            (str(enrollment), str(extra)),
        )
    with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
        await rt.reader.enrollment(rt.context, enrollment)
    with rt.engine.begin() as tx:
        tx.exec_driver_sql("DELETE FROM biometric_templates WHERE id=?", (str(extra),))
        tx.exec_driver_sql(
            "UPDATE biometric_templates SET revoked_at=? WHERE id=?",
            (utc_storage(auth._NOW), str(template)),
        )
    with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
        await rt.reader.enrollment(rt.context, enrollment)


async def test_enrollment_never_calls_payload_decoders_and_preserves_all_rows(
    runtime: Runtime, monkeypatch: Any
) -> None:
    from tuntun_core.adapters.identity.face_template_crypto import SqlCipherFaceTemplateCodec

    rt = runtime
    subject = _profile(rt, "n1")
    enrollment, _, _ = _enrollment(rt, subject)
    tables = (
        "subjects",
        "enrollment_sessions",
        "biometric_templates",
        "consent_receipts",
        "admin_sessions",
        "webauthn_credentials",
        "webauthn_session_authorities",
        "audit_receipts",
    )

    def snapshot() -> list[object]:
        with rt.engine.connect() as tx:
            return [
                tx.exec_driver_sql(f"SELECT * FROM {table} ORDER BY 1").fetchall()
                for table in tables
            ]

    def forbidden(*args: Any, **kwargs: Any) -> None:
        pytest.fail("metadata read invoked a payload decoder")

    monkeypatch.setattr(ProfileCrypto, "open_traits", forbidden)
    monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
    monkeypatch.setattr(SqlCipherFaceTemplateCodec, "decrypted_face_template", forbidden)
    before = snapshot()
    await rt.reader.enrollment(rt.context, enrollment)
    assert snapshot() == before


@pytest.mark.parametrize("mutation", ["label_bounds", "version_type", "noncanonical_uuid"])
async def test_invalid_lookahead_shape_precedes_every_label_decode(
    runtime: Runtime, monkeypatch: Any, mutation: str
) -> None:
    rt = runtime
    subject = _profile(rt, subject=UUID("ffffffff-ffff-4fff-8fff-ffffffffffff"))
    with rt.engine.begin() as tx:
        changes = {
            "label_bounds": (
                "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                (b"x", str(subject)),
            ),
            "version_type": ("UPDATE subjects SET version=1.5 WHERE id=?", (str(subject),)),
            "noncanonical_uuid": (
                "UPDATE subjects SET id=? WHERE id=?",
                (str(subject).upper(), str(subject)),
            ),
        }
        tx.exec_driver_sql(*changes[mutation])

    def forbidden(*args: Any) -> None:
        pytest.fail("corrupt lookahead allowed label decoding")

    monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
    with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
        await rt.reader.profiles(rt.context, ProfileFilter(limit=1))


async def test_unexpected_adult_expiry_and_template_creation_after_approval_fail(
    runtime: Runtime,
) -> None:
    rt = runtime
    subject = _profile(rt)
    enrollment, template, _ = _enrollment(rt, subject, child=True)
    with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
        await rt.reader.enrollment(rt.context, enrollment)
    with rt.engine.begin() as tx:
        tx.exec_driver_sql(
            "UPDATE biometric_templates SET expires_at=NULL,created_at=? WHERE id=?",
            (utc_storage(auth._NOW + timedelta(minutes=2)), str(template)),
        )
    with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
        await rt.reader.enrollment(rt.context, enrollment)
