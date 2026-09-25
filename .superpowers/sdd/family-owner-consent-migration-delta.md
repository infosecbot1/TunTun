# Owner consent reader: complete accepted-base migration proposal

2026-09-25. SOURCE-ONLY. This agent read source and authored this Markdown;
no Python file, Python/import, test/runtime/native call, Git write, network,
installed state, credentials, native authentication, or cleanup was performed.
ROOT alone applies/formats/verifies. Existing native custody constraints remain.

## Scope and actual dependency

Replace only `tests/integration/storage/test_owner_consent_views.py` with the
complete source below. Do not edit the shared metadata fixture or the accepted
owner-lockout fixture. The module-local `metadata_runtime` now depends on the
existing `lockout_case(identity_base)`; it never requests `migrated_database`.

All 16 existing test definitions and their parameter matrices and assertion
predicates are retained. The transport of setup/read operations changes:

- The late full identity-builder helper becomes an accessor for the base's
  already-created real `ConsentService`.
- Fourteen profile-setup calls use the asynchronous observed-original helper.
  This is repository fixture seeding, not family `ProfileService.create`.
- Fourteen signed receipt-setup calls retain the old exact signing fields and
  raw insert semantics (including intentionally absent current pointers).
- All six old raw `rt.engine.begin()` blocks, including receipt insertion, become
  synchronous SQL callbacks executed inside `_canonical_sql(..., commit=True)`
  and settled through `_canonical_await`.
- Four direct service checks use `owner_original(rt.factory)` and retain their
  same-original assertions and explicit rollbacks.
- Thirteen real reader invocations run through the tracked `_read` helper,
  which delegates unchanged to `reader.consents` under `_canonical_await`.
  No read gets a fake reader, replacement authorization result, or recovery deny.

A source-text comparison found all original test names and every original
assert-start line retained. This is an editing check, not a Python parse or runtime
result. The whole proposed source is supplied so no unlisted mechanical edits are
needed; ROOT can format import order/line wrapping when applying it.

## Explicit synthetic session boundary

The base contains one synthetic canonical fixture credential and a genuine closed
offline installation fence. This migration reads that existing credential through
the real repository, constructs a synthetic `AdminSessionPrincipal` at the base's
actual clock time, persists it through the real admin-session repository, and
links it to that exact existing credential/version in the same observed original.

This avoids the old metadata helper's hardcoded session timestamp and hardcoded
different credential ID, both of which would be wrong for the base. The production
owner service validates this seeded context in that same original before commit.
No WebAuthn registration/assertion, bound grant issuance, owner-lockout login,
qualification, or installed-provenance claim is made. The seed is the same kind
of explicit synthetic authority fixture as the existing reader tests; the actual
current-owner, session, credential, epoch, expiry, and integrity checks remain real.

SQL statement observation attaches to `base.custody["engine"]`, the already
observed engine. Listener teardown removes only that local listener. There is no
new engine/factory, direct native open, factory close, engine disposal, file
cleanup, default authority, optional guard, or action facade.

## Complete replacement source

