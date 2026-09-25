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
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_original
from tests.identity_support import (
    build_test_task1_accounting_factory,
    task1_test_identity_keys,
)
from tests.integration.storage import test_owner_consent_views as consent_support
from tests.integration.storage import test_production_owner_passkeys as auth
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio
persona_metadata_runtime = consent_support.metadata_runtime
MODULE = "tuntun_core.adapters.sqlcipher.owner_metadata_views"
LABEL = "Asha 花 é 🌻"


class Clock(auth._MutableClock):
    def monotonic(self) -> float:
        return self.now().timestamp()


@dataclass
class Runtime:
    engine: Any
    factory: Any
    budget_guard: Any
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
    factory, budget_guard = build_test_task1_accounting_factory(engine, clock, keys)
    service = auth._owner_service(factory, None, clock)
    reader = reader_type(
        household_id=household, async_uow_factory=factory, clock=clock, keys=keys, authority=service
    )
    statements: list[str] = []

    def observe(conn: Any, cursor: Any, statement: str, params: Any, ctx: Any, many: Any) -> None:
        statements.append(statement)

    sa.event.listen(engine, "before_cursor_execute", observe)
    try:
        yield Runtime(
            engine,
            factory,
            budget_guard,
            clock,
            keys,
            context,
            service,
            reader,
            crypto,
            statements,
        )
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


