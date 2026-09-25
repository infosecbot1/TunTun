# External guest signed-ingress accepted migration delta

## Scope and evidence

Source-only proposal for exactly seven existing definitions / sixteen existing cases in `tests/integration/identity/test_guest_cloud_signed_event_ingress.py`. No production, fixture, helper, matrix, or authority changes. Missing/revoked device and stop/shared-clock groups are explicitly outside these replacements.

Original complete module reviewed at SHA-256 `1506ba8b5314d018f0b71d242192d31bfa1674b4121498fcad3dcdea64e04b67`. A fresh read during drafting found ROOT's disjoint missing/revoked-device migration and import additions (module SHA-256 `5d8bdbed0a588de4fc454e063d333fd6672b63f2902d7effd07d931764de4034`); all seven original target blocks still match the captured baseline exactly. Apply each complete decorated function below only, stopping before the next top-level definition or decorator. Preserve every neighboring helper and test.

Required imports and plugin declaration are already present in that fresh source: `SimpleNamespace`, `_canonical_await`, `_canonical_sql`, and `pytest_plugins = ("tests.owner_lockout_support",)`. ROOT owns import reconciliation. Do not remove the shared legacy builder import while excluded consumers remain.

## Ownership and preserved behavior

- Each case selects only the already-applied `guest_identity_base`: the existing accepted resource owner, exact factory, real full identity composition, and initially empty subject state. Original guest household/device/session SQL seeds are retained; no owner subject, family grant, or recovery qualification is invented.
- Exactly one tracked `exercise()` runs per case. Its setup SQL commits through `_canonical_sql`; read SQL rolls back through the same helper and must finish terminal release. No engine, factory, original, or closer is created locally.
- All real signed frame helpers, Ed25519 generation, HMAC inputs, inbound resolver, `PersistentSequenceStore`, services, and service transaction boundaries remain unchanged. The original fixed helper clock snapshot stays fixed; resolver freshness alone retains its separate `_MutableClock`, actual `await asyncio.sleep(0)` resolver yield, and 31-second advance.
- Every original assertion and raised-error predicate is retained. Negative SQL assertions run inside the owned read callback in their original query/assertion order and return only `None`. Other callbacks return materialized builtin dict/list/tuple/string/integer data, never rows or connections.
- The oversize branch returns from `exercise()` only after its owned receipt-count read; it still does not execute the later challenge-denial branch. The outer tracked await and the fixture's sole closer still run.
- The mid-sequence case preserves separate service commits, so its first accepted purpose survives the second purpose's denial; this proposal does not merge operations into one encompassing transaction.

## Complete replacement blocks

### 1. Signed positive: real receipt, accepted challenge, sequence one, no subjects

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_reachy_presentation_persists_and_enables_one_challenge(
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
    purpose = "cloud_stt"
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

        handler = await _persist_presentation_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_id=presentation_receipt_id,
            purpose=purpose,
            disclosure_version=disclosure_version,
            device_sequence=1,
            now=now,
        )
        guest_cloud_consents = container.identity_services.guest_cloud_consents
        challenge = await guest_cloud_consents.issue_presented_challenge(
            household_id,
            session_id,
            cast(Any, purpose),
            disclosure_version,
            presentation_receipt_id,
            now,
        )

        def read_state(connection):
            row = dict(
                connection.exec_driver_sql(
                    "SELECT event_type,correlation_id,device_sequence,payload_hmac_key_id,"
                    "decision FROM event_receipts WHERE id=?",
                    (str(presentation_receipt_id),),
                )
                .one()
                ._mapping
            )
            device_last_sequence = connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(device_id),),
            ).scalar_one()
            subject_count = connection.exec_driver_sql("SELECT count(*) FROM subjects").scalar_one()
            return row, device_last_sequence, subject_count

        row, device_last_sequence, subject_count = await _canonical_sql(uow_factory, read_state)

        assert row == {
            "event_type": _guest_disclosure_event_type(cast(Any, purpose), disclosure_version),
            "correlation_id": str(session_id),
            "device_sequence": 1,
            "payload_hmac_key_id": _REACHY_HMAC_KEY_ID,
            "decision": "accepted",
        }
        assert challenge.presentation_receipt_id == presentation_receipt_id
        assert device_last_sequence == 1
        assert subject_count == 0
        assert handler.control_calls == 0

    await _canonical_await(uow_factory, exercise())