```python
from __future__ import annotations

import importlib
import importlib.util
from collections.abc import AsyncIterator, Callable
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
import sqlalchemy as sa
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, Profile, ProfileClass
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
from tuntun_core.services.identity.consent import (
    ConsentDenied,
    ConsentService,
    _subject_consent_receipt_fields,
)
from tuntun_core.services.identity.runtime import HmacReceiptSigner
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_original, require_owner_observation
from tests.owner_lockout_support import _canonical_await, _canonical_sql

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["identity_base"], indirect=True),
]
_COMMON = ("face", "voice", "personalization", "cloud_stt", "cloud_reasoning", "cloud_tts")


@pytest_asyncio.fixture
async def metadata_runtime(lockout_case: Any) -> AsyncIterator[Any]:
    base = lockout_case
    assert base.phase == "identity_base"
    assert base.identity.identity_services is base.services
    assert base.custody["factory"] is base.factory
    base.scope_authority.require_uow_factory(base.factory)
    now = base.clock.now()
    principal = AdminSessionPrincipal(
        admin_session_id=uuid4(),
        household_id=base.household_id,
        subject_id=base.owner_subject_id,
        owner_generation=1,
        profile_version=1,
        session_version=1,
        access_mode="loopback",
        authenticated_at=now,
        idle_expires_at=now + timedelta(minutes=15),
        absolute_expires_at=now + timedelta(hours=8),
    )
    context = OwnerRequestContext(principal=principal)

    async def seed_synthetic_session() -> ProductionOwnerPasskeyAuthService:
        # Existing synthetic credential/session data tests the actual reader's
        # current-owner validation. This is not WebAuthn issuance or qualification.
        async with owner_original(base.factory) as original:
            credentials = await original.webauthn_credentials.list_active_for_subject_in_uow(
                base.household_id, base.owner_subject_id, now=now
            )
            assert len(credentials) == 1
            credential = credentials[0]
            assert credential.capability == "owner_admin"
            assert credential.owner_generation == principal.owner_generation
            assert credential.profile_version == principal.profile_version
            service = ProductionOwnerPasskeyAuthService(
                uow_factory=base.factory,
                clock=base.clock,
                relying_party=WebAuthnRelyingParty(
                    rp_id=credential.rp_id,
                    origin=credential.origin,
                    rp_name="Tuntun Owner Console",
                ),
                local_authentication=base.services.authentication,
                binding_root=base.keys.action_parameters.root_key,
                binding_key_id=base.keys.action_parameters.key_id,
            )
            service.require_uow_factory(base.factory)
            await original.admin_sessions.insert_in_uow(principal, None)
            await original.run_sync(
                lambda tx: tx.exec_driver_sql(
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
            )
            assert await service.require_current_in_uow(original, context, now) is context
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return service

    service = await _canonical_await(base.factory, seed_synthetic_session())
    require_owner_observation(base.custody)
    statements: list[str] = []
    engine = base.custody["engine"]

    def observe(conn: Any, cursor: Any, statement: str, params: Any, ctx: Any, many: Any) -> None:
        statements.append(statement)

    sa.event.listen(engine, "before_cursor_execute", observe)
    try:
        yield SimpleNamespace(
            base=base,
            factory=base.factory,
            clock=base.clock,
            keys=base.keys,
            context=context,
            service=service,
            household=base.household_id,
            owner=base.owner_subject_id,
            consents=base.services.consents,
            crypto=base.services.profiles._profile_crypto,
            statements=statements,
        )
    finally:
        # Only this test's SQL observer is ours to remove. The accepted fixture
        # remains the sole owner of factory/native/engine/file cleanup.
        sa.event.remove(engine, "before_cursor_execute", observe)


async def _write(rt: Any, operation: Callable[[Any], Any]) -> Any:
    return await _canonical_await(
        rt.factory, _canonical_sql(rt.factory, operation, commit=True)
    )


async def _read(rt: Any, reader: Any, context: Any, profile_id: Any) -> Any:
    return await _canonical_await(rt.factory, reader.consents(context, profile_id))


async def _profile(rt: Any, profile_class: str = "adult") -> UUID:
    subject = uuid4()
    child = profile_class in {"k2", "n1"}
    now = rt.clock.now()
    profile = Profile(
        id=subject,
        household_id=rt.household,
        guardian_id=rt.owner if child else None,
        guardian_generation=1 if child else 0,
        profile_class=ProfileClass(profile_class),
        encrypted_display_label=rt.crypto.seal_display_label(
            rt.household, subject, 1, "Asha 花 é 🌻"
        ),
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(),
        active=True,
        authority_generation=1,
        version=1,
        next_reenrollment_reminder_at=None,
        created_at=now,
        updated_at=now,
    )

    async def seed_existing_profile() -> None:
        # Repository fixture data, not a successful family ProfileService.create.
        async with owner_original(rt.factory) as original:
            await original.profiles.insert(profile)
            await original.commit()
        assert original.transaction_outcome.state == "committed"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete

    await _canonical_await(rt.factory, seed_existing_profile())
    return subject


def _service(rt: Any) -> ConsentService:
    return rt.consents


def _reader(rt: Any, **overrides: Any) -> Any:
    module = "tuntun_core.adapters.sqlcipher.owner_consent_views"
    assert importlib.util.find_spec(module) is not None, "real owner consent reader is required"
    consents = overrides.pop("consents", None)
    values = {
        "household_id": rt.household,
        "async_uow_factory": rt.factory,
        "clock": rt.clock,
        "authority": rt.service,
        "consents": _service(rt) if consents is None else consents,
    }
    return importlib.import_module(module).SqlOwnerConsentReader(**{**values, **overrides})


async def _receipt(rt: Any, subject: Any, *, child: bool = False, **changes: Any) -> ConsentReceipt:
    now = rt.clock.now()
    fields = {
        "household_id": rt.household,
        "subject_id": subject,
        "actor_id": rt.owner if child else subject,
        "guardian_id": rt.owner if child else None,
        "guardian_generation": 1 if child else None,
        "purpose": ConsentPurpose.FACE,
        "granted": True,
        "policy_version": "phase1-v1",
        "disclosure_version": "phase1-disclosure-v1",
        "created_at": now - timedelta(minutes=1),
        "expires_at": now + timedelta(days=1),
    }
    fields.update(changes)
    signer = HmacReceiptSigner(rt.keys.receipt.root_key, key_id=rt.keys.receipt.key_id)
    key_id, signature = signer.sign_fields(
        "subject_consent_receipt", _subject_consent_receipt_fields(**fields)
    )
    receipt = ConsentReceipt(id=uuid4(), commitment_key_id=key_id, receipt_hmac=signature, **fields)

    def mutate(tx):
        tx.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(receipt.id),
                str(receipt.household_id),
                str(receipt.subject_id),
                str(receipt.actor_id),
                None if receipt.guardian_id is None else str(receipt.guardian_id),
                receipt.guardian_generation,
                receipt.purpose.value,
                int(receipt.granted),
                receipt.policy_version,
                receipt.disclosure_version,
                receipt.commitment_key_id,
                receipt.receipt_hmac,
                utc_storage(receipt.created_at),
                None if receipt.expires_at is None else utc_storage(receipt.expires_at),
            ),
        )

    await _write(rt, mutate)
    return receipt


async def test_real_consent_fixture_authenticates_without_current_pointer(
    metadata_runtime: Any,
) -> None:
    rt = metadata_runtime
    subject = await _profile(rt, "k2")
    receipt = await _receipt(rt, subject, child=True)
    service = _service(rt)
    async with owner_original(rt.factory) as uow:
        current = await service.require_current_in_uow(
            uow, subject, ConsentPurpose.FACE, rt.clock.now()
        )
        assert current == receipt
        assert (await uow.profiles.get(subject)).current_consent_receipt_ids == ()
        await uow.rollback()


@pytest.mark.parametrize(
    ("case", "expected"),
    (
        ("missing", "missing"),
        ("granted", "granted"),
        ("unbounded", "granted"),
        ("revoked", "revoked"),
        ("expired", "expired"),
        ("not_yet_valid", "not_yet_valid"),
        ("authority_changed", "authority_changed"),
    ),
)
async def test_real_sql_fixture_produces_each_authenticated_latest_state(
    metadata_runtime: Any,
    case: str,
    expected: str,
) -> None:
    """Prove the private SQL/signing fixture itself before exercising the new reader."""

    rt = metadata_runtime
    subject = await _profile(rt, "k2")
    now = rt.clock.now()
    receipt = None
    if case != "missing":
        changes = {
            "unbounded": {"expires_at": None},
            "revoked": {"granted": False, "expires_at": now - timedelta(minutes=1)},
            "expired": {"expires_at": now},
            "not_yet_valid": {"created_at": now + timedelta(hours=1)},
            "authority_changed": {"guardian_generation": 2},
        }.get(case, {})
        receipt = await _receipt(rt, subject, child=True, **changes)

    service = _service(rt)
    async with owner_original(rt.factory) as uow:
        result = await service.assess_latest_in_uow(
            uow,
            subject,
            ConsentPurpose.FACE,
            now,
        )
        assert result.state == expected
        assert result.latest_receipt == receipt
        assert result.observed_at == now
        await uow.rollback()


async def test_real_sql_fixture_rejects_corrupt_latest_without_older_fallback(
    metadata_runtime: Any,
) -> None:
    rt = metadata_runtime
    subject = await _profile(rt, "k2")
    await _receipt(
        rt,
        subject,
        child=True,
        created_at=rt.clock.now() - timedelta(hours=1),
    )
    latest = await _receipt(rt, subject, child=True)

    def mutate(tx):
        tx.exec_driver_sql(
            "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
            (b"x" * 32, str(latest.id)),
        )

    await _write(rt, mutate)
    service = _service(rt)
    async with owner_original(rt.factory) as uow:
        with pytest.raises(ConsentDenied, match="^consent_receipt_hmac_invalid$"):
            await service.assess_latest_in_uow(
                uow,
                subject,
                ConsentPurpose.FACE,
                rt.clock.now(),
            )
        await uow.rollback()


@pytest.mark.parametrize("profile_class", ("owner", "adult", "k2", "n1"))
async def test_all_applicable_missing_consents_are_read_only_and_have_no_invented_dates(
    metadata_runtime: Any, profile_class: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    rt = metadata_runtime
    subject = rt.owner if profile_class == "owner" else await _profile(rt, profile_class)

    def no_decryption(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("consent status decrypted profile content")

    monkeypatch.setattr(ProfileCrypto, "open_display_label", no_decryption)
    reader = _reader(rt)
    rt.statements.clear()
    result = await _read(rt, reader, rt.context, subject)
    expected = _COMMON + (
        ("web_search",)
        if profile_class in {"owner", "adult"}
        else (
            "child_durable_memory_v1",
            "private_beta_child_trial",
        )
    )
    assert result.profile_id == subject
    assert tuple(row.purpose.value for row in result.consents) == expected
    assert all(row.state == "missing" for row in result.consents)
    assert all(
        row.granted_at is row.expires_at is row.updated_at is None for row in result.consents
    )
    expected_labels = (
        "Face recognition",
        "Voice recognition",
        "Personalization",
        "Cloud speech recognition",
        "Cloud reasoning",
        "Cloud speech output",
        *(
            ("Web search",)
            if profile_class in {"owner", "adult"}
            else ("Child durable memory", "Private-beta child trial")
        ),
    )
    assert tuple(row.display_text for row in result.consents) == tuple(
        f"{label}: No consent decision is recorded." for label in expected_labels
    )
    assert not any(
        sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
        for sql in rt.statements
    )
    assert not any("memory_records" in sql or "biometric_templates" in sql for sql in rt.statements)


@pytest.mark.parametrize(
    "case",
    (
        "granted",
        "unbounded",
        "revoked",
        "expired",
        "not_yet_valid",
        "authority_changed",
        "authority_changed_revoked",
    ),
)
async def test_latest_authenticated_states_and_timestamps(
    metadata_runtime: Any,
    case: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rt = metadata_runtime
    subject = await _profile(rt, "k2")
    now = rt.clock.now()
    changes = {
        "unbounded": {"expires_at": None},
        "revoked": {"granted": False, "expires_at": now - timedelta(minutes=1)},
        "expired": {"expires_at": now},
        "not_yet_valid": {"created_at": now + timedelta(hours=1)},
        "authority_changed": {"guardian_generation": 2},
        "authority_changed_revoked": {
            "guardian_generation": 2,
            "granted": False,
            "expires_at": now - timedelta(minutes=1),
        },
    }.get(case, {})
    receipt = await _receipt(rt, subject, child=True, **changes)

    def no_decryption(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("consent status decrypted profile content")

    monkeypatch.setattr(ProfileCrypto, "open_display_label", no_decryption)
    service = _service(rt)
    rt.statements.clear()
    result = await _read(rt, _reader(rt, consents=service), rt.context, subject)
    read_statements = tuple(rt.statements)
    row = result.consents[0]
    expected_state = (
        "granted"
        if case == "unbounded"
        else "authority_changed"
        if case == "authority_changed_revoked"
        else case
    )
    assert row.state == expected_state
    assert row.updated_at == receipt.created_at
    assert row.granted_at == (receipt.created_at if receipt.granted else None)
    assert row.expires_at == (receipt.expires_at if receipt.granted else None)
    assert len(result.consents) == 8
    expected_sentence = {
        "granted": "Consent is current.",
        "unbounded": "Consent is current.",
        "revoked": "Consent was revoked.",
        "expired": "Consent has expired.",
        "not_yet_valid": "Consent is not yet valid.",
        "authority_changed": "Guardian authority has changed.",
        "authority_changed_revoked": "Guardian authority has changed.",
    }[case]
    assert row.display_text == f"Face recognition: {expected_sentence}"
    for forbidden in (str(receipt.id), receipt.commitment_key_id, str(rt.owner)):
        assert forbidden not in result.model_dump_json()
    assert not any(
        sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
        for sql in read_statements
    )
    assert not any(
        table in sql.lower()
        for table in ("memory_records", "biometric_templates", "encrypted_display_label")
        for sql in read_statements
    )
    async with owner_original(rt.factory) as uow:
        if row.state == "granted":
            assert (
                await service.require_current_in_uow(uow, subject, receipt.purpose, now) == receipt
            )
        else:
            with pytest.raises(ConsentDenied):
                await service.require_current_in_uow(uow, subject, receipt.purpose, now)
        await uow.rollback()


async def test_complete_child_list_includes_current_trial_and_durable_memory(
    metadata_runtime: Any,
) -> None:
    rt = metadata_runtime
    subject = await _profile(rt, "n1")
    purposes = _COMMON + ("child_durable_memory_v1", "private_beta_child_trial")
    for purpose in purposes:
        await _receipt(rt, subject, child=True, purpose=ConsentPurpose(purpose))
    result = await _read(rt, _reader(rt), rt.context, subject)
    assert tuple(row.purpose.value for row in result.consents) == purposes
    assert all(row.state == "granted" for row in result.consents)


@pytest.mark.parametrize("case", ("future", "revoked", "corrupt"))
async def test_latest_decision_never_resurrects_older_grant(
    metadata_runtime: Any, case: str
) -> None:
    rt = metadata_runtime
    subject = await _profile(rt)
    await _receipt(rt, subject, created_at=rt.clock.now() - timedelta(hours=1))
    latest = await _receipt(
        rt,
        subject,
        **{
            "future": {"created_at": rt.clock.now() + timedelta(hours=1)},
            "revoked": {"granted": False, "expires_at": rt.clock.now() - timedelta(minutes=1)},
            "corrupt": {},
        }[case],
    )
    if case == "corrupt":

        def mutate(tx):
            tx.exec_driver_sql(
                "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?", (b"x" * 32, str(latest.id))
            )

        await _write(rt, mutate)
        with pytest.raises(PermissionError):
            await _read(rt, _reader(rt), rt.context, subject)
    else:
        result = await _read(rt, _reader(rt), rt.context, subject)
        assert result.consents[0].state == ("not_yet_valid" if case == "future" else "revoked")
        assert result.consents[0].updated_at == latest.created_at


@pytest.mark.parametrize("case", ("missing", "inactive", "revoked", "wrong_household"))
async def test_target_scope_and_lifecycle_deny_read(metadata_runtime: Any, case: str) -> None:
    rt = metadata_runtime
    subject = await _profile(rt)
    if case == "missing":
        subject = uuid4()
    else:

        def mutate(tx):
            if case == "inactive":
                tx.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(subject),))
            elif case == "revoked":
                tx.exec_driver_sql(
                    "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                    (utc_storage(rt.clock.now()), str(subject)),
                )
            else:
                other = uuid4()
                tx.exec_driver_sql(
                    "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                    "VALUES(?,?,?,?)",
                    (str(other), b"not-read", "Asia/Singapore", utc_storage(rt.clock.now())),
                )
                tx.exec_driver_sql(
                    "UPDATE subjects SET household_id=? WHERE id=?", (str(other), str(subject))
                )

        await _write(rt, mutate)
    with pytest.raises(PermissionError):
        await _read(rt, _reader(rt), rt.context, subject)


@pytest.mark.parametrize(
    "case", ("owner_epoch", "credential_revoked", "session_version", "expired")
)
async def test_current_owner_authority_is_required(metadata_runtime: Any, case: str) -> None:
    rt = metadata_runtime
    subject = await _profile(rt)

    def mutate(tx):
        if case == "owner_epoch":
            tx.exec_driver_sql(
                "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
                (str(rt.household),),
            )
        elif case == "credential_revoked":
            tx.exec_driver_sql(
                "UPDATE webauthn_credentials SET revoked_at=?", (utc_storage(rt.clock.now()),)
            )
        elif case == "session_version":
            tx.exec_driver_sql(
                "UPDATE admin_sessions SET session_version=2 WHERE id=?",
                (str(rt.context.principal.admin_session_id),),
            )

    await _write(rt, mutate)
    if case == "expired":
        rt.clock.now = lambda: rt.context.principal.absolute_expires_at
    with pytest.raises(PermissionError):
        await _read(rt, _reader(rt), rt.context, subject)


@pytest.mark.parametrize("case", ("expiry", "future_start", "backward"))
async def test_read_rejects_time_transition_before_publication(
    metadata_runtime: Any, case: str
) -> None:
    rt = metadata_runtime
    subject = await _profile(rt)
    now = rt.clock.now()
    boundary = now + timedelta(seconds=1)
    await _receipt(
        rt,
        subject,
        **{
            "expiry": {"expires_at": boundary},
            "future_start": {"created_at": boundary},
            "backward": {},
        }[case],
    )
    service = _service(rt)
    original = service.assess_latest_in_uow
    observed_uows: list[Any] = []

    async def advance_clock(uow: Any, target: Any, purpose: Any, observed: Any) -> Any:
        result = await original(uow, target, purpose, observed)
        observed_uows.append(uow)
        assert observed == now
        rt.clock.now = lambda: now - timedelta(seconds=1) if case == "backward" else boundary
        return result

    service.assess_latest_in_uow = advance_clock
    with pytest.raises(PermissionError):
        await _read(rt, _reader(rt, consents=service), rt.context, subject)
    assert len(observed_uows) == 7
    assert all(uow is observed_uows[0] for uow in observed_uows)
    assert rt.factory._active_owner is None


async def test_read_uses_earliest_next_change_across_all_purposes(
    metadata_runtime: Any,
) -> None:
    rt = metadata_runtime
    subject = await _profile(rt)
    now = rt.clock.now()
    await _receipt(rt, subject, purpose=ConsentPurpose.FACE, expires_at=now + timedelta(seconds=2))
    await _receipt(rt, subject, purpose=ConsentPurpose.VOICE, expires_at=now + timedelta(seconds=1))
    service = _service(rt)
    original = service.assess_latest_in_uow
    observed: list[tuple[Any, ConsentPurpose, Any]] = []

    async def cross_second_boundary(
        uow: Any,
        target: Any,
        purpose: ConsentPurpose,
        fixed_now: Any,
    ) -> Any:
        result = await original(uow, target, purpose, fixed_now)
        observed.append((uow, purpose, fixed_now))
        if purpose is ConsentPurpose.CLOUD_TTS:
            rt.clock.now = lambda: now + timedelta(seconds=1)
        return result

    service.assess_latest_in_uow = cross_second_boundary
    with pytest.raises(PermissionError):
        await _read(rt, _reader(rt, consents=service), rt.context, subject)
    assert [purpose for _, purpose, _ in observed] == [
        ConsentPurpose.FACE,
        ConsentPurpose.VOICE,
        ConsentPurpose.PERSONALIZATION,
        ConsentPurpose.CLOUD_STT,
        ConsentPurpose.CLOUD_REASONING,
        ConsentPurpose.CLOUD_TTS,
        ConsentPurpose.WEB_SEARCH,
    ]
    assert all(uow is observed[0][0] and fixed_now == now for uow, _, fixed_now in observed)
    assert rt.factory._active_owner is None


async def test_reader_revalidates_owner_in_same_uow_after_assessment(
    metadata_runtime: Any,
) -> None:
    rt = metadata_runtime
    subject = await _profile(rt)
    service = rt.service
    original = service.require_current_in_uow
    calls: list[tuple[Any, OwnerRequestContext, Any]] = []

    async def reject_terminal_revalidation(
        uow: Any,
        context: OwnerRequestContext,
        now: Any,
    ) -> OwnerRequestContext:
        calls.append((uow, context, now))
        if len(calls) == 2:
            raise PermissionError("synthetic terminal owner change")
        return await original(uow, context, now)

    service.require_current_in_uow = reject_terminal_revalidation
    with pytest.raises(PermissionError, match="synthetic terminal owner change"):
        await _read(rt, _reader(rt, authority=service), rt.context, subject)
    assert len(calls) == 2
    assert calls[0][0] is calls[1][0]
    assert calls[0][1] is calls[1][1] is rt.context
    assert calls[0][2] == calls[1][2] == rt.clock.now()
    assert rt.factory._active_owner is None


@pytest.mark.parametrize("case", ("consent_boundary", "owner_expiry"))
async def test_publication_time_is_sampled_after_terminal_authority_await(
    metadata_runtime: Any,
    case: str,
) -> None:
    rt = metadata_runtime
    subject = await _profile(rt)
    now = rt.clock.now()
    if case == "consent_boundary":
        boundary = now + timedelta(seconds=1)
        await _receipt(rt, subject, expires_at=boundary)
    else:
        boundary = rt.context.principal.idle_expires_at
    service = rt.service
    original = service.require_current_in_uow
    calls = 0

    async def cross_during_terminal_authority(
        uow: Any,
        context: OwnerRequestContext,
        checked_at: Any,
    ) -> OwnerRequestContext:
        nonlocal calls
        calls += 1
        current = await original(uow, context, checked_at)
        if calls == 2:
            rt.clock.now = lambda: boundary
        return current

    service.require_current_in_uow = cross_during_terminal_authority
    with pytest.raises(PermissionError):
        await _read(rt, _reader(rt, authority=service), rt.context, subject)
    assert calls == 2
    assert rt.factory._active_owner is None


async def test_one_corrupt_purpose_denies_other_valid_purposes(metadata_runtime: Any) -> None:
    rt = metadata_runtime
    subject = await _profile(rt)
    await _receipt(rt, subject)
    latest = await _receipt(rt, subject, purpose=ConsentPurpose.CLOUD_TTS)

    def mutate(tx):
        tx.exec_driver_sql(
            "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?", (b"x" * 32, str(latest.id))
        )

    await _write(rt, mutate)
    reader = _reader(rt)
    rt.statements.clear()
    with pytest.raises(PermissionError):
        await _read(rt, reader, rt.context, subject)
    assert rt.factory._active_owner is None
    assert not any(
        sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
        for sql in rt.statements
    )


async def test_exact_context_profile_id_and_epoch_are_required_before_sql(
    metadata_runtime: Any,
) -> None:
    rt = metadata_runtime
    reader = _reader(rt)
    wrong_household = OwnerRequestContext(
        principal=rt.context.principal.model_copy(update={"household_id": uuid4()})
    )
    unsafe_epoch_principal = AdminSessionPrincipal.model_construct(
        **{
            **rt.context.principal.model_dump(mode="python"),
            "owner_generation": True,
        }
    )
    unsafe_epoch = OwnerRequestContext(principal=unsafe_epoch_principal)

    class ContextSubclass(OwnerRequestContext):
        pass

    rt.statements.clear()
    attempts = (
        (wrong_household, rt.owner),
        (unsafe_epoch, rt.owner),
        (ContextSubclass(principal=rt.context.principal), rt.owner),
        (rt.context, str(rt.owner)),
        (object(), rt.owner),
    )
    for context, profile_id in attempts:
        with pytest.raises((PermissionError, TypeError, ValueError)):
            await _read(rt, reader, context, profile_id)
    assert rt.statements == []


async def test_reader_constructor_rejects_incomplete_composition_before_sql(
    metadata_runtime: Any,
) -> None:
    rt = metadata_runtime
    valid = {
        "household_id": rt.household,
        "async_uow_factory": rt.factory,
        "clock": rt.clock,
        "authority": rt.service,
        "consents": _service(rt),
    }
    replacements = (
        {"household_id": str(rt.household)},
        {"async_uow_factory": object()},
        {"clock": object()},
        {"authority": object()},
        {"consents": object()},
        {"consents": ConsentService},
    )
    module = "tuntun_core.adapters.sqlcipher.owner_consent_views"
    assert importlib.util.find_spec(module) is not None, "real owner consent reader is required"
    reader_type = importlib.import_module(module).SqlOwnerConsentReader
    rt.statements.clear()
    for replacement in replacements:
        with pytest.raises(TypeError):
            reader_type(**{**valid, **replacement})
    assert rt.statements == []

```

## ROOT application/verification boundary

The original full-builder import/call, metadata fixture alias/import, raw
`rt.engine` accesses, and raw `rt.factory()` contexts must be absent from this
file after application. The only factory allocation performed by reader calls
remains inside the unchanged production reader and is observed by accepted
custody; the test helper neither wraps nor substitutes its original.

Check the preserved tests against their original predicates: seven authenticated
latest states; seven displayed latest-state variants; all four profile classes;
full child purpose list; no older fallback; four target-scope variants; four
current-owner variants; three publication-time transitions; earliest-purpose
boundary; same-UoW terminal authority revalidation; post-await publication time;
whole-read rejection for one corrupt purpose; and pre-SQL rejection of invalid
contexts/composition. Do not replace any with a lockout-qualification expectation.

No runtime pass count accompanies this proposal, and this migration does not
approve native execution outside `issued_install` plus existing owner custody.
It removes one actual full-builder seam while preserving all existing reader
tests in that file on the same accepted base lifecycle.

