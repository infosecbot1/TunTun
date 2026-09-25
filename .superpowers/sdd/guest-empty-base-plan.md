# Guest-empty consent migration implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development. ROOT alone edits Python and executes all runtime/static work; agents supply independent source proposals and reviews.

**Goal:** Migrate exactly ten original guest consumers onto the existing accepted custody without weakening any original guest oracle.

**Architecture:** One explicit guest_identity_base fixture selection skips only synthetic owner seeding, composes the real full identity on the same sole accounting factory and exact authority, and yields before first original. Consumers seed their unchanged guest context and execute real services/SQL under canonical workers. Common teardown stays sole closer.

**Tech Stack:** Existing pytest-asyncio, SQLCipher custody, Ed25519 signed ingress, real guest HMAC services.

## Global constraints

ROOT-only Python; existing venv; 180-second process-group supervisor; 512 MiB floor; native groups alone; no bytecode/pytest cache; unique /private/tmp basetemp. No Git writes, install, network, listeners, installed database, credentials, native authentication, VPN, robot, new owner/factory/engine, reopen, no-op-close, quarantine clearing or manual cleanup. Existing dirty source preserved. No whole legacy module execution. Standing approval covers this small internal fixture change.

## Task 1: Test-first fixture selection

Modify tests/integration/identity/test_profile_consent_migration.py and tests/owner_lockout_support.py only.
Consumes original guest setup helpers and existing issued_install/lockout_case; produces guest_identity_base with exactly phase/identity/services/keys/clock/factory/custody/layout/snapshot.

- [x] Apply only the first complete test block below, preserving its original literal subject_count == 0.
- [x] Run that exact node under the saved bounded supervisor. Expected unsupported-phase assertion in fixture (selection RED, not a product behavior regression), genuine common cleanup.
- [x] Read independent fixture source review, then apply the exact three-hunk fixture patch below.
- [x] Rerun the identical exact node. Expected one pass with real signed presentation, challenge and zero subjects.
- [x] No commit; preserve uncommitted work.

## Task 2: Remaining nine consumers

- [x] Read independent signed/expiry and bootstrap source reviews. Apply only the other nine complete blocks below.
- [x] Run all ten exact selected nodes under bounded native-alone supervision. Expected ten passes, not whole-module acceptance.
- [x] Run focused Ruff check and format check for the two changed files; any formatter change precedes final runtime verification.
- [x] Run exact ten plus previously accepted 27 controls saved in authGuestFinalNodes. Expected 37 distinct cases, prior runs overlapping not additive.
- [x] Compare unaffected source against captured originals; retain shared helper required by 15 external consumers. Verify unrelated previous pins. Read independent applied-source reviews and capture final file hashes.
- [x] Record all actual terminal outcomes, failures if any, limitations and remaining scope in the scoped report/checkpoint. No full-goal/home-ready claim.

## Complete fixture patch

```diff
*** Begin Patch
*** Update File: tests/owner_lockout_support.py
@@
         if phase in {
             "action_evidence",
+            "guest_identity_base",
             "identity_base",
@@
-        _seed_lockout_owner(custody, clock.now(), keys)
+        if getattr(request, "param", "pending_action") != "guest_identity_base":
+            _seed_lockout_owner(custody, clock.now(), keys)
         if getattr(request, "param", "pending_action") == "identity_services_only_inputs":
@@
         services = identity.identity_services
         assert not factory._registration_closed
         assert "owner_lockout" in factory._repository_facades
+        if getattr(request, "param", "pending_action") == "guest_identity_base":
+            # Preserve empty identity tables for the existing guest-only tests.
+            # Composition binds real authority but never enters family custody.
+            assert custody["originals"] == []
+            assert identity.uow_factory is factory
+            assert identity.identity_services is services
+            scope_authority.require_uow_factory(factory)
+            services.authentication.require_uow_factory(factory)
+            services.enrollment_mutations.mutation_scope.require_uow_factory(factory)
+            require_owner_observation(custody)
+            yield SimpleNamespace(
+                phase="guest_identity_base",
+                identity=identity,
+                services=services,
+                keys=keys,
+                clock=clock,
+                factory=factory,
+                custody=custody,
+                layout=issued_install.layout,
+                snapshot=lambda: _canonical_snapshot(factory),
+            )
+            return
         if getattr(request, "param", "pending_action") == "identity_base":
*** End Patch
```