```

### 2. Resolver delay: preserve independent clock and 31-second async resolution advance

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_rechecks_signed_event_freshness_after_key_resolution_delay(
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
    purpose = "cloud_stt"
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
            purpose=cast(Any, purpose),
            disclosure_version=disclosure_version,
            device_sequence=1,
            occurred_at=now,
        )
        resolver_clock = _MutableClock(now)
        inbound_keys = _KeyBundle(
            signer=signing_key,
            hmac_root=_REACHY_HMAC_ROOT,
            signing_key_id=_REACHY_SIGNING_KEY_ID,
            hmac_key_id=_REACHY_HMAC_KEY_ID,
        )

        with pytest.raises(ValueError, match="stale event timestamp"):
            await _receive_signed_event_frame(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                signing_key=signing_key,
                now=now,
                raw_frame=_outer_event_frame(
                    signing_key=signing_key,
                    sequence=event.device_sequence,
                    correlation_id=event.correlation_id,
                    payload=_signed_event_payload(signing_key=signing_key, event=event),
                ),
                clock=resolver_clock,
                inbound_key_resolver=_AdvancingInboundKeyResolver(
                    inbound_keys,
                    device_id=device_id,
                    clock=resolver_clock,
                    advance=timedelta(seconds=31),
                ),
                expect_closed=False,
            )

        def assert_state(connection):
            assert _receipt_counts(connection) == (0, 0, 0)
            assert (
                connection.exec_driver_sql(
                    "SELECT last_sequence FROM devices WHERE id=?",
                    (str(device_id),),
                ).scalar_one()
                == 0
            )

        await _canonical_sql(uow_factory, assert_state)

    await _canonical_await(uow_factory, exercise())
```

### 3. Forward sequence gap: preserve zero-receipt and zero-sequence denial

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_presentation_rejects_forward_sequence_gap(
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
    purpose = "cloud_stt"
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

        with pytest.raises(ValueError, match="replayed device sequence"):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=presentation_receipt_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                device_sequence=2,
                now=now,
                expect_closed=False,
            )

        def assert_state(connection):
            assert _receipt_counts(connection) == (0, 0, 0)
            assert (
                connection.exec_driver_sql(
                    "SELECT last_sequence FROM devices WHERE id=?",
                    (str(device_id),),
                ).scalar_one()
                == 0
            )

        await _canonical_sql(uow_factory, assert_state)

    await _canonical_await(uow_factory, exercise())
```

### 4. Per-live-purpose: preserve presentation/response ordering and signed event types

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_presentations_are_decided_per_live_purpose_challenge(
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
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())
    purposes = ("cloud_stt", "cloud_reasoning", "cloud_tts")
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

        for device_sequence, purpose, presentation_receipt_id in zip(
            (1, 2, 3),
            purposes,
            presentation_receipt_ids,
            strict=True,
        ):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=presentation_receipt_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                device_sequence=device_sequence,
                now=now,
            )

        ceremony_events: list[str] = []
        responder = _ChallengeResponder("haan", events=ceremony_events)
        result = await container.identity_services.guest_cloud_consents.accept_session_cloud(
            household_id,
            session_id,
            disclosure_version=disclosure_version,
            presenter=_PresentationSource(
                presentation_receipt_ids,
                events=ceremony_events,
            ),
            responder=responder,
            now=now,
        )

        assert ceremony_events == [
            "present:cloud_stt",
            "respond:cloud_stt",
            "present:cloud_reasoning",
            "respond:cloud_reasoning",
            "present:cloud_tts",
            "respond:cloud_tts",
        ]
        assert tuple(item.purpose for item in responder.challenges) == purposes
        assert tuple(item.purpose for item in result.challenges) == purposes
        assert tuple(item.purpose for item in result.receipts) == purposes
        assert tuple(item.presentation_receipt_id for item in result.receipts) == (
            presentation_receipt_ids
        )

        def read_state(connection):
            event_types = tuple(
                row[0]
                for row in connection.exec_driver_sql(
                    "SELECT event_type FROM event_receipts ORDER BY device_sequence"
                ).all()
            )
            return event_types

        event_types = await _canonical_sql(uow_factory, read_state)

        assert event_types == tuple(
            _guest_disclosure_event_type(cast(Any, purpose), disclosure_version)
            for purpose in purposes
        )

    await _canonical_await(uow_factory, exercise())
```

