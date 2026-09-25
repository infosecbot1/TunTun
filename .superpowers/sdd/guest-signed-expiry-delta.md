# Guest Signed-Ingress and Restored-Expiry Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. ROOT alone applies Python and runs validation. This artifact contains source-only test replacements.

**Goal:** Migrate the three existing signed-presentation cases and two existing restored-expiry cases onto the accepted guest-only resource lifetime, preserving every original success/denial predicate and the literal zero-subject assertion.

**Architecture:** Consume the separately reviewed `lockout_case[guest_identity_base]` view: same accepted resource owner, full identity services, factory, keys, clock and custody, but no seeded SQL household/owner/subject/canonical credential. Each test seeds its original guest household/device/session using unchanged helpers in a committed canonical original. One tracked exercise coroutine performs its original real service flow and materialized canonical readbacks; fixture finalization remains the only closer.

**Tech Stack:** Existing pytest-asyncio, Ed25519 envelope verification, real `PersistentSequenceStore`, real guest consent/challenge services and receipt HMAC signer, canonical SQL/custody helpers.

## Global Constraints

- Change only the five named definitions in `tests/integration/identity/test_profile_consent_migration.py`, including their test-local decorators.
- No production/fixture edits, new cases, new engine/factory/native owner, fake signature/grant/validator success, local closer or manual cleanup.
- The proposed `guest_identity_base` fixture view is a prerequisite being independently reviewed. Do not run these replacements until ROOT accepts/applies that view. This document does not implement or claim acceptance of it.
- Expected view interface: `case.phase == "guest_identity_base"`, `case.identity`, `case.services`, `case.factory`, `case.keys`, `case.clock`, `case.custody`, `case.snapshot`; no household/owner is supplied. Random guest household IDs remain test-local SQL context, not additional native resource owners.
- Keep all existing helpers unchanged, including signing/verification, original household/device/session insert helpers, and `_restore_guest_challenge_expiry`. No call to the owner-seeded `_seed_accepted_guest_consent_context` is introduced.
- Preserve `assert subject_count == 0` verbatim. No owner-baseline substitution, count filtering, or owner deletion.
- Keep the shared full builder/helper and its imports: five local bootstrap cases and 15 imported-helper consumers still need later migration.
- ROOT alone edits/runs Python/import/static/test/native work. This author performed none; shell reads and Markdown construction only.

## Task 1: Replace exactly five existing definitions

**Modify:** `tests/integration/identity/test_profile_consent_migration.py`.

**Source snapshot:** SHA-256 `075834d5b76b145d3dfeff3119cabf84b3835c14dee86e8888dbbf9149dd12d0`.

**Import delta:** None. `SimpleNamespace`, `_canonical_await`, `_canonical_sql`, the fixture plugin, and all crypto/service/helper dependencies are already imported. Do not remove any existing import.

- [ ] ROOT/reviewer confirms the prerequisite fixture view preserves the original empty subject/owner SQL baseline while retaining the existing resource lifetime.
- [ ] ROOT replaces each named definition, from its `@pytest.mark.asyncio` decorator through its function body, with the corresponding complete block below. Preserve everything between these definitions, especially the two previously migrated guest tests and their helper.
- [ ] ROOT runs only these five selected parametrized cases through the established bounded approved runtime envelope. Expected result is five cases passing with fixture cleanup proven; this is not an executed result.
- [ ] ROOT reviews the source delta/static results and records actual terminal results. Do not run the surrounding legacy module or delete the shared builder.

The five exact node suffixes are the function names below with `[guest_identity_base]`. No additional parametrized scenario is introduced.

Exact pytest selection (ROOT must place this selection inside the existing approved bounded launcher; this is not a replacement execution policy):

```bash
pytest -q \
  'tests/integration/identity/test_profile_consent_migration.py::test_signed_reachy_guest_disclosure_presentation_persists_and_issues_challenge[guest_identity_base]' \
  'tests/integration/identity/test_profile_consent_migration.py::test_signed_reachy_guest_disclosure_forged_envelope_does_not_authorize_challenge[guest_identity_base]' \
  'tests/integration/identity/test_profile_consent_migration.py::test_signed_reachy_guest_disclosure_wrong_session_device_persists_but_fails_challenge[guest_identity_base]' \
  'tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_challenge_with_restored_within_session_expiry_accepts_hmac[guest_identity_base]' \
  'tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_challenge_with_restored_overlong_expiry_fails_before_receipt_insert[guest_identity_base]'
```

## Complete replacement blocks