## Complete consumer replacements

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

### 6. test_sql_guest_cloud_bootstrap_consumes_external_presentations_per_live_challenge

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_sql_guest_cloud_bootstrap_consumes_external_presentations_per_live_challenge(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    assert case.custody["factory"] is case.factory
    assert case.identity.identity_services is case.services
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()
    purposes: tuple[GuestConsentPurpose, ...] = (
        "cloud_stt",
        "cloud_reasoning",
        "cloud_tts",
    )

    async def exercise():
        def seed_context(connection):
            # Original synthetic presentations, not verified Reachy ingress.
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=44,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )
            for device_sequence, purpose, presentation_receipt_id in zip(
                (42, 43, 44),
                purposes,
                presentation_receipt_ids,
                strict=True,
            ):
                _insert_guest_disclosure_presentation_event(
                    connection,
                    household_id=household_id,
                    device_id=device_id,
                    session_id=session_id,
                    presentation_receipt_id=presentation_receipt_id,
                    purpose=purpose,
                    disclosure_version=disclosure_version,
                    occurred_at=now,
                    device_sequence=device_sequence,
                )

        await _canonical_sql(case.factory, seed_context, commit=True)
        responder = _ChallengeResponder("haan")
        result = await case.services.guest_cloud_consents.accept_session_cloud(
            household_id,
            session_id,
            disclosure_version=disclosure_version,
            presenter=_PresentationSource(presentation_receipt_ids),
            responder=responder,
            now=now,
        )

        assert tuple(item.purpose for item in responder.challenges) == purposes
        assert tuple(item.purpose for item in result.challenges) == purposes
        assert tuple(item.purpose for item in result.receipts) == purposes
        assert tuple(item.id for item in responder.challenges) == tuple(
            item.id for item in result.challenges
        )
        assert tuple(item.presentation_receipt_id for item in result.receipts) == (
            presentation_receipt_ids
        )

        for purpose, receipt in zip(purposes, result.receipts, strict=True):
            evidence = await case.services.consent_evidence.require(
                household_id,
                None,
                session_id,
                (purpose,),
                now,
            )
            assert tuple(item.receipt_id for item in evidence) == (receipt.id,)
            with pytest.raises(ConsentDenied, match="active_guest_disclosure_challenge_required"):
                await case.services.guest_consents.accept_challenge(
                    receipt.challenge_id,
                    "yes",
                    now,
                )

        def read_state(connection):
            event_rows = [
                dict(row._mapping)
                for row in connection.exec_driver_sql(
                    "SELECT id,event_type,correlation_id,device_sequence,payload_hmac_key_id,"
                    "payload_hmac_b64,decision FROM event_receipts ORDER BY device_sequence"
                ).all()
            ]
            device_last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            receipt_rows = [
                dict(row._mapping)
                for row in connection.exec_driver_sql(
                    "SELECT purpose,presentation_receipt_id,granted,revoked_at "
                    "FROM guest_session_consent_receipts ORDER BY purpose"
                ).all()
            ]
            subject_count = connection.exec_driver_sql("SELECT count(*) FROM subjects").scalar_one()
            return event_rows, device_last_sequence, receipt_rows, subject_count

        event_rows, device_last_sequence, receipt_rows, subject_count = await _canonical_sql(
            case.factory, read_state
        )
        assert [row["event_type"] for row in event_rows] == [
            _guest_disclosure_event_type(purpose, disclosure_version) for purpose in purposes
        ]
        assert [row["correlation_id"] for row in event_rows] == [str(session_id)] * 3
        assert [row["device_sequence"] for row in event_rows] == [42, 43, 44]
        assert device_last_sequence == 44
        assert [row["payload_hmac_key_id"] for row in event_rows] == [
            "guest-disclosure-test-key"
        ] * 3
        assert [row["decision"] for row in event_rows] == ["accepted"] * 3
        assert all(
            type(row["payload_hmac_b64"]) is str and len(row["payload_hmac_b64"]) == 44
            for row in event_rows
        )
        assert len({row["payload_hmac_b64"] for row in event_rows}) == 3
        assert {
            (row["purpose"], row["presentation_receipt_id"], row["granted"], row["revoked_at"])
            for row in receipt_rows
        } == {
            (receipt.purpose, str(receipt.presentation_receipt_id), 1, None)
            for receipt in result.receipts
        }
        assert subject_count == 0
        persisted_strings = {
            value
            for row in event_rows + receipt_rows
            for value in row.values()
            if type(value) is str
        }
        assert not any(
            prompt_text(f"guest_{purpose}", "hinglish", "guest-1") in value
            for purpose in purposes
            for value in persisted_strings
        )

    await _canonical_await(case.factory, exercise())