### 5. Forgery matrix: ten unchanged mutations with the oversize early return

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
@pytest.mark.parametrize(
    "mutation",
    (
        "forged_signature",
        "forged_hmac",
        "wrong_inner_device",
        "wrong_inner_signing_key",
        "stale_timestamp",
        "malformed",
        "noncanonical",
        "oversize",
        "outer_sequence_mismatch",
        "outer_correlation_mismatch",
    ),
)
async def test_core_session_signed_presentation_rejects_forged_or_unbound_evidence_without_receipts(
    lockout_case: SimpleNamespace,
    mutation: str,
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
    purpose = "cloud_stt"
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
            device_id=device_id if mutation != "wrong_inner_device" else uuid4(),
            session_id=session_id,
            presentation_receipt_id=presentation_receipt_id,
            purpose=cast(Any, purpose),
            disclosure_version=disclosure_version,
            device_sequence=1,
            occurred_at=now if mutation != "stale_timestamp" else now - timedelta(minutes=5),
        )
        payload = _signed_event_payload(signing_key=signing_key, event=event)
        outer_sequence = 1
        outer_correlation_id = session_id
        if mutation == "forged_signature":
            signed = sign_envelope(signing_key, _REACHY_SIGNING_KEY_ID, _REACHY_HMAC_ROOT, event)
            payload = canonical_bytes(
                signed.model_copy(
                    update={"signature_b64": base64.b64encode(b"\x00" * 64).decode("ascii")}
                )
            )
        elif mutation == "forged_hmac":
            payload = _signed_event_with_invalid_payload_hmac(signing_key, event)
        elif mutation == "wrong_inner_signing_key":
            payload = _signed_event_payload(
                signing_key=signing_key,
                event=event,
                signing_key_id="ed25519:reachy-edge:v2",
            )
        elif mutation == "malformed":
            payload = b'{"not":"a signed event"}'
        elif mutation == "noncanonical":
            payload = _noncanonical_signed_event_payload(signing_key=signing_key, event=event)
        elif mutation == "oversize":
            raw_frame = _malformed_oversize_event_frame()
            with pytest.raises(ValueError):
                await _receive_signed_event_frame(
                    uow_factory=uow_factory,
                    household_id=household_id,
                    device_id=device_id,
                    signing_key=signing_key,
                    now=now,
                    raw_frame=raw_frame,
                )

            def assert_oversize_state(connection):
                assert _receipt_counts(connection) == (0, 0, 0)

            await _canonical_sql(uow_factory, assert_oversize_state)
            return
        elif mutation == "outer_sequence_mismatch":
            outer_sequence = 2
        elif mutation == "outer_correlation_mismatch":
            outer_correlation_id = uuid4()

        with pytest.raises((ValueError, PermissionError)):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=presentation_receipt_id,
                purpose=purpose,
                disclosure_version=disclosure_version,
                device_sequence=1,
                now=now,
                event=event,
                payload=payload,
                outer_sequence=outer_sequence,
                outer_correlation_id=outer_correlation_id,
            )

        with pytest.raises(ConsentDenied, match="guest_disclosure_presentation_mismatch"):
            await container.identity_services.guest_cloud_consents.issue_presented_challenge(
                household_id,
                session_id,
                cast(Any, purpose),
                disclosure_version,
                presentation_receipt_id,
                now,
            )

        def assert_state(connection):
            assert _receipt_counts(connection) == (0, 0, 0)

        await _canonical_sql(uow_factory, assert_state)

    await _canonical_await(uow_factory, exercise())
