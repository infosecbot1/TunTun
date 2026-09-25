# Guest Cloud Bootstrap Accepted Migration Implementation Plan

> **For agentic workers:** ROOT alone applies Python and executes imports/tests/static/native operations. Use the existing reviewed implementation workflow. This author supplies source inspection and Markdown only; no Git/commit or cleanup operation is authorized.

**Goal:** Migrate the last five guest-cloud bootstrap tests in `test_profile_consent_migration.py` while retaining every original assertion, operation order, explicit time and partial-commit boundary.

**Architecture:** Depend on the separately reviewed `lockout_case[guest_identity_base]` view of the same accepted owner lifetime, exact factory and full identity composition, with no seeded SQL household/subject/current owner/canonical credential. Each test seeds its original guest household/device/session/presentation data unchanged inside committed owned SQL, then runs its original real guest service sequence inside one canonical tracked exercise. Fixture teardown remains sole owner.

**Tech Stack:** Existing pytest, real guest-consent/cloud coordinator/consent-evidence services, real receipt signer and audit ledger, synthetic presentation fixtures, canonical SQL and worker custody.

## Scope and prerequisite

- Modify only the five complete definitions below in `tests/integration/identity/test_profile_consent_migration.py`. No imports, existing helpers, production files, fixture implementation, case matrix or other tests change in this proposal.
- Current file baseline SHA-256: `075834d5b76b145d3dfeff3119cabf84b3835c14dee86e8888dbbf9149dd12d0`. The file already imports `SimpleNamespace`, `_canonical_await`, `_canonical_sql` and registers `tests.owner_lockout_support` from the earlier two-case migration.
- Required, independently reviewed fixture interface: `phase == "guest_identity_base"`, `identity`, `services`, `factory`, `keys`, `clock`, `custody`, `snapshot`; it intentionally provides no household/owner ID. Its empty SQL baseline must preserve the original literal `subject_count == 0` and global guest-table counts. This proposal is not permission to run these replacements against an unreviewed/absent view, delete an existing owner, or use `identity_base` and weaken that assertion.
- No new engine, factory, owner, native lifecycle, resource reopen, local close, ownership transfer, registration, production policy, family grant or qualification. No network/install/Git writes/listeners/installed database/credentials/native authentication/VPN/robot/manual cleanup/quarantine changes. ROOT retains all Python edits/runtime authority.
- Keep `_build_sql_identity_container` and every original shared helper/import unchanged. The earlier 12→10 count was **in-module** only; 15 additional external calls in `test_guest_cloud_signed_event_ingress.py` are unaffected. These five replacements remove only five more in-module calls. Other concurrent five-case work must be counted separately, and the helper cannot be deleted/moved/renamed while the 15 external consumers remain. This is not a direct-builder-expression removal.
- All presentation rows here remain the original explicitly synthetic test inputs. None is replaced with a signed-ingress route, and no real/attended Reachy provenance is claimed. Real service-generated challenge/receipt signatures, current consent verification, audit operations and commit behavior remain unmocked.

## Apply the five complete replacement definitions

Replace each named definition together with its existing `@pytest.mark.asyncio` decorator by its corresponding complete block. Do not change the surrounding definitions. Each remains one case with one test-local indirect fixture value; there is no module-wide marker.

### 1. Three-purpose success and privacy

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

### 2. Decline, consumed challenge and raw-response privacy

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

### 3. One live challenge at a time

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

### 4. Presentation replay after successful acceptance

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

### 5. Mid-sequence failure preserves the prior committed receipt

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

## ROOT-only verification and source review

- [ ] Independently review/accept the exact `guest_identity_base` fixture branch before execution. It must use the same allocation observers, accounting factory/full identity composition and unchanged sole finalizer, and preserve the literal empty SQL subject/current-owner/guest-state baseline. This author does not edit that fixture.
- [ ] Preserve the five original bodies and compare every original assertion and setup operation against the replacements. There are exactly five cases, no new matrix. All old service calls remain real; no synthetic successful challenge/receipt is inserted by the tests.
- [ ] Apply the five replacements coherently with the accepted fixture view. Do not run the legacy setup to get a RED. A missing-view boundary failure, if deliberately selected by ROOT, is a harness RED only and must not be misreported as a behavioral regression.
- [ ] ROOT runs only the exact five node IDs below in the existing bounded native-alone supervisor (180 seconds / 512 MiB), and records terminal outcome, actual case cardinality and final hashes. Split selected existing nodes if necessary; do not expand or alter the matrix or run the module.

```text
tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_cloud_bootstrap_consumes_external_presentations_per_live_challenge
tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_cloud_bootstrap_decline_fails_closed_before_persistence
tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_cloud_bootstrap_requires_one_live_challenge_at_a_time
tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_cloud_bootstrap_rejects_presentation_replay
tests/integration/identity/test_profile_consent_migration.py::test_sql_guest_cloud_bootstrap_mid_sequence_failure_keeps_only_prior_receipt
```

- [ ] ROOT checks focused statics/format and byte-preservation outside the five bodies, allowing only separately reviewed concurrent edits. Keep the shared helper and all 15 external consumer dependencies. No broader-suite/installed-home claim follows.

## Self-review: worker boundary and semantic preservation

Each test has exactly one `_canonical_await(case.factory, exercise())`. All explicit SQL is inside `_canonical_sql`, using actual `owner_original`, setup commit/read rollback and positive release checks. Service-owned originals execute sequentially under that same tracked worker. One worker is not one encompassing SQL transaction: each real guest operation keeps its original commit behavior, which is necessary for the mid-sequence STT receipt to survive the reasoning-device denial.

Every SQLAlchemy row used for readback is converted to `dict(row._mapping)` inside the synchronous callback; counters are scalar integers. Returned values are exact built-in lists/dicts/tuples with string/integer/`None` contents, which the existing closed worker-result inspector accepts recursively. No SQLAlchemy `Row`, `RowMapping`, cursor, generator or connection escapes `run_sync`. Lists of materialized dictionaries are intentionally retained so the original exact list assertions and privacy traversal remain unchanged.

The positive preserves sequences 42/43/44, final device sequence 44, purpose/result/responder identity order, presentation linkage, real current HMAC-valid consent evidence, three reuse denials, every selected event field, HMAC string length/distinctness, exact receipt set, global subject count zero, and the original bounded prompt-text privacy scan. It does not inflate that scan into a claim about every persisted field or every database table.

The decline preserves raw response `raw-family-name`, exact anchored public error, absent cause/raw-response leak, presenter stopping after STT and global `(3, 1, 0)` counts. The next two preserve an actual first success before live-challenge/replay checks and replay at explicit `now + 1 second`. The partial sequence preserves the wrong second device, unchanged final accepted-STT challenge list and precisely one first-presentation STT receipt. Real audit behavior is retained via the existing services; no additional audit predicate is claimed where the originals did not inspect audit rows.

No test-only fake clock is created or advanced; setup and real coordinator share `case.clock`. No validator, signer, audit writer, repository, service, response or error is patched. This is a complete source proposal, not an execution, release/cleanup proof, or full-goal completion claim.