```

### 7. test_sql_guest_cloud_bootstrap_decline_fails_closed_before_persistence

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_sql_guest_cloud_bootstrap_decline_fails_closed_before_persistence(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    assert case.custody["factory"] is case.factory
    assert case.identity.identity_services is case.services
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    now = case.clock.now()
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())

    async def exercise():
        def seed_context(connection):
            # Original synthetic presentations, not verified Reachy ingress.
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=3,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )
            for device_sequence, purpose, presentation_receipt_id in zip(
                (1, 2, 3),
                ("cloud_stt", "cloud_reasoning", "cloud_tts"),
                presentation_receipt_ids,
                strict=True,
            ):
                _insert_guest_disclosure_presentation_event(
                    connection,
                    household_id=household_id,
                    device_id=device_id,
                    session_id=session_id,
                    presentation_receipt_id=presentation_receipt_id,
                    purpose=purpose,
                    disclosure_version="phase1-disclosure-v1",
                    occurred_at=now,
                    device_sequence=device_sequence,
                )

        await _canonical_sql(case.factory, seed_context, commit=True)
        presenter = _PresentationSource(presentation_receipt_ids)
        with pytest.raises(ConsentDenied, match="^guest_disclosure_declined$") as captured:
            await case.services.guest_cloud_consents.accept_session_cloud(
                household_id,
                session_id,
                disclosure_version="phase1-disclosure-v1",
                presenter=presenter,
                responder=_ChallengeResponder("raw-family-name"),
                now=now,
            )

        assert captured.value.__cause__ is None
        assert "raw-family-name" not in str(captured.value)
        assert [call[2] for call in presenter.calls] == ["cloud_stt"]

        def read_state(connection):
            event_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            challenge_count = connection.exec_driver_sql(
                "SELECT count(*) FROM guest_disclosure_challenges"
            ).scalar_one()
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM guest_session_consent_receipts"
            ).scalar_one()
            return event_count, challenge_count, receipt_count

        event_count, challenge_count, receipt_count = await _canonical_sql(case.factory, read_state)
        assert (event_count, challenge_count, receipt_count) == (3, 1, 0)

    await _canonical_await(case.factory, exercise())
```