```

### 6. Presentation replay: retain both duplicate paths and the one persisted receipt

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_core_session_signed_presentation_replay_rejects_outer_or_device_sequence_duplicates(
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

        await _persist_presentation_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_id=presentation_receipt_id,
            purpose="cloud_stt",
            disclosure_version="phase1-disclosure-v1",
            device_sequence=1,
            now=now,
        )

        with pytest.raises(ValueError, match="replayed device sequence|duplicate event receipt"):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=presentation_receipt_id,
                purpose="cloud_stt",
                disclosure_version="phase1-disclosure-v1",
                device_sequence=1,
                now=now,
            )
        with pytest.raises(ValueError, match="replayed device sequence"):
            await _persist_presentation_via_core_session(
                uow_factory=uow_factory,
                household_id=household_id,
                device_id=device_id,
                session_id=session_id,
                signing_key=signing_key,
                presentation_receipt_id=uuid4(),
                purpose="cloud_reasoning",
                disclosure_version="phase1-disclosure-v1",
                device_sequence=1,
                now=now,
            )

        def assert_state(connection):
            receipt_count = connection.exec_driver_sql(
                "SELECT count(*) FROM event_receipts"
            ).scalar_one()
            assert receipt_count == 1

        await _canonical_sql(uow_factory, assert_state)

    await _canonical_await(uow_factory, exercise())
```

### 7. Mid-sequence failure: retain only the earlier committed purpose

```python
@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_base"], indirect=True)
async def test_signed_mid_sequence_failure_preserves_only_earlier_committed_purpose(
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
    presentation_receipt_ids = (uuid4(), uuid4(), uuid4())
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

        await _persist_presentation_via_core_session(
            uow_factory=uow_factory,
            household_id=household_id,
            device_id=device_id,
            session_id=session_id,
            signing_key=signing_key,
            presentation_receipt_id=presentation_receipt_ids[0],
            purpose="cloud_stt",
            disclosure_version=disclosure_version,
            device_sequence=1,
            now=now,
        )

        with pytest.raises(ConsentDenied, match="guest_disclosure_presentation_mismatch"):
            await container.identity_services.guest_cloud_consents.accept_session_cloud(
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

        challenges, receipts = await _canonical_sql(uow_factory, read_state)

        assert challenges == [{"purpose": "cloud_stt", "state": "accepted"}]
        assert receipts == [
            {
                "purpose": "cloud_stt",
                "presentation_receipt_id": str(presentation_receipt_ids[0]),
                "granted": 1,
            }
        ]

    await _canonical_await(uow_factory, exercise())
```

## ROOT-only validation and preservation checks

1. Apply only the seven decorated definitions above. Source-check all excluded helpers/definitions unchanged against the captured baseline (accounting for ROOT's separately reviewed missing-device/stop-group edits).
2. Run the signed-positive node alone first; then run these same seven definitions as a finite selection. The expected source count is six single cases plus the unchanged ten-mutation forgery matrix = sixteen total, not sixteen additional scenarios.
3. Confirm the original literal `assert subject_count == 0`, both freshness/forward-gap zero-sequence reads, all ten matrix labels, oversize early return, both replay exceptions, ceremony ordering, and first-purpose-only challenge/receipt dictionaries.
4. Confirm the selected definitions contain exactly seven tracked awaits, zero legacy builder calls, zero raw engine operations, and zero local `aclose`; verify the fixture's actual teardown evidence in ROOT's runtime output.
5. ROOT may run focused static checks and final accepted selection after application. This document is not runtime or cleanup evidence; this agent ran no Python/import/native/test command. Physical Reachy, installed production provenance, WebAuthn, and family eligibility remain outside the claim.

The broader family goal remains active; this closes only the proposed external ingress migration slice after ROOT verifies it.