### 1. test_signed_reachy_guest_disclosure_presentation_persists_and_issues_challenge

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_signed_reachy_guest_disclosure_presentation_persists_and_issues_challenge(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose: GuestConsentPurpose = "cloud_stt"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        verified = _verify_reachy_guest_disclosure(
            signing_key,
            _make_guest_disclosure_presented_event(
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                presentation_receipt_id=presentation_receipt_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                device_sequence=1,
                occurred_at=now,
            ),
            now,
        )
        await PersistentSequenceStore(uow_factory).accept(verified)

        guest_cloud_consents = container.identity_services.guest_cloud_consents
        challenge = await guest_cloud_consents.issue_presented_challenge(
            household_id,
            session_id,
            purpose,
            disclosure_version,
            presentation_receipt_id,
            now,
        )

        def read_state(connection):
            row = dict(
                connection.exec_driver_sql(
                    "SELECT event_type,correlation_id,device_sequence,payload_hmac_key_id,"
                    "payload_hmac_b64,decision FROM event_receipts WHERE id=?",
                    (str(presentation_receipt_id),),
                )
                .one()
                ._mapping
            )
            subject_count = connection.exec_driver_sql("SELECT count(*) FROM subjects").scalar_one()
            return row, subject_count

        row, subject_count = await _canonical_sql(uow_factory, read_state)

        assert row == {
            "event_type": _guest_disclosure_event_type(purpose, disclosure_version),
            "correlation_id": str(session_id),
            "device_sequence": 1,
            "payload_hmac_key_id": _REACHY_HMAC_KEY_ID,
            "payload_hmac_b64": verified.payload_commitment.value_b64,
            "decision": "accepted",
        }
        assert challenge.presentation_receipt_id == presentation_receipt_id
        assert challenge.purpose == purpose
        assert subject_count == 0

    await _canonical_await(uow_factory, exercise())
```

### 2. test_signed_reachy_guest_disclosure_forged_envelope_does_not_authorize_challenge

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_signed_reachy_guest_disclosure_forged_envelope_does_not_authorize_challenge(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose: GuestConsentPurpose = "cloud_stt"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        event = _make_guest_disclosure_presented_event(
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            presentation_receipt_id=presentation_receipt_id,
            purpose=purpose,
            disclosure_version=disclosure_version,
            device_sequence=1,
            occurred_at=now,
        )
        signed = sign_envelope(
            signing_key,
            _REACHY_SIGNING_KEY_ID,
            _REACHY_HMAC_ROOT,
            event,
        )
        forged = signed.model_copy(
            update={"signature_b64": base64.b64encode(bytes(64)).decode("ascii")}
        )

        with pytest.raises(ValueError, match="invalid envelope signature"):
            verify_envelope(
                signing_key.public_key(),
                _REACHY_SIGNING_KEY_ID,
                {_REACHY_HMAC_KEY_ID: _REACHY_HMAC_ROOT},
                forged,
                household_id,
                device_id,
                now,
            )
        with pytest.raises(ConsentDenied, match="guest_disclosure_presentation_mismatch"):
            await container.identity_services.guest_cloud_consents.issue_presented_challenge(
                household_id,
                session_id,
                purpose,
                disclosure_version,
                presentation_receipt_id,
                now,
            )

        def read_state(connection):
            event_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            return event_count

        event_count = await _canonical_sql(uow_factory, read_state)

        assert event_count == 0

    await _canonical_await(uow_factory, exercise())
```

### 3. test_signed_reachy_guest_disclosure_wrong_session_device_persists_but_fails_challenge

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_signed_reachy_guest_disclosure_wrong_session_device_persists_but_fails_challenge(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    signing_key = Ed25519PrivateKey.generate()
    household_id = uuid4()
    session_device_id = uuid4()
    presenting_device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose: GuestConsentPurpose = "cloud_stt"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=session_device_id,
                now=now,
                last_sequence=0,
            )
            _insert_guest_device_only(
                connection,
                household_id=household_id,
                device_id=presenting_device_id,
                now=now,
                last_sequence=0,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=session_device_id,
                session_id=session_id,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        verified = _verify_reachy_guest_disclosure(
            signing_key,
            _make_guest_disclosure_presented_event(
                household_id=household_id,
                device_id=presenting_device_id,
                session_id=session_id,
                presentation_receipt_id=presentation_receipt_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                device_sequence=1,
                occurred_at=now,
            ),
            now,
        )
        await PersistentSequenceStore(uow_factory).accept(verified)

        with pytest.raises(ConsentDenied, match="guest_disclosure_presentation_mismatch"):
            await container.identity_services.guest_cloud_consents.issue_presented_challenge(
                household_id,
                session_id,
                purpose,
                disclosure_version,
                presentation_receipt_id,
                now,
            )

    await _canonical_await(uow_factory, exercise())
```

### 4. test_sql_guest_challenge_with_restored_within_session_expiry_accepts_hmac

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_sql_guest_challenge_with_restored_within_session_expiry_accepts_hmac(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    keys = case.keys
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose: GuestConsentPurpose = "cloud_stt"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_consent_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                presentation_receipt_id=presentation_receipt_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        challenge = await container.identity_services.guest_consents.issue_challenge(
            household_id,
            session_id,
            ConsentPurpose.CLOUD_STT,
            disclosure_version,
            presentation_receipt_id,
            now,
        )
        restored_expires_at = now + timedelta(minutes=29)

        def restore_expiry(connection):
            return _restore_guest_challenge_expiry(
                connection,
                keys=keys,
                challenge_id=challenge.id,
                household_id=household_id,
                session_id=session_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                presentation_receipt_id=presentation_receipt_id,
                issued_at=now,
                expires_at=restored_expires_at,
            )

        key_id = await _canonical_sql(uow_factory, restore_expiry, commit=True)

        receipt = await container.identity_services.guest_consents.accept_challenge(
            challenge.id,
            "yes",
            now,
        )

        def read_state(connection):
            challenge_state = connection.exec_driver_sql(
                "SELECT state,consumed_at FROM guest_disclosure_challenges WHERE id=?",
                (str(challenge.id),),
            ).one()
            persisted_receipt = connection.exec_driver_sql(
                "SELECT challenge_id,granted FROM guest_session_consent_receipts WHERE id=?",
                (str(receipt.id),),
            ).one()
            return tuple(challenge_state), tuple(persisted_receipt)

        challenge_state, persisted_receipt = await _canonical_sql(uow_factory, read_state)

        assert key_id == keys.receipt.key_id
        assert receipt.challenge_id == challenge.id
        assert tuple(challenge_state) == ("accepted", utc_storage(now))
        assert tuple(persisted_receipt) == (str(challenge.id), 1)

    await _canonical_await(uow_factory, exercise())
```

### 5. test_sql_guest_challenge_with_restored_overlong_expiry_fails_before_receipt_insert

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_sql_guest_challenge_with_restored_overlong_expiry_fails_before_receipt_insert(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    uow_factory = case.factory
    assert case.custody["factory"] is uow_factory
    container = case.identity
    assert container.identity_services is case.services
    keys = case.keys
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    purpose: GuestConsentPurpose = "cloud_stt"
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise() -> None:
        def insert_context(connection):
            _insert_guest_consent_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                presentation_receipt_id=presentation_receipt_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                now=now,
            )

        await _canonical_sql(uow_factory, insert_context, commit=True)

        challenge = await container.identity_services.guest_consents.issue_challenge(
            household_id,
            session_id,
            ConsentPurpose.CLOUD_STT,
            disclosure_version,
            presentation_receipt_id,
            now,
        )
        restored_expires_at = now + timedelta(minutes=31)

        def restore_expiry(connection):
            return _restore_guest_challenge_expiry(
                connection,
                keys=keys,
                challenge_id=challenge.id,
                household_id=household_id,
                session_id=session_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                presentation_receipt_id=presentation_receipt_id,
                issued_at=now,
                expires_at=restored_expires_at,
            )

        key_id = await _canonical_sql(uow_factory, restore_expiry, commit=True)

        with pytest.raises(ConsentDenied, match="active_guest_disclosure_challenge_required"):
            await container.identity_services.guest_consents.accept_challenge(
                challenge.id,
                "yes",
                now,
            )

        def read_state(connection):
            state = connection.exec_driver_sql(
                "SELECT state FROM guest_disclosure_challenges WHERE id=?",
                (str(challenge.id),),
            ).scalar_one()
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM guest_session_consent_receipts WHERE challenge_id=?",
                (str(challenge.id),),
            ).scalar_one()
            return state, receipt_count

        state, receipt_count = await _canonical_sql(uow_factory, read_state)

        assert key_id == keys.receipt.key_id
        assert state == "open"
        assert receipt_count == 0

    await _canonical_await(uow_factory, exercise())
```

## Preservation and lifecycle review checklist

- Signed-positive retains the generated Ed25519 key, real signing/verifying helper, real sequence-store acceptance at sequence 1, exact event receipt dictionary, actual challenge presentation/purpose, and literal subject count zero.
- Forged-envelope retains the zeroed 64-byte signature, actual verifier's `invalid envelope signature`, actual absent-presentation denial, and zero persisted events. It never submits a forged event to the persistence store or seeds a successful presentation receipt.
- Wrong-device retains both same-household devices, session on the first, real signed/verified presentation from the second, successful actual sequence persistence, then the original exact presentation-mismatch denial. No earlier signature/sequence failure replaces that predicate.
- Both expiry cases still issue the real challenge first, then call unchanged `_restore_guest_challenge_expiry` with the exact real receipt key bundle. The returned signer key ID survives the committed callback. +29 minutes remains a positive valid-HMAC acceptance; +31 minutes remains the over-session denial, open challenge and zero receipt. Both accept at the original `now`.
- All original SQL text, selections and assertion lines are preserved. Read dictionaries/scalars/tuples are materialized before the canonical read original exits.
- `_canonical_sql(..., commit=True)` commits only original setup/restoration operations. Its read calls roll back read originals. All are awaited inside a single `_canonical_await(..., exercise())` worker per test, together with real service-created originals. No nested worker, raw engine access, local factory allocation or `aclose` remains in any replacement.
- The only clock substitution is the accepted `case.clock.now()`, consistently used by setup, envelope validation and actual services. No historical backdating or artificial clock advance is introduced.
- These tests retain isolated cryptographic or synthetic receipt provenance exactly as before. They do not claim physical Reachy attendance, owner authentication, family qualification or recovery.

No broader suite acceptance or direct shared-builder removal follows from these five cases.