### 8. test_sql_guest_cloud_bootstrap_requires_one_live_challenge_at_a_time

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_sql_guest_cloud_bootstrap_requires_one_live_challenge_at_a_time(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    assert case.custody["factory"] is case.factory
    assert case.identity.identity_services is case.services
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    first_receipt_id = uuid4()
    second_receipt_id = uuid4()
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise():
        def seed_context(connection):
            # Original synthetic presentations, not verified Reachy ingress.
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=2,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )
            for device_sequence, purpose, presentation_receipt_id in (
                (1, "cloud_stt", first_receipt_id),
                (2, "cloud_reasoning", second_receipt_id),
            ):
                _insert_guest_disclosure_presentation_event(
                    connection,
                    household_id=household_id,
                    device_id=device_id,
                    session_id=session_id,
                    presentation_receipt_id=presentation_receipt_id,
                    purpose=cast(GuestConsentPurpose, purpose),
                    disclosure_version=disclosure_version,
                    occurred_at=now,
                    device_sequence=device_sequence,
                )

        await _canonical_sql(case.factory, seed_context, commit=True)
        first = await case.services.guest_cloud_consents.issue_presented_challenge(
            household_id,
            session_id,
            "cloud_stt",
            disclosure_version,
            first_receipt_id,
            now,
        )
        with pytest.raises(ConsentDenied, match="active_guest_disclosure_challenge_required"):
            await case.services.guest_cloud_consents.issue_presented_challenge(
                household_id,
                session_id,
                "cloud_reasoning",
                disclosure_version,
                second_receipt_id,
                now,
            )

        await case.services.guest_consents.accept_challenge(first.id, "yes", now)
        second = await case.services.guest_cloud_consents.issue_presented_challenge(
            household_id,
            session_id,
            "cloud_reasoning",
            disclosure_version,
            second_receipt_id,
            now,
        )
        assert second.purpose == "cloud_reasoning"

    await _canonical_await(case.factory, exercise())
```

### 9. test_sql_guest_cloud_bootstrap_rejects_presentation_replay

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_sql_guest_cloud_bootstrap_rejects_presentation_replay(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    assert case.custody["factory"] is case.factory
    assert case.identity.identity_services is case.services
    household_id = uuid4()
    device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_id = uuid4()
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise():
        def seed_context(connection):
            # Original synthetic presentation, not verified Reachy ingress.
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=1,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )
            _insert_guest_disclosure_presentation_event(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                presentation_receipt_id=presentation_receipt_id,
                purpose="cloud_stt",
                disclosure_version=disclosure_version,
                occurred_at=now,
                device_sequence=1,
            )

        await _canonical_sql(case.factory, seed_context, commit=True)
        first = await case.services.guest_cloud_consents.issue_presented_challenge(
            household_id,
            session_id,
            "cloud_stt",
            disclosure_version,
            presentation_receipt_id,
            now,
        )
        await case.services.guest_consents.accept_challenge(first.id, "yes", now)

        with pytest.raises(ConsentDenied, match="guest_disclosure_presentation_replay"):
            await case.services.guest_cloud_consents.issue_presented_challenge(
                household_id,
                session_id,
                "cloud_stt",
                disclosure_version,
                presentation_receipt_id,
                now + timedelta(seconds=1),
            )

    await _canonical_await(case.factory, exercise())
```