async def _accepted_profile(
    rt: Any,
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

    def insert(tx: Any) -> None:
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

    await _canonical_sql(rt.factory, insert, commit=True)
    return subject


async def _accepted_enrollment(
    rt: Any,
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

    def insert(tx: Any) -> None:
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

    await _canonical_sql(rt.factory, insert, commit=True)
    return enrollment, template, consent


def _metadata_sql(rt: Runtime) -> list[str]:
    return [
        s
        for s in rt.statements
        if "encrypted_display_label" in s or "FROM enrollment_sessions AS e" in s
    ]


async def test_reader_feature_exists() -> None:
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_detail_exact_unicode_times_and_no_writes(
    persona_metadata_runtime: Any,
) -> None:
    from tests.owner_lockout_support import _canonical_sql

    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    def seed_original_owner_label(tx: Any) -> None:
        # Original runtime fixture input, completed before the measured read.
        tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                rt.crypto.seal_display_label(rt.household, rt.owner, 1, LABEL),
                str(rt.owner),
            ),
        )

    await _canonical_await(
        rt.factory,
        _canonical_sql(rt.factory, seed_original_owner_label, commit=True),
    )

    async def exercise() -> None:
        rt.statements.clear()
        value = await reader.profile(rt.context, rt.owner)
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

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("profile_class", ["owner", "adult", "k2", "n1"])
async def test_every_stored_class(
    persona_metadata_runtime: Any,
    profile_class: str,
) -> None:
    from tests.owner_lockout_support import _canonical_sql

    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    def seed_original_owner_label(tx: Any) -> None:
        # Preserve the original runtime's owner-label fixture input only.
        # Owner identity, generations, session and qualification are unchanged.
        tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                rt.crypto.seal_display_label(rt.household, rt.owner, 1, LABEL),
                str(rt.owner),
            ),
        )

    await _canonical_await(
        rt.factory,
        _canonical_sql(rt.factory, seed_original_owner_label, commit=True),
    )
    # The reused seed helper owns its canonical worker; do not nest it.
    # These are existing repository fixture profiles, not family creation grants.
    subject = (
        rt.owner if profile_class == "owner" else await consent_support._profile(rt, profile_class)
    )
    result = await _canonical_await(rt.factory, reader.profile(rt.context, subject))
    assert result.profile_class.value == profile_class


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("mutation", ["label", "version", "control", "time", "missing"])
async def test_unreadable_detail_is_unavailable(
    persona_metadata_runtime: Any,
    mutation: str,
) -> None:
    from tests.owner_lockout_support import _canonical_sql

    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    # Existing repository fixture seed, not a successful ProfileService.create.
    # This helper owns its canonical setup worker; do not nest it in exercise.
    subject = await consent_support._profile(rt)

    async def exercise() -> None:
        def mutate(tx: Any) -> None:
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

        # Preserve committed corruption before the independent real reader
        # original. The missing case retains an empty setup transaction and
        # requests another UUID without deleting or changing the seeded adult.
        await _canonical_sql(rt.factory, mutate, commit=True)
        requested_subject = uuid4() if mutation == "missing" else subject
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.profile(rt.context, requested_subject)

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("revoked", [False, True])
async def test_inactive_detail_and_page_lookahead_fail_before_decode(
    persona_metadata_runtime: Any, monkeypatch: Any, revoked: bool
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    async def exercise() -> None:
        subject = await _accepted_profile(
            rt, subject=UUID(int=(1 << 128) - 1), active=0, revoked=auth._NOW if revoked else None
        )
        calls: list[object] = []
        monkeypatch.setattr(ProfileCrypto, "open_display_label", lambda *args: calls.append(args))
        for run in (
            lambda: reader.profile(rt.context, subject),
            lambda: reader.profiles(rt.context, ProfileFilter(limit=1)),
            lambda: reader.profiles(rt.context, ProfileFilter(active=False)),
        ):
            with pytest.raises(PermissionError, match="owner_metadata_policy_unavailable"):
                await run()
        assert calls == []

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("limit", [1, 100])
@pytest.mark.parametrize("active", [None, True])
async def test_equal_time_keyset_traversal_and_no_lookahead_decode(
    persona_metadata_runtime: Any, monkeypatch: Any, limit: int, active: bool | None
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    count = 101 if limit == 100 else 3
    subjects = [
        await _canonical_await(
            rt.factory,
            _accepted_profile(rt, subject=UUID(int=i + 1)),
        )
        for i in range(count)
    ]

    async def exercise() -> None:
        calls: list[UUID] = []
        original = ProfileCrypto.open_display_label

        def observe(self: Any, household: UUID, subject: UUID, version: int, blob: bytes) -> str:
            calls.append(subject)
            return original(self, household, subject, version, blob)

        monkeypatch.setattr(ProfileCrypto, "open_display_label", observe)
        cursor, found = None, []
        while True:
            page = await reader.profiles(
                rt.context,
                ProfileFilter(
                    profile_class=ProfileClass.ADULT, active=active, limit=limit, cursor=cursor
                ),
            )
            found.extend(p.profile_id for p in page.profiles)

            def mutate(tx: Any) -> None:
                tx.exec_driver_sql(
                    "UPDATE subjects SET updated_at=?,encrypted_display_label=? WHERE id=?",
                    (
                        utc_storage(auth._NOW + timedelta(days=1)),
                        rt.crypto.seal_display_label(rt.household, subjects[0], 1, "Changed 花"),
                        str(subjects[0]),
                    ),
                )

            await _canonical_sql(rt.factory, mutate, commit=True)
            cursor = page.next_cursor
            if cursor is None:
                break
        assert found == subjects == calls
        empty = await reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.GUEST))
        assert empty.profiles == () and empty.next_cursor is None

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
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
async def test_current_authority_before_metadata(
    persona_metadata_runtime: Any, mutation: str
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    async def exercise() -> None:
        statements = {
            "owner_epoch": ("UPDATE current_owner_authority SET owner_generation=2", ()),
            "profile_epoch": ("UPDATE subjects SET version=2 WHERE id=?", (str(rt.owner),)),
            "session_epoch": ("UPDATE admin_sessions SET session_version=2", ()),
            "credential_revoked": (
                "UPDATE webauthn_credentials SET revoked_at=?",
                (utc_storage(auth._NOW),),
            ),
            "credential_rp": ("UPDATE webauthn_credentials SET rp_id='other.invalid'", ()),
            "credential_origin": (
                "UPDATE webauthn_credentials SET origin='https://other.invalid'",
                (),
            ),
            "session_revoked": (
                "UPDATE admin_sessions SET revoked_at=?",
                (utc_storage(auth._NOW),),
            ),
        }
        if mutation == "expiry":
            rt.clock.advance(rt.context.principal.idle_expires_at - rt.clock.now())
            assert rt.clock.now() == rt.context.principal.idle_expires_at
        else:

            def mutate(tx: Any) -> None:
                tx.exec_driver_sql(*statements[mutation])

            await _canonical_sql(rt.factory, mutate, commit=True)
        rt.statements.clear()
        with pytest.raises(PermissionError):
            await reader.profile(rt.context, rt.owner)
        assert _metadata_sql(rt) == []

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_invalid_cursor_precedes_profile_query(
    persona_metadata_runtime: Any, monkeypatch: Any
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    base_reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    async def exercise() -> None:
        def seed_original_owner_label(tx: Any) -> None:
            tx.exec_driver_sql(
                "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
                (
                    rt.crypto.seal_display_label(rt.household, rt.owner, 1, LABEL),
                    str(rt.owner),
                ),
            )

        # Restore the original runtime's valid owner fixture input before the
        # unfiltered cursor-producing read; no owner/generation/session change.
        await _canonical_sql(rt.factory, seed_original_owner_label, commit=True)
        await _accepted_profile(rt)
        first = await base_reader.profiles(rt.context, ProfileFilter(limit=1))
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
                await base_reader.profiles(rt.context, filters)
        assert _metadata_sql(rt) == []
        for profile_key in (
            replace(rt.keys.profile, root_key=bytes(reversed(range(32)))),
            replace(rt.keys.profile, key_id="another-profile-key"),
        ):
            reader = type(base_reader)(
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

        def seed_alternate_admin_session(tx: Any) -> None:
            principal = alternate.principal
            tx.exec_driver_sql(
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
                    utc_storage(auth._NOW),
                    utc_storage(principal.idle_expires_at),
                    utc_storage(principal.absolute_expires_at),
                ),
            )

        # Preserve the original admin-session commit before the separately
        # committed credential-authority seed. Both precede the measured denial.
        await _canonical_sql(rt.factory, seed_alternate_admin_session, commit=True)
        now = rt.clock.now()
        async with owner_original(rt.factory) as original:
            credentials = await original.webauthn_credentials.list_active_for_subject_in_uow(
                rt.household, rt.owner, now=now
            )
            assert len(credentials) == 1
            credential = credentials[0]
            assert credential.capability == "owner_admin"
            assert credential.owner_generation == alternate.principal.owner_generation
            assert credential.profile_version == alternate.principal.profile_version

            def seed_alternate_credential_authority(tx: Any) -> None:
                tx.exec_driver_sql(
                    "INSERT INTO webauthn_session_authorities "
                    "(admin_session_id,credential_id,credential_version,created_at) "
                    "VALUES (?,?,?,?)",
                    (
                        str(alternate.principal.admin_session_id),
                        str(credential.id),
                        credential.credential_version,
                        utc_storage(auth._NOW),
                    ),
                )

            await original.run_sync(seed_alternate_credential_authority)
            assert await rt.service.require_current_in_uow(original, alternate, now) is alternate
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        rt.statements.clear()
        with pytest.raises(PermissionError, match="owner_profile_cursor_invalid"):
            await base_reader.profiles(alternate, ProfileFilter(limit=1, cursor=first.next_cursor))
        assert _metadata_sql(rt) == []

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize(
    "state", ["requested", "capturing", "calibrating", "approved", "cancelled", "expired"]
)
@pytest.mark.parametrize("child", [False, True])
@pytest.mark.parametrize("modality", ["face", "voice"])
async def test_enrollment_states_and_historical_schedule(
    persona_metadata_runtime: Any, state: str, child: bool, modality: str
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, "k2" if child else "adult"))
    enrollment, _, _ = await _canonical_await(
        rt.factory,
        _accepted_enrollment(
            rt, subject, state=state, child=child, modality=modality, linked=state == "approved"
        ),
    )

    def seed_cached_reminder(tx: Any) -> None:
        tx.exec_driver_sql(
            "UPDATE subjects SET next_reenrollment_reminder_at=? WHERE id=?",
            (utc_storage(auth._NOW + timedelta(days=50)), str(subject)),
        )

    await _canonical_await(
        rt.factory, _canonical_sql(rt.factory, seed_cached_reminder, commit=True)
    )

    async def exercise() -> None:
        rt.statements.clear()
        result = await reader.enrollment(rt.context, enrollment)
        assert result.enrollment_id == enrollment and result.profile_id == subject
        assert result.state == state and result.modality == modality
        assert result.created_at == auth._NOW and result.expires_at == auth._NOW + timedelta(
            minutes=10
        )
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

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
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
async def test_corrupt_approved_enrollment_unavailable(
    persona_metadata_runtime: Any, mutation: str
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, "n1"))
    enrollment, template, _ = await _canonical_await(rt.factory, _accepted_enrollment(rt, subject))
    other = await _canonical_await(rt.factory, _accepted_profile(rt))
    other_enrollment, _, other_consent = await _canonical_await(
        rt.factory, _accepted_enrollment(rt, other, child=False)
    )

    def corrupt(tx: Any) -> None:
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

    await _canonical_await(rt.factory, _canonical_sql(rt.factory, corrupt, commit=True))

    async def exercise() -> None:
        reason = (
            "owner_metadata_policy_unavailable"
            if mutation in {"inactive", "revoked"}
            else "owner_metadata_unavailable"
        )
        with pytest.raises(PermissionError, match=reason):
            await reader.enrollment(rt.context, enrollment)

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_revoked_template_suppresses_both_schedule_fields(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, "k2"))
    enrollment, _, _ = await _canonical_await(rt.factory, _accepted_enrollment(rt, subject))

    async def exercise() -> None:
        before = await reader.enrollment(rt.context, enrollment)
        async with owner_original(rt.factory) as uow:
            revoked = await uow.biometric_templates.revoke_subject_modality(
                subject, "face", auth._NOW + timedelta(minutes=2)
            )
            assert len(revoked) == 1
            await uow.commit()
        after = await reader.enrollment(rt.context, enrollment)
        assert after.state == before.state == "approved"
        assert after.closed_at == before.closed_at
        assert after.next_reenrollment_reminder_at is after.biometric_hard_expires_at is None

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_exact_decomposed_unicode_label_is_preserved(
    persona_metadata_runtime: Any,
) -> None:
    from tests.owner_lockout_support import _canonical_sql

    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    label = "Asha 花 e\u0301 🌻"
    # Existing adult fixture seed owns its tracked worker; keep it outside reads.
    subject = await consent_support._profile(rt)

    def seed_original_decomposed_label(tx: Any) -> None:
        tx.exec_driver_sql(
            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
            (
                rt.crypto.seal_display_label(rt.household, subject, 1, label),
                str(subject),
            ),
        )

    await _canonical_await(
        rt.factory,
        _canonical_sql(rt.factory, seed_original_decomposed_label, commit=True),
    )

    async def exercise() -> None:
        assert (await reader.profile(rt.context, subject)).display_label == label
        page = await reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.ADULT))
        assert page.profiles[0].display_label == label

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_genuine_persona_replace_and_clear_preserve_current_version_label(
    persona_metadata_runtime: Any,
) -> None:
    from tuntun_contracts.identity import PersonaTraits
    from tuntun_core.services.transactions.installation_mutation_scope import (
        InstallationOwnedMutationScope,
    )

    from tests.integration.storage import test_profile_persona_version_coherence as persona
    from tests.integration.storage.test_owner_consent_views import (
        _profile as seed_existing_profile,
    )

    rt = persona_metadata_runtime
    base = rt.base
    assert base.phase == "identity_base"
    assert rt.factory is base.factory
    assert rt.clock is base.clock and rt.keys is base.keys
    service = base.services.profiles
    scope = service._scope
    assert type(scope) is InstallationOwnedMutationScope
    assert base.services.consents._scope is scope
    scope.require_uow_factory(rt.factory)
    support = persona.Runtime(
        factory=rt.factory,
        service=service,
        consents=base.services.consents,
        scope=scope,
        crypto=rt.crypto,
        keys=rt.keys,
        clock=rt.clock,
        household_id=rt.household,
        owner_subject_id=rt.owner,
        custody=base.custody,
    )
    await persona._assert_unqualified_base(support)
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await seed_existing_profile(rt)
    original = await persona._read_profile(support, subject)
    await persona._grant_personalization(support, original)
    traits = PersonaTraits(
        context="technical_security", tone="precise", depth="detailed", learning_level="none"
    )
    for expected_version, replacement in ((2, traits), (3, None)):
        before = await persona._read_profile(support, subject)
        command, mutation_auth = persona._command(support, before, replacement)
        changed = await persona._update_persona(support, command, mutation_auth)
        assert changed.version == expected_version
        # Read authority remains the actual production owner service, never mutation_auth.
        detail = await _canonical_await(rt.factory, reader.profile(rt.context, subject))
        assert detail.display_label == LABEL
        page = await _canonical_await(
            rt.factory,
            reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.ADULT)),
        )
        assert page.profiles[0].display_label == LABEL
    await persona._assert_unqualified_base(support)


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

        qualification_session_before = await _canonical_sql(rt.factory, read_qualification_session)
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
                "UPDATE admin_sessions SET authenticated_at=?,idle_expires_at=?,"
                "absolute_expires_at=? WHERE id=?",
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


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_wrong_household_and_exact_input_fail_before_source(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    async def exercise() -> None:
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
                await reader.profile(context, identifier)
        for filters in (
            object(),
            ProfileFilter.model_construct(limit=True),
            ProfileFilter.model_construct(active=1),
        ):
            with pytest.raises((TypeError, ValueError)):
                await reader.profiles(rt.context, filters)
        assert rt.statements == []

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_scoped_cross_household_rows_are_unavailable(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    foreign = uuid4()

    def insert_household(tx: Any) -> None:
        tx.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,'Asia/Singapore',?)",
            (str(foreign), b"synthetic", utc_storage(auth._NOW)),
        )

    await _canonical_await(rt.factory, _canonical_sql(rt.factory, insert_household, commit=True))
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, household=foreign))
    enrollment, _, _ = await _canonical_await(
        rt.factory,
        _accepted_enrollment(rt, subject, state="requested", child=False, linked=False),
    )

    async def exercise() -> None:
        for run in (
            lambda: reader.profile(rt.context, subject),
            lambda: reader.enrollment(rt.context, enrollment),
            lambda: reader.enrollment(rt.context, uuid4()),
        ):
            with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
                await run()
        page = await reader.profiles(rt.context, ProfileFilter(profile_class=ProfileClass.ADULT))
        assert page.profiles == ()

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_clock_after_entry_exact_authority_and_exception_rollback(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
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

    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=CheckedClock(),
        keys=rt.keys,
        authority=DriftingAuthority(),
    )
    engine = rt.base.custody["engine"]

    async def exercise() -> None:
        sa.event.listen(engine, "begin", begin)
        sa.event.listen(engine, "rollback", rollback)
        rt.statements.clear()
        try:
            with pytest.raises(PermissionError, match="owner_read_authority_mismatch"):
                await reader.profile(rt.context, rt.owner)
        finally:
            sa.event.remove(engine, "begin", begin)
            sa.event.remove(engine, "rollback", rollback)
        assert len(rollbacks) == 1 and _metadata_sql(rt) == []

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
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
    persona_metadata_runtime: Any, state: str, field: str, value: str | None
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt))
    enrollment, _, _ = await _canonical_await(
        rt.factory,
        _accepted_enrollment(rt, subject, state=state, child=False, linked=state == "approved"),
    )

    async def exercise() -> None:
        def mutate(tx: Any) -> None:
            tx.exec_driver_sql(
                f"UPDATE enrollment_sessions SET {field}=? WHERE id=?", (value, str(enrollment))
            )

        await _canonical_sql(rt.factory, mutate, commit=True)
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.enrollment(rt.context, enrollment)

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_enrollment_extra_backlink_and_bad_revocation_fail(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, "k2"))
    enrollment, template, _ = await _canonical_await(rt.factory, _accepted_enrollment(rt, subject))
    _, extra, _ = await _canonical_await(rt.factory, _accepted_enrollment(rt, subject, offset=1))

    async def exercise() -> None:
        def add_backlink(tx: Any) -> None:
            tx.exec_driver_sql(
                "UPDATE biometric_templates SET enrollment_session_id=? WHERE id=?",
                (str(enrollment), str(extra)),
            )

        await _canonical_sql(rt.factory, add_backlink, commit=True)
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.enrollment(rt.context, enrollment)

        def revoke_too_early(tx: Any) -> None:
            tx.exec_driver_sql("DELETE FROM biometric_templates WHERE id=?", (str(extra),))
            tx.exec_driver_sql(
                "UPDATE biometric_templates SET revoked_at=? WHERE id=?",
                (utc_storage(auth._NOW), str(template)),
            )

        await _canonical_sql(rt.factory, revoke_too_early, commit=True)
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.enrollment(rt.context, enrollment)

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_enrollment_never_calls_payload_decoders_and_preserves_all_rows(
    persona_metadata_runtime: Any, monkeypatch: Any
) -> None:
    from tuntun_core.adapters.identity.face_template_crypto import SqlCipherFaceTemplateCodec

    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt, "n1"))
    enrollment, _, _ = await _canonical_await(rt.factory, _accepted_enrollment(rt, subject))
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

    def snapshot(tx: Any) -> tuple[tuple[tuple[Any, ...], ...], ...]:
        return tuple(
            tuple(
                tuple(row)
                for row in tx.exec_driver_sql(f"SELECT * FROM {table} ORDER BY 1").fetchall()
            )
            for table in tables
        )

    async def exercise() -> None:
        def forbidden(*args: Any, **kwargs: Any) -> None:
            pytest.fail("metadata read invoked a payload decoder")

        monkeypatch.setattr(ProfileCrypto, "open_traits", forbidden)
        monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
        monkeypatch.setattr(SqlCipherFaceTemplateCodec, "decrypted_face_template", forbidden)
        before = await _canonical_sql(rt.factory, snapshot)
        await reader.enrollment(rt.context, enrollment)
        assert await _canonical_sql(rt.factory, snapshot) == before

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
@pytest.mark.parametrize("mutation", ["label_bounds", "version_type", "noncanonical_uuid"])
async def test_invalid_lookahead_shape_precedes_every_label_decode(
    persona_metadata_runtime: Any, monkeypatch: Any, mutation: str
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )

    async def exercise() -> None:
        subject = await _accepted_profile(rt, subject=UUID("ffffffff-ffff-4fff-8fff-ffffffffffff"))

        def mutate(tx: Any) -> None:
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

        await _canonical_sql(rt.factory, mutate, commit=True)

        def forbidden(*args: Any) -> None:
            pytest.fail("corrupt lookahead allowed label decoding")

        monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.profiles(rt.context, ProfileFilter(limit=1))

    await _canonical_await(rt.factory, exercise())


@pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True)
async def test_unexpected_adult_expiry_and_template_creation_after_approval_fail(
    persona_metadata_runtime: Any,
) -> None:
    rt = persona_metadata_runtime
    assert importlib.util.find_spec(MODULE) is not None, "owner metadata reader is required"
    reader = importlib.import_module(MODULE).SqlOwnerMetadataReader(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        keys=rt.keys,
        authority=rt.service,
    )
    subject = await _canonical_await(rt.factory, _accepted_profile(rt))
    enrollment, template, _ = await _canonical_await(
        rt.factory, _accepted_enrollment(rt, subject, child=True)
    )

    async def exercise() -> None:
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.enrollment(rt.context, enrollment)

        def mutate(tx: Any) -> None:
            tx.exec_driver_sql(
                "UPDATE biometric_templates SET expires_at=NULL,created_at=? WHERE id=?",
                (utc_storage(auth._NOW + timedelta(minutes=2)), str(template)),
            )

        await _canonical_sql(rt.factory, mutate, commit=True)
        with pytest.raises(PermissionError, match="owner_metadata_unavailable"):
            await reader.enrollment(rt.context, enrollment)

    await _canonical_await(rt.factory, exercise())