### 10. test_sql_guest_cloud_bootstrap_mid_sequence_failure_keeps_only_prior_receipt

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_sql_guest_cloud_bootstrap_mid_sequence_failure_keeps_only_prior_receipt(
    lockout_case: SimpleNamespace,
) -> None:
    case = lockout_case
    assert case.phase == "guest_identity_base"
    assert case.custody["factory"] is case.factory
    assert case.identity.identity_services is case.services
    household_id = uuid4()
    device_id = uuid4()
    wrong_device_id = uuid4()
    session_id = uuid4()
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())
    disclosure_version = "phase1-disclosure-v1"
    now = case.clock.now()

    async def exercise():
        def seed_context(connection):
            # Original synthetic presentations, including the wrong second device.
            _insert_guest_device_context(
                connection,
                household_id=household_id,
                device_id=device_id,
                now=now,
                last_sequence=3,
            )
            _insert_guest_device_only(
                connection,
                household_id=household_id,
                device_id=wrong_device_id,
                now=now,
                last_sequence=3,
            )
            _insert_active_session(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                now=now,
            )
            _insert_guest_disclosure_presentation_event(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                presentation_receipt_id=presentation_receipt_ids[0],
                purpose="cloud_stt",
                disclosure_version=disclosure_version,
                occurred_at=now,
                device_sequence=1,
            )
            _insert_guest_disclosure_presentation_event(
                connection,
                household_id=household_id,
                device_id=wrong_device_id,
                session_id=session_id,
                presentation_receipt_id=presentation_receipt_ids[1],
                purpose="cloud_reasoning",
                disclosure_version=disclosure_version,
                occurred_at=now,
                device_sequence=2,
            )
            _insert_guest_disclosure_presentation_event(
                connection,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                presentation_receipt_id=presentation_receipt_ids[2],
                purpose="cloud_tts",
                disclosure_version=disclosure_version,
                occurred_at=now,
                device_sequence=3,
            )

        await _canonical_sql(case.factory, seed_context, commit=True)
        with pytest.raises(ConsentDenied, match="guest_disclosure_presentation_mismatch"):
            await case.services.guest_cloud_consents.accept_session_cloud(
                household_id,
                session_id,
                disclosure_version=disclosure_version,
                presenter=_PresentationSource(presentation_receipt_ids),
                responder=_ChallengeResponder("yes"),
                now=now,
            )

        def read_state(connection):
            challenges = [
                dict(row._mapping)
                for row in connection.exec_driver_sql(
                    "SELECT purpose,state FROM guest_disclosure_challenges ORDER BY issued_at,id"
                ).all()
            ]
            receipts = [
                dict(row._mapping)
                for row in connection.exec_driver_sql(
                    "SELECT purpose,presentation_receipt_id,granted "
                    "FROM guest_session_consent_receipts ORDER BY issued_at,id"
                ).all()
            ]
            return challenges, receipts

        challenges, receipts = await _canonical_sql(case.factory, read_state)
        assert challenges == [{"purpose": "cloud_stt", "state": "accepted"}]
        assert receipts == [
            {
                "purpose": "cloud_stt",
                "presentation_receipt_id": str(presentation_receipt_ids[0]),
                "granted": 1,
            }
        ]

    await _canonical_await(case.factory, exercise())
```

## Exact runtime selections

Use boundedBase stored by ROOT (the actual 180-second process-group supervisor), followed by existing .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider --basetemp=<unique child of /private/tmp/tuntun-guest-batch.3ZGBXl> and these quoted exact node IDs. Step 1 selects only the first. Final controls append the pre-existing authGuestFinalNodes selection, not modules beyond that explicitly accepted selection.

- tests/integration/identity/test_profile_consent_migration.py::test_signed_reachy_guest_disclosure_presentation_persists_and_issues_challenge[guest_identity_base]
- tests/integration/identity/test_profile_consent_migration.py::test_signed_reachy_guest_disclosure_forged_envelope_does_not_authorize_challenge[guest_identity_base]
- tests/integration/identity/test_profile_consent_migration.py::test_signed_reachy_guest_disclosure_wrong_session_device_persists_but_fails_challenge[guest_identity_base]
- tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_challenge_with_restored_within_session_expiry_accepts_hmac[guest_identity_base]
- tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_challenge_with_restored_overlong_expiry_fails_before_receipt_insert[guest_identity_base]
- tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_cloud_bootstrap_consumes_external_presentations_per_live_challenge[guest_identity_base]
- tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_cloud_bootstrap_decline_fails_closed_before_persistence[guest_identity_base]
- tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_cloud_bootstrap_requires_one_live_challenge_at_a_time[guest_identity_base]
- tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_cloud_bootstrap_rejects_presentation_replay[guest_identity_base]
- tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_cloud_bootstrap_mid_sequence_failure_keeps_only_prior_receipt[guest_identity_base]

Self-review: ten original definitions, one fixture branch; exact interfaces and all complete patches above. Two literal zero-subject oracles retained; real crypto versus synthetic fixture provenance unchanged; no production edits or scope expansion. Skipping commit is binding project policy.
